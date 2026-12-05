# Phân biệt tài nguyên sở hữu riêng và tài nguyên mượn

Trong một ứng dụng runtime, một thành phần có thể tạo, mở hoặc lấy một tài nguyên để phục vụ công việc. Thành phần đó cần biết mình có trách nhiệm kết thúc vòng đời tài nguyên hay chỉ được quyền sử dụng trong một khoảng thời gian. Sự khác biệt này là **quyền sở hữu tài nguyên (ownership)**.

Nếu ranh giới sở hữu không rõ, ứng dụng dễ gặp hai nhóm lỗi đối lập: giải phóng tài nguyên khi thành phần khác vẫn đang dùng, hoặc không giải phóng vì mọi thành phần đều nghĩ rằng nơi khác sẽ làm việc đó. Hậu quả có thể là lỗi đọc/ghi trên tài nguyên đã đóng, dữ liệu không nhất quán, kết nối bị trả về pool quá sớm, file descriptor bị cạn hoặc bộ nhớ off-heap tăng dần.

Quản lý ownership là một phần của quản lý tài nguyên runtime. Nó áp dụng cho heap và off-heap, thread, file, socket, connection pool, buffer và cả những hạn mức logic như semaphore permit. Mục tiêu là xác định rõ ai được sử dụng tài nguyên, ai chịu trách nhiệm thu hồi và thời điểm trách nhiệm đó kết thúc.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt tài nguyên sở hữu riêng, tài nguyên mượn, tài nguyên được chuyển giao, tài nguyên chia sẻ và tài nguyên lấy từ pool.
- Xác định chủ sở hữu, người sử dụng và thời hạn sống của một tài nguyên.
- Thiết kế API thể hiện rõ thành phần nào được phép đóng, trả về hoặc chuyển giao tài nguyên.
- Quản lý đúng vòng đời của connection, socket, file, thread và off-heap buffer.
- Nhận biết lỗi use-after-close, double close, resource leak và trả tài nguyên về pool quá sớm.
- Kiểm tra ownership trong luồng xử lý bất đồng bộ, khi có timeout, cancellation và shutdown.

## 1. Ownership là gì?

Ownership là trách nhiệm quản lý vòng đời của một tài nguyên. Chủ sở hữu quyết định khi nào tài nguyên được tạo hoặc lấy ra, ai được sử dụng nó, khi nào nó hết hiệu lực và cách giải phóng hoặc trả lại nó.

Cần phân biệt ba vai trò:

- **Chủ sở hữu (owner):** thành phần chịu trách nhiệm kết thúc vòng đời tài nguyên, ví dụ đóng file, đóng socket, giải phóng vùng nhớ native, shutdown executor hoặc trả tài nguyên về pool.
- **Người mượn (borrower):** thành phần được cấp quyền sử dụng tài nguyên trong một phạm vi hoặc thời hạn nhất định. Người mượn phải tuân thủ hợp đồng sử dụng và không tự ý kết thúc vòng đời của tài nguyên nếu không được giao trách nhiệm đó.
- **Người dùng (consumer):** thành phần thực hiện thao tác trên tài nguyên. Consumer có thể đồng thời là owner hoặc borrower, tùy thiết kế.

Ví dụ, một service mở file để đọc cấu hình là owner của file handle và phải đóng nó sau khi đọc xong. Một hàm nhận InputStream từ caller chỉ để phân tích dữ liệu có thể là borrower; nếu hợp đồng nói caller giữ quyền sở hữu, hàm không được tự đóng stream. Ngược lại, nếu API nhận stream với cam kết nhận luôn trách nhiệm đóng, ownership đã được chuyển sang API đó.

Ownership không chỉ là câu hỏi “ai gọi close?”. Nó còn trả lời:

- Tài nguyên thuộc về phạm vi nào: một câu lệnh, một request, một session, một component hay toàn bộ tiến trình?
- Ai có quyền sử dụng và có thể sử dụng trong bao lâu?
- Tài nguyên có được chia sẻ đồng thời không?
- Điều gì xảy ra khi thao tác lỗi, timeout, cancellation hoặc tiến trình shutdown?
- Khi trả hoặc đóng tài nguyên, những tham chiếu và tác vụ đang sử dụng nó được xử lý thế nào?

## 2. Năm mô hình ownership thường gặp

### 2.1. Sở hữu riêng (exclusive ownership)

Một thành phần có quyền quản lý vòng đời của tài nguyên và chịu trách nhiệm giải phóng nó. Những thành phần khác có thể được mượn quyền sử dụng tạm thời, nhưng không tự ý đóng hoặc chuyển giao tài nguyên.

Ví dụ:

- Một repository mở file và chịu trách nhiệm đóng file.
- Một component tạo ExecutorService và chịu trách nhiệm shutdown executor khi component dừng.
- Một object quản lý vùng nhớ native và chịu trách nhiệm giải phóng vùng nhớ đó.
- Một server socket được một server component sở hữu và đóng khi server ngừng nhận kết nối.

