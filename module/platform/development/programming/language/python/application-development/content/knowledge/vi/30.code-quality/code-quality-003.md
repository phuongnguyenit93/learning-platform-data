# Chạy `ruff format .` và `ruff format --check .` với quy tắc loại trừ mã sinh tự động

> **Trọng tâm bài học:** Thiết lập phạm vi để Ruff định dạng mã tự viết nhưng giữ nguyên đầu ra sinh tự động, rồi dùng `--check` làm cổng kiểm tra không sửa mã nguồn. **Nguyên tắc cốt lõi:** Chỉ kết luận đạt khi cả định dạng lẫn phạm vi tệp đều đúng; mã thoát `0` không chứng minh rằng mã sinh đã được bảo vệ hoặc ứng dụng chạy đúng.

## Mục tiêu học tập

- Chọn đúng giữa lệnh sửa định dạng và lệnh chỉ kiểm tra định dạng.
- Giữ mã sinh tự động ngoài phạm vi đã thỏa thuận mà không vô tình bỏ qua mã tự viết.
- Đọc kết quả bằng cả mã thoát lẫn danh sách tệp thực sự được xét, thay vì chỉ thấy một dòng báo thành công.
- Thiết kế cấu hình phân biệt loại trừ toàn cục với loại trừ riêng cho formatter, kể cả khi truyền trực tiếp tên tệp.
- Kiểm chứng quy trình máy phát triển và CI bằng bảng trạng thái tĩnh, diff dự kiến và tệp đối chứng không đổi.

## Bối cảnh và điều kiện chuẩn bị

Một ứng dụng Python thường có cả mã nhóm tự viết và mã do công cụ tạo ra: phần xử lý lệnh CLI, lớp dịch vụ, tuyến API, tác vụ nền, kiểm thử, cùng các mô-đun client sinh từ mô tả API. Không nên để một lần định dạng làm thay đổi toàn bộ đầu ra của trình sinh mã rồi trộn những thay đổi đó với phần sửa nghiệp vụ.

Bài này xây dựng một quy trình nhỏ: xác định phạm vi sở hữu, ghi chính sách loại trừ vào cấu hình, định dạng mã tự viết ở máy phát triển và dùng chế độ kiểm tra trong CI. Ví dụ chỉ dùng các tệp minh họa do người học tự tạo; không cần kết nối cơ sở dữ liệu, gọi API, khởi động WSGI/ASGI hay chạy mã ứng dụng.

