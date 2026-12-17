# Chạy worker thực để kiểm chứng retry, xử lý trùng, lịch hết hạn và phục hồi sau lỗi thay vì chỉ dựa vào chế độ chạy trực tiếp

> **Trọng tâm bài học:** Dùng consumer Celery thực sự nhận thông điệp từ queue bộ nhớ để kiểm retry, chống trùng, deadline và phục hồi ở lớp ứng dụng. **Nguyên tắc cốt lõi:** Kiểm đồng thời ngữ cảnh worker, số lượt xử lý và số hiệu ứng trong một sandbox ngoại tuyến có ngân sách hữu hạn. Không suy từ lời gọi trực tiếp hoặc worker nhúng ra độ bền broker và khả năng phục hồi sau khi tiến trình chết.

## Mục tiêu học tập

- Phân biệt lời gọi trực tiếp, eager và đường producer–queue–worker bằng bằng chứng từ request.
- Thiết kế fixture ngoại tuyến với queue riêng, lỗi chèn xác định và giới hạn vòng đời kiểm thử.
- Kiểm chứng retry tối đa ba lượt, chống trùng theo khóa nghiệp vụ và từ chối nội dung xung đột.
- Kiểm tra biên deadline và quyết định phát lịch hữu hạn bằng đồng hồ logic, không dùng giấc ngủ thực.
- Đánh giá bằng chứng phục hồi sau ghi và qua consumer mới mà không đánh đồng với redelivery sau crash.

## Khi một lời gọi thành công vẫn chưa đủ

Một ứng dụng Python có thể nhận yêu cầu từ CLI hoặc API rồi chuyển phần xử lý sang tác vụ nền. Hàm chuẩn hóa dữ liệu chạy đúng trong tiến trình kiểm thử chưa chứng minh rằng thông điệp được đóng gói đúng, đi vào đúng hàng đợi, được worker nhận, được thử lại đúng giới hạn và không tạo kết quả lặp khi nhận lại công việc.

Bài này thuộc phần kiểm thử ứng dụng của **PYTHON_APPLICATION_DEVELOPMENT**. Mục tiêu là thiết kế bằng chứng cho đường xử lý nền trước khi đóng gói và phát hành ứng dụng, không phải triển khai một cụm hàng đợi. Ví dụ chỉ chuẩn hóa chuỗi giả và ghi kết quả vào bộ nhớ của tiến trình kiểm thử. Không gửi email, gọi API, thanh toán, thay đổi dữ liệu thật, kết nối broker đang hoạt động hay khởi động lịch chạy vô hạn.

Các API Celery trong bài được đối chiếu với tài liệu **Celery 5.5.3**, transport bộ nhớ với **Kombu 5.5.4**. Đây là mốc tham chiếu, không phải khẳng định chúng là phiên bản mới nhất. Một môi trường học tập cần khóa cả phụ thuộc bắc cầu và đối chiếu lại nếu dùng phiên bản khác. Các khối mã là ví dụ để đọc và thiết kế kiểm thử; bài không cung cấp nhật ký hay tuyên bố đã chạy chúng.

## Chọn đúng tầng kiểm thử

