# Chi phí cố định, xử lý theo lô và tái sử dụng kết quả

Trong chương **Hiệu năng và tin cậy**, nhiều cải thiện lớn đến từ một quan sát đơn giản: **mỗi lần bắt đầu một công việc đều có chi phí**, ngay cả khi lượng dữ liệu cần xử lý rất nhỏ. Mở kết nối, gọi API, gửi truy vấn cơ sở dữ liệu, tạo tiến trình, cấp phát bộ đệm hoặc chuẩn bị một phép tính đều có thể tốn tài nguyên trước khi phần việc chính bắt đầu.

Hai hướng tối ưu phổ biến là:

- **Xử lý theo lô (batching):** gom nhiều đơn vị công việc tương thích để trả chi phí khởi động, điều phối hoặc giao tiếp ít lần hơn.
- **Tái sử dụng kết quả (reuse, memoization, caching):** giữ lại kết quả hoặc trạng thái đã chuẩn bị để tránh lặp lại công việc khi điều kiện cho phép.

Cả hai đều gắn với nền tảng khoa học máy tính: phân tích độ phức tạp, cấu trúc dữ liệu, tính đúng đắn của hàm, bộ nhớ, hệ điều hành, mạng và cơ sở dữ liệu. Tuy nhiên, giảm số lần gọi hay tăng cache hit chưa tự bảo đảm hệ thống nhanh hơn và đáng tin cậy hơn. Cần xét độ trễ, thông lượng, bộ nhớ, trạng thái dữ liệu và hành vi khi lỗi.

## 1. Chi phí cố định là gì?

**Chi phí cố định (fixed cost, setup overhead)** là phần chi phí phát sinh cho một lần khởi tạo hoặc điều phối công việc, tương đối ít phụ thuộc vào số phần tử bên trong lần xử lý đó. Ví dụ:

| Hoạt động | Chi phí có thể trả trước phần việc chính | Chi phí tăng theo lượng việc |
| --- | --- | --- |
| Gọi HTTP | Chuẩn bị request, điều phối, round trip mạng; đôi khi thiết lập kết nối | Truyền payload, mã hóa/giải mã, xử lý từng mục |
| Truy vấn DB | Gửi lệnh, lập kế hoạch/thực thi ban đầu, round trip | Đọc hàng, join, lọc, truyền kết quả |
| Xử lý tệp | Mở tệp, chuẩn bị bộ đệm, metadata | Đọc/ghi số byte thực tế |
| Tác vụ nền | Tạo job, xếp lịch, chuyển ngữ cảnh | Tính toán và I/O của từng job |
| Phép tính | Khởi tạo cấu trúc, tiền xử lý, biên dịch/chuẩn bị | Các bước thuật toán chính |
| Mã hóa dữ liệu | Chuẩn bị bộ mã hóa và vùng đệm | Mã hóa từng byte hoặc bản ghi |

Một mô hình đơn giản cho `n` phần tử được xử lý trong **một lần gọi** là:

```text
T(n) ≈ F + n × c

F: chi phí cố định mỗi lần gọi (ms)
c: chi phí xử lý biến đổi trung bình cho một phần tử (ms/phần tử)
n: số phần tử trong lần gọi
```

Ví dụ giả định `F = 8 ms` và `c = 0,2 ms`. Xử lý một phần tử mất khoảng `8,2 ms`; xử lý 100 phần tử cùng một lần mất khoảng `28 ms` trong mô hình này.

**Điều kiện của mô hình:** `F` chỉ gần như cố định trong một miền kích thước và môi trường nhất định; `c` được giả định không đổi; các thao tác không chồng lấp; chưa tính áp lực hàng đợi, giới hạn payload hay thay đổi thuật toán. Đối với tác vụ thực, hàm chi phí có thể có phần phi tuyến, bậc thang hoặc phụ thuộc trạng thái cache.

### 1.1. Cố định theo *mỗi lần gọi* khác cố định theo *vòng đời*

Không phải mọi chi phí khởi động đều phải trả ở mọi request:

- **Mỗi lần gọi:** round trip mạng hoặc điều phối truy vấn.
- **Mỗi kết nối:** thiết lập TCP/TLS, xác thực hoặc tạo session; có thể được chia sẻ qua nhiều lời gọi.
- **Mỗi tiến trình:** nạp thư viện, tạo thread pool, khởi tạo runtime.
- **Mỗi lần triển khai:** xây dựng index, tạo dữ liệu tiền tính toán hoặc biên dịch trước.

Nếu đã dùng connection pool, không nên tiếp tục cộng chi phí thiết lập TCP/TLS cho **mọi** truy vấn. Khi đo phải phân biệt kết nối mới, kết nối tái sử dụng và thời gian chờ lấy kết nối từ pool.

### 1.2. Big-O và chi phí cố định

Big-O mô tả tốc độ tăng chi phí tiệm cận, còn người dùng chờ bằng thời gian thực. Một hàm `O(1)` có thể tạo một lời gọi mạng mất nhiều mili giây; một vòng lặp `O(n)` trên dữ liệu nằm trong RAM có thể nhanh hơn trong một workload nhỏ.

Ví dụ, thực hiện `n` lời gọi mỗi lời gọi có phần cố định `F` dẫn tới chi phí khoảng `nF`, dù phép xử lý bên trong từng lời gọi chỉ có độ phức tạp `O(1)`. Đó là lý do việc xem xét **ranh giới gọi hàm, I/O và số round trip** quan trọng ngang với việc chọn thuật toán phù hợp.

## 2. Vì sao xử lý theo lô tiết kiệm chi phí?

Xét `n` công việc nhỏ được gửi **tuần tự**, mỗi việc có cùng chi phí cố định `F` và chi phí biến đổi `c`:

```text
Xử lý riêng lẻ:  T_separate(n) ≈ n × (F + c)
Xử lý theo lô:   T_batch(n)    ≈ F + n × c + G(n)

G(n): chi phí phụ thêm cho việc gom, tổ chức, xử lý
      và phân phối kết quả của lô (nếu có)
```

