# Định nghĩa lệnh khởi động và chuyển tiếp signal tới tiến trình ứng dụng

> **Trọng tâm bài học:** Đọc cấu hình khởi động để xác định executable, đối số và đường đi của yêu cầu dừng tới worker Python ngoại tuyến. **Nguyên tắc cốt lõi:** Khởi động trực tiếp hoặc bàn giao bằng `exec`, rồi để ứng dụng hoàn tất phần việc đã nhận và dọn dẹp trong một ngân sách hữu hạn; nhận được signal không đồng nghĩa đã dừng êm.

## Mục tiêu học tập

- Phân biệt thời điểm áp dụng của `RUN`, `CMD` và `ENTRYPOINT`.
- Viết mảng executable và đối số hiệu lực khi thay toàn bộ bộ đối số mặc định.
- Chỉ ra lớp shell có thể ngăn ứng dụng quan sát yêu cầu dừng trên sơ đồ vòng đời.
- Chọn cách dùng `exec` để bàn giao một script khởi động cho ứng dụng duy nhất.
- Đối chiếu handler, ranh giới nhận việc và dọn dẹp để giải thích điều kiện dừng êm.
- Tính thời gian từ yêu cầu dừng đến khi thoát và phần dự phòng bằng timeline tĩnh.

## 1. Hợp đồng khởi động cần trả lời những gì?

Một image Python có đủ mã nguồn và phụ thuộc vẫn có thể vận hành sai nếu lệnh khởi động tạo thêm một lớp shell không cần thiết. Ứng dụng xử lý hết công việc khi chạy trực tiếp nhưng không kịp kết thúc công việc đang làm khi container được yêu cầu dừng. Vì vậy, hợp đồng phát hành phải mô tả cả **ứng dụng nào được khởi động** lẫn **ứng dụng đó kết thúc như thế nào**.

Bài này thuộc phần Container hóa của nội dung xây dựng và phát hành ứng dụng Python. Ta dùng một worker/CLI ngoại tuyến do người học sở hữu: nó tính tổng từ dữ liệu cố định trong bộ nhớ, không có mạng, cơ sở dữ liệu, hàng đợi thật hay tiến trình con. Các cấu hình và đoạn mã dưới đây chỉ để đọc và phân tích. Không có bước build image, chạy container, gửi signal, tìm PID, tác động tới ứng dụng khác hay công bố image. Các mốc thời gian là dữ kiện mô hình, không phải kết quả đo.

Phạm vi kỹ thuật là container **Linux**, không chia sẻ PID namespace với máy chủ, một tiến trình ứng dụng, và **CPython 3.13**. Không suy rộng cách xử lý signal này sang Windows container. Kiến thức về đóng gói phụ thuộc, image nền và quyền truy cập được giả định đã có; bài tập trung vào điểm vào và vòng đời ứng dụng.

Với fixture của bài, hợp đồng được chốt trước:

| Thành phần | Quyết định của fixture |
| --- | --- |
| Đầu vào | Ba phép tính nhỏ, chỉ trong bộ nhớ |
| Vòng đời | Chạy ở foreground; hết việc thì tự thoát |
| Yêu cầu dừng | Chấp nhận `SIGTERM` hoặc `SIGINT` |
| Công việc đang làm | Hoàn tất phép tính đã nhận |
| Công việc chưa nhận | Không nhận thêm sau khi vòng lặp quan sát cờ dừng |
| Dọn dẹp | Ghi thông báo kết thúc trong luồng điều khiển bình thường |
| Kết quả | Mã thoát 0 cho hết việc hoặc dừng hợp tác thành công |
| Ngoài phạm vi | Không tự khởi động lại, không tạo tiến trình nền, không sửa dữ liệu bên ngoài |

Đây là chính sách của ví dụ, không phải quy tắc bắt buộc cho mọi worker. Một tác vụ dài có thể cần hủy hợp tác thay vì hoàn tất; một CLI yêu cầu người dùng chạy lại có thể chọn mã thoát khác. Cần ghi rõ lựa chọn thay vì để hành vi mặc định quyết định ngẫu nhiên.

## 2. Phân biệt công việc tạo image và lệnh khởi động

