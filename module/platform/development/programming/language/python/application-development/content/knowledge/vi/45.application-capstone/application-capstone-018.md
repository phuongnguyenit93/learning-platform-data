# Tạo wheel và container cùng phiên bản, kiểm chứng cài sạch và smoke test đúng artifact

> **Trọng tâm bài học:** Đối chiếu phiên bản chung và chuỗi định danh từ nguồn đến wheel, bản cài sạch và image để biết hồ sơ đang nói về artifact nào. **Nguyên tắc cốt lõi:** Mỗi kết luận phải gắn với đúng đối tượng và bằng chứng tương ứng; phiên bản hoặc label trùng nhau không thay thế hash, nguồn import và kết quả chức năng.

## Mục tiêu học tập

- Chọn một nguồn khai báo phiên bản và chỉ ra cách phiên bản đi vào metadata của wheel và thông tin mô tả image.
- Phân biệt phiên bản, tên file, hash wheel, tag image, label và digest image.
- Thiết kế cách chuyển **một wheel đã được nhận diện** sang hai nhánh: cài sạch và đóng gói image.
- Xác định bằng chứng cần có để smoke test chứng minh một chức năng thật trên đúng artifact.
- Phát hiện trường hợp thiếu bằng chứng, thay vì suy diễn từ một dòng phiên bản trùng nhau.

## Bối cảnh và kết quả cần đạt

Trong đồ án ứng dụng tổng hợp, việc mã nguồn hoạt động trên máy phát triển chưa đủ để kết luận bản đóng gói dùng được. Một ứng dụng Python có thể chạy nhờ thư viện cài sẵn, đọc tài nguyên từ thư mục mã nguồn, hoặc được kiểm tra bằng một wheel khác với wheel được đưa vào container. Khi đó, báo cáo kiểm thử tốt nhưng không nói đúng về sản phẩm bàn giao.

Bài này thiết kế một chuỗi bằng chứng cho ứng dụng hư cấu **Sổ việc Demo**, thuộc sở hữu của nhóm đồ án. Ứng dụng là công cụ dòng lệnh xử lý dữ liệu công việc cục bộ, không có phụ thuộc bên thứ ba và không cần dịch vụ mạng. Lựa chọn này giúp tập trung vào môi trường, phụ thuộc, kiểm thử và đóng gói trong phát triển ứng dụng Python, thay vì trộn thêm cấu hình cơ sở dữ liệu hoặc máy chủ web.

**Phạm vi thực hành:** toàn bộ cấu hình, manifest, mã định danh và kết quả bên dưới là dữ liệu mô phỏng để đọc tĩnh. Bài không yêu cầu tạo wheel, tạo image, cài gói, thực thi ứng dụng, chạy kiểm thử, truy cập registry hay triển khai. Các mục mang chữ “kỳ vọng” là tiêu chí cần kiểm chứng trong một quy trình riêng được cho phép, không phải kết quả đã quan sát. Không có artifact thật hoặc bản phát hành thật nào được tạo trong bài.

Người học cần biết cấu trúc package Python, `pyproject.toml`, môi trường ảo, JSON và khái niệm image container. Những tên đường dẫn trong ví dụ chỉ minh họa ranh giới giữa mã nguồn, artifact và nơi cài đặt.

## Phiên bản chung không đồng nghĩa với cùng nội dung

Một **artifact** là đầu ra cụ thể được giữ lại để bàn giao, chẳng hạn một file wheel hoặc một image. Phiên bản giúp con người phân loại bản phát hành; định danh theo nội dung giúp phân biệt chính xác đầu ra đang xét.

| Thành phần | Ví dụ mô phỏng | Câu hỏi mà nó trả lời |
| --- | --- | --- |
| Phiên bản sản phẩm | `1.4.0` | Nhóm gọi bản phần mềm này là gì? |
| Tên distribution | `so-viec-demo` | Metadata phân phối thuộc dự án nào? |
| Tên import package | `so_viec_demo` | Mã Python được tổ chức dưới tên nào? |
| Tên wheel | `so_viec_demo-1.4.0-py3-none-any.whl` | File tự mô tả tên, phiên bản và nhóm tương thích nào? |
| SHA-256 của toàn bộ wheel | `W1`, ký hiệu được định nghĩa ở manifest | Chính xác những byte nào của file wheel? |
| Tag image | `so-viec-demo:1.4.0` | Một tham chiếu dễ đọc đang trỏ tới image nào? |
| Label phiên bản | `org.opencontainers.image.version=1.4.0` | Image tự mô tả phiên bản phần mềm là gì? |
| Digest manifest image | `I1`, ký hiệu được định nghĩa ở manifest | Đối tượng image manifest cụ thể nào được chọn? |

