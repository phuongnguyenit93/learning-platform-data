# Giảm truy vấn lặp, giới hạn kết quả và tránh đọc toàn bộ không cần thiết

Hiệu năng của ứng dụng Spring Data KeyValue phụ thuộc vào số lần truy cập kho dữ liệu, số value phải xét cho mỗi truy vấn, lượng object được tạo trong JVM và thời gian các object đó còn được giữ trong heap. Với Map adapter, dữ liệu nằm trong bộ nhớ tiến trình nên việc đọc có thể nhanh, nhưng một keyspace lớn vẫn tiêu tốn heap và một truy vấn lọc/sắp xếp có thể phải xét nhiều entry.

Tối ưu hiệu năng bắt đầu từ việc chỉ đọc dữ liệu cần dùng. Tránh gọi repository trong vòng lặp, tránh tải toàn bộ keyspace rồi lọc ở service, dùng thao tác theo ID khi đã biết ID, giới hạn số kết quả và chọn `count`/`exists` khi không cần entity. Đồng thời, phải hiểu giới hạn của adapter: một trang kết quả nhỏ không nhất thiết có nghĩa backend chỉ đọc đúng số entry của trang đó.

## Nhìn chi phí theo đường đi của dữ liệu

Một truy vấn thường đi qua repository hoặc `KeyValueOperations`, `KeyValueTemplate`, query engine và adapter. Chi phí có thể phát sinh ở từng bước:

~~~mermaid
flowchart TD
    A["Service"] --> B["Repository / KeyValueOperations"]
    B --> C["KeyValueTemplate"]
    C --> D["QueryEngine"]
    D --> E["KeyValueAdapter"]
    E --> F["Keyspace / Map"]
    F --> G["Đọc và mapping value"]
    G --> H["Lọc, sort, giới hạn kết quả"]
    H --> I["Entity trả về Service"]
~~~

Các yếu tố chính:

| Yếu tố | Chi phí có thể phát sinh |
|---|---|
| Số lần gọi | Round trip, lookup, mapping và overhead gọi API lặp lại |
| Kích thước keyspace | Số entry phải duyệt khi query engine lọc trong bộ nhớ |
| Predicate | Số lần đánh giá điều kiện và chi phí đọc property |
| Sort | Số phép so sánh và bộ nhớ tạm để sắp xếp |
| Kết quả | Số entity và object graph được giữ cùng lúc |
| Mapping | Chuyển đổi value, tạo collection hoặc object lồng nhau |
| Vòng đời | Heap bị chiếm giữ lâu, tăng áp lực garbage collection |

Không có một tối ưu đơn lẻ phù hợp cho mọi adapter. Cần đo đường truy vấn thực tế, xác định phần chiếm nhiều thời gian hoặc heap nhất rồi mới thay đổi.

## Tránh truy vấn lặp trong vòng lặp

Một mẫu dễ gây nhiều lần truy cập là gọi `findById` cho từng ID:

~~~java
for (String id : productIds) {
    productRepository.findById(id).ifPresent(this::process);
}
~~~

Với `n` ID, đoạn mã gọi repository `n` lần. Mỗi lần gọi có thể lặp lại việc lấy metadata, định vị keyspace, truy cập adapter và mapping kết quả.

Nếu repository hỗ trợ `findAllById`, hãy truyền tập ID trong một lời gọi:

~~~java
Iterable<Product> products = productRepository.findAllById(productIds);

for (Product product : products) {
    process(product);
}
~~~

Đây là cách biểu đạt ý định lấy nhiều ID rõ ràng hơn và tránh vòng lặp gọi repository từ service. Tuy nhiên, API `findAllById` không bảo đảm mọi adapter thực hiện một native batch request hoặc trả kết quả theo đúng thứ tự của danh sách ID đầu vào. Nếu cần giữ thứ tự đầu vào, hãy lập chỉ mục kết quả theo ID rồi dựng lại danh sách theo thứ tự mong muốn.

Nếu danh sách ID rất lớn, chia thành các lô có kích thước giới hạn để tránh giữ một lượng lớn entity trong heap cùng lúc. Kích thước lô nên được đo bằng dữ liệu thực tế, không chọn tùy tiện theo một con số cố định.

## Dùng đúng thao tác cho đúng nhu cầu

Không phải lúc nào service cũng cần tải entity:

| Nhu cầu | API phù hợp | Lợi ích |
|---|---|---|
| Đã biết ID, cần một entity | `findById(id)` | Truy cập trực tiếp theo key |
| Cần nhiều entity đã biết ID | `findAllById(ids)` | Tránh gọi riêng từng ID trong vòng lặp |
| Chỉ cần biết có bản ghi hay không | `existsById(id)` hoặc `exists(query, type)` | Không cần chuyển toàn bộ kết quả thành danh sách |
| Cần số lượng | `count()` hoặc `count(query, type)` | Tránh tải entity về để tự đếm |
| Cần một tập con theo điều kiện | `find(query, type)` với giới hạn kết quả | Giới hạn số entity trả về |
| Cần cập nhật một entity | Đọc theo ID rồi ghi entity đó | Tránh quét toàn keyspace nếu đã biết key |

Ví dụ, nếu chỉ cần xác nhận một sản phẩm đang tồn tại:

~~~java
boolean exists = productRepository.existsById(productId);
~~~

Nếu cần đếm sản phẩm đang hoạt động:

~~~java
import java.util.function.Predicate;

import org.springframework.data.keyvalue.core.query.KeyValueQuery;

Predicate<Product> active = Product::isActive;
KeyValueQuery<Predicate<Product>> query = new KeyValueQuery<>(active);

long activeCount = operations.count(query, Product.class);
~~~

Với Map adapter và Predicate query engine, `count` hoặc `exists` có thể vẫn phải xét nhiều value trong keyspace. Các API này tránh việc tạo và giữ danh sách entity trong service, nhưng không đồng nghĩa backend có thể trả kết quả tức thì bằng index. Cần phân biệt giảm dữ liệu trả về với giảm số entry backend phải đọc.

## Không dùng findAll rồi lọc ở service

Mẫu sau thường tạo nhiều object và giữ toàn bộ kết quả trong bộ nhớ:

~~~java
List<Product> affordable = StreamSupport
        .stream(productRepository.findAll().spliterator(), false)
        .filter(product -> product.getPrice() != null)
        .filter(product -> product.getPrice().compareTo(limit) <= 0)
        .toList();
~~~

Nếu chỉ cần một nhóm sản phẩm, hãy đưa điều kiện vào query:

~~~java
import java.util.function.Predicate;

import org.springframework.data.keyvalue.core.query.KeyValueQuery;

Predicate<Product> criteria = product ->
        product.getPrice() != null
        && product.getPrice().compareTo(limit) <= 0;

KeyValueQuery<Predicate<Product>> query = new KeyValueQuery<>(criteria);
Iterable<Product> affordable =
        operations.find(query, Product.class);
~~~

Query engine có thể lọc ngay trong tầng truy vấn thay vì để service tải và giữ toàn bộ danh sách. Với Map adapter, điều đó không bảo đảm chỉ những entry phù hợp mới được đọc từ Map: query engine có thể vẫn duyệt value của keyspace để đánh giá Predicate. Lợi ích rõ nhất là giảm việc materialize toàn bộ kết quả trong service và tập trung logic lọc tại query layer.

Với backend hỗ trợ query native, cùng một `KeyValueQuery` có thể được adapter/query engine chuyển thành truy vấn phía server và tận dụng index. Khả năng này phụ thuộc implementation; không nên suy ra từ API chung rằng mọi backend có cùng cách thực thi.

## Giới hạn số kết quả bằng KeyValueQuery

`KeyValueQuery` mang criteria cùng thông tin offset và số hàng cần trả về. Ví dụ:

~~~java
import java.util.function.Predicate;

import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

Predicate<Product> active = Product::isActive;

KeyValueQuery<Predicate<Product>> query = new KeyValueQuery<>(active);
query.setSort(Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("id")
));
query.setOffset(0);
query.setRows(25);

Iterable<Product> firstPage = operations.find(query, Product.class);
~~~

Ở đây query yêu cầu tối đa 25 sản phẩm đang hoạt động, sắp xếp theo thời điểm tạo giảm dần và ID tăng dần. ID là tiêu chí phụ để phân biệt những sản phẩm có cùng thời điểm tạo.

Các thuộc tính offset và rows được đặt trên `KeyValueQuery`; hãy đối chiếu chữ ký của phiên bản Spring Data KeyValue mà ứng dụng đang dùng. Query engine cần áp dụng filter, sort rồi mới offset và giới hạn số hàng. Nếu giới hạn trước khi sort, trang kết quả sẽ không phản ánh thứ tự toàn bộ tập dữ liệu.

### Giới hạn kết quả không đồng nghĩa giới hạn công việc đọc

Với Map adapter, query engine có thể phải:

1. Lấy các value của keyspace.
2. Đánh giá Predicate trên các value.
3. Sắp xếp các value phù hợp nếu query có Sort.
4. Áp dụng offset và rows.
5. Trả về phần kết quả nằm trong trang.

Do đó, `rows = 25` giới hạn số entity được trả về, nhưng engine vẫn có thể xét hàng nghìn hoặc hàng triệu entry trước đó. Nếu có sort, chi phí sắp xếp cũng có thể phụ thuộc vào toàn bộ số phần tử phù hợp, không chỉ 25 phần tử cuối cùng.

Với backend có hỗ trợ giới hạn và sort native, adapter có thể đẩy offset/limit xuống backend để giảm lượng dữ liệu truyền về. Cần kiểm tra implementation hoặc đo truy vấn để biết giới hạn được thực hiện ở tầng nào.

## Chọn offset và page size hợp lý

Offset pagination phù hợp với tập dữ liệu vừa phải và yêu cầu giao diện đơn giản. Khi dữ liệu thay đổi giữa các lần gọi, bản ghi có thể dịch chuyển giữa các trang. Sort theo một thứ tự toàn phần, có ID làm tie-breaker, giúp kết quả nhất quán hơn khi tập dữ liệu không đổi:

~~~java
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("id")
);
~~~

Không chọn page size quá lớn chỉ để giảm số lần gọi. Một trang lớn làm tăng số object được giữ cùng lúc, chi phí serialization và thời gian xử lý phía client. Trang quá nhỏ lại làm tăng số lần gọi và overhead. Hãy đo thời gian phản hồi, heap và số request để chọn giới hạn hợp lý.

Với dữ liệu thay đổi liên tục hoặc offset sâu, cân nhắc cursor/keyset pagination nếu backend hỗ trợ. Cursor nên dựa trên các giá trị sort cuối cùng, ví dụ `(createdAt, id)`, thay vì chỉ dùng offset. Query engine tùy chỉnh cần triển khai điều kiện cursor và sort tương ứng; `KeyValueQuery` không tự tạo snapshot nhất quán qua nhiều request.

## Giảm chi phí sort và mapping

Sort theo nhiều thuộc tính hoặc property path lồng nhau có thể tốn chi phí đọc property và so sánh:

~~~java
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
        Sort.Order.asc("category.name"),
        Sort.Order.desc("price"),
        Sort.Order.asc("id")
);
~~~

Một số cách giảm chi phí:

- Chỉ sort khi giao diện hoặc nghiệp vụ cần thứ tự đó.
- Giữ số tiêu chí sort ở mức cần thiết.
- Dùng property đơn giản, ổn định nếu có thể.
- Thêm ID làm tie-breaker để không phải dựa vào thứ tự Map.
- Tránh chuyển đổi chuỗi hoặc tính toán đắt tiền lặp lại trong comparator.
- Nếu backend hỗ trợ sort native và index, cân nhắc đẩy sort xuống backend.

Nếu service chỉ cần vài trường để hiển thị, tránh giữ nhiều bản sao của entity graph lớn. Có thể chuyển đổi từng phần tử sang DTO trong lúc duyệt kết quả và giải phóng tham chiếu đến entity khi không còn dùng. Với Map adapter, entity vẫn được giữ trong Map; chuyển DTO chỉ giảm object bổ sung mà request giữ, không giải phóng dữ liệu gốc khỏi keyspace.

## Quản lý heap khi dùng Map adapter

Map adapter giữ dữ liệu trong bộ nhớ tiến trình. Heap không chỉ chứa object entity mà còn chứa:

- Map và cấu trúc entry nội bộ.
- Key, value và tham chiếu giữa chúng.
- Chuỗi, collection và object lồng nhau của domain.
- Kết quả truy vấn, danh sách tạm, DTO và dữ liệu serialize.
- Cache hoặc tham chiếu do service giữ lại.

Số lượng entry không đủ để ước lượng chính xác heap. Hai keyspace có cùng số entry nhưng object graph, chuỗi và collection khác nhau có thể chiếm bộ nhớ rất khác.

Các thực hành nên áp dụng:

1. Giới hạn kích thước dữ liệu mà ứng dụng nạp vào Map.
2. Tránh giữ đồng thời nhiều bản sao của cùng tập entity.
3. Xử lý theo lô khi dữ liệu đầu vào hoặc đầu ra lớn.
4. Xóa tham chiếu đến collection tạm sau khi xử lý xong; không giữ chúng trong singleton service nếu không cần.
5. Thiết kế vòng đời và cleanup rõ ràng cho dữ liệu tạm.
6. Theo dõi heap, allocation rate và garbage collection khi tải tăng.
7. Chuyển sang backend bền vững hoặc có giới hạn bộ nhớ khi dữ liệu không thể giữ an toàn trong heap.

