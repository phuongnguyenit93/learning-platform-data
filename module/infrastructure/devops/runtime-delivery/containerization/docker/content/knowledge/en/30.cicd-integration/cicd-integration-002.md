# Chạy kiểm thử trong giai đoạn dựng hoặc container tạm

Một pipeline CI/CD có thể **build image thành công nhưng ứng dụng vẫn lỗi**: mã nguồn biên dịch được nhưng kiểm thử đơn vị thất bại, image runtime thiếu dependency, service không mở đúng cổng hoặc container chỉ chạy trên máy lập trình nhờ một thư mục bind mount. Vì vậy, kiểm thử Docker không chỉ là chạy lệnh `docker build`, mà phải chứng minh **đúng mã nguồn, đúng artifact, đúng môi trường và đúng điều kiện phát hành**.

Có hai cách bổ trợ nhau:

1. **Kiểm thử ngay trong quá trình dựng** bằng một Dockerfile stage tên `test` có `RUN` chạy bộ kiểm thử. BuildKit dừng build nếu lệnh trả về exit code khác 0; image runtime chỉ được phát hành sau khi vượt qua cổng kiểm tra đã cấu hình.
2. **Kiểm thử bằng container tạm** từ source mount hoặc từ **image thực tế sẽ phát hành**, dùng `docker run --rm` hay `docker compose run --rm`. Cách này đánh giá hành vi khi container chạy, network, environment, healthcheck và quan hệ với các dịch vụ phụ thuộc.

Hai cách **không hoàn toàn thay thế nhau**. Test chạy lúc dựng thường thích hợp cho unit tests, compile/lint và kiểm thử tương đối độc lập môi trường. Container tạm thích hợp cho smoke tests, integration tests hoặc contract tests cần mạng và các service phụ trợ. Một pipeline tốt có thể dùng cả hai, kết hợp bảo mật secrets, cơ chế cache, exit code, logs, image digest và cleanup có kiểm soát.

Bài thuộc chương **Tích hợp CI/CD** của module Docker (`DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`), liên hệ Dockerfile, BuildKit/Buildx, Compose, images/layers, networking, volume, giới hạn tài nguyên, bảo mật chuỗi cung ứng và vận hành. Ví dụ thực hành dùng **Python chuẩn thư viện** để người học có thể tự kiểm chứng mà không phụ thuộc package registry riêng, database production hoặc credential thật.

> **Phạm vi an toàn:** Chỉ chạy các thao tác tạo image/container trong Docker Engine hoặc CI runner được phép. Không chạy thử nghiệm gây lỗi trên production hoặc container đang phục vụ người dùng. Không mount Docker socket, host devices, host root filesystem hoặc production secrets cho bài lab. Các lệnh dọn chỉ nhắm tới container/image/project **do chính bài lab tạo**, không sử dụng `docker system prune` hoặc `docker compose down -v`.

## 1. Kết quả học tập và câu hỏi quyết định

Sau bài học, bạn có thể:

1. Giải thích test trong **build stage** khác test trong **one-off container** ở dữ liệu đầu vào, thời điểm chạy, quyền truy cập và đầu ra.
2. Tạo Dockerfile multi-stage với `base → test → runtime`; thiết kế đúng dependency graph để **runtime build thực sự phụ thuộc vào test stage**.
3. Sử dụng `docker buildx build --target test`, `--target runtime`, `--progress=plain`, `--load` và hiểu khi nào BuildKit tái sử dụng cache.
4. Dùng `docker run --rm` và `docker compose run --rm -T` để chạy kiểm thử tạm, giữ exit status và dọn đúng phạm vi.
5. Thiết kế smoke/integration test có `depends_on: condition: service_healthy` hoặc cơ chế retry/bounded timeout thích hợp.
6. Đưa test vào pipeline sao cho **test thất bại không push/deploy artifact**, đồng thời không cho source từ pull request chưa tin cậy truy cập credentials của release.
7. Phân tích những giới hạn của test trong `RUN`: cache hit, mạng, thời gian, platform, non-determinism và rò secrets qua logs.
8. Xác định bằng chứng cho một build “đã kiểm thử”: source revision, test report, image ID/digest, container image ID, runtime health và policy phê duyệt.

## 2. Những loại kiểm thử nào nên chạy ở đâu?

| Loại kiểm thử | Đầu vào và phụ thuộc | Vị trí thường phù hợp | Bằng chứng cần giữ |
| --- | --- | --- | --- |
| Lint/static checks | Source/Dockerfile, linter đã pin | CI job hoặc `RUN` trong stage `lint` | Warnings/errors, version linter |
| Unit test | Hàm/lớp, mocked dependencies | `RUN` ở stage `test` hoặc `docker run --rm` | Exit code, test report, coverage |
| Compile/type checking | Compiler và dependency lockfile | Build stage trước runtime | Binary/JAR/artifact hash |
| Integration test | API + database/cache/queue thử nghiệm | One-off test container + Compose services | Logs từng service, test exit code |
| Contract/API test | Image/service với network endpoint | Container tạm hoặc isolated Compose project | Response schema/HTTP status |
| Smoke test image | **Chính image sắp phát hành** | `docker run --rm` hoặc Compose one-off | Image ID/digest + result |
| End-to-end test | Nhiều service, auth sandbox, browser | Test environment/CI runner cô lập | Screenshots/logs đã lọc secrets, test report |
| Security image scan | Image/SBOM và vulnerability database | CI policy gate sau build | Scanner version, policy và findings |
| Performance/load test | Workload đủ tài nguyên, dữ liệu mô phỏng | Môi trường riêng, không ép trực tiếp production | Baseline, p95/p99 và thresholds |

**Không phải cứ chạy mọi test trong Dockerfile là tốt.** Một test gọi API ngoài, đọc đồng hồ thực hay dùng database thay đổi có thể tạo **kết quả không tái lập**, khó kiểm soát cache và cần quyền mạng mà builder không nên có. Ngược lại, unit test độc lập mà mỗi CI job phải tạo cả stack database thường chậm và phức tạp không cần thiết.

### 2.1. Hai cổng kiểm tra chính trong pipeline

```mermaid
flowchart LR
    SRC["Source revision + lockfile"] --> TESTSTAGE["BuildKit test stage<br/>unit/lint/compile"]
    TESTSTAGE -->|PASS| RUNTIME["Build runtime image<br/>artifact tối thiểu"]
    TESTSTAGE -->|FAIL| STOP1["FAIL CI<br/>không publish"]
    RUNTIME --> TEMP["One-off container<br/>smoke/integration"]
    TEMP -->|FAIL| STOP2["FAIL CI<br/>không deploy"]
    TEMP -->|PASS| META["Scan/SBOM/provenance<br/>ghi digest"]
    META --> RELEASE["Publish/promote/deploy<br/>trusted branch"]
```

**Một cổng kiểm thử chỉ thực sự bảo vệ release khi nhánh phát hành phụ thuộc vào kết quả đó.** Nếu pipeline vẫn push dù lệnh test trả nonzero, hoặc production build không phụ thuộc test stage, thì có “bài test” nhưng **không có test gate**.

## 3. Phương án A — kiểm thử trong Dockerfile multi-stage

Dockerfile có thể chia thành những giai đoạn độc lập hoặc có quan hệ phụ thuộc:

- `base`: môi trường và source đầu vào.
- `test`: chạy các kiểm thử bắt buộc, trả nonzero nếu thất bại.
- `runtime`: image được dùng khi triển khai, không cần mang toàn bộ source tests và test tools.

```mermaid
flowchart TD
    BASE["FROM python:3.13-slim AS base<br/>COPY app.py + tests"] --> TEST["FROM base AS test<br/>RUN unittest → exit 0/1"]
    BASE --> OTHER["Những input runtime cần thiết"]
    TEST -->|COPY --from=test /test-passed| RUNTIME["runtime stage<br/>chỉ app.py + dấu kiểm tra nhỏ"]
    OTHER --> RUNTIME
    TEST -->|nonzero| FAILED["Build FAILED<br/>không có runtime image mới"]
```

### 3.1. Cách RUN biến kiểm thử thành build gate

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim AS test
WORKDIR /src
COPY app.py .
COPY tests/ ./tests/

# Nonzero exit khiến BuildKit dừng target này.
RUN python -m unittest discover -s tests -p "test_*.py" -v
```

Nếu một assertion thất bại, `python -m unittest` kết thúc nonzero → Dockerfile `RUN` thất bại → `docker buildx build --target test` không thành công. Phần xuất image ở **lần build đó** không diễn ra. Image/cache **đã tồn tại từ build trước** không bị xóa tự động; phải phân biệt artifact cũ và artifact mới khi đánh giá kết quả.

### 3.2. Bẫy: test stage không nằm trong dependency graph của runtime

Một mẫu Dockerfile **chưa đủ bảo vệ release**:

```dockerfile
# CHỈ MINH HỌA ANTI-PATTERN.
FROM python:3.13-slim AS base
WORKDIR /src
COPY app.py .

FROM base AS test
COPY tests/ ./tests/
RUN python -m unittest discover -s tests -p "test_*.py" -v