Nếu tạm giả định `G(n) = 0`, với 100 phần tử, `F = 8 ms`, `c = 0,2 ms`:

| Cách thực hiện | Biểu thức | Tổng thời gian mô hình |
| --- | --- | ---: |
| 100 lời gọi tuần tự | `100 × (8 + 0,2)` | 820 ms |
| Một lô 100 phần tử | `8 + 100 × 0,2` | 28 ms |
| Chênh lệch | `820 / 28` | Khoảng 29,3 lần |

Đây là **số minh họa của mô hình**, không phải số đo benchmark. Trong ứng dụng thực, lời gọi có thể chạy song song, gộp lô có overhead, backend có giới hạn, và payload lớn có thể tăng thời gian truyền hoặc chiếm bộ nhớ. Vì vậy, không thể suy ra mọi hệ thống sẽ nhanh hơn 29,3 lần khi gộp 100 yêu cầu.

### 2.1. Bản chất của batching

```mermaid
flowchart LR
    subgraph S[Thực hiện riêng lẻ]
      A1[Phần tử 1] --> R1[Lời gọi 1]
      A2[Phần tử 2] --> R2[Lời gọi 2]
      A3[Phần tử 3] --> R3[Lời gọi 3]
    end
    subgraph B[Thực hiện theo lô]
      C1[Phần tử 1] --> Q[Bộ gom lô]
      C2[Phần tử 2] --> Q
      C3[Phần tử 3] --> Q
      Q --> R[Một lời gọi chứa nhiều phần tử]
    end
```

Batching không nhất thiết làm **tổng phép toán trên từng phần tử** giảm. Nó thường giảm chi phí chung như số lời gọi, round trip, thao tác mở/đóng hoặc điều phối. Nếu phép xử lý mỗi phần tử vẫn chiếm phần lớn thời gian, hiệu quả batching có thể thấp.

### 2.2. Chi phí trung bình trên một phần tử

Khi một lô có `n` phần tử, chi phí trung bình theo mô hình là:

```text
Average cost per item ≈ F/n + c + G(n)/n
```

Khi `n` tăng, thành phần `F/n` nhỏ đi. Đây là ý tưởng **phân bổ chi phí cố định (amortization)** lên nhiều đơn vị công việc.

Tuy nhiên, **chi phí trung bình thấp** không đồng nghĩa **độ trễ cho từng phần tử thấp**. Nếu phải chờ đủ 100 phần tử mới gửi lô, phần tử đầu tiên có thể phải đợi lâu trước khi được xử lý. Đối với request tương tác, thời gian chờ gom lô có thể quan trọng hơn phần thời gian tiết kiệm khi thực thi.

## 3. Batching xuất hiện ở đâu trong hệ thống?

| Lĩnh vực | Thực hiện riêng lẻ | Cách gom lô | Rủi ro cần kiểm tra |
| --- | --- | --- | --- |
| Cơ sở dữ liệu | Truy vấn từng mã sản phẩm | Truy vấn danh sách mã theo lô | Kích thước truy vấn, giới hạn tham số, kết quả thiếu |
| API | Gọi endpoint cho từng đối tượng | Endpoint nhận danh sách đối tượng | Payload, trạng thái lỗi từng phần |
| Ghi tệp | Nhiều lần ghi rất nhỏ | Bộ đệm rồi ghi theo khối | Mất dữ liệu chưa flush khi sự cố |
| Hàng đợi sự kiện | Gửi một message mỗi lần | Gửi một nhóm message | Xác nhận riêng, gửi trùng, thứ tự |
| Phân tích dữ liệu | Xử lý một bản ghi mỗi lần gọi | Xử lý theo vector/lô | Dung lượng RAM, độ trễ chờ lô |
| ML inference | Suy luận riêng từng mẫu | Dynamic batching nhiều mẫu | Bộ nhớ thiết bị, tail latency |
| Thao tác mạng | Nhiều gói/payload nhỏ | Ghép bản ghi khi giao thức cho phép | Kích thước thông điệp, tương thích giao thức |

Một hệ thống thường kết hợp nhiều lớp. Ví dụ: dịch vụ web gộp tra cứu nhiều mã thành một query SQL, còn driver hoặc database cũng có cơ chế batching riêng. Không nên mặc định hai lớp batching luôn cộng lợi ích; cần đo tổng đường đi.

### 3.1. Tránh N+1 query

Giả sử trang danh sách 50 đơn hàng. Ứng dụng thực hiện một truy vấn lấy đơn, rồi 50 truy vấn khác để lấy tên khách hàng: **51 round trip**.

```python
# Mã giả, không phụ thuộc thư viện DB cụ thể:
orders = db.fetch_orders(limit=50)

for order in orders:
    order.customer = db.fetch_customer(order.customer_id)
```

Giải pháp có thể là join dữ liệu trong DB, hoặc lấy các khách cần thiết bằng một truy vấn theo lô. Điều quan trọng là **giảm round trip**, đồng thời giữ đúng dữ liệu:

```python
# Mã giả: giá trị trả về là mapping từ customer_id tới khách.
orders = db.fetch_orders(limit=50)
customer_ids = list({o.customer_id for o in orders})
customers = db.fetch_customers_by_ids(customer_ids)

for order in orders:
    order.customer = customers.get(order.customer_id)
```

Nếu một số `customer_id` không tồn tại, phải có quy tắc xử lý: trả lỗi, hiển thị “không tìm thấy” hay bỏ bản ghi? Nếu một khách xuất hiện ở nhiều đơn, việc loại trùng giúp giảm công việc, nhưng **kết quả đầu ra của từng đơn vẫn phải giữ nguyên vị trí và số lượng**.

## 4. Ví dụ Python: gộp truy vấn, giữ nguyên hành vi