Mô hình này dễ suy luận vì có một nơi chịu trách nhiệm cuối cùng. Nên ưu tiên ownership rõ ràng theo phạm vi nhỏ: request sở hữu stream của request; component sở hữu pool của component; ứng dụng sở hữu executor dùng chung của ứng dụng.

### 2.2. Mượn tài nguyên (borrowing)

Borrower chỉ được sử dụng tài nguyên theo hợp đồng. Quyền sử dụng có thể giới hạn bởi phạm vi gọi hàm, một lease, một lock hoặc một thời hạn. Borrower không được đóng, trả về pool hay tiếp tục sử dụng sau khi quyền mượn kết thúc.

Ví dụ, hàm nhận Connection từ caller để chạy một truy vấn. Nếu caller sở hữu connection, hàm chỉ tạo và đóng PreparedStatement/ResultSet do chính nó mở; hàm không đóng Connection.

~~~java
void loadCustomer(Connection connection, long customerId)
        throws SQLException {
    String sql = "SELECT id, name FROM customers WHERE id = ?";

    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.setLong(1, customerId);

        try (ResultSet resultSet = statement.executeQuery()) {
            if (resultSet.next()) {
                System.out.println(resultSet.getString("name"));
            }
        }
    }
    // Connection vẫn thuộc caller và vẫn còn hiệu lực.
}
~~~

Trong ví dụ này, hàm mượn Connection nhưng sở hữu các statement và result set do nó tạo. Ownership có thể khác nhau ở từng cấp tài nguyên trong cùng một thao tác.

Borrowing thường phù hợp khi:

- Hàm chỉ cần thao tác trên tài nguyên trong thời gian ngắn.
- Caller cần sử dụng lại tài nguyên sau khi hàm trả về.
- Nhiều hàm phối hợp trên cùng một transaction hoặc session.
- Component quản lý tài nguyên muốn giữ quyền kiểm soát thời điểm đóng.

Borrower cần tuân thủ hợp đồng về thread-safety, thời gian sử dụng và khả năng lưu giữ tham chiếu. Một tài nguyên không thread-safe không tự nhiên trở nên an toàn chỉ vì được truyền qua nhiều hàm.

### 2.3. Chuyển giao ownership (ownership transfer)

Chuyển giao xảy ra khi owner hiện tại trao trách nhiệm quản lý vòng đời cho một thành phần khác. Sau khi chuyển giao thành công, owner cũ không được tiếp tục sử dụng hoặc giải phóng tài nguyên, trừ khi hợp đồng cho phép quyền chia sẻ rõ ràng.

Ví dụ, một API nhận InputStream và cam kết tự đóng nó sau khi xử lý. Caller đã chuyển ownership cho API:

~~~java
void importAndClose(InputStream input) throws IOException {
    try (InputStream ownedInput = input) {
        parseAndStore(ownedInput);
    }
}

void caller(Path path) throws IOException {
    InputStream input = Files.newInputStream(path);

    // Từ thời điểm gọi, importAndClose chịu trách nhiệm đóng input.
    importAndClose(input);

    // Không đọc hoặc đóng input lần nữa ở đây.
}
~~~

Đoạn code minh họa hợp đồng chuyển giao. Trong API thực tế, tên hàm, tài liệu và kiểu tham số nên nói rõ rằng hàm nhận ownership. Java không tự kiểm tra được mọi vi phạm ownership ở thời gian biên dịch, vì vậy quy ước API và review vẫn quan trọng.

Chuyển giao cũng có thể xảy ra khi đưa tài nguyên vào một hàng đợi để worker xử lý. Nếu worker nhận quyền sở hữu một file hoặc buffer, producer phải ngừng sử dụng sau khi enqueue thành công. Nếu enqueue thất bại, producer vẫn phải giữ trách nhiệm giải phóng. Vì vậy cần xác định rõ điểm chuyển giao là lúc nào và ai xử lý đường lỗi.

### 2.4. Chia sẻ ownership (shared ownership)

Nhiều thành phần cùng giữ quyền sử dụng một tài nguyên. Mô hình này cần cơ chế xác định thời điểm tài nguyên không còn được ai sử dụng và ai có quyền giải phóng cuối cùng.

Ví dụ gồm cache dùng chung, connection pool, bộ đệm dùng chung hoặc một service singleton có vòng đời toàn ứng dụng. Shared ownership phức tạp hơn vì một thành phần có thể muốn đóng tài nguyên trong khi thành phần khác vẫn đang sử dụng.

Một số cách kiểm soát:

- Có một owner cấp cao duy nhất quản lý vòng đời, các thành phần khác chỉ mượn.
- Dùng reference counting khi số lượng chủ thể tham gia có thể thay đổi và thư viện hỗ trợ an toàn.
- Dùng lock, read/write lock hoặc cơ chế đồng bộ phù hợp để ngăn đóng trong lúc đang sử dụng.
- Dùng lease có thời hạn và quy tắc gia hạn/thu hồi rõ ràng.
- Dùng lifecycle manager điều phối thứ tự dừng các component.

