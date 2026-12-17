# Phân biệt driver đồng bộ với bất đồng bộ và yêu cầu của ứng dụng

> **Trọng tâm bài học:** Phân biệt cách driver đồng bộ và bất đồng bộ chờ I/O, rồi chọn theo mô hình thực thi và yêu cầu của ứng dụng. **Nguyên tắc cốt lõi:** Chỉ dùng async khi đường xử lý liên quan không chặn event loop; dù chọn loại nào cũng phải giới hạn kết nối, quản lý giao dịch và kiểm chứng hành vi khi lỗi.

## Mục tiêu học tập

- Phân biệt chặn luồng, nhường event loop, đồng thời và song song trong thao tác cơ sở dữ liệu.
- Chọn driver phù hợp cho CLI, dịch vụ WSGI, dịch vụ ASGI và worker nền dựa trên yêu cầu cụ thể.
- Đối chiếu cách gọi, tham số hóa truy vấn và đóng tài nguyên trong hai chương trình SQLite tương đương.
- Tính ngân sách kết nối từ số tiến trình và kích thước pool, có tính các thành phần dùng chung cơ sở dữ liệu.
- Xác định cách xử lý lỗi, timeout và hủy tác vụ trước khi trả kết nối về pool.

Trong ứng dụng Python, driver là lớp giúp chương trình gửi lệnh, truyền tham số và nhận kết quả từ cơ sở dữ liệu. Việc chọn driver đồng bộ hay bất đồng bộ quyết định cách chương trình chờ kết quả, cách quản lý kết nối và cách phối hợp với máy chủ ứng dụng. Đây không chỉ là lựa chọn cú pháp có hay không có `await`.

Một công cụ dòng lệnh xử lý tuần tự vài truy vấn thường phù hợp với driver đồng bộ. Một dịch vụ ASGI phục vụ nhiều yêu cầu đồng thời và còn chờ nhiều dịch vụ mạng có thể hưởng lợi từ driver bất đồng bộ. Cả hai đều cần truy vấn hợp lý, giao dịch ngắn, giới hạn kết nối và xử lý lỗi rõ ràng.

## 1. Đồng bộ và bất đồng bộ khác nhau ở chỗ nào?

### Driver đồng bộ chặn luồng gọi trong lúc chờ

Với giao diện đồng bộ, lời gọi như `cursor.execute(...)` hoặc `cursor.fetchone()` chỉ trả về sau khi hoàn tất phần công việc tương ứng. Nếu lời gọi cần chờ I/O, luồng đang gọi không thể tiếp tục chạy công việc Python khác trong thời gian đó.

```text
Luồng xử lý A: gửi truy vấn → chờ kết quả → xử lý kết quả → trả phản hồi
Luồng xử lý B: có thể xử lý một yêu cầu khác nếu máy chủ cấp luồng riêng
```

Đồng bộ không có nghĩa là toàn bộ ứng dụng chỉ xử lý được một yêu cầu. Máy chủ có thể dùng nhiều tiến trình hoặc nhiều luồng. Tuy nhiên, mỗi yêu cầu đang chờ có thể chiếm một đơn vị thực thi của mô hình đó.

### Driver bất đồng bộ nhường quyền khi chờ I/O

Với giao diện bất đồng bộ, chương trình dùng các thao tác có thể `await`. Trong lúc thao tác chờ I/O và nhường quyền, event loop có thể chạy tác vụ khác đã sẵn sàng.

```text
Tác vụ A: gửi truy vấn → await ─────────────→ nhận kết quả → tiếp tục
Tác vụ B:                    chạy công việc sẵn sàng
Event loop: luân phiên điều phối các tác vụ, không chờ riêng A một cách chặn luồng
```

Cần phân biệt ba khái niệm:

- **Đồng thời:** nhiều công việc cùng đang được tiến hành, chẳng hạn nhiều truy vấn đang chờ phản hồi.
- **Song song:** nhiều công việc thực sự chạy cùng lúc trên các đơn vị thực thi khác nhau.
- **Không chặn event loop:** khi chờ I/O, một thao tác không giữ event loop đứng yên.

`async` chủ yếu hỗ trợ tổ chức công việc đồng thời. Nó không tự làm một câu SQL chạy nhanh hơn và không tự tạo thêm năng lực xử lý cho cơ sở dữ liệu. Đoạn Python tính toán nặng hoặc lời gọi đồng bộ chặn luồng vẫn có thể giữ event loop, dù chúng nằm trong `async def`.

```mermaid
flowchart TD
    A["Nhận yêu cầu truy vấn"] --> B{"Đường gọi hiện tại có event loop?"}
    B -->|Không| C["Driver đồng bộ trên worker phù hợp"]
    B -->|Có| D{"Có API async tương thích toàn tuyến?"}
    D -->|Có| E["Await I/O và nhường event loop"]
    D -->|Không| F["Đưa đơn vị việc đồng bộ sang thread có giới hạn"]
    C --> G["Hoàn tất giao dịch và giải phóng kết nối"]
    E --> G
    F --> G
    G --> H["Trả kết quả hoặc lỗi có kiểm soát"]
```

