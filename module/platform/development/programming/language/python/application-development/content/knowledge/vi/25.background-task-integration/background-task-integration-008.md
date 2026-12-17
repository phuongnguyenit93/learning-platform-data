# Nghiệm thu chuỗi công việc với worker thực qua tình huống dừng giữa chừng, chạy lại, giao trùng và phục hồi

> **Trọng tâm bài học:** Nghiệm thu chuỗi tác vụ bằng worker chạy ở tiến trình riêng, quan sát cả cửa sổ chết trước ACK và dữ liệu sau phục hồi. **Nguyên tắc cốt lõi:** Lượt giao có thể lặp, nên phải bảo vệ hiệu ứng bằng khóa nghiệp vụ bền vững và kiểm chứng bất biến thay vì suy thành công từ log hoặc mã thoát.

## Mục tiêu học tập

- Khởi động worker như một tiến trình hệ điều hành độc lập, lấy được PID, dừng nó và khởi động một worker mới trên cùng trạng thái hàng đợi.
- Phân biệt dừng mềm, chết đột ngột, gửi lại yêu cầu nghiệp vụ và giao trùng thông điệp.
- Chứng minh hiệu ứng không bị nhân đôi khi worker chết ở khoảng giữa ghi hiệu ứng và xác nhận việc.
- Kiểm tra việc phục hồi bằng dữ liệu lưu bền, số lần nhận việc, trạng thái chuỗi và mã thoát, thay vì chỉ nhìn dòng log cuối.
- Phân định kết luận chỉ đúng với fixture và liệt kê phần cần kiểm chứng thêm trên hệ thống hàng đợi được chọn cho ứng dụng thực tế.

## 1. Bối cảnh và ranh giới nghiệm thu

Một hàm chạy đúng khi được gọi trực tiếp chưa chứng minh tác vụ nền chạy đúng. Worker có thể chết sau khi ghi kết quả nhưng trước khi xác nhận thông điệp; thông điệp có thể được giao lại; hai worker có thể nhận hai bản sao của cùng một yêu cầu. Nếu chỉ kiểm tra giá trị trả về của hàm, các cửa sổ lỗi đó không xuất hiện.

Bài này xây dựng một bài nghiệm thu cục bộ cho ứng dụng Python: tiến trình gửi việc, tiến trình worker và trạng thái bền vững được tách biệt. Chuỗi công việc gồm **kiểm tra dữ liệu → kết xuất báo cáo giả → lưu trữ giả**. Mọi đầu vào đều tổng hợp; mọi hiệu ứng đều là bản ghi trong một cơ sở dữ liệu SQLite dùng một lần. Không gửi email, không gọi API, không kết nối broker hay cơ sở dữ liệu sản xuất và không ghi vào kho tài liệu thật.

Đây là kiểm thử tích hợp của cơ chế điều phối, không phải bài benchmark hay hướng dẫn cấu hình dịch vụ sản xuất. Chương trình thử dùng thư viện chuẩn Python 3, Bash và SQLite do Python cung cấp. Không cần cài gói, mở cổng mạng hay tải ảnh container. Máy chạy cần cho phép tạo tiến trình con và gửi tín hiệu theo kiểu POSIX. Không chạy các lệnh `kill` trong bài lên PID của một dịch vụ đang sử dụng.

Trong một ứng dụng web, request handler đóng vai trò tiến trình gửi việc; trong ứng dụng CLI, lệnh người dùng chạy giữ vai trò đó. Cả hai đều không được coi việc nhận yêu cầu là bằng chứng chuỗi đã hoàn tất. Trạng thái phải được đọc lại từ kho bền vững.

## 2. Hợp đồng của chuỗi và các bất biến

### 2.1. Các danh tính không được nhập làm một

| Danh tính | Ví dụ | Dùng để làm gì |
|---|---|---|
| Yêu cầu nghiệp vụ, `flow_id` | `duplicate-demo` | Gửi lại cùng yêu cầu không tạo chuỗi mới |
| Bước logic, `(flow_id, stage)` | `duplicate-demo/render` | Khóa chống lặp của hiệu ứng nghiệp vụ |
| Lượt giao, `job_id` | Một UUID | Theo dõi một thông điệp cụ thể trong hàng đợi |
| Lượt sở hữu, `token` | Một UUID mới mỗi lần nhận | Ngăn worker cũ xác nhận thay một worker đã nhận lại việc |

Hai thông điệp có `job_id` khác nhau vẫn có thể đại diện cho cùng một bước logic. Chống trùng theo `job_id` vì thế không đủ. Ngược lại, tái sử dụng `flow_id` cho một yêu cầu mới có nội dung khác sẽ làm mất việc hợp lệ. Fixture dùng payload cố định `demo`; ứng dụng thực cần ràng buộc khóa idempotency với nội dung hoặc phiên bản yêu cầu.

### 2.2. Đầu ra được chấp nhận

Với một chuỗi thành công, phải có đúng ba hiệu ứng:

| Bước | Giá trị được lưu |
|---|---|
| `validate` | `valid:demo` |
| `render` | `report:valid:demo` |
| `archive` | `archive:report:valid:demo` |

Các bất biến quan trọng:

1. Mỗi `(flow_id, stage)` có nhiều nhất một hiệu ứng được lưu.
2. Bước sau chỉ được công bố khi bước trước đã có hiệu ứng và được hoàn tất hợp lệ.
3. Công bố bước kế tiếp và xác nhận thông điệp hiện tại nằm trong **cùng giao dịch** của fixture.
4. Một worker mất quyền sở hữu không được xác nhận hoặc thay trạng thái thông điệp của chủ mới.
5. `flow.status = done` chỉ được ghi khi bước `archive` được hoàn tất, không phải ngay khi gửi chuỗi.
6. Khi có giao trùng, số thông điệp có thể tăng nhưng số hiệu ứng logic vẫn bằng ba.
7. Lỗi tạm thời có giới hạn thử lại; lỗi không xác định không được thử vô hạn.

```mermaid
flowchart TD
    A["Producer gửi flow_id"] --> B["Hàng đợi bền vững của bước hiện tại"]
    B --> C["Worker nhận việc với token mới"]
    C --> D["Ghi effect hoặc đọc effect đã có"]
    D --> E["Giao dịch ACK và công bố successor"]
    E -->|Còn bước| F["Bước kế tiếp: render hoặc archive"]
    F --> B
    E -->|Đã hoàn tất archive| G["Flow done và ba hiệu ứng logic"]
    C -->|Chết trước effect| H["Delivery running chờ hết lease"]
    D -->|Chết trước ACK| H
    H -->|Nhận lại cùng job_id| C
```

Hai lần commit ở mỗi bước cố ý tạo ra cửa sổ lỗi cần nghiệm thu. Nếu worker chết sau commit hiệu ứng, thông điệp vẫn đang chạy nhưng hiệu ứng đã tồn tại. Worker mới phải nhận lại thông điệp, nhận ra hiệu ứng cũ, rồi hoàn tất phần xác nhận và công bố bước sau.

### 2.3. Mô hình giao việc

Thông điệp chuyển qua các trạng thái:

```text
queued -> running -> done
             |
             +-- lỗi tạm thời -> queued, có available_at
             +-- hết số lần thử / lỗi không dự kiến -> failed
             +-- hết lease -> worker khác nhận lại, token mới
```

