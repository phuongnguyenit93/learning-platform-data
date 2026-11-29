# Phạm vi nguyên tử của một thao tác và chuỗi đọc–sửa–ghi

Khi nhiều request cùng truy cập một entity trong Spring Data KeyValue, việc adapter dùng một cấu trúc Map an toàn cho nhiều luồng không có nghĩa mọi thao tác nghiệp vụ đều nguyên tử. Cần phân biệt một thao tác đơn lẻ trên Map với chuỗi đọc entity, thay đổi trạng thái rồi ghi entity trở lại. Chuỗi nhiều bước này có thể bị xen kẽ với một request khác và gây mất cập nhật (*lost update*).

Với Map adapter dùng `ConcurrentHashMap`, các thao tác Map đơn lẻ có những bảo đảm đồng thời theo hợp đồng của `ConcurrentHashMap`. Tuy nhiên, `KeyValueTemplate` hoặc repository có thể cần phối hợp nhiều bước để ánh xạ entity, xác định keyspace, đọc hoặc ghi value. Đặc biệt, quy trình `findById → sửa object → update/save` gồm nhiều lời gọi riêng biệt. Không nên coi toàn bộ quy trình là một thao tác nguyên tử nếu adapter không cung cấp cơ chế phối hợp rõ ràng.

## 1. Bốn khái niệm cần phân biệt

Các thuộc tính sau thường bị gọi chung là “thread-safe”, nhưng chúng mô tả những vấn đề khác nhau:

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Thread safety | Nhiều luồng truy cập cấu trúc hoặc object có làm hỏng trạng thái nội bộ không? | `ConcurrentHashMap` hỗ trợ truy cập đồng thời theo hợp đồng của nó |
| Atomicity | Một thao tác có thể bị quan sát ở trạng thái nửa chừng không? | `put(key, value)` là thao tác đơn trên Map concurrent |
| Isolation | Các thao tác đồng thời có nhìn thấy trạng thái trung gian hoặc ghi đè nhau không? | Hai request cùng đọc một phiên bản entity rồi ghi lại |
| Durability | Dữ liệu có còn sau khi tiến trình hoặc máy chủ dừng không? | Map trong JVM thường mất khi tiến trình kết thúc |

Một cấu trúc dữ liệu thread-safe không tự cung cấp transaction, isolation hoặc durability. Tương tự, một thao tác nguyên tử trên Map không làm cho toàn bộ use case gồm nhiều thao tác trở thành nguyên tử.

## 2. Địa chỉ dữ liệu trong Spring Data KeyValue

Entity được định vị bằng cặp keyspace và ID. Ví dụ:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("accounts")
public class Account {

    @Id
    private String id;

    private long balance;

    protected Account() {
    }

    public Account(String id, long balance) {
        this.id = id;
        this.balance = balance;
    }

    public String getId() { return id; }
    public long getBalance() { return balance; }

    public void debit(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount phải lớn hơn 0");
        }
        if (balance < amount) {
            throw new IllegalStateException("Số dư không đủ");
        }
        balance -= amount;
    }
}
```

Với Map adapter, có thể hình dung store theo hai cấp:

```text
Map bao ngoài
  "accounts" -> Map bên trong
                  "acc-101" -> Account(balance=100)
                  "acc-102" -> Account(balance=250)
```

Map bao ngoài định vị keyspace; Map con định vị entity bằng ID. Kiểu Map cụ thể và cách adapter quản lý value phụ thuộc cấu hình. `@KeySpace` và `@Id` xác định địa chỉ logic, không tự đưa ra bảo đảm đồng thời cho các thao tác trên entity.

## 3. Phạm vi nguyên tử của một thao tác Map

Với một Map thông thường như `HashMap`, truy cập ghi đồng thời từ nhiều luồng mà không có đồng bộ phù hợp có thể gây race condition hoặc làm hỏng trạng thái nội bộ. Map adapter thường dùng `ConcurrentHashMap` làm cấu trúc mặc định để hỗ trợ truy cập đồng thời ở cấp Map.

Ví dụ một thao tác đơn:

```java
ConcurrentHashMap<String, Integer> counters = new ConcurrentHashMap<>();

counters.put("requests", 1);
Integer current = counters.get("requests");
counters.remove("requests");
```

Các phương thức đơn lẻ như `get`, `put` và `remove` có bảo đảm đồng thời theo tài liệu của `ConcurrentHashMap`. Với thao tác đọc–cập nhật giá trị dựa trên giá trị hiện tại, Map còn cung cấp các primitive như `compute` hoặc `merge`:

```java
counters.merge("requests", 1, Integer::sum);
```

`merge` thực hiện cập nhật cho một key theo hợp đồng nguyên tử của `ConcurrentHashMap`. Nhưng điều đó chỉ áp dụng cho thao tác trên Map cụ thể và key đó. Nó không tự biến việc tải một `Account`, kiểm tra số dư, thay đổi object rồi lưu lại qua repository thành một giao dịch nguyên tử.

Ngoài ra, không nên giả định mọi `KeyValueAdapter` đều dùng `ConcurrentHashMap` hoặc cung cấp chính xác các bảo đảm giống nhau. Cần xác minh loại adapter và hợp đồng của phiên bản đang sử dụng.

## 4. Một lời gọi template không đồng nghĩa một giao dịch

Ứng dụng thường thao tác qua `KeyValueTemplate` hoặc repository:

```java
Account account = template.findById("acc-101", Account.class);
account.debit(10);
template.update(account);
```

Về mặt nghiệp vụ, đây là một chuỗi:

1. Đọc value hiện tại từ keyspace `accounts` theo ID `acc-101`.
2. Kiểm tra điều kiện và thay đổi object trong bộ nhớ của luồng hiện tại.
3. Ghi object sau thay đổi trở lại cùng địa chỉ.

Giữa bước 1 và bước 3, một request khác có thể đọc và ghi cùng entity. Nếu adapter không cung cấp khóa, compare-and-set, version check hoặc transaction bao trọn chuỗi, hai request có thể cùng dựa trên một snapshot cũ.

Một method Java duy nhất hoặc một lời gọi repository duy nhất cũng không đủ để suy ra atomicity. Điều quan trọng là hợp đồng của adapter/backend và phạm vi thao tác mà nó bảo vệ.

## 5. Lost update khi hai request cùng đọc–sửa–ghi

Giả sử số dư ban đầu của `acc-101` là 100. Hai request đồng thời muốn trừ 10:

```text
Thời điểm   Request A                 Request B                 Store
---------   -----------------------   -----------------------   --------
T1          đọc balance = 100                                   100
T2                                    đọc balance = 100          100
T3          tính balance = 90                                    100
T4                                    tính balance = 90          100
T5          ghi balance = 90                                     90
T6                                    ghi balance = 90           90
```

Kết quả cuối là 90, trong khi hai lần trừ 10 đáng lẽ tạo ra số dư 80. Cả hai request đều ghi thành công, nhưng cập nhật của request thứ hai đã ghi đè kết quả của request thứ nhất. Đây là lost update.

Vấn đề vẫn có thể xảy ra khi hai request thay đổi hai thuộc tính khác nhau. Nếu cả hai tải cùng một entity, request A đổi email rồi ghi toàn bộ object; request B đổi phone trên bản cũ rồi ghi lại toàn bộ object, thao tác của B có thể khôi phục email về giá trị cũ.

## 6. Sơ đồ chuỗi đọc–sửa–ghi có thể bị xen kẽ

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant S as KeyValue store
    A->>S: read(id) -> version 1, value 100
    B->>S: read(id) -> version 1, value 100
    A->>A: subtract 10 -> 90
    B->>B: subtract 10 -> 90
    A->>S: write(value 90)
    B->>S: write(value 90)
    Note over S: Final value 90, one update is lost
```

Map có thể vẫn hoạt động đúng ở cấp cấu trúc: hai lần `put` đều hợp lệ và không làm hỏng Map. Lỗi nằm ở tính nguyên tử của quy trình nghiệp vụ, vì hai lần ghi được tính từ cùng một trạng thái cũ.

## 7. Khóa ở tầng ứng dụng

Với một ứng dụng chạy trong một JVM, có thể tuần tự hóa cập nhật cùng ID bằng khóa ở tầng service:

```java
public class AccountService {

    private final KeyValueTemplate template;
    private final ConcurrentHashMap<String, Object> locks = new ConcurrentHashMap<>();

    public AccountService(KeyValueTemplate template) {
        this.template = template;
    }

    public void debit(String accountId, long amount) {
        Object lock = locks.computeIfAbsent(accountId, ignored -> new Object());

        synchronized (lock) {
            Account account = template.findById(accountId, Account.class);
            if (account == null) {
                throw new IllegalArgumentException("Không tìm thấy tài khoản");
            }

            account.debit(amount);
            template.update(account);
        }
    }
}
```

Khóa theo ID cho phép các lời gọi `debit` trong cùng service instance tuần tự hóa thao tác trên cùng tài khoản, miễn là mọi đường ghi liên quan đều dùng cùng cơ chế khóa.

Đây là biện pháp ở phạm vi tiến trình. Nó không bảo vệ trước:

- Một instance service khác có lock object riêng.
- Một JVM khác hoặc một ứng dụng khác ghi trực tiếp vào cùng backend.
- Một đường code cập nhật cùng ID nhưng không lấy lock.
- Việc tiến trình dừng giữa chuỗi đọc–ghi.

Map `locks` cũng cần chính sách quản lý vòng đời để tránh tăng vô hạn khi ID rất nhiều. Với hệ thống nhiều instance, khóa cục bộ không thay thế được cơ chế đồng bộ phân tán hoặc primitive nguyên tử ở backend.

## 8. Optimistic locking và compare-and-set

Optimistic locking cho phép nhiều request đọc cùng dữ liệu, nhưng chỉ chấp nhận một lần ghi nếu phiên bản hiện tại vẫn khớp với phiên bản mà request đã đọc.

Ví dụ logic:

```text
Entity được đọc: version = 7, balance = 100

Request A yêu cầu ghi nếu version vẫn là 7:
  CAS(id, expectedVersion=7, newValue=balance 90, newVersion=8)
  -> thành công

Request B cũng yêu cầu ghi nếu version vẫn là 7:
  CAS(id, expectedVersion=7, newValue=balance 90, newVersion=8)
  -> thất bại vì version hiện tại đã là 8
```

Điểm cốt lõi là kiểm tra version và ghi value phải được thực hiện như một thao tác nguyên tử ở adapter/backend. Nếu ứng dụng chỉ đọc version, so sánh trong Java rồi gọi `update` thông thường, một request khác vẫn có thể chen vào giữa bước kiểm tra và ghi.

Spring Data có annotation `@Version` trong mô hình mapping, nhưng không nên mặc định mọi KeyValue adapter hoặc mọi cấu hình đều thực thi optimistic locking giống nhau. Hãy xác minh adapter cụ thể có hỗ trợ version check khi ghi và kiểm thử tình huống hai request cùng dùng một version. Nếu không có primitive conditional write, cần triển khai ở adapter/backend hoặc chọn chiến lược đồng bộ khác.

## 9. Atomic update do backend cung cấp

Một số backend có primitive cập nhật nguyên tử theo key, chẳng hạn tăng một counter, thay một field hoặc chạy một lệnh compare-and-set. Nếu use case phù hợp, dùng primitive đó có thể tránh tải toàn bộ entity về ứng dụng.

Ví dụ khái niệm cho counter:

```text
atomicIncrement("metrics", "requests", 1)
```

Lệnh này chỉ là minh họa hợp đồng mong muốn; nó không phải API chung được bảo đảm của `KeyValueTemplate`. Muốn dùng, adapter phải cung cấp thao tác tương ứng hoặc ứng dụng phải gọi API riêng của backend qua một abstraction có kiểm soát.

Khi mở rộng adapter, cần làm rõ:

- Phạm vi atomicity: một key, một entity hay nhiều key?
- Giá trị trả về: giá trị mới, giá trị cũ hay trạng thái thành công?
- Điều kiện thất bại: version không khớp, key không tồn tại hay backend lỗi?
- Retry: lệnh có idempotent không, có thể chạy lại an toàn không?
- Tính nhất quán: kết quả có được các instance khác nhìn thấy ngay không?

## 10. Transaction và phạm vi nhiều key

Transaction có thể bảo vệ một nhóm thao tác nếu backend, adapter và transaction manager cùng hỗ trợ. Không phải mọi KeyValue adapter đều hỗ trợ transaction, và không nên giả định `@Transactional` tự làm Map trong JVM trở thành transactional store.

Khi một use case cập nhật nhiều entity hoặc nhiều keyspace, cần xác minh:

1. Adapter có tham gia transaction manager đang cấu hình không?
2. Transaction có bao phủ tất cả keyspace liên quan không?
3. Rollback có hoàn tác các thay đổi đã thực hiện không?
4. Side effect bên ngoài như gửi email hoặc gọi HTTP có nằm trong transaction không? Thông thường chúng không tự rollback cùng store.
5. Mức cô lập có ngăn lost update hoặc chỉ bảo đảm atomic commit không?

Atomic commit và isolation là hai thuộc tính khác nhau. Một transaction có thể commit toàn bộ thao tác nhưng vẫn cần isolation/version check để giải quyết xung đột cập nhật đồng thời.

## 11. Mutable object và chia sẻ tham chiếu

Thread-safe Map không làm cho object được lưu bên trong tự động thread-safe. Map có thể bảo vệ thao tác thay thế entry, nhưng nếu value là một object mutable và nhiều luồng cùng giữ tham chiếu tới object đó, việc thay đổi field có thể xảy ra ngoài các thao tác Map.

Ví dụ:

```java
Account account = template.findById("acc-101", Account.class);

// Hai luồng cùng giữ tham chiếu tới account và thay đổi balance.
account.debit(10);
```

Nếu adapter giữ object reference trực tiếp trong Map, thay đổi object có thể được nhìn thấy qua cùng tham chiếu trước cả khi gọi `update`. Adapter khác có thể chuyển đổi/tuần tự hóa object và có hành vi khác. Vì vậy, không nên dựa vào việc mutation trên object trong bộ nhớ sẽ tự động được đồng bộ hoặc lưu bền.

Một thiết kế dễ kiểm soát hơn là:

- Giữ entity immutable nếu mô hình phù hợp.
- Tạo bản sao khi đọc/chỉnh sửa nếu adapter trả về shared reference.
- Chỉ ghi trạng thái mới qua một đường cập nhật có kiểm soát.
- Không chia sẻ mutable entity giữa nhiều thread hoặc request.
- Dùng version/lock/atomic command để xử lý xung đột ở cấp lưu trữ.

## 12. Map trong JVM và nhiều instance

Map adapter thường giữ dữ liệu trong bộ nhớ của tiến trình. Điều này có hai hệ quả quan trọng với truy cập đồng thời:

- `ConcurrentHashMap` chỉ điều phối các thread cùng truy cập một Map instance; nó không đồng bộ dữ liệu giữa các JVM.
- Hai instance ứng dụng có hai Map riêng, nên mỗi instance có thể nhìn thấy trạng thái khác nhau.

Ngay cả khi mỗi JVM đều khóa cập nhật nội bộ, hai JVM vẫn có thể cùng đọc và ghi một bản sao dữ liệu khác nhau nếu không dùng backend chung có cơ chế đồng bộ. Vì vậy, Map adapter phù hợp cho demo, test hoặc dữ liệu tạm trong một tiến trình; nó không thay thế kho lưu trữ dùng chung cho hệ thống nhiều instance.

Thread safety cũng không liên quan đến durability: dữ liệu trong Map có thể được truy cập an toàn giữa các thread nhưng vẫn mất khi tiến trình dừng.

## 13. Kiểm thử lost update và cơ chế bảo vệ

Kiểm thử đồng thời nên cố định điểm xen kẽ để tái hiện lỗi một cách đáng tin cậy, thay vì chỉ chạy nhiều thread rồi hy vọng race condition xuất hiện.

Một cách tiếp cận là dùng hai latch để buộc hai luồng cùng đọc trước khi cho phép ghi:

```java
import java.util.concurrent.CountDownLatch;

CountDownLatch bothRead = new CountDownLatch(2);
CountDownLatch allowWrite = new CountDownLatch(1);

// Trong mỗi worker:
Account account = template.findById("acc-101", Account.class);
bothRead.countDown();
bothRead.await();
allowWrite.await();
account.debit(10);
template.update(account);
```

Test điều phối hai worker để cả hai cùng tải snapshot ban đầu, sau đó mới cho phép ghi. Với cách cập nhật không có bảo vệ, test có thể chứng minh rằng một lần trừ bị mất. Khi áp dụng lock hoặc conditional write, test nên xác minh kết quả cuối và số thao tác bị từ chối/retry.

Đây là đoạn minh họa phần đồng bộ trong test; mã hoàn chỉnh cần xử lý exception, shutdown executor và timeout cho latch để tránh test treo khi có lỗi.

Các trường hợp cần kiểm tra:

1. Nhiều thread cập nhật cùng một ID.
2. Nhiều thread cập nhật các ID khác nhau.
3. Hai cập nhật cùng version: chỉ một conditional write được chấp nhận.
4. Retry sau xung đột không lặp side effect ngoài ý muốn.
5. Các đường ghi khác nhau có cùng tuân thủ một chính sách đồng bộ.
6. Chạy với adapter thực tế, không chỉ với một Map giả lập.

## 14. Chọn chiến lược theo phạm vi bảo vệ

| Chiến lược | Phạm vi thường bảo vệ | Phù hợp khi | Giới hạn chính |
|---|---|---|---|
| Thao tác Map đơn (`put`, `merge`, `compute`) | Một key trong một Map instance | Counter hoặc thay thế entry đơn giản | Không bao trùm logic nhiều bước/entity |
| `synchronized`/lock cục bộ | Các thread dùng chung lock trong một JVM | Ứng dụng đơn instance, mọi writer cùng tuân thủ | Không bảo vệ nhiều JVM hoặc writer ngoài |
| Optimistic locking/CAS | Một entity/key nếu backend có conditional write | Xung đột ít, muốn phát hiện cập nhật cũ | Cần primitive kiểm tra và ghi nguyên tử |
| Atomic command của backend | Phạm vi do backend định nghĩa | Một phép biến đổi có primitive chuyên dụng | Phụ thuộc backend và adapter |
| Transaction | Nhóm thao tác trong phạm vi transaction manager | Nhiều thay đổi cần commit/rollback cùng nhau | Không phải adapter nào cũng hỗ trợ; isolation cần xác minh |
| Single-writer/queue | Các lệnh được xử lý tuần tự trong một luồng/partition | Muốn tuần tự hóa cập nhật theo key | Cần quản lý hàng đợi, lỗi và throughput |

Không có một lựa chọn đúng cho mọi trường hợp. Hãy bắt đầu từ bất biến nghiệp vụ cần bảo vệ, số instance triển khai, tần suất xung đột và khả năng thực tế của adapter/backend.

## 15. Những nhầm lẫn thường gặp

**`ConcurrentHashMap` đồng nghĩa toàn bộ thao tác entity là nguyên tử.** Nó chỉ bảo vệ thao tác Map theo hợp đồng của lớp; read–modify–write vẫn gồm nhiều bước.

**Một method service là một transaction.** Ranh giới method Java không tự tạo atomicity hoặc rollback.

**Hai request thay đổi hai field khác nhau thì không thể xung đột.** Nếu mỗi request ghi lại toàn entity từ snapshot cũ, chúng vẫn có thể ghi đè field của nhau.

**Dùng `synchronized` là đủ cho hệ thống nhiều instance.** Monitor chỉ có hiệu lực với các thread chia sẻ cùng object lock trong một JVM.

**Kiểm tra version rồi gọi `update` là optimistic locking.** Nếu kiểm tra và ghi không nguyên tử, request khác vẫn có thể chen giữa hai bước.

**`@Transactional` luôn bảo vệ Map adapter.** Transaction chỉ hoạt động khi store/adapter tham gia transaction manager phù hợp.

**Map thread-safe thì value cũng thread-safe.** Object mutable được lưu trong Map có thể vẫn bị nhiều thread sửa đồng thời.

## 16. Checklist thiết kế truy cập đồng thời

- Đã xác định bất biến nghiệp vụ nào phải được bảo vệ.
- Đã phân biệt thao tác Map đơn lẻ với chuỗi đọc–sửa–ghi.
- Đã kiểm tra loại Map và adapter thực tế.
- Không chia sẻ mutable entity giữa nhiều thread nếu không có cơ chế đồng bộ.
- Nếu dùng lock cục bộ, mọi writer cùng ID đều phải dùng chung lock.
- Nếu chạy nhiều instance, không dựa vào lock trong một JVM.
- Nếu dùng version/CAS, kiểm tra và ghi phải là một thao tác nguyên tử.
- Nếu dùng transaction, xác minh adapter và transaction manager thực sự tham gia.
- Có chiến lược xử lý conflict, retry và idempotency.
- Có kiểm thử đồng thời tái hiện lost update trên adapter mục tiêu.
- Đã đánh giá riêng thread safety, atomicity, isolation và durability.

Phạm vi nguyên tử phải được xác định ở đúng tầng thực thi. Một thao tác Map đơn lẻ có thể được bảo vệ bởi `ConcurrentHashMap`, nhưng chuỗi đọc–sửa–ghi entity qua `KeyValueTemplate` hoặc repository vẫn có thể bị xen kẽ. Muốn bảo vệ bất biến nghiệp vụ, cần dùng cơ chế đồng bộ hoặc conditional update có phạm vi phù hợp với adapter và mô hình triển khai.