Trong nhiều ứng dụng, mô hình “một owner, nhiều borrower” dễ kiểm soát hơn việc cho mọi consumer quyền đóng cùng một tài nguyên.

CPU có điểm khác với file, socket hoặc buffer: một request không sở hữu một phần CPU cố định để đóng lại. Bộ lập lịch của hệ điều hành và runtime phân phối thời gian CPU theo giới hạn máy chủ hoặc container. Ứng dụng quản lý năng lực này gián tiếp bằng cách giới hạn số task đang chạy, đặt quota hoặc semaphore permit và điều tiết tốc độ nhận việc. Component sở hữu executor hoặc admission controller chịu trách nhiệm quản lý các giới hạn đó; task chỉ sử dụng năng lực xử lý trong lúc chạy và không được tự ý thay đổi ngân sách dùng chung.

### 2.5. Mượn từ pool (pooled lease)

Pool sở hữu tài nguyên vật lý và cấp cho consumer một quyền sử dụng tạm thời. Consumer nhận một handle hoặc lease; khi hoàn tất, consumer trả lease về pool. Việc trả lease thường không đồng nghĩa đóng tài nguyên vật lý.

Ví dụ, connection pool sở hữu các kết nối database vật lý. Request mượn một Connection proxy. Khi request gọi close, proxy thường trả connection về pool để request khác sử dụng. Nếu borrower giữ connection quá lâu hoặc quên close, pool thiếu kết nối sẵn sàng. Nếu borrower dùng connection sau khi đã close, nó có thể đang thao tác trên một connection đã được cấp cho request khác.

~~~java
try (Connection connection = dataSource.getConnection()) {
    loadCustomer(connection, customerId);
}
// close trả connection về pool theo hợp đồng của DataSource.
~~~

Đối với pooled resource, cần phân biệt:

- **Tài nguyên vật lý:** do pool tạo, cấu hình, kiểm tra và hủy.
- **Lease/handle:** đại diện cho quyền sử dụng trong một khoảng thời gian.
- **Borrower:** sử dụng lease và phải trả nó đúng một lần khi xong.
- **Pool:** theo dõi tài nguyên đang rảnh, đang mượn, bị lỗi hoặc cần loại bỏ.

Không được giữ một lease sau khi trả về pool. Không nên chia sẻ một connection đang được mượn cho nhiều request đồng thời trừ khi driver và thiết kế transaction cho phép rõ ràng.

## 3. Bảng so sánh quyền sở hữu và trách nhiệm

| Mô hình | Ai được sử dụng? | Ai chịu trách nhiệm giải phóng? | Rủi ro chính |
|---|---|---|---|
| Sở hữu riêng | Owner và borrower được owner cho phép | Owner | Owner quên đóng hoặc đóng khi borrower còn dùng |
| Mượn | Borrower trong phạm vi/thời hạn được cấp | Owner ban đầu | Borrower đóng nhầm hoặc dùng sau khi hết hạn |
| Chuyển giao | Thành phần nhận ownership | Thành phần nhận sau điểm chuyển giao | Cả hai bên cùng đóng hoặc đều nghĩ bên kia sẽ đóng |
| Chia sẻ | Nhiều consumer theo hợp đồng | Owner chung hoặc cơ chế quản lý cuối cùng | Một consumer đóng quá sớm; đồng bộ không đầy đủ |
| Pool/lease | Borrower trong thời gian giữ lease | Pool sở hữu tài nguyên vật lý; borrower trả lease | Quên trả, trả hai lần hoặc dùng lease đã hết hạn |

Cùng một loại tài nguyên có thể đi qua nhiều mô hình trong vòng đời. Một server có thể sở hữu listening socket, chuyển accepted socket cho một connection handler, rồi handler mượn buffer từ buffer pool và trả buffer sau khi xử lý. Cần mô tả ownership riêng cho từng đối tượng, thay vì giả định tất cả tài nguyên trong một request có cùng owner.

## 4. Xác định ranh giới ownership theo vòng đời

Một vòng đời điển hình có thể biểu diễn bằng các trạng thái:

1. **Chưa cấp phát:** chưa có tài nguyên hoặc chưa có quyền sử dụng.
2. **Được tạo hoặc acquire:** một owner tạo tài nguyên hoặc lấy lease từ pool.
3. **Đang sử dụng:** owner hoặc borrower thao tác theo hợp đồng.
4. **Chuyển giao hoặc chia sẻ:** quyền và trách nhiệm thay đổi theo một điểm chuyển giao xác định.
5. **Đóng, release hoặc return:** tài nguyên được giải phóng hoặc trả lại pool.
6. **Đã kết thúc:** handle không còn hợp lệ; không được sử dụng lại.

Sơ đồ dưới đây thể hiện vòng đời cơ bản của tài nguyên được mượn từ pool:

~~~mermaid
stateDiagram-v2
    [*] --> Available: Pool tạo và quản lý
    Available --> Leased: Borrower acquire thành công
    Leased --> InUse: Bắt đầu sử dụng
    InUse --> Returned: Borrower release đúng hợp đồng
    Leased --> Returned: Hủy trước khi dùng
    Returned --> Available: Pool kiểm tra và tái sử dụng
    InUse --> Invalid: Phát hiện lỗi hoặc lease hết hạn
    Invalid --> Destroyed: Pool loại bỏ tài nguyên
    Available --> Destroyed: Pool shutdown hoặc hết hạn
    Destroyed --> [*]
