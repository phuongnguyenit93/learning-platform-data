# Chạy `black .` và `black --check .` khi chọn Black làm formatter

> **Trọng tâm bài học:** Phân biệt thao tác tạo bản sửa bằng `black .` với thao tác kiểm tra không sửa nguồn bằng `black --check .`, rồi đọc đúng mã thoát của từng chế độ. **Nguyên tắc cốt lõi:** Chỉ áp dụng formatter trong phạm vi mã mình sở hữu, dùng thống nhất phiên bản và cấu hình, và review diff trước khi coi thay đổi là thuần định dạng.

## Mục tiêu học tập

Sau bài học, bạn cần có thể:

1. Chọn đúng thư mục làm việc trước khi dùng dấu `.`.
2. Phân biệt lệnh sửa định dạng với lệnh chỉ kiểm tra và xem trước thay đổi.
3. Đọc mã thoát để biết cần format, cần sửa lỗi hay đã đạt yêu cầu.
4. Dùng cùng phiên bản và cấu hình Black giữa terminal, editor và CI.
5. Review thay đổi định dạng mà không nhầm nó với thay đổi nghiệp vụ.

## Bối cảnh và điều kiện bắt đầu

Trong một ứng dụng Python, người viết lệnh CLI, người xây dựng API và người phụ trách tác vụ nền có thể có thói quen trình bày mã khác nhau. Nếu mỗi lần review đều phải tranh luận về dấu nháy, khoảng trắng và vị trí xuống dòng, phần nghiệp vụ quan trọng dễ bị chìm trong thay đổi hình thức. Khi nhóm đã chọn Black làm formatter, cần thống nhất cả **cách sửa định dạng trên máy phát triển** lẫn **cách kiểm tra định dạng trước khi tích hợp mã**.

Bài này tập trung vào hai thao tác có mục đích khác nhau:

- `black .`: áp dụng định dạng lên các tệp nguồn được chọn.
- `black --check .`: kiểm tra nguồn có cần định dạng lại hay không, không sửa nguồn.

Các ví dụ là một phòng thực hành độc lập do người học sở hữu, chỉ chứa hàm xử lý dữ liệu trong bộ nhớ. Không cần chạy chương trình, khởi động máy chủ WSGI/ASGI, kết nối cơ sở dữ liệu hay gọi API. **Mã sau định dạng và kết quả kiểm tra dưới đây là kết quả dự kiến theo phân tích tĩnh, không phải nhật ký đã chạy lệnh.**

