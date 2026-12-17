# Phân biệt phụ thuộc trực tiếp, gián tiếp, tùy chọn và phụ thuộc phát triển

> **Trọng tâm bài học:** phân loại phụ thuộc theo quan hệ với dự án, phạm vi sử dụng và điều kiện cài đặt, thay vì coi bốn tên gọi là bốn ngăn loại trừ nhau. **Nguyên tắc cốt lõi:** dự án trực tiếp dùng API, lệnh chạy hoặc thành phần cấu hình nào thì phải khai báo nhu cầu ấy đúng phạm vi; việc gói đã có sẵn qua một phụ thuộc khác không thay thế trách nhiệm khai báo.

## Mục tiêu học tập

Bài học này giúp bạn phân loại phụ thuộc để xây dựng, kiểm thử và phát hành ứng dụng Python từ công cụ dòng lệnh đến dịch vụ web. Sau bài học, bạn có thể:

- Xác định phụ thuộc nào dự án phải khai báo trực tiếp.
- Đọc một chuỗi phụ thuộc và giải thích vai trò của phụ thuộc gián tiếp.
- Tách tính năng cài thêm khỏi chức năng mặc định của ứng dụng.
- Tách bộ công cụ phát triển khỏi môi trường chạy ứng dụng.
- Chọn đúng nơi khai báo mà không nhầm khai báo nhu cầu với khóa phiên bản.

Một ứng dụng Python thường cần nhiều hơn những gói xuất hiện trong câu lệnh `import`: thư viện xử lý nghiệp vụ, trình điều khiển cơ sở dữ liệu, máy chủ chạy dịch vụ web, công cụ kiểm thử và các gói mà những thành phần đó cần đến. Nếu chỉ nhìn kết quả `pip list`, ta biết môi trường đang chứa gì nhưng chưa biết **vì sao từng gói có mặt** hoặc **gói đó thuộc trách nhiệm khai báo của ai**.

## 1. Bốn tên gọi không nằm trên cùng một trục

Sai lầm thường gặp là chia mọi gói thành bốn ngăn loại trừ nhau: trực tiếp, gián tiếp, tùy chọn hoặc phát triển. Thực tế, các tên gọi này trả lời những câu hỏi khác nhau.

| Trục phân loại | Câu hỏi | Các khả năng thường gặp |
| --- | --- | --- |
| Quan hệ với dự án | Ai yêu cầu gói này? | Dự án yêu cầu trực tiếp, hoặc một gói khác yêu cầu gián tiếp |
| Phạm vi sử dụng | Gói phục vụ hoạt động nào? | Chạy ứng dụng, phát triển/kiểm thử, xây dựng bản phân phối |
| Điều kiện cài đặt | Gói có cần trong mọi cấu hình không? | Mặc định, tính năng tùy chọn, điều kiện Python/hệ điều hành |

Vì vậy, một gói có thể đồng thời là:

- **Trực tiếp và phục vụ lúc chạy:** ứng dụng gọi API của một thư viện HTTP.
- **Trực tiếp và tùy chọn:** ứng dụng có chức năng xuất Excel, nhưng người dùng phải chọn cài tính năng đó.
- **Trực tiếp và phục vụ phát triển:** nhóm phát triển chủ động sử dụng `pytest` để kiểm thử.
- **Gián tiếp và phục vụ phát triển:** một thư viện được công cụ kiểm thử kéo vào.
- **Gián tiếp trong một tính năng tùy chọn:** thư viện mà bộ xuất báo cáo tùy chọn cần đến.

Trong bài, “phụ thuộc lúc chạy” là phụ thuộc cần để vận hành cấu hình ứng dụng đã chọn. Nó không đồng nghĩa với “gói bắt buộc cho mọi người dùng”. Khi bật một tính năng tùy chọn, các phụ thuộc của tính năng đó cũng trở thành cần thiết lúc chạy tính năng ấy.

## 2. Phụ thuộc trực tiếp: dự án chịu trách nhiệm yêu cầu

**Phụ thuộc trực tiếp** là gói mà dự án chủ động dựa vào và cần khai báo cho phạm vi sử dụng tương ứng. Với phụ thuộc lúc chạy, nhu cầu này thường thể hiện qua:

- Mã nguồn nhập và sử dụng API của gói.
- Câu lệnh khởi động ứng dụng gọi một chương trình do gói cung cấp.
- Cấu hình yêu cầu một trình điều khiển, bộ chuyển đổi hoặc plugin cụ thể.

Ví dụ:

```python
from sqlalchemy import create_engine

engine = create_engine("sqlite:///stockroom.db")
```

Dự án sử dụng SQLAlchemy trực tiếp. Tên phân phối dùng để cài là `SQLAlchemy`, còn tên dùng trong `import` là `sqlalchemy`. Không nên suy ra tên phân phối bằng cách máy móc sao chép tên module. Một gói phân phối có thể cung cấp nhiều module và tên cài đặt có thể khác tên nhập.

Một ví dụ khác không cần có `import uvicorn` trong mã ứng dụng:

```bash
uvicorn stockroom.web:app
```

Nếu đây là cách triển khai ASGI mà dự án cam kết hỗ trợ và tự cài đặt môi trường chạy, Uvicorn là một phụ thuộc trực tiếp của cấu hình triển khai đó. Tương tự, máy chủ WSGI hoặc tiến trình xử lý tác vụ nền có thể là phụ thuộc trực tiếp dù chỉ được gọi từ dòng lệnh.

### Dùng trực tiếp thì khai báo trực tiếp

Giả sử ứng dụng cài gói A, A phụ thuộc gói B. Bạn phát hiện B đã có sẵn nên bắt đầu nhập B trong mã ứng dụng nhưng không khai báo B.

```text
Trước khi ứng dụng dùng B:
Ứng dụng ──→ A ──→ B

Sau khi ứng dụng bắt đầu dùng API của B:
Ứng dụng ──→ A ──→ B
    └────────────→ B
```

Ở trạng thái thứ hai, B là phụ thuộc trực tiếp của ứng dụng, đồng thời vẫn xuất hiện trên một đường phụ thuộc gián tiếp. Dự án cần khai báo B. Nếu phiên bản mới của A không còn cần B, việc cài đặt ứng dụng vẫn phải cung cấp B vì chính ứng dụng đang sử dụng nó.

```mermaid
flowchart LR
    P["Ứng dụng"] --> A["Gói A: nhu cầu trực tiếp"]
    A --> B["Gói B: ứng dụng cũng dùng API"]
    P --> B
    P --> R["Extra báo cáo được chọn"]
    R --> E["Gói xuất báo cáo: trực tiếp, tùy chọn"]
    E --> X["Gói hỗ trợ: gián tiếp trong extra"]
    D["Đầu vào phát triển"] --> T["Công cụ kiểm thử: trực tiếp, phát triển"]
    T --> H["Gói hỗ trợ kiểm thử: gián tiếp"]
```

