# Hiểu khả năng thực thi lại task và tác dụng phụ khi gọi dịch vụ ngoài

Spark có thể thực thi lại một phần tính toán để phục hồi khi có lỗi. Khả năng này giúp xử lý dữ liệu phân tán, nhưng một lời gọi HTTP, lần ghi database hoặc hành động gửi thông báo bên trong task không tự được hoàn tác khi task thất bại.

Bài học giải thích ranh giới giữa kết quả tính toán của Spark và hiệu ứng mà một dịch vụ ngoài đã ghi nhận. Tình huống thực hành dùng dịch vụ HTTP cục bộ và dữ liệu giả lập để quan sát yêu cầu lặp, sau đó bổ sung idempotency ở phía nhận. Không gọi API thật hoặc tạo thông báo cho người khác.

Các lệnh, mã và số liệu dưới đây là hướng dẫn cùng kết quả kỳ vọng. Bài không khẳng định đã chạy Spark, khởi động dịch vụ hay thực hiện phép đo trong một môi trường cụ thể.

Sau bài học, người học có thể:

- Phân biệt task logic, task attempt và thao tác nghiệp vụ.
- Giải thích vì sao job thành công vẫn có thể gây tác dụng phụ lặp, và job thất bại vẫn có thể để lại hiệu ứng.
- Thiết kế khóa idempotency ổn định, kiểm tra payload và phạm vi transaction.
- Nhận biết giới hạn của cache, task retry, speculation, foreachPartition và checkpoint.
- Chọn cách tách tính toán khỏi phát hành hiệu ứng, đồng thời đối soát được trạng thái dịch vụ ngoài.

## 1. Task được chạy lại không có nghĩa thao tác ngoài được chạy đúng một lần

Spark chia công việc thành các task xử lý partition trong một stage. Một task logic có thể có nhiều lần thực thi, gọi là **attempt**.

| Đối tượng | Ví dụ | Tính ổn định |
|---|---|---|
| Thao tác nghiệp vụ | Ghi nhận sự kiện E01 phiên bản 1 | Cần giữ danh tính qua mọi lần gửi lại |
| Partition | Partition 0 của một bước thực thi | Có thể thay khi đổi phân vùng/kế hoạch |
| Task attempt | Lần thử 0 rồi lần thử 1 | Đổi khi thực thi lại |
| Application/run | Một lần submit hoặc chạy lại từ scheduler | Có thể mới dù xử lý cùng sự kiện |
| HTTP request | Một lần gửi yêu cầu đến sink | Có thể nhiều request cho cùng thao tác |

Ví dụ task xử lý E01 và E02:

1. Task gửi E01, dịch vụ đã ghi nhận.
2. Task gặp lỗi trước khi Spark chấp nhận task hoàn tất.
3. Spark chạy lại task từ đầu.
4. Task mới gửi E01 lần nữa, rồi gửi E02.

Spark cần một kết quả task hợp lệ để tiếp tục. Dịch vụ ngoài có thể đã thấy cả hai lần E01 nếu nó không hiểu chúng là một thao tác.

Đối với tính toán thuần như đổi cột hoặc cộng các số từ cùng đầu vào ổn định, chạy lại có thể tạo cùng kết quả. Với hiệu ứng ngoài, “kết quả giống nhau” phải được bảo đảm thêm tại ranh giới ghi nhận hiệu ứng.

## 2. Vì sao mã trong task có thể chạy nhiều lần?

| Nguyên nhân | Ví dụ | Hệ quả đối với lời gọi ngoài |
|---|---|---|
| Task failure/retry | Lỗi Python sau một số request đã thành công | Phần đã gửi có thể được gửi lại |
| Executor mất | Tiến trình mất sau khi sink commit | Spark không biết chắc hiệu ứng ngoài đã có |
| Tính lại lineage | Partition cần được tính lại hoặc dữ liệu lưu tạm mất | Transformation chứa lời gọi ngoài có thể chạy lại |
| Nhiều action | collect rồi một action khác trên RDD chưa lưu | Cùng transformation có thể được tính thêm lần nữa |
| Speculative execution | Một attempt khác được chạy cho task chậm | Các attempt có thể gọi dịch vụ đồng thời |
| Rerun từ scheduler/người vận hành | Chạy lại cả application hoặc batch | ID application mới vẫn có thể xử lý cùng sự kiện |

