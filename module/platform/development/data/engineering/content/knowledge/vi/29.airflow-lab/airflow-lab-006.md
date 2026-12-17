# Thiết lập pool, giới hạn DAG run và cơ chế chờ để backfill không chiếm hết tài nguyên của lịch hằng ngày

## 1. Mục tiêu là giữ chỗ cho công việc cần chạy đúng kỳ

Backfill thường có nhiều công việc đã đủ điều kiện chạy cùng lúc. Nếu tất cả dùng chung worker queue và tài nguyên warehouse/Spark mà không có ngân sách, lịch hằng ngày có thể xếp sau hàng trăm tasks lịch sử.

Tăng priority cho daily tasks chỉ giải quyết một phần. Khi mọi slots đã bị tasks backfill đang chạy giữ, priority không tự dừng chúng để nhường chỗ. Sensor chờ dữ liệu cũng có thể chiếm worker dù chưa thực hiện compute hữu ích.

Bài thực hành phối hợp ba lớp:

```text
Pool:
  cấp ngân sách dùng một tài nguyên theo nhóm tasks

DAG/task concurrency:
  giới hạn số runs và tasks đang được cho chạy

Cơ chế chờ:
  đợi dependency mà không giữ worker/compute không cần thiết
```

Trong module **DATA_ENGINEERING**, pattern này áp dụng cho Spark applications, dbt invocations, tải warehouse, đọc API và tác vụ quality/backfill trong lakehouse. Giới hạn Airflow phải phản ánh tài nguyên thực, không chỉ số process scheduler nhìn thấy.

Phạm vi API là **Apache Airflow 2.10.5**. Bài có DAG lab đầy đủ dùng compute giả lập và một mô hình Python thuần để tính expected behavior. Chưa thực thi các chương trình khi soạn; mọi timelines số là kỳ vọng theo giả định, không là benchmark Airflow.

## 2. Tình huống học tập và ngân sách

### 2.1. Các tài nguyên giả lập

Giả sử một deployment lab dành riêng:

| Thành phần | Capacity giả định |
|---|---:|
| Worker execution slots có thể chạy đồng thời | 8 |
| Compute warehouse/Spark tương đương | 6 units |
| Daily compute được dành | 4 units |
| Backfill compute được phép dùng | 2 units |
| Daily control/wait pool | 1 slot |
| Backfill control/wait pool | 1 slot |

Một compute task lab tiêu thụ 1 unit và thực hiện đúng một công việc đồng bộ tới khi kết thúc. Không có child requests/jobs còn chạy sau task success. Không có DAG khác dùng các tài nguyên này.

Các giả định đó cần giữ khi đọc phép tính6+2=8. Trong hệ thật, workers khác cấu hình, có overhead và workloads khác; pool chỉ là admission accounting, không đo CPU/RAM thật.

### 2.2. Hai workloads

**Daily DAG:**

- Lịch @daily, catchup=False.
- max_active_runs=1.
- max_active_tasks=4.
- Bốn compute shards, mỗi shard giả lập 20 giây.
- Một readiness sensor và một bước verify summary.
- Compute vào daily pool 4.

**Backfill DAG:**

- Cũng có timetable @daily để xác định intervals lịch sử.
- DAG được tạo paused, không tự bật catchup hàng loạt.
- max_active_runs=2.
- max_active_tasks=2 tính trên các runs của DAG.
- Mỗi interval có bốn compute shards, mỗi shard giả lập 60 giây.
- Compute vào backfill pool 2.
- Sensor reschedule chờ mốc giả lập 45 giây từ lúc run bắt đầu.

Thời gian45 giây chỉ tạo một dependency giả lập để quan sát state chờ. Nó không là bằng chứng source snapshot đã ready trong production.

### 2.3. Vì sao tách daily và backfill DAG trong lab?

Một DAG có max_active_runs 2 nhưng đang có hai runs lịch sử chờ dependency có thể chưa có chỗ cho run daily mới. Task priority không tự giải phóng active-run admission đã bị lịch sử chiếm.

Hai DAG riêng cho phép đặt run/task caps và pool routes độc lập:

```text
orders_daily_pool_lab
    → daily compute4 + daily control1

orders_backfill_pool_lab
    → backfill compute2 + backfill control1
```

Để tránh hai bản logic business trôi khác nhau, production có thể dùng cùng shared implementation/operator/config factory. Lab cũng dùng một factory tạo hai graphs.

Tách DAG không tự ngăn ghi trùng cùng partition. Output generation/ownership và publication vẫn cần contract riêng. Lab không ghi warehouse nên tập trung vào admission và quan sát.

### 2.4. Bảo đảm có điều kiện của thiết kế

Nếu mọi compute operations đều được accounting đúng:

```text
daily in-flight compute <= 4
backfill in-flight compute <= 2
tổng compute <= 6
```

Backfill không thể mượn4 daily pool slots đang rỗi. Đây là reservation cứng theo route trong lab, chấp nhận khả năng compute idle khi không có daily work.

Hai pools4 và2 không có parent pool chung. Chúng không tự “biết” cùng warehouse capacity6; điều kiện tổng đúng vì người thiết kế phân ngân sách và mọi writers tuân thủ. Thêm một DAG dùng default_pool gọi cùng warehouse sẽ phá giả định.

Reservation này bảo vệ capacity ở lớp đã mô hình hóa. Nó chưa bảo đảm daily bắt đầu trong chính xác0 giây hoặc không bị lỗi nguồn/network/scheduler.

## 3. Hiểu đúng từng loại giới hạn

### 3.1. Pool và pool_slots

Airflow pool giới hạn nhóm task instances dùng chung một ngân sách slots. `pool_slots` là trọng số mỗi task yêu cầu; khi không đủ slots, task chờ admission. [Pools Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/administration-and-deployment/pools.html).

Một pool 6 với heavy task weight 2 chỉ nhận tối đa 3 heavy tasks cùng lúc. Một task yêu cầu pool_slots 7 trong pool 6 không vừa dù chỉ có một task; đó là cấu hình không thể admit, không phải cần tăng priority.

Pool slots không là worker slots. Task weight 2 có thể dùng một worker process nhưng bị tính 2 units tài nguyên đích. Ngược lại, một task weight 1 có thể tự tạo nhiều external queries nếu code không giữ contract.

Một task không đồng thời được gắn hai pools thông thường để tạo quota phân cấp. Muốn áp global resource cap và quota theo workload, cần partition budgets như lab hoặc cơ chế admission/limiter khác có thiết kế rõ.

### 3.2. max_active_runs giới hạn runs, không giới hạn từng request

DAG max_active_runs kiểm soát số active runs theo cơ chế scheduler/job tương ứng. Mỗi run có thể chứa nhiều tasks.

```text
max_active_runs=2
mỗi run có100 parallel tasks
    ≠ chỉ2 compute tasks
```