FROM base AS runtime
CMD ["python", "app.py"]
```

Nếu chạy `docker build --target runtime .`, BuildKit chỉ cần các stages **runtime phụ thuộc**. Stage `test` ở đây là một nhánh không có ai dùng, nên **có thể hoàn toàn bị bỏ qua**. Việc Dockerfile chứa `RUN unittest` **không chứng minh** image runtime đã chạy tests.

Có hai cách gate phổ biến:

1. **Gate tại CI workflow:** chạy riêng `build --target test` (phải thành công), sau đó mới chạy `build --target runtime`; đảm bảo pipeline fail-fast và không dùng `continue-on-error`.
2. **Gate bằng dependency graph:** runtime stage **phụ thuộc trực tiếp vào test stage**, ví dụ copy một file xác nhận chỉ được tạo sau khi tests PASS. Khi build runtime cần đầu ra đó, test stage phải được giải quyết trước.

**Không nhầm bản ghi PASS với chứng thực bảo mật.** Một marker file chỉ chứng minh đường đi Dockerfile được thực hiện theo cấu hình được tin cậy; nó không thay thế code review, test runner integrity, image signing hay provenance.

### 3.3. Chọn phương án theo nhu cầu

| Tiêu chí | CI chạy target `test` rồi target `runtime` | Runtime phụ thuộc `test` |
| --- | --- | --- |
| Test gate | Được đảm bảo bởi thứ tự/status CI jobs | Có trong Dockerfile build graph |
| Chạy trực tiếp `docker build --target runtime` | Có thể bỏ qua test nếu CI không kiểm soát | Phải giải dependency test trước |
| Dễ chia nhiều loại test | Dễ tách lint, unit, integration jobs | Dễ gate các test độc lập môi trường |
| Khi dùng BuildKit cache | Test stage có thể cache hit | Test stage có thể cache hit |
| Khi test cần database/service | CI orchestration/container tạm phù hợp hơn | `RUN` trong builder thường kém phù hợp |
| Runtime image tối giản | Dễ giữ tối giản | Có thể dùng marker nhỏ hoặc bind mount từ test stage, không copy test framework |

## 4. Bài lab tự chứa: một dịch vụ Python nhỏ và unit tests

Đây là **bài lab chuẩn dùng xuyên suốt các phần tiếp theo**. Tạo một thư mục mới, ví dụ `ci-container-tests-lab`, có cấu trúc:

```text
ci-container-tests-lab/
├── Dockerfile
├── app.py
├── tests/
│   └── test_app.py
└── compose.yaml       # Tạo thêm ở mục 8 khi thử integration
```

Không có file `requirements.txt` vì ví dụ chỉ dùng **Python standard library**. Để tránh build context rác, không đặt thư mục lab bên trong repository lớn nếu không cần.

### 4.1. app.py — HTTP service đơn giản với logic tách riêng

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit


def greeting(name: str) -> str:
    clean = name.strip()
    return f"Xin chào, {clean or 'bạn'}!"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)

        if url.path == "/health":
            status, body = 200, b"ok\n"
        elif url.path == "/":
            query = parse_qs(url.query)
            name = query.get("name", [""])[0]
            status = 200
            body = (greeting(name) + "\n").encode("utf-8")
        else:
            status, body = 404, b"not-found\n"

        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print("HTTP service listening on 8080", flush=True)
    server.serve_forever()
```

Tách `greeting()` khỏi server giúp unit tests xác minh logic mà không cần mở port, tạo HTTP client hoặc khởi động background process. `/health` dành cho smoke/integration test ở các phần sau.

### 4.2. tests/test_app.py — bài test độc lập mạng

```python
import unittest

from app import greeting


class GreetingTests(unittest.TestCase):
    def test_empty_name_uses_default(self):
        self.assertEqual(greeting(""), "Xin chào, bạn!")

    def test_whitespace_is_trimmed(self):
        self.assertEqual(greeting("  An  "), "Xin chào, An!")

    def test_unicode_name(self):
        self.assertEqual(greeting("Hà"), "Xin chào, Hà!")


if __name__ == "__main__":
    unittest.main()
```

Bộ test này không cần network, secrets, database và không ghi dữ liệu lâu dài. Nó phù hợp cả khi chạy trong BuildKit `RUN` và khi chạy bằng container tạm.

### 4.3. Dockerfile hoàn chỉnh: test là dependency của runtime

```dockerfile
# syntax=docker/dockerfile:1

FROM python:3.13-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /src
COPY app.py ./app.py
COPY tests/ ./tests/

FROM base AS test
RUN python -m unittest discover -s tests -p "test_*.py" -v \
    && printf 'passed\n' > /test-passed

FROM python:3.13-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY --from=base /src/app.py /app/app.py

# Runtime phụ thuộc test stage: marker chỉ có sau unit tests PASS.
# File nhỏ này là bằng chứng build graph, KHÔNG phải chứng thực mật mã.
COPY --from=test /test-passed /app/.unit-tests-passed

USER 10001:10001
EXPOSE 8080
CMD ["python", "/app/app.py"]
```

**Những điểm quan trọng:**

- Stage `base` chứa source và tests; stage `test` gọi unittest.
- Phép `&&` bảo đảm file `/test-passed` chỉ được ghi sau khi lệnh test trả exit code 0. Nếu test fail, step `RUN` fail và không có marker mới.
- Stage `runtime` sử dụng `COPY --from=test`, nên BuildKit phải giải dependency của `test` khi build runtime; đây là khác biệt cố ý với anti-pattern ở mục 3.
- Runtime **không copy thư mục `tests/`**, không cần development test runner ngoài Python chuẩn.
- Image runtime mang một marker công khai nhỏ `.unit-tests-passed`, không chứa secrets; nếu muốn bỏ hoàn toàn marker, có thể thiết kế build-graph binding bằng BuildKit bind mount từ stage test thay vì `COPY`.
- `USER 10001:10001` là minh họa non-root; HTTP cổng 8080 không đòi quyền bind cổng đặc quyền. Image production thật cần pin base digest và review quyền trên filesystem.

### 4.4. Build chỉ stage test

Trong thư mục lab:

```bash
docker context show
docker buildx ls

# Build đến stage test; lệnh RUN unittest phải PASS hoặc cache hit hợp lệ.
docker buildx build \
  --target test \
  --progress=plain \
  -t ci-test-demo:test \
  --load .
```

BuildKit sẽ in kết quả unittest khi step được thực thi. Kỳ vọng có **3 tests PASS**. Với selected builder không auto-load image, `--load` giúp bạn có tag `ci-test-demo:test` trong Docker Engine local; điều này **không cần thiết để `RUN unittest` chạy**, nhưng hữu ích nếu muốn kiểm tra image test stage như một artifact tạm. Tùy backend, image multi-platform có giới hạn với `--load`.

### 4.5. Build runtime: test gate trong Dockerfile vẫn được giữ

```bash
docker buildx build \
  --target runtime \
  --progress=plain \
  -t ci-test-demo:runtime \
  --load .

docker image inspect ci-test-demo:runtime --format '{{.Id}}'
docker run --rm --entrypoint cat ci-test-demo:runtime \
  /app/.unit-tests-passed
```

Kỳ vọng image có marker `passed`; image runtime chỉ chứa `app.py` và marker liên quan trong `/app`, **không có thư mục tests của bài lab**. Do stage `test` đã chạy ở build trước, BuildKit có thể báo `CACHED`; đó không phải chứng cứ pipeline “bỏ qua” test stage, mà là kết quả cache được dùng khi inputs khớp.

### 4.6. Cố ý làm test fail để thấy build gate hoạt động

Trên **bản sao lab** (không sửa mã nguồn production), đổi assertion trong `test_whitespace_is_trimmed` thành giá trị sai, ví dụ:

```python
# Chỉ sửa tạm một dòng trong tests/test_app.py của lab:
self.assertEqual(greeting("  An  "), "Sai cố ý")
```

Sau đó:

```bash
# Dự kiến command trả nonzero, không tạo image runtime mới.
docker buildx build \
  --target runtime \
  --progress=plain \
  -t ci-test-demo:runtime \
  --load .
```

Quan sát log có `AssertionError`, `FAILED` và build thất bại. **Không được suy image cũ đã biến mất**: nếu tag `ci-test-demo:runtime` đã có từ lần build PASS, Docker có thể vẫn giữ image cũ. Pipeline phải **dừng và không push/deploy** khi build command nonzero; không được tái sử dụng tag cũ như thể vừa kiểm thử thành công.

Khôi phục assertion đúng trước các lab tiếp theo. Vì file `tests/test_app.py` thực sự thay đổi, cache của test step phải được xem lại theo input `COPY tests/`.

## 5. Build cache: khi nào kiểm thử chạy lại, khi nào không?

BuildKit cache là tính năng tăng tốc. Nếu nội dung source, tests, image base và inputs ảnh hưởng đến bước `RUN` không đổi, build thứ hai **có thể tái sử dụng kết quả test PASS cũ** và không thực thi unittest lần nữa.

| Thay đổi | Có cần chạy lại test stage? | Giải thích |
| --- | --- | --- |
| Sửa `app.py` | Thường có | Input `COPY app.py` của base đổi |
| Sửa `tests/test_app.py` | Thường có | `COPY tests/` đổi |
| Chỉ đổi thời gian hệ thống | Không nhất thiết | Clock không tự nằm trong cache key |
| Chỉ `touch` không đổi file content | Không nhất thiết | `mtime` không phải đầu vào checksum cho `COPY` |
| Test gọi HTTP endpoint bên ngoài thay đổi | Không tự bảo đảm | External response không phải input tự khai báo |
| Đổi giá trị BuildKit secret | Không tự bảo đảm | Nội dung secret mount không tham gia cache checksum |
| Thay lockfile đúng path/context | Có, nếu là input thực của stage | Rebuild dependency và test graph tương ứng |
| CI đổi sang Buildx builder khác | Có thể cache miss | Cache được quản lý theo builder/backends |

**Nhìn thấy `CACHED` không đồng nghĩa kiểm thử sai.** Với các unit tests không phụ thuộc dữ liệu ngoài, cache PASS có thể hợp lệ. Với integration tests phụ thuộc hệ thống ngoài, tests về trạng thái mới nhất thường nên chạy ở **container tạm sau khi build**, nơi việc thực thi mỗi lần dễ kiểm soát hơn.

