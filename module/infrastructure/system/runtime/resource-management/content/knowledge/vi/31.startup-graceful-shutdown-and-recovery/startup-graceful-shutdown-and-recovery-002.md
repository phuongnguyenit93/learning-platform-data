# Đặt timeout và rollback khi khởi động không hoàn tất

Một tiến trình chỉ nên chuyển sang trạng thái sẵn sàng khi các thành phần bắt buộc đã khởi tạo xong và những kiểm tra cần thiết đều đạt. Nếu một bước khởi động bị treo, vượt quá thời hạn hoặc thất bại, ứng dụng cần dừng quá trình khởi động trong một khoảng thời gian xác định, giải phóng tài nguyên đã cấp phát và báo lỗi đủ rõ để hệ thống vận hành xử lý.

Timeout giới hạn thời gian chờ. Rollback đưa hệ thống về trạng thái an toàn bằng cách thu hồi những tài nguyên đã tạo trong lần khởi động thất bại. Hai cơ chế phải được thiết kế cùng nhau: timeout mà không rollback có thể để lại socket, thread hoặc connection pool hoạt động dở dang; rollback mà không có giới hạn thời gian có thể khiến tiến trình mắc kẹt lâu hơn chính bước khởi động bị lỗi.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Xác định các giai đoạn khởi động và điều kiện để ứng dụng được đánh dấu READY.
- Đặt thời hạn tổng cho startup, timeout riêng cho từng giai đoạn và timeout cho thao tác I/O.
- Dùng một deadline chung để tránh việc mỗi lần retry tự làm kéo dài thời gian khởi động vô hạn.
- Thu hồi tài nguyên theo thứ tự ngược với thứ tự cấp phát khi startup thất bại.
- Giữ nguyên lỗi khởi động ban đầu và ghi nhận riêng các lỗi xảy ra trong rollback.
- Kiểm thử được tình huống timeout, lỗi giữa chừng, rollback thất bại và tác vụ khởi động không phản hồi interrupt.

## 2. Startup là một chuỗi trạng thái có điểm hoàn tất rõ ràng

Một ứng dụng thường phải thực hiện nhiều bước trước khi nhận lưu lượng:

1. Đọc và kiểm tra cấu hình.
2. Khởi tạo logging, telemetry và các thành phần nền tảng.
3. Tạo kết nối tới database, message broker hoặc dịch vụ phụ thuộc.
4. Tạo connection pool, cache và bộ lập lịch tác vụ.
5. Nạp dữ liệu ban đầu hoặc chạy warm-up cần thiết.
6. Mở listener và thực hiện health check.
7. Chuyển sang READY để nhận lưu lượng.

Không phải ứng dụng nào cũng cần đúng thứ tự này. Hãy sắp xếp theo quan hệ phụ thuộc thực tế. Ví dụ, repository cần database trước khi cache có thể nạp dữ liệu; HTTP handler có thể được tạo sớm nhưng chỉ nhận request sau khi các dependency bắt buộc đã sẵn sàng.

Có thể biểu diễn vòng đời bằng state machine:

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> STARTING
    STARTING --> READY: Tất cả bước bắt buộc thành công
    STARTING --> FAILED: Lỗi hoặc hết deadline
    FAILED --> ROLLING_BACK
    ROLLING_BACK --> STOPPED: Đã thử thu hồi tài nguyên
    READY --> STOPPING: Nhận yêu cầu dừng
    STOPPING --> STOPPED
~~~

READY là một cam kết vận hành: ứng dụng có thể nhận công việc theo hợp đồng phục vụ của nó. Việc tiến trình đã mở socket hoặc thread chưa đủ để kết luận ứng dụng sẵn sàng. Nếu một dependency bắt buộc chưa kết nối được, readiness phải tiếp tục ở trạng thái chưa đạt.

Phân biệt ba mốc thời gian:

- **Process start**: hệ điều hành tạo tiến trình.
- **Application initialized**: các thành phần nội bộ đã được tạo.
- **Ready to serve**: ứng dụng vượt qua các kiểm tra bắt buộc và có thể nhận tải.

Giám sát hoặc bộ điều phối có thể dùng các mốc này để quyết định có tiếp tục chờ, đánh dấu instance chưa sẵn sàng hay khởi động lại tiến trình.

## 3. Thiết kế timeout theo nhiều cấp

Một giá trị timeout duy nhất thường không đủ. Hãy đặt giới hạn ở ba cấp và bảo đảm chúng phối hợp với nhau.

| Cấp timeout | Phạm vi | Mục đích |
|---|---|---|
| Startup deadline | Toàn bộ lần khởi động | Giới hạn tổng thời gian từ STARTING đến READY |
| Phase timeout | Một bước như tạo pool hoặc warm-up | Phát hiện bước chậm bất thường và xác định nơi xảy ra lỗi |
| Operation timeout | Một lần gọi mạng, lấy connection hoặc đọc dữ liệu | Giới hạn thao tác blocking ở tầng thấp |

### 3.1. Deadline tổng

Deadline tổng là thời điểm cuối cùng mà startup được phép hoàn tất. Mọi giai đoạn dùng chung deadline này. Khi một giai đoạn kết thúc, giai đoạn tiếp theo chỉ nhận phần thời gian còn lại.

Ví dụ, startup có ngân sách 40 giây:

| Giai đoạn | Giới hạn riêng | Ngân sách còn lại sau khi hoàn tất đúng hạn |
|---|---:|---:|
| Kiểm tra cấu hình | 3 giây | 37 giây |
| Kết nối database | 10 giây | 27 giây |
| Khởi tạo pool và broker | 8 giây | 19 giây |
| Warm-up cache | 12 giây | 7 giây |
| Readiness check | 5 giây | 2 giây dự phòng |

Các con số chỉ minh họa cách phân bổ. Khi thiết lập thực tế, hãy đo startup trong điều kiện bình thường và khi hệ thống phụ thuộc chậm. Chọn ngân sách đủ cho biến động hợp lý, đồng thời giữ thời gian cho rollback và xử lý của bộ điều phối.

Nếu mỗi giai đoạn tự bắt đầu một bộ đếm mới mà không kiểm tra deadline tổng, năm lần retry kéo dài 10 giây có thể biến một startup dự kiến 40 giây thành vài phút. Deadline chung ngăn việc cộng dồn ngoài dự kiến.

### 3.2. Timeout theo giai đoạn

Timeout của một giai đoạn giúp khoanh vùng nguyên nhân. Ví dụ:

- Đọc cấu hình cục bộ thường cần thời gian ngắn.
- Kết nối database có thể cần thời gian lớn hơn do DNS, TCP, TLS và xác thực.
- Warm-up cache phụ thuộc kích thước dữ liệu và tải của dependency.
- Readiness check nên kiểm tra các điều kiện thiết yếu, không chạy lại toàn bộ tác vụ khởi tạo nặng.

Timeout giai đoạn không được vượt quá thời gian còn lại của startup deadline. Ngân sách thực tế của một bước là giá trị nhỏ hơn giữa timeout riêng của bước và thời gian còn lại toàn cục.

### 3.3. Timeout tại thao tác blocking

Deadline ở tầng điều phối không tự động ngắt một lời gọi đang block. Mỗi API có thể chặn cần có timeout phù hợp, ví dụ:

- HTTP connect timeout và request timeout.
- JDBC login timeout hoặc query timeout theo khả năng driver.
- Connection pool acquire timeout.
- Socket connect/read timeout.
- Timeout khi chờ lock, semaphore hoặc tác vụ nền.

Cần kiểm tra tài liệu của thư viện và driver đang dùng để xác nhận timeout áp dụng cho giai đoạn nào. Một timeout kết nối không nhất thiết giới hạn thời gian đọc response; timeout truy vấn cũng không nhất thiết giới hạn thời gian lấy connection từ pool.

