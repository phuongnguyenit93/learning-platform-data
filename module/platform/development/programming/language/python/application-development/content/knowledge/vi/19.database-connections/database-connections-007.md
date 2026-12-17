# Vòng đời connection, cursor và dọn dẹp khi có lỗi

> **Trọng tâm bài học:** Theo dõi riêng vòng đời connection, cursor và transaction trên cả đường thành công lẫn đường phát sinh ngoại lệ. **Nguyên tắc cốt lõi:** Chủ sở hữu phải kết thúc đúng trách nhiệm của mình, giữ được lỗi gốc và không coi việc đóng tài nguyên là bằng chứng rằng dữ liệu đã hoặc chưa được commit.

## Mục tiêu học tập

- Phân biệt tác dụng của đóng cursor, kết thúc transaction và đóng/trả connection.
- Xác định quyền sở hữu tài nguyên và transaction trong hợp đồng hàm.
- Áp dụng context manager để dọn cursor và connection mà vẫn rollback đúng ranh giới.
- Kiểm chứng đường lỗi khi mở tài nguyên, đọc dữ liệu, commit và dọn dẹp bằng fixture giả.
- Đánh giá khi nào retry thao tác ghi có thể tạo bản ghi trùng.

Trong một ứng dụng Python, chạy được câu SQL chưa đủ. Một lệnh CLI có thể giữ khóa đến khi tiến trình thoát; một API có thể trả connection lỗi về pool; một tác vụ nền có thể nuốt ngoại lệ rồi vô tình ghi nhận một phần công việc. Để tránh các lỗi này, cần xác định rõ ai sở hữu connection, ai kết thúc transaction và ai dọn cursor khi công việc không đi đến cuối hàm.

Bài này thuộc phần **Kết nối cơ sở dữ liệu** của nội dung xây dựng và phát hành ứng dụng Python. Các ví dụ dùng dữ liệu giả trong SQLite chạy cục bộ, không cần thông tin đăng nhập hay máy chủ cơ sở dữ liệu. Trọng tâm là vòng đời tài nguyên và đường đi của ngoại lệ, không phải thiết kế lược đồ hay tối ưu truy vấn.

## Connection, transaction và cursor là ba khái niệm khác nhau

**Connection** là đối tượng đại diện cho một phiên làm việc với cơ sở dữ liệu. Với cơ sở dữ liệu qua mạng, nó thường gắn với một kết nối đến máy chủ; với SQLite, nó gắn với một cơ sở dữ liệu trong tệp hoặc trong bộ nhớ. Connection có thể mang trạng thái như transaction đang mở, cấu hình phiên hoặc lỗi giao tiếp.

**Transaction** là ranh giới xác nhận một nhóm thay đổi. `commit()` xác nhận transaction; `rollback()` hủy các thay đổi chưa được xác nhận trong transaction đó. Một connection có thể phục vụ nhiều transaction nối tiếp nhau. Đóng cursor không phải là kết thúc transaction, và đóng connection không thay thế cho quyết định commit hay rollback rõ ràng.

**Cursor** là đối tượng dùng để thực thi câu lệnh và truy xuất kết quả trong giao diện kiểu Python DB-API. Tùy driver và chế độ sử dụng, cursor có thể giữ bộ đệm phía client, con trỏ phía server hoặc các tài nguyên khác. Không nên suy ra rằng mọi cursor đều tải hết kết quả vào bộ nhớ ngay khi `execute()` hoàn thành.

| Thao tác | Ý nghĩa chính | Không được mặc định suy ra |
| --- | --- | --- |
| `connection.cursor()` | Tạo đối tượng thực thi/truy xuất kết quả | Một transaction mới luôn bắt đầu tại đây |
| `cursor.execute(...)` | Gửi hoặc thực thi câu lệnh | Thay đổi đã được commit |
| `cursor.fetchone()` / `fetchmany()` | Lấy kết quả theo phần | Tài nguyên của cursor đã được giải phóng |
| `cursor.close()` | Kết thúc sử dụng cursor | Connection đã đóng hoặc transaction đã kết thúc |
| `connection.commit()` | Xác nhận transaction theo chế độ của driver | Cursor và connection đã được đóng |
| `connection.rollback()` | Hủy transaction đang chờ xác nhận | Mọi ảnh hưởng ngoài cơ sở dữ liệu cũng được hoàn tác |
| `connection.close()` | Kết thúc sử dụng connection sở hữu trực tiếp | Công việc chưa commit đã được lưu |

Thời điểm bắt đầu transaction, hành vi autocommit và khả năng dùng context manager phụ thuộc driver. Cần đọc hợp đồng của driver trước khi mang một mẫu từ SQLite sang PostgreSQL, MySQL hoặc một thư viện bất đồng bộ.

## Xác định chủ sở hữu trước khi viết `finally`

Một nguyên tắc thực dụng là: **lớp nào nhận trách nhiệm sở hữu tài nguyên thì lớp đó phải kết thúc hoặc chuyển giao trách nhiệm ấy một cách rõ ràng**.