### 5.1. Buộc chạy lại một stage để kiểm chứng

```bash
# Bỏ cache cho riêng stage tên test.
docker buildx build \
  --no-cache-filter test \
  --target runtime \
  --progress=plain \
  -t ci-test-demo:runtime \
  --load .
```

`--no-cache-filter test` chỉ áp vào named stage đã chỉ định, trong khi những phần không cần invalidate có thể vẫn reuse cache. Điều này hẹp hơn `--no-cache` của cả build, và **khác hẳn xóa builder cache** bằng `docker builder prune` hay `docker buildx prune`.

### 5.2. Hiểu đúng ý nghĩa test “đã chạy”

Trong báo cáo CI, phân biệt:

- **Executed PASS:** step test thực thi và trả 0 trong lần build này.
- **Cache-reused PASS:** BuildKit tái sử dụng output từ bước có cache key khớp.
- **Not in graph:** target runtime không phụ thuộc test stage; stage test không được yêu cầu.
- **Suppressed failure:** test thật sự fail nhưng pipeline bỏ qua exit code hoặc dùng `|| true`.

Nếu policy yêu cầu integration tests **phải thực thi ở mọi commit**, đừng nhét chúng vào một `RUN` có thể được cache rồi giả định đã chạy lại. Dùng CI job/one-off container bắt buộc hoặc invalidate có chọn lọc theo policy.

## 6. Phương án B — test bằng container tạm từ source code

Thay vì lồng toàn bộ tests vào Dockerfile, CI có thể chạy một container với runtime/test toolchain, bind mount source **read-only**, rồi tự dọn container khi lệnh kết thúc.

```bash
# Chạy trong thư mục lab, Bash trên Linux/macOS/WSL.
# Không mount Docker socket; không dùng dữ liệu/credential production.
docker run --rm \
  --network none \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 128 \
  --memory 256m \
  -e PYTHONDONTWRITEBYTECODE=1 \
  --mount "type=bind,source=$(pwd),target=/src,readonly" \
  -w /src \
  python:3.13-slim \
  python -m unittest discover -s tests -p "test_*.py" -v
```

**Tác dụng từng phần:**

- `--rm`: tự xóa one-off container khi tiến trình kết thúc; không xóa source trên host.
- `--network none`: test logic không cần network, giảm phụ thuộc và bề mặt kết nối.
- `--mount ... readonly`: container đọc source trong thư mục lab, không được sửa source qua mount đó.
- `--read-only` + `--tmpfs /tmp`: root filesystem không ghi tùy ý; cấp chỗ tạm riêng.
- `--user 10001:10001`, `--cap-drop ALL`, `no-new-privileges`: giảm quyền cho test process.
- `--memory` và `--pids-limit`: hạn chế tài nguyên nếu kernel/daemon hỗ trợ.

**Giới hạn quan trọng:** Container vẫn dùng kernel Docker host/VM và đây **không phải sandbox chống mã độc mạnh**. Đừng chạy untrusted code với production credentials hoặc trên shared daemon có đặc quyền cao chỉ vì có `--rm`. Read-only mount phải xem quyền đọc trên host; developer có thể chứa secrets ngoài ý muốn trong source tree. Với Docker remote, đường dẫn bind source được resolve **trên daemon host**, không phải laptop điều khiển; chọn đúng Docker context.

### 6.1. Lệnh test trả exit code ra sao?

Theo Docker CLI, `docker run` chạy container ở foreground, thông thường trả exit status tương ứng với process trong container (một số mã đặc biệt 125/126/127 phản ánh lỗi Docker CLI/runtime/không tìm thấy command). Với unittest:

| Tình huống | Exit status mong đợi | Quyết định CI |
| --- | --- | --- |
| Mọi assertions PASS | `0` | Cho phép bước tiếp theo |
| Assertion/import error trong Python unittest | Khác `0` (thường 1) | Fail job |
| Image/daemon/command không khởi chạy được | Khác `0` (ví dụ 125/126/127) | Fail job và phân loại infrastructure/config |
| Container bị OOM/time limit | Khác `0` hoặc bị runner timeout | Fail job, giữ diagnostic evidence |

CI chỉ đáng tin khi **không vô tình nuốt mã lỗi**. Ví dụ Bash:

```bash
set -euo pipefail

docker run --rm \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -v "$(pwd):/src:ro" -w /src \
  python:3.13-slim \
  python -m unittest discover -s tests -p "test_*.py" -v

echo "Test passed; may proceed to the next CI gate."
```

Nếu test fail, Bash dừng trước dòng `echo` do `set -e`. **Không** viết `docker run ... || true`, `exit 0` trong test script, hoặc thêm `continue-on-error: true` cho một gate bắt buộc.

### 6.2. Container --rm không tự dọn tất cả tài nguyên khác

`docker run --rm` dọn đối tượng container và anonymous volumes của container theo semantics Docker khi exit, nhưng **không tự dọn** named volumes, bind-mounted directories, images, networks riêng hoặc external resources mà test đã tạo. Nếu đã ghi dữ liệu vào một named volume/DB service, dữ liệu có thể còn sau khi test container biến mất.

Để giữ log khi thất bại, CI cần thu stdout/stderr/report **trước khi container bị xóa**; không dựa vào việc chạy `docker logs` trên container đã xóa bằng `--rm`.

## 7. Kiểm thử chính image runtime, không chỉ source

Test bằng `python:3.13-slim` với bind-mounted source chứng minh source tương thích với Python, nhưng **chưa chắc** image runtime đã chứa đúng file, working directory, non-root permissions, dependencies, entrypoint hoặc port.

Sau khi build `ci-test-demo:runtime`, chạy một kiểm thử ngắn trực tiếp từ image đó:

```bash
docker run --rm \
  --network none \
  --entrypoint python \
  ci-test-demo:runtime \
  -c 'from app import greeting; assert greeting("  An  ") == "Xin chào, An!"'
```

Lệnh ghi đè entrypoint để chạy một assertion nhanh trong **runtime image**. Image được tạo ở mục 4 chứa `/app/app.py` và có `WORKDIR /app` nên import `app` hoạt động. Nếu code/permissions/runtime thiếu, process sẽ trả nonzero.

**Hạn chế:** `--entrypoint python` bỏ qua `CMD/ENTRYPOINT` khởi động dịch vụ; vì vậy đây **chưa phải kiểm thử startup/port thật**. Cần thêm smoke test bằng HTTP từ một container khác hoặc từ một client trong network đúng, như mục 8.

### 7.1. Test chính artifact nào sẽ được push?

Nếu kiểm thử tag `ci-test-demo:runtime` rồi build **lại** bằng Dockerfile khác, build args khác hoặc mutable base image mới khi push, thì artifact cuối có thể không giống artifact vừa test.

Luồng an toàn:

1. Build image **một lần** với source revision/base/dependencies được kiểm soát.
2. Chạy tests trên **image ID hoặc digest** của artifact đó.
3. Scan/SBOM/provenance và push/promote **chính artifact đã kiểm tra**.
4. Deploy bằng **immutable digest**, không dựa vào tag tùy ý có thể bị chuyển.
5. Xác minh container tại môi trường đích đang chạy image/digest tương ứng.

Với Buildx multi-platform, image index và per-platform manifests khác nhau; test một runtime `linux/amd64` **không tự chứng minh** binary trên `linux/arm64` đã được thực thi và kiểm thử. Thiết kế test matrix phù hợp nền tảng đích.

## 8. Kiểm thử HTTP thực tế bằng Docker Compose one-off service

**Mục tiêu:** Start `app` từ runtime image đã build, đợi healthcheck đạt, rồi chạy một service `smoke` **một lần** để gọi HTTP qua Docker network. Các kiểm thử này không cần publish cổng từ container app ra host, nên tránh va chạm cổng 8080 trên CI runner.

### 8.1. compose.yaml trong cùng thư mục lab

```yaml
services:
  app:
    build:
      context: .
      target: runtime
    image: ci-test-demo:runtime
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  smoke:
    image: python:3.13-slim
    profiles: ["test"]
    depends_on:
      app:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import urllib.request
        cases = [
            ("/health", "ok"),
            ("/?name=An", "Xin chào, An!"),
        ]
        for path, expected in cases:
            with urllib.request.urlopen("http://app:8080" + path, timeout=3) as response:
                body = response.read().decode("utf-8").strip()
                assert response.status == 200, (path, response.status)
                assert body == expected, (path, body, expected)
        print("SMOKE_TEST_PASS")
```

**Phân tích model:**

- `app` build stage `runtime`; Dockerfile runtime có dependency tới test stage, nên unit tests cũng là build gate.
- Healthcheck chạy **bên trong app container** với `localhost` của chính container đó; không yêu cầu publish cổng.
- `smoke` là service chỉ dùng kiểm thử; `profiles: ["test"]` tránh khởi chạy trong `docker compose up` thông thường khi profile không bật.
- `depends_on: condition: service_healthy` yêu cầu Compose đợi healthcheck của `app` trước khi chạy `smoke`. Điều này chỉ chứng minh readiness tối thiểu của endpoint; không chứng minh mọi dependency nghiệp vụ đã khỏe.
- One-off test container gọi `http://app:8080` qua **service name DNS** trong Compose network, không phải `localhost` của test container.
- Python script `assert` nonzero khi response sai. Với Python tối ưu `-O`, `assert` có thể bị loại bỏ; mẫu lab dùng Python mặc định. Ở dự án thực hãy dùng test runner/explicit checks thay vì assertions vô điều kiện trong sản phẩm.

### 8.2. Kiểm tra model rồi thực thi đúng project lab

