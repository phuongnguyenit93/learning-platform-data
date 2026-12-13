# Phân phối lô theo nhóm dữ liệu hoặc loại thao tác

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **gom lô (batching)**, **phân nhóm (grouping)**, **phân vùng (partitioning)** và **định tuyến (routing)** trong một pipeline dữ liệu.
- Chọn khóa nhóm theo **tenant, thực thể, phân vùng lưu trữ, loại dữ liệu hoặc loại thao tác** dựa trên hợp đồng nghiệp vụ và mẫu truy cập.
- Biết khi nào có thể gom các thao tác đồng nhất để tối ưu và khi nào việc gom theo loại thao tác có thể **làm sai thứ tự hoặc tính nguyên tử**.
- Thiết kế bộ gom lô có giới hạn số phần tử, tổng byte và thời gian chờ; xử lý nhóm quá lớn hoặc quá nhỏ.
- Xác định chính sách lỗi, retry, idempotency, công bố kết quả, phân phối công việc và điều tiết tải theo từng nhóm.
- Cân nhắc tính cục bộ bộ nhớ, AoS/SoA, ECS, xử lý theo khối và SIMD khi nhóm dữ liệu theo đường xử lý nóng.
- Kiểm tra một phương án phân phối lô bằng độ đúng đắn, thông lượng, độ trễ, độ lệch tải và chi phí vận hành.

Bài thuộc chương **Xử lý theo lô** của **DATA_ORIENTED_PROGRAMMING**. Phạm vi module nhấn mạnh biểu diễn hợp đồng rõ ràng, giảm trạng thái biến đổi chia sẻ và tách phép xử lý khỏi mô hình dữ liệu. Khi có nhiều loại dữ liệu hoặc phép xử lý, lựa chọn nhóm nào được đưa vào cùng một lô là một phần của **thiết kế hợp đồng**, không chỉ là mẹo tăng tốc.

## 1. Vì sao không nên gom mọi bản ghi vào cùng một lô?

Giả sử một nền tảng học tập nhận các sự kiện:

~~~text
1. Tenant A: tạo lượt ghi danh E-01
2. Tenant B: cập nhật tiến độ E-90
3. Tenant A: cập nhật tiến độ E-01
4. Tenant A: hủy lượt ghi danh E-01
5. Tenant B: cập nhật tiến độ E-91
~~~

Một cách đơn giản là gom 500 sự kiện bất kỳ thành một batch rồi gửi cho một worker. Cách đó có thể hoạt động, nhưng chưa tận dụng được đặc điểm của dữ liệu:

- Các tenant có thể nằm ở **shard** hoặc vùng bảo mật khác nhau.
- Các phép **tạo**, **cập nhật** và **hủy** có cách ghi dữ liệu và yêu cầu xác thực khác nhau.
- Sự kiện của cùng một lượt ghi danh có thể cần **giữ thứ tự**.
- Tenant lớn có thể chiếm toàn bộ lô, khiến tenant nhỏ phải chờ.
- Một phần lỗi không nhất thiết đòi hỏi thử lại các phần còn lại.

Một kế hoạch tốt cần trả lời **bản ghi nào được phép đi chung, xử lý bởi ai, theo thứ tự nào và kết quả được xác nhận ra sao**.

### 1.1. Bốn thuật ngữ dễ nhầm

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Grouping** | Những phần tử nào có cùng thuộc tính? | Nhóm theo tenant hoặc operation |
| **Partitioning** | Tập dữ liệu được chia thành những miền không chồng lấn nào? | Mỗi entity thuộc một partition theo khóa |
| **Batching** | Một lần xử lý gồm bao nhiêu phần tử? | Tối đa 200 bản ghi hoặc 1 MiB |
| **Routing** | Lô được gửi đến tài nguyên xử lý nào? | Shard 2, worker ghi, worker tính toán |

Các thuật ngữ liên quan nhưng không đồng nhất. Một partition có thể được chia thành nhiều batch; một worker có thể xử lý nhiều batch của nhiều partition; một nhóm dữ liệu có thể chỉ là ảnh chiếu phục vụ báo cáo, không phải đơn vị lưu trữ.

Ví dụ:

~~~text
Sự kiện đầu vào
      |
      v
 Kiểm tra schema, ID, quyền và phiên bản
      |
      v
 Phân nhóm theo khóa được chọn
      |
      v
 Chia mỗi nhóm thành batch có giới hạn
      |
      v
 Định tuyến đến worker/shard phù hợp
      |
      v
 Thực thi, xác nhận, retry và ghi nhận kết quả
~~~

Thứ tự triển khai có thể khác tùy hệ thống. Chẳng hạn có thể định tuyến trước rồi gom lô ngay tại từng worker. Quan trọng là các bất biến nghiệp vụ vẫn được giữ.

## 2. Bắt đầu bằng hợp đồng nghiệp vụ trước khi chọn khóa nhóm

Trước khi viết hàm **groupBy**, hãy xác định:

1. **Định danh:** mỗi sự kiện hoặc bản ghi có ID duy nhất nào?
2. **Quan hệ:** những bản ghi nào cùng thực thể, tenant, shard hoặc transaction?
3. **Thứ tự:** thứ tự toàn cục, thứ tự theo thực thể hay không có thứ tự cần giữ?
4. **Tính nguyên tử:** thao tác nào phải cùng thành công hoặc cùng thất bại?
5. **Quyền truy cập:** dữ liệu các tenant có được xử lý chung trong một batch không?
6. **Tài nguyên:** loại thao tác nào dùng cùng cơ sở dữ liệu, bảng, endpoint hoặc kernel?
7. **Giới hạn:** batch tối đa bao nhiêu phần tử, bao nhiêu byte, chờ bao lâu?
8. **Lỗi:** kết quả từng bản ghi, toàn lô hay toàn nhóm được xác nhận bằng gì?

Không phải mọi yêu cầu đều có câu trả lời giống nhau. Ví dụ, một hệ thống phân tích sự kiện chỉ đọc có thể gom theo loại sự kiện để tính thống kê; một hệ thống giao dịch lại cần giữ các thao tác của cùng tài khoản theo đúng thứ tự.

### 2.1. Ba trục phân phối độc lập

**Trục dữ liệu:** tenant, ID thực thể, nhóm khóa học, khu vực địa lý hoặc shard lưu trữ.

**Trục phép xử lý:** create, update, delete, validate, aggregate, export hoặc loại thuật toán tương ứng.

**Trục vận hành:** mức ưu tiên, tài nguyên CPU/GPU, giới hạn bộ nhớ, phiên bản schema hoặc hàng đợi chịu tải.

Một khóa phân nhóm có thể là tổ hợp:

~~~text
(tenant_id, storage_partition, operation_type)
~~~

Nhưng mỗi chiều thêm vào khóa có thể làm số nhóm tăng. Nhiều nhóm nhỏ có thể khó gom được lô đủ lớn; nhóm quá rộng có thể làm mất locality hoặc phá vỡ quy tắc thứ tự. Phải cân nhắc **độ hạt phân nhóm**.

## 3. Phân phối lô theo nhóm dữ liệu

