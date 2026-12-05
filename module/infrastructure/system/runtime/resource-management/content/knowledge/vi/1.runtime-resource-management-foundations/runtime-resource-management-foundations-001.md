# Tài nguyên hữu hạn và mô hình ứng dụng dùng chung tài nguyên

Một ứng dụng runtime luôn chạy trong một môi trường có giới hạn. CPU chỉ có một số lõi và một lượng thời gian xử lý nhất định; bộ nhớ có hạn; hệ điều hành giới hạn số file và socket mà tiến trình có thể mở; cơ sở dữ liệu chỉ chịu được một số kết nối đồng thời; các thread, hàng đợi và bộ đệm cũng tiêu thụ tài nguyên. Khi nhiều yêu cầu cùng đến, chúng cạnh tranh để sử dụng những tài nguyên này.

Quản lý tài nguyên runtime là việc kiểm soát cách ứng dụng cấp phát, chia sẻ, sử dụng và giải phóng tài nguyên trong suốt vòng đời của tiến trình. Phạm vi này bao gồm CPU, heap và off-heap, thread, file, socket, connection pool và buffer. Mục tiêu là giữ cho ứng dụng hoạt động ổn định dưới tải dự kiến, giới hạn tác động khi tải tăng đột biến, phát hiện sớm nghẽn hoặc rò rỉ và phục hồi có kiểm soát khi một tài nguyên cạn.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao tài nguyên runtime hữu hạn và vì sao nhiều yêu cầu phải chia sẻ chúng.
- Nhận biết các nhóm tài nguyên chính trong một ứng dụng, cùng giới hạn và dấu hiệu cạn kiệt thường gặp.
- Mô tả vòng đời cấp phát, sử dụng và thu hồi tài nguyên.
- Giải thích vai trò của pool, giới hạn đồng thời, hàng đợi, timeout và backpressure.
- Đọc các chỉ số cơ bản để phân biệt tải cao, tranh chấp tài nguyên và rò rỉ.

## 1. Tài nguyên runtime là hữu hạn

Tài nguyên runtime là những năng lực hoặc đối tượng mà ứng dụng cần trong lúc thực thi. Một số được cấp trực tiếp từ hệ điều hành hoặc phần cứng; một số được quản lý bởi runtime như JVM; một số là tài nguyên bên ngoài mà ứng dụng truy cập thông qua mạng.

| Tài nguyên | Ứng dụng sử dụng để làm gì | Điều gì có thể xảy ra khi cạn hoặc quá tải |
|---|---|---|
| CPU | Chạy mã, tính toán, mã hóa, giải nén và xử lý dữ liệu | Độ trễ tăng, hàng đợi công việc dài, request hết hạn; CPU quota có thể làm tiến trình bị throttling |
| Heap | Lưu object do ứng dụng tạo và quản lý bởi garbage collector | GC chạy thường xuyên, pause dài, allocation thất bại hoặc OutOfMemoryError |
| Off-heap và native memory | Lưu direct buffer, vùng nhớ native, thư viện native, một phần cấu trúc runtime | Tiến trình có thể bị hệ điều hành kết thúc vì vượt giới hạn bộ nhớ dù heap chưa đầy |
| Thread | Thực thi các tác vụ đồng thời | Tạo thread thất bại, chuyển ngữ cảnh tốn CPU, stack memory tăng, hệ thống khó phản hồi |
| File descriptor | Mở file, pipe và các đối tượng I/O do hệ điều hành quản lý | Không mở được file hoặc socket mới; lỗi có thể xuất hiện ở nhiều chức năng khác nhau |
| Socket và kết nối mạng | Giao tiếp với client, dịch vụ khác hoặc cơ sở dữ liệu | Kết nối bị từ chối, cạn cổng hoặc descriptor, timeout và lỗi mạng tăng |
| Connection pool | Tái sử dụng kết nối đến database hoặc dịch vụ bên ngoài | Request phải chờ mượn kết nối, timeout khi lấy kết nối, dịch vụ phía sau bị quá tải |
| Buffer và queue | Giữ dữ liệu tạm thời hoặc công việc đang chờ xử lý | Bộ nhớ tăng, độ trễ tích lũy, dữ liệu bị loại bỏ hoặc hệ thống ngừng nhận thêm việc |
| Cache | Giảm số lần truy cập dữ liệu hoặc tính toán lặp lại | Cache không giới hạn làm tăng bộ nhớ; cache quá nhỏ làm tăng tải lên nguồn dữ liệu |