Sơ đồ thể hiện ranh giới thực thi, không phải quy tắc cứ thấy event loop là bắt buộc đổi driver. Nhánh thread chỉ phù hợp khi framework và quy tắc thread-safety của driver cho phép; kết nối phải được quản lý trong đúng đơn vị công việc đó.

### Giao diện async và cách thực thi bên dưới không phải một chuyện

Một driver mạng bất đồng bộ có thể tích hợp I/O không chặn với event loop. Một thư viện khác có thể đưa công việc đồng bộ sang luồng nền rồi cung cấp giao diện `await` cho phía gọi. Cả hai có thể giúp phía gọi không chặn event loop, nhưng giới hạn tài nguyên và mức độ đồng thời bên dưới khác nhau.

Ví dụ, `sqlite3` trong thư viện chuẩn là giao diện đồng bộ. `aiosqlite` cung cấp giao diện bất đồng bộ bằng cách thực hiện công việc SQLite qua luồng riêng và hàng đợi cho mỗi kết nối. Điều đó không biến SQLite thành một máy chủ cơ sở dữ liệu xử lý mọi thao tác song song, cũng không xóa giới hạn cạnh tranh khi ghi dữ liệu.

## 2. Đối chiếu những điểm ảnh hưởng đến ứng dụng

| Khía cạnh | Driver đồng bộ | Driver bất đồng bộ |
| --- | --- | --- |
| Cách gọi | Gọi hàm và nhận kết quả trực tiếp | `await` các thao tác được thư viện thiết kế là bất đồng bộ |
| Khi chờ cơ sở dữ liệu | Luồng gọi bị giữ trong thao tác đó | Tác vụ có thể nhường event loop nếu thao tác thực sự không chặn nó |
| Mô hình triển khai thường gặp | CLI, WSGI, luồng hoặc tiến trình của worker | Dịch vụ ASGI hoặc worker có event loop |
| Tổ chức mã | Luồng điều khiển tuần tự, dễ bắt đầu | Cần truyền mô hình async qua các lớp liên quan |
| Quản lý tài nguyên | Mở, đóng, commit, rollback theo API đồng bộ | Những bước tương ứng có thể cần `await` hoặc `async with` |
| Giới hạn vẫn tồn tại | Số luồng, tiến trình, kết nối và năng lực cơ sở dữ liệu | Số tác vụ, kết nối, luồng nền nếu có và năng lực cơ sở dữ liệu |
| Lợi ích chính | Đơn giản, phù hợp hệ sinh thái đồng bộ | Tận dụng thời gian chờ khi có nhiều công việc I/O đồng thời |

Không thể phân loại chỉ dựa vào tên gói. Một gói có thể cung cấp cả API đồng bộ lẫn bất đồng bộ. Chẳng hạn, Psycopg có hai kiểu API; cần chọn đúng kiểu kết nối và đúng cách gọi. Ngược lại, việc một ORM có API async không có nghĩa là có thể ghép nó với mọi driver đồng bộ.

## 3. Sản phẩm mẫu: Hai ví dụ tương đương với dữ liệu cục bộ

Hai chương trình sau cùng tạo một bảng tồn kho trong SQLite ở bộ nhớ, thêm hai dòng và đọc số lượng của một mã hàng. Chúng không kết nối mạng, không cần tài khoản và không đọc dữ liệu thật. Mục đích là so sánh cách gọi và vòng đời tài nguyên, không phải đo tốc độ.

**Yêu cầu đầu-cuối:** Bộ dữ liệu cố định là `PEN=12`, `BOOK=5`; đầu vào tra cứu là `PEN`. Sản phẩm là hai tệp chương trình độc lập, lần lượt có thể lưu thành `inventory_sync.py` và `inventory_async.py`, mỗi tệp tự tạo fixture, ghi dữ liệu, truy vấn và in đúng một dòng `12`, sau đó đóng tài nguyên. Chạy bằng Python trong môi trường dự án; bản đồng bộ chỉ dùng thư viện chuẩn, bản async cần cài phụ thuộc `aiosqlite` đã được dự án chấp thuận. Không chạy hai tệp như một phép đo hiệu năng.

Mỗi kết nối `:memory:` trong ví dụ có cơ sở dữ liệu riêng; dữ liệu mất khi kết nối đóng. Không dùng hai chương trình này để kiểm tra việc chia sẻ dữ liệu giữa các kết nối.

### Phiên bản đồng bộ với `sqlite3`

