# Chạy Ruff, formatter đã chọn và kiểm tra kiểu trong CI với chế độ báo lỗi khi mã chưa đạt chuẩn

> **Trọng tâm bài học:** thiết kế ba cổng Ruff lint, Ruff formatter và mypy chỉ báo trạng thái của mã đầu vào, không tự sửa mã trong CI. **Nguyên tắc cốt lõi:** chỉ chấp nhận khi cả ba cổng trả `0`, giữ nguyên lỗi của từng cổng và không cấp quyền hay bí mật ngoài nhu cầu phân tích fixture.

## Mục tiêu học tập

- Phân biệt lỗi lint, khác biệt định dạng và lỗi kiểu dữ liệu.
- Dùng cùng cấu hình và phiên bản công cụ cho máy phát triển và CI.
- Chọn chế độ kiểm tra không ghi sửa đổi vào mã nguồn.
- Giữ nguyên mã thoát lỗi qua shell và hệ thống CI.
- Giải thích vì sao quyền chỉ đọc, môi trường tạm và không chạy ứng dụng là đủ cho fixture này.

Một pipeline có thể hiện màu xanh dù mã vẫn sai chuẩn: linter bị bật chế độ luôn thành công, formatter âm thầm sửa tệp, hoặc lệnh kiểm tra kiểu bị che mã thoát. Mục tiêu của bài này là thiết kế ba cổng kiểm tra độc lập, chỉ chấp nhận mã đã đạt chuẩn và không tự sửa mã nguồn trong CI.

Trong phạm vi phát triển ứng dụng Python, các cổng này nằm trước bước đóng gói và phát hành, dùng được cho công cụ dòng lệnh lẫn dịch vụ web. Chúng không cần khởi động API, máy chủ WSGI/ASGI, tác vụ nền hay kết nối cơ sở dữ liệu. Kiểm thử hành vi và triển khai là những bước khác, không được coi là đã hoàn thành chỉ vì ba cổng đều xanh.

> **Phạm vi minh họa:** chỉ dùng fixture nhỏ do người học sở hữu trong repository học tập. Mọi lệnh, workflow và kết quả dưới đây là thiết kế để đọc, phân tích; bài này không yêu cầu thực thi, tạo workflow trên dịch vụ hay sửa thiết lập repository. Các kết quả đều là dự kiến từ phân tích tĩnh, không phải log đã chạy. Không dùng bí mật, dữ liệu thật, tài khoản sản xuất hoặc dịch vụ bên ngoài của ứng dụng.

## 1. Hợp đồng của cổng kiểm tra

Gọi ba kết quả lần lượt là `L`, `F`, `T`. Điều kiện chấp nhận là:

```text
quality_pass = (L == 0) AND (F == 0) AND (T == 0)

Mã nguồn + cấu hình đã review
        |
        +--> Ruff lint ----------+
        +--> Ruff formatter -----+--> Tất cả đạt --> Bước kiểm thử/đóng gói riêng
        +--> mypy ---------------+
                    |
                 Có lỗi --> Dừng chấp nhận thay đổi; không tự sửa hoặc phát hành
```

Lỗi cài công cụ, tệp cấu hình không hợp lệ, tiến trình bị hủy hoặc công cụ không tìm thấy cũng không phải kết quả đạt. Không chuyển những trường hợp này thành “không có vi phạm”.

Sơ đồ sau diễn đạt quan hệ chấp nhận của ba cổng; đây là thiết kế, không phải hình chụp một lần chạy CI:

```mermaid
flowchart TD
    A["Commit fixture và cấu hình đã review"] --> B["Chuẩn bị công cụ trong môi trường tạm"]
    B --> L["Ruff lint không tự sửa"]
    B --> F["Ruff formatter chỉ kiểm tra"]
    B --> T["mypy phân tích kiểu"]
    L --> J["Đối chiếu đủ ba kết quả và đầu vào"]
    F --> J
    T --> J
    J --> K{"Cả ba trả 0 và đầu vào nguyên vẹn?"}
    K -->|Có| P["Đạt chính sách ba cổng"]
    K -->|Không| R["Từ chối chấp nhận và điều tra lỗi"]
    B -->|Chuẩn bị thất bại| R
```

### Ba vai trò khác nhau

| Cổng | Câu hỏi chính | Ví dụ lỗi | Không chứng minh được |
|---|---|---|---|
| Ruff lint | Mã có vi phạm tập quy tắc đã chọn không? | Import không dùng, tên chưa định nghĩa | Nghiệp vụ tính đúng |
| Formatter | Tệp hiện tại đã đúng định dạng thống nhất chưa? | Dấu nháy, cách xuống dòng | Kiểu trả về đúng |
| mypy | Việc sử dụng kiểu có khớp các khai báo được phân tích không? | Hàm hứa trả `int` nhưng trả `str` | Dữ liệu từ mạng luôn hợp lệ |

Bài chọn **Ruff formatter** làm formatter duy nhất và **mypy** làm bộ kiểm tra kiểu. `ruff check` và `ruff format --check` là hai cổng riêng dù cùng một chương trình. Không thêm Black vào cùng fixture; Ruff không khuyến nghị dùng hai formatter thay phiên nhau liên tục vì vẫn có những khác biệt định dạng. [Tài liệu formatter Ruff 0.11.13](https://github.com/astral-sh/ruff/blob/0.11.13/docs/formatter.md)

## 2. Fixture thuần tính toán và mốc phiên bản

Cấu trúc dự kiến của repository học tập:

```text
quality-fixture/
├── pyproject.toml
├── cart.py
└── .github/
    └── workflows/
        └── quality.yml
```

Nội dung `cart.py` cơ sở:

```python
def subtotal(unit_price: int, quantity: int) -> int:
    return unit_price * quantity


def receipt_line(name: str, unit_price: int, quantity: int) -> str:
    amount = subtotal(unit_price, quantity)
    return f"{name}: {amount}"
```

Các con số trong tình huống là số nguyên giả lập; không có giao dịch thanh toán. Tệp chỉ định nghĩa hai hàm, không tự gọi hàm, đọc tệp, mở mạng, ghi cơ sở dữ liệu hoặc khởi động máy chủ. Chẳng hạn, với đầu vào giả định `12000` và `2`, phép nhân cho `24000`; đây là suy luận số học, không phải một lần chạy ứng dụng.

Mốc công cụ dùng xuyên suốt ví dụ:

| Thành phần | Mốc dùng trong bài | Mục đích |
|---|---|---|
| Python | Nhánh `3.12` trên Linux | Thống nhất đích phân tích và môi trường công cụ |
| Ruff | `0.11.13` | Lint và định dạng từ cùng bản phát hành |
| mypy | `1.15.0` | Cố định hành vi kiểm tra kiểu của ví dụ |

Đây là các mốc minh họa đã đối chiếu tài liệu theo tag, **không phải tuyên bố phiên bản mới nhất**. Giá trị `3.12` chưa khóa bản vá Python; hai pin trực tiếp cũng chưa khóa toàn bộ phụ thuộc bắc cầu. Khi cần tái lập chặt chẽ, nhóm còn phải quản lý bản vá, image runner và lockfile có hash đã review. Nâng phiên bản công cụ là thay đổi riêng, cần đọc ghi chú phát hành và đánh giá lại kết quả dự kiến.

## 3. Một cấu hình rõ ràng cho cả ba cổng

`pyproject.toml` dự kiến:

```toml
[tool.ruff]
target-version = "py312"
line-length = 88
preview = false
fix = false
fix-only = false

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F", "I"]

[tool.ruff.format]
quote-style = "double"
indent-style = "space"
line-ending = "lf"

[tool.mypy]
python_version = "3.12"
strict = true
warn_unused_ignores = true
show_error_codes = true
no_site_packages = true
plugins = []
```

Những lựa chọn quan trọng:

- `target-version` và `python_version` cùng hướng tới Python 3.12. Không để máy phát triển suy ra một đích, CI suy ra đích khác.
- Tập lint ghi rõ nhóm `E4`, `E7`, `E9`, `F` và `I`; nhóm `I` phụ trách quy tắc sắp xếp import. Không dùng `ALL` rồi xử lý hàng loạt cảnh báo ngoài nhu cầu fixture.
- `line-length = 88` là tham số định dạng, không phải cam kết mọi dòng đều ngắn hơn 88 ký tự. Tập quy tắc này không bật `E501`.
- `fix = false` và `fix-only = false` thể hiện chủ đích không sửa. Cổng lint còn có `--no-fix` để không phụ thuộc vào việc người đọc nhớ mặc định.
- `plugins = []` giữ fixture không dùng plugin mypy tùy chỉnh. Không cài ứng dụng hoặc plugin do thay đổi chưa được tin cậy đưa vào.
- `no_site_packages = true` phù hợp với tệp không dùng thư viện bên thứ ba. Khi chuyển sang ứng dụng web thật, phải thiết kế lại môi trường stub/phụ thuộc; không sao chép lựa chọn này một cách máy móc.

Ruff hỗ trợ các phần cấu hình lint và formatter trong `pyproject.toml`; tham số dòng lệnh có thể ghi đè cấu hình. Vì vậy cần review cả lệnh CI, không chỉ review tệp TOML. [Cấu hình Ruff 0.11.13](https://github.com/astral-sh/ruff/blob/0.11.13/docs/configuration.md)

mypy hỗ trợ phần `[tool.mypy]` trong TOML. Bộ tùy chọn do `strict` bật có thể đổi theo phiên bản, nên nhãn “strict” không thay thế việc cố định công cụ. [Cấu hình mypy 1.15.0](https://github.com/python/mypy/blob/v1.15.0/docs/source/config_file.rst), [tham số mypy 1.15.0](https://github.com/python/mypy/blob/v1.15.0/docs/source/command_line.rst)

## 4. Ba lệnh kiểm tra không tự sửa mã

Giả định các công cụ đúng phiên bản đã có trên `PATH` và thư mục hiện hành là gốc fixture. Các lệnh dưới đây chỉ là nội dung để phân tích:

```bash
ruff check --config pyproject.toml --no-fix --no-cache cart.py
ruff format --config pyproject.toml --check --no-cache cart.py
mypy --config-file pyproject.toml --no-incremental --cache-dir=/dev/null cart.py
```

### 4.1. Lint: phát hiện rồi trả lỗi

`ruff check` kiểm tra quy tắc. Không thêm `--fix`, `--fix-only`, `--unsafe-fixes` hay `--add-noqa` vào cổng này. Không dùng `--exit-zero`, vì nó làm vi phạm lint không còn gây mã thoát khác không. Các cờ đảo như `--no-fix` có trong CLI của mốc Ruff đã chọn. [CLI Ruff 0.11.13](https://github.com/astral-sh/ruff/blob/0.11.13/crates/ruff/src/args.rs)

### 4.2. Formatter: kiểm tra trạng thái hiện tại

`ruff format --check` báo rằng tệp cần định dạng nhưng không ghi phiên bản đã định dạng trở lại tệp. Chạy `ruff format` không có `--check` là thao tác sửa mã, không đáp ứng hợp đồng cổng này. Tương tự, `--exit-non-zero-on-format` không thay thế `--check`: báo lỗi sau khi sửa vẫn là đã sửa. [Chế độ kiểm tra formatter Ruff 0.11.13](https://github.com/astral-sh/ruff/blob/0.11.13/docs/formatter.md)

### 4.3. Kiểm tra kiểu: không chạy chương trình đích

mypy phân tích tệp được chỉ định; không cần gọi `python cart.py`. Không dùng `--install-types` trong cổng vì bài không cần tự cài thêm stub trong lúc kiểm tra. `--no-incremental` không đủ để ngăn ghi cache: mypy vẫn có thể ghi cache khi tắt incremental. Trên Linux, `--cache-dir=/dev/null` vô hiệu hóa việc ghi cache theo tài liệu; đường dẫn tương ứng trên Windows là `nul`, không phải `/dev/null`. [Cache trong mypy 1.15.0](https://github.com/python/mypy/blob/v1.15.0/docs/source/command_line.rst)

`--no-cache` được dùng cho hai lệnh Ruff để không dựa vào cache đọc lại. Trong bài, “không tự sửa” là cam kết về **mã nguồn và cấu hình đầu vào**; nó không có nghĩa toàn bộ hệ thống tệp của runner là chỉ đọc. Bước chuẩn bị công cụ vẫn tạo môi trường tạm. Không suy ra rằng một công cụ phân tích tĩnh là môi trường cách ly có thể chạy an toàn mọi cấu hình hoặc plugin không tin cậy.

### Đọc mã thoát đúng nghĩa

| Công cụ/chế độ tại mốc đã chọn | `0` | `1` | `2` |
|---|---|---|---|
| `ruff check` trong cấu hình không sửa | Không có vi phạm được báo | Có vi phạm lint | Kết thúc bất thường, ví dụ cấu hình/tham số lỗi |
| `ruff format --check` | Không cần định dạng lại | Có tệp cần định dạng lại | Kết thúc bất thường |
| mypy trong các ca thông thường của bài | Không có lỗi được báo | Lỗi kiểu không chặn toàn bộ phân tích | Lỗi chặn phân tích, ví dụ một số lỗi cú pháp |

Hai hàng Ruff theo hợp đồng mã thoát trong tài liệu phiên bản; hàng mypy dựa trên nhánh tính mã thoát `0`, `1`, `2` của mã nguồn 1.15.0. Không coi bảng là danh sách mọi mã có thể gặp do shell, tín hiệu hoặc môi trường. CI chỉ chấp nhận `0`; mọi mã khác đều cần điều tra. [Mã thoát Ruff lint](https://github.com/astral-sh/ruff/blob/0.11.13/docs/linter.md), [mã thoát Ruff formatter](https://github.com/astral-sh/ruff/blob/0.11.13/docs/formatter.md), [điểm vào mypy 1.15.0](https://github.com/python/mypy/blob/v1.15.0/mypy/main.py)

## 5. Thiết kế workflow CI với quyền tối thiểu

Dưới đây là **bản mẫu để đọc**, dự kiến nằm tại `.github/workflows/quality.yml` trong repository fixture. Nó không triển khai ứng dụng, không tải dữ liệu nghiệp vụ và không cấu hình bí mật. Mỗi nhánh matrix có môi trường công cụ tạm riêng, giúp một lỗi lint không làm mất kết quả cổng kiểu.

```yaml
name: Python fixture quality

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  quality:
    name: fixture-quality-${{ matrix.gate }}
    runs-on: ubuntu-24.04
    timeout-minutes: 10
    strategy:
      fail-fast: false
      matrix:
        gate: [lint, format, types]
    defaults:
      run:
        shell: bash
    env:
      PYTHONDONTWRITEBYTECODE: "1"
      PIP_DISABLE_PIP_VERSION_CHECK: "1"
    steps:
      - name: Read fixture repository
        id: source
        uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
        with:
          persist-credentials: false

      - name: Select Python
        uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065 # v5.6.0
        with:
          python-version: "3.12"

      - name: Prepare isolated quality tools
        run: |
          python -m venv "$RUNNER_TEMP/quality-venv"
          "$RUNNER_TEMP/quality-venv/bin/python" -m pip install \
            --only-binary=:all: --no-cache-dir \
            "ruff==0.11.13" "mypy==1.15.0"

      - name: Check selected quality gate
        env:
          QUALITY_GATE: ${{ matrix.gate }}
        run: |
          tools="$RUNNER_TEMP/quality-venv/bin"
          case "$QUALITY_GATE" in
            lint)
              "$tools/ruff" check --config pyproject.toml \
                --no-fix --no-cache cart.py
              ;;
            format)
              "$tools/ruff" format --config pyproject.toml \
                --check --no-cache cart.py
              ;;
            types)
              "$tools/mypy" --config-file pyproject.toml \
                --no-incremental --cache-dir=/dev/null cart.py
              ;;
            *)
              printf '%s\n' 'Unknown quality gate' >&2
              exit 2
              ;;
          esac

      - name: Check tracked inputs stayed unchanged
        if: ${{ always() && steps.source.outcome == 'success' }}
        run: git diff --no-ext-diff --exit-code HEAD -- .
```

### Các điểm cần đọc trong workflow

1. **Không tăng quyền để chạy lint.** `contents: read` đủ cho bước checkout của mẫu. Không cấp quyền ghi nội dung, quyền phát hành, quyền OIDC hay quyền quản trị. Token tạm do nền tảng cấp cho checkout khác với việc cung cấp bí mật ứng dụng; mẫu không tham chiếu `secrets` và không yêu cầu token cá nhân.
2. **Không lưu credential vào Git.** `persist-credentials: false` tắt hành vi checkout lưu token vào cấu hình Git cục bộ cho các lệnh sau. [README checkout tại commit được dùng](https://github.com/actions/checkout/blob/11bd71901bbe5b1630ceea73d27597364c9af683/README.md)
3. **Tách chuẩn bị khỏi kiểm tra.** Bước chuẩn bị có thể truy cập nguồn gói công khai và ghi môi trường tạm trên runner. Ba cổng sau đó chỉ phân tích `cart.py`. Không có `pip install .`, script khởi động ứng dụng hoặc bước migration.
4. **Chỉ chấp nhận wheel cho ví dụ.** Nếu môi trường không có wheel phù hợp thì bước chuẩn bị thất bại, không tự chuyển sang build mã nguồn. Các gói và phụ thuộc vẫn cần được tin cậy; pin phiên bản không tự chứng minh chúng an toàn.
5. **Không che lỗi.** Không có `continue-on-error`, `|| true` hay đoạn kết thúc bằng `exit 0`. Giá trị chọn cổng đến từ danh sách matrix cố định, qua biến môi trường và nhánh `case`, không lấy từ tiêu đề pull request.
6. **Không hủy cổng khác chỉ vì một cổng hỏng.** `fail-fast: false` giữ các nhánh matrix còn lại tiếp tục. Nó không biến nhánh thất bại thành thành công.
7. **Đối chiếu đầu vào sau kiểm tra.** Bước `git diff` dùng `always()` để vẫn có cơ hội đối chiếu khi cổng trước báo lỗi, nếu checkout thành công. Nó chỉ phát hiện khác biệt của tệp Git đang theo dõi so với `HEAD`, không chứng minh không có tệp mới bị bỏ qua bởi Git và không phải một sandbox bảo mật.

Cấu trúc matrix, điều kiện bước và quyền token cần tuân theo [cú pháp GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax). Tên ba job dự kiến là `fixture-quality-lint`, `fixture-quality-format`, `fixture-quality-types`.

GitHub khuyến nghị quyền tối thiểu và pin action bằng commit SHA đầy đủ. Mẫu dùng các commit có trong release [checkout v4.2.2](https://github.com/actions/checkout/releases/tag/v4.2.2) và [setup-python v5.6.0](https://github.com/actions/setup-python/releases/tag/v5.6.0); đây là pin minh họa, không phải tuyên bố đó là bản mới nhất hoặc cam kết bảo mật lâu dài. Với thay đổi không tin cậy, không chuyển sang `pull_request_target` để lấy thêm quyền hoặc dùng runner tự quản có credential thật. [Hướng dẫn sử dụng Actions an toàn](https://docs.github.com/en/actions/reference/security/secure-use)

Workflow báo đỏ chưa tự động có nghĩa là không ai có thể merge. Để biến chúng thành yêu cầu chấp nhận, chủ repository cần thiết lập required status checks tương ứng và xem xét quyền bypass. Phần đó là thiết lập quản trị riêng, không được thực hiện trong bài này. Tên job cần rõ và không trùng với workflow khác. [Branch protection của GitHub](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)

## 6. Ma trận lỗi có chủ đích: chỉ dự đoán, không thực thi

Mỗi ca sau là một biến thể **độc lập** của `cart.py` cơ sở. Không cộng dồn thay đổi giữa các ca. Giữ nguyên phiên bản, cấu hình, đường dẫn và ba lệnh ở mục 4.

### Ca L: lỗi lint mà kiểu và định dạng không bắt

Thêm dòng này ở đầu tệp, theo sau bởi hai dòng trống trước hàm đầu tiên:

```python
import math
```

Không dùng `math` ở đâu khác. Dự kiến Ruff báo `F401` về import không dùng; kiểu dữ liệu của hai hàm vẫn nhất quán. Định dạng toàn tệp vẫn phải giữ đúng như cơ sở.

### Ca F: khác định dạng nhưng không sai kiểu

Chỉ thay dòng trả về cuối của `receipt_line` bằng dòng sau, giữ nguyên thụt lề:

```python
    return f'{name}: {amount}'
```

Dự kiến formatter yêu cầu đổi nháy đơn sang nháy kép theo `quote-style = "double"`. Tập lint đang dùng không bật nhóm quy tắc về dấu nháy, và biểu thức vẫn có kiểu `str`.

### Ca T: sai hợp đồng trả về

Chỉ thay dòng trong `subtotal`:

```python
    return str(unit_price * quantity)
```

Hàm khai báo trả `int` nhưng biểu thức trả `str`. Dự kiến mypy báo lỗi nhóm `return-value`; Ruff lint và formatter không thay thế việc kiểm tra quan hệ kiểu này.

### Bảng tự đối chiếu dự kiến

| Biến thể độc lập | Lint | Format check | mypy | Kết quả chấp nhận |
|---|---:|---:|---:|---|
| Cơ sở không thay đổi | `0` | `0` | `0` | Đạt ba cổng của fixture |
| Chỉ ca L | `1`, `F401` | `0` | `0` | Không đạt |
| Chỉ ca F | `0` | `1`, cần định dạng lại | `0` | Không đạt |
| Chỉ ca T | `0` | `0` | `1`, `return-value` | Không đạt |
| Tệp cấu hình không hợp lệ | Không được tính là đạt | Không được tính là đạt | Không được tính là đạt | Lỗi công cụ/cấu hình cần xử lý |

Bảng là suy luận từ fixture và các chế độ công cụ, không phải bản ghi kiểm chứng thực nghiệm. Không dựa vào số dòng, màu chữ hoặc nguyên văn một câu thông báo: chúng có thể đổi theo cách trình bày và phiên bản. Các bằng chứng chính là loại lỗi, cổng chịu trách nhiệm, mã thoát và việc đầu vào không bị sửa.

## 7. Truyền mã lỗi và tránh pipeline “xanh giả”

Những đoạn sau là **phản ví dụ**, không đưa vào workflow:

```bash
# Sai: ép vi phạm lint thành thành công.
ruff check --exit-zero cart.py

# Sai: nuốt lỗi kiểu ở cấp shell.
mypy cart.py || true

# Sai mục tiêu: sửa mã ngay trong cổng định dạng.
ruff format cart.py
```

Một bẫy khác là ghép kiểm tra với lệnh ghi log hoặc `echo`, rồi chỉ trả mã của lệnh cuối. Nếu cần pipe qua `tee`, shell phải bảo toàn lỗi của công cụ, chẳng hạn bằng `pipefail`; không mặc định mọi hệ thống CI đều có cùng shell. Mẫu trên tránh pipe và dùng `shell: bash` tường minh.

Không dùng “cổng sau xanh” để ghi đè “cổng trước đỏ”. Trong mô hình ba job, điều kiện đạt là phép AND của ba kết quả, không phải kết quả job kết thúc sau cùng. Bước `git diff` thành công cũng không xóa lỗi mà mypy đã báo.

### Khi local xanh nhưng CI đỏ

Đọc theo thứ tự, chưa vội nới quy tắc:

1. Có cùng mốc Ruff, mypy và đích Python không?
2. Có cùng tệp `pyproject.toml`, cùng thư mục làm việc và cùng `cart.py` không?
3. Local có đang bỏ qua tệp bằng ignore hoặc chỉ kiểm tra phần mã khác không?
4. Một bên có bật preview, plugin hoặc cờ CLI ghi đè không?
5. Đây là lỗi mã, lỗi cấu hình hay lỗi chuẩn bị môi trường?

Với fixture này, không chữa lỗi bằng `Any`, `# type: ignore`, `# noqa` hoặc loại `cart.py` khỏi phạm vi. Với dự án lớn hơn, ngoại lệ nếu thật sự cần phải hẹp, có lý do và được review; không tắt toàn bộ một lớp kiểm tra chỉ để đổi màu CI.

## 8. Chuyển từ fixture sang ứng dụng thật một cách có kiểm soát

Hai hàm có thể thuộc lõi nghiệp vụ của CLI hoặc API. Khi áp dụng vào dự án thật, cần xác định rõ `src/`, `tests/` và các đường dẫn cần kiểm tra thay vì giữ nguyên lệnh chỉ trỏ vào `cart.py`. Tăng phạm vi từng bước và ghi lại phần chưa được kiểm tra để tránh cảm giác bao phủ giả.

- **Phụ thuộc và môi trường:** khóa công cụ kiểm tra riêng với phụ thuộc runtime. Không đưa khóa API hay chuỗi kết nối cơ sở dữ liệu vào job chỉ kiểm tra tĩnh.
- **API và dữ liệu ngoài:** annotation không thay thế kiểm tra/chuẩn hóa dữ liệu đầu vào. Mã vẫn cần xử lý dữ liệu không hợp lệ tại biên hệ thống.
- **Cơ sở dữ liệu và tác vụ nền:** các cổng này không cần chạy worker, broker hoặc migration. Nếu dự án cần plugin kiểu, chỉ thêm plugin đã review và cân nhắc khả năng thực thi của nó.
- **WSGI/ASGI:** không khởi động máy chủ chỉ để chứng minh mã đã định dạng. Kiểm thử khởi động và tương thích máy chủ thuộc job khác, có phạm vi riêng.
- **Đóng gói và phát hành:** ba cổng đạt là điều kiện cần trong chính sách đã chọn, không phải quyền tự xuất bản package, đẩy image hoặc triển khai lên sản xuất.

Giữ luồng sửa đổi ở máy phát triển hoặc pull request do người có trách nhiệm review. CI đánh giá commit đầu vào; không tự commit, tự push hoặc tự tạo bản phát hành thay cho việc xử lý lỗi.

## 9. Sản phẩm mẫu: hồ sơ chấp nhận fixture từ đầu đến cuối

**Bối cảnh và đầu vào:** người phụ trách repository học tập cần review một thay đổi chỉ gồm ba tệp trong cấu trúc mục 2. Sản phẩm hoàn chỉnh của tình huống là `cart.py` nguyên văn ở mục 2, `pyproject.toml` nguyên văn ở mục 3 và `.github/workflows/quality.yml` nguyên văn ở mục 5; không có tệp cài ứng dụng hay dịch vụ phụ trợ còn thiếu. Hai hàm của fixture chỉ tính toán dữ liệu giả, còn ba tệp được trình bày để đọc và phân tích, không tạo hay thực thi trong bài.

**Luồng đầu-cuối:** xác định đầu vào đã review → đối chiếu mốc công cụ → đọc ba nhánh kiểm tra → suy luận mã thoát → lập quyết định chấp nhận. Với `receipt_line("But", 12000, 2)`, kết quả nghiệp vụ suy ra là `"But: 24000"`; ba cổng không tự xác minh kỳ vọng nghiệp vụ này. Hồ sơ đầu ra dự kiến cho lần review cơ sở như sau:

| Thành phần hồ sơ | Kết quả dự kiến và tiêu chí chấp nhận |
|---|---|
| Phạm vi | Chỉ `cart.py`, dùng cấu hình tường minh của fixture |
| Công cụ | Python đích 3.12, Ruff 0.11.13, mypy 1.15.0 |
| Ba cổng | Lint `0`, format `0`, types `0` theo phân tích tĩnh của mã cơ sở |
| Bất biến đầu vào | Các lệnh không yêu cầu sửa mã; bước đối chiếu tệp tracked dự kiến không thấy diff |
| Quyền và tác dụng phụ | Chỉ đọc repository; chuẩn bị công cụ trong vùng tạm, không bí mật ứng dụng, không chạy ứng dụng |
| Quyết định | Đủ điều kiện của ba cổng; không đồng nghĩa đã kiểm thử hành vi, cấu hình bảo vệ nhánh hay phát hành |
| Loại bằng chứng | Hồ sơ thiết kế và kết quả suy luận, không phải log CI đã chạy |

Ba quyết định thiết kế cần bảo vệ khi review:

1. **Một nguồn cấu hình và một formatter:** cả ba nhánh dùng cùng `pyproject.toml`; không để một formatter khác làm thay đổi chuẩn định dạng giữa local và CI.
2. **Các cổng độc lập nhưng điều kiện đạt là AND:** matrix cho phép nhìn thấy nhiều loại lỗi cùng lúc; giữ mã lỗi của từng nhánh thay vì chỉ xét nhánh kết thúc cuối.
3. **Tách quyền và giai đoạn:** cài công cụ trong môi trường tạm không phải cài ứng dụng. Không cần token phát hành, kết nối cơ sở dữ liệu hay chạy máy chủ để đọc hai hàm này.

**Nhánh ngoại lệ:** nếu thay đổi là ca F độc lập ở mục 6, hồ sơ phải ghi format `1`, lint/types dự kiến `0` và quyết định không đạt. CI giữ nguyên nháy đơn trong commit đầu vào; người phát triển sửa về nháy kép trong một thay đổi được review rồi đánh giá lại cả ba cổng. Nếu bước chuẩn bị không có wheel phù hợp, dừng ở lỗi môi trường, không tự build mã nguồn hay điền ba mã `0`. Đây vẫn chỉ là các nhánh phân tích, không có thao tác thực tế nào được thực hiện.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thêm `--exit-zero` khi lint báo `F401` | Vi phạm bị đổi thành mã thành công, tạo cổng xanh giả | Bỏ cờ này; giữ lệnh lint mục 4 và sửa import không dùng trong thay đổi được review |
| Dùng `ruff format cart.py` làm cổng | Formatter sửa đầu vào, nên CI đánh giá bản đã sửa thay vì commit được gửi | Dùng `ruff format --config pyproject.toml --check --no-cache cart.py`; chuyển việc sửa mã ra khỏi CI |
| Thêm `mypy cart.py \|\| true` hoặc `continue-on-error` | Shell hay CI không còn truyền trạng thái lỗi kiểu đúng vào kết quả job | Bỏ cơ chế nuốt lỗi; dùng lệnh mypy mục 4 và giữ thất bại của bước kiểm tra |
| Chỉ đặt `--no-incremental` rồi tuyên bố không ghi cache | Tắt dùng incremental không đồng nghĩa tắt ghi cache | Trong runner Linux của mẫu, thêm `--cache-dir=/dev/null`; không sao chép đường dẫn này sang Windows |
| Bỏ `fail-fast: false` rồi đòi luôn nhìn thấy đủ ba kết quả | Một nhánh hỏng có thể khiến matrix hủy các nhánh còn lại | Giữ `fail-fast: false`; phân biệt kết quả chưa hoàn tất với kết quả `0`, không coi cổng bị hủy là đạt |
| Cấp quyền ghi hoặc đưa credential ứng dụng để “lint đủ” | Mở rộng tác động của job dù fixture không cần quyền đó | Giữ `contents: read`, `persist-credentials: false`; bỏ bước publish, migration và tham chiếu bí mật khỏi mẫu |
| Local dùng phiên bản trôi nổi nhưng CI dùng pin | Khác phiên bản, đích Python hoặc cờ ghi đè có thể tạo kết quả khác nhau | Đối chiếu bảng phiên bản, đường dẫn cấu hình và cờ CLI trước khi cân nhắc ngoại lệ quy tắc |

## Bài thực hành

Chỉ nộp bản phân tích văn bản; không chạy công cụ, tạo workflow thật, sửa quyền repository hay kết nối dịch vụ. Bốn bài độc lập, không cộng dồn dữ kiện giữa các bài.

1. **Đối chiếu cấu hình cơ bản.** Đầu vào là hai hồ sơ công cụ giả định cho `cart.py` cơ sở: local dùng Ruff `0.11.13`, mypy `1.15.0`, đích Python `3.12`, `preview = false`; CI dùng Ruff `0.11.12`, mypy `1.15.0`, đích Python `3.11`, `preview = true`. Các thiết lập khác giống mục 3. Đầu ra: bảng các điểm lệch và giá trị thống nhất theo mốc của bài; nêu vì sao phải đối chiếu môi trường trước khi nới quy tắc để chữa tình trạng local xanh, CI đỏ.
2. **Xử lý lỗi cấu hình.** Đầu vào là fixture cơ sở, nhưng cấu hình Ruff có `line-length = "eighty-eight"` thay cho số `88`; bước chuẩn bị công cụ thành công. Đầu ra: phân loại trạng thái cổng Ruff khi không đọc được giá trị độ dài hợp lệ, quyết định chấp nhận và bản sửa tối thiểu của dòng TOML. Giải thích vì sao không thể kết luận “không có vi phạm” hoặc tự ghi kết quả đạt cho các cổng chưa hoàn tất.
3. **Rà đường truyền trạng thái.** Một bản thiết kế có `fail-fast: false` nhưng thêm `continue-on-error: true` vào bước `Check selected quality gate`. Dữ kiện giả định: lint trả `1`, format trả `0`, mypy trả `1`; các bước `git diff` đều trả `0`. Đầu ra: chỉ ra điểm xanh giả, sửa đúng một thiết lập gây nuốt lỗi và ghi quyết định cuối. Giải thích vai trò của `git diff` và `fail-fast` trong kết luận.
4. **Tổng hợp hồ sơ nghiệm thu.** Ba hồ sơ giả định dùng cùng fixture và cấu hình tin cậy: A có đủ ba mã `0`, diff tracked `0`; B có lint `0`, format `1`, types `0`, diff tracked `0`; C bị lỗi chuẩn bị công cụ nên chưa có mã từ ba cổng. Đầu ra: bảng quyết định A/B/C, hành động tiếp theo cho từng hồ sơ và danh sách những quyền/dịch vụ không được bổ sung. Với A, nêu một rủi ro nghiệp vụ còn lại mà ba cổng không loại trừ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Có ba điểm lệch cần thống nhất ở CI: Ruff về `0.11.13`, đích Python về `3.12` và `preview` về `false`; mypy `1.15.0` đã khớp. Đích phân tích cần thể hiện nhất quán bằng `target-version = "py312"` và `python_version = "3.12"`, cùng môi trường Python của mẫu. Khác mốc công cụ hoặc chế độ preview có thể thay đổi kết quả nên chưa có cơ sở nới quy tắc hay thêm ignore chỉ từ hai màu trạng thái khác nhau.
2. Giá trị chuỗi không phù hợp với độ dài dòng dạng số; Ruff không hoàn thành kiểm tra hợp lệ. Ghi lỗi cấu hình, không đạt chấp nhận; sửa dòng đó thành `line-length = 88` trong thay đổi được review, không nới hoặc tắt quy tắc. Chưa hoàn tất phân tích khác với đã phân tích và không thấy vi phạm; không suy ra trạng thái mypy hay các cổng khác từ riêng lỗi Ruff.
3. Bỏ `continue-on-error: true` khỏi bước kiểm tra. Lint và types vẫn thất bại nên toàn bộ điều kiện ba cổng không đạt. `fail-fast: false` chỉ giúp nhánh khác tiếp tục để thu đủ kết quả; diff `0` chỉ cho biết không thấy thay đổi tệp tracked, không xóa lỗi lint hoặc kiểu.
4. A đạt riêng ba cổng và kiểm tra diff đã nêu, có thể chuyển sang bước kiểm thử riêng theo chính sách; B không đạt, cần sửa định dạng ngoài CI rồi đánh giá lại; C chưa đủ bằng chứng, xử lý môi trường công cụ và đánh giá lại, không gán mã `0` cho cổng chưa chạy. Không thêm quyền ghi/publish/OIDC, bí mật ứng dụng, máy chủ, cơ sở dữ liệu hoặc worker nền. A vẫn có thể tính sai nghiệp vụ, chẳng hạn dùng cộng thay nhân mà kiểu vẫn là `int`; cần kiểm thử hành vi riêng, không được tuyên bố đã thực hiện kiểm thử đó.

</details>

## Câu hỏi tự kiểm tra

### Đề bài

Không chạy lệnh và không tải workflow lên nền tảng. Dựa vào fixture cơ sở và bản mẫu:

1. Ghi ba lệnh kiểm tra, chỉ rõ cờ nào ngăn sửa định dạng và cờ nào ngăn tự sửa lint.
2. Với từng ca L, F, T độc lập, điền cổng dự kiến báo lỗi, mã thoát và lý do.
3. Giải thích vì sao chỉ dùng `--no-incremental` chưa đủ để tránh ghi cache mypy.
4. Tìm hai điểm phân biệt quyền đọc repository với quyền phát hành; nêu vì sao fixture không cần bí mật ứng dụng.
5. Mô tả cách một lỗi lint vẫn được báo cùng lỗi kiểu trong thiết kế matrix mà không che lỗi nào.
6. Nêu một lỗi nghiệp vụ mà ba cổng có thể không phát hiện, cùng loại kiểm tra khác cần có.

### Gợi ý tự đối chiếu

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Ba lệnh đầy đủ nằm ở mục 4. Cổng định dạng cần `--check`; cổng lint dùng `--no-fix` với cấu hình không bật `fix-only`. Không dùng cờ làm mã lỗi thành `0`, vì cổng phải báo tình trạng commit thay vì sửa hoặc che lỗi.
2. Kết quả ba ca tương ứng các hàng trong mục 6: L làm lint trả `1` do `F401`; F làm format trả `1` do nháy đơn; T làm mypy trả `1` do `return-value`. Hai cổng còn lại dự kiến `0` trong từng ca độc lập. Nguyên nhân khác nhau dù cùng cho quyết định không đạt.
3. Cache mypy cần điểm ghi cache được vô hiệu hóa riêng; trên Linux của mẫu dùng `/dev/null`. `--no-incremental` tắt tận dụng kết quả incremental, nhưng không tự ngăn công cụ ghi cache mới.
4. `contents: read` không cấp quyền push, và mẫu không có bước publish/deploy. Đây là hai khác biệt giữa đọc mã và phát hành. Việc có token tạm checkout không phải lý do đưa thêm credential thật vào job; hai hàm thuần tính toán không cần truy cập tài nguyên ứng dụng.
5. `fail-fast: false` cho các nhánh matrix tiếp tục; mỗi nhánh vẫn có thể thất bại. Chính sách chấp nhận phải xét đủ ba nhánh và không có `continue-on-error`, vì cần thấy cả lỗi lint lẫn kiểu thay vì cho lỗi đầu tiên che kết quả còn lại.
6. Đổi phép nhân thành phép cộng trong `subtotal` vẫn có thể đúng kiểu và đúng định dạng. Cần kiểm thử hành vi với kỳ vọng nghiệp vụ; đó là một nhiệm vụ riêng, không phải điều bài này đã thực hiện.

</details>

### Rubric tự đánh giá, tổng 20 điểm

| Tiêu chí | Điểm tối đa | Bằng chứng trong câu trả lời |
|---|---:|---|
| Hợp đồng cổng và phân vai | 4 | Nêu đúng phép AND; phân biệt lint, định dạng, kiểu và giới hạn của chúng |
| Không tự sửa và không che lỗi | 4 | Đúng cờ, không dùng autofix/always-success; giải thích được đường truyền mã thoát |
| Môi trường và cache | 3 | Nêu mốc phiên bản, đích Python, cấu hình chung và khác biệt giữa tắt incremental với tắt ghi cache |
| Phân tích ba biến thể | 3 | Dự đoán đúng cổng, mã và nguyên nhân cho cả L, F, T, không cộng dồn ca |
| Quyền tối thiểu và phạm vi an toàn | 3 | Chỉ đọc repository, không credential ứng dụng, không chạy dịch vụ hoặc phát hành |
| Trung thực về bằng chứng | 3 | Gắn nhãn kết quả dự kiến, không coi minh họa là log đã chạy; phân biệt kiểm tra tĩnh với kiểm thử hành vi |

Mức đạt đề xuất là ít nhất **16/20**, đồng thời không có lỗi nghiêm trọng: tự sửa mã trong CI, nuốt mã lỗi, đưa bí mật thật vào job hoặc tuyên bố đã chạy khi chỉ phân tích. Nếu có một lỗi nghiêm trọng, cần sửa thiết kế trước khi tự đánh giá là đạt, bất kể tổng điểm.

## Checklist trước khi xuất bản

- [ ] Ba lệnh cùng chỉ vào `cart.py` và dùng đúng `pyproject.toml` đã review.
- [ ] Mốc Ruff, mypy và đích Python khớp bảng phiên bản; không tuyên bố đó là bản mới nhất.
- [ ] Lint dùng `--no-fix`, cấu hình không bật `fix-only` và không có cờ tự sửa hay `--exit-zero`.
- [ ] Formatter dùng `--check`; không có formatter thứ hai hoặc bước tự commit/push bản sửa.
- [ ] mypy không có plugin tùy chỉnh, không tự cài stub; cache bị vô hiệu hóa bằng đường dẫn đúng với Linux của mẫu.
- [ ] Mỗi mã khác `0`, lỗi chuẩn bị hoặc cổng bị hủy đều không được ghi là đạt; không có cơ chế nuốt lỗi.
- [ ] Matrix giữ `fail-fast: false` và quyết định chấp nhận xét đủ lint, format, types.
- [ ] Workflow chỉ cấp `contents: read`, không lưu credential checkout và không tham chiếu bí mật ứng dụng.
- [ ] Không có lệnh chạy ứng dụng, migration, máy chủ, worker, publish hoặc deploy trong phạm vi fixture.
- [ ] Bước đối chiếu đầu vào vẫn được xem xét khi cổng báo lỗi; ghi rõ `git diff` không bao phủ tệp untracked và không phải sandbox.
- [ ] Ba ca L/F/T được phân tích độc lập; đầu ra gắn nhãn dự kiến, không giả làm log thực thi.
- [ ] Kết luận nêu rõ ba cổng xanh không thay thế kiểm thử nghiệp vụ hay thiết lập required status checks.

## 10. Tóm tắt

Một cổng chất lượng hữu ích phải báo lỗi đúng, giữ nguyên đầu vào và không đòi quyền ngoài nhiệm vụ. Với fixture này: Ruff lint kiểm tra quy tắc, Ruff formatter chạy ở chế độ `--check`, mypy kiểm tra hợp đồng kiểu; cả ba dùng cấu hình và mốc công cụ rõ ràng. Kết quả khác `0` không bị che, và ba cổng đều phải đạt mới thỏa chính sách chất lượng đã thiết kế. Không có phần nào của ví dụ là xác nhận ứng dụng đã được chạy, kiểm thử đầy đủ hay phát hành.

## Tài liệu tham khảo

- [The Ruff Linter, tag 0.11.13](https://github.com/astral-sh/ruff/blob/0.11.13/docs/linter.md): tra `ruff check`, lựa chọn quy tắc, hành vi sửa và mã thoát của cổng lint.
- [The Ruff Formatter, tag 0.11.13](https://github.com/astral-sh/ruff/blob/0.11.13/docs/formatter.md): tra chế độ `--check`, cấu hình formatter và khác biệt giữa kiểm tra với ghi định dạng lại.
- [The mypy command line, tag v1.15.0](https://github.com/python/mypy/blob/v1.15.0/docs/source/command_line.rst): tra phạm vi kiểm tra, `--no-incremental` và cách vô hiệu hóa ghi cache theo hệ điều hành.
- [GitHub Actions: Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): tra `permissions`, matrix, `fail-fast`, điều kiện bước và truyền trạng thái thất bại trong workflow.