- Hàm tự mở connection để hoàn thành một công việc độc lập thường phải đóng nó.
- Hàm nhận connection từ bên ngoài thường chỉ mượn nó. Không tự đóng connection trừ khi giao diện hàm quy định việc chuyển quyền sở hữu.
- Hàm tạo cursor cho truy vấn nội bộ thường đóng cursor đó trước khi trả về.
- Nếu hàm trả một cursor hoặc luồng kết quả để bên gọi đọc tiếp, giao diện phải nói rõ bên gọi chịu trách nhiệm đóng, kể cả khi dừng đọc sớm.
- Người sở hữu transaction có thể khác người tạo cursor. Một lớp nghiệp vụ có thể phối hợp nhiều hàm truy cập dữ liệu trong cùng một transaction.

Ví dụ, thao tác tạo bản ghi giả rồi ghi lịch sử của bản ghi đó nên được một lớp bên ngoài bao trong cùng transaction. Nếu từng hàm nhỏ tự `commit()`, lỗi ở bước ghi lịch sử sẽ không thể hủy bước đã commit trước đó.

Một hợp đồng hàm nên trả lời đủ ba câu hỏi:

1. Connection được cấp từ đâu và phải được trả về đâu?
2. Ai quyết định commit hoặc rollback?
3. Kết quả trả về còn phụ thuộc connection/cursor đang mở hay đã được tách thành dữ liệu Python?

Đối với một danh sách nhỏ, trả về danh sách tuple hoặc đối tượng dữ liệu đã đọc xong thường đơn giản hơn trả về cursor. Với tập dữ liệu lớn, cần giao diện streaming có cơ chế đóng khi kết thúc hoặc bị hủy; không đổi sang `fetchall()` chỉ để né quản lý tài nguyên.

## Vòng đời của một đơn vị công việc

Luồng dưới đây minh họa đơn vị công việc sở hữu transaction; mọi nhánh dọn dẹp phải tiếp tục xử lý tài nguyên còn lại ngay cả khi một bước dọn dẹp gặp lỗi:

```mermaid
flowchart TD
    A["Nhận hoặc mở connection"] --> B["Tạo cursor"]
    B --> C["Thực thi và đọc đủ dữ liệu"]
    C --> D["Kết thúc sử dụng cursor"]
    D --> E["Commit đơn vị công việc"]
    E --> F["Đóng hoặc trả connection theo hợp đồng"]
    F --> G["Trả dữ liệu đã tách khỏi cursor"]
    F -->|Lỗi sau commit| M["Báo lỗi dọn dẹp; không suy ra commit thất bại"]
    B -->|Lỗi| H["Giữ ngoại lệ gốc"]
    C -->|Lỗi| H
    D -->|Lỗi| H
    E -->|Lỗi| H
    H --> I["Thử rollback nếu connection còn dùng được"]
    I --> J["Thử đóng cursor còn tồn tại; ghi nhận lỗi dọn dẹp"]
    J --> K["Đóng, trả hoặc loại connection theo hợp đồng"]
    K --> L["Truyền lỗi; không retry mù khi commit chưa rõ"]
    A -->|Không mở được| L
```

Thứ tự cụ thể giữa đóng cursor và commit có thể phụ thuộc driver. Ví dụ, một cursor phía server có thể bị vô hiệu hóa khi transaction kết thúc. Điểm bắt buộc là phải hoàn tất việc dùng kết quả ở đúng phạm vi và không để cursor tiếp tục được dùng sau khi tài nguyên nền đã bị trả đi.

### Mở được đến đâu, dọn đến đó

Không phải lỗi nào cũng xảy ra sau khi mọi tài nguyên đã tồn tại:

- `connect()` thất bại: chưa có connection để đóng.
- Tạo cursor thất bại: connection vẫn phải được xử lý.
- `execute()` thất bại: cursor và connection có thể vẫn đang mở; transaction có thể cần rollback.
- `fetchone()` hoặc vòng lặp đọc dữ liệu thất bại: việc thực thi thành công trước đó không bảo đảm việc đọc sẽ thành công.
- `commit()` thất bại: không được báo thành công chỉ vì phần thân hàm đã chạy xong.
- `rollback()` hoặc `close()` thất bại: vẫn cần thử dọn các tài nguyên còn lại và tránh che mất lỗi gốc.

Không dựa vào việc biến cục bộ ra khỏi phạm vi, bộ gom rác hoặc tiến trình sắp thoát để giải phóng connection. Trong API và worker sống lâu, rò rỉ nhỏ có thể làm cạn pool sau nhiều yêu cầu.

## Sản phẩm mẫu: tách phạm vi transaction và phạm vi connection