Các cạnh biểu diễn yêu cầu cài đặt trong cấu hình tương ứng. Hai cạnh đi vào B cho thấy một gói có thể nằm trên cả đường trực tiếp và đường gián tiếp; nhánh phát triển không tự trở thành nhánh lúc chạy ứng dụng.

Khai báo trực tiếp không có nghĩa là sao chép mọi gói đang cài vào danh sách đầu vào. Nó có nghĩa là dự án nhận trách nhiệm về những API, chương trình và thành phần cấu hình mà mình thực sự dựa vào.

## 3. Phụ thuộc gián tiếp: được kéo vào qua gói khác

**Phụ thuộc gián tiếp**, còn gọi là phụ thuộc bắc cầu, là gói được yêu cầu thông qua ít nhất một gói trung gian trong đồ thị phụ thuộc.

Sơ đồ sau dùng các tên gói giả định, không phải danh sách gói cần cài:

```text
stockroom-app
├── http-client
│   ├── transport-core
│   └── certificate-store
└── report-engine
    └── template-core
        └── text-helper
```

Xét từ `stockroom-app`:

- `http-client` và `report-engine` là phụ thuộc trực tiếp.
- `transport-core`, `certificate-store`, `template-core`, `text-helper` là phụ thuộc gián tiếp.
- `text-helper` nằm sâu hai bước sau `report-engine`, nhưng vẫn là phụ thuộc gián tiếp của ứng dụng.

Xét từ `report-engine`, `template-core` lại là phụ thuộc trực tiếp. Nhãn “trực tiếp” hay “gián tiếp” luôn cần một điểm nhìn, không phải thuộc tính vĩnh viễn của tên gói.

### Vì sao không liệt kê tất cả phụ thuộc gián tiếp như yêu cầu trực tiếp?

Trình cài đặt và bộ giải phụ thuộc sử dụng metadata của các gói để tìm những yêu cầu liên quan. Việc khai báo lại toàn bộ cây trong danh sách nhu cầu trực tiếp sẽ:

1. Làm mất thông tin về ý định thực sự của dự án.
2. Tăng số chỗ phải sửa khi thay thư viện hoặc đổi tính năng.
3. Có thể đưa thêm ràng buộc không cần thiết và gây xung đột.

Tuy nhiên, **không khai báo tất cả là trực tiếp** không có nghĩa là **không quản lý phụ thuộc gián tiếp**. Ứng dụng vẫn cần kiểm soát tập phiên bản được triển khai, theo dõi bản vá và kiểm thử thay đổi ở toàn bộ cây phụ thuộc.

Nếu cần tạm giới hạn một phiên bản gián tiếp do lỗi tương thích, hãy ghi rõ nguyên nhân và quản lý giới hạn đó trong cơ chế ràng buộc hoặc quy trình khóa phiên bản. Không nên thêm một gói vào danh sách nhu cầu trực tiếp chỉ để làm cây phụ thuộc trông “đủ”.

## 4. Phụ thuộc tùy chọn: chỉ cần khi chọn một khả năng

**Phụ thuộc tùy chọn** hỗ trợ một tính năng hoặc một biến thể của ứng dụng mà không phải mọi người dùng đều cần.

Ví dụ một ứng dụng quản lý kho có thể:

- Chạy cơ bản với SQLite.
- Kết nối PostgreSQL khi được cấu hình thêm trình điều khiển thích hợp.
- Xuất báo cáo Excel khi người dùng cài bộ xuất báo cáo.

Tính tùy chọn cần được thiết kế thật trong mã nguồn. Chỉ chuyển tên gói sang một mục “optional” không tự làm tính năng trở nên tùy chọn.

### Extras trong metadata dự án

Với dự án dùng metadata chuẩn trong `pyproject.toml`, các nhóm extras có thể được khai báo dưới `[project.optional-dependencies]`:

```toml
[project]
name = "stockroom-app"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "fastapi",
    "uvicorn",
    "SQLAlchemy",
]

[project.optional-dependencies]
postgres = ["psycopg[binary]"]
reports = ["openpyxl"]
```

Đây là **phần metadata minh họa**, không phải toàn bộ cấu hình đóng gói. Ví dụ giả định ứng dụng này luôn cung cấp dịch vụ web nên FastAPI, Uvicorn và SQLAlchemy thuộc cấu hình cơ bản. Một công cụ dòng lệnh không cần web không nên sao chép nguyên danh sách đó. Các yêu cầu trong ví dụ chưa đặt giới hạn phiên bản; sản phẩm thực tế cần chính sách tương thích và tập phiên bản triển khai đã được kiểm thử.

Các nhóm `postgres` và `reports` là extras của `stockroom-app`:

```bash
python -m pip install "stockroom-app[reports]"
python -m pip install "stockroom-app[postgres,reports]"
```

Những lệnh này chỉ áp dụng khi bản phân phối `stockroom-app` đã có trên nguồn cài đặt mà bạn sử dụng. Nếu đang làm việc với mã nguồn dự án, xem cách cài từ thư mục ở phần sau.

Cú pháp có ý nghĩa như sau:

- Cài `stockroom-app` luôn cài các phụ thuộc cơ bản của ứng dụng.
- Chọn `[reports]` bổ sung phụ thuộc của tính năng báo cáo, không thay thế tập cơ bản.
- Chọn `[postgres,reports]` kết hợp hai nhóm cùng tập cơ bản.
- Trong `psycopg[binary]`, phần `[binary]` là extra do **Psycopg** định nghĩa, khác với extra `postgres` do ứng dụng định nghĩa.

Chọn extra PostgreSQL chỉ cài các gói Python được khai báo. Nó không cài đặt hay khởi tạo máy chủ PostgreSQL, tài khoản, cơ sở dữ liệu hoặc bí mật kết nối. Các thành phần hạ tầng đó thuộc quy trình triển khai riêng.

### Giữ đường chạy cơ bản độc lập với tính năng tùy chọn

Nếu module khởi động ứng dụng nhập `openpyxl` vô điều kiện, người chỉ cài cấu hình cơ bản vẫn có thể gặp lỗi ngay khi khởi động. Một cách tổ chức đơn giản là chỉ nhập thư viện tại ranh giới tính năng:

```python
def export_excel(rows, output_path):
    try:
        import openpyxl
    except ModuleNotFoundError as exc:
        if exc.name != "openpyxl":
            raise
        raise RuntimeError(
            "Xuất Excel cần tính năng reports. "
            "Hãy cài ứng dụng với extra [reports]."
        ) from exc

    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    for row in rows:
        worksheet.append(list(row))
    workbook.save(output_path)
```

Ví dụ nhận `rows` là một tập các dòng, mỗi dòng chứa các giá trị ô. Mục đích chính là thể hiện ranh giới nhập thư viện, không phải xây dựng bộ báo cáo đầy đủ.

Kiểm tra `exc.name` giúp tránh biến một lỗi thiếu thành phần bên trong thư viện thành thông báo sai rằng người dùng chưa cài `openpyxl`. Những lỗi cài đặt hoặc lỗi nhập khác cần được giữ nguyên để chẩn đoán đúng.

