# Ghi nhận môi trường thư viện để người khác tái chạy được

## 1. Mã nguồn giống nhau chưa chắc tạo ra cùng kết quả

Một analyst gửi notebook phân tích booking cho đồng nghiệp. Máy của analyst chạy thành công; máy đồng nghiệp báo lỗi import một thư viện. Sau khi cài phiên bản mới nhất, notebook chạy nhưng confidence interval khác ở bước bootstrap. Một biểu đồ cũng đổi font và thứ tự danh mục. Cả hai người đều mở cùng một file notebook, nhưng họ **không chạy cùng một môi trường**.

Đây là lý do một phân tích có căn cứ cần ghi lại **môi trường thư viện**: phiên bản ngôn ngữ, package trực tiếp và gián tiếp, công cụ quản lý dependency, hệ điều hành, kiến trúc, runtime, cấu hình và những yếu tố khác có thể ảnh hưởng kết quả. Người khác phải biết **đã dùng gì**, **khôi phục bằng cách nào** và **kiểm tra ra sao**.

Trong mô-đun **DATA_ANALYTICS**, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo. Bài thuộc chương **Tái lập và tự động hóa** này tập trung vào một yêu cầu cụ thể: **ghi nhận môi trường thư viện để người khác tái chạy được**. Một báo cáo chỉ có code và kết quả cuối không đủ nếu thiếu dependency, version, nguồn dữ liệu và cấu hình đã tạo ra kết quả.

**Mọi dự án, số liệu, phiên bản môi trường và đường dẫn trong bài là ví dụ tổng hợp phục vụ học tập.** Danh sách phiên bản minh họa không phải tuyên bố về phiên bản mới nhất, tương thích phổ quát hay một môi trường đã được thực thi kiểm chứng.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao **mã nguồn, dữ liệu và môi trường thực thi** cùng quyết định khả năng tái lập.
2. Phân biệt **reproducible, repeatable, replicable** và mức tái lập chính xác so với tương đương.
3. Liệt kê các thành phần của môi trường: runtime, OS, architecture, package manager, libraries, system dependencies, locale và timezone.
4. Phân biệt **direct dependencies** với **transitive dependencies**.
5. Chọn cách ghi dependency phù hợp: version range, pin, constraints, lockfile và artifact hashes.
6. Tạo và khôi phục môi trường Python bằng virtual environment và lockfile.
7. Tạo và khôi phục môi trường R bằng renv và renv.lock.
8. Ghi lại phiên bản runtime, package, hệ điều hành, kiến trúc và cấu hình thực tế.
9. Kiểm soát random seed, timezone, locale, encoding, floating-point và parallel execution.
10. Tách secrets khỏi cấu hình, lưu data version và tham số phân tích.
11. Thiết kế lệnh chạy, validation checks và run manifest cho người nhận.
12. Chẩn đoán environment drift khi kết quả giữa hai máy khác nhau.
13. Đối chiếu một bài tập độc lập bằng Python/R mà không nhầm lỗi môi trường với thay đổi dữ liệu.

## 3. Ba lớp cần được tái lập

Một kết quả phân tích có thể hình dung qua ba lớp:

\[
\boxed{
\text{Kết quả}
=f(\text{Code},\ \text{Data},\ \text{Environment},\ \text{Parameters})
}
\]

Đây là mô hình tư duy, không phải công thức thống kê. Nếu chỉ lưu code, còn data snapshot hoặc parameters thay đổi, kết quả vẫn có thể khác.

| Lớp | Cần lưu | Ví dụ |
| --- | --- | --- |
| **Code** | Source version, commit, query, notebook/script | analysis.py, model.R, Git commit |
| **Data** | Dataset ID, snapshot/as-of, schema, checksum, access rule | booking_events_2026-09-v1 |
| **Environment** | Runtime, package versions, OS, architecture, system libs | Python, pandas, NumPy, R, renv |
| **Parameters** | Seed, time window, filters, model options, config | D7, seed 20261215 |
| **Execution** | Command, working directory, environment variables, timestamp | uv run python analysis.py |
| **Outputs** | Metrics, logs, figures, validation results | summary.csv, effect.png |

Thiếu một lớp có thể làm việc tái chạy không còn tương đương. Ví dụ: cùng code nhưng dataset đã backfill; cùng data nhưng timezone khác; cùng package nhưng seed khác; cùng seed nhưng thuật toán parallel không bảo đảm thứ tự thực thi.

## 4. Phân biệt các mức tái lập

| Mức | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Re-run** | Có chạy lại được cùng pipeline không? | Lệnh chạy kết thúc không lỗi |
| **Computational reproducibility** | Có tái tạo kết quả từ code, data, environment đã lưu không? | Bảng effect/CI khớp trong tolerance |
| **Repeatability** | Cùng nhóm, cùng setup, chạy lại có ổn định không? | Lặp pipeline trên cùng snapshot |
| **Replicability** | Nhóm/môi trường độc lập có tái hiện kết quả theo protocol không? | Người khác dựng lại và tính ra kết quả tương đương |
| **Robustness** | Kết luận có giữ khi thay giả định hợp lý không? | Sensitivity với window, model, missingness |

Một notebook chạy được không chứng minh kết quả **đúng**. Nó chỉ cho thấy một đường chạy thành công. Tái lập tính toán cũng không tự chứng minh dữ liệu nguồn đúng, thiết kế nhân quả hợp lệ hoặc kết luận kinh doanh thích hợp.

## 5. Môi trường thực thi gồm những gì?

Một environment manifest nên ghi tối thiểu:

| Thành phần | Ví dụ thông tin cần ghi | Vì sao ảnh hưởng |
| --- | --- | --- |
| **Language runtime** | Python 3.x.y hoặc R x.y.z | Syntax, runtime behavior, standard library |
| **Package manager** | pip, uv, conda, renv | Dependency resolution và cách cài |
| **Direct packages** | pandas, NumPy, scipy, dplyr | API và thuật toán được gọi trực tiếp |
| **Transitive packages** | Các package phụ thuộc khác | Có thể đổi dù code không gọi trực tiếp |
| **OS** | Windows, Ubuntu, macOS và version | Binary wheels, path, system calls |
| **Architecture** | x86_64, ARM64 | Binary compatibility và numeric libraries |
| **System libraries** | BLAS/LAPACK, OpenSSL, GDAL, libc | Native code và kết quả/khả năng chạy |
| **Locale/encoding** | C.UTF-8, UTF-8 | Sắp xếp chuỗi, parse số, hiển thị |
| **Timezone** | UTC, Asia/Ho_Chi_Minh | Cửa sổ thời gian và timestamp |
| **Randomness** | Seed, RNG algorithm, package version | Bootstrap, simulation, model initialization |
| **Parallelism** | Thread count, worker count, device | Thứ tự tính toán và reproducibility |
| **Hardware** | CPU, GPU, accelerator | Kernel và floating-point behavior |
| **Configuration** | Parameters, environment variables không bí mật | Chọn dữ liệu, model và output |

Không phải dự án nào cũng cần ghi từng chi tiết phần cứng. Hãy ghi **những yếu tố có thể ảnh hưởng khả năng chạy hoặc kết quả**, theo mức rủi ro của phân tích.

## 6. Direct dependency và transitive dependency

Giả sử script Python gọi hai thư viện pandas và scipy. Đây là **direct dependencies**. Chúng có thể kéo theo nhiều thư viện khác, chẳng hạn NumPy, date/time utilities hoặc binary runtime. Các gói được cài do một gói khác yêu cầu là **transitive dependencies**.

- Chỉ ghi pandas và scipy giúp người đọc hiểu package chính nhưng chưa cố định toàn bộ đồ thị dependency.
- Chỉ ghi “cài pandas mới nhất” cho phép resolver chọn phiên bản khác ở lần chạy sau.
- Lockfile ghi lại cách resolver đã chốt toàn bộ dependency graph cho một môi trường.
- OS/native libraries có thể nằm ngoài lockfile của Python/R; cần ghi riêng hoặc đóng gói bằng container phù hợp.

Một package version đơn lẻ không phải toàn bộ environment. Cần biết cả **runtime và dependency closure**.

## 7. Version range, pin và lockfile

| Cách khai báo | Ví dụ | Đặc điểm |
| --- | --- | --- |
| **Unbounded** | pandas | Resolver có thể chọn phiên bản mới khác |
| **Range** | pandas>=2.2,<3 | Linh hoạt, nhưng kết quả resolve có thể thay đổi |
| **Exact pin** | pandas==2.2.3 | Cố định direct package đó |
| **Constraints** | numpy<2.2 | Hạn chế resolver trong một phạm vi |
| **Lockfile** | uv.lock, renv.lock | Ghi phiên bản dependency đã resolve |
| **Hash-verified artifacts** | Requirements kèm hashes | Xác thực artifact theo hash được khai báo |

Không phải dự án nào cũng cần pin mọi thứ bằng tay. Một cách thực hành là:

1. Khai báo **direct dependencies** và các version range có chủ đích.
2. Resolve trong môi trường được kiểm soát.
3. Sinh **lockfile** và commit cùng source.
4. Dùng chế độ cài đặt theo lockfile khi khôi phục.
5. Kiểm tra định kỳ và cập nhật dependency có review.

**Lockfile là kết quả resolve, không phải danh sách có thể viết tùy ý để đoán dependency.** Hãy để công cụ quản lý môi trường sinh và cập nhật nó.

## 8. Khi nào cần exact pin?

Exact pin hữu ích khi:

- Cần tái hiện báo cáo đã phát hành.
- Package có API/behavior thay đổi giữa minor/major versions.
- Kết quả phụ thuộc vào thuật toán hoặc implementation cụ thể.
- Một dependency native nhạy cảm với ABI hoặc hệ thống.
- Có yêu cầu audit và cần tái tạo đúng dependency graph.