### 3.4. Dùng đồng hồ monotonic

Đo thời lượng bằng đồng hồ monotonic, chẳng hạn System.nanoTime() trong Java. Không tính deadline bằng đồng hồ lịch như LocalDateTime hoặc System.currentTimeMillis(), vì đồng hồ hệ thống có thể được đồng bộ hoặc điều chỉnh trong khi ứng dụng chạy.

Deadline là một mốc đo thời gian trôi qua, không phải một thời điểm lịch. Hãy truyền phần thời gian còn lại xuống các bước thay vì truyền một timestamp phụ thuộc múi giờ.

## 4. Chọn ngân sách và xử lý retry

Ngân sách startup nên được xác định từ các bước thực tế:

- Với các bước chạy tuần tự, tổng thời gian dự kiến là tổng thời lượng của các bước.
- Với các bước chạy song song, thời lượng của nhóm gần với bước chậm nhất, cộng thêm chi phí điều phối và bước phụ thuộc tiếp theo.
- Cộng thêm khoảng dự phòng cho biến động hợp lý và thời gian rollback.
- Đối chiếu với startup timeout của môi trường triển khai để ứng dụng có đủ thời gian tự dọn dẹp trước khi bị buộc dừng.

Không đặt timeout quá ngắn khiến ứng dụng liên tục khởi động lại trong lúc dependency chỉ đang phục hồi chậm. Cũng không đặt timeout quá dài khiến instance lỗi giữ tài nguyên triển khai và làm chậm quá trình phục hồi.

### 4.1. Chỉ retry lỗi có thể phục hồi

Có thể cân nhắc retry với lỗi tạm thời như kết nối bị từ chối trong lúc database đang khởi động. Không nên retry vô hạn với lỗi cấu hình sai, thiếu secret, chứng chỉ hết hạn hoặc schema không tương thích.

Một chính sách retry cần có:

- Số lần thử tối đa.
- Backoff tăng dần, có jitter để nhiều instance không đồng loạt thử lại.
- Timeout riêng cho mỗi lần thử.
- Deadline tổng không được đặt lại sau mỗi lần thử.
- Điều kiện dừng rõ ràng khi lỗi thuộc nhóm không thể phục hồi.

Ví dụ, nếu startup còn 6 giây nhưng backoff kế tiếp là 8 giây, không thực hiện lần thử đó. Ghi nhận nguyên nhân hết ngân sách và chuyển sang rollback.

### 4.2. Retry phải an toàn

Một thao tác khởi động có thể được gọi lại chỉ khi biết rõ tác động của lần trước. Nếu lần gọi đầu đã tạo tài nguyên ở phía dịch vụ nhưng client timeout trước khi nhận phản hồi, lần gọi thứ hai có thể tạo bản ghi hoặc subscription trùng lặp.

Dùng idempotency key, tên tài nguyên ổn định, thao tác upsert hoặc bước kiểm tra trạng thái trước khi tạo mới khi phù hợp. Với thao tác không thể lặp an toàn, hãy xác minh kết quả lần trước trước khi retry.

## 5. Rollback tài nguyên đã cấp phát

Startup thường tạo ra nhiều tài nguyên theo thứ tự phụ thuộc. Nếu database pool được tạo trước cache, cache có thể phụ thuộc vào pool. Khi bước sau thất bại, rollback nên đóng cache trước rồi mới đóng pool.

Các nguyên tắc chính:

1. **Đăng ký cleanup ngay sau khi tạo tài nguyên.** Không chờ tới cuối startup mới ghi danh sách cần thu hồi.
2. **Thu hồi theo thứ tự ngược.** Tài nguyên được tạo sau thường phụ thuộc vào tài nguyên được tạo trước.
3. **Cleanup phải idempotent.** Gọi đóng lặp lại không làm hỏng trạng thái hoặc tạo thêm lỗi không cần thiết.
4. **Mỗi bước tự xử lý phần cấp phát dở dang.** Nếu một bước tạo ba đối tượng rồi thất bại ở đối tượng thứ ba, bước đó phải tự đóng hai đối tượng đã tạo trước khi ném lỗi.
5. **Rollback có giới hạn thời gian.** Một thao tác close bị treo không được giữ tiến trình ở trạng thái dọn dẹp vô hạn.
6. **Giữ lỗi gốc.** Lỗi startup là nguyên nhân chính; lỗi cleanup được đính kèm hoặc ghi nhận riêng.

