# Gọi dịch vụ gRPC Java từ Python bằng stub, quản lý channel, TLS, metadata xác thực và vòng đời client

> **Trọng tâm bài học:** xây dựng client Python gọi hợp đồng gRPC của dịch vụ Java bằng stub, đồng thời quản lý TLS, metadata và thời hạn của từng RPC. **Nguyên tắc cốt lõi:** tái sử dụng channel theo vòng đời ứng dụng, xác minh danh tính máy chủ và đóng tài nguyên có chủ đích; channel sẵn sàng không đồng nghĩa với lời gọi đã được xác thực hoặc được cấp quyền.

## Mục tiêu học tập

- Phân biệt hợp đồng Protocol Buffers, mã sinh tự động, stub và channel.
- Tạo stub Python từ cùng hợp đồng mà dịch vụ Java sử dụng.
- Xây dựng client đồng bộ với TLS, tùy chọn mTLS và metadata xác thực theo từng RPC.
- Đặt thời hạn chờ, diễn giải mã lỗi gRPC và tránh retry gây lặp tác dụng.
- Quản lý client theo vòng đời tiến trình hoặc ứng dụng.
- Kiểm tra hành vi client bằng fixture trong bộ nhớ, không cần gọi dịch vụ thật.

## 1. Bối cảnh và phạm vi

Trong một hệ thống có dịch vụ Java hoặc Spring phụ trách danh mục sản phẩm, ứng dụng Python có thể gọi trực tiếp hợp đồng gRPC thay vì tự chuyển đổi yêu cầu sang một API HTTP khác. Việc tích hợp tốt không dừng ở chỗ nhận được một phản hồi: client còn phải xác minh máy chủ, gửi đúng danh tính, giới hạn thời gian chờ và đóng tài nguyên đúng lúc.

Bài học thuộc phần **Tích hợp Java và Spring** của mô-đun xây dựng và phát hành ứng dụng Python. Thiết kế dưới đây dùng được cho công cụ dòng lệnh, tác vụ nền, ứng dụng WSGI và ứng dụng ASGI, nhưng mỗi loại ứng dụng cần một cách quản lý vòng đời phù hợp.

**Giới hạn thực hành:** mọi mã định danh, tên miền và token trong bài đều là dữ liệu giả. Tên miền kết thúc bằng `.example` chỉ minh họa cấu hình, không phải đích để kết nối. Các đoạn lệnh cài đặt, sinh mã và kiểm thử là hướng dẫn cho kho học tập được cấp quyền; bài này không thực hiện kết nối, không sử dụng chứng thư hay thông tin xác thực thật.

## 2. Các thành phần tham gia một lời gọi

```mermaid
flowchart LR
    App["Ứng dụng Python"] --> Client["Client nghiệp vụ: kiểm tra đầu vào, deadline"]
    Token["Provider token được cấp quyền"] -->|"metadata mỗi RPC"| Client
    Client --> Stub["CatalogStub và message Protobuf"]
    Stub --> Channel["Channel gRPC bảo vệ bằng TLS"]
    Channel --> Service["Dịch vụ Catalog Java"]
    Service --> Logic["Logic nghiệp vụ Java hoặc Spring"]
    Contract["Hợp đồng catalog.proto chung"] -.-> Stub
    Contract -.-> Service
```

| Thành phần | Trách nhiệm | Không đảm nhiệm |
|---|---|---|
| Tệp `.proto` | Tên service, RPC, message và số hiệu trường | Cấu hình môi trường, cấp token |
| Message sinh tự động | Biểu diễn và tuần tự hóa dữ liệu | Quyết định quyền truy cập |
| Stub Python | Cung cấp phương thức gọi RPC theo hợp đồng | Quản lý vòng đời toàn ứng dụng |
| Channel | Kết nối, truyền tải, phân giải đích và bảo vệ TLS khi được cấu hình | Quy tắc nghiệp vụ, tự cấp quyền |
| Lớp client | Deadline, metadata, chuyển đổi phản hồi, ranh giới lỗi | Thay thế xác thực và phân quyền ở máy chủ |

Một channel có thể phục vụ nhiều RPC. Một stub là đối tượng nhẹ gắn với channel, không phải một kết nối riêng cho từng phương thức. Channel có thể quản lý nhiều kết nối ở tầng dưới, vì vậy không nên đồng nhất channel với đúng một socket.

Dịch vụ Java phải thực sự công bố endpoint gRPC có thể truy cập qua HTTP/2. Một controller Spring MVC hoặc WebFlux thông thường không tự trở thành gRPC service. Proxy hoặc bộ cân bằng tải trên đường truyền cũng phải được cấu hình cho gRPC.

## 3. Hợp đồng chung giữa Java và Python

Dùng hợp đồng minh họa đặt tại `contracts/training/catalog/v1/catalog.proto`:

```proto
syntax = "proto3";

package training.catalog.v1;

option java_multiple_files = true;
option java_package = "example.training.catalog.v1";

service Catalog {
  rpc GetProduct(GetProductRequest) returns (Product);
}

message GetProductRequest {
  string product_id = 1;
}

message Product {
  string product_id = 1;
  string display_name = 2;
  bool available = 3;
}
```

RPC này là unary-unary: một request nhận một response. Tên phương thức đầy đủ trên đường truyền là:

```text
/training.catalog.v1.Catalog/GetProduct
```

Các điểm cần phân biệt:

- `package training.catalog.v1` thuộc hợp đồng Protobuf và góp phần tạo tên service trên đường truyền.
- `java_package` điều khiển package mã Java sinh ra, không đặt đường dẫn import Python.
- Đường dẫn tương đối của `.proto` dưới thư mục include quyết định cấu trúc module Python sinh ra.
- Số hiệu `1`, `2`, `3` của các trường là định danh trên wire, không phải thứ tự hiển thị.

Phía Java thường hiện thực lớp nền `CatalogGrpc.CatalogImplBase` do bộ sinh mã Java tạo ra. Cách đăng ký lớp này trong Spring phụ thuộc thư viện gRPC mà dự án chọn; không nên giả định một annotation hoặc một cổng mặc định áp dụng cho mọi dự án.

Hợp đồng cũng cần thống nhất ý nghĩa nghiệp vụ. Ví dụ, không tìm thấy sản phẩm nên trả `NOT_FOUND` theo quy ước của service, thay vì trả message rỗng rồi để mỗi client tự suy đoán. Trong proto3, chuỗi và boolean dạng scalar thông thường có giá trị mặc định; `available = false` không tự phân biệt được “không còn hàng” với “chưa được gán”. Nếu cần phân biệt sự hiện diện, phải thiết kế hợp đồng tương ứng, chẳng hạn dùng `optional`.