### 3.1. Theo tenant: bảo mật, hạn mức và vùng sở hữu

Trong hệ thống đa khách hàng (multi-tenant), tenant thường là một ranh giới logic quan trọng. Có thể cần định tuyến mọi yêu cầu của tenant A đến một nhóm tài nguyên, còn tenant B đến nhóm khác.

~~~text
Input
  ├── Tenant A → queue A → worker/shard A
  └── Tenant B → queue B → worker/shard B
~~~

Lợi ích:

- Dễ áp dụng quota, giới hạn lưu lượng và theo dõi chi phí theo tenant.
- Tránh vô tình trộn dữ liệu giữa các phạm vi truy cập.
- Có thể giữ cache, kết nối hoặc tài nguyên lưu trữ gần dữ liệu đang xử lý.

Nhưng **gom theo tenant không tự động bảo đảm an toàn bảo mật**. Vẫn cần xác thực danh tính, kiểm tra quyền ở ranh giới, bảo vệ thông tin trong log và ngăn truy cập nhầm dữ liệu của tenant khác.

Nếu một tenant có hàng triệu sự kiện mỗi phút, không nên để tenant ấy dùng hết worker pool trong khi các tenant nhỏ bị đói tài nguyên. Cần chính sách **fairness**, quota hoặc phân vùng phù hợp.

### 3.2. Theo thực thể: giữ thứ tự cập nhật

Các thao tác lên cùng một thực thể thường phải được xử lý theo thứ tự hợp đồng:

~~~text
Enrollment E-01:
  CREATE (seq=1) → UPDATE (seq=2) → DELETE (seq=3)

Enrollment E-02:
  CREATE (seq=1) → UPDATE (seq=2)
~~~

Nếu gom theo **entity_id**, một worker có thể xử lý các sự kiện của cùng thực thể theo trình tự. Những thực thể độc lập có thể xử lý song song.

Tuy nhiên, **cùng khóa nhóm không tự động tạo thứ tự**: nếu hai batch của cùng thực thể được gửi đồng thời tới hai worker, batch sau vẫn có thể hoàn thành trước. Phải dùng hàng đợi có thứ tự theo khóa, một chủ sở hữu xử lý tuần tự hoặc cơ chế kiểm tra version/sequence.

Khi bản ghi phụ thuộc một nhóm liên thực thể (ví dụ chuyển tiền giữa hai tài khoản), khóa entity riêng có thể chưa đủ. Khi ấy cần cơ chế transaction, điều phối hoặc lựa chọn partition phù hợp với ràng buộc liên thực thể.

### 3.3. Theo shard dữ liệu: giảm truy cập chéo

Nếu cơ sở dữ liệu đã phân vùng, có thể đặt các thao tác cùng shard vào một batch để giảm số lần kết nối hoặc giao tiếp chéo:

~~~text
Hash/lookup của khóa định tuyến
     |
     +--> Shard 0: batch [A1, A4, A8]
     +--> Shard 1: batch [B2, B7]
     +--> Shard 2: batch [C3, C5, C6]
~~~

Lợi ích là một lô có thể dùng chung kết nối, transaction hoặc vùng cache của shard. Nhưng thao tác cần cập nhật nhiều shard vẫn đòi hỏi cơ chế phối hợp; việc chia theo shard không làm chúng tự nguyên tử.

Đừng dùng vị trí phần tử trong mảng như khóa shard lâu dài nếu mảng có thể bị sắp xếp hoặc nén. Hãy ưu tiên khóa logic ổn định hoặc bảng định tuyến có phiên bản.

### 3.4. Theo khóa nhóm để tổng hợp

Trong phân tích dữ liệu, có thể gom các bản ghi theo **course_id** để tính số lượt ghi danh, hay theo **category_id** để tính doanh thu.

~~~python
from collections import defaultdict

enrollments = [
    {"student_id": "U-01", "course_id": "C-01"},
    {"student_id": "U-02", "course_id": "C-02"},
    {"student_id": "U-03", "course_id": "C-01"},
]

counts = defaultdict(int)
for row in enrollments:
    counts[row["course_id"]] += 1

assert dict(counts) == {"C-01": 2, "C-02": 1}
~~~

Đây là **nhóm để tổng hợp**, không phải batch I/O. Một nhóm có thể được tính dần bằng nhiều chunk; không bắt buộc phải đưa toàn bộ bản ghi cùng khóa vào RAM trước khi đếm.

## 4. Phân phối lô theo loại thao tác

Một số phép xử lý có chi phí hoặc giao diện khác nhau:

- **CREATE:** thêm bản ghi, kiểm tra tính duy nhất và giá trị mặc định.
- **UPDATE:** sửa trường được phép, kiểm tra version và điều kiện tồn tại.
- **DELETE:** xóa hoặc đánh dấu không hoạt động, xử lý quan hệ phụ thuộc.
- **VALIDATE:** kiểm tra schema/hợp đồng nhưng không ghi.
- **EXPORT/AGGREGATE:** đọc và xử lý lượng lớn dữ liệu.

Gom các thao tác cùng loại thành batch **đồng nhất** có thể giúp:

1. Dùng chung mẫu câu lệnh và đường xử lý.
2. Tránh đổi nhánh xử lý quá thường xuyên ở mức bản ghi.
3. Chuẩn bị các cột dữ liệu phù hợp một kernel xử lý.
4. Giảm số lượt gọi API của tài nguyên đích.
5. Phân bổ worker theo loại tài nguyên: CPU, I/O hoặc GPU.

Ví dụ một pipeline độc lập cho các thay đổi cấu hình:

~~~text
Input events
      |
      +--> VALIDATE → batch checker
      +--> EXPORT   → batch serializer
      +--> AGGREGATE → batch analytics
~~~

Nếu các thao tác hoàn toàn độc lập và không có ràng buộc thứ tự chéo, nhóm theo operation thường phù hợp.

### 4.1. Nguy hiểm: nhóm theo operation có thể đảo thứ tự nghiệp vụ

Xem ba sự kiện trên cùng thực thể:

~~~text
Input đúng thứ tự:
  E-01: CREATE
  E-01: UPDATE
  E-01: DELETE
~~~

Nếu nhóm toàn bộ **CREATE** rồi chạy trước, sau đó **DELETE**, cuối cùng mới **UPDATE** (ví dụ do worker có tốc độ khác nhau), ta có thể tạo ra kết quả sai hoặc lỗi cập nhật bản ghi đã bị xóa.

**Quy tắc:** chỉ tách các thao tác sang những luồng độc lập khi hợp đồng cho phép chúng được sắp xếp lại. Nếu thứ tự theo thực thể bắt buộc, hãy giữ chuỗi theo thực thể và chỉ gom những **đoạn liên tiếp cùng operation** hoặc dùng phiên bản/trạng thái để kiểm soát thứ tự.

### 4.2. Gom lô đồng nhất khác với phân nhóm logic

Ví dụ, 300 thao tác UPDATE có thể dùng một câu lệnh batch, nhưng nếu chúng ghi lên ba shard khác nhau, chia theo **(shard, UPDATE)** thường phù hợp hơn.

