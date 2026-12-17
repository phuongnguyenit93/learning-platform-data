# Thiết kế lệnh, lệnh con, đối số vị trí và tùy chọn

> **Trọng tâm bài học:** Thiết kế cây lệnh, đối số vị trí và tùy chọn thành một hợp đồng CLI có thể khám phá bằng trợ giúp và kiểm chứng bằng kiểm thử. **Nguyên tắc cốt lõi:** Tách phân tích cú pháp khỏi xử lý dữ liệu, đồng thời công bố rõ phạm vi tùy chọn, luồng kết quả và mã thoát để con người lẫn chương trình tự động sử dụng đúng.

## Mục tiêu học tập

- Phân biệt vai trò của lệnh con, đối số vị trí, tùy chọn có giá trị và cờ bật/tắt trong một lời gọi CLI.
- Thiết kế cây lệnh phù hợp với tác vụ và xác định vị trí hợp lệ của tùy chọn chung, tùy chọn riêng.
- Khai báo parser bằng `argparse` với kiểu dữ liệu, giá trị hữu hạn, tùy chọn lặp và handler tương ứng.
- Xử lý đường dẫn có khoảng trắng hoặc bắt đầu bằng dấu gạch ngang mà không làm sai ranh giới token.
- Phân loại lỗi cú pháp, lỗi dữ liệu và kiểm chứng hợp đồng `stdout`, `stderr`, mã thoát.
- Xây dựng ma trận kiểm thử để mở rộng CLI mà không phá lời gọi và schema đầu ra đã công bố.

Một ứng dụng dòng lệnh không chỉ là một hàm Python được gọi từ terminal. Nó có giao diện, người dùng, quy tắc báo lỗi và những chương trình khác có thể phụ thuộc vào đầu ra của nó. Đổi tên một tùy chọn đã được dùng trong lịch chạy tự động cũng có thể gây hỏng hệ thống giống như đổi một trường trong API web.

Trong phạm vi xây dựng và phát hành ứng dụng Python, thiết kế CLI là bước chuyển từ một script cá nhân sang một công cụ có thể cài đặt, kiểm thử, vận hành và tái sử dụng. Bài này tập trung vào cấu trúc lệnh, lệnh con, đối số vị trí và tùy chọn; dùng `argparse` của thư viện chuẩn để hiện thực một giao diện hoàn chỉnh. Phần xử lý nghiệp vụ chỉ đủ để minh họa việc tách giao diện dòng lệnh khỏi logic ứng dụng.

## 1. Xem câu lệnh như một hợp đồng

Một lời gọi CLI thường có dạng:

```text
<tên-chương-trình> [tùy-chọn-chung] <lệnh-con> [đối-số] [tùy-chọn-của-lệnh]
```

Ví dụ:

```bash
csvtool --verbose preview sales.csv --limit 5 --column region --format json
```

Các thành phần có vai trò khác nhau:

| Thành phần | Trong ví dụ | Ý nghĩa |
|---|---|---|
| Tên chương trình | `csvtool` | Công cụ cần thực thi |
| Tùy chọn chung | `--verbose` | Bật thông tin chẩn đoán |
| Lệnh con | `preview` | Chọn hành động |
| Đối số vị trí | `sales.csv` | Tài nguyên chính mà hành động tác động tới |
| Tùy chọn có giá trị | `--limit 5`, `--format json` | Điều chỉnh hành vi |
| Tùy chọn lặp lại | `--column region` | Chọn một cột; có thể lặp để chọn nhiều cột |

Trong tài liệu cú pháp, dấu `[]` thường chỉ phần không bắt buộc, còn dấu `<>` chỉ chỗ phải thay bằng giá trị thật. Người dùng không gõ những dấu này. Dấu ngoặc đó là quy ước trình bày của tài liệu, không phải cú pháp chung mà shell tự hiểu.

Một hợp đồng CLI tốt cần trả lời được:

- Công cụ làm gì, cần những đầu vào nào?
- Một người mới có tìm ra cách dùng bằng `--help` được không?
- Nếu thiếu đầu vào hoặc nhập sai, thông báo có chỉ cách sửa không?
- Dữ liệu kết quả đi đâu, thông tin chẩn đoán đi đâu?
- Chương trình khác nhận biết thành công và thất bại thế nào?
- Có thể thêm chức năng mà không làm thay đổi ý nghĩa lệnh cũ không?

Không nhất thiết mọi script đều phải có nhiều lệnh con. Giao diện nên phản ánh công việc cần làm, không phản ánh số lượng file Python trong dự án.

## 2. Từ tác vụ của người dùng đến cây lệnh

### 2.1. Một hành động: bắt đầu phẳng

Nếu công cụ chỉ đếm bản ghi CSV, giao diện sau là đủ:

```text
csvcount SOURCE [--encoding ENCODING]
```

Không cần thêm `csvcount csv count SOURCE` chỉ để tạo cảm giác “có kiến trúc”. Cấu trúc lồng quá sâu làm câu lệnh dài, khó nhớ và tăng số trang trợ giúp cần đọc.

### 2.2. Nhiều hành động cùng cấp: dùng lệnh con

Khi cùng một công cụ có nhiều hành động, dùng động từ rõ nghĩa:

```text
csvtool inspect SOURCE
csvtool preview SOURCE
```

- `inspect` đọc toàn bộ tệp để báo tên cột và số bản ghi.
- `preview` đọc một số bản ghi đầu để người dùng xem nhanh.

Lệnh con giúp tách tập tùy chọn. `--limit` có ý nghĩa với `preview`, nhưng không cần xuất hiện trong `inspect`. So sánh với thiết kế sau:

```text
csvtool --inspect SOURCE
csvtool --preview SOURCE --limit 5
```

Hai cờ hành động này dễ tạo ra trạng thái vô nghĩa như `--inspect --preview`. Lệnh con biểu diễn trực tiếp việc chỉ chọn một hành động.

### 2.3. Có nhiều nhóm nghiệp vụ: thêm một tầng danh từ

Một công cụ triển khai ứng dụng có thể cần cấu trúc:

```text
appctl project create NAME
appctl project list
appctl release build PROJECT
appctl release deploy RELEASE_ID
```

Ở đây `project` và `release` là nhóm tài nguyên, còn `create`, `build`, `deploy` là hành động. Quy tắc danh từ–động từ hữu ích khi thật sự có nhiều nhóm tài nguyên. Với `csvtool`, thêm nhóm `file` trước mọi hành động chưa đem lại lợi ích đủ lớn.

Trong `argparse`, mỗi tầng lệnh con là một lần `add_subparsers()`. Có thể lồng các parser, nhưng nên vẽ cây lệnh trước khi viết code để tránh những nhánh không nhất quán.

### 2.4. Đặt tên để người dùng đoán đúng

Ưu tiên tên ngắn nhưng rõ nghĩa: `inspect`, `preview`, `build`, `list`. Với tên nhiều từ, có thể dùng dạng `dry-run`, `output-dir`, `log-level` cho tùy chọn dài.

Tránh:

- Tên mơ hồ như `run2`, `process`, `do-stuff` nếu không có ngữ cảnh bổ sung.
- Hai từ gần nghĩa nhưng hành vi khác nhau mà không giải thích, chẳng hạn `remove` và `delete`.
- Dùng cùng `-f` cho `--format` ở một nhánh và `--force` ở nhánh khác.
- Tạo quá nhiều bí danh ngay từ đầu. Một khi người dùng đã sử dụng chúng trong script, các bí danh cũng trở thành phần phải duy trì.

## 3. Đối số vị trí: dành cho đầu vào cốt lõi

Đối số vị trí được nhận diện theo thứ tự, không theo tên:

```bash
csvtool inspect sales.csv
```