Để tách yếu tố **đúng chức năng** khỏi yếu tố **số lần gọi**, ta mô phỏng một kho sản phẩm có hai giao diện. Đây là ví dụ minh họa, chưa kết nối DB hay mạng thật:

```python
class Catalog:
    def __init__(self, records: dict[str, str]):
        self.records = records
        self.calls = 0

    def get_one(self, sku: str) -> str | None:
        self.calls += 1
        return self.records.get(sku)

    def get_many(self, skus: list[str]) -> dict[str, str]:
        self.calls += 1
        return {
            sku: self.records[sku]
            for sku in skus
            if sku in self.records
        }


def find_individually(skus: list[str], catalog: Catalog):
    return [catalog.get_one(sku) for sku in skus]


def find_in_batches(
    skus: list[str], catalog: Catalog, batch_size: int = 100
):
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")

    # Giữ thứ tự xuất hiện đầu tiên khi loại trùng.
    unique_skus = list(dict.fromkeys(skus))
    by_sku = {}

    for start in range(0, len(unique_skus), batch_size):
        chunk = unique_skus[start:start + batch_size]
        by_sku.update(catalog.get_many(chunk))

    # Khôi phục đúng thứ tự và số lượng đầu vào, kể cả mã trùng.
    return [by_sku.get(sku) for sku in skus]
```

Đối chiếu cùng dữ liệu:

```python
records = {"A": "Áo", "B": "Bút", "C": "Cặp"}
requested = ["A", "B", "A", "missing"]

single = Catalog(records)
batched = Catalog(records)

original = find_individually(requested, single)
optimized = find_in_batches(requested, batched, batch_size=10)

assert original == ["Áo", "Bút", "Áo", None]
assert optimized == original
assert single.calls == 4
assert batched.calls == 1
```

Điều đã được kiểm tra là **tính tương đương đầu ra** và **số lần đi qua giao diện kho** trong mô hình. Chưa có bằng chứng rằng phiên bản theo lô thực sự nhanh hơn khi kết nối mạng hoặc DB thật. Việc tối ưu chỉ có giá trị sau khi đo với độ lớn dữ liệu, khối lượng truy vấn và chiến lược index đại diện.

Một số chi tiết đáng chú ý:

- **Thứ tự:** dictionary được dùng làm bảng tra, còn danh sách đầu ra tái tạo theo `skus` ban đầu.
- **Bản ghi trùng:** xử lý theo lô chỉ tra một lần cho `"A"`, nhưng vẫn trả hai kết quả tương ứng.
- **Không tìm thấy:** cả hai phiên bản đều trả `None`. Đây là hợp đồng lựa chọn trong ví dụ, không phải quy tắc chung cho mọi API.
- **Lô rỗng:** không phát sinh lời gọi `get_many`.
- **Giới hạn kích thước:** `batch_size` giúp tránh một yêu cầu quá lớn; giá trị thật phải phù hợp với backend.
- **Tính nhất quán:** ví dụ giả định records không thay đổi trong lúc xử lý. Với DB thực, các lời gọi riêng có thể đọc dữ liệu ở những thời điểm khác nhau; chuyển sang một query/lô có thể thay đổi snapshot quan sát được.

### 4.1. Kiểm thử những gì khi thay từ riêng lẻ sang theo lô?

Ít nhất cần các trường hợp: đầu vào rỗng, một phần tử, phần tử trùng, phần tử thiếu, dữ liệu lớn hơn kích thước lô, lô cuối không đủ phần tử, lỗi từng phần và lỗi backend toàn phần. Nếu thứ tự đầu ra là hợp đồng, phải kiểm tra việc giữ thứ tự.

Nếu các thao tác có tác dụng phụ như ghi đơn hàng, yêu cầu còn phức tạp hơn. Một câu lệnh ghi nhiều bản ghi có thể có ngữ nghĩa **tất cả thành công hoặc tất cả thất bại**, hoặc **thành công một phần**, tùy giao diện và giao dịch. Không được mặc định xử lý theo lô có cùng semantics lỗi như từng lời gọi riêng.

## 5. Kích thước lô: càng lớn chưa chắc càng tốt

Khi lô lớn hơn, phần `F/n` giảm. Nhưng cũng có thể tăng:

- Thời gian chờ đủ phần tử để tạo lô.
- Bộ nhớ giữ phần tử và kết quả.
- Kích thước request/response, thời gian truyền và giải mã.
- Nguy cơ chạm giới hạn của DB, broker, RPC hoặc bộ nhớ thiết bị.
- Thời gian một tác vụ lớn chiếm worker, khóa hay kết nối.
- Số đơn vị công việc phải thử lại nếu lỗi xử lý cả lô.
- Độ trễ của phần tử nhỏ đứng sau một lô quá lớn.

Giả sử request đến trung bình 2 phần tử/giây và chính sách chỉ gửi khi đủ 100 phần tử. Tốc độ này khiến việc thu thập 100 phần tử mất khoảng 50 giây tính từ lô trống theo mô hình đến đều; các phần tử đầu có thể phải đợi rất lâu. Vì thế dynamic batching thường kết hợp **ngưỡng kích thước** với **ngưỡng thời gian chờ**.

```mermaid
flowchart TD
    A[Nhận phần tử mới] --> B[Đưa vào bộ đệm có giới hạn]
    B --> C{Đủ số phần tử hoặc số byte?}
    C -- Có --> F[Gửi lô]
    C -- Chưa --> D{Đạt thời gian chờ tối đa hoặc deadline?}
    D -- Có --> F
    D -- Chưa --> E[Tiếp tục nhận khi còn dung lượng]
    E --> C
    F --> G[Xử lý kết quả / lỗi từng phần]
```

Các ngưỡng thường cần phối hợp:

| Ngưỡng | Bảo vệ điều gì? |
| --- | --- |
| `max_items` | Số bản ghi trong lô |
| `max_bytes` | Kích thước payload, RAM, giới hạn truyền |
| `max_wait` | Độ trễ chờ gom lô |
| `deadline` | Không xử lý một việc đã hết thời hạn hữu ích |
| `max_in_flight_batches` | Số lô đang xử lý song song |
| `max_pending` | Lượng công việc lưu trong bộ đệm |

**Không có một kích thước lô tối ưu chung.** Trong hệ thống chạy batch nền, throughput và tổng chi phí có thể được ưu tiên. Trong giao diện tương tác, p95/p99 và deadline thường quan trọng hơn việc giảm vài phần trăm chi phí trung bình.

### 5.1. Điểm hòa vốn khi gom lô

Nếu gom lô phát sinh thêm một chi phí tổ chức cố định `G`, và công việc từng phần tử có chi phí như nhau, ta có:

```text
T_separate(n) = n(F + c)
T_batch(n)    = F + G + nc

Batch có lợi theo tổng thời gian tuần tự khi:
(n - 1)F > G
```

Ví dụ `F = 5 ms`, `G = 12 ms`: cần `(n - 1) × 5 > 12`, tức `n >= 4` trong mô hình nguyên này. Với `n = 3`, tiết kiệm hai lần chi phí khởi tạo (10 ms) chưa bù được 12 ms thêm vào để gom lô.

Khi chi phí biến đổi của hai phương án khác nhau, phải dùng `c_single` và `c_batch` trong phương trình, và đo thay vì coi chúng bằng nhau. Các khối lượng xử lý có thể song song càng khiến phép so tổng thời gian tuần tự ít đại diện cho **độ trễ từ phía người dùng**.

### 5.2. Chia lô (chunking)

Nếu hệ thống nhận 10.000 bản ghi, backend chỉ hỗ trợ 500 ID mỗi lần, hãy chia thành các lô tối đa 500 thay vì cố gửi một request khổng lồ. Tuy nhiên, số lô song song cũng cần được giới hạn theo công suất thực tế. Chia lô là công cụ quản lý tài nguyên; nó không tự đảm bảo giảm tổng thời gian nếu backend yếu hoặc mức song song vượt giới hạn.

## 6. Tái sử dụng kết quả: tránh tính lại cùng một việc

Batching giảm **số lần khởi động cho nhiều công việc khác nhau**; reuse giảm **số lần làm lại một công việc tương đương**.

Ví dụ:

- Cùng một biểu thức toán học với cùng đầu vào được gọi nhiều lần.
- Nhiều màn hình cần một thông tin danh mục ít thay đổi.
- Một template được biên dịch hoặc một cấu trúc chỉ mục được xây dựng để dùng lặp lại.
- Một truy vấn báo cáo tốn kém được nhiều người xem với cùng phạm vi dữ liệu.
- Nhiều lần tra cứu cùng mã sản phẩm xuất hiện trong một request.

Các hình thức thường gặp:

| Cơ chế | Tái sử dụng gì? | Phạm vi ví dụ |
| --- | --- | --- |
| **Memoization** | Đầu ra của một hàm theo khóa đầu vào | Hàm thuần túy, lời gọi lặp lại |
| **In-process cache** | Dữ liệu trong bộ nhớ tiến trình | Lookup, cấu hình đọc nhiều |
| **Shared/distributed cache** | Dữ liệu chia sẻ giữa nhiều tiến trình | Danh mục, session theo thiết kế |
| **HTTP cache/CDN** | Response phù hợp chính sách cache | Tài nguyên tĩnh, nội dung công khai |
| **Connection pool** | Kết nối đã thiết lập | Truy vấn DB, gọi HTTP |
| **Prepared statement / plan reuse** | Công việc chuẩn bị câu lệnh | Truy vấn lặp cùng cấu trúc |
| **Precomputation/materialization** | Kết quả tính trước | Tổng hợp báo cáo hoặc bảng tra |

Những cơ chế này có **ngữ nghĩa và mức độ tin cậy khác nhau**. Tái sử dụng kết nối không có nghĩa tái sử dụng dữ liệu trả về; một HTTP cache tuân theo quy tắc cache khác với một dictionary giữ kết quả tính toán; một materialized view phải được làm mới theo chính sách rõ ràng.

### 6.1. Memoization với hàm thuần túy

Một hàm thuần túy có đầu ra chỉ phụ thuộc vào đầu vào, không có tác dụng phụ quan sát được. Với đầu vào giống nhau, có thể giữ kết quả để tái sử dụng.

```python
from functools import lru_cache

@lru_cache(maxsize=256)
def fibonacci(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n < 2:
        return n
    return fibonacci(n - 1) + fibonacci(n - 2)

assert fibonacci(10) == 55
first_info = fibonacci.cache_info()
assert fibonacci(10) == 55
second_info = fibonacci.cache_info()
assert second_info.hits > first_info.hits
```

Với ví dụ đệ quy này, cache giúp tránh tính lặp lại cùng các giá trị trung gian. `maxsize=256` là giới hạn số kết quả được lưu, không phải giới hạn kích thước bộ nhớ tuyệt đối. Hàm vẫn có giới hạn độ sâu đệ quy khi `n` lớn; trong ứng dụng thực có thể chọn quy hoạch động lặp để tiết kiệm stack.

**Không memoize mù quáng** hàm đọc giờ hiện tại, giá mới nhất, trạng thái thanh toán, dữ liệu quyền truy cập hoặc hàm có tác dụng phụ. Nếu đầu ra thay đổi theo thời gian, người dùng hay phiên bản cấu hình, các yếu tố đó phải được đưa vào khóa hoặc được kiểm soát bằng cơ chế hết hạn/vô hiệu hóa phù hợp.

### 6.2. Tránh lặp công việc ngay trong một request

Trong ví dụ catalog, `dict.fromkeys(skus)` loại các mã trùng trước khi truy vấn. Đây là **khử trùng lặp (deduplication)**, một dạng tái sử dụng kết quả ngay trong phạm vi request. Nó khác cache liên request ở chỗ không cần giữ trạng thái qua thời gian dài, giúp đơn giản hóa vấn đề hết hạn dữ liệu.

Có ba cách tiết kiệm khác nhau:

1. **Deduplicate:** không làm hai lần cùng một yêu cầu trong một tập công việc.
2. **Batch:** xử lý nhiều yêu cầu *khác nhau* trong ít lần gọi hơn.
3. **Cache:** lưu kết quả cho các lần gọi *sau* khi điều kiện hợp lệ.

Có thể kết hợp ba cách, nhưng không nhất thiết càng nhiều lớp càng tốt.

## 7. Khi nào cache đúng và khi nào cache nguy hiểm?

Một cache thường dựa trên **khóa (key)**, **giá trị (value)**, **thời hạn hoặc quy tắc hiệu lực**, và **cơ chế loại bỏ/vô hiệu hóa**. Để sử dụng đúng phải xác định điều gì làm cho hai yêu cầu được phép chia sẻ một kết quả.

### 7.1. Thiết kế khóa cache

Giả sử API tính giá phụ thuộc `product_id`, `currency`, `customer_tier` và `price_version`. Nếu cache chỉ dựa vào `product_id`, một khách ở hạng khác hoặc sử dụng tiền tệ khác có thể nhận giá sai.

Khóa có thể được thiết kế:

```text
price:{product_id}:{currency}:{customer_tier}:{price_version}
```

Đây là biểu diễn khái niệm. Trong triển khai thật, cần mã hóa/chuẩn hóa giá trị để tránh va chạm hoặc ký tự phân cách nhập nhằng. Nếu dữ liệu bị ràng buộc theo tenant, vùng địa lý, ngôn ngữ hay quyền truy cập, các yếu tố tương ứng phải được xét. Không đưa token, mật khẩu hoặc thông tin nhạy cảm vào key/log thiếu bảo vệ.

### 7.2. TTL và vô hiệu hóa (invalidation)

- **TTL (time to live):** dữ liệu chỉ được sử dụng trong khoảng thời gian được phép, sau đó cần lấy lại.
- **Invalidate on write:** khi nguồn dữ liệu thay đổi, những cache entry liên quan được xóa hoặc cập nhật.
- **Versioned key:** kết quả gắn với phiên bản dữ liệu/cấu hình; thay đổi phiên bản dùng khóa khác.
- **Explicit refresh:** tái tính theo lịch, sự kiện hoặc thao tác nghiệp vụ.
- **No-cache cho dữ liệu đặc biệt:** một số thông tin đòi tính nhất quán hoặc bảo mật nghiêm ngặt không phù hợp với loại cache đang có.

TTL không tự bảo đảm dữ liệu luôn mới. Nếu TTL là 5 phút, giá trị có thể cũ trong thời gian đó, tùy thời điểm nguồn dữ liệu thay đổi. Một cache dùng cho giá thanh toán hoặc tồn kho cần hợp đồng về mức cũ cho phép và bước xác nhận lại trước giao dịch.

### 7.3. Cache hit, miss và chi phí trung bình

Giả sử:

- `H`: chi phí đọc khi cache hit.
- `M`: chi phí khi cache miss, gồm tra nguồn và lưu lại nếu có.
- `h`: hit rate, tỷ lệ tra cứu trúng cache trong một tập đo.

Mô hình chi phí trung bình mỗi lần tra cứu:

```text
E[T] ≈ h × H + (1 - h) × M
```

Ví dụ minh họa: `H = 1 ms`, `M = 40 ms`, `h = 0,90`. Khi đó `E[T] ≈ 0,9 × 1 + 0,1 × 40 = 4,9 ms`, dưới giả định các lần tra cứu thuộc cùng một nhóm và chi phí ổn định.

Con số này **chưa tính** chi phí ghi, làm mới, vô hiệu hóa cache, bộ nhớ và contention. Hit rate cao cũng không chứng minh tính đúng: cache có thể trả kết quả cũ hoặc không đúng quyền. Cần đo cả **tỷ lệ cache miss, tuổi dữ liệu, bộ nhớ, tỷ lệ lỗi và độ trễ p95/p99**.

### 7.4. Cache stampede và tải khi hết hạn

Nếu một khóa rất phổ biến hết hạn và 1.000 request cùng lúc đều đi lấy dữ liệu ở DB, cache miss có thể tạo một đợt tải lớn. Đây là **cache stampede** hoặc thundering herd.

Các biện pháp có thể xem xét:

- **Single-flight/request coalescing:** một tiến trình hoặc nhóm phối hợp chỉ để một truy vấn làm mới cùng khóa, các request còn lại chờ hoặc dùng kết quả phù hợp.
- **TTL có jitter:** phân tán thời gian hết hạn của nhiều khóa.
- **Làm mới trước hạn:** tính lại dữ liệu phổ biến khi gần hết hạn.
- **Stale-while-revalidate** khi hợp đồng cho phép trả dữ liệu cũ ngắn hạn.
- **Giới hạn đồng thời và backpressure** cho lưu lượng đi tới nguồn dữ liệu.

Cơ chế chờ làm mới cũng cần timeout và xử lý lỗi; nếu chỉ một thao tác làm mới bị treo, mọi request cùng khóa có thể phải đợi. Không nên dùng dữ liệu cũ khi nghiệp vụ yêu cầu xác nhận trạng thái mới nhất.

## 8. Tái sử dụng tài nguyên chuẩn bị: connection pool và precomputation

Không phải tối ưu nào cũng liên quan đến việc lưu đầu ra. Có thể tái sử dụng **nguồn lực đã chuẩn bị**:

**Connection pooling:** một nhóm kết nối DB/HTTP được tái sử dụng thay vì tạo mới cho từng thao tác. Điều này giúp phân bổ chi phí thiết lập kết nối. Nhưng pool có kích thước hữu hạn; khi nhiều request cùng cần kết nối, thời gian chờ pool có thể trở thành nút thắt. Pool quá lớn có thể đẩy quá nhiều truy vấn tới DB.