`lease_until` là hạn sở hữu tạm thời. Hết hạn không có nghĩa hiệu ứng chưa xảy ra; nó chỉ cho phép thử nhận lại. Fixture dùng thời gian hệ thống trên cùng một máy, giao dịch SQLite ngắn và khóa ghi để nhận việc nguyên tử. Nó không mô phỏng lệch đồng hồ giữa nhiều máy, mạng phân vùng hay heartbeat của một broker thực.

## 3. Chuẩn bị vùng thử dùng một lần

Chạy trong **một phiên Bash riêng**, với Python 3 có sẵn. Chỉ sao chép và chạy mã trong vùng thử sau; không thay `LAB_DB` bằng đường dẫn của ứng dụng thật.

```bash
set -euo pipefail
LAB_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/python-worker-lab.XXXXXX")
export LAB_ROOT
export LAB_DB="$LAB_ROOT/lab.sqlite3"
touch "$LAB_ROOT/.worker-lab-owned"
printf 'Vùng thử: %s\n' "$LAB_ROOT"
```

Lưu chương trình ở mục tiếp theo thành `$LAB_ROOT/lab.py`. Chương trình kiểm tra dấu sở hữu và tên cơ sở dữ liệu trước khi mở. Lệnh `init` từ chối cơ sở dữ liệu đã tồn tại; không có lệnh xóa hoặc đặt lại dữ liệu tùy ý.

Đây là **mã để người học chủ động chạy trong fixture**, không phải lời yêu cầu thao tác lên hệ thống của bên khác. Hãy giữ riêng PID và log của từng ca thử.

## 4. Sản phẩm mẫu: hàng đợi bền vững và worker độc lập

Kịch bản đầu-cuối là yêu cầu `baseline` với payload cố định `demo`: producer gửi bước `validate`, worker riêng lần lượt tạo `valid:demo`, `report:valid:demo`, `archive:report:valid:demo`, rồi lưu flow `done`. Sản phẩm gồm toàn bộ `lab.py` dưới đây và các lệnh khởi tạo, chạy, `inspect`, `verify` ở mục 5; đầu ra nghiệm thu là `PASS`, ba delivery đã `done` và ba effect đúng giá trị. Nhánh ngoại lệ ở mục 9 dùng cùng chương trình nhưng dừng worker sau commit `render`, trước ACK; worker mới phải dùng lại effect cũ, không tạo báo cáo thứ hai. Các lựa chọn thiết kế được phân tích ngay sau mã.

`effects` vừa là kết quả, vừa là hiệu ứng nghiệp vụ tổng hợp cần bảo vệ. Ràng buộc khóa chính của bảng này là hàng rào chống trùng cuối cùng. `published` ghi nhận bước nào đã được công bố chính thức; lệnh `duplicate` cố ý đi đường khác để tạo thêm một lượt giao cho cùng bước logic.