`SOURCE` là bắt buộc và xuất hiện ở cùng một vị trí trên cả hai lệnh. Đây là lựa chọn tốt vì người đọc có thể đoán được “kiểm tra tệp nào”.

### 3.1. Khi nào nên dùng đối số vị trí?

Dùng khi đầu vào:

- Là đối tượng chính của hành động.
- Gần như luôn cần có.
- Có thứ tự tự nhiên và ít gây nhầm.

Ví dụ `copy SOURCE DESTINATION` có quy ước nguồn trước, đích sau. Tuy nhiên, một lệnh có quá nhiều vị trí như sau khó đọc:

```text
report SOURCE DESTINATION FORMAT ENCODING LIMIT
```

Thiết kế rõ hơn là:

```text
report SOURCE --output DESTINATION --format FORMAT --encoding ENCODING --limit LIMIT
```

Giá trị bắt buộc không đồng nghĩa với việc nhất thiết phải là đối số vị trí. Với đầu vào dễ nhầm hoặc tên gọi quan trọng, tùy chọn bắt buộc như `--project PROJECT` vẫn có thể hợp lý. Tuy nhiên, nên dùng tùy chọn bắt buộc có chủ đích, không biến mọi giá trị thành một cờ bắt buộc dài dòng.

### 3.2. Số lượng giá trị

`argparse` dùng `nargs` để mô tả số lượng:

| Khai báo | Số giá trị | Ví dụ tình huống |
|---|---:|---|
| Không ghi `nargs` | Đúng một | Một tệp nguồn |
| `nargs="?"` | Không hoặc một | Đường dẫn mặc định nếu được thiết kế rõ |
| `nargs="+"` | Một hoặc nhiều | Danh sách tệp bắt buộc có ít nhất một tệp |
| `nargs="*"` | Không hoặc nhiều | Danh sách có thể rỗng |
| `nargs=2` | Đúng hai | Cặp tọa độ hoặc cặp giá trị có thứ tự rõ |

Không nên đặt liên tiếp nhiều nhóm vị trí có độ dài biến thiên. Ví dụ `SOURCES... TARGETS...` không thể hiện được ranh giới ý nghĩa giữa hai nhóm. Nên chuyển một nhóm sang tùy chọn lặp lại hoặc tách thành lệnh khác.

### 3.3. Giá trị mặc định không được che giấu hành động nguy hiểm

Một lệnh đọc dữ liệu có thể mặc định xem 5 dòng. Một lệnh xóa dữ liệu không nên mặc định ngầm “toàn bộ dự án hiện tại” chỉ vì người dùng thiếu đối số. Với hành động thay đổi trạng thái, hãy làm rõ phạm vi trước khi thực hiện. Thiết kế cú pháp là tuyến phòng vệ đầu tiên, nhưng không thay thế việc kiểm tra quyền và điều kiện nghiệp vụ.

## 4. Tùy chọn và cờ: điều chỉnh cách thực hiện

### 4.1. Tùy chọn có giá trị

```bash
csvtool preview sales.csv --limit 10
csvtool preview sales.csv --format json
```

Tên dài là giao diện chính vì tự mô tả tốt. Tên ngắn chỉ dành cho tùy chọn dùng thường xuyên:

```text
-n, --limit
-h, --help
```

Thông thường, `argparse` chấp nhận cả hai dạng:

```bash
csvtool preview sales.csv --limit 10
csvtool preview sales.csv --limit=10
```

Tên dùng dấu gạch nối được ánh xạ sang thuộc tính có dấu gạch dưới. Chẳng hạn `--log-level` thường được đọc trong Python bằng `args.log_level`.

### 4.2. Cờ bật/tắt không nhận chuỗi `true` hoặc `false`

Một cờ bật có thể dùng:

```python
parser.add_argument("--verbose", action="store_true")
```

Khi không có cờ, giá trị là `False`; khi có, giá trị là `True`.

Không dùng `type=bool` để phân tích chuỗi boolean. Trong Python, `bool("false")` vẫn là `True` vì đó là một chuỗi không rỗng. Nếu cần hai trạng thái thể hiện bằng cú pháp đối xứng, có thể thiết kế cặp `--color` và `--no-color`. Khi dùng `BooleanOptionalAction`, cần bảo đảm phiên bản Python tối thiểu của ứng dụng hỗ trợ nó.

Cờ đếm như `-v`, `-vv` phù hợp khi có nhiều mức chẩn đoán. Nếu ứng dụng chỉ có hai mức, một cờ `--verbose` đơn giản dễ giải thích hơn.

### 4.3. Giá trị hữu hạn: dùng `choices`

```python
parser.add_argument("--format", choices=("text", "json"), default="text")
```

`choices` vừa kiểm tra đầu vào vừa xuất hiện trong trợ giúp. Không nên để `--format yaml` được chấp nhận rồi âm thầm xuất JSON. Đầu vào không được hỗ trợ phải bị từ chối rõ ràng.

### 4.4. Giá trị lặp: tránh tự phát minh bộ phân tách

Giao diện của bài này dùng:

```bash
csvtool preview sales.csv --column region --column amount
```

Khai báo tương ứng:

```python
parser.add_argument("--column", action="append", metavar="NAME")
```

Thứ tự cột người dùng chọn được giữ lại. Cách này không cần tự tách chuỗi bằng dấu phẩy, nên tên cột có dấu phẩy không tạo thêm một lớp cú pháp đặc biệt.

Nếu dùng `nargs="+"` cho một tùy chọn, parser có thể tiếp tục lấy nhiều token làm giá trị của tùy chọn đó. Cần thiết kế và kiểm thử ranh giới với các đối số vị trí. Tùy chọn lặp mỗi lần nhận một giá trị thường dễ dùng trong script hơn.

### 4.5. Nhóm loại trừ lẫn nhau

Hai chế độ không thể cùng tồn tại nên được diễn đạt bằng nhóm loại trừ:

```python
mode = parser.add_mutually_exclusive_group()
mode.add_argument("--quiet", action="store_true")
mode.add_argument("--verbose", action="store_true")
```

Với thiết kế này, cả hai đều vắng mặt vẫn hợp lệ. Chỉ dùng `required=True` cho nhóm nếu người dùng bắt buộc phải chọn đúng một chế độ. Không đặt hai tùy chọn vào nhóm loại trừ chỉ vì chúng có liên quan; `--encoding` và `--delimiter` liên quan tới việc đọc CSV nhưng hoàn toàn có thể dùng cùng nhau.

## 5. Tùy chọn chung, tùy chọn của lệnh và vị trí xuất hiện

Trong bài này:

- `--verbose`, `--version` thuộc parser gốc.
- `--encoding`, `--delimiter`, `--format` thuộc từng lệnh con.
- `--limit`, `--column` chỉ thuộc `preview`.

Vì vậy, cú pháp được hỗ trợ là:

```bash
csvtool --verbose preview sales.csv --limit 3
```

Không giả định dòng sau cũng chạy được:

```text
csvtool preview sales.csv --verbose
```

Với cách khai báo trong ví dụ hoàn chỉnh bên dưới, `--verbose` chỉ được nhận ở parser gốc, trước tên lệnh con. Đây là một quyết định giao diện cần được thể hiện trong trợ giúp và ví dụ.

Có thể chủ động hỗ trợ tùy chọn chung ở nhiều vị trí, nhưng việc khai báo trùng trên parser gốc và parser con cần xử lý giá trị mặc định cẩn thận để tránh ghi đè giá trị đã đọc. Không nên thêm khả năng này một cách tình cờ. Tương tự, không dùng `parse_known_args()` để âm thầm bỏ qua tùy chọn sai tên trong một CLI thông thường; chỉ dùng khi thật sự cần chuyển tiếp phần còn lại cho một công cụ khác.

