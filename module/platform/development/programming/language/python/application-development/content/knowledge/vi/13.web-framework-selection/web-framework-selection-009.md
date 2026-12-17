# Ghép APIRouter, tham số yêu cầu, Pydantic và response model vào hợp đồng OpenAPI của FastAPI

> **Trọng tâm bài học:** Ghép router, nguồn tham số, model yêu cầu và model phản hồi thành một hợp đồng OpenAPI nhất quán cho API danh mục sản phẩm. **Nguyên tắc cốt lõi:** Mỗi điều công bố trong schema phải được đối chiếu với hành vi HTTP thực tế, vì tài liệu lỗi, nhãn nhóm hay schema đẹp không tự thực thi nghiệp vụ và bảo mật.

## Mục tiêu học tập

- Ghép prefix của ứng dụng và `APIRouter` để xác định đúng đường dẫn công khai và `operationId`.
- Phân biệt path, query, header và JSON body; xác định riêng tính bắt buộc và khả năng nhận `null`.
- Thiết kế model Pydantic 2 cho dữ liệu tạo mới, dữ liệu công khai và kết quả phân trang, không lộ trường nội bộ.
- Lần theo `parameters`, `requestBody`, `responses` và `$ref` trong OpenAPI để kiểm chứng hợp đồng đã khai báo.
- Viết kiểm thử HTTP cho thành công, đầu vào sai, tài nguyên không tồn tại và lọc dữ liệu lồng nhau.

Một API không chỉ là hàm Python trả về JSON. Client cần biết gọi URL nào, dùng phương thức HTTP nào, đặt dữ liệu ở đâu, trường nào bắt buộc và có thể nhận những phản hồi nào. Những quyết định đó tạo thành **hợp đồng API**.

Trong ứng dụng Python dùng FastAPI, hợp đồng có thể được hình thành ngay từ mã khai báo: `APIRouter` tổ chức các thao tác, tham số của hàm mô tả đầu vào, Pydantic định nghĩa cấu trúc dữ liệu, còn `response_model` xác định đầu ra công khai. FastAPI tổng hợp chúng thành tài liệu OpenAPI để giao diện tài liệu, công cụ kiểm thử và công cụ sinh client cùng sử dụng.

Bài này dùng một API danh mục sản phẩm để đi từ khai báo đến hợp đồng quan sát được. Ví dụ dùng Python 3.10 trở lên và cú pháp Pydantic 2 như `ConfigDict`, `model_dump()`. Đây là ví dụ về lớp HTTP của ứng dụng, không phải một hệ thống lưu trữ hay phân quyền hoàn chỉnh.

## 1. Nhìn hợp đồng trước khi nhìn từng thư viện

Một thao tác tạo sản phẩm có thể được thỏa thuận như sau:

| Thành phần | Quyết định của API ví dụ |
|---|---|
| Phương thức và đường dẫn | `POST /api/v1/products` |
| Loại nội dung yêu cầu | JSON với `Content-Type: application/json` |
| Dữ liệu bắt buộc | `name`, `price_vnd` |
| Dữ liệu có mặc định | `currency` mặc định là `VND` |
| Ràng buộc | Tên dài 1–120 ký tự; giá là số nguyên không âm |
| Thành công | HTTP `201`, trả đối tượng sản phẩm công khai có `id` |
| Đầu vào không hợp lệ | HTTP `422` theo cơ chế validation mặc định của FastAPI |
| Dữ liệu không công khai | Ghi chú nội bộ không xuất hiện trong JSON phản hồi |

Đây là những điều client được phép dựa vào. Tên hàm Python hoặc cách lưu dữ liệu bên trong chưa nhất thiết là một phần hợp đồng. Ngược lại, đổi tên trường JSON, chuyển một tham số từ query sang body hoặc thay mã trạng thái đều có thể ảnh hưởng client.

Luồng xử lý nên được hình dung theo hai chiều:

```mermaid
flowchart TD
    A["Yêu cầu HTTP"] --> B["Khớp phương thức và đường dẫn"]
    B --> C["Trích xuất path, query, header, cookie và body"]
    C --> D{"Đầu vào hợp lệ?"}
    D -->|Không| E["Trả lỗi validation 422"]
    D -->|Có| F["Endpoint, nghiệp vụ và tầng dữ liệu"]
    F --> G["Validation và tuần tự hóa đầu ra"]
    G --> H["Lọc dữ liệu theo response_model"]
    H --> I["Phản hồi HTTP thành công"]
    J["Khai báo router, tham số và model ở hai biên"] --> B
    J --> K["Hợp đồng OpenAPI"]
    K --> L["Swagger UI, client SDK và kiểm thử hợp đồng"]
```

Sơ đồ mô tả nhánh thành công và lỗi đầu vào; nhánh nghiệp vụ `404` được triển khai riêng trong endpoint bên dưới. Nếu dữ liệu đầu ra không hợp lệ ở bước validation phản hồi, đó là lỗi máy chủ, không phải nhánh `422` của đầu vào.

OpenAPI mô tả được cấu trúc và nhiều ràng buộc, nhưng không tự chứng minh nghiệp vụ đã được thực hiện đúng. Ví dụ, schema có thể nói giá không âm; nó không đảm bảo giao dịch cơ sở dữ liệu là nguyên tử hay người gọi có quyền sửa một sản phẩm cụ thể.

## 2. APIRouter quyết định cách ghép các thao tác vào ứng dụng

### Router là nhóm thao tác, không phải một ứng dụng độc lập

