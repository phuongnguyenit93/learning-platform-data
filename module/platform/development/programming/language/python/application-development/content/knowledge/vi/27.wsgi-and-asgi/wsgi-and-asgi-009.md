# Phân biệt máy chủ phát triển, chế độ reload và cấu hình production

> **Trọng tâm bài học:** Phân biệt lựa chọn máy chủ, reload và debug để không nhầm một lệnh chạy được với một cấu hình sẵn sàng vận hành. **Nguyên tắc cốt lõi:** Chọn đúng giao diện WSGI/ASGI, tách cấu hình phát triển khỏi phát hành và kiểm chứng từng lớp vận hành thay vì dựa vào một cờ “production”.

## Mục tiêu học tập

- Phân biệt máy chủ phát triển, reload, debug và trách nhiệm của máy chủ WSGI/ASGI.
- Giải thích tác động của reload và nhiều worker đến import, tài nguyên và trạng thái trong RAM.
- Đối chiếu hai lệnh phát triển và vận hành để phát hiện tùy chọn xung đột hoặc cấu hình không an toàn.
- Tính ngân sách kết nối và thời gian dừng từ số worker, bản sao và giới hạn của nền tảng.
- Lập checklist kiểm chứng cấu hình hiệu lực trước khi bàn giao một bản phát hành.

Một API trả về đúng kết quả trên máy lập trình viên chưa chắc đã sẵn sàng phục vụ người dùng. Khi phát hành ứng dụng Python, ngoài mã xử lý yêu cầu còn có máy chủ WSGI hoặc ASGI, cách khởi động tiến trình, cấu hình môi trường, kết nối cơ sở dữ liệu và quy trình thay thế phiên bản.

Ba khái niệm thường bị gộp nhầm là **máy chủ phát triển**, **tự nạp lại mã nguồn (reload)** và **môi trường vận hành thực tế (production)**. Chúng liên quan nhưng không tương đương:

- Máy chủ phát triển ưu tiên vòng lặp sửa mã và quan sát kết quả.
- Reload là cơ chế phát hiện thay đổi rồi khởi động lại phần phục vụ ứng dụng.
- Production là cách triển khai có kiểm soát để người khác hoặc hệ thống khác có thể dựa vào dịch vụ.

Bài học tập trung vào việc chọn đúng chế độ chạy, giải thích điều gì xảy ra khi reload và xây dựng ranh giới cấu hình an toàn trước khi phát hành. Các đoạn lệnh chỉ minh họa trên `127.0.0.1`, không mở dịch vụ ra mạng và không phải một bộ triển khai production hoàn chỉnh.

## 1. Đặt máy chủ vào đúng kiến trúc

Với một dịch vụ web Python, có thể tách các thành phần như sau:

```mermaid
flowchart TD
    client["Yêu cầu HTTP"] --> ingress["Lớp tiếp nhận hoặc reverse proxy"]
    ingress --> server["Máy chủ ứng dụng WSGI hoặc ASGI"]
    server --> app["Đối tượng ứng dụng Python"]
    app --> database["Cơ sở dữ liệu"]
    app --> cache["Bộ nhớ đệm"]
    app --> queue["Hàng đợi công việc"]
```

Trong mô hình minh họa của bài, proxy và máy chủ ứng dụng cùng máy; kết nối từ proxy đến ứng dụng dùng loopback. Trong hệ thống nhiều máy hoặc nhiều container, cần thiết kế kết nối nội bộ và quyền truy cập riêng. Không đổi địa chỉ bind một cách máy móc để “cho chạy được”.

**WSGI và ASGI là giao diện giữa máy chủ và ứng dụng**, không phải hai cấp độ “phát triển” và “production”. Flask thông thường cung cấp ứng dụng WSGI; FastAPI cung cấp ứng dụng ASGI; Django có điểm vào cho cả hai. Điểm vào, chẳng hạn `demo_wsgi:app`, gồm tên module có thể import và tên đối tượng bên trong module. Nó không có nghĩa là gọi hàm chạy development server.

Một máy chủ có khả năng dùng trong production vẫn có thể được chạy ở chế độ phát triển. Ví dụ, Uvicorn có thể chạy ứng dụng ASGI cùng bộ theo dõi thay đổi mã, hoặc chạy không có bộ theo dõi. Ngược lại, tắt bộ theo dõi trong một development server không tự bổ sung khả năng vận hành của một máy chủ production.

