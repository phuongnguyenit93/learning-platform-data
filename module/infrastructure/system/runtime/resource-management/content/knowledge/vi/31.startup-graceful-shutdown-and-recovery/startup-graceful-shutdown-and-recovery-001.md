# Khởi tạo tài nguyên theo thứ tự phụ thuộc

Khi ứng dụng khởi động, nhiều tài nguyên runtime cần được tạo và kích hoạt: cấu hình, thông tin xác thực, connection pool, HTTP client, repository, cache, bộ lập lịch, message consumer và cổng nhận request. Các tài nguyên này có quan hệ phụ thuộc. Repository cần database pool hoạt động; service cần repository; consumer cần service và kết nối tới broker; HTTP listener chỉ nên nhận traffic khi các thành phần bắt buộc đã sẵn sàng.

Khởi tạo theo thứ tự phụ thuộc giúp ứng dụng tránh trạng thái nửa sẵn sàng, lỗi khởi động khó truy vết và rò rỉ tài nguyên khi một bước thất bại. Đây là một phần của quản lý tài nguyên runtime: mỗi tài nguyên phải có thời điểm bắt đầu, điều kiện sẵn sàng, chủ sở hữu vòng đời và cách thu hồi rõ ràng.

Sau bài học, người học có thể:

- Xác định quan hệ phụ thuộc giữa các tài nguyên trong ứng dụng.
- Sắp xếp các bước khởi tạo theo thứ tự hợp lệ và phát hiện phụ thuộc thiếu hoặc vòng lặp.
- Tách việc tạo đối tượng khỏi việc cấp phát và kích hoạt tài nguyên.
- Thu hồi các tài nguyên đã khởi tạo khi startup thất bại.
- Mở traffic khi hệ thống đã sẵn sàng và phối hợp thứ tự đó với graceful shutdown.

## 1. Vì sao thứ tự khởi tạo quan trọng?

Một tài nguyên thường cần một hoặc nhiều tài nguyên khác trước khi có thể hoạt động. Ví dụ:

| Tài nguyên | Phụ thuộc thường gặp | Điều kiện trước khi chuyển sang trạng thái sẵn sàng |
|---|---|---|
| Secret provider | Cấu hình nền tảng, danh tính workload | Đọc được các secret cần thiết và xác thực được nguồn cấp |
| Database connection pool | Cấu hình database, secret chứa credential, network | Kết nối thử thành công và pool được giới hạn kích thước |
| Repository | Database pool | Có thể thực hiện thao tác truy cập dữ liệu tối thiểu |
| Cache khởi tạo từ dữ liệu | Repository | Đọc và nạp được dữ liệu bắt buộc, hoặc xác định được chế độ cache rỗng hợp lệ |
| Business service | Repository và các dependency bắt buộc khác | Các dependency đã được kiểm tra và service hoàn tất khởi tạo |
| Message consumer | Broker client, handler/service, cấu hình subscription | Có thể kết nối và chỉ bắt đầu nhận message khi handler sẵn sàng |
| HTTP listener | Business service, routing, middleware | Có thể nhận request mà không gọi vào dependency chưa sẵn sàng |

Nếu khởi tạo repository trước database pool, ứng dụng có thể thất bại ngay khi tạo repository hoặc giữ một đối tượng không thể sử dụng. Nếu mở HTTP listener quá sớm, load balancer có thể gửi request vào ứng dụng trong lúc cache hoặc service vẫn đang khởi tạo. Nếu consumer nhận message trước khi handler sẵn sàng, message có thể bị lỗi, retry không cần thiết hoặc bị xử lý sai.

Không phải mọi thành phần đều cần chờ nhau. Logging tối thiểu và bộ thu thập metric có thể được thiết lập sớm để ghi nhận chính quá trình startup. Hai HTTP client độc lập có thể khởi tạo song song nếu chúng không dùng chung một tài nguyên chưa sẵn sàng. Vì vậy, mục tiêu là tuân theo dependency thực tế, không áp đặt một chuỗi tuần tự cứng cho tất cả thành phần.

## 2. Mô hình hóa dependency thành đồ thị

Hãy biểu diễn mỗi tài nguyên hoặc bước khởi tạo thành một nút. Một cạnh `A → B` có nghĩa là `B` cần `A` hoàn tất trước khi bắt đầu. Từ đồ thị này, hệ thống có thể xác định thứ tự hợp lệ bằng thuật toán sắp xếp topo (topological sort).

Ví dụ một ứng dụng có database, cache, message consumer và HTTP API:

```mermaid
flowchart TD
    C[Validated configuration] --> S[Secret provider]
    C --> M[Metrics and tracing]
    S --> D[Database connection pool]
    D --> R[Repositories]
    R --> W[Required cache warm-up]
    R --> B[Business services]
    W --> B
    B --> Q[Message consumers]
    B --> H[HTTP listener]
```

Trong đồ thị này, cấu hình đã được xác thực trước khi tạo secret provider và metrics. Database pool cần credential; repository cần pool; service cần repository và dữ liệu cache bắt buộc. Consumer và HTTP listener chỉ được kích hoạt sau khi service sẵn sàng.

Khi khai báo dependency, cần phân biệt hai loại:

- **Dependency bắt buộc:** thiếu hoặc chưa sẵn sàng thì tài nguyên phụ thuộc không thể hoạt động đúng. Ví dụ repository phụ thuộc database pool.
- **Dependency tùy chọn:** ứng dụng có thể hoạt động với chức năng suy giảm hoặc dùng giá trị mặc định có kiểm soát. Ví dụ cache tăng tốc có thể được làm nóng sau khi HTTP API đã sẵn sàng, nếu service hỗ trợ đọc trực tiếp từ database trong thời gian đó.

Đừng đánh dấu một dependency là tùy chọn chỉ để startup nhanh hơn. Phải xác định rõ hành vi khi dependency vắng mặt, giới hạn thời gian chờ và cách phục hồi khi dependency xuất hiện trở lại. Trạng thái suy giảm cũng cần được thể hiện qua health check và metric.

Một dependency graph hợp lệ cần thỏa mãn ba điều kiện:

1. Mỗi dependency được tham chiếu phải có một nút trong đồ thị. Với dependency bên ngoài, hãy thêm một bước adapter/health check vào đồ thị để xác minh nó trước khi tài nguyên phụ thuộc bắt đầu.
2. Đồ thị không có chu trình. Nếu `A` cần `B`, `B` cần `C`, nhưng `C` lại cần `A`, không tồn tại thứ tự khởi tạo tuần tự hợp lệ.
3. Các dependency được khai báo đủ cụ thể. Nếu một service cần database và broker, hai dependency đó phải xuất hiện trong cấu hình vòng đời thay vì được ngầm tạo bên trong `start()`.

## 3. Các giai đoạn khởi động

Một quy trình startup dễ vận hành thường chia thành các giai đoạn. Tên và số lượng giai đoạn có thể thay đổi theo kiến trúc, nhưng mỗi giai đoạn cần có đầu vào, điều kiện hoàn tất và giới hạn thời gian.

### 3.1. Thiết lập khả năng quan sát tối thiểu

Khởi tạo logging cơ bản, ghi nhận mã phiên bản, định danh instance và đồng hồ đo thời gian startup. Các thành phần này cần hoạt động đủ sớm để ghi lại lỗi của những bước tiếp theo. Nếu cấu hình logging đầy đủ chưa tải được, vẫn nên có đầu ra dự phòng như standard error.

Không ghi secret, token, password hoặc connection string chứa thông tin nhạy cảm vào log. Khi báo lỗi kết nối, ghi loại dependency, endpoint đã được che thông tin nhạy cảm và mã lỗi phù hợp.

### 3.2. Đọc và xác thực cấu hình

Nạp cấu hình từ nguồn được chỉ định, hợp nhất các giá trị mặc định và kiểm tra tính hợp lệ trước khi cấp phát nhiều tài nguyên. Kiểm tra các trường như hostname, port, timeout, kích thước pool, giới hạn thread, đường dẫn chứng thư và tên queue/topic.

Nên thất bại sớm với thông báo chỉ rõ trường cấu hình sai. Ví dụ, `maxPoolSize` nhỏ hơn `minPoolSize` là lỗi cấu hình; không nên đợi đến khi database pool khởi tạo mới phát hiện.

### 3.3. Tạo các dependency nền tảng

Khởi tạo secret provider, credential provider, metrics/tracing, executor dùng chung hoặc các thành phần nền tảng khác theo đồ thị dependency. Đặt giới hạn cho từng loại tài nguyên ngay tại thời điểm tạo: số thread tối đa, số kết nối tối đa, kích thước queue, timeout và thời gian chờ cấp phát.

Không tạo thread pool hoặc connection pool không giới hạn. Một cấu hình startup hợp lệ phải phù hợp với ngân sách CPU, bộ nhớ, file descriptor và giới hạn kết nối của tiến trình hoặc container.

### 3.4. Khởi tạo và kiểm tra tài nguyên I/O

Tạo database pool, HTTP client, broker client, object storage client hoặc socket cần thiết. Phân biệt việc tạo đối tượng client với việc kiểm tra kết nối thật: một constructor có thể chỉ lưu cấu hình, trong khi `start()` hoặc health probe mới thực hiện DNS lookup, TLS handshake hay mở kết nối.

Mỗi thao tác I/O khi startup cần timeout hữu hạn. Retry chỉ nên áp dụng cho lỗi tạm thời và phải có backoff, jitter cùng tổng thời gian chờ tối đa. Lỗi xác thực, cấu hình sai hoặc thiếu quyền thường không được giải quyết bằng retry liên tục.

### 3.5. Kiểm tra dữ liệu và xây dựng lớp ứng dụng

Sau khi các tài nguyên nền tảng sẵn sàng, kiểm tra schema hoặc phiên bản dữ liệu mà ứng dụng yêu cầu, tạo repository và service, sau đó nạp các dữ liệu cache bắt buộc. Nếu cache chỉ là lớp tăng tốc, có thể chọn khởi động ở chế độ cache lạnh và làm nóng nền; lựa chọn này phải được hỗ trợ rõ trong thiết kế service.

Việc thay đổi schema nên có cơ chế điều phối riêng, chẳng hạn một migration job có quyền thực hiện và khóa điều phối phù hợp. Không để mọi instance đồng thời chạy migration chỉ vì chúng cùng khởi động. Nếu ứng dụng cần migration hoàn tất trước khi phục vụ traffic, startup phải chờ kết quả kiểm tra migration hoặc trạng thái schema tương thích.

### 3.6. Kích hoạt công việc nền và mở traffic

Tạo scheduler, đăng ký subscription và chuẩn bị consumer ở trạng thái tạm dừng nếu thư viện hỗ trợ. Chỉ bắt đầu nhận message khi handler, repository và dependency bắt buộc đã sẵn sàng. Tương tự, chỉ cho HTTP listener nhận traffic khi routing, middleware và business service đã hoàn tất.

Cuối cùng, chuyển readiness sang trạng thái sẵn sàng. Liveness và readiness có mục đích khác nhau: liveness cho biết tiến trình còn hoạt động; readiness cho biết instance có thể nhận công việc mới. Một ứng dụng đang startup có thể còn sống nhưng chưa ready.

## 4. Điều phối thứ tự bằng startup coordinator

Với hệ thống có nhiều tài nguyên, không nên để mỗi thành phần tự đoán thời điểm khởi tạo dependency. Một startup coordinator có thể nhận danh sách tài nguyên, kiểm tra đồ thị, tạo thứ tự topo, gọi `start()` và thu hồi các tài nguyên đã thử khởi tạo nếu một bước thất bại.