Ngược lại, nếu nhóm theo nhiều trường quá chi tiết:

~~~text
(tenant, shard, operation, priority, schema_version, region)
~~~

có thể sinh rất nhiều nhóm chỉ chứa một hoặc hai phần tử. Khi đó chi phí điều phối của hàng nghìn batch nhỏ có thể vượt lợi ích từ độ đồng nhất. Cần đo phân phối kích thước nhóm.

## 5. Chọn khóa phân phối: một ma trận quyết định

| Khóa nhóm | Được lợi gì? | Rủi ro nổi bật | Khi cân nhắc |
|---|---|---|---|
| **tenant_id** | Giới hạn tải và tách phạm vi khách hàng | Tenant lớn tạo hot partition | Multi-tenant, quota hoặc quyền truy cập |
| **entity_id** | Giữ và kiểm tra thứ tự theo thực thể | Nhiều nhóm rất nhỏ | Ghi sự kiện phụ thuộc trạng thái trước |
| **storage_shard** | Giảm truy cập chéo shard | Không giải quyết transaction nhiều shard | Kho dữ liệu phân tán |
| **operation_type** | Dùng chung kernel/câu lệnh | Có thể đảo thứ tự thao tác cùng thực thể | Thao tác độc lập hoặc các pha riêng |
| **schema_version** | Giải mã đồng nhất và an toàn | Cần duy trì nhiều phiên bản xử lý | Nguồn thay đổi schema theo thời gian |
| **priority** | Ưu tiên đường xử lý quan trọng | Nhóm thấp ưu tiên bị đói | Công việc có SLA khác nhau |
| **(tenant, operation)** | Kết hợp cô lập và xử lý đồng nhất | Nhiều nhóm nhỏ; thứ tự theo entity có thể hỏng | Khi operation độc lập hoặc có rào chắn |
| **(entity, contiguous operation run)** | Giữ thứ tự theo entity và dùng batch đồng nhất | Batch có thể nhỏ | Xử lý sự kiện có phụ thuộc theo entity |

Chọn khóa đơn giản nhất thỏa **các bất biến bắt buộc**, sau đó thêm chiều nhóm khi số đo cho thấy lợi ích. Không nên bắt đầu bằng khóa quá nhiều trường chỉ vì chúng có sẵn trong bản ghi.

## 6. Ví dụ Python: thiết kế batch giữ đúng thứ tự theo thực thể

Ta sẽ biểu diễn sự kiện bằng một bản ghi dữ liệu, sau đó tách **quy tắc định tuyến** khỏi **quy tắc xử lý**. Mục tiêu:

- Một batch không trộn tenant hoặc entity.
- Không đổi thứ tự các sự kiện của cùng entity.
- Trong batch, operation phải đồng nhất.
- Batch không vượt giới hạn số sự kiện hoặc kích thước ước lượng.
- Không âm thầm ghi đè event ID trùng.

### 6.1. Định nghĩa dữ liệu và hợp đồng

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Event:
    event_id: str
    tenant_id: str
    entity_id: str
    operation: str
    sequence: int
    payload: str

@dataclass(frozen=True)
class Batch:
    routing_key: tuple[str, str]
    operation: str
    events: tuple[Event, ...]
    estimated_bytes: int

OPERATIONS = frozenset({"CREATE", "UPDATE", "DELETE"})

def estimated_event_bytes(event: Event) -> int:
    # Chỉ dùng để minh họa: ước lượng overhead cố định 128 byte.
    return len(event.payload.encode("utf-8")) + 128
~~~

**estimated_event_bytes** không phải phép đo chính xác kích thước request mạng: nó chưa tính đầy đủ encoding của ID, header, framing và metadata. Trong hệ thống thực, nên giới hạn theo kích thước **payload đã được serialize** hoặc dùng ước lượng bảo thủ có kiểm tra giới hạn cuối.

### 6.2. Phân nhóm theo khóa và bảo toàn thứ tự từng nhóm

~~~python
def plan_batches(
    events: list[Event],
    max_items: int,
    max_bytes: int,
) -> tuple[Batch, ...]:
    if max_items <= 0 or max_bytes <= 0:
        raise ValueError("Giới hạn phải dương")

    groups = {}
    event_ids = set()
    last_sequence = {}

    for event in events:
        if (not event.event_id or not event.tenant_id
                or not event.entity_id):
            raise ValueError("Thiếu ID")
        if event.operation not in OPERATIONS:
            raise ValueError("Operation không hỗ trợ")
        if event.event_id in event_ids:
            raise ValueError("Event ID trùng")
        event_ids.add(event.event_id)

        key = (event.tenant_id, event.entity_id)
        previous = last_sequence.get(key)
        if previous is not None and event.sequence <= previous:
            raise ValueError("Thứ tự sequence không tăng")
        last_sequence[key] = event.sequence

        groups.setdefault(key, []).append(event)

    batches = []
    for key, items in groups.items():
        current = []
        current_op = None
        current_bytes = 0

        for event in items:
            size = estimated_event_bytes(event)
            if size > max_bytes:
                raise ValueError("Một event vượt giới hạn batch")

            must_flush = current and (
                event.operation != current_op
                or len(current) >= max_items
                or current_bytes + size > max_bytes
            )
            if must_flush:
                batches.append(Batch(
                    key, current_op, tuple(current), current_bytes
                ))
                current = []
                current_bytes = 0

            current_op = event.operation
            current.append(event)
            current_bytes += size

        if current:
            batches.append(Batch(
                key, current_op, tuple(current), current_bytes
            ))

    return tuple(batches)
~~~

Đầu vào được duyệt theo thứ tự đã cung cấp; trong Python 3.7+, thứ tự chèn của dict được bảo đảm. Nhờ đó, trong từng nhóm, các sự kiện đi vào planner theo thứ tự gặp ban đầu và không bị sắp xếp lại.

**Giới hạn cần nói rõ:**

- Hàm kiểm tra sequence **tăng** trong dữ liệu được cung cấp, nhưng không bắt buộc liên tiếp. Nếu hệ thống cần phát hiện sequence bị thiếu, phải thêm quy tắc kiểm tra gap theo version đã biết.
- Hàm không tự biết liệu sự kiện đã được xử lý trong một lần gọi trước; dedup xuyên batch/công việc vẫn cần nơi lưu trạng thái idempotency.
- Việc gom toàn bộ nhóm vào dict dùng bộ nhớ **O(N)**. Với luồng vô hạn, cần partition queue có giới hạn và flush tăng dần.
- Planner giữ thứ tự *bên trong một nhóm*, nhưng worker thực thi phải tiếp tục giữ **thứ tự giữa các batch cùng khóa**.
- Nếu hợp đồng yêu cầu **thứ tự toàn cục giữa các khóa**, cách gom nhóm này không đáp ứng và không nên được dùng như thể có đáp ứng.

### 6.3. Thử với dữ liệu mẫu