Kịch bản là lệnh CLI nhập nhãn vào bảng `labels` có tên duy nhất. Đầu vào gồm lô hợp lệ `["nhap"]` rồi lô `["cho-duyet", "nhap"]`; yêu cầu là mỗi lô được lưu trọn vẹn hoặc không lưu dòng nào. Sản phẩm dưới đây tự tạo cơ sở dữ liệu trong bộ nhớ, thực thi hai lô và đối chiếu kết quả, không đọc hay sửa dữ liệu thật.

Trong `sqlite3`, context manager của connection quản lý việc commit/rollback transaction theo cấu hình đang dùng; **nó không tự đóng connection khi ra khỏi `with`**. Mặt khác, `contextlib.closing()` chỉ gọi `close()` khi rời phạm vi, không tự thiết lập chính sách transaction.

Ví dụ sau ghép hai trách nhiệm đó. Mẫu dùng `isolation_level="DEFERRED"` theo chế độ quản lý transaction truyền thống của `sqlite3`; không cấu hình `autocommit=True`. Trên Python từ 3.12, giả định tương ứng là `autocommit=sqlite3.LEGACY_TRANSACTION_CONTROL`, hiện là giá trị mặc định; trên bản cũ hơn không có tham số này. Nếu dự án đổi sang chế độ transaction khác, cần điều chỉnh mẫu theo chế độ đó, không giữ nguyên giả định về `with connection`.

```python
import sqlite3
from contextlib import closing


def add_labels(connection, labels):
    # Hàm mượn connection nhưng được giao quyền sở hữu transaction này.
    # Không lồng hàm này vào một transaction nghiệp vụ lớn hơn.
    with connection:
        with closing(connection.cursor()) as cursor:
            cursor.executemany(
                "INSERT INTO labels (name) VALUES (?)",
                [(name,) for name in labels],
            )


def main():
    with closing(
        sqlite3.connect(":memory:", isolation_level="DEFERRED")
    ) as connection:
        with closing(connection.cursor()) as cursor:
            cursor.execute(
                "CREATE TABLE labels ("
                "id INTEGER PRIMARY KEY, "
                "name TEXT NOT NULL UNIQUE)"
            )

        add_labels(connection, ["nhap"])

        try:
            # Dòng đầu của lô hợp lệ; dòng sau trùng tên đã có.
            add_labels(connection, ["cho-duyet", "nhap"])
        except sqlite3.IntegrityError:
            print("Lô dữ liệu lỗi đã được rollback.")

        with closing(connection.cursor()) as cursor:
            cursor.execute("SELECT name FROM labels ORDER BY id")
            names = [row[0] for row in cursor.fetchall()]

        # Cả lô bị hủy, nên "cho-duyet" không được lưu một phần.
        assert names == ["nhap"]
        print(names)

    # Đến đây connection đã đóng; names vẫn là dữ liệu Python độc lập.


if __name__ == "__main__":
    main()
```

Kết quả dự kiến:

```text
Lô dữ liệu lỗi đã được rollback.
['nhap']
```

Các mốc cần chú ý:

1. `closing(connection.cursor())` đóng cursor khi `executemany()` thành công hoặc phát sinh ngoại lệ.
2. Ngoại lệ được thoát ra khỏi `with connection`, nên transaction của lô lỗi được rollback. Bắt lỗi ở bên ngoài phạm vi transaction giữ đúng ý nghĩa này.
3. Sau rollback, connection vẫn mở để chạy truy vấn đối chiếu.
4. `closing(...)` ngoài cùng đóng connection, kể cả khi truy vấn đối chiếu hoặc `assert` gặp lỗi.
5. Danh sách `names` được tạo trước khi đóng connection, vì vậy bên ngoài không cần cursor còn sống để đọc nó.

Ba lựa chọn thiết kế và lý do:

- **Hai phạm vi riêng:** `with connection` quyết định transaction, `closing(connection)` quyết định tuổi thọ connection. Tách chúng tránh kết luận sai rằng commit đồng nghĩa với giải phóng connection.
- **Transaction theo lô:** `add_labels` chỉ phù hợp khi được giao toàn quyền cho một lô độc lập. Nhờ vậy, nhánh ngoại lệ trùng `"nhap"` hủy cả dòng `"cho-duyet"`, thay vì để một lô thành công một phần.
- **Trả dữ liệu đã đọc xong:** Danh sách nhỏ `names` được vật chất hóa trong phạm vi cursor, nên vẫn dùng được sau khi connection đóng. Không áp dụng cách tải hết này một cách máy móc cho kết quả lớn.

Trường hợp biên lô rỗng không thêm dòng nào; hàm vẫn kết thúc phạm vi transaction và đóng cursor như bình thường. Nhánh ngoại lệ chính là vi phạm `UNIQUE`: lỗi được bắt bên ngoài phạm vi transaction, sau đó truy vấn đối chiếu vẫn dùng được connection còn mở.

Dấu `?` là kiểu placeholder dùng trong ví dụ SQLite. Driver khác có thể dùng kiểu khác. Luôn truyền tham số qua API của driver thay vì ghép chuỗi dữ liệu vào câu SQL.

### Vì sao vị trí bắt lỗi lại quan trọng?