Rollback là bù trừ tài nguyên trong tiến trình. Nó không tự động đảo ngược mọi tác động bên ngoài như email đã gửi, message đã được consumer khác xử lý hoặc giao dịch đã commit. Những tác động đó cần transaction, idempotency hoặc cơ chế bù trừ ở cấp nghiệp vụ.

### 5.1. Phân biệt rollback và shutdown bình thường

Rollback xảy ra khi startup chưa hoàn tất. Ứng dụng cần đóng những tài nguyên đã được tạo trong lần khởi động hiện tại và chuyển về trạng thái lỗi/dừng.

Graceful shutdown xảy ra sau khi ứng dụng đã READY. Nó cần ngừng nhận công việc mới, chờ công việc đang chạy trong thời hạn cho phép, sau đó đóng các tài nguyên theo thứ tự phù hợp.

Có thể dùng chung hàm đóng tài nguyên nếu hàm đó idempotent và hiểu rõ trạng thái hiện tại. Tuy nhiên, quy trình rollback không nên chờ drain request như một instance đang phục vụ, vì instance chưa được phép nhận tải.

## 6. Ví dụ triển khai bằng Java

Ví dụ sau minh họa deadline tổng, timeout từng bước và stack cleanup. Mỗi bước khởi động nhận ngân sách còn lại và trả về một AutoCloseable đại diện cho tài nguyên cần thu hồi.

~~~java
import java.time.Duration;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;
import java.util.concurrent.TimeoutException;

final class StartupDeadline {
    private final long deadlineNanos;

    StartupDeadline(Duration total) {
        if (total == null || total.isZero() || total.isNegative()) {
            throw new IllegalArgumentException("total timeout must be positive");
        }
        this.deadlineNanos = System.nanoTime() + total.toNanos();
    }

    Duration remaining() throws TimeoutException {
        long nanosLeft = deadlineNanos - System.nanoTime();
        if (nanosLeft <= 0) {
            throw new TimeoutException("startup deadline exceeded");
        }
        return Duration.ofNanos(nanosLeft);
    }

    Duration cap(Duration phaseLimit) throws TimeoutException {
        if (phaseLimit == null || phaseLimit.isZero() || phaseLimit.isNegative()) {
            throw new IllegalArgumentException("phase timeout must be positive");
        }

        Duration left = remaining();
        return left.compareTo(phaseLimit) < 0 ? left : phaseLimit;
    }
}

interface StartupStep {
    Duration timeout();

    // Phải tôn trọng budget và tự dọn phần cấp phát dở dang nếu ném lỗi.
    AutoCloseable start(Duration budget) throws Exception;
}

final class StartupRunner {
    static Deque<AutoCloseable> startAll(
            List<StartupStep> steps,
            Duration totalTimeout) throws Exception {

        StartupDeadline deadline = new StartupDeadline(totalTimeout);
        Deque<AutoCloseable> acquired = new ArrayDeque<>();

        try {
            for (StartupStep step : steps) {
                Duration budget = deadline.cap(step.timeout());
                long phaseStartedAt = System.nanoTime();

                AutoCloseable resource = step.start(budget);
                if (resource == null) {
                    throw new IllegalStateException(
                            "startup step did not return a cleanup handle");
                }

                // Đăng ký ngay để timeout được phát hiện sau khi bước trả về
                // vẫn thu hồi được tài nguyên vừa tạo.
                acquired.push(resource);

                if (System.nanoTime() - phaseStartedAt > budget.toNanos()) {
                    throw new TimeoutException("startup phase exceeded its budget");
                }

                deadline.remaining();
            }

            // Giữ stack này trong đối tượng ứng dụng để đóng theo thứ tự LIFO.
            return acquired;
        } catch (Exception startupFailure) {
            while (!acquired.isEmpty()) {
                try {
                    acquired.pop().close();
                } catch (Exception rollbackFailure) {
                    startupFailure.addSuppressed(rollbackFailure);
                }
            }
            throw startupFailure;
        }
    }
}
~~~

