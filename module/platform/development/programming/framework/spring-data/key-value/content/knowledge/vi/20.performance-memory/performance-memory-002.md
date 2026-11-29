# Chi phí lọc, đếm, sắp xếp và phân trang trên Map

Trong module **SPRING_DATA_KEY_VALUE**, dữ liệu được truy cập qua entity, keyspace, `KeyValueTemplate` và repository. Khi dùng Map-backed adapter, các entry được giữ trong bộ nhớ của tiến trình. Tra cứu trực tiếp theo ID thường tận dụng cấu trúc Map, nhưng lọc theo thuộc tính, đếm có điều kiện, sắp xếp và phân trang có thể phải duyệt hoặc tạo collection tạm trong heap.

Điểm cần đánh giá không chỉ là thời gian của một lời gọi. Một request đọc danh sách có thể đồng thời tiêu thụ CPU để lọc/sort, heap để giữ kết quả và metadata phân trang, cùng thời gian garbage collection khi collection tạm được giải phóng. Khi số entity tăng, chi phí này có thể trở thành giới hạn chính của Map adapter.

## 1. Mô hình dữ liệu và ký hiệu phân tích

Hãy hình dung một adapter Map lưu nhiều keyspace, mỗi keyspace chứa các cặp ID–entity:

```text
MapKeyValueAdapter
├── keyspace "customers"
│   ├── "c-001" -> Customer
│   ├── "c-002" -> Customer
│   └── ...
└── keyspace "orders"
    ├── "o-001" -> Order
    └── ...
```

Trong các phần dưới, dùng các ký hiệu:

- (n): số entity trong keyspace cần truy vấn.
- (m): số entity còn lại sau khi lọc, với (0 \le m \le n).
- (k): số điều kiện hoặc số thuộc tính tham gia so sánh.
- (p): kích thước một trang.
- (o): offset của trang, thường là `pageNumber × pageSize`.

Đây là mô hình phân tích chi phí phổ biến khi adapter thực hiện thao tác trên Map trong bộ nhớ. Độ phức tạp thực tế phụ thuộc implementation, kiểu dữ liệu, comparator, cách query engine xử lý và kích thước object. Adapter dùng index hoặc backend chuyên dụng có thể có chi phí khác.

## 2. Tra cứu theo ID khác với lọc theo thuộc tính

Map được thiết kế để tra cứu theo khóa. Với hash-based Map, thao tác `get`, `containsKey` hoặc cập nhật theo ID thường có chi phí trung bình gần (O(1)), nếu hàm hash phân bố tốt và không có quá nhiều va chạm.

Ví dụ:

```java
Optional<Customer> customer = customerRepository.findById("c-001");
boolean exists = customerRepository.existsById("c-001");
```

Hai thao tác này có thể truy cập trực tiếp entry theo ID trong keyspace của entity.

Truy vấn theo thuộc tính như `status = ACTIVE` lại khác:

```java
Iterable<Customer> activeCustomers =
        customerRepository.findByStatus("ACTIVE");
```

Nếu adapter không có secondary index cho `status`, nó phải kiểm tra các entity trong keyspace để tìm những bản ghi phù hợp. Với (n) entity, một lần lọc đơn giản thường có chi phí (O(n)). Tăng số điều kiện có thể tăng chi phí đánh giá trên mỗi entity, dù vẫn phải duyệt gần như toàn bộ tập dữ liệu.

Không nên coi mọi query method là một lần tra cứu Map trực tiếp. Chỉ các điều kiện dựa trên ID hoặc cấu trúc index thực sự có thể tránh quét toàn bộ keyspace.

## 3. Chi phí lọc theo thuộc tính

Với điều kiện equality như `findByStatus("ACTIVE")`, query engine cần xác định entity nào có thuộc tính `status` khớp giá trị. Nếu không có index, mỗi entity được kiểm tra một lần:

```text
n entity trong keyspace
        |
        v
  kiểm tra status
        |
        +---- khớp ----> thêm vào kết quả
        |
        +---- không khớp -> bỏ qua
```

Chi phí gần (O(n)), chưa tính chi phí truy cập property, chuyển đổi kiểu hoặc so sánh giá trị. Với (k) điều kiện kết hợp bằng AND/OR, một mô hình đơn giản là (O(n \times k)) trong trường hợp mỗi điều kiện có chi phí hằng số. Điều kiện có thể dừng sớm khi một nhánh AND đã sai, nhưng không nên dựa vào đó như một bảo đảm hiệu năng.