Mẫu sau có thể làm context manager nhìn thấy một khối kết thúc bình thường, dù một phần công việc đã thất bại:

```python
# Minh họa cách đặt khối except không phù hợp.
with connection:
    try:
        cursor.executemany(statement, batch)
    except sqlite3.IntegrityError:
        print("Bỏ qua lỗi")
```

Nếu một số lần chèn trong lô đã thành công và chỉ câu lệnh lỗi bị hủy, phần trước đó có thể vẫn còn trong transaction. Vì lỗi đã bị nuốt, context manager có thể commit những thay đổi còn lại. Cách sửa là để lỗi đi ra ngoài phạm vi transaction hoặc thiết kế chính sách rollback tường minh. Chỉ tiếp tục sau lỗi khi đó là hành vi nghiệp vụ đã được xác định, không phải vì muốn tránh thấy traceback.

Đừng giả định rằng mọi connection hỗ trợ `with` đều giống `sqlite3`. Có driver đóng connection khi thoát context, có driver chỉ quản lý transaction, và có cursor không hỗ trợ context manager. `contextlib.closing()` dùng được cho đối tượng có `close()`, nhưng vẫn không thay thế việc hiểu hợp đồng đó.

## Khi lỗi dọn dẹp xuất hiện cùng lỗi nghiệp vụ

`finally` giúp khối dọn dẹp được chạy khi rời phạm vi, nhưng không bảo đảm các lệnh trong đó luôn thành công. Nếu `cursor.close()` phát sinh lỗi trước `connection.close()`, lệnh đóng connection có thể không được gọi. Nếu một ngoại lệ mới thoát ra từ `finally`, nó có thể trở thành lỗi mà bên gọi nhìn thấy thay cho lỗi ban đầu.

Với đoạn mã đơn giản và tài nguyên cục bộ, context manager giúp giữ mã ngắn. Với lớp hạ tầng cần ghi log đầy đủ, cần có chính sách rõ hơn. Khung đồng bộ sau minh họa chính sách đó cho **connection do hàm tự mở và sở hữu**, không phải connection mượn từ pool:

```python
import logging

logger = logging.getLogger(__name__)


def run_owned_transaction(open_connection, operation):
    """operation(cursor) phải trả dữ liệu đã đọc xong, không trả cursor/generator."""
    connection = None
    cursor = None
    failed = False

    try:
        connection = open_connection()
        cursor = connection.cursor()
        result = operation(cursor)
        connection.commit()
        return result
    except BaseException:
        # Chỉ bắt rộng để dọn tài nguyên rồi ném lại, không nuốt lỗi.
        failed = True
        if connection is not None:
            try:
                connection.rollback()
            except Exception:
                logger.exception("Rollback thất bại khi đang xử lý lỗi gốc")
        raise
    finally:
        cleanup_errors = []
        for name, resource in (
            ("cursor", cursor),
            ("connection", connection),
        ):
            if resource is None:
                continue
            try:
                resource.close()
            except Exception as error:
                cleanup_errors.append(error)
                logger.exception("Không đóng được %s", name)

        if cleanup_errors and not failed:
            # Đã thử đóng cả hai tài nguyên trước khi báo lỗi dọn dẹp.
            raise cleanup_errors[0]
```

Khung này giả định driver có transaction với `commit()`/`rollback()` hoạt động theo cấu hình được chọn, không bật autocommit để từng câu lệnh tự xác nhận. `operation` không được tự commit, rollback, đóng tài nguyên hoặc để lại kết quả lazy cho bên gọi. Khi ghép vào ứng dụng, cần kiểm tra các giả định đó ngay tại lớp cấu hình connection.

Ở đường lỗi, `raise` không đối số truyền tiếp ngoại lệ gốc. Lỗi rollback và lỗi đóng tài nguyên được ghi lại để điều tra nhưng không thay thế lỗi gốc. Ở đường thành công, lỗi đóng tài nguyên vẫn được báo sau khi đã thử đóng các đối tượng còn lại. `BaseException` chỉ được dùng ở ranh giới dọn dẹp rồi ném lại, không phải để biến tín hiệu dừng chương trình thành kết quả thành công. Việc mất điện hoặc tiến trình bị kết thúc cưỡng bức vẫn có thể khiến mã dọn dẹp không chạy.

Chính sách giữ lỗi gốc trong khung áp dụng cho lỗi dọn dẹp thuộc `Exception`. Một tín hiệu dừng mới như `KeyboardInterrupt` xuất hiện ngay trong lúc rollback/đóng vẫn có thể ngắt việc dọn; khung không cam kết chống mọi dạng gián đoạn.

Một chi tiết quan trọng: **lỗi sau commit không có nghĩa là thay đổi chưa được lưu**. Trong khung trên, nếu commit thành công nhưng đóng connection thất bại, bên gọi vẫn nhận lỗi. Không tự động chạy lại toàn bộ thao tác ghi chỉ vì nhận một ngoại lệ.

