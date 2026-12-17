# Tách bước build với runtime và giảm thành phần không cần thiết

> **Trọng tâm bài học:** Tách công cụ tạo wheel khỏi những thành phần CLI cần khi sử dụng, rồi lần theo đúng artifact được chuyển sang runtime. **Nguyên tắc cốt lõi:** Chỉ giảm thành phần khi có hợp đồng vận hành và bằng chứng tương thích, đồng thời giữ interpreter, metadata, giấy phép và đầu ra chẩn đoán cần thiết.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt phụ thuộc build, phụ thuộc runtime và dữ liệu vận hành.
- Chỉ ra chính xác thứ gì được chuyển từ builder sang image cuối.
- Thiết kế đóng gói bằng wheel mà không sao chép cả môi trường phát triển.
- Đối chiếu Python, ABI, kiến trúc, libc và thư viện dùng chung trước khi chấp nhận artifact.
- Giảm thành phần dư nhưng giữ interpreter, thư viện cần thiết, metadata, giấy phép và khả năng quan sát.
- Phân biệt kết luận từ cấu hình với bằng chứng thực tế chưa có.

## Bối cảnh và phạm vi

Một ứng dụng Python cần công cụ để tạo gói, nhưng không nhất thiết cần những công cụ đó khi sử dụng. Container nhiều giai đoạn giúp đặt ranh giới giữa hai nhu cầu này. Mục tiêu không phải là xóa được nhiều tệp nhất, mà là tạo một runtime đủ dùng, có nguồn gốc rõ ràng và còn kiểm tra được.

Trong phạm vi phát triển ứng dụng Python, nguyên tắc này áp dụng cho CLI, dịch vụ web và worker nền. Bài học dùng **CLI ngoại tuyến do nhóm học tập sở hữu**, chỉ đọc một tệp văn bản mẫu và in thống kê. Không cần API, cơ sở dữ liệu, máy chủ WSGI/ASGI hay cổng mạng cho tình huống này.

> Đây là bài thiết kế và đối chiếu tĩnh. Chỉ đọc mã, Dockerfile và các bảng kiểm kê minh họa. Không build/pull image, không cài gói, không chạy Python hay container, không phát hành image và không mở dịch vụ. Các lệnh trong Dockerfile là bản mô tả quy trình đóng gói, không phải yêu cầu thực thi.

## Hai vòng đời khác nhau trong cùng một Dockerfile

**Build** biến nguồn thành artifact phân phối. Nó có thể cần backend đóng gói, compiler, header, bộ kiểm thử hoặc công cụ tạo tài liệu.

**Runtime** cung cấp những gì ứng dụng cần khi người dùng sử dụng nó: interpreter Python, thư viện chuẩn, gói đã cài, thư viện hệ điều hành liên quan và dữ liệu cần thiết.

Docker dùng mỗi chỉ thị `FROM` để bắt đầu một stage. Stage sau có thể lấy một số artifact của stage trước bằng `COPY --from`, thay vì kế thừa toàn bộ hệ tệp của builder. Nên đặt tên stage theo vai trò để việc sửa thứ tự không làm đổi ý nghĩa tham chiếu. [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)

```text
Nguồn CLI + backend đóng gói + wheelhouse ngoại tuyến
                        |
                        v
                 stage wheel-builder
                 tạo wheel của ứng dụng
                 cài wheel vào /runtime
                        |
              chỉ /runtime được chuyển
                        |
                        v
                 stage runtime mới
                 base Python + ứng dụng + dữ liệu mẫu
```

Sơ đồ quan hệ tương ứng, trong đó đường sang runtime chỉ mang vùng cài ứng dụng:

```mermaid
flowchart LR
    A["Nguồn CLI và pyproject.toml"] --> C["Stage wheel-builder"]
    B["Wheelhouse và lock công cụ ngoại tuyến"] --> C
    C --> D["Wheel trung gian tại /out"]
    D --> E["Gói đã cài tại /runtime"]
    E --> F["Stage runtime độc lập"]
    G["Base Python cùng nền tảng đã duyệt"] --> C
    G --> F
    H["Dữ liệu mẫu chỉ đọc"] --> F
    F --> I["Hồ sơ dự kiến B + A + D + M"]
```

Điểm quyết định là chữ **mới**: nếu viết `FROM wheel-builder AS runtime`, stage cuối vẫn kế thừa công cụ và tệp của builder. Đổi tên stage không tự tạo sự tối giản.

### Phân loại trước khi bỏ

| Thành phần | Vai trò trong CLI của bài | Quyết định thiết kế |
|---|---|---|
| CPython 3.12, thư viện chuẩn, dynamic loader và thư viện nền liên quan | Chạy mã Python và đọc UTF-8 | Giữ trong base runtime |
| Mã gói `counting_cli` | Chức năng chính | Cài từ wheel, chuyển sang runtime |
| Metadata `counting_cli-0.1.0.dist-info` | Nhận diện phiên bản, yêu cầu Python, kiểm kê tệp | Giữ cùng gói |
| Backend `setuptools`, gói công cụ `wheel` | Tạo wheel | Cài thêm trong builder, không chuyển phần cài thêm này |
| Compiler và header phát triển | Không cần cho fixture thuần Python này | Không đưa thêm vào cả hai stage |
| Bộ test, tài liệu phát triển, cache, wheelhouse công cụ | Phục vụ phát triển hoặc đóng gói | Không chuyển vào runtime |
| `demo.txt` | Dữ liệu minh họa mặc định | Chuyển rõ ràng, chỉ đọc |
| Log stdout/stderr, thông tin phiên bản, hồ sơ nguồn gốc | Chẩn đoán và truy vết | Bảo toàn, không coi là rác |

Bảng trên là quyết định cho **fixture này**, không phải danh sách xóa chung. Chẳng hạn CLI xử lý ảnh có thể cần thư viện ảnh native; dịch vụ HTTPS có thể cần bộ chứng thư; ứng dụng dùng múi giờ địa phương có thể cần dữ liệu múi giờ. Chưa có bằng chứng thì chưa bỏ.