Đặt `allow_abbrev=False` giúp tránh phụ thuộc vào tên viết tắt chưa được công bố. Nếu cho phép `--enc` tự khớp với `--encoding`, một tùy chọn mới có cùng tiền tố trong tương lai có thể làm script cũ trở nên mơ hồ. Cần đặt cấu hình này trên cả parser gốc lẫn các parser con mà mình tạo.

## 6. Shell đã xử lý câu lệnh trước khi Python nhận được

### 6.1. Khoảng trắng và dấu nháy

Với shell tương thích POSIX, ví dụ:

```bash
csvtool preview 'sales 2025.csv' --column 'gross amount'
```

Python nhận các giá trị `sales 2025.csv` và `gross amount`, không nhận các dấu nháy bao quanh. Cú pháp nháy và mở rộng biến có khác biệt giữa các shell; tài liệu cần nói rõ ví dụ thuộc môi trường nào.

`argparse` không tự thực hiện mở rộng mẫu tên tệp. Với `*.csv`, shell có thể mở rộng thành nhiều đường dẫn trước khi chương trình chạy. Nếu lệnh chỉ nhận một `SOURCE`, việc mở rộng thành nhiều tệp sẽ gây lỗi đối số thừa. Dấu nháy có thể giữ lại mẫu, nhưng ứng dụng chỉ xử lý nó như mẫu khi đã chủ động hỗ trợ việc đó.

### 6.2. Tên tệp bắt đầu bằng dấu gạch ngang

Dấu `--` kết thúc phần tùy chọn của parser đang xử lý:

```bash
csvtool inspect -- -sales.csv
```

Lệnh này coi `-sales.csv` là đường dẫn thay vì một tùy chọn. Khi cần cả tùy chọn và đường dẫn kiểu đó, đặt tùy chọn trước dấu kết thúc:

```bash
csvtool preview --limit 2 -- -sales.csv
```

Một cách khác là dùng đường dẫn `./-sales.csv`. Với giá trị của tùy chọn bắt đầu bằng dấu gạch ngang, dạng gắn bằng `=` thường giúp phân biệt rõ, ví dụ `--column=-code`.

### 6.3. Khi gọi từ Python, truyền danh sách token

```python
import subprocess

result = subprocess.run(
    ["csvtool", "preview", "sales 2025.csv", "--limit", "2"],
    capture_output=True,
    text=True,
    check=False,
)
```

Mỗi phần tử là một token; không thêm dấu nháy thủ công quanh đường dẫn. Cách gọi này không cần `shell=True`, tránh để shell diễn giải ký tự đặc biệt trong đầu vào. Nếu đóng gói dưới dạng module thay vì cài entry point, có thể gọi bằng `sys.executable` và `-m` với tên module tương ứng.

## 7. Phân tích cú pháp không phải toàn bộ việc kiểm tra đầu vào

Nên tách kiểm tra thành các lớp:

| Lớp | Ví dụ | Vị trí phù hợp |
|---|---|---|
| Cú pháp | Thiếu lệnh con, tùy chọn lạ | Parser |
| Kiểu và miền đơn giản | `--limit` phải là số nguyên dương | Hàm `type` của `argparse` |
| Ràng buộc giữa tùy chọn | Không cho `--quiet` cùng `--verbose` | Nhóm parser hoặc kiểm tra sau parse |
| Tài nguyên và dữ liệu | Không mở được tệp, cột không tồn tại | Handler hoặc lớp nghiệp vụ |
| Quyền và quy tắc nghiệp vụ | Không được triển khai bản phát hành này | Lớp dịch vụ ứng dụng |

Ví dụ kiểu dữ liệu riêng:

```python
import argparse


def positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("phải là số nguyên") from None
    if number < 1:
        raise argparse.ArgumentTypeError("phải lớn hơn hoặc bằng 1")
    return number
```

Dùng `type=Path` chỉ chuyển chuỗi thành đối tượng đường dẫn, không khẳng định tệp tồn tại hay có quyền đọc. Trong ứng dụng đọc tệp, mở tệp trong handler thường giúp kiểm soát vòng đời tài nguyên tốt hơn việc mở ngay trong lúc parse.

Ngay cả khi đã kiểm tra `path.exists()`, tệp vẫn có thể bị xóa trước khi mở. Vì thế vẫn phải xử lý lỗi tại thao tác mở thực tế. Các lỗi dự kiến cần thông báo có ngữ cảnh; không nên bắt mọi `Exception` rồi giả vờ đó đều là lỗi người dùng.

Sơ đồ dưới đây mô tả luồng xử lý của `csvtool`. Nhánh lỗi cú pháp kết thúc trước khi mở tệp; nhánh lỗi tài nguyên hoặc dữ liệu chỉ có thể được đánh giá sau khi chọn handler.

```mermaid
flowchart TD
    A["Shell tạo danh sách token"] --> B["argparse phân tích cú pháp"]
    B --> C{"Yêu cầu trợ giúp hoặc phiên bản?"}
    C -->|Có| D["In trợ giúp hoặc phiên bản, mã 0"]
    C -->|Không| E{"Cú pháp và miền giá trị hợp lệ?"}
    E -->|Không| F["Usage và lỗi vào stderr, mã 2"]
    E -->|Có| G["Chọn handler theo lệnh con"]
    G --> H["Mở tệp và kiểm tra dữ liệu trong phạm vi lệnh"]
    H --> I{"Đọc và kiểm tra thành công?"}
    I -->|Không| J["Lỗi dự kiến vào stderr, mã 1"]
    I -->|Có| K["Xuất kết quả vào stdout, mã 0"]
```

Sơ đồ thể hiện các kết quả chính, không thay thế cách `argparse` xử lý từng token: tùy chọn sai xuất hiện trước `--help` vẫn có thể gây lỗi trước khi parser gặp yêu cầu trợ giúp. Nhánh ngắt bàn phím trong handler được xử lý riêng với mã `130` như phần hiện thực.

## 8. Thiết kế đầu ra và mã thoát cùng lúc với cú pháp

CLI thường có hai nhóm người dùng: người đọc terminal và chương trình tự động gọi nó.

### 8.1. Hai luồng đầu ra

- `stdout`: dữ liệu kết quả chính.
- `stderr`: thông báo lỗi và thông tin chẩn đoán.

Nếu `--format json` được công bố, `stdout` phải là JSON hợp lệ, không thêm dòng “Đang xử lý…” trước đối tượng JSON. Log có thể đi vào `stderr` mà không phá dữ liệu chính.

```bash
csvtool --verbose inspect sales.csv --format json > summary.json 2> diagnostic.log
```

Trong shell tương thích POSIX, câu lệnh trên tách kết quả và chẩn đoán ra hai tệp. Shell có thể tạo hoặc làm rỗng tệp chuyển hướng trước khi ứng dụng chạy, nên người dùng vẫn phải chọn đích cẩn thận. Không chuyển hướng kết quả vào chính tệp nguồn đang đọc.

### 8.2. Quy ước mã thoát của ví dụ

| Mã | Ý nghĩa trong `csvtool` |
|---:|---|
| `0` | Thành công; cũng dùng khi in trợ giúp hoặc phiên bản |
| `1` | Lỗi khi đọc tài nguyên hoặc xử lý dữ liệu đầu vào |
| `2` | Lỗi sử dụng dòng lệnh do `argparse` phát hiện |
| `130` | Người dùng ngắt bằng bàn phím trong ví dụ triển khai |

Ngoài các quy ước thông dụng, ý nghĩa mã thoát là hợp đồng do từng ứng dụng công bố. Không trả `0` sau khi đã báo lỗi. Một kết quả tìm kiếm rỗng không tự động có nghĩa là thất bại; hãy quyết định theo mục tiêu của lệnh và ghi rõ trong tài liệu.

