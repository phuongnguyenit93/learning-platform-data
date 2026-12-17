# Chạy tác vụ dữ liệu trong container có giới hạn bộ nhớ rồi phân biệt lỗi tài nguyên với lỗi schema

## 1. Mục tiêu học tập và bối cảnh

Trong **DATA_ENGINEERING**, một pipeline thu thập dữ liệu theo lô hoặc thời gian thực có thể chạy bằng Python, Spark hoặc dbt, đọc bảng trong data warehouse/lakehouse, kiểm tra chất lượng, ghi dữ liệu ở các tầng bronze/silver/gold và cập nhật lineage. Khi đưa tác vụ vào **container** trong quy trình **CI/CD**, lỗi có thể đến từ hai nguyên nhân rất khác nhau:

- **Lỗi tài nguyên**: tiến trình sử dụng quá giới hạn bộ nhớ, bị kernel/cgroup kết thúc, bộ nhớ JVM hết, tài nguyên node không đủ hoặc worker bị hệ thống điều phối thu hồi.
- **Lỗi schema/contract**: nguồn dữ liệu thiếu trường, đổi kiểu, tên cột không khớp, định dạng ngày giờ sai, schema của bảng đích không tương thích hoặc giả định trong dbt/Spark không còn đúng.

Hai nhóm lỗi có thể xuất hiện ở cùng một bước “ingest dữ liệu” nhưng cách sửa khác nhau. **Tăng RAM không giải quyết được cột bị thiếu**; sửa schema không giải quyết job đọc toàn bộ dataset vào bộ nhớ. Nếu pipeline CI gộp mọi lỗi thành “job failed”, kỹ sư dễ chọn sai biện pháp và mất thời gian chẩn đoán.

Sau bài này, bạn có thể:

1. Đặt và xác minh giới hạn **memory/CPU** của container dùng để chạy tác vụ dữ liệu.
2. Chạy một chương trình Python đọc **JSONL** có kiểm tra schema với bộ fixture hợp lệ và không hợp lệ.
3. Tạo một phép thử tiêu thụ bộ nhớ trong **container được giới hạn**, quan sát tín hiệu **OOMKilled**, exit code, logs và chỉ số cgroup.
4. Phân loại có căn cứ giữa **schema validation failure**, **runtime MemoryError**, **OOM kill**, lỗi tài nguyên bên ngoài container và lỗi ứng dụng khác.
5. Áp dụng cách điều tra vào **Spark, dbt, data warehouse, Kubernetes Job** và thiết kế quality gate trong CI.
6. Đề xuất cải tiến đúng nguyên nhân: **contract, schema evolution, streaming/chunking, partition, shuffle, memory overhead, giới hạn tài nguyên** và cơ chế quan sát.

**Phạm vi thực hành:** Ví dụ dùng Docker và Python tiêu chuẩn để dễ tái lập. Sau đó đối chiếu với các workload Spark/dbt. Không dùng dữ liệu production hoặc cố tình gây OOM trên một máy không được giới hạn; phép thử áp lực bộ nhớ chỉ chạy trong môi trường thử nghiệm đã đặt hard limit.

## 2. Bộ nhớ container được giới hạn như thế nào?

Container không phải một máy ảo độc lập với RAM vật lý riêng. Trên Linux, runtime thường dùng **cgroups** để đo và giới hạn tài nguyên của các tiến trình trong container. Khi vượt **memory hard limit**, kernel có thể kết thúc một hoặc nhiều tiến trình trong cgroup, khiến ứng dụng không kịp xử lý ngoại lệ hoặc ghi traceback.

Trong Docker:

- **--memory=256m**: đặt mức bộ nhớ tối đa của container cho ví dụ, thường tương ứng khoảng **256 MiB**.
- **--memory-swap=256m** cùng **--memory=256m**: yêu cầu tổng memory + swap bằng hard limit, về mặt cấu hình thường không cho dùng thêm swap; phụ thuộc hỗ trợ của hệ điều hành/runtime.
- **--cpus=1**: hạn mức CPU để tạo điều kiện chạy nhất quán hơn, **không phải giới hạn bộ nhớ**.
- **--pids-limit=128**: giới hạn số tiến trình/thread theo cơ chế hỗ trợ, giúp tránh tạo tiến trình không kiểm soát.

Các tham số bổ sung như **--read-only**, mount fixture read-only và **--network none** giúp cô lập bài thực hành. Chúng không thay thế quyền tối thiểu, nhưng làm giảm các tác động ngoài ý muốn.

| Khái niệm | Ý nghĩa kỹ thuật | Điều cần kiểm chứng |
|---|---|---|
| **Memory limit** | Trần tiêu thụ bộ nhớ của container/cgroup | Runtime có áp dụng limit thật không? |
| **Memory usage** | Bộ nhớ đang tính cho cgroup, bao gồm nhiều thành phần hơn Python heap | Peak có sát hard limit trước lỗi không? |
| **RSS/heap** | Bộ nhớ resident hoặc heap ứng dụng | Không đồng nghĩa toàn bộ memory cgroup |
| **Swap** | Không gian hoán đổi khi hệ thống hỗ trợ và cho phép | Giới hạn swap có được hỗ trợ trên host không? |
| **OOM kill** | Hệ điều hành kết thúc tiến trình khi không đáp ứng được yêu cầu bộ nhớ | Có bằng chứng **OOMKilled** hoặc cgroup/kernel event không? |
| **Application MemoryError/OOME** | Runtime tự báo thiếu bộ nhớ, có thể bắt hoặc ghi log | Tiến trình có thể vẫn còn sống để log/cleanup |
| **Node pressure/eviction** | Hệ điều phối thu hồi workload vì áp lực tài nguyên node | Có event eviction hoặc reason khác OOMKilled không? |

**Không đồng nhất các tầng giới hạn:** RAM host, RAM Docker Desktop VM, hard limit của container, heap của Python/JVM và memory limit của Spark executor là các ranh giới khác nhau. Một JVM có thể báo **java.lang.OutOfMemoryError** trước khi cgroup chạm giới hạn; ngược lại, tiến trình có thể bị cgroup OOM kill mà không có stack trace Java.

### 2.1. Những thành phần làm tăng usage

Tác vụ dữ liệu có thể sử dụng bộ nhớ qua **buffer đọc file**, đối tượng Python, cấu trúc JSON, bộ nhớ Arrow, JVM heap, off-heap, native library, shuffle/sort, page cache và tmpfs. Vì vậy đặt “Python heap chỉ 200 MiB” không bảo đảm toàn container luôn dưới 256 MiB. Với Spark, tổng bộ nhớ của **driver** và từng **executor** cần xét độc lập.

Đối với dữ liệu lớn, hành vi như **đọc toàn file vào list**, **collect()**, **toPandas()** hoặc join phát sinh nhiều bản ghi là điểm kiểm tra đầu tiên. Cần đo trước khi nâng memory limit, vì tăng giới hạn có thể chỉ trì hoãn lỗi.