Version range hữu ích khi:

- Xây thư viện dùng lại cho nhiều dự án.
- Muốn nhận bug fixes tương thích trong một dải.
- Có automated test xác nhận nhiều phiên bản hỗ trợ.

Không nên nhầm **pin** với **bảo mật**. Pin quá cũ mà không có quy trình cập nhật có thể giữ lỗ hổng. Cần có lịch review, vulnerability scanning và quy trình tạo lockfile mới có kiểm tra.

## 9. Ghi lại Python runtime và package versions

Một môi trường Python thực hành có thể dùng venv hoặc công cụ quản lý project. Luôn dùng **đúng interpreter** khi cài và chạy package:

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
python -m pip --version
python -m pip install pandas scipy
python -m pip freeze
~~~

Trên Linux/macOS:

~~~bash
python3.12 -m venv .venv
source .venv/bin/activate
python --version
python -m pip --version
python -m pip install pandas scipy
python -m pip freeze
~~~

python -m pip giúp gọi pip gắn với interpreter hiện tại, giảm nhầm lẫn khi máy có nhiều Python. pip freeze ghi snapshot các package đã cài, nhưng **không tự ghi OS, Python build, system libraries, source data, config hay toàn bộ cách dựng môi trường**. Với dự án dài hạn, hãy quản lý dependency declaration và lockfile riêng.

## 10. Python project với pyproject.toml và uv.lock

Một ví dụ file pyproject.toml:

~~~toml
[project]
name = "booking-measurement"
version = "0.1.0"
requires-python = ">=3.12,<3.13"
dependencies = [
  "pandas>=2.2,<2.3",
  "numpy>=2.1,<2.2",
  "scipy>=1.14,<1.15",
  "matplotlib>=3.9,<3.10",
  "pyarrow>=18,<19",
  "pyyaml>=6,<7",
]
~~~

Đây là **khai báo direct dependency và range**. Khi dùng uv, có thể tạo và cập nhật lockfile bằng:

~~~bash
uv lock
uv sync --locked
uv run python analysis.py
~~~

- uv lock resolve dependencies và ghi uv.lock.
- uv sync --locked đồng bộ environment theo lockfile, đồng thời báo lỗi nếu lockfile cần thay đổi.
- uv run chạy lệnh trong môi trường project.

Commit cả pyproject.toml và uv.lock. Khi dependency thay đổi có chủ đích, cập nhật lockfile, review diff và chạy tests. Không tự viết nội dung uv.lock bằng tay.

**Lưu ý:** range trong pyproject.toml là policy tương thích; uv.lock là kết quả resolve cụ thể. Khi chuyển OS/architecture, hãy kiểm tra lockfile có artifact phù hợp và xác minh runtime/native dependencies.

## 11. requirements.txt, constraints và hashes

Một dự án dùng pip có thể lưu:

~~~text
pandas==2.2.3
numpy==2.1.3
scipy==1.14.1
matplotlib==3.9.2
~~~

Đây là ví dụ exact pin các package được liệt kê. Nếu chỉ có bốn dòng này, dependency bắc cầu vẫn có thể được resolve khác nhau. Có thể dùng công cụ như pip-tools để tạo requirements đã compile, và chế độ hash checking khi yêu cầu kiểm soát artifact.

Ví dụ lệnh khôi phục một file requirements đã được chuẩn bị phù hợp:

~~~bash
python -m pip install --require-hashes -r requirements.lock
~~~

Lệnh này yêu cầu mỗi requirement được khóa có hash hợp lệ theo định dạng pip hỗ trợ. Không tự thêm một hash tùy ý; hash phải đến từ artifact đã xác minh. Cũng cần ghi **Python version và platform** nếu lock artifact phụ thuộc hệ điều hành/kiến trúc.

## 12. R: dùng renv để khóa package library

Trong dự án R, renv lưu trạng thái package project trong renv.lock.

Một workflow thường gặp:

~~~r
install.packages("renv")
renv::init()
install.packages(c("dplyr", "ggplot2", "readr"))
renv::snapshot()
~~~

Sau khi thay đổi dependencies, renv::snapshot() cập nhật lockfile theo library project. Người khác khôi phục bằng:

~~~r
renv::restore()
~~~

Commit renv.lock và cấu hình project liên quan. Không chỉ gửi danh sách package trong email; cần để file lock nằm cạnh source và ghi rõ phiên bản R. **renv.lock không tự cài đặt R runtime hoặc mọi system library** cần cho package native.

## 13. Python và R có lockfile khác nhau

| Nhu cầu | Python | R |
| --- | --- | --- |
| Cô lập project | venv, conda env, project environment | Project library do renv quản lý |
| Khai báo dependencies | pyproject.toml, requirements | DESCRIPTION, package declarations |
| Khóa package graph | uv.lock, compiled requirements, conda lock | renv.lock |
| Khôi phục | uv sync --locked, pip/conda theo lock | renv::restore() |
| Ghi runtime | python --version | R.version.string |
| Kiểm tra package | python -m pip list, pip freeze | installed.packages(), renv::status() |
| Quản lý project | Git + project config | Git + project config + renv |

Không dùng requirements.txt để thay cho renv.lock, hoặc ngược lại. Một báo cáo dùng cả Python và R cần ghi **hai môi trường riêng** và cách chúng trao đổi dữ liệu.

## 14. Ghi lại Python runtime từ chính tiến trình phân tích

Không nên chỉ ghi phiên bản Python từ trí nhớ hoặc từ một terminal khác. Hãy ghi thông tin **bên trong process đang chạy phân tích**:

~~~python
import json
import platform
import sys
import sysconfig
from importlib.metadata import PackageNotFoundError, version

packages = ["pandas", "numpy", "scipy", "matplotlib", "pyarrow", "pyyaml"]
package_versions = {}
for name in packages:
    try:
        package_versions[name] = version(name)
    except PackageNotFoundError:
        package_versions[name] = None

manifest = {
    "python_version": sys.version,
    "python_executable": sys.executable,
    "implementation": platform.python_implementation(),
    "platform": platform.platform(),
    "machine": platform.machine(),
    "processor": platform.processor(),
    "python_build": platform.python_build(),
    "compiler": platform.python_compiler(),
    "prefix": sys.prefix,
    "base_prefix": sys.base_prefix,
    "soabi": sysconfig.get_config_var("SOABI"),
    "packages": package_versions,
}
print(json.dumps(manifest, indent=2, ensure_ascii=False))
~~~

Đoạn mã lấy phiên bản của một số package được liệt kê. Với dự án thật, có thể ghi **toàn bộ dependency graph** từ lockfile hoặc công cụ package manager; không nên tự liệt kê một vài package rồi gọi đó là full environment. Đường dẫn executable hữu ích để phát hiện notebook đang dùng nhầm interpreter.

## 15. Ghi lại môi trường R tại thời điểm chạy

Base R có thể ghi thông tin runtime và session:

~~~r
session_manifest <- list(
  r_version = R.version.string,
  platform = R.version$platform,
  os = Sys.info(),
  locale = Sys.getlocale(),
  timezone = Sys.timezone(),
  library_paths = .libPaths(),
  session = capture.output(sessionInfo())
)

writeLines(
  capture.output(str(session_manifest)),
  "artifacts/r-session-manifest.txt"
)
~~~

Khi dùng renv, bổ sung trạng thái project bằng renv::status() và lưu renv.lock trong version control. sessionInfo() hữu ích để ghi lại package đang attach/load, nhưng **không thay thế lockfile** và không nhất thiết liệt kê mọi dependency đã resolve.

## 16. OS, architecture, locale và timezone

Một số khác biệt môi trường không nằm trong package version:

| Yếu tố | Khác biệt có thể gặp | Cách ghi/kiểm soát |
| --- | --- | --- |
| **OS** | Path separator, permissions, native library | OS name/version |
| **Architecture** | x86_64 vs ARM64 wheels | Machine architecture |
| **Locale** | Decimal comma, date parsing, string sort | Locale name, encoding |
| **Timezone** | UTC vs local time | TZ config và timestamp semantics |
| **Line endings** | LF vs CRLF | Git attributes, text normalization |
| **Filesystem** | Case-sensitive vs case-insensitive | Tránh path khác chữ hoa/thường |
| **Shell** | PowerShell, bash, zsh | Script runner/shell version |
| **Environment variables** | Behavior phụ thuộc config | Ghi tên biến và giá trị không nhạy cảm |

Ví dụ: một file CSV có dấu phẩy làm decimal separator có thể được parse khác giữa locale. Một ngày giờ không kèm timezone có thể được diễn giải khác giữa máy. Khi metric dựa trên D7/D30, đây có thể là **sai khác logic**, không chỉ lỗi hiển thị.

## 17. System dependencies và thư viện native

Một số package Python/R gọi thư viện native:

- NumPy/SciPy có thể dùng BLAS/LAPACK cho linear algebra.
- Package xử lý ảnh/địa lý có thể phụ thuộc system libraries.
- Kết nối database có thể phụ thuộc client driver và OpenSSL.
- Package R cài từ source có thể cần compiler, headers và thư viện hệ thống.

Nếu môi trường cần những thành phần này, manifest nên ghi:

- Tên và version hệ thống quan trọng.
- Binary wheel hay source build.
- Compiler/build tool nếu package được build từ source.
- BLAS/LAPACK implementation nếu numerical result nhạy cảm.
- Container image hoặc OS package manifest khi phù hợp.

Không phải mọi dependency native đều xuất hiện trong requirements của Python hoặc renv.lock. Vì vậy, **lockfile là điều kiện quan trọng nhưng không luôn đủ** để dựng lại toàn bộ máy.