`RUN` thực hiện công việc trong lúc tạo image; `CMD` mô tả lệnh mặc định khi container khởi động. Vì vậy, đặt worker dài hạn trong `RUN` không định nghĩa vòng đời của container. `WORKDIR` và `COPY` chuẩn bị vị trí mã nguồn, còn lệnh khởi động sử dụng mã đó. Xem [Docker Learn: Dockerfile](https://docs.docker.com/learn/content/write-your-first-dockerfile/).

Hai kiểu hợp đồng thường gặp:

- **Một CLI có thể thay toàn bộ lệnh:** chỉ đặt một `CMD` dạng exec chứa executable và đối số. Người dùng image có thể thay toàn bộ mặc định này.
- **Một image đóng vai trò một ứng dụng:** dùng `ENTRYPOINT` dạng exec cho phần ổn định, `CMD` dạng exec cho bộ đối số mặc định. Phần đối số thay thế sẽ thay toàn bộ `CMD`, không cộng thêm vào nó. Quy tắc kết hợp được mô tả tại [Dockerfile: CMD và ENTRYPOINT](https://docs.docker.com/reference/dockerfile/#understand-how-cmd-and-entrypoint-interact).

Ví dụ cấu hình chỉ để suy luận:

```dockerfile
ENTRYPOINT ["python", "-u", "/app/worker.py"]
CMD ["--label", "bao cao thu", "--jobs", "3"]
```

Mảng lệnh hiệu lực mặc định:

```text
["python", "-u", "/app/worker.py", "--label", "bao cao thu", "--jobs", "3"]
```

Nếu phần đối số thay thế được cho sẵn là `["--jobs", "1"]`, mảng mới là:

```text
["python", "-u", "/app/worker.py", "--jobs", "1"]
```

Nhãn `--label` từ `CMD` không còn trong mảng mới. Mã Python ở phần sau có giá trị mặc định riêng cho trường hợp này. Việc thay `ENTRYPOINT` lại là thay executable mặc định, một quyết định khác với thay đối số. Trong bài chỉ phân tích các mảng đã cho, không thực hiện thay đổi trên container nào.

Không đặt ba `CMD` để diễn tả ba bước liên tiếp. Các công việc chuẩn bị có quan hệ phụ thuộc cần được thiết kế thành một trình tự khởi động rõ ràng; không dựa vào việc xếp nhiều chỉ thị lệnh mặc định.

## 3. Exec form giữ cấu trúc đối số và tránh shell trung gian

### 3.1. Dạng exec và dạng shell

Dạng exec là mảng JSON dùng dấu nháy kép. Mỗi phần tử là một đối số riêng; Docker không tự thêm shell. Vì vậy, `$HOME` không tự mở rộng thành đường dẫn trong mảng này. Xem [Dockerfile: shell và exec form](https://docs.docker.com/reference/dockerfile/#shell-and-exec-form).

Đối chiếu hai khai báo dành cho fixture:

```dockerfile
# Khai báo cần xem xét lại về vòng đời:
ENTRYPOINT python -u /app/worker.py
```

```dockerfile
# Khai báo phù hợp với một ứng dụng duy nhất:
ENTRYPOINT ["python", "-u", "/app/worker.py"]
```

Sơ đồ khái niệm, không phải danh sách tiến trình thu từ máy thật:

```text
Có shell trung gian:    runtime -> shell -> Python
Một tiến trình trực tiếp: runtime -> Python
```

Theo [Docker: JSONArgsRecommended](https://docs.docker.com/reference/build-checks/json-args-recommended/), shell form có thể khiến ứng dụng nằm dưới shell không chuyển tiếp signal. Dạng exec tránh lớp cha đó. Với giả định không có init trung gian của bài, Python là PID 1 trong PID namespace của container. PID 1 này không có nghĩa Python có PID 1 trên máy chủ.

Đừng chỉ kiểm tra dấu ngoặc vuông. Khai báo `ENTRYPOINT ["sh", "-c", "python -u /app/worker.py"]` vẫn chủ động mở một shell. Câu hỏi cần hỏi là: **executable nào thực sự sống lâu nhất, và ai nhận yêu cầu dừng?**

### 3.2. Các lỗi về đối số có thể thấy ngay trên giấy

| Mảng cấu hình | Phân tích tĩnh |
| --- | --- |
| `["python", "-u", "/app/worker.py"]` | Executable và hai đối số được tách rõ |
| `["python -u /app/worker.py"]` | Một tên executable chứa cả khoảng trắng, không phải ba phần tử |
| `["python", "/app/worker.py", "--label", "bao cao thu"]` | Giá trị nhãn là một đối số có khoảng trắng |
| `["python", "/app/worker.py", "--jobs", "$JOB_COUNT"]` | Chuỗi `$JOB_COUNT` được giữ nguyên; parser của fixture không coi đó là số hợp lệ |

Không sửa lỗi biến môi trường bằng cách ghép tùy ý giá trị cấu hình thành chuỗi shell. Với ứng dụng thực tế, có thể đọc và kiểm tra biến trong Python hoặc chuyển thành đối số theo một hợp đồng rõ ràng. Fixture này chỉ nhận đối số cố định, không cần shell để tính toán cấu hình.

Cờ `-u` là lựa chọn của CPython để bỏ buffering cho stdout và stderr. Nó giúp quan sát thông báo trong ví dụ, nhưng không định tuyến signal và không làm ứng dụng tự biết dừng. Xem [CPython 3.13: tùy chọn `-u`](https://docs.python.org/3.13/using/cmdline.html#cmdoption-u).

## 4. Nếu phải có script khởi động, kết thúc bằng `exec`

Một số ứng dụng cần kiểm tra cấu hình ngắn trước khi bàn giao cho Python. Script sau chỉ kiểm tra sự tồn tại của file fixture rồi thay chính nó bằng executable đã nhận. Đây là nội dung tham chiếu, không phải bước yêu cầu thực thi:

```sh
#!/bin/sh
set -eu

if [ ! -r /app/worker.py ]; then
    printf '%s\n' 'startup_error: missing worker fixture' >&2
    exit 2
fi

exec "$@"
```

Cặp chỉ thị tương ứng, thay cho cặp `ENTRYPOINT`/`CMD` trực tiếp ở phần trước:

```dockerfile
ENTRYPOINT ["/bin/sh", "/app/entrypoint.sh"]
CMD ["python", "-u", "/app/worker.py", "--jobs", "3"]
```

Script được giả định có tại `/app/entrypoint.sh`; ta gọi qua `/bin/sh` nên ví dụ không phụ thuộc bit executable của file. `"$@"` bảo toàn từng đối số. Dòng cuối không tạo một worker chạy nền, không giữ shell chờ bên ngoài, không tìm hay gửi signal tới PID nào. Nó bàn giao vai trò tiến trình chính cho ứng dụng. Mẫu script kết thúc bằng `exec` được Docker trình bày tại [Dockerfile: exec form ENTRYPOINT](https://docs.docker.com/reference/dockerfile/#exec-form-entrypoint-example).

So sánh hai cấu trúc về ý nghĩa, không thực thi:

```text
Không bàn giao: shell còn sống -> Python là tiến trình con
Có exec:       shell được thay -> Python giữ vai trò tiến trình đó
```

Có hai hệ quả thiết kế:

1. Không đặt công việc dọn dẹp của shell sau `exec` với kỳ vọng nó sẽ chạy lúc Python thoát. Việc dọn dẹp của ứng dụng phải nằm trong ứng dụng.
2. Giai đoạn chuẩn bị trước `exec` chưa phải vòng xử lý signal của Python. Giữ giai đoạn đó ngắn, hữu hạn và không có tác vụ nền. Một script kiểm tra file không phải bộ giám sát nhiều tiến trình.

Với fixture không cần chuẩn bị, chọn cách khởi động Python trực tiếp sẽ dễ hiểu hơn script. Không thêm script chỉ để có một nơi chứa lệnh.

## 5. Đường đi của signal và cửa sổ dừng êm

Có hai vấn đề độc lập:

- **Định tuyến:** yêu cầu dừng có đến đúng tiến trình ứng dụng không?
- **Chính sách:** ứng dụng làm gì sau khi nhận yêu cầu?

Exec form giải quyết cấu trúc khởi động; nó không viết thay logic đóng ứng dụng. Trong mô hình dừng của Docker, tiến trình chính nhận signal dừng, mặc định là `SIGTERM` nếu không có cấu hình khác. Nếu quá thời gian chờ mà chưa thoát, runtime cưỡng bức kết thúc bằng `SIGKILL`. Xem [Docker: container stop](https://docs.docker.com/reference/cli/docker/container/stop/).

```text
Yêu cầu dừng hợp lệ
        |
        v
Tiến trình chính nhận SIGTERM
        |
        v
Python ghi nhận cờ dừng
        |
        v
Hoàn tất việc đã nhận -> dọn dẹp -> trả mã thoát
        |
        +--- phải hoàn thành trước hạn dừng
```

Không thể cài handler cho `SIGKILL`; `finally` cũng không phải cơ chế chống lại cưỡng bức kết thúc. Vì vậy, dừng êm chỉ là một cửa sổ để ứng dụng hợp tác, không phải bảo đảm trong mọi tình huống. Khả năng không bắt được `SIGKILL` được nêu tại [CPython 3.13: signal](https://docs.python.org/3.13/library/signal.html#signal.SIGKILL).

Sơ đồ sau bổ sung đường chạy bình thường và nhánh dừng hợp tác cho chính fixture, không mô tả thao tác với tiến trình thật. Nhánh lặp chỉ tồn tại khi còn việc trong giới hạn tối đa ba việc:

```mermaid
flowchart TD
    A["Khởi động Python trực tiếp"] --> B["Đăng ký handler trong main thread"]
    B --> C["Nhận một việc trong bộ nhớ"]
    C --> D["Hoàn tất việc đã nhận"]
    S["SIGTERM được cho trong timeline"] --> H["Handler ghi cờ dừng"]
    H --> D
    D --> E{"Đã ghi nhận cờ dừng?"}
    E -->|Có| F["Ngừng nhận việc mới"]
    E -->|Chưa| Q{"Còn việc?"}
    Q -->|Có| C
    Q -->|Không| F
    F --> G["Dọn dẹp rồi trả mã thoát 0"]
```

Ví dụ chỉ thị mô tả signal dừng:

```dockerfile
STOPSIGNAL SIGTERM
```

Chỉ thị trên không đặt thời gian chờ, không chuyển tiếp signal qua shell và không cài handler Python. Với bài tập, ngân sách dừng được cho riêng là **5 giây**, không lấy từ mặc định của môi trường. Khi áp dụng cho dự án khác, cần đọc cả cấu hình runtime thực tế thay vì chỉ đọc Dockerfile.

Ta dùng công thức thiết kế, không phải định luật bảo đảm thời gian chạy:

```text
thời gian nhận biết yêu cầu
+ thời gian hoàn tất phần việc đã nhận
+ thời gian dọn dẹp
+ dự phòng
< ngân sách dừng bên ngoài
```

Nếu một lần gọi ngoài có thể chặn vô hạn thì không thể chứng minh bất đẳng thức chỉ bằng cách tăng timeout bên ngoài. Cần trước hết làm hữu hạn những đoạn chờ trong chính thiết kế ứng dụng. Fixture cố ý không có lời gọi ngoài để tách vấn đề vòng đời khỏi vấn đề mạng hoặc dữ liệu.

## 6. Sản phẩm mẫu: worker Python hoàn tất việc đã nhận

**Kịch bản đầu-cuối:** Một CLI ngoại tuyến được cung cấp CPython 3.13, nhận `--label "bao cao thu" --jobs 3`, tính ba tổng độc lập trong bộ nhớ rồi thoát. Sản phẩm là toàn bộ file `worker.py` bên dưới, kết hợp hợp đồng khởi động ở phần 7 và đầu ra kỳ vọng ở phần 8. Trong nhánh dừng mẫu, `SIGTERM` được ghi nhận giữa việc 1 tại mốc mô hình 0,40 giây; đầu ra phải có kết quả việc 1 là `1998000`, hai việc chưa nhận, thông báo dọn dẹp và mã thoát 0. Không có signal thì hoàn tất cả ba việc và báo `finished reason=queue_empty`. Đây là sản phẩm tham chiếu để đọc trọn vòng đời, không phải yêu cầu chạy mã hay tạo image.

CPython thực thi handler Python trong main thread của main interpreter; cũng chỉ main thread đó được đăng ký handler. Handler có thể chạy trễ khi đang có một phép tính C dài. Không dùng khóa đồng bộ trong handler vì có nguy cơ deadlock. Xem [CPython 3.13: thực thi handler và thread](https://docs.python.org/3.13/library/signal.html#execution-of-python-signal-handlers).

Vì fixture đơn luồng, handler chỉ lưu signal đầu tiên vào một biến. Mọi log và dọn dẹp diễn ra ở luồng điều khiển bình thường. Không dùng signal như một cách liên lạc giữa các thread.

```python
# worker.py -- fixture ngoai tuyen, chi dung de doc va phan tich
import argparse
import signal
import time

stop_signal: int | None = None


def request_stop(signum: int, _frame) -> None:
    global stop_signal
    if stop_signal is None:
        stop_signal = signum


def do_one_job(index: int, label: str) -> None:
    print(f"job_started index={index} label={label!r}", flush=True)
    result = 0
    for _ in range(4):
        result += sum(range(1000))
        time.sleep(0.25)
    print(f"job_completed index={index} result={result}", flush=True)


def main() -> int:
    # Dang ky trong main thread, truoc khi nhan cong viec.
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    parser = argparse.ArgumentParser()
    parser.add_argument("--label", default="demo")
    parser.add_argument("--jobs", type=int, choices=(1, 2, 3), default=3)
    args = parser.parse_args()
    completed = 0

    try:
        if stop_signal is None:
            print("ready", flush=True)
        for index in range(1, args.jobs + 1):
            # Day la diem quyet dinh nhan mot cong viec moi.
            if stop_signal is not None:
                break
            do_one_job(index, args.label)
            completed += 1

        if stop_signal is not None:
            name = signal.Signals(stop_signal).name
            pending = args.jobs - completed
            print(f"drained signal={name} pending={pending}", flush=True)
            print("stopped reason=signal", flush=True)
        else:
            print("finished reason=queue_empty", flush=True)
    finally:
        # Fixture khong co ket noi hay file can dong.
        print(f"cleanup completed={completed}", flush=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### Đọc đúng chính sách của mã

- Worker hữu hạn, tối đa ba việc. Không có vòng lặp giữ container sống sau khi hết việc.
- Một việc gồm bốn phần nhỏ. `stop_signal` không được kiểm tra trong `do_one_job`, vì chính sách là hoàn tất việc đã nhận, không hủy giữa chừng.
- Giá trị của một việc là `4 × (0 + 1 + ... + 999) = 1.998.000`. Signal không thay đổi phép tính của việc đang làm.
- Signal lặp lại chỉ giữ yêu cầu đầu tiên. Không khởi động thêm một lần dọn dẹp từ handler.
- `pending` chỉ là số việc chưa xử lý trong bộ nhớ. Không có cơ chế xác nhận hàng đợi, lưu bền hoặc bảo đảm giao nhận dữ liệu nào được ngầm cung cấp.
- Không bắt mọi ngoại lệ rồi trả 0. Lỗi ngoài dự kiến vẫn đi ra ngoài; `finally` chỉ ghi thông báo dọn dẹp trong các đường thoát Python thông thường.
- `stopped reason=signal` có nghĩa vòng nhận việc đã dừng, chưa có nghĩa toàn bộ tiến trình đã thoát. Thông báo `cleanup` vẫn còn ở sau nó.

**Giới hạn của ví dụ:** cờ được kiểm tra tại ranh giới nhận việc, không phải một giao dịch nguyên tử với hệ thống bên ngoài. Signal có thể đến ngay sau phép kiểm tra cờ, khi công việc kế tiếp đã được coi là được nhận nhưng chưa in `job_started`. Khi đó việc ấy vẫn được hoàn tất. Trong các timeline dưới đây, ta cố định signal đến giữa việc số 1 để không lẫn cửa sổ biên này với lỗi chuyển tiếp.

**Nhánh ngoại lệ cấu hình:** Nếu đầu vào cho sẵn là `--jobs 4`, `argparse` từ chối vì chỉ chấp nhận 1, 2 hoặc 3. Theo luồng mã, chương trình kết thúc do lỗi đối số với mã 2 trước khi nhận việc; không suy ra có `cleanup completed=0` vì `parse_args()` nằm trước khối `try/finally`. Giới hạn này giúp phân biệt lỗi cấu hình với dừng hợp tác thành công, thay vì che cả hai bằng mã 0.

Bốn lần `sleep(0.25)` không bảo đảm thời gian tường đúng một giây. Tài liệu [CPython 3.13: `time.sleep`](https://docs.python.org/3.13/library/time.html#time.sleep) cho biết thời gian tạm dừng có thể dài hơn do lập lịch; khi handler không phát sinh ngoại lệ, thời gian ngủ bị signal gián đoạn có thể tiếp tục với phần thời gian còn lại. Con số một giây trong bài tập là giả định đơn giản hóa, không phải cam kết của mã.

## 7. Cấu hình khởi động gắn với fixture

Đây là **phần cuối Dockerfile mang tính minh họa**, không phải Dockerfile hoàn chỉnh để build. Giả định phần nền đã cung cấp CPython 3.13 với executable `python` trong `PATH`; `worker.py` là fixture ở trên, không có phụ thuộc ngoài thư viện chuẩn.

```dockerfile
WORKDIR /app
COPY worker.py /app/worker.py
STOPSIGNAL SIGTERM
ENTRYPOINT ["python", "-u", "/app/worker.py"]
CMD ["--label", "bao cao thu", "--jobs", "3"]
```

Lựa chọn thiết kế của đoạn này:

1. Khởi động trực tiếp một worker ở foreground, không có shell và không có tiến trình con.
2. Đường dẫn script tuyệt đối giúp mảng lệnh dễ kiểm tra; `WORKDIR` vẫn được ghi rõ cho bối cảnh ứng dụng.
3. Tham số hữu hạn được Python kiểm tra. Nếu có đối số không hợp lệ, ứng dụng báo lỗi cấu hình, không tự chuyển sang chế độ khác.
4. Không cần cài gói hay kích hoạt virtualenv trong mỗi lần khởi động. Interpreter và phụ thuộc phải là phần đã được chuẩn bị của image nền cho fixture.
5. Hết ba việc là kết thúc hợp lệ. Một container của CLI hữu hạn không cần được giữ sống như một dịch vụ web.

Không ghép thêm một dịch vụ khác vào lệnh để xử lý chuyện dừng. Nếu ứng dụng thực sự tạo tiến trình con, cần thiết kế trách nhiệm chờ và thu hồi chúng riêng. Docker có tùy chọn init nhỏ để hỗ trợ thu hồi tiến trình con, nhưng nó không thay thế chính sách dọn dẹp nghiệp vụ của ứng dụng. Xem [Docker: quản lý nhiều tiến trình trong container](https://docs.docker.com/engine/containers/multi-service_container/). Fixture bài này không cần init trung gian vì không tạo tiến trình con.

## 8. Đối chiếu bằng timeline tĩnh

Không thực thi fixture để làm phần này. Tất cả thời điểm là số liệu đề bài, lấy mốc `t = 0` khi việc số 1 được nhận. Không tính chi phí khởi động Python trước mốc đó.

### Trường hợp A: đường signal đúng, hoàn tất việc đang làm

Giả định:

- Mỗi việc mất đúng 1,00 giây trong mô hình.
- Signal `SIGTERM` đến và được handler ghi nhận tại `t = 0,40` giây.
- Dọn dẹp sau khi kết thúc việc mất 0,10 giây.
- Ngân sách dừng 5,00 giây được tính từ lúc yêu cầu dừng đến.
- Không có signal ở cửa sổ biên giữa kiểm tra cờ và nhận việc.

| Thời điểm | Sự kiện mô hình | Số việc hoàn tất |
| --- | --- | --- |
| 0,00 s | Nhận việc 1, trạng thái RUNNING | 0 |
| 0,40 s | Handler ghi cờ dừng; việc 1 tiếp tục | 0 |
| 1,00 s | Việc 1 hoàn tất; ranh giới vòng lặp từ chối việc 2 | 1 |
| 1,00 s | Ghi `drained`, `pending=2`, rồi `stopped` | 1 |
| 1,10 s | Dọn dẹp xong, trả 0 | 1 |
| 5,40 s | Hạn dừng bên ngoài; ứng dụng đã thoát từ trước | 1 |

Thời gian từ yêu cầu đến khi thoát là `1,10 - 0,40 = 0,70` giây. Phần dư theo dữ kiện đề là `5,00 - 0,70 = 4,30` giây. Không được tính `5,00 - 1,10`: ngân sách bắt đầu khi có yêu cầu dừng, không bắt đầu khi nhận việc.

Chuỗi log kỳ vọng về thứ tự, không phải log thu từ thực thi:

```text
ready
job_started index=1 label='bao cao thu'
job_completed index=1 result=1998000
drained signal=SIGTERM pending=2
stopped reason=signal
cleanup completed=1
```

Không có dòng log từ handler tại `t = 0,40`, bởi handler cố ý không in gì. Không thấy dòng `received signal` không đủ để kết luận signal không đến. Mô hình phải đối chiếu cờ dừng, việc nào được nhận và kết quả cuối cùng.

### Trường hợp B: ứng dụng không quan sát được yêu cầu

Cho sẵn một cấu trúc shell không chuyển tiếp và một worker biến thể có việc số 1 dài hơn toàn bộ ngân sách 5 giây. Yêu cầu dừng chỉ đến shell; Python chưa ghi nhận cờ. Không thể suy ra dừng êm chỉ vì Python có hàm `request_stop`. Trong mô hình hết hạn và bị cưỡng bức kết thúc, không được kỳ vọng `job_completed` hay `cleanup` sẽ xuất hiện.

Không dùng việc container biến mất ở cuối timeline làm tiêu chí duy nhất. Kết quả đúng cần chứng minh ứng dụng đã có cơ hội hoàn tất chính sách của nó.

### Trường hợp C: đường signal đúng nhưng ngân sách sai

Cho một biến thể: handler mất 0,20 giây để được thực thi, phần việc còn lại sau đó cần 6,00 giây, dọn dẹp cần 0,30 giây. Tổng tối thiểu theo đề là `0,20 + 6,00 + 0,30 = 6,50` giây, chưa tính dự phòng. Ngân sách 5,00 giây thiếu ít nhất 1,50 giây.

Đổi shell form sang exec form không làm 6,50 giây tự nhỏ đi. Thiết kế cần giảm đơn vị công việc, chọn chính sách hủy hợp tác có thể đối chiếu, hoặc điều chỉnh ngân sách theo yêu cầu vận hành. Không chọn chờ vô hạn để né việc xác định ranh giới kết thúc.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể khi rà soát tĩnh |
| --- | --- | --- |
| Dùng shell form nhưng kết luận handler Python chắc chắn nhận yêu cầu dừng | Shell trung gian không được giả định chuyển tiếp signal; có handler chưa chứng minh đường đi đúng | Với fixture một ứng dụng, đối chiếu `ENTRYPOINT python -u /app/worker.py` → `ENTRYPOINT ["python", "-u", "/app/worker.py"]`; nếu dùng script thì kiểm tra dòng bàn giao `exec` |
| Viết `["python -u /app/worker.py"]` như một mảng lệnh đúng | Cả chuỗi trở thành tên executable nên không tách được interpreter và đối số | Tách thành ba phần tử `["python", "-u", "/app/worker.py"]`; giữ một giá trị nhãn có khoảng trắng trong đúng một phần tử riêng |
| Cho rằng bộ đối số mới sẽ nối vào `CMD` | Khi thay `CMD`, các cờ mặc định cũ biến mất; nhãn có thể trở về mặc định Python | Viết đầy đủ mảng hiệu lực cho mỗi cấu hình; nếu cần giữ nhãn, bộ đối số thay thế phải nêu lại `--label` và giá trị |
| Xem `-u` là cách sửa chuyển tiếp signal | `-u` chỉ đổi buffering của đầu ra; log dễ thấy hơn nhưng đường đi signal không đổi | Giữ `-u` cho quan sát, kiểm tra riêng executable chính và chính sách handler/vòng lặp |
| In log, dùng khóa hoặc dọn dẹp toàn bộ ngay trong handler | Handler có thể ngắt luồng điều khiển tại điểm bất tiện; khóa có thể gây deadlock | Để handler chỉ lưu yêu cầu đầu tiên; thực hiện log và dọn dẹp trong luồng bình thường như `request_stop` và `main` của fixture |
| Dựa vào `finally` để bảo đảm dọn dẹp sau cưỡng bức kết thúc | `SIGKILL` không thể được bắt, nên chưa chắc có dòng `cleanup` | Đối chiếu một đường thoát hợp tác trước hạn; xác định giới hạn công việc và dọn dẹp thay vì hứa mọi trường hợp đều có log cuối |
| Lấy ngân sách trừ thời điểm thoát tuyệt đối | Hai số không chung gốc thời gian, dẫn đến tính sai phần dư | Tính `thời điểm thoát - thời điểm yêu cầu`, rồi mới trừ khỏi ngân sách; trường hợp A là `5,00 - (1,10 - 0,40) = 4,30` giây |

## Bài thực hành

Chỉ làm trên nội dung cho sẵn, không thao tác tiến trình hoặc môi trường thật.

### Đề bài

**Bài 1: ghép lệnh.** Cho `ENTRYPOINT ["python", "-u", "/app/worker.py"]` và `CMD ["--jobs", "3", "--label", "nhom A"]`. Viết mảng hiệu lực khi không thay đối số và khi bộ đối số thay thế là `["--jobs", "2"]`. Trong mỗi trường hợp, nhãn nào được Python dùng?

**Bài 2: script bàn giao.** Một script có dòng cuối `python -u /app/worker.py`. Nó không có nhu cầu giữ shell sống sau khi worker khởi động. Nêu thay đổi tối thiểu để Python nhận vai trò tiến trình chính, rồi giải thích vì sao việc chỉ khai báo script bằng mảng JSON chưa đủ.

**Bài 3: ngân sách.** Trong một timeline độc lập, signal được ghi nhận sau 0,15 giây, phần việc còn lại cần 2,20 giây, dọn dẹp cần 0,25 giây, dự phòng được yêu cầu là 0,60 giây. Ngân sách ngoài là 3,50 giây. Kết luận có đáp ứng thiết kế hay không và còn dư bao nhiêu. Các số liệu này không cộng dồn với trường hợp A, B hoặc C.

**Bài 4: giải thích log.** Log kỳ vọng có `job_completed index=1`, `drained ... pending=2`, rồi `cleanup completed=1`, không có `job_started index=2`. Nó phù hợp chính sách nào? Có chứng minh được dữ liệu đã ghi bền vào cơ sở dữ liệu không?

**Bài 5: nghiệm thu nhánh biên trước việc đầu tiên.** Cho fixture nguyên bản với đầu vào `--jobs 2 --label "nhom B"`. Trong mô hình độc lập này, handler đã lưu `SIGTERM` sau khi phân tích đối số hợp lệ nhưng trước câu `if stop_signal is None` in `ready`; không có signal khác. Dọn dẹp mất 0,10 giây, các bước điều khiển và log được coi là tức thời, ngân sách là 1,00 giây từ lúc ghi nhận signal. Viết toàn bộ chuỗi log kỳ vọng, số việc hoàn tất và chưa nhận, mã thoát, phần dư ngân sách và ba tiêu chí đạt/không đạt cho nhánh này. Không thực thi để lấy log.

### Gợi ý tự đối chiếu

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Mảng mặc định là `["python", "-u", "/app/worker.py", "--jobs", "3", "--label", "nhom A"]`; nhãn là `nhom A`. Mảng thay thế là `["python", "-u", "/app/worker.py", "--jobs", "2"]`; nhãn trở về mặc định Python là `demo`.
2. Dòng cuối có thể thành `exec python -u /app/worker.py`. Mảng JSON chọn script làm executable hoặc đối số của interpreter shell; nó không tự sửa nội dung script. Cần theo dõi đến ứng dụng cuối cùng.
3. Tổng cần tính là `0,15 + 2,20 + 0,25 + 0,60 = 3,20` giây. Theo dữ kiện, thiết kế còn dư `3,50 - 3,20 = 0,30` giây. Đây là kết luận trên mô hình, không phải số đo xác nhận môi trường thật.
4. Phù hợp chính sách hoàn tất việc đã nhận rồi ngừng nhận việc mới. Không chứng minh bất kỳ việc ghi bền nào: fixture không có cơ sở dữ liệu và thông báo log không thay thế xác nhận dữ liệu.
5. Chuỗi log chỉ gồm `drained signal=SIGTERM pending=2`, `stopped reason=signal`, `cleanup completed=0`, theo đúng thứ tự đó. Cờ đã được đặt nên không in `ready`, vòng lặp từ chối ngay việc đầu tiên và không có `job_started` hay `job_completed`. Hoàn tất 0 việc, còn 2 việc chưa nhận, trả 0 theo chính sách dừng hợp tác. Phần dư là `1,00 - 0,10 = 0,90` giây theo mô hình. Ba tiêu chí nghiệm thu: không nhận bất kỳ việc nào; log dừng và dọn dẹp khớp các giá trị trên; thoát hợp tác với mã 0 trước hạn 1,00 giây. Không dùng phép tính này làm bảo đảm thời gian chạy thật.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đặt worker trong `RUN` không thay thế được việc mô tả lệnh khởi động bằng `CMD` hoặc `ENTRYPOINT`?
2. Trong exec form, giá trị `"$JOB_COUNT"` có tự được thay bằng số từ môi trường không? Vì sao parser của fixture có thể từ chối nó?
3. Khi Python là PID 1 trong container, có thể kết luận nó cũng là PID 1 trên máy chủ không?
4. Tại sao nhìn thấy log nhanh hơn sau khi thêm `-u` không chứng minh dừng êm đã đúng?
5. Theo `request_stop`, nếu đã ghi nhận `SIGTERM` rồi mới nhận `SIGINT`, tên signal nào được giữ cho log dừng, và vì sao?
6. Vì sao bốn lần `sleep(0.25)` không đủ để khẳng định mọi lần xử lý việc đều kết thúc sau đúng một giây?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `RUN` thuộc giai đoạn tạo image, còn `CMD`/`ENTRYPOINT` mô tả hợp đồng khởi động container. Công việc thực hiện khi tạo image không trở thành tiến trình ứng dụng cho những lần khởi động sau.
2. Không. Exec form không tự gọi shell để mở rộng biến, nên chuỗi `$JOB_COUNT` được giữ nguyên; nó không chuyển được thành số nguyên cho `--jobs`. Cần một hợp đồng cấu hình có kiểm tra, không tùy tiện ghép chuỗi shell.
3. Không. PID phụ thuộc PID namespace; với giả định container Linux tách namespace của bài, vai trò PID 1 chỉ nói về namespace bên trong container, không phải mã định danh trên máy chủ.
4. `-u` đổi buffering, không đổi tiến trình nhận signal hay cách vòng lặp ngừng nhận việc. Muốn kết luận dừng êm còn phải đối chiếu đường signal, việc đã nhận, dọn dẹp và thời hạn thoát.
5. Giữ `SIGTERM`, vì handler chỉ gán khi `stop_signal is None`. Nhận thêm yêu cầu không ghi đè yêu cầu đầu tiên và không khởi động một lần dọn dẹp khác từ handler.
6. Thời gian ngủ thực tế có thể dài hơn do lập lịch; còn có thời gian tính toán và log. Khi handler không phát sinh ngoại lệ, thời gian ngủ bị gián đoạn có thể tiếp tục; một giây chỉ là giả định của timeline, không phải ràng buộc thời gian thực của mã.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ phạm vi Linux, CPython 3.13, worker ngoại tuyến và không có tiến trình con; không suy rộng sang Windows hay ứng dụng khác.
- [ ] Tách được executable và mọi đối số thành từng phần tử, kể cả nhãn có khoảng trắng.
- [ ] Viết được mảng hiệu lực khi dùng mặc định và khi thay toàn bộ `CMD`, không giả định nối thêm cờ.
- [ ] Lần theo mọi lớp script/shell tới Python; nếu cần script thì xác định được điểm bàn giao `exec`.
- [ ] Phân biệt tác dụng `STOPSIGNAL`, `-u` và handler, không coi một thành phần là thay thế hai thành phần còn lại.
- [ ] Đối chiếu được handler chỉ lưu yêu cầu đầu tiên và vòng lặp chỉ ngừng nhận việc ở ranh giới đã định nghĩa.
- [ ] Kiểm tra nhánh không có signal, signal giữa việc và signal trước việc đầu tiên bằng suy luận trên mã, không thao tác tiến trình thật.
- [ ] Tách lỗi đối số trước `try/finally` khỏi đường dừng hợp tác, không gán log dọn dẹp cho nhánh không chạy qua nó.
- [ ] Tính đúng mốc bắt đầu ngân sách và bao gồm độ trễ handler, phần việc còn lại, dọn dẹp cùng dự phòng nếu đề yêu cầu.
- [ ] Ghi rõ log kỳ vọng là dữ liệu mô hình; không kết luận lưu bền, bảo đảm thời gian thực hoặc chắc chắn chạy `finally` sau `SIGKILL`.

## Kết luận

Một điểm vào tốt có thể được đọc như một hợp đồng: executable rõ ràng, từng đối số rõ ràng, không có shell thừa, và tiến trình chính phản ứng với yêu cầu dừng theo chính sách đã chọn. Với worker ngoại tuyến của bài, khởi động Python trực tiếp, handler chỉ đặt cờ, vòng lặp hoàn tất việc đã nhận và thoát là đủ để minh họa hợp đồng ấy. Timeline tĩnh giúp tách ba lỗi rất khác nhau: signal đi sai đường, ứng dụng không phản ứng, và ứng dụng phản ứng nhưng không kịp ngân sách.

## Tài liệu tham khảo

1. [Dockerfile reference: shell và exec form](https://docs.docker.com/reference/dockerfile/#shell-and-exec-form): tra cú pháp hai dạng lệnh và lý do exec form không tự mở rộng biến qua shell; các mục `CMD`, `ENTRYPOINT` và `STOPSIGNAL` trong cùng tài liệu mô tả hợp đồng khởi động.
2. [Docker: JSONArgsRecommended](https://docs.docker.com/reference/build-checks/json-args-recommended/): tra ảnh hưởng của shell trung gian tới việc ứng dụng nhận signal và khuyến nghị dạng mảng JSON.
3. [Docker: container stop](https://docs.docker.com/reference/cli/docker/container/stop/): tra signal dừng cho tiến trình chính và hành vi cưỡng bức kết thúc khi hết thời gian chờ, không xem 5 giây của bài là mặc định chung.
4. [CPython 3.13: signal](https://docs.python.org/3.13/library/signal.html): tra thời điểm thực thi handler, giới hạn main thread, rủi ro dùng khóa và signal không thể bắt như `SIGKILL`.
5. [CPython 3.13: time.sleep](https://docs.python.org/3.13/library/time.html#time.sleep): tra giới hạn về độ chính xác thời gian ngủ và hành vi tiếp tục thời gian chờ khi handler không phát sinh ngoại lệ.
