# Mất cập nhật khi nhiều luồng cùng sửa một đối tượng

Khi nhiều luồng cùng đọc rồi cập nhật một entity, mỗi thao tác riêng lẻ có thể hoàn tất bình thường nhưng kết quả cuối vẫn sai. Tình huống này gọi là **lost update** (mất cập nhật): một lần ghi dựa trên dữ liệu cũ ghi đè kết quả mà luồng khác vừa lưu.

Với Spring Data KeyValue, repository và `KeyValueTemplate` cung cấp API đọc/ghi entity qua adapter. Việc dùng một Map có hỗ trợ truy cập đồng thời có thể bảo vệ cấu trúc Map trước một số thao tác cạnh tranh, nhưng không tự biến chuỗi đọc–sửa–ghi thành một thao tác nguyên tử. Muốn tránh lost update, ứng dụng cần chọn cơ chế đồng bộ phù hợp với phạm vi chạy và bảo đảm của adapter/backend.

## Lost update xảy ra như thế nào?

Giả sử kho hàng có một sản phẩm với số lượng ban đầu là 10. Hai yêu cầu đồng thời muốn trừ hàng:

- Luồng A trừ 2 sản phẩm.
- Luồng B trừ 3 sản phẩm.

Nếu hai luồng cùng đọc giá trị 10 trước khi luồng nào ghi lại, trình tự có thể xảy ra như sau:

| Thời điểm | Luồng A | Luồng B | Giá trị đang lưu |
|---|---|---|---:|
| 1 | Đọc quantity = 10 |  | 10 |
| 2 |  | Đọc quantity = 10 | 10 |
| 3 | Tính 10 - 2 = 8 |  | 10 |
| 4 |  | Tính 10 - 3 = 7 | 10 |
| 5 | Ghi quantity = 8 |  | 8 |
| 6 |  | Ghi quantity = 7 | 7 |

Kết quả cuối là 7, trong khi kết quả nghiệp vụ đúng phải là 5. Cập nhật của luồng A đã bị lần ghi của luồng B ghi đè.

~~~mermaid
sequenceDiagram
    participant A as Luồng A
    participant S as KeyValue store
    participant B as Luồng B
    A->>S: Đọc quantity = 10
    B->>S: Đọc quantity = 10
    A->>A: Tính 10 - 2 = 8
    B->>B: Tính 10 - 3 = 7
    A->>S: Ghi quantity = 8
    B->>S: Ghi quantity = 7
    Note over S: Kết quả 7; cập nhật của A bị mất
~~~

Đây là lỗi ở cấp nghiệp vụ, không nhất thiết là lỗi ghi dữ liệu của Map. Cả hai lần ghi đều có thể thành công theo hợp đồng của API, nhưng ứng dụng đã không phối hợp các thao tác dựa trên cùng một phiên bản dữ liệu.

## Phân biệt an toàn cấu trúc Map và an toàn thao tác nghiệp vụ

Hai khái niệm này thường bị nhầm lẫn:

| Khái niệm | Điều được bảo vệ | Điều không tự được bảo vệ |
|---|---|---|
| Thread-safe Map | Cấu trúc Map và các thao tác đơn lẻ theo hợp đồng implementation | Chuỗi đọc entity, tính giá trị mới rồi ghi lại |
| Atomic operation theo key | Một thao tác cập nhật key được thực hiện như một đơn vị nguyên tử | Quy tắc nghiệp vụ liên quan đến nhiều key |
| Lock quanh read-modify-write | Các luồng cùng tuân thủ lock không chen vào cùng đoạn cập nhật | Writer bỏ qua lock hoặc instance khác không dùng chung lock |
| Optimistic concurrency | Phát hiện một bản ghi đã đổi kể từ lúc đọc nếu backend hỗ trợ kiểm tra nguyên tử | Tự động giải quyết xung đột hoặc transaction nhiều key |
| Transaction | Nhóm thao tác được backend bảo đảm theo hợp đồng transaction | Bảo đảm không được backend cung cấp hoặc không nằm trong transaction |

Ví dụ, `ConcurrentHashMap` hỗ trợ thao tác đồng thời trên map tốt hơn `HashMap`, nhưng đoạn mã sau vẫn có thể mất cập nhật:

~~~java
Inventory current = map.get(id);
Inventory changed = current.decrease(2);
map.put(id, changed);
~~~

Giữa `get` và `put`, một luồng khác có thể đọc cùng giá trị cũ và ghi một kết quả khác. Thread safety của từng lời gọi không làm cho cả chuỗi trở thành nguyên tử.

Với `MapKeyValueAdapter`, cần phân biệt khả năng đồng thời của Map nền với ngữ nghĩa của các thao tác thông qua `KeyValueTemplate`. Adapter hoặc Map nền có thể bảo vệ thao tác truy cập cấu trúc, nhưng ứng dụng không nên mặc định rằng `findById` cộng với thay đổi object và `update` được khóa như một đơn vị. Hãy kiểm tra implementation và phiên bản đang dùng trước khi dựa vào một bảo đảm cụ thể.

## Vì sao read-modify-write dễ mất cập nhật?

Một luồng thường thực hiện ba bước:

1. **Read:** lấy entity hiện tại từ kho.
2. **Modify:** tính trạng thái mới trong bộ nhớ.
3. **Write:** ghi entity đã thay đổi trở lại kho.

Nếu hai luồng chạy ba bước này xen kẽ, cả hai có thể tính từ cùng một trạng thái cũ. Lần ghi sau cùng có thể thay thế toàn bộ object hoặc value trước đó, kể cả những trường mà luồng ghi sau không chủ ý thay đổi.

Vấn đề còn có thể xuất hiện khi hai luồng cập nhật hai thuộc tính khác nhau của cùng entity. Nếu mỗi luồng đọc một bản sao đầy đủ rồi ghi lại toàn bộ object, lần ghi sau có thể làm mất thay đổi thuộc tính mà luồng kia vừa thực hiện.

Với object mutable được giữ trong bộ nhớ, việc nhiều luồng cùng giữ tham chiếu đến một instance còn có thể dẫn đến data race ngay khi thay đổi field, trước cả lúc gọi `update`. Không nên dùng việc chia sẻ một object reference như cơ chế đồng bộ.

## Cách 1: Khóa quanh toàn bộ thao tác read-modify-write

Nếu ứng dụng chạy trong một JVM và mọi cập nhật cho một ID đều đi qua cùng service, có thể dùng lock theo ID. Lock phải bao trùm cả đọc, tính toán và ghi:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;
import java.util.stream.IntStream;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {

    private final KeyValueOperations operations;

    private final Lock[] locks = IntStream.range(0, 64)
            .mapToObj(index -> new ReentrantLock())
            .toArray(Lock[]::new);

    public InventoryService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Inventory decrease(String id, int amount) {
        Lock lock = locks[Math.floorMod(id.hashCode(), locks.length)];
        lock.lock();

        try {
            Inventory current = operations.findById(id, Inventory.class);

            if (current == null) {
                throw new IllegalArgumentException("Inventory not found: " + id);
            }

            Inventory changed = current.decrease(amount);
            operations.update(changed);
            return changed;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Ví dụ dùng một mảng lock cố định (striped locks). Nhiều ID có thể dùng chung một lock nếu hash rơi vào cùng stripe; điều này làm giảm mức song song nhưng tránh phải giữ một lock object cho từng ID. Cần kiểm tra ID và số lượng đầu vào, đồng thời bảo đảm tất cả luồng cập nhật cùng một ID đều đi qua cùng cơ chế khóa.

Lock trong ví dụ chỉ có hiệu lực trong một tiến trình. Nếu ứng dụng có nhiều instance, mỗi instance có mảng lock riêng; hai instance vẫn có thể cùng đọc và ghi một key. Trong trường hợp đó cần cơ chế phối hợp ở backend hoặc distributed lock được thiết kế đúng.

## Cách 2: Dùng thao tác nguyên tử theo key

Nếu đang thao tác trực tiếp với `ConcurrentMap`, phương thức như `compute` có thể thực hiện việc đọc value hiện tại, tính value mới và thay thế entry theo một thao tác nguyên tử trên key:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

ConcurrentMap<String, Inventory> inventories = new ConcurrentHashMap<>();

inventories.compute(productId, (id, current) -> {
    if (current == null) {
        throw new IllegalArgumentException("Inventory not found: " + id);
    }

    return current.decrease(amount);
});
~~~

Để cách này an toàn và dễ hiểu, `Inventory.decrease` nên trả về một object mới thay vì sửa object mutable đang được chia sẻ. Phép `compute` của `ConcurrentHashMap` điều phối cập nhật mapping cho key đó; nó không biến các thao tác ở một `KeyValueTemplate` riêng biệt thành một API `compute`.

`KeyValueOperations` không cung cấp một hợp đồng chung cho mọi adapter về thao tác read-modify-write nguyên tử. Nếu cần dùng atomic update, hãy kiểm tra backend có API tương ứng hay không và tích hợp qua adapter hoặc repository extension phù hợp. Không truy cập Map nội bộ của adapter bằng reflection hoặc giả định cấu trúc nội bộ là API công khai.

## Cách 3: Optimistic concurrency với version

Khi xung đột không thường xuyên, có thể dùng optimistic concurrency: mỗi entity mang một version; khi đọc, ứng dụng ghi nhớ version hiện tại; lúc cập nhật, backend chỉ chấp nhận ghi nếu version vẫn bằng giá trị đã đọc.

Quy trình khái quát:

1. Đọc entity với version (v).
2. Tính entity mới và version (v+1).
3. Yêu cầu backend thay thế value chỉ khi version lưu trữ vẫn là (v).
4. Nếu version đã đổi, từ chối cập nhật và trả conflict.
5. Ứng dụng đọc lại, tính lại hoặc yêu cầu caller xử lý xung đột.

~~~text
replaceIfVersionMatches(
    keyspace = "inventories",
    id = "SKU-42",
    expectedVersion = 7,
    newValue = Inventory(quantity = 5, version = 8)
)
~~~

Đây là pseudocode mô tả hợp đồng mong muốn, không phải tên một phương thức chuẩn của `KeyValueOperations`. Backend phải thực hiện kiểm tra version và ghi mới trong cùng một thao tác nguyên tử. Nếu chỉ đọc version ở ứng dụng rồi gọi `update` thông thường, hai luồng vẫn có thể cùng vượt qua kiểm tra và gây lost update.

Spring Data có annotation `@Version` cho metadata phiên bản, nhưng không nên mặc định mọi `KeyValueAdapter` đều thực thi optimistic locking chỉ vì entity có annotation này. Hãy xác minh tài liệu và implementation của adapter cụ thể, bao gồm loại exception khi version xung đột và liệu kiểm tra có nguyên tử ở backend hay không.

## Cách 4: Pessimistic lock hoặc tuần tự hóa cập nhật

Với dữ liệu có tranh chấp cao hoặc invariant nghiệp vụ nghiêm ngặt, có thể cần khóa ở backend hoặc tuần tự hóa mọi lệnh thay đổi:

- **Distributed lock:** các instance cùng xin một khóa theo key từ một hệ thống khóa dùng chung. Cần có lease/timeout, xử lý instance chết và fencing token nếu thao tác cũ có thể tiếp tục sau khi lease hết hạn.
- **Backend transaction/row lock:** nếu backend hỗ trợ transaction và khóa bản ghi, thực hiện đọc, kiểm tra và ghi trong cùng transaction.
- **Single-writer/queue:** đưa các lệnh cập nhật cùng một key qua một hàng đợi hoặc worker duy nhất để xử lý theo thứ tự.

Không phải mọi kho key-value đều hỗ trợ transaction, khóa hoặc compare-and-set. `KeyValueTemplate` là abstraction truy cập dữ liệu; nó không tự cung cấp các bảo đảm phân tán mà backend không có.

## Chọn cơ chế theo môi trường

| Tình huống | Cơ chế có thể phù hợp | Giới hạn cần nhớ |
|---|---|---|
| Một JVM, tất cả cập nhật đi qua một service | Lock theo ID hoặc striped lock | Không bảo vệ writer bỏ qua service |
| Một key trong ConcurrentMap và cập nhật đơn giản | `compute` hoặc thao tác atomic tương đương | Chỉ nguyên tử theo phạm vi key và implementation |
| Nhiều instance, xung đột ít | Optimistic version/CAS ở backend | Backend phải kiểm tra và ghi nguyên tử |
| Nhiều instance, xung đột cao | Distributed lock hoặc single-writer | Cần xử lý lease, timeout, failover và thứ tự |
| Nhiều thay đổi cần cùng thành công/thất bại | Transaction do backend hỗ trợ | Không suy ra transaction từ API repository/template |

Nếu dữ liệu chỉ dùng trong một tiến trình và có thể tái tạo, Map adapter có thể đủ cho ví dụ hoặc thử nghiệm. Nếu nhiều instance cùng cập nhật dữ liệu nghiệp vụ, Map riêng trong từng tiến trình không phải kho chia sẻ; cần backend tập trung hoặc cơ chế đồng bộ phân tán.

## Những điều cần tránh

1. Không giả định `ConcurrentHashMap` làm cho mọi chuỗi `get`–sửa–`put` trở nên nguyên tử.
2. Không giữ một entity mutable rồi cho nhiều luồng cùng thay đổi field mà không đồng bộ.
3. Không chỉ khóa bước ghi; lock phải bao trùm cả lần đọc và tính toán nếu dùng read-modify-write.
4. Không dùng `synchronized` hoặc `ReentrantLock` cục bộ để bảo vệ dữ liệu được nhiều JVM cùng truy cập.
5. Không tự xây optimistic locking bằng hai lời gọi riêng biệt (đọc version rồi ghi) nếu backend không có conditional write nguyên tử.
6. Không tự động retry vô hạn khi xung đột; retry cần giới hạn, backoff và bảo đảm thao tác có thể tính lại an toàn.
7. Không giả định `@Version` được mọi adapter thực thi giống nhau.

Đặc biệt, retry một lệnh trừ hàng cần tính lại từ giá trị mới nhất. Không gửi lại một object đã tính từ snapshot cũ, nếu không retry vẫn có thể ghi đè dữ liệu mới.

## Kiểm thử lost update

Kiểm thử concurrency cần chủ động tạo ra interleaving để tái hiện lỗi. Một cách là dùng hai thread và barrier/latch để buộc cả hai đọc cùng một giá trị ban đầu trước khi cho phép ghi. Sau đó xác minh kết quả cuối bằng tổng các thay đổi nghiệp vụ.

Với ví dụ số lượng ban đầu 10, hai thao tác trừ 2 và 3 phải cho kết quả 5 nếu cả hai được áp dụng. Nếu kết quả là 7 hoặc 8, ít nhất một cập nhật đã bị mất.

Các kịch bản nên kiểm tra:

- Hai luồng cùng sửa một ID.
- Hai luồng sửa hai ID khác nhau để xác nhận khóa không chặn toàn bộ kho không cần thiết.
- Một luồng đọc trong khi luồng khác cập nhật.
- Một writer bỏ qua service lock để xác nhận giới hạn của khóa cục bộ.
- Hai instance cùng cập nhật nếu môi trường triển khai có nhiều replica.
- Optimistic conflict và số lần retry tối đa.
- Lỗi xảy ra giữa lúc tính toán và ghi.

Ngoài giá trị cuối, hãy kiểm tra invariant nghiệp vụ, ví dụ số lượng không âm hoặc số dư không bị trừ hai lần. Một bài kiểm thử chỉ xác nhận phương thức không ném exception chưa đủ chứng minh không mất cập nhật.

## Kết luận

Lost update xảy ra khi nhiều luồng cùng tính toán từ một trạng thái cũ rồi ghi đè kết quả của nhau. Thread-safe Map chỉ bảo vệ các thao tác mà implementation cam kết; nó không tự làm nguyên tử chuỗi read-modify-write qua Repository hoặc `KeyValueTemplate`. Trong một JVM có thể khóa toàn bộ đoạn đọc–sửa–ghi; với thao tác Map trực tiếp có thể dùng atomic per-key operation; khi nhiều instance cùng truy cập cần optimistic CAS, distributed lock, transaction hoặc single-writer mà backend thực sự hỗ trợ. Hãy kiểm thử bằng cách chủ động tạo tranh chấp và xác minh invariant nghiệp vụ.