~~~python
events = [
    Event("EV-1", "T-A", "E-01", "CREATE", 1, "{}"),
    Event("EV-2", "T-B", "E-99", "UPDATE", 7, '{"p":1}'),
    Event("EV-3", "T-A", "E-01", "UPDATE", 2, '{"p":2}'),
    Event("EV-4", "T-A", "E-01", "UPDATE", 3, '{"p":3}'),
    Event("EV-5", "T-B", "E-99", "UPDATE", 8, '{"p":4}'),
    Event("EV-6", "T-A", "E-01", "DELETE", 4, "{}"),
]

batches = plan_batches(events, max_items=2, max_bytes=500)
for batch in batches:
    print(batch.routing_key, batch.operation,
          [e.event_id for e in batch.events])
~~~

Kết quả theo thứ tự nhóm gặp lần đầu:

~~~text
('T-A', 'E-01') CREATE ['EV-1']
('T-A', 'E-01') UPDATE ['EV-3', 'EV-4']
('T-A', 'E-01') DELETE ['EV-6']
('T-B', 'E-99') UPDATE ['EV-2', 'EV-5']
~~~

Nhóm **T-A/E-01** phải được thực thi theo thứ tự CREATE → UPDATE → DELETE. Nhóm **T-B/E-99** có thể chạy độc lập khi không có ràng buộc liên nhóm.

Với dữ liệu trên, **max_items=2** khiến hai UPDATE của cùng entity đi chung một batch. Nếu ta chỉ gom theo operation trên toàn hệ thống rồi chạy các nhóm tùy ý, thứ tự trên có thể bị phá vỡ.

## 7. Định tuyến batch đến worker hoặc shard

Sau khi tạo batch, cần chọn đích xử lý. Có ít nhất hai chiến lược.

### 7.1. Bảng định tuyến tường minh

~~~text
(tenant_id, entity_id) → partition_id
partition_id           → worker/shard
~~~

Bảng định tuyến hữu ích khi có khả năng di chuyển tenant hoặc shard theo quyết định vận hành. Nó phải có phiên bản hoặc cơ chế cập nhật nhất quán để tránh gửi hai batch của cùng thực thể tới hai đích không đồng bộ khi tái cân bằng.

### 7.2. Hash ổn định để chọn partition

Ví dụ minh họa với thư viện chuẩn Python:

~~~python
import hashlib

def partition_for(
    tenant_id: str,
    entity_id: str,
    partition_count: int,
) -> int:
    if partition_count <= 0:
        raise ValueError("partition_count phải dương")

    key = (
        str(len(tenant_id)) + ":" + tenant_id
        + str(len(entity_id)) + ":" + entity_id
    )
    digest = hashlib.blake2b(
        key.encode("utf-8"), digest_size=8
    ).digest()
    value = int.from_bytes(digest, byteorder="big")
    return value % partition_count

assert 0 <= partition_for("T-A", "E-01", 8) < 8
~~~

Hash này **ổn định với cùng input, cùng thuật toán và cùng số partition**. Nó chỉ là ví dụ gán partition, **không phải mã hóa bảo mật hay cơ chế phân quyền**.

Không nên dùng **hash()** mặc định của Python làm định tuyến cố định giữa các tiến trình nếu cần tính lặp lại, vì hashing một số kiểu dữ liệu có thể được random hóa giữa các lần chạy.

**Lưu ý tái cân bằng:** với phép modulo, đổi partition_count từ 8 sang 9 có thể làm nhiều khóa đổi partition. Nếu hệ thống đang xử lý sự kiện có thứ tự, cần một quy trình di chuyển và bàn giao trạng thái. Có thể dùng bảng định tuyến, consistent hashing hoặc giao thức chuyển partition có phiên bản; không thể chỉ đổi số partition khi các batch cũ còn đang chạy rồi kỳ vọng thứ tự tự được giữ.

### 7.3. Giữ thứ tự trên đích thực thi

Một worker có thể nhận nhiều batch cho cùng khóa. Để không đảo thứ tự:

- Dùng hàng đợi có thứ tự theo partition/key.
- Tránh chạy đồng thời hai batch cùng khóa nếu hợp đồng không cho phép.
- Hoặc dùng **expected version/sequence** để từ chối, hoãn hay sắp lại thao tác tới muộn.
- Ghi nhận checkpoint cho biết sự kiện cuối cùng đã được xác nhận.

Định tuyến đúng khóa là điều kiện hữu ích, nhưng **không thay thế** những cơ chế này.

## 8. Hot partition, lệch tải và nhóm quá lớn

Giả sử 90% sự kiện thuộc một tenant rất lớn. Nếu định tuyến theo tenant_id và mỗi tenant chỉ có một worker, một worker có thể quá tải trong khi các worker khác rảnh.

Đây là hiện tượng **data skew** hoặc **hot partition**.

