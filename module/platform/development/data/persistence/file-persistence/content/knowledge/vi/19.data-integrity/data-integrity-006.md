# Kiểm tra khóa trùng và tham chiếu giữa các đối tượng

Khi lưu dữ liệu bằng nhiều tệp, ứng dụng phải tự chịu trách nhiệm cho những ràng buộc mà cơ sở dữ liệu quan hệ thường kiểm tra giúp: khóa chính không được trùng và tham chiếu giữa các đối tượng phải trỏ tới đối tượng tồn tại. Một file có thể hợp lệ về cú pháp, checksum đúng và đọc được, nhưng toàn bộ kho dữ liệu vẫn sai nếu hai record cùng chiếm một khóa hoặc một record tham chiếu tới ID không tồn tại.

Kiểm tra khi ghi giúp từ chối lỗi sớm. Kiểm tra toàn kho (integrity audit) giúp phát hiện lỗi do crash, import, restore, bug hoặc thay đổi thủ công. Tuy nhiên, chỉ kiểm tra rồi mới ghi không đủ để bảo đảm uniqueness nếu hai writer chạy đồng thời. Việc kiểm tra và tạo record phải nằm trong cùng một transaction hoặc vùng khóa có tính loại trừ, đồng thời index và data file phải được cập nhật theo một protocol có thể phục hồi.

Các ví dụ Java dùng record và String.strip(), vì vậy giả định Java 17 trở lên.

Bài học này tập trung vào hai loại ràng buộc:

- **Uniqueness:** mỗi khóa logic chỉ thuộc về một đối tượng theo phạm vi đã định nghĩa.
- **Referential integrity:** mọi tham chiếu bắt buộc phải trỏ tới đối tượng tồn tại và còn hợp lệ theo chính sách vòng đời.

## 1. Khóa logic và phạm vi uniqueness

Trước khi kiểm tra khóa trùng, cần xác định chính xác khóa là gì và phạm vi duy nhất của nó.

Ví dụ một hệ thống có các đối tượng:

~~~text
users/
  user-100.json
  user-101.json

orders/
  order-500.json
  order-501.json
~~~

Có thể có các ràng buộc:

- userId duy nhất trong toàn bộ store.
- email duy nhất trong nhóm người dùng đang hoạt động.
- orderId duy nhất trong toàn bộ store.
- externalId chỉ duy nhất trong một tenant.
- username không phân biệt chữ hoa/chữ thường trong một namespace.

Một khóa chỉ duy nhất trong một thư mục có thể vẫn bị trùng ở thư mục khác nếu phạm vi nghiệp vụ là toàn store. Vì vậy cần định nghĩa uniqueness scope trước khi chọn cách lưu index.

### Phân biệt ID vật lý và khóa nghiệp vụ

| Loại | Ví dụ | Mục đích |
|---|---|---|
| File ID | users/100.json | Định vị file |
| Object ID | user-100 | Nhận diện đối tượng |
| Natural key | email hoặc mã khách hàng | Khóa theo nghiệp vụ |
| Composite key | tenantId + externalId | Khóa ghép theo phạm vi |
| Index key | canonicalEmail | Giá trị dùng để tra cứu/kiểm tra trùng |

Không nên mặc định tên file là khóa nghiệp vụ. Một file có thể được đổi tên trong quá trình migration, trong khi ID của đối tượng vẫn giữ nguyên. Ngược lại, một ID có thể được lưu trong file khác với tên file. Index phải ghi rõ nó ánh xạ khóa nào tới object ID hoặc file path nào.

## 2. Chuẩn hóa khóa trước khi so sánh

Hai chuỗi có thể khác byte nhưng được nghiệp vụ coi là cùng một khóa. Ví dụ email có thể được so sánh không phân biệt chữ hoa/chữ thường; tên đăng nhập có thể được chuẩn hóa Unicode; mã ngoài có thể bỏ khoảng trắng ở hai đầu.

Nếu writer chuẩn hóa khác nhau, index có thể chứa hai entry mà ứng dụng nghĩ là một khóa, hoặc từ chối nhầm hai giá trị hợp lệ.

Cần định nghĩa một canonicalization policy ổn định:

1. Kiểm tra null và chuỗi rỗng.
2. Trim hoặc từ chối whitespace theo hợp đồng.
3. Chuẩn hóa Unicode theo form được chọn nếu nghiệp vụ yêu cầu.
4. Chuyển case chỉ khi khóa được định nghĩa không phân biệt case.
5. Áp dụng locale-independent rules; không dùng locale mặc định của máy.
6. Giới hạn độ dài và tập ký tự nếu có yêu cầu.
7. Dùng cùng một hàm trong insert, lookup, update, import, recovery và audit.

Ví dụ:

~~~java
import java.text.Normalizer;
import java.util.Locale;
import java.util.Objects;

static String canonicalEmail(String input) {
    Objects.requireNonNull(input, "email");

    String trimmed = input.strip();
    if (trimmed.isEmpty()) {
        throw new IllegalArgumentException("email không được rỗng");
    }

    String normalized = Normalizer.normalize(
        trimmed,
        Normalizer.Form.NFC
    );

    return normalized.toLowerCase(Locale.ROOT);
}
~~~

Đây chỉ là policy minh họa. Việc chuyển toàn bộ email sang chữ thường là quyết định nghiệp vụ của hệ thống; không tự áp dụng quy tắc này cho mọi loại identifier. Với một số định danh, chữ hoa/chữ thường có thể phân biệt.

### Composite key

Nếu externalId chỉ duy nhất trong một tenant, khóa index phải bao gồm cả tenant:

~~~java
import java.util.Objects;

record TenantExternalKey(String tenantId, String externalId) {
    TenantExternalKey {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(externalId);

        if (tenantId.isBlank() || externalId.isBlank()) {
            throw new IllegalArgumentException("key component không được rỗng");
        }
    }
}
~~~

Không ghép chuỗi bằng dấu phân cách tùy ý nếu thành phần có thể chứa dấu đó. Dùng record làm key trong heap hoặc encoding có length prefix khi serialize để tránh collision do cách ghép không rõ ràng.

## 3. Index duy nhất và thao tác kiểm tra-trước-khi-ghi

Một unique index ánh xạ canonical key tới object ID:

~~~text
unique-email.index
  alice@example.test -> user-100
  bob@example.test   -> user-101
  carol@example.test -> user-102
~~~

Khi tạo user mới:

1. Chuẩn hóa email.
2. Kiểm tra unique index chưa có key.
3. Tạo record user.
4. Ghi index entry.
5. Công bố transaction.
6. Chỉ trả thành công khi commit đạt durability contract.

Nếu chỉ làm hai bước riêng rẽ mà không có transaction, có thể xảy ra các trạng thái:

- Record đã ghi nhưng index chưa ghi: lookup theo email không tìm thấy user.
- Index đã ghi nhưng record chưa bền vững: index trỏ tới file không tồn tại.
- Hai writer cùng thấy key chưa tồn tại rồi cùng tạo user: duplicate key.
- Crash sau khi ghi record nhưng trước commit: record mồ côi có thể bị audit phát hiện.

### Check-then-act race

Giả sử hai thread cùng tạo email X:

~~~text
Writer A: kiểm tra X -> chưa tồn tại
Writer B: kiểm tra X -> chưa tồn tại
Writer A: ghi user-1
Writer B: ghi user-2
~~~

Cả hai đều vượt qua kiểm tra, vì kiểm tra và ghi không phải một thao tác nguyên tử. Unique constraint cần một điểm tuần tự hóa:

- Khóa ghi trên index hoặc key range.
- Một writer thread duy nhất.
- Transaction manager dùng compare-and-set trên immutable index root.
- FileLock hoặc giao thức liên tiến trình nếu có nhiều process.

Khóa phải bao trùm cả kiểm tra uniqueness, tạo object, cập nhật index và commit. Khóa chỉ riêng thao tác đọc index không đủ.

## 4. Ghi object và unique index như một transaction

Nếu object và index ở hai file khác nhau, chúng cần cùng transaction boundary. Có thể dùng WAL hoặc immutable generation.

Một protocol redo WAL minh họa:

~~~text
BEGIN txn-700
CREATE_OBJECT user-200, file=users/user-200.json
ADD_UNIQUE email=dan@example.test -> user-200
COMMIT txn-700
force WAL

APPLY:
  ghi users/user-200.json
  ghi unique-email.index
  force các file
  đánh dấu applied/checkpoint
~~~

Sau crash, recovery đọc commit record và redo các thay đổi đã commit. Nếu transaction chưa commit, không đưa index entry vào trạng thái hiện tại. Với index được dựng lại từ data file, recovery có thể rebuild index sau khi xác minh object set.

### Pseudocode

~~~text
createUser(input):
    key = canonicalize(input.email)

    acquire uniqueness lock(key)
    acquire transaction/WAL lock

    if uniqueIndex contains key:
        release locks
        reject duplicate

    objectId = allocate object id
    changes = [
        create user object,
        add key -> objectId to unique index
    ]

    append BEGIN and UPDATE records
    append COMMIT
    force WAL

    apply changes idempotently
    force data and index
    publish consistent version

    release locks
    return objectId
~~~

Trong implementation thật, cần quy định thứ tự khóa để tránh deadlock nếu transaction có nhiều unique key. Một cách là sắp xếp các key theo canonical byte order rồi lấy khóa theo thứ tự đó.

### CAS với immutable index root

Nếu index nằm trong AtomicReference tới immutable map, có thể dùng CAS để công bố phiên bản mới. Tuy nhiên, CAS chỉ bảo vệ root trong một JVM. Nó không tự làm transaction giữa index và object file bền vững, và không phối hợp process khác. WAL hoặc generation manifest vẫn cần thiết để giữ dữ liệu trên đĩa nhất quán.

## 5. Kiểm tra tham chiếu giữa các đối tượng

Một record có thể chứa foreign key hoặc danh sách ID tham chiếu tới object khác:

~~~json
{
  "orderId": "order-500",
  "customerId": "customer-42",
  "itemIds": ["item-1", "item-2"]
}
~~~

Các ràng buộc có thể gồm:

- customerId phải trỏ tới customer đang tồn tại.
- Mỗi itemId phải trỏ tới item hợp lệ.
- Một payment phải tham chiếu tới order tồn tại.
- Một child object phải tham chiếu tới parent đúng tenant.
- Quan hệ có thể yêu cầu object đích đang active, không chỉ tồn tại trên đĩa.

Cần định nghĩa rõ semantics của tham chiếu:

| Loại tham chiếu | Quy tắc |
|---|---|
| Required reference | Không được null và target phải tồn tại |
| Optional reference | Có thể null; nếu có giá trị thì target phải tồn tại |
| Weak reference | Có thể trỏ tới đối tượng đã bị xóa; caller xử lý missing |
| Tenant-scoped reference | Target phải thuộc cùng tenant |
| Versioned reference | Target phải có version/generation phù hợp |
| Historical reference | Có thể trỏ tới object tombstone hoặc bản lưu lịch sử |

Không phải mọi ID trong payload đều là foreign key. Một chuỗi chỉ dùng để hiển thị hoặc lưu dấu vết không nhất thiết yêu cầu target còn tồn tại. Phải xác định ràng buộc theo domain model.

## 6. Dangling reference và orphan object

Có hai lỗi đối xứng:

- **Dangling reference:** object A tham chiếu tới B nhưng B không tồn tại hoặc không hợp lệ.
- **Orphan object:** object B tồn tại nhưng không có object nào tham chiếu tới nó, trong khi domain yêu cầu B phải có parent/reference.

Ví dụ:

~~~text
orders/order-500.json:
  customerId = customer-42

customers/:
  customer-42.json không tồn tại

=> dangling reference
~~~

Một orphan không phải lúc nào cũng là lỗi. Một user chưa có order có thể hợp lệ. Một file không còn được index trỏ tới có thể là file tạm còn sót sau crash hoặc là object được truy cập bằng ID khác. Chỉ đánh dấu orphan khi domain rule yêu cầu phải có owner/parent.

### Phát hiện dangling reference

Với mỗi object nguồn:

1. Parse record và xác minh schema.
2. Đọc các field được định nghĩa là reference.
3. Chuẩn hóa target ID theo cùng policy.
4. Tra cứu target trong object index hoặc catalog.
5. Kiểm tra target tồn tại, active và cùng scope nếu cần.
6. Ghi lỗi gồm source ID, field, target ID và loại vi phạm.

Không chỉ kiểm tra file path có tồn tại. File có thể tồn tại nhưng chứa object ID khác, tenant khác hoặc version không phù hợp. Cần xác minh identity bên trong record.

### Referential integrity có hướng

Quan hệ parent-child thường có hướng:

~~~text
Customer
   |
   +---- Order
            |
            +---- OrderItem
                      |
                      +---- Product
~~~

Khi xóa Customer, hệ thống cần quyết định:

- RESTRICT: từ chối nếu còn Order tham chiếu.
- CASCADE: xóa hoặc tombstone các Order phụ thuộc theo một transaction.
- SET_NULL: chuyển reference thành null nếu schema cho phép.
- SOFT_DELETE: đánh dấu customer đã xóa nhưng giữ object để các reference lịch sử còn hợp lệ.

Không dùng một chính sách mặc định cho mọi quan hệ. Ví dụ order lịch sử thường cần giữ customer identity để audit, ngay cả khi customer đã đóng tài khoản.

## 7. Thứ tự tạo và xóa đối tượng có tham chiếu

Khi tạo một đối tượng con cần parent tồn tại, thao tác kiểm tra parent và ghi child phải được bảo vệ bởi cùng transaction hoặc khóa phù hợp. Nếu parent có thể bị xóa đồng thời, kiểm tra tồn tại trước khi ghi child mà không khóa sẽ có race:

~~~text
Writer A: kiểm tra customer-42 tồn tại
Writer B: xóa customer-42 và commit
Writer A: tạo order tham chiếu customer-42 và commit
~~~

Kết quả là order có dangling reference dù writer A đã kiểm tra parent thành công.

Cần một trong các cách:

- Lấy khóa shared trên parent trong lúc tạo child; thao tác xóa cần exclusive lock.
- Dùng transaction manager serialize việc tạo child và xóa parent.
- Dùng immutable generation và CAS trên root chứa cả parent index lẫn child index.
- Dùng version check để commit chỉ khi parent vẫn ở version đã kiểm tra.

### Quy tắc xóa theo quan hệ

| Chính sách | Khi xóa parent | Dùng khi |
|---|---|---|
| RESTRICT | Từ chối nếu còn child | Child phải có parent đang tồn tại |
| CASCADE | Xóa/tombstone child trong cùng transaction | Child không có ý nghĩa độc lập |
| SET_NULL | Ghi null vào reference của child | Reference là optional |
| SOFT_DELETE | Giữ object, đánh dấu inactive/deleted | Cần lịch sử hoặc audit |
| DETACH | Gỡ liên kết nhưng giữ child | Child có thể tồn tại độc lập sau khi tách |

Nếu cascade qua nhiều cấp, cần xác định thứ tự và giới hạn số object. Một transaction xóa hàng triệu child có thể quá lớn để giữ mọi thay đổi trong RAM hoặc một WAL record. Có thể dùng job nhiều bước với trạng thái deleting, nhưng reader và writer phải hiểu trạng thái trung gian; không được công bố parent đã xóa hoàn toàn trước khi các invariant cần thiết được duy trì.

### Cập nhật khóa nghiệp vụ

Khi đổi email từ X sang Y, không xóa index X trước rồi mới kiểm tra Y. Transaction cần:

1. Chuẩn hóa X và Y.
2. Khóa cả hai key theo thứ tự ổn định.
3. Kiểm tra Y chưa thuộc object khác.
4. Ghi object mới với Y.
5. Xóa mapping X và thêm mapping Y trong cùng transaction.
6. Commit WAL và công bố version mới.
7. Nếu có lỗi, recovery phải giữ cả object và index ở cùng version.

## 8. Audit toàn kho để tìm khóa trùng và tham chiếu hỏng

Kiểm tra lúc ghi không phát hiện được mọi lỗi đã tồn tại. Một integrity audit đọc một snapshot nhất quán, quét object và index, rồi tạo báo cáo vi phạm.

Audit nên phân biệt các nhóm:

- Duplicate object ID.
- Duplicate canonical business key.
- Index entry trỏ tới object không tồn tại.
- Object không có index entry bắt buộc.
- Dangling required reference.
- Reference sai tenant hoặc sai loại object.
- Orphan child nếu domain yêu cầu parent.
- Object parse được nhưng schema/version không hỗ trợ.
- File không được manifest hoặc catalog quản lý.

Audit phải chạy trên snapshot cố định. Nếu scan trong lúc writer thay đổi data và index, audit có thể báo lỗi giả do đọc object ở version mới nhưng index ở version cũ. Có thể lấy immutable generation, read lock hoặc checkpoint snapshot trước khi scan.

### Java: phát hiện duplicate key

Ví dụ sau giả định audit đã đọc được các object từ một snapshot và mỗi record có ID cùng email. Code dùng putIfAbsent để giữ object đầu tiên và ghi nhận duplicate tiếp theo.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

record UserRecord(String userId, String email) {}

record DuplicateKey(
    String canonicalKey,
    String firstUserId,
    String duplicateUserId
) {}

static List<DuplicateKey> findDuplicateEmails(
        Iterable<UserRecord> users) {

    Map<String, String> ownerByEmail = new HashMap<>();
    List<DuplicateKey> duplicates = new ArrayList<>();

    for (UserRecord user : users) {
        String key = canonicalEmail(user.email());

        String existingOwner = ownerByEmail.putIfAbsent(
            key,
            user.userId()
        );

        if (existingOwner != null) {
            duplicates.add(new DuplicateKey(
                key,
                existingOwner,
                user.userId()
            ));
        }
    }

    return List.copyOf(duplicates);
}
~~~

Nếu một key xuất hiện ba lần, ví dụ sẽ báo duplicate thứ hai và thứ ba so với owner đầu tiên. Báo cáo nên giữ cả danh sách object ID để người vận hành có thể xác minh mọi bản sao, thay vì tự chọn một record làm bản đúng.

Không tự động xóa duplicate trong audit. Chọn object canonical có thể cần kiểm tra thời điểm tạo, sequence, trạng thái nghiệp vụ, tham chiếu từ các object khác và lịch sử giao dịch.

### Java: phát hiện dangling reference

Ví dụ đơn giản cho order và customer:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

record OrderRecord(String orderId, String customerId) {}

record DanglingReference(
    String sourceId,
    String field,
    String targetId
) {}

static List<DanglingReference> findDanglingOrders(
        Iterable<OrderRecord> orders,
        Set<String> existingCustomerIds) {

    List<DanglingReference> violations = new ArrayList<>();

    for (OrderRecord order : orders) {
        String customerId = order.customerId();

        if (customerId == null
                || !existingCustomerIds.contains(customerId)) {
            violations.add(new DanglingReference(
                order.orderId(),
                "customerId",
                customerId
            ));
        }
    }

    return List.copyOf(violations);
}
~~~

Trong code production, existingCustomerIds phải chứa ID đã xác minh từ snapshot và đúng tenant/scope. Nếu reference có thể trỏ tới soft-deleted customer, audit phải áp dụng đúng chính sách của domain thay vì chỉ kiểm tra membership.

## 9. Audit index hai chiều

Nếu index là dữ liệu dẫn xuất từ object files, cần kiểm tra cả hai hướng:

1. Mỗi object cần index phải có entry tương ứng.
2. Mỗi index entry phải trỏ tới object tồn tại và có key khớp.

Ví dụ:

~~~text
users/user-100.json:
  userId = user-100
  email = alice@example.test

unique-email.index:
  alice@example.test -> user-100
  ghost@example.test -> user-999
~~~

Audit phát hiện:

- alice@example.test hợp lệ.
- user-100 phải có đúng một entry cho canonical email.
- ghost@example.test trỏ tới user-999 không tồn tại.
- Nếu user-100 có email khác với key trong index, entry bị stale.
- Nếu hai object có cùng canonical email, unique constraint bị vi phạm.

Một entry trỏ tới object có tồn tại vẫn có thể sai nếu object không sở hữu key đó. Vì vậy cần so sánh giá trị canonical trong object với key index, không chỉ kiểm tra file tồn tại.

### Index là source of truth hay derived data?

Có hai mô hình:

| Mô hình | Quy tắc |
|---|---|
| Index là source of truth | Index cần WAL, checksum, version và recovery như dữ liệu chính |
| Index là derived data | Có thể rebuild từ object records đã xác minh; cần manifest/version để biết index có khớp generation |

Không trộn hai mô hình. Nếu index có thể rebuild, hãy định nghĩa rõ quy trình rebuild và không dựa vào index hỏng để quyết định object nào bị xóa. Nếu index là dữ liệu chính, mất index có thể đồng nghĩa mất ràng buộc uniqueness và cần restore từ backup/WAL.

## 10. Audit dữ liệu lớn hơn RAM

Một HashMap chứa mọi key có thể tốn bộ nhớ lớn hơn dữ liệu serialized. Với hàng trăm triệu object, audit cần thiết kế theo dung lượng có giới hạn.

Các lựa chọn:

- Chia dữ liệu theo tenant hoặc key range và audit từng partition.
- Dùng sorted runs trên đĩa: ghi cặp canonicalKey/objectId, sort từng batch rồi merge để phát hiện key liền kề trùng nhau.
- Dùng external sort nếu toàn bộ key set không vừa RAM.
- Dùng index hiện có để tìm candidate nhưng vẫn xác minh record nguồn.
- Dùng Bloom filter để lọc nhanh trong một số tình huống; false positive phải được xác minh bằng cấu trúc chính xác.

Bloom filter không thể chứng minh uniqueness vì nó có false positive và không cho biết object nào sở hữu key. Nó chỉ hỗ trợ giảm một số lookup; kết luận duplicate phải dựa trên index chính xác hoặc so sánh key đã sort.

### External sort cho duplicate audit

Một quy trình có thể là:

1. Scan snapshot và emit canonicalKey, objectId vào các batch giới hạn kích thước.
2. Sort từng batch theo canonicalKey rồi ghi temporary run.
3. K-way merge các run theo thứ tự key.
4. Khi key hiện tại bằng key trước, ghi duplicate report.
5. Force và đóng report.
6. Xác minh report hoàn chỉnh rồi publish.
7. Xóa temporary run sau khi audit hoàn tất.

Cách này dùng RAM gần giới hạn batch và merge buffers, đổi lại cần thêm I/O tạm. Temporary runs phải nằm trong workspace audit riêng, không được coi là data file chính.

## 11. Sửa lỗi sau audit: repair có kiểm soát

Audit nên tạo báo cáo bất biến gồm:

- Audit ID và snapshot/generation đã kiểm tra.
- Store ID và schema version.
- Thời điểm bắt đầu/kết thúc.
- Số object đã quét.
- Số duplicate key và dangling reference.
- Danh sách source ID, field, target ID và loại lỗi.
- Checksum của report.

Repair phải là một thao tác riêng. Không xóa hoặc sửa object chỉ vì audit phát hiện lỗi.

### Quy trình repair

1. Chạy audit trên snapshot cố định.
2. Xác minh từng vi phạm bằng dữ liệu nguồn và log.
3. Xác định canonical object hoặc chính sách nghiệp vụ.
4. Kiểm tra các object khác đang tham chiếu tới object sẽ sửa/xóa.
5. Tạo repair plan có version và danh sách thay đổi cụ thể.
6. Áp dụng plan bằng transaction/WAL hoặc generation mới.
7. Force dữ liệu và index.
8. Chạy audit lại trên generation mới.
9. Chỉ công bố generation nếu các invariant bắt buộc đã đạt.
10. Giữ snapshot trước repair để rollback/điều tra theo retention policy.

### Các chiến lược repair

| Vi phạm | Hướng xử lý có thể dùng |
|---|---|
| Duplicate natural key | Xác định owner đúng; đổi key, merge hoặc quarantine bản sao |
| Index thiếu entry | Rebuild entry nếu object record là nguồn tin cậy |
| Index trỏ object không tồn tại | Xác minh WAL/manifest; loại entry mồ côi qua transaction |
| Dangling required reference | Khôi phục target, sửa source hoặc quarantine record |
| Reference sai tenant | Từ chối hoặc sửa theo quyền sở hữu đã xác minh |
| Orphan child | Gắn parent đúng, chuyển trạng thái độc lập hoặc quarantine |
| File hỏng checksum | Restore từ backup/replica; không tự sửa payload bằng phỏng đoán |

Nếu không thể xác định dữ liệu đúng, giữ nguyên bằng chứng và đưa record vào quarantine. Một repair tự động không có đủ thông tin có thể biến lỗi dễ phát hiện thành mất dữ liệu không thể khôi phục.

## 12. Kiểm tra ràng buộc trong recovery và import

Recovery và import là hai con đường có thể đưa nhiều object vào store mà không đi qua API tạo từng object. Chúng phải tuân thủ cùng canonicalization và integrity rules.

### Recovery

- Chọn snapshot và WAL chain hợp lệ trước.
- Replay transaction theo commit marker.
- Không audit giữa lúc replay còn đang áp dụng dở transaction.
- Sau khi dựng xong generation, xác minh unique index và reference invariants.
- Nếu phát hiện duplicate hoặc dangling reference mới xuất hiện sau replay, dừng publish và giữ WAL/snapshot để điều tra.
- Không tự bỏ transaction để làm audit xanh nếu điều đó phá vỡ log order.

### Import/bulk load

Bulk import nên có phase validate trước commit:

1. Parse và schema-validate tất cả record.
2. Canonicalize key và kiểm tra duplicate trong batch.
3. Kiểm tra duplicate với dữ liệu hiện có.
4. Kiểm tra reference nội bộ trong batch.
5. Kiểm tra reference tới store hiện tại.
6. Tạo import manifest và transaction log.
7. Commit dữ liệu cùng index theo một generation.
8. Audit nhanh sau publish hoặc audit đầy đủ theo policy.

Nếu import có object tham chiếu tới object khác trong cùng batch, cần kiểm tra toàn bộ batch như một tập hợp. Không từ chối record chỉ vì target xuất hiện ở dòng sau; cũng không commit record nếu target cuối cùng không có trong batch hoặc store.

## 13. Kiểm thử uniqueness và referential integrity

Các test nên kiểm tra cả đường ghi bình thường, concurrency, crash và audit:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Tạo hai object có cùng canonical key | Transaction thứ hai bị từ chối |
| Hai writer cùng tạo một key | Chỉ một writer commit |
| Hai chuỗi Unicode tương đương theo policy | Được coi là cùng canonical key |
| Hai key thuộc tenant khác nhau | Được phép nếu scope là tenant-local |
| Tạo child với parent tồn tại | Commit thành công |
| Parent bị xóa đồng thời khi tạo child | Lock/version conflict ngăn dangling reference |
| Xóa parent theo RESTRICT khi còn child | Transaction bị từ chối |
| Xóa parent theo CASCADE | Child được xử lý trong transaction hoặc protocol nhiều bước có trạng thái |
| Crash sau object write nhưng trước index apply | Recovery hoàn tất hoặc rollback đồng bộ |
| Index entry trỏ tới file không tồn tại | Audit phát hiện dangling index |
| Object tồn tại nhưng index thiếu entry | Audit phát hiện missing index |
| Hai object cùng natural key sau import | Audit báo duplicate, không tự chọn winner |
| Reference trỏ sai tenant | Audit báo scope violation |
| Audit chạy khi writer cập nhật | Audit dùng snapshot cố định, không báo lỗi giả |

### Test uniqueness cơ bản

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import java.util.HashMap;
import java.util.Map;

import org.junit.jupiter.api.Test;

class UniqueKeyTest {
    @Test
    void rejectsSecondOwnerForSameCanonicalKey() {
        Map<String, String> ownerByKey = new HashMap<>();

        assertNull(
            ownerByKey.putIfAbsent("alice@example.test", "user-1")
        );

        String existing = ownerByKey.putIfAbsent(
            "alice@example.test",
            "user-2"
        );

        assertEquals("user-1", existing);
    }
}
~~~

Test trên kiểm tra semantics của putIfAbsent trong một map đơn luồng. Để kiểm tra concurrency, cần nhiều thread cùng gọi transaction manager và xác minh chỉ một transaction commit. Nếu store được nhiều process mở, cần integration test qua process riêng để xác minh lock liên tiến trình.

### Test tham chiếu

Tạo fixture gồm customer và order, rồi kiểm tra:

- Order tham chiếu customer hiện có được chấp nhận.
- Order tham chiếu customer không tồn tại bị từ chối.
- Customer ở tenant khác bị từ chối khi reference là tenant-scoped.
- Soft-deleted customer được xử lý đúng theo policy đã định nghĩa.

## 14. Quy tắc thiết kế để giữ invariant lâu dài

Uniqueness và referential integrity không phải một lần kiểm tra trong lúc import. Chúng là invariant phải được duy trì qua mọi đường ghi: API, batch import, recovery, compaction, migration, restore và repair.

Một thiết kế có thể lập thành bảng trách nhiệm:

| Thao tác | Unique key | Reference |
|---|---|---|
| Create object | Kiểm tra và reserve key trong transaction | Xác minh target tồn tại và đúng scope |
| Update key | Khóa old/new key, kiểm tra collision | Xác minh các reference thay đổi |
| Delete object | Gỡ unique mapping cùng transaction | RESTRICT/CASCADE/SET_NULL/SOFT_DELETE |
| Import | Kiểm tra batch và store hiện tại | Kiểm tra reference trong batch và ngoài store |
| Recovery | Replay committed records và rebuild index nếu cần | Kiểm tra invariant trước khi publish |
| Compaction | Giữ một owner cho mỗi key theo version policy | Không làm mất target còn được reference |
| Restore backup | Xác minh uniqueness sau restore | Kiểm tra reference và generation đồng nhất |
| Repair | Áp dụng plan có kiểm soát | Xem xét mọi source object bị ảnh hưởng |

### Comparator và canonicalization phải có version

Nếu đổi quy tắc chuẩn hóa key, ví dụ từ case-sensitive sang case-insensitive, hai key trước đây khác nhau có thể trở thành duplicate. Vì vậy manifest/index nên ghi version của canonicalization policy hoặc schema.

Migration nên:

1. Đọc snapshot cũ bằng policy cũ.
2. Tính canonical key theo policy mới.
3. Phát hiện collision trước khi công bố.
4. Quyết định merge/rename/quarantine theo nghiệp vụ.
5. Xây unique index mới.
6. Công bố generation mới sau khi audit pass.

Không đổi hàm canonicalization trong một lần deploy rồi tiếp tục dùng index cũ mà không rebuild.

### Khóa theo key và thứ tự khóa

Nếu transaction thay đổi nhiều unique key, luôn lấy khóa theo thứ tự xác định, chẳng hạn canonical key tăng dần theo byte order. Điều này giảm nguy cơ deadlock giữa hai transaction khóa cùng tập key theo thứ tự ngược nhau.

Khóa trong JVM chỉ phối hợp thread của một process. Nếu nhiều process có thể ghi cùng store, cần một writer process, FileLock hoặc giao thức liên tiến trình. Dù dùng khóa nào, kiểm tra và commit phải nằm trong cùng phạm vi bảo vệ.

## 15. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra duplicate trước khi ghi | Hai writer có thể cùng vượt qua check | Khóa hoặc transaction nguyên tử |
| Dùng file name làm natural key mà không có quy tắc | Rename hoặc import có thể tạo duplicate logic | Tách object ID, file ID và business key |
| Canonicalize khác nhau giữa insert và lookup | Một key có thể có nhiều representation | Dùng một policy có version |
| Dùng locale mặc định để lowercase | Kết quả khác theo môi trường | Dùng quy tắc locale-independent |
| Ghép composite key bằng dấu phân cách không escape | Hai bộ thành phần có thể tạo cùng chuỗi | Dùng structured key hoặc length-prefix encoding |
| Chỉ kiểm tra target file tồn tại | File có thể chứa object ID hoặc tenant khác | Xác minh identity và scope bên trong record |
| Xóa parent mà không xử lý child | Dangling reference | RESTRICT/CASCADE/SET_NULL/SOFT_DELETE |
| Coi mọi orphan là lỗi | Xóa nhầm object hợp lệ chưa có parent | Xác định domain invariant |
| Ghi object và index riêng rẽ | Index thiếu hoặc trỏ tới object chưa commit | WAL hoặc immutable generation |
| Dùng Bloom filter để kết luận duplicate | False positive gây từ chối nhầm | Xác minh bằng index chính xác |
| Audit trong lúc dữ liệu đang đổi | Báo lỗi giả giữa hai version | Audit trên snapshot nhất quán |
| Tự động xóa duplicate khi audit | Có thể mất object được reference | Tạo repair plan và giữ bằng chứng |
| Bỏ qua reference khi recovery/import | Store khôi phục được file nhưng sai quan hệ | Audit invariant trước publish |
| Đổi canonicalization mà không rebuild index | Duplicate mới xuất hiện hoặc lookup sai | Migration và audit theo policy version |

## 16. Checklist cho một integrity audit

Trước khi chạy audit:

- Chọn snapshot/generation cố định và ghi nhận ID.
- Xác minh manifest, checksum và schema version.
- Xác định phạm vi uniqueness và canonicalization version.
- Xác định loại reference bắt buộc, optional, weak và tenant-scoped.
- Đảm bảo snapshot không thay đổi trong suốt audit.

Trong lúc audit:

- Parse từng object và xác minh object ID bên trong.
- Tính canonical key bằng cùng policy với writer.
- Phát hiện duplicate key và ghi mọi owner.
- So sánh object với unique index theo cả hai chiều.
- Xác minh từng reference và target scope.
- Phân biệt dangling reference với orphan hợp lệ.
- Không sửa dữ liệu nguồn trong khi đang audit.
- Ghi tiến độ, số lượng và lỗi theo partition để có thể tiếp tục.

Sau audit:

- Force và publish report hoàn chỉnh.
- Đánh dấu rõ severity và loại lỗi.
- Tạo repair plan riêng, có thể review.
- Áp dụng repair bằng transaction hoặc generation.
- Chạy audit lại trên generation mới.
- Giữ snapshot trước repair theo retention policy.

## 17. Nguyên tắc cần nhớ

- Khóa logic cần có uniqueness scope rõ ràng: toàn store, tenant hoặc namespace.
- Phân biệt file ID, object ID, natural key và index key.
- Canonicalize key giống nhau trong insert, lookup, import, recovery và audit.
- Kiểm tra-trước-khi-ghi không đủ; uniqueness cần transaction hoặc khóa.
- Ghi object và index trong cùng transaction boundary.
- Kiểm tra reference phải xác minh identity, trạng thái và scope của target.
- Dangling reference là source trỏ tới target không hợp lệ; orphan chỉ là lỗi khi domain yêu cầu parent.
- Xóa parent phải có policy RESTRICT, CASCADE, SET_NULL hoặc SOFT_DELETE.
- Audit chạy trên snapshot cố định để tránh đọc lẫn nhiều generation.
- Kiểm tra index cả hai chiều: object thiếu entry và entry trỏ object sai.
- Bloom filter hỗ trợ lọc nhưng không thay thế kiểm tra chính xác.
- Với dữ liệu lớn hơn RAM, dùng partition hoặc external sort.
- Repair phải có plan, transaction, audit lại và giữ bằng chứng.
- Recovery, import, compaction và restore đều phải duy trì cùng invariant.

## Bài tập tự kiểm tra

1. Vì sao cần xác định uniqueness scope trước khi xây index?
2. File ID, object ID và natural key khác nhau như thế nào?
3. Canonicalization giải quyết vấn đề gì khi so sánh key?
4. Vì sao phải dùng Locale.ROOT hoặc quy tắc locale-independent khi chuẩn hóa?
5. Check-then-act race xảy ra thế nào khi hai writer tạo cùng key?
6. Vì sao object file và unique index cần cùng transaction boundary?
7. Referential integrity khác với việc chỉ kiểm tra file target tồn tại ra sao?
8. Dangling reference và orphan object khác nhau thế nào?
9. Khi nào nên dùng RESTRICT, CASCADE, SET_NULL hoặc SOFT_DELETE?
10. Vì sao parent existence check cần được bảo vệ khỏi concurrent delete?
11. Audit index cần kiểm tra theo hai chiều nào?
12. Vì sao Bloom filter không thể chứng minh uniqueness?
13. Khi dữ liệu lớn hơn RAM, external sort hỗ trợ audit ra sao?
14. Vì sao audit nên chạy trên immutable snapshot?
15. Vì sao không nên tự động xóa duplicate hoặc sửa dangling reference khi chưa có repair plan?
16. Những đường ghi nào ngoài API bình thường phải áp dụng cùng integrity rules?

Một file store chỉ thực sự nhất quán khi object, unique index và các tham chiếu của chúng cùng mô tả một trạng thái hợp lệ. Hãy đưa invariant vào transaction write path, xác minh lại bằng audit trên snapshot và chỉ repair sau khi đã xác định được dữ liệu đúng theo nghiệp vụ.