```python
from contextlib import closing
import sqlite3


def find_quantity(connection, item_code):
    with closing(connection.execute(
        "SELECT quantity FROM inventory WHERE item_code = ?",
        (item_code,),
    )) as cursor:
        row = cursor.fetchone()
    return None if row is None else row[0]


def main():
    with closing(sqlite3.connect(":memory:")) as connection:
        with connection:
            connection.execute(
                "CREATE TABLE inventory "
                "(item_code TEXT PRIMARY KEY, quantity INTEGER NOT NULL)"
            ).close()
            connection.executemany(
                "INSERT INTO inventory (item_code, quantity) VALUES (?, ?)",
                [("PEN", 12), ("BOOK", 5)],
            ).close()

        quantity = find_quantity(connection, "PEN")
        print(quantity)


if __name__ == "__main__":
    main()
```

Kết quả là `12`. Hàm `find_quantity()` nhận kết quả trực tiếp từ `fetchone()`. Khối `with connection` quản lý commit hoặc rollback cho phần ghi trong ví dụ; nó không tự đóng kết nối `sqlite3`. Vì vậy, khối `closing(...)` bên ngoài chịu trách nhiệm đóng kết nối khi kết thúc, kể cả khi có lỗi.

### Phiên bản bất đồng bộ với `aiosqlite`

Ví dụ này cần gói `aiosqlite` trong môi trường dự án. Khi dùng thật, khai báo và khóa phiên bản phụ thuộc theo quy trình đóng gói của ứng dụng; không xem nó là thành phần có sẵn của thư viện chuẩn.

```python
import asyncio
import aiosqlite


async def find_quantity(connection, item_code):
    async with connection.execute(
        "SELECT quantity FROM inventory WHERE item_code = ?",
        (item_code,),
    ) as cursor:
        row = await cursor.fetchone()
    return None if row is None else row[0]


async def main():
    async with aiosqlite.connect(":memory:") as connection:
        async with connection.execute(
            "CREATE TABLE inventory "
            "(item_code TEXT PRIMARY KEY, quantity INTEGER NOT NULL)"
        ):
            pass
        async with connection.executemany(
            "INSERT INTO inventory (item_code, quantity) VALUES (?, ?)",
            [("PEN", 12), ("BOOK", 5)],
        ):
            pass
        await connection.commit()

        quantity = await find_quantity(connection, "PEN")
        print(quantity)


if __name__ == "__main__":
    asyncio.run(main())
```

Kết quả vẫn là `12`. `async with` đóng cursor và kết nối theo giao diện của thư viện; việc chờ đọc dữ liệu và commit dùng `await`. Không được suy từ ví dụ này rằng mọi driver đều có cùng cú pháp context manager hoặc cùng chính sách giao dịch. Với thao tác ghi trong ứng dụng thật, cần quy định rõ điều kiện commit, rollback và việc trả kết nối sạch về pool.

Cả hai ví dụ đều truyền giá trị bằng tham số, không ghép mã hàng vào câu SQL bằng f-string. Cơ chế tham số hóa không thay đổi chỉ vì chương trình chuyển sang async; ký hiệu placeholder phải theo đúng driver đang dùng.

`asyncio.run()` ở đây là điểm vào của chương trình độc lập. Trong một handler đang chạy trên event loop của máy chủ ASGI, dùng `await find_quantity(...)`; không gọi thêm `asyncio.run()` để lồng một event loop mới vào đó.

### Phân tích thiết kế và trường hợp biên

1. **Giữ cùng hợp đồng dữ liệu:** Hai hàm đều nhận connection và mã hàng, trả số lượng hoặc `None`. Nhờ đó có thể so sánh vòng đời và cách chờ mà không trộn thêm khác biệt nghiệp vụ.
2. **Dùng fixture trong bộ nhớ:** Mỗi lần chạy đều bắt đầu từ cùng hai dòng, không ghi đè dữ liệu thật và không cần thông tin đăng nhập. Đổi lại, fixture này không kiểm chứng pool, khóa hay mạng của hệ quản trị đích.
3. **Thể hiện quyền sở hữu tài nguyên:** `main()` mở và đóng kết nối; hàm tra cứu chỉ sở hữu cursor của nó. Bản đồng bộ tách rõ khối giao dịch với khối đóng kết nối; bản async chờ commit trước khi đọc và thoát context để dọn tài nguyên.
4. **Giữ truy vấn tham số hóa ở cả hai nhánh:** Tham số là dữ liệu, không trở thành cấu trúc SQL. Chuyển mô hình chờ không làm thay đổi yêu cầu bảo vệ truy vấn này.

**Biên không tìm thấy:** Đổi duy nhất đối số tra cứu từ `PEN` thành `ERASER` trong từng chương trình. `fetchone()` trả `None`, hàm trả `None`, chương trình in `None` và vẫn đóng tài nguyên. Không trả `0` thay thế vì `0` có thể là số lượng hợp lệ của một mặt hàng có tồn tại. Nếu biến ví dụ thành API, lớp handler có thể ánh xạ `None` thành phản hồi không tìm thấy theo hợp đồng của API; lớp truy vấn không cần biết mã trạng thái HTTP.