```bash
docker compose -p ci-test-lab config

# Build stage runtime; unit tests thất bại thì build dừng.
docker compose -p ci-test-lab build app

# Start app và đợi healthcheck trong phạm vi service của lab.
docker compose -p ci-test-lab up -d app
docker compose -p ci-test-lab ps

# One-off test; trả exit code của Python và xóa test container khi xong.
docker compose -p ci-test-lab run --rm -T smoke
```

Kỳ vọng `SMOKE_TEST_PASS` và exit code 0. Cú pháp `docker compose run --rm -T smoke` chạy một container mới dựa vào cấu hình service, rồi xóa nó sau khi kết thúc. Vì `smoke` có dependency, Compose sẽ đảm bảo dependency phù hợp theo semantics của `depends_on`; việc chạy `app` rõ ràng trước đó giúp người học kiểm tra logs/health.

**Không dùng `docker compose exec app` làm thay thế hoàn toàn:** `exec` chạy process bổ sung trong **container app đang tồn tại**, trong khi `run` tạo container **mới** dùng service config. Với một test suite làm thay đổi filesystem, isolation và cleanup khác nhau.

### 8.3. Test fail thì CI phải fail

Đổi giá trị expected từ `Xin chào, An!` sang chuỗi sai trong **compose.yaml của lab**, sau đó chạy:

```bash
# Dự kiến exit nonzero, CI phải dừng bước phát hành.
docker compose -p ci-test-lab run --rm -T smoke
```

Bạn sẽ thấy traceback hoặc assertion failure thay vì `SMOKE_TEST_PASS`. Khôi phục expected đúng rồi chạy lại. **Không sửa service thực** và không dùng `docker compose run -d` nếu cần pipeline kiểm tra exit code: detached mode trả về sau khi khởi động container, không chờ process test hoàn thành theo cách mong muốn.

### 8.4. Những khác biệt quan trọng của docker compose run

| Tùy chọn | Hành vi | Khi dùng |
| --- | --- | --- |
| `run SERVICE COMMAND` | Tạo one-off container, COMMAND ghi đè **command** của service | Tests/maintenance jobs |
| `--rm` | Tự dọn one-off container sau exit, override restart policy tương ứng | Test CI không cần giữ container |
| `-T` | Không cấp pseudo-TTY | CI non-interactive, log gọn |
| `--no-deps` | Không tự start linked/dependent services | Unit test độc lập hoặc deps đã có và không cần thay đổi |
| `--service-ports` | Publish ports khai báo trên service | Chỉ khi test bắt buộc truy cập qua host port |
| `-p/--publish` | Publish cổng riêng cho one-off container | Cần kiểm thử từ host với mapping cụ thể |
| `--build` | Build image trước khi chạy | Muốn tránh dùng image cũ trong test |
| `--entrypoint` | Ghi đè entrypoint | Tool/test runner khác với service entrypoint |
| `-e/--env` | Cấp runtime env cho one-off container | Cấu hình test không nhạy cảm; secrets cần cơ chế phù hợp |

Mặc định `docker compose run` **không publish các ports của service** để tránh xung đột với container app đã chạy. Trong Compose network, `smoke` vẫn truy cập `app:8080` trực tiếp nếu networking cho phép; không cần `-p 8080:8080`.

### 8.5. Dọn đúng tài nguyên của bài lab

```bash
# Dừng/xóa app và network do project lab tạo.
docker compose -p ci-test-lab down

# Chỉ xóa các image của lab nếu không còn service/container tham chiếu.
docker image rm ci-test-demo:runtime ci-test-demo:test
```

Không có database volume trong ví dụ. **Không chạy `down -v`** theo thói quen; trong dự án thật tùy chọn này có thể xóa volumes chứa dữ liệu cần giữ. Nếu runner bị hủy giữa chừng, nên có cleanup trong `finally`/`if: always()` với project name riêng cho mỗi job để tránh đụng job khác.

## 9. Khi nào dùng docker compose run, exec và up?

Các lệnh đều có thể chạy command bên trong container, nhưng **tác động khác nhau**:

| Lệnh | Tạo container mới? | Có dùng container đang chạy? | Phù hợp cho |
| --- | --- | --- | --- |
| `docker run --rm IMAGE CMD` | **Có**, một container độc lập | Không | Unit/smoke test không cần Compose topology |
| `docker compose run --rm SERVICE CMD` | **Có**, one-off container từ service config | Không (trừ dependencies có thể được start) | Unit/integration test, migration có kiểm soát |
| `docker compose exec -T SERVICE CMD` | Không, process mới trong container hiện có | **Có** | Diagnostic read-only, health/maintenance command |
| `docker compose up -d SERVICE` | Tạo/recreate service containers khi cần | Chạy các service của model | Chuẩn bị dependencies cho integration test |
| `docker compose up --abort-on-container-exit --exit-code-from TEST` | Tạo các service containers theo model | Quản lý vòng đời một nhóm test services | Test job dạng service trong Compose; dễ thu thập exit code |

**Không chạy integration test destructive bên trong một service container production bằng `exec`.** Nếu tests tạo bảng, đổi cấu hình hoặc sửa filesystem, chúng có thể tác động dữ liệu runtime thật. Cần dùng database/queue/namespace thử nghiệm riêng và credentials có giới hạn.

### 9.1. Test command và ENTRYPOINT có thể tương tác bất ngờ

`docker compose run SERVICE COMMAND` ghi đè **command** của service, nhưng không mặc định ghi đè **entrypoint**. Nếu image có:

```dockerfile
ENTRYPOINT ["python", "/app/app.py"]
CMD ["--port", "8080"]
```

thì `docker compose run app python -m unittest` không nhất thiết chạy Python test suite như mong muốn: command được truyền vào entrypoint hiện có, ví dụ thành arguments cho `app.py`. Khi đó cần một service `tests` với command/entrypoint riêng, hoặc dùng:

```bash
# Chỉ ví dụ cho image có module test suite phù hợp.
docker compose -p PROJECT run --rm -T \
  --entrypoint python app \
  -m unittest discover -s tests -p "test_*.py" -v
```

