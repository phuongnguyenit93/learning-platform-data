# Vẽ luồng điều khiển rồi coi đó là đồ thị phụ thuộc dữ liệu

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt control-flow graph (CFG), data dependency graph (DDG/DFG), call graph và workflow diagram.
- Giải thích vì sao mũi tên “thực hiện tiếp theo” khác với cạnh “giá trị được truyền sang”.
- Nhận diện dependency thật giữa các phép tính và các bước chỉ tình cờ đứng cạnh nhau trong code.
- Chuyển một đoạn code tuần tự thành đồ thị phụ thuộc dữ liệu phù hợp.
- Biểu diễn điều kiện, nhánh, merge và vòng lặp mà không làm mất semantics.
- Phân biệt data dependency, control dependency, ordering dependency và side-effect dependency.
- Tránh tạo dependency giả khiến pipeline mất parallelism.
- Tránh bỏ sót dependency ẩn gây race condition hoặc kết quả không xác định.
- Dùng CompletableFuture để minh họa hai nhánh độc lập và bước ghép kết quả.
- Kiểm tra graph bằng cách đối chiếu input/output, thứ tự side effect và các nhánh điều kiện.

Trong **Dataflow Programming**, graph mô tả phép tính và quan hệ dữ liệu giữa chúng. Một node thường biểu diễn operation; một cạnh biểu diễn giá trị hoặc token mà node nguồn cung cấp cho node đích. Node có thể sẵn sàng chạy khi những input cần thiết đã có và các điều kiện thực thi của nó được đáp ứng.

Một lỗi thiết kế phổ biến là vẽ các bước theo thứ tự xuất hiện trong chương trình rồi gọi sơ đồ đó là dataflow graph. Sơ đồ như vậy thường chỉ mô tả **luồng điều khiển**: bước nào chạy trước, nhánh nào được chọn, chương trình đi tiếp ở đâu. Nó chưa cho biết operation nào cần giá trị do operation nào tạo ra, hai phép tính nào độc lập, hoặc node nào có thể chạy song song.

Hai loại graph có thể cùng mô tả một chương trình và bổ sung cho nhau. CFG trả lời “chương trình có thể chuyển sang block nào tiếp theo?”. DFG trả lời “operation cần những giá trị nào, và giá trị đó đến từ đâu?”. Nhầm hai câu hỏi này có thể làm graph tạo dependency giả, bỏ sót dependency thật hoặc thực thi nhánh sai semantics.

## 1. Phân biệt các loại sơ đồ

| Loại sơ đồ | Node thường biểu diễn | Cạnh thường biểu diễn | Câu hỏi chính |
| --- | --- | --- | --- |
| Control-flow graph (CFG) | Basic block hoặc điểm điều khiển | Chuyển tiếp có thể xảy ra giữa các block | Tiếp theo chương trình có thể chạy ở đâu? |
| Data dependency graph (DDG/DFG) | Phép tính, operator hoặc stage | Giá trị/token được truyền từ producer đến consumer | Operation cần dữ liệu nào và ai tạo ra? |
| Call graph | Hàm hoặc method | Một hàm gọi hàm khác | Code có thể gọi đến đâu? |
| Workflow/process diagram | Bước nghiệp vụ hoặc tác vụ con người/hệ thống | Trình tự hoặc điều kiện quy trình | Quy trình nghiệp vụ diễn ra thế nào? |
| Execution trace | Sự kiện thực tế theo thời gian | Thứ tự sự kiện quan sát được | Lần chạy này đã xảy ra điều gì? |

### 1.1. Control-flow graph

CFG mô tả các basic block và cạnh chuyển điều khiển. Cạnh có thể là:

- Fall-through: chạy tiếp block kế tiếp.
- Conditional branch: đi theo một trong các nhánh tùy điều kiện.
- Unconditional jump: chuyển thẳng đến block khác.
- Loop back-edge: quay lại block trước để lặp.
- Exception edge: chuyển đến handler khi có exception theo mô hình của compiler/runtime.

CFG quan tâm đường đi có thể xảy ra. Nó không nhất thiết ghi mọi giá trị được truyền giữa các phép tính.

### 1.2. Data dependency graph

DFG mô tả operation và dữ liệu đầu vào/đầu ra của chúng. Cạnh thường mang một giá trị, collection, message, token hoặc reference có kiểu.

Ví dụ, phép tính tổng phụ thuộc vào hai giá trị:

```mermaid
flowchart LR
    A["Load price"] --> P["Calculate total"]
    B["Load tax"] --> P
    P --> C["Total"]
```

Hai node Load price và Load tax không phụ thuộc dữ liệu lẫn nhau. Khi không có side effect hoặc giới hạn tài nguyên buộc phải tuần tự, chúng có thể chạy đồng thời. Node Calculate total chỉ sẵn sàng khi nhận đủ hai input.

### 1.3. Call graph không phải dataflow graph

Nếu method A gọi method B, call graph có cạnh A → B. Nhưng cạnh này không nói B nhận giá trị nào từ A, hay hai method khác có thể chạy độc lập. Một call graph có thể mô tả quan hệ cấu trúc code, còn DFG mô tả dependency của một phép tính cụ thể.

### 1.4. Workflow diagram có thể chỉ là trình tự

Sơ đồ “nhận đơn → kiểm tra → tính tiền → gửi email” hữu ích cho nghiệp vụ, nhưng mũi tên có thể chỉ biểu thị thứ tự quy trình. Muốn dùng nó làm DFG, phải xác định dữ liệu nào được truyền qua từng bước và bước nào thật sự cần output của bước trước.

## 2. Ví dụ: code tuần tự không đồng nghĩa dependency tuần tự

Xét đoạn Java:

```java
Customer customer = loadCustomer(customerId);
Inventory inventory = loadInventory(sku);
Quote quote = calculateQuote(customer, inventory);
return quote;
```

Khi đọc theo thứ tự dòng lệnh, ta thấy:

1. Load customer.
2. Load inventory.
3. Calculate quote.

Đó là thứ tự thực thi của đoạn code imperative này. Nhưng quan hệ dữ liệu thực tế là:

- calculateQuote cần customer.
- calculateQuote cần inventory.
- loadCustomer không cần kết quả của loadInventory.
- loadInventory không cần kết quả của loadCustomer.

Nếu hai thao tác đọc nguồn độc lập và có thể chạy đồng thời, DFG có dạng:

```mermaid
flowchart TD
    CID["customerId"] --> LC["loadCustomer"]
    SKU["sku"] --> LI["loadInventory"]
    LC --> C["customer"]
    LI --> I["inventory"]
    C --> CQ["calculateQuote"]
    I --> CQ
    CQ --> Q["quote"]
```

CFG của code tuần tự có thể cho thấy block gọi loadCustomer trước loadInventory, sau đó đến calculateQuote. DFG cho thấy hai phép load chỉ cùng là input của calculateQuote, nên chúng độc lập về dữ liệu.

### 2.1. Khi nào được chạy song song?

Chỉ khi các điều kiện sau được thỏa mãn:

- Không có dependency dữ liệu giữa hai operation.
- Không có side effect yêu cầu thứ tự.
- Không có shared mutable state chưa được đồng bộ.
- Resource downstream đủ khả năng xử lý đồng thời.
- API được gọi hỗ trợ concurrency và có timeout/cancellation phù hợp.

Nếu loadCustomer và loadInventory cùng dùng một transaction/session không thread-safe, hoặc một thao tác phải xảy ra sau thao tác kia vì nghiệp vụ, dependency đó phải được biểu diễn rõ. Không thể kết luận độc lập chỉ từ tham số method.

### 2.2. Dependency giả làm mất parallelism

Nếu vẽ:

```mermaid
flowchart LR
    A["loadCustomer"] --> B["loadInventory"]
    B --> C["calculateQuote"]
```

ta đã khẳng định loadInventory phải chờ loadCustomer. Đây là dependency giả nếu inventory không dùng customer. Scheduler sẽ không có quyền chạy hai thao tác load đồng thời theo graph đó.

### 2.3. Thiếu dependency gây kết quả sai

Nếu vẽ calculateQuote chỉ nhận inventory mà quên cạnh từ customer, graph không thể diễn tả đầy đủ input của phép tính. Runtime có thể chạy node khi chưa có đủ dữ liệu, hoặc người đọc hiểu sai contract của node.

## 3. Cạnh trong DFG phải nói rõ ý nghĩa

Một mũi tên không tự giải thích điều gì. Trước khi gọi một sơ đồ là DFG, hãy xác định cạnh biểu diễn:

- Value dependency: consumer cần giá trị do producer tạo ra.
- Collection/stream dependency: consumer nhận các item do upstream phát.
- Control token: consumer chỉ được kích hoạt khi nhận token điều khiển.
- Ordering constraint: operation phải xảy ra sau operation khác.
- Resource/lifecycle dependency: operation cần resource được tạo hoặc mở trước đó.

Các loại cạnh này có semantics khác nhau. Nếu tất cả đều được vẽ bằng một mũi tên không nhãn, người đọc có thể hiểu sai.

### 3.1. Gắn tên và kiểu cho dữ liệu

Thay vì:

```text
Node A → Node B
```

nên ghi rõ:

```text
loadCustomer ── Customer ──> calculateQuote
loadInventory ── Inventory ──> calculateQuote
```

Tên cạnh giúp thấy consumer cần giá trị nào và có thể kiểm tra kiểu/schema ở boundary.

### 3.2. Phân biệt data dependency và control dependency

Data dependency nói một giá trị được dùng để tính giá trị khác. Control dependency nói một điều kiện quyết định operation nào được thực thi.

Ví dụ:

```java
if (isValid(order)) {
    result = calculate(order);
} else {
    result = reject(order);
}
persist(result);
```

Điều kiện isValid quyết định nhánh nào chạy. Cả calculate và reject đều tạo một giá trị có thể trở thành result, nhưng không nhất thiết cả hai cùng được thực thi.

Một DFG có thể biểu diễn điều kiện bằng predicate/gate/select node hoặc control token. Phải giữ semantics chỉ chạy nhánh được chọn nếu code gốc có lazy branch và side effect.

## 4. Biểu diễn nhánh điều kiện đúng semantics

CFG mô tả nhánh bằng hai cạnh điều khiển từ conditional block:

```mermaid
flowchart TD
    START["Start"] --> CHECK{"isValid?"}
    CHECK -->|true| CALC["calculate"]
    CHECK -->|false| REJECT["reject"]
    CALC --> MERGE["merge result"]
    REJECT --> MERGE
    MERGE --> SAVE["persist"]
```

DFG cần mô tả thêm giá trị:

```mermaid
flowchart TD
    ORDER["order"] --> VALID["isValid"]
    ORDER --> CALC["calculate"]
    ORDER --> REJECT["reject"]
    VALID --> SELECT{"select by predicate"}
    CALC --> SELECT
    REJECT --> SELECT
    SELECT --> RESULT["result"]
    RESULT --> SAVE["persist"]
```

Sơ đồ DFG trên biểu diễn predicate chọn một output. Nó không có nghĩa calculate và reject luôn được chạy đồng thời. Runtime cần một conditional/gating operator hoặc cơ chế lazy branch để chỉ kích hoạt nhánh hợp lệ.

### 4.1. Sai lầm eager evaluation

Nếu viết:

```java
Result accepted = calculate(order);
Result rejected = reject(order);
Result result = isValid(order) ? accepted : rejected;
```

cả calculate và reject đã chạy trước khi chọn result. Nếu reject ghi audit hoặc calculate gọi service tính phí, side effect của nhánh không được chọn vẫn xảy ra.

### 4.2. Giữ branch lazy

Trong CompletableFuture, có thể đợi predicate rồi mới tạo future của nhánh được chọn:

```java
CompletableFuture<Result> result =
    validateAsync(order, executor)
        .thenCompose(valid -> valid
            ? calculateAsync(order, executor)
            : rejectAsync(order, executor));
```

thenCompose callback chỉ tạo/ghép future của nhánh được chọn sau khi validate hoàn tất. Điều này giữ semantics chọn nhánh và tránh chạy nhánh còn lại.

### 4.3. Merge không đồng nghĩa với chạy đồng thời

Hai nhánh có thể là alternative branch, không phải hai nguồn dữ liệu cần chờ cùng lúc. Merge trong CFG/DFG phải nêu rõ:

- Chọn một nhánh theo predicate.
- Chờ cả hai nhánh rồi kết hợp.
- Nhận kết quả đầu tiên thành công.
- Hợp nhất nhiều item từ cả hai stream.

Các kiểu merge này có semantics và failure behavior khác nhau.

## 5. Vòng lặp và feedback không phải cạnh thứ tự đơn giản

Một CFG thường biểu diễn loop bằng back-edge:

```mermaid
flowchart TD
    INIT["initialize"] --> CHECK{"condition?"}
    CHECK -->|true| BODY["loop body"]
    BODY --> UPDATE["update state"]
    UPDATE --> CHECK
    CHECK -->|false| DONE["done"]
```

Với dataflow, cần xác định giá trị state ở vòng lặp sau đến từ đâu. Một phép lặp có thể được biểu diễn bằng feedback edge, iteration operator, loop-carried dependency hoặc state transition.

### 5.1. Loop-carried dependency

Trong:

```java
int total = 0;
for (int value : values) {
    total += value;
}
```

Mỗi lần lặp phụ thuộc vào total của lần trước nếu dùng accumulator tuần tự. Không thể bỏ cạnh dependency này rồi cho mọi phép cộng ghi vào cùng total đồng thời.

Nếu phép cộng có tính associative và state được partition/localize phù hợp, có thể dùng parallel reduction: mỗi partition tính partial sum rồi merge. Đây là một thuật toán khác với shared accumulator tuần tự.

### 5.2. Feedback trong stream graph

Một graph streaming có thể có cycle:

```mermaid
flowchart LR
    SRC["Input stream"] --> PROC["Process"]
    PROC --> OUT["Output"]
    PROC --> FB["Feedback / state"]
    FB --> PROC
```

Cycle cần semantics về buffer, delay, event time, termination và state. Không phải mọi runtime đều cho phép nối cycle trực tiếp; có thể cần feedback operator chuyên dụng.

### 5.3. DAG chỉ là trường hợp phổ biến của computation hữu hạn

Một phép tính hữu hạn, không có feedback thường được biểu diễn bằng DAG để scheduler xác định node sẵn sàng. Nhưng dataflow tổng quát có thể là graph có cycle cho feedback, iterative computation hoặc stream processing. Không nên áp đặt “DFG luôn là DAG” cho mọi hệ thống.

## 6. Side effect tạo dependency không hiển thị qua giá trị

Hai operation có thể không truyền dữ liệu cho nhau nhưng vẫn phải có thứ tự vì side effect:

```java
writeAuditRecord(orderId);
chargePayment(orderId);
```

Nếu nghiệp vụ yêu cầu audit record phải được ghi trước khi charge payment, phải biểu diễn ordering constraint. Nếu không có yêu cầu đó và hai thao tác độc lập, chúng có thể chạy song song nhưng cần xử lý lỗi/compensation.

### 6.1. Shared mutable state

Hai node cùng cập nhật một map, counter hoặc object có thể có hidden dependency. Nếu graph không mô tả state access, scheduler có thể chạy đồng thời và tạo race.

### 6.2. Database transaction/session

Một connection hoặc transaction context có thể không hỗ trợ concurrent use. Hai truy vấn có vẻ độc lập về dữ liệu vẫn có thể phải tuần tự theo giới hạn của client hoặc transaction.

### 6.3. Rate limit và resource limit

Hai API call không phụ thuộc dữ liệu vẫn có thể tranh cùng quota, connection pool hoặc semaphore. Đây là resource dependency, không phải value dependency. Có thể xử lý bằng limiter/scheduler thay vì giả vờ một call cần output của call kia.

### 6.4. Ordering theo key

Một stream có thể cho phép xử lý song song giữa các key nhưng phải giữ thứ tự trong cùng key. Graph cần partition/keyed state và ordering contract; không nhất thiết phải tuần tự hóa toàn bộ stream.

### 6.5. Clock và random

Nếu node đọc clock hoặc random source độc lập ở mỗi lần thực thi, replay có thể cho kết quả khác. Khi cần deterministic replay, truyền timestamp/seed như input tường minh hoặc ghi nhận giá trị đã sử dụng.

### 6.6. Exception và cancellation

Dependency graph cần định nghĩa điều gì xảy ra khi upstream fail hoặc một nhánh bị cancel:

- Consumer phụ thuộc có bị hủy không?
- Nhánh độc lập có tiếp tục không?
- Kết quả partial có được phép phát không?
- Side effect đã gửi có thể rollback hay cần reconcile?

Đừng giả định cạnh dữ liệu tự quyết định toàn bộ error propagation.

## 7. Tách dependency thật khỏi thứ tự xuất hiện trong code

Hãy xem đoạn code:

```java
Config config = loadConfig();
Customer customer = loadCustomer(customerId);
Inventory inventory = loadInventory(sku);
Price price = calculatePrice(config, customer, inventory);
Audit audit = createAudit(customer, price);
return new Response(price, audit);
```

Phân tích input/output:

| Operation | Input cần | Output tạo |
| --- | --- | --- |
| loadConfig | config source | config |
| loadCustomer | customerId | customer |
| loadInventory | sku | inventory |
| calculatePrice | config, customer, inventory | price |
| createAudit | customer, price | audit |
| Response | price, audit | response |

DFG:

```mermaid
flowchart TD
    CS["config source"] --> LC["loadConfig"]
    CID["customerId"] --> CU["loadCustomer"]
    SKU["sku"] --> INV["loadInventory"]
    LC --> CFG["config"]
    CU --> CUSTOMER["customer"]
    INV --> INVENTORY["inventory"]
    CFG --> PRICE["calculatePrice"]
    CUSTOMER --> PRICE
    INVENTORY --> PRICE
    CUSTOMER --> AUDIT["createAudit"]
    PRICE --> AUDIT
    PRICE --> RESP["Response"]
    AUDIT --> RESP
```

loadConfig, loadCustomer và loadInventory có thể độc lập nếu không có side effect/resource constraint ẩn. calculatePrice chờ cả ba. createAudit chờ customer và price. Response chờ price và audit.

Đây là graph phụ thuộc dữ liệu. Nếu code imperative viết ba lệnh load nối tiếp, điều đó không tự tạo dependency dữ liệu giữa chúng.

## 8. Từ code sang DFG: quy trình thực hành

1. **Xác định output:** node cuối cần tạo giá trị hoặc side effect gì?
2. **Liệt kê operation:** tách phép tính thành node có input/output rõ.
3. **Ghi input của từng node:** tham số, state, config, stream hoặc resource.
4. **Tìm producer:** với mỗi input, xác định node hoặc source tạo ra nó.
5. **Vẽ value edge:** nối producer đến consumer và gắn tên/kiểu dữ liệu.
6. **Tìm nhánh điều kiện:** biểu diễn predicate, gate/select và semantics lazy/eager.
7. **Tìm loop/state:** ghi loop-carried dependency, feedback, key và state transition.
8. **Tìm side effect:** xác định ordering, transaction, idempotency và compensation.
9. **Tìm hidden dependency:** shared state, rate limit, connection/session, clock và random.
10. **Kiểm tra node độc lập:** nếu không có dependency, có thể chạy đồng thời hay không?
11. **Kiểm tra failure/cancel:** lỗi ở node nào ảnh hưởng node nào?
12. **Đối chiếu code và graph:** mọi input/output và semantics phải được giải thích.

### 8.1. Câu hỏi kiểm tra mỗi cạnh

Với từng cạnh A → B, hỏi:

- B nhận giá trị cụ thể nào từ A?
- Nếu bỏ cạnh, B còn đủ input để chạy không?
- Cạnh này là data, control, ordering hay resource dependency?
- Nó có thể được thay bằng dependency khác rõ nghĩa hơn không?
- Có cạnh nào chỉ xuất hiện vì code viết tuần tự?

Nếu không trả lời được cạnh mang giá trị/token nào hoặc constraint gì, có thể đó là mũi tên control flow đang bị gọi nhầm là data dependency.

### 8.2. Câu hỏi kiểm tra node độc lập

Với hai node A và B không có đường dependency giữa chúng:

- Chúng có side effect xung đột không?
- Có dùng chung mutable state không?
- Có chung transaction/session không?
- Có tranh resource giới hạn không?
- Có yêu cầu thứ tự nghiệp vụ không?

Nếu câu trả lời đều không, scheduler có thể xem chúng là ứng viên chạy song song. Nếu có, hãy mô hình hóa constraint hoặc resource policy.

## 9. Java 17: biểu diễn DFG bằng CompletableFuture

Ví dụ dưới đây có hai nguồn độc lập. Mỗi source được khởi chạy riêng, sau đó kết quả được ghép bằng thenCombine:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public class DataDependencyExample {
    record Customer(String id, String tier) {}
    record Inventory(String sku, int available) {}
    record Quote(Customer customer, Inventory inventory) {}

    interface CustomerService {
        Customer load(String customerId);
    }

    interface InventoryService {
        Inventory load(String sku);
    }

    static CompletableFuture<Quote> quoteAsync(
        String customerId,
        String sku,
        CustomerService customers,
        InventoryService inventory,
        Executor executor
    ) {
        CompletableFuture<Customer> customerFuture =
            CompletableFuture.supplyAsync(
                () -> customers.load(customerId),
                executor
            );

        CompletableFuture<Inventory> inventoryFuture =
            CompletableFuture.supplyAsync(
                () -> inventory.load(sku),
                executor
            );

        return customerFuture.thenCombine(
            inventoryFuture,
            Quote::new
        );
    }
}
```

Hai future không phụ thuộc kết quả của nhau. thenCombine chỉ tạo Quote sau khi cả hai hoàn tất. Executor phải có đủ worker và service phải cho phép gọi đồng thời; nếu không, graph logic độc lập nhưng runtime vẫn có thể bị giới hạn bởi tài nguyên.

### 9.1. So sánh với chain tuần tự

Đoạn sau tạo dependency nhân tạo giữa hai lần load:

```java
CompletableFuture<Customer> customer =
    CompletableFuture.supplyAsync(
        () -> customers.load(customerId),
        executor
    );

CompletableFuture<Quote> quote =
    customer.thenCompose(loadedCustomer ->
        CompletableFuture.supplyAsync(
            () -> inventory.load(sku),
            executor
        ).thenApply(loadedInventory ->
            new Quote(loadedCustomer, loadedInventory)
        )
    );
```

Trong graph này, inventory chỉ được khởi chạy sau khi customer hoàn tất. Nếu hai service độc lập, chain làm tăng critical path và giảm cơ hội song song.

### 9.2. Điều kiện để thenCombine đúng

thenCombine phù hợp khi kết quả cuối cần cả hai future. Nếu một nhánh fail, combined future thường hoàn tất exceptional; cần policy riêng nếu có fallback hoặc partial result.

Không dùng thenCombine chỉ vì muốn “chạy song song”. Trước hết phải xác minh hai operation thực sự độc lập và side effect có thể đồng thời.

## 10. Java 17: biểu diễn control dependency và nhánh lazy

Đoạn code sau đợi validation rồi mới khởi chạy đúng một nhánh:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public class ConditionalDataflow {
    record Order(String id) {}
    record Result(String status) {}

    interface OrderService {
        boolean isValid(Order order);
        Result calculate(Order order);
        Result reject(Order order);
        Result persist(Result result);
    }

    static CompletableFuture<Result> process(
        Order order,
        OrderService service,
        Executor executor
    ) {
        return CompletableFuture.supplyAsync(
                () -> service.isValid(order),
                executor
            )
            .thenCompose(valid -> CompletableFuture.supplyAsync(
                () -> valid
                    ? service.calculate(order)
                    : service.reject(order),
                executor
            ))
            .thenApplyAsync(service::persist, executor);
    }
}
```

Validation là control dependency: predicate quyết định nhánh. persist phụ thuộc giá trị kết quả của nhánh đã chọn. calculate và reject là alternative operations; chỉ một nhánh được gọi.

Nếu calculate/reject là blocking I/O, executor phải được cấu hình phù hợp. Nếu persist có side effect cần idempotency, việc retry future không tự bảo đảm side effect chỉ xảy ra một lần.

## 11. Những lỗi thường gặp khi đọc/vẽ graph

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Nối node theo thứ tự dòng code | Mô tả control flow, không mô tả value dependency | Liệt kê input/output từng operation |
| Cho rằng A đứng trước B nên B phụ thuộc A | Thứ tự văn bản không chứng minh dependency | Kiểm tra B có dùng output của A không |
| Bỏ cạnh vì hai node chạy ở hai thread | Thread placement không xóa dependency dữ liệu | Vẽ cạnh theo input/output, scheduler quyết định thread |
| Nối hai operation độc lập thành chain | Tạo dependency giả và giảm parallelism | Dùng fan-out rồi join khi cần |
| Vẽ hai nhánh điều kiện như hai task luôn chạy | Mất semantics lazy branch và side effect | Dùng predicate/gate/select |
| Dùng select sau khi đã eager-execute cả hai nhánh | Side effect nhánh không chọn vẫn xảy ra | Chỉ khởi chạy nhánh được chọn |
| Bỏ qua loop-carried state | Race hoặc kết quả sai khi chạy song song | Mô hình hóa feedback/reduction |
| Giả định DFG luôn là DAG | Không biểu diễn được feedback/iteration | Dùng cycle/iteration operator có semantics |
| Bỏ qua shared mutable state | Hidden dependency và data race | Partition state, lock hoặc atomic operator |
| Bỏ qua transaction/resource limit | Hai node độc lập dữ liệu nhưng không thể chạy cùng lúc | Thêm resource policy hoặc ordering constraint |
| Coi call graph là DFG | Call relation không cho biết data inputs | Gắn value edge và schema |
| Coi execution trace là graph tĩnh | Một lần chạy chỉ cho thấy một lịch thực thi | Phân biệt graph khả dĩ với trace thực tế |
| Không mô tả error/cancellation | Graph không rõ hành vi khi upstream fail | Ghi failure propagation và cleanup policy |
| Không ghi kiểu dữ liệu trên cạnh | Khó phát hiện mismatch/schema error | Đặt tên và type cho edge |

## 12. Debug một sơ đồ đáng ngờ

Khi nhìn thấy sơ đồ có các mũi tên tuần tự, hãy kiểm tra:

### 12.1. Mũi tên đang nói “sau đó” hay “dữ liệu từ đây”?

Nếu A → B chỉ có nghĩa B chạy sau A, đó là control/order edge. Nếu B cần output cụ thể của A, đó là data dependency. Nếu cả hai ý nghĩa đều đúng, ghi rõ cả hai hoặc tách loại cạnh.

### 12.2. Có node nào chờ dữ liệu không cần thiết?

Nếu B không dùng output A nhưng graph vẫn bắt B chờ A, dependency có thể là giả. Xác minh side effect/resource constraint trước khi loại bỏ.

### 12.3. Có node nào chạy khi input chưa sẵn sàng?

Nếu thiếu cạnh producer → consumer, graph có thể cho phép node chạy quá sớm hoặc dùng giá trị stale.

### 12.4. Có nhánh nào chạy thừa?

Kiểm tra graph có biểu diễn predicate/gating hay chỉ nối cả hai nhánh vào merge. Nếu cả hai nhánh được eager-execute, side effect có thể xảy ra ngoài ý muốn.

### 12.5. Có state nào không được mô hình hóa?

Kiểm tra global counter, cache mutable, transaction, deduplication map, sequence number và buffer pool. State dùng chung phải có ownership hoặc synchronization semantics.

### 12.6. Trace có khớp graph không?

Trace thực tế có thể cho thấy hai node chạy đồng thời hoặc một node chờ lâu. Đối chiếu trace với dependency graph để xác định:

- Node thực sự sẵn sàng khi nào.
- Node bị block do dependency hay do resource.
- Có queue/backpressure ở boundary nào.
- Có retry hoặc cancellation làm thay đổi lịch không.

Trace là bằng chứng của một lần chạy; không thay thế phân tích graph và các lịch có thể xảy ra khác.

## 13. Kiểm thử để xác minh graph

Một graph đúng cần kiểm thử cả dependency lẫn tính độc lập.

### 13.1. Test dependency

Giữ producer A chưa hoàn tất và xác minh consumer B chưa chạy nếu B cần output A. Khi A hoàn tất, B mới được phép tiếp tục.

### 13.2. Test independent branches

Dùng latch để giữ hai source task tại điểm bắt đầu. Xác minh cả hai có thể được submit và overlap khi executor có đủ worker. Không dùng sleep để đoán thời gian.

### 13.3. Test branch selection

Với predicate true/false:

- Chỉ nhánh được chọn được gọi.
- Nhánh còn lại không tạo side effect.
- Kết quả được truyền đến merge/persist đúng.
- Predicate error không bị xem như false nếu contract không quy định fallback.

### 13.4. Test loop semantics

So sánh kết quả tuần tự và parallel reduction khi phép toán cho phép. Với feedback state, kiểm tra mỗi iteration dùng đúng state của iteration trước.

### 13.5. Test hidden dependency

Chạy nhiều task cùng dùng shared state/resource. Kiểm tra invariant, race, transaction boundary, rate limit và ordering theo key.

### 13.6. Test failure propagation

Tiêm lỗi ở từng node và xác minh downstream dependency được cancel/fail/fallback theo contract; nhánh độc lập có được tiếp tục hay không cũng phải được xác định.

## 14. Checklist trước khi gọi một sơ đồ là DFG

- Mỗi node có operation và input/output được xác định.
- Mỗi cạnh mang giá trị/token hoặc constraint có tên rõ.
- Không có cạnh chỉ vì hai dòng code đứng cạnh nhau.
- Mọi input của consumer đều có producer hoặc external source.
- Predicate và branch semantics được biểu diễn rõ.
- Alternative branch không bị hiểu nhầm thành hai nhánh luôn chạy.
- Loop-carried state và feedback được mô tả.
- Side effect, ordering và transaction constraint được ghi nhận.
- Shared mutable state và resource limit không bị bỏ qua.
- Có semantics cho error, cancellation và retry.
- Graph cho thấy node nào độc lập và có thể chạy song song.
- Execution trace được dùng để kiểm chứng runtime, không thay thế graph tĩnh.

## 15. Bài tập thực hành

### Bài 1: đọc dependency

Đoạn code:

```java
Customer c = loadCustomer(id);
Inventory i = loadInventory(sku);
return quote(c, i);
```

1. CFG thể hiện thứ tự gọi nào?
2. DFG có những cạnh dữ liệu nào?
3. Hai thao tác load có thể chạy song song trong điều kiện nào?

### Bài 2: phát hiện dependency giả

Một sơ đồ có A → B → C. C dùng output của A và B; B không dùng output A.

1. Cạnh nào có thể là dependency giả?
2. DFG phù hợp hơn trông như thế nào?
3. Vì sao chain làm giảm parallelism?

### Bài 3: nhánh lazy

Một đoạn code tính cả acceptedResult và rejectedResult rồi mới dùng ternary chọn một.

1. Vì sao có thể gây side effect ngoài ý muốn?
2. Predicate cần được biểu diễn như thế nào?
3. Dùng CompletableFuture operator nào để tạo nhánh sau khi predicate hoàn tất?