## 3. Nhận diện lỗi tài nguyên và lỗi schema

| Triệu chứng | Bằng chứng quan trọng | Phân loại sơ bộ | Không nên kết luận vội |
|---|---|---|---|
| Container dừng, **exit 137**, **OOMKilled=true** | Docker/Kubernetes báo OOM; memory usage gần giới hạn | **RESOURCE_CONTAINER_OOM** | Schema luôn đúng chỉ vì không có traceback |
| Container dừng, **exit 137**, **OOMKilled=false** | Bị SIGKILL nhưng không có xác nhận OOM | **SIGKILL_NEEDS_INVESTIGATION** | Mọi 137 là OOM |
| Container còn ghi **MemoryError** hoặc **java.lang.OutOfMemoryError** | Stack trace/runtime error, không nhất thiết OOMKilled | **RESOURCE_PROCESS_MEMORY** | Chắc chắn do giới hạn cgroup |
| JSON thiếu **order_id**, sai kiểu **amount_vnd** | Validation log có field, version và dòng lỗi | **SCHEMA_CONTRACT_FAILURE** | Cần thêm RAM |
| Spark **UNRESOLVED_COLUMN**, **AnalysisException** | Schema thực tế khác biểu thức truy vấn | **SCHEMA_OR_QUERY_FAILURE** | Spark job lỗi nghĩa là thiếu executor |
| dbt compilation/contract test thất bại | Cột, ref/source hoặc kiểu khai báo không tương thích | **SCHEMA_OR_MODEL_FAILURE** | Kho dữ liệu đang hết RAM |
| SQL engine báo hết memory nhưng container CI vẫn chạy | Warehouse query ID, engine error, engine metrics | **RESOURCE_REMOTE_ENGINE** | Container CI bị OOM |
| Task bị timeout, preemption, node eviction | Orchestrator event, thời gian, exit/reason | **SCHEDULER_OR_NODE_FAILURE** | Là lỗi schema hoặc OOM |

**Exit code** mô tả cách tiến trình kết thúc; **cause** cần thêm bằng chứng. Trên Linux, **137 = 128 + 9** thường tương ứng tín hiệu **SIGKILL**. Lý do gửi SIGKILL có thể là OOM, người vận hành, hệ thống điều phối hoặc timeout của công cụ bao ngoài. Trạng thái **OOMKilled=true** là một tín hiệu mạnh hơn exit code 137 đứng riêng, nhưng vẫn nên xác nhận sự kiện và thời điểm.

### 3.1. Lỗi schema có thể trông giống lỗi khác

Một nguồn thay **amount_vnd** từ số nguyên sang chuỗi có thể khiến:

1. **Parser** không parse JSON đúng, ví dụ dấu nháy lỗi.
2. **Schema validation** nhận JSON hợp lệ nhưng kiểu trường sai.
3. **Spark** tự chuyển giá trị không parse được thành null tùy chế độ đọc, rồi thất bại ở bước **NOT NULL**.
4. **dbt** tạo SQL tham chiếu cột đã đổi tên, gây **UNRESOLVED_COLUMN**.
5. **Bảng đích** từ chối ghi do schema incompatibility hoặc precision vượt giới hạn.

Do đó log cần phân biệt **parse error**, **contract error**, **query analysis error** và **write schema mismatch**, thay vì dùng chung chữ “schema lỗi”.

## 4. Thiết kế bài thực hành có thể tái lập

Mục tiêu là chạy hai ca trên cùng một image:

- **Ca A — Schema failure:** cung cấp JSONL thiếu trường bắt buộc; chương trình kiểm tra contract, trả **exit 21**, Docker báo **OOMKilled=false**.
- **Ca B — Resource failure:** chạy nhánh thử bộ nhớ trong container có hard limit **256 MiB**; quá trình có thể bị kernel kill, Docker báo **exit 137 / OOMKilled=true** nếu host và runtime hỗ trợ theo dự kiến.

Ngoài ra có **ca baseline** với dữ liệu đúng, kỳ vọng **exit 0**, và một ca JSON syntax error trả **exit 20**. Các mã **20/21/70** là quy ước **do chương trình ví dụ định nghĩa**, không phải mã lỗi chuẩn của Docker, Python, Spark hay dbt.

### 4.1. Cấu trúc thư mục minh họa

~~~text
dataops-memory-lab/
├── Dockerfile
├── job.py
└── data/
    ├── valid.jsonl
    └── invalid-schema.jsonl
~~~

Các file trong phần hướng dẫn này là **đoạn mã để người học thực hành**, không phải file bổ sung được tạo trong module. Chạy lệnh Bash từ thư mục **dataops-memory-lab** trên môi trường Docker có quyền sử dụng container và đủ tài nguyên thử nghiệm. Với PowerShell/Windows, điều chỉnh cú pháp đường dẫn khi bind mount theo Docker Desktop.

### 4.2. Dữ liệu đúng và sai contract

**data/valid.jsonl**

~~~jsonl
{"order_id":"O1001","status":"completed","amount_vnd":120000,"event_time":"2026-02-01T00:30:00+07:00","schema_version":1}
{"order_id":"O1002","status":"pending","amount_vnd":30000,"event_time":"2026-01-31T16:45:00Z","schema_version":1}
~~~

**data/invalid-schema.jsonl**

~~~jsonl
{"order_id":"O1003","amount_vnd":45000,"event_time":"2026-02-01T02:00:00+07:00","schema_version":1}
~~~

**Contract ví dụ:** **order_id** là chuỗi không rỗng, **status** thuộc tập **pending/completed/cancelled/refunded**, **amount_vnd** là số nguyên không âm (không nhận boolean), **event_time** có timezone hợp lệ và **schema_version=1**. Record invalid được cố tình **bỏ field status**. Đây là lỗi schema chứ không phải thiếu bộ nhớ.

## 5. Viết tác vụ Python kiểm tra schema và thử giới hạn bộ nhớ

File **job.py**:

~~~python
import argparse
import json
import sys
import time
from datetime import datetime

STATUSES = {"pending", "completed", "cancelled", "refunded"}


class ContractError(Exception):
    pass


def validate_record(record):
    if not isinstance(record, dict):
        raise ContractError("record must be a JSON object")

    if record.get("schema_version") != 1:
        raise ContractError("schema_version must equal 1")

    order_id = record.get("order_id")
    if not isinstance(order_id, str) or not order_id.strip():
        raise ContractError("order_id must be a non-empty string")

    if record.get("status") not in STATUSES:
        raise ContractError("status is missing or outside accepted values")

    amount = record.get("amount_vnd")
    if type(amount) is not int or amount < 0:
        raise ContractError("amount_vnd must be a non-negative integer")

    timestamp = record.get("event_time")
    if not isinstance(timestamp, str):
        raise ContractError("event_time must be an ISO timestamp string")

    try:
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ContractError("event_time has invalid format") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ContractError("event_time must include a timezone")