```python
# lab.py -- chi dung trong thu muc tam do ban so huu
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import signal
import sqlite3
import time
import uuid

STAGES = ("validate", "render", "archive")
MAX_ATTEMPTS = 3
STOP = False
ROOT = Path(os.environ["LAB_ROOT"]).resolve()
DB = Path(os.environ["LAB_DB"]).resolve()
if (not ROOT.name.startswith("python-worker-lab.")
        or not (ROOT / ".worker-lab-owned").is_file()
        or DB.parent != ROOT or DB.name != "lab.sqlite3"):
    raise SystemExit("Refuse: not an owned disposable fixture")


class LostLease(Exception):
    pass


class Retryable(Exception):
    pass


def event(name, **fields):
    print(json.dumps({"event": name, "pid": os.getpid(),
                      "time": round(time.time(), 3), **fields}), flush=True)


def connect():
    c = sqlite3.connect(DB, timeout=10, isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c


@contextmanager
def transaction():
    c = connect()
    try:
        c.execute("BEGIN IMMEDIATE")
        yield c
        c.commit()
    except BaseException:
        c.rollback()
        raise
    finally:
        c.close()


def initialize():
    if DB.exists():
        raise SystemExit("Refuse: database already exists")
    c = connect()
    try:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript("""
        CREATE TABLE flows(
            id TEXT PRIMARY KEY, payload TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('pending','done')));
        CREATE TABLE jobs(
            id TEXT PRIMARY KEY, flow_id TEXT NOT NULL REFERENCES flows(id),
            stage INTEGER NOT NULL CHECK(stage BETWEEN 0 AND 2),
            state TEXT NOT NULL
                CHECK(state IN ('queued','running','done','failed')),
            attempts INTEGER NOT NULL DEFAULT 0,
            available_at REAL NOT NULL, lease_until REAL, token TEXT,
            last_error TEXT);
        CREATE TABLE published(
            flow_id TEXT NOT NULL REFERENCES flows(id), stage INTEGER NOT NULL,
            PRIMARY KEY(flow_id, stage));
        CREATE TABLE effects(
            flow_id TEXT NOT NULL REFERENCES flows(id), stage INTEGER NOT NULL,
            value TEXT NOT NULL, PRIMARY KEY(flow_id, stage));
        CREATE TABLE faults(
            flow_id TEXT NOT NULL REFERENCES flows(id), stage INTEGER NOT NULL,
            remaining INTEGER NOT NULL, PRIMARY KEY(flow_id, stage));
        """)
    finally:
        c.close()
    event("initialized", database=str(DB))


def new_delivery(c, flow, stage):
    job_id = str(uuid.uuid4())
    c.execute("""INSERT INTO jobs
                 (id,flow_id,stage,state,available_at)
                 VALUES (?,?,?,'queued',?)""",
              (job_id, flow, stage, time.time()))
    return job_id


def publish_once(c, flow, stage):
    inserted = c.execute("INSERT OR IGNORE INTO published VALUES (?,?)",
                         (flow, stage)).rowcount
    if inserted:
        new_delivery(c, flow, stage)


def submit(flow):
    with transaction() as c:
        inserted = c.execute("INSERT OR IGNORE INTO flows VALUES (?,'demo','pending')",
                             (flow,)).rowcount
        publish_once(c, flow, 0)
    event("submitted" if inserted else "submission_deduplicated", flow=flow)


def inject_duplicate(flow, stage):
    with transaction() as c:
        job_id = new_delivery(c, flow, stage)
    event("duplicate_enqueued", flow=flow, stage=STAGES[stage], job_id=job_id)


def set_fault(flow, stage, times):
    if not 1 <= times <= 9:
        raise SystemExit("times must be between 1 and 9")
    with transaction() as c:
        c.execute("INSERT OR REPLACE INTO faults VALUES (?,?,?)",
                  (flow, stage, times))
    event("fault_configured", flow=flow, stage=STAGES[stage], times=times)


def claim(lease):
    with transaction() as c:
        now = time.time()
        c.execute("""UPDATE jobs SET state='failed', token=NULL, lease_until=NULL,
                     last_error='lease expired at attempt limit'
                     WHERE state='running' AND lease_until<=?
                     AND attempts>=?""", (now, MAX_ATTEMPTS))
        row = c.execute("""SELECT * FROM jobs WHERE attempts<? AND
                     ((state='queued' AND available_at<=?) OR
                      (state='running' AND lease_until<=?))
                     ORDER BY available_at,id LIMIT 1""",
                        (MAX_ATTEMPTS, now, now)).fetchone()
        if row is None:
            return None
        token = str(uuid.uuid4())
        c.execute("""UPDATE jobs SET state='running', attempts=attempts+1,
                     token=?, lease_until=? WHERE id=?""",
                  (token, now + lease, row["id"]))
        return dict(c.execute("SELECT * FROM jobs WHERE id=?",
                              (row["id"],)).fetchone())


def require_owner(c, job):
    row = c.execute("SELECT * FROM jobs WHERE id=?", (job["id"],)).fetchone()
    if (row is None or row["state"] != "running"
            or row["token"] != job["token"]
            or row["lease_until"] <= time.time()):
        raise LostLease("ownership expired or changed")


def apply_effect(job):
    flow, stage = job["flow_id"], job["stage"]
    transient = False
    with transaction() as c:
        require_owner(c, job)
        exists = c.execute("SELECT value FROM effects WHERE flow_id=? AND stage=?",
                           (flow, stage)).fetchone()
        if exists is not None:
            return False
        fault = c.execute("SELECT remaining FROM faults WHERE flow_id=? AND stage=?",
                          (flow, stage)).fetchone()
        if fault is not None and fault["remaining"] > 0:
            c.execute("UPDATE faults SET remaining=remaining-1 WHERE flow_id=? AND stage=?",
                      (flow, stage))
            transient = True
        else:
            if stage == 0:
                source = c.execute("SELECT payload FROM flows WHERE id=?",
                                   (flow,)).fetchone()["payload"]
            else:
                previous = c.execute("SELECT value FROM effects WHERE flow_id=? AND stage=?",
                                     (flow, stage - 1)).fetchone()
                if previous is None:
                    raise Retryable("predecessor not committed")
                source = previous["value"]
            value = ("valid:", "report:", "archive:")[stage] + source
            c.execute("INSERT INTO effects VALUES (?,?,?)", (flow, stage, value))
    # Raise AFTER commit so the synthetic fault is consumed exactly once.
    if transient:
        raise Retryable("synthetic temporary failure")
    return True


def finish(job):
    with transaction() as c:
        require_owner(c, job)
        effect = c.execute("SELECT 1 FROM effects WHERE flow_id=? AND stage=?",
                           (job["flow_id"], job["stage"])).fetchone()
        if effect is None:
            raise RuntimeError("cannot ACK without durable effect")
        if job["stage"] < 2:
            publish_once(c, job["flow_id"], job["stage"] + 1)
        else:
            c.execute("UPDATE flows SET status='done' WHERE id=?", (job["flow_id"],))
        c.execute("UPDATE jobs SET state='done', token=NULL, lease_until=NULL WHERE id=?",
                  (job["id"],))


def release(job, reason, permanent=False):
    with transaction() as c:
        require_owner(c, job)
        failed = permanent or job["attempts"] >= MAX_ATTEMPTS
        state = "failed" if failed else "queued"
        delay = min(0.2 * 2 ** (job["attempts"] - 1), 2.0)
        c.execute("""UPDATE jobs SET state=?, available_at=?, token=NULL,
                     lease_until=NULL, last_error=? WHERE id=?""",
                  (state, time.time() + delay, reason, job["id"]))
    event("failed" if failed else "retry_scheduled", job_id=job["id"], reason=reason)


def request_stop(_signum, _frame):
    global STOP
    STOP = True


def checkpoint(job, where, selected):
    point = STAGES[job["stage"]] + ":" + where
    if selected == point:
        event("paused", point=point, job_id=job["id"], token=job["token"])
        # A bounded test gate, not a production long-running task.
        deadline = time.monotonic() + 10
        while not STOP and time.monotonic() < deadline:
            time.sleep(0.02)


def pending():
    c = connect()
    try:
        return c.execute("SELECT count(*) FROM jobs WHERE state IN ('queued','running')").fetchone()[0]
    finally:
        c.close()


def worker(args):
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    deadline = time.monotonic() + args.max_seconds
    event("worker_started")
    while not STOP:
        if time.monotonic() >= deadline:
            event("worker_deadline", pending=pending())
            return 2
        job = claim(args.lease)
        if job is None:
            if args.drain and pending() == 0:
                break
            time.sleep(0.05)
            continue
        event("claimed", job_id=job["id"], flow=job["flow_id"],
              stage=STAGES[job["stage"]], attempt=job["attempts"], token=job["token"])
        try:
            checkpoint(job, "after-claim", args.pause)
            time.sleep(args.work_delay)
            applied = apply_effect(job)
            event("effect_applied" if applied else "effect_already_exists",
                  job_id=job["id"], flow=job["flow_id"], stage=STAGES[job["stage"]])
            checkpoint(job, "after-effect", args.pause)
            finish(job)
            event("acked", job_id=job["id"])
        except LostLease as exc:
            event("lease_lost", job_id=job["id"], reason=str(exc))
        except Exception as exc:
            try:
                release(job, str(exc), permanent=not isinstance(exc, Retryable))
            except LostLease:
                event("lease_lost_before_release", job_id=job["id"])
    event("worker_stopped", graceful=STOP, pending=pending())
    c = connect()
    try:
        failed = c.execute("SELECT count(*) FROM jobs WHERE state='failed'").fetchone()[0]
    finally:
        c.close()
    return 1 if failed else 0


def inspect_flow(flow):
    c = connect()
    try:
        for table in ("flows", "jobs", "effects", "published", "faults"):
            key = "id" if table == "flows" else "flow_id"
            rows = c.execute(f"SELECT * FROM {table} WHERE {key}=?", (flow,)).fetchall()
            print(json.dumps({"table": table, "rows": [dict(r) for r in rows]}))
    finally:
        c.close()


def verify(flow, job_count, reclaimed):
    # Explicit checks, not 'assert': python -O must not disable acceptance checks.
    c = connect()
    try:
        errors = []
        f = c.execute("SELECT status FROM flows WHERE id=?", (flow,)).fetchone()
        if f is None or f["status"] != "done":
            errors.append("flow is not done")
        effects = c.execute("SELECT stage,value FROM effects WHERE flow_id=? ORDER BY stage",
                            (flow,)).fetchall()
        expected = [(0, "valid:demo"), (1, "report:valid:demo"),
                    (2, "archive:report:valid:demo")]
        if [tuple(r) for r in effects] != expected:
            errors.append("wrong or missing logical effects")
        jobs = c.execute("SELECT stage,state,attempts FROM jobs WHERE flow_id=?", (flow,)).fetchall()
        if len(jobs) != job_count or any(r["state"] != "done" for r in jobs):
            errors.append("unexpected deliveries or unfinished deliveries")
        published = c.execute("SELECT stage FROM published WHERE flow_id=? ORDER BY stage",
                              (flow,)).fetchall()
        if [r["stage"] for r in published] != [0, 1, 2]:
            errors.append("canonical successors not published exactly once")
        if reclaimed is not None:
            stage = STAGES.index(reclaimed)
            if not any(r["stage"] == stage and r["attempts"] >= 2 for r in jobs):
                errors.append("no evidence that selected stage was retried")
        if errors:
            event("FAIL", flow=flow, errors=errors)
            return 1
        event("PASS", flow=flow, deliveries=len(jobs), logical_effects=len(effects))
        return 0
    finally:
        c.close()


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    p = sub.add_parser("submit"); p.add_argument("flow")
    p = sub.add_parser("duplicate"); p.add_argument("flow")
    p.add_argument("stage", choices=STAGES)
    p = sub.add_parser("fault"); p.add_argument("flow")
    p.add_argument("stage", choices=STAGES); p.add_argument("--times", type=int, default=1)
    p = sub.add_parser("inspect"); p.add_argument("flow")
    p = sub.add_parser("verify"); p.add_argument("flow")
    p.add_argument("--jobs", type=int, default=3)
    p.add_argument("--reclaimed", choices=STAGES)
    p = sub.add_parser("worker")
    p.add_argument("--drain", action="store_true")
    p.add_argument("--lease", type=float, default=2.0)
    p.add_argument("--work-delay", type=float, default=0.0)
    p.add_argument("--max-seconds", type=float, default=20.0)
    p.add_argument("--pause", choices=[s + ":" + w for s in STAGES
                                      for w in ("after-claim", "after-effect")])
    args = parser.parse_args()
    if args.command == "init":
        initialize()
    else:
        if not DB.is_file():
            raise SystemExit("Run init in the fixture first")
        if args.command == "submit": submit(args.flow)
        elif args.command == "duplicate": inject_duplicate(args.flow, STAGES.index(args.stage))
        elif args.command == "fault": set_fault(args.flow, STAGES.index(args.stage), args.times)
        elif args.command == "inspect": inspect_flow(args.flow)
        elif args.command == "verify": return verify(args.flow, args.jobs, args.reclaimed)
        elif args.command == "worker":
            if not (1 <= args.lease <= 10 and 0 <= args.work_delay <= 0.5
                    and 1 <= args.max_seconds <= 60):
                raise SystemExit("Invalid bounded fixture timing")
            return worker(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Không thay thế fixture bằng chế độ “eager”, gọi thẳng hàm xử lý trong tiến trình kiểm thử hoặc mock `claim`. Các cách đó hữu ích cho unit test, nhưng không chứng minh được tiến trình worker có thể chết và được thay thế.

### Những điểm thiết kế cần đọc trong mã

- `BEGIN IMMEDIATE` tuần tự hóa các giao dịch ghi, bao gồm bước chọn và đánh dấu nhận việc. Hai worker không thể cùng nhận **một** thông điệp trong cùng thời hạn sở hữu.
- Hai thông điệp khác nhau của cùng bước vẫn có thể cùng chạy. Khóa chính `(flow_id, stage)` và kiểm tra bên trong giao dịch mới bảo vệ hiệu ứng logic.
- `apply_effect` ghi hiệu ứng trước; `finish` kiểm tra quyền sở hữu một lần nữa, công bố bước sau và xác nhận. Nếu token đã thay đổi, worker cũ không có quyền cập nhật thông điệp.
- Dòng log `effect_applied` nằm sau commit. Tuy nhiên worker vẫn có thể chết trước khi in dòng này. **Dữ liệu trong DB mới là bằng chứng**, không phải sự có mặt của log.
- Hết lease ở lần thử cuối đưa thông điệp về `failed`. Không có vòng lặp nhận lại vô hạn một thông điệp đã hết ngân sách.
- Mã thoát worker: `0` khi dừng bình thường và không có thông điệp `failed` trong fixture; `1` khi có thông điệp `failed`; `2` khi hết thời hạn chạy. Một lần dừng mềm mã `0` có thể vẫn để lại bước tiếp theo đang chờ. Mã thoát không thay cho `verify`.
- `--drain` chỉ dùng khi không còn producer đang gửi thêm việc. Nó thoát khi không còn thông điệp `queued` hoặc `running`; không phải giao thức đóng hàng đợi an toàn với producer liên tục.

## 5. Khởi tạo và kiểm tra đường đi chuẩn

Đặt bí danh hàm trong chính phiên Bash đã tạo vùng thử:

```bash
lab() { python3 "$LAB_ROOT/lab.py" "$@"; }
lab init
lab submit baseline
lab worker --drain > "$LAB_ROOT/baseline.log" 2>&1
lab inspect baseline
lab verify baseline
```

Kết quả mong đợi:

- `flows`: một dòng `baseline`, trạng thái `done`.
- `jobs`: ba dòng, đều `done`, mỗi dòng `attempts=1`.
- `effects`: ba giá trị đúng ở mục 2.2.
- `published`: đúng ba bước `0, 1, 2`.
- `verify`: sự kiện `PASS`, `deliveries=3`, `logical_effects=3`, mã thoát `0`.

PID trong `baseline.log` khác PID của các lệnh `submit` và `verify`. Worker đã thực sự mở DB và lấy việc từ một tiến trình độc lập; không nhận trạng thái bộ nhớ từ tiến trình gửi việc.

### Gửi lại cùng yêu cầu sau khi đã thành công

```bash
lab submit baseline
lab worker --drain > "$LAB_ROOT/baseline-rerun.log" 2>&1
lab verify baseline
```

Lần gửi thứ hai phải in `submission_deduplicated`. Không phát sinh thêm ba thông điệp và không làm lại chuỗi. Đây là tính idempotent ở ranh giới tiếp nhận yêu cầu, khác với chống giao trùng ở từng bước.

## 6. Điểm chặn có thể quan sát, không đoán thời gian bằng `sleep`

Để gửi tín hiệu vào đúng cửa sổ lỗi, chờ worker công bố rằng nó đã đến điểm chặn. Không dùng một khoảng `sleep 1` rồi hy vọng worker đang ở đúng chỗ.

```bash
wait_point() {
  local pid="$1" log="$2" point="$3"
  for ((i=0; i<200; i++)); do
    if grep -q "\"point\": \"$point\"" "$log"; then
      return 0
    fi
    if ! kill -0 "$pid" 2>/dev/null; then
      cat "$log"
      return 1
    fi
    sleep 0.02
  done
  printf 'Không tới điểm chặn: %s\n' "$point" >&2
  cat "$log"
  return 1
}
```

Điểm chặn chỉ là một cổng thử có giới hạn mười giây. Trong các lệnh tiếp theo, `python3` được khởi động trực tiếp ở nền bằng `&` để `$!` là PID Python, không phải PID của một hàm shell trung gian. Gửi tín hiệu ngay sau khi `wait_point` trả thành công. Nếu không đến được điểm chặn, ca thử thất bại ở bước thiết lập; không được ghi nhận là đã kiểm tra phục hồi.

## 7. Dừng mềm giữa chuỗi và tiếp tục phần còn lại

Dừng mềm phải ngừng nhận việc mới, cho phép thông điệp đang giữ hoàn tất, rồi thoát. Nó không nhất thiết chạy hết toàn bộ chuỗi.

```bash
lab submit graceful
python3 "$LAB_ROOT/lab.py" worker --drain --lease 5 \
  --pause render:after-effect > "$LAB_ROOT/graceful.log" 2>&1 &
