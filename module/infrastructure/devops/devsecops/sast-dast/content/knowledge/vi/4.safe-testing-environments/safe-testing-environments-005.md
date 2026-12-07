# Giới hạn quyền, thời hạn và cách cấp phát thông tin xác thực cho scanner

Scanner bảo mật thường cần quyền truy cập để phân tích mã, tải dependency, đăng nhập ứng dụng hoặc gửi yêu cầu kiểm thử. **Cấp credential quá rộng hoặc để chúng tồn tại quá lâu** có thể biến một công cụ kiểm tra bảo mật thành điểm rò rỉ quyền truy cập. Ngược lại, **cấp quá ít quyền hoặc phiên hết hạn mà không phát hiện** có thể khiến báo cáo quét trông có vẻ thành công dù phần quan trọng của hệ thống chưa được kiểm thử.

Trong phần **Môi trường an toàn** của module DevSecOps SAST/DAST, bài này trình bày cách xác định **ai/điều gì được cấp quyền, được làm gì, trong bao lâu, trên tài nguyên nào và thu hồi ra sao**. Các ví dụ áp dụng cho Semgrep, CodeQL, OWASP ZAP và các scanner tích hợp trong CI/CD.

Sau bài học, bạn có thể:

- Phân biệt **quyền truy cập của scanner vào hạ tầng** với **quyền của tài khoản mà scanner dùng để đăng nhập ứng dụng**.
- Thiết kế tài khoản và token có **quyền tối thiểu**, phạm vi rõ ràng và thời hạn hữu hạn.
- Cấp credential qua secret manager/CI theo cách hạn chế rò rỉ trong mã, lệnh, log và artifact.
- Cấu hình bài quét xác thực với nhiều vai trò mà không mở rộng quyền ngoài nhu cầu.
- Xác minh phiên quét còn hợp lệ, xử lý lỗi xác thực, xoay vòng và thu hồi credential sau khi quét.
- Đưa các điều kiện an toàn và báo cáo độ bao phủ vào pipeline CI/CD.

## 1. Vì sao scanner cũng phải tuân thủ nguyên tắc quyền tối thiểu?

Một scanner được cấp quyền có thể:

- Đọc repository chứa code nội bộ, cấu hình, tệp sinh ra hoặc nội dung có dữ liệu nhạy cảm.
- Đọc metadata dependency và đôi khi cần token để tải package từ registry riêng.
- Đăng nhập vào môi trường staging để kiểm thử API, giao diện, phân quyền và luồng nghiệp vụ.
- Gửi request có tác dụng phụ: tạo bản ghi, thay đổi trạng thái, gửi email hoặc kích hoạt tác vụ nền khi thực hiện DAST chủ động.
- Ghi báo cáo chứa URL, path, request, response, đôi khi cả thông tin phiên nếu không cấu hình lọc thích hợp.
- Tương tác với một hệ thống CI có sẵn quyền đọc secret, xuất artifact hoặc kết nối mạng.

Vì thế, mô hình “đây là công cụ bảo mật nên có thể dùng tài khoản admin” là sai. Quyền phải được thiết kế theo **mục tiêu kiểm thử**, **phương thức quét** và **môi trường**.

**Nguyên tắc cốt lõi:** credential chỉ cần tồn tại trong phạm vi, thời gian và tiến trình đủ để hoàn thành lượt quét đã được cho phép. Quyền cao hơn phải thuộc kịch bản riêng, dùng môi trường và dữ liệu cô lập, có dấu vết kiểm thử và cơ chế thu hồi.

### 1.1. Cần phân biệt bốn loại danh tính

| Loại danh tính | Dùng để làm gì? | Ví dụ | Lỗi thường gặp |
| --- | --- | --- | --- |
| **CI/job identity** | Checkout code, tải artifact, xuất báo cáo | Token của hệ thống CI, workload identity | Dùng token có quyền ghi repository hoặc quản trị cloud dù job chỉ cần đọc |
| **Scanner service identity** | Truy cập dịch vụ điều khiển/quản lý công cụ, gửi kết quả lên nền tảng scanner | Token tích hợp Semgrep hoặc dịch vụ phân tích | Đưa token vào source, log hoặc tất cả job |
| **Target application identity** | Đăng nhập **ứng dụng đang kiểm thử**, quan sát chức năng theo vai trò | Tài khoản buyer A, buyer B, admin test cho ZAP | Dùng tài khoản thật của nhân viên hoặc một tài khoản super-admin chung |
| **Dependency/registry identity** | Tải gói hoặc truy cập registry private khi build/quét SCA | Token đọc package registry | Dùng quyền publish/delete package cho công việc chỉ cần tải |

Một token điều khiển **ZAP API** không phải là credential dùng để đăng nhập **ứng dụng mục tiêu**. Tương tự, quyền đọc source của job CodeQL không trao quyền truy cập phiên người dùng trong ứng dụng.

## 2. Thiết kế quyền theo tài nguyên, hành động và vai trò

Hãy mô tả quyền dưới dạng ba thành phần:

**Quyền = tài nguyên được phép + hành động được phép + điều kiện sử dụng.**

Ví dụ đối với một ứng dụng bán hàng:

| Nhiệm vụ quét | Tài nguyên | Quyền tối thiểu hợp lý | Quyền cần tránh |
| --- | --- | --- | --- |
| SAST trên pull request | Repo/commit được chỉ định | Đọc code và ghi báo cáo vào artifact được cấp phép | Admin repository; đọc secret production |
| CodeQL trong CI | Source, query pack, kho kết quả | Đọc source; quyền upload SARIF phù hợp nền tảng nếu dùng | Quyền quản lý organization/cloud không cần thiết |
| Tải package private | Registry/gói cần phân tích | Token **read-only** giới hạn package/namespace | Publish/delete package, quản lý toàn bộ registry |
| DAST kiểm tra trang công khai | Host staging cho phép | Không cần tài khoản ứng dụng | Cấp admin chỉ để chạy crawl |
| DAST xác thực vai trò buyer | Tài khoản test trong tenant A/B | Quyền đúng của buyer trong dữ liệu kiểm thử | Đọc đơn production hoặc truy cập tenant thật |
| Kiểm thử quyền quản trị | Tài khoản admin **chỉ trên staging cô lập** | Quyền admin test phù hợp kịch bản đã phê duyệt | Admin production hoặc tài khoản vận hành thật |
| Xuất kết quả | Kho artifact/báo cáo của run | Ghi vào thư mục/job cụ thể; người xem hạn chế | Xuất mọi request/response chứa credential ra kho công khai |

**Quyền tối thiểu không đồng nghĩa một vai trò duy nhất.** Để kiểm tra lỗi BOLA/IDOR, cần nhiều danh tính khác quyền và dữ liệu thuộc các chủ sở hữu khác nhau. Mục tiêu là cấp đúng quyền **cho từng kịch bản**, tránh việc một tài khoản admin trông thấy mọi dữ liệu khiến lỗi phân quyền giữa người dùng thông thường không bộc lộ.

### 2.1. Ví dụ ma trận tài khoản cho DAST

Giả sử staging có hai tenant giả lập và những đơn hàng thử nghiệm:

| Danh tính | Phạm vi dữ liệu | Các thao tác mong đợi | Kiểm thử tiêu biểu |
| --- | --- | --- | --- |
| Anonymous | Nội dung công khai | Xem catalog | Thử gọi API đơn hàng phải bị từ chối |
| `buyer-a@test.invalid` | Đơn của buyer A trong tenant A | Xem/tạo đơn của chính mình | A đọc đơn A thành công; A đọc đơn B bị chặn |
| `buyer-b@test.invalid` | Đơn của buyer B trong tenant B | Xem/tạo đơn của chính mình | B đọc đơn B thành công; B đọc đơn A bị chặn |
| `admin-staging@test.invalid` | Dữ liệu kiểm thử theo vai trò quản trị | Chức năng admin đã đưa vào phạm vi | Admin đúng quyền; buyer không gọi được API admin |
| Account dành riêng cho kiểm thử read-only | Bản ghi mẫu | Chỉ đọc những route yêu cầu đọc | Quét thụ động/xem trạng thái, không dùng cho luồng ghi |

Các địa chỉ `test.invalid` là danh tính ví dụ; không phải email thật. Trong bài test đăng nhập, mỗi tài khoản nên có **mật khẩu/token riêng** và chủ sở hữu quản lý rõ ràng. Không dùng chung một token giữa buyer và admin.

**Lưu ý:** Gán tài khoản ở mức role “read-only” chưa đủ để bảo đảm an toàn khi chạy quét. Một endpoint GET có thể bị triển khai sai và gây thay đổi trạng thái; scanner có thể gọi route chứa side effect, hoặc POST trong phạm vi được phép. Cần kết hợp **quyền ứng dụng, danh sách route/method, dữ liệu cô lập và giới hạn quét**.

## 3. Giới hạn phạm vi của scanner theo chiều ngang và chiều dọc

Giới hạn quyền hiệu quả phải đi kèm giới hạn **đích quét**.

### 3.1. Giới hạn theo không gian

- **Host:** chỉ dùng URL, domain, subdomain được cho phép, ví dụ `https://staging.example.test`; tránh tự động theo redirect sang miền ngoài phạm vi.
- **Đường dẫn và phương thức:** khai báo endpoint/operation được kiểm, loại trừ chức năng thanh toán thật, gửi email thật hoặc xóa dữ liệu nếu không có kịch bản an toàn riêng.
- **Dữ liệu:** dùng tenant giả lập, database staging, số điện thoại/email không định tuyến tới người dùng thật, phương thức thanh toán sandbox.
- **Mạng:** runner/scanner chỉ kết nối host cần thiết; hạn chế egress và chặn đường tới hạ tầng production nếu không nằm trong phạm vi.
- **Mã nguồn:** SAST chỉ cần đọc source và đầu vào phân tích; không tự cấp quyền vào cơ sở dữ liệu của ứng dụng.

### 3.2. Giới hạn theo chiều sâu

- **Mức xác thực:** anonymous, user, admin test được chạy trong context tách biệt.
- **Quyền nghiệp vụ:** tài khoản test chỉ thấy dữ liệu test cần cho kịch bản.
- **Loại kiểm thử:** passive/baseline có thể được dùng trước; active scan cần phạm vi, tốc độ, điều kiện và tác động dự kiến rõ ràng.
- **Cường độ:** giới hạn đồng thời, thời gian quét, số request và cơ chế dừng khi tỷ lệ lỗi hoặc độ trễ vượt ngưỡng nội bộ.
- **Tác dụng phụ:** có seed data, cách reset và người chịu trách nhiệm xử lý kết quả.