`APIRouter` giúp gom các endpoint liên quan theo miền nghiệp vụ, chẳng hạn sản phẩm, đơn hàng và tài khoản. Router được đưa vào ứng dụng bằng `include_router()`. Đây là cách hợp thành các thao tác trong cùng ứng dụng; không nên nhầm với `mount()` một ứng dụng con độc lập với tài liệu riêng. Xem [hướng dẫn chính thức về ứng dụng nhiều tệp](https://fastapi.tiangolo.com/tutorial/bigger-applications/).

```python
from fastapi import APIRouter, FastAPI

products_router = APIRouter(prefix="/products", tags=["Products"])

@products_router.get("/{product_id}")
async def read_product(product_id: int):
    return {"id": product_id}

app = FastAPI()
app.include_router(products_router, prefix="/api/v1")
```

Đường dẫn công khai của ví dụ là:

```text
prefix tại include_router + prefix của router + path của thao tác
/api/v1                 + /products          + /{product_id}
= /api/v1/products/{product_id}
```

Ba điều cần phân biệt:

- `prefix` tham gia vào đường dẫn thực tế, vì vậy cũng ảnh hưởng đường dẫn trong OpenAPI.
- `tags` nhóm thao tác trong tài liệu. Gắn tag `Admin` không tạo cơ chế phân quyền.
- `operation_id` định danh một thao tác trong OpenAPI. Nó cần duy nhất trên toàn tài liệu và nên ổn định nếu client được sinh tự động dựa vào nó.

Đừng đăng ký hai hàm cùng phương thức và cùng đường dẫn rồi coi chúng là hai API riêng nhờ khác tên hàm. Việc khớp route lúc chạy và cách biểu diễn trong tài liệu có thể không còn tương ứng với ý định của bạn.

Với route cố định và route động cùng một vùng đường dẫn, thứ tự cũng đáng chú ý. Chẳng hạn, nên khai báo `/products/search` trước `/products/{product_id}` nếu chúng dùng cùng phương thức. Nếu route động bắt chuỗi `search` trước, validation của `product_id: int` có thể trả `422` thay vì chuyển sang route tìm kiếm. Tốt hơn nữa là thiết kế các đường dẫn không mơ hồ.

Trong dự án nhiều tệp, cấu trúc thường là:

```text
app/
├── main.py               # Tạo FastAPI, ghép router
├── schemas/
│   └── products.py       # Model đầu vào và đầu ra
├── routers/
│   └── products.py       # Khai báo lớp HTTP
└── services/
    └── products.py       # Quy tắc nghiệp vụ
```

Đây là cách tổ chức gợi ý, không phải yêu cầu của FastAPI. Router không nên trở thành nơi chứa đồng thời SQL, giao dịch thanh toán, tác vụ nền và toàn bộ quy tắc nghiệp vụ chỉ vì nó thuận tiện để viết.

## 3. Nguồn và tính bắt buộc của tham số phải rõ ràng

### FastAPI lấy dữ liệu ở đâu?

Tên và kiểu của tham số hàm có ý nghĩa đối với hợp đồng HTTP:

| Khai báo | Nguồn dữ liệu | Vị trí trong OpenAPI |
|---|---|---|
| Tên xuất hiện trong mẫu đường dẫn | Path | `parameters`, với `in: path` |
| Tham số vô hướng không thuộc path, không chỉ định nguồn khác | Thường là query | `parameters`, với `in: query` |
| Tham số kiểu Pydantic model không chỉ định nguồn khác | JSON body | `requestBody` |
| `workspace_id: Annotated[str, Header(alias="X-Workspace-ID")]` | Header | `parameters`, với `in: header` |
| `session_id: Annotated[str, Cookie()]` | Cookie | `parameters`, với `in: cookie` |
| `product: Annotated[ProductCreate, Body()]` | Body được chỉ định tường minh | `requestBody` |

Các quy tắc cơ bản về model trong body được trình bày ở [tài liệu Request Body](https://fastapi.tiangolo.com/tutorial/body/). Khi có khả năng hiểu nhầm, hãy khai báo tường minh nguồn thay vì yêu cầu người đọc suy đoán.

Ví dụ, một giá trị `limit` không tự trở thành body chỉ vì endpoint dùng `POST`. Tương tự, với danh sách query nên dùng `Query()` rõ ràng:

```python
from typing import Annotated
from fastapi import Query

# Trong chữ ký một endpoint:
# tags: Annotated[list[str] | None, Query()] = None
```

Client có thể gửi `?tags=python&tags=web` để truyền nhiều giá trị. Cách khai báo này được giải thích trong [tài liệu validation query của FastAPI](https://fastapi.tiangolo.com/tutorial/query-params-str-validations/).

### Bắt buộc và cho phép null là hai quyết định khác nhau

Với Pydantic 2, hãy đọc đồng thời kiểu và giá trị mặc định:

| Trường trong Pydantic model | Có thể bỏ trường? | Có thể gửi JSON `null`? |
|---|---:|---:|
| `name: str` | Không | Không |
| `name: str \| None` | Không | Có |
| `name: str \| None = None` | Có | Có |
| `name: str = "Chưa đặt tên"` | Có | Không |

`str | None` không tự tạo mặc định `None`. Sự phân biệt này đặc biệt quan trọng khi thiết kế payload cập nhật. Xem [quy tắc required và nullable trong Pydantic 2](https://docs.pydantic.dev/latest/migration/#required-optional-and-nullable-fields).

Path parameter luôn bắt buộc vì nó là một phần của đường dẫn cần khớp. Với query parameter, giá trị mặc định thường quyết định người gọi có được bỏ tham số hay không. Không suy diễn JSON `null` sang query string: `?q=null` thông thường là chuỗi bốn ký tự, không phải giá trị Python `None`.

### Ràng buộc và mô tả không có cùng tác dụng

- `ge`, `gt`, `le`, `min_length`, `max_length` là các ràng buộc được validation thực thi.
- `description` giải thích ý nghĩa cho người dùng API.
- `examples` cung cấp dữ liệu minh họa, không giới hạn tập giá trị được chấp nhận.
- `Literal["VND"]` giới hạn giá trị của trường bằng hệ thống kiểu và validation, không chỉ bằng lời mô tả.

Theo mặc định, Pydantic có thể chuyển đổi một số kiểu đầu vào. Nếu hợp đồng yêu cầu đúng kiểu JSON, dùng strict validation ở mức thích hợp, rồi kiểm tra hành vi thực tế. Không nên bật strict cho mọi thứ một cách máy móc: path và query được truyền qua URL dưới dạng văn bản, nên việc đọc `?limit=20` thành số nguyên là điều thường mong muốn.

## 4. Sản phẩm mẫu: ba thao tác dùng chung một hợp đồng

**Bối cảnh và đầu vào:** Một nhóm xây dựng danh mục sản phẩm cho client web, cần tạo sản phẩm, đọc chi tiết và lấy danh sách phân trang. Kho minh họa khởi đầu chỉ có sản phẩm `id=1`, tên “Sổ học Python”, giá `129000` đồng và một ghi chú chỉ dùng nội bộ. Client gửi tên, giá nguyên không âm và có thể bỏ đơn vị tiền tệ để nhận mặc định `VND`.

Ví dụ dưới đây có ba thao tác:

| Thao tác | Đầu vào chính | Đầu ra thành công |
|---|---|---|
| `GET /api/v1/products` | Query `q`, `limit`, `offset` | `200`, một trang `ProductPage` |
| `POST /api/v1/products` | Body `ProductCreate` | `201`, một `ProductRead` |
| `GET /api/v1/products/{product_id}` | Path `product_id` | `200`, một `ProductRead` |

Các model đầu vào và đầu ra được tách riêng. Người gọi không được tự cấp `id` hay ghi chú nội bộ khi tạo sản phẩm. Đơn vị tiền tệ của giá là **đồng Việt Nam**, được ghi rõ trong tên trường và mô tả, không sử dụng số thực cho ví dụ này.

Lưu mã sau trong `main.py` khi tự thực hành:

```python
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body, FastAPI, HTTPException, Path, Query, status
from pydantic import BaseModel, ConfigDict, Field


class ProductCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[
        str,
        Field(min_length=1, max_length=120, description="Tên hiển thị"),
    ]
    price_vnd: Annotated[
        int,
        Field(
            ge=0,
            strict=True,
            description="Giá bán tính bằng đồng Việt Nam",
            examples=[129000],
        ),
    ]
    currency: Literal["VND"] = "VND"


class ProductRead(BaseModel):
    id: Annotated[int, Field(gt=0)]
    name: str
    price_vnd: Annotated[int, Field(ge=0)]
    currency: Literal["VND"]


class ProductPage(BaseModel):
    items: list[ProductRead]
    total: Annotated[int, Field(ge=0)]
    limit: Annotated[int, Field(ge=1, le=100)]
    offset: Annotated[int, Field(ge=0)]


class ErrorMessage(BaseModel):
    detail: str


products: dict[int, dict[str, Any]] = {
    1: {
        "id": 1,
        "name": "Sổ học Python",
        "price_vnd": 129000,
        "currency": "VND",
        "internal_note": "Dữ liệu minh họa, không công khai",
    }
}

products_router = APIRouter(prefix="/products", tags=["Products"])


@products_router.get(
    "",
    response_model=ProductPage,
    operation_id="list_products_v1",
    summary="Liệt kê sản phẩm",
)
async def list_products(
    q: Annotated[
        str | None,
        Query(min_length=1, max_length=80, description="Tìm trong tên sản phẩm"),
    ] = None,
    limit: Annotated[
        int, Query(ge=1, le=100, description="Số phần tử tối đa mỗi trang")
    ] = 20,
    offset: Annotated[
        int, Query(ge=0, description="Số phần tử bỏ qua sau khi lọc")
    ] = 0,
) -> dict[str, Any]:
    rows = sorted(products.values(), key=lambda row: row["id"])
    if q is not None:
        rows = [row for row in rows if q.casefold() in row["name"].casefold()]
    return {
        "items": rows[offset : offset + limit],
        "total": len(rows),
        "limit": limit,
        "offset": offset,
    }


@products_router.post(
    "",
    response_model=ProductRead,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_product_v1",
    summary="Tạo sản phẩm",
)
async def create_product(
    product: Annotated[ProductCreate, Body(description="Sản phẩm cần tạo")],
) -> dict[str, Any]:
    product_id = max(products, default=0) + 1
    row = {
        "id": product_id,
        **product.model_dump(),
        "internal_note": "Được tạo qua API minh họa",
    }
    products[product_id] = row
    return row


@products_router.get(
    "/{product_id}",
    response_model=ProductRead,
    operation_id="get_product_v1",
    summary="Đọc một sản phẩm",
    responses={
        404: {
            "model": ErrorMessage,
            "description": "Không tìm thấy sản phẩm",
        }
    },
)
async def get_product(
    product_id: Annotated[int, Path(gt=0, description="Mã sản phẩm")],
) -> dict[str, Any]:
    if product_id not in products:
        raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm")
    return products[product_id]


app = FastAPI(
    title="Product Catalog API",
    version="1.0.0",
    description="Danh mục sản phẩm dùng để học hợp đồng HTTP",
)
app.include_router(products_router, prefix="/api/v1")
```

Ví dụ giữ mọi thành phần trong một tệp để dễ quan sát. Khi phát triển tiếp, có thể tách chúng theo cấu trúc ở phần trước mà không thay đổi hợp đồng HTTP.

### Kịch bản đầu-cuối và kết quả nghiệm thu

Với tiến trình mới, khởi động theo mục 7 rồi thực hiện lần lượt các bước dưới đây. Đây là kết quả mong đợi để người học kiểm chứng, không phải báo cáo đã chạy mã.

| Bước | Yêu cầu cụ thể | Kết quả cần quan sát |
|---|---|---|
| 1. Tạo | `POST /api/v1/products`, body `{"name":"Bút ghi chú","price_vnd":15000}` | `201`; JSON có `id=2`, tên và giá đã gửi, `currency="VND"`; không có `internal_note` |
| 2. Đọc lại | `GET /api/v1/products/2` | `200`; đối tượng công khai trùng kết quả tạo |
| 3. Lọc và lấy trang | `GET /api/v1/products?q=Bút&limit=1&offset=0` | `200`; `items` chứa sản phẩm vừa tạo, `total=1`, `limit=1`, `offset=0` |
| 4. Xử lý biên | `GET /api/v1/products?q=Bút&limit=1&offset=5` | `200`; `items=[]` nhưng `total=1`, vì tổng được tính trước phân trang |
| 5. Từ chối đầu vào sai | Gửi lại body bước 1 nhưng đổi giá thành chuỗi `"15000"` | `422`; không tạo thêm bản ghi, do `strict=True` trên trường giá |
| 6. Tài nguyên thiếu | `GET /api/v1/products/999999` khi mã này chưa có | `404` với `{"detail":"Không tìm thấy sản phẩm"}`, không phải `422` |

**Ba quyết định thiết kế cần giải thích được:**

1. Tách `ProductCreate` và `ProductRead` để client không quyết định `id`, đồng thời trường nội bộ không trở thành hợp đồng công khai. `ProductPage.items` dùng lại `ProductRead` để cùng ranh giới đó áp dụng trong danh sách.
2. Dùng `price_vnd: int` với `strict=True` và `Literal["VND"]` để đơn vị và kiểu JSON không mơ hồ. Giá bằng `0` hợp lệ; giá âm, số thực hoặc chuỗi số bị từ chối thay vì được diễn giải tùy ý.
3. Lọc trước, tính `total`, rồi mới lấy trang để client phân biệt “không có sản phẩm phù hợp” với “đã đi quá cuối danh sách”. Sắp theo `id` tạo thứ tự ổn định cho kho minh họa; hệ thống thật vẫn phải xử lý thay đổi dữ liệu giữa các lần phân trang.

### Vì sao không dùng một model cho mọi thứ?

`ProductCreate` mô tả quyền gửi dữ liệu của client. `ProductRead` mô tả dữ liệu được phép trả ra. Bản ghi nội bộ còn có `internal_note`, nhưng trường đó không nằm trong model công khai.

`extra="forbid"` trên `ProductCreate` làm yêu cầu chứa trường không được khai báo bị từ chối. Nhờ vậy, gửi nhầm `price` thay cho `price_vnd`, hoặc cố gửi `id`, không âm thầm bị bỏ qua. Đây là một lựa chọn hợp đồng, không phải quy tắc bắt buộc cho mọi API. Pydantic mô tả các chế độ xử lý trường dư trong [tài liệu model](https://docs.pydantic.dev/latest/concepts/models/#extra-data).

Không đặt `extra="forbid"` lên `ProductRead` trong ví dụ này. Khi FastAPI xác thực dữ liệu đầu ra, model công khai chấp nhận bỏ qua trường dư và chỉ xuất các trường đã khai báo. Nếu đặt chế độ cấm trường dư lên model đầu ra rồi trả bản ghi nội bộ có trường dư, bạn có thể nhận lỗi đầu ra thay vì hành vi lọc mong muốn.

`ProductPage` cho thấy response model còn áp dụng xuống cấu trúc lồng nhau: mỗi phần tử trong `items` được xử lý như `ProductRead`. `total` là số bản ghi sau lọc nhưng trước phân trang, không phải số phần tử của riêng trang hiện tại.

### Giới hạn có chủ ý của ví dụ

Kho `products` chỉ nằm trong bộ nhớ tiến trình. Dữ liệu mất khi khởi động lại, không chia sẻ giữa nhiều worker và không thay thế cơ sở dữ liệu. Cách cấp `id` ở đây không phải thiết kế an toàn cho truy cập đồng thời hoặc triển khai nhiều tiến trình.

Các endpoint dùng `async def` nhưng không có thao tác I/O trong phần thân. Khi tích hợp cơ sở dữ liệu, hãy chọn cách gọi đồng bộ hoặc bất đồng bộ phù hợp; không đưa lời gọi chặn lâu vào event loop rồi cho rằng cú pháp `async` tự giải quyết được hiệu năng. Những thay đổi ở tầng lưu trữ không buộc client đổi payload nếu bạn giữ nguyên các model công khai.

## 5. Đọc OpenAPI để thấy các mảnh đã được ghép thế nào

Trong cấu hình mặc định của FastAPI, có thể đọc:

- `/openapi.json`: tài liệu hợp đồng dạng JSON.
- `/docs`: Swagger UI được dựng từ hợp đồng đó.
- `/redoc`: giao diện tài liệu thay thế.

Các URL này có thể được cấu hình lại hoặc tắt. Nội dung hiển thị đẹp trong Swagger UI không thay thế việc đọc schema và gọi API thật.

### Thao tác đọc một sản phẩm

Phần OpenAPI tương ứng có cấu trúc tương tự trích đoạn dưới đây. Đây là bản rút gọn để tập trung vào quan hệ giữa path, tham số và các response, không phải toàn bộ JSON do ứng dụng sinh ra:

```yaml
paths:
  /api/v1/products/{product_id}:
    get:
      tags: [Products]
      summary: Đọc một sản phẩm
      operationId: get_product_v1
      parameters:
        - name: product_id
          in: path
          required: true
          schema:
            type: integer
            exclusiveMinimum: 0
      responses:
        '200':
          description: Successful Response
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProductRead'
        '404':
          description: Không tìm thấy sản phẩm
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ErrorMessage'
        '422':
          description: Validation Error
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/HTTPValidationError'
```

Trong đó:

- Khóa đường dẫn đã chứa cả hai prefix.
- `parameters` chứa `product_id` vì nó đến từ path, không phải body.
- `exclusiveMinimum: 0` diễn đạt `gt=0`.
- `$ref` tái sử dụng schema đặt trong `components.schemas`, thay vì chép lại cấu trúc sản phẩm ở mỗi endpoint.
- `404` do khai báo `responses`; `422` được FastAPI bổ sung cho khả năng lỗi validation của yêu cầu trong cấu hình mặc định này.

### Thao tác tạo sản phẩm

Với `POST`, hãy tìm bốn điểm sau trong tài liệu thực tế:

1. `requestBody.required` là `true`, vì tham số `product` không có mặc định.
2. `application/json` tham chiếu schema `ProductCreate`.
3. Trong schema đầu vào, `name` và `price_vnd` là trường bắt buộc; `currency` có mặc định nên người gọi có thể bỏ nó.
4. Response thành công là `201` và tham chiếu `ProductRead`, không phải `ProductCreate`.

Trong JSON Schema, danh sách `required` nói về **sự có mặt của thuộc tính**, không thay thế ràng buộc kiểu hay độ dài. Một trường có mặt với giá trị `null` vẫn có thể không hợp lệ. Cấu hình cấm trường dư của model đầu vào thường xuất hiện dưới dạng `additionalProperties: false`.

Một số model có thể có schema đầu vào và đầu ra riêng, nhất là khi có mặc định hoặc khác biệt giữa validation và serialization. Vì vậy, khi tự động kiểm tra hợp đồng, nên lần theo `$ref` thực tế thay vì giả định mọi tên schema luôn được sinh theo một mẫu cố định.

`FastAPI(version="1.0.0")` là phiên bản thông tin của API trong tài liệu, không tự tạo prefix `/v1` và không chọn phiên bản đặc tả OpenAPI. Ba khái niệm này cần được quản lý riêng.

### Model phản hồi còn là ranh giới thực thi

Với `response_model=ProductRead`, FastAPI dùng model để kiểm tra, tuần tự hóa và lọc kết quả thành công. Nếu endpoint trả thiếu một trường bắt buộc như `id`, đó là lỗi của phía máy chủ, không phải lỗi đầu vào `422`. Cơ chế này được trình bày trong [tài liệu response model](https://fastapi.tiangolo.com/tutorial/response-model/).

Trong ví dụ, kiểu trả về của hàm là `dict[str, Any]`, còn `response_model` là model công khai. Khi khai báo cả hai, FastAPI ưu tiên `response_model` cho hợp đồng phản hồi. Type hint của hàm vẫn hữu ích cho công cụ phát triển, nhưng không nên tạo cảm giác rằng một `dict` bất kỳ đã đủ đúng hợp đồng.

Tránh dùng `response_model_include` hoặc `response_model_exclude` như cách chính để tạo nhiều phiên bản đầu ra khác nhau: schema công khai có thể vẫn là toàn bộ model gốc. Khi có hai hợp đồng đầu ra thực sự khác nhau, hai model chuyên biệt thường rõ ràng hơn.

## 6. Lỗi và dependency phải khớp giữa tài liệu và hành vi

### Khai báo response lỗi không tự tạo lỗi đó

`responses={404: {"model": ErrorMessage}}` giúp ghi lại cấu trúc lỗi dự kiến trong OpenAPI. Hàm vẫn cần thực sự phát sinh `404`, chẳng hạn qua `HTTPException`. Bản thân khai báo này không kiểm tra sự tồn tại của sản phẩm và không tự validation mọi body lỗi theo `ErrorMessage`. Xem [tài liệu additional responses](https://fastapi.tiangolo.com/advanced/additional-responses/).

Với `HTTPException(status_code=404, detail="Không tìm thấy sản phẩm")`, body mặc định có dạng:

```json
{"detail": "Không tìm thấy sản phẩm"}
```

Nó khớp `ErrorMessage.detail: str` của ví dụ. Nếu đổi `detail` thành một đối tượng, hãy cập nhật model lỗi và tài liệu tương ứng. Response model thành công không tự biến mọi lỗi thành cùng một định dạng.

Nên phân biệt các trường hợp:

| Tình huống | Kết quả phù hợp trong ví dụ |
|---|---|
| `product_id=0`, `limit=0`, thiếu trường body bắt buộc | `422`, yêu cầu không thỏa ràng buộc |
| Mã sản phẩm hợp lệ về hình thức nhưng không tồn tại | `404` |
| Tạo thành công | `201` |
| Hàm máy chủ trả dữ liệu không thỏa response model | Lỗi máy chủ, thông thường là `500` |

Thông báo chi tiết của validation có thể khác theo phiên bản thư viện. Client nên dựa vào cấu trúc đã thỏa thuận và vị trí lỗi cần xử lý, không phân tích chuỗi tiếng Anh trong `msg` để quyết định nghiệp vụ.

### Dependency cũng có thể làm thay đổi đầu vào công khai

Giả sử API cần một header xác định workspace. Đoạn khai báo sau là một biến thể thiết kế độc lập, không phải phần bắt buộc phải nối vào mã minh họa ở trên:

```python
from typing import Annotated
from fastapi import APIRouter, Depends, Header


async def require_workspace(
    workspace_id: Annotated[str, Header(alias="X-Workspace-ID", min_length=1)],
) -> str:
    return workspace_id


workspace_router = APIRouter(
    prefix="/workspace-products",
    dependencies=[Depends(require_workspace)],
)
```

Khi router này có endpoint và được ghép vào ứng dụng, header trong dependency sẽ tham gia xử lý yêu cầu và được mô tả trong hợp đồng của endpoint. Đặt dependency ở router phù hợp nếu tất cả thao tác trong nhóm đều cần nó. Nếu handler cần chính giá trị workspace, hãy nhận giá trị qua `Depends(require_workspace)` trong chữ ký handler; dạng danh sách `dependencies` chỉ yêu cầu thực thi dependency, không truyền giá trị trả về thành tham số handler.

Đoạn trên mới kiểm tra sự có mặt và độ dài header. Nó **chưa xác thực người dùng hay kiểm tra quyền truy cập workspace**. Khi khai báo cơ chế API key hoặc OAuth2, hãy dùng các công cụ security phù hợp để hợp đồng có `securitySchemes` và yêu cầu bảo mật tương ứng; một header thường với tên chứa chữ “key” không tự trở thành khai báo security trong OpenAPI.

Vị trí đặt dependency cũng là một thay đổi hợp đồng: chuyển yêu cầu header từ một endpoint lên cả router có thể khiến các client trước đây gọi endpoint khác bị từ chối.

## 7. Kiểm chứng cả hợp đồng sinh ra lẫn dữ liệu qua HTTP

### Chạy và thử thủ công

Trong môi trường ảo của dự án thực hành, cài bộ thư viện tương thích rồi khởi động:

```bash
python -m pip install fastapi 'pydantic>=2,<3' 'uvicorn[standard]'
uvicorn main:app --reload
```

Khóa phiên bản phụ thuộc trong dự án thực tế để các thành viên và CI dùng cùng bộ phiên bản. `--reload` dành cho phát triển, không phải cấu hình phát hành ứng dụng.

Tạo một sản phẩm, cố ý bỏ `currency` để dùng mặc định:

```bash
curl -i -X POST http://127.0.0.1:8000/api/v1/products \
  -H 'Content-Type: application/json' \
  -d '{"name":"Bút ghi chú","price_vnd":15000}'
```

Ở trạng thái ban đầu của ứng dụng minh họa, phản hồi mong đợi là HTTP `201` với nội dung tương đương:

```json
{"id":2,"name":"Bút ghi chú","price_vnd":15000,"currency":"VND"}
```

`id` tăng theo trạng thái kho trong tiến trình, nên không cố định là `2` nếu đã tạo dữ liệu trước đó. Không có `internal_note` trong kết quả, dù bản ghi lưu trong kho có trường đó.

Thử các đường đi khác:

```bash
# Query hợp lệ, trả một trang sản phẩm.
curl -i 'http://127.0.0.1:8000/api/v1/products?limit=10&offset=0'

# Query vượt ràng buộc: mong đợi 422.
curl -i 'http://127.0.0.1:8000/api/v1/products?limit=101'

# Mã hợp lệ về hình thức nhưng chưa tồn tại trong kho minh họa: 404.
curl -i http://127.0.0.1:8000/api/v1/products/999999

# Sai kiểu JSON của giá: 422 vì price_vnd được khai báo strict=True.
curl -i -X POST http://127.0.0.1:8000/api/v1/products \
  -H 'Content-Type: application/json' \
  -d '{"name":"Bút ghi chú","price_vnd":"15000"}'

# Trường dư bị cấm: mong đợi 422.
curl -i -X POST http://127.0.0.1:8000/api/v1/products \
  -H 'Content-Type: application/json' \
  -d '{"name":"Bút ghi chú","price_vnd":15000,"id":88}'
```

### Kiểm thử tự động ở hai lớp

Có thể viết các kiểm thử dưới đây trong `test_main.py` khi thực hành. Cài `pytest`, `httpx` trong môi trường phát triển để dùng `TestClient`.

```python
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_openapi_describes_contract():
    schema = app.openapi()
    paths = schema["paths"]

    create = paths["/api/v1/products"]["post"]
    assert create["operationId"] == "create_product_v1"
    assert create["requestBody"]["required"] is True
    assert "201" in create["responses"]

    read = paths["/api/v1/products/{product_id}"]["get"]
    assert "404" in read["responses"]
    parameter = next(p for p in read["parameters"] if p["name"] == "product_id")
    assert parameter["in"] == "path"
    assert parameter["required"] is True


def test_query_bounds_are_enforced():
    response = client.get("/api/v1/products", params={"limit": 0})
    assert response.status_code == 422


def test_create_rejects_extra_fields():
    response = client.post(
        "/api/v1/products",
        json={"name": "Sổ nhỏ", "price_vnd": 10000, "id": 500},
    )
    assert response.status_code == 422


def test_create_and_read_public_representation():
    response = client.post(
        "/api/v1/products",
        json={"name": "Sổ nhỏ", "price_vnd": 10000},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["currency"] == "VND"
    assert set(data) == {"id", "name", "price_vnd", "currency"}

    read = client.get(f"/api/v1/products/{data['id']}")
    assert read.status_code == 200
    assert read.json() == data


def test_missing_product_uses_documented_error_shape():
    response = client.get("/api/v1/products/999999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Không tìm thấy sản phẩm"}
```

Kiểm thử schema phát hiện sai đường dẫn, sai tên thao tác hoặc mất mô tả response. Kiểm thử HTTP phát hiện trường hợp “tài liệu nói một đằng, mã chạy một nẻo”. Hai lớp bổ sung cho nhau; chỉ kiểm tra `/docs` mở được là chưa đủ.

Bộ ví dụ dùng một kho bộ nhớ và giả định mã `999999` chưa tồn tại. Trong dự án lớn hơn, dùng fixture hoặc app factory để mỗi ca kiểm thử nhận kho giả riêng. Đừng để kết quả phụ thuộc vào dữ liệu từ lần chạy trước hoặc môi trường dùng chung.

Khi chủ động kiểm thử lỗi response model, lưu ý `TestClient` mặc định có thể ném lại ngoại lệ của máy chủ thay vì trả một đối tượng response `500`. Nếu mục tiêu là kiểm tra phản hồi lỗi ngoài HTTP, có thể tạo client với `raise_server_exceptions=False`. Không đổi lỗi đầu ra thành `422` chỉ để làm kiểm thử đi qua.

## 8. Giữ hợp đồng ổn định khi ứng dụng lớn lên

### Những thay đổi dễ gây hỏng client

| Thay đổi | Vì sao phải xem xét tương thích? |
|---|---|
| Đổi `/products` thành `/items` hoặc đổi prefix | Client đang gọi URL cũ không còn tới đúng thao tác |
| Đổi `price_vnd` thành `price` | Payload và mã đọc JSON cũ không còn khớp |
| Biến trường tùy chọn thành bắt buộc | Yêu cầu từng hợp lệ có thể bị `422` |
| Chuyển `limit` từ query sang body | Client không gửi dữ liệu ở nơi máy chủ mới chờ |
| Thêm `extra="forbid"` vào đầu vào từng cho trường dư | Một số payload đang dùng có thể bị từ chối |
| Đổi mã thành công từ `200` sang `201` | Client kiểm tra mã cụ thể hoặc SDK đã sinh có thể cần cập nhật |
| Đổi `operation_id` | Tên phương thức của client được sinh lại có thể thay đổi |
| Trả trực tiếp `JSONResponse` thay cho dữ liệu thường | Có thể đi vòng qua validation và lọc của response model |

Một `Response` hoặc `JSONResponse` được trả trực tiếp cho phép kiểm soát HTTP ở mức thấp hơn. Khi chọn cách đó, bạn phải tự bảo đảm nội dung, kiểu media và status code khớp schema đã công bố. Việc có `response_model` trong decorator không có nghĩa mọi nhánh trả response trực tiếp đều được lọc lại.

Không dùng việc ẩn endpoint khỏi OpenAPI bằng `include_in_schema=False` như biện pháp bảo mật. Endpoint vẫn có thể gọi được nếu không có kiểm soát truy cập thực sự.

Khi dùng alias, cũng phải xem tên trên đường truyền là hợp đồng. Tên thuộc tính Python, tên nhận ở validation và tên khi serialization có thể khác nhau; hãy gọi thử API và xem schema của cả request lẫn response, thay vì chỉ đọc class Pydantic.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ thêm `tags=["Admin"]` hoặc ẩn schema rồi coi API đã được bảo vệ | Tag chỉ nhóm tài liệu; ẩn schema không ngăn gọi URL. Dữ liệu vẫn có thể bị truy cập trái phép | Dùng dependency xác thực và kiểm tra quyền thực sự; khai báo cơ chế security phù hợp nếu có thông tin đăng nhập |
| Khai báo `name: str \| None` rồi mong client được bỏ trường | Trong Pydantic 2, khả năng nhận `null` không tạo giá trị mặc định; payload thiếu trường vẫn không hợp lệ | Nếu nghiệp vụ cho phép bỏ trường, dùng `name: str \| None = None`; nếu bắt buộc có mặt nhưng được null, giữ khai báo không mặc định |
| Chuyển `limit` sang body chỉ vì dùng phương thức `POST` | Nguồn dữ liệu phụ thuộc khai báo; client và server có thể đọc hai nơi khác nhau và nhận `422` | Dùng `Query()` hoặc `Body()` tường minh theo hợp đồng, rồi kiểm tra `parameters` hoặc `requestBody` trong OpenAPI |
| Chỉ khai báo response `404` hoặc `409` trong decorator mà không viết nhánh nghiệp vụ | Đây là metadata tài liệu, không phải điều kiện tự phát sinh lỗi; HTTP có thể vẫn trả thành công | Kiểm tra tồn tại hoặc xung đột, `raise HTTPException` với đúng mã và body; thêm kiểm thử cho nhánh đó |
| Dùng chung model nội bộ làm response và trả cả `internal_note` | Trường đã nằm trong model công khai sẽ không bị lọc đi; thông tin nội bộ có thể lộ cả trong `items` | Tách model đầu ra chỉ có trường được phép; dùng `ProductPage.items: list[ProductRead]` và kiểm tra khóa ở từng phần tử |
| Đặt `extra="forbid"` lên model phản hồi nhưng vẫn trả bản ghi có trường dư | Validation đầu ra từ chối bản ghi thay vì âm thầm lọc, dẫn tới lỗi máy chủ | Giữ chính sách bỏ qua trường dư ở model đầu ra như ví dụ, hoặc chủ động chuyển bản ghi sang đúng cấu trúc công khai trước khi trả |
| Trả `JSONResponse(row)` rồi mong `response_model` loại trường riêng | Response trả trực tiếp đi vòng qua quy trình validation và lọc thông thường; schema và dữ liệu có thể lệch nhau | Trả `dict` hoặc model để FastAPI xử lý; nếu thật sự cần response trực tiếp, tự tuần tự hóa qua model công khai và kiểm thử body, mã trạng thái |

## Bài thực hành

Mỗi bài bắt đầu độc lập từ `main.py` ở mục 4, dùng một kho dữ liệu mới cho kiểm thử và giữ nguyên các URL hiện có. Không cần hoàn thành bài trước để giải bài sau.

### Bài 1. Thêm query sắp xếp có giới hạn

**Đầu vào:** Kho có ba sản phẩm hợp lệ: `(id, name, price_vnd)` lần lượt là `(1, "Sổ", 129000)`, `(2, "Bút đỏ", 15000)`, `(3, "Bút xanh", 15000)`, đều dùng `VND`.

**Yêu cầu đầu ra:** Thêm `order_by` chỉ nhận `id` hoặc `price_vnd`, mặc định `id`; khi bằng giá thì ưu tiên `id` nhỏ hơn. Truy vấn `order_by=price_vnd&limit=1&offset=1` phải trả sản phẩm `id=3` và `total=3`. Viết kiểm thử cho `order_by=unknown` trả `422`, đồng thời kiểm tra OpenAPI đặt tham số này trong query với hai giá trị hợp lệ. Sắp xếp trước khi lấy trang.

### Bài 2. Phân biệt đầu vào sai với tài nguyên thiếu

**Đầu vào:** Kho ban đầu chỉ có `id=1`. Với POST, dùng tên hợp lệ “Bút” và lần lượt truyền `price_vnd` là `0`, `"0"`, `-1`, `null`; sau đó thử một body thiếu hẳn `price_vnd`. Với GET, gọi `?q=`, `/products/0` và `/products/999999` dưới prefix `/api/v1`.

**Yêu cầu đầu ra:** Lập bảng kết quả mong đợi cho tám yêu cầu, giải thích mỗi nhóm mã trạng thái và viết kiểm thử tham số hóa hoặc các assertion HTTP tương ứng. Chứng minh các POST bị từ chối không thêm bản ghi. Không sửa validation để làm đầu vào sai trở nên hợp lệ.

### Bài 3. Thêm lỗi nghiệp vụ nhưng không chỉ sửa tài liệu

**Đầu vào:** Kho có sản phẩm `id=1`, tên “Sổ học Python”, giá `129000`. Quy tắc mới so sánh tên trùng hoàn toàn, phân biệt hoa thường, không tự cắt khoảng trắng. Thử POST cùng tên với giá `10000`, rồi POST tên “Sổ mới” với cùng giá.

**Yêu cầu đầu ra:** Yêu cầu đầu trả `409` với `{"detail":"Tên sản phẩm đã tồn tại"}` và không thêm bản ghi; yêu cầu sau trả `201`. Bổ sung `409` và model lỗi vào đúng thao tác POST trong OpenAPI; viết kiểm thử cho cả hành vi HTTP, số bản ghi và sự có mặt của response đã khai báo. Nêu giới hạn của phép kiểm tra trùng trong bộ nhớ khi triển khai nhiều worker.

### Bài 4. Kiểm thử hồi quy hợp đồng công khai

**Đầu vào:** Kho riêng có bản ghi `id=1`, tên “Sổ”, giá `129000`, `currency="VND"` và `internal_note="Chỉ nội bộ"`. Payload tạo thêm là `{"name":"Bút","price_vnd":15000}`.

**Yêu cầu đầu ra:** Viết một kiểm thử độc lập cho luồng tạo, đọc lại, lấy danh sách; xác nhận từng sản phẩm công khai chỉ có `id`, `name`, `price_vnd`, `currency`. Kiểm tra OpenAPI vẫn có `201` cho POST, `404` cho GET chi tiết và response của danh sách lần theo `$ref` đến `ProductPage`, rồi đến model phần tử có đúng bốn trường công khai. Không dựa vào tên schema sinh ra cố định. Nếu đổi sang `JSONResponse` trả thẳng bản ghi nội bộ, chỉ ra assertion nào sẽ bắt được dữ liệu rò rỉ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Thêm tham số sau vào chữ ký `list_products`:

```python
order_by: Annotated[Literal["id", "price_vnd"], Query()] = "id",
```

Thay dòng tạo `rows` bằng `rows = sorted(products.values(), key=lambda row: (row[order_by], row["id"]))`; giữ phần lọc và phân trang như cũ. Tuple khóa sắp xếp tạo thứ tự phụ theo `id`, nên thứ tự giá là `2, 3, 1`; bỏ một phần tử rồi lấy một phần tử trả `id=3`, tổng vẫn là `3`. `Literal` loại `unknown` bằng validation nên HTTP phải trả `422`. Trong schema, lấy GET danh sách rồi tìm phần tử `parameters` có `name == "order_by"`, xác nhận `in == "query"` và `set(parameter["schema"]["enum"]) == {"id", "price_vnd"}`. Query này không tạo `requestBody` cho GET.

**Bài 2.** Bảng kết quả:

| Yêu cầu | Mã mong đợi | Giải thích |
|---|---:|---|
| POST giá `0` | `201` | Số nguyên bằng cận dưới `ge=0` hợp lệ |
| POST giá `"0"` | `422` | Strict validation không chuyển chuỗi thành số nguyên |
| POST giá `-1` | `422` | Vi phạm cận không âm |
| POST giá `null` | `422` | Trường giá không cho phép null |
| POST thiếu giá | `422` | Trường không có mặc định nên bắt buộc có mặt |
| GET danh sách `?q=` | `422` | Chuỗi rỗng vi phạm `min_length=1`; khác với bỏ `q` |
| GET chi tiết mã `0` | `422` | Path vi phạm `gt=0` trước khi vào endpoint |
| GET chi tiết mã `999999` | `404` | Mã thỏa kiểu và cận nhưng không có bản ghi |

Trong test, tạo kho riêng bằng fixture hoặc `monkeypatch`; với mỗi POST sai, ghi `before = len(main.products)`, gửi payload, rồi assert mã `422` và `len(main.products) == before`. Ca giá `0` phải làm số bản ghi tăng một. Dùng `json={"name": "Bút", "price_vnd": None}` để gửi JSON null, và `json={"name": "Bút"}` để biểu diễn thiếu trường; hai payload không có cùng ý nghĩa dù cùng bị từ chối ở đây.

**Bài 3.** Thêm `responses={409: {"model": ErrorMessage, "description": "Tên sản phẩm đã tồn tại"}}` vào decorator POST. Chèn nhánh sau vào đầu thân `create_product`, trước khi cấp `id` và lưu dữ liệu:

```python
if any(row["name"] == product.name for row in products.values()):
    raise HTTPException(status_code=409, detail="Tên sản phẩm đã tồn tại")
```

So sánh trực tiếp giữ đúng quy tắc phân biệt hoa thường đã giao; không tự đổi thành `casefold()` hoặc `strip()`. Với kho riêng, POST trùng phải trả đúng JSON lỗi và giữ số bản ghi là `1`; POST “Sổ mới” trả `201` và nâng lên `2`. Assert `"409" in app.openapi()["paths"]["/api/v1/products"]["post"]["responses"]` để bắt trường hợp có xử lý lỗi nhưng quên mô tả. Trong ứng dụng thật, kiểm tra trước bằng Python chưa đủ chống tranh chấp hoặc nhiều tiến trình; cần ràng buộc duy nhất và xử lý xung đột ở cơ sở dữ liệu theo cùng quy tắc tên.

**Bài 4.** Một kiểm thử có kho riêng và lần theo tham chiếu thay vì đoán tên schema:

```python
from fastapi.testclient import TestClient
import main


def test_public_contract(monkeypatch):
    monkeypatch.setattr(main, "products", {
        1: {"id": 1, "name": "Sổ", "price_vnd": 129000,
            "currency": "VND", "internal_note": "Chỉ nội bộ"}
    })
    client = TestClient(main.app)
    public_keys = {"id", "name", "price_vnd", "currency"}
    created = client.post("/api/v1/products", json={
        "name": "Bút", "price_vnd": 15000
    })
    assert created.status_code == 201
    data = created.json()
    assert set(data) == public_keys
    read = client.get(f"/api/v1/products/{data['id']}")
    assert read.status_code == 200
    assert read.json() == data
    listed = client.get("/api/v1/products")
    assert listed.status_code == 200
    assert len(listed.json()["items"]) == 2
    assert all(set(item) == public_keys for item in listed.json()["items"])

    schema = main.app.openapi()
    paths = schema["paths"]
    assert "201" in paths["/api/v1/products"]["post"]["responses"]
    assert "404" in paths["/api/v1/products/{product_id}"]["get"]["responses"]
    page_ref = paths["/api/v1/products"]["get"]["responses"]["200"][
        "content"]["application/json"]["schema"]["$ref"]
    page = schema["components"]["schemas"][page_ref.rsplit("/", 1)[-1]]
    item_ref = page["properties"]["items"]["items"]["$ref"]
    item = schema["components"]["schemas"][item_ref.rsplit("/", 1)[-1]]
    assert set(item["properties"]) == public_keys
```

Assertion `all(set(item) == public_keys for item in listed.json()["items"])` bắt rò rỉ trong danh sách; `set(data) == public_keys` bắt rò rỉ ở POST. Nếu thay nhánh trả bằng `JSONResponse` chứa nguyên bản ghi nội bộ, OpenAPI có thể vẫn giữ bốn trường trong khi kiểm thử HTTP thất bại. Vì thế cần cả hai lớp kiểm thử. `monkeypatch` hoàn nguyên kho sau test, tránh phụ thuộc dữ liệu từ test khác.

</details>

## Câu hỏi tự kiểm tra

1. Trong Pydantic 2, `name: str | None` và `name: str | None = None` khác nhau ở điều gì khi client bỏ trường `name`?
2. Vì sao `?limit=20` có thể được đọc thành số nguyên nhưng body có `"price_vnd":"15000"` lại bị từ chối trong ví dụ? `?q=null` có đồng nghĩa với không gửi `q` không?
3. Điều gì xảy ra nếu chỉ thêm response `404` vào decorator mà endpoint luôn trả một bản ghi mặc định khi không tìm thấy mã?
4. Một router mang tag `Admin` và endpoint bị ẩn khỏi OpenAPI đã đủ để bảo vệ dữ liệu chưa? Vì sao?
5. Vì sao model đầu vào cấm trường dư, trong khi model đầu ra của ví dụ lại không cấm chúng? Trả `JSONResponse` trực tiếp có giữ cơ chế lọc đó không?
6. Tăng `FastAPI(version="2.0.0")` có tự đổi đường dẫn sang `/api/v2` hay chọn phiên bản đặc tả OpenAPI mới không? Vì sao vẫn cần giữ `operation_id` ổn định?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Khai báo không mặc định vẫn bắt buộc trường có mặt, dù chấp nhận giá trị null; khai báo có `= None` cho phép bỏ trường và dùng mặc định. Tính bắt buộc và khả năng nhận null là hai trục độc lập của hợp đồng.
2. Query là văn bản trên URL và khai báo `limit: int` không strict cho phép chuyển đổi thích hợp. `price_vnd` được đặt `strict=True` nên body phải dùng số nguyên JSON thật. `?q=null` là chuỗi `"null"`, còn không gửi `q` mới dùng mặc định `None` của endpoint.
3. OpenAPI mô tả khả năng trả `404`, nhưng mã vẫn trả thành công với bản ghi mặc định. Khai báo metadata không tạo nhánh nghiệp vụ; phải sửa handler và kiểm thử để tài liệu và hành vi khớp nhau.
4. Chưa đủ: tag chỉ tổ chức tài liệu, còn ẩn schema không vô hiệu hóa URL. Cần xác thực và kiểm tra quyền ở luồng xử lý thực; một header thông thường cũng không tự tạo cơ chế bảo mật.
5. Cấm trường dư ở đầu vào giúp phát hiện trường client không được phép gửi hoặc gõ nhầm; đầu ra bỏ qua trường dư để trích phần công khai từ bản ghi nội bộ. Response trực tiếp đi vòng qua việc lọc thông thường, nên phải tự bảo đảm nội dung không chứa trường riêng.
6. `version` là thông tin phiên bản API trong tài liệu; prefix tuyến và phiên bản đặc tả là các cấu hình khác. `operation_id` có thể quyết định tên phương thức của SDK được sinh tự động, nên đổi nó vẫn có thể tác động mã client dù URL giữ nguyên.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu đủ ba thao tác với đường dẫn có cả `/api/v1` và `/products`; không có hai route trùng phương thức và đường dẫn.
- [ ] Kiểm tra mọi `operation_id` là duy nhất và giữ nguyên khi không chủ ý thay hợp đồng client.
- [ ] Kiểm tra OpenAPI đặt `product_id` ở path, `q`, `limit`, `offset` ở query và `ProductCreate` ở `requestBody`.
- [ ] Gọi thử bỏ trường bắt buộc, gửi null, giá chuỗi, giá âm và trường dư; xác nhận đúng nhánh `422` và không lưu bản ghi sai.
- [ ] Xác nhận giá bằng `0` hợp lệ, mã sản phẩm phải lớn hơn `0`, `limit` nằm trong `1–100` và `offset` không âm.
- [ ] Kiểm tra POST trả `201`, đọc thành công trả `200`, mã chưa tồn tại trả `404` với đúng body đã công bố.
- [ ] Kiểm tra JSON của POST, GET chi tiết và từng phần tử `items` đều không có `internal_note`.
- [ ] Kiểm tra `total` được tính sau lọc nhưng trước phân trang, kể cả trang rỗng do offset vượt cuối.
- [ ] Kiểm tra nhánh trả `Response` trực tiếp nếu có và đối chiếu nội dung với schema; không giả định `response_model` luôn lọc lại.
- [ ] Chạy kiểm thử hợp đồng schema lẫn HTTP với dữ liệu cô lập; nếu triển khai thật, thay kho bộ nhớ và thiết lập kiểm soát truy cập trước khi mở dịch vụ.

## Tổng kết

Khi đánh giá FastAPI cho một dịch vụ Python, điểm đáng chú ý là khả năng liên kết mã khai báo với hợp đồng có thể đọc bằng máy. Giá trị đó chỉ được giữ khi router, nguồn tham số, model đầu vào, model đầu ra, lỗi và hành vi HTTP cùng mô tả một API. Hãy coi OpenAPI là kết quả cần kiểm chứng của thiết kế ứng dụng, không phải phần trang trí được sinh ra sau cùng.

## Tài liệu tham khảo

- [FastAPI: Bigger Applications — Multiple Files](https://fastapi.tiangolo.com/tutorial/bigger-applications/): Tra cứu `APIRouter`, ghép prefix, tag và dependency khi tổ chức ứng dụng nhiều tệp.
- [FastAPI: Request Body](https://fastapi.tiangolo.com/tutorial/body/): Tra cứu cách model Pydantic trở thành body và schema yêu cầu, kết hợp với path và query.
- [FastAPI: Query Parameters and String Validations](https://fastapi.tiangolo.com/tutorial/query-params-str-validations/): Tra cứu `Annotated`, `Query`, tính bắt buộc, mặc định và danh sách query.
- [FastAPI: Response Model — Return Type](https://fastapi.tiangolo.com/tutorial/response-model/): Tra cứu validation, tuần tự hóa, lọc đầu ra và giới hạn của include/exclude so với schema công khai.
- [FastAPI: Additional Responses in OpenAPI](https://fastapi.tiangolo.com/advanced/additional-responses/): Tra cứu cách mô tả response bổ sung và trách nhiệm bảo đảm response thật khớp tài liệu.
- [Pydantic 2: Models — Extra data](https://docs.pydantic.dev/latest/concepts/models/#extra-data): Tra cứu chính sách `ignore`, `forbid`, `allow` và tác động của trường dư khi validation model.
