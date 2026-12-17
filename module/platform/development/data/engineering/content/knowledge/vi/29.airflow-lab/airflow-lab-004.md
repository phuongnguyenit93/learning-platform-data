# Gọi dbt theo selector trong DAG, kiểm tra mã thoát và lưu manifest cùng run results theo lần chạy

Một task Airflow chạy lệnh dbt rồi trả success sau khi lệnh kết thúc chưa đủ để vận hành pipeline. Cần biết lệnh đã chọn đúng tài nguyên, mã thoát có thành công hay không và manifest/run results thuộc chính invocation nào. Nếu mọi lần chạy dùng chung thư mục target, lần sau có thể ghi đè bằng chứng của lần trước hoặc làm một task lỗi đọc nhầm artifact cũ.

Bài thực hành xây một dự án dbt nhỏ và một DAG gọi **dbt build theo named selector**, lưu log cùng artifact vào thư mục riêng cho từng lần thực thi. Task chỉ thành công sau khi kiểm tra mã thoát, danh tính invocation, tập tài nguyên và trạng thái kết quả.

Các ngày, dữ liệu và tên đường dẫn là giả định phục vụ lab. **Mã và lệnh dưới đây chưa được thực thi trong quá trình soạn bài.** Các kết quả PASS là kỳ vọng để người học đối chiếu sau khi tự chạy, không phải báo cáo một môi trường đã được kiểm chứng.

## 1. Môi trường và những ranh giới cần giữ

Mốc phiên bản của ví dụ:

| Thành phần | Phiên bản được dùng để đối chiếu |
|---|---|
| Python | 3.11 |
| Airflow | 2.10.5 |
| dbt-core | 1.9.4 |
| dbt-duckdb | 1.9.2 |
| Kho dữ liệu lab | Một file DuckDB riêng cho mỗi invocation |

Hai gói dbt có các bản phát hành tương ứng trên PyPI; đây là mốc ví dụ, không phải khuyến nghị phiên bản mới nhất. [dbt-core 1.9.4](https://pypi.org/project/dbt-core/1.9.4/), [dbt-duckdb 1.9.2](https://pypi.org/project/dbt-duckdb/1.9.2/).

Airflow và dbt dùng hai virtualenv riêng. DAG gọi đường dẫn executable dbt bằng subprocess; không cần import dbt hoặc duckdb vào tiến trình Airflow. Cách này giúp tránh buộc dependency của scheduler và dependency của công cụ biến đổi vào cùng một môi trường.

Bài dùng Bash trên Linux, với các đường dẫn trong chính môi trường đó. Nếu làm từ Windows, dùng một môi trường Linux đã chuẩn bị và giữ nhất quán đường dẫn nhìn thấy bởi Airflow, dbt và các lệnh đọc artifact.

### Chuẩn bị trong một thư mục lab riêng

~~~bash
export DBT_LAB_ROOT="$PWD"
export AIRFLOW_HOME="$PWD/.airflow-lab"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__EXECUTOR=SequentialExecutor

python3.11 -m venv .venv-airflow
.venv-airflow/bin/python -m pip install "apache-airflow==2.10.5" --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-2.10.5/constraints-3.11.txt"

python3.11 -m venv .venv-dbt
.venv-dbt/bin/python -m pip install "dbt-core==1.9.4" "dbt-duckdb==1.9.2"
.venv-dbt/bin/python -m pip check

export DBT_LAB_EXECUTABLE="$PWD/.venv-dbt/bin/dbt"

mkdir -p dags profiles dbt_project/models dbt_project/seeds dbt_project/tests artifacts
.venv-airflow/bin/airflow db migrate
.venv-airflow/bin/airflow version
"$DBT_LAB_EXECUTABLE" --version
~~~

Giữ các biến môi trường trong cùng shell cho các bước sau. Xác nhận phiên bản công cụ và ghi lại dependency đã phân giải nếu cần tái lập môi trường. Việc ghim hai gói cấp cao chưa tự khóa mọi dependency bắc cầu cho mọi thời điểm cài.

Airflow metadata database phải là database riêng của lab. Đối chiếu cấu hình môi trường nếu shell đã có một kết nối Airflow khác. Các lần dag.test trong bài sẽ thực thi task và ghi metadata; không chạy các ví dụ này trỏ vào môi trường sản xuất.

## 2. Selector, mã thoát và artifact là ba bằng chứng khác nhau

| Bằng chứng | Câu hỏi được trả lời |
|---|---|
| Selector cùng code project | Định chọn tài nguyên nào? |
| Mã thoát của subprocess | Invocation kết thúc thành công hay lỗi theo CLI? |
| run_results.json | Các node nào có kết quả và trạng thái/timing gì? |
| manifest.json | Những node đó là tài nguyên gì, thuộc project và dependency nào? |
| Metadata wrapper | Invocation dbt này gắn với Airflow run, task, lần thử và khoảng dữ liệu nào? |

Trong dbt-core 1.9.4, --selector nhận tên được định nghĩa trong selectors.yml. Bài dùng cú pháp đó, không dùng cú pháp selector mới của một phiên bản khác. [Tham số CLI dbt-core 1.9.4](https://github.com/dbt-labs/dbt-core/blob/v1.9.4/core/dbt/cli/params.py).

dbt quy ước mã 0 là thành công, 1 cho lỗi được xử lý và 2 cho lỗi không được xử lý theo tài liệu. Wrapper phải coi mọi mã khác 0 là thất bại; không chỉ bắt riêng một mã. Trên hệ điều hành, tiến trình bị signal hoặc không khởi động được cũng cần được ghi nhận riêng. [Mã thoát dbt](https://docs.getdbt.com/reference/exit-codes).

Mã 0 vẫn cần được đối chiếu với hợp đồng selection. Một selector không chọn gì có thể không tạo báo cáo mong muốn; “không có node lỗi” chưa chứng minh sản phẩm cần xây đã được thực hiện.

Manifest có thể chứa tài nguyên ngoài selector, còn run results là bằng chứng kết quả của invocation. Vì thế không đếm model trong manifest để tuyên bố nó đã chạy. [Manifest JSON](https://docs.getdbt.com/reference/artifacts/manifest-json), [run results JSON](https://docs.getdbt.com/reference/artifacts/run-results-json).

## 3. Tạo dự án dbt nhỏ có một nhánh không được chọn

Cấu trúc cần tạo:

~~~text
dbt_project/
    dbt_project.yml
    selectors.yml
    seeds/transactions.csv
    models/stg_transactions.sql
    models/sales_daily.sql
    models/debug_only.sql
    models/schema.yml
    tests/sales_nonnegative.sql
profiles/
    profiles.yml
dags/
    dbt_selector_lab.py
artifacts/
~~~

Trong bài, mọi event_at_utc là timestamp được quy ước UTC, không mang độ lệch múi giờ trong CSV. Task Airflow truyền hai giới hạn UTC cùng định dạng để model lọc dữ liệu.

Lưu dbt_project/dbt_project.yml:

~~~yaml
name: airflow_dbt_lab
version: "1.0.0"
config-version: 2
profile: airflow_dbt_lab
require-dbt-version: [">=1.9.4", "<1.10.0"]

model-paths: ["models"]
seed-paths: ["seeds"]
test-paths: ["tests"]

models:
  airflow_dbt_lab:
    +materialized: table
~~~

Lưu dbt_project/selectors.yml:

~~~yaml
selectors:
  - name: daily_sales
    description: Build sales_daily and its parents for the lab
    definition: "+sales_daily"
~~~

Dấu + phía trước yêu cầu chọn cả các tổ tiên cần thiết. Với project đang xây, nhánh được chọn là seed transactions → stg_transactions → sales_daily, cùng các data test được chọn theo quan hệ.

Lưu profiles/profiles.yml:

~~~yaml
airflow_dbt_lab:
  target: lab
  outputs:
    lab:
      type: duckdb
      path: "{{ env_var('DBT_LAB_DATABASE') }}"
      schema: analytics
      threads: 1
~~~

DBT_LAB_DATABASE sẽ được wrapper đặt riêng cho invocation. Không nhúng mật khẩu hay cấu hình nguồn thật vào fixture. Adapter dbt-duckdb hỗ trợ profile path tới file DuckDB và schema/threads cho môi trường lab. [Profile dbt-duckdb 1.9.2](https://pypi.org/project/dbt-duckdb/1.9.2/).

Lưu dbt_project/seeds/transactions.csv:

~~~csv
event_id,event_at_utc,status,currency,amount_minor
E1,2024-01-10 00:00:00,paid,USD,3000
E2,2024-01-10 12:00:00,paid,USD,4000
E3,2024-01-10 23:59:59,paid,EUR,2000
E4,2024-01-10 15:00:00,cancelled,USD,5000
E5,2024-01-11 00:00:00,paid,USD,900
~~~

Lưu dbt_project/models/stg_transactions.sql:

~~~sql
select
    cast(event_id as varchar) as event_id,
    cast(event_at_utc as timestamp) as event_at_utc,
    cast(status as varchar) as status,
    cast(currency as varchar) as currency,
    cast(amount_minor as bigint) as amount_minor
from {{ ref('transactions') }}
~~~

Lưu dbt_project/models/sales_daily.sql:

~~~sql
select
    cast(event_at_utc as date) as report_date,
    currency,
    count(*) as transaction_count,
    sum(amount_minor) as total_minor
from {{ ref('stg_transactions') }}
where status = 'paid'
  and event_at_utc >= cast('{{ var("interval_start") }}' as timestamp)
  and event_at_utc < cast('{{ var("interval_end") }}' as timestamp)
group by 1, 2
~~~

Lưu dbt_project/models/debug_only.sql:

~~~sql
select 1 as debug_value
~~~

Model này hợp lệ nhưng không nằm trên nhánh daily_sales. Nó dùng để chứng minh rằng có mặt trong manifest không đồng nghĩa đã được build.

Lưu dbt_project/models/schema.yml:

~~~yaml
version: 2

models:
  - name: sales_daily
    columns:
      - name: report_date
        tests:
          - not_null
      - name: currency
        tests:
          - not_null
~~~

Lưu dbt_project/tests/sales_nonnegative.sql:

~~~sql
select *
from {{ ref('sales_daily') }}
where total_minor < 0
~~~

Data test dạng SQL này đạt khi truy vấn không trả dòng vi phạm. Bài chưa kiểm tra mọi yêu cầu chất lượng của giao dịch thật, chẳng hạn khóa sự kiện duy nhất hoặc tỷ giá.

Với khoảng [2024-01-10 00:00 UTC, 2024-01-11 00:00 UTC), đáp án dữ liệu là:

| report_date | currency | transaction_count | total_minor |
|---|---|---:|---:|
| 2024-01-10 | EUR | 1 | 2000 |
| 2024-01-10 | USD | 2 | 7000 |

E4 cancelled không được cộng. E5 nằm đúng biên cuối và bị loại. Không cộng EUR và USD thành một tổng tiền chung khi chưa có quy tắc quy đổi.

### Thăm dò selector trước khi chạy DAG

Trong shell đã chuẩn bị, có thể xem selection bằng một thư mục thăm dò riêng:

~~~bash
mkdir -p artifacts/probe

export DBT_LAB_DATABASE="$DBT_LAB_ROOT/artifacts/probe/probe.duckdb"

"$DBT_LAB_EXECUTABLE" ls --project-dir "$DBT_LAB_ROOT/dbt_project" --profiles-dir "$DBT_LAB_ROOT/profiles" --target-path "$DBT_LAB_ROOT/artifacts/probe/target" --selector daily_sales --vars '{"interval_start":"2024-01-10 00:00:00","interval_end":"2024-01-11 00:00:00"}' --output name
~~~

Đây là phép thăm dò, không phải invocation build của Airflow. Không lấy manifest ở probe để ghép với run_results của task về sau.

Kỳ vọng tập chọn bao gồm một seed, hai model và ba data test. Tên đầy đủ của generic test có thể gồm phần định danh sinh tự động; kiểm tra theo resource type và quan hệ, không đoán mọi unique_id từ tên file.

## 4. Lưu artifact trực tiếp theo invocation

Mỗi lần gọi dbt có vùng riêng:

~~~text
artifacts/
  dag=lab_dbt_selector/
    run=<hash của Airflow run_id>/
      task=dbt_build/
        try=1/
          invocation=<UUID của wrapper>/
            request.json
            project_snapshot/
            stdout.log
            logs/dbt.log
            target/manifest.json
            target/run_results.json
            warehouse.duckdb
            audit.json
            decision.json
~~~

UUID của wrapper dùng để tạo thư mục chưa tồn tại; nó khác metadata.invocation_id do dbt sinh. audit.json nối hai danh tính sau khi dbt đã tạo artifact.

| Danh tính | Phạm vi |
|---|---|
| Airflow run_id | Một lần chạy workflow |
| task_id, try_number | Task và số lần thử mà Airflow ghi nhận |
| Wrapper UUID | Một lần gọi executable, kể cả số lần thử bị dùng lại trong local test |
| dbt invocation_id | Danh tính invocation do dbt ghi trong metadata artifact |
| Khoảng dữ liệu | Phạm vi nghiệp vụ, không phải số lần thử |

Không chỉ dùng try_number làm tên duy nhất: khi chạy thử hoặc làm lại lịch sử, cùng một số có thể xuất hiện trong những ngữ cảnh khác. Không đưa run_id thô vào đường dẫn nếu nó chứa ký tự không phù hợp; bản đầy đủ vẫn được lưu trong request metadata.

target-path của chính lệnh build được đặt vào vùng này. Artifact đã sinh nằm ở nơi lưu từ đầu, thay vì chờ một task downstream success sao chép từ target dùng chung.

dbt mặc định ghi artifact vào target và có cờ điều khiển viết JSON/đường dẫn. Bài bật write-json tường minh và chọn target-path riêng cho invocation. [JSON artifacts và target path](https://docs.getdbt.com/reference/global-configs/json-artifacts).

### Lưu cả khi thất bại

Một model/test lỗi vẫn có thể tạo manifest và run results cần chẩn đoán. Ngược lại, lỗi trước khi parse, executable không tồn tại hoặc tiến trình bị dừng có thể chưa tạo đủ hai file.

Không tạo run_results giả để lấp chỗ trống. audit phải ghi present/missing/invalid cùng log và return code quan sát được. Task thất bại vẫn cần để lại thư mục có request và bằng chứng đã có.

Trong lab, thư mục artifact là filesystem cục bộ có thể đọc lại sau task. Với worker tạm thời, cần volume dùng chung hoặc đẩy bundle sang kho bền vững. Nếu máy bị hủy cứng, một khối finally không được bảo đảm chạy; phải thiết kế thu thập và phát hiện invocation không hoàn tất theo vòng đời worker thực tế.

## 5. Mã DAG: hàm lưu bằng chứng và kiểm tra artifact

Lưu các khối mã ở phần 5 và 6 liên tiếp trong dags/dbt_selector_lab.py. Đây là một file tự chứa cho môi trường lab đã chuẩn bị; không cần tạo thêm package Python.

~~~python
import hashlib
import json
import logging
import os
import shutil
import subprocess
import uuid
from pathlib import Path

import pendulum

from airflow.decorators import dag, task
from airflow.exceptions import AirflowException
from airflow.operators.python import get_current_context
from airflow.timetables.interval import CronDataIntervalTimetable


LOGGER = logging.getLogger(__name__)
SELECTOR = "daily_sales"
REQUIRED_RESOURCES = {
    "seed.airflow_dbt_lab.transactions",
    "model.airflow_dbt_lab.stg_transactions",
    "model.airflow_dbt_lab.sales_daily",
}
UNSELECTED_MODEL = "model.airflow_dbt_lab.debug_only"


def _now():
    return pendulum.now("UTC").isoformat()


def _write_json(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )


def _snapshot_project(source, target):
    target.mkdir()
    for filename in ("dbt_project.yml", "selectors.yml"):
        shutil.copy2(source / filename, target / filename)
    for directory in ("models", "seeds", "tests"):
        shutil.copytree(source / directory, target / directory)

    return {
        str(path.relative_to(target)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(target.rglob("*"))
        if path.is_file()
    }


def _inspect_artifacts(target):
    inventory = {}
    documents = {}

    for name in ("manifest.json", "run_results.json"):
        path = target / name
        item = {"present": path.is_file()}
        inventory[name] = item

        if not item["present"]:
            continue

        try:
            raw = path.read_bytes()
            item["bytes"] = len(raw)
            item["sha256"] = hashlib.sha256(raw).hexdigest()
            document = json.loads(raw)
            if not isinstance(document, dict):
                raise ValueError("Expected a JSON object")
            documents[name] = document
            item["json_valid"] = True
            item["invocation_id"] = document.get("metadata", {}).get(
                "invocation_id"
            )
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            item["json_valid"] = False
            item["error"] = f"{type(exc).__name__}: {exc}"

    return inventory, documents


def _check_success_contract(documents):
    manifest = documents.get("manifest.json")
    results_doc = documents.get("run_results.json")
    if manifest is None or results_doc is None:
        raise ValueError("Required artifact missing or invalid")

    manifest_meta = manifest["metadata"]
    results_meta = results_doc["metadata"]

    if manifest_meta["dbt_version"] != "1.9.4":
        raise ValueError("Unexpected dbt version in manifest")
    if results_meta["dbt_version"] != "1.9.4":
        raise ValueError("Unexpected dbt version in run results")
    if not manifest_meta["dbt_schema_version"].endswith("/manifest/v12.json"):
        raise ValueError("Unexpected manifest schema")
    if not results_meta["dbt_schema_version"].endswith("/run-results/v6.json"):
        raise ValueError("Unexpected run results schema")

    invocation_id = manifest_meta.get("invocation_id")
    if not invocation_id or invocation_id != results_meta.get("invocation_id"):
        raise ValueError("Artifact invocation IDs do not match")

    if results_doc.get("args", {}).get("which") != "build":
        raise ValueError("Expected artifacts from dbt build")

    rows = results_doc.get("results")
    if not isinstance(rows, list) or not rows:
        raise ValueError("No node results; selection contract not satisfied")

    nodes = manifest["nodes"]
    ids = [row["unique_id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Repeated unique_id in run results")
    if not REQUIRED_RESOURCES.issubset(ids):
        raise ValueError("Expected seed/model did not run")
    if UNSELECTED_MODEL in ids:
        raise ValueError("debug_only unexpectedly ran")
    if UNSELECTED_MODEL not in nodes:
        raise ValueError("Lab manifest must include debug_only")

    tests = []
    summary = []

    for row in rows:
        unique_id = row["unique_id"]
        if unique_id not in nodes:
            raise ValueError(f"Result node absent from manifest: {unique_id}")

        resource_type = nodes[unique_id]["resource_type"]
        status = row["status"]

        if resource_type == "test":
            tests.append(unique_id)
            if status != "pass":
                raise ValueError(f"Test not passed: {unique_id}, {status}")
        elif resource_type in {"seed", "model"}:
            if status != "success":
                raise ValueError(f"Resource not successful: {unique_id}, {status}")
        else:
            raise ValueError(f"Unexpected resource type: {resource_type}")

        summary.append({
            "unique_id": unique_id,
            "resource_type": resource_type,
            "status": status,
        })

    if len(rows) != 6 or len(tests) != 3:
        raise ValueError("Expected 3 seed/model results and 3 data tests")

    return {
        "dbt_invocation_id": invocation_id,
        "node_results": summary,
    }
~~~

Điều kiện six-node là hợp đồng của **project lab cố định này**, không phải quy tắc áp dụng cho mọi project. Khi thêm model/test hợp lệ, phải cập nhật hợp đồng có chủ đích.

Wrapper join run_results.results[].unique_id với manifest.nodes. Schema của manifest và run results có phiên bản riêng; bài kiểm tra đúng các schema đã chọn thay vì giả định số schema bằng dbt version. [Manifest JSON và phiên bản schema](https://docs.getdbt.com/reference/artifacts/manifest-json), [cấu trúc run results](https://docs.getdbt.com/reference/artifacts/run-results-json).

Chính sách lab yêu cầu data test phải pass. Nếu người học đổi test thành warn, một invocation có thể có mã thoát 0 nhưng vẫn bị wrapper từ chối vì không đạt chính sách này. Không âm thầm coi mọi warning là lỗi trong mọi tổ chức; hãy ghi rõ hợp đồng đang áp dụng.

## 6. Mã DAG: gọi subprocess, lưu trước khi ném lỗi

Dán tiếp phần sau trong cùng file:

~~~python
@dag(
    dag_id="lab_dbt_selector",
    start_date=pendulum.datetime(2024, 1, 10, tz="UTC"),
    schedule=CronDataIntervalTimetable("0 0 * * *", timezone="UTC"),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 0},
    tags=["lab", "dbt", "artifacts"],
)
def dbt_selector_lab():

    @task(multiple_outputs=False)
    def dbt_build():
        context = get_current_context()
        root = Path(os.environ["DBT_LAB_ROOT"]).resolve()
        executable = Path(os.environ["DBT_LAB_EXECUTABLE"]).resolve()
        start = context["data_interval_start"].in_timezone("UTC")
        end = context["data_interval_end"].in_timezone("UTC")

        if start != start.start_of("day") or end != start.add(days=1):
            raise AirflowException("Expected one UTC day")

        run_id = context["run_id"]
        run_token = hashlib.sha256(run_id.encode("utf-8")).hexdigest()[:20]
        wrapper_id = uuid.uuid4().hex
        task_instance = context["ti"]

        work = (
            root / "artifacts"
            / "dag=lab_dbt_selector"
            / f"run={run_token}"
            / f"task={task_instance.task_id}"
            / f"try={task_instance.try_number}"
            / f"invocation={wrapper_id}"
        )
        work.mkdir(parents=True, exist_ok=False)

        project = work / "project_snapshot"
        target = work / "target"
        log_dir = work / "logs"
        database = work / "warehouse.duckdb"

        variables = {
            "interval_start": start.strftime("%Y-%m-%d %H:%M:%S"),
            "interval_end": end.strftime("%Y-%m-%d %H:%M:%S"),
        }

        command = [
            str(executable),
            "build",
            "--selector", SELECTOR,
            "--project-dir", str(project),
            "--profiles-dir", str(root / "profiles"),
            "--target", "lab",
            "--target-path", str(target),
            "--log-path", str(log_dir),
            "--vars", json.dumps(variables),
            "--threads", "1",
            "--write-json",
            "--no-partial-parse",
            "--no-send-anonymous-usage-stats",
        ]

        request = {
            "airflow_dag_id": "lab_dbt_selector",
            "airflow_run_id": run_id,
            "task_id": task_instance.task_id,
            "try_number": task_instance.try_number,
            "wrapper_invocation_id": wrapper_id,
            "selector": SELECTOR,
            "interval_start": start.isoformat(),
            "interval_end_exclusive": end.isoformat(),
            "command_argv": command,
            "started_at": _now(),
        }
        _write_json(work / "request.json", request)

        child_env = os.environ.copy()
        child_env["DBT_LAB_DATABASE"] = str(database)

        returncode = None
        execution_error = None
        project_hashes = {}

        LOGGER.info("dbt artifact directory: %s", work)

        try:
            project_hashes = _snapshot_project(root / "dbt_project", project)
            with (work / "stdout.log").open("wb") as output:
                completed = subprocess.run(
                    command,
                    cwd=project,
                    env=child_env,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                    timeout=300,
                    check=False,
                )
                returncode = completed.returncode
        except subprocess.TimeoutExpired as exc:
            execution_error = f"TIMEOUT: {exc}"
        except Exception as exc:
            execution_error = f"{type(exc).__name__}: {exc}"
        finally:
            inventory, documents = _inspect_artifacts(target)
            audit = {
                **request,
                "finished_at": _now(),
                "returncode": returncode,
                "execution_error": execution_error,
                "project_file_sha256": project_hashes,
                "artifacts": inventory,
                "database_path": str(database),
            }
            _write_json(work / "audit.json", audit)

        errors = []
        contract = None

        if execution_error is not None:
            errors.append(execution_error)
        if returncode != 0:
            errors.append(f"DBT_EXIT_NOT_ZERO: {returncode}")

        if not errors:
            try:
                contract = _check_success_contract(documents)
            except Exception as exc:
                errors.append(f"ARTIFACT_CONTRACT: {type(exc).__name__}: {exc}")

        decision = {
            "accepted": not errors,
            "errors": errors,
            "contract": contract,
        }
        _write_json(work / "decision.json", decision)

        if errors:
            raise AirflowException(
                f"dbt invocation rejected; evidence={work}; "
                + " | ".join(errors)
            )

        return {
            "artifact_dir": str(work),
            "dbt_invocation_id": contract["dbt_invocation_id"],
            "interval_start": start.isoformat(),
            "interval_end_exclusive": end.isoformat(),
        }

    @task(multiple_outputs=False)
    def record_success(info):
        work = Path(info["artifact_dir"])
        decision = json.loads((work / "decision.json").read_text(encoding="utf-8"))
        audit = json.loads((work / "audit.json").read_text(encoding="utf-8"))

        if not decision["accepted"] or audit["returncode"] != 0:
            raise AirflowException("Invocation was not accepted")

        for name in ("manifest.json", "run_results.json"):
            actual = hashlib.sha256((work / "target" / name).read_bytes()).hexdigest()
            expected = audit["artifacts"][name]["sha256"]
            if actual != expected:
                raise AirflowException(f"Artifact changed after audit: {name}")

        _write_json(work / "accepted.json", info)
        LOGGER.info("Accepted dbt invocation: %s", info)
        return info

    record_success(dbt_build())


dag = dbt_selector_lab()


if __name__ == "__main__":
    run = dag.test(
        execution_date=pendulum.datetime(2024, 1, 11, tz="UTC"),
    )
    if run.state != "success":
        raise SystemExit("DBT_LAB_RUN_FAILED")

    if (
        run.data_interval_start != pendulum.datetime(2024, 1, 10, tz="UTC")
        or run.data_interval_end != pendulum.datetime(2024, 1, 11, tz="UTC")
    ):
        raise SystemExit("DBT_LAB_INTERVAL_MISMATCH")

    info = run.get_task_instance("dbt_build").xcom_pull(task_ids="dbt_build")
    print("DBT_LAB_RUN_OK")
    print(json.dumps(info, ensure_ascii=False, indent=2))
~~~

Đoạn gọi dùng danh sách đối số, không dùng shell=True hoặc nối chuỗi lệnh từ tham số người dùng. JSON vars được truyền như một đối số. Airflow chỉ nhận object tham chiếu nhỏ sau khi task đạt hợp đồng, không nhận toàn bộ manifest qua XCom.

Mã CLI build của dbt-core 1.9.4 hỗ trợ selector, target-path, vars và các cờ đang dùng. [CLI build dbt-core 1.9.4](https://github.com/dbt-labs/dbt-core/blob/v1.9.4/core/dbt/cli/main.py).

## 7. Những điều mã wrapper đang bảo đảm

Trình tự quan trọng là:

~~~text
Tạo thư mục invocation mới
    -> ghi request
    -> chụp project lab và băm nội dung
    -> gọi dbt với target/log/database riêng
    -> giữ nguyên return code
    -> kiểm kê artifact trong finally
    -> ghi audit
    -> đánh giá hợp đồng
    -> ghi decision
    -> báo lỗi Airflow nếu không đạt
~~~

Không có task “archive artifacts” chỉ chạy sau khi dbt thành công. Khi subprocess trả lỗi, chính task đã ghi artifact/log vào vùng riêng rồi ném exception. Downstream record_success bị chặn; bằng chứng của lần thất bại vẫn có thể được tra từ đường dẫn trong log.

Trong trường hợp artifact đã có nhưng mã thoát khác 0, decision vẫn không được accepted. Trong trường hợp mã thoát 0 nhưng thiếu artifact hoặc sai selection, task cũng thất bại.

### Đường dẫn riêng chưa phải tính nguyên tử của dữ liệu

Lab dùng warehouse.duckdb mới cho từng invocation, nên không có hai lần chạy tranh cùng bảng. Một lần lỗi có thể để lại database với các model đã được xây trước điểm lỗi; nó là kết quả từng phần phục vụ chẩn đoán, không tự trở thành bản công bố hợp lệ.

dbt build không hứa giao dịch nguyên tử bao trùm mọi model và test trong project. Một test thất bại không tự hoàn tác tất cả model trước đó. Muốn xuất bản dataset từ staging vào kho chung phải có giao thức riêng theo công nghệ đích.

accepted.json của bài chỉ đánh dấu **invocation đạt hợp đồng lab**. Nó không phải chứng nhận một sản phẩm trong warehouse dùng chung đã được công bố cho người dùng.

### Cách xử lý thời gian chờ

subprocess.run có timeout 300 giây trong ví dụ. Khi timeout, wrapper ghi execution_error, returncode=None nếu chưa lấy được mã và kiểm kê artifact còn lại.

Không gán mã dbt giả như 1 cho timeout hay FileNotFoundError. Giữ riêng mã tiến trình nếu quan sát được và loại lỗi wrapper để biết dbt có thực sự được khởi động hay không.

Cơ chế này phù hợp dbt/DuckDB cục bộ. Với adapter nộp truy vấn từ xa, kết thúc tiến trình CLI chưa tự bảo đảm truy vấn kho dữ liệu đã hủy. Cần thêm cơ chế job/query ID, hủy và xác minh trạng thái theo nền tảng nếu mở rộng lab.

### Quyền ghi và lưu trữ bền vững

Audit không thể được hứa “luôn ghi” nếu chính ổ artifact hết dung lượng hoặc worker bị mất đột ngột. Lỗi ghi audit phải làm task không được công nhận thành công, và hệ quan sát cần phát hiện thư mục invocation có request nhưng thiếu dấu hoàn tất.

Nếu chuyển sang object storage, có thể ghi từng object bất biến và một index/marker sau khi upload đã xác minh; không giả định thao tác đổi tên thư mục có ngữ nghĩa như filesystem local. Bundle có thể chứa SQL biên dịch hoặc thông tin relation, nên chỉ cấp quyền đọc theo phạm vi cần thiết.

Bài không đưa profiles.yml vào archive vì profile thật có thể chứa thông tin kết nối. Với profile lab không có secret, vẫn cần ghi nhận cấu hình môi trường bằng cách phù hợp nếu muốn tái lập đầy đủ; không sao chép secret vào audit để đạt mục tiêu truy nguồn.

## 8. Kiểm tra import DAG

Sau khi lưu file, chạy bằng Python của Airflow:

~~~bash
.venv-airflow/bin/python - <<'PY'
from pathlib import Path
import pendulum
from airflow.models.dagbag import DagBag

bag = DagBag(
    dag_folder=str(Path("dags/dbt_selector_lab.py").resolve()),
    include_examples=False,
    safe_mode=False,
)
assert not bag.import_errors, bag.import_errors
assert set(bag.dags) == {"lab_dbt_selector"}

dag = bag.dags["lab_dbt_selector"]
assert set(dag.task_ids) == {"dbt_build", "record_success"}
assert dag.get_task("dbt_build").downstream_task_ids == {"record_success"}

interval = dag.timetable.infer_manual_data_interval(
    run_after=pendulum.datetime(2024, 1, 11, tz="UTC"),
)
assert interval.start == pendulum.datetime(2024, 1, 10, tz="UTC")
assert interval.end == pendulum.datetime(2024, 1, 11, tz="UTC")

print("DBT_DAG_IMPORT_OK")
PY
~~~

Import không gọi executable dbt và chưa đọc project snapshot. Nếu nạp file đã chạy build, có thể bạn đã đưa subprocess ra mức khai báo.

Với timetable ngày của Airflow 2.10.5, mốc test ngày 11 suy ra manual data interval hoàn tất liền trước là ngày 10. Khối main kiểm tra lại khoảng sau lần test; không chỉ dựa vào tên execution_date để đoán kỳ nghiệp vụ.

Chưa có DBT_DAG_IMPORT_OK nghĩa là phải đọc import_errors và kiểm tra phiên bản/import/indent trước khi chạy thật. Import đạt chỉ xác nhận định nghĩa nạp được và cấu trúc phù hợp; nó chưa kiểm tra kết nối dbt hoặc dữ liệu.

## 9. Chạy thử và đọc bundle của đúng invocation

Chạy trong shell đã giữ các biến môi trường:

~~~bash
.venv-airflow/bin/python dags/dbt_selector_lab.py
~~~

Kỳ vọng task dbt_build gọi một build với selector daily_sales, mã thoát 0, hợp đồng artifact đạt; sau đó record_success tạo accepted.json. Các dòng cuối có dạng:

~~~text
DBT_LAB_RUN_OK
{
  "artifact_dir": "<đường dẫn invocation>",
  "dbt_invocation_id": "<ID do dbt sinh>",
  "interval_start": "...",
  "interval_end_exclusive": "..."
}
~~~

Đây là mẫu kỳ vọng, không phải log đã thực thi. Sao chép đúng artifact_dir của invocation cần xem vào một biến:

~~~bash
export DBT_INSPECT_DIR="/duong/dan/invocation/duoc/in/ra"
~~~

Không tìm file target/manifest.json trong project gốc rồi kết luận nó thuộc task vừa chạy. Wrapper đã truyền target-path khác. Không lấy “thư mục invocation mới nhất” nếu đang có nhiều người hoặc nhiều run làm việc; chọn theo run/task/bằng chứng của ca cần xem.

### Kiểm tra metadata và kết quả node

~~~bash
.venv-airflow/bin/python - <<'PY'
import json
import os
from pathlib import Path

work = Path(os.environ["DBT_INSPECT_DIR"])
audit = json.loads((work / "audit.json").read_text(encoding="utf-8"))
decision = json.loads((work / "decision.json").read_text(encoding="utf-8"))
manifest = json.loads((work / "target/manifest.json").read_text(encoding="utf-8"))
results = json.loads((work / "target/run_results.json").read_text(encoding="utf-8"))

assert audit["returncode"] == 0
assert audit["execution_error"] is None
assert decision["accepted"] is True
assert (
    manifest["metadata"]["invocation_id"]
    == results["metadata"]["invocation_id"]
    == decision["contract"]["dbt_invocation_id"]
)

for item in results["results"]:
    node = manifest["nodes"][item["unique_id"]]
    print(node["resource_type"], node["name"], item["status"])

assert "model.airflow_dbt_lab.debug_only" in manifest["nodes"]
assert "model.airflow_dbt_lab.debug_only" not in {
    item["unique_id"] for item in results["results"]
}
print("DBT_ARTIFACTS_OK")
PY
~~~

Tập node mong đợi:

| Loại | Tài nguyên | Trạng thái |
|---|---|---|
| seed | transactions | success |
| model | stg_transactions | success |
| model | sales_daily | success |
| test | not_null cho report_date | pass |
| test | not_null cho currency | pass |
| test | sales_nonnegative | pass |

Thứ tự kết quả có thể theo lịch thực thi; bài không yêu cầu khớp thứ tự bảng. Dùng unique_id để nối thông tin thay vì vị trí trong array.

### Đối chiếu dữ liệu kho, không chỉ artifact

Dùng Python của môi trường dbt để có duckdb:

~~~bash
.venv-dbt/bin/python - <<'PY'
import os
from pathlib import Path
from datetime import date

import duckdb

database = Path(os.environ["DBT_INSPECT_DIR"]) / "warehouse.duckdb"
connection = duckdb.connect(str(database), read_only=True)
try:
    rows = connection.execute(
        """
        select report_date, currency, transaction_count, total_minor
        from analytics.sales_daily
        order by currency
        """
    ).fetchall()
finally:
    connection.close()

expected = [
    (date(2024, 1, 10), "EUR", 1, 2000),
    (date(2024, 1, 10), "USD", 2, 7000),
]
assert rows == expected, (rows, expected)
print("DBT_DATA_OK", rows)
PY
~~~

Một test nonnegative cùng not_null chưa đủ phát hiện mọi lỗi tổng hợp. Phép đối chiếu hai dòng ở đây là oracle độc lập cho fixture, bổ sung cho hợp đồng selection và artifact.

## 10. Thử thất bại mà vẫn giữ bằng chứng

Làm từng ca độc lập trong lab. Khôi phục project chuẩn trước khi chuyển sang ca khác, giữ lại bundle của từng lần để so sánh.

| Ca | Thay đổi có chủ đích | Điều cần quan sát |
|---|---|---|
| F1 — Model SQL lỗi | Dùng một tên cột không tồn tại trong sales_daily | Mã thoát khác 0; task failed; log và artifact đã sinh vẫn còn |
| F2 — Data test fail | Đổi sales_nonnegative thành truy vấn trả các dòng total_minor >= 0 | Kết quả test fail; invocation không accepted |
| F3 — Selector sai tên | Đổi SELECTOR sang tên không khai báo | CLI lỗi; không lấy artifact cũ để thay thế phần thiếu |
| F4 — Selection rỗng | Đổi definition của daily_sales thành một tag không tồn tại | Dù mã thoát có thể là 0, hợp đồng không có expected node nên bị từ chối |
| F5 — Chọn thừa | Đổi selector để bao gồm debug_only | Hợp đồng phát hiện nhánh ngoài phạm vi |
| F6 — dbt không khởi động | Trỏ DBT_LAB_EXECUTABLE tới đường không có executable | returncode có thể là None; execution_error ghi lỗi; không tạo mã dbt giả |
| F7 — Artifact bị thay | Sau build, thay nội dung một artifact trước khi kiểm tra hash của record_success | Hash không khớp; bước xác nhận từ chối |
| F8 — JSON không được tạo | Bỏ cờ write-json và cấu hình không viết JSON trong một ca riêng | Nếu CLI thành công nhưng artifact thiếu, wrapper vẫn không accepted |

F7 nên thực hiện bằng một phép thử adapter có kiểm soát, không cố sửa file đồng thời trong lúc một task thật đang chạy. Nó kiểm tra tính toàn vẹn sau khi audit, không phải cách vận hành bình thường.

Với F1 hoặc F2, không đoán chính xác mọi node đều có kết quả success/fail. Có thể có node bị skipped do dependency. Cần đọc từng status thực tế và log của cùng invocation. Mọi trạng thái không đáp ứng chính sách lab đều không cho downstream xác nhận thành công.

Đối với F3/F6, manifest hoặc run_results có thể thiếu. audit.json phải phân biệt artifact missing với một file JSON hợp lệ nhưng results rỗng. Không sao chép artifact từ ca thành công trước vào thư mục lỗi.

### Tìm bundle của một lần thất bại

Task có thể không trả XCom nếu thất bại, nhưng log đã ghi dòng:

~~~text
dbt artifact directory: <work>
~~~

Trong lỗi cuối còn có evidence=<work>. Chọn đúng work đó để đọc:

~~~text
request.json
stdout.log nếu tiến trình đã được mở
logs/dbt.log nếu dbt đã ghi log
audit.json
decision.json
target/manifest.json nếu đã sinh
target/run_results.json nếu đã sinh
~~~

Không yêu cầu accepted.json tồn tại cho một lần lỗi. Nó chỉ được tạo sau khi task build và bước xác nhận đều đạt.

Nếu tiến trình Airflow bị dừng cứng trước finally hoặc ổ lưu trữ lỗi, có thể chỉ còn request hay một phần log. Kết luận phù hợp là invocation chưa có bằng chứng hoàn tất, không tự coi là success hoặc tự điền artifact thiếu.

### Mã thoát là đầu vào quyết định, không bị lệnh lưu che mất

Trong cách viết shell có lỗi sau:

~~~text
dbt build ... ; copy artifacts ...
~~~

trạng thái của bước sau có thể che mã thất bại của bước trước tùy cách shell được gọi. Tương tự, ghép lệnh qua tee mà không kiểm soát mã pipeline có thể trả trạng thái của tee.

Bài dùng completed.returncode từ chính tiến trình dbt và lưu trước khi đánh giá. Hoạt động ghi log/audit không được biến mã khác 0 thành thành công chỉ vì việc sao chép file đã thành công.

## 11. Chạy lại và phân biệt attempt với invocation

Giữ nguyên project chuẩn, chạy file DAG hai lần:

~~~bash
.venv-airflow/bin/python dags/dbt_selector_lab.py
.venv-airflow/bin/python dags/dbt_selector_lab.py
~~~

Kỳ vọng hai wrapper UUID khác nhau và hai thư mục invocation riêng, kể cả khi local test sử dụng cùng run_id hoặc số lần thử tương tự. dbt_invocation_id cũng phải được đối chiếu theo từng bundle.

| Thuộc tính | Giữa hai lần chạy cùng fixture |
|---|---|
| Khoảng dữ liệu | Giữ nguyên ngày 10 |
| Selector và project snapshot content | Giữ nguyên nếu source project không đổi |
| Kết quả doanh thu | EUR=2000, USD=7000 như nhau |
| Đường artifact và database | Khác cho mỗi invocation |
| Wrapper UUID và dbt invocation_id | Khác cho mỗi lần gọi |
| Hash toàn manifest/run results | Có thể khác do metadata invocation/timestamp |
| Bằng chứng lần trước | Còn nguyên, không bị target dùng chung ghi đè |

Không so hash toàn artifact rồi yêu cầu nó giống nhau để chứng minh tính lặp an toàn. Artifact chứa thời điểm, invocation ID và có thể chứa đường dẫn của snapshot. Hãy so nội dung nghiệp vụ và các thuộc tính version/selection phù hợp; hash dùng để kiểm tra một file đã lưu có bị đổi sau đó không.

Project snapshot của mỗi lần giúp giữ đúng SQL/seed đã thực thi. Source project vẫn phải được triển khai nhất quán và không bị chỉnh giữa lúc snapshot. Trong sản xuất, nên gắn revision hoặc artifact triển khai bất biến, khóa dependency và chính sách chọn dữ liệu nguồn; snapshot các file lab chưa thay thế toàn bộ các yêu cầu đó.

### Retry sản xuất cần thêm điều kiện dữ liệu

Trong lab mỗi invocation dùng database riêng, nên gọi lại không cộng vào một bảng chung. Khi thay profile bằng warehouse thật, retry có thể thực hiện lại materialization và side effect.

Cần định nghĩa phạm vi phân vùng, khóa merge, bảng staging, quyền công bố và khả năng xác nhận commit. Lưu manifest/run results theo lần chạy chỉ bảo toàn bằng chứng, không tự tạo exactly-once cho dữ liệu.

Nếu production có nhiều task dbt song song, target/log riêng ngăn xung đột artifact nhưng không ngăn hai task ghi cùng relation. Cần phối hợp quyền ghi, schema theo run hoặc cơ chế commit phù hợp.

## 12. Bằng chứng cần ghi nhận sau lab

Một lượt nền đạt cần đối chiếu:

| Phần | Bằng chứng |
|---|---|
| Định nghĩa DAG | Hai task, một cạnh dbt_build → record_success, không gọi dbt lúc import |
| Khoảng dữ liệu | [2024-01-10 00:00Z, 2024-01-11 00:00Z) |
| Yêu cầu CLI | selector=daily_sales, target-path/log-path riêng, vars đúng khoảng |
| Tiến trình | returncode=0 và không có execution_error |
| Artifact | Hai JSON đọc được, có hash và schema đúng mốc lab |
| Danh tính | invocation_id của hai artifact khớp nhau |
| Selection | Seed transactions, hai model và ba test có kết quả; debug_only không chạy |
| Trạng thái | Seed/model success, ba data test pass theo chính sách lab |
| Dữ liệu | Hai dòng EUR/USD khớp đáp án độc lập |
| Lưu trữ | request, audit, decision và accepted gắn với đúng invocation |
| Lỗi thử | Không accepted; log/artifact đã sinh vẫn được giữ riêng |
| Chạy lại | Bundle cũ còn nguyên và kết quả nghiệp vụ không đổi |

Không yêu cầu manifest chỉ có các node đã chạy. debug_only có mặt trong manifest là chủ đích của ca thử. Muốn biết nó có thực thi hay không, đọc run results và đối chiếu unique_id.

Run results là artifact thực thi, không phải bản sao toàn bộ dữ liệu bảng. Những thông tin như rows_affected phụ thuộc adapter và kiểu thao tác; không dùng chúng thay một truy vấn kiểm tra hai dòng dữ liệu trong bài.

Trong vận hành thật, có thể xây bảng lịch sử từ metadata Airflow, invocation dbt, status và execution_time của node. Phải giữ quan hệ tới bundle gốc và schema artifact, tránh trộn các thế hệ artifact không tương thích thành một cấu trúc không kiểm tra.

## 13. Những lỗi thiết kế cần tránh

| Cách làm | Hậu quả |
|---|---|
| Dùng chung dbt_project/target cho mọi run | Ghi đè, lẫn artifact hoặc dùng nhầm file cũ |
| Chỉ có archive task sau success | Invocation lỗi mất bằng chứng đúng lúc cần điều tra |
| Chỉ kiểm tra manifest tồn tại | Project đã parse không chứng minh model/test đã chạy |
| Chỉ kiểm tra returncode=0 | Có thể chọn rỗng hoặc không thỏa chính sách test |
| Đổi lỗi CLI thành dữ liệu rỗng | Airflow xanh nhưng sản phẩm chưa được xây |
| Trả manifest lớn qua XCom | Tăng tải metadata và khó quản lý vòng đời |
| Tên bundle chỉ là ngày dữ liệu | Retry hoặc hai yêu cầu cùng kỳ ghi đè nhau |
| Dùng run_results của bước test ghép manifest bước khác | Không cùng invocation, diễn giải sai selection và status |
| Chạy ls/docs sau build vào cùng target | Có thể thay artifact cần giữ của build |
| Bỏ lỗi upload artifact rồi đánh dấu accepted | Không còn bằng chứng lưu trữ đạt hợp đồng |

Tách thư mục không có nghĩa artifact sẽ được lưu mãi. Cần quy định thời hạn lưu, quyền truy cập, cách tìm theo run/partition và cách phát hiện bundle chưa hoàn tất. Ở môi trường worker tạm thời, đường dẫn local chỉ có ý nghĩa khi dữ liệu được giữ hoặc chuyển ra kho bền vững trước khi worker bị thu hồi.

## 14. Câu hỏi tự đối chiếu

1. Vì sao debug_only có mặt trong manifest nhưng không có trong kết quả build là hành vi đúng?
2. Một invocation có mã 0 nhưng results rỗng có đạt bài không?
3. Nếu dbt trả mã 1 nhưng manifest và run results đều đọc được, task có nên success không?
4. Nếu executable không tồn tại, audit có nên ghi dbt returncode=1 không?
5. Tại sao wrapper UUID cần ngoài try_number?
6. Có cần hash toàn manifest của hai invocation giống nhau không?
7. Chỉ đặt target-path riêng có ngăn hai task ghi cùng bảng warehouse không?
8. Nếu test fail sau khi model đã materialize, model có tự được hoàn tác trong mọi adapter không?
9. Tại sao record_success không chịu trách nhiệm lưu các artifact của lần dbt lỗi?
10. Chạy probe ls rồi dùng manifest của nó ghép run results build có hợp lệ không?

### Tự đối chiếu

1. Manifest mô tả tài nguyên project, gồm cả node không được chọn. Selection được chứng minh bằng kết quả của invocation và unique_id.
2. Không. Hợp đồng yêu cầu các seed/model/test cụ thể có kết quả.
3. Không. Mã khác 0 là thất bại; giữ artifact để chẩn đoán thay vì đổi trạng thái.
4. Không. Chưa có mã thoát dbt quan sát được; giữ None và execution_error như FileNotFoundError.
5. Một số lần thử có thể được dùng lại trong các ngữ cảnh test/chạy lại. UUID tạo một vùng mới cho từng lần gọi, còn audit giữ đầy đủ run/task/try.
6. Không. Metadata như invocation_id và generated_at thay đổi. Hash xác nhận tính toàn vẹn của một artifact đã lưu.
7. Không. Nó chỉ cách ly artifact; quyền ghi relation và commit cần hợp đồng riêng.
8. Không. Phải thiết kế staging và công bố theo công nghệ đích; build không hứa transaction toàn project.
9. Vì downstream không được mở khi dbt_build thất bại. Artifact cần được giữ ngay trong đường thực thi và xử lý lỗi của invocation.
10. Không. Phải dùng hai artifact của cùng build và kiểm tra invocation_id; probe có vùng riêng.

Một tích hợp dbt có thể vận hành cần gắn selection, mã thoát, kết quả node và artifact với đúng lần gọi. Lưu bằng chứng trước khi báo lỗi giúp Airflow phản ánh đúng trạng thái mà vẫn giữ được dữ liệu cần để điều tra và chạy lại.