**Prepared statement hoặc plan reuse:** các truy vấn lặp cùng cấu trúc có thể giảm công việc phân tích/chuẩn bị câu lệnh, tùy DB và driver. Không nên kết luận chắc chắn có lợi nếu backend đã tự cache hoặc đặc tính truy vấn thay đổi mạnh.

**Precomputation/materialization:** thay vì tính báo cáo doanh thu từ toàn bộ lịch sử mỗi lần người dùng mở trang, hệ thống có thể lưu bảng tổng hợp được cập nhật theo quy định. Đánh đổi là chi phí cập nhật, lưu trữ và độ trễ làm mới. Nếu báo cáo cần con số tức thời, phải xác nhận bảng tổng hợp có đáp ứng yêu cầu không.

**Tái sử dụng cấu trúc dữ liệu:** ví dụ xây `set` một lần để tra cứu nhiều lần thay vì duyệt `list` ở mỗi truy vấn. Việc xây `set` cần `O(n)` thời gian trung bình và bộ nhớ bổ sung; phép tra cứu membership trung bình thường gần `O(1)`, nhưng không bảo đảm mọi trường hợp có chi phí hằng.

Tất cả các cách này đều là bài toán **trả chi phí một lần rồi dùng lại nhiều lần**. Khác biệt nằm ở đơn vị tái sử dụng, thời gian sống và quy tắc đúng đắn.

## 9. So sánh: batching, caching và thuật toán tốt hơn

Giả sử dịch vụ cần tìm 20 mã sản phẩm. Trong đó có 5 mã bị lặp, còn lại 15 mã khác nhau; dữ liệu được lấy từ cơ sở dữ liệu qua mạng.

| Phương án | Việc tiết kiệm | Chi phí/điều kiện còn lại |
| --- | --- | --- |
| Gọi riêng 20 lần | Không có tối ưu | 20 round trip và chi phí DB |
| Loại trùng rồi gọi riêng | 5 lần tra cứu trùng | 15 round trip |
| Gộp 15 mã thành một query | Chi phí nhiều round trip | Cần map lại đầu ra, xử lý missing |
| Cache 15 mã trong ứng dụng | Lần tra cứu sau có thể không hỏi DB | Cache miss, freshness, memory, invalidation |
| Thay cấu trúc/index DB tốt hơn | Giảm chi phí truy vấn bên trong DB | Index chiếm lưu trữ, chi phí cập nhật |
| Kết hợp các cách | Có thể giảm nhiều phần chi phí | Nguy cơ phức tạp, khó đo riêng tác dụng |

Điều quyết định là **nút thắt**. Nếu việc xử lý kết quả CPU chiếm gần toàn bộ thời gian, giảm round trip có thể ít tác dụng. Nếu DB bị nghẽn vì nhiều truy vấn nhỏ, caching và batching có thể giảm tải đáng kể. Nếu dữ liệu thay đổi liên tục và cần tính nhất quán cao, cache liên request có thể tạo nhiều rủi ro hơn lợi ích.

### 9.1. Góc nhìn định luật Amdahl

Giả sử một request mất 200 ms, trong đó 150 ms ở phần truy vấn có thể tối ưu; 50 ms còn lại không đổi. Dù làm truy vấn nhanh gấp 5 lần, thời gian tổng dự kiến là:

```text
T_new = 150/5 + 50 = 80 ms
Speedup_total = 200/80 = 2,5 lần
```

Không thể kết luận request nhanh gấp 5 lần chỉ từ việc một thành phần đã nhanh gấp 5. Với batching và caching cũng vậy: hãy đo phần thời gian thực sự được loại bỏ trong **toàn bộ request**.

## 10. Batch và cache ảnh hưởng đến độ tin cậy như thế nào?

Tối ưu hiệu năng có thể thay đổi semantics của hệ thống, nhất là khi có dữ liệu, giao dịch và retry.

### 10.1. Lỗi từng phần trong một lô

Giả sử gửi một lô 100 yêu cầu ghi DB. Có thể xảy ra:

- Lô là một transaction: hoặc tất cả commit, hoặc tất cả rollback.
- Backend xử lý từng mục: 97 mục thành công, 3 mục lỗi.
- Request timeout sau khi backend đã xử lý một số hoặc toàn bộ mục nhưng client chưa biết kết quả.
- Một bản ghi vi phạm ràng buộc khiến các mục khác bị ảnh hưởng tùy cơ chế API.

Cần **đọc và định nghĩa chính xác hợp đồng của backend**. Nếu có partial success, API nên cung cấp trạng thái theo mã định danh từng mục; nếu hệ thống yêu cầu tính nguyên tử, cần giao dịch hoặc cơ chế bảo đảm phù hợp. Việc retry toàn bộ lô sau timeout có thể tạo bản ghi trùng nếu thiếu idempotency.

### 10.2. Cache và yêu cầu truy cập

Nếu dữ liệu liên quan đến người dùng hoặc tổ chức, việc tái sử dụng kết quả giữa các request phải giữ được ranh giới phân quyền. Cùng một URL hoặc mã tài nguyên chưa chắc được phép chia sẻ response giữa hai tài khoản.

Cần kiểm tra:

- Cache key có xét đúng phạm vi truy cập, tenant và quyền?
- Response có thể chứa dữ liệu riêng tư hay thông tin nhạy cảm?
- Chính sách HTTP cache cho phép lưu ở shared cache không?
- Khi quyền thay đổi hoặc tài khoản bị thu hồi, dữ liệu cũ có tiếp tục được phục vụ sai không?
- Log và metric có vô tình lộ dữ liệu nằm trong key hay payload không?

Một cache hit nhanh nhưng tiết lộ dữ liệu không được phép là **thất bại về tính đúng và bảo mật**.

### 10.3. Batching và độ trễ ở đuôi phân bố

