# Điều tra cạn connection pool bằng thời gian chờ, số connection đang dùng và đường đi thiếu giải phóng tài nguyên

> **Trọng tâm bài học:** Đối chiếu thời gian chờ mượn với các lần mượn chưa trả và đường đi sở hữu connection, thay vì quy mọi timeout cho truy vấn chậm. **Nguyên tắc cốt lõi:** Cleanup phải gắn với phạm vi sở hữu trên cả đường thành công, trả sớm và ngoại lệ; kết luận không được vượt quá bằng chứng tĩnh đang có.

## Mục tiêu học tập

- Phân biệt chờ pool với chờ kết nối mạng, chờ khóa và thời gian chạy SQL.
- Ghép lần mượn với lần trả trong cùng một pool, một tiến trình và một vòng đời mượn.
- Tìm nhánh `return` hoặc ngoại lệ đã bỏ qua cleanup thay vì chỉ sửa tham số timeout.
- Đọc và kiểm chứng tĩnh một mẫu context manager bảo vệ cả đường thành công lẫn đường lỗi.
- Viết kết luận có ranh giới: điều gì đã thấy, điều gì suy ra và điều gì còn thiếu bằng chứng.

Trong ứng dụng Python, một yêu cầu có thể chậm trước cả câu SQL đầu tiên: nó đang chờ mượn connection. Nếu chỉ nhìn thời gian truy vấn, nhóm vận hành dễ kết luận nhầm rằng cơ sở dữ liệu vẫn nhanh nên ứng dụng không có vấn đề. Bài này nối ba loại bằng chứng: thời gian chờ mượn, số connection chưa trả và đường đi điều khiển sở hữu chúng.

Bối cảnh là dịch vụ checkout hư cấu do nhóm phát triển sở hữu. Checkout ở đây chỉ đọc bản nháp đơn hàng, không thanh toán và không gọi dịch vụ bên ngoài. Từ **checkout của pool** nghĩa là mượn connection, khác với nghiệp vụ checkout của cửa hàng.

> Tất cả cấu hình, mốc thời gian, bản ghi và kết quả suy luận số trong bài đều là dữ liệu tổng hợp để đọc trên giấy. Không có phép đo thực tế hay mã ứng dụng nào đã được chạy. Không cần dựng máy chủ, tạo lưu lượng, làm đầy pool hoặc tái hiện sự cố trên bất kỳ hệ thống nào.

## 1. Bối cảnh và phạm vi điều tra

Phạm vi ví dụ là Python 3.12 và SQLAlchemy Core 2.0 với pool kiểu `QueuePool`, dùng đồng bộ. Không mặc định mọi driver hay framework đều có cùng chính sách pooling. Các ví dụ không khởi tạo `Engine`, không chứa địa chỉ cơ sở dữ liệu và không đưa ra lệnh chạy.

