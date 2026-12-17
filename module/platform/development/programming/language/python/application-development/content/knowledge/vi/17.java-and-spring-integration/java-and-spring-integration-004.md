# Quản lý tệp .proto dùng chung, sinh mã Python client bằng grpcio-tools và giữ phiên bản hợp đồng tương thích

> **Trọng tâm bài học:** Quản lý một nguồn `.proto` dùng chung để sinh Python client gọi đúng API gRPC của Java/Spring, đồng thời truy vết được nguồn hợp đồng và bộ công cụ sinh mã. **Nguyên tắc cốt lõi:** Giữ artifact đã phát hành bất biến và kiểm thử cả hai chiều phiên bản, vì giải mã thành công chưa bảo đảm đúng định danh RPC, API mã nguồn hay ý nghĩa nghiệp vụ.

## Mục tiêu học tập

- Tổ chức nguồn `.proto` dùng chung mà không tạo nhiều bản sao lệch nhau giữa Java và Python.
- Phân biệt protobuf package, Java package và đường dẫn import Python bằng các tên trong hợp đồng mẫu.
- Sinh mã bằng `python -m grpc_tools.protoc`, đưa mã sinh vào ứng dụng và tái tạo nó từ môi trường đã khóa phiên bản.
- Kiểm chứng riêng tương thích dữ liệu trên đường truyền, tương thích mã nguồn và tương thích nghiệp vụ.
- Lập thứ tự triển khai, kiểm thử chéo phiên bản và xử lý việc thu hồi một bản phát hành hợp đồng.

Trong hệ thống có dịch vụ Java/Spring và ứng dụng Python, hợp đồng gRPC không phải là một lớp Java để Python mô phỏng lại. Hợp đồng nằm trong các tệp `.proto`: chúng mô tả thông điệp, kiểu dữ liệu, tên dịch vụ và phương thức RPC. Java và Python sinh mã từ cùng một nguồn mô tả đó, rồi trao đổi dữ liệu theo định dạng Protocol Buffers trên gRPC.

Bài học này xây dựng một hợp đồng tra cứu sản phẩm, sinh Python client và kiểm thử bằng máy chủ giả lập trên máy cá nhân. Mục tiêu là đưa hợp đồng vào quy trình phát triển ứng dụng: quản lý nguồn, quản lý phụ thuộc, gọi API có thời hạn chờ, kiểm thử và phát hành thay đổi mà không buộc mọi dịch vụ nâng cấp cùng lúc.

## 1. Chọn một nguồn sự thật cho hợp đồng

Một lỗi thường gặp là đặt `catalog.proto` trong dự án Spring, rồi sao chép thủ công sang dự án Python. Khi Java thêm trường hoặc đổi tên RPC, Python có thể tiếp tục sinh mã từ một bản cũ mà không ai nhận ra. Tên tệp giống nhau không bảo đảm nội dung giống nhau.

Có thể dùng một trong hai cách tổ chức:

| Cách tổ chức | Khi phù hợp | Điều cần giữ |
| --- | --- | --- |
| Một thư mục hợp đồng trong monorepo | Java, Python và hợp đồng được quản lý trong cùng kho mã | Mỗi bản dựng chỉ lấy nguồn tại một commit xác định |
| Một kho hợp đồng riêng | Nhiều nhóm hoặc nhiều kho ứng dụng cùng sử dụng API | Phát hành gói nguồn `.proto` bất biến, có phiên bản và checksum |

Trong cả hai cách, xác định rõ nhóm sở hữu dịch vụ, người duyệt thay đổi hợp đồng và các bên tiêu thụ cần chạy kiểm thử. Không sửa một tệp trong gói đã phát hành rồi giữ nguyên số phiên bản. Nếu phát hiện sai, tạo bản phát hành mới.

Một mô hình phát hành dễ truy vết gồm:

```mermaid
flowchart TD
    A["Nguồn hợp đồng tại commit xác định"] --> B["Gói nguồn .proto bất biến"]
    B --> C["Sinh mã Java bằng công cụ đã khóa"]
    B --> D["Sinh mã Python bằng grpcio-tools đã khóa"]
    C --> E["Artifact Java riêng"]
    D --> F["Wheel Python riêng"]
    E --> G["Dịch vụ Spring"]
    F --> H["Ứng dụng Python"]
    H --> I["Kiểm thử tích hợp chéo phiên bản"]
    G --> I
```

Hai artifact có thể được xuất bản vào hai hệ thống quản lý gói khác nhau, nhưng phải chỉ về cùng nguồn hợp đồng. Không yêu cầu phiên bản thư viện gRPC Java phải có cùng số với gRPC Python. Yêu cầu là mã sinh và runtime của từng ngôn ngữ tương thích, đồng thời hai phía tuân theo cùng hợp đồng RPC.

Để dựng lại một client, cần biết ít nhất ba thứ: phiên bản nguồn hợp đồng, phiên bản bộ sinh mã và tập phiên bản runtime. Chỉ ghi “đang dùng proto v1” là chưa đủ.

## 2. Thiết kế hợp đồng mẫu và bố trí thư mục

Giả sử dịch vụ Spring cung cấp API đọc sản phẩm. Trong bài thực hành, giá được biểu diễn bằng số nguyên theo đơn vị nhỏ nhất của đồng tiền; fixture `USD` dùng đơn vị cent. Đây là quy ước nghiệp vụ của ví dụ, không phải quy tắc rằng mọi đồng tiền đều chia thành 100 đơn vị nhỏ.

Từ thư mục gốc kho hợp đồng, dùng cấu trúc sau:

```text
catalog-contracts/
├── proto/
│   └── catalog_contracts/
│       └── v1/
│           └── catalog.proto
├── python/
│   └── src/
│       └── catalog_contracts/
│           ├── __init__.py
│           └── v1/
│               └── __init__.py
├── client.py
└── tests/
    └── test_catalog_client.py
```

Nội dung `proto/catalog_contracts/v1/catalog.proto`:

```proto
syntax = "proto3";

package acme.catalog.v1;

option java_package = "com.example.contracts.catalog.v1";
option java_multiple_files = true;
option java_outer_classname = "CatalogProto";

service CatalogService {
  rpc GetProduct(GetProductRequest) returns (Product);
}

message GetProductRequest {
  string id = 1;
}

message Product {
  string id = 1;
  string name = 2;
  int64 price_minor = 3;
  string currency = 4;
  optional string description = 5;
}
```

Các tên trên có những vai trò khác nhau:

| Thành phần | Giá trị trong ví dụ | Tác dụng |
| --- | --- | --- |
| Protobuf package | `acme.catalog.v1` | Không gian tên của message và service trong hợp đồng |
| Tên đầy đủ của service | `acme.catalog.v1.CatalogService` | Tham gia định danh RPC trên đường truyền |
| Java package | `com.example.contracts.catalog.v1` | Không gian tên lớp Java được sinh |
| Đường dẫn proto tính từ import root | `catalog_contracts/v1/catalog.proto` | Quyết định vị trí module Python được sinh |
| Python import | `catalog_contracts.v1.catalog_pb2` | Đường dẫn module Python sử dụng khi chạy |

`option java_package` không thay đổi Python import. `package acme.catalog.v1` cũng không tự tạo một thư mục Python tên `acme/catalog/v1`. Với công cụ sinh Python đang dùng trong bài, đường dẫn tệp tính từ `-I` mới là điểm quyết định cách bố trí module đầu ra.

Tên RPC đầy đủ của ví dụ tương ứng với đường dẫn:

```text
/acme.catalog.v1.CatalogService/GetProduct
```

Đổi protobuf package, tên service hoặc tên method có thể làm client cũ gọi vào một RPC không còn tồn tại, dù các message vẫn giữ nguyên các trường.

### Vì sao dùng optional cho description?

Với trường scalar thông thường trong proto3, giá trị mặc định không cho biết người gửi có chủ động gửi giá trị đó hay không. Chẳng hạn, chuỗi rỗng và không có giá trị đều có thể được ứng dụng quan sát như `""`.

`optional string description` cho phép phân biệt “chưa cung cấp mô tả” và “đã cung cấp mô tả rỗng”:

```python
from catalog_contracts.v1 import catalog_pb2

missing = catalog_pb2.Product(id="SKU-001")
explicit_empty = catalog_pb2.Product(id="SKU-001", description="")

assert not missing.HasField("description")
assert explicit_empty.HasField("description")
```

Không gọi `HasField("name")` cho trường `string name` thông thường trong ví dụ để hỏi về presence; trường đó không được khai báo có explicit presence. Chọn `optional` theo nhu cầu nghiệp vụ, không phải chỉ để mọi trường trông giống nhau.

## 3. Sinh mã Python bằng grpcio-tools

### 3.1. Thử nghiệm cục bộ và khóa công cụ

Các lệnh dưới đây dành cho shell kiểu POSIX, chạy tại thư mục `catalog-contracts`. Với Windows, dùng đường dẫn Python trong virtual environment tương ứng.

Lần đầu khám phá công cụ trong một môi trường sạch:

```bash
python -m venv .venv-codegen
. .venv-codegen/bin/activate
python -m pip install grpcio-tools
python -m pip freeze > requirements-codegen.lock
```

Lệnh cài không có số phiên bản ở đây chỉ phục vụ bước khởi tạo thực hành. Không dùng nó làm bước “lấy bản mới nhất” trong mọi lần phát hành. Sau khi đã chọn và kiểm thử bộ công cụ, lưu tệp khóa cùng thay đổi hợp đồng. `pip freeze` ghi các phiên bản đã cài, nhưng tự nó không tạo khóa kèm hash hay bảo đảm tái lập trên mọi hệ điều hành. Với quy trình phát hành, dùng cơ chế khóa và kiểm tra tính toàn vẹn phù hợp với hệ thống xây dựng của nhóm.

Những lần dựng tiếp theo dùng tập phụ thuộc đã kiểm thử, thay vì tự giải lại các bản mới:

```bash
python -m pip install -r requirements-codegen.lock
```

Một môi trường sạch riêng cho code generation tránh trộn phụ thuộc công cụ với toàn bộ phụ thuộc ứng dụng. Khi nâng `grpcio-tools`, xem lại cả các phụ thuộc đi kèm như `protobuf` và `grpcio`, rồi sinh lại và kiểm thử. Không giả định số phiên bản của trình biên dịch protobuf, gói `protobuf` và mọi thư viện gRPC luôn có cùng cách đánh số.

### 3.2. Chạy trình sinh mã

Tạo thư mục đích và các tệp khởi tạo package:

```bash
mkdir -p python/src/catalog_contracts/v1
# Hai tệp này là phần tổ chức package của dự án, không phải đầu ra protoc.
touch python/src/catalog_contracts/__init__.py
touch python/src/catalog_contracts/v1/__init__.py

python -m grpc_tools.protoc \
  -I proto \
  --python_out=python/src \
  --grpc_python_out=python/src \
  proto/catalog_contracts/v1/catalog.proto
```

Ý nghĩa từng tham số:

- `-I proto`: thư mục gốc để phân giải đường dẫn tệp nguồn và các câu `import` trong `.proto`.
- `--python_out`: sinh lớp message và descriptor Python.
- `--grpc_python_out`: sinh stub client và phần hỗ trợ triển khai service gRPC Python.
- Đối số cuối: tệp nguồn cần sinh mã, không phải một URL hay tên package.

Kết quả chính:

```text
python/src/catalog_contracts/v1/catalog_pb2.py
python/src/catalog_contracts/v1/catalog_pb2_grpc.py
```

`catalog_pb2.py` chứa các lớp như `Product` và `GetProductRequest`. `catalog_pb2_grpc.py` chứa `CatalogServiceStub`, lớp nền servicer và hàm đăng ký servicer với server. Không chỉnh tay các tệp này. Lần sinh tiếp theo có thể ghi đè chúng, và bản sửa tay sẽ khiến mã không còn được giải thích bởi nguồn `.proto`.

Nếu tách kiểu dùng chung sang một tệp khác, chẳng hạn `catalog_contracts/v1/money.proto`, hãy dùng import tính từ cùng root:

```proto
import "catalog_contracts/v1/money.proto";
```

Đưa cả các tệp `.proto` do nhóm sở hữu và cần đóng gói vào lệnh sinh mã. Việc một tệp được import để biên dịch không đồng nghĩa mọi module Python tương ứng của nó đã được tạo trong thư mục đầu ra. Các kiểu chuẩn hoặc phụ thuộc từ bên ngoài cần có đường dẫn include và runtime/gói mã sinh tương ứng theo cách đóng gói đã chọn; không tự sao chép lẫn nhiều phiên bản của chúng vào dự án.

Đổi `-I proto` thành một thư mục sâu hơn có thể làm module đầu ra mất phần đường dẫn `catalog_contracts/v1`. Vì vậy hãy chuẩn hóa lệnh sinh mã từ một thư mục gốc cố định, không sửa import của `_pb2_grpc.py` để chữa hậu quả của việc gọi sai root.

### 3.3. Đưa mã sinh vào ứng dụng

Để thử ngay từ mã nguồn:

```bash
export PYTHONPATH="$PWD/python/src${PYTHONPATH:+:$PYTHONPATH}"
python -c "from catalog_contracts.v1 import catalog_pb2; print(catalog_pb2.GetProductRequest(id='SKU-001'))"
```

