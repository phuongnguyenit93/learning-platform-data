# Điều tra DAG chậm hoặc lỗi qua log, trạng thái task và job bên ngoài rồi chạy lại đúng phạm vi sau khắc phục

## 1. Phục hồi bắt đầu từ việc biết điều gì đã xảy ra

Một task Airflow failed có thể chưa bắt đầu xử lý dữ liệu, có thể đã ghi xong nhưng mất phản hồi, hoặc có một Spark application vẫn đang chạy bên ngoài. Clear toàn DAG trong cả ba trường hợp có thể tạo lại jobs, ghi trùng hoặc làm mất căn cứ điều tra.

Một DAG chậm cũng chưa chắc do SQL/Spark chậm. Nó có thể chờ dependency, pool, worker, retry delay, triggerer hoặc remote queue.

Quy trình bài thực hành:

```text
Chốt run/phạm vi bị ảnh hưởng
    → dựng timeline và đọc đúng attempt logs
    → đối chiếu task state với external job/data commit
    → xác định nguyên nhân và sửa
    → chọn tập tasks cần chạy lại
    → preview đúng instances
    → rerun và kiểm tra output/publication
```

Trong module **DATA_ENGINEERING**, điều tra cần nối Airflow với dbt/Spark, kho dữ liệu/lakehouse, quality reports và nguồn gốc dữ liệu. Mục tiêu là phục hồi sản phẩm dữ liệu đúng, không chỉ đổi các ô thành màu xanh.

Bài dùng **Airflow 2.10.5** làm phạm vi API/UI/CLI. DAG lab tự chứa mô phỏng một external job bằng metadata trong Airflow Variables; nó không submit Spark/dbt thật. Các timelines và dữ kiện là học tập, chưa được thực thi khi soạn tài liệu.

## 2. Bốn loại identity phải chốt trước khi xem lỗi

### 2.1. Run không được xác định chỉ bằng tên DAG hoặc ngày hôm nay

Một bản ghi điều tra nên có:

| Identity/phạm vi | Ví dụ |
|---|---|
| dag_id | investigation_recovery_lab |
| run_id | Run cụ thể được UI/CLI trả về |
| data interval hoặc partition | Phạm vi dữ liệu của run, không phải ngày task thật sự chạy |
| task_id | submit_or_reconcile, check_quality hoặc publish |
| map_index | -1 nếu không mapped; index cụ thể nếu mapped |
| try/attempt được xem | Attempt lỗi đầu hay attempt sau clear |
| DAG/code revision | Logic đang được worker thực thi |
| input snapshot/output generation | Dữ liệu chính xác được đọc/ghi |
| external job/application/invocation ID | Identity để query remote state |
| operation/publication key | Nhận diện cùng tác động qua retry |