**Nhưng runtime image tối giản không nhất thiết chứa tests/**. Nếu unit tests chỉ có trong build stage thì phải chạy target `test` hoặc một test image riêng; đừng nghĩ đổi entrypoint sẽ tạo ra các file không có trong image.

### 9.2. Dùng up --exit-code-from cho test-as-service

Trong pipeline kiểm thử tách biệt, có thể để một `tests` service chạy xong và trả exit code. Docker Compose hỗ trợ:

```text
# Minh họa. Chỉ dùng khi Compose file thực sự có service tests.
docker compose -p unique-ci-project up \
  --build \
  --abort-on-container-exit \
  --exit-code-from tests \
  tests
```

`--exit-code-from tests` làm Compose dùng exit status của service `tests` theo semantics của CLI, đồng thời ngắt những containers còn lại khi một container thoát. Tùy cấu trúc services, phải bảo đảm **tests là đúng service kết thúc với exit code cần kiểm tra**, không có background/test process tự trả 0 trước khi assertions hoàn thành.

Với ví dụ lab ở mục 8, `docker compose run --rm -T smoke` đơn giản hơn và tránh nhầm lẫn về điều kiện ngắt multi-service.

## 10. Test cần database, queue hoặc API phụ trợ: thiết kế cô lập

Khi ứng dụng cần PostgreSQL, Redis hoặc queue để chạy integration tests, có thể dùng một project Compose **dành riêng cho CI job**:

```mermaid
flowchart TD
    RUNNER["CI runner / project riêng"] --> API["Container API<br/>image đang được kiểm thử"]
    RUNNER --> TEST["One-off test runner<br/>exit 0/nonzero"]
    DB["Database thử nghiệm<br/>schema + dữ liệu fixture"] --> API
    DB --> TEST
    QUEUE["Queue/cache thử nghiệm"] --> API
    TEST -->|HTTP/service DNS| API
    TEST --> REPORT["JUnit/log/report đã lọc secrets"]
    API --> CLEAN["docker compose down<br/>theo project name"]
    DB --> CLEAN
    TEST --> CLEAN
```

Điều kiện an toàn:

1. **Cấp project name riêng cho mỗi CI job**; nếu shared runner chạy đồng thời hai pull requests, dùng build/run ID không trùng nhau, tránh `ci-test-lab` cố định trong production CI.
2. **Không tái sử dụng database volume production**. Test dùng ephemeral database hoặc datastore được chuẩn bị riêng, dữ liệu fixture không chứa PII/secrets thật.
3. **Dùng Compose network nội bộ**. Test runner gọi `db:5432`, `api:8080`; không cần publish database port cho host nếu không có client ngoài network.
4. **Đợi service sẵn sàng, không chỉ container đang chạy.** `depends_on: condition: service_healthy` hoặc retry với timeout cụ thể; `depends_on` không phải cơ chế bảo đảm database migration đã xong nếu healthcheck không kiểm tra điều đó.
5. **Giới hạn retries và timeouts.** Một test treo vô hạn là pipeline không có tín hiệu đáng tin, kể cả khi không fail.
6. **Giữ logs/các report trước cleanup**, loại token và dữ liệu nhạy cảm. Dọn service containers/network đúng scope khi job hoàn thành.
7. **Kiểm tra dependency isolation:** test code không được tự động connect tới endpoint production do biến môi trường/kết nối mặc định bị bỏ trống.

### 10.1. Vì sao sleep 10 không phải readiness check?

```bash
# DỄ GIÒN, không khuyến nghị làm readiness gate.
sleep 10
docker compose -p PROJECT run --rm -T integration-tests
```

Trên runner nhanh, service có thể ready sau 1 giây và CI đợi lãng phí; trên runner chậm hoặc khi image vừa được pull, 10 giây chưa đủ. Thay bằng healthcheck hợp lý cộng timeout và fail rõ ràng:

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: ci_db
      POSTGRES_USER: ci_user
      POSTGRES_PASSWORD: ci_demo_only_not_secret
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ci_user -d ci_db"]
      interval: 3s
      timeout: 2s
      retries: 12

  integration-tests:
    image: example/test-runner:review-only
    depends_on:
      db:
        condition: service_healthy
    environment:
      DB_HOST: db
      DB_NAME: ci_db
```

Đây là **mẫu mô hình**: `example/test-runner:review-only` chưa phải image dùng để chạy; phải thay bằng test runner thật của dự án. Giá trị password **chỉ là chuỗi demo, không phải credential thật**; khi test dùng dữ liệu nhạy cảm/đám mây thật, cấp secrets từ secret manager. Để tránh lưu trữ dữ liệu lâu dài, dùng project/network riêng và storage policy/cleanup phù hợp.

### 10.2. Test container kết thúc nhưng database vẫn đang chạy

One-off test container được xóa bởi `--rm`, nhưng dependency container được Compose khởi động có thể **vẫn tiếp tục chạy**. Phải dùng `docker compose -p PROJECT down` hoặc cleanup của CI job đúng project sau khi lấy logs.

**Không dùng cùng một project name cho unit tests và hệ thống dev của đồng nghiệp**, vì `down` có thể dỡ services của người khác trong cùng project. Cũng không ép `down -v` trên môi trường có database cần giữ; với ephemeral test project chỉ xóa volumes khi owner xác nhận dữ liệu hoàn toàn có thể bỏ.

## 11. CI job mẫu bằng GitHub Actions: build gate + smoke gate

Ví dụ dưới đây áp dụng cho **đúng bộ file lab Python ở mục 4 và Compose ở mục 8**, chạy trên GitHub-hosted Ubuntu runner. Nó không đăng nhập registry, không push image, không deploy và **không dùng credentials**; vì vậy có thể dùng làm mẫu kiểm thử cho pull requests khi tổ chức đã xác minh trust model của runner.

Tạo workflow, ví dụ `.github/workflows/container-tests.yml` trong repository **của người học**:

```yaml
name: Container tests

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v4

      - name: Build runtime (Dockerfile test stage is a dependency)
        run: |
          docker buildx build \
            --target runtime \
            --load \
            --progress=plain \
            -t ci-test-demo:ci .

      - name: Test the built runtime image
        run: |
          docker run --rm --network none \
            --entrypoint python ci-test-demo:ci \
            -c 'from app import greeting; assert greeting("  An  ") == "Xin chào, An!"'

      - name: Build and start Compose app
        run: |
          docker compose -p ci-example build app
          docker compose -p ci-example up -d app

      - name: Run ephemeral HTTP smoke checks
        run: docker compose -p ci-example run --rm -T smoke

      - name: Application diagnostics on failure
        if: failure()
        run: |
          docker compose -p ci-example ps -a || true
          docker compose -p ci-example logs --no-color --tail=100 app || true

      - name: Cleanup test project
        if: always()
        run: docker compose -p ci-example down
```

**Lưu ý để triển khai thật:**

- Các action tags (`checkout@v4`, `setup-buildx-action@v4`) là ví dụ phiên bản; tổ chức nên **pin commit SHA** của actions theo security policy và kiểm tra tính tương thích với thời điểm sử dụng.
- Buildx được cấu hình trước; `--load` giúp runtime image có mặt trong Docker Engine của runner cho `docker run`. Compose sau đó build cùng source và tag cho bài lab; trên production CI cần quản lý rõ **artifact ID** để tránh “test image A, publish image B”.
- Bước test trả nonzero sẽ làm job thất bại; các bước thông thường phía sau không được chạy. Diagnostic/cleanup với `if: failure()`/`if: always()` vẫn có thể chạy.
- `|| true` **chỉ dùng ở bước thu thập diagnostics không bắt buộc**, không được dùng ở các bước test gate.
- GitHub-hosted runner thường là ephemeral, nhưng nếu chuyển sang **self-hosted/shared runner** cần project name và tag **duy nhất theo job**, không dùng `ci-example` cố định cho job đồng thời, đồng thời cô lập Docker daemon và dữ liệu. Ví dụ trên Bash của GitHub Actions có thể đặt `CI_TAG="ci-test-demo:${GITHUB_SHA}-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"` và `CI_PROJECT="ci-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"`, sau đó dùng chúng **đồng bộ** trong mọi lệnh build/Compose/cleanup của job.
- Workflow này **không push/deploy**. Release nên là workflow/job riêng chỉ chạy trên trusted branch hoặc có approval, và dùng **chính image digest đã qua tests** với provenance/scan/signatures theo chính sách.
- Các lệnh shell đã viết theo Bash của Linux runner; chuyển sang PowerShell/Windows containers phải đổi cú pháp và đánh giá platform.

### 11.1. Gate thất bại phải chặn release như thế nào?

```mermaid
flowchart TD
    CHECKOUT["Checkout commit SHA"] --> BUNIT["Build runtime<br/>test stage dependency"]
    BUNIT -->|nonzero| FAIL["FAIL job<br/>không push/deploy"]
    BUNIT -->|0| BSMOKE["Container runtime smoke"]
    BSMOKE -->|nonzero| FAIL
    BSMOKE -->|0| INTEG["Compose integration smoke"]
    INTEG -->|nonzero| FAIL
    INTEG -->|0| SCAN["Scan/SBOM/provenance<br/>policy gate"]
    SCAN -->|PASS + trusted approval| SHIP["Push/promote digest<br/>deploy có rollback"]
    SCAN -->|FAIL| FAIL
    FAIL --> CLEAN["Gather logs + cleanup"]
```

Một job khác phụ thuộc vào test job có thể khai báo `needs: test`; khi `test` thất bại, release job sẽ không được kích hoạt theo điều kiện mặc định. Tuy nhiên, **configuration của pipeline vẫn phải được review**: nếu dùng điều kiện `always()`, `continue-on-error` hoặc cơ chế retry không đúng, release gate có thể bị vô hiệu hóa.

### 11.2. Đừng trao production secrets cho PR tests

Một build stage hoặc test runner có quyền đọc source/script từ một pull request chưa được duyệt có thể thực thi code tùy ý của contributor. Vì vậy:

1. PR tests dùng dependencies công khai hoặc credentials **giả/giới hạn chặt**, không dùng deploy token, cloud production keys hay Docker daemon socket rootful.
2. Chỉ cấp short-lived read-only credentials để tải private dependencies cho **trusted jobs** đã qua approval và với scope nhỏ nhất.
3. Nếu BuildKit cần secret trong `RUN`, dùng `--secret`/`RUN --mount=type=secret`, không dùng `ARG`/`ENV`; **RUN code vẫn có thể exfiltrate secret** nếu không đáng tin.
4. Giữ release/signing credentials ngoài build/test jobs từ untrusted source; chỉ cấp cho job phát hành ở trust boundary riêng.
5. Cache read/write và runner host cũng là tài sản nhạy cảm: không cho PR ghi đè cache mà protected branch/release import mà không có policy.

## 12. Java/Maven, Node/npm và Go: chuyển mô hình test stage sang dự án thật

### 12.1. Java/Maven: test khi build, runtime chỉ cần JAR

Mẫu có tiền điều kiện project đã có Maven Wrapper, `pom.xml`, `.mvn` và source/tests hợp lệ:

```dockerfile
# syntax=docker/dockerfile:1
FROM eclipse-temurin:21-jdk-jammy AS build-base
WORKDIR /src
COPY .mvn/ .mvn/
COPY mvnw pom.xml ./
RUN chmod +x mvnw
COPY src/ src/

FROM build-base AS test
RUN ./mvnw -B test
RUN printf 'passed\n' > /test-passed

FROM build-base AS package
RUN ./mvnw -B -DskipTests package

FROM eclipse-temurin:21-jre-jammy AS runtime
WORKDIR /app
COPY --from=package /src/target/app.jar /app/app.jar
# Runtime phải có dependency đến test stage.
COPY --from=test /test-passed /app/.unit-tests-passed
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

**Điều kiện quan trọng:** `target/app.jar` chỉ là tên minh họa; project thật có thể tạo JAR khác, Spring Boot executable JAR hoặc nhiều modules. Tránh chạy `test` trong stage riêng rồi build `package` không liên quan tới stage test và tưởng runtime đã gate. Mẫu dùng marker để ràng buộc stage. Trong một project thật, có thể dùng `mvn verify` ở build test stage, tạo artifact đã kiểm thử rồi chỉ `COPY` từ stage đó sang runtime để tránh compile hai lần.

**Đừng dùng `-DskipTests` để phát hành khi không có cổng kiểm thử bắt buộc khác.** Với Maven, cách skip compile/execution của tests có các semantics riêng (`-DskipTests` và `-Dmaven.test.skip=true` không đồng nghĩa); phải hiểu plugin và báo cáo CI thực tế.

### 12.2. Node/npm: lockfile và lifecycle scripts

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM deps AS test
COPY src/ ./src/
COPY tests/ ./tests/
RUN npm test

FROM test AS build
RUN npm run build

# Runtime stage phải dùng đúng artifacts từ stage đã qua test.
FROM node:22-alpine AS runtime
WORKDIR /app
COPY --from=build /app/dist /app/dist
CMD ["node", "/app/dist/main.js"]
```

Đây là **mẫu phác thảo**: cần `package.json` có scripts `test/build`, `dist/main.js` tồn tại và các production dependencies được bundle/copy đúng. Một số ứng dụng cần `node_modules` ở runtime; nếu không được bundle, image này sẽ lỗi startup dù unit tests qua. `npm ci` chạy package lifecycle scripts, nên **không chạy dependencies không đáng tin cùng secrets/runner đặc quyền**.

### 12.3. Go: unit tests trước binary runtime

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.26 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN go test ./...
RUN CGO_ENABLED=0 go build -o /out/app ./cmd/app

FROM scratch AS runtime
COPY --from=build /out/app /app
USER 65532:65532
ENTRYPOINT ["/app"]
```

**Đây không phải lab tự chứa**: project phải có module, `./cmd/app` và các imports phù hợp. Trên `scratch`, binary phụ thuộc thư viện động, CA certificates hoặc timezone files có thể lỗi; `CGO_ENABLED=0` chỉ là một bước hướng tới binary tĩnh, không bảo đảm mọi nhu cầu runtime. Kiểm thử chính image cuối trong container tạm vẫn cần thiết.

### 12.4. Vì sao test trong image build stage chưa đủ?

Các ví dụ Java/Node/Go có thể pass unit tests nhưng fail khi runtime không có:

- Các thư viện native, CA certificates, timezone/locale, fonts hoặc executable dependencies.
- Quyền non-root đối với files/directories.
- Environment variable, port binding và volume permissions.
- DNS và network reachability tới dependencies.
- Đúng target platform và kiến trúc CPU khi cross-build.

Vì vậy thêm **smoke test thực tế của runtime image** trước khi publish/promote, đặc biệt với multi-stage hoặc distroless/scratch images.

## 13. Giới hạn thời gian, tài nguyên và tính lặp lại của test

Một pipeline “test đã bắt đầu” nhưng không bao giờ kết thúc cũng là pipeline lỗi. Xác định timeouts và resource budgets cho cả **BuildKit test stage**, **one-off container** và **CI job**.

| Rủi ro | Triệu chứng | Phòng vệ |
| --- | --- | --- |
| Integration test treo | Job chạy vô hạn khi DB/HTTP không trả lời | Timeout từng request + deadline cả job |
| Thiếu RAM | Process bị OOM, exit 137 hoặc container/task bị kill | Memory budget phù hợp; log OOM state |
| Thiếu CPU/worker threads | Test lâu/chập chờn trên shared runner | CPU limit/reservation đúng nhu cầu và parallelism có kiểm soát |
| Shared test database | Tests ảnh hưởng nhau, dữ liệu từ job trước | Project/job isolation + fixture reset |
| Phụ thuộc clock/timezone | Test pass local nhưng fail CI | Clock abstraction, timezone rõ và mốc thời gian cố định |
| Random seed | Test không ổn định | Seed có thể ghi lại, deterministic fixtures |
| Dựa vào network Internet | Registry/API ngoài gián đoạn, rate limit | Stub/mocks cho unit, integration sandbox rõ |
| Arch/platform mismatch | amd64 pass, arm64 fail | Test matrix trên target platforms |
| Artifact dùng mutable tag | Build test image A nhưng deploy image B | Pin digest và promote artifact đã kiểm tra |
| Cache reuse ngoài mong đợi | Test trong RUN không chạy lại | Nhìn `CACHED`; làm fresh validation ở container tạm |

### 13.1. Giới hạn tài nguyên container tạm

```bash
# Ví dụ test runtime image với giới hạn quyền/tài nguyên.
docker run --rm \
  --network none \
  --memory 256m \
  --cpus 1 \
  --pids-limit 128 \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --entrypoint python \
  ci-test-demo:runtime \
  -c 'from app import greeting; assert greeting("") == "Xin chào, bạn!"'
```

Các giới hạn chỉ là giá trị **lab nhỏ**. Với Java build hoặc integration suite nhiều threads, áp dụng `256m` một cách máy móc có thể tạo lỗi OOM giả hoặc làm CI bất ổn. Tách cấu hình test giới hạn tài nguyên khỏi cấu hình production, nhưng vẫn kiểm tra ứng dụng trong budget phù hợp.

### 13.2. Timeout và exit code phải được thiết kế cùng nhau

Trong CI:

```bash
set -euo pipefail

# Chỉ chạy trong Linux runner có GNU coreutils timeout.
timeout 60s docker run --rm \
  --network none \
  --entrypoint python ci-test-demo:runtime \
  -c 'from app import greeting; assert greeting("CI") == "Xin chào, CI!"'
```

Trên GNU `timeout`, timeout có thể trả exit 124 (hoặc status khác khi signal tùy tùy chọn); trên macOS/PowerShell cần công cụ/CI timeout tương ứng. Khi timeout ngắt **client CLI**, một workload container chạy lâu hơn có thể cần bước cleanup riêng nếu không nhận/hoàn tất signal như mong đợi; đặt tên/container ID duy nhất và quản lý lifecycle.

CI nên dùng **job-level timeout** song song với **request-level timeout**, không chỉ dựa vào một `sleep` cố định.

## 14. Exit status, logs và test reports: tiêu chí PASS có bằng chứng

**Ba nguồn thông tin khác nhau:**

1. **Exit code:** điều kiện máy có thể dùng để pass/fail gate.
2. **Stdout/stderr:** giúp điều tra khi assertions thất bại, image pull lỗi hoặc service chưa ready.
3. **Test report/artifact:** JUnit XML, coverage, traces hoặc screenshot giúp thống kê/test history, nhưng phải quản lý dữ liệu nhạy cảm và retention.

### 14.1. Đừng nuốt nonzero trong shell pipeline

```bash
# KHÔNG NÊN: nếu không có pipefail, status có thể thuộc tee thay vì test.
docker run --rm IMAGE test-command 2>&1 | tee test.log

# Bash an toàn hơn cho CI:
set -o pipefail
docker run --rm IMAGE test-command 2>&1 | tee test.log
```

`IMAGE test-command` là cú pháp minh họa, không chạy nếu chưa có image test tương ứng. Nếu dùng shell không hỗ trợ `pipefail`, ghi output bằng tính năng native của CI hoặc thu và kiểm tra exit code từ process nguồn. Đừng dùng `|| true` trên test gate.

### 14.2. Nếu cần lưu report sau khi container --rm

Test runner có thể ghi report ra **một đường dẫn bind mount riêng** được CI quản lý, ví dụ:

```bash
# Chỉ minh họa; trước đó CI tạo thư mục ./test-results và cấp quyền hợp lệ.
docker run --rm \
  --mount "type=bind,source=$(pwd)/test-results,target=/reports" \
  test-runner:local \
  test-command --report /reports/results.xml
```

Lệnh giả định `test-runner:local` có test tool hỗ trợ `--report`, không phải ví dụ chạy được trực tiếp với stdlib unittest. `--rm` chỉ dọn container; file report trên bind mount **vẫn còn trên host** để upload thành CI artifact.

Với code từ nguồn chưa tin cậy, writable bind mount là quyền ghi lên host path của runner: chỉ mount **thư mục reports riêng không chứa secrets**, với owner/permissions và retention rõ ràng.

### 14.3. Kết quả test không có nghĩa dữ liệu trong log được phép công khai

Stack traces, request/response bodies, environment dumps, configuration paths, tokens và database fixtures có thể lọt vào test logs. Giới hạn log verbosity, mask secrets, kiểm soát access retention và không gửi raw `docker inspect` với toàn bộ env lên PR comment công khai. Trong failure diagnostics, chỉ thu fields/log lines cần thiết.

## 15. Những lỗi thường gặp khi chạy tests trong CI Docker

| Triệu chứng | Nguyên nhân hay gặp | Cách xác minh và xử lý |
| --- | --- | --- |
| `docker build --target runtime` PASS dù unit test lỗi | Test stage độc lập, runtime không phụ thuộc | Kiểm tra `FROM/COPY --from` graph hoặc CI test job bắt buộc |
| Test đã sửa nhưng build log ghi `CACHED` | Cache key không đổi, build context sai hoặc test file không được COPY | `--progress=plain`, `.dockerignore`, thử `--no-cache-filter test` |
| Docker `RUN` fail nhưng pipeline vẫn tiếp tục | Script `|| true`, missing `set -e`, CI `continue-on-error` | Kiểm tra exit status và gate dependency |
| Build test target PASS nhưng runtime image chạy lỗi | Thiếu dependencies/runtime config, non-root permissions, entrypoint/port sai | Smoke test chính image runtime, đọc logs |
| `docker run` không tìm thấy image local | Buildx builder không xuất image vào local store | `--load` hoặc `--push` đúng đích, inspect image |
| App test HTTP từ một container khác tới `localhost:8080` bị lỗi | Localhost là test container, không phải app container | Gọi `http://app:8080` trên Compose network |
| `compose run` không publish ports | Hành vi mặc định để tránh va chạm | Không cần publish nếu các containers cùng network; dùng `--service-ports` chỉ khi cần |
| `compose run app test` chạy server thay vì test | ENTRYPOINT không bị thay bởi COMMAND | `--entrypoint` hoặc test service riêng |
| `compose run --no-deps` không thấy DB | Bỏ qua startup dependencies | Chỉ dùng cho test độc lập hoặc deps được quản lý riêng |
| Service ở trạng thái Running nhưng test kết nối thất bại | Startup chưa ready hoặc healthcheck sai | `service_healthy`, retries/timeout và logs |
| Unit tests PASS local nhưng CI Permission denied | Non-root user không đọc source/bind path hoặc ghi vào rootfs readonly | Kiểm tra ownership, tmpfs/writable report path |
| Test kết thúc nonzero nhưng job PASS | `tee`/pipeline che status, script ignore error | `set -o pipefail`, kiểm tra status |
| Build xong nhưng result report biến mất | Container `--rm` và report chỉ ở writable layer | Dùng test reporter với bind mount/CI artifact path riêng |
| Hai CI jobs ảnh hưởng dữ liệu nhau | Shared Compose project/network/DB volumes | Project name và dataset riêng theo job |
| DB tests không sạch sau job | `--rm` chỉ xóa test container, không xóa DB service | Cleanup project; volume policy có phê duyệt |
| Node/JVM/Go build OOM | Memory cap hoặc parallelism quá thấp | Xem OOM/exit status, điều chỉnh CI resources |
| Test image không đúng platform | Chỉ test amd64, release cả arm64 | Matrix test theo platform, kiểm tra manifest/digest |
| Token/credential lộ qua test log | Code in env/HTTP headers, bật debug, CI artifacts công khai | Rotate secrets, tắt logging nhạy cảm, review trust boundary |
| Image push dù test fail | Release không phụ thuộc test job hoặc điều kiện `always` sai | Chặn release bằng workflow dependency/policy |
| `docker compose down` xóa nhầm service team khác | Cùng project name trên shared daemon | Unique project name, context verification, owner review |

### 15.1. Playbook xử lý theo thứ tự ít tác động

```mermaid
flowchart TD
    A["CI test failed"] --> B{"Build stage hay<br/>one-off container?"}
    B -->|"Build stage"| C["Đọc BuildKit RUN step,<br/>test output, stage graph"]
    B -->|"One-off"| D["Đọc exit code và logs,<br/>runtime image ID"]
    C --> E{"Test thật sự chạy hay CACHED?"}
    E -->|"CACHED"| F["Kiểm tra source/context,<br/>test inputs; invalidate scope nhỏ"]
    E -->|"Executed"| G["Sửa assertion/code/<br/>deps; không bỏ qua fail"]
    D --> H{"Process test chạy<br/>đúng image, network?"}
    H -->|"Không"| I["Sửa entrypoint, --load,<br/>service DNS, readiness"]
    H -->|"Có"| J["Sửa application/test fixture,<br/>timeouts/resources"]
    F --> K["Build + test lại<br/>đúng source revision"]
    G --> K
    I --> K
    J --> K
    K --> L["Ghi evidence, cleanup,<br/>chỉ promote nếu PASS"]
```

Đừng sửa lỗi bằng cách xóa tất cả caches/volumes hoặc bật `--privileged`. Hãy lấy bằng chứng từ **step, image ID, exit code, namespace/network, service health và log** rồi sửa đúng tầng.

## 16. Bảo mật chuỗi cung ứng và quyền chạy Docker tests

Kiểm thử Docker **thực thi code**: Dockerfile `RUN`, package install scripts, test runner và image entrypoint đều là bề mặt có thể chạy code chưa tin cậy. Cần hiểu trust boundary:

| Tài sản | Rủi ro | Khuyến nghị |
| --- | --- | --- |
| Rootful Docker socket/daemon | Process có quyền API rộng có thể tạo mounts/containers đặc quyền | Không mount socket vào test container; dùng runner cô lập |
| CI cloud credentials | Test code bị sửa có thể exfiltrate | Không cấp cho PR chưa duyệt; OIDC/credentials ngắn hạn |
| Registry write credentials | Test job có thể push/ghi đè image/tag | Tách job test và release; read-only khi chỉ pull |
| Build cache export | Cache chứa artifacts riêng, có thể ảnh hưởng supply-chain integrity | Scope theo trusted branches/tenants, ACL và retention |
| Filesystem của runner | Writable bind mounts có thể bị test sửa | Read-only source, reports dir riêng, ephemeral workspace |
| Host networking/devices | Mở rộng quyền test không cần thiết | Không dùng `--network host`, `--privileged` hoặc host devices cho test thường |
| Sensitive fixtures | Test log/dump có thể chứa dữ liệu thật | Dùng synthetic datasets và scrub output |
| Public image tags | Mutable tag có thể thay artifact sau test | Pin digest, record SBOM/provenance/signatures |

### 16.1. Test trong build stage không tự được cấp bí mật an toàn

Nếu stage `test` cần tải private dependency, dùng **BuildKit secret/SSH mounts đúng bước cần thiết**, không ghi token vào `ARG`, `ENV`, `COPY` hoặc shell trace. Tuy nhiên, **RUN được cấp secret vẫn có thể copy/log/gửi secret ra network** nếu Dockerfile/script không đáng tin. Không giải quyết điều này chỉ bằng secret mount.

### 16.2. Docker build không phải cơ chế sandbox đủ mạnh cho mã độc cố ý

Người kiểm soát Dockerfile/test scripts có thể tận dụng quyền của build environment, mạng, cache và mọi secrets được cấp. Runner dành cho PR không đáng tin nên là **ephemeral, không chứa secrets production**, có chính sách network/cache/registry chặt; không sử dụng Docker socket rootful được chia sẻ với production workloads.

**Non-root user, read-only rootfs, seccomp và `no-new-privileges` giúp giảm rủi ro cho code test bình thường, nhưng không biến container thành VM cô lập kernel tuyệt đối.**

### 16.3. Quản lý data tests và cleanup khi sự cố

- Database fixtures dùng dữ liệu giả hoặc đã được phép sử dụng; không clone dữ liệu production có PII để chạy tự động trên PR.
- CI logs được giữ đủ lâu để chẩn đoán, nhưng secret/token phải được che; không xuất raw environment dumps.
- Docker Compose project names, networks, volumes của CI phải có owner, labels và scope phù hợp.
- Bài test có mục đích thao tác dữ liệu (migration, delete) cần resource disposable; không chạy vào endpoint production do fallback env.
- Sau job, dọn **đúng project** và kiểm tra orphan resources; không dùng daemon-wide prune khi có nhiều team dùng chung.

## 17. Kiến trúc pipeline để bảo đảm artifact được kiểm thử là artifact phát hành

Một pipeline release đáng tin không chỉ PASS unit tests mà còn phải giữ được **identity của artifact**:

```mermaid
flowchart TD
    SOURCE["Commit SHA / source lockfile"] --> BUILD["Build runtime image<br/>test stage gate"]
    BUILD --> ID["Artifact ID/digest<br/>ghi vào CI metadata"]
    ID --> SMOKE["Smoke trên chính image/digest"]
    SMOKE --> SECURITY["Security scan / SBOM<br/>provenance + policy"]
    SECURITY --> PROMOTE["Promote cùng artifact<br/>trusted release job"]
    PROMOTE --> DEPLOY["Deploy pin digest"]
    DEPLOY --> VERIFY["Verify container digest<br/>health + SLO"]
    BUILD -->|FAIL| STOP["Không release"]
    SMOKE -->|FAIL| STOP
    SECURITY -->|FAIL| STOP
```

Nếu release flow buộc build lại image cho nhiều platforms, **không tuyên bố đã kiểm thử mọi image bytes** chỉ vì một stage `linux/amd64` đã PASS. Lúc đó phải có policy về reproducibility, test matrix hoặc artifact promotion theo per-platform digest, cùng provenance của mỗi build output.

### 17.1. Giá trị của build checks và static analysis

Docker BuildKit có `docker build --check .` để phát hiện một số lỗi/best-practice violations trong Dockerfile. Đây là **kiểm tra cấu hình build**, **không thực thi unit tests** và không thay `RUN python -m unittest` hoặc smoke test image runtime.

```bash
docker build --check .
docker buildx build --target runtime --progress=plain --load -t ci-test-demo:runtime .
docker run --rm --network none --entrypoint python ci-test-demo:runtime \
  -c 'from app import greeting; assert greeting("CI") == "Xin chào, CI!"'
```

Những lệnh trên phục vụ các lớp kiểm chứng khác nhau: **static check → test stage/build graph → runtime smoke test**. CI còn cần unit/integration coverage thực tế, dependency scan và artifact verification theo SLA.

### 17.2. Phân biệt build success, test success và deploy success

| Tuyên bố | Bằng chứng tối thiểu | Không chứng minh |
| --- | --- | --- |
| **Image build được** | Build CLI exit 0, có image output | Application hoạt động hoặc tests PASS nếu stage không bị gate |
| **Unit tests PASS** | Lệnh test exit 0 hoặc cache hit được policy chấp nhận | Runtime image đủ dependencies/permissions |
| **Runtime smoke PASS** | Chạy image ID/digest, endpoint trả đúng | Integration toàn hệ thống hoặc chịu tải production |
| **Integration tests PASS** | Dependencies thử nghiệm, assertions và exit 0 | Production data/traffic giống hệt sandbox |
| **Artifact được phát hành** | Registry digest, provenance/signature và release approval | Đã triển khai đúng nơi |
| **Deployment khỏe** | Running digest, health endpoint, metrics/error budgets | Dữ liệu an toàn nếu backup/replication chưa kiểm chứng |

**Không lấy số lượng kiểm thử chạy thành công làm cam kết tuyệt đối an toàn.** Chất lượng test phụ thuộc coverage, trust của CI, tính lặp lại và khả năng quan sát hệ thống thực.

## 18. Checklist triển khai kiểm thử Docker trong CI/CD

| Câu hỏi review | Tiêu chí nên đạt |
| --- | --- |
| Source revision và build context đúng? | Checkout immutable commit, context/Dockerfile có kiểm chứng |
| Unit tests chạy ở đâu? | Stage `test` hoặc one-off runner có exit gate |
| Runtime có thực sự phụ thuộc test gate? | CI job dependency hoặc Dockerfile stage dependency rõ ràng |
| Test stage có bị BuildKit skip không? | Xem build graph/`--target` và `--progress=plain` |
| Cache reuse có được phép không? | Unit deterministic có thể cached; integration live thực thi theo policy |
| Đang test đúng runtime image chưa? | Image ID/digest, platform, entrypoint/user/port được ghi nhận |
| Test runner có được xóa sau chạy? | `--rm`, cleanup job đúng resource scope |
| Exit code được giữ nguyên? | Không `|| true`/`continue-on-error` trên gate |
| Reports/logs có được giữ không? | JUnit/coverage/logs redacted, CI artifact/retention rõ |
| Dependencies có cô lập? | Compose network/project riêng, synthetic DB fixture |
| Service có đợi readiness? | Healthcheck/retry+timeout, không `sleep` cố định |
| Resource limits/timeouts hợp lý? | Memory/CPU/PIDs, job/request timeout, không gây flaky giả |
| CI concurrency có va chạm? | Unique project names/tags/ports/volumes theo job |
| Secret trust boundary an toàn? | Không production secrets cho PR, không mount Docker socket |
| Multi-platform cần test gì? | Matrix/target architecture strategy và digest xác định |
| Image phát hành có đúng là image đã kiểm thử? | Promote exact digest, không build/retag thiếu kiểm soát |
| Cleanup có giữ dữ liệu quan trọng? | Dọn project lab, không prune/down -v trên storage ngoài scope |
| Có thể rollback? | Image digest cũ, restore/migration plan, app health verification |

## 19. Bài tập thực hành và câu hỏi tự đánh giá

### 19.1. Bài thực hành có kiểm soát

1. Tạo ba file `app.py`, `tests/test_app.py` và `Dockerfile` ở mục 4. Giải thích vì sao có thể chạy unit tests mà không cần Internet hoặc database.
2. Build `--target test` và lưu output `--progress=plain`. Chỉ rõ lệnh nào đã chạy assertions và exit status 0 thể hiện ở đâu.
3. Build `--target runtime`; xác minh marker `.unit-tests-passed` và so sánh nội dung runtime image với test stage.
4. Tạm sửa một assertion trong lab để fail, build runtime lại; giải thích tại sao artifact cũ có thể còn dù lần build mới thất bại.
5. Chạy `--no-cache-filter test` cho runtime; phân biệt executed test với cache-reused test.
6. Chạy unit tests bằng `docker run --rm --network none` từ source bind mount read-only. Nêu lý do read-only, non-root và resource limits giúp giảm rủi ro.
7. Chạy smoke test từ **runtime image** bằng `--entrypoint python`, sau đó chỉ ra vì sao chưa chứng minh HTTP server đã mở port 8080.
8. Thêm `compose.yaml` ở mục 8, chạy `docker compose build app`, `up -d app` và `run --rm -T smoke`. Xác minh `SMOKE_TEST_PASS`.
9. Đổi expected response trong smoke container thành chuỗi sai và xem exit status; khôi phục lại giá trị đúng.
10. So sánh `docker compose run`, `exec` và `up --exit-code-from` cho một integration suite tự viết.
11. Thiết kế Compose project tạm với database thử nghiệm. Nêu điều kiện healthcheck và cách dọn đúng scope mà không xóa dữ liệu của ứng dụng khác.
12. Chuyển mẫu GitHub Actions sang một CI platform khác (GitLab/Jenkins/Azure), giữ nguyên **build gate → smoke gate → cleanup → release trên trusted branch**.
13. Viết phương án test matrix cho `linux/amd64` và `linux/arm64`, phân biệt việc chỉ compile cross-platform với thật sự chạy binary/container trên architecture mục tiêu.
14. Thiết kế một cảnh báo nếu test runner trả nonzero nhưng pipeline lại status success; đề xuất sửa `pipefail`/`needs` và luồng CI job.
15. Tạo checklist review cho CI chạy PR từ fork: source code trust, Docker daemon/socket, secrets, registry permissions và cache writes.
16. Đề xuất cách lưu JUnit XML/report trên bind mount **thư mục kết quả riêng**, trong khi vẫn dùng `--rm` và không làm lộ credentials.

### 19.2. Câu hỏi suy luận

1. Vì sao `docker build` thành công không tự bảo đảm unit tests đã chạy?
2. Test stage có trong Dockerfile nhưng runtime không phụ thuộc nó; BuildKit có bắt buộc chạy stage đó không?
3. Hai cách biến test thành release gate là gì? Ưu/nhược của từng cách?
4. `RUN unittest` trả nonzero sẽ ảnh hưởng build như thế nào? Image tag từ lần build trước có bị xóa tự động không?
5. Vì sao `RUN` báo `CACHED` có thể vẫn hợp lệ cho unit test deterministic nhưng không phù hợp cho test API bên ngoài?
6. `--no-cache-filter test` khác `docker builder prune` thế nào?
7. Vì sao dùng `docker run --rm` kiểm thử source mount chưa chứng minh image runtime là đúng?
8. Vì sao nên test **chính image digest** sẽ phát hành, thay vì build lại từ mutable tag sau test?
9. `docker compose run --rm smoke` có tự publish các cổng service không? Test container nên gọi service khác bằng hostname nào?
10. Khác biệt giữa `docker compose run` và `docker compose exec` là gì?
11. `--no-deps` có tác động gì khi test phụ thuộc database chưa được start?
12. Vì sao `depends_on` theo thứ tự startup chưa đủ khi test cần DB sẵn sàng?
13. Khi container test bị xóa bằng `--rm`, named volume và files trên bind mount có tự mất không?
14. Tại sao `--entrypoint python` kiểm thử hàm không thay thế kiểm thử server startup?
15. Exit code của test process, Docker CLI errors và lỗi network/daemon nên được phân biệt ra sao?
16. Vì sao `docker run ... | tee log.txt` có thể khiến test fail nhưng shell trả 0 nếu thiếu `pipefail`?
17. Buildx `--load` và `--push` khác nhau ở output nào?
18. Vì sao test amd64 PASS không tự bảo đảm runtime image arm64 PASS?
19. Rủi ro nào phát sinh khi test Dockerfile/source chưa tin cậy trên runner có Docker socket rootful và secrets release?
20. Một pipeline chỉ có `docker build --check` có thể được gọi là đã kiểm thử nghiệp vụ không?
21. Vì sao CI integration tests cần project name/fixture/volume riêng cho từng job?
22. Release job phải phụ thuộc vào những bằng chứng tối thiểu nào để bảo đảm “test fail thì không deploy”?

## 20. Tổng kết và tài liệu tham khảo

### 20.1. Bảng quyết định nhanh

| Câu hỏi | Lựa chọn khởi đầu tốt |
| --- | --- |
| Test unit thuần, không network? | `RUN` trong stage `test` hoặc one-off `docker run --rm --network none` |
| Muốn Dockerfile tự gate runtime build? | Tạo dependency `runtime → test` có kiểm chứng |
| Muốn CI tách unit và image build? | `build --target test` PASS rồi mới `build --target runtime` |
| Cần test chính image runtime? | `docker run --rm IMAGE` và smoke test entrypoint/port |
| Cần DB/queue/API phụ trợ? | Compose project riêng, healthcheck và `run --rm -T tests` |
| Tests cần chạy lại mọi lần? | One-off runner hoặc invalidation stage theo policy; không mặc định dựa cache |
| Muốn CI fail khi assertions fail? | Propagate exit status, `pipefail` và release dependencies |
| Muốn giảm rủi ro test code? | Runner cô lập, non-root, read-only, no socket/secrets production |
| Muốn giữ report sau --rm? | CI artifact/report bind mount có quyền hạn riêng |
| Muốn publish? | Chỉ sau gates PASS, promote **artifact digest đã kiểm thử** |

**Kết luận:** **Test trong Dockerfile stage** giúp bắt lỗi sớm và có thể biến kiểm thử thành dependency bắt buộc của runtime image; **test bằng container tạm** kiểm tra chính image thực thi và các dependency/network trong môi trường gần thực tế. Phương án đáng tin cậy là kết hợp **exit code làm gate**, **logs/reports làm bằng chứng**, **artifact digest làm danh tính phát hành**, **cache được hiểu đúng**, và **cleanup/secret isolation được kiểm soát**. Không đánh đồng “build thành công” với “ứng dụng đủ điều kiện phát hành”.

### 20.2. Tài liệu Docker chính thức

- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): stages, `--target`, khác biệt stage không cần thiết trong BuildKit.
- [Docker Docs — Docker Build GitHub Actions: Test before push](https://docs.docker.com/build/ci/github-actions/test-before-push/): quy trình build image, test rồi mới push.
- [Docker Docs — Buildx build CLI](https://docs.docker.com/reference/cli/docker/buildx/build/): `--target`, `--load`, `--push`, `--progress` và cache controls.
- [Docker Docs — Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): khi `RUN/COPY` có thể cache hit, `mtime` và secrets.
- [Docker Docs — Build checks](https://docs.docker.com/build/checks/): `docker build --check` kiểm tra cấu hình Dockerfile chứ không thực thi application tests.
- [Docker CLI — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--rm`, exit status, volumes và giới hạn runtime.
- [Docker CLI — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off command, `--rm`, `-T`, `--no-deps`, service ports, entrypoint.
- [Docker CLI — docker compose exec](https://docs.docker.com/reference/cli/docker/compose/exec/): chạy command trong container đã hoạt động.
- [Docker CLI — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): `--build`, `--abort-on-container-exit`, `--exit-code-from`.
- [Docker Compose — Startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on` và `service_healthy`.
- [Docker Docs — Docker Build GitHub Actions](https://docs.docker.com/build/ci/github-actions/): Buildx setup, build-push-action, build/test/push workflows.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): secret/SSH mounts cho trusted builds.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): capabilities/namespaces và giới hạn trust container.
- [Docker Docs — Supply-chain attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance của images.