~~~

Với tài nguyên sở hữu riêng, trạng thái thường đơn giản hơn: owner tạo, sử dụng, rồi đóng. Với tài nguyên chia sẻ, cần thêm trạng thái đang được tham chiếu hoặc đang có borrower hoạt động. Với tài nguyên bất đồng bộ, vòng đời có thể kéo dài sau khi hàm gọi đã trả về; do đó điểm release phải gắn với thời điểm công việc thực sự hoàn tất.

Một thiết kế tốt phải trả lời rõ các câu hỏi sau:

- Ai tạo hoặc acquire tài nguyên?
- Ownership bắt đầu tại thời điểm nào?
- Hàm nhận tài nguyên là borrower hay owner mới?
- Có được lưu tài nguyên vào field hoặc truyền sang thread khác không?
- Ai xử lý khi khởi tạo dở dang hoặc thao tác thất bại?
- Ai release trong đường thành công, exception, timeout và cancellation?
- Làm sao ngăn sử dụng sau khi release?
- Shutdown component nào trước để không đóng tài nguyên khi consumer vẫn hoạt động?

## 5. Ownership trong Java: try-with-resources và AutoCloseable

Java cung cấp giao diện AutoCloseable và cấu trúc try-with-resources để biểu diễn tài nguyên có thao tác close. Khi thoát khỏi block, Java tự gọi close, kể cả khi có exception. Nhiều tài nguyên như InputStream, OutputStream, Connection, Statement và ResultSet hỗ trợ cơ chế này.

~~~java
try (BufferedInputStream buffered =
         new BufferedInputStream(Files.newInputStream(path))) {
    parse(buffered);
}
~~~

Khi khai báo nhiều resource trong cùng try-with-resources, Java đóng chúng theo thứ tự ngược với thứ tự khai báo. Một wrapper như BufferedInputStream cũng thường đóng stream nền mà nó bọc, vì vậy chỉ cần quản lý handle ngoài cùng nếu wrapper chịu trách nhiệm đóng handle bên dưới. Việc đóng lồng nhau cần tuân theo hợp đồng của từng API.

Khi một exception xảy ra trong block và close cũng phát sinh exception, Java giữ exception chính và ghi nhận lỗi khi đóng dưới dạng suppressed exception. Điều này giúp không làm mất lỗi gốc trong quá trình dọn dẹp.

Một nguyên tắc hữu ích là **đóng tài nguyên ở đúng phạm vi sở hữu**. Nếu một method tạo file stream, method đó thường đóng stream. Nếu method nhận stream mượn từ caller, nó không đóng stream. Nếu method nhận ownership, tài liệu API cần nói rõ method sẽ đóng stream kể cả khi xử lý thất bại.

Có thể thể hiện hai hợp đồng khác nhau bằng tên và tài liệu:

~~~java
// Borrowed: caller vẫn sở hữu stream.
void parseBorrowed(InputStream input) throws IOException {
    parse(input);
}

// Owned: method nhận trách nhiệm đóng stream.
void parseOwned(InputStream input) throws IOException {
    try (InputStream owned = input) {
        parse(owned);
    }
}
~~~

Java không có hệ thống borrow checker như một số ngôn ngữ. Sau khi resource đã đóng, tham chiếu Java vẫn có thể tồn tại; compiler không đảm bảo rằng tham chiếu đó không bị dùng lại. Vì vậy, cần giới hạn phạm vi biến, tránh lưu handle đã mượn vào field dài hạn và ghi rõ hợp đồng ownership.

## 6. Áp dụng ownership cho các tài nguyên runtime

### 6.1. File và socket

Thành phần mở file hoặc socket thường là owner và phải đóng nó trong mọi đường thoát. Nếu socket được chuyển cho connection handler, server không được tiếp tục đóng socket theo vòng đời của handler, trừ khi shutdown đang điều phối việc dừng toàn bộ kết nối.

Với server socket:

- Server component sở hữu listening socket.
- Server accept một client socket.
- Ownership client socket được chuyển cho connection handler khi bàn giao thành công.
- Handler đóng client socket khi session kết thúc.
- Server đóng listening socket khi ngừng nhận kết nối.
- Khi shutdown, server yêu cầu handler dừng và chờ các handler giải phóng socket theo deadline.

Cần tránh đóng cùng một socket từ nhiều nơi không phối hợp. Việc close có thể làm thao tác đọc/ghi đang chờ thất bại; đó có thể là cơ chế hủy hợp lệ khi shutdown, nhưng phải là hành vi có chủ đích.

### 6.2. Connection pool

DataSource hoặc pool component sở hữu pool và kết nối vật lý. Request chỉ sở hữu lease/handle được cấp. Request cần đóng handle trong finally hoặc try-with-resources để trả về pool.

Không giữ connection lâu hơn phạm vi truy vấn hoặc transaction cần thiết. Tránh thực hiện gọi HTTP, chờ người dùng hoặc tính toán kéo dài khi vẫn đang giữ connection. Thời gian giữ connection càng dài, số connection cần thiết để phục vụ cùng một throughput càng lớn.

Nếu connection bị lỗi, borrower cần tuân thủ API để đánh dấu hoặc loại bỏ connection hỏng. Không nên tự đóng socket vật lý nằm bên dưới proxy của pool nếu API không cho phép. Nếu một lease bị bỏ quên, leak detection có thể ghi nhận thời gian mượn kéo dài; log này là tín hiệu điều tra, không phải bằng chứng duy nhất rằng có lỗi.

### 6.3. Thread và ExecutorService

Thread pool hoặc ExecutorService thường thuộc quyền sở hữu của component tạo ra nó. Component đó phải quyết định lúc nào ngừng nhận task, chờ task đang chạy và kết thúc worker.

Task được executor thực thi không sở hữu worker thread. Task không được gọi shutdown trên executor dùng chung chỉ vì task của nó đã hoàn thành. Một service nhận ExecutorService từ bên ngoài thường chỉ mượn quyền submit task, trừ khi hợp đồng nói rõ service nhận ownership.

~~~java
final class ReportService {
    private final ExecutorService executor;

    // Executor được inject từ bên ngoài: ReportService chỉ mượn.
    ReportService(ExecutorService executor) {
        this.executor = executor;
    }

    Future<Report> generateAsync() {
        return executor.submit(this::generate);
    }

    private Report generate() {
        // Tạo report.
        return new Report();
    }
}
~~~

Ở ví dụ này, lifecycle manager hoặc component đã tạo executor chịu trách nhiệm shutdown. Khi dừng ứng dụng, nên ngừng nhận công việc mới, chờ task hiện tại trong khoảng thời gian xác định, sau đó mới yêu cầu hủy các task còn lại nếu cần. Không nên shutdown executor ngay trong một request thông thường.

### 6.4. Heap và object Java

Heap object được garbage collector thu hồi khi không còn reachable từ các GC root. Tuy vậy, ownership logic vẫn cần thiết. Một cache, listener, static collection hoặc callback có thể giữ tham chiếu khiến object tồn tại lâu hơn dự kiến. Đây là dạng leak do giữ tham chiếu, dù không có thao tác close.

Một component quản lý cache nên có giới hạn kích thước, eviction policy và lifecycle rõ ràng. Khi một component dừng, nó cần tháo listener hoặc xóa tham chiếu mà nó đã đăng ký nếu hợp đồng yêu cầu. Việc chuyển object reference cho consumer không nhất thiết chuyển ownership nghiệp vụ của object.

### 6.5. Off-heap memory và buffer

Vùng nhớ off-heap không được garbage collector quản lý giống heap object thông thường. API cấp phát có thể yêu cầu release rõ ràng hoặc cung cấp một scope/arena có thể đóng. Thành phần tạo vùng nhớ hoặc sở hữu arena phải chịu trách nhiệm giải phóng khi mọi thao tác sử dụng đã kết thúc.

Với buffer pool, pool sở hữu vùng nhớ vật lý còn borrower sở hữu lease. Borrower phải trả buffer đúng một lần. Không được giữ ByteBuffer sau khi trả về pool, vì buffer có thể đã được cấp cho một consumer khác và dữ liệu có thể bị ghi đè.

~~~java
ByteBuffer buffer = bufferPool.acquire();

try {
    buffer.clear();
    readDataInto(buffer);
    buffer.flip();
    process(buffer);
} finally {
    bufferPool.release(buffer);
}

// Không đọc hoặc ghi buffer sau release.
~~~

Ví dụ giả định bufferPool cung cấp hợp đồng acquire/release tương ứng. Trong triển khai thực tế, cần kiểm tra API có hỗ trợ release khi exception, buffer có thể được chia sẻ hay không và consumer có thể giữ slice/duplicate hay không. Slice hoặc duplicate vẫn tham chiếu vùng nhớ nền, nên việc trả buffer khi view còn được sử dụng có thể gây lỗi dữ liệu khó phát hiện.

Với API quản lý native memory theo scope, chỉ đóng scope sau khi tất cả thao tác dùng vùng nhớ đã hoàn tất. Không được để task bất đồng bộ tiếp tục truy cập vùng nhớ sau khi scope bị đóng.

## 7. Ownership trong xử lý bất đồng bộ

Một lỗi phổ biến là chuyển tham chiếu tài nguyên sang thread khác trong khi owner cũ đã đóng hoặc trả tài nguyên. Hàm gọi có thể kết thúc rất nhanh, nhưng task bất đồng bộ vẫn đang chạy.

Ví dụ sai về mặt vòng đời:

~~~java
void handleRequest() throws IOException {
    try (InputStream input = openRequestBody()) {
        executor.submit(() -> parse(input));
    }
    // Block kết thúc và input bị đóng trong khi task có thể chưa chạy xong.
}
~~~

Task có thể bắt đầu sau khi input đã đóng. Có hai cách thiết kế thường gặp:

1. Giữ ownership ở component điều phối và chỉ release sau khi task hoàn tất.
2. Tạo bản sao dữ liệu hoặc chuyển ownership cho task, để task tự đóng khi hoàn tất.

Ví dụ chuyển ownership sang task sau khi submit thành công:

~~~java
void handleRequest() throws IOException {
    InputStream input = openRequestBody();

    try {
        executor.submit(() -> {
            try (InputStream ownedInput = input) {
                parse(ownedInput);
            } catch (IOException exception) {
                recordFailure(exception);
            }
        });
        // Ownership đã chuyển cho task sau khi submit thành công.
    } catch (RejectedExecutionException exception) {
        // Submit thất bại: caller vẫn là owner và phải đóng.
        input.close();
        throw exception;
    }
}
~~~

Đây là ví dụ minh họa hợp đồng ownership. Hệ thống thực tế còn cần quy định xử lý khi task bị hủy trước khi chạy, khi executor shutdown hoặc khi task bị loại khỏi queue. Nếu task chưa bắt đầu, khối try-with-resources bên trong task sẽ không chạy; do đó cần một cơ chế quản lý task/lease để release tài nguyên trong cả trường hợp task bị loại bỏ. Một phương án khác là đọc dữ liệu thành byte array có giới hạn trước khi submit, để task nhận dữ liệu độc lập với stream của request.

Đối với xử lý bất đồng bộ, hãy xác định rõ:

- Thời điểm submit thành công có phải là điểm chuyển giao không?
- Ai đóng tài nguyên nếu submit bị từ chối?
- Ai đóng nếu task bị hủy trước khi bắt đầu?
- Ai giải phóng khi task đang chạy bị interrupt?
- Tài nguyên có an toàn khi truy cập từ nhiều thread không?
- Deadline của task có ngắn hơn thời gian sống của tài nguyên không?

Cancellation không tự động giải phóng mọi tài nguyên. Task phải phản ứng với interrupt hoặc cancellation token, thoát khỏi thao tác có kiểm soát và chạy phần cleanup cần thiết.

## 8. Lease, timeout và giới hạn thời gian mượn

Lease là quyền sử dụng tài nguyên trong một khoảng thời gian. Nó thường được dùng với connection pool, distributed lock, worker lease hoặc tài nguyên được quản lý bởi một service trung tâm.

Một lease nên xác định:

- Thời điểm bắt đầu và hết hạn.
- Có được gia hạn không và điều kiện gia hạn.
- Có thể release sớm không.
- Điều gì xảy ra nếu borrower chết hoặc mất kết nối.
- Có fencing token hoặc generation để ngăn borrower cũ tiếp tục ghi sau khi lease đã được cấp cho borrower mới hay không.

Timeout khi acquire giới hạn thời gian chờ để lấy tài nguyên. Timeout khi sử dụng giới hạn thời gian giữ hoặc thao tác trên tài nguyên. Hai timeout này có mục đích khác nhau.

Ví dụ, request chờ connection tối đa 100 ms để lấy từ pool. Sau khi lấy được, transaction có query timeout 1 giây và request deadline tổng 2 giây. Nếu caller timeout nhưng query vẫn chạy, connection có thể vẫn bị giữ. Driver hoặc tầng truy cập dữ liệu cần hỗ trợ cancellation phù hợp; caller phải chờ hoặc xử lý việc kết thúc thực tế trước khi trả connection.

Với distributed lease, hết hạn không nhất thiết dừng process cũ. Process có thể bị pause lâu rồi tiếp tục chạy sau khi lease đã hết hạn. Nếu process cũ vẫn ghi dữ liệu, nó có thể làm hỏng kết quả của owner mới. Fencing token tăng dần hoặc cơ chế xác thực generation ở phía nhận ghi giúp từ chối thao tác từ owner cũ.

## 9. Những lỗi ownership thường gặp

| Lỗi | Biểu hiện | Nguyên nhân thường gặp | Cách phòng tránh |
|---|---|---|---|
| Resource leak | Connection, file, socket hoặc buffer bị giữ mãi | Không có owner rõ ràng; thiếu cleanup trong đường lỗi | Chỉ định owner; dùng finally/try-with-resources; theo dõi thời gian mượn |
| Use-after-close | Đọc/ghi sau khi tài nguyên đã đóng hoặc trả về pool | Borrower giữ tham chiếu lâu hơn lease | Giới hạn scope; không lưu handle mượn vào field; kiểm tra trạng thái |
| Double close/release | Tài nguyên bị đóng hoặc trả hai lần | Nhiều thành phần cùng nghĩ mình là owner | Một owner duy nhất hoặc release idempotent theo hợp đồng |
| Premature close | Một consumer đóng khi consumer khác còn sử dụng | Shared ownership thiếu đồng bộ | Một lifecycle manager; ref count hoặc lock nếu cần |
| Ownership ambiguity | Không ai hoặc nhiều nơi chịu trách nhiệm cleanup | API không nói rõ borrowed hay owned | Ghi rõ hợp đồng trong tên hàm, tài liệu và kiểu wrapper |
| Pool starvation | Pool không còn tài nguyên sẵn sàng | Borrower quên trả hoặc giữ quá lâu | Try-with-resources; acquisition timeout; leak detection |
| Stale lease | Consumer cũ tiếp tục dùng sau khi lease hết hạn | Không kiểm tra expiry/generation | Fencing token, token generation và kiểm tra phía server |
| Async lifetime bug | Task chạy trên tài nguyên đã đóng | Caller release trước khi task hoàn tất | Chuyển ownership có kiểm soát hoặc giữ lease đến completion |
| Shutdown race | Component dừng khi task khác vẫn dùng tài nguyên | Thứ tự shutdown không rõ | Dừng nhận việc, drain, cancel có deadline, rồi release |