Một lô lớn có thể khiến một phần tử rất chậm giữ kết quả của cả lô, hoặc khiến lỗi một phần kéo dài nhiều request. Các hệ thống cần kiểm tra **p50, p95, p99**, thời gian chờ gom lô và tỷ lệ lỗi từng mục, thay vì chỉ thời gian xử lý lô trung bình.

### 10.4. Cache miss khi quá tải

Cache có thể giảm mạnh truy vấn DB ở trạng thái bình thường. Nhưng khi cache mất hiệu lực hàng loạt, restart hoặc cache server hỏng, DB có thể phải phục vụ toàn bộ lưu lượng đột ngột. Thiết kế tin cậy cần đo năng lực nguồn dữ liệu khi hit rate giảm, giới hạn đồng thời truy vấn lại và có phương án suy giảm an toàn.

## 11. Đo lường: tối ưu chi phí thực thay vì đếm lời gọi

Một kế hoạch đo có thể theo các bước:

1. **Chọn workload:** số phần tử/request, tỷ lệ trùng, kích thước payload, tỷ lệ cache hit/miss, dữ liệu nhỏ và lớn, độ đồng thời.
2. **Chốt hợp đồng:** đầu ra, thứ tự, thiếu dữ liệu, phiên bản, quyền truy cập, lỗi một phần.
3. **Đo baseline:** p50/p95/p99, throughput, CPU, RAM, query count, round trip, DB load, tỷ lệ lỗi.
4. **Thay đổi một cơ chế:** ví dụ chỉ batching, hoặc chỉ cache; giữ các điều kiện đo tương ứng.
5. **Đo lại:** chú ý chi phí gom lô và thời gian chờ, chi phí làm mới, bộ nhớ và các request thất bại.
6. **Kiểm thử tính đúng đắn:** so sánh kết quả, trường hợp biên, tính nhất quán và hành vi retry.
7. **Thử tải bất lợi:** cache lạnh, burst, lỗi backend, lô quá lớn, dữ liệu thay đổi trong khi xử lý.
8. **Kết luận theo phạm vi:** ghi điều kiện thực nghiệm và những trường hợp hiệu quả giảm hoặc đảo chiều.

| Chỉ số | Cho biết điều gì? | Cần kết hợp với |
| --- | --- | --- |
| Lời gọi DB/request | Tác động của batching và dedup | Thời gian DB, rows scanned, lock wait |
| Số phần tử/lô | Mức gộp thực tế | Thời gian chờ lô, p95/p99 |
| Cache hit rate | Mức tái sử dụng | Freshness, miss latency, memory |
| P95/p99 latency | Trải nghiệm phần request chậm | Timeout, tỷ lệ lỗi, phân đoạn workload |
| Throughput thành công | Số công việc hoàn tất hữu ích | Tỷ lệ từ chối, request trùng/retry |
| RAM và cache evictions | Chi phí lưu trữ kết quả | GC, OOM, chi phí rebuild |
| DB CPU/IOPS và query plan | Tải thật ở backend | Concurrency và queue wait |
| Tỷ lệ dữ liệu cũ/sai | Rủi ro tính nhất quán | Hợp đồng nghiệp vụ, invalidation |

**Benchmark không thay thế phân tích:** nếu cache hit rate 99% trên dữ liệu thử gồm vài khóa lặp liên tục nhưng dữ liệu thực có hàng triệu khóa mới, kết quả đo sẽ đánh giá quá cao lợi ích. Nếu batch thử trên 10 phần tử nhưng production có lô 50.000 phần tử, có thể bỏ sót giới hạn RAM hoặc payload.

### 11.1. Đo riêng chi phí khởi tạo

Có thể so ba nhóm với cùng quy mô công việc:

- Chạy 100 lần riêng lẻ trên cùng kết nối đã làm nóng.
- Chạy một lô 100 phần tử trên cùng kết nối.
- Lặp phép đo khi dùng kết nối mới hoặc cache lạnh, nếu hệ thống có trường hợp đó.

Việc phân biệt kết nối nóng/lạnh và cache nóng/lạnh giúp tránh nhầm lợi ích connection pooling với lợi ích batching hay caching dữ liệu. Cần xem biến động của nhiều lần đo, không khẳng định tốc độ chỉ dựa trên một lần chạy.

### 11.2. Đo công việc “có ích”

Một số hệ thống có retry và công việc trùng. Đếm request hoàn tất chưa chắc bằng đếm tác vụ nghiệp vụ hoàn tất. Nếu gửi hai lần cùng một đơn hàng và trả hai HTTP 200, có thể chỉ có một đơn nghiệp vụ duy nhất cần được ghi. Hãy theo dõi định danh công việc, số lượng yêu cầu đến, số công việc duy nhất và kết quả cuối để đánh giá đúng.

## 12. Checklist quyết định trước khi tối ưu

1. **Điểm nghẽn:** đã có profile, trace hoặc metric cho thấy chi phí nào đang chi phối?
2. **Chi phí cố định:** đó là overhead mỗi lời gọi, mỗi kết nối hay mỗi lần khởi tạo?
3. **Tương thích batching:** các công việc có thể gom mà vẫn giữ hợp đồng và thứ tự cần thiết?
4. **Giới hạn kích thước:** có max items, bytes, wait, deadline và concurrency?
5. **Tác dụng phụ:** xử lý lô có làm thay đổi transaction, rollback, retry hoặc idempotency?
6. **Điều kiện reuse:** kết quả phụ thuộc những đầu vào, quyền, thời gian và phiên bản nào?
7. **Freshness:** TTL, invalidation và mức dữ liệu cũ cho phép đã rõ?
8. **Bộ nhớ:** dữ liệu cache, kích thước lô và kết nối giữ lại có giới hạn?
9. **Hành vi khi lỗi:** cache miss hàng loạt, backend chậm và lỗi từng mục đã có chính sách?
10. **Đo lường:** có so sánh cùng workload, bao gồm p95/p99, throughput, lỗi và resource?
11. **Hồi quy:** có test bảo vệ đầu ra, dữ liệu cũ, quyền truy cập và hành vi thay đổi có chủ đích?
12. **Triển khai:** có cơ chế theo dõi sau khi bật tối ưu và cách quay về khi kết quả xấu?