Production cũng không được định nghĩa bằng số người truy cập. Một công cụ nội bộ chỉ có vài người dùng vẫn là production nếu họ cần công cụ đó hoạt động để làm việc. Tài liệu Flask nhấn mạnh không dùng development server cho việc triển khai thực tế, kể cả khi dịch vụ chỉ phục vụ riêng tư hoặc cục bộ. [Nguồn: Flask, Deploying to Production](https://flask.palletsprojects.com/en/stable/deploying/).

## 2. Phân biệt ba trục cấu hình độc lập

### 2.1. Máy chủ phát triển

Máy chủ phát triển thường giúp khởi động nhanh, hiển thị lỗi dễ đọc và tích hợp thuận tiện với framework. Đây là công cụ phục vụ người đang sửa mã, không phải bằng chứng rằng ứng dụng đã có cơ chế quản lý tài nguyên, phục hồi và cập nhật phù hợp với hệ thống thực tế.

Flask có lệnh `flask run`; Django có `manage.py runserver`. Tài liệu của hai framework yêu cầu chuyển sang máy chủ phù hợp khi triển khai production. Đặc biệt, việc tắt debug hay reload không làm thay đổi mục đích thiết kế của các máy chủ này. [Flask: Development Server](https://flask.palletsprojects.com/en/stable/server/), [Django: runserver](https://docs.djangoproject.com/en/5.2/ref/django-admin/#runserver).

### 2.2. Reload

Reload theo dõi một tập tệp. Khi phát hiện thay đổi liên quan, công cụ thay thế tiến trình hoặc worker chạy ứng dụng để mã được import lại. Cách tổ chức cụ thể tùy máy chủ và phiên bản.

Reload không phải:

- Làm mới trang trong trình duyệt.
- Nạp nóng mọi biến và đối tượng ngay trong tiến trình đang xử lý yêu cầu.
- Khôi phục trạng thái nghiệp vụ đã mất trong bộ nhớ.
- Quy trình phát hành phiên bản có kiểm thử, theo dõi sức khỏe và quay lui.
- Cơ chế bảo đảm yêu cầu đang chạy hoặc kết nối WebSocket không bị gián đoạn.

Một số máy chủ dùng sự kiện hệ thống tệp, một số có cơ chế kiểm tra định kỳ. Phạm vi theo dõi và các loại tệp được hỗ trợ phải được xác định theo công cụ, không suy ra rằng sửa bất kỳ tệp nào cũng sẽ làm ứng dụng khởi động lại.

### 2.3. Debug

Debug là cấu hình hỗ trợ chẩn đoán lỗi của framework hoặc công cụ. Nó có thể làm thay đổi trang lỗi, thông tin trả về cho khách và các kiểm tra hỗ trợ phát triển. Debug của ứng dụng không đồng nghĩa với mức ghi log `debug` của máy chủ.

Flask CLI có thể bật đồng thời debugger và reloader khi dùng `--debug`, nên hai tính năng dễ bị hiểu thành một. Đây là cách kết hợp của công cụ, không phải quy tắc chung. Với ứng dụng ASGI, bật `--reload` ở Uvicorn không đồng nghĩa với bật debug ở framework. Không cho người dùng thực tế tiếp cận debugger hoặc trang lỗi chứa thông tin nội bộ. [Nguồn: Flask, Development Server](https://flask.palletsprojects.com/en/stable/server/).

| Quyết định | Câu hỏi cần trả lời | Không thể suy ra từ quyết định này |
|---|---|---|
| Chọn máy chủ | Công cụ nào tiếp nhận HTTP và gọi ứng dụng đúng giao diện? | Chế độ debug đã an toàn hay chưa |
| Bật/tắt reload | Có tự khởi động lại khi mã thay đổi không? | Có quy trình phát hành và quay lui hay không |
| Bật/tắt debug | Khách nhận được bao nhiêu thông tin chẩn đoán? | Máy chủ có phù hợp production hay không |
| Chọn worker | Có bao nhiêu tiến trình, luồng hoặc tác vụ cùng làm việc? | Dữ liệu trong RAM được chia sẻ hay không |
| Chọn địa chỉ bind | Tiến trình lắng nghe ở đâu? | Có xác thực, phân quyền hoặc mã hóa hay không |

## 3. Vòng đời reload và tác động đến mã ứng dụng

Một mô hình khái niệm thường gặp:

```text
Tiến trình theo dõi tệp
    ├── khởi động tiến trình phục vụ A
    │       └── import ứng dụng → khởi tạo → xử lý yêu cầu
    ├── nhận thay đổi mã
    └── thay A bằng tiến trình phục vụ B
            └── import ứng dụng → khởi tạo lại → xử lý yêu cầu mới
```

Không nên dựa vào giả định “module luôn được import đúng hai lần”. Số lần import và số tiến trình thay đổi theo cơ chế reload, số worker, cách khởi động và sự cố. Điều cần bảo đảm là mã chịu được việc khởi tạo lại.

### Không đặt tác dụng phụ nghiệp vụ ở thời điểm import

Ví dụ sau không phù hợp với ứng dụng có reload hoặc nhiều worker:

```python
# Minh họa cách tổ chức cần tránh, không phải mã để chạy.
# Module bị import lại có thể làm các hành động này lặp lại.
# send_daily_report()
# start_periodic_billing_scheduler()
# migrate_database_schema()
```

Những hành động này không chỉ là “khởi tạo ứng dụng”. Chúng thay đổi dữ liệu hoặc tạo công việc. Chuyển chúng sang lệnh quản trị hoặc tiến trình công việc riêng có điều phối, ghi nhận trạng thái và khả năng xử lý lặp phù hợp. Migration cơ sở dữ liệu phải là một bước phát hành có chủ đích, không phải điều mọi web worker tự thực hiện khi khởi động.

Khởi tạo pool kết nối là trường hợp khác: đó là tài nguyên phục vụ tiến trình. Với ASGI, dùng vòng đời startup/shutdown mà framework cung cấp để tạo và đóng tài nguyên đúng event loop. Giao thức lifespan quy định vòng đời theo event loop; ở môi trường nhiều tiến trình, mỗi tiến trình có vòng đời của mình. Vì vậy, startup không có nghĩa là “một lần duy nhất cho cả hệ thống”. [Nguồn: ASGI Lifespan Protocol](https://asgi.readthedocs.io/en/latest/specs/lifespan.html).

### Bảo vệ điểm khởi chạy chương trình

Nếu cần khởi chạy Uvicorn bằng Python, phần khởi chạy phải được tách khỏi đối tượng ứng dụng:

```python
# runner.py, dùng cùng demo_asgi.py ở phần sau.
import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "demo_asgi:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )
```

Chuỗi import giúp tiến trình phục vụ tự tải ứng dụng. Khối `if __name__ == "__main__"` tránh việc import module lại tự khởi chạy thêm máy chủ. Đây là yêu cầu quan trọng khi dùng reload hoặc nhiều worker theo hướng dẫn Uvicorn. Khối này không biến mọi tác dụng phụ khác ở cấp module thành an toàn. [Nguồn: Uvicorn, Running programmatically](https://uvicorn.dev/deployment/#running-programmatically).

Khi một worker bị thay thế, biến toàn cục trong RAM của nó cũng không còn là trạng thái có thể dựa vào. Giỏ hàng, tiến độ công việc hay khóa chống xử lý trùng cần được lưu ở nơi phù hợp với yêu cầu bền vững và đồng thời, không giữ duy nhất trong một dictionary toàn cục.

## 4. Sản phẩm mẫu: ứng dụng kiểm tra sức khỏe và hai chế độ chạy

**Kịch bản:** Một nhóm bàn giao API thử nghiệm không có cơ sở dữ liệu, chỉ có hợp đồng `GET /health` trả HTTP `200` và JSON `{"status":"ok"}`. Nhóm cần lệnh phát triển có reload và lệnh ứng viên vận hành hai worker, cùng dùng loopback, không có proxy và không có dữ liệu thật. Chọn nhánh ASGI làm kịch bản đầu-cuối; nhánh WSGI độc lập giúp đối chiếu cách import cùng loại chức năng.

### Điều kiện và phạm vi

Các ví dụ sau độc lập với nhau. Môi trường ảo của dự án cần có đúng thư viện tương ứng: Flask cho ví dụ WSGI; FastAPI và Uvicorn cho ví dụ ASGI; Gunicorn cho phương án WSGI ở phần production. Phiên bản và phụ thuộc phải được quản lý bằng cơ chế khóa của dự án. Không coi việc cài tùy ý phiên bản mới nhất trên máy vận hành là một bước phát hành có thể tái lập.

Tài liệu Flask được dẫn theo nhánh stable (3.1.x tại thời điểm đối chiếu), Django theo nhánh 5.2; các tùy chọn Uvicorn và Gunicorn cần đối chiếu với tài liệu chính thức và phiên bản đã khóa của dự án. Không giả định mọi phiên bản cũ đều hỗ trợ cùng bộ cờ.

Các lệnh nhiều dòng dùng cú pháp shell POSIX. Chỉ chọn một máy chủ trên cổng `8000` tại một thời điểm. Nếu đã có dịch vụ khác chiếm cổng, chọn một cổng loopback khác còn trống; không dừng tiến trình không rõ chủ sở hữu.

### 4.1. Flask: ứng dụng WSGI và development server

Nội dung `demo_wsgi.py`:

```python
from flask import Flask

app = Flask(__name__)


@app.get("/health")
def health():
    return {"status": "ok"}
```

Lệnh phát triển cục bộ:

```bash
python -m flask --app demo_wsgi:app run \
  --host 127.0.0.1 \
  --port 8000 \
  --debug
```

Đây là môi trường để lập trình viên quan sát kết quả sau khi sửa mã. Không dùng dòng lệnh này làm lệnh khởi động dịch vụ phục vụ người dùng. Ứng dụng cố ý không có `app.run()` ở cấp module để máy chủ khác có thể import `app` mà không vô tình khởi động development server.

Nếu cần tạm tắt reload để theo dõi một lỗi vòng đời, có thể dùng lựa chọn của CLI tương ứng với phiên bản đang cài. Mục đích vẫn là chẩn đoán trong phát triển, không phải “nâng cấp” máy chủ thành production.

### 4.2. FastAPI: ứng dụng ASGI và Uvicorn có reload

Nội dung `demo_asgi.py`:

```python
from fastapi import FastAPI

app = FastAPI(debug=False)


@app.get("/health")
async def health():
    return {"status": "ok"}
```

Lệnh phát triển cục bộ:

```bash
python -m uvicorn demo_asgi:app \
  --host 127.0.0.1 \
  --port 8000 \
  --reload \
  --reload-dir . \
  --no-proxy-headers
```

Ở đây, `debug=False` thuộc ứng dụng; `--reload` thuộc máy chủ. Việc tách chúng cho thấy theo dõi mã không đòi hỏi phải trả trang debug cho khách. Tài liệu Uvicorn quy định `--reload` và `--workers` là hai chế độ không dùng cùng nhau. Không thêm worker vào lệnh reload để giả lập năng lực production. [Nguồn: Uvicorn Settings](https://uvicorn.dev/settings/).

Với cả hai ví dụ, một yêu cầu kiểm tra hữu hạn từ chính máy đang chạy ứng dụng là đủ để kiểm tra đường đi cơ bản:

```bash
curl --fail --max-time 2 http://127.0.0.1:8000/health
```

Kết quả mong đợi là HTTP `200` và đối tượng JSON có `status` bằng `ok`. Đây chỉ chứng minh endpoint trả lời trong lần kiểm tra đó. Nó không chứng minh khả năng chịu tải, bảo mật, tính bền vững hay kết nối cơ sở dữ liệu vì ví dụ chưa có các thành phần ấy.

Một quan sát phát triển đơn giản là sửa giá trị phản hồi, lưu tệp rồi đọc log khởi động lại. Không cần tạo tải, mở mạng hoặc dùng dữ liệu thật để hiểu reload. Dừng máy chủ phát triển bằng cơ chế dừng trong terminal sau khi kết thúc phiên làm việc.

### 4.3. Luồng bàn giao đầu-cuối và lý do thiết kế

Sản phẩm hoàn chỉnh của nhánh ASGI gồm tệp `demo_asgi.py` ở trên, lệnh phát triển ở mục 4.2, lệnh không reload ở mục 5.2 và tiêu chí nghiệm thu sau:

1. Chuẩn bị môi trường ảo theo phụ thuộc đã khóa, đặt tệp đúng tên trong thư mục dự án; không thêm scheduler, migration hoặc bí mật vì hợp đồng mẫu không cần chúng.
2. Khởi động lệnh phát triển ở mục 4.2. Một yêu cầu `curl` hữu hạn ở trên phải nhận `200` và JSON đã nêu; quan sát log nếu sửa tệp để kiểm tra reload rồi khôi phục hợp đồng mẫu.
3. Dừng máy chủ mẫu do mình khởi chạy trước khi chuyển chế độ. Giữ nguyên tệp ứng dụng, chọn lệnh mục 5.2 với hai worker; một yêu cầu kiểm tra tương tự vẫn phải nhận cùng hợp đồng. Không dùng reload làm cách chuyển phiên bản.
4. Kết thúc phiên kiểm tra bằng cách dừng máy chủ mẫu. Bàn giao mã, lệnh đã chọn và các việc hạ tầng còn thiếu ở mục 9; không kết luận API đã sẵn sàng phục vụ người dùng chỉ từ phản hồi `200`.

Ba quyết định thiết kế quan trọng:

- **Giữ nguyên điểm vào ASGI:** Chỉ đổi chế độ máy chủ nên có thể so sánh hành vi mà không đồng thời thay logic endpoint hoặc giao diện WSGI/ASGI.
- **Tách reload khỏi debug:** `FastAPI(debug=False)` vẫn dùng được với reload cục bộ; lệnh vận hành loại bỏ watcher thay vì suy ra debug từ số worker.
- **Giới hạn phạm vi và tài nguyên:** Loopback, proxy header bị tắt, số worker và thời hạn dừng hữu hạn làm giả định dễ kiểm tra. Chúng không thay HTTPS, xác thực hoặc quản lý dịch vụ.

**Nhánh ngoại lệ:** Nếu cổng `8000` có chủ khác, không dừng tiến trình lạ; đổi sang một cổng loopback còn trống cho cả lệnh máy chủ và URL kiểm tra. Nếu không import được `demo_asgi`, kiểm tra môi trường ảo và thư mục làm việc trước, không sửa bằng cách mở địa chỉ lắng nghe. Endpoint này không kiểm tra database nên khi bổ sung database phải thiết kế readiness riêng, không âm thầm đổi ý nghĩa kết quả cũ.

## 5. Thay development server bằng cấu hình chạy phù hợp

Hai dòng lệnh dưới đây minh họa **lớp máy chủ ứng dụng** của một phương án production. Chúng vẫn chỉ lắng nghe trên loopback. Chưa có quản lý dịch vụ, HTTPS, xác thực hay giám sát chỉ vì dòng lệnh khởi động thành công.

### 5.1. WSGI với Gunicorn

Với môi trường Unix phù hợp và ứng dụng Flask ở trên:

```bash
gunicorn demo_wsgi:app \
  --bind 127.0.0.1:8000 \
  --worker-class sync \
  --workers 2 \
  --timeout 30 \
  --graceful-timeout 20 \
  --access-logfile - \
  --error-logfile - \
  --log-level info
```

Các điểm cần đọc được từ cấu hình:

- Gunicorn import đối tượng WSGI thay vì gọi `flask run`.
- Worker được chọn rõ là `sync`; con số `2` chỉ là giá trị minh họa cho dịch vụ nhỏ.
- Không bật reload; framework vẫn phải tắt debug trong cấu hình hiệu lực.
- Log được đưa đến luồng chuẩn để trình quản lý dịch vụ thu thập.
- Thời gian giám sát worker và thời gian chờ dừng được nêu rõ, không để người vận hành đoán ý nghĩa.

Không hiểu `--timeout 30` như hợp đồng chung rằng mọi loại worker đều giới hạn từng request đúng 30 giây. Ngữ nghĩa timeout phụ thuộc loại worker; phải phân biệt với thời hạn nghiệp vụ của request và timeout kết nối cơ sở dữ liệu. [Nguồn: Gunicorn Settings](https://gunicorn.org/reference/settings/).

Gunicorn không phải lựa chọn chạy trực tiếp trên Windows thông thường. Nếu môi trường khác, chọn máy chủ WSGI được framework và nền tảng hỗ trợ, rồi xác minh cấu hình tương đương. Việc đưa ví dụ Gunicorn vào bài không có nghĩa mọi ứng dụng Python đều phải dùng Gunicorn.

### 5.2. ASGI với Uvicorn không reload

Với ứng dụng FastAPI ở trên:

```bash
python -m uvicorn demo_asgi:app \
  --host 127.0.0.1 \
  --port 8000 \
  --workers 2 \
  --limit-concurrency 32 \
  --timeout-graceful-shutdown 20 \
  --log-level info \
  --no-proxy-headers
```

Lệnh này dùng các worker của Uvicorn, không có tiến trình theo dõi mã. `--limit-concurrency` đặt giới hạn đồng thời ở mỗi worker; nó không phải giới hạn theo người dùng và cũng không phải cam kết thông lượng. Khi giới hạn bị chạm, Uvicorn có thể trả `503` thay vì tiếp tục nhận công việc không giới hạn. [Nguồn: Uvicorn Server Behavior](https://uvicorn.dev/server-behavior/#resource-limits).

Giá trị `32` và `20` chỉ để minh họa cấu hình hữu hạn. Muốn chọn thật phải xét thời gian phản hồi, CPU, RAM, pool kết nối và loại yêu cầu. Không tăng chúng chỉ để làm biến mất thông báo quá tải.

WSGI và ASGI có giao diện gọi khác nhau. Không đưa một ứng dụng ASGI vào worker `sync` WSGI rồi cho rằng chỉ cần thêm `async def` là tương thích. Nếu dùng Gunicorn để quản lý ứng dụng ASGI, phải chọn triển khai worker tương thích với đúng bộ phiên bản đã khóa. Tài liệu Uvicorn hiện cảnh báo module `uvicorn.workers` đã bị đánh dấu ngừng khuyến nghị sử dụng và hướng sang gói `uvicorn-worker`; không sao chép nguyên dòng lệnh từ hướng dẫn cũ mà bỏ qua cảnh báo này. [Nguồn: Uvicorn, Gunicorn](https://uvicorn.dev/deployment/#gunicorn).

## 6. Cấu hình production là nhiều lớp, không phải một cờ

Một cấu hình tốt phải trả lời được “giá trị cuối cùng đến từ đâu?” và “thiếu giá trị bắt buộc thì ứng dụng làm gì?”. Tách ít nhất ba lớp:

| Lớp | Ví dụ | Cách quản lý |
|---|---|---|
| Ứng dụng | Debug, khóa bí mật, địa chỉ cơ sở dữ liệu, host hợp lệ | Cấu hình riêng từng môi trường; bí mật được cấp qua kênh phù hợp |
| Máy chủ ứng dụng | Điểm vào, worker, bind, log, giới hạn tài nguyên | Lệnh hoặc tệp cấu hình đã kiểm soát phiên bản |
| Hạ tầng vận hành | HTTPS, quyền tiến trình, tự khởi động lại, health check, lưu log | Trình quản lý dịch vụ hoặc nền tảng triển khai |

### Không chuyển chuỗi sang boolean bằng `bool()`

Một lỗi cấu hình Python dễ bỏ sót:

```python
# Cách sai: chuỗi "false" và chuỗi "0" đều khác rỗng.
# DEBUG = bool(os.getenv("APP_DEBUG", "false"))
```

Có thể phân tích giá trị một cách tường minh:

```python
import os


def read_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes"}:
        return True
    if normalized in {"0", "false", "no"}:
        return False
    raise ValueError(f"Giá trị boolean không hợp lệ cho {name}")


app_env = os.environ["APP_ENV"]
if app_env not in {"development", "staging", "production"}:
    raise ValueError("APP_ENV không hợp lệ")

debug = read_bool("APP_DEBUG", default=False)
if app_env in {"staging", "production"} and debug:
    raise RuntimeError("Không được bật debug trong môi trường phát hành")
```

Đây là một mẫu chính sách cấu hình của ứng dụng, không phải biến có sẵn được mọi framework tự hiểu. Sau khi kiểm tra, phải đưa `debug` vào đúng cấu hình framework. Chỉ khai báo `APP_DEBUG=false` trong hệ điều hành mà không có mã đọc nó thì chưa thay đổi hành vi ứng dụng.

Với bí mật bắt buộc, tránh giá trị dự phòng kiểu khóa mẫu dùng chung. Thiếu bí mật phải khiến quá trình khởi động thất bại rõ ràng, không âm thầm chạy với cấu hình phát triển. Không in toàn bộ biến môi trường, mật khẩu hoặc chuỗi kết nối vào log để “xem cấu hình đã nhận chưa”.

Cũng cần kiểm tra nguồn cấu hình của máy chủ. Chẳng hạn, Uvicorn phân biệt biến môi trường cấu hình máy chủ với tệp được đưa qua `--env-file` để cấu hình ứng dụng; không mặc định rằng đặt mọi tùy chọn vào cùng một tệp là có hiệu lực. [Nguồn: Uvicorn, Configuration Methods](https://uvicorn.dev/settings/#configuration-methods).

### Trường hợp Django

Khi phát hành Django, cần kiểm tra cấu hình thực tế, không chỉ sửa lệnh chạy:

- `DEBUG=False`.
- `SECRET_KEY` được giữ kín và tách khỏi khóa phát triển.
- `ALLOWED_HOSTS` liệt kê host dự kiến, không mở rộng tùy tiện để bỏ lỗi.
- Cách phân phối static và quản lý media đã được thiết kế.
- Cấu hình cookie, HTTPS và proxy phù hợp với đường đi yêu cầu thực tế.

Django có `check --deploy` để hỗ trợ phát hiện một phần vấn đề cấu hình. Phải kiểm tra bằng đúng settings sẽ triển khai; công cụ này không thay kiểm thử ứng dụng hay đánh giá hạ tầng. [Nguồn: Django Deployment Checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/).

## 7. Worker, kết nối cơ sở dữ liệu và tác vụ nền

Thêm worker có thể tăng năng lực xử lý nhưng cũng nhân tài nguyên và hoạt động khởi tạo. Trước khi đổi từ một sang nhiều worker, cần xét các điểm sau.

### 7.1. Không có bộ nhớ nghiệp vụ chung tự động

Hai worker là hai tiến trình riêng. Một biến đếm yêu cầu hoặc cache trong bộ nhớ có thể có giá trị khác nhau giữa chúng. Sau reload, restart hoặc thay phiên bản, giá trị ấy có thể biến mất. Không dùng việc “chạy đúng trên development server một tiến trình” làm bằng chứng rằng thiết kế trạng thái đã đúng khi phát hành.

### 7.2. Tính ngân sách kết nối theo toàn bộ hệ thống

Giả sử một dịch vụ minh họa có hai worker và mỗi worker có pool tối đa bốn kết nối, không có phần mở rộng pool. Riêng dịch vụ này có thể cần tối đa:

```text
2 worker × 4 kết nối/worker = 8 kết nối
```

Nếu chạy ba bản sao giống nhau, phần ngân sách tương ứng thành `3 × 8 = 24` kết nối. Còn phải chừa chỗ cho tác vụ nền, migration, quản trị và giai đoạn phiên bản cũ/mới cùng tồn tại. Đây là phép tính giới hạn cấu hình, không phải khẳng định mọi driver sẽ mở đủ số kết nối ngay khi khởi động.

Do đó, công thức tăng worker chỉ dựa trên số lõi CPU là chưa đủ. Cần xét giới hạn bộ nhớ, lượng kết nối và đặc điểm công việc. Với worker WSGI `sync` trong ví dụ, mỗi worker xử lý một request tại một thời điểm. Với ASGI, một worker có thể điều phối nhiều tác vụ I/O, nhưng lời gọi blocking hoặc xử lý CPU kéo dài vẫn có thể cản trở event loop. Tăng số tác vụ đồng thời không làm cơ sở dữ liệu có thêm năng lực.

### 7.3. Tác vụ nền phải có mô hình sở hữu rõ

Không đặt một scheduler nghiệp vụ vào mỗi web worker rồi mong nó chỉ chạy một bản. Với nhiều worker, mỗi bản có thể tự lên lịch cùng công việc. Với reload, tác vụ trong RAM có thể mất khi tiến trình dừng.

Đối với công việc phải hoàn thành đáng tin cậy, cần một mô hình có hàng đợi hoặc kho trạng thái bền vững, worker công việc riêng và chính sách xử lý lại. Web worker nhận yêu cầu, xác thực và ghi nhận công việc; tiến trình công việc chịu trách nhiệm thực hiện theo thiết kế. Tách này cũng giúp thay phiên bản dịch vụ HTTP mà không mặc định hủy công việc dài.

## 8. Reload khi phát triển khác thay phiên bản khi vận hành

Ở môi trường phát triển, mã nguồn thường là thư mục đang chỉnh sửa. Trong production, nên phát hành một bản đóng gói đã xác định, chẳng hạn gói hoặc image có mã phiên bản và phụ thuộc đã khóa. Không chỉnh sửa trực tiếp mã đang phục vụ rồi chờ file watcher tự phát hiện.

Một luồng phát hành có kiểm soát:

1. Xây dựng bản phát hành từ phiên bản mã và tập phụ thuộc xác định.
2. Kiểm thử, kiểm tra cấu hình và kiểm tra tương thích migration.
3. Cấp cấu hình môi trường, bí mật và quyền tối thiểu cho tiến trình.
4. Khởi động phiên bản mới không có debug/reload.
5. Kiểm tra readiness trước khi chuyển công việc đến phiên bản mới.
6. Ngừng chuyển yêu cầu mới đến phiên bản cũ, cho yêu cầu đang chạy hoàn tất trong giới hạn đã định.
7. Quan sát lỗi, độ trễ và tài nguyên; quay lui theo kế hoạch nếu không đạt tiêu chí.

Một restart có thể dừng rồi chạy lại tiến trình. Graceful restart/shutdown cố gắng cho công việc đang thực hiện kết thúc có kiểm soát. Một đợt thay phiên bản theo lượt còn cần cơ chế phân phối lưu lượng và kiểm tra sức khỏe. Không có từ khóa “reload” nào tự bảo đảm tất cả những việc ấy.

Gunicorn có cơ chế điều khiển bằng signal: `TERM` trên master là yêu cầu dừng có thời gian chờ; `HUP` liên quan đến nạp lại cấu hình và thay worker. Việc nạp mã còn phụ thuộc cấu hình như preload. Đây là thao tác vận hành có chủ đích, khác với bật file watcher. [Nguồn: Gunicorn Signal Handling](https://gunicorn.org/signals/).

### Đồng bộ ngân sách thời gian dừng

Ví dụ thiết kế minh họa: request hợp lệ có thể cần tối đa 12 giây và bước đóng tài nguyên cần thêm khoảng 3 giây. Có thể chọn ngân sách graceful shutdown 20 giây, rồi dành thời gian dừng của nền tảng dài hơn, chẳng hạn 30 giây, để còn khoảng đệm. Các giá trị này phải được kiểm chứng theo ứng dụng và ý nghĩa tùy chọn của máy chủ.

Nếu nền tảng buộc dừng sau 5 giây, cấu hình graceful 20 giây bên trong không giúp hoàn tất công việc 12 giây. Với kết nối kéo dài hoặc công việc không có thời hạn rõ, cần cơ chế giới hạn, thông báo ngắt, nối lại hoặc chuyển công việc sang hàng đợi. Không hứa “không gián đoạn” chỉ vì đã bật một tùy chọn graceful.

## 9. Những phần tối thiểu còn thiếu ngoài lệnh chạy

### Quản lý tiến trình

Chạy dịch vụ dưới tài khoản không có quyền quản trị không cần thiết. Trình quản lý dịch vụ cần có thư mục làm việc, executable của môi trường đúng, cấu hình khởi động và chính sách khởi động lại có khoảng chờ. Nếu ứng dụng lỗi cấu hình rồi thoát liên tục, phải hiển thị lỗi để xử lý, không che bằng vòng lặp restart vô hạn không quan sát.

Khi dùng trình quản lý dịch vụ hoặc container, thường để máy chủ chạy foreground để hệ thống ngoài giám sát được. Không thêm daemon hóa hoặc dấu chạy nền chỉ để terminal hết bị chiếm. Trong container, cần bảo đảm tín hiệu dừng đến đúng tiến trình, thay vì bị lớp shell trung gian giữ lại.

### Ranh giới mạng và proxy

Các ví dụ giữ ứng dụng ở loopback để kiểm tra cục bộ. Khi đưa vào một kiến trúc có reverse proxy, xác định thành phần nào xử lý HTTPS, giới hạn kích thước yêu cầu và thời gian chờ. Nền tảng được quản lý có thể cung cấp các chức năng này, không nhất thiết phải tự cài thêm một proxy.

Không tin các header chuyển tiếp từ mọi nguồn. Chỉ bật xử lý proxy header khi biết proxy nào được quyền cung cấp chúng và đường kết nối có ngăn được nguồn khác bỏ qua proxy hay không. Hai ví dụ Uvicorn tắt proxy header vì chúng được kiểm tra trực tiếp, chưa có proxy. Không bật lại bằng một giá trị tin cậy mọi địa chỉ chỉ để sửa URL chuyển hướng.

### Log và kiểm tra sức khỏe

Cần phân biệt:

- **Access log:** yêu cầu nào đến, mã phản hồi, thời lượng nếu được cấu hình.
- **Error log:** lỗi khởi động, lỗi worker, traceback phía máy chủ.
- **Liveness:** tiến trình có còn hoạt động ở mức được định nghĩa hay không.
- **Readiness:** bản đang chạy có sẵn sàng nhận công việc phù hợp hay không.

Endpoint `/health` ở ví dụ chỉ là kiểm tra nông. Trong ứng dụng có cơ sở dữ liệu, readiness có thể cần kiểm tra phụ thuộc thiết yếu trong thời gian ngắn và có giới hạn. Không đưa mọi phụ thuộc vào liveness theo cách khiến sự cố cơ sở dữ liệu tạo ra một đợt restart hàng loạt không giải quyết được nguyên nhân.

Log nên có thời gian, mức độ, định danh yêu cầu và phiên bản phát hành khi phù hợp. Không ghi token, cookie phiên, mật khẩu hoặc toàn bộ nội dung nhạy cảm. Access log có thể chứa đường dẫn và query string; thiết kế URL và cấu hình thu thập phải tránh đưa bí mật vào đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Sửa tệp nhưng không thấy đổi | Gọi nhầm tiến trình, sai thư mục hoặc tệp không thuộc phạm vi theo dõi; mã mới chưa được import | Đối chiếu điểm vào, thư mục theo dõi và log khởi động; sửa đúng tệp trong dự án cục bộ thay vì bật reload ở production |
| Log khởi tạo xuất hiện nhiều lần và báo cáo bị gửi lặp | Import/startup diễn ra ở các worker hoặc sau reload; tác dụng phụ nghiệp vụ bị thực hiện nhiều lần | Gắn PID/phiên bản vào log; chuyển gửi báo cáo, scheduler và migration sang bước hoặc tiến trình có điều phối riêng |
| `Address already in use` rồi cố dừng mọi tiến trình dùng cổng | Cổng có thể thuộc dịch vụ khác; dừng bừa gây gián đoạn ngoài phạm vi bài | Chỉ dừng máy chủ mẫu do mình khởi chạy; nếu cổng có chủ khác, đổi cổng loopback và URL kiểm tra tương ứng |
| Tắt reload nhưng khách vẫn thấy trang lỗi chi tiết | Reload không điều khiển debug của framework; thông tin nội bộ vẫn có thể bị lộ | Đặt cấu hình debug hiệu lực của framework thành false, kiểm tra đường đọc cấu hình; không dùng `bool("false")` |
| Bản phát hành không tìm thấy module | Sai executable, package hoặc thư mục làm việc; máy chủ không import được điểm vào | Chọn đúng môi trường ảo và thư mục bản phát hành, đối chiếu `module:app`; không gọi development server để né lỗi import |
| Dữ liệu trong RAM lúc có lúc không | Các worker không chia sẻ bộ nhớ nghiệp vụ; reload/restart còn xóa trạng thái của tiến trình | Chuyển trạng thái cần bền vững hoặc dùng chung sang kho phù hợp; không sửa bằng cách chỉ tăng worker |
| Thêm worker làm database hết kết nối | Pool bị nhân theo tiến trình, bản sao và giai đoạn triển khai chồng phiên bản | Tính lại trần kết nối tổng, giảm pool/worker hoặc độ chồng phiên bản trong ngân sách đã thống nhất |
| Có `503` khi bận rồi liên tục nâng giới hạn | Giới hạn đồng thời của máy chủ hoặc lỗi ở proxy; nhận thêm việc có thể làm cạn tài nguyên | Xác định lớp phát sinh phản hồi, kiểm tra log và tài nguyên; chỉ đổi giới hạn sau khi chứng minh còn ngân sách |
| Worker ASGI đứng khi có tác vụ dài | Lời gọi blocking hoặc công việc CPU cản event loop; reload không giải quyết nguyên nhân | Phân loại tác vụ, dùng thư viện I/O bất đồng bộ phù hợp hoặc chuyển công việc dài sang worker công việc có kiểm soát |

Không dùng việc bật debug ở môi trường thật làm bước chẩn đoán mặc định. Ưu tiên log phía máy chủ đã lọc thông tin nhạy cảm và tái hiện trên môi trường phát triển hoặc staging được kiểm soát.

## Bài thực hành

Các bài tập độc lập, tăng dần từ phân loại cấu hình đến thiết kế tổng hợp. Chỉ phân tích dữ kiện giả định, không chạy máy chủ hay tiếp cận hệ thống đang hoạt động. Với bài 1–3, đầu ra là bản trả lời ba ý có giải thích và phương án sửa tương ứng.

### Bài 1. “Tắt reload là đủ”

Một nhóm đang phát triển Django bằng `runserver`. Khi phát hành, họ thêm `--noreload` và đổi `DEBUG=False`, nhưng giữ nguyên máy chủ.

1. Hai thay đổi đó đã tác động đến những trục cấu hình nào?
2. Vì sao kết luận “đã sẵn sàng production” chưa đúng?
3. Cần quyết định thêm những gì trước khi phát hành?

### Bài 2. “Vừa theo dõi mã vừa tăng worker”

Một cấu hình Uvicorn chứa cả `--reload` và `--workers 2`. Trong startup, ứng dụng khởi tạo một scheduler gửi báo cáo định kỳ. Nhóm cho rằng có hai worker để dự phòng nhưng báo cáo vẫn chỉ gửi một lần.

1. Mâu thuẫn trong cấu hình máy chủ là gì?
2. Vì sao chuyển sang hai worker không reload vẫn chưa làm scheduler đúng?
3. Nên đặt trách nhiệm gửi báo cáo ở đâu?

### Bài 3. “Đã có graceful timeout”

Ứng dụng cần tối đa 12 giây để hoàn tất một request hợp lệ. Máy chủ có ngân sách dừng 20 giây, nhưng nền tảng chỉ đợi 5 giây rồi buộc kết thúc tiến trình. Một biến toàn cục đang giữ trạng thái công việc.

1. Thời hạn nào đang quyết định khả năng hoàn tất thực tế?
2. Có thể chỉ tăng timeout ở máy chủ để sửa vấn đề không?
3. Trạng thái công việc cần thay đổi như thế nào?

### Bài 4. Ngân sách kết nối khi bàn giao bản phát hành

Một dịch vụ ASGI có ba bản sao ổn định, hai worker mỗi bản sao. Mỗi worker có pool tối đa `p` kết nối, không có overflow. Database cấp tổng ngân sách 30 kết nối cho dịch vụ cùng phần quản trị; phải dành riêng sáu kết nối cho quản trị và công việc ngoài web. Chính sách rollout chỉ cho phép tối đa bốn bản sao web cùng tồn tại.

1. Tính số nguyên `p` lớn nhất không vượt ngân sách ở đỉnh rollout và tổng kết nối tại trạng thái ổn định.
2. Nếu đổi sang khởi động cả ba bản mới trước khi dừng ba bản cũ, cấu hình pool vừa chọn có còn hợp lệ không? Tính tổng để chứng minh.
3. Viết bản bàn giao năm dòng: giao diện/điểm vào ASGI, reload/debug, bind và proxy, giới hạn worker/pool/rollout, thời hạn dừng. Biết request tối đa 12 giây, đóng tài nguyên ba giây, graceful 20 giây và nền tảng chờ 30 giây. Chỉ dùng loopback và không giả định có proxy.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1:** `--noreload` tắt theo dõi mã; `DEBUG=False` thay hành vi debug của ứng dụng. Chúng chưa thay development server bằng máy chủ WSGI/ASGI phù hợp. Còn phải chọn điểm vào, máy chủ, quản lý tiến trình, cấu hình an toàn, phụ thuộc, tài nguyên, log và cách cập nhật. Bật/tắt một tính năng không thay đổi toàn bộ hợp đồng vận hành.

**Bài 2:** Uvicorn không hỗ trợ kết hợp hai chế độ này theo tài liệu. Cần tách lệnh phát triển có reload khỏi lệnh vận hành có worker. Khi có nhiều worker, startup có thể chạy trong từng worker; scheduler nhúng vì thế không có quyền sở hữu duy nhất cho cả hệ thống. Chuyển lịch và xử lý báo cáo sang thành phần được điều phối riêng, có trạng thái và chống xử lý lặp theo yêu cầu nghiệp vụ.

**Bài 3:** Nền tảng buộc kết thúc sau 5 giây nên ngân sách bên trong dài hơn không có cơ hội được sử dụng hết. Cần phối hợp thời hạn giữa ứng dụng, máy chủ và nền tảng, đồng thời có chính sách xử lý công việc vượt hạn. Biến toàn cục không giữ được trạng thái khi tiến trình bị thay thế; công việc quan trọng phải có trạng thái bền vững và cơ chế tiếp tục hoặc thử lại phù hợp.

**Bài 4:** Phần web được dùng `30 - 6 = 24` kết nối. Đỉnh rollout có `4 × 2 = 8` worker nên `p = floor(24 / 8) = 3`. Tổng tại đỉnh là `4 × 2 × 3 + 6 = 30`; tổng ổn định là `3 × 2 × 3 + 6 = 24`. Nếu cùng tồn tại sáu bản sao, tổng thành `6 × 2 × 3 + 6 = 42 > 30`, nên không được áp dụng chính sách rollout đó với pool này. Giữ tối đa bốn bản sao cùng tồn tại là một phần của cấu hình đã nghiệm thu, không chỉ là lựa chọn triển khai tùy ý.

Bản bàn giao mẫu:

1. ASGI, điểm vào `demo_asgi:app`, dùng môi trường và phụ thuộc đã khóa.
2. Không có reload; ứng dụng đặt `debug=False`, không chỉ đổi mức log máy chủ.
3. Bind `127.0.0.1:8000`, `--no-proxy-headers` vì không có proxy trong kịch bản.
4. Hai worker/bản sao, pool tối đa ba/worker, không overflow; tối đa bốn bản sao cùng tồn tại, dành sáu kết nối ngoài web.
5. Graceful 20 giây, nền tảng 30 giây; ngân sách request và đóng tài nguyên là `12 + 3 = 15 < 20 < 30`, có đệm nhưng vẫn cần kiểm chứng trình tự dừng và kế hoạch xử lý vượt hạn.

</details>

## Câu hỏi tự kiểm tra

1. Có thể suy ra một ứng dụng là ASGI chỉ vì nó được chạy trong production không? Vì sao?
2. Một endpoint `/health` trả `200` đã chứng minh readiness của ứng dụng có database chưa?
3. Tại sao chỉ gán `APP_DEBUG=false` trong môi trường chưa chắc đã tắt debug?
4. Nếu sửa tệp không thuộc tập được watcher theo dõi, có thể trông chờ reload không?
5. Vì sao mức log `debug` của máy chủ và debug của framework phải được kiểm tra riêng?
6. Tại sao graceful shutdown không tự bảo đảm kết nối WebSocket không gián đoạn?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Không. WSGI/ASGI là giao diện gọi giữa server và ứng dụng; môi trường phát hành không quyết định giao diện đó. Phải kiểm tra điểm vào và máy chủ tương thích.
2. Chưa. Endpoint mẫu chỉ trả JSON cố định, không kiểm tra phụ thuộc; readiness phải phản ánh khả năng nhận công việc thực tế bằng kiểm tra hữu hạn phù hợp.
3. Ứng dụng phải đọc biến, phân tích boolean và truyền giá trị vào cấu hình framework. Chuỗi khác rỗng đưa qua `bool()` còn cho kết quả true, dù nội dung là `"false"`.
4. Không. Watcher chỉ phản ứng với phạm vi và loại tệp đã cấu hình theo công cụ/phiên bản; cần kiểm tra log và chính sách theo dõi thay vì giả định mọi thay đổi đều được nạp.
5. Mức log điều khiển thông tin được ghi bởi máy chủ; debug framework có thể thay đổi phản hồi lỗi cho khách. Đổi một giá trị không bảo đảm giá trị còn lại an toàn và log vẫn phải được lọc bí mật.
6. Kết nối kéo dài có thể vượt ngân sách dừng hoặc bị kết thúc khi thay worker. Cần chính sách thông báo ngắt, nối lại và lưu trạng thái nếu nghiệp vụ yêu cầu, không chỉ một timeout.

</details>

## Checklist trước khi xuất bản

- [ ] Đối tượng ứng dụng và máy chủ/worker cùng giao diện WSGI hoặc ASGI; điểm vào import được trong môi trường bản phát hành.
- [ ] Lệnh vận hành không dùng `flask run` hoặc `runserver`, không chứa reload/file watcher.
- [ ] Debug hiệu lực của framework là false; giá trị boolean sai và cấu hình bắt buộc bị thiếu làm khởi động thất bại rõ ràng.
- [ ] Phụ thuộc được khóa và các cờ đã đối chiếu đúng phiên bản máy chủ; không sao chép worker ASGI đã bị ngừng khuyến nghị từ hướng dẫn cũ.
- [ ] Ví dụ chỉ bind loopback; nếu có proxy ở thiết kế thật, nguồn được tin cậy và trách nhiệm HTTPS được ghi rõ, không tin mọi nguồn.
- [ ] Import/startup không tự thực hiện migration hoặc công việc nghiệp vụ phải chạy một lần cho toàn hệ thống.
- [ ] Trần kết nối đã tính cả worker, bản sao, thời gian chồng phiên bản và phần dự phòng ngoài web.
- [ ] Thời hạn request, đóng tài nguyên, graceful shutdown và thời gian dừng nền tảng khớp nhau; có cách xử lý công việc vượt hạn.
- [ ] Trình quản lý tiến trình nhận được tín hiệu dừng, thu log và hiển thị lỗi khởi động; log không chứa token, cookie hoặc mật khẩu.
- [ ] Phân biệt kiểm tra HTTP nông với readiness; có tiêu chí quan sát bản mới và quay lui, không coi một phản hồi `200` là đủ.

## Tổng kết: Quy tắc ghi nhớ trước khi phát hành

- Chọn đúng giao diện WSGI/ASGI và máy chủ tương thích với phiên bản phụ thuộc đã khóa.
- Dùng reload cho vòng lặp sửa mã, không dùng nó thay quy trình phát hành.
- Tắt debug riêng ở framework; đừng suy ra từ việc tắt reload hay đổi mức log.
- Không đặt migration, scheduler hoặc hành động nghiệp vụ một lần ở import/startup của mọi web worker.
- Tính tài nguyên cho toàn bộ worker và bản sao, không chỉ một tiến trình.
- Giữ cấu hình mạng tối thiểu cần thiết; chỉ tin proxy đã xác định.
- Quản lý tiến trình, readiness, log, thời hạn dừng và quay lui như những phần của sản phẩm.

Điểm cốt lõi không phải nhớ một dòng lệnh “chuẩn production”. Đó là hiểu mỗi thành phần chịu trách nhiệm gì và kiểm chứng cấu hình hiệu lực của bản phát hành. Một dịch vụ Python đáng tin cậy là kết quả của cả ứng dụng, máy chủ và quy trình vận hành cùng được thiết kế đúng.

## Tài liệu tham khảo

- [Flask — Deploying to Production](https://flask.palletsprojects.com/en/stable/deploying/): Tra ranh giới development/production, giao diện WSGI và lựa chọn máy chủ triển khai; nhánh stable hiện hiển thị 3.1.x.
- [Uvicorn — Settings](https://uvicorn.dev/settings/): Tra phạm vi reload, xung đột reload/workers, nguồn cấu hình, bind, proxy header và giới hạn tài nguyên; đối chiếu đúng phiên bản dự án.
- [Uvicorn — Deployment](https://uvicorn.dev/deployment/): Tra cách chạy bằng Python, quản lý worker và cảnh báo thay module `uvicorn.workers` đã deprecated bằng gói `uvicorn-worker` khi chọn phương án tương ứng.
- [Gunicorn — Settings](https://gunicorn.org/reference/settings/): Tra worker class, log, timeout và graceful timeout, tránh áp cùng một cách hiểu timeout cho mọi loại worker.
- [Django 5.2 — Deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/): Tra `DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS` và phạm vi kiểm tra của `check --deploy`.
- [ASGI — Lifespan Protocol](https://asgi.readthedocs.io/en/latest/specs/lifespan.html): Tra đặc tả lifespan 2.0, vòng đời theo event loop và khởi tạo/đóng tài nguyên khi có nhiều tiến trình.