Trong Celery 5.5.3, gọi trực tiếp task như `normalise(key, text, expires_at)` thực thi tại tiến trình gọi, không gửi thông điệp. `apply_async()` gửi thông điệp; `delay()` là dạng viết ngắn không nhận đầy đủ tùy chọn thực thi. Vì vậy, chỉ thay cú pháp gọi hàm bằng `delay()` chưa bảo đảm đường hàng đợi đã được dùng nếu cấu hình kiểm thử vẫn bật eager. [Calling Tasks, Celery 5.5.3](https://docs.celeryq.dev/en/v5.5.3/userguide/calling.html#basics).

Khi `task_always_eager=True`, Celery thực thi tại chỗ thay vì đưa công việc vào hàng đợi. Bật lưu kết quả eager cũng không biến nó thành worker. [Cấu hình thực thi tác vụ, Celery 5.5.3](https://docs.celeryq.dev/en/v5.5.3/userguide/configuration.html#task-always-eager).

| Câu hỏi cần trả lời | Tầng phù hợp | Bằng chứng cần thu |
| --- | --- | --- |
| Chuỗi được chuẩn hóa đúng không? | Hàm thuần | Đầu vào, đầu ra và lỗi kiểm tra dữ liệu |
| Loại lỗi nào được yêu cầu retry? | Unit test của lớp bọc tác vụ | Ngoại lệ, tham số retry và đường không retry |
| Worker có nhận và thực thi thông điệp không? | Worker tiêu thụ queue thật trong sandbox | Task ID, ngữ cảnh request và kết quả nhận về |
| Retry có tạo lượt xử lý mới đúng giới hạn không? | Worker cùng transport thử nghiệm | Chuỗi số lần retry và sổ hiệu ứng |
| Hai yêu cầu cùng khóa nghiệp vụ có ghi hai lần không? | Worker và kho thử nghiệm có hợp đồng chống trùng | Hai message khác nhau nhưng chỉ một bản ghi kết quả |
| Worker mới có xử lý được yêu cầu phát lại không? | Khởi động lại consumer và phát lại có kiểm soát | Kết quả cũ được giữ, hiệu ứng không lặp |
| Broker có giữ và phát lại thông điệp sau mất kết nối không? | Kiểm thử transport chuyên biệt ngoài phạm vi bài | Không được suy ra từ transport bộ nhớ |

Tài liệu kiểm thử Celery khuyến nghị tách logic khỏi task và dùng mocking cho unit test. Eager mô phỏng thực thi, có khác biệt với worker. Ở tầng tích hợp dưới đây, **không mock `apply_async`, consumer hay `Task.retry`**; chỉ thay kho dữ liệu và lỗi phụ thuộc bằng đồ gá cục bộ. [Testing with Celery 5.5.3](https://docs.celeryq.dev/en/v5.5.3/userguide/testing.html).

Đường cần kiểm là:

```mermaid
flowchart TD
    P["Producer thử nghiệm"] --> J["Mã hóa JSON"]
    J --> Q["Queue bộ nhớ riêng"]
    Q --> W["Consumer Celery trong thread khác"]
    W --> T["Lớp bọc task"]
    T --> S["Kho cục bộ: sổ lần gọi và hiệu ứng"]
    S -->|"Lỗi tạm thời còn ngân sách"| R["Task.retry gửi lại thông điệp"]
    R --> Q
    S -->|"Kết quả hoặc lỗi cuối"| B["Backend kết quả bộ nhớ"]
    B --> A["Assertion: request, retry index, hiệu ứng"]
```

Worker trong sơ đồ là consumer Celery thực sự, không phải hàm được gọi trực tiếp. Tuy nhiên, nó vẫn nằm trong cùng tiến trình với test và dùng pool `solo`. Điều này chủ động giảm bất định khi kiểm hợp đồng xử lý, đồng thời giới hạn những kết luận có thể đưa ra.

## Hợp đồng xử lý cần viết trước assertion

### Tách danh tính thông điệp khỏi danh tính công việc

Trong tình huống học tập, mỗi công việc có:

- `job_key`: khóa nghiệp vụ, chẳng hạn `sample-001`.
- `text`: chuỗi cần chuẩn hóa.
- `expires_at`: hạn nghiệp vụ, tính theo đồng hồ logic của fixture.
- Task ID: định danh thực thi do lớp hàng đợi sử dụng.

Hai thông điệp có Task ID khác nhau vẫn có thể cùng `job_key`. Chống trùng phải dựa vào khóa nghiệp vụ và hợp đồng dữ liệu, không chỉ dựa vào kết quả của một Task ID. Ví dụ này coi hai chuỗi sau khi gộp khoảng trắng giống nhau là cùng nội dung; dùng cùng khóa cho nội dung khác phải báo lỗi thay vì âm thầm trả kết quả cũ.

Một lần retry và một yêu cầu mới cũng không đồng nghĩa. Trong Celery 5.5.3, `Task.retry()` gửi thông điệp mới nhưng giữ Task ID và đưa lại vào queue gốc. [Cơ chế retry, Celery 5.5.3](https://docs.celeryq.dev/en/v5.5.3/userguide/tasks.html#retrying). Do đó, số Task ID phân biệt không phải số lần worker đã vào thân tác vụ.

### Phân biệt ba cơ chế

| Cơ chế | Tác nhân | Điều kiểm trong bài |
| --- | --- | --- |
| Retry tác vụ | Task gặp lỗi tạm thời và yêu cầu thử lại | Lượt `retries` tăng, dừng sau ngân sách cho phép |
| Redelivery của transport | Cơ chế giao nhận phát lại một thông điệp | Chỉ phân tích hợp đồng, không giả nhận đã kiểm broker |
| Replay nghiệp vụ | Producer gửi yêu cầu mới cùng khóa | Một hiệu ứng dù có nhiều thông điệp |

ACK là xác nhận giao nhận, không phải giao dịch nghiệp vụ. Celery phân biệt retry với chính sách ACK; không được xem `acks_late` là bộ tự động retry mọi ngoại lệ. [FAQ về retry và ACK, Celery 5.5.3](https://docs.celeryq.dev/en/v5.5.3/faq.html#should-i-use-retry-or-acks-late).

Hợp đồng của fixture được chọn như sau:

1. Công việc chưa hoàn thành chỉ được ghi hiệu ứng khi `now < expires_at`.
2. Nếu đã hoàn thành với cùng nội dung, mọi lần nhận lại trả kết quả cũ, không ghi thêm. Quy tắc này vẫn đúng nếu hạn đã qua vì đây là tra cứu kết quả đã có.
3. Bản ghi hoàn thành và hiệu ứng cục bộ được ghi trong cùng vùng nguyên tử của kho thử nghiệm.
4. Lỗi tạm thời trước khi ghi được retry. Dữ liệu không hợp lệ không được retry.
5. Tối đa hai lần retry sau lượt đầu, tức tối đa ba lượt xử lý cho một chuỗi retry.
6. Lỗi được chèn sau khi ghi có thể làm caller chưa nhận thành công dù kết quả đã tồn tại. Lần xử lý tiếp theo phải nhận ra điều đó.

Bảo đảm số 3 ở đây do một `Lock` trong cùng tiến trình cung cấp. Trong ứng dụng dùng cơ sở dữ liệu, cần một giao dịch và ràng buộc duy nhất tương ứng. Một dictionary Python không chứng minh được khóa liên tiến trình hay độ bền khi tiến trình biến mất.

## Ma trận ca kiểm thử hữu hạn

Đồng hồ nghiệp vụ mặc định là `100`. Các mốc là số nguyên giả do bài định nghĩa, không phải thời gian UTC thực hay thời gian bên trong Celery.

| Ca độc lập | Dữ kiện chèn | Lượt vào task kỳ vọng | Hiệu ứng kỳ vọng |
| --- | --- | --- | --- |
| Tạm lỗi rồi thành công | Hai lần lỗi trước ghi, hạn `200` | Retry index `0, 1, 2` | Một kết quả |
| Hết ngân sách retry | Mọi lượt được phép đều lỗi trước ghi | Chỉ `0, 1, 2` | Không có |
| Dữ liệu sai | Chuỗi trắng | Một lượt, lỗi `ValueError` | Không có |
| Trùng nghiệp vụ | Hai message khác ID, cùng khóa và nội dung | Hai lượt, mỗi message retry index `0` | Một kết quả |
| Hết hạn | `now=99`, `100`, `101`, hạn `100` | Mỗi ca con một lượt | Chỉ ca `99` có hiệu ứng |
| Lỗi sau ghi | Lượt đầu ghi xong rồi báo lỗi tạm thời | `0, 1`, lượt sau nhận kết quả cũ | Một kết quả |
| Consumer khởi động lại | Giữ kho fixture, gửi mới cùng khóa | Worker mới nhận một message mới | Không tăng hiệu ứng |
| Quét lịch hữu hạn | Một mục cũ, một đến hạn, một ở tương lai | Chỉ phát mục hợp lệ trong từng lần quét | Không phát lại mục đã đánh dấu |

Không cộng các ca thành một tiến trình nghiệp vụ duy nhất. Mỗi test có app, queue và kho riêng. Riêng ca khởi động lại giữ kho trong phạm vi một test để mô phỏng dữ liệu còn tồn tại khi consumer được thay thế.

## Sản phẩm mẫu: kiểm thử worker ngoại tuyến đầu-cuối

Ví dụ tham chiếu sau dùng Python 3.11, Celery 5.5.3, Kombu 5.5.4 và pytest có sẵn trong môi trường học tập đã khóa phụ thuộc. Không có bước cài gói hay kết nối dịch vụ trong mã. Sản phẩm hoàn chỉnh là một tệp kiểm thử mẫu gồm các khối Python từ fixture dưới đây đến hết ca phục hồi, theo đúng thứ tự xuất hiện. Đây là sản phẩm để đọc và đối chiếu trong sandbox riêng, không phải nội dung để ghép vào cấu hình ứng dụng thật hay yêu cầu thực thi trong bài.

Kịch bản đầu-cuối tiêu biểu nhận `job_key="retry"`, `text="  xin   chao  "`, `expires_at=200`, đồng hồ `100` và hai lỗi tạm thời trước ghi. Producer tuần tự hóa đầu vào, consumer nhận ba lượt rồi trả `{"state": "done", "value": "XIN CHAO"}`. Tiêu chí nghiệm thu là retry index `[0, 1, 2]`, cùng một Task ID, mọi lượt không eager/direct và nằm ngoài thread test, cùng đúng một hiệu ứng `("retry", "XIN CHAO")`. Đây là kết quả **kỳ vọng**, không phải log đã chạy. Các ca độc lập tiếp theo hoàn thiện sản phẩm bằng nhánh hết ngân sách, dữ liệu sai, xung đột khóa, hết hạn và phục hồi.

Ba quyết định thiết kế cần đối chiếu với mã:

1. **Giữ consumer thật, thay phụ thuộc ngoài:** transport và backend bộ nhớ cho phép quan sát đường thông điệp mà không dùng broker đang hoạt động; kho giả chỉ chèn lỗi và ghi bằng chứng, không giả consumer.
2. **Tách sổ lần gọi khỏi sổ hiệu ứng:** retry được phép làm tăng số lượt nhưng không được làm tăng số kết quả đã ghi. Ghi kết quả cùng dấu hoàn thành dưới một `Lock` giúp kiểm hợp đồng nguyên tử trong đúng một tiến trình.
3. **Tách đồng hồ nghiệp vụ khỏi timer framework:** các biên `99/100/101` được điều khiển trực tiếp, còn retry dùng `countdown=0`. Nhờ vậy kết quả nghiệp vụ xác định mà không giả định độ chính xác của lịch hệ điều hành.

Nhánh biên quan trọng là kết quả đã ghi nhưng wrapper báo lỗi tạm thời: lượt retry phải trả `duplicate`, không ghi thêm, kể cả lần replay sau deadline. Ngược lại, cùng khóa nhưng nội dung chuẩn hóa khác phải ném `ValueError`; không được che xung đột bằng kết quả cũ. Các assertion dưới đây kiểm cả hai nhánh.

Kombu mô tả `memory://` là transport lưu thông điệp trong bộ nhớ và trao đổi giữa các thread. Không thể dùng nó để kiểm hai tiến trình độc lập như đang dùng một broker bền vững. Trạng thái của transport cũng có tính toàn cục trong tiến trình, nên phải cô lập queue và kết thúc tiến trình kiểm thử sau bộ ca. [Memory transport, Kombu 5.5.4](https://docs.celeryq.dev/projects/kombu/en/v5.5.4/reference/kombu.transport.memory.html).

### Kho giả có sổ lần gọi và sổ hiệu ứng riêng

```python
from contextlib import contextmanager
from threading import Lock, get_ident
from types import SimpleNamespace
from uuid import uuid4

import pytest
from celery import Celery
from celery.contrib.testing.worker import start_worker
from celery.loaders.base import BaseLoader


class TransientError(RuntimeError):
    pass


class EmptyLoader(BaseLoader):
    # Không nhập celeryconfig hay cấu hình dự án thật.
    def read_configuration(self, env=None):
        return {}


class Store:
    def __init__(self):
        self.lock = Lock()
        self.now = 100
        self.done = {}
        self.calls = []
        self.effects = []

    def set_time(self, now):
        with self.lock:
            self.now = now

    def perform(self, key, text, expires_at, request_info,
                fail_before=0, fail_after=False):
        with self.lock:
            self.calls.append({"key": key, **request_info})
            canonical = " ".join(text.split())
            if not key or not canonical:
                raise ValueError("empty key or text")

            if key in self.done:
                old_input, value = self.done[key]
                if old_input != canonical:
                    raise ValueError("job_key reused for different input")
                return {"state": "duplicate", "value": value}

            if self.now >= expires_at:
                return {"state": "expired"}

            if request_info["retry"] < fail_before:
                raise TransientError("injected before commit")

            value = canonical.upper()
            self.done[key] = (canonical, value)
            self.effects.append((key, value))

            if fail_after and request_info["retry"] == 0:
                raise TransientError("injected after commit")
            return {"state": "done", "value": value}

    def snapshot(self, key):
        with self.lock:
            return (
                [dict(c) for c in self.calls if c["key"] == key],
                [e for e in self.effects if e[0] == key],
            )


@pytest.fixture
def offline(monkeypatch):
    # Chỉ sửa môi trường của tiến trình kiểm thử dùng một lần.
    for name in ("CELERY_BROKER_URL", "CELERY_BROKER_READ_URL",
                 "CELERY_BROKER_WRITE_URL", "CELERY_RESULT_BACKEND",
                 "CELERY_CONFIG_MODULE", "CELERY_LOADER", "TEST_BROKER"):
        monkeypatch.delenv(name, raising=False)

    queue_name = "lesson-" + uuid4().hex
    store = Store()
    results = []
    app = Celery(
        queue_name,
        broker="memory://",
        backend="cache+memory://",
        loader=EmptyLoader,
        fixups=[],
        set_as_current=False,
    )
    app.conf.update(
        task_always_eager=False,
        task_default_queue=queue_name,
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        task_publish_retry=False,
        broker_connection_retry_on_startup=False,
        worker_hijack_root_logger=False,
        imports=(),
        include=(),
    )
    assert app.conf.broker_url == "memory://"
    assert app.conf.broker_read_url == "memory://"
    assert app.conf.broker_write_url == "memory://"
    assert app.conf.result_backend == "cache+memory://"

    @app.task(bind=True, name=queue_name + ".normalise", shared=False,
              max_retries=2, default_retry_delay=0)
    def normalise(self, key, text, expires_at,
                  fail_before=0, fail_after=False):
        info = {
            "id": self.request.id,
            "retry": self.request.retries,
            "eager": self.request.is_eager,
            "direct": self.request.called_directly,
            "thread": get_ident(),
        }
        try:
            return store.perform(
                key, text, expires_at, info,
                fail_before=fail_before, fail_after=fail_after,
            )
        except TransientError as exc:
            raise self.retry(exc=exc, countdown=0)

    def submit(key, text, expires_at, **faults):
        if len(results) >= 8:
            raise AssertionError("fixture allows at most 8 submitted messages")
        result = normalise.apply_async(
            args=[key, text, expires_at], kwargs=faults, queue=queue_name,
        )
        results.append(result)
        return result

    @contextmanager
    def worker():
        with start_worker(
            app, pool="solo", concurrency=1,
            perform_ping_check=False, shutdown_timeout=5,
            queues=[queue_name],
        ):
            yield

    try:
        yield SimpleNamespace(store=store, submit=submit, worker=worker)
    finally:
        # Các context worker phải thoát trước khi fixture được thu hồi.
        try:
            for result in results:
                result.forget()
            with app.connection_for_write() as connection:
                channel = connection.channel()
                try:
                    channel.queue_delete(queue=queue_name)
                finally:
                    channel.close()
        finally:
            app.close()


def received(result):
    # Chỉ gọi ở luồng test, không chờ kết quả con bên trong task.
    return result.get(timeout=3, interval=0.02)
```

`Store` không thay consumer. Worker vẫn nhận message đã tuần tự hóa, tạo request và xử lý yêu cầu retry. Kho chỉ tạo đầu vào lỗi và lưu bằng chứng ổn định. UUID chỉ tách tên queue, không quyết định nhánh thành công hay thất bại. Không có lịch định kỳ và không đọc cấu hình ứng dụng thật. Phải kiểm cả URL đọc và ghi vì biến môi trường riêng cho hai chiều có thể ghi đè URL broker chung; assertion URL không thay thế chặn mạng ở mức sandbox.

`EmptyLoader` là lớp thử nghiệm cố ý trả cấu hình rỗng, dựa trên điểm mở rộng loader của Celery. Đây là biện pháp cách ly cấu hình, không phải lớp bảo mật thay cho sandbox. [Mã nguồn loader, Celery 5.5.3](https://docs.celeryq.dev/en/v5.5.3/_modules/celery/loaders/base.html).

### Giới hạn thời gian phải bao cả vòng đời worker

`start_worker` là API worker nhúng dành cho kiểm thử tích hợp, có `shutdown_timeout`. [API embedded worker, Celery 5.5.3](https://docs.celeryq.dev/en/v5.5.3/reference/celery.contrib.testing.worker.html). Tắt ping ở ví dụ không tắt consumer; chính thông điệp nghiệp vụ cùng assertion ngữ cảnh sẽ kiểm đường tiêu thụ.

Không được hiểu `get(timeout=3)` là giới hạn toàn bộ test. Trong mã nguồn phiên bản tham chiếu, bước chờ worker sẵn sàng có một lần chờ sự kiện không truyền timeout. Vì vậy thiết kế phải có watchdog bên ngoài tiến trình test, bao cả setup, thực thi và teardown; `shutdown_timeout` không thay thế watchdog khởi động. [Mã nguồn embedded worker, Celery 5.5.3](https://docs.celeryq.dev/en/v5.5.3/_modules/celery/contrib/testing/worker.html).

Quy ước sandbox cho ví dụ:

- Một tiến trình kiểm thử dùng một lần, không dùng chung với ứng dụng đang chạy.
- Chặn kết nối ra ngoài ở mức môi trường; chỉ hai URL bộ nhớ trên được phép.
- Tối đa tám yêu cầu gốc mỗi test; mỗi chuỗi retry tối đa ba lượt.
- Mỗi lần nhận kết quả chờ tối đa ba giây, mỗi lần dừng worker chờ tối đa năm giây.
- Bộ điều phối ngoài tiến trình có ngân sách tổng hữu hạn, ví dụ 60 giây cho đúng tệp này. Hết hạn thì thu hồi tiến trình sandbox và báo thất bại, không tự chạy lại mãi.
- Bộ chạy chỉ chọn tệp mẫu, không tự động nạp plugin hay test dự án không liên quan. Không tạo worker tiến trình con hay dịch vụ nền tách rời.

Một bộ điều phối có thể dùng `subprocess.run(command, timeout=60, check=True)`, trong đó `command` là danh sách đối số cố định chỉ chọn tệp kiểm thử đã chỉ định trong môi trường được chuẩn bị trước. Khi hết timeout, Python dừng và thu hồi tiến trình con rồi báo `TimeoutExpired`; thời gian tạo tiến trình ban đầu có giới hạn phụ thuộc nền tảng nên không phải cam kết thời gian thực tuyệt đối. [subprocess.run, Python 3.11](https://docs.python.org/3.11/library/subprocess.html#subprocess.run). Đây là thiết kế giới hạn thực thi, không phải yêu cầu chạy bộ mã trong bài.

## Assertion đi qua worker cho retry và chống trùng

```python
def test_retry_then_success(offline):
    with offline.worker():
        result = offline.submit(
            "retry", "  xin   chao  ", 200, fail_before=2,
        )
        assert received(result) == {"state": "done", "value": "XIN CHAO"}

    calls, effects = offline.store.snapshot("retry")
    assert [c["retry"] for c in calls] == [0, 1, 2]
    assert {c["id"] for c in calls} == {result.id}
    assert all(not c["eager"] and not c["direct"] for c in calls)
    assert all(c["thread"] != get_ident() for c in calls)
    assert effects == [("retry", "XIN CHAO")]


def test_retry_budget_is_finite(offline):
    with offline.worker():
        result = offline.submit("exhausted", "sample", 200, fail_before=99)
        with pytest.raises(TransientError):
            received(result)
        assert result.state == "FAILURE"

    calls, effects = offline.store.snapshot("exhausted")
    assert [c["retry"] for c in calls] == [0, 1, 2]
    assert effects == []


def test_invalid_input_is_not_retried(offline):
    with offline.worker():
        result = offline.submit("invalid", "   ", 200)
        with pytest.raises(ValueError):
            received(result)

    calls, effects = offline.store.snapshot("invalid")
    assert [c["retry"] for c in calls] == [0]
    assert effects == []


def test_distinct_messages_share_business_key(offline):
    with offline.worker():
        first = offline.submit("same-job", "same text", 200)
        second = offline.submit("same-job", "same text", 200)
        assert first.id != second.id
        outcomes = [received(first), received(second)]
        assert sorted(o["state"] for o in outcomes) == ["done", "duplicate"]
        assert {o["value"] for o in outcomes} == {"SAME TEXT"}

        conflict = offline.submit("same-job", "different text", 200)
        with pytest.raises(ValueError, match="different input"):
            received(conflict)

    calls, effects = offline.store.snapshot("same-job")
    assert len(calls) == 3
    assert [c["retry"] for c in calls] == [0, 0, 0]
    assert effects == [("same-job", "SAME TEXT")]
```

`fail_before=99` không có nghĩa fixture cho phép 99 lần chạy. Nó chỉ làm cho cả ba lượt được cấp phép đều lỗi, nhằm kiểm điểm dừng của task. Đừng dùng `max_retries=None` trong đồ gá này. Theo hợp đồng API, `max_retries` đếm số lần thử lại, không bao gồm lượt đầu; tham số `exc` cũng ảnh hưởng loại ngoại lệ được trả khi hết ngân sách. [API Task.retry, Celery 5.5.3](https://docs.celeryq.dev/en/v5.5.3/reference/celery.app.task.html#celery.app.task.Task.retry).

Ca thành công không bắt buộc quan sát được trạng thái trung gian `RETRY`: retry tức thời có thể hoàn tất trước lần đọc trạng thái đầu tiên. Chuỗi `request.retries` được ghi ở đầu mỗi lượt mới là bằng chứng phù hợp cho ca này. Đồng thời, không chỉ đếm `Store.perform` mà bỏ qua kiểm tra ngữ cảnh: một vòng lặp gọi trực tiếp cũng có thể tạo ba lần gọi giả tạo nhưng không đi qua worker.

Fixture cố tình dùng `countdown=0` để kiểm cơ chế gửi lại, không kiểm độ trễ backoff. Nếu ứng dụng có công thức backoff, hãy kiểm riêng hàm tính lịch bằng đầu vào cố định và chuỗi giá trị mong đợi. Jitter cần nguồn ngẫu nhiên được điều khiển tại seam ứng dụng hoặc kiểm theo miền giá trị, không viết assertion thời gian chính xác dựa vào giấc ngủ của hệ điều hành.

Kiểm chống trùng ở đây là hai thông điệp được xử lý tuần tự bởi một worker. Nó chứng minh hợp đồng nhận lại công việc trong điều kiện đã định, chưa chứng minh hai tiến trình cạnh tranh cùng khóa. Bài kiểm cạnh tranh của kho thật cần một thiết kế riêng; không biến test này thành thử tải hay tự mở thêm worker ngoài phạm vi.

## Lịch đến hạn và hết hạn: kiểm đồng hồ nào?

Cần phân biệt ít nhất bốn khái niệm:

| Khái niệm | Ý nghĩa | Không được suy diễn |
| --- | --- | --- |
| Thời điểm đến hạn của lịch | Khi nào producer được phép phát yêu cầu | Không bảo đảm worker thực thi chính xác tại thời điểm đó |
| Deadline nghiệp vụ | Sau mốc nào không được tạo hiệu ứng mới | Không tự hủy công việc đã ghi kết quả |
| `expires` của Celery | Hạn thông điệp do framework xử lý | Không phải đồng hồ giả của `Store` |
| Hạn lưu kết quả | Khi nào backend có thể dọn kết quả | Không có nghĩa tác vụ chưa từng chạy |

### Kiểm biên deadline bằng worker thật

```python
@pytest.mark.parametrize(
    "now, expected_state, expected_effects",
    [(99, "done", 1), (100, "expired", 0), (101, "expired", 0)],
)
def test_business_deadline(offline, now, expected_state, expected_effects):
    offline.store.set_time(now)
    with offline.worker():
        result = offline.submit("deadline", "local sample", 100)
        outcome = received(result)
        assert outcome["state"] == expected_state

    calls, effects = offline.store.snapshot("deadline")
    assert len(calls) == 1
    assert len(effects) == expected_effects
```

Mỗi bộ tham số có fixture riêng, không nối kết quả của `99` sang `100`. Ở ca hết hạn, thân task vẫn được worker gọi để kiểm deadline nghiệp vụ rồi trả `{"state": "expired"}`. Với Celery, đó vẫn có thể là một tác vụ hoàn thành thành công ở cấp framework. Không được đánh đồng giá trị trả về này với trạng thái `REVOKED`.

Đổi `Store.now` không đổi đồng hồ của Celery. Nó cũng không làm timer `countdown` hoặc `eta` chạy nhanh. Không patch toàn cục `time.sleep`, đồng hồ monotonic hay toàn bộ `datetime` vì có thể phá cơ chế chờ của consumer và bộ chạy kiểm thử.

### Quét một lịch nhỏ thay vì chạy scheduler nền

Ba mục lịch độc lập đủ để kiểm quyết định phát, bỏ và chờ. Hàm sau chỉ quét một lần, không có vòng lặp daemon:

```python
def dispatch_once(plan, now, submit):
    published = []
    for row in plan:
        if row["status"] != "pending":
            continue
        if now >= row["expires_at"]:
            row["status"] = "expired"
        elif now >= row["run_at"]:
            result = submit(row["key"], row["text"], row["expires_at"])
            row["status"] = "sent"
            published.append(result)
    return published


def test_finite_schedule(offline):
    plan = [
        dict(key="old", text="old sample", run_at=90,
             expires_at=100, status="pending"),
        dict(key="due", text="due sample", run_at=100,
             expires_at=110, status="pending"),
        dict(key="later", text="later sample", run_at=101,
             expires_at=110, status="pending"),
    ]
    with offline.worker():
        first_batch = dispatch_once(plan, 100, offline.submit)
        assert len(first_batch) == 1
        assert received(first_batch[0])["state"] == "done"
        assert [r["status"] for r in plan] == ["expired", "sent", "pending"]

        offline.store.set_time(101)
        second_batch = dispatch_once(plan, 101, offline.submit)
        assert len(second_batch) == 1
        assert received(second_batch[0])["state"] == "done"
        assert dispatch_once(plan, 101, offline.submit) == []

    assert offline.store.snapshot("old") == ([], [])
    assert len(offline.store.snapshot("due")[1]) == 1
    assert len(offline.store.snapshot("later")[1]) == 1
```

Test này có đúng ba lần quét trên ba mục, không đợi thời gian thực trôi qua và không khởi động Celery Beat. Nó kiểm hàm quyết định lịch của ví dụ cùng đường tiêu thụ các thông điệp đã phát; nó không kiểm scheduler của framework. Việc gửi rồi mới đánh dấu `sent` cũng có khoảng hở nếu producer lỗi giữa hai bước. Không gọi đồ gá này là outbox bền vững hay bảo đảm chỉ gửi đúng một lần. Hợp đồng chống trùng ở consumer vẫn cần thiết nếu producer phát lại.

### Khi yêu cầu liên quan trực tiếp đến `expires` của Celery

Trong Celery 5.5.3, `expires` có thể là số giây hoặc `datetime`; khi worker nhận tác vụ đã hết hạn, tài liệu mô tả việc đánh dấu `REVOKED`. `eta` và `countdown` xác định thời điểm sớm nhất để chạy, không phải hạn hoàn tất. [Expiration và ETA, Celery 5.5.3](https://docs.celeryq.dev/en/v5.5.3/userguide/calling.html#expiration).

Đó là hợp đồng khác với ca `Store.now` trên. Một bản đặc tả kiểm thử native expiry cần ghi rõ:

- Mốc hết hạn có múi giờ, đồng hồ nào được điều khiển và biên so sánh mong đợi.
- Message có đến consumer hay đã bị transport loại trước đó.
- Bằng chứng thân tác vụ không chạy, không chỉ một lần đọc backend.
- Trạng thái hoặc sự kiện mong đợi theo đúng transport và phiên bản.
- Hạn chờ và cách thu hồi tài nguyên nếu không có kết quả cuối.

Không khẳng định `PENDING` chứng minh chưa từng chạy hoặc `REVOKED` luôn quan sát được nếu message bị loại trước khi worker nhận. Trong phạm vi offline của bài, phần native expiry là giới hạn cần ghi nhận, không phải lý do bật broker thật. Ca biên deadline và lịch hữu hạn đã cung cấp bằng chứng về chính sách nghiệp vụ do ứng dụng kiểm soát.

## Phục hồi sau lỗi: đặt lỗi ở đâu mới quan trọng

Một kiểm thử phục hồi có ích phải chỉ được **điểm lỗi**. “Worker gặp lỗi rồi chạy lại” chưa nói rõ hiệu ứng đã ghi chưa và ai phát lại công việc.

```text
nhận yêu cầu
    -> kiểm dữ liệu và deadline
    -> ghi kết quả + khóa chống trùng
    -> trả kết quả từ task
    -> hoàn tất giao nhận theo chính sách transport
```

Trong mô hình này có ba điểm khác nhau:

| Điểm lỗi | Dữ liệu đã có gì? | Kết quả mong đợi khi xử lý lại |
| --- | --- | --- |
| Trước ghi | Chưa có kết quả | Có thể thực hiện lần đầu nếu còn hạn |
| Sau ghi, trước trả thành công | Có kết quả và sổ hiệu ứng | Nhận diện đã xong, không ghi thêm |
| Worker/transport biến mất khi còn giao nhận chưa xác nhận | Phụ thuộc nơi giữ dữ liệu và giao nhận | Phải có bằng chứng transport riêng, không suy từ exception thông thường |

### Lỗi sau ghi và consumer mới, nhưng không giả lập một vụ sập broker

```python
def test_replay_after_commit_and_consumer_restart(offline):
    with offline.worker():
        first = offline.submit("recover", "small sample", 200, fail_after=True)
        assert received(first) == {"state": "duplicate", "value": "SMALL SAMPLE"}

    before, effects_before = offline.store.snapshot("recover")
    assert [c["retry"] for c in before] == [0, 1]
    assert effects_before == [("recover", "SMALL SAMPLE")]

    # Consumer cũ đã dừng bình thường. Kho vẫn do fixture giữ.
    # Đổi thời gian để kiểm cả trường hợp kết quả cũ đã qua deadline.
    offline.store.set_time(201)
    with offline.worker():
        replay = offline.submit("recover", "small sample", 200)
        assert replay.id != first.id
        assert received(replay) == {"state": "duplicate", "value": "SMALL SAMPLE"}

    calls, effects = offline.store.snapshot("recover")
    assert [c["retry"] for c in calls] == [0, 1, 0]
    assert calls[-1]["id"] == replay.id
    assert not calls[-1]["eager"] and not calls[-1]["direct"]
    assert effects == effects_before
```

Lượt đầu ghi kết quả rồi ném lỗi được bắt; wrapper yêu cầu retry, nên đây là phục hồi sau lỗi ở lớp ứng dụng. Sau đó test dừng consumer bình thường, giữ nguyên kho và tự gửi một yêu cầu mới. Worker mới đọc lại khóa và trả kết quả cũ. Không có bước gọi trực tiếp task để giả làm phục hồi.

Ca này **không** chứng minh:

- Bộ nhớ sống sót khi cả tiến trình kiểm thử chết.
- Một worker bị chấm dứt đột ngột sẽ tự làm message được phát lại.
- Broker tự phục hồi hàng đợi, kết nối hoặc xác nhận chưa hoàn tất.
- Hai worker ghi đồng thời chỉ tạo một hiệu ứng trong cơ sở dữ liệu thật.
- Hiệu ứng ở hệ thống bên ngoài nguyên tử với bản ghi chống trùng.

Celery 5.5.3 có những khác biệt đáng chú ý giữa task kết thúc lỗi, tiến trình con mất và lựa chọn ACK. Ngay cả `acks_late` cũng không có nghĩa mọi trường hợp mất tiến trình con đều được giao lại; tùy chọn như `task_reject_on_worker_lost` có rủi ro tạo vòng lặp. [Cấu hình ACK và worker mất, Celery 5.5.3](https://docs.celeryq.dev/en/v5.5.3/userguide/configuration.html#task-reject-on-worker-lost). Vì vậy không sửa cấu hình thật chỉ để làm một test “xanh”, và không dùng việc ném ngoại lệ bình thường để tuyên bố đã kiểm lỗi tiến trình.

Nếu cần viết đặc tả cho một kiểm thử sập worker sau này, hãy giới hạn nó thành một yêu cầu, một điểm chặn đã biết trước hoặc sau commit, một lần thay worker, số lần giao lại tối đa và thời hạn kết thúc. Đặc tả phải nêu kho nào sống qua lần thay worker, chính sách giao nhận nào tạo lần nhận tiếp theo, cùng bằng chứng không có hiệu ứng lặp. Phần đó chưa được thực thi và không thuộc bộ ví dụ không-broker của bài.

## Đọc kết quả đúng phạm vi trước khi phát hành

Một báo cáo kiểm thử tốt mô tả bằng chứng, không chỉ ghi “retry và recovery hoạt động”. Với các ca trên, báo cáo nên có dạng:

```text
Phạm vi: worker Celery nhúng, solo, memory transport, kho trong tiến trình.
Lỗi được chèn: trước ghi / sau ghi; không có ngắt mạng hay sập tiến trình.
Retry: ghi lại các retry index, lỗi cuối và số hiệu ứng.
Chống trùng: phân biệt message ID với job_key; kiểm cả nội dung xung đột.
Deadline: đồng hồ logic, now < expires_at; không phải native expiry.
Lịch: ba mục, ba lần quét tối đa; không có scheduler nền.
Phục hồi: retry sau ghi và replay qua consumer mới, giữ kho fixture.
Chưa chứng minh: độ bền broker, redelivery sau crash, cạnh tranh liên tiến trình.
```

## Lỗi thường gặp và cách sửa

Khi một ca không đạt, đọc dấu hiệu theo đường xử lý thay vì thử lại cả bộ ca cho đến khi có lần qua:

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Kết quả đúng nên coi là đã kiểm worker, dù request là eager/direct | Lời gọi chạy tại chỗ, bỏ qua đóng gói và tiêu thụ thông điệp | Đặt `task_always_eager=False`, gửi bằng `apply_async`; kiểm hai cờ request đều sai và thread khác thread test |
| `get` timeout, sổ lần gọi rỗng | Task chưa đăng ký hoặc consumer nghe queue khác nên chưa có bằng chứng task chạy | Đối chiếu tên task đã đăng ký và `queue_name` ở producer với `queues` ở worker; giữ timeout hữu hạn, không thêm `sleep` để che sai định tuyến |
| Retry index đúng nhưng có nhiều hiệu ứng cho một khóa | Dấu hoàn thành và hiệu ứng được ghi tách rời hoặc chỉ chống trùng bằng Task ID | Tra `job_key`, kiểm nội dung chuẩn hóa; ghi dấu và hiệu ứng trong cùng vùng nguyên tử như `Store.perform` |
| Dữ liệu trắng gây ba lượt xử lý | Bắt mọi ngoại lệ làm lỗi vĩnh viễn cũng bị retry, tốn ngân sách vô ích | Chỉ bắt `TransientError`; để `ValueError` kết thúc ngay và kiểm retry index `[0]`, hiệu ứng rỗng |
| Sửa `Store.now` rồi đòi `expires` của Celery đổi theo | Nhầm đồng hồ nghiệp vụ với đồng hồ framework, dẫn đến kết luận sai về hết hạn | Kiểm biên nghiệp vụ bằng `set_time(99/100/101)` trên đúng kho fixture; ghi native expiry là hợp đồng chưa được kiểm |
| Test qua riêng nhưng lỗi khi chạy cùng, hoặc định kết nối ra ngoài | Dùng chung queue/app hoặc sót URL đọc/ghi từ môi trường khiến consumer nhận sai nguồn | Tạo app/queue riêng, xóa biến môi trường broker cả hai chiều, assert các URL bộ nhớ; cô lập tiến trình và chặn mạng ngoài ở sandbox |
| Worker không dừng nhưng chỉ tăng timeout `get` | `get` không bao setup/teardown, context hoặc tài nguyên còn sống làm test treo | Thoát mọi context worker trước dọn result/queue/app; giữ `shutdown_timeout=5` và watchdog ngoài tiến trình cho toàn vòng đời, hết ngân sách thì báo lỗi |

Không chữa timeout bằng cách thêm `sleep` hoặc tăng số lần retry toàn bộ test cho đến khi có lần qua. Hãy thu thập Task ID, khóa nghiệp vụ, retry index, nhánh hết hạn và số hiệu ứng trong sandbox. Dữ liệu chẩn đoán phải là dữ liệu giả, không đính kèm payload riêng tư hoặc thông tin truy cập.

Kết luận cần giữ trước khi đóng gói ứng dụng: unit test bảo vệ phép biến đổi và quyết định cục bộ; worker test bảo vệ đường tiêu thụ, retry và hợp đồng nhận lại công việc; transport test mới trả lời được câu hỏi về độ bền và giao nhận sau lỗi hạ tầng. Với phạm vi hữu hạn và ngoại tuyến ở đây, bằng chứng mạnh nhất là **worker thực sự nhận các message đã định, kết thúc trong ngân sách và chỉ tạo đúng số hiệu ứng được phép**, kèm mô tả rõ những điều chưa kiểm.

## Bài thực hành

Các bài độc lập, chỉ thiết kế mã và assertion trên fixture ngoại tuyến của sản phẩm mẫu. Không chạy mã trong bài, cài gói, bật broker, dùng ứng dụng thật hay tạo scheduler nền. Mỗi bài dùng kho và queue mới; mọi yêu cầu phải qua `submit` trong context worker, không gọi trực tiếp thân task.

1. **Nhận diện đường worker:** Với `now=100`, gửi khóa `basic`, chuỗi `"  du   lieu  "`, hạn `200`, không chèn lỗi. Viết một test trả kết quả `DU LIEU` và chứng minh có đúng một lượt ở consumer, không eager/direct, không cùng thread test, đúng một hiệu ứng. Đầu ra cần có assertion kết quả, ngữ cảnh, số lượt và sổ hiệu ứng.
2. **Điểm dừng retry:** Gửi khóa `limit`, chuỗi `sample`, hạn `200`, `fail_before=3` khi `max_retries=2`. Viết assertion cho ngoại lệ cuối, trạng thái framework, dãy retry index, tập Task ID và số hiệu ứng. Nêu vì sao không có lượt index `3`; không tăng ngân sách để làm ca thành công.
3. **Trùng qua deadline và xung đột:** Lần đầu gửi `canonical`, chuỗi `"  cung   noi dung  "`, hạn `200`, nhận xong rồi đặt đồng hồ `201`. Gửi lại cùng khóa với `"cung noi dung"`, sau đó cùng khóa với `"noi dung khac"`. Viết bảng kết quả ba message, số Task ID phân biệt, retry index và hiệu ứng cuối. Giữ nguyên quy tắc tra kết quả cũ trước kiểm deadline.
4. **Lịch hữu hạn và phục hồi sau ghi:** Thiết kế một test với ba mục `old` (`run_at=90`, `expires_at=100`), `due` (`100`, `110`), `later` (`101`, `110`), mỗi chuỗi bằng tên khóa và trạng thái ban đầu `pending`. Chỉ mục `due` được chèn `fail_after=True` qua một wrapper của `submit`. Trong consumer thứ nhất, quét đúng hai lần ở `now=100`, chờ kết quả đã phát rồi dừng consumer. Đặt đồng hồ `111`; trong consumer mới, quét lần thứ ba rồi gửi mới khóa `due`, nội dung `due`, hạn `110`. Đầu ra là bảng trạng thái lịch sau mỗi lần quét, số message gốc, dãy retry của `due`, sổ hiệu ứng và một câu giới hạn bằng chứng phục hồi. Không có lần quét thứ tư hoặc chờ thời gian thực.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Trong `with offline.worker()`, đặt `result = offline.submit("basic", "  du   lieu  ", 200)` và kiểm `received(result) == {"state": "done", "value": "DU LIEU"}`. Sau context, lấy `calls, effects = offline.store.snapshot("basic")`: `len(calls) == 1`, `calls[0]["retry"] == 0`, `calls[0]["id"] == result.id`, hai cờ `eager`, `direct` đều sai, `calls[0]["thread"] != get_ident()`, `effects == [("basic", "DU LIEU")]`. Các dấu hiệu này phân biệt phép biến đổi đúng với việc thật sự đi qua consumer.
2. Bao `received(result)` trong `pytest.raises(TransientError)` và kiểm `result.state == "FAILURE"`. Snapshot phải có retry index `[0, 1, 2]`, tập ID `{result.id}` và `effects == []`. Ba lượt đều lỗi trước ghi; `max_retries=2` là hai lần thử lại sau lượt đầu nên wrapper không được tạo lượt thứ tư.
3. Kết quả lần lượt là `{"state": "done", "value": "CUNG NOI DUNG"}`, `{"state": "duplicate", "value": "CUNG NOI DUNG"}` và `ValueError` có thông điệp chứa `different input`. Ba message mới có ba ID khác nhau, retry index `[0, 0, 0]`, sổ hiệu ứng chỉ `[('canonical', 'CUNG NOI DUNG')]`. Kho chuẩn hóa khoảng trắng trước khi so nội dung; duplicate là tra kết quả đã tồn tại nên không bị deadline chặn. Xung đột vẫn bị từ chối dù đã quá hạn, không được biến thành `expired` hay trả nhầm kết quả cũ.
4. Wrapper hữu hạn có thể được định nghĩa như sau, rồi truyền vào `dispatch_once` cho đúng ba lần quét đã giao:

   ```python
   def submit_with_fault(key, text, expires_at):
       return offline.submit(
           key, text, expires_at, fail_after=(key == "due"),
       )
   ```

   Sau lần quét thứ nhất, trạng thái là `["expired", "sent", "pending"]`, phát một message `due`; kết quả cuối là `{"state": "duplicate", "value": "DUE"}` vì lỗi sau ghi dẫn đến retry nhận ra kết quả cũ. Lần quét thứ hai không phát thêm và giữ nguyên trạng thái. Sau `set_time(111)`, lần quét thứ ba trả danh sách rỗng, trạng thái thành `["expired", "sent", "expired"]`. Replay `offline.submit("due", "due", 110)` qua consumer mới trả cùng giá trị với `state="duplicate"`, ID khác message đầu. Tổng cộng hai message gốc, ba lượt task với retry index `[0, 1, 0]`; `old` và `later` đều có snapshot `([], [])`, `due` có đúng `[('due', 'DUE')]` trong sổ hiệu ứng. Các kết quả phải được chờ trước khi thoát từng context. Test chỉ chứng minh nhận lại công việc với kho còn sống và consumer dừng bình thường, không chứng minh broker tự redelivery sau crash.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chuyển lời gọi trực tiếp task sang gọi `delay` chưa đủ để nói rằng test đã đi qua worker?
2. Retry, replay nghiệp vụ và redelivery khác nhau ở tác nhân nào? Vì sao đếm Task ID không thay thế đếm lượt vào thân task?
3. `run_at`, deadline nghiệp vụ, `expires` của Celery và thời hạn lưu kết quả trả lời bốn câu hỏi khác nhau như thế nào?
4. Vì sao một message được trả `state="expired"` vẫn có thể thành công ở cấp Celery, còn một duplicate sau deadline vẫn trả giá trị cũ?
5. Giữ kho `Store` rồi thay consumer kiểm được điều gì và chưa chứng minh được điều gì về tính nguyên tử, độ bền và phục hồi?
6. Vì sao không bắt buộc đọc thấy trạng thái `RETRY`, và vì sao `get(timeout=3)` chưa đủ giới hạn thời gian của cả test?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Eager có thể làm `delay` chạy tại chỗ. Cần tắt eager và kiểm request không eager/direct, thread khác test, cùng kết quả và sổ lượt từ consumer. Cú pháp gửi không tự chứng minh cấu hình và đường thực thi.
2. Retry do task yêu cầu sau lỗi tạm thời; replay do producer gửi yêu cầu nghiệp vụ mới; redelivery do cơ chế giao nhận phát lại message. Retry Celery giữ Task ID nhưng tăng `request.retries`, còn replay có thể đổi ID mà giữ `job_key`, nên phải ghi riêng ID, lượt và hiệu ứng.
3. `run_at` quyết định khi nào producer được phép phát; deadline nghiệp vụ quyết định còn được ghi hiệu ứng mới không; `expires` là hạn message do framework xử lý; hạn lưu kết quả quyết định khi nào backend dọn dữ liệu tra cứu. Đổi một đồng hồ không mặc nhiên điều khiển ba cơ chế còn lại.
4. `expired` trong ví dụ là dữ liệu trả về bình thường, không phải lệnh revoke của framework, nên không đồng nghĩa `REVOKED`. Với duplicate, công việc đã hoàn tất và không tạo hiệu ứng mới; trả giá trị cũ sau deadline là hợp đồng tra cứu đã chọn, không phải nới hạn xử lý.
5. Ca này kiểm việc nhận diện kết quả cũ qua consumer mới và vùng nguyên tử do `Lock` bảo vệ trong một tiến trình. Nó không kiểm dữ liệu sống qua mất tiến trình, broker phát lại sau crash, khóa liên tiến trình hay hiệu ứng bên ngoài nguyên tử với dấu hoàn thành; bộ nhớ và lỗi ứng dụng không cung cấp các bằng chứng đó.
6. Retry tức thời có thể đi qua trạng thái `RETRY` trước lần đọc backend đầu tiên; sổ retry index mới là bằng chứng ổn định. Timeout `get` chỉ bao lần chờ kết quả, không bao chờ worker khởi động và toàn bộ teardown. Cần watchdog ngoài tiến trình cho toàn vòng đời bên cạnh timeout nhận và dừng worker.

</details>

## Checklist trước khi xuất bản

- [ ] Cấu hình khóa phiên bản tham chiếu; fixture không nhập cấu hình hay khởi động ứng dụng thật.
- [ ] Xóa biến môi trường broker chung, đọc và ghi; assert cả ba URL là `memory://`, backend là `cache+memory://`, sandbox chặn mạng ngoài.
- [ ] Mỗi ca có app, queue và kho riêng; producer và consumer dùng cùng queue được tạo cho ca đó.
- [ ] Payload và kết quả chỉ dùng JSON, dữ liệu giả; không có bí mật, gọi API hoặc hiệu ứng ra hệ thống ngoài.
- [ ] Assertion ngữ cảnh xác nhận `is_eager=False`, `called_directly=False` và task chạy ngoài thread test, không mock consumer hay `Task.retry`.
- [ ] Kiểm đủ thành công sau retry, hết ngân sách và dữ liệu sai; đối chiếu retry index và hiệu ứng, không phụ thuộc việc đọc thấy `RETRY`.
- [ ] Kiểm khóa trùng cùng nội dung, nội dung xung đột và lỗi sau ghi; mỗi khóa hợp lệ chỉ tạo một hiệu ứng trong phạm vi fixture.
- [ ] Kiểm riêng biên `now < expires_at`, `==`, `>` và tra kết quả đã xong sau deadline; không gọi đó là kiểm native expiry.
- [ ] Lịch chỉ có ba mục và tối đa ba lần quét; không dùng Beat, daemon, `sleep` hay lịch chạy vô hạn.
- [ ] Ca phục hồi đi qua consumer mới với message mới, giữ kho có chủ đích; báo cáo không tuyên bố đã kiểm crash, độ bền broker hoặc cạnh tranh liên tiến trình.
- [ ] Giới hạn tám message gốc mỗi ca, hai retry mỗi chuỗi, chờ kết quả ba giây, dừng worker năm giây; watchdog ngoài tiến trình bao setup–test–teardown trong ngân sách hữu hạn và không tự chạy lại mãi.
- [ ] Thoát context worker trước `forget`, xóa queue và đóng app; báo cáo kết quả kỳ vọng khác rõ với bằng chứng thực thi thực tế.

## Tài liệu tham khảo

- [Testing with Celery 5.5.3](https://docs.celeryq.dev/en/v5.5.3/userguide/testing.html): Tra giới hạn của eager, cách tách unit test khỏi kiểm thử worker và các tiện ích kiểm thử tích hợp.
- [Calling Tasks, Celery 5.5.3](https://docs.celeryq.dev/en/v5.5.3/userguide/calling.html): Tra khác biệt giữa gọi trực tiếp, `delay`, `apply_async` và ý nghĩa `eta`, `countdown`, `expires`.
- [API Task.retry, Celery 5.5.3](https://docs.celeryq.dev/en/v5.5.3/reference/celery.app.task.html#celery.app.task.Task.retry): Tra ngân sách `max_retries`, ngoại lệ `exc` và hợp đồng gửi lại tác vụ.
- [Memory transport, Kombu 5.5.4](https://docs.celeryq.dev/projects/kombu/en/v5.5.4/reference/kombu.transport.memory.html): Tra cơ chế bộ nhớ giữa các thread và giới hạn khi suy luận về broker hoặc hai tiến trình độc lập.
- [Embedded worker API, Celery 5.5.3](https://docs.celeryq.dev/en/v5.5.3/reference/celery.contrib.testing.worker.html): Tra `start_worker`, kiểm tra ping và tham số dừng worker dùng trong fixture tích hợp.
- [subprocess.run, Python 3.11](https://docs.python.org/3.11/library/subprocess.html#subprocess.run): Tra timeout của tiến trình con và `TimeoutExpired` khi thiết kế watchdog bao toàn vòng đời test.