## 4. Chọn theo yêu cầu thực tế, không theo nhãn công nghệ

### Công cụ dòng lệnh và tác vụ xử lý tuần tự

Ưu tiên đồng bộ khi ứng dụng chỉ đọc một tệp, chạy vài truy vấn rồi kết thúc, hoặc khi các bước phụ thuộc chặt vào kết quả của nhau. Nó giúp giảm số lớp cần hiểu và làm cho mã kiểm thử, thông báo lỗi, giao dịch dễ theo dõi.

Một CLI vẫn có thể cần async nếu nó phải chờ nhiều API và cơ sở dữ liệu đồng thời. Lý do chuyển đổi phải là mô hình công việc, không phải chỉ vì ứng dụng viết bằng Python mới.

### Dịch vụ WSGI

WSGI có mô hình giao tiếp đồng bộ. Driver đồng bộ thường phù hợp với cách xử lý một yêu cầu trên một luồng hoặc worker. Mức đồng thời được điều chỉnh bằng cấu hình máy chủ, ngân sách kết nối và năng lực cơ sở dữ liệu.

Đưa driver async vào một ứng dụng WSGI không tự tạo ra lợi ích phục vụ đồng thời của một chuỗi xử lý async. Cần xem framework và máy chủ thực sự chạy handler ra sao, thay vì chỉ sửa khai báo hàm.

### Dịch vụ ASGI

ASGI hỗ trợ mô hình bất đồng bộ, nhưng không bắt buộc mọi đoạn mã bên trong đều là async. Với handler `async def`, lời gọi cơ sở dữ liệu đồng bộ trực tiếp có thể chặn event loop:

```python
# Minh họa lỗi tích hợp, không phải cách triển khai nên dùng.
async def get_inventory(connection):
    # Nếu connection là kết nối đồng bộ, dòng này vẫn chặn luồng.
    cursor = connection.execute("SELECT COUNT(*) FROM inventory")
    try:
        row = cursor.fetchone()
    finally:
        cursor.close()
    return {"count": row[0]}
```

Đổi tên hàm hoặc thêm `async` không chuyển `execute()` thành I/O bất đồng bộ. Với ứng dụng ASGI, chọn một trong các hướng có chủ đích:

- Dùng driver async và truyền `await` qua lớp truy cập dữ liệu, lớp nghiệp vụ và handler liên quan.
- Giữ luồng xử lý đồng bộ ở cơ chế worker thread mà framework có hỗ trợ và tài liệu hóa.
- Khi tích hợp từng phần, đưa một đơn vị công việc đồng bộ sang thread pool có giới hạn, thay vì gọi nó trực tiếp trên event loop.

Không mặc định framework sẽ tự đưa mọi hàm trợ giúp đồng bộ vào thread pool. Một lời gọi hàm Python thông thường bên trong `async def` vẫn chạy ngay tại vị trí được gọi.

### Worker nền và công việc nặng

Nếu worker vốn xử lý một job đồng bộ tại một thời điểm, driver đồng bộ có thể là lựa chọn tốt. Nếu worker điều phối nhiều job I/O bằng event loop, driver async có thể phù hợp hơn, nhưng vẫn cần giới hạn số job đang chạy.

Chuyển sang async không giải quyết truy vấn thiếu chỉ mục, giao dịch giữ khóa lâu, tính toán CPU nặng hoặc ghi từng dòng khi có thể ghi theo lô. Cần xác định nút thắt trước khi thay cả mô hình truy cập dữ liệu.

## 5. Những yêu cầu phải đi cùng lựa chọn driver

### Tính tương thích của toàn bộ đường đi

Trước khi chọn, xác nhận:

1. Driver hỗ trợ hệ quản trị cơ sở dữ liệu và tính năng cần dùng, như kiểu dữ liệu, giao dịch, TLS và xác thực.
2. ORM hoặc thư viện truy vấn hỗ trợ đúng driver, đúng loại engine và đúng loại session.
3. Framework, máy chủ WSGI/ASGI và worker nền có mô hình thực thi phù hợp.
4. Phiên bản Python, thư viện và nền tảng triển khai có thể cài đặt, đóng gói và vận hành cùng nhau.

Không chỉ thay URL kết nối rồi giữ nguyên API đồng bộ. Với một bộ công cụ như SQLAlchemy, nhánh async cần engine, session và driver tương thích async; cách mở giao dịch và gọi truy vấn cũng phải phù hợp. Đọc cấu hình của đúng tổ hợp thư viện đang dùng trước khi chuyển đổi.

### Vòng đời kết nối, pool và ngân sách tài nguyên

Trong dịch vụ web, không tạo pool mới cho từng yêu cầu. Thông thường, pool được tạo theo vòng đời của tiến trình ứng dụng, yêu cầu mượn kết nối trong phạm vi cần thiết rồi trả lại, và pool được đóng khi tiến trình dừng. Với driver async, việc tạo hoặc đóng có thể cần thực hiện trong vòng đời event loop thích hợp theo yêu cầu thư viện.

Async cho phép tạo nhiều tác vụ dễ hơn, nhưng mỗi tác vụ không nên tự mở thêm một kết nối không giới hạn. Ví dụ, nếu có 4 tiến trình và mỗi tiến trình có một pool cho phép tối đa 8 kết nối, riêng thành phần đó có thể sử dụng đến 32 kết nối. Còn phải tính worker nền, bản sao dịch vụ, pool dự phòng và các công cụ khác cùng dùng cơ sở dữ liệu.

Khi pool hết kết nối, tác vụ phải chờ theo giới hạn đã đặt, nhận lỗi có kiểm soát hoặc bị từ chối phù hợp. Tăng số tác vụ không tạo thêm dung lượng xử lý ở cơ sở dữ liệu.

### Quyền sở hữu giao dịch và khả năng dùng chung

Không dùng chung tùy tiện một connection hoặc session cho nhiều tác vụ đang chạy đồng thời. Một kết nối mang trạng thái giao dịch, cursor và lỗi; một thao tác rollback có thể ảnh hưởng công việc khác nếu dùng chung sai cách. Khả năng an toàn khi dùng nhiều luồng hoặc nhiều tác vụ phụ thuộc driver, không được suy đoán.

Một thiết kế dễ kiểm soát là mỗi đơn vị công việc có phạm vi giao dịch rõ ràng và quyền sở hữu kết nối/session trong phạm vi đó. Mượn từ pool không đồng nghĩa với việc được chia sẻ đối tượng đang mượn cho mọi tác vụ.

Đặc biệt, không mở giao dịch rồi giữ nó trong lúc `await` một API bên ngoài nếu không có lý do nghiệp vụ và thiết kế nhất quán rõ ràng. Thời gian chờ đó có thể làm kéo dài việc giữ kết nối và khóa dữ liệu.

### Timeout, hủy tác vụ và phục hồi lỗi

Cần phân biệt ít nhất các khoảng chờ sau:

- Chờ lấy kết nối từ pool.
- Chờ thiết lập kết nối.
- Chờ thực thi truy vấn hoặc chờ khóa tại cơ sở dữ liệu.
- Thời hạn tổng của yêu cầu hoặc job.

Hết thời hạn ở tầng HTTP không bảo đảm câu SQL đã dừng ở máy chủ. Hủy một coroutine cũng không bảo đảm mọi driver xử lý việc hủy theo cùng cách. Sau lỗi hoặc hủy, thực hiện rollback hoặc loại bỏ kết nối không còn hợp lệ theo API của thư viện; không trả một kết nối còn trạng thái giao dịch lỗi về pool như bình thường.

Nếu tạm đưa mã đồng bộ sang thread pool, luồng công việc đó nên tự quản lý kết nối phù hợp với quy tắc thread-safety của driver. Không chuyển một connection đang có giao dịch giữa các luồng một cách tùy tiện. Hủy tác vụ đang chờ kết quả thread cũng không tự dừng hàm đồng bộ trong thread đó.

## 6. Kiểm thử và đánh giá trước khi chuyển đổi

Bắt đầu từ hành vi cần giữ nguyên: dữ liệu trả về, commit thành công, rollback khi lỗi, kết nối được trả lại và ứng dụng dừng sạch. Với nhánh async, kiểm tra thêm đường hủy tác vụ và đường hết thời hạn; một kiểm thử chỉ đọc thành công chưa đủ chứng minh tích hợp an toàn.

Có thể dùng fixture SQLite cục bộ để học cách gọi API và kiểm thử nghiệp vụ đơn giản. Tuy nhiên, SQLite không thay thế kiểm thử tích hợp với hệ quản trị mục tiêu về kiểu dữ liệu, mức cô lập, khóa, pool hoặc hành vi hủy truy vấn.

Khi đánh giá hiệu năng, so sánh trong cùng điều kiện:

- Cùng câu SQL, tập dữ liệu và cấu hình cơ sở dữ liệu.
- Cùng ngân sách kết nối, số tiến trình và giới hạn công việc đồng thời.
- Tải có độ đồng thời gần với nhu cầu thật, không chỉ một truy vấn tuần tự.
- Theo dõi thông lượng, độ trễ ở các phân vị cao, thời gian chờ pool, CPU và số lỗi.

Nếu độ trễ chủ yếu nằm ở một truy vấn chậm, tối ưu truy vấn thường trực tiếp hơn việc thay driver. Nếu event loop bị chặn bởi lời gọi đồng bộ, chuyển đúng điểm chặn hoặc tổ chức lại ranh giới thực thi mới xử lý đúng nguyên nhân. Nếu cơ sở dữ liệu đã bão hòa, cần giới hạn tải vào; tạo thêm coroutine có thể làm hàng đợi dài hơn.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Gọi `connection.execute()` với kết nối `sqlite3` trực tiếp trong handler `async def` rồi cho rằng đã không chặn | `async def` không thay đổi cách driver đồng bộ chờ; event loop có thể đứng trong thời gian gọi | Dùng toàn tuyến API async tương thích, hoặc đưa trọn đơn vị việc đồng bộ vào worker thread có giới hạn và tự quản lý kết nối ở đó. Kiểm tra độ trễ của cả yêu cầu không truy vấn sau sửa. |
| Gọi `asyncio.run()` trong handler đã chạy trên event loop | Điểm vào chương trình bị lồng sai chỗ, gây lỗi khi cố chạy event loop mới trên cùng luồng | Sai: `asyncio.run(find_quantity(conn, code))` trong handler. Đúng với connection async: `await find_quantity(conn, code)`; chỉ dùng `asyncio.run(main())` ở chương trình độc lập. |
| Chia sẻ một session có giao dịch cho nhiều tác vụ độc lập | Trạng thái commit, rollback và cursor có thể xen kẽ, làm lẫn quyền sở hữu giao dịch | Tạo phạm vi connection/session riêng cho mỗi đơn vị công việc theo tài liệu driver; mượn từ pool khi cần rồi trả lại sau khi hoàn tất hoặc dọn lỗi. |
| Tăng số coroutine và kích thước pool khi cơ sở dữ liệu đã bão hòa | Tăng hàng đợi, số kết nối và cạnh tranh tài nguyên thay vì tăng năng lực cơ sở dữ liệu | Tính tổng pool của mọi tiến trình, giới hạn công việc đang chạy và thời gian chờ; đo thời gian chờ pool, độ trễ và lỗi trước khi thay giới hạn. |
| Xem HTTP timeout là bằng chứng câu SQL đã dừng | Hủy ở một tầng không bảo đảm driver, thread nền và máy chủ đã dừng công việc | Dùng timeout đúng từng tầng; kiểm tra API hủy của driver. Hoàn tất rollback hoặc loại bỏ kết nối không hợp lệ trước khi tái sử dụng; không tự động retry thao tác ghi khi chưa biết kết quả. |
| Mở một kết nối SQLite `:memory:` mới để đọc bảng vừa tạo trên kết nối cũ | Trong ví dụ, mỗi kết nối có cơ sở dữ liệu riêng; kết nối mới không có bảng đó | Dùng cùng kết nối cho toàn bộ fixture như sản phẩm mẫu. Nếu cần kiểm thử nhiều kết nối, thiết kế fixture cục bộ riêng và nói rõ vòng đời; không suy rằng pool sẽ chia sẻ dữ liệu `:memory:` mặc định. |
| Thay tham số bằng f-string khi chuyển truy vấn sang async | Nội dung nhập có thể thay đổi ý nghĩa SQL; async không bảo vệ câu truy vấn bị ghép chuỗi | Giữ `WHERE item_code = ?` cùng tuple `(item_code,)` ở hai bản SQLite; với driver khác, dùng placeholder theo đúng tài liệu của driver đó. |

## Bài thực hành

Các tình huống dưới đây độc lập, chỉ dùng dữ kiện giả định và fixture cục bộ. Không cần kết nối cơ sở dữ liệu thật hoặc tạo tải lên dịch vụ bên ngoài.

1. **Tình huống A: Chọn cho CLI.** Một CLI quản trị đọc một tệp cục bộ, cập nhật dữ liệu theo lô rồi kết thúc. Mỗi bước cần kết quả bước trước; không có yêu cầu chạy đồng thời nhiều công việc I/O. Viết quyết định chọn driver trong 3–4 câu, nêu hai lý do và một thay đổi yêu cầu có thể khiến bạn xem xét lại quyết định.
2. **Tình huống B: Khoanh vùng điểm chặn và dữ liệu thiếu.** Dịch vụ ASGI dùng HTTP async nhưng handler `async def` gọi driver đồng bộ trực tiếp. Khi truy vấn chậm, ngay cả yêu cầu không truy vấn cũng bị trễ; mã hàng yêu cầu đôi khi không tồn tại. Nộp hai phương án sửa ranh giới thực thi, hợp đồng trả về khi thiếu mã hàng và hai kiểm tra để xác nhận bản sửa. Không tăng pool như bước sửa mặc định.
3. **Tình huống C: Pool và hủy tác vụ.** Dịch vụ đã dùng driver async; nhiều tác vụ đang chờ pool và cơ sở dữ liệu chịu tải cao. Một yêu cầu ghi hết thời hạn ở tầng HTTP trong lúc đang chờ kết quả. Viết quy trình xử lý gồm giới hạn đầu vào, số liệu cần đo, cách xử lý kết nối sau lỗi và điều kiện cho phép thử lại thao tác ghi. Giải thích vì sao tạo thêm tác vụ không phải lời giải mặc định.
4. **Thiết kế ngân sách kết nối.** Một môi trường giả định có giới hạn 36 kết nối, dành riêng 6 cho vận hành. Có 3 tiến trình web, mỗi tiến trình có một pool tối đa 8 kết nối, và 2 worker nền, mỗi worker có pool tối đa 4. Giả sử các pool không có overflow, không có bản sao hay thành phần khác. Tính tổng hiện tại, phần vượt ngân sách ứng dụng và mức pool tối đa đồng đều cho mỗi tiến trình web nếu giữ nguyên worker nền. Nộp phép tính cùng hai điều kiện cần kiểm tra nếu chuyển web sang driver async.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Tình huống A:** Ưu tiên driver đồng bộ vì các bước phụ thuộc tuần tự và không có thời gian chờ I/O độc lập cần tận dụng. Thiết kế này ít lớp điều phối hơn và dễ theo dõi commit, rollback. Nếu CLI sau này phải chờ nhiều API độc lập đồng thời, có thể cân nhắc async sau khi kiểm tra toàn bộ thư viện tương thích; không đổi chỉ vì async có vẻ mới hơn.
2. **Tình huống B:** Kiểm tra lời gọi đồng bộ có chặn event loop, thay vì suy từ triệu chứng rằng cơ sở dữ liệu thiếu kết nối. Phương án thứ nhất là chuyển handler, nghiệp vụ và truy vấn sang API async tương thích; phương án thứ hai là giữ đơn vị việc đồng bộ trong cơ chế thread có giới hạn được hỗ trợ, với kết nối quản lý đúng luồng. Hàm tra cứu trả `None` khi thiếu mã hàng, lớp HTTP ánh xạ theo hợp đồng không tìm thấy. Hai kiểm tra: dùng fixture cục bộ mô phỏng chờ có giới hạn để xem tác vụ không truy vấn còn được điều phối, và kiểm tra mã `ERASER` trả kết quả không tìm thấy, không gây lỗi truy cập `row[0]`. Đo lại sau sửa vì tăng pool không loại bỏ lời gọi chặn.
3. **Tình huống C:** Giới hạn số đơn vị công việc đồng thời và thời gian chờ lấy kết nối; khi quá ngưỡng thì từ chối có kiểm soát hoặc xếp vào hàng đợi có giới hạn. Đo thời gian chờ pool, độ trễ truy vấn, số lỗi, tải cơ sở dữ liệu và thời gian giữ giao dịch để xác định nút thắt. Sau timeout, không coi thao tác ghi là đã bị hủy hoặc đã thất bại: kiểm tra cơ chế hủy của driver, rollback nếu phù hợp hoặc loại kết nối hỏng, chỉ trả kết nối ở trạng thái hợp lệ. Chỉ retry khi xác định được thao tác chưa commit hoặc có cơ chế lũy đẳng đáng tin cậy để tránh ghi trùng. Tạo thêm tác vụ lúc cơ sở dữ liệu bão hòa chỉ làm tăng áp lực và hàng đợi.
4. **Ngân sách:** Ứng dụng có `36 - 6 = 30` kết nối. Hiện tại `3 × 8 + 2 × 4 = 32`, vượt ngân sách ứng dụng 2 kết nối dù chưa vượt giới hạn tổng của môi trường. Giữ worker nền dùng tối đa 8 thì web còn 22; pool đồng đều tối đa là `floor(22 / 3) = 7`. Khi đó ứng dụng dùng tối đa `3 × 7 + 8 = 29`, còn 7 kết nối, gồm 6 đã dành riêng cho vận hành và 1 chưa phân bổ. Chuyển async phải kiểm tra tính tương thích của engine/session/driver và giới hạn đồng thời cùng thời gian chờ pool; số coroutine không làm ngân sách 30 tự tăng. Các số trên là trần cấu hình, không khẳng định mọi kết nối luôn được mở.

</details>

## Câu hỏi tự kiểm tra

