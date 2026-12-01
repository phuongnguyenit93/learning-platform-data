# Cảnh báo brute force, lỗi IdP và gia tăng lỗi refresh token

## Mục tiêu và phạm vi

Nhiều lần đăng nhập thất bại có thể là người dùng gõ sai, client cấu hình lỗi, một IdP bên ngoài ngừng hoạt động hoặc một đợt dò credential. Tương tự, refresh token bị từ chối có thể là hành vi đúng khi phiên hết hạn, lỗi quản lý token ở client hoặc dấu hiệu replay. Nếu tất cả được gom thành một cảnh báo “Keycloak lỗi”, người trực khó chọn hành động phù hợp.

Một cảnh báo hữu ích cần nêu **điều quan sát được, phạm vi ảnh hưởng, mức tin cậy của giả thuyết và bước kiểm tra tiếp theo**. Nó phải phân biệt tín hiệu an ninh với lỗi khả dụng, đồng thời tránh phản ứng làm mất quyền truy cập của người dùng hợp lệ.

Sau bài này, bạn có thể:

- Xây dựng nguồn tín hiệu cho ba nhóm cảnh báo.
- Phân biệt loại audit event với nhãn user-event metric.
- Nhận diện mẫu brute force, password spraying và lockout bất thường.
- Phân tích lỗi IdP theo từng bước của luồng broker.
- Đánh giá refresh errors theo timeout, client, rotation và khả năng replay.
- Viết điều kiện có cửa sổ, mức tải tối thiểu, thời gian kéo dài và runbook.

Nội dung thuộc chương **Quan sát và sự kiện**, áp dụng cho Keycloak làm nền tảng danh tính tập trung với OIDC/SAML, MFA, federation, quản trị phiên và nhiều tenant. Ví dụ độc lập ngôn ngữ/framework ứng dụng. Các ngưỡng được nêu chỉ để minh họa phương pháp, cần hiệu chỉnh bằng baseline và yêu cầu vận hành của tổ chức.

## 1. Thiết kế cảnh báo từ dữ liệu có thật

### 1.1. Ba tầng tín hiệu

| Tầng | Nguồn | Vai trò |
|---|---|---|
| Tổng hợp | User-event metrics, HTTP metrics, metric phụ thuộc | Phát hiện tốc độ/tỷ lệ thay đổi và phạm vi lớn |
| Sự kiện chi tiết | User events, admin events, log được bảo vệ | Nhóm theo đối tượng, client, bước xử lý và thay đổi cấu hình |
| Kiểm chứng | Luồng thử hợp lệ, dependency probe, trace/log có chọn lọc | Xác nhận ảnh hưởng và thu hẹp nguyên nhân |

Metrics phù hợp để báo login errors tăng theo realm. Muốn biết bao nhiêu tài khoản bị thử hoặc một tài khoản bị thử từ bao nhiêu nguồn, cần nguồn chi tiết phù hợp. Không có phép truy vấn PromQL nào tự phục hồi dữ liệu user/IP nếu metric không chứa chúng.

### 1.2. Audit event và event metric dùng tên khác nhau