## 18. Random seed: ghi seed và cả cách dùng randomness

Kết quả bootstrap, simulation, cross-validation hoặc model initialization có thể phụ thuộc random number generator.

~~~python
import random
import numpy as np

SEED = 20261215
random.seed(SEED)
rng = np.random.default_rng(SEED)
sample = rng.choice([0, 1, 2, 3, 4], size=10, replace=True)
print(sample)
~~~

~~~r
seed <- 20261215
set.seed(seed)
sample(0:4, size=10, replace=TRUE)
~~~

Ghi seed trong config/run manifest và truyền nó vào từng thư viện có RNG riêng. Không giả định một lệnh seed ở Python kiểm soát RNG trong NumPy, scikit-learn, PyTorch hay một process khác.

**Cùng seed chưa chắc cho cùng kết quả** nếu algorithm, package version, thread scheduling, hardware hoặc thứ tự gọi RNG thay đổi. Nếu cần tái lập chặt, ghi RNG algorithm, package/runtime version, parallel settings và cách tạo seed cho từng worker.

## 19. Floating-point và sai khác số học

Máy tính biểu diễn nhiều số thập phân bằng số nhị phân gần đúng. Vì vậy:

- Thứ tự cộng số thực có thể làm sai khác vài chữ số cuối.
- Parallel reduction có thể cộng theo thứ tự khác.
- BLAS/GPU kernel có thể dùng cách tính khác nhau.
- Một số thuật toán iterative có thể dừng ở tolerance khác.

Không nên so sánh mọi output bằng equality tuyệt đối. Với phép tính số học, định nghĩa **tolerance** phù hợp:

~~~python
import math

expected = 0.1 + 0.2
observed = 0.3
assert math.isclose(
    expected, observed,
    rel_tol=1e-12,
    abs_tol=1e-12
)
~~~

Không đặt tolerance quá rộng chỉ để test pass. Tolerance phải xuất phát từ đơn vị nghiệp vụ và độ chính xác cần thiết. Với **counts, IDs, labels và trạng thái**, yêu cầu thường là khớp chính xác; với floating-point estimate có thể cho phép sai khác nhỏ có lý do.

## 20. Parallel execution và GPU

Nếu dùng nhiều thread/process hoặc GPU, cần ghi:

- CPU architecture, GPU model và driver khi có ảnh hưởng.
- Số thread/worker.
- Library/backend (BLAS, CUDA, accelerator runtime).
- Deterministic mode hoặc hạn chế của backend.
- Seed cho từng worker/process.
- Có hay không nondeterministic kernels.

Trong một số môi trường GPU, cùng code và seed vẫn có thể khác nhẹ do kernel không deterministic hoặc thứ tự thực thi. Khi đó, mô tả mức tái lập **numerically equivalent within tolerance**, không hứa bit-for-bit equality nếu không thể bảo đảm.

## 21. Notebook cần chạy được từ trạng thái sạch

Notebook dễ tạo kết quả không tái lập vì:

- Cell chạy không theo thứ tự từ trên xuống.
- Biến còn tồn tại từ một lần chạy cũ.
- File local đã được sửa thủ công.
- Output cũ không khớp code hiện tại.
- Notebook phụ thuộc working directory của tác giả.

Quy trình nghiệm thu:

1. Khởi động **kernel/process mới**.
2. Xóa output cũ nếu quy trình yêu cầu.
3. Chạy tất cả cell từ đầu theo thứ tự.
4. Kiểm tra không cần biến tạo từ một session khác.
5. So sánh output với expected checks.
6. Ghi runtime, data snapshot và run ID.

Với pipeline quan trọng, chuyển logic cốt lõi thành module/script có entry point; notebook nên dùng để trình bày và khám phá, không làm nơi duy nhất lưu logic sản xuất.

## 22. Working directory, path và file đầu vào

Không dựa vào current working directory ngẫu nhiên. Quy định cấu trúc project và path tương đối:

~~~text
booking-analysis/
  pyproject.toml
  uv.lock
  renv.lock
  config/
    analysis.yaml
  src/
    analysis.py
  r/
    analysis.R
  data/
    README.md
  artifacts/
  reports/
~~~

Thư mục data trong ví dụ có thể chỉ chứa README hướng dẫn lấy dữ liệu, không nhất thiết chứa dữ liệu thật. Với file lớn/nhạy cảm, dùng data catalog hoặc storage có quyền; ghi **dataset ID, snapshot, schema và checksum** thay vì sao chép raw data vào Git.

Trong code, xây path từ project root hoặc cấu hình rõ ràng. Không hard-code đường dẫn máy cá nhân như thư mục Desktop của tác giả.

## 23. Cấu hình phân tích và secrets

Tham số không bí mật có thể lưu trong config:

~~~yaml
analysis_id: booking-confirmation-d7
metric_version: confirmed-user-rate-d7/v1
data_snapshot: booking-events-synthetic-v1
window_days: 7
random_seed: 20261215
timezone: Asia/Ho_Chi_Minh
confidence_level: 0.95
output_dir: artifacts
~~~

Không ghi password, API token, private key hoặc database credential vào YAML/JSON, notebook hay lockfile. Secrets cần được cấp qua secret manager hoặc environment được kiểm soát. Có thể ghi **tên biến secret** trong manifest, nhưng không ghi giá trị.

Khi một cấu hình có thể thay đổi kết quả, lưu bản cấu hình đã dùng cùng run record và hash. Nếu cấu hình chứa thông tin nhạy cảm, lưu bản đã loại secret và liên kết đến secret version được quản lý phù hợp.

## 24. Data snapshot và checksum

Môi trường thư viện chỉ là một phần. Để người khác tái chạy, cần biết dữ liệu nào đã được đọc:

- Dataset/table ID và version/snapshot.
- Data as-of timestamp và timezone.
- Schema version.
- Row count và key uniqueness checks.
- Source watermark/completeness status.
- File checksum hoặc object version khi phù hợp.
- Quy tắc access/retention.

Ví dụ tạo SHA-256 cho một file aggregate không nhạy cảm:

~~~python
import hashlib
from pathlib import Path

def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

print(sha256_file("data/aggregate.csv"))
~~~

Checksum xác nhận file bytes có khớp bản đã ghi hay không; nó **không chứng minh dữ liệu đúng, hợp pháp hoặc đầy đủ**. Không tạo hash rồi công khai raw data nhạy cảm để mọi người tự tải.

## 25. Run manifest: ghi lại một lần chạy cụ thể

Một run manifest liên kết source, data, environment, config và outputs:

~~~yaml
run_id: booking-analysis-2026-12-15T090000Z
status: COMPLETED
source_revision: example-commit-id
data:
  dataset_id: booking-events-synthetic-v1
  as_of: "2026-12-14T23:59:00+07:00"
  schema_version: booking-v1
  checksum: synthetic-checksum-placeholder
environment:
  language: Python
  language_version: "3.12.8"
  package_manager: uv
  lockfile: uv.lock
  os: Ubuntu-24.04
  architecture: x86_64
  timezone: Asia/Ho_Chi_Minh
  locale: C.UTF-8
parameters:
  metric_version: confirmed-user-rate-d7/v1
  window_days: 7
  random_seed: 20261215
outputs:
  - artifacts/summary.csv
  - artifacts/effect.png
~~~

Đây là manifest giả định để minh họa cấu trúc. Giá trị example commit ID và checksum placeholder **không phải bằng chứng đã chạy**. Khi vận hành, manifest cần được tạo tự động từ đúng process, đúng lockfile và đúng snapshot.

## 26. Một environment snapshot minh họa cho dự án phân tích

Giả sử nhóm dùng một môi trường Python như sau:

| Thành phần | Giá trị ví dụ |
| --- | --- |
| **Python** | 3.12.8 |
| **OS** | Ubuntu 24.04 x86_64 |
| **Package manager** | uv, lockfile được commit |
| **pandas** | 2.2.3 |
| **NumPy** | 2.1.3 |
| **SciPy** | 1.14.1 |
| **Matplotlib** | 3.9.2 |
| **PyArrow** | 18.1.0 |
| **PyYAML** | 6.0.2 |
| **Timezone** | Asia/Ho_Chi_Minh |
| **Locale** | C.UTF-8 |
| **Seed** | 20261215 |
| **Threads** | 1 cho ví dụ kiểm tra số học |

Nếu có phân tích R riêng:

| Thành phần | Giá trị ví dụ |
| --- | --- |
| **R** | 4.4.2 |
| **renv** | 1.0.11 |
| **dplyr** | 1.1.4 |
| **ggplot2** | 3.5.1 |
| **readr** | 2.1.5 |
| **broom** | 1.0.7 |

Các version này là **snapshot giả định cho bài học**, không phải gợi ý rằng mọi máy nên cài đúng các version này hoặc chúng đã được kiểm thử cùng nhau ở đây. Trong dự án thật, ghi từ môi trường đã chạy thành công và khóa đúng graph dependency.

## 27. Quy trình dựng lại Python project trên máy khác

Giả sử repository có pyproject.toml, uv.lock và source code:

~~~bash
git clone <repository-url>
cd booking-analysis
uv sync --locked
uv run python src/analysis.py --config config/analysis.yaml
~~~

Trên Windows PowerShell cũng có thể dùng cùng các lệnh uv nếu công cụ đã được cài trong PATH. Người nhận cần:

1. Dùng đúng repository revision.
2. Cài đúng Python runtime tương thích với project.
3. Chạy đồng bộ theo lockfile, không tự cập nhật dependency.
4. Cấp quyền truy cập data source theo policy.
5. Cung cấp cấu hình không chứa secrets trong repository.
6. Chạy entry point đã ghi.
7. Đối chiếu output checks và run manifest.