Ứng dụng lớn hơn có thể tách tính năng thành module hoặc plugin riêng. Dù tổ chức theo cách nào, cần kiểm thử cả cấu hình không bật extra và cấu hình đã bật extra.

### Không nhầm extra với điều kiện môi trường

Một yêu cầu chỉ áp dụng trên Windows hoặc chỉ với một phiên bản Python nhất định là **phụ thuộc có điều kiện môi trường**. Nó không nhất thiết là tính năng để người dùng tùy chọn.

- Extra trả lời: “Người cài đặt chọn thêm tính năng nào?”
- Điều kiện môi trường trả lời: “Trong môi trường này, yêu cầu nào có hiệu lực?”

Cả hai có thể cùng xuất hiện trong một dự án, nhưng không nên dùng extras để che một thành phần vốn bắt buộc cho hệ điều hành đang chạy.

## 5. Phụ thuộc phát triển: cần cho quá trình làm ra ứng dụng

**Phụ thuộc phát triển** phục vụ xây dựng chất lượng và duy trì dự án, không phải chức năng mà ứng dụng cung cấp cho người dùng cuối.

| Nhu cầu | Ví dụ công cụ | Vai trò trong dự án minh họa |
| --- | --- | --- |
| Chạy bộ kiểm thử | `pytest` | Phát triển/kiểm thử |
| Kiểm tra quy tắc mã nguồn | `ruff` | Phát triển |
| Kiểm tra kiểu tĩnh | Một công cụ kiểm tra kiểu được nhóm chọn | Phát triển |
| Tạo tài liệu | Một bộ dựng tài liệu được nhóm chọn | Tài liệu/phát triển |
| Chạy máy chủ ASGI | `uvicorn` | Lúc chạy, nếu cấu hình triển khai yêu cầu |
| Truy cập cơ sở dữ liệu | `SQLAlchemy` | Lúc chạy |

Đừng phân loại chỉ theo máy đang sử dụng. SQLAlchemy được cài trên máy lập trình viên vẫn là phụ thuộc lúc chạy của ứng dụng. Ngược lại, một công cụ kiểm thử được cài trong máy chủ CI vẫn là phụ thuộc kiểm thử, không tự trở thành phụ thuộc sản xuất.

Một gói cũng có thể phục vụ hai phạm vi. Nếu cả ứng dụng lẫn kiểm thử đều dùng API của một thư viện, không thể loại thư viện đó khỏi môi trường chạy chỉ vì nó xuất hiện trong các bài kiểm thử.

### Nơi khai báo công cụ phát triển

Có nhiều cách quản lý đầu vào phát triển, tùy hệ công cụ của dự án:

- Một tệp yêu cầu như `requirements-dev.txt`.
- Nhóm phụ thuộc trong `pyproject.toml`, với trình quản lý hỗ trợ định dạng nhóm đó.
- Cấu hình riêng của trình quản lý dự án.

Tên tệp `requirements-dev.txt` là quy ước tổ chức, không phải cơ chế để `pip` tự nhận biết “dev”. Công cụ chỉ cài các yêu cầu mà bạn đưa cho nó. Tương tự, không nên giả định mọi trình cài đặt đều hiểu mọi kiểu nhóm trong `pyproject.toml`.

Một extra tên `dev` hoặc `test` vẫn là **extra công khai trong metadata của gói**. Nó có thể là lựa chọn có chủ đích để cung cấp bộ công cụ kiểm thử cho người cài đặt, nhưng không đồng nghĩa với một nhóm phát triển nội bộ. Hãy chọn dựa trên đối tượng cần cài, thay vì chỉ dựa trên tên nhóm.

### Phân biệt thêm phụ thuộc xây dựng

Các gói trong `[build-system].requires` phục vụ hệ thống xây dựng tạo bản phân phối. Chúng không tự trở thành phụ thuộc lúc chạy của ứng dụng.

Chẳng hạn, nếu một backend đóng gói được dùng để tạo wheel, backend đó có thể cần trong môi trường xây dựng nhưng không cần có trong môi trường chạy wheel đã tạo. Môi trường xây dựng cách ly cũng không có nghĩa là toàn bộ công cụ phát triển của dự án được tự động cài vào đó.

Không cần cố ép phụ thuộc xây dựng thành “runtime” hoặc “dev” để vừa một bảng phân loại đơn giản. Ghi đúng phạm vi giúp tránh đưa công cụ không cần thiết vào bản triển khai.

## 6. Một dự án, nhiều tập cài đặt có chủ đích

Tiếp tục với `stockroom-app`, giả định:

- Tính năng cơ bản là API quản lý kho, dùng SQLite khi chưa cấu hình cơ sở dữ liệu ngoài.
- Bộ triển khai cơ bản chạy API bằng Uvicorn.
- PostgreSQL và báo cáo Excel là hai khả năng cài thêm.
- Nhóm dùng `pytest` và `ruff` trong quá trình phát triển.

| Thành phần | Quan hệ với ứng dụng | Phạm vi/điều kiện | Nơi khai báo phù hợp trong ví dụ |
| --- | --- | --- | --- |
| FastAPI | Trực tiếp | Chạy cơ bản | `project.dependencies` |
| Uvicorn | Trực tiếp | Chạy cơ bản theo cách triển khai đã chọn | `project.dependencies` |
| SQLAlchemy | Trực tiếp | Chạy cơ bản | `project.dependencies` |
| Psycopg với extra `binary` | Trực tiếp | Chạy khi chọn PostgreSQL | Extra `postgres` |
| openpyxl | Trực tiếp | Chạy khi chọn báo cáo Excel | Extra `reports` |
| pytest | Trực tiếp | Kiểm thử | Đầu vào phát triển |
| Ruff | Trực tiếp | Kiểm tra mã | Đầu vào phát triển |
| Một gói do pytest yêu cầu, ứng dụng không dùng riêng | Gián tiếp | Kiểm thử | Metadata của pytest; tập phiên bản kiểm thử đã giải |
| Một gói do openpyxl yêu cầu, ứng dụng không dùng riêng | Gián tiếp | Chạy trong cấu hình báo cáo | Metadata của openpyxl; tập phiên bản tương ứng |

Phân loại “trực tiếp” trong bảng dựa trên nhu cầu của cả dự án, rồi tách phạm vi khai báo. Nó không có nghĩa là phải đưa mọi dòng trực tiếp vào `project.dependencies`.

### Cài từ mã nguồn trong môi trường cách ly

Giả sử dự án đã có cấu trúc và cấu hình đóng gói hợp lệ. Từ thư mục gốc dự án, tạo môi trường bằng Python đã chọn:

```bash
python -m venv .venv
```

Sau khi kích hoạt môi trường ảo theo shell đang dùng, các lệnh dưới đây dùng `python -m pip` để gắn thao tác cài đặt với đúng trình thông dịch.

Cài cấu hình cơ bản từ mã nguồn:

```bash
python -m pip install .
```

Cài bản phát triển dạng editable cùng hai tính năng tùy chọn:

```bash
python -m pip install -e ".[postgres,reports]"
```

Dấu ngoặc vuông là cú pháp extras; dấu ngoặc kép giúp shell không diễn giải các ký tự đó theo cách khác. Editable phục vụ việc thay đổi mã nguồn trong quá trình phát triển, không phải lựa chọn mặc định cho triển khai sản xuất.

Một đầu vào phát triển đơn giản có thể được viết như sau:

```text
# requirements-dev.txt
-e .
pytest
ruff
```

Sau đó cài từ thư mục gốc dự án:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
python -m ruff check .
```

`-e .` đưa chính dự án và các phụ thuộc cơ bản của nó vào môi trường. Hai dòng còn lại bổ sung công cụ phát triển. Nếu cần chạy bộ kiểm thử cho tính năng Excel, môi trường kiểm thử còn phải chọn extra `reports`; công cụ kiểm thử không tự suy ra điều đó từ tên bài kiểm thử.

Đây là ví dụ về **tách đầu vào theo mục đích**, chưa phải quy trình triển khai tái lập hoàn chỉnh. Khi đưa vào CI hoặc phát hành, dự án còn cần quản lý các phiên bản đã được giải và kiểm thử cho từng cấu hình được hỗ trợ.

## 7. Danh sách nhu cầu khác với tập phiên bản đã giải

Hai câu hỏi cần được tách biệt:

1. **Dự án cần gì để hoạt động?** Đây là ý định được khai báo bằng phụ thuộc trực tiếp, extras và các đầu vào theo phạm vi.
2. **Lần cài đặt này dùng chính xác những phiên bản nào?** Đây là kết quả giải phụ thuộc và là đối tượng của quy trình khóa phiên bản.

| Loại dữ liệu | Điều cần thể hiện | Không nên suy ra |
| --- | --- | --- |
| Metadata nhu cầu | Những gói dự án yêu cầu, phạm vi tương thích, extras | Mọi môi trường đều sẽ chọn cùng phiên bản |
| Đầu vào phát triển | Những công cụ nhóm chủ động sử dụng | Các công cụ đó cần ở máy chạy sản phẩm |
| Tập phiên bản khóa | Các phiên bản được chọn cho cấu hình và môi trường thuộc phạm vi khóa | Mọi gói trong đó đều là phụ thuộc trực tiếp |
| Bản liệt kê môi trường | Những gì đang cài trong môi trường được quan sát | Đó là danh sách nhu cầu sạch của dự án |

Ví dụ, lệnh sau có ích khi quan sát một môi trường:

```bash
python -m pip freeze
```

Nhưng đầu ra không cho biết gói nào được cài do yêu cầu trực tiếp, gói nào được kéo vào, hay gói nào còn sót lại từ thử nghiệm trước. Một ảnh chụp môi trường nhiều dự án dùng chung càng không thể thay thế cho việc xác định nhu cầu của một ứng dụng.

Tương tự, ràng buộc phiên bản không phải yêu cầu cài đặt. Với `pip`, một tệp constraints được truyền qua `-c` giới hạn phiên bản của các gói khi chúng được yêu cầu; việc ghi tên gói vào constraints không tự buộc cài gói ấy. Đây là điểm khác với tệp requirements được dùng làm đầu vào yêu cầu cài.

### Có khóa riêng vẫn phải khai báo đúng

Một tập khóa chứa gói B hôm nay có thể che lỗi ứng dụng dùng B nhưng không khai báo B. Khi giải lại từ đầu, chuyển cấu hình hoặc thay thư viện A vốn kéo B vào, lỗi sẽ xuất hiện.

Vì vậy cần đồng thời:

- Khai báo đúng các phụ thuộc trực tiếp trong đúng phạm vi.
- Ghi nhận tập phiên bản đã giải phục vụ tái lập môi trường.
- Kiểm thử từ môi trường sạch để phát hiện phần phụ thuộc đang bị che khuất.

## Ví dụ hoàn chỉnh: CLI quản lý kho với báo cáo cài thêm

Đây là dự án nhỏ độc lập `stockroom-mini`, dùng để kiểm chứng việc tách phụ thuộc mà không cần triển khai toàn bộ API ở phần trên. Đầu vào là mã hàng `PEN`, số lượng tồn `12` và tệp SQLite cục bộ `stock.db`. Đầu ra cơ bản là danh sách tồn kho; đầu ra khi chọn extra `reports` là `report.xlsx` có tiêu đề và dòng `PEN, 12`. Lệnh `add` **đặt số lượng hiện tại**, không cộng dồn số lượng.

Tạo một thư mục làm việc mới với bốn tệp sau. Các lệnh chạy từ thư mục này, trên shell POSIX với Python từ 3.11 có `venv`, `pip` và `sqlite3`. Đây là mã minh họa để tự kiểm chứng, không phải kết quả kiểm thử của một bản phát hành hay một bộ phiên bản khóa.

### Cấu hình đóng gói và đầu vào phát triển

Tệp `pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "stockroom-mini"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = []

[project.optional-dependencies]
reports = ["openpyxl"]

[project.scripts]
stockroom-mini = "stockroom_cli:main"

[tool.setuptools]
py-modules = ["stockroom_cli"]
```

Tệp `requirements-dev.txt`:

```text
-e .
pytest
```

Trong ví dụ này, `setuptools` là phụ thuộc xây dựng, `pytest` là phụ thuộc trực tiếp cho kiểm thử và `openpyxl` là phụ thuộc trực tiếp lúc chạy tính năng báo cáo. `sqlite3`, `argparse`, `contextlib` và `sys` thuộc thư viện chuẩn, không thêm chúng vào danh sách gói cài từ chỉ mục. Những phụ thuộc mà `openpyxl` tự yêu cầu vẫn do metadata của nó khai báo; ứng dụng không dùng riêng API của chúng. Các yêu cầu chưa khóa phiên bản, vì mục đích ở đây là phân loại đầu vào.

### Mã ứng dụng hoàn chỉnh

Tệp `stockroom_cli.py`:

```python
import argparse
import sqlite3
import sys
from contextlib import closing


def nonnegative_int(value):
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Số lượng phải là số nguyên") from exc
    if number < 0:
        raise argparse.ArgumentTypeError("Số lượng không được âm")
    return number


def export_excel(rows, output_path):
    try:
        import openpyxl
    except ModuleNotFoundError as exc:
        if exc.name != "openpyxl":
            raise
        raise RuntimeError(
            'Xuất Excel cần extra reports: cài từ mã nguồn bằng '
            'python -m pip install ".[reports]"'
        ) from exc

    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = "Stock"
    worksheet.append(["SKU", "Số lượng"])
    for sku, quantity in rows:
        worksheet.append([sku, quantity])
        # Mã hàng là dữ liệu văn bản, không phải công thức bảng tính.
        worksheet.cell(row=worksheet.max_row, column=1).data_type = "s"
    workbook.save(output_path)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="stockroom-mini")
    parser.add_argument("--db", default="stock.db")
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add")
    add.add_argument("sku")
    add.add_argument("quantity", type=nonnegative_int)
    commands.add_parser("list")
    export = commands.add_parser("export")
    export.add_argument("output")
    args = parser.parse_args(argv)

    try:
        with closing(sqlite3.connect(args.db)) as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS stock ("
                "sku TEXT PRIMARY KEY, "
                "quantity INTEGER NOT NULL CHECK (quantity >= 0))"
            )
            if args.command == "add":
                with connection:
                    connection.execute(
                        "INSERT INTO stock (sku, quantity) VALUES (?, ?) "
                        "ON CONFLICT(sku) DO UPDATE SET quantity=excluded.quantity",
                        (args.sku, args.quantity),
                    )
                print(f"{args.sku}: {args.quantity}")
                return 0
            rows = connection.execute(
                "SELECT sku, quantity FROM stock ORDER BY sku"
            ).fetchall()

        if args.command == "list":
            print("SKU\tSố lượng")
            for sku, quantity in rows:
                print(f"{sku}\t{quantity}")
        else:
            export_excel(rows, args.output)
            print(f"Đã ghi {args.output}")
    except (OSError, sqlite3.Error, RuntimeError) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Tệp `test_stockroom.py`:

```python
import pytest

from stockroom_cli import main


def test_basic_flow(tmp_path, capsys):
    database = str(tmp_path / "stock.db")
    assert main(["--db", database, "add", "PEN", "12"]) == 0
    capsys.readouterr()
    assert main(["--db", database, "list"]) == 0
    assert capsys.readouterr().out == "SKU\tSố lượng\nPEN\t12\n"


def test_reject_negative_quantity(tmp_path):
    database = tmp_path / "stock.db"
    with pytest.raises(SystemExit) as error:
        main(["--db", str(database), "add", "PEN", "-1"])
    assert error.value.code == 2
    assert not database.exists()
```

### Cài đặt, chạy và nghiệm thu ba cấu hình

**Cấu hình cơ bản:** tạo môi trường mới chỉ cài dự án, không cài bộ dev hay extra. Những lệnh dưới đây không cần kích hoạt môi trường vì dùng đường dẫn trình thông dịch và chương trình cụ thể.

```bash
python -m venv .venv-core
.venv-core/bin/python -m pip install .
.venv-core/bin/stockroom-mini --db stock.db add PEN 12
.venv-core/bin/stockroom-mini --db stock.db list
.venv-core/bin/python -m pip check
```

Lệnh `add` in `PEN: 12`; lệnh `list` in hai dòng sau, với hai cột ngăn bằng tab:

```text
SKU     Số lượng
PEN     12
```

`pip check` kiểm tra các yêu cầu đã khai báo trong metadata, không phát hiện được mọi phụ thuộc trực tiếp bị quên khai báo. Chạy thực tế luồng cơ bản trong môi trường sạch vẫn là điều kiện cần.

**Nhánh ngoại lệ thiếu extra:** trong chính môi trường cơ bản, gọi:

```bash
.venv-core/bin/stockroom-mini --db stock.db export report.xlsx
```

Lệnh kết thúc với mã `2`, thông báo thiếu extra `reports` và không tạo tệp báo cáo mới. Các lệnh `add` và `list` vẫn hoạt động. Nếu đã có báo cáo từ lần chạy trước, không dùng sự tồn tại của tệp cũ để kết luận lần xuất mới thành công. Nhánh nhập thư viện chỉ chuyển đổi lỗi thiếu chính `openpyxl`; nếu thiếu module nội bộ khác, lỗi nhập được giữ lại để chẩn đoán môi trường hỏng.

**Cấu hình báo cáo:** dùng môi trường riêng, chọn rõ extra và đọc lại tệp vừa xuất để kiểm chứng cả sản phẩm đầu ra:

```bash
python -m venv .venv-reports
.venv-reports/bin/python -m pip install ".[reports]"
.venv-reports/bin/stockroom-mini --db stock.db export report.xlsx
.venv-reports/bin/python -m pip check
.venv-reports/bin/python -c 'from openpyxl import load_workbook; w = load_workbook("report.xlsx", read_only=True); assert list(w.active.values) == [("SKU", "Số lượng"), ("PEN", 12)]; w.close()'
```

**Cấu hình phát triển:** tạo môi trường thứ ba rồi chạy hai bài kiểm thử cơ bản. Chúng không yêu cầu `openpyxl`, chứng minh đường chạy mặc định không phụ thuộc tính năng báo cáo.

```bash
python -m venv .venv-dev
.venv-dev/bin/python -m pip install -r requirements-dev.txt
.venv-dev/bin/python -m pytest -q
```

Bốn quyết định thiết kế chính:

1. **Để runtime cơ bản chỉ dùng thư viện chuẩn:** CLI và SQLite đủ cho dữ kiện của ví dụ, nên không cần sao chép FastAPI, Uvicorn hay SQLAlchemy từ kịch bản web. Mỗi khai báo phải xuất phát từ nhu cầu thật của sản phẩm.
2. **Nhập `openpyxl` tại ranh giới xuất báo cáo:** người không cài extra vẫn dùng được kho; chọn extra là thêm khả năng chứ không sửa mã nguồn hay thay thế phần cơ bản.
3. **Tách công cụ kiểm thử khỏi metadata runtime:** người cài wheel không phải nhận `pytest`; nhóm phát triển cài nó có chủ đích qua `requirements-dev.txt`. Backend đóng gói nằm ở phạm vi xây dựng riêng.
4. **Kiểm chứng trong các môi trường riêng:** cài thêm extra rồi gỡ tên gói chính chưa chắc gỡ hết gói gián tiếp. Tạo môi trường mới tránh việc gói sót lại che lỗi khai báo.

Trường hợp biên khác: số lượng `0` hợp lệ, số âm bị từ chối trước khi mở cơ sở dữ liệu; cơ sở dữ liệu chưa có hàng vẫn liệt kê tiêu đề và có thể xuất bảng tính chỉ chứa tiêu đề. Nếu thư mục đích không tồn tại hoặc không ghi được báo cáo, lỗi I/O trả mã `2`; người vận hành cần sửa đường dẫn hoặc quyền ghi, không cài thêm extra để chữa sai loại lỗi.

## Lỗi thường gặp và cách sửa

### “Máy tôi đã có gói nên không cần khai báo”

**Biểu hiện:** chạy được trong môi trường cá nhân nhưng báo `ModuleNotFoundError` ở CI hoặc máy triển khai.

**Nguyên nhân/hệ quả:** môi trường cá nhân chứa gói cài thủ công hoặc gói bắc cầu, che khuất nhu cầu trực tiếp bị bỏ sót; bản cài mới không có cam kết cung cấp gói đó.