`argparse` mặc định tự in lỗi cú pháp vào `stderr`, in usage và kết thúc với mã `2`. Nếu gọi `parser.error()` cho lỗi kiểm tra sau parse thì cũng nhận hành vi đó. Với lỗi I/O trong ví dụ, chương trình tự báo lỗi ngắn gọn và trả `1`.

### 8.3. Đầu ra dành cho máy cần ổn định

Đầu ra dễ đọc có thể thay đổi cách căn lề hoặc nhãn tiếng Việt. JSON nên có cấu trúc và kiểu dữ liệu ổn định: `rows` là danh sách ở lệnh `preview`, còn `row_count` là số nguyên ở `inspect`. Nếu thay đổi schema đã công bố, cần đánh giá tác động giống như thay đổi API.

Không yêu cầu người dùng phải phân tích một bảng được căn bằng dấu cách để lấy dữ liệu quan trọng. Tùy chọn định dạng có chủ đích tốt hơn việc tự đổi cấu trúc dữ liệu theo việc có nối pipe hay không.

## 9. Ví dụ hoàn chỉnh: hiện thực CLI bằng `argparse`

### 9.1. Hợp đồng của công cụ minh họa

Bối cảnh: nhóm vận hành nhận một tệp doanh thu `sales.csv` và cần vừa kiểm tra tổng số bản ghi, vừa chọn một số cột để xem nhanh trong lịch chạy tự động. Đầu vào mẫu có hai cột `region,amount` và ba bản ghi ở mục 9.4; đầu ra cần có JSON ổn định, không lẫn log. Sản phẩm hoàn chỉnh là tệp `csvtool.py` dưới đây, có hai lệnh con, trợ giúp, kiểm tra đầu vào và chuyển lỗi thành mã thoát.

Ví dụ sau dùng Python 3.10 trở lên và chỉ dùng thư viện chuẩn. Lưu mã thành `csvtool.py`, gọi bằng `python csvtool.py ...` trong môi trường Python của dự án. Tên `csvtool` trong các ví dụ rút gọn là tên giao diện dự kiến khi công cụ được đóng gói thành một lệnh cài đặt được.

Hai hành động:

```text
csvtool [--verbose] inspect SOURCE [--encoding ENCODING] [--delimiter CHAR] [--format {text,json}]
csvtool [--verbose] preview SOURCE [-n LIMIT] [--column NAME ...] [--encoding ENCODING] [--delimiter CHAR] [--format {text,json}]
```

Quy ước của ví dụ:

- Tệp CSV phải có hàng tiêu đề, tên cột không rỗng và không trùng nhau.
- Tên cột được so khớp chính xác, có phân biệt chữ hoa và chữ thường.
- Giá trị trong ô được giữ dưới dạng chuỗi; công cụ không suy luận kiểu số hay ngày.
- `inspect` kiểm tra toàn bộ các bản ghi mà nó đọc.
- `preview` chỉ đọc tối đa `LIMIT` bản ghi đầu, không xác nhận phần còn lại của tệp hợp lệ.
- Định dạng `text` của `preview` là dữ liệu phân tách bằng tab, có hàng tiêu đề; không phải bảng căn lề theo độ rộng terminal.
- Chưa hỗ trợ `-` để đọc từ stdin. Chuỗi `-` chỉ là một đường dẫn theo đúng những gì code hiện thực.

### 9.2. Mã nguồn

```python
import argparse
import csv
import json
import logging
import sys
from itertools import islice
from pathlib import Path


LOGGER = logging.getLogger("csvtool")
VERSION = "0.1.0"


class DataError(Exception):
    """Dữ liệu đọc được nhưng không đáp ứng hợp đồng của công cụ."""


def positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("phải là số nguyên") from None
    if number < 1:
        raise argparse.ArgumentTypeError("phải lớn hơn hoặc bằng 1")
    return number


def delimiter_char(value: str) -> str:
    if len(value) != 1 or value in "\r\n\0":
        raise argparse.ArgumentTypeError(
            "phải là một ký tự, không phải ký tự xuống dòng hoặc NUL"
        )
    return value


def add_csv_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("source", type=Path, metavar="SOURCE", help="tệp CSV nguồn")
    parser.add_argument(
        "--encoding", default="utf-8", metavar="ENCODING",
        help="bảng mã của tệp nguồn (mặc định: utf-8)",
    )
    parser.add_argument(
        "--delimiter", type=delimiter_char, default=",", metavar="CHAR",
        help="ký tự phân tách trường (mặc định: dấu phẩy)",
    )
    parser.add_argument(
        "--format", choices=("text", "json"), default="text",
        help="định dạng kết quả (mặc định: text)",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="csvtool",
        description="Kiểm tra và xem nhanh tệp CSV có hàng tiêu đề.",
        epilog="Tùy chọn chung như --verbose phải đứng trước lệnh con.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {VERSION}"
    )
    parser.add_argument(
        "--verbose", action="store_true", help="ghi thông tin chẩn đoán vào stderr"
    )
    commands = parser.add_subparsers(dest="command", required=True)

    inspect_parser = commands.add_parser(
        "inspect", help="đếm bản ghi và liệt kê cột", allow_abbrev=False
    )
    add_csv_options(inspect_parser)
    inspect_parser.set_defaults(handler=inspect_command)

    preview_parser = commands.add_parser(
        "preview", help="xem các bản ghi đầu", allow_abbrev=False
    )
    add_csv_options(preview_parser)
    preview_parser.add_argument(
        "-n", "--limit", type=positive_int, default=5, metavar="N",
        help="số bản ghi tối đa cần xem (mặc định: 5)",
    )
    preview_parser.add_argument(
        "--column", action="append", metavar="NAME",
        help="chọn một cột; lặp tùy chọn để chọn nhiều cột theo thứ tự",
    )
    preview_parser.set_defaults(handler=preview_command)
    return parser


def read_header(reader) -> list[str]:
    try:
        fields = next(reader)
    except StopIteration:
        raise DataError("tệp trống, cần một hàng tiêu đề") from None
    if not fields or any(not name.strip() for name in fields):
        raise DataError("tên cột không được rỗng")
    if len(fields) != len(set(fields)):
        raise DataError("hàng tiêu đề có tên cột trùng nhau")
    return fields


def valid_rows(reader, width: int):
    for row in reader:
        if len(row) != width:
            raise DataError(
                f"số trường không khớp tiêu đề gần dòng {reader.line_num}"
            )
        yield row


def inspect_command(args: argparse.Namespace) -> int:
    LOGGER.info("Đọc toàn bộ tệp: %s", args.source)
    with args.source.open("r", encoding=args.encoding, newline="") as stream:
        reader = csv.reader(stream, delimiter=args.delimiter, strict=True)
        fields = read_header(reader)
        count = sum(1 for _ in valid_rows(reader, len(fields)))
    if args.format == "json":
        print(json.dumps({"columns": fields, "row_count": count}, ensure_ascii=False))
    else:
        print("Các cột: " + ", ".join(fields))
        print(f"Số bản ghi: {count}")
    return 0


def preview_command(args: argparse.Namespace) -> int:
    LOGGER.info("Đọc tối đa %s bản ghi từ: %s", args.limit, args.source)
    with args.source.open("r", encoding=args.encoding, newline="") as stream:
        reader = csv.reader(stream, delimiter=args.delimiter, strict=True)
        fields = read_header(reader)
        selected = args.column if args.column is not None else fields
        missing = [name for name in selected if name not in fields]
        if missing:
            raise DataError("không tìm thấy cột: " + ", ".join(missing))
        if len(selected) != len(set(selected)):
            raise DataError("không chọn lặp cùng một cột")
        indexes = [fields.index(name) for name in selected]
        rows = [
            {name: row[index] for name, index in zip(selected, indexes)}
            for row in islice(valid_rows(reader, len(fields)), args.limit)
        ]
    if args.format == "json":
        print(json.dumps({"columns": selected, "rows": rows}, ensure_ascii=False))
    else:
        writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
        writer.writerow(selected)
        writer.writerows([row[name] for name in selected] for row in rows)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s: %(message)s",
    )
    try:
        return args.handler(args)
    except (OSError, UnicodeError, LookupError, csv.Error, DataError) as exc:
        print(f"csvtool: lỗi: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("csvtool: đã hủy theo yêu cầu người dùng", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
```