Khi phát hành thực tế, nên đóng gói thư mục `python/src` thành một wheel riêng, ví dụ distribution `acme-catalog-contracts`, và cho ứng dụng cài wheel đó. Tên distribution không bắt buộc giống tên import: ứng dụng vẫn import `catalog_contracts.v1`.

Chọn một chính sách rõ ràng:

- **Commit mã sinh:** người dùng kho mã đọc được thay đổi của API Python; CI sinh lại bằng công cụ đã khóa và yêu cầu không có chênh lệch.
- **Sinh trong pipeline phát hành:** kho lưu nguồn `.proto`, pipeline tạo wheel từ nguồn và công cụ đã khóa; ứng dụng cài artifact, không tự chạy protoc mỗi lần khởi động.

Không vừa commit mã sinh, vừa cho từng ứng dụng tự sinh bằng bất kỳ phiên bản công cụ nào. Nếu nhiều dịch vụ dùng wheel hợp đồng, hãy tránh để một distribution khác cũng ghi đè cùng các tệp `catalog_contracts/v1/*` trong một môi trường Python.

Metadata của wheel cần công bố phụ thuộc runtime `grpcio` và `protobuf` với phạm vi đã kiểm thử. Khóa của ứng dụng tiêu thụ chọn phiên bản cụ thể trong phạm vi đó. Chỉ kiểm tra thành công ở môi trường codegen chưa chứng minh wheel chạy được với phiên bản runtime tối thiểu mà bạn công bố.

## 4. Sản phẩm mẫu: client và kiểm thử bằng fixture trên loopback

**Kịch bản đầu-cuối:** Nhóm Java/Spring sở hữu `CatalogService`; nhóm Python cần đọc sản phẩm từ cùng hợp đồng đã nêu ở mục 2. Đầu vào của lượt kiểm thử là `SKU-001`, fixture trả `price_minor=12345`, `currency="USD"` và không cung cấp `description`; mã `MISSING` phải nhận `NOT_FOUND`, còn ID rỗng bị chặn trước RPC. Sản phẩm hoàn chỉnh gồm nguồn `.proto`, hai module được sinh ở mục 3, `client.py` và tệp kiểm thử dưới đây. Không cần dịch vụ Spring thật để kiểm tra luồng cục bộ này.

Tạo `client.py` ở thư mục gốc:

```python
import grpc

from catalog_contracts.v1 import catalog_pb2, catalog_pb2_grpc


def get_product(channel: grpc.Channel, product_id: str):
    if not product_id:
        raise ValueError("product_id must not be empty")

    stub = catalog_pb2_grpc.CatalogServiceStub(channel)
    return stub.GetProduct(
        catalog_pb2.GetProductRequest(id=product_id),
        timeout=2.0,
    )
```

`timeout=2.0` đặt deadline cho lời gọi, không phải một giá trị kinh doanh cố định cho mọi hệ thống. Hãy chọn deadline theo ngân sách thời gian của ứng dụng. Không bỏ deadline chỉ vì thử nghiệm localhost phản hồi nhanh.

Trong ứng dụng thật, tái sử dụng channel thay vì tạo một channel cho từng request. Nếu dự án dùng ASGI và luồng xử lý bất đồng bộ, cân nhắc `grpc.aio` và `await` với stub phù hợp; không đưa client đồng bộ gây chặn trực tiếp vào event loop.

Ví dụ cách sử dụng khi một dịch vụ phát triển cục bộ đang nghe ở cổng 50051:

```python
import grpc

from client import get_product

with grpc.insecure_channel("127.0.0.1:50051") as channel:
    try:
        product = get_product(channel, "SKU-001")
        print(product.id, product.price_minor, product.currency)
    except grpc.RpcError as error:
        if error.code() == grpc.StatusCode.NOT_FOUND:
            print("Không tìm thấy sản phẩm")
        else:
            raise
```

`insecure_channel` chỉ dùng cho fixture hoặc dịch vụ loopback trong bài. Khi đi qua mạng thực tế, cấu hình channel bảo mật và xác thực theo môi trường. Không ghi thông tin xác thực vào hợp đồng `.proto`, mã sinh hay log lỗi.

### Fixture không cần khởi động Spring

Để thử luồng mã sinh và lời gọi Python, tạo `tests/test_catalog_client.py`:

```python
from concurrent.futures import ThreadPoolExecutor

import grpc
import pytest

from catalog_contracts.v1 import catalog_pb2, catalog_pb2_grpc
from client import get_product


class LocalCatalog(catalog_pb2_grpc.CatalogServiceServicer):
    def GetProduct(self, request, context):
        if request.id != "SKU-001":
            context.abort(grpc.StatusCode.NOT_FOUND, "unknown product")

        return catalog_pb2.Product(
            id="SKU-001",
            name="Local fixture",
            price_minor=12345,
            currency="USD",
        )


@pytest.fixture
def channel():
    with ThreadPoolExecutor(max_workers=2) as executor:
        server = grpc.server(executor)
        catalog_pb2_grpc.add_CatalogServiceServicer_to_server(
            LocalCatalog(), server
        )
        port = server.add_insecure_port("127.0.0.1:0")
        assert port != 0, "cannot bind loopback port"
        server.start()
        try:
            with grpc.insecure_channel(f"127.0.0.1:{port}") as local_channel:
                grpc.channel_ready_future(local_channel).result(timeout=3)
                yield local_channel
        finally:
            server.stop(0).wait()


def test_get_product(channel):
    product = get_product(channel, "SKU-001")
    assert product.id == "SKU-001"
    assert product.price_minor == 12345
    assert product.currency == "USD"
    assert not product.HasField("description")


def test_missing_product(channel):
    with pytest.raises(grpc.RpcError) as caught:
        get_product(channel, "MISSING")
    assert caught.value.code() == grpc.StatusCode.NOT_FOUND


def test_optional_description_presence():
    product = catalog_pb2.Product(id="SKU-001")
    assert not product.HasField("description")
    product.description = ""
    assert product.HasField("description")
    product.ClearField("description")
    assert not product.HasField("description")


def test_empty_id_is_rejected_before_rpc(channel):
    with pytest.raises(ValueError, match="product_id"):
        get_product(channel, "")
```

Trong môi trường thực hành đã cài runtime và đã đặt `PYTHONPATH` như trên:

```bash
python -m pip install pytest
python -m pytest -q
```

Bổ sung `pytest` vào tập phụ thuộc kiểm thử đã khóa của dự án khi đưa vào CI. Kết quả mong đợi là bốn kiểm thử thành công. Các kiểm thử này xác minh mã Python được sinh, serialization, vòng đời channel và một lỗi nghiệp vụ gRPC. Chúng **không** chứng minh server Java/Spring đã đăng ký đúng service hoặc hợp đồng mới tương thích với mọi bản cũ.

### Phân tích lựa chọn thiết kế và nhánh ngoại lệ

1. **Nhận channel từ bên ngoài:** `get_product` chỉ tạo stub và request, còn bên gọi quản lý vòng đời channel. Vì vậy ứng dụng có thể tái sử dụng kết nối, còn kiểm thử đưa channel loopback vào mà không sửa mã client.
2. **Dùng cổng động trên loopback:** fixture bind `127.0.0.1:0` rồi lấy cổng thực tế và chờ channel sẵn sàng. Cách này tránh phụ thuộc cổng 50051 đang trống, giảm lỗi khi chạy nhiều bài kiểm thử trên cùng máy và không mở fixture ra mạng ngoài.
3. **Tách presence khỏi nội dung chuỗi:** kiểm thử phân biệt thiếu `description`, có chuỗi rỗng và đã `ClearField`. Điều này kiểm chứng đúng lựa chọn `optional`, thay vì chỉ kiểm tra một giá trị chuỗi vốn không diễn đạt đủ ý nghĩa nghiệp vụ.
4. **Deadline và dọn tài nguyên có giới hạn:** RPC có `timeout=2.0`, chờ kết nối có timeout riêng và khối `finally` dừng server. Một fixture không phản hồi vì lỗi sẽ không khiến bài kiểm thử chờ RPC vô hạn; thời hạn chờ kết nối không thay thế deadline của từng RPC.

**Nhánh ngoại lệ đã có đầu ra kiểm chứng:** Với `MISSING`, server gọi `context.abort` và kiểm thử khẳng định mã `NOT_FOUND`, không biến lỗi thành một `Product` rỗng có vẻ hợp lệ. Với ID `""`, client ném `ValueError` trước khi gọi stub. Nếu cổng loopback không bind được, fixture thất bại ngay ở `assert port != 0`; đây là lỗi thiết lập kiểm thử, không được báo nhầm thành sản phẩm không tồn tại.

Bên Java, sinh mã từ đúng nguồn `.proto` đó, triển khai API service đã sinh và đăng ký implementation bằng cơ chế của thư viện tích hợp gRPC mà ứng dụng Spring đã chọn. Chỉ có một Spring REST controller không tự tạo ra endpoint gRPC. Trước khi phát hành, chạy thêm kiểm thử Python gọi server Java thật trong môi trường kiểm thử, dùng cùng dữ kiện `SKU-001`, `12345`, `USD` và trường hợp `NOT_FOUND`.

## 5. Tương thích không chỉ có một nghĩa

Một thay đổi có thể đọc được ở mức nhị phân nhưng vẫn phá ứng dụng. Đánh giá riêng các lớp sau:

1. **Tương thích dữ liệu nhị phân:** bên nhận có giải mã được thông điệp không?
2. **Tương thích định danh RPC:** client có gọi được đúng service và method không?
3. **Tương thích mã nguồn:** mã ứng dụng có còn import, truy cập trường và gọi API sinh mã như trước không?
4. **Tương thích nghiệp vụ:** đơn vị, ý nghĩa, giá trị mặc định và quy tắc kiểm tra có còn phù hợp không?
5. **Tương thích runtime:** wheel mã sinh có import và chạy được với `grpcio`, `protobuf` trong môi trường ứng dụng không?

Bảng dưới đây áp dụng cho hợp đồng protobuf nhị phân; nếu hệ thống còn dùng JSON mapping hoặc gateway HTTP, phải đánh giá riêng bề mặt JSON/HTTP đó.

| Thay đổi | Đánh giá và cách xử lý |
| --- | --- |
| Thêm trường bằng một số mới | Thường tương thích nhị phân, nhưng bên nhận phải xử lý được lúc trường vắng mặt |
| Đổi tên trường nhưng giữ số | Có thể giữ cách đọc nhị phân, nhưng làm đổi API sinh mã và có thể đổi tên JSON; không coi là thay đổi vô hại |
| Đổi số trường | Không phải đổi nhãn; dữ liệu có thể bị hiểu sai hoặc không vào trường mong đợi |
| Dùng lại số của một trường đã xóa | Nguy hiểm vì dữ liệu cũ có thể bị diễn giải theo nghĩa mới; phải tránh |
| Đổi kiểu trường | Không làm tùy tiện, kể cả khi hai kiểu có wire type giống nhau; ưu tiên thêm trường mới |
| Đổi trường đơn sang repeated, đổi cấu trúc oneof | Có thể thay đổi cách đọc và hành vi ứng dụng; cần thiết kế di trú cụ thể |
| Đổi protobuf package hoặc tên RPC | Có thể phá định danh RPC, cần API mới và giai đoạn chuyển tiếp |
| Đổi `price_minor` từ cent sang đơn vị tiền chính | Có thể không gây lỗi giải mã nhưng làm sai tiền; đây là thay đổi phá vỡ nghiệp vụ |
| Thêm RPC | Client cũ vẫn có thể dùng RPC cũ; client mới gọi RPC mới trên server cũ có thể nhận `UNIMPLEMENTED` |
| Siết kiểm tra một trường cũ | Có thể khiến request trước đây hợp lệ bị từ chối, dù `.proto` không đổi |

### 5.1. Giữ số trường và giữ tên đã bỏ

Field number là định danh quan trọng của trường trong dữ liệu protobuf. Không đánh số lại cho đẹp sau khi đã phát hành.

Nếu một phiên bản API được phép bỏ trường `legacy_code` trước đây dùng số 9, đánh dấu cả số và tên là không được dùng lại:

```proto
message ExampleAfterRemoval {
  reserved 9;
  reserved "legacy_code";

  string id = 1;
}
```

Đây là ví dụ minh họa độc lập, không thay thế `Product` của bài. `reserved` giúp ngăn tái sử dụng nhưng không làm việc xóa trường trở thành tương thích với mã nguồn hay nghiệp vụ của client cũ. Thông thường, giữ trường cũ trong thời gian chuyển tiếp và đánh dấu deprecated trước:

```proto
string legacy_code = 9 [deprecated = true];
```

Không vừa khai báo trường số 9 vừa `reserved 9` trong cùng message. `deprecated` cũng không tự động ngăn client gửi trường hoặc tự chuyển dữ liệu sang trường thay thế.

### 5.2. Thêm trường nhưng không bắt client cũ phải biết ngay

Giả sử bản hợp đồng tiếp theo thêm vào `Product`:

```proto
optional string brand = 6;
```

Client cũ không biết `brand` vẫn cần đọc và sử dụng được `id`, `name`, `price_minor`, `currency`. Client mới gặp server cũ phải có hành vi rõ ràng khi `brand` không hiện diện, chẳng hạn hiển thị “Chưa có thương hiệu”.

Không triển khai server mới rồi lập tức bắt mọi request cũ phải có một trường mới mà client cũ không thể gửi. Proto3 không có trường `required`, nhưng một quy tắc bắt buộc trong mã nghiệp vụ vẫn có thể phá tương thích.

Với enum, dành giá trị 0 cho trạng thái không xác định khi thiết kế và quy định cách xử lý giá trị mà client chưa biết. Trong proto3, giá trị enum số chưa biết có thể xuất hiện khi server mới gửi cho client cũ. Không để logic hiển thị, tên enum hoặc nhánh xử lý giả định rằng tập giá trị mã nguồn cũ là đầy đủ. Tên `UNSPECIFIED` bằng 0 và một số enum chưa biết từ tương lai không nhất thiết là cùng một tình huống nghiệp vụ.

### 5.3. Không dựa vào chuyển đổi JSON để giữ nguyên hợp đồng nhị phân

Các runtime protobuf có hỗ trợ unknown fields cho trao đổi nhị phân trong nhiều trường hợp, nhưng không nên dựa vào một bước chuyển message sang dictionary/JSON rồi dựng lại để giữ nguyên tất cả dữ liệu chưa biết. Một gateway hoặc đoạn mã chỉ chép các trường đã biết có thể làm mất trường mới. Kiểm thử đúng đường đi thực tế, gồm cả các tầng trung gian nếu có.

## 6. Phiên bản hợp đồng và thứ tự triển khai

Phân biệt các loại phiên bản:

| Loại | Ví dụ minh họa | Khi nào thay đổi |
| --- | --- | --- |
| Namespace API | `acme.catalog.v1` | Tạo namespace mới khi cần một API phá vỡ tương thích |
| Bản phát hành hợp đồng | `1.3.0` | Mỗi lần phát hành tập nguồn `.proto` |
| Bản phát hành wheel | `1.3.0`, hoặc một bản vá riêng được truy vết | Khi phát hành mã Python, metadata hoặc sửa đóng gói |
| Bộ công cụ sinh mã | Tập phiên bản trong khóa codegen | Khi nâng compiler/plugin và các phụ thuộc liên quan |
| Ứng dụng tiêu thụ | Phiên bản của dịch vụ Python hoặc Spring | Khi triển khai mã ứng dụng |

Các số trong bảng chỉ minh họa cách đặt phiên bản, không chỉ phiên bản mới nhất của công cụ nào. Không đổi package `v1` thành `v1_3` cho mỗi lần thêm trường. Một namespace ổn định giúp nhiều bản triển khai cùng tồn tại.

Nếu nhóm dùng Semantic Versioning, hãy ghi rõ điều gì được tính là phá vỡ tương thích: cả mã nguồn, định danh RPC và hành vi nghiệp vụ, không chỉ khả năng parse. Nâng công cụ sinh mã cũng có thể thay đổi yêu cầu runtime của wheel, ngay cả khi nguồn `.proto` giữ nguyên.

### Trường hợp thay đổi có tính bổ sung

Ví dụ thêm `brand` là trường phản hồi không bắt buộc:

1. Sửa hợp đồng, thêm số trường mới và mô tả hành vi khi thiếu.
2. Kiểm thử chéo và phát hành nguồn hợp đồng, artifact Java, wheel Python.
3. Triển khai server có thể trả trường mới, nhưng vẫn giữ hành vi các trường cũ.
4. Nâng client để sử dụng trường mới với fallback khi gặp server chưa nâng cấp.
5. Theo dõi các phiên bản còn chạy trước khi dỡ bỏ bất kỳ hành vi chuyển tiếp nào.

Thứ tự có thể linh hoạt nếu thay đổi thực sự chịu được cả hai chiều. Tuy nhiên, client mới chỉ được phụ thuộc vào RPC mới sau khi những server mà nó có thể gặp đã hỗ trợ RPC đó, hoặc đã có xử lý `UNIMPLEMENTED` phù hợp và được kiểm thử.

### Trường hợp cần thay đổi phá vỡ

Nếu phải đổi mô hình giá hoặc cách định danh sản phẩm mà không thể giữ API cũ:

- Tạo API `acme.catalog.v2` và đường dẫn nguồn riêng, không lặng lẽ thay ý nghĩa của `v1`.
- Cho server hỗ trợ song song `v1` và `v2` trong khoảng chuyển tiếp đã thống nhất.
- Di trú từng client, xác nhận phiên bản sử dụng bằng dữ liệu vận hành phù hợp.
- Chỉ ngừng `v1` sau khi các bên tiêu thụ đã chuyển và có kế hoạch quay lui.

Quay lui không phải xóa một tag hoặc ghi đè wheel cũ. Giữ artifact bất biến, ghim ứng dụng về bản còn dùng được, đồng thời kiểm tra server phiên bản trước có xử lý được các request mà client mới đã bắt đầu tạo hay không. Nếu thay đổi đã tác động dữ liệu lưu trữ, cần cả phương án tương thích dữ liệu, không chỉ đổi lại dependency.

## 7. Đưa kiểm tra hợp đồng vào CI

Pipeline hợp đồng nên chặn lỗi trước khi artifact đến ứng dụng:

1. **Lấy đúng nguồn:** checkout commit/tag bất biến, lấy đúng các dependency `.proto` đã khóa.
2. **Kiểm tra cấu trúc và khả năng biên dịch:** xác thực import root, cú pháp và các message/service trên toàn bộ tập nguồn được phát hành.
3. **So sánh với bản đã phát hành:** phát hiện đổi số trường, dùng lại số, thay tên RPC hoặc các thay đổi phá vỡ chính sách đã chọn. Một công cụ so sánh schema không thay thế việc đọc thay đổi ngữ nghĩa.
4. **Sinh mã bằng môi trường đã khóa:** nếu commit mã sinh, sinh trong vùng dựng tạm và so sánh với nội dung đã commit; nếu sinh lúc phát hành, lưu dấu vết phiên bản công cụ trong thông tin build.
5. **Kiểm thử wheel trong môi trường sạch:** cài artifact như ứng dụng sẽ cài, không dựa vào `PYTHONPATH` từ checkout để che lỗi thiếu module.
6. **Kiểm thử tích hợp Java–Python:** bao gồm cả thành công, lỗi nghiệp vụ, trường vắng mặt và các tổ hợp phiên bản được hỗ trợ.
7. **Xuất bản bất biến:** gắn artifact với commit hợp đồng, checksum, ghi chú thay đổi và hướng dẫn di trú nếu cần.

Ma trận tối thiểu khi đưa hợp đồng mới vào hệ thống:

| Client | Server | Mục tiêu |
| --- | --- | --- |
| Bản đang phát hành | Bản đang phát hành | Có đường cơ sở để so sánh |
| Bản đang phát hành | Bản mới | Server mới không phá các client hiện có |
| Bản mới | Bản đang phát hành | Client mới có fallback phù hợp trong thời gian triển khai lệch nhau |
| Bản mới | Bản mới | Chức năng mới hoạt động đúng |