**Cách sửa:** tìm nơi ứng dụng trực tiếp sử dụng gói, khai báo trong phạm vi tương ứng và kiểm tra lại từ môi trường sạch. Đừng chỉ cài thủ công trên máy bị lỗi rồi bỏ qua đầu vào của dự án.

### “Mọi gói trong kết quả freeze đều là phụ thuộc trực tiếp”

**Biểu hiện:** danh sách đầu vào chứa cả công cụ cũ, plugin thử nghiệm và nhiều gói không rõ lý do tồn tại.

**Nguyên nhân/hệ quả:** nhầm ảnh chụp những gì đang cài với ý định của dự án; thay một thư viện sẽ khó biết những dòng nào còn cần và dễ giữ ràng buộc thừa.

**Cách sửa:** xây lại danh sách nhu cầu từ mã nguồn, lệnh chạy và cấu hình dự án. Giữ việc khóa tập phiên bản là một bước riêng, không làm mất phân loại trực tiếp/gián tiếp.

### “Không import thì không phải phụ thuộc trực tiếp”

**Biểu hiện:** máy chủ web hoặc trình điều khiển cơ sở dữ liệu bị thiếu dù kiểm tra các câu lệnh `import` tưởng như đã đầy đủ.

**Nguyên nhân/hệ quả:** chỉ quét mã nguồn mà bỏ qua chương trình chạy từ shell và thành phần nạp qua cấu hình; tiến trình không khởi động được trên máy triển khai sạch.

**Cách sửa:** kiểm tra cả lệnh triển khai, cấu hình plugin, URL trình điều khiển và các tiến trình nền mà dự án chịu trách nhiệm vận hành.

### “Đặt trong optional-dependencies là đủ”

**Biểu hiện:** người không chọn extra vẫn không khởi động được ứng dụng.

**Nguyên nhân/hệ quả:** module khởi động nhập thư viện tùy chọn vô điều kiện; metadata nói tính năng là tùy chọn nhưng mã nguồn lại bắt buộc nó trong mọi cấu hình.

**Cách sửa:** tách đường nhập và đường gọi tính năng. Thông báo rõ cách bật tính năng khi người dùng gọi nó, đồng thời giữ chức năng cơ bản chạy được khi chưa cài extra.

### “Máy chủ sản xuất cứ cài cả bộ dev cho chắc”

**Biểu hiện:** bản triển khai chứa các công cụ không phục vụ vận hành, lớn hơn và có thêm thành phần phải theo dõi cập nhật.

**Nguyên nhân/hệ quả:** dùng chung đầu vào phát triển và lúc chạy thay vì tách mục đích; thêm công cụ không chữa được lỗi thiếu khai báo runtime và làm rộng tập gói phải bảo trì.

**Cách sửa:** xây dựng, kiểm thử và chạy ứng dụng trong những phạm vi môi trường có chủ đích. Chỉ đưa vào môi trường chạy những gì cấu hình sản phẩm thực sự cần, kể cả các extras được chọn cho sản phẩm đó.

### “Gói gián tiếp thì không liên quan đến mình”

**Biểu hiện:** nâng một thư viện đầu vào làm thay đổi gói sâu trong cây và gây lỗi ngoài dự kiến.

**Nguyên nhân/hệ quả:** chỉ rà gói trực tiếp mà bỏ qua thay đổi bắc cầu; cùng một mã ứng dụng vẫn có thể đổi hành vi khi tập phiên bản đã giải thay đổi.

**Cách sửa:** xem thay đổi của toàn bộ tập phiên bản, kiểm thử luồng quan trọng và theo dõi vấn đề tương thích hoặc bảo mật ở cả phụ thuộc gián tiếp. Không cần đổi nhãn nó thành trực tiếp để nhận trách nhiệm vận hành.

## Bài thực hành

### Bài 1. Phân loại đồ thị phụ thuộc

Một dự án `ledger-tool` có những đặc điểm sau. Đây là tình huống giả định độc lập, không yêu cầu cài các gói mang tên giả định:

1. Lệnh dòng lệnh của dự án trực tiếp dùng thư viện `cli-core`.
2. `cli-core` yêu cầu `terminal-style`. Mã dự án không dùng riêng API của `terminal-style`.
3. Tính năng xuất bảng tính dùng `sheet-export`, chỉ được bật khi người cài chọn extra `spreadsheet`.
4. `sheet-export` yêu cầu `xml-helper`; dự án không dùng riêng `xml-helper`.
5. Nhóm chạy kiểm thử bằng `pytest` và kiểm tra mã bằng `ruff`.
6. Cấu hình triển khai mới có một tiến trình nền được khởi động bằng chương trình do gói `job-runner` cung cấp. Tiến trình đó là thành phần bắt buộc của cấu hình này.
7. Sau một lần sửa mã, dự án trực tiếp nhập thêm API của `terminal-style`.

Hãy trả lời:

- Trước thay đổi ở mục 7, gói nào là trực tiếp và gói nào là gián tiếp?
- Những gói nào chỉ thuộc cấu hình bảng tính?
- Có nên đưa `pytest` và `ruff` vào phụ thuộc lúc chạy không?
- `job-runner` có phải phụ thuộc trực tiếp dù mã nguồn không nhập nó không?
- Sau mục 7, điều gì cần thay đổi trong khai báo?

**Đầu ra:** bảng gồm tên gói, quan hệ trước thay đổi và phạm vi sử dụng; năm câu giải thích ngắn tương ứng với các câu hỏi trên.

### Bài 2. Tách đầu vào chạy và phát triển

Dự án `invoice-cli` dùng trực tiếp `requests` để gọi API hóa đơn và `decimal` của thư viện chuẩn để tính tiền. Nhóm dùng `pytest` để kiểm thử, `ruff` để kiểm tra mã. Dự án đã có cấu hình đóng gói hợp lệ, không có tính năng tùy chọn. Một tệp `constraints.txt` chứa duy nhất `pytest<9`.

**Yêu cầu đầu ra:** viết phần `dependencies` trong `[project]`, toàn bộ `requirements-dev.txt`, rồi giải thích liệu lệnh `python -m pip install -c constraints.txt .` có tự cài `pytest` hay không. Không tự thêm gói chỉ vì nó thường đi cùng `requests`.

### Bài 3. Sửa ranh giới tính năng tùy chọn

Dự án `booklist` đã khai báo extra `xlsx = ["openpyxl"]`. Môi trường cơ bản chỉ cài dự án, không có `openpyxl`. Tệp `books.py` đang viết sai như sau:

```python
import openpyxl


def list_books():
    return ["Dế Mèn", "Lão Hạc"]


def export_books(path):
    workbook = openpyxl.Workbook()
    for title in list_books():
        workbook.active.append([title])
    workbook.save(path)
```

**Yêu cầu đầu ra:** viết lại tệp để `import books` và `list_books()` hoạt động trong môi trường cơ bản; gọi `export_books()` khi thiếu `openpyxl` phải báo cách cài extra `xlsx`. Không che một lỗi thiếu module nội bộ khác của thư viện. Nêu kết quả mong đợi khi cài extra và khi thư viện tồn tại nhưng thiếu module nội bộ.