## 13. Bài tập thực hành

### Bài A — Phân bổ chi phí cố định

Một dịch vụ xử lý 120 bản ghi. Mỗi lời gọi tốn 6 ms khởi tạo, mỗi bản ghi tốn 0,1 ms xử lý. Giả sử xử lý tuần tự, một lô không có overhead gom bổ sung.

1. Tính tổng thời gian của 120 lời gọi riêng.
2. Tính thời gian một lô 120 bản ghi.
3. Tính tốc độ cải thiện theo mô hình.
4. Nêu ít nhất ba lý do kết quả đo ngoài thực tế có thể khác.

*Đáp án đối chiếu:* riêng lẻ `120 × 6,1 = 732 ms`; một lô `6 + 120 × 0,1 = 18 ms`; tốc độ theo mô hình `732/18 ≈ 40,7` lần. Kết quả thực còn phụ thuộc độ đồng thời, payload, chi phí gom lô và backend.

### Bài B — Điểm hòa vốn

Mỗi lời gọi có chi phí cố định 4 ms. Gom một lô phát sinh thêm 10 ms tổ chức; chi phí biến đổi trên mỗi phần tử như nhau. Tìm số phần tử nhỏ nhất để gộp lô tiết kiệm thời gian theo mô hình tuần tự.

*Đáp án đối chiếu:* `(n - 1) × 4 > 10`, nên `n >= 4`. Tại `n = 3`, phần tiết kiệm 8 ms chưa đủ bù chi phí tổ chức 10 ms.

### Bài C — Giữ hợp đồng khi loại trùng và gom lô

Từ danh sách `["A", "B", "A", "missing", "C"]`, hãy viết kết quả mong đợi nếu `A`, `B`, `C` có dữ liệu còn `missing` không tồn tại. Giải thích vì sao không thể trả một dictionary trực tiếp thay cho danh sách nếu người dùng cần kết quả theo đúng vị trí ban đầu. Bổ sung kiểm thử lô lớn hơn `batch_size` và lô rỗng.

### Bài D — Thiết kế cache key

Giá sản phẩm phụ thuộc mã sản phẩm, loại tiền, hạng khách hàng và phiên bản bảng giá. Hãy đề xuất khóa cache, quy tắc làm mới và kiểm thử đảm bảo giá của hai hạng khách không bị nhầm. Cho biết tại sao chỉ dùng mã sản phẩm là chưa đủ.

### Bài E — Chọn max wait và max size

Một dịch vụ nhận trung bình 2 công việc/giây, mỗi công việc phải có phản hồi trong 500 ms kể từ khi vào. Phương án chỉ chờ đủ 100 việc mới chạy lô sẽ gây vấn đề gì? Hãy đề xuất giới hạn kích thước, giới hạn thời gian chờ và cách xét deadline. Giải thích việc giới hạn `max_wait` không tự bảo đảm toàn bộ thời gian phản hồi dưới 500 ms.

### Bài F — Cache stampede

Một khóa báo cáo được 2.000 người dùng truy cập gần như đồng thời đúng lúc TTL hết hạn. Hãy mô tả số lần truy vấn DB có thể tăng ra sao nếu mọi cache miss tự gọi DB, và đề xuất cơ chế single-flight, jitter hoặc làm mới sớm. Thử bổ sung điều kiện lỗi DB để đánh giá cơ chế phục hồi.

### Bài G — Chọn cải tiến dựa trên đo đạc

Một API có tổng thời gian 300 ms: 20 ms tính toán, 230 ms truy vấn DB, 50 ms tuần tự hóa và truyền. Nhóm định làm tính toán nhanh gấp 4, hoặc giảm phần DB từ 230 xuống 70 ms bằng cách gộp truy vấn. Theo giả định các phần khác không đổi, tính tổng thời gian mới của từng phương án và giải thích nên ưu tiên đo kiểm phương án nào.

*Đáp án đối chiếu:* tối ưu CPU còn `20/4 + 230 + 50 = 285 ms`; giảm phần DB còn `20 + 70 + 50 = 140 ms`. Các số là dự đoán theo mô hình, cần kiểm tra tính đúng đắn và đo thật.

**Tiêu chí tự đánh giá:** Có thể phân biệt overhead một lần gọi với chi phí biến đổi; tính được lợi ích batching dưới giả định rõ; biết lúc nào reuse hợp lệ; trình bày các rủi ro về dữ liệu cũ, bộ nhớ, thứ tự, lỗi từng phần và đo được thay đổi ở độ trễ toàn hệ thống.

## 14. Ghi nhớ

**Chi phí cố định** khiến nhiều công việc nhỏ, dù thuật toán đơn giản, có thể trở nên tốn kém khi bị chia thành quá nhiều lời gọi. **Batching** phân bổ overhead lên nhiều phần tử; **deduplication và caching** tránh lặp lại những việc tương đương; **pooling và precomputation** tái sử dụng tài nguyên hoặc kết quả đã chuẩn bị.

Những kỹ thuật này chỉ có lợi khi phù hợp với hợp đồng nghiệp vụ và workload. Lô quá lớn có thể làm tăng độ trễ chờ và bộ nhớ; cache có thể trả dữ liệu cũ hoặc sai quyền; retry một lô thất bại có thể tạo tác dụng phụ lặp. Hãy bắt đầu từ bằng chứng đo đạc, kiểm tra tính đúng đắn và đo lại toàn bộ luồng xử lý. Đó là cách biến kiến thức về thuật toán, dữ liệu, mạng và cơ sở dữ liệu thành cải thiện hiệu năng đáng tin cậy.