Ví dụ truy vấn bằng `KeyValueTemplate`:

```java
Criteria criteria = Criteria.where("status").is("ACTIVE")
        .and("region").is("north");
KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

Iterable<Customer> result =
        keyValueTemplate.find(query, Customer.class);
```

Nếu không có index, việc thêm `region` giúp thu hẹp kết quả nhưng không nhất thiết giảm số entity phải đọc và kiểm tra. Nó làm tăng công việc đánh giá trên mỗi entity.

### Độ chọn lọc của điều kiện

Độ chọn lọc cho biết điều kiện giữ lại bao nhiêu phần trăm dữ liệu. Nếu keyspace có 100.000 entity và điều kiện chỉ giữ lại 100 entity, (m = 100), nhưng adapter vẫn có thể phải kiểm tra đủ 100.000 entity để tìm ra chúng.

Do đó, kết quả nhỏ không đồng nghĩa truy vấn rẻ. Khi workload thường xuyên lọc theo một thuộc tính, cần cân nhắc index hoặc cấu trúc lưu trữ phù hợp với thuộc tính đó.

## 4. Chi phí đếm

Đếm toàn bộ entity trong một keyspace có thể rất rẻ nếu adapter gọi trực tiếp `size()` trên Map tương ứng. Với cấu trúc Map có lưu sẵn kích thước, thao tác này thường gần (O(1)):

```java
long totalCustomers = customerRepository.count();
```

Tuy nhiên, không phải mọi adapter đều có thể trả số lượng trực tiếp. Một adapter tự triển khai có thể phải đọc hoặc duyệt các entry để đếm, khiến chi phí tăng lên (O(n)). Vì vậy, cần phân biệt hợp đồng `count` với cách adapter hiện thực nó.

Đếm có điều kiện thường khác đếm toàn bộ. Ví dụ, đếm số khách hàng `ACTIVE` mà không có index phải duyệt các entity và đánh giá điều kiện, thường là (O(n)):

```java
Criteria criteria = Criteria.where("status").is("ACTIVE");
KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

long activeCount = keyValueTemplate.count(query, Customer.class);
```

Khi tạo `Page<T>`, framework có thể cần tổng số phần tử để điền `getTotalElements()` và `getTotalPages()`. Việc tính tổng có thể phát sinh một lượt đếm riêng ngoài việc lấy nội dung trang. Với query lọc không có index, đây có thể là một lượt quét khác.

Nếu số đếm được gọi thường xuyên và chấp nhận độ trễ cập nhật, có thể cân nhắc cache hoặc counter duy trì trước. Nhưng counter phải được cập nhật nhất quán khi insert, update làm thay đổi nhóm, delete và khi khôi phục dữ liệu. Một counter sai còn nguy hiểm hơn một phép đếm chậm.

## 5. Chi phí sắp xếp

Nếu backend không có cấu trúc dữ liệu đã sắp xếp hoặc index hỗ trợ thứ tự yêu cầu, adapter cần thu thập các phần tử phù hợp rồi sắp xếp trong bộ nhớ.

Với (m) phần tử sau lọc, sort tổng quát thường có chi phí khoảng (O(m \log m)). Bộ so sánh nhiều thuộc tính còn phải đánh giá các thuộc tính phụ khi các thuộc tính đứng trước bằng nhau.

```java
Sort sort = Sort.by(
        Sort.Order.asc("lastName"),
        Sort.Order.asc("firstName"),
        Sort.Order.asc("id")
);

Iterable<Customer> customers = customerRepository.findAll(sort);
```

Thêm ID làm tiêu chí cuối giúp thứ tự xác định hơn khi nhiều khách hàng có cùng tên. Tuy vậy, sort theo field không có index vẫn có thể yêu cầu duyệt và sắp xếp toàn bộ (n) entity.

### Chi phí bộ nhớ khi sort

Sort thường cần một vùng lưu tham chiếu hoặc bản sao collection để sắp xếp. Nếu có (m) kết quả, vùng phụ trợ thường tăng theo (O(m)), ngoài các entity đã được Map giữ trong heap. Nếu request đồng thời tạo nhiều kết quả sort lớn, tổng heap tạm có thể tăng nhanh.