pid=$!
wait_point "$pid" "$LAB_ROOT/graceful.log" render:after-effect
kill -TERM "$pid"
wait "$pid"
lab inspect graceful

# Một tiến trình mới, không phải tiếp tục chạy hàm ở tiến trình cũ.
lab worker --drain > "$LAB_ROOT/graceful-resume.log" 2>&1
lab verify graceful
```

Tại lần `inspect` trước phục hồi, `validate` và `render` phải `done`, `archive` phải `queued`, còn `flow` vẫn `pending`. Worker nhìn thấy cờ dừng tại cổng thử, hoàn tất `finish(render)`, rồi thoát trước vòng nhận việc tiếp theo. Sau khi worker mới chạy, chuỗi hoàn tất với ba lượt giao, không thêm hiệu ứng.

Nếu tín hiệu tới quá muộn làm lease hết hạn, kiểm tra log `lease_lost` và DB; đó không còn là ca dừng mềm đúng cửa sổ dự kiến. Tạo vùng thử mới nếu cần chạy lại trọn bộ, hoặc dùng một `flow_id` mới và lưu lại nguyên nhân ca cũ không hợp lệ.

## 8. Chết đột ngột sau khi nhận nhưng trước hiệu ứng

Ca này kiểm tra việc nhận một thông điệp không làm mất thông điệp đó khi worker biến mất.

```bash
lab submit before-effect
python3 "$LAB_ROOT/lab.py" worker --drain \
  --pause validate:after-claim > "$LAB_ROOT/before-effect.log" 2>&1 &
pid=$!
wait_point "$pid" "$LAB_ROOT/before-effect.log" validate:after-claim
kill -KILL "$pid"
if wait "$pid"; then
  printf 'FAIL: worker đáng lẽ phải bị kết thúc bất thường\n' >&2
  exit 1
fi
lab inspect before-effect

lab worker --drain > "$LAB_ROOT/before-effect-recovery.log" 2>&1
lab verify before-effect --reclaimed validate
```

Ngay sau khi worker chết, phải thấy `validate` còn `running`, chưa có hiệu ứng và chưa có bước `render`. Không có callback hoặc `finally` nào được trông đợi chạy sau `SIGKILL`.

Worker phục hồi có thể phải đợi đến khi lease hai giây hết hạn. Sau đó nó nhận lại cùng `job_id`, tăng `attempts` và dùng token mới. Điều kiện nghiệm thu cuối: ba thông điệp đều `done`, ba hiệu ứng đúng, và bước `validate` có ít nhất hai lần nhận. Việc chỉ thấy một worker mới khởi động nhưng không có bằng chứng nhận lại là chưa đủ.

## 9. Chết sau hiệu ứng, trước ACK: cửa sổ chống trùng quyết định

```bash
lab submit after-effect
python3 "$LAB_ROOT/lab.py" worker --drain \
  --pause render:after-effect > "$LAB_ROOT/after-effect.log" 2>&1 &
pid=$!
wait_point "$pid" "$LAB_ROOT/after-effect.log" render:after-effect
kill -KILL "$pid"
if wait "$pid"; then
  printf 'FAIL: worker đáng lẽ phải bị kết thúc bất thường\n' >&2
  exit 1
fi
lab inspect after-effect

lab worker --drain > "$LAB_ROOT/after-effect-recovery.log" 2>&1
lab verify after-effect --reclaimed render
grep 'effect_already_exists' "$LAB_ROOT/after-effect-recovery.log"
```

Ảnh chụp trạng thái trước phục hồi phải cho thấy:

- `validate` đã `done`.
- `render` vẫn `running`, nhưng hiệu ứng `report:valid:demo` **đã có**.
- Chưa công bố `archive`; chưa thể coi chuỗi hoàn tất.

Sau phục hồi, worker không chèn lại hiệu ứng `render`. Nó đọc hiệu ứng cũ, thực hiện `finish`, công bố `archive` đúng một lần và đi đến `done`. `verify` kiểm tra toàn bộ đầu ra và số lượt giao, còn log `effect_already_exists` bổ sung bằng chứng đã đi qua nhánh bỏ qua hiệu ứng trùng.

Đây là **giao việc có thể lặp, hiệu ứng được khử trùng trong phạm vi giao dịch cục bộ**. Không được đổi tên kết luận thành “toàn hệ thống có exactly-once”. Nếu hiệu ứng là một cuộc gọi HTTP đã thành công nhưng phản hồi bị mất, bảng SQLite này không thể tự làm cho phía HTTP chỉ thực hiện một lần.

## 10. Giao trùng thật với hai worker

Tạo hai thông điệp khác `job_id` cho cùng bước `validate`. Khởi động hai tiến trình và thêm độ trễ công việc ngắn để tăng khả năng chúng cùng giữ hai bản sao. Tính đúng đắn vẫn không được phụ thuộc vào thứ tự chúng chạy.

```bash
lab submit duplicate-demo
lab duplicate duplicate-demo validate
python3 "$LAB_ROOT/lab.py" worker --drain --work-delay 0.2 \
  > "$LAB_ROOT/duplicate-w1.log" 2>&1 &
pid1=$!
python3 "$LAB_ROOT/lab.py" worker --drain --work-delay 0.2 \
  > "$LAB_ROOT/duplicate-w2.log" 2>&1 &