Khi tiến hóa hợp đồng, không đổi ý nghĩa một số hiệu trường đã phát hành. Trường bị bỏ cần được dành riêng bằng `reserved` phù hợp. Thay đổi package, service hoặc tên RPC là thay đổi đường dẫn gọi và cần kế hoạch tương thích riêng.

## 4. Sinh và đóng gói stub Python

Trong môi trường xây dựng đã được duyệt, dùng `grpcio-tools` để sinh mã. Môi trường chạy cần `grpcio` và `protobuf`; không cần mang toàn bộ công cụ sinh mã vào image chạy chỉ để sử dụng stub.

Ví dụ lệnh sinh mã, chỉ thực hiện trong kho bài tập có hợp đồng trên:

```bash
python -m grpc_tools.protoc \
  -I contracts \
  --python_out=src \
  --pyi_out=src \
  --grpc_python_out=src \
  contracts/training/catalog/v1/catalog.proto
```

Thư mục đầu ra `src` cần có sẵn. Với đường dẫn này, các module chính là:

```text
src/training/catalog/v1/catalog_pb2.py
src/training/catalog/v1/catalog_pb2.pyi
src/training/catalog/v1/catalog_pb2_grpc.py
```

Trong ứng dụng:

```python
from training.catalog.v1 import catalog_pb2
from training.catalog.v1 import catalog_pb2_grpc
```

`catalog_pb2` chứa các lớp message; `catalog_pb2_grpc` chứa `CatalogStub` và phần hỗ trợ service. Không sửa các tệp sinh tự động để thay đổi hành vi client, vì lần sinh tiếp theo sẽ ghi đè thay đổi đó.

Khi đóng gói ứng dụng:

1. Khóa một bộ phiên bản tương thích của `grpcio-tools`, `grpcio` và `protobuf` theo quy trình của dự án.
2. Sinh mã ở bước build hoặc phát hành gói hợp đồng nội bộ, không sinh tùy ý lúc ứng dụng khởi động.
3. Bảo đảm cấu hình packaging đưa các module sinh ra vào wheel. Dùng package thường có `__init__.py` hoặc namespace package một cách nhất quán.
4. Kiểm tra import từ wheel đã cài trong môi trường sạch, không chỉ từ cây mã nguồn.
5. Ghi nhận phiên bản hợp đồng cùng phiên bản ứng dụng để truy vết thay đổi.

Mã sinh mới có thể yêu cầu runtime mới hơn. Nếu gặp lỗi phiên bản, sửa tập phụ thuộc và quy trình sinh mã; không xóa kiểm tra phiên bản trong tệp sinh tự động.

## 5. TLS, mTLS và danh tính gọi dịch vụ

### 5.1. Ba câu hỏi độc lập

- **TLS:** client có đang nói chuyện với máy chủ được tin cậy, đúng tên đích và qua đường truyền được mã hóa không?
- **mTLS:** máy chủ có yêu cầu và chấp nhận chứng thư phía client không?
- **Token ứng dụng:** danh tính gọi RPC có quyền thực hiện thao tác này không?

mTLS không mặc nhiên thay thế token hoặc phân quyền nghiệp vụ. Một hệ thống có thể dùng cả chứng thư client lẫn bearer token.

Đích gRPC thông thường có dạng `catalog.training.example:443`, không phải URL REST với đường dẫn `https://.../products`. Tên đích phải phù hợp với danh tính trong chứng thư máy chủ. Nếu endpoint đi qua proxy, cần hiểu TLS kết thúc ở đâu và chính sách tin cậy áp dụng cho từng chặng.

### 5.2. Dữ liệu cấu hình cần được cấp hợp lệ

| Giá trị | Công dụng | Cách xử lý |
|---|---|---|
| CA tin cậy | Xác minh chuỗi chứng thư máy chủ | Nhận từ cấu hình được quản trị |
| Certificate chain của client | Trình danh tính client trong mTLS | Đi cùng private key tương ứng |
| Private key của client | Chứng minh quyền sở hữu danh tính mTLS | Không commit, không ghi log |
| Token ứng dụng | Xác thực và mang quyền theo chính sách service | Lấy từ nhà cung cấp token được cấp quyền |

CA và certificate không đồng nghĩa với khóa bí mật, nhưng vẫn phải quản lý nguồn và tính toàn vẹn. Private key và token là bí mật.

Không khắc phục lỗi TLS bằng cách chuyển sang channel không mã hóa hoặc ghi đè tên chứng thư để bỏ qua xác minh. Cách sửa đúng là kiểm tra đích, chuỗi CA, tên trên chứng thư, hạn dùng và cấu hình của endpoint được phép truy cập.

## 6. Sản phẩm mẫu: client danh mục Python–Java có ranh giới rõ ràng

**Kịch bản đầu-cuối:** một CLI đọc sản phẩm `demo-product-01` từ Catalog Java theo hợp đồng ở mục 3. Đầu vào cấu hình triển khai là đích đã được duyệt, CA tin cậy, cặp chứng thư/khóa nếu dùng mTLS và provider token hợp lệ. Đầu ra nghiệp vụ là `ProductView` có đúng mã yêu cầu, tên hiển thị và trạng thái sẵn có. Client có ngân sách chờ khởi động 3,0 giây, deadline RPC 1,5 giây và phải đóng channel sau batch.

Sản phẩm gồm hợp đồng ở mục 3, các module sinh ra ở mục 4 và module `catalog_client.py` hoàn chỉnh dưới đây. Mã dùng cú pháp Python 3.10 trở lên. Driver fixture tiếp sau minh họa cả kết quả thành công lẫn ngoại lệ mà không mở mạng; TLS factory chỉ được dùng khi ứng dụng thực sự khởi động với cấu hình được cấp quyền.

Ví dụ sau tách việc mở channel khỏi hành vi nghiệp vụ. Các định nghĩa không tự mở kết nối khi import. Hàm `open_catalog_client` chỉ được ứng dụng gọi ở bước khởi động đối với dịch vụ mà ứng dụng được phép dùng; các fixture ở phần sau không gọi hàm này.

```python
from collections.abc import Callable
from dataclasses import dataclass
from math import isfinite
from uuid import uuid4

import grpc

from training.catalog.v1 import catalog_pb2
from training.catalog.v1 import catalog_pb2_grpc


@dataclass(frozen=True)
class CatalogConfig:
    target: str
    ca_pem: bytes
    ready_timeout_s: float = 3.0
    rpc_timeout_s: float = 1.5
    client_certificate_chain: bytes | None = None
    client_private_key: bytes | None = None

    def validate(self) -> None:
        if not self.target or self.target != self.target.strip():
            raise ValueError("target is required without outer whitespace")
        if "://" in self.target or "/" in self.target:
            raise ValueError("this example expects a host:port target")
        if not self.ca_pem:
            raise ValueError("trusted CA PEM is required")

        has_cert = self.client_certificate_chain is not None
        has_key = self.client_private_key is not None
        if has_cert != has_key:
            raise ValueError("mTLS requires both certificate and key")
        if has_cert and (
            not self.client_certificate_chain or not self.client_private_key
        ):
            raise ValueError("mTLS certificate and key must not be empty")

        for value in (self.ready_timeout_s, self.rpc_timeout_s):
            if not isfinite(value) or value <= 0:
                raise ValueError("timeouts must be finite and positive")


@dataclass(frozen=True)
class ProductView:
    product_id: str
    display_name: str
    available: bool


class CatalogCallError(RuntimeError):
    def __init__(self, code: grpc.StatusCode) -> None:
        self.code = code
        super().__init__(f"Catalog RPC failed: {code.name}")


class CatalogClient:
    def __init__(
        self,
        stub,
        close_transport: Callable[[], None],
        token_provider: Callable[[], str],
        rpc_timeout_s: float,
    ) -> None:
        if not isfinite(rpc_timeout_s) or rpc_timeout_s <= 0:
            raise ValueError("rpc_timeout_s must be finite and positive")
        self._stub = stub
        self._close_transport = close_transport
        self._token_provider = token_provider
        self._rpc_timeout_s = rpc_timeout_s
        self._closed = False

    def get_product(self, product_id: str) -> ProductView:
        if self._closed:
            raise RuntimeError("client is closed")
        if not product_id or len(product_id) > 64:
            raise ValueError("product_id must contain 1 to 64 characters")

        token = self._token_provider()
        if not isinstance(token, str) or not token:
            raise ValueError("token provider returned no token")
        if not token.isascii() or any(ch.isspace() for ch in token):
            raise ValueError("token must be an ASCII value without whitespace")

        request = catalog_pb2.GetProductRequest(product_id=product_id)
        try:
            response = self._stub.GetProduct(
                request,
                timeout=self._rpc_timeout_s,
                metadata=(
                    ("authorization", f"Bearer {token}"),
                    ("x-request-id", uuid4().hex),
                ),
                wait_for_ready=False,
            )
        except grpc.RpcError as exc:
            raise CatalogCallError(exc.code()) from None

        if response.product_id != product_id:
            raise ValueError("service returned an unexpected product_id")

        return ProductView(
            product_id=response.product_id,
            display_name=response.display_name,
            available=response.available,
        )

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            self._close_transport()

    def __enter__(self):
        if self._closed:
            raise RuntimeError("client is closed")
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()


def make_tls_credentials(config: CatalogConfig):
    config.validate()
    return grpc.ssl_channel_credentials(
        root_certificates=config.ca_pem,
        private_key=config.client_private_key,
        certificate_chain=config.client_certificate_chain,
    )


def open_catalog_client(
    config: CatalogConfig,
    token_provider: Callable[[], str],
) -> CatalogClient:
    credentials = make_tls_credentials(config)
    channel = grpc.secure_channel(config.target, credentials)

    try:
        grpc.channel_ready_future(channel).result(
            timeout=config.ready_timeout_s
        )
        stub = catalog_pb2_grpc.CatalogStub(channel)
        return CatalogClient(
            stub=stub,
            close_transport=channel.close,
            token_provider=token_provider,
            rpc_timeout_s=config.rpc_timeout_s,
        )
    except Exception:
        channel.close()
        raise
```

### 6.1. Driver fixture và đầu ra kiểm chứng được

Trong kho học tập đã cài các module sinh ra, driver `catalog_demo.py` sau dùng đúng client trên. `fixture-not-a-real-token` chỉ là chuỗi thử nghiệm truyền vào mock, không phải thông tin xác thực có hiệu lực. Không gọi `open_catalog_client` trong driver này.

```python
from unittest.mock import Mock

import grpc

from catalog_client import CatalogCallError, CatalogClient
from training.catalog.v1 import catalog_pb2


class FixtureUnavailable(grpc.RpcError):
    def code(self):
        return grpc.StatusCode.UNAVAILABLE


def main() -> None:
    stub = Mock()
    stub.GetProduct.return_value = catalog_pb2.Product(
        product_id="demo-product-01",
        display_name="San pham gia lap",
        available=True,
    )
    close_transport = Mock()
    client = CatalogClient(
        stub=stub,
        close_transport=close_transport,
        token_provider=lambda: "fixture-not-a-real-token",
        rpc_timeout_s=1.5,
    )
    with client:
        product = client.get_product("demo-product-01")
        print(product.product_id, product.display_name, product.available, sep=" | ")
    close_transport.assert_called_once_with()

    failing_stub = Mock()
    failing_stub.GetProduct.side_effect = FixtureUnavailable()
    close_failed_transport = Mock()
    failing_client = CatalogClient(
        stub=failing_stub,
        close_transport=close_failed_transport,
        token_provider=lambda: "fixture-not-a-real-token",
        rpc_timeout_s=1.5,
    )
    try:
        with failing_client:
            failing_client.get_product("demo-product-01")
    except CatalogCallError as exc:
        assert exc.code == grpc.StatusCode.UNAVAILABLE
        print("Catalog tam khong san sang; khong tu retry")
    else:
        raise AssertionError("expected a controlled RPC failure")
    assert failing_stub.GetProduct.call_count == 1
    close_failed_transport.assert_called_once_with()


if __name__ == "__main__":
    main()
```

Đầu ra dự kiến trong môi trường học tập, sau khi đã sinh và đóng gói hợp đồng:

```text
demo-product-01 | San pham gia lap | True
Catalog tam khong san sang; khong tu retry
```

Nhánh `UNAVAILABLE` chuyển lỗi gRPC thành lỗi có kiểm soát, giữ mã trạng thái, không phát lại RPC và vẫn đóng transport. Đây là kiểm chứng logic của client bằng mock, không phải xác nhận dịch vụ Java hoặc TLS đang hoạt động. Các kiểm thử ở mục 10 mở rộng việc kiểm chứng sang token đổi theo từng RPC và client đã đóng.

### 6.2. Phân tích thiết kế

- **Hợp đồng tách khỏi triển khai:** `.proto` cố định tên RPC và cấu trúc message cho cả hai ngôn ngữ; `java_package` không bị dùng nhầm làm đường dẫn import Python.
- **Transport có chủ sở hữu:** factory tạo channel và client chịu trách nhiệm đóng khi thành công; nhánh khởi tạo thất bại đóng ngay tại factory, tránh rò rỉ tài nguyên.
- **Chính sách theo từng lời gọi:** provider được gọi lại trước mỗi RPC, deadline được truyền tường minh và không có retry ở lớp bao; hành vi dễ kiểm tra bằng mock.
- **Ranh giới dữ liệu và lỗi:** client chỉ trả `ProductView` sau khi đối chiếu mã sản phẩm, còn lỗi vận hành chỉ mang mã trạng thái đã kiểm soát, không đưa token hoặc chi tiết nội bộ ra ngoài.

`open_catalog_client` sở hữu channel mà nó tạo và chuyển trách nhiệm đóng cho `CatalogClient`. Nếu khởi tạo hoặc chờ sẵn sàng thất bại, channel được đóng ngay. Khi thành công, ứng dụng có thể dùng context manager hoặc gọi `close()` trong khối `finally`.

Constructor nhận stub và hàm đóng tài nguyên để có thể thay bằng fixture trong kiểm thử. Trong mã triển khai, nên cung cấp client qua factory TLS này thay vì để nhiều nơi tự lắp transport khác nhau.

`channel_ready_future(...)` chỉ kiểm tra channel có đạt trạng thái sẵn sàng trong thời hạn đã cho. Nó không chứng minh RPC tồn tại, token hợp lệ hoặc tài khoản có quyền. Một RPC vẫn có thể thất bại sau khi channel đã sẵn sàng.

`grpc.FutureTimeoutError` ở bước chờ khởi động khác với `grpc.RpcError` trả về từ RPC. Ứng dụng có thể xử lý lỗi khởi động theo chính sách riêng: không khởi chạy, báo chưa sẵn sàng hoặc khởi chạy ở chế độ suy giảm được thiết kế trước.

### 6.3. Metadata xác thực theo từng RPC

Ví dụ dùng khóa metadata chữ thường `authorization` và giá trị `Bearer ...`. Đây là quy ước mà client và service phải cùng hỗ trợ, không phải hành vi tự cấp quyền của stub.

Token được lấy khi gọi RPC thay vì cố định khi tạo stub. Nhờ đó nhà cung cấp token có thể làm mới token sắp hết hạn. Trong triển khai thật:

- Nhà cung cấp token phải được cấp quyền, có giới hạn thời gian và chính sách cache phù hợp.
- Nếu nhiều luồng dùng chung client, nhà cung cấp token cũng phải an toàn khi chạy nhiều luồng.
- Không để mỗi RPC đồng thời tự làm mới cùng một token mà thiếu điều phối.
- Không đưa token, private key hay toàn bộ metadata vào log, trace hoặc thông báo lỗi.
- Không tự nhận một token bất kỳ từ đầu vào người dùng rồi chuyển tiếp cho dịch vụ khác.

Việc kiểm tra ASCII và khoảng trắng chỉ phát hiện một số lỗi định dạng, không xác minh chữ ký hoặc quyền của token. Máy chủ vẫn phải xác thực và phân quyền.

gRPC Python còn có call credentials, composite credentials và interceptor. Chúng phù hợp khi cần áp dụng chính sách chung cho nhiều stub, nhưng cần tránh gửi trùng metadata, giữ token hết hạn trong closure hoặc thực hiện công việc chặn lâu trong callback. Ví dụ chọn metadata tường minh để người học nhìn thấy rõ thông tin được gắn vào mỗi lời gọi. Token chỉ được gửi qua transport TLS đã cấu hình.

## 7. Deadline, trạng thái lỗi và retry

### 7.1. Hai thời hạn khác nhau

Trong cấu hình minh họa:

- `ready_timeout_s = 3.0` giới hạn chờ channel sẵn sàng khi khởi động.
- `rpc_timeout_s = 1.5` giới hạn thời gian của một lời gọi `GetProduct`.

Các con số này là giả định học tập, không phải cấu hình tối ưu cho mọi hệ thống. Trong gRPC Python, đối số `timeout` của RPC tính bằng giây và biểu diễn thời lượng tương đối. Client cần luôn đặt giới hạn phù hợp thay vì để request giữ tài nguyên không thời hạn.

Thời gian lấy token trước khi gọi stub không nằm trong `timeout` của stub. Nếu yêu cầu HTTP chỉ có ngân sách hai giây, ứng dụng phải tính cả thời gian lấy token, xếp hàng, xử lý và mọi lần thử lại. Khi chuyển ngân sách còn lại cho RPC, dùng đồng hồ đơn điệu như `time.monotonic()`, kiểm tra còn thời gian trước khi gọi và giữ một phần ngân sách để trả kết quả cho bên gọi.

`wait_for_ready=False` không có nghĩa mọi lỗi đều được trả ngay lập tức. Nó không yêu cầu RPC xếp hàng chờ qua trạng thái kết nối hỏng tạm thời như chế độ wait-for-ready. Dù chọn giá trị nào, vẫn cần deadline; `wait_for_ready=True` không thay thế retry và không làm service khỏe lên.

### 7.2. Diễn giải mã lỗi

| Mã | Cách hiểu ban đầu | Hướng xử lý |
|---|---|---|
| `INVALID_ARGUMENT` | Request không đáp ứng hợp đồng | Sửa hoặc từ chối đầu vào, không retry mù |
| `NOT_FOUND` | Đối tượng không tồn tại theo ngữ nghĩa service | Chuyển thành kết quả nghiệp vụ phù hợp |
| `UNAUTHENTICATED` | Thiếu hoặc không chấp nhận danh tính | Kiểm tra cơ chế cấp và làm mới token |
| `PERMISSION_DENIED` | Không đủ quyền theo chính sách | Không thử danh tính khác để vượt quyền |
| `DEADLINE_EXCEEDED` | Không hoàn tất trong thời hạn | Kiểm tra ngân sách, tải và thời gian xử lý |
| `UNAVAILABLE` | Service hoặc đường truyền tạm không phục vụ | Chỉ cân nhắc retry có giới hạn cho thao tác phù hợp |
| `RESOURCE_EXHAUSTED` | Chạm giới hạn tài nguyên hoặc hạn ngạch | Giảm tải và tuân thủ chính sách service |
| `CANCELLED` | Lời gọi đã bị hủy | Kết thúc công việc liên quan khi thích hợp |
| `UNIMPLEMENTED` | Không hỗ trợ phương thức được gọi | Kiểm tra hợp đồng, endpoint và cấu hình định tuyến |

Mã lỗi không phải bằng chứng duy nhất về nguyên nhân. Chẳng hạn lỗi TLS, proxy hoặc dịch vụ không hoạt động có thể cùng biểu hiện ở mức client bằng lỗi kết nối. Chẩn đoán cần dựa trên cấu hình và quan sát hợp lệ từ hai phía, không dò quét endpoint khác.

Lớp `CatalogCallError` chỉ giữ mã trạng thái. Nó không chuyển nguyên văn `details()`, debug string hoặc trailing metadata về người dùng cuối, vì các dữ liệu đó có thể chứa thông tin nội bộ. Khi cần hỗ trợ vận hành, dùng mã tương quan và thông điệp đã được kiểm soát.

### 7.3. Retry phải có ngữ nghĩa nghiệp vụ

