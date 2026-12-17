# Kiểm tra package đã build thay vì chỉ kiểm tra thư mục mã nguồn

> **Trọng tâm bài học:** Phân biệt bằng chứng về checkout với bằng chứng về chính wheel được định danh, đặc biệt khi mã nguồn có đủ tài nguyên nhưng bản đóng gói bị thiếu. **Nguyên tắc cốt lõi:** Mỗi kết luận phải gắn với cùng một artifact, nguồn mô-đun và phạm vi đánh giá; bản kê đầy đủ hoặc kết quả mô phỏng đạt không thay thế bằng chứng thực thi.

## Mục tiêu học tập

- Phân biệt câu hỏi mà kiểm tra checkout và đối chiếu artifact có thể trả lời.
- Đối chiếu hợp đồng tài nguyên với bản kê wheel để chỉ ra thành phần thiếu.
- Phân loại vai trò của `METADATA`, `WHEEL`, `RECORD` và khai báo điểm vào CLI.
- Nhận diện hồ sơ dùng mã từ checkout dù metadata nằm trong môi trường ứng viên.
- Soạn biên bản kết luận tĩnh, tách rõ lỗi đã biết, bằng chứng còn thiếu và kết quả chỉ do tình huống cung cấp.

Một bộ kiểm thử có thể đúng với mã trong checkout nhưng không nói đúng về gói mà người dùng nhận được. Checkout là bản cây mã nguồn đang làm việc; artifact là sản phẩm cụ thể của một lần build, chẳng hạn một tệp wheel. Hai đối tượng này cần hai loại bằng chứng khác nhau.

Trong phát triển ứng dụng Python, lỗi đóng gói thường xuất hiện ở ranh giới này: thiếu template, thiếu mô-đun, sai điểm vào dòng lệnh, hoặc môi trường phát triển vô tình cung cấp thứ mà gói không khai báo. Mục tiêu của bài là biết thiết kế bằng chứng cho **đúng artifact**, đồng thời nhận ra khi kết quả thực ra chỉ xác nhận checkout.

Bài học sử dụng duy nhất ứng dụng ghi chú lành tính do nhóm sở hữu và các bản kê văn bản giả định. Toàn bộ cây thư mục, metadata, hồ sơ môi trường và kết quả bên dưới là dữ liệu học tập tự chứa. Không có wheel thật được tải, mở hay thực thi; không build, cài đặt, import ứng dụng, chạy kiểm thử, khởi động máy chủ hoặc triển khai CI. Người học chỉ đối chiếu tĩnh, ngoại tuyến và suy luận kết quả mô phỏng. Không áp dụng ví dụ cho artifact bên ngoài hoặc chưa được tin cậy.

## Hai câu hỏi không nên gộp làm một

Kiểm tra mã nguồn trả lời: “Các thay đổi trong bản mã này có đáp ứng các tình huống đã xét không?”. Kiểm tra artifact bổ sung câu hỏi: “Sản phẩm đóng gói có chứa và khai báo đúng những gì cần để đáp ứng các tình huống ấy không?”. Khi có đánh giá hành vi thực sự trong một quy trình riêng, còn phải chứng minh hành vi đó đến từ artifact này, không phải từ checkout.

| Loại bằng chứng | Hữu ích để biết | Chưa đủ để kết luận |
| --- | --- | --- |
| Kết quả logic trên checkout | Thuật toán trong bản mã đang xét phù hợp với ca kiểm tra | Wheel có chứa đủ mã và tài nguyên |
| Build kết thúc thành công | Công đoạn tạo sản phẩm báo thành công | Sản phẩm đúng hợp đồng sử dụng |
| Bản kê tệp và metadata của wheel | Thành phần nào được đóng gói, yêu cầu nào được khai báo | Ứng dụng đã thực sự hoạt động |
| Hồ sơ nguồn import và môi trường | Có dấu hiệu dùng bản đóng gói hay dùng checkout | Toàn bộ chức năng đã được bao phủ |
| Kết quả hành vi gắn với đúng artifact và môi trường | Ca cụ thể được đánh giá trên đối tượng xác định | Mọi hệ điều hành, mọi tổ hợp phụ thuộc đều đúng |

Vì vậy, một cổng chất lượng tốt không thay kiểm thử nguồn bằng kiểm tra gói. Nó giữ cả hai và đặt tên rõ cho kết quả của từng nhánh. Trong phạm vi bài này, nhánh artifact được biểu diễn bằng hồ sơ tĩnh, không phải một lần chạy thật.

## Tình huống: ứng dụng ghi chú có mẫu xuất văn bản

Giả sử nhóm quản lý distribution tên `so-tay`, phiên bản `0.4.0`. Mã ứng dụng được import với tên `so_tay`. Hợp đồng tối thiểu của ứng dụng gồm:

- Cung cấp mô-đun xử lý báo cáo và điểm vào CLI `so-tay`.
- Có mẫu `so_tay/templates/plain.txt` để xuất ghi chú thành văn bản.
- Chỉ cần thư viện chuẩn Python trong ví dụ này, không cần gói runtime bổ sung.
- Hỗ trợ Python từ 3.12 theo khai báo của chính ví dụ.
- Không phụ thuộc vào thư mục `tools/`, cây `tests/` hay vị trí checkout lúc sử dụng.

Cây nguồn giả định:

```text
checkout/
├── pyproject.toml
├── src/
│   └── so_tay/
│       ├── __init__.py
│       ├── cli.py
│       ├── report.py
│       └── templates/
│           └── plain.txt
├── tests/
│   ├── test_report.py
│   └── test_resource_contract.py
└── tools/
    └── preview_notes.py
```

Đây là bố cục `src`: mã có thể import nằm dưới một thư mục riêng thay vì ngay ở gốc dự án. PyPA giải thích bố cục này giúp giảm việc dùng nhầm mã đang phát triển và làm lộ một số khác biệt giữa môi trường editable với cài đặt thông thường. Tuy vậy, việc có thư mục `src/` không tự chứng minh rằng một kết quả đã đến từ wheel. [PyPA: src layout và flat layout](https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/)

Giả sử một ca trên checkout xuất được văn bản vì mẫu có sẵn trong cây nguồn. Nếu quá trình đóng gói bỏ sót `plain.txt`, kết quả đó vẫn không phát hiện thiếu sót. Lỗi nằm ở phép biến đổi từ nguồn thành sản phẩm, không nhất thiết nằm ở thuật toán ghép văn bản.

Một biểu diễn ngắn của vấn đề:

```text
Nguồn có report.py và plain.txt
              │
              ├── đối chiếu logic tại checkout → có thể phù hợp
              │
              └── build tạo wheel A chỉ có report.py
                                      │
                                      └── hợp đồng tài nguyên → không đạt
```

Không cần thực thi ứng dụng để phát hiện mâu thuẫn cuối cùng: hợp đồng yêu cầu một đường dẫn, bản kê A không có đường dẫn đó.

## Nhận diện và đọc hồ sơ của đúng wheel

