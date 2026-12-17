# Quản lý connection pool, timeout và giới hạn số kết nối

> **Trọng tâm bài học:** Tính ngân sách kết nối trên mọi pool và phân biệt thời gian chờ mượn với thời gian mở kết nối, chạy câu lệnh và deadline nghiệp vụ. **Nguyên tắc cốt lõi:** Mỗi lượt mượn phải có chủ sở hữu và đường hoàn trả ở cả nhánh thành công lẫn ngoại lệ; không dùng pool hoặc retry vô hạn để che việc giữ tài nguyên quá lâu.

## Mục tiêu học tập

- Phân biệt pool, lượt mượn, Session và transaction theo trách nhiệm và vòng đời.
- Tính trần kết nối của nhiều tiến trình, bản sao và phần chạy chồng khi phát hành.
- Phân loại timeout theo vị trí chờ và kiểm tra ngân sách thời gian còn lại của một request.
- Kiểm chứng bằng mock rằng pool từ chối lượt mượn vượt trần và hoàn trả tài nguyên sau ngoại lệ.
- Chọn tín hiệu đo để phân biệt giữ kết nối lâu, rò rỉ lượt mượn và thiếu ngân sách dung lượng.

Một ứng dụng Python có thể chạy đúng khi chỉ có một người dùng nhưng vẫn dừng phục vụ khi nhiều tác vụ cùng cần cơ sở dữ liệu. Nguyên nhân không nhất thiết là thiếu máy chủ web: các kết nối có thể đang bị giữ quá lâu, hàng đợi mượn kết nối không có giới hạn phù hợp, hoặc tổng số pool của mọi tiến trình đã vượt ngân sách của cơ sở dữ liệu.

Trong chương **Kết nối cơ sở dữ liệu**, bài này tập trung vào ba quyết định đi cùng nhau: tái sử dụng kết nối như thế nào, chờ trong bao lâu và cho phép bao nhiêu công việc dùng cơ sở dữ liệu đồng thời. Các quyết định này áp dụng cho công cụ dòng lệnh, API web chạy bằng WSGI hoặc ASGI và worker xử lý tác vụ nền. Mục tiêu là giữ tài nguyên có giới hạn, hoàn trả đúng vòng đời và thất bại có kiểm soát khi không còn khả năng phục vụ.

Các số liệu trong bài đều là giả định học tập. Ví dụ Python sử dụng đối tượng kết nối giả trong bộ nhớ, không có địa chỉ máy chủ, tài khoản hay truy vấn tới hệ thống thật.

## 1. Pool quản lý quyền mượn kết nối

### Kết nối vật lý và lượt mượn

Kết nối vật lý là kênh giao tiếp giữa driver Python và cơ sở dữ liệu. Thiết lập kênh này có thể bao gồm tạo socket, xác thực và khởi tạo trạng thái phiên. Nếu đóng rồi mở lại cho từng thao tác nhỏ, ứng dụng lặp lại những chi phí đó.

Connection pool giữ một tập kết nối để tái sử dụng. Mỗi đơn vị công việc mượn một kết nối, dùng trong một khoảng thời gian ngắn rồi trả lại. Có thể hình dung vòng đời như sau:

```mermaid
flowchart TD
    A["Công việc cần dữ liệu"] --> B{"Pool có kết nối rảnh?"}
    B -->|Có| E["Nhận lượt mượn"]
    B -->|Không| C{"Còn quyền tạo kết nối?"}
    C -->|Có| D["Tạo kết nối vật lý"]
    D --> E
    C -->|Không| F["Chờ lượt mượn có giới hạn"]
    F -->|Có chỗ trước hạn| E
    F -->|Hết hạn| G["Báo bận có kiểm soát"]
    E --> H["Thực hiện công việc"]
    H -->|Thành công hoặc ngoại lệ| I["Commit hoặc rollback phù hợp"]
    I --> J["Dọn tài nguyên và trả về pool"]
```

Thời gian từ lúc nhận đến lúc trả gọi là **thời gian giữ kết nối**. Nó gồm thời gian chạy SQL, đợi khóa, đọc kết quả và cả thời gian ứng dụng vô tình làm việc khác trong lúc vẫn giữ kết nối.

Một kết nối đang rảnh trong pool và một kết nối đang được ứng dụng giữ nhưng không chạy SQL là hai trạng thái khác nhau. Trường hợp thứ hai vẫn chiếm một lượt mượn. Cơ sở dữ liệu có thể báo kết nối đang idle trong khi pool không còn chỗ cho công việc tiếp theo.

### Tách các cấp vòng đời

| Thành phần | Phạm vi nên xác định rõ | Trách nhiệm chính |
|---|---|---|
| Pool hoặc engine quản lý pool | Thường theo tiến trình ứng dụng và cấu hình đích dữ liệu | Tạo, tái sử dụng, giới hạn và thay kết nối hỏng |
| Connection đang mượn | Một đoạn công việc cần truy cập dữ liệu | Cung cấp kênh thực thi và được trả đúng hạn |
| Transaction | Một đơn vị thay đổi cần tính nguyên tử | Commit khi thành công, rollback khi thất bại |
| Session của ORM | Một đơn vị công việc theo quy ước của ORM | Theo dõi đối tượng và giao dịch; không thay thế pool |

Đóng đối tượng đại diện cho lượt mượn thường có nghĩa là trả tài nguyên cho pool, không phải luôn đóng kết nối vật lý. Đóng pool lại là thao tác vòng đời ứng dụng, không nên làm sau mỗi truy vấn.

Không dùng một Session toàn cục làm nơi chứa trạng thái cho mọi request. Với xử lý bất đồng bộ, mỗi tác vụ đồng thời cần phạm vi Session riêng; `AsyncSession` không phải đối tượng để nhiều tác vụ cùng sửa đổi tùy ý. Xem quy tắc này trong [tài liệu AsyncSession và tác vụ đồng thời](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html#using-asyncsession-with-concurrent-tasks).

## 2. Tính giới hạn cho toàn hệ thống, không chỉ một pool

### Trần cục bộ và ngân sách chung

Giả sử một pool có hai tham số:

- `P`: số kết nối có thể được giữ lại để tái sử dụng.
- `O`: số kết nối bổ sung được phép mượn vượt `P`.

Với một pool hữu hạn kiểu QueuePool, trần số kết nối được mượn cùng lúc là:

```text
C_pool_max = P + O
```

Đây là trần, không phải số kết nối được tạo ngay lúc khởi động. Pool có thể mở dần theo nhu cầu. Khi tính an toàn dung lượng, phải dùng trần đã cho phép, thay vì chỉ dùng số kết nối đang thấy ở một thời điểm yên tĩnh.

Mỗi tiến trình có thể sở hữu pool riêng. Nếu cùng một cấu hình được dùng bởi `R` bản sao ứng dụng, mỗi bản sao có `W` tiến trình:

```text
C_web_max = R × W × (P + O)
```

Nếu có nhiều engine, nhóm worker, công cụ quản trị hoặc ứng dụng khác, tính tổng riêng từng nhóm:

```text
Tổng ngân sách đã cấp = Σ (số pool của nhóm × trần mỗi pool)

Tổng ngân sách đã cấp + phần dự phòng <= giới hạn kết nối cho phép
```

Giới hạn cho phép cần tính cả hạn mức theo tài khoản, cơ sở dữ liệu, proxy và dịch vụ được quản lý nếu có. Nếu đi qua proxy pool, số kết nối phía ứng dụng và số phiên phía cơ sở dữ liệu không nhất thiết bằng nhau. Khi đó cần kiểm tra ngân sách ở từng chặng, thay vì bỏ qua một tầng.

### Ví dụ triển khai có phần chạy chồng

Một cơ sở dữ liệu giả định cho phép tối đa 120 kết nối. Nhóm vận hành dành 20 kết nối dự phòng và đã cấp 20 kết nối cho các dịch vụ khác. Phần dành cho ứng dụng đang thiết kế là:

```text
B_app = 120 - 20 - 20 = 80 kết nối
```

Ứng dụng thường chạy 4 bản sao, mỗi bản sao có 2 tiến trình web. Trong khi phát hành phiên bản mới, hệ thống có thể tạm chạy tổng cộng 6 bản sao cũ và mới. Như vậy cần tính tối đa 12 pool, không phải 8 pool.

| Cấu hình mỗi pool | Trần mỗi pool | Khi có 12 pool | So với ngân sách 80 |
|---|---:|---:|---|
| `P = 8`, `O = 2` | 10 | 120 | Vượt 40 |
| `P = 5`, `O = 1` | 6 | 72 | Còn 8 trong phần ứng dụng được cấp |

Phép chia `80 / 12` cho thấy mỗi pool chỉ có thể nhận trần nguyên tối đa là 6 nếu chia đều. Chọn `P = 5`, `O = 1` thỏa ngân sách kết nối nhưng **chưa chứng minh đủ hiệu năng**. Vẫn phải xem độ trễ và thời gian giữ kết nối của nghiệp vụ.

Nếu thêm một nhóm worker nền, phải cấp ngân sách cho nhóm đó rồi tính lại. Không âm thầm dùng chung 8 kết nối còn lại như thể chúng chưa được dành cho tình huống dự phòng nào. Autoscaling tiến trình và thay đổi số worker của máy chủ WSGI/ASGI cũng là thay đổi ngân sách kết nối.

### Nhu cầu chịu ảnh hưởng bởi thời gian giữ

Với một luồng công việc ổn định, có thể dùng ước lượng ban đầu:

```text
Số kết nối được giữ trung bình ≈ số lượt mượn mỗi giây × thời gian giữ trung bình
```

Ví dụ tổng ứng dụng có 20 lượt mượn mỗi giây, mỗi lượt giữ trung bình 0,05 giây, thì mức sử dụng trung bình xấp xỉ 1 kết nối. Nếu cùng lượng công việc đó nhưng giữ kết nối 0,5 giây để chờ một bước xử lý không liên quan, mức trung bình trở thành 10.

Ước lượng này dùng lượt mượn, không mặc nhiên dùng số request HTTP: một request có thể không truy cập dữ liệu hoặc mượn nhiều lần. Giá trị trung bình cũng không mô tả các đợt công việc đến cùng lúc, truy vấn chậm hay phân phối không đều giữa tiến trình. Vì vậy không lấy kết quả trung bình làm cấu hình trần duy nhất.

Tăng pool không sửa được kết nối bị quên trả. Nó cũng có thể làm nhiều giao dịch cùng tranh CPU, I/O hoặc khóa hơn. Ưu tiên rút ngắn thời gian giữ và xác định nút thắt trước khi tăng quyền truy cập đồng thời.

## 3. Phân biệt timeout theo vị trí chờ

Từ “timeout” không đủ để biết cần sửa cấu hình nào. Một thao tác có thể đi qua nhiều giai đoạn, mỗi giai đoạn có cơ chế dừng khác nhau.

| Loại giới hạn | Phần thời gian được kiểm soát | Không nên nhầm với |
|---|---|---|
| Pool checkout timeout | Chờ một lượt mượn khi pool đã hết chỗ | Thời gian chạy truy vấn |
| Connect timeout của driver | Thiết lập một kết nối vật lý mới theo khả năng driver | Chờ pool hoặc deadline toàn request |
| Statement/query timeout | Thực thi một câu lệnh theo cơ chế cơ sở dữ liệu/driver | Tổng thời gian của nhiều câu lệnh và xử lý Python |
| Lock timeout | Chờ lấy khóa | Mọi dạng truy vấn chậm |
| Idle-in-transaction timeout | Phiên để giao dịch mở nhưng không hoạt động | Kết nối rảnh đã trả về pool |
| Deadline nghiệp vụ | Tổng thời gian cho phép của một request hoặc tác vụ | Một tham số duy nhất tự động hủy mọi lớp phía dưới |

Ví dụ PostgreSQL có `statement_timeout`, `lock_timeout` và `idle_in_transaction_session_timeout` với phạm vi khác nhau. Hai loại đầu hủy câu lệnh trong điều kiện tương ứng; loại cuối chấm dứt phiên idle trong giao dịch. Đơn vị và giá trị vô hiệu hóa phải được kiểm tra theo hệ quản trị. Xem [các timeout phía PostgreSQL](https://www.postgresql.org/docs/current/runtime-config-client.html).

### Xây ngân sách thời gian từ ngoài vào trong

Giả sử một API giả định có deadline 2 giây và chỉ có một câu lệnh trong nhánh dữ liệu này. Nhóm phát triển tạm chia ngân sách:

| Hạng mục | Phần được dành |
|---|---:|
| Xử lý ngoài cơ sở dữ liệu | 400 ms |
| Chờ pool | 150 ms |
| Tạo kết nối mới nếu cần | 300 ms |
| Câu lệnh cơ sở dữ liệu | 800 ms |
| Dọn dẹp và chuẩn bị phản hồi | 150 ms |
| Tổng kế hoạch | 1.800 ms |
| Khoảng đệm so với deadline 2 giây | 200 ms |

Đây là kế hoạch thiết kế, không phải bảo đảm rằng mọi thao tác của driver đều dừng chính xác tại mốc đã đặt. Hãy xác minh lớp nào thực sự hỗ trợ hủy và lớp nào chỉ báo lỗi cho bên gọi. Việc tạo kết nối chỉ xảy ra khi cần, nhưng vẫn phải có chỗ trong ngân sách cho nhánh này.

Nếu nhánh khác chạy ba câu lệnh, giới hạn 800 ms cho **mỗi** câu lệnh không giới hạn cả nhánh ở 800 ms. Cần theo dõi deadline còn lại và không bắt đầu bước mới khi không còn đủ thời gian cho bước đó cùng phần dọn dẹp. Khi đo khoảng thời gian trong Python, dùng đồng hồ đơn điệu như `time.monotonic()` thay vì giờ lịch có thể bị điều chỉnh.

Pool timeout không nhất thiết bao trùm thời gian driver đang mở kết nối hoặc đang kiểm tra kết nối. Không suy ra “toàn bộ thao tác lấy kết nối tối đa 150 ms” chỉ từ tham số chờ pool.

### Timeout không chứng minh công việc chưa xảy ra

Nếu bên gọi hết thời gian chờ, cơ sở dữ liệu có thể vẫn đang xử lý. Khi mất kết nối trong lúc commit, ứng dụng có thể không biết thay đổi đã được xác nhận hay chưa. Vì vậy:

1. Kết thúc hoặc vô hiệu hóa tài nguyên theo hợp đồng của thư viện trước khi tái sử dụng.
2. Rollback giao dịch lỗi nếu kết nối vẫn dùng được và thư viện yêu cầu.
3. Không tự động chạy lại thao tác ghi chỉ vì bắt gặp một lỗi timeout chung.
4. Chỉ retry khi đã phân loại lỗi, có tính lặp an toàn hoặc khóa nghiệp vụ chống ghi trùng, còn deadline và còn ngân sách số lần thử.

Retry cũng là công việc mới phải dùng kết nối. Một vòng lặp thử lại ngay lập tức khi pool đang đầy chỉ kéo dài tình trạng thiếu chỗ. Trong ứng dụng web, có thể trả một lỗi tạm thời có kiểm soát; với tác vụ nền, có thể hẹn lại theo chính sách hữu hạn. Không đẩy việc chờ vô hạn từ pool sang một hàng đợi khác.

## 4. Ánh xạ sang cấu hình Python có chủ đích

### Ví dụ tham số SQLAlchemy 2.x

Đoạn dưới chỉ là dữ liệu cấu hình minh họa cho engine sử dụng QueuePool. Nó không tạo engine hay kết nối tới cơ sở dữ liệu:

```python
POOL_POLICY = {
    "pool_size": 5,
    "max_overflow": 1,
    "pool_timeout": 0.15,   # giây chờ khi pool hết chỗ
    "pool_pre_ping": True,
    "pool_recycle": 1200,   # tuổi kết nối, không phải query timeout
}
```

`pool_size` là mức giữ lại; `max_overflow` cấp phần vượt. `pool_timeout` đo thời gian chờ chỗ của QueuePool. `pool_pre_ping` kiểm tra kết nối khi mượn; `pool_recycle` thay kết nối quá tuổi khi checkout, không ngắt câu lệnh đang chạy. Tên tham số này thuộc cấu hình engine, không phải cấu hình driver. Xem [Engine Configuration](https://docs.sqlalchemy.org/en/20/core/engines.html).

Không dùng 1.200 giây như con số mặc định cho mọi nơi. Tuổi kết nối thích hợp phụ thuộc chính sách hạ tầng và chi phí thiết lập. Ping thành công cũng không bảo đảm kết nối sẽ không đứt ở câu lệnh kế tiếp.

Trong QueuePool, `pool_size = 0` không có nghĩa là tắt pool; `max_overflow = -1` bỏ giới hạn overflow. Không dùng hai giá trị này như cách sửa hết chỗ trong thiết kế cần trần hữu hạn. Nếu không muốn tái sử dụng kết nối, chọn cơ chế như `NullPool` và vẫn giới hạn số công việc đồng thời ở tầng ứng dụng. Xem [cấu hình QueuePool](https://docs.sqlalchemy.org/en/20/core/pooling.html#sqlalchemy.pool.QueuePool).

Không truyền mọi timeout vào cùng một từ điển và mong thư viện tự hiểu. Tham số mở kết nối phụ thuộc driver; timeout câu lệnh phụ thuộc cơ sở dữ liệu và cách cấu hình phiên/giao dịch. Khi đổi từ driver đồng bộ sang bất đồng bộ, cần ánh xạ lại từng cơ chế, không chỉ giữ nguyên tên biến.

### Một chủ sở hữu pool rõ ràng

Nếu SQLAlchemy đã quản lý pool, không thêm một pool của driver bên dưới chỉ vì cả hai đều có sẵn. Pool lồng nhau tạo thêm nơi xếp hàng, làm khó đo thời gian chờ và khó dự đoán giới hạn thực. Nếu chủ động dùng nhiều tầng, phải chỉ rõ tầng nào chịu trách nhiệm giới hạn và hủy công việc.

Máy chủ ASGI không làm cơ sở dữ liệu có thêm dung lượng. Nhiều coroutine có thể cùng chờ một tập kết nối nhỏ. Với SQLAlchemy asyncio, dùng engine/driver tương thích thay vì đưa QueuePool đồng bộ vào event loop. Không đưa lời gọi driver đồng bộ gây chặn vào đường xử lý bất đồng bộ chỉ bằng cách thêm `async def`. Quy tắc chọn pool tương thích được mô tả trong [các lỗi pool và asyncio của SQLAlchemy](https://docs.sqlalchemy.org/en/20/errors.html#pool-class-cannot-be-used-with-asyncio-engine-or-vice-versa).

## 5. Sản phẩm mẫu: quan sát checkout, timeout và trả kết nối bằng mock

Ví dụ sau dành cho Python có SQLAlchemy 2.x. Nó dùng `QueuePool` trực tiếp để làm rõ cơ chế mượn/trả; ứng dụng thật thường thao tác qua engine hoặc ORM. Đối tượng giả chỉ có phần giao diện cần cho ví dụ, không phải driver DB-API đầy đủ và không kiểm chứng hành vi giao dịch của cơ sở dữ liệu.

Pool có đúng một chỗ và không cho overflow. Khi giữ chỗ đó, chương trình thử mượn thêm đúng một lần để quan sát ngoại lệ. Không tạo luồng, không gửi lưu lượng mạng và không sử dụng SQL.

**Đầu vào:** `pool_size=1`, `max_overflow=0`, thời gian chờ 0,02 giây; kết nối giả có mã tăng dần và cờ `closed`. **Đầu ra cần đạt:** từ chối lượt mượn thứ hai khi chỗ duy nhất đang bận, tái sử dụng kết nối sau khi trả, rồi chứng minh ngoại lệ nghiệp vụ không để lại lượt mượn. Lưu đoạn hoàn chỉnh dưới đây thành một chương trình riêng nếu muốn thực hành trong môi trường học tập đã có SQLAlchemy 2.x.

```python
from contextlib import contextmanager
from itertools import count

from sqlalchemy.exc import TimeoutError as PoolTimeout
from sqlalchemy.pool import QueuePool


ids = count(1)


class MockConnection:
    def __init__(self):
        self.connection_id = next(ids)
        self.closed = False

    def rollback(self):
        # Pool dùng thao tác này để reset khi hoàn trả.
        if self.closed:
            raise RuntimeError("Kết nối giả đã đóng")

    def close(self):
        self.closed = True


pool = QueuePool(
    creator=MockConnection,
    pool_size=1,
    max_overflow=0,
    timeout=0.02,  # QueuePool trực tiếp dùng tên timeout, đơn vị giây.
    reset_on_return="rollback",
)


@contextmanager
def borrowed_connection():
    lease = pool.connect()
    try:
        yield lease
    finally:
        lease.close()  # Trả lượt mượn, kể cả khi phần thân ném lỗi.


try:
    with borrowed_connection() as first:
        first_id = first.dbapi_connection.connection_id
        try:
            unexpected = pool.connect()
        except PoolTimeout:
            print("Đã từ chối lượt mượn thứ hai sau thời gian chờ hữu hạn")
        else:
            unexpected.close()
            raise AssertionError("Pool một chỗ không được cấp thêm lượt mượn")

    with borrowed_connection() as second:
        assert second.dbapi_connection.connection_id == first_id
        print("Đã tái sử dụng kết nối giả sau khi hoàn trả")

    try:
        with borrowed_connection():
            raise ValueError("Lỗi nghiệp vụ mô phỏng")
    except ValueError:
        pass

    assert pool.checkedout() == 0
    print("Không còn lượt mượn bị giữ sau nhánh lỗi")
finally:
    pool.dispose()
```

Kết quả in ra khi mọi kiểm tra đạt:

```text
Đã từ chối lượt mượn thứ hai sau thời gian chờ hữu hạn
Đã tái sử dụng kết nối giả sau khi hoàn trả
Không còn lượt mượn bị giữ sau nhánh lỗi
```

Ba lựa chọn thiết kế:

1. **Dùng mock và một chỗ hữu hạn:** cô lập cơ chế checkout/checkin, tạo được nhánh hết chỗ mà không cần cơ sở dữ liệu hoặc tải đồng thời.
2. **Tập trung quyền hoàn trả trong context manager:** `finally` đóng lượt mượn ở cả nhánh bình thường và `ValueError`; phần xử lý nghiệp vụ không phải nhớ thêm lệnh trả ở từng nhánh.
3. **Kiểm tra mã kết nối và số lượt mượn:** mã không đổi chứng minh việc tái sử dụng trong kịch bản này, còn `checkedout() == 0` kiểm tra không giữ sót tài nguyên. `dispose()` chỉ chạy sau các phạm vi mượn để đóng tài nguyên rảnh khi chương trình kết thúc.

**Nhánh biên:** lần mượn thứ hai bắt buộc nhận `PoolTimeout`; nếu bất ngờ mượn được, chương trình đóng lượt đó trước khi báo `AssertionError`. **Nhánh ngoại lệ nghiệp vụ:** `ValueError` được mô phỏng sau khi đã mượn, rồi đường `finally` hoàn trả trước khi kiểm tra số lượt còn giữ. Không biến hai nhánh này thành vòng retry.

Ba điều cần quan sát:

- Lượt mượn thứ hai không vượt trần một chỗ. Việc chờ chỉ diễn ra trong khoảng ngắn đã cấu hình; hệ điều hành có thể làm thời gian thực tế lệch đôi chút.
- Sau `lease.close()`, lượt mượn sau nhận lại cùng mã kết nối giả. Hoàn trả không đồng nghĩa với đóng vật lý.
- Ngoại lệ nghiệp vụ không bỏ qua `finally`; sau nhánh lỗi, số lượt mượn còn giữ bằng không.

`reset_on_return="rollback"` là cơ chế an toàn cho trạng thái giao dịch, không phải lệnh commit và cũng không cam kết xóa mọi trạng thái phiên đặc thù. Trong ví dụ, `rollback()` không thay đổi dữ liệu vì không có dữ liệu thật. Cách sử dụng pool trực tiếp và hợp đồng hoàn trả được mô tả tại [Constructing a Pool](https://docs.sqlalchemy.org/en/20/core/pooling.html#constructing-a-pool).

Không bật pre-ping trên mock này để suy luận về kết nối mạng: đối tượng giả không triển khai giao thức ping của một dialect. Ví dụ cũng không đo hiệu năng, không thử driver, không kiểm tra timeout của câu lệnh và không thay cho kiểm thử tích hợp.

## 6. Giữ kết nối ngắn và dọn dẹp đúng thứ tự

### Trong request web

Luồng xử lý nên đưa những bước không cần dữ liệu ra ngoài đoạn đang giữ kết nối, nếu điều đó không phá vỡ tính nhất quán nghiệp vụ:

```text
Kiểm tra đầu vào, chuẩn bị dữ liệu
    -> mượn kết nối
    -> bắt đầu giao dịch theo nhu cầu
    -> đọc/ghi cần thiết
    -> commit hoặc rollback
    -> đóng cursor/kết quả và trả kết nối
    -> xử lý phản hồi không cần dữ liệu
```

Không giữ giao dịch mở trong lúc chờ người dùng xác nhận, đợi một API khác hoặc dựng một tệp lớn không cần truy cập dữ liệu. Nếu cần tính nhất quán giữa dữ liệu đọc và ghi, thiết kế khóa, phiên bản bản ghi hoặc giao dịch thích hợp; không đơn giản đưa mọi thứ ra ngoài giao dịch rồi chấp nhận cập nhật sai.

Đóng kết quả/cursor cũng quan trọng. Một kết quả streaming chưa đọc hết có thể làm kết nối còn bận. Nếu trả luồng dữ liệu cho bên gọi chậm, phải quyết định rõ thời gian tối đa được phép giữ tài nguyên, giới hạn kích thước hoặc chia trang. Không trả đối tượng cần lazy-load ORM ra ngoài khi Session đã đóng rồi mở kết nối mới ngoài dự kiến để “sửa” lỗi.

### Trong CLI và worker nền

- **CLI ngắn:** vòng đời pool kết thúc cùng chương trình, nhưng vẫn dùng cấu trúc dọn dẹp rõ ràng. Với ít thao tác, một kết nối được quản lý tốt có thể đơn giản hơn một pool lớn.
- **Worker nền:** chia công việc thành đơn vị giao dịch có kích thước hợp lý. Không giữ một kết nối xuyên suốt thời gian worker ngủ đợi công việc mới.
- **Xử lý theo lô:** có thể trả kết nối giữa các lô nếu nghiệp vụ cho phép. Cần cơ chế ghi nhận tiến độ hoặc chống xử lý trùng, không dựa vào một giao dịch vô hạn.
- **Tác vụ song song:** giới hạn số tác vụ đi vào phần cơ sở dữ liệu. Một hàng đợi công việc dài không phải lý do tăng vô hạn số lượt mượn.

Không dựa vào bộ thu gom rác để trả kết nối đúng lúc. Khi dùng context manager của một thư viện thật, xác minh nó kết thúc giao dịch, đóng kết nối hay chỉ làm một trong hai việc. Không suy luận rằng mọi cú pháp `with connection:` đều có cùng hợp đồng.

### Khi khởi động lại hoặc phát hành

Ngừng nhận công việc mới, cho công việc đang chạy một thời hạn hoàn tất, dọn tài nguyên rồi đóng pool. `dispose()` không phải nút cưỡng chế thu hồi ngay mọi kết nối đang được mượn. Shutdown phải biết những công việc nào vẫn giữ kết nối và có chính sách khi hết thời hạn chờ.

Không chia sẻ kết nối đã mở cho tiến trình con qua `fork`. Một lựa chọn dễ lý giải là khởi tạo pool trong vòng đời của từng tiến trình con, không mượn kết nối ở tiến trình cha rồi chuyển xuống. Xem [pool và multiprocessing](https://docs.sqlalchemy.org/en/20/core/pooling.html#using-connection-pools-with-multiprocessing-or-os-fork).

## 7. Đo đúng tín hiệu trước khi điều chỉnh

### Tập số đo tối thiểu

Theo dõi các nhóm sau theo ứng dụng, loại công việc và tiến trình khi cần:

| Số đo | Câu hỏi nó giúp trả lời |
|---|---|
| Số lượt mượn đang được giữ | Có thường xuyên chạm trần không? |
| Thời gian chờ mượn, gồm p95/p99 | Công việc chậm trước khi có cơ hội chạy SQL không? |
| Số lần hết thời gian chờ pool | Bao nhiêu công việc bị từ chối vì không có chỗ? |
| Thời gian giữ kết nối | Tài nguyên được trả chậm ở nhánh nghiệp vụ nào? |
| Thời gian và lỗi mở kết nối | Vấn đề nằm ở pool hay ở kết nối vật lý mới? |
| Độ trễ SQL và thời gian đợi khóa | Cơ sở dữ liệu đang làm gì trong lúc giữ kết nối? |
| Số phiên và giao dịch idle phía cơ sở dữ liệu | Có trạng thái tồn đọng mà ứng dụng không nhận ra không? |

Tách thời gian chờ mượn khỏi thời gian giữ. Đo từ trước khi xin mượn tới lúc trả chỉ cho biết tổng thời gian, không phân biệt được hai nguyên nhân.

Không gắn mã người dùng, nguyên văn SQL hoặc thông tin bí mật vào nhãn metric. Log lỗi nên có mã tương quan, loại lỗi, tên thao tác và thời lượng, nhưng không cần ghi mật khẩu, URL kết nối chứa bí mật hay dữ liệu tham số nhạy cảm.

### Đọc triệu chứng theo giả thuyết

| Triệu chứng | Giả thuyết cần kiểm tra | Hướng xử lý có căn cứ |
|---|---|---|
| Chờ pool cao, thời gian giữ cũng cao | Truy vấn/khóa chậm hoặc giữ kết nối qua bước không cần thiết | Xác định đoạn giữ lâu; tối ưu hoặc thu hẹp phạm vi giao dịch |
| Sau một nhánh lỗi, lượt mượn không giảm | Thiếu đường hoàn trả | Sửa quyền sở hữu tài nguyên và kiểm thử nhánh lỗi |
| Cơ sở dữ liệu từ chối kết nối khi triển khai | Tổng pool cũ và mới vượt ngân sách | Tính lại phần chạy chồng và trần mỗi tiến trình |
| Chỉ lượt đầu sau thời gian nghỉ hay lỗi | Kết nối rảnh có thể đã bị hạ tầng đóng | Kiểm tra chính sách kết nối cũ và cách thư viện thay kết nối |
| Có nhiều phiên nhưng SQL không bận | Pool rảnh, giao dịch idle hoặc ứng dụng giữ kết nối | Đối chiếu số đo ứng dụng với trạng thái giao dịch, không chỉ đếm phiên |

Một lỗi QueuePool hết chỗ có thể do mức song song vượt khả năng pool, kết nối chưa được trả hoặc giao dịch kéo dài. Nó không đủ để kết luận “cơ sở dữ liệu cần thêm kết nối”. Tài liệu [QueuePool timeout của SQLAlchemy](https://docs.sqlalchemy.org/en/20/errors.html#queuepool-limit-of-size-x-overflow-y-reached-connection-timed-out-timeout-z) giải thích các nhóm nguyên nhân này.

Chỉ tăng trần sau khi đã kiểm tra ngân sách tổng, thời gian giữ và năng lực cơ sở dữ liệu. Khi pool đã đầy, fail có kiểm soát thường tốt hơn xếp hàng vô hạn đến mức mọi công việc đều hết deadline. Kết hợp giới hạn số tác vụ đang xử lý với hàng đợi hữu hạn; chú ý tác vụ cần nhiều hơn một kết nối cùng lúc có thể tự chờ lẫn nhau nếu giữ kết nối cũ rồi xin thêm.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ tính `pool_size` của một tiến trình khi duyệt cấu hình | Bỏ sót overflow, bản sao và tiến trình; khi phát hành, tổng trần có thể vượt hạn mức | Lập bảng số pool tối đa của web, worker và phần chạy chồng; cộng `số pool × (P + O)` rồi đối chiếu ngân sách sau dự phòng |
| Lượt mượn tăng sau mỗi lần lỗi nghiệp vụ | Lệnh trả nằm sau đoạn có thể ném ngoại lệ; nhánh lỗi bỏ qua nó | Đưa hoàn trả vào `finally` hoặc context manager có hợp đồng đóng phù hợp; kiểm tra số lượt giữ trở về mức ban đầu sau cả hai nhánh |
| Tăng `max_overflow` vô hạn khi thấy timeout | Che thời gian giữ dài bằng nhiều kết nối hơn; chuyển áp lực sang cơ sở dữ liệu | Giữ trần hữu hạn, đo thời gian giữ và truy vấn/khóa, sửa đoạn giữ lâu trước khi xin thêm ngân sách |
| Đặt `pool_timeout` rồi tin rằng câu lệnh cũng dừng đúng hạn | Đây là chờ chỗ, không phải timeout SQL hoặc deadline toàn request | Ghi riêng cấu hình chờ pool, mở kết nối, câu lệnh, khóa và deadline; kiểm tra phần thời gian còn lại trước mỗi bước |
| Kết nối vẫn bị giữ trong lúc worker ngủ hoặc API chờ dịch vụ khác | Phạm vi giữ tài nguyên rộng hơn đơn vị dữ liệu cần thiết; công việc khác phải xếp hàng | Kết thúc giao dịch và trả kết nối trước bước chờ không cần dữ liệu nếu nghiệp vụ cho phép; dùng kiểm soát phiên bản/khóa thích hợp khi cần giữ tính nhất quán |
| Bắt mọi timeout rồi retry thao tác ghi ngay | Không biết commit đã xảy ra chưa; có nguy cơ ghi trùng và làm hàng chờ dài hơn | Phân loại lỗi, xác định trạng thái giao dịch; chỉ retry hữu hạn khi thao tác lặp an toàn hoặc có khóa chống trùng, còn deadline và chính sách cho phép |
| Gọi `dispose()` để mong giải phóng mọi công việc đang treo | Nhầm đóng pool với thu hồi lượt mượn đang dùng; shutdown vẫn còn công việc giữ kết nối | Ngừng nhận việc mới, chờ hoặc hủy việc theo thời hạn, cho từng chủ sở hữu dọn dẹp rồi mới đóng pool; không dùng bộ thu gom rác làm kế hoạch hoàn trả |

## Bài thực hành

Các bài dưới đây độc lập, chỉ dùng tính toán và đối tượng giả trong bộ nhớ. Không cần cấu hình tài khoản, mở kết nối mạng hoặc phát sinh truy vấn thật.

### Bài 1. Phân bổ trần kết nối

Một cơ sở dữ liệu giả định cho phép 64 kết nối, dành 8 dự phòng và 8 cho dịch vụ khác. Ứng dụng có tối đa 3 bản sao, mỗi bản sao 2 tiến trình, mỗi tiến trình một pool. Cấu hình dự kiến là `P=4`, `O=2`.

**Đầu ra:** tính ngân sách ứng dụng, số pool, tổng trần và phần ngân sách còn lại. Nếu giữ nguyên `P=4` và chia đều ngân sách cho mọi pool, tính giá trị `O` nguyên không âm lớn nhất được phép; giải thích vì sao đó chưa phải cấu hình hiệu năng đã được chứng minh.

### Bài 2. Sửa đường hoàn trả khi có ngoại lệ

Fixture sau biểu diễn mỗi token trong `held` là một tài nguyên đang được mượn. Chạy mỗi biến thể với `held` ban đầu rỗng; không dùng kết nối thật.

```python
from contextlib import contextmanager

held = []


@contextmanager
def borrow():
    token = object()
    held.append(token)
    yield token
    held.remove(token)


try:
    with borrow():
        raise ValueError("Lỗi mô phỏng")
except ValueError:
    pass

print(len(held))
```

**Đầu ra:** dự đoán giá trị được in, chỉ ra lệnh bị bỏ qua, viết lại `borrow()` để sau cả nhánh thành công và `ValueError` đều còn 0 token. Không nuốt ngoại lệ trong context manager; bên gọi vẫn phải nhận được `ValueError`.

### Bài 3. Chia deadline cho nhiều câu lệnh

Một request giả định có deadline 1.200 ms và đã dùng 300 ms trước khi cần dữ liệu. Nhánh này dự kiến chờ pool tối đa 150 ms, chạy hai câu lệnh với ngân sách 300 ms mỗi câu, dọn dẹp 100 ms và giữ đệm 100 ms. Giả định lượt mượn nhận kết nối giả còn dùng được, không mất thời gian tạo mới hay ping; mọi số là ngân sách thiết kế, không phải phép đo.

**Đầu ra:** lập phép tính phần còn lại và tổng kế hoạch của nhánh. Kết luận kế hoạch có vừa deadline không, và tính mức chờ pool tối đa còn phù hợp nếu không đổi các phần khác. Nêu cách xử lý nếu khi bắt đầu bước mới phần thời gian còn lại không còn đủ; không kéo dài deadline hoặc bỏ dọn dẹp.

### Bài 4. Tổng hợp: tình huống tự đối chiếu

Tiếp tục dùng các giả định độc lập sau:

- Giới hạn cơ sở dữ liệu: 120 kết nối.
- Dự phòng: 20 kết nối; dịch vụ khác: 20 kết nối.
- Khi phát hành có tối đa 6 bản sao ứng dụng, mỗi bản sao có 2 tiến trình và mỗi tiến trình có một pool.
- Pool đang xét có `pool_size = 5`, `max_overflow = 1`, `pool_timeout = 0.15` giây.
- Một request có deadline 2 giây. Sau 1,7 giây xử lý trước đó, request mới chuẩn bị xin kết nối; kế hoạch còn cần 0,4 giây cho SQL và dọn dẹp, chưa kể chờ pool.

**Đầu ra:** viết bản nhận xét gồm bốn câu trả lời có phép tính hoặc điều kiện kiểm chứng tương ứng:

1. Tổng trần kết nối của ứng dụng là bao nhiêu, và có vượt ngân sách không?
2. Có nên bắt đầu phần cơ sở dữ liệu chỉ vì `pool_timeout` nhỏ hơn 2 giây?
3. Nếu một nhánh phát sinh ngoại lệ sau khi mượn kết nối, điều kiện tài nguyên nào cần xác minh bằng mock?
4. Nếu sửa thành `max_overflow = 10` mà giữ các thông số khác, điều gì thay đổi?

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Bài 1

Ngân sách là `64 - 8 - 8 = 48`. Có `3 × 2 = 6` pool, mỗi pool cho mượn tối đa `4 + 2 = 6`, nên tổng trần là `6 × 6 = 36`; còn 12 kết nối trong phần ứng dụng được cấp. Chia đều thì mỗi pool có trần tối đa `48 / 6 = 8`, nên `O` lớn nhất là `8 - 4 = 4`. Đây chỉ là giới hạn dung lượng: chưa đo thời gian giữ, phân phối công việc và năng lực xử lý nên không kết luận nên đặt `O=4`.

### Bài 2

Fixture ban đầu in `1`: khi phần thân ném lỗi, ngoại lệ được đưa trở lại vị trí `yield`, nên lệnh `held.remove(token)` ở sau không chạy. Thay riêng hàm bằng phiên bản sau, rồi dùng trạng thái `held=[]` mới cho từng phép thử:

```python
@contextmanager
def borrow():
    token = object()
    held.append(token)
    try:
        yield token
    finally:
        held.remove(token)
```

Trong nhánh bình thường, sau `with borrow(): pass`, kiểm tra `len(held) == 0`. Trong nhánh lỗi của đề, bên gọi bắt được `ValueError` và sau đó in `0`. `finally` dọn token nhưng không bắt lỗi nghiệp vụ, vì vậy vừa giữ hợp đồng tài nguyên vừa không biến thất bại thành thành công giả.

### Bài 3

Request còn `1.200 - 300 = 900 ms`. Kế hoạch cần `150 + 2 × 300 + 100 + 100 = 950 ms`, vượt 50 ms. Khi giữ nguyên SQL, dọn dẹp và đệm, phần chờ pool chỉ còn tối đa `900 - 600 - 100 - 100 = 100 ms`. Đây là trần trong mô hình đã loại trừ tạo kết nối và ping, không phải bảo đảm thời gian thực tế. Khi phần còn lại không đủ cho bước tiếp theo và dọn dẹp, không bắt đầu bước đó; kết thúc tài nguyên hiện có và trả lỗi có kiểm soát theo chính sách nghiệp vụ.

### Bài 4

1. Có `6 × 2 = 12` pool, mỗi pool tối đa `5 + 1 = 6`, nên tổng trần là 72. Ngân sách ứng dụng là 80, còn 8 trong phần đã cấp. Điều này chỉ thỏa giới hạn kết nối, chưa kết luận độ trễ đạt yêu cầu.
2. Không. Deadline chỉ còn `2 - 1,7 = 0,3` giây, ít hơn 0,4 giây tối thiểu đã dự kiến. Timeout cục bộ không tạo thêm thời gian cho deadline bên ngoài. Cần dừng có kiểm soát theo chính sách nghiệp vụ thay vì bắt đầu công việc đã không còn ngân sách.
3. Sau khi thoát phạm vi lỗi, số lượt mượn đang giữ phải trở về mức trước khi thử. Lượt mượn tiếp theo vẫn phải hoạt động với tài nguyên hợp lệ. Mock chỉ kiểm chứng đường dọn dẹp được mô phỏng; rollback thực tế và mất kết nối cần kiểm thử tích hợp riêng trong môi trường được phép.
4. Trần mỗi pool thành 15 và tổng thành `12 × 15 = 180`, vượt ngân sách ứng dụng 100 kết nối. Đây không còn là thay đổi nhỏ cục bộ. Cần tính lại phân bổ và tìm nguyên nhân hết chỗ trước khi cho phép cấu hình này.

</details>

## Câu hỏi tự kiểm tra

1. Một phiên phía cơ sở dữ liệu báo idle có đủ để kết luận lượt mượn đã được trả về pool chưa? Vì sao?
2. Vì sao đóng lượt mượn và đóng pool cần thuộc hai cấp vòng đời khác nhau?
3. Nếu pre-ping thành công, câu lệnh tiếp theo có chắc chắn không gặp mất kết nối không?
4. Vì sao ứng dụng ASGI có nhiều coroutine vẫn cần giới hạn phần truy cập dữ liệu và Session riêng cho tác vụ đồng thời?
5. Nếu mất kết nối trong lúc commit, vì sao chỉ bắt lỗi timeout rồi chạy lại thao tác ghi là chưa an toàn?
6. Vì sao số kết nối giữ trung bình thấp vẫn có thể đi cùng timeout pool ở một số thời điểm? Nên đối chiếu những tín hiệu nào?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Chưa đủ. Phiên không chạy SQL vẫn có thể đang được ứng dụng giữ, kể cả trong một giao dịch mở. Cần đối chiếu trạng thái giao dịch với số lượt checkout/checkin của ứng dụng để biết tài nguyên đã trả hay chưa.
2. Đóng lượt mượn kết thúc quyền sử dụng của một đơn vị công việc và cho phép tái sử dụng tài nguyên. Đóng pool thuộc vòng đời tiến trình/ứng dụng; làm sau từng truy vấn sẽ mất lợi ích tái sử dụng và không thay cho hoàn trả lượt đang dùng.
3. Không. Ping chỉ kiểm tra được tại thời điểm kiểm tra; kết nối vẫn có thể đứt ngay sau đó. Nhánh thực thi vẫn cần xử lý lỗi và trạng thái giao dịch theo hợp đồng của thư viện.
4. Coroutine không tạo thêm dung lượng cơ sở dữ liệu, nên nhiều tác vụ vẫn tranh cùng trần kết nối. Session giữ trạng thái đơn vị công việc; dùng riêng tránh nhiều tác vụ đồng thời sửa cùng trạng thái, còn giới hạn concurrency giữ nhu cầu trong ngân sách.
5. Kết quả commit có thể chưa được bên gọi biết dù thay đổi đã được xác nhận. Chạy lại có thể ghi trùng; cần xác minh theo chính sách nghiệp vụ, phân loại lỗi và có tính lặp an toàn hoặc khóa chống trùng trước khi cho phép retry hữu hạn.
6. Trung bình che các đợt đến đồng thời, nhánh giữ lâu và phân phối lệch giữa tiến trình. Đối chiếu thời gian chờ p95/p99, số lượt đang giữ theo pool, thời gian giữ, số timeout và độ trễ SQL/đợi khóa để phân biệt thiếu chỗ nhất thời với đường trả tài nguyên bị lỗi.

</details>

## Checklist nghiệm thu

- [ ] Liệt kê số pool tối đa của từng nhóm web, worker và phần chạy chồng; tổng trần cộng dự phòng không vượt hạn mức đã cấp.
- [ ] Giữ `pool_size` và overflow hữu hạn theo loại pool đã chọn, không nhầm cấu hình bỏ giới hạn với cấu hình tắt pool.
- [ ] Chỉ rõ chủ sở hữu mỗi lượt mượn; kiểm tra nhánh thành công lẫn ngoại lệ đều hoàn trả về mức checkout ban đầu.
- [ ] Phân biệt chờ pool, mở kết nối, câu lệnh, khóa và deadline; ghi rõ đơn vị, phạm vi áp dụng của từng cấu hình.
- [ ] Kiểm tra deadline còn lại trước bước dữ liệu tiếp theo, kể cả tạo mới kết nối nếu có; dành thời gian dọn dẹp và khoảng đệm.
- [ ] Có đường kết thúc giao dịch lỗi hoặc vô hiệu hóa kết nối hỏng trước khi tái sử dụng; không coi timeout là bằng chứng thao tác ghi chưa xảy ra.
- [ ] Đóng cursor/kết quả streaming đúng vòng đời và không giữ kết nối qua bước chờ không cần dữ liệu nếu nghiệp vụ cho phép tách.
- [ ] Mỗi tác vụ đồng thời có phạm vi Session phù hợp; engine/driver tương thích sync hoặc async, không chia sẻ kết nối đã mở qua `fork`.
- [ ] Quy trình shutdown dừng nhận việc, giới hạn thời gian hoàn tất và dọn lượt đang dùng trước khi đóng pool.
- [ ] Tách số đo chờ và giữ, ghi nhận timeout theo pool/nhóm công việc; log và nhãn metric không chứa bí mật hay dữ liệu nhạy cảm.
- [ ] Mock xác minh trần, tái sử dụng và hoàn trả sau lỗi; ghi rõ nó không chứng minh timeout SQL, rollback thực hoặc hiệu năng cơ sở dữ liệu.

## 8. Nguyên tắc chốt lại

Pool giúp tái sử dụng một tài nguyên đắt và hữu hạn. Thiết kế tốt cần đồng thời có chủ sở hữu rõ ràng cho từng lượt mượn, trần kết nối tính trên mọi tiến trình và bản sao, timeout đúng lớp cùng deadline xuyên suốt nghiệp vụ.

Khi gặp lỗi, hãy xác định đang chờ chỗ, mở kết nối, chạy SQL hay đợi khóa. Khi điều chỉnh, ưu tiên trả tài nguyên đúng lúc và rút ngắn thời gian giữ. Khi phát hành, kiểm tra cả phần chạy chồng và đường shutdown. Không biến một lỗi hết chỗ có thể quan sát thành việc mở kết nối hoặc thử lại không giới hạn.

## Tài liệu tham khảo

- [SQLAlchemy 2.x — Connection Pooling](https://docs.sqlalchemy.org/en/20/core/pooling.html): tra vòng đời checkout/checkin, reset-on-return, QueuePool, dispose và lưu ý khi dùng nhiều tiến trình.
- [SQLAlchemy 2.x — Engine Configuration](https://docs.sqlalchemy.org/en/20/core/engines.html): tra các tùy chọn engine như `pool_size`, `max_overflow`, `pool_timeout`, `pool_pre_ping` và `pool_recycle` trước khi ánh xạ cấu hình.
- [SQLAlchemy 2.x — QueuePool limit timeout](https://docs.sqlalchemy.org/en/20/errors.html#queuepool-limit-of-size-x-overflow-y-reached-connection-timed-out-timeout-z): đối chiếu nguyên nhân hết chỗ, giao dịch giữ lâu và lượt mượn không được trả.
- [PostgreSQL — Client Connection Defaults](https://www.postgresql.org/docs/current/runtime-config-client.html): phân biệt phạm vi của `statement_timeout`, `lock_timeout` và `idle_in_transaction_session_timeout`; kiểm tra lại theo phiên bản đang dùng.