`GetProduct` là thao tác đọc trong hợp đồng minh họa, nên có thể là ứng viên cho retry khi gặp lỗi tạm thời. Tuy vậy, ví dụ client không tự cài retry để tránh che giấu số lần gọi.

Nếu bổ sung retry, cần xác định:

1. Lỗi nào được thử lại, tối đa bao nhiêu lần và tổng ngân sách bao lâu.
2. Khoảng chờ lùi có ngẫu nhiên hóa để tránh nhiều client gọi lại cùng lúc.
3. Chính sách retry của ứng dụng, service config và proxy có bị chồng lên nhau không.
4. Thao tác có an toàn để thực hiện lại không.

Một RPC ghi dữ liệu có thể đã được máy chủ xử lý dù client nhận `DEADLINE_EXCEEDED`. Không tự phát lại lệnh tạo đơn hàng chỉ vì chưa nhận phản hồi. Nếu cần retry cho lệnh ghi, hợp đồng phải có cơ chế idempotency và lưu kết quả phù hợp ở phía máy chủ. Deadline hoặc việc hủy request không tự hoàn tác tác dụng đã xảy ra.

## 8. Vòng đời trong từng loại ứng dụng Python

| Loại ứng dụng | Thời điểm tạo | Tái sử dụng | Thời điểm đóng |
|---|---|---|---|
| CLI | Khi bắt đầu phần việc cần RPC | Trong toàn bộ lệnh hoặc batch | Khi thoát context manager |
| Tác vụ nền | Khi tiến trình worker khởi động | Giữa các job theo chính sách worker | Khi worker dừng sau khi xử lý job đang chạy |
| WSGI | Trong mỗi tiến trình worker sau khi fork | Giữa các request trong tiến trình đó | Khi worker tắt theo cơ chế quản lý ứng dụng |
| ASGI | Trong lifespan của ứng dụng | Trong cùng event loop sở hữu client bất đồng bộ | Khi kết thúc lifespan |

Với client đồng bộ, channel và stub có thể được dùng lại giữa các luồng; trạng thái bổ sung của lớp bao ngoài và nhà cung cấp token vẫn phải được thiết kế an toàn. Mẫu `close()` trên giả định ứng dụng đã ngừng nhận công việc mới và không đóng đồng thời với lời gọi khác. Nó không phải bộ điều phối shutdown cho nhiều luồng.

Một trình tự dừng hợp lý là:

1. Báo ứng dụng không còn nhận công việc mới theo cơ chế triển khai.
2. Đợi công việc đang chạy trong giới hạn shutdown.
3. Hủy công việc còn lại theo chính sách.
4. Đóng client và giải phóng channel.

Không dựa vào garbage collector hoặc hàm hủy đối tượng để đóng kết nối. Không tạo channel ở cấp module trước khi một máy chủ pre-fork tạo worker. Tạo channel sau fork trong từng tiến trình tránh chia sẻ trạng thái gRPC đã khởi tạo giữa các tiến trình.

Không mở một channel cho từng sản phẩm trong vòng lặp. Cách đó làm tăng bắt tay TLS, độ trễ và tải kết nối. Đồng thời, không tạo một client toàn cục sống vô hạn mà bỏ qua quy trình thay CA, chứng thư hoặc endpoint. Cơ chế xoay bí mật có thể cần tạo client mới và chuyển giao có kiểm soát; thay nội dung một tệp không đảm bảo channel hiện hữu tự nạp lại.

## 9. Biến thể bất đồng bộ cho ASGI

Không gọi trực tiếp phương thức đồng bộ chặn trong event loop của ứng dụng ASGI. Có thể chuyển việc đồng bộ sang thread theo thiết kế của framework, hoặc dùng `grpc.aio` nhất quán.

Ví dụ vòng đời bất đồng bộ dưới đây chỉ định nghĩa factory. Không có lời gọi mở channel ở cấp module:

```python
import asyncio
from contextlib import asynccontextmanager

import grpc

from training.catalog.v1 import catalog_pb2_grpc


@asynccontextmanager
async def open_async_catalog(config):
    credentials = make_tls_credentials(config)
    channel = grpc.aio.secure_channel(config.target, credentials)
    try:
        await asyncio.wait_for(
            channel.channel_ready(),
            timeout=config.ready_timeout_s,
        )
        yield catalog_pb2_grpc.CatalogStub(channel)
    finally:
        await channel.close(grace=1.0)
```

Ứng dụng ASGI có thể giữ context này xuyên suốt lifespan và đưa stub vào dependency của request. Không dùng context mở channel này riêng cho từng request.

Với stub gắn vào channel `grpc.aio`, phương thức unary được `await`:

```python
async def read_product_async(stub, token, product_id, timeout_s):
    # token đã được lấy hợp lệ và kiểm tra trước khi vào hàm này.
    # Các đối số là dữ liệu do lớp ứng dụng kiểm soát.
    return await stub.GetProduct(
        catalog_pb2.GetProductRequest(product_id=product_id),
        timeout=timeout_s,
        metadata=(("authorization", f"Bearer {token}"),),
        wait_for_ready=False,
    )
```

Đây là minh họa cú pháp await, không thay thế đầy đủ lớp client đồng bộ: ứng dụng vẫn cần ranh giới lỗi, kiểm tra đầu vào, mã tương quan và cơ chế lấy token. Lỗi RPC bất đồng bộ có thể bắt bằng `grpc.aio.AioRpcError`. Khi ứng dụng hủy task, không được nuốt `asyncio.CancelledError` rồi tiếp tục làm việc vô hạn.

Channel và các đối tượng `grpc.aio` cần được tạo và sử dụng trong event loop phù hợp. Không mang channel này sang thread hoặc event loop khác. Nhà cung cấp token bất đồng bộ cũng không được thực hiện I/O chặn trực tiếp trên event loop.

## 10. Kiểm thử bằng fixture trong bộ nhớ

Các kiểm thử sau giả định mã client nằm trong module `catalog_client.py` của kho học tập và các module Protobuf đã được sinh từ hợp đồng trên. Đây là tên tổ chức mã minh họa, không phải yêu cầu tạo tệp trong môi trường đang soạn tài liệu.

`Mock` thay thế stub, vì vậy không có socket, TLS handshake, máy chủ Java hoặc thông tin xác thực thật.