### Bài 4. Thiết kế cấu hình triển khai và kiểm thử

Dự án `parcel-api` dùng trực tiếp FastAPI và SQLAlchemy; lệnh khởi động là `uvicorn parcel_api.web:app`. Cấu hình cơ bản dùng SQLite. Cấu hình PostgreSQL yêu cầu `psycopg[binary]`, chọn qua extra `postgres`. Bộ kiểm thử gọi trực tiếp API của `httpx` và dùng `pytest`; nhóm dùng Ruff để kiểm tra mã. Không giả định SQLAlchemy sẽ cài sẵn trình điều khiển PostgreSQL.

**Yêu cầu đầu ra:** viết khóa `dependencies` bên trong `[project]` và phần extras tương ứng, viết đầu vào phát triển, đồng thời thiết kế ma trận kiểm thử ít nhất ba môi trường riêng: runtime cơ bản, runtime PostgreSQL, phát triển/kiểm thử. Với mỗi hàng, nêu tập cài, thao tác nghiệm thu và điều kiện lỗi cần phân biệt. Cho biết vì sao chọn extra chưa đủ để kiểm thử truy vấn PostgreSQL. Không cần viết toàn bộ dịch vụ web.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

### Bài 1

| Gói | Quan hệ trước mục 7 | Phạm vi |
| --- | --- | --- |
| `cli-core` | Trực tiếp | Chạy công cụ dòng lệnh |
| `terminal-style` | Gián tiếp qua `cli-core` | Chạy công cụ dòng lệnh |
| `sheet-export` | Trực tiếp | Chạy khi chọn extra `spreadsheet` |
| `xml-helper` | Gián tiếp qua `sheet-export` | Chạy khi chọn extra `spreadsheet` |
| `pytest` | Trực tiếp | Kiểm thử |
| `ruff` | Trực tiếp | Phát triển/kiểm tra mã |
| `job-runner` | Trực tiếp trong cấu hình triển khai mới | Chạy tiến trình nền |

Không đưa `pytest` và `ruff` vào phụ thuộc lúc chạy chỉ vì chúng là phụ thuộc trực tiếp của quá trình phát triển. `job-runner` cần được khai báo cho cấu hình triển khai sử dụng nó vì lệnh vận hành dựa vào chương trình mà gói cung cấp.

Sau mục 7, `terminal-style` cần được khai báo trực tiếp trong phạm vi mà mã sử dụng API của nó. Nó vẫn có thể đồng thời được `cli-core` yêu cầu, nhưng sự tồn tại của đường gián tiếp không thay thế trách nhiệm khai báo mới của dự án.

Trước mục 7, các gói trực tiếp là `cli-core`, `sheet-export`, `pytest`, `ruff` và `job-runner` trong cấu hình mới; `terminal-style` và `xml-helper` là gián tiếp. Chỉ `sheet-export` và `xml-helper` thuộc nhánh bảng tính trong tình huống đã cho, vì không có nhu cầu nào khác yêu cầu chúng.

### Bài 2

Trong `pyproject.toml`, giữ nguyên các metadata hợp lệ đã có và đặt dòng sau bên trong bảng `[project]`:

```toml
dependencies = ["requests"]
```

Tệp `requirements-dev.txt`:

```text
-e .
pytest
ruff
```

`requests` là nhu cầu trực tiếp lúc chạy; `decimal` là thư viện chuẩn nên không khai báo gói cài. `pytest` và `ruff` phục vụ phát triển, không đưa vào runtime. Lệnh có `-c constraints.txt .` không tự cài `pytest`: constraint chỉ giới hạn phiên bản **nếu** một yêu cầu cài cần đến nó. Muốn dùng ràng buộc đó cho bộ dev thì chạy `python -m pip install -c constraints.txt -r requirements-dev.txt`.

### Bài 3

Tệp `books.py` sau sửa:

```python
def list_books():
    return ["Dế Mèn", "Lão Hạc"]


def export_books(path):
    try:
        import openpyxl
    except ModuleNotFoundError as exc:
        if exc.name != "openpyxl":
            raise
        raise RuntimeError(
            'Xuất sách cần extra xlsx: python -m pip install ".[xlsx]" '
            'từ thư mục mã nguồn booklist'
        ) from exc

    workbook = openpyxl.Workbook()
    for title in list_books():
        workbook.active.append([title])
    workbook.save(path)
```

Đường nhập thư viện đã chuyển vào tính năng cần nó, vì vậy nhập module và liệt kê sách không cần extra. Khi thiếu chính `openpyxl`, gọi xuất báo cáo phát sinh `RuntimeError` có hướng dẫn cài. Khi cài `.[xlsx]` trong môi trường mới và dùng đường dẫn ghi được, tệp xuất chứa hai dòng `Dế Mèn`, `Lão Hạc`. Nếu một module nội bộ khác bị thiếu, `exc.name` khác `openpyxl` nên lỗi `ModuleNotFoundError` được ném lại; thông báo “chưa cài extra” khi ấy sẽ làm chẩn đoán sai.

### Bài 4

`dependencies` là **khóa mảng trong `[project]`**, không phải một bảng TOML tên `[project.dependencies]`. Dùng phần metadata sau cùng các trường tên, phiên bản và cấu hình đóng gói hợp lệ của dự án:

```toml
[project]
name = "parcel-api"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = ["fastapi", "SQLAlchemy", "uvicorn"]

[project.optional-dependencies]
postgres = ["psycopg[binary]"]
```

Đầu vào phát triển `requirements-dev.txt`:

```text
-e .
pytest
httpx
ruff
```

| Môi trường riêng | Tập cài từ thư mục gốc | Nghiệm thu | Nhánh lỗi cần phân biệt |
| --- | --- | --- | --- |
| Runtime cơ bản | `python -m pip install .` | Khởi động bằng Uvicorn; gọi endpoint đọc/ghi SQLite; chạy `pip check` qua đúng Python | Không được yêu cầu Psycopg khi chưa chọn PostgreSQL; lỗi khởi động do nhập driver vô điều kiện là lỗi thiết kế |
| Runtime PostgreSQL | `python -m pip install ".[postgres]"` | Cấp máy chủ và cấu hình PostgreSQL thử nghiệm, khởi động API rồi đọc/ghi qua kết nối thật | Thiếu driver là lỗi tập cài; sai tài khoản, URL hay máy chủ không sẵn sàng là lỗi cấu hình/hạ tầng khác |
| Phát triển/kiểm thử | `python -m pip install -r requirements-dev.txt` | Chạy `python -m pytest` và `python -m ruff check .`; kiểm thử API bằng `httpx` | Nếu có bộ test PostgreSQL, hàng này phải chọn thêm extra và cấp hạ tầng thử nghiệm, không trông chờ `pytest` kéo driver vào |