Tương tự, khi mất mạng lúc commit, có thể không biết máy chủ đã xác nhận transaction hay chưa. Một lần rollback tiếp theo thất bại cũng không chứng minh transaction chưa commit. Trường hợp kết quả không xác định cần được đối chiếu bằng mã thao tác hoặc thiết kế chống ghi trùng phù hợp; quản lý tài nguyên đơn thuần không giải quyết được tính an toàn của retry.

Không ghi mật khẩu, chuỗi kết nối có thông tin xác thực hoặc toàn bộ tham số chứa dữ liệu riêng tư vào log dọn dẹp. Log nên đủ để biết giai đoạn lỗi và mã theo dõi yêu cầu, nhưng vẫn tuân thủ cách che dữ liệu của ứng dụng.

## Áp dụng trong CLI, dịch vụ web và tác vụ nền

### Công cụ dòng lệnh

Một lệnh ngắn có thể mở connection ở đầu đơn vị công việc và đóng trước khi trả mã thoát. Nếu xử lý nhiều lô độc lập, cần xác định mỗi lô là một transaction hay toàn bộ lệnh là một transaction. Không kéo dài transaction chỉ vì tiến trình chưa kết thúc.

### Dịch vụ WSGI hoặc ASGI

Một request thường mượn connection từ pool khi thực sự cần và trả lại sau khi công việc cơ sở dữ liệu hoàn tất. Không dùng một connection toàn cục có transaction đang mở để chia sẻ tùy ý giữa nhiều request, thread hoặc coroutine. Chỉ chia sẻ theo khả năng và hợp đồng đồng thời mà driver/thư viện cung cấp.

Với pool, `close()` trên một đối tượng bao có thể chỉ trả connection về pool, còn việc đóng kết nối vật lý do pool quyết định. Ưu tiên API mượn/trả và cơ chế reset của thư viện. Trước khi tái sử dụng, connection không được mang transaction bỏ dở hoặc trạng thái hỏng sang người mượn sau; connection không còn dùng được phải được loại khỏi pool theo API tương ứng.

Không giữ transaction trong lúc gọi một API ngoài, gửi thông báo hoặc chờ thao tác người dùng nếu các việc đó không cần nằm trong cùng ranh giới cơ sở dữ liệu. Thời gian giữ khóa và chiếm connection tăng theo khoảng chờ đó. Rollback cũng không thu hồi được một HTTP request hay thông báo đã gửi thành công.

Trong ASGI, dùng đúng driver và context manager bất đồng bộ nếu chọn đường truy cập dữ liệu async. Khi request bị hủy, vẫn cần rollback và trả tài nguyên; cách bảo vệ phần dọn dẹp trước tín hiệu hủy phụ thuộc thư viện. Không chép nguyên khung đồng bộ ở trên sang async rồi bỏ qua `await`, cơ chế hủy hoặc timeout của pool.

### Tác vụ nền

Worker nên nhận connection cho từng đơn vị công việc hoặc từng lô có ranh giới rõ. Nếu một job gặp lỗi và tiến trình tiếp tục nhận job mới, connection còn transaction lỗi không được đi theo sang job tiếp theo. Retry job là một quyết định riêng: cần biết trạng thái commit và khả năng chống xử lý trùng, không chỉ biết cursor đã đóng.

### Streaming kết quả

Nếu hàm trả một generator, phần thân generator có thể chưa chạy tại thời điểm hàm trả về. Ngược lại, một connection mở trong `with` của hàm ngoài có thể đã đóng trước lúc bên gọi bắt đầu duyệt kết quả. Cần chọn một trong hai hợp đồng:

- Đọc xong trong phạm vi connection rồi trả dữ liệu độc lập, nếu dung lượng phù hợp.
- Cho luồng kết quả sở hữu phạm vi tài nguyên và yêu cầu bên gọi đóng nó khi đọc xong hoặc dừng sớm.