```python
import unittest
from unittest.mock import Mock

import grpc

from catalog_client import CatalogCallError, CatalogClient
from training.catalog.v1 import catalog_pb2


class FixtureRpcError(grpc.RpcError):
    def code(self):
        return grpc.StatusCode.UNAVAILABLE


class CatalogClientTests(unittest.TestCase):
    def make_client(self):
        stub = Mock()
        stub.GetProduct.return_value = catalog_pb2.Product(
            product_id="demo-product-01",
            display_name="San pham gia lap",
            available=True,
        )
        close_transport = Mock()
        token_provider = Mock(return_value="fixture-not-a-real-token")
        client = CatalogClient(
            stub=stub,
            close_transport=close_transport,
            token_provider=token_provider,
            rpc_timeout_s=0.8,
        )
        return client, stub, close_transport, token_provider

    def test_request_metadata_and_deadline(self):
        client, stub, close_transport, token_provider = self.make_client()

        with client:
            result = client.get_product("demo-product-01")

        self.assertEqual(result.product_id, "demo-product-01")
        self.assertTrue(result.available)
        args, kwargs = stub.GetProduct.call_args
        self.assertEqual(args[0].product_id, "demo-product-01")
        self.assertEqual(kwargs["timeout"], 0.8)
        self.assertFalse(kwargs["wait_for_ready"])
        metadata = dict(kwargs["metadata"])
        self.assertEqual(
            metadata["authorization"],
            "Bearer fixture-not-a-real-token",
        )
        self.assertTrue(metadata["x-request-id"])
        token_provider.assert_called_once_with()
        close_transport.assert_called_once_with()

    def test_token_is_requested_for_each_rpc(self):
        client, stub, close_transport, token_provider = self.make_client()
        token_provider.side_effect = ["fixture-token-a", "fixture-token-b"]

        with client:
            client.get_product("demo-product-01")
            client.get_product("demo-product-01")

        calls = stub.GetProduct.call_args_list
        first = dict(calls[0].kwargs["metadata"])
        second = dict(calls[1].kwargs["metadata"])
        self.assertEqual(first["authorization"], "Bearer fixture-token-a")
        self.assertEqual(second["authorization"], "Bearer fixture-token-b")

    def test_status_is_preserved_without_automatic_retry(self):
        client, stub, close_transport, token_provider = self.make_client()
        stub.GetProduct.side_effect = FixtureRpcError()

        with client:
            with self.assertRaises(CatalogCallError) as captured:
                client.get_product("demo-product-01")

        self.assertEqual(
            captured.exception.code,
            grpc.StatusCode.UNAVAILABLE,
        )
        self.assertEqual(stub.GetProduct.call_count, 1)
        close_transport.assert_called_once_with()

    def test_close_is_idempotent_and_closed_client_rejects_calls(self):
        client, stub, close_transport, token_provider = self.make_client()
        client.close()
        client.close()

        with self.assertRaises(RuntimeError):
            client.get_product("demo-product-01")

        close_transport.assert_called_once_with()
        stub.GetProduct.assert_not_called()

    def test_bad_token_is_not_sent(self):
        client, stub, close_transport, token_provider = self.make_client()
        token_provider.return_value = "invalid\ntoken"

        with client:
            with self.assertRaises(ValueError):
                client.get_product("demo-product-01")

        stub.GetProduct.assert_not_called()
        close_transport.assert_called_once_with()
```

Lệnh kiểm thử minh họa cho môi trường học tập, không được thực thi trong bài viết:

```bash
python -m unittest
```

Các kiểm thử này chứng minh client truyền đúng request, deadline và metadata vào stub giả, lấy lại token cho từng RPC, giữ mã lỗi và đóng transport. Chúng **không** chứng minh:

- Chứng thư máy chủ hoặc client hợp lệ.
- Máy chủ Java đã đăng ký đúng service.
- Proxy hỗ trợ HTTP/2 và gRPC.
- Token được máy chủ chấp nhận.
- Deadline thực tế hết hạn đúng như cấu hình khi có mạng.

Các khẳng định đó cần tầng kiểm thử tích hợp riêng trong môi trường local hoặc môi trường được cấp quyền, với CA và danh tính thử nghiệm do người quản trị cung cấp. Không chuyển unit test thành lời gọi âm thầm tới dịch vụ sản xuất.

## 11. Quan sát và xử lý sự cố có kiểm soát

Nên ghi metric theo tên service/RPC, mã trạng thái, độ trễ và số lời gọi đang chạy. Phân biệt độ trễ lấy token, chờ kết nối ban đầu và thời gian RPC nếu chúng phục vụ các mục tiêu vận hành khác nhau.

Mã `x-request-id` trong ví dụ hỗ trợ tương quan nếu phía Java cũng ghi nhận nó. Nó không tự trở thành một trace phân tán và không phải bằng chứng danh tính. Nếu dùng tracing, cần cấu hình cơ chế truyền context nhất quán giữa Python, proxy và Java, đồng thời tránh ghi bí mật vào thuộc tính trace.

Không bật log toàn bộ metadata để tìm nguyên nhân lỗi xác thực. Nếu cần ghi nhận sự hiện diện của token, chỉ ghi một cờ có/không hoặc trạng thái provider đã được làm sạch theo chính sách dự án.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trong phạm vi được phép |
|---|---|---|
| Không import được `catalog_pb2` khi cài wheel | Include path hoặc layout packaging khác cây nguồn; bản chạy thiếu module sinh ra | Đối chiếu `-I contracts` với import `training.catalog.v1`, đưa module sinh ra vào wheel và kiểm tra import từ bản đã cài trong môi trường sạch |
| Channel không sẵn sàng rồi đổi sang kết nối không mã hóa | Sai đích, CA hoặc tên chứng thư; hạ bảo vệ làm lộ token thay vì sửa cấu hình | Giữ TLS, kiểm tra endpoint và tuyến mạng đã duyệt, chuỗi CA, tên và hạn chứng thư; sửa cấu hình được quản trị rồi kiểm thử lại đúng môi trường |
| RPC trả `UNIMPLEMENTED` | Gọi nhầm cổng REST/Spring MVC hoặc hợp đồng khác tên package/service/RPC | Đối chiếu đường dẫn `/training.catalog.v1.Catalog/GetProduct` và cấu hình gRPC endpoint với nhóm dịch vụ; không sửa mã sinh để che lệch hợp đồng |
| RPC trả `UNAUTHENTICATED` | Token thiếu, hết hạn hoặc metadata không theo hợp đồng; giữ token cố định trong closure kéo dài lỗi | Kiểm tra trạng thái provider và thời hạn mà không log token; lấy token theo từng RPC, dùng khóa `authorization` và cơ chế làm mới được cấp quyền |
| RPC trả `PERMISSION_DENIED` rồi thử danh tính khác | Danh tính không có quyền cho thao tác; thử tùy tiện không giải quyết chính sách và có thể vượt phạm vi được cấp | Dừng việc gọi thao tác đó, đối chiếu quyền được cấp cho danh tính hiện tại và báo lỗi nghiệp vụ đã làm sạch; chỉ đổi quyền qua quy trình quản trị |
| Nhiều `DEADLINE_EXCEEDED` và tăng timeout vô hạn | Bỏ qua độ trễ provider, hàng đợi hoặc tải service; request giữ tài nguyên quá ngân sách bên gọi | Đo riêng các giai đoạn, tính ngân sách còn lại bằng đồng hồ đơn điệu, đặt timeout hữu hạn và không tự retry lệnh ghi chưa có idempotency |
| Số kết nối tăng hoặc lỗi sau fork | Tạo channel theo request, thiếu đóng hoặc khởi tạo trước fork; gây thêm bắt tay và trạng thái tiến trình không phù hợp | Tạo một client theo worker sau fork, tái sử dụng trong tiến trình; ngừng nhận việc, chờ việc đang chạy rồi đóng channel khi shutdown |
| ASGI chậm đồng loạt | Gọi RPC đồng bộ hoặc provider token chặn event loop; các request khác bị đói thời gian chạy | Dùng `grpc.aio` và provider bất đồng bộ trong cùng loop, hoặc chuyển công việc đồng bộ sang thread theo framework; tạo/đóng client trong lifespan |

