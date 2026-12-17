# Quản lý cấu hình, tham số và đường dẫn theo môi trường

Một phân tích có thể chạy đúng trên máy của người viết nhưng thất bại khi chuyển sang máy chủ, notebook dùng chung hoặc pipeline định kỳ. Nguyên nhân thường không nằm ở thuật toán: đường dẫn được viết cố định theo ổ đĩa cá nhân, tham số bị sửa trực tiếp trong notebook, dữ liệu đầu vào thay đổi mà không lưu phiên bản, hoặc môi trường chạy không được ghi nhận.

Muốn một kết quả có thể tái lập, cần biết chính xác **mã nào đã chạy, với cấu hình nào, trên dữ liệu nào, trong môi trường nào và tạo ra đầu ra nào**. Bài này tập trung vào cách tổ chức cấu hình, tham số và đường dẫn theo môi trường phát triển, kiểm thử và sản xuất; cách xác thực cấu hình trước khi chạy; và cách lưu dấu vết để một lần phân tích có thể được kiểm tra hoặc tái tạo.

Bài **“Quản lý cấu hình, tham số và đường dẫn theo môi trường”** thuộc chương **Tái lập và tự động hóa**, module **DATA_ANALYTICS**. Module chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

> **Dữ liệu, tên dự án, đường dẫn, môi trường, tham số và kết quả trong bài là ví dụ giả định để học tập.** Các đoạn Python, YAML và SQL là mã minh họa để người học thực hành; chưa được thực thi trong lượt soạn bài. Không có dữ liệu doanh nghiệp thật được truy xuất. Nội dung là bài Knowledge ở bước viết; QA học thuật và kiểm tra thực thi thuộc quy trình tiếp theo.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích vì sao cấu hình, tham số, đường dẫn và phiên bản dữ liệu là một phần của kết quả phân tích.
2. Phân biệt **tham số nghiệp vụ**, **tham số mô hình**, **tham số vận hành** và **thông tin môi trường**.
3. Tổ chức một cấu hình nền và các tệp ghi đè cho dev, staging và production.
4. Xác định thứ tự ưu tiên giữa cấu hình mặc định, cấu hình môi trường, biến môi trường và đối số dòng lệnh.
5. Đọc YAML an toàn, kiểm tra cấu trúc và xác thực kiểu dữ liệu trước khi chạy.
6. Phát hiện cấu hình sai, thiếu, không hợp lệ hoặc chứa khóa không được hỗ trợ.
7. Dùng đường dẫn tương đối dựa trên project root thay vì phụ thuộc thư mục làm việc hiện tại.
8. Phân biệt đường dẫn tệp cục bộ với URI của object storage hoặc nguồn dữ liệu từ xa.
9. Viết mã có thể chạy trên Windows, Linux và môi trường container mà không sửa thủ công từng đoạn.
10. Quản lý thông tin nhạy cảm bằng secret manager hoặc biến môi trường phù hợp.
11. Ghi lại tham số, random seed, mốc dữ liệu, phiên bản mã và môi trường chạy.
12. Tạo run ID, config fingerprint và manifest để truy vết một lần chạy.
13. Tránh ghi đè đầu ra của lần chạy trước và lưu kết quả theo cấu hình đã dùng.
14. Viết truy vấn SQL có tham số để tránh ghép chuỗi đầu vào trực tiếp.
15. Thiết kế pipeline có thể chạy lại, kiểm tra được và có quy tắc dừng khi cấu hình sai.
16. Xây dựng checklist bàn giao cấu hình từ máy cá nhân lên máy chủ.

## 2. Vì sao cấu hình là một phần của kết quả phân tích?

Giả sử hai nhà phân tích dùng cùng một file Python để tính tỷ lệ đặt chỗ thành công. Người thứ nhất lọc dữ liệu đến ngày 30/11, dùng cửa sổ chuyển đổi 7 ngày và loại giao dịch thử nghiệm. Người thứ hai lọc dữ liệu đến ngày 15/12, dùng cửa sổ 3 ngày và không loại giao dịch thử nghiệm. Cả hai có thể chạy mã không lỗi nhưng kết quả khác nhau.

Sự khác nhau có thể đến từ:

- **Dữ liệu:** nguồn, snapshot, partition, thời điểm trích xuất hoặc quy tắc cập nhật.
- **Tham số:** ngày bắt đầu/kết thúc, cửa sổ outcome, ngưỡng lọc, nhóm so sánh.
- **Môi trường:** thư viện, phiên bản Python, timezone, locale hoặc biến môi trường.
- **Đường dẫn:** trỏ tới hai file khác nhau dù tên file giống nhau.
- **Ngẫu nhiên:** seed, thứ tự dữ liệu hoặc cách lấy mẫu.
- **Mã:** commit khác nhau hoặc hàm đã được sửa sau lần chạy trước.

Một kết quả phân tích nên được hiểu là:

\[
\boxed{
Result=f(Code,\ Data,\ Config,\ Environment,\ Runtime)
}
\]

Nếu thiếu một thành phần, việc tái lập có thể thất bại. Lưu riêng file code chưa đủ; cần lưu cả cấu hình hiệu lực, định danh dữ liệu, môi trường và thông tin chạy.

### 2.1. Bốn loại cấu hình thường gặp

| Nhóm | Ví dụ | Thường thay đổi khi nào? |
| --- | --- | --- |
| **Tham số nghiệp vụ** | Cửa sổ booking 7 ngày, ngày cohort, thị trường, currency | Theo câu hỏi kinh doanh hoặc metric contract |
| **Tham số phân tích/mô hình** | Seed, số cụm tối thiểu, số bootstrap samples, regularization | Theo phương pháp hoặc thiết kế phân tích |
| **Tham số vận hành** | Log level, retry, batch size, timeout, output directory | Theo tải và môi trường chạy |
| **Cấu hình môi trường** | Input mount, database host, cloud bucket, secret provider | Theo dev/staging/production |

Không đưa mọi thứ vào một tệp duy nhất. Những giá trị có vòng đời và quyền sở hữu khác nhau nên được quản lý riêng.

### 2.2. Cấu hình khác dữ liệu

Cấu hình mô tả **cách xử lý dữ liệu**; nó không phải dữ liệu quan sát. Ví dụ:

- Cấu hình: outcome window = 7 ngày.
- Dữ liệu: request được tạo lúc nào, booking được xác nhận lúc nào.
- Kết quả: có booking hợp lệ trong 7 ngày hay không.

Không sửa dữ liệu để “khớp” tham số. Khi metric definition thay đổi, phải version cấu hình và tài liệu metric, rồi chạy lại trên dữ liệu phù hợp.

## 3. Thiết kế cấu trúc dự án

Một dự án phân tích đặt chỗ giả định có thể tổ chức như sau:

~~~text
booking-analytics/
├── config/
│   ├── base.yml
│   ├── dev.yml
│   ├── staging.yml
│   └── prod.yml
├── src/
│   └── booking_analytics/
│       ├── config.py
│       ├── paths.py
│       └── pipeline.py
├── notebooks/
├── data/
│   ├── sample/
│   ├── raw/
│   └── processed/
├── artifacts/
├── runs/
├── tests/
├── .env.example
├── .gitignore
├── pyproject.toml
└── README.md
~~~

Vai trò của các thư mục:

- **config/** chứa cấu hình mặc định và phần ghi đè theo môi trường.
- **src/** chứa logic nạp, xác thực cấu hình, xử lý đường dẫn và pipeline.
- **notebooks/** dùng để khám phá và thử nghiệm; logic ổn định nên chuyển vào module.
- **data/** phân biệt dữ liệu mẫu, raw và processed; dữ liệu nhạy cảm không tự động đưa vào Git.
- **artifacts/** lưu báo cáo và biểu đồ do người dùng chủ động quản lý.
- **runs/** lưu đầu ra theo từng lần chạy và manifest.
- **tests/** kiểm tra cấu hình, metric và các giả định quan trọng.
- **.env.example** mô tả tên biến cần có cùng giá trị giả, không chứa credential thật.
- **.gitignore** loại các file tạm, secret, dữ liệu riêng và output lớn khỏi Git.

Cấu trúc có thể thay đổi theo tổ chức, nhưng phải có một **project root** rõ ràng và quy tắc xác định đường dẫn nhất quán.

## 4. Tách cấu hình nền và cấu hình theo môi trường

### 4.1. Tệp cấu hình nền

Ví dụ config/base.yml:

~~~yaml
app:
  name: booking_conversion_analysis
  environment: dev
  timezone: UTC
  random_seed: 20261215

data:
  input: data/sample/booking_requests.parquet
  output_dir: artifacts
  as_of_utc: "2026-12-01T00:00:00Z"

analysis:
  outcome_window_days: 7
  sample_fraction: 1.0
  min_clusters_per_arm: 30
  currency: VND

runtime:
  log_level: INFO
  fail_on_missing: true
~~~

Tệp nền chứa các giá trị mặc định có thể dùng chung. Không đặt mật khẩu, access token, private key hoặc connection string có credential vào đây.

### 4.2. Phần ghi đè cho môi trường phát triển

config/dev.yml:

~~~yaml
data:
  input: data/sample/booking_requests.parquet
  output_dir: artifacts/dev

analysis:
  sample_fraction: 0.1

app:
  random_seed: 42

runtime:
  log_level: DEBUG
~~~

Dev có thể dùng dữ liệu mẫu, lấy 10% bản ghi và log chi tiết hơn. Đây là lựa chọn phục vụ tốc độ và khả năng quan sát; không được dùng kết quả mẫu để báo cáo như kết quả production.

### 4.3. Phần ghi đè cho staging

config/staging.yml:

~~~yaml
data:
  input: /mnt/staging/booking_requests.parquet
  output_dir: /mnt/staging/analytics-runs

analysis:
  sample_fraction: 1.0

runtime:
  log_level: INFO
~~~

Staging nên gần production về schema, cách truy cập và hành vi pipeline, nhưng dùng nguồn dữ liệu và credential được cấp riêng. Không sao chép credential production sang staging.

### 4.4. Phần ghi đè cho production

config/prod.yml:

~~~yaml
data:
  input: /mnt/analytics/booking_requests.parquet
  output_dir: /mnt/analytics/runs

analysis:
  sample_fraction: 1.0

runtime:
  log_level: WARNING
~~~

Đường dẫn ở đây là ví dụ trên máy chủ Linux. Nếu production chạy Windows hoặc container có mount khác, cung cấp cấu hình riêng cho môi trường đó. Không dùng đường dẫn ổ đĩa cá nhân như H:/Users/... trong cấu hình production.

### 4.5. Vì sao không tạo một tệp config cho mỗi máy?

Nếu mỗi người tự tạo một bản cấu hình và không lưu thay đổi, nhóm sẽ khó biết ai đang dùng tham số nào. Nên quản lý các khác biệt **có chủ đích** theo môi trường, còn các thay đổi cá nhân tạm thời đi qua biến môi trường hoặc CLI và phải được ghi lại trong manifest.

Không tạo các tệp như dev-an.yml, dev-binh.yml, dev-lan.yml chỉ để lưu đường dẫn riêng. Dùng project root và biến môi trường để mỗi máy có thể đặt dữ liệu vào vị trí phù hợp.

## 5. Quy tắc ưu tiên khi hợp nhất cấu hình

Một quy tắc dễ giải thích và kiểm toán:

\[
\boxed{
Base
\prec Environment\ Overlay
\prec Environment\ Variables
\prec CLI\ Overrides
}
\]

Tức là:

1. **Base:** giá trị mặc định trong config/base.yml.
2. **Environment overlay:** config/dev.yml, staging.yml hoặc prod.yml.
3. **Environment variables:** các biến được allowlist cho phép ghi đè.
4. **CLI overrides:** đối số được truyền rõ ràng khi gọi chương trình.

Giá trị ở lớp sau có thể thay thế lớp trước. Ví dụ, sample_fraction mặc định1.0, dev overlay đặt0.1, biến môi trường đặt0.2, CLI đặt0.5; kết quả cuối cùng là0.5.

**Credential không tham gia chuỗi merge thông thường.** Lấy secret từ secret manager hoặc cơ chế cấp credential của môi trường tại runtime. Không đưa password vào CLI vì lịch sử shell và danh sách process có thể lộ giá trị.

### 5.1. Merge phải là merge đệ quy

Nếu base có:

~~~yaml
analysis:
  outcome_window_days: 7
  sample_fraction: 1.0
~~~

và dev có:

~~~yaml
analysis:
  sample_fraction: 0.1
~~~

Kết quả đúng:

~~~yaml
analysis:
  outcome_window_days: 7
  sample_fraction: 0.1
~~~

Thay thế toàn bộ dictionary analysis bằng phần dev sẽ làm mất outcome_window_days. Cần một hàm deep merge có quy tắc rõ, hoặc dùng thư viện cấu hình có hỗ trợ merge đã được nhóm lựa chọn.

### 5.2. Không cho phép ghi đè mọi khóa tùy ý

Một lỗi phổ biến là biến môi trường có thể tạo bất kỳ khóa nào. Điều này dễ che lỗi gõ nhầm như SAMPLE_FRACTION thành SAMPLE_FRACION. Chỉ cho phép một danh sách khóa có kiểu dữ liệu đã định nghĩa; từ chối biến không được hỗ trợ thay vì âm thầm bỏ qua.


## 6. Nạp YAML an toàn và hợp nhất dictionary

### Ô 1 — Import thư viện và khai báo môi trường được hỗ trợ

~~~python
from __future__ import annotations

import copy
import hashlib
import json
import os
import random
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import yaml

ALLOWED_ENVIRONMENTS = {"dev", "staging", "prod"}
CONFIG_DIR_NAME = "config"

assert ALLOWED_ENVIRONMENTS == {"dev", "staging", "prod"}
~~~

Các ví dụ dùng Python3.10 trở lên để có zoneinfo trong standard library. Nếu runtime cũ hơn, cần dependency timezone phù hợp và phải ghi phiên bản đó vào môi trường.

### Ô 2 — Đọc YAML bằng safe_load

~~~python
def read_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(path)

    with path.open("r", encoding="utf-8") as stream:
        value = yaml.safe_load(stream)

    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError(
            f"Config root must be a mapping: {path}"
        )
    return value

# Chỉ đọc file cấu hình do ứng dụng kiểm soát.
# base = read_yaml(project_root / "config" / "base.yml")
~~~

Dùng safe_load để tránh cơ chế tạo object tùy ý của YAML loader không an toàn. Không nạp một file YAML do người dùng không tin cậy gửi tới bằng loader có thể thực thi constructor tùy ý.

### Ô 3 — Deep merge không làm thay đổi cấu hình gốc

~~~python
def deep_merge(
    base: dict[str, Any],
    overlay: dict[str, Any],
) -> dict[str, Any]:
    result = copy.deepcopy(base)

    for key, value in overlay.items():
        if (
            isinstance(value, dict)
            and isinstance(result.get(key), dict)
        ):
            result[key] = deep_merge(
                result[key], value
            )
        else:
            result[key] = copy.deepcopy(value)

    return result

base_example = {
    "analysis": {
        "outcome_window_days": 7,
        "sample_fraction": 1.0,
    }
}
dev_example = {
    "analysis": {"sample_fraction": 0.1}
}
merged_example = deep_merge(
    base_example, dev_example
)

assert merged_example["analysis"] == {
    "outcome_window_days": 7,
    "sample_fraction": 0.1,
}
assert base_example["analysis"]["sample_fraction"] == 1.0
~~~

Deep merge chỉ là cơ chế kết hợp dictionary. Nó không tự xác thực kiểu dữ liệu, quyền truy cập hay ý nghĩa của giá trị.

### Ô 4 — Đặt giá trị lồng nhau theo một đường khóa

~~~python
def set_nested(
    target: dict[str, Any],
    keys: tuple[str, ...],
    value: Any,
) -> None:
    current = target
    for key in keys[:-1]:
        child = current.setdefault(key, {})
        if not isinstance(child, dict):
            raise ValueError(
                f"Config path is not a mapping: {key}"
            )
        current = child
    current[keys[-1]] = value

test_config: dict[str, Any] = {}
set_nested(
    test_config,
    ("analysis", "sample_fraction"),
    0.25,
)
assert test_config == {
    "analysis": {"sample_fraction": 0.25}
}
~~~

## 7. Đọc biến môi trường có allowlist và ép kiểu

### 7.1. Khai báo ánh xạ biến được phép

~~~python
ENV_OVERRIDES = {
    "ANALYTICS_DATA_INPUT": (
        ("data", "input"), str
    ),
    "ANALYTICS_DATA_OUTPUT_DIR": (
        ("data", "output_dir"), str
    ),
    "ANALYTICS_ANALYSIS_SAMPLE_FRACTION": (
        ("analysis", "sample_fraction"), float
    ),
    "ANALYTICS_ANALYSIS_RANDOM_SEED": (
        ("app", "random_seed"), int
    ),
    "ANALYTICS_RUNTIME_LOG_LEVEL": (
        ("runtime", "log_level"), str
    ),
}
assert len(ENV_OVERRIDES) == 5
~~~

### Ô 5 — Parse các biến môi trường đã được cho phép

~~~python
def parse_env_overrides(
    environ: dict[str, str],
) -> dict[str, Any]:
    unknown = {
        name for name in environ
        if name.startswith("ANALYTICS_")
        and name not in ENV_OVERRIDES
    }
    if unknown:
        raise ValueError(
            f"Unsupported ANALYTICS_ variables: {sorted(unknown)}"
        )

    overrides: dict[str, Any] = {}
    for env_name, (path, converter) in ENV_OVERRIDES.items():
        if env_name not in environ:
            continue

        raw = environ[env_name]
        try:
            value = converter(raw)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"Invalid value for {env_name}"
            ) from exc

        set_nested(overrides, path, value)

    return overrides

test_env = {
    "ANALYTICS_ANALYSIS_SAMPLE_FRACTION": "0.25",
    "ANALYTICS_ANALYSIS_RANDOM_SEED": "2026",
}
env_overlay = parse_env_overrides(test_env)

assert env_overlay["analysis"]["sample_fraction"] == 0.25
assert env_overlay["app"]["random_seed"] == 2026
~~~

Biến không có trong allowlist không được tự động biến thành khóa cấu hình. Trong pipeline thực tế nên ghi cảnh báo hoặc từ chối khi phát hiện biến có prefix ANALYTICS_ nhưng không được hỗ trợ; không ghi giá trị của biến có thể chứa thông tin nhạy cảm vào log.

### Ô 6 — Hợp nhất các lớp theo thứ tự đã công bố

~~~python
def load_config(
    project_root: Path,
    environment: str,
    environ: dict[str, str],
    cli_overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if environment not in ALLOWED_ENVIRONMENTS:
        raise ValueError(
            f"Unsupported environment: {environment}"
        )

    config_dir = project_root / CONFIG_DIR_NAME
    base = read_yaml(config_dir / "base.yml")
    overlay = read_yaml(
        config_dir / f"{environment}.yml"
    )

    config = deep_merge(base, overlay)
    config["app"]["environment"] = environment
    config = deep_merge(
        config, parse_env_overrides(environ)
    )

    cli = cli_overrides or {}
    cli_app = cli.get("app", {})
    if (
        isinstance(cli_app, dict)
        and "environment" in cli_app
    ):
        raise ValueError(
            "Environment must be selected explicitly"
        )

    config = deep_merge(config, cli)
    validate_config(config)
    return config
~~~

Hàm trên dùng validate_config ở ô tiếp theo. Quy tắc chọn môi trường nằm ở tham số environment, không để một CLI override âm thầm chuyển một lần chạy production thành dev hoặc ngược lại.

### Ô 7 — Xác thực cấu trúc, kiểu và miền giá trị

~~~python
def validate_config(config: dict[str, Any]) -> None:
    expected_sections = {
        "app", "data", "analysis", "runtime"
    }
    if set(config) != expected_sections:
        raise ValueError("Unexpected config sections")

    required = {
        "app": {
            "name", "environment", "timezone",
            "random_seed",
        },
        "data": {
            "input", "output_dir", "as_of_utc",
        },
        "analysis": {
            "outcome_window_days",
            "sample_fraction",
            "min_clusters_per_arm",
            "currency",
        },
        "runtime": {
            "log_level", "fail_on_missing",
        },
    }
    for section, keys in required.items():
        if not isinstance(config[section], dict):
            raise ValueError(
                f"{section} must be a mapping"
            )
        if set(config[section]) != keys:
            raise ValueError(
                f"Unexpected or missing keys in {section}"
            )

    app = config["app"]
    data = config["data"]
    analysis = config["analysis"]
    runtime = config["runtime"]

    if not isinstance(app["name"], str) or not app["name"]:
        raise ValueError("app.name must be non-empty")
    if app["environment"] not in ALLOWED_ENVIRONMENTS:
        raise ValueError("Invalid environment")
    if not isinstance(app["timezone"], str):
        raise ValueError("timezone must be a string")
    ZoneInfo(app["timezone"])

    if (
        not isinstance(app["random_seed"], int)
        or isinstance(app["random_seed"], bool)
        or app["random_seed"] < 0
    ):
        raise ValueError("random_seed must be non-negative int")

    if not isinstance(data["input"], str) or not data["input"]:
        raise ValueError("data.input must be a non-empty string")
    if not isinstance(data["output_dir"], str) or not data["output_dir"]:
        raise ValueError("data.output_dir must be a non-empty string")
    if not isinstance(data["as_of_utc"], str):
        raise ValueError("as_of_utc must be an ISO-8601 string")
    as_of = datetime.fromisoformat(
        data["as_of_utc"].replace("Z", "+00:00")
    )
    if as_of.tzinfo is None:
        raise ValueError("as_of_utc must include timezone")

    fraction = analysis["sample_fraction"]
    if (
        not isinstance(fraction, (int, float))
        or isinstance(fraction, bool)
        or not 0 < fraction <= 1
    ):
        raise ValueError("sample_fraction must be in (0, 1]")

    if (
        not isinstance(analysis["outcome_window_days"], int)
        or isinstance(analysis["outcome_window_days"], bool)
        or analysis["outcome_window_days"] <= 0
    ):
        raise ValueError("outcome_window_days must be positive")

    if (
        not isinstance(analysis["min_clusters_per_arm"], int)
        or isinstance(analysis["min_clusters_per_arm"], bool)
        or analysis["min_clusters_per_arm"] < 2
    ):
        raise ValueError("min_clusters_per_arm must be >= 2")

    if analysis["currency"] != "VND":
        raise ValueError("This example expects currency VND")
    if runtime["log_level"] not in {
        "DEBUG", "INFO", "WARNING", "ERROR"
    }:
        raise ValueError("Invalid log_level")
    if not isinstance(runtime["fail_on_missing"], bool):
        raise ValueError("fail_on_missing must be boolean")
~~~

Validation kiểm tra cả cấu trúc lẫn miền giá trị. Nếu nhóm cho phép currency khác VND, schema phải được mở rộng có chủ đích; không âm thầm chấp nhận một currency không được hỗ trợ.

## 8. Chọn môi trường và nạp cấu hình hoàn chỉnh

### Ô 8 — Nạp cấu hình với môi trường tường minh

~~~python
project_root = Path.cwd().resolve()
environment = os.environ.get("APP_ENV", "dev")

config = load_config(
    project_root=project_root,
    environment=environment,
    environ=dict(os.environ),
    cli_overrides={},
)

assert config["app"]["environment"] == environment
assert config["analysis"]["outcome_window_days"] == 7
print({
    "environment": config["app"]["environment"],
    "sample_fraction": config["analysis"]["sample_fraction"],
    "timezone": config["app"]["timezone"],
})
~~~

Đoạn này giả định lệnh chạy được gọi từ project root. Trong ứng dụng đóng gói, nên truyền project_root rõ ràng từ entry point hoặc tìm root bằng một quy tắc có kiểm thử. Không dựa vào thư mục hiện tại một cách ngẫu nhiên khi chạy từ scheduler.

### 8.1. Không dùng notebook để âm thầm đổi tham số

Một thao tác sửa trực tiếp ô notebook như đổi ngày kết thúc từ 30/11 sang 15/12 có thể không được phản ánh trong config. Nếu notebook là giao diện chạy phân tích, tham số phải được gom vào một dictionary hoặc file cấu hình đã lưu; đầu ra phải ghi lại giá trị hiệu lực.


## 9. Quản lý đường dẫn cục bộ và URI dữ liệu từ xa

### 9.1. Vì sao đường dẫn tương đối thường tốt hơn?

Một đường dẫn như:

~~~text
H:/Users/analyst/Documents/booking-analytics/data/bookings.parquet
~~~

chỉ tồn tại trên máy cụ thể. Khi chuyển sang Linux, container hoặc máy của đồng nghiệp, đường dẫn đó không còn hợp lệ.

Thay vào đó, cấu hình dev có thể dùng:

~~~text
data/sample/booking_requests.parquet
~~~

và giải quyết đường dẫn dựa trên project root. Khi production dùng mount khác, chỉ overlay production thay đổi. Cùng một code path vẫn được sử dụng.

### 9.2. Không dùng pathlib cho URI object storage

Các giá trị sau là URI, không phải đường dẫn file cục bộ:

- s3://analytics-prod/booking/2026-12/
- gs://analytics-bucket/booking/
- abfss://container@account.dfs.core.windows.net/booking/

Không nối chuỗi bằng dấu gạch chéo hoặc gọi Path.resolve lên URI. Dùng filesystem adapter tương ứng như fsspec hoặc SDK của cloud provider, và lưu riêng URI, object version/generation hoặc snapshot identifier.

### Ô 9 — Giải quyết đường dẫn cục bộ từ project root

~~~python
def resolve_local_path(
    project_root: Path,
    configured_path: str,
) -> Path:
    if "://" in configured_path:
        raise ValueError(
            "Remote URI is not a local filesystem path"
        )

    raw = Path(configured_path).expanduser()
    if raw.is_absolute():
        return raw.resolve()

    return (project_root / raw).resolve()

sample_path = resolve_local_path(
    project_root,
    "data/sample/booking_requests.parquet",
)
assert sample_path.is_absolute()
assert sample_path.name == "booking_requests.parquet"
~~~

Hãy dùng cú pháp đường dẫn tự nhiên của hệ điều hành nơi chương trình chạy. Path trên Windows hiểu ổ đĩa như H:/...; trên Linux, chuỗi đó không phải đường dẫn Windows tuyệt đối. Không giả định một path string có cùng nghĩa trên mọi hệ điều hành.

### 9.3. Chính sách giới hạn vùng đường dẫn

Nếu pipeline không được phép đọc tùy ý từ filesystem, hãy khai báo allowed roots (ví dụ project data directory và một mount dữ liệu được phê duyệt). Sau khi resolve, kiểm tra đường dẫn nằm trong một root được phép. Việc chỉ nối project_root với input path **không** ngăn path traversal như ../../private. Với dữ liệu nhạy cảm, quyền filesystem và quyền của service account vẫn là lớp bảo vệ chính.

### Ô 10 — Tạo input/output paths và thư mục theo lần chạy

~~~python
input_path = resolve_local_path(
    project_root, config["data"]["input"]
)
output_root = resolve_local_path(
    project_root, config["data"]["output_dir"]
)

if not input_path.is_file():
    raise FileNotFoundError(
        f"Input data not found: {input_path}"
    )

output_root.mkdir(
    parents=True,
    exist_ok=True,
)

assert input_path.is_file()
assert output_root.is_dir()
~~~

Chỉ tạo thư mục đầu ra sau khi xác thực cấu hình. Không tự tạo một input rỗng khi file không tồn tại; điều đó dễ biến lỗi triển khai thành một phân tích “thành công” nhưng không có dữ liệu.

## 10. Tham số, seed và tính xác định của phép tính

### 10.1. Chọn seed từ cấu hình

Seed giúp kiểm soát các phép toán giả ngẫu nhiên như sampling, bootstrap và một số thuật toán. Nếu không lưu seed, hai lần chạy có thể tạo mẫu hoặc kết quả khác nhau dù cùng dữ liệu và code.

Tuy nhiên, **seed không bảo đảm toàn bộ pipeline luôn bit-for-bit deterministic**. Kết quả có thể khác do phiên bản thư viện, thuật toán song song, GPU, BLAS, thứ tự hàng, distributed execution hoặc nguồn dữ liệu thay đổi.

### Ô 11 — Khởi tạo bộ sinh số ngẫu nhiên có kiểm soát

~~~python
seed = config["app"]["random_seed"]

random.seed(seed)
rng = np.random.default_rng(seed)

sample_indices = rng.choice(
    np.arange(1000),
    size=100,
    replace=False,
)

assert len(sample_indices) == 100
assert len(set(sample_indices.tolist())) == 100
~~~

Ưu tiên truyền rng hoặc random_state vào từng hàm thay vì dựa vào global state. Nếu một hàm tiêu thụ random numbers trước hàm khác, global state có thể làm kết quả downstream thay đổi.

### 10.2. Tham số phải có đơn vị và miền hợp lệ

Không lưu một giá trị như 7 mà không giải thích đó là ngày, tuần hay tháng. Tên như outcome_window_days, sample_fraction, min_clusters_per_arm tự mô tả hơn.

Các kiểm tra thường cần có:

- Sample fraction nằm trong (0,1].
- Ngày bắt đầu nhỏ hơn ngày kết thúc.
- Outcome window là số nguyên dương.
- Confidence level nằm trong (0,1).
- Min sample/cluster lớn hơn hoặc bằng ngưỡng đã quy định.
- Currency và timezone thuộc danh sách hỗ trợ.
- Seed là số nguyên không âm.
- Batch size, timeout và retry có giới hạn vận hành.

### 10.3. Lưu tham số thực sự đã dùng

Không chỉ ghi tên file base.yml. Cần lưu **effective configuration sau khi merge**, nhưng đã loại bỏ thông tin nhạy cảm. Nếu biến môi trường override sample_fraction, manifest phải phản ánh giá trị cuối cùng thay vì chỉ lưu nội dung file YAML.

## 11. Config fingerprint, run ID và manifest

### 11.1. Vì sao cần fingerprint?

Hai lần chạy có thể dùng cùng tên file config nhưng giá trị bên trong khác nhau. Một fingerprint được tính từ cấu hình hiệu lực đã chuẩn hóa giúp phát hiện sự khác biệt.

Fingerprint không thay thế Git commit, data snapshot hoặc package lock. Nó là một thành phần của provenance.

### Ô 12 — Chuẩn hóa cấu hình và tạo SHA-256 fingerprint

~~~python
def canonical_config_json(
    config: dict[str, Any],
) -> str:
    return json.dumps(
        config,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )

config_json = canonical_config_json(config)
config_sha256 = hashlib.sha256(
    config_json.encode("utf-8")
).hexdigest()

assert len(config_sha256) == 64
print(config_sha256)
~~~

Chỉ đưa kiểu dữ liệu JSON-compatible vào cấu hình đã xác thực. Nếu có date/datetime, hãy chuyển thành chuỗi ISO-8601 theo quy tắc thống nhất trước khi hash; không dùng repr phụ thuộc phiên bản.

### 11.2. Tạo run ID riêng cho từng lần thực thi

Run ID thường có timestamp UTC, một phần fingerprint và một mã duy nhất:

~~~text
20261215T060000Z-dev-a1b2c3d4-8f31c2ab
~~~

Cùng config không có nghĩa phải ghi vào cùng thư mục. Mỗi lần chạy cần định danh riêng để không ghi đè output, kể cả khi chạy lại cùng tham số.

### Ô 13 — Tạo run directory duy nhất

~~~python
run_timestamp = datetime.now(timezone.utc)
run_id = (
    run_timestamp.strftime("%Y%m%dT%H%M%SZ")
    + "-"
    + config["app"]["environment"]
    + "-"
    + config_sha256[:8]
    + "-"
    + uuid.uuid4().hex[:8]
)
run_dir = output_root / run_id

run_dir.mkdir(
    parents=True,
    exist_ok=False,
)

assert run_dir.is_dir()
assert run_id in run_dir.name
~~~

UUID giúp tránh va chạm khi scheduler khởi chạy hai job trong cùng giây. Run ID không cần tái tạo giống nhau; điều cần tái lập là code, config và dữ liệu của lần chạy đó. Nếu scheduler có execution ID ổn định, hãy lưu nó riêng để xử lý retry/idempotency.

### 11.3. Manifest cần có những gì?

| Trường | Ví dụ | Vì sao cần? |
| --- | --- | --- |
| run_id | timestamp + env + hash prefix | Định danh lần chạy |
| created_at_utc | ISO-8601 UTC | Thời điểm thực thi |
| environment | dev/staging/prod | Bối cảnh vận hành |
| config_sha256 | hash của config hiệu lực | So sánh cấu hình |
| effective_config | config đã redacted | Tái lập tham số |
| code_version | Git commit | Phiên bản mã |
| data_source | path/URI và snapshot | Nguồn đầu vào |
| input_checksum | SHA-256 hoặc object version | Nhận diện dữ liệu |
| package_versions | Python, pandas, numpy, PyYAML | Môi trường |
| output_location | run directory | Tìm kết quả |
| status | started/succeeded/failed | Theo dõi trạng thái |

### Ô 14 — Redact khóa nhạy cảm và tạo manifest

~~~python
SENSITIVE_KEY_PARTS = (
    "password", "secret", "token",
    "credential", "private_key", "api_key",
)

def redact(value: Any) -> Any:
    if isinstance(value, dict):
        safe = {}
        for key, item in value.items():
            key_lower = str(key).lower()
            if any(
                part in key_lower
                for part in SENSITIVE_KEY_PARTS
            ):
                safe[key] = "[REDACTED]"
            else:
                safe[key] = redact(item)
        return safe
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value

manifest = {
    "run_id": run_id,
    "created_at_utc": run_timestamp.isoformat(),
    "environment": config["app"]["environment"],
    "config_sha256": config_sha256,
    "effective_config": redact(config),
    "code_version": os.environ.get(
        "GIT_COMMIT", "unknown"
    ),
    "python_version": sys.version,
    "package_versions": {
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "pyyaml": yaml.__version__,
    },
    "data_source": str(input_path),
    "output_location": str(run_dir),
    "status": "started",
}

assert manifest["config_sha256"] == config_sha256
assert manifest["effective_config"] == redact(config)
~~~

Redaction là biện pháp phòng vệ cuối, không phải lý do để đưa secret vào config. Không ghi token hoặc credential vào exception, log, notebook output hay metadata.

### Ô 15 — Ghi manifest theo cách tránh file dở dang

~~~python
manifest_path = run_dir / "run_manifest.json"
temporary_path = run_dir / "run_manifest.json.tmp"

def write_manifest(
    value: dict[str, Any],
    destination: Path,
) -> None:
    temp = destination.with_suffix(
        destination.suffix + ".tmp"
    )
    temp.write_text(
        json.dumps(
            value,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    temp.replace(destination)

write_manifest(manifest, manifest_path)

assert manifest_path.is_file()
assert not temporary_path.exists()
~~~

Thao tác replace trên cùng filesystem giúp tránh để lại manifest bị ghi một nửa khi tiến trình dừng giữa chừng. Nếu nhiều process cùng ghi một file, cần lock hoặc một kho metadata hỗ trợ transaction; không để các job ghi đè trạng thái của nhau.


## 12. Xác định phiên bản dữ liệu và đọc input có kiểm soát

### 12.1. Đường dẫn giống nhau không có nghĩa dữ liệu giống nhau

Một file parquet trong vùng raw có thể bị ghi đè vào ngày hôm sau. Cùng path nhưng nội dung đã khác. Nên ưu tiên:

- Snapshot ID hoặc table version của data warehouse.
- Partition ngày và mốc as-of.
- Object version/generation của object storage.
- Extract timestamp và source query version.
- File checksum khi dùng file local.

Checksum file lớn có chi phí đọc toàn bộ dữ liệu; có thể dùng object version hoặc checksum được storage cung cấp. Cần ghi rõ loại định danh đang dùng.

### Ô 16 — Tính checksum file local theo từng khối

~~~python
def sha256_file(
    path: Path,
    chunk_size: int = 1024 * 1024,
) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while True:
            chunk = stream.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()

input_sha256 = sha256_file(input_path)
input_size_bytes = input_path.stat().st_size

assert len(input_sha256) == 64
assert input_size_bytes > 0

manifest["input_sha256"] = input_sha256
manifest["input_size_bytes"] = input_size_bytes
manifest["data_as_of_utc"] = config["data"]["as_of_utc"]
write_manifest(manifest, manifest_path)
~~~

Nếu nguồn là remote URI, dùng version ID, ETag hoặc checksum theo semantics của storage provider. ETag không phải lúc nào cũng là MD5 của toàn bộ object, đặc biệt với multipart upload; không tự gọi mọi ETag là SHA-256.

### 12.2. Snapshot và as-of phải có ý nghĩa nghiệp vụ

Một phân tích cohort cần quy tắc rõ:

- Dữ liệu nào được phép xuất hiện đến thời điểm nào?
- Event đến muộn được xử lý ra sao?
- Booking được xác nhận sau cửa sổ outcome có được tính không?
- Cohort cuối cùng đã đủ thời gian trưởng thành chưa?
- Có backfill hoặc thay đổi trạng thái lịch sử không?

Chỉ lưu ngày chạy là chưa đủ. Manifest nên ghi cả **as-of của dữ liệu** và cửa sổ quan sát outcome.

### Ô 17 — Đọc Parquet, áp dụng as-of và lấy mẫu tái lập

~~~python
df = pd.read_parquet(input_path)

required_columns = {
    "request_id",
    "created_at_utc",
}
missing = required_columns-set(df.columns)
if missing:
    raise ValueError(
        f"Missing required columns: {sorted(missing)}"
    )

df["created_at_utc"] = pd.to_datetime(
    df["created_at_utc"],
    utc=True,
    errors="raise",
)

as_of = pd.Timestamp(
    config["data"]["as_of_utc"]
)
if as_of.tzinfo is None:
    raise ValueError("as_of_utc must include timezone")

df = df.loc[
    df["created_at_utc"] < as_of
].copy()

if df["request_id"].duplicated().any():
    raise ValueError(
        "request_id must be canonical and unique"
    )

fraction = config["analysis"]["sample_fraction"]
if fraction < 1.0:
    df = df.sample(
        frac=fraction,
        random_state=seed,
        replace=False,
    )

df = df.sort_values(
    "request_id",
    kind="mergesort",
).reset_index(drop=True)

assert df["request_id"].is_unique
assert df["created_at_utc"].max() < as_of
~~~

Trong ví dụ, input là một bảng request canonical. Nếu file thật chứa nhiều event mỗi request, không được áp uniqueness này trước khi canonicalize; hãy thực hiện theo grain đã định nghĩa. Việc lọc as-of ở đây dựa trên created_at; metric có cửa sổ outcome cần thêm kiểm tra maturity theo event time.

## 13. SQL có tham số: không nối chuỗi từ cấu hình

Cấu hình có thể cung cấp ngày bắt đầu/kết thúc hoặc market. Nhưng không nên ghép trực tiếp giá trị người dùng vào câu SQL. Dùng bind parameters để database driver truyền giá trị riêng với câu lệnh.

### 13.1. Truy vấn tổng hợp có tham số

~~~sql
SELECT
    DATE_TRUNC('day', created_at_utc) AS cohort_day,
    market,
    COUNT(*) AS eligible_requests,
    SUM(
        CASE WHEN confirmed_at_utc >= created_at_utc
          AND confirmed_at_utc <
              created_at_utc + INTERVAL '7 days'
          THEN 1 ELSE 0 END
    ) AS confirmed_within_7d
FROM canonical_booking_requests
WHERE created_at_utc >= :start_utc
  AND created_at_utc < :end_utc
  AND market = :market
GROUP BY 1, 2
ORDER BY 1, 2;
~~~

### Ô 18 — Gọi SQLAlchemy với bind parameters

~~~python
from sqlalchemy import text

query = text("""
    SELECT
        market,
        COUNT(*) AS eligible_requests
    FROM canonical_booking_requests
    WHERE created_at_utc >= :start_utc
      AND created_at_utc < :end_utc
      AND market = :market
    GROUP BY market
""")

params = {
    "start_utc": "2026-11-01T00:00:00Z",
    "end_utc": "2026-12-01T00:00:00Z",
    "market": "VN",
}

# engine được truyền vào từ secret manager/connection provider
# đã được tổ chức phê duyệt, không lưu credential trong YAML.
def fetch_summary(engine, parameters):
    with engine.connect() as connection:
        result = pd.read_sql_query(
            query,
            connection,
            params=parameters,
        )
    if "eligible_requests" not in result.columns:
        raise ValueError("Unexpected query result schema")
    return result
~~~

Không dùng f-string để ghép market hoặc ngày vào SQL. Bind parameter thường dùng cho **giá trị**, không thay thế tên bảng/cột; nếu tên bảng cần cấu hình, phải dùng allowlist identifier đã xác thực hoặc SQLAlchemy schema API phù hợp.

### 13.2. Kiểm tra uniqueness và số lượng trước khi phân tích

~~~sql
SELECT
    request_id,
    COUNT(*) AS row_count
FROM canonical_booking_requests
WHERE created_at_utc >= :start_utc
  AND created_at_utc < :end_utc
GROUP BY request_id
HAVING COUNT(*) > 1
ORDER BY row_count DESC;
~~~

Nếu truy vấn trả về bản ghi, không tiếp tục với giả định một dòng/request. Xác định duplicate do ingestion retry, join fanout hay grain thực sự nhiều dòng; canonicalize theo quy tắc được phê duyệt.

## 14. Tự động hóa: cấu hình là input của pipeline

Một pipeline định kỳ cần tách các bước:

1. Chọn môi trường từ scheduler/deployment config.
2. Nạp base và environment overlay.
3. Áp dụng allowlisted environment variables.
4. Áp dụng CLI overrides không nhạy cảm.
5. Validate schema, kiểu, miền giá trị và quyền truy cập.
6. Tạo run ID, config hash và manifest.
7. Xác định snapshot/input version.
8. Chạy pipeline và kiểm tra chất lượng.
9. Ghi outputs vào thư mục của run.
10. Cập nhật trạng thái succeeded/failed cùng log và lỗi đã redact.

Không cho pipeline chạy tiếp nếu config validation thất bại. Một job kết thúc với exit code 0 nhưng dùng sai input path còn nguy hiểm hơn job báo lỗi rõ ràng.

### 14.1. Lệnh chạy nên khai báo rõ môi trường

Ví dụ trên shell:

~~~text
APP_ENV=staging python -m booking_analytics.pipeline
~~~

Trên PowerShell:

~~~powershell
$env:APP_ENV = "staging"
python -m booking_analytics.pipeline
~~~

Lệnh phải được gọi theo đúng runtime và cách đóng gói của dự án. Scheduler nên truyền environment như một tham số deployment rõ ràng, không phụ thuộc biến còn sót lại từ phiên terminal trước.

### 14.2. Retry không được tạo ra hai lần ghi kết quả giống nhau

Nếu job bị retry sau khi timeout, run ID mới có thể tạo thêm một thư mục kết quả. Điều đó tốt cho audit nhưng có thể gây duplicate downstream nếu output được ingest tự động. Cần một execution ID/idempotency key do scheduler cấp và quy tắc publish output chỉ sau khi run hoàn tất.


### Ô 19 — Ghi output và cập nhật trạng thái run

~~~python
output_file = run_dir / "filtered_requests.parquet"

try:
    if df.empty and config["runtime"]["fail_on_missing"]:
        raise ValueError("No rows remain after filters")

    df.to_parquet(output_file, index=False)

except Exception as exc:
    manifest["status"] = "failed"
    manifest["failure_type"] = type(exc).__name__
    manifest["completed_at_utc"] = (
        datetime.now(timezone.utc).isoformat()
    )
    write_manifest(manifest, manifest_path)
    raise

manifest["status"] = "succeeded"
manifest["completed_at_utc"] = (
    datetime.now(timezone.utc).isoformat()
)
manifest["output_files"] = [{
    "path": output_file.name,
    "size_bytes": output_file.stat().st_size,
}]
write_manifest(manifest, manifest_path)

assert output_file.is_file()
assert manifest["status"] == "succeeded"
assert manifest_path.is_file()
~~~

Trong pipeline thực tế, nếu bước phân tích hoặc ghi output thất bại, hãy cập nhật trạng thái failed và giữ exception type/trace theo chính sách logging. Không đưa nội dung exception có thể chứa token hoặc connection details vào manifest.

## 15. Quản trị môi trường, secret và quyền truy cập

### 15.1. Không lưu credential trong YAML

Cấu hình thường có thể lưu:

- Tên logical database hoặc tên secret cần lấy.
- Tên bucket/container và đường dẫn dữ liệu.
- Timeout, retry, schema và tên bảng.
- Environment hoặc role cần dùng.

Credential thật cần được cấp qua secret manager, workload identity, managed identity hoặc cơ chế được tổ chức phê duyệt. Không commit password/token vào Git, không đưa vào notebook output, không ghi vào manifest và không truyền qua command line.

Một file .env.example có thể mô tả tên biến mà developer cần thiết lập, nhưng chỉ chứa placeholder:

~~~text
APP_ENV=dev
ANALYTICS_DATA_INPUT=data/sample/booking_requests.parquet
ANALYTICS_ANALYSIS_SAMPLE_FRACTION=0.1
DATABASE_SECRET_NAME=analytics-readonly
~~~

Không commit file .env thật. Nếu credential đã bị commit hoặc ghi vào log, xóa khỏi file không đủ; phải revoke/rotate credential và xử lý lịch sử theo quy trình bảo mật.

### 15.2. Phân quyền theo môi trường

| Môi trường | Quyền dữ liệu nên có | Hạn chế |
| --- | --- | --- |
| Dev | Đọc sample/synthetic data, ghi artifacts cá nhân | Không đọc trực tiếp production nếu không được duyệt |
| Staging | Đọc snapshot kiểm thử, ghi staging output | Credential riêng, không dùng chung production |
| Prod | Chỉ quyền tối thiểu cần cho job | Không dùng tài khoản cá nhân; audit truy cập |

Không để một biến APP_ENV=dev tự động cấp quyền đọc production. **Environment label không phải cơ chế bảo mật**; quyền thật phải do IAM, filesystem, database grants và secret provider thực thi.

### 15.3. Redaction không phải biện pháp bảo mật duy nhất

Hàm redact trong manifest chỉ phòng trường hợp một key có tên nhạy cảm bị đưa nhầm vào config. Nó không thể nhận diện mọi secret được nhúng trong một chuỗi tùy ý. Cách an toàn là **không đưa secret vào cấu hình thường ngay từ đầu**, giới hạn quyền truy cập, tránh in toàn bộ environment và rotate khi lộ.

## 16. Những lỗi thường gặp và cách xử lý

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Hard-code ổ đĩa cá nhân | Job lỗi trên máy khác | Project root + environment path |
| Dùng current working directory tùy tiện | Cùng code nhưng tìm nhầm file | Truyền project root tường minh |
| Ghi đè toàn bộ nested config | Mất tham số base | Deep merge và test merge |
| Biến môi trường không có allowlist | Sai chính tả tạo cấu hình mới | Chỉ cho phép khóa được khai báo |
| Không validate kiểu | "7" và 7 có hành vi khác | Ép kiểu và validate |
| YAML loader không an toàn | Có thể nạp object không mong muốn | safe_load và giới hạn nguồn |
| Đưa secret vào config/Git | Lộ credential | Secret manager, rotate và redact |
| Dùng Path cho s3:// | URI bị biến dạng | Filesystem adapter/SDK |
| Dùng đường dẫn Windows trên Linux | Path được hiểu sai | Cấu hình theo runtime OS |
| Ghi output vào cùng file | Kết quả cũ bị ghi đè | Run directory + unique ID |
| Không lưu effective config | Không biết tham số thật | Manifest và fingerprint |
| Chỉ lưu tên file input | File có thể đã bị thay | Snapshot/version/checksum |
| Seed global không nhất quán | Kết quả lấy mẫu thay đổi | Generator truyền tường minh |
| Nghĩ seed bảo đảm deterministic tuyệt đối | Bỏ qua version/parallelism | Ghi runtime và giới hạn |
| Nối giá trị vào SQL | Injection và lỗi quoting | Bind parameters |
| Chạy dù config sai | Báo cáo sai mà job vẫn xanh | Fail fast trước khi đọc dữ liệu |
| Ghi manifest dở dang | Metadata không đọc được | Ghi file tạm rồi replace |
| Retry ghi đè hoặc nhân đôi output | Khó reconcile | Idempotency key và publish gate |

## 17. Bài tập thực hành

**Bài 1 — Phân loại cấu hình.** Phân loại các giá trị sau thành nghiệp vụ, phân tích, vận hành hoặc môi trường: outcome window7 ngày, random seed42, batch size5000, log level DEBUG, input mount, currency VND, confidence level95%.

**Bài 2 — Thiết kế config.** Viết một base.yml cho phân tích booking conversion gồm timezone, as-of, input, output, outcome window, sample fraction, seed và log level. Chỉ rõ giá trị nào nên ở overlay.

**Bài 3 — Deep merge.** Base có outcome_window_days7 và sample_fraction1.0; dev chỉ đặt sample_fraction0.1. Viết kết quả sau merge và giải thích vì sao thay toàn bộ dictionary là sai.

**Bài 4 — Thứ tự ưu tiên.** Base đặt fraction1.0, dev0.1, environment variable0.2, CLI0.5. Giá trị cuối là bao nhiêu? Nếu CLI không được phép thay đổi environment, cần kiểm tra thế nào?

**Bài 5 — Validation.** Nêu ít nhất sáu quy tắc xác thực cho cấu hình. Phân biệt lỗi cú pháp YAML, lỗi cấu trúc, lỗi kiểu và lỗi miền giá trị.

**Bài 6 — Đường dẫn.** Giải thích vì sao H:/Users/... không phù hợp làm path dùng chung. Viết hàm resolve relative path từ project root và nêu cách xử lý s3:// URI.

**Bài 7 — Path traversal.** Một config có input ../../private/customer.csv. Vì sao nối project root chưa đủ an toàn? Mô tả cách dùng allowed roots và quyền filesystem.

**Bài 8 — Secret.** Phân biệt config thường và credential. Nêu ba nơi không nên ghi password/token và một cách lấy secret an toàn khi pipeline chạy.

**Bài 9 — Tái lập sampling.** Cùng seed nhưng hai lần lấy mẫu khác nhau. Nêu bốn nguyên nhân có thể xảy ra ngoài seed; đề xuất metadata cần ghi.

**Bài 10 — Fingerprint.** Vì sao cần canonical JSON trước khi hash? Nếu chỉ đổi sample_fraction từ0.1 thành0.2, config SHA-256 có nên đổi không? Giải thích.

**Bài 11 — Manifest.** Thiết kế tối thiểu mười trường cần có trong run manifest. Trường nào có thể chứa thông tin nhạy cảm và cần redact?

**Bài 12 — Snapshot.** File input cùng đường dẫn bị cập nhật sau một ngày. Vì sao path và file name chưa đủ? So sánh snapshot ID, object version và SHA-256.

**Bài 13 — SQL parameters.** Viết truy vấn có start_utc, end_utc và market bind parameters. Vì sao không nên f-string giá trị market vào SQL?

**Bài 14 — Idempotency.** Scheduler retry cùng job sau timeout. Đề xuất run ID, idempotency key và quy tắc publish output để không nhân đôi dữ liệu downstream.

**Bài 15 — Debug môi trường.** Dev chạy được, staging báo thiếu file. Nêu trình tự kiểm tra environment, effective config, resolved path, mount, permissions và data snapshot. Không in credential vào log.

**Bài 16 — Thiết kế bàn giao.** Viết checklist bàn giao pipeline phân tích từ laptop Windows sang container Linux, gồm config, paths, dependencies, secrets, data version, seed, output và manifest.

## 18. Đáp án tự đối chiếu

1. **Bài 1:** Outcome window7 ngày và currency VND là tham số nghiệp vụ/metric contract; seed42 và confidence level95% là tham số phân tích; batch size5000 và log level DEBUG là vận hành; input mount là cấu hình môi trường. Một số giá trị có thể được quản lý ở lớp khác nhau nhưng phải xác định owner rõ.

2. **Bài 2:** Ví dụ base.yml có app.timezone=UTC, random_seed=20261215; data.input là path tương đối, output_dir=artifacts, as_of_utc ISO-8601; analysis.outcome_window_days=7, sample_fraction=1.0; runtime.log_level=INFO. Overlay dev có thể đổi sample fraction, input sample và log level; prod đổi mount/output theo máy chủ.

3. **Bài 3:** Kết quả analysis giữ outcome_window_days=7 và sample_fraction=0.1. Thay toàn bộ dictionary sẽ làm mất key chưa được overlay khai báo và có thể làm metric definition khác đi.

4. **Bài 4:** Giá trị cuối0.5 vì CLI có ưu tiên cao nhất trong chuỗi đã công bố. Chặn CLI sửa app.environment và chỉ chọn environment qua tham số environment/APP_ENV đã xác thực.

5. **Bài 5:** Kiểm tra section/key bắt buộc; không có khóa thừa; kiểu int/float/string/bool đúng; sample fraction(0,1]; window>0; seed không âm; timezone hợp lệ; date ISO-8601 có timezone; log level thuộc allowlist. Cú pháp YAML lỗi xảy ra khi parse; cấu trúc lỗi khi root/key sai; kiểu lỗi khi string thay cho number; miền giá trị lỗi khi sample fraction=1.5.

6. **Bài 6:** Đường dẫn ổ đĩa chỉ tồn tại trên một máy và Linux không hiểu nó như Windows. Dùng Path(project_root)/relative path và resolve; URI s3:// cần filesystem adapter hoặc SDK, không gọi pathlib.

7. **Bài 7:** Nối root vẫn cho phép đường dẫn đi ngược ra ngoài qua ../. Resolve đường dẫn sau khi normalize rồi kiểm tra nó nằm trong một trong các allowed roots; chạy service account với quyền đọc tối thiểu và không cho config không tin cậy chọn file tùy ý.

8. **Bài 8:** Config mô tả tham số không bí mật; credential cấp quyền truy cập. Không ghi password/token trong Git, notebook/log, command line hoặc manifest. Lấy từ secret manager/identity của workload khi runtime, giới hạn quyền và rotate khi cần.

9. **Bài 9:** Dataset đã thay đổi/thứ tự hàng khác; hàm tiêu thụ global RNG khác; phiên bản thư viện/thuật toán khác; parallel/GPU không deterministic; filter/partition khác. Ghi input snapshot/checksum, effective config, seed, package versions, code commit và execution details.

10. **Bài 10:** Canonical JSON cố định thứ tự key và cách serialize trước khi hash. Đổi sample_fraction là đổi config hiệu lực, fingerprint phải đổi. Không dùng hash để chứng minh data hoặc code giống nhau; cần fingerprint riêng.

11. **Bài 11:** run_id, created_at_utc, environment, config_sha256, effective_config, code_version, input snapshot/checksum, Python/package versions, output location, status, as_of, execution ID. Paths, SQL connection details, tokens và user identifiers có thể nhạy cảm; không ghi credential và cần redact metadata nhạy cảm.

12. **Bài 12:** Cùng path có thể chứa bytes khác nhau. Snapshot ID định danh phiên bản bảng/snapshot; object version định danh object theo provider; SHA-256 fingerprint bytes. ETag không mặc định là MD5; hiểu đúng semantics provider.

13. **Bài 13:** Dùng WHERE created_at>=:start_utc AND created_at<:end_utc AND market=:market rồi truyền dict params cho driver. Bind parameters tách value khỏi SQL và tránh injection/quoting lỗi. Không dùng bind parameter cho identifier tùy ý.

14. **Bài 14:** Scheduler cấp execution ID ổn định cho cùng logical job; dùng làm idempotency key. Ghi output vào staging/run directory, xác nhận thành công rồi publish một lần theo key; retry kiểm tra trạng thái đã publish và không append duplicate.

15. **Bài 15:** Kiểm tra APP_ENV, config source/overlay, effective config đã redact, input path sau resolve, file existence, mount/container volume, service account permissions, snapshot/version, schema và as-of. Không dump toàn bộ environment hoặc secret vào log.

16. **Bài 16:** Xác nhận Python/package lock; đường dẫn theo Linux/container; project root; mount và URI; config base+prod overlay; biến allowlist; secret identity; data snapshot/as-of; seed và random state; timezone; output run ID; quyền filesystem; manifest và logging; test config trước pipeline; so sánh kết quả với baseline.

## 19. Checklist và ghi nhớ

### 19.1. Checklist trước mỗi lần chạy

**Cấu hình**
- [ ] Base và environment overlay đúng phiên bản.
- [ ] Environment được chọn tường minh và thuộc allowlist.
- [ ] Thứ tự ưu tiên được công bố, không có override ngoài ý muốn.
- [ ] Nested config merge đúng, không mất key nền.
- [ ] Schema, kiểu và miền giá trị đã validate.
- [ ] Biến môi trường chỉ dùng các khóa được cho phép.
- [ ] Secret lấy từ secret manager/runtime identity; không nằm trong config hoặc Git.

**Đường dẫn và dữ liệu**
- [ ] Project root được truyền rõ ràng.
- [ ] Local path được resolve theo OS chạy thực tế.
- [ ] Remote URI dùng adapter/SDK phù hợp.
- [ ] Allowed roots và filesystem permissions phù hợp.
- [ ] Input tồn tại, schema/grain đúng, snapshot/as-of được ghi.
- [ ] Cohort/outcome đã đủ maturity và quy tắc late-arrival rõ.

**Tái lập và đầu ra**
- [ ] Seed, tham số và package versions được ghi.
- [ ] Config hiệu lực được canonicalize và fingerprint.
- [ ] Run ID/idempotency key không ghi đè output cũ.
- [ ] Manifest có code version, data version, config và output location.
- [ ] Manifest được ghi an toàn; log/metadata đã redact.
- [ ] SQL dùng bind parameters cho giá trị.
- [ ] Pipeline fail fast khi config/data không hợp lệ.
- [ ] Retry không nhân đôi output hoặc downstream publish.

### 19.2. Ghi nhớ

- Kết quả phân tích phụ thuộc **code, data, config, environment và runtime**; chỉ lưu code chưa đủ để tái lập.
- Tách cấu hình nền, overlay dev/staging/prod, biến môi trường allowlist và CLI overrides; công bố thứ tự ưu tiên.
- Deep merge phải giữ các khóa base chưa được override; validation cần kiểm tra cấu trúc, kiểu và miền giá trị.
- Dùng project root và pathlib cho local paths; xử lý object-storage URI bằng adapter riêng.
- Đường dẫn tương đối giúp di chuyển giữa máy Windows, Linux và container; path resolution vẫn cần allowed roots và quyền filesystem.
- Không commit secret, không in secret ra log, không truyền password qua CLI; dùng secret manager hoặc workload identity.
- Seed giúp kiểm soát một phần randomness nhưng không đảm bảo deterministic tuyệt đối.
- Lưu effective config, fingerprint, code commit, data snapshot, package versions, as-of và run ID.
- Output theo từng run giúp audit và tránh ghi đè; scheduler cần idempotency khi retry.
- Dùng SQL bind parameters cho giá trị, không ghép chuỗi đầu vào vào câu lệnh.
- Một pipeline đáng tin cậy phải **dừng sớm khi cấu hình sai** và ghi lại đủ bằng chứng để người khác kiểm tra.

Tư duy **“khóa cấu hình → chọn môi trường → hợp nhất theo thứ tự → xác thực → giải quyết đường dẫn → nhận diện snapshot dữ liệu → kiểm soát seed và phiên bản → tạo run ID/manifest → thực thi → kiểm tra và publish đầu ra có idempotency”** giúp người làm DATA_ANALYTICS quản lý cấu hình, tham số và đường dẫn theo môi trường một cách nhất quán, an toàn và có thể tái lập.