## Sản phẩm mẫu: fixture ngoại tuyến tự chứa

Nhóm học tập sở hữu mã và dữ liệu sau. Tệp đầu vào không chứa thông tin riêng tư. Ứng dụng không có phụ thuộc Python bên thứ ba ở runtime.

Cây dưới đây là **cấu trúc thiết kế trong tài liệu**, không phải các tệp đã được tạo:

```text
counting-cli/
├── Dockerfile
├── .dockerignore
├── pyproject.toml
├── build-tools.lock
├── wheelhouse/
│   ├── setuptools-75.6.0-py3-none-any.whl
│   └── wheel-0.45.1-py3-none-any.whl
├── src/
│   └── counting_cli/
│       ├── __init__.py
│       └── __main__.py
└── input/
    └── demo.txt
```

Wheelhouse được giả định là kho đầu vào ngoại tuyến đã có, được chủ dự án duyệt. Bài học không yêu cầu tải các tệp này. Việc có tên trong cây không chứng minh đã có tệp đúng nội dung.

### Metadata và mã nguồn

`pyproject.toml`:

```toml
[build-system]
requires = ["setuptools==75.6.0", "wheel==0.45.1"]
build-backend = "setuptools.build_meta"

[project]
name = "counting-cli"
version = "0.1.0"
description = "Owned offline text-counting training fixture"
requires-python = ">=3.12,<3.13"
dependencies = []

[tool.setuptools.packages.find]
where = ["src"]
include = ["counting_cli*"]
```