## Bài thực hành

Một ứng dụng Python dùng dịch vụ Catalog Java theo hợp đồng đã cho. Chỉ dùng fixture trong bộ nhớ:

1. **Đầu vào cục bộ:** dùng `make_client()` ở mục 10 với `product_id=""`. Viết kiểm thử kỳ vọng `ValueError`, provider token và stub đều không được gọi, transport được đóng đúng một lần khi thoát context.
2. **Phản hồi lệch hợp đồng nghiệp vụ:** stub trả `Product(product_id="other-product", display_name="Gia lap", available=False)` trong khi yêu cầu `demo-product-01`. Viết kiểm thử xác nhận từ chối bằng `ValueError`, stub đã được gọi một lần và không có `ProductView` được trả cho ứng dụng.
3. **Ngoại lệ khi đang dùng client:** cho `stub.GetProduct.side_effect = FixtureRpcError()` như mục 10 và dùng `close_transport` là mock. Viết kiểm thử xác nhận mã `UNAVAILABLE` vẫn truy cập được từ `CatalogCallError`, transport đóng một lần dù gọi thêm `close()` sau khối context, không có retry.
4. **Cấu hình mTLS không đủ cặp:** tạo `CatalogConfig` với `target="catalog.training.example:443"`, `ca_pem=b"fixture-ca"`, `client_certificate_chain=b"fixture-certificate"`, không có private key. Chỉ gọi `validate()` và viết kiểm thử `ValueError`. Nêu vì sao không cần tạo channel hoặc dùng chứng thư thật để kiểm tra trường hợp này.
5. **Ngân sách end-to-end:** một request HTTP có tổng ngân sách giả định 2,0 giây. Lấy token tốn 0,3 giây, xử lý trước RPC tốn 0,2 giây, cần giữ 0,2 giây để xử lý và trả phản hồi. Tính timeout RPC tối đa nếu không retry, rồi viết quy tắc cho trường hợp tổng thời gian đã dùng và phần dự phòng bằng hoặc vượt 2,0 giây.
6. **Thiết kế chính sách thử lại:** lập bảng quyết định cho ba tình huống giả định: `GetProduct` đọc dữ liệu gặp `UNAVAILABLE`; lệnh ghi `CreateOrder` chưa có idempotency gặp `DEADLINE_EXCEEDED`; lời gọi gặp `PERMISSION_DENIED`. Mỗi dòng nêu có tự retry không, điều kiện nếu được cân nhắc, và hành vi trả lỗi. Giải thích vì sao channel còn sẵn sàng không làm lệnh ghi an toàn để phát lại.

Không sử dụng token, chứng thư hay endpoint thật để làm bài tập.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Dùng `with client:` bao ngoài `self.assertRaises(ValueError)`, bên trong gọi `client.get_product("")`. Sau đó kiểm tra `token_provider.assert_not_called()`, `stub.GetProduct.assert_not_called()` và `close_transport.assert_called_once_with()`. Kiểm tra đầu vào đứng trước provider và stub nên không có lời gọi ngoài ranh giới cục bộ.
2. Gán phản hồi giả như đề, bắt `ValueError` khi gọi với `demo-product-01`, rồi kiểm tra `stub.GetProduct.assert_called_once()` và transport đã đóng. Client phát hiện mã không khớp sau RPC nhưng trước khi dựng `ProductView`, vì vậy không chuyển nhầm đối tượng sang tầng nghiệp vụ.
3. Bắt `CatalogCallError` bên ngoài `with client:`, so sánh `captured.exception.code` với `grpc.StatusCode.UNAVAILABLE`, gọi thêm `client.close()`, rồi xác nhận số lần gọi stub và đóng transport đều là một. `__exit__` đóng tài nguyên khi ngoại lệ thoát thân context; cờ `_closed` khiến lần đóng sau không lặp tác động.
4. Import `CatalogConfig`, tạo cấu hình đúng các byte fixture đã cho rồi dùng `self.assertRaises(ValueError)` quanh `config.validate()`. Certificate có mặt nhưng key là `None` làm `has_cert != has_key`; đây là kiểm tra tính đủ cặp, chưa phân tích PEM hay bắt tay TLS nên không cần mạng. Đạt kiểm tra đủ cặp cũng chưa chứng minh chứng thư hợp lệ.
5. Ngân sách RPC còn tối đa **1,3 giây**, tính bằng `2,0 - 0,3 - 0,2 - 0,2`. Nếu phần còn lại không dương thì không gọi stub, trả lỗi hết ngân sách theo hợp đồng của ứng dụng. Đây là trần lý thuyết theo dữ kiện giả định; triển khai thực tế phải đo thời gian đã trôi qua bằng đồng hồ đơn điệu rồi truyền ngân sách còn lại.
6. Bảng quyết định phù hợp như sau:

   | Tình huống | Quyết định và điều kiện | Hành vi khi không thực hiện được |
   |---|---|---|
   | Đọc gặp `UNAVAILABLE` | Client mẫu không tự retry; chỉ bổ sung khi hợp đồng cho phép đọc lặp, còn ngân sách, có giới hạn lần thử và backoff có ngẫu nhiên hóa | Trả `CatalogCallError` giữ mã trạng thái, không giấu số lần gọi |
   | Ghi chưa có idempotency gặp `DEADLINE_EXCEEDED` | Không tự retry vì trạng thái xử lý có thể chưa biết | Trả trạng thái kết quả chưa xác định theo thiết kế nghiệp vụ; cần cơ chế đối soát được cấp quyền trước khi ra quyết định tiếp |
   | Gặp `PERMISSION_DENIED` | Không retry với cùng yêu cầu và không thử danh tính khác để vượt quyền | Trả lỗi quyền đã làm sạch, xử lý qua chính sách cấp quyền |

   Hết deadline chỉ cho biết client không nhận kết quả kịp thời, không bảo đảm máy chủ chưa thực hiện lệnh. Channel sẵn sàng chỉ phản ánh trạng thái transport; muốn thử lại lệnh ghi cần ngữ nghĩa idempotency được thỏa thuận.

