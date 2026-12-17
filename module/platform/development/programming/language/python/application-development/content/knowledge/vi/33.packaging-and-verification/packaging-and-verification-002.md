# Đồng bộ phiên bản ứng dụng, requires-python, phụ thuộc runtime, console script và changelog trước khi build

> **Trọng tâm bài học:** đối chiếu phiên bản, miền Python, phụ thuộc runtime, console script và changelog như một hợp đồng phát hành thống nhất. **Nguyên tắc cốt lõi:** mỗi kết luận phải lần về được nguồn khai báo và bằng chứng trong fixture; nhất quán khi đọc nguồn chưa chứng minh artifact hay ứng dụng đã hoạt động.

## Mục tiêu học tập

- Lập bảng dấu vết cho năm thông tin phát hành và chỉ ra nguồn có thẩm quyền của từng thông tin.
- Đối chiếu mức sàn Python và dependency runtime với import, không nhầm với nhu cầu build hoặc phát triển.
- Kiểm tra tham chiếu console script theo tên lệnh, module, callable và chữ ký hàm bằng đọc nguồn.
- Đề xuất bộ nội dung metadata, mã nguồn và changelog cùng bản đích mà không nhân đôi số phiên bản thủ công.
- Viết kết luận bàn giao phân biệt rõ điều đã rà soát tĩnh, ngoại lệ còn chặn và bằng chứng thực thi còn thiếu.

## 1. Vì sao phải chốt năm thông tin cùng nhau?

Một ứng dụng có thể chạy trên máy người viết nhưng vẫn mang thông tin phát hành sai: tên phiên bản trong mã nguồn khác metadata, Python được khai báo quá cũ, thư viện cần lúc chạy chỉ có trong môi trường phát triển, lệnh CLI trỏ vào hàm đã đổi tên, hoặc changelog chưa thông báo việc bỏ hỗ trợ một nhóm người dùng. Build thành công, nếu xảy ra, cũng không tự sửa các mâu thuẫn này.

Bài học này xây dựng một bước **rà soát tĩnh trước build** cho ứng dụng Python. Đầu ra là một bộ thay đổi nhất quán và hồ sơ bàn giao có căn cứ, chưa phải wheel, sdist hay một bản phát hành đã được kiểm chứng bằng thực thi.

Năm câu hỏi cần trả lời cho cùng một phiên bản đích:

| Thông tin | Câu hỏi phải chốt | Hậu quả điển hình nếu lệch |
|---|---|---|
| Phiên bản ứng dụng | Bản mã này được nhận diện bằng phiên bản nào? | Người dùng báo lỗi nhưng nhóm đối chiếu nhầm bản |
| `requires-python` | Interpreter nào được phép nhận bản này? | Cài được theo khai báo nhưng lỗi khi import |
| Phụ thuộc runtime | Khi chỉ có ứng dụng và các phụ thuộc khai báo, còn thiếu gì? | Máy phát triển chạy được, môi trường sạch thiếu thư viện |
| Console script | Người dùng gọi tên lệnh nào, lệnh ấy tìm hàm ở đâu? | Có tên lệnh nhưng không tìm thấy module hoặc callable |
| Changelog | Người nâng cấp cần biết và thay đổi điều gì? | Nâng cấp làm hỏng tác vụ cũ mà không có hướng dẫn |

Trong phát triển ứng dụng Python, hợp đồng này còn áp dụng cho dịch vụ web, worker tác vụ nền và công cụ quản trị dữ liệu. Ví dụ xuyên suốt ở đây chỉ dùng một CLI offline nhỏ để tập trung vào metadata, không cần cơ sở dữ liệu, API, máy chủ hay tài khoản ngoài.

**Giới hạn thực hành:** chỉ đọc và đề xuất nội dung tệp trong fixture thuộc quyền sở hữu của người học. Không chạy ứng dụng, không build, không cài gói, không xuất bản, không truy cập hệ thống thật và không dùng thông tin xác thực. Những đầu ra được ghi là “kỳ vọng” bên dưới đều là tiêu chí cho vòng kiểm chứng sau, không phải kết quả đã chạy.

## 2. Fixture: một bản đích nhưng nhiều dấu vết cũ

### 2.1. Quyết định sản phẩm đã được xác nhận trong tình huống giả định

Nhóm sở hữu fixture `so-phien-ban` đang chuẩn bị bản **`1.0.0`**, kế tiếp bản `0.8.0`. Ứng dụng đọc một tệp TOML do người dùng cung cấp, lấy danh sách phiên bản và in phiên bản lớn nhất theo quy tắc phiên bản Python.

Các quyết định của nhóm:

- Từ bản đích, Python tối thiểu là **3.11**, thay vì 3.9. Mã dùng trực tiếp `tomllib`, không có nhánh thay thế cho interpreter cũ.
- Thư viện `packaging` được dùng trong đường chạy chính để so sánh phiên bản.
- Giữ tên lệnh công khai `so-phien-ban`; hàm tiếp nhận lệnh hiện là `main` trong module `so_phien_ban.cli`.
- Dùng phiên bản tĩnh ở `pyproject.toml` làm nguồn phiên bản có thẩm quyền. Không lấy phiên bản từ Git trong fixture này.
- Khoảng phụ thuộc `packaging>=24.0,<25` là phạm vi minh họa nhóm muốn đưa đi kiểm chứng, không phải khuyến nghị dùng một nhánh thư viện cũ cho dự án mới.
- Chưa phát hành và chưa có ngày phát hành được xác nhận.

Việc chọn `1.0.0` là chính sách của nhóm trong tình huống này. Không suy ra rằng mọi dự án bỏ Python cũ đều bắt buộc tăng major theo chuẩn metadata.

### 2.2. Cây nguồn liên quan

```text
so-phien-ban-fixture/
├── pyproject.toml
├── CHANGELOG.md
├── README.md
└── src/
    └── so_phien_ban/
        ├── __init__.py
        └── cli.py
```

Ba tên sau có vai trò khác nhau:

| Vai trò | Giá trị trong fixture |
|---|---|
| Tên distribution, dùng để nhận diện metadata gói | `so-phien-ban` |
| Tên import package | `so_phien_ban` |
| Tên lệnh công khai | `so-phien-ban` |

Không thay dấu gạch nối thành dấu gạch dưới ở mọi nơi bằng một thao tác thay thế toàn cục. Tên trong metadata, biểu thức import và tên lệnh phải được đọc theo đúng vai trò.

### 2.3. Bản khai báo đang bị lệch

Đây là **trích đoạn có lỗi để rà soát**, chưa phải cấu hình để sử dụng:

```toml
[build-system]
requires = ["setuptools", "packaging>=24.0,<25"]
build-backend = "setuptools.build_meta"

[project]
name = "so-phien-ban"
version = "0.8.0"
requires-python = ">=3.9"
dependencies = []

[project.scripts]
so-phien-ban = "so_phien_ban.cli:run"
```

Các bằng chứng kèm theo:

- `cli.py` đang import `tomllib`, `packaging.version.Version` và khai báo `def main() -> int`.
- `__init__.py` còn dòng `__version__ = "0.8.0"`.
- README còn ghi “Python 3.9+”.
- Changelog có mục `[Unreleased]` ghi “Thay đổi bộ đọc cấu hình”, chưa nêu tác động nâng cấp.

Chỉ sửa `version` thành `1.0.0` chưa đủ. Cần nối mỗi sai lệch với một bằng chứng và sửa cả những lời hứa dành cho người dùng.

## 3. Mô hình đối chiếu: một bộ quyết định, nhiều nơi biểu diễn

Không nhất thiết mọi thông tin nằm trong cùng một tệp. Điều quan trọng là mỗi thông tin có nguồn có thẩm quyền và các nơi sử dụng nó không mâu thuẫn.

```text
Quyết định cho bản 1.0.0
        │
        ├── pyproject.toml: version, Python, runtime dependencies, scripts
        ├── mã nguồn: import, callable, cách đọc phiên bản
        ├── tài liệu: yêu cầu môi trường, tên lệnh, hướng dẫn nâng cấp
        └── changelog: thay đổi và tác động của đúng bản đích
                         │
                         ▼
               Hồ sơ đủ điều kiện chuyển sang build
               (chưa chứng minh artifact hoạt động)
```

Sơ đồ dưới đây biểu diễn cổng quyết định của cùng quy trình, không phải lệnh để chạy build:

```mermaid
flowchart TD
    A["Chốt năm quyết định của bản đích"] --> B["Đọc metadata và nguồn trong fixture"]
    B --> C["Đối chiếu README và changelog"]
    C --> D{"Còn mâu thuẫn hoặc thiếu căn cứ?"}
    D -->|Có| E["Ghi điểm chặn và đề xuất sửa"]
    E --> B
    D -->|Không| F["Lập hồ sơ bàn giao tĩnh"]
    F --> G["Ghi việc kiểm chứng sau còn chờ"]
```

Một bảng dấu vết nên được lập trước khi sửa:

| Quyết định | Nguồn chính trong fixture | Nơi phải đối chiếu |
|---|---|---|
| Phiên bản đích `1.0.0` | `[project].version` | Changelog, cách hiển thị phiên bản, tài liệu bản đích |
| Python tối thiểu 3.11 | `requires-python` và chính sách hỗ trợ | Import `tomllib`, README, kế hoạch kiểm chứng interpreter |
| Cần `packaging` lúc chạy | Import trong `cli.py` | `[project].dependencies`, ranh giới dev/build/runtime |
| Lệnh công khai giữ nguyên | `[project.scripts]` | Module, tên hàm, chữ ký hàm, README |
| Chưa phát hành | Trạng thái chuẩn bị bản đích | Changelog không có tuyên bố đã phát hành |