pid2=$!
wait "$pid1"
wait "$pid2"
lab inspect duplicate-demo
lab verify duplicate-demo --jobs 4
```

Kỳ vọng có **bốn lượt giao nhưng chỉ ba hiệu ứng logic**. Hai lượt giao `validate` đều phải kết thúc; một lượt tạo hiệu ứng, lượt còn lại nhận ra hiệu ứng đã có. Chỉ một thông điệp `render` chính thức được công bố nhờ bảng `published` và giao dịch trong `finish`.

Đọc hai log để xác nhận cả hai tiến trình đã khởi động. Việc hệ điều hành tình cờ chỉ cho một worker xử lý phần lớn công việc không làm sai kết quả, nhưng nếu cần chứng minh cả hai cùng xử lý bản sao, phải giữ lại hai dòng `claimed` có PID khác nhau cho `validate`. Nếu không quan sát được lịch chạy đó, không khẳng định đã kiểm tra cạnh tranh thực sự; chạy lại bằng một flow mới và kiểm tra bằng chứng.

Có thể thử thêm giao trùng sau khi chuỗi đã hoàn tất:

```bash
lab duplicate duplicate-demo render
lab worker --drain > "$LAB_ROOT/late-duplicate.log" 2>&1
lab verify duplicate-demo --jobs 5
```

Chuỗi vẫn `done`, không công bố thêm bước `archive`, và số hiệu ứng vẫn bằng ba. Trường hợp này kiểm tra việc lưu khóa chống trùng lâu hơn vòng đời một tiến trình worker, không chỉ trong một biến `set` của bộ nhớ.

## 11. Lỗi tạm thời, giới hạn thử lại và chẩn đoán

```bash
lab submit transient
lab fault transient render --times 1
lab worker --drain > "$LAB_ROOT/transient.log" 2>&1
lab verify transient --reclaimed render
grep 'retry_scheduled' "$LAB_ROOT/transient.log"
```

Lần xử lý `render` đầu tiêu thụ một lỗi tổng hợp nhưng không ghi hiệu ứng. Thông điệp trở lại `queued` với `available_at` trong tương lai; lần nhận tiếp theo mới ghi hiệu ứng và hoàn tất. Đây là thử lại do lỗi được nhận diện, không phải phục hồi do mất lease, dù cả hai đều làm tăng `attempts`.

Fixture dùng backoff ngắn, xác định được để ca thử kết thúc nhanh; không mô phỏng jitter hay kiểm soát tốc độ toàn cụm. Mọi lần nhận, kể cả nhận lại sau crash, đều tiêu tốn ngân sách tối đa ba lần. Trước khi áp dụng chính sách thực, phải xác định rõ thư viện hàng đợi đếm số lần giao và số lần retry như thế nào.

Nếu thử `--times 3` trên một flow mới, thông điệp `render` cuối cùng sẽ `failed`; không có `archive`, và flow vẫn `pending`. Worker kết thúc với mã `1`, `verify` phải thất bại. Đó là một kết quả âm hợp lệ, không được sửa thành `done` để biểu đồ trông đẹp hơn.

Quy trình phục hồi thủ công cho một thông điệp `failed` trong ứng dụng thực cần: xác định nguyên nhân, kiểm tra hiệu ứng đã xảy ra hay chưa, sửa nguyên nhân, ghi nhận người và lý do cho phép phát lại, rồi phát lại đúng khóa nghiệp vụ. Không đổi khóa chống trùng chỉ để ép chạy lại. Fixture không cung cấp nút “retry tất cả”; với dữ liệu dùng một lần, cách dễ kiểm soát nhất là tạo flow mới cho ca thử mới.

## 12. Ma trận bằng chứng và tiêu chí đạt

Trước mỗi ca, ghi `flow_id`, PID worker, tên log và thời điểm. Sau ca, giữ đầu ra `inspect`, kết quả `verify`, mã thoát và đoạn log tương ứng. Không so sánh UUID hay timestamp tuyệt đối; chúng đương nhiên thay đổi giữa các lần chạy.

| Ca | Điểm chèn lỗi hoặc thao tác | Bằng chứng trung gian | Điều kiện đạt sau phục hồi |
|---|---|---|---|
| Đường đi chuẩn | Không chèn lỗi | Ba lần nhận, mỗi bước một lần | 3 deliveries, 3 effects, flow `done` |
| Gửi lại yêu cầu | Gửi lại `baseline` | `submission_deduplicated` | Vẫn 3 deliveries, 3 effects |
| Dừng mềm | `TERM` tại `render:after-effect` | `render done`, `archive queued`, worker cũ đã thoát | Worker mới hoàn tất đúng phần còn lại |
| Chết trước hiệu ứng | `KILL` tại `validate:after-claim` | `running`, chưa có effect | Cùng delivery được nhận lại, attempts ≥ 2 |
| Chết trước ACK | `KILL` tại `render:after-effect` | Effect đã có nhưng `render running` | Bỏ qua effect cũ, ACK và công bố bước sau |
| Hai bản giao trùng | Thêm delivery `validate`, chạy hai worker | Hai job ID cùng khóa logic | 4 deliveries, 3 effects, không nhân đôi successor |
| Bản giao đến muộn | Thêm delivery `render` sau thành công | Khóa chống trùng vẫn còn | 5 deliveries, vẫn 3 effects |
| Lỗi tạm thời | Lỗi tổng hợp đúng một lần | Retry có trì hoãn, chưa ghi effect ở lần lỗi | Đúng kết quả, attempts ≥ 2 |
| Hết ngân sách, ca âm | Lỗi tổng hợp ba lần | `failed`, không công bố bước tiếp | Mã thoát khác 0, không báo thành công |

Các số deliveries của từng dòng thuộc **flow riêng**. Không cộng chúng thành một yêu cầu nghiệp vụ và không dùng số tổng toàn DB để kết luận một flow đúng. Ca giao trùng đến muộn tiếp nối đúng flow `duplicate-demo`, nên số deliveries tăng từ bốn lên năm.

`verify` là kiểm tra trạng thái cuối. Nó không tự chứng minh rằng `KILL` được gửi đúng cửa sổ hay cả hai worker đã thực sự cạnh tranh. Đó là lý do phải kiểm tra trạng thái trung gian và log nhận việc. Ngược lại, một log có chữ “success” cũng không thay thế kiểm tra trạng thái cuối.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa trong vùng thử |
|---|---|---|
| Worker mới chưa xử lý ngay, người thử xóa job để chạy lại | Lease cũ chưa hết; xóa delivery làm mất bằng chứng nhận lại | Xem `lease_until` và job `running`; đợi trong deadline thay vì xóa job |
| Ghi nhận ca dừng mềm dù có `lease_lost` | Điểm chặn hoặc độ trễ vượt lease; worker không còn quyền ACK | Đối chiếu thời điểm và token; tách ca mất lease khỏi ca dừng mềm, dùng flow mới để tái hiện đúng cửa sổ |
| Effects đủ nhưng tự gán flow `done` | Có thể crash sau effect trước ACK hoặc delivery đã `failed`; gán tay che mất successor chưa công bố | Đọc state, token, attempts và `published`; phục hồi theo delivery còn quyền xử lý, chỉ chấp nhận khi `verify` đạt |
| Đếm hơn ba effects rồi kết luận chống trùng hỏng | Có thể cộng nhiều flow; nếu thật sự trùng khóa logic thì schema đã khác fixture | Lọc theo `flow_id`, kiểm tra khóa chính `(flow_id, stage)` và giao dịch ghi; schema nguyên bản không cho trùng khóa |
| Tạo nhiều `render` chính thức trong bản sửa mã | Bỏ `published` hoặc tách publish khỏi ACK làm lần giao lại phát successor thêm | Giữ `publish_once` và cập nhật `jobs` cùng giao dịch `finish`; không vá bằng cách xóa log |
| Worker mã `1` dù flow đang xét thành công | Một flow âm còn delivery `failed`; mã worker phản ánh toàn fixture | Đọc `inspect` theo flow, đối chiếu `verify` của flow; tách fixture cho ca âm nếu cần mã thoát độc lập |
| Chờ mãi rồi mã `2`, tiếp tục tăng deadline | Có thể thiếu predecessor, job chưa được phục hồi hoặc lỗi logic; chờ lâu không sửa được trạng thái sai | Giữ DB và log, xem `last_error`, attempts và predecessor; sửa nguyên nhân, không tăng deadline vô hạn |
| DB bị khóa quá lâu sau khi thêm `sleep` vào transaction | Giao dịch giữ khóa ghi trong lúc ngủ hoặc xử lý nặng, chặn worker còn lại | Đặt điểm chặn và tính toán ngoài transaction; chỉ giữ giao dịch cho claim hoặc commit ngắn |

Một lỗi khởi tạo, lỗi cú pháp, worker không khởi động được hay helper không tìm được điểm chặn là **ca thử chưa thực hiện được**, không phải bằng chứng ứng dụng chịu được sự cố. Hãy sửa điều kiện thử trước khi đánh giá kết quả nghiệp vụ.

## 13. Chuyển kết luận sang ứng dụng Python thực tế

Fixture chủ ý đặt hiệu ứng và hàng đợi trong cùng một SQLite để nhìn rõ các ranh giới. Khi thay bằng broker, máy chủ WSGI/ASGI, worker riêng và cơ sở dữ liệu ứng dụng, phải thiết kế lại các ranh giới đó một cách tường minh:

- **ACK và mất kết nối:** tiến trình chết trước ACK dẫn đến hành vi gì? Phải quan sát việc giao lại bằng worker thật, không suy từ unit test.
- **Thời hạn sở hữu:** tác vụ dài có gia hạn lease không? Nếu hai worker chồng lấn sau timeout, khóa idempotency và quyền ghi của worker cũ được bảo vệ ở đâu?
- **Hiệu ứng ngoài DB:** với email, thanh toán hoặc dịch vụ bên ngoài, cần cơ chế khử trùng được bên nhận hỗ trợ, khóa idempotency ổn định, hoặc quy trình đối soát. Không thể gom một cuộc gọi mạng tùy ý vào giao dịch SQLite này.
- **Khoảng hở giữa DB và broker:** ghi kết quả vào DB rồi gửi successor lên broker là hai hành động độc lập. Một outbox bền vững cùng giao dịch với kết quả có thể giữ lại ý định phát việc; tiến trình phát outbox vẫn phải chịu được gửi trùng. Bảng `published` của fixture không tự trở thành outbox cho một broker ngoài tiến trình.
- **Công việc dài:** không giữ giao dịch DB mở trong suốt quá trình dựng báo cáo. Tách phần tính toán khỏi commit kết quả, kiểm tra quyền sở hữu ở chỗ ghi và giữ đầu ra có định danh ổn định.
- **Dừng triển khai:** thời gian chờ dừng phải đủ cho hành vi đã thiết kế; luôn nghiệm thu cả trường hợp không còn thời gian chờ và tiến trình bị kết thúc cưỡng bức.
- **Quyền truy cập:** worker thử nghiệm dùng queue, thông tin xác thực và dữ liệu riêng. Không tạo một endpoint công khai cho phép tùy ý chèn lỗi hoặc giết worker.
- **Quan sát:** giữ correlation ID của chuỗi, khóa bước logic, delivery ID, số lần thử và trạng thái cuối. Không ghi bí mật, token truy cập hay nội dung nhạy cảm vào log.

Một bộ unit test vẫn cần cho hàm biến đổi dữ liệu và phân loại lỗi. Một bộ integration test vẫn cần trên broker và DB mà ứng dụng thực sự dùng. Fixture này bổ sung bằng chứng về vòng đời tiến trình và cửa sổ lỗi; nó không thay thế các lớp kiểm thử đó.

## Bài thực hành

Mỗi bài dùng **một fixture đã `init` riêng**, không có worker khác và chỉ chứa dữ liệu tổng hợp `demo`. Chuẩn bị `lab`, `wait_point` và mã như trên; không dùng DB của bài khác. Chỉ gửi tín hiệu đến PID Python do chính phiên Bash dành riêng cho bài đó khởi động. Thứ tự sau đi từ kiểm chứng cơ bản đến phục hồi, giao trùng và tổng hợp kết quả âm.

1. **Tiếp nhận idempotent.** Đầu vào là flow `practice-basic`, chưa có delivery. Viết chuỗi lệnh gửi, drain, gửi lại cùng flow rồi drain. Đầu ra cần nộp: hai kết quả `verify`, số delivery, số effect, danh sách `published` và bằng chứng lần gửi thứ hai được khử trùng. Nêu điều kiện khiến bài thất bại dù worker thoát mã `0`.
2. **Phục hồi đúng cửa sổ.** Đầu vào là flow `practice-crash`, `--lease 2`, cổng `render:after-effect`, không chèn lỗi tạm thời. Lập kịch bản chờ đúng cổng, kết thúc cưỡng bức worker của bài và chụp DB trước khi khởi động worker mới. Đầu ra gồm trạng thái ba bảng `jobs`, `effects`, `published` trước phục hồi; sau phục hồi phải chứng minh cùng delivery `render` được nhận lại với token khác, attempts tăng và không thêm effect logic.
3. **Bản giao đến muộn.** Đầu vào là flow `practice-late` đã hoàn tất chuẩn trong fixture của bài này: ba delivery, ba effect. Enqueue thêm một delivery `render`, rồi drain. Nộp các lệnh, tham số `verify` thích hợp và bảng so sánh trước/sau cho delivery, effect, `published`, flow status. Phải chỉ ra bằng chứng worker không tạo thêm `archive` chính thức.
4. **Thiết kế nghiệm thu ca âm.** Đầu vào là flow `practice-budget`, lỗi tổng hợp tại `render` đúng ba lần, ngân sách ba lần nhận. Viết quy trình thu mã thoát worker và `verify` mà không làm phiên Bash `set -e` kết thúc trước khi lưu bằng chứng. Đầu ra cần nộp: hai mã thoát, attempts của từng bước, effect còn lại, successor có/không và kết luận đạt hay không đạt của **chính ca âm**, không chỉ kết luận chuỗi thành công hay thất bại.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Chạy `lab submit practice-basic`, `lab worker --drain`, `lab verify practice-basic`, rồi lặp lại ba lệnh đó với cùng ID. Cả hai lần verify phải mã `0`, ba delivery `done`, ba effect đúng và `published` có `0,1,2`; lần gửi thứ hai in `submission_deduplicated`. `inspect` xác nhận số lượng không tăng vì `submit` và `publish_once` dùng khóa bền vững. Worker mã `0` nhưng verify báo thiếu effect hoặc sai số delivery vẫn là bài không đạt: mã thoát chỉ mô tả lần chạy worker.
2. Gửi `practice-crash`, chạy Python ở nền với `--drain --lease 2 --pause render:after-effect`, lưu `$!`, đợi bằng `wait_point` rồi gửi `KILL` đúng PID đó. Bọc `wait` trong `if` như mục 9 và lưu log, sau đó `lab inspect practice-crash`. Trước phục hồi: `validate done`, `render running`, chưa có delivery `archive`; effects có stage `0,1`; `published` có `0,1`. Chạy worker mới, lưu log rồi `lab verify practice-crash --reclaimed render`. Kết quả cuối là ba delivery `done`, ba effect, cùng `job_id` render có attempts ít nhất `2`, token nhận lại khác token trong log cũ và có `effect_already_exists`. Token trong DB cuối đã bị xóa sau ACK, nên phải đối chiếu token ở hai log `claimed`. Cơ chế khử trùng đọc effect cũ rồi hoàn tất ACK còn thiếu.
3. Chuẩn bị trạng thái đầu bằng submit, drain và verify `practice-late`. Sau đó chạy `lab duplicate practice-late render`, `lab worker --drain`, `lab inspect practice-late`, `lab verify practice-late --jobs 4`. Delivery tăng từ `3` lên `4`, effect vẫn `3`, `published` vẫn ba stage `0,1,2`, flow vẫn `done`. Chỉ có một delivery `archive` như ban đầu; `effect_already_exists` cho render và số delivery archive trong `inspect` chứng minh nhánh bỏ trùng. Khóa effect và khóa `published` được giữ sau thành công nên bản giao muộn không làm lại bước sau.
4. Cấu hình `lab submit practice-budget` rồi `lab fault practice-budget render --times 3`. Dùng mẫu sau để giữ cả hai kết quả dưới `set -e`:

   ```bash
   worker_rc=0
   lab worker --drain > "$LAB_ROOT/practice-budget.log" 2>&1 || worker_rc=$?
   verify_rc=0
   lab verify practice-budget > "$LAB_ROOT/practice-budget-verify.log" 2>&1 || verify_rc=$?
   lab inspect practice-budget
   printf 'worker=%s verify=%s\n' "$worker_rc" "$verify_rc"
   ```

   Trong fixture riêng này, cả hai mã là `1`: validate `done` có attempts `1`, render `failed` có attempts `3`, không có delivery archive. Chỉ effect `valid:demo` tồn tại, `published` có `0,1` và flow `pending`. Ca âm **đạt** khi quan sát đúng trạng thái thất bại hữu hạn đó; chuỗi nghiệp vụ không thành công. Việc giữ mã thoát và trạng thái ngăn nhầm lỗi thiết lập hoặc deadline mã `2` thành lỗi tạm thời đã hết ngân sách.

</details>

## Câu hỏi tự kiểm tra

1. Ở ca chết sau hiệu ứng, dự đoán cụ thể bảng nào đã thay đổi, bảng nào chưa thay đổi trước khi chạy `inspect`. Vì sao không được kết luận rằng `render` chưa làm gì từ trạng thái `running`?
2. Giải thích vì sao chỉ đặt `UNIQUE(job_id)` trong bảng hiệu ứng không ngăn được ca hai bản giao trùng.
3. Nếu chuyển thao tác công bố bước sau ra ngoài giao dịch `finish`, hãy chỉ ra một cửa sổ làm mất successor và một cách làm xuất hiện successor trùng.
4. Một worker hết lease nhưng vẫn còn chạy. Token sở hữu bảo vệ thao tác nào trong fixture? Nó có ngăn một lệnh gửi email tùy ý đã được thực hiện ngoài giao dịch không?
5. Vì sao mã thoát `0` của lần dừng mềm không có nghĩa flow đã `done`? Viết điều kiện kiểm tra tối thiểu trước khi UI thông báo người dùng rằng báo cáo đã sẵn sàng.

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. `effects` đã có `render`; delivery `render` vẫn `running`; `published` chưa có `archive`; flow vẫn `pending`. ACK là trạng thái giao việc, không phải bằng chứng đầy đủ về hiệu ứng.
2. Hai lượt giao có hai `job_id` khác nhau. Khóa cần bám vào `(flow_id, stage)` hoặc một khóa nghiệp vụ tương đương và được cưỡng chế bằng kho bền vững.
3. ACK trước, chết trước publish làm mất bước sau. Publish trước, chết trước ACK có thể khiến lần giao lại publish thêm một lần. Với DB và broker tách biệt, cần giao thức lưu ý định phát bền vững và chịu được trùng, không chỉ đổi thứ tự hai câu lệnh.
4. Token và kiểm tra lease chặn cập nhật effect/ACK/release của một delivery khi worker không còn sở hữu hợp lệ tại điểm kiểm tra. Chúng không đảo ngược hiệu ứng bên ngoài đã xảy ra và không tự ràng buộc một hệ thống ngoài DB.
5. Worker dừng có trật tự nhưng `archive` có thể đang chờ. UI phải đọc trạng thái nghiệp vụ đã hoàn tất và tham chiếu kết quả bền vững tương ứng; không dùng việc enqueue thành công hoặc worker thoát bình thường thay cho điều kiện đó.

</details>

## 14. Thu dọn có kiểm soát

Chỉ thu dọn sau khi đã giữ bằng chứng cần thiết. Nếu còn worker do phiên Bash này khởi động, dừng và chờ chúng trước khi xóa DB. Không xóa DB trong khi worker còn dùng, vì có thể tạo trạng thái sai hoặc để worker tiếp tục chạy trên tài nguyên đã bị gỡ tên.

```bash
# Chỉ các background job của chính phiên shell dành riêng cho fixture này.
for p in $(jobs -pr); do
  kill -TERM "$p" 2>/dev/null || true
