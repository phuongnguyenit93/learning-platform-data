# Cấu hình retry, backoff và timeout cho từng task rồi kiểm tra tác dụng phụ trước khi thực thi lại

Một task báo lỗi không chứng minh nó chưa ghi gì. Nếu task đã commit dữ liệu rồi mất phản hồi, retry bằng cách cộng lại toàn bộ kết quả có thể làm báo cáo tăng gấp đôi. Timeout cũng chỉ giới hạn một lần thực thi theo cơ chế công cụ; nó không tự hoàn tác tác động đã commit hoặc hủy mọi công việc từ xa.

Bài thực hành dùng một DAG ba task và một SQLite **riêng cho dữ liệu lab** để kiểm tra hai vấn đề cùng lúc: Airflow thử lại khi nào, và việc gọi lại có giữ đúng tác động nghiệp vụ hay không. Các ca gồm lỗi trước ghi, mất xác nhận sau commit, timeout trước/sau commit và lỗi vĩnh viễn.

Mốc API là **Airflow 2.10.5, Python 3.11 trên Linux**. Các lệnh và mã dưới đây chưa được thực thi trong quá trình soạn bài; kết quả là kỳ vọng để đối chiếu sau khi người học tự chạy. Không có dữ liệu thật hoặc dịch vụ bên ngoài nào cần được cập nhật.

## 1. Ý nghĩa các tham số cần kiểm tra

| Tham số/khái niệm | Vai trò | Điều không được suy ra |
|---|---|---|
| retries | Số lần thử lại tự động sau lần đầu | retries=2 không có nghĩa tổng chỉ hai lần |
| retry_delay | Độ trễ cơ sở trước lần thử lại | Worker chắc chắn bắt đầu đúng sau chừng đó giây |
| retry_exponential_backoff | Tăng khoảng chờ theo số lần thử, theo thuật toán của phiên bản | Lịch luôn đúng 10,20,40 giây không có sai lệch |
| max_retry_delay | Giới hạn độ trễ retry tính được khi dùng backoff | Giới hạn toàn thời gian hàng đợi hay toàn DAG |
| execution_timeout | Giới hạn thời gian của mỗi lần thực thi task | Tự hoàn tác dữ liệu đã commit |
| Timeout của client/API/job | Giới hạn riêng ở hệ thống được gọi | Có cùng phạm vi với execution_timeout |
| Hạn công bố sản phẩm | Mốc dữ liệu phải được dùng được | Chỉ cần task chưa timeout là còn đúng hạn |