Với backfill CLI của phạm vi 2.10.5, cần dùng timetable và kiểm chứng caps từ actual run states; không copy flags của Airflow 3 vào bài. Code backfill runner có xử lý max_active_runs theo DAG/timetable trong scope này. [Backfill runner 2.10.5](https://raw.githubusercontent.com/apache/airflow/2.10.5/airflow/jobs/backfill_job_runner.py).

Manual triggers, multiple launch paths và version changes cần được kiểm tra theo deployment. Đừng dựa vào một cap run để thay resource pool bắt buộc của mọi task.

### 3.3. max_active_tasks tính trên toàn DAG qua các runs

Trong scope 2.10.5, `max_active_tasks` là tổng số task instances chạy đồng thời của DAG trên các runs, không phải mỗi run được một ngân sách riêng. [Configuration reference](https://airflow.apache.org/docs/apache-airflow/2.10.5/configurations-ref.html#max-active-tasks-per-dag).

Backfill DAG lab có max_active_runs 2 và max_active_tasks 2:

```text
tối đa2 active runs theo admission
tổng running tasks của DAG được giới hạn2
không phải2 runs ×2 tasks =4 mặc định
```

Sensors đang poke và verify tasks cũng là task instances cần xét, không chỉ compute. Khi sensor reschedule, worker/running state có lifecycle khác; active DAG run vẫn chưa kết thúc.

Một task-level cap như `max_active_tis_per_dag` chỉ giới hạn instances của **cùng task_id** qua runs. Nếu DAG có 4 task_ids khác nhau, đặt cap 1 cho từng task_id chưa thành cap 1 của toàn DAG.

### 3.4. Executor capacity và queues là một lớp khác

Có pool slot nhưng không có worker thì task vẫn chờ. Có worker nhưng pool hết thì cũng chờ. Concurrency thực là giao các điều kiện admission, không là tổng các caps.

Một `queue` name không tự tạo dedicated worker capacity. Với executor hỗ trợ queues, cần workers thật consume queues cùng quotas/routing phù hợp. Executor khác có semantics khác; không ghi queue string rồi gọi là đã dành worker.

Lab giả định 8 execution slots dùng cho hai DAG. Production nhiều workloads có thể cần worker/queue isolation, orchestration quotas hoặc capacity planning ngoài pool.

### 3.5. Priority không là preemption/reservation

Priority giúp chọn công việc khi tài nguyên có thể admit; nó không tự lấy slot từ task đang chạy. `weight_rule="absolute"` làm priority effective khớp số đã đặt, tránh graph size làm weight downstream thay đổi ý nghĩa. [Priority weights của Airflow 2.10.5](https://raw.githubusercontent.com/apache/airflow/2.10.5/docs/apache-airflow/administration-and-deployment/priority-weight.rst).

Lab đặt daily priority 100 và backfill10 như một hint, nhưng reservation thật đến từ pools/routes/caps. Nếu dùng chung một pool 6, sáu backfill tasks đã chạy trước vẫn có thể giữ hết pool khi daily tới.

Không dùng priority làm cam kết latency cứng hoặc công bằng tuyệt đối. Scheduler batching, executor và các giới hạn khác vẫn ảnh hưởng dispatch.

## 4. Chờ dependency mà không giữ compute

### 4.1. Tách wait trước compute admission

```text
wait_for_input ở control pool
    → compute_shards ở compute pool
    → verify ở control pool
```

Không cho sensor dùng chính daily compute pool trong khi chưa làm compute, trừ khi nó thực sự đại diện một resource đang được giữ theo contract.

Một sensor chờ file chưa tới không cần giữ warehouse permit. Một operator đã submit Spark job rồi chờ job xong có thể cần giữ remote-job accounting dù worker được nhường; hai trường hợp khác nhau.

### 4.2. poke và reschedule

Sensor `poke` giữ worker trong toàn thời gian chờ; `reschedule` chỉ dùng worker khi kiểm tra rồi trả lại worker giữa các lần checks. [Sensors Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/sensors.html).

Lab dùng poke_interval 15 giây để quan sát nhanh trong môi trường nhỏ. Đây không là khuyến nghị poll 15 giây cho hàng nghìn sensors; cadence ngắn tạo scheduler/metadata/source request overhead.

Poke callable phải nhanh và có IO timeout nếu gọi nguồn thật. Reschedule không giúp nếu một poke block vô hạn.

### 4.3. Wait timeout và per-poke execution timeout

Lab đặt:

```text
sensor timeout = 180 giây
execution_timeout = 10 giây cho một execution/poke
retries = 0
soft_fail = False
```

Với reschedule sensor, timeout là ngân sách chờ tới khi điều kiện thành công; execution_timeout giới hạn mỗi execution. Vượt sensor timeout có semantics riêng, không được coi như poll chưa tới rồi lặp vô hạn. [Task timeouts](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/tasks.html#timeouts).

Các số dùng để lab fail hữu hạn, không là deadline end-to-end của cả DAG. Queue delay, compute, verify và retries nếu thêm cần tính riêng.

### 4.4. Deferrable là lựa chọn khi operator hỗ trợ

Deferrable operators có thể nhường worker và dùng triggerer cho phần chờ. Cần triggerer, operator/provider hỗ trợ và kiểm tra pool accounting của deferred tasks. Một PythonOperator thường không có phép biến thành deferrable chỉ bằng thêm sleep/async.

Lab chính dùng reschedule để không cần viết trigger riêng. Phần sau sẽ phân biệt readiness wait với wait remote job, nơi include_deferred có thể quan trọng.


## 5. Chuẩn bị deployment lab và pools

### 5.1. Điều kiện môi trường

Cần có Airflow 2.10.5 với metadata DB và executor hỗ trợ nhiều task executions đồng thời. SQLite/SequentialExecutor hoặc máy chỉ chạy 1 task không thể chứng minh daily/backfill cùng tiến triển theo thiết kế.

Scheduler/executor/worker cần cùng nhìn thấy DAG code. Dành 8 slots khả dụng cho bài lab và bảo đảm không có workloads khác tranh tài nguyên này khi đo. Không cần database nghiệp vụ, dbt hoặc Spark thật vì compute task chỉ giả lập thời gian làm việc.

Nếu chạy trong deployment dùng chung, chọn pool names chỉ dành lab và được cấp quyền quản trị. Bài không yêu cầu sửa default_pool, global parallelism hoặc worker capacity của production.

Trước khi tăng capacity, xác định máy/cluster có thực sự đủ tài nguyên. Config số 8 không tạo ra CPU/RAM/remote quota.

### 5.2. Tạo bốn pools

Các lệnh sau để người học chạy trong CLI của **môi trường lab được cấp quyền**, mỗi dòng là một lệnh độc lập:

```bash
airflow pools set lab_daily_compute 4 "Reserved compute budget for daily lab"
airflow pools set lab_backfill_compute 2 "Bounded compute budget for backfill lab"
airflow pools set lab_daily_control 1 "Daily readiness and verification"
airflow pools set lab_backfill_control 1 "Backfill readiness and verification"
```

Nếu tên đã có, `pools set` cập nhật cấu hình pool đó; chỉ dùng tên lab do mình quản lý. Không thay pool của workload khác.

Xem lại:

```bash
airflow pools list
```

Đối chiếu đủ 4 pool names/capacities. CLI pool syntax và include-deferred được ghi trong reference 2.10.5. [CLI pools](https://airflow.apache.org/docs/apache-airflow/2.10.5/cli-and-env-variables-ref.html#pools).

Cả bốn pools ở lab chính không cần include_deferred vì không có deferrable task; reschedule khác deferred. Khi thêm operator deferrable, phải đánh giá lại theo tài nguyên được accounting.

## 6. Một file tạo hai DAG đầy đủ

### 6.1. Nội dung file lab

Người học đặt code dưới vào một file DAG riêng, ví dụ `resource_budget_lab.py` trong môi trường lab. Bài không tự tạo/triển khai file đó.

Các durations giả lập có chủ đích:

```text
daily ready delay0, compute20 giây/shard
backfill ready delay45, compute60 giây/shard
4 shards/run, check values1+2+3+4=10
```

`time.sleep` ở compute dùng để giữ compute/worker slot như một operation đồng bộ đang thực hiện. Nó không được dùng thay readiness wait; sensor thực hiện readiness giả lập riêng.

```python
from __future__ import annotations

from datetime import timedelta
import json
import logging
import time

import pendulum
from airflow import DAG
from airflow.exceptions import AirflowFailException
from airflow.operators.python import PythonOperator
from airflow.sensors.python import PythonSensor
from airflow.utils import timezone

SENSOR_MODE = "reschedule"
SHARDS = tuple(range(4))


def simulated_ready(dag_run, ready_after_seconds):
    if dag_run.start_date is None:
        return False

    ready_at = dag_run.start_date + timedelta(
        seconds=ready_after_seconds
    )
    return timezone.utcnow() >= ready_at


def compute_shard(workload, shard, work_seconds, **context):
    dag_run = context["dag_run"]
    start = timezone.utcnow()
    generation = f"{workload}:{dag_run.run_id}"

    logging.getLogger(__name__).info(
        "LAB_COMPUTE_START %s",
        json.dumps({
            "workload": workload,
            "dag_id": dag_run.dag_id,
            "run_id": dag_run.run_id,
            "shard": shard,
            "at": start.isoformat(),
        }, sort_keys=True),
    )

    # Chỉ mô phỏng một operation đồng bộ chiếm 1 compute unit.
    # Không có remote job còn chạy sau khi hàm return.
    time.sleep(work_seconds)

    end = timezone.utcnow()
    result = {
        "workload": workload,
        "generation": generation,
        "shard": shard,
        "check_value": shard + 1,
        "interval_start": context["data_interval_start"].isoformat(),
        "interval_end": context["data_interval_end"].isoformat(),
        "started_at": start.isoformat(),
        "finished_at": end.isoformat(),
    }
    logging.getLogger(__name__).info(
        "LAB_COMPUTE_END %s",
        json.dumps({
            "workload": workload,
            "run_id": dag_run.run_id,
            "shard": shard,
            "at": end.isoformat(),
        }, sort_keys=True),
    )
    return result


def verify_run(workload, **context):
    dag_run = context["dag_run"]
    ti = context["ti"]
    task_ids = [f"compute_{shard}" for shard in SHARDS]
    pulled = ti.xcom_pull(task_ids=task_ids)
    results = list(pulled) if pulled is not None else []
    if len(results) != len(SHARDS):
        raise AirflowFailException("MISSING_SHARD_SUMMARIES")

    generation = f"{workload}:{dag_run.run_id}"
    expected_start = context["data_interval_start"].isoformat()
    expected_end = context["data_interval_end"].isoformat()

    seen = set()
    for result in results:
        if not isinstance(result, dict):
            raise AirflowFailException("INVALID_SHARD_SUMMARY")
        shard = result.get("shard")
        if (
            shard not in SHARDS
            or shard in seen
            or result.get("workload") != workload
            or result.get("generation") != generation
            or result.get("interval_start") != expected_start
            or result.get("interval_end") != expected_end
            or result.get("check_value") != shard + 1
        ):
            raise AirflowFailException("SHARD_CONTRACT_MISMATCH")
        seen.add(shard)

    check_total = sum(result["check_value"] for result in results)
    if seen != set(SHARDS) or check_total != 10:
        raise AirflowFailException("CHECK_TOTAL_MISMATCH")

    logging.getLogger(__name__).info(
        "LAB_RUN_VERIFIED workload=%s run_id=%s generation=%s check_total=%s",
        workload, dag_run.run_id, generation, check_total,
    )
    return {
        "status": "VERIFIED",
        "workload": workload,
        "generation": generation,
        "check_total": check_total,
    }


def make_lab_dag(
    dag_id,
    workload,
    compute_pool,
    control_pool,
    max_runs,
    max_tasks,
    ready_delay,
    work_seconds,
    priority,
    end_date=None,
):
    with DAG(
        dag_id=dag_id,
        start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
        end_date=end_date,
        schedule="@daily",
        catchup=False,
        max_active_runs=max_runs,
        max_active_tasks=max_tasks,
        is_paused_upon_creation=True,
        default_args={
            "retries": 0,
            "depends_on_past": False,
            "weight_rule": "absolute",
        },
        tags=["training", "resource-budget", workload],
    ) as dag:
        wait = PythonSensor(
            task_id="wait_for_input",
            python_callable=simulated_ready,
            op_kwargs={"ready_after_seconds": ready_delay},
            mode=SENSOR_MODE,
            poke_interval=15,
            timeout=180,
            execution_timeout=timedelta(seconds=10),
            soft_fail=False,
            pool=control_pool,
            pool_slots=1,
            priority_weight=priority,
            do_xcom_push=False,
        )

        shards = []
        for shard in SHARDS:
            task = PythonOperator(
                task_id=f"compute_{shard}",
                python_callable=compute_shard,
                op_kwargs={
                    "workload": workload,
                    "shard": shard,
                    "work_seconds": work_seconds,
                },
                pool=compute_pool,
                pool_slots=1,
                priority_weight=priority,
                execution_timeout=timedelta(minutes=3),
                show_return_value_in_logs=False,
            )
            shards.append(task)

        verify = PythonOperator(
            task_id="verify_run",
            python_callable=verify_run,
            op_kwargs={"workload": workload},
            pool=control_pool,
            pool_slots=1,
            priority_weight=priority,
            execution_timeout=timedelta(seconds=20),
            show_return_value_in_logs=False,
        )

        wait >> shards >> verify
    return dag


daily_lab = make_lab_dag(
    dag_id="orders_daily_pool_lab",
    workload="daily",
    compute_pool="lab_daily_compute",
    control_pool="lab_daily_control",
    max_runs=1,
    max_tasks=4,
    ready_delay=0,
    work_seconds=20,
    priority=100,
)

backfill_lab = make_lab_dag(
    dag_id="orders_backfill_pool_lab",
    workload="backfill",
    compute_pool="lab_backfill_compute",
    control_pool="lab_backfill_control",
    max_runs=2,
    max_tasks=2,
    ready_delay=45,
    work_seconds=60,
    priority=10,
    end_date=pendulum.datetime(2026, 1, 4, tz="UTC"),
)
```

### 6.2. Chỉ materialize một tập summaries đã có bound

`verify_run` chuẩn hóa output pull nhiều task IDs thành list để không phụ thuộc nó là list vật lý hay một sequence lazy của API. Tập chỉ có 4 summaries nhỏ nên chi phí có bound rõ.

Không áp cách này cho hàng triệu mapped task outputs hoặc dataset lớn. Task identity/generation/interval và check_value đều được xác minh trước khi tính total 10.

### 6.3. Readiness của lab không phải readiness của dữ liệu

`simulated_ready` dùng run.start_date cộng delay để test lifecycle sensor, không nói input partition đã commit. Khi thay bằng nguồn thật:

```text
kiểm tra đúng dataset/interval/snapshot
AND commit status/readability
AND progress/checks theo contract
```

Không dùng một file `latest` bất kỳ hoặc sleep 45 giây làm điều kiện đủ cho production.

Poke task không giữ compute pool. Nó chỉ dùng control slot/worker trong lần check ngắn. Backfill run vẫn active trong lúc chờ, nên max_active_runs 2 giới hạn số runs đang mở ngay cả khi worker rảnh.

### 6.4. Output lab nhỏ và không có tác động nghiệp vụ

Mỗi compute chỉ trả summary nhỏ; verify đọc4 summaries rồi kiểm tra total 10 và scope của chính run. Không chuyển dataset qua XCom, không gọi Spark/dbt hoặc ghi bảng.

Generation có workload/run_id để tách các run trong log/summary; production cần generation/commit authority theo contract dữ liệu. Tên trong lab không là lock chống writer khác.

Không dùng leaf task `all_done` luôn success để che failures upstream. Verify ở đây dùng default all_success và chỉ success khi đủ summaries hợp lệ.


## 7. Chạy thí nghiệm Airflow theo từng bước

### 7.1. Kiểm tra import và cấu hình trước

Trong môi trường lab, sau khi file DAG đã được phân phối:

```bash
airflow dags list-import-errors
airflow dags list
airflow pools list
```

Đối chiếu 2 DAG IDs, pool names và caps trong code/UI. Lệnh list có thể hiển thị DAGs khác của môi trường; chỉ thao tác các IDs lab được giao quyền.

DAGs tạo paused là để người học chủ động bắt đầu. Không có lệnh trong tài liệu được tự chạy trên máy người dùng.

`airflow dags test` hoặc chạy riêng Python function hữu ích cho một số kiểm tra logic, nhưng không chứng minh cạnh tranh pool/worker của scheduler thật. Thí nghiệm reservation cần scheduler/executor thật cùng các concurrent runs.

### 7.2. Bắt đầu lịch sử nhỏ có bound

Backfill CLI 2.10.5 chạy phạm vi lịch sử theo timetable. Dùng đúng DAG lịch sử của lab, giới hạn ba ngày:

```bash
airflow dags backfill orders_backfill_pool_lab --start-date 2026-01-01 --end-date 2026-01-03
```

Chạy lệnh ở một terminal của lab và giữ CLI job runner sống theo deployment. Không dùng các flags bypass dependencies, mark-success, reset-dagruns hoặc một pool override cho thí nghiệm này.

DAG backfill được giữ paused đối với lịch scheduler tự động; CLI backfill có job runner riêng. Quan sát actual run/task states để xác nhận phạm vi và limits theo version/deployment, không suy chỉ từ số ngày trong lệnh.

Với @daily UTC trong fixture, mục tiêu là các logical dates 01,02,03 tháng 01, mỗi interval một ngày. Kiểm tra data_interval_start/end trong log/UI trước khi coi đó là phạm vi dữ liệu thật.

CLI scoped2.10.5 ở đây khác backfill command/API của các major versions khác. Không thêm một flag `--max-active-runs` từ ví dụ Airflow 3 mà không kiểm tra `airflow dags backfill --help` của bản đang dùng. [CLI backfill 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/cli-and-env-variables-ref.html#backfill).

Nếu ba runs đã success từ một lần lab trước, CLI có thể không tạo cùng thí nghiệm pending như ban đầu. Dùng state/history đã có để hiểu kết quả; nếu muốn rerun, chọn quy trình clear/reset có scope trong môi trường lab sau khi biết side effects. Bài không yêu cầu xóa DB hoặc reset hàng loạt.

### 7.3. Cho daily vào khi backfill đã bận

Khi backfill đã tới compute và pool lab_backfill_compute đang dùng 2 slots, unpause daily DAG:

```bash
airflow dags unpause orders_daily_pool_lab
```

Với catchup=False và lịch có interval đã kết thúc, scheduler có thể tạo run daily mới nhất. Quan sát run đó trước; nếu đã có một run đủ mục tiêu thì không cần trigger thêm.

Nếu cần tạo một manual probe có ID riêng trong lab:

```bash
airflow dags trigger --run-id daily_probe_01 orders_daily_pool_lab
```

Đừng tạo hàng chục manual probes để “tăng tải”. Daily max_active_runs 1 là một lớp admission, nhưng mục tiêu chỉ cần một daily run cạnh tranh với backfill.

Manual run có data interval theo timetable/manual semantics của Airflow; kiểm tra actual interval. Probe ở bài không ghi dữ liệu nghiệp vụ, nên không lấy manual context đó làm một production backfill request mặc định.

### 7.4. Quan sát cần thấy

| Quan sát | Kỳ vọng có điều kiện |
|---|---|
| Backfill compute running | Không vượt 2 units của pool, mỗi task1 slot |
| Daily compute running | Không vượt 4 units của pool |
| Tổng compute của hai nhóm | Không vượt 6 trong giả định không có bypass/orphan |
| Backfill wait giữa pokes | State up_for_reschedule, worker được nhường |
| Daily control task | Không phải chờ backfill chiếm daily control pool |
| Verify một run | Tổng check_value10, đúng generation/interval |
| Backfill active runs | Theo cap 2 và semantics runner/timetable |
| Daily active runs | Theo cap 1 và admission của deployment |

Không yêu cầu daily shard phải start đúng cùng một timestamp. Scheduler ticks, worker dispatch và available capacity ảnh hưởng độ trễ thực.

Nên ghi thời điểm daily đủ dependency, scheduled/queued/running và compute start/end. “DAG được trigger lúc X” khác “compute đủ điều kiện lúc X”; sensor/queue đều có thể ở giữa.

### 7.5. Không dùng một exact timeline làm assertion Airflow

Backfill có ba runs × bốn shards =12 compute tasks, tổng work 720 task-seconds. Với compute cap 2:

```text
lower bound chỉ riêng compute = 720 / 2 = 360 giây
```

Đây là lower bound trong mô hình không overhead, không là elapsed cam kết. Wait readiness45, run admission, verify, scheduling và lựa chọn tasks giữa runs có thể làm lâu hơn.

Daily có 4 shards ×20=80 task-seconds. Nếu cả 4 được admit cùng lúc, compute span lý tưởng 20 giây. Nếu executor chỉ đủ 2 slots khả dụng hoặc config khác chặn, span dài hơn.

Không SUM mọi task durations rồi gọi là DAG elapsed khi tasks chạy song song. Cũng không lấy lower bound 360 làm số đo backfill đã chạy.

### 7.6. Dừng thí nghiệm đúng scope

Sau khi đã có evidence, pause daily DAG để tránh tạo thêm schedule trong lab:

```bash
airflow dags pause orders_daily_pool_lab
```

Pause ngăn lịch/admission theo semantics Airflow, không là remote cancel protocol cho mọi task đang chạy. Với lab compute sleep, tasks hiện có có thể hoàn tất; không cần kill mù.

Không giảm pool xuống0 như một cách “thu hồi ngay” resources từ tasks đã chạy. Thay capacity ảnh hưởng admission mới, không tự làm resource đang in-flight biến mất.

Không xóa pools khi vẫn còn DAGs/tasks tham chiếu mà chưa có cleanup plan. Ghi actual outcomes và các config đã dùng để thí nghiệm có thể được giải thích lại.

## 8. Mô hình đối chiếu reservation và priority

### 8.1. Tình huống riêng, nhỏ và xác định

Mô hình này tách khỏi durations/waits của DAG ở trên để nhìn riêng tác dụng reservation:

```text
6 backfill tasks:
  eligible tại t=0
  mỗi task60 giây

4 daily tasks:
  eligible tại t=5
  mỗi task20 giây

compute capacity =6
mọi task weight1
worker capacity đủ
không preemption, retries, readiness wait hoặc overhead
daily priority cao hơn backfill khi cùng chọn một slot rảnh
```

So hai policies:

- Shared6: cả hai nhóm dùng chung 6 slots, không quota riêng.
- Reserved4+2: daily tối đa4, backfill tối đa 2, tổng vẫn không quá6.

Daily priority cao không thể dừng6 backfill tasks đã bắt đầu ở t=0 trong Shared6.

### 8.2. Code Python thuần, không sleep

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Job:
    name: str
    workload: str
    ready_at: int
    duration: int


JOBS = [
    Job(f"B{i}", "backfill", 0, 60) for i in range(6)
] + [
    Job(f"D{i}", "daily", 5, 20) for i in range(4)
]


def simulate(quotas):
    total_capacity = 6
    now = 0
    pending = list(JOBS)
    running = []  # (finish_at, Job)
    starts = {}
    finishes = {}
    trace = []

    while pending or running:
        still_running = []
        for finish_at, job in running:
            if finish_at <= now:
                finishes[job.name] = finish_at
            else:
                still_running.append((finish_at, job))
        running = still_running

        while len(running) < total_capacity:
            usage = {
                workload: sum(
                    job.workload == workload
                    for _, job in running
                )
                for workload in ("daily", "backfill")
            }
            candidates = [
                job for job in pending
                if job.ready_at <= now
                and usage[job.workload] < quotas[job.workload]
            ]
            if not candidates:
                break

            # Daily priority cao hơn chỉ khi có capacity để admit.
            candidates.sort(
                key=lambda job: (
                    0 if job.workload == "daily" else 1,
                    job.name,
                )
            )
            job = candidates[0]
            pending.remove(job)
            starts[job.name] = now
            running.append((now + job.duration, job))

        usage = {
            workload: sum(
                job.workload == workload
                for _, job in running
            )
            for workload in ("daily", "backfill")
        }
        assert sum(usage.values()) <= total_capacity
        assert all(
            usage[workload] <= quotas[workload]
            for workload in usage
        )
        trace.append((now, dict(usage)))

        if not pending and not running:
            break

        future_events = [
            finish_at for finish_at, _ in running
            if finish_at > now
        ] + [
            job.ready_at for job in pending
            if job.ready_at > now
        ]
        if not future_events:
            raise RuntimeError("No progress: impossible admission config")
        now = min(future_events)

    return {
        "starts": starts,
        "finishes": finishes,
        "trace": trace,
    }


def workload_metrics(result, workload):
    selected = [job for job in JOBS if job.workload == workload]
    return {
        "max_queue_wait": max(
            result["starts"][job.name] - job.ready_at
            for job in selected
        ),
        "finished_at": max(
            result["finishes"][job.name] for job in selected
        ),
    }


if __name__ == "__main__":
    shared = simulate({"daily": 6, "backfill": 6})
    reserved = simulate({"daily": 4, "backfill": 2})

    assert workload_metrics(shared, "daily") == {
        "max_queue_wait": 55,
        "finished_at": 80,
    }
    assert workload_metrics(reserved, "daily") == {
        "max_queue_wait": 0,
        "finished_at": 25,
    }
    assert workload_metrics(shared, "backfill")["finished_at"] == 60
    assert workload_metrics(reserved, "backfill")["finished_at"] == 180

    for label, result in [("shared", shared), ("reserved", reserved)]:
        print(label)
        print("daily", workload_metrics(result, "daily"))
        print("backfill", workload_metrics(result, "backfill"))
        print("trace", result["trace"])
```

### 8.3. Expected results và đánh đổi

| Metric mô hình | Shared6 | Reserved4+2 |
|---|---:|---:|
| Backfill bắt đầu tại 0 | 6 tasks | 2 tasks |
| Daily compute bắt đầu | 60 | 5 |
| Daily queue wait lớn nhất | 55 giây | 0 giây |
| Daily kết thúc | 80 | 25 |
| Backfill kết thúc | 60 | 180 |

Reservation làm backfill chậm hơn trong mô hình để giữ capacity cho daily. Trong khoảng0–5, daily slots có thể rỗi mà backfill không mượn; đó là chi phí của isolation cứng.

Các số không là actual Airflow scheduler latency và không tính sensors/queues/remote calls. Model chứng minh một lập luận admission nonpreemptive, không mô phỏng mọi state của Airflow.

Nếu cần dùng capacity rỗi cho backfill mà vẫn bảo đảm daily latency, phải thiết kế borrowing/preemption/admission window có bound và kiểm thử riêng. Airflow priority một mình không tự thực hiện cơ chế đó.


## 9. Thí nghiệm biến thể có kiểm soát

### 9.1. Poke so với reschedule

Trong một bản copy lab với DAG IDs khác, có thể so sensor chờ 45 giây:

```text
A: mode="poke"
B: mode="reschedule"
```

Với poke, một execution chứa cả quá trình kiểm tra/chờ, nên phải tăng `execution_timeout` đủ bao trùm thời gian chờ hữu ích, ví dụ 200 giây trong lab. Không giữ execution_timeout 10 rồi kết luận poke “không hoạt động”: nó sẽ timeout trước khi readiness45 giây tới.

Với reschedule, mỗi execution/poke ngắn được chặn10 giây, còn sensor timeout 180 kiểm soát khoảng chờ tổng theo semantics sensor. Đừng so hai cấu hình có timeout khác ý nghĩa rồi chỉ báo một số duration.

Quan sát state/worker usage:

| Cách chờ | Giữa checks |
|---|---|
| poke | Task tiếp tục giữ worker |
| reschedule | Task up_for_reschedule, worker được nhường |
| deferrable, khi operator hỗ trợ | Task deferred, phần chờ ở triggerer |

Lab có control pool backfill 1, nên ngay cả poke một sensor cũng không cho mọi sensor chiếm 8 workers. Đó là một lớp bảo vệ khác. Muốn minh họa worker starvation từ8 poke sensors, cần một **microcase độc lập** có routing/control capacity cho phép8 sensors; không gắn kết quả đó cho cấu hình lab chính.

Reschedule giảm worker idle, không làm source ready sớm hơn và không tự tăng max_active_runs. Hai active backfill runs cùng chờ vẫn có thể ngăn run thứ ba được mở.

### 9.2. Shared pool với priority cao

Để kiểm tra nonpreemption trên Airflow thật, dùng một biến thể có IDs/pools riêng trong lab:

```text
compute pool chung6
backfill max_active_tasks6
backfill max_active_runs2
daily priority100
backfill priority10
các compute tasks vẫn1 slot
```

Đợi6 backfill compute tasks thực sự đang chạy rồi mới cho daily đủ dependency. Quan sát daily phải chờ compute pool trống dù priority cao hơn.

Chỉ đổi tên pool sang chung 6 nhưng vẫn để backfill max_active_tasks 2 sẽ không tạo case 6 backfill tasks chiếm pool. Cần giữ đầy đủ assumptions của thí nghiệm, không chỉ một tham số.

Không chạy biến thể chung 6 cùng lab reservation dùng chính tài nguyên compute 6 mà không có admission chung: hai bộ pool độc lập có thể cộng vượt capacity thật. Thực hiện từng thí nghiệm hoặc dùng capacity tách biệt đã cấp.

### 9.3. Weighted slots cho tác vụ nặng

Trong một microcase riêng, warehouse budget6:

```text
heavy task: pool_slots2
light task: pool_slots1

2 heavy +2 light =6 units
3 heavy          =6 units
3 heavy +1 light =7 units → không vừa
```

Nếu daily cần 4 units và backfill được 2 units, một heavy backfill weight 2 dùng hết backfill budget, nên chỉ 1 heavy chạy cùng lúc.

Không tăng pool backfill từ 2 lên 4 mà giữ daily 4 rồi vẫn hứa tổng≤6. Pools không có parent cap tự động; thay quota phải tính lại ngân sách.

Weight là ước lượng admission, không đo RAM/CPU tự động. Hiệu chỉnh bằng metrics của warehouse/Spark và kiểm soát fan-out bên trong task.

### 9.4. Hạ giới hạn DAG không thu hồi công việc đang chạy

Đặt max_active_runs thấp hơn giúp giảm run admission tương lai theo cơ chế scheduler, nhưng tasks/jobs đã chạy không tự bị preempt.

Tương tự, giảm pool slots khi usage đang cao không hủy queries. Nó có thể làm không còn admission mới tới khi usage giảm. Cần quan sát actual states thay vì coi capacity field là số remote jobs đang sống tức thời.

Nếu muốn dừng backfill có kiểm soát, ngừng tạo/admit work mới, theo dõi tasks hiện tại, cancel/reconcile remote jobs theo contract nếu thực sự cần. Không mark success mọi task để “giải phóng” nhanh mà mất bằng chứng dữ liệu.

## 10. Khi thay compute giả lập bằng dbt hoặc Spark

### 10.1. Pool phải bám lifecycle operation thật

Trong lab, task ngủ rồi kết thúc nên lifetime task trùng lifetime compute unit. Production thường khác:

```text
task submit Spark → task return job_id
    nhưng Spark application còn chạy

task submit dbt Cloud/service job → defer/wait
    nhưng warehouse queries còn chiếm capacity
```

Nếu pool slot được release ngay sau submit, pool chỉ giới hạn tốc độ submit đồng thời, không là cap số applications đang in-flight.

Cần một operator/admission design giữ remote resource permit tới completion/cancel được xác nhận, hoặc remote-job limiter/lease/registry do hệ thống quản lý. Chọn rõ ai accounting orphan jobs khi worker timeout.

### 10.2. include_deferred phải theo tài nguyên

Airflow 2.10.5 deferrable operators nhường worker và mặc định deferred tasks không tính pool slots, trừ khi pool được cấu hình include_deferred. [Deferrable operators và pool accounting](https://airflow.apache.org/docs/apache-airflow/2.10.5/authoring-and-scheduling/deferring.html).

Hai trường hợp:

| Deferred task | Có cần giữ compute pool permit? |
|---|---|
| Chưa submit gì, chỉ chờ source readiness | Thường không giữ compute permit; dùng control path |
| Đã submit remote job còn chạy | Cần accounting remote job; include_deferred hoặc limiter phù hợp |
| Đang poll một job đã hết tài nguyên và chỉ chờ metadata | Theo resource contract thực tế, không suy từ tên operator |

Nếu dùng pool remote-job quota, có thể tạo pool include_deferred theo CLI 2.10.5, ví dụ một tên lab khác:

```bash
airflow pools set --include-deferred lab_remote_backfill_jobs 2 "Remote jobs remain in flight while deferred"
```

Không thêm flag này cho mọi pool mà không xét semantics. Giữ permits cho sensor chưa có job có thể làm hết capacity vì chờ vô ích; không giữ permits cho job còn chạy có thể vượt quota.

Include_deferred cũng không giải quyết mọi crash gap nếu task state không còn phản ánh job thật. Cần durable external identity và reconciler.

### 10.3. dbt invocation cap khác warehouse query cap

Một dbt task có threads 4 có thể tạo nhiều queries trong warehouse. Pool task slots1 không tự tương đương1 query.

Có thể quy đổi weight theo ngân sách invocation, giới hạn threads hoặc dùng warehouse resource groups/query limits. Cần đo concurrency thực, không chỉ count Airflow tasks.

Backfill và daily phải dùng cùng tổng capacity policy ở warehouse/storage. Nếu mỗi nhóm có compute riêng nhưng cùng source API, source rate vẫn có thể thành bottleneck.

### 10.4. Task concurrency khác API rate

Bốn concurrent tasks gọi API với request ngắn có thể vượt quota requests/giây. Pool giới hạn in-flight theo task contract, không là distributed rate limiter.

Nếu dependency có cả rate quota và concurrency cap, cần limiter phù hợp shared scope. Một semaphore local mỗi worker không tự là global limit.

Retry của SDK và task cũng tăng calls. Backfill2 tasks với mỗi task 10 threads vẫn có thể tạo 20 requests nếu không có giới hạn bên trong. Cần đưa fan-out vào weight hoặc kiểm soát ở request layer.

### 10.5. Resource isolation không thay data correctness

Dù daily có capacity, nó vẫn có thể:

- Đọc input snapshot sai hoặc chưa commit.
- Ghi cùng partition với backfill không có version/ownership.
- Cộng hai generations của cumulative report.
- Retry append gây duplicate.
- Publish output khi required tests chưa pass.

Production cần stable interval/input/version, generation riêng, idempotent commit và controlled cutover. Pool chỉ xử lý admission của tasks tham gia, không là transaction lock của dataset.

Một thiết kế có thể cho backfill ghi generation mới rồi quality/reconcile trước khi công bố, để không tranh current daily output. Giới hạn tài nguyên và protocol publication phải được review cùng nhau.

## 11. Quan sát và chẩn đoán

### 11.1. Tách các loại thời gian

```text
run được tạo/eligible
    → chờ active-run admission nếu có
    → chờ dependency
    → task scheduled
    → chờ pool/executor/worker
    → compute chạy
    → verify/publish
```

Một DAG elapsed cao có thể do dependency chậm hoặc quota, không phải compute chậm. Một daily task “queued” có thể chờ worker chứ không phải daily pool.

Ghi thời điểm đủ dependency và actual start. Logs START/END của lab giúp dựng intervals compute; kết hợp UI/metadata/task state history để thấy admission/wait.

### 11.2. Metrics cần phân nhóm daily/backfill

| Metric | Câu hỏi |
|---|---|
| Daily queue age/freshness | Lịch hằng ngày có bị trễ tới dữ liệu người dùng không? |
| Pool used/queued slots theo group | Budget có được giữ đúng không? |
| Active runs và running tasks theo DAG | Cap nào đang chặn? |
| Poke duration/reschedule count | Wait có block worker hoặc poll quá nhiều không? |
| Triggerer capacity/errors nếu deferred | Cơ chế chờ event có khỏe không? |
| Remote applications/queries in-flight | Pool accounting có khớp tài nguyên thật không? |
| Retry/orphan/reconcile backlog | Có tải ẩn sau task fail không? |
| Backfill completed intervals/oldest backlog | Lịch sử có tiến triển hay bị starvation không? |
| Quality/publication conflicts | Cạnh tranh có ảnh hưởng output không? |

Một daily reservation tốt vẫn cần backfill progress budget; nếu backfill mãi không có cơ hội hoặc deadline ngày càng trễ, xem quota/fairness/work sizing. Không chỉ tối ưu daily bằng cách làm lịch sử không bao giờ chạy.

### 11.3. Vì sao task còn chờ dù pool có slots?

Kiểm tra theo bằng chứng:

```text
dependencies/trigger rules
DAG run state và max_active_runs
DAG/task concurrency
pool name/capacity/pool_slots
worker/executor/queue routing
scheduler health/metadata DB load
source readiness
remote-job limiter nếu có
```

Nếu task xin pool_slots 3 trong pool 2, không có amount worker nào sửa được cấu hình đó. Nếu queue không có worker consumer, tăng pool cũng không giúp.

Nếu tất cả backfill runs đang active nhưng chờ input, giảm compute durations không giúp readiness. Có thể cần run ordering, upstream fix hoặc bounded admission để không mở quá nhiều intervals chưa ready.

### 11.4. Đếm concurrency từ logs có boundary rõ

Mỗi task chạy trong interval [started_at,finished_at). Khi một task kết thúc đúng lúc task khác bắt đầu, không cộng cả hai như đang overlap suốt thời điểm đó.

Đối chiếu theo workload:

```text
daily peak <=4
backfill peak <=2
combined compute peak <=6
```

Đây là expected của lab compliant. Nếu logs chỉ ghi submission chứ không remote completion, task interval không đại diện remote resource interval; cần remote telemetry.

Không gọi max_active_runs 2 là observed compute2 nếu không xem tasks/pools. Active runs có thể chỉ chờ, còn compute tasks là một count khác.

### 11.5. Evidence tối thiểu sau lab

Lưu hoặc ghi lại bằng cách được phép:

```text
Airflow version/executor/worker capacity
DAG revisions + limits
pool names/capacities/include_deferred settings
run IDs/data intervals
sensor mode/timeouts
compute START/END trace
daily queue wait và peak concurrency đã đo
backfill interval progress
verify check_total10
limitations hoặc failures quan sát được
```

Bài chưa chạy lab nên không có actual values để điền thay người học. Expected chỉ là tiêu chuẩn đối chiếu; nếu actual khác, tìm cap/runtime assumption bị thay, không chỉnh số đo cho giống lý thuyết.

## 12. Quy tắc vận hành khi mở rộng backfill

### 12.1. Chia backlog thành phạm vi có bound

Bắt đầu bằng3 intervals như lab, quan sát health/queue/freshness, rồi mới tăng phạm vi theo dữ liệu thật. Một năm dữ liệu không cần biến thành hàng nghìn active runs cùng lúc.

Run admission giới hạn số cửa sổ công việc mở; task pool giới hạn compute. Metadata và planner/fan-out vẫn có chi phí dù tasks chưa chạy. Không tạo một mapped task cho mỗi record của dataset.

### 12.2. Dành capacity theo yêu cầu sản phẩm

Chọn daily 4/backfill 2 là policy học tập, không là tỷ lệ tối ưu chung. Hệ thật cần arrival rate, service time distribution, freshness requirement, source limits và resource measurements.

Hard reservation dễ giải thích nhưng có idle capacity. Shared pool dùng được nhiều capacity hơn khi daily rỗi nhưng có blocking nonpreemptive. Borrowing có thể là một thiết kế nâng cao, cần bound work duration/remote cancellation và khả năng thực thi thực tế.

### 12.3. Thay limits bằng một kế hoạch có thể kiểm chứng

Mỗi thay đổi cần trả lời:

```text
resource nào được bảo vệ?
cap áp ở task, request hay remote job?
mọi writers có tham gia không?
daily còn reservation/admission nào?
backfill backlog vẫn tiến triển không?
đã xử lý waiting/deferred/orphans chưa?
output vẫn đúng khi retry/concurrent writers không?
```

Nếu giảm backfill quota nhưng remote jobs cũ còn chạy, số in-flight không giảm ngay. Nếu tăng queue workers mà warehouse cap giữ nguyên, throughput compute có thể không tăng.

Không dùng một thao tác clear/mark-success để thay resource management. Recovery phải giữ task/data identity và bằng chứng commit theo contract.


## 13. Bài tập tự làm

Dùng các capacities và timelines giả lập trong bài. Không coi chúng là số đo hoặc cấu hình production đã được xác nhận.

### Bài 1 — Lập ngân sách và phạm vi bảo vệ

Lab có compute 6, daily pool 4, backfill pool 2, worker 8 và hai control pools 1.

1. Viết các bất đẳng thức compute concurrency.
2. Vì sao hai pools không tự tạo một parent/global pool?
3. Nếu một DAG khác dùng default_pool gọi cùng warehouse, điều gì không còn được bảo đảm?
4. Nếu chỉ có 4 worker slots thật, daily có luôn chạy đủ 4 compute cùng lúc khi backfill đang chạy2 không?

### Bài 2 — Đọc DAG limits

Backfill DAG có max_active_runs 2, max_active_tasks 2 và mỗi run 4 compute task_ids.

1. Có thể suy2 runs ×2 tasks =4 running tasks không?
2. Sensors đang chờ có làm active runs biến mất không?
3. Đặt max_active_tis_per_dag 1 cho mỗi compute task_id có tạo một cap 1 cho toàn DAG không?
4. Vì sao một DAG chung có thể làm daily bị chặn ở run admission dù daily priority cao?

### Bài 3 — Tính priority và reservation

Dùng model6 backfill tasks eligible 0, duration 60;4 daily tasks eligible 5, duration 20.

Tính daily start, max queue wait, daily finish và backfill finish cho Shared6 và Reserved4+2. Tại sao daily priority cao không sửa được case Shared6 sau khi backfill đã bắt đầu?

Nêu đánh đổi về idle capacity và tốc độ backfill.

### Bài 4 — Sensor mode và timeouts

Sensor lab chờ 45 giây, poke_interval 15, timeout 180, execution_timeout 10 trong mode reschedule.

1. Giữa checks task/worker ở trạng thái nào?
2. Nếu đổi mode poke mà giữ execution_timeout 10, vì sao thí nghiệm có thể fail trước readiness?
3. Deferrable có cần triggerer/operator hỗ trợ không?
4. Một sensor chưa submit remote job có nên giữ compute pool chỉ vì nó đang chờ không?

### Bài 5 — Weighted slots

Trong compute pool 6, heavy task weight 2 và light weight 1:

- Hai heavy cộng hai light có vừa không?
- Ba heavy cộng một light thì sao?
- Một backfill heavy weight 2 trong pool backfill 2 cho phép tối đa mấy heavy đồng thời?
- Task xin 3 slots trong pool 2 có được sửa bằng priority 1000 hoặc tăng workers không?

### Bài 6 — Thực hành và mức bằng chứng

Với DAG chính, backfill 3 intervals, mỗi interval4 shards×60 giây và compute cap 2:

1. Tính tổng task-seconds và lower bound compute span.
2. Có được gọi lower bound đó là actual elapsed không?
3. Daily4 shards×20 giây có ideal span bao nhiêu nếu được admit cùng lúc?
4. Vì sao chạy airflow dags test hoặc hàm compute riêng không đủ chứng minh reservation scheduler?
5. Cần ghi những gì để khẳng định lab đã chạy đúng?

### Bài 7 — Remote job và deferred pool

Task submit một Spark application rồi defer. Default deferred tasks không tính pool slots, trong khi application vẫn chạy.

Nêu rủi ro nếu pool intended là cap 2 remote jobs. Thiết kế cách accounting và orphan reconciliation. Phân biệt trường hợp này với readiness sensor chưa submit gì.

Với dbt threads 4, một invocation pool_slots 1 có tự là cap 1 warehouse query không?

### Bài 8 — Chẩn đoán và mở rộng backlog

Daily chậm dù daily pool còn slots. Backfill DAG có hai runs active nhưng phần lớn đang chờ input.

Nêu thứ tự kiểm tra caps/dependencies/worker/queue/source/remote state. Có nên tăng max_active_runs lên100 hoặc giảm pool về0 để giải quyết ngay không?

Chọn ba failure-injection tests cần có trước khi thay compute giả lập bằng workload ghi lakehouse/warehouse.

## 14. Tự đối chiếu

### Đáp án 1

Với mọi tasks tuân thủ và resource accounting đúng:

```text
daily compute <=4
backfill compute <=2
combined compute <=6
```

Hai pools là hai nhóm độc lập. Tổng6 là bất biến do thiết kế partition budgets; Airflow không biết chúng là các con của cùng warehouse nếu không có cơ chế khác.

DAG khác dùng default_pool là một writer ngoài policy. Tổng remote load có thể vượt 6 dù cả daily/backfill pools vẫn đúng. Phải route/account mọi writers hoặc áp cap ở hệ đích/limiter chung.

Nếu chỉ có 4 worker slots,2 backfill tasks có thể giữ 2 slots và daily chỉ có2 slots còn lại. Pool daily 4 là trần/quota admission của nó, không tự tạo4 workers vật lý hoặc preempt backfill.

### Đáp án 2

max_active_tasks 2 tính trên các runs của DAG theo scope cấu hình, không là mỗi run 2 rồi nhân2. Sensor pokes/verify cũng tham gia task execution budget.

Reschedule nhường worker giữa checks nhưng DAG run vẫn chưa hoàn tất. Hai waiting runs có thể chiếm active-run admission.

Task-level max_active_tis_per_dag 1 theo từng task_id. Với4 task_ids khác nhau, mỗi task_id có thể có 1 instance mà tổng vẫn4 nếu không có cap khác.

Trong một DAG chung, historical runs đã active có thể chiếm max_active_runs. Daily task priority chỉ có ý nghĩa khi task/run đã đủ điều kiện tham gia scheduling, không tự lấy lại active run slot.

### Đáp án 3

| Metric mô hình | Shared6 | Reserved4+2 |
|---|---:|---:|
| Daily start | 60 | 5 |
| Daily max queue wait | 55 | 0 |
| Daily finish | 80 | 25 |
| Backfill finish | 60 | 180 |

Ở Shared6,6 backfill tasks bắt đầu tại 0, mỗi task giữ slot tới 60. Daily tới 5 không có slot dù priority cao; không có preemption.

Ở Reserved4+2, chỉ2 backfill tasks chạy tại 0. Daily có 4 capacity riêng và chạy5–25. Backfill chạy ba waves60 giây, kết thúc 180.

Reservation có thể để daily capacity rỗi khi chưa có daily work và làm backfill chậm. Nó đổi throughput opportunistic lấy isolation có điều kiện, không là cách tăng tổng capacity.

Đây là result của model, chưa là measured Airflow timeline.

### Đáp án 4

Reschedule sensor dùng worker khi check, rồi ở up_for_reschedule giữa checks. Pool/control accounting và active run không nên bị lẫn với worker availability.

Modepoke giữ một execution qua quá trình wait; execution_timeout 10 có thể dừng nó trước45. Cần timeout cho đúng semantics nếu muốn so mode, không chỉ đổi một string.

Deferrable cần operator hỗ trợ và triggerer khỏe; PythonOperator thường không tự defer chỉ vì callable dùng async/sleep.

Readiness sensor chưa có remote work không nên chiếm compute permit vô ích; dùng control/wait path. Nếu đã submit remote work thì accounting khác như bài7.

### Đáp án 5

```text
2 heavy +2 light =2×2+2×1=6 → vừa
3 heavy +1 light =3×2+1×1=7 → không vừa
```

Backfill pool 2 với heavy weight 2 cho phép1 heavy đồng thời. Slot weight là quy ước admission, không tự đo chính xác CPU/memory.

Task xin 3 trong pool 2 không bao giờ vừa capacity hiện tại. Priority cao hoặc nhiều worker không thay điều kiện pool_slots≤capacity; cần sửa request weight/capacity có tính lại tổng resource budget.

### Đáp án 6

Tổng backfill work:

```text
3 intervals ×4 shards ×60 giây =720 task-seconds
720 /2 compute units =360 giây lower bound compute
```

Actual elapsed còn readiness, run admission, verify, scheduler/executor overhead và phân phối tasks giữa runs. Không ghi 360 là actual nếu chưa đo.

Daily total work 80 task-seconds;4 tasks được admit đồng thời có ideal compute span 20 giây. Worker/pool/dependency constraints có thể làm dài hơn.

Chạy local test không tạo được cùng cuộc cạnh tranh scheduler/pool/executor giữa daily/backfill. Cần deployment concurrent thật, pool/cap configs, run IDs/intervals, task states và START/END trace.

Evidence cần actual daily queue wait/peak concurrency, backfill progress, sensor mode/states, executor/worker capacity và verify total 10. Nếu chưa chạy, ghi NOT_RUN, không chép expected làm observed.

### Đáp án 7

Nếu pool chỉ tính task đang running nhưng Spark application tiếp tục khi task deferred, nhiều applications có thể được submit vượt cap 2. Pool đang đo task state chứ không đúng remote resource lifetime.

Có thể dùng pool remote-job quota include_deferred khi operator lifecycle khớp, hoặc shared remote limiter/lease/registry được giữ tới completion/cancel xác nhận. Cần external application ID, idempotent submit/find/reattach và reconciler cho orphan jobs sau worker/task fail.

Readiness sensor chưa submit gì không đại diện một remote compute unit đang bận; giữ permit cho nó có thể gây deadlock/starvation không cần thiết.

dbt threads 4 có thể chạy nhiều queries. Invocation pool_slots 1 không tự là cap 1 query; cần thread bounds/weight/warehouse admission và số đo phù hợp.

### Đáp án 8

Kiểm tra:

1. Daily run có được admit/active, dependencies/trigger rules đã đủ chưa?
2. DAG/task concurrency có bị tasks khác của cùng DAG giữ không?
3. Pool names/slots/weights đúng không, có task xin lớn hơn capacity không?
4. Executor/queue có workers thật và available capacity không?
5. Scheduler/metadata DB có khỏe không?
6. Input readiness/snapshot/commit có thật sự đạt chưa?
7. Remote jobs cũ/limiter/orphan có giữ quota mà task state không phản ánh không?

Hai backfill runs chờ input không có nghĩa compute thiếu. Tăng max_active_runs 100 có thể mở thêm backlog chưa ready và tăng metadata/waits mà không giúp daily. Pool0 chặn admission mới, không thu hồi queries đã chạy; không là một nút dừng tức thời.

Ba tests trước workload thật có thể là:

- Submit remote job thành công rồi wrapper mất ACK/timeout: retry không tạo job trùng, quota phản ánh job còn sống.
- Hai runs cùng partition hoặc stale backfill publication tới sau daily: version/ownership chặn output lùi/trùng.
- Input chưa commit/sensor timeout hoặc quality fail: downstream không publish empty/sai data; current output tốt được giữ theo policy.

Ngoài task colors, xem external IDs/counts, commit/publication ledger, exact input/output generations, quality evidence và peak remote resource usage.