Nếu uv sync báo lockfile không khớp, không bỏ cờ locked để “cho chạy được” rồi gọi đó là tái lập. Hãy xác định vì sao file lock khác với khai báo hoặc platform hiện tại.

## 28. Quy trình khôi phục bằng venv và requirements

Với một dự án pip đơn giản:

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --require-hashes -r requirements.lock
python -m pip check
python src/analysis.py --config config/analysis.yaml
~~~

Trên Linux/macOS:

~~~bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r requirements.lock
python -m pip check
python src/analysis.py --config config/analysis.yaml
~~~

Chỉ dùng lệnh hash-check nếu requirements file đã được tạo đúng định dạng và có hash cho các artifact. Nếu dự án dùng pip-tools, commit cả input dependency declaration và output đã compile theo quy trình nhóm.

## 29. Quy trình khôi phục R project

Một project R có thể được khôi phục theo các bước:

~~~r
install.packages("renv")
renv::restore()
renv::status()
sessionInfo()
source("r/analysis.R")
~~~

Trước khi chạy, cài đúng phiên bản R và system libraries cần thiết. Nếu package được lấy từ Git hoặc nguồn riêng, lockfile cần ghi source/reference đủ để lấy lại đúng artifact; repository đó cũng phải còn truy cập được.

Khi package thay đổi có chủ đích:

1. Cập nhật dependency trong project library.
2. Kiểm tra renv::status().
3. Tạo snapshot mới bằng renv::snapshot().
4. Review diff trong renv.lock.
5. Chạy lại analysis và validation.
6. Commit lockfile cùng source và ghi lý do thay đổi.

Không chạy snapshot chỉ để xóa cảnh báo mà chưa hiểu package nào vừa thay đổi.

## 30. Khi nào nên dùng container?

Container hữu ích khi project cần kiểm soát:

- OS userspace và system libraries.
- Runtime và package manager.
- Các binary/native dependencies.
- Lệnh entry point và cấu hình runtime.

Một Dockerfile đơn giản minh họa:

~~~dockerfile
FROM python:3.12.8-slim
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN pip install --no-cache-dir uv==0.5.11
RUN uv sync --locked --no-dev --no-install-project
COPY src/ ./src/
COPY config/ ./config/
CMD ["uv", "run", "python", "src/analysis.py", "--config", "config/analysis.yaml"]
~~~

Đây là ví dụ cấu trúc, không phải image đã build hoặc được security-scanned. Với quy trình cần tái lập nghiêm ngặt, pin **image digest** thay vì chỉ dựa vào tag có thể được cập nhật. Cũng cần ghi platform/architecture và cách quản lý data/secrets ngoài image.

Container không tự chứa dữ liệu, credential hay mọi phụ thuộc của host kernel/GPU. Không đưa secrets hoặc raw data nhạy cảm vào image layer; image có thể được lưu và chia sẻ lâu dài.

## 31. Tag image và digest khác nhau thế nào?

- **Tag** như một tên phiên bản giúp con người nhận biết image.
- **Digest** định danh nội dung image cụ thể theo hash.
- Tag có thể được cập nhật để trỏ tới image khác; digest ràng buộc tới nội dung cụ thể.

Một manifest có thể ghi cả hai:

~~~yaml
container:
  image: python:3.12.8-slim
  digest: sha256:example-digest-placeholder
  platform: linux/amd64
~~~

Digest placeholder trong ví dụ không phải digest hợp lệ. Trong production phải lấy digest từ registry và xác minh nguồn. Nếu image phụ thuộc package index hoặc tải file trong lúc build, cần khóa và kiểm tra những artifact đó nữa.

## 32. Package registry và nguồn cài đặt

Một dependency version giống nhau nhưng được lấy từ nguồn khác có thể là artifact khác. Ghi:

- Package registry hoặc repository nguồn.
- Package version và source reference.
- Git commit/tag khi cài từ Git.
- Wheel/source distribution và hash khi cần.
- Internal package index hoặc mirror.
- Quy trình xác minh chữ ký/hash nếu tổ chức yêu cầu.

Không cài package từ một URL ngẫu nhiên chỉ vì lỗi resolver. Nếu phải dùng package nội bộ, ghi tên/version/source theo chính sách và bảo đảm người nhận có quyền truy cập.

## 33. Ghi nhận thay đổi môi trường theo thời gian

Mỗi lần cập nhật dependency nên có changelog:

| Trường | Nội dung |
| --- | --- |
| **Change ID** | ENV-2026-014 |
| **Ngày** | Ngày thực sự cập nhật |
| **Lý do** | Bug fix, security patch, API migration |
| **Direct dependency** | Package thay đổi trực tiếp |
| **Transitive changes** | Lockfile diff |
| **Runtime/OS** | Có thay đổi hay không |
| **Validation** | Tests, metric reconciliation, output diff |
| **Reviewer** | Người phê duyệt thay đổi |
| **Decision** | Chấp nhận, rollback hoặc cần điều tra |

Không cập nhật package giữa một báo cáo và lần tái chạy mà không tạo environment version mới. Nếu phải vá bảo mật khẩn cấp, ghi nhận thay đổi và đánh giá tác động trước khi dùng kết quả mới thay cho kết quả cũ.

## 34. Dependency update policy

Một policy đơn giản có thể gồm:

1. **Patch updates:** kiểm tra định kỳ, chạy smoke tests và data reconciliation.
2. **Minor updates:** review release notes/API changes, update lockfile, chạy regression tests.
3. **Major updates:** tạo nhánh migration, so sánh output và đánh giá breaking changes.
4. **Security fixes:** ưu tiên xử lý theo severity, nhưng vẫn lưu version mới và test.
5. **Unmaintained packages:** tìm phương án thay thế có review, không âm thầm đổi implementation.
6. **Reproducibility release:** giữ lockfile của báo cáo đã phát hành để có thể tái dựng bản cũ.

Không nên giữ dependency dễ tổn thương vô thời hạn chỉ vì muốn môi trường “không đổi”. Mục tiêu là **có thể dựng lại từng phiên bản phân tích**, đồng thời có quy trình nâng cấp an toàn.

## 35. Git và các file nên commit

Ví dụ cấu trúc:

~~~text
booking-analysis/
  .gitignore
  pyproject.toml
  uv.lock
  renv.lock
  config/
    analysis.yaml
  src/
    analysis.py
  r/
    analysis.R
  tests/
    test_metrics.py
  artifacts/
    README.md
  reports/
    README.md
~~~

Các file nên được quản lý:

- Source code, configuration không bí mật, lockfile.
- Schema/data dictionary, data manifest, expected checks.
- Test scripts, run instructions, changelog.
- Output tổng hợp đã được phép lưu.

Thường không commit:

- Thư mục virtual environment.
- Cache package, build artifacts tạm.
- Credential, private key, token.
- Raw data nhạy cảm hoặc file lớn không được phép.
- Output không có nguồn gốc hoặc không biết được tạo từ run nào.

File ignore phải phản ánh policy dự án. Đừng bỏ qua lockfile chỉ vì nó dài; lockfile là một phần quan trọng của khả năng khôi phục.

## 36. Kiểm tra diff trước khi commit

Trước khi chốt thay đổi dependency:

- Xem package nào thêm, xóa hoặc đổi version.
- Kiểm tra Python/R runtime constraint.
- Tìm package native có thể cần system dependency mới.
- Kiểm tra source registry, Git reference và hashes.
- Chạy tests và so sánh metric outputs.
- Ghi rõ output nào thay đổi và vì sao.
- Yêu cầu review khi thay đổi có thể ảnh hưởng quyết định kinh doanh.

Một lockfile thay đổi hàng trăm dòng không nhất thiết sai, nhưng phải hiểu **dependency nào kéo theo thay đổi đó**. Nếu một package nhỏ làm NumPy, SciPy hoặc runtime đổi lớn, cần xem resolver path và compatibility.

## 37. Một lệnh chạy chuẩn cho toàn bộ phân tích

Mỗi project nên có một entry point dễ tìm:

~~~bash
uv run python src/analysis.py --config config/analysis.yaml --output-dir artifacts
~~~

Entry point nên:

1. Kiểm tra runtime/config cần thiết.
2. Kiểm tra input snapshot/schema.
3. Chạy validation trước khi phân tích.
4. Tính metric và uncertainty.
5. Xuất kết quả có version/metadata.
6. Ghi run manifest và log.
7. Trả exit code khác 0 khi validation quan trọng thất bại.

Người nhận không nên phải đoán thứ tự mở notebook hoặc chạy từng cell thủ công để tạo kết quả cuối.

## 38. Tạo Python environment manifest tự động

Thay vì chép phiên bản bằng tay, có thể tạo JSON từ chính process:

~~~python
import json
import os
import platform
import sys
from datetime import datetime, timezone
from importlib.metadata import distributions

os.makedirs("artifacts", exist_ok=True)

packages = sorted(
    [
        {
            "name": dist.metadata.get("Name", ""),
            "version": dist.version,
        }
        for dist in distributions()
    ],
    key=lambda item: item["name"].lower(),
)

manifest = {
    "captured_at_utc": datetime.now(timezone.utc).isoformat(),
    "python": sys.version,
    "executable": sys.executable,
    "implementation": platform.python_implementation(),
    "os": platform.platform(),
    "architecture": platform.machine(),
    "processor": platform.processor(),
    "timezone": os.environ.get("TZ", "not-explicitly-set"),
    "locale": {
        "LC_ALL": os.environ.get("LC_ALL"),
        "LANG": os.environ.get("LANG"),
    },
    "packages": packages,
}

with open(
    "artifacts/environment-python.json",
    "w",
    encoding="utf-8",
) as handle:
    json.dump(manifest, handle, indent=2, ensure_ascii=False)
~~~

Manifest này ghi package distributions đã cài trong environment hiện tại. Nó có thể bao gồm package không được project dùng và chưa nhất thiết thể hiện nguồn artifact, hashes, system libraries hoặc package đang được load từ đâu. Vì vậy nên lưu **cả lockfile và manifest runtime**.

Không đưa toàn bộ environment variables vào manifest: chúng có thể chứa secrets. Chỉ ghi các biến cấu hình không nhạy cảm đã được cho phép.

## 39. Ghi session manifest trong R

~~~r
dir.create("artifacts", showWarnings = FALSE, recursive = TRUE)

writeLines(
  capture.output(sessionInfo()),
  "artifacts/session-info.txt"
)

writeLines(
  capture.output(renv::status()),
  "artifacts/renv-status.txt"
)

writeLines(
  capture.output(Sys.info()),
  "artifacts/system-info.txt"
)
~~~

Với dự án R, commit renv.lock và lưu session info của run. Nếu cần biết package nào thực sự được load, sessionInfo() cung cấp thêm thông tin so với một danh sách package được khai báo nhưng chưa chắc đã được sử dụng.

## 40. Kiểm soát seed và tham số trong một entry point

Một script nên nhận tham số từ config thay vì rải các con số cố định trong nhiều cell:

~~~python
import argparse
import yaml

parser = argparse.ArgumentParser()
parser.add_argument("--config", required=True)
parser.add_argument("--output-dir", required=True)
args = parser.parse_args()

with open(args.config, encoding="utf-8") as handle:
    config = yaml.safe_load(handle)

required = [
    "metric_version",
    "data_snapshot",
    "window_days",
    "random_seed",
    "timezone",
]
missing = [key for key in required if key not in config]
if missing:
    raise ValueError(f"Missing config keys: {missing}")

print({
    "metric_version": config["metric_version"],
    "data_snapshot": config["data_snapshot"],
    "window_days": config["window_days"],
    "random_seed": config["random_seed"],
    "timezone": config["timezone"],
})
~~~

Ví dụ chỉ minh họa việc đọc config; pipeline thật phải xác thực kiểu dữ liệu, giá trị hợp lệ, schema và quyền truy cập. Tránh log những trường có thể tiết lộ thông tin nhạy cảm.

## 41. Validation checks trước khi chấp nhận output

Không chỉ kiểm tra script kết thúc với exit code 0. Cần có expected checks:

| Nhóm | Check ví dụ | Điều kiện |
| --- | --- | --- |
| **Input** | Snapshot tồn tại, schema đúng | Nếu fail thì dừng |
| **Identity** | Một assignment/user theo policy | Không có duplicate/crossover chưa xử lý |
| **Counts** | Tổng arm khớp source control | Sai lệch phải điều tra |
| **Metric** | Numerator không vượt denominator | Invariant đúng |
| **Statistics** | SE/CI hữu hạn và đúng method | Không NaN/Inf ngoài dự kiến |
| **Economics** | CM/cost đúng đơn vị | Không trộn GMV với contribution |
| **Output** | File có schema và run ID | Không ghi đè nhầm artifact |
| **Environment** | Runtime và lockfile đúng | Không tự update dependency |

Một output có thể khác vài chữ số cuối do floating-point. Khi đó dùng tolerance đã định nghĩa; không dùng tolerance để bỏ qua thay đổi lớn hoặc thay đổi business conclusion.

## 42. Golden output và regression test

Với một bộ dữ liệu tổng hợp nhỏ, có thể lưu **golden output** đã được review để kiểm tra thay đổi code:

~~~python
from math import isclose

def conversion_rate(confirmed, assigned):
    if assigned <= 0:
        raise ValueError("assigned must be positive")
    if not 0 <= confirmed <= assigned:
        raise ValueError("invalid counts")
    return confirmed/assigned

def effect_pp(control, treatment):
    return 100*(treatment-control)

assert isclose(conversion_rate(1600, 8000), .20)
assert isclose(conversion_rate(1720, 8000), .215)
assert isclose(
    effect_pp(.20, .215),
    1.5,
    rel_tol=0,
    abs_tol=1e-12,
)
~~~

Golden output cần có **owner, version, nguồn và lý do chọn**. Nếu logic hoặc metric contract thay đổi hợp lệ, cập nhật expected output sau review, không sửa test chỉ để che regression.

## 43. CI kiểm tra môi trường và phân tích

Một pipeline Continuous Integration có thể:

1. Checkout source revision.
2. Cài runtime đúng version.
3. Khôi phục dependencies theo lockfile ở chế độ frozen/locked.
4. Kiểm tra dependency consistency.
5. Chạy lint/type/schema tests phù hợp.
6. Chạy unit tests trên synthetic fixtures.
7. Chạy smoke test pipeline với dataset fixture được phép.
8. So sánh metric outputs với tolerance.
9. Kiểm tra manifest được tạo và không có secrets.
10. Lưu logs/artifacts theo run ID.

CI không nhất thiết được phép truy cập production data. Dùng fixture tổng hợp hoặc dataset đã được phê duyệt. Kiểm tra integration với nguồn thật cần quyền và môi trường riêng.

## 44. Phân biệt build reproducibility với analysis reproducibility

| Khía cạnh | Build reproducibility | Analysis reproducibility |
| --- | --- | --- |
| Mục tiêu | Tạo được cùng môi trường/artifact | Tạo lại được kết quả phân tích |
| Đầu vào chính | Source, runtime, dependencies, OS/image | Code, data, environment, parameters |
| Kiểm tra | Lockfile, image digest, build output | Counts, metrics, CI, figures, report |
| Có thể PASS nhưng phân tích sai? | Có | Có |
| Có cần data snapshot? | Không phải lúc nào | Thường có |
| Có cần kiểm tra thống kê? | Không nhất thiết | Có, nếu kết quả thống kê |

Build giống nhau không đảm bảo dữ liệu hoặc phân tích đúng. Analysis chạy lại ra cùng số cũng không chứng minh causal design đúng. Cần báo **trạng thái từng lớp** thay vì một nhãn PASS chung.

## 45. Chẩn đoán khi hai máy cho kết quả khác

Điều tra theo thứ tự để khoanh vùng:

1. **Code revision:** hai máy có cùng commit và file config không?
2. **Data snapshot:** dataset ID, checksum, as-of, schema có giống nhau không?
3. **Runtime:** Python/R version, architecture và executable có giống không?
4. **Dependencies:** lockfile, package graph, nguồn artifact có khớp không?
5. **System:** BLAS/GPU/driver/native libraries có khác không?
6. **Configuration:** seed, timezone, locale, thread count và environment variables?
7. **Execution:** notebook cell order, working directory, cache, parallel scheduling?
8. **Output:** khác ở raw counts, intermediate metrics, model fit hay chỉ format?

So sánh từ **đầu vào đến từng bước trung gian**, không chỉ so con số cuối. Nếu counts khác, đừng bắt đầu bằng cách đổi tolerance cho confidence interval.

## 46. Bảng lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| ImportError/ModuleNotFoundError | Nhầm interpreter hoặc thiếu package | sys.executable, pip path, lockfile |
| Package version khác | Cài không theo lock | Package inventory và resolver diff |
| Package native không cài được | OS/architecture/compiler/system libs | Platform, wheel/source build logs |
| Notebook chạy ở máy tác giả, fail ở máy khác | Hidden state, path hoặc kernel khác | Restart kernel, run all, working directory |
| Tỷ lệ thay đổi đáng kể | Data snapshot, filter hoặc denominator đổi | Counts, query version, metric contract |
| Chỉ khác chữ số cuối | Floating-point order/tolerance | Numeric precision, parallelism |
| Timestamp lệch một ngày | Timezone/naive datetime | UTC-aware timestamps và TZ |
| Kết quả bootstrap khác | Seed/RNG/library/parallel | RNG algorithm, worker seed, package version |
| R package load sai | Library path khác, renv chưa restore | .libPaths(), renv::status() |
| Output file không thấy | Working directory hoặc output path | Absolute/relative path, run log |
| Resolver báo conflict | Direct ranges không tương thích | Lockfile diff, dependency tree |
| Chạy được nhưng kết quả khác sau update | API/algorithm/numeric change | Release notes, regression tests |

Không sửa môi trường bằng cách cài thêm package ngẫu nhiên cho đến khi hết lỗi. Ghi lại thay đổi và cập nhật lockfile có review.

## 47. Phân tích một môi trường khác nhau nhưng output vẫn tương đương

Không phải mọi thay đổi môi trường đều làm kết quả sai:

- Khác OS nhưng cùng data, logic và numeric tolerance có thể cho kết quả tương đương.
- Khác patch version có thể không làm đổi output của một phép tính đơn giản.
- Khác font có thể chỉ đổi hình thức biểu đồ.
- Khác BLAS hoặc thread count có thể tạo sai khác số học nhỏ.

Nhưng không được mặc định “không sao”. Phải có **validation evidence** cho phần được xem là tương đương:

| Output | Cách so sánh |
| --- | --- |
| Counts/IDs/categories | Exact match |
| Metric rates | Numeric tolerance có lý do |
| Confidence intervals | Cùng estimator/method, tolerance đã đặt |
| Figures | Kiểm tra data mapping, axis, labels; không chỉ pixel |
| Model coefficients | Tolerance, convergence diagnostics và predictive checks |
| Business recommendation | Kiểm tra conclusion/gate có đổi không |

Nếu môi trường mới tạo kết quả gần giống nhưng thay đổi quyết định, cần review dù sai khác số nhỏ.

## 48. Bảo mật và nguồn cung dependency

Môi trường tái lập cũng phải an toàn:

- Không đưa token/password vào source, notebook, lockfile, image hoặc manifest.
- Cài package từ registry/repository được phê duyệt.
- Xác minh package name để tránh typosquatting.
- Review package mới, maintainer, source và license theo policy.
- Quét vulnerability theo quy trình tổ chức.
- Ghi artifact hash/signature khi yêu cầu.
- Không tự động chạy script cài đặt không rõ nguồn.
- Không đưa raw data/credentials vào CI logs.

Nếu package cũ cần giữ để tái hiện báo cáo, dùng môi trường cô lập và kiểm soát quyền truy cập; không để môi trường đó tự do truy cập secrets hoặc hệ thống production.

## 49. Ví dụ end-to-end: tái lập phân tích booking confirmation

Một nhóm Data phân tích thử nghiệm nhắc xác nhận booking. Mục tiêu là để một analyst khác có thể:

1. Checkout đúng source revision.
2. Dựng đúng Python environment từ lockfile.
3. Đọc đúng dataset snapshot được cấp quyền.
4. Chạy đúng config và seed.
5. Tính lại conversion, effect và khoảng bất định.
6. Kiểm tra output với expected results.
7. Tạo run manifest cho lần chạy mới.

### 49.1. Dữ liệu tổng hợp

| Chỉ số | Control C | Treatment T |
| --- | ---: | ---: |
| Assigned eligible users | **8.000** | **8.000** |
| Confirmed users D7 | **1.600** | **1.720** |
| Not confirmed D7 | **6.400** | **6.280** |
| Confirmed conversion | **20,0%** | **21,5%** |

Các số trên là aggregate toy data, không chứa thông tin người dùng. Trong một project thật, analyst phải lấy snapshot theo quyền và ghi source/version.

### 49.2. Environment record minh họa

| Thành phần | Giá trị giả định |
| --- | --- |
| Source revision | analysis-demo-v1 |
| Python | 3.12.8 |
| OS | Ubuntu 24.04 x86_64 |
| Package manager | uv |
| pandas | 2.2.3 |
| NumPy | 2.1.3 |
| SciPy | 1.14.1 |
| Timezone | Asia/Ho_Chi_Minh |
| Locale | C.UTF-8 |
| Random seed | 20261215 |
| Threads | 1 |
| Data snapshot | booking-ab-synthetic-v1 |
| Metric contract | confirmed-user-rate-d7/v1 |

Đây là record giả định, không phải một lần chạy đã được xác minh. Người học cần hiểu mỗi giá trị phải được lấy từ đúng runtime/data/config khi chạy thật.

### 49.3. Kết quả cần tái lập

\[
\widehat p_C=1600/8000=20{,}0\%,
\qquad
\widehat p_T=1720/8000=21{,}5\%.
\]

\[
\boxed{\widehat\Delta=+1{,}5\ \mathrm{pp}.}
\]

Với Wald 95% CI và giả định user độc lập:

\[
\boxed{CI_{95\%}\approx[+0{,}2435;\ +2{,}7565]\ \mathrm{pp}.}
\]

Đây là kết quả thống kê minh họa. Khi dựng lại môi trường, phải tái tạo **cùng estimator, cùng data snapshot và cùng config** mới có thể so sánh kết quả.

### 49.4. Economics cần nằm trong config riêng

Giả định CM là **120.000 VNĐ** trên mỗi incremental confirmed user; treatment cost là **800 VNĐ trên mỗi eligible user**; rollout scenario có **30.000 eligible users**:

\[
\Delta_{\mathrm{BE}}=800/120000
=0{,}0066667=+0{,}6667\ \mathrm{pp}.
\]

\[
Net_{\mathrm{point}}
=30000(0{,}015\times120000-800)
=\boxed{+30\ \text{triệu VNĐ}}.
\]

Khoảng net chuyển đổi từ effect CI xấp xỉ **[−15,23; +75,23] triệu VNĐ**, giả định N, CM và cost cố định. Không coi đây là full profit forecast.

## 50. Một quy trình run có thể tái lập

| Bước | Thực hiện | Artifact cần lưu |
| --- | --- | --- |
| **1. Source** | Checkout revision đã chốt | Commit/revision |
| **2. Runtime** | Dùng Python/R version được yêu cầu | Runtime manifest |
| **3. Environment** | Restore theo lockfile | Lockfile + install log |
| **4. Data** | Lấy snapshot được cấp quyền | Dataset ID/as-of/checksum |
| **5. Config** | Đọc file config có version | Config hash |
| **6. Validate** | Schema, counts, identity, maturity | QA report |
| **7. Analyze** | Chạy entry point chuẩn | Analysis log |
| **8. Verify** | So metrics với expected checks | Validation result |
| **9. Publish** | Lưu output và run manifest | Artifact IDs/run ID |

Một lần chạy chỉ được đánh dấu **REPRODUCED** khi các điều kiện quan trọng đều được kiểm tra. Nếu source data không được phép chia sẻ cho reviewer, cung cấp quy trình truy cập được cấp quyền và aggregate checks phù hợp.

## 51. Các kết quả cần so sánh khi tái chạy

Không chỉ so ảnh biểu đồ. Dùng bảng đối chiếu:

| Lớp | Lần chạy gốc | Lần chạy mới | Điều kiện |
| --- | --- | --- | --- |
| Source revision | analysis-demo-v1 | analysis-demo-v1 | Exact match |
| Data snapshot | booking-ab-synthetic-v1 | booking-ab-synthetic-v1 | Exact match |
| Runtime | Python 3.12.8 | Python 3.12.8 | Exact match |
| Lockfile | uv.lock hash A | uv.lock hash A | Exact match |
| Config | config hash A | config hash A | Exact match |
| Arm counts | 8.000/8.000 | 8.000/8.000 | Exact match |
| Conversion | 20,0%/21,5% | 20,0%/21,5% | Exact match |
| Effect | +1,5 pp | +1,5 pp | Exact hoặc tolerance |
| CI | [+0,2435;+2,7565] pp | Same method/output | Tolerance đã định |
| Decision gate | Lower CI chưa vượt hurdle | Cùng trạng thái | Logic match |

Nếu code revision, data snapshot, runtime, lockfile hoặc config khác, hai lần chạy không còn là phép tái lập **cùng đầu vào**. Có thể vẫn là một phân tích tương đương, nhưng phải ghi lý do và evidence.

## 52. Phân biệt thay đổi môi trường với thay đổi dữ liệu

Khi output thay đổi, dùng ma trận:

| Code | Data | Environment | Diễn giải |
| --- | --- | --- | --- |
| Same | Same | Same | Tìm hidden state, randomness, parallelism hoặc lỗi nondeterministic |
| Same | Different | Same | Kiểm tra snapshot, late events, schema và source |
| Same | Same | Different | Kiểm tra dependency/runtime/system drift |
| Different | Same | Same | Review logic/code change và regression |
| Different | Different | Different | Không thể quy nguyên nhân cho một yếu tố nếu không cô lập |

Thay đổi một lớp mỗi lần khi điều tra có thể giúp tìm nguyên nhân. Tuy nhiên, nếu nhiều lớp đã đổi trong một release, cần lưu toàn bộ diff và tránh tuyên bố dependency mới là nguyên nhân duy nhất.

## 53. Bài tập độc lập: một analyst khác cần tái chạy phân tích E/F

Một nhóm đo lường một quy trình nhắc lịch trả xe. Bộ dữ liệu tổng hợp độc lập:

| Metric | Control E | Treatment F |
| --- | ---: | ---: |
| **Assigned eligible users** | **5.000** | **5.000** |
| **Confirmed/recompleted users D7** | **700** | **760** |
| **Not completed D7** | **4.300** | **4.240** |
| **Users exposed to reminder** | — | **4.400** |
| **Support users D7** | **150** | **180** |
| **Cancellation users D30** | **40** | **48** |

Giả định:

- Đơn vị phân bổ là canonical eligible user; randomization 1:1, không crossover/interference trong toy.
- Primary metric là có ít nhất một confirmed return-completion D7 trên assigned users; ITT.
- D7/D30 đã mature, source COMPLETE trong bộ bài tập chuẩn.
- Contribution margin là **100.000 VNĐ** cho mỗi incremental completion.
- Treatment cost là **600 VNĐ cho mỗi eligible treated user**, kể cả người không hoàn tất.
- Rollout scenario là **25.000 eligible users** tương tự.
- Dùng Wald two-sided 95% CI và giả định independent users để thực hành.
- Chưa tính fixed costs, cancellation economics, supply/capacity hoặc long-term retention.

### 53.1. Câu hỏi tự giải

1. Tính conversion E/F, effect tuyệt đối theo pp và uplift tương đối.
2. Tính SE và Wald 95% CI cho effect F−E.
3. Tính economic hurdle từ contribution margin và treatment cost.
4. Với 25.000 users, tính incremental completions, gross contribution, cost và net point.
5. Truyền cận CI qua hàm net với economics cố định; net range có thể âm không?
6. Tính exposure rate, support rate và cancellation rate của từng arm.
7. Viết một environment manifest cần có cho analyst nhận lại project.
8. Nêu ít nhất sáu yếu tố ngoài package versions cần ghi.
9. Nếu analyst thứ hai có cùng code/data nhưng Python version và NumPy version khác, cần làm gì trước khi kết luận package gây sai khác?
10. Nếu output chỉ khác chữ số cuối, cần kiểm tra gì và dùng tolerance thế nào?
11. Nếu notebook chỉ chạy khi mở từ thư mục Desktop của tác giả, cách sửa ra sao?
12. Nếu lockfile không khôi phục được trên ARM64, có thể tuyên bố môi trường đã tái lập hoàn toàn không?
13. Viết lệnh/chuỗi bước để khôi phục Python environment từ project.
14. Nêu khác biệt giữa package lockfile và data snapshot.
15. Viết một câu báo cáo phân biệt **REPRODUCED**, **ENVIRONMENT_DIFFERENT** và **NOT_VERIFIED**.

