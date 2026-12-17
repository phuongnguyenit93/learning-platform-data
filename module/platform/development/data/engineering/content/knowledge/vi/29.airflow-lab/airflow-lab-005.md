# Gửi job Spark từ Airflow rồi theo dõi job ID, trạng thái hoàn tất và xử lý job còn chạy khi task lỗi

## 1. Mục tiêu: task Airflow và job Spark có hai vòng đời

Một task Airflow có thể lỗi trong khi ứng dụng Spark đã được gửi thành công và vẫn đang dùng tài nguyên. Nếu retry task bằng cách gửi lại ngay, hệ thống có thể chạy hai ứng dụng cho cùng ý định và tạo tác động đầu ra trùng.

Bài thực hành dùng Airflow gọi **Apache Livy batch REST API** để gửi một chương trình PySpark. Livy quản lý vòng đời batch; Airflow theo dõi ID và kiểm tra kết quả. Cách này cho phép nhìn rõ ranh giới gửi, nhận ID, lưu ID và chờ hoàn tất.

Người học sẽ thực hành bốn tình huống độc lập:

| Tình huống | Điều cần chứng minh |
|---|---|
| Chạy bình thường | Gửi một batch, theo dõi đến success, đọc đúng kết quả |
| Observer lỗi một lần | Task retry nhưng dùng lại batch ID cũ |
| Chương trình Spark thất bại | Trạng thái terminal lỗi làm task thất bại, không tự coi là thành công |
| Cần dừng hoặc đối soát | Xác định job còn chạy và xử lý theo quyền sở hữu |

Sau bài, người học phải trả lời được: **job nào đang chạy, task nào sở hữu nó, có được phép gửi thêm job hay không và ai chịu trách nhiệm khi việc theo dõi dừng?**

Mã là nội dung để người học tự triển khai trong lab. Tài liệu không khẳng định đã chạy Airflow, Livy hoặc Spark trong môi trường cụ thể.

## 2. Những ID khác nhau cần lưu

| Định danh | Phạm vi | Vai trò |
|---|---|---|
| DAG ID, run ID, task ID | Airflow | Tìm run/task/attempt điều phối |
| Request key | Hợp đồng của lab | Nhận diện một ý định submit trong cùng task instance |
| Livy batch ID | Livy endpoint cụ thể | Đọc trạng thái, log, gửi yêu cầu hủy batch |
| Spark application ID | Cluster manager/Spark | Tra cứu ứng dụng và tài nguyên thực |
| Spark job/stage/task ID | Bên trong một application | Điều tra phép tính, stage hoặc tác vụ Spark |

Trong giao tiếp hằng ngày có thể gọi chung “job ID”, nhưng khi thao tác API phải chỉ rõ loại ID. `DELETE /batches/12` cần Livy batch ID 12, không phải một Spark stage ID hoặc application ID.

Livy trả batch ID và thông tin batch có thể chứa `appId`. App ID có thể chưa có ngay trong phản hồi đầu khi ứng dụng còn khởi động; cần cập nhật trong lúc quan sát. Các API đọc trạng thái, log và hủy đều theo batch ID. [Tài liệu Livy batch REST API](https://livy.apache.org/docs/latest/rest-api.html).

Không lưu mỗi số 12 rồi bỏ quên endpoint. Một Livy server khác hoặc một vòng đời server khác có thể có cùng số ID. Hồ sơ cần endpoint/connection ID, thời điểm, request key và application ID khi có.

Request key của lab gồm định danh run/task và request được chuẩn hóa. Nó chống việc retry cùng task gửi lại trong phạm vi đã lưu checkpoint; **không** là khóa dedup toàn doanh nghiệp giữa hai DagRun khác nhau.

## 3. Chốt kiến trúc và điều kiện môi trường

Lab chọn:

| Thành phần | Mốc/cấu hình |
|---|---|
| Airflow | 3.4.1 |
| Livy provider | API cơ bản của `apache-airflow-providers-apache-livy` 4.6.2 |
| Spark | PySpark 3.5.x trên backend đã được môi trường Livy xác nhận tương thích |
| Giao thức submit | Livy `POST /batches` |
| Cách chờ trong DAG mẫu | Polling đồng bộ có checkpoint |
| Kho checkpoint | Airflow task state store |
| Output/audit lab | Filesystem dùng chung, có replace semantics phù hợp |
| Lịch DAG | Manual, partition được truyền tường minh |

Phải chốt bộ Livy server, Spark, Hadoop/cluster manager và Python đã tương thích trong môi trường lab. Bảng không tuyên bố mọi Livy binary đều chạy được với mọi Spark 3.5.x. Nếu chưa có backend submit hoạt động, cần hoàn tất phần hạ tầng trước khi đánh giá retry của Airflow.

Airflow worker phải:

- Truy cập được endpoint Livy theo Connection cấu hình.
- Có provider và quyền đọc/ghi task state store.
- Đọc/ghi được thư mục audit và kết quả dùng chung.
- Có mã DAG cùng dependency cần thiết.

Livy và Spark driver phải:

- Đọc được file chương trình PySpark.
- Nhìn thấy cùng thư mục output được truyền trong args.
- Có quyền thực thi, ghi kết quả và truy cập cluster.
- Giữ lịch sử trạng thái/log đủ lâu cho quá trình retry và đối soát.

Một file tồn tại trên Airflow worker không tự xuất hiện trên Livy server hoặc driver. Với YARN/Kubernetes, cần image, distributed filesystem hoặc artifact URI phù hợp. Tài liệu Spark mô tả vị trí driver khác nhau giữa deploy mode và các yêu cầu phân phối ứng dụng. [Tài liệu Spark 3.5.7 về submit ứng dụng](https://spark.apache.org/docs/3.5.7/submitting-applications.html).

Lab không cài cluster, không thay cấu hình scheduler chung và không dùng endpoint sản xuất để thử hủy job.

## 4. Kết nối và các đường dẫn của lab

Tạo Connection `livy_lab` bằng cơ chế quản lý Connection/secret của môi trường:

| Field | Giá trị ví dụ |
|---|---|
| Connection ID | `livy_lab` |
| Connection type | Apache Livy |
| Host | `http://livy.lab.internal` hoặc endpoint HTTPS phù hợp |
| Port | Port Livy thực tế, ví dụ 8998 |
| Login/Password | Chỉ điền khi cơ chế xác thực của lab yêu cầu |
| Extra | Header hoặc cấu hình theo hợp đồng endpoint |

Provider dùng Connection HTTP bên dưới. Scheme, port và xác thực phải khớp endpoint thực tế; không đưa credential vào mã DAG hoặc log. [Tài liệu Livy Connection của Airflow](https://airflow.apache.org/docs/apache-airflow-providers-apache-livy/stable/connections.html).

Đặt cho worker:

```text
AIRFLOW_SPARK_LAB_ROOT=/mnt/spark-lab
AIRFLOW_SPARK_LAB_APP=/mnt/spark-lab/apps/order_total_v1.py
```

Ý nghĩa:

- Root là filesystem chung, không phải object-storage URI.
- APP là đường dẫn file chương trình nhìn từ môi trường Livy submit; DAG không tự upload file.
- Driver và worker phải nhìn cùng root dữ liệu, không chỉ cùng chuỗi đường dẫn.
- Đường dẫn ví dụ không phải tài nguyên được tạo sẵn trên máy người học.

Tạo một pool `livy_lab_jobs` có 1 slot để giới hạn lab. Polling đồng bộ giữ worker và pool trong lúc task đang chạy. Khi task lỗi và chờ retry, pool task có thể được trả dù remote job vẫn chạy; vì vậy đây **không phải** quota đáng tin cậy cho số remote application sống qua mọi lỗi.

Lab chỉ chạy một DagRun tại một thời điểm và yêu cầu đối soát job cũ trước khi thử trường hợp mới. Muốn quản lý nhiều job ngoài thực tế cần registry/quota theo trạng thái remote, không chỉ số task running.

## 5. Fixture, output contract và các ca thực hành

Fixture độc lập của bài:

| Event | Event time UTC | Amount |
|---|---|---:|
| E0 | 2025-04-30 23:59:59 | 5 |
| E1 | 2025-05-01 00:00:00 | 10 |
| E2 | 2025-05-01 12:00:00 | 20 |
| E3 | 2025-05-02 00:00:00 | 30 |

Partition mục tiêu là `2025-05-01`, khoảng [01/05 00:00Z, 02/05 00:00Z). Kết quả đúng: E1/E2, 2 bản ghi, tổng 30. E0/E3 không thuộc khoảng.

Ba giá trị `case` trong DAG:

| Giá trị | Hành vi |
|---|---|
| `normal` | Spark tính và ghi kết quả |
| `observer_error` | Airflow cố ý lỗi một lần khi batch đang running; Spark tiếp tục |
| `spark_error` | Spark cố ý ném lỗi trước khi ghi kết quả |

Driver chờ 180 giây trong lab để có thời gian quan sát lỗi observer. Đây là độ trễ phục vụ thí nghiệm, không phải bước xử lý production cần giữ lại.

Mỗi DagRun tạo request key và vùng output riêng:

```text
/mnt/spark-lab/
  audit/<request_key>/latest.json
  results/<request_key>/result.json
```

Retry cùng task dùng lại key và ID đã lưu. Tạo DagRun mới là ý định submit mới của lab, có thể tạo application mới; không dùng nó như một cách “retry an toàn” khi job trước chưa được đối soát.

## 6. Chương trình PySpark hoàn chỉnh

Người học lưu file sau tại vị trí `AIRFLOW_SPARK_LAB_APP` mà Livy đọc được. Nếu dùng artifact URI khác, thay cấu hình và bảo đảm URI được backend hỗ trợ.

```python
from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
import json
import os
from pathlib import Path
import tempfile
import time

from pyspark.sql import SparkSession, functions as F


CODE_VERSION = "spark-order-total-v1"
SOURCE_ID = "orders-fixture-v1"


def write_complete_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n"
    fd, name = tempfile.mkstemp(prefix=".spark-lab-", dir=str(path.parent))
    temporary = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--partition", required=True)
    parser.add_argument("--request-key", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--hold-seconds", type=int, default=180)
    parser.add_argument("--fail-job", choices=["0", "1"], default="0")
    args = parser.parse_args()

    if args.partition != "2025-05-01":
        raise ValueError("Fixture supports only 2025-05-01")
    if not 0 <= args.hold_seconds <= 300:
        raise ValueError("Unexpected hold budget")
    output = Path(args.output)
    if not output.is_absolute():
        raise ValueError("Lab output must be an absolute filesystem path")

    start = datetime.fromisoformat(args.partition).replace(tzinfo=UTC)
    end = start + timedelta(days=1)
    spark = (
        SparkSession.builder
        .appName(f"airflow-lab-{args.request_key[:16]}")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    try:
        application_id = spark.sparkContext.applicationId
        print(json.dumps({
            "phase": "driver_started",
            "request_key": args.request_key,
            "spark_application_id": application_id,
        }, sort_keys=True), flush=True)

        # Observation window for this lab only.
        time.sleep(args.hold_seconds)
        if args.fail_job == "1":
            raise RuntimeError("LAB_SPARK_FAILURE_BEFORE_OUTPUT")

        source = spark.createDataFrame(
            [
                ("E0", "2025-04-30 23:59:59", 5),
                ("E1", "2025-05-01 00:00:00", 10),
                ("E2", "2025-05-01 12:00:00", 20),
                ("E3", "2025-05-02 00:00:00", 30),
            ],
            "event_id string, event_at_text string, amount long",
        ).withColumn("event_at", F.to_timestamp("event_at_text"))
        selected = source.where(
            (F.col("event_at") >= F.to_timestamp(F.lit(start.strftime("%Y-%m-%d %H:%M:%S"))))
            & (F.col("event_at") < F.to_timestamp(F.lit(end.strftime("%Y-%m-%d %H:%M:%S"))))
        )
        ids = [row["event_id"] for row in selected.select("event_id").orderBy("event_id").collect()]
        total = selected.agg(F.sum("amount").alias("total")).first()["total"]
        if ids != ["E1", "E2"] or total != 30:
            raise ValueError("Fixture result mismatch")

        result = {
            "request_key": args.request_key,
            "partition": args.partition,
            "code_version": CODE_VERSION,
            "source_id": SOURCE_ID,
            "spark_application_id": application_id,
            "event_ids": ids,
            "count": len(ids),
            "total": int(total),
        }
        write_complete_json(output, result)
        print(json.dumps({"phase": "output_written", **result}, sort_keys=True), flush=True)
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
```

Kết quả được ghi từ driver sau một phép tính Spark thật, không phải một mock server giả trả success. `collect()` chỉ lấy hai ID của fixture nhỏ; không áp dụng cách thu thập toàn bộ dữ liệu production về driver.

Filesystem commit trong ví dụ chỉ phù hợp lab đã nêu. Với bảng lakehouse/warehouse, dùng giao thức transaction hoặc output version của sink. App ID trong kết quả giúp đối chiếu ứng dụng nào thực sự tạo output.

## 7. Checkpoint phải tồn tại trước khi bắt đầu chờ

Lab dùng task state store để lưu ID ngay sau khi nhận, trước vòng polling. Store này gắn với task instance và tồn tại qua retry/worker crash; XCom chỉ được trả ở cuối task không thay thế điểm lưu sớm đó. [Tài liệu Airflow 3.4.1 về task state store](https://airflow.apache.org/docs/apache-airflow/3.4.1/core-concepts/task-state-store.html).

Có một khe lỗi quan trọng:

```text
Livy đã tạo batch
    -> phản hồi ID bị mất hoặc worker chết trước khi lưu ID
    -> Airflow chưa biết batch nào đã được tạo
```

Không thể giải khe này chỉ bằng việc gọi `store.set()` sau POST. Vì vậy DAG đánh dấu `SUBMIT_ATTEMPTED` **trước** POST. Nếu lần thử sau thấy marker nhưng không có batch ID, nó dừng với trạng thái cần đối soát, không tự gửi POST mới.

Thiết kế này ưu tiên tránh tạo job trùng khi kết quả submit mơ hồ. Nó có thể dừng ngay cả khi request chưa tới Livy, chẳng hạn worker chết ngay sau marker. Cần điều tra trước khi cho phép một ý định submit mới.

Lab không dùng `name` của application như khóa idempotency phía server. Tên hỗ trợ tìm kiếm và đối soát; không giả định Livy từ chối hai batch trùng tên.

## 8. DAG hoàn chỉnh: gửi một lần, đọc lại ID khi retry

Lưu nguyên khối sau thành `lab_spark_job_lifecycle_v1.py` trong nơi triển khai DAG. Mã sử dụng các phương thức Hook công khai như submit, đọc batch và hủy. [API LivyHook](https://airflow.apache.org/docs/apache-airflow-providers-apache-livy/stable/_api/airflow/providers/apache/livy/hooks/livy/index.html).

Operator tự viết để phơi bày checkpoint và khe lỗi phục vụ bài học. Nó không phải một khuyến nghị thay mọi operator chính thức bằng code riêng.

```python
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from functools import cached_property
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time

import pendulum

from airflow.exceptions import AirflowException, AirflowFailException
from airflow.providers.apache.livy.hooks.livy import LivyHook
from airflow.sdk import BaseOperator, DAG, task


CODE_VERSION = "spark-order-total-v1"
SOURCE_ID = "orders-fixture-v1"
CHECKPOINT_KEY = "spark_lab_checkpoint_v1"
TERMINAL_FAILURE = {"dead", "error", "killed"}
ACTIVE = {
    "not_started", "starting", "running",
    "idle", "busy", "shutting_down",
}


def json_bytes(value: dict) -> bytes:
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")


def write_audit(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".audit-", dir=str(path.parent))
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(json_bytes(value))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


class CheckpointedLivyLabOperator(BaseOperator):
    def __init__(
        self,
        *,
        livy_conn_id: str = "livy_lab",
        cancel_on_kill: bool = False,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.livy_conn_id = livy_conn_id
        self.cancel_on_kill = cancel_on_kill
        self._batch_id = None

    @cached_property
    def hook(self) -> LivyHook:
        return LivyHook(
            livy_conn_id=self.livy_conn_id,
            extra_options={"timeout": 10},
        )

    def build_request(self, context) -> dict:
        conf = context["dag_run"].conf or {}
        case = conf.get("case", "normal")
        partition = conf.get("partition", "2025-05-01")
        if case not in {"normal", "observer_error", "spark_error"}:
            raise AirflowFailException("Unsupported lab case")
        if partition != "2025-05-01":
            raise AirflowFailException("Fixture supports only 2025-05-01")

        root_value = os.environ.get("AIRFLOW_SPARK_LAB_ROOT")
        app_file = os.environ.get("AIRFLOW_SPARK_LAB_APP")
        if not root_value or not app_file:
            raise AirflowFailException("Configure lab root and application path")
        root = Path(root_value)
        if not root.is_absolute():
            raise AirflowFailException("Lab root must be absolute")
        root = root.resolve()

        identity = {
            "dag_id": context["dag"].dag_id,
            "run_id": context["run_id"],
            "task_id": self.task_id,
            "partition": partition,
            "case": case,
            "code_version": CODE_VERSION,
            "source_id": SOURCE_ID,
            "livy_conn_id": self.livy_conn_id,
            "application_file": app_file,
        }
        request_key = hashlib.sha256(json_bytes(identity)).hexdigest()
        return {
            **identity,
            "request_key": request_key,
            "job_name": f"airflow-lab-{request_key[:16]}",
            "output": str(root / "results" / request_key / "result.json"),
            "audit": str(root / "audit" / request_key / "latest.json"),
        }

    def save_checkpoint(self, context, record: dict) -> None:
        record["updated_at"] = datetime.now(UTC).isoformat()
        context["task_state_store"].set(
            CHECKPOINT_KEY,
            record,
            retention=timedelta(days=2),
        )
        # Independent lab audit. Task-state checkpoint is written first.
        write_audit(Path(record["request"]["audit"]), record)

    def execute(self, context):
        request = self.build_request(context)
        store = context["task_state_store"]
        record = store.get(CHECKPOINT_KEY, default=None)

        if record is None:
            record = {
                "request": request,
                "phase": "SUBMIT_ATTEMPTED",
                "batch_id": None,
                "spark_application_id": None,
                "deadline": (
                    datetime.now(UTC) + timedelta(minutes=15)
                ).isoformat(),
                "observer_error_injected": False,
                "last_remote_state": None,
            }
            # Guard the ambiguous-submit gap before calling POST.
            self.save_checkpoint(context, record)
            self.log.info(
                "SUBMIT_INTENT request=%s name=%s audit=%s",
                request["request_key"], request["job_name"], request["audit"],
            )
            try:
                batch_id = self.hook.post_batch(
                    file=request["application_file"],
                    name=request["job_name"],
                    args=[
                        "--partition", request["partition"],
                        "--request-key", request["request_key"],
                        "--output", request["output"],
                        "--hold-seconds", "180",
                        "--fail-job",
                        "1" if request["case"] == "spark_error" else "0",
                    ],
                    conf={
                        "spark.sql.session.timeZone": "UTC",
                        "spark.sql.shuffle.partitions": "2",
                    },
                )
                if isinstance(batch_id, bool) or not isinstance(batch_id, int):
                    raise ValueError("Expected a numeric Livy batch id")
            except Exception as error:
                raise AirflowFailException(
                    "SUBMIT_OUTCOME_UNKNOWN: reconcile Livy and cluster; "
                    "do not blindly submit again"
                ) from error

            record["batch_id"] = batch_id
            record["phase"] = "TRACKING"
            # Any later retry can now reattach to this exact ID.
            self._batch_id = batch_id
            self.save_checkpoint(context, record)
            self.log.info("SUBMITTED batch_id=%s", batch_id)
        else:
            if record["request"] != request:
                raise AirflowFailException(
                    "Request/config changed while checkpoint exists"
                )
            if record.get("batch_id") is None:
                raise AirflowFailException(
                    "SUBMIT_OUTCOME_UNKNOWN: checkpoint has no batch id"
                )
            self._batch_id = int(record["batch_id"])
            self.log.info(
                "REATTACH batch_id=%s last_state=%s",
                self._batch_id, record.get("last_remote_state"),
            )

        deadline = datetime.fromisoformat(record["deadline"])
        while True:
            if datetime.now(UTC) >= deadline:
                record["phase"] = "OBSERVER_DEADLINE_EXCEEDED"
                self.save_checkpoint(context, record)
                raise AirflowFailException(
                    f"Observer deadline exceeded; reconcile batch {self._batch_id}"
                )

            # GET failure propagates to bounded Airflow retry.
            # It never clears the saved batch id or performs another POST.
            info = self.hook.get_batch(self._batch_id)
            if int(info["id"]) != self._batch_id:
                raise AirflowFailException("Livy response ID mismatch")
            remote_state = str(info["state"])
            if info.get("appId"):
                record["spark_application_id"] = info["appId"]
            record["last_remote_state"] = remote_state
            record["phase"] = "TRACKING"
            self.save_checkpoint(context, record)
            self.log.info(
                "OBSERVED batch_id=%s app_id=%s state=%s",
                self._batch_id,
                record["spark_application_id"],
                remote_state,
            )

            if remote_state == "success":
                record["phase"] = "REMOTE_SUCCEEDED"
                self.save_checkpoint(context, record)
                return {
                    "request": request,
                    "batch_id": self._batch_id,
                    "spark_application_id": record["spark_application_id"],
                    "remote_state": remote_state,
                }

            if remote_state in TERMINAL_FAILURE:
                record["phase"] = "REMOTE_FAILED"
                self.save_checkpoint(context, record)
                raise AirflowFailException(
                    f"Batch {self._batch_id} ended as {remote_state}; "
                    "inspect remote logs before a new submission"
                )
            if remote_state not in ACTIVE:
                raise AirflowFailException(
                    f"Unknown remote state {remote_state!r}; inspect state mapping"
                )

            if (
                request["case"] == "observer_error"
                and remote_state == "running"
                and not record["observer_error_injected"]
            ):
                record["observer_error_injected"] = True
                record["phase"] = "LAB_OBSERVER_ERROR"
                self.save_checkpoint(context, record)
                raise AirflowException(
                    f"LAB_OBSERVER_FAILURE batch={self._batch_id}; "
                    "remote batch deliberately left running"
                )

            time.sleep(10)

    def on_kill(self) -> None:
        if self._batch_id is None:
            self.log.warning("No in-memory batch ID; use checkpoint and audit")
            return
        if not self.cancel_on_kill:
            self.log.warning(
                "Leaving batch %s running; reconcile it explicitly",
                self._batch_id,
            )
            return
        try:
            self.hook.delete_batch(self._batch_id)
            self.log.warning(
                "Cancellation requested for batch %s; verify remote terminal state",
                self._batch_id,
            )
        except Exception:
            self.log.exception(
                "Cancellation request failed for batch %s",
                self._batch_id,
            )


with DAG(
    dag_id="lab_spark_job_lifecycle_v1",
    schedule=None,
    start_date=pendulum.datetime(2025, 5, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    tags=["lab", "spark", "remote-job"],
) as dag:
    run_spark = CheckpointedLivyLabOperator(
        task_id="run_spark",
        livy_conn_id="livy_lab",
        cancel_on_kill=False,
        retries=2,
        retry_delay=timedelta(seconds=45),
        execution_timeout=timedelta(minutes=20),
        pool="livy_lab_jobs",
    )

    @task(retries=0)
    def verify_output(submission: dict) -> None:
        request = submission["request"]
        content = json.loads(Path(request["output"]).read_text(encoding="utf-8"))
        expected = {
            "request_key": request["request_key"],
            "partition": "2025-05-01",
            "code_version": CODE_VERSION,
            "source_id": SOURCE_ID,
            "event_ids": ["E1", "E2"],
            "count": 2,
            "total": 30,
        }
        for key, value in expected.items():
            if content.get(key) != value:
                raise ValueError(f"Output mismatch for {key}")
        app_id = content.get("spark_application_id")
        if not app_id:
            raise ValueError("Output lacks Spark application id")
        if not submission["spark_application_id"]:
            raise ValueError("Livy never exposed the application id in this lab")
        if app_id != submission["spark_application_id"]:
            raise ValueError("Output was produced by a different application")
        if submission["remote_state"] != "success":
            raise ValueError("Remote success was not confirmed")
        print(json.dumps({
            "status": "PASS",
            "batch_id": submission["batch_id"],
            "spark_application_id": app_id,
            "output": request["output"],
            "count": content["count"],
            "total": content["total"],
        }, sort_keys=True))

    verify_output(run_spark.output)
```

## 9. Vì sao DAG không gửi lại khi GET trạng thái lỗi?

Nhánh gửi mới chỉ chạy khi chưa có checkpoint. Một khi batch ID được lưu, mọi lần thực thi sau đọc ID đó và tiếp tục GET cùng batch.

Các loại kết quả được xử lý riêng:

| Tình huống | Xử lý trong DAG |
|---|---|
| GET bị lỗi kết nối | Retry task có giới hạn, giữ batch ID |
| Batch còn hoạt động | Poll tiếp, không POST |
| Batch success | Trả descriptor, downstream kiểm tra output |
| Batch dead/error/killed | Fail không retry tự động thành một job mới |
| State lạ | Fail để kiểm tra mapping |
| Deadline observer hết | Dừng theo dõi, giữ ID để đối soát |
| POST không có kết quả chắc chắn | Fail cần đối soát, không gửi lại ngay |

`AirflowFailException` dùng cho các nhánh cần dừng không tiếp tục retry theo cấu hình thông thường. `AirflowException` trong ca observer lỗi một lần cho phép retry đã định.

Store giữ checkpoint hai ngày trong ví dụ. Retention phải dài hơn vòng đời job, retry và khoảng điều tra dự kiến; giá trị này không là bảo đảm vô hạn. File audit bổ sung dấu vết nhưng không được DAG tự dùng để nhận lại một checkpoint đã bị clear.

Một lỗi đọc file audit có thể làm task retry sau khi ID đã được lưu trong state store. Trình tự lưu store trước audit giúp lần sau vẫn tìm được ID. Đây là hai nơi lưu không có giao dịch chung; audit có thể chậm hơn state.

Marker trước POST cũng không phải compare-and-swap phân tán. Lab dựa vào một task instance không có hai worker cùng thực hiện submit đồng thời. Nếu hệ thống cần chống trùng giữa nhiều DagRun, scheduler hoặc dịch vụ, dùng request registry có khóa duy nhất và giao thức submit/đối soát phù hợp.

## 10. Kiểm tra parse và chạy ca bình thường

Trong shell của môi trường Airflow, người học kiểm tra:

```bash
airflow version
airflow dags list-import-errors
airflow providers list
```

Cần xác nhận DAG `lab_spark_job_lifecycle_v1` được nạp, provider phù hợp đã cài và pool đã tồn tại. Không thay metadata trực tiếp để “làm task chạy”.

Trigger một DagRun với config:

```json
{
  "partition": "2025-05-01",
  "case": "normal"
}
```

Mở log `run_spark` và ghi lại:

1. Request key, job name và đường dẫn audit.
2. Livy batch ID sau submit.
3. Spark application ID khi xuất hiện.
4. Chuỗi trạng thái remote quan sát được.
5. Trạng thái cuối của `run_spark`.
6. Kết quả `verify_output`.

Log mong đợi về mặt cấu trúc:

```text
SUBMIT_INTENT request=<key> name=airflow-lab-<prefix> audit=<path>
SUBMITTED batch_id=<B>
OBSERVED batch_id=<B> app_id=<có thể chưa có> state=starting
OBSERVED batch_id=<B> app_id=<A> state=running
OBSERVED batch_id=<B> app_id=<A> state=success
```

Backend có thể chuyển nhanh và bỏ qua một số trạng thái giữa hai lần polling. Không yêu cầu log phải chứa mọi state trung gian, nhưng phải có một batch ID nhất quán và xác nhận terminal success.

Downstream ghi:

```text
status=PASS
count=2
total=30
batch_id=<B>
spark_application_id=<A>
```

Output phải thuộc đúng request key và application ID. Một file result còn lại từ một request khác không làm ca này đạt.

Đừng kết thúc kiểm tra ở HTTP 200/201 của POST. Phản hồi submit xác nhận được batch tạo, chưa xác nhận phép tính Spark thành công hoặc output hợp lệ.

## 11. Chủ động làm lỗi observer khi Spark đang chạy

Sau khi ca normal đã kết thúc và không còn remote job ngoài dự kiến, tạo một DagRun mới:

```json
{
  "partition": "2025-05-01",
  "case": "observer_error"
}
```

DAG tạo batch mới cho ca thí nghiệm này. Khi GET thấy `running`, operator:

1. Lưu batch ID/app ID và trạng thái.
2. Lưu cờ đã đưa lỗi thí nghiệm vào.
3. Ném `LAB_OBSERVER_FAILURE`.
4. Giữ nguyên remote job, không gọi DELETE.
5. Chờ retry theo cấu hình 45 giây.

Trong khoảng đó, task có thể ở `up_for_retry`, còn batch vẫn running. Đây là bằng chứng task và job có hai vòng đời khác nhau.

Attempt kế tiếp phải có log:

```text
REATTACH batch_id=<cùng B>
```

Nó không được có một lần `SUBMIT_INTENT` mới trong cùng task instance sau lỗi đã lưu ID. Lưu cả ID trước và sau retry, không chỉ nhìn số attempt.

Bảng bằng chứng:

| Mốc | Airflow | Livy | ID |
|---|---|---|---|
| Trước lỗi thí nghiệm | Task đang chạy | Batch running | B/A |
| Sau exception | Task chờ retry hoặc lỗi attempt | Batch có thể vẫn running | Vẫn B/A |
| Attempt tiếp theo | REATTACH | Running hoặc đã success | Vẫn B/A |
| Kết thúc | Task success | Batch success | Vẫn B/A |

Nếu job hoàn tất trước khi retry bắt đầu, kết quả hợp lệ là reattach cùng B rồi đọc success. Không gửi job mới chỉ vì nó đã kết thúc trong lúc Airflow không quan sát.

Nếu backend chưa bao giờ được GET quan sát ở `running`, cờ lỗi có thể chưa được kích hoạt. Khi đó ca observer_error chưa chứng minh được nhánh lỗi. Xem thời gian hold, nhịp polling và trạng thái thực; không tự điền PASS chỉ vì DAG xanh.

Một exception có kiểm soát không mô phỏng mọi kiểu worker crash. Nó chứng minh đường retry sau khi checkpoint đã được ghi. Khe trước khi nhận/lưu ID cần được đánh giá riêng ở phần submit mơ hồ.

## 12. Công cụ đọc trạng thái và yêu cầu hủy có kiểm soát

Script sau dùng thư viện chuẩn Python. Nó đọc audit của một request đã có batch ID và quan sát Livy độc lập với task Airflow.

Lưu thành `inspect_livy_batch.py` ngoài thư mục DAG. Đặt `LIVY_LAB_BASE_URL` bằng đúng endpoint tương ứng Connection `livy_lab`, gồm prefix nếu có. Nếu endpoint yêu cầu Authorization header phù hợp, có thể cung cấp `LIVY_LAB_AUTHORIZATION` qua cơ chế môi trường an toàn của lab; script không in giá trị đó.

```python
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen


TERMINAL = {"success", "dead", "error", "killed"}


def request_json(base_url: str, method: str, batch_id: int) -> dict:
    headers = {"Accept": "application/json"}
    authorization = os.environ.get("LIVY_LAB_AUTHORIZATION")
    if authorization:
        headers["Authorization"] = authorization
    request = Request(
        f"{base_url.rstrip('/')}/batches/{batch_id}",
        method=method,
        headers=headers,
    )
    try:
        with urlopen(request, timeout=10) as response:
            payload = response.read()
    except HTTPError as error:
        raise RuntimeError(
            f"Livy returned HTTP {error.code}; state is not confirmed"
        ) from error
    return json.loads(payload) if payload else {}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("audit", type=Path)
    parser.add_argument("--watch-seconds", type=int, default=0)
    parser.add_argument("--cancel", action="store_true")
    parser.add_argument("--confirm-request-key")
    args = parser.parse_args()
    if not 0 <= args.watch_seconds <= 600:
        raise ValueError("watch-seconds must be between 0 and 600")
    base_url = os.environ.get("LIVY_LAB_BASE_URL")
    if not base_url:
        raise ValueError("Set LIVY_LAB_BASE_URL")

    audit = json.loads(args.audit.read_text(encoding="utf-8"))
    request = audit["request"]
    batch_id = audit.get("batch_id")
    if isinstance(batch_id, bool) or not isinstance(batch_id, int):
        raise ValueError("Audit has no confirmed numeric batch id")
    saved_app_id = audit.get("spark_application_id")
    info = request_json(base_url, "GET", batch_id)
    if int(info["id"]) != batch_id:
        raise ValueError("Response batch ID mismatch")
    if saved_app_id and info.get("appId") != saved_app_id:
        raise ValueError("Application ID differs from saved evidence")

    print(json.dumps({
        "request_key": request["request_key"],
        "livy_conn_id": request["livy_conn_id"],
        "batch_id": batch_id,
        "spark_application_id": info.get("appId"),
        "state": info["state"],
    }, sort_keys=True))

    if args.cancel:
        if args.confirm_request_key != request["request_key"]:
            raise ValueError("Exact request key is required for cancellation")
        if not saved_app_id:
            raise ValueError(
                "No saved application ID; reconcile ownership before cancelling"
            )
        if info["state"] in TERMINAL:
            print("ALREADY_TERMINAL: no cancellation sent")
            return
        request_json(base_url, "DELETE", batch_id)
        print("CANCEL_REQUEST_SENT: completion is not yet confirmed")

    deadline = time.monotonic() + args.watch_seconds
    while True:
        info = request_json(base_url, "GET", batch_id)
        if int(info["id"]) != batch_id:
            raise ValueError("Response batch ID mismatch")
        if saved_app_id and info.get("appId") != saved_app_id:
            raise ValueError("Application identity changed")
        print(json.dumps({
            "batch_id": batch_id,
            "spark_application_id": info.get("appId"),
            "state": info["state"],
        }, sort_keys=True))
        if info["state"] in TERMINAL:
            print(f"TERMINAL_OBSERVED={info['state']}")
            return
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            print("NONTERMINAL_AT_END_OF_OBSERVATION")
            return
        time.sleep(min(5, remaining))


if __name__ == "__main__":
    main()
```

Ví dụ quan sát, thay đường dẫn bằng audit thật:

```bash
python inspect_livy_batch.py /mnt/spark-lab/audit/REQUEST_KEY/latest.json --watch-seconds 60
```

Script không tự cập nhật audit của task và không làm Airflow task thành công. Nó là một quan sát độc lập, có thể dùng trong khoảng observer đang retry.

Ví dụ hủy trong ca lab mà người học đã xác nhận sở hữu:

```bash
python inspect_livy_batch.py /mnt/spark-lab/audit/REQUEST_KEY/latest.json --cancel --confirm-request-key REQUEST_KEY --watch-seconds 120
```

Cần thay cả hai chỗ REQUEST_KEY bằng cùng key thật. Chỉ dùng sau khi biết task observer sẽ được xử lý thế nào; nếu observer vẫn chạy, nó có thể đọc `killed` và fail đúng theo chính sách.

Script yêu cầu app ID đã lưu trước khi hủy để có thêm bằng chứng nhận diện. Nếu chưa có, cần đối soát bằng Livy/cluster thay vì bỏ kiểm tra.

HTTP 404 sau DELETE hoặc sau khi server dọn history chưa chứng minh ứng dụng đã dừng. Script báo không xác nhận được; dùng application ID và hệ quản lý cluster để kiểm tra tiếp. Không đổi 404 thành success.

## 13. Ca Spark thất bại khác ca observer thất bại

Tạo DagRun riêng sau khi đã đối soát công việc trước:

```json
{
  "partition": "2025-05-01",
  "case": "spark_error"
}
```

Driver khởi động, in app ID, chờ cửa sổ thí nghiệm rồi ném lỗi trước khi ghi output. Tùy backend, Livy chuyển sang một trạng thái terminal lỗi như `dead` hoặc `error`.

Kỳ vọng:

- Batch ID/app ID được giữ trong audit.
- `run_spark` fail với thông điệp terminal remote failure.
- Không tự POST một batch mới vì chương trình đã thất bại.
- `verify_output` không được chạy thành công.
- Request mới này không có file result hợp lệ do chương trình tạo.

Nếu output tồn tại, phải kiểm tra request key, app ID và thời điểm. Không dùng `exists(output)` làm bằng chứng thành công của application lỗi.

Để chạy lại sau khi sửa chương trình, cần quyết định ý định mới: code version mới, đầu vào/output contract và quyền công bố. Trong lab có thể tạo run mới sau khi xác nhận job cũ terminal; không xóa checkpoint chỉ để làm DAG submit lại mà không ghi nhận lý do.

Log Airflow giải thích observer; driver/executor log giải thích phép tính Spark. Nên lưu cả hai và liên kết bằng application ID. Nếu Livy chỉ giữ một phần log, dùng Spark UI/history hoặc log của cluster manager theo cấu hình môi trường.

## 14. Retry, clear, kill và tạo DagRun mới khác nhau

| Thao tác | Điều cần hiểu trong lab |
|---|---|
| Retry cùng task instance | Giữ checkpoint, nối lại batch đã biết |
| Clear task | Có thể làm mất state tùy cách clear/cấu hình; không mặc định là reattach |
| Kill worker/task | Hook cleanup có thể được gọi hoặc không, tùy dạng dừng |
| Tạo DagRun mới | Request key mới, có thể submit application mới |
| Mark success | Chỉ thay state, không xác minh job/output |
| Gửi DELETE Livy | Yêu cầu dừng remote batch, cần kiểm tra trạng thái sau đó |

Airflow 3.4.1 có lựa chọn giữ task state khi clear để tiếp tục từ checkpoint; retry và clear có ngữ nghĩa khác nhau. Việc giữ state không tự đảm bảo remote job còn tồn tại hoặc chưa bị hủy. [Tài liệu Airflow về resumable tasks](https://airflow.apache.org/docs/apache-airflow/3.4.1/core-concepts/resumable-tasks.html).

Trong lab, cách thử reattach chính là retry tự động sau exception đã lưu cờ. Khi cần can thiệp clear, trước hết phải đọc checkpoint/audit và trạng thái remote.

Operator đặt `cancel_on_kill=False` rõ ràng. Nếu worker nhận đường dừng có gọi `on_kill()`, nó ghi log rằng batch được giữ. Nếu tiến trình bị dừng cứng hoặc host chết, `on_kill()` có thể không chạy; đó là lý do registry/đối soát độc lập vẫn cần.

Một exception thông thường trong `execute()` không nên bị hiểu thành “remote job chắc chắn đã bị hủy”. Thí nghiệm observer_error dựa vào việc để remote tiếp tục và retry nối lại.

Nếu đổi `cancel_on_kill=True`, operator cố gửi DELETE khi có ID trong bộ nhớ. Thông điệp “cancellation requested” không có nghĩa tài nguyên đã được giải phóng; runbook phải xác minh terminal state.

Không đặt logic “mọi task failure đều hủy mọi job trùng tên”. Một callback mù có thể hủy job đang được attempt sau theo dõi hoặc job của request khác.

## 15. Xử lý submit có kết quả mơ hồ

Khi có `SUBMIT_OUTCOME_UNKNOWN`, cần giữ nguyên bằng chứng và phân biệt hai trạng thái:

| Trạng thái có thể đã xảy ra | Nguy cơ nếu gửi lại ngay |
|---|---|
| Livy chưa nhận hoặc chưa tạo batch | Có thể gửi mới được, nhưng chưa có bằng chứng |
| Livy đã tạo batch, phản hồi/ghi checkpoint bị mất | Gửi lại tạo application thứ hai |

Quy trình đối soát:

1. Ghi request key, job name, thời điểm và payload submit từ code/audit.
2. Kiểm tra log Livy/gateway và danh sách batch có phân trang theo quyền.
3. Tìm application tương ứng trên cluster bằng tên, chủ sở hữu, thời điểm và tham số request.
4. Xác nhận batch ID/app ID thực tế; không chỉ dựa vào tên gần giống.
5. Nếu có job, chọn theo dõi đến terminal hoặc hủy rồi xác nhận.
6. Nếu không tìm được, kiểm tra retention, endpoint và log trước khi kết luận chưa submit.
7. Chỉ cho phép ý định submit mới sau một quyết định có bằng chứng.

Danh sách batch active không nhất thiết chứa batch đã kết thúc hoặc đã bị dọn. “Không có trong danh sách hiện tại” không đủ chứng minh POST chưa thành công.

Lab không tự sửa ID vào task state store khi chưa biết rõ. Việc nhận lại một ID phát hiện ngoài cần adapter/giao thức phục hồi có kiểm tra quyền sở hữu và request fingerprint. Không sửa trực tiếp bảng metadata Airflow bằng SQL tùy ý để thử gắn task với một application.

Nếu HTTP client, proxy hoặc gateway có retry tự động POST, marker phía Airflow không ngăn những lần gửi lại bên trong tầng đó. Cần kiểm tra chính sách đường truyền; chỉ bật retry submit mơ hồ khi endpoint có giao thức idempotency thực sự hoặc có cơ chế reconciliation phù hợp.

Bảo đảm của lab là: **sau khi ID được lưu, lỗi quan sát không tạo thêm POST; khi chưa biết kết quả submit, hệ thống dừng để đối soát**. Nó không phải bảo đảm exactly once toàn hệ thống.

## 16. Runbook khi task đã dừng nhưng job còn chạy

Một hồ sơ xử lý tối thiểu:

```text
Airflow:
  dag_id, run_id, task_id, attempt, nguyên nhân task dừng

Remote:
  Livy endpoint/connection, batch_id, application_id
  request_key, job_name, chủ sở hữu
  trạng thái và thời điểm quan sát gần nhất

Data:
  partition, code_version, source snapshot
  output path/version, đã công bố hay chưa

Decision:
  tiếp tục theo dõi / hủy / đối soát thủ công
  người chịu trách nhiệm, deadline, bằng chứng kết thúc
```

### Giữ job chạy và nối lại

Phù hợp khi job vẫn có giá trị, input/code chưa đổi và thời hạn còn cho phép.

- Khôi phục đúng checkpoint cho đúng task instance bằng cơ chế được hỗ trợ.
- Đọc cùng batch ID, không submit mới.
- Nếu remote đã success, kiểm tra output và lineage.
- Nếu remote đang active, tiếp tục theo dõi có deadline.
- Nếu remote thất bại, lưu bằng chứng và quyết định ý định mới riêng.

### Hủy job

Phù hợp khi công việc không còn cần, input sai hoặc vượt hạn mà chính sách yêu cầu dừng.

- Xác minh quyền sở hữu và ID.
- Gửi yêu cầu hủy qua API/cluster được phép.
- Quan sát trạng thái terminal và tài nguyên remote.
- Kiểm tra tệp staging/output còn lại.
- Ghi nhận việc công bố có xảy ra trước cuộc đua hủy hay không.
- Chỉ sau đó quyết định retry từ đầu với ý định mới.

Hủy không rollback phép ghi dữ liệu đã xảy ra. Có thể job đã ghi output ngay trước khi nhận tín hiệu dừng. Publisher/sink phải có quy tắc commit và đối soát riêng.

### Không đủ bằng chứng

Nếu batch không còn trong Livy, cluster không truy cập được hoặc ID mâu thuẫn, ghi trạng thái chưa xác nhận và chuyển người sở hữu. Không tự biến thiếu bằng chứng thành `success`, `killed` hoặc “an toàn gửi mới”.

Một hệ production thường cần bộ đối soát độc lập quét registry những request chưa terminal. Nếu watcher chết, registry vẫn phải cho biết job nào cần được kiểm tra. `latest.json` của lab giúp quan sát, nhưng chưa phải một service registry có khóa, lease, truy vấn và cảnh báo đầy đủ.

## 17. Deadline và tài nguyên phải theo job, không chỉ theo attempt

DAG có ba lớp thời gian:

| Lớp | Mốc trong lab | Giới hạn |
|---|---|---|
| I/O Livy | Timeout request 10 giây | Không đồng nghĩa mọi server-side việc đã dừng |
| Vòng theo dõi | Deadline 15 phút lưu từ đầu | Được đọc lại khi retry, không reset |
| Airflow execution | `execution_timeout` 20 phút | Lớp dừng tác vụ, không tự là chính sách remote cancel |

Code kiểm tra deadline trước mỗi vòng GET và ngủ 10 giây giữa hai lần. Đây là kiểm soát ở các điểm vòng lặp, không phải bộ hủy chính xác đến từng mili giây. GET hoặc sleep đang diễn ra có thể làm thời điểm phát hiện quá hạn muộn hơn mốc.

Khi observer deadline hết, mã fail và giữ job để đối soát theo policy của lab. Nếu hệ thống thật yêu cầu “tài nguyên remote phải dừng trước T”, cần có cơ chế cancel/deadline phía cluster và bộ xác nhận độc lập; không chỉ một câu `if now >= deadline` trong worker.

Polling đồng bộ giữ worker slot trong suốt lúc theo dõi. Checkpoint cải thiện khả năng phục hồi, không giải phóng worker. Có thể dùng deferrable operator/trigger khi phù hợp, nhưng vẫn cần kiểm tra cách lưu ID, nhận lại sau lỗi và xử lý cancel.

Tần suất polling cũng là tải API. Một job với interval 10 giây tạo khoảng 6 lượt quan sát/phút khi chạy bình thường. Một nghìn job tương tự có thể tạo khoảng 100 GET/giây trước retry, chưa tính tác vụ lưu checkpoint/audit. Giá trị lab không phải cấu hình mặc định cho quy mô đó.

Không dùng pool task làm nguồn chân lý cho remote quota khi job sống qua task failure. Cần đếm application chưa terminal, kể cả những application tạm thời không có observer đang chạy.

## 18. Khi dùng operator chính thức thay code lab

Có thể gửi Spark bằng nhiều adapter:

| Adapter | Cần chốt rõ |
|---|---|
| `SparkSubmitOperator` | Binary, deploy mode, backend, ID được theo dõi, đường reconnect/cancel |
| `LivyOperator` | Connection, polling/deferrable, checkpoint theo phiên bản, trạng thái batch |
| API dịch vụ Spark/cloud | Job/run ID, idempotency, polling, quyền hủy và retention |
| Kubernetes resource/operator | Driver/resource identity, lifecycle, owner reference và cleanup |

`LivyOperator` chính thức bao REST API và có chế độ deferrable ở các phiên bản hỗ trợ. Tài liệu provider còn mô tả `durable` cho nhánh polling đồng bộ trên Airflow có task state store; không áp bảo đảm này cho mọi phiên bản hoặc mọi nhánh chỉ vì tên operator giống nhau. [API LivyOperator](https://airflow.apache.org/docs/apache-airflow-providers-apache-livy/stable/_api/airflow/providers/apache/livy/operators/livy/index.html).

Một fragment minh họa, không thay DAG/checkpoint drill ở trên:

```python
from airflow.providers.apache.livy.operators.livy import LivyOperator

run_spark = LivyOperator(
    task_id="run_with_provider",
    livy_conn_id="livy_lab",
    file="/mnt/spark-lab/apps/order_total_v1.py",
    args=[
        "--partition", "2025-05-01",
        "--request-key", "a-prepared-immutable-request-key",
        "--output", "/mnt/spark-lab/results/a-prepared-immutable-request-key/result.json",
        "--hold-seconds", "0",
        "--fail-job", "0",
    ],
    polling_interval=10,
    deferrable=False,
    durable=True,
)
```

Key và output trong fragment phải được chuẩn bị từ một request thật; không dùng literal này cho nhiều ý định khác nhau. Trước triển khai, xác minh chữ ký API và hành vi của provider đã cài.

`SparkSubmitOperator` bao lệnh `spark-submit`, nên nơi đặt binary và vị trí driver cần khớp môi trường. Những khả năng durable/reconnect theo backend cũng có điều kiện phiên bản và flag riêng. [Tài liệu SparkSubmitOperator](https://airflow.apache.org/docs/apache-airflow-providers-apache-spark/stable/operators.html).

Khi đánh giá một adapter, hãy thử cùng các ranh giới của bài:

- Lỗi trước/giữa/sau submit.
- Đã nhận ID nhưng chưa đợi xong.
- Observer mất kết nối.
- Remote terminal failure.
- Task clear hoặc worker chết.
- Yêu cầu hủy không có xác nhận.
- Job hoàn tất nhưng downstream verify lỗi.
- ID đã bị hệ remote dọn trước lúc retry.

Một chức năng gọi là durable không tự giải quyết sink idempotency, submit response mơ hồ hoặc dedup giữa các DagRun ngoài phạm vi của nó.

## 19. Các lỗi thường gặp và cách điều tra

| Triệu chứng | Câu hỏi cần kiểm tra | Hướng xử lý |
|---|---|---|
| Mỗi retry có batch ID mới | ID đã được lưu trước polling chưa? Có clear state không? | Đọc checkpoint và giới hạn submit |
| Airflow fail nhưng cluster còn chạy | Fail ở observer, timeout hay phép tính? | Quyết định reattach/cancel dựa trên remote ID |
| POST timeout rồi có hai app | Client/proxy có retry POST hoặc người vận hành gửi lại không? | Đối soát cả hai, sửa giao thức submit |
| Batch success nhưng output thiếu | Driver có ghi đúng mount/path và schema không? | Verify output, không mark success thủ công |
| Output có app ID khác | Nhầm request/path hoặc ghi đè từ job khác? | Chặn công bố, kiểm tra identity |
| Batch ID tồn tại nhưng appId chưa có | Remote còn starting hay API chưa cập nhật? | Theo dõi có ngân sách, không tạo app mới |
| GET 404 khi retry | Livy restart, history dọn, endpoint sai hay ID sai? | Tra cluster/log bằng app ID và bằng chứng |
| Hủy trả HTTP thành công nhưng app còn chạy | Hủy đã được xử lý terminal chưa? | Poll/đối soát cluster, không tuyên bố đã dừng |
| Clear rồi xuất hiện app thứ hai | Checkpoint đã bị loại bỏ? | Đối soát app cũ, dùng keep state khi đúng mục đích |
| Không truy cập được result từ worker | Shared filesystem có thực sự chung không? | Sửa mount/quyền hoặc dùng sink phù hợp |
| SparkError case vẫn xanh | Operator chỉ kiểm tra submit hoặc state mapping sai? | Chờ terminal và giữ downstream verify |
| Retry lặp lỗi terminal | Có đang retry submit thay vì giữ terminal evidence không? | Tách chính sách phép tính mới khỏi observer retry |

Không lấy trạng thái Spark task/stage thay cho trạng thái application. Một Spark task có thể retry bên trong một application mà không tạo một batch Livy mới.

Cũng không suy rằng exit code của tiến trình submit luôn đại diện mọi phép tính remote. Ý nghĩa phụ thuộc adapter, deploy mode và cấu hình chờ hoàn tất.

## 20. Giới hạn của bài và việc cần thêm cho production

Lab có chủ ý giới hạn:

- Một job nhỏ, một partition, fixture nằm trong code.
- Một DagRun chủ động tại một thời điểm.
- Checkpoint theo task instance, không dedup toàn hệ giữa nhiều run.
- Hai ngày retention ví dụ, cần quản lý vòng đời thật.
- File audit latest không là sổ cái append-only hoặc registry có khóa.
- Polling đồng bộ tốn worker.
- Không có xác nhận lease/fencing cho nhiều observer đồng thời.
- Không triển khai catalog/snapshot retention production.
- Không đảm bảo atomic transaction giữa Airflow, Livy và sink.
- Lỗi thí nghiệm xảy ra sau checkpoint, không mô phỏng mọi dạng crash.
- Marker chặn resubmit mơ hồ nhưng cần người/hệ đối soát để tiến triển.
- Clear làm mất state có thể cho nhánh submit mới chạy lại; phải kiểm soát thao tác này.
- Request key không bao gồm mọi cấu hình cluster có thể thay đổi bên ngoài code.
- Không có checksum artifact ứng dụng ở máy Livy; code version cần liên kết artifact thật.

Production thường cần:

| Phần | Bổ sung |
|---|---|
| Request registry | Khóa nghiệp vụ duy nhất, fingerprint, owner, trạng thái |
| Submit | Idempotency server-side hoặc giao thức đối soát có cơ sở |
| Quan sát | API retry có budget, trạng thái lạ/404 không bị coi thành success |
| Job mồ côi | Bộ quét độc lập và người chịu trách nhiệm |
| Quota | Đếm remote job sống qua task failure/retry |
| Công bố | Sink transaction/version/idempotency và lineage |
| Code/dữ liệu | Artifact digest, snapshot ID, quyền và retention |
| Hủy | Xác nhận terminal, xử lý cuộc đua với output commit |
| Bảo mật | Secret backend, endpoint, ACL và log phù hợp |
| Audit | Lịch sử attempt/decision, không chỉ một file mới nhất |

Tách submit và observe thành hai task là một lựa chọn kiến trúc khác. Khi đó task submit vẫn phải lưu ID trước khi hoàn tất và xử lý khe phản hồi mất. Task observe không được tự tạo job mới chỉ vì không thấy XCom.

Checkpoint, deferral và output idempotency giải các vấn đề khác nhau. Kết hợp chúng theo hợp đồng cụ thể thay vì coi một flag là bảo đảm cho toàn bộ hệ thống.

## 21. Bài tập thực hành

1. Nêu khác biệt giữa Livy batch ID và Spark application ID. Vì sao phải lưu cả endpoint?
2. POST trả batch ID có chứng minh output đúng không?
3. Khi observer_error làm task chờ retry, batch có nhất thiết phải thất bại không? Cần bằng chứng nào?
4. Retry có log REATTACH cùng B nhưng Spark đã success trong lúc observer dừng. Có nên POST lại để “chạy cho chắc” không?
5. Marker SUBMIT_ATTEMPTED có nhưng chưa lưu batch ID. Tại sao DAG dừng thay vì gửi lại?
6. Nếu gateway tự retry POST, marker trước POST bảo vệ được điều gì và không bảo vệ được điều gì?
7. Tại sao XCom chỉ được ghi sau khi operator success chưa đủ để nối lại job khi task lỗi giữa chừng?
8. Đổi cancel_on_kill thành True có bảo đảm worker chết kiểu nào cũng hủy remote không?
9. API DELETE trả thành công nhưng GET vẫn running. Báo cáo nên ghi gì?
10. Spark case lỗi trước output nhưng thư mục có result từ request khác. Điều gì ngăn nhận nhầm kết quả?
11. Vì sao pool 1 slot không chắc giới hạn hệ thống chỉ có một remote job sống?
12. Nếu clear làm mất checkpoint rồi task submit mới, cần đối soát gì trước khi tiếp tục?
13. Job còn chạy quá deadline observer nhưng có giá trị nghiệp vụ. Đề xuất quy trình giữ chạy mà không bỏ quên nó.
14. Lập một hồ sơ cho adapter Spark production của bạn: request key, ID, state mapping, submit ambiguity, retry, cancel và sink commit.

## 22. Tự đối chiếu

1. Batch ID là handle của Livy; application ID là định danh ứng dụng Spark/cluster. Endpoint và vòng đời server giúp tránh nhầm cùng số ID ở nơi khác.
2. Không. Nó chứng minh đã có batch theo phản hồi nhận được; cần terminal success và verify dữ liệu.
3. Không. Task có thể lỗi vì quan sát trong khi remote vẫn chạy. Cần GET cùng batch ID, app ID và timestamp quan sát, sau đó theo dõi terminal.
4. Không. Đọc success của cùng B và verify output/lineage. Submit lại tạo công việc thừa.
5. Không biết POST đã tạo job hay chưa. Gửi lại có thể tạo bản thứ hai; cần đối soát gateway/Livy/cluster.
6. Nó ngăn một lần thực thi Airflow sau tự POST lại khi marker còn. Nó không ngăn các lần retry nội bộ của client/proxy trong chính một call.
7. Task có thể chưa đạt success để trả XCom. ID phải được ghi bền vững ngay sau khi nhận, trước vòng chờ.
8. Không. Dừng cứng/host chết có thể không chạy on_kill; lỗi mạng/quyền cũng có thể làm DELETE thất bại. Cần đối soát độc lập.
9. Ghi “đã gửi yêu cầu hủy, chưa xác nhận terminal”. Không ghi “đã dừng” trước bằng chứng.
10. Key/path theo request, metadata partition/code/source và so app ID từ output với ID theo dõi. Chỉ exists(path) không đủ.
11. Khi task lỗi, quyền pool có thể được trả nhưng remote job còn chạy. Một task mới có thể lấy quyền, tạo thêm job.
12. Xác nhận job cũ còn active hay terminal, output đã commit chưa và task có cần reconnect hay ý định mới. Không chỉ nhìn state local.
13. Chuyển quyền theo dõi vào registry/observer có owner và deadline mới được chấp thuận, giữ batch/app ID, xác định output policy và cảnh báo. Không reset âm thầm ngân sách trong task.
14. Hồ sơ đạt khi người khác có thể phục hồi đúng job hoặc hủy đúng job từ bằng chứng mà không phải đoán và không tự submit trùng.

Một bài thực hành mở rộng là làm GET trả lỗi mạng tạm thời trong môi trường cô lập rồi kiểm tra ID không đổi. Không chặn/kết nối lại mạng của cluster dùng chung nếu chưa có quyền và kế hoạch phục hồi.

## 23. Mẫu báo cáo lab

```text
DAG_ID=lab_spark_job_lifecycle_v1
AIRFLOW_VERSION=<thực tế>
LIVY_PROVIDER_VERSION=<thực tế>
LIVY_SERVER_AND_SPARK=<bộ đã xác nhận tương thích>
LIVY_CONNECTION=livy_lab

CASE_NORMAL:
  REQUEST_KEY=<key>
  BATCH_ID=<B1>
  SPARK_APPLICATION_ID=<A1>
  REMOTE_TERMINAL=success
  OUTPUT_COUNT=2
  OUTPUT_TOTAL=30
  OUTPUT_APP_ID_MATCH=PASS

CASE_OBSERVER_ERROR:
  REQUEST_KEY=<key>
  BATCH_ID_BEFORE_RETRY=<B2>
  BATCH_ID_AFTER_RETRY=<cùng B2>
  ERROR_INJECTED_WHILE_REMOTE_RUNNING=<bằng chứng>
  RESUBMIT_AFTER_SAVED_ID=NO
  REATTACH=PASS
  REMOTE_TERMINAL=success
  OUTPUT_VERIFY=PASS

CASE_SPARK_ERROR:
  REQUEST_KEY=<key>
  BATCH_ID=<B3>
  SPARK_APPLICATION_ID=<A3>
  REMOTE_TERMINAL=<dead/error/killed hoặc trạng thái được giải thích>
  TASK_RESULT=FAILED
  SUCCESSFUL_OUTPUT_FOR_THIS_REQUEST=NO

RECONCILIATION:
  UNCONFIRMED_REMOTE_JOBS=<danh sách hoặc NONE>
  CANCELLATION_REQUESTED=<nếu có>
  CANCELLATION_TERMINAL_CONFIRMED=<bằng chứng nếu có>
  BLOCKERS=<nếu có>
```

Chỉ điền PASS sau khi tự chạy và đọc bằng chứng. Một ca chưa chạy phải được ghi chưa thực hiện, không lấy kết quả kỳ vọng trong tài liệu làm kết quả quan sát.

Báo cáo nên giữ log từng attempt, audit, ID remote, kết quả và quyết định đối soát. Không cần đưa credential hoặc toàn bộ log nhạy cảm vào bản chia sẻ.

Bài hoàn tất khi người học có thể chứng minh một lỗi của observer không bị nhầm thành lỗi của phép tính, và mọi job còn chạy đều có ID, người sở hữu cùng một quyết định tiếp tục hoặc dừng có thể kiểm tra.
