# Viết hợp đồng ownership và tiêu chí review API tài nguyên

Một API quản lý tài nguyên có thể hoạt động đúng trong trường hợp bình thường nhưng vẫn gây rò rỉ, đóng nhầm tài nguyên hoặc lỗi đồng thời khi được sử dụng trong nhiều thành phần. Nguyên nhân thường nằm ở hợp đồng ownership không rõ: ai tạo tài nguyên, ai được sử dụng, ai phải đóng, khi nào quyền sở hữu được chuyển giao và điều gì xảy ra khi thao tác thất bại.

Với tài nguyên runtime như file, socket, database connection, thread, executor, buffer và vùng nhớ native, ownership là một phần của thiết kế API. Người gọi cần biết tài nguyên thuộc về mình hay chỉ được mượn trong một khoảng thời gian. Thành phần triển khai cần biết lúc nào có thể thu hồi. Người review cần xác minh các quy tắc đó được thể hiện nhất quán trong kiểu dữ liệu, tên phương thức, tài liệu, luồng lỗi và kiểm thử.

## 1. Ownership là gì?

Ownership là trách nhiệm quản lý vòng đời của một tài nguyên. Chủ sở hữu có quyền quyết định thời điểm tài nguyên được đóng hoặc giải phóng, đồng thời chịu trách nhiệm bảo đảm việc đó xảy ra đúng cách. Quyền sử dụng và quyền sở hữu có liên quan nhưng không giống nhau.

Ví dụ, một service có thể sở hữu `DataSource` và connection pool. Mỗi request mượn một `Connection` từ pool để thực hiện truy vấn. Request được quyền sử dụng connection trong thời gian mượn và phải trả nó về pool khi xong. Request không sở hữu pool và không được đóng pool sau mỗi truy vấn.

Tương tự, một ứng dụng có thể sở hữu `ExecutorService`, còn một task chỉ sử dụng thread do executor quản lý. Task không được tự ý dừng executor khi hoàn thành. Ứng dụng hoặc thành phần quản lý vòng đời mới chịu trách nhiệm shutdown executor.

### 1.1. Phân biệt chủ sở hữu và người mượn

| Vai trò | Quyền và trách nhiệm | Ví dụ |
| --- | --- | --- |
| Owner | Tạo hoặc tiếp nhận tài nguyên, xác định vòng đời, đóng/giải phóng khi kết thúc | Service sở hữu HTTP client hoặc connection pool |
| Borrower | Sử dụng tài nguyên trong phạm vi và thời hạn được cấp, trả lại nếu hợp đồng yêu cầu | Request mượn connection từ pool |
| Factory/provider | Cấp tài nguyên hoặc lease theo chính sách đã định | `DataSource`, buffer allocator, resource manager |
| Container/scope | Giữ nhiều tài nguyên và đóng chúng theo thứ tự khi scope kết thúc | Application context, request scope, resource scope |
| Observer/view | Chỉ đọc hoặc quan sát trạng thái, không thay đổi vòng đời | Metrics view, read-only buffer view |

Một thành phần có thể giữ nhiều vai trò ở các cấp khác nhau. Service có thể là borrower của `DataSource` do application container cung cấp, nhưng lại là owner của một `PreparedStatement` trong một phương thức. Vì vậy, hợp đồng cần xác định ownership đối với từng tài nguyên cụ thể, không chỉ nói chung rằng một class “quản lý tài nguyên”.

### 1.2. Ownership cần có phạm vi

Quyền sở hữu luôn gắn với một phạm vi thời gian hoặc phạm vi thực thi:

- **Method scope:** tài nguyên chỉ tồn tại trong một lời gọi phương thức.
- **Request scope:** tài nguyên được giữ trong suốt một request hoặc transaction.
- **Task scope:** tài nguyên gắn với một tác vụ bất đồng bộ.
- **Component scope:** tài nguyên tồn tại cùng vòng đời service hoặc component.
- **Application scope:** tài nguyên được chia sẻ trong toàn ứng dụng và đóng khi ứng dụng dừng.

Phạm vi càng dài thì càng cần quy định rõ về đồng thời, shutdown, timeout và khả năng phục hồi. Một connection dùng trong method thường dễ quản lý hơn một connection được lưu vào field và chia sẻ giữa nhiều request.

## 2. Các kiểu hợp đồng ownership phổ biến

API nên chọn một mô hình rõ ràng và dùng nhất quán. Có bốn kiểu thường gặp.

### 2.1. API tạo mới và chuyển ownership cho caller

Khi một factory tạo tài nguyên rồi trả về, caller nhận trách nhiệm đóng tài nguyên đó. Tên và tài liệu cần nói rõ rằng kết quả là tài nguyên độc lập thuộc quyền sở hữu của caller.

```java
public InputStream openDocument(Path path) throws IOException {
    return Files.newInputStream(path);
}

try (InputStream input = documentService.openDocument(path)) {
    // Caller sở hữu input và phải đóng nó.
}
```

Hợp đồng cần trả lời:

- Tài nguyên trả về có phải tài nguyên mới hoặc handle độc lập không?
- Caller có phải đóng nó không và dùng thao tác nào để đóng?
- Nếu khởi tạo thất bại giữa chừng, implementation có giải phóng phần đã tạo không?
- Tài nguyên có phụ thuộc vào một owner khác, chẳng hạn application context, không?
- Caller có thể giữ tài nguyên sau khi phương thức tạo kết thúc trong bao lâu?

Một API trả về `InputStream` mới thường chuyển quyền đóng stream cho caller. Nếu stream phụ thuộc vào một client hoặc context bên trong service, tài liệu phải nêu rõ stream còn hợp lệ đến khi nào và ai đóng client gốc.

### 2.2. API cho mượn tài nguyên

Với tài nguyên được sở hữu ở nơi khác, API có thể cấp quyền sử dụng tạm thời. Borrower không được đóng owner hoặc giữ tài nguyên vượt quá thời hạn hợp đồng.

Ví dụ, `DataSource.getConnection()` thường cấp một connection cho caller. Caller phải gọi `close()` sau khi hoàn tất. Nếu connection đến từ pool, thao tác đó trả connection về pool; nó không đóng `DataSource` hoặc pool.

```java
try (Connection connection = dataSource.getConnection()) {
    // Chỉ sử dụng connection trong phạm vi này.
    runQuery(connection);
}
```

Hợp đồng cần phân biệt rõ “đóng handle đã mượn” với “đóng tài nguyên gốc”. Nếu hai thao tác có cùng tên nhưng ngữ nghĩa khác nhau, tài liệu phải mô tả chính xác. Tên kiểu như `Connection`, `Lease` hoặc `BorrowedBuffer` có thể giúp người dùng nhận biết, nhưng tên không thay thế hợp đồng.

### 2.3. API dùng tài nguyên trong callback

Một API có thể giữ ownership và chỉ cho caller sử dụng tài nguyên trong callback. Khi callback kết thúc, API tự thu hồi hoặc trả tài nguyên.

```java
public <T> T withConnection(SqlWork<T> work) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        return work.execute(connection);
    }
}
```

Mô hình này giúp gom thao tác mượn và trả vào một nơi. Tuy nhiên, hợp đồng phải cấm hoặc kiểm soát việc callback lưu connection vào field, trả nó ra ngoài hoặc chuyển nó sang task bất đồng bộ chạy sau callback. Nếu callback khởi chạy công việc nền rồi trả về ngay, tài nguyên có thể bị đóng trong khi task vẫn đang sử dụng.

Callback API phù hợp khi phạm vi sử dụng đồng bộ và ngắn. Nếu cần bất đồng bộ, API nên cung cấp một abstraction có vòng đời riêng, chẳng hạn lease có thể đóng sau khi task hoàn tất hoặc một phương thức async quản lý toàn bộ thời gian sử dụng.

### 2.4. API nhận ownership từ caller

Một API có thể nhận tài nguyên và tiếp nhận trách nhiệm đóng nó. Đây là thao tác chuyển ownership vào trong component.

```java
public final class DocumentWorker implements AutoCloseable {
    private final InputStream input;

    public DocumentWorker(InputStream ownedInput) {
        this.input = Objects.requireNonNull(ownedInput);
    }

    @Override
    public void close() throws IOException {
        input.close();
    }
}
```

Khi dùng kiểu này, caller không được tiếp tục đóng hoặc sử dụng tài nguyên sau khi chuyển giao. Tên tham số như `ownedInput` và tài liệu giúp biểu đạt ý định. API cũng cần xác định thời điểm chuyển giao: ngay khi constructor được gọi, khi constructor thành công hay sau một phương thức `adopt()` hoàn tất.

Nếu constructor có thể thất bại sau khi nhận tài nguyên, phải quy định ai đóng tài nguyên trong trường hợp đó. Một nguyên tắc dễ kiểm tra là ownership chỉ chuyển khi thao tác tiếp nhận thành công; nếu thất bại trước thời điểm đó, caller vẫn chịu trách nhiệm. Nếu API chọn quy tắc khác, phải mô tả và kiểm thử rõ ràng.

## 3. Mô hình trạng thái và chuyển giao ownership

Một hợp đồng tốt mô tả tài nguyên ở các trạng thái hợp lệ và các chuyển tiếp giữa chúng. Không nên chỉ mô tả happy path.

Một vòng đời phổ biến:

```mermaid
stateDiagram-v2
    [*] --> Created: allocate
    Created --> Owned: acquire ownership
    Owned --> Borrowed: lend / lease
    Borrowed --> Owned: return
    Owned --> Closed: close / release
    Borrowed --> Invalid: owner shutdown or lease expired
    Invalid --> Closed: cleanup
    Closed --> [*]
```

Sơ đồ trên là mô hình tổng quát. Một số tài nguyên không có trạng thái `Borrowed`, trong khi pool có thể có thêm trạng thái `Idle`, `Validating`, `InUse`, `Evicted` hoặc `Broken`.

### 3.1. Quy định thời điểm chuyển giao

Với mỗi API tạo, nhận hoặc trả tài nguyên, cần xác định:

1. Trước lời gọi, ai sở hữu tài nguyên?
2. Sau khi lời gọi thành công, ai sở hữu tài nguyên?
3. Nếu lời gọi ném exception hoặc trả lỗi, ownership thuộc về ai?
4. Có thể có nhiều owner cùng lúc không?
5. Owner cũ có còn quyền sử dụng sau khi chuyển giao không?
6. Ai chịu trách nhiệm cleanup nếu component mới không thể hoàn tất khởi tạo?

Ví dụ, một phương thức `register(InputStream)` có thể chỉ đăng ký tham chiếu để đọc trong lúc xử lý, hoặc có thể tiếp nhận ownership và đóng stream khi component dừng. Hai ngữ nghĩa này rất khác nhau. Tên phương thức mơ hồ khiến caller dễ đóng stream quá sớm hoặc quên đóng.

### 3.2. Tránh nhiều owner không phối hợp

Hai thành phần cùng nghĩ mình là owner có thể đóng tài nguyên khi thành phần còn lại đang sử dụng. Ngược lại, nếu mỗi bên nghĩ bên kia sẽ đóng, tài nguyên bị rò rỉ.

Nếu cần chia sẻ quyền sử dụng, hãy có một owner duy nhất chịu trách nhiệm vòng đời và cấp các lease hoặc handle cho borrower. Với shared resource có reference counting, hợp đồng cần mô tả ai tăng/giảm reference, điều kiện giải phóng khi count về 0 và cách xử lý khi đóng lặp hoặc callback thất bại.

Không dùng reference counting chỉ để né việc xác định owner. Bộ đếm sai có thể gây giải phóng sớm hoặc giữ tài nguyên vô hạn. Nếu API không cần chia sẻ ownership thực sự, một owner rõ ràng với các borrower có thời hạn thường dễ kiểm soát hơn.

## 4. Hợp đồng `close()` và giải phóng

Đối với tài nguyên có thao tác đóng rõ ràng, API cần mô tả ngữ nghĩa của `close()` hoặc `release()` một cách cụ thể.

### 4.1. Đóng có idempotent hay không?

Một thao tác idempotent có thể được gọi nhiều lần mà kết quả cuối vẫn tương đương một lần gọi. Nếu `close()` hỗ trợ gọi lặp an toàn, hãy nói rõ. Nếu không, component phải bảo đảm chỉ có một nơi gọi đóng.

```java
public final class ManagedFile implements AutoCloseable {
    private final AtomicBoolean closed = new AtomicBoolean();
    private final FileChannel channel;

    public ManagedFile(FileChannel channel) {
        this.channel = Objects.requireNonNull(channel);
    }

    @Override
    public void close() throws IOException {
        if (closed.compareAndSet(false, true)) {
            channel.close();
        }
    }
}
```

Đây là ví dụ minh họa cho việc bảo vệ thao tác đóng khỏi nhiều lời gọi cạnh tranh. Trong API thực tế, cần xem xét cả trường hợp `channel.close()` ném exception: cờ `closed` đã được đặt, nên lần gọi sau không thử lại. Quyết định này phải phù hợp với hợp đồng của tài nguyên nền. Nếu cần retry cleanup, trạng thái có thể phải phân biệt `CLOSING`, `CLOSED` và `CLOSE_FAILED`.

### 4.2. Đồng bộ hóa đóng với sử dụng

Idempotent không đồng nghĩa thread-safe. Một thread có thể đang đọc trong khi thread khác gọi `close()`. API cần xác định hành vi:

- `close()` chờ các thao tác đang chạy hoàn tất.
- `close()` hủy hoặc làm lỗi các thao tác đang chạy.
- `close()` đánh dấu không nhận thao tác mới nhưng cho phép thao tác hiện tại kết thúc.
- Việc đóng đồng thời với sử dụng là không được hỗ trợ và caller phải đồng bộ.

Không nên để hành vi này phụ thuộc ngẫu nhiên vào implementation của socket hoặc thư viện nền. Nếu API cho phép sử dụng đồng thời, phải mô tả thread-safety và cung cấp cơ chế phối hợp phù hợp.

### 4.3. Lỗi trong lúc đóng

Đóng tài nguyên có thể thất bại. Với file hoặc socket, lỗi đóng có thể báo rằng trạng thái cuối không chắc chắn. Với nhiều tài nguyên, lỗi khi đóng một tài nguyên không nên ngăn các tài nguyên còn lại được đóng.

`try-with-resources` trong Java tự đóng các resource theo thứ tự ngược với thứ tự khai báo. Nếu thân khối lệnh đã ném exception rồi `close()` cũng ném exception, lỗi đóng được ghi nhận dưới dạng suppressed exception để giữ lại lỗi chính.

API quản lý nhiều tài nguyên nên xác định:

- Có tiếp tục đóng các tài nguyên còn lại khi một lần đóng thất bại không?
- Exception nào được ném ra đầu tiên và exception nào được giữ làm suppressed?
- Có ghi log hay metric cho cleanup failure không?
- Có cơ chế retry hoặc cleanup nền không?
- Sau lỗi đóng, tài nguyên có được xem là không còn sử dụng được không?

Không nên nuốt exception đóng một cách im lặng nếu việc đó che giấu rò rỉ hoặc lỗi vận hành. Đồng thời, không để lỗi cleanup che mất exception gốc khiến người gọi mất nguyên nhân chính của thất bại.

## 5. Ownership với pool và lease

Pool giữ ownership của tài nguyên vật lý. Borrower nhận một lease hoặc handle đại diện cho quyền sử dụng tạm thời. Đóng lease trả tài nguyên về pool; đóng pool mới kết thúc vòng đời của tài nguyên vật lý.

```mermaid
flowchart TD
    A[Pool owns physical connection] --> B[Borrower requests lease]
    B --> C[Pool validates and grants lease]
    C --> D[Borrower uses connection]
    D --> E[Lease close / return]
    E --> F{Connection healthy?}
    F -->|Yes| G[Reset and return to idle pool]
    F -->|No| H[Evict and close physical connection]
    G --> B
    H --> I[Pool may create replacement]
```

### 5.1. Hợp đồng của lease

Một lease nên quy định:

- Ai cấp lease và ai sở hữu tài nguyên vật lý.
- Lease có hiệu lực từ lúc nào và hết hiệu lực khi nào.
- Caller có được giữ lease qua nhiều thread hoặc task không.
- `close()` của lease trả tài nguyên, hủy tài nguyên hay chỉ kết thúc quyền sử dụng?
- Lease đóng lặp có an toàn không?
- Nếu pool shutdown khi lease đang được giữ, borrower sẽ nhận hành vi gì?
- Nếu kết nối lỗi hoặc quá hạn, ai đánh dấu và loại bỏ nó?

Ví dụ một abstraction đơn giản:

```java
public interface ConnectionLease extends AutoCloseable {
    Connection connection();

    @Override
    void close(); // Trả connection về pool hoặc loại bỏ nếu không còn hợp lệ.
}
```

Kiểu `ConnectionLease` giúp phân biệt handle có vòng đời riêng với `Connection` vật lý. Trong triển khai, `connection()` cần từ chối truy cập sau khi lease đóng; `close()` phải không trả cùng connection về pool nhiều lần. Nếu API không thể bảo đảm thread-safe, cần ghi rõ borrower không được dùng lease đồng thời.

### 5.2. Reset trạng thái trước khi tái sử dụng

Một connection có thể giữ transaction, isolation level, schema, session variable, warning hoặc trạng thái auto-commit từ lần dùng trước. Một buffer có thể chứa dữ liệu nhạy cảm. Một worker thread có thể giữ `ThreadLocal` của request cũ.

Trước khi tài nguyên được cấp cho borrower tiếp theo, pool hoặc owner cần:

1. Kết thúc transaction còn mở theo chính sách đã định.
2. Khôi phục cấu hình và session state về mặc định.
3. Xóa dữ liệu nhạy cảm nếu tài nguyên có thể chứa dữ liệu của người dùng trước.
4. Kiểm tra kết nối còn hợp lệ theo chính sách phù hợp.
5. Loại bỏ tài nguyên nếu reset hoặc validation thất bại.

Không phải mọi trạng thái đều có thể reset an toàn. Nếu không thể xác định tài nguyên đã trở về trạng thái sạch, nên loại bỏ nó thay vì đưa trở lại pool.

### 5.3. Không giữ lease lâu hơn cần thiết

Lease bị giữ lâu làm giảm số tài nguyên sẵn sàng và tăng thời gian chờ của borrower khác. Không nên thực hiện công việc không liên quan trong lúc giữ connection, chẳng hạn gọi API bên ngoài hoặc chờ người dùng nhập dữ liệu.

Nếu một request cần DB và HTTP service, hãy giới hạn thời gian giữ DB connection ở phần truy vấn/transaction. Tránh mở transaction rồi chờ một thao tác mạng dài nếu không có yêu cầu nhất quán buộc phải làm vậy.

Metrics nên ghi nhận thời gian mượn, thời gian giữ, thời gian chờ, số lease đang mở và lease quá hạn. Một pool có đủ số connection nhưng borrower giữ connection quá lâu vẫn có thể làm hệ thống nghẽn.

## 6. Ownership trong API bất đồng bộ

Bất đồng bộ làm vòng đời phức tạp hơn vì phương thức có thể trả về trước khi công việc hoàn tất. Nếu tài nguyên chỉ hợp lệ trong phạm vi lời gọi ban đầu, task nền có thể truy cập tài nguyên đã đóng.

Ví dụ không an toàn:

```java
try (InputStream input = openInput()) {
    executor.submit(() -> process(input));
}
```

Khối `try` kết thúc ngay sau khi task được gửi, nên stream có thể bị đóng trước khi task đọc xong.

Một cách an toàn hơn là chuyển ownership cho task và để task đóng tài nguyên:

```java
InputStream input = openInput();
executor.submit(() -> {
    try (input) {
        process(input);
    } catch (IOException e) {
        reportFailure(e);
    }
});
```

Ví dụ này chuyển trách nhiệm đóng stream cho task sau khi submit thành công. API thực tế còn phải xử lý trường hợp `submit()` bị từ chối hoặc ném exception; nếu task không được nhận, thành phần gửi phải đóng stream vì task sẽ không chạy để làm việc đó.

Một API tốt có thể đóng gói quy tắc này:

```java
public Future<Result> processAsync(OwnedInput input) {
    try {
        return executor.submit(() -> {
            try (input) {
                return processor.process(input.stream());
            }
        });
    } catch (RejectedExecutionException e) {
        input.close();
        throw e;
    }
}
```

Đây vẫn là ví dụ khung; kiểu `OwnedInput` cần có hợp đồng chuyển ownership rõ ràng và việc đóng khi submit thất bại phải giữ được thông tin lỗi cleanup. Nếu task bị cancel, API cần quy định liệu cancel có đóng tài nguyên ngay hay task tự đóng khi dừng. Hủy một `Future` không tự động bảo đảm mọi I/O hoặc native operation dừng ngay lập tức.

### 6.1. Quyền sở hữu kết quả async

Nếu một tác vụ bất đồng bộ trả về tài nguyên, caller nhận ownership khi nào? Thường là khi `CompletionStage` hoàn tất thành công và cung cấp kết quả. Nếu caller hủy stage hoặc không nhận kết quả, cần có chính sách để tài nguyên không bị bỏ quên.

API có thể tránh trả về resource trực tiếp bằng cách trả về dữ liệu đã được materialize hoặc nhận callback xử lý trong phạm vi quản lý. Nếu phải trả resource, tài liệu phải chỉ rõ caller đóng nó và phải xử lý trường hợp kết quả hoàn tất nhưng caller không còn quan tâm.

### 6.2. Cancellation và deadline

Hợp đồng async cần trả lời:

- Cancellation có được truyền đến thao tác I/O hoặc task con không?
- Khi cancel, ai đóng tài nguyên đang được task sử dụng?
- Có chờ task dừng trước khi đóng hay đóng để làm task lỗi ngay?
- Deadline hết hạn có giải phóng lease, buffer và connection không?
- Nếu cleanup mất thời gian, completion được báo trước hay sau cleanup?

Quy tắc cần nhất quán. Nếu completion báo thành công trước khi tài nguyên được trả, caller có thể quan sát trạng thái chưa giải phóng. Nếu completion chỉ xảy ra sau cleanup, thời gian hoàn tất sẽ bao gồm cả thời gian đóng. Cần chọn theo semantics của API và công bố rõ.

## 7. Ownership với thread, executor và context

Thread và executor cũng là tài nguyên có vòng đời. Thành phần tạo executor thường sở hữu nó và phải shutdown khi component dừng. Code nhận executor từ dependency injection hoặc từ caller thường chỉ mượn nó, trừ khi hợp đồng nói rõ ownership được chuyển giao.

Không nên có một class gọi `shutdown()` lên executor mà nó chỉ nhận để thực thi công việc. Điều đó có thể làm hỏng các component khác đang dùng chung executor.

```java
public final class ReportService {
    private final Executor executor;

    public ReportService(Executor executor) {
        this.executor = Objects.requireNonNull(executor);
    }

    public void createReport(Runnable task) {
        executor.execute(task);
    }
}
```

Ở ví dụ này, service chỉ cần `Executor` và không sở hữu thao tác shutdown. Nếu service tự tạo `ExecutorService`, nó cần triển khai `AutoCloseable` hoặc có lifecycle hook để đóng executor do mình sở hữu.

### 7.1. ThreadLocal và context theo request

Worker thread thường được tái sử dụng. Dữ liệu gắn với thread có thể sống lâu hơn request nếu không được xóa. `ThreadLocal.remove()` nên được gọi trong `finally` khi context không còn cần thiết.

```java
try {
    requestContext.set(context);
    handleRequest();
} finally {
    requestContext.remove();
}
```

Nếu context được truyền sang async task, không nên dựa vào việc task chạy trên cùng thread. Cần truyền context tường minh hoặc dùng cơ chế context propagation có hợp đồng rõ về thời điểm capture, restore và cleanup.

## 8. Ownership với buffer và bộ nhớ off-heap

Buffer có thể thuộc một trong nhiều mô hình: object do caller tạo, buffer được pool cấp, slice/view chia sẻ vùng nhớ hoặc vùng nhớ native được quản lý bằng reference counting.

API cần phân biệt:

- Buffer độc lập có thể giữ sau khi phương thức trả về.
- View hoặc slice chia sẻ vùng nhớ với buffer gốc.
- Borrowed buffer chỉ hợp lệ trong callback hoặc lease.
- Buffer được pool cấp và phải trả về đúng pool.
- Native allocation cần gọi release/close theo hợp đồng riêng.

Một `ByteBuffer.slice()` hoặc `duplicate()` tạo view với vị trí và giới hạn riêng nhưng vẫn chia sẻ nội dung bộ nhớ với buffer gốc. Nếu owner giải phóng vùng nhớ native khi view còn được sử dụng, view có thể trở nên không hợp lệ. Tài liệu phải mô tả quan hệ này; việc trả về một object Java mới không có nghĩa vùng nhớ được sở hữu độc lập.

Với reference-counted buffer, cần kiểm tra mọi đường đi tăng và giảm reference. Mỗi lần retain phải có release tương ứng. Không release hai lần và không truy cập sau khi reference count về 0. Khi chuyển buffer qua nhiều pipeline stage hoặc callback, phải chỉ rõ stage nào chịu trách nhiệm release trong cả trường hợp thành công, lỗi và cancellation.

Không dùng finalizer hoặc Cleaner làm cơ chế chính để bảo đảm thời điểm trả buffer. Các cơ chế này có thể là lớp bảo vệ cuối trong một số thư viện, nhưng không thay thế hợp đồng release rõ ràng.

## 9. Thiết kế API để ownership dễ nhận biết

Một API tốt làm cho quy tắc vòng đời có thể hiểu từ tên, kiểu trả về và cấu trúc sử dụng. Tài liệu vẫn cần thiết, nhưng người gọi không nên phải đoán xem một handle có được đóng hay không.

### 9.1. Ưu tiên kiểu biểu đạt vòng đời

Trong Java, `AutoCloseable` và `Closeable` giúp tài nguyên phù hợp với `try-with-resources`. Nếu một handle đại diện cho lease, có thể dùng kiểu riêng thay vì trả về trực tiếp resource vật lý. Nếu một API chỉ đọc, hãy cân nhắc trả về interface read-only hoặc immutable view thay vì đối tượng có quyền sửa và đóng.

Các tên thường giúp làm rõ semantics:

| Tên phương thức | Ngữ nghĩa nên thể hiện |
| --- | --- |
| `open...()` | Tạo/mở handle mới; thường caller phải đóng |
| `acquire...()` | Lấy tài nguyên từ manager hoặc pool; cần biết cách release |
| `borrow...()` | Mượn tạm; ownership vật lý vẫn thuộc nơi cấp |
| `lease...()` | Cấp quyền sử dụng có thời hạn hoặc phạm vi |
| `release...()` | Trả lại tài nguyên đã acquire/borrow |
| `close()` | Kết thúc vòng đời handle hoặc owner; phải mô tả chính xác phạm vi |
| `adopt...()` | Tiếp nhận ownership từ caller |
| `with...()` | Dùng tài nguyên trong callback do API quản lý vòng đời |

Đây là quy ước thiết kế, không phải chuẩn bắt buộc của Java. Nếu codebase đã có quy ước khác, cần giữ nhất quán và ghi rõ semantics.

### 9.2. Tránh trả về tài nguyên ẩn ownership

Các API như `getInputStream()`, `currentBuffer()` hoặc `connection()` có thể trả về một handle nhưng không cho biết caller được giữ hay đóng nó. Cần xác định đó là borrowed view, tài nguyên mới hay handle thuộc component.

Nếu API trả về một view phụ thuộc vào owner, tài liệu cần nói view mất hiệu lực khi nào. Nếu caller cần dùng lâu hơn, cung cấp phương thức tạo bản sao độc lập hoặc phương thức acquire lease có thời hạn.

### 9.3. Không để một `close()` mang nhiều ý nghĩa bất ngờ

`close()` trên một handle có thể đóng tài nguyên vật lý, trả về pool hoặc giải phóng quyền truy cập. Cả ba hành vi đều hợp lệ trong những abstraction khác nhau, nhưng phải được mô tả. Không nên để người gọi phải biết implementation nội bộ mới hiểu được một `close()` thực hiện điều gì.

Một API nên tách `closePool()` khỏi `releaseLease()` nếu hai thao tác có phạm vi khác nhau và cùng xuất hiện ở một abstraction. Nếu kế thừa `AutoCloseable`, mô tả rõ `close()` đang kết thúc handle nào.

### 9.4. Giảm đường đi mà caller phải nhớ cleanup

`try-with-resources`, callback `withResource`, scope object và structured concurrency có thể làm cleanup tự nhiên hơn. Tuy nhiên, abstraction phải giữ được semantics và không che giấu thời điểm tài nguyên bị đóng.

Một `ResourceScope` có thể đăng ký nhiều tài nguyên và đóng chúng khi scope kết thúc. Hợp đồng cần nêu thứ tự đóng, hành vi khi đăng ký thất bại, xử lý tài nguyên được chuyển ownership ra ngoài và cách tổng hợp exception.

## 10. Mẫu hợp đồng ownership cho API

Đối với mỗi API tạo, cấp, nhận hoặc giải phóng tài nguyên, có thể ghi hợp đồng theo cấu trúc sau:

| Mục | Nội dung cần ghi |
| --- | --- |
| Resource | Loại tài nguyên và handle được trả về |
| Initial owner | Thành phần sở hữu trước lời gọi |
| Result owner | Thành phần sở hữu sau khi lời gọi thành công |
| Borrow scope | Thời gian hoặc phạm vi handle được phép sử dụng |
| Release operation | Phương thức trả/đóng/giải phóng |
| Transfer point | Thời điểm ownership chuyển giao |
| Failure behavior | Ai cleanup nếu khởi tạo, submit hoặc callback thất bại |
| Concurrency | Có thể sử dụng/đóng đồng thời không |
| Shutdown | Hành vi khi owner hoặc pool dừng |
| Observability | Metrics, log hoặc thông tin chẩn đoán liên quan |

Ví dụ hợp đồng cho một API lấy buffer từ pool:

```text
API: BufferLease acquire(int minimumCapacity)

Initial owner: BufferPool
Result owner: BufferPool tiếp tục sở hữu buffer vật lý
Borrower: Caller giữ BufferLease
Borrow scope: Từ khi acquire thành công đến khi lease.close()
Release: Gọi close() đúng một lần; implementation bảo vệ gọi lặp
Transfer: Quyền sử dụng được cấp khi acquire trả về thành công
Failure: Nếu acquire thất bại, pool không để lại buffer đang được borrower giữ
Concurrency: Lease không được dùng đồng thời từ nhiều thread
Shutdown: Pool ngừng cấp lease mới; lease đang mở được xử lý theo chính sách shutdown
Observability: Theo dõi active lease, thời gian giữ, wait time và số lần acquire timeout
```

Mẫu này buộc người thiết kế trả lời những câu hỏi dễ bị bỏ sót trước khi API được sử dụng rộng rãi.

## 11. Tiêu chí review API tài nguyên

Review nên kiểm tra hợp đồng ở cả mức kiểu dữ liệu, control flow, lỗi và vận hành. Một API không được xem là an toàn chỉ vì có `close()` hoặc implements `AutoCloseable`.

### 11.1. Ownership và chuyển giao

- [ ] Có thể xác định duy nhất owner của tài nguyên vật lý không?
- [ ] Caller có biết kết quả trả về là owned resource, borrowed handle hay view không?
- [ ] Thời điểm chuyển ownership có rõ và nhất quán giữa success/failure không?
- [ ] Có đường đi nào khiến cả caller và callee cùng nghĩ bên kia sẽ đóng không?
- [ ] Có đường đi nào khiến hai owner cùng đóng hoặc sử dụng sau khi chuyển giao không?
- [ ] Tài nguyên có thể bị giữ lâu hơn scope được công bố không?

### 11.2. Cleanup và lỗi

- [ ] Tài nguyên được đóng trong `finally`, `try-with-resources` hoặc scope tương đương không?
- [ ] Cleanup có chạy khi khởi tạo một phần, exception, timeout, cancellation và rejection không?
- [ ] Nếu đóng nhiều tài nguyên, lỗi đóng một tài nguyên có ngăn đóng phần còn lại không?
- [ ] Exception cleanup có làm mất exception gốc không?
- [ ] Đóng lặp có an toàn không, hay chỉ một owner được phép gọi?
- [ ] Có xác định trạng thái sau khi close thất bại không?

### 11.3. Đồng thời và bất đồng bộ

- [ ] API có công bố thread-safety và quy tắc chia sẻ handle không?
- [ ] Có thể gọi close trong lúc đang sử dụng không và kết quả là gì?
- [ ] Callback hoặc task có thể giữ resource vượt phạm vi callback không?
- [ ] Nếu submit task thất bại, ai đóng resource đã chuẩn bị?
- [ ] Cancellation và deadline có giải phóng lease, connection và buffer không?
- [ ] Completion được báo trước hay sau cleanup?

### 11.4. Pool và tái sử dụng

- [ ] `close()` của borrower trả lease hay đóng tài nguyên vật lý?
- [ ] Reset state có đầy đủ và an toàn không?
- [ ] Tài nguyên lỗi có bị loại khỏi pool không?
- [ ] Có giới hạn pool, queue, thời gian chờ và thời gian giữ không?
- [ ] Pool shutdown xử lý borrower đang giữ lease như thế nào?
- [ ] Có metric cho active, idle, pending, wait time, hold time và timeout không?

### 11.5. Tính dễ dùng và khả năng quan sát

- [ ] Tên API và kiểu trả về có gợi ý ownership không?
- [ ] Có thể dùng `try-with-resources` khi phù hợp không?
- [ ] Tài liệu có ví dụ cleanup đúng và cảnh báo về borrowed view không?
- [ ] Log/metric có đủ thông tin để tìm resource leak hoặc close failure không?
- [ ] Có cách kiểm tra tài nguyên còn mở khi component shutdown không?
- [ ] Hợp đồng có được kiểm thử ở nhánh lỗi và điều kiện cạnh tranh không?

## 12. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Trả resource mới nhưng không nói caller phải đóng | File/socket/connection bị rò rỉ | Nêu rõ ownership, dùng `AutoCloseable` và ví dụ try-with-resources |
| Trả borrowed view nhưng caller đóng owner | Component khác mất tài nguyên đang dùng | Trả kiểu view/lease rõ ràng, giới hạn quyền đóng |
| Cả caller và callee cùng đóng | Double close hoặc thao tác trên handle đã đóng | Chỉ định một owner, quy định transfer point |
| Không ai nhận trách nhiệm cleanup khi submit thất bại | Resource bị rò rỉ trước khi task chạy | Caller cleanup nếu task không được nhận |
| Callback giữ resource sang task async | Task truy cập resource đã đóng | Chuyển ownership hoặc cung cấp async API quản lý lifetime |
| Pool trả resource chưa reset | Rò rỉ dữ liệu hoặc trạng thái giữa request | Reset, validate hoặc evict trước khi tái sử dụng |
| Close không phối hợp với thao tác đang chạy | Race condition, lỗi I/O hoặc use-after-free | Công bố semantics và đồng bộ vòng đời |
| Nuốt exception trong close | Không phát hiện cleanup failure | Giữ exception, suppressed exception và metric |
| Dùng Cleaner làm cleanup chính | Tài nguyên được giải phóng muộn, không xác định | Đóng tường minh theo owner và scope |
| Service shutdown executor dùng chung | Làm gián đoạn component khác | Phân biệt injected executor và executor tự sở hữu |

## 13. Kiểm thử hợp đồng ownership

Kiểm thử nên xác nhận hành vi vòng đời quan sát được, không chỉ kiểm tra một phương thức `close()` được gọi trong happy path.

### 13.1. Kiểm thử đường đi bình thường

- Tạo hoặc acquire tài nguyên thành công.
- Caller sử dụng tài nguyên trong phạm vi hợp lệ.
- Kết thúc scope và xác nhận tài nguyên được trả/đóng đúng một lần.
- Xác nhận owner gốc vẫn hoạt động nếu borrower chỉ trả lease.

### 13.2. Kiểm thử đường đi lỗi

- Constructor hoặc factory thất bại sau khi đã cấp phát một phần.
- Callback ném exception.
- Task bị executor từ chối.
- I/O timeout hoặc cancellation xảy ra khi đang sử dụng.
- Một trong nhiều thao tác close ném exception.
- Pool validation hoặc reset thất bại.

Ở mỗi trường hợp, xác định owner tại thời điểm lỗi và xác nhận cleanup đúng bên chịu trách nhiệm. Nếu tài nguyên vật lý được pool quản lý, kiểm tra nó được trả về hoặc evict phù hợp, không chỉ kiểm tra lease đã đóng.

### 13.3. Kiểm thử cạnh tranh

Với API hỗ trợ nhiều thread, kiểm thử các tình huống close đồng thời, hai borrower tranh chấp, shutdown trong lúc lease đang mở và cancellation trong lúc I/O. Dùng synchronization barrier hoặc latch để tạo điều kiện cạnh tranh có thể lặp lại; tránh dựa vào `sleep()` để đoán thời điểm.

Các thuộc tính quan trọng cần xác nhận:

- Một tài nguyên vật lý không được cấp cho hai borrower độc quyền cùng lúc.
- Lease đóng lặp không trả tài nguyên về pool nhiều lần nếu hợp đồng cho phép close lặp.
- Resource không được sử dụng sau khi lease hết hiệu lực.
- Shutdown không làm rò rỉ tài nguyên đang được quản lý.
- Một borrower lỗi không làm hỏng lease của borrower khác.

### 13.4. Kiểm thử rò rỉ theo thời gian

Chạy nhiều chu kỳ acquire/use/release và theo dõi số lượng tài nguyên đang mở. Sau khi tải dừng và cleanup hoàn tất, số lượng nên trở về mức nền theo chính sách pool. Với pool giữ idle resource, không đòi hỏi số lượng vật lý về 0; cần phân biệt active lease với idle resource còn được pool sở hữu.

Có thể quan sát file descriptor, socket, thread count, direct memory, pool active/idle và số lease chưa đóng. Một bài test có giá trị cần xác định ngưỡng và thời gian chờ cleanup phù hợp, tránh kết luận rò rỉ chỉ vì GC hoặc eviction chưa chạy ngay.

## 14. Ví dụ review một API chưa rõ ownership

Giả sử có API:

```java
public InputStream getReport(String reportId) {
    return reportStore.open(reportId);
}
```

Tên `getReport()` không cho biết stream mới được tạo và caller phải đóng, hay stream thuộc `reportStore` và chỉ được mượn. Nếu caller không biết, hai lỗi đều có thể xảy ra: quên đóng stream hoặc đóng stream mà component khác đang sử dụng.

Nếu caller sở hữu stream, có thể đổi tên và ghi rõ hợp đồng:

```java
/**
 * Opens a new report stream. The caller owns the returned stream
 * and must close it after use.
 */
public InputStream openReport(String reportId) throws IOException {
    return reportStore.open(reportId);
}
```

Nếu stream chỉ được mượn trong callback, API có thể quản lý vòng đời:

```java
public <T> T withReport(String reportId, IOFunction<InputStream, T> action)
        throws IOException {
    try (InputStream input = reportStore.open(reportId)) {
        return action.apply(input);
    }
}
```

Trong trường hợp callback, tài liệu cần nêu stream chỉ hợp lệ trong lúc callback chạy và không được giữ để sử dụng sau đó. Nếu caller cần xử lý bất đồng bộ, nên có một API async khác quản lý stream đến khi task hoàn tất.

Review cũng cần kiểm tra `reportStore.open()` có thể trả về null hay không, ai cleanup nếu khởi tạo thất bại, exception của callback có được giữ lại khi close lỗi không và `reportStore` có còn sống trong toàn bộ thời gian stream được sử dụng không.

## 15. Tích hợp ownership với vòng đời ứng dụng

Tài nguyên cấp application scope cần được tạo và đóng theo lifecycle của ứng dụng. Ví dụ HTTP client, connection pool, scheduler, executor và buffer allocator thường được khởi tạo khi component bắt đầu và đóng khi component dừng.

Thứ tự shutdown có ý nghĩa. Một trình tự phổ biến là:

1. Ngừng nhận request hoặc task mới.
2. Ngừng cấp lease mới từ pool.
3. Chờ request và task đang chạy hoàn tất trong thời hạn cho phép.
4. Hủy hoặc timeout công việc còn lại theo chính sách.
5. Trả hoặc đóng tài nguyên mà component sở hữu.
6. Đóng client, pool và executor theo quan hệ phụ thuộc.
7. Ghi nhận cleanup failure và xác nhận số tài nguyên còn mở.

Nếu đóng HTTP client hoặc DB pool trước khi request đang chạy kết thúc, request có thể lỗi giữa chừng. Nếu chờ vô hạn, shutdown có thể không hoàn tất. Vì vậy, cần deadline cho drain và một chính sách xử lý task còn lại.

Với dependency injection, phải phân biệt bean do container tạo và bean được inject từ bên ngoài. Component chỉ nên đóng tài nguyên mà nó sở hữu theo hợp đồng container. Không gọi `close()` trên dependency dùng chung nếu component chỉ là borrower.

## 16. Nguyên tắc thực hành

- Chỉ định một owner chịu trách nhiệm vòng đời của mỗi tài nguyên vật lý.
- Phân biệt owned resource, borrowed handle, lease và view trong API.
- Ghi rõ transfer point và ai cleanup khi lời gọi thất bại.
- Dùng `AutoCloseable`/`Closeable` và `try-with-resources` cho tài nguyên có vòng đời xác định.
- Mô tả rõ semantics của `close()`: đóng vật lý, trả về pool hay kết thúc lease.
- Xác định close có idempotent, thread-safe và phối hợp với thao tác đang chạy hay không.
- Với async task, bảo đảm tài nguyên sống đủ lâu và có owner khi submit, cancel hoặc timeout.
- Với pool, reset state trước khi cấp lại và loại bỏ tài nguyên không thể xác minh an toàn.
- Không để borrower shutdown executor, client hoặc pool mà nó không sở hữu.
- Kiểm thử ownership ở happy path, exception, rejection, cancellation, shutdown và cạnh tranh.
- Theo dõi active lease, thời gian giữ, resource count và cleanup failure để phát hiện rò rỉ.

Hợp đồng ownership tốt giúp người dùng API biết chính xác quyền sử dụng và trách nhiệm cleanup của mình. Khi owner, borrower, transfer point, scope và hành vi lỗi được công bố rõ, tài nguyên ít bị đóng nhầm hoặc bỏ quên hơn, còn người review có thể đánh giá vòng đời từ cấu trúc API thay vì suy đoán từ implementation.