Trong ma trận, mỗi bên phải thật sự dùng artifact đúng phiên bản. Không thay tất cả nguồn bằng bản mới rồi đặt tên kiểm thử là “client cũ”. Với hai bộ mã Python có cùng protobuf package và tên tệp nhưng descriptor khác nhau, nên chạy ở các tiến trình hoặc môi trường riêng; import cả hai vào cùng tiến trình có thể xung đột descriptor và module, làm phép thử sai mục tiêu.

Ngoài kiểm thử schema, thêm khẳng định nghiệp vụ như `price_minor=12345` vẫn có nghĩa là 123,45 USD trong fixture này. Bộ kiểm tra breaking changes không suy ra được việc ai đó đã đổi đơn vị trong code Java.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| `ModuleNotFoundError: catalog_contracts` | Chưa cài wheel, wheel thiếu package hoặc khi thử source chưa đưa `python/src` vào đường dẫn import | Kiểm tra nội dung wheel và cài vào môi trường sạch; lúc thực hành dùng `PYTHONPATH` như mục 3. Không vá import trong mã sinh |
| Không import được module `_pb2` được tham chiếu | Chỉ sinh tệp chính hoặc dùng sai `-I`, khiến module của proto phụ thuộc bị thiếu hay nằm sai chỗ | Giữ root `-I proto`, sinh và đóng gói cả các proto phụ thuộc do nhóm sở hữu; cung cấp runtime/gói tương ứng cho phụ thuộc ngoài |
| Thông báo runtime thấp hơn yêu cầu mã sinh | Codegen mới tạo mã yêu cầu `grpcio` hoặc `protobuf` cao hơn môi trường chạy; import có thể thất bại trước cả RPC | Đối chiếu khóa codegen và runtime; dùng runtime đã kiểm thử hoặc sinh lại bằng bộ công cụ phù hợp. Không xóa kiểm tra phiên bản trong mã sinh |
| RPC trả `UNIMPLEMENTED` | Sai package/service/method, gọi nhầm endpoint hoặc implementation chưa đăng ký; message parse đúng vẫn không tìm thấy RPC | Đối chiếu đường dẫn `/acme.catalog.v1.CatalogService/GetProduct` với service đã đăng ký và phiên bản server; không quy ngay cho serialization |
| RPC trả `UNAVAILABLE` | Sai endpoint, kết nối/TLS lỗi hoặc server chưa sẵn sàng; đổi schema không sửa được lỗi kết nối | Kiểm tra cấu hình kết nối và sức khỏe server; với fixture xác nhận cổng động và bước chờ channel. Chỉ retry theo chính sách giới hạn phù hợp |
| RPC trả `DEADLINE_EXCEEDED` rồi bỏ mọi timeout | RPC vượt ngân sách thời gian do xử lý chậm hoặc đường truyền; bỏ deadline có thể giữ tài nguyên quá lâu | Đo thời gian từng chặng, tối ưu nguyên nhân và đặt deadline theo ngân sách ứng dụng; giữ timeout riêng cho chờ kết nối và cho RPC |
| Không lỗi giải mã nhưng giá sai | Hai phía gán đơn vị khác nhau cho cùng `int64`; schema check không phát hiện sai ý nghĩa tiền | Giữ `12345` là 123,45 USD trong fixture; nếu đổi mô hình giá phải thiết kế di trú/API mới và thêm kiểm thử nghiệp vụ cụ thể |
| Sau khi sinh lại vẫn phát hành các file cũ | Output còn module của proto đã chuyển/xóa; wheel vô tình chứa cả API không còn thuộc bản hợp đồng | Sinh trong thư mục build sạch được quản lý rồi kiểm tra danh sách file wheel, không phát hành toàn bộ thư mục output cũ |

Không tự động retry mọi lỗi. `NOT_FOUND` của fixture là kết quả nghiệp vụ, không phải lỗi mạng tạm thời. Với RPC ghi dữ liệu, retry còn có thể lặp tác dụng nếu chưa có thiết kế idempotency. Việc dùng chung `.proto` không thay thế các quyết định vận hành đó.

## Bài thực hành

Dùng nguồn hợp đồng và fixture cục bộ, không kết nối tới dữ liệu hoặc dịch vụ thật. Bốn bài độc lập dưới đây tăng dần từ tái tạo mã sinh đến thiết kế triển khai lệch phiên bản.

### Bài 1. Sửa lệnh sinh mã và bố trí package

**Đầu vào:** Kho nguồn có `proto/catalog_contracts/v1/catalog.proto` như mục 2, thư mục output trống là `python/src`, môi trường codegen đã được cài từ tệp khóa. Một đồng nghiệp đề xuất dùng `-I proto/catalog_contracts/v1` và sau đó import `catalog_contracts.v1.catalog_pb2`.

**Yêu cầu đầu ra:** Viết lệnh sinh mã đúng chạy từ gốc kho, lệnh tạo package cần thiết, liệt kê hai module đầu ra với đường dẫn đầy đủ và một lệnh kiểm tra import từ source. Giải thích vì sao không sửa tay `_pb2_grpc.py` để cứu lệnh đề xuất.

### Bài 2. Kiểm chứng presence của mô tả

**Đầu vào:** Dùng `Product` bản đầu, có `optional string description = 5`. Ba sản phẩm có ID `P1`, `P2`, `P3`: P1 không gán mô tả, P2 gán `description=""`, P3 gán `description="Hàng mẫu"`.

**Yêu cầu đầu ra:** Viết hàm `description_label(product)` trả lần lượt `"Chưa cung cấp"`, `"Mô tả trống"`, `"Hàng mẫu"` cho ba đầu vào và ba phép assert. Nêu ngoại lệ khi thay phép kiểm tra bằng `HasField("name")` với hợp đồng hiện tại và lý do.

### Bài 3. Ngăn dùng lại số của trường đã bỏ

**Đầu vào:** Trong một message độc lập tên `SupplierRecord` đã phát hành, `string id = 1` và `string legacy_code = 9`. Sau một giai đoạn di trú đã được các bên tiêu thụ chấp thuận, nhóm được phép bỏ `legacy_code` và cần thêm trường `string supplier_code`. Một đề xuất dùng lại số 9 vì số đó vừa được giải phóng.

**Yêu cầu đầu ra:** Viết định nghĩa `SupplierRecord` sau thay đổi, giữ ID, dành số 10 cho trường mới và chặn tái sử dụng cả số lẫn tên cũ. Giải thích rủi ro khi dùng lại số 9 và vì sao `reserved` không tự bảo đảm tương thích mã nguồn của client cũ.

### Bài 4. Thêm trường mà không ép nâng cấp đồng loạt