### Comparator cũng có chi phí

So sánh chuỗi dài, chuẩn hóa chữ hoa/thường, chuyển đổi ngày giờ hoặc so sánh nested property có thể đắt hơn so sánh số nguyên. Nếu comparator thực hiện chuyển đổi hoặc tính toán lặp lại cho mỗi lần so sánh, tổng CPU có thể tăng đáng kể.

Nên chuẩn hóa dữ liệu khi ghi, chọn field có quy tắc so sánh rõ ràng và tránh comparator tùy chỉnh thực hiện I/O hoặc logic nặng.

## 6. Chi phí phân trang theo offset

`PageRequest` xác định số trang, kích thước trang và có thể mang `Sort`:

```java
Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Order.asc("createdAt"), Sort.Order.asc("id"))
);
```

Trang đầu có offset 0. Trang thứ 100 với kích thước 20 có offset 2.000. Với backend có index phù hợp, nó có thể bỏ qua một phần dữ liệu hiệu quả. Nhưng với Map adapter, nếu cần lọc và sort trong bộ nhớ, adapter có thể phải xử lý phần lớn hoặc toàn bộ keyspace trước khi lấy đoạn từ `offset` đến `offset + pageSize`.

Một mô hình chi phí điển hình cho filter + sort + offset pagination là:

1. Duyệt (n) entity để lọc: (O(n)).
2. Sắp xếp (m) kết quả: (O(m \log m)).
3. Lấy đoạn trang: (O(p)) để tạo nội dung trang sau khi đã có kết quả, hoặc thêm chi phí bỏ qua tùy cấu trúc collection.
4. Đếm tổng số phần tử nếu cần metadata Page: có thể thêm một lượt xử lý (O(n)) cho điều kiện lọc.

Vì vậy, tăng `pageNumber` không nhất thiết chỉ làm backend đọc thêm 20 entity. Trang sâu có thể vẫn cần xử lý toàn bộ dữ liệu và bỏ qua một đoạn lớn.

## 7. Tổng hợp độ phức tạp thường gặp

Bảng sau là mô hình tham khảo cho Map-backed storage khi không có secondary index và adapter phải xử lý query trong bộ nhớ:

| Thao tác | Chi phí thời gian thường gặp | Bộ nhớ phụ | Ghi chú |
|---|---:|---:|---|
| `findById` / `existsById` | Trung bình (O(1)) | (O(1)) | Hash lookup theo ID |
| `count()` toàn keyspace | (O(1)) nếu dùng Map size; có thể (O(n)) nếu duyệt | (O(1)) hoặc tùy implementation | Kiểm tra cách adapter triển khai |
| Lọc theo thuộc tính | (O(n)) | (O(m)) nếu materialize kết quả | Không có index thì phải xét từng entity |
| Đếm có điều kiện | (O(n)) | Có thể (O(1)) nếu chỉ tăng counter; tùy engine | Không cần giữ toàn bộ kết quả nếu chỉ đếm |
| Sort toàn bộ | (O(n \log n)) | Thường (O(n)) | Cần comparator và vùng sắp xếp |
| Filter rồi sort | (O(n + m \log m)) | Thường (O(m)) | (m) là số kết quả sau lọc |
| Filter + sort + page | Thường (O(n + m \log m)), có thể thêm count | Thường (O(m)) | Page không đảm bảo streaming |
| Đọc toàn bộ `findAll` | (O(n)) để duyệt | Tùy việc materialize kết quả | Không có giới hạn số phần tử mặc định |

Đây không phải cam kết độ phức tạp của interface `KeyValueAdapter`. Adapter khác có thể dùng index, cursor, query native hoặc remote server, dẫn đến đặc tính khác. Dùng bảng để nhận diện điểm có khả năng tốn kém, sau đó đo trên implementation thật.

## 8. Chi phí bộ nhớ của Map-backed storage

Map adapter giữ dữ liệu trong heap của JVM. Bộ nhớ không chỉ gồm payload của entity:

- Object entity và các object con.
- Entry/node của Map, hash và reference.
- Keyspace Map và khóa ID.
- Collection tạm tạo bởi filter, sort, pagination hoặc chuyển đổi DTO.
- Metadata và object phụ trợ do mapping/query engine tạo.
- Các bản sao hoặc payload serialization nếu adapter/backend tạo chúng.