Uvicorn trực tiếp dù xuất hiện qua lệnh chạy; `httpx` trực tiếp trong phạm vi kiểm thử dù nó có thể đã được công cụ khác kéo vào. Extra PostgreSQL chỉ cài gói Python, không cung cấp máy chủ, cơ sở dữ liệu, tài khoản hay schema. Các bí mật kết nối của môi trường thử nghiệm phải được cấp ngoài mã nguồn và không ghi vào metadata gói.

</details>

## Câu hỏi tự kiểm tra

1. Một gói được cả ứng dụng và thư viện A yêu cầu có bắt buộc chỉ được gắn một trong hai nhãn trực tiếp/gián tiếp không? Vì sao?
2. Vì sao `uvicorn` có thể là phụ thuộc trực tiếp dù không có câu lệnh `import uvicorn`?
3. Extra `reports` và marker theo hệ điều hành khác nhau ở quyết định cài đặt nào?
4. Một extra tên `dev` khác gì một nhóm phát triển nội bộ hoặc tệp `requirements-dev.txt`?
5. Vì sao `pip freeze` không đủ để xác định danh sách nhu cầu trực tiếp của dự án?
6. Backend trong `[build-system].requires` có tự được cài vào môi trường chạy wheel không?
7. `pip check` báo thành công có chứng minh ứng dụng không quên khai báo bất kỳ thư viện trực tiếp nào không?

<details>
<summary>Mở đáp án Câu hỏi 1–7</summary>

1. **Không.** Nhãn mô tả đường yêu cầu nhìn từ dự án: có cạnh trực tiếp và đồng thời có đường qua A. Dự án vẫn khai báo gói vì mã của chính nó dựa vào API đó.
2. **Vì lệnh vận hành dựa vào chương trình do gói cung cấp.** Trách nhiệm khai báo không chỉ đến từ câu lệnh nhập module; môi trường sạch phải có máy chủ để chạy cấu hình đã cam kết.
3. **Extra do người cài chọn tính năng; marker do môi trường quyết định hiệu lực của yêu cầu.** Một driver bắt buộc trên hệ điều hành cụ thể không trở thành tính năng tùy chọn chỉ vì nó có điều kiện môi trường.
4. **Extra được công bố trong metadata bản phân phối và người cài có thể chọn qua cú pháp `[dev]`.** Nhóm nội bộ/tệp yêu cầu phục vụ quy trình phát triển và cần công cụ hoặc lệnh cài tương ứng; tên “dev” không tự tạo ra sự cách ly runtime.
5. **Nó chỉ chụp các gói/phiên bản đang có.** Kết quả không ghi lại đầy đủ ý định, phạm vi hoặc lý do gói có mặt, nên có thể lẫn gói bắc cầu và gói sót từ thử nghiệm khác.
6. **Không.** Backend thuộc phạm vi xây dựng; metadata runtime là tập yêu cầu khác. Nếu ứng dụng thật sự dùng API backend lúc chạy thì đó là nhu cầu runtime riêng phải khai báo, không suy ra từ `[build-system]`.
7. **Không.** Công cụ kiểm tra tính phù hợp giữa gói đã cài và yêu cầu đã khai báo; nó không suy luận tất cả API/lệnh ứng dụng sẽ dùng. Cần rà đầu vào và chạy các luồng được hỗ trợ trong môi trường sạch để phát hiện nhu cầu bị bỏ sót.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu từng thư viện ngoài được ứng dụng nhập trực tiếp với khai báo nhu cầu trong đúng phạm vi.
- [ ] Đối chiếu lệnh chạy web, tiến trình nền, driver và plugin với tập cài của cấu hình triển khai tương ứng.
- [ ] Kiểm tra tên phân phối khác tên module nhập; không thêm các module thư viện chuẩn như `sqlite3` vào danh sách gói cài.
- [ ] Gắn mỗi extra với tính năng cụ thể; metadata chọn extra phải bổ sung đúng gói cần cho tính năng đó.
- [ ] Tạo môi trường sạch chỉ cài cấu hình cơ bản, rồi khởi động và chạy luồng chính khi chưa có gói tùy chọn.
- [ ] Gọi tính năng chưa cài extra để xác nhận lỗi hướng dẫn đúng cách bật, không che lỗi nhập module nội bộ khác.
- [ ] Tạo môi trường riêng có extra, chạy luồng thành công và kiểm tra nội dung đầu ra, không chỉ sự tồn tại của tệp cũ.
- [ ] Tách đầu vào dev, runtime và build; xác nhận bản cài runtime không nhận công cụ kiểm thử do chính khai báo của dự án.
- [ ] Lưu riêng ý định phụ thuộc và tập phiên bản triển khai đã giải/kiểm thử; ghi lý do cho mọi giới hạn tạm đối với gói gián tiếp.
- [ ] Chạy `python -m pip check` qua đúng môi trường và chạy kiểm thử các cấu hình được hỗ trợ, kể cả dữ liệu rỗng, giá trị biên và lỗi hạ tầng.

## Kết luận

Khi quyết định một gói thuộc đâu, hãy lần lượt hỏi:

1. **Dự án có chủ động dựa vào API, lệnh chạy hoặc cấu hình của gói không?** Nếu có, đó là nhu cầu trực tiếp trong phạm vi tương ứng.
2. **Gói chỉ xuất hiện vì gói khác yêu cầu?** Đó là quan hệ gián tiếp, vẫn cần được quản lý trong tập phiên bản triển khai.
3. **Gói cần cho mọi cấu hình, một tính năng được chọn, hay chỉ quá trình phát triển?** Câu trả lời quyết định nơi khai báo và môi trường cài đặt.

Khai báo đúng cho biết ứng dụng **cần gì**. Khóa phiên bản và kiểm thử cho biết tập gói được chọn **có hoạt động cùng nhau hay không**. Hai việc bổ sung cho nhau, không thay thế nhau.

## Tài liệu tham khảo

- [Python Packaging User Guide — Đặc tả `pyproject.toml`](https://packaging.python.org/en/latest/specifications/pyproject-toml/): tra cứu `dependencies`, `optional-dependencies` và sự khác biệt với yêu cầu của hệ thống xây dựng.
- [Python Packaging User Guide — Dependency specifiers](https://packaging.python.org/en/latest/specifications/dependency-specifiers/): tra cứu cách biểu diễn yêu cầu, extras và marker điều kiện môi trường.
- [Python Packaging User Guide — Dependency Groups](https://packaging.python.org/en/latest/specifications/dependency-groups/): tra cứu nhóm phụ thuộc không đưa vào metadata bản phân phối, để phân biệt nhóm nội bộ với extra công khai.
- [pip — User Guide, Constraints Files](https://pip.pypa.io/en/stable/user_guide/#constraints-files): tra cứu vai trò giới hạn phiên bản của constraints và vì sao constraints không tự tạo yêu cầu cài đặt.
- [Python — Tài liệu thư viện `venv`](https://docs.python.org/3/library/venv.html): tra cứu cách tạo môi trường cách ly để kiểm chứng riêng cấu hình cơ bản, cấu hình extra và cấu hình phát triển.