Ví dụ dưới đây minh họa cách tổ chức bằng Java. Mỗi tài nguyên công bố tên và tập dependency trực tiếp. `stop()` được thiết kế để an toàn khi gọi sau một lần `start()` thất bại một phần; điều này cho phép coordinator dọn cả tài nguyên vừa phát sinh lỗi.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.Deque;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class StartupCoordinator {
    public interface ManagedResource {
        String name();
        Set<String> dependencies();
        void start() throws Exception;
        // Must be idempotent and safe after partial initialization.
        void stop() throws Exception;
    }

    public List<ManagedResource> startAll(
            Collection<? extends ManagedResource> resources) throws Exception {
        List<ManagedResource> order = topologicalOrder(resources);
        List<ManagedResource> attempted = new ArrayList<>();

        try {
            for (ManagedResource resource : order) {
                // Include the current resource so partial allocation is cleaned up.
                attempted.add(resource);
                resource.start();
            }
            return Collections.unmodifiableList(new ArrayList<>(attempted));
        } catch (Exception startupFailure) {
            stopInReverseOrder(attempted, startupFailure);
            throw startupFailure;
        }
    }

    public void stopAll(List<ManagedResource> started) throws Exception {
        Exception firstFailure = null;

        for (int i = started.size() - 1; i >= 0; i--) {
            try {
                started.get(i).stop();
            } catch (Exception stopFailure) {
                if (firstFailure == null) {
                    firstFailure = stopFailure;
                } else {
                    firstFailure.addSuppressed(stopFailure);
                }
            }
        }

        if (firstFailure != null) {
            throw firstFailure;
        }
    }

    private List<ManagedResource> topologicalOrder(
            Collection<? extends ManagedResource> resources) {
        Map<String, ManagedResource> byName = new LinkedHashMap<>();

        for (ManagedResource resource : resources) {
            if (byName.putIfAbsent(resource.name(), resource) != null) {
                throw new IllegalStateException(
                        "Duplicate resource name: " + resource.name());
            }
        }

        Map<String, Integer> pendingDependencies = new HashMap<>();
        Map<String, List<String>> dependents = new HashMap<>();

        for (ManagedResource resource : byName.values()) {
            Set<String> dependencies = resource.dependencies();
            pendingDependencies.put(resource.name(), dependencies.size());

            for (String dependency : dependencies) {
                if (!byName.containsKey(dependency)) {
                    throw new IllegalStateException(
                            "Missing dependency " + dependency
                                    + " required by " + resource.name());
                }
                dependents.computeIfAbsent(
                        dependency, ignored -> new ArrayList<>())
                        .add(resource.name());
            }
        }

        Deque<String> ready = new ArrayDeque<>();
        for (String name : byName.keySet()) {
            if (pendingDependencies.get(name) == 0) {
                ready.addLast(name);
            }
        }

        List<ManagedResource> ordered = new ArrayList<>();
        while (!ready.isEmpty()) {
            String name = ready.removeFirst();
            ordered.add(byName.get(name));

            for (String dependent : dependents.getOrDefault(
                    name, Collections.<String>emptyList())) {
                int remaining = pendingDependencies.get(dependent) - 1;
                pendingDependencies.put(dependent, remaining);
                if (remaining == 0) {
                    ready.addLast(dependent);
                }
            }
        }

        if (ordered.size() != byName.size()) {
            throw new IllegalStateException(
                    "Dependency cycle detected in startup resources");
        }
        return ordered;
    }

    private void stopInReverseOrder(
            List<ManagedResource> attempted, Exception startupFailure) {
        for (int i = attempted.size() - 1; i >= 0; i--) {
            try {
                attempted.get(i).stop();
            } catch (Exception cleanupFailure) {
                startupFailure.addSuppressed(cleanupFailure);
            }
        }
    }
}
```

Coordinator trên thực hiện các kiểm tra quan trọng:

- Tên tài nguyên phải duy nhất.
- Mọi dependency phải tồn tại trong danh sách được điều phối.
- Thuật toán topo phát hiện chu trình nếu không thể sắp xếp đủ số nút.
- Khi startup lỗi, coordinator gọi `stop()` theo thứ tự ngược trên các tài nguyên đã thử khởi tạo. Lỗi cleanup được gắn vào lỗi startup bằng `addSuppressed()` để không che mất nguyên nhân ban đầu.
- Khi ứng dụng chạy bình thường, danh sách đã khởi tạo được giữ lại để `stopAll()` thu hồi theo thứ tự ngược.

Đây là khung minh họa cho vòng đời đồng bộ. Trong ứng dụng thực tế, cần bổ sung timeout cho từng bước, log trạng thái, metric thời lượng và chính sách retry phù hợp. Nếu `start()` chạy bất đồng bộ, coordinator phải chờ kết quả hoàn tất trước khi đánh dấu tài nguyên sẵn sàng. Không được coi việc tạo `Future` hoặc gửi tác vụ vào executor là khởi tạo thành công.

Hợp đồng của `ManagedResource` cũng rất quan trọng. `start()` cần có kết quả rõ ràng: hoàn tất và sẵn sàng, hoặc ném lỗi. `stop()` cần idempotent, có timeout và xử lý được trạng thái chưa khởi tạo, đang khởi tạo dở hoặc đã dừng. Nếu một lớp không thể đáp ứng hợp đồng này, nó cần tự rollback phần cấp phát nội bộ trước khi trả lỗi.

## 5. Khởi tạo song song các tài nguyên độc lập

Sắp xếp topo tạo ra thứ tự hợp lệ, nhưng không bắt buộc mọi bước phải chạy tuần tự. Các nút cùng một lớp dependency có thể khởi tạo song song. Chẳng hạn, sau khi cấu hình đã hợp lệ, metrics exporter và một HTTP client độc lập có thể bắt đầu đồng thời.

Chỉ bật song song khi thỏa mãn các điều kiện sau:

- Các tài nguyên không phụ thuộc lẫn nhau và không tranh chấp một đối tượng mutable chưa được bảo vệ.
- Số tác vụ startup đồng thời có giới hạn, tránh tạo đột biến thread, socket hoặc kết nối.
- Mỗi tác vụ có deadline; coordinator có quy tắc chờ, hủy và thu hồi khi một tác vụ thất bại.
- Khi một nhánh thất bại, các nhánh đã thành công hoặc đang cấp phát dở đều được dừng an toàn.
- Thứ tự log và thông tin lỗi đủ rõ để xác định tài nguyên nào thất bại, kể cả khi nhiều bước chạy đồng thời.

Không nên chạy song song bằng cách gửi tất cả tác vụ vào một executor không giới hạn. Cách đó có thể làm startup tạo ra nhiều thread hoặc kết nối cùng lúc, khiến CPU, heap, file descriptor hay database bị quá tải đúng vào thời điểm hệ thống cần ổn định.

## 6. Xử lý lỗi trong quá trình startup

Khi một tài nguyên không khởi tạo được, quyết định tiếp tục hay dừng phụ thuộc vào mức độ bắt buộc của nó.

**Dependency bắt buộc:** dừng startup, giữ readiness ở trạng thái false và rollback các tài nguyên đã thử khởi tạo theo thứ tự ngược. Ghi lại lỗi gốc cùng các lỗi cleanup. Không mở listener hoặc nhận message trong trạng thái này.

**Dependency tùy chọn:** chỉ tiếp tục nếu ứng dụng có chế độ suy giảm đã được thiết kế và kiểm thử. Ví dụ, cache không bắt buộc có thể khởi động rỗng; service phải chịu được cache miss và không được giả định dữ liệu đã được nạp. Trạng thái suy giảm cần có metric, log và health detail để vận hành nhận biết.

Phân loại lỗi trước khi retry:

| Loại lỗi | Cách xử lý phù hợp |
|---|---|
| Cấu hình sai, thiếu trường bắt buộc | Dừng ngay và chỉ rõ trường lỗi |
| Credential không hợp lệ hoặc thiếu quyền | Dừng hoặc chờ can thiệp cấu hình; tránh retry vô hạn |
| DNS, network hoặc dependency tạm thời không khả dụng | Retry có backoff, jitter và deadline tổng |
| Hết quota hoặc bị từ chối do quá tải | Giảm tốc độ thử lại, kiểm tra giới hạn và chính sách phía dependency |
| Dependency trả về phiên bản schema không tương thích | Dừng startup và xử lý migration/compatibility |
| Cleanup thất bại | Tiếp tục cleanup các tài nguyên còn lại, ghi nhận từng lỗi và giữ nguyên lỗi startup ban đầu |

Không retry vô hạn trong startup. Một tiến trình liên tục tạo connection pool rồi thất bại có thể làm dependency bị quá tải thêm. Deadline startup phải phù hợp với thời gian khởi động mà nền tảng triển khai cho phép; nếu vượt deadline, tiến trình cần thoát hoặc chuyển sang trạng thái lỗi có thể quan sát được.

## 7. Phối hợp startup với graceful shutdown

Nếu `A` phải chạy trước `B`, thông thường `B` phải dừng trước `A`. Đây là quy tắc đảo ngược dependency: service dừng trước repository; repository dừng trước database pool; consumer dừng trước handler mà nó gọi.

Một trình tự shutdown điển hình:

1. Chuyển readiness sang false để nền tảng ngừng gửi traffic mới.
2. Ngừng nhận request mới và bắt đầu drain các request đang xử lý.
3. Tạm dừng consumer, ngừng nhận message mới và hoàn tất hoặc xử lý an toàn message đang chạy.
4. Dừng scheduler và các tác vụ nền có thể tạo thêm công việc.
5. Dừng business service, cache và repository theo dependency ngược.
6. Đóng HTTP client, broker client, database pool, executor và các tài nguyên nền tảng.
7. Flush log/telemetry còn lại rồi đóng các exporter sau cùng.

Các bước này phải dùng chung một shutdown deadline. Nếu mỗi thành phần tự chờ một timeout dài, tổng thời gian dừng có thể vượt quá grace period của container hoặc process manager. Khi hết deadline, hệ thống cần có chính sách buộc đóng tài nguyên còn lại và ghi rõ bước nào chưa hoàn tất.

`stop()` nên an toàn khi được gọi nhiều lần. Một số nền tảng có thể gửi nhiều tín hiệu dừng hoặc gọi cleanup sau khi startup thất bại. Shutdown hook chỉ nên là lớp bảo vệ cuối cùng; ứng dụng vẫn cần một lifecycle coordinator để chủ động ngừng nhận công việc, drain và đóng tài nguyên theo thứ tự.

## 8. Khôi phục sau restart hoặc sự cố

Không phải mọi lần dừng đều chạy được cleanup. Process có thể bị kill, container có thể bị thu hồi hoặc máy chủ có thể mất điện. Vì vậy, tính đúng đắn của startup không được phụ thuộc vào việc instance trước đã gọi `stop()` thành công.

Khi khởi động lại:

- Tạo lại tài nguyên trong bộ nhớ từ cấu hình và dependency hiện tại; không giả định object, thread hoặc socket của instance trước còn tồn tại.
- Kiểm tra các trạng thái bền vững như schema, lease, lock phân tán, consumer offset và checkpoint theo giao thức của từng hệ thống.
- Thiết kế thao tác có thể được thực hiện lại một cách an toàn. Với thao tác ghi hoặc xử lý message, dùng idempotency key, transaction hoặc cơ chế deduplication phù hợp.
- Chỉ tiếp tục nhận message sau khi consumer đã khôi phục được trạng thái cần thiết và handler sẵn sàng.
- Giữ readiness false cho đến khi các dependency bắt buộc được xác minh.
- Dùng backoff có jitter để nhiều instance cùng restart không đồng loạt dồn tải vào database, broker hoặc dịch vụ bên ngoài.

Nếu ứng dụng dùng distributed lock hoặc lease, cần xác minh lease cũ đã hết hạn hoặc được chuyển giao hợp lệ trước khi tiếp tục công việc độc quyền. Không dựa vào một biến trong bộ nhớ của process mới để kết luận rằng instance cũ đã giải phóng tài nguyên phân tán.

## 9. Quan sát và đo lường startup

Mỗi tài nguyên nên có trạng thái vòng đời dễ hiểu, chẳng hạn `NOT_STARTED`, `STARTING`, `READY`, `FAILED`, `STOPPING` và `STOPPED`. Chuyển trạng thái phải được ghi nhận nhất quán để log và metric không mâu thuẫn.

Các tín hiệu nên theo dõi gồm:

- Thời lượng từng bước và tổng thời gian startup.
- Tài nguyên nào đang khởi tạo lâu nhất hoặc thường xuyên thất bại.
- Số lần retry, thời gian chờ và loại lỗi của dependency.
- Số thread, kết nối, socket và bộ nhớ được cấp phát trong startup.
- Thời lượng drain và shutdown, số request/message còn đang xử lý khi bắt đầu dừng.
- Thời điểm readiness chuyển sang true và thời gian instance ở trạng thái suy giảm.

Log nên có tên tài nguyên, trạng thái trước/sau, thời lượng, attempt và mã lỗi. Có thể dùng một correlation ID cho toàn bộ lần startup để liên kết các sự kiện. Không đưa credential hoặc dữ liệu nhạy cảm vào label của metric vì chúng có thể bị lưu trữ và lập chỉ mục rộng rãi.

Ví dụ log có cấu trúc:

```json
{
  "event": "runtime.resource.start.failed",
  "resource": "database-pool",
  "phase": "infrastructure",
  "duration_ms": 3000,
  "attempt": 2,
  "error_type": "ConnectionTimeout",
  "startup_id": "startup-7f31"
}
```

Giá trị trên chỉ minh họa cấu trúc sự kiện. Trong hệ thống thật, không ghi password, token hoặc chuỗi kết nối đầy đủ vào trường `error` hay `resource`.

## 10. Lỗi thiết kế thường gặp

- **Khởi tạo trong constructor:** constructor vừa tạo object vừa mở socket hoặc kết nối database khiến dependency bị ẩn và khó rollback. Hãy tách cấu hình/khởi tạo object khỏi thao tác `start()` có thể thất bại.
- **Phụ thuộc ngầm:** service tự tạo database client bên trong khiến coordinator không biết thứ tự và không quản lý được vòng đời. Hãy khai báo dependency rõ ràng và truyền vào service.
- **Mở cổng quá sớm:** listener nhận request khi dependency chưa ready. Hãy dùng readiness gate hoặc chỉ bind/accept traffic ở giai đoạn cuối.
- **Không rollback:** một bước giữa startup thất bại nhưng các pool, executor và socket đã mở vẫn tồn tại. Hãy lưu danh sách tài nguyên đã thử khởi tạo và dọn theo thứ tự ngược.
- **Cleanup không idempotent:** gọi `stop()` lần hai gây lỗi hoặc đóng nhầm tài nguyên khác. Hãy thiết kế trạng thái vòng đời và thao tác đóng an toàn khi lặp.
- **Retry không giới hạn:** startup kéo dài vô hạn và liên tục tạo tải lên dependency. Hãy đặt timeout, backoff, jitter và deadline tổng.
- **Khởi tạo song song không giới hạn:** nhiều pool và client cùng cấp phát làm cạn CPU, heap, socket hoặc quota. Hãy giới hạn concurrency và ngân sách tài nguyên.
- **Coi liveness là readiness:** tiến trình còn sống nhưng chưa thể phục vụ request. Hãy tách hai health check và chỉ chuyển readiness sau khi dependency bắt buộc sẵn sàng.

## 11. Checklist kiểm tra thiết kế

Trước khi đưa quy trình startup vào production, hãy xác minh:

- [ ] Mỗi tài nguyên có tên, chủ sở hữu vòng đời và dependency được khai báo.
- [ ] Không có dependency thiếu hoặc chu trình trong đồ thị.
- [ ] Cấu hình được xác thực trước khi cấp phát tài nguyên lớn.
- [ ] Mọi pool, executor, queue và client đều có giới hạn cùng timeout.
- [ ] Các dependency bắt buộc được kiểm tra trước khi readiness chuyển sang true.
- [ ] Dependency tùy chọn có hành vi suy giảm và tín hiệu quan sát rõ ràng.
- [ ] Startup thất bại sẽ rollback tài nguyên theo thứ tự ngược và giữ nguyên lỗi gốc.
- [ ] `stop()` idempotent và xử lý được tài nguyên khởi tạo dở.
- [ ] Shutdown ngừng nhận việc mới, drain công việc đang chạy và tuân thủ deadline chung.
- [ ] Restart không phụ thuộc vào cleanup của instance trước và có kiểm tra trạng thái bền vững.
- [ ] Có log/metric cho thời lượng, retry, trạng thái và lỗi của từng bước.

Một bài kiểm tra thực tế nên cố ý làm database hoặc broker không khả dụng, cung cấp credential sai, tạo dependency cycle và buộc một tài nguyên thất bại sau khi đã cấp phát một phần. Quan sát xem ứng dụng có giữ readiness false, báo đúng nguyên nhân, thu hồi tài nguyên đã mở và khởi động lại thành công khi dependency phục hồi hay không. Đây là cách xác minh rằng thứ tự phụ thuộc và vòng đời tài nguyên hoạt động đúng trong cả đường thành công lẫn đường lỗi.