Với (n) entity, bộ nhớ thường tăng gần tuyến tính theo số lượng và kích thước object. Nếu mỗi entity giữ collection lồng nhau hoặc chuỗi lớn, tổng heap có thể lớn hơn nhiều so với số lượng entry gợi ý.

Khi nhiều request đồng thời gọi query lớn, mỗi request có thể tạo collection tạm riêng. Ví dụ, 10 request cùng sort 100.000 entity có thể tạo nhiều vùng tham chiếu và gây áp lực GC dù dữ liệu gốc chỉ được lưu một lần trong Map.

Map adapter cũng không tự đặt TTL, giới hạn dung lượng hay eviction policy theo yêu cầu nghiệp vụ. Nếu dữ liệu tăng không giới hạn, heap có thể cạn và tiến trình gặp `OutOfMemoryError`.

## 9. Ví dụ kết hợp lọc, sort và pagination

Ví dụ sau tìm khách hàng đang hoạt động, sắp xếp theo thời gian tạo và ID, rồi lấy một trang:

```java
Criteria criteria = Criteria.where("status").is("ACTIVE");
KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

Sort sort = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 25, sort);
Page<Customer> page =
        keyValueTemplate.find(query, Customer.class, pageable);
```

Để đọc dữ liệu trang:

```java
List<Customer> content = page.getContent();
long total = page.getTotalElements();
boolean hasNext = page.hasNext();
```

Với Map adapter, hãy xem lời gọi này là một truy vấn có thể cần quét keyspace, lọc, sort và tính tổng. `Page` là cấu trúc kết quả có metadata; nó không chứng minh rằng backend chỉ tải đúng 25 object.

## 10. Tránh các mẫu sử dụng tốn kém

### Gọi findAll rồi lọc, sort và phân trang thủ công cho mỗi request

```java
List<Customer> page = StreamSupport
        .stream(customerRepository.findAll().spliterator(), false)
        .filter(customer -> "ACTIVE".equals(customer.getStatus()))
        .sorted(Comparator.comparing(Customer::getCreatedAt).reversed())
        .skip(2_000)
        .limit(25)
        .toList();
```

Đoạn mã trên dễ đọc nhưng có thể giữ toàn bộ kết quả trung gian trong bộ nhớ. `sorted()` phải tiêu thụ toàn bộ stream trước khi phát phần tử đầu tiên; `skip()` với offset lớn không làm giảm chi phí sort trước đó.

Nếu adapter/query API hỗ trợ điều kiện, sort và pageable, hãy để query được mô tả tập trung qua template/repository. Tuy nhiên, với Map adapter, việc chuyển các tham số đó vào API không tự biến thao tác thành index scan hoặc streaming.

### Lấy toàn bộ Page chỉ để đếm

Nếu chỉ cần số lượng, dùng API count phù hợp thay vì đọc toàn bộ entity và gọi `size()` trên một List vừa tạo. Với count có điều kiện, vẫn phải tính đến khả năng quét keyspace.

### Sắp xếp theo field không ổn định

Sort theo thuộc tính không duy nhất có thể khiến thứ tự các bản ghi bằng nhau thay đổi giữa các lần gọi. Khi phân trang, thêm ID hoặc khóa duy nhất làm tie-breaker.

## 11. Tối ưu bằng cách thu hẹp tập dữ liệu

Các biện pháp đơn giản thường hiệu quả nhất:

1. Tra cứu bằng ID khi use case đã biết ID thay vì đọc toàn bộ rồi tìm trong Java.
2. Dùng keyspace phản ánh nhóm dữ liệu có vòng đời và cách truy cập khác nhau.
3. Đặt giới hạn page size ở tầng API/service.
4. Tránh gọi `findAll` lặp lại trong mỗi request nếu dữ liệu lớn.
5. Chỉ yêu cầu sort khi giao diện hoặc nghiệp vụ thực sự cần.
6. Chỉ materialize sang `List` khi cần nhiều lần duyệt hoặc truy cập theo chỉ số.
7. Dọn dữ liệu tạm theo vòng đời và giới hạn số entry được phép lưu.

Không chia nhỏ keyspace tùy tiện. Việc phân vùng nên dựa trên truy vấn, vòng đời hoặc quyền truy cập thực tế; quá nhiều namespace có thể làm tăng độ phức tạp quản lý và migration.