SQLAlchemy liệt kê nhiều nguyên nhân cho lỗi chờ pool: số công việc đồng thời, connection không được trả, transaction dài hoặc công việc bị kẹt. Vì vậy, thông báo timeout là điểm bắt đầu điều tra, chưa phải bằng chứng riêng cho lỗi thiếu cleanup. [Tài liệu lỗi QueuePool của SQLAlchemy](https://docs.sqlalchemy.org/en/20/errors.html#queuepool-limit-of-size-x-overflow-y-reached-connection-timed-out-timeout-z)

## 2. Mô hình tài nguyên và cách đọc tín hiệu

### 2.1. Theo dõi quyền mượn, không chỉ số socket

Một vòng đời đơn giản, với các nhánh cần đối chiếu trên giấy, có dạng:

```mermaid
flowchart TD
    A["Bắt đầu công việc"] --> B["Bắt đầu chờ mượn"]
    B --> C{"Mượn thành công?"}
    C -->|Không| D["Timeout: chưa sở hữu connection"]
    D --> K["Kết thúc công việc"]
    C -->|Có| E["Sử dụng trong phạm vi sở hữu"]
    E --> F{"Đường thoát khỏi phạm vi"}
    F -->|Thành công hoặc trả sớm| G["Chuẩn bị dữ liệu trả về"]
    F -->|Ngoại lệ| H["Giữ ngoại lệ để truyền ra"]
    G --> I["Kết thúc transaction nếu có"]
    H --> I
    I --> J["Trả connection khi rời phạm vi"]
    J --> K
```

Sơ đồ mô tả ranh giới sở hữu, không quy định mọi transaction đều commit: cách kết thúc transaction phụ thuộc khối API và đường lỗi, như phân biệt ở mục 5.2.

Một công việc không mượn được sẽ rẽ từ “bắt đầu chờ mượn” sang “timeout”, không đi qua “mượn thành công”. Một công việc đã mượn nhưng trả lời sớm vẫn phải kết thúc phạm vi sở hữu tài nguyên.

Với `QueuePool` có giới hạn hữu hạn, trần connection mượn đồng thời là `pool_size + max_overflow`. `pool_timeout` giới hạn việc chờ mượn, không phải thời gian chạy câu SQL. Pool tạo connection theo nhu cầu, không nhất thiết mở sẵn đủ `pool_size`. [Cấu hình và API QueuePool](https://docs.sqlalchemy.org/en/20/core/pooling.html#sqlalchemy.pool.QueuePool.__init__)

Trong mô hình đơn giản của bài:

```text
C = trần mượn đồng thời
B = số connection đang được mượn, chưa trả
F = số connection rảnh đã tồn tại trong pool
W = số công việc đang chờ mượn
```

`B` khác với “số connection đang chạy SQL”. Một connection vẫn bị giữ khi đoạn Python sở hữu nó đang tạo kết quả trả về. `F = 0` riêng lẻ cũng chưa chứng minh pool hết khả năng cấp phát: cần biết pool còn được phép tạo connection hay không. Trong bộ dữ liệu chính, hai connection đã tồn tại và cả hai đều đang được mượn, nên không có sự nhập nhằng này.

Ở mức SQLAlchemy `Connection`, `commit()` kết thúc transaction hiện tại nhưng không thay thế `close()`. `close()` kết thúc quyền dùng đối tượng đó và trả tài nguyên DBAPI về pool; điều này không nhất thiết đóng socket vật lý. Không dùng việc số socket cơ sở dữ liệu vẫn còn mở làm bằng chứng rằng connection chưa được trả. [API Connection](https://docs.sqlalchemy.org/en/20/core/connections.html#sqlalchemy.engine.Connection.close)

### 2.2. Bốn khoảng thời gian không được gộp làm một

| Khoảng thời gian | Ranh giới cần biết | Ý nghĩa trong bài |
|---|---|---|
| Chờ mượn thành công | `acquire_start` đến `pool_checkout` | Độ trễ để nhận quyền dùng connection |
| Chờ mượn thất bại | `acquire_start` đến `acquire_timeout` | Công việc chưa nhận được connection khi hết thời gian chờ |
| Giữ connection | `pool_checkout` đến `pool_checkin` | Toàn bộ thời gian sở hữu, kể cả lúc không chạy SQL |
| Thực thi SQL | `sql_start` đến `sql_end` | Chỉ phần thực thi mà điểm đo bao phủ |

Không gọi thời gian của một truy vấn là thời gian giữ connection. Cũng không lấy toàn bộ request làm thời gian chờ pool. Nếu chưa thấy sự kiện trả, chỉ tính được **tuổi của lần mượn còn mở** tại thời điểm quan sát, chưa có thời lượng giữ cuối cùng.

Trong dữ liệu thực tế đã có sẵn, nên giữ riêng số lần chờ thành công, số lần timeout và phân bố thời gian của mỗi loại. Chỉ thống kê những lần mượn thành công có thể bỏ khỏi biểu đồ chính các công việc đang chờ lâu nhất rồi thất bại.

### 2.3. Nhãn và ranh giới của bằng chứng

Dữ liệu dùng cho phân tích cần xác định được `process_id`, tên pool, phiên bản triển khai và khoảng quan sát. Một mã lần mượn như `lease-01` giúp tránh nhầm khi connection vật lý được dùng lại. Mã request liên kết công việc nghiệp vụ với lần mượn, không phải nhãn nên đưa vào mọi chuỗi metric.

SQLAlchemy có sự kiện `checkout` khi lấy connection và `checkin` khi trả. `connect` chỉ việc tạo connection DBAPI, không đếm mọi lần mượn. Trường hợp detach hoặc invalidate cần cách đối soát phù hợp; không mặc định mọi đường kết thúc đều có cùng cặp sự kiện. [PoolEvents của SQLAlchemy](https://docs.sqlalchemy.org/en/20/core/events.html#connection-pool-events)

Các tên `acquire_start`, `acquire_timeout`, `request_end`, `borrowed` và `waiters` trong bài là quy ước quan sát **tự đặt cho dữ liệu tổng hợp**, không phải danh sách metric SQLAlchemy tự xuất. Sự kiện checkout chỉ đánh dấu lúc đã lấy được connection, nên bản thân nó không cung cấp mốc bắt đầu chờ.

Khi đọc một bản xuất có sẵn, hãy kiểm tra trước:

- Bộ lọc có trộn nhiều tiến trình hoặc nhiều pool không?
- Bản ghi có bị lấy mẫu hoặc mất đoạn không?
- Các counter có bắt đầu lại do tiến trình khởi động lại không?
- Đồng hồ và đơn vị có nhất quán không?
- Khoảng quan sát có bắt đầu khi tài nguyên đã được mượn từ trước không?

Đây là kiểm tra chất lượng bằng chứng. Bài học chỉ dùng bản ghi nhỏ được cung cấp bên dưới, không yêu cầu thu thập thêm từ hệ thống đang chạy. Nếu làm báo cáo từ dữ liệu được phép đọc, không đưa mật khẩu, chuỗi kết nối, thông tin khách hàng hoặc tham số SQL nhạy cảm vào báo cáo.

## 3. Hồ sơ tổng hợp: hai bản nháp kết thúc nhưng chưa trả connection

### 3.1. Các giả định đã biết

Bộ hồ sơ hư cấu có những dữ kiện sau:

- Một tiến trình `worker-w1`, một pool `draft-db`, một phiên bản `checkout-r17`.
- Pool có `pool_size = 2`, `max_overflow = 0`, nên `C = 2`.
- Giới hạn chờ được ghi trong hồ sơ là `0,250 s`, tức `250 ms`; đây không phải đề nghị cấu hình.
- Đầu cửa sổ không có lần mượn nào còn mở. Không đổi pool, không khởi động lại, detach hay invalidate trong cửa sổ.
- Bản ghi tổng hợp đầy đủ, không lấy mẫu. Sau hai lần mượn, hai connection đều tồn tại.
- Mỗi request chỉ có tối đa một lần mượn. Không có streaming, tác vụ nền giữ hộ connection hoặc chuyển quyền sở hữu.
- Các mốc `t_ms` là độ lệch từ cùng một điểm gốc giả định, đơn vị mili giây.

### 3.2. Dấu vết tĩnh

Bảng dưới là **dữ liệu tổng hợp, không phải log trích từ một ứng dụng**. Giá trị `B`, `W` là trạng thái ngay sau sự kiện.

| `t_ms` | Request | Sự kiện | Lần mượn | `B` | `W` |
|---:|---|---|---|---:|---:|
| 0 | Không có | Trạng thái đầu: 0 đang mượn | Không có | 0 | 0 |
| 8 | A | `request_start` | Không có | 0 | 0 |
| 11 | A | `acquire_start` | Không có | 0 | 1 |
| 12 | A | `pool_checkout`, bắt đầu SQL | `lease-01` | 1 | 0 |
| 18 | A | `sql_end`, SQL mất 6 ms | `lease-01` | 1 | 0 |
| 20 | A | Nhánh `coupon_invalid`, `request_end` | `lease-01` | 1 | 0 |
| 26 | B | `request_start` | Không có | 1 | 0 |
| 29 | B | `acquire_start` | Không có | 1 | 1 |
| 30 | B | `pool_checkout`, bắt đầu SQL | `lease-02` | 2 | 0 |
| 36 | B | `sql_end`, SQL mất 6 ms | `lease-02` | 2 | 0 |
| 38 | B | Nhánh `draft_missing`, `request_end` | `lease-02` | 2 | 0 |
| 50 | C | `request_start`, `acquire_start` | Không có | 2 | 1 |
| 300 | C | `acquire_timeout`, `request_end` | Không có | 2 | 0 |
| 310 | Không có | Ảnh chụp cuối: 0 request còn hoạt động | Không có | 2 | 0 |

Ở mốc 310 ms, ảnh chụp cũng ghi `F = 0`. Toàn cửa sổ không có sự kiện `pool_checkin` cho `lease-01` hoặc `lease-02`.

### 3.3. Đối soát bằng tay

Với các giả định không có sự kiện kết thúc đặc biệt và trạng thái đầu đã biết:

```text
B_cuối = B_đầu + số lần mượn thành công - số lần trả
       = 0 + 2 - 0
       = 2
```

Request C không làm `B` tăng, vì nó chưa từng mượn thành công. Nếu cộng cả `acquire_start` của C vào số lần mượn, kết quả sẽ thành 3 và mâu thuẫn với trần 2. Đó là lỗi đếm, không phải phát hiện thêm một connection.

Các phép tính từ bộ hồ sơ:

| Đại lượng | Phép tính | Kết quả tổng hợp |
|---|---|---:|
| Chờ mượn của A | `12 - 11` | 1 ms, thành công |
| Chờ mượn của B | `30 - 29` | 1 ms, thành công |
| Chờ mượn của C | `300 - 50` | 250 ms, thất bại |
| Tuổi lần mượn A ở mốc cuối | `310 - 12` | Ít nhất 298 ms |
| Tuổi lần mượn B ở mốc cuối | `310 - 30` | Ít nhất 280 ms |

Hai truy vấn chỉ mất 6 ms mỗi truy vấn, nhưng quyền mượn tồn tại lâu hơn nhiều. Độ chờ thành công của A và B đều thấp, trong khi C không có mẫu thành công để đưa vào thống kê đó. Mẫu nhỏ này không đủ để suy ra percentile ổn định hay tỷ lệ sự cố dài hạn.

### 3.4. Điều có thể kết luận từ hồ sơ

Trong cửa sổ tổng hợp này, A và B đã kết thúc nghiệp vụ mà vẫn còn hai lần mượn chưa có sự kiện trả. C chờ khi cả hai quyền mượn đều đang bị giữ và hết thời gian chờ. Không có SQL nào của C trong hồ sơ vì nó chưa đến được bước sử dụng connection.

Đây là bằng chứng mạnh để xem xét đường cleanup của A và B. Chỉ từ một ảnh chụp `B = 2` thì chưa đủ, nhưng ở đây còn có trạng thái đầu, chuỗi sự kiện đầy đủ và thời điểm kết thúc của chủ sở hữu.

Kết luận về **nguyên nhân trong mã** vẫn cần đối chiếu quyền sở hữu. Chưa nên viết “truy vấn chậm”, “cơ sở dữ liệu mất kết nối” hoặc “pool quá nhỏ” vì ba nhận định đó không được các dòng trên xác nhận.

## 4. Lần theo đường đi thiếu cleanup

### 4.1. Bản đồ sở hữu trong phiên bản hư cấu

Hồ sơ rà soát mã tĩnh của `checkout-r17` cho biết hàm đọc bản nháp tự mượn connection. Nó không nhận một connection do bên gọi quản lý. Không có lớp bao ngoài chịu trách nhiệm trả tài nguyên. Bản đồ bên dưới mô tả điều khiển, **không phải mã để chạy**:

```text
hàm checkout_preview sở hữu lần mượn
  |
  +-- đọc được bản nháp, coupon hợp lệ
  |      → tạo kết quả → trả connection → kết thúc
  |
  +-- đọc được bản nháp, coupon không hợp lệ
  |      → trả kết quả coupon_invalid → kết thúc
  |         [không đi qua bước trả connection]
  |
  +-- không có bản nháp
         → phát sinh DraftNotFound
         → bộ ánh xạ lỗi tạo kết quả draft_missing → kết thúc
            [không đi qua bước trả connection]
```

Lỗi thiết kế là đặt cleanup trong riêng nhánh thành công thay vì gắn với phạm vi sở hữu. Việc chuyển ngoại lệ thành phản hồi hợp lệ không tự kết thúc quyền mượn. Một dòng log “request thành công” cũng không thay thế được bằng chứng trả connection.

Không dựa vào garbage collection để trả đúng lúc. SQLAlchemy khuyến cáo đóng rõ ràng hoặc dùng context manager thay vì trông chờ thời điểm thu hồi đối tượng. [Hướng dẫn về connection không được trả](https://docs.sqlalchemy.org/en/20/errors.html#queuepool-limit-of-size-x-overflow-y-reached-connection-timed-out-timeout-z)

### 4.2. Bảng ghép đường điều khiển với bằng chứng

| Nhánh | Chủ sở hữu | Bằng chứng quan sát | Phát hiện trong bản đồ mã |
|---|---|---|---|
| A: coupon không hợp lệ | Hàm đọc bản nháp | Đã mượn, đã kết thúc request, không trả | `return` đi trước bước cleanup chỉ nằm cuối nhánh thành công |
| B: không có bản nháp | Hàm đọc bản nháp | Đã mượn, lỗi đã được ánh xạ, không trả | Ngoại lệ bỏ qua bước cleanup đó |
| C: không mượn được | Chưa sở hữu connection | Có timeout, không có `pool_checkout` | Không có connection của C để tự đóng |

Với bản đồ mã và các giả định của hồ sơ, có thể quy nguyên nhân của **ca hư cấu này** cho hai đường thoát thiếu giải phóng tài nguyên. Kết luận đó hẹp hơn nhận định “mọi timeout của dịch vụ đều do cùng một lỗi”.

### 4.3. Những đường thoát cần có trong một bản rà soát

Không chỉ tìm từ khóa `.close()`. Hãy đánh dấu nơi bắt đầu sở hữu và kiểm tra từng đường ra khỏi phạm vi:

- Thành công thông thường và thành công với dữ liệu rỗng.
- `return` sớm do điều kiện nghiệp vụ.
- Ngoại lệ trong truy vấn, ánh xạ dữ liệu hoặc kiểm tra nghiệp vụ.
- Ngoại lệ được bắt rồi chuyển thành một kết quả bình thường.
- Đường đưa iterator, callback hoặc tài nguyên sang nơi khác.

Danh sách cuối cùng là câu hỏi về hợp đồng sở hữu, không phải mặc định mọi hàm phải đóng tài nguyên nhận từ bên ngoài. Hàm chỉ mượn tạm một connection do bên gọi sở hữu không nên tự ý đóng connection đó. Khi quyền sở hữu không rõ, phải làm rõ hợp đồng trước khi sửa.

## 5. Sản phẩm mẫu: sửa vòng đời bằng context manager

Sản phẩm là một hàm hoàn chỉnh về hợp đồng đọc bản nháp và một bảng nghiệm thu tĩnh, nối từ hồ sơ thiếu cleanup ở mục 3–4 đến cách kết thúc phạm vi ở mục 6. Hàm nhận `Engine` từ bên gọi nhưng tự sở hữu connection mà nó mượn; không sở hữu hay đóng toàn bộ `Engine`. Không thực thi hàm hoặc tạo pool để làm bài này.

Đầu vào minh họa dưới đây là ba tình huống độc lập cho review hợp đồng, không phải kết quả chạy lại dấu vết A, B, C:

| Dữ kiện đầu vào tổng hợp | Kết quả cần có khi đọc mã | Ranh giới tài nguyên |
|---|---|---|
| `draft_id=41`, hàng dữ liệu có `id=41`, `subtotal_cents=12500`, `coupon_valid=True` | `{"status": "preview_ready", "draft_id": 41, "subtotal_cents": 12500}` | Tạo dữ liệu thường rồi rời `with` trước khi bên gọi nhận kết quả |
| Cùng hàng 41, `coupon_valid=False` | `{"status": "coupon_invalid"}` | Trả sớm vẫn kết thúc phạm vi connection |
| `draft_id=42`, không có hàng tương ứng | Phát sinh `DraftNotFound`; lớp bên ngoài có thể ánh xạ thành `draft_missing` theo hợp đồng đã mô tả | Ngoại lệ đi ra khỏi `with` trước khi được ánh xạ |

### 5.1. Mẫu minh họa an toàn cho việc đọc bản nháp

Đoạn sau chỉ minh họa cấu trúc bảo vệ tài nguyên. Không có khởi tạo `Engine`, lời gọi `checkout_preview` ở cấp mô-đun hay hướng dẫn thực thi. Bảng `checkout_draft` và các trường là lược đồ hư cấu; `draft_id` được giả định duy nhất. `coupon_valid` là kết quả kiểm tra thuần dữ liệu đã có trước khi vào hàm, không phải một lời gọi mạng.

```python
from sqlalchemy import text
from sqlalchemy.engine import Engine


class DraftNotFound(Exception):
    pass


def checkout_preview(
    engine: Engine,
    draft_id: int,
    coupon_valid: bool,
) -> dict[str, object]:
    with engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT id, subtotal_cents "
                "FROM checkout_draft WHERE id = :draft_id"
            ),
            {"draft_id": draft_id},
        ).mappings().one_or_none()

        if row is None:
            raise DraftNotFound("Không tìm thấy bản nháp")

        if not coupon_valid:
            return {"status": "coupon_invalid"}

        return {
            "status": "preview_ready",
            "draft_id": int(row["id"]),
            "subtotal_cents": int(row["subtotal_cents"]),
        }
```

Mẫu này dùng context manager vốn có của `Connection`. Khi rời `with`, phạm vi connection kết thúc, kể cả qua `return` hoặc ngoại lệ. Hàm chỉ trả dữ liệu thường, không trả cursor hoặc kết quả cần đọc tiếp sau đó. [Hướng dẫn lấy Connection theo phạm vi](https://docs.sqlalchemy.org/en/20/tutorial/dbapi_transactions.html#getting-a-connection)

Để review đoạn minh họa, hãy lần ba nhánh theo thứ tự:

1. Bản nháp không tồn tại: ngoại lệ đi ra khỏi `with` trước khi bên ngoài ánh xạ nó thành `draft_missing`.
2. Coupon không hợp lệ: `return` cũng rời khỏi `with`, không bỏ qua việc kết thúc phạm vi.
3. Thành công: dữ liệu nguyên thủy được tạo trong phạm vi, rồi mới trả cho bên gọi.

Một cải tiến độc lập về luồng nghiệp vụ là từ chối coupon trước khi mượn nếu việc đó không cần dữ liệu bản nháp và không làm đổi hợp đồng phản hồi. Không dùng cải tiến ấy làm lý do bỏ bảo vệ tài nguyên cho các nhánh còn lại.

Ba quyết định thiết kế cần giữ khi áp dụng mẫu:

1. **Một chủ sở hữu, một phạm vi:** Hàm mượn bằng `engine.connect()` nên chịu trách nhiệm rời phạm vi đó. Context manager thay thế việc chép cleanup riêng vào từng nhánh, tránh bỏ sót đường trả sớm.
2. **Kết quả không mang tài nguyên sống:** `.one_or_none()` được đọc trong `with` và hàm chỉ trả `dict` chứa dữ liệu thường. Bên gọi không phải giữ connection để tiếp tục đọc cursor hoặc iterator.
3. **Lỗi nghiệp vụ không che mất ranh giới tài nguyên:** `DraftNotFound` truyền ra khỏi khối trước khi lớp ngoài ánh xạ lỗi; không bắt mọi ngoại lệ rồi giả vờ thành công. Nếu chuyển đổi `int(row["subtotal_cents"])` phát sinh lỗi dữ liệu, đường đó cũng rời `with` thay vì bỏ qua cleanup.

Trường hợp biên ở bước mượn khác với lỗi sau khi đã mượn: nếu `engine.connect()` không cấp được connection thì thân `with` chưa bắt đầu và hàm chưa sở hữu một connection để tự đóng. Bảng review phải giữ riêng trường hợp này, không thêm một lệnh đóng tài nguyên của công việc khác.

### 5.2. Phạm vi connection và phạm vi transaction

Mẫu trên chỉ đọc. Với một đơn vị công việc ghi dữ liệu, cần quyết định rõ transaction. SQLAlchemy cung cấp `with engine.begin() as conn:` để gắn connection và transaction trong cùng phạm vi: kết thúc bình thường thì commit, ngoại lệ đi ra ngoài thì rollback. [Hướng dẫn transaction theo khối](https://docs.sqlalchemy.org/en/20/tutorial/dbapi_transactions.html#committing-changes)

Điểm cần review là ý nghĩa nghiệp vụ của “kết thúc bình thường”. Nếu bắt lỗi bên trong khối transaction rồi `return` như không có lỗi, đừng mặc định khối sẽ rollback. Phải kiểm tra xem còn thay đổi nào không được phép commit hay không. Việc tài nguyên được trả đúng không chứng minh dữ liệu đã được xử lý đúng.

Nếu buộc phải tự xây context manager cho tài nguyên khác, `contextlib.contextmanager` hỗ trợ cấu trúc `try`/`finally` quanh điểm `yield`. Ngoại lệ chỉ được bắt để ghi nhận thì phải được ném lại nếu không chủ đích xử lý nó. Ưu tiên API context manager sẵn có của thư viện cho trường hợp connection này. [Tài liệu contextlib của Python 3.12](https://docs.python.org/3.12/library/contextlib.html#contextlib.contextmanager)

### 5.3. Giới hạn của mẫu sửa

Mẫu đồng bộ này không phải hướng dẫn trộn driver đồng bộ vào event loop hoặc thay trực tiếp cho API bất đồng bộ. Với framework đã quản lý vòng đời tài nguyên, cần giữ đúng hợp đồng của framework thay vì tạo thêm một chủ sở hữu thứ hai.

Đối với checkout hư cấu, không giữ connection trong lúc chờ người dùng quyết định, chuẩn bị email hay làm tác vụ không cần bản nháp. Chuyển dữ liệu thường ra khỏi phạm vi rồi xử lý tiếp giúp ranh giới trách nhiệm dễ kiểm tra hơn. Bài không xử lý các thiết kế streaming cần sở hữu tài nguyên kéo dài.

## 6. Kiểm chứng bằng đường đi và dấu vết mong đợi

Không cần làm cạn một pool để kiểm tra lập luận. Với bài này, việc kiểm chứng là đọc mã minh họa và đối chiếu các đường thoát với những sự kiện nên có. Không chạy đoạn mã, công cụ tải hay kịch bản tạo sự cố.

### 6.1. Ma trận rà soát không thực thi

| Tình huống trên giấy | Đã mượn thành công? | Kết quả nghiệp vụ | Yêu cầu về phạm vi tài nguyên |
|---|---|---|---|
| Bản nháp có, coupon hợp lệ | Có | `preview_ready` | Rời `with` trước khi bên gọi nhận kết quả |
| Bản nháp có, coupon không hợp lệ | Có | `coupon_invalid` | `return` vẫn phải rời `with` |
| Bản nháp không có | Có | `DraftNotFound`, ánh xạ bên ngoài | Rời `with` khi ngoại lệ truyền ra |
| Truy vấn phát sinh ngoại lệ | Có | Ngoại lệ truyền ra | Đường lỗi vẫn kết thúc phạm vi |
| Mượn không thành công | Không | Lỗi mượn truyền ra | Không giả vờ đã có connection để trả |

Ma trận phải kiểm tra cả việc không nuốt ngoại lệ ngoài ý muốn và việc không trả tài nguyên sống cho bên gọi. Đối với giao dịch ghi, bổ sung cột commit/rollback; đừng suy ra điều đó từ cột “đã trả”.

### 6.2. Bản đối chiếu kỳ vọng, không phải kết quả sau sửa

Đây là **một dấu vết tổng hợp mong đợi** để thảo luận cấu trúc cleanup. Các thời điểm được đặt ra độc lập, không phải phép chạy lại hay bằng chứng cải thiện hiệu năng:

| `t_ms` giả định | Sự kiện mong đợi | `B` sau sự kiện |
|---:|---|---:|
| 12 | A mượn `lease-A` | 1 |
| 20 | A rời phạm vi do coupon không hợp lệ, trả `lease-A` trước khi kết thúc request | 0 |
| 30 | B mượn `lease-B` | 1 |
| 38 | B rời phạm vi do ngoại lệ, trả `lease-B` trước khi kết thúc ánh xạ lỗi | 0 |
| 51 | C mượn `lease-C` | 1 |
| 59 | C rời phạm vi, trả `lease-C` | 0 |
| 60 | Không còn request và không còn lần mượn mở | 0 |

Đối soát kỳ vọng: `0 + 3 - 3 = 0`. Không được viết “bản sửa đã hết timeout” dựa trên bảng tự đặt này. Kết luận đúng là cấu trúc mới có đường kết thúc phạm vi cho ba nhánh đã xem xét; hành vi của một bản triển khai thực tế chưa được đo trong bài.

Một bản ghi review có thể viết:

> Đã đối chiếu tĩnh ba đường thoát của hàm minh họa. Cả đường trả sớm và đường ngoại lệ đều rời phạm vi connection. Bảng sự kiện sau sửa là kỳ vọng tổng hợp, chưa phải bằng chứng kiểm thử hay vận hành.

## 7. Phân biệt các giả thuyết cạnh tranh

Không phải mọi lần `B` chạm trần đều là thiếu cleanup. Dùng bảng dưới như cách phân loại **bằng chứng có sẵn**, không phải yêu cầu tạo thêm tình huống gây lỗi.

| Mẫu bằng chứng | Nhận định phù hợp | Điều chưa được chứng minh |
|---|---|---|
| Request kết thúc, lần mượn còn mở; mã có đường bỏ qua cleanup | Ưu tiên sửa vòng đời tài nguyên | Chưa khái quát sang mọi endpoint |
| Chủ sở hữu vẫn chạy; sau đó có lần trả tương ứng | Có thể chỉ là thời gian giữ dài trong cửa sổ | Chưa chứng minh thiếu cleanup |
| Có thời gian chờ khóa của đúng transaction, sau đó mới trả | Xem xét nguyên nhân transaction giữ connection | Chưa thể đổ lỗi cho kích thước pool |
| Nhiều `checkin` vắng nhưng log bị lấy mẫu | Dữ liệu không đủ đối soát | Chưa thể gọi là rò rỉ |
| Một tiến trình có `B` cao, số liệu tổng hợp toàn dịch vụ thấp | Cần tách theo pool và tiến trình | Tổng dịch vụ không phản ánh việc cấp phát của pool cụ thể |
| Timeout nằm ở kết nối mạng hoặc thực thi SQL, không phải mượn | Phân loại lỗi theo đúng lớp | Chưa chứng minh pool là nơi phát sinh lỗi |

Với hồ sơ chính, hai dòng SQL 6 ms chỉ hỗ trợ nhận định rằng hai truy vấn được ghi lại là ngắn. Chúng không chứng minh toàn bộ cơ sở dữ liệu luôn nhanh. Tương tự, ảnh chụp “0 request hoạt động” chỉ có ý nghĩa khi biết rõ tác vụ nền và các chủ sở hữu khác không bị bỏ ngoài phạm vi.

### Những thay đổi không nên dùng để thay cho chẩn đoán

- **Chỉ kéo dài thời gian chờ:** không bổ sung bước cleanup bị thiếu trong bản đồ mã.
- **Chỉ tăng số connection:** không sửa được việc nhánh A và B bỏ qua bước trả; còn làm thay đổi ngân sách tài nguyên cần được đánh giá riêng.
- **Retry ngay mọi timeout:** C chưa mượn được trong cửa sổ đang xét; lặp lại công việc không giải thích hay trả giúp tài nguyên của A và B.
- **Đóng connection của request khác theo suy đoán:** chưa có hợp đồng sở hữu để làm việc đó an toàn.
- **Coi việc khởi động lại là bằng chứng hết nguyên nhân:** trạng thái ban đầu thay đổi nhưng đường điều khiển lỗi có thể vẫn giữ nguyên.

Trong bài tập này không thay cấu hình, không khởi động lại và không tác động vào hệ thống. Sản phẩm của điều tra là lập luận có thể kiểm tra cùng mẫu sửa vòng đời, không phải một thao tác vận hành khẩn cấp.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trên hồ sơ tĩnh |
|---|---|---|
| Ghi 250 ms của C vào cột thời gian SQL | C chưa mượn thành công nên chưa có SQL; báo cáo gán sai tầng gây chậm | Ghép `acquire_start` với `acquire_timeout`, ghi rõ 250 ms chờ mượn thất bại; không tạo mẫu SQL cho C |
| Đếm `connect` hoặc mọi `acquire_start` là lần mượn | Tạo socket và xin mượn không đồng nghĩa với checkout thành công; phép đối soát sai | Đếm `pool_checkout` theo mã lần mượn; C không làm `B` tăng |
| Coi `commit()` hoặc `request_end` là đã trả connection | Kết thúc transaction hay nghiệp vụ không kết thúc quyền sở hữu connection; bỏ lọt nhánh giữ tài nguyên | Tìm đường rời `with` hoặc `close()` của đúng chủ sở hữu và đối chiếu sự kiện trả tương ứng |
| Thấy socket vẫn mở rồi kết luận cleanup thất bại | Pool có thể giữ socket rảnh sau khi connection đã trả; nhầm tài nguyên vật lý với lần mượn | Phân biệt số socket với `B`, `F` và cặp checkout/checkin của từng lần mượn |
| Luôn đặt `B_đầu=0` hoặc gộp nhiều pool | Cửa sổ có thể bắt đầu giữa vòng đời; số cộng dồn không còn đại diện cho một pool | Ghi trạng thái đầu, tiến trình và pool trước khi tính; giữ `B_đầu=2` trong hồ sơ X, Y, Z |
| Thiếu checkin trong log lấy mẫu là kết luận rò rỉ | Bằng chứng có thể mất đoạn; chưa biết chủ sở hữu đã kết thúc hay chưa | Ghi kết luận chưa đủ bằng chứng và nêu dữ kiện còn thiếu; chỉ dùng đối soát chính xác khi giả định đầy đủ được bảo đảm |
| Đóng connection nhận từ bên gọi để “chắc chắn cleanup” | Hàm dùng nhờ không có quyền kết thúc vòng đời của bên ngoài; có thể làm hỏng đơn vị công việc chung | Ghi rõ hợp đồng sở hữu: hàm tự mượn thì bảo vệ phạm vi của mình, hàm nhận connection chỉ dùng trong phạm vi được cấp |

## Bài thực hành

### Đề bài

Chỉ dùng dữ liệu tổng hợp trong bài, không chạy mã.

**Bài A:** Với hồ sơ A, B, C ở phần 3:

1. Tính số lần mượn còn mở ở mốc 310 ms.
2. Vì sao không thể gọi 250 ms của C là thời gian chạy SQL?
3. Chỉ ra hai bằng chứng cần có ngoài ảnh chụp `B = 2` để quy nguyên nhân cho cleanup.
4. Người viết báo cáo nói “sau sửa, độ trễ p95 giảm vì bảng kỳ vọng có đủ lần trả”. Phát biểu này sai ở đâu?

**Bài B:** Xét một hồ sơ độc lập, cũng chỉ có một pool trần 2. Không cộng dồn với bài A. Đầu cửa sổ đã biết có hai chủ sở hữu X, Y còn hoạt động và đang giữ mỗi bên một connection. Dữ liệu tổng hợp đầy đủ như sau:

| `t_ms` | Sự kiện |
|---:|---|
| 0 | `B = 2`; X, Y vẫn trong phạm vi làm việc |
| 10 | Z bắt đầu chờ mượn |
| 40 | X trả connection, `B = 1` |
| 41 | Z mượn thành công, `B = 2` |
| 50 | Y trả connection, `B = 1` |
| 60 | Z trả connection, `B = 0` |

1. Z chờ bao lâu?
2. Việc `B = 2` ở đầu cửa sổ có đủ kết luận thiếu cleanup không?
3. Nếu ai đó dùng `B_đầu = 0`, phép đối soát của họ sai ở đâu?

**Bài C:** Review tĩnh hàm `checkout_preview` ở mục 5 cho ba đầu vào biên độc lập: (1) `engine.connect()` thất bại trước khi vào `with`; (2) truy vấn trả về `None`; (3) hàng có `id=41`, `subtotal_cents="không-phải-số"`, `coupon_valid=True`. Không chạy mã. Lập bảng ba dòng với các cột: đã sở hữu connection chưa, đường thoát, trách nhiệm cleanup. Nêu loại ngoại lệ ở trường hợp (2) và (3).

**Bài D:** Một hồ sơ độc lập chỉ có ảnh chụp `B=2`, `F=0`, `W=1`; bản xuất sự kiện bị lấy mẫu, không rõ trạng thái đầu và không có bản đồ sở hữu. Người viết đề xuất kết luận “hai request đã làm rò rỉ connection”. Chỉ đọc dữ kiện này, không thu thập hay tác động hệ thống. Viết lại kết luận trong tối đa ba câu, rồi liệt kê bốn nhóm bằng chứng còn thiếu để có thể đánh giá giả thuyết cleanup. Phải tách điều quan sát được khỏi nguyên nhân chưa xác nhận; không đề xuất tăng pool hay tạo thêm lưu lượng.

<details>
<summary>Đáp án gợi ý cho Bài A–D</summary>

**Bài A:**

1. Còn 2 lần mượn: `0 + 2 - 0 = 2`.
2. C không có checkout thành công hay SQL; 250 ms là khoảng chờ mượn kết thúc bằng timeout.
3. Cần ghép sự kiện với thời điểm kết thúc chủ sở hữu trong dữ liệu đầy đủ và đối chiếu bản đồ mã cho thấy các đường thoát không được cleanup bên ngoài bảo vệ. Nếu thiếu kiểm tra vòng đời đặc biệt hoặc mất log, phải hạ mức chắc chắn.
4. Bảng kỳ vọng là dữ liệu tự đặt, không phải kết quả quan sát. Nó không xác nhận hiệu năng sau sửa; số mẫu cũng không đủ cho kết luận p95 có ý nghĩa.

**Bài B:**

1. Z chờ `41 - 10 = 31 ms`, rồi mượn thành công.
2. Không. X và Y còn hoạt động tại mốc đầu; hồ sơ có lần trả và kết thúc ở `B = 0`. Mẫu này không cho thấy lỗi thiếu cleanup như hồ sơ A.
3. Hai lần mượn của X và Y bắt đầu trước cửa sổ. Phải giữ trạng thái đầu là 2: `2 + 1 - 3 = 0`. Không xem các lần trả của chúng là sự kiện vô chủ.

**Bài C:**

| Trường hợp | Đã sở hữu connection? | Đường thoát | Trách nhiệm cleanup |
|---|---|---|---|
| Không mượn được | Chưa | Lỗi mượn truyền ra; không đủ dữ kiện để gọi tên lớp ngoại lệ cụ thể | Hàm không có connection để đóng và không được đóng của chủ sở hữu khác |
| Không có hàng | Có | `DraftNotFound` rời `with` | Context manager kết thúc phạm vi trước khi lớp ngoài ánh xạ lỗi |
| Dữ liệu không đổi sang số được | Có | `int("không-phải-số")` phát sinh `ValueError` | Ngoại lệ khi tạo kết quả vẫn đi qua bước rời `with` |

Hai dòng cuối đều đã vào phạm vi sở hữu nên phải cleanup dù chưa trả được kết quả nghiệp vụ. Dòng đầu khác về quyền sở hữu, không phải một đường bỏ sót cleanup của hàm.

**Bài D:**

Kết luận phù hợp: “Ảnh chụp ghi hai connection đang được mượn, không có connection rảnh và một công việc đang chờ. Chưa đủ dữ kiện xác định nguyên nhân là thiếu cleanup vì bản xuất bị lấy mẫu và chưa biết chủ sở hữu có còn hoạt động hay không.” `F=0` cũng không tự xác định khả năng cấp phát còn lại nếu chưa biết giới hạn pool.

Bốn nhóm bằng chứng còn thiếu là: (1) phạm vi tiến trình/pool/phiên bản cùng giới hạn cấp phát; (2) trạng thái đầu và độ đầy đủ của cửa sổ, kể cả vòng đời đặc biệt như invalidate; (3) các cặp lần mượn/trả và trạng thái chủ sở hữu tương ứng; (4) bản đồ mã xác định ai chịu cleanup trên từng đường thoát. Chỉ nêu dữ kiện cần có trong hồ sơ, không biến bài tập thành yêu cầu thu thập hay tạo sự cố thực tế.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một mình `F=0` chưa đủ khẳng định pool không thể cấp connection mới?
2. `commit()`, `close()` của `Connection` và đóng socket vật lý khác nhau ở điểm nào?
3. Nếu ngoại lệ trong `with engine.begin()` bị bắt rồi chuyển thành `return` ngay trong khối, vì sao không được mặc định có rollback?
4. Hàm nhận connection từ bên gọi khác hàm nhận `Engine` rồi tự mượn về trách nhiệm cleanup như thế nào?
5. Vì sao chỉ ghi thời gian của lần mượn thành công có thể che khuất tình trạng chờ lâu?
6. Sự kiện `checkout` có tự cung cấp thời gian bắt đầu chờ không, và cần ghép thêm mốc nào để tính thời gian chờ thành công?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. `F=0` chỉ nói không có connection rảnh đã tồn tại. Nếu chưa chạm giới hạn, pool vẫn có thể được phép tạo thêm; phải biết chính sách cấp phát và `B` trong cùng phạm vi.
2. `commit()` kết thúc transaction hiện tại; `Connection.close()` kết thúc quyền dùng đối tượng và trả tài nguyên về pool. Socket có thể được pool giữ lại để tái sử dụng, nên số socket mở không đo trực tiếp số lần mượn chưa trả.
3. Context manager thấy khối kết thúc bình thường nếu lỗi đã bị xử lý bên trong. Với `engine.begin()`, đường kết thúc đó có thể commit thay vì rollback; phải xem thay đổi nào còn tồn tại và ý nghĩa nghiệp vụ của việc bắt lỗi.
4. Hàm nhận connection thường chỉ dùng nhờ theo hợp đồng, không tự ý đóng tài nguyên của bên gọi. Hàm tự mượn phải bảo vệ phạm vi mượn của chính mình, vì không có chủ sở hữu bên ngoài tự động làm thay.
5. Những công việc chờ lâu rồi timeout không có mẫu mượn thành công. Chỉ xem nhóm thành công có thể bỏ sót chính nhóm thất bại; cần phân biệt hai tập bằng chứng thay vì suy ra hiệu năng từ một tập.
6. Không. `checkout` đánh dấu đã nhận connection; phải ghép với `acquire_start` của đúng công việc/lần xin mượn và cùng đơn vị thời gian để tính khoảng chờ.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ dữ liệu là tổng hợp và việc review không gồm thực thi, tạo tải hay thao tác hệ thống.
- [ ] Xác định cùng một tiến trình, pool, phiên bản và cửa sổ trước khi ghép bằng chứng.
- [ ] Ghi trạng thái đầu và kiểm tra độ đầy đủ; không mặc định `B_đầu=0` khi cửa sổ bắt đầu giữa vòng đời.
- [ ] Tách chờ thành công, chờ timeout, giữ connection và thực thi SQL bằng đúng mốc bắt đầu/kết thúc.
- [ ] Đối soát chỉ những lần checkout thành công với lần trả tương ứng, không cộng công việc timeout vào `B`.
- [ ] Phân biệt số lần mượn chưa trả với số đang chạy SQL và số socket vật lý đang mở.
- [ ] Xác định chủ sở hữu và trách nhiệm cleanup cho đường thành công, trả sớm và ngoại lệ.
- [ ] Kiểm tra riêng bước mượn thất bại; không thêm thao tác đóng tài nguyên chưa sở hữu.
- [ ] Xác nhận hàm minh họa trả dữ liệu thường, không để cursor hoặc iterator cần connection thoát khỏi phạm vi.
- [ ] Với khối transaction, xem xét riêng commit/rollback, nhất là lỗi bị bắt trong khối; không suy ra tính đúng dữ liệu từ cleanup.
- [ ] Gắn nhãn bảng kỳ vọng là chưa quan sát, không dùng nó làm bằng chứng giảm timeout hoặc cải thiện percentile.
- [ ] Kết luận nêu giới hạn bằng chứng và không chứa chuỗi kết nối, thông tin khách hàng hay tham số SQL nhạy cảm.

## 8. Ghi kết luận điều tra đủ dùng

Một kết luận tốt giúp người khác kiểm tra lập luận mà không phải đoán phạm vi số liệu. Với ca chính, có thể ghi:

> Hồ sơ tổng hợp của `worker-w1` / `draft-db` / `checkout-r17` có hai lần mượn chưa trả sau khi A và B kết thúc. C chờ 250 ms rồi timeout trước SQL. Bản đồ mã cho thấy cả đường coupon không hợp lệ và đường không có bản nháp bỏ qua cleanup chỉ đặt ở nhánh thành công. Mẫu sửa đặt quyền mượn trong context manager và trả dữ liệu thường. Đã rà soát tĩnh các nhánh; chưa chạy mã và chưa có kết quả vận hành sau sửa.

Trước khi chấp nhận một báo cáo tương tự, kiểm tra:

- Có phân biệt số đang mượn, số đang chạy SQL và số socket đang mở không?
- Mốc bắt đầu chờ và mốc nhận connection có thực sự thuộc cùng một lần xin mượn không?
- Phép đối soát có tính trạng thái đầu và giới hạn cửa sổ không?
- Có biết ai sở hữu tài nguyên trên nhánh thành công, trả sớm và ngoại lệ không?
- Bằng chứng trả tài nguyên có bị nhầm với log kết thúc request không?
- Kết quả quan sát và kỳ vọng tổng hợp có được ghi nhãn riêng không?

Điểm cốt lõi là nối được **ai đang giữ connection, giữ từ lúc nào và đường nào chịu trách nhiệm trả**. Thời gian chờ chỉ ra nơi công việc bị dừng; đối soát lần mượn chỉ ra tài nguyên còn bị giữ; bản đồ điều khiển mới xác định vì sao cleanup không xảy ra trong ca đã xét.

## Tài liệu tham khảo

- [SQLAlchemy 2.0: lỗi giới hạn QueuePool](https://docs.sqlalchemy.org/en/20/errors.html#queuepool-limit-of-size-x-overflow-y-reached-connection-timed-out-timeout-z)
  Tra các nhóm nguyên nhân của timeout khi chờ mượn và lý do phải trả connection rõ ràng thay vì dựa vào garbage collection.
- [SQLAlchemy 2.0: API QueuePool](https://docs.sqlalchemy.org/en/20/core/pooling.html#sqlalchemy.pool.QueuePool.__init__)
  Đối chiếu ý nghĩa `pool_size`, `max_overflow`, `timeout` và cách pool cấp phát theo nhu cầu.
- [SQLAlchemy 2.0: Connection Pool Events](https://docs.sqlalchemy.org/en/20/core/events.html#connection-pool-events)
  Phân biệt các sự kiện tạo connection, checkout, checkin và những đường vòng đời đặc biệt khi đối soát.
- [SQLAlchemy 2.0: Working with Transactions and the DBAPI](https://docs.sqlalchemy.org/en/20/tutorial/dbapi_transactions.html)
  Tra phạm vi `engine.connect()`, kết thúc transaction và cách context manager quản lý tài nguyên.
- [Python 3.12: contextlib.contextmanager](https://docs.python.org/3.12/library/contextlib.html#contextlib.contextmanager)
  Đối chiếu cleanup bằng `try`/`finally` quanh `yield` và cách truyền ngoại lệ qua context manager tự xây.