~~~text
Worker 0: Tenant lớn   [####################] 90%
Worker 1: Tenant nhỏ   [#]                     4%
Worker 2: Tenant nhỏ   [#]                     3%
Worker 3: Tenant nhỏ   [#]                     3%
~~~

Giải pháp phụ thuộc bất biến:

1. **Chia tenant lớn theo entity_id** nếu các entity độc lập.
2. Dùng nhiều partition con và giữ thứ tự theo từng khóa nhỏ hơn.
3. Cho phép worker lấy nhiều partition khác nhau khi sẵn sàng.
4. Cấp tài nguyên/giới hạn riêng cho tenant lớn, bảo vệ tenant khác.
5. Gom kết quả cục bộ rồi hợp nhất khi phép toán cho phép.

Nhưng nếu toàn bộ thao tác thuộc tenant lớn phải thực hiện theo một **thứ tự toàn cục**, không thể chia tùy ý mà vẫn giữ nguyên ngữ nghĩa. Khi ấy phải thiết kế một điểm sắp thứ tự, hoặc thay đổi hợp đồng nếu nghiệp vụ cho phép.

### 8.1. Nhóm quá nhỏ cũng gây tốn kém

Ở chiều ngược lại, gom theo quá nhiều thuộc tính có thể tạo hàng nghìn batch 1–2 phần tử. Khi đó:

- Chi phí lập lịch và request trên mỗi phần tử cao.
- Có nhiều bộ đệm và bộ hẹn giờ cần quản lý.
- Cache hoặc kết nối được tái sử dụng kém.
- Những nhóm ít sự kiện phải chờ timeout mới được flush.

Để tránh, có thể dùng **routing partition** có độ hạt lớn hơn, trong đó nhiều khóa độc lập được phục vụ bởi một hàng đợi. Tuy nhiên việc gom chung vào một physical batch vẫn phải đáp ứng ràng buộc quyền truy cập, thứ tự và khả năng xử lý của đích.

## 9. Giới hạn batch và cơ chế flush

Thông thường nên có nhiều điều kiện flush:

~~~text
Flush một nhóm khi xảy ra điều kiện đầu tiên:
  đủ 200 sự kiện
  HOẶC 1 MiB payload
  HOẶC phần tử đầu tiên đã chờ 100 ms
  HOẶC có yêu cầu đóng phiên/giao dịch
~~~

Các con số chỉ là ví dụ, không phải mặc định tối ưu.

### 9.1. Vì sao phải giới hạn theo byte?

Hai batch cùng có 200 phần tử có thể khác nhau hàng trăm lần về dung lượng nếu payload chứa tên, mô tả hoặc tệp lớn. Chỉ giới hạn số bản ghi có thể tạo request quá lớn hoặc vượt giới hạn bộ nhớ.

### 9.2. Vì sao phải giới hạn thời gian?

Một nhóm lưu lượng thấp có thể không bao giờ đạt 200 sự kiện. Nếu không có timeout, người dùng phải chờ vô hạn. Timeout đặt giới hạn độ trễ gom lô.

### 9.3. Đo chi phí giữa batch lớn và nhỏ

Mô hình đơn giản:

\[
T \approx N t + \left\lceil\frac{N}{B}\right\rceil c
       + T_{\mathrm{queue}} + T_{\mathrm{retry}},
\]

trong đó:

- **N**: số phần tử.
- **t**: công việc hữu ích cho một phần tử.
- **B**: kích thước batch.
- **c**: chi phí cố định cho một batch.
- **T_queue**: chờ gom lô/lập lịch.
- **T_retry**: công việc phải làm lại khi lỗi.

Khi tăng B, phần chi phí **c** thường giảm, nhưng thời gian chờ, bộ nhớ và chi phí retry có thể tăng. Đo cả **throughput, p95/p99 latency, số byte bộ đệm đỉnh và thời gian giao dịch**, thay vì chỉ đo số request.

### 9.4. Producer nhanh hơn consumer

Nếu nguồn phát 30.000 sự kiện/giây nhưng hệ thống đích chỉ xử lý 10.000 sự kiện/giây, hàng đợi tăng 20.000 sự kiện mỗi giây nếu không điều tiết.

**Backpressure** cần xác định:

- Giới hạn hàng đợi theo số phần tử và byte.
- Khi đầy, nguồn bị chậm lại, từ chối, ghi đĩa hay bỏ sự kiện theo hợp đồng?
- Có thể phân bổ công bằng giữa các tenant/priority không?
- Một nhóm quá tải có chặn nhóm khác không?

Tăng batch size không tự giải quyết sự mất cân bằng tốc độ nếu tài nguyên đích đã bão hòa.

## 10. Giao dịch và tính nhất quán ở ranh giới nhóm

Đơn vị nhóm không nhất thiết là đơn vị transaction.

Ví dụ:

- Một batch có 500 sự kiện UPDATE độc lập có thể trả **partial success**.
- Một nhóm gồm ba thay đổi phải bảo đảm cùng một đơn hàng hợp lệ có thể yêu cầu **all-or-nothing**.
- Một thao tác cần ghi hai shard không tự thành nguyên tử chỉ vì được gửi bằng một batch.

### 10.1. Partial success

Một API có thể trả:

~~~json
{
  "batchId": "B-204",
  "results": [
    {"eventId": "EV-21", "status": "ok"},
    {"eventId": "EV-22", "status": "invalid"},
    {"eventId": "EV-23", "status": "ok"}
  ]
}
~~~

Người gửi có thể thử lại những sự kiện chưa thành công, nhưng cần biết một lỗi là **vĩnh viễn** (sai schema, sai quyền, ID không hợp lệ) hay **tạm thời** (timeout, giới hạn tài nguyên).

### 10.2. All-or-nothing

Nếu toàn batch phải được commit cùng nhau, cần cơ sở dữ liệu hoặc cơ chế thực thi thực sự hỗ trợ transaction/rollback trong phạm vi đó. Việc gom theo entity hoặc operation không tự tạo transaction.

Nếu yêu cầu transaction vượt nhiều shard, cần thiết kế giao dịch phân tán, quy trình điều phối hay bù trừ theo hợp đồng; không thể “làm nguyên tử” bằng việc đổi khóa nhóm.

### 10.3. Công bố một phiên bản dữ liệu hoàn chỉnh

Trong xử lý trong bộ nhớ, có thể xây một phiên bản kết quả theo batch trong vùng do một worker sở hữu:

~~~text
Version R
    |
    v
Validate → group → transform in owned buffers
    |
    v
Check invariants / group consistency
    |
    v
Publish version R+1
~~~

Nếu nhiều người đọc, việc công bố và thu hồi phiên bản cũ cần đồng bộ đúng. Một **unmodifiable view** của nguồn còn được sửa không tự là snapshot nhất quán.

## 11. Retry, idempotency và xử lý lặp

Giả sử một batch gồm 100 sự kiện được gửi đi nhưng kết nối mất trước khi client nhận phản hồi. Server có thể đã xử lý 70 sự kiện.

Nếu gửi lại cả batch mà không có định danh thao tác, một số side effect có thể được thực hiện hai lần.

Hợp đồng thường cần:

1. **event_id** hoặc idempotency key ổn định.
2. Chính sách lưu kết quả đã xử lý theo ID trong khoảng thời gian phù hợp.
3. Có thể tra cứu trạng thái của sự kiện chưa rõ kết quả.
4. Thứ tự xử lý theo khóa nếu thao tác có phụ thuộc.
5. Retry có giới hạn và có backoff để tránh làm hệ thống quá tải.
6. Nơi xử lý sự kiện không thể tiếp tục, như **dead-letter queue** có chính sách bảo mật và thời hạn lưu trữ.

### 11.1. Idempotent không đồng nghĩa giao hàng exactly-once

Một thông điệp có thể được giao nhiều lần. **Idempotency** giúp xử lý lại cùng một thao tác mà không làm thay đổi kết quả vượt mức hợp đồng.

Ví dụ, “đặt trạng thái thành active” có thể idempotent nếu xử lý cùng một phiên bản phù hợp; “cộng thêm 100 điểm thưởng” không idempotent nếu không có khóa khử trùng và trạng thái thực thi.

Không nên mặc định hàng đợi hoặc mạng bảo đảm “exactly-once end-to-end”. Cần xác định rõ điểm xác nhận, giao dịch và lưu trạng thái dedup.

### 11.2. Retry theo nhóm nào?

- **Retry phần tử:** khi API trả kết quả từng phần tử và các phần tử độc lập.
- **Retry batch:** khi batch nguyên tử hoặc chỉ có thể gửi lại cùng batch; cần dedup.
- **Retry theo khóa:** khi phải giữ thứ tự và không được vượt qua sự kiện đang lỗi.

Nếu một sự kiện E-01/seq=2 lỗi tạm thời, không được tự động xử lý seq=3 như thể seq=2 đã thành công khi hợp đồng yêu cầu đúng thứ tự. Có thể phải chặn riêng khóa E-01, không nhất thiết chặn mọi khóa khác.

## 12. Đảm bảo thứ tự và tính công bằng

### 12.1. Thứ tự toàn cục và thứ tự theo khóa

**Thứ tự toàn cục** yêu cầu tất cả sự kiện được thực thi theo một chuỗi duy nhất. Điều này có thể hạn chế khả năng song song.

**Thứ tự theo khóa** chỉ yêu cầu các sự kiện của cùng entity hoặc tài khoản giữ trình tự; những khóa độc lập có thể tiến hành đồng thời.

Nếu nghiệp vụ không yêu cầu thứ tự, không nên tự tạo rào chắn toàn cục vì nó làm giảm thông lượng.

### 12.2. Head-of-line blocking

Nếu một batch chậm đứng đầu hàng đợi chung, nhiều nhóm khác có thể phải chờ dù chúng độc lập. Đây là **head-of-line blocking**.

Có thể giảm bằng:

- Queue hoặc partition riêng cho nhóm nóng.
- Worker pool xử lý các khóa độc lập.
- Giới hạn công việc mỗi lần lấy từ một nhóm.
- Round-robin hoặc weighted fair scheduling giữa các tenant/priority.

Nhưng không được đảo thứ tự *trong cùng một khóa* nếu hợp đồng cấm.

### 12.3. Chính sách công bằng

Một scheduler có thể dùng **round-robin** để mỗi nhóm được xử lý lần lượt, hoặc **weighted fair queueing** để nhóm ưu tiên cao nhận thêm năng lực.

Quy tắc chọn scheduler phải đi kèm giới hạn: số sự kiện tồn, độ tuổi sự kiện cũ nhất và thời gian chờ tối đa. Không nên chỉ tối ưu thông lượng tổng mà để một tenant bị chờ vô hạn.

## 13. Liên hệ với AoS, SoA, ECS và SIMD

Phân phối batch theo **loại thao tác** có liên hệ trực tiếp với cách bố trí bộ nhớ.

### 13.1. AoS: bản ghi dễ xử lý đầy đủ

~~~cpp
struct Entity {
    float x, y;
    float vx, vy;
    int id;
    int health;
};

std::vector<Entity> entities;
~~~

**AoS (Array of Structures)** thuận lợi khi một thao tác cần phần lớn trường của cùng một thực thể. Một vector bản ghi trong C++ đã lưu các bản ghi liên tiếp; không phải mọi AoS đều gây một cấp phát heap riêng cho từng thực thể.

### 13.2. SoA: nhóm theo trường và kernel cần dữ liệu

~~~cpp
struct Motion {
    std::vector<float> x, y, vx, vy;
};

void advance(Motion& m, float dt) {
    for (std::size_t i = 0; i < m.x.size(); ++i) {
        m.x[i] += m.vx[i] * dt;
        m.y[i] += m.vy[i] * dt;
    }
}
~~~

Trong ví dụ này, **SoA (Structure of Arrays)** tách các cột số phục vụ system chuyển động khỏi ID hoặc dữ liệu hiển thị. Hợp đồng thực thi cần kiểm tra rằng các cột có cùng số phần tử trước khi chạy; mã mẫu giả định bất biến ấy đã được bảo đảm bởi bên tạo dữ liệu.

Nếu có nhiều loại phép xử lý, có thể dùng các batch đồng nhất:

~~~text
MOVE batch   → dùng Position + Velocity → kernel chuyển động
DAMAGE batch → dùng Health + Damage     → kernel giảm máu
RENDER batch → dùng Position + Sprite   → kernel hiển thị
~~~

Việc nhóm theo kernel có thể giúp tránh tải những trường không cần dùng và tận dụng vòng lặp đồng nhất. Tuy nhiên, nếu MOVE và DAMAGE của cùng thực thể có phụ thuộc thời gian hoặc hiệu ứng chéo, không thể tự ý đổi thứ tự các pha.

### 13.3. ECS: định tuyến theo tập component

Trong **Entity-Component-System (ECS)**:

- Entity thường là ID.
- Component chứa dữ liệu.
- System biến đổi những entity có đủ component phù hợp.

Một ECS dùng archetype/chunk có thể nhóm thực thể cùng tập component, sau đó MovementSystem xử lý lần lượt những chunk có Position và Velocity:

~~~text
Archetype Position + Velocity
    |
    +--> Chunk 0: Position[] + Velocity[]
    +--> Chunk 1: Position[] + Velocity[]

Archetype Position + Velocity + Health
    |
    +--> Chunk 2: Position[] + Velocity[] + Health[]
~~~

Đây là phân phối theo **nhóm dữ liệu có cấu trúc tương đồng**. Khi thêm hoặc xóa component, entity có thể chuyển archetype/chunk, dẫn đến chi phí di chuyển dữ liệu và cập nhật ID → vị trí.

### 13.4. SIMD không phải hệ quả tự động của batching

**SIMD** thực hiện cùng phép toán trên nhiều giá trị trong một lệnh. Batch đồng nhất và mảng số liên tục thường thuận lợi cho vector hóa, nhưng:

- Nhánh xử lý không đồng nhất làm khó vector hóa.
- Tập dữ liệu quá nhỏ có thể không bù được setup.
- Truy cập ngẫu nhiên hoặc lần theo con trỏ có thể hạn chế throughput.
- Khi băng thông RAM đã bão hòa, tăng tốc phép tính không nhất thiết cải thiện nhiều.

Đừng định tuyến dữ liệu thành batch đồng nhất chỉ vì kỳ vọng SIMD nếu chi phí phân nhóm, chuyển layout và ghép kết quả lớn hơn lợi ích thực đo.

## 14. Thiết kế pipeline nhiều giai đoạn

Trong một hệ thống thực tế, có thể kết hợp các chiến lược theo từng giai đoạn:

~~~text
                          +---------------------+
Input events ------------>| Parse & validate    |
                          +----------+----------+
                                     |
                                     v
                           Route by tenant/key
                                     |
                 +-------------------+-------------------+
                 |                                       |
             Partition A                             Partition B
                 |                                       |
       Keep per-key order                      Keep per-key order
                 |                                       |
       Build bounded batches                    Build bounded batches
                 |                                       |
      Homogeneous operation runs              Independent event groups
                 |                                       |
           Writer workers                         CPU workers
                 |                                       |
                 +-------------------+-------------------+
                                     |
                             Result / checkpoint
~~~

Cách này có thể giữ thứ tự theo khóa ở tầng partition, đồng thời tận dụng các batch đồng nhất trong những đoạn đủ điều kiện. Mỗi tầng cần một hợp đồng rõ:

- **Parser:** loại schema/version nào được chấp nhận?
- **Router:** khóa và routing version nào quyết định partition?
- **Batcher:** giới hạn phần tử/byte/thời gian và khi nào flush?
- **Worker:** có cần chạy tuần tự cùng khóa không?
- **Writer:** partial success hay transaction nguyên tử?
- **Checkpoint:** lúc nào một sự kiện được coi là hoàn tất?

### 14.1. Định tuyến theo loại tài nguyên

Không phải mọi operation cần cùng worker:

| Công việc | Đường xử lý thường đáng cân nhắc | Điều cần đo |
|---|---|---|
| Ghi nhiều bản ghi cùng shard | Batch database writer | Round-trip, transaction time, lock |
| Tính toán số đồng nhất | CPU/SIMD hoặc GPU kernel | Throughput, byte/s, chi phí copy |
| Xuất file lớn | Chunk serializer và I/O stream | Buffer đỉnh, thời gian I/O, backpressure |
| Kiểm tra schema phức tạp | CPU validation workers | CPU time, lỗi từng bản ghi |
| Cập nhật trạng thái theo thực thể | Keyed ordered queue | Lag theo khóa, thứ tự, retry |

GPU có thể xử lý rất nhanh một kernel đồng nhất nhưng mất chi phí chuyển dữ liệu CPU–GPU; gom batch chưa đủ lớn có thể chậm hơn chạy trên CPU. Chỉ chọn khi phép đo cho thấy tổng chi phí có lợi.

## 15. Đo chất lượng phân phối lô

Một thiết kế chỉ đạt throughput cao nhưng tạo backlog lớn hoặc làm lỗi dữ liệu không phải là thiết kế tốt. Hãy đo ít nhất:

**Hiệu năng:**

- Sự kiện/giây, byte/giây, batch/giây.
- Thời gian xử lý một batch và thời gian chờ trước khi được flush.
- Độ trễ đầu-cuối p50, p95, p99.
- Số lần setup/request/transaction đã tránh được.
- CPU, GC, bộ nhớ đỉnh, cache miss, băng thông khi công cụ hỗ trợ.

**Phân bố nhóm:**

- Số nhóm đang hoạt động.
- Kích thước batch trung bình, trung vị, p95; phần trăm batch 1 phần tử.
- Phân phối độ lớn các partition, nhóm nóng nhất.
- Độ tuổi sự kiện cũ nhất và backlog theo tenant/priority.
- Tỷ lệ thời gian worker rảnh so với worker quá tải.

**Độ đúng đắn và độ tin cậy:**

- Số sự kiện trùng, bị trễ hoặc gap sequence.
- Tỷ lệ partial failure, retry và dead-letter.
- Số transaction rollback và thời gian giữ khóa.
- Tỷ lệ kết quả sai do trộn phiên bản hoặc đổi thứ tự.
- Số lần route nhầm shard hoặc không đồng nhất routing version.

### 15.1. Một thí nghiệm so sánh hợp lý

Cho cùng một tập sự kiện, so sánh:

1. Một hàng đợi FIFO chung, batch theo số lượng.
2. Nhóm theo tenant, giới hạn batch như nhau.
3. Nhóm theo entity khi cần thứ tự.
4. Nhóm theo operation trong các phạm vi bảo đảm độc lập.

Giữ **cùng phép xử lý, dữ liệu, tài nguyên và chính sách lỗi** ở mức có thể. Kiểm tra kết quả nghiệp vụ giống nhau trước khi so tốc độ. Nếu một phương án không giữ thứ tự bắt buộc, phải loại phương án đó thay vì coi nó là “nhanh hơn”.

## 16. Những sai lầm thường gặp

### 16.1. Gom theo operation rồi đảo thứ tự create/update/delete

Nếu cùng entity có các bước phụ thuộc, tách toàn bộ CREATE và DELETE sang hai hàng đợi độc lập có thể làm dữ liệu sai. Dùng per-key ordering hoặc các pha có barrier khi nghiệp vụ yêu cầu.

### 16.2. Gom nhiều tenant vào một batch không có kiểm tra quyền

Chia nhóm bằng mã tenant không thay cho xác thực/ủy quyền. Phải kiểm soát phạm vi dữ liệu ở ranh giới đọc và ghi, đặc biệt khi tái sử dụng worker hoặc bộ đệm.

### 16.3. Chọn quá nhiều trường trong khóa nhóm

Khóa quá chi tiết tạo nhiều batch nhỏ, phí setup và lịch trình cao. Đo độ phân mảnh nhóm trước khi thêm chiều phân nhóm mới.

### 16.4. Định tuyến bằng hash không ổn định giữa tiến trình

Hash mặc định của ngôn ngữ có thể không lặp lại qua các lần chạy. Khi cần routing ổn định, dùng thuật toán định tuyến và số partition đã được quy định, kèm phiên bản để hỗ trợ tái cân bằng.

### 16.5. Đổi số partition trong lúc batch cũ còn chạy

Khóa có thể di chuyển sang worker mới trước khi worker cũ xử lý xong. Nếu cần thứ tự theo khóa, phải bàn giao quyền sở hữu và checkpoint.

### 16.6. Batch rất lớn không có giới hạn byte

Payload dài có thể làm tràn bộ đệm hoặc vượt giới hạn request dù số bản ghi không nhiều. Giới hạn theo byte và thời gian.

### 16.7. Retry cả lô nhưng không khử trùng lệnh

Timeout không chứng minh mọi phần tử đều thất bại. Cần event ID, idempotency và cơ chế truy vấn trạng thái theo phần tử khi cần.

### 16.8. Tưởng batch đồng nhất đồng nghĩa memory layout tốt

Danh sách 1.000 con trỏ tới đối tượng rời rạc vẫn có thể truy cập ngẫu nhiên. Nếu hot path là quét số, xem xét SoA/chunk và đo chi phí chuyển đổi.

### 16.9. Chỉ đo throughput trung bình

Một partition nóng có thể chậm rất lâu dù throughput toàn hệ thống cao. Cần đo lag, p99 và fairness theo nhóm.

## 17. Quy trình chọn chiến lược phân phối

Khi triển khai một pipeline mới, hãy làm theo trình tự:

1. **Viết bất biến nghiệp vụ:** khóa, version, thứ tự và transaction.
2. **Xác định phân bố đầu vào:** tenant, thực thể, operation và kích thước payload.
3. **Chọn khóa phân nhóm an toàn nhất:** thường theo ranh giới ownership/ordering bắt buộc.
4. **Chọn đơn vị batch:** số phần tử, số byte và timeout.
5. **Chọn worker và tài nguyên đích:** dựa trên shard, loại phép tính và quota.
6. **Thiết kế chính sách lỗi:** partial/atomic, retry, idempotency và checkpoint.
7. **Xử lý hot partition:** fairness, phân vùng con hoặc phân bổ worker.
8. **Tối ưu layout:** AoS/SoA/chunk khi phép xử lý trên dữ liệu đồng nhất có lợi.
9. **Kiểm thử ngữ nghĩa:** thứ tự, dữ liệu trùng/mất, chuyển shard, lỗi giữa batch.
10. **Benchmark đầu-cuối:** đo cả gom nhóm, chuyển dữ liệu, thực thi, retry và độ trễ.

Không nên tối ưu chỉ một bước định tuyến trong khi chi phí lớn nhất nằm ở cơ sở dữ liệu hoặc mạng. Một phân phối tốt giúp đúng dữ liệu đến đúng xử lý, nhưng toàn bộ pipeline mới quyết định hiệu năng đầu-cuối.

## 18. Bài tập vận dụng

### Bài 1. Chọn khóa nhóm cho hệ thống học tập

Một nền tảng có nhiều tenant và cập nhật tiến độ của học viên. Các cập nhật của cùng học viên phải giữ thứ tự, nhưng học viên khác độc lập.

**Câu hỏi:** Chọn khóa nào để định tuyến? Có thể chia song song theo khóa nào?

**Gợi ý:** Dùng khóa kết hợp **(tenant_id, student_id)** cho miền thứ tự; nhiều student có thể chạy song song. Cần worker hoặc queue giữ thứ tự cùng khóa.

### Bài 2. Phát hiện lỗi nhóm theo loại thao tác

Các sự kiện đi vào theo thứ tự CREATE(E-1), UPDATE(E-1), DELETE(E-1). Một hệ thống gom toàn bộ UPDATE vào worker nhanh nhất, còn CREATE nằm trong hàng đợi chậm.

**Câu hỏi:** Điều gì có thể xảy ra và cách sửa?

**Gợi ý:** UPDATE chạy trước CREATE có thể lỗi hoặc tạo trạng thái sai. Giữ per-entity order, dùng sequence/version hoặc chặn các bước phụ thuộc.

### Bài 3. Batch theo count và byte

Batch tối đa 100 bản ghi và 256 KiB. Có 40 bản ghi, mỗi bản ghi chiếm 10 KiB khi serialize.

**Câu hỏi:** Nếu không tách bản ghi, tối thiểu cần bao nhiêu batch để chứa hết dữ liệu?

**Đáp án:** Tổng 400 KiB, mỗi batch chứa tối đa 25 bản ghi do giới hạn 256 KiB. Cần ít nhất **2 batch** (25 và 15). Còn phải trừ overhead framing nếu giới hạn áp dụng lên toàn bộ request.

### Bài 4. Tính mức lệch tải

Một hệ thống có bốn worker; tenant A tạo 90% sự kiện. Mỗi tenant được định tuyến độc quyền đến một worker.

**Câu hỏi:** Tại sao thêm worker chưa chắc giảm độ trễ cho A? Đề xuất cách chia an toàn.

**Gợi ý:** A là hot partition. Có thể chia theo entity trong tenant nếu các entity độc lập và giữ per-entity order.

### Bài 5. Phân biệt transaction và batch

Một batch gồm 100 thao tác ghi, server đã commit 60 thao tác trước khi gặp lỗi. API trả HTTP 500.

**Câu hỏi:** Có thể coi toàn batch đã rollback không? Cần thông tin gì?

**Gợi ý:** Không. Phải biết hợp đồng nguyên tử và kết quả từng phần tử; cần ID để đối soát, retry an toàn và transaction nếu bắt buộc all-or-nothing.

### Bài 6. Thay đổi số partition

Một hệ thống hash theo khóa với modulo 8. Sau khi nâng lên 9 partition, cùng entity có thể được gửi sang partition mới khi batch cũ vẫn đang xử lý.

**Câu hỏi:** Rủi ro và giải pháp?

**Gợi ý:** Thứ tự có thể đảo. Cần routing version, dừng/bàn giao khóa, checkpoint và tái cân bằng có kiểm soát.

### Bài 7. Giải thích batch đồng nhất và SoA

MovementSystem chỉ cần Position và Velocity trên một triệu entity. Hệ thống khác cập nhật Health.

**Câu hỏi:** Vì sao gom theo system hoặc component có thể hữu ích hơn gom chung mọi loại thao tác? Khi nào việc tách pha có thể sai?

**Gợi ý:** Batch đồng nhất có thể dùng mảng số liên tục và tránh đọc trường thừa, nhưng không được đổi thứ tự những phép xử lý có phụ thuộc chéo.

### Bài 8. Backpressure

Nguồn phát 30.000 sự kiện/giây, consumer xử lý 10.000 sự kiện/giây. Hàng đợi không giới hạn.

**Câu hỏi:** Backlog tăng bao nhiêu trong 60 giây? Nêu hai cách điều tiết.

**Đáp án:** Tăng **1.200.000 sự kiện** nếu tốc độ không đổi. Có thể giới hạn queue và làm chậm producer, hoặc dùng lưu trữ bền vững/tăng khả năng xử lý; không bỏ dữ liệu khi nghiệp vụ cấm.

### Bài 9. Thiết kế retry theo thứ tự

E-1 seq=7 bị lỗi tạm thời, còn seq=8 đã ở trong queue; E-2 có các sự kiện độc lập.

**Câu hỏi:** Có nên chặn mọi nhóm khi E-1 lỗi?

**Gợi ý:** Nếu chỉ yêu cầu thứ tự theo thực thể, chặn/đợi trong khóa E-1 và cho E-2 tiếp tục. Phải có idempotency, retry giới hạn và chính sách lỗi kéo dài.

### Bài 10. Chọn khóa nhóm tối giản

Một nhóm định tuyến theo (tenant, region, shard, operation, priority, schema_version). Phần lớn batch chỉ có một phần tử.

**Câu hỏi:** Bạn sẽ đo và thay đổi những gì?

**Gợi ý:** Đo số nhóm, kích thước batch, queue age và ràng buộc thực sự cần giữ. Hợp nhất các chiều không bắt buộc; chỉ tách khi cần quyền, thứ tự, schema hoặc tài nguyên riêng.

### Bài 11. Phân biệt toàn tập và nhóm từng chunk

Hệ thống tính doanh thu từng SKU từ hàng triệu dòng. Nó chia input thành các chunk, tính tổng mỗi chunk rồi hợp nhất theo SKU.

**Câu hỏi:** Đơn vị logic và đơn vị thực thi khác nhau thế nào?

**Gợi ý:** Tổng doanh thu là phép toàn tập theo SKU về ngữ nghĩa; thực thi dùng chunk/batch và phép reduce. Phải giữ đúng khóa SKU khi hợp nhất.

### Bài 12. Thiết kế kiểm thử bất biến

Hãy đề xuất bộ kiểm thử tối thiểu cho router phân phối lô theo (tenant_id, entity_id), đồng nhất operation và giữ thứ tự.

**Gợi ý:** Kiểm tra không trộn tenant/entity; mỗi event xuất hiện đúng một lần; thứ tự sequence theo khóa giữ nguyên; các batch không vượt item/byte limit; operation trong batch đồng nhất; event vượt limit bị báo lỗi; retry không tạo side effect trùng; routing version thay đổi không đảo thứ tự khi di chuyển khóa.

## Tổng kết

**Phân phối lô theo nhóm dữ liệu hoặc loại thao tác** là quyết định về cả **ngữ nghĩa dữ liệu** lẫn **chi phí thực thi**. Nhóm theo tenant, thực thể hoặc shard giúp xác định quyền sở hữu, miền thứ tự và nơi lưu trữ; nhóm theo loại thao tác có thể tận dụng kernel hoặc câu lệnh đồng nhất. Tuy nhiên, phân nhóm sai có thể đảo thứ tự, tạo transaction không nhất quán, làm nhóm nóng quá tải hoặc sinh quá nhiều batch nhỏ.

Trong **DATA_ORIENTED_PROGRAMMING**, hãy bắt đầu từ hợp đồng về ID, thứ tự, tính nguyên tử, quyền sửa và khả năng retry. Sau đó chọn khóa phân phối, giới hạn batch theo count/byte/time, điều tiết tải và tách dữ liệu nóng cho AoS/SoA, ECS hoặc SIMD khi phù hợp. **Tính đúng đắn là điều kiện tiên quyết; hiệu năng phải được xác nhận bằng phép đo đầu-cuối và phân bố tải thực tế.**