**Đầu vào:** Hợp đồng `CatalogService` ban đầu và fixture `SKU-001`, `price_minor=12345`, `currency="USD"` như bài học; chưa có trường `brand`. Thực hiện các yêu cầu sau để tạo kế hoạch kiểm thử và phát hành bản bổ sung:

1. Gắn nhãn bộ hợp đồng ban đầu là bản A trong quy trình kiểm thử của bạn.
2. Tạo bản B bằng cách thêm `optional string brand = 6` vào `Product`; không đổi số hoặc ý nghĩa các trường hiện có.
3. Sinh lại mã Python cho B bằng công cụ đã khóa. Cập nhật fixture B để trả `brand="Local Brand"` cho `SKU-001`.
4. Viết cách hiển thị thương hiệu của client B: dùng giá trị khi có, dùng “Chưa có thương hiệu” khi không hiện diện. Quy định riêng việc chuỗi rỗng có được xem là tên hợp lệ hay không.
5. Thiết kế hoặc chạy trong các tiến trình riêng phép thử A-client/B-server và B-client/A-server. Ghi rõ artifact mỗi bên dùng.
6. Đề xuất thứ tự phát hành cho Java server và Python client. Nêu điều kiện quay lui về server A.
7. Giải thích vì sao đổi nghĩa `price_minor` nhưng giữ nguyên kiểu `int64` không phải một thay đổi an toàn.

**Đầu ra cần nộp:** Thay đổi `.proto`, hàm hiển thị thương hiệu, bảng kiểm thử chéo có artifact A/B xác định và kế hoạch triển khai/quay lui. Không nhập hai bộ descriptor A/B cùng tên vào một tiến trình.

## Câu hỏi tự kiểm tra

1. Vì sao `option java_package` không quyết định câu import Python? Thành phần nào của lệnh sinh mã quyết định đường dẫn module Python?
2. Đổi tên trường nhưng giữ nguyên số có thể vẫn đọc được nhị phân. Vì sao vẫn cần xem đây là thay đổi có rủi ro với ứng dụng?
3. Client mới gọi một RPC vừa được thêm vào server cũ có thể nhận mã gì? Có nên suy từ đó rằng tệp protobuf bị hỏng không?
4. Khi nâng `grpcio-tools` mà không đổi `.proto`, tại sao vẫn phải thử wheel trong môi trường runtime sạch?
5. Vì sao chỉ thử client mới với server mới chưa đủ để chứng minh có thể triển khai cuốn chiếu?
6. Chuyển protobuf sang JSON/dictionary rồi dựng lại có bảo đảm giữ mọi trường chưa biết không? Hệ quả với một tầng trung gian là gì?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

```bash
mkdir -p python/src/catalog_contracts/v1
touch python/src/catalog_contracts/__init__.py
touch python/src/catalog_contracts/v1/__init__.py
python -m grpc_tools.protoc \
  -I proto \
  --python_out=python/src \
  --grpc_python_out=python/src \
  proto/catalog_contracts/v1/catalog.proto
PYTHONPATH="$PWD/python/src" python -c "from catalog_contracts.v1 import catalog_pb2, catalog_pb2_grpc; print(catalog_pb2.GetProductRequest(id='SKU-001'))"
```

Hai module phải là `python/src/catalog_contracts/v1/catalog_pb2.py` và `python/src/catalog_contracts/v1/catalog_pb2_grpc.py`. Root `proto` giữ phần đường dẫn `catalog_contracts/v1` trong đầu ra; root quá sâu có thể tạo module ngay dưới `python/src` nên không đáp ứng import đã yêu cầu. Sửa mã sinh chỉ che nguyên nhân và sẽ mất khi sinh lại. Lệnh `PYTHONPATH` trên dành cho kiểm tra source; nghiệm thu wheel phải cài wheel vào môi trường sạch không dựa vào đường dẫn source.

### Bài 2

```python
from catalog_contracts.v1 import catalog_pb2


def description_label(product):
    if not product.HasField("description"):
        return "Chưa cung cấp"
    if product.description == "":
        return "Mô tả trống"
    return product.description


p1 = catalog_pb2.Product(id="P1")
p2 = catalog_pb2.Product(id="P2", description="")
p3 = catalog_pb2.Product(id="P3", description="Hàng mẫu")
assert description_label(p1) == "Chưa cung cấp"
assert description_label(p2) == "Mô tả trống"
assert description_label(p3) == "Hàng mẫu"
```

Kiểm tra presence trước giá trị vì chỉ so sánh `description == ""` sẽ gộp P1 và P2. `HasField("name")` gây `ValueError` với trường scalar proto3 không có explicit presence trong hợp đồng này, dù đối tượng có thuộc tính `name`.

### Bài 3

```proto
message SupplierRecord {
  reserved 9;
  reserved "legacy_code";

  string id = 1;
  string supplier_code = 10;
}
```

Nếu dùng lại 9, dữ liệu cũ có thể được đọc thành `supplier_code` vì số trường và wire type vẫn phù hợp, trong khi ý nghĩa đã đổi. `reserved` ngăn compiler chấp nhận khai báo tái sử dụng trong message đó, không cung cấp lại thuộc tính `legacy_code` cho mã ứng dụng cũ. Nếu vẫn còn client phụ thuộc trường cũ, phải giữ trường trong giai đoạn chuyển tiếp thay vì cho rằng một lệnh reserve đủ giải quyết việc di trú.

### Bài 4

Giữ mọi trường cũ, thêm `optional string brand = 6;` vào `Product` bản B. Chọn chính sách coi chuỗi rỗng là chưa có thương hiệu và kiểm thử cả trường vắng lẫn chuỗi rỗng:

```python
from catalog_contracts.v1 import catalog_pb2


def brand_label(product):
    if product.HasField("brand") and product.brand != "":
        return product.brand
    return "Chưa có thương hiệu"


assert brand_label(catalog_pb2.Product(id="SKU-001")) == "Chưa có thương hiệu"
assert brand_label(catalog_pb2.Product(id="SKU-001", brand="")) == "Chưa có thương hiệu"
assert brand_label(catalog_pb2.Product(id="SKU-001", brand="Local Brand")) == "Local Brand"
```

Đoạn này chỉ chạy với mã B đã sinh lại; không gọi `HasField("brand")` trên lớp `Product` do A sinh vì A không biết trường đó. Giữ artifact A trước khi sửa nguồn, lưu riêng artifact B và chạy client/server trong các tiến trình hoặc môi trường riêng:

| Client / server | Kết quả phải khẳng định |
| --- | --- |
| A / A | Đường cơ sở giữ ID, giá 12345 và USD |
| A / B | A đọc được các trường đã biết dù B có `brand`; không yêu cầu A truy cập thuộc tính mới |
| B / A | B thấy `brand` không hiện diện và hiển thị fallback, giữ đúng ID/giá/tiền tệ |
| B / B | Hiển thị `Local Brand`; lỗi `NOT_FOUND` và ý nghĩa giá vẫn như A |