### 9.3. Đọc kiến trúc của ví dụ

`build_parser()` chỉ mô tả giao diện, không mở tệp hay gọi dịch vụ. `set_defaults(handler=...)` gắn mỗi lệnh với hàm thực hiện tương ứng. Khi chương trình chạy tới `build_parser()` trong `main()`, các hàm handler đã được định nghĩa xong.

`main(argv)` cho phép truyền danh sách token trong kiểm thử, không bắt buộc sửa `sys.argv`. Với `argv=None`, `argparse` sử dụng đầu vào dòng lệnh thực tế. Hàm trả mã thoát; chỉ điểm vào chương trình mới chuyển nó thành `SystemExit`.

Các tùy chọn đọc CSV được thêm vào từng parser con bằng `add_csv_options()`. Đó là cách tái sử dụng phần khai báo, không biến chúng thành tùy chọn gốc. `--encoding` vì thế nằm sau `inspect` hoặc `preview`.

`read_header()` và `valid_rows()` không biết về cú pháp dòng lệnh. Nếu sau này ứng dụng có API web hoặc tác vụ nền đọc CSV, có thể chuyển các hàm này sang module nghiệp vụ để tái sử dụng. Handler CLI vẫn chịu trách nhiệm ánh xạ đối số, chọn định dạng xuất và chuyển lỗi dự kiến thành kết quả phù hợp với terminal.

`inspect` đếm bằng iterator, không nạp toàn bộ tệp vào bộ nhớ. `preview` chỉ giữ số bản ghi được yêu cầu. Với giới hạn rất lớn, bộ nhớ vẫn có thể tăng đáng kể; nếu mở rộng công cụ để xuất dữ liệu lớn, nên thiết kế định dạng xuất theo luồng, chẳng hạn JSON Lines, thay vì âm thầm thay đổi định dạng JSON hiện tại.

Lệnh này chỉ đọc dữ liệu nên không có tùy chọn `--force`, `--yes` hoặc `--dry-run`. Thêm các cờ không có hành vi thực tế sẽ làm trợ giúp dài hơn mà không tăng khả năng kiểm soát.

### 9.4. Dữ liệu và lời gọi mẫu

Giả sử `sales.csv` có nội dung:

```csv
region,amount
north,120
south,95
north,80
```

Xem trợ giúp ở cả hai cấp:

```bash
python csvtool.py --help
python csvtool.py preview --help
```

Kiểm tra tệp:

```bash
python csvtool.py inspect sales.csv --format json
```

Kết quả mong đợi trên `stdout`:

```json
{"columns": ["region", "amount"], "row_count": 3}
```

Xem hai giá trị đầu của một cột:

```bash
python csvtool.py preview sales.csv -n 2 --column region --format json
```

Kết quả mong đợi:

```json
{"columns": ["region"], "rows": [{"region": "north"}, {"region": "south"}]}
```

Số tiền vẫn là chuỗi nếu được chọn. Đếm số dòng vật lý của tệp bằng cách tách `\n` không thay thế được việc đếm bản ghi CSV, vì một ô được đặt trong dấu nháy có thể chứa ký tự xuống dòng.

Một số lời gọi không hợp lệ:

```bash
python csvtool.py
python csvtool.py preview sales.csv --limit 0
python csvtool.py preview sales.csv --format yaml
python csvtool.py preview sales.csv --lim 2
```

Các lệnh trên bị parser từ chối với mã `2`. Dòng cuối không được tự khớp sang `--limit`, vì đã tắt viết tắt tự động. Nội dung lỗi và usage cụ thể có thể khác đôi chút theo phiên bản Python, nên kiểm thử nên tập trung vào ý nghĩa thay vì chép nguyên mọi dấu cách.

Còn lệnh sau đúng cú pháp nhưng không thỏa dữ liệu:

```bash
python csvtool.py preview sales.csv --column unknown
```

Nó báo không tìm thấy cột vào `stderr` và trả `1`. Đầu vào được parse thành công không có nghĩa là thao tác nghiệp vụ sẽ thành công.

### 9.5. Các quyết định thiết kế và trường hợp biên

1. **Hai lệnh thay vì hai cờ hành động:** `inspect` và `preview` chọn đúng một handler, nên không tạo ra tổ hợp mâu thuẫn như vừa đếm toàn bộ vừa giới hạn xem trước. Phạm vi đọc của mỗi lệnh được công bố riêng.
2. **Tái sử dụng khai báo, không nhập nhằng phạm vi:** `add_csv_options()` giúp hai lệnh dùng cùng tên và mặc định; `--verbose` vẫn ở parser gốc. Nhờ vậy trợ giúp và kiểm thử có thể xác định chính xác tùy chọn nào đứng ở đâu.
3. **Xuất sau khi đọc xong phần cần kiểm tra:** handler không in kết quả trước khi đọc thành công phạm vi của mình. Lỗi cột thiếu hoặc hàng sai chiều rộng vì thế không để lại một đối tượng JSON dở dang trên `stdout`.
4. **Giữ kiểu chuỗi và thứ tự cột:** không tự ép `amount` thành số; `--column` lặp giữ thứ tự do người dùng chọn. Việc chuyển kiểu nghiệp vụ, nếu cần, phải có quy tắc và kiểm thử riêng.

Để tự đối chiếu các nhánh biên, thay dữ liệu đầu vào theo bảng sau và giữ nguyên mã nguồn:

| Dữ liệu/lời gọi | Kết quả theo hợp đồng | Vì sao |
|---|---|---|
| Tệp chỉ có `region,amount` và ký tự xuống dòng; gọi `inspect --format json` kèm đường dẫn | `{"columns": ["region", "amount"], "row_count": 0}`, mã `0` | Có schema hợp lệ nhưng không có bản ghi dữ liệu; rỗng dữ liệu không đồng nghĩa với tệp trống |
| Tệp không có nội dung; gọi `inspect` kèm đường dẫn | `stdout` rỗng, `stderr` có lỗi cần hàng tiêu đề, mã `1` | Không thể xác định tên cột nên `read_header()` từ chối |
| Tệp mẫu; gọi `preview` với `--column region --column region` | `stdout` rỗng, `stderr` có lỗi chọn lặp cột, mã `1` | Cú pháp lặp được phép, nhưng chọn trùng làm kết quả khó diễn giải nên handler chặn |
| Sau hai hàng hợp lệ có hàng sai số trường; gọi `preview -n 2` rồi `inspect`, mỗi lệnh kèm đường dẫn | `preview` có thể thành công; `inspect` báo lỗi và trả `1` | Xem trước không phải xác nhận toàn bộ tệp; cần chọn đúng lệnh theo mục đích |

## 10. Trợ giúp là một phần của thiết kế, không phải phần thêm sau cùng

Người dùng nên khám phá được công cụ theo trình tự:

```text
csvtool --help
    → biết có inspect và preview
csvtool preview --help
    → biết SOURCE, --limit, --column và định dạng đầu ra
```

Trợ giúp hữu ích cần có:

- Một câu mô tả mục tiêu, không chỉ lặp tên chương trình.
- Tên đối số có nghĩa như `SOURCE`, `NAME`, `N`.
- Giá trị mặc định quan trọng.
- Các giá trị lựa chọn được hỗ trợ.
- Quy tắc lặp của tùy chọn nhận nhiều giá trị.
- Ví dụ thường gặp trong tài liệu kèm theo.

`--version` nên hoạt động mà không cần mở tệp hoặc kết nối cơ sở dữ liệu. Tương tự, xem `--help` không nên khởi động máy chủ web hay tải toàn bộ cấu hình có chứa bí mật. Đây là lý do tránh thực hiện tác dụng phụ khi import module hoặc khi xây parser.

Với công cụ có thể cài đặt, tên lệnh thực thi, tên module Python và tên gói phân phối không nhất thiết giống nhau. Trong một dự án đóng gói, điểm vào thường trỏ tới hàm `main`, ví dụ về ý tưởng cấu hình:

```toml
[project.scripts]
csvtool = "csvtool.cli:main"
```

Đoạn này giả định dự án đã có package `csvtool` với module `cli.py`; không áp dụng trực tiếp cho file `csvtool.py` độc lập của bài. Việc tổ chức package và build là bước riêng, nhưng tên lệnh và chữ ký `main()` nên được tính đến ngay từ thiết kế CLI.

## 11. Kiểm thử hợp đồng giao diện

Không chỉ kiểm thử hàm đếm dữ liệu. Cần kiểm tra cách người dùng thực sự gọi lệnh và những gì họ quan sát được.

### 11.1. Ma trận tình huống tối thiểu

| Tình huống | Kết quả cần kiểm tra |
|---|---|
| `--help` ở gốc | Mã `0`, có danh sách lệnh con, không đọc tệp |
| `preview --help` | Mã `0`, có `--limit` và `--column` |
| Thiếu lệnh con | Mã `2`, có thông báo hướng dẫn |
| Thiếu `SOURCE` | Mã `2` |
| `--limit abc` hoặc `--limit 0` | Mã `2`, lỗi kiểu hoặc miền giá trị |
| `--lim 2` | Mã `2`, không nhận viết tắt ngoài hợp đồng |
| Tệp không tồn tại | Mã `1`, lỗi vào `stderr` |
| Cột không có trong tiêu đề | Mã `1`, nêu tên cột thiếu |
| Tệp chỉ có tiêu đề | `inspect` thành công với `row_count` bằng `0` |
| `--format json` cùng `--verbose` đúng vị trí | `stdout` vẫn parse được thành JSON; log ở `stderr` |
| Đường dẫn có khoảng trắng | Được hiểu là một đối số nếu được truyền đúng token |
| Tên tệp bắt đầu bằng `-` | Hoạt động khi dùng `--` hoặc đường dẫn `./...` |
| Bản ghi lỗi sau phạm vi preview | Không khẳng định `preview` đã kiểm tra toàn bộ tệp |

### 11.2. Kiểm thử parser không cần tệp thật

Ví dụ với `unittest` của thư viện chuẩn, giả định mã trên được import bằng tên `csvtool`:

```python
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path

from csvtool import build_parser


class ParserTests(unittest.TestCase):
    def test_preview_arguments(self):
        args = build_parser().parse_args([
            "preview", "sales.csv", "--limit", "2",
            "--column", "region", "--column", "amount",
        ])
        self.assertEqual(args.source, Path("sales.csv"))
        self.assertEqual(args.limit, 2)
        self.assertEqual(args.column, ["region", "amount"])
        self.assertEqual(args.handler.__name__, "preview_command")

    def test_invalid_limit_exits_with_usage_error(self):
        errors = StringIO()
        with redirect_stderr(errors):
            with self.assertRaises(SystemExit) as caught:
                build_parser().parse_args(["preview", "sales.csv", "-n", "0"])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("phải lớn hơn hoặc bằng 1", errors.getvalue())
```

Kiểm thử trên xác minh parser, không khẳng định tệp `sales.csv` tồn tại. Kiểm thử handler nên dùng thư mục tạm và tệp dữ liệu nhỏ. Kiểm thử tích hợp có thể gọi tiến trình bằng `subprocess.run()` để kiểm tra mã thoát thật, `stdout`, `stderr` và điểm vào chương trình.

Đối với JSON, ưu tiên `json.loads()` rồi kiểm tra giá trị. Không so sánh chuỗi JSON theo thứ tự khóa hoặc khoảng trắng nếu đó không phải điều đã cam kết. Với thông báo lỗi, nên kiểm tra mã thoát và phần thông điệp quan trọng; ảnh chụp nguyên usage rất dễ bị thay đổi ngoài ý muốn khi nâng phiên bản Python.

## 12. Những quyết định nên chốt trước khi phát hành

### 12.1. Cấu hình có nhiều nguồn

Nếu sau này có tệp cấu hình và biến môi trường, hãy công bố thứ tự ưu tiên, chẳng hạn:

```text
Giá trị CLI được truyền rõ ràng > biến môi trường > tệp cấu hình > mặc định ứng dụng
```

Đây là chính sách thiết kế, không phải hành vi `argparse` tự cung cấp. Muốn phân biệt “người dùng không truyền” với “người dùng truyền đúng giá trị bằng mặc định”, có thể dùng giá trị mặc định `None` hoặc `argparse.SUPPRESS` rồi ghép cấu hình có chủ đích.

Không truyền mật khẩu hoặc token nhạy cảm qua tùy chọn dòng lệnh nếu có cách an toàn hơn phù hợp với môi trường. Đối số có thể xuất hiện trong lịch sử shell hoặc thông tin tiến trình. Không ghi toàn bộ namespace đối số vào log nếu nó có thể chứa bí mật.

### 12.2. Tương thích ngược

Khi mở rộng CLI:

- Thêm một tùy chọn không bắt buộc thường ít rủi ro hơn thêm một đối số vị trí bắt buộc.
- Không đổi mặc định từ đọc sang ghi, từ xem trước sang thực thi mà không có kế hoạch chuyển đổi.
- Không tái sử dụng tên cờ cũ cho ý nghĩa mới.
- Nếu phải bỏ tên cũ, cân nhắc giai đoạn cảnh báo trên `stderr` và mô tả cách chuyển sang tên mới.
- Giữ định dạng dành cho máy ổn định; nếu cần thay đổi lớn, có thể công bố định dạng hoặc phiên bản schema mới.

Chọn thư viện dựa trên nhu cầu thực tế. `argparse` phù hợp khi muốn ít phụ thuộc và điều khiển trực tiếp parser. Một framework CLI khác có thể giúp tổ chức nhiều lệnh hoặc khai báo thuận tiện hơn, nhưng không tự quyết định thay người thiết kế việc đặt tên, phân chia lệnh hay bảo đảm tương thích.

### 12.3. Phân biệt giao diện và hệ thống phía sau

Một lệnh `web serve` không nên ôm cả logic nghiệp vụ web. Một lệnh `job enqueue` không cần tự chạy vòng lặp worker. Một lệnh `db migrate` phải có quy tắc giao dịch và vận hành riêng. Trong mọi trường hợp, CLI nên là lớp chuyển đổi đầu vào và đầu ra cho dịch vụ ứng dụng; các yêu cầu về cơ sở dữ liệu, API, tác vụ nền, WSGI hoặc ASGI vẫn phải được xử lý ở lớp thích hợp.

Giữ ranh giới này giúp cùng một nghiệp vụ có thể được gọi từ terminal, HTTP hoặc hệ thống lập lịch mà không cần giả lập chuỗi câu lệnh để dùng lại logic.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Khai báo `--verbose` bằng `type=bool`, truyền chuỗi `false` nhưng vẫn bật log | `bool("false")` là `True`; người dùng tưởng đã tắt chẩn đoán | Dùng `action="store_true"`; không truyền cờ là tắt, có `--verbose` là bật. Nếu cần cặp bật/tắt, thiết kế `--color` và `--no-color` rõ ràng |
| `csvtool preview sales.csv --verbose` bị báo tùy chọn lạ | Parser con không nhận tùy chọn của parser gốc; vị trí là một phần hợp đồng | Đổi thành `csvtool --verbose preview sales.csv` và đưa quy tắc này vào epilog, tài liệu cùng kiểm thử |
| `--format json` in thêm “Đang đọc…” lên `stdout` | Dữ liệu và chẩn đoán bị trộn; chương trình gọi không parse được JSON | Dùng logger hoặc `print(..., file=sys.stderr)` cho chẩn đoán; chỉ in đối tượng JSON lên `stdout` |
| Đường dẫn `sales 2025.csv` bị tách thành hai đối số | Shell tách token trước khi Python nhận; parser không thể tự ghép lại đúng ý người dùng | Trong shell POSIX dùng `'sales 2025.csv'`; với `subprocess.run()` truyền một phần tử `"sales 2025.csv"`, không thêm dấu nháy thủ công |
| `-sales.csv` bị coi là tùy chọn, hoặc `--limit` đặt sau `--` không còn được nhận | Dấu gạch ngang đánh dấu tùy chọn; `--` kết thúc phân tích tùy chọn của parser hiện tại | Dùng `csvtool preview --limit 2 -- -sales.csv`, hoặc `csvtool preview ./-sales.csv --limit 2` |
| Dùng `parse_known_args()` rồi bỏ phần dư; `--limt 2` không bị từ chối | Lỗi gõ bị che giấu và ứng dụng có thể chạy với mặc định không mong muốn | Với CLI không chuyển tiếp đối số, dùng `parse_args()` và `allow_abbrev=False` cho cả parser gốc lẫn con; thêm ca kiểm thử tùy chọn sai trả `2` |
| Thấy `preview -n 2` thành công rồi xác nhận cả tệp hợp lệ | Handler chỉ đọc hai bản ghi đầu; lỗi phía sau chưa được kiểm tra | Dùng `inspect` để đọc hết tệp theo hợp đồng hiện tại, hoặc thiết kế lệnh `validate` riêng; kiểm thử bằng tệp có hàng lỗi ở bản ghi thứ ba |

## Bài thực hành

Các bài độc lập, tăng dần từ cách gọi lệnh đến thiết kế mở rộng. Dùng hợp đồng và mã mẫu của bài; khi đề yêu cầu thiết kế thì nộp cú pháp, bảng kết quả hoặc ma trận kiểm thử, không cần viết lại toàn bộ ứng dụng.

1. **Lời gọi có khoảng trắng.** Tệp `sales 2025.csv` có tiêu đề `region,gross amount` và ba bản ghi `north,120`, `south,95`, `north,80`. Trong shell POSIX, viết một lời gọi xem hai bản ghi đầu, chỉ lấy `gross amount`, dùng JSON và bật chẩn đoán. Nộp câu lệnh, JSON mong đợi và vị trí của log.
2. **Lựa chọn cột theo thứ tự.** Tệp `orders.csv` có tiêu đề `region,amount`, hai bản ghi `east,10` và `west,20`. Thiết kế khai báo `--column` nhận một tên mỗi lần; viết lời gọi chỉ lấy bản ghi đầu với cột `amount` trước `region`. Nộp khai báo `argparse`, giá trị `args.column`, JSON mong đợi và giải thích ranh giới token so với `nargs="+"`.
3. **Phân loại lỗi.** Tệp `orders.csv` có tiêu đề `region,amount` và bản ghi `east,10`. Xét riêng bốn lời gọi: không truyền lệnh con; `preview orders.csv --limit 0`; `inspect absent.csv` với tệp chắc chắn không tồn tại; `preview orders.csv --column missing`. Nộp bảng gồm lớp phát hiện, mã thoát, luồng thông báo lỗi và có cần mở tệp hay không. Giả định đầu ra ghi được bình thường.
4. **Thiết kế lệnh xác nhận toàn bộ dữ liệu.** Đề xuất `validate` chỉ đọc, không xuất dữ liệu lên `stdout` khi thành công. Dữ liệu A chỉ có hàng tiêu đề `region,amount`; B có tiêu đề và bản ghi `east,10`; C có tiêu đề đó nhưng bản ghi `east,10,extra`; D là tệp trống. Nộp cú pháp, tập tùy chọn đọc CSV, định nghĩa “hợp lệ”, bảng mã thoát và thông báo cho A–D, cùng lý do không thay bằng `preview -n 1`.
5. **Bảo vệ tương thích khi mở rộng.** Phiên bản mới dự kiến thêm `--expected-column NAME` cho `inspect`: khi có tùy chọn, tên cột phải tồn tại; khi thiếu thì giữ hành vi cũ. Với `sales.csv` ở mục 9.4, nộp ít nhất ba ca kiểm thử hồi quy ghi rõ token đầu vào và điều kiện đạt. Các ca phải phủ lời gọi cũ/handler, từ chối viết tắt ngoài hợp đồng và schema JSON; thêm một ca xác nhận vị trí hợp lệ của tùy chọn mới.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Lời gọi phù hợp là:

   ```bash
   python csvtool.py --verbose preview 'sales 2025.csv' --limit 2 --column 'gross amount' --format json
   ```

   `stdout` là `{"columns": ["gross amount"], "rows": [{"gross amount": "120"}, {"gross amount": "95"}]}`, mã thoát `0`; log đi vào `stderr`. Dấu nháy giữ mỗi chuỗi có khoảng trắng thành một token; `--verbose` đứng trước lệnh con. Số tiền vẫn là chuỗi vì công cụ không suy luận kiểu dữ liệu.

2. Khai báo là `preview_parser.add_argument("--column", action="append", metavar="NAME")`. Lời gọi `python csvtool.py preview orders.csv --limit 1 --column amount --column region --format json` tạo `args.column == ["amount", "region"]` và `stdout` là `{"columns": ["amount", "region"], "rows": [{"amount": "10", "region": "east"}]}`. Mỗi lần `--column` lấy đúng một giá trị nên giữ được thứ tự và không ăn sang đối số vị trí như một nhóm token biến thiên có thể làm. Danh sách `columns` là nơi công bố thứ tự, không dựa vào thứ tự khóa JSON để suy ra nó.

3. Bảng đối chiếu:

   | Tình huống | Lớp phát hiện | Mã | Luồng lỗi | Cần mở tệp? |
   |---|---|---:|---|---|
   | Thiếu lệnh con | Parser, vì subparser bắt buộc | `2` | `stderr` kèm usage | Không |
   | Giới hạn bằng `0` | Hàm `positive_int` trong parser | `2` | `stderr` kèm usage | Không |
   | Tệp `absent.csv` không tồn tại | Handler khi mở tài nguyên | `1` | `stderr` | Có thử mở, nhưng thất bại |
   | Cột `missing` không có | Handler sau khi đọc tiêu đề | `1` | `stderr` nêu tên cột | Có |

   Cả bốn trường hợp không tạo dữ liệu kết quả trên `stdout`. Hai lỗi đầu chỉ phụ thuộc token; hai lỗi sau cần trạng thái tài nguyên hoặc dữ liệu thực tế nên parser không thể kết luận chỉ từ tên đường dẫn.

4. Có thể dùng `csvtool [--verbose] validate SOURCE [--encoding ENCODING] [--delimiter CHAR]`, không thêm `--limit` vì lệnh phải đọc hết. Giữ quy tắc tiêu đề không rỗng/không trùng và mọi hàng đúng số trường, dùng `csv.reader(..., strict=True)` như ví dụ; không ngầm thêm kiểm tra số tiền hay các quy tắc nghiệp vụ khác. A và B trả `0`, `stdout` rỗng; C trả `1`, `stderr` báo sai số trường; D trả `1`, `stderr` báo thiếu tiêu đề. Lỗi cú pháp vẫn trả `2`. Tệp chỉ có tiêu đề là hợp lệ theo định nghĩa này; `preview -n 1` không thay thế được vì sẽ bỏ qua hàng lỗi nằm sau bản ghi đầu. Nếu sau này muốn báo cáo thành công thì phải công bố đầu ra mới, không tự thêm chữ vào hợp đồng “không xuất dữ liệu” của đề.