Một distribution không nhất thiết tương ứng một-một với một import package. Trong ví dụ, `so-viec-demo` và `so_viec_demo` được chủ động chọn là hai tên của cùng dự án, không phải quy tắc đổi dấu áp dụng được cho mọi thư viện. API `importlib.metadata.version()` đọc phiên bản distribution đã cài, không thay thế việc xác định mã thực sự được import. [Tài liệu Python về importlib.metadata](https://docs.python.org/3.12/library/importlib.metadata.html).

Hai wheel có cùng tên và phiên bản vẫn có thể có nội dung khác nhau. Hai image có cùng phiên bản ứng dụng cũng có thể khác lớp nền hoặc thư viện hệ thống. Do đó, tiêu chí của đồ án phải gồm cả hai nhóm:

1. **Nhất quán ngữ nghĩa:** các nơi mô tả phiên bản đều cùng nói về `1.4.0`.
2. **Liên tục bằng chứng:** wheel được kiểm tra, wheel được đưa vào image và image được smoke test có liên hệ cụ thể bằng định danh và bản ghi nguồn gốc.

Đừng so sánh `W1` với `I1` để đòi chúng bằng nhau. Wheel và image manifest là hai đối tượng khác nhau nên hash của chúng không mang cùng ý nghĩa.

## Một nguồn phiên bản từ mã nguồn

### Cấu trúc đầu vào giả định

Đây là bản phác thảo của dự án hư cấu, không phải các file cần tạo ở bài này:

```text
so-viec-demo/
├── pyproject.toml
└── src/
    └── so_viec_demo/
        ├── __init__.py
        ├── _version.py
        ├── cli.py
        └── data/
            └── labels.json
```

Nội dung minh họa của `_version.py`:

```python
__version__ = "1.4.0"
```

Trong thiết kế này, `_version.py` là nơi duy nhất người duy trì sửa số phiên bản. Các giá trị ở tên artifact, báo cáo và label là **bản sao dẫn xuất cần đối chiếu**, không phải các nguồn nhập tay độc lập. Hướng dẫn PyPA mô tả single-sourcing là cách dùng một nguồn sự thật cho phiên bản; có thể chọn nguồn mã hoặc hệ thống quản lý phiên bản tùy backend. Bài chỉ chọn phương án nguồn mã, không phối hợp thêm một cơ chế suy phiên bản khác. [PyPA: Single-sourcing the Project Version](https://packaging.python.org/en/latest/discussions/single-source-version/).

### Cấu hình metadata minh họa

Đoạn sau minh họa quan hệ khai báo, không phải môi trường đã khóa đầy đủ để thực thi:

```toml
[build-system]
requires = ["setuptools>=61"]
build-backend = "setuptools.build_meta"

[project]
name = "so-viec-demo"
dynamic = ["version"]
requires-python = ">=3.12"
dependencies = []

[project.scripts]
so-viec-demo = "so_viec_demo.cli:main"

[tool.setuptools.packages.find]
where = ["src"]

[tool.setuptools.package-data]
so_viec_demo = ["data/*.json"]

[tool.setuptools.dynamic]
version = {attr = "so_viec_demo._version.__version__"}
```

`dynamic = ["version"]` giao việc xác định phiên bản cho backend; không khai báo thêm `project.version` tĩnh cho cùng trường. Với setuptools, chỉ thị `attr` có thể đọc giá trị literal từ cây cú pháp và có thể chuyển sang import nếu không đọc được theo cách đó. Vì vậy `_version.py` chỉ chứa hằng chuỗi, không gọi dịch vụ, không đọc biến môi trường và không phụ thuộc các thư viện chưa cài. Đây không phải lời bảo đảm rằng mọi biểu thức Python đều được đọc an toàn mà không import. [Setuptools: Dynamic Metadata](https://setuptools.pypa.io/en/latest/userguide/pyproject_config.html#dynamic-metadata).

Cấu hình `setuptools>=61` chỉ biểu đạt ngưỡng hỗ trợ của ví dụ, **không khóa một phiên bản công cụ cụ thể**. Một hồ sơ thực tế cần ghi chính xác Python, frontend, backend và các đầu vào của lần tạo artifact. Sự nhất quán phiên bản không tự đem lại khả năng tái tạo byte-for-byte.

Tệp `labels.json` được đưa vào cấu hình dữ liệu package vì chức năng minh họa cần nó. Đây là điểm smoke test sẽ quan sát: không chỉ import được module mà còn dùng được một tài nguyên thuộc bản phân phối.

## Đọc đúng wheel và metadata

Wheel là định dạng lưu trữ ZIP có quy ước tên. Với tên ví dụ, `py3-none-any` mô tả wheel Python 3 không phụ thuộc ABI và không giới hạn một platform cụ thể; không có nghĩa ứng dụng đã được xác nhận trên mọi phiên bản Python hay mọi hệ điều hành. Điều kiện Python còn phải đọc từ metadata. Cấu trúc `.dist-info` chứa tối thiểu `METADATA`, `WHEEL`, `RECORD`. [Đặc tả wheel của PyPA](https://packaging.python.org/en/latest/specifications/binary-distribution-format/).

Trích đoạn **kỳ vọng** của `so_viec_demo-1.4.0.dist-info/METADATA`:

```text
Metadata-Version: 2.1
Name: so-viec-demo
Version: 1.4.0
Requires-Python: >=3.12
```

Đây là phần trích mô phỏng, không cam kết backend thực tế luôn chọn `Metadata-Version: 2.1`. `Metadata-Version` là phiên bản định dạng metadata; `Version` mới là phiên bản của dự án. Ví dụ không có `Requires-Dist` vì hợp đồng đã quy định không có phụ thuộc runtime bên thứ ba. Tên dự án, phiên bản và yêu cầu Python là các trường có ý nghĩa khác nhau trong chuẩn metadata. [PyPA: Core metadata specifications](https://packaging.python.org/en/latest/specifications/core-metadata/).

Trích đoạn **kỳ vọng** của `WHEEL`:

```text
Wheel-Version: 1.0
Root-Is-Purelib: true
Tag: py3-none-any
```

`Wheel-Version: 1.0` cũng không phải phiên bản ứng dụng. Khi đọc tĩnh một hồ sơ, cần tách ít nhất ba số: phiên bản định dạng wheel, phiên bản định dạng metadata và phiên bản sản phẩm.

Trong thiết kế kiểm chứng của bài, hồ sơ wheel cần chỉ ra:

- Chỉ có đúng một ứng viên wheel của ứng dụng cho nhánh đang xét, không dùng một mẫu tên mơ hồ để chọn giữa nhiều file cũ.
- Tên file, thư mục `.dist-info`, `METADATA.Version` và hằng phiên bản nguồn đều phù hợp với `1.4.0`.
- Có `so_viec_demo/cli.py`, `_version.py`, `data/labels.json` và khai báo entry point cần thiết.
- SHA-256 của **toàn bộ file wheel** đã được ghi trước khi chuyển wheel sang nhánh khác.

`RECORD` mô tả các file bên trong wheel cùng hash của chúng, có ngoại lệ theo đặc tả cho bản thân `RECORD` và một số file chữ ký cũ. Nó không phải hash của toàn bộ file `.whl`. Vì vậy, dùng một dòng `RECORD` để đại diện cho `W1` là nhầm đối tượng. [PyPA: The .dist-info directory](https://packaging.python.org/en/latest/specifications/binary-distribution-format/#the-dist-info-directory).

Không sửa tay `METADATA`, đổi tên wheel để “khớp phiên bản”, rồi coi đó là cùng artifact. Nếu byte thay đổi, định danh file cần được xác lập lại; mọi kết luận gắn với file cũ không tự chuyển sang file mới.

## Hai nhánh xuất phát từ một wheel đã nhận diện

Sơ đồ dưới đây là luồng thiết kế, không ghi nhận một lần thực hiện:

```mermaid
flowchart TD
    S["Snapshot nguồn A, phiên bản 1.4.0"] --> W["Wheel ứng viên W1 đã nhận diện"]
    W --> C["Hồ sơ cài sạch giả định từ W1"]
    C --> E["Đối chiếu metadata và nguồn import"]
    E --> SW["Hồ sơ smoke chức năng của W1"]
    W --> P["Hồ sơ đầu vào image ghi đúng W1"]
    P --> I["Image manifest I1, linux/amd64"]
    I --> SI["Hồ sơ smoke của I1, không thay mã"]
    SW --> R["Phiếu đối chiếu kỳ vọng hai nhánh"]
    SI --> R
```

Quy tắc của bài là **tạo đầu ra một lần, nhận diện đầu ra đó, rồi truyền nó đi**. “Tạo một lần” ở đây chỉ nói wheel ứng dụng của một ứng viên phát hành: không dựng lại wheel riêng trong nhánh image rồi cho rằng cùng version là đủ.

Hợp đồng giữa hai nhánh cần quy định:

| Ranh giới | Nội dung được chuyển | Liên kết phải giữ |
| --- | --- | --- |
| Nguồn sang wheel | Snapshot nguồn cố định, cấu hình metadata | Snapshot A → wheel W1 |
| Wheel sang cài sạch | File wheel cụ thể, không phải thư mục source | File cài đặt có hash W1 |
| Wheel sang image | Cùng file wheel, môi trường runtime được mô tả | Đầu vào ứng dụng của image có hash W1 |
| Image sang smoke | Image manifest cụ thể và platform cụ thể | Đối tượng smoke là I1 trên `linux/amd64` |
| Quan sát sang kết luận | Bằng chứng của đúng ứng viên | Không ghép báo cáo của W2 hoặc I2 vào W1/I1 |

Việc ghi `W1` trong label image chỉ là một lời tự mô tả. Bản ghi đầu vào của quá trình đóng gói và nguồn gốc cài đặt bên trong image mới bổ sung mối liên hệ mà label tự nó không chứng minh được. Trong bài đọc tĩnh, nếu các bản ghi đó không được cung cấp thì phải giữ kết luận “chưa đủ bằng chứng”.

## Label, tag và digest của image

Docker cho phép label lưu metadata dạng khóa-giá trị của image. Trong bài, dùng khóa `org.opencontainers.image.version` để mô tả phiên bản phần mềm; OCI định nghĩa ý nghĩa này cho khóa tương ứng. Không đánh đồng image config label với annotation trên image manifest hoặc image index: chúng là những vị trí metadata khác nhau. [Dockerfile: LABEL](https://docs.docker.com/reference/dockerfile/#label), [OCI: Pre-defined Annotation Keys](https://github.com/opencontainers/image-spec/blob/main/annotations.md#pre-defined-annotation-keys).

Hồ sơ kỳ vọng có thể chứa:

```yaml
# Trích mô phỏng từ mô hình dữ liệu của bài, không phải Dockerfile.
expected_image_config_labels:
  org.opencontainers.image.version: "1.4.0"
  org.opencontainers.image.revision: "CAPSTONE-SOURCE-A"
```

`CAPSTONE-SOURCE-A` là mã snapshot học tập, không phải một Git commit có thật. Trong hồ sơ thực tế, trường revision cần truy được tới đúng revision nguồn đã dùng; không lấy revision từ một working tree đã đổi sau khi tạo wheel.

Tag thường có thể được gán lại, trừ khi có chính sách bất biến áp dụng. Digest nhận diện nội dung của đối tượng được tham chiếu và không đổi ý nghĩa sang một nội dung khác. Do đó, tag `1.4.0` và label `1.4.0` hữu ích cho tra cứu nhưng không thay thế digest khi gắn kết quả smoke với image cụ thể. Digest cũng không chứng minh ai đã tạo artifact hay artifact đáng tin chỉ vì có hash. [Docker: Image digests](https://docs.docker.com/dhi/explore/security-concepts/digests/).

Trong trường hợp nhiều platform, một image index có thể trỏ đến nhiều manifest thành phần. Báo cáo cần phân biệt digest index với digest manifest được chọn và ghi platform đã xét; kết quả trên `linux/amd64` không chứng minh nhánh `linux/arm64`. Bài này chỉ mô hình hóa **một image manifest cho `linux/amd64`**, không sử dụng image index. [Docker: Multi-platform builds](https://docs.docker.com/build/building/multi-platform/#difference-between-single-platform-and-multi-platform-images).

Một hash của file image export hoặc một image ID cục bộ cũng không được tự động gọi là digest manifest. Hồ sơ phải đặt tên loại định danh để người đọc biết đang so sánh cùng đối tượng.

## Manifest phát hành mô phỏng

Manifest sau do bài học tự định nghĩa để tổ chức dữ kiện. Nó **không phải** OCI image manifest, không phải báo cáo chuẩn của pip, không phải chứng thực có chữ ký và không phải bằng chứng của một lần chạy.

Các chuỗi 64 ký tự lặp là giá trị bịa phục vụ so sánh:

- `W1`: SHA-256 wheel giả định, gồm 64 ký tự `1`.
- `I1`: digest image manifest giả định, gồm 64 ký tự `a` sau tiền tố `sha256:`.
- `B1`: digest manifest image nền giả định, gồm 64 ký tự `b` sau tiền tố.

Không dùng các giá trị này để xác minh bất kỳ file hoặc image thật nào.

```yaml
schema: "training.release.v1"
evidence_mode: "expected-only-fictional"
application:
  distribution: "so-viec-demo"
  import_package: "so_viec_demo"
  source_snapshot: "CAPSTONE-SOURCE-A"
  expected_version: "1.4.0"
wheel:
  expected_filename: "so_viec_demo-1.4.0-py3-none-any.whl"
  expected_sha256: "1111111111111111111111111111111111111111111111111111111111111111"
  expected_metadata_version_value: "1.4.0"
  expected_requires_python: ">=3.12"
  expected_runtime_dependencies: []
image:
  expected_local_tag: "so-viec-demo:1.4.0"
  expected_platform: "linux/amd64"
  expected_digest_kind: "single-platform-image-manifest"
  expected_manifest_digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  expected_base_manifest_digest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  expected_input_wheel_sha256: "1111111111111111111111111111111111111111111111111111111111111111"
  expected_version_label: "1.4.0"
verification_contract:
  expected_wheel_install_source: "exact-local-wheel"
  expected_import_origin: "verification-environment/site-packages"
  expected_source_checkout_visible: false
  expected_editable_install: false
  expected_runtime_source_mount: false
  expected_network_access: false
  expected_smoke_fixture: "tasks-small-v1"
  expected_result: "compare-with-functional-contract"
```

Tên `expected_metadata_version_value` ở đây chỉ giá trị `METADATA.Version` của ứng dụng, không chỉ trường `Metadata-Version`. Trường `expected_input_wheel_sha256` phải bằng `wheel.expected_sha256`, nhưng không có yêu cầu nó bằng digest image.

Manifest có thể ghi **ý định** rất đầy đủ mà vẫn chưa có chứng cứ. Thiết kế này cố ý không chứa `verified: true`, `passed: true` hoặc thời điểm kiểm thử giả. Khi áp dụng ngoài bài, cần tách manifest mục tiêu khỏi bằng chứng quan sát được, ghi rõ nguồn thu thập và ứng viên mà bằng chứng nói tới.

## Cài sạch phải loại được các nguồn thành công giả

Môi trường mới không chỉ là một thư mục có tên `.venv`. `venv` cung cấp môi trường có bộ package riêng, mặc định cách ly package của môi trường nền; nó không phải ranh giới cách ly toàn bộ hệ điều hành. [Python: venv](https://docs.python.org/3.12/library/venv.html).

Với đồ án này, hợp đồng cài sạch phải loại được bốn nguồn sai lệch:

1. Package ứng dụng cũ hoặc phụ thuộc còn sót trong môi trường đã dùng để phát triển.
2. Import từ checkout nguồn do thư mục hiện hành hoặc đường dẫn tìm kiếm trỏ vào dự án.
3. Cài editable khiến thay đổi nguồn xuất hiện ngay dù wheel chưa chứa thay đổi đó.
4. Tải một gói khác cùng tên và phiên bản thay cho file wheel đã chọn.

Đây là bảng bằng chứng **cần có**, không phải kết quả hiện tại:

| Câu hỏi | Bằng chứng kỳ vọng | Dấu hiệu chưa đạt |
| --- | --- | --- |
| Đang dùng môi trường nào? | Đường dẫn interpreter, phiên bản Python đầy đủ, danh sách package ban đầu | Chỉ có chữ “venv” trong tên thư mục |
| File nào là đầu vào cài? | Đường dẫn wheel được chọn và hash W1 | Chỉ ghi tên distribution với `==1.4.0` |
| Có nguồn thay thế không? | Cấu hình nguồn cài cục bộ, không editable, không tìm index | Không biết cấu hình pip đến từ đâu |
| Metadata nào hiện diện? | Distribution và phiên bản đã cài khớp manifest | Chỉ thấy hằng `__version__` |
| Mã thực sự đến từ đâu? | Nguồn import thuộc nơi cài trong môi trường xác minh, không phải checkout | Đường dẫn nằm trong `src/` của dự án |
| Tài nguyên có thuộc gói không? | Dữ liệu nhãn được nạp từ tài nguyên đã cài | Đọc được nhờ file cạnh mã nguồn |

Pip có cơ chế bỏ qua index và lựa chọn kho wheel cục bộ. Tuy nhiên, bỏ index không tự cấm tất cả mạng: nguồn trực tiếp hoặc vị trí liên kết vẫn cần được kiểm soát. Bài quy định không có URL phụ thuộc và không có nguồn mạng; đó là một điều kiện riêng của hồ sơ, không phải hiệu ứng mặc định của một tùy chọn. [Pip: pip install](https://pip.pypa.io/en/stable/cli/pip_install/).

Báo cáo cài đặt của pip có thể cung cấp metadata, thông tin nguồn archive và hash, đồng thời có thể được tạo ở chế độ chỉ mô phỏng giải quyết cài đặt. Vì vậy, một báo cáo kiểu đó tự nó không chứng minh cài đặt đã diễn ra hoặc chức năng hoạt động. Khi đọc hồ sơ, cần biết chế độ tạo báo cáo và liên kết nó với bằng chứng cài đặt thực tương ứng. [Pip: Installation Report](https://pip.pypa.io/en/stable/reference/installation-report/).

Ứng dụng ví dụ không có phụ thuộc runtime bên thứ ba nên tập đầu vào nhỏ. Với ứng dụng có phụ thuộc, hồ sơ phải mở rộng tới toàn bộ tập phụ thuộc và platform tương thích; không dùng cách bỏ qua phụ thuộc để che một khai báo thiếu. Khóa phiên bản và kiểm tra hash là hai mức ràng buộc khác nhau. [Pip: Repeatable Installs](https://pip.pypa.io/en/stable/topics/repeatable-installs/).

## Smoke test phải quan sát một chức năng của artifact

Một dòng phiên bản đúng chứng minh được một phần định danh, không chứng minh chức năng đóng gói hoạt động. Với Sổ việc Demo, smoke contract gồm hai lớp độc lập:

- **Lớp định danh:** phiên bản cài đặt phù hợp `1.4.0`, nguồn import đúng nơi, wheel đầu vào là W1; đối với image, đối tượng được chọn là I1.
- **Lớp chức năng:** entry point nhận dữ liệu JSON hợp lệ, thống kê đúng, đọc được nhãn từ tài nguyên đã đóng gói và kết thúc theo hợp đồng.

### Dữ kiện đầu vào tĩnh

Fixture `tasks-small-v1` chỉ chứa dữ liệu hư cấu:

```json
{
  "tasks": [
    {"id": "T-01", "done": true},
    {"id": "T-02", "done": false},
    {"id": "T-03", "done": true}
  ]
}
```

Nội dung tài nguyên nhãn **giả định thuộc wheel**:

```json
{
  "done": "Đã xong",
  "pending": "Chưa xong"
}
```

Đầu ra chức năng **kỳ vọng**, không phải stdout thu được:

```json
{
  "total": 3,
  "done": 2,
  "pending": 1,
  "labels": {
    "done": "Đã xong",
    "pending": "Chưa xong"
  }
}
```

Hợp đồng quy định mã kết thúc kỳ vọng là `0`, stderr rỗng và stdout là một tài liệu JSON. So sánh cấu trúc và giá trị sau khi phân tích JSON, không bắt buộc thứ tự khóa hoặc số khoảng trắng giống nhau. Các giá trị đếm phải là số nguyên. Đầu ra nhãn phải đến từ tài nguyên trong bản cài; chỉ nhìn chuỗi giống nhau chưa chứng minh được nguồn tài nguyên đó.

Có thể dùng thêm một trường hợp âm trong thiết kế: `done` mang chuỗi thay vì boolean. Hợp đồng giả định yêu cầu mã kết thúc `2`, thông báo lỗi ngắn và không có bản tổng hợp thành công. Đây là hành vi do ứng dụng hư cấu quy định, **không phải quy ước mà mọi CLI Python bắt buộc phải theo**.

### Giữ cùng chức năng ở hai nhánh

| Nhánh | Định danh cần gắn | Cô lập theo hợp đồng | Quan sát chức năng kỳ vọng |
| --- | --- | --- | --- |
| Wheel cài sạch | W1 và phiên bản `1.4.0` | Không checkout nguồn, không editable | Tổng 3, xong 2, chưa xong 1, đủ hai nhãn |
| Image | I1, `linux/amd64`, W1 là đầu vào ứng dụng | Không gắn source đè lên bản cài, không mạng | Cùng kết quả theo cùng fixture và cùng hợp đồng |

Nếu image dùng một wheel W2 được dựng lại riêng, thành công chức năng của W1 không đủ cho image. Ngược lại, image hoạt động cũng không chứng minh wheel W1 cài độc lập được: image có thể chứa tài nguyên hoặc thư viện ngoài wheel giúp che lỗi.

Trong hồ sơ thực tế, bằng chứng smoke cần ghi nhận đối tượng đã chọn trước khi kiểm tra, dữ liệu đầu vào, điều kiện môi trường, mã kết thúc, kết quả chức năng và liên kết tới bản ghi cài đặt. Không suy ra đối tượng đã kiểm tra từ tag sau khi mọi thứ kết thúc, vì tham chiếu đó có thể đã thay đổi.

Smoke là phép quan sát nhỏ cho lỗi rõ ràng của bản đóng gói. Nó không thay thế bộ kiểm thử nghiệp vụ, kiểm thử tích hợp, kiểm thử tải, đánh giá bảo mật hoặc xác nhận toàn bộ ma trận platform.

## Đọc hồ sơ và chặn kết luận sai

Các cổng đối chiếu dưới đây là cách tổ chức do bài học đề xuất. Chúng không phải chuẩn báo cáo bên ngoài và chỉ được đánh giá trên dữ liệu tĩnh đã cung cấp.

| Cổng | Điều kiện cần chứng minh | Kết luận nếu thiếu |
| --- | --- | --- |
| Phiên bản | Nguồn, METADATA, bản cài và label cùng biểu đạt `1.4.0` | Chưa nhất quán phiên bản |
| Wheel | Artifact được chọn có W1 và đúng nội dung phân phối mong đợi | Chưa nhận diện wheel |
| Cài sạch | Có bằng chứng cài W1, môi trường sạch và nguồn import đúng | Chưa xác nhận khả năng cài độc lập |
| Đóng gói image | Có liên kết đầu vào W1 → I1 và mô tả nền/platform | Chưa chứng minh image mang ứng viên wheel |
| Smoke | Có kết quả chức năng gắn đúng W1 hoặc I1 tương ứng | Chưa xác nhận chức năng của artifact đó |

Không hợp nhất hai trạng thái “thiếu bằng chứng” và “quan sát thấy sai”. Thiếu hash đầu vào không tự chứng minh image sai, nhưng đủ để chặn việc kết luận image đúng wheel. Nếu hash thực sự khác W1, đó là mâu thuẫn xác định được, không còn chỉ là thiếu hồ sơ.

## Sản phẩm mẫu: phiếu đối chiếu đầu-cuối

### Kịch bản và bộ hồ sơ đầu vào

Nhóm đồ án duyệt hồ sơ học tập **R-01** cho Sổ việc Demo `1.4.0`, dùng đúng manifest mục tiêu và fixture `tasks-small-v1` trong bài. Sản phẩm cần bàn giao là phiếu phân tích chuỗi nguồn → W1 → hai nhánh → kết luận giới hạn. Không cần viết thêm mã ứng dụng hoặc tạo artifact.

**Tất cả bản ghi SIM dưới đây đều do bài học bịa để đọc tĩnh**, không được thu từ công cụ, môi trường, file wheel hay image thật. W1/I1/B1 giữ nguyên ý nghĩa ký hiệu giả định đã định nghĩa, không phải hash vừa tính. Các mã SIM chỉ liên kết các hàng trong bài, không phải đường dẫn tới log có thật.

| Mã bản ghi hư cấu | Nội dung được giả định trong hồ sơ R-01 |
| --- | --- |
| SIM-SOURCE | Snapshot `CAPSTONE-SOURCE-A`; hằng nguồn `1.4.0`; cấu hình dynamic version như ví dụ; không phụ thuộc runtime bên thứ ba |
| SIM-WHEEL | Gán W1 cho `so_viec_demo-1.4.0-py3-none-any.whl`; `METADATA.Version=1.4.0`, `Requires-Python: >=3.12`; liệt kê entry point, `cli.py`, `_version.py` và `data/labels.json` |
| SIM-CLEAN | Liên kết SIM-WHEEL; hồ sơ giả định mô tả interpreter Python `3.12.8` tại `verification-environment/bin/python`, danh sách distribution trước cài chỉ có `pip`; chọn đúng W1 từ nguồn cục bộ; không index, URL phụ thuộc, mạng, editable hoặc checkout; metadata bản cài `1.4.0`, nguồn import và tài nguyên đều thuộc `verification-environment/site-packages` |
| SIM-IMAGE | Liên kết SIM-WHEEL; đầu vào ứng dụng W1, nền B1, manifest I1 cho `linux/amd64`; label phiên bản `1.4.0`; nguồn import và tài nguyên của ứng dụng thuộc bản cài trong image; không source mount hoặc mạng |
| SIM-SMOKE-W | Liên kết SIM-CLEAN và W1; ghi bằng văn bản hư cấu rằng fixture `tasks-small-v1` có kết quả JSON đúng cấu trúc/giá trị kỳ vọng trong bài, mã kết thúc `0`, stderr rỗng; nhãn lấy từ tài nguyên bản cài |
| SIM-SMOKE-I | Liên kết SIM-IMAGE và I1, `linux/amd64`; cùng fixture, JSON, mã kết thúc, stderr và nguồn tài nguyên giả định như SIM-SMOKE-W |

Phiên bản interpreter và danh sách package ở SIM-CLEAN là dữ kiện minh họa của ca R-01, không phải yêu cầu mọi môi trường phải có đúng danh sách đó. Bộ hồ sơ chỉ đủ để minh họa các cổng hẹp đã chọn, không mô tả trọn cấu hình công cụ nhằm tái tạo artifact.

### Phiếu đầu ra hoàn chỉnh R-01

Người rà soát điền phiếu sau bằng cách so sánh các bản ghi, không chạy bất kỳ thao tác nào:

| Cổng | Đối chiếu đã thực hiện trên văn bản hư cấu | Kết luận của phiếu trong mô hình |
| --- | --- | --- |
| Phiên bản | SIM-SOURCE, SIM-WHEEL, SIM-CLEAN và label trong SIM-IMAGE đều ghi `1.4.0` | Nhất quán phiên bản được mô tả; không dùng `Metadata-Version` thay phiên bản ứng dụng |
| Wheel | Tên, metadata, danh sách thành phần trong SIM-WHEEL phù hợp hợp đồng; hai nhánh cùng tham chiếu W1 | Nhận diện ứng viên theo dữ kiện đã cho; chưa xác minh byte của một wheel thật |
| Cài sạch | SIM-CLEAN nêu W1, interpreter, trạng thái trước cài, nguồn cục bộ và nguồn import/tài nguyên; không có nguồn thay thế | Đủ mô tả cho cổng cài sạch của ca giả định; không coi tên môi trường là bằng chứng tự đủ |
| Image | SIM-IMAGE nối W1 với I1, B1 và `linux/amd64`; label chỉ góp phần mô tả phiên bản | Chuỗi đầu vào đúng theo giả định; I1 là đối tượng image, không so bằng hash W1 |
| Chức năng | Hai bản ghi smoke tham chiếu đúng nhánh, cùng fixture, kết quả 3/2/1 và hai nhãn, mã kết thúc `0`, stderr rỗng | Hợp đồng smoke dương được mô tả đầy đủ cho W1 và I1 trong ca này |
| Giới hạn | Không có phép tạo, cài hoặc chạy thật; không có ca âm trong bộ SIM | Chỉ chấp nhận tính nhất quán của hồ sơ hư cấu R-01; chưa xác nhận artifact thực tế hoặc hành vi với dữ liệu lỗi |

**Kết luận bàn giao mẫu:** “R-01 nhất quán với hợp đồng đọc tĩnh cho W1 và I1 trên `linux/amd64`. Không có bằng chứng thực nghiệm về artifact thật, không xác nhận ca âm, mọi platform, độ an toàn hay khả năng phát hành.” Đây là đầu ra đánh giá hồ sơ, không phải giấy chứng nhận chất lượng phần mềm.

Ba quyết định thiết kế của phiếu:

1. **Tách ý định khỏi dữ kiện được cho:** manifest là hợp đồng mục tiêu; các bản ghi SIM là dữ liệu để đối chiếu trong mô hình. Việc cả hai khớp không biến dữ liệu hư cấu thành bằng chứng thực nghiệm.
2. **Liên kết theo đối tượng thay vì theo phiên bản:** SIM-CLEAN và SIM-IMAGE cùng nối tới W1, còn smoke image nối I1 và platform. Nhờ vậy, thay wheel hoặc image không thể được che bởi chuỗi `1.4.0` giống nhau.
3. **Chạm tới tài nguyên đóng gói:** JSON 3/2/1 chưa đủ nếu nhãn đọc từ checkout. Phiếu yêu cầu nguồn tài nguyên bản cài vì đây là phần dễ vắng trong wheel nhưng vẫn có trên máy phát triển.

**Nhánh ngoại lệ độc lập:** Giả sử bản R-01b giống R-01 nhưng SIM-IMAGE ghi đầu vào W2 khác W1. Khi đối chiếu, cổng image phải ghi “mâu thuẫn đầu vào”; giữ nhận xét riêng của nhánh wheel, không gắn kết quả smoke image với W1 và không sửa label để che khác biệt. Nếu bản ghi chỉ thiếu hash đầu vào thì kết luận là “thiếu bằng chứng”, không khẳng định đã dùng W2. Hai cách xử lý phân biệt sai dữ kiện với thiếu dữ kiện mà không cần tạo hoặc chạy image.

## Lỗi thường gặp và cách sửa

Một số bẫy thường gặp:

| Tình huống | Vì sao dễ gây hiểu nhầm | Cách sửa thiết kế hồ sơ |
| --- | --- | --- |
| Bản cài báo `1.4.0` nhưng import từ checkout | Metadata và mã thực thi có thể đến từ hai nơi | Thêm bằng chứng nguồn import và loại checkout khỏi phạm vi xác minh |
| Image chỉ có label `1.4.0` | Label không chứng minh wheel đã cài | Yêu cầu chuỗi nguồn gốc W1 → bản cài trong I1 |
| Smoke chỉ xem phần trợ giúp | Chưa chạm vào xử lý dữ liệu và tài nguyên đóng gói | Bổ sung contract thống kê fixture có nhãn |
| Kết quả smoke ghi tag nhưng không ghi digest | Tag không nhận diện chắc một nội dung qua thời gian | Gắn kết quả với đúng loại digest và platform |
| Thay image nền nhưng dùng báo cáo image cũ | Phiên bản ứng dụng không thay thế định danh image | Xem image mới là ứng viên khác và yêu cầu bằng chứng tương ứng |
| Tái tạo wheel rồi dùng lại báo cáo cũ | Cùng version không bảo đảm cùng byte | Thiết lập hash và chuỗi bằng chứng cho ứng viên mới |

## Bài thực hành

Dùng manifest mô phỏng ở trên làm hợp đồng mục tiêu. Bốn hồ sơ giả định sau là các ca **độc lập**, không ghép dữ kiện giữa các ca hoặc mượn bản ghi của R-01. Ký hiệu W1/I1 theo định nghĩa trong bài; W2 là một hash wheel khác W1; I2 là một digest image manifest khác I1. Bản nộp chỉ là bảng hoặc sơ đồ phân tích, không có thao tác tạo, cài, chạy hay phát hành.

### Bài 1. Nhận diện nguồn thành công giả

**Đầu vào, ca B:** W1 được nhận diện; bản cài báo `1.4.0`. Nguồn import là checkout `src/so_viec_demo/`. Không có bằng chứng cài đặt hoặc smoke khác.

**Đầu ra:** Điền bảng một hàng với ba cột: dữ kiện đã có, lý do chưa công nhận cài sạch, loại bằng chứng còn cần. Viết thêm một câu giới hạn điều có thể kết luận từ phiên bản `1.4.0`.

### Bài 2. Bổ sung thiết kế hồ sơ định danh image

**Đầu vào, ca C:** Hồ sơ chỉ có tag `so-viec-demo:1.4.0`, label đúng và bảng kết quả “thành công”. Không có digest image hoặc bằng chứng liên kết với wheel.

**Đầu ra:** Lập bảng ít nhất bốn trường còn thiếu, mỗi trường kèm lý do cần có: loại định danh image, giá trị định danh/platform, liên kết wheel đầu vào và liên kết bản ghi smoke. Chỉ mô tả trường cần thu thập, không tự điền một digest hoặc kết quả như thể đã quan sát. Chốt bằng một câu phân biệt “thiếu bằng chứng” với “image sai”.

### Bài 3. Khoanh mâu thuẫn giữa hai nhánh

**Đầu vào, ca A:** Phiên bản nguồn, METADATA và label đều là `1.4.0`. Hồ sơ cài sạch và smoke có chức năng đúng trên W1. Bản ghi đầu vào image ghi W2; smoke image ghi I1 và cho kết quả đúng.

**Đầu ra:** Vẽ hai nhánh từ wheel ứng viên, đánh dấu chính xác liên kết mâu thuẫn W1/W2. Viết hai kết luận tách biệt cho wheel và image, rồi nêu một thay đổi trong yêu cầu hồ sơ để ngăn ghép nhầm kết quả. Không yêu cầu dựng lại artifact hoặc chọn W2 làm ứng viên thay thế.

### Bài 4. Tổng hợp khi xuất hiện ứng viên mới

**Đầu vào, ca D:** Hồ sơ giả định ghi W1 ở cả hai nhánh, nguồn import thuộc môi trường xác minh, không editable hay source mount; có liên kết W1 → I1, platform `linux/amd64`, phiên bản khớp và kết quả chức năng đúng theo fixture. Sau đó có một ứng viên I2 thay image nền, nhưng chưa có bằng chứng smoke của I2.

**Đầu ra:** Lập ma trận hai hàng I1/I2, gồm bằng chứng hiện có, kết luận hẹp và bằng chứng còn thiếu. Kèm sơ đồ liên kết W1 → I1/I2, phân biệt liên kết được nêu trong đề với liên kết chưa biết của I2. Viết một quy tắc nghiệm thu ứng viên mới và một câu không suy rộng kết luận sang platform khác.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bốn bài đọc tĩnh</summary>

1. **Bài 1, ca B:** Có định danh W1 và thông tin bản cài `1.4.0`, nhưng chưa chứng minh khả năng cài độc lập và chức năng của wheel. Mã import từ checkout có thể che file thiếu trong wheel, nên phiên bản đúng không gỡ được sai lệch này. Bảng cần yêu cầu bản ghi cài đúng W1, điều kiện môi trường, nguồn import/tài nguyên thuộc bản cài tách khỏi checkout, cùng smoke gắn W1. Chỉ kết luận hồ sơ nêu một phiên bản đúng, không kết luận artifact cài sạch được.
2. **Bài 2, ca C:** Bốn nhóm trường tối thiểu là: loại digest để biết đối tượng nào được nhận diện; giá trị digest và platform để chọn đúng image; hash wheel cùng bản ghi liên kết wheel → image để giữ nguồn gốc; định danh đối tượng và fixture/kết quả trong bản ghi smoke để biết bảng kết quả nói về ai. Tag và label chỉ cung cấp thông tin tự mô tả, chưa có định danh image hoặc chuỗi nguồn gốc. Thiếu các trường đó phải chặn kết luận, nhưng chưa đủ để khẳng định nội dung image sai.
3. **Bài 3, ca A:** Sơ đồ phải giữ nhánh W1 → cài sạch → smoke wheel, đồng thời đánh dấu hợp đồng đòi W1 → image nhưng hồ sơ lại ghi W2 → I1 → smoke image. Nhánh wheel có bằng chứng giả định cho W1; image mâu thuẫn với hợp đồng đầu vào dù smoke image đúng chức năng. Không gọi image là bản đóng gói của W1. Yêu cầu mọi bản ghi image ghi hash wheel đầu vào và mọi bản ghi smoke ghi đúng đối tượng được xét sẽ ngăn việc ghép chỉ theo `1.4.0`.
4. **Bài 4, ca D:** Hàng I1 ghi liên kết W1 → I1, `linux/amd64`, phiên bản, nguồn import và chức năng theo dữ kiện giả định; kết luận I1 đáp ứng hợp đồng hẹp đã nêu. Hàng I2 chỉ biết đây là ứng viên mới thay nền; chưa biết đầy đủ liên kết đầu vào, điều kiện bản cài và không có smoke của I2. Trong sơ đồ, nhánh tới I2 phải được đánh dấu “chưa đủ hồ sơ”, không tự gắn W1 hay kết quả I1 vào đó. Quy tắc nghiệm thu là mỗi ứng viên image phải có hồ sơ đầu vào, định danh/platform, điều kiện bản cài và smoke riêng tương ứng. Không chuyển kết luận I1 sang I2, mọi platform hay mọi yêu cầu chất lượng vì đó là các đối tượng/phạm vi chưa được dữ kiện bao phủ.

</details>

Manifest mục tiêu của bài chỉ mô tả điều mong đợi; vì không có lần tạo/cài/chạy thật nào, kết luận chung vẫn là **chưa có bằng chứng thực nghiệm để xác nhận một artifact thực tế**.

## Câu hỏi tự kiểm tra

1. `Metadata-Version: 2.1`, `Wheel-Version: 1.0` và `Version: 1.4.0` mô tả ba điều gì? Trường nào phải khớp phiên bản ứng dụng?
2. Tại sao tên wheel có `py3-none-any` không đủ để khẳng định ứng dụng hỗ trợ Python 3.10 khi metadata ghi `Requires-Python: >=3.12`?
3. Digest image cố định chứng minh được khía cạnh nào và vì sao chưa chứng minh người tạo image đáng tin?
4. Một báo cáo cài đặt của pip có metadata và hash có đủ chứng minh đã cài và dùng được ứng dụng không? Chế độ tạo báo cáo nào cần đặc biệt lưu ý?
5. Tại sao dùng `venv` chưa tự loại được việc import từ checkout hoặc toàn bộ truy cập mạng?
6. Khi stdout JSON đổi thứ tự khóa nhưng giữ nguyên giá trị thì hợp đồng smoke có nhất thiết sai không? Nếu hai nhãn đúng nhưng lấy từ checkout thì thiếu bằng chứng nào?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án sáu câu tự kiểm tra</summary>

1. `Metadata-Version` là phiên bản định dạng metadata, `Wheel-Version` là phiên bản định dạng wheel, còn `Version` là phiên bản distribution. Chỉ `Version` được đối chiếu với `1.4.0` của ứng dụng, vì hai số còn lại thuộc định dạng đóng gói chứ không thuộc lịch phát hành sản phẩm.
2. Tag biểu đạt nhóm tương thích của wheel, còn `Requires-Python` ràng buộc phiên bản interpreter. Python 3.10 không thỏa `>=3.12`; tên file không vô hiệu hóa điều kiện metadata và cũng không phải bằng chứng đã xác minh mọi môi trường.
3. Digest nhận diện nội dung của đúng loại đối tượng đang tham chiếu, nên hữu ích để gắn hồ sơ với image cụ thể. Nó không xác thực danh tính hay uy tín người tạo; một image không đáng tin cũng có digest. Vì vậy không suy ra độ tin cậy chỉ từ hash.
4. Chưa đủ, vì báo cáo có thể mô tả những gì sẽ cài trong chế độ `--dry-run`, còn cài thành công cũng chưa chứng minh chức năng. Cần biết chế độ báo cáo, liên kết với bằng chứng cài đúng artifact và bằng chứng smoke tương ứng; không suy trạng thái thực thi từ metadata đơn lẻ.
5. `venv` chủ yếu tách bộ package Python, không cách ly toàn bộ hệ điều hành hoặc tự điều khiển mọi đường dẫn import. Checkout vẫn có thể lọt vào đường dẫn tìm kiếm và mạng vẫn cần điều kiện kiểm soát riêng, nên hồ sơ phải thể hiện từng ràng buộc này.
6. Không nhất thiết sai: hợp đồng yêu cầu so cấu trúc/giá trị sau phân tích JSON, không yêu cầu cùng thứ tự khóa. Nhãn lấy từ checkout lại chưa chứng minh tài nguyên nằm trong bản cài, nên dù chuỗi đúng vẫn phải chặn kết luận về tính đầy đủ của wheel/image.

</details>

## Checklist nghiệm thu

- [ ] Chỉ ra một nguồn sửa phiên bản và đối chiếu các giá trị dẫn xuất với `1.4.0`, không có nguồn nhập tay cạnh tranh.
- [ ] Phân biệt được `Version`, `Metadata-Version`, `Wheel-Version` và hai tên distribution/import package trong hồ sơ.
- [ ] Chọn duy nhất ứng viên W1; phân biệt hash toàn file wheel với hash từng file trong `RECORD`; liệt kê entry point và tài nguyên nhãn cần có.
- [ ] Đối chiếu `Requires-Python` và tập phụ thuộc runtime với hợp đồng, không suy hỗ trợ interpreter chỉ từ `py3-none-any`.
- [ ] Nối cả nhánh cài sạch và đầu vào image tới cùng W1, không thay bằng một wheel cùng phiên bản nhưng khác định danh.
- [ ] Ghi rõ loại digest I1, platform `linux/amd64` và nền B1; không lấy tag, label, image ID hoặc hash file export thay digest manifest.
- [ ] Hồ sơ cài sạch nêu interpreter, trạng thái package ban đầu, nguồn cài cục bộ và các điều kiện không checkout, editable, nguồn mạng hoặc source mount phù hợp từng nhánh.
- [ ] Nguồn import và nguồn tài nguyên được gắn với bản cài của đúng nhánh, không chỉ đối chiếu chuỗi phiên bản hoặc chuỗi nhãn.
- [ ] Hai hồ sơ smoke gắn đúng W1/I1 với cùng fixture, JSON kỳ vọng 3/2/1, hai nhãn, mã kết thúc và stderr; không thay chức năng bằng riêng phần trợ giúp.
- [ ] Hành vi với `done` sai kiểu được ghi thành hợp đồng âm riêng; nếu hồ sơ không có ca âm thì ghi rõ chưa xác nhận, không lấy ca dương suy ra.
- [ ] Tách “mâu thuẫn” khỏi “thiếu bằng chứng”; ứng viên W2/I2 hoặc platform khác không kế thừa kết luận của W1/I1.
- [ ] Mọi hash, mã SIM và kết quả trong bản nộp được ghi rõ hư cấu/kỳ vọng; kết luận chỉ là đối chiếu tĩnh, không tuyên bố đã tạo, cài, chạy thử, phát hành hay triển khai.

## Kết luận

Điểm quyết định không nằm ở việc chép cùng một số phiên bản vào nhiều nơi. Một hồ sơ đóng gói đáng kiểm tra phải chỉ rõ: phiên bản được dẫn xuất từ đâu, wheel nào là ứng viên, image nào chứa wheel đó, môi trường cài sạch có tách khỏi source không, và chức năng nào đã được quan sát trên đúng đối tượng. Trong bài đọc tĩnh này, các điều đó được chuyển thành hợp đồng và tiêu chí bằng chứng; không được biến chúng thành tuyên bố đã kiểm thử hay đã phát hành.

## Tài liệu tham khảo

- [PyPA: Single-sourcing the Project Version](https://packaging.python.org/en/latest/discussions/single-source-version/). Tra cứu cách dùng một nguồn phiên bản và quan hệ giữa phiên bản trong mã với metadata distribution.
- [PyPA: Wheel distribution format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/). Tra cứu cấu trúc wheel, tên file, `WHEEL`, `METADATA` và giới hạn của hash trong `RECORD`.
- [PyPA: Core metadata specifications](https://packaging.python.org/en/latest/specifications/core-metadata/). Tra cứu ý nghĩa riêng của `Metadata-Version`, `Version`, `Requires-Python` và `Requires-Dist`.
- [OCI Image Specification: Pre-Defined Annotation Keys](https://github.com/opencontainers/image-spec/blob/main/annotations.md#pre-defined-annotation-keys). Tra cứu ý nghĩa khóa phiên bản/revision; phân biệt ý nghĩa metadata với vị trí lưu trong image config label hoặc annotation.
- [Docker Docs: Image digests](https://docs.docker.com/dhi/explore/security-concepts/digests/). Tra cứu sự khác nhau giữa tag có thể đổi và digest nhận diện nội dung để gắn kết luận với đúng image.
- [pip: Installation Report](https://pip.pypa.io/en/stable/reference/installation-report/). Tra cứu nội dung báo cáo cài đặt và trường hợp báo cáo được tạo trong chế độ dry-run, không thay bằng chứng chức năng.