def validate_file(path):
    accepted = 0
    with open(path, "r", encoding="utf-8") as source:
        for line_number, line in enumerate(source, start=1):
            if not line.strip():
                continue

            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                print(
                    f"ERROR type=JSON_PARSE line={line_number}",
                    file=sys.stderr,
                )
                return 20

            try:
                validate_record(record)
            except ContractError as exc:
                print(
                    f"ERROR type=SCHEMA line={line_number} reason={exc}",
                    file=sys.stderr,
                )
                return 21
            accepted += 1

    print(f"OK type=VALIDATED count={accepted}")
    return 0


def consume_memory_for_test():
    # CHI su dung trong container co hard memory limit.
    blocks = []
    for _ in range(64):
        # Muc tran luong cap phat la 64 * 16 MiB = 1 GiB.
        blocks.append(bytearray(16 * 1024 * 1024))
        time.sleep(0.02)
    print(f"STRESS_FINISHED blocks={len(blocks)}")
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("path", help="Fixture JSONL; stress mode ignores content")
    parser.add_argument(
        "--mode", choices=["validate", "stress"], default="validate"
    )
    args = parser.parse_args()

    if args.mode == "stress":
        return consume_memory_for_test()
    return validate_file(args.path)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except MemoryError:
        print("ERROR type=PROCESS_MEMORY", file=sys.stderr)
        sys.exit(70)
~~~

**Cách đọc script:**

- **validate_file** đọc **theo từng dòng**, không nạp toàn bộ file vào list. Dữ liệu JSONL từng dòng vẫn có thể lớn bất thường, nhưng cách này giúp giới hạn bộ nhớ tốt hơn so với đọc toàn file.
- Lỗi cú pháp JSON trả **20**; JSON hợp lệ nhưng vi phạm contract trả **21**; thành công trả **0**.
- **consume_memory_for_test** cấp phát tối đa 1 GiB qua các khối 16 MiB; khi chạy trong container giới hạn 256 MiB, kỳ vọng quá giới hạn trước khi cấp phát hết. Không chạy mode này ngoài sandbox có hard limit.
- Khi Python tự phát sinh **MemoryError** và còn đủ tài nguyên xử lý ngoại lệ, ví dụ trả **70**. Nếu kernel đã gửi SIGKILL, khối **except MemoryError** sẽ **không chạy**.
- Log ví dụ chỉ ghi loại lỗi và số dòng; không in JSON payload/PII. Trong pipeline thật, cần thêm **run_id**, **schema_version**, **source_id** và trace ID, giữ log phù hợp chính sách nhạy cảm.

**Giới hạn của ví dụ:** Script dừng ở bản ghi lỗi đầu tiên để minh họa phân loại. Pipeline production thường có **quarantine/DLQ**, thống kê số bản ghi bị từ chối và ngưỡng fail cho cả batch. Contract này cũng không kiểm tra duplicate, khóa ngoại hoặc lịch sử CDC; đó là các lớp quality khác.

## 6. Đóng gói bằng Dockerfile

File **Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY job.py /app/job.py

USER 10001:10001

ENTRYPOINT ["python", "/app/job.py"]
~~~

Image sử dụng Python tiêu chuẩn nên không phải cài thêm package. **USER** không phải root; **PYTHONDONTWRITEBYTECODE** hạn chế ghi file bytecode. Trên CI thực tế, pin image bằng **digest**, quét lỗ hổng theo chính sách và có quy trình cập nhật; nhãn phiên bản image đơn lẻ có thể thay đổi nội dung theo thời gian.

Build image:

~~~bash
docker build -t dataops-memory-lab:1 .
~~~

Kết quả build thành công mới cho thấy **file và image hợp lệ**. Nó chưa chứng minh rằng schema đầu vào đúng hay job đủ bộ nhớ để xử lý dữ liệu.

## 7. Chạy baseline và ca lỗi schema trong container giới hạn bộ nhớ

Các lệnh dưới đây dùng **Bash** và giả định thư mục **data/** nằm trong thư mục hiện tại. Có thể dùng đường dẫn tuyệt đối thích hợp nếu chạy Docker trên Windows.

### 7.1. Ca baseline — dữ liệu hợp lệ

~~~bash
docker run --rm \
  --name dataops-baseline \
  --memory=256m \
  --memory-swap=256m \
  --cpus=1 \
  --pids-limit=128 \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --mount "type=bind,src=$(pwd)/data,dst=/data,readonly" \
  dataops-memory-lab:1 /data/valid.jsonl
~~~

**Kết quả kỳ vọng:**

~~~text
OK type=VALIDATED count=2
~~~

Container kết thúc với **exit code 0** nếu thành công. Có hai bản ghi hợp lệ; không có lý do để job tiêu thụ gần 256 MiB khi chỉ đọc fixture nhỏ theo từng dòng.

Nếu máy không hỗ trợ cấu hình swap này, kiểm tra thông báo Docker và khả năng giới hạn bộ nhớ trên host; không âm thầm coi một lệnh thiếu hard limit là đã hoàn thành thí nghiệm.

### 7.2. Ca schema error — thiếu status

Để xem được **State.ExitCode** và **State.OOMKilled**, ở ca này **không dùng --rm** trước khi inspect:

~~~bash
docker run \
  --name dataops-schema-case \
  --memory=256m \
  --memory-swap=256m \
  --cpus=1 \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --mount "type=bind,src=$(pwd)/data,dst=/data,readonly" \
  dataops-memory-lab:1 /data/invalid-schema.jsonl
~~~

Sau khi container kết thúc, xem trạng thái:

~~~bash
docker inspect \
  --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}' \
  dataops-schema-case

docker logs dataops-schema-case
docker rm dataops-schema-case
~~~

**Kết quả kỳ vọng**:

~~~text
ERROR type=SCHEMA line=1 reason=status is missing or outside accepted values
exit=21 oom=false error=
~~~

Shell có thể hiển thị thông báo lệnh Docker trả non-zero; điều đó đúng với test cố tình tạo lỗi. Vì **Python còn sống để kiểm tra và báo lý do**, exit code có ý nghĩa do ứng dụng đặt, **OOMKilled=false**, nên phân loại là **SCHEMA_CONTRACT_FAILURE**.

Đừng sửa lỗi này bằng cách nâng **--memory** từ 256 MiB lên 2 GiB. Cần bổ sung field status ở nguồn hoặc cập nhật **data contract, parser/schema version, logic xử lý** theo thay đổi đã được phê duyệt.

## 8. Chạy ca tiêu thụ vượt giới hạn bộ nhớ

Chạy ca stress **chỉ trong container thử nghiệm** với hard limit đã được xác minh, không trên runner production dùng chung không kiểm soát:

~~~bash
docker run -d \
  --name dataops-oom-case \
  --memory=256m \
  --memory-swap=256m \
  --cpus=1 \
  --pids-limit=128 \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --mount "type=bind,src=$(pwd)/data,dst=/data,readonly" \
  dataops-memory-lab:1 /data/valid.jsonl --mode stress

docker wait dataops-oom-case

docker inspect \
  --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}' \
  dataops-oom-case

docker logs dataops-oom-case
docker rm dataops-oom-case
~~~

**Kỳ vọng trên Docker Linux/cgroup có enforcement hoạt động:**

~~~text
137
exit=137 oom=true error=
~~~

Mã **137** là kết quả in bởi **docker wait**; lệnh inspect báo cùng mã exit ở container. Do kernel có thể kết thúc tiến trình mà không trao quyền xử lý ngoại lệ, **docker logs** có thể **trống** hoặc chỉ có những dòng trước khi sự cố. **Không yêu cầu phải có traceback Python** mới công nhận resource failure.

Kết quả cụ thể phụ thuộc cấu hình swap, giới hạn host/VM, cgroup và việc container có đúng hard limit hay không. Nếu script hoàn tất, báo **STRESS_FINISHED** hoặc gặp **MemoryError exit 70**, cần kiểm tra cơ chế memory accounting và lý do thực tế trước khi phân loại. Không tự viết báo cáo rằng thử nghiệm “OOMKilled=true” nếu tool trả về kết quả khác.

### 8.1. Vì sao không phải lỗi schema?

Trong ca stress, dữ liệu input **valid.jsonl** không được nhánh **--mode stress** parse. Tác vụ được cố ý cấp phát nhiều bộ nhớ hơn hard limit, nên lỗi được xác định từ **cấu hình resource, giới hạn thực tế, exit state và memory event**, không từ nội dung JSON.

Để tránh nhầm, nên giữ **baseline hợp lệ**, **ca schema** và **ca stress** là ba test độc lập, mỗi ca có **run_id** và container riêng. Không dùng một tập dữ liệu đồng thời sai schema và quá lớn để chẩn đoán nguyên nhân đầu tiên.

## 9. Thu thập bằng chứng resource failure

### 9.1. Docker inspect, logs, stats

Các nguồn:

~~~bash
docker inspect dataops-oom-case
docker logs --timestamps dataops-oom-case
docker stats
docker info
~~~

**docker inspect** cung cấp trạng thái container, exit code, OOMKilled, cấu hình hạn mức và các thông tin runtime; **docker logs** cho biết stderr/stdout được ứng dụng ghi; **docker stats** hiển thị resource hiện tại nếu tiến trình còn hoạt động; **docker info** giúp xác nhận thông tin host/runtime.

**Lưu ý thứ tự:** cần xem inspect/log **trước khi docker rm** hoặc bật cơ chế thu log độc lập, vì container đã xóa có thể không còn truy vấn được. Với job rất ngắn, **docker stats** có thể không kịp lấy peak; hãy dùng metrics từ hệ quan sát có độ phân giải phù hợp hoặc cgroup counters.

### 9.2. Bộ đếm cgroup trên Linux

Với **cgroup v2**, bên trong container hoặc cgroup được quyền đọc có thể có:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
~~~

**memory.max** chứa giới hạn hoặc chữ **max** nếu không giới hạn tại cgroup đó; **memory.current** là mức dùng hiện tại; **memory.events** có thể chứa **oom** và **oom_kill** cùng các sự kiện khác. Cần nhớ các bộ đếm phản ánh **cgroup đang xem**, có thể bao gồm sự kiện của nhiều tiến trình hoặc cả vòng đời nếu cgroup được tái sử dụng.

Trong hệ dùng **cgroup v1**, đường dẫn và tên file khác. Container đã chết hoặc môi trường Docker Desktop có thể không cho đọc đường dẫn này trực tiếp. Khi đó ưu tiên **Docker/Kubernetes state, host telemetry và container metrics**. Nếu không có log đầy đủ, nêu **độ bất định** thay vì suy luận chỉ từ một con số.

### 9.3. Bộ bằng chứng tối thiểu cần lưu trong CI

| Trường | Ví dụ | Tại sao cần |
|---|---|---|
| **run_id / commit** | pr-287 / revision-hash | Nối lỗi với phiên bản code |
| **image reference** | dataops-memory-lab:1 + digest | Tái lập đúng môi trường |
| **resource limit** | memory=256 MiB, CPU=1 | Biết trần được cấu hình |
| **exit code** | 21 hoặc 137 | Phân loại bước đầu |
| **oom flag/reason** | false hoặc true | Bằng chứng về OOM ở container |
| **logs/structured error** | type=SCHEMA reason=status missing | Biết lỗi xuất phát từ đâu |
| **schema version** | 1 | Phát hiện contract drift |
| **peak memory/cgroup event** | Số đo nếu có | Tái kiểm nguyên nhân |
| **input fixture hash/size** | hash của fixture, số dòng | Phân biệt lỗi code và dữ liệu |
| **phase** | parse, transform, write, test | Khoanh vùng thành phần |

Chỉ thu metadata cần thiết và che **token, URL chứa credential, SQL literal nhạy cảm hoặc PII**. Không đẩy file dữ liệu nhạy cảm vào artifact CI để giải thích lỗi.

## 10. Quy trình chẩn đoán theo bằng chứng

~~~mermaid
flowchart TD
    A["Job container thất bại"] --> B["Lưu exit code, runtime reason, logs"]
    B --> C{"OOMKilled=true hoặc cgroup oom_kill tăng?"}
    C -- "Có" --> R["Kiểm tra peak, giới hạn, memory profile"]
    C -- "Không" --> D{"Log có parser/contract/SQL schema error?"}
    D -- "Có" --> S["Đối chiếu schema nguồn, version, model"]
    D -- "Không" --> E{"MemoryError/JVM OOME/engine OOM?"}
    E -- "Có" --> M["Xác định tiến trình và tầng thiếu RAM"]
    E -- "Không" --> F{"Exit 137, timeout hoặc eviction?"}
    F -- "Có" --> G["Điều tra SIGKILL, scheduler, node event"]
    F -- "Không" --> H["Lỗi ứng dụng khác: xem stack trace"]
    R --> I["Chọn cải tiến resource + test lại"]
    S --> J["Sửa contract/schema + test lại"]
    M --> I
    G --> K["Xác minh bằng metrics và event"]
~~~

**Thứ tự điều tra khuyến nghị:**

1. **Xác định job/phase:** build image, start container, read input, parse, transform, write, dbt test hay publish.
2. **Lưu sự thật trước khi dọn:** image, tài nguyên, exit/reason, log, query ID, job ID, timestamp và input version.
3. **Kiểm tra resource signal:** OOMKilled, memory peak, cgroup event, Kubernetes reason, node/warehouse metrics.
4. **Kiểm tra schema signal:** field missing, type mismatch, schema version, parser mode, SQL analyzer exception, dbt contract.
5. **Tìm lỗi đầu tiên theo thời gian:** một lỗi schema có thể làm job retry liên tục rồi tăng bộ nhớ; một OOM kill có thể làm mất log schema trước đó.
6. **Tái lập với fixture nhỏ hợp lệ/sai contract:** nếu fixture sai fail ngay với ít RAM, đây là tín hiệu mạnh của lỗi schema.
7. **Tái lập riêng trên dữ liệu đủ lớn:** nếu schema đúng nhưng RAM tăng theo số record hoặc skew, kiểm tra cơ chế xử lý dữ liệu.
8. **Sửa đúng nguyên nhân và chạy lại gate:** giữ hai phép thử schema và memory độc lập, đồng thời bổ sung regression test.

### 10.1. Bảng quyết định cho ca minh họa

| Ca | Dữ liệu | Exit | OOMKilled | Log chính | Phân loại |
|---|---|---:|---|---|---|
| Baseline | 2 JSONL hợp lệ | 0 | false | count=2 | **PASS** |
| Sai schema | Thiếu status | 21 | false | type=SCHEMA | **SCHEMA_CONTRACT_FAILURE** |
| Sai JSON syntax | JSON hỏng | 20 | false | type=JSON_PARSE | **PARSE_FAILURE** |
| Bộ nhớ cgroup | Stress dưới hard limit 256 MiB | thường 137 | thường true | Có thể trống | **RESOURCE_CONTAINER_OOM** nếu xác minh OOM |
| Python MemoryError | Phân bổ bị runtime từ chối nhưng kịp bắt ngoại lệ | 70 | có thể false | type=PROCESS_MEMORY | **RESOURCE_PROCESS_MEMORY** |
| SIGKILL khác | Process bị người dùng hoặc scheduler kill | 137 có thể xảy ra | thường false | Phụ thuộc cách kill | **KILL_CAUSE_UNKNOWN** tới khi có event |

Cột kết quả stress là **kỳ vọng**, không phải log đã quan sát trong một môi trường cụ thể. Người học phải ghi **giá trị thật** từ Docker và giải thích sai khác.

## 11. Mở rộng sang Spark: driver, executor và schema

Trong pipeline Spark, không có một “bộ nhớ Spark” duy nhất. Có ít nhất:

- **Driver memory**: bộ nhớ điều phối job, lập execution plan, quản lý metadata và dữ liệu được **collect** về driver.
- **Executor memory**: heap phục vụ task, shuffle, join, cache và thực thi phân tán.
- **Memory overhead / off-heap**: JVM overhead, native memory, Python worker, buffer và các thành phần khác tùy chế độ triển khai.
- **Container/pod limit**: giới hạn resource runtime ở cấp driver và từng executor, có thể bao gồm memory overhead theo cấu hình deployment.

Với Spark trên Kubernetes, cần so **spark.driver.memory**, **spark.executor.memory**, các tham số **memoryOverhead**, số executor/cores, memory requests/limits và log pod tương ứng. Thay đổi cấu hình phải theo đúng phiên bản Spark và mode đang dùng, vì giới hạn được tính và phân bổ khác nhau.

### 11.1. Cùng “job Spark failed” nhưng hai nguyên nhân

**Ví dụ A — schema mismatch:**

~~~python
from pyspark.sql import SparkSession

spark = SparkSession.builder.getOrCreate()
df = spark.read.parquet("/test/orders_parquet")

# Nguon chi co amount_vnd, khong co total_amount_vnd.
df.select("order_id", "total_amount_vnd").show()
~~~

Nếu schema thực tế chỉ có **amount_vnd**, truy vấn có thể thất bại khi phân tích biểu thức với thông báo kiểu **UNRESOLVED_COLUMN** hoặc **AnalysisException**. Việc tăng executor memory không tạo ra cột còn thiếu. Cần **kiểm tra df.printSchema()**, schema contract và mapping field giữa các version.

**Ví dụ B — nguy cơ driver hết bộ nhớ:**

~~~python
df = spark.read.parquet("/test/very_large_orders")

# Gom tat ca rows ve mot tien trinh driver, nguy hiem voi du lieu lon.
all_rows = df.collect()
print(len(all_rows))
~~~

**collect()** đưa dữ liệu phân tán về driver, có thể gây **driver OOM** hoặc vượt container limit. Với xử lý tổng hợp, ưu tiên phép biến đổi phân tán như **groupBy/agg**, chỉ lấy tập nhỏ đã giới hạn về driver cho debug khi hợp lý.

### 11.2. Các dấu hiệu Spark hữu ích

| Dấu hiệu | Nguồn | Hướng điều tra |
|---|---|---|
| Driver pod **OOMKilled** | Kubernetes/Docker pod state | Driver collect, metadata lớn, memory/overhead |
| Executor pod **OOMKilled** | Executor pod event, Spark executor lost | Shuffle, skew, join, partition, executor overhead |
| **java.lang.OutOfMemoryError** | Driver/executor logs | Heap, GC, native memory; xác định tiến trình |
| **UNRESOLVED_COLUMN / AnalysisException** | Spark SQL analyzer | Schema source, tên cột, alias, case sensitivity |
| **Cannot cast / incompatible schema** | Reader/writer logs | Kiểu field, schema evolution, file/target schema |
| Task retry lặp trên một partition | Spark UI/event logs | Skew, file corruption, record bất thường hoặc lỗi logic |

**Đọc Parquet/JSON với schema khai báo chưa chắc tự phát hiện mọi vi phạm.** Tùy reader mode, field sai kiểu có thể thành null, nằm trong corrupt record hoặc bị fail. Cần chủ động thiết kế **strict validation**, schema evolution policy và data quality checks. Đừng coi **df.count() chạy xong** là chứng minh hợp đồng cột hợp lệ.

### 11.3. Cách sửa resource của Spark

Sau khi xác minh nguyên nhân:

- **Không collect/toPandas toàn dataset** nếu chỉ cần tính tổng, kiểm tra mẫu hoặc ghi bảng.
- Chỉnh **partitioning, adaptive query execution, join strategy, broadcast size và skew handling** theo workload.
- Giảm lượng dữ liệu quét bằng **partition pruning**, filter và column projection.
- Đánh giá **cache/persist**, số executor và concurrency, tránh giữ nhiều bảng lớn trong bộ nhớ.
- Tăng **memory và overhead** khi phù hợp với profile đo được và quota của cluster, đồng thời test lại.
- Giảm số file quá nhỏ hoặc xử lý batch kích thước phù hợp; không giả định tăng RAM là sửa được thiết kế đọc dữ liệu kém.

Nếu là schema failure, hãy sửa mapping/schema version và thêm test **accepted_values, not_null, type contract, compatibility**; không tinh chỉnh memory chỉ vì task hiển thị màu đỏ.

## 12. Mở rộng sang dbt và data warehouse

dbt có thể chạy trong container CI nhưng **phần lớn truy vấn SQL thực thi ở warehouse/lakehouse engine bên ngoài**. Do đó:

- Container dbt có thể thiếu RAM khi parse rất nhiều model, xử lý tài liệu/artifact hoặc dùng plugin nặng.
- Warehouse có thể báo **query memory limit exceeded** vì hash join/sort quá lớn trong lúc container dbt vẫn ổn.
- Model dbt có thể lỗi **compilation**, **missing source/column**, **data contract**, **type mismatch** hoặc **data test**, hoàn toàn không liên quan RAM.

Một luồng kiểm tra hợp lý:

~~~bash
dbt parse --target ci
dbt compile --target ci
dbt build --target ci --select +fct_sales_daily
~~~

Đây là những lệnh **tham khảo**, cần có dự án và adapter/profile CI hợp lệ. **dbt parse/compile** kiểm tra nhiều vấn đề cấu trúc và tham chiếu nhưng **không bảo đảm schema dữ liệu runtime khớp hoàn toàn**; **dbt build** chạy model/test và có thể phát hiện lỗi sau khi thực thi. Khi data contract được khai báo, cần cấu hình hỗ trợ phù hợp với phiên bản dbt/adapter và engine.

### 12.1. Ví dụ lỗi dbt schema

Mô hình:

~~~sql
SELECT
    order_id,
    total_amount_vnd
FROM {{ ref('stg_orders') }}
~~~

Nếu upstream đã đổi **total_amount_vnd** thành **amount_vnd** nhưng model chưa cập nhật, warehouse có thể trả lỗi cột không tồn tại. Cách xử lý là xem **model dependency, manifest, schema thực**, cập nhật contract và thông báo ảnh hưởng đến data product. **Tăng memory CI hoặc warehouse không sửa được trường không tồn tại**.

### 12.2. Ví dụ lỗi resource ở warehouse

Một model dbt join hai bảng hàng tỷ dòng mà không lọc partition có thể làm **remote warehouse** hết memory hoặc vượt quota. Khi đó container CI có thể kết thúc với exit code ứng dụng khác 0 do dbt báo lỗi SQL, trong khi **OOMKilled=false**. Cần đối chiếu **query ID và thông báo warehouse**, execution plan, số dòng/bytes scan, join cardinality và giới hạn engine.

**Quy tắc chẩn đoán:** luôn xác định **bộ nhớ của thành phần nào** bị thiếu: CI runner/container, Spark driver, Spark executor hay kho dữ liệu từ xa.

## 13. Kubernetes Job và CI runner

Ở Kubernetes, **requests** ảnh hưởng lập lịch/đảm bảo tài nguyên, còn **limits** đặt ranh giới tiêu thụ theo cơ chế Kubernetes/runtime. Một cấu hình minh họa cho **Python validator nhẹ**:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-schema-check
spec:
  backoffLimit: 0
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: validator
          image: example.registry/dataops-memory-lab:1
          args: ["/data/valid.jsonl"]
          resources:
            requests:
              memory: 128Mi
              cpu: "250m"
            limits:
              memory: 256Mi
              cpu: "1"
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            readOnlyRootFilesystem: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: fixture
              mountPath: /data
              readOnly: true
      volumes:
        - name: fixture
          configMap:
            name: orders-ci-fixture
~~~

**Đây là ví dụ cấu hình**, chỉ hoạt động khi registry image, ConfigMap **orders-ci-fixture**, cluster policy và quyền pull đều hợp lệ. Không dùng nguyên file như một manifest đã triển khai; chưa có ConfigMap trong bài. **256Mi** là giới hạn cho validator nhỏ, không phải memory khuyến nghị cho Spark driver hoặc executor.

Các lệnh chẩn đoán:

~~~bash
kubectl get pods -l job-name=orders-schema-check
kubectl describe pod <pod-name>
kubectl logs <pod-name> -c validator
kubectl get pod <pod-name> -o yaml
~~~

Trong pod status, xem **containerStatuses**, **state/lastState.terminated.reason**, **exitCode**, **restartCount** và events. **OOMKilled** thường là lý do của container bị kill do vượt giới hạn; **Evicted** có thể chỉ việc pod bị node thu hồi trong điều kiện resource pressure và cần điều tra riêng. **BackoffLimit** và retry có thể làm lỗi xuất hiện nhiều lần; cần tìm **lần thất bại đầu tiên và container cụ thể**.

Một CI runner chạy **Docker-in-Docker** hoặc Kubernetes executor còn có **giới hạn của runner pod/host** bên ngoài. Child container có limit đúng vẫn có thể bị ảnh hưởng nếu runner host bị quá tải. Hãy ghi cả cấu hình child task và runner/node khi điều tra.

## 14. Gắn phân loại lỗi vào quality gate CI/CD

CI không nên coi một job bị kill hoặc thiếu telemetry là “không có schema lỗi nên pass”. Mọi lỗi bắt buộc làm **fail gate**, nhưng lý do nên được phân loại để chọn người xử lý và ưu tiên.

### 14.1. Quy tắc phân loại và báo cáo

| Điều kiện quan sát | Nhãn CI | Người/nhóm xử lý ban đầu |
|---|---|---|
| Exit 0 và assertion pass | **PASS** | Không cần điều tra |
| App exit 20/21 với error type JSON_PARSE/SCHEMA | **DATA_CONTRACT_FAILURE** | Chủ sở hữu nguồn và pipeline |
| OOMKilled=true, bộ nhớ container đạt limit | **RESOURCE_CONTAINER_OOM** | Chủ sở hữu runtime/pipeline |
| Python MemoryError/JVM OOME không có OOMKilled | **RESOURCE_PROCESS_MEMORY** | Chủ sở hữu code/engine |
| Warehouse trả query resource error | **RESOURCE_REMOTE_QUERY** | Chủ sở hữu model và warehouse |
| SIGKILL/timeout/eviction không đủ bằng chứng OOM | **INFRA_OR_SIGNAL_UNKNOWN** | Chủ sở hữu CI/platform |
| Không thu được exit code/log/inspect | **INSUFFICIENT_DIAGNOSTICS** | Nhóm vận hành CI/observability |

Phải gắn **source_of_classification** như docker-inspect, app-log, kubernetes-event, warehouse-error và **confidence** để tránh khẳng định quá mức. Ví dụ **exit 137** nhưng OOMKilled=false và không có kernel event phải là **SIGKILL chưa rõ nguyên nhân**, không tự phân loại RESOURCE_CONTAINER_OOM.

### 14.2. Script Bash lấy trạng thái trước khi cleanup

Mẫu CI dưới đây chỉ chạy **schema case** và lưu kết quả. Lệnh **docker run** sẽ trả **21**, nhưng script tiếp tục lấy **inspect/log** trước khi dọn.

~~~bash
#!/usr/bin/env bash
set -u

name="dataops-ci-schema"

docker run \
  --name "$name" \
  --memory=256m \
  --memory-swap=256m \
  --network none \
  --read-only \
  --mount "type=bind,src=$(pwd)/data,dst=/data,readonly" \
  dataops-memory-lab:1 /data/invalid-schema.jsonl

run_exit=$?

docker inspect \
  --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  "$name"
docker logs "$name"

oom=$(docker inspect --format '{{.State.OOMKilled}}' "$name")
if [ "$oom" = "true" ]; then
  echo "CI_CLASS=RESOURCE_CONTAINER_OOM"
elif [ "$run_exit" -eq 21 ]; then
  echo "CI_CLASS=SCHEMA_CONTRACT_FAILURE"
else
  echo "CI_CLASS=OTHER_OR_NEEDS_INVESTIGATION"
fi

docker rm "$name"
exit "$run_exit"
~~~

**Giới hạn script:** Đây là bản minh họa, chưa xử lý container name trùng, lỗi tạo container, lỗi lấy inspect/log, trap khi CI bị hủy và kiểm tra error type chi tiết. Trong CI production, nên tạo tên **duy nhất theo run_id**, dùng **trap/finally** để cleanup, kiểm tra sự tồn tại của container và lưu báo cáo/artifact có redaction trước khi xóa. Không chỉ dùng exit 21 mà bỏ qua nội dung log của một chương trình có thể dùng mã 21 với nghĩa khác.

**Không tắt fail gate để có pipeline xanh:** test resource stress có thể chạy ở một job kiểm tra riêng, và kết quả OOM là **kỳ vọng của bài thử áp lực** nếu đã được thiết kế; trong luồng triển khai chính, OOM ở tác vụ nghiệp vụ vẫn phải làm fail.

### 14.3. Kiểm thử hồi quy sau sửa

Nếu lỗi là **schema**, thêm fixture chứa schema cũ/mới hoặc dữ liệu thiếu cột, kiểm chứng thông báo rõ và cơ chế migration/compatibility. Nếu lỗi là **resource**, thêm workload có profile và giới hạn đo được, đối chiếu peak memory, runtime, bytes scanned, số partition và tính đúng đắn của dữ liệu đầu ra. Sửa resource **không được làm mất dữ liệu hoặc bỏ qua hàng lỗi** chỉ để tránh OOM.

## 15. Sửa đúng nguyên nhân: tối ưu resource hoặc hợp đồng dữ liệu

### 15.1. Khi đúng là lỗi tài nguyên

Hỏi theo thứ tự:

1. **Resource nào?** Host/node, CI container, Spark driver, executor hay warehouse SQL engine?
2. **Dữ liệu nào gây tăng sử dụng?** Hàng quá lớn, số bản ghi, skew key, phép join nhân bản, file nhỏ, cache hoặc shuffle?
3. **Cách xử lý hiện tại có bắt buộc giữ mọi record trong RAM không?** Có thể dùng streaming iterator, chunked read, phân vùng hoặc external sort/aggregate?
4. **Memory profile và giới hạn có tương xứng không?** Heap, overhead, concurrency và memory/swap limit có được kiểm soát?
5. **Thay đổi có giữ đúng kết quả nghiệp vụ không?** Sau tối ưu, chạy schema/quality test và reconciliation để tránh sửa nhanh nhưng sai dữ liệu.

Các biện pháp điển hình:

- Chuyển từ **read-all** sang **streaming/chunk processing** khi định dạng và nghiệp vụ cho phép.
- Giảm **projection** và lọc sớm để hạ số byte xử lý.
- Kiểm tra **JOIN cardinality** và xử lý skew, lựa chọn chiến lược shuffle/broadcast phù hợp với Spark.
- Tránh **collect/toPandas** trên toàn dataset; dùng phép tổng hợp phân tán.
- Tối ưu **file size/partition**, tránh quá nhiều small files hoặc một partition quá lớn.
- Tăng memory/overhead có căn cứ và theo quota cho workload đã đo, đồng thời lập cảnh báo trước ngưỡng.

### 15.2. Khi đúng là lỗi schema

Hỏi:

1. **Schema kỳ vọng và schema thực khác ở đâu?** Tên field, kiểu, nullability, precision/scale, nested path, version hay enum?
2. **Thay đổi từ upstream có được công bố?** Có data contract, schema registry và policy compatibility không?
3. **Parser đang strict hay permissive?** Dữ liệu không đúng contract bị fail, quarantine hay bị chuyển null?
4. **Bảng đích/model/dbt test có cùng định nghĩa?** Một alias sửa trong một model có ảnh hưởng downstream không?
5. **Chiến lược rollout/backfill là gì?** Hỗ trợ song song field cũ/mới, migration hay version interface?

Các biện pháp:

- Thêm/cập nhật **schema contract** và version, xác định quy tắc compatible/breaking.
- Sửa mapping có review và tạo **regression fixture** cho field sai.
- Ghi **quarantine** với lý do rõ và ngưỡng dừng; không bỏ hàng lỗi âm thầm.
- Kiểm tra **dbt schema tests, model contract, type casting** và query kế thừa.
- Thông báo consumer nếu rename, đổi đơn vị, đổi grain hay thay nghĩa chỉ số.

**Tránh áp dụng cả hai biện pháp không có căn cứ:** tăng 4 lần RAM rồi nới validation schema có thể làm pipeline “thành công” nhưng phá hợp đồng dữ liệu.

## 16. Những lỗi suy luận phổ biến

| Suy luận sai | Vì sao không đủ | Bằng chứng cần bổ sung |
|---|---|---|
| “Exit 137 chắc chắn là OOM” | SIGKILL có nhiều nguyên nhân | OOMKilled, cgroup, node/scheduler event |
| “Không có traceback thì không phải lỗi app” | Kernel kill có thể không cho runtime ghi log | Container/pod state và memory events |
| “OOMKilled=false nên không liên quan memory” | Runtime có thể báo MemoryError hoặc remote engine hết RAM | Python/JVM/warehouse error và metrics |
| “DataFrame đọc được nghĩa là schema đúng” | Reader permissive có thể chuyển null hoặc bỏ record | Strict contract, column checks, corrupt record counts |
| “Tăng CPU sẽ hết lỗi OOM” | CPU quota và memory là hai giới hạn khác nhau | Memory usage, heap/off-heap, execution profile |
| “Giảm dataset làm pass nên code ổn” | Dữ liệu lớn, skew, cardinality có thể gây lỗi khác | Performance/profile test có quy mô đại diện |
| “dbt trong container lỗi nghĩa là container thiếu RAM” | Query thực thi tại warehouse bên ngoài | Query ID, engine error, container state |
| “OOM chỉ cần tăng limit” | Join bùng nổ hoặc collect không giới hạn sẽ lặp lỗi | Cardinality, partitioning, memory profile |
| “Schema lỗi thì cứ thêm cột null” | Có thể thay đổi semantics hoặc vi phạm contract | Chủ sở hữu nguồn, migration, data quality |
| “Job trả exit 0 là dữ liệu đúng” | Ứng dụng có thể bỏ dòng lỗi hoặc đọc nhầm input | Assertions, row counts, reconciliation |
| “CI đã pass nên có thể dùng config y hệt prod” | Limit/scale/policy khác biệt giữa môi trường | Staging integration và workload profile |

## 17. Bài thực hành có dữ kiện và yêu cầu đánh giá

### 17.1. Tình huống

Nhóm Data Engineering vận hành pipeline **API → JSONL bronze → Spark silver → dbt gold**. Mỗi pull request chạy validator trong container có **memory limit 256 MiB**, CPU limit 1, fixture được mount read-only và không có quyền truy cập production.

Bốn lần chạy độc lập được ghi nhận:

| Run | Input/điều kiện | Exit code | OOMKilled | Log/event |
|---|---|---:|---|---|
| **A** | valid.jsonl, 2 dòng | 0 | false | **OK count=2** |
| **B** | invalid-schema.jsonl thiếu status | 21 | false | **type=SCHEMA line=1** |
| **C** | valid input, mode stress ở 256 MiB | 137 | true | Không có Python traceback; cgroup ghi OOM kill |
| **D** | valid input, CI bị timeout và gửi SIGKILL | 137 | false | Orchestrator event **timeout reached** |

Một lần chạy thứ năm **E** thực thi model dbt có cột **total_amount_vnd** nhưng upstream bảng **stg_orders** chỉ có **amount_vnd**. dbt trả lỗi SQL **column not found**; container dbt báo **OOMKilled=false**. Các số liệu trong bảng là **tình huống giả định**, không phải output từ một job đã chạy trong workspace này.

### 17.2. Nhiệm vụ

1. Phân loại A–E theo **PASS**, **SCHEMA_CONTRACT_FAILURE**, **RESOURCE_CONTAINER_OOM**, **TIMEOUT_OR_EXTERNAL_KILL** hoặc **SCHEMA_OR_MODEL_FAILURE**. Ghi **bằng chứng quyết định**, không chỉ tên lỗi.
2. Viết lệnh Docker có **--memory=256m**, **--memory-swap=256m**, read-only fixture và tên container riêng theo run_id. Nêu vì sao phải **inspect trước docker rm**.
3. Nêu hai nguyên nhân khiến **exit 137** chưa đủ để kết luận OOM và chỉ rõ cách phân biệt C với D.
4. Với B, đề xuất hợp đồng schema và fixture bổ sung cho **status**; với E, trình bày ảnh hưởng của rename field sang dbt model và downstream contract.
5. Với C, đề xuất hai cải tiến **kỹ thuật xử lý bộ nhớ** và một cải tiến **quan sát**. Giải thích vì sao không nên chỉ nâng memory limit.
6. Thiết kế báo cáo CI gồm **run_id, image digest, data version, resource limit, exit/reason, logs, memory evidence và classification**.
7. Khi chạy với Spark thay Python validator, nêu cách phân biệt **driver OOM, executor OOM, unresolved column** và **warehouse OOM**.

### 17.3. Gợi ý tự đối chiếu

- **A = PASS** vì validation đạt và exit 0. **B = SCHEMA_CONTRACT_FAILURE** vì field thiếu, exit 21 theo app và không có OOM. **C = RESOURCE_CONTAINER_OOM** vì OOMKilled=true có cgroup event. **D = TIMEOUT_OR_EXTERNAL_KILL** vì orchestrator báo timeout và không có bằng chứng cgroup OOM. **E = SCHEMA_OR_MODEL_FAILURE** vì cột không tồn tại trong schema thực.
- **C và D đều 137** nhưng khác lý do gửi SIGKILL. Lưu **State.OOMKilled**, event cgroup/Kubernetes/orchestrator và mốc thời gian để phân loại.
- B cần định nghĩa rõ **status bắt buộc + allowed values**, giữ fixture thiếu/enum lạ và test PASS/FAIL. E cần kiểm tra alias hoặc migration tương thích, đồng bộ schema contract, và test downstream.
- C có thể giảm memory bằng **streaming/chunking**, filter/projection, tránh collect, xử lý skew hoặc chỉnh memory overhead dựa trên profile. Thêm **peak memory/cgroup metrics**, không tự tăng limit tùy ý.
- Driver OOM thường xuất hiện ở driver container/log; executor OOM ở executor pod; **UNRESOLVED_COLUMN** ở phân tích schema; warehouse OOM nằm tại engine truy vấn dù container CI còn đủ bộ nhớ.

## 18. Checklist đưa vào CI/CD

Trước khi xem một job thất bại là “lỗi dữ liệu” hoặc “thiếu RAM”, kiểm tra:

- [ ] Có **hard memory limit** thật và đã xác minh host/runtime hỗ trợ.
- [ ] Fixture có **schema version, expected result**, dữ liệu hợp lệ và ca vi phạm contract.
- [ ] Container dùng **identity test**, input read-only và không có đường ghi production.
- [ ] **Exit code, OOMKilled/reason, timestamp và log** được lưu trước cleanup.
- [ ] Resource metrics xác định đúng nơi thiếu RAM: CI, driver, executor hay remote warehouse.
- [ ] Đã phân biệt **SIGKILL** với **OOM**, **MemoryError** với cgroup kill, **eviction** với lỗi ứng dụng.
- [ ] Lỗi **JSON parse**, **schema/type/column**, **data quality** và **write incompatibility** có nhãn riêng.
- [ ] Có test chứng minh **dữ liệu đúng** bên cạnh kiểm tra container chạy thành công.
- [ ] Khi sửa resource, đã kiểm tra **skew, join, collect, partition, memory overhead** và kết quả data quality.
- [ ] Khi sửa schema, đã cập nhật **contract, fixtures, model mapping và downstream**.
- [ ] CI phân loại lỗi bằng **bằng chứng**, không tự suy từ một exit code.
- [ ] Thí nghiệm stress chạy trong sandbox có limit và quota, dọn container/tài nguyên sau khi lấy chứng cứ.
- [ ] Báo cáo lưu **run_id, commit, image digest, fixture version, memory limit, exit/reason và classification**.

## 19. Tổng kết

Chạy tác vụ dữ liệu trong container có giới hạn bộ nhớ giúp kiểm tra **độ bền và khả năng dự đoán hành vi của pipeline** trong CI/CD. Tuy nhiên, thông điệp “job failed” không đủ để xác định nguyên nhân. Cần kết hợp **exit code, OOMKilled, cgroup/Kubernetes events, logs, schema contract và giai đoạn thực thi** để phân biệt lỗi tài nguyên với lỗi dữ liệu.

Trong data warehouse/lakehouse dùng **Spark, dbt và DataOps**, hãy xử lý **schema failure** bằng hợp đồng dữ liệu, version, mapping và test; xử lý **resource failure** bằng đo đạc, tối ưu cách đọc/biến đổi, điều chỉnh phân vùng, memory/overhead và quota phù hợp. Một quality gate đáng tin cậy phải **đưa ra kết quả đúng, ghi bằng chứng chẩn đoán và không che giấu lỗi** bằng cách chỉ tăng RAM hoặc nới lỏng kiểm tra dữ liệu.