Hai bảng `build-system` và `project` tách yêu cầu tạo gói khỏi metadata ứng dụng. Đặt backend vào `dependencies` sẽ biến công cụ build thành phụ thuộc runtime không cần thiết. Cấu hình tìm package giới hạn ở `src`. [Setuptools: cấu hình pyproject.toml](https://setuptools.pypa.io/en/stable/userguide/pyproject_config.html)

`src/counting_cli/__init__.py`:

```python
"""CLI ngoại tuyến thuộc quyền quản lý của nhóm học tập."""
```

`src/counting_cli/__main__.py`:

```python
import argparse
import json
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Đếm dòng trong tệp UTF-8.")
    parser.add_argument("input", type=Path)
    args = parser.parse_args()

    try:
        lines = args.input.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        print(f"Không đọc được dữ liệu: {exc}", file=sys.stderr)
        return 2

    result = {
        "lines": len(lines),
        "nonempty": sum(bool(line.strip()) for line in lines),
    }
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

`input/demo.txt` có đúng nội dung sau, gồm một dòng rỗng ở vị trí thứ hai và ký tự xuống dòng cuối tệp:

```text
một

hai
ba
```

Từ mã nguồn và dữ liệu có thể **suy luận** kết quả dự kiến là `{"lines": 4, "nonempty": 3}`, mã thoát 0. Đây không phải kết quả chạy thực tế. Nhánh lỗi đọc tệp dự kiến ghi stderr và trả 2; không thay bằng thông báo thành công.

### Hợp đồng đầu-cuối và phân tích thiết kế

Kịch bản bắt đầu từ mã CLI, metadata, hai wheel công cụ đã khóa và tệp `demo.txt` ở trên. Bản thiết kế Dockerfile ở mục tiếp theo mô tả việc tạo wheel, cài vào `/runtime`, rồi chuyển vùng đó cùng dữ liệu sang base runtime độc lập. Sản phẩm của bài là bộ thiết kế và hồ sơ kiểm kê dự kiến, không phải image đã tạo. Khi đọc entrypoint và dữ liệu mặc định, người rà soát đối chiếu đầu ra JSON cùng mã thoát dự kiến nêu trên.

Ba lựa chọn quyết định ranh giới này:

1. **Wheel thay vì môi trường laptop:** Giới hạn artifact ứng dụng và giữ metadata phân phối; không kéo theo đường dẫn, symlink hay gói phát triển của máy tác giả.
2. **Vùng cài riêng thay vì cả hệ Python của builder:** `/runtime` làm rõ tập chuyển giao, còn interpreter và thư viện nền thuộc base runtime phải có bằng chứng riêng.
3. **CLI đọc dữ liệu, không cung cấp dịch vụ:** `python -m counting_cli` dùng interpreter của runtime, tệp mẫu chỉ đọc và stdout/stderr giữ hợp đồng quan sát; không cần cổng mạng hoặc máy chủ web.

Trường hợp biên: với tệp rỗng hợp lệ, đọc mã cho kết quả dự kiến `{"lines": 0, "nonempty": 0}` và mã thoát 0. Với tệp không tồn tại hoặc không giải mã được UTF-8, nhánh ngoại lệ trả 2 và ghi lỗi lên stderr; không có JSON thống kê thành công. Các kết quả này chỉ được suy luận, không được tạo bằng thực thi trong bài.

### Khóa đầu vào công cụ, không gán nhãn “mới nhất”

Fixture chọn cố định hai phiên bản cũ để minh họa kiểm soát đầu vào, **không khuyến nghị dùng nguyên các phiên bản này cho sản phẩm hiện tại**. Trước một quy trình đóng gói được phê duyệt riêng, chủ dự án cần rà soát và thay chúng theo chính sách cập nhật.

Nội dung thiết kế của `build-tools.lock`:

```text
setuptools==75.6.0 --hash=sha256:ce74b49e8f7110f9bf04883b730f4765b774ef3ef28f722cce7c273d253aaf7d
wheel==0.45.1 --hash=sha256:708e7481cc80179af0e556bbf0cc00b8444c7321e2700b8d8580231d13017248
```

Các hash trên tương ứng **wheel** được liệt kê trên trang phát hành, không phải hash của sdist cùng phiên bản. Tra được hash chỉ xác minh thông tin công bố; chưa xác minh byte của kho ngoại tuyến và không phải chứng nhận gói an toàn. [Setuptools 75.6.0: release files](https://pypi.org/project/setuptools/75.6.0/), [Wheel 0.45.1: release files](https://pypi.org/project/wheel/0.45.1/)

Nếu đổi backend hoặc thêm plugin, phải khóa cả tập phụ thuộc bắc cầu của công cụ. Không âm thầm bổ sung nguồn tải khi wheelhouse thiếu tệp.

## Bản thiết kế Dockerfile nhiều giai đoạn

### Điều kiện đầu vào

Bản thiết kế nhắm CPython 3.12 trên Linux, Debian Bookworm, một kiến trúc đích xác định. Hai stage phải dùng cùng base đã duyệt cho cùng nền tảng.

`PYTHON_BASE` là tham số **bắt buộc**, cố ý không có giá trị mặc định. Hồ sơ dự án phải cung cấp tham chiếu image có digest thực và nền tảng tương ứng. Dạng minh họa là `python:3.12-slim-bookworm@sha256:<DIGEST_DA_DUYET>`; chuỗi chứa dấu ngoặc nhọn không phải tham chiếu có thể sử dụng. Không có digest thật trong bài, không có yêu cầu tra registry hay pull.

Tag có thể đổi nội dung; digest cố định nhận diện nội dung đã chọn nhưng không tự nhận bản vá mới. Cần quy trình duyệt cập nhật digest. [Docker: pin base image versions](https://docs.docker.com/build/building/best-practices/#pin-base-image-versions)

Tài liệu Python Official Image mô tả biến thể `slim` không chứa đầy đủ gói Debian phục vụ biên dịch extension. Vì fixture thuần Python, ta không cần đưa toolchain native vào builder. Không suy ra mọi ứng dụng đều thích hợp với `slim`. [Python Official Image: image variants](https://github.com/docker-library/docs/blob/master/python/README.md#image-variants)

### Dockerfile để đọc và phân tích, không thực thi

```dockerfile
# Bản thiết kế tĩnh; PYTHON_BASE phải được chủ dự án cung cấp.
ARG PYTHON_BASE

FROM ${PYTHON_BASE} AS wheel-builder
WORKDIR /work

COPY build-tools.lock /inputs/build-tools.lock
COPY wheelhouse/ /inputs/wheelhouse/

RUN --network=none python -m pip --isolated --disable-pip-version-check install \
    --no-index --find-links=/inputs/wheelhouse --only-binary=:all: \
    --no-cache-dir --require-hashes -r /inputs/build-tools.lock

COPY pyproject.toml ./
COPY src/ ./src/

RUN --network=none python -m pip --isolated --disable-pip-version-check wheel \
    --no-index --no-deps --no-build-isolation --no-cache-dir \
    --wheel-dir=/out .

RUN --network=none python -m pip --isolated --disable-pip-version-check install \
    --no-index --no-deps --no-compile --no-cache-dir \
    --target=/runtime /out/counting_cli-0.1.0-py3-none-any.whl

FROM ${PYTHON_BASE} AS runtime
LABEL org.opencontainers.image.title="counting-cli" \
      org.opencontainers.image.version="0.1.0" \
      org.opencontainers.image.description="Owned offline training CLI"

ENV PYTHONPATH=/opt/app \
    PYTHONNOUSERSITE=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /opt/app
COPY --from=wheel-builder /runtime/ /opt/app/
COPY --chmod=0444 input/demo.txt /data/demo.txt

USER 10001:10001
ENTRYPOINT ["/usr/local/bin/python", "-m", "counting_cli"]
CMD ["/data/demo.txt"]
```

Đây là cú pháp dành cho Dockerfile frontend/BuildKit có hỗ trợ các tùy chọn được dùng và đã có sẵn trong môi trường đóng gói được duyệt. Bài cố ý không thêm chỉ thị frontend cần phân giải từ bên ngoài.

`RUN --network=none` giới hạn mạng của từng lệnh build; không bao phủ việc phân giải base image hoặc frontend. `USER` đặt UID/GID mặc định. `COPY --chmod` đặt quyền cho tệp mẫu. Không có `EXPOSE` vì đây không phải dịch vụ. [Dockerfile reference: RUN network, COPY, USER, ENTRYPOINT](https://docs.docker.com/reference/dockerfile/)

### Đọc đường đi của artifact

1. **Nhập công cụ trước nguồn.** Wheelhouse và lock là đầu vào của builder. Việc thay mã CLI không làm thay nội dung hai đầu vào này; chúng vẫn có thể được tận dụng trong chiến lược cache của một quy trình khác. Cache không phải bằng chứng đúng đắn.
2. **Tạo wheel từ nguồn.** `pip wheel` tạo gói wheel. Khi dùng `--no-build-isolation`, backend và yêu cầu build phải có sẵn; tắt isolation không có nghĩa là tự cài đủ công cụ. [pip wheel](https://pip.pypa.io/en/stable/cli/pip_wheel/)
3. **Cài wheel vào vùng chuyển giao riêng.** `--target=/runtime` tách gói ứng dụng khỏi nơi công cụ được cài. `--no-deps` chỉ phù hợp vì fixture khai báo không có phụ thuộc runtime. Với ứng dụng thật có phụ thuộc, cần đủ wheel đã khóa cho toàn bộ tập đó. [pip install: target và dependency options](https://pip.pypa.io/en/stable/cli/pip_install/)
4. **Chỉ sao chép vùng đã cài.** Runtime lấy `/runtime/`, không lấy `/work`, `/out`, `/inputs` hay toàn bộ `/usr/local` của builder.
5. **Dùng interpreter của base runtime.** `python -m counting_cli` tránh phụ thuộc vào wrapper console script trỏ về đường dẫn interpreter của builder. `PYTHONPATH` chỉ đến gói trong `/opt/app`.
6. **Giữ quyền chỉ đọc cho mã và dữ liệu.** Bản thiết kế không trao quyền sở hữu mã cho UID chạy ứng dụng. Hồ sơ quyền phải chứng minh UID 10001 có quyền đọc tệp và đi qua các thư mục cha. Không cần cấp quyền ghi vào gói để tạo bytecode.

`--no-index` không truy vấn package index; `--find-links` ở đây chỉ là thư mục cục bộ. Không đặt URL hoặc yêu cầu tham chiếu trực tiếp từ xa trong lock. `--no-compile` tránh tạo bytecode khi cài gói vào vùng chuyển giao. [pip install: options](https://pip.pypa.io/en/stable/cli/pip_install/)

Lưu ý: **các bước tạo wheel và cài gói có thực thi công cụ và backend** nếu sau này được chạy trong một quy trình riêng. Chúng không phải phép đọc tĩnh và không được thực thi trong bài này. Backend cũng chỉ được lấy từ nguồn đã duyệt.

### Giới hạn của cách cài vào target

Đây không phải công thức cho mọi package Python. Fixture không có console script, plugin, thư viện native hay data file cần cài ra ngoài package. Vì thế việc đặt gói vào `/opt/app` khá rõ ràng.

Nếu dự án có console script, phải giữ wrapper, interpreter trong shebang và quyền thực thi phù hợp. Nếu dùng tài nguyên ngoài package hoặc file `.pth`, cần kiểm tra cơ chế khám phá tương ứng; chỉ đặt `PYTHONPATH` không thay thế mọi hành vi của một môi trường cài đặt đầy đủ.

Không dùng `COPY /runtime/counting_cli` rồi bỏ thư mục `.dist-info` chỉ vì ứng dụng “có vẻ vẫn import được”. Đó là mất dữ liệu kiểm kê, không phải tối ưu có cơ sở.

## Giới hạn build context, không sao chép cả repository

`COPY . .` dễ mang theo virtualenv của máy phát triển, lịch sử Git, log hoặc dữ liệu không liên quan. Các lệnh `COPY` cụ thể trong ví dụ thể hiện rõ đầu vào.

Một `.dockerignore` minh họa:

```text
.git
.venv
venv
__pycache__
**/__pycache__
*.py[cod]
**/*.py[cod]
.pytest_cache
.mypy_cache
.ruff_cache
tests/
docs/
dist/
build/
*.egg-info
**/*.egg-info
.env
.env.*
*.log
```

Danh sách này không loại `wheelhouse/`, `build-tools.lock`, `pyproject.toml`, `src/` hay `input/`, vì bản thiết kế cần chúng. Với dự án có tài liệu hoặc license được khai báo làm đầu vào build, phải giữ các tệp cần thiết đó.

`.dockerignore` lọc nội dung context trước khi chuyển cho builder. Nó khác ranh giới stage, vốn quyết định thứ được đưa vào image cuối. Cần cả hai lớp kiểm soát, cùng việc duyệt nội dung tệp được phép đưa vào. [Docker: .dockerignore files](https://docs.docker.com/build/concepts/context/#dockerignore-files)

Không đưa bí mật vào context để rồi trông chờ stage cuối không lấy chúng. Tối giản runtime không xử lý được mọi vấn đề của đầu vào build.

## Hồ sơ kiểm kê tĩnh: chứng minh được đến đâu?

Không có image nào được tạo trong bài. Vì vậy chỉ được nói **dự kiến theo thiết kế**, không được viết “đã kiểm tra image không có compiler” hoặc báo một dung lượng đo được.

Gọi:

- `B`: toàn bộ tệp, package, quyền và metadata của base runtime theo digest/nền tảng đã duyệt.
- `A`: tập tệp ứng dụng đã cài trong vùng `/runtime`.
- `D`: tệp dữ liệu mẫu.
- `M`: cấu hình image và thư mục do các chỉ thị khai báo tạo ra.

Mô hình runtime cần đối chiếu là `B + A + D + M`. Tập này không phải tổng số byte đơn giản vì có thể có đường dẫn chồng lấp, thư mục và metadata.

### Kiểm kê vùng ứng dụng dự kiến

```text
/opt/app/counting_cli/__init__.py
/opt/app/counting_cli/__main__.py
/opt/app/counting_cli-0.1.0.dist-info/METADATA
/opt/app/counting_cli-0.1.0.dist-info/WHEEL
/opt/app/counting_cli-0.1.0.dist-info/RECORD
/opt/app/counting_cli-0.1.0.dist-info/* (metadata bổ sung tùy installer)
/data/demo.txt
```

Wildcard ở dòng metadata bổ sung cho biết có thể có metadata do installer tạo như `INSTALLER`, `REQUESTED`, `direct_url.json` hoặc dữ liệu giấy phép tùy gói và công cụ. Dòng này là ký hiệu nhóm tệp cần đối chiếu, không phải một đường dẫn tệp thực. Đây không phải allowlist hoàn chỉnh để xóa những gì chưa liệt kê.

Trong hồ sơ kiểm kê thực, mỗi mục cần đường dẫn đầy đủ, loại tệp, kích thước, hash nếu có, quyền, chủ sở hữu và nguồn sinh. Đối chiếu danh sách thành viên wheel với `RECORD` và với vùng đã cài. Kiểm tra symlink và đích của nó, không chỉ tên tệp.

### Ranh giới cần rà bằng mắt

| Vị trí | Kết luận từ Dockerfile | Điều vẫn cần bằng chứng |
|---|---|---|
| `/work` | Không có lệnh chuyển từ builder sang runtime | Không đồng nghĩa base không có đường dẫn trùng tên |
| `/inputs/wheelhouse` | Không chuyển kho công cụ | Cần danh sách vùng `A` để phát hiện gói nhầm nội dung |
| `/out/*.whl` | Wheel trung gian không được chép vào runtime | Cần kiểm kê image nếu muốn kết luận toàn cục |
| `/opt/app` | Chỉ nhận vùng gói đã cài | Nội dung và quyền thực tế của vùng chuyển giao |
| Python, libc, pip và công cụ vốn có trong base | Vẫn thuộc `B` | Inventory của base theo đúng digest và nền tảng |
| Metadata, giấy phép, thông tin nguồn gốc | Thiết kế chủ trương giữ | Phải kiểm tra thực sự có đủ và không chứa bí mật |

**Không tuyên bố runtime không có pip.** Base Python có thể đã chứa pip; Dockerfile này không loại nó. Tương tự, việc không cài compiler mới không chứng minh base không có compiler. Muốn loại một thành phần vốn ở base, nên đánh giá một base khác được quản lý riêng với inventory rõ ràng, thay vì sửa xóa tùy tiện trong bài này.

## Tương thích quan trọng hơn số megabyte

### Wheel không thay thế Python

Wheel chứa gói đã đóng gói, không mặc nhiên là chương trình độc lập kèm interpreter. Fixture vẫn cần CPython và thư viện chuẩn để chạy `argparse`, `json`, `pathlib` cùng các phụ thuộc của chúng.

Tên wheel dự kiến `counting_cli-0.1.0-py3-none-any.whl` có ba phần tag `py3-none-any`: Python 3, không yêu cầu ABI đặc thù, không gắn một nền tảng cụ thể. Tuy nhiên metadata `Requires-Python: >=3.12,<3.13` còn giới hạn phiên bản. Không được nhìn chữ `any` rồi kết luận package chạy trên mọi Python. [PyPA: Platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/), [PyPA: Requires-Python](https://packaging.python.org/en/latest/specifications/core-metadata/#requires-python)

### Bảng bằng chứng tương thích

| Trục | Điều kiện thiết kế của fixture | Bằng chứng tĩnh cần lưu |
|---|---|---|
| Interpreter | CPython 3.12 ở cả hai stage | Hồ sơ base, đường dẫn interpreter và metadata phiên bản |
| Nền tảng | Cùng một Linux platform đích, thí dụ linux/amd64 | Manifest descriptor của base và nền tảng artifact tương ứng |
| ABI gói ứng dụng | Thuần Python, không extension | Tag wheel, `WHEEL`, danh sách thành viên và nguồn package |
| Phụ thuộc Python | Không có phụ thuộc runtime ngoài thư viện chuẩn | `METADATA` không có `Requires-Dist` ngoài dự kiến, mã import đã duyệt |
| libc và thư viện nền | Theo base Bookworm đã duyệt | Inventory hệ điều hành và bản kê phụ thuộc thư viện đã cung cấp |
| Đường dẫn, quyền | Interpreter tồn tại; UID 10001 đọc được mã/dữ liệu | Bản kê tệp, quyền và đích symlink |
| Tài nguyên | Mã gói và một tệp UTF-8 mẫu | Bản kê package data, hash và sơ đồ vị trí tệp |
| Khả năng quan sát | stdout, stderr, mã thoát được giữ | Nguồn mã, cấu hình entrypoint và chính sách ghi nhận đầu ra |

Cùng digest của một image index đa nền tảng chưa đủ để khẳng định hai stage chọn cùng kiến trúc: cần lưu descriptor của manifest nền tảng đích. Trong bài này không tra registry để lấy các bằng chứng còn thiếu. [Docker: cấu trúc image đa nền tảng](https://docs.docker.com/build/building/multi-platform/#difference-between-single-platform-and-multi-platform-images)

### Nếu có extension native trong một dự án khác

Compiler và header thường chỉ phục vụ build, nhưng tệp `.so` tạo ra có thể vẫn cần shared library ở runtime. Không được loại một thư viện chỉ vì tên gói không nằm trong danh sách `import`.

Hồ sơ rà soát cần bao gồm kiến trúc ELF, ABI Python, tên thư viện liên kết, dynamic loader và nơi cung cấp từng thư viện. Chỉ đọc bản kê tĩnh đã được cung cấp; nếu chưa có thì ghi thiếu bằng chứng. Không chạy chương trình hay lệnh nạp binary để đoán phụ thuộc trong bài này.

Đặc biệt, Python Official Image ghi rõ biến thể Alpine dùng musl thay vì glibc. Vì vậy không tự đổi runtime từ Bookworm sang Alpine chỉ để giảm dung lượng khi artifact chưa có bằng chứng tương thích. [Python Official Image: Alpine variant](https://github.com/docker-library/docs/blob/master/python/README.md#pythonversion-alpine)

### Vì sao không sao chép virtualenv từ laptop?

Virtualenv thường chứa đường dẫn tới Python nền, symlink và script có shebang tuyệt đối. Tài liệu Python 3.12 không coi virtualenv là thứ di chuyển/sao chép tùy ý; khuyến nghị tái tạo ở vị trí đích. [Python 3.12: venv](https://docs.python.org/3.12/library/venv.html)

Sao chép một virtualenv giữa hai stage được kiểm soát giống nhau vẫn cần chứng minh interpreter, đường dẫn và thư viện nền khớp. Nó không tương đương chép `.venv` từ Windows hoặc macOS sang Linux. Bài chọn wheel và vùng cài riêng để tránh phụ thuộc vào cấu trúc môi trường phát triển.

## Giảm thành phần mà vẫn giữ khả năng vận hành

Có thể giảm **những gì đưa thêm vào runtime** theo thứ tự:

1. Không chuyển cả repository hoặc thư mục home.
2. Chỉ cài gói runtime, không cài nhóm phát triển và build thêm vào vùng chuyển giao.
3. Không chuyển wheel trung gian và cache công cụ.
4. Chọn base phù hợp sau khi rà tương thích và inventory.
5. Chỉ xem xét loại bỏ sâu hơn khi có bằng chứng chức năng, giấy phép và vận hành không bị mất.

Không xóa hàng loạt `/usr/lib`, `/usr/local/lib`, toàn bộ thư viện chuẩn, thư viện dùng chung hoặc chứng thư. Chưa dùng trong một đầu vào mẫu không chứng minh không cần trong mọi trường hợp được hỗ trợ.

### Layer và dung lượng

Xóa một tệp đã được chép ở layer trước thường chỉ làm nó không xuất hiện trong góc nhìn hệ tệp cuối, chứ không lấy lại byte đã có trong layer trước đó. Đây là lý do thiết kế “không đưa vào stage cuối” thường rõ ràng hơn “đưa vào rồi xóa”. [Docker: image layers](https://docs.docker.com/get-started/docker-concepts/building-images/understanding-image-layers/)

Không so sánh lẫn lộn:

- Kích thước các layer nén để phân phối.
- Kích thước giải nén của nội dung image.
- Dung lượng trên máy có chia sẻ layer.
- Writable layer và dữ liệu ứng dụng tạo ra sau này.

Bài không có số đo thực tế ở bất kỳ nhóm nào. Bớt thành phần là mục tiêu kiểm soát phạm vi, không phải cam kết về một tỷ lệ giảm dung lượng hay an toàn tuyệt đối.

### Bảo toàn sự minh bạch

- Giữ version, metadata phân phối, giấy phép và thông báo bản quyền theo yêu cầu của từng thành phần.
- Giữ inventory/SBOM và hồ sơ nguồn gốc gắn với digest artifact trong hồ sơ phát hành của chủ dự án. Không bắt buộc nhét toàn bộ hồ sơ vào image, nhưng không được làm mất liên kết.
- Không đổi tên gói, bỏ metadata hoặc tắt log chỉ để danh sách thành phần trông ngắn hơn.
- Không giấu lỗi qua mã thoát 0. CLI mẫu vẫn để lỗi trên stderr.
- Không cần thêm shell/công cụ chẩn đoán lớn vào runtime chỉ để bù cho hồ sơ thiếu. Có thể giữ tài liệu và bằng chứng chẩn đoán ở nơi người vận hành được phép truy cập.

Tối giản là giảm phần không cần cho hợp đồng vận hành đã thống nhất, không phải làm ứng dụng khó quan sát hay khó kiểm kê.

## Lỗi thường gặp và cách sửa

| Thiết kế sai | Vì sao chưa đạt | Hướng sửa trên tài liệu |
|---|---|---|
| `FROM wheel-builder AS runtime` | Kế thừa cả builder | Bắt đầu từ base runtime độc lập |
| Chép toàn bộ `/usr/local` của builder | Có thể kéo theo pip, backend và gói công cụ | Chuyển riêng vùng artifact, giữ base runtime có inventory |
| `COPY . /app` rồi xóa test ở bước sau | Mở rộng context và có thể giữ byte ở layer cũ | COPY đầu vào cụ thể và dùng .dockerignore phù hợp |
| `--no-deps` cho ứng dụng có phụ thuộc | Runtime thiếu gói cần thiết | Khóa và kiểm kê toàn bộ phụ thuộc runtime trước |
| Chép wheel vào `scratch` | Không có interpreter và thư viện cần thiết | Giữ một runtime Python đầy đủ theo phạm vi |
| Dùng wheel native của amd64 cho arm64 | Không khớp kiến trúc | Dừng chấp nhận artifact, cần bằng chứng đúng nền tảng |
| Đổi sang Alpine mà giữ artifact native cũ | Có thể không khớp libc | Đánh giá lại artifact và runtime, không đoán tương thích |
| Xóa `.dist-info` hoặc giấy phép | Mất dấu vết phiên bản và nghĩa vụ đi kèm | Giữ metadata và giấy phép trong bản kê |
| Tuyên bố “không còn compiler” chỉ từ Dockerfile | Chưa kiểm kê thành phần vốn trong base | Ghi giới hạn kết luận và yêu cầu bằng chứng `B` |

## Bài thực hành

Tất cả bài dưới đây độc lập, chỉ xử lý dữ kiện trên giấy hoặc trong câu trả lời. Không tạo tệp, không chạy mã, không build/pull/cài gói, không truy cập registry hay dịch vụ bên ngoài. Mọi kết quả chức năng phải ghi là dự kiến từ đọc mã.

### Bài 1. Phân loại đầu vào và vùng chuyển giao

**Đầu vào:** Một CLI thuần Python không có phụ thuộc runtime bên thứ ba. Danh sách gồm `setuptools` cài thêm, wheel ứng dụng trong `/out`, gói `counting_cli` đã cài trong `/runtime`, metadata `.dist-info` đi kèm, CPython của base, thư viện chuẩn của base, `demo.txt`, và bộ test của repository.

**Yêu cầu đầu ra:** Lập bảng tám dòng, mỗi dòng ghi vai trò và quyết định giữ ở builder, chuyển có chọn lọc sang runtime hoặc giữ từ base runtime. Nêu chính xác hai nguồn được `COPY` sang stage cuối và giải thích vì sao không chép wheel trung gian.

### Bài 2. Đọc hợp đồng lỗi và trường hợp biên

**Đầu vào:** Dùng đúng mã `__main__.py` của sản phẩm mẫu. Hồ sơ có hai ca độc lập: E là tệp có độ dài 0 byte và quyền đọc hợp lệ; U là tệp chứa một byte `0xFF`, không phải UTF-8 hợp lệ, đường dẫn và quyền đọc đều hợp lệ.

**Yêu cầu đầu ra:** Với từng ca, ghi stdout dự kiến, stderr dự kiến ở mức tiền tố thông báo và mã thoát. Giải thích ca nào tạo JSON và ca nào không; không bịa thông báo lỗi chi tiết phụ thuộc hệ thống.

### Bài 3. Rà soát thay đổi làm lệch hợp đồng

**Đầu vào:** Một đề xuất sửa fixture có ba thay đổi: thêm `Requires-Dist: text-tools==1.0` vào metadata ứng dụng nhưng không cung cấp wheel phụ thuộc; vẫn giữ `--no-deps`; và đổi lệnh chuyển giao thành chỉ lấy `/runtime/counting_cli`, bỏ `.dist-info`. Tên gói phụ thuộc là dữ kiện giả định, không phải yêu cầu tìm hoặc cài sản phẩm.

**Yêu cầu đầu ra:** Viết phiếu rà soát có hai vấn đề độc lập: tính đầy đủ của phụ thuộc runtime và tính đầy đủ của metadata. Với mỗi vấn đề, ghi hệ quả, bằng chứng đang thiếu và điều kiện sửa để có thể duyệt lại. Không tự kết luận CLI đã lỗi khi chưa có thực thi.

### Bài 4. Thiết kế cổng nghiệm thu bằng chứng tĩnh

**Đầu vào:** Một hồ sơ khác xác nhận hai stage dùng CPython 3.12, cùng descriptor Linux/amd64 và digest base đã duyệt; wheel thuần Python có `Requires-Python: >=3.12,<3.13`, không có `Requires-Dist`; vùng chuyển giao gồm mã, `.dist-info` và giấy phép; entrypoint dùng Python của base. Hồ sơ **chưa có inventory đầy đủ của base, bản kê quyền/symlink và bất kỳ kết quả chạy hoặc số đo dung lượng nào**.

**Yêu cầu đầu ra:** Tạo bảng sáu tiêu chí gồm nhận diện base/nền tảng, tương thích Python, phụ thuộc và metadata ứng dụng, nội dung base, quyền truy cập, bằng chứng chức năng/dung lượng. Mỗi dòng đánh dấu “đủ cho kết luận tĩnh đã nêu” hoặc “thiếu bằng chứng”, nêu giới hạn kết luận và tài liệu cần bổ sung. Kết thúc bằng quyết định có điều kiện, không công bố đã nghiệm thu image thực tế và không đề xuất thực thi trong bài.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.**

| Thành phần | Vai trò và quyết định |
|---|---|
| `setuptools` cài thêm | Công cụ build, chỉ giữ ở builder |
| Wheel trong `/out` | Artifact trung gian dùng để cài, không chuyển nguyên wheel |
| `counting_cli` trong `/runtime` | Mã ứng dụng, chuyển cùng vùng cài |
| `.dist-info` trong `/runtime` | Metadata ứng dụng, chuyển cùng mã |
| CPython của base | Interpreter, giữ từ base runtime độc lập |
| Thư viện chuẩn của base | Phụ thuộc thực thi Python, giữ từ base runtime |
| `demo.txt` | Dữ liệu mẫu, chuyển riêng dưới quyền chỉ đọc |
| Bộ test repository | Dữ liệu phát triển, không chuyển cho hợp đồng CLI này |

Hai nguồn chuyển sang stage cuối là `/runtime/` từ builder và `input/demo.txt` từ context. Runtime dùng vùng đã cài nên không cần bản wheel lưu trữ trong `/out`; vẫn giữ metadata để kiểm kê và nhận diện gói.

**Bài 2.** E dự kiến in `{"lines": 0, "nonempty": 0}` trên stdout, không ghi stderr và trả 0, vì `splitlines()` của chuỗi rỗng cho danh sách rỗng. U dự kiến không in JSON trên stdout, ghi thông báo bắt đầu bằng `Không đọc được dữ liệu:` trên stderr và trả 2, vì lỗi giải mã thuộc `UnicodeError` được bắt trong mã. Không suy diễn một phép đo hay kết quả chạy từ hai dự kiến này.

**Bài 3.** Vấn đề phụ thuộc: `--no-deps` không tự bổ sung `text-tools`, trong khi `Requires-Dist` mới thay đổi hợp đồng runtime. Thiếu tập wheel ngoại tuyến đã khóa, metadata phụ thuộc bắc cầu và bản kê vùng cài đầy đủ; cần hồ sơ xác nhận toàn bộ phụ thuộc hợp lệ được đưa vào vùng chuyển giao trước khi duyệt lại. Không thêm nguồn tải từ xa để bù. Vấn đề metadata: chỉ chép thư mục mã bỏ mất `.dist-info`, làm mất thông tin phiên bản/yêu cầu Python và kiểm kê. Cần khôi phục việc chuyển toàn vùng cài đã duyệt, đối chiếu thành viên, `RECORD` và giấy phép; mã có thể import được cũng chưa chứng minh tính đầy đủ này.

**Bài 4.**

| Tiêu chí | Đánh giá từ dữ kiện | Giới hạn và tài liệu cần bổ sung |
|---|---|---|
| Nhận diện base/nền tảng | Đủ cho kết luận tĩnh đã nêu | Đã có digest và descriptor trùng nhau; giữ hồ sơ này, không suy ra inventory |
| Tương thích Python | Đủ cho kết luận tĩnh đã nêu | 3.12 thỏa metadata của wheel thuần Python; chưa phải bằng chứng chạy |
| Phụ thuộc và metadata ứng dụng | Đủ cho kết luận tĩnh đã nêu | Không có phụ thuộc khai báo và giữ metadata/giấy phép; giới hạn trong bản kê được cung cấp |
| Nội dung base | Thiếu bằng chứng | Cần inventory đúng digest/nền tảng; chưa kết luận có hay không có pip/compiler |
| Quyền truy cập | Thiếu bằng chứng | Cần bản kê quyền, UID/GID, thư mục cha và đích symlink để đối chiếu UID 10001 |
| Chức năng/dung lượng | Thiếu bằng chứng | Chỉ lưu đầu ra suy luận; chưa có biên bản kiểm thử hoặc phép đo cùng định nghĩa kích thước |

Có thể duyệt ý đồ phân tách stage trong phạm vi hồ sơ đã cho, nhưng giữ điều kiện bổ sung các bằng chứng còn thiếu trước nghiệm thu artifact thực tế. Trong bài chỉ ghi nhận thiếu hụt, không tự tạo các bằng chứng bằng chạy công cụ.

</details>

## Câu hỏi tự kiểm tra

Không tạo file, không thực thi mã và không truy vấn hệ thống bên ngoài. Dùng riêng các dữ kiện dưới đây.

### Đề bài

Một nhóm đã đưa ra ba phương án cho cùng CLI mẫu:

- **A:** `FROM wheel-builder AS runtime`, sau đó đặt entrypoint.
- **B:** runtime dùng base đã duyệt giống nền tảng builder; chỉ lấy `/runtime` và `demo.txt` như thiết kế trong bài.
- **C:** runtime dùng `scratch`; chỉ chép wheel vào `/app`, entrypoint vẫn là Python.

Hồ sơ tĩnh đi kèm B ghi:

```text
Tên wheel: counting_cli-0.1.0-py3-none-any.whl
Requires-Python: >=3.12,<3.13
Requires-Dist: không có
Thành viên ứng dụng: counting_cli/*.py và counting_cli-0.1.0.dist-info/*
Compiler mới cài trong builder: không có
Inventory đầy đủ của base runtime: chưa cung cấp
Kết quả chạy ứng dụng: chưa có, không được tạo trong bài
```

Trả lời:

1. Phương án nào thể hiện đúng ranh giới build/runtime? Vì sao hai phương án còn lại chưa đạt?
2. Có thể khẳng định B không chứa pip hay compiler không?
3. Wheel có tag `py3-none-any` có được chấp nhận cho Python 3.11 không?
4. Nếu ai đó đề nghị bỏ `.dist-info`, cần phản hồi thế nào?
5. Nếu hồ sơ bổ sung một tệp native nhưng không có bản kê liên kết thư viện, việc chấp nhận runtime cần thay đổi ra sao?
6. Với tệp mẫu của bài, kết quả đầu ra nào được suy luận? Ghi rõ mức độ chắc chắn.

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **B đúng về cấu trúc**: runtime bắt đầu từ base độc lập và chỉ lấy vùng chuyển giao. A còn kế thừa builder; C thiếu interpreter/runtime cần thiết. B chưa phải artifact đã nghiệm thu.
2. **Không.** Chỉ biết không đưa thêm compiler theo mô tả; chưa có inventory base. Pip có thể có sẵn trong base.
3. **Không.** Metadata yêu cầu Python từ 3.12 đến trước 3.13; tag không xóa ràng buộc đó.
4. Giữ metadata để nhận diện phiên bản, kiểm kê và đối chiếu. Muốn giảm dung lượng phải chọn thành phần dư khác có bằng chứng.
5. Ghi nhận thiếu bằng chứng về ABI/nền tảng và thư viện liên kết; chưa chấp nhận kết luận đủ runtime. Không tự bỏ hay tự thêm thư viện theo phỏng đoán.
6. Dự kiến `{"lines": 4, "nonempty": 3}`, mã thoát 0 theo đọc mã và dữ liệu. Chưa có kết quả thực thi.

</details>

## Checklist nghiệm thu

Đây là checklist rà soát thiết kế; ô chưa đủ bằng chứng phải để trống, không coi là đã đạt vì Dockerfile trông hợp lý.

- [ ] Phạm vi xác nhận là CLI ngoại tuyến do nhóm sở hữu, không thêm cổng mạng, dịch vụ hoặc endpoint.
- [ ] Có tham chiếu base bằng digest thật đã duyệt và descriptor nền tảng thống nhất cho hai stage; không dùng chuỗi minh họa làm bằng chứng.
- [ ] Lock và wheelhouse ngoại tuyến được đối chiếu tên, phiên bản, hash và tập phụ thuộc công cụ; không có nguồn từ xa ẩn trong đầu vào.
- [ ] Runtime bắt đầu từ base độc lập, chỉ nhận `/runtime/` và dữ liệu đã chỉ định; không kế thừa builder hoặc chép toàn `/usr/local` của builder.
- [ ] Build context được giới hạn mà vẫn giữ đủ đầu vào build/giấy phép; bí mật, môi trường laptop và dữ liệu không liên quan không được đưa vào.
- [ ] Danh sách wheel, metadata và vùng cài khớp nhau, gồm `.dist-info`, giấy phép và toàn bộ phụ thuộc runtime đã khai báo.
- [ ] Hồ sơ tương thích đối chiếu Python, ABI, kiến trúc, libc và thư viện nền; mọi thành phần native thiếu bằng chứng đều được ghi là chưa đủ điều kiện.
- [ ] Inventory base đúng digest/nền tảng được lưu riêng, không suy ra sự vắng mặt của pip/compiler từ việc không cài thêm chúng.
- [ ] Bản kê quyền, UID/GID, thư mục cha và symlink chứng minh UID 10001 đọc mã/dữ liệu, dùng được interpreter và không cần ghi vào gói.
- [ ] Đầu ra dự kiến cho dữ liệu mẫu, tệp rỗng và lỗi đọc/UTF-8 được ghi rõ cùng stdout, stderr và mã thoát; không tắt lỗi hoặc đổi lỗi thành thành công.
- [ ] Hồ sơ nguồn gốc gắn được với artifact; mọi tuyên bố về chức năng và dung lượng phân biệt bằng chứng thực với suy luận, không ghi đã build/chạy/đo trong bài này.

## Kết luận

Ranh giới tốt nhất là một hợp đồng artifact nhỏ, rõ ràng: **builder tạo gói; runtime chỉ nhận phần đã chọn và giữ đủ môi trường để dùng gói đó**. Với CLI mẫu, wheel và vùng cài riêng giúp không kéo thêm backend, nguồn build và kho công cụ sang stage cuối.

Bằng chứng tĩnh có thể xác nhận ý đồ đóng gói, đường đi artifact và những chỗ thiếu thông tin. Nó không thay thế kiểm thử thực tế hoặc phép đo dung lượng. Khi chưa có inventory base hay bằng chứng tương thích, kết luận đúng là “chưa đủ bằng chứng”, không phải tiếp tục xóa để image trông nhỏ hơn.

## Tài liệu tham khảo

- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
  Tra cách tạo stage bằng `FROM`, đặt tên stage và chuyển artifact bằng `COPY --from` thay vì kế thừa builder.
- [Dockerfile reference](https://docs.docker.com/reference/dockerfile/)
  Tra ngữ nghĩa các chỉ thị `RUN`, `COPY`, `USER`, `ENTRYPOINT` và giới hạn mạng của từng bước build trong bản thiết kế.
- [pip install](https://pip.pypa.io/en/stable/cli/pip_install/)
  Tra `--target`, `--no-deps`, `--no-index`, `--find-links`, hash và các tùy chọn chi phối vùng cài, đầu vào ngoại tuyến.
- [PyPA: Platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/)
  Tra các trục Python, ABI và platform của tag wheel, không đánh đồng tag với việc đủ interpreter hoặc phụ thuộc hệ điều hành.
- [Python 3.12: venv](https://docs.python.org/3.12/library/venv.html)
  Tra cấu trúc và giới hạn di chuyển môi trường ảo, làm cơ sở không sao chép `.venv` từ laptop vào runtime.