### Bài 4: loop-carried dependency

Một vòng lặp cập nhật total = total + value.

1. Vì sao không thể cho mọi iteration ghi cùng total đồng thời?
2. Khi nào có thể dùng parallel reduction?
3. Cần kiểm tra semantics phép combine nào?

### Bài 5: hidden dependency

Hai node không dùng output của nhau nhưng cùng ghi một map mutable.

1. Chúng có độc lập hoàn toàn không?
2. Có thể xảy ra lỗi gì?
3. Nêu hai cách mô hình hóa/sửa.

### Bài 6: resource dependency

Hai truy vấn độc lập dữ liệu nhưng dùng chung một database session không thread-safe.

1. DFG dữ liệu có thể không có cạnh giữa hai truy vấn không?
2. Vì sao vẫn không nên chạy đồng thời?
3. Nên thể hiện constraint ở đâu?

### Bài 7: đọc trace

Trace cho thấy node B bắt đầu sau node A 500 ms, nhưng DFG không có cạnh A → B.

1. Những nguyên nhân nào có thể giải thích khoảng chờ?
2. Có nên thêm cạnh dữ liệu ngay không?
3. Cần kiểm tra metric/trace nào?

### Bài 8: đánh giá graph

Một graph có hai nhánh true/false nối vào merge nhưng không có predicate node.

1. Graph thiếu thông tin gì?
2. Nếu cả hai nhánh có side effect, rủi ro là gì?
3. Sửa graph thế nào để giữ lazy branch?

### Đáp án tham khảo

- **Bài 1:** CFG của code imperative gọi loadCustomer, sau đó loadInventory, rồi quote. DFG có id → loadCustomer → c và sku → loadInventory → i; c và i cùng đi vào quote. Có thể chạy song song nếu hai service độc lập, API hỗ trợ concurrent call, không chia sẻ transaction/session không thread-safe và resource đủ.
- **Bài 2:** A → B có thể là dependency giả vì B không dùng output A. DFG là A → C và B → C. Chain buộc B chờ A dù không cần, làm tăng critical path.
- **Bài 3:** Cả hai phép tính có thể đã gọi service/ghi log/ghi database trước khi chọn. Predicate cần điều khiển gate/select. Dùng thenCompose để tạo future của nhánh được chọn sau khi predicate hoàn tất.
- **Bài 4:** Mỗi iteration đọc state do iteration trước ghi nên có loop-carried dependency. Parallel reduction phù hợp khi phép toán có thể chia partial result và merge đúng. Cần xem associative/commutative semantics, overflow và floating-point rounding.
- **Bài 5:** Không; shared map là hidden shared state. Có thể lost update, corruption hoặc visibility issue. Dùng partition-local map rồi merge, concurrent map với atomic operation, hoặc serialize access bằng lock.
- **Bài 6:** DFG dữ liệu có thể không có cạnh giữa hai query, nhưng resource constraint vẫn giới hạn concurrency. Session không thread-safe có thể hỏng protocol hoặc transaction state. Dùng connection/session riêng, pool/limiter hoặc ordering constraint tại resource scheduler.
- **Bài 7:** B có thể chờ executor slot, queue, semaphore, rate limit, resource hoặc upstream readiness chưa được mô hình hóa. Không thêm data edge chỉ dựa trên timestamp. Kiểm tra queue wait, scheduler delay, thread state, resource metrics và input readiness.
- **Bài 8:** Thiếu predicate/control dependency. Nếu cả hai nhánh eager chạy, side effect của nhánh không chọn vẫn xảy ra. Thêm predicate và conditional/gating operator để chỉ kích hoạt nhánh được chọn, sau đó merge output.

## Tổng kết

Control-flow graph mô tả các đường chuyển điều khiển; data dependency graph mô tả operation cần giá trị nào và giá trị đó đến từ đâu. Thứ tự dòng code, call graph, workflow arrow hoặc execution trace không tự chứng minh dependency dữ liệu. Khi vẽ DFG, hãy xác định input/output của từng node, gắn tên và kiểu cho cạnh, rồi tách data dependency khỏi control, ordering và resource constraint. Hai phép tính độc lập có thể chạy song song nếu không có side effect hoặc tài nguyên dùng chung buộc tuần tự; nhánh điều kiện phải giữ semantics lazy; loop cần mô hình hóa state/feedback. Cuối cùng, đối chiếu graph với trace và kiểm thử dependency, branch, shared state, cancellation và failure. Một DFG hữu ích phải chỉ ra chính xác điều gì cần chờ dữ liệu, điều gì có thể chạy độc lập và điều kiện nào giới hạn thực thi.