Metric `keycloak_user_events_total` sử dụng nhãn `event` và `error`; ví dụ chính thức dùng `event="login"`, error rỗng cho thành công và mã lỗi cho thất bại. Xem [Self-provided metrics](https://www.keycloak.org/observability/metrics-for-troubleshooting-keycloak).

Mẫu đối chiếu cần xác minh với release/flow đang dùng:

| Audit event | Dạng metric tương ứng cần kiểm tra |
|---|---|
| `LOGIN`, `LOGIN_ERROR` | `event="login"`, phân biệt bằng `error` |
| `REFRESH_TOKEN`, `REFRESH_TOKEN_ERROR` | `event="refresh_token"`, phân biệt bằng `error` |
| `IDENTITY_PROVIDER_LOGIN`, loại lỗi tương ứng | `event="identity_provider_login"`, phân biệt bằng `error` |

Không đặt `event="REFRESH_TOKEN_ERROR"` vào rule chỉ vì đã thấy tên đó trong log. Cũng không biến mọi lỗi ở token endpoint thành refresh error: endpoint còn xử lý các loại grant khác.

### 1.3. Điều kiện thu thập trước khi tin vào rule

User-event metrics cần được bật, có thể giới hạn tập event và các chiều realm/client/IdP. Chúng là counter theo instance, reset khi instance restart; cần thu mọi instance rồi tổng hợp. Xem [Monitoring user activities with event metrics](https://www.keycloak.org/observability/event-metrics).

Trước khi triển khai cảnh báo, kiểm tra:

- Tập event được đo có bao gồm login, refresh và các bước IdP cần dùng không?
- Tập user events được lưu hoặc chuyển tiếp có phục vụ điều tra không?
- Nhãn client/IdP có thật sự được bật, và chi phí cardinality có chấp nhận được không?
- Collector có nhận đủ node và gắn môi trường/cluster chính xác không?
- Timestamp, độ trễ nhận, trùng dữ liệu và thời hạn giữ có được hiểu rõ không?
- Khi mất dữ liệu, có tín hiệu riêng thay vì hiển thị mọi thứ bình thường không?

Bật Save events trong một realm không đồng nghĩa mọi user-event metric và đường SIEM đã được cấu hình đúng.

## 2. Cấu trúc một cảnh báo có thể hành động

### 2.1. Điều kiện, ngữ cảnh và phản ứng

Mỗi cảnh báo nên có:

```text
Tên mô tả điều quan sát được
Môi trường/cluster/realm và client/IdP khi có
Cửa sổ tính và ngưỡng đã hiệu chỉnh
Mức tải tối thiểu hoặc điều kiện có dữ liệu
Thời gian điều kiện phải kéo dài
Mức độ và nhóm nhận
Bằng chứng/dashboards có quyền truy cập phù hợp
Runbook kiểm tra và giới hạn phản ứng
Điều kiện đóng hoặc chuyển cấp
```

Tên “login failures tăng” chính xác hơn “đang bị brute force” khi chỉ có counter lỗi tổng hợp. Tên “refresh failure ratio cao” chính xác hơn “token bị đánh cắp” khi chưa có bằng chứng replay.

### 2.2. Kết hợp tỷ lệ và khối lượng

Một failure trong một request cho tỷ lệ 100%, nhưng mức ảnh hưởng khác 10.000 failures trong 10.000 requests. Với traffic lớn, một tỷ lệ nhỏ cũng có thể ảnh hưởng nhiều người.

Thiết kế có thể dùng hai nhánh: nhánh tỷ lệ cao khi đủ traffic và nhánh khối lượng lỗi lớn bất thường. Thêm baseline theo giờ/ngày hoặc nhóm client khi cần, nhưng giữ điều kiện đủ rõ để người trực giải thích được.

### 2.3. Cửa sổ tính khác thời gian chờ firing

Cửa sổ `5m` tính tình trạng trong năm phút vừa qua; `for: 3m` yêu cầu điều kiện tiếp tục đúng qua các lần đánh giá trong ba phút trước khi firing. Nó không có nghĩa chỉ tính ba phút dữ liệu. Xem [Prometheus Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).

Cửa sổ và thời gian chờ quá dài có thể phát hiện muộn; quá ngắn có thể tạo nhiễu. Chọn theo mục tiêu phát hiện và tính chất traffic, không sao chép mọi rule cùng một giá trị.

## 3. Cảnh báo brute force: từ lỗi tổng hợp đến mẫu hành vi

### 3.1. Những mẫu khác nhau cần quan sát

| Mẫu | Dấu hiệu cần điều tra | Dữ liệu chi tiết cần có |
|---|---|---|
| Nhiều lần thử vào một tài khoản | Failure tập trung, có thể từ nhiều nguồn | Realm, tham chiếu tài khoản, nguồn và thời gian |
| Một nguồn thử nhiều tài khoản | Số đối tượng bị thử tăng | Nguồn đã được nhận diện đáng tin và các target |
| Password spraying | Số lần mỗi tài khoản ít nhưng trải rộng và có thể kéo dài | Cửa sổ đủ dài, số target, mẫu phân tán |
| Credential stuffing | Nhiều cặp credential bị thử, có thể lẫn thành công | Failure/success, nguồn, đối tượng và ngữ cảnh rủi ro |
| Lockout hàng loạt | Số tài khoản bị khóa tăng, ảnh hưởng người hợp lệ | Event/state lockout, policy và lịch sử thay đổi |

Không cần và không được thu thập mật khẩu để phát hiện các mẫu này. Những gì người gửi khai báo về username cũng chưa chắc là định danh đã xác minh; phân biệt tài khoản xác định được với principal do request tự khai.

### 3.2. Detector ở SIEM hoặc hệ thống phân tích sự kiện

Logic minh họa, không phải cú pháp công cụ hay thuật toán có sẵn trong Keycloak:

```text
Trong từng môi trường + cluster + realm:
  Nhóm theo tài khoản/tham chiếu principal:
    đếm login failures, số nguồn, lockout và success liên quan
  Nhóm theo nguồn đã chuẩn hóa:
    đếm failures, số target và số client bị chạm tới
  Nhìn toàn realm trong cửa sổ ngắn và dài:
    so baseline, mức phân tán và tỷ lệ failures/success
  Kết hợp thay đổi cấu hình, proxy/WAF và trạng thái dependency
```

Không đưa user ID, email hoặc IP làm nhãn Prometheus để có được detector này. Dùng nguồn sự kiện có quyền truy cập, retention và kiểm soát dữ liệu phù hợp.

Nếu có thiếu event hoặc ingest chậm, số đối tượng khác nhau có thể thấp hơn thực tế. Kết quả phải mang theo giới hạn dữ liệu đã biết.

### 3.3. Bảo vệ brute force và cảnh báo là hai cơ chế khác nhau

Keycloak có các chế độ khóa tạm thời/vĩnh viễn theo cấu hình brute force. Tài liệu cũng cảnh báo kẻ tấn công có thể cố tình làm tài khoản đã biết bị khóa để gây từ chối dịch vụ. Xem [Server Administration Guide: Brute force attacks](https://www.keycloak.org/docs/latest/server_admin/index.html#_brute_force_attacks).

Cảnh báo không tự chứng minh policy bảo vệ đã bật đúng. Policy khóa cũng không thay việc quan sát password spraying hoặc hoạt động phân tán ngoài điều kiện mà nó phát hiện.

Khi lockout tăng, cần phân biệt cơ chế đang chặn hành vi xấu với việc người dùng hợp lệ đang chịu tác động. Một tài khoản quản trị hoặc dịch vụ quan trọng bị khóa có thể cần mức ưu tiên khác tài khoản thử.

### 3.4. Runbook khi login failures tăng

1. Xác minh dữ liệu và phạm vi realm/client/thời gian.
2. Tách mã lỗi credential khỏi lỗi dependency hoặc cấu hình khác.
3. Kiểm tra mức tập trung theo target và nguồn, cùng thành công bất thường sau thất bại.
4. Kiểm tra lockout, thay đổi policy, deploy và trạng thái LDAP/IdP.
5. Nếu có căn cứ tấn công, áp dụng biện pháp đã được thiết kế như kiểm soát tốc độ hoặc xử lý tài khoản có rủi ro theo phạm vi phù hợp.
6. Đo ảnh hưởng tới người dùng hợp lệ và kiểm chứng sau hành động.

Không tự khóa toàn bộ IP từ một login failure. Một IP có thể là NAT/proxy dùng chung; nguồn còn phụ thuộc cấu hình proxy đáng tin. Không xóa mọi failure/lockout chỉ để biểu đồ giảm khi nguyên nhân chưa được xử lý.

## 4. Cảnh báo lỗi IdP: phân biệt từng bước broker

### 4.1. “Lỗi IdP” có nhiều lớp

Một broker flow có thể liên quan redirect tới IdP, người dùng xác thực ở đó, callback, xử lý response/code, lấy token/thông tin và liên kết tài khoản local. Keycloak có thể chỉ quan sát một phần của đường đó.

| Nhóm nguyên nhân | Dấu hiệu bổ sung |
|---|---|
| DNS/network/TLS | Lỗi kết nối/bắt tay, độ trễ endpoint, thay chứng thư hoặc egress |
| Registration/cấu hình | Client secret, redirect, issuer, metadata hoặc mapping vừa thay |
| Chính sách IdP | User từ chối, tài khoản bị chặn, MFA/consent ở nguồn |
| Giao thức/response | Callback hoặc nội dung response không hợp lệ |
| Liên kết local | First login, mapper hoặc account linking không hoàn tất |
| Sự cố diện rộng | Nhiều client/tenant bị ảnh hưởng, IdP hoặc đường mạng chung có vấn đề |

Một lỗi broker không tự chứng minh IdP đã ngừng hoạt động. Ngược lại, metadata endpoint trả lời không chứng minh toàn bộ login flow còn hoạt động.

### 4.2. Đo theo cùng một đơn vị

Nếu dùng event metrics, chọn từng bước như `identity_provider_login`, `identity_provider_response` hoặc `identity_provider_retrieve_token` đã xác minh được phát sinh ở flow/release đó.

Không cộng mọi event của nhiều bước rồi gọi là tổng số lần đăng nhập. Một lần login có thể tạo nhiều event, và một failure sớm có thể không đi đến bước sau.

Ví dụ tốc độ lỗi theo bước và IdP, giả định nhãn cần thiết đã bật:

```promql
sum by (environment, cluster, realm, idp, event, error) (
  rate(keycloak_user_events_total{
    job="keycloak",
    event=~"identity_provider_login|identity_provider_response|identity_provider_retrieve_token",
    error!=""
  }[5m])
)
```

`environment`, `cluster` và `job` là nhãn thu thập giả định. Không có nhãn `idp` hoặc event không được thu thì query không cung cấp được kết luận theo IdP; cần sửa nguồn hoặc dùng nguồn chi tiết khác.

### 4.3. Kết hợp tỷ lệ, latency và phép thử

Đặt lỗi theo bước cạnh số hoạt động tương ứng, thời gian phản hồi phụ thuộc và luồng thử hợp lệ qua IdP. Với một IdP ít được dùng, một probe phù hợp có thể phát hiện sớm hơn chờ đủ volume event.

Probe cần giới hạn tần suất, dùng danh tính thử được quản lý và không vô hiệu hóa MFA/policy để tiện kiểm tra. Probe chỉ kiểm tra kết nối có phạm vi hẹp hơn probe hoàn tất đăng nhập; phải đặt tên đúng.

Theo dõi cả traffic biến mất: nếu người dùng không quay lại callback vì IdP hoặc network lỗi, số event hoàn tất có thể giảm mà không tăng lỗi tại Keycloak theo cách rule đang chờ.

### 4.4. Runbook lỗi IdP

1. Xác định IdP, bước, realm/client và phạm vi tenant.
2. Đối chiếu sự kiện chi tiết với log kết nối/giao thức đã giảm dữ liệu nhạy cảm.
3. Kiểm tra deploy, secret rotation, redirect, issuer/trust và mapping vừa đổi.
4. Kiểm tra trạng thái dịch vụ nguồn, DNS/TLS/egress và phép thử từ đúng vùng mạng.
5. Chọn xử lý tại nơi có nguyên nhân; phối hợp với chủ sở hữu IdP/client khi cần.
6. Kiểm chứng login hợp lệ, liên kết tài khoản và các trường hợp phải bị từ chối.

Không tắt kiểm tra issuer/chữ ký/TLS để làm cảnh báo hết lỗi. Một đường đăng nhập dự phòng chỉ được dùng nếu đã thiết kế và kiểm chứng với yêu cầu danh tính/phân quyền tương ứng.

## 5. Cảnh báo gia tăng lỗi refresh token

### 5.1. Refresh error không bằng server unavailable

Refresh token có thể hết hạn, bị thu hồi, không khớp client hoặc bị sử dụng không phù hợp policy. Mã OAuth `invalid_grant` bao phủ nhiều lý do, không chỉ hết hạn. Xem [RFC 6749: Error Response](https://datatracker.ietf.org/doc/html/rfc6749#section-5.2).

Nhãn lỗi ở event Keycloak và lỗi OAuth trả cho client là hai biểu diễn cần đối chiếu. Không giả định có ánh xạ một-một hoặc parse một đoạn mô tả tự do như hợp đồng ổn định cho mọi release.

Các nhóm nguyên nhân cần xét:

| Nhóm | Ví dụ cần kiểm tra |
|---|---|
| Vòng đời hợp lệ | Session idle/max, logout, grant/session đã bị thu hồi theo policy |
| Client authentication | Secret hoặc phương thức xác thực client không còn đúng |
| Quản lý token ở client | Không lưu giá trị mới, dùng nhầm realm/client, dữ liệu cũ từ storage |
| Đồng thời/rotation | Nhiều request refresh cạnh tranh, retry token cũ sau lần đã thành công |
| Hạ tầng/trạng thái | Database, cluster, clock hoặc network theo bằng chứng cụ thể |
| An ninh | Refresh token bị lộ hoặc hành vi replay đáng ngờ |

Không kết luận token bị đánh cắp chỉ từ một đợt invalid grant. Cũng không bỏ qua khả năng an ninh chỉ vì lỗi có thể do client.

### 5.2. Đặt mẫu số là refresh attempts

Điều kiện chính có thể dựa trên:

```text
Refresh failure ratio
= Số refresh event có error trong cửa sổ
  / Tổng refresh event trong cùng cửa sổ và phạm vi
```

Đặt cạnh số lỗi tuyệt đối, tổng attempts, client và realm. HTTP token endpoint RPS là mẫu số khác vì bao gồm các grant khác.

Với client ít hoạt động, cần ngưỡng riêng hoặc một nhánh phát hiện theo người dùng bị ảnh hưởng từ events. Không hạ ngưỡng toàn hệ thống chỉ để bắt một client hiếm rồi khiến mọi client lớn tạo nhiễu.

### 5.3. Rotation cần client xử lý đúng

Khi policy Keycloak áp dụng rotation, client cần dùng refresh token mới theo phản hồi/thỏa thuận của cơ chế đó. Cấu hình và ngoại lệ phải được xác minh theo release/client policy; xem [Server Administration Guide: Refresh token grant](https://www.keycloak.org/docs/latest/server_admin/index.html#_refresh_token_grant).

Cần kiểm tra ở client:

- Có lưu/trao đổi token mới nhất một cách nhất quán không?
- Có nhiều tab, worker hoặc request cùng refresh một trạng thái không?
- Khi timeout, client có biết request trước đã được server xử lý hay chưa?
- Có retry vô hạn một token đã bị từ chối không?
- Có phân biệt lỗi transport tạm thời với lỗi xác thực/grant cần kết thúc luồng không?

Không ghi token thật vào log để so sánh. Dùng tham chiếu/correlation được thiết kế an toàn và chỉ giữ dữ liệu cần thiết trong phạm vi được cấp quyền.

### 5.4. Replay cần điều tra theo chính sách thật

RFC 9700 mô tả bảo vệ refresh token, trong đó có rotation hoặc ràng buộc bên gửi để phát hiện/chống replay theo điều kiện áp dụng. Cơ chế phát hiện không tự xác định được bên nào trong hai bên trình token là người hợp lệ; xem [RFC 9700: Refresh Token Protection](https://www.rfc-editor.org/rfc/rfc9700#section-4.14).

Trong Keycloak, cần đọc cấu hình reuse/rotation và hành vi release cụ thể trước khi diễn giải một chuỗi lỗi. Đối chiếu client version, thời gian, vị trí/kết nối có độ tin cậy phù hợp và các thay đổi grant/session.

Nếu đủ bằng chứng xâm phạm, xử lý grant/session/credential liên quan theo runbook ứng cứu. Không tắt rotation hay kéo dài timeout toàn realm chỉ để che lỗi và làm tỷ lệ giảm.

## 6. Ví dụ rule Prometheus cho refresh failures

### 6.1. Giả định bắt buộc của ví dụ

- Metric và nhãn `event`/`error` đã được xác minh từ endpoint thật.
- Nhãn `client_id` đã bật; nhãn `environment`/`cluster` được collector gán nhất quán.
- Mọi instance được thu và dữ liệu trùng giữa collector được xử lý phù hợp.
- Event `refresh_token` nằm trong tập được đo.
- Có kiểm tra sức khỏe thu thập riêng; mất metric không được xem là hết lỗi.

Các ngưỡng 20%, 20 failures, 100 attempts và ba phút dưới đây chỉ là dữ liệu minh họa, không phải cấu hình sản xuất dùng chung.

```yaml
groups:
  - name: keycloak-refresh-example
    rules:
      - record: kc:refresh_attempts:increase5m
        expr: |
          sum by (environment, cluster, realm, client_id) (
            increase(keycloak_user_events_total{
              job="keycloak", event="refresh_token"
            }[5m])
          )

      - record: kc:refresh_failures:increase5m
        expr: |
          sum by (environment, cluster, realm, client_id) (
            increase(keycloak_user_events_total{
              job="keycloak", event="refresh_token", error!=""
            }[5m])
          )

      - alert: KeycloakRefreshFailuresHigh
        expr: |
          (
            kc:refresh_failures:increase5m
            / kc:refresh_attempts:increase5m > 0.20
          )
          and on (environment, cluster, realm, client_id)
            (kc:refresh_failures:increase5m >= 20)
          and on (environment, cluster, realm, client_id)
            (kc:refresh_attempts:increase5m >= 100)
        for: 3m
        labels:
          severity: warning
          team: identity
        annotations:
          summary: "Refresh failures cao ở một client/realm"
          description: >-
            Kiểm tra error breakdown, session policy, client deploy,
            rotation/concurrency và sức khỏe phụ thuộc trước khi phản ứng.
```

Rule dùng mức tăng của từng counter trước khi cộng theo phạm vi, tránh cộng counter thô rồi xử lý reset như một chuỗi duy nhất. `increase()` là ước lượng theo mẫu thu thập trong cửa sổ, không phải bản audit đếm chính xác từng request.

### 6.2. Giới hạn cần giữ trong hồ sơ rule

Nếu không có series failures vì chưa phát sinh lỗi, điều kiện có thể không tạo alert. Nhưng nếu series thiếu vì pipeline hoặc cấu hình sai, kết quả cũng có thể im lặng; cần cảnh báo chất lượng dữ liệu độc lập.

Nếu bỏ nhãn client, rule chỉ còn phạm vi realm và có thể che một client nhỏ lỗi hoàn toàn. Nếu gộp nhiều cluster/môi trường do thiếu nhãn, ngưỡng và routing cũng mất ý nghĩa.

Rule chưa bao phủ mọi tình huống: một client tạo rất ít attempts nhưng toàn bộ thất bại có thể không đạt ngưỡng. Một đợt lỗi cực ngắn cũng có thể không tồn tại đủ `for`. Những giới hạn này phải là lựa chọn có chủ ý.

## 7. Các detector bổ sung cho ba nhóm

### 7.1. Không ép mọi bài toán vào cùng một rule

| Detector | Điều kiện có thể kết hợp | Đường điều tra |
|---|---|---|
| Login failures tăng | Khối lượng/tỷ lệ theo realm/client và baseline | Events theo target/nguồn, lockout, dependency |
| Mẫu brute force/spraying | Số target/nguồn, tốc độ và cửa sổ dài/ngắn | SIEM, proxy/WAF, credential/account risk |
| Lockout bất thường | Số/loại tài khoản bị khóa và policy | Trạng thái bảo vệ, ảnh hưởng người hợp lệ |
| IdP lỗi | Lỗi theo bước/IdP và attempt cùng bước | Broker events, kết nối, cấu hình/trust |
| Luồng IdP không hoàn tất | Probe/traffic hoàn tất giảm và dữ liệu đầy đủ | Browser/network/IdP callback |
| Refresh failures | Tỷ lệ/khối lượng theo realm/client/error | Session/grant, client storage/concurrency, replay |
| Thu thập hỏng | Target thiếu, ingest chậm, parser lỗi | Collector, nhãn, allowlist, retention |

Một detector tổng hợp không thay detector chi tiết. Chọn tập phù hợp phạm vi hệ thống, rồi kiểm chứng những tình huống mà mỗi detector được giao phát hiện.

### 7.2. Cảnh báo phụ thuộc và cảnh báo an ninh cần liên kết

Nếu IdP lỗi diện rộng làm login failures tăng, nên có grouping để người trực nhìn thấy một sự cố với các triệu chứng liên quan. Nhưng không tự đóng mọi cảnh báo an ninh chỉ vì có incident khả dụng cùng thời điểm.

Nếu brute force làm hệ thống chậm, lỗi khả dụng cũng không được bỏ qua như “chỉ là security”. Cần xem mức ảnh hưởng dịch vụ và hành vi tấn công song song.

## 8. Routing, dữ liệu nhạy cảm và quản trị cảnh báo

### 8.1. Gửi đủ ngữ cảnh

Thông báo nên chứa realm/client/IdP ở mức được phép, thời điểm, giá trị ngưỡng, phạm vi traffic và đường tới dashboard/runbook có quyền truy cập.

Không đưa username, email, IP đầy đủ, token hoặc representation nhạy cảm vào kênh thông báo rộng. Những dữ liệu chi tiết nên nằm trong nguồn điều tra có kiểm soát, với tham chiếu để người được quyền truy cập.

Không đưa user/session làm label cảnh báo để có thông báo riêng cho từng người trong Prometheus. Điều đó vừa gây cardinality cao vừa làm dữ liệu cá nhân lan sang hệ thống nhận cảnh báo.

### 8.2. Grouping và dedup

Đặt khóa nhóm theo loại sự cố và môi trường/cluster/realm/client/IdP phù hợp. Một IdP chung hỏng không nên tạo hàng nghìn thông báo không liên kết; một client riêng lỗi cũng không nên bị giấu trong nhóm quá rộng.

Với pipeline nhiều node/collector, xác minh dedup. Hai thông báo giống nhau có thể do thu trùng, không phải hai sự cố độc lập.

### 8.3. Silence có phạm vi và thời hạn

Khi bảo trì hoặc diễn tập, silence chỉ các đối tượng liên quan trong thời gian phù hợp. Giữ bằng chứng về lý do/chủ sở hữu và không làm mất dữ liệu gốc.

Nếu rule ồn vì thiếu baseline, sửa logic hoặc nguồn dữ liệu. Không để một silence toàn bộ cảnh báo danh tính tồn tại vô thời hạn.

## 9. Runbook chung khi cảnh báo firing

```mermaid
flowchart TD
    A[Cảnh báo firing] --> B[Xác minh dữ liệu và phạm vi]
    B --> C[Phân loại login, IdP hoặc refresh]
    C --> D[Đối chiếu events, cấu hình và dependency]
    D --> E[Đánh giá ảnh hưởng và bằng chứng an ninh]
    E --> F[Chọn hành động đúng phạm vi]
    F --> G[Kiểm chứng luồng hợp lệ và kiểm soát truy cập]
    G --> H[Theo dõi phục hồi và cập nhật detector]
```

### 9.1. Thứ tự kiểm tra

1. Xác minh collector, thời gian, nhãn và tập event.
2. Xác định ảnh hưởng theo realm/client/tenant, tránh gộp tất cả thành lỗi toàn nền tảng.
3. Đọc error breakdown và đối chiếu thay đổi gần đây qua admin events/revision triển khai.
4. Kiểm tra phụ thuộc và hoạt động hợp lệ đại diện.
5. Phân loại mức tin cậy của giả thuyết an ninh, giữ bằng chứng cần thiết.
6. Chọn biện pháp theo runbook với phạm vi và thời hạn rõ.
7. Kiểm chứng lại thành công lẫn các yêu cầu phải bị từ chối.

### 9.2. Điều kiện đóng

Không chỉ đợi alert tự hết firing. Cần xác nhận nguồn dữ liệu còn hoạt động, traffic đại diện đã phục hồi, retry storm đã dừng và không có thay đổi quyền/bảo vệ bị nới ngoài ý định.

Với nghi ngờ replay hoặc chiếm tài khoản, việc lỗi giảm không tự chứng minh đã loại bỏ truy cập của bên xấu. Cần hoàn thành các bước ứng cứu và xác minh tại những nơi thực sự chấp nhận token/quyền.

## 10. Ba tình huống phân tích

### 10.1. Failures tăng từ một IP của công ty

SIEM thấy login failures từ một IP tăng và nhiều tài khoản bị chạm tới. Chưa thể kết luận đây là một máy tấn công: IP có thể là NAT doanh nghiệp, một ứng dụng cấu hình sai hoặc nguồn tự động xấu.

Kiểm tra độ tin cậy của IP, client/target distribution, mã lỗi và lockout. Dùng biện pháp kiểm soát có phạm vi sau khi có căn cứ, đồng thời quan sát người dùng hợp lệ. Không khóa toàn bộ đường công ty chỉ vì vượt ngưỡng đếm tổng.

### 10.2. IdP lỗi sau xoay secret

Lỗi xuất hiện ở bước lấy token của một IdP sau thời điểm thay secret; network và TLS vẫn bình thường. Đây là giả thuyết cấu hình mạnh, nhưng vẫn cần đối chiếu registration hiện hành và log phản hồi đã giảm dữ liệu nhạy cảm.

Sửa giá trị/tham chiếu phù hợp tại đúng nơi sở hữu, kiểm chứng broker flow và các client bị ảnh hưởng. Không phục hồi secret đã bị thu hồi chỉ vì nó còn trong backup.

### 10.3. Refresh errors tăng sau deploy frontend

Chỉ một client tăng lỗi, tập trung ngay sau deploy; login mới vẫn thành công. Kiểm tra client có lưu token mới, có nhiều luồng refresh đồng thời hoặc dùng storage cũ không.

Nếu xác nhận lỗi concurrency, sửa việc điều phối refresh và xử lý kết quả theo policy, kiểm chứng cả timeout và multi-tab. Nếu bằng chứng không phù hợp với lỗi client hoặc có dấu hiệu replay, mở hướng điều tra an ninh thay vì tắt rotation để job chạy tiếp.

## 11. Bài thực hành và kiểm chứng detector

Thực hiện trong môi trường thử với danh tính, client và IdP thử được chuẩn bị. Không tạo dò mật khẩu hàng loạt hay gửi traffic gây khóa tài khoản thật.

| Tình huống có kiểm soát | Điều cần xác nhận |
|---|---|
| Một vài login failures bình thường | Không tạo mức báo động quá mức đã định |
| Burst failures vào tài khoản thử | Detector phát hiện đúng phạm vi, có bằng chứng |
| Mẫu trải nhiều tài khoản thử | Detector phân tán có khả năng nhìn thấy |
| IdP thử lỗi kết nối hoặc cấu hình | Chỉ rõ bước/IdP và không nhầm thành brute force |
| Refresh token thử hết hạn/không hợp lệ | Phân loại được lỗi hợp lệ theo vòng đời |
| Client thử refresh đồng thời dưới policy rotation | Có dữ liệu để điều tra và phản ứng phù hợp |
| Restart một node | Counter reset không làm tăng lỗi giả |
| Tắt đường thu thập thử | Có tín hiệu thiếu dữ liệu, không đóng incident nhầm |
| Khôi phục điều kiện bình thường | Alert, routing và runbook xác nhận phục hồi đúng |

Ghi thời gian phát hiện, thời gian firing, số thông báo, dữ liệu hỗ trợ và các trường hợp bỏ sót. Hiệu chỉnh ngưỡng từ kết quả thay vì chỉ chạy một tình huống vượt ngưỡng rồi kết luận mọi detector đã tốt.

Kết quả cần bàn giao là bộ điều kiện cảnh báo, nguồn dữ liệu, giới hạn phát hiện và runbook cho từng nhóm. Khi bằng chứng và hành động được nối rõ, cảnh báo giúp bảo vệ nền tảng danh tính mà vẫn giữ khả năng phân biệt lỗi vận hành, hành vi bị từ chối đúng và nguy cơ an ninh cần ứng cứu.