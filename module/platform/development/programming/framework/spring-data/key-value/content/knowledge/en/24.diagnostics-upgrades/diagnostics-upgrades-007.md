# Kết quả thay đổi do thứ tự Map hoặc tham chiếu đối tượng dùng chung

Khi dùng Spring Data KeyValue với Map adapter, một số kết quả có thể thay đổi dù dữ liệu nghiệp vụ tưởng như không đổi. Hai nguyên nhân thường gặp là **thứ tự duyệt Map không được bảo đảm** và **nhiều thành phần cùng giữ tham chiếu tới một object mutable**.

Thứ tự iteration có thể phụ thuộc implementation của Map, cách thêm/xóa entry và kích thước cấu trúc bên trong. Nếu ứng dụng lấy phần tử đầu tiên, chọn bản ghi mới nhất dựa trên thứ tự trả về hoặc tạo output mà không sort, kết quả có thể khác giữa các lần chạy.

Aliasing xảy ra khi nhiều biến hoặc nhiều entity cùng tham chiếu một object. Nếu adapter hoặc converter giữ lại chính instance đó, thay đổi qua một tham chiếu có thể được nhìn thấy qua tham chiếu khác. Mức độ xảy ra phụ thuộc adapter, conversion và cách object được tạo; không nên giả định mọi lần save/find đều sao chép sâu hoặc luôn giữ nguyên instance.

Bài viết trình bày cách nhận biết hai nhóm vấn đề này, kiểm thử để xác định behavior thực tế và nâng cấp code để kết quả ổn định, dễ dự đoán.

## 1. Hai nguồn gây ra kết quả không ổn định

Giả sử ứng dụng lưu Customer vào keyspace customers:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String status;

    protected Customer() {
    }

    public Customer(String id, String name, String status) {
        this.id = id;
        this.name = name;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getStatus() {
        return status;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

Repository dùng trong ví dụ:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Nếu service đọc tất cả Customer rồi lấy phần tử đầu tiên:

```java
Customer first = customerRepository.findAll()
        .iterator()
        .next();
```

Code này đang ngầm giả định thứ tự của findAll() có ý nghĩa. Repository trả về tập entity; nếu contract không quy định thứ tự, phần tử đầu tiên không thể được xem là bản ghi cũ nhất, mới nhất hay quan trọng nhất.

Nguồn thứ hai là object mutable được chia sẻ:

```java
import java.util.ArrayList;
import java.util.List;

List<String> permissions = new ArrayList<>();
permissions.add("READ");

UserProfile first = new UserProfile("user-1", permissions);
UserProfile second = new UserProfile("user-2", permissions);
```

Cả hai UserProfile cùng tham chiếu tới một List. Khi thêm quyền vào permissions, cả hai profile đều quan sát thấy thay đổi nếu không có defensive copy.

Hai vấn đề có thể xuất hiện cùng lúc: thứ tự trả về thay đổi, trong khi dữ liệu bên trong entity cũng bị thay đổi thông qua một tham chiếu khác.

## 2. Map interface không bảo đảm một thứ tự duyệt chung

Map trong Java mô tả ánh xạ key-value. Interface này không quy định mọi implementation phải duy trì thứ tự giống nhau.

| Implementation | Thứ tự iteration | Đặc điểm chính |
|---|---|---|
| `HashMap` | Không được bảo đảm | Tối ưu lookup theo hash; thứ tự có thể thay đổi khi cấu trúc thay đổi |
| `LinkedHashMap` | Thứ tự chèn hoặc access order tùy cấu hình | Có thể giữ insertion order; có thêm chi phí liên kết entry |
| `TreeMap` | Theo comparator hoặc natural ordering của key | Duy trì thứ tự key; lookup/update thường O(log n) |
| `ConcurrentHashMap` | Không bảo đảm thứ tự | Hỗ trợ truy cập đồng thời; iteration có semantics weakly consistent |

Không nên suy luận thứ tự từ một lần chạy. Một HashMap có thể tình cờ trả về cùng thứ tự trong nhiều lần test, nhưng điều đó không tạo ra cam kết cho ứng dụng.

LinkedHashMap có thể giữ thứ tự chèn, nhưng chỉ khi chính Map được dùng và dữ liệu được thêm theo đúng trình tự mong muốn. Nếu adapter thay đổi implementation hoặc dữ liệu được nạp từ nguồn khác, ứng dụng vẫn cần xác định rõ contract thứ tự.

TreeMap sắp xếp theo key, không tự động sắp xếp theo property của entity như createdAt hoặc name.

## 3. Không dùng vị trí trong findAll làm quy tắc nghiệp vụ

Các thao tác như sau dễ tạo lỗi:

```java
Iterable<Customer> customers = customerRepository.findAll();

Customer first = customers.iterator().next();
```

Đoạn code không chứng minh first là bản ghi mới nhất. Tương tự, không nên dùng phần tử cuối cùng để suy ra bản ghi cũ nhất hoặc chọn một entity đại diện theo thứ tự Map.

Nếu nghiệp vụ cần thứ tự, hãy diễn đạt thứ tự đó bằng dữ liệu:

- Thời điểm tạo hoặc cập nhật.
- Priority hoặc rank.
- Sequence number do ứng dụng quản lý.
- ID dùng làm tie-breaker khi hai giá trị chính bằng nhau.

Ví dụ sort theo tên giảm dần, rồi theo ID để có kết quả ổn định:

```java
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.StreamSupport;

List<Customer> nameDescending =
        StreamSupport.stream(customerRepository.findAll().spliterator(), false)
                .sorted(
                        Comparator.comparing(Customer::getName)
                                .reversed()
                                .thenComparing(Customer::getId)
                )
                .collect(Collectors.toList());
```

Ví dụ sử dụng property name đã có trong entity. Nếu hai entity có cùng tên, ID đóng vai trò tie-breaker để thứ tự tổng thể xác định. Khi dữ liệu lớn, sort toàn bộ kết quả trong heap có thể tốn bộ nhớ; hãy dùng backend có sort/index phù hợp hoặc pagination có thứ tự ổn định.

## 4. Thứ tự key khác thứ tự entity

Map có thể sắp xếp theo key nhưng điều đó không có nghĩa entity được sắp xếp theo thuộc tính nghiệp vụ.

Ví dụ TreeMap với key là ID chuỗi sẽ sắp xếp theo thứ tự từ điển của ID:

```java
import java.util.Map;
import java.util.TreeMap;

Map<String, Customer> customers = new TreeMap<>();

customers.put("cus-10", customer10);
customers.put("cus-2", customer2);
```

Thứ tự key từ điển có thể là cus-10 trước cus-2, không phải thứ tự số mà con người mong đợi. Nếu cần sort theo thời gian hoặc priority, hãy dùng comparator trên property tương ứng.

Đừng tái sử dụng ID như một sequence thời gian trừ khi định dạng ID có semantics và quy tắc so sánh được thiết kế rõ ràng.

## 5. Query engine và adapter có thể ảnh hưởng thứ tự trả về

Spring Data KeyValue sử dụng query engine để đánh giá điều kiện và adapter để truy cập dữ liệu. Kết quả trả về phụ thuộc cách implementation lấy và duyệt các entry.

Một query theo thuộc tính có thể duyệt các giá trị trong keyspace rồi thêm entity phù hợp vào collection kết quả. Nếu nguồn là Map không cam kết thứ tự, kết quả scan cũng không nên được coi là có thứ tự ổn định.

```mermaid
flowchart TD
    A["Repository / KeyValueTemplate"]
    B["QueryEngine"]
    C["KeyValueAdapter"]
    D["Map của keyspace"]
    E["Iteration qua entries/values"]
    F["Tập entity phù hợp"]
    G["Sort rõ ràng nếu được yêu cầu"]

    A --> B --> C --> D --> E --> F --> G
```

Ngay cả khi adapter hiện tại dùng LinkedHashMap, không nên để logic nghiệp vụ phụ thuộc vào insertion order nếu repository API không cam kết điều đó. Một adapter khác hoặc một lần thay đổi cách nạp dữ liệu có thể làm thứ tự khác đi.

## 6. Aliasing: nhiều tham chiếu cùng trỏ tới một object

Java luôn truyền tham số theo giá trị; với object, giá trị được truyền là một bản sao của tham chiếu. Khi gán cùng một tham chiếu vào biến khác hoặc đưa object vào nhiều collection, các biến có thể cùng trỏ tới một instance:

```java
Customer original = new Customer("cus-001", "An", "ACTIVE");
Customer alias = original;

System.out.println(original == alias); // true
```

Thay đổi object thông qua alias cũng được nhìn thấy qua original, vì cả hai cùng trỏ tới một instance.

Điều này khác với việc tạo object mới có cùng dữ liệu:

```java
Customer copy = new Customer(
        original.getId(),
        original.getName(),
        original.getStatus()
);

System.out.println(original == copy); // false
```

Hai object có thể có cùng giá trị field nhưng không phải cùng identity. Khi điều tra vấn đề, cần phân biệt equality theo dữ liệu và identity theo tham chiếu.

## 7. Shared mutable object trong entity

Một entity có thể chứa collection mutable:

```java
import java.util.List;

public class UserProfile {

    private String id;
    private List<String> permissions;

    public UserProfile(String id, List<String> permissions) {
        this.id = id;
        this.permissions = permissions;
    }

    public List<String> getPermissions() {
        return permissions;
    }
}
```

Nếu nhiều entity dùng chung một List:

```java
import java.util.ArrayList;
import java.util.List;

List<String> sharedPermissions = new ArrayList<>();
sharedPermissions.add("READ");

UserProfile alice =
        new UserProfile("alice", sharedPermissions);

UserProfile bob =
        new UserProfile("bob", sharedPermissions);

sharedPermissions.add("WRITE");
```

Cả alice và bob đều nhìn thấy WRITE. Nếu entity được lưu vào Map adapter mà object graph vẫn giữ chung List, thay đổi có thể xuất hiện khi đọc lại entity khác.

Để tránh aliasing ngoài ý muốn, hãy tạo collection riêng cho mỗi entity hoặc sao chép tại ranh giới constructor/accessor.

## 8. Defensive copy khi nhận collection

Một cách đơn giản là sao chép collection khi nhận vào:

```java
import java.util.ArrayList;
import java.util.List;

public class UserProfile {

    private String id;
    private List<String> permissions;

    public UserProfile(String id, List<String> permissions) {
        this.id = id;
        this.permissions = new ArrayList<>(permissions);
    }

    public List<String> getPermissions() {
        return List.copyOf(permissions);
    }
}
```

Constructor tạo List riêng để object bên ngoài không còn giữ cùng collection mutable. Getter trả về immutable snapshot để caller không sửa trực tiếp state nội bộ.

List.copyOf tạo collection không thể thay đổi qua reference trả về, nhưng đây là **shallow copy**. Nếu phần tử bên trong là object mutable, các phần tử đó vẫn có thể được chia sẻ. Với object graph lồng nhau, cần copy sâu hoặc dùng value object immutable.

Một lựa chọn khác là dùng collection immutable xuyên suốt vòng đời entity, cập nhật bằng cách tạo instance mới thay vì mutate collection cũ.

## 9. Defensive copy khi lưu và khi đọc

Ngay cả khi constructor đã copy collection, adapter hoặc converter vẫn cần được kiểm tra để xác định dữ liệu được copy ở thời điểm save/find hay không.

Một phép thử đơn giản:

```java
Customer customer = new Customer("cus-001", "An", "ACTIVE");

customerRepository.save(customer);

customer.setName("Changed outside");

Customer loaded = customerRepository.findById("cus-001")
        .orElseThrow();

System.out.println(loaded.getName());
```

Kết quả phụ thuộc cách adapter và conversion xử lý object:

- Nếu adapter giữ trực tiếp cùng instance, thay đổi sau save có thể xuất hiện khi find.
- Nếu converter tạo representation hoặc copy khác, thay đổi trên instance bên ngoài có thể không ảnh hưởng dữ liệu đã lưu.
- Nếu find trả về cùng instance đang được giữ, mutate object vừa đọc có thể thay đổi state trong Map.
- Nếu find tạo object mới, mutate object đọc ra có thể không ảnh hưởng entry đã lưu.

Không nên dựa vào một trong các behavior này nếu contract của adapter không bảo đảm. Hãy kiểm tra bằng test trên đúng adapter, converter và phiên bản đang chạy.

## 10. Copy nông và copy sâu

Copy nông chỉ tạo object/container mới nhưng vẫn chia sẻ các object con:

```java
import java.util.ArrayList;
import java.util.List;

List<Address> copied = new ArrayList<>(addresses);
```

Nếu Address mutable, sửa một Address trong copied có thể được nhìn thấy ở collection gốc.

Copy sâu tạo bản sao độc lập cho các object mutable lồng nhau:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<Address> copied = addresses.stream()
        .map(address -> new Address(
                address.getStreet(),
                address.getCity()
        ))
        .collect(Collectors.toCollection(ArrayList::new));
```

Ví dụ này cần Address có constructor tương ứng. Với object graph phức tạp, hãy dùng copy constructor, factory chuyên biệt hoặc mapping layer rõ ràng. Tránh serialize rồi deserialize để copy sâu một cách tùy tiện vì chi phí và semantics có thể khó kiểm soát.

Nếu toàn bộ nested value object immutable, shallow copy của collection thường đã đủ vì không thể mutate phần tử thông qua reference.

## 11. Tham chiếu dùng chung giữa các lần đọc và ghi

| Tình huống | Rủi ro | Cách kiểm soát |
|---|---|---|
| Cùng entity instance được lưu ở nhiều nơi | Một nơi mutate làm nơi khác thấy thay đổi | Dùng immutable entity hoặc copy tại boundary |
| Nhiều entity dùng chung một List | Thay đổi collection ảnh hưởng nhiều entity | Tạo collection riêng hoặc copy |
| find trả lại cùng instance đang lưu | Caller mutate làm thay đổi dữ liệu trong adapter | Trả snapshot/copy hoặc cấm mutate |
| Cache giữ cùng entity với repository | Cache và store thay đổi cùng nhau ngoài dự kiến | Cache immutable DTO hoặc bản sao |
| Event chứa entity mutable | Listener sau có thể thấy state đã đổi sau lúc publish | Publish immutable snapshot |
| Async task giữ entity reference | Task chạy muộn và đọc state đã bị mutate | Truyền ID hoặc immutable payload |

Event là một trường hợp dễ bị bỏ qua. Nếu service publish event chứa entity mutable rồi tiếp tục thay đổi entity trước khi listener bất đồng bộ xử lý, listener có thể nhìn thấy trạng thái mới thay vì snapshot tại thời điểm phát event.

## 12. Map và truy cập đồng thời

HashMap và LinkedHashMap không an toàn cho concurrent structural modification nếu nhiều thread truy cập và sửa mà không có đồng bộ thích hợp.

ConcurrentHashMap hỗ trợ truy cập đồng thời tốt hơn cho từng thao tác, nhưng không biến một chuỗi nhiều thao tác thành transaction. Iteration của nó là weakly consistent: iterator có thể phản ánh một phần thay đổi đồng thời và không đại diện cho một snapshot nguyên tử của toàn Map.

Do đó:

- Không dùng HashMap chia sẻ giữa nhiều thread nếu không có cơ chế đồng bộ.
- Không coi ConcurrentHashMap là transaction manager.
- Không assume iteration nhìn thấy toàn bộ thay đổi tại một thời điểm duy nhất.
- Tránh mutate entity trong khi query engine đang duyệt dữ liệu.
- Dùng immutable snapshot hoặc lock/transaction phù hợp khi cần đọc nhất quán.

Nếu adapter tự quản lý concurrency, hãy dùng contract và implementation của adapter đó. Không nên thay đổi backing Map trong lúc adapter đang hoạt động nếu API không cho phép.

## 13. Chẩn đoán thứ tự Map không ổn định

Khi kết quả query thay đổi thứ tự, hãy kiểm tra theo trình tự:

1. Xác định method trả về Iterable, List hay Page và contract có quy định sort không.
2. Xác định code đang dựa vào first/last/index của collection ở đâu.
3. Xác định backing Map implementation thực tế nếu có thể quan sát qua cấu hình adapter.
4. So sánh kết quả sau khi nạp cùng dataset theo thứ tự khác nhau.
5. Kiểm tra có sort explicit hay chỉ vô tình nhận được một iteration order.
6. Kiểm tra query engine có materialize collection trung gian không.
7. Xác minh các test có phụ thuộc thứ tự mà không khai báo comparator hay không.

Không nên chỉ chạy lại test nhiều lần rồi kết luận đã ổn định. Test phải cố tình thay đổi thứ tự insert hoặc dùng dataset có key phân bố khác để phát hiện giả định ẩn.

## 14. Chẩn đoán object aliasing

Khi dữ liệu thay đổi mà không có lệnh save tương ứng, hãy kiểm tra identity và object graph:

- So sánh hai reference bằng == khi cần xác định có cùng instance không.
- Dùng System.identityHashCode() như một tín hiệu chẩn đoán bổ trợ, không coi nó là định danh duy nhất.
- Mutate object sau save rồi đọc lại để xác định adapter/converter giữ reference hay copy.
- Mutate object trả về từ find rồi đọc lại lần nữa.
- Tạo hai entity với cùng collection đầu vào và mutate collection đó.
- Kiểm tra getter có trả trực tiếp mutable collection nội bộ không.
- Kiểm tra event/cache/async task có giữ entity gốc hay snapshot.

Ví dụ log identity:

```java
System.out.println(
        "same instance: " + (saved == loaded)
);

System.out.println(
        "saved identity: " + System.identityHashCode(saved)
);

System.out.println(
        "loaded identity: " + System.identityHashCode(loaded)
);
```

Không log toàn bộ entity nếu chứa thông tin cá nhân hoặc dữ liệu bí mật. Chỉ ghi ID giả lập, type, identity signal và thông tin cần thiết để chẩn đoán.

## 15. Nâng cấp code để kết quả có tính xác định

Một số thay đổi thường đem lại hiệu quả:

1. Không dùng vị trí trong kết quả findAll làm thứ tự nghiệp vụ.
2. Sort explicit bằng comparator dựa trên property và tie-breaker ổn định.
3. Dùng immutable value object cho dữ liệu lồng nhau khi phù hợp.
4. Copy collection tại constructor và không expose mutable state.
5. Tạo snapshot event thay vì publish entity mutable.
6. Chỉ truyền ID hoặc DTO nhỏ vào async task khi không cần entity đầy đủ.
7. Xác định adapter/converter có copy hay giữ reference bằng test.
8. Tránh thay backing Map khi adapter đang hoạt động.
9. Dùng cơ chế đồng bộ hoặc backend hỗ trợ transaction khi có concurrent update.
10. Nếu cần thứ tự bền vững và truy vấn lớn, chuyển sang backend có sorting/index semantics rõ ràng.

Ví dụ comparator ổn định:

```java
import java.util.Comparator;

Comparator<Customer> byStatusThenId =
        Comparator.comparing(Customer::getStatus)
                .thenComparing(Customer::getId);
```

Comparator phải xử lý null theo quy tắc nghiệp vụ nếu property có thể null. Nếu có nhiều entity cùng status, ID tạo thứ tự phụ xác định.

## 16. Kiểm thử thứ tự và aliasing

Test không nên giả định thứ tự trả về nếu repository không cam kết. Với dữ liệu không yêu cầu order, so sánh tập kết quả thay vì so sánh vị trí:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.StreamSupport;

Set<String> actualIds = StreamSupport
        .stream(customerRepository.findAll().spliterator(), false)
        .map(Customer::getId)
        .collect(Collectors.toSet());

assertEquals(Set.of("cus-001", "cus-002"), actualIds);
```

Nếu nghiệp vụ yêu cầu order, sort trước khi assert:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.StreamSupport;

List<String> actualIds = StreamSupport
        .stream(customerRepository.findAll().spliterator(), false)
        .sorted(Comparator.comparing(Customer::getId))
        .map(Customer::getId)
        .collect(Collectors.toList());

assertEquals(List.of("cus-001", "cus-002"), actualIds);
```

Với aliasing, test cả hai hướng: thay đổi object đầu vào sau save và thay đổi object đọc ra sau find. Kiểm tra xem entity trong adapter có đổi theo không; kết quả mong đợi phải được xác định theo contract mà ứng dụng chọn.

Các test hữu ích:

| Test | Điều cần xác minh |
|---|---|
| Insert cùng dataset theo thứ tự khác nhau | Logic không phụ thuộc Map iteration |
| findAll nhiều lần | Không giả định thứ tự nếu contract không quy định |
| Sort theo property + ID | Kết quả có thứ tự xác định |
| Mutate entity sau save | Biết adapter có giữ cùng reference không |
| Mutate entity sau find | Biết object đọc ra có alias với stored value không |
| Hai entity nhận cùng List đầu vào | Không vô tình chia sẻ mutable collection |
| Event được xử lý async | Payload phản ánh snapshot mong muốn |
| Nhiều thread cập nhật | Không có race do cấu trúc Map hoặc entity mutable |

## 17. Khi nào cần thay đổi adapter hoặc backend?

Nếu ứng dụng cần một trong các khả năng sau, Map adapter có thể không còn phù hợp:

- Thứ tự kết quả được lưu trữ và truy vấn một cách ổn định.
- Sort, range query hoặc pagination trên tập dữ liệu lớn.
- Cập nhật đồng thời với transaction hoặc optimistic locking.
- Secondary index được quản lý bởi backend.
- Dữ liệu cần persistence, backup và phục hồi.
- Nhiều instance cần chia sẻ cùng một trạng thái.

Một repository API thống nhất không có nghĩa các adapter có semantics giống nhau về order, concurrency, durability hoặc index. Khi nâng cấp backend, hãy kiểm tra lại các giả định này và chạy integration test trên adapter mới.

Với `MapKeyValueAdapter`, hãy xác minh backing Map implementation và conversion path đang được cấu hình trong ứng dụng. Đừng suy ra loại Map hoặc copy semantics chỉ từ tên adapter; constructor, converter và phiên bản có thể ảnh hưởng đến chi tiết đó.

Nếu chỉ cần output có thứ tự, sort explicit ở query/service có thể đủ. Nếu cần index và sort hiệu quả ở quy mô lớn, dùng backend có native query/index phù hợp thay vì giữ toàn bộ dữ liệu trong Map.

## 18. Quy trình điều tra và nâng cấp

1. Ghi nhận kết quả không ổn định và xác định method query tạo ra kết quả đó.
2. Kiểm tra code có dùng first/last hoặc vị trí collection như một quy tắc nghiệp vụ không.
3. Xác định Map implementation và query path thực tế.
4. Nạp cùng dataset theo nhiều thứ tự để tái hiện vấn đề order.
5. Kiểm tra identity của entity và collection trước/sau save/find.
6. Xác định adapter/converter có giữ reference hay tạo bản sao.
7. Thêm comparator và tie-breaker nếu nghiệp vụ cần thứ tự.
8. Dùng immutable object hoặc defensive copy để ngăn aliasing không mong muốn.
9. Kiểm tra concurrency và semantics của backing Map.
10. Viết regression test cho order, mutation và shared reference.
11. Đánh giá backend khác nếu cần transaction, sorting, index hoặc durability.
12. Chạy integration test với đúng adapter sau khi nâng cấp.

Kết quả thay đổi do Map order thường bắt nguồn từ giả định về thứ tự mà API không cam kết; thay đổi ngoài ý muốn của entity thường liên quan đến object mutable được chia sẻ qua nhiều tham chiếu. Hãy biểu diễn thứ tự bằng comparator rõ ràng, kiểm soát object graph bằng immutability hoặc defensive copy, và xác minh semantics của adapter/converter bằng test. Cách đó giúp hành vi của Spring Data KeyValue ổn định hơn khi dữ liệu, tải đồng thời hoặc implementation lưu trữ thay đổi.
