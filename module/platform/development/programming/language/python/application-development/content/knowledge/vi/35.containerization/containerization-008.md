# Health check, log qua luồng chuẩn và giới hạn tài nguyên

> **Trọng tâm bài học:** Ghép trạng thái sức khỏe, log qua `stdout`/`stderr` và ngân sách tài nguyên để diễn giải hồ sơ ứng dụng Python. **Nguyên tắc cốt lõi:** Tách vòng đời khỏi sức khỏe, tách luồng khỏi mức log và so sánh đúng đơn vị, phạm vi trước khi kết luận nguyên nhân.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt trạng thái vòng đời với trạng thái sức khỏe của container.
- Đọc chuỗi kết quả health check, kể cả giai đoạn khởi động và phục hồi.
- Giải thích đường đi của `stdout`, `stderr`, bộ đệm và log driver.
- Tính một ngân sách RAM, CPU và lưu trữ log hữu hạn cho ứng dụng Python.
- Viết kết luận có căn cứ, tách điều quan sát được khỏi giả thuyết nguyên nhân.

## Bối cảnh và phạm vi

Một ứng dụng Python có thể còn tiến trình nhưng không hoàn thành được công việc. Một dòng log lỗi có thể chỉ phản ánh một thao tác đã được xử lý. Một ảnh chụp bộ nhớ thấp cũng chưa chứng minh ứng dụng có đủ ngân sách khi khởi tạo thêm worker. Khi đọc trạng thái container, cần ghép ba loại bằng chứng: **health check**, **log** và **tài nguyên**.

**Toàn bộ thực hành là đọc dữ liệu tĩnh.** Fixture `NOTEBOX-OFFLINE-01` dưới đây là bộ bản ghi tổng hợp của một ứng dụng ghi chú lành tính do nhóm học tập sở hữu. Nó không tương ứng với hệ thống đang chạy. Không cần Docker, mạng, tài khoản, image hay máy chủ. Không thực hiện probe thật, tạo lưu lượng, chạy tải, gây cạn tài nguyên, chạy/build container hoặc phát hành bất kỳ thứ gì. Các khối cấu hình được chuẩn hóa để học, không phải tệp triển khai có thể đưa thẳng cho Docker hoặc Compose.

Phạm vi kỹ thuật: diễn giải Docker Engine với Linux containers và các ví dụ Python 3.12. Các con số tài nguyên chỉ là giả định của fixture, không phải khuyến nghị mặc định cho mọi dịch vụ web, CLI hay tác vụ nền.

## 1. Ba lớp thông tin cần đọc riêng

| Lớp | Câu hỏi | Ví dụ trong một bản ghi |
| --- | --- | --- |
| Vòng đời | Tiến trình chính còn chạy không? | `running`, `exited`, mã thoát |
| Sức khỏe | Điều kiện do health check định nghĩa có đạt không? | `starting`, `healthy`, `unhealthy` |
| Hoạt động và tài nguyên | Ứng dụng đang làm gì, trong giới hạn nào? | sự kiện log, bộ nhớ được hạch toán, CPU time |

Docker bổ sung health status bên cạnh trạng thái thông thường khi có health check. Vì thế `running` và `unhealthy` có thể cùng xuất hiện; `healthy` chỉ nói phép kiểm tra đã đạt. Xem mô tả chính thức trong [Dockerfile: HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck).

Trong bài này, điều kiện đạt được định nghĩa rất hẹp: **bộ chỉ mục ghi chú nội bộ đã nạp xong và trạng thái nội bộ cho phép đọc**. Nó không kiểm tra người dùng đăng nhập, gửi thư, thanh toán hoặc một dịch vụ bên ngoài. Kết quả đạt không chứng minh toàn bộ ứng dụng hoạt động đúng.

Cần phân biệt thêm ba câu hỏi thiết kế:

- **Khởi động:** ứng dụng đã hoàn thành bước chuẩn bị chưa?
- **Còn hoạt động:** ứng dụng còn có thể tự tiếp tục công việc không?
- **Sẵn sàng phục vụ:** ở thời điểm này có nên giao việc cho ứng dụng không?

Đây là các mục đích khác nhau. Docker health status không tự biến thành ba loại kiểm tra độc lập, và không tự cam kết rằng bộ định tuyến sẽ ngừng giao việc. Trong fixture chỉ có một điều kiện kiểm tra đã được nêu rõ, không có bộ điều phối hay định tuyến.

Một container `unhealthy` cũng không mặc nhiên được Docker Engine khởi động lại. Restart policy của container độc lập gắn với việc container dừng/thoát; chẳng hạn `on-failure` xét mã thoát khác không. Không suy ra một lần restart chỉ từ nhãn sức khỏe. Tham khảo [Docker: restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/).

## 2. Hợp đồng health check và cách đọc kết quả

### 2.1. Các khái niệm tối thiểu

Bảng sau tóm tắt ý nghĩa cần dùng; không phải lệnh để chạy:

| Tên trong Dockerfile | Ý nghĩa |
| --- | --- |
| `--interval` | Khoảng chờ giữa các lần kiểm tra thông thường, tính sau khi lần trước hoàn thành |
| `--timeout` | Một lần kiểm tra vượt thời gian này được tính là thất bại |
| `--retries` | Số lần thất bại liên tiếp cần để chuyển sang `unhealthy` |
| `--start-period` | Khoảng khởi tạo có quy tắc miễn tính lỗi ban đầu |
| `--start-interval` | Nhịp kiểm tra trong khoảng khởi tạo; cần Engine 25.0 trở lên |

Mã thoát của **tiến trình kiểm tra**: `0` là đạt, `1` là thất bại, `2` được dành riêng, không dùng làm kết quả tùy ý. Một lần đạt đưa sức khỏe về `healthy`. Thất bại trong `start-period` chưa tính vào ngưỡng; tuy nhiên, nếu đã có một lần đạt trong khoảng đó, các lỗi liên tiếp sau lần đạt bắt đầu được tính. Nguồn cho các quy tắc và yêu cầu phiên bản: [Dockerfile reference, HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck).

Không nhầm ba loại số:

- Mã thoát của **health check** mô tả kết quả một phép kiểm tra.
- Mã thoát của **tiến trình chính** mô tả việc kết thúc container.
- Một mã trong **nội dung log ứng dụng** chỉ có ý nghĩa theo hợp đồng log.

Chẳng hạn, health check trả `1` không nói tiến trình Python chính đã thoát. Ngược lại, một câu log có chữ `healthy` không thay đổi health status mà Engine lưu.

### 2.2. Một hợp đồng hữu ích phải có giới hạn

Để xem xét một thiết kế health check thông thường, trước hết hãy viết ra:

1. Điều kiện nào được coi là đạt và điều kiện nào là chưa đạt?
2. Những bước khởi tạo nào được phép chưa xong lúc ban đầu?
3. Phép kiểm tra có chỉ đọc, kết thúc nhanh và không thay đổi dữ liệu không?
4. Thời gian, bộ nhớ, thông điệp kết quả có giới hạn rõ không?
5. Điều gì **nằm ngoài** phạm vi kiểm tra?