done
wait || true

# Có thể xem log/inspect lần cuối trước đoạn xóa này.
if [[ "$(basename -- "$LAB_ROOT")" == python-worker-lab.* ]] \
   && [[ -f "$LAB_ROOT/.worker-lab-owned" ]] \
   && [[ "$LAB_DB" == "$LAB_ROOT/lab.sqlite3" ]]; then
  rm -rf -- "$LAB_ROOT"
else
  printf 'Từ chối xóa: không nhận diện được vùng thử sở hữu\n' >&2
fi
unset LAB_DB LAB_ROOT
```

Nếu cần lưu hồ sơ nghiệm thu, chỉ sao chép log và ảnh chụp dữ liệu tổng hợp trước khi xóa. Báo cáo kết quả phải ghi môi trường, ca nào đã chạy, ca nào chưa chạy, bất biến được kiểm tra và giới hạn của kết luận. Không ghi “chịu được mọi sự cố” chỉ vì một lần phục hồi đã thành công.

## Checklist nghiệm thu

- [ ] Xác nhận DB và marker sở hữu nằm trong thư mục tạm của riêng bài, không có tài nguyên sản xuất hay dịch vụ bên ngoài.
- [ ] Lưu PID/log chứng minh producer và worker là các tiến trình khác nhau, không chạy bằng eager hoặc mock.
- [ ] Ca chuẩn có đúng ba effect với giá trị đã quy định, ba delivery `done` và `published` đủ `0,1,2`.
- [ ] Gửi lại cùng `flow_id` không tăng số delivery hay effect, có sự kiện khử trùng yêu cầu.
- [ ] Ca dừng mềm có ảnh chụp `archive queued`, flow `pending` trước khi worker mới hoàn tất chuỗi.
- [ ] Hai ca chết đột ngột có bằng chứng đến đúng cổng, worker cũ đã thoát và cùng delivery được nhận lại với token mới.
- [ ] Ca chết trước ACK giữ effect render cũ, không tạo effect thứ hai và chỉ công bố archive một lần.
- [ ] Ca hai worker có hai PID khởi động; chỉ khẳng định cạnh tranh khi hai log `claimed` xác nhận xử lý hai bản sao validate.
- [ ] Ca âm hết ba lần thử kết thúc hữu hạn với render `failed`, thiếu archive, worker và verify mã `1` trong fixture riêng.
- [ ] Lưu bằng chứng trước khi dừng các worker sở hữu và thu dọn; báo cáo nêu ca chưa chạy và giới hạn của fixture SQLite.

## Tài liệu tham khảo

- [Python: sqlite3](https://docs.python.org/3/library/sqlite3.html)
  Tra cứu quản lý kết nối, giao dịch, tham số SQL và ngoại lệ của trình điều khiển SQLite trong Python.
- [Python: signal](https://docs.python.org/3/library/signal.html)
  Tra cứu đăng ký handler, xử lý tín hiệu trong Python và sự khác biệt giữa tín hiệu có thể bắt với `SIGKILL` trên POSIX.
- [SQLite: Transaction](https://www.sqlite.org/lang_transaction.html)
  Tra cứu `BEGIN IMMEDIATE`, commit/rollback và giới hạn đồng thời của giao dịch ghi dùng trong claim, effect và ACK.
