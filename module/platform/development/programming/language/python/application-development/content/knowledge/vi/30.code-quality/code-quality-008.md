# Cấu hình `.pre-commit-config.yaml` và chạy `pre-commit run --all-files` cho Ruff cùng formatter đã chọn

> **Trọng tâm bài học:** Đọc cấu hình để xác định đúng công cụ, phiên bản, tập tệp và kết quả kiểm tra dự kiến của Ruff cùng Black. **Nguyên tắc cốt lõi:** Chỉ kết luận về mã đã được chọn và thực sự kiểm tra; lint, định dạng và khả năng chuẩn bị môi trường là ba điều phải phân biệt.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của `repo`, `rev`, `hooks`, `id`, `args` và bộ lọc đường dẫn trong cấu hình pre-commit.
- Phân biệt phiên bản công cụ, trình thông dịch chạy hook và phiên bản cú pháp Python mục tiêu.
- Dự đoán đúng những tệp được chọn khi có `--all-files`.
- Phân biệt lỗi lint, sai định dạng và lỗi chuẩn bị môi trường.
- Giải thích vì sao hai hook kiểm tra cùng một tệp vẫn có thể cho hai kết quả khác nhau.
- Xác định điều gì đã được chứng minh khi tất cả hook đều đạt, và điều gì vẫn cần kiểm thử riêng.

Trong một ứng dụng Python, cùng một hàm có thể được gọi từ công cụ dòng lệnh, API hoặc tác vụ nền. Nếu mỗi người dùng một quy tắc kiểm tra khác nhau, bản sửa nhỏ dễ kéo theo tranh luận về khoảng trắng hoặc bỏ sót lỗi đơn giản. Một cấu hình chất lượng mã được lưu cùng mã nguồn giúp nhóm thống nhất cách kiểm tra trước khi đóng gói và phát hành.

Bài này chọn **Ruff làm linter và Black làm formatter duy nhất**. Ta đọc một cấu hình hoàn chỉnh, phân tích lệnh `pre-commit run --all-files`, rồi dự đoán kết quả trên một bộ mã mẫu vô hại thuộc quyền kiểm soát của người học.

> Đây là bài thực hành đọc và suy luận. Các tệp, lệnh và đầu ra bên dưới chỉ là minh họa, chưa được thực thi. Bài học không tạo repository, không cài công cụ hay môi trường hook, không thay đổi Git hook, không commit, không gọi dịch vụ và không chạy mã ứng dụng.

## 1. Ba lớp trong một lần kiểm tra

Hãy tách ba trách nhiệm thay vì coi pre-commit là một linter:

| Thành phần | Trách nhiệm trong bài | Không đảm nhiệm |
| --- | --- | --- |
| pre-commit | Đọc cấu hình, chọn tệp, điều phối hook và tổng hợp trạng thái | Tự định nghĩa toàn bộ quy tắc Python |
| Ruff | Phân tích mã theo tập luật lint đã chọn | Quyết định toàn bộ cách trình bày của Black |
| Black | Xác định mã có đúng định dạng đã chọn hay không | Phát hiện đầy đủ lỗi nghiệp vụ |

