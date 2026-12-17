# Cấu hình Airflow Connections và tham số môi trường cho dbt hoặc Spark mà không ghi bí mật vào DAG

## 1. DAG giữ tên kết nối, worker nhận quyền tại thời điểm chạy

Một DAG cần biết phải dùng warehouse nào, chạy project nào và xử lý interval nào. Nó không cần chứa password, token, private key hoặc toàn bộ URI có credential.

Pattern của bài:

```text
DAG code:
  Connection ID + tham số không nhạy cảm đã kiểm tra

Airflow task tại runtime:
  resolve Connection qua cơ chế được deployment cấu hình
  validate loại/đích/phạm vi
  chuyển tối thiểu thông tin cần thiết tới workload

dbt hoặc Spark:
  dùng identity/credential đúng ở nơi compute thật sự chạy
  chỉ trả status/job ID/artifact reference không chứa secret
```

Trong module **DATA_ENGINEERING**, điều này giúp triển khai cùng logic thu thập, biến đổi và kiểm tra dữ liệu trên các môi trường dev/staging/prod mà không sửa bí mật trong source DAG. Kho dữ liệu/lakehouse và compute có lifecycle riêng; credential phải phù hợp với từng identity và nơi thực thi.

Bài dùng **Airflow 2.10.5** làm phạm vi API. Lab chính là dbt CLI với adapter Postgres trong một Linux worker/container đã chuẩn bị, sau đó có nhánh thiết kế SparkSubmitOperator. Đây là phiên bản/phạm vi minh họa, không là tuyên bố công cụ mới nhất.

Các hostname, đường dẫn và IDs là dữ kiện học tập. Bài chưa tạo Connection thật, chưa gọi warehouse/Spark và chưa thực thi DAG khi soạn. Code có prerequisites rõ để người học tự triển khai trong môi trường lab được cấp quyền.

## 2. Phân loại cấu hình trước khi đưa vào Airflow

### 2.1. Không phải mọi environment variable là secret

| Loại | Ví dụ | Nơi đặt phù hợp |
|---|---|---|
| Secret | Password, access token, private key, keytab bytes | Secret store/Connection/native identity mechanism |
| Connection metadata | Type, host, port, database, auth mode | Connection/backend theo access policy |
| Deployment config không nhạy cảm | Environment name, project/executable path, pool, schema allowlist | Deployment environment/config được quản lý |
| Runtime data parameters | Interval, input snapshot, output generation | Params/request contract, không chứa credential |
| Kết quả vận hành | Job ID, status, artifact/report reference | XCom/registry với budget và access phù hợp |

Host/schema/usernames có thể nhạy cảm trong một tổ chức dù không là password. “Không có secret” không có nghĩa được công khai mọi metadata; log/UI/permissions vẫn cần đúng policy.

Một tên env như `PASSWORD` không tự làm giá trị được mã hóa hoặc che. Một env chứa URI có user/password vẫn là secret, dù biến được đặt tên `WAREHOUSE_URL`.

### 2.2. Connection ID là reference

Ví dụ:

```text
dbt_warehouse
spark_batch
```

DAG có thể chứa hai tên này. Giá trị chúng resolve tới được cấp theo deployment/worker identity.

Connection ID không là credential và cũng không tự cấp quyền. Nếu không có Connection tương ứng ở nơi task chạy, task phải fail rõ; không fallback sang production hoặc một mặc định ngoài dự kiến.

Một deployment tách biệt có thể cùng dùng ID `dbt_warehouse` nhưng trỏ dev/staging khác nhau. Nếu nhiều môi trường dùng chung Airflow, cần namespace/RBAC/routing rõ, tránh để runtime Params tùy ý chọn Connection prod.

### 2.3. Không dùng Params để người gọi đưa password

Params phù hợp với generation, interval hoặc một enum dataset đã cho phép. Không đặt:

```python
params = {
    "password": "...",
    "token": "...",
}
```

Đó là anti-pattern cấu trúc, không là giá trị cần dùng. Runtime config có thể xuất hiện trong metadata/UI/rendered fields/logs và được giữ lâu hơn task.

Không truyền Connection object/URI/password qua XCom. Task downstream tự resolve reference bằng quyền của nó khi thực sự cần; output handoff giữ status/ref nhỏ.

### 2.4. Ba môi trường process khác nhau

```text
Airflow scheduler/parser
Airflow task worker process
dbt child process hoặc Spark submit/driver/executor
```

Một env được đặt trên máy cá nhân không tự tồn tại trên worker. Một Connection env được đặt trên webserver không tự xuất hiện ở Celery/Kubernetes worker. Một env của spark-submit không tự là env của mọi executors.

Vì vậy cấu hình phải ghi “được inject ở đâu, vào identity nào, cho bao lâu”, không chỉ tên biến.

## 3. Airflow tìm Connection từ đâu?

### 3.1. Ba cơ chế trong phạm vi 2.10.5