Với phản hồi HTTP dạng streaming, vòng đời phản hồi có thể dài hơn vòng đời hàm xử lý request. Phải gắn dọn dẹp với lúc stream hoàn tất hoặc bị ngắt, không chỉ với lúc hàm trả về đối tượng phản hồi.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ viết `with sqlite3.connect(...) as connection` rồi cho rằng connection đã đóng | Context này quản lý transaction, không đóng connection; ứng dụng sống lâu có thể rò rỉ tài nguyên | Bọc connection sở hữu bằng `closing(...)` hoặc đóng trong `finally`; kiểm thử `close()` được gọi trên cả đường thành công và lỗi |
| Bắt rồi bỏ qua `IntegrityError` ngay trong phạm vi transaction | Context thấy kết thúc bình thường và có thể commit phần đầu của lô | Bắt lỗi bên ngoài `with connection`, hoặc rollback tường minh theo hợp đồng trước khi tiếp tục |
| Hàm con mượn connection nhưng tự `commit()` hoặc `close()` | Phá transaction chung hoặc làm bên gọi dùng connection đã đóng | Hàm con chỉ đóng cursor do nó tạo; chủ sở hữu bên ngoài quyết định commit/rollback và vòng đời connection |
| Đặt hai lệnh `cursor.close()` rồi `connection.close()` trong một `finally` mà không cô lập lỗi | Nếu đóng cursor lỗi, lệnh đóng connection không chạy; lỗi mới còn có thể che lỗi gốc | Thử đóng từng tài nguyên trong khối xử lý riêng, ghi nhận lỗi phụ và truyền tiếp lỗi gốc như khung `run_owned_transaction` |
| Trả cursor hoặc generator rồi đóng connection trước khi bên gọi đọc | Kết quả lazy còn phụ thuộc tài nguyên đã hết hạn; lỗi chỉ xuất hiện khi duyệt | Trả dữ liệu đã đọc xong cho kết quả nhỏ, hoặc cung cấp phạm vi context rõ ràng để bên gọi đọc và đóng stream |
| Thấy lỗi `close()` sau commit rồi chạy lại toàn bộ lệnh ghi | Đóng lỗi không đảo ngược transaction đã xác nhận; retry có thể ghi trùng | Phân biệt giai đoạn lỗi, đối chiếu mã thao tác và chỉ retry theo chính sách chống trùng của ứng dụng |
| Trả connection đang lỗi về pool như connection bình thường | Người mượn sau nhận transaction bỏ dở hoặc phiên không còn dùng được | Thử rollback/reset theo API pool; nếu không khôi phục được thì đánh dấu loại bỏ theo thư viện thay vì tái sử dụng |

## Tự kiểm tra đường thành công và đường lỗi

Ngoài kiểm tra dữ liệu cuối cùng, hãy kiểm tra cả quyền sở hữu và thứ tự kết thúc tài nguyên. Có thể dùng cơ sở dữ liệu trong bộ nhớ cho hành vi transaction, và đối tượng giả ghi lại lời gọi cho các lỗi khó tạo một cách ổn định.

| Tình huống | Điều cần xác minh |
| --- | --- |
| Không mở được connection | Không gọi phương thức trên biến chưa được gán; lỗi được truyền tiếp |
| Mở connection nhưng tạo cursor lỗi | Connection vẫn được dọn; rollback theo chính sách transaction |
| Một câu lệnh giữa lô ghi lỗi | Không commit phần đã chạy khi yêu cầu là tất cả hoặc không có gì |
| Đọc kết quả lỗi | Cursor và connection vẫn kết thúc đúng phạm vi |
| Commit lỗi | Không báo thành công; không retry mù khi kết quả commit chưa rõ |
| Rollback lỗi | Giữ được lỗi gốc, ghi nhận lỗi rollback, không tái sử dụng connection hỏng |
| Đóng cursor lỗi | Vẫn thử đóng/trả connection; không bỏ qua phần dọn còn lại |
| Bên gọi dừng streaming sớm | Có đường đóng tài nguyên mà không phải chờ bộ gom rác |
| Dùng connection mượn | Hàm con không tự đóng hoặc commit ngoài hợp đồng |

## Bài thực hành

Các bài dưới đây dùng fixture cục bộ hoặc đối tượng giả, không kết nối máy chủ thật.

1. **Đọc bằng connection mượn.** Bên gọi đã tạo bảng SQLite `items(id INTEGER PRIMARY KEY, name TEXT)` trong bộ nhớ, chèn `(2, "hai")`, `(1, "mot")` và commit. Viết `load_ids(connection)` trả danh sách ID tăng dần, không commit/rollback hay đóng connection. Đầu ra cần có mã hàm, kết quả mong đợi và cách kiểm chứng cursor đã đóng nhưng connection còn dùng được.
2. **Hủy nguyên lô khi trùng dữ liệu.** Fixture độc lập có bảng `queue_items(code TEXT NOT NULL UNIQUE)` và dòng `"seed"` đã commit; connection dùng chế độ transaction SQLite truyền thống, không có transaction ngoài đang mở. Viết `append_batch(connection, codes)` sở hữu transaction của lô nhưng không sở hữu connection. Với đầu vào `["new", "seed"]`, yêu cầu truyền `IntegrityError`, đóng cursor và truy vấn sau lỗi chỉ thấy `"seed"`. Nêu thêm kết quả với lô rỗng.
3. **Đọc dấu vết lỗi kép.** Dùng đối tượng giả cho `run_owned_transaction` ở trên: mỗi phương thức ghi tên sự kiện vào danh sách trước khi trả về hoặc phát sinh lỗi. Lập dấu vết và ngoại lệ cuối cho bốn ca độc lập: mở connection lỗi; tạo cursor lỗi; `operation` ném `ValueError("bad-row")` trong khi rollback và đóng cursor cũng lỗi; operation và commit thành công nhưng đóng connection lỗi. Các bước không được chỉ định lỗi đều thành công. Đầu ra là bảng bốn dòng, có kết luận ca nào không được retry mù.
4. **Thiết kế stream đóng khi dừng sớm.** Fixture `open_connection()` trả connection SQLite trong bộ nhớ dùng chế độ truyền thống, bảng `entries(code TEXT)` có ba dòng `"a"`, `"b"`, `"c"` đã commit, không có transaction đang mở. Thiết kế context manager `scan_codes(open_connection)` tự sở hữu connection và cursor, chỉ thực thi `SELECT code FROM entries ORDER BY code`. Bên gọi đọc đúng một dòng rồi `break`. Đầu ra gồm mã context manager, cách gọi và thứ tự đóng dự kiến; phải đóng cả hai tài nguyên khi thân `with` ném lỗi. Giả định các thao tác đóng của fixture này không phát sinh lỗi; giải thích giới hạn khi chuyển sang driver khác.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Chỉ tạo và đóng cursor trong hàm mượn connection:

   ```python
   from contextlib import closing


   def load_ids(connection):
       with closing(connection.cursor()) as cursor:
           cursor.execute("SELECT id FROM items ORDER BY id")
           return [row[0] for row in cursor.fetchall()]
   ```

   Kết quả là `[1, 2]`. Dùng cursor giả hoặc wrapper ghi nhận `close()` để xác minh một lần đóng khi trả kết quả và khi `fetchall()` lỗi; sau lời gọi thành công, bên sở hữu có thể dùng cursor mới thực thi `SELECT 1`. Như vậy không nhầm việc cursor đã đóng với việc connection đã đóng. Hàm không quyết định transaction vì bên gọi có thể đang phối hợp nhiều thao tác khác.