Map adapter phù hợp với thử nghiệm, dữ liệu tạm hoặc ứng dụng có giới hạn dữ liệu rõ ràng. Dữ liệu trong Map không tự tồn tại qua lần khởi động lại và mỗi instance có Map riêng; không dùng nó như kho chia sẻ giữa nhiều instance nếu chưa có một cơ chế lưu trữ bên ngoài.

## Tránh cache làm dữ liệu cũ

Cache có thể giảm truy vấn lặp khi cùng một ID được đọc nhiều lần, nhưng cần quy tắc invalidation. Nếu service cache entity sau khi đọc, rồi một luồng khác cập nhật entity trong repository, cache có thể tiếp tục trả bản cũ.

Một số nguyên tắc:

- Chỉ cache dữ liệu có tần suất đọc cao và quy tắc thay đổi rõ.
- Chọn TTL hoặc invalidation theo sự kiện cập nhật/xóa.
- Không cache một bản entity mutable rồi cho nhiều request cùng sửa.
- Dùng key cache bao gồm đủ phạm vi, ví dụ domain type và ID nếu cache nhiều loại entity.
- Kiểm thử việc cập nhật, xóa và hết hạn cache.

Cache trong cùng JVM cũng không đồng bộ tự động giữa các instance. Nếu nhiều instance cùng phục vụ dữ liệu, cần cache phân tán hoặc chính sách invalidation phù hợp.

## Đo trước và sau khi tối ưu

Không nên chỉ dựa vào cảm giác rằng một API “nhanh hơn”. Ghi nhận baseline trước khi đổi cách truy vấn:

| Chỉ số | Điều cần quan sát |
|---|---|
| Số lần gọi repository/template | Có giảm số lần lookup lặp không |
| Thời gian trung bình và percentile cao | p50, p95, p99 có cải thiện không |
| Số entry được xét | Query engine có phải quét toàn keyspace không |
| Số entity trả về | Có giới hạn đúng page size không |
| Heap sau GC | Dữ liệu sống lâu có làm heap tăng liên tục không |
| Allocation rate | Query có tạo nhiều list, comparator hoặc DTO tạm không |
| GC pause | Tải tăng có gây pause dài không |
| Tỷ lệ cache hit/miss | Cache có giảm đọc mà vẫn giữ dữ liệu mới không |

Có thể dùng Java Flight Recorder, Java Mission Control, GC logs và profiler của môi trường triển khai để xem allocation, hot method và thời gian chờ. Khi đo, dùng cùng bộ dữ liệu, cùng số request và cùng cấu hình JVM để so sánh công bằng.

## Checklist rà soát một truy vấn chậm

1. Có gọi repository trong vòng lặp không? Có thể dùng `findAllById` hoặc xử lý theo lô không?
2. Có dùng `findAll()` trong khi chỉ cần một entity, một số ID hoặc một trang không?
3. Có thể dùng `exists` hoặc `count` thay vì tải toàn bộ entity không?
4. Predicate có xử lý null an toàn và tránh phép tính đắt tiền lặp lại không?
5. Query có sort không cần thiết hoặc quá nhiều tiêu chí không?
6. Offset/rows có được query engine và adapter áp dụng ở đúng tầng không?
7. Map keyspace có lớn hơn giới hạn heap mà ứng dụng có thể chịu không?
8. Service có giữ lại collection/entity sau khi xử lý xong không?
9. Cache có invalidation rõ và tránh dữ liệu cũ không?
10. Đã đo p95, heap và allocation trước/sau thay đổi chưa?

## Kết luận

Giảm truy vấn lặp bằng cách dùng thao tác theo ID hoặc truy vấn nhiều ID, tránh tải toàn bộ rồi lọc ở service, chọn `count`/`exists` khi không cần entity và giới hạn kết quả bằng query. Với Map adapter, cần nhớ rằng page size nhỏ không đảm bảo chỉ đọc một lượng entry nhỏ: Predicate và sort có thể vẫn duyệt nhiều value trong keyspace. Quản lý heap bằng cách xử lý theo lô, giảm collection tạm, đặt giới hạn dữ liệu và theo dõi GC. Khi dữ liệu vượt quá khả năng lưu trong bộ nhớ tiến trình, hãy chọn backend có truy vấn và vòng đời phù hợp thay vì tiếp tục tăng heap mà không đo.