Trong ví dụ, push đặt tài nguyên mới nhất lên đầu stack. Khi có lỗi, pop đóng tài nguyên mới nhất trước, đúng thứ tự ngược với quá trình khởi tạo. Nếu close của một tài nguyên lỗi, vòng lặp vẫn tiếp tục thử đóng các tài nguyên còn lại; lỗi cleanup được thêm vào lỗi startup bằng addSuppressed.

Khi startup thành công, stack được trả về cho đối tượng quản lý vòng đời của ứng dụng. Đối tượng đó giữ stack để thực hiện graceful shutdown sau này. Không được bỏ stack sau khi startup thành công, vì như vậy ứng dụng sẽ mất nơi quản lý vòng đời các tài nguyên vừa tạo.

Ví dụ chỉ kiểm tra một bước có vượt ngân sách sau khi bước đó trả về. Nó không thể tự ngắt một lời gọi start() đang treo. Trong triển khai thực tế, các thao tác blocking phải dùng timeout của thư viện hoặc được chạy trong cơ chế thực thi có giới hạn thời gian. Nếu dùng Future.get(timeout), có thể gọi cancel(true) khi hết hạn, nhưng interrupt chỉ là tín hiệu yêu cầu dừng. Tác vụ phải chủ động kiểm tra interrupt và tự giải phóng tài nguyên; cancel(true) không bảo đảm một lời gọi native hoặc thư viện bỏ qua interrupt đã kết thúc ngay lập tức.

Một bước khởi động có trách nhiệm với phần cấp phát nội bộ của nó. Ví dụ, nếu bước tạo hai socket nhưng lỗi khi bind socket thứ hai, bước đó phải đóng socket thứ nhất trước khi ném lỗi. Runner chỉ có thể rollback những handle đã được trả về thành công.

### 6.1. Giới hạn thời gian cho rollback

AutoCloseable không định nghĩa timeout cho close(). Vì vậy, hợp đồng của từng tài nguyên cần quy định close hoàn tất trong thời gian hữu hạn hoặc cung cấp API đóng có timeout. Với thao tác có thể chờ mạng, cần cấu hình timeout đóng phù hợp và ghi nhận khi cleanup vượt ngân sách.

Nên dành một khoảng riêng cho rollback. Nếu toàn bộ thời gian của bộ điều phối bị startup tiêu thụ hết, tiến trình có thể bị kill trước khi cleanup hoàn tất. Hãy tính cả startup deadline, rollback reserve và thời gian dừng cứng của môi trường triển khai khi đặt cấu hình.

Không chạy cleanup song song một cách tùy tiện. Nếu cache cần connection pool để đóng đúng cách, đóng pool trước cache có thể khiến cleanup thất bại. Chỉ chạy song song những thao tác không phụ thuộc lẫn nhau và có cơ chế giới hạn thời gian rõ ràng.

## 7. Xử lý readiness và thông báo thất bại

Trong thời gian STARTING, readiness phải trả về chưa sẵn sàng. Khi startup thành công, ứng dụng cập nhật trạng thái READY sau khi mọi bước bắt buộc hoàn tất. Nếu timeout hoặc lỗi xảy ra:

- Đặt trạng thái FAILED trước khi bắt đầu rollback để các thành phần khác không tiếp tục nhận công việc.
- Ngừng mở thêm tài nguyên hoặc khởi tạo thêm dependency.
- Thực hiện rollback theo thứ tự ngược.
- Ghi nhận lỗi gốc, giai đoạn lỗi, thời gian đã sử dụng và các lỗi cleanup.
- Kết thúc startup với mã lỗi phù hợp để bộ quản lý tiến trình quyết định hành động tiếp theo.

Không báo READY trước rồi mới chạy warm-up hoặc kiểm tra dependency ở background nếu các công việc đó là điều kiện bắt buộc để phục vụ request. Nếu có một phần khởi tạo không bắt buộc, hãy định nghĩa rõ chức năng nào được phép hoạt động trước và readiness phản ánh chính xác hợp đồng đó.

Thông báo lỗi nên chỉ ra được:

- Tên giai đoạn bị lỗi.
- Timeout được cấu hình và thời gian thực tế đã chờ.
- Dependency liên quan, nếu có.
- Lỗi gốc và nguyên nhân gốc của timeout khi xác định được.
- Số lần retry đã thực hiện.
- Kết quả rollback, gồm các tài nguyên đóng thất bại.

Không ghi secret, token, mật khẩu hoặc chuỗi kết nối có thông tin xác thực vào log.

## 8. Theo dõi và điều tra startup chậm

Nên theo dõi tối thiểu các chỉ số:

| Chỉ số | Ý nghĩa |
|---|---|
| startup_duration_seconds | Tổng thời gian từ bắt đầu startup đến READY hoặc FAILED |
| startup_phase_duration_seconds | Thời lượng của từng giai đoạn |
| startup_timeouts_total | Số lần timeout theo giai đoạn |
| startup_failures_total | Số lần startup thất bại theo nhóm nguyên nhân |
| startup_retries_total | Số lần retry |
| rollback_duration_seconds | Thời gian thực hiện rollback |
| rollback_failures_total | Số lần đóng tài nguyên thất bại |

Tên metric và nhãn cần tuân theo quy ước của hệ thống quan sát đang dùng. Dùng nhãn có tập giá trị hữu hạn như phase và error_type; tránh đưa request ID, địa chỉ kết nối động hoặc exception message vào nhãn metric vì chúng làm tăng cardinality.

Log theo từng lần khởi động nên có startup attempt ID để liên kết các sự kiện. Ghi timestamp, phase, elapsed time, remaining budget, timeout limit, retry count và kết quả cleanup. Không dùng attempt ID làm nhãn metric có cardinality cao.

Khi điều tra, hãy so sánh thời lượng từng phase giữa các lần khởi động. Nếu database connect tăng đột biến, kiểm tra DNS, mạng, TLS, xác thực và giới hạn kết nối. Nếu warm-up tăng, kiểm tra lượng dữ liệu, truy vấn, cache miss và tải dependency. Nếu rollback kéo dài, xác định close nào đang block và tài nguyên nào phụ thuộc vào nó.

## 9. Kiểm thử timeout và rollback

Một bài kiểm thử startup cần xác nhận cả kết quả lỗi lẫn trạng thái tài nguyên sau lỗi. Có thể dùng fake dependency hoặc test double có thể cấu hình thời gian chờ và điểm phát sinh lỗi.

| Tình huống | Kết quả cần xác minh |
|---|---|
| Một phase hoàn tất trong ngân sách | Startup tiếp tục phase kế tiếp |
| Một phase trả về sau phase timeout | Startup thất bại và handle vừa tạo được rollback |
| Tổng deadline hết trước khi phase kế tiếp bắt đầu | Không bắt đầu phase mới |
| Dependency timeout nhiều lần | Retry dừng khi hết số lần hoặc deadline |
| Lỗi ở phase thứ ba | Tài nguyên phase hai rồi phase một được đóng |
| Một close() ném exception | Các tài nguyên còn lại vẫn được thử đóng |
| Một phase tạo tài nguyên dở dang rồi lỗi | Chính phase đó đóng phần tài nguyên chưa bàn giao |
| Thread startup bị interrupt | Tác vụ dừng có kiểm soát, giữ interrupt status khi xử lý phù hợp |
| Startup thất bại | Readiness không chuyển sang READY |
| Gọi cleanup nhiều lần | Không tạo lỗi hoặc tác dụng phụ ngoài dự kiến |
| Retry một thao tác tạo tài nguyên | Không sinh tài nguyên trùng lặp |
| Cleanup bị treo | Có timeout/giám sát và có log xác định tài nguyên gây treo |