2. Để ngoại lệ ra khỏi phạm vi transaction trước khi bên gọi bắt nó:

   ```python
   from contextlib import closing


   def append_batch(connection, codes):
       with connection:
           with closing(connection.cursor()) as cursor:
               cursor.executemany(
                   "INSERT INTO queue_items(code) VALUES (?)",
                   [(code,) for code in codes],
               )
   ```

   Bắt `sqlite3.IntegrityError` bên ngoài hàm rồi đọc `SELECT code FROM queue_items ORDER BY code` bằng cursor mới; kết quả là `[("seed",)]`. Dòng `"new"` chưa commit nên bị rollback cùng lô. Lô rỗng không thêm dòng, vẫn đóng cursor và để connection mở. Chỉ dùng hàm theo tiền điều kiện không có transaction ngoài, nếu không nó có thể kết thúc cả công việc của bên gọi.

3. Dấu vết theo đúng khung đã cho, với `operation` cũng ghi sự kiện khi được gọi:

   | Ca | Danh sách sự kiện theo thứ tự | Ngoại lệ bên gọi nhận |
   | --- | --- | --- |
   | Mở lỗi | `open` | Lỗi mở connection; chưa có tài nguyên để dọn |
   | Tạo cursor lỗi | `open`, `cursor`, `rollback`, `connection.close` | Lỗi tạo cursor; biến cursor vẫn là `None` |
   | Lỗi kép khi operation thất bại | `open`, `cursor`, `operation`, `rollback`, `cursor.close`, `connection.close` | `ValueError("bad-row")`; hai lỗi dọn dẹp được ghi log, không thay thế lỗi gốc |
   | Đóng connection lỗi sau commit | `open`, `cursor`, `operation`, `commit`, `cursor.close`, `connection.close` | Lỗi đóng connection; commit đã thành công, không có bước rollback ở nhánh này |

   Ca cuối tuyệt đối không được chạy lại toàn bộ ghi chỉ vì có lỗi đóng: dữ liệu đã commit. Những ca còn lại cũng không tự động cho phép retry; phải xét loại lỗi và chính sách nghiệp vụ. Bảng xác minh lỗi đóng cursor không ngăn việc thử đóng connection.

4. Dùng context manager để phạm vi tài nguyên bao trùm vòng lặp của bên gọi:

   ```python
   from contextlib import closing, contextmanager


   @contextmanager
   def scan_codes(open_connection):
       with closing(open_connection()) as connection:
           with closing(connection.cursor()) as cursor:
               cursor.execute("SELECT code FROM entries ORDER BY code")
               yield cursor


   with scan_codes(open_connection) as rows:
       for row in rows:
           print(row[0])
           break
   ```

   Đầu ra là `a`, rồi `cursor.close` trước `connection.close` khi rời `with`, không phải ngay tại `break`. Nếu lỗi trong thân `with` thì hai context vẫn được thoát theo thứ tự đó. Không giữ `rows` để đọc sau phạm vi. Fixture chỉ đọc và không mở transaction ghi trong chế độ đã nêu; khi đổi driver, cần bổ sung chính sách kết thúc read transaction, context async nếu cần và xử lý lỗi dọn dẹp như phần hạ tầng bên trên.

</details>

## Câu hỏi tự kiểm tra

Dùng ví dụ SQLite trong bài làm tình huống độc lập:

1. Giải thích vì sao `"cho-duyet"` không có trong kết quả sau lô lỗi.
2. Nếu bắt và bỏ qua `IntegrityError` ngay trong `with connection`, hành vi commit có thể thay đổi như thế nào?
3. Viết mô tả hợp đồng cho một hàm chỉ tạo cursor và chèn dữ liệu bằng connection mượn, nhưng không sở hữu transaction. Lớp nào phải rollback khi nó thất bại?
4. Với khung `run_owned_transaction`, giả sử `operation` lỗi, rồi rollback và đóng cursor cùng lỗi. Ngoại lệ nào được truyền cho bên gọi? Việc đóng connection có còn được thử không?
5. Nếu commit thành công nhưng `connection.close()` lỗi, tại sao chạy lại ngay thao tác ghi có thể tạo dữ liệu trùng?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. `"cho-duyet"` và lần chèn trùng `"nhap"` thuộc cùng một transaction của lô. Ngoại lệ đi ra khỏi `with connection`, nên phần chưa commit của lô bị rollback; lô `"nhap"` thành công trước đó không bị mất.
2. Khi lỗi bị nuốt bên trong, context có thể kết thúc bình thường và commit phần còn lại, gồm những câu lệnh đã thành công trước lỗi. Vì vậy vị trí bắt lỗi làm thay đổi ý nghĩa “tất cả hoặc không có gì”.
3. Hợp đồng: hàm mượn connection, tạo/đóng cursor riêng, không commit/rollback/đóng connection và truyền lỗi cho bên gọi. Chủ sở hữu transaction bên ngoài phải rollback khi đơn vị công việc thất bại, vì chỉ lớp đó biết toàn bộ các thay đổi cần hủy.
4. Bên gọi nhận ngoại lệ gốc từ `operation`; lỗi rollback và đóng cursor được ghi log. Vòng dọn dẹp vẫn thử đóng connection, bởi mỗi tài nguyên có khối xử lý lỗi riêng.
5. Commit đã xác nhận thay đổi trước khi `close()` lỗi; đóng lỗi không đảo ngược xác nhận đó. Retry chỉ dựa vào ngoại lệ có thể ghi cùng công việc lần hai, nên phải đối chiếu kết quả và dùng chính sách chống trùng phù hợp.

</details>

## Checklist nghiệm thu

- [ ] Mỗi hàm ghi rõ connection là tài nguyên sở hữu hay mượn.
- [ ] Có đúng một lớp chịu trách nhiệm quyết định commit/rollback cho mỗi đơn vị công việc.
- [ ] Chế độ autocommit/transaction của driver được xác nhận, không suy từ tên `with`.
- [ ] Mỗi cursor được đóng khi thực thi, đọc kết quả hoặc thân hàm phát sinh ngoại lệ.
- [ ] Connection tự mở được đóng cả khi tạo cursor thất bại; nếu mở thất bại thì không dọn biến chưa gán.
- [ ] Ca lỗi giữa lô xác minh không có dữ liệu lưu một phần khi yêu cầu tính nguyên tử.
- [ ] Lỗi rollback hoặc đóng cursor không chặn việc thử dọn tài nguyên còn lại và không che lỗi gốc.
- [ ] Kết quả lazy chỉ được duyệt trong phạm vi tài nguyên còn hiệu lực; có kiểm thử dừng đọc sớm.
- [ ] Connection mượn từ pool được reset/trả hoặc loại bỏ theo API pool, không mang transaction lỗi sang lượt sau.
- [ ] Ca commit thành công rồi đóng lỗi không kích hoạt retry ghi mù; log không chứa bí mật hay tham số riêng tư.

## Điểm cần nhớ

- Connection, transaction và cursor có các vòng đời liên quan nhưng không đồng nhất.
- Quyền sở hữu phải rõ ràng, đặc biệt khi hàm nhận connection mượn hoặc trả kết quả lazy.
- Thành công cần commit đúng ranh giới; thất bại cần rollback khi phù hợp; mọi đường đi đều cần dọn tài nguyên.
- Context manager chỉ làm những gì driver hoặc thư viện cam kết. Với `sqlite3`, `with connection` không đóng connection.
- Lỗi dọn dẹp không được làm mất dấu lỗi gốc, và lỗi sau commit không cho phép suy ra rằng dữ liệu chưa được ghi.

## Tài liệu tham khảo

- [Python: sqlite3](https://docs.python.org/3/library/sqlite3.html) — Tra cứu connection/cursor, cách dùng connection context manager và sự khác biệt giữa các chế độ điều khiển transaction.
- [Python: contextlib](https://docs.python.org/3/library/contextlib.html) — Tra cứu `closing`, `contextmanager` và phạm vi dọn dẹp tài nguyên bằng `with`.
- [PEP 249: Python Database API Specification v2.0](https://peps.python.org/pep-0249/) — Đối chiếu hợp đồng chuẩn của `close`, `commit`, `rollback`, cursor và hệ thống ngoại lệ DB-API.
