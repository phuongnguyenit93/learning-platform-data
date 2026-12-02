# Nhất quán khi duyệt Map, thực thi truy vấn và phân trang

Khi nhiều luồng cùng đọc và ghi một kho khóa–giá trị, một câu hỏi quan trọng xuất hiện: kết quả đọc có phản ánh cùng một trạng thái dữ liệu trong suốt thao tác hay không? Một cấu trúc Map có thể cho phép truy cập đồng thời an toàn ở mức collection, nhưng điều đó không tự bảo đảm một lần duyệt, truy vấn hoặc phân trang nhìn thấy một snapshot nhất quán.

Trong `SPRING_DATA_KEY_VALUE`, Repository và `KeyValueTemplate` điều phối truy vấn thông qua `KeyValueAdapter`. Với `MapKeyValueAdapter`, dữ liệu được giữ trong bộ nhớ của tiến trình. Khi ứng dụng duyệt keyspace, lọc value hoặc tạo `Page`, dữ liệu có thể thay đổi giữa các bước nếu luồng khác đang ghi. Cần phân biệt an toàn luồng, khả năng nhìn thấy thay đổi, tính nguyên tử và tính nhất quán snapshot; đây là những bảo đảm khác nhau.

## 1. Bốn khái niệm cần phân biệt

| Khái niệm | Câu hỏi | Điều nó không tự bảo đảm |
|---|---|---|
| Thread safety | Nhiều luồng truy cập cấu trúc dữ liệu có làm hỏng trạng thái nội bộ không? | Không bảo đảm một truy vấn thấy snapshot cố định |
| Visibility | Thay đổi từ luồng ghi có được luồng đọc nhìn thấy theo quy tắc bộ nhớ không? | Không bảo đảm nhiều lần đọc thuộc cùng một phiên bản dữ liệu |
| Atomicity | Một thao tác có được quan sát như một đơn vị hoàn chỉnh không? | Không tự mở rộng từ một key sang nhiều key hoặc toàn bộ query |
| Snapshot consistency | Toàn bộ thao tác đọc nhìn thấy một trạng thái dữ liệu tại một thời điểm logic không? | Không có nếu adapter/backend không cung cấp hoặc ứng dụng không phối hợp đọc/ghi |

Ví dụ, một Map hỗ trợ truy cập đồng thời có thể cho phép hai luồng `get` và `put` mà không làm hỏng cấu trúc collection. Tuy vậy, nếu một luồng đang duyệt 100 value trong khi luồng khác thêm hoặc xóa value, tập phần tử được duyệt có thể không tương ứng với một snapshot cố định gồm đúng 100 phần tử tại một thời điểm.

## 2. Duyệt Map trong khi có ghi đồng thời

Hành vi iterator phụ thuộc implementation của Map:

- Iterator của các collection như `HashMap` thường là *fail-fast* theo cơ chế phát hiện sửa đổi cấu trúc. Nếu phát hiện sửa đổi ngoài iterator, nó có thể ném `ConcurrentModificationException`. Cơ chế này chỉ nhằm phát hiện lỗi lập trình; không phải bảo đảm đồng bộ và cũng không phải bằng chứng rằng mọi sửa đổi đồng thời đều được phát hiện.
- Iterator của một số collection đồng thời, chẳng hạn `ConcurrentHashMap`, có tính *weakly consistent*: có thể phản ánh một phần thay đổi xảy ra trong lúc duyệt, không ném `ConcurrentModificationException` chỉ vì có cập nhật đồng thời, nhưng không đại diện cho snapshot bất biến tại một thời điểm duy nhất.
- Collection có cơ chế snapshot có thể giữ một trạng thái ổn định trong lúc duyệt, nhưng việc tạo snapshot cũng cần được đồng bộ hoặc được backend hỗ trợ để bản sao không được tạo từ một trạng thái đang thay đổi.

Không nên suy luận loại iterator chỉ từ việc ứng dụng đang dùng Spring Data KeyValue. Cần xem implementation adapter và collection nền của phiên bản thực tế. `KeyValueAdapter` là abstraction; hợp đồng chung không buộc mọi adapter dùng cùng một loại Map hoặc cùng một semantics iterator.

### Ví dụ về kết quả duyệt không phải snapshot

Giả sử keyspace `customers` ban đầu chứa `C-1`, `C-2`, `C-3`. Luồng A bắt đầu duyệt để đếm khách hàng. Trong khi đó, luồng B thêm `C-4` và xóa `C-1`.

Tùy collection nền và thời điểm iterator đi qua từng bucket/entry, luồng A có thể:

- Ném `ConcurrentModificationException` nếu collection có cơ chế fail-fast và phát hiện thay đổi.
- Nhìn thấy một phần cập nhật nếu iterator weakly consistent.
- Nhìn thấy snapshot cũ nếu adapter tạo bản sao trước khi duyệt.

Vì thế, không nên dùng một lần duyệt không có bảo đảm snapshot để đưa ra quyết định nghiệp vụ đòi hỏi tổng số chính xác tại một thời điểm, ví dụ quyết định cấp quota hoặc xác nhận toàn bộ bản ghi đã được xử lý.

## 3. Collection an toàn luồng không làm value trở thành bất biến

Ngay cả khi Map nền hỗ trợ truy cập đồng thời, value được lưu vẫn có thể là object mutable. Nếu ứng dụng lưu một entity rồi tiếp tục sửa trực tiếp object đó từ một luồng khác, các luồng đọc có thể quan sát trạng thái thuộc tính ở những thời điểm khác nhau.

Ví dụ khái niệm:

```java
Customer customer = new Customer("C-100", "Linh");
customerRepository.save(customer);

// Một luồng khác tiếp tục thay đổi object đang được tham chiếu.
customer.setName("Linh Nguyen");
```

Nếu adapter giữ trực tiếp tham chiếu object, việc sửa object sau khi lưu có thể làm thay đổi dữ liệu nhìn thấy qua Map mà không đi qua một thao tác Repository mới. Nếu adapter sao chép hoặc chuyển đổi value, hành vi sẽ khác. Không nên mặc định Map adapter luôn clone, serialize hoặc giữ nguyên tham chiếu nếu chưa kiểm tra implementation.

Các biện pháp giúp giảm rủi ro:

- Dùng entity/value object bất biến sau khi được lưu.
- Tạo bản sao khi cập nhật thay vì chia sẻ một object mutable giữa nhiều luồng.
- Không sửa object đang được nhiều luồng sử dụng.
- Thực hiện cập nhật qua một service/Repository facade có quy tắc đồng bộ rõ ràng.
- Dùng version hoặc compare-and-set nếu backend cung cấp cơ chế cập nhật có điều kiện.

`final` trên biến tham chiếu chỉ ngăn gán biến sang object khác; nó không làm object mà biến tham chiếu tới trở thành immutable.

## 4. Truy vấn trên keyspace đang thay đổi

Một query method như:

```java
List<Customer> findByStatus(CustomerStatus status);
```

có thể được phân tích thành điều kiện và thực thi trên các value trong keyspace. Nếu query engine phải duyệt dữ liệu trong khi luồng khác đang ghi, kết quả phụ thuộc cách adapter đọc collection và thời điểm đánh giá predicate.

Các tình huống có thể xảy ra:

- Bản ghi được thêm sau khi iterator đã đi qua vị trí tương ứng có thể không xuất hiện trong kết quả hiện tại.
- Bản ghi bị xóa trước khi được đọc có thể không xuất hiện.
- Thuộc tính của entity mutable thay đổi trong khi predicate đang được đánh giá có thể khiến kết quả phản ánh trạng thái không đồng nhất.
- Nếu query cần nhiều lượt duyệt hoặc nhiều bước xử lý, các lượt đó có thể nhìn thấy những trạng thái khác nhau.

Một query trả về danh sách không tự chứng minh danh sách được tính trên một snapshot. Tương tự, parser hiểu đúng `findByStatus` không nói lên semantics đồng thời của adapter.

### Query và count có thể không cùng thời điểm

Một số cách tạo `Page<T>` cần lấy nội dung trang và tổng số kết quả. Nếu adapter thực hiện truy vấn nội dung và đếm bằng hai thao tác riêng, một luồng khác có thể ghi dữ liệu giữa hai lần đó.

Ví dụ:

1. Query nội dung trang tìm thấy 20 khách hàng.
2. Một luồng khác thêm 3 khách hàng thỏa điều kiện.
3. Thao tác count trả tổng số 103.
4. `Page` có thể chứa nội dung được lấy trước khi thêm dữ liệu nhưng metadata tổng số được tính sau khi thêm dữ liệu.

Kết quả đó không nhất thiết là lỗi của `Page`; nó phản ánh việc nội dung và count không được đọc trong cùng một snapshot. Hành vi thực tế phụ thuộc cách query execution và adapter triển khai paging.

## 5. Phân trang offset có thể bị dịch chuyển khi dữ liệu thay đổi

`PageRequest` thường biểu diễn phân trang bằng page number và page size. Với page size là 3, trang 0 tương ứng offset 0, còn trang 1 tương ứng offset 3.

Giả sử danh sách đã sắp xếp ban đầu là:

```text
Trang 0: A, B, C
Trang 1: D, E, F
Trang 2: G, H, I
```

Client đọc trang 0. Trước khi client yêu cầu trang 1, một bản ghi `X` được thêm vào đầu danh sách:

```text
Sau khi thêm X:
Trang 0: X, A, B
Trang 1: C, D, E
Trang 2: F, G, H
```

Khi client yêu cầu trang 1 bằng offset 3, bản ghi `C` có thể xuất hiện lần nữa dù đã nằm ở cuối trang 0 của lần đọc trước. Đây là hiện tượng lặp do offset dịch chuyển.

Nếu một bản ghi ở trước offset bị xóa, phần tử ở đầu trang kế tiếp có thể dịch lên và bị bỏ qua khi client tiếp tục dùng offset cũ. Sort ổn định giúp thứ tự xác định khi các giá trị sort bằng nhau, nhưng không ngăn thay đổi vị trí do insert hoặc delete.

## 6. Vì sao cần sort có tiêu chí phân định?

Khi sắp xếp theo một thuộc tính không duy nhất, nhiều bản ghi có thể có cùng giá trị. Ví dụ, nhiều khách hàng có cùng `createdAt`. Nếu không có tiêu chí phụ, backend có thể trả các bản ghi bằng nhau theo thứ tự khác nhau giữa các lần truy vấn.

Nên thêm ID duy nhất làm tiêu chí cuối:

```java
Sort sort = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 20, sort);
```

Với dữ liệu không thay đổi, sort `createdAt DESC, id ASC` tạo thứ tự toàn phần nếu ID là duy nhất trong phạm vi truy vấn. Điều đó giúp giảm nguy cơ bản ghi nhảy giữa các trang chỉ vì thứ tự không xác định của các giá trị bằng nhau.

Tuy nhiên, tiêu chí phân định không tạo snapshot. Nếu một bản ghi mới được thêm với `createdAt` đứng trước các bản ghi đã đọc, offset vẫn có thể dịch chuyển. Nếu một bản ghi bị xóa hoặc thuộc tính sort được cập nhật, các trang tiếp theo vẫn có thể thay đổi.

## 7. Các mức bảo đảm khi đọc đồng thời

Có thể mô tả những mức bảo đảm thường gặp như sau:

| Mức bảo đảm | Hành vi | Phù hợp với |
|---|---|---|
| Không phối hợp đọc/ghi | Kết quả có thể phản ánh thay đổi ở những thời điểm khác nhau | Metrics gần đúng hoặc màn hình chấp nhận dữ liệu thay đổi |
| Thread-safe collection | Cấu trúc collection được bảo vệ theo semantics của implementation | Tránh hỏng cấu trúc khi nhiều luồng truy cập |
| Đồng bộ theo vùng dữ liệu | Các luồng đọc/ghi tuân theo cùng lock để tạo khoảng đọc ổn định | Tác vụ cần duyệt hoặc phân trang nhất quán trong một tiến trình |
| Snapshot/versioned read | Reader làm việc trên một phiên bản dữ liệu cố định | Báo cáo hoặc export cần tập dữ liệu nhất quán |
| Transactional snapshot của backend | Backend cung cấp isolation/snapshot trong transaction | Nghiệp vụ cần mức nhất quán do backend cam kết |

Không phải adapter nào cũng hỗ trợ tất cả các mức trên. Hãy chọn mức cần thiết theo nghiệp vụ, sau đó xác minh adapter/backend có cung cấp hay ứng dụng phải tự phối hợp.

## 8. Đồng bộ đọc/ghi bằng lock trong một tiến trình

Nếu tất cả thao tác đọc và ghi đều đi qua cùng một service facade trong một JVM, ứng dụng có thể dùng read/write lock để bảo vệ một chuỗi thao tác. Nhiều reader được chạy đồng thời; writer cần quyền độc quyền.

Ví dụ minh họa:

```java
import java.util.List;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;
import java.util.stream.Collectors;
import java.util.stream.StreamSupport;

public class CustomerStoreFacade {

    private final ReadWriteLock lock = new ReentrantReadWriteLock();
    private final CustomerRepository repository;

    public CustomerStoreFacade(CustomerRepository repository) {
        this.repository = repository;
    }

    public List<Customer> findAllConsistently() {
        lock.readLock().lock();
        try {
            return StreamSupport.stream(repository.findAll().spliterator(), false)
                    .collect(Collectors.toList());
        } finally {
            lock.readLock().unlock();
        }
    }

    public Customer save(Customer customer) {
        lock.writeLock().lock();
        try {
            return repository.save(customer);
        } finally {
            lock.writeLock().unlock();
        }
    }
}
```

Ví dụ chỉ có tác dụng nếu mọi đường ghi và mọi thao tác cần phối hợp đều sử dụng cùng instance `CustomerStoreFacade` và cùng lock. Nếu service khác gọi trực tiếp Repository, nếu có một template khác dùng cùng dữ liệu nhưng không lấy lock, hoặc nếu một tiến trình khác truy cập backend, lock này không bảo vệ được những thao tác đó.

Ngoài ra, ví dụ `findAllConsistently` chỉ giữ lock trong lúc lấy danh sách. Nếu các object trong danh sách còn mutable và được chia sẻ tham chiếu, việc sửa thuộc tính sau khi trả về vẫn có thể làm thay đổi trạng thái quan sát được. Muốn snapshot thực sự, cần sao chép value hoặc dùng immutable object trong vùng được khóa.

Lock trong JVM không phải distributed lock, không tồn tại qua restart và không đồng bộ các instance ứng dụng khác nhau.

## 9. Tạo snapshot để duyệt hoặc phân trang

Với tác vụ export hoặc báo cáo, một cách tiếp cận là tạo snapshot dữ liệu rồi thực hiện nhiều bước đọc trên snapshot đó. Snapshot có thể là bản sao bất biến của tập value hoặc một phiên bản dữ liệu được backend quản lý.

Ví dụ khái niệm trong một tiến trình:

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.StreamSupport;

List<CustomerSnapshot> snapshot;

lock.readLock().lock();
try {
    snapshot = StreamSupport.stream(repository.findAll().spliterator(), false)
            .map(CustomerSnapshot::from)
            .collect(Collectors.toList());
} finally {
    lock.readLock().unlock();
}

// Các trang export được tạo từ cùng snapshot.
```

`CustomerSnapshot` là DTO bất biến do ứng dụng định nghĩa. Việc sao chép các trường cần thiết giúp snapshot không phụ thuộc vào object mutable trong Map. Để snapshot phản ánh một trạng thái nhất quán, mọi writer phải sử dụng cùng lock trong lúc tạo bản sao.

Với dữ liệu lớn, sao chép toàn bộ keyspace có thể tốn bộ nhớ. Có thể cân nhắc snapshot/version ở backend, export theo batch từ một cursor ổn định hoặc ghi dữ liệu vào vùng staging rồi đọc theo phiên bản. Cách triển khai phụ thuộc năng lực adapter/backend.

## 10. Keyset/cursor pagination và dữ liệu thay đổi

Offset pagination cần bỏ qua số lượng phần tử bằng `pageNumber × pageSize`. Khi trang ở xa đầu danh sách, backend có thể phải duyệt hoặc bỏ qua nhiều phần tử. Dữ liệu mới/xóa trước offset cũng làm vị trí bị dịch chuyển.

Keyset pagination dùng giá trị của bản ghi cuối trang trước làm mốc tiếp tục. Ví dụ với thứ tự `createdAt DESC, id ASC`, trang tiếp theo chỉ lấy các bản ghi đứng sau cặp `(lastCreatedAt, lastId)` theo đúng quy tắc thứ tự đó.

Ưu điểm:

- Không cần tăng offset theo số trang.
- Ít bị ảnh hưởng bởi việc thêm bản ghi ở đầu danh sách.
- Có thể hiệu quả hơn trên backend có index phù hợp với các trường cursor.

Giới hạn:

- Cần một thứ tự ổn định và điều kiện tiếp tục tương ứng.
- Nếu trường cursor bị cập nhật trong lúc duyệt, bản ghi vẫn có thể bị lặp hoặc bỏ qua.
- Không tự tạo snapshot; bản ghi mới được thêm sau vị trí cursor vẫn có thể xuất hiện ở trang sau.
- Cần adapter/query engine hỗ trợ điều kiện keyset; `PageRequest` không tự chuyển thành cursor pagination.

Nếu cần export nhất quán tại một thời điểm, keyset nên được kết hợp với snapshot/version hoặc điều kiện giới hạn dữ liệu theo một mốc đã xác định, nếu backend hỗ trợ.

## 11. Giới hạn riêng của MapKeyValueAdapter

`MapKeyValueAdapter` hữu ích để học, thử nghiệm và lưu dữ liệu tạm thời trong bộ nhớ. Khi đánh giá truy cập đồng thời, cần nhớ:

- Dữ liệu thuộc bộ nhớ của adapter trong một tiến trình; nhiều instance ứng dụng không tự chia sẻ cùng Map.
- Không mặc định collection nền là `HashMap`, `ConcurrentHashMap` hay một loại cụ thể nếu chưa kiểm tra phiên bản implementation.
- Không suy ra snapshot isolation từ việc adapter có thể xử lý nhiều lời gọi đồng thời.
- Không mặc định một query, count và page content được thực thi trong cùng một snapshot.
- Không coi thao tác `saveAll` hoặc một lời gọi `execute` là transaction nhiều key.
- Việc tiến trình dừng làm mất trạng thái Map nếu không có cơ chế lưu bền riêng.

Nếu yêu cầu ứng dụng cần nhiều instance cùng đọc/ghi, transaction snapshot, khóa phân tán hoặc dữ liệu bền vững, cần chọn backend có các bảo đảm đó và dùng adapter tương ứng. Một Map trong JVM không thể cung cấp thay thế đầy đủ cho cơ chế đồng bộ giữa nhiều tiến trình.

## 12. Thiết kế theo nhu cầu nhất quán

| Nhu cầu | Chiến lược có thể cân nhắc | Điều kiện cần xác minh |
|---|---|---|
| Màn hình danh sách chấp nhận dữ liệu thay đổi | Query và phân trang thông thường, sort ổn định | Adapter hỗ trợ sort/page; client chấp nhận dữ liệu dịch chuyển |
| Đếm gần đúng để hiển thị metrics | Đếm định kỳ hoặc cache count | Độ trễ dữ liệu chấp nhận được |
| Duyệt keyspace không bỏ sót trong một tác vụ ngắn | Lock chung hoặc snapshot trước khi duyệt | Tất cả writer cùng tuân theo lock; snapshot không chia sẻ value mutable |
| Export nhiều trang từ cùng một trạng thái | Snapshot/version hoặc transaction snapshot | Backend hỗ trợ snapshot hoặc ứng dụng có thể giữ bản sao |
| Nhiều instance cùng cập nhật | Backend hỗ trợ atomic update, version hoặc distributed coordination | Adapter phơi bày đúng cơ chế và kiểm thử trên môi trường nhiều instance |
| Tập dữ liệu lớn, truy vấn liên tục | Index, cursor/keyset hoặc backend chuyên dụng | Query plan, index và semantics của adapter phù hợp |

Không cần snapshot cho mọi màn hình. Một danh sách quản trị có thể chấp nhận thay đổi giữa các trang; một báo cáo đối soát tài chính có thể cần một phiên bản dữ liệu cố định. Hãy xác định yêu cầu nghiệp vụ trước khi chọn cơ chế đồng bộ.

## 13. Kiểm thử truy cập đồng thời và tính nhất quán

Test tuần tự không đủ để phát hiện mọi lỗi do race condition. Nên tạo các kịch bản nhiều luồng có thể lặp lại:

1. Một nhóm writer thêm/xóa value trong khi reader duyệt keyspace.
2. Một nhóm writer cập nhật trạng thái entity trong khi query lọc theo trạng thái.
3. Reader lấy nội dung `Page` trong khi writer thêm hoặc xóa bản ghi phù hợp.
4. Count và page content được tính khi có ghi xen giữa; xác định metadata có thể lệch trong mức nào.
5. Sort nhiều trường có ID làm tie-breaker; xác nhận thứ tự khi dữ liệu không đổi.
6. Hai writer cùng cập nhật một key; xác minh có mất cập nhật hay không.
7. Nếu dùng lock facade, thử đường truy cập trực tiếp Repository để xác nhận mọi writer thực sự đi qua lock.
8. Nếu dùng nhiều instance, chạy test với nhiều tiến trình trên cùng backend thay vì chỉ nhiều thread trong một JVM.

Khi test, không chỉ kiểm tra exception. Cần xác minh invariant nghiệp vụ, ví dụ số lượng không vượt quota, mỗi ID chỉ có một value trong keyspace, một export snapshot không chứa bản ghi lặp và không bỏ sót bản ghi thuộc phiên bản được chốt.

## 14. Ghi nhớ

- Thread-safe collection không đồng nghĩa với snapshot-consistent iteration, query hoặc pagination.
- Iterator fail-fast chỉ phát hiện một số sửa đổi theo cơ chế best-effort; iterator weakly consistent có thể phản ánh thay đổi trong lúc duyệt mà không đại diện snapshot.
- Map có thể giữ object mutable; cập nhật thuộc tính ngoài luồng Repository vẫn có thể ảnh hưởng dữ liệu được chia sẻ.
- Query content và count có thể được thực hiện ở những thời điểm khác nhau, khiến metadata `Page` không cùng một snapshot với nội dung.
- Offset pagination có thể lặp hoặc bỏ sót phần tử khi insert/delete xảy ra trước offset giữa các request.
- Sort có ID làm tie-breaker tạo thứ tự xác định cho tập dữ liệu ổn định, nhưng không ngăn dịch chuyển do dữ liệu thay đổi.
- Lock trong JVM chỉ có tác dụng khi mọi reader/writer cùng tuân theo cùng lock; nó không phối hợp nhiều instance.
- Snapshot/version, transaction isolation hoặc keyset pagination cần được chọn theo semantics mà backend/adapter thực sự hỗ trợ.
- `MapKeyValueAdapter` là lưu trữ trong bộ nhớ của tiến trình; không suy rộng khả năng đồng thời của collection thành durability, transaction hoặc distributed consistency.