Ghi lại phiên bản nguồn hợp đồng, checksum artifact và khóa công cụ cho từng phía. Có thể phát hành nguồn và artifact B, triển khai server B giữ API cũ, rồi nâng client B có fallback. Chỉ quay lui server về A khi client B vẫn dùng được API A và không phụ thuộc hành vi chỉ có ở B; không ghi đè artifact B để giả thành A. Đổi `price_minor` từ cent sang USD nguyên trong cùng trường `int64` làm sai tiền dù parse thành công, nên cần thiết kế chuyển tiếp/API mới chứ không chỉ tăng phiên bản wheel.

Các điểm nghiệm thu bổ sung cho B:

- B vẫn đọc được phản hồi từ A, trong đó `brand` không hiện diện; không coi thiếu trường là lỗi serialization.
- A vẫn đọc được những trường đã biết khi B trả thêm `brand`. Phép thử phải dùng thật mã A, không chỉ bỏ một phép assert trong mã B.
- `id`, số tiền `12345` và mã `USD` giữ nguyên ý nghĩa trong mọi tổ hợp được hỗ trợ.
- Phiên bản wheel, nguồn `.proto` và khóa công cụ đều truy vết được. Không sửa `_pb2.py` hoặc `_pb2_grpc.py` bằng tay.
- Có thể quay lui server về A chỉ khi client B còn hoạt động đúng khi không có thương hiệu và chưa phụ thuộc một hành vi chỉ server B cung cấp.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. `java_package` chỉ cấu hình namespace lớp Java. Với Python trong bài, đường dẫn tệp tương đối với `-I proto` cùng output root tạo thành đường dẫn module, nên `catalog_contracts/v1/catalog.proto` tạo import `catalog_contracts.v1.catalog_pb2`.
2. Số trường giữ việc nhận diện ở wire format nhị phân, nhưng tên mới đổi thuộc tính trong API sinh mã và có thể đổi tên JSON. Mã gọi tên cũ hoặc hợp đồng JSON có thể hỏng dù protobuf nhị phân vẫn parse được.
3. Có thể nhận `UNIMPLEMENTED` vì server cũ chưa có phương thức đó. Cần đối chiếu phiên bản và tên RPC/service, không kết luận dữ liệu hỏng; client chỉ dùng RPC mới sau khi server hỗ trợ hoặc có fallback được kiểm thử.
4. Bộ sinh mới có thể tạo mã đòi runtime `grpcio`/`protobuf` mới hơn hoặc làm lộ lỗi đóng gói module. Cài artifact vào môi trường sạch theo phạm vi runtime công bố sẽ phát hiện lỗi mà môi trường codegen sẵn phụ thuộc có thể che khuất.
5. Khi cuốn chiếu, client và server không cùng nâng cấp ngay nên cả A/B và B/A đều có thể xảy ra. Chỉ B/B không kiểm chứng server mới giữ hành vi cũ hay client mới chịu được trường/RPC chưa có ở server cũ; A/A cung cấp đường cơ sở so sánh.
6. Không bảo đảm. Việc chỉ chép trường đã biết qua JSON/dictionary có thể làm mất unknown fields; tầng trung gian như vậy có thể bỏ dữ liệu mới dù hai đầu hỗ trợ truyền nhị phân. Cần kiểm thử đường đi thực tế thay vì dựa vào một phép parse trực tiếp.

</details>

## Checklist trước khi xuất bản

- [ ] Nguồn `.proto` chỉ đến một commit/tag bất biến; artifact Java và Python truy vết được đúng nguồn và checksum.
- [ ] Lệnh codegen dùng đúng import root và bộ công cụ đã khóa; mọi proto phụ thuộc cần thiết đều có include và module/runtime tương ứng.
- [ ] Sinh lại từ nguồn không cần sửa tay `_pb2.py` hay `_pb2_grpc.py`; output không còn module cũ ngoài bản phát hành.
- [ ] Wheel cài và import được trong môi trường sạch, không nhờ `PYTHONPATH` của checkout; kiểm thử cả runtime tối thiểu đã công bố.
- [ ] Số trường đã phát hành không bị đổi hay dùng lại; trường đã bỏ được reserve số/tên theo kế hoạch di trú đã duyệt.
- [ ] Package, service và method cũ vẫn gọi được hoặc đã có API mới cùng giai đoạn chuyển tiếp rõ ràng.
- [ ] Kiểm thử chứng minh trường optional vắng mặt và chuỗi rỗng được xử lý đúng chính sách nghiệp vụ đã chọn.
- [ ] Ma trận A/A, A/B, B/A, B/B dùng artifact thật và tiến trình riêng khi descriptor cùng tên nhưng khác phiên bản.
- [ ] Khẳng định nghiệp vụ giữ `12345` là 123,45 USD trong fixture; lỗi `NOT_FOUND` không bị đổi thành phản hồi thành công rỗng.
- [ ] Deadline của RPC, dọn channel/server và nhánh ID rỗng được kiểm thử; fixture chỉ bind loopback, kết nối thực dùng cấu hình bảo mật phù hợp.
- [ ] Kiểm thử Python gọi Java/Spring thật trong môi trường kiểm thử đã xác nhận đăng ký đúng service; không lấy fixture Python làm bằng chứng thay thế.
- [ ] Thứ tự triển khai và điều kiện quay lui nêu rõ fallback của client; không xóa tag hay ghi đè wheel đã phát hành để quay lui.

## Tổng kết

Một quy trình tốt không chỉ sinh được client Python một lần. Nó làm cho việc sinh mã có thể lặp lại, hợp đồng có thể truy vết và từng thay đổi có thể triển khai khi Java và Python không được nâng cấp cùng thời điểm.

## Tài liệu tham khảo

- [gRPC Python Basics](https://grpc.io/docs/languages/python/basics/): Tra cứu lệnh sinh stub/servicer, cách tạo channel, đăng ký service và gọi RPC bằng Python.
- [Protocol Buffers — Python Generated Code Guide](https://protobuf.dev/reference/python/python-generated/): Tra cứu quy tắc module Python được sinh, package và API message; dùng để đối chiếu đường dẫn import với bố trí tệp nguồn.
- [Protocol Buffers — Language Guide (proto3)](https://protobuf.dev/programming-guides/proto3/): Tra cứu field number, `optional`, `reserved`, unknown fields và các quy tắc cập nhật message.
- [Protocol Buffers — Cross-Version Runtime Guarantee](https://protobuf.dev/support/cross-version-runtime-guarantee/): Tra cứu giới hạn tương thích giữa mã sinh protobuf và runtime trước khi nâng bộ công cụ hoặc công bố phạm vi phụ thuộc wheel.