Double close không phải lúc nào cũng gây lỗi: một số API định nghĩa close là idempotent. Tuy nhiên, không nên dựa vào điều đó nếu hợp đồng không bảo đảm. Tương tự, leak detection có thể báo một thao tác giữ tài nguyên lâu nhưng chưa chắc là leak; cần xem xét thời gian xử lý và workload thực tế.

## 10. Quan sát ownership bằng metrics và log

Ownership có thể được kiểm tra qua các chỉ số cho thấy tài nguyên đang nằm ở đâu và được giữ trong bao lâu.

| Tài nguyên | Chỉ số nên theo dõi | Dấu hiệu cần điều tra |
|---|---|---|
| Connection pool | Active, idle, pending, acquisition latency, usage duration, timeout | Active luôn chạm max; pending tăng; thời gian giữ tăng |
| Thread pool | Active worker, queue depth, task duration, rejected task, shutdown duration | Queue tăng liên tục; task không kết thúc; từ chối tăng |
| File/socket | Open descriptor, số socket theo trạng thái, connection age | Số lượng tăng theo thời gian hoặc không giảm sau tải |
| Heap | Heap used sau GC, allocation rate, object retention | Dung lượng sau GC tăng dần; cache hoặc listener giữ tham chiếu |
| Off-heap | Direct buffer used/capacity, native memory, process RSS/container memory | Container memory tăng dù heap ổn định |
| Buffer pool | Borrowed count, available count, lease duration, failed acquire | Buffer mượn không được trả hoặc thời gian mượn bất thường |
| Lease/permit | In-flight count, acquire wait, timeout, expired lease | Permit không được release hoặc borrower tiếp tục sau expiry |

Log hữu ích nên có định danh tài nguyên hoặc lease, owner/component, thời điểm acquire, thời điểm release và kết quả. Tránh ghi dữ liệu nhạy cảm như nội dung request, credential hoặc thông tin kết nối bí mật. Với các tài nguyên có tần suất cao, nên dùng metrics tổng hợp và sampling thay vì log mọi thao tác.

Khi điều tra một nghi vấn leak, hãy so sánh số lượng đang mượn với số lượng được acquire và release theo cùng khoảng thời gian. Nếu active count không giảm sau khi tải giảm, tìm stack trace hoặc owner của các lease tồn đọng. Với JVM, thread dump, heap dump, Java Flight Recorder và Native Memory Tracking có thể cung cấp thêm bằng chứng. Luôn đối chiếu với giới hạn container và trạng thái dependency.

## 11. Thiết kế API để ownership dễ hiểu

API tốt làm rõ trách nhiệm ngay từ cách đặt tên, kiểu dữ liệu và tài liệu.

Một số nguyên tắc thực hành:

- Tên hàm thể hiện ownership khi cần, ví dụ `openOwnedStream`, `withBorrowedConnection` hoặc `acquireLease`.
- Nếu hàm nhận ownership, tài liệu phải nêu rõ hàm sẽ đóng hoặc release trong mọi đường thoát.
- Nếu hàm chỉ mượn, không đóng tài nguyên của caller và không giữ tham chiếu quá phạm vi đã cam kết.
- Dùng wrapper như Lease, Handle hoặc ResourceScope để gom thao tác release và trạng thái hiệu lực.
- Tránh trả về một tài nguyên đã đóng hoặc một handle mà caller không biết phải đóng.
- Hạn chế truyền tài nguyên có vòng đời dài vào object có vòng đời ngắn hoặc ngược lại nếu không có quy tắc quản lý.
- Khi chia sẻ, định nghĩa thread-safety, quyền đóng, thứ tự shutdown và cách consumer đăng ký/hủy đăng ký.
- Thiết kế cleanup có thể chạy khi có exception, cancellation và partial initialization.

Một wrapper lease đơn giản có thể giúp biểu diễn quyền mượn:

~~~java
interface Lease<T> extends AutoCloseable {
    T value();

    @Override
    void close();
}
~~~

Consumer sử dụng lease trong một phạm vi rõ ràng:

~~~java
try (Lease<Connection> lease = connectionPool.acquire()) {
    Connection connection = lease.value();
    loadCustomer(connection, customerId);
}
~~~