### 53.2. Bài tập điều tra environment drift

Giả sử hai lần chạy có metadata:

| Thành phần | Run A | Run B |
| --- | --- | --- |
| Source revision | analysis-v1 | analysis-v1 |
| Data snapshot | booking-return-v1 | booking-return-v1 |
| Python | 3.12.8 | 3.12.8 |
| NumPy | 2.1.3 | 2.2.0 |
| SciPy | 1.14.1 | 1.15.0 |
| pandas | 2.2.3 | 2.2.3 |
| OS/architecture | Ubuntu 24.04 x86_64 | Ubuntu 24.04 x86_64 |
| Random seed | 20261215 | 20261215 |
| Thread count | 1 | 1 |
| Config | config-v1 | config-v1 |

Reviewer thấy effect giống nhau nhưng cận CI khác ở chữ số thứ sáu. Hãy nêu:

- Hai lần chạy có dùng **cùng lockfile** không?
- Có cần kiểm tra transitive dependencies và native libraries không?
- Sai khác có nằm trong tolerance đã định trước không?
- Có thay đổi conclusion/decision gate không?
- Cần tạo manifest/version mới nào trước khi chấp nhận run B?

Không giả định chỉ NumPy/SciPy là nguyên nhân vì chưa có bằng chứng cô lập. Metadata cho thấy dependency drift; việc xác định tác động cần test có kiểm soát.

## 54. Đáp án bài tập E/F: tính toán

### 54.1. Tỷ lệ và effect

\[
\widehat p_E=700/5000=0{,}14=14{,}0\%,
\]

\[
\widehat p_F=760/5000=0{,}152=15{,}2\%.
\]

\[
\boxed{\widehat\Delta_{F-E}=+0{,}012=+1{,}2\ \mathrm{pp}.}
\]

Relative uplift:

\[
\frac{0{,}012}{0{,}14}
\approx\boxed{+8{,}5714\%\ \text{tương đối}}.
\]

### 54.2. SE và CI

\[
\widehat{SE}=
\sqrt{
\frac{0{,}14(0{,}86)}{5000}
+
\frac{0{,}152(0{,}848)}{5000}
}
\approx0{,}00706110.
\]

\[
CI_{95\%}\approx0{,}012\pm1{,}96(0{,}00706110)
=[-0{,}00183977;\ +0{,}02583977].
\]

\[
\boxed{CI_{95\%}\approx[-0{,}1840;\ +2{,}5840]\ \mathrm{pp}.}
\]

Khoảng chứa 0; chưa thể khẳng định effect dương với xấp xỉ này. Điều đó cũng không chứng minh không có lợi ích vì khoảng vẫn chứa effect dương đáng kể.

### 54.3. Hurdle và net

\[
\boxed{\Delta_{\mathrm{BE}}=600/100000=0{,}006=+0{,}6\ \mathrm{pp}.}
\]

\[
Incremental=25000(0{,}012)=\boxed{300}.
\]

\[
Gross=300(100000)=\boxed{30\ \text{triệu VNĐ}}.
\]

\[
Cost=25000(600)=\boxed{15\ \text{triệu VNĐ}}.
\]

\[
\boxed{Net_{\mathrm{point}}=+15\ \text{triệu VNĐ}.}
\]

Khoảng net khi giữ economics cố định:

\[
Net(\Delta)=25000(100000\Delta-600),
\]

\[
\boxed{Net_{\mathrm{CI\ transformed}}
\approx[-19{,}60;\ +49{,}60]\ \text{triệu VNĐ}.}
\]

Point effect +1,2 pp vượt hurdle +0,6 pp nhưng cận dưới CI thấp hơn hurdle và còn âm. Không thể tuyên bố chắc chắn có net dương.

### 54.4. Fidelity và guardrails

Exposure F:

\[
4400/5000=\boxed{88\%}.
\]

Support:

\[
E=150/5000=3{,}0\%,\qquad
F=180/5000=3{,}6\%,
\]

chênh mô tả **+0,6 pp**.

Cancellation:

\[
E=40/5000=0{,}8\%,\qquad
F=48/5000=0{,}96\%,
\]

chênh mô tả **+0,16 pp**.

Các guardrail differences là số liệu mô tả; cần uncertainty, maturity và severity review trước khi kết luận harm.

## 55. Đáp án bài tập: môi trường và điều tra drift

### 55.1. Manifest tối thiểu

Người nhận cần:

- Source revision/commit.
- Dataset ID, snapshot/as-of, schema và checksum nếu phù hợp.
- Python/R runtime version và executable.
- OS/version, architecture và system dependencies quan trọng.
- Package manager và lockfile version/hash.
- Direct/transitive dependency graph hoặc lockfile.
- Locale, encoding, timezone.
- Random seed/RNG algorithm, thread/worker count.
- Config hash, metric version, parameters.
- Command, working directory, run timestamp và output IDs.

### 55.2. Điều tra Run A và Run B

Hai run có cùng code/data/config nhưng **khác dependency versions**; do đó chưa thể gọi là exact environment reproduction.

Quy trình:

1. Lấy lockfile của Run A và Run B, so sánh dependency graph đầy đủ.
2. Kiểm tra transitive packages, BLAS/LAPACK và system libraries.
3. Dựng lại Run A theo lockfile cũ và Run B theo lockfile mới trong môi trường cô lập.
4. Dùng cùng fixture, config, seed và command.
5. So sánh counts, rates, SE, CI và output theo tolerance đã định trước.
6. Xác minh kết luận/decision gate có thay đổi không.
7. Nếu sai khác được chấp nhận, ghi **numerically equivalent within tolerance**, không ghi exact match.
8. Nếu dependency update là có chủ đích, tạo environment version mới, review lockfile diff và lưu run manifest.

Sai khác ở chữ số thứ sáu có thể là floating-point hoặc implementation, nhưng **không tự động được chấp nhận**. Phải dựa vào tolerance và tác động lên quyết định.

### 55.3. Các câu hỏi tình huống khác

- **Notebook phụ thuộc Desktop:** chuyển path thành project-relative/configured paths, thêm entry point và chạy từ clean kernel.
- **Lockfile không khôi phục trên ARM64:** không tuyên bố full environment reproduced. Kiểm tra binary artifact, platform marker, source build và system libraries; tạo lock/build phù hợp nếu cần, sau đó validation.
- **Package lockfile khác data snapshot:** lockfile xác định dependencies; data snapshot xác định input data. Cần cả hai.
- **Chỉ khác chữ số cuối:** xác định output type, tolerance và numeric method; counts/IDs cần exact, floating-point estimate có thể dùng tolerance đã lý giải.

## 56. Mẫu câu báo cáo trạng thái tái lập

| Trạng thái | Cách ghi |
| --- | --- |
| **REPRODUCED** | “Source, data snapshot, runtime, lockfile và config khớp; output checks đạt theo tiêu chí đã định.” |
| **NUMERICALLY_EQUIVALENT** | “Environment khác ở thành phần đã nêu; các output nằm trong tolerance, conclusion không đổi.” |
| **ENVIRONMENT_DIFFERENT** | “Runtime/package/OS khác; chưa đủ cơ sở so sánh trực tiếp trước khi chạy validation.” |
| **DATA_DIFFERENT** | “Dataset snapshot hoặc as-of khác; kết quả là một run mới, không phải tái lập cùng input.” |
| **NOT_VERIFIED** | “Thiếu lockfile/manifest/snapshot hoặc không thể kiểm tra một dependency quan trọng.” |
| **FAILED** | “Không dựng/chạy được môi trường; nêu rõ lỗi và bước tái hiện.” |

Không dùng REPRODUCED chỉ vì script đã chạy hết. Phải xác định **mức tái lập và phạm vi đã xác minh**.

## 57. Python: kiểm tra bài tập độc lập

~~~python
from math import sqrt, isclose

n_e, y_e = 5000, 700
n_f, y_f = 5000, 760
p_e, p_f = y_e/n_e, y_f/n_f
delta = p_f-p_e
se = sqrt(
    p_e*(1-p_e)/n_e +
    p_f*(1-p_f)/n_f
)
low = delta-1.96*se
high = delta+1.96*se

N, cm, cost = 25_000, 100_000, 600
break_even = cost/cm
net = lambda effect: N*(cm*effect-cost)

assert isclose(p_e,.14)
assert isclose(p_f,.152)
assert isclose(delta,.012)
assert isclose(se,.007061104729431507)
assert isclose(low,-.0018397652696857704)
assert isclose(high,.025839765269685736)
assert isclose(break_even,.006)
assert isclose(N*delta,300)
assert isclose(net(delta),15_000_000)
assert isclose(net(low),-19_599_413.174214426)
assert isclose(net(high),49_599_413.17421434)

print({
    "rates":[p_e,p_f],
    "effect_pp":100*delta,
    "relative_uplift_percent":100*delta/p_e,
    "wald_95_ci_pp":[100*low,100*high],
    "break_even_pp":100*break_even,
    "point_net_vnd":net(delta),
    "ci_transformed_net_vnd":[net(low),net(high)],
    "exposure_rate":4400/5000,
})
~~~

Code này chỉ tái lập số học từ bảng toy. Không dùng nó để chứng minh environment đã dựng được trên máy mới hoặc dữ liệu nguồn hợp lệ.

## 58. Những lỗi thường gặp khi ghi nhận môi trường

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| **Chỉ ghi Python/R version** | Không biết package graph | Lockfile và package manifest |
| **Chỉ ghi direct dependencies** | Transitive dependencies thay đổi | Commit lockfile đã resolve |
| **Không ghi OS/architecture** | Native package có thể không tương thích | OS/version/machine metadata |
| **Dùng package latest** | Mỗi lần cài có thể khác | Pin/lock theo policy |
| **Viết lockfile bằng tay** | Graph không phản ánh resolver | Sinh bằng package manager |
| **Không commit lockfile** | Người nhận resolve lại dependency khác | Version control lockfile |
| **Cài package bằng pip khác interpreter** | Notebook và terminal dùng environment khác | Dùng interpreter-bound package command |
| **Không ghi R version** | renv restore có thể khác hoặc fail | Ghi runtime và system dependencies |
| **Coi sessionInfo là lockfile** | Thiếu graph/source resolution | Lưu cả session info và lockfile |
| **Coi pip freeze là toàn bộ môi trường** | Thiếu OS/native/system/config | Bổ sung manifest |
| **Không ghi data snapshot** | Code đúng nhưng input khác | Dataset ID/as-of/checksum |
| **Không ghi seed** | Simulation/bootstrap khác | Seed và RNG metadata |
| **Chỉ set một seed** | Package/process khác vẫn random | Set seed theo từng RNG/worker |
| **Bỏ qua timezone** | D7/D30 và timestamp lệch | UTC-aware time và timezone config |
| **Bỏ qua locale/encoding** | Parse/sort/format khác | Ghi locale và encoding |
| **Giả định parallel deterministic** | Sai khác khó giải thích | Thread/worker/backend metadata |
| **Notebook chạy theo cell order cũ** | Hidden state | Restart kernel và run all |
| **Hard-code path máy tác giả** | Người khác không tìm được file | Project root/config paths |
| **Đưa secrets vào manifest** | Lộ credentials | Chỉ ghi tên biến, dùng secret manager |
| **Cài package từ nguồn không rõ** | Supply-chain risk | Registry/repository được phê duyệt |
| **Coi container là đầy đủ** | Thiếu data, secrets, host/GPU dependencies | Image digest và external dependencies |
| **Dùng tag image mutable** | Build sau có thể khác | Digest và platform |
| **Không review lockfile diff** | Nhiều transitive packages đổi không rõ lý do | Dependency diff review |
| **Không test sau update** | Regression không được phát hiện | Smoke, unit, integration và output checks |
| **So mọi float bằng equality** | Fail do rounding hợp lý | Tolerance có căn cứ |
| **Dùng tolerance quá rộng** | Che regression thật | Tolerance theo metric/decision |
| **Chỉ so ảnh biểu đồ** | Không thấy sai numerator/denominator | So raw metrics và chart data |
| **Gọi chạy thành công là tái lập** | Không kiểm source/output | Manifest, lockfile và validation |
| **Sửa test để khớp output mới** | Che thay đổi chưa review | Điều tra, approve và version expected output |
| **Không ghi version sau restatement** | Mất lịch sử | Run ID, data as-of và revision log |

## 59. Checklist nghiệm thu môi trường tái lập

### 59.1. Source và dữ liệu

- [ ] Có source revision/commit xác định.
- [ ] Có dataset ID, snapshot/as-of và schema version.
- [ ] Có checksum/object version nếu phù hợp.
- [ ] Có metric contract và config version.
- [ ] Có access path hợp lệ, không commit raw data trái policy.

### 59.2. Runtime và dependency

- [ ] Python/R runtime version được ghi.
- [ ] Executable/interpreter/library path được xác nhận.
- [ ] OS/version và architecture được ghi.
- [ ] Package manager được ghi.
- [ ] Direct dependencies được khai báo có chủ đích.
- [ ] Transitive dependencies được khóa bằng lockfile hoặc cơ chế tương đương.
- [ ] Lockfile nằm trong version control.
- [ ] Nguồn registry/Git/artifact được ghi khi cần.
- [ ] Native/system libraries quan trọng được ghi.
- [ ] R package library và renv.lock được đồng bộ nếu dùng R.

### 59.3. Runtime behavior và config

- [ ] Locale, encoding và timezone rõ.
- [ ] Random seed/RNG algorithm được ghi.
- [ ] Thread/worker count và GPU/backend được ghi nếu có ảnh hưởng.
- [ ] Working directory và entry point xác định.
- [ ] Parameters/config được lưu cùng run.
- [ ] Secrets không nằm trong source, manifest hoặc logs.
- [ ] Notebook chạy từ clean kernel theo thứ tự.

### 59.4. Khôi phục và validation

- [ ] Có lệnh dựng môi trường từ lockfile.
- [ ] Có lệnh chạy pipeline chuẩn.
- [ ] Có smoke/unit/integration checks phù hợp.
- [ ] Có expected counts/metrics và tolerance.
- [ ] Có run manifest và environment capture.
- [ ] Output có run ID/version và được lưu đúng nơi.
- [ ] Người khác đã thử restore trong môi trường được hỗ trợ.
- [ ] Khác biệt OS/architecture được ghi và kiểm tra.
- [ ] Kết luận không thay đổi ngoài giới hạn đã phê duyệt.

### 59.5. Bảo trì

- [ ] Có policy cập nhật dependency.
- [ ] Có review lockfile diff và vulnerability.
- [ ] Có changelog/revision khi environment thay đổi.
- [ ] Có cách tái dựng môi trường cũ của báo cáo đã phát hành.
- [ ] Có owner xử lý lỗi restore và dependency drift.

## 60. Mẫu environment manifest có thể dùng lại

Đây là skeleton YAML để tùy chỉnh cho từng dự án:

~~~yaml
manifest_version: "1"
project:
  name: "analysis-project"
  source_revision: "replace-with-real-commit"
  analysis_entrypoint: "src/analysis.py"
  config_version: "analysis-config-v1"

runtime:
  language: "Python"
  version: "3.x.y"
  executable: "captured-from-running-process"
  os: "captured-os-version"
  architecture: "x86_64-or-arm64"
  locale: "C.UTF-8"
  timezone: "UTC"

dependencies:
  manager: "uv"
  declaration_file: "pyproject.toml"
  lockfile: "uv.lock"
  lockfile_sha256: "replace-with-real-hash"
  system_dependencies:
    - "record-required-native-library"

execution:
  command: "uv run python src/analysis.py"
  working_directory: "project-root"
  random_seed: 20261215
  thread_count: 1

data:
  dataset_id: "approved-snapshot-id"
  as_of: "2026-12-14T23:59:00Z"
  schema_version: "schema-v1"

validation:
  status: "NOT_RUN"
  checks:
    - "input-schema"
    - "metric-reconciliation"
    - "output-tolerance"

outputs:
  run_id: "generated-at-execution"
  artifacts_directory: "artifacts"
~~~

Không dùng nguyên văn placeholder như thể đó là metadata thật. Manifest phải được tạo hoặc xác minh từ lần chạy thực tế. Với dự án R, thay runtime/dependency block bằng thông tin R, renv và system libraries tương ứng; có thể ghi cả hai runtime nếu cùng project dùng cả Python và R.

## 61. Mẫu báo cáo bàn giao cho người tái chạy

Một bàn giao tốt trả lời ngắn gọn:

| Câu hỏi | Nội dung |
| --- | --- |
| **Chạy source nào?** | Repository, revision/commit |
| **Đọc dữ liệu nào?** | Dataset ID, snapshot/as-of, schema |
| **Dựng environment thế nào?** | Runtime version, package manager, lockfile, OS |
| **Chạy bằng lệnh gì?** | Entry point, config, working directory |
| **Randomness/config ra sao?** | Seed, RNG, thread count, parameters |
| **Kết quả mong đợi?** | Counts, metrics, CI, tolerance |
| **Đã kiểm gì?** | Restore status, tests, source/data validation |
| **Có giới hạn nào?** | Platform, native libraries, permissions, data access |
| **Artifact ở đâu?** | Run ID, logs, manifest, outputs |

Ví dụ câu bàn giao:

> “Để tái chạy báo cáo booking D7, checkout revision đã ghi trong manifest, cài Python theo runtime constraint, khôi phục dependencies từ uv.lock ở chế độ locked, lấy snapshot được cấp quyền theo dataset ID và data as-of, rồi chạy entry point với config đã version. Kiểm tra arm counts, conversion, effect/CI và tolerance trước khi sử dụng kết quả. Nếu máy khác OS/architecture hoặc lockfile không restore được, ghi ENVIRONMENT_DIFFERENT và điều tra trước khi so sánh.”

## 62. Kết luận: ghi môi trường là một phần của bằng chứng phân tích

Một phân tích có thể được tái chạy khi người khác có đủ:

\[
\boxed{
\text{Source}
+\text{Data snapshot}
+\text{Runtime}
+\text{Dependency lock}
+\text{Config}
+\text{Execution}
+\text{Validation}.
}
\]

Trong ví dụ booking, cùng code nhưng package, OS, timezone, seed hoặc data snapshot khác nhau có thể làm kết quả khác. Vì vậy, một báo cáo tốt lưu **lockfile và manifest runtime**, ghi rõ dữ liệu và tham số, cung cấp entry point và kiểm tra output theo tiêu chí đã định.

**Ghi nhớ:** **Đừng chỉ gửi code rồi nói “máy tôi chạy được”. Hãy ghi phiên bản runtime, dependency graph, hệ điều hành, cấu hình, dữ liệu và cách chạy; khóa môi trường bằng công cụ phù hợp; kiểm tra lại kết quả trên máy sạch; và nói rõ phần nào đã tái lập, phần nào chỉ tương đương hoặc chưa xác minh.** Khi đó người khác có thể tái chạy phân tích, tìm ra sai khác và tiếp tục công việc mà không phải đoán môi trường ban đầu.