Connection có thể được cấu hình trong metadata database, environment variables hoặc external secrets backend. Env Connection dùng tên `AIRFLOW_CONN_<CONN_ID_IN_UPPERCASE>`; giá trị có thể là JSON hoặc URI theo Airflow. [Managing Connections](https://airflow.apache.org/docs/apache-airflow/2.10.5/howto/connection.html).

Ví dụ mapping tên:

```text
conn_id: dbt_warehouse
env name: AIRFLOW_CONN_DBT_WAREHOUSE
```

JSON thường giúp tránh tự ghép URI khi password chứa ký tự đặc biệt. Nếu dùng URI, encode components đúng theo API; không ghép `scheme://user:password@host` bằng string tùy ý rồi log ra để kiểm tra.

Không đưa giá trị credential thật vào một lệnh shell trong bài. Khi triển khai, secret được quản trị viên/deployment system inject bằng cơ chế được cấp quyền, không copy vào source DAG.

### 3.2. Search order và key collision

Ở Airflow 2.10.5, khi có custom secrets backend, lookup ưu tiên backend đó rồi environment rồi metastore; nếu không có custom backend, environment được tìm trước metastore. UI chỉ hiển thị metastore entries, nên Connection lookup có thể khác giá trị nhìn trong UI. [Secrets Backend search path](https://airflow.apache.org/docs/apache-airflow/2.10.5/security/secrets/secrets-backend/index.html).

Hệ quả thực hành:

```text
sửa password của dbt_warehouse trong UI
    nhưng AIRFLOW_CONN_DBT_WAREHOUSE cũ vẫn có trên worker
    → task có thể vẫn đọc env entry theo search path
```

Ghi một nguồn authoritative cho mỗi Connection ID. Nếu migrate nguồn, kiểm tra collisions và gỡ cấu hình cũ theo deployment plan. Không in mọi nguồn/credential để “xem Airflow chọn cái nào”.

Connection env không hiện trong UI/list không chứng minh nó bị thiếu. Cần kiểm tra lookup từ đúng task runtime bằng cách chỉ trả status an toàn.

### 3.3. Secrets backend không nên có bootstrap secret trong DAG

Backend class/config được cấu hình ở deployment. Worker cần quyền gọi backend bằng workload identity hoặc bootstrap mechanism phù hợp.

Không sửa DAG thành:

```python
# Anti-pattern: backend access key vẫn là secret.
backend = SomeBackend(access_key="...", secret_key="...")
```

Connection resolution phải dùng backend đã cấu hình và identity được deployment cấp. Đừng chuyển secret từ Connection password sang `backend_kwargs` nằm trong repo rồi gọi đó là đã giải quyết.

Secret store auth cũng cần network, authorization và rotation. “Đã dùng Vault/Secret Manager” chưa chứng minh worker đang resolve đúng secret scope.

### 3.4. Fernet và masking bảo vệ phạm vi khác nhau

Airflow dùng Fernet cho dữ liệu nhạy cảm trong Connection ở metastore theo cấu hình của deployment. Điều đó không làm credential ở DAG, shell history, process environment hoặc log tự được mã hóa.

Masking giúp che một số giá trị khi đã được cơ chế nhận diện/đăng ký, nhưng không là bảo đảm chống mọi đường rò rỉ. Airflow nêu các giới hạn với side channels và env; mask phải có trước output để có tác dụng. [Masking sensitive data](https://airflow.apache.org/docs/apache-airflow/2.10.5/security/secrets/mask-sensitive-values.html).

Không thử sự an toàn bằng cách print password rồi hy vọng thấy dấu sao. Kiểm tra bằng fake sentinel trong test riêng và kiểm tra những artifacts/logs cần thiết; không cố ý xuất credential thật.

## 4. Chuẩn bị lab dbt/Postgres

### 4.1. Điều kiện cần

Lab nhắm Linux worker/container để việc tạo process group và cleanup trong code có semantics rõ.

Cần có:

- Airflow 2.10.5 đang vận hành và worker chạy được Python task.
- dbt CLI dòng v1 và adapter `dbt-postgres` được pin thành một environment đã kiểm tra tương thích; ghi lại actual versions trong evidence triển khai.
- Executable dbt ở path cố định, do deployment quản lý.
- Postgres lab endpoint có TLS và CA trust phù hợp worker.
- Tài khoản lab có quyền đăng nhập/database/schema theo mục tiêu kiểm tra.
- Connection `dbt_warehouse` từ đúng một nguồn authoritative. Nếu UI chưa có loại postgres, deployment cần provider tương thích để quản lý loại đó, hoặc provision JSON qua backend/env theo contract. DAG này không gọi PostgresHook; database driver nằm trong dbt environment.
- Worker đủ quyền resolve Connection; người xem logs/XCom không cần thấy secret.

Bài không cài một tổ hợp packages “latest” hoặc tuyên bố đã test compatibility. Airflow và dbt có thể dùng virtualenv/container riêng; tránh giải dependency dbt bằng cách tùy tiện nâng packages trong Airflow runtime.

Lab chỉ chạy `dbt debug` để kiểm tra kết nối/cấu hình, không chạy models ghi bảng. Tài khoản không cần được cấp quyền prod chỉ để thực hành.

### 4.2. Cấu trúc Connection cần tạo

Với backend metastore, quản trị viên có quyền dùng Admin → Connections để tạo. Với env/backend, deployment inject cùng logical fields.

| Field | Ý nghĩa trong lab |
|---|---|
| Connection ID | dbt_warehouse |
| Connection Type | postgres |
| Host | Endpoint lab được cấp, DNS khớp chứng thư TLS |
| Port | Port Postgres lab, thường 5432 nhưng dùng giá trị được cấp |
| Login | Service account lab |
| Password | Credential thực từ nguồn được quản lý, không đưa vào DAG |
| Schema của Airflow Connection | Tên **database** Postgres trong mapping lab |
| Extra target_schema | Schema dbt sẽ dùng, nằm trong allowlist môi trường |
| Extra sslmode | verify-full |
| Extra sslrootcert | Path CA certificate trên worker, không chứa key private |

Airflow field `schema` và dbt field `schema` không được copy một cách mù: ở mapping này, Connection.schema → dbt.dbname; Extra.target_schema → dbt.schema.

Một JSON **minh họa hình dạng**, chứa placeholders nên không phải cấu hình để chạy nguyên văn:

```json
{
  "conn_type": "postgres",
  "host": "<lab-endpoint>",
  "port": 5432,
  "login": "<lab-service-account>",
  "password": "<injected-secret>",
  "schema": "<lab-database>",
  "extra": {
    "target_schema": "analytics_dev",
    "sslmode": "verify-full",
    "sslrootcert": "/etc/pipeline-certs/postgres-root.crt"
  }
}
```

CA certificate không là private key, nhưng path và trust bundle vẫn do deployment quản lý. Không tắt TLS verification để làm lỗi certificate biến mất.

### 4.3. Deployment env chỉ chọn môi trường và executable

Worker lab nhận các biến **không chứa credential**:

```text
PIPELINE_ENV=dev
DBT_EXECUTABLE=/opt/dbt-venv/bin/dbt
```

Code cho phép dev/staging và schema tương ứng. Prod không có trong lab allowlist. Nếu mở rộng, phải thêm route/Connection/permissions phù hợp, không chỉ đổi một string để dùng quyền rộng hơn.

`DBT_EXECUTABLE` phải là executable đã được deployment tin cậy. Airflow task đọc Connection có thể truy cập secret, nên không cho người không tin cậy sửa executable hoặc DAG code rồi vẫn giữ cùng quyền.

### 4.4. Vì sao template profiles.yml có thể nằm trong code?

Template chỉ chứa `env_var(...)` và cấu hình không nhạy cảm, không có password thật. Khi dbt được chạy, process nhận một env tối thiểu do task xây.

Mẫu profile dùng fields Postgres như host/user/password/port/dbname/schema và TLS options theo adapter. [Postgres profile configuration](https://docs.getdbt.com/docs/local/connect-data-platform/postgres-setup).

dbt env_var đọc strings; numeric fields cần cast phù hợp. Prefix `DBT_ENV_SECRET` có quy tắc riêng về nơi dùng và scrubbing trong dbt, không đồng nghĩa env được bảo vệ khỏi mọi process/operator quan sát. [dbt env_var và secret variables](https://docs.getdbt.com/reference/dbt-jinja-functions/env_var).


## 5. DAG lab: resolve Connection ở runtime rồi chạy dbt debug

### 5.1. Cách dùng code

Tạo file DAG trong môi trường lab của người học với toàn bộ code dưới đây. Bài chỉ viết tài liệu, chưa tạo file DAG hoặc Connection trên deployment thật.

Code cần Python 3.10+ trong Linux worker và prerequisites mục 4. Nó tạo một dbt project/profile **tạm** trong task: profile chứa placeholders env_var, không ghi credential thật ra file. stdout/stderr thô của child không được đẩy vào task log trong smoke test.

Bổ sung env không nhạy cảm ở worker:

```text
DBT_EXPECTED_HOST=<đúng-hostname-lab-đã-cấu-hình>
```

Không chạy nguyên placeholder. Database/schema của mapping dưới là `warehouse_dev/analytics_dev` hoặc `warehouse_staging/analytics_staging`; điều chỉnh mapping không nhạy cảm nếu lab được cấp tên khác.

### 5.2. Toàn bộ DAG

```python
from __future__ import annotations

from datetime import timedelta
import logging
import os
from pathlib import Path
import signal
import subprocess
import tempfile

import pendulum
from airflow import DAG
from airflow.decorators import task
from airflow.exceptions import AirflowFailException

CONN_ID = "dbt_warehouse"

DEPLOYMENTS = {
    "dev": {
        "dbname": "warehouse_dev",
        "target_schema": "analytics_dev",
    },
    "staging": {
        "dbname": "warehouse_staging",
        "target_schema": "analytics_staging",
    },
}

PROFILE_TEMPLATE = """airflow_secretless_lab:
  target: lab
  outputs:
    lab:
      type: postgres
      host: "{{ env_var('DBT_WAREHOUSE_HOST') }}"
      port: "{{ env_var('DBT_WAREHOUSE_PORT') | int }}"
      user: "{{ env_var('DBT_ENV_SECRET_USER') }}"
      password: "{{ env_var('DBT_ENV_SECRET_PASSWORD') }}"
      dbname: "{{ env_var('DBT_WAREHOUSE_DBNAME') }}"
      schema: "{{ env_var('DBT_TARGET_SCHEMA') }}"
      threads: 1
      connect_timeout: 10
      retries: 0
      sslmode: verify-full
      sslrootcert: "{{ env_var('DBT_WAREHOUSE_CA') }}"
"""

PROJECT_TEMPLATE = """name: airflow_secretless_lab
version: "1.0.0"
config-version: 2
profile: airflow_secretless_lab
model-paths: ["models"]
"""


def deployment_config():
    environment = os.environ.get("PIPELINE_ENV")
    if environment not in DEPLOYMENTS:
        raise AirflowFailException("DEPLOYMENT_ENV_NOT_ALLOWED")

    expected_host = os.environ.get("DBT_EXPECTED_HOST", "").strip()
    if not expected_host:
        raise AirflowFailException("EXPECTED_HOST_NOT_CONFIGURED")

    executable_text = os.environ.get("DBT_EXECUTABLE", "")
    if not executable_text or not Path(executable_text).is_absolute():
        raise AirflowFailException("DBT_EXECUTABLE_NOT_CONFIGURED")
    try:
        executable = Path(executable_text).resolve(strict=True)
    except OSError:
        raise AirflowFailException("DBT_EXECUTABLE_NOT_FOUND") from None
    if not executable.is_file() or not os.access(executable, os.X_OK):
        raise AirflowFailException("DBT_EXECUTABLE_NOT_RUNNABLE")

    return environment, expected_host, executable, DEPLOYMENTS[environment]


def resolve_validated_connection(environment, expected_host, policy):
    # Chỉ gọi trong task runtime, không ở lúc parse DAG.
    from airflow.hooks.base import BaseHook
    from airflow.utils.log.secrets_masker import mask_secret

    try:
        connection = BaseHook.get_connection(CONN_ID)
    except Exception:
        # Không gắn raw backend exception vào task failure message.
        raise AirflowFailException("CONNECTION_LOOKUP_FAILED") from None

    if connection.password:
        mask_secret(connection.password)
    if connection.login:
        mask_secret(connection.login)

    try:
        extra = connection.extra_dejson
        if not isinstance(extra, dict):
            raise ValueError
        if set(extra) != {
            "target_schema", "sslmode", "sslrootcert",
        }:
            raise ValueError

        if connection.conn_type != "postgres":
            raise ValueError
        if connection.host != expected_host:
            raise ValueError
        if connection.schema != policy["dbname"]:
            raise ValueError
        if not connection.login or not connection.password:
            raise ValueError
        if type(connection.port) is not int or not 1 <= connection.port <= 65535:
            raise ValueError
        if extra["target_schema"] != policy["target_schema"]:
            raise ValueError
        if extra["sslmode"] != "verify-full":
            raise ValueError

        ca_file = Path(extra["sslrootcert"])
        if not ca_file.is_absolute():
            raise ValueError
        ca_file = ca_file.resolve(strict=True)
        allowed_ca_root = Path("/etc/pipeline-certs").resolve()
        if not ca_file.is_relative_to(allowed_ca_root):
            raise ValueError
        if not ca_file.is_file() or not os.access(ca_file, os.R_OK):
            raise ValueError
    except (TypeError, ValueError, OSError):
        raise AirflowFailException("CONNECTION_POLICY_FAILED") from None

    return connection, ca_file


def stop_local_process_group(process):
    if process.poll() is not None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=5)
        return
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait(timeout=5)


with DAG(
    dag_id="secretless_dbt_connection_lab",
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 0},
    tags=["training", "connections"],
) as dag:

    @task
    def validate_connection():
        environment, host, executable, policy = deployment_config()
        connection, ca_file = resolve_validated_connection(
            environment, host, policy,
        )
        # Không return object Connection, endpoint, login hoặc password.
        return {
            "status": "CONFIG_VALIDATED",
            "connection_id": CONN_ID,
            "environment": environment,
        }

    @task(execution_timeout=timedelta(seconds=120))
    def dbt_connection_smoke(validation):
        environment, host, executable, policy = deployment_config()
        if validation != {
            "status": "CONFIG_VALIDATED",
            "connection_id": CONN_ID,
            "environment": environment,
        }:
            raise AirflowFailException("VALIDATION_HANDOFF_MISMATCH")

        # Resolve lại ở chính task cần dùng credential.
        connection, ca_file = resolve_validated_connection(
            environment, host, policy,
        )

        # Không copy toàn bộ os.environ chứa AIRFLOW_CONN_*/backend secrets.
        child_env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "LANG": "C.UTF-8",
            "DBT_WAREHOUSE_HOST": connection.host,
            "DBT_WAREHOUSE_PORT": str(connection.port),
            "DBT_ENV_SECRET_USER": connection.login,
            "DBT_ENV_SECRET_PASSWORD": connection.password,
            "DBT_WAREHOUSE_DBNAME": connection.schema,
            "DBT_TARGET_SCHEMA": policy["target_schema"],
            "DBT_WAREHOUSE_CA": str(ca_file),
            "DBT_SEND_ANONYMOUS_USAGE_STATS": "false",
        }

        process = None
        try:
            with tempfile.TemporaryDirectory(
                prefix="airflow-dbt-connection-"
            ) as workspace_text:
                workspace = Path(workspace_text)
                os.chmod(workspace, 0o700)
                project_dir = workspace / "project"
                profiles_dir = workspace / "profiles"
                project_dir.mkdir(mode=0o700)
                profiles_dir.mkdir(mode=0o700)
                (project_dir / "models").mkdir(mode=0o700)

                (project_dir / "dbt_project.yml").write_text(
                    PROJECT_TEMPLATE, encoding="utf-8",
                )
                (profiles_dir / "profiles.yml").write_text(
                    PROFILE_TEMPLATE, encoding="utf-8",
                )
                (project_dir / "models" / "connection_probe.sql").write_text(
                    "select 1 as probe_key\n", encoding="utf-8",
                )

                args = [
                    str(executable), "debug",
                    "--project-dir", str(project_dir),
                    "--profiles-dir", str(profiles_dir),
                    "--profile", "airflow_secretless_lab",
                    "--target", "lab",
                    "--log-path", str(workspace / "logs"),
                ]
                # Không shell=True, không đưa secret vào argv.
                # Smoke test không phát stdout/stderr thô ra Airflow logs.
                try:
                    process = subprocess.Popen(
                        args,
                        cwd=workspace,
                        env=child_env,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        start_new_session=True,
                    )
                    return_code = process.wait(timeout=60)
                except subprocess.TimeoutExpired:
                    stop_local_process_group(process)
                    raise AirflowFailException("DBT_DEBUG_TIMEOUT") from None
                except OSError:
                    raise AirflowFailException(
                        "DBT_PROCESS_START_FAILED"
                    ) from None
                finally:
                    if process is not None and process.poll() is None:
                        stop_local_process_group(process)

                if return_code != 0:
                    raise AirflowFailException(
                        f"DBT_DEBUG_FAILED exit_code={return_code}"
                    )

                logging.getLogger(__name__).info(
                    "dbt connection smoke passed; conn_id=%s env=%s",
                    CONN_ID, environment,
                )
                return {
                    "status": "CONNECTED",
                    "connection_id": CONN_ID,
                    "environment": environment,
                }
        finally:
            # Giảm lifetime references; không phải secure memory erasure.
            child_env.pop("DBT_ENV_SECRET_USER", None)
            child_env.pop("DBT_ENV_SECRET_PASSWORD", None)

    validation_arg = validate_connection()
    dbt_connection_smoke(validation_arg)
```

### 5.3. Secrets xuất hiện ở đâu trong pattern này?

Password/user được resolve trong task và tồn tại trong worker memory, sau đó ở environment của process dbt. Chúng **không** nằm trong DAG literal, argv, XCom hoặc profiles.yml bytes của code này.

Environment của process vẫn có thể bị actor có quyền trên host/container đọc. Vì vậy đây là cách truyền credential cho CLI trong worker được bảo vệ, không phải một kênh bí mật tuyệt đối. Cần isolation, quyền process/container và access tới task logs/artifacts phù hợp.

Mẫu không inject credential qua templated operator `env` rồi lưu vào rendered task fields. Nó xây child env ngay trong runtime callable. Điều đó giảm một đường lưu credential ở orchestration metadata, không loại mọi đường khác.

`mask_secret` bổ sung masking trước output trong task. Code vẫn chủ động không log secret; masking không là cơ chế chính để cho phép in toàn bộ Connection.

### 5.4. Tại sao tạo project/profile tạm?

Mục tiêu lab là kiểm tra mapping Connection → dbt profile và TLS login, chưa chạy transform dự án thật.

Project tạm chỉ có model `select 1` nhưng command là `dbt debug`; model không được build thành bảng/view. Profile tạm giữ Jinja placeholders nên không cần ghi password thật ra file.

dbt có thể ghi logs/artifacts chứa thông tin kết nối không-secret theo chính sách công cụ. Chúng được cô lập trong temporary workspace và dọn khi task kết thúc bình thường. Smoke test không phát nội dung thô ra Airflow logs.

Nếu muốn giữ diagnostics ở hệ thật, dùng protected artifact store với redaction/access/retention và chỉ return report ref an toàn. Không đổi stdout/stderr thành print mọi thứ chỉ để xem lỗi nhanh hơn.

### 5.5. Cleanup và timeout có giới hạn

Code xử lý local process group trên Linux khi wait timeout và chừa execution_timeout lớn hơn child timeout/cleanup. Nó không chứng minh một query từ xa đã bị cancel ở mọi warehouse/adapter.

Task bị hard kill/worker crash có thể không chạy finally. Container/process supervisor và remote query/job reconciliation vẫn cần thiết ở production.

Xóa key khỏi dict cuối task chỉ giảm lifetime một reference Python, không xóa an toàn bytes khỏi RAM hoặc mọi copy trong child. Không tuyên bố credential đã biến mất chỉ vì gọi pop.

### 5.6. Kết quả cần tự quan sát

Sau khi prerequisites đúng và tự trigger:

```text
validate_connection:
  CONFIG_VALIDATED

dbt_connection_smoke:
  CONNECTED
```

XCom chỉ có status, Connection ID và environment. Task log chỉ có message an toàn hoặc reason code; không có URI/user/password.

`dbt debug` kiểm tra connection/configuration và system setup, không thay quality checks hoặc chứng minh models đã chạy. [dbt debug command](https://docs.getdbt.com/reference/commands/debug).

Nếu DAG chưa được chạy, ghi “chưa thực thi”, không copy hai status trên làm evidence actual. Nếu config validation pass nhưng dbt fail, lỗi có thể ở network/TLS/auth/CLI/adapter; reason code generic cần được điều tra trong môi trường diagnostics có kiểm soát.


## 6. Kiểm tra mà không xuất credential

### 6.1. Thứ tự chạy lab

1. Xác nhận deployment scope dev hoặc staging, executable/CA file có trên mọi worker có thể nhận task.
2. Cấu hình đúng một nguồn authoritative cho `dbt_warehouse`.
3. Đặt env không-secret trên worker và restart/redeploy worker nếu cơ chế deployment yêu cầu.
4. Đưa DAG vào thư mục DAG được quản lý.
5. Kiểm tra import/parse trước; chưa trigger warehouse cho tới khi mapping/type/paths đúng.
6. Trigger DAG lab bằng quyền đã cấp.
7. Xem states/reason codes và XCom keys; không mở/print credential.
8. Chỉ sau smoke success mới tích hợp project dbt thật với output/quality contract riêng.

Không bật connection-test UI toàn deployment chỉ để thực hành. Nếu chức năng đó không có hoặc bị disable, dùng task runtime smoke như lab; task phản ánh đúng network/files/identity của worker hơn một kiểm tra trên webserver.

### 6.2. Positive cases

| Ca | Kết quả kỳ vọng |
|---|---|
| Connection đúng loại/đích/schema, dbt/TLS/login hợp lệ | Hai tasks success, XCom status an toàn |
| Password có ký tự đặc biệt | Đi qua env như một string, không cần shell escaping trong DAG |
| Retry smoke sau rotation hợp lệ | Resolve lại credential theo backend/deployment lifecycle |
| Worker khác chạy cùng task | Vẫn có CA/dbt/env/Connection lookup đúng scope |
| Env Connection không hiện UI | Lookup runtime vẫn có thể thành công theo search path |

Không dùng credential thật chứa một chuỗi dễ nhận diện để cố tình log rồi tìm dấu sao. Có thể dùng fake sentinel trong unit test để xác minh serialization/handoff; integration test phải hạn chế output ngay từ đầu.

### 6.3. Negative cases và reason codes

| Thay đổi trong lab được quản lý | Kết quả cần thấy |
|---|---|
| PIPELINE_ENV là prod/giá trị ngoài allowlist | DEPLOYMENT_ENV_NOT_ALLOWED |
| Thiếu DBT_EXPECTED_HOST | EXPECTED_HOST_NOT_CONFIGURED |
| Executable không tồn tại/chạy được | DBT_EXECUTABLE_NOT_FOUND/NOT_RUNNABLE |
| Không resolve được dbt_warehouse | CONNECTION_LOOKUP_FAILED |
| Type không phải postgres, host/database/schema sai | CONNECTION_POLICY_FAILED |
| CA path không tồn tại/ngoài root, TLS config sai policy | CONNECTION_POLICY_FAILED |
| Network/TLS/auth/adapter fail khi dbt chạy | DBT_DEBUG_FAILED với exit code, không raw error |
| Child vượt 60 giây | DBT_DEBUG_TIMEOUT, có cleanup local theo code |
| Handoff validation bị thay đổi | VALIDATION_HANDOFF_MISMATCH |

Không nhập password sai liên tục trên một tài khoản dùng chung. Dùng credential/tài khoản test được phép và giới hạn attempts để tránh khóa account hoặc tạo tải auth vô ích.

Reason code generic cố ý không tiết lộ endpoint/login/secret. Người có quyền vận hành xem diagnostics có kiểm soát hoặc server auth logs theo correlation/time, không yêu cầu người dùng gửi password vào chat/issue.

### 6.4. Kiểm tra bề mặt lưu trữ

Các nơi cần xác minh với fake data/sentinel hoặc audit đã được phép:

```text
DAG source và serialized DAG fields
Rendered fields
XCom return values
task logs và remote log backend
dbt argv/process invocation metadata
dbt logs/artifacts trong worker workspace
deployment manifests/config repositories
exception traces/callback payloads
Spark UI/event logs nếu dùng nhánh Spark
```

Không có secret literal trong file DAG mới chỉ kiểm tra một bề mặt. Secret có thể bị interpolate vào operator field sau khi render hoặc vào command-line args.

Ngay cả một process env được xây ở runtime vẫn cần host/container access control. Một user có quyền sửa DAG chạy dưới worker identity có thể chủ động đọc/export Connections; quản trị quyền code/deployment là một phần của trust model.

## 7. Unit model cho ranh giới env/argv/XCom

### 7.1. Mục đích

Code Python thuần dưới đây không import Airflow/dbt, không gọi mạng, không spawn process và không ghi file. Nó kiểm tra một điều hẹp: fake credential không bị đặt vào command args/profile bytes/safe handoff, đồng thời child env không thừa hưởng toàn bộ Airflow process env.

Đây không phải secret scanner hoàn chỉnh, không kiểm tra log masking/runtime permissions, và không thay integration test của DAG.

### 7.2. Code tự chứa

```python
import json
from dataclasses import dataclass


@dataclass(frozen=True)
class FakeConnection:
    conn_type: str
    host: str
    port: int
    login: str
    password: str
    database: str
    target_schema: str


FAKE_USER = "fake_runtime_user"
FAKE_PASSWORD = "FAKE_ONLY:p@ss with spaces/and?symbols"
PROFILE = """lab:
  target: lab
  outputs:
    lab:
      type: postgres
      host: "{{ env_var('DBT_WAREHOUSE_HOST') }}"
      port: "{{ env_var('DBT_WAREHOUSE_PORT') | int }}"
      user: "{{ env_var('DBT_ENV_SECRET_USER') }}"
      password: "{{ env_var('DBT_ENV_SECRET_PASSWORD') }}"
      dbname: "{{ env_var('DBT_WAREHOUSE_DBNAME') }}"
      schema: "{{ env_var('DBT_TARGET_SCHEMA') }}"
      threads: 1
"""


def plan_invocation(connection, environment):
    # Chỉ dev của unit model, không là policy chung của mọi deployment.
    if environment != "dev":
        raise ValueError("Environment not allowed")
    if (
        connection.conn_type != "postgres"
        or connection.host != "warehouse.dev.example.invalid"
        or connection.database != "warehouse_dev"
        or connection.target_schema != "analytics_dev"
        or not connection.login
        or not connection.password
    ):
        raise ValueError("Connection policy mismatch")

    argv = [
        "/opt/dbt-venv/bin/dbt",
        "debug",
        "--project-dir", "/workspace/project",
        "--profiles-dir", "/workspace/profiles",
        "--target", "lab",
    ]
    child_env = {
        "PATH": "/usr/bin:/bin",
        "DBT_WAREHOUSE_HOST": connection.host,
        "DBT_WAREHOUSE_PORT": str(connection.port),
        "DBT_ENV_SECRET_USER": connection.login,
        "DBT_ENV_SECRET_PASSWORD": connection.password,
        "DBT_WAREHOUSE_DBNAME": connection.database,
        "DBT_TARGET_SCHEMA": connection.target_schema,
    }
    safe_handoff = {
        "status": "PLANNED",
        "connection_id": "dbt_warehouse",
        "environment": environment,
    }
    return argv, child_env, safe_handoff


if __name__ == "__main__":
    connection = FakeConnection(
        conn_type="postgres",
        host="warehouse.dev.example.invalid",
        port=5432,
        login=FAKE_USER,
        password=FAKE_PASSWORD,
        database="warehouse_dev",
        target_schema="analytics_dev",
    )
    argv, child_env, handoff = plan_invocation(connection, "dev")

    # Secret được chuyển nguyên string, không ghép vào shell command.
    assert child_env["DBT_ENV_SECRET_PASSWORD"] == FAKE_PASSWORD
    assert child_env["DBT_ENV_SECRET_USER"] == FAKE_USER
    assert all("AIRFLOW_CONN_" not in key for key in child_env)
    assert set(child_env) == {
        "PATH",
        "DBT_WAREHOUSE_HOST",
        "DBT_WAREHOUSE_PORT",
        "DBT_ENV_SECRET_USER",
        "DBT_ENV_SECRET_PASSWORD",
        "DBT_WAREHOUSE_DBNAME",
        "DBT_TARGET_SCHEMA",
    }

    serializations_that_may_be_shared = [
        json.dumps(argv),
        PROFILE,
        json.dumps(handoff),
    ]
    for payload in serializations_that_may_be_shared:
        assert FAKE_PASSWORD not in payload
        assert FAKE_USER not in payload

    assert "env_var('DBT_ENV_SECRET_PASSWORD')" in PROFILE
    assert handoff == {
        "status": "PLANNED",
        "connection_id": "dbt_warehouse",
        "environment": "dev",
    }

    try:
        plan_invocation(connection, "prod")
    except ValueError:
        pass
    else:
        raise AssertionError("Unexpected production routing")

    # Chỉ in status, không in env hoặc FakeConnection.
    print("BOUNDARY_MODEL_PASS")
```

Fake strings không là credentials thật. Test intentionally giữ chúng trong bộ nhớ để kiểm tra ranh giới. Không chạy cùng pattern với credential thật rồi in failures có full payload.

Test pass chỉ chứng minh các assertions này với code/model này. Nó không tự chứng minh dbt adapter không có bug, host process env không bị đọc hoặc Airflow backend configuration đã đúng.

## 8. Chuyển từ smoke test sang project dbt thật

### 8.1. Giữ profile template không có secret literal

Có thể mount một profiles.yml template không-secret được quản lý cùng image/project, rồi resolve env tại runtime tương tự lab. Nếu template chứa credential thật, file đó phải được quản lý như secret; không commit vào repository hoặc bake vào image layer.

Không dùng `--vars` để gửi password. --vars nằm trong invocation metadata/argv và có thể đi vào project/compiled artifacts; secrets phục vụ auth không là business variables.

Truyền interval/input snapshot/output generation bằng request/vars đã validate, riêng với Connection ID. Project phải đọc đúng input scope; cấu hình credential tốt không thay yêu cầu tái lập dữ liệu.

### 8.2. Phân biệt target environment và data parameters

```text
Deployment route:
  dev → dbt_warehouse dev → analytics_dev

Runtime data request:
  interval [start,end)
  input snapshot
  output generation
```

Không cho một runtime Param tùy ý đổi target sang prod trong khi task vẫn dùng một credential có quyền cả dev/prod. Cấp identity/permissions theo môi trường và allowlist route trước.

Threads/concurrency là tuning không-secret nhưng có thể gây tải warehouse; validate bounds và phối hợp pool/remote capacity. Đừng đọc số threads từ request mà không giới hạn.

### 8.3. Bảo vệ artifacts và diagnostics

dbt build/test tạo artifacts/logs có thể chứa relation names, SQL, runtime args hoặc metadata nhạy cảm. Prefix secret env hỗ trợ scrubbing theo dbt, nhưng không thay review project/macros/hooks và access policy.

Ghi artifacts theo run/generation, quyền đọc/retention phù hợp; XCom chỉ mang report ref/status nhỏ. Không return toàn bộ stdout, profiles dict hoặc subprocess result chứa output.

Nếu cần log detailed errors để vận hành, dùng structured sanitized diagnostics. Khi sanitation chưa chứng minh đủ, hạn chế bề mặt phát output và điều tra ở protected context thay vì bật verbose toàn deployment.

### 8.4. Login success không chứng minh quyền ghi đúng

`dbt debug` cho biết một lớp connection/system checks. Nó chưa chứng minh service account chỉ có quyền cần thiết, project đúng models hoặc output không ghi nhầm schema.

Bước kế tiếp có thể chạy một model/check đã được cấp scope rõ trong schema lab rồi xác minh database/schema/current user bằng query phù hợp. Không dùng full production project để kiểm tra credential mới.

Giữ smoke test và workload test là hai mức bằng chứng khác nhau. Bài chưa chạy cả hai, nên không báo success thực tế chỉ từ code mẫu.


## 9. Nhánh Spark: Connection submit không thay identity đọc dữ liệu

### 9.1. Ba lớp quyền cần tách

```text
Airflow worker → được phép submit tới cluster

Spark driver → được phép điều khiển application/đọc metadata và input cần thiết

Spark executors → được phép đọc/ghi data partitions khi connector thực thi ở đó
```

Connection `spark_batch` thường mô tả cluster/master/deploy options của spark-submit. Nó không tự cung cấp password JDBC, object-store credentials hoặc catalog token cho application.

Nếu driver login thành công nhưng executors không đọc được storage, việc Airflow resolve Connection thành công không chứng minh workload có đủ quyền.

Theo deployment, dùng workload identity, service account, native secret mounts, Kerberos ticket/delegation hoặc connector credential provider được hỗ trợ. Chọn cơ chế cụ thể theo cluster/connector; không có một env var chung giải quyết mọi mode.

### 9.2. Phạm vi provider và cấu trúc Connection

Phần này đối chiếu API **apache-airflow-providers-apache-spark 4.11.3**; installation thực tế phải pin provider tương thích với Airflow/runtime. Không cài thêm provider bằng “latest” vào một môi trường đang chạy rồi coi mọi field không đổi.

Spark Submit Connection có host/master và extras như deploy mode/queue/binary theo mode. [Spark Submit Connection](https://airflow.apache.org/docs/apache-airflow-providers-apache-spark/4.11.3/connections/spark-submit.html).

Ví dụ conceptual route cho một lab YARN đã được cấp:

```text
Connection ID: spark_batch
Connection Type: spark
Host: yarn
Extra deploy-mode: cluster
Extra queue: data_lab
Extra spark-binary: spark-submit
```

Host `yarn` ở đây là loại route, không là hostname warehouse. Các settings phải khớp provider/version và cluster đã chuẩn bị. Bài chưa tạo cluster hoặc Connection này.

Nếu lab dùng Kubernetes, không thay host thành `yarn` để chạy code trên. Cần master/API endpoint, namespace/service account và deployment config của chính Kubernetes mode.

### 9.3. Fail-fast tránh route mặc định ngoài ý muốn

Trong scope provider này, tài liệu operator ghi lookup Connection ID không hợp lệ có thể dẫn tới default yarn. Vì vậy không dùng một tên conn_id bất kỳ rồi coi missing Connection chắc chắn fail trước submit. [SparkSubmitOperator 4.11.3](https://airflow.apache.org/docs/apache-airflow-providers-apache-spark/4.11.3/_api/airflow/providers/apache/spark/operators/spark_submit/index.html).

Fragment sau minh họa runtime preflight ngay trong operator trước submit; cần DAG context, application file và YARN authentication thực tế. Nó không là Spark lab chạy độc lập:

```python
from airflow.exceptions import AirflowFailException
from airflow.hooks.base import BaseHook
from airflow.providers.apache.spark.operators.spark_submit import (
    SparkSubmitOperator,
)


class LabSparkSubmitOperator(SparkSubmitOperator):
    def execute(self, context):
        try:
            connection = BaseHook.get_connection("spark_batch")
        except Exception:
            raise AirflowFailException(
                "SPARK_CONNECTION_LOOKUP_FAILED"
            ) from None
        if connection.conn_type != "spark" or connection.host != "yarn":
            raise AirflowFailException("SPARK_ROUTE_NOT_ALLOWED")
        return super().execute(context)


# Đặt trong DAG context của nhánh Spark đã cấu hình.
spark_job = LabSparkSubmitOperator(
    task_id="orders_spark_lab",
    conn_id="spark_batch",
    application="/opt/pipeline-jobs/orders_lab.py",
    deploy_mode="cluster",
    yarn_queue="data_lab",
    name="orders-lab",
    verbose=False,
    conf={
        "spark.sql.shuffle.partitions": "4",
    },
    application_args=[
        "--environment", "dev",
        "--input-generation", "g3",
        "--output-generation", "g4",
    ],
    env_vars={
        "PIPELINE_ENV": "dev",
    },
)
```

`PIPELINE_ENV` và application args trong fragment đều không-secret. Application phải validate scope/generations theo contract của nó. Chuỗi dev không tự cô lập quyền nếu service identity vẫn có quyền ghi prod.

Preflight minh họa chỉ kiểm tra type/route, không thay việc validate toàn bộ provider extras, trusted application path, auth, queue permissions và cluster config. Connection do người có quyền chỉnh phải được quản lý; không cho runtime request tùy ý thay host/master.

### 9.4. Không nhét bí mật vào Spark conf hoặc application args

Tránh các cấu trúc như:

```text
--password <secret>
--conf spark.some.connector.password=<secret>
env_vars={"TOKEN": <secret>}
files="/path/to/raw-private-key"
```

Đây là anti-patterns về đường truyền trong ví dụ, không là lệnh cần chạy. Args/config/env có thể xuất hiện trong rendered fields, process metadata, Spark UI, event logs hoặc remote execution metadata, tùy deployment.

Provider masking/redaction có thể che một số patterns, nhưng không chứng minh mọi custom config key/value hay biến đổi của secret đều được che. Dùng native identity/secret delivery của platform/connector thay vì tự serialize credentials vào task fields.

Nếu một connector chỉ hỗ trợ credential qua một kênh nhất định, thiết kế rõ trust boundary, redaction, access/lifetime và kiểm thử kênh đó. Không hứa “không có secret ở process env” khi thực tế connector cần env; mô tả đúng giới hạn.

### 9.5. Kubernetes/YARN cần cơ chế riêng

Spark 3.5.7 trên Kubernetes hỗ trợ cấu hình service account/auth và mount secrets ở driver/executor theo các cơ chế của deployment. Cần thiết kế mounts/identity cho đúng bên cần đọc; env của Airflow submitter không tự phân phối an toàn tới mọi pod. [Running Spark on Kubernetes](https://spark.apache.org/docs/3.5.7/running-on-kubernetes.html).

YARN có thể dùng Kerberos/ticket/keytab/delegation semantics của cluster. Keytab là secret material; nếu có path trong Connection, file phải được provision và cấp quyền trên nơi cần dùng. Không đưa bytes keytab vào DAG, XCom hoặc upload file chung không kiểm soát.

Driver/executor credentials, UI/event-log access và auth/encryption khác nhau theo deployment. Spark security documentation mô tả các phạm vi này; một setting submit không bật toàn bộ bảo vệ tự động. [Spark Security 3.5.7](https://spark.apache.org/docs/3.5.7/security.html).

Bài không cung cấp một cấu hình identity hoàn chỉnh cho mọi cloud/cluster. Người học cần chọn mode rồi triển khai đúng platform contract, thay vì áp fragment YARN sang Kubernetes bằng thay một biến.

### 9.6. Kiểm chứng Spark ở đúng điểm

Một smoke test Spark có thể:

```text
submit bằng identity lab
    → driver chạy
    → executor thực sự đọc một input fixture được cấp quyền
    → ghi output vào prefix/schema lab
    → xác minh output identity/scope
    → trả external application ID + status/ref an toàn
```

Không chỉ chạy `spark.range(1).count()` rồi kết luận storage/JDBC credential đã đúng. Workload đó có thể không chạm tài nguyên cần auth.

Test cần xem Airflow rendered fields/logs, submit argv, driver/executor logs và Spark UI/event logs bằng fake sentinel/controlled audit. Không in secret thật trên cả driver và executor để “so giá trị”.

## 10. Rotation, retry và nhiều môi trường

### 10.1. Rotation không cần sửa DAG literal

Nếu DAG chỉ dùng `dbt_warehouse`, rotation thay giá trị ở authoritative secret source và xử lý lifecycle của consumers.

Với env-injected Connection, process đang chạy thường giữ env cũ; cần redeploy/restart workers theo cơ chế deployment. Với external backend, có thể có caching hoặc token lifetime riêng; cần kiểm chứng lúc credential mới được resolve, không hứa mọi task đổi ngay lập tức.

Lab resolve Connection ở mỗi task cần dùng, nhưng một dbt child đã start vẫn giữ env nó nhận. Rotating backend không tự thay password trong process đang chạy.

### 10.2. Giữ data identity ổn định khi credential đổi

Retry vì transient auth/network không được âm thầm đổi dataset interval/input snapshot/output generation. Credential rotation và dữ liệu được xử lý là hai trục version khác nhau.

Audit có thể ghi Connection ID, môi trường và secret version/reference nếu policy/backend hỗ trợ mà không lộ giá trị. Không dùng password hash trong log làm “version”: nó vẫn có thể tiết lộ thông tin không cần thiết và không thay secret-manager version.

Nếu rotation làm user/role/permissions thay đổi, kiểm tra destination/least privilege lại; không chỉ login.

### 10.3. Tránh credential dùng chung quá rộng

Một service account có toàn quyền mọi môi trường khiến allowlist trong code trở thành lớp yếu: một bug hoặc DAG bị sửa có thể bypass nó.

Cấp quyền theo workload/môi trường/dataset cần thiết, tách identities khi phù hợp. Credential store không thay authorization của warehouse/storage/cluster.

DAG authors, plugin code và worker image có cùng trust liên quan secret access. Người có quyền chạy arbitrary code dưới một worker identity có thể resolve/export secrets identity đó được phép đọc; cần quản lý quyền triển khai, không chỉ khóa field password trong UI.

### 10.4. Không fallback khi mất secret

Nếu missing Connection, backend unreachable hoặc credential hết hạn, không tự dùng một default password, local profile cũ hay prod Connection.

Fail rõ theo reason code, giữ publication/output cũ hợp lệ và phục hồi nguyên nhân. Một fallback làm task xanh nhưng ghi nhầm đích là rủi ro dữ liệu lớn hơn một task fail có scope rõ.

Retry chỉ với lỗi có khả năng phục hồi và budget phù hợp. Credential sai/permission denied lặp lại không được giải quyết bằng vô hạn retries; network/backend transient và rotation timing cần policy riêng.

### 10.5. Sau khi secret từng lọt vào source/log

Bỏ literal khỏi DAG không thu hồi bản đã lộ trong history/log/artifacts. Cần xử lý credential version đã lộ qua rotation/revoke theo quyền vận hành và kiểm tra nơi đã lưu, đồng thời sửa đường phát output.

Không yêu cầu người khác gửi secret vào issue/chat để xác minh. Bằng chứng cần lưu là loại lộ, phạm vi/version/time và remediation status, không là giá trị secret.

Bài không thực hiện rotation hoặc dọn lịch sử thật; đây là quy tắc xử lý trong lab/triển khai.

## 11. Chẩn đoán có cấu trúc

### 11.1. Connection trong UI đúng nhưng task vẫn dùng giá trị khác

Kiểm tra:

```text
Connection ID chính xác
authoritative source/search order
env injection trên worker đang chạy task
backend scope/path + identity
worker deployment/version có cũ không
metadata DB Connection có bị shadow bởi env/backend không
```

Không export toàn bộ Connections để so sánh. Người có quyền backend xem source/version metadata, còn smoke task trả lookup/policy status.

### 11.2. dbt trên terminal chạy được, Airflow task fail

Terminal và worker có thể khác executable, adapter dependencies, network, CA bundle, OS permissions, env hoặc Connection source.

So sánh **tên/phiên bản/path/config không-secret** ở đúng runtime. Đừng copy toàn bộ shell env cá nhân vào worker; nó có thể mang credentials ngoài scope hoặc làm test pass nhờ một profile cũ không được quản lý.

Lab child env tối thiểu cố ý không kế thừa mọi AIRFLOW_CONN_*/DBT_* từ parent. Nếu cần thêm CA/proxy/runtime variables, allowlist từng mục và phân loại sensitivity trước.

### 11.3. dbt debug fail nhưng không có raw output

Smoke code ưu tiên reason code và không phát diagnostics thô. Để tìm nguyên nhân, người có quyền có thể thực hiện controlled diagnostic invocation trong isolated lab context, bảo vệ log/artifact access và chỉ chia sẻ bản đã sanitize.

Phân biệt:

- Connection lookup/policy.
- Executable/dependencies.
- DNS/network.
- TLS trust/hostname.
- Authentication.
- Database/schema authorization.
- dbt project/profile/adapter compatibility.

Không sửa `verify-full` thành `disable` để bỏ qua lỗi TLS rồi gọi là cấu hình hoàn tất.

### 11.4. Spark submit pass nhưng data read fail

Kiểm tra workload identity và permissions tại driver/executor, connector config và nơi secret được mount/resolve. Submit auth chỉ là quyền điều khiển cluster, không tự là quyền data plane.

Nếu remote job vẫn chạy sau task timeout, giữ external ID và reconcile/cancel theo platform contract. Không retry tạo job mới chỉ để thử credential lại mà bỏ orphan job.

### 11.5. Ghi evidence không có secret

Một record evidence có thể là:

```json
{
  "lab": "secretless_dbt_connection_lab",
  "environment": "dev",
  "connection_id": "dbt_warehouse",
  "connection_source_policy": "deployment-managed",
  "configuration_check": "PASS",
  "runtime_smoke": "NOT_RUN",
  "credential_value_recorded": false
}
```

`NOT_RUN` chỉ đổi thành PASS khi có execution evidence thật. Không lưu username/password/full URI hoặc full env để chứng minh đã cấu hình. Nếu lưu tool versions, run IDs và timestamps, giữ metadata theo access policy.

Trong tài liệu này runtime smoke vẫn là chưa chạy; các PASS kỳ vọng ở phần hướng dẫn không là log actual.


## 12. Bài tập tự làm

Dùng scope lab dev/staging, Connection dbt_warehouse và các template đã cho. Không đưa credentials thật vào câu trả lời, shell command hoặc file bài tập.

### Bài 1 — Phân loại và đặt đúng nơi

Cho các giá trị: Connection ID, password, interval UTC, Spark application path, output generation, keytab bytes, target_schema, CA certificate path, access token, external Spark job ID.

Nêu loại cấu hình và nơi nên giữ/chuyển giao. Những giá trị nào có thể đi vào Params/XCom theo contract, những giá trị nào phải resolve qua identity/secret mechanism?

Vì sao Connection ID không là credential nhưng vẫn cần quyền truy cập phù hợp?

### Bài 2 — Lookup collision

UI có dbt_warehouse với password đã rotation. Worker còn AIRFLOW_CONN_DBT_WAREHOUSE cũ. Deployment còn cấu hình custom secrets backend có cùng ID.

Theo Airflow 2.10.5, lookup ưu tiên thế nào? Sửa entry trong UI có bảo đảm task dùng nó không? Nêu cách điều tra mà không print/export secret.

### Bài 3 — Mapping Airflow Connection sang dbt

Trong lab, Connection.schema là warehouse_dev, Extra.target_schema là analytics_dev, port 5432.

Điền dbt.dbname, dbt.schema, dbt.port và nơi user/password được resolve. Vì sao không dùng `schema=connection.schema` cho mọi adapter?

Port/env là string khi vào dbt profile thì cần xử lý thế nào? Secret có nên có default literal khi env thiếu không?

### Bài 4 — Theo dấu secret

Với DAG chính, xác định secret có thể hiện diện ở:

- DAG source/profile template.
- Worker memory.
- Child process env.
- argv.
- XCom.
- Raw stdout/stderr Airflow log.
- Process/host inspection có đặc quyền.

Giải thích vì sao pop secret khỏi child_env không là secure erase và masking không cho phép print Connection.

### Bài 5 — Smoke test và evidence

Validation task success nhưng dbt_connection_smoke fail. Người vận hành đề xuất return toàn bộ subprocess output và env qua XCom.

Nêu cách chẩn đoán phù hợp và bằng chứng có thể chia sẻ. `dbt debug` success chứng minh gì, chưa chứng minh gì về model quality/quyền ghi? Vì sao script unit model PASS chưa là runtime smoke PASS?

### Bài 6 — Spark ba lớp identity

Airflow submit Spark job thành công; driver khởi động, nhưng executor đọc storage bị denied.

Giải thích sự khác nhau giữa Connection spark_batch, submit auth và data credentials. Env của Airflow worker hoặc env_vars của operator có tự làm mọi executor có quyền đúng không?

Thiết kế ngắn một test chạm đúng tài nguyên lab và những bề mặt cần kiểm tra rò rỉ bằng fake sentinel.

### Bài 7 — Rotation và routing

Đổi password ở authoritative backend, một dbt child đã chạy và một worker dùng env-injected Connection vẫn còn sống.

Những process nào có thể còn credential cũ? Cần kiểm chứng lifecycle nào? Retry có được đổi input snapshot/output generation chỉ để chạy với credential mới không?

Nếu thiếu Connection hoặc auth fail, có nên fallback sang local profile/prod Connection không?

### Bài 8 — Sửa anti-pattern DAG

Một DAG làm như sau:

```text
parse DAG:
  đọc Connection và password
  ghép vào bash_command: dbt --vars '{"password": "..."}'
  env = os.environ.copy()

task:
  print env để debug
  return connection.get_uri()

Spark task:
  nhận URI qua XCom
  đặt token vào --conf của spark-submit
```

Đây là mô tả anti-pattern, không là code cần thực thi. Viết lại trách nhiệm từng bước và nêu ít nhất năm điểm cần thay để giữ DAG không chứa/không chuyển giao secret qua metadata channel.

## 13. Tự đối chiếu

### Đáp án 1

| Giá trị | Nơi/vai trò |
|---|---|
| Connection ID | Reference không-secret trong code/request đã cho phép |
| Password/access token | Secret source, resolve tại nơi cần dùng |
| Interval/output generation | Runtime data request, validate rồi bàn giao nhỏ |
| Spark application path | Deployment config trusted/allowlisted |
| Keytab bytes | Secret material, platform provisioning có kiểm soát |
| target_schema | Connection/deployment mapping, validate theo môi trường |
| CA certificate path | Trust/runtime config trên worker/compute cần dùng |
| External Spark job ID | Metadata vận hành, XCom/registry theo access policy |

Connection ID không tự cho phép truy cập. Worker identity phải có quyền resolve và dùng tài nguyên tương ứng; người có quyền sửa DAG cũng nằm trong trust model vì có thể chạy code dưới worker identity.

User/host/schema metadata có thể nhạy cảm theo tổ chức. Không-secret về auth không tự có nghĩa được log công khai.

### Đáp án 2

Khi custom backend được bật, lookup ưu tiên custom backend, sau đó env, sau đó metastore trong scope 2.10.5. Vì vậy UI update chưa chắc là giá trị được task đọc.

Kiểm tra deployment config/backend class, namespace/secret metadata, worker env injection presence và version mà không xuất giá trị. Ghi một nguồn authoritative, xử lý collisions/migration rồi chạy runtime smoke an toàn ở đúng worker.

UI/list không hiện env/backend entry không chứng minh Connection thiếu. Không export toàn bộ connection JSON/URI chỉ để xác định source.

### Đáp án 3

Mapping lab:

```text
Connection.schema       → dbt dbname = warehouse_dev
Extra.target_schema     → dbt schema = analytics_dev
Connection.port         → env string "5432" → Jinja int
Connection.login        → DBT_ENV_SECRET_USER
Connection.password     → DBT_ENV_SECRET_PASSWORD
```

User/password được resolve trong task runtime rồi cấp cho child env, không là literal của profile template. Profile dùng env_var với tên biến; thiếu secret phải fail, không có default password literal.

Airflow/schema và adapter/schema có semantics khác nhau theo loại connection. Postgres database khác target schema; copy field mù có thể kết nối/ghi sai namespace.

Numeric env fields cần cast theo adapter/profile. Cast không thay range/policy validation của Connection.

### Đáp án 4

Trong code chính:

| Bề mặt | Secret thật có chủ đích ở đó? |
|---|---|
| DAG/profile template | Không; chỉ tên biến/Connection ID |
| Worker memory | Có trong lúc resolve/use |
| Child env | Có để dbt auth |
| argv | Không |
| XCom | Không |
| stdout/stderr thô phát ra Airflow | Không trong smoke code |
| Host/process inspection được cấp quyền | Có thể đọc env/memory theo quyền hệ thống |

Temporary logs/artifacts do công cụ tạo vẫn cần lifecycle/access; code không tuyên bố mọi thư viện/backend không bao giờ log sai. Infrastructure và integration tests cần kiểm chứng.

pop khỏi dict không xóa mọi copy của Python strings, environment child hoặc memory OS. Masking chỉ là một lớp giảm exposure có scope/registration rules; không cho phép print Connection, URI hoặc env.

### Đáp án 5

Không return env/raw output qua XCom. Dùng reason codes và phân loại lookup/policy/executable/network/TLS/auth/authorization/adapter. Người có quyền điều tra protected diagnostics/server logs và chỉ chia sẻ metadata/bản sanitize phù hợp.

Evidence chia sẻ có thể gồm run/task IDs, môi trường, Connection ID, actual versions, status/reason code, timestamps và report reference được bảo vệ. Không có password/full URI/env dump.

dbt debug success là evidence cho connection/config/system checks của invocation đó. Nó chưa chứng minh model đã build, output đúng, quyền chỉ đủ scope hoặc quality checks đạt.

Unit model không gọi Airflow, network hoặc dbt. BOUNDARY_MODEL_PASS chỉ chứng minh assertions về fake data/interface; runtime smoke cần execution evidence thật.

### Đáp án 6

spark_batch mô tả route/options submit theo provider. Submit auth cho phép gửi job/điều khiển cluster. Data auth cho phép driver/executors đọc/ghi storage/JDBC/catalog; các quyền có thể khác nhau.

Env worker không tự tồn tại ở remote driver/executors. Operator env_vars có semantics theo deploy mode/provider và có bề mặt metadata riêng; không nên dùng nó như một kênh credential chung được mặc định an toàn.

Test nên submit application lab đọc một fixture ở storage được cấp, thực thi read trên executors, ghi output lab và xác minh scope/content. Một count không chạm storage không chứng minh data permissions.

Dùng fake sentinel/controlled audit để kiểm tra DAG rendered fields/XCom/task logs, submit argv/config, driver/executor logs, UI/event logs và deployment descriptors. Không in secret thật để so sánh.

### Đáp án 7

dbt child đã start giữ env nó nhận. Worker env-injected Connection có thể vẫn chứa giá trị cũ tới khi deployment refresh/restart. Backend lookup có thể có caching/token lifetime; cần kiểm chứng version resolution theo implementation, không hứa đổi tức thời.

Lab resolve lại ở task cần dùng, nhưng không thể thay secret trong mọi process đang chạy bằng cách sửa backend. Rotation cần kế hoạch auth overlap/revoke và health checks phù hợp quyền vận hành.

Credential mới không làm thay scope dữ liệu. Retry cùng logical operation giữ input snapshot/output generation trừ khi tạo một run/generation mới có chủ đích.

Missing/auth fail không được fallback sang profile cũ hoặc prod. Fail có reason, xử lý authoritative source/permissions/network rồi chạy lại theo policy.

### Đáp án 8

Thiết kế lại:

```text
parse DAG:
  chỉ định graph, Connection ID và config không-secret

task runtime:
  resolve Connection bằng identity đã cấp
  validate environment/type/host/database/schema
  cấp credential tối thiểu tại nơi workload auth
  không đưa vào argv/templated fields/XCom
  theo dõi exit/job status
  trả status/artifact/job ref nhỏ

remote Spark:
  dùng platform/connector identity hoặc secret delivery đúng mode
  driver/executor chỉ được scope cần thiết
```

Các điểm phải thay:

1. Không resolve secret ở parse time; tránh top-level network/backend access và kéo secret vào scheduler/parser.
2. Không ghép password vào command/--vars; dùng profile env placeholders và runtime delivery phù hợp.
3. Không copy toàn bộ parent env; allowlist biến cần thiết.
4. Không print env hoặc rely masking để cho phép output raw.
5. Không return Connection URI qua XCom; downstream resolve reference riêng.
6. Không đặt token vào Spark conf/application args một cách tùy ý; dùng identity/secret mechanism của cluster/connector.
7. Kiểm tra routing/permissions theo môi trường, không cho arbitrary Params chọn prod.
8. Quản lý logs/artifacts/rotation và kiểm chứng ở worker/driver/executor thật.
9. Giữ data request/lineage tách credential lifecycle.
10. Không báo cấu hình đã an toàn/đã kết nối khi chưa có evidence thực thi và kiểm tra scope.

Nếu secret đã từng bị ghi vào source/history/logs, sửa code thôi chưa thu hồi version đã lộ. Xử lý rotation/revoke và các bản lưu theo quyền vận hành, không copy secret vào bằng chứng.