Airflow áp dụng execution_timeout theo từng lần thực thi; vượt ngưỡng gây AirflowTaskTimeout. Sensor còn có ngữ nghĩa timeout riêng, không thay bằng cách gắn cùng một tham số cho mọi loại task. [Timeout task Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/tasks.html#timeouts).

Với retries=2, một task bắt đầu mới có tối đa ba lần thực thi tự động nếu mỗi lần lỗi còn đủ điều kiện retry. Clear thủ công hoặc tạo run mới có thể tạo thêm lần chạy ngoài giới hạn đó.

### Backoff không phải lịch bắt đầu chính xác

Trong Airflow 2.10.5, next_retry_datetime tính độ trễ tăng theo số lần thử với phần dao động xác định từ danh tính task instance, sau đó giới hạn bởi max_retry_delay nếu có. Mốc retry dựa trên thời điểm kết thúc lần lỗi. [Triển khai retry của Airflow 2.10.5](https://github.com/apache/airflow/blob/2.10.5/airflow/models/taskinstance.py).

Sau khi đủ điều kiện, task còn có thể chờ scheduler, slot hoặc worker. Vì vậy:

~~~text
Thời gian từ lỗi tới lần bắt đầu sau
    = khoảng chờ retry theo chính sách
    + thời gian chờ điều phối/tài nguyên sau đó
~~~

Không đặt assertion rằng start_attempt_2 − end_attempt_1 luôn bằng đúng retry_delay. Hãy lưu cả mốc đủ điều kiện và mốc bắt đầu thực tế.

## 2. Hợp đồng tác động phụ của lab

Lab mô phỏng **áp dụng một điều chỉnh doanh thu 100 đơn vị nhỏ nhất** cho một ngày. Đây là một delta có định danh, khác với snapshot tổng cửa sổ được đem cộng nhiều lần.

Đầu vào nghiệp vụ mặc định:

~~~text
dataset: sales_daily
partition: 2024-01-10
amount_minor: 100
logic_version: adjustment_v1
~~~

Mỗi ca có case_id riêng để cách ly dữ liệu thử. request_key của lab gồm dataset, partition và case_id. Khi gọi lại cùng case_id với cùng payload, chỉ được có **một** tác động cộng 100.

| Trạng thái quan sát trước lần thử | Quyết định |
|---|---|
| Chưa có ledger entry và đọc thành công | Có thể thực hiện theo giao thức transaction |
| Có entry khớp payload | Trả kết quả đã commit, không cộng nữa |
| Có cùng khóa nhưng payload khác | Báo xung đột, không retry mù |
| Không đọc/xác minh được ledger | Chưa biết tác động có xảy ra; không được coi là “chưa ghi” |

Trong sản xuất, case_id không được biến thành một UUID mới mỗi lần retry. Khóa nghiệp vụ cần ổn định theo yêu cầu thật, chẳng hạn dataset, phân vùng và mã điều chỉnh/phiên bản được quản lý. Case ID mới trong lab chỉ dùng để tạo các ca độc lập.

Sổ ledger và bảng tổng phải được cập nhật trong cùng transaction. Nếu ghi dấu “đã làm” rồi cộng tiền bằng hai commit rời, lỗi ở giữa có thể gây mất hoặc cộng lặp. Bài dùng BEGIN IMMEDIATE của SQLite để bảo vệ việc kiểm tra và ghi. [Transaction SQLite](https://www.sqlite.org/lang_transaction.html).

SQLite này nằm ở lab_state/effects.sqlite, **không phải** metadata database của Airflow. Không đưa bảng thử vào schema nội bộ của bộ điều phối.

## 3. DAG và cấu hình từng task

~~~mermaid
flowchart LR
    P["prepare_request"] --> A["apply_adjustment"]
    A --> V["verify_effect"]
~~~

| Task | retries | retry_delay | Backoff | max_retry_delay | execution_timeout |
|---|---:|---:|---|---:|---:|
| prepare_request | 1 | 5 giây | Không | — | 15 giây |
| apply_adjustment | 2 | 10 giây | Có | 30 giây | 10 giây |
| verify_effect | 0 | — | Không | — | 10 giây |

Các ngưỡng ngắn để quan sát lab, không dùng làm mặc định sản xuất. prepare có thể mô phỏng một lỗi chuẩn bị tạm thời; apply là bước có tác động cần bảo vệ; verify không tự retry trong bài để không che lỗi đối soát.

Nếu apply dùng hết ba lần timeout, phần runtime tối đa theo cấu hình là khoảng 3×10 giây. Hai khoảng retry tính được bị chặn ở tối đa 30 giây mỗi khoảng. Tổng 90 giây chỉ là bao tính từ các ngưỡng đó, **chưa bao gồm** chờ scheduler/worker và các phần vận hành khác; nó không phải deadline hoàn tất của DAG.

Không tăng retries chỉ để mọi task “có thêm cơ hội” nếu input sai không thể tự sửa. Lỗi input xác định hoặc xung đột khóa phải được phân loại để dừng sớm.

## 4. Chuẩn bị môi trường thử có scheduler

Dùng một thư mục lab riêng trên Linux. Các lệnh là Bash; người dùng Windows có thể dùng một môi trường Linux đã chuẩn bị như WSL/container và giữ đường dẫn thống nhất trong môi trường đó.

~~~bash
python3.11 -m venv .venv-airflow
source .venv-airflow/bin/activate

export RETRY_LAB_ROOT="$PWD"
export AIRFLOW_HOME="$PWD/.airflow-retry-lab"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__EXECUTOR=SequentialExecutor

mkdir -p dags "$AIRFLOW_HOME" lab_state

python -m pip install "apache-airflow==2.10.5" --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-2.10.5/constraints-3.11.txt"
airflow db migrate
airflow version
~~~

Xác minh 2.10.5 và metadata DB riêng của lab. Nếu shell đang có một SQL_ALCHEMY_CONN hoặc cấu hình Airflow từ môi trường khác, kiểm tra nó trước khi migrate/trigger; AIRFLOW_HOME riêng không tự vô hiệu hóa mọi biến cấu hình đã có.

Hai bước cần phân biệt:

- Nạp DagBag để kiểm tra import và thuộc tính task.
- Chạy bằng scheduler để quan sát khoảng chờ retry, trạng thái up_for_retry và thời điểm thực thi.

dag.test hữu ích để debug task nhưng mặc định bỏ vòng scheduler/executor của môi trường. Bài không dùng một lượt dag.test làm bằng chứng thời gian backoff ngoài thực tế. [Debug DAG Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/debug.html).

## 5. Tạo DAG: sổ tác động và nhật ký quan sát

Lưu các khối mã ở phần 5 và phần 6 liên tiếp trong dags/retry_effects_lab.py. Bài không tạo file này thay bạn; đây là nội dung để thực hành trong môi trường lab.

~~~python
import hashlib
import json
import logging
import os
import re
import sqlite3
import time
import uuid
from datetime import date, timedelta
from pathlib import Path

import pendulum

from airflow.decorators import dag, task
from airflow.exceptions import AirflowException, AirflowFailException
from airflow.operators.python import get_current_context


LOGGER = logging.getLogger(__name__)
DAG_ID = "lab_retry_effects"
MODES = {
    "success",
    "prepare_flaky",
    "transient_before",
    "lost_ack",
    "timeout_after_commit",
    "always_timeout_before",
    "permanent",
}


def _root():
    # Called at runtime, not during DAG import.
    return Path(os.environ["RETRY_LAB_ROOT"]).resolve()


def _connect():
    path = _root() / "lab_state" / "effects.sqlite"
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        str(path),
        timeout=2,
        isolation_level=None,
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS applied (
            request_key TEXT PRIMARY KEY,
            payload_hash TEXT NOT NULL,
            case_id TEXT NOT NULL,
            partition_date TEXT NOT NULL,
            amount_minor INTEGER NOT NULL,
            committed_at TEXT NOT NULL
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS totals (
            case_id TEXT PRIMARY KEY,
            total_minor INTEGER NOT NULL
        )
        """
    )
    return connection


def _event(context, phase, request=None, **details):
    ti = context["ti"]
    run_id = context.get("run_id") or ti.run_id
    event = {
        "observed_at": pendulum.now("UTC").isoformat(),
        "dag_id": DAG_ID,
        "run_id": run_id,
        "task_id": ti.task_id,
        "try_number_observed": ti.try_number,
        "phase": phase,
        **details,
    }
    if request is not None:
        event["case_id"] = request["case_id"]
        event["request_key"] = request["request_key"]

    run_token = hashlib.sha256(run_id.encode("utf-8")).hexdigest()[:20]
    folder = _root() / "lab_state" / "events" / run_token
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid.uuid4().hex}.json"
    path.write_text(
        json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    LOGGER.info("LAB_EVENT %s", json.dumps(event, ensure_ascii=False))


def _on_retry(context):
    ti = context["ti"]
    _event(
        context,
        "retry_scheduled",
        failed_execution_end=ti.end_date.isoformat() if ti.end_date else None,
        next_retry_at=ti.next_retry_datetime().isoformat(),
    )


def _matches(row, request):
    if row[0] != request["payload_hash"]:
        raise AirflowFailException("REQUEST_KEY_PAYLOAD_CONFLICT")


def _probe(request):
    connection = _connect()
    try:
        row = connection.execute(
            "SELECT payload_hash FROM applied WHERE request_key = ?",
            (request["request_key"],),
        ).fetchone()
        if row is None:
            return False
        _matches(row, request)
        return True
    finally:
        connection.close()


def _apply_once(request):
    connection = _connect()
    try:
        connection.execute("BEGIN IMMEDIATE")

        # Re-check inside the same transaction that owns the effect.
        row = connection.execute(
            "SELECT payload_hash FROM applied WHERE request_key = ?",
            (request["request_key"],),
        ).fetchone()
        if row is not None:
            _matches(row, request)
            connection.execute("ROLLBACK")
            return False

        connection.execute(
            """
            INSERT INTO totals(case_id, total_minor)
            VALUES (?, 0)
            ON CONFLICT(case_id) DO NOTHING
            """,
            (request["case_id"],),
        )
        connection.execute(
            "UPDATE totals SET total_minor = total_minor + ? WHERE case_id = ?",
            (request["amount_minor"], request["case_id"]),
        )
        connection.execute(
            """
            INSERT INTO applied(
                request_key, payload_hash, case_id,
                partition_date, amount_minor, committed_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                request["request_key"],
                request["payload_hash"],
                request["case_id"],
                request["partition"],
                request["amount_minor"],
                pendulum.now("UTC").isoformat(),
            ),
        )
        connection.execute("COMMIT")
        return True
    finally:
        # Closing an uncommitted SQLite transaction rolls it back.
        # A commit already completed is not undone by closing.
        connection.close()
~~~

_probe được gọi trước khi mô phỏng hoặc thực hiện lại tác động. _apply_once vẫn kiểm tra lần nữa **trong transaction** để tránh khoảng hở giữa “đọc thấy chưa có” và “cộng tiền”.

Kiểm tra tồn tại trong Python rồi UPDATE riêng, không có ràng buộc và transaction, chưa bảo vệ được hai lời gọi cạnh tranh. Khóa primary key, kiểm tra payload và transaction có vai trò khác nhau.

Nhật ký event ghi mỗi quan sát thành một JSON riêng, liên kết run/task/lần thử. Nó phục vụ đo và chẩn đoán, không phải nguồn quyết định tác động đã commit. Nếu một event hậu commit chưa được ghi do tiến trình dừng, ledger vẫn là bằng chứng cần kiểm tra.

_on_retry ghi mốc đủ điều kiện do TaskInstance tính. Callback có thể lỗi riêng, nên không dựa vào callback để chống cộng lặp. Quyết định chống lặp nằm ngay trong lần thực thi task và transaction.

## 6. Tạo DAG: task và các điểm gây lỗi

Dán tiếp phần này trong cùng file:

~~~python
@dag(
    dag_id=DAG_ID,
    start_date=pendulum.datetime(2024, 1, 1, tz="UTC"),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    tags=["lab", "retry", "side-effects"],
)
def retry_effects_lab():

    @task(
        retries=1,
        retry_delay=timedelta(seconds=5),
        retry_exponential_backoff=False,
        execution_timeout=timedelta(seconds=15),
        on_retry_callback=_on_retry,
    )
    def prepare_request():
        context = get_current_context()
        _event(context, "task_start")

        conf = context["dag_run"].conf or {}
        case_id = conf.get("case_id")
        mode = conf.get("mode", "success")
        partition = conf.get("partition", "2024-01-10")
        amount = conf.get("amount_minor", 100)

        if not isinstance(case_id, str) or re.fullmatch(
            r"[a-z0-9_]{1,48}", case_id
        ) is None:
            raise AirflowFailException("Invalid case_id")
        if not isinstance(mode, str) or mode not in MODES:
            raise AirflowFailException("Invalid mode")
        if not isinstance(partition, str):
            raise AirflowFailException("Invalid partition")

        try:
            if date.fromisoformat(partition).isoformat() != partition:
                raise ValueError("Use ISO date")
        except ValueError as exc:
            raise AirflowFailException("Invalid partition") from exc

        if type(amount) is not int or not 0 < amount <= 1000000:
            raise AirflowFailException("Invalid amount_minor")

        if mode == "prepare_flaky" and context["ti"].try_number == 1:
            _event(context, "injected_prepare_failure")
            raise AirflowException("Temporary preparation failure")

        payload = {
            "dataset": "sales_daily",
            "partition": partition,
            "amount_minor": amount,
            "logic_version": "adjustment_v1",
        }
        canonical = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
        )
        request = {
            **payload,
            "case_id": case_id,
            "mode": mode,
            "request_key": f"sales_daily:{partition}:{case_id}",
            "payload_hash": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        }
        _event(context, "prepared", request)
        return request

    @task(
        retries=2,
        retry_delay=timedelta(seconds=10),
        retry_exponential_backoff=True,
        max_retry_delay=timedelta(seconds=30),
        execution_timeout=timedelta(seconds=10),
        on_retry_callback=_on_retry,
    )
    def apply_adjustment(request):
        context = get_current_context()
        _event(context, "task_start", request)

        exists = _probe(request)
        _event(context, "probe", request, already_committed=exists)

        if exists:
            _event(context, "reused_committed_effect", request)
            return request

        mode = request["mode"]
        attempt = context["ti"].try_number

        if mode == "permanent":
            _event(context, "injected_permanent_failure", request)
            raise AirflowFailException("Permanent input error in lab")

        if mode == "transient_before" and attempt <= 2:
            _event(context, "injected_before_commit", request)
            raise AirflowException("Temporary failure before business write")

        if mode == "always_timeout_before":
            _event(context, "sleep_before_commit", request, sleep_seconds=30)
            time.sleep(30)

        inserted = _apply_once(request)
        _event(context, "effect_checked", request, newly_committed=inserted)

        if inserted and mode == "lost_ack":
            _event(context, "injected_lost_ack", request)
            raise AirflowException("Commit completed; acknowledgement lost")

        if inserted and mode == "timeout_after_commit":
            _event(context, "sleep_after_commit", request, sleep_seconds=30)
            time.sleep(30)

        _event(context, "task_return", request)
        return request

    @task(
        retries=0,
        execution_timeout=timedelta(seconds=10),
    )
    def verify_effect(request):
        context = get_current_context()
        _event(context, "task_start", request)

        connection = _connect()
        try:
            ledger = connection.execute(
                """
                SELECT COUNT(*), COALESCE(SUM(amount_minor), 0)
                FROM applied WHERE case_id = ?
                """,
                (request["case_id"],),
            ).fetchone()
            total_row = connection.execute(
                "SELECT total_minor FROM totals WHERE case_id = ?",
                (request["case_id"],),
            ).fetchone()
        finally:
            connection.close()

        expected = (1, request["amount_minor"])
        if ledger != expected or total_row != (request["amount_minor"],):
            raise AirflowFailException(
                f"SIDE_EFFECT_MISMATCH: ledger={ledger}, total={total_row}"
            )

        _event(
            context,
            "verified",
            request,
            ledger_rows=ledger[0],
            total_minor=total_row[0],
        )
        return {
            "case_id": request["case_id"],
            "ledger_rows": ledger[0],
            "total_minor": total_row[0],
        }

    verify_effect(apply_adjustment(prepare_request()))


dag = retry_effects_lab()
~~~

schedule=None trong bài chỉ nhận các run được kích hoạt thủ công/API. Ngày nghiệp vụ được truyền tường minh bằng conf.partition, không suy từ thời điểm bấm Trigger. Fault mode là điều kiện thử, không nằm trong fingerprint nghiệp vụ; cùng request chuyển từ ca mất phản hồi sang gọi lại bình thường vẫn được nhận diện.

AirflowFailException làm task failed mà bỏ các retry còn lại, phù hợp lỗi dữ liệu xác định trong lab. AirflowException thông thường đi theo chính sách retry đã cấu hình. [Special exceptions Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/tasks.html#special-exceptions).

Bài không bắt AirflowTaskTimeout để biến nó thành success. Khi sleep quá ngưỡng, Airflow ghi trạng thái và quyết định retry theo chính sách. Nếu đang ngủ sau commit, lần thử sau phải thấy tác động đã tồn tại.

## 7. Kiểm tra import và thuộc tính chính sách

Trước khi chạy scheduler, nạp đúng file bằng DagBag:

~~~bash
python - <<'PY'
from datetime import timedelta
from pathlib import Path

from airflow.models.dagbag import DagBag

bag = DagBag(
    dag_folder=str(Path("dags/retry_effects_lab.py").resolve()),
    include_examples=False,
    safe_mode=False,
)
assert not bag.import_errors, bag.import_errors
dag = bag.dags["lab_retry_effects"]

assert set(dag.task_ids) == {
    "prepare_request", "apply_adjustment", "verify_effect"
}
assert dag.get_task("prepare_request").downstream_task_ids == {
    "apply_adjustment"
}
assert dag.get_task("apply_adjustment").downstream_task_ids == {
    "verify_effect"
}

prepare = dag.get_task("prepare_request")
apply = dag.get_task("apply_adjustment")
verify = dag.get_task("verify_effect")

assert prepare.retries == 1
assert prepare.retry_delay == timedelta(seconds=5)
assert prepare.retry_exponential_backoff is False
assert prepare.execution_timeout == timedelta(seconds=15)

assert apply.retries == 2
assert apply.retry_delay == timedelta(seconds=10)
assert apply.retry_exponential_backoff is True
assert apply.max_retry_delay == timedelta(seconds=30)
assert apply.execution_timeout == timedelta(seconds=10)

assert verify.retries == 0
assert verify.execution_timeout == timedelta(seconds=10)

print("RETRY_DAG_IMPORT_OK")
PY
~~~

Kết quả kỳ vọng là RETRY_DAG_IMPORT_OK. Đây là kiểm tra cấu trúc/config, chưa có tác động nghiệp vụ nào được tạo. Không gọi các hàm task trực tiếp ở mức module để “thử nhanh” trong lúc import.

### Khởi động scheduler ở terminal A

Trong shell đã chuẩn bị môi trường:

~~~bash
airflow scheduler
~~~

Giữ terminal này chạy. Không cần webserver cho các bước CLI của bài. Nếu muốn xem UI thì phải chuẩn bị dịch vụ và tài khoản lab riêng theo môi trường; đó không phải điều kiện của các phép kiểm tra dưới đây.

### Terminal B: dùng đúng môi trường

Mở một terminal khác, chuyển vào cùng thư mục lab rồi đặt lại môi trường:

~~~bash
source .venv-airflow/bin/activate

export RETRY_LAB_ROOT="$PWD"
export AIRFLOW_HOME="$PWD/.airflow-retry-lab"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__EXECUTOR=SequentialExecutor

airflow dags list-import-errors
airflow dags list
airflow dags unpause lab_retry_effects
~~~

Chờ scheduler nạp được DAG trước khi trigger. Nếu vẫn không có DAG hoặc có import error, sửa nguyên nhân trước khi thử các ca. Không liên tục clear task khi vấn đề là scheduler chưa đọc file.

Theo CLI Airflow 2.10.5, một DAG còn paused có thể nhận run queued nhưng task không chạy. Lệnh trigger tạo run, không đợi run hoàn thành. [CLI trigger Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/cli-and-env-variables-ref.html#trigger).

## 8. Ca nền và retry trước tác động

Các lệnh dưới dùng case_id mới để ledger chưa có entry. Chạy từng ca tới trạng thái cuối rồi mới chuyển ca tiếp theo, giúp tách dữ liệu và thời gian quan sát.

### Ca S — không gây lỗi

~~~bash
airflow dags trigger lab_retry_effects --run-id manual__success_01 --conf '{"case_id":"success_01","mode":"success"}'
~~~

Kỳ vọng mỗi task một lần thực thi, một ledger entry, tổng của case bằng 100.

Xem trạng thái:

~~~bash
airflow tasks states-for-dag-run lab_retry_effects manual__success_01
~~~

Nếu còn queued/running, đó là trạng thái tại lần quan sát, không phải kết quả cuối. Lệnh states-for-dag-run cho biết các task instance của run; dùng lịch sử/log sự kiện để xem các lần thử, không chỉ trạng thái cuối.

### Ca P — retry cố định ở prepare

~~~bash
airflow dags trigger lab_retry_effects --run-id manual__prepare_01 --conf '{"case_id":"prepare_01","mode":"prepare_flaky"}'
~~~

Lần đầu prepare_request chủ động lỗi trước khi trả request. Nó có một retry với delay cố định năm giây. Sau khi thành công, apply chỉ cộng một lần.

Kỳ vọng theo ca mới, không có can thiệp thủ công:

| Task | Số lần thực thi |
|---|---:|
| prepare_request | 2 |
| apply_adjustment | 1 |
| verify_effect | 1 |

Khoảng từ lỗi prepare tới lần bắt đầu tiếp theo có thể lớn hơn năm giây do scheduler/worker. Không xem đó là lỗi cấu hình chỉ vì chưa đúng năm giây trên đồng hồ.

### Ca B — hai lần lỗi trước commit, dùng backoff

~~~bash
airflow dags trigger lab_retry_effects --run-id manual__before_01 --conf '{"case_id":"before_01","mode":"transient_before"}'
~~~

apply_adjustment cố ý lỗi ở hai lần thực thi đầu. Cả hai lần đều đã probe thấy chưa commit nhưng chưa gọi _apply_once. Lần thứ ba mới tạo tác động.

| Lần apply | Quan sát nghiệp vụ | Trạng thái mong đợi tiếp theo |
|---:|---|---|
| 1 | Chưa có ledger entry, tổng chưa tăng | up_for_retry nếu chưa hết điều kiện |
| 2 | Vẫn chưa có ledger entry | up_for_retry |
| 3 | Commit một entry và cộng 100 | success, rồi verify chạy |

Kết quả cuối là ledger count=1, tổng=100, không phải tổng 300. Lưu mốc retry_scheduled và task_start để kiểm tra backoff; không đo bằng thời gian chạy một lệnh trigger.

Nếu dùng lại before_01 đã có commit, task sẽ bỏ qua tác động ngay và không đi qua các điểm gây lỗi. Khi đó bạn đang thử replay yêu cầu đã hoàn tất, không còn là ca “ba lần apply” ban đầu.

## 9. Ca mất xác nhận sau commit

~~~bash
airflow dags trigger lab_retry_effects --run-id manual__ack_01 --conf '{"case_id":"ack_01","mode":"lost_ack"}'
~~~

Lần đầu apply đã commit, ghi event effect_checked với newly_committed=true, rồi ném AirflowException mô phỏng mất phản hồi.

Trong lúc task up_for_retry, dữ liệu nghiệp vụ đã có:

~~~text
applied: một entry cho sales_daily:2024-01-10:ack_01
totals[ack_01] = 100
~~~

Lần sau:

~~~text
probe -> already_committed=true
      -> reused_committed_effect
      -> trả request
      -> verify xác nhận một entry và tổng 100
~~~

Không cần xóa entry đã commit rồi “làm sạch để retry”. Việc xóa dấu trong ledger nhưng giữ tổng cũ có thể làm lần sau cộng thêm 100.

Đây là phép mô phỏng một trạng thái mơ hồ đối với bên gửi. Trong lab, không cần chờ người xác nhận trước khi retry vì task đã có một đường xác minh đủ mạnh trong cùng database. Với một API bên ngoài không hỗ trợ kiểm tra trạng thái hoặc idempotency key, cùng cách retry không mặc nhiên an toàn.

## 10. Ca timeout trước và sau commit

### Ca T1 — ngủ sau khi tác động đã hoàn tất

~~~bash
airflow dags trigger lab_retry_effects --run-id manual__timeout_after_01 --conf '{"case_id":"timeout_after_01","mode":"timeout_after_commit"}'
~~~

Lần đầu apply commit xong rồi sleep 30 giây. execution_timeout của task là 10 giây, nên trong môi trường Linux lab hoạt động như thiết kế, lần đó bị AirflowTaskTimeout trước khi sleep hoàn tất.

Lần retry probe thấy ledger có entry và trả kết quả đã commit ngay, không ngủ tiếp. Kỳ vọng apply có hai lần thực thi; tổng cuối vẫn 100.

Task timeout không có nghĩa transaction đã rollback: transaction đã commit **trước** điểm ngủ. Đây là lý do phải đọc trạng thái tác động trước lần thực thi lại.

### Ca T2 — luôn ngủ trước tác động

~~~bash
airflow dags trigger lab_retry_effects --run-id manual__timeout_before_01 --conf '{"case_id":"timeout_before_01","mode":"always_timeout_before"}'
~~~

Cả ba lần apply đều sleep trước khi gọi _apply_once và bị timeout. Với case mới chưa có entry, kết quả cuối:

~~~text
apply_adjustment = failed sau khi dùng hết hai retry
verify_effect chưa được thực thi do upstream không đạt
ledger entry cho case = 0
tổng tác động cho case = 0
~~~

Thời gian runtime có thể không hiển thị chính xác 10.000 giây do cách đo, xử lý signal và overhead. Điều cần kiểm tra là loại timeout, vị trí trước/sau commit và các tác động còn lại.

Nếu máy quá chậm làm những thao tác bình thường cũng vượt 10 giây, phải xem log để phân biệt timeout ngoài dự kiến với fault injection. Chỉ tăng ngưỡng lab đồng thời giữ thời gian sleep lớn hơn ngưỡng nếu đang điều chỉnh một ca thử có chủ đích; không tăng timeout để che lỗi logic.

## 11. Lỗi vĩnh viễn và xung đột khóa

### Ca F — lỗi xác định trước ghi

~~~bash
airflow dags trigger lab_retry_effects --run-id manual__permanent_01 --conf '{"case_id":"permanent_01","mode":"permanent"}'
~~~

Với case mới, prepare thành công; apply probe chưa có entry rồi ném AirflowFailException. Kỳ vọng chỉ một lần apply, không tự dùng hai retry còn cấu hình, không có tác động nghiệp vụ.

Tăng retries lên nhiều hơn không làm loại lỗi này biến mất. Cần sửa đầu vào hoặc hợp đồng trước khi tạo một yêu cầu hợp lệ khác.

### Ca C — gọi cùng khóa nhưng đổi số tiền

Trước hết hoàn tất ca ack_01 ở phần 9. Sau đó tạo run mới với cùng case_id, partition nhưng amount khác:

~~~bash
airflow dags trigger lab_retry_effects --run-id manual__conflict_ack_01 --conf '{"case_id":"ack_01","mode":"success","amount_minor":200}'
~~~

Key vẫn là sales_daily:2024-01-10:ack_01, nhưng fingerprint đã đổi. _probe phải báo REQUEST_KEY_PAYLOAD_CONFLICT trước khi cộng; tổng cũ 100 và entry cũ giữ nguyên.

Không đổi idempotency key chỉ để “retry cho qua” một xung đột nội dung. Nếu nghiệp vụ thật yêu cầu điều chỉnh thêm 100 hoặc thay thế giá trị, đó là một yêu cầu mới có quy tắc và định danh được quản lý, không phải bản sao của yêu cầu trước.

Mỗi case trong lab chỉ đại diện một yêu cầu nghiệp vụ. Không tái sử dụng case_id cho một ngày khác rồi trộn các tác động trong cùng totals của ca; tạo case mới cho phép thử độc lập.

## 12. Kiểm tra tác dụng phụ trước một lần gọi lại

Trong ca lost_ack hoặc timeout_after_commit, có thể quan sát lúc task đang up_for_retry. Dùng ledger theo đúng case, không nhìn tổng tất cả ca rồi suy luận.

Chọn ca cần xem:

~~~bash
export RETRY_LAB_CASE="ack_01"
~~~

Đọc cả hai bảng trong cùng snapshot đọc:

~~~bash
python - <<'PY'
import os
import sqlite3
from pathlib import Path

case_id = os.environ["RETRY_LAB_CASE"]
path = (
    Path(os.environ["RETRY_LAB_ROOT"])
    / "lab_state"
    / "effects.sqlite"
).resolve()

connection = sqlite3.connect(
    path.as_uri() + "?mode=ro",
    uri=True,
    isolation_level=None,
)
try:
    connection.execute("BEGIN")
    entries = connection.execute(
        """
        SELECT request_key, payload_hash, partition_date,
               amount_minor, committed_at
        FROM applied
        WHERE case_id = ?
        ORDER BY request_key
        """,
        (case_id,),
    ).fetchall()
    total = connection.execute(
        "SELECT total_minor FROM totals WHERE case_id = ?",
        (case_id,),
    ).fetchone()
    connection.execute("COMMIT")
finally:
    connection.close()

print("CASE", case_id)
print("LEDGER", entries)
print("TOTAL", total)
PY
~~~

mode=ro tránh tạo một database rỗng chỉ vì sai đường dẫn. Nếu file chưa tồn tại hoặc không đọc được, đó là trạng thái chưa quan sát được dữ liệu, không phải bằng chứng tổng bằng 0.

Sau mỗi ca đã kết thúc, tự đối chiếu:

| Mode, với case mới | Lần prepare | Lần apply | Ledger entry cuối | Tổng cuối | verify |
|---|---:|---:|---:|---:|---|
| success | 1 | 1 | 1 | 100 | success |
| prepare_flaky | 2 | 1 | 1 | 100 | success |
| transient_before | 1 | 3 | 1 | 100 | success |
| lost_ack | 1 | 2 | 1 | 100 | success |
| timeout_after_commit | 1 | 2 | 1 | 100 | success |
| always_timeout_before | 1 | 3 | 0 | 0 | Không thực thi |
| permanent | 1 | 1 | 0 | 0 | Không thực thi |

Các số lần là kỳ vọng dưới điều kiện chỉ có fault injection của bài, không có lỗi hạ tầng phụ hoặc clear thủ công. Với ca conflict, có một lần apply bị từ chối; dữ liệu còn là entry/tổng 100 của ca trước.

### Tập câu hỏi trước khi thực thi lại

1. Đây là cùng yêu cầu cũ hay một lần tái tính/điều chỉnh mới?
2. Khóa và fingerprint có giữ nguyên theo hợp đồng không?
3. Ledger/output có bằng chứng commit cho đúng khóa chưa?
4. Nếu đã commit, có thể trả hoặc xác nhận lại kết quả cũ không?
5. Nếu chưa có, phép đọc có thật sự thành công và giao thức ghi có nguyên tử không?
6. Nếu trạng thái chưa rõ, có cần tra API/job/commit phía đích trước khi quyết định không?
7. Có writer cũ hoặc job từ xa vẫn có thể tiếp tục ghi không?

Trong lab, các câu 2–5 được thực hiện bởi code trước mỗi lần tác động. “Kiểm tra trước khi thử lại” không nhất thiết là quy trình thủ công; nó có thể là một giao thức tự động đủ bằng chứng như ở đây.

Không sửa trực tiếp Airflow metadata hoặc xóa ledger để làm trạng thái “khớp màu”. Trạng thái task và tác động dữ liệu là hai sự thật cần được đối chiếu, không ép một phía bằng cách làm mất bằng chứng phía kia.

## 13. Đọc thời gian backoff từ lịch sử

Chọn run của ca transient_before:

~~~bash
export RETRY_LAB_RUN="manual__before_01"

airflow tasks states-for-dag-run lab_retry_effects "$RETRY_LAB_RUN"
~~~

Đọc các event của đúng run:

~~~bash
python - <<'PY'
import hashlib
import json
import os
from pathlib import Path

run_id = os.environ["RETRY_LAB_RUN"]
token = hashlib.sha256(run_id.encode("utf-8")).hexdigest()[:20]
folder = (
    Path(os.environ["RETRY_LAB_ROOT"])
    / "lab_state"
    / "events"
    / token
)

if not folder.is_dir():
    raise SystemExit("NO_EVENTS_FOR_RUN")

events = [
    json.loads(path.read_text(encoding="utf-8"))
    for path in folder.glob("*.json")
]
events.sort(key=lambda item: item["observed_at"])

for item in events:
    if item["task_id"] != "apply_adjustment":
        continue
    print(
        item["observed_at"],
        item["phase"],
        "try_observed=", item["try_number_observed"],
        "failed_end=", item.get("failed_execution_end"),
        "eligible=", item.get("next_retry_at"),
        "already_committed=", item.get("already_committed"),
        "newly_committed=", item.get("newly_committed"),
    )
PY
~~~

Kỳ vọng có ba event task_start của apply và hai event retry_scheduled cho ca B, cùng các probe chưa commit trước khi lần thứ ba tạo effect.

Để đo mỗi khoảng, nối đúng một lần lỗi với lần bắt đầu kế tiếp bằng run/task và lịch sử lần thử:

~~~text
policy_delay       = next_retry_at − failed_execution_end
observed_gap       = next_attempt_start − failed_execution_end
extra_wait         = next_attempt_start − next_retry_at
~~~

policy_delay là khoảng do chính sách tính. observed_gap còn có thời gian chờ scheduler/tài nguyên. extra_wait không nên âm đáng kể trong quan sát bình thường; nếu thấy âm, kiểm tra ghép lần thử, đồng hồ và dữ liệu callback trước khi kết luận Airflow vi phạm backoff.

try_number_observed được ghi theo object tại thời điểm quan sát; nó có thể được diễn giải khác giữa lúc running và sau chuyển trạng thái trong API. Không coi số từ callback một mình là định danh toàn cục của lần thử. Dùng timeline và log thực thi để ghép đúng.

Với ca prepare_flaky, delay cố định cần tương ứng năm giây theo chính sách. Với apply có backoff, so mốc next_retry_at của chính phiên bản thay vì buộc dãy 10,20. max_retry_delay=30 giới hạn delay tính được, không giới hạn observed_gap.

Nếu callback thiếu hoặc thất bại, dùng log và metadata lịch sử để điều tra; không tự điền các mốc còn thiếu. Lỗi ghi quan sát phải được phân biệt với việc effect đã commit hay chưa.

### Giữ bằng chứng của mọi lần thử

Ghi riêng:

| Loại bằng chứng | Vai trò |
|---|---|
| Task log theo attempt | Loại lỗi, stack trace và thời điểm chạy |
| Event retry_scheduled | Mốc đủ điều kiện retry quan sát được |
| Event probe/effect_checked | Quyết định trước ghi và kết quả transaction |
| applied/totals | Tác động nghiệp vụ thực sự đã commit |
| Trạng thái run/task | Điều phối đã hoàn tất hay đang chờ |

Một task cuối success không xóa hai lần lỗi trước đó. Một run cuối failed cũng không chứng minh tổng bằng 0; ca commit rồi mất phản hồi là phản ví dụ.

Khi dừng lab, chờ các ca đang hoạt động kết thúc rồi dùng Ctrl+C ở terminal scheduler. Không cần xóa metadata hoặc ledger để hoàn tất bài; các dữ liệu đó chính là bằng chứng để tự đối chiếu.

## 14. Chính sách phù hợp cho pipeline thật

Các con số ngắn của lab chỉ để quan sát. Khi thiết kế task thực tế, chọn retry/backoff/timeout theo lỗi, chi phí và khả năng xác nhận tác động.

| Task điển hình | Cơ sở để chọn retry | Điều cần kiểm tra trước gọi lại |
|---|---|---|
| Đọc snapshot nguồn | Lỗi kết nối tạm thời, snapshot còn tồn tại | Cùng snapshot và phạm vi dữ liệu |
| Tính Spark/dbt | Lỗi hạ tầng có thể phục hồi | Job cũ còn chạy không, input/code có giữ nguyên không |
| Ghi phân vùng | Có thể xác nhận commit hoặc ghi lặp an toàn | Phiên bản nào đã được ghi, có candidate dở không |
| Công bố manifest/con trỏ | Có điều kiện commit theo version | Writer khác đã công bố bản mới hơn chưa |
| Gửi thông báo nghiệp vụ | API có khóa idempotency hoặc sổ gửi phù hợp | Thông báo đã được chấp nhận chưa |
| Kiểm tra dữ liệu sai xác định | Retry không tự sửa input bất biến | Cần sửa dữ liệu/quy tắc rồi tạo yêu cầu mới |

Airflow khuyến nghị task chạy lại cho cùng kết quả và đọc/ghi phân vùng cụ thể, tránh đầu vào “latest” tự đổi giữa các lần thử. [Thiết kế task có thể chạy lại](https://airflow.apache.org/docs/apache-airflow/2.10.5/best-practices.html#creating-a-task).

### Không cộng các lớp retry mà không biết ngân sách

Giả sử task có tối đa ba lần thực thi, thư viện HTTP bên trong có tối đa ba lần gọi cho mỗi lần thực thi. Trong trường hợp mọi lần đều đi tới bước đó và đều dùng hết số lần, có thể có chín lần gọi HTTP cho cùng yêu cầu.

Cần thống nhất:

- Lớp nào xử lý lỗi kết nối rất ngắn, lớp nào thử lại cả bước.
- Timeout cho mỗi call, mỗi lần thực thi và hạn sản phẩm.
- Tổng số lần tác động có thể xảy ra với cùng khóa.
- Phản ứng khi dịch vụ báo quá tải hoặc yêu cầu chờ.
- Cách dừng khi lỗi vĩnh viễn hoặc ngân sách đã hết.

Backoff giảm tần suất gây tải lên hệ đang lỗi; nó không sửa SQL sai và không bảo vệ tác động không có định danh. Giới hạn retry cũng không tự là circuit breaker cho mọi task/cả hệ thống.

### Timeout ở nhiều lớp phải được phối hợp

Một chuỗi có thể gồm:

~~~text
task Airflow
    -> subprocess hoặc client
        -> job trên engine
            -> truy vấn hoặc transaction ở kho đích
~~~

execution_timeout không mặc nhiên cung cấp cùng một cơ chế hủy xuyên suốt chuỗi này. Cần lưu external job/query ID, cấu hình timeout client/server phù hợp, gọi hủy nếu công cụ hỗ trợ và kiểm tra tác động còn đang diễn ra.

Không để task mới ghi cùng phân vùng trong khi job cũ sau timeout vẫn có thể commit. Cần quyền ghi theo request/version, điều kiện commit hoặc cơ chế phối hợp phù hợp nền tảng.

Task execution_timeout không bao gồm toàn bộ thời gian kỳ dữ liệu chờ đến lúc chạy. Nếu sản phẩm cần công bố trong một giờ, phải theo dõi cả chờ nguồn, scheduler, hàng đợi, runtime và retry. Bảo đảm mỗi lần thử không quá mười phút chưa bảo đảm sản phẩm kịp một giờ.

### Sổ ledger không tự giải quyết mọi hệ thống

Lab dùng một database local để ledger và tổng cùng commit. Không suy rộng thành transaction nguyên tử giữa database và một API email/thanh toán hoặc object storage độc lập.

Nếu effect và sổ nhận diện nằm ở hai hệ thống, phải có giao thức kết nối phù hợp: idempotency key do đích hỗ trợ, cơ chế outbox/commit được thiết kế hoặc quy trình đối soát xử lý trạng thái mơ hồ. Không chỉ ghi một flag trong Airflow metadata rồi giả định tác động bên ngoài an toàn.

Khóa chống lặp còn cần thời hạn lưu đủ cho phạm vi phát lại đã cam kết. Xóa ledger quá sớm có thể làm một yêu cầu cũ được nhận lại như mới. Cùng khóa khác payload phải được phát hiện cả sau phục hồi, không chỉ ở bộ nhớ của worker.

Nếu ledger và totals bị sửa thủ công trái giao thức, verify sẽ có thể phát hiện mismatch. Bước apply không nên tự cộng lại để “chữa” một dấu đã commit mà tổng bị mất; cần điều tra và quy trình sửa dữ liệu dựa trên bằng chứng.

## 15. Checklist bằng chứng của lab

Một ca đạt không chỉ có run success. Cần ghi lại:

| Mục kiểm tra | Bằng chứng |
|---|---|
| Import | Đúng ba task và các thuộc tính retry/timeout theo bảng |
| Điều phối thật | Scheduler xử lý manual run, không chỉ gọi hàm Python |
| Backoff | Mốc lỗi, next_retry_at và lần bắt đầu kế tiếp |
| Timeout | Lỗi AirflowTaskTimeout ở điểm sleep được chọn |
| Trước gọi lại | Event probe và ledger cho đúng request key |
| Payload | Cùng khóa giữ fingerprint hoặc bị từ chối khi đổi |
| Commit | Ledger và total phản ánh cùng một tác động |
| Kết quả | Một entry/tổng 100 cho ca thành công, không tăng theo số lần thử |
| Ca lỗi | Lỗi vĩnh viễn không retry; hết retry không chạy verify |
| Replay | Gọi lại yêu cầu đã hoàn tất vẫn một entry và tổng 100 |

Với các ca thành công, có thể chạy một run mới cùng case_id và payload nhưng mode=success để kiểm tra replay qua một run khác. Dùng run_id mới để tạo run mới; giữ request key nghiệp vụ ổn định. Kỳ vọng apply probe thấy đã commit và không tăng tổng.

Điều này cũng cho thấy run_id hoặc attempt_id không nên tự thay thế khóa nghiệp vụ: nếu mỗi run mới đều tạo khóa mới cho cùng yêu cầu, cơ chế chống lặp sẽ không nhận ra bản sao.

SQLite/SequentialExecutor và max_active_runs=1 làm môi trường lab dễ quan sát. Chúng chưa kiểm chứng executor phân tán, filesystem mạng, writer ngoài DAG hay một hệ đích có giao thức khác. Trước khi áp dụng, kiểm tra đúng adapter/engine và các điểm hỏng của nền tảng đã chọn.

## 16. Chẩn đoán lỗi khi thực hành

| Biểu hiện | Cần kiểm tra |
|---|---|
| Run queued mãi | Scheduler đang chạy, DAG đã unpause, cùng metadata DB, giới hạn active run |
| Không thấy event | RETRY_LAB_ROOT của worker và terminal đọc có giống nhau, task đã bắt đầu chưa |
| Ca transient chỉ chạy một lần | Case ID đã có ledger entry từ trước, hoặc mode chưa đúng |
| Retry chưa bắt đầu sau mười giây | next_retry_at thực tế và hàng đợi, không chỉ retry_delay |
| Callback không ghi mốc | Log callback/scheduler và quyền thư mục; không suy ra effect chưa xảy ra |
| Timeout không xuất hiện như kỳ vọng | execution_timeout thực tế, runtime Linux và vị trí fault; có đang dùng một đường chạy khác không |
| Tổng thành 200 | Khóa có bị đổi, ledger có bị xóa hoặc effect đã được ghi ngoài transaction không |
| Task failed nhưng tổng 100 | Có thể đã commit trước lỗi; đọc ledger và log trước khi gọi lại |
| Task success nhưng verify lỗi | Tính nhất quán ledger/totals hoặc phạm vi case đã bị thay đổi |
| Database không đọc được | Sai đường dẫn hoặc quyền/khóa; không diễn giải lỗi đọc thành trạng thái rỗng |

Không đánh dấu task success để vượt một verify lỗi. Cần giải thích dữ liệu đang có và sửa nguyên nhân, rồi mới xác minh lại đúng phạm vi.

## 17. Bài tập tự đối chiếu

Mỗi câu là một tình huống độc lập:

1. apply có retries=2 và cả ba lần đều timeout trước commit. Có bao nhiêu lần thực thi tự động và tổng cuối kỳ vọng là bao nhiêu?
2. apply commit xong rồi timeout. Tại sao lần thử sau không cộng thêm 100 trong thiết kế này?
3. next_retry_at cách end lần lỗi 22 giây, nhưng lần sau bắt đầu sau 40 giây. max_retry_delay=30 có bị vi phạm không?
4. Cùng request_key có amount mới. Tăng retries có giải quyết được xung đột không?
5. Nếu _probe gặp lỗi đọc database, có nên trả False để task cứ thử ghi không?
6. Hai lời gọi cùng thấy chưa có ledger entry trước khi mở transaction. Thành phần nào của thiết kế còn bảo vệ được tác động?
7. Task failed sau commit nhưng verify chưa được mở. Có thể kết luận tổng bằng 0 không?
8. Có nên đặt UUID lần thử vào request key nghiệp vụ để dễ phân biệt log không?
9. Khi retry của thư viện và task cùng là ba lần tối đa, vì sao có thể có chín lời gọi?
10. Kết quả đúng ở lab SQLite có chứng minh email gửi kèm cũng chỉ được gửi một lần không?

### Tự đối chiếu

1. Ba lần thực thi; ledger không có entry cho case mới và tổng tác động là 0. verify không thực thi vì upstream thất bại.
2. _probe thấy ledger khớp fingerprint và trả yêu cầu đã hoàn tất; không đi vào nhánh cộng. _apply_once cũng có kiểm tra nguyên tử cho trường hợp cạnh tranh.
3. Chưa có bằng chứng vi phạm. Delay chính sách là 22 giây, còn khoảng 40 gồm chờ scheduler/tài nguyên. max_retry_delay không chặn toàn observed_gap.
4. Không. Đây là lỗi hợp đồng cùng khóa khác nội dung; phải phân giải yêu cầu, không lặp lại mù.
5. Không. Không biết trạng thái khác với chắc chắn chưa commit. Giữ lỗi, xác minh lại khi đọc được trước mọi lần tác động.
6. Re-check trong BEGIN IMMEDIATE cùng primary key, cập nhật tổng và ledger trong một transaction. Probe ban đầu chỉ giúp quyết định và quan sát sớm.
7. Không. Ca lost_ack và timeout_after_commit có tổng 100 trong lúc task lỗi hoặc chờ retry.
8. Không. Dùng UUID/attempt trong metadata vận hành; khóa nghiệp vụ phải ổn định cho cùng yêu cầu.
9. Mỗi một trong ba lần thực thi task có thể dùng cả ba lần gọi nội bộ, nếu lỗi đi tới và dùng hết cả hai lớp.
10. Không. Email là một effect ở hệ khác; cần giao thức riêng để liên kết hoặc chống gửi lặp.

Retry chỉ đáng tin khi lần gọi lại có thể xác minh tác động đã xảy ra và giữ cùng yêu cầu nghiệp vụ. Backoff và timeout quản lý nhịp/thời gian thực thi; ledger, khóa ổn định và giao thức commit mới quyết định việc thử lại có làm dữ liệu tăng thêm hay không.