Ví dụ trên giả định close của Lease trả tài nguyên về pool và không đóng pool. Trong thư viện thực tế, cần xem hợp đồng của lease, đặc biệt là hành vi khi close nhiều lần, lease hết hạn và connection bị lỗi.

## 12. Ví dụ tổng hợp: xử lý request qua nhiều loại tài nguyên

Giả sử một API nhận file upload, xử lý nội dung, lưu dữ liệu vào database và gửi một tác vụ nền để lập chỉ mục.

Có thể phân công ownership như sau:

1. HTTP server sở hữu socket kết nối client và quản lý vòng đời request.
2. Request handler mượn request body stream trong thời gian xử lý request.
3. Nếu xử lý đồng bộ, handler đọc stream và để thành phần sở hữu request đóng theo hợp đồng của framework.
4. Handler acquire một connection lease, chạy transaction và trả lease ngay sau khi transaction hoàn tất.
5. Buffer được mượn từ buffer pool để đọc dữ liệu; handler trả buffer trong finally.
6. Nếu cần xử lý nền sau khi request kết thúc, handler phải chuyển dữ liệu đã sao chép hoặc chuyển ownership của một tài nguyên có vòng đời độc lập cho task.
7. Indexing service sở hữu executor và shutdown executor khi service dừng.
8. Worker nhận task phải giải phóng tài nguyên nó đã nhận ngay cả khi xử lý lỗi hoặc bị hủy.

Điểm chuyển giao phải xảy ra rõ ràng. Nếu task chỉ nhận một ByteBuffer view nhưng handler đã trả buffer nền về pool, task có thể đọc dữ liệu đã bị ghi đè. Nếu task nhận một stream của request nhưng request kết thúc trước khi task đọc xong, stream có thể đã đóng. Nếu task được enqueue nhưng bị loại khỏi queue khi shutdown, cơ chế hủy phải trả tài nguyên đã chuyển giao.

Một luồng xử lý có ownership rõ ràng:

~~~mermaid
flowchart TD
    A[Request handler] --> B[Mượn request body]
    B --> C[Mượn buffer từ pool]
    C --> D[Đọc và kiểm tra dữ liệu]
    D --> E[Mượn connection lease]
    E --> F[Ghi transaction]
    F --> G[Trả connection lease]
    G --> H[Trả buffer]
    H --> I{Cần xử lý nền?}
    I -- Không --> J[Kết thúc request]
    I -- Có --> K[Tạo payload độc lập hoặc chuyển ownership]
    K --> L[Submit task]
    L --> M[Worker xử lý và release tài nguyên của worker]
    M --> J
~~~

Nếu database ghi thành công nhưng submit task thất bại, ứng dụng cần chính sách nhất quán như transactional outbox hoặc retry có kiểm soát. Ownership của tài nguyên và tính nhất quán nghiệp vụ là hai vấn đề khác nhau nhưng có thể tương tác trong cùng luồng xử lý.

## 13. Checklist rà soát ownership

- [ ] Mỗi file, socket, connection, executor, buffer và vùng nhớ native có owner được xác định.
- [ ] API ghi rõ tài nguyên được mượn hay ownership được chuyển giao.
- [ ] Borrower biết phạm vi, thời hạn và quyền thao tác của mình.
- [ ] Mọi tài nguyên được acquire đều có đường release trong thành công, exception và cancellation.
- [ ] Tài nguyên từ pool được trả đúng một lần và không được dùng sau khi trả.
- [ ] Không đóng tài nguyên dùng chung khi consumer khác vẫn đang sử dụng.
- [ ] Task bất đồng bộ không dùng tài nguyên sau khi owner đã release.
- [ ] Có xử lý khi submit thất bại hoặc task bị hủy trước khi bắt đầu.
- [ ] Shutdown dừng nhận việc mới, drain hoặc cancel task có deadline rồi mới đóng tài nguyên nền.
- [ ] Metrics cho thấy số lượng đang mượn, thời gian mượn, thời gian chờ và số lần timeout.
- [ ] Có cách điều tra owner/stack trace của tài nguyên bị giữ lâu.
- [ ] Container memory budget tính đến cả heap, off-heap, native allocation và thread stack.

## Kết luận

Ownership xác định ai có quyền sử dụng tài nguyên và ai chịu trách nhiệm kết thúc vòng đời của nó. Tài nguyên sở hữu riêng cần một owner rõ ràng; tài nguyên mượn chỉ được sử dụng trong phạm vi và thời hạn được cấp; chuyển giao phải có điểm bàn giao xác định; chia sẻ cần cơ chế phối hợp; tài nguyên từ pool phải được trả bằng lease đúng hợp đồng.

Khi thiết kế API và luồng xử lý, hãy xác định owner ngay tại thời điểm tạo hoặc acquire, gắn release với đúng vòng đời, và kiểm tra các đường lỗi, timeout, cancellation cùng shutdown. Ranh giới ownership rõ ràng giúp tránh leak, use-after-close, trả pool quá sớm và các lỗi tranh chấp tài nguyên khó tái hiện.