5. Một ma trận nghiệm thu trước khi bổ sung tùy chọn mới:

   | Token sau tên chương trình | Điều kiện đạt | Lý do |
   |---|---|---|
   | `inspect sales.csv --format json` | Handler vẫn là `inspect_command`; tùy chọn mới vắng mặt không kích hoạt ràng buộc thêm; chạy với dữ liệu mẫu trả `0` | Bảo vệ lời gọi cũ |
   | `preview sales.csv --lim 2` | Parser kết thúc với `2`, không đọc tệp | Tùy chọn mới không được làm bật lại cơ chế viết tắt |
   | `inspect sales.csv --format json` | Parse `stdout` thành JSON; `columns` là `["region", "amount"]`, `row_count` là số nguyên `3`, không đổi schema đã công bố | Bảo vệ hợp đồng dành cho máy, không buộc khoảng trắng JSON cố định |
   | `inspect sales.csv --expected-column region` và `--expected-column region inspect sales.csv` | Dạng thứ nhất thành công; dạng thứ hai bị parser từ chối với `2` | Tùy chọn mới thuộc `inspect`, không phải parser gốc |

   Có thể bổ sung kiểm thử riêng với tên cột thiếu để xác minh tính năng mới trả `1`; đó là kiểm thử chức năng mới, không thay cho ba nhóm hồi quy đã yêu cầu.

</details>

## Câu hỏi tự kiểm tra

1. Khi nào nên giữ một lệnh phẳng thay vì thêm tầng danh từ và nhiều lệnh con?
2. Một tùy chọn bắt buộc có mâu thuẫn với khái niệm “tùy chọn” trong `argparse` không? Khi nào nó rõ nghĩa hơn đối số vị trí?
3. Vì sao `--help` và `--version` không nên mở tệp hay kết nối dịch vụ?
4. `type=Path` và `path.exists()` đã bảo đảm mở tệp thành công chưa? Điều gì còn có thể thay đổi?
5. Tại sao không nên kiểm thử JSON bằng cách so sánh toàn bộ chuỗi đã căn lề?
6. `argparse` có tự áp dụng thứ tự ưu tiên CLI, biến môi trường và tệp cấu hình không? Cần làm gì để biết người dùng đã truyền giá trị rõ ràng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Giữ lệnh phẳng khi chỉ có một hành động với đầu vào rõ ràng, như `csvcount SOURCE`. Tầng lệnh chỉ có ích khi phân chia được các tác vụ hoặc nhóm tài nguyên thật sự; thêm tầng vô ích làm tăng thao tác và số trang trợ giúp.
2. Không mâu thuẫn: “tùy chọn” mô tả dạng token có tên, còn `required=True` mô tả tính bắt buộc. Dùng tên như `--project PROJECT` khi nhiều giá trị dễ nhầm vị trí, nhưng không bắt người dùng gõ cờ dài cho mọi đầu vào nếu vị trí đã tự nhiên.
3. Người dùng cần khám phá giao diện ngay cả khi tài nguyên không tồn tại hoặc dịch vụ đang lỗi. Tách xây parser khỏi thao tác nghiệp vụ giúp trợ giúp/phiên bản nhanh, ít tác dụng phụ và không vô tình tải cấu hình chứa bí mật.
4. Chưa: `type=Path` chỉ đổi kiểu đối tượng; `exists()` là quan sát ở một thời điểm. Tệp có thể bị xóa, quyền có thể đổi hoặc đường dẫn là thư mục trước khi mở, nên phải xử lý lỗi tại thao tác `open()` thực tế.
5. Khoảng trắng và thứ tự khóa có thể đổi mà giá trị không đổi. Dùng `json.loads()` rồi kiểm tra trường và kiểu đã công bố, trừ khi chính dạng chuỗi là một phần hợp đồng; cách này tránh báo lỗi hồi quy giả.
6. Không, đó là chính sách do ứng dụng triển khai. Dùng mặc định `None` hoặc `argparse.SUPPRESS` để phân biệt giá trị vắng mặt rồi ghép cấu hình có chủ đích; nếu dùng ngay mặc định cuối cùng có thể mất dấu người dùng có truyền giá trị hay không.

</details>

## Checklist trước khi xuất bản

- [ ] `--help` ở gốc liệt kê đúng lệnh con; trợ giúp từng lệnh nêu đối số, mặc định và tùy chọn lặp.
- [ ] Tài liệu và kiểm thử cùng xác nhận `--verbose` chỉ đứng trước lệnh con trong thiết kế hiện tại.
- [ ] Thiếu lệnh con, thiếu `SOURCE`, giới hạn sai và tùy chọn không được hỗ trợ đều trả `2` trước khi đọc dữ liệu.
- [ ] Cả parser gốc lẫn parser con đều tắt viết tắt không công bố; `--lim` bị từ chối.
- [ ] Tệp không tồn tại, tiêu đề trùng và cột thiếu trả `1`, có thông điệp trên `stderr`, không giả vờ thành công.
- [ ] Đường dẫn có khoảng trắng, tên bắt đầu bằng `-` và giá trị cột bắt đầu bằng `-` có ví dụ token đúng.
- [ ] Với `--format json` và chẩn đoán bật đúng vị trí, `stdout` parse được độc lập; log không lẫn vào JSON.
- [ ] `inspect` đọc toàn bộ tệp; kiểm thử chứng minh `preview` không xác nhận dữ liệu sau giới hạn đã chọn.
- [ ] Tệp trống và tệp chỉ có tiêu đề được kiểm thử riêng; kết quả khớp quy tắc đã công bố.
- [ ] Lời gọi cũ, kiểu trường JSON và thứ tự danh sách cột được bảo vệ bằng kiểm thử hồi quy.
- [ ] `--help`, `--version` và import module không khởi chạy nghiệp vụ; handler được gọi qua điểm vào rõ ràng.
- [ ] Không ghi bí mật trong token hoặc log; ví dụ chuyển hướng không ghi đè chính tệp nguồn.

## Kết luận

Thiết kế CLI tốt bắt đầu bằng hành động người dùng muốn thực hiện. Dùng lệnh con để chọn hành động, đối số vị trí cho tài nguyên cốt lõi và tùy chọn cho cách thực hiện. Chốt rõ vị trí tùy chọn, giá trị mặc định, quy tắc lỗi, `stdout`, `stderr` và mã thoát trước khi phát hành. Khi các quyết định đó được thể hiện trong parser, trợ giúp và kiểm thử, công cụ Python sẽ dễ dùng cho con người và đáng tin cậy khi trở thành một phần của quy trình tự động.

## Tài liệu tham khảo

- [Python: argparse](https://docs.python.org/3/library/argparse.html) — Tra cứu đối số vị trí, `action`, `type`, `choices`, nhóm loại trừ, subparser, trợ giúp và hành vi mã thoát của parser.
- [Python: shlex](https://docs.python.org/3/library/shlex.html) — Tra cứu token hóa và trích dẫn theo cú pháp shell kiểu Unix; lưu ý giới hạn môi trường khi minh họa chuỗi lệnh có khoảng trắng hoặc ký tự đặc biệt.
- [Python: subprocess](https://docs.python.org/3/library/subprocess.html) — Tra cứu cách truyền danh sách đối số, thu `stdout`/`stderr`, đọc mã trả về và những lưu ý khi dùng shell để gọi CLI từ ứng dụng Python.