## 12. Khi nào nên bổ sung secondary index?

Nếu một thuộc tính thường xuyên được dùng để lọc và số entity lớn, có thể duy trì index phụ trong adapter hoặc một lớp lưu trữ riêng. Ví dụ:

```text
customersByStatus
├── ACTIVE -> {c-001, c-007, c-010}
└── SUSPENDED -> {c-002, c-008}
```

Khi cập nhật `Customer`, ứng dụng phải cập nhật cả Map chính và index phụ:

1. Đọc trạng thái cũ.
2. Gỡ ID khỏi nhóm index cũ nếu thuộc tính được index thay đổi.
3. Ghi entity mới.
4. Thêm ID vào nhóm index mới.

Index giúp giảm phạm vi ứng viên khi query theo `status`, nhưng tạo thêm chi phí bộ nhớ và ghi. Nếu cập nhật Map chính thành công nhưng cập nhật index thất bại, index có thể sai. Cần cơ chế đồng bộ, sửa chữa hoặc rebuild index; với nhiều instance, cần backend hỗ trợ cập nhật nguyên tử hoặc một thiết kế nhất quán phù hợp.

Không nên tự tạo index phụ nếu workload chưa chứng minh cần thiết. Đo tần suất truy vấn, độ chọn lọc, số lần ghi và chi phí duy trì index trước khi chọn.

## 13. Tối ưu đếm thường xuyên

Nếu ứng dụng liên tục cần số lượng theo trạng thái, có thể duy trì counter theo nhóm thay vì quét mọi entity mỗi lần. Ví dụ, lưu số lượng khách hàng `ACTIVE`.

Counter chỉ đúng nếu mọi thay đổi ảnh hưởng đến nhóm đều được xử lý: insert, delete, chuyển trạng thái, import dữ liệu và rebuild sau sự cố. Cập nhật counter và entity cần cùng một cơ chế nguyên tử nếu yêu cầu chính xác tuyệt đối. Một `AtomicLong` trong JVM không đồng bộ giữa nhiều instance và mất giá trị khi restart.

Nếu chấp nhận số liệu gần đúng hoặc trễ một khoảng thời gian, có thể tính lại định kỳ và cache kết quả. Hãy ghi rõ mức độ trễ chấp nhận được để người dùng không hiểu nhầm số liệu là tức thời.

## 14. Phân trang sâu và keyset pagination

Offset pagination dễ dùng nhưng trang càng sâu có thể càng tốn công nếu adapter phải duyệt và bỏ qua nhiều kết quả. Keyset pagination thay vì gửi offset sẽ dùng giá trị của phần tử cuối trang trước làm mốc cho trang kế tiếp.

Ví dụ thứ tự theo `createdAt` và `id`:

```text
Trang trước kết thúc tại:
createdAt = 2026-11-28T10:00:00Z
id        = c-050

Trang kế tiếp chỉ lấy các bản ghi đứng sau cặp giá trị đó
theo đúng thứ tự đã chọn.
```

Keyset pagination có thể giảm chi phí bỏ qua nếu backend hỗ trợ điều kiện range và index theo các field sort. Tuy nhiên, API `Pageable`/`PageRequest` thông thường biểu diễn phân trang theo page/offset; không nên giả định Map adapter tự hỗ trợ cursor hoặc keyset. Có thể cần repository/query extension và cấu trúc index riêng.

## 15. Dữ liệu thay đổi trong khi phân trang

Nếu bản ghi được thêm, xóa hoặc thay đổi thuộc tính sort giữa hai request, trang tiếp theo có thể bị dịch chuyển. Một entity có thể xuất hiện lại hoặc bị bỏ qua khi dùng offset pagination trên dữ liệu thay đổi liên tục.

Các biện pháp giảm rủi ro:

- Dùng sort ổn định với tie-breaker duy nhất.
- Chỉ phân trang trên tập dữ liệu có ít thay đổi nếu use case cho phép.
- Dùng snapshot/version hoặc backend có cơ chế đọc nhất quán nếu cần báo cáo chính xác.
- Cân nhắc keyset pagination với index phù hợp cho luồng dữ liệu thay đổi thường xuyên.