```mermaid
flowchart LR
    P["Quyền thực hiện scan"] --> S["Scope đích / route / method"]
    S --> I["Danh tính & vai trò test"]
    I --> T["Thời hạn và giới hạn tải"]
    T --> D["Dữ liệu cô lập, kiểm soát tác dụng phụ"]
    D --> R["Báo cáo có lọc, thu hồi sau scan"]
```

Khi một trong các lớp không được kiểm soát, rủi ro có thể tăng dù các lớp còn lại đã được thiết lập.

## 4. Thiết kế thời hạn: cấp trước, sử dụng, hết hạn và thu hồi

Một credential tốt cần có **vòng đời cụ thể**, thay vì “tạo một lần và dùng mãi”.

```mermaid
stateDiagram-v2
    [*] --> Requested: Job cần quét
    Requested --> Approved: Scope, role, thời gian hợp lệ
    Approved --> Issued: Cấp credential
    Issued --> Active: Job bắt đầu
    Active --> Renewed: Gia hạn có kiểm soát khi cần
    Renewed --> Active
    Active --> Revoked: Kết thúc / hủy / sự cố
    Active --> Expired: Quá hạn
    Revoked --> [*]
    Expired --> [*]
```

### 4.1. Bốn mốc thời gian phải thống nhất

1. **Thời gian được phép chạy:** khoảng thời gian được phê duyệt cho lượt quét; đặc biệt quan trọng với active scan.
2. **Thời gian tối đa của job:** giới hạn thực thi trong CI. Job phải tự dừng khi hết thời hạn được phép.
3. **TTL của token/session:** thời điểm credential hết hiệu lực. Token phải đủ để thực hiện kịch bản, có biên độ dự phòng hợp lý; không mặc định kéo dài hàng tháng.
4. **Thời gian tồn tại của tài khoản và dữ liệu test:** tài khoản được disable/xóa hoặc thu hồi quyền khi kết thúc; dữ liệu kiểm thử được dọn theo quy trình đã định.

Ví dụ minh họa một lượt DAST staging đã được cấp phép:

| Mốc | Giá trị minh họa | Ý nghĩa |
| --- | --- | --- |
| Khoảng kiểm thử | 09:00–10:00 | Quét chỉ được thực hiện trong khoảng này |
| Job timeout | 45 phút | Job không chạy vượt thời lượng quy định |
| Access token | 20 phút | Token ngắn hạn; có quy trình lấy lại phiên nếu quét kéo dài |
| Token renewal | Mỗi lần thật sự cần, qua cơ chế đã phê duyệt | Không viết refresh token ra log hoặc artifact |
| Cleanup | Sau job hoặc khi bị hủy, kể cả thất bại | Thu hồi credential, xóa dữ liệu/phiên test theo khả năng hệ thống |

Các con số chỉ là **ví dụ thiết kế**, không phải chuẩn TTL bắt buộc cho mọi scanner. Nếu một công cụ không hỗ trợ làm mới phiên, có thể cấp phiên với thời hạn phù hợp **trong cửa sổ được phê duyệt**, hoặc chia công việc thành những lượt nhỏ có credential riêng.

### 4.2. TTL và thu hồi là hai cơ chế khác nhau

- **TTL (time to live):** token tự hết hạn sau khoảng đã định; giới hạn thiệt hại nếu bị lộ.
- **Revocation:** vô hiệu hóa trước khi TTL kết thúc, ví dụ hủy session máy chủ, thu hồi API key hoặc disable tài khoản.
- **Rotation:** thay secret cũ bằng secret mới có kiểm soát và chấm dứt việc dùng secret cũ.

Một JWT tự chứa có thể tiếp tục hợp lệ tới khi hết `exp` nếu hệ thống **không có cơ chế từ chối token đã cấp**. Khi thiết kế cần xem khả năng revoke thực tế (danh sách chặn, phiên server-side, token TTL ngắn hoặc chiến lược khác). Không mặc định logout giao diện sẽ làm mọi token đã phát mất hiệu lực tức thì.

### 4.3. Khi nào cần gia hạn?

Trước mỗi giai đoạn cần xác thực, scanner hoặc wrapper có thể kiểm tra:

- Session còn hợp lệ và đang thuộc **đúng tài khoản/role** không?
- Có đủ thời gian để hoàn thành bước tiếp theo không?
- Job vẫn nằm trong **cửa sổ quét đã phê duyệt** không?
- Nguồn cấp token có thể gia hạn mà không mở rộng quyền không?

Nếu không gia hạn được, scanner nên **dừng phần cần xác thực và đánh dấu phạm vi chưa được kiểm**, thay vì tự coi mọi response `401`/`403` là bằng chứng bảo mật thành công.

## 5. Cấp credential cho scanner: nguyên tắc và các lựa chọn

### 5.1. Ưu tiên credential gắn với workload, ngắn hạn

Thứ tự lựa chọn thường hợp lý, nếu hệ thống hỗ trợ:

1. **Workload identity / OIDC federation:** job CI chứng minh danh tính với nhà cung cấp và nhận token ngắn hạn có ràng buộc repository/job/environment; tránh lưu khóa cloud dài hạn. Cơ chế này phù hợp với truy cập cloud, artifact hoặc secret manager khi có hỗ trợ.
2. **Credential động qua secret manager:** phát hành token/mật khẩu có TTL và scope theo job; thu hồi qua lease khi xong.
3. **Tài khoản test chuyên dụng có secret được quản lý:** dùng khi ứng dụng mục tiêu chưa hỗ trợ workload identity hoặc token động; hạn chế quyền, xoay vòng và không dùng với người thật.
4. **Token tĩnh được bảo quản trong CI secret store:** chỉ khi chưa có lựa chọn tốt hơn, cần đặt giới hạn quyền và cơ chế xoay vòng/thu hồi.

**Phân biệt:** OIDC của CI có thể giúp job truy cập secret manager mà không cần khóa cloud dài hạn. Nó **không tự thay thế** thông tin đăng nhập ứng dụng đang quét. Với DAST, job vẫn có thể cần lấy một **tài khoản hoặc session test của chính ứng dụng** từ hệ thống cấp phát tương ứng.

### 5.2. Chuỗi cấp phát khuyến nghị

```mermaid
sequenceDiagram
    autonumber
    participant C as CI job
    participant I as Identity provider
    participant V as Secret manager
    participant S as Scanner
    participant A as Ứng dụng staging
    C->>I: Chứng minh workload identity
    I-->>C: Token ngắn hạn, phạm vi phù hợp
    C->>V: Xin credential test với quyền đã định
    V-->>C: Secret/token có TTL
    C->>S: Inject credential trong runtime cô lập
    S->>A: Đăng nhập, kiểm tra phiên, chạy trong scope
    A-->>S: Kết quả kiểm thử
    S-->>C: Báo cáo đã lọc thông tin nhạy cảm
    C->>V: Thu hồi lease/token nếu hỗ trợ
    C->>C: Xóa dữ liệu tạm, đóng phiên, kết thúc job
```

Trong thực tế, một số ứng dụng cần gọi endpoint đăng nhập để đổi username/password test thành cookie phiên; một số dùng bearer access token; một số scanner đăng nhập qua browser và duy trì session. Phải chọn cơ chế phù hợp **với ứng dụng** và **khả năng quản lý session của scanner**, không tự đưa token vào mọi request mà không kiểm tra đúng đối tượng.

### 5.3. Không đặt credential ở đâu?

| Nơi rủi ro | Vì sao nguy hiểm | Cách tốt hơn |
| --- | --- | --- |
| Source code, tệp cấu hình commit vào Git | Có thể tồn tại trong lịch sử, fork và bản sao | Secret manager, CI secret store, cơ chế lấy token động |
| Tham số URL hoặc query string | URL thường xuất hiện trong log, history, referrer | Header/cookie theo thiết kế ứng dụng, qua HTTPS |
| Lệnh shell có token làm đối số | Có thể lộ qua log CI, process list hoặc shell history | Truyền qua kênh secret/env hoặc tệp tạm được bảo vệ theo tài liệu công cụ |
| Bật `set -x` / log debug toàn bộ | Ghi lộ token khi shell in lệnh hoặc công cụ dump request | Tắt trace khi xử lý secret; lọc log trước khi lưu |
| Artifact chứa tệp auth/session | Có thể tải lại bởi nhiều người hoặc lưu lâu | Loại trừ, redaction, mã hóa và kiểm soát truy cập phù hợp |
| Environment variable được xuất cho mọi bước/job | Tăng số tiến trình có thể đọc secret | Cấp chỉ trong step cần dùng, runner cô lập, dọn sau lượt quét |
| Ticket, chat, ảnh chụp Network | Dễ lan truyền bí mật ngoài hệ thống quản lý | Ghi ID/loại token đã che; link tới bằng chứng đã làm sạch |

Environment variable **không phải kho bí mật tuyệt đối**: tiến trình và công cụ có quyền trong cùng môi trường thực thi có thể đọc được. Nó là một phương tiện chuyển secret trong phạm vi runtime đã giới hạn; cần kết hợp runner cô lập, phân quyền CI, masking và không in giá trị ra log.

## 6. Phân biệt cách cấp quyền cho SAST và DAST

### 6.1. SAST: chủ yếu cần quyền trên source và kết quả

Semgrep hoặc CodeQL phân tích source; **không cần tài khoản đăng nhập ứng dụng production** chỉ để quét mã.

| Công việc SAST | Cần cấp | Không nên cấp mặc định |
| --- | --- | --- |
| Đọc mã của pull request | Quyền đọc repository/checkout | Push, merge, quản trị repo |
| Phân tích mã cục bộ | File system đọc source, quyền ghi thư mục báo cáo tạm | Credential truy cập DB/cloud production |
| Tải query/rule pack riêng | Token đọc nội dung nội bộ được chỉ định nếu cần | Token có quyền ghi/xóa rộng |
| Upload báo cáo SARIF | Quyền upload báo cáo theo nền tảng CI | Toàn bộ quyền quản trị security settings |
| Chạy trong container | File/path mount tối thiểu, không cấp host privileged | Docker socket hoặc host mount rộng nếu không cần |

Ví dụ Semgrep chạy trên mã đã checkout:

```bash
semgrep scan --config auto --json --output semgrep-report.json .
```

Lệnh trên **không cần** truyền mật khẩu ứng dụng mục tiêu. Khi dùng nền tảng quản lý kết quả/đồng bộ riêng, chỉ cấp token tích hợp khi tác vụ thực sự cần nó, ở đúng step, với scope và TTL phù hợp.

CodeQL phân tích code bằng database và query; nếu workflow cần upload kết quả, quyền upload có thể khác quyền đọc source. Hãy xét yêu cầu cụ thể của nền tảng CI thay vì cấp token quản trị chung cho toàn pipeline.

### 6.2. DAST: cần danh tính ứng dụng và kiểm soát thao tác

ZAP có thể chạy kiểm tra không xác thực trên trang công khai, nhưng để đánh giá route riêng tư phải **quản lý phiên đăng nhập**. Quy trình tối thiểu:

1. Xác định target staging, URL được cho phép và các route cần kiểm tra.
2. Tạo tài khoản test theo từng vai trò/tenant; seed dữ liệu chỉ phục vụ kiểm thử.
3. Cấp password/token qua secret manager hoặc CI secret store, với TTL và giới hạn quyền.
4. Cấu hình context/session/authentication và người dùng tương ứng trong ZAP; nếu cần, dùng API schema hoặc kịch bản trình duyệt để tiếp cận các route khó khám phá.
5. Dùng dấu hiệu kiểm tra đăng nhập phù hợp, ví dụ một endpoint `/api/me` trả danh tính hiện tại, để phát hiện phiên hết hạn hoặc sai role.
6. Chạy kịch bản riêng cho từng vai trò, kiểm soát phương thức/tác dụng phụ và thời gian.
7. Làm sạch report và vô hiệu hóa credential khi xong.

Không nên gộp tất cả quyền vào một **superuser** rồi dùng nó cho mọi endpoint. Việc này khiến kết quả authorization trở nên không có ý nghĩa đối với người dùng thông thường.

**Cần tách hai loại khóa của ZAP:** khóa để điều khiển ZAP API (nếu bật API điều khiển) và credential ứng dụng mục tiêu. Khóa điều khiển ZAP phải được bảo vệ riêng, giới hạn khả năng truy cập API/control plane; credential mục tiêu không được nhúng cố định trong file cấu hình scanner rồi commit vào Git.

### 6.3. Mã hóa báo cáo không giải quyết lộ bí mật tại nguồn

Một bản báo cáo JSON/SARIF/HTML có thể chứa:

- Request headers, bearer tokens, cookie session, CSRF token.
- Form fields, dữ liệu cá nhân hoặc business identifiers.
- Nội dung response có thể chứa dữ liệu riêng tư từ tài khoản test.
- URL có chứa mã xác nhận, magic link hoặc token nếu ứng dụng thiết kế sai.

Trước khi upload artifact, cần áp dụng **redaction ở tầng thu thập**, giới hạn dữ liệu được ghi và lọc bổ sung khi xuất báo cáo. Kể cả artifact được mã hóa cũng phải có người xem, thời hạn giữ và cơ chế xóa rõ ràng. **Đừng ghi lại secret để sau đó mới tìm cách che.**

## 7. Ví dụ pipeline CI/CD: cấp secret theo từng bước

Bên dưới là **minh họa cấu trúc GitHub Actions**, giả định đã có script `./security/run-zap-authenticated.sh` được đội phát triển tự cài theo cơ chế auth của ứng dụng và hướng dẫn của bản ZAP đang dùng. Đây không phải workflow hoàn chỉnh để sao chép chạy ngay; tên secret, URL và script là ví dụ.

```yaml
name: security-scan-staging

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  dast:
    runs-on: ubuntu-latest
    environment: security-staging
    timeout-minutes: 40
    steps:
      - name: Checkout scanner scripts
        uses: actions/checkout@v4

      - name: Authenticated scan on approved staging
        env:
          DAST_BASE_URL: https://staging.example.test
          DAST_TEST_USER: ${{ secrets.DAST_TEST_USER }}
          DAST_TEST_PASSWORD: ${{ secrets.DAST_TEST_PASSWORD }}
        run: |
          set +x
          ./security/run-zap-authenticated.sh
```

Ý nghĩa của các thành phần:

- `workflow_dispatch` tạo điểm kích hoạt thủ công, phù hợp với lượt quét chủ động cần được kiểm soát; tổ chức có thể dùng quy trình phê duyệt của environment theo khả năng CI.
- `permissions: contents: read` giới hạn quyền đọc source cho token của job trong ví dụ. Nếu workflow có chức năng upload vào một dịch vụ khác, cấp **đúng quyền bổ sung** mà chức năng đó yêu cầu.
- `environment: security-staging` định vị secret và quy trình phê duyệt theo môi trường, **nếu repository đã cấu hình những cơ chế đó**. Tên environment tự nó không bảo đảm có phê duyệt hoặc cô lập.
- `timeout-minutes: 40` giới hạn thời gian job. Credential vẫn cần TTL và thu hồi riêng.
- Secret được đưa vào **một step cần dùng**; không khai báo ở mức toàn workflow nếu không cần. `set +x` giúp tránh shell trace, nhưng không thay thế cơ chế redaction của scanner.
- Script `run-zap-authenticated.sh` phải xác thực qua phương thức phù hợp, chỉ quét đúng allowlist, hạn chế tốc độ, xử lý phiên hết hạn và dọn credential dù job thành công hay thất bại.

**Không tự cho rằng secret sẽ có mặt ở mọi pull request.** CI có chính sách bảo vệ secret với các sự kiện từ fork/PR không tin cậy. Không đưa credential nhạy cảm vào job chạy code tùy ý do người ngoài kiểm soát. Khi cần quét authenticated staging, dùng workflow hoặc môi trường có tin cậy và quyền được tổ chức quản trị rõ ràng.

### 7.1. Cấu hình policy minh họa độc lập công cụ

```yaml
# Mô hình chính sách đọc để review; không phải schema thật của ZAP.
scan_policy:
  id: dast-staging-orders
  target_environment: staging
  allowed_hosts:
    - staging.example.test
  excluded_paths:
    - /api/payments/real-charge
    - /admin/delete-all
  permitted_roles:
    - buyer-a-test
    - buyer-b-test
  credential_source: managed-secret-store
  max_job_minutes: 40
  require_auth_healthcheck: true
  allow_active_scan: false
  redact:
    - Authorization
    - Cookie
    - Set-Cookie
  cleanup:
    revoke_credentials: true
    reset_test_data: true
```

Trên thực tế, một đường path cần loại trừ phải được diễn giải theo **URL và method thực tế**; danh sách minh họa không tự động được ZAP thực thi. Với yêu cầu active scan, thay đổi chính sách phải đi qua phạm vi và người phê duyệt thích hợp. Cơ chế redaction cũng phải được triển khai trong công cụ/adapter thực tế; tên field trong mẫu chỉ diễn đạt ý định.

### 7.2. Sơ đồ xử lý lỗi trong job

```mermaid
flowchart TD
    A["Bắt đầu job trong cửa sổ hợp lệ"] --> B["Lấy secret ngắn hạn"]
    B --> C["Đăng nhập target, xác minh user/role"]
    C --> D{"Đăng nhập đúng và còn hiệu lực?"}
    D -- "Không" --> X["Dừng bước authenticated, ghi coverage gap"]
    D -- "Có" --> E["Chạy scan trong allowlist"]
    E --> F{"Còn thời gian và session hợp lệ?"}
    F -- "Không" --> X
    F -- "Có" --> G["Tạo báo cáo đã lọc"]
    X --> H["Thu hồi credential, dọn test data"]
    G --> H
    H --> I["Kết thúc, lưu metadata quét"]
```

Một pipeline có thể đánh dấu job là **không đạt độ bao phủ** khi đăng nhập thất bại, dù scanner vẫn xuất ra file báo cáo. Không nên biến lỗi xác thực thành trạng thái “no findings”.

## 8. Xác thực scanner có đúng vai trò hay không

Đối với DAST có đăng nhập, chỉ thấy cookie được gắn vào request **chưa đủ** để chứng minh scanner đang hoạt động với vai trò mong muốn.

### 8.1. Healthcheck xác thực

Trước khi chạy kịch bản, kiểm tra bằng endpoint an toàn, chẳng hạn `GET /api/me` trên staging:

```http
GET /api/me HTTP/1.1
Host: staging.example.test
Authorization: Bearer <redacted>
Accept: application/json
```

Response minh họa:

```json
{
  "id": "buyer-a-test",
  "tenant": "tenant-a-test",
  "roles": ["buyer"],
  "environment": "staging"
}
```

Đây là **định dạng ví dụ**, không phải hợp đồng bắt buộc của mọi API. Scanner cần xác định tài khoản đang dùng có đúng môi trường, role và tenant không. Với ứng dụng không có `/api/me`, có thể dùng route/biểu hiện đáng tin cậy tương đương mà không đọc dữ liệu nhạy cảm.

Không nên in giá trị của header `Authorization` trong log để chứng minh phiên hợp lệ. Bằng chứng chỉ cần trạng thái thành công, ID test đã được phép ghi và role/tenant.

### 8.2. Phân biệt lỗi ứng dụng với lỗi phiên kiểm thử

| Dấu hiệu | Có thể do | Phản ứng phù hợp |
| --- | --- | --- |
| Tất cả route riêng tư trả `401` | Token hết hạn, login thất bại, cookie/session không được duy trì | Dừng kết luận về route riêng tư; kiểm tra cơ chế auth và TTL |
| Trả `403` ở route admin | User thực sự không có role admin hoặc chính sách từ chối đúng | Xác minh kịch bản đang dùng đúng user/role; không mặc định là lỗ hổng |
| Scanner nhận trang login HTML thay cho JSON | Redirect về login, session mất, API scope sai | Kiểm tra redirect, content type, tình trạng đăng nhập |
| Ban đầu `200`, sau một thời gian `401` | Session hết hạn giữa lượt quét | Ghi phạm vi chưa kiểm tra, gia hạn có kiểm soát nếu còn trong thời hạn |
| Buyer A đọc được dữ liệu buyer B | Có thể là lỗi phân quyền theo đối tượng | Kiểm tra lại account/tenant/ID, xác minh tác động trong dữ liệu test |
| Tác vụ có quyền cao hơn dự kiến | Sai identity được cấp hoặc cơ chế kế thừa quyền | Dừng quét và thu hồi, điều tra cách cấp quyền trước khi tiếp tục |

**Quét xác thực có hai chỉ số riêng:** (1) số route đã truy cập và (2) số route đã truy cập **trong phiên đúng vai trò, thời điểm và dữ liệu**. Nếu gộp lại sẽ tạo cảm giác bao phủ sai.

## 9. Xử lý sự cố rò credential trong quá trình quét

Giả sử một artifact ZAP chứa cookie phiên test hoặc log CI vô tình in token dùng cho registry. Việc xóa dòng khỏi log không bảo đảm bí mật chưa được xem hoặc sao chép.

Quy trình ứng phó:

1. **Giảm phơi lộ:** hạn chế quyền truy cập tới artifact/log, tạm dừng luồng tự động có thể tiếp tục làm lộ bí mật.
2. **Thu hồi hoặc xoay vòng:** revoke token/session/API key bị lộ nếu hỗ trợ, thay mật khẩu tài khoản test hoặc vô hiệu hóa tài khoản.
3. **Đánh giá phạm vi:** token có quyền gì, tới tài nguyên nào, có hiệu lực tới khi nào, đã xuất hiện ở đâu, ai/tiến trình nào có thể truy cập.
4. **Kiểm tra dấu hiệu sử dụng:** đối chiếu audit logs với khung thời gian và danh tính liên quan, theo quy trình xử lý sự cố của tổ chức.
5. **Xóa/giảm lưu bản sao nhạy cảm:** xử lý artifact, cache, tệp tạm, ticket phù hợp chính sách và khả năng xóa thực tế.
6. **Khắc phục nguồn lộ:** sửa chế độ log, redaction, định dạng report, script hoặc phân quyền.
7. **Kiểm thử lại bằng credential mới:** xác minh pipeline vẫn hoạt động và không còn in secret.

Không đưa nguyên văn credential vào ticket điều tra. Dùng fingerprint đã được xử lý phù hợp, tên loại credential, mã sự kiện và khoảng thời gian để đối chiếu. Không gửi token tới công cụ kiểm tra ngoài phạm vi được phép chỉ để hỏi token có còn hoạt động không.

## 10. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Biện pháp |
| --- | --- | --- |
| Dùng tài khoản quản trị production cho DAST staging | Tăng rủi ro truy cập nhầm tài nguyên thật; mất ý nghĩa kiểm thử role | Tài khoản admin test chỉ tồn tại trong môi trường cô lập |
| Mọi scanner dùng chung một API key | Không phân biệt được nguồn hành động và khó thu hồi riêng | Identity/token riêng cho từng job hoặc mục đích |
| Token tồn tại vĩnh viễn trong secret CI | Rủi ro kéo dài nếu bị lộ; dễ thành credential “mồ côi” | TTL, rotation, chủ sở hữu và lịch kiểm tra |
| Cho rằng read-only role làm active scan an toàn | Một số API GET có side effect hoặc kiểm tra quyền sai | Scope route/method, dữ liệu giả, giới hạn tải và giám sát |
| Scanner mất auth nhưng vẫn xuất báo cáo sạch | Âm tính giả do route riêng tư không được kiểm tra | Healthcheck trước/trong scan, báo coverage gap |
| Ghi password vào file context ZAP rồi commit | Credential lộ qua Git và artifact | Cấu hình runtime từ secret store, không commit file chứa secret |
| Dùng token cloud của CI để đăng nhập ứng dụng | Nhầm lẫn hai loại danh tính và tăng quyền không cần thiết | Phân biệt workload identity với target application identity |
| Đưa secret vào mọi bước build | Nhiều tiến trình có thể đọc secret không liên quan | Scope secret tới step/job đáng tin cậy |
| Chỉ xóa account test, quên session token | Token có thể còn hiệu lực theo cơ chế session/JWT | Có chiến lược revoke thực tế và TTL ngắn |
| Lưu mọi HTTP payload của scan | Report có thể chứa token/PII | Redaction tại nguồn, quyền xem và retention phù hợp |

## 11. Bài tập tình huống

### Tình huống A: Quét admin bằng tài khoản chung

Đội DevSecOps có tài khoản `superadmin` dùng cho tất cả môi trường. Muốn quét staging nhanh, thành viên định đưa mật khẩu này vào ZAP.

**Phân tích:** Tài khoản có quyền vượt quá nhu cầu và có thể truy cập nhầm production nếu cấu hình target sai. Phương án hợp lý là tạo **admin test riêng chỉ dùng trên staging**, khóa quyền mạng/host, dữ liệu giả, thời gian sử dụng ngắn và làm sạch credential sau quét. Các bài test buyer cần danh tính buyer riêng.

### Tình huống B: Token hết hạn sau 15 phút, scan kéo dài 35 phút

ZAP báo không có phát hiện nghiêm trọng, nhưng nửa sau job có nhiều response `401`.

**Phân tích:** Không thể kết luận các route riêng tư đã được kiểm thử. Cần đánh dấu coverage gap, kiểm tra quyền và TTL, chia nhỏ lượt quét hoặc thiết lập refresh có kiểm soát trong khoảng được phép, sau đó quét lại phần chưa được bao phủ.

### Tình huống C: Pull request từ fork có mã không tin cậy

Một workflow chạy SAST trên PR từ fork và cũng nạp token có quyền truy cập registry private.

**Phân tích:** Mã PR có thể tác động tới hành vi build/script nếu workflow thực thi nó. Không cấp secret nhạy cảm cho tiến trình chạy mã không tin cậy. Tách bước cần secret vào môi trường/job được tin cậy, tối thiểu hóa quyền, tuân theo cơ chế bảo vệ của CI. Chỉ quét source bằng công cụ phù hợp có thể không cần token private trong mọi lần chạy.

### Tình huống D: Tài khoản test không thể tạo đơn

ZAP đăng nhập buyer thành công nhưng POST `/api/orders` luôn bị `403`. Đội dự định cấp quyền admin cho buyer.

**Phân tích:** Cần kiểm tra test account, role, tenant, CSRF token, trạng thái dữ liệu, chính sách endpoint và phương thức scan trước. Nếu muốn kiểm thử luồng buyer tạo đơn, cấp **quyền buyer hợp lệ** và dữ liệu test cần thiết; không tùy tiện nâng role lên admin.

### Tình huống E: Artifact chứa bearer token đã được che một phần

Báo cáo chỉ che vài ký tự đầu/cuối của token. Người review cho rằng như vậy đủ an toàn.

**Phân tích:** Che một phần không bảo đảm token không thể suy đoán hoặc bị tái sử dụng, nhất là với thông tin xác thực có định dạng có thể đoán. Hãy bỏ hẳn secret khỏi report, thu hồi credential đã xuất hiện nếu phù hợp, kiểm tra các bản sao và sửa bộ lọc tại nguồn thu thập.

### Tình huống F: Quét được 80 endpoint nhưng chỉ với anonymous

Báo cáo ghi “80 endpoint scanned, 0 critical findings”. Trong ứng dụng có 50 route riêng tư.

**Phân tích:** Số endpoint truy cập được không chứng minh độ bao phủ xác thực. Phải ghi riêng số operation theo phương thức và role, xác thực phiên test, thử các route riêng tư với account hợp lệ và thể hiện rõ số route chưa được đánh giá.

## 12. Checklist trước, trong và sau một lượt quét

### Trước khi chạy

- [ ] Có phạm vi host, route, method, thời gian và kiểu kiểm thử được phép.
- [ ] Môi trường được xác định đúng, không chứa dữ liệu khách hàng thật hoặc có biện pháp bảo vệ được phê duyệt.
- [ ] Chọn danh tính riêng theo nhiệm vụ scanner; quyền được giới hạn theo repository, registry, ứng dụng và role.
- [ ] Tài khoản test có dữ liệu và tenant cần thiết để kiểm tra phân quyền.
- [ ] Credential được cấp từ nguồn quản lý tin cậy, với TTL và cách thu hồi rõ ràng.
- [ ] CI/job có timeout, giới hạn mạng, giới hạn tải và runner phù hợp.
- [ ] Log, trace, proxy history và artifact được cấu hình tránh lưu secret.
- [ ] Có kịch bản kiểm tra đăng nhập/role và quy tắc dừng nếu phiên không hợp lệ.

### Trong khi chạy

- [ ] Xác minh target đúng environment và scanner đang dùng đúng role.
- [ ] Theo dõi `401`/`403`, redirect login, session timeout và tỷ lệ lỗi; không bỏ qua âm thầm.
- [ ] Không để quét ngoài allowlist hoặc tiếp tục sau khi hết cửa sổ được phép.
- [ ] Không vô tình in credential vào command line, log hoặc ảnh chụp.
- [ ] Ghi nhận route/method/role thực sự đã được kiểm.

### Sau khi chạy

- [ ] Thu hồi credential/lease hoặc để hết hạn đúng cam kết; vô hiệu hóa tài khoản test nếu không còn cần.
- [ ] Xóa secret và dữ liệu nhạy cảm trong tệp tạm, context, report và artifact.
- [ ] Khôi phục dữ liệu test; kiểm tra tác dụng phụ và trạng thái staging.
- [ ] Lưu metadata gồm thời gian, identity test (không phải password), phiên bản triển khai, scope và các phần không bao phủ.
- [ ] Triaging finding dựa trên bằng chứng; kết quả không có lỗi chỉ có ý nghĩa trong phạm vi thực sự đã kiểm.

### Ghi nhớ

- **SAST** cần quyền truy cập mã và báo cáo, không mặc định cần credential đăng nhập ứng dụng.
- **DAST xác thực** cần tài khoản ứng dụng có đúng vai trò, dữ liệu và trạng thái để thực thi kịch bản. Tài khoản admin test chỉ dùng cho mục tiêu tương ứng.
- **Quyền tối thiểu, phạm vi cho phép, TTL ngắn, thu hồi và redaction** là các lớp kiểm soát phải kết hợp.
- **OIDC/workload identity** giúp CI tiếp cận dịch vụ quản lý secret an toàn hơn khi được hỗ trợ, nhưng không thay thế cơ chế login vào ứng dụng mục tiêu.
- **Scan “không có lỗ hổng” không có giá trị đầy đủ nếu credential hết hạn hoặc scanner chạy sai role.** Luôn báo cáo độ bao phủ xác thực cùng các finding.
