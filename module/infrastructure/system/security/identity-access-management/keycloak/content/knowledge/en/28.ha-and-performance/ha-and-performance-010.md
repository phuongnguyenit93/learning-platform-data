# Kiểm thử tải đăng nhập, làm mới và quản trị

Một cụm Keycloak có thể hiển thị trang đăng nhập nhanh nhưng vẫn nghẽn khi nhiều ứng dụng refresh token cùng lúc hoặc khi tác vụ quản trị tạo hàng loạt người dùng. Kiểm thử tải cần mô phỏng đúng luồng, đúng dữ liệu và đúng trạng thái phiên để xác định năng lực phục vụ, điểm suy giảm và khả năng phục hồi.

Trong chương **HA và hiệu năng**, bài này xây dựng phương pháp kiểm thử ba nhóm workload: đăng nhập, làm mới token và quản trị. Nội dung áp dụng cho nền tảng quản lý danh tính tập trung Keycloak nói chung, không đi vào lập trình Java hay Spring.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Chuyển mục tiêu tải thành các kịch bản danh tính có thể đo và kiểm chứng.
- Phân biệt số user, số phiên, tốc độ bắt đầu luồng và HTTP request/giây.
- Thiết kế dữ liệu và token riêng cho từng người dùng ảo.
- Đo đúng đăng nhập thành công, refresh thành công và thao tác quản trị đúng kết quả.
- Chọn mô hình phát tải, pha thử và tiêu chí dừng phù hợp.
- Liên hệ lỗi/độ trễ với CPU, database, cache, pool, proxy và hệ thống liên kết.

Không có một con số request/giây đại diện cho mọi deployment. Kết quả chỉ có ý nghĩa khi đi cùng phiên bản, artifact, cấu hình bảo mật, topology, dữ liệu và mix workload đã dùng.

## 2. Xác định câu hỏi trước khi chạy

Một phép thử cần trả lời câu hỏi cụ thể, chẳng hạn:

- Cụm có đáp ứng giờ cao điểm với mức lỗi và độ trễ đã thống nhất không?
- Khi mất một node, năng lực còn lại có đủ cho tải mục tiêu không?
- Refresh token có gây tải database vượt ngân sách không?
- Tác vụ quản trị hàng loạt có ảnh hưởng đăng nhập ngoài mức cho phép không?
- Sau một đợt quá tải, queue và latency có trở về bình thường không?

Ghi rõ điều kiện chấp nhận theo từng luồng. Ví dụ một tổ chức có thể yêu cầu p95 riêng cho login, refresh và admin operation, cùng giới hạn lỗi bất ngờ. Các ngưỡng đó là mục tiêu nội bộ dựa trên nhu cầu, không phải mặc định Keycloak.

### Đơn vị đo phải rõ

| Đơn vị | Ý nghĩa |
|---|---|
| User trong dataset | Số tài khoản có thể dùng cho phép thử |
| Phiên đang tồn tại | Trạng thái session cần được hệ thống giữ/phục vụ |
| Người dùng ảo đang hoạt động | Các tác nhân hiện đang thực hiện hoặc chờ trong kịch bản |
| Login bắt đầu/giây | Tốc độ đưa luồng đăng nhập mới vào hệ thống |
| Login thành công/giây | Tốc độ hoàn tất đúng cả luồng theo điều kiện kiểm tra |
| HTTP request/giây | Tổng request, có thể nhiều request cho một login |
| Refresh/giây | Số lần làm mới token, không bằng số lần đăng nhập |
| Admin operation/giây | Đơn vị nghiệp vụ quản trị đã định nghĩa, có thể gồm nhiều API call |

50.000 người dùng trong database không có nghĩa 50.000 người đăng nhập đồng thời. Một lần đăng nhập nhiều bước cũng không tương đương một POST đến token endpoint.

## 3. Xây dựng ba workload riêng rồi kiểm tra tải trộn