“Đồng bộ” không có nghĩa là chép cùng một chuỗi phiên bản vào hàng chục tệp. Với phiên bản, cách tốt hơn thường là giảm số nơi phải nhập tay. PyPA mô tả các chiến lược lấy phiên bản từ metadata, mã nguồn hoặc hệ thống quản lý phiên bản; cần chọn một chiến lược phù hợp backend thay vì trộn chúng mà không có quy tắc. [Single-sourcing the Project Version](https://packaging.python.org/en/latest/discussions/single-source-version/).

## 4. Cách xem xét từng thành phần

### 4.1. Phiên bản: phân biệt giá trị gốc và nơi hiển thị

Trong fixture, khai báo chính là:

```toml
[project]
version = "1.0.0"
```

Không đồng thời khai báo `dynamic = ["version"]`. Với trường `version`, phải chọn giá trị tĩnh hoặc để backend cung cấp theo cấu hình động hợp lệ; không đặt cả hai. Cú pháp phiên bản phải phù hợp quy tắc phiên bản của hệ sinh thái Python. [Đặc tả pyproject.toml](https://packaging.python.org/en/latest/specifications/pyproject-toml/).

Các ví dụ để đọc đúng ý nghĩa:

| Chuỗi | Cách hiểu trong kế hoạch phát hành |
|---|---|
| `1.0.0` | Bản đích final của fixture |
| `1.0.0rc1` | Release candidate, không được mô tả như đã là final |
| `1.0.0.dev1` | Bản phát triển, không phải cách viết khác của final |

Không dùng so sánh chuỗi thông thường để xác định phiên bản mới hơn. Chẳng hạn `1.10.0` phải được xem là mới hơn `1.9.0`; so sánh từ điển trên chuỗi có thể cho kết luận sai. Quy tắc thứ tự phiên bản và hậu tố được quy định riêng, không dựa vào độ dài chuỗi. [Version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/).

Ở runtime, fixture đọc phiên bản bằng `importlib.metadata.version("so-phien-ban")`. API này đọc metadata của **distribution đã được cài trong môi trường**, không tự đọc `pyproject.toml` của thư mục đang mở. Nếu distribution không hiện diện, có thể nhận `PackageNotFoundError`. [Tài liệu importlib.metadata cho Python 3.11](https://docs.python.org/3.11/library/importlib.metadata.html).

Hệ quả thiết kế trong fixture:

- Bỏ hằng `__version__ = "0.8.0"` không còn được dùng, thay vì đổi nó rồi tiếp tục duy trì hai bản sao.
- Không thêm fallback trả về `"1.0.0"` hoặc `"0.0.0"` khi thiếu metadata. Fallback như vậy có thể che giấu việc đang xem nhầm môi trường.
- Không đọc `pyproject.toml` từ thư mục làm việc để trả lời `--version`: thư mục người dùng đang đứng không phải nguồn metadata của distribution đã cài.
- Nếu ứng dụng đã có người dùng phụ thuộc vào `package.__version__`, việc bỏ thuộc tính đó phải được xem xét riêng. Fixture giả định không công bố thuộc tính này như API.

### 4.2. `requires-python`: giới hạn dựa vào yêu cầu thật của mã

`requires-python = ">=3.11"` thể hiện miền interpreter được chấp nhận cho bản này; nó không phải phụ thuộc có tên `python` trong `dependencies`. Ở metadata phân phối, thông tin tương ứng là `Requires-Python`; công cụ cài đặt có thể dùng trường này khi chọn bản ứng dụng. Trường ấy không nhận environment marker nối bằng dấu chấm phẩy. [Core metadata: Requires-Python](https://packaging.python.org/en/latest/specifications/core-metadata/#requires-python).

Lý do cụ thể cho mức sàn của fixture: `tomllib` được thêm vào thư viện chuẩn từ Python **3.11**. Hàm `tomllib.load()` nhận đối tượng tệp đọc nhị phân, vì vậy ví dụ dùng chế độ `"rb"`. [Tài liệu tomllib cho Python 3.11](https://docs.python.org/3.11/library/tomllib.html).

Bảng suy luận tĩnh:

| Interpreter giả định | Có thỏa `>=3.11`? | Kết luận của bài này |
|---|---:|---|
| Python 3.9 | Không | Không thuộc phạm vi hỗ trợ mới |
| Python 3.10 | Không | Không thuộc phạm vi hỗ trợ mới |
| Python 3.11 | Có | Nằm ở biên dưới, phải có trong kế hoạch kiểm chứng sau |
| Python 3.12 | Có | Được khoảng khai báo cho phép, chưa phải bằng chứng đã chạy tốt |

Khoảng cho phép và danh sách đã kiểm chứng là hai thông tin khác nhau. Không ghi “đã hỗ trợ đầy đủ trên mọi Python mới hơn” chỉ từ một toán tử `>=`. Nếu dự án cần chặn một phiên bản cụ thể hoặc có giới hạn trên, phải có căn cứ kỹ thuật và kế hoạch theo dõi, không thêm giới hạn tùy tiện để làm bảng trông an toàn hơn.

Nếu sản phẩm buộc giữ Python 3.9, phải thay đổi thiết kế: sử dụng nhánh import/backport thích hợp, khai báo phụ thuộc có điều kiện và kiểm chứng lại đường chạy tương ứng. Chỉ hạ con số trong `requires-python` không tạo ra khả năng tương thích. Nhánh đó không thuộc bản sửa của fixture hiện tại.

README và các bảng hỗ trợ còn ghi 3.9 phải được sửa cùng lần thay đổi. Classifier, nếu có, không thay thế `requires-python` để điều khiển việc chọn interpreter khi cài đặt. [Writing your pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/).

### 4.3. Phụ thuộc runtime: đi từ đường chạy, không đi từ môi trường cá nhân

Tách ba nhóm nhu cầu trước khi sửa cấu hình:

| Nhóm | Ví dụ trong fixture | Câu hỏi nhận diện |
|---|---|---|
| Runtime | `packaging` | Mã ứng dụng có cần nó để cung cấp hành vi thông thường không? |
| Build | `setuptools` | Backend có cần nó để chuẩn bị metadata hoặc tạo artifact không? |
| Phát triển/kiểm chứng | Công cụ kiểm thử, định dạng, phân tích tĩnh nếu nhóm chọn | Chỉ người phát triển hoặc quy trình kiểm chứng có cần không? |

`[build-system].requires` dành cho phụ thuộc của hệ thống build, còn `[project].dependencies` dành cho phụ thuộc của dự án và được biểu diễn thành `Requires-Dist`. Đặt một thư viện runtime chỉ trong nhóm build không khai báo nhu cầu runtime của ứng dụng. [Đặc tả pyproject.toml](https://packaging.python.org/en/latest/specifications/pyproject-toml/).

Trong fixture, danh sách import phải giải thích được như sau:

| Import trong `cli.py` | Nguồn cung cấp | Quyết định khai báo |
|---|---|---|
| `argparse`, `pathlib` | Thư viện chuẩn | Không đưa vào `dependencies` |
| `importlib.metadata` | Thư viện chuẩn trong miền Python của fixture | Không thêm một gói backport chỉ vì thấy tên import |
| `tomllib` | Thư viện chuẩn từ Python 3.11 | Giữ sàn 3.11, không khai báo một gói `tomllib` |
| `packaging.version` | Distribution ngoài `packaging` | Đưa vào runtime dependencies |

Bản đề xuất:

```toml
[project]
dependencies = [
    "packaging>=24.0,<25",
]
```

Đọc khoảng này là đồng thời đáp ứng mức sàn và giới hạn trên, không phải “chọn bất kỳ một trong hai”. Khoảng được dùng cho các bản final minh họa ở đây: `24.0` và `24.2` nằm trong khoảng; `23.2` và `25.0` nằm ngoài. Cách viết các điều kiện phiên bản được chuẩn hóa riêng. [Version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/).

Hai lưu ý về bằng chứng:

1. Metadata ở tag chính thức `packaging` **24.0** khai báo Python `>=3.7`, nên mức tối thiểu của chính dependency này không mâu thuẫn với Python 3.11. Điều đó không chứng minh toàn bộ ứng dụng đã tương thích. [pyproject.toml của packaging 24.0](https://github.com/pypa/packaging/blob/24.0/pyproject.toml).
2. API `Version` dùng trong ví dụ có trong mã nguồn chính thức ở tag 24.0. Đây là căn cứ cho việc chọn API ở biên dưới, chưa phải bằng chứng đã kiểm thử mọi phiên bản trong khoảng. [Mã nguồn packaging.version ở tag 24.0](https://github.com/pypa/packaging/blob/24.0/src/packaging/version.py).

Không tự nhận `>=24.0` là mức tối thiểu tuyệt đối của API: API có thể tồn tại sớm hơn. Ở đây đó là mức sàn do nhóm fixture chọn để đưa đi kiểm chứng. Giới hạn `<25` cũng là ranh giới chính sách của fixture, không phải quy tắc rằng mọi dependency đều cần chặn major tiếp theo.

Không thay `dependencies` bằng bản chụp toàn bộ môi trường phát triển. Tệp yêu cầu môi trường hoặc lockfile phục vụ việc chọn bộ phiên bản cụ thể; metadata ứng dụng mô tả nhu cầu của distribution. Hai loại thông tin có thể cùng tồn tại nhưng không thay nhau một cách tự động. [install_requires vs requirements files](https://packaging.python.org/en/latest/discussions/install-requires-vs-requirements/).

Nếu có dependency tùy chọn, đường chạy mặc định phải không bắt buộc nó trước khi người dùng chọn tính năng. Chỉ chuyển `packaging` vào một extra không giải quyết được gì ở fixture: import đầu module và chức năng chính vẫn cần nó. [Hướng dẫn khai báo optional-dependencies](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/#dependencies-optional-dependencies).

Một marker có hình thức như `"thu-vien; python_version < '3.11'"` dùng để biểu diễn nhu cầu có điều kiện, không làm interpreter thiếu tính năng tự có thêm tính năng. Tên thư viện trong ví dụ cú pháp này chỉ là ký hiệu, không phải dependency được đề nghị cài. [Dependency specifiers](https://packaging.python.org/en/latest/specifications/dependency-specifiers/).

### 4.4. Console script: đối chiếu tên lệnh, module và callable

Khai báo đích:

```toml
[project.scripts]
so-phien-ban = "so_phien_ban.cli:main"
```

Vế trái là tên lệnh. Vế phải là tham chiếu `module:object`, không phải đường dẫn `src/so_phien_ban/cli.py`, không có phần mở rộng `.py` và không viết `main()`.

Theo quy tắc console script, callable được gọi **không có đối số truyền trực tiếp**; hàm có thể tự phân tích tham số dòng lệnh và trả mã thoát số nguyên. Trả `None` tương đương mã thoát 0. Wrapper lệnh là sản phẩm công cụ cài đặt tạo ra từ entry point, không phải tệp cần tự viết tay trong thư mục nguồn. [Entry points specification](https://packaging.python.org/en/latest/specifications/entry-points/#use-for-scripts).

Với fixture, người rà soát lần theo chuỗi sau bằng cách đọc tệp:

```text
so-phien-ban
  → so_phien_ban.cli
  → src/so_phien_ban/cli.py
  → def main() -> int
  → đọc tham số bằng argparse
  → xử lý dữ liệu và trả 0 khi hoàn tất
```

Các điều kiện cần được chốt:

- `cli.py` thực sự có `main`, không chỉ có `run` hoặc một tên gần giống.
- `main` không yêu cầu đối số vị trí bắt buộc như `main(config_path)`.
- Package chứa module được cấu hình để nằm trong phạm vi thu thập mã nguồn.
- Tên lệnh trong README giữ nguyên như quyết định sản phẩm.
- Import module không tự chạy tác vụ hoặc sửa dữ liệu. Trong fixture, xử lý đầu vào chỉ nằm trong `main`.

Nếu cần đổi tên lệnh ở dự án thật, phải quyết định rõ giữ alias cũ hay ngừng hỗ trợ nó, rồi ghi tác động nâng cấp. Không lặng lẽ đổi tên lệnh chỉ để khớp tên thư mục mới.

### 4.5. Changelog: nói tác động, không chỉ mô tả tệp đã sửa

Trong bài này changelog là tài liệu do nhóm quy ước, không phải trường metadata để backend tự suy ra phiên bản. Tiêu đề changelog phải khớp bản đích nhưng không đóng vai nguồn sinh phiên bản thứ hai.

Mục “Sửa `pyproject.toml`” chưa giúp người dùng nâng cấp. Với fixture, cần nêu:

- Python 3.9 và 3.10 không còn thuộc phạm vi hỗ trợ của bản đích.
- `packaging` là phụ thuộc runtime được khai báo rõ.
- Tên lệnh `so-phien-ban` được giữ; entry point được sửa sang `main`.
- Phiên bản hiển thị sẽ lấy từ metadata của distribution thay vì hằng cũ.
- Người còn dùng Python dưới 3.11 cần giữ bản đang dùng cho đến khi nâng interpreter và hoàn tất kiểm chứng nâng cấp.

Không ghi ngày phát hành chưa được quyết định. Không ghi “đã sửa và đã kiểm thử thành công” khi mới có đề xuất tĩnh. Những việc chưa làm phải thể hiện bằng trạng thái chờ, không được biến thành lời khẳng định trong changelog.

## 5. Sản phẩm mẫu: bộ nội dung đích nhất quán của fixture

Các khối dưới đây là **bản đề xuất để đọc và đối chiếu**, không phải chỉ dẫn thực thi. Chỉ ghi chúng vào bản sao fixture do mình sở hữu khi thực hiện bài tập trên giấy hoặc trong trình soạn thảo. Không tạo hay chạy quy trình build trong phạm vi bài.

### 5.1. `pyproject.toml`

```toml
[build-system]
requires = ["setuptools"]
build-backend = "setuptools.build_meta"

[project]
name = "so-phien-ban"
version = "1.0.0"
description = "Cong cu offline doi chieu danh sach phien ban"
requires-python = ">=3.11"
dependencies = [
    "packaging>=24.0,<25",
]

[project.scripts]
so-phien-ban = "so_phien_ban.cli:main"

[tool.setuptools.packages.find]
where = ["src"]
include = ["so_phien_ban", "so_phien_ban.*"]
namespaces = false
```

`packaging` đã rời danh sách build và xuất hiện ở danh sách runtime. `setuptools` vẫn nằm ở nhóm build vì fixture dùng backend đó. Không kéo công cụ kiểm thử vào runtime để làm cho một môi trường tình cờ chạy được.

Cấu hình tìm package chỉ vào `src`, giới hạn theo tên package của fixture và không quét namespace ngầm. Đây là cấu hình riêng cho setuptools, không phải khóa chung áp dụng cho mọi backend. [Package Discovery and Namespace Packages](https://setuptools.pypa.io/en/stable/userguide/package_discovery.html).

Danh sách build chưa khóa phiên bản backend. Bản đề xuất này do đó **không tuyên bố build tái lập**. Việc chọn phiên bản backend và chuẩn bị bộ công cụ offline tương thích là yêu cầu bàn giao cho giai đoạn build riêng, không phải việc cần giải quyết bằng cách thêm backend vào runtime dependencies.

### 5.2. `src/so_phien_ban/__init__.py`

```python
"""Cac thanh phan cua ung dung so-phien-ban."""
```

Không còn hằng phiên bản nhập tay. Không công bố thêm API `__version__` trong fixture.

### 5.3. `src/so_phien_ban/cli.py`

```python
import argparse
from importlib.metadata import version
from pathlib import Path
import tomllib

from packaging.version import Version

DISTRIBUTION_NAME = "so-phien-ban"


def main() -> int:
    parser = argparse.ArgumentParser(prog="so-phien-ban")
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {version(DISTRIBUTION_NAME)}",
    )
    parser.add_argument("input", type=Path)
    args = parser.parse_args()

    try:
        with args.input.open("rb") as stream:
            document = tomllib.load(stream)
        items = document["versions"]
        if (
            not isinstance(items, list)
            or not items
            or any(not isinstance(item, str) for item in items)
        ):
            raise ValueError("versions phai la danh sach chuoi khong rong")
        newest = max(Version(item) for item in items)
    except (OSError, KeyError, ValueError) as exc:
        parser.exit(2, f"Du lieu khong hop le: {exc}\n")

    print(newest)
    return 0
```

Bằng chứng tĩnh mà đoạn mã cung cấp:

- `main` đúng tên và không nhận tham số bắt buộc, khớp entry point.
- Phiên bản ứng dụng không được ghi lại trong mã; `DISTRIBUTION_NAME` là tên distribution, không phải số phiên bản.
- `tomllib` giải thích mức sàn Python. `Version` giải thích dependency runtime.
- Dữ liệu chỉ được đọc trong hàm, không có ghi tệp hay truy cập mạng.
- Không có nhánh gọi `main` ở cấp module. Entry point chịu trách nhiệm gọi nó trong vòng thực thi sau này.

Đoạn mã giả định metadata của distribution tồn tại trong môi trường thực thi dự kiến. Việc chỉ mở thư mục nguồn rồi mong `version()` biết bản đích không thuộc hợp đồng này. Không chạy đoạn mã để thay thế bước đọc đối chiếu.

Dữ liệu giả định cho vòng kiểm chứng sau:

```toml
versions = ["1.9.0", "1.10.0", "1.10.0rc1"]
```

Kết quả chức năng **kỳ vọng** là `1.10.0`, vì bản final đứng sau release candidate tương ứng. Đây là suy luận từ dữ liệu và quy tắc phiên bản, không phải log thực thi. Mã `Version` cung cấp phép so sánh theo quy tắc phiên bản Python. [Version Handling](https://packaging.pypa.io/en/stable/version.html).

### 5.4. Trích đoạn README cần thay

```text
Bản đích đang chuẩn bị: 1.0.0, chưa phát hành.
Yêu cầu interpreter: Python 3.11 trở lên theo metadata dự kiến.
Tên lệnh công khai: so-phien-ban.
Dữ liệu đầu vào: tệp TOML chứa danh sách chuỗi versions không rỗng.
Tùy chọn hiển thị phiên bản: --version.
Phụ thuộc runtime trực tiếp: packaging>=24.0,<25.
Tình trạng kiểm chứng: mới rà soát tĩnh, chưa build hoặc chạy thử.
```

Đây là thông tin dành cho fixture, không phải hướng dẫn cài đặt. Nếu tài liệu cũ có thêm bảng phiên bản Python hoặc tên hàm đích, cũng cần đối chiếu chúng, không chỉ sửa đoạn đầu README.

### 5.5. Trích đoạn `CHANGELOG.md`

```markdown
# Changelog

## [Unreleased]

Chưa có thay đổi được gán cho bản sau 1.0.0.

## [1.0.0] - Dự kiến, chưa phát hành

### Thay đổi ảnh hưởng nâng cấp

- Nâng Python tối thiểu từ 3.9 lên 3.11; bản đích không còn hỗ trợ
  Python 3.9 và 3.10 do dùng trực tiếp tomllib.
- Giữ tên lệnh so-phien-ban; sửa đích console script thành
  so_phien_ban.cli:main.
- Khai báo packaging>=24.0,<25 là phụ thuộc runtime trực tiếp.
- Lấy phiên bản hiển thị từ metadata của distribution so-phien-ban,
  bỏ hằng phiên bản cũ không thuộc API công khai của fixture.

### Ghi chú nâng cấp

- Môi trường còn dùng Python dưới 3.11 cần giữ bản đang sử dụng
  cho đến khi nâng interpreter và hoàn tất kiểm chứng nâng cấp.
- Chưa build, chưa chạy kiểm thử và chưa phát hành bản đích.

## [0.8.0]

Bản trước của fixture, dùng làm mốc đối chiếu.
```

Mốc lịch sử tối giản chỉ phục vụ bài tập. Không thêm ngày hay kết quả kiểm chứng giả cho bản cũ. Khi chốt ngày phát hành ở quy trình thật, nhóm mới cập nhật trạng thái dự kiến theo kết quả đã xác nhận.

### 5.6. Phân tích thiết kế và nhánh ngoại lệ

Sản phẩm đầu-cuối của tình huống là bộ nội dung ở mục 5.1–5.5: từ các dấu vết cũ của bản 0.8.0, người rà soát có một cấu hình đích 1.0.0, package và callable tương ứng, README cùng yêu cầu môi trường và changelog chưa phát hành. Hồ sơ ở mục 6 bổ sung ranh giới bằng chứng để người nhận tiếp tục đúng bước.

Ba lựa chọn thiết kế cần bảo vệ khi nhận xét bản sửa:

1. **Một nguồn số phiên bản:** giữ giá trị tĩnh ở metadata và đọc metadata ở runtime giúp loại bỏ hằng cũ. Không thay một bản sao sai bằng hai bản sao đúng tạm thời rồi bỏ ngỏ việc duy trì.
2. **Khai báo theo đường chạy:** `tomllib` giải thích Python 3.11; `Version` giải thích runtime dependency. Cách truy ngược này phát hiện thiếu sót mà danh sách gói có sẵn trên máy cá nhân có thể che khuất.
3. **Giữ hợp đồng với người dùng:** giữ tên lệnh nhưng sửa đích hàm, đồng thời ghi thay đổi Python vào README và changelog. Người nâng cấp thấy tác động thực tế thay vì chỉ thấy tên tệp được sửa.

**Nhánh biên 1, thiếu metadata distribution:** khi chỉ có thư mục nguồn, lời gọi `version(DISTRIBUTION_NAME)` trong `main` có thể phát sinh `PackageNotFoundError` trước phần xử lý dữ liệu. Đây không phải lỗi TOML và không được đoạn `except` hiện có che lại. Trong phạm vi bài, ghi rõ điều kiện metadata còn thiếu vào hồ sơ; không chạy thử, không cài gói và không thêm phiên bản fallback để làm kết luận trông đạt.

**Nhánh biên 2, dữ liệu không hợp lệ:** danh sách `versions = []` bị điều kiện kiểm tra từ chối; chuỗi phiên bản không hợp lệ đi vào nhánh lỗi `ValueError`. Đầu ra kỳ vọng cho cả hai là thông báo dữ liệu không hợp lệ và mã thoát 2, không phải in một phiên bản mặc định. Đây vẫn là suy luận đọc mã, chưa phải kết quả thực thi.

## 6. Quy trình rà soát tĩnh và cổng bàn giao

### Bước 1: chốt bản đích và phạm vi thay đổi

Viết ngắn gọn quyết định: `1.0.0`, Python `>=3.11`, giữ tên lệnh, dùng phiên bản tĩnh, runtime cần `packaging`. Nếu những quyết định này chưa được chủ sở hữu xác nhận, dừng tại điểm chưa rõ thay vì đoán một giá trị để hoàn tất bảng.

### Bước 2: lập danh sách bằng chứng

Đọc những tệp liên quan trong fixture được cho phép: metadata, import, hàm CLI, README và changelog. Ghi lại từng chỗ chứa thông tin cũ. Không mở rộng sang dữ liệu cá nhân, cấu hình triển khai hay môi trường thật chỉ để tìm một con số phiên bản.

### Bước 3: sửa thành một tập thay đổi

Không tách việc sửa dependency runtime sang một lần phát hành tương lai trong khi mã hiện tại đã cần nó. Không cập nhật changelog rằng bản đích hỗ trợ 3.11 nhưng vẫn để metadata quảng bá 3.9. Trong cùng tập thay đổi, mọi nơi phải diễn đạt cùng một quyết định.

### Bước 4: đối chiếu theo ngữ nghĩa

Không yêu cầu các chuỗi khai báo có thứ tự ký tự giống tuyệt đối khi ý nghĩa tương đương. Ví dụ, thứ tự các điều kiện khoảng phiên bản có thể khác. Tuy nhiên, với số phiên bản đích tĩnh của fixture, nên dùng một dạng chuẩn thống nhất để giảm nhầm lẫn khi rà soát.

Bảng bằng chứng trước build của fixture:

| Hạng mục | Bằng chứng đọc được | Kết luận được phép |
|---|---|---|
| Phiên bản | `version = "1.0.0"`; changelog cùng bản đích | Nhất quán về bản đích |
| Hiển thị phiên bản | Mã gọi metadata theo tên `so-phien-ban` | Đã bỏ bản sao số phiên bản trong mã |
| Python | `>=3.11`; import trực tiếp `tomllib`; README cùng mức sàn | Có căn cứ cho sàn khai báo |
| Runtime | `Version` được import; có `packaging` trong dependencies | Đã khai báo dependency trực tiếp của đường chạy này |
| Console script | Tên lệnh giữ nguyên; module tồn tại; có `main()` | Tham chiếu và chữ ký khớp khi đọc nguồn |
| Changelog | Có tác động nâng cấp, trạng thái dự kiến | Người đọc không bị hiểu nhầm rằng đã phát hành |

Không một dòng nào ở bảng này có nghĩa “wheel cài được” hoặc “CLI đã chạy thành công”. Rà soát tĩnh chỉ xác nhận phần có thể chứng minh bằng đọc nguồn.

### Bước 5: ghi rõ điều còn phải kiểm chứng ở giai đoạn sau

Một hồ sơ bàn giao hợp lệ có thể viết:

```text
Bản đích: so-phien-ban 1.0.0.
Phạm vi đã làm: đối chiếu tĩnh metadata, nguồn và tài liệu.
Không thực hiện: build, cài đặt, chạy CLI, kiểm thử, xuất bản.

Điều kiện kiểm chứng tiếp theo trong môi trường được phê duyệt:
- Chọn backend tương thích và chuẩn bị dependency offline đã được phép.
- Xác nhận package/module đích thực sự có trong artifact.
- Đối chiếu Version, Requires-Python và Requires-Dist của artifact.
- Đối chiếu entry point console_scripts.
- Kiểm chứng interpreter biên dưới và các interpreter nhóm cam kết.
- Xác nhận phiên bản hiển thị, dữ liệu hợp lệ và lỗi đầu vào.
```

Metadata artifact **kỳ vọng** để người nhận biết điều cần so sánh, không phải nội dung trích từ artifact đã tạo:

```text
Name: so-phien-ban
Version: 1.0.0
Requires-Python: >=3.11
Requires-Dist: packaging>=24.0,<25
```

Entry point kỳ vọng:

```ini
[console_scripts]
so-phien-ban = so_phien_ban.cli:main
```

Các trường `Requires-Dist` và `Requires-Python` có vai trò được quy định trong core metadata. Khi kiểm chứng sau này, phải so sánh ý nghĩa yêu cầu thay vì buộc backend giữ nguyên cách sắp xếp khoảng trắng hoặc thứ tự điều kiện trong ví dụ. [Core metadata specifications](https://packaging.python.org/en/latest/specifications/core-metadata/).

**Cổng chuyển bước:** chỉ bàn giao khi không còn mâu thuẫn trong năm thông tin, mọi giả định đã được ghi và người nhận hiểu rõ chưa có bằng chứng thực thi. Nếu còn một dependency không rõ có cần lúc chạy hay không, hoặc chưa xác định được callable của script, đánh dấu chặn kèm câu hỏi cụ thể. Không dùng một kết quả build tương lai để hợp thức hóa điểm chưa rõ hiện tại.

## Lỗi thường gặp và cách sửa

| Cách sửa thiếu | Vì sao chưa đủ | Cách xử lý trong fixture |
|---|---|---|
| Chỉ tăng số ở `project.version` | Hằng trong mã và changelog vẫn mô tả bản cũ | Bỏ bản sao không cần thiết, chốt changelog cùng bản |
| Giữ `>=3.9` vì máy phát triển đang dùng 3.11 | Máy đang dùng không chứng minh Python tối thiểu | Dựa vào `tomllib` và quyết định hỗ trợ để nâng sàn |
| Để `packaging` ở build requirements | Nhu cầu build và runtime khác nhau | Khai báo ở dependencies của ứng dụng |
| Xóa giới hạn dependency chỉ để tránh phải suy nghĩ | Không giải thích được phạm vi tương thích | Ghi khoảng đề xuất và căn cứ; giao kiểm chứng tiếp |
| Đưa dependency bắt buộc vào extra | Import đường chạy chính vẫn cần dependency đó | Giữ runtime bắt buộc trong fixture |
| Sửa script thành đường dẫn tệp `.py` | Không theo tham chiếu module/callable đã chọn | Dùng `so_phien_ban.cli:main` |
| Viết `main(path)` để nhận tham số | Wrapper không truyền path trực tiếp như vậy | Phân tích tham số bên trong `main()` |
| Ghi ngày phát hành và “PASS” vào changelog | Biến điều chưa làm thành sự kiện đã xảy ra | Dùng trạng thái dự kiến, giữ phần chờ kiểm chứng |
| Chép toàn bộ lockfile vào dependencies | Trộn bộ môi trường cụ thể với nhu cầu distribution | Giữ các vai trò tài liệu khác nhau |

Với ứng dụng lớn hơn, cần lặp lại cách đối chiếu trên cho từng đường chạy công khai đã cam kết: CLI, tiến trình web và worker. Không giả định rằng kiểm tra được một console script là đã bao phủ toàn bộ ứng dụng.

## Bài thực hành

Các bài độc lập, chỉ tạo nội dung đề xuất trên giấy hoặc trong trình soạn thảo của fixture được sở hữu. Không thực thi mã, cài đặt, build hay xuất bản để tìm đáp án.

### Bài 1. Đọc bản thay đổi

Không chạy mã. Dựa vào fixture, đánh giá từng đề xuất dưới đây là **chấp nhận được để bàn giao tĩnh** hay **còn chặn**, rồi nêu một bằng chứng:

1. Đã sửa `version` và changelog thành `1.0.0`, nhưng README còn ghi Python 3.9+.
2. Đã thêm `packaging` vào `[project].dependencies`, nhưng script vẫn trỏ vào `so_phien_ban.cli:run`.
3. Đã đồng bộ mọi tệp như mục 5, người viết ghi kết luận “CLI hoạt động trên Python 3.11”.
4. Giữ code mục 5, đổi `requires-python` về `>=3.9` theo yêu cầu hỗ trợ cũ, không thêm nhánh mã nào.
5. Giữ mọi nội dung mục 5 và ghi kết luận “Không còn mâu thuẫn tĩnh; chưa kiểm chứng artifact và runtime”.
6. Chuẩn bị bản `1.0.0rc1` nhưng tiêu đề changelog vẫn nói bản đích `1.0.0` final.

Sau đó lập một bảng năm dòng, mỗi dòng gồm: thông tin, giá trị đích, nguồn chính, nơi đối chiếu và việc phải kiểm chứng sau build. Bảng phải giúp một người khác tiếp tục công việc mà không hiểu nhầm rằng bài tập đã tạo artifact.

### Bài 2. Đối chiếu biên interpreter

**Đầu vào:** bản đích 1.0.0 dùng trực tiếp `import tomllib`, không có backport; nhóm đã chốt bỏ Python dưới 3.11. Metadata còn `requires-python = ">=3.9"`, README còn “Python 3.9+”. Bốn interpreter cần phân loại là 3.9, 3.10, 3.11 và 3.12.

**Đầu ra:** viết dòng metadata và câu README thay thế; lập bảng bốn interpreter với cột “thuộc miền khai báo mới” và “đã có bằng chứng chạy hay chưa”. Nêu một câu giải thích vì sao việc giữ nguyên mã nhưng hạ sàn metadata không đáp ứng yêu cầu hỗ trợ 3.9.

### Bài 3. Tách phụ thuộc và sửa entry point

**Đầu vào:** CLI import `argparse`, `pathlib`, `tomllib` và `packaging.version.Version`; hàm đích là `def main() -> int`. Nhóm dùng setuptools để build và pytest chỉ để kiểm thử. Bản nháp đặt `packaging>=24.0,<25` chỉ trong `[build-system].requires`, để `dependencies = []` và ghi script là `"src/so_phien_ban/cli.py:main(path)"`. Tên lệnh công khai vẫn là `so-phien-ban`.

**Đầu ra:** phân loại sáu tên `argparse`, `pathlib`, `tomllib`, `packaging`, `setuptools`, `pytest` theo vai trò; viết lại ba phần TOML build, runtime và script. Giải thích vì sao không chuyển `packaging` sang extra và không truyền `path` trực tiếp trong tham chiếu script. Không cần tạo nhóm cấu hình pytest mới.

### Bài 4. Thiết kế hồ sơ bàn giao khi chưa có metadata runtime

**Đầu vào:** cả năm tệp đề xuất ở mục 5 đã nhất quán cho 1.0.0; người nhận hiện chỉ có cây nguồn, chưa có distribution đã cài và chưa có artifact. Họ đề nghị ghi “CLI đã chạy tốt”, thêm fallback phiên bản `"1.0.0"` khi thiếu metadata và đặt ngày phát hành ngay cho xong.

**Đầu ra:** soạn hồ sơ tối đa 10 dòng nêu bản đích, phạm vi đã làm, kết luận được phép, cách ghi nhận ngoại lệ thiếu metadata và ít nhất ba việc còn chờ giai đoạn kiểm chứng được phê duyệt. Quyết định riêng cho ba đề nghị trên và giải thích ngắn; không đưa lệnh thực thi hay ngày giả định vào hồ sơ.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

### Bài 1. Đọc bản thay đổi

1. **Còn chặn:** tài liệu vẫn hứa hỗ trợ một interpreter bị loại ở bản đích.
2. **Còn chặn:** `cli.py` chỉ có `main`; tham chiếu script chưa khớp.
3. **Còn chặn ở kết luận:** nội dung có thể nhất quán tĩnh, nhưng chưa có lần chạy nào để khẳng định hoạt động.
4. **Còn chặn:** mã import trực tiếp thư viện chuẩn chỉ có từ 3.11; sửa con số không sửa đường chạy.
5. **Chấp nhận được trong phạm vi tĩnh:** câu kết luận đúng mức bằng chứng. Vẫn phải giữ danh sách kiểm chứng ở giai đoạn sau.
6. **Còn chặn:** release candidate và final là hai định danh khác nhau; phải thống nhất lại bản đích và trạng thái tài liệu.

Bảng bàn giao năm dòng có thể viết như sau; cột cuối là công việc còn chờ, không phải kết quả đã có:

| Thông tin | Giá trị đích | Nguồn chính | Nơi đối chiếu | Kiểm chứng sau build còn chờ |
|---|---|---|---|---|
| Phiên bản | 1.0.0 | `project.version` | Metadata runtime, changelog | Đối chiếu Version trong artifact và phiên bản hiển thị |
| Python | >=3.11 | `requires-python` | `tomllib`, README | Đối chiếu Requires-Python và interpreter nhóm cam kết |
| Runtime | packaging>=24.0,<25 | `project.dependencies` | Import Version | Đối chiếu Requires-Dist và đường chạy cần dependency |
| Script | so-phien-ban → so_phien_ban.cli:main | `project.scripts` | `cli.py`, README | Đối chiếu entry point và package có trong artifact |
| Changelog | 1.0.0 dự kiến | Quyết định chưa phát hành | Tiêu đề, ghi chú nâng cấp | Chỉ chốt trạng thái phát hành sau quy trình được duyệt |

Một bài làm đạt mục tiêu không cần tuyên bố “mọi thứ đều PASS”. Nó cần chỉ ra chính xác điều đã đồng bộ, bằng chứng nào hỗ trợ và phần nào vẫn chưa được kiểm chứng.

### Bài 2. Đối chiếu biên interpreter

Đổi thành `requires-python = ">=3.11"`; README ghi “Bản đích 1.0.0 yêu cầu Python 3.11 trở lên theo metadata dự kiến; chưa kiểm chứng thực thi”. Bảng phân loại:

| Interpreter | Thuộc miền mới? | Bằng chứng chạy trong bài? |
|---|---|---|
| 3.9 | Không | Chưa có |
| 3.10 | Không | Chưa có |
| 3.11 | Có, biên dưới | Chưa có |
| 3.12 | Có | Chưa có |

Mã cần `tomllib` có sẵn từ 3.11; thay một khai báo không cung cấp thư viện chuẩn còn thiếu cho interpreter cũ. “Có” ở cột miền chỉ là thỏa điều kiện metadata, không phải đã được kiểm thử.

### Bài 3. Tách phụ thuộc và sửa entry point

`argparse`, `pathlib` và `tomllib` thuộc thư viện chuẩn trong miền Python đã chọn; `packaging` là runtime; `setuptools` là build; `pytest` là phát triển/kiểm thử. Phân loại theo lý do sử dụng tránh đưa mọi tên import và mọi công cụ vào runtime.

```toml
[build-system]
requires = ["setuptools"]
build-backend = "setuptools.build_meta"

[project]
dependencies = ["packaging>=24.0,<25"]

[project.scripts]
so-phien-ban = "so_phien_ban.cli:main"
```

Đây là các phần sửa của bản nháp, không thay cho toàn bộ `pyproject.toml` ở mục 5. `packaging` cần ngay ở đường chạy chính nên extra không phù hợp. Callable không nhận đối số trực tiếp; `main()` tự đọc đường dẫn bằng `argparse`, vì vậy tham chiếu chỉ chứa `module:object`.

### Bài 4. Hồ sơ bàn giao

Một hồ sơ đáp ứng dữ kiện có thể là:

```text
Bản đích: so-phien-ban 1.0.0, dự kiến, chưa có ngày phát hành.
Đã làm: rà soát tĩnh metadata, nguồn, README và changelog.
Kết luận: năm thông tin nhất quán khi đọc; chưa có bằng chứng runtime.
Ngoại lệ: chỉ có cây nguồn nên version() có thể thiếu metadata distribution.
Không thực hiện: chạy CLI, build, cài đặt, kiểm thử hoặc xuất bản.
Còn chờ: chọn backend và bộ dependency offline được phê duyệt.
Còn chờ: đối chiếu metadata, package và entry point trong artifact.
Còn chờ: kiểm chứng interpreter biên dưới cùng dữ liệu hợp lệ và lỗi đầu vào.
```

Từ chối ghi “đã chạy tốt” vì không có lần chạy; không thêm fallback vì nó che điều kiện metadata còn thiếu; không đặt ngày vì chủ sở hữu chưa xác nhận ngày phát hành. Cả ba quyết định giữ hồ sơ đúng với mức bằng chứng hiện tại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phiên bản hiển thị nên đọc metadata theo tên distribution thay vì tìm `pyproject.toml` ở thư mục làm việc?
2. Khác biệt về vai trò giữa `requires-python` và `Requires-Dist` là gì?
3. Một dependency nằm trong build requirements có tự trở thành runtime dependency không? Vì sao?
4. Nếu module có `main(config_path)` với đối số bắt buộc, tham chiếu `module:main` đúng tên đã đủ cho console script chưa?
5. Tại sao `>=3.11` không chứng minh ứng dụng đã được kiểm thử trên mọi Python mới hơn?
6. Khi nào được đổi tiêu đề changelog từ bản đích dự kiến sang bản đã phát hành? Changelog có tự quyết định `project.version` không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Metadata gắn với distribution trong môi trường dự kiến; thư mục làm việc do người dùng chọn và có thể chứa một dự án khác. Nếu chưa có metadata, phải ghi nhận điều kiện thiếu thay vì đọc một tệp bất kỳ để đoán phiên bản.
2. `requires-python` giới hạn interpreter của ứng dụng và thành trường `Requires-Python`; `Requires-Dist` biểu diễn các yêu cầu distribution phụ thuộc. Không khai báo một dependency tên `python` để thay vai trò của trường interpreter.
3. Không. Môi trường build và nhu cầu chạy của dự án khác nhau; runtime phải được khai báo ở `project.dependencies` khi đường chạy chính cần dependency đó.
4. Chưa đủ. Wrapper gọi callable không truyền đối số trực tiếp; phải có hàm tiếp nhận phù hợp, tự đọc tham số hoặc ủy quyền cho hàm nghiệp vụ nhận `config_path` bên trong.
5. Toán tử chỉ mô tả miền được phép theo metadata. Bằng chứng kiểm thử cần các lần kiểm chứng cụ thể theo cam kết hỗ trợ, hiện chưa có trong bài này.
6. Chỉ cập nhật theo ngày và trạng thái được xác nhận từ quy trình phát hành của chủ sở hữu, không chỉ vì các tệp đã đồng bộ. Changelog mô tả tác động; trong fixture, số phiên bản chính vẫn là giá trị tĩnh ở `project.version`.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ bản đích 1.0.0 là dự kiến và không gán ngày chưa được xác nhận.
- [ ] `project.version` thống nhất với bản đích trong changelog, không đồng thời khai báo version động.
- [ ] Không còn hằng số phiên bản cũ trong `__init__.py`; mã đọc metadata bằng đúng tên distribution.
- [ ] `requires-python = ">=3.11"` có căn cứ từ `tomllib`, README không còn hứa hỗ trợ 3.9 hoặc 3.10.
- [ ] `packaging>=24.0,<25` nằm trong runtime dependencies; không chỉ tồn tại ở nhóm build hoặc extra.
- [ ] Không đưa thư viện chuẩn hay công cụ chỉ phục vụ kiểm thử vào runtime dependencies.
- [ ] Script giữ tên `so-phien-ban`, tham chiếu `so_phien_ban.cli:main` và callable không có đối số bắt buộc.
- [ ] Cấu hình thu thập package chỉ vào cây `src/so_phien_ban` dự kiến; không suy diễn rằng artifact đã chứa package.
- [ ] Hồ sơ nêu ngoại lệ thiếu metadata và trường hợp dữ liệu rỗng/sai; mọi đầu ra chưa chạy đều ghi là kỳ vọng.
- [ ] Changelog nêu tác động nâng cấp; hồ sơ tách rõ rà soát tĩnh khỏi các việc build, cài đặt và kiểm chứng còn chờ.

## Tài liệu tham khảo

- [PyPA: Writing your pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/): tra vai trò các trường version, requires-python, dependencies và scripts trong cấu hình dự án.
- [PyPA: Single-sourcing the Project Version](https://packaging.python.org/en/latest/discussions/single-source-version/): đối chiếu chiến lược lấy phiên bản từ một nguồn và tránh các bản sao nhập tay không đồng bộ.
- [PyPA: Core metadata specifications](https://packaging.python.org/en/latest/specifications/core-metadata/): tra ý nghĩa Version, Requires-Python và Requires-Dist để lập bảng bàn giao artifact kỳ vọng.
- [PyPA: Entry points specification](https://packaging.python.org/en/latest/specifications/entry-points/): tra cú pháp tham chiếu module/callable và cách console script tiếp nhận lệnh.
- [Python 3.11: tomllib](https://docs.python.org/3.11/library/tomllib.html): xác định mốc có thư viện chuẩn và yêu cầu đọc tệp nhị phân, làm căn cứ cho mức sàn interpreter.
- [Python 3.11: importlib.metadata](https://docs.python.org/3.11/library/importlib.metadata.html): tra việc đọc phiên bản distribution và ngoại lệ khi metadata không tồn tại.