</details>

## Câu hỏi tự kiểm tra

1. `package` trong `.proto` và `java_package` khác nhau thế nào đối với đường dẫn RPC và import Python?
2. Vì sao `available=False` của scalar proto3 chưa đủ để kết luận bên gửi đã chủ động gán giá trị đó?
3. TLS, mTLS và bearer token trả lời ba câu hỏi danh tính hoặc quyền khác nhau nào?
4. Vì sao `channel_ready_future` thành công vẫn có thể theo sau bởi `UNAUTHENTICATED` hoặc `UNIMPLEMENTED`? Timeout chờ ready có thay thế timeout RPC không?
5. Provider token được gọi theo từng RPC có buộc phải liên hệ hệ thống cấp token ở mỗi lần không? Khi dùng chung nhiều luồng cần bảo đảm điều gì?
6. Vì sao một channel `grpc.aio` không nên được tạo trước rồi chuyển sang event loop khác, và gọi hàm đồng bộ bên trong coroutine gây hậu quả gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `package` tham gia tên service trên wire, ví dụ `/training.catalog.v1.Catalog/GetProduct`; `java_package` chỉ chi phối package Java sinh ra. Import Python được suy từ đường dẫn tệp dưới include path, nên đổi `java_package` không sửa được lỗi import Python.
2. Scalar proto3 không có presence tường minh trong khai báo thông thường sẽ đọc ra giá trị mặc định khi chưa được gán. Muốn phân biệt “không gửi” và “gửi false”, cần thiết kế presence như `optional` và xử lý tương ứng ở hai phía.
3. TLS xác minh máy chủ theo chuỗi tin cậy và tên đích, đồng thời mã hóa đường truyền; mTLS thêm chứng thư để máy chủ xác minh client. Token phục vụ danh tính ứng dụng theo chính sách service, còn quyền thực hiện RPC vẫn do máy chủ quyết định, không tự có chỉ vì TLS thành công.
4. Ready không chạy xác thực hay kiểm tra tồn tại của từng phương thức. Token có thể không được chấp nhận và service có thể không đăng ký RPC; timeout khởi động và timeout RPC áp dụng cho hai giai đoạn khác nhau nên đều cần được cân nhắc riêng.
5. Không. Provider có thể trả token còn hạn từ cache và chỉ làm mới theo chính sách; gọi provider mỗi RPC không đồng nghĩa làm mới mỗi RPC. Provider phải an toàn đa luồng và điều phối làm mới để tránh nhiều lời gọi cùng dồn tới hệ thống cấp token.
6. Đối tượng AsyncIO gắn với ngữ cảnh thread/event loop sở hữu nó, không có đặc tính chia sẻ như channel đồng bộ. Gọi hàm chặn trong coroutine sẽ chặn loop và làm các request khác cùng chậm; tạo client trong lifespan đúng loop và dùng I/O bất đồng bộ hoặc chuyển phần đồng bộ sang thread theo framework.

</details>

## Checklist trước khi xuất bản

- [ ] Hợp đồng Python và Java thống nhất package/service/RPC, số hiệu trường và ngữ nghĩa `NOT_FOUND` hoặc presence cần dùng.
- [ ] Stub được sinh bằng bộ công cụ/runtime tương thích; wheel đã chứa module và import được từ môi trường sạch.
- [ ] Factory chỉ dùng endpoint được cấp quyền, CA tin cậy và xác minh tên máy chủ; không tắt TLS hoặc ghi đè tên để né lỗi.
- [ ] Cấu hình mTLS được kiểm tra đủ cặp certificate/key; nguồn bí mật và quy trình xoay được quản trị, không chứa khóa thật trong mã.
- [ ] Provider token có chính sách hết hạn/làm mới, không chặn vô hạn và gửi metadata đúng khóa theo mỗi RPC.
- [ ] Mọi RPC có timeout hữu hạn trong ngân sách end-to-end; hết ngân sách thì không bắt đầu lời gọi mới.
- [ ] Mã lỗi được ánh xạ có kiểm soát; retry nếu có được giới hạn, không chồng tầng và không phát lại lệnh ghi thiếu idempotency.
- [ ] Channel được tạo đúng vòng đời sau fork hoặc trong đúng loop; shutdown ngừng nhận việc trước khi đóng transport.
- [ ] Fixture bao phủ đầu vào sai, phản hồi lệch mã, lỗi RPC, token sai và đóng lặp; không âm thầm gọi mạng hoặc dùng thông tin thật.
- [ ] Log, metric và trace đủ truy vết mã tương quan nhưng không chứa token, private key, toàn bộ metadata hay chi tiết lỗi nội bộ chưa làm sạch.

## Tổng kết

Một client gRPC Python gọi Java đáng tin cậy cần có hợp đồng chung và tập phiên bản sinh mã/runtime tương thích. TLS xác minh máy chủ, mTLS bổ sung danh tính client khi được yêu cầu, còn metadata và chính sách phía máy chủ quyết định quyền ứng dụng.

Tạo channel theo vòng đời ứng dụng, tái sử dụng hợp lý, đặt deadline cho mỗi RPC và đóng tài nguyên có chủ đích. Chọn client đồng bộ cho luồng làm việc đồng bộ, `grpc.aio` cho luồng bất đồng bộ phù hợp. Dùng fixture để kiểm tra logic cục bộ, và chỉ dùng môi trường tích hợp được cấp quyền để xác nhận đường truyền, chứng thư và khả năng tương tác với Java.

## Tài liệu tham khảo

1. [gRPC Python: Basics tutorial](https://grpc.io/docs/languages/python/basics/) — Tra cứu hợp đồng service, sinh mã và cách sử dụng stub cho các kiểu RPC Python.
2. [gRPC: Authentication](https://grpc.io/docs/guides/auth/) — Tra cứu TLS, danh tính qua chứng thư và sự phân biệt channel credentials với call credentials.
3. [gRPC Python API](https://grpc.github.io/grpc/python/grpc.html) — Tra chữ ký `secure_channel`, `ssl_channel_credentials`, timeout, metadata, mã lỗi và thao tác đóng channel đồng bộ.
4. [gRPC AsyncIO API](https://grpc.github.io/grpc/python/grpc_asyncio.html) — Tra channel bất đồng bộ, `channel_ready`, `close` và giới hạn sử dụng đối tượng AsyncIO theo thread.
5. [Protocol Buffers: Language Guide (proto 3)](https://protobuf.dev/programming-guides/proto3/) — Tra giá trị mặc định, field presence, số hiệu trường và quy tắc tiến hóa hợp đồng dùng chung giữa Java và Python.