Wheel là một archive ZIP có đuôi `.whl`. Tên tệp chứa tên distribution, phiên bản và các tag tương thích. Các tệp `METADATA`, `WHEEL`, `RECORD` nằm trong thư mục `.dist-info`; `RECORD` ghi đường dẫn, hash và kích thước theo quy tắc định dạng. Với wheel thông thường không có chữ ký cũ, các tệp trừ chính `RECORD` cần được ghi hash; không áp quy tắc này một cách máy móc cho bản ghi sau cài đặt. [PyPA: định dạng wheel](https://packaging.python.org/en/latest/specifications/binary-distribution-format/)

Ở đây chỉ dùng **bản kê đã được tác giả cung cấp dưới dạng văn bản**. Không coi văn bản này là công cụ kiểm tra archive hay bằng chứng rằng byte thực tế đã được xác minh.

### Khóa danh tính trước khi đọc nội dung

Hai wheel có thể có cùng tên tệp và cùng phiên bản nhưng được tạo từ những đầu vào khác nhau. Trong ví dụ, A và B là hai ứng viên độc lập, không phải hai tên gọi của một sản phẩm:

| Trường trong hồ sơ giả định | Ứng viên A | Ứng viên B |
| --- | --- | --- |
| Nhãn artifact nội bộ | `A` | `B` |
| Tên tệp | `so_tay-0.4.0-py3-none-any.whl` | `so_tay-0.4.0-py3-none-any.whl` |
| Bản chụp nguồn | `S1` | `S2` |
| Dấu nhận diện byte trong bài | `HA` | `HB` |
| Lý do khác nhau | Chưa đưa mẫu vào gói | Đã sửa cấu hình chứa mẫu |

`S1`, `S2`, `HA`, `HB` là nhãn giả định, không phải commit hash hoặc SHA-256 hợp lệ. Trong một hồ sơ thực được phép thu thập riêng, digest của toàn tệp giúp gắn các bằng chứng với cùng một tập byte; chỉ tên tệp hoặc chuỗi phiên bản thì không đủ. Digest cũng không chứng minh nội dung đúng hay tác giả đáng tin nếu thiếu nguồn đối chiếu phù hợp.

Bản kê, metadata, hồ sơ môi trường và kết quả đánh giá phải cùng trỏ về một artifact. Nếu hồ sơ nội dung thuộc B nhưng kết quả lại ghi A, phải coi chuỗi bằng chứng bị đứt, dù các dòng khác trông hợp lý.

### Đối chiếu bản kê với hợp đồng

Bảng sau là bản tóm tắt **toàn bộ đường dẫn tệp** trong hai wheel giả định, không phải nội dung `RECORD` hợp lệ:

| Đường dẫn tương đối trong wheel | A | B | Vai trò trong ví dụ |
| --- | --- | --- | --- |
| `so_tay/__init__.py` | Có | Có | Gốc package thông thường |
| `so_tay/cli.py` | Có | Có | Mô-đun được điểm vào CLI tham chiếu |
| `so_tay/report.py` | Có | Có | Logic báo cáo |
| `so_tay/templates/plain.txt` | Không | Có | Tài nguyên bắt buộc |
| `so_tay-0.4.0.dist-info/METADATA` | Có | Có | Metadata distribution |
| `so_tay-0.4.0.dist-info/WHEEL` | Có | Có | Metadata định dạng wheel |
| `so_tay-0.4.0.dist-info/entry_points.txt` | Có | Có | Khai báo điểm vào |
| `so_tay-0.4.0.dist-info/RECORD` | Có | Có | Bản ghi thành phần |

Suy ra A có bảy tệp, B có tám tệp theo dữ liệu của bài. A không đạt hợp đồng tài nguyên. Việc `RECORD` của A tự nhất quán vẫn có thể cùng tồn tại với lỗi này: danh mục nội bộ có thể ghi đúng mọi thứ đã đóng gói nhưng không biết nhóm đã quên đóng gói thứ gì.

Cần giữ hai phép đối chiếu riêng:

1. **Tính nhất quán nội bộ:** thành phần được khai trong hồ sơ có tương ứng với nội dung artifact hay không. Bài này không có byte archive nên chưa xác minh được hash hoặc kích thước.
2. **Tính đầy đủ theo hợp đồng:** tập thành phần có bao gồm mọi tệp cần thiết cho chức năng được cam kết hay không. Với giả định bản kê đầy đủ, có thể phát hiện ngay A thiếu mẫu.

Số lượng tệp chỉ là chỉ báo phụ. Một tệp đúng tên nhưng sai nội dung vẫn không đáp ứng hợp đồng. B cũng mới vượt được phép đối chiếu đường dẫn, chưa chứng minh mẫu có nội dung đúng hoặc mã sẽ đọc mẫu đúng cách.

### Đọc metadata như một hợp đồng, không như kết quả chạy

Nội dung `METADATA` chung của hai ứng viên trong ví dụ:

```text
Metadata-Version: 2.1
Name: so-tay
Version: 0.4.0
Requires-Python: >=3.12
```

`Metadata-Version` là phiên bản định dạng metadata, khác `Version` của ứng dụng. `Requires-Python` khai báo phạm vi Python tương thích; `Requires-Dist`, nếu có, khai báo yêu cầu đối với distribution khác, có thể kèm điều kiện môi trường. Ví dụ cố ý không có `Requires-Dist` vì hợp đồng giả định chỉ dùng thư viện chuẩn. Đây không phải một mẫu metadata đầy đủ cho mọi ứng dụng. [PyPA: core metadata](https://packaging.python.org/en/latest/specifications/core-metadata/)

Trích đoạn `WHEEL` để đọc trên giấy:

```text
Wheel-Version: 1.0
Root-Is-Purelib: true
Tag: py3-none-any
```

`Wheel-Version` không phải phiên bản Python. Tag `py3-none-any` cũng không thay thế điều kiện `Requires-Python: >=3.12`; cần đọc cả hai lớp thông tin. Không suy ra rằng mọi Python 3 đều đáp ứng hợp đồng chỉ từ tên wheel. [PyPA: các trường của wheel](https://packaging.python.org/en/latest/specifications/binary-distribution-format/#file-contents)

Nội dung `entry_points.txt` giả định:

```ini
[console_scripts]
so-tay = so_tay.cli:main
```

Điểm vào mô tả tên lệnh và đối tượng Python đích. Với nhóm `console_scripts`, trình cài đặt hỗ trợ cơ chế này tạo wrapper cho lệnh. Bản kê wheel vì vậy không bắt buộc có sẵn một tệp thực thi mang tên `so-tay` ở gốc để chứng minh khai báo tồn tại. Ngược lại, thấy khai báo không chứng minh wrapper hoặc hàm đích đã hoạt động. [PyPA: đặc tả entry points](https://packaging.python.org/en/latest/specifications/entry-points/)

Trong đối chiếu tĩnh của bài, chỉ xác nhận được rằng tên điểm vào đúng hợp đồng và mô-đun `so_tay/cli.py` có trong danh mục. Không khẳng định `main` tồn tại hoặc trả mã thoát đúng khi chưa có bằng chứng tương ứng.

## Nguồn import và nguồn metadata là hai loại nguồn gốc

Có wheel đầy đủ vẫn chưa đủ để biết một bộ kiểm thử đã dùng wheel đó. Một môi trường có thể chứa metadata của bản đóng gói nhưng import mã từ checkout cùng tên.

Theo tài liệu Python 3.12, đường dẫn tìm mô-đun được khởi tạo từ nhiều thành phần: thư mục script hoặc thư mục hiện hành tùy cách khởi chạy, `PYTHONPATH`, thư viện chuẩn và các đường dẫn do `site` xử lý. Vì vậy, vị trí làm việc và cấu hình đường dẫn là một phần của bằng chứng, không phải chi tiết trang trí. [Python 3.12: khởi tạo sys.path](https://docs.python.org/3.12/library/sys_path_init.html)

Mặt khác, `importlib.metadata` làm việc với metadata của distribution. Tên distribution và tên import không nhất thiết tương ứng một-một, đặc biệt với namespace package. Đọc được phiên bản distribution không tự chứng minh nguồn của mô-đun ứng dụng. [Python 3.12: importlib.metadata](https://docs.python.org/3.12/library/importlib.metadata.html)

### Hồ sơ cần có để phân biệt

Trong bài này, “hồ sơ nguồn gốc” chỉ là bảng dữ kiện mô phỏng. Nó không phải hướng dẫn chạy lệnh thu thập dữ liệu:

| Nhóm dữ kiện | Câu hỏi cần trả lời |
| --- | --- |
| Danh tính artifact | Kết quả đang nói đến A hay B, có đúng dấu nhận diện byte không? |
| Interpreter và môi trường | Bản Python dự kiến và vị trí môi trường có khớp hồ sơ không? |
| Thư mục làm việc | Có đứng trong checkout, hoặc trong cây có package cùng tên không? |
| Đường dẫn import ứng dụng | Có checkout, thư mục `src`, đường dẫn editable hoặc thư mục công cụ được thêm vào không? |
| Nguồn mô-đun | Từng mô-đun ứng dụng quan trọng được quy về đường dẫn nào? |
| Nguồn metadata | `.dist-info` thuộc môi trường và ứng viên nào? |
| Phụ thuộc và dữ liệu | Có thành phần đến từ môi trường phát triển hoặc dữ liệu ngoài hợp đồng không? |
| Nguồn bộ kiểm tra | Ca kiểm tra, fixture và cấu hình nào tạo nên kết luận? |

Môi trường ảo có tập package riêng, nhưng tùy cấu hình có thể cho phép thấy package của môi trường nền. Bởi vậy, chữ “venv” trong tên thư mục không đủ chứng minh môi trường hoàn toàn tách biệt. [Python 3.12: venv](https://docs.python.org/3.12/library/venv.html)

Hồ sơ tốt còn giải thích các đường dẫn ngoài môi trường ứng dụng: thư viện chuẩn là bình thường; đường dẫn checkout cung cấp mã ứng dụng là mâu thuẫn với mục tiêu kiểm tra artifact. Không áp dụng quy tắc “mọi đường dẫn đều phải ở trong venv”, vì điều đó sẽ đánh đồng thư viện chuẩn với mã nguồn đang phát triển.

### Ví dụ một hồ sơ gây nhầm lẫn

```text
HỒ SƠ GIẢ ĐỊNH C1, KHÔNG PHẢI ĐẦU RA THẬT
artifact_id: B
python_family: 3.12
working_directory: /lab/checkout
metadata_directory: /lab/env/lib/python3.12/site-packages/so_tay-0.4.0.dist-info
module_origin.so_tay: /lab/checkout/src/so_tay/__init__.py
module_origin.so_tay.report: /lab/checkout/src/so_tay/report.py
application_search_path_contains_checkout: yes
editable_source_reference: present
behavior_result_supplied_by_scenario: PASS
```

Kết luận đúng: tình huống giả định báo hành vi đạt, nhưng nguồn mô-đun thuộc checkout nên **không xác nhận hành vi của B**. Nguồn metadata đúng không cứu được bằng chứng import sai. Cũng không được đổi kết luận thành “B hỏng”: hồ sơ này chưa đánh giá B đúng đối tượng.

Một hồ sơ đối lập, vẫn chỉ là dữ liệu học tập:

```text
HỒ SƠ GIẢ ĐỊNH C2, KHÔNG PHẢI ĐẦU RA THẬT
artifact_id: B
python_family: 3.12
working_directory: /lab/case
environment_directory: /lab/env
metadata_directory: /lab/env/lib/python3.12/site-packages/so_tay-0.4.0.dist-info
module_origin.so_tay: /lab/env/lib/python3.12/site-packages/so_tay/__init__.py
module_origin.so_tay.report: /lab/env/lib/python3.12/site-packages/so_tay/report.py
application_search_path_contains_checkout: no
editable_source_reference: absent
PYTHONPATH: absent
system_site_packages: excluded
user_site_packages: excluded
additional_path_configuration: no source reference, by scenario assumption
behavior_result_supplied_by_scenario: PASS
```

C2 nhất quán hơn với mục tiêu đánh giá B: nguồn mô-đun và metadata cùng ở môi trường ứng viên, không có tham chiếu nguồn trong dữ liệu được cung cấp. Tuy nhiên, đây là **sự nhất quán của hồ sơ giả định**, không phải chứng minh một lần chạy đã xảy ra. Với ứng dụng nhiều mô-đun, không được ngoại suy từ hai đường dẫn này rằng tất cả mô-đun khác cũng có cùng nguồn gốc. Với namespace package hoặc extension, cần mô hình nguồn gốc phù hợp thay vì bắt buộc mọi đối tượng có cùng kiểu đường dẫn tệp.

### Vai trò của cách pytest import test

Ở pytest 8.3.x, chế độ `prepend` mặc định có thể đưa thư mục chứa test lên đầu `sys.path`; `append` đưa nó xuống cuối; `importlib` import test mà không sửa `sys.path`. Tài liệu cũng nêu cách gọi qua mô-đun Python có khác biệt về việc thêm thư mục hiện hành so với lệnh pytest trực tiếp. Những chi tiết này giải thích vì sao cùng bộ test có thể nhìn thấy các bản mã khác nhau. [pytest 8.3.x: cơ chế import](https://docs.pytest.org/en/8.3.x/explanation/pythonpath.html)

Không chế độ nào tự chứng minh ứng dụng đến từ artifact. Một đường dẫn nguồn do môi trường, cấu hình hay mã hỗ trợ đưa vào vẫn cần được xem xét. Trong phạm vi đối chiếu này, chỉ ghi nhận chế độ trong hồ sơ; không thay chế độ, chỉnh đường dẫn hoặc chạy pytest để tìm một kết quả xanh.

## Thiết kế cổng artifact bằng các điều kiện rõ ràng

Có thể mô tả cổng chất lượng như một chuỗi nghĩa vụ bằng chứng. Sơ đồ sau chỉ là thiết kế trên giấy, không phải workflow CI có thể thực thi:

```text
Hợp đồng ứng dụng + mã định danh bản nguồn
                    │
                    ▼
Hồ sơ một artifact duy nhất
                    │
                    ▼
Đối chiếu bản kê + metadata + tài nguyên
                    │
                    ▼
Đối chiếu hồ sơ môi trường + nguồn import
                    │
                    ▼
Gắn từng kết quả với artifact và phạm vi đánh giá
                    │
                    ▼
Kết luận có giới hạn, không tự suy ra quyền phát hành
```

Sơ đồ Mermaid bổ sung thể hiện các nhánh kết luận của cùng thiết kế ngoại tuyến. Mỗi nhánh chỉ đọc dữ liệu giả định, không kích hoạt cài đặt, kiểm thử hay CI:

```mermaid
flowchart TD
    A["Hợp đồng và hồ sơ một ứng viên"] --> B{"Danh tính artifact khớp?"}
    B -->|Không hoặc thiếu| C["Chưa đủ bằng chứng liên kết"]
    B -->|Có| D{"Bản kê đủ tệp bắt buộc?"}
    D -->|Thiếu| E["Không đạt đối chiếu thành phần"]
    D -->|Có| F{"Nguồn mô-đun ứng dụng thuộc checkout?"}
    F -->|Có| G["Chưa xác nhận đúng đối tượng"]
    F -->|Không có trong hồ sơ| H{"Nguồn gốc và phạm vi đã được mô tả đủ?"}
    H -->|Chưa đủ| I["Ghi rõ giới hạn bằng chứng"]
    H -->|Đủ trong phạm vi nêu| J["Hồ sơ tĩnh nhất quán trong phạm vi đã nêu"]
    C --> K["Biên bản ngoại tuyến: chưa thực thi thực tế"]
    E --> K
    G --> K
    I --> K
    J --> K
```

Đối với ứng dụng `so-tay`, quy tắc xét hồ sơ có thể viết bằng giả mã, không chạy:

```text
NẾU không nối được tất cả hồ sơ tới cùng ứng viên:
    kết luận CHƯA ĐỦ BẰNG CHỨNG
NGƯỢC LẠI NẾU thiếu một tệp bắt buộc theo hợp đồng:
    kết luận KHÔNG ĐẠT ĐỐI CHIẾU THÀNH PHẦN
NGƯỢC LẠI NẾU nguồn mô-đun ứng dụng trỏ về checkout:
    kết luận CHƯA XÁC NHẬN ĐÚNG ĐỐI TƯỢNG
NGƯỢC LẠI:
    kết luận ĐỐI CHIẾU TĨNH NHẤT QUÁN TRONG PHẠM VI HỒ SƠ
    trạng thái thực thi thực tế vẫn là CHƯA THỰC HIỆN
```

Tách “không đạt” khỏi “chưa đủ bằng chứng” giúp tránh kết án sai artifact. A thiếu mẫu là mâu thuẫn đã biết trong dữ liệu. C1 dùng nhầm checkout là lỗi ở phép đánh giá. B có danh mục đầy đủ nhưng chưa có kiểm tra byte thực tế thì vẫn còn khoảng trống bằng chứng.

Trong một thiết kế đánh giá artifact, các nguyên tắc sau nên được ghi thành điều kiện đầu vào thay vì chỉ dựa vào thói quen của người thực hiện:

- Chỉ một ứng viên được định danh rõ; không chọn sản phẩm bằng giả định rằng tệp mới nhất luôn đúng.
- Bộ ca kiểm tra và fixture có phiên bản riêng, không mang theo cây mã ứng dụng từ checkout làm nguồn thay thế.
- Phân biệt phụ thuộc ứng dụng với công cụ kiểm thử. Một công cụ phát triển vô tình cung cấp phụ thuộc còn thiếu không làm khai báo runtime trở nên đúng.
- Không dùng bản editable làm đại diện cho sản phẩm wheel thông thường.
- Không thay một artifact sau khi thu thập hồ sơ rồi giữ lại kết quả của artifact cũ.
- Mọi giả định về hệ điều hành, Python, extra và dữ liệu đầu vào đều được ghi cùng kết luận.

Bài này không chuyển các nguyên tắc ấy thành bước cài đặt hay chạy. Chúng là tiêu chí để nhận xét các hồ sơ ngoại tuyến được cung cấp.

### Những hợp đồng cần xem thêm với các loại ứng dụng khác

| Loại thành phần do nhóm sở hữu | Đối tượng có thể đối chiếu tĩnh | Điều chưa được suy ra |
| --- | --- | --- |
| CLI | Tên lệnh, đích entry point, mô-đun và tài nguyên liên quan | Wrapper, tham số, đầu ra và mã thoát đã đúng khi chạy |
| Web WSGI hoặc ASGI | Mô-đun ứng dụng, template, static asset, metadata phụ thuộc | Máy chủ đã khởi động hoặc phục vụ yêu cầu thành công |
| Tác vụ nền | Mô-đun tác vụ, schema thông điệp, cấu hình mặc định đóng gói | Tác vụ đã được thực thi hoặc kết nối hàng đợi |
| Tích hợp cơ sở dữ liệu | Migration và tài nguyên SQL theo hợp đồng dự án | Migration đã áp dụng hoặc cơ sở dữ liệu tương thích |

Bảng không yêu cầu kết nối dịch vụ hay mục tiêu bên ngoài. Nó nhắc rằng “tệp Python có đủ” thường là phạm vi quá hẹp đối với một ứng dụng hoàn chỉnh.

## Đọc kết quả mô phỏng mà không phóng đại kết luận

Các dòng sau độc lập với nhau. Không cộng kết quả của dòng này vào dòng khác để tạo thành một lần đánh giá tưởng tượng:

| Tình huống giả định | Bản kê | Nguồn mã trong hồ sơ | Kết quả do đề bài cho | Kết luận được phép |
| --- | --- | --- | --- | --- |
| T1: checkout S1 | Nguồn có mẫu | Checkout | Logic đạt | Chưa có kết luận về wheel A |
| T2: wheel A | Thiếu mẫu bắt buộc | Không cung cấp | Không cung cấp | A không đạt đối chiếu thành phần |
| T3: wheel B, hồ sơ C1 | Có mẫu | Checkout | PASS | Chưa xác nhận hành vi của B |
| T4: wheel B, hồ sơ C2 | Có mẫu | Môi trường ứng viên theo dữ liệu giả định | PASS | Hồ sơ mô phỏng nhất quán cho các ca được nêu; không phải kiểm thử thật |
| T5: wheel B | Có mẫu | Không cung cấp | Không cung cấp | Chỉ đạt đối chiếu đường dẫn, còn thiếu bằng chứng khác |

Một câu báo cáo phù hợp cho công việc trong bài:

> Đối chiếu ngoại tuyến: ứng viên A thiếu tài nguyên bắt buộc; ứng viên B có đủ các đường dẫn theo hợp đồng ví dụ. Hồ sơ C1 không xác nhận đúng nguồn mã; C2 nhất quán trong dữ liệu giả định. Chưa xác minh byte wheel, chưa cài đặt và chưa thực thi kiểm thử.

Không viết “package đã được kiểm thử thành công” cho kết quả này. Cũng không dùng một kết luận tĩnh làm quyết định phát hành, triển khai hoặc bảo đảm tương thích toàn diện.

## Sản phẩm mẫu: biên bản đối chiếu ngoại tuyến cho B/C2

Nhóm cần một sản phẩm bàn giao để người rà soát biết chính xác hồ sơ nào đang được nhận xét. Đầu vào là **riêng tình huống T4**: ứng viên B (`S2`, nhãn byte `HB`), bản kê đầy đủ tám đường dẫn, các khai báo metadata và điểm vào ở trên, cùng hồ sơ C2 có hai nguồn mô-đun đã nêu. `PASS` là dữ kiện do đề bài cho, không phải kết quả được thu thập. Không mượn dữ liệu C1 hoặc kết quả checkout để bổ sung cho T4.

Quy trình trên giấy đi từ khóa danh tính B/HB, so bản kê với hợp đồng, đọc metadata, đối chiếu hai nguồn mô-đun trong C2, rồi ghi rõ phần chưa có bằng chứng. Sản phẩm đầu ra hoàn chỉnh là bản ghi JSON dưới đây, chỉ để đọc và đối chiếu; nó không phải cấu hình thực thi hoặc cho phép phát hành:

```json
{
  "record_kind": "offline_scenario_review",
  "scenario_id": "T4",
  "artifact": {
    "id": "B",
    "filename": "so_tay-0.4.0-py3-none-any.whl",
    "source_snapshot_label": "S2",
    "byte_identity_label": "HB",
    "label_is_verified_digest": false
  },
  "inventory_review": {
    "declared_file_count": 8,
    "required_template": "so_tay/templates/plain.txt",
    "required_template_listed": true,
    "contract_paths_listed": true,
    "archive_bytes_verified": false,
    "resource_contents_verified": false
  },
  "declarations": {
    "requires_python": ">=3.12",
    "wheel_tag": "py3-none-any",
    "console_script": "so-tay = so_tay.cli:main",
    "callable_main_verified": false
  },
  "provenance_review": {
    "profile": "C2",
    "python_family_in_scenario": "3.12",
    "reviewed_module_names": ["so_tay", "so_tay.report"],
    "reviewed_module_origins_match_candidate_environment": true,
    "metadata_origin_matches_candidate_environment": true,
    "source_reference_in_supplied_profile": "absent",
    "all_application_module_origins_established": false
  },
  "behavior_claim": {
    "supplied_value": "PASS",
    "evidence_kind": "scenario_only",
    "actual_execution_performed": false
  },
  "conclusion": {
    "verdict": "STATIC_RECORDS_CONSISTENT_FOR_STATED_SCOPE",
    "scope": "listed contract paths, declarations and two supplied module origins",
    "runtime_status": "NOT_PERFORMED",
    "release_decision": "NOT_ASSESSED"
  }
}
```

Ba lựa chọn thiết kế quan trọng:

1. **Danh tính và độ tin cậy của danh tính tách riêng:** giữ B, S2, HB để nối đúng hồ sơ nhưng đánh dấu HB không phải digest đã xác minh. Như vậy một nhãn học tập không bị hiểu nhầm thành bằng chứng byte thật.
2. **Tách đường dẫn, nội dung và hành vi:** `required_template_listed` có thể đúng trong khi `resource_contents_verified` và `actual_execution_performed` vẫn sai. Các trường này ngăn câu “có mẫu” bị nâng thành “xuất văn bản đúng”.
3. **Giới hạn nguồn gốc theo mô-đun được cung cấp:** C2 chỉ nêu `so_tay` và `so_tay.report`; bản ghi không tự xác nhận nguồn `so_tay.cli` hoặc sự tồn tại của `main`. Trường `scope` giữ giới hạn ấy đi cùng kết luận.

**Nhánh ngoại lệ:** nếu người rà soát nhận C1 thay vì C2, không giữ nguyên phần `provenance_review` rồi chép `PASS` sang. Phải ghi đúng hồ sơ C1 và kết luận “chưa xác nhận đúng đối tượng” vì mã ứng dụng đến từ checkout. Nếu thiếu nhãn artifact ở bất kỳ hồ sơ đầu vào nào, dừng ở “chưa đủ bằng chứng liên kết”, không tự điền B chỉ vì tên wheel giống nhau. Cả hai nhánh đều giữ trạng thái thực thi thực tế là chưa thực hiện.

## Lỗi thường gặp và cách sửa

| Nhận định hoặc cách xử lý sai | Vấn đề | Cách đặt lại yêu cầu bằng chứng |
| --- | --- | --- |
| “Có tệp trong Git nên người dùng có tệp đó” | Bỏ qua quy tắc đóng gói | Yêu cầu đường dẫn trong bản kê artifact |
| “RECORD không thiếu dòng nên gói đủ chức năng” | Danh mục nội bộ không thay hợp đồng ứng dụng | Đối chiếu thêm danh sách tài nguyên bắt buộc độc lập |
| “Đọc được phiên bản 0.4.0 là đúng bản mã” | Trộn nguồn metadata với nguồn mô-đun | Ghép danh tính artifact, metadata và nguồn từng mô-đun cần xét |
| “Bản test xanh ở checkout là đủ cho wheel” | Đối tượng kiểm tra khác nhau | Giữ kết quả checkout ở nhánh nguồn |
| “Có venv nên không thể dùng nhầm mã” | Vẫn có thể có đường dẫn nguồn hoặc tham chiếu editable | Yêu cầu hồ sơ môi trường và nguồn import |
| “Thiếu mẫu thì lấy mẫu từ checkout đưa vào chỗ đánh giá” | Làm thay đổi đầu vào, che lỗi sản phẩm | Sửa hợp đồng đóng gói trên bản nguồn được phép, tạo ứng viên mới trong quy trình riêng |
| “Đổi đường dẫn import cho test qua là xong” | Chưa chứng minh wheel cung cấp đủ thành phần | Không dùng mã nguồn thay thế cho thành phần artifact |
| “Đánh giá wheel đồng nghĩa đánh giá sdist” | Hai loại sản phẩm khác nhau | Ghi phạm vi theo từng sản phẩm; không mượn kết luận của nhau |

Khi xác định cần sửa cấu hình chứa tài nguyên, đó mới là chẩn đoán từ hồ sơ. Bài học không tự sửa dự án thật, tạo sản phẩm mới hoặc thu thập kết quả mới. Kết luận sau sửa vẫn phải gắn với một ứng viên mới được nhận diện độc lập.

## Bài thực hành

Chỉ dùng dữ liệu dưới đây và nội dung bài, không tìm tệp hay chạy công cụ.

### Đề bài

1. Trong A và B, ứng viên nào vi phạm hợp đồng đường dẫn tài nguyên? Vì sao một `RECORD` nhất quán chưa đủ để bác bỏ lỗi ấy? **Đầu ra:** bảng hai dòng A/B, nêu trạng thái đường dẫn mẫu và kết luận về hợp đồng tài nguyên; thêm một câu giải thích vai trò của `RECORD`.
2. Một hồ sơ mới ghi `artifact_id: B`, metadata ở môi trường ứng viên, nhưng `module_origin.so_tay.report` nằm dưới `/lab/checkout/src/`. Đề cho kết quả `PASS`. Có thể kết luận B hoạt động đúng không? **Đầu ra:** ba nhận định riêng về nguồn metadata, nguồn mô-đun báo cáo và giới hạn của kết quả `PASS`.
3. Nhóm chỉ giữ tên `so_tay-0.4.0-py3-none-any.whl` và phiên bản `0.4.0`, không giữ dấu nhận diện byte. Sau đó có hai lần build. Có đủ cơ sở nối kết quả cũ với sản phẩm hiện tại không? **Đầu ra:** quyết định có/không kèm lý do, và liệt kê các trường liên kết còn thiếu mà hồ sơ cần có; không tự tạo digest.
4. B có đủ tám đường dẫn; hồ sơ C2 nhất quán. Không có byte archive và không có lần thực thi thật. Viết một câu kết luận không vượt bằng chứng. **Đầu ra:** một câu có cả phần đối chiếu đạt và hai giới hạn về byte, hành vi; không dùng từ “đã kiểm thử thành công”.
5. Một biến thể ứng dụng do nhóm sở hữu cần migration SQL theo hợp đồng nhưng bản kê không có tệp ấy. Bộ kiểm tra logic nguồn không dùng migration vẫn đạt. Đây là bằng chứng lỗi ở đâu? **Đầu ra:** xác định lớp lỗi rồi thiết kế bảng quyết định ba dòng cho các trạng thái: thiếu đường dẫn SQL; có đường dẫn nhưng chưa có nội dung SQL; có đường dẫn và nội dung phù hợp hợp đồng nhưng chưa có thực thi. Không bổ sung tệp từ checkout hoặc áp dụng migration.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. A thiếu `so_tay/templates/plain.txt`. `RECORD` có thể ghi đầy đủ bảy tệp thực có trong A, nhưng không tự suy ra tệp thứ tám mà hợp đồng yêu cầu.

   | Ứng viên | Đường dẫn mẫu | Kết luận về hợp đồng tài nguyên |
   | --- | --- | --- |
   | A | Thiếu | Không đạt đối chiếu thành phần |
   | B | Có | Đạt đối chiếu đường dẫn, chưa xác minh nội dung mẫu |

2. Không. Hồ sơ cho thấy ít nhất mô-đun báo cáo đến từ checkout. Kết quả chưa xác nhận đúng đối tượng, không phải bằng chứng B chắc chắn hỏng hay chắc chắn đúng.

   Metadata ở môi trường ứng viên chỉ xác nhận vị trí được hồ sơ khai báo cho metadata. Mô-đun báo cáo lại trỏ tới checkout. Vì nguồn mô-đun không khớp đối tượng muốn đánh giá, `PASS` không xác nhận hành vi của B.

3. Không. Tên và phiên bản trùng nhau không chứng minh các tập byte giống nhau. Cần danh tính artifact và liên kết bằng chứng rõ ràng; không tự chọn một trong hai.

   Hồ sơ cần dấu nhận diện byte của từng ứng viên, liên kết tới bản chụp nguồn tương ứng, và tham chiếu cùng danh tính đó trong bản kê, metadata, hồ sơ nguồn gốc, kết quả. Đây là yêu cầu về hồ sơ còn thiếu, không phải yêu cầu tạo hoặc thu thập dữ liệu thật trong bài.

4. Ví dụ: “B đạt đối chiếu đường dẫn và hồ sơ nguồn gốc mô phỏng; chưa xác minh nội dung byte hoặc hành vi thực tế.”

   Câu này giữ cả phần nhất quán đã biết và phần chưa làm; không nâng kết quả được đề cung cấp thành một lần chạy thật.

5. Biến thể artifact không đạt hợp đồng chứa migration theo dữ liệu được cho. Kết quả logic nguồn không bao phủ phép biến đổi đóng gói và không làm tệp SQL xuất hiện trong gói.

   | Trạng thái dữ liệu được cung cấp | Kết luận được phép | Vì sao |
   | --- | --- | --- |
   | Thiếu đường dẫn SQL bắt buộc | Không đạt đối chiếu thành phần | Hợp đồng yêu cầu tài nguyên nhưng bản kê đầy đủ không có |
   | Có đường dẫn, chưa có nội dung SQL | Chỉ đạt đối chiếu đường dẫn | Tên tệp không chứng minh nội dung đáp ứng hợp đồng |
   | Có đường dẫn và nội dung phù hợp, chưa thực thi | Đối chiếu tĩnh phù hợp trong phạm vi SQL đã cung cấp | Vẫn chưa có bằng chứng migration áp dụng thành công hoặc tương thích cơ sở dữ liệu thật |

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể thay hoàn toàn nhánh kiểm tra checkout bằng nhánh đối chiếu artifact?
2. `Metadata-Version`, `Version` và `Wheel-Version` có mô tả cùng một phiên bản không?
3. Tại sao tag `py3-none-any` không đủ để bỏ qua `Requires-Python: >=3.12`?
4. Chế độ import test `importlib` của pytest có tự bảo đảm mã ứng dụng đến từ wheel không?
5. Vì sao đường dẫn thư viện chuẩn nằm ngoài thư mục môi trường ứng viên không tự động là dấu hiệu dùng nhầm checkout?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Hai nhánh trả lời hai câu hỏi khác nhau: logic trong bản nguồn và thành phần, khai báo của sản phẩm đóng gói. Đối chiếu tĩnh đủ đường dẫn không phát hiện mọi lỗi thuật toán, cũng như logic nguồn đạt không chứng minh wheel đủ tài nguyên.
2. Không. `Metadata-Version` là phiên bản định dạng core metadata; `Version` là phiên bản distribution; `Wheel-Version` là phiên bản định dạng wheel. Nhầm ba trường sẽ khiến người đọc gán sai ý nghĩa tương thích hoặc danh tính ứng dụng.
3. Tag và điều kiện phiên bản Python là hai lớp khai báo phải đọc cùng nhau. Trong ví dụ, tên wheel không làm Python dưới 3.12 đáp ứng yêu cầu đã khai báo.
4. Không. Chế độ này mô tả cách import test mà không sửa `sys.path`; nguồn ứng dụng vẫn có thể chịu ảnh hưởng từ môi trường, cấu hình hoặc mã hỗ trợ. Vì vậy hồ sơ nguồn gốc mô-đun vẫn cần thiết.
5. Thư viện chuẩn và mã ứng dụng có vai trò khác nhau. Cần xem đường dẫn đó cung cấp thành phần nào; quy tắc buộc mọi đường dẫn nằm trong môi trường sẽ đánh đồng thư viện chuẩn hợp lệ với mã ứng dụng từ checkout.

</details>

## Checklist nghiệm thu

- [ ] Gắn bản kê, metadata, hồ sơ nguồn gốc và kết quả với cùng một nhãn artifact; ghi rõ chỗ chưa có bằng chứng byte.
- [ ] Đối chiếu từng đường dẫn bắt buộc trong hợp đồng, không chỉ tổng số tệp hoặc độ đầy đủ nội bộ của `RECORD`.
- [ ] Tách trạng thái đường dẫn tài nguyên khỏi trạng thái nội dung tài nguyên đã được xác minh.
- [ ] Phân biệt `Metadata-Version`, `Version`, `Wheel-Version`, tag và `Requires-Python` khi ghi nhận khai báo.
- [ ] Đối chiếu tên lệnh, đích entry point và mô-đun được liệt kê; không tự khẳng định hàm đích đã chạy.
- [ ] Ghi nguồn metadata riêng với nguồn từng mô-đun ứng dụng được cung cấp trong hồ sơ.
- [ ] Đánh dấu hồ sơ có nguồn checkout hoặc tham chiếu editable là chưa xác nhận đúng đối tượng; không sửa đường dẫn để hợp thức hóa kết quả.
- [ ] Giới hạn kết luận ở những mô-đun và ca có dữ kiện, không ngoại suy cho toàn ứng dụng hoặc sdist.
- [ ] Giữ các tình huống độc lập; gắn nhãn `PASS` do đề cung cấp là mô phỏng, không phải kiểm thử thật.
- [ ] Tách rõ thiếu thành phần đã biết với thiếu bằng chứng liên kết; không kết luận artifact hỏng chỉ vì đánh giá dùng sai nguồn.
- [ ] Ghi trạng thái chưa cài đặt, chưa thực thi và chưa đánh giá quyền phát hành; không biến biên bản tĩnh thành quyết định triển khai.

## Ghi nhớ

Điểm cốt lõi là giữ đúng đối tượng của mọi khẳng định: nguồn nào, artifact nào, môi trường nào và phạm vi bằng chứng nào. Kết quả xanh chỉ có giá trị cho sản phẩm đóng gói khi chuỗi liên kết ấy rõ ràng; một phép đối chiếu tĩnh vẫn phải được gọi đúng là đối chiếu tĩnh.

## Tài liệu tham khảo

- [PyPA: Binary distribution format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/): tra cấu trúc wheel, các tệp trong `.dist-info` và quy tắc của `WHEEL`, `RECORD`.
- [PyPA: Core metadata specifications](https://packaging.python.org/en/latest/specifications/core-metadata/): tra ý nghĩa `Metadata-Version`, `Requires-Python`, `Requires-Dist` và metadata distribution.
- [PyPA: Entry points specification](https://packaging.python.org/en/latest/specifications/entry-points/): tra cú pháp đích điểm vào và vai trò của nhóm `console_scripts`.
- [PyPA: src layout vs flat layout](https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/): tra khác biệt giữa cây nguồn, bố cục import và cài đặt thông thường.
- [Python 3.12: importlib.metadata](https://docs.python.org/3.12/library/importlib.metadata.html): tra phạm vi metadata distribution và khác biệt với package có thể import.
- [pytest 8.3.x: pytest import mechanisms and sys.path/PYTHONPATH](https://docs.pytest.org/en/8.3.x/explanation/pythonpath.html): tra cơ chế import test và lý do chế độ import không thay thế hồ sơ nguồn mã ứng dụng.