| Workload | Mục đích | Nguồn lực thường cần quan sát |
|---|---|---|
| Đăng nhập | Năng lực thực hiện luồng xác thực và cấp token | CPU kiểm tra credential, database/cache, luồng HTTP, IdP/LDAP nếu có |
| Refresh | Năng lực phục vụ phiên và làm mới token lâu dài | Dữ liệu session, database/cache, pool, token processing |
| Quản trị | Năng lực đọc/ghi cấu hình và dữ liệu danh tính | Database, transaction, invalidation, permission checks, pagination |

Thử từng workload giúp xác định nút thắt. Thử trộn cho thấy chúng cạnh tranh như thế nào. Một hệ thống đạt mục tiêu khi chỉ refresh có thể suy giảm khi đồng thời có login bằng mật khẩu và đồng bộ user.

Mẫu khai báo kế hoạch dưới đây chỉ là **hợp đồng thử nghiệm**, không phải file cấu hình của một công cụ cụ thể:

```yaml
workload:
  browser_login:
    model: arrival_rate
    target_flows_per_second: 40
  token_refresh:
    model: paced_sessions
    active_sessions: 30000
    refresh_interval_seconds: 300
    stagger_start: true
  administration:
    model: arrival_rate
    target_operations_per_second: 2
```

Các số chỉ minh họa. Chu kỳ refresh 300 giây phải phù hợp token/session policy của bài thử; nó không tự được suy ra từ một thời hạn mặc định.

## 4. Chuẩn bị môi trường và dataset đại diện

Môi trường cần giống production ở những đặc điểm ảnh hưởng hành vi: phiên bản, build options, provider/theme, authentication flow, password policy, TLS/proxy, database engine, cache mode và topology.

| Nhóm dữ liệu | Đặc điểm nên mô phỏng |
|---|---|
| Realm/tenant | Số lượng và mức phân bố tải |
| User | Số tài khoản, thuộc tính, loại credential, federation nếu dùng |
| Role/group | Số lượng, quan hệ composite và membership đại diện |
| Client/scope/mapper | Capability, kích thước token và mapper đang dùng |
| Session | Online/offline theo nhu cầu, độ tuổi và số client session |
| Tích hợp ngoài | IdP, LDAP, SMTP với độ trễ và giới hạn đã biết |

Không chỉ lặp trên một user và một client rồi coi đó là tải của hàng chục nghìn người. Cache rất nóng, tranh chấp cùng dữ liệu và chính sách giới hạn session có thể làm workload khác hẳn thực tế.

Sử dụng dữ liệu tổng hợp, credential thử riêng và endpoint ngoài được quản trị. Không gửi email, SMS hoặc xác thực tới hệ thống production của đối tác ngoài một kế hoạch được phép và có giới hạn rõ.

### Tách chuẩn bị dữ liệu khỏi pha đo

Tạo user, hash password, client và session ban đầu có thể tiêu tốn nhiều tài nguyên. Nếu mục tiêu đang là đo steady-state refresh, không trộn toàn bộ chi phí tạo dataset vào cửa sổ đo mà không ghi nhận.

Ngược lại, nếu cần đo first-login hoặc provisioning, chi phí đó là một phần workload và phải được giữ. Ghi rõ điều kiện cache nóng/lạnh để kết quả có thể so sánh.

