# Điều kiện tranh chấp khi kiểm tra tồn tại rồi chèn dữ liệu

Trong `SPRING_DATA_KEY_VALUE`, ta làm việc với entity, keyspace, `KeyValueTemplate` và repository; đồng thời thực hành lưu trữ trong Map, truy vấn, mở rộng adapter và quản lý vòng đời dữ liệu trong bộ nhớ với các giới hạn về độ bền. Một lỗi đồng thời phổ biến là kiểm tra ID chưa tồn tại rồi mới lưu entity. Hai request có thể cùng kiểm tra một ID trước khi request nào kịp ghi dữ liệu. Cả hai đều thấy “chưa tồn tại”, sau đó cùng thực hiện `save`. Đây là race condition kiểu **check-then-act** (kiểm tra rồi hành động).

Với `SPRING_DATA_KEY_VALUE`, entity được nhận diện trong keyspace bằng ID và được thao tác qua repository hoặc `KeyValueTemplate`. Việc dùng `existsById` trước `save` không tự tạo ra một thao tác nguyên tử. Muốn bảo đảm một ID chỉ được tạo một lần, ứng dụng cần một cơ chế ghi có điều kiện ở tầng store hoặc một cơ chế đồng bộ có phạm vi phù hợp.

## 1. Mẫu check-then-act có race condition

Một service thường được viết như sau:

```java
@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product create(Product product) {
        if (repository.existsById(product.getId())) {
            throw new DuplicateProductIdException(product.getId());
        }

        return repository.save(product);
    }
}
```

Code dễ đọc nhưng hai lời gọi `existsById` và `save` là hai thao tác riêng. Không có bảo đảm rằng trạng thái store sẽ giữ nguyên giữa thời điểm kiểm tra và thời điểm ghi.

Giả sử hai request A và B cùng tạo sản phẩm có ID `p-100`:

| Thời điểm | Request A | Request B |
|---|---|---|
| T1 | `existsById("p-100")` → `false` | |
| T2 | | `existsById("p-100")` → `false` |
| T3 | `save(productA)` | |
| T4 | | `save(productB)` |
| T5 | Cả hai đã vượt qua kiểm tra | Cả hai đã vượt qua kiểm tra |

Kết quả phụ thuộc semantics của adapter. Với kiểu lưu theo khóa có hành vi ghi đè, lần ghi sau có thể thay thế giá trị của lần ghi trước. Với adapter có kiểm tra xung đột, một thao tác có thể thất bại. Điều quan trọng là đoạn code không bảo đảm chỉ một request tạo thành công.

## 2. Vì sao existsById rồi save không nguyên tử?

Một thao tác nguyên tử là thao tác được store thực hiện như một đơn vị không bị request khác chen vào giữa các bước liên quan. Trong ví dụ trên:

1. `existsById` đọc trạng thái hiện tại của keyspace.
2. Service nhận một kết quả boolean.
3. Một request khác có thể thay đổi keyspace.
4. `save` được gọi dựa trên kết quả đã đọc trước đó.

Giá trị `false` chỉ cho biết ID chưa tồn tại tại thời điểm kiểm tra. Nó không đặt chỗ cho ID và cũng không khóa key đó. Một request khác có thể chèn cùng ID ngay sau lần kiểm tra.

`findById` rồi `save` có cùng vấn đề. Đổi API đọc không biến chuỗi đọc và ghi thành một thao tác nguyên tử.

Ngoài ra, `CrudRepository.save(entity)` được dùng cho cả entity mới và entity đã tồn tại theo cơ chế nhận diện trạng thái của Spring Data. Vì vậy, `save` không phải hợp đồng create-only và không nên được dùng như một bảo đảm rằng ID trùng sẽ luôn bị từ chối.

## 3. Phương án ưu tiên: ghi có điều kiện tại tầng store

Nếu yêu cầu nghiệp vụ là “chỉ tạo khi ID chưa tồn tại”, giải pháp vững chắc nhất là dùng thao tác nguyên tử do store cung cấp, ví dụ:

- Insert có ràng buộc unique trên ID.
- Conditional put / insert-if-absent.
- Compare-and-set hoặc primitive tương đương của hệ thống lưu trữ.
- Một thao tác adapter chuyên biệt thực hiện kiểm tra và ghi trong cùng vùng đồng bộ.

Khi hai request cùng tạo một ID, store chỉ cho một thao tác thành công. Request còn lại nhận kết quả xung đột và service có thể chuyển thành lỗi `409 Conflict` hoặc lỗi nghiệp vụ tương ứng.

Spring Data KeyValue cung cấp abstraction chung cho repository và `KeyValueTemplate`, nhưng không nên giả định mọi `KeyValueAdapter` đều có cùng một API insert-if-absent hoặc cùng semantics khi khóa trùng. Kiểm tra hợp đồng của adapter cụ thể. Nếu abstraction đang dùng không phơi bày thao tác có điều kiện, có thể cần mở rộng adapter hoặc gọi một API chuyên biệt của store.

### Ví dụ primitive nguyên tử của ConcurrentMap

Với một keyspace được ứng dụng trực tiếp quản lý bằng `ConcurrentMap`, Java cung cấp `putIfAbsent`:

```java
ConcurrentMap<String, Product> products = new ConcurrentHashMap<>();

public Product createIfAbsent(Product product) {
    Product existing = products.putIfAbsent(product.getId(), product);

    if (existing != null) {
        throw new DuplicateProductIdException(product.getId());
    }

    return product;
}
```

`putIfAbsent` thực hiện kiểm tra và chèn theo khóa như một thao tác nguyên tử trên `ConcurrentMap`. Nếu key đã có giá trị, phương thức trả về giá trị hiện tại và không thay thế nó. ID phải khác `null`, phù hợp với yêu cầu của `ConcurrentHashMap`.

Đây là ví dụ ở mức cấu trúc Map cho một keyspace. Nếu ứng dụng dùng `MapKeyValueAdapter`, cần bảo đảm primitive này được thực hiện trên đúng Map nền và cùng keyspace mà adapter sử dụng. Việc ghi vào một `ConcurrentMap` riêng trong khi repository dùng một Map khác không bảo vệ dữ liệu của repository. Cũng không nên giả định `repository.save` tự động gọi `putIfAbsent`.

## 4. Đồng bộ hóa trong một tiến trình

Nếu adapter không có thao tác ghi có điều kiện, có thể bảo vệ toàn bộ đoạn kiểm tra và ghi bằng cùng một lock trong một JVM:

```java
@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public synchronized Product create(Product product) {
        if (repository.existsById(product.getId())) {
            throw new DuplicateProductIdException(product.getId());
        }

        return repository.save(product);
    }
}
```

Với service singleton trong một ApplicationContext, `synchronized` trên instance method khiến các lời gọi `create` đi qua cùng instance được thực hiện lần lượt. Request thứ hai chỉ kiểm tra sau khi request thứ nhất đã hoàn tất đoạn ghi.

Giải pháp này có giới hạn:

- Chỉ đồng bộ các lời gọi dùng cùng object service/lock.
- Không bảo vệ nếu một phần code khác ghi trực tiếp qua repository hoặc template mà không dùng lock.
- Không phối hợp giữa hai JVM, hai pod hoặc hai instance ứng dụng.
- Khóa toàn method khiến các thao tác tạo những ID khác nhau cũng phải chờ nhau.
- Nếu ứng dụng có nhiều ApplicationContext, mỗi context có thể có lock riêng.

Do đó, synchronized phù hợp với ví dụ chạy trong một tiến trình hoặc ứng dụng nhỏ có một điểm ghi được kiểm soát. Nó không thay thế ràng buộc duy nhất hoặc thao tác nguyên tử tại store khi hệ thống có nhiều writer.

Nếu dùng lock theo ID để tăng song song, mọi writer vẫn phải dùng chung quy tắc lock và quản lý vòng đời lock cẩn thận. Một map lock không được dọn có thể tăng bộ nhớ theo số ID; lock cục bộ cũng không giải quyết được ghi từ instance khác.

## 5. Transaction có tự giải quyết được race condition không?

Không thể mặc định rằng thêm `@Transactional` sẽ làm chuỗi `existsById` rồi `save` an toàn. Kết quả phụ thuộc:

- Adapter có hỗ trợ transaction hay không.
- Transaction manager nào đang được cấu hình.
- Isolation level thực tế.
- Store có ràng buộc unique hoặc conditional write hay không.
- Cách adapter thực hiện thao tác đọc và ghi.

Ngay cả khi hai lệnh nằm trong cùng một transaction, isolation level thông thường có thể vẫn cho phép hai transaction cùng đọc “không tồn tại” trước khi cả hai ghi. Một ràng buộc unique tại store hoặc thao tác conditional atomic vẫn là hàng rào quan trọng để bảo vệ tính duy nhất.

Map adapter trong bộ nhớ không nên được xem là một cơ sở dữ liệu giao dịch chỉ vì code được đặt trong method có `@Transactional`. Hãy xác minh transaction support của adapter cụ thể trước khi dựa vào rollback, isolation hoặc atomicity.

## 6. @Version giải quyết loại tranh chấp nào?

`@Version` thường được dùng cho optimistic locking khi nhiều request cùng cập nhật một entity đã tồn tại. Ví dụ, hai request cùng đọc version `3`; request A cập nhật thành công và version tăng lên `4`; request B cố ghi với version cũ có thể bị từ chối nếu adapter hỗ trợ kiểm tra version.

Điều này giúp phát hiện lost update khi sửa một entity hiện có. Tuy nhiên, `@Version` không tự bảo đảm hai request tạo mới cùng một ID chỉ có một request thành công. Đây là hai vấn đề khác nhau:

| Tình huống | Cơ chế cần xem xét |
|---|---|
| Hai request cùng tạo một ID | Unique constraint hoặc insert-if-absent nguyên tử |
| Hai request cùng cập nhật một entity | Optimistic locking bằng `@Version` nếu adapter hỗ trợ, hoặc lock/atomic update |
| Hai request cùng tăng một bộ đếm | Atomic increment/update tại store hoặc cơ chế đồng bộ thích hợp |

Không thêm `@Version` rồi cho rằng race condition check-then-insert đã được giải quyết. Kiểm tra khả năng versioning của adapter và dùng cơ chế bảo vệ đúng với thao tác tạo mới.

## 7. Thiết kế phản hồi khi ID đã được tạo

Khi thao tác ghi có điều kiện phát hiện ID đã tồn tại, service cần xác định hợp đồng nghiệp vụ:

- **Create-only:** từ chối tạo trùng và trả lỗi xung đột.
- **Idempotent create:** nếu request lặp lại cùng một request key, trả về kết quả của lần tạo trước nếu nội dung tương đương.
- **Upsert:** nếu ID tồn tại thì cập nhật, nếu chưa có thì tạo; hành vi này phải được mô tả rõ và có semantics nguyên tử phù hợp nếu có cạnh tranh.

Không nên trộn ba hành vi này trong một phương thức `create`. Đặc biệt, dùng `save` để thực hiện upsert có thể phù hợp với một số nghiệp vụ, nhưng không đáp ứng yêu cầu create-only nếu không có kiểm tra xung đột tại store.

Ví dụ exception nghiệp vụ:

```java
public class DuplicateProductIdException extends RuntimeException {

    public DuplicateProductIdException(String id) {
        super("ID sản phẩm đã tồn tại: " + id);
    }
}
```

Ở tầng HTTP, lỗi ID trùng thường có thể ánh xạ thành `409 Conflict`. Không trả về `409` chỉ vì một lần kiểm tra `existsById` trước đó cho kết quả `true` nếu API có semantics khác; hãy ánh xạ theo kết quả cuối cùng của thao tác create có điều kiện.

## 8. Idempotency khi client gửi lại request

Một request có thể được server xử lý thành công nhưng response bị mất trên đường truyền. Client gửi lại request và service lại cố tạo cùng entity. Nếu mỗi lần retry sinh ID mới, hệ thống có thể tạo nhiều bản ghi cho cùng một ý định nghiệp vụ.

Để xử lý, có thể dùng idempotency key ổn định do client gửi hoặc do hệ thống cấp trước lần thử đầu tiên. Store cần lưu quan hệ giữa idempotency key và kết quả xử lý theo cách nguyên tử. Khi nhận lại cùng key:

1. Nếu request đã hoàn tất, trả lại kết quả đã ghi nhận.
2. Nếu request đang xử lý, áp dụng chính sách chờ hoặc phản hồi đang xử lý.
3. Nếu key đã được dùng với payload khác, từ chối theo hợp đồng API.

Idempotency key giải quyết việc lặp lại cùng một yêu cầu; unique ID của entity giải quyết việc hai yêu cầu khác nhau cố tạo cùng một entity. Hai cơ chế có thể được dùng đồng thời.

## 9. Kiểm thử race condition

Một kiểm thử tuần tự thường không phát hiện được lỗi check-then-act. Cần tạo ít nhất hai luồng cùng chạy thao tác tạo với một ID và kiểm tra kết quả cuối cùng.

Các điều kiện cần xác minh:

- Hai luồng cùng vượt qua bước kiểm tra tồn tại trong cách triển khai lỗi.
- Cách sửa chỉ cho phép một thao tác create thành công.
- Dữ liệu cuối cùng không bị ghi đè âm thầm bởi request thua cuộc.
- Request thua cuộc nhận kết quả xung đột có thể dự đoán.
- Nếu chạy nhiều instance, kiểm thử phải dùng store dùng chung thay vì chỉ tạo hai thread trong cùng JVM.

Với `ConcurrentMap.putIfAbsent`, có thể kiểm tra rằng chỉ một trong hai luồng nhận kết quả `null` từ thao tác chèn và Map chỉ giữ một giá trị cho key đó. Với store bên ngoài, kiểm thử phải chạy trên đúng adapter và cấu hình concurrency được dùng trong triển khai.

## 10. Quy trình chọn cơ chế bảo vệ

Khi thiết kế thao tác tạo entity theo ID, hãy đi theo trình tự:

1. Xác định nghiệp vụ là create-only, upsert hay idempotent create.
2. Xác định mọi writer có dùng cùng repository/template và cùng keyspace hay không.
3. Kiểm tra adapter có unique constraint hoặc thao tác insert-if-absent nguyên tử không.
4. Nếu có, dùng thao tác đó và chuyển xung đột thành lỗi nghiệp vụ phù hợp.
5. Nếu chỉ có một JVM và một điểm ghi được kiểm soát, có thể dùng lock bao quanh cả kiểm tra và ghi như giải pháp giới hạn phạm vi.
6. Nếu có nhiều instance, không dựa vào `synchronized`; dùng cơ chế đồng bộ ở store dùng chung.
7. Dùng `@Version` cho tranh chấp cập nhật nếu adapter hỗ trợ; không dùng nó thay cho unique create.
8. Xác định idempotency key nếu client hoặc hệ thống trung gian có thể gửi lại cùng request.
9. Kiểm thử đồng thời trên adapter thực tế và xác minh dữ liệu cuối cùng, không chỉ kiểm tra response của một request.

`existsById` hữu ích khi cần kiểm tra trạng thái hiện tại, nhưng nó không đặt chỗ cho một ID. Khi yêu cầu nghiệp vụ là “chỉ một request được tạo”, điều kiện đó phải được bảo vệ bằng thao tác nguyên tử tại store hoặc cơ chế đồng bộ bao phủ tất cả writer trong đúng phạm vi triển khai.