Giả định người học đã có terminal, một môi trường phát triển Python 3.11 riêng và quyền chỉnh sửa thư mục bài tập. Ví dụ cố định **Black 25.1.0** làm mốc tái lập, không khẳng định đây là bản mới nhất hoặc là phiên bản mọi dự án phải dùng. Tài liệu cài đặt của mốc này yêu cầu Python 3.9 trở lên; Python 3.11 đáp ứng điều kiện đó. [Nguồn: Getting Started tại tag 25.1.0](https://github.com/psf/black/blob/25.1.0/docs/getting_started.md).

## Hiểu đúng hai lệnh chính

Dấu `.` là thư mục làm việc hiện tại. Khi nhận một thư mục, Black duyệt bên trong để thu thập tệp theo quy tắc chọn và loại trừ. Vì vậy, cùng chuỗi `black .` nhưng đứng ở thư mục khác nhau có thể tác động đến tập tệp khác nhau. [Nguồn: File collection and discovery](https://github.com/psf/black/blob/25.1.0/docs/usage_and_configuration/file_collection_and_discovery.md).

| Lệnh | Sửa tệp nguồn? | Dùng khi nào? |
| --- | --- | --- |
| `black .` | Có, với tệp cần đổi | Chuẩn hóa bản làm việc của mình |
| `black --check .` | Không | Xác nhận nguồn đã đúng định dạng |
| `black --diff .` | Không | Xem thay đổi đề xuất |
| `black --check --diff .` | Không | Vừa xem diff vừa dùng kết quả kiểm tra |

Black hỗ trợ gọi bằng `python -m black` khi cần chọn rõ Python đang dùng. `--diff` một mình không thay thế điều kiện kiểm tra của `--check`. [Nguồn: The basics, Writeback and reporting](https://github.com/psf/black/blob/25.1.0/docs/usage_and_configuration/the_basics.md#writeback-and-reporting).

Trong dự án thật, đừng bắt đầu bằng cách chạy lệnh có quyền sửa trên một thư mục cha chứa nhiều checkout. Hãy xác nhận mình đang ở gốc dự án hoặc phòng bài tập đã chọn. Nếu chưa rõ phạm vi, xem trước bằng `--check --diff` và thu hẹp đường dẫn, chẳng hạn `black src/my_app/ tests/`. Không áp dụng bài tập lên mã của người khác, thư mục cài đặt gói hay dữ liệu sản xuất.

### Định dạng không phải là chứng nhận ứng dụng đúng

Một hàm có thể được trình bày đẹp nhưng tính sai tổng tiền, bỏ sót kiểm tra đầu vào hoặc trả sai mã HTTP. Black là formatter, không thay thế linter hay trình thông dịch. Black có kiểm tra an toàn dựa trên cây cú pháp, nhưng điều đó không phải kiểm thử nghiệp vụ. [Nguồn: Black FAQ](https://github.com/psf/black/blob/25.1.0/docs/faq.md#is-black-safe-to-use).

Trong quy trình phát hành ứng dụng Python, nên coi đây là các câu hỏi riêng:

| Câu hỏi | Bằng chứng cần tìm |
| --- | --- |
| Mã đã theo cách trình bày thống nhất chưa? | Kết quả kiểm tra định dạng |
| Có biến dùng sai, import thừa hay quy tắc tĩnh bị vi phạm không? | Kết quả lint phù hợp với dự án |
| Hợp đồng kiểu dữ liệu có nhất quán không? | Kết quả kiểm tra kiểu nếu nhóm áp dụng |
| API, CLI, cơ sở dữ liệu và tác vụ nền có hoạt động đúng không? | Các kiểm thử tương ứng của ứng dụng |
| Gói phát hành có đủ tệp, cấu hình và phụ thuộc không? | Kiểm tra đóng gói và phát hành |

Không ghi “ứng dụng đã được kiểm thử” chỉ vì `black --check .` thành công.

## Sản phẩm mẫu: phòng thực hành có đầu ra dễ đối chiếu

Hãy chuẩn bị riêng một thư mục `black-lab`, với đúng hai tệp được mô tả bên dưới. Đây là cấu trúc minh họa, không phải yêu cầu thay đổi cấu trúc ứng dụng hiện có:

```text
black-lab/
├── pyproject.toml
└── summary.py
```

Cài Black vào môi trường phát triển đã chọn, không vào môi trường chạy sản xuất:

```bash
python -m pip install "black==25.1.0"
python -m black --version
```

Trong một dự án đã quản lý công cụ bằng nhóm phụ thuộc phát triển và lockfile, hãy dùng quy trình cài đặt của dự án, thay vì tạo thêm một nguồn phiên bản khác. Lệnh cài trực tiếp trên chỉ dành cho phòng thực hành này.

Nội dung `pyproject.toml`:

```toml
[tool.black]
line-length = 88
target-version = ["py311"]
required-version = "25.1.0"
```

Trong cấu hình này, `line-length` là độ dài dòng mục tiêu; `target-version` mô tả Python mà mã đầu ra cần hỗ trợ; `required-version` buộc Black đang chạy khớp mốc đã chọn. `target-version` không cài Python và không biến mã thành tương thích với mọi môi trường. Không đặt `check = true` ở đây vì phòng thực hành cần chuyển rõ giữa chế độ sửa và kiểm tra bằng lệnh. Các khóa trên thuộc bảng `[tool.black]`. [Nguồn: Schema cấu hình Black 25.1.0](https://github.com/psf/black/blob/25.1.0/src/black/resources/black.schema.json).

Nội dung ban đầu của `summary.py` cố ý chưa chuẩn định dạng:

```python
def build_summary( names:list[str] )->dict[str,int]:
    cleaned=[name.strip() for name in names if name.strip()]
    return {'accepted':len(cleaned),'rejected':len(names)-len(cleaned)}
```

Hàm nhận danh sách tên, bỏ phần tử chỉ có khoảng trắng và tạo hai bộ đếm. Nó không đọc tệp, không truy cập mạng, không dùng bí mật và không có đoạn tự chạy ở cấp module. Phạm vi bài tập là **đọc và định dạng tệp**, không thực thi hàm.

Kịch bản cụ thể là nhóm phát triển một hàm dùng chung cho công cụ CLI và API để thống kê tên hợp lệ. Với dữ kiện minh họa `names = [" An ", " ", "", "Bình"]`, đọc tĩnh mã cho kết quả nghiệp vụ dự kiến `{"accepted": 2, "rejected": 2}`. Không cần đưa dữ kiện này thành lời gọi hàm trong tệp. Mục tiêu đầu-cuối là biến đúng nguồn ban đầu thành đúng nguồn chuẩn hóa bên dưới, rồi xác định cổng kiểm tra định dạng sẽ đạt trong cùng cấu hình.

### Bước A: xác nhận thư mục và xem trước

Chuyển vào `black-lab`. Trên terminal POSIX, có thể xác nhận bằng:

```bash
pwd
ls
```

Trên PowerShell, dùng:

```powershell
Get-Location
Get-ChildItem
```

Kết quả cần phù hợp với thư mục bài tập và chứa hai tệp vừa mô tả. Nếu thấy gốc ổ đĩa, thư mục nhà hoặc một tập hợp nhiều dự án, dừng lại và chọn đúng thư mục trước.

Khi môi trường đã được kích hoạt để lệnh `black` trỏ đến công cụ vừa cài, lệnh xem trước là:

```bash
black --check --diff .
```

Đối với đúng fixture ban đầu, dự kiến có đề xuất thay đổi `summary.py`; nguồn vẫn giữ nguyên. Đừng so khớp tuyệt đối màu sắc, emoji, thời gian trong diff hoặc cách hiển thị đường dẫn. Hãy so khớp **tên tệp, nội dung thay đổi và mã thoát**.

### Bước B: áp dụng định dạng

```bash
black .
```

Nội dung dự kiến của `summary.py` sau đó:

```python
def build_summary(names: list[str]) -> dict[str, int]:
    cleaned = [name.strip() for name in names if name.strip()]
    return {"accepted": len(cleaned), "rejected": len(names) - len(cleaned)}
```

Trong ví dụ tự xây dựng này, thay đổi nằm ở khoảng trắng và dấu nháy; tên hàm, điều kiện lọc và phép đếm không đổi. Black thường ưu tiên nháy kép nhưng có ngoại lệ để tránh tăng escape. Độ dài 88 cũng là mục tiêu, không bảo đảm mọi dòng luôn ngắn hơn hoặc bằng 88. [Nguồn: Current style tại tag 25.1.0](https://github.com/psf/black/blob/25.1.0/docs/the_black_code_style/current_style.md).

Khi review một diff định dạng, hãy hỏi: Có số liệu, điều kiện, tên khóa, giá trị trả về hoặc đường dẫn nào đổi không? Nếu có, đừng gộp nó thành “chỉ format” mà chưa tìm hiểu nguyên nhân.

### Bước C: kiểm tra trạng thái sau khi sửa

```bash
black --check .
```

Với đúng tệp sau định dạng và cấu hình trên, dự kiến không còn tệp cần đổi. Nếu chạy lại `black .` trong cùng điều kiện, cũng không có thay đổi nguồn mới. Đây là cách quan sát tính lặp ổn định của quy trình, không phải bằng chứng nghiệp vụ đúng.

Chuỗi trạng thái của fixture:

```text
Nguồn ban đầu
    |
    | black --check .
    v
Cần định dạng, nguồn chưa đổi
    |
    | black .
    v
Nguồn đã định dạng
    |
    | black --check .
    v
Không cần đổi định dạng
```

Không đảo ngược ý nghĩa: lệnh `--check` thất bại vì lệch định dạng là một kết quả kiểm tra hữu ích, không phải bằng chứng lệnh đã tự sửa nguồn.

Sơ đồ quyết định sau bổ sung nhánh lỗi vào chuỗi trạng thái trên. Đây là quy trình dự kiến để đọc và đối chiếu, không phải báo cáo đã thực thi bài học:

```mermaid
flowchart TD
    A["Xác nhận thư mục và phạm vi sở hữu"] --> B["Chọn cùng phiên bản và cấu hình"]
    B --> C["Xem trước bằng black --check --diff ."]
    C --> D{"Kết quả kiểm tra?"}
    D -->|"Mã 1: cần định dạng"| E["Áp dụng black . tại bản làm việc"]
    E --> F["Review diff, giữ riêng thay đổi nghiệp vụ"]
    F --> G["Kiểm tra lại bằng black --check ."]
    G --> D
    D -->|"Mã 0: không cần đổi"| H["Chuyển sang cổng chất lượng khác"]
    D -->|"Lỗi xử lý hoặc khởi chạy"| I["Đọc chẩn đoán và sửa đúng nguyên nhân"]
    I --> C
```

### Nghiệm thu sản phẩm mẫu và phân tích thiết kế

Sản phẩm hoàn chỉnh gồm `pyproject.toml` đã nêu và toàn bộ `summary.py` sau bước B, không thêm lời gọi hàm hay phụ thuộc dịch vụ. Bảng nghiệm thu tĩnh của ca này là:

| Điểm đối chiếu | Kết quả dự kiến cần thấy |
| --- | --- |
| Trước khi sửa | `--check --diff` đề xuất đổi `summary.py`, mã `1`, nguồn chưa đổi |
| Sau bước sửa | Nguồn khớp toàn bộ phiên bản chuẩn hóa ở bước B; tên khóa và biểu thức đếm được giữ nguyên |
| Kiểm tra cuối | `--check` trả `0` nếu đúng fixture, phiên bản và cấu hình, không có lỗi xử lý |
| Ranh giới kết luận | Chỉ nghiệm thu định dạng; chưa có bằng chứng thực thi hoặc kiểm thử nghiệp vụ |

Ba quyết định thiết kế cần giữ khi áp dụng ca mẫu:

1. **Tách thư mục sở hữu:** Chỉ hai tệp trong `black-lab` làm cho dấu `.` có phạm vi dễ kiểm soát, tránh định dạng nhầm checkout khác hoặc mã bên thứ ba.
2. **Khóa công cụ và mô tả đích Python riêng:** `required-version` giữ mốc formatter, còn `target-version` mô tả đích cú pháp. Tách hai vai trò giúp không nhầm việc chọn Black với việc cài hoặc nâng Python.
3. **Tách tạo bản sửa khỏi cổng kiểm tra:** Bước B tạo ra nguồn mới để review; bước C chỉ xác nhận nguồn đó đạt định dạng. Nhờ vậy CI có thể phát hiện commit chưa chuẩn mà không âm thầm sửa bản checkout của nó.

**Trường hợp biên:** Với danh sách rỗng `names = []`, phân tích biểu thức cho hai bộ đếm đều bằng `0`; không có phần tử để loại. Định dạng nguồn không phụ thuộc dữ liệu này, nên Black không chứng minh được việc xử lý đầu vào rỗng là đúng. Nếu nguồn gặp lỗi parse, dừng nhánh nghiệm thu định dạng, đọc chẩn đoán và sửa cú pháp riêng; không báo ca mẫu đã đạt chỉ vì một tệp khác được format thành công.

## Đọc mã thoát thay vì chỉ nhìn dòng kết luận

Mã thoát là giá trị tiến trình trả cho shell. Với một lượt kiểm tra hoàn tất xử lý tệp, cần phân biệt:

| Mã | Diễn giải | Hành động phù hợp |
| --- | --- | --- |
| `0` | Không có tệp cần định dạng lại | Tiếp tục bước chất lượng kế tiếp |
| `1` | Có tệp cần định dạng lại khi dùng `--check` | Format tại bản làm việc rồi kiểm tra lại |
| `123` | Có lỗi xử lý tệp | Đọc chẩn đoán, không coi như chỉ lệch style |

Trong mã nguồn Black 25.1.0, có lỗi xử lý được ưu tiên trả `123`; nếu không lỗi nhưng `--check` thấy thay đổi thì trả `1`, còn lại trả `0`. Thông báo chứa `would reformat` là đề xuất, còn `reformatted` là đã áp dụng thay đổi. [Nguồn: Report và return_code](https://github.com/psf/black/blob/25.1.0/src/black/report.py).

Trên POSIX, xem mã ngay sau lệnh:

```bash
black --check .
echo $?
```

Trên PowerShell:

```powershell
black --check .
$blackExitCode = $LASTEXITCODE
Write-Output $blackExitCode
```

Đừng chạy một lệnh khác rồi mới hỏi mã của Black. Nếu công cụ không được tìm thấy hoặc tham số không hợp lệ, đó còn có thể là lỗi khởi chạy/CLI, không nằm trong nhánh “nguồn cần format”. Đọc chẩn đoán trước khi quyết định sửa gì.

Ma trận dự kiến cho fixture duy nhất ở trên, giả định không có lỗi môi trường:

| Trạng thái trước lệnh | Lệnh | Nguồn sau lệnh | Mã dự kiến |
| --- | --- | --- | --- |
| Bản ban đầu | `black --check .` | Vẫn là bản ban đầu | `1` |
| Bản ban đầu | `black --diff .` | Vẫn là bản ban đầu | `0` |
| Bản ban đầu | `black .` | Bản đã chuẩn hóa | `0` |
| Bản đã chuẩn hóa | `black --check .` | Không đổi | `0` |
| Bản đã chuẩn hóa | `black .` | Không đổi | `0` |

Lưu ý hai dòng cùng mã `0` nhưng khác ý nghĩa: `black .` có thể vừa sửa tệp thành công; `black --check .` xác nhận không cần sửa. Vì vậy, không suy ra “không có gì thay đổi” chỉ từ mã thành công của lệnh sửa.

## Giữ phạm vi và cấu hình nhất quán trong ứng dụng thật

Phòng thực hành chỉ có một tệp nguồn Python. Một ứng dụng thực tế có thể chứa mã CLI, endpoint, lớp truy cập dữ liệu, worker nền, tệp kiểm thử và các sản phẩm sinh tự động. Trước khi áp dụng `black .` trên toàn bộ checkout, nhóm nên thống nhất:

- Những thư mục nguồn nào do nhóm trực tiếp bảo trì?
- Tệp nào được sinh lại từ schema hoặc công cụ khác?
- Mã bên thứ ba có cần giữ nguyên để cập nhật dễ dàng không?
- Tệp migration có thuộc phạm vi formatter của dự án không? Không tự loại toàn bộ migration chỉ vì chúng liên quan đến cơ sở dữ liệu.

Black có cơ chế chọn và loại trừ tệp. Khi bổ sung ngoại lệ, ưu tiên hiểu quy tắc đang tồn tại thay vì thay thế tùy tiện. `.gitignore` được xét trong quy trình thu thập thông thường; `extend-exclude` bổ sung ngoại lệ mà vẫn giữ quy tắc mặc định. Black cũng có cache riêng, nên “không sửa nguồn” không có nghĩa là toàn bộ hệ thống tệp không phát sinh ghi metadata. [Nguồn: File collection and discovery](https://github.com/psf/black/blob/25.1.0/docs/usage_and_configuration/file_collection_and_discovery.md).

Ví dụ cấu hình mở rộng **chỉ khi nhóm đã quyết định** loại một thư mục `generated` ở gốc dự án:

```toml
[tool.black]
line-length = 88
target-version = ["py311"]
required-version = "25.1.0"
extend-exclude = '^/generated/'
```

Nếu đã có `[tool.black]`, hợp nhất các khóa cần thiết vào bảng đó; không dán thêm một bảng cùng tên. Mẫu trên là biểu thức chính quy, không phải glob. Nếu tệp bị truyền trực tiếp từ editor/hook, cân nhắc `force-exclude` cho ngoại lệ phải được áp dụng cả trong trường hợp đó. [Nguồn: Schema cấu hình, các khóa exclude](https://github.com/psf/black/blob/25.1.0/src/black/resources/black.schema.json).

Để chẩn đoán một trường hợp lệch cấu hình, có thể dùng:

```bash
python -m black --version
python -m black --check --diff --verbose .
```

`--verbose` cho thêm thông tin về tệp và cấu hình được dùng. Khi cần chỉ rõ tệp cấu hình, dùng `--config pyproject.toml`. Hãy kiểm tra cả đối số editor/CI truyền thêm, vì giá trị trên dòng lệnh có thể ghi đè cấu hình. [Nguồn: The basics, Configuration via a file](https://github.com/psf/black/blob/25.1.0/docs/usage_and_configuration/the_basics.md#configuration-via-a-file).

### Không để các công cụ kéo mã qua lại

Nếu editor tự dùng một formatter khác còn CI kiểm tra bằng Black, nguồn có thể liên tục đổi qua lại dù không ai đổi nghiệp vụ. Khi đã chọn Black cho dự án, chỉ định rõ formatter mặc định và phiên bản công cụ của editor, thay vì chỉ nhìn tên nút “Format”.

Sắp xếp import cũng là một quyết định riêng. Nếu dự án đã dùng isort, tài liệu Black đưa ra `profile = "black"` để phối hợp định dạng; điều này không có nghĩa là phải cài isort cho bài tập. [Nguồn: Using Black with other tools](https://github.com/psf/black/blob/25.1.0/docs/guides/using_black_with_other_tools.md#isort).

## Đưa vào quy trình làm việc và CI

Ở máy phát triển, người viết mã chịu trách nhiệm tạo bản sửa. Ở CI, nhóm thường cần một câu trả lời có thể chặn tích hợp khi nguồn chưa chuẩn. Vì thế, quy ước đơn giản là:

```text
Máy phát triển:  xem diff -> format -> review diff -> check -> gửi thay đổi
CI:             cài công cụ theo phiên bản đã khóa -> check -> báo đạt/không đạt
```

Một bước kiểm tra tối thiểu, giả định CI đã checkout mã và chuẩn bị đúng Python, có thể dùng:

```bash
python -m pip install "black==25.1.0"
python -m black --check .
```

Đây là nội dung lệnh minh họa cho một bước CI, không phải một pipeline hoàn chỉnh. Đặt thư mục làm việc giống phạm vi ở máy phát triển và để CI nhận mã thoát của lệnh kiểm tra. Không thêm cách bỏ qua lỗi như `|| true`, không đánh dấu bước này “luôn thành công” và không chỉ tìm một câu chữ trong log.

Nếu CI chỉ chạy `black .`, nguồn trên máy chạy CI có thể đã được sửa trong khi commit người dùng gửi vẫn chưa chuẩn. Đó không phải cổng kiểm tra mà nhóm đang muốn. Thông báo thất bại nên hướng người viết về bản làm việc của họ để format, review và gửi bản sửa.

Khi đưa Black vào một kho mã lớn, nên tách thay đổi định dạng khỏi thay đổi tính năng để reviewer không phải suy đoán ý nghĩa từng dòng. Tài liệu chuyển đổi của Black cũng khuyến nghị gom đợt format ban đầu thành commit riêng. [Nguồn: Introducing Black to your project](https://github.com/psf/black/blob/25.1.0/docs/guides/introducing_black_to_your_project.md).

Một cách tổ chức đề xuất cho nhóm:

1. Thống nhất phiên bản và phạm vi formatter trước.
2. Chọn thời điểm ít xung đột với các nhánh đang phát triển.
3. Tạo thay đổi định dạng riêng, không sửa logic trong cùng lượt.
4. Review diff, thực hiện các bước kiểm thử vốn có của dự án và bật kiểm tra CI.
5. Sau đó mới tiếp tục các thay đổi chức năng trên nền mã thống nhất.

Khi nâng phiên bản, hãy xem đó là thay đổi công cụ có chủ đích. Chính sách ổn định của Black có giới hạn theo năm phát hành và không áp dụng như vậy cho `--preview`/`--unstable`. Bài này không bật hai chế độ đó. Cùng tên Black nhưng khác phiên bản hoặc cờ không phải là điều kiện tái lập tương đương. [Nguồn: Stability Policy](https://github.com/psf/black/blob/25.1.0/docs/the_black_code_style/index.md#stability-policy).

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Terminal không tìm thấy `black` | Shell chưa trỏ vào môi trường có công cụ; đây là lỗi khởi chạy, chưa phải nguồn lệch style | Kiểm tra môi trường đang chọn và thử cùng Python qua `python -m black --version`; không cài chồng vào Python hệ thống một cách ngẫu nhiên |
| Máy cá nhân đạt, CI không đạt | Commit đã gửi, phiên bản, cấu hình, thư mục hoặc đối số khác nhau có thể làm mất tính tái lập | Đối chiếu từng dữ kiện đó với CI, dùng `--verbose` để xem cấu hình; không đổi độ dài dòng chỉ để làm mất lỗi tạm thời |
| Một tệp không được xét nhưng vẫn kết luận đã kiểm tra toàn bộ dự án | Đường dẫn hoặc quy tắc chọn/loại có thể bỏ qua tệp; mã `0` không xác nhận phạm vi đúng | Kiểm tra đường dẫn thực và thông tin verbose, rồi đối chiếu quy tắc thu thập với phạm vi đã thống nhất trước khi kết luận |
| Có chẩn đoán không parse được nhưng vẫn chạy lặp lại lệnh sửa | Cú pháp lỗi hoặc đích cú pháp không phù hợp khiến Black không xử lý được tệp; format không tự chữa lỗi này | Đọc vị trí lỗi, kiểm tra cú pháp và target đã chọn, sửa riêng nguyên nhân rồi kiểm tra lại; không coi mã lỗi như chỉ cần sửa khoảng trắng |
| Diff có hàng trăm tệp ngoài dự kiến nhưng vẫn chấp nhận vì đây là “tự động” | Đứng sai thư mục hoặc phạm vi chưa thống nhất có thể chạm cả mã không thuộc quyền sửa | Dừng lại, xem thư mục làm việc và diff; chọn lại phạm vi hẹp, review và khôi phục có chọn lọc phần không mong muốn |
| Format xong linter vẫn báo lỗi nên tắt toàn bộ linter | Formatter và linter kiểm tra các loại vấn đề khác nhau; bỏ linter có thể che lỗi thực tế | Đọc đúng quy tắc đang báo, sửa lỗi tương ứng hoặc phối hợp cấu hình công cụ; không sửa tay chống lại formatter hay tắt mọi kiểm tra |

Nếu cần bỏ một thay đổi định dạng, hãy dùng công cụ so sánh và khôi phục có chọn lọc, sau khi phân biệt nó với phần người khác đang sửa. Không dùng thao tác xóa sạch mọi thay đổi chưa commit chỉ để quay lại trước bước format.

## Bài thực hành

Không cần thực thi mã Python hoặc truy cập dịch vụ ngoài. Dùng cấu hình phòng thực hành và đọc tĩnh các tình huống sau. Với mỗi tình huống, ghi lại: nguồn có đổi không, mã kiểm tra dự kiến và bước tiếp theo hợp lý.

Năm tình huống là năm bài độc lập, tăng dần từ nhận diện chế độ đến đối chiếu sản phẩm, chẩn đoán môi trường và xử lý lỗi tổng hợp. Mỗi bài bắt đầu từ dữ kiện riêng được nêu, không kế thừa trạng thái sửa tệp ở bài trước. Các lệnh trong câu trả lời chỉ cần viết ra, không cần chạy.

### Đề bài

**Tình huống A.** `summary.py` vẫn là bản ban đầu. Bạn dùng `black --check .`, sau đó mở tệp và thấy khoảng trắng vẫn như cũ. Đây có phải bằng chứng lệnh không hoạt động không?

Đầu ra cần nộp: một dòng kết luận có giải thích và một hàng gồm trạng thái nguồn, mã thoát dự kiến, lệnh sửa rồi lệnh kiểm tra tiếp theo.

**Tình huống B.** Bạn đã dùng `black .` và đang xem bản sau định dạng. Đồng nghiệp cho rằng mã `0` của lệnh này chứng minh không có tệp nào vừa bị sửa. Bạn giải thích thế nào?

Đầu ra cần nộp: hai hàng đối chiếu `black .` trên nguồn ban đầu và `black --check .` trên nguồn đã chuẩn hóa, mỗi hàng ghi mã dự kiến và nguồn có đổi không; thêm cách xác minh thay đổi mà không thực thi hàm.

**Tình huống C.** Tạo một tệp minh họa riêng `payload.py` trong cùng phòng bài tập với nội dung chưa định dạng dưới đây. Không thêm lời gọi hàm hoặc khởi động ứng dụng:

```python
def build_payload(task_id:str,attempt:int=0)->dict[str,str|int]:
    return {'task_id':task_id,'attempt':attempt}
```

Hãy viết ra bản nguồn mà bạn dự kiến Black tạo, rồi dự đoán kết quả `--check` trước và sau bước sửa.

Đầu ra cần nộp: toàn bộ `payload.py` sau định dạng và hai mã thoát dự kiến. Giữ nguyên tên khóa, giá trị mặc định, kiểu trả về và không thêm lời gọi hàm.

**Tình huống D.** Editor nói tệp đã format, nhưng CI vẫn báo cần đổi. Nêu ít nhất ba dữ kiện phải so sánh trước khi thay cấu hình.

Dữ kiện bổ sung: editor dùng Black `25.1.0`, phạm vi `black-lab` và cấu hình của ca mẫu; CI ghi nhận Black `24.10.0`, đứng ở thư mục cha và chưa ghi nhận cấu hình đang dùng. Đầu ra cần nộp: bảng nêu hai điểm lệch đã biết, ít nhất một dữ kiện còn phải thu thập, cùng lệnh chẩn đoán đề xuất. Không suy đoán rằng chỉ một điểm lệch chắc chắn giải thích toàn bộ lỗi.

**Tình huống E.** Trong log có cả tệp cần định dạng lại lẫn tệp xử lý thất bại. Có nên coi đây đơn thuần là một lần kiểm tra lệch style và bỏ qua chẩn đoán không?

Dữ kiện bổ sung: trong một lượt `--check`, `summary.py` được báo cần đổi, còn `payload.py` không parse được; tiến trình đã xử lý xong các tệp. Đầu ra cần nộp: mã thoát dự kiến của cả lượt, thứ tự xử lý hai vấn đề và điều kiện để cho phép qua cổng định dạng. Không sửa logic để “làm xanh” kiểm tra.

<details>
<summary>Đáp án gợi ý cho bài thực hành A–E</summary>

- **A:** Không. `--check` không sửa nguồn. Hàng kết quả là: nguồn vẫn là bản ban đầu; mã dự kiến `1`; đề xuất `black .` rồi `black --check .`. Hai lệnh tách việc tạo bản sửa khỏi việc xác nhận nó đã chuẩn hóa.
- **B:** Lệnh sửa có thể trả `0` sau khi đã đổi tệp thành công. Phải xem diff hoặc nội dung tệp để biết nguồn vừa thay đổi ra sao. Hai hàng cần ghi: nguồn ban đầu + `black .` → mã `0`, có đổi nguồn; nguồn đã chuẩn hóa + `black --check .` → mã `0`, không đổi nguồn. Mã thành công của chế độ sửa không mô tả việc nguồn có vừa bị sửa hay không.
- **C:** Bản dự kiến như dưới đây. Trước format, kiểm tra dự kiến trả `1`; sau format, dự kiến trả `0`, khi các điều kiện khác giữ nguyên.

```python
def build_payload(task_id: str, attempt: int = 0) -> dict[str, str | int]:
    return {"task_id": task_id, "attempt": attempt}
```

- **D:** So sánh đúng commit/nội dung nguồn, phiên bản Black, tệp cấu hình và đối số, đường dẫn làm việc, cũng như formatter mà editor thực sự dùng. Không mặc định lỗi nằm ở độ dài dòng. Hai điểm lệch đã biết là phiên bản `25.1.0` so với `24.10.0` và thư mục bài tập so với thư mục cha. Cần thu thập cấu hình thực tế của CI, đối số và đúng commit. Đề xuất `python -m black --version` cùng `python -m black --check --diff --verbose .` tại phạm vi đã xác nhận để đọc bằng chứng, rồi đồng bộ công cụ theo quy ước dự án; chưa đủ dữ kiện để quy toàn bộ nguyên nhân cho một điểm lệch hoặc suy ra mã thoát chính xác. Lệnh có `--check --diff` không sửa nguồn.
- **E:** Không. Có lỗi xử lý thì phải đọc và xử lý lỗi đó; mã báo lỗi không được biến thành kết quả “chỉ cần sửa khoảng trắng”. Với lượt xử lý đã hoàn tất này, mã dự kiến là `123` vì có lỗi tệp, dù tệp khác cần format; `--check` không sửa nguồn. Đọc chẩn đoán và sửa cú pháp của `payload.py` riêng, format các fixture hợp lệ tại bản làm việc, review diff rồi kiểm tra lại đúng phạm vi. Chỉ qua cổng khi không còn lỗi xử lý và không tệp nào cần định dạng lại; các cổng kiểm thử khác vẫn độc lập.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `black --diff .` không thay thế được `black --check .` trong một cổng CI dựa vào mã thoát?
2. `target-version` và `required-version` trả lời hai câu hỏi khác nhau nào? Khóa nào trong hai khóa này cài Python?
3. Nếu cùng một nguồn và cấu hình đã được format, tại sao lượt format kế tiếp được kỳ vọng không tạo diff mới? Điều kiện nào phải giữ ổn định?
4. Khi editor truyền trực tiếp một đường dẫn tệp thuộc vùng loại trừ, vì sao cần xem xét `force-exclude` thay vì chỉ nhìn quy tắc thu thập thư mục?
5. Nếu `line-length` là `88`, có thể kết luận mọi dòng vượt `88` đều chứng minh Black chạy sai không? Vì sao?
6. Kết quả `black --check .` thành công cho biết gì về import thừa, hợp đồng kiểu dữ liệu và hành vi API?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra 1–6</summary>

1. `--diff` chỉ trình bày thay đổi đề xuất; với nguồn hợp lệ cần đổi trong ca mẫu, nó vẫn dự kiến trả `0`. `--check` mới phân biệt trạng thái cần đổi bằng mã `1`, nên phù hợp để chặn tích hợp.
2. `target-version` mô tả đích Python mà mã đầu ra cần hỗ trợ; `required-version` ràng buộc phiên bản Black được phép chạy. Không khóa nào cài Python, nên vẫn phải chuẩn bị môi trường phát triển riêng.
3. Đây là tính lặp ổn định của quy trình định dạng: đầu ra chuẩn hóa không cần chuẩn hóa lại khi nguồn, phiên bản, cấu hình và cờ giữ nguyên. Đổi công cụ hoặc bật chế độ khác có thể tạo điều kiện mới, không phải cùng một phép đối chiếu nữa.
4. Quy tắc thu thập thư mục và trường hợp truyền tệp trực tiếp không hoàn toàn giống nhau. `force-exclude` dùng khi ngoại lệ phải được giữ ngay cả với đường dẫn được truyền trực tiếp; cần kiểm tra cách editor gọi công cụ trước khi thay quy tắc.
5. Không. `88` là độ dài mục tiêu, không phải bảo đảm tuyệt đối cho mọi dòng. Cần xem nguồn và chẩn đoán thay vì tự chia dòng theo cách sẽ liên tục bị formatter đổi lại.
6. Nó chỉ cho biết các tệp trong phạm vi thực sự được xét không cần định dạng lại, khi lượt kiểm tra thành công. Import thừa, kiểu dữ liệu và hành vi API cần lint, kiểm tra kiểu hoặc kiểm thử tương ứng; định dạng không xác nhận những thuộc tính đó.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận thư mục làm việc và chỉ định phạm vi nguồn thuộc quyền sửa; không dùng thư mục cha chứa nhiều checkout.
- [ ] Ghi nhận phiên bản Black đã thống nhất, không tự thay mốc chỉ vì thấy phiên bản khác mới hơn.
- [ ] Đối chiếu cấu hình, đích Python và đối số giữa terminal, editor và CI; không nhầm `target-version` với việc cài Python.
- [ ] Kiểm tra quy tắc chọn/loại tệp, kể cả tệp editor truyền trực tiếp, để phạm vi kiểm tra khớp phạm vi công bố.
- [ ] Xem diff đề xuất trước khi áp dụng và dừng nếu có tệp ngoài dự kiến; phân biệt nguồn không đổi với cache/metadata của công cụ.
- [ ] Review toàn bộ diff sau format, giữ nguyên logic và tách thay đổi nghiệp vụ khỏi thay đổi hình thức.
- [ ] Với ca mẫu, đối chiếu đầy đủ `pyproject.toml` và `summary.py` sau định dạng, không thêm lời gọi hàm hoặc truy cập dịch vụ.
- [ ] Giữ kết luận về dữ kiện biên `names = []` là phân tích tĩnh; không ghi rằng Black đã kiểm thử hàm.
- [ ] Thiết kế cổng CI dùng `--check`, giữ nguyên mã thoát và xử lý lỗi tệp khác với lệch định dạng; không nuốt lỗi để luôn thành công.
- [ ] Chỉ công bố kiểm tra thực tế khi đã có bằng chứng thực tế; với bài này, ghi rõ mọi đầu ra và mã thoát là dự kiến, đồng thời giữ các cổng lint, kiểu dữ liệu và kiểm thử của dự án.

## Kết luận

Khi đã chọn Black, hãy nhớ hai trách nhiệm: **`black .` tạo bản sửa; `black --check .` xác nhận yêu cầu định dạng**. Đứng đúng thư mục, dùng chung công cụ và cấu hình, review diff rồi giữ nguyên các cổng kiểm thử khác. Định dạng thống nhất giúp việc đọc và review dễ hơn; nó không thay thế bằng chứng rằng ứng dụng Python hoạt động đúng.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây đều dùng tag `25.1.0`, phù hợp với mốc công cụ của ca mẫu thay vì ngầm giả định phiên bản mới nhất.

1. [Black — The basics](https://github.com/psf/black/blob/25.1.0/docs/usage_and_configuration/the_basics.md): Tra cứu `--check`, `--diff`, cách báo kết quả và cấu hình qua `pyproject.toml`.
2. [Black — File collection and discovery](https://github.com/psf/black/blob/25.1.0/docs/usage_and_configuration/file_collection_and_discovery.md): Đối chiếu phạm vi dấu `.`, chọn/loại tệp và cách cấu hình được tìm thấy.
3. [Black — Schema cấu hình](https://github.com/psf/black/blob/25.1.0/src/black/resources/black.schema.json): Kiểm tra ý nghĩa và kiểu giá trị của `line-length`, `target-version`, `required-version` và các khóa loại trừ.
4. [Black — Report và return_code](https://github.com/psf/black/blob/25.1.0/src/black/report.py): Tra cứu thứ tự ưu tiên của lỗi xử lý, tệp cần format và mã thoát trong lượt kiểm tra.
5. [Black — The Black code style](https://github.com/psf/black/blob/25.1.0/docs/the_black_code_style/index.md): Tra cứu chính sách ổn định khi lên kế hoạch nâng phiên bản và phân biệt các chế độ style chưa ổn định.