1. Đồng thời khác song song ở điểm nào, và driver async chủ yếu hỗ trợ điều gì?
2. Vì sao một hàm có `async def` vẫn có thể chặn event loop?
3. `aiosqlite` có dùng cùng cơ chế với mọi driver mạng async không? Điều đó ảnh hưởng thế nào đến kết luận về khả năng ghi song song?
4. Trong bản `sqlite3`, tại sao cần cả `with connection` lẫn `closing(...)`?
5. Vì sao cùng một truy vấn chậm chưa đủ để kết luận phải đổi sang driver async?
6. API async của ORM có tự làm cho mọi driver đồng bộ trở nên tương thích không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Đồng thời** là có nhiều công việc đang tiến hành, còn **song song** là thực sự thực thi cùng lúc trên nhiều đơn vị thực thi. Async chủ yếu tổ chức việc nhường quyền trong lúc chờ I/O, nên nhiều tác vụ có thể tiến triển mà không cần mỗi tác vụ chiếm một luồng riêng trong thời gian chờ.
2. `async def` chỉ tạo giao diện coroutine, không tự thay thế lời gọi đồng bộ bên trong. Một lời gọi chặn hoặc vòng tính toán dài không nhường quyền vẫn giữ luồng chạy event loop, vì thế tác vụ khác phải đợi.
3. Không. `aiosqlite` điều phối công việc qua một luồng nền và hàng đợi cho mỗi kết nối; driver mạng async có thể dùng I/O không chặn trực tiếp. Giao diện `await` không xóa giới hạn khóa ghi của SQLite, nên không thể suy ra rằng mọi thao tác ghi sẽ chạy song song.
4. Khối context của connection xử lý commit hoặc rollback theo trạng thái giao dịch, nhưng không tự đóng connection. `closing(...)` đảm nhận đóng tài nguyên khi thoát khối, kể cả lúc có ngoại lệ; hai trách nhiệm này khác nhau.
5. Async không thay đổi kế hoạch thực thi SQL hay năng lực cơ sở dữ liệu. Cần đo xem nút thắt là truy vấn, khóa, thời gian chờ pool hay event loop bị chặn; tối ưu câu SQL hoặc giao dịch có thể giải quyết trực tiếp hơn việc chuyển driver.
6. Không. Engine, session và driver phải là tổ hợp được hỗ trợ; API async của ORM vẫn cần lớp thực thi tương thích theo tài liệu. Chỉ đổi URL hoặc thêm `await` vào kết quả từ API đồng bộ không tạo ra tích hợp async đúng.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ ứng dụng là CLI, WSGI, ASGI hay worker và loại công việc phải chờ I/O.
- [ ] Kiểm tra tổ hợp Python, driver, hệ quản trị, ORM và máy chủ theo các phiên bản triển khai.
- [ ] Xác nhận không có lời gọi cơ sở dữ liệu đồng bộ trực tiếp trên đường event loop cần không chặn.
- [ ] Với nhánh thread, kiểm tra quy tắc thread-safety và nơi tạo, sử dụng, đóng kết nối.
- [ ] Kiểm tra truy vấn dùng tham số theo cú pháp driver, không ghép chuỗi từ đầu vào.
- [ ] Chạy hai chương trình mẫu trong môi trường cục bộ và đối chiếu đầu ra `12`; thử mã không tồn tại trả `None`.
- [ ] Kiểm chứng commit khi thành công, rollback khi lỗi và đóng hoặc trả kết nối đúng phạm vi.
- [ ] Tính tổng trần kết nối của mọi tiến trình, bản sao, worker và overflow nếu có, không vượt phần được phân bổ.
- [ ] Đặt giới hạn chờ pool, kết nối, truy vấn và thời hạn tổng; kiểm tra đường timeout hoặc hủy không tái dùng kết nối lỗi.
- [ ] So sánh hiệu năng với cùng truy vấn và ngân sách tài nguyên; không dùng fixture SQLite để kết luận về hành vi hệ quản trị khác.

## Tổng kết

Lựa chọn tốt là lựa chọn khớp với mô hình thực thi và nhu cầu thực tế của ứng dụng. Driver đồng bộ giúp giữ sự đơn giản khi công việc tuần tự hoặc đã được bố trí trên luồng phù hợp. Driver bất đồng bộ giúp phối hợp nhiều công việc chờ I/O, với điều kiện đường đi liên quan không chặn event loop và tài nguyên được giới hạn rõ ràng. Không lựa chọn nào thay thế được quản lý giao dịch, đóng kết nối, kiểm thử và đo tải.

## Tài liệu tham khảo

- [Python: sqlite3](https://docs.python.org/3/library/sqlite3.html): Tra cứu tham số hóa truy vấn, context manager, vòng đời connection và quy tắc dùng kết nối giữa các luồng.
- [aiosqlite: Tài liệu chính thức](https://aiosqlite.omnilib.dev/en/stable/): Tra cứu API async, context manager và mô hình luồng nền cùng hàng đợi trên mỗi kết nối.
- [Python: Coroutines and Tasks](https://docs.python.org/3/library/asyncio-task.html): Tra cứu điều phối tác vụ, timeout, hủy và cách đưa hàm chặn sang thread bằng `asyncio.to_thread()`.
- [SQLAlchemy: Asynchronous I/O](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html): Tra cứu engine, driver, session async tương thích và quyền sở hữu session khi có tác vụ đồng thời.
- [Psycopg 3: Concurrent operations](https://www.psycopg.org/psycopg3/docs/advanced/async.html): Đối chiếu API đồng bộ, bất đồng bộ và các giới hạn khi chia sẻ kết nối trong thao tác đồng thời.