`ConcurrentHashMap` giúp thao tác trên Map an toàn đồng thời ở mức cấu trúc; nó không biến việc duyệt toàn bộ keyspace thành snapshot nguyên tử.

## 16. Đo hiệu năng và theo dõi bộ nhớ

Không nên chọn ngưỡng tối ưu chỉ dựa vào số lượng entity. Hãy đo theo workload gần thực tế:

| Chỉ số | Ý nghĩa |
|---|---|
| Latency p50/p95/p99 | Thời gian truy vấn điển hình và các request chậm |
| CPU time | Chi phí lọc, so sánh và sắp xếp |
| Heap used / committed | Dung lượng heap đang dùng và đã cấp |
| Allocation rate | Tốc độ tạo object/collection tạm |
| GC pause và frequency | Áp lực thu gom rác do query lớn |
| Số entity/keyspace | Quy mô dữ liệu thực tế |
| Query rate và concurrency | Tần suất và số request chạy đồng thời |

Nên đo riêng các workload: tra cứu theo ID, lọc một thuộc tính, lọc nhiều điều kiện, count, sort, trang đầu và trang sâu. Sau đó tăng dần số entity và số request đồng thời để tìm điểm độ trễ hoặc heap tăng nhanh.

Với Map adapter, dữ liệu gốc vốn đã nằm trong heap. Khi đo, phân biệt heap nền của Map với allocation tạm do query. Nếu chỉ nhìn tổng heap sau một lần chạy, có thể khó nhận ra collection tạm đã được giải phóng hay còn bị giữ tham chiếu.

## 17. Khi nào Map không còn phù hợp?

Hãy cân nhắc backend khác khi có một hoặc nhiều dấu hiệu:

- Keyspace lớn đến mức quét để lọc/sort làm p95/p99 vượt ngân sách.
- Dữ liệu tăng liên tục và không có giới hạn heap an toàn.
- Nhiều request cùng sort hoặc phân trang tạo áp lực allocation/GC.
- Truy vấn theo thuộc tính cần index và lọc tại backend.
- Cần phân trang sâu hiệu quả, cursor hoặc streaming thực sự.
- Nhiều instance phải chia sẻ dữ liệu và cập nhật nhất quán.
- Dữ liệu phải tồn tại qua restart, backup và restore.

Backend có index không tự động giải quyết mọi vấn đề; cần chọn index theo workload, kiểm tra chi phí ghi và dung lượng. Nhưng với tập dữ liệu lớn, một kho có query engine, index và phân trang native thường phù hợp hơn việc quét Map trong heap cho mỗi request.

## 18. Checklist đánh giá chi phí truy vấn

| Câu hỏi | Điều cần xác định |
|---|---|
| Truy vấn theo ID hay thuộc tính? | ID lookup thường rẻ hơn scan theo field |
| Keyspace có bao nhiêu entity? | Ước lượng (n) và tốc độ tăng trưởng |
| Điều kiện có index không? | Nếu không, dự kiến phải duyệt nhiều hoặc toàn bộ keyspace |
| Count được triển khai thế nào? | Dùng Map size, counter hay phải scan |
| Sort có bao nhiêu kết quả? | Ước lượng (m \log m) và vùng nhớ phụ |
| Page size có giới hạn không? | Đặt ngưỡng an toàn ở API/service |
| Có trang sâu không? | Đánh giá offset và cân nhắc keyset/cursor |
| Page có cần total count không? | Tổng count có thể tạo thêm lượt scan |
| Nhiều query lớn chạy đồng thời không? | Đo allocation rate, heap và GC |
| Dữ liệu có cần bền vững hoặc chia sẻ nhiều instance? | Chọn backend phù hợp thay vì Map cục bộ |

Trên Map, tra cứu theo ID thường tận dụng được cấu trúc hash; lọc theo thuộc tính thường phải quét, sort có thể cần (O(m \log m)), còn phân trang không bảo đảm chỉ đọc đúng số phần tử của trang. `count()` toàn keyspace có thể rẻ nếu adapter lấy trực tiếp kích thước Map, trong khi count có điều kiện thường cần duyệt dữ liệu. Hãy tính cả heap tạm, số request đồng thời và chi phí metadata của `Page`, sau đó đo trên adapter thực tế trước khi quyết định tiếp tục dùng Map hay chuyển sang backend có index và pagination phù hợp.