Spark có cấu hình số lần thất bại cho task và cơ chế speculation. Các giá trị đó điều khiển thực thi, không cung cấp transaction chung với dịch vụ HTTP. [Cấu hình retry và speculation](https://spark.apache.org/docs/3.5.10/configuration.html).

Không nói Spark “luôn chạy ít nhất hai lần” hoặc “mọi task đều được bảo đảm hoàn thành”. Một task có thể chỉ chạy một lần, bị hủy trước khi gửi request hoặc thất bại đến mức application không hoàn tất. Điều cần thiết kế là khả năng **không có, có một phần, hoặc có lặp hiệu ứng** trong các tình huống lỗi.

Giảm retry về một attempt không giải quyết mọi nguồn lặp. Nhiều action, chạy lại application và sự không chắc chắn của HTTP vẫn tồn tại; đổi cấu hình đó còn có thể làm giảm khả năng phục hồi.

## 3. Hai ranh giới commit độc lập

```mermaid
sequenceDiagram
    participant A as Task attempt 0
    participant S as Dịch vụ ngoài
    participant K as Spark scheduler
    A->>S: Gửi E01
    S->>S: Commit hiệu ứng E01
    S-->>A: Thành công
    Note over A: Lỗi sau lời gọi
    A-->>K: Task thất bại
    K->>A: Chạy attempt mới
    A->>S: Gửi E01 lần nữa
    S->>S: Có thể tạo thêm hiệu ứng nếu không khử trùng
```

Spark chấp nhận kết quả của một attempt không đồng nghĩa chỉ attempt đó đã chạm vào hệ thống ngoài. Nếu một attempt khác bị hủy, việc hủy không thu hồi request đã rời executor hoặc xóa hiệu ứng đã được dịch vụ commit.

Một tình huống khó hơn là dịch vụ đã commit nhưng response bị mất:

```text
Client: timeout, chưa biết kết quả.
Server: thao tác đã được áp dụng.
```

Timeout mô tả điều client quan sát được, không chứng minh server chưa thực hiện. Retry không có danh tính ổn định có thể lặp hiệu ứng; không retry có thể bỏ sót nếu request thật sự chưa tới server.

Trong HTTP, tính idempotent gắn với ngữ nghĩa của thao tác và phương thức; một POST tùy ý không tự có bảo đảm chạy lại an toàn. Cần biết hợp đồng API, không chỉ nhìn status code hoặc tên endpoint. [HTTP Semantics, mục idempotent methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2).

## 4. Tách số request, số hiệu ứng và số bản ghi Spark chấp nhận

Đây là ba chỉ tiêu khác nhau:

| Chỉ tiêu | Đếm gì? | Có thể suy ra số hiệu ứng đúng không? |
|---|---|---|
| HTTP requests | Mỗi lần dịch vụ nhận một yêu cầu | Không, có thể có retry trùng |
| Hiệu ứng đã commit | Thay đổi trạng thái ở hệ thống nhận | Cần đối chiếu danh tính nghiệp vụ |
| Output Spark thành công | Các hàng/kết quả thuộc attempt được chấp nhận | Không bao gồm đầy đủ hiệu ứng từ attempt thất bại |

Một job có output bốn hàng có thể đã gửi năm request và tạo năm hiệu ứng. Ngược lại, một job bị fail có thể đã commit ba trong bốn thao tác dự kiến.

Không lấy accumulator hoặc bộ đếm trong executor làm sổ xác nhận hiệu ứng của dịch vụ. Spark có quy tắc riêng cho accumulator trong action/transformation; chúng không được commit nguyên tử cùng HTTP. Tài liệu cũng lưu ý cập nhật accumulator trong transformation có thể bị áp dụng nhiều lần khi task/stage được thực thi lại. [Accumulator và thực thi lại](https://spark.apache.org/docs/3.5.10/rdd-programming-guide.html#accumulators).

Cần đối soát tại sink bằng khóa thao tác, payload, kết quả và trạng thái commit thực tế.

## 5. Khóa idempotency phải đại diện cho thao tác nghiệp vụ

Một thao tác idempotent có thể nhận lặp cùng yêu cầu mà không tạo thêm hiệu ứng nghiệp vụ ngoài ý định ban đầu.

Ví dụ danh tính:

```text
tenant + operation_type + event_id + event_version
```

Trong lab:

```text
namespace + grant:v1:E01
```

Namespace chỉ tách các thí nghiệm độc lập. Khi retry hoặc tiếp tục cùng thao tác, namespace và key phải giữ nguyên.

| Không nên dùng làm danh tính thao tác | Vì sao |
|---|---|
| UUID mới mỗi HTTP attempt | Request gửi lại bị coi là thao tác mới |
| taskAttemptId | Đổi giữa các attempt |
| partitionId hoặc stageId đơn độc | Có thể gắn cùng ID với dữ liệu khác hoặc thay khi chạy lại |
| applicationId mới | Rerun toàn application có thể lặp thao tác cũ |
| Timestamp lúc gửi | Thay đổi theo lần gửi |
| Chỉ hash nội dung mà bỏ danh tính thao tác | Hai thao tác độc lập có cùng nội dung có thể bị gộp nhầm |

Một UUID có thể là khóa hợp lệ nếu được tạo **một lần cho thao tác** rồi lưu bền vững để dùng lại. Vấn đề là tạo mới trong mỗi attempt.

Phía nhận cần kiểm tra thêm payload:

- Cùng key, cùng ý nghĩa/payload: trả lại kết quả đã ghi nhận, không tạo hiệu ứng mới.
- Cùng key, payload khác: báo xung đột, không âm thầm bỏ hoặc ghi đè.
- Thao tác mới thực sự: dùng danh tính mới theo chính sách phiên bản/nghiệp vụ.

Cần ghi idempotency record và hiệu ứng trong cùng ranh giới nguyên tử phù hợp. Nếu “kiểm tra key”, “gọi hệ thống khác” và “ghi key” là ba bước rời nhau, vẫn có cửa sổ lỗi hoặc race. [Thiết kế API retry an toàn](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/).

## 6. Chuẩn bị lab không phụ thuộc dịch vụ thật

Môi trường tham chiếu: Spark/PySpark 3.5.10, Python 3.10, JDK 17, PySpark cổ điển đã hoạt động. Driver và Python worker dùng interpreter tương thích. Lab dùng thư viện chuẩn Python cho HTTP và SQLite; không cần SDK dịch vụ ngoài.

Giới hạn:

- Chỉ chạy trên một máy lab, executor dùng local mode.
- Dịch vụ HTTP lắng nghe `127.0.0.1:8765`.
- Không thay URL thành API production hoặc dịch vụ có tác dụng phụ thật.
- Lưu SQLite trong thư mục lab mới, không dùng database khác.
- Tắt speculation trong thí nghiệm chính để tách riêng task retry.
- Dùng master `local[2,2]`: hai luồng local và giới hạn failure cho local task đủ để quan sát một lần retry. Cú pháp này được Spark hỗ trợ rõ. [Local master URLs](https://spark.apache.org/docs/3.5.10/submitting-applications.html#master-urls).

Trong Bash, tạo workspace từ một thư mục thuộc quyền người học:

```bash
mkdir -p work/task-effects-lab
cd work/task-effects-lab
export TASK_EFFECTS_LAB_ROOT="$(pwd -P)"
mkdir -p apps state runs
```

Trong PowerShell có thể tạo các thư mục tương đương và dùng đường dẫn/biến theo PowerShell. Các lệnh submit chính bên dưới dùng Bash để giữ cú pháp nhất quán; không trộn cú pháp biến giữa hai shell.

Giữ hai terminal:

- Terminal A chạy dịch vụ local ở foreground.
- Terminal B submit Spark và đọc số liệu.
- Khi mở terminal mới, đặt lại TASK_EFFECTS_LAB_ROOT tới đúng gốc lab.

Cấu trúc:

```text
task-effects-lab/
├── apps/
│   ├── local_sink.py
│   └── spark_effects.py
├── state/
│   └── sink.sqlite        # dịch vụ tạo, giữ hiệu ứng bền qua restart
└── runs/
```

Mỗi sự kiện giả lập yêu cầu cộng một số “đơn vị minh họa” vào sổ local:

| Partition dự kiến | event_id | version | units |
|---|---|---:|---:|
| P0 | E01 | 1 | 10 |
| P0 | E02 | 1 | 20 |
| P1 | E03 | 1 | 30 |
| P1 | E04 | 1 | 40 |

Ý định nghiệp vụ là bốn hiệu ứng, tổng 100 đơn vị. Thí nghiệm gây lỗi ngay sau response thành công đầu tiên của P0 attempt 0; E01 có thể được gửi lại khi task chạy lại.

## 7. Dịch vụ local: lưu request và hiệu ứng riêng

Tạo `apps/local_sink.py` bằng editor, UTF-8. Dịch vụ có hai endpoint ghi:

- `/naive`: mỗi request hợp lệ tạo một hiệu ứng.
- `/idempotent`: cùng namespace/key/payload chỉ tạo một hiệu ứng.

SQLite lưu bền vững cả sổ hiệu ứng và idempotency record. Lab dùng một database trên một máy, không phải ví dụ HTTP server production.

```python
import argparse
import hashlib
import json
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


def canonical_hash(payload):
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def connect(db_path):
    return sqlite3.connect(db_path, timeout=10, isolation_level=None)


def initialize(db_path):
    with connect(db_path) as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript("""
            CREATE TABLE IF NOT EXISTS requests (
                request_id INTEGER PRIMARY KEY AUTOINCREMENT,
                namespace TEXT NOT NULL,
                route TEXT NOT NULL,
                event_key TEXT NOT NULL,
                task_trace TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS effects (
                effect_id INTEGER PRIMARY KEY AUTOINCREMENT,
                namespace TEXT NOT NULL,
                route TEXT NOT NULL,
                event_key TEXT NOT NULL,
                units INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS operations (
                namespace TEXT NOT NULL,
                event_key TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                effect_id INTEGER NOT NULL,
                PRIMARY KEY (namespace, event_key)
            );
        """)


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload, sort_keys=True).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # Request co the da commit du client khong nhan response.
            pass

    def do_GET(self):
        parsed = urlsplit(self.path)
        if parsed.path == "/health":
            self.send_json(200, {"status": "ready"})
            return
        if parsed.path != "/stats":
            self.send_json(404, {"error": "not_found"})
            return

        namespace = parse_qs(parsed.query).get("namespace", [""])[0]
        con = connect(self.server.db_path)
        try:
            requests = con.execute(
                "SELECT count(*) FROM requests WHERE namespace = ?",
                (namespace,),
            ).fetchone()[0]
            effect_count, total_units = con.execute(
                """
                SELECT count(*), coalesce(sum(units), 0)
                FROM effects WHERE namespace = ?
                """,
                (namespace,),
            ).fetchone()
            by_event = con.execute(
                """
                SELECT event_key, count(*), sum(units)
                FROM effects
                WHERE namespace = ?
                GROUP BY event_key ORDER BY event_key
                """,
                (namespace,),
            ).fetchall()
            traces = con.execute(
                """
                SELECT request_id, route, event_key, task_trace
                FROM requests
                WHERE namespace = ? ORDER BY request_id
                """,
                (namespace,),
            ).fetchall()
            self.send_json(200, {
                "namespace": namespace,
                "requests": requests,
                "effects": effect_count,
                "total_units": total_units,
                "by_event": by_event,
                "request_traces": traces,
            })
        finally:
            con.close()

    def do_POST(self):
        route = urlsplit(self.path).path
        if route not in ("/naive", "/idempotent"):
            self.send_json(404, {"error": "not_found"})
            return

        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 16384:
                raise ValueError("Invalid body length")
            document = json.loads(self.rfile.read(size))
            namespace = document["namespace"]
            event_key = document["event_key"]
            payload = document["payload"]
            event_id = payload["event_id"]
            version = payload["version"]
            units = payload["units"]

            if not isinstance(namespace, str) or not 1 <= len(namespace) <= 80:
                raise ValueError("Invalid namespace")
            if not isinstance(event_id, str) or not event_id:
                raise ValueError("Invalid event id")
            if type(version) is not int or version != 1:
                raise ValueError("Expected version 1 in this lab")
            if type(units) is not int or units <= 0:
                raise ValueError("Expected positive integer units")
            if event_key != f"grant:v{version}:{event_id}":
                raise ValueError("Key does not match operation identity")
            if set(payload) != {"event_id", "version", "units"}:
                raise ValueError("Unexpected payload fields")
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            self.send_json(400, {"error": "invalid_request"})
            return

        fingerprint = canonical_hash(payload)
        trace = self.headers.get("X-Task-Context", "")
        con = connect(self.server.db_path)

        try:
            con.execute("BEGIN IMMEDIATE")
            con.execute(
                """
                INSERT INTO requests(namespace, route, event_key, task_trace)
                VALUES (?, ?, ?, ?)
                """,
                (namespace, route, event_key, trace),
            )

            existing = None
            if route == "/idempotent":
                existing = con.execute(
                    """
                    SELECT payload_hash, effect_id
                    FROM operations
                    WHERE namespace = ? AND event_key = ?
                    """,
                    (namespace, event_key),
                ).fetchone()

            if existing is not None:
                if existing[0] != fingerprint:
                    con.commit()
                    self.send_json(409, {
                        "error": "same_key_different_payload",
                        "event_key": event_key,
                    })
                    return
                effect_id = existing[1]
                created = False
            else:
                cursor = con.execute(
                    """
                    INSERT INTO effects(namespace, route, event_key, units)
                    VALUES (?, ?, ?, ?)
                    """,
                    (namespace, route, event_key, units),
                )
                effect_id = cursor.lastrowid

                if route == "/idempotent":
                    con.execute(
                        """
                        INSERT INTO operations(
                            namespace, event_key, payload_hash, effect_id
                        ) VALUES (?, ?, ?, ?)
                        """,
                        (namespace, event_key, fingerprint, effect_id),
                    )
                created = True

            con.commit()
            self.send_json(200, {
                "event_key": event_key,
                "effect_id": effect_id,
                "created": created,
            })
        except Exception:
            con.rollback()
            self.send_json(500, {"error": "sink_transaction_failed"})
        finally:
            con.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    args = parser.parse_args()

    db_path = str(Path(args.db).resolve())
    if not Path(db_path).parent.is_dir():
        raise RuntimeError("Create the lab state directory first")
    initialize(db_path)

    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    server.db_path = db_path
    print("LOCAL_SINK_READY http://127.0.0.1:8765", flush=True)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
```

Điểm quan trọng là `BEGIN IMMEDIATE` và transaction bao cả kiểm tra/ghi operation lẫn tạo hiệu ứng. Các request đồng thời cùng key không được phép cùng vượt qua bước “chưa có” rồi tạo hai hiệu ứng trong lab.

Bảng requests là nhật ký các request hợp lệ đã được xử lý trong transaction. Nó có thể có nhiều hàng hơn effects. Với payload xung đột, dịch vụ ghi request nhưng trả 409 và không thêm hiệu ứng.

Hàm send_json có thể không gửi được response sau commit. Lab không cố tình tạo mất response ở đây, nhưng trạng thái database không bị xóa vì phía client đóng kết nối.

**Giới hạn transaction:** “hiệu ứng” ở lab chỉ là một dòng SQLite trong cùng database. Nếu thay dòng insert bằng một HTTP call đến hệ thống thứ hai, transaction SQLite không tự bao được hiệu ứng ở hệ thống đó.

## 8. Khởi động dịch vụ và kiểm tra namespace trống

Trong terminal A, từ gốc lab, dùng Python 3.10 đã được cấp:

```bash
cd "$TASK_EFFECTS_LAB_ROOT"
python3.10 apps/local_sink.py --db "$TASK_EFFECTS_LAB_ROOT/state/sink.sqlite"
```

Giữ terminal này chạy trong các thí nghiệm. Dịch vụ chỉ bind loopback; không cần mở cổng ra internet.

Trong terminal B:

```bash
curl --fail http://127.0.0.1:8765/health
curl --fail 'http://127.0.0.1:8765/stats?namespace=naive-retry-001'
```

Kỳ vọng health ready, còn namespace mới có requests = 0, effects = 0, total_units = 0. Nếu namespace đã có dữ liệu, chọn tên mới cho **một thí nghiệm độc lập**, hoặc ghi rõ đang replay cùng ý định; không xóa database để che lịch sử.

SQLite được giữ qua restart dịch vụ. Dừng rồi mở lại cùng `--db` sẽ không tự reset idempotency record. Không dùng một SQLite khác ở cùng tên file tương đối của terminal khác rồi tưởng đang xem cùng sink.

Các request ở fixture chỉ chứa dữ liệu giả lập. Endpoint không có xác thực và không được thiết kế để tiếp nhận người dùng không tin cậy. Giới hạn loopback và phạm vi lab là điều kiện sử dụng ví dụ.

## 9. Chương trình Spark gây lỗi sau hiệu ứng đầu tiên

Tạo `apps/spark_effects.py`:

```python
import argparse
import json
import urllib.request

from pyspark import TaskContext
from pyspark.sql import SparkSession


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["naive", "idempotent"], required=True)
    parser.add_argument(
        "--scenario", choices=["retry", "two-actions"], required=True
    )
    parser.add_argument("--namespace", required=True)
    args = parser.parse_args()

    spark = SparkSession.builder.appName(
        "task-effects-" + args.namespace
    ).getOrCreate()

    try:
        sc = spark.sparkContext
        if spark.version != "3.5.10":
            raise RuntimeError("This lab expects Spark 3.5.10")
        if sc.master != "local[2,2]":
            raise RuntimeError("This lab expects master local[2,2]")

        namespace = args.namespace
        endpoint = "http://127.0.0.1:8765/" + args.mode
        inject_failure = args.scenario == "retry"

        buckets = [
            [
                {"event_id": "E01", "version": 1, "units": 10},
                {"event_id": "E02", "version": 1, "units": 20},
            ],
            [
                {"event_id": "E03", "version": 1, "units": 30},
                {"event_id": "E04", "version": 1, "units": 40},
            ],
        ]
        base = sc.parallelize(buckets, 2).flatMap(lambda group: group)

        def send_partition(events):
            context = TaskContext.get()
            trace = {
                "stage_id": context.stageId(),
                "partition_id": context.partitionId(),
                "attempt": context.attemptNumber(),
                "task_attempt_id": context.taskAttemptId(),
            }

            for index, payload in enumerate(events):
                event_key = (
                    f"grant:v{payload['version']}:{payload['event_id']}"
                )
                document = {
                    "namespace": namespace,
                    "event_key": event_key,
                    "payload": payload,
                }
                request = urllib.request.Request(
                    endpoint,
                    data=json.dumps(document).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json",
                        "X-Task-Context": json.dumps(trace, sort_keys=True),
                    },
                    method="POST",
                )

                with urllib.request.urlopen(request, timeout=5) as response:
                    receipt = json.loads(response.read())

                print(json.dumps({
                    "event": "sink_response_received",
                    "event_key": event_key,
                    "trace": trace,
                    "receipt": receipt,
                }, sort_keys=True), flush=True)

                if (
                    inject_failure
                    and context.partitionId() == 0
                    and context.attemptNumber() == 0
                    and index == 0
                ):
                    raise RuntimeError(
                        "Injected failure after sink committed first event"
                    )

                yield {
                    "event_id": payload["event_id"],
                    "receipt": receipt,
                    "trace": trace,
                }

        sent = base.mapPartitions(send_partition)

        sc.setJobGroup(args.namespace, "HTTP side effect experiment")
        first = sent.collect()
        if sorted(row["event_id"] for row in first) != [
            "E01", "E02", "E03", "E04"
        ]:
            raise RuntimeError("Unexpected accepted Spark output")
        print("FIRST_ACTION=" + json.dumps(first, sort_keys=True), flush=True)

        if args.scenario == "two-actions":
            second = sent.collect()
            if sorted(row["event_id"] for row in second) != [
                "E01", "E02", "E03", "E04"
            ]:
                raise RuntimeError("Unexpected second output")
            print("SECOND_ACTION=" + json.dumps(second, sort_keys=True),
                  flush=True)

        print("SPARK_ACCEPTED_OUTPUT=PASS", flush=True)
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
```

Task attempt metadata chỉ đi vào header để truy vết, không đi vào key hoặc payload nghiệp vụ. Vì vậy retry vẫn gửi cùng event_key và payload.

Ứng dụng không có vòng retry HTTP riêng để thí nghiệm dễ giải thích. Khi request gặp lỗi, exception sẽ đi ra khỏi hàm task để Spark xử lý theo cấu hình. Trong ca được kiểm soát, lỗi chủ động chỉ xảy ra ở attempt 0 của P0 sau response đầu tiên; attempt sau tiếp tục bình thường.

TaskContext cung cấp stageId, partitionId, attemptNumber và taskAttemptId để quan sát thực thi. Các ID này hữu ích cho log nhưng không phải danh tính nghiệp vụ bền vững. [API TaskContext](https://spark.apache.org/docs/3.5.10/api/python/reference/api/pyspark.TaskContext.html).

`mapPartitions` được dùng để quan sát theo partition. Nó không tạo một transaction HTTP cho cả partition và không làm các lời gọi trong đó được chạy đúng một lần.

## 10. Thí nghiệm A: không khử trùng ở phía nhận

Xác nhận namespace mới chưa có dữ liệu, rồi chạy trong Bash:

```bash
cd "$TASK_EFFECTS_LAB_ROOT"
mkdir runs/naive-retry-001
set -o pipefail

spark-submit   --master 'local[2,2]'   --conf spark.speculation=false   apps/spark_effects.py   --mode naive   --scenario retry   --namespace naive-retry-001   2>&1 | tee runs/naive-retry-001/spark.log
```

Kiểm tra exit code của pipeline ngay sau lệnh hoặc dùng cấu trúc if trong automation; pipefail giữ lỗi Spark khỏi bị tee che. `mkdir` không có `-p` cho run riêng giúp nhận biết tên đã được sử dụng; nếu đã có, không ghi đè log của lần trước.

Trong log dự kiến có lỗi chủ động, một attempt mới và cuối cùng SPARK_ACCEPTED_OUTPUT=PASS. Nếu Spark fail hẳn hoặc lỗi HTTP xuất hiện ngoài tình huống chủ động, chưa dùng bảng số liệu kỳ vọng bên dưới làm kết luận.

Đọc sink:

```bash
curl --fail 'http://127.0.0.1:8765/stats?namespace=naive-retry-001'
```

Với đúng fixture, dịch vụ sẵn sàng và chỉ một lỗi được chủ động tạo, kỳ vọng:

| Chỉ tiêu | Kết quả |
|---|---:|
| Sự kiện logic | 4 |
| Hàng output Spark được chấp nhận | 4 |
| HTTP request tại sink | 5 |
| Hiệu ứng tại sink | 5 |
| Tổng units tại sink | 110 |

E01 được ghi hai lần, tổng 20 units cho key đó. Các key E02/E03/E04 mỗi key một hiệu ứng.

Giải thích: attempt thất bại đã tạo hiệu ứng E01 = 10. Attempt mới tạo lại E01 = 10 và tiếp tục E02. Output của attempt hỏng không được dùng như output task thành công, nhưng dòng hiệu ứng ở SQLite vẫn còn.

Trình tự request giữa P0 và P1 có thể xen kẽ. Không yêu cầu request_id của E03 lớn hơn mọi request của P0. Dùng key và task_trace để nhận diện, không dựa vào thứ tự console.

## 11. Thí nghiệm B: request vẫn lặp nhưng hiệu ứng không tăng

Chọn namespace độc lập, kiểm tra chưa có request:

```bash
curl --fail 'http://127.0.0.1:8765/stats?namespace=idem-retry-001'

mkdir runs/idem-retry-001
set -o pipefail

spark-submit   --master 'local[2,2]'   --conf spark.speculation=false   apps/spark_effects.py   --mode idempotent   --scenario retry   --namespace idem-retry-001   2>&1 | tee runs/idem-retry-001/spark.log

curl --fail 'http://127.0.0.1:8765/stats?namespace=idem-retry-001'
```

Kỳ vọng khi chưa có lỗi ngoài dự kiến:

| Chỉ tiêu | Endpoint naive | Endpoint idempotent |
|---|---:|---:|
| Sự kiện logic | 4 | 4 |
| Output Spark được chấp nhận | 4 | 4 |
| Request | 5 | 5 |
| Hiệu ứng | 5 | 4 |
| Tổng units | 110 | 100 |
| Số hiệu ứng E01 | 2 | 1 |

Lần E01 gửi lại nhận `created=false` và effect_id đã có. Việc trả lại kết quả đã ghi nhận giúp client nhận biết đây là cùng thao tác, thay vì tự suy rằng một lỗi “already exists” có nghĩa là hiệu ứng thuộc về một yêu cầu khác.

Không gọi kết quả này là “HTTP được gửi đúng một lần”. HTTP đã được gửi nhiều lần. Điều quan sát trong lab là một hiệu ứng cho mỗi namespace/key/payload trong database SQLite còn giữ operation record.

Idempotency không bảo đảm tiến độ nếu sink liên tục không sẵn sàng. Nếu mọi attempt đều lỗi trước khi gửi E04, hiệu ứng E04 vẫn có thể chưa xuất hiện. Cần cả khả năng gửi lại an toàn, xử lý trạng thái và đối soát đầy đủ.

### Kiểm tra cùng key nhưng payload khác

Sau khi đã ghi lại số liệu của thí nghiệm B, thử thay units của E01 từ 10 thành 11:

```bash
curl --silent --show-error --include   -H 'Content-Type: application/json'   --data '{"namespace":"idem-retry-001","event_key":"grant:v1:E01","payload":{"event_id":"E01","version":1,"units":11}}'   http://127.0.0.1:8765/idempotent
```

Kỳ vọng HTTP 409 với lỗi same_key_different_payload. Lệnh này chủ ý không dùng `--fail` để xem cả status/body của phản hồi xung đột.

Đọc stats lại: requests tăng thêm 1, nhưng effects vẫn 4 và total_units vẫn 100. Vì vậy sau phép kiểm tra xung đột, không còn yêu cầu requests của namespace phải bằng 5. Ghi rõ thời điểm chụp số liệu.

Một hệ thống âm thầm trả thành công cho key cũ với payload mới có thể làm mất một cập nhật nghiệp vụ. Cần quyết định rõ cập nhật đó là sửa sai, thao tác bù hay phiên bản thao tác mới; không đổi key ngẫu nhiên chỉ để vượt lỗi 409.

## 12. Thí nghiệm C: hai action có thể lặp hiệu ứng mà không có task failure

Chạy nhánh two-actions với namespace mới. Ứng dụng không chủ động gây lỗi ở nhánh này:

```bash
mkdir runs/naive-two-actions-001
set -o pipefail

spark-submit   --master 'local[2,2]'   --conf spark.speculation=false   apps/spark_effects.py   --mode naive   --scenario two-actions   --namespace naive-two-actions-001   2>&1 | tee runs/naive-two-actions-001/spark.log

curl --fail 'http://127.0.0.1:8765/stats?namespace=naive-two-actions-001'
```

Kỳ vọng trong ca không có lỗi mạng/hạ tầng: hai collect, mỗi action chấp nhận bốn sự kiện, sink nhận tám request và tạo tám hiệu ứng, tổng 200 units.

Transformation `sent` chỉ mô tả cách tính. Không persist hoặc checkpoint ở đây, nên action thứ hai cần tính lại đường mã có HTTP call.

Đối chứng cùng nhánh với idempotent:

```bash
mkdir runs/idem-two-actions-001
set -o pipefail

spark-submit   --master 'local[2,2]'   --conf spark.speculation=false   apps/spark_effects.py   --mode idempotent   --scenario two-actions   --namespace idem-two-actions-001   2>&1 | tee runs/idem-two-actions-001/spark.log

curl --fail 'http://127.0.0.1:8765/stats?namespace=idem-two-actions-001'
```

Kỳ vọng tám request nhưng chỉ bốn hiệu ứng, tổng 100 units.

Nhánh này minh họa một lý do không nên giấu hành động ghi ra ngoài trong transformation dùng để khám phá dữ liệu. Một thao tác chẩn đoán như count/collect/show có thể kích hoạt tính toán; với DataFrame còn có optimizer nên không được dùng số lần gọi UDF làm hợp đồng nghiệp vụ.

Dùng foreach hoặc foreachPartition làm vị trí ghi rõ ý định hơn, nhưng task của action đó vẫn có thể retry. Đổi API không tự cung cấp idempotency phía sink.

## 13. Speculation, thực thi đồng thời và khóa phía nhận

Khi bật speculative execution, Spark có thể chạy thêm attempt cho task chậm. Hai attempt có thể đồng thời gửi cùng thao tác. Chọn một attempt làm kết quả hợp lệ không hủy ngược hiệu ứng đã commit của attempt còn lại.

Thí nghiệm chính tắt speculation để có một nguyên nhân lặp rõ. Không cần ép bật speculation trên laptop rồi dùng một lần “chưa thấy lặp” làm bằng chứng an toàn; việc có attempt speculative phụ thuộc cấu hình, thời gian và lịch thực thi.

Để kiểm tra sink có chống được request đồng thời cùng key hay không, có thể chạy một phép thử local độc lập không dùng Spark. Chọn namespace chưa có dữ liệu:

```python
import concurrent.futures
import json
import urllib.request

body = json.dumps({
    "namespace": "concurrent-001",
    "event_key": "grant:v1:E99",
    "payload": {"event_id": "E99", "version": 1, "units": 7},
}).encode("utf-8")


def send_same_operation(_):
    request = urllib.request.Request(
        "http://127.0.0.1:8765/idempotent",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.loads(response.read())


with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    receipts = list(pool.map(send_same_operation, [0, 1]))

print(receipts)
```

Kỳ vọng hai receipt cùng effect_id, một created=true và một created=false; thứ tự không cố định. Stats của concurrent-001 có hai request, một hiệu ứng, bảy units.

Bảo đảm này đến từ phần thao tác nguyên tử trong SQLite của sink, không đến từ một khóa trong process Spark. Một `set()` hoặc dictionary ở executor:

- Chỉ có phạm vi bộ nhớ của process đó.
- Không chia sẻ tự động với executor khác.
- Mất khi process khởi động lại.
- Không ngăn request ở một client/application khác.

Tương tự, “kiểm tra tồn tại rồi insert” ở hai transaction rời nhau có race: cả hai request đều thấy chưa có và cùng tạo hiệu ứng. Unique constraint hoặc cơ chế conditional write phải được ghép với hiệu ứng và trạng thái trả về theo hợp đồng.

## 14. Những cách làm giảm triệu chứng nhưng không đủ bảo đảm

| Cách làm | Có thể hữu ích ở đâu? | Vì sao chưa đủ |
|---|---|---|
| Tắt speculation | Giảm một nguồn attempt đồng thời | Retry và rerun vẫn tồn tại |
| Giảm task retry | Giới hạn một phần công việc lặp | Có thể để lại hiệu ứng một phần, không giải quyết timeout |
| Cache RDD/DataFrame | Tránh một số lần tính lại | Cache có thể chưa materialize, bị mất hoặc phải tính lại |
| Checkpoint dữ liệu | Cắt lineage tính toán ở một điểm | Không commit nguyên tử cùng HTTP đã xảy ra |
| Chỉ gọi một lần mỗi partition | Giảm chi phí tạo client/batch | Cả partition vẫn có thể thực thi lại |
| Dedup dữ liệu trong Spark | Loại một số sự kiện trùng đầu vào | Không loại lần gửi lại của cùng task attempt/rerun |
| Dùng taskAttemptId làm key | Dễ liên hệ log | Retry có key mới nên vẫn tạo hiệu ứng mới |
| Gọi API từ driver | Giảm phân tán ở một chỗ | Driver có thể crash/rerun; timeout vẫn không chắc kết quả |
| Bắt mọi exception và return success | Job có thể xanh | Có thể bỏ sót hiệu ứng hoặc che trạng thái chưa biết |

Cache không phải sổ idempotency. Nếu cache chứa kết quả của một lời gọi API đã thực hiện, cache mất có thể khiến API được gọi lại. Nếu cache được đặt trước API, action gọi API vẫn có thể chạy lại như bình thường.

Không dựa vào task completion listener để cung cấp transaction với sink. Listener cũng chạy trong một môi trường có thể mất tiến trình và không làm HTTP, trạng thái Spark và database ngoài trở thành một commit chung.

Đặt network call trong UDF để enrich dữ liệu còn có rủi ro về kết quả không xác định: response có thể thay theo thời gian, API giới hạn tốc độ, optimizer thay cách thực thi và tác dụng phụ bị ẩn trong phép biến đổi. Nếu cần dữ liệu tham chiếu từ API, cân nhắc lấy thành một bộ dữ liệu có phiên bản rồi join bằng Spark.

## 15. Retry HTTP, timeout và giới hạn tải phải được thiết kế cùng Spark

Một hệ thống thật có thể có nhiều lớp retry: HTTP library/SDK, task Spark, stage/application và scheduler. Các lớp này có thể khuếch đại số request đến sink.

Thiết kế tối thiểu cần nêu:

- Timeout kết nối/đọc và tổng deadline cho thao tác.
- Lỗi nào có thể thử lại theo hợp đồng API.
- Ngân sách retry, backoff và jitter phù hợp.
- Khóa idempotency được dùng lại qua mọi lần thử.
- Cách xử lý response đã tồn tại, xung đột và trạng thái đang thực hiện.
- Cách tra cứu trạng thái khi client không biết request trước đã commit chưa.

Không tự retry vô hạn mọi status. Lỗi validation hoặc cùng key khác payload thường cần sửa dữ liệu/ý định, không phải gửi tiếp cùng yêu cầu. Với throttling hoặc lỗi tạm thời, tôn trọng hướng dẫn của dịch vụ và giữ giới hạn retry đã chốt.

Rate limit trong mỗi partition không phải rate limit toàn ứng dụng. Nếu 100 task hoạt động, mỗi task cho phép 5 request/giây, tổng có thể cao hơn năng lực sink; speculative attempt và HTTP concurrency còn làm tăng thêm. Cần cơ chế giới hạn toàn cục/tenant hoặc dispatcher có điều phối theo khả năng hệ thống.

Một client được tạo trong mapPartitions giúp tái sử dụng kết nối theo task, nhưng phải đóng tài nguyên đúng và không coi connection đó là khóa duy nhất cho partition. Tránh tạo hàng nghìn thread trong mỗi task chỉ để tăng thông lượng mà chưa xét sink và memory.

Idempotent **không đồng nghĩa không tốn tài nguyên khi retry**. Request lặp vẫn dùng mạng, lookup, log và tài nguyên xử lý. Thiết kế cần cả tính đúng lẫn năng lực vận hành.

Giữ attempt metadata để điều tra; dùng danh tính nghiệp vụ để khử trùng. Hai loại ID có mục đích khác nhau và nên cùng xuất hiện trong quan sát, không thay thế nhau.

## 16. Transaction và phạm vi của lời hứa “một hiệu ứng”

Sink idempotent của lab có bảo đảm giới hạn: với database SQLite đang được giữ và cùng namespace/key/payload, hiệu ứng insert của thao tác không được tăng thêm khi request được xử lý lại.

Không suy ra một transaction toàn cục bao gồm:

```text
Spark output + HTTP sink + email + database khác + checkpoint
```

Các cửa sổ lỗi điển hình:

| Thiết kế | Cửa sổ lỗi |
|---|---|
| Ghi key “đã làm” trước, gọi API sau | Crash giữa hai bước làm key tồn tại nhưng hiệu ứng chưa có |
| Gọi API trước, ghi key sau | Crash làm hiệu ứng đã có nhưng không có key để nhận biết retry |
| Kiểm tra key, rồi tạo hiệu ứng không khóa | Hai request đồng thời cùng tạo hiệu ứng |
| Xóa dedup record quá sớm | Replay cũ được xem là thao tác mới |
| Khóa theo batch nhưng ghi từng hàng không nguyên tử | Batch lỗi một phần, retry có thể thiếu hoặc lặp hàng |
| Payload đổi nhưng key giữ nguyên không kiểm tra | Có thể bỏ mất cập nhật hoặc áp sai ý định |

Nếu sink lưu trạng thái “đang xử lý”, cần quy tắc ownership, lease/fencing hoặc cách tiếp tục khi worker mất. Một cờ in-progress vĩnh viễn có thể chặn thao tác mãi; một lease hết hạn không tự bảo đảm tác vụ cũ chưa còn chạy.

Thời gian lưu dedup record phải bao phủ các nguồn replay được hỗ trợ: task retry, sự cố kéo dài, application rerun và backfill. Nếu chính sách chỉ giữ bảy ngày mà backfill có thể gửi lại sau ba tháng, phải có cơ chế khác hoặc chấp nhận một phạm vi bảo đảm hẹp hơn và ghi rõ.

Một phép cập nhật “đặt giá trị tuyệt đối” có thể idempotent với cùng payload, nhưng vẫn có nguy cơ ghi đè giá trị mới bằng request cũ đến muộn. Cần version/precondition hoặc kiểm soát thứ tự theo hợp đồng. Idempotency và ordering là hai thuộc tính khác nhau.

Khi yêu cầu không thể hoàn tác, chẳng hạn gửi một thông báo ra ngoài, thao tác bù cũng không có nghĩa người nhận chưa từng thấy thông báo cũ. Giữ trạng thái giao nhận và phạm vi khôi phục chính xác thay vì ghi “rollback” chung chung.

## 17. Tách tính toán dữ liệu khỏi phát hành hiệu ứng

Một kiến trúc dễ kiểm soát hơn cho khối lượng lớn là để Spark tạo **ý định thao tác** thành dữ liệu có danh tính, rồi một thành phần phát hành chuyên trách xử lý giao tiếp với dịch vụ.

```mermaid
flowchart LR
    S[Nguồn có event_id/version] --> C[Spark tính toán thuần]
    C --> I[Bảng ý định có operation_key và payload]
    I --> V[Kiểm tra chất lượng và phạm vi]
    V --> D[Dispatcher có kiểm soát tải]
    D --> A[API nhận idempotency key]
    A --> R[Sổ kết quả/receipt]
    R --> Q[Đối soát ý định với hiệu ứng]
```

Bảng ý định nên giữ tối thiểu:

| Trường | Vai trò |
|---|---|
| operation_key | Danh tính ổn định của thao tác |
| event_id và event_version | Nguồn gốc nghiệp vụ |
| operation_type | Phân biệt hai hành động trên cùng sự kiện |
| payload hoặc tham chiếu payload | Nội dung cần thực hiện |
| payload_hash | Phát hiện cùng key khác nội dung |
| logic_version | Quy tắc biến đổi đã tạo ý định |
| source batch/watermark | Cửa sổ dữ liệu và khả năng chạy bù |
| trạng thái và receipt | Tiến độ giao nhận theo hợp đồng |

Không coi tên “outbox” là bảo đảm tự có. Nếu cập nhật dữ liệu nghiệp vụ và tạo outbox ở cùng database, có thể thiết kế một transaction bao cả hai. Nếu Spark ghi ở một hệ thống khác, cần kiểm tra cách commit, merge/unique và quan hệ giữa các bước. Một phép append có thể tự tạo ý định trùng khi chạy lại nếu không có cơ chế nhận diện phù hợp.

Dispatcher cũng có thể crash sau khi API thành công nhưng trước khi cập nhật trạng thái “đã gửi”. Nó vẫn phải gửi lại cùng operation_key hoặc tra cứu receipt. Tách thành phần giúp quản lý rate limit, retry, trạng thái chưa biết và đối soát; nó không loại bỏ bài toán idempotency phía cuối.

Nếu dịch vụ đích không hỗ trợ idempotency hoặc tra cứu kết quả theo danh tính client, cần thỏa thuận cơ chế dedup/transaction ở đích, thay đổi giao diện hoặc có quy trình đối soát phù hợp. Một ledger local đứng trước một API không idempotent không tự khép được cửa sổ lỗi giữa hai hệ thống.

Với connector ghi database, object storage hoặc lakehouse table, đọc chính xác phạm vi commit/retry của connector. Không mang cơ chế output commit của một định dạng sang một HTTP call tùy ý trong UDF/foreachPartition.

## 18. Structured Streaming và checkpoint không bao mọi hiệu ứng ngoài

Structured Streaming có cơ chế phục hồi và bảo đảm theo nguồn, chế độ xử lý và sink được sử dụng. Một lời gọi API tùy ý bên trong mã người dùng vẫn cần được thiết kế theo phạm vi của chính nó.

`foreachBatch` mặc định có bảo đảm ghi ít nhất một lần; batchId có thể hỗ trợ dedup khi sink được triển khai đúng. Nó không tự biến mọi thao tác HTTP trong batch thành một transaction chung. [ForeachBatch và bảo đảm ghi](https://spark.apache.org/docs/3.5.10/structured-streaming-programming-guide.html#using-foreach-and-foreachbatch).

Ví dụ một micro-batch có 100 sự kiện, API đã áp dụng 60 sự kiện rồi tiến trình mất. Nếu chỉ ghi “batch hoàn tất” ở cuối, retry batch có thể gửi lại 60 sự kiện. Nếu đánh dấu hoàn tất từ đầu, có thể bỏ 40 sự kiện chưa được áp dụng.

Các lựa chọn cần phân biệt:

- Sink hỗ trợ một commit nguyên tử cho toàn batch: dedup theo định danh batch có thể phù hợp nếu phạm vi query và dữ liệu được giữ đúng.
- Sink xử lý từng sự kiện độc lập: thường cần operation key từng sự kiện hoặc giao thức tương đương.
- Nhiều sink khác nhau: phải xét lỗi một phần giữa các sink, không chỉ checkpoint Spark.

BatchId cần được đặt trong phạm vi query/checkpoint hợp lệ; không coi batchId đơn độc là định danh toàn cục cho mọi query hoặc mọi lần tạo checkpoint mới. Không xóa checkpoint để “chạy lại cho sạch” rồi mặc định sink nhận đó là cùng batch.

Với foreach/foreachBatch, việc lấy hoặc ghi dữ liệu nhiều lần cũng có thể kích hoạt công việc bổ sung. Cache có thể hỗ trợ hiệu năng trong một callback, nhưng không thay thế nhận diện thao tác và commit ở sink.

Nếu replay/backfill một tập sự kiện ngoài luồng bình thường, quyết định rõ đang gửi lại **cùng ý định** hay tạo **ý định mới**. Cùng ý định giữ key; ý định sửa đổi có version và quy tắc xử lý rõ. Lấy runId mới làm key thường làm mất khả năng nhận biết replay của ý định cũ.

## 19. Quan sát, đối soát và phục hồi sau lỗi

Một bộ log đủ dùng nên nối được cả hai phía:

| Lớp | Trường truy vết |
|---|---|
| Spark | Application/job/stage, partition, attempt và taskAttemptId |
| Thao tác | Operation key, source event/version, loại thao tác |
| HTTP | Request/correlation ID, deadline, status và phân loại lỗi |
| Sink | Payload hash, receipt/effect ID, trạng thái commit |
| Điều phối | Batch/query hoặc mã công việc logic và revision |

Không cho các ID vận hành thay thế key nghiệp vụ. Cũng không ghi token, credential hoặc toàn bộ payload nhạy cảm chỉ để debug.

Các chỉ tiêu nên tách:

- Số ý định logic cần thực hiện.
- Số lần gửi/nhận request.
- Số request trùng được nhận biết.
- Số key xung đột payload.
- Số hiệu ứng đã commit.
- Số thao tác thành công, thất bại xác định hoặc chưa biết trạng thái.
- Độ trễ và số thao tác còn tồn.

Trong local sink, requests là số request hợp lệ đã được ghi trong transaction; nó không bao mọi packet, request invalid hoặc transaction bị rollback. Khi chẩn đoán production, phân biệt metric ingress HTTP với nhật ký nghiệp vụ đã commit.

Một truy vấn đối soát theo tập operation key tốt hơn chỉ so tổng units. Hai lỗi khác nhau có thể bù tổng cho nhau. Cần phát hiện:

```text
Ý định có nhưng chưa có hiệu ứng.
Hiệu ứng có nhưng không thuộc ý định hợp lệ.
Một key có nhiều hiệu ứng.
Cùng key nhưng payload/phiên bản khác.
Receipt đã có nhưng trạng thái điều phối chưa cập nhật.
```

Trình tự phục hồi:

1. Giữ log, phạm vi nguồn và receipt trước khi chạy lại.
2. Xác định những thao tác đã có hiệu ứng, chưa có và chưa biết.
3. Dùng status lookup hoặc gửi lại an toàn với cùng key theo hợp đồng.
4. Xử lý riêng xung đột payload, không gom vào retry tạm thời.
5. Đối soát lại theo key và payload sau khi tiếp tục.
6. Chỉ đóng sự cố khi phần chưa biết/còn thiếu được xử lý hoặc ghi rõ trách nhiệm và trạng thái.

Job Spark thất bại không phải lệnh “thực hiện bù toàn bộ” cho sink. Nếu đã ghi một phần, gửi một thao tác trừ/bù cho tất cả sự kiện có thể gây sai ở những sự kiện chưa từng được áp dụng. Phép bù cũng cần danh tính và hợp đồng nghiệp vụ riêng.

Bảng chẩn đoán lab:

| Dấu hiệu | Kiểm tra |
|---|---|
| Không retry sau lỗi chủ động | Master có đúng local[2,2] và lỗi có phải đúng ca chủ động không |
| Connection refused | Terminal A còn chạy, đúng port và cùng máy không |
| 409 bất ngờ | Namespace/key có được dùng với payload khác trước đó không |
| Naive có nhiều hơn 5 hiệu ứng | Namespace đã dùng, có thêm HTTP lỗi/retry hoặc chạy lại ứng dụng không |
| Idempotent có hơn 4 hiệu ứng | Đang xem đúng namespace/route/database và code transaction không |
| Idempotent ít hơn 4 hiệu ứng | Job đã hoàn tất chưa; event nào thiếu, request nào chưa thành công |
| Output Spark có 4 nhưng sink tổng 110 | Đây là khác biệt được thiết kế trong ca naive retry |
| SQLite database locked | Có tiến trình/transaction khác giữ lock quá lâu; đọc log và kiểm tra môi trường |

Nếu dừng dịch vụ ở terminal A bằng Ctrl+C rồi mở lại với cùng database, sổ operation còn tồn tại. Muốn thử replay cùng sự kiện sau restart, giữ namespace/key/payload cũ và quan sát effects không tăng ở endpoint idempotent; số request vẫn tăng.

Sau khi hoàn tất, dừng dịch vụ lab bằng Ctrl+C. Giữ SQLite và log nếu cần làm bằng chứng; không có bước xóa dữ liệu bắt buộc. Không dùng URL loopback của ví dụ trên một cluster nhiều máy vì loopback của executor trỏ về máy executor, không phải máy chạy server.

## 20. Bài tập và phần tự đối chiếu

### Đề bài

1. Trong ca retry, vì sao Spark nhận bốn sự kiện nhưng endpoint naive ghi năm hiệu ứng?
2. Tính tổng units đúng và tổng naive khi E01 lặp một lần. Số request kỳ vọng có thay đổi khi dùng idempotent không?
3. Task timeout sau POST có chứng minh sink chưa commit không? Có những trạng thái nào cần phân biệt?
4. Vì sao taskAttemptId không phù hợp làm key cho cùng thao tác E01 qua các lần thử?
5. Một UUID mới được tạo trong mỗi lần gọi API có chống trùng không? Nếu UUID được tạo trước và lưu vào bảng ý định thì khác thế nào?
6. Trong ca two-actions không gây lỗi, điều gì khiến endpoint naive có thể tạo tám hiệu ứng?
7. Hãy chỉ ra cửa sổ lỗi của cách “gọi API rồi ghi key thành công” ở database local.
8. Cùng key và units thay từ 10 thành 11 nên được xử lý thế nào theo giao thức lab? Vì sao không bỏ qua im lặng?
9. Tắt speculation và cache RDD có đủ bảo đảm không lặp hiệu ứng không?
10. Nếu một batch đã gửi 60/100 sự kiện rồi mất tiến trình, checkpoint hoặc batchId đơn độc có tự hoàn tác 60 hiệu ứng không?
11. Vì sao bảng ý định + dispatcher vẫn cần API idempotent hoặc cơ chế tương đương ở đích?
12. Thiết kế log và phép đối soát để biết event nào thiếu, lặp hoặc chưa biết trạng thái.
13. Thực hiện các ca local nếu có môi trường phù hợp. Ghi rõ số liệu trước/sau phép thử payload xung đột; đánh dấu chưa chạy ở phần chưa thực hiện.

### Tự đối chiếu

1. Attempt 0 của P0 đã commit E01 rồi lỗi. Attempt mới gửi lại E01 và tiếp tục. Spark chỉ nhận output task thành công nhưng không xóa hiệu ứng của attempt thất bại.
2. Đúng là `10 + 20 + 30 + 40 = 100`; naive thêm E01 = 10 nên thành 110. Trong ca được kiểm soát, cả hai endpoint nhận năm request; idempotent chỉ giữ bốn hiệu ứng.
3. Không. Request có thể chưa tới server, đang xử lý, đã commit nhưng response mất, hoặc server đã trả một lỗi xác định. Cần idempotency/status lookup theo hợp đồng để xử lý trạng thái chưa biết.
4. Nó đổi khi retry, làm cùng thao tác có key mới và dễ tạo thêm hiệu ứng. Dùng event/operation identity ổn định, còn taskAttemptId dùng cho quan sát.
5. UUID mới mỗi attempt không nhận biết được retry. UUID được tạo một lần cho ý định và lưu bền vững có thể dùng lại để nhận biết cùng thao tác.
6. RDD sent chưa được lưu, mỗi collect tính lại đường mã có HTTP. Không cần task failure để cùng thao tác được gửi thêm lần nữa.
7. API có thể đã commit, sau đó client crash trước khi ghi key. Retry không thấy key và gọi API lần nữa. Database local không bao transaction của API khác.
8. Trả 409, không thêm hiệu ứng; cần giải quyết thay đổi ý định/phiên bản có chủ đích. Bỏ qua có thể làm mất một cập nhật, còn áp lại có thể làm sai thao tác cũ.
9. Không. Retry, tính lại cache mất, nhiều action/rerun và cửa sổ HTTP vẫn cần được xử lý. Các biện pháp đó có thể ảnh hưởng hiệu năng hoặc một nguồn lặp, không thay giao thức sink.
10. Không. Phải xử lý trạng thái từng thao tác hoặc một giao thức batch nguyên tử đúng phạm vi. Checkpoint Spark không tự rollback HTTP.
11. Dispatcher có thể mất sau khi API thành công nhưng trước khi ghi receipt/trạng thái. Khi tiếp tục, nó vẫn cần nhận biết cùng thao tác ở đích.
12. Nối operation key và payload hash với Spark attempt, HTTP correlation ID và sink receipt. So tập ý định với tập hiệu ứng, kiểm tra key thiếu/lặp/xung đột và phần chưa biết.
13. Kết quả kỳ vọng chỉ áp dụng khi đúng namespace mới, một lỗi được tạo và không có lỗi ngoài dự kiến. Sau request xung đột, số requests tăng thêm; effects và units phải giữ nguyên.

Mẫu ghi nhận thí nghiệm:

```text
Spark/Python/Java va master:
Ma/revision va cau hinh retry/speculation:
Database sink va namespace:
Tap operation key, payload va so units du kien:
Scenario: retry / two-actions / concurrent:
Application ID va log:
Task attempt quan sat:
So output Spark chap nhan:
Request / hieu ung / tong units tai sink:
Receipt/key/payload conflict:
Ket qua truoc va sau replay:
Phan chua thuc hien hoac loi ngoai du kien:
Pham vi bao dam cua sink va gioi han:
```

Khả năng chạy lại task là một phần của cách Spark phục hồi. Tính đúng của tác dụng phụ cần một thiết kế bổ sung: danh tính thao tác ổn định, giao thức nhận lặp, commit phù hợp và đối soát trạng thái ở nơi hiệu ứng thực sự được ghi nhận.