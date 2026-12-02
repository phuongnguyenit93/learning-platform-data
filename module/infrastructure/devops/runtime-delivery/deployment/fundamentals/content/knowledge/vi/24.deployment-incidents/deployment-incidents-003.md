# Tiến trình thoát sớm, lặp khởi động hoặc chưa sẵn sàng

Sau khi triển khai một phiên bản mới, workload có thể không hoạt động như dự kiến: process thoát ngay sau khi khởi chạy, container liên tục bị restart hoặc ứng dụng vẫn chạy nhưng không đạt trạng thái sẵn sàng nhận traffic. Ba biểu hiện này có thể trông giống nhau trên dashboard, nhưng nguyên nhân và cách xử lý khác nhau. Nếu chỉ tăng số lần restart hoặc kéo dài timeout mà chưa xác định đúng vấn đề, rollout có thể tiếp tục thất bại và làm tăng phạm vi ảnh hưởng.

Để xử lý sự cố, cần lần theo vòng đời từ lúc nền tảng tạo workload, tải artifact, khởi chạy process, nạp cấu hình, kết nối dependency đến khi readiness được xác nhận. Logs, exit code, container events, probe results và telemetry theo release giúp xác định process đã dừng vì lỗi ứng dụng, bị hệ thống kết thúc hay chỉ chưa đủ điều kiện phục vụ. Trong DEVOPS_DEPLOYMENT_FUNDAMENTALS, việc phân biệt các trạng thái này là cơ sở để quyết định sửa cấu hình, điều chỉnh tài nguyên, pause rollout hoặc phục hồi phiên bản.

## 1. Phân biệt ba biểu hiện chính

**Thoát sớm (early process exit):** process chính bắt đầu chạy rồi kết thúc trước khi workload hoàn thành startup hoặc trước khi thực hiện được chức năng dự kiến. Process có thể thoát với mã lỗi, thoát bình thường do chạy nhầm command, hoặc bị hệ điều hành/container runtime kết thúc.

**Lặp khởi động (restart loop):** nền tảng liên tục tạo lại hoặc khởi động lại container/process vì lần chạy trước kết thúc hoặc bị đánh giá không khỏe. Trong Kubernetes, một biểu hiện quen thuộc là `CrashLoopBackOff`; trạng thái này mô tả việc runtime tăng khoảng chờ giữa các lần restart, không phải nguyên nhân gốc.

**Chưa sẵn sàng (not ready):** process vẫn chạy nhưng chưa đáp ứng điều kiện nhận traffic. Có thể ứng dụng đang khởi tạo, dependency chưa sẵn sàng, readiness endpoint trả lỗi hoặc probe được cấu hình sai. Not ready không đồng nghĩa process đã crash.

| Biểu hiện | Process | Hành vi nền tảng | Tác động thường gặp |
|---|---|---|---|
| Thoát sớm | Đã kết thúc | Có thể đánh dấu workload failed hoặc restart theo policy | Instance không duy trì được |
| Restart loop | Kết thúc hoặc bị kill lặp lại | Khởi động lại theo restart policy/backoff | Không có capacity ổn định, log bị phân tán qua nhiều lần chạy |
| Not ready | Vẫn chạy | Thường giữ instance nhưng không đưa vào endpoint phục vụ | Replica tồn tại nhưng không nhận traffic |

Một workload có thể trải qua nhiều biểu hiện nối tiếp. Ví dụ, ứng dụng khởi động chậm nên readiness chưa đạt; liveness probe lại được cấu hình quá ngắn và liên tục kill process, cuối cùng tạo restart loop. Cần xác định thứ tự sự kiện thay vì chỉ nhìn trạng thái cuối.

## 2. Hiểu vòng đời startup

Một ứng dụng thường đi qua các bước sau trước khi nhận request:

1. Nền tảng xác định target, tải image/package và chuẩn bị filesystem hoặc volume.
2. Runtime tạo container/process với command, arguments, environment và identity đã khai báo.
3. Process chính bắt đầu, khởi tạo runtime, đọc cấu hình và secrets.
4. Ứng dụng khởi tạo thread, cache, connection pool và tài nguyên nội bộ.
5. Ứng dụng kết nối các dependency bắt buộc như database, queue, service discovery hoặc API nội bộ.
6. Ứng dụng nạp schema/configuration cần thiết và hoàn tất startup task.
7. Startup/readiness check xác nhận điều kiện phục vụ.
8. Nền tảng đưa instance vào endpoint hoặc load balancer để nhận traffic.

Lỗi ở bất kỳ bước nào cũng có thể ngăn startup hoàn tất. Chẳng hạn image tải thành công nhưng command sai; process chạy nhưng không đọc được secret; kết nối database thất bại; hoặc ứng dụng trả readiness thành công trước khi thực sự xử lý được request.

Khi điều tra, hãy xác định bước cuối cùng đã hoàn tất và bước đầu tiên thất bại. Cách này giúp thu hẹp phạm vi từ toàn bộ hệ thống xuống đúng lớp: artifact, runtime, cấu hình, quyền, tài nguyên, dependency hay probe.

## 3. Đọc exit code và termination reason

Exit code là manh mối quan trọng, nhưng cần đọc cùng termination reason, signal, event và log của đúng lần chạy. Quy ước exit code có thể khác theo runtime, shell và ứng dụng.

| Dấu hiệu thường gặp | Cách diễn giải cần kiểm tra |
|---|---|
| Exit code `0` | Process kết thúc thành công theo chính nó; với service dài hạn, có thể command đã chạy xong hoặc entrypoint không khởi chạy server như mong đợi |
| Exit code khác `0` | Process báo lỗi; cần xem log cuối, exception và command/argument |
| `1` hoặc mã ứng dụng riêng | Lỗi tổng quát hoặc mã lỗi do ứng dụng định nghĩa; không đủ để kết luận nguyên nhân |
| `126` | Trên nhiều shell, command tồn tại nhưng không thể thực thi, ví dụ thiếu quyền execute |
| `127` | Trên nhiều shell, không tìm thấy command hoặc executable |
| `137` | Thường tương ứng process bị kết thúc bằng SIGKILL; có thể liên quan OOM hoặc bị kill cưỡng bức, cần kiểm tra reason/event |
| `143` | Thường tương ứng SIGTERM; có thể là shutdown có chủ đích do rollout, scale-in hoặc timeout trước khi kill |

Không nên kết luận `137` luôn là OOMKilled. Có thể process bị kill bởi thao tác quản trị hoặc timeout. Tương tự, `143` không tự chứng minh ứng dụng shutdown sạch. Kiểm tra runtime state, OOM event, node condition, deployment event và thời điểm termination.

Với workload restart, xem log của lần container trước nếu nền tảng cung cấp. Log hiện tại có thể chỉ chứa thông báo khởi động lại và không còn stack trace gây lỗi ở lần trước.

## 4. Command, entrypoint và process chính

Một nguyên nhân phổ biến của thoát sớm là command hoặc entrypoint không đúng. Artifact có thể build thành công nhưng runtime lại gọi sai file, sai tham số hoặc sai working directory.

Kiểm tra các yếu tố:

- Image/package có chứa executable hoặc script được tham chiếu không?
- `ENTRYPOINT`, `CMD`, command và arguments có bị ghi đè bởi manifest không?
- Working directory có đúng với đường dẫn tương đối trong ứng dụng không?
- File có quyền execute và đúng line ending/interpreter không?
- Runtime architecture và binary architecture có tương thích không?
- Biến môi trường được mở rộng đúng ở shell hoặc process không?
- Command có phải một process server chạy liên tục hay chỉ là tác vụ one-shot?

Ví dụ, container chạy một script migration rồi kết thúc với exit code 0. Nếu deployment mong đợi một API server, process kết thúc bình thường vẫn khiến container không duy trì được. Cần xác nhận command chính khởi chạy đúng service và giữ process ở foreground theo cách runtime mong đợi.

Với container, nên hiểu rõ khác biệt giữa exec form và shell form của entrypoint. Shell trung gian có thể không chuyển signal đúng cách nếu script không `exec` process chính. Khi PID 1 không nhận hoặc xử lý SIGTERM phù hợp, graceful shutdown có thể thất bại và process bị kill sau thời gian chờ.

## 5. Cấu hình, environment và secrets

Process có thể thoát ngay khi nạp cấu hình nếu thiếu biến bắt buộc, giá trị sai định dạng hoặc secret reference không tồn tại. Lỗi thường chỉ xuất hiện ở một môi trường vì staging và production có cấu hình khác nhau.

Những điểm cần xác minh:

- Các biến bắt buộc có được truyền vào đúng container/process không?
- Tên biến có đúng chính tả và phân biệt chữ hoa/chữ thường theo runtime không?
- Giá trị boolean, số, URL, duration và enum có đúng định dạng không?
- File cấu hình được mount đúng đường dẫn và có quyền đọc không?
- Secret reference trỏ đúng secret/version của môi trường không?
- Credential đã hết hạn, bị thu hồi hoặc thiếu scope không?
- Cấu hình mới có tương thích với phiên bản ứng dụng đang chạy không?
- Có default nguy hiểm khiến process khởi động với endpoint hoặc mode sai không?

Không in secret hoặc toàn bộ environment vào log để điều tra. Ghi tên cấu hình, nguồn tham chiếu và trạng thái có/không có; che giá trị nhạy cảm. Nếu cần kiểm tra nội dung, dùng công cụ và quyền truy cập được quản lý.

Một ứng dụng nên xác thực cấu hình sớm và trả thông báo lỗi rõ ràng, không chứa bí mật. Nếu thiếu một biến bắt buộc, thông báo nên nêu tên trường hoặc nhóm cấu hình để người vận hành sửa đúng nơi.

## 6. Quyền truy cập và filesystem

Process có thể kết thúc khi không đọc được file cấu hình, không ghi được thư mục tạm, không truy cập được certificate hoặc chạy dưới user không có quyền cần thiết.

Kiểm tra:

- User/group chạy process có quyền đọc executable, config, certificate và mounted volume không?
- Thư mục làm việc, cache, log và temp path có tồn tại và ghi được không?
- Volume được mount đúng vị trí, đúng mode và không che khuất file cần thiết trong image không?
- File ownership hoặc permission có thay đổi giữa các môi trường không?
- Security context, read-only root filesystem hoặc policy sandbox có chặn thao tác không?
- Certificate/key có đúng format, chain và thời hạn hiệu lực không?

Không giải quyết lỗi permission bằng cách cấp quyền rộng như root hoặc `chmod 777` cho toàn bộ filesystem. Xác định đúng thao tác cần quyền nào rồi cấp quyền tối thiểu cho user, group hoặc volume tương ứng.

## 7. Dependency chưa sẵn sàng

Ứng dụng có thể khởi động nhưng thoát khi không kết nối được dependency. Ví dụ database chưa nhận connection, DNS chưa phân giải, certificate TLS không hợp lệ, queue broker chưa có listener hoặc API phụ thuộc đang bảo trì.

Phân biệt dependency bắt buộc và tùy chọn:

- **Dependency bắt buộc để phục vụ:** ứng dụng không thể xử lý request an toàn nếu dependency chưa sẵn sàng. Readiness nên phản ánh trạng thái này.
- **Dependency có thể phục hồi sau:** ứng dụng có thể khởi động và phục vụ một phần chức năng; cần degraded mode và giới hạn rõ các route bị ảnh hưởng.
- **Dependency chỉ dùng cho tác vụ nền:** lỗi có thể làm queue backlog tăng nhưng không nhất thiết khiến API frontend not ready.

Không nên để mọi lỗi dependency đều khiến process thoát ngay. Với lỗi tạm thời, ứng dụng có thể retry có giới hạn, exponential backoff và jitter, đồng thời báo readiness phù hợp. Retry vô hạn hoặc đồng loạt có thể tạo connection storm khi dependency phục hồi.

Kiểm tra cả DNS, network policy, firewall, TLS, authentication, connection quota và timeout. Một thông báo “connection refused” khác với “authentication failed” hoặc “name resolution failed”; mỗi loại dẫn đến hướng xử lý khác nhau.

## 8. Startup, readiness và liveness probes

Probe là tín hiệu nền tảng dùng để hiểu trạng thái ứng dụng. Cấu hình không phù hợp có thể biến một ứng dụng chậm khởi động thành restart loop.

**Startup probe** cho biết ứng dụng đã hoàn thành giai đoạn khởi tạo hay chưa. Trong thời gian startup chưa thành công, nền tảng có thể trì hoãn việc áp dụng liveness/readiness theo semantics của nền tảng.

**Readiness probe** cho biết instance có thể nhận traffic hay không. Khi readiness fail, nền tảng thường loại instance khỏi endpoint phục vụ nhưng không nhất thiết restart process.

**Liveness probe** cho biết process có còn hoạt động theo tiêu chí đã định không. Nếu liveness fail liên tục, nền tảng có thể restart container/process.

| Probe | Mục đích | Khi thất bại thường dẫn đến |
|---|---|---|
| Startup | Cho ứng dụng đủ thời gian hoàn tất bootstrap | Chưa chuyển sang các probe tiếp theo theo cấu hình nền tảng |
| Readiness | Ngăn instance chưa phục vụ được nhận traffic | Đánh dấu not ready hoặc loại khỏi endpoint |
| Liveness | Phát hiện process bị kẹt hoặc không thể tự phục hồi | Restart process/container sau số lần fail quy định |

Các probe nên kiểm tra đúng điều chúng đại diện. Liveness không nên phụ thuộc quá nhiều vào database hoặc API ngoài, nếu không một dependency tạm thời lỗi có thể khiến toàn bộ instance đồng loạt restart. Readiness có thể kiểm tra dependency bắt buộc để tránh gửi traffic đến instance không thể phục vụ.

## 9. Cấu hình probe và thời gian khởi động

Probe quá nhạy có thể gây restart không cần thiết; probe quá lỏng có thể giữ instance lỗi trong pool quá lâu.

Các tham số cần xem xét:

- Initial delay hoặc startup allowance phù hợp với startup time đo được.
- Timeout đủ cho endpoint health trong điều kiện tải bình thường.
- Period hợp lý để phát hiện lỗi mà không tạo quá nhiều request kiểm tra.
- Failure threshold và success threshold theo semantics nền tảng.
- Grace period cho shutdown và termination.
- Endpoint health nhẹ, ổn định và không tạo side effect.

Startup time cần được đo ở điều kiện gần production, gồm cache lạnh, tải image, migration check và kết nối dependency. Không đặt timeout dựa trên lần khởi động nhanh nhất trong máy phát triển.

Nếu startup kéo dài do migration hoặc warm-up, cân nhắc tách tác vụ thành job/init step có deadline và trạng thái riêng. Không kéo dài probe vô hạn để che giấu một bước khởi tạo bị treo.

## 10. Thiếu tài nguyên và bị hệ thống kết thúc

Process có thể bị kill khi vượt giới hạn memory, node chịu áp lực hoặc runtime không còn đủ tài nguyên. CPU throttling thường làm startup và xử lý request chậm, khiến probe timeout; memory pressure có thể dẫn đến OOM kill.

Những tín hiệu cần kiểm tra:

- Memory working set và peak so với limit.
- OOMKilled/termination reason, kernel event hoặc node memory pressure.
- CPU usage, throttling và thời gian chờ CPU.
- Disk/ephemeral storage, inode và I/O latency.
- Số thread, file descriptor, socket và connection pool.
- Resource request/limit so với capacity thực tế của node/cluster.
- Init container hoặc sidecar có tiêu thụ tài nguyên ngoài dự kiến không?

Nếu tăng memory limit nhưng node không có capacity, workload có thể vẫn Pending hoặc node tiếp tục chịu áp lực. Nếu CPU limit quá thấp, startup có thể kéo dài và probe fail dù ứng dụng không có bug. Cần xác định đúng bottleneck trước khi điều chỉnh.

## 11. Init container, migration và startup task

Một workload có thể chưa khởi chạy process chính vì init container hoặc startup task chưa hoàn tất. Nếu init step bị lỗi, container ứng dụng có thể không được tạo hoặc không đi đến readiness.

Kiểm tra:

- Init container đã hoàn thành hay đang lặp lại?
- Migration có quyền và kết nối đến database đúng môi trường không?
- Job khởi tạo có idempotent khi bị retry không?
- Startup task có thời hạn và checkpoint không?
- Có hai replica cùng chạy một migration độc quyền không?
- Migration có tương thích với phiên bản cũ đang phục vụ không?
- Log của init step có ghi lỗi riêng, tách khỏi log process chính không?

Không nên chạy migration phá hủy trong mỗi lần process restart. Nếu container crash và restart policy chạy lại entrypoint, tác vụ khởi tạo có thể được thực hiện lặp. Dùng migration job hoặc cơ chế lock/version rõ ràng cho thao tác một lần.

## 12. Graceful shutdown và tín hiệu kết thúc

Restart loop đôi khi không bắt đầu từ lỗi startup mà từ shutdown không hoàn chỉnh. Trong rolling update, nền tảng gửi SIGTERM hoặc tín hiệu tương đương để process dừng nhận request mới, hoàn tất request/job đang chạy và đóng kết nối. Nếu process không xử lý tín hiệu hoặc thời gian grace period quá ngắn, runtime có thể gửi SIGKILL.

Một ứng dụng xử lý shutdown tốt nên:

- Ngừng nhận công việc mới và chuyển readiness sang not ready.
- Drain request đang xử lý trong giới hạn thời gian.
- Hoàn tất hoặc lưu trạng thái job/message đang xử lý.
- Đóng connection pool, listener và tài nguyên theo thứ tự phù hợp.
- Ghi log shutdown có cấu trúc, không ghi secret.
- Kết thúc trước deadline của nền tảng.

Kiểm tra PID 1, signal forwarding, shell wrapper và `terminationGracePeriod` hoặc cấu hình tương đương. Nếu process con không nhận SIGTERM, hãy sửa entrypoint/supervisor thay vì chỉ tăng thời gian chờ.

## 13. Quy trình điều tra theo thứ tự

Khi workload thoát sớm, restart hoặc not ready, thực hiện các bước sau:

1. **Xác định phạm vi:** service, release ID, artifact digest, environment, region và số instance bị ảnh hưởng.
2. **Dựng timeline:** thời điểm deploy, tạo container, startup, probe failure, termination và restart.
3. **Xem trạng thái lần chạy trước:** exit code, signal, termination reason, OOM event và platform events.
4. **Đọc log đúng lần chạy:** log startup, exception cuối, log của init container và previous container nếu có.
5. **Kiểm tra command/artifact:** entrypoint, args, executable, working directory, architecture và image digest.
6. **Kiểm tra cấu hình/quyền:** environment, config mount, secret reference, user/group, filesystem và certificate.
7. **Kiểm tra dependency:** DNS, network, TLS, authentication, connection quota và health của dependency.
8. **Kiểm tra tài nguyên:** memory, CPU throttling, disk, file descriptor, node pressure và request/limit.
9. **Kiểm tra probes:** startup/readiness/liveness endpoint, timeout, threshold và startup duration.
10. **Đối chiếu phiên bản:** so sánh với release ổn định để xác định lỗi mới xuất hiện do artifact, config hay môi trường.
11. **Chọn hành động:** sửa cấu hình, giảm tải, pause rollout, rollback hoặc roll-forward dựa trên bằng chứng và tương thích dữ liệu.
12. **Xác minh phục hồi:** process ổn định, readiness đạt, smoke test pass, traffic đúng backend và metric trở lại ngưỡng.

Không thay đổi đồng thời nhiều tham số trong lúc điều tra nếu chưa cần thiết. Thay đổi từng yếu tố có kiểm soát giúp xác định nguyên nhân và tránh tạo thêm biến số.

## 14. Các biện pháp giảm tác động trong khi điều tra

Khi phiên bản mới không ổn định, ưu tiên ngăn lỗi lan rộng:

- Pause rollout hoặc không tăng thêm replica/region/cohort.
- Giữ traffic ở phiên bản ổn định nếu stable vẫn khỏe.
- Loại instance not ready khỏi endpoint và xác minh router thực sự ngừng gửi request.
- Giảm concurrency hoặc tạm dừng worker nếu dependency đang quá tải.
- Tắt feature flag có vấn đề nếu có thể cô lập an toàn.
- Giữ lại logs/events và deployment metadata trước khi xóa workload.
- Chọn rollback nếu artifact cũ còn tương thích; chọn roll-forward nếu dữ liệu/schema không cho phép quay lại.

Không nên restart liên tục mà không lưu log của lần chạy lỗi; điều đó có thể xóa dấu vết quan trọng. Nếu cần restart để phục hồi, hãy ghi lại trạng thái, reason và timestamp trước khi thao tác.

## 15. Ví dụ: Orders API restart loop sau release

Giả sử `orders-api` phiên bản `4.3.0` được triển khai vào staging. Container khởi động rồi restart nhiều lần, trong khi các instance cũ của `4.2.1` vẫn hoạt động.

Nhóm kiểm tra deployment event và thấy container mới thoát với mã `1`. Log của lần chạy trước cho biết ứng dụng không đọc được cấu hình `PAYMENT_ENDPOINT`. Kiểm tra manifest cho thấy staging overlay đã đổi tên biến từ `PAYMENT_PROVIDER_URL` nhưng code `4.3.0` vẫn yêu cầu tên cũ. Đây là lỗi cấu hình/contract giữa artifact và environment, không phải thiếu CPU hay database outage.

Nhóm pause rollout, giữ traffic ở stable, sửa cấu hình theo đúng hợp đồng hoặc tạo bản sửa code nếu tên biến mới là thay đổi chủ đích. Sau khi xác minh secret reference và endpoint, nhóm triển khai lại cùng artifact nếu chỉ cấu hình sai, chạy smoke test và theo dõi readiness. Nếu code mới không thể tương thích với cấu hình đang quản lý, nhóm tạo artifact mới và chạy lại các gate cần thiết.

Trong một tình huống khác, nếu process bị kết thúc với reason OOMKilled và memory peak vượt limit, nhóm cần xem memory profile, startup cache và request/limit. Tăng replica không giải quyết được việc mỗi instance đều vượt memory limit; cần điều chỉnh nhu cầu hoặc cấu hình tài nguyên sau khi xác minh capacity.

## 16. Các lỗi thường gặp khi xử lý startup và readiness

**Chỉ nhìn trạng thái restart:** không xem exit code và log previous instance. Lấy termination reason và timeline của từng lần chạy.

**Coi CrashLoopBackOff là nguyên nhân:** đây chỉ là trạng thái backoff sau nhiều lần thất bại. Tìm lỗi gốc ở process, config, dependency hoặc resource.

**Dùng liveness để kiểm tra mọi dependency:** database chậm làm tất cả instance restart đồng loạt. Đặt liveness nhẹ, readiness phản ánh khả năng nhận traffic.

**Readiness trả thành công quá sớm:** traffic đến instance trước khi cache, schema hoặc dependency sẵn sàng. Chỉ báo ready khi chức năng cốt lõi đáp ứng.

**Tăng probe timeout vô hạn:** che giấu startup bị treo hoặc dependency không hồi phục. Đặt deadline, đo startup và điều tra bước chậm.

**In toàn bộ environment để debug:** có thể làm lộ token và secret. Log tên biến/trạng thái, che giá trị nhạy cảm.

**Restart liên tục gây mất bằng chứng:** log của lần lỗi trước bị thay thế hoặc khó truy cập. Thu thập logs/events trước khi xóa hoặc thay workload.

**Cấp quyền quá rộng để chữa lỗi permission:** tăng blast radius nếu ứng dụng bị xâm nhập. Xác định quyền tối thiểu cần thiết.

**Retry dependency không giới hạn:** tạo connection storm và làm dependency càng khó phục hồi. Dùng backoff, jitter, timeout và giới hạn concurrency.

**Rollback mà không kiểm tra schema:** phiên bản cũ không đọc được dữ liệu mới. Xác minh compatibility trước khi chuyển traffic.

## 17. Checklist trước và sau deployment

Trước khi phát hành:

- Artifact có command, entrypoint, executable và runtime architecture đúng.
- Environment/config schema được xác thực và tương thích với phiên bản.
- Secret reference, certificate và quyền filesystem đã được kiểm tra.
- Dependency endpoint, DNS, TLS, credential và network policy hợp lệ.
- Startup duration được đo; startup/readiness/liveness probe có ngưỡng phù hợp.
- Resource request/limit đủ cho startup peak và tải bình thường.
- Init task/migration có timeout, lock/version và tính idempotent.
- Graceful shutdown và signal handling phù hợp với thời gian termination.
- Có artifact/cấu hình trước đó và điều kiện rollback/roll-forward rõ.

Trong và sau deployment:

- Theo dõi exit code, termination reason, restart count và platform events.
- Đọc logs của đúng container attempt, bao gồm previous instance và init step.
- Phân đoạn metric theo service version, release ID và target.
- Xác nhận startup hoàn tất trước khi readiness được đánh dấu thành công.
- Xác minh instance not ready không nhận traffic.
- Theo dõi OOM, CPU throttling, disk, connection và dependency health.
- Pause rollout khi restart loop hoặc critical readiness failure vượt guardrail.
- Chạy smoke test vào đúng release và xác nhận route đến backend mới.
- Ghi nhận nguyên nhân, hành động khắc phục và kết quả phục hồi trong deployment record.

Tiến trình thoát sớm, lặp khởi động và chưa sẵn sàng là ba trạng thái cần được phân biệt trước khi chọn biện pháp xử lý. Khi nhóm kiểm tra đúng lần chạy, đọc termination reason, lần theo startup sequence và đối chiếu cấu hình, dependency, tài nguyên cùng probe, nguyên nhân thường được khoanh vùng nhanh hơn. Kết hợp điều tra với pause rollout, giữ traffic ổn định và xác minh sau khắc phục giúp hạn chế sự cố lan rộng trong quá trình phát hành.