DAG run có data interval/logical date riêng với actual start time. Một run chạy ngày mai vẫn có thể xử lý cùng partition lịch sử. [DAG runs và data interval](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/dag-run.html#data-interval).

Tên DAG giống nhau không đủ chọn instances để clear. CLI date filters có thể chạm nhiều manual runs cùng khoảng ngày; khi cần một run chính xác, chọn run_id trong UI và xem preview.

### 2.2. Attempt ID khác operation key

Attempt thay đổi khi retry/clear. Operation key của cùng request/input/generation phải ổn định nếu nó đại diện cùng một external job hoặc commit.

Nếu mỗi attempt tạo một submission key mới, remote service có thể hợp lệ tạo thêm job. Ngược lại, dùng lại một key cho input/code khác mà không kiểm tra payload có thể tái sử dụng kết quả sai.

Log cả hai loại để thấy:

```text
attempt2 đang đối soát cùng operation_key
    → job đã có từ attempt1
    → input vẫn snapshot_v7
    → không tạo job2 chỉ vì caller retry
```

Một string operation key trong log chưa làm external API idempotent; cần lookup/submit/commit protocol được hệ đích hỗ trợ hoặc adapter thực hiện.

### 2.3. Giữ bằng chứng trước khi đổi trạng thái

Trước khi clear/retry thủ công, ghi run/task/attempt identity, lỗi đầu tiên, external job IDs và output refs hiện có. Không cần export toàn bộ metadata database, env hoặc Connection secrets.

Airflow có log theo task/attempt, và mapped tasks thêm map_index theo cấu hình log handler. Chọn đúng attempt ở UI; một log mới ngắn không thay log thất bại trước đó. [Task logging Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/administration-and-deployment/logging-monitoring/logging-tasks.html).

Retention/history của từng backend khác nhau. XCom/rendered fields không nên là nơi duy nhất giữ commit evidence lâu dài; publication/job registry và protected artifacts cần lifecycle phù hợp.

## 3. Đọc task state theo câu hỏi cần điều tra

### 3.1. Bảng state và hướng kiểm tra

| State thấy ở Airflow | Câu hỏi tiếp theo |
|---|---|
| none/chưa được schedule | Run active chưa, dependencies/trigger rules/depends_on_past có đạt không? |
| scheduled | Còn pool/task/DAG/executor admission nào chặn? |
| queued | Worker/queue/executor có nhận được task, có capacity và code/image đúng không? |
| running | Work tiến triển hay treo; worker heartbeat và external job còn sống không? |
| up_for_retry | Lần trước lỗi gì, có an toàn retry và còn deadline không? |
| up_for_reschedule | Sensor đang chờ điều kiện gì, nguồn có thực sự ready không? |
| deferred | Trigger/triggerer khỏe không; remote job có còn giữ tài nguyên không? |
| failed | Lỗi application, timeout, worker hay external state change; side effects thế nào? |
| upstream_failed | Chặn bởi upstream nào; task này có thật sự chạy và có log thực thi không? |
| skipped | Branch/trigger rule/policy nào dẫn tới skip, có đúng mục tiêu không? |
| success | Output/checks/lineage có được xác nhận, hay chỉ wrapper kết thúc không lỗi? |

Airflow phân biệt scheduled, queued, running, retry/reschedule/deferred và terminal states. State mô tả lifecycle task instance, không tự mô tả trạng thái job từ xa. [Task states](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/tasks.html#task-instances).

Đây là checklist câu hỏi, không là phép ánh xạ một state sang đúng một nguyên nhân. Ví dụ queued lâu có thể gồm worker routing, executor backlog hoặc task bị scheduler đổi state sau queue timeout.

### 3.2. Tìm lỗi đầu tiên, không đổ lỗi cho downstream bị chặn

Nếu submit_or_reconcile failed, check_quality/publish có thể upstream_failed. Publish không có log compute không có nghĩa logging backend hỏng; nó có thể chưa từng chạy.

Đi ngược dependency graph để tìm task đầu tiên có lỗi thực thi/ngoại lệ hoặc một điều kiện không đạt. Cũng kiểm tra trigger rules/branches: không phải mọi skip là lỗi.

Một leaf task dùng all_done và luôn success có thể làm DAG-level status dễ gây hiểu nhầm. Đừng dùng một ô DAG success thay thế required task/quality/publication evidence.

### 3.3. Running lâu: tách không tiến triển và đang xử lý hợp lệ

Với Spark/dbt/SQL job, xem external status/progress/queue/query IDs, input size/skew, stage/query duration và output commits. Một task poll remote status có thể có ít logs nhưng vẫn hoạt động đúng.

Worker mất heartbeat, OOM, process bị kill hoặc task state bị thay từ UI/API có thể không để lại traceback application thông thường. Scheduler/executor/container logs cần được đọc cùng task logs. [Airflow troubleshooting](https://airflow.apache.org/docs/apache-airflow/2.10.5/troubleshooting.html).

Exit137/SIGKILL có thể phù hợp OOM nhưng cần container/host reason để kết luận. Không tự tăng timeout cho mọi task bị kill khi nguyên nhân là memory/eviction.

### 3.4. Chậm ở queue khác chậm ở execution

Dựng timeline:

```text
run created
task dependencies met
scheduled
queued
worker start
remote submit
remote start
remote finish/commit
wrapper finish
publication complete
```

Queue wait = worker start − queued_at theo định nghĩa đo. Remote queue = remote start − remote submit. Compute runtime và end-to-end freshness có grains khác nhau.

Không lấy duration của attempt thành công cuối để bỏ qua chờ/retries trước đó. Không cộng durations của mọi tasks song song rồi gọi là DAG elapsed.

## 4. Bộ bằng chứng để ghép timeline

### 4.1. Task logs cần gì?

Nên có structured fields không-secret:

```text
dag_id/run_id/task_id/map_index/attempt
operation_key
input snapshot + interval/partition
output generation
external job ID và status transitions
commit/artifact/publication IDs
check actual/expected values theo access policy
reason codes cho retry/reconcile/fail
```

Không log password, Connection URI có credential hoặc toàn bộ environment. Raw error/payload có thể nhạy cảm; dùng protected diagnostics và redaction đúng scope.

Một dòng “submitted” cần external identity hoặc correlation lookup. Một dòng “done” cần nói done ở lớp nào: request accepted, compute success hay output committed.

### 4.2. External evidence và data evidence

| Hệ | Bằng chứng hữu ích |
|---|---|
| Spark execution service/cluster | Application/job ID, state, start/end, stages, driver/executor diagnostics |
| dbt runtime/service | Invocation/job ID, project/adapter/version, selection, run_results và required node states |
| Warehouse | Query ID, queue/runtime, transaction/commit, target relation/version |
| Lakehouse/object storage | Snapshot/manifest/version, committed generation, schema/count/checksum theo contract |
| Publication registry | Operation key, revision, current pointer, accepted artifact |
| Source registry | Input snapshot/cut/readiness evidence |

dbt run_results cho thông tin status/timing ở node level của invocation; cần đối chiếu selection và project/artifact identities, không chỉ một exit code tổng. [dbt run results](https://docs.getdbt.com/reference/artifacts/run-results-json).

Các hệ có permissions/retention khác nhau. Người điều tra cần xem evidence theo quyền; không yêu cầu người khác gửi secret hoặc toàn dataset vào chat để xử lý lỗi.

### 4.3. Ba trục trạng thái không được gộp

```text
Airflow task: FAILED
remote job: SUCCEEDED
output commit: COMMITTED
```

Tổ hợp này có thể xảy ra khi ACK bị mất hoặc wrapper lỗi sau commit. Nó đòi hỏi reconcile, không tự động chạy compute lại.

Ngược lại:

```text
Airflow wrapper: SUCCESS
remote request: ACCEPTED
remote job: RUNNING
output: NOT_COMMITTED
```

Nếu downstream đọc ngay, task wrapper success đã dùng semantics quá yếu cho data dependency. Sửa contract wait/verify, không chỉ retry downstream.

### 4.4. Bảng quyết định remote outcome

| Remote/data state đã xác minh | Hành động trước rerun |
|---|---|
| Chưa submit/chắc chưa có side effects | Có thể retry cùng request theo budget |
| Còn chạy | Reattach/poll/cancel theo policy, không submit trùng |
| Succeeded và output commit hợp lệ | Reconcile/trả ref đã có; không recompute chỉ vì ACK mất |
| Failed và output chưa publish | Xử lý partial/staging theo ownership rồi rerun an toàn |
| Job success nhưng output chưa xác định | Reconcile storage/transaction evidence |
| Không query được/không biết | Giữ trạng thái chưa rõ, chưa khẳng định replay an toàn |
| Output conflict/sai generation | Dừng publication, điều tra input/identity/version |

Cancel request cũng cần xác nhận. Caller timeout không chứng minh remote job đã dừng; xóa output mù có thể phá một commit thành công.


## 5. Lab có hai sự cố cố ý, một input snapshot

### 5.1. Dữ kiện và graph

Fixture:

```text
snapshot_v7:
  O1 amount30
  O2 amount40
  O3 amount50

row_count=3
amount_total=120
```

Amount là đơn vị giá trị của fixture, không tự gán loại tiền.

Graph:

```text
plan_request ──→ submit_or_reconcile ──→ check_quality ──→ publish
       │
       └──────→ audit_input
```

audit_input là nhánh độc lập chỉ xác nhận input fixture. Nó giúp chứng minh không cần chạy lại mọi nhánh sau một lỗi ở remote wrapper/quality.

Hai sự cố nối tiếp trong cùng run:

1. Fake remote job đã commit nhưng task submit_or_reconcile cố ý fail như mất ACK.
2. Sau reconcile, quality rule mặc định dùng expected total 121 thay vì contract 120.

Người học phải xác minh input/output120, sửa đúng rule version rồi clear đúng phần còn lại. Không sửa dataset để ép total 121 hoặc mark-success quality task.

### 5.2. Registry giả lập không phải external execution service

Lab dùng một Airflow Variable theo operation key để giữ fake job receipt và một Variable khác cho publication receipt. Dữ liệu chỉ là metadata nhỏ trong metastore; không có Spark/dbt/warehouse job thật.

Variables được dùng như **fake durable registry trong lab cô lập, single-writer**, vì task clear không phải là xóa receipt của hệ từ xa. Đây không là khuyến nghị dùng Airflow Variables làm transactional job/publication ledger production.

max_active_runs1 giảm cạnh tranh trong lab. Dict/Variable get-then-set không là transaction/CAS chống concurrent writers; production cần registry/connector phù hợp.

### 5.3. Code DAG đầy đủ

Đặt code vào một file DAG riêng ở deployment lab Airflow 2.10.5. Bài không tự triển khai/chạy file đó.

```python
from __future__ import annotations

import hashlib
import json
import logging

import pendulum
from airflow import DAG
from airflow.decorators import task
from airflow.exceptions import AirflowFailException
from airflow.models import Variable
from airflow.operators.python import get_current_context

ROWS = (
    ("O1", 30),
    ("O2", 40),
    ("O3", 50),
)
CONTRACT_TOTAL = 120

# Hai cấu hình cố ý trong lab để học điều tra và sửa rule.
QUALITY_RULES = {
    "quality_misconfigured_v1": 121,
    "quality_fixed_v2": 120,
}
RULE_VARIABLE = "lab_investigation_quality_rule"


def json_bytes(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def digest(value):
    return hashlib.sha256(json_bytes(value)).hexdigest()


def log_event(event, **fields):
    context = get_current_context()
    ti = context["ti"]
    payload = {
        "event": event,
        "dag_id": ti.dag_id,
        "run_id": context["dag_run"].run_id,
        "task_id": ti.task_id,
        "map_index": ti.map_index,
        "attempt": ti.try_number,
        **fields,
    }
    logging.getLogger(__name__).info(
        "INVESTIGATION_LAB %s",
        json.dumps(payload, sort_keys=True),
    )


def variable_or_none(key):
    value = Variable.get(key, default_var=None)
    return None if value is None else json.loads(value)


def expected_artifact(request):
    content = {
        "input_snapshot": request["input_snapshot"],
        "generation": request["generation"],
        "row_count": len(ROWS),
        "amount_total": sum(amount for _, amount in ROWS),
        "rows_digest": digest(ROWS),
    }
    return {
        **content,
        "artifact_id": "sha256:" + digest(content),
    }


with DAG(
    dag_id="investigation_recovery_lab",
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    max_active_tasks=2,
    is_paused_upon_creation=True,
    default_args={"retries": 0},
    tags=["training", "investigation", "recovery"],
) as dag:

    @task(multiple_outputs=False)
    def plan_request():
        context = get_current_context()
        run_id = context["dag_run"].run_id
        request = {
            "dataset": "orders_lab",
            "partition": "P01",
            "input_snapshot": "snapshot_v7",
            "generation": "g-" + digest(run_id)[:16],
            "run_id": run_id,
            "interval_start": context[
                "data_interval_start"
            ].isoformat(),
            "interval_end": context[
                "data_interval_end"
            ].isoformat(),
            "transform_version": "fixture_transform_v1",
            "contract_total": CONTRACT_TOTAL,
        }
        request["operation_key"] = digest(request)
        log_event(
            "REQUEST_PINNED",
            operation_key=request["operation_key"],
            input_snapshot=request["input_snapshot"],
            generation=request["generation"],
        )
        return request

    @task(multiple_outputs=False)
    def audit_input(request):
        actual = sum(amount for _, amount in ROWS)
        if len({order_id for order_id, _ in ROWS}) != len(ROWS):
            raise AirflowFailException("FIXTURE_ID_CONFLICT")
        if actual != request["contract_total"]:
            raise AirflowFailException("FIXTURE_CONTRACT_FAILED")

        log_event(
            "INPUT_AUDITED",
            operation_key=request["operation_key"],
            row_count=len(ROWS),
            amount_total=actual,
        )
        return {
            "status": "AUDITED",
            "input_snapshot": request["input_snapshot"],
            "amount_total": actual,
        }

    @task(multiple_outputs=False)
    def submit_or_reconcile(request):
        operation_key = request["operation_key"]
        registry_key = "lab_investigation_job_" + operation_key[:24]
        artifact = expected_artifact(request)
        receipt = variable_or_none(registry_key)

        if receipt is None:
            receipt = {
                "operation_key": operation_key,
                "external_job_id": "fake-job-" + operation_key[:16],
                "remote_state": "SUCCEEDED",
                "commit_state": "COMMITTED",
                "created_job_count": 1,
                "artifact": artifact,
            }
            Variable.set(registry_key, receipt, serialize_json=True)
            log_event(
                "FAKE_REMOTE_COMMITTED",
                registry_key=registry_key,
                external_job_id=receipt["external_job_id"],
                operation_key=operation_key,
                artifact_id=artifact["artifact_id"],
                amount_total=artifact["amount_total"],
            )
            # Crash gap có chủ đích sau receipt commit, trước return.
            raise AirflowFailException(
                "SIMULATED_ACK_LOSS_AFTER_COMMIT"
            )

        if (
            receipt.get("operation_key") != operation_key
            or receipt.get("remote_state") != "SUCCEEDED"
            or receipt.get("commit_state") != "COMMITTED"
            or receipt.get("created_job_count") != 1
            or receipt.get("artifact") != artifact
        ):
            raise AirflowFailException(
                "REMOTE_RECEIPT_REQUIRES_INVESTIGATION"
            )

        log_event(
            "REATTACHED_TO_COMMITTED_JOB",
            registry_key=registry_key,
            external_job_id=receipt["external_job_id"],
            operation_key=operation_key,
            artifact_id=artifact["artifact_id"],
        )
        return {
            "operation_key": operation_key,
            "external_job_id": receipt["external_job_id"],
            "artifact": artifact,
        }

    @task(multiple_outputs=False)
    def check_quality(request, result):
        if result["operation_key"] != request["operation_key"]:
            raise AirflowFailException("INPUT_OPERATION_MISMATCH")
        if result["artifact"] != expected_artifact(request):
            raise AirflowFailException("ARTIFACT_LINEAGE_MISMATCH")

        rule_version = Variable.get(
            RULE_VARIABLE,
            default_var="quality_misconfigured_v1",
        )
        if rule_version not in QUALITY_RULES:
            raise AirflowFailException("QUALITY_RULE_UNKNOWN")
        expected_total = QUALITY_RULES[rule_version]
        actual_total = result["artifact"]["amount_total"]
        log_event(
            "QUALITY_EVALUATED",
            rule_version=rule_version,
            artifact_id=result["artifact"]["artifact_id"],
            actual_total=actual_total,
            expected_total=expected_total,
            contract_total=request["contract_total"],
        )
        if (
            expected_total != request["contract_total"]
            or actual_total != expected_total
        ):
            raise AirflowFailException(
                "QUALITY_TOTAL_OR_RULE_MISMATCH"
            )

        return {
            "status": "PASSED",
            "rule_version": rule_version,
            "artifact_id": result["artifact"]["artifact_id"],
            "operation_key": request["operation_key"],
            "actual_total": actual_total,
        }

    @task(multiple_outputs=False)
    def publish(request, result, quality):
        artifact = result["artifact"]
        if (
            quality["status"] != "PASSED"
            or quality["operation_key"] != request["operation_key"]
            or result["operation_key"] != request["operation_key"]
            or quality["artifact_id"] != artifact["artifact_id"]
            or artifact != expected_artifact(request)
            or quality["actual_total"] != request["contract_total"]
            or quality["rule_version"] != "quality_fixed_v2"
        ):
            raise AirflowFailException("PUBLICATION_GATE_FAILED")

        publication_key = (
            "lab_investigation_publication_"
            + request["operation_key"][:24]
        )
        receipt = {
            "operation_key": request["operation_key"],
            "generation": request["generation"],
            "input_snapshot": request["input_snapshot"],
            "artifact_id": artifact["artifact_id"],
            "quality_rule": quality["rule_version"],
            "row_count": artifact["row_count"],
            "amount_total": artifact["amount_total"],
        }
        previous = variable_or_none(publication_key)
        if previous is not None and previous != receipt:
            raise AirflowFailException("PUBLICATION_CONFLICT")
        if previous is None:
            Variable.set(publication_key, receipt, serialize_json=True)

        log_event(
            "PUBLICATION_CONFIRMED",
            publication_key=publication_key,
            artifact_id=artifact["artifact_id"],
            amount_total=artifact["amount_total"],
            already_published=previous is not None,
        )
        return {
            "status": "PUBLISHED",
            "artifact_id": artifact["artifact_id"],
            "amount_total": artifact["amount_total"],
        }

    request_arg = plan_request()
    audit_input(request_arg)
    remote_result_arg = submit_or_reconcile(request_arg)
    quality_arg = check_quality(request_arg, remote_result_arg)
    publish(request_arg, remote_result_arg, quality_arg)
```

### 5.4. Giới hạn và lựa chọn có chủ đích

Fake receipt ghi SUCCEEDED/COMMITTED ngay lập tức để tạo crash gap dễ nhìn; không có process từ xa phải chờ hoặc cancel. Không diễn giải Variable đó như Spark native status.

Registry keys phân tách theo operation key của run. Rule Variable là global control config của lab, nên chỉ thực hiện một run điều tra tại một thời điểm. Ở production, pin/version rule config theo request/policy và quản lý thay đổi có audit, không dùng một mutable global Variable làm contract duy nhất.

P01 là partition label giả lập. Data interval vẫn được log để người học chọn đúng run; script không đọc dataset ngày lịch hoặc dùng `now()` để đổi input.

Code logs chỉ metadata/fixture totals được cho phép, không có credential hoặc dataset lớn. Nếu dùng data thật, counts/totals/IDs cũng cần access policy.

Publication trong lab dùng get-then-set tuần tự. Nó minh họa idempotency/conflict checking, không cung cấp transaction/concurrency protection production.

## 6. Lần chạy đầu: task failed sau fake remote commit

### 6.1. Chuẩn bị và trigger đúng một run

Trong môi trường lab:

1. Kiểm tra file DAG import được và chỉ sử dụng DAG ID lab.
2. Ở Admin → Variables, đặt `lab_investigation_quality_rule` thành `quality_misconfigured_v1` để bắt đầu đúng fixture lỗi. Giá trị này không là secret.
3. Unpause DAG lab.
4. Trigger đúng một manual run, ghi run_id.
5. Theo dõi graph/grid của chính run đó.

Có thể dùng CLI sau, ở lab đã được cấp quyền:

```bash
airflow dags list-import-errors
airflow dags unpause investigation_recovery_lab
airflow dags trigger --run-id incident_probe_01 investigation_recovery_lab
```

Nếu run_id đã tồn tại, không tạo thêm một tên mới chỉ để né lỗi. Xem lại run cũ và quyết định có đang tiếp tục cùng thí nghiệm hay cần một run độc lập.

Không dùng dag test/task test thay actual scheduled run để chứng minh UI clear/recovery lifecycle. Các công cụ local test có scope khác và không thay external/data evidence.

### 6.2. States kỳ vọng ở cuối lần đầu

| Task | Kỳ vọng |
|---|---|
| plan_request | success |
| audit_input | success, total 120 |
| submit_or_reconcile | failed với SIMULATED_ACK_LOSS_AFTER_COMMIT |
| check_quality | upstream_failed theo dependency |
| publish | upstream_failed theo dependency |

Scheduler có thể cần một khoảng thời gian cập nhật terminal states; kiểm tra actual thay vì yêu cầu mọi ô đổi ngay lập tức.

Nhánh audit thành công không làm DAG phục hồi. Nó chỉ xác nhận input fixture và sẽ là một upstream/independent result có thể giữ lại.

### 6.3. Dùng logs và receipt để kết luận

Trong log attempt lỗi của submit_or_reconcile, tìm event:

```text
FAKE_REMOTE_COMMITTED
external_job_id = fake-job-...
artifact_id = sha256:...
amount_total = 120
registry_key = lab_investigation_job_...
```

Sau đó xác minh Variable receipt đúng key được log, cùng operation key/input/generation và created_job_count 1. Không chọn receipt của run khác chỉ vì cùng total 120.

Kết luận của fixture:

```text
Airflow failed vì ACK loss mô phỏng
fake remote job đã SUCCEEDED
artifact COMMITTED và khớp request
không có bằng chứng cần tạo job mới
```

Trong production, một dòng log worker “committed” cần được đối chiếu sink/registry thật. Lab receipt đóng vai bằng chứng đó để thực hành, không chứng minh mọi adapter có semantics tương đương.


## 7. Khắc phục lần 1: reconcile rồi clear đúng nhánh

### 7.1. Xác định phạm vi chạy lại

Sau khi đã xác minh fake receipt COMMITTED và input/output khớp, tập tasks cần chạy lại trong **chính run_id đang điều tra**:

```text
submit_or_reconcile
check_quality
publish
```

Giữ:

```text
plan_request
audit_input
```

Không clear plan_request chỉ để “cho sạch”: request/snapshot/generation của nó đang hợp lệ và là input để reconcile cùng operation. audit_input độc lập đã thành công, không bị kết quả wrapper làm invalid.

submit_or_reconcile vẫn cần chạy lại vì task phải ghi nhận kết quả/recreate output handoff sau lỗi ACK. Lần này nó đọc receipt và reattach, không tạo fake job mới.

### 7.2. Clear trong UI theo exact run và preview

Ở Grid/Graph của run đã ghi:

1. Chọn task submit_or_reconcile của đúng run.
2. Mở Clear task instances.
3. Chọn downstream nếu UI hỗ trợ để gồm check_quality/publish.
4. Tắt past/future/upstream và các mở rộng không cần thiết.
5. Xem preview; chỉ chấp nhận đúng ba task instances của run đó, map_index=-1.
6. Xác nhận clear theo quyền lab và theo dõi scheduler đưa chúng chạy lại.

Nếu preview khác tập trên, quay lại điều chỉnh lựa chọn. Không dựa vào việc “đã click task này” để suy mọi filters đều đúng.

Clear đặt lại task instances để chúng có thể được thực thi theo dependencies; nó không rollback các side effects ngoài Airflow. [Rerun tasks](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/dag-run.html#re-run-tasks).

Không dùng only-failed nếu nó làm bỏ các downstream upstream_failed cần chạy lại. State failed và upstream_failed không là cùng một giá trị.

Nếu run ở failed, kiểm tra UI clear action cho run được hoạt động lại theo semantics deployment. Không tạo run mới chỉ vì downstream chưa chạy ngay; xem state/dependencies trước.

### 7.3. Điều kỳ vọng sau clear

submit_or_reconcile log:

```text
REATTACHED_TO_COMMITTED_JOB
external_job_id vẫn cùng fake-job-...
artifact_id vẫn cùng sha256:...
```

Receipt created_job_count vẫn 1. Request input_snapshot vẫn snapshot_v7 và generation không đổi.

Sau đó check_quality thực sự chạy và fail với QUALITY_TOTAL_OR_RULE_MISMATCH:

```text
actual_total = 120
expected_total = 121
contract_total = 120
rule_version = quality_misconfigured_v1
```

publish bị chặn. Đây là sự cố thứ hai được mở ra sau khi sự cố wrapper đã được phục hồi. Không kết luận reconcile thất bại chỉ vì toàn DAG chưa success.

## 8. Khắc phục lần 2: sửa quality rule, không chạy compute lại

### 8.1. Phân biệt dữ liệu sai và rule config sai

Input fixture có O1=30,O2=40,O3=50, tổng120. audit_input và fake artifact cùng xác nhận120 với cùng snapshot/generation/artifact identity.

Rule v1 kỳ vọng121 trái contract 120. Trong lab, nguyên nhân là **cấu hình quality cố ý sai**, không phải thiếu một row amount 1.

Cách sửa được định nghĩa sẵn:

```text
lab_investigation_quality_rule:
  quality_misconfigured_v1 → quality_fixed_v2
```

Ở Admin → Variables của lab, đổi đúng Variable này. Ghi reason, rule version cũ/mới và evidence fixture 120. Không đổi receipt/input rows hoặc bỏ check.

Một incident thật cần xác định contract/business expected từ nguồn có thẩm quyền; không được thấy actual 120 rồi tùy tiện đổi expected cho bằng để task xanh. Lab đã cho contract 120 độc lập từ đầu.

### 8.2. Tập chạy lại nhỏ hơn

Sau khi sửa rule:

```text
clear:
  check_quality
  publish

giữ:
  plan_request
  audit_input
  submit_or_reconcile
```

Chọn task check_quality của **cùng run_id**, dùng downstream nếu phù hợp và preview đúng hai task instances. Tắt upstream/past/future; không mở rộng sang run khác.

Artifact của submit_or_reconcile đã hợp lệ và không đổi; chỉ evaluation/config quality thay phiên bản có chủ đích. Không submit remote job mới để kiểm tra một rule số học mới.

### 8.3. Kỳ vọng phục hồi hoàn tất

check_quality success:

```text
rule_version=quality_fixed_v2
actual_total=expected_total=contract_total=120
artifact_id khớp output đã reconcile
```

publish success, ghi publication receipt nhỏ đúng operation/generation/input/artifact và total 120. Không có fake job thứ hai.

Đối chiếu cuối:

| Bằng chứng | Điều kiện |
|---|---|
| Fake job receipt | Một job, SUCCEEDED/COMMITTED, đúng artifact |
| Request | Input snapshot/generation không đổi qua clears |
| Quality result | PASSED, rule_fixed_v2, đúng artifact 120 |
| Publication receipt | Total120, đúng operation và artifact |
| plan/audit attempts | Không bị chạy lại ngoài phạm vi đã chọn |
| publish state | Success sau gate thật, không mark-success thủ công |

Nếu chỉ thấy DAG xanh nhưng publication receipt thiếu/sai scope, chưa đạt mục tiêu phục hồi.

### 8.4. Idempotency của publish và reset lab

Nếu cần kiểm tra publish retry, chỉ clear publish của cùng run sau khi đã ghi bằng chứng. Code nhận cùng receipt làm no-op và log already_published=True, không cộng thêm 120.

Không xóa job receipt rồi clear submit của cùng run để “test lại”: code sẽ coi chưa có job và tạo lại tác động giả lập. Ở production, xóa operation ledger có thể phá idempotency.

Muốn một thí nghiệm độc lập, tạo run mới có run_id mới sau khi xác định mục tiêu; nó có operation/generation riêng và sẽ gặp lại ACK loss cố ý. Nếu rule Variable vẫn v2, quality stage ở run mới không còn lỗi v1. Ghi điều đó trong manifest thí nghiệm.

Dọn Variables chỉ theo keys lab của các runs đã kết thúc và sau khi không còn cần recovery evidence. Không delete toàn bộ Variables/metastore hoặc dọn keys theo prefix rộng trên deployment dùng chung.

## 9. CLI đọc trạng thái và giới hạn của clear theo ngày

### 9.1. Read-only commands theo run_id

Với run_id ví dụ incident_probe_01:

```bash
airflow tasks states-for-dag-run investigation_recovery_lab incident_probe_01
airflow tasks state investigation_recovery_lab submit_or_reconcile incident_probe_01
airflow tasks failed-deps investigation_recovery_lab publish incident_probe_01
```

Các lệnh giúp đọc states và unmet dependencies từ góc nhìn scheduler, không tự xác minh remote commit. API/flags được scope theo 2.10.5; kiểm tra --help trên deployment khác. [CLI task commands](https://airflow.apache.org/docs/apache-airflow/2.10.5/cli-and-env-variables-ref.html#tasks).

Nếu task mapped, cần map_index đúng khi command hỗ trợ. Regex task_id không tự chọn một mapped index chính xác.

Render/debug command có thể in templated values. Không xuất rendered fields hoặc env nếu có khả năng chứa secrets; chỉ đọc phần đã được phân loại an toàn.

### 9.2. Tại sao không đưa một lệnh clear theo ngày làm mặc định?

CLI tasks clear 2.10.5 hỗ trợ filters theo task regex/date range và các mở rộng upstream/downstream. Nó không có một đối số run_id positional giống states-for-dag-run trong cú pháp đó.

Một date range có thể chọn nhiều runs, nhất là manual runs. `--only-failed` cũng có thể không gồm upstream_failed downstream. Regex không neo có thể khớp nhiều task_ids ngoài ý định.

Vì bài yêu cầu exact run, hướng dẫn chính dùng UI run selection + preview. Nếu dùng API/automation, chọn endpoint/schema theo version và enumerate exact task instances trước khi mutation; không tự suy flags từ CLI của major version khác.

Một lệnh không có --yes có bước xác nhận của công cụ, nhưng confirmation không thay hiểu scope. Preview phải là concrete list đúng mục tiêu.

### 9.3. Không dùng bypass để che dependency lỗi

Các lệnh run/test/force/ignore-dependencies có scope khác scheduler replay bình thường. Chạy publish đơn lẻ với dependencies bị bypass có thể bỏ quality gate.

Task test có thể chạy code/side effects dù không ghi state như normal scheduling; không dùng trên task ghi dữ liệu thật như một read-only diagnostic.

Mark success thay metadata state, không thực hiện task hoặc tạo commit evidence. Chỉ dùng trong một quy trình recovery riêng có xác minh tác động bên ngoài tương đương và audit rõ; lab này không cần nó.

## 10. Một mô hình chọn phạm vi, không tự thao tác Airflow

### 10.1. Rules của model

Mô hình Python thuần dưới chỉ tính tập task_ids cần xem xét và kiểm tra preconditions. Không gọi API/CLI, không clear tasks và không chạy side effects.

Graph giống lab. Seeds là các output/control tasks invalid cần thực hiện lại; descendants cần rerun nếu dùng outputs/gates bị ảnh hưởng. Với graph phức tạp, decision phải xét artifact validity/branch/side effects chứ không mặc định clear mọi descendant.

### 10.2. Code tự chứa

```python
GRAPH = {
    "plan_request": {"submit_or_reconcile", "audit_input"},
    "submit_or_reconcile": {"check_quality"},
    "check_quality": {"publish"},
    "publish": set(),
    "audit_input": set(),
}

IN_FLIGHT = {
    "scheduled", "queued", "running",
    "up_for_retry", "up_for_reschedule", "deferred",
}


def affected_tasks(seeds):
    unknown = set(seeds) - set(GRAPH)
    if unknown:
        raise ValueError("Unknown recovery seed")
    result = set(seeds)
    queue = list(seeds)
    while queue:
        task_id = queue.pop()
        for child in GRAPH[task_id]:
            if child not in result:
                result.add(child)
                queue.append(child)
    return result


def plan_recovery(seeds, states, evidence):
    scope = affected_tasks(seeds)
    if any(states[task_id] in IN_FLIGHT for task_id in scope):
        raise ValueError("Stabilize/reconcile in-flight work first")
    if not evidence["input_snapshot_pinned"]:
        raise ValueError("Cannot preserve an unpinned input")
    if not evidence["external_outcome_known"]:
        raise ValueError("Remote outcome remains ambiguous")
    if not evidence["existing_artifact_verified"]:
        raise ValueError("Artifact validity not established")

    # Model không quyết định atomicity/idempotency của task code.
    if not evidence["rerun_protocol_reviewed"]:
        raise ValueError("Rerun side effects not reviewed")
    return sorted(scope)


if __name__ == "__main__":
    evidence = {
        "input_snapshot_pinned": True,
        "external_outcome_known": True,
        "existing_artifact_verified": True,
        "rerun_protocol_reviewed": True,
    }
    after_ack_loss = {
        "plan_request": "success",
        "audit_input": "success",
        "submit_or_reconcile": "failed",
        "check_quality": "upstream_failed",
        "publish": "upstream_failed",
    }
    first = plan_recovery(
        {"submit_or_reconcile"},
        after_ack_loss,
        evidence,
    )
    assert set(first) == {
        "submit_or_reconcile", "check_quality", "publish",
    }
    assert "plan_request" not in first
    assert "audit_input" not in first

    after_quality_failure = {
        **after_ack_loss,
        "submit_or_reconcile": "success",
        "check_quality": "failed",
    }
    second = plan_recovery(
        {"check_quality"},
        after_quality_failure,
        evidence,
    )
    assert set(second) == {"check_quality", "publish"}

    ambiguous = {**evidence, "external_outcome_known": False}
    try:
        plan_recovery(
            {"submit_or_reconcile"},
            after_ack_loss,
            ambiguous,
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Ambiguous outcome was accepted")

    still_running = {
        **after_ack_loss,
        "submit_or_reconcile": "running",
    }
    try:
        plan_recovery(
            {"submit_or_reconcile"},
            still_running,
            evidence,
        )
    except ValueError:
        pass
    else:
        raise AssertionError("In-flight work was accepted")

    print("ACK_LOSS_SCOPE", first)
    print("QUALITY_FIX_SCOPE", second)
```

### 10.3. Model output là đề xuất để review

Boolean evidence trong code do test giả lập cấp; chúng không phải bằng chứng được query tự động. Production planner không được nhận một request `external_outcome_known=True` rồi coi đã kiểm tra remote job.

Model chưa xử lý mapped indices, retries tự động đang đến hạn, cross-DAG dependencies, notifications, depends_on_past hoặc outputs đã được consumer khác đọc. Cần review scope/effect thực tế trước mutation.

Nếu input/transform thay đổi và artifact cũ không còn hợp lệ, scope có thể phải bắt đầu upstream hơn hoặc dùng run/generation mới. Mục tiêu là đủ đúng, không phải luôn clear ít task nhất bất kể semantics.


## 11. Điều tra DAG chậm bằng timeline

### 11.1. Một microcase thời gian độc lập

Đây là timeline giả lập khác, không phải log đã chạy của DAG lab:

| UTC cùng ngày giả lập | Sự kiện |
|---|---|
| 08:00:00 | Task đủ dependencies/scheduled |
| 08:01:00 | Được queued tới executor |
| 08:05:00 | Worker bắt đầu execution |
| 08:05:10 | Submit remote job |
| 08:07:00 | Remote job bắt đầu compute |
| 08:10:00 | Remote output commit thành công |
| 08:11:00 | Wrapper fail vì mất ACK/không xác nhận được kết quả |

Phân rã:

```text
scheduler/admission trước queue: 60 giây
queue tới worker:             240 giây
wrapper chuẩn bị submit:       10 giây
remote queue:                 110 giây
remote compute tới commit:    180 giây
sau commit tới wrapper fail:   60 giây

tổng: 660 giây = 11 phút
worker execution span: 360 giây = 6 phút
```

Nếu chỉ nhìn task duration6 phút rồi tối ưu SQL, đã bỏ qua5 phút trước worker start. Trong case này, worker queue 240 giây lớn hơn remote compute 180 giây, nhưng cần biết nguyên nhân queue trước khi đổi capacity.

Sau commit08:10, wrapper fail08:11 không chứng minh data failed. Phần phục hồi vẫn phải query job/commit như quy trình đã học.

### 11.2. Khi scheduled/queued là phần lớn độ trễ

Kiểm tra:

- Run/DAG/task concurrency caps.
- Pool capacity, used/queued slots, pool_slots của task.
- Worker queues/routing và workers thực sự consume queue.
- Executor backlog, scheduler health, metadata DB latency.
- Task image/code/permissions trên worker.
- Những workload backfill đang giữ capacity.
- Queue timeout hoặc state change từ scheduler/operator khác.

Nếu task xin pool_slots3 trong pool2, tăng worker không làm nó vừa. Nếu không có worker ở queue, tăng pool không sửa routing. Nếu task chưa đủ dependency, clear trạng thái có thể chỉ đưa nó về cùng điểm chờ.

Một queued task có thể bị scheduler đánh fail khi quá queue timeout trong scope cấu hình. Xem scheduler/executor logs cùng task state; không đợi một application traceback chưa bao giờ có.

### 11.3. Khi sensor/deferred chiếm phần lớn elapsed

Xác minh điều kiện nguồn cụ thể: input snapshot/cut/partition nào, đã commit/readable chưa, schema và quyền đúng không. Một sensor chỉ chờ “file tồn tại” có thể thấy file cũ hoặc chưa hoàn tất.

Với reschedule, xem cadence, poke duration, timeout tổng và scheduler lag. Với deferred, xem triggerer heartbeat/capacity/errors và operator/provider support.

Không thay sensor bằng sleep cố định để “chắc đủ thời gian”. Điều kiện readiness chậm hoặc sai cần sửa ở contract/nguồn/permissions, không chỉ delay.

Một task đã submit remote job rồi defer có thể vẫn chiếm tài nguyên hệ đích. Worker rảnh không có nghĩa cluster/warehouse rảnh; resource accounting phải theo lifecycle remote work.

### 11.4. Khi remote queue hoặc compute là bottleneck

Remote queue dài gợi ý compute resource admission/quota/fairness của cluster/warehouse. Spark stages chậm có thể liên quan skew, partitioning, shuffle, IO hoặc memory; dbt model/query chậm cần xem query plan/input volume/warehouse metrics.

Task wrapper logs chỉ một phần. Dùng external ID để mở đúng driver/job/query/invocation, không tìm application theo display name có thể trùng.

Không tăng Airflow concurrency khi hệ đích đã throttle/queue nặng mà chưa đo. Điều đó có thể tăng in-flight workload, retry storm và làm tail latency xấu hơn.

Nếu một partition/input snapshot lớn hơn bình thường, so cùng grain và version. Không so duration của ngày ít rows với backfill nhiều tháng rồi kết luận engine hỏng.

### 11.5. Khi worker mất hoặc logs thiếu

Task logs có thể nằm local/remote theo log handler. Chưa thấy remote log có thể do upload delay, quyền storage, worker log serving hoặc process chết trước khi flush. Không có log không đồng nghĩa task chưa có side effects.

Xem worker/container events, heartbeat, exit reason và scheduler state transitions. Giữ external operation key để query remote ngay cả khi worker log mất.

Không sửa trực tiếp metadata DB state để làm UI khớp cảm giác. Dùng các hành động/API được Airflow hỗ trợ, có scope và audit sau khi biết thực tế.

## 12. Chọn phạm vi rerun trong các trường hợp thường gặp

### 12.1. Output hợp lệ, chỉ handoff lỗi

Như ACK loss của lab: giữ input và remote artifact; rerun wrapper ở chế độ find/reattach/reconcile, cùng consumers bị chặn.

Không xóa output để buộc job chạy lại nếu mục tiêu chỉ là khôi phục orchestration handoff.

### 12.2. Quality rule config được sửa trên cùng artifact

Như stage 2: rerun quality task với rule version được phê chuẩn và downstream gates/publication. Giữ compute khi input/output không đổi và vẫn readable.

Nếu quality thất bại vì output sai do transform, cần sửa transform rồi recompute artifact/generation, sau đó chạy lại checks và downstream. Không đổi expected chỉ để pass.

### 12.3. Transform code hoặc input snapshot thay đổi

Clear historical task thường chạy code hiện được deployment cung cấp; không tự phục hồi binary/image/project revision cũ. Ghi rõ code version và pin runtime khi muốn replay kết quả cũ.

Nếu dùng input/code mới, tạo generation mới hoặc scoped rebuild theo protocol. Rerun downstream từ artifact cũ có thể không còn hợp lệ.

Một bảng mutable bị overwrite trong lúc incident có thể làm “giữ upstream success” không còn an toàn. Cần verify artifact version/retention, không chỉ task state.

### 12.4. Partial output hoặc concurrent writer

Trước rerun, xác định staging nào thuộc attempt, cái gì đã committed/published và writer/job nào còn sống.

Chỉ cleanup phần có ownership rõ và được biết chưa publish. Một old worker có thể tiếp tục ghi sau lease expiry; fencing/version/transaction contract phải chặn stale commit ở hệ đích.

Pool hoặc max_active_runs không là lock toàn hệ thống cho partition. Manual jobs/DAG khác có thể ghi cùng table dù Airflow run đang ở trạng thái failed.

### 12.5. Mapped task và bước tổng hợp

Nếu một mapped shard lỗi, có thể rerun đúng map_index khi task/partition độc lập và protocol hỗ trợ. Sau đó rerun reducer/quality/publication tiêu thụ tập shards phù hợp nếu chúng bị invalid.

Không chỉ clear regex task_id rồi mặc nhiên chọn một index. Preview phải hiện task instances/map indices đúng.

Nếu một merge/publish không idempotent đã success trước khi incident được phát hiện, phải xét version/side effects trước khi chạy lại. Minimal scope cần đủ tất cả affected consumers, kể cả ngoài DAG nếu chúng đã đọc output sai.

### 12.6. Notifications và side effects ngoài dữ liệu

Rerun downstream có thể gửi email/webhook/export hoặc cập nhật một hệ ngoài. Chúng cũng cần stable identity/idempotency hoặc một recovery plan riêng.

Không clear mọi descendants một cách mù vì graph có thể chứa side effects đã hoàn tất. Lab chỉ có fake publication nên tập ba/hai tasks rõ; production graph phải đánh giá từng output.

Nếu cần reissue publication/event, dùng publication identity/version và consumers dedup, không tạo một “giao dịch mới” chỉ vì retry kỹ thuật.

## 13. Bản ghi điều tra và kiểm chứng sau phục hồi

### 13.1. Viết kết luận có chứng cứ

Một bản ghi ngắn có thể gồm:

```text
Affected scope:
  dag/run/interval/task/map_index/code revision

Observed:
  task failed tại attempt nào
  external job/commit state gì
  input/output artifacts nào

Cause:
  nguyên nhân đã được chứng minh
  điều còn chưa rõ được ghi riêng

Fix:
  config/code/permission/resource nào đã đổi
  version cũ/mới và lý do

Rerun:
  exact task instances đã preview
  artifacts được giữ và tác động dự kiến

Validation:
  job count/identity
  required checks/quality evidence
  publication/current output
  latency/backlog và bất thường còn lại
```

Trong lab, cause 1 là ACK loss mô phỏng sau commit; fix 1 là reconcile. Cause2 là quality rule 121 trái contract 120; fix 2 chọn quality_fixed_v2. Không ghi “Spark chậm” khi chưa chạy Spark thật.

### 13.2. Kiểm tra dữ liệu cùng scope với run

Sau rerun, so dataset/partition/input snapshot/output generation và quality evidence. Total120 của một run khác không chứng minh run đang phục hồi đã đúng.

Xem duplicate jobs/commits, stale revisions và orphan work. Một current total đúng có thể vẫn che một job trùng tiêu tốn tài nguyên hoặc publication history conflict.

Nếu công bố lại cumulative totals, consumer replacement theo key/version; không cộng total trước và sau replay. Nếu output là delta, protocol khác cần stable delta identity và exactly-once application theo thiết kế.

### 13.3. Kiểm tra vận hành sau fix

Đối chiếu:

- Task/runs đang active có còn bị treo không?
- Retry/backlog/queue age đã giảm hay chỉ đẩy lỗi sang lần sau?
- Remote jobs cũ đã terminal/cancel/reconcile chưa?
- Worker/pool/triggerer/warehouse health có khớp hypothesis?
- Required quality checks thật sự chạy/pass, không skip?
- Downstream consumer đã đọc generation được công nhận chưa?

Không kết thúc incident chỉ vì clear xong và ô task đổi success. Điều kiện hoàn tất phải bao gồm output và tác động bên ngoài cần phục hồi.

### 13.4. Từ incident thành kiểm thử hồi quy

Các tests đáng giữ:

```text
remote commit → mất ACK → retry không submit trùng
quality evidence sai artifact → publish bị chặn
stale publication tới sau revision mới → current không lùi
worker timeout nhưng remote running → reconcile trước resubmit
missing immutable input → không fallback latest/empty
clear plan scope → không chạm independent branch/run khác
```

Model test hữu ích cho quyết định scope, còn integration test cần execution service/storage/Airflow thật. Không viết một test chỉ assert task màu xanh mà không quan sát commit/job identity.

Fix nên nhắm nguyên nhân: durable external correlation, timeout đủ nghĩa, resource admission, snapshot pin hoặc correct quality config. Tăng retry/timeout chung cho mọi lỗi chỉ làm symptom lâu xuất hiện hơn nếu semantics vẫn sai.


## 14. Bài tập tự làm

Dùng DAG lab, fixture O1/O2/O3 và timeline giả lập của bài. Không tạo thêm giao dịch hoặc dùng dữ liệu từ run khác để thay các con số.

### Bài 1 — Chốt identity và đọc state

Một task publish hiển thị upstream_failed, không có log compute riêng. submit_or_reconcile failed ở attempt 1 nhưng fake receipt cho biết COMMITTED.

Liệt kê identities cần ghi trước khi điều tra/clear. Vì sao không kết luận publish application bị lỗi? State failed của wrapper có đủ chứng minh remote job failed không?

### Bài 2 — Điều tra ACK loss

Lần đầu log FAKE_REMOTE_COMMITTED có amount_total 120 và receipt created_job_count 1.

Nêu những trường cần đối chiếu giữa request, receipt và output để xác minh cùng operation. Sau xác minh, chọn tasks cần chạy lại và tasks phải giữ. Lần wrapper chạy tiếp nên log gì, job ID/count có đổi không?

### Bài 3 — Sửa quality có căn cứ

check_quality log actual 120, expected 121, contract 120 và rule quality_misconfigured_v1.

Nguyên nhân học tập là gì? Cần sửa Variable/rule nào? Có nên thêm row amount 1, sửa receipt, mark quality success hoặc clear compute để tạo total 121 không?

Chọn scope clear lần 2 và bằng chứng final publication.

### Bài 4 — Preview recovery scope

Mô hình graph có nhánh audit_input độc lập. So hai seeds:

- submit_or_reconcile.
- check_quality.

Tính affected set của mỗi seed. Nếu external_outcome_known=False hoặc task seed vẫn running, có nên thực hiện clear ngay không?

Vì sao affected descendants chỉ là đề xuất, chưa đủ tự động an toàn cho graph production có notifications/delta exports?

### Bài 5 — Phân tích DAG chậm

Dùng timeline08:00–08:11:

1. Tính scheduler/admission, worker queue, remote queue, compute-to-commit, worker execution và total elapsed.
2. Nếu chỉ tối ưu compute 180 giây, đã bỏ qua những phần nào?
3. Wrapper failed sau remote commit cần recovery khác gì một job chưa submit?
4. Tăng Airflow concurrency có luôn giảm độ trễ không khi remote queue đang dài?

### Bài 6 — Chọn công cụ đọc và mutation

Trong scope 2.10.5:

- Lệnh nào đọc mọi task states theo run_id?
- failed-deps trả thông tin gì?
- Vì sao tasks clear theo date range cần đặc biệt cẩn thận với nhiều manual runs?
- Vì sao --only-failed có thể bỏ downstream upstream_failed?
- Task test/force/mark-success có thay scheduler replay và commit evidence không?

Nêu bước preview cần có trước clear trong UI của exact run.

### Bài 7 — Remote outcome chưa rõ

Spark job còn running khi Airflow task đã timeout. Một operator đề nghị xóa output partition và retry submit với operation key mới.

Nêu rủi ro và plan thích hợp: external identity, reattach/cancel/reconcile, partial/committed output và resource accounting. Nếu input snapshot/code đã thay đổi, nên coi rerun đó là cùng replay hay một generation mới?

### Bài 8 — Báo cáo phục hồi và tests

Viết một bản kết luận ngắn cho lab sau hai lần khắc phục, gồm nguyên nhân, exact scope, dữ liệu giữ nguyên, job count và publication total.

Chọn ba failure-injection tests quan trọng để tránh tái diễn. Những bằng chứng nào ngoài task success cần kiểm tra trước khi tuyên bố phục hồi hoàn tất?

## 15. Tự đối chiếu

### Đáp án 1

Cần dag_id, exact run_id/data scope, task_id, map_index, attempt, code revision, input snapshot/output generation, operation key, external job ID và artifact/publication identity.

publish upstream_failed cho biết dependency/trigger rule chặn nó; nó có thể chưa chạy application code. Không có log compute riêng không tự là lỗi log backend.

Wrapper failed chỉ mô tả task instance. Fake job có thể đã SUCCEEDED và artifact COMMITTED. Cần query/đối chiếu external/data evidence trước khi rerun side effects.

### Đáp án 2

Đối chiếu operation_key, input_snapshot snapshot_v7, generation của run, expected fixture artifact ID/digest, row_count 3, amount_total 120, remote_state SUCCEEDED, commit_state COMMITTED và created_job_count 1.

Scope lần 1:

```text
submit_or_reconcile
check_quality
publish
```

Giữ plan_request và audit_input. Chọn đúng run/map_index trong preview, không past/future/upstream.

Wrapper lần tiếp theo đọc receipt, xác minh rồi log REATTACHED_TO_COMMITTED_JOB. External fake-job ID và artifact ID không đổi, job count vẫn 1. Không có compute/job mới chỉ vì ACK đầu bị mất.

### Đáp án 3

Rule v1 cố ý kỳ vọng121 trong khi contract độc lập và fixture đều120. Sửa lab_investigation_quality_rule thành quality_fixed_v2, có ghi bằng chứng/rule version.

Không sửa rows/receipt để ép 121, không mark-success và không clear compute hợp lệ. Incident thật cần contract có thẩm quyền trước khi sửa expected; bài đã cung cấp contract 120 từ đầu.

Scope lần 2 chỉ check_quality và publish. Giữ plan/audit/submit success.

Final evidence: quality PASSED với rule_v2 trên đúng artifact 120; publication receipt cùng operation/generation/snapshot/artifact, total 120; một fake job; không chạy lại nhánh độc lập.

### Đáp án 4

```text
seed submit_or_reconcile:
  submit_or_reconcile, check_quality, publish

seed check_quality:
  check_quality, publish
```

Remote outcome chưa rõ thì phải reconcile trước khi khẳng định replay an toàn. Task đang running hoặc có automatic retry pending cần ổn định/đối soát lifecycle trước, tránh hai attempts/remote jobs chồng nhau.

Production descendants có thể gồm side effects đã hoàn tất, mapped shards, consumers ngoài DAG hoặc outputs không idempotent. Graph closure không tự xác minh ownership/commit/retry semantics, nên cần review từng output và exact instances.

### Đáp án 5

Timeline:

```text
08:00→08:01: scheduler/admission60 giây
08:01→08:05: worker queue240 giây
08:05→08:05:10: prepare10 giây
08:05:10→08:07: remote queue110 giây
08:07→08:10: compute/commit180 giây
08:10→08:11: postcommit/ACK wait60 giây

total660 giây=11 phút
worker execution360 giây=6 phút
```

Tối ưu compute bỏ qua scheduler/worker/remote queue, chuẩn bị và postcommit. Trong case, worker queue 240 lớn hơn compute 180; cần kiểm tra capacity/routing/pools thay vì chỉ SQL.

Sau commit mà ACK mất, reconcile/trả ref đã có có thể phù hợp. Nếu chắc chưa submit/chưa side effects, retry submit cùng request theo protocol có thể hợp lý.

Tăng concurrency khi remote đã queue/throttle có thể tăng tải/chờ và retries; không bảo đảm giảm latency.

### Đáp án 6

Dùng:

```text
airflow tasks states-for-dag-run <dag_id> <run_id>
```

failed-deps cho unmet scheduling dependencies của task instance từ góc nhìn scheduler, không query remote job commit.

CLI clear 2.10.5 lọc theo date range/regex/options; một ngày có thể có nhiều manual runs. UI exact run + preview phù hợp bài hơn. --only-failed không tự đồng nghĩa mọi downstream bị chặn, vì upstream_failed là state khác.

Task test có scope khác normal scheduling và có thể thực thi side effects mà không normal state handling. Force/bypass có thể bỏ dependencies. Mark-success không chạy code/tạo commit evidence.

Preview phải liệt kê đúng run_id/task_ids/map_indices, không có upstream/independent branch/past/future ngoài scope và phải xét job/output effects trước xác nhận.

### Đáp án 7

Job còn running có thể tiếp tục ghi. Xóa partition hoặc submit key mới có thể phá output đang commit hoặc tạo concurrent writer/job trùng.

Plan phù hợp:

```text
giữ operation/external identity
→ query job và output/transaction state
→ reattach/poll hoặc cancel có xác nhận theo policy
→ giữ remote resource accounting khi job còn sống
→ chỉ cleanup staging có ownership rõ và chưa publish
→ retry/rebuild khi contract đã biết an toàn
```

Caller timeout không tự cancel remote work. New operation key không là cách sửa ambiguity; nó có thể biến một retry kỹ thuật thành tác động nghiệp vụ mới.

Nếu input/code thay đổi, đó là recompute với semantics/generation mới hoặc một scoped rebuild đã định, không tự là replay cùng snapshot/code cũ. Code deployed hiện tại cũng cần được pin/ghi trong evidence.

### Đáp án 8

Một kết luận mẫu:

“Run lab được điều tra gặp ACK loss mô phỏng sau khi fake job đã SUCCEEDED/COMMITTED. Đã đối chiếu request/receipt/artifact và clear đúng submit_or_reconcile, check_quality, publish trong cùng run; plan_request/audit_input được giữ. Wrapper reattach cùng job/artifact, count 1. Quality tiếp tục phát hiện rule_v1 expected 121 trái contract 120; đã sửa sang quality_fixed_v2 rồi clear chỉ quality/publish. Kết quả publication 120 trên cùng snapshot_v7/generation, không tạo job mới và không mark-success.”

Kết luận này là mẫu expected; chỉ ghi như actual sau khi tự chạy và có evidence.

Ba tests có thể ưu tiên:

1. Commit rồi mất ACK: retry/find/reattach không tạo job/commit thứ hai.
2. Wrong quality artifact/rule: publication bị chặn, không xanh vì status string đơn lẻ.
3. Stale writer/publication hoặc remote job sống sau timeout: current không lùi, resource/job identity được reconcile.

Ngoài task success, kiểm tra external job IDs/counts/states, input/output artifact lineage, required quality evidence, publication/current totals và queue/retry/orphan backlog. Lưu exact recovery scope/code/config versions để người khác có thể đánh giá lại kết luận.