Nên dùng đồng hồ giả hoặc abstraction đo thời gian nếu cần kiểm thử deadline nhanh và ổn định. Tránh dựa vào sleep dài trong unit test vì kết quả dễ dao động theo tải máy chạy test.

Một kiểm thử tích hợp nên mô phỏng dependency khởi động chậm hoặc từ chối kết nối, sau đó xác minh ứng dụng không nhận traffic, giải phóng pool/socket đã tạo và kết thúc trong giới hạn thời gian đã định. Đồng thời kiểm tra log và metric để chắc chắn nguyên nhân timeout có thể được truy vết.

## 10. Các lỗi thiết kế thường gặp

- **Đặt timeout riêng nhưng quên deadline tổng:** nhiều phase và retry nối tiếp khiến startup vượt xa thời gian dự kiến.
- **Chỉ đặt timeout ở lớp ngoài:** một lệnh I/O bị block có thể không phản hồi khi deadline tổng đã hết.
- **Dùng sleep để chờ dependency:** ứng dụng chờ cố định dù dependency đã sẵn sàng hoặc tiếp tục chờ dù deadline đã hết. Nên dùng retry có backoff, jitter và deadline.
- **Retry mọi exception:** lỗi cấu hình hoặc xác thực không thể tự hết và chỉ làm chậm phục hồi.
- **Đóng tài nguyên theo thứ tự tạo:** thành phần phụ thuộc bị đóng trước dependency mà nó cần để cleanup.
- **Chỉ ghi log lỗi rollback:** lỗi startup gốc bị che khuất, làm khó điều tra nguyên nhân.
- **Đánh dấu READY quá sớm:** request đến khi pool hoặc dependency bắt buộc vẫn chưa sẵn sàng.
- **Tin rằng cancel(true) luôn dừng task:** task có thể bỏ qua interrupt và tiếp tục giữ tài nguyên.
- **Không dọn phần cấp phát dở dang trong một phase:** runner chưa nhận được cleanup handle nên không thể thu hồi tài nguyên đó.

## 11. Quy trình áp dụng

Khi thiết kế hoặc sửa một quy trình startup, thực hiện lần lượt:

1. Liệt kê các phase, dependency và tài nguyên mỗi phase tạo ra.
2. Xác định điều kiện READY và phân biệt bước bắt buộc với bước tùy chọn.
3. Đo thời gian startup bình thường, khi dependency chậm và khi tải tăng.
4. Đặt deadline tổng, timeout từng phase và timeout cho thao tác blocking.
5. Truyền ngân sách còn lại xuống từng phase; không reset deadline khi retry.
6. Đăng ký cleanup ngay sau khi cấp phát thành công và đóng theo thứ tự ngược.
7. Bảo đảm phase tự cleanup nếu lỗi xảy ra trước khi trả handle.
8. Giới hạn thời gian rollback và ghi nhận lỗi cleanup.
9. Chỉ chuyển READY khi tất cả điều kiện bắt buộc đã đạt.
10. Kiểm thử timeout, retry, rollback, interrupt và readiness trước khi triển khai.

Một quy trình startup tốt có thể trả lời rõ ba câu hỏi: ứng dụng được phép chờ đến khi nào, tài nguyên nào đã được tạo nếu một bước thất bại, và làm sao xác nhận tiến trình đã trở về trạng thái an toàn. Khi ba câu hỏi này được thể hiện trong code, cấu hình và telemetry, sự cố khởi động sẽ dễ giới hạn tác động và điều tra hơn.