Với `NOTEBOX-OFFLINE-01`, hợp đồng là đọc trạng thái chỉ mục nội bộ có sẵn, không ghi cơ sở dữ liệu, không sửa cache và không liên hệ bất kỳ đích mạng nào. Chỉ cần một mã lý do ngắn như `index_not_ready`; không xuất mật khẩu, biến môi trường, đường dẫn riêng tư hay toàn bộ traceback vào kết quả sức khỏe.

Việc kết quả kiểm tra thất bại chưa đủ để kết luận ứng dụng lỗi. Hợp đồng kiểm tra có thể sai: đòi một thành phần không cần thiết, diễn giải sai trạng thái nội bộ hoặc phụ thuộc vào công cụ không tồn tại. Bài tập chỉ yêu cầu nhận diện khả năng đó từ bản ghi, không chạy một phép kiểm tra thay thế.

## 3. Fixture sức khỏe: khởi động, lỗi liên tiếp và phục hồi

### 3.1. Dữ kiện đầu vào đầy đủ

Đây là phiếu cấu hình học tập, **không phải cú pháp cấu hình Docker**:

```text
fixture_id: NOTEBOX-OFFLINE-01
owner: nhom-hoc-tap
application: notebox
runtime_model: Python 3.12 / Linux container
engine_semantics: Docker Engine 25.0, reference model only
network_activity: none
health_contract: read_only_internal_index_ready
start_period_ms: 20000
start_interval_ms: 5000
interval_ms: 30000
timeout_ms: 2000
retries: 3
main_process: running throughout H0..H6
restart_count: 0 throughout H0..H6
initial_health: starting
```

Các thời điểm sau là thời gian tương đối kể từ lúc bắt đầu fixture; đơn vị **mili giây**. Đây là danh sách đầy đủ các lần kiểm tra được mô tả trong khoảng này. Không cần nội suy một lần kiểm tra bị thiếu.

| Mốc | Bắt đầu | Kết thúc | Thời gian chạy | Kết quả kiểm tra | Lý do tổng hợp |
| --- | ---: | ---: | ---: | ---: | --- |
| H0 | 0 | 0 | không áp dụng | chưa có | tiến trình chính bắt đầu |
| H1 | 5000 | 5100 | 100 ms | 1 | `index_initializing` |
| H2 | 10100 | 10180 | 80 ms | 0 | `index_ready` |
| H3 | 40180 | 40260 | 80 ms | 1 | `index_not_ready` |
| H4 | 70260 | 70340 | 80 ms | 1 | `index_not_ready` |
| H5 | 100340 | 100420 | 80 ms | 1 | `index_not_ready` |
| H6 | 130420 | 130500 | 80 ms | 0 | `index_ready` |

Các lần kiểm tra đều dưới `timeout_ms=2000`; không có timeout trong bảng. H1 đến H2 cách nhau 5000 ms tính từ khi H1 kết thúc. Sau H2, các lần tiếp theo cách nhau 30000 ms tính từ khi lần trước kết thúc. Thời gian chạy 80 hoặc 100 ms là thời gian trôi qua, không phải lượng CPU đã tiêu thụ.

Lịch tổng hợp này dùng quy tắc của Engine 25.0: sau khi đã `healthy`, nhịp thông thường được dùng thay nhịp khởi tạo. Có thể đối chiếu phần `monitor` trong [mã nguồn chính thức Moby v25.0.0](https://github.com/moby/moby/blob/v25.0.0/daemon/health.go#L234-L301). Đây là mốc tham chiếu để hiểu bản ghi, không phải đề nghị cài một phiên bản cụ thể.

### 3.2. Tự suy luận trước khi xem lời giải

Điền health status và số lỗi liên tiếp được tính sau từng mốc. Sau đó trả lời:

1. H1 có làm số lỗi được tính thành 1 không?
2. Tại H4, container đã `unhealthy` chưa?
3. Thời điểm đầu tiên có đủ bằng chứng chuyển sang `unhealthy` là khi nào?
4. Sau H6 có cần chờ thêm hai lần đạt để về `healthy` không?
5. Dữ kiện nào cho thấy việc phục hồi không phải do restart?

### 3.3. Đối chiếu

<details>
<summary>Đáp án suy luận ở mục 3.2 và diễn giải chuỗi H</summary>

| Mốc sau khi xử lý kết quả | Số lỗi liên tiếp được tính | Health status | Diễn giải |
| --- | ---: | --- | --- |
| H0 | 0 | `starting` | chưa có kết quả |
| H1 | 0 | `starting` | lỗi trong khoảng khởi tạo, chưa từng đạt |
| H2 | 0 | `healthy` | lần đạt đầu tiên ở 10180 ms |
| H3 | 1 | `healthy` | có lỗi nhưng chưa đủ ngưỡng 3 |
| H4 | 2 | `healthy` | hai lỗi liên tiếp, vẫn chưa đủ ngưỡng |
| H5 | 3 | `unhealthy` | lỗi thứ ba được ghi nhận ở 100420 ms |
| H6 | 0 | `healthy` | một lần đạt xóa chuỗi lỗi và phục hồi |

Điểm đáng chú ý: tại H4, nhãn vẫn là `healthy` nhưng hai phép kiểm tra gần nhất đã thất bại. Nhãn phản ánh chính sách làm ổn định trạng thái, không phải lời khẳng định “mọi thứ hiện hoàn hảo”. Vì vậy nên đọc cả kết quả gần nhất và chuỗi sự kiện.

Không dùng công thức `interval × retries` để thay thế việc đọc mốc thời gian. Trong fixture, từ khi H3 **bắt đầu** đến lúc H5 kết thúc là `100420 − 40180 = 60240 ms`. Nếu chỉ biết một điều kiện bắt đầu sai tại một thời điểm không được ghi lại, ta chưa biết chính xác lúc phát hiện đầu tiên. Thời gian thực hiện phép kiểm tra cũng góp vào lịch.

Tại H6, tiến trình chính vẫn `running`, `restart_count` vẫn 0, chuỗi kết quả vừa có một lần đạt. Đó là bằng chứng phù hợp với phục hồi của điều kiện nội bộ mà không restart. Ta chưa biết thay đổi bên trong nào đã làm chỉ mục sẵn sàng lại.

Đối chiếu từng câu ở mục 3.2:

1. Không; H1 nằm trong khoảng khởi tạo trước lần đạt đầu tiên, nên số lỗi được tính vẫn là 0.
2. Chưa; H4 mới có hai lỗi được tính liên tiếp, dưới ngưỡng ba.
3. H5 kết thúc tại 100420 ms; đây là lúc có kết quả thất bại thứ ba liên tiếp được tính.
4. Không; một lần đạt ở H6 đưa sức khỏe về `healthy` và đặt lại chuỗi lỗi.
5. `main_process` luôn `running` và `restart_count` luôn bằng 0; đó là dữ kiện vòng đời độc lập với nhãn sức khỏe.

</details>

### 3.4. Biến thể độc lập về `start-period`

Không cộng biến thể này vào H0–H6. Giả sử một phiếu khác có `start_period_ms=20000`, `retries=3`, và kết quả hoàn thành lần lượt là:

```text
t=6000 ms: 0
t=11000 ms: 1
t=16000 ms: 1
```

Hai lỗi sau lần đạt ở 6000 ms **được tính**, dù đều trước 20000 ms. Sức khỏe còn `healthy` vì mới có hai lỗi. `start-period` không có nghĩa “mọi thất bại trong 20 giây luôn được bỏ qua”. Biến thể chỉ cho thời điểm hoàn thành để luyện quy tắc tính lỗi, không yêu cầu dựng lịch chạy từ chúng.

## 4. Log qua `stdout` và `stderr`

### 4.1. Đường đi của một sự kiện

```mermaid
flowchart TD
    A["Ứng dụng Python / máy chủ WSGI hoặc ASGI"] --> B["stdout hoặc stderr"]
    B --> C["Cơ chế thu thập của runtime"]
    C --> D["Logging driver và nơi lưu"]
    D --> E["Người đọc / bộ phân tích"]
```

`stdout` thường chứa đầu ra thông thường; `stderr` thường dành cho chẩn đoán. Docker đưa hai luồng này vào cơ chế log. Nếu ứng dụng chỉ ghi vào một tệp riêng bên trong container, nội dung đó không tự xuất hiện như đầu ra chuẩn. Khả năng đọc log còn phụ thuộc driver và cơ chế lưu bản sao cục bộ. Tham khảo [Docker: View container logs](https://docs.docker.com/engine/logging/).

**Luồng không phải mức độ nghiêm trọng.** Một logger có thể ghi cả `INFO` lẫn `ERROR` ra `stdout`; một thư viện có thể ghi `INFO` ra `stderr`. Trường `level` và hợp đồng log mới giải thích sự kiện. Một dòng trên `stderr` cũng không tự chứng minh container đã dừng.

Với CLI, nếu `stdout` là kết quả JSON/CSV mà chương trình khác sẽ đọc, nên dành luồng đó cho kết quả, đưa chẩn đoán sang `stderr`. Với dịch vụ web trong fixture, nhóm chọn mỗi sự kiện ứng dụng là một dòng JSON ra `stdout`. Đây là lựa chọn của ứng dụng, không phải quy định chung bắt buộc cho Python.

### 4.2. Bản ghi log tĩnh của fixture

Bên ngoài là phong bì thu thập, bên trong `event` là dữ liệu do ứng dụng ghi. Không coi đây là định dạng JSON nguyên bản của một Docker log driver cụ thể.

```json
{"stream":"stderr","event":{"fixture_id":"NOTEBOX-OFFLINE-01","elapsed_ms":1000,"level":"INFO","component":"bootstrap","event":"startup_begin"}}
{"stream":"stdout","event":{"fixture_id":"NOTEBOX-OFFLINE-01","elapsed_ms":10000,"level":"INFO","component":"index","event":"index_ready"}}
{"stream":"stdout","event":{"fixture_id":"NOTEBOX-OFFLINE-01","elapsed_ms":40000,"level":"WARNING","component":"index","event":"read_state_unavailable","reason":"local_index_state"}}
{"stream":"stdout","event":{"fixture_id":"NOTEBOX-OFFLINE-01","elapsed_ms":100000,"level":"ERROR","component":"index","event":"read_state_unavailable","reason":"local_index_state"}}
{"stream":"stdout","event":{"fixture_id":"NOTEBOX-OFFLINE-01","elapsed_ms":130000,"level":"INFO","component":"index","event":"index_ready"}}
```

Điều có thể kết luận:

- Dòng đầu là `INFO` dù nằm trên `stderr`.
- Sự kiện chưa sẵn sàng ở 40000 ms xuất hiện gần H3, phù hợp với kết quả kiểm tra thất bại sau đó.
- Có sự kiện `ERROR`, nhưng bảng vòng đời vẫn ghi tiến trình chính còn chạy.
- Log `index_ready` ở 130000 ms phù hợp với lần kiểm tra đạt H6.

Điều chưa thể kết luận: chỉ mục bị lỗi vì thiếu bộ nhớ, vì CPU, hay vì một nhánh logic cụ thể. Log chỉ đưa mã lý do `local_index_state`, không có bằng chứng đủ chi tiết để chọn nguyên nhân. Các mốc gần nhau giúp đối chiếu, không tự chứng minh quan hệ nhân quả.

Kết quả ngắn của tiến trình health check và log của ứng dụng là hai nguồn riêng. Không giả định output của health check sẽ xuất hiện như một dòng ứng dụng trong luồng chính. Trong bài, bảng H và các dòng JSON được cung cấp riêng để bạn chủ động ghép theo fixture và thời gian.

### 4.3. Mẫu Python để đọc hiểu

Đoạn dưới minh họa một cấu hình ban đầu cho **tiến trình Python độc lập chưa cấu hình logging**. Chỉ đọc mã và dòng đầu ra dự kiến, không cần thực thi. Nó không gọi mạng, không thu thập môi trường và không cấu hình container.

```python
import json
import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    stream=sys.stdout,
    format="%(message)s",
)
logger = logging.getLogger("notebox")

record = {
    "fixture_id": "NOTEBOX-OFFLINE-01",
    "elapsed_ms": 10000,
    "level": "INFO",
    "component": "index",
    "event": "index_ready",
}
logger.info(json.dumps(record, ensure_ascii=False, separators=(",", ":")))
```

Nội dung dự kiến trên `stdout`, chưa có phong bì của bộ thu thập:

```json
{"fixture_id":"NOTEBOX-OFFLINE-01","elapsed_ms":10000,"level":"INFO","component":"index","event":"index_ready"}
```

`StreamHandler` của Python mặc định dùng `sys.stderr` nếu không truyền stream; bạn có thể chỉ định `sys.stdout`. Hành vi này được mô tả trong [Python 3.12: StreamHandler](https://docs.python.org/3.12/library/logging.handlers.html#streamhandler). Trong ứng dụng có sẵn máy chủ WSGI/ASGI, hãy xem xét cấu hình logging của máy chủ và ứng dụng cùng nhau; mẫu khởi tạo đơn giản không có nghĩa tự thay được mọi access log, error log hay handler đã tồn tại.

Một hợp đồng log có ích nên quy định các trường ổn định, giới hạn kích thước và dữ liệu được phép ghi. Với fixture: mỗi dòng chứa tối đa 512 byte sau mã hóa UTF-8; chỉ có các trường trong ví dụ, không có dữ liệu ghi chú thật. Bộ tạo log trong thiết kế phải tạo bản tóm tắt hợp lệ khi nội dung vượt giới hạn, thay vì cắt thô giữa một ký tự UTF-8 hoặc giữa chuỗi JSON.

Không đưa mật khẩu, token, cookie, chuỗi kết nối hoặc nội dung nhạy cảm vào log. Một mã tương quan do ứng dụng tạo có thể hữu ích hơn việc chép nguyên dữ liệu đầu vào. Với nhiều worker, cần định danh worker/sự kiện nếu muốn ghép trình tự; thứ tự các dòng sau khi gộp hai luồng không đủ để khẳng định thứ tự xử lý toàn cục.

### 4.4. Ba nơi có thể gây hiểu nhầm về “đã ghi log”

| Nơi | Hiện tượng có thể gặp | Cách diễn giải đúng khi chỉ có bản ghi |
| --- | --- | --- |
| Python | đầu ra còn trong bộ đệm | chưa thấy dòng log chưa đồng nghĩa chưa chạy tới đoạn mã |
| Đường chuyển log | ghi log có thể phải chờ nơi nhận | thời gian chờ có thể ảnh hưởng hoạt động ứng dụng |
| Nơi lưu | xoay vòng, hết thời gian lưu, hoặc bỏ bản ghi | phần lịch sử nhìn thấy không nhất thiết đầy đủ |

Với Python 3.12, `-u` hoặc biến `PYTHONUNBUFFERED` có giá trị không rỗng làm `stdout`/`stderr` không đệm ở phía Python; không tác động `stdin`. Chúng không loại bỏ mọi bộ đệm ở runtime hoặc nơi lưu. Nguồn: [Python 3.12: tùy chọn `-u` và `PYTHONUNBUFFERED`](https://docs.python.org/3.12/using/cmdline.html#cmdoption-u).

Docker phân biệt giao log `blocking` và `non-blocking`. Loại thứ hai có bộ đệm trung gian hữu hạn; khi đầy, bản ghi mới có thể bị bỏ. Vì vậy phải cân nhắc khả năng ứng dụng phải chờ với nguy cơ mất log, thay vì coi `non-blocking` là bảo đảm giao log. Nguồn: [Docker: log delivery mode](https://docs.docker.com/engine/logging/configure/#configure-the-delivery-mode-of-log-messages-from-container-to-log-driver).

Bài này không tạo tình huống làm đầy bộ đệm. Chỉ ghi nhận trong phiếu dự toán có 4 MiB dành cho bộ đệm phía runtime và một chính sách lưu log hữu hạn.

## 5. Giới hạn tài nguyên: đặt trần khác với dự toán nhu cầu

### 5.1. Những đại lượng không nên đánh đồng

| Đại lượng | Vai trò |
| --- | --- |
| Hard memory limit | Trần bộ nhớ được cơ chế runtime/kernel áp dụng |
| Memory reservation | Mức mềm, không phải trần và không bảo đảm RAM riêng |
| CPU quota | Trần thời gian CPU theo chu kỳ, khác với độ trễ đáp ứng |
| CPU shares | Trọng số khi có cạnh tranh, không phải trần CPU tuyệt đối |
| Ngân sách ứng dụng | Dự toán để giữ nhu cầu dưới trần, gồm cả phần dự phòng |

Docker hỗ trợ hard/soft memory limits và CPU quota; `--cpus` biểu diễn năng lực CPU tối đa tương đương quota/period. Các đặc tính này thuộc Linux containers và còn phụ thuộc hỗ trợ kernel/cgroup. Nguồn: [Docker: Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/).

Đặt một giới hạn không làm ứng dụng tự tiết kiệm bộ nhớ. Với Python, cần tính số worker, dữ liệu/cache trong từng worker, vùng đệm, thư viện native và chi phí khởi tạo. Tác vụ nền trong cùng phạm vi giới hạn cũng tiêu thụ ngân sách. Chỉ tăng số worker theo số CPU của host mà không xét hạn mức container có thể làm dự toán RAM không còn đúng.

OOM (*out of memory*) là tình trạng thiếu bộ nhớ; kernel có thể kết thúc tiến trình khi xảy ra tình trạng này. Trần bộ nhớ không bảo đảm ứng dụng sẽ nhận được một ngoại lệ Python có thể xử lý. Phiếu trong bài không dự toán swap và không lấy swap làm phần RAM dự phòng.

Không lấy tổng RSS các tiến trình làm phép đo chính xác mọi khoản bộ nhớ của container: trang dùng chung có thể bị đếm nhiều lần, còn một số khoản được hạch toán khác chưa nằm trong tổng đó. Bảng dưới là mô hình dự toán chia khoản không chồng lặp do đề bài quy định, không phải phép cộng các số RSS thực đo.

### 5.2. Phiếu dự toán RAM hữu hạn

Đây là dữ kiện tổng hợp của cùng ứng dụng, không phải số đo thu từ một lần chạy tải:

| Khoản | Giá trị | Giả định |
| --- | ---: | --- |
| Trần RAM của ứng dụng | 256 MiB | ngân sách cứng đã chọn trong phiếu |
| Mức mềm ghi trong phiếu | 192 MiB | không dùng thay cho trần 256 MiB |
| Phần nền chung | 32 MiB | một lần cho ứng dụng |
| Phần tăng thêm mỗi worker | 54 MiB | đã gộp chi phí riêng của worker theo mô hình |
| Cache có giới hạn | 24 MiB | tổng cộng, không nhân theo worker trong fixture |
| Bộ đệm log bên trong ứng dụng | 4 MiB | khác bộ đệm runtime ngoài ứng dụng |
| Phần dành cho health check | 8 MiB | cùng phạm vi RAM ứng dụng |
| Khoản phụ khác | 16 MiB | các khoản còn lại theo mô hình |
| Dự phòng bắt buộc | 48 MiB | không phân bổ cho worker |

Dùng `1 MiB = 1 048 576 byte`. Các byte được nêu để tránh suy đoán cách một tùy chọn hiểu hậu tố đơn vị. Không chép các số trong bảng thành chuỗi cấu hình tùy ý.

Gọi `w` là số worker. Điều kiện thiết kế của fixture là:

```text
32 + 54w + 24 + 4 + 8 + 16 + 48 <= 256   (MiB)
54w <= 124
w <= 124 / 54 (xấp xỉ 2,2963)
```

Vì số worker là số nguyên dương, mô hình cho phép tối đa **2 worker**.

- Với 2 worker: nhu cầu dự toán chưa gồm dự phòng là `192 MiB`; cộng dự phòng `48 MiB` thành `240 MiB`, còn `16 MiB` chưa phân bổ.
- Với 3 worker: nhu cầu dự toán là `246 MiB`; cộng dự phòng thành `294 MiB`, vượt ngân sách `38 MiB`.
- Nếu chỉ so `246 < 256` rồi chọn 3 worker, bạn đã bỏ mất điều kiện dự phòng bắt buộc của đề.

`192 MiB` nhu cầu mô hình tình cờ bằng mức mềm trong phiếu. Điều đó không biến reservation thành bộ nhớ được cấp riêng hoặc một phép kiểm chứng nhu cầu. Một mô hình dự toán cũng không bảo đảm rằng mọi đường chạy thực tế đều có mức đỉnh như dự kiến.

Snapshot tĩnh bổ sung cho khoảng H3–H5:

```text
snapshot_id: M1
accounting_scope: application_container_memory
current_accounted_memory_mib: 176
historical_peak_in_fixture_mib: 188
hard_limit_mib: 256
oom_event_in_fixture: false
```

`256 − 176 = 80 MiB` là khoảng cách tại thời điểm chụp, không phải ngân sách tự do có thể cam kết vĩnh viễn. Snapshot không cho thấy một sự kiện OOM trong fixture và không giải thích được vì sao chỉ mục chưa sẵn sàng. Không được biến “chưa thấy OOM” thành kết luận “không thể có vấn đề bộ nhớ”.

### 5.3. Phiếu CPU: CPU time khác thời gian trôi qua

```text
snapshot_id: C1
cpu_limit_equivalent: 0.5 CPU
period_us: 100000
quota_us: 50000
observation_window_ms: 1000
application_cpu_time_excluding_health_check_ms: 320
health_check_cpu_allowance_ms: 8
health_check_wall_duration_ms: 80
```

Trong mô hình quota, `50000 / 100000 = 0,5 CPU`. Một cửa sổ 1000 ms có mức trần tương đương khoảng 500 ms CPU time khi xét theo các chu kỳ tương ứng. Số 320 ms chỉ thuộc ứng dụng, chưa gồm health check. Phiếu dự toán dành thêm một lần health check 8 ms CPU trong cửa sổ này, không cộng hai lần cùng một khoản:

```text
CPU đã dùng theo bản ghi:        320 ms
Phần dự toán health check:         8 ms
Tổng để đối chiếu:               328 ms
Ngân sách tương đương:           500 ms
Khoảng chưa phân bổ:             172 ms
```

`320 ms CPU / 1000 ms` tương đương 0,32 CPU, tức 64% của hạn mức 0,5 CPU. Khi cộng khoản health check dự toán, tỷ lệ là `328 / 500 = 65,6%`. Đây là hai phép so khác nhau; nói “CPU 32%” mà không ghi mẫu số dễ gây hiểu nhầm.

Giới hạn 0,5 CPU không dành riêng nửa lõi vật lý và không bảo đảm ứng dụng luôn có đúng lượng thời gian đó. Trần CPU cũng không làm thời gian chạy một thao tác bằng CPU time của nó: chờ I/O, chờ lịch, khóa và các worker khác đều có thể làm thời gian trôi qua dài hơn. Vì thế 8 ms CPU và 80 ms thời gian chạy health check không mâu thuẫn.

Không suy ra “không bị throttling” hoặc “độ trễ luôn đạt” từ số tổng hợp trong một giây. Việc phân bố công việc theo từng chu kỳ và cạnh tranh trên host chưa được cung cấp. C1 là bài toán ngân sách, không phải kết quả benchmark hoặc kiểm thử tải.

### 5.4. RAM cho runtime và dung lượng log là khoản riêng

Ngân sách phía host trong mô hình độc lập với RAM ứng dụng đã tính:

| Khoản hạch toán của host tổng hợp | MiB |
| --- | ---: |
| Tổng ngân sách RAM host | 1024 |
| Hệ điều hành và runtime, không gồm bộ đệm log riêng dưới đây | 320 |
| Công việc lành tính khác đã dành ngân sách | 128 |
| Trần RAM ứng dụng | 256 |
| Bộ đệm log phía runtime | 4 |
| Phần host còn chưa phân bổ | 316 |

Phép tính: `1024 − 320 − 128 − 256 − 4 = 316 MiB`. Dòng bộ đệm runtime 4 MiB ở đây không trùng với bộ đệm log 4 MiB **trong ứng dụng** ở bảng RAM. Đừng mặc định tất cả bộ đệm ngoài tiến trình đều được hạch toán vào cùng hard limit của ứng dụng.

Đối với đĩa log, phiếu học tập đặt mục tiêu ba phần lưu trữ, mỗi phần 8 MiB, tức **24 MiB danh định** và dành thêm **8 MiB** cho chi phí phụ, tổng dự toán **32 MiB**. Đây là mô hình ngân sách lưu trữ, không cam kết dung lượng vật lý chính xác của driver. Bộ đệm RAM 4 MiB không thay thế ngân sách đĩa 32 MiB và không phải thời gian lưu log.

Trong Docker, log rotation phải được xét theo driver và các tùy chọn được driver hỗ trợ, chẳng hạn `max-size` và `max-file` với `local`. Không đọc/sửa trực tiếp tệp nội bộ mà driver quản lý. Nguồn: [Docker: Local file logging driver](https://docs.docker.com/engine/logging/drivers/local/). Trong phạm vi bài này chỉ đọc phiếu, không thay đổi cấu hình daemon hay nơi lưu trữ.

## 6. Ghép bằng chứng mà không đoán quá dữ kiện

Một quy trình đọc hồ sơ tĩnh gọn và có thể kiểm tra lại:

1. **Xác định phạm vi:** fixture nào, khoảng thời gian nào, đơn vị nào, có đủ bản ghi không?
2. **Đọc vòng đời:** tiến trình chính, mã thoát nếu đã thoát, số lần restart.
3. **Đọc hợp đồng health:** điều kiện đạt, ngưỡng, giai đoạn khởi tạo, kết quả từng lần.
4. **Đối chiếu log:** mã sự kiện, mức độ, component, thời gian; không phán theo `stderr` riêng lẻ.
5. **Đối chiếu tài nguyên:** so đúng đại lượng với đúng giới hạn; phân biệt số đo, mức đỉnh và dự toán.
6. **Viết kết luận hai phần:** điều đã được chứng minh và điều còn thiếu bằng chứng.

Ví dụ kết luận tốt cho H5:

> Tại 100420 ms, tiến trình chính của `NOTEBOX-OFFLINE-01` vẫn chạy, chưa restart, nhưng health status đã thành `unhealthy` sau ba lần thất bại được tính liên tiếp. Log có sự kiện chỉ mục nội bộ chưa sẵn sàng, phù hợp với điều kiện health check. Snapshot M1 không ghi OOM và C1 không đủ để kết luận về throttling. Hồ sơ hiện chưa xác định nguyên nhân gốc.

Ví dụ kết luận quá mức:

> Có `ERROR` và health check thất bại, chắc chắn container hết RAM nên cần tăng giới hạn.

Kết luận thứ hai vừa nhầm tương quan thành nguyên nhân, vừa bỏ qua các ngân sách và bằng chứng đã có. Trong bài học ngoại tuyến, bước tiếp theo hợp lý là ghi rõ thông tin còn thiếu trong báo cáo, không tự tạo sự cố hay sinh thêm hoạt động để “xác nhận”.

## Sản phẩm mẫu: báo cáo ngoại tuyến cho NOTEBOX-OFFLINE-01

Nhóm sở hữu ứng dụng cần một bản bàn giao để người đọc biết H5 bất thường ở đâu, H6 phục hồi ra sao và phương án 2 worker có đạt dự toán không. Đầu vào là toàn bộ chuỗi H1–H6 ở mục 3, hai dòng log tại 1000 và 100000 ms ở mục 4, cùng các khoản ngân sách ở mục 5. Không dùng nguồn ngoài hay suy đoán nguyên nhân. Sản phẩm là một báo cáo JSON hoàn chỉnh, tách dữ kiện vòng đời, kết quả suy luận và ngân sách giấy.

Dưới đây là toàn bộ mã của ví dụ `offline_review.py` để đọc hiểu. Mã chỉ xử lý hằng số tổng hợp đã cho và xuất kết quả, không gọi mạng, không đọc hệ thống hay chạy container. Đầu ra bên dưới là **kết quả dự kiến**, không phải số đo từ lần thực thi.

```python
import json

CHECKS = [
    ("H1", 5000, 5100, 1),
    ("H2", 10100, 10180, 0),
    ("H3", 40180, 40260, 1),
    ("H4", 70260, 70340, 1),
    ("H5", 100340, 100420, 1),
    ("H6", 130420, 130500, 0),
]
LOGS = [(1000, "stderr", "INFO"), (100000, "stdout", "ERROR")]


def summarize_checks(records):
    if not 1 <= len(records) <= 8:
        raise ValueError("Fixture requires 1 to 8 records")
    status, failures = "starting", 0
    seen_success, previous_end = False, 0
    history = [["H0", status, failures]]
    for mark, begin_ms, end_ms, code in records:
        if not previous_end <= begin_ms <= end_ms <= 150000:
            raise ValueError("Invalid fixture timeline")
        if code not in (0, 1):
            raise ValueError("Unsupported health result")
        if code == 0:
            status, failures, seen_success = "healthy", 0, True
        elif seen_success or begin_ms >= 20000:
            failures += 1
            if failures >= 3:
                status = "unhealthy"
        history.append([mark, status, failures])
        previous_end = end_ms
    return history


workers = 2
fixed_ram_mib = 32 + 24 + 4 + 8 + 16
reserve_mib, hard_limit_mib = 48, 256
max_workers = (hard_limit_mib - fixed_ram_mib - reserve_mib) // 54
if not 1 <= workers <= max_workers:
    raise ValueError("Worker plan exceeds RAM budget with reserve")
ram_total_mib = fixed_ram_mib + 54 * workers + reserve_mib
cpu_total_ms = 320 + 8
cpu_capacity_ms = 1000 * 50000 // 100000
report = {
    "fixture_id": "NOTEBOX-OFFLINE-01",
    "health_history_columns": ["mark", "health", "counted_failures"],
    "health_history": summarize_checks(CHECKS),
    "lifecycle_from_fixture": {"main_process": "running", "restart_count": 0},
    "log_columns": ["elapsed_ms", "stream", "level"],
    "log_records": LOGS,
    "budget": {
        "workers": workers,
        "max_workers_by_ram_model": max_workers,
        "app_ram_with_reserve_mib": ram_total_mib,
        "app_ram_unallocated_mib": hard_limit_mib - ram_total_mib,
        "cpu_planned_ms": cpu_total_ms,
        "cpu_capacity_ms": cpu_capacity_ms,
        "cpu_unallocated_ms": cpu_capacity_ms - cpu_total_ms,
        "host_unallocated_mib": 1024 - 320 - 128 - 256 - 4,
        "log_disk_budget_mib": 3 * 8 + 8,
    },
    "root_cause": "not_established_by_fixture",
}
print(json.dumps(report, ensure_ascii=False, indent=2))
```

Nội dung JSON dự kiến dưới đây được viết gọn để đối chiếu; việc xuống dòng khác với `indent=2` không làm thay đổi dữ liệu:

```json
{
  "fixture_id": "NOTEBOX-OFFLINE-01",
  "health_history_columns": ["mark", "health", "counted_failures"],
  "health_history": [
    ["H0", "starting", 0], ["H1", "starting", 0],
    ["H2", "healthy", 0], ["H3", "healthy", 1],
    ["H4", "healthy", 2], ["H5", "unhealthy", 3],
    ["H6", "healthy", 0]
  ],
  "lifecycle_from_fixture": {"main_process": "running", "restart_count": 0},
  "log_columns": ["elapsed_ms", "stream", "level"],
  "log_records": [[1000, "stderr", "INFO"], [100000, "stdout", "ERROR"]],
  "budget": {
    "workers": 2,
    "max_workers_by_ram_model": 2,
    "app_ram_with_reserve_mib": 240,
    "app_ram_unallocated_mib": 16,
    "cpu_planned_ms": 328,
    "cpu_capacity_ms": 500,
    "cpu_unallocated_ms": 172,
    "host_unallocated_mib": 316,
    "log_disk_budget_mib": 32
  },
  "root_cause": "not_established_by_fixture"
}
```

**Phân tích thiết kế:**

1. Suy luận sức khỏe duyệt theo thứ tự bản ghi và lưu cả số lỗi: H4 vẫn `healthy` nhưng có hai lỗi gần nhất, tránh che mất tín hiệu chỉ vì nhãn chưa đổi.
2. `lifecycle_from_fixture` được chép từ dữ kiện độc lập, không sinh từ log hoặc health status; vì vậy H5 không bị diễn giải thành một lần thoát hay restart.
3. Cột `stream` và `level` được giữ riêng: dòng `INFO` trên `stderr` vẫn là `INFO`; báo cáo không tự nâng mức hoặc kết luận tiến trình chết.
4. Tính dự toán bằng các khoản không chồng lặp, giữ 48 MiB dự phòng và ghi đơn vị ngay trong tên trường. CPU, RAM host và đĩa không bị cộng lẫn vào RAM ứng dụng.

**Nhánh ngoại lệ và biên:** Mã dành riêng `2` hoặc chuỗi thời gian sai khiến ví dụ dừng bằng `ValueError`, không tự đoán đó là thành công hay thất bại. Giới hạn 8 bản ghi và 150000 ms chỉ dành cho fixture ngắn này, không phải chính sách giám sát thật. Nếu đổi riêng `workers` thành 3 trên giấy, điều kiện ngân sách bị từ chối vì tổng 294 MiB lớn hơn 256 MiB; không tăng trần tự động. Trường hợp cache 40 MiB với 2 worker đạt đúng 256 MiB theo mô hình nhưng không còn khoảng chưa phân bổ ngoài dự phòng. Không cần thực thi các biến thể này.

## Bài thực hành

### Đề bài

Các bài độc lập dưới đây dùng bộ bản ghi tĩnh do nhóm sở hữu; chỉ đọc và tính trên giấy. Không cần hoàn thành bài trước để giải bài sau.

**Bài 1 (A). Đọc health status — cơ bản**

Đầu vào: hợp đồng ở mục 3.1 (`start_period_ms=20000`, `retries=3`) và bảng H0–H6 đầy đủ. Đầu ra: bốn cặp trạng thái và hai nhận định có lý do cho các yêu cầu sau.

1. Ghi cặp `(vòng đời, sức khỏe)` tại H1, H4, H5, H6.
2. Một người nói: “Ba lỗi H1, H3, H4 đủ làm H4 unhealthy”. Họ sai ở đâu?
3. Nếu chỉ giữ snapshot H6, có thể khẳng định toàn khoảng H0–H6 đều khỏe không?

**Bài 2 (B). Đọc log — phân biệt bằng chứng**

Đầu vào: năm dòng JSON ở mục 4.2 cùng dữ kiện tiến trình luôn `running`. Đầu ra: trả lời bốn yêu cầu dưới đây, phân biệt sự kiện được ghi với khả năng tổng quát chưa được chứng minh.

1. Dòng ở 1000 ms có chứng minh ứng dụng lỗi vì nó nằm trên `stderr` không?
2. Có thể kết luận dòng `ERROR` đã làm tiến trình chính thoát không?
3. Nêu hai lý do tổng quát khiến lịch sử log nhìn thấy có thể không đầy đủ, không giả định chúng đã xảy ra trong fixture.
4. Nêu ít nhất ba loại dữ liệu không nên đưa vào log hoặc output health check.

**Bài 3 (C). Tính ngân sách — xử lý biên**

Đầu vào: bảng RAM, CPU và phạm vi hạch toán host ở mục 5; biến thể cache 40 MiB là phương án giấy độc lập. Đầu ra: bốn phép đối chiếu dưới đây, có đơn vị, mẫu số phần trăm và kết luận đạt/vượt điều kiện đã nêu.

1. Với mô hình RAM đã cho, 3 worker vượt điều kiện ngân sách bao nhiêu MiB?
2. Nếu cache của một phương án giấy khác tăng từ 24 lên 40 MiB, giữ mọi khoản khác và 2 worker, tổng gồm dự phòng là bao nhiêu? Có vượt 256 MiB không?
3. Trong C1, 320 ms CPU time tương ứng bao nhiêu phần trăm một CPU và bao nhiêu phần trăm hạn mức 0,5 CPU?
4. Có được tính 4 MiB bộ đệm runtime lần nữa vào công thức RAM ứng dụng không?

**Bài 4 (D). Viết nhận định ngắn — tổng hợp**

Đầu vào: H5 thất bại lần thứ ba được tính, H6 đạt, `main_process=running`, `restart_count=0`, log chỉ nêu `local_index_state` và snapshot M1/C1 ở mục 5. Đầu ra: một đoạn nhận định theo yêu cầu sau.

Viết 3–4 câu về H5 rồi H6. Phải nhắc đến ngưỡng lỗi, vòng đời, restart và một giới hạn của bằng chứng. Không đề xuất tăng tải, làm đầy bộ nhớ hay thực thi container để kiểm tra.

### Tự đối chiếu

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1 (A):** H1 `(running, starting)`; H4 `(running, healthy)`; H5 `(running, unhealthy)`; H6 `(running, healthy)`. H1 không được tính vì xảy ra trước lần đạt đầu tiên trong khoảng khởi tạo; H2 cũng đã ngắt chuỗi lỗi. Snapshot H6 không phản ánh toàn bộ lịch sử, trong đó H5 đã unhealthy.

**Bài 2 (B):** Hai câu đầu đều không. `stderr` không đồng nghĩa mức `ERROR`, còn mức `ERROR` không phải mã thoát tiến trình. Các khả năng tổng quát: log còn trong bộ đệm, bị xoay vòng, nơi xem không có bản sao phù hợp, hoặc chế độ giao log có thể bỏ bản ghi khi bộ đệm đầy. Đây chỉ là các khả năng, không phải sự kiện được khẳng định trong fixture. Dữ liệu cần tránh gồm mật khẩu, token, cookie, chuỗi kết nối và nội dung ghi chú riêng tư.

**Bài 3 (C):** (1) `294 − 256 = 38 MiB`. (2) Cache tăng 16 MiB, tổng gồm dự phòng thành `240 + 16 = 256 MiB`; đạt đúng trần theo mô hình và không còn phần chưa phân bổ ngoài dự phòng bắt buộc. (3) 32% của một CPU, 64% của hạn mức. (4) Không; phạm vi hạch toán của nó nằm phía host trong mô hình, tách khỏi bộ đệm ứng dụng 4 MiB.

**Bài 4 (D), ví dụ:** “H5 ghi nhận lỗi được tính liên tiếp thứ ba, nên sức khỏe thành unhealthy dù tiến trình chính vẫn running. H6 có một lần đạt và sức khỏe trở lại healthy. Số lần restart luôn bằng 0, nên bản ghi không cho thấy khởi động lại. Các sự kiện chỉ mục phù hợp với kết quả kiểm tra nhưng chưa đủ xác định nguyên nhân gốc.” Đoạn này tách điều kiện sức khỏe khỏi vòng đời và không suy diễn nguyên nhân từ tương quan log.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một điều kiện chỉ kiểm tra chỉ mục nội bộ không đủ xác nhận toàn bộ chức năng ứng dụng đúng?
2. Vì sao hợp đồng health nên chỉ đọc và có thời gian, bộ nhớ, output hữu hạn?
3. Điều gì xảy ra nếu CLI vừa xuất kết quả JSON vừa ghi log chẩn đoán vào `stdout`?
4. Bỏ bộ đệm Python bằng `-u` có bảo đảm mọi log đến nơi lưu không? Vì sao?
5. Nếu nhu cầu dự toán bằng memory reservation, có thể coi RAM đã được giữ riêng và bỏ hard limit không?
6. Vì sao CPU time thấp hơn thời gian trôi qua của một thao tác không mâu thuẫn và không chứng minh đạt mục tiêu độ trễ?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Vì kết quả chỉ kiểm chứng điều kiện được định nghĩa. Chỉ mục sẵn sàng không bao phủ đăng nhập, nghiệp vụ hay đường xử lý khác; cần ghi rõ phạm vi thay vì khẳng định toàn ứng dụng đúng.
2. Để việc quan sát không thay đổi dữ liệu hoặc tiêu thụ tài nguyên thiếu kiểm soát. Output ngắn theo mã lý do còn giúp tránh lộ dữ liệu nhạy cảm; thất bại của phép kiểm tra vẫn phải được diễn giải theo hợp đồng.
3. Bộ đọc phía sau có thể gặp dữ liệu không còn là tài liệu JSON hợp lệ theo hợp đồng CLI. Giữ kết quả trên `stdout`, chuyển chẩn đoán sang `stderr` để hai đối tượng sử dụng không bị trộn lẫn.
4. Không; `-u` chỉ thay đổi bộ đệm luồng chuẩn phía Python. Đường thu thập và nơi lưu còn có bộ đệm, xoay vòng hoặc chính sách bỏ bản ghi, nên không thể suy ra giao log chắc chắn.
5. Không; reservation là mức mềm, không phải phần RAM riêng hay trần. Nhu cầu là mô hình ước tính, còn hard limit là giới hạn áp dụng; ba đại lượng có vai trò khác nhau dù có lúc bằng số.
6. Thời gian trôi qua gồm cả chờ I/O, lịch thực thi hoặc khóa, trong khi CPU time chỉ tính thời gian thực sự dùng CPU. Số CPU tổng hợp không mô tả phân bố theo chu kỳ hay mọi khoảng chờ, nên không đủ chứng minh độ trễ.

</details>

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| `running` tức sẵn sàng phục vụ | Chỉ đọc vòng đời, bỏ qua bước khởi tạo và điều kiện health | Đọc cả hợp đồng và kết quả health; ghi cặp vòng đời/sức khỏe như `(running, starting)` thay cho một nhãn duy nhất |
| `healthy` tức toàn bộ chức năng đúng | Phép kiểm tra chỉ bao phủ điều kiện hẹp, dễ bỏ sót chức năng ngoài phạm vi | Viết rõ “chỉ mục nội bộ sẵn sàng theo hợp đồng”, không viết “mọi chức năng đều đúng” |
| Lỗi bất kỳ trong start period luôn bị bỏ qua | Bỏ qua lần đạt sớm nên đếm thiếu lỗi sau đó | Theo dõi cờ đã từng đạt; trong biến thể mục 3.4, tính cả lỗi ở 11000 và 16000 ms |
| `unhealthy` tự kéo theo restart | Đánh đồng chuyển trạng thái sức khỏe với việc tiến trình dừng/thoát | Kiểm tra riêng vòng đời và chính sách; H5 vẫn ghi `running`, số restart bằng 0, không tự suy ra restart |
| Mọi dòng `stderr` đều nghiêm trọng | Dùng tên luồng thay mức độ logger, tạo kết luận lỗi giả | Đọc `level`, sự kiện và cấu hình logger; giữ dòng 1000 ms là `INFO` dù ở `stderr` |
| Không thấy log nghĩa là không có sự kiện | Bỏ qua bộ đệm, phạm vi lịch sử và chính sách lưu, dễ phủ nhận sự kiện chưa nhìn thấy | Ghi rõ phạm vi và tính đầy đủ của lịch sử; nếu thiếu thông tin thì kết luận “chưa có bằng chứng”, không khẳng định sự kiện không xảy ra |
| Đặt trần RAM là đủ kiểm soát nhu cầu | Worker, cache, bộ đệm vẫn có thể làm nhu cầu vượt dự toán | Tính đủ các khoản và dự phòng; chọn tối đa 2 worker theo mô hình thay vì 3 worker bỏ quên 48 MiB dự phòng |
| Reservation là lượng RAM được giữ riêng | Nhầm mức mềm với hard limit, dự toán dựa trên bảo đảm không tồn tại | Gắn nhãn riêng `192 MiB mức mềm` và `256 MiB trần`; không dùng reservation thay cho hard limit |
| CPU quota là CPU được bảo đảm riêng | Nhầm trần CPU với năng lực luôn có sẵn và bảo đảm độ trễ | Ghi “tối đa tương đương 0,5 CPU theo quota”; tách 8 ms CPU của health check khỏi 80 ms thời gian trôi qua |
| Một ảnh chụp tốt chứng minh mọi thời điểm tốt | Đánh đồng số đo tức thời, mức đỉnh và mô hình; có thể bỏ mất giai đoạn bất thường | Ghi thời điểm/phạm vi từng số: M1 là snapshot, mức đỉnh có lịch sử riêng, còn 240 MiB là dự toán gồm dự phòng; không lấy H6 phủ nhận H5 |

## Checklist nghiệm thu

- [ ] Ghi đúng fixture thuộc nhóm sở hữu và chỉ dùng các bản ghi tĩnh, không đưa đích mạng hay yêu cầu thực thi container vào thực hành.
- [ ] Tách `main_process`, `restart_count` và health status thành các dữ kiện riêng, không suy ra restart từ `unhealthy`.
- [ ] Nêu điều kiện đạt và phạm vi không được kiểm tra; không diễn giải `healthy` thành mọi chức năng đều đúng.
- [ ] Đối chiếu chuỗi H theo thứ tự, bỏ tính H1 đúng quy tắc và nhận diện H5 là lần lỗi được tính thứ ba.
- [ ] Ghi H6 phục hồi sau một lần đạt, đồng thời giữ lịch sử bất thường H5 trong báo cáo.
- [ ] Phân biệt `stream` với `level`; không suy ra mã thoát tiến trình từ `stderr` hoặc một dòng `ERROR`.
- [ ] Giới hạn mỗi dòng log theo byte UTF-8, giữ JSON hợp lệ và loại thông tin nhạy cảm khỏi log/output health.
- [ ] Tính RAM với worker, cache, bộ đệm, phần health và 48 MiB dự phòng; phân biệt mức mềm, trần và số đo.
- [ ] Đối chiếu CPU theo đúng cửa sổ và mẫu số; không dùng quota hoặc CPU trung bình làm bảo đảm độ trễ.
- [ ] Tách bộ đệm RAM ứng dụng, bộ đệm runtime của host và 32 MiB dự toán đĩa log, không tính hai lần cùng một khoản.
- [ ] Kết luận chia rõ điều được chứng minh và điều chưa xác định; không khẳng định OOM/throttling chỉ từ log hoặc snapshot tổng hợp.

## Tổng kết

Một hồ sơ vận hành có ích cần trả lời riêng: tiến trình có chạy không, điều kiện sức khỏe có đạt không, log nói gì và nhu cầu có nằm trong ngân sách không. Với `NOTEBOX-OFFLINE-01`, chuỗi H cho thấy khởi tạo, ba lỗi liên tiếp rồi phục hồi không restart; log hỗ trợ diễn giải chỉ mục nội bộ; dự toán cho phép 2 worker trong trần 256 MiB với phần dự phòng đã nêu.

Kỹ năng quan trọng không phải tìm một nhãn “xanh”, mà là đọc đúng hợp đồng, đơn vị, thời điểm và phạm vi bằng chứng trước khi đưa ra kết luận.

## Tài liệu tham khảo

- [Dockerfile reference: HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck)  
  Tra quy tắc mã kết quả, `start-period`, nhịp kiểm tra và ngưỡng lỗi; dùng cùng mốc phiên bản đã nêu khi đọc fixture.
- [Docker Engine: Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/)  
  Tra restart policy và điều kiện container dừng/thoát, tránh suy ra restart từ health status.
- [Docker Engine: Logs and metrics](https://docs.docker.com/engine/logging/)  
  Tra đường thu thập đầu ra chuẩn và vai trò logging driver khi xem log container.
- [Docker Engine: Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)  
  Tra hard/soft memory limits, CPU quota và CPU shares; phân biệt giới hạn áp dụng với dự toán ứng dụng.
- [Docker Engine: Local file logging driver](https://docs.docker.com/engine/logging/drivers/local/)  
  Tra xoay vòng và tùy chọn lưu log theo driver; không sửa trực tiếp tệp nội bộ do driver quản lý.
- [Python 3.12: StreamHandler](https://docs.python.org/3.12/library/logging.handlers.html#streamhandler)  
  Tra luồng mặc định của handler và cách chỉ định stream, đối chiếu với lựa chọn `stdout` trong ví dụ Python.