Các giới hạn có thể đến từ nhiều tầng. Máy chủ có số CPU và dung lượng RAM vật lý nhất định; container có CPU quota và memory limit; hệ điều hành áp dụng giới hạn tiến trình; JVM đặt giới hạn heap và một số vùng nhớ; ứng dụng tự đặt giới hạn pool và hàng đợi; dịch vụ phụ thuộc cũng có quota riêng. Giới hạn thực tế của một luồng xử lý thường là giới hạn chặt nhất trong các tầng đó.

Vì vậy, “máy còn tài nguyên” không đồng nghĩa “ứng dụng còn có thể nhận thêm request”. Chẳng hạn, máy còn RAM nhưng pool kết nối database đã đầy; CPU còn thấp nhưng thread pool đã có hàng đợi dài; heap còn chỗ nhưng tiến trình đã chạm giới hạn bộ nhớ container do direct buffer và thread stack.

## 2. Mô hình ứng dụng dùng chung tài nguyên

Trong ứng dụng server, nhiều request thường được xử lý đồng thời trong cùng một tiến trình. Chúng có thể dùng chung heap, CPU, thread pool, cache, pool kết nối, bộ đệm và các cấu hình giới hạn. Các request độc lập ở mức nghiệp vụ vẫn có thể cạnh tranh ở mức runtime.

Có thể hình dung các tầng chia sẻ như sau:

1. **Request hoặc task:** một đơn vị công việc cần CPU, bộ nhớ và có thể cần kết nối hoặc I/O.
2. **Application instance:** một bản chạy của ứng dụng, thường chứa các pool, cache và bộ quản lý tài nguyên dùng chung.
3. **Process và runtime:** tiến trình cùng JVM hoặc runtime khác, chịu giới hạn về bộ nhớ, thread, descriptor và thời gian CPU.
4. **Container hoặc máy chủ:** nhiều tiến trình có thể chia sẻ CPU, RAM, ổ đĩa và băng thông mạng.
5. **Dịch vụ phụ thuộc:** database, message broker hoặc API bên ngoài có năng lực và giới hạn riêng; nhiều instance ứng dụng có thể cùng truy cập chúng.

Một pool là cách phổ biến để nhiều request dùng chung một tập tài nguyên có kích thước hữu hạn. Ví dụ, connection pool giữ một số kết nối database đã mở. Khi request cần truy vấn, nó mượn một kết nối, thực hiện công việc rồi trả kết nối về pool. Việc tái sử dụng giúp tránh chi phí mở kết nối liên tục và cho phép ứng dụng giới hạn số kết nối đồng thời.

Thread pool hoạt động theo nguyên tắc tương tự: một số thread được tái sử dụng để thực thi nhiều task. Buffer pool có thể tái sử dụng vùng nhớ tạm. Semaphore có thể giới hạn số tác vụ cùng lúc đi vào một đoạn xử lý tốn kém. Các cơ chế này đều biến một tài nguyên dùng chung thành một năng lực có thể kiểm soát.

Sơ đồ tổng quát của một request qua các điểm kiểm soát tài nguyên:

~~~mermaid
flowchart TD
    A[Request đến] --> B{Còn hạn mức tiếp nhận?}
    B -- Không --> C[Từ chối hoặc báo bận]
    B -- Có --> D[Đưa vào hàng đợi có giới hạn]
    D --> E[Worker nhận task]
    E --> F[Mượn kết nối hoặc buffer khi cần]
    F --> G[Thực hiện xử lý]
    G --> H[Trả hoặc giải phóng tài nguyên]
    H --> I[Trả kết quả]
    F --> J{Hết thời gian chờ?}
    J -- Có --> K[Hủy thao tác và giải phóng phần đã cấp]
    J -- Không --> G
~~~

Điểm quan trọng của mô hình dùng chung là mỗi request phải tuân theo ngân sách chung. Nếu một request giữ kết nối quá lâu, request khác có thể không mượn được kết nối. Nếu một tác vụ chiếm CPU liên tục, các tác vụ khác bị chậm. Nếu hàng đợi nhận công việc không giới hạn, ứng dụng có thể tiếp tục nhận tải dù tốc độ xử lý đã thấp hơn tốc độ đến, khiến độ trễ và bộ nhớ tăng dần.

## 3. Đồng thời, năng lực xử lý và giới hạn chia sẻ

Đồng thời (concurrency) là số công việc đang được xử lý hoặc đang chờ trong một khoảng thời gian. Tăng đồng thời có thể tăng thông lượng khi tài nguyên còn dư và các công việc thường xuyên chờ I/O. Tuy nhiên, tăng số request cùng lúc không tự động làm hệ thống nhanh hơn. Khi tài nguyên dùng chung đã bão hòa, đồng thời cao hơn thường làm tăng tranh chấp, chuyển ngữ cảnh, thời gian chờ và số request hết hạn.

Định luật Little thường được dùng để ước lượng mối quan hệ giữa thông lượng, thời gian xử lý và số công việc đang tồn tại trong hệ thống:

**Số công việc trung bình trong hệ thống = thông lượng trung bình × thời gian trung bình trong hệ thống**

Ví dụ, nếu một dịch vụ nhận trung bình 120 request mỗi giây và mỗi request ở trong hệ thống trung bình 0,25 giây, số request trung bình đang được xử lý hoặc chờ là khoảng 30. Đây là ước lượng trạng thái trung bình, không phải cấu hình thread pool hay giới hạn tối đa. Khi lưu lượng tăng đột ngột hoặc thời gian chờ kéo dài, số request đồng thời cũng tăng.

Mỗi loại tài nguyên cần một cách tính giới hạn riêng:

- **CPU:** năng lực phụ thuộc số lõi được cấp và lượng CPU time mà mỗi request tiêu thụ. Tác vụ tính toán nặng có thể bão hòa CPU ngay cả khi số thread không lớn.
- **Memory:** cần tính cả object trên heap, direct buffer, native allocation, thread stack, metaspace, code cache và phần overhead của tiến trình.
- **Thread:** thread nền tảng thường tiêu thụ stack memory và chi phí lập lịch. Tạo quá nhiều thread có thể làm tăng bộ nhớ và context switch.
- **Database connection:** tổng số kết nối từ tất cả application instance phải nằm trong ngân sách mà database cho phép, đồng thời để lại phần dự phòng cho quản trị và các client khác.
- **File descriptor và socket:** phải tính cả file, kết nối client, kết nối đi ra, log và các đối tượng I/O khác của tiến trình.

Khi triển khai nhiều replica, không thể chỉ nhìn giới hạn của một instance. Nếu mỗi instance có pool database tối đa 30 kết nối và hệ thống chạy 8 instance, ứng dụng có thể mở đến 240 kết nối. Con số đó phải được đối chiếu với ngân sách kết nối của database và các ứng dụng khác. Có thể ước lượng giới hạn pool mỗi instance theo công thức:

**Pool tối đa mỗi instance ≤ (ngân sách kết nối dành cho ứng dụng − phần dự phòng) / số instance tối đa**

Đây là điểm khởi đầu để lập ngân sách; cấu hình cuối cùng còn phụ thuộc thời gian truy vấn, mức đồng thời, số database và các workload khác.

## 4. Vòng đời cấp phát, sử dụng và thu hồi

Một tài nguyên có vòng đời rõ ràng thường đi qua ba bước:

1. **Acquire:** xin quyền sử dụng hoặc lấy tài nguyên từ hệ thống hay pool. Bước này có thể thành công ngay, phải chờ hoặc thất bại.
2. **Use:** sử dụng tài nguyên trong phạm vi cần thiết. Thời gian giữ tài nguyên nên ngắn và có giới hạn.
3. **Release:** trả tài nguyên về pool hoặc đóng tài nguyên đã mở. Việc thu hồi phải xảy ra cả khi xử lý thành công lẫn khi có exception, timeout hoặc hủy request.

Nếu bỏ qua bước release, tài nguyên có thể bị giữ lại ngoài ý muốn. Một kết nối không được trả về pool làm giảm số kết nối sẵn sàng cho request khác. Một file hoặc socket không được đóng có thể làm cạn descriptor. Một listener hoặc callback giữ tham chiếu đến object không còn cần thiết có thể khiến garbage collector không thu hồi được vùng nhớ.

Trong Java, try-with-resources giúp đóng những đối tượng triển khai AutoCloseable kể cả khi khối xử lý phát sinh exception:

~~~java
String sql = "SELECT id, name FROM customers WHERE id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, customerId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return new Customer(
                resultSet.getLong("id"),
                resultSet.getString("name")
            );
        }
    }
}
~~~

Với connection pool, gọi close trên Connection thường trả kết nối về pool thay vì đóng kết nối vật lý. Cần hiểu hợp đồng của thư viện đang dùng để tránh đóng nhầm tài nguyên hoặc giữ kết nối quá lâu. Không nên giữ kết nối trong lúc thực hiện công việc không cần database, chẳng hạn gọi một API bên ngoài hoặc chờ người dùng phản hồi.

Một số nguyên tắc giúp vòng đời an toàn:

- Xác định rõ thành phần nào sở hữu tài nguyên và thành phần nào có trách nhiệm release.
- Đặt thao tác release trong finally hoặc dùng cấu trúc tự đóng phù hợp.
- Không giải phóng hai lần nếu API không cho phép; thiết kế thao tác đóng sao cho trạng thái sau đóng được xác định rõ.
- Khi hủy task, kiểm tra xem thao tác I/O và tài nguyên đang giữ có được hủy hoặc đóng hay không.
- Với tài nguyên lấy từ pool, trả về đúng pool và không tiếp tục sử dụng sau khi đã trả.
- Không giữ tài nguyên khan hiếm trong lúc chờ một thao tác độc lập kéo dài.

## 5. Giới hạn đồng thời, pool và hàng đợi

Pool và hàng đợi cần có giới hạn. Một pool quá nhỏ có thể làm giảm thông lượng dù dịch vụ phụ thuộc còn khả năng xử lý; một pool quá lớn có thể dồn tải sang database hoặc dịch vụ phía sau và làm chúng quá tải. Một hàng đợi vô hạn có thể che giấu tình trạng thiếu năng lực xử lý trong một thời gian, nhưng đổi lại là độ trễ và bộ nhớ tăng liên tục.

Một cấu hình thread pool có hàng đợi giới hạn trong Java có thể được tạo như sau:

~~~java
ExecutorService executor = new ThreadPoolExecutor(
    16,
    16,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(200),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Trong ví dụ này, tối đa 16 worker xử lý task và hàng đợi chỉ chứa tối đa 200 task đang chờ. Khi cả worker lẫn hàng đợi đều đầy, chính sách từ chối sẽ báo rằng executor không nhận thêm task. Ứng dụng cần xử lý trường hợp từ chối đó, chẳng hạn trả lỗi quá tải phù hợp, giảm tốc độ nhận việc hoặc chuyển công việc sang một luồng xử lý khác đã được thiết kế trước. Không nên âm thầm bỏ task nếu nghiệp vụ yêu cầu xử lý đầy đủ.

Khi ứng dụng dừng, executor cần được đóng có kiểm soát:

~~~java
executor.shutdown();
try {
    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        executor.shutdownNow();
    }
} catch (InterruptedException exception) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
~~~

Giới hạn đồng thời bằng Semaphore phù hợp khi cần bảo vệ một đoạn xử lý hoặc một dịch vụ phụ thuộc:

~~~java
if (!semaphore.tryAcquire(50, TimeUnit.MILLISECONDS)) {
    throw new ServiceBusyException();
}

try {
    return callExpensiveDependency();
} finally {
    semaphore.release();
}
~~~

Thời gian chờ lấy permit phải phù hợp với deadline của request. Nếu không lấy được permit trong khoảng thời gian cho phép, từ chối sớm thường tốt hơn việc giữ request trong một hàng đợi dài mà gần như chắc chắn sẽ hết hạn.

Các cơ chế kiểm soát thường phối hợp với nhau:

- **Bounded pool:** giới hạn số tài nguyên được tạo hoặc mượn đồng thời.
- **Bounded queue:** giới hạn số task chờ; khi đầy cần có chính sách rõ ràng.
- **Admission control:** quyết định có nhận thêm request hay không dựa trên năng lực hiện tại.
- **Backpressure:** làm chậm hoặc yêu cầu upstream giảm tốc độ gửi khi downstream không theo kịp.
- **Bulkhead:** tách ngân sách giữa các nhóm workload hoặc dependency để một nhóm quá tải không chiếm hết tài nguyên của nhóm khác.
- **Rate limit:** giới hạn tốc độ request theo người dùng, tenant hoặc endpoint.

Giới hạn cần được đặt theo năng lực thực tế và đo kiểm dưới tải. Không có một con số thread, connection hoặc queue size phù hợp cho mọi ứng dụng.

## 6. Timeout và deadline

Timeout đặt giới hạn cho thời gian ứng dụng chờ một thao tác. Nếu không có timeout, một kết nối hoặc task có thể bị giữ vô thời hạn khi dịch vụ phụ thuộc treo hoặc mạng gặp sự cố. Khi đó, pool dần bị chiếm hết dù không có request nào hoàn tất.

Các timeout thường gặp gồm:

| Loại timeout | Giới hạn điều gì |
|---|---|
| Connection timeout | Thời gian thiết lập kết nối mạng |
| Pool acquisition timeout | Thời gian chờ mượn connection hoặc tài nguyên từ pool |
| Read timeout | Thời gian chờ dữ liệu đọc từ socket |
| Write timeout | Thời gian cho phép gửi dữ liệu |
| Query timeout | Thời gian thực thi câu truy vấn |
| Idle timeout | Thời gian một kết nối nhàn rỗi được giữ lại |
| Request deadline | Tổng thời gian cho phép xử lý request từ đầu đến cuối |

Timeout ở từng tầng phải phối hợp với deadline tổng. Ví dụ, nếu request chỉ còn 800 ms trước khi hết hạn, một thao tác gọi dependency không nên tiếp tục chờ 2 giây. Ứng dụng nên truyền phần thời gian còn lại xuống các bước tiếp theo và dừng công việc khi deadline đã hết.

Timeout cũng cần đi cùng hành vi hủy và release. Hết thời gian chờ ở phía caller không đảm bảo công việc phía server hoặc truy vấn database tự dừng. Cần kiểm tra thư viện, driver và giao thức có hỗ trợ cancellation hay không; nếu không, thao tác phía sau có thể tiếp tục tiêu thụ tài nguyên sau khi caller đã bỏ cuộc.

## 7. Bộ nhớ JVM và giới hạn container

Trong JVM, heap chỉ là một phần bộ nhớ của tiến trình. Giới hạn heap như Xmx không đại diện cho tổng bộ nhớ mà container cần cấp. Một ngân sách bộ nhớ thực tế cần tính đến:

- Heap chứa object của ứng dụng.
- Metaspace và code cache của JVM.
- Direct buffer và các vùng nhớ off-heap.
- Native memory do JVM, thư viện native và hệ điều hành cấp phát cho tiến trình.
- Stack của thread nền tảng.
- Các cấu trúc dữ liệu, bộ đệm và bộ nhớ của thư viện.
- Phần dự phòng cho dao động tải và hoạt động vận hành.

Do đó, nếu memory limit của container là 2 GiB, không nên mặc định đặt Xmx bằng toàn bộ 2 GiB. JVM và ứng dụng còn cần bộ nhớ ngoài heap. Cấu hình cần được kiểm tra bằng số liệu thực tế khi chạy trong đúng loại container và giới hạn triển khai.

Heap tăng có thể do tải tạo object cao, cache tăng, giữ tham chiếu ngoài ý muốn hoặc rò rỉ. Off-heap tăng có thể không xuất hiện đầy đủ trong biểu đồ heap. Khi container bị kết thúc do vượt memory limit, heap dump có thể không được tạo kịp; cần theo dõi cả mức dùng bộ nhớ tiến trình và container.

CPU cũng có giới hạn ở cấp container. CPU utilization cao có thể là do workload tính toán nặng; CPU throttling có thể xảy ra khi tiến trình muốn dùng nhiều CPU hơn quota được cấp. Khi đó, độ trễ tăng dù máy chủ vật lý vẫn còn CPU chưa dùng hết cho workload khác.

## 8. Nhận biết nghẽn và rò rỉ tài nguyên

**Nghẽn (bottleneck)** xảy ra khi một tài nguyên hoặc một thành phần giới hạn tốc độ xử lý của toàn hệ thống. **Rò rỉ (leak)** xảy ra khi tài nguyên được cấp phát nhưng không được giải phóng hoặc không còn cần thiết mà vẫn bị giữ lại. Hai hiện tượng có thể cùng xuất hiện, nhưng cách chẩn đoán khác nhau.

| Dấu hiệu quan sát | Khả năng cần kiểm tra |
|---|---|
| CPU cao kéo dài, throughput không tăng | Tác vụ tính toán nặng, vòng lặp tốn CPU, lock contention hoặc quota CPU |
| CPU thấp nhưng request vẫn chậm | Chờ I/O, pool cạn, lock, dependency chậm hoặc queue dài |
| Heap sau GC liên tục tăng qua các chu kỳ | Object bị giữ tham chiếu, cache không giới hạn hoặc workload tăng |
| Heap ổn định nhưng memory container tăng | Direct buffer, native memory, thread stack hoặc thư viện native |
| Thread count tăng dần | Tạo thread không giới hạn, executor không được đóng hoặc task bị kẹt |
| Thread pool luôn bận, queue tăng | Worker không đủ, task chậm hoặc downstream đang nghẽn |
| Connection pool có nhiều request chờ mượn | Kết nối bị giữ lâu, truy vấn chậm, pool quá nhỏ hoặc không release |
| File descriptor tăng liên tục | File, socket hoặc stream không được đóng |
| Timeout và lỗi từ dependency tăng | Dependency quá tải, mạng lỗi, timeout chưa phù hợp hoặc retry khuếch đại tải |

Một quy trình chẩn đoán có thể bắt đầu từ các bước sau:

1. Xác định phạm vi ảnh hưởng: một endpoint, một instance, toàn bộ service hay cả dependency.
2. Đối chiếu throughput, latency, error rate và mức đồng thời theo cùng mốc thời gian.
3. Kiểm tra CPU, throttling, heap, GC, process memory, thread, queue, descriptor và các pool.
4. Tìm tài nguyên nào đang ở sát giới hạn hoặc có xu hướng tăng liên tục.
5. Dùng thread dump để tìm thread chờ lock, chờ I/O hoặc bị kẹt; dùng heap dump để tìm object giữ nhiều bộ nhớ; dùng Java Flight Recorder hoặc công cụ profiling để xem CPU, allocation và hoạt động runtime.
6. Đối chiếu với log và thời điểm triển khai, thay đổi cấu hình hoặc sự cố của dependency.
7. Sau khi khắc phục, xác nhận chỉ số trở về trạng thái ổn định và kiểm tra tải tương tự để tránh tái diễn.

Không nên kết luận có memory leak chỉ từ một lần heap tăng. Heap có thể tăng tự nhiên trong lúc tải cao rồi giảm sau GC. Tương tự, thread pool đầy trong một thời điểm không tự chứng minh có thread leak. Cần quan sát xu hướng, trạng thái sau khi tải giảm và tương quan giữa các chỉ số.

## 9. Các nguyên tắc thiết kế để sử dụng tài nguyên an toàn

**Đặt giới hạn có chủ đích.** Pool, queue, cache và số tác vụ đồng thời cần có giới hạn rõ ràng. Giá trị cấu hình phải dựa trên ngân sách của runtime và dependency.

**Giải phóng gần nơi cấp phát.** Đặt acquire và release trong cùng phạm vi dễ kiểm soát. Dùng try-with-resources hoặc finally để bảo đảm giải phóng khi có exception.

**Chờ có thời hạn.** Mọi thao tác chờ tài nguyên hoặc I/O quan trọng cần timeout phù hợp. Dùng deadline tổng để tránh mỗi tầng chờ quá lâu cộng dồn.

**Giới hạn tải trước điểm nghẽn.** Từ chối hoặc làm chậm request khi hệ thống đã đầy giúp bảo vệ phần còn lại. Retry phải có giới hạn, backoff và jitter; retry liên tục có thể làm dependency quá tải hơn.

**Tách workload.** Các tác vụ nền, request tương tác và tác vụ quản trị có thể cần pool hoặc quota riêng. Một nhóm xử lý chậm không nên chiếm hết năng lực dành cho nhóm quan trọng khác.

**Giám sát cả số lượng lẫn thời gian chờ.** Chỉ biết pool có 20 kết nối chưa đủ; cần biết bao nhiêu kết nối đang hoạt động, bao nhiêu đang nhàn rỗi, request chờ bao lâu và có bao nhiêu lần timeout.

**Tính theo toàn hệ thống.** Khi tăng số replica, phải xem lại tổng connection, thread, memory và tải đổ lên dependency. Cấu hình an toàn cho một instance có thể không an toàn khi nhân lên nhiều instance.

**Kiểm tra dưới tải và khi có lỗi.** Thử nghiệm cần bao gồm tải bình thường, tải đỉnh, dependency chậm, timeout, hủy request và quá trình shutdown. Quan sát cả khả năng phục hồi sau khi tải giảm.

Virtual thread trong Java có thể giúp xử lý nhiều thao tác blocking với chi phí thấp hơn so với việc tạo một platform thread cho mỗi request. Tuy nhiên, virtual thread không làm tăng năng lực của database, giới hạn socket hoặc CPU. Những tài nguyên khan hiếm ở downstream vẫn cần pool, semaphore, timeout và giới hạn đồng thời phù hợp.

## 10. Ví dụ tổng hợp: một API truy vấn database

Giả sử một API nhận request, đọc dữ liệu từ database và gọi thêm một dịch vụ hồ sơ. Một cách thiết kế có kiểm soát có thể gồm:

1. Admission control giới hạn số request được xử lý đồng thời và từ chối sớm khi hệ thống quá tải.
2. Worker hoặc cơ chế thực thi có giới hạn số task và độ dài queue.
3. Database connection được mượn từ pool có giới hạn; thời gian chờ lấy kết nối có timeout.
4. Câu truy vấn có query timeout; kết nối được trả về pool ngay sau khi truy vấn xong.
5. Lệnh gọi dịch vụ hồ sơ có connect/read timeout và dùng phần deadline còn lại của request.
6. Retry chỉ áp dụng cho lỗi có thể thử lại, có số lần tối đa và backoff.
7. Metrics theo dõi request latency, queue wait, pool active/idle/pending, query latency, timeout, CPU và memory.

Nếu database chậm, pool có thể đầy và request bắt đầu chờ. Một queue vô hạn sẽ giữ thêm nhiều request, làm tăng memory và khiến nhiều request hết deadline. Với queue có giới hạn và timeout rõ ràng, ứng dụng có thể báo quá tải sớm, giữ cho số request đang tồn tại trong hệ thống ở mức có thể kiểm soát. Sau đó, metrics về pool wait và query latency giúp xác định điểm nghẽn nằm ở khâu lấy kết nối hay ở truy vấn.

Ví dụ này cho thấy giới hạn tài nguyên, vòng đời acquire-use-release, timeout, admission control và observability phải phối hợp với nhau. Chỉ tăng kích thước pool có thể chuyển nghẽn từ ứng dụng sang database; chỉ tăng thread có thể làm tăng số request cùng chờ database; chỉ tăng memory có thể trì hoãn nhưng không giải quyết một hàng đợi không giới hạn.

## 11. Checklist rà soát một ứng dụng

- [ ] Đã liệt kê các tài nguyên quan trọng và giới hạn ở cấp ứng dụng, runtime, container và dependency.
- [ ] Mọi pool, queue và cache quan trọng đều có kích thước hoặc chính sách giới hạn.
- [ ] Mỗi tài nguyên có chủ sở hữu và đường giải phóng rõ ràng.
- [ ] Các thao tác chờ pool, I/O và dependency có timeout phù hợp.
- [ ] Request có deadline tổng; thao tác con tôn trọng thời gian còn lại.
- [ ] Có chính sách khi queue hoặc pool đầy: từ chối, backpressure hoặc fallback phù hợp.
- [ ] Tổng kết nối và tải được tính trên tất cả replica.
- [ ] Ngân sách container bao gồm heap, off-heap, native memory và thread stack.
- [ ] Metrics theo dõi mức sử dụng, số lượng đang chờ, thời gian chờ, timeout và lỗi.
- [ ] Có quy trình dùng thread dump, heap dump hoặc profiling để điều tra khi cần.
- [ ] Đã kiểm tra hành vi khi dependency chậm, request bị hủy và ứng dụng shutdown.

## Kết luận

Tài nguyên runtime hữu hạn và thường được nhiều request, thread hoặc instance chia sẻ. Một ứng dụng ổn định cần biết mình đang tiêu thụ tài nguyên nào, giới hạn nằm ở đâu, ai sở hữu từng tài nguyên và khi nào tài nguyên được trả lại. Pool có giới hạn, hàng đợi có giới hạn, timeout, deadline, backpressure và giám sát giúp biến việc chia sẻ tài nguyên thành hành vi có thể dự đoán. Khi có nghẽn hoặc rò rỉ, việc đối chiếu xu hướng của CPU, bộ nhớ, thread, descriptor, pool và độ trễ sẽ giúp tìm đúng điểm cần xử lý.