Giả định Ruff đã có trong môi trường công cụ phát triển của dự án. Máy cá nhân, trình soạn thảo và CI cần dùng cùng phiên bản đã khóa trong bộ phụ thuộc phát triển hoặc công cụ quản lý môi trường của nhóm. Không cài một phiên bản tùy ý mới nhất vào giữa lần so sánh kết quả. Định dạng ổn định vẫn có thể thay đổi khi nâng phiên bản Ruff; hãy xem nâng cấp công cụ là một thay đổi có chủ đích, có xem xét diff. [Chính sách phiên bản Ruff](https://docs.astral.sh/ruff/versioning/)

Các lệnh nhận diện công cụ sau dành cho người học khi làm trong môi trường của mình:

```console
ruff --version
ruff format --help
```

Toàn bộ kết quả trong bài là **kết quả kỳ vọng tĩnh**, không phải nhật ký chạy lệnh. Không có kết luận nào rằng ứng dụng hoặc kiểm thử trong ví dụ đã được thực thi.

## Hai lệnh, hai mục đích

Dấu `.` là thư mục làm việc hiện tại. Vì vậy, “chạy ở gốc dự án” là một phần của quy trình, không phải chi tiết có thể bỏ qua.

| Lệnh | Mục đích | Có ghi lại mã nguồn không? | Nơi phù hợp |
| --- | --- | --- | --- |
| `ruff format .` | Đưa các tệp được chọn về định dạng thống nhất | Có, khi cần đổi định dạng | Máy phát triển, trước khi gửi thay đổi |
| `ruff format --check .` | Phát hiện các tệp sẽ cần được định dạng lại | Không ghi mã nguồn | CI hoặc bước tự kiểm tra |

Đây là hành vi được mô tả trong [tài liệu Ruff Formatter](https://docs.astral.sh/ruff/formatter/#ruff-format). “Không ghi mã nguồn” không có nghĩa là không tạo bất kỳ dữ liệu công cụ nào; điều quan trọng ở đây là `--check` không sửa các tệp cần định dạng.

### Đọc mã thoát

Với cách gọi thông thường trong bài, không thêm tùy chọn thay đổi hành vi mã thoát:

| Mã | `ruff format .` | `ruff format --check .` |
| --- | --- | --- |
| `0` | Hoàn thành thành công, kể cả khi đã định dạng tệp | Không có tệp được xét nào cần định dạng lại |
| `1` | Không phải mã báo “đã sửa” của lệnh thông thường | Có ít nhất một tệp cần định dạng lại |
| `2` | Lỗi như cấu hình hoặc tùy chọn không hợp lệ, hoặc lỗi nội bộ | Lỗi công cụ/cấu hình, không phải kết luận định dạng đạt |

Ruff còn có tùy chọn `--exit-non-zero-on-format` cho chế độ ghi; bài này không sử dụng nó. Khi gặp mã khác mong đợi, đọc thông báo lỗi thay vì tự quy về “có khoảng trắng sai”. [Mã thoát chính thức](https://docs.astral.sh/ruff/formatter/#exit-codes)

Một cổng kiểm tra định dạng không chứng minh được tính đúng của thuật toán, truy vấn dữ liệu hay hợp đồng API. Cũng không nên suy ra rằng các import đã được sắp xếp chỉ vì định dạng đã đạt. Trong quy trình ứng dụng, kiểm tra định dạng, lint và kiểm thử là các trách nhiệm riêng.

### Sơ đồ kiểm soát phạm vi

Sơ đồ mô tả quyết định trên các tệp ứng viên; việc nạp cấu hình phải thành công trước khi kết luận về định dạng. Nhánh loại trừ giữ nguyên tệp, còn nhánh tự viết tách rõ chế độ sửa và chế độ kiểm tra.

```mermaid
flowchart TD
    A["Gốc dự án và phiên bản Ruff đã khóa"] --> B["Nạp cấu hình và xác định tệp ứng viên"]
    B --> C{"Tệp thuộc quy tắc loại trừ?"}
    C -->|Có| D["Giữ nguyên tệp sinh; đối chiếu nội dung"]
    C -->|Không| E{"Chế độ được chọn?"}
    E -->|Máy phát triển| F["ruff format .: sửa mã tự viết"]
    F --> G["Xem diff và kiểm tra tệp đối chứng"]
    G --> H["ruff format --check .: không ghi mã nguồn"]
    E -->|CI| H
    H --> I{"Cần định dạng lại?"}
    I -->|Có| J["Mã 1: sửa ở máy phát triển"]
    I -->|Không| K["Mã 0: đạt trong phạm vi đã chọn"]
```

## Thiết kế chính sách loại trừ trước khi sửa tệp

### Phân loại theo cách duy trì, không chỉ theo tên

Câu hỏi quan trọng là: **khi cần thay đổi nội dung, nhóm sửa tệp này hay sửa nguồn đầu vào để sinh lại nó?**

| Nhóm tệp trong ứng dụng | Cách duy trì đề xuất trong tình huống này |
| --- | --- |
| Mã CLI, handler API, lớp truy cập dữ liệu, tác vụ nền tự viết | Định dạng như mã nguồn do nhóm sở hữu |
| Kiểm thử tự viết | Định dạng để dễ đọc và dễ xem xét thay đổi |
| Client được sinh lại hoàn toàn từ schema | Loại trừ nếu nhóm muốn giữ nguyên đầu ra trình sinh |
| Lớp bọc tự viết quanh client đã sinh | Đặt ngoài vùng loại trừ và tiếp tục định dạng |
| Tệp ban đầu do công cụ tạo nhưng từ đó được nhóm sửa tay | Đánh giá như mã tự duy trì; không tự động miễn chỉ vì nguồn gốc ban đầu |

Việc loại trừ trong ví dụ là một **quyết định của dự án**, không phải quy tắc rằng mọi mã sinh đều xấu hoặc luôn phải bỏ qua. Một nhóm khác có thể chuẩn hóa đầu ra ngay trong quy trình sinh mã. Điều cần tránh là hai bước cùng tranh quyền sửa một tệp mà không có quy ước rõ ràng.

### Cấu hình chính: loại trừ chung cho Ruff

Tại gốc thư mục thực hành, dùng `pyproject.toml` như sau:

```toml
[tool.ruff]
line-length = 88
extend-exclude = ["src/demo_app/generated"]
force-exclude = true

[tool.ruff.format]
quote-style = "double"
indent-style = "space"
```

Ý nghĩa các lựa chọn liên quan trực tiếp đến phạm vi:

- `extend-exclude` bổ sung đường dẫn vào tập loại trừ sẵn có, thay vì thay cả tập bằng `exclude`.
- Đặt ở `[tool.ruff]` làm chính sách có tác dụng với cả lint và format.
- `force-exclude = true` giữ hiệu lực loại trừ ngay cả khi một công cụ truyền thẳng tên tệp bị loại trừ cho Ruff.
- Đường dẫn `src/demo_app/generated` khoanh đúng nhánh đầu ra của ví dụ, không miễn toàn bộ `src`.

Đối chiếu các trường này tại [Ruff Settings: extend-exclude](https://docs.astral.sh/ruff/settings/#extend-exclude) và [force-exclude](https://docs.astral.sh/ruff/settings/#force-exclude). Trong dự án đã có `pyproject.toml`, cập nhật bảng hiện có; không chèn thêm một bảng `[tool.ruff]` trùng tên.

Chọn đường dẫn hẹp giúp người xem xét hiểu điều gì được miễn. Chẳng hạn, mẫu tên `generated` còn có thể khớp các thư mục cùng tên ở nhiều nhánh; một mẫu quá rộng có thể che cả mã lớp bọc tự viết. Một dòng chú thích trong tệp rằng “generated” cũng không thay cho quy tắc đường dẫn trong cấu hình.

### Nếu chỉ muốn bỏ qua định dạng, vẫn giữ lint

Không dùng đồng thời hai phương án cho cùng nhánh. Nếu chính sách là “vẫn lint đầu ra nhưng không format”, **thay** cấu hình trên bằng phương án này:

```toml
[tool.ruff]
line-length = 88
force-exclude = true

[tool.ruff.format]
quote-style = "double"
indent-style = "space"
exclude = ["src/demo_app/generated"]
```

Phương án này không còn đưa nhánh đó vào `extend-exclude` toàn cục. `format.exclude` bổ sung loại trừ riêng cho formatter; không đồng nghĩa loại trừ khỏi linter. [Cấu hình loại trừ theo công cụ](https://docs.astral.sh/ruff/configuration/#python-file-discovery)

Trong ca mẫu và các bài thực hành không yêu cầu chuyển chính sách, dùng **cấu hình chính** với `extend-exclude` để không lẫn hai phương án.

### Giữ ngữ cảnh cấu hình đơn giản

Bài thực hành giả định có một cấu hình ở gốc, không có cấu hình Ruff lồng bên trong. Ruff tìm cấu hình gần tệp đang xét; cấu hình con không mặc nhiên cộng dồn mọi thiết lập của cấu hình cha. Vì vậy, khi áp dụng cho một kho lớn, cần xem cấu hình con trước khi kết luận rằng chính sách gốc đang bao phủ mọi tệp. [Cơ chế tìm cấu hình](https://docs.astral.sh/ruff/configuration/#config-file-discovery)

Không dựa riêng vào `.gitignore` để diễn đạt chính sách với mã sinh đã được lưu trong kho. Cấu hình Ruff nên nói rõ ngoại lệ định dạng; người đọc không phải đoán lý do một thư mục không được xét từ nhiều lớp cấu hình không liên quan.

## Sản phẩm mẫu: quy trình định dạng mã tự viết

Đầu vào là một ứng dụng minh họa có hai tệp tự viết và một tệp đối chứng đóng vai mã sinh. Sản phẩm đầu ra gồm cấu hình chính, hai tệp tự viết đã chuẩn hóa, tệp đối chứng giữ nguyên và bảng mã thoát kỳ vọng của chuỗi kiểm tra → sửa → kiểm tra lại. Các phần dưới đây mô tả trọn quy trình bằng dữ liệu ngoại tuyến do bạn sở hữu.

### Bộ tệp thực hành do bạn sở hữu

Chỉ tạo các tệp dưới đây trong một thư mục thực hành riêng mà bạn có quyền sửa. Không chép lệnh định dạng hàng loạt vào một thư mục chưa biết nội dung, không dùng mã khách hàng hoặc mã sản xuất làm dữ liệu thử nghiệm.

```text
ruff-format-lab/
├── pyproject.toml
├── src/
│   └── demo_app/
│       ├── summary.py
│       └── generated/
│           └── api_stub.py
└── tests/
    └── test_summary.py
```

Dùng `pyproject.toml` của **cấu hình chính**. Hai tệp tự viết cố ý có định dạng chưa thống nhất. Tệp trong `generated` cũng cố ý chưa theo định dạng đó để làm dấu đối chứng: nếu nó bị đổi, phạm vi loại trừ chưa đúng.

### Tệp `src/demo_app/summary.py` ban đầu

```python
def build_summary( name,count ):
  return {'name':name,'count':count}
```

### Tệp `tests/test_summary.py` ban đầu

```python
def test_summary_shape( ):
  row={'name':'sample','count':2}
  assert row['count']==2
```

Tên tệp này chỉ minh họa một tệp kiểm thử tự viết cũng cần tuân theo định dạng. Không cần chạy pytest để làm bài, và đoạn kiểm thử đó không được dùng làm bằng chứng rằng hàm `build_summary` đã đúng nghiệp vụ.

### Tệp `src/demo_app/generated/api_stub.py` ban đầu

```python
# Generated fixture for this lesson; keep unchanged.
API_FIELDS={'name':'text','count':'integer'}
```

Đây là dữ liệu Python minh họa tự tạo, không phải SDK tải từ một dịch vụ bên ngoài. Bài không gọi trình sinh mã. Chú thích giúp con người hiểu vai trò tệp; chính cấu hình đường dẫn mới quyết định việc bỏ qua nó.

Trước khi đối chiếu kết quả, bảo đảm trình soạn thảo chưa tự định dạng hai tệp đầu lúc lưu. Nếu đã có tự động định dạng, nội dung đầu vào không còn giống bộ tệp “ban đầu” ở trên, nên lần `--check` đầu có thể không báo như bảng kỳ vọng.

### Quy trình đối chiếu từng bước

Các lệnh sau được viết để người học sử dụng **từ bên trong `ruff-format-lab`**. Chúng không yêu cầu thực thi bất kỳ tệp `.py` nào.

#### Bước 1: kiểm tra mà chưa sửa

```console
ruff format --check .
```

Với đúng bộ tệp ban đầu, kết quả kỳ vọng là mã thoát `1`: `summary.py` và `test_summary.py` cần định dạng. Cả hai vẫn giữ nội dung ban đầu vì đây là chế độ kiểm tra. `api_stub.py` không nằm trong phạm vi xét.

Không dùng số lượng tệp trong một dòng tổng kết làm tiêu chuẩn duy nhất. Hãy xác nhận rằng hai tệp tự viết có mặt trong các thông báo cần định dạng, còn nhánh sinh tự động không bị xử lý. Thứ tự thông báo hoặc cách trình bày đường dẫn có thể khác giữa môi trường; hợp đồng cần giữ là phạm vi và việc có/không sửa mã nguồn.

#### Bước 2: sửa định dạng có chủ đích

```console
ruff format .
```

Kết quả kỳ vọng là mã thoát `0` khi lệnh hoàn tất bình thường. Hai tệp tự viết trở thành:

`src/demo_app/summary.py`:

```python
def build_summary(name, count):
    return {"name": name, "count": count}
```

`tests/test_summary.py`:

```python
def test_summary_shape():
    row = {"name": "sample", "count": 2}
    assert row["count"] == 2
```

`src/demo_app/generated/api_stub.py` phải **giữ nguyên**, bao gồm cả cách viết sát dấu `=` và dấu nháy đơn:

```python
# Generated fixture for this lesson; keep unchanged.
API_FIELDS={'name':'text','count':'integer'}
```

Trong một kho có quản lý phiên bản, xem diff trước khi chấp nhận thay đổi. Với thư mục thực hành chưa được theo dõi, mở lại từng tệp và so sánh trực tiếp với các đoạn trên; một diff rỗng của tệp chưa được theo dõi không phải bằng chứng nó không đổi.

#### Bước 3: kiểm tra lại trạng thái cuối

```console
ruff format --check .
```

Kết quả kỳ vọng là mã thoát `0`, không ghi mã nguồn. Nó thể hiện rằng các tệp **được chọn theo cấu hình này** đã đạt định dạng. Tệp sinh vẫn khác phong cách mà bước kiểm tra vẫn đạt là điều có chủ đích, không phải lỗi của `--check`.

Có thể đọc toàn bộ chuỗi bằng bảng trạng thái sau:

| Thời điểm/lệnh | `summary.py` | `test_summary.py` | `generated/api_stub.py` | Kết luận kỳ vọng |
| --- | --- | --- | --- | --- |
| Trước mọi lệnh | Chưa chuẩn | Chưa chuẩn | Giữ nguyên mẫu đối chứng | Chưa kiểm tra |
| `ruff format --check .` lần đầu | Không đổi | Không đổi | Bị loại trừ | Mã `1` |
| `ruff format .` | Được chuẩn hóa | Được chuẩn hóa | Không đổi | Mã `0` nếu hoàn tất bình thường |
| `ruff format --check .` lần sau | Không đổi | Không đổi | Bị loại trừ | Mã `0` |

Đây là bảng kỳ vọng để tự đối chiếu, không phải bản ghi một lần chạy thực tế.

#### Bước 4: xem lý do cần `force-exclude`

Một trình soạn thảo hoặc hook có thể không truyền dấu `.` mà truyền thẳng tên tệp. Với cấu hình chính vẫn được giữ nguyên, tình huống đó được minh họa bằng:

```console
ruff format src/demo_app/generated/api_stub.py
```

Kỳ vọng: tệp đối chứng vẫn không thay đổi, vì `force-exclude = true` duy trì quy tắc loại trừ ngay cả khi chỉ định trực tiếp. Ruff có thể thông báo rằng không còn tệp phù hợp; điều này không chứng minh tệp đã được định dạng. Nếu bỏ `force-exclude`, truyền thẳng tệp là trường hợp có thể vượt qua loại trừ thông thường. [Quy tắc tệp được truyền trực tiếp](https://docs.astral.sh/ruff/configuration/#python-file-discovery)

Không cần tắt cơ chế bảo vệ rồi cố sửa tệp sinh để hoàn thành bài. Hãy hiểu ranh giới giữa “duyệt thư mục để tìm tệp” và “nhận tệp cụ thể từ công cụ khác”.

### Phân tích thiết kế và trường hợp biên

1. **Tách quyền sở hữu bằng thư mục:** Ngoại lệ chỉ nhắm `src/demo_app/generated`, nên hai tệp tự viết vẫn chịu cùng chuẩn. Nếu có lớp bọc do nhóm duy trì, đặt nó ở nhánh `adapters` bên ngoài vùng sinh; tên gọi “generated” không phải lý do miễn cho mã sửa tay.
2. **Có tệp đối chứng cố ý khác phong cách:** Chỉ nhìn hai tệp đã đẹp chưa chứng minh ngoại lệ hoạt động. Nội dung `api_stub.py` phải khớp bản ban đầu cả sau lệnh duyệt thư mục lẫn khi được truyền trực tiếp; `force-exclude` bảo vệ trường hợp thứ hai.
3. **Tách thay đổi khỏi bằng chứng nghiệm thu:** Lệnh ghi ở máy phát triển tạo ra sản phẩm cuối, còn `--check` xác nhận sản phẩm mà không sửa nó. CI chỉ dùng chế độ sau để tránh kiểm tra nhầm bản làm việc đã được âm thầm sửa.

**Trường hợp biên:** Nếu trình soạn thảo đã tự định dạng hai tệp tự viết trước bước 1, mã `0` có thể đúng nhưng không còn khớp đầu vào “ban đầu” của ca mẫu. Đối chiếu nội dung thực tế, dùng một bản sao thực hành riêng với đúng đầu vào đã nêu nếu muốn phân tích lại chuỗi mã `1 → 0 → 0`; không hoàn nguyên hàng loạt thay đổi trong kho sản xuất chỉ để tái hiện ví dụ.

## Đưa vào quy trình ứng dụng Python

### Máy phát triển: sửa rồi xem thay đổi

Một chu kỳ làm việc gọn là:

1. Sửa mã tự viết và các kiểm thử liên quan.
2. Từ gốc kho, chạy `ruff format .`.
3. Xem thay đổi, đặc biệt chú ý không có đầu ra sinh tự động bị sửa ngoài ý muốn.
4. Chạy `ruff format --check .` để xác nhận bước định dạng đã khép kín.
5. Tiếp tục các bước lint, kiểm thử và đóng gói mà dự án đã quy định.

Khi sửa một dự án cũ có nhiều sai khác định dạng, nên tách lần chuẩn hóa ban đầu khỏi lần đổi hành vi. Người xem xét sẽ dễ phân biệt một thay đổi khoảng trắng với một thay đổi logic xử lý lệnh, API hoặc tác vụ nền.

Đừng dùng format để “chữa” lỗi phụ thuộc hoặc lỗi chạy máy chủ. Định dạng mã không cài driver cơ sở dữ liệu, không cấu hình biến môi trường và không thay cho kiểm thử tích hợp.

### CI: kiểm tra, không âm thầm sửa

Sau khi CI đã khôi phục đúng môi trường công cụ phát triển đã khóa, một bước kiểm tra có thể chỉ gồm:

```sh
ruff --version
ruff format --check .
```

Đặt thư mục làm việc của bước này là gốc kho và để mã thoát thất bại được truyền ra hệ thống CI. Không nối `|| true`, không bật cơ chế bỏ qua lỗi cho cổng định dạng. Máy chủ CI không nên định dạng lại rồi tuyên bố thành công với nội dung chưa có trong thay đổi mà người phát triển gửi lên.

Một lỗi thiết kế dễ gặp là chạy `ruff format .` ngay trước `ruff format --check .` trong cùng công việc CI kiểm định. Bước đầu đã sửa bản làm việc, nên bước sau có thể đạt dù nội dung gửi lên chưa đạt. Nếu cần một bot tạo đề xuất định dạng, hãy coi đó là luồng sửa có diff riêng, không lẫn với cổng kiểm tra không sửa mã nguồn.

### Với mã sinh tự động trong chuỗi đóng gói

Trong ứng dụng có client hoặc mô hình được sinh từ schema, nhóm nên ghi rõ:

- Nguồn đầu vào và công cụ chịu trách nhiệm tạo lại thư mục nào.
- Tệp nào thực sự được sinh lại hoàn toàn, tệp nào là phần tự viết.
- Chính sách là miễn toàn bộ Ruff hay chỉ miễn formatter.
- Ai xem xét việc thay đổi đường dẫn loại trừ khi cấu trúc dự án đổi.

Loại trừ định dạng không miễn trách nhiệm kiểm thử khả năng tích hợp của mã sinh. Ví dụ, một client không được format vẫn phải tương thích với phần gọi API của ứng dụng. Ngược lại, không nên sửa tay từng dòng trong đầu ra chỉ để che sự không thống nhất của quy trình sinh mã: lần sinh lại sau có thể xóa những sửa tay đó.

## Lỗi thường gặp và cách sửa

| Hiện tượng / cách làm sai | Nguyên nhân / hệ quả | Điều cần kiểm tra trước | Cách sửa cụ thể |
| --- | --- | --- | --- |
| `--check` báo cần sửa nhưng mở tệp thấy chưa đổi | Nhầm kiểm tra với sửa tại chỗ; gửi lại tệp chưa chuẩn sẽ tiếp tục làm CI thất bại. | Có đang mong chế độ kiểm tra tự sửa không? | Dùng `ruff format .` ở máy phát triển, sau đó xem lại tệp |
| Lệnh sửa vừa đổi tệp nhưng trả `0` | Nhầm mã thành công với số tệp thay đổi; bỏ xem diff có thể chấp nhận thay đổi ngoài dự kiến. | Có hiểu nhầm `0` là “không có thay đổi” không? | Đọc mã theo từng chế độ, đồng thời xem diff |
| Mã sinh vẫn bị sửa khi công cụ truyền tên tệp | Loại trừ thông thường có thể bị vượt qua khi truyền tệp trực tiếp; đầu ra sinh bị trộn vào diff. | Cấu hình hiệu lực có `force-exclude = true` không? | Thêm hoặc giữ `force-exclude = true` trong `[tool.ruff]` của cấu hình thực sự được áp dụng, không chỉ tệp cấu hình bạn vừa mở |
| Mã tự viết không được kiểm tra | Ngoại lệ quá rộng che mã do nhóm sở hữu; cổng đạt nhưng không bảo vệ phần cần kiểm tra. | Có loại trừ cả `src`, `tests` hoặc nhánh quá rộng không? | Thu hẹp ngoại lệ về đúng thư mục đầu ra |
| Kết quả khác giữa hai máy | Khác phiên bản, thư mục chạy hoặc cấu hình tạo ra phạm vi hay kết quả khác nhau. | Phiên bản, thư mục làm việc và cấu hình có giống nhau không? | Đồng bộ ba yếu tố đó trước khi thay đổi nội dung mã |
| Lỗi phân tích cấu hình | Khóa sai vị trí hoặc bảng TOML trùng làm công cụ không nạp được chính sách; đây không phải lỗi phong cách mã. | Có đặt khóa sai bảng hoặc tạo bảng TOML trùng không? | Sửa cấu hình, đọc lại thông báo, rồi kiểm tra lại |
| `--check` đạt ngay ở thư mục không có mã cần xét | Đầu vào rỗng do sai thư mục hoặc loại trừ hết; thành công không chứng minh tệp mong muốn đã được xét. | Có đang đứng nhầm chỗ hoặc loại trừ hết đầu vào không? | Xác nhận ít nhất một tệp tự viết dự kiến thực sự thuộc phạm vi |

Không chữa một cổng kiểm tra thất bại bằng cách thêm toàn bộ thư mục đang phát triển vào loại trừ. Một ngoại lệ đúng phải giải thích được bằng quyền sở hữu và cách tái tạo tệp, không phải bằng mong muốn làm cho CI xanh.

## Bài thực hành

### Đề bài

Mỗi bài dưới đây là một tình huống độc lập, có thể giải từ dữ liệu tĩnh đã nêu mà không cần hoàn thành bài trước. Trừ khi đề yêu cầu đổi chính sách, giả định đứng tại `ruff-format-lab`, dùng **cấu hình chính**, chỉ có một cấu hình Ruff và không có công cụ tự định dạng khác can thiệp.

1. **Cơ bản:** Bắt đầu từ nội dung ban đầu của ba tệp Python. Dự đoán mã thoát của `ruff format --check .` và cho biết tệp nào thay đổi sau lệnh đó. Đầu ra: một bảng ba hàng ghi đường dẫn, có được xét không và có bị sửa không, kèm mã thoát.
2. **Chuỗi trạng thái:** Trong một bản sao độc lập có đúng ba tệp ban đầu, bắt đầu bằng `ruff format .`, rồi `ruff format --check .`. Nêu nội dung cuối cùng của tệp đối chứng và lý do nó được giữ nguyên. Đầu ra: hai mã thoát theo thứ tự, trạng thái của hai tệp tự viết và toàn văn tệp đối chứng.
3. **Biên quyền sở hữu:** Nhóm chuyển một lớp bọc tự viết vào `src/demo_app/generated/manual_adapter.py`. Đây có phải chỗ đặt phù hợp với chính sách hiện tại không? Đề xuất cách sắp xếp khác mà không bỏ cơ chế bảo vệ tệp sinh. Đầu ra: kết luận về phạm vi của lớp bọc, một đường dẫn thay thế và chính sách cần giữ cho `api_stub.py`.
4. **Thiết kế CI:** Đầu vào gửi lên vẫn chứa hai tệp tự viết ban đầu. CI chạy `ruff format .` rồi `ruff format --check .` và trả thành công. Giải thích vì sao cách đó chưa đảm bảo nội dung gửi lên đã đạt định dạng. Đầu ra: chỉ ra bước làm mất bằng chứng và viết lại bước kiểm định tối thiểu, không bỏ qua mã thoát.
5. **Tổng hợp chính sách:** Nhóm đang dùng cấu hình chính và muốn tiếp tục lint mã sinh nhưng không format nó. Xác định phần cấu hình cần chuyển, không chỉ bổ sung thêm một ngoại lệ trùng lặp. Đầu ra: cấu hình TOML thay thế đầy đủ cho phạm vi ví dụ và hai kết luận riêng về lint, format đối với nhánh `generated`.

Bạn có thể giải bằng cách đọc cấu hình và các trạng thái tĩnh; không cần chạy ứng dụng, kiểm thử hay trình sinh mã.

### Đáp án gợi ý

<details>
<summary>Đáp án 5 bài thực hành</summary>

1. Mã kỳ vọng là `1`; không tệp mã nguồn nào được sửa. Hai tệp tự viết cần định dạng, còn tệp đối chứng không được xét. Bảng đối chiếu:

   | Đường dẫn | Được xét? | Bị sửa? |
   | --- | --- | --- |
   | `src/demo_app/summary.py` | Có | Không |
   | `tests/test_summary.py` | Có | Không |
   | `src/demo_app/generated/api_stub.py` | Không | Không |

   Lý do: `--check` chỉ báo nhu cầu sửa, còn ngoại lệ loại tệp sinh khỏi đầu vào.

2. Sau lệnh sửa và lệnh kiểm tra lại, hai mã kỳ vọng lần lượt là `0`, `0` khi không có lỗi. Hai tệp tự viết có nội dung đã chuẩn hóa như sản phẩm mẫu. `api_stub.py` vẫn chứa `API_FIELDS={'name':'text','count':'integer'}` vì toàn bộ nhánh của nó bị loại trừ và có `force-exclude` hỗ trợ trường hợp truyền tên tệp. Toàn văn tệp đối chứng vẫn là:

   ```python
   # Generated fixture for this lesson; keep unchanged.
   API_FIELDS={'name':'text','count':'integer'}
   ```
3. Không phù hợp. Ngoại lệ theo thư mục sẽ che luôn lớp bọc đó dù nó do nhóm tự viết. Có thể đặt lớp bọc tại `src/demo_app/adapters/manual_adapter.py`, giữ `generated` chỉ cho đầu ra tái tạo được.
4. Bước sửa đã thay đổi bản làm việc trong CI. Bước kiểm tra sau đó xem nội dung đã sửa, không còn phản ánh nguyên trạng nội dung được gửi lên. Cổng kiểm định nên chạy `--check` trên nội dung đầu vào chưa bị tự sửa. Sau bước chuẩn bị môi trường đã khóa và đặt đúng thư mục gốc, bước kiểm định tối thiểu là:

   ```sh
   ruff format --check .
   ```

   CI phải nhận mã thoát của lệnh này; với đầu vào chưa chuẩn đã cho, kết quả kỳ vọng là `1`.
5. Bỏ đường dẫn sinh khỏi `extend-exclude` toàn cục và đưa nó vào `exclude` của `[tool.ruff.format]`, như phương án thay thế đã nêu. Nếu giữ cả hai, loại trừ toàn cục vẫn làm mã sinh bị bỏ qua khi lint. Cấu hình thay thế đầy đủ là:

   ```toml
   [tool.ruff]
   line-length = 88
   force-exclude = true

   [tool.ruff.format]
   quote-style = "double"
   indent-style = "space"
   exclude = ["src/demo_app/generated"]
   ```

   Với các giả định của đề, nhánh `generated` không bị loại khỏi lint bởi chính sách này nhưng vẫn bị formatter bỏ qua.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã thoát `0` của lệnh ghi không đồng nghĩa với “không có tệp thay đổi”?
2. `extend-exclude` ở bảng chung và `format.exclude` khác nhau ở ranh giới trách nhiệm nào?
3. Vì sao một dòng chú thích “generated” trong tệp không bảo vệ nó khỏi formatter?
4. Điều gì có thể xảy ra nếu có cấu hình Ruff con mà người rà soát chỉ đọc cấu hình gốc?
5. Khi nào cần phân biệt “duyệt thư mục” với “nhận thẳng tên tệp”, và `force-exclude` giải quyết điều gì?
6. Vì sao kết quả format đạt chưa đủ để kết luận import đã sắp xếp và ứng dụng đúng nghiệp vụ?

<details>
<summary>Đáp án 6 câu hỏi tự kiểm tra</summary>

1. Mã `0` của `ruff format .` báo hoàn tất thành công, kể cả khi có sửa. Muốn biết tệp nào đổi phải xem diff hoặc so nội dung, không dùng mã thoát thay cho bằng chứng thay đổi.
2. `extend-exclude` trong `[tool.ruff]` thêm ngoại lệ áp dụng cho cả lint và format; `exclude` trong `[tool.ruff.format]` chỉ miễn formatter. Vì vậy cần chọn theo việc nhóm còn muốn lint đầu ra sinh hay không.
3. Đó là thông tin cho người đọc, không phải quy tắc chọn tệp của cấu hình đang dùng. Đường dẫn phải khớp chính sách loại trừ và chính sách ấy phải có hiệu lực khi công cụ gọi Ruff.
4. Một tệp có thể dùng cấu hình gần nó hơn thay vì toàn bộ chính sách mà người rà soát tưởng đã kế thừa từ gốc. Hệ quả là phạm vi hoặc phong cách khác dự kiến; phải kiểm tra cấu hình hiệu lực trước khi sửa ngoại lệ.
5. Hook hoặc trình soạn thảo có thể truyền trực tiếp đường dẫn tệp. Loại trừ thông thường có thể không chặn trường hợp đó; `force-exclude = true` buộc vẫn tôn trọng ngoại lệ, tránh sửa nhầm đầu ra sinh.
6. Formatter xử lý cách trình bày, không thay bước lint sắp xếp import hay kiểm thử hành vi. Bài chỉ đối chiếu dữ liệu tĩnh, nên không có bằng chứng chạy ứng dụng, kiểm thử hoặc tích hợp từ một mã `0` của formatter.

</details>

## Checklist trước khi xuất bản

- [ ] Phiên bản Ruff đã khóa giống nhau giữa máy phát triển, trình soạn thảo và CI.
- [ ] Lệnh dùng dấu `.` được đặt tại đúng gốc thư mục có cấu hình cần xét.
- [ ] Cấu hình TOML chỉ có một bảng cho mỗi tên bảng, khóa loại trừ nằm đúng cấp.
- [ ] Ngoại lệ chỉ nhắm đầu ra tái tạo được, không che toàn bộ `src` hay `tests`.
- [ ] Lớp bọc tự viết nằm ngoài nhánh `generated` và vẫn thuộc phạm vi định dạng.
- [ ] `force-exclude = true` được giữ khi cần bảo vệ cả đường dẫn truyền trực tiếp.
- [ ] Hai tệp tự viết trong ca mẫu khớp nội dung đầu ra chuẩn hóa, không chỉ dựa vào số lượng tệp.
- [ ] Tệp đối chứng khớp nguyên văn đầu vào, kể cả sau tình huống truyền trực tiếp tên tệp.
- [ ] CI chỉ kiểm định bằng `--check`, không sửa trước và không che mã lỗi bằng `|| true`.
- [ ] Khi có cấu hình con, phạm vi hiệu lực của từng nhánh đã được đối chiếu trước khi kết luận đạt.
- [ ] Kết quả trong tài liệu được ghi là kỳ vọng tĩnh; không suy ra lint, kiểm thử hoặc ứng dụng đã chạy.

## Tiêu chí hoàn thành

Bạn đã nắm được bài khi có thể chỉ ra: lệnh nào sửa tệp, lệnh nào chỉ kiểm tra, những đường dẫn nào thực sự được xét, tệp đối chứng nào phải giữ nguyên và tại sao CI cần giữ mã thoát của `--check`. Với cùng công cụ và cấu hình, chuỗi **kiểm tra → định dạng → kiểm tra lại** phải khớp bảng trạng thái; một dấu báo đạt mà không biết phạm vi xét vẫn chưa đủ.

## Tài liệu tham khảo

- [Ruff Formatter](https://docs.astral.sh/ruff/formatter/)
  Tra cách dùng `ruff format`, chế độ `--check`, mã thoát và ranh giới với sắp xếp import.
- [Configuring Ruff](https://docs.astral.sh/ruff/configuration/)
  Tra tìm cấu hình, chọn tệp Python và ngoại lệ khi truyền trực tiếp đường dẫn.
- [Ruff Settings](https://docs.astral.sh/ruff/settings/)
  Tra định nghĩa `extend-exclude`, `force-exclude` và `format.exclude` để đặt đúng cấp chính sách.
- [Ruff Versioning](https://docs.astral.sh/ruff/versioning/)
  Tra ảnh hưởng của nâng phiên bản đến phong cách định dạng và cách quản lý thay đổi công cụ.
