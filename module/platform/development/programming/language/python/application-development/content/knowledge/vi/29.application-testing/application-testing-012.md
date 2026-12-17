# Đối chiếu coverage với tiêu chí nghiệm thu và chạy kiểm thử artifact trong môi trường sạch

> **Trọng tâm bài học:** Đối chiếu từng tiêu chí nghiệm thu với assertion, kết quả chạy và coverage của đúng artifact sẽ bàn giao. **Nguyên tắc cốt lõi:** Chỉ kết luận trong phạm vi bằng chứng đã thu được từ môi trường mới, fixture offline và dependency cục bộ được duyệt; phần trăm coverage cao không bù cho một hành vi sai hoặc một ca chưa chạy.

## Mục tiêu học tập

- Phân biệt bằng chứng nghiệm thu hành vi, coverage cấu trúc và smoke test artifact.
- Thiết kế ma trận truy vết có oracle và kết quả kiểm tra cho từng tiêu chí nghiệm thu.
- Tính riêng độ phủ statement, branch và độ phủ tổng hợp từ số liệu cho trước.
- Kiểm chứng wheel trong hai venv mới bằng đầu vào offline đã duyệt, không dựa vào checkout.
- Chẩn đoán lỗi đóng gói, thiếu dependency và thiếu bằng chứng mà không làm mất mã lỗi của các giai đoạn.
- Lập hồ sơ bàn giao nêu rõ danh tính artifact, kết quả, ngoại lệ và giới hạn kiểm tra.

Một báo cáo coverage cao trả lời câu hỏi “những phần mã nào đã chạy dưới phép đo?”, không trả lời đầy đủ câu hỏi “ứng dụng có đáp ứng điều đã cam kết không?”. Một bộ test chạy xanh trong thư mục mã nguồn cũng chưa chứng minh wheel sắp bàn giao có thể cài đặt và sử dụng độc lập.

Bài học này nối ba loại bằng chứng: **tiêu chí nghiệm thu → phép kiểm tra có kết quả mong đợi → artifact được kiểm tra trong môi trường sạch**. Phạm vi thực hành là một ứng dụng dòng lệnh Python vô hại do nhóm sở hữu, chỉ đọc fixture cục bộ. Không dùng dữ liệu thật, dịch vụ bên ngoài, tải dependency trong lúc kiểm tra hay xuất bản artifact. Các lệnh là mẫu quy trình để người học áp dụng khi đã có đủ đầu vào được duyệt, không phải biên bản một lần chạy thành công.

## 1. Ba lớp bằng chứng không thay thế nhau

| Lớp | Câu hỏi chính | Bằng chứng điển hình | Điều chưa chứng minh |
| --- | --- | --- | --- |
| Nghiệm thu hành vi | Kết quả có đúng hợp đồng không? | Assertion về dữ liệu, mã thoát, thông báo lỗi | Mọi nhánh mã đã được đi qua |
| Coverage cấu trúc | Những dòng và nhánh nào đã được đo? | Báo cáo dòng thiếu, nhánh thiếu, cấu hình đo | Assertion đủ mạnh hoặc yêu cầu đủ đầy |
| Kiểm tra artifact | Đúng gói bàn giao có hoạt động ở nơi không có checkout không? | Hash gói, log cài đặt, vị trí import, smoke test | Mọi nghiệp vụ, mọi hệ điều hành đều đúng |

Coverage.py hỗ trợ đo nhánh bằng `--branch`: nó theo dõi các đích chuyển tiếp của luồng thực thi, không chỉ việc một dòng đã chạy. Một dòng `if` có thể đã chạy nhưng một hướng ra của nó chưa được kiểm tra. Xem [tài liệu branch coverage của coverage.py 7.6.12](https://coverage.readthedocs.io/en/7.6.12/branch.html).

Ví dụ, phép thử này có thể làm chạy toàn bộ một hàm cộng mà không phát hiện hàm cộng sai:

```python
result = summarize([1200, 2300])
assert result is not None
```

Assertion phù hợp với hợp đồng phải kiểm tra nội dung:

```python
assert summarize([1200, 2300]) == {"count": 2, "total": 3500}
```

Ngay cả test thứ hai cũng chưa kiểm tra danh sách rỗng, giá trị âm, kiểu `bool`, việc đọc file hay entry point của gói cài đặt. Coverage là bản đồ giúp tìm khoảng trống, không phải giấy chứng nhận chất lượng độc lập.

### Luồng tạo và xét duyệt bằng chứng

```mermaid
flowchart TD
    A["Hợp đồng và ma trận AC"] --> B["Duyệt wheel, hash, fixture và harness"]
    B --> C{"Đủ đầu vào offline đúng nền tảng?"}
    C -->|Không| D["BLOCKED: bổ sung đầu vào đã duyệt"]
    C -->|Có| E["Tạo venv QA và runtime mới"]
    E --> F["QA: test API và đo coverage"]
    E --> G["Runtime: smoke hai entry point"]
    F --> H["Đối chiếu kết quả, nhánh thiếu và từng AC"]
    G --> H
    H --> I{"Có hành vi sai hoặc bằng chứng thiếu?"}
    I -->|Có| J["Sửa đúng nguyên nhân và kiểm tra lại ứng viên"]
    J --> B
    I -->|Không| K["Lập hồ sơ để người có quyền xét duyệt"]
```

Nhánh BLOCKED khác với kiểm thử thất bại: nó cho biết chưa đủ điều kiện tạo bằng chứng, không cho phép suy đoán artifact đạt hay không đạt hành vi. Khi có thay đổi artifact sau bước sửa, phải nhận diện lại wheel và dùng log mới.

## 2. Sản phẩm mẫu: nghiệm thu wheel demo-totals

Giả sử nhóm bàn giao distribution `demo-totals`, phiên bản `1.4.0`, với module `demo_totals`. Ứng dụng tổng hợp **số lượng giả lập**, không thực hiện giao dịch hay kết nối mạng. Artifact đầu vào là wheel do nhóm sở hữu; bài này không yêu cầu xây dựng lại wheel hoặc tạo mã triển khai mới.

Hợp đồng của bản phát hành:

- API `demo_totals.core.summarize(values)` nhận một `list` các số nguyên không âm. `bool` không hợp lệ dù trong Python nó là lớp con của `int`. API trả dictionary với đúng hai khóa `count`, `total`; đầu vào sai gây `ValueError`.
- CLI có hai cách gọi tương đương: `demo-totals FILE` và `python -m demo_totals FILE`. File dùng UTF-8 và chứa JSON theo cùng quy tắc dữ liệu.
- Thành công: mã thoát `0`, stdout chứa một JSON object theo hợp đồng, stderr rỗng. Không quy định thứ tự khóa hay số dấu cách trong JSON.
- JSON sai hoặc dữ liệu không hợp lệ: mã thoát `2`, stdout rỗng, stderr đúng `error: invalid input\n`.
- Không đọc được file: mã thoát `2`, stdout rỗng, stderr đúng `error: cannot read input\n`.
- `--version` ở cả hai cách gọi trả mã `0`, stdout đúng `demo-totals 1.4.0\n`, stderr rỗng.
- Không thay đổi nội dung các file đầu vào.

Đây là **hợp đồng ví dụ**, không phải quy ước mặc định của mọi CLI Python. Với ứng dụng thực tế, thống nhất mã lỗi và định dạng đầu ra trước khi viết test; không sửa kỳ vọng chỉ để khớp với hành vi đang lỗi.

### Ma trận truy vết ban đầu

| ID | Tiêu chí nghiệm thu | Oracle, tức căn cứ quyết định đúng/sai | Test cần có | Rủi ro còn phải quan sát |
| --- | --- | --- | --- | --- |
| AC-01 | Cộng đúng danh sách hợp lệ | `[1200,2300]` → `count=2`, `total=3500` | API thường; CLI thường ở hai entry point | Tràn kiểu ở hệ thống ngoài Python không thuộc ví dụ |
| AC-02 | Chấp nhận rỗng và số 0 | `[]` → `(0,0)`; `[0]` → `(1,0)` | API rỗng/0; CLI rỗng | Nhánh khởi tạo và kết thúc vòng lặp |
| AC-03 | Từ chối dữ liệu ngoài miền | API gây `ValueError`; CLI có lỗi đã quy định | API âm, bool, float, chuỗi, sai root; CLI âm và bool | Không để `True` bị tính thành `1` |
| AC-04 | Lỗi file được báo đúng | Đúng mã thoát, stdout và stderr | CLI JSON hỏng; đường dẫn không tồn tại | Ngoại lệ không được tràn thành traceback |
| AC-05 | Gói công bố đúng giao diện | Phiên bản và cả hai entry point đúng | Smoke `--version`; smoke chức năng | Quên đóng gói `__main__.py` hoặc script |
| AC-06 | Không dựa vào checkout/dev dependency | Import từ môi trường cài wheel, runtime không có công cụ đo | Kiểm tra đường dẫn import; smoke riêng | Dependency bị khai báo thiếu |
| AC-07 | Không sửa fixture | Byte trước/sau giống nhau | Kiểm tra fixture sau các lệnh CLI | Không đồng nghĩa chứng minh không có mọi tác dụng phụ |

Mỗi hàng cần cả test và **trạng thái chạy của test đó**. “Có tên trong kế hoạch” chưa phải “đã kiểm tra”. Một test bị skip, bị lỗi khởi tạo hoặc không được runner thu thập không tạo bằng chứng PASS cho tiêu chí.

### Thiết kế đầu-cuối và sản phẩm cần nhận

Các phần 3–8 hoàn thiện cùng một kịch bản: nhận wheel `1.4.0` và manifest đã duyệt → kiểm tra API trên QA → đọc thiếu hụt coverage → kiểm tra CLI trong runtime → bàn giao hồ sơ có ma trận AC. Sản phẩm kỹ thuật gồm `test_contract.py`, `coverage.ini` và toàn bộ `smoke_artifact.py` ở dưới; không cần truy cập mã triển khai ứng dụng để chạy harness khi đã đủ đầu vào. Kết quả mong đợi cho `good.json` là JSON có `count=2`, `total=3500`; cho `empty.json` là `count=0`, `total=0`; `boolean.json` phải đi nhánh lỗi với mã `2`, không tạo tổng bằng `1`.

Ba quyết định thiết kế quan trọng:

1. **Đo trên wheel đã cài thay vì checkout:** giúp kiểm tra mã thật sự được bàn giao; kiểm tra origin ngăn việc vô tình dùng bản nguồn cạnh test.
2. **Tách QA khỏi runtime:** coverage chỉ được cài ở QA, nên dependency công cụ không thể âm thầm cứu một runtime thiếu khai báo thư viện.
3. **Tách bằng chứng API khỏi smoke subprocess:** API cho phép đo luồng trong tiến trình; smoke chứng minh giao diện cài đặt. Không gọi smoke PASS là coverage CLI PASS khi chưa thu dữ liệu tiến trình con.

Nhánh ngoại lệ có hai mức: dữ liệu âm/bool/JSON hỏng là ca lỗi **được mong đợi** và phải đúng hợp đồng; thiếu wheel hoặc hash được duyệt là **BLOCKED trước khi chạy**, không phải lý do mở mạng. Hồ sơ hoàn chỉnh phải chứa cả hai loại quyết định nếu chúng xuất hiện, thay vì chỉ giữ các ca thành công.

## 3. Chuẩn bị đầu vào offline và nhận diện artifact

Mẫu lệnh bên dưới dành cho Bash trên Linux, CPython 3.11 có sẵn `venv` và pip đi kèm. Công cụ đo dùng coverage.py `7.6.12`; đây là mốc tương thích minh họa đã đối chiếu tài liệu, không phải khuyến nghị luôn dùng phiên bản này. Khi nhóm thay phiên bản Python, pip hoặc coverage, phải ghi lại phiên bản thực tế và kiểm tra lại giao diện lệnh tương ứng.

Trước khi thực hiện, người phụ trách cung cấp hai thư mục **ngoài checkout**:

```text
offline-bundle/
├── app.lock
├── coverage.lock
└── wheelhouse/
    ├── demo_totals-1.4.0-py3-none-any.whl
    └── <wheel coverage 7.6.12 phù hợp interpreter, ABI và nền tảng>

reviewed-harness/
├── coverage.ini
├── qa_tests/
│   └── test_contract.py
├── fixtures/
│   ├── good.json
│   ├── empty.json
│   ├── negative.json
│   ├── boolean.json
│   └── malformed.json
└── smoke_artifact.py
```

Hai lockfile phải được duyệt trước, chỉ chứa tên gói, phiên bản cố định và SHA-256 của wheel được phép dùng. Không có URL, editable, đường dẫn checkout, index bổ sung, dependency VCS hoặc tùy chọn tự mở nguồn cài đặt. Với ví dụ này, ứng dụng chỉ dùng thư viện chuẩn; `app.lock` chỉ có `demo-totals`. Nếu ứng dụng thực tế có dependency, phải liệt kê đầy đủ cả dependency bắc cầu và wheel tương thích trong bộ đầu vào đã duyệt.

Dạng lockfile dưới đây là **mẫu, chưa thể dùng nguyên trạng**:

```text
# app.lock: thay phần ngoặc nhọn bằng hash đã được duyệt độc lập.
demo-totals==1.4.0 --hash=sha256:<SHA256_DA_DUYET_CUA_WHEEL_UNG_DUNG>
```

```text
# coverage.lock: dùng đúng hash của wheel công cụ trong bộ đầu vào.
coverage==7.6.12 --hash=sha256:<SHA256_DA_DUYET_CUA_WHEEL_COVERAGE>
```

Không tự tính hash của một file chưa tin cậy rồi coi hash đó là phê duyệt. Hash giúp đối chiếu byte với giá trị được tin cậy; nó không tự chứng minh nguồn gốc, tính vô hại hay quyền sở hữu. Nếu thiếu gói/hash/nền tảng phù hợp, dừng và yêu cầu bổ sung đầu vào qua quy trình phê duyệt, không bỏ chế độ offline để “chạy cho xong”.

Theo [tài liệu cài đặt pip](https://pip.pypa.io/en/stable/cli/pip_install/), `--no-index` bỏ qua package index, `--find-links` chỉ định nơi tìm gói, `--only-binary=:all:` không chấp nhận gói nguồn, còn `--require-hashes` yêu cầu kiểm tra hash. Do `--find-links` và requirement cũng có thể mang URL, chính nội dung đầu vào vẫn phải được rà soát; các cờ này không tự tạo một sandbox mạng.

Runner cần chặn egress ở tầng hệ điều hành/container do đơn vị vận hành cấu hình, không gắn credential và chỉ cho phép thư mục làm việc dùng một lần. Thư mục bundle và harness được gắn chỉ đọc nếu hạ tầng hỗ trợ. Không dùng mạng, dịch vụ production, dữ liệu khách hàng hoặc tài khoản cá nhân trong bài thực hành.

## 4. Viết phép kiểm tra hành vi trước khi đọc phần trăm

Fixture do harness sở hữu có nội dung sau:

| File | Nội dung UTF-8 |
| --- | --- |
| `good.json` | `[1200, 2300]` |
| `empty.json` | `[]` |
| `negative.json` | `[1, -1]` |
| `boolean.json` | `[true]` |
| `malformed.json` | `[1,` |

`qa_tests/test_contract.py` kiểm tra API trực tiếp để đo coverage trong cùng tiến trình. Không đặt thư mục `demo_totals` trong harness, không chỉnh `sys.path` để đưa checkout vào phép thử.

```python
import unittest
from demo_totals.core import summarize


class ContractTests(unittest.TestCase):
    def test_ac01_normal(self):
        self.assertEqual(
            summarize([1200, 2300]),
            {"count": 2, "total": 3500},
        )

    def test_ac02_empty(self):
        self.assertEqual(summarize([]), {"count": 0, "total": 0})

    def test_ac02_zero(self):
        self.assertEqual(summarize([0]), {"count": 1, "total": 0})

    def test_ac03_invalid_values(self):
        for value in ([1, -1], [True], [1.5], ["1"], {"x": 1}, None):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    summarize(value)
```

Các kết quả mong đợi được tính độc lập từ hợp đồng, không gọi lại chính hàm cần kiểm tra để sinh “expected”. Các `subTest` giúp phân biệt dữ liệu lỗi dù runner báo cùng một phương thức test.

Runner phải thu thập **4 phương thức test**, trong đó test dữ liệu lỗi có **6 subtest**; không cộng chúng thành 9 phương thức test. Mẫu này chưa kiểm tra kiểu chính xác của các giá trị đầu ra; Bài thực hành 2 bổ sung oracle kiểu để không chấp nhận `False` thay số `0` do phép so sánh bằng của Python.

Nội dung `coverage.ini`:

```ini
[run]
branch = True
source = demo_totals

[report]
show_missing = True
precision = 2
```

Cấu hình chỉ đo package ứng dụng, không cộng mã test hay thư viện ngoài vào mẫu số. Nó cũng giúp thấy các module ứng dụng chưa được thực thi thay vì chỉ báo cáo những file tình cờ đã import. Không thêm `omit` hoặc `pragma: no cover` cho các nhánh lỗi chỉ vì khó viết test. Khi có loại trừ thật sự, ghi rõ lý do, người duyệt và ảnh hưởng tới mẫu số.

### Diễn giải số liệu đúng phạm vi

Giả sử báo cáo **minh họa** cho biết 90/100 statement đã chạy và 30/40 đích nhánh đã được thực thi:

- Statement coverage: `90/100 = 90%`.
- Branch coverage: `30/40 = 75%`.
- Theo cách tính tổng cơ hội thực thi của coverage.py khi bật branch, tỷ lệ tổng hợp là `(90+30)/(100+40) ≈ 85,71%`.

Không được viết “coverage 90% nên mọi nhánh đạt 90%”. Cột `Cover` khi bật branch không phải phần trăm statement đơn thuần. Chi tiết cách tính và báo cáo được mô tả trong [tài liệu branch coverage](https://coverage.readthedocs.io/en/7.6.12/branch.html).

Trong ví dụ này, test API chưa chạy CLI. Nếu `__main__.py` có phần chưa phủ, đó là thông tin có ích, không phải lý do xóa file khỏi báo cáo. Có thể bổ sung test hàm CLI trong cùng tiến trình để đo nó. Smoke test chạy subprocess bên dưới là bằng chứng hành vi riêng; **không mặc định cộng coverage của tiến trình con vào coverage của runner**.

## 5. Dựng hai môi trường mới và cài cùng một wheel

Tách hai môi trường để tránh dependency kiểm thử vô tình bù cho dependency runtime bị thiếu:

- **QA:** wheel ứng dụng và công cụ coverage, dùng để kiểm tra API và đo.
- **Runtime:** chỉ wheel ứng dụng cùng dependency runtime đã được duyệt; không cài coverage hay test framework.

`venv` mặc định tách các gói của môi trường khác; không dùng `--system-site-packages`. Tuy nhiên, venv không tách kernel, thư viện hệ điều hành hay hệ thống file. Xem [tài liệu venv Python 3.11](https://docs.python.org/3.11/library/venv.html). Lựa chọn “môi trường sạch” ở đây là venv mới trên runner offline đã biết nền tảng, không phải tuyên bố tương đương mọi máy khách hàng.

Mẫu chuẩn bị dưới đây giả định lockfile đã được hoàn thiện và kiểm duyệt. Thay ba đường dẫn đầu bằng đường dẫn tuyệt đối thực tế; `BASE_PY` phải trỏ tới interpreter đã được phê duyệt, không trỏ vào môi trường phát triển đang dùng.

```bash
set -euo pipefail
BASE_PY=/usr/bin/python3.11
INPUT=/absolute/path/offline-bundle
HARNESS=/absolute/path/reviewed-harness
RUN=$(mktemp -d)
mkdir -p "$RUN/home" "$RUN/work" "$RUN/evidence"

# Chỉ truyền một tập biến môi trường nhỏ, không kế thừa token và PYTHONPATH.
clean() {
  env -i PATH=/usr/bin:/bin HOME="$RUN/home" LANG=C.UTF-8 \
    PIP_CONFIG_FILE=/dev/null \
    "$@"
}

clean "$BASE_PY" -I -m venv "$RUN/qa"
clean "$BASE_PY" -I -m venv "$RUN/runtime"
QA="$RUN/qa/bin/python"
RT="$RUN/runtime/bin/python"
cd "$RUN/work"

pip_local() {
  local py="$1"
  local lock="$2"
  clean "$py" -I -m pip --disable-pip-version-check --no-cache-dir install \
    --no-index --find-links "$INPUT/wheelhouse" \
    --only-binary=:all: --require-hashes -r "$lock"
}

pip_local "$QA" "$INPUT/app.lock" > "$RUN/evidence/install-qa-app.log" 2>&1
pip_local "$QA" "$INPUT/coverage.lock" > "$RUN/evidence/install-qa-tool.log" 2>&1
pip_local "$RT" "$INPUT/app.lock" > "$RUN/evidence/install-runtime.log" 2>&1
clean "$QA" -I -m pip check > "$RUN/evidence/pip-check-qa.txt" 2>&1
clean "$RT" -I -m pip check > "$RUN/evidence/pip-check-runtime.txt" 2>&1
```

`PIP_CONFIG_FILE=/dev/null` vô hiệu hóa việc đọc file cấu hình pip trong quy trình này; cơ chế đó được nêu ở [tài liệu cấu hình pip](https://pip.pypa.io/en/stable/topics/configuration/). Bộ biến môi trường sạch tránh kế thừa các tùy chọn như `PIP_TARGET`, `PIP_EXTRA_INDEX_URL` và các đường dẫn Python từ phiên làm việc khác. Không chạy `pip install -U pip`, không dùng editable install và không cài trực tiếp từ checkout.

Chế độ `-I` của CPython loại thư mục hiện hành và user site-packages khỏi đường tìm module, đồng thời bỏ qua các biến `PYTHON*`. Đây là biện pháp chống import nhầm, không phải cơ chế giới hạn quyền thực thi. Xem [tùy chọn dòng lệnh Python 3.11](https://docs.python.org/3.11/using/cmdline.html#cmdoption-I).

`pip check` kiểm tra sự tương thích của dependency **đã khai báo**, không phát hiện chắc chắn một lệnh `import` mà tác giả quên khai báo dependency. Vì vậy, kiểm tra này cần đi cùng smoke hành vi. Tham khảo [tài liệu pip check](https://pip.pypa.io/en/stable/cli/pip_check/).

## 6. Đo coverage của package đã cài và giữ nguyên tín hiệu lỗi

Tiếp tục trong shell có các biến ở phần trước:

```bash
clean "$QA" -I -m coverage --version \
  > "$RUN/evidence/coverage-version.txt"
clean "$QA" -I -VV > "$RUN/evidence/python-qa.txt" 2>&1
clean "$QA" -I -m pip --version > "$RUN/evidence/pip-qa.txt"
clean "$QA" -I -m pip freeze --all > "$RUN/evidence/packages-qa.txt"
clean "$RT" -I -VV > "$RUN/evidence/python-runtime.txt" 2>&1
clean "$RT" -I -m pip --version > "$RUN/evidence/pip-runtime.txt"
clean "$RT" -I -m pip freeze --all > "$RUN/evidence/packages-runtime.txt"

set +e
clean "$QA" -I -m coverage run --rcfile="$HARNESS/coverage.ini" \
  --data-file="$RUN/evidence/.coverage" \
  -m unittest discover -s "$HARNESS/qa_tests" -p 'test_*.py' -v \
  > "$RUN/evidence/api-tests.log" 2>&1
api_rc=$?

clean "$QA" -I -m coverage json --rcfile="$HARNESS/coverage.ini" \
  --data-file="$RUN/evidence/.coverage" -o "$RUN/evidence/coverage.json"
json_rc=$?

# 85 là ngưỡng tổng hợp minh họa được quyết định trước khi chạy.
clean "$QA" -I -m coverage report --rcfile="$HARNESS/coverage.ini" \
  --data-file="$RUN/evidence/.coverage" --fail-under=85 \
  > "$RUN/evidence/coverage.txt" 2>&1
coverage_rc=$?
set -e

printf 'api=%s\ncoverage_json=%s\ncoverage_gate=%s\n' \
  "$api_rc" "$json_rc" "$coverage_rc" > "$RUN/evidence/qa-status.txt"
```

Với coverage.py `7.6.12`, `--rcfile` là tùy chọn của từng lệnh, `run` hỗ trợ chạy module bằng `-m`, và `report --fail-under` có thể làm lệnh trả mã khác `0` khi không đạt ngưỡng. Xem [tài liệu giao diện lệnh phiên bản này](https://coverage.readthedocs.io/en/7.6.12/cmd.html). Ngưỡng `85` ở trên chỉ minh họa cách tự động hóa, không phải chuẩn chất lượng chung hay kết quả dự kiến của ví dụ.

Cần kiểm tra log ghi đúng số test đã thu thập. Chạy thành công với “0 tests” phải bị từ chối. Nếu test API lỗi nhưng lệnh tạo báo cáo thành công, bộ kiểm tra vẫn thất bại. Nếu công cụ đo không có dữ liệu hoặc không tạo được JSON, đánh dấu lỗi bằng chứng; không thay file cũ vào để làm kết quả trông đầy đủ.

Sau khi có báo cáo:

1. Đọc các dòng và nhánh thiếu của `demo_totals`, không chỉ dòng `TOTAL`.
2. Ánh xạ từng thiếu hụt về AC hoặc rủi ro kỹ thuật. Ví dụ, thiếu nhánh từ chối `bool` liên quan trực tiếp AC-03.
3. Tách thiếu test, thiếu assertion, thiếu chức năng và nhánh không khả thi thật sự.
4. Nếu bổ sung test, chạy lại với dữ liệu coverage mới; không append dữ liệu cũ khác artifact hoặc khác cấu hình đo.
5. Với nhiều nền tảng, giữ báo cáo theo từng job. Coverage hợp nhất không chứng minh từng nền tảng đã phủ cùng các tình huống.

## 7. Smoke test artifact bằng thư viện chuẩn

`smoke_artifact.py` bên dưới là harness kiểm tra gói đã cài, không phải mã nguồn ứng dụng. Nó được chạy bởi Python của runtime, không cần cài thêm công cụ kiểm thử. Các lệnh con có thời hạn, không dùng shell và chạy từ thư mục tạm không chứa checkout.

```python
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
import tempfile
from importlib.metadata import version


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    fixtures = Path(sys.argv[1]).resolve()
    evidence = Path(sys.argv[2]).resolve()
    evidence.parent.mkdir(parents=True, exist_ok=True)
    names = (
        "good.json", "empty.json", "negative.json",
        "boolean.json", "malformed.json",
    )
    before = {name: digest(fixtures / name) for name in names}

    # Chỉ harness mới được import package; không chèn đường dẫn checkout.
    import demo_totals
    origin = Path(demo_totals.__file__).resolve()
    roots = {
        Path(sysconfig.get_path(key)).resolve()
        for key in ("purelib", "platlib")
    }
    require(sys.prefix != sys.base_prefix, "not in a virtual environment")
    require(any(origin.is_relative_to(root) for root in roots),
            f"unexpected import origin: {origin}")
    require(version("demo-totals") == "1.4.0", "wrong distribution version")

    script = Path(sys.executable).parent / "demo-totals"
    require(script.is_file(), "console entry point is missing")
    commands = (
        ("module", [sys.executable, "-I", "-m", "demo_totals"]),
        ("console", [str(script)]),
    )
    rows = []

    with tempfile.TemporaryDirectory(prefix="demo-smoke-") as work:
        home = Path(work) / "home"
        home.mkdir()
        env = {"PATH": "/usr/bin:/bin", "HOME": str(home), "LANG": "C.UTF-8"}

        def call(label, base, args):
            result = subprocess.run(
                base + args,
                cwd=work,
                env=env,
                text=True,
                encoding="utf-8",
                capture_output=True,
                timeout=10,
                check=False,
            )
            rows.append({
                "case": label,
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
            })
            return result

        for entry, base in commands:
            r = call(f"AC-05/{entry}/version", base, ["--version"])
            require((r.returncode, r.stdout, r.stderr) ==
                    (0, "demo-totals 1.4.0\n", ""), "version contract failed")

            for filename, expected in (
                ("good.json", {"count": 2, "total": 3500}),
                ("empty.json", {"count": 0, "total": 0}),
            ):
                r = call(f"AC-01-02/{entry}/{filename}", base,
                         [str(fixtures / filename)])
                require(r.returncode == 0 and r.stderr == "", "success exit failed")
                require(json.loads(r.stdout) == expected, "wrong JSON result")

            for filename in ("negative.json", "boolean.json", "malformed.json"):
                r = call(f"AC-03-04/{entry}/{filename}", base,
                         [str(fixtures / filename)])
                require((r.returncode, r.stdout, r.stderr) ==
                        (2, "", "error: invalid input\n"), "invalid input contract failed")

            missing = Path(work) / "not-created.json"
            require(not missing.exists(), "missing-path fixture is not missing")
            r = call(f"AC-04/{entry}/missing", base, [str(missing)])
            require((r.returncode, r.stdout, r.stderr) ==
                    (2, "", "error: cannot read input\n"), "file error contract failed")

    after = {name: digest(fixtures / name) for name in names}
    require(before == after, "AC-07: input fixture changed")
    return {
        "status": "PASS",
        "distribution": "demo-totals",
        "version": version("demo-totals"),
        "origin": str(origin),
        "python": sys.version,
        "cases": rows,
        "fixture_sha256": after,
    }


if __name__ == "__main__":
    output = Path(sys.argv[2]).resolve()
    try:
        report = main()
    except Exception as exc:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps({"status": "FAIL", "error": str(exc)}, indent=2),
            encoding="utf-8",
        )
        raise
    else:
        output.write_text(json.dumps(report, indent=2), encoding="utf-8")
```

Không dùng `assert` cho các điều kiện bắt buộc của script điều phối để tránh việc chúng bị bỏ khi người vận hành bật tối ưu hóa Python. Lỗi timeout, thiếu entry point, lỗi import hoặc stdout không phải JSON đều làm script thất bại. Với harness dùng lâu dài, có thể ghi dần từng ca để giữ thêm chẩn đoán khi lỗi xuất hiện giữa chừng; bản tối giản này lưu kết quả đầy đủ khi PASS và lỗi tổng khi FAIL.

Chạy smoke và tổng hợp mã trả về trong cùng shell:

```bash
set +e
clean "$RT" -I "$HARNESS/smoke_artifact.py" \
  "$HARNESS/fixtures" "$RUN/evidence/smoke.json" \
  > "$RUN/evidence/smoke.log" 2>&1
smoke_rc=$?
set -e
printf 'smoke=%s\n' "$smoke_rc" > "$RUN/evidence/smoke-status.txt"

if [ "$api_rc" -ne 0 ] || [ "$json_rc" -ne 0 ] || \
   [ "$coverage_rc" -ne 0 ] || [ "$smoke_rc" -ne 0 ]; then
  printf 'FAILED: xem bang chung tai %s\n' "$RUN/evidence" >&2
  exit 1
fi
printf 'Cac lenh tu dong da qua; con doi chieu ma tran AC tai %s\n' "$RUN/evidence"
```

Đoạn điều phối không tự tuyên bố nghiệm thu chỉ vì các mã trả về bằng `0`. Người phụ trách còn phải kiểm tra danh sách test thực sự đã chạy, ma trận truy vết và các rủi ro chưa được bao phủ. Với dữ liệu ví dụ, smoke phải có 14 ca CLI: 7 ca cho mỗi entry point.

## 8. Chốt kết quả theo tiêu chí, không theo một con số

Một quy tắc quyết định có thể áp dụng cho bài này:

```text
Đủ điều kiện bàn giao để xét duyệt =
    đầu vào đúng danh tính/hash đã duyệt
    VÀ cài offline thành công trong cả hai môi trường mới
    VÀ bộ API thực sự được thu thập, không lỗi/skip ngoài kế hoạch
    VÀ coverage có dữ liệu đúng package và đạt ngưỡng đã thống nhất
    VÀ không còn thiếu hụt quan trọng chưa được xử lý/chấp thuận
    VÀ smoke runtime PASS, đủ 14 ca, import đúng site-packages
    VÀ mỗi AC có bằng chứng PASS hoặc ngoại lệ được duyệt rõ ràng.
```

Không sử dụng trạng thái “test tồn tại” để thay thế “test PASS”. Không nhận một ngoại lệ chung kiểu “coverage thấp nhưng chắc không sao”. Ngoại lệ cần chỉ rõ tiêu chí bị ảnh hưởng, hậu quả, người có quyền chấp thuận và điều kiện xem lại.

Ví dụ đối chiếu sau đây là tình huống giả định để luyện quyết định, không phải kết quả chạy của đoạn mã:

| Quan sát | Diễn giải | Quyết định |
| --- | --- | --- |
| Coverage tổng hợp 97%, `[true]` được cộng thành `1` | AC-03 thất bại dù mã đã chạy nhiều | Không đạt; sửa validation và giữ test hồi quy |
| API xanh, console script không có trong venv runtime | Wheel/entry point chưa đáp ứng AC-05 | Không đạt; sửa cấu hình đóng gói, tạo artifact mới và kiểm tra lại |
| `pip check` xanh, CLI lỗi thiếu thư viện chỉ có trong QA | Có thể thiếu khai báo runtime dependency | Không đạt; bổ sung khai báo và đầu vào offline được duyệt |
| 100% statement, còn nhánh sai dữ liệu chưa chạy | Độ phủ dòng không thay độ phủ nhánh và AC âm | Bổ sung test và xem lại phép đo |
| Coverage thấp do CLI chưa được đo, smoke xanh | Có bằng chứng CLI hành vi nhưng chưa có bằng chứng cấu trúc đó | Giữ báo cáo trung thực; bổ sung đo hoặc xin ngoại lệ đúng phạm vi |
| Không tạo được môi trường do thiếu wheel phù hợp | Chưa có bằng chứng kiểm tra trên nền tảng mục tiêu | BLOCKED, không ghi PASS và không mở mạng để chữa tạm |

Bằng chứng cần được gắn với **cùng artifact bất biến**. Nếu sửa một file nguồn, đổi dependency hoặc xây lại wheel, đó là ứng viên mới, kể cả vẫn dùng chuỗi phiên bản `1.4.0`. Không tái sử dụng log của ứng viên cũ cho ứng viên mới.

## 9. Hồ sơ tối thiểu và giới hạn của lần kiểm tra

Hồ sơ cho người xét duyệt nên có:

- Tên wheel, SHA-256 đối chiếu với nguồn phê duyệt, mã nguồn/revision tạo artifact nếu quy trình có cung cấp; không chỉ ghi số phiên bản.
- Bản lockfile, định danh harness và fixture, nền tảng/kiến trúc, interpreter, pip, coverage và các gói thực tế ở từng môi trường.
- Log cài đặt offline, `pip check`, test API, cấu hình đo, dữ liệu coverage và báo cáo có thể đọc lại.
- Kết quả smoke, vị trí import, 14 ca đã chạy, mã trả về từng giai đoạn và ma trận AC đã điền kết quả.
- Những phần chưa kiểm tra, ngoại lệ và người chịu trách nhiệm quyết định.

Chỉ đọc các record cần thiết; không đính kèm credential, biến môi trường đầy đủ hoặc dữ liệu sản xuất vào log. Lưu bằng chứng theo chính sách nội bộ, không tự tải lên dịch vụ ngoài hay xuất bản wheel. Các thư mục môi trường dùng một lần có thể được loại bỏ theo quy trình sau khi bằng chứng cần thiết đã được giữ lại; không sao chép venv sang máy khác làm “bản cài chuẩn”.

Smoke trên Linux/CPython 3.11 không chứng minh wheel hoạt động trên Windows, một bản Python khác, hoặc một nền tảng có thư viện native khác. Với dịch vụ web Python, cùng nguyên tắc vẫn áp dụng: cài đúng artifact trong môi trường mới, khởi động đúng entry point WSGI/ASGI, kiểm tra readiness và một luồng yêu cầu nhỏ bằng fixture cục bộ. Đó phải là một kế hoạch bổ sung với máy chủ và dependency đã được duyệt, không tự kết nối cơ sở dữ liệu hay API thật từ bài CLI này.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ assert kết quả khác `None`, rồi lấy coverage cao làm PASS | Test chạy qua mã nhưng không kiểm tra giá trị nghiệp vụ; tổng sai vẫn xanh | Sai: `result is not None` → Đúng: so sánh đủ khóa, giá trị, kiểu và thêm ca âm/bool theo AC-03 |
| Dùng editable install từ checkout để chứng minh wheel đạt | Checkout cung cấp module/resource bị thiếu trong gói bàn giao | Cài wheel có hash đã duyệt vào venv mới, chạy ngoài checkout và kiểm tra origin thuộc site-packages của venv |
| Cài công cụ kiểm thử vào runtime cho tiện | Dependency của công cụ có thể che dependency ứng dụng khai báo thiếu | Giữ QA và runtime riêng; runtime chỉ nhận ứng dụng cùng dependency runtime đã duyệt, smoke dùng thư viện chuẩn |
| Bỏ offline hoặc kiểm tra hash khi thiếu gói | Phép kiểm tra dùng byte chưa được duyệt, không còn tái lập theo bộ đầu vào | Ghi BLOCKED, xin wheel/hash tương thích qua quy trình duyệt và tạo lại môi trường; không tải gói để chữa tạm |
| Chỉ giữ mã thoát báo cáo cuối hoặc dùng lại log của wheel cũ | Test lỗi có thể bị lệnh báo cáo thành công che khuất; cùng phiên bản chưa chắc cùng byte | Giữ riêng mã lỗi từng giai đoạn, kiểm tra số test/ca thực chạy và gắn log với hash ứng viên; đổi wheel phải kiểm tra lại |

## Bài thực hành

Các bài độc lập dùng dữ liệu giả lập. Chỉ chạy phần mã khi đã có runner offline, artifact và dependency cục bộ được duyệt; không tìm gói từ Internet.

### Bài 1. Phân loại bằng chứng

Hồ sơ minh họa có ba record: R1 ghi API `[1200,2300]` trả đúng `count=2,total=3500`; R2 ghi tổng coverage 97%; R3 ghi đủ 14 ca smoke nhưng không ghi origin hoặc hash wheel. Lập bảng ba hàng gồm lớp bằng chứng, AC có thể hỗ trợ và điều còn thiếu. Đầu ra phải có kết luận có được gán PASS cho AC-06 hay chưa.

### Bài 2. Viết oracle cho trường hợp biên

Theo hợp đồng phần 2, viết file unittest độc lập cho `[0,0]`, `[False]` và `{"values":[1]}`. Đầu ra cần ca thành công kiểm tra đúng dictionary và kiểu `int` của hai giá trị; hai ca sai phải kiểm tra `ValueError`. Không sinh expected bằng cách gọi lại `summarize` và không viết mã triển khai ứng dụng.

### Bài 3. Xử lý bộ đầu vào offline thiếu tương thích

Runner mục tiêu là Linux/CPython 3.11. Wheel ứng dụng `py3-none-any` và lockfile có hash được duyệt, nhưng wheel coverage duy nhất chỉ hỗ trợ CPython 3.12. Viết biên bản gồm trạng thái toàn quy trình, phần chưa có bằng chứng và đầu vào cần bổ sung. Nêu rõ có được tự đổi interpreter, dùng sdist hoặc bỏ hash để tiếp tục không.

### Bài 4. Tổng hợp quyết định bàn giao

Ứng viên H1 (ký hiệu cho hash đã duyệt) có API 4 phương thức PASS, coverage tổng hợp 92%; báo cáo smoke tự ghi PASS với 14 ca nhưng origin là `/work/checkout/demo_totals/__init__.py`, không có hash fixture trước/sau. Có thêm smoke cũ PASS của ứng viên H0. Lập bảng kết luận AC-06, AC-07 và quyết định bàn giao H1; đề xuất thứ tự sửa quy trình và tạo lại bằng chứng. Không dùng H0 để thay bằng chứng H1.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng đối chiếu:

| Record | Lớp bằng chứng / AC có thể hỗ trợ | Điều còn thiếu |
| --- | --- | --- |
| R1 | Hành vi / ca thường AC-01 | Chưa chứng minh biên, lỗi hoặc giao diện CLI |
| R2 | Cấu trúc / hỗ trợ rà khoảng trống, không tự chứng minh AC | Cấu hình, dòng/nhánh thiếu và liên hệ với từng AC |
| R3 | Smoke giao diện / hỗ trợ AC-01–05 nếu đúng oracle | Danh tính artifact và origin để chứng minh dùng đúng bản cài |

AC-06 chưa đủ bằng chứng vì thiếu origin; 97% không bù được thiếu hụt đó.

**Bài 2.** Một file hợp lệ cho harness, không đặt package ứng dụng bên cạnh nó:

```python
import unittest
from demo_totals.core import summarize


class BoundaryTests(unittest.TestCase):
    def test_two_zeros(self):
        result = summarize([0, 0])
        self.assertIs(type(result), dict)
        self.assertEqual(result, {"count": 2, "total": 0})
        self.assertIs(type(result["count"]), int)
        self.assertIs(type(result["total"]), int)

    def test_invalid_inputs(self):
        for value in ([False], {"values": [1]}):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    summarize(value)


if __name__ == "__main__":
    unittest.main()
```

Hai số 0 vẫn là hai phần tử nên `count=2`; bool và object không thuộc miền đầu vào. Kiểm tra kiểu ngăn việc `False == 0` làm oracle chấp nhận kết quả sai kiểu. File bổ sung này có 2 phương thức và 2 subtest, không thay đổi số phương thức của file mẫu ban đầu.

**Bài 3.** Ghi `BLOCKED: thiếu wheel coverage tương thích CPython 3.11`. Chưa có bằng chứng QA/coverage và chưa hoàn tất quy trình hai môi trường; wheel ứng dụng phù hợp không làm toàn quy trình thành PASS. Yêu cầu wheel công cụ đúng interpreter/ABI/nền tảng, hash được duyệt và lockfile tương ứng; sau đó dựng lại môi trường mới. Không tự đổi mục tiêu sang 3.12, dùng sdist hay bỏ hash vì đó là thay đổi đầu vào/phạm vi, cần kế hoạch được duyệt riêng.

**Bài 4.** Bảng quyết định:

| Hạng mục | Kết luận | Lý do |
| --- | --- | --- |
| AC-06 | Không đạt điều kiện phép kiểm tra | Origin thuộc checkout; harness mẫu phải từ chối origin này |
| AC-07 | Chưa đủ bằng chứng | Thiếu hash fixture trước/sau |
| H1 | Chưa đủ điều kiện bàn giao để xét duyệt | API và 92% không bù thiếu hụt; log H0 không đại diện H1 |

Giữ hồ sơ lỗi; kiểm tra vì sao harness ghi PASS trái điều kiện origin, sửa cách cài/vị trí chạy, nhận diện lại H1 và tạo QA/runtime mới ngoài checkout. Chạy lại với log riêng và hash fixture trước/sau, đối chiếu đủ ca và từng AC; nếu đổi wheel thì phải nhận diện ứng viên mới.

</details>

## Câu hỏi tự kiểm tra

1. Bộ test báo 100% coverage nhưng chỉ kiểm tra `result is not None`. Nêu hai thay đổi cần làm trước khi có thể dùng báo cáo làm bằng chứng cho AC-01 và AC-03.
2. Runtime thiếu một wheel dependency. Có được bỏ `--require-hashes` và cài từ Internet để hoàn tất smoke không? Phải ghi trạng thái nào?
3. API PASS, coverage đạt ngưỡng, smoke có 13 ca thay vì 14 và thiếu `console/missing`. Có đủ bằng chứng cho AC-04 ở cả hai entry point không?
4. Vì sao chạy từ checkout với `pip install -e .` có thể che một lỗi mà cài wheel từ thư mục tạm sẽ phát hiện?
5. Từ số liệu 90/100 statement và 30/40 đích nhánh, tính ba tỷ lệ và giải thích vì sao không được gọi tất cả là “90% coverage”.

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Viết oracle kiểm tra chính xác `count`, `total` cho đầu vào hợp lệ; thêm các trường hợp sai miền, đặc biệt bool/âm/sai kiểu với kỳ vọng lỗi rõ ràng. Sau đó chạy lại và liên kết kết quả với từng AC, không giữ phần trăm cũ làm kết luận.
2. Không. Đánh dấu BLOCKED vì thiếu đầu vào được duyệt, yêu cầu bộ wheel/hash tương thích và chạy lại môi trường mới khi đủ điều kiện.
3. Chưa. Đường đi lỗi file của console chưa có bằng chứng. Tìm nguyên nhân thiếu ca, sửa harness nếu cần và thực hiện lại; không suy diễn từ entry point còn lại.
4. Checkout có thể cung cấp module, resource hoặc đường import không có trong wheel. Editable install không đại diện cho nội dung được bàn giao; thư mục tạm và kiểm tra origin giúp phát hiện sự phụ thuộc đó.
5. Statement `90%`, branch `75%`, tổng hợp theo cơ hội thực thi khoảng `85,71%`. Các mẫu số khác nhau và không tỷ lệ nào tự chứng minh các assertion hoặc yêu cầu đều đúng.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Đối chiếu danh tính/hash wheel với nguồn duyệt độc lập; kiểm tra quyền sở hữu và phạm vi ứng dụng vô hại.
- [ ] Rà hai lockfile và wheelhouse: đủ wheel tương thích, phiên bản/hash cố định, không URL/VCS/editable hoặc nguồn ngoài bundle.
- [ ] Xác nhận runner chặn egress, không gắn credential; chỉ dùng fixture giả lập cục bộ và đầu vào được bảo vệ.
- [ ] Tạo hai venv mới không có system site-packages; runtime không có công cụ QA; giữ log cài offline và `pip check`.
- [ ] Xác nhận file API mẫu chạy đủ 4 phương thức/6 subtest lỗi, các test bổ sung được thu thập và không có skip ngoài kế hoạch.
- [ ] Kiểm tra coverage đúng package, bật branch, dùng dữ liệu mới; đối chiếu nhánh thiếu với AC và ngưỡng đã thống nhất.
- [ ] Xác nhận đủ 14 ca smoke ở cả hai entry point, đúng mã thoát/stdout/stderr/nội dung JSON; origin trong runtime site-packages và hash fixture không đổi.
- [ ] Giữ mã lỗi từng giai đoạn, điền bằng chứng cho từng AC của cùng artifact; ghi ngoại lệ/giới hạn, bỏ bí mật khỏi hồ sơ và không tự xuất bản hay tải ra ngoài.

## Tổng kết

Kết luận quan trọng nhất: **coverage giúp đặt câu hỏi về phần mã chưa được kiểm tra; tiêu chí nghiệm thu xác định điều cần chứng minh; smoke trong môi trường sạch chứng minh một phần khả năng sử dụng của đúng artifact sẽ bàn giao**. Cần cả ba và phải nói rõ giới hạn của từng loại bằng chứng.

## Tài liệu tham khảo

1. [coverage.py 7.6.12: Branch coverage measurement](https://coverage.readthedocs.io/en/7.6.12/branch.html): Tra cứu đích nhánh, nhánh thiếu và cách tính tỷ lệ tổng hợp theo cơ hội thực thi.
2. [pip: pip install](https://pip.pypa.io/en/stable/cli/pip_install/): Tra cứu các cờ cài offline, chỉ nhận wheel và kiểm tra hash, dùng cùng việc rà requirement/bundle.
3. [Python 3.11: venv](https://docs.python.org/3.11/library/venv.html): Tra cứu cách tạo môi trường mới, mức tách package, nhận diện venv và giới hạn việc sao chép môi trường.