Keycloak Benchmark có dataset provider cho môi trường thử. Tài liệu cảnh báo không cài provider này trên production vì endpoint tạo/xóa dữ liệu không được bảo vệ theo cơ chế dùng cho vận hành thông thường. [Keycloak Benchmark — Dataset Guide](https://www.keycloak.org/keycloak-benchmark/dataset-guide/latest/).

## 5. Kịch bản đăng nhập phải hoàn tất đúng luồng

Với ứng dụng dùng Authorization Code, một kịch bản có thể gồm:

```text
Tạo state, nonce và PKCE theo client/luồng
    → mở authorization endpoint
    → xử lý cookie và các bước đăng nhập cần thiết
    → nhận callback đúng redirect URI
    → kiểm tra state và lấy code một lần
    → đổi code tại token endpoint
    → kiểm tra token và kết quả danh tính mong đợi
```

Công cụ cần giữ cookie và tham số chống giả mạo riêng cho từng tác nhân. Không hard-code code, state hoặc action URL của một lần đăng nhập rồi phát lại cho mọi user.

### HTTP `200` chưa đủ là login thành công

Trang báo sai mật khẩu hoặc một trang đăng nhập mới có thể vẫn trả `200`. Cần kiểm tra callback, kết quả đổi code và nội dung token theo mục tiêu, chẳng hạn issuer/audience cần thiết, user thử và role/claim được mong đợi.

Tách thời gian máy chủ xử lý khỏi think time của người dùng. Một người dừng 20 giây để nhập OTP là thời gian của luồng trải nghiệm, nhưng không thể quy toàn bộ 20 giây thành độ trễ xử lý request của Keycloak.

### Đúng kiểu đăng nhập đang triển khai

Không thay browser Authorization Code bằng một grant đơn giản khác chỉ để dễ viết script rồi gọi đó là benchmark cùng luồng. Nếu hệ thống dùng PKCE, MFA, WebAuthn hoặc broker, ghi rõ phần nào được mô phỏng và phần nào chưa được công cụ tự động hóa.

Một mock IdP giúp cô lập tải Keycloak, nhưng không đo khả năng phục vụ của IdP thật. Có thể cần hai phép thử: cô lập thành phần và end-to-end với giới hạn của các bên liên quan.

Không giảm độ mạnh password hashing hoặc bỏ kiểm tra bảo mật để đạt throughput cao hơn mà vẫn trình bày như cấu hình production. Với bad-login test, dùng kịch bản riêng và hiểu hành vi brute-force protection thay vì tắt nó tùy tiện.

## 6. Refresh token là workload có trạng thái

Kịch bản refresh cần bắt đầu từ phiên hợp lệ hoặc bộ dữ liệu phiên được chuẩn bị đúng. Mỗi tác nhân giữ token và trạng thái của chính mình.

Mã giả:

```text
session = login_or_obtain_test_session()

while scenario_is_running:
    wait_until_next_refresh_with_defined_pacing()

    response = refresh(session.current_refresh_token)
    check_expected_success_and_access_token(response)

    if configuration_expects_a_new_refresh_token:
        require response contains the expected refresh token
        session.current_refresh_token = response.refresh_token
    else:
        follow the configured protocol contract
```

Nếu cấu hình cấp refresh token mới, phải cập nhật giá trị trong bộ nhớ cho lần sau. Không để nhiều tác nhân dùng chung một refresh token hoặc tự tạo refresh song song trên cùng phiên trừ khi mục tiêu là kiểm tra chính tình huống cạnh tranh đó.

### Pacing theo hành vi client

Với `S` phiên hoạt động, mỗi phiên refresh một lần trong chu kỳ thực tế `T` giây và được phân tán đều:

```text
Refresh trung bình mỗi giây ≈ S / T
```

Ví dụ 30.000 phiên, chu kỳ 300 giây:

```text
30000 / 300 = 100 refresh/giây
```

`T` phải là chu kỳ client thực sự chọn, phù hợp thời hạn access token và session. Đặt mọi tác nhân refresh cùng một thời điểm tạo burst khác với workload đã phân tán. Cả hai có thể cần thử, nhưng phải gắn tên và mục tiêu riêng.

### Phân loại lỗi đúng

`invalid_grant` có thể do token hết hạn, token bị dùng sai, session đã logout, reuse/rotation policy hoặc lỗi trong script. Không gộp mọi lỗi này vào “máy chủ quá tải”.

Nếu request timeout sau khi server có thể đã xử lý, thử lại với token cũ có thể mang ngữ nghĩa khác. Mô phỏng retry giống client thực tế và ghi nhận trạng thái không chắc chắn, thay vì retry đến khi xanh rồi bỏ qua các lần lỗi.

Keycloak Benchmark có kịch bản Authorization Code hỗ trợ refresh lặp theo chu kỳ và số lần được cấu hình; cần kiểm tra phiên bản công cụ cùng cách quản lý kết nối. [Keycloak Benchmark — AuthorizationCode scenario](https://www.keycloak.org/keycloak-benchmark/benchmark-guide/latest/scenario/authorization-code).

## 7. Quản trị cần định nghĩa operation và kiểm tra side effect

“Admin API load” có thể là nhiều việc rất khác:

| Operation | Điều cần xác nhận |
|---|---|
| List/search user | Pagination, bộ lọc, số bản ghi và kích thước response |
| Đọc client/role | Đúng tài nguyên, quyền và cache state |
| Tạo user/client | Tạo đúng một tài nguyên, định danh duy nhất, không bỏ sót lỗi |
| Cập nhật thuộc tính hoặc quyền | Đọc lại và kiểm tra thay đổi thực sự có hiệu lực |
| Thêm/xóa group membership | Quan hệ đúng, không tác động user ngoài bài thử |
| Xóa tài nguyên thử | Chỉ xóa tài nguyên do run sở hữu và xác nhận kết quả |

Một operation nghiệp vụ có thể gồm nhiều API call. Báo cáo cả operation/giây lẫn request/giây để không so sánh nhầm.

Dùng danh tính automation riêng có quyền phù hợp, tách với tài khoản cá nhân. Không cấp full admin cho mọi tác nhân chỉ để tránh xử lý lỗi permission trong kịch bản.

### Dữ liệu thử phải có quyền sở hữu rõ

Tên tài nguyên có thể mang prefix và run ID để tra cứu, nhưng công cụ cleanup vẫn cần danh sách định danh đã tạo và phạm vi được phép. Không xóa mọi user có tên gần giống một prefix chung trong môi trường dùng chung.

Tạo/xóa lặp trên cùng một tên có thể tạo contention và hành vi khác provisioning hàng nghìn user mới. Ngược lại, chỉ tạo mà không xóa làm dataset tăng dần và ảnh hưởng kết quả theo thời gian. Chọn mô hình theo mục tiêu và ghi nhận sự tăng dữ liệu.

Cleanup có thể chạy ngoài pha đo nếu không thuộc mục tiêu. Nếu benchmark là “create-and-delete”, cả hai phần là workload và cần được đo riêng cùng tổng operation.

Keycloak Benchmark có các scenario quản trị như tạo/xóa user, client hoặc role. Chọn scenario theo hành vi cần đo, không suy ra mọi CRUD đều có cùng chi phí. [Keycloak Benchmark — Scenario overview](https://www.keycloak.org/keycloak-benchmark/benchmark-guide/latest/scenario-overview).

## 8. Chọn mô hình phát tải phù hợp

### Closed model

Một số tác nhân cố định thực hiện thao tác, chờ hoàn tất, nghỉ theo pacing rồi lặp lại. Khi server chậm, mỗi vòng kéo dài và tốc độ phát mới tự giảm.

Mô hình này phù hợp cho những câu hỏi như “một nhóm người dùng đồng thời trải nghiệm thế nào”, nhưng có thể che tải chưa được phát nếu mục tiêu là giữ một tốc độ arrival cố định.

### Open/arrival-rate model

Luồng mới được lên lịch theo tốc độ xác định, tương đối độc lập với tốc độ hoàn tất. Cần đủ tài nguyên generator để tạo các tác nhân đang đồng thời chờ.

Sự khác biệt liên quan đến coordinated omission: trong closed model, server chậm có thể khiến công cụ giảm số lần đưa công việc mới vào, làm kết quả có vẻ nhẹ hơn tải đầu vào dự kiến. [Grafana k6 — Open and closed models](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/).

| Câu hỏi | Mô hình cần cân nhắc |
|---|---|
| Có 2.000 user cùng sử dụng với think time | Closed model với hành vi user được mô tả |
| Giữ 50 login mới mỗi giây bất chấp độ trễ | Arrival-rate model và đủ tác nhân dự phòng |
| Phiên refresh theo lịch riêng | Tác nhân có trạng thái, pacing và lịch phân tán |
| Tác vụ đồng bộ tạo user theo tốc độ đã biết | Arrival-rate hoặc batch model phản ánh hệ thống nguồn |

Mỗi mô hình cần báo số operation được lên lịch, thực sự bắt đầu, hoàn tất và bị bỏ vì generator thiếu khả năng. Không coi operation chưa phát được là một lần thành công của hệ thống.

## 9. Load generator cũng có thể là nút thắt

Cần theo dõi CPU, bộ nhớ, băng thông, socket, DNS, TLS và file descriptor của máy phát tải. Generator gần hết tài nguyên có thể tạo latency ở phía client hoặc không đạt tốc độ mục tiêu, dù Keycloak còn dung lượng.

Những yếu tố cần giữ và ghi rõ:

- Vị trí mạng và độ trễ từ generator đến proxy/Keycloak.
- Số generator, cách chia user/session và tránh dùng trùng token.
- Chính sách reuse HTTP connection, keep-alive và TLS handshake.
- Phần tài nguyên tĩnh được tải trong browser/protocol scenario.
- Đồng bộ thời gian và khoảng đo giữa các thành phần.
- Phiên bản script, công cụ và những tham số có ảnh hưởng workload.

Không dùng cùng một connection kéo dài cho toàn bộ bài thử nếu client thật thường mở kết nối mới; cũng không đóng mọi connection chỉ để tạo thêm tải nếu client thật dùng reuse. Keycloak Benchmark cho phép điều chỉnh hành vi kết nối của refresh; cần chọn theo kịch bản cần mô phỏng. [Keycloak Benchmark — Benchmark configuration](https://www.keycloak.org/keycloak-benchmark/benchmark-guide/latest/configuration).

Tải chỉ một user qua một cookie jar cũng không mô phỏng hàng nghìn trình duyệt. Mỗi tác nhân cần dữ liệu, cookie và state phù hợp.

## 10. Chạy theo các pha có mục tiêu

| Pha | Mục đích | Cần quan sát |
|---|---|---|
| Smoke | Xác nhận script, dữ liệu, quyền và kiểm tra kết quả | Không có lỗi logic trước khi tăng tải |
| Warm-up | Làm ổn định những thành phần theo mục tiêu cache nóng | Cache, pool, startup và độ trễ ban đầu |
| Steady state | Kiểm tra tải mục tiêu trong khoảng đủ quan sát | Throughput thành công, percentile, tài nguyên |
| Ramp/step | Tìm điểm bắt đầu suy giảm | Queue, pool wait, latency và lỗi tăng |
| Burst | Kiểm tra đợt tải ngắn hoặc refresh đồng loạt | Load shedding và thời gian trở về bình thường |
| Soak | Kiểm tra qua nhiều chu kỳ token/session | Memory, connection churn, dữ liệu tăng và lỗi theo thời gian |
| Failure/recovery | Mất node hoặc phụ thuộc chậm trong lab | Dung lượng còn lại, lỗi tạm và phục hồi |

Thời lượng phụ thuộc câu hỏi và chu kỳ cần bao phủ. Một bài refresh chạy ngắn hơn chu kỳ refresh của phần lớn phiên không kiểm tra được hành vi dài hạn đó. Một bài soak cũng cần đủ dài để thấy tác vụ định kỳ hoặc giới hạn thời gian liên quan.

Ghi cửa sổ warm-up và measurement riêng. Không loại bỏ giai đoạn lỗi chỉ để percentile đẹp; nếu loại một pha khỏi thống kê steady state, vẫn báo kết quả pha đó.

### Tiêu chí dừng

Đặt trước điều kiện dừng như database đạt giới hạn nguy hiểm, memory/queue tăng không kiểm soát, lỗi vượt ngưỡng đã định hoặc dữ liệu thử tác động ngoài phạm vi. Khi dừng, vẫn thu thập bằng chứng và ghi rõ pha/tải cuối đạt được.

## 11. Đo đúng thành công và độ trễ

Mỗi scenario cần một định nghĩa thành công có ý nghĩa nghiệp vụ:

| Scenario | Ví dụ điều kiện thành công |
|---|---|
| Login | Đúng callback/state, đổi code thành công, token và danh tính đúng |
| Refresh | Có access token hợp lệ theo cấu hình; vòng đời refresh token được xử lý đúng |
| Tạo user | API thành công và tài nguyên đọc lại đúng thuộc tính cần thiết |
| Gán role | Quan hệ được lưu, kết quả quyền phù hợp phép kiểm tra đã chọn |
| Search | Kết quả và pagination phù hợp dữ liệu thử, không chỉ body không rỗng |

Tách các nhóm số liệu:

- Operation được lên lịch, bắt đầu và hoàn tất.
- Thành công hợp lệ và lỗi bất ngờ.
- Lỗi chủ đích trong negative scenario.
- Timeout hoặc request bị ngắt mà chưa xác định kết quả.
- Operation bị generator bỏ hoặc không phát được.

Đo p50/p95/p99 theo từng scenario và theo từng pha, cùng số mẫu. Một percentile tổng trộn login nhiều bước với refresh nhanh có thể che vấn đề của từng nhóm.

Đối với timeout, không chỉ báo percentile của các request thành công. Nếu bỏ mọi timeout khỏi kết quả rồi chỉ vẽ thời gian còn lại, báo cáo sẽ đánh giá thấp mức suy giảm.

## 12. Liên hệ kết quả với quan sát phía hệ thống

| Lớp | Tín hiệu hữu ích |
|---|---|
| Keycloak từng instance | CPU, memory, queue, tỷ lệ lỗi, thời gian xử lý và restart |
| Database/pool | Active/idle/pending, wait, query/transaction latency, lock và I/O |
| Cache/cluster | Miss, remote operation, state transfer, membership và network |
| Outgoing HTTP/LDAP | Connect/read/pool wait, độ trễ và lỗi theo phụ thuộc |
| Proxy/load balancer | Queue, backend distribution, timeout, TLS và load shedding |
| Generator | Actual arrival rate, tác nhân chờ, dropped operations và tài nguyên |

Một số giả thuyết cần đối chiếu:

- Login chậm cùng CPU cao nhưng DB ít bận: kiểm tra chi phí credential và tài nguyên compute.
- Refresh chậm cùng DB pool wait: kiểm tra dữ liệu session, query và ngân sách connection.
- Admin write làm login xấu đi: kiểm tra transaction/lock, invalidation và cạnh tranh nguồn lực.
- Chỉ một node chậm: kiểm tra phân bố tải, affinity, network hoặc resource limit riêng.
- Target rate không đạt nhưng server còn nhàn: kiểm tra generator và mô hình phát tải.

Không tăng pool hoặc thread theo phản xạ chỉ vì có timeout. Xác định lớp đang chờ và khả năng xử lý của phụ thuộc trước khi thay.

Health `UP` không chứng minh đạt SLO. Metrics scrape thành công cũng không chứng minh luồng login đúng. Kết hợp health, metrics và kết quả kiểm tra nghiệp vụ của generator.

## 13. Công cụ và giới hạn bảo mật

Keycloak Benchmark cung cấp kịch bản và công cụ hỗ trợ benchmark có thể tái lập. Cần chọn release công cụ phù hợp với Keycloak; tài liệu phân biệt binary theo release với nhánh phát triển phục vụ nightly. [Keycloak Benchmark — Overview and compatibility](https://www.keycloak.org/keycloak-benchmark/).

Cũng có thể dùng công cụ phát tải khác nếu nó mô phỏng đúng giao thức và quản lý trạng thái. Tên công cụ không thay cho việc xác nhận luồng, arrival rate và kết quả.

Các yêu cầu dữ liệu và quyền cần giữ:

- Dùng credential thử và danh tính admin tự động có phạm vi rõ.
- Không log password, client secret, token, cookie hoặc response nhạy cảm.
- Kiểm soát tính năng log HTTP khi lỗi, vì nó có thể chứa dữ liệu xác thực.
- Bảo vệ dataset, report, trace và artifact theo dữ liệu thực tế.
- Tách nơi phát tải khỏi quyền thay đổi cấu hình ngoài bài thử.
- Không đưa provider tạo dữ liệu không được bảo vệ vào production.

Nếu công cụ chỉ nhận credential bằng CLI, đánh giá cách bảo vệ runner, process listing và log theo môi trường. Không chép secret production vào lệnh ví dụ hoặc repository để tiện tái chạy.

## 14. Báo cáo để người khác tái lập và đánh giá

Một báo cáo nên có:

| Nội dung | Chi tiết cần ghi |
|---|---|
| Mục tiêu và điều kiện chấp nhận | Luồng, mức tải, latency/error và kịch bản chịu lỗi |
| Deployment | Version/digest, feature, số node, CPU/RAM, database/cache/proxy |
| Dataset | Số realm/user/client/role/session và phân bố |
| Kịch bản | Trình tự, pacing, retry, cookie/token handling và connection reuse |
| Phát tải | Mô hình, tốc độ đặt, tốc độ thực, generator và vị trí mạng |
| Kết quả | Thành công/giây, lỗi theo loại, percentile và số mẫu từng pha |
| Quan sát | Các tín hiệu nguồn lực và thời điểm thay đổi trạng thái |
| Giới hạn | Luồng chưa mô phỏng, mock bên ngoài, dữ liệu nhỏ hoặc khác biệt môi trường |
| Artifact | Revision script, cấu hình không nhạy cảm và ID run |

Không trình bày số “RPS tối đa” mà thiếu tỷ lệ lỗi, loại operation và điều kiện tải. Một hệ thống từ chối phần lớn request rất nhanh có thể tạo số response/giây lớn nhưng không đạt năng lực phục vụ hợp lệ.

So sánh trước/sau chỉ có ý nghĩa khi các khác biệt được kiểm soát. Nếu đổi password policy, số mapper hoặc kích thước dataset, cần ghi rõ đó không còn là cùng workload.

## 15. Quy trình thực hành có thể lặp lại

Một vòng kiểm thử hoàn chỉnh có thể gồm:

1. Xác định mục tiêu riêng cho login, refresh và admin operation.
2. Tạo môi trường/dataset tổng hợp, khóa revision artifact và script.
3. Chạy smoke để xác nhận mọi bước và kiểm tra kết quả đều đúng.
4. Đo từng workload, rồi chạy mix gần thực tế.
5. Tăng tải có kiểm soát để tìm điểm suy giảm và xác nhận load shedding.
6. Chạy đủ chu kỳ token/session và thử trạng thái lỗi trong lab.
7. Kiểm tra generator không phải nút thắt, phân loại mọi loại lỗi.
8. Điều chỉnh một nhóm tham số có giả thuyết rõ và chạy lại theo điều kiện tương đương.
9. Báo cáo bằng chứng, giới hạn và mức tải được chấp nhận.
10. Cleanup đúng tài nguyên của run, bảo vệ report và thu hồi credential không còn dùng.

Kiểm thử tải có giá trị khi chứng minh được cả khả năng phục vụ và tính đúng của giao thức. Đăng nhập, refresh và quản trị có đặc tính nguồn lực khác nhau; mô phỏng đúng từng luồng và đo chúng trong cùng bức tranh giúp xác định dung lượng, giới hạn và cách phục hồi thực tế của Keycloak.