`.pre-commit-config.yaml` mô tả **cách gọi công cụ**. `pyproject.toml` trong ví dụ mô tả **chính sách của từng công cụ**. Tách hai lớp giúp người đọc thấy được cả cách điều phối lẫn tiêu chuẩn áp dụng. Cấu hình Ruff qua `pyproject.toml` được mô tả trong [tài liệu Ruff 0.9.10](https://github.com/astral-sh/ruff/blob/0.9.10/docs/configuration.md).

Việc có tệp cấu hình không đồng nghĩa Git đã tự động gọi nó khi commit. Một lần gọi thủ công bằng `pre-commit run` và việc gắn chương trình vào vòng đời Git là hai việc riêng. Bài này chỉ mô tả lần gọi thủ công, không hướng dẫn thay đổi hook của repository. Xem [cách sử dụng pre-commit](https://pre-commit.com/#usage).

### Sơ đồ suy luận một lần kiểm tra

Sơ đồ mô tả thứ tự đánh giá trên giấy, không phải một lần chạy được thực hiện trong bài. Nhánh Ruff chuyển tiếp sang Black ngay cả khi Ruff báo lỗi vì mẫu đặt `fail_fast: false`.

```mermaid
flowchart TD
    A["Tập tệp Git đang theo dõi"] --> B["Lọc files, exclude và loại tệp của hook"]
    B --> C{"Còn tệp phù hợp?"}
    C -->|Không| D["Skipped: chưa có bằng chứng mã sạch"]
    C -->|Có| E{"Môi trường hook sẵn sàng?"}
    E -->|Không| F["Chưa kiểm tra được: ghi nhận lỗi môi trường"]
    E -->|Có| G["Ruff phân tích lint, không tự sửa"]
    G --> H["Black kiểm tra và hiển thị diff, không ghi nguồn"]
    H --> I{"Cả hai hook đạt?"}
    I -->|Không| J["Phân loại lỗi và đề xuất bản sửa trên giấy"]
    I -->|Có| K["Dự kiến đạt lint và định dạng trong phạm vi mẫu"]
    J -->|Đối chiếu bản sửa giả định| G
```

### Vì sao chỉ chọn một formatter?

Trong bài này, Black là chủ sở hữu quy tắc trình bày; không bật thêm hook `ruff-format`. Ruff chỉ làm lint. Lựa chọn này khiến kết quả dễ diễn giải: báo cáo import thừa thuộc Ruff, còn đề xuất sửa khoảng trắng thuộc Black. Không cần hai formatter cùng tranh quyền sửa một tệp.

Nếu một dự án về sau cho phép Ruff tự sửa lint, cần xem lại thứ tự trước formatter. Tài liệu tích hợp của Ruff 0.9.10 lưu ý các sửa đổi lint có thể cần định dạng lại. Cấu hình của bài **không bật tự sửa**, nên ta giữ được mã đầu vào để phân tích từng lỗi. [Nguồn: tích hợp pre-commit của Ruff 0.9.10](https://github.com/astral-sh/ruff/blob/0.9.10/docs/integrations.md#pre-commit).

## 2. Bộ mã mẫu và giả định rõ ràng

Giả sử có một repository học tập riêng tên `quality-lab`, do người học sở hữu. Nó không chứa khóa truy cập, dữ liệu khách hàng, mã sản xuất hoặc tài nguyên dùng chung. Các đường dẫn trong bài được tính từ thư mục gốc repository này.

Cấu trúc giả định:

```text
quality-lab/
├── .pre-commit-config.yaml
├── pyproject.toml
├── README.md
└── quality_fixture/
    └── summary.py
```

Các tệp trên được giả định đã được Git theo dõi. Đây là dữ kiện của tình huống, không phải yêu cầu thực hiện thao tác Git. Không có cấu hình Ruff hoặc Black bổ sung trong thư mục con.

Nội dung ban đầu của `quality_fixture/summary.py`:

```python
import math


def render_summary( count:int )->str:
    return 'items=' + str( count )
```

Hàm chỉ tạo một chuỗi từ một số đếm. Nó không mở tệp, kết nối cơ sở dữ liệu, gọi API hay khởi động máy chủ. Ta cũng không gọi hàm trong bài.

Bộ mã này cố ý có hai vấn đề độc lập:

1. `math` được import nhưng không được dùng.
2. Chữ ký hàm và biểu thức trả về có khoảng trắng, dấu nháy chưa theo định dạng Black.

Với một giá trị giả định như `count = 4`, ý nghĩa mong muốn vẫn là chuỗi `items=4`. Định dạng lại không phải lý do để thay đổi cách tạo chuỗi, tên hàm hoặc hợp đồng đầu vào.

### Mốc phiên bản của ví dụ

| Thành phần | Mốc dùng để đối chiếu |
| --- | --- |
| Python có sẵn trong môi trường giả định | CPython 3.11 |
| Trình điều phối | pre-commit 4.1.0 |
| Ruff | 0.9.10, thông qua `ruff-pre-commit` tag `v0.9.10` |
| Black | 25.1.0, thông qua repository chính thức của Black |

Đây là các mốc cố định để giải thích ví dụ, **không phải tuyên bố phiên bản mới nhất hay đề nghị cài đặt**. Metadata của [pre-commit 4.1.0](https://github.com/pre-commit/pre-commit/blob/v4.1.0/setup.cfg), [Ruff 0.9.10](https://github.com/astral-sh/ruff/blob/0.9.10/pyproject.toml) và [Black 25.1.0](https://github.com/psf/black/blob/25.1.0/pyproject.toml) đều cho phép dùng Python 3.11.

## 3. Đọc cấu hình điều phối hoàn chỉnh

Đây là **nội dung mẫu**, không phải một tệp hook đã được tạo hoặc cài vào repository hiện tại:

```yaml
minimum_pre_commit_version: "4.1.0"

default_language_version:
  python: python3.11

files: '^quality_fixture/.*\.py$'
exclude: '^quality_fixture/(generated|vendor)/'
fail_fast: false

repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.9.10
    hooks:
      - id: ruff
        types_or: [python]

  - repo: https://github.com/psf/black
    rev: 25.1.0
    hooks:
      - id: black
        types_or: [python]
        args: [--check, --diff]
```

### Nguồn hook và định danh

- `repos` là danh sách nguồn hook; mỗi phần tử bắt đầu bằng dấu `-`.
- `repo` chỉ nguồn mã hook; `rev` chọn revision của nguồn đó.
- `hooks` liệt kê hook sử dụng; `id` phải có trong manifest của đúng revision.
- `args` chứa đối số thêm, không phải một chuỗi lệnh shell ghép sẵn.

Bốn vai trò trên là cấu trúc của [tệp cấu hình pre-commit](https://pre-commit.com/#plugins). YAML dùng thụt lề bằng dấu cách. Trong mẫu, `rev` nằm cùng cấp với `repo`, còn `id` nằm trong danh sách `hooks`; đưa chúng sai cấp có thể làm cấu hình không hợp lệ.

Tại tag `v0.9.10`, manifest Ruff khai báo `id: ruff`, với điểm vào `ruff check --force-exclude`. Không viết `id: ruff check`; cũng không lấy tên hook ở một phiên bản khác để ghép tùy ý với tag này. [Nguồn: manifest Ruff đã ghim](https://github.com/astral-sh/ruff-pre-commit/blob/v0.9.10/.pre-commit-hooks.yaml).

Hook Black trong tag `25.1.0` có `id: black`, điểm vào `black`. Đối số `--check` và `--diff` ở cấu hình mẫu được truyền thêm cho điểm vào đó. [Nguồn: manifest Black đã ghim](https://github.com/psf/black/blob/25.1.0/.pre-commit-hooks.yaml).

### Ba loại phiên bản không thay thế nhau

| Khai báo | Ý nghĩa trong ví dụ |
| --- | --- |
| `minimum_pre_commit_version: "4.1.0"` | Chặn runner quá cũ; không khóa runner đúng duy nhất 4.1.0 |
| `default_language_version.python: python3.11` | Chọn trình thông dịch mặc định cho hook Python nếu hook không ghi đè |
| `rev: v0.9.10` hoặc `rev: 25.1.0` | Chọn revision nguồn hook, không phải phiên bản ứng dụng |
| `target-version` trong phần cấu hình công cụ | Khai báo phiên bản Python mà mã được phân tích hoặc định dạng hướng tới |

Kiểu dữ liệu của phiên bản, đối số và bộ lọc được kiểm tra trong [schema pre-commit 4.1.0](https://github.com/pre-commit/pre-commit/blob/v4.1.0/pre_commit/clientlib.py). Việc đặt `python3.11` không tự bảo đảm máy đã có trình thông dịch đó. Đây là điều kiện có sẵn của tình huống.

Riêng repository `ruff-pre-commit` tại tag đang dùng khai báo phụ thuộc `ruff==0.9.10`. Vì vậy con số trong bài có căn cứ từ metadata, không chỉ từ cách đặt tên tag. [Nguồn: phụ thuộc của hook Ruff](https://github.com/astral-sh/ruff-pre-commit/blob/v0.9.10/pyproject.toml).

Ghim revision làm thay đổi công cụ trở nên có chủ đích; nó chưa phải khóa toàn bộ phụ thuộc bắc cầu và hệ điều hành. Khi tái lập kết quả, nhóm vẫn cần biết runner và trình thông dịch thực tế.

### Bộ lọc được chọn để giới hạn phạm vi

`files` và `exclude` trong mẫu là **biểu thức chính quy**, không phải glob của shell. Với đường dẫn `quality_fixture/summary.py`, mẫu đầu yêu cầu đúng thư mục, phần đuôi `.py` và kết thúc tên tệp. Dấu `\.` biểu diễn dấu chấm thật. Chuỗi YAML dùng dấu nháy đơn để giữ nguyên dấu gạch chéo ngược.

`exclude` loại hai nhánh con `generated/` và `vendor/` nếu chúng xuất hiện sau này. `types_or: [python]` tiếp tục giới hạn loại tệp ở mỗi hook. Bộ lọc tổng thể và bộ lọc của hook cùng tham gia chọn tệp, không thay thế nhau. Cơ chế lọc này thể hiện trong [bộ điều phối pre-commit 4.1.0](https://github.com/pre-commit/pre-commit/blob/v4.1.0/pre_commit/commands/run.py).

Không đưa thêm `.` hoặc cả thư mục vào `args`. Trong bài, pre-commit truyền danh sách tên tệp đã lọc cho hook. Thêm một thư mục có thể khiến chính công cụ tự tìm thêm tệp ngoài danh sách dự kiến.

## 4. Chính sách lint và định dạng trong `pyproject.toml`

Nội dung mẫu:

```toml
[tool.ruff]
target-version = "py311"
line-length = 88
fix = false

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F"]
ignore = []

[tool.black]
target-version = ["py311"]
line-length = 88
required-version = "25.1.0"
```

Tập luật Ruff được ghi rõ để tránh việc đọc kết quả dựa vào một mặc định không xác định. `F` bao gồm kiểm tra import không dùng; các nhóm `E4`, `E7`, `E9` bổ sung một số kiểm tra bố cục và cú pháp. Không bật toàn bộ luật `ALL` chỉ để đạt cảm giác kiểm tra nhiều hơn. Cách chọn luật theo mã hoặc tiền tố được mô tả tại [Ruff: lựa chọn luật](https://github.com/astral-sh/ruff/blob/0.9.10/docs/linter.md#rule-selection).

`fix = false` nằm dưới `[tool.ruff]`, còn `select` nằm dưới `[tool.ruff.lint]`. Cấu hình mẫu không có đối số ghi đè để bật sửa lỗi. Do đó lỗi được báo để người đọc phân tích, không tự xóa dòng import.

Cùng ghi `line-length = 88` giúp thể hiện chủ đích chung, nhưng **không tự bật luật giới hạn dòng**. Cụ thể, mẫu không chọn `E501`; không được suy ra rằng Ruff sẽ báo mọi dòng quá 88 ký tự. Ruff có cấu hình lint và cấu hình định dạng riêng. [Nguồn: cấu hình Ruff 0.9.10](https://github.com/astral-sh/ruff/blob/0.9.10/docs/configuration.md).

Với Black, `--check` báo trạng thái thay vì ghi lại tệp; `--diff` cho thấy khác biệt dự kiến. `required-version` từ chối chạy bằng phiên bản Black không phù hợp. Không có các cờ kiểm tra, cách gọi Black thông thường có thể định dạng trực tiếp tệp. Các hành vi này được mô tả trong [hướng dẫn Black 25.1.0](https://github.com/psf/black/blob/25.1.0/docs/usage_and_configuration/the_basics.md).

Lựa chọn kiểm tra thay vì tự sửa giúp bài học có một điểm quan sát ổn định: chạy lại trên đúng mã lỗi ban đầu vẫn phải báo lỗi, chứ không tự chuyển sang đạt vì mã đã bị sửa từ lần trước.

> “Không ghi lại tệp nguồn” không có nghĩa toàn bộ quá trình không có tác dụng phụ. Một lần chạy pre-commit thực tế có thể tải repository hook, chuẩn bị môi trường và ghi cache. Vì vậy không thực thi lệnh minh họa chỉ để xem đầu ra trong bài này. [Nguồn: vòng đời lần chạy đầu của pre-commit](https://pre-commit.com/#usage).

## 5. Hiểu chính xác `--all-files`

Lệnh trọng tâm, chỉ để đọc:

```bash
pre-commit run --all-files
```

Đọc từ trái sang phải:

- `pre-commit`: runner điều phối.
- `run`: yêu cầu chạy các hook được chọn.
- `--all-files`: lấy tập tệp Git đang theo dõi thay vì chỉ tập thay đổi đã stage trong trường hợp thông thường.

Trong pre-commit 4.1.0, nhánh `--all-files` lấy danh sách từ `git.get_all_files()`; hàm này dùng danh sách của Git, không quét tùy ý mọi tệp trên ổ đĩa. Một tệp mới chưa được Git theo dõi không tự trở thành đầu vào chỉ vì nằm trong thư mục. [Nguồn: lấy danh sách tệp của pre-commit](https://github.com/pre-commit/pre-commit/blob/v4.1.0/pre_commit/git.py).

Sau khi lấy danh sách, bộ lọc vẫn áp dụng. “All” không bỏ qua `files`, `exclude` hoặc loại tệp. Với các đường dẫn giả định sau:

| Đường dẫn | Git theo dõi? | Có vào hai hook của mẫu? | Lý do |
| --- | --- | --- | --- |
| `quality_fixture/summary.py` | Có | Có | Đúng thư mục, đuôi và loại tệp |
| `README.md` | Có | Không | Không khớp `files` |
| `pyproject.toml` | Có | Không phải tệp nguồn đầu vào | Chỉ được công cụ đọc làm cấu hình |
| `quality_fixture/notes.txt` | Có | Không | Không có đuôi `.py` |
| `quality_fixture/generated/schema.py` | Có | Không | Khớp `exclude` |
| `outside/summary.py` | Có | Không | Nằm ngoài thư mục cho phép |
| `quality_fixture/draft.py` | Chưa | Không trong lần gọi này | Không nằm trong tập tệp Git theo dõi |

Các hàng ngoài cấu trúc tối thiểu là tình huống bổ sung để luyện đọc bộ lọc, không phải những tệp đã được tạo. Từ bảng này có thể dự đoán tập đầu vào mà không chạy bất cứ hook nào.

### So sánh ba cách gọi

```bash
pre-commit run --all-files
pre-commit run ruff --all-files
pre-commit run black --all-files
```

Đây là **ba lựa chọn minh họa**, không phải chuỗi yêu cầu thực thi. Dòng đầu gọi cả hai hook của mẫu. Hai dòng sau chọn riêng một `id` để thu hẹp việc chẩn đoán. Chọn riêng Black không chứng minh Ruff đã đạt, và ngược lại.

Một lần gọi có `--all-files` kiểm tra nội dung hiện có của các tệp đã chọn trong cây làm việc. Đừng đồng nhất nó với việc chỉ kiểm tra đúng phần thay đổi sẽ được commit. Khi lý giải kết quả, cần biết đang quan sát bản mã nào. Nhánh chọn tệp và chế độ xử lý thay đổi được thể hiện trong [mã lệnh `run` ở pre-commit 4.1.0](https://github.com/pre-commit/pre-commit/blob/v4.1.0/pre_commit/commands/run.py).

## 6. Sản phẩm mẫu: dự đoán kết quả trên fixture

Giả sử điều kiện môi trường đã đáp ứng, không có lỗi tải công cụ và chỉ có fixture tối thiểu ở trên. Mọi kết quả dưới đây là **dự kiến theo cấu hình**, không phải log thu được từ một lần chạy.

**Kịch bản đầu-cuối:** Nhóm duy trì CLI Python trong repository học tập `quality-lab` sở hữu riêng, dùng CPython 3.11 và các mốc công cụ ở mục 2. Đầu vào gồm fixture `quality_fixture/summary.py` được Git theo dõi, cấu hình điều phối đầy đủ ở mục 3 và chính sách công cụ ở mục 4. Sản phẩm đầu ra là bản mã sửa hoàn chỉnh ở lần quan sát C, kèm ma trận dự đoán cho từng bản trung gian; chuỗi mong muốn với `count = 4` vẫn là `items=4`. Mọi bản sửa dưới đây chỉ nằm trong tài liệu để đối chiếu, không được áp dụng lên repository hay thực thi.

### Lần quan sát A: giữ nguyên mã ban đầu

Ruff dự kiến phát hiện `F401` ở import `math`. Luật này kiểm tra import không dùng; định dạng lại khoảng trắng không làm biến mất import đó. [Nguồn: luật unused-import của Ruff 0.9.10](https://github.com/astral-sh/ruff/blob/0.9.10/crates/ruff_linter/src/rules/pyflakes/rules/unused_import.rs).

Black dự kiến đề xuất sửa chữ ký hàm, khoảng trắng trong lời gọi và dấu nháy. Định dạng thống nhất khoảng trắng và dấu nháy là một phần của [style Black 25.1.0](https://github.com/psf/black/blob/25.1.0/docs/the_black_code_style/current_style.md).

Minh họa rút gọn trạng thái:

```text
ruff ........................................ Failed
black ....................................... Failed
```

Các dấu chấm chỉ để dễ nhìn. Chi tiết cần tìm là tên hook, mã luật lint, tên tệp và thông báo cần định dạng; không dựa vào số dấu chấm hoặc thời gian chạy.

Phần khác biệt Black dự kiến gợi ý, đã bỏ header và các dòng không đổi:

```diff
-def render_summary( count:int )->str:
-    return 'items=' + str( count )
+def render_summary(count: int) -> str:
+    return "items=" + str(count)
```

Diff này **không xóa `import math`**. Trong chế độ đã cấu hình, nó cũng không được tự áp dụng vào tệp.

Vì `fail_fast: false`, lỗi ở Ruff không phải lý do dừng trước Black. Điều này hữu ích khi đọc lần báo cáo đầu: hai loại vấn đề xuất hiện độc lập thay vì lỗi định dạng bị che sau lỗi lint.

### Lần quan sát B: chỉ sửa lint bằng tay trên bản mẫu

Giả sử người học đề xuất một bản sửa trên giấy: bỏ import không dùng, chưa chỉnh cách trình bày.

```python
def render_summary( count:int )->str:
    return 'items=' + str( count )
```

Dự kiến Ruff đạt với tập luật của bài; Black vẫn không đạt. Tình huống này chứng minh “lint sạch” chưa có nghĩa “định dạng đúng”.

### Lần quan sát C: bản sửa hoàn chỉnh để tự đối chiếu

```python
def render_summary(count: int) -> str:
    return "items=" + str(count)
```

Dự kiến hai hook đều đạt và không yêu cầu sửa nguồn. Nếu tiếp tục quan sát trên cùng bản mã, cùng công cụ và cấu hình, trạng thái mong đợi vẫn là đạt.

Ma trận tổng hợp:

| Bản mã giả định | Ruff | Black kiểm tra | Có tự sửa nguồn bởi cấu hình mẫu? |
| --- | --- | --- | --- |
| Bản đầu có import thừa và sai định dạng | Không đạt | Không đạt | Không |
| Chỉ bỏ import thừa | Đạt | Không đạt | Không |
| Chỉ áp dụng định dạng, giữ import thừa | Không đạt | Đạt | Không |
| Bỏ import thừa và định dạng đúng | Đạt | Đạt | Không |

Không cần chạy hàm để suy luận ma trận. Ta đang đánh giá các thuộc tính tĩnh của mã và chính sách kiểm tra.

### Cách hiểu mã thoát và trạng thái

Với Black 25.1.0 ở chế độ `--check`, mã thoát `0` nghĩa là không cần định dạng lại; `1` nghĩa là có tệp cần định dạng lại; `123` biểu thị lỗi mà tài liệu yêu cầu điều tra. Đây là mã của Black, không nên mặc định mọi mã lỗi ở lớp runner đều giữ nguyên con số của công cụ. [Nguồn: mã thoát Black](https://github.com/psf/black/blob/25.1.0/docs/usage_and_configuration/the_basics.md#--check).

Ở lớp pre-commit, cần đọc cả trạng thái từng hook lẫn nguyên nhân. `Skipped` vì không có tệp phù hợp không chứng minh fixture sạch. `Failed` cũng không luôn là lỗi mã nguồn: công cụ có thể chưa chuẩn bị được môi trường. Cách runner tổng hợp thất bại và phát hiện tệp bị sửa nằm trong [mã điều phối hook](https://github.com/pre-commit/pre-commit/blob/v4.1.0/pre_commit/commands/run.py).

### Phân tích thiết kế và nhánh ngoại lệ

1. **Giới hạn đầu vào trước khi đọc lỗi:** `files` chỉ cho phép `quality_fixture/` và `exclude` bỏ mã sinh, mã bên ngoài. Vì vậy ma trận kết quả chỉ có ý nghĩa với fixture thuộc phạm vi, không trở thành tuyên bố chất lượng cho cả ứng dụng.
2. **Tách chẩn đoán khỏi sửa nguồn:** Ruff không bật tự sửa; Black có `--check` và `--diff`. Nhờ giữ nguyên bản quan sát A, có thể đối chiếu độc lập lỗi import với lỗi trình bày và đề xuất bản sửa tối thiểu không đổi hợp đồng của hàm.
3. **Chỉ định một chủ sở hữu định dạng:** Black quyết định trình bày, còn Ruff áp dụng các nhóm luật lint đã nêu. Ghim revision và khai báo chính sách giúp mỗi ô trong ma trận truy ngược được về công cụ chịu trách nhiệm, thay vì suy ra rằng một hook đạt thì hook kia cũng đạt.

**Nhánh biên:** Nếu `summary.py` chưa được Git theo dõi, nó không vào tập đầu vào của `--all-files`; khi không còn tệp phù hợp, cả hai hook có thể bị bỏ qua. Sản phẩm phân tích phải ghi “chưa kiểm tra fixture”, không sao chép kết luận đạt từ lần quan sát C. Tương tự, nếu thiếu `python3.11`, nhánh chuẩn bị môi trường chưa hoàn tất nên chưa được áp dụng ma trận lint/định dạng cho lần quan sát đó.

## Lỗi thường gặp và cách sửa

### Chẩn đoán theo triệu chứng, không sửa chính sách để che lỗi

| Triệu chứng / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể / điều cần đối chiếu trước | Kết luận tránh vội đưa ra |
| --- | --- | --- | --- |
| Cấu hình bị từ chối trước khi hook bắt đầu | Sai tên tệp, thụt lề hoặc kiểu dữ liệu làm runner chưa thể điều phối hook. | Đối chiếu tên `.pre-commit-config.yaml`; đặt `rev` cùng cấp `repo`, `id` trong `hooks`, `args` là danh sách như mẫu mục 3. | “Mã Python có lỗi” |
| Không tìm thấy hook `id` | Tên hook không tồn tại trong manifest của revision đã chọn nên công cụ chưa phân tích mã. | Đối chiếu manifest của đúng `repo` và `rev`: với mẫu này dùng `id: ruff`, không dùng `id: ruff check`; Black dùng `id: black`. | “Cứ đổi `id` theo một bài hướng dẫn khác” |
| Không tìm thấy `python3.11` | Trình thông dịch cấu hình cho hook không sẵn có; đây không phải lỗi cú pháp của ứng dụng. | Ghi nhận điều kiện môi trường chưa đạt và chỉ diễn giải kết quả dưới giả định môi trường có CPython 3.11 như mục 2; không đổi `target-version` để che lỗi. | “Cần hạ phiên bản cú pháp của ứng dụng” |
| Lỗi tải nguồn hoặc chuẩn bị môi trường | Nguồn chưa truy cập được hoặc môi trường hook chưa chuẩn bị xong; không có bằng chứng lint đã chạy. | Phân loại là “chưa kiểm tra được”, đối chiếu khả năng truy cập nguồn và trạng thái môi trường; không thay báo cáo đó bằng kết luận mã đạt hoặc không đạt. | “Ruff đã kiểm tra và phát hiện lỗi” |
| Cả hai hook đều bỏ qua fixture | Tệp chưa được theo dõi hoặc bị bộ lọc loại; báo cáo im lặng không xác nhận chất lượng fixture. | Lập lại bảng Git theo dõi, `files`, `exclude`, loại tệp cho từng đường dẫn như mục 5; sửa đề xuất phạm vi nếu fixture bị loại nhầm, không loại cả mã nguồn để báo xanh. | “Tất cả mã đều đạt” |
| Ruff đạt nhưng Black thất bại | Lint và định dạng là hai chính sách khác nhau; bỏ import thừa chưa sửa khoảng trắng. | Đối chiếu diff Black với bản mã; đề xuất chuẩn hóa chữ ký hàm và dấu nháy như bản 6C, không tắt luật lint hay thêm formatter thứ hai. | “Ruff làm việc sai” |
| Chạy lại bản lỗi vẫn thất bại | Mẫu chỉ kiểm tra, không tự sửa; cùng nội dung lỗi vẫn tạo cùng vấn đề. | Đối chiếu `fix = false` và `args: [--check, --diff]`; đề xuất bản sửa tối thiểu trên giấy trước khi dự đoán lại, không coi việc lặp lệnh là cách chữa lỗi. | “Chạy nhiều lần sẽ tự hết lỗi” |
| Có thay đổi nguồn ngoài dự kiến | Đối số tự sửa, hook hoặc tích hợp editor khác có thể ghi nguồn; `--all-files` chỉ chọn tập tệp. | Đối chiếu đối số thực tế và cấu hình editor với mẫu; trong đề xuất đọc tĩnh, bỏ `--fix`, giữ Black `--check --diff`, không thêm `.` vào `args`. | “`--all-files` vốn luôn chỉ đọc” |

Bảng này là quy trình suy luận; không yêu cầu tự động cài lại, cập nhật hook hoặc thay cấu hình máy. Một lỗi môi trường cần được ghi nhận là **chưa kiểm tra được**, không thay bằng kết quả đạt hay không đạt về chất lượng mã.

Không bỏ qua toàn bộ `F401` chỉ để fixture chuyển xanh. Mục tiêu của bài là thấy và hiểu import thừa. Tương tự, không loại cả thư mục nguồn khỏi `files` để làm báo cáo im lặng. Bộ lọc đúng phải phản ánh phạm vi được nhóm chủ động lựa chọn.

## 7. Liên hệ với quy trình ứng dụng Python

Đối với CLI, web API hoặc worker nền, một thay đổi định dạng nên được tách rõ khỏi thay đổi hành vi. Nếu vừa đổi quy tắc công cụ vừa sửa nghiệp vụ trong cùng một bản vá lớn, người review sẽ khó nhận ra điều gì thực sự thay đổi đầu ra ứng dụng.

Khi dự án quyết định áp dụng cơ chế này thật, thiết kế cần trả lời được:

- Những nhánh mã nào thuộc phạm vi kiểm tra: mã ứng dụng, kiểm thử, script vận hành hay mã sinh tự động?
- Đâu là formatter duy nhất, và editor có dùng cùng chính sách hay không?
- Nhóm muốn hook chỉ báo lỗi hay được phép sửa tệp? Người chạy cần biết trước lựa chọn này.
- Phiên bản runner và công cụ được ghi nhận ở đâu để so sánh kết quả máy cá nhân với CI?
- Khi đổi phiên bản, ai xem lại phần khác biệt định dạng và các chẩn đoán mới?

Đây là các quyết định thiết kế, không phải các thao tác được thực hiện trong bài. Cấu hình mẫu cố ý chỉ bao phủ `quality_fixture/`; nếu áp dụng nguyên xi cho dự án khác, nó **không kiểm tra toàn bộ mã của dự án đó**.

Ngay cả khi hai hook đều đạt, chưa có căn cứ nói rằng:

- API trả đúng mã trạng thái hoặc xác thực đúng quyền truy cập.
- Truy vấn và migration cơ sở dữ liệu đúng.
- Tác vụ nền có thể chạy lại an toàn.
- Gói phân phối chứa đủ tài nguyên.
- Máy chủ WSGI hoặc ASGI khởi động và phục vụ được yêu cầu.

Các khẳng định trên cần những phép kiểm thử hoặc kiểm tra phát hành tương ứng. Lint và định dạng là một lớp kiểm tra sớm, không phải chứng nhận ứng dụng đã sẵn sàng triển khai.

## Bài thực hành

Tất cả bài sau độc lập, chỉ yêu cầu viết lời giải trong tài liệu. Không tạo tệp fixture thật, không cài công cụ, không chạy lệnh, không cài Git hook và không gọi mã ứng dụng.

### Bài 1. Ghép revision và định danh hook

**Đầu vào:** Bản đề xuất dùng nguồn `astral-sh/ruff-pre-commit` tại `v0.9.10` với `id: ruff check`, và nguồn `psf/black` tại `25.1.0` với `id: black`. Manifest và lựa chọn formatter được mô tả ở mục 3.

**Đầu ra cần nộp:** Bảng hai hàng gồm nguồn, revision, `id` đúng và vai trò lint/format; chỉ ra chính xác một chỗ sai trong đề xuất và xác nhận có cần thêm hook `ruff-format` không.

### Bài 2. Xác định tập tệp ở biên bộ lọc

**Đầu vào:** Dùng nguyên bộ lọc của mục 3. Năm tệp đã được Git theo dõi là `quality_fixture/summary.py`, `quality_fixture/generated/schema.py`, `quality_fixture/vendor/tool.py`, `outside/job.py`, `quality_fixture/notes.txt`. Tệp thứ sáu `quality_fixture/draft.py` có trên đĩa nhưng chưa được theo dõi.

**Đầu ra cần nộp:** Bảng sáu hàng ghi có/không được truyền cho hai hook của mẫu trong lời gọi `pre-commit run --all-files`, mỗi hàng có lý do. Không đề xuất thêm thao tác Git để thay đổi đầu vào đề bài.

### Bài 3. Không biến thiếu bằng chứng thành kết quả đạt

**Đầu vào:** Hai báo cáo giả định độc lập: A ghi không tìm thấy `python3.11` khi chuẩn bị môi trường; B ghi hai hook `Skipped` vì không còn tệp nào khớp bộ lọc. Không có log nào xác nhận fixture đã được Ruff hoặc Black phân tích.

**Đầu ra cần nộp:** Với từng báo cáo, viết một câu kết luận chất lượng mã được phép đưa ra và hai điều kiện/dữ kiện cần đối chiếu trước khi suy luận tiếp. Giải thích vì sao không được kết luận “fixture sạch” hoặc “fixture có lỗi lint”.

### Bài 4. Rà soát đề xuất cấu hình không tự sửa

**Đầu vào:** Vẫn dùng đúng hai nguồn, revision, bộ lọc và `pyproject.toml` của bài. Một đề xuất thay cấu hình hai hook như sau:

```yaml
hooks:
  - id: ruff
    types_or: [python]
    args: [--fix, .]
```

```yaml
hooks:
  - id: black
    types_or: [python]
```

**Đầu ra cần nộp:** Viết lại hai khối `hooks` sao cho không tự sửa nguồn và chỉ nhận danh sách tệp đã lọc từ pre-commit. Nêu ba lý do cho các thay đổi; dự đoán riêng Ruff và Black trên fixture ban đầu có import thừa và sai định dạng. Hai khối ở đây thuộc hai mục `repo` riêng, không phải hai khóa `hooks` trong cùng một mapping.

<details>
<summary>Đáp án gợi ý: Bài thực hành 1–4</summary>

**Bài 1.**

| Nguồn | Revision | `id` đúng | Vai trò |
| --- | --- | --- | --- |
| `astral-sh/ruff-pre-commit` | `v0.9.10` | `ruff` | Lint |
| `psf/black` | `25.1.0` | `black` | Formatter duy nhất |

`ruff check` là cách gọi công cụ, không phải định danh trong manifest ở revision này. Không thêm `ruff-format` vì Black đã sở hữu chính sách định dạng; tên tag của hai nguồn phải được giữ đúng, không tự đồng nhất tiền tố `v`.

**Bài 2.**

| Đường dẫn | Vào hai hook? | Lý do |
| --- | --- | --- |
| `quality_fixture/summary.py` | Có | Được theo dõi, khớp thư mục và loại Python, không bị loại |
| `quality_fixture/generated/schema.py` | Không | Khớp `exclude` nhánh `generated/` |
| `quality_fixture/vendor/tool.py` | Không | Khớp `exclude` nhánh `vendor/` |
| `outside/job.py` | Không | Không khớp `files` |
| `quality_fixture/notes.txt` | Không | Không khớp đuôi `.py` trong `files` |
| `quality_fixture/draft.py` | Không | Chưa thuộc tập tệp Git theo dõi |

Hai hook có cùng bộ lọc loại tệp trong mẫu nên nhận cùng tập một tệp. `--all-files` không vô hiệu hóa bộ lọc và không tự đưa tệp chưa theo dõi vào tập đó.

**Bài 3.** A: “Chưa kiểm tra được fixture vì môi trường hook chưa sẵn sàng”; đối chiếu khai báo trình thông dịch của hook và điều kiện CPython 3.11 có sẵn trong tình huống. B: “Fixture chưa được kiểm tra vì không có đầu vào phù hợp”; đối chiếu trạng thái Git theo dõi và chuỗi điều kiện `files`/`exclude`/loại tệp của hook. Cả hai thiếu bước công cụ phân tích nguồn, nên không có căn cứ kết luận đạt hoặc lỗi lint; cũng không được lấy một tình huống để bù bằng chứng cho tình huống kia.

**Bài 4.** Khối trong mục nguồn Ruff:

```yaml
hooks:
  - id: ruff
    types_or: [python]
```

Khối trong mục nguồn Black:

```yaml
hooks:
  - id: black
    types_or: [python]
    args: [--check, --diff]
```

Ba lý do: (1) bỏ `--fix` để không ghi đè chính sách `fix = false`; (2) bỏ `.` để công cụ không tự quét thêm ngoài danh sách tên tệp đã lọc; (3) thêm `--check` và `--diff` để Black báo cần định dạng và hiển thị đề xuất thay vì ghi nguồn. Với giả định môi trường sẵn sàng và fixture được chọn, Ruff dự kiến không đạt vì `F401`; Black dự kiến không đạt vì cần định dạng. Đây là suy luận, không phải log kiểm tra thực tế.

</details>

## Câu hỏi tự kiểm tra

Không thực thi lệnh và không sửa hook. Chỉ dùng cấu hình, fixture và các giả định đã cho để trả lời:

1. Vì sao `rev: v0.9.10` đi với `id: ruff` trong ví dụ, trong khi Black dùng `rev: 25.1.0`?
2. Khi thêm giả định có tệp được Git theo dõi `quality_fixture/vendor/tool.py`, nó có vào hai hook không?
3. Một người lưu `quality_fixture/draft.py` nhưng Git chưa theo dõi. Vì sao `--all-files` không đủ để kiểm tra nó?
4. Vì sao chỉ xóa `import math` chưa làm toàn bộ lần kiểm tra đạt?
5. Nếu Black báo cần định dạng lại, chạy lại ngay mà không đổi nội dung có tự làm nguồn đúng định dạng không?
6. Có thể dùng kết quả Black đạt để kết luận không còn import thừa không?
7. Người đọc nhìn thấy hai dòng `Skipped`. Cần kiểm chứng điều gì trước khi báo bài đã hoàn thành?
8. Đề xuất bản sửa ít nhất cho fixture ban đầu sao cho cả hai công cụ dự kiến đạt, nhưng không đổi chuỗi đầu ra mong muốn.
9. `minimum_pre_commit_version` có bảo đảm mọi thành viên dùng cùng một bản runner không?
10. Vì sao các cờ không tự sửa mã vẫn chưa đủ để gọi một lần chạy pre-commit thực tế là không có tác dụng phụ?

<details>
<summary>Đáp án gợi ý: Câu hỏi tự kiểm tra 1–10</summary>

1. `id` phải khớp manifest tại revision đã chọn. Tiền tố `v` thuộc tên tag của repository Ruff; không tự thêm nó cho tag Black.
2. Không. Nhánh `vendor/` khớp `exclude`, dù tệp là Python và được theo dõi.
3. Tập đầu vào xuất phát từ các tệp Git theo dõi; lưu trên ổ đĩa chưa đáp ứng điều kiện ấy.
4. Vấn đề lint đã được xử lý nhưng chữ ký hàm, khoảng trắng và dấu nháy vẫn cần theo chính sách Black.
5. Không. `--check` và `--diff` chỉ kiểm tra và hiển thị đề xuất trong cấu hình này.
6. Không. Black đạt về định dạng; import không dùng do Ruff phát hiện theo luật của bài.
7. Cần xác nhận fixture thuộc tập tệp được theo dõi và thực sự vượt qua mọi bộ lọc. Bỏ qua không đồng nghĩa đã kiểm tra.
8. Bản ở mục 6C: bỏ import thừa, chuẩn hóa chữ ký hàm và biểu thức trả về. Không đổi thuật toán tạo chuỗi.
9. Không. Đó là ràng buộc phiên bản tối thiểu, không phải khóa phiên bản chính xác.
10. Runner có thể phải tải mã hook, chuẩn bị môi trường và ghi cache. Bài này chỉ mô tả, không thực hiện các bước đó.

</details>

### Tiêu chí tự đánh giá

Một lời giải tốt phải chỉ ra **đường đi từ cấu hình đến kết quả**, không chỉ chép từ “đạt” hoặc “không đạt”:

- Xác định đúng hai hook và phiên bản đã ghim.
- Chọn đúng tệp trước khi suy luận lỗi.
- Gắn từng chẩn đoán với đúng công cụ.
- Phân biệt kiểm tra với tự sửa và phân biệt bỏ qua với kiểm tra thành công.
- Đưa ra bản sửa tối thiểu, giữ nguyên ý nghĩa hàm.
- Ghi rõ kết quả là dự kiến, chưa có lần thực thi xác nhận.

## Checklist trước khi xuất bản

- [ ] Ghi rõ đây là phân tích tĩnh với fixture học tập sở hữu riêng, không phải kết quả chạy thực tế.
- [ ] Đối chiếu `repo`, `rev` và `id` với manifest đúng revision cho cả Ruff và Black.
- [ ] Xác nhận Black là formatter duy nhất; không có hook `ruff-format` thứ hai trong mẫu.
- [ ] Phân biệt runner tối thiểu 4.1.0, trình thông dịch `python3.11` và `target-version` của công cụ.
- [ ] Truy được từng đường dẫn đầu vào qua trạng thái Git theo dõi, `files`, `exclude` và bộ lọc loại tệp.
- [ ] Giữ `fix = false`, không truyền `--fix`, không thêm `.` vào đối số Ruff trong đề xuất.
- [ ] Giữ Black ở `--check` và `--diff`, không diễn giải diff như thay đổi đã được áp dụng.
- [ ] Đối chiếu đủ bốn hàng ma trận lint/định dạng và bản sửa tối thiểu không đổi chuỗi đầu ra mong muốn.
- [ ] Có nhánh “chưa kiểm tra được” cho lỗi môi trường và nhánh không kết luận đạt khi hook bị bỏ qua.
- [ ] Không dùng kết quả lint/format để tuyên bố kiểm thử nghiệp vụ, đóng gói hay máy chủ ứng dụng đã đạt.

## Tổng kết

Điểm cốt lõi: cấu hình phải trả lời được **công cụ nào, phiên bản nào, tệp nào và chế độ nào**. Khi bốn điều đó rõ ràng, `pre-commit run --all-files` mới có kết quả mà cả nhóm có thể giải thích nhất quán.

## Tài liệu tham khảo

- [Cấu hình và CLI của pre-commit](https://pre-commit.com/): khái niệm repository, hook và lần chạy thủ công.
- [Nguồn pre-commit tại v4.1.0](https://github.com/pre-commit/pre-commit/tree/v4.1.0/pre_commit): đối chiếu hành vi cụ thể của mốc runner trong bài.
- [Manifest Ruff tại v0.9.10](https://github.com/astral-sh/ruff-pre-commit/blob/v0.9.10/.pre-commit-hooks.yaml): xác nhận định danh và điểm vào hook.
- [Tài liệu Ruff tại 0.9.10](https://github.com/astral-sh/ruff/tree/0.9.10/docs): cấu hình và luật lint theo đúng mốc đã chọn.
- [Manifest Black tại 25.1.0](https://github.com/psf/black/blob/25.1.0/.pre-commit-hooks.yaml) và [hướng dẫn tùy chọn Black cùng phiên bản](https://github.com/psf/black/blob/25.1.0/docs/usage_and_configuration/the_basics.md): định danh hook, chế độ kiểm tra và định dạng.
