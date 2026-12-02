# Version, alias và phát hành function có kiểm soát trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu

Trong chương **Serverless và nền tảng ứng dụng** của module **CLOUD_PROVIDERS_ALIBABA**, ứng dụng có thể dùng **Function Compute (FC)** để chạy đoạn xử lý HTTP, công việc nền, xử lý object từ OSS, tác vụ theo lịch hoặc phản ứng với sự kiện. Dù không phải tự quản trị ECS node, người vận hành vẫn phải phát hành mã mới **không phá hỏng người dùng đang dùng phiên bản cũ**, quan sát lỗi và có đường quay lại đủ nhanh.

Giả sử một function tạo thumbnail từ object mới tải lên OSS đang chạy ổn định. Nhóm phát triển thay thư viện resize ảnh để hỗ trợ định dạng mới, nhưng có nguy cơ chậm hơn, đọc sai metadata hoặc tăng bộ nhớ. Nếu cập nhật trực tiếp phiên bản đang nhận toàn bộ traffic, sự cố có thể ảnh hưởng tất cả file. Công cụ phù hợp là **version**, **alias** và **canary release**:

- **Version:** snapshot code và cấu hình tại thời điểm publish; có số phiên bản và được giữ bất biến.
- **Alias:** tên logic ổn định, ví dụ **PROD**, có thể chuyển trỏ từ version cũ sang version mới.
- **Canary:** cho một tỷ lệ lượt gọi đi qua phiên bản mới trước khi nâng lên 100%.
- **Rollback:** chuyển alias về version ổn định trước đó nếu phát hiện lỗi.

Sau bài học, người học có thể:

1. Phân biệt **LATEST**, published version, alias, trigger và version qualifier của Function Compute 3.0.
2. Giải thích chính xác nội dung nào được snapshot vào version và nội dung nào cấu hình độc lập.
3. Tạo chiến lược phát hành **build → test → publish → smoke test → canary → promote/rollback**.
4. Thiết kế lịch chuyển traffic theo trọng số và các điều kiện **go/no-go** dựa trên SLO.
5. Kiểm tra function version thực sự được gọi từ **context** hoặc header phản hồi.
6. Đối chiếu HTTP trigger, custom domain, API/event source và asynchronous invocation với alias.
7. Lập phương án tương thích schema/database, xử lý sự kiện lặp, idempotency và kiểm soát side effects.
8. Đánh giá cold start, giới hạn concurrency, chính sách warm capacity, quota và chi phí theo alias.
9. Thực hành trên sandbox, mô phỏng lỗi phiên bản mới, rollback và kiểm tra lại đúng version.

**Phạm vi:** Bài tập trung vào **Alibaba Cloud Function Compute 3.0**; phần tương thích FC 2.0 được giải thích riêng. Màn hình Console, trường API/SDK, chính sách routing và giá dịch vụ có thể thay đổi theo region và phiên bản. Những giá trị traffic weight, latency, quota hoặc chi phí trong bài là **ví dụ thiết kế**, không phải cam kết SLA hay kết quả đã đo thực tế.

## 2. Vì sao deploy một lần cho 100% traffic là rủi ro?

Một function có thể qua unit test nhưng thất bại khi gặp dữ liệu thật:

- Thư viện mới dùng nhiều RAM hơn khi xử lý ảnh lớn.
- Code mới ghi format message khác, khiến consumer cũ đọc sai.
- Mã mới tương thích test DB nhưng không tương thích schema production.
- Một thay đổi connection pool làm ApsaraDB RDS quá tải khi concurrency tăng.
- Function truy cập OSS có quyền RAM khác sau lần chỉnh cấu hình.
- Cold start của runtime/container image mới vượt ngưỡng p95 latency.
- Một thay đổi logic idempotency gây ghi trùng khi sự kiện được retry.

Có thể phân biệt hai loại phát hành:

| Loại | Thao tác | Blast radius tiềm năng |
| --- | --- | --- |
| **Big-bang release** | Chuyển toàn bộ request sang code mới ngay | Gần như toàn bộ lưu lượng |
| **Canary release** | Chuyển một phần nhỏ trước, theo dõi rồi tăng dần | Một tỷ lệ lượt gọi, nhưng side effect vẫn có thể lan rộng |
| **Blue/green bằng alias** | Giữ hai version và chuyển tên đích sau kiểm thử | Chuyển nhanh, rollback nhanh về code cũ |
| **Feature flag** | Code mới có thể bật/tắt tính năng mà không đổi artifact | Phụ thuộc cách đặt flags và sự tương thích |
| **Shadow test** | Gửi dữ liệu sao chép để so phản hồi mà không gây side effects | Cần xây luồng shadow riêng; không mặc định alias tạo shadow |

**Canary không phải cách ly tuyệt đối.** Dù chỉ 5% lời gọi vào code mới, nếu code đó thay đổi schema database, xóa object hoặc phát sự kiện sai, ảnh hưởng có thể lan tới cả 95% traffic còn lại. Vì vậy **khả năng rollback code** không thay được **thiết kế tương thích dữ liệu**.

## 3. Function Compute 3.0: LATEST, version và alias

Một function FC khi tạo có **LATEST** để phát triển và kiểm thử. Khi publish, FC tạo một **published version** có ID tăng dần, ví dụ 1, 2, 3. Alias như **PROD**, **STAGE**, **CANARY** chỉ là tên logic liên kết tới published version hoặc cơ chế routing được dịch vụ hỗ trợ.

~~~mermaid
flowchart LR
    DEV["Code và config đang phát triển"] --> L["LATEST - có thể chỉnh sửa"]
    L --> P1["Publish version 1 - bất biến"]
    L --> P2["Publish version 2 - bất biến"]
    L --> P3["Publish version 3 - bất biến"]
    A["Alias PROD"] --> P1
    A -. "Canary 5%" .-> P2
    T["HTTP/event invoker trỏ PROD"] --> A
~~~

Sơ đồ là **trạng thái minh họa**: PROD đang dùng version 1 là major, version 2 là canary; version 3 tồn tại nhưng chưa nhận traffic qua alias này. Thực tế việc publish không phải tự động trỏ alias vào version mới.

### 3.1. LATEST có tính chất gì?

- Dùng để chỉnh code/config khi phát triển.
- Có thể được invoke trực tiếp phục vụ test khi được cấp quyền.
- Không nên cấu hình production trigger mặc định trỏ **LATEST** nếu yêu cầu release bất biến.
- Sau khi chỉnh LATEST, các published versions cũ không bị chỉnh theo.
- Khi publish version mới, FC lấy snapshot trạng thái được hỗ trợ tại thời điểm publish.

Với pipeline, **deploy lên LATEST** và **promote alias PROD** là hai hành động riêng. Deploy thành công không được đồng nghĩa tự động mở traffic production.

### 3.2. Published version bất biến

Theo tài liệu Function Compute 3.0, version được publish:

- Có số version tăng dần và **không tái sử dụng** số cũ.
- Là **immutable snapshot** code và các cấu hình thuộc phạm vi version.
- Cho phép test version đó trực tiếp.
- Có thể là đích của alias hoặc trigger được cấu hình phù hợp.
- Có thể bị xóa bằng thao tác quản trị riêng, nhưng cần kiểm tra alias/triggers đang tham chiếu trước khi dọn.

Ví dụ, sau khi publish version 5, người vận hành không “sửa nội dung của version 5” bằng cách upload lại code. Muốn code mới thì sửa **LATEST**, test, rồi **publish một version khác**.

### 3.3. Alias là con trỏ ổn định

Alias **PROD** giúp caller giữ nguyên một đích invoke trong lúc đội phát hành chuyển giữa các version:

~~~text
Ngày thứ nhất:
  function = resize-image
  alias    = PROD
  major    = version 7

Ngày thứ hai, canary:
  alias    = PROD
  major    = version 7 (95%)
  canary   = version 8 (5%)

Khi promote:
  alias    = PROD
  major    = version 8 (100%)
  canary   = none

Khi rollback:
  alias    = PROD
  major    = version 7 (100%)
  canary   = none
~~~

Caller phải thực sự gọi **alias PROD** thì thay đổi alias mới có tác dụng. Nếu HTTP trigger/custom domain vẫn trỏ trực tiếp **version 7** hoặc **LATEST**, chỉnh alias có thể không thay hành vi của đường gọi đó.

## 4. Chính xác cấu hình nào được snapshot vào version?

Đây là điểm dễ nhầm của **Function Compute 3.0**. Tài liệu Alibaba Cloud phân biệt các cấu hình gắn vào published version và các thành phần quản lý độc lập.

| Thành phần | Được snapshot trong version? | Ghi chú vận hành |
| --- | --- | --- |
| Code function / container artifact reference | **Có** | Phải giữ artifact/image còn khả dụng |
| Runtime, handler, startup command | **Có** | Test runtime tương thích code |
| Instance type, instance concurrency, lifecycle hooks | **Có** | Tác động hiệu năng/cold start |
| Layers | **Có** | Bảo đảm layer version được giữ |
| Environment variables | **Có** | Không nghĩ đổi LATEST sẽ sửa version cũ |
| Logging configuration | **Có** | So log theo version/alias |
| VPC/network config | **Có** | RDS/OSS access và security group có thể khác |
| Storage mounts và health checks | **Có** | Test readiness và quyền filesystem |
| Custom DNS và execution role/permissions | **Có** | Phân quyền RAM phải được review trước publish |
| **Triggers** | **Không** | Phải tạo/gắn/kiểm tra riêng cho version hoặc alias |
| **Asynchronous task settings** | **Không** | Có thể cấu hình riêng ở version/alias |
| **Auto scaling/elasticity policies** | **Không** | FC 3.0 áp dụng ở cấp **alias** theo tài liệu |

### 4.1. Snapshot không đóng băng thế giới bên ngoài

Version giữ cấu hình trong phạm vi được FC hỗ trợ, nhưng không đóng băng:

- Nội dung object trong OSS hoặc database bên ngoài.
- Giá trị bí mật được function fetch runtime từ Secret Manager.
- Quyền thực tế của một RAM role nếu policy bên ngoài bị đổi.
- DNS records, external APIs, network gateway, endpoint và resource quotas.
- Sự tồn tại của container image/layer bên ngoài nếu được quản lý và dọn khác.
- Trigger/event source configuration hoặc alias mapping.

Vì vậy một published version không đổi code vẫn có thể bắt đầu lỗi khi RDS password bị đổi, policy IAM bị thu hồi hoặc endpoint downstream ngừng hoạt động.

### 4.2. Bảng quản trị nguồn sự thật

| Artifact hoặc setting | Owner | Cách version/rollback |
| --- | --- | --- |
| Function code/binary | CI/CD | Immutable artifact, publish version mới |
| FC function config | Platform/CI | Version snapshot, kiểm tra diff |
| Alias PROD routing | Release controller/owner | Audit update và rollback mapping |
| Triggers, custom domain | Platform integration | IaC và kiểm thử invoke đúng qualifier |
| Async task settings | Platform/operations | Quản lý tách khỏi snapshot |
| DB schema | Data owner | Migration tương thích tiến/lùi |
| OSS/RDS/VPC/RAM | Infrastructure owners | IaC/audit/recovery độc lập |
| Feature flags | Application owner | Lịch bật/tắt và quyền riêng |

Một release đạt yêu cầu phải có bản ghi **image/code commit**, **published version**, **alias mapping**, **trigger target** và trạng thái downstream. Nếu chỉ ghi “đã deploy v2”, người trực xử lý sự cố không đủ dữ liệu để rollback an toàn.

## 5. Phân biệt FC 3.0 và FC 2.0

Trong **Function Compute 3.0**, versions và aliases là tài nguyên ở **cấp function**. FC 2.0 sử dụng mô hình service có cách quản lý versions/aliases khác. Tài liệu tương thích Alibaba Cloud nêu các trường hợp function chuyển từ 2.0 có versions/aliases được chia sẻ hoặc ràng buộc với service cũ, dẫn tới những giới hạn khi xóa.

| Chủ đề | FC 3.0 cho function mới | FC 2.0/đối tượng chuyển đổi |
| --- | --- | --- |
| Phạm vi version/alias | Theo function | Có thể theo service hoặc ràng buộc tương thích |
| Mô hình network/role/logging | Theo function và version snapshot | Một số config lịch sử ở service level |
| Published version | Snapshot immutable | Tính năng tồn tại nhưng scope khác |
| Alias routing | Theo function alias | Phải đọc tài liệu riêng cho API/legacy |
| CLI/API mẫu | Dùng FC 3.0 docs/SDK | Không sao chép endpoint service-level 2.0 |
| Xóa version/alias | Kiểm tra dependency trước khi xóa | Có thể bị chặn ở function được migrate |

**Quan trọng:** Một ví dụ REST API có đường dẫn **/services/{serviceName}/aliases** thường thuộc bối cảnh FC 2.0/legacy; không tự lấy ví dụ đó làm API đúng cho FC 3.0 mới. Trong bài thực hành ưu tiên Console của FC 3.0 hoặc SDK/Serverless Devs được tài liệu hiện hành ghi rõ hỗ trợ.

## 6. Luồng release an toàn: từ code đến traffic

~~~mermaid
flowchart TD
    A["Commit code + review"] --> B["Build artifact và test"]
    B --> C["Deploy code/config lên LATEST"]
    C --> D["Smoke/integration test LATEST"]
    D --> E{"Chất lượng đạt?"}
    E -->|Không| F["Fix, build lại, không mở PROD"]
    E -->|Có| G["Publish immutable version mới"]
    G --> H["Invoke version cụ thể để smoke test"]
    H --> I{"Test và migration gate đạt?"}
    I -->|Không| J["Không đổi alias, điều tra"]
    I -->|Có| K["Canary trên alias PROD ở tỷ lệ nhỏ"]
    K --> L["Quan sát version-specific SLO"]
    L --> M{"Pass go/no-go?"}
    M -->|Không| N["Dừng canary, rollback alias"]
    M -->|Có| O["Nâng trọng số theo từng nấc"]
    O --> P["Promote major lên version mới"]
    P --> Q["Quan sát hậu phát hành và lưu rollback version"]
~~~

### 6.1. Release gate tối thiểu

| Gate | Câu hỏi bắt buộc |
| --- | --- |
| Build | Artifact có tái lập, không chứa secret, test pass? |
| Security | Dependency scan, image permissions, RAM role có đúng? |
| Function config | Memory, timeout, network, environment, layers đã review? |
| Compatibility | DB migration, event schema, idempotency, API contract an toàn? |
| Published version | Version mới thực sự được publish và bất biến? |
| Direct smoke | Invoke đúng version mới, không qua PROD? |
| Alias routing | PROD đang trỏ major/canary nào? |
| Metrics | Có dashboard và log phân tách theo resolved version? |
| Rollback | Major version cũ còn tồn tại và có thể xử lý workload hiện tại? |
| Approval | Ai được cập nhật PROD và ghi nhật ký thay đổi? |

### 6.2. Không lẫn deploy, publish và release

- **Deploy:** đưa code/config mới vào function LATEST.
- **Publish:** tạo version bất biến từ LATEST.
- **Release:** đổi traffic qua alias, trigger hoặc route có kiểm soát.
- **Promote:** đưa version mới trở thành major 100% sau khi đạt gate.
- **Rollback:** đổi routing để ngừng nhận traffic mới ở version lỗi và dùng lại version ổn định.

Một pipeline có thể deploy/publish tự động, nhưng yêu cầu approval hoặc metrics gate trước khi sửa alias PROD.

## 7. Tạo version từ LATEST trên FC Console

Các bước khái niệm theo giao diện FC 3.0:

1. Đăng nhập Alibaba Cloud với principal có quyền phù hợp; chọn **region** đúng.
2. Vào **Function Compute → Functions**, mở function cần phát hành.
3. Trên **Code/Configurations** của **LATEST**, deploy thay đổi code hoặc cấu hình đã duyệt.
4. Test LATEST với payload điển hình và trường hợp lỗi; xem request ID, logs và downstream.
5. Mở mục **Versions / Version Management**, chọn **Publish Version**.
6. Ghi mô tả release: commit SHA, lý do, schema compatibility, issue link và người phê duyệt.
7. Kiểm tra version number được dịch vụ cấp, ví dụ **12**, sau đó invoke trực tiếp version 12 trong Console.
8. Ghi version ID, code artifact digest và snapshot config vào release record.
9. **Chưa đổi PROD** cho tới khi hoàn tất smoke/integration/security gate.

Theo hướng dẫn FC 2026, muốn publish version mới thì code hoặc cấu hình phải thay đổi so với bản đã publish trước. Không nên “publish thêm một version để có số đẹp” mà không thay nội dung.

### 7.1. Những gì cần test trước khi publish

- Handler trả output/error theo contract.
- Timeout, memory và instance concurrency đạt yêu cầu.
- Environment variables, layers, logging và RAM role đúng.
- VPC network/SG/OSS/RDS kết nối đúng, không phải localhost/mock.
- Code có structured logs và correlation ID.
- Payload edge cases: thiếu field, file lớn, Unicode, batch, retry, timeout.
- Nếu dùng container image, image platform/runtime/startup command phù hợp.
- Không có secret hard-code trong source, image hoặc function config in logs.

### 7.2. Published version không cần tự có trigger mới

Tài liệu FC 3.0 nêu rằng **triggers không nằm trong version snapshot** và version mới được publish **không tự mang trigger**. Phải cấu hình invocation path phù hợp (trực tiếp test version, trigger trỏ alias, hoặc trigger riêng khi cần). Nếu người vận hành nghĩ “publish là HTTP production tự chuyển”, họ có thể tạo version mới nhưng hoàn toàn không có traffic hoặc ngược lại trigger vẫn trỏ LATEST.

## 8. Tạo alias PROD và quản lý đích gọi ổn định

Sau khi có version ổn định, tạo alias qua **Manage Aliases / Alias Management**:

~~~text
Function:        checkout-handler
Region:          region-sandbox
Alias name:      PROD
Major version:   11
Canary:          disabled
Description:     Stable production routing, approved release R-2026-11
~~~

Cấu hình là **đặc tả minh họa**, không phải JSON dùng gọi API thật. Alias PROD ở đây trỏ toàn bộ lượt gọi qua alias tới version 11.

### 8.1. Tại sao không tạo alias cho mọi Git commit?

Alias là tên môi trường hoặc điểm routing **ổn định theo mục đích**: PROD, STAGE, hoặc một tên được quy chuẩn. Version là snapshot bất biến gắn với từng release. Nếu đổi tên alias mỗi lần phát hành, caller/trigger phải đổi theo và không tận dụng được mục tiêu “đích ổn định”.

### 8.2. Tránh để production gọi LATEST

Các đường gọi thường gặp:

| Đường vào | Cần kiểm tra trước release |
| --- | --- |
| HTTP trigger | Version/Alias được trigger gắn tới |
| Custom domain/path routing | Target function và Version/Alias cho từng route |
| Direct InvokeFunction API/SDK | Qualifier là alias PROD hay version cụ thể |
| OSS/EventBridge/event trigger | Trigger target và qualifier chính xác |
| Time trigger | Có gắn alias PROD hay LATEST |
| Async task hoặc destination | Destination/version/alias và task settings |
| Workflows/other services | Endpoint/qualifier trong cấu hình upstream |

**Đổi alias không tác động đến request trực tiếp gọi một published version khác**. Muốn release an toàn phải kiểm kê mọi entry point và bảo đảm production sử dụng alias phù hợp hoặc có quy trình phối hợp riêng.

### 8.3. Tổ chức aliases

| Alias | Mục đích | Nguyên tắc |
| --- | --- | --- |
| DEV | Test phát triển nếu cần | Có thể ngắn hạn; không gắn dữ liệu production |
| STAGE | Kiểm thử trước release | Có thể trỏ version đã publish với test downstream |
| PROD | Đích gọi production ổn định | Yêu cầu approval, monitor, rollback |
| CANARY | Một môi trường test riêng (nếu cần) | Khác cơ chế canary weighted trên PROD |
| DR | Điểm điều hướng dự phòng theo thiết kế | Không tự là multi-region failover |

**Alias CANARY độc lập** và **canary weighted routing trong alias PROD** là hai cách khác nhau. Việc tạo một alias tên CANARY không tự chuyển 5% production traffic sang đó; cần caller/routing tương ứng.

## 9. Canary routing: major và canary weight

FC cho phép cấu hình một **major version** và **canary release version** với trọng số. Ví dụ:

~~~text
Alias PROD:
    Major version           = 11
    Canary version          = 12
    Canary version weight   = 5%

Khi một invocation đi qua PROD:
    Expected ~95% -> version 11
    Expected ~5%  -> version 12
~~~

Sơ đồ:

~~~mermaid
flowchart TD
    USER["HTTP/SDK/trigger gọi alias PROD"] --> A["Alias PROD weighted routing"]
    A -->|"95% kỳ vọng"| V11["Version 11 - major stable"]
    A -->|"5% kỳ vọng"| V12["Version 12 - canary"]
    V11 --> DB["DB / OSS / downstream"]
    V12 --> DB
~~~

**Lưu ý:** Trọng số phân bổ lượt gọi, không hứa chính xác 5 trên 100 lần gọi, và **không mặc định sticky theo user/session**. Một người dùng gọi liên tiếp có thể đi vào hai version khác nhau, tùy cơ chế phân phối. Cần thiết kế API backward compatibility và state management thay vì giả định cùng user luôn chạy ở version canary hoặc stable.

### 9.1. Ước lượng số invocation canary

Giả sử alias có **20.000 invocations** trong cửa sổ đo, weight canary **5%**:

\[
E[N_{\text{canary}}]=20.000\times0,05=1.000
\]

Kết quả thực có thể dao động. Nếu mỗi invocation được chọn độc lập với xác suất tương tự, độ lệch chuẩn ước lượng theo mô hình Bernoulli:

\[
\sigma\approx\sqrt{n p(1-p)}
=\sqrt{20.000\times0,05\times0,95}\approx30,8
\]

Mô hình thống kê chỉ giúp hiểu **không nên mong đúng tuyệt đối 1.000**; cơ chế routing, trigger, retry, sample window và observability thực tế có thể khác giả định độc lập.

### 9.2. Đừng đánh giá p99 trên mẫu quá nhỏ

Nếu canary chỉ nhận **50 requests** trong 10 phút, một phép đo p99 không ổn định và dễ bỏ qua những lỗi hiếm. Có thể cần:
- Tăng thời gian cửa sổ đo.
- Bắt đầu bằng synthetic traffic đủ đa dạng.
- Chờ đủ số invocation trước khi quyết định.
- Kiểm tra error rate, p95, p99 và các metrics ứng dụng.
- Đánh giá từng loại payload/tenant/region, không chỉ average toàn dịch vụ.

### 9.3. Canary không phân chia quyền ghi vào database

Nếu code version 12 ghi cột mới hoặc thay đổi event payload, cùng database và OSS vẫn phục vụ version 11. Vì vậy quy tắc phát hành phải là:

**Một trạng thái dữ liệu shared mà cả stable và canary đều xử lý được trong giai đoạn chạy song song.**

Nếu không đạt điều kiện đó, trọng số 1% vẫn có thể làm lỗi cho các request còn lại.

## 10. Lộ trình canary theo nấc và tiêu chí dừng

Một lộ trình ví dụ:

| Giai đoạn | Canary weight | Mục tiêu | Gate trước khi tăng |
| --- | ---: | --- | --- |
| Direct test | 0% | Invoke version mới riêng | Contract/integration pass |
| Canary A | 1% | Phát hiện lỗi nghiêm trọng | Error/latency không xấu |
| Canary B | 5% | Nhiều payload hơn | Đủ samples và SLO pass |
| Canary C | 10% | Quan sát downstream load | DB/OSS/event metrics ổn |
| Canary D | 25% | Kiểm tra behavior dưới tải lớn hơn | No abnormal cost/retry |
| Canary E | 50% | So sánh phiên bản song song | SLO và compatibility pass |
| Promote | 100% | Version mới là major | Approval và rollback ready |
| Post-deploy | 100% | Theo dõi sau release | Không có hồi quy muộn |

**Đây là lộ trình gợi ý, không phải chức năng tự chạy mặc định của Console.** Một pipeline muốn nâng theo nấc phải được triển khai bằng automation/scheduler có gate và quyền cập nhật alias; không tự cho rằng Function Compute tự thực hiện toàn bộ bảng.

### 10.1. Quy tắc go/no-go minh họa

~~~yaml
# ĐÂY LÀ RELEASE POLICY MÔ TẢ THIẾT K, KHÔNG PHẢI YAML FC ĐỂ IMPORT.
release:
  function: checkout-handler
  alias: PROD
  stable_version: "11"
  candidate_version: "12"
  canary_steps_percent: [1, 5, 10, 25, 50]
  min_observation_minutes_per_step: 15
  minimum_candidate_invocations: 500
  pause_on:
    candidate_5xx_rate_above_percent: 1.0
    candidate_p95_latency_above_ms: 400
    downstream_db_errors_above_baseline: true
    security_alarm: true
  promotion_requires:
    - release_owner_approval
    - verified_rollback_target
    - schema_compatibility_pass
~~~

Các ngưỡng và số mẫu đều **giả định**. Với function có QPS thấp, 500 lời gọi có thể mất nhiều giờ; với function xử lý giao dịch quan trọng, tỷ lệ lỗi 1% có thể quá cao. Gate phải được thiết kế theo SLO, mức rủi ro và đặc điểm metric của dịch vụ thật.

### 10.2. Điều kiện rollback tự động

Nên cân nhắc rollback khi:

- Candidate có **exception/error rate** tăng rõ so với stable, có đủ sample.
- Candidate gây tăng timeouts hoặc p95/p99 vượt SLO liên tục.
- Downstream DB/OSS bị lỗi hoặc có duplicate/missing side effects.
- Unexpected IAM denies, thiếu VPC connectivity, secret mismatch.
- Chi phí/concurrency/cold start tăng bất thường.
- Security alarm, data corruption hoặc nghiệp vụ sai.

Với lỗi phá dữ liệu hay bảo mật, **không chờ đủ mẫu thống kê**; ngừng canary theo incident procedure ngay.

## 11. Kiểm tra đúng version nào đã được invoke

Trong FC, đầu vào context của handler hoặc response đồng bộ có thể cho biết qualifier và resolved version.

Theo tài liệu FC về canary:

- **qualifier:** version hoặc alias mà request dùng để invoke.
- **versionId:** published version cụ thể được giải quyết từ qualifier.
- Header **x-fc-invocation-function-version** trong synchronous invocation response có thể cho biết function version được thực thi.

### 11.1. Ví dụ handler Python đọc context

~~~python
# Ví dụ minh họa Python event function theo tài liệu FC;
# kiểm tra SDK/runtime version và context fields đang dùng.
import json
import logging

def handler(event, context):
    service_meta = getattr(context, "service", None)
    qualifier = getattr(service_meta, "qualifier", "UNKNOWN")
    version_id = getattr(service_meta, "version_id", "UNKNOWN")
    request_id = getattr(context, "request_id", "UNKNOWN")

    logging.info(
        "invoked qualifier=%s resolved_version=%s request_id=%s",
        qualifier,
        version_id,
        request_id,
    )

    return json.dumps({
        "ok": True,
        "qualifier": qualifier,
        "resolvedVersion": version_id
    })
~~~

Đây là ví dụ cho **event-style function**, không phải handler HTTP/framework đầy đủ. Tên thuộc tính có thể khác theo runtime/language/FC API version; cần đối chiếu docs và test trên Console. Chỉ trả qualifier/version trong **sandbox**; production không nên công khai nội bộ release metadata nếu không cần.

### 11.2. Kỳ vọng quan sát

| Cách gọi | qualifier (minh họa) | resolved version |
| --- | --- | --- |
| Invoke trực tiếp LATEST | LATEST | LATEST |
| Invoke published version 11 | 11 | 11 |
| Alias PROD → version 11, no canary | PROD | 11 |
| Alias PROD 95% v11 / 5% v12 | PROD | 11 hoặc 12 |
| Sau promote PROD → version 12 | PROD | 12 |

Nếu người dùng gọi PROD mà log luôn có qualifier **LATEST**, cần kiểm tra route/trigger/SDK invocation thực sự. Ngược lại, log chỉ in tên alias PROD **không đủ** chứng minh candidate nhận 5%; phải xem resolved versionId.

### 11.3. Correlation và metric labels

Nên ghi **request ID, function name, qualifier, resolved versionId, release ID/commit**, thời gian xử lý, trạng thái và error code. Không đưa payload nhạy cảm, token, AccessKey hoặc thông tin khách hàng vào log chỉ để phân tích canary.

Nếu hệ thống monitoring không có nhãn version mặc định cho metric bạn cần, có thể bổ sung **custom metrics/log parsing** với giới hạn cardinality và chi phí phù hợp. Đảm bảo thống kê riêng version 11 và 12, tránh gộp chúng thành “PROD average”.

## 12. Trigger, custom domain và routing alias

Một alias chỉ ảnh hưởng các invocation **tham chiếu tới alias đó**. Trong FC, các trigger/service integrations có thể được cấu hình để trỏ version hoặc alias phù hợp.

### 12.1. HTTP trigger

Với HTTP function:
1. Tạo HTTP trigger theo khả năng FC.
2. Chọn **Version or Alias = PROD**, không để mặc định LATEST nếu production cần chính sách alias.
3. Chọn xác thực phù hợp (signature/JWT/bearer hoặc cơ chế được hỗ trợ); không để public unauthenticated chỉ vì demo dễ thử.
4. Xác minh request qua endpoint thực tế có resolved version tương ứng mapping PROD.
5. Sau khi đổi weight, kiểm tra logs/header và error rate theo version.

**Nếu HTTP trigger đang gắn version 11**, đổi PROD sang 12 có thể không thay route của trigger. Phải kiểm tra trường version/alias trong chính trigger.

### 12.2. Custom domain và path routing

FC cho phép custom domain map đường dẫn đến function và version/alias:

~~~text
https://api.example.invalid/orders/*   -> checkout-handler : PROD
https://api.example.invalid/media/*    -> image-handler    : PROD
https://api.example.invalid/internal/* -> admin-handler    : STAGE (chỉ sandbox)
~~~

**Đây là ví dụ logic**, không phải domain thật hay cấu hình hoàn chỉnh. Khi quản lý custom domain, phải kiểm tra từng path route đang trỏ đúng version/alias và chính sách auth/HTTPS. Không vô tình định tuyến public domain production tới STAGE hoặc LATEST.

### 12.3. OSS, EventBridge và time triggers

Function xử lý event từ OSS, EventBridge, MNS hoặc timer có thể được gắn trigger tới một version/alias theo khả năng tích hợp cụ thể. Tuy nhiên:
- Không phải mọi trigger đều có cùng giao diện hoặc semantics.
- Một số **one-way integrated triggers** được cấu hình ở **event source** thay vì FC Console.
- Trigger có thể có quyền invocation và async settings riêng.
- Khi publish version mới, trigger **không tự được snapshot**.

Trong release checklist, phải ghi lại:
- Event source (bucket, event type, topic, cron).
- Trigger ID/name.
- Qualifier/alias đang chọn.
- Cách retry, DLQ/destination và task mode.
- Quyền event source invoke function.
- Kết quả test event mới thực sự đi vào version nào.

### 12.4. Không tạo trigger trùng để làm canary một cách vô ý

Nếu tạo **hai trigger độc lập** cùng lắng nghe một loại event OSS chỉ để gọi version 11 và 12, có nguy cơ mỗi event được xử lý hai lần thay vì chia traffic 95/5. Điều đó khác weighted alias routing.

Nếu cần so sánh song song mà không side effect, phải xây kiến trúc **shadow/test copy** có idempotency và cô lập downstream; không coi trigger duplication là canary.

## 13. Invocation đồng bộ và bất đồng bộ khi đổi alias

Với **synchronous invocation**, caller thường chờ response trực tiếp. Với **asynchronous invocation**, FC có thể tiếp nhận một yêu cầu vào hàng đợi nội bộ rồi xử lý sau; request có thể được retry hoặc chuyển destination theo cấu hình.

### 13.1. So sánh về ngữ nghĩa release

| Vấn đề | Sync HTTP/API | Async/event/task |
| --- | --- | --- |
| Khi nào caller nhận kết quả? | Thường sau khi handler thực thi | Thường sau khi yêu cầu được chấp nhận, xử lý sau |
| Đường vào | HTTP trigger, SDK Invoke, custom domain | OSS/EventBridge/timer/async invoke và tích hợp khác |
| Cần trỏ đúng alias? | Có | Có, ở chính invocation/trigger/destination |
| Retrying | Caller/proxy có thể retry | FC/event source có thể retry theo cấu hình |
| Rủi ro duplicate side effect | Có nếu client retry | Đặc biệt cần lưu ý vì at-least-once/delivery semantics tùy nguồn |
| Quan sát | Latency/HTTP status + invocation metrics | Queue delay, task status, retry, DLQ/destination, eventual completion |
| Ảnh hưởng rollback | Lượt gọi mới theo routing mới | Không bảo đảm thay đổi số phận mọi công việc đã chờ/chạy |

**Điểm cốt lõi:** Khi sửa alias, hãy xác minh FC xử lý các request **mới** theo mapping mong muốn; đừng khẳng định mọi execution đã bắt đầu hoặc mọi event đã vào hàng đợi lập tức đổi version. Ngữ nghĩa gắn qualifier và thời điểm resolve version có thể phụ thuộc API/trigger/task type.

### 13.2. Các tác vụ đang chạy không tự bị undo

Giả sử version 12 đã xử lý 10.000 ảnh và ghi metadata sai trước khi operator rollback. Chuyển PROD về version 11 sẽ **không tự sửa** 10.000 record, không xóa message đã gửi và không đảo những transaction đã commit.

Cần cơ chế:
- Đánh dấu kết quả theo **release/version**.
- Lưu idempotency key và trạng thái xử lý.
- Có script/quy trình **reconcile/compensate** theo dữ liệu đã phát sinh.
- Có dead-letter/destination cho event không xử lý thành công.
- Giữ truy vết RequestID/TaskID và version thực thi.
- Không phát lại mù quáng event có side effect không idempotent.

### 13.3. Thông tin cấu hình bất đồng bộ nằm ngoài snapshot

Theo FC 3.0, **async task settings** không được lưu trong function version snapshot; những cài đặt này có thể được quản lý riêng theo function/alias/version theo khả năng dịch vụ. Trước release phải rà soát:

- Async invocation type và trạng thái task mode.
- Timeout/lifetime của request và retries.
- Success/failure destinations.
- Dead-letter hoặc failed event handling.
- Concurrency, rate limit và upstream backpressure.
- Quyền invoke destination của principal liên quan.
- Phạm vi alias/qualifier mà event source và destination thực sự dùng.

**Không dùng rollback code để coi là đã rollback một cấu hình retry/destination bị thay đổi độc lập.** Phải lưu thay đổi infrastructure/release policy song song với version.

### 13.4. Ví dụ OSS event xử lý ảnh

~~~mermaid
flowchart LR
    OSS["OSS object created"] --> TR["OSS / EventBridge trigger"]
    TR --> ALIAS["FC alias PROD"]
    ALIAS -->|"Stable"| V11["v11 resize"]
    ALIAS -->|"Canary"| V12["v12 resize"]
    V11 --> OUT["OSS output và metadata DB"]
    V12 --> OUT
    OUT --> EV["Downstream consumer"]
~~~

Nếu v12 ghi output với cùng object key mà v11 cũng có thể xử lý, cần chống race/overwrite và idempotency. Có thể thiết kế output key bao gồm source object version và transform version, hoặc dùng conditional write/DB uniqueness theo mô hình dữ liệu.

## 14. Tương thích database, object schema và event contract

Version và alias chỉ giải quyết **điểm routing code**, không tạo cơ sở dữ liệu riêng cho mỗi version. Trong giai đoạn canary, v11 và v12 thường cùng truy cập ApsaraDB RDS, OSS, các topics/queues và external APIs.

### 14.1. Quy tắc expand-and-contract cho schema

Khi thêm một field cần thiết cho v12:

1. **Expand:** thêm column/field mới nhưng vẫn tương thích với v11; giữ mặc định hoặc nullable theo yêu cầu nghiệp vụ.
2. **Deploy code tương thích:** v11 vẫn đọc được dữ liệu mà v12 sẽ ghi; v12 xử lý được dữ liệu cũ.
3. **Canary v12:** gửi 1–5% traffic, đo error và data consistency.
4. **Promote v12:** chuyển 100%, vẫn giữ khả năng rollback tạm thời.
5. **Contract:** chỉ bỏ column/field cũ khi không còn caller/version nào dùng và giai đoạn rollback đã khép lại.

~~~mermaid
flowchart TD
    DB0["Schema cũ"] --> EXPAND["Expand schema, chưa xóa field"]
    EXPAND --> BOTH["v11 và v12 dùng chung DB"]
    BOTH --> CANARY["Canary v12"]
    CANARY --> PROMOTE["Promote v12"]
    PROMOTE --> HOLD["Giữ schema tương thích trong cửa sổ rollback"]
    HOLD --> CONTRACT["Contract, xóa field cũ sau khi phê duyệt"]
~~~

### 14.2. Ví dụ event schema

Một phiên bản event hợp lý có thể dùng:

~~~json
{
  "eventType": "image.processed",
  "schemaVersion": 2,
  "eventId": "evt-7c29",
  "sourceObjectId": "object-133",
  "sourceObjectVersion": "v3",
  "transformVersion": "resize-v12",
  "status": "SUCCESS",
  "outputKey": "derived/object-133/v3/resize-v12.webp"
}
~~~

**Đây là payload ví dụ.** Consumer cũ cần có chiến lược chấp nhận field bổ sung hoặc router phân tách schema có chủ đích. Không thay tên field bắt buộc trong một lần phát hành chỉ dựa vào ý nghĩ “canary 5% sẽ an toàn”.

### 14.3. Idempotency khi retry

Một key nghiệp vụ có thể được tạo:

~~~text
idempotency_key =
  (source_bucket, source_object_key, source_object_version,
   transformation_type, desired_output_schema_version)
~~~

Thành phần nào tham gia key phụ thuộc ý nghĩa nghiệp vụ: nếu muốn xử lý cùng object bằng cả thuật toán v11 và v12 để so sánh, transformation version cần được cân nhắc. Nếu chỉ cần **một kết quả cuối được công bố**, không được cho hai version đồng thời ghi lên cùng đích một cách không kiểm soát.

**Thực thi idempotent** có thể dùng DB unique constraint, trạng thái xử lý với compare-and-swap, optimistic locking hoặc checkpoint. Không chỉ kiểm tra “đã tồn tại” rồi ghi vì hai invocations có thể đến cùng lúc.

### 14.4. External secrets và IAM là yếu tố sống

Một version snapshot có environment variables và execution role config tại lúc publish, nhưng **RAM role policy** hoặc secret được lookup runtime có thể bị thay bên ngoài. Đừng khẳng định version 11 chắc chắn có thể rollback nếu password cũ đã revoke hoặc VPC route bị xóa. Trước release cần kiểm tra **rollback version cùng phụ thuộc hiện tại**.

## 15. Warm capacity, cold start và các giới hạn scale theo alias

Function Compute có khả năng tự mở rộng instance, nhưng canary phải tính đến **cold start** và khác biệt cấu hình giữa hai version.

### 15.1. Vì sao candidate có thể chậm trong vài phút đầu?

Một published version mới chưa từng xử lý traffic có thể cần:
- Tạo môi trường thực thi.
- Tải code/layers hoặc container image.
- Khởi động runtime/handler, khởi tạo connection pool.
- Kết nối VPC/OSS/RDS và nạp cấu hình.
- Bắt đầu nhận invoke sau khi instance ready.

Một mẫu tải 1% thường tạo ít traffic hơn stable, nên candidate có thể **lạnh hơn**. Nếu so p99 của v12 trong 60 giây đầu với v11 đã warm, phải ghi rõ điều kiện thử nghiệm.

### 15.2. Cấu hình elasticity/minimum instances gắn alias

Theo tài liệu FC 3.0 2026, các **auto scaling/elasticity policies** được quản lý ở **alias level**, không nằm trong snapshot version. Tùy tính năng, có thể cấu hình **minimum instances** để giữ năng lực sẵn, giảm cold start cho các version được alias dùng.

Cần xác minh:
- Alias nào được gắn policy?
- Phiên bản major/canary nào có năng lực warm theo policy hiện tại?
- Có đủ quota/concurrency để candidate chạy?
- Giai đoạn 0%, 1%, 5% có chênh lệch cold start nhiều không?
- Chi phí minimum instances/provisioned capacity trong cửa sổ release?
- Chính sách khi promote hoặc rollback có cần cập nhật lại không?

**Không suy diễn rằng bật một minimum instance cho alias luôn làm ấm mỗi version trong canary theo tỷ lệ bạn mong muốn.** Đọc chi tiết behavior hiện hành và kiểm thử p95 cold start.

### 15.3. Thời gian phản hồi theo phiên bản

Một quan hệ minh họa:

\[
Latency_{\text{total}} \approx T_{\text{queue}}+T_{\text{cold-start}}+
T_{\text{handler}}+T_{\text{downstream}}
\]

Nếu v12 tăng CPU hoặc memory, chi phí/latency thay đổi dù chỉ nhận 5% request. Khi phân tích:
- So latency các request **warm** riêng với cold start.
- Theo dõi memory usage/GC, timeouts và instance concurrency.
- Kiểm tra RDS connection count khi FC scale nhanh.
- So throughput/error theo resolved version.
- Tính chi phí instance minimum nếu có.

### 15.4. Canary và downstream saturation

Một canary có 10% traffic nhưng tăng **mỗi invocation thêm 8 truy vấn DB** có thể tăng áp lực DB đáng kể. Không chỉ nhìn error rate ở FC; cần theo dõi downstream:

| Phụ thuộc | Chỉ số |
| --- | --- |
| RDS | QPS, connections, slow query, CPU/IOPS, lock wait |
| OSS | Request errors, latency, object consistency, bucket cost |
| EventBridge/MNS | Queue backlog, retries, DLQ, consumer lag |
| VPC/network | Connection errors, timeout, bandwidth |
| KMS/Secrets Manager | Token/access errors, API rate/quota và latency |

## 16. Quan sát version-specific SLO và thiết kế alarm

Một release chỉ được coi là an toàn khi có **định nghĩa rõ điều gì sẽ khiến dừng hoặc quay lại**. Dashboard tổng hợp cho alias PROD có thể che lỗi nếu stable chiếm 95% và candidate chỉ 5%.

### 16.1. Metric bắt buộc

| Metric | Tại sao cần? | Cách phân tách |
| --- | --- | --- |
| Invocations | Biết candidate thực sự được gọi | Major/canary resolved version |
| Error rate | Đánh giá logic và platform errors | Theo version; không gộp PROD |
| Handler exceptions | Lỗi code, dependencies | Theo version + error type |
| Duration p50/p95/p99 | Phát hiện latency regression | Theo version + warm/cold nếu có |
| Cold start duration/count | Candidate mới có thể thiếu warm capacity | Theo version |
| Timeouts / throttles | Quota/concurrency/network | Theo version/alias/region |
| Memory/CPU utilization | Candidate có thể dùng resources khác | Theo version/instance |
| Async retries / DLQ | Lỗi có thể xuất hiện sau request ban đầu | Theo task/trigger/version |
| Business correctness | Đúng output, đúng đơn hàng, đúng checksum | Theo release ID |
| Downstream saturation | RDS/OSS/queue chung có thể nghẽn | Theo dependency |
| Cost | Tăng runtime, minimum instances, logs | Theo release/window nếu có |

Không phải mọi metric đều có nhãn version sẵn. Có thể cần **structured logs, Tracing Analysis hoặc custom metrics**; tên và tính năng phải kiểm tra trong Function Compute/CloudMonitor hiện hành.

### 16.2. Bảng kiểm tra giả lập

| Thời điểm | Canary weight | v11 error rate | v12 error rate | v12 p95 | Quyết định |
| --- | ---: | ---: | ---: | ---: | --- |
| 10:00 | 0% | 0,1% | chưa có data | chưa có | Direct smoke |
| 10:15 | 1% | 0,1% | 0,1% | 210 ms | Tiếp tục nếu đủ mẫu |
| 10:45 | 5% | 0,1% | 0,2% | 225 ms | Quan sát thêm |
| 11:15 | 10% | 0,1% | 2,5% | 780 ms | **Rollback** |
| 11:20 | 0% | 0,1% | theo request còn lại | theo request còn lại | Xác minh routing |

Đây là **số giả lập**, không phải dữ liệu giám sát của Alibaba Cloud.

### 16.3. Phát hiện sai số do Simpson's paradox

Nếu v11 nhận 95.000 request với tỷ lệ lỗi 0,1% và v12 nhận 5.000 request với tỷ lệ lỗi 3%, thì tổng lỗi:

\[
Failures_{\text{stable}}=95.000\times0,001=95
\]

\[
Failures_{\text{canary}}=5.000\times0,03=150
\]

\[
ErrorRate_{\text{PROD}}=
\frac{95+150}{100.000}=0,245\%
\]

Dashboard tổng ở mức 0,245% có thể chưa vượt một alarm đặt quá rộng, trong khi candidate lỗi **3%**. Do đó cần **gate theo resolved version** và so với baseline.

### 16.4. Mẫu nhỏ và tỷ lệ lỗi thấp

Khi ở bước 1%, candidate chỉ có 30 invocation và không có lỗi, không thể kết luận “tỷ lệ lỗi đúng bằng 0” trong population. Hãy chờ đủ sample, mở rộng synthetic tests hoặc chuyển weight có kiểm soát, tùy mức rủi ro.

Đừng lấy p99 từ vài chục request làm chứng cứ duy nhất. Với xử lý giao dịch nhạy cảm, cần business-level assertions và kiểm tra các trường hợp hiếm theo test suite thay vì chỉ trông vào thống kê canary.

## 17. CI/CD và quy tắc phân quyền phát hành

Một pipeline an toàn cần tách người **build/publish version** khỏi quyền **mở traffic PROD** nếu yêu cầu kiểm soát thay đổi.

### 17.1. Các giai đoạn CI/CD

~~~mermaid
flowchart TD
    C["Commit + code review"] --> B["Build artifact, scan, test"]
    B --> D["Deploy LATEST sandbox/function mục tiêu"]
    D --> T["Integration + contract + security test"]
    T --> P["Publish immutable version"]
    P --> S["Direct smoke test version ID"]
    S --> APP{"Approval + observability ready?"}
    APP -->|No| STOP["Giữ PROD ở stable"]
    APP -->|Yes| CAN["Update PROD canary weight 1%"]
    CAN --> MON["SLO + dependency + cost gate"]
    MON --> DEC{"Pass?"}
    DEC -->|No| RB["Rollback PROD, incident record"]
    DEC -->|Yes| NEXT["Nâng weight từng nấc"]
    NEXT --> FIN["Promote stable 100%"]
    FIN --> POST["Post-release monitoring và cleanup"]
~~~

### 17.2. Release manifest nội bộ

~~~yaml
# ĐẶC TẢ RELEASE NỘI BỘ, KHÔNG PHẢI YAML IMPORT VÀO FUNCTION COMPUTE.
release_id: "2026-11-29-checkout-042"
function: checkout-handler
region: "configured-region"
artifact:
  git_commit: "example-commit-sha"
  image_or_code_digest: "sha256:example-digest-from-pipeline"
versions:
  stable: "11"
  candidate: "12"
alias:
  name: PROD
  major: "11"
  canary: "12"
  canary_weight_percent: 5
gates:
  security_scan: pass
  integration: pass
  schema_backward_compatible: true
  downstream_capacity_reviewed: true
rollback:
  alias_major: "11"
  disable_canary: true
  data_compensation_runbook: "runbook-ref"
approval:
  owner: "team-platform"
  change_ticket: "change-ref"
~~~

Digest/commit trong ví dụ là placeholder, không phải hash hợp lệ. Release manifest có thể được lưu ở hệ thống CI/CD để audit và rollback, nhưng **không chứa mật khẩu, AccessKey hoặc event payload riêng tư**.

### 17.3. Ghi nhận trạng thái alias trước khi sửa

Một pipeline release nên làm:

1. **Read current alias mapping** và ghi snapshot version/weight.
2. Xác minh mapping vẫn là trạng thái kỳ vọng (không có release khác đang làm).
3. Có cơ chế **serialize/release lock**, optimistic concurrency hoặc compare-and-swap nếu API/controller hỗ trợ; tránh hai pipeline cùng update PROD.
4. Thay weight bằng một thao tác được quyền cho phép.
5. **Read back alias** sau update, xác minh major/canary/weight.
6. Kiểm tra thực tế resolved version từ invocation.
7. Ghi audit, release ID, thời điểm, operator và kết quả gate.

Nếu hai nhóm cùng cập nhật alias PROD, pipeline B có thể ghi đè mapping của pipeline A. Không chỉ kiểm tra lần đầu rồi xem alias như đối tượng không thay đổi trong suốt release.

### 17.4. Phân quyền RAM tối thiểu

Tách các vai trò:

| Vai trò | Quyền phù hợp | Không cần mặc định |
| --- | --- | --- |
| Developer | Deploy/test ở môi trường dev/sandbox | Sửa PROD alias production |
| CI publisher | Publish version đã được duyệt | Update production alias nếu chưa qua gate |
| Release controller | Đọc version/alias, update alias được ủy quyền | Xóa mọi function hoặc đổi RAM toàn account |
| Operator on-call | Xem metrics/logs và thực hiện rollback theo runbook | Truy cập plaintext secrets không cần thiết |
| Security/auditor | Xem audit policy/release metadata | Tự chỉnh routing production |

Tên RAM action/resource chính xác phụ thuộc **FC 3.0 OpenAPI và IAM policy**; phải đối chiếu docs. Không cấp wildcard **fc:* / Resource:** chỉ để sửa lỗi Unauthorized trong release pipeline.

### 17.5. IaC và drift

Function code/config, alias, triggers, custom domain và async settings nên được quản lý với công cụ IaC/Serverless Devs/CI được hỗ trợ. Nếu nhân viên sửa alias trên Console khi incident rồi quên cập nhật source of truth, pipeline sau có thể đưa traffic trở lại version lỗi.

Một runbook phải quy định:
- Khi incident có thể override IaC state không?
- Ai reconcile source sau rollback?
- Hệ thống nào là source of truth cho PROD alias?
- Có cảnh báo alias mapping drift không?
- Cơ chế ngăn tự động re-promote candidate đã fail?

## 18. Rollback: nhanh về routing, không tự đảo dữ liệu

Rollback lý tưởng là **chuyển alias PROD trở lại major version trước** và **bỏ canary**.

~~~mermaid
flowchart LR
    T["PROD: v11 major + v12 10%"] --> BAD["Error gate fail"]
    BAD --> R["Update PROD: v11 100%, no canary"]
    R --> CHECK["Readback alias + invoke PROD + verify resolvedVersion"]
    CHECK --> MON["Monitor new requests, active tasks và downstream"]
    MON --> FIX["Fix LATEST, publish v13 thay vì sửa v12"]
~~~

### 18.1. Các bước rollback thực tế

1. Xác nhận có lỗi/gate fail hoặc chỉ thị incident commander.
2. Dừng pipeline tăng canary weight; đặt khóa release để tránh bị ghi đè.
3. Đọc alias PROD hiện tại, xác minh v11 là bản ổn định gần nhất.
4. Update alias cho **v11 là major 100%, canary disabled**.
5. Readback alias ngay sau update.
6. Invoke vài request **qua PROD** và kiểm tra resolved version.
7. Đối chiếu metrics/lỗi tại new traffic, giám sát tasks đang chạy và event retries.
8. Đánh giá side effects đã xảy ra, dọn orphan hoặc bù dữ liệu theo runbook.
9. Giữ v12 để điều tra; tạo v13 nếu sửa code cần phát hành lại.
10. Ghi audit, RCA và tiêu chí cho phép thử lại.

### 18.2. Điều gì không được rollback?

| Thành phần | Đổi alias có hoàn nguyên? |
| --- | --- |
| Code dùng cho **new alias invocations** | Có thể chuyển về published version cũ |
| Invocations đã chạy xong | **Không** |
| DB migrations và dữ liệu đã ghi | **Không** |
| OSS object đã bị ghi đè/xóa | **Không** |
| Message đã publish | **Không** |
| IAM/RAM policy bên ngoài version | **Không mặc định** |
| Custom domain route đang trỏ version trực tiếp | **Không** |
| Trigger/async config chỉnh độc lập | **Không** |
| Third-party side effects, thanh toán | **Không** |
| Tác vụ đang xử lý/đã queue | **Không bảo đảm** |

### 18.3. Rủi ro khi xóa version cũ

Theo tài liệu FC 3.0, không nên xóa một version còn được alias hoặc trigger tham chiếu. Xóa version không đồng nghĩa xóa mọi reference; alias trỏ tới version đã xóa có thể trả lỗi. Cần thực hiện kiểm tra dependency và giữ **retention window cho rollback**.

Gợi ý giữ một tập các version gần nhất và giữ tối thiểu stable version đã phát hành trong khoảng thời gian theo SLO, nhưng số lượng giữ lại phải theo chính sách tổ chức và giới hạn dịch vụ.

### 18.4. Version cũ có thể không còn vận hành được

Nếu v11 yêu cầu:
- Database column đã xóa.
- Secret/token đã bị thu hồi.
- Layer/image artifact đã bị dọn.
- IAM role bị chỉnh quyền.
- External API đã ngừng hỗ trợ.

thì alias quay về v11 không đảm bảo chức năng. **Rollback readiness** phải được kiểm tra trong release gate bằng dữ liệu và dependency hiện tại.

## 19. Chi phí của canary, version và alias

Alias và published versions giúp kiểm soát routing, nhưng phát hành có thể tạo chi phí thông qua:

- Function invocations và compute duration.
- Instance specifications, concurrency và minimum/reserved capacity theo chính sách.
- Log Service SLS hoặc hệ thống quan sát, tracing và custom metrics.
- Network egress, VPC/NAT và các dịch vụ downstream.
- OSS, RDS, MNS/EventBridge request hoặc data transfer.
- Storage/code artifacts/images và retention theo khả năng tính phí.
- CI/CD test invocations và canary tests.

**Không khẳng định tạo alias tự tính phí hoặc miễn phí mọi thứ**; cần tra bảng giá Function Compute hiện hành theo region, loại instance và mô hình usage.

### 19.1. Một công thức ước lượng compute

Giả sử:
- Tổng 100.000 invocations trong một thời kỳ.
- Stable nhận 95%, candidate 5%.
- Stable tính toán trung bình **250 ms**, candidate **400 ms**.
- Cả hai dùng cùng cấu hình bộ nhớ giả định.

Tổng invocation seconds:

\[
I_{\text{stable}}=100.000\times0,95\times0,25=23.750\ \text{s}
\]

\[
I_{\text{canary}}=100.000\times0,05\times0,40=2.000\ \text{s}
\]

\[
I_{\text{total}}=25.750\ \text{invocation-seconds}
\]

Nếu tất cả dùng stable 250 ms:

\[
I_{\text{baseline}}=100.000\times0,25=25.000\ \text{invocation-seconds}
\]

Canary làm tăng khoảng **750 invocation-seconds** trong mô hình đơn giản này. **Đây không phải chi phí tiền thật**: giá còn phụ thuộc GB-seconds/CPU, loại instance, minimum instances, request fees, discounts, logs, network và các quy tắc sản phẩm.

### 19.2. Chi phí thất bại cũng quan trọng

Một candidate 5% traffic nhưng ghi sai object hoặc gây retry 10 lần có thể tốn nhiều hơn mức compute tăng. Khi đánh giá cost, nên tính:
- Retry multiplier và duplicate operations.
- Reconciliation/compensation expense.
- DB/OSS downstream request growth.
- Error-induced customer/support cost.
- Provisioned warm capacity còn giữ sau khi rollback.
- Testing synthetic traffic và logging.

## 20. Bảo mật khi phát hành Function Compute

Version/alias thường là **control plane** quan trọng: ai có quyền đổi alias PROD có thể chuyển toàn bộ production traffic sang artifact không được review.

### 20.1. Các lớp kiểm soát

1. **RAM permissions** tối thiểu để publish version và update alias.
2. **Approval + audit** khi đổi alias PROD và trigger.
3. **Artifact integrity**: build reproducible, checksums/signatures, SBOM và scan.
4. **Environment/secrets**: không log AccessKey, không nhúng secret vào source.
5. **Execution role**: chỉ cấp quyền OSS/RDS/API cần thiết cho function.
6. **Ingress authentication**: HTTP trigger/custom domain phải có auth phù hợp.
7. **Network/VPC**: function có đường tới RDS/OSS/secret manager qua kết nối được phép.
8. **Side-effect protection**: DB permissions, OSS prefix, event deduplication.
9. **Rollback controls**: chỉ owner/on-call được quyền sửa mapping khẩn cấp.
10. **Post-release audit**: xác nhận hiện trạng routing, principal thao tác và config drift.

### 20.2. Rò rỉ qua header/log

Một header chứa resolved version không phải secret nhưng có thể lộ thông tin triển khai. Nếu không cần client biết, hãy dùng tracing/log nội bộ thay vì trả metadata version cho public API.

Không ghi:
- Credentials, authorization headers.
- Dữ liệu người dùng hoặc payload nhạy cảm đầy đủ.
- Pre-signed OSS URLs còn hiệu lực.
- Personal identifiers không cần thiết cho release metrics.

Nên ghi request ID, release ID, qualifier, versionId, latency, error class và một correlation ID được quản trị.

### 20.3. Canary và quyền IAM khác nhau

Vì role/permissions có thể thuộc version snapshot, major và canary có thể dùng **role config khác nhau**. Một canary có thể:
- Bị 403 khi đọc OSS.
- Ghi được sang bucket/prefix không mong muốn.
- Không truy cập được RDS vì VPC/SG sai.
- Gọi thêm external API không được duyệt.

Thử quyền trên **candidate version thực tế** trước khi chuyển traffic. Không cấp RAM wildcard để làm canary pass nhanh.

## 21. Bài thực hành A: publish version và chuyển alias không canary

**Điều kiện:** Tài khoản sandbox đã bật FC, có quyền tạo/test function và version/alias; không có trigger production hoặc dữ liệu quan trọng. Nếu không có sandbox, thực hiện bài bằng **mô phỏng cấu hình và bảng trạng thái**, ghi rõ chưa chạy Cloud.

### 21.1. Chuẩn bị function demo

Tạo một Python event function chỉ trả:
- Trạng thái thành công.
- Một nhãn behavior/test release.
- Qualifier/versionId từ context nếu runtime hỗ trợ.

Không kết nối database thật hoặc ghi object production. Một handler minh họa:

~~~python
import json

MESSAGE = "hello-v1"

def handler(event, context):
    service = getattr(context, "service", None)
    return json.dumps({
        "message": MESSAGE,
        "qualifier": getattr(service, "qualifier", "UNKNOWN"),
        "version": getattr(service, "version_id", "UNKNOWN")
    })
~~~

Nếu FC runtime/SDK context dùng thuộc tính khác, phải tra tài liệu và điều chỉnh. Không trả các giá trị này từ endpoint production công khai nếu không cần thiết.

### 21.2. Các bước

1. Tạo function **release-sandbox** theo hướng dẫn FC 3.0.
2. Deploy code **MESSAGE = hello-v1** lên LATEST, Test Function và xem log.
3. Publish version mới; ghi số được cấp **v1** (số thực do FC quyết định).
4. Tạo alias **PROD** trỏ major version v1, không bật canary.
5. Invoke alias PROD, xác minh resolved version là v1.
6. Chỉnh LATEST thành **MESSAGE = hello-v2**, test LATEST.
7. Publish version mới v2; invoke trực tiếp v2.
8. Xác minh alias PROD **vẫn trỏ v1** cho tới khi bạn chủ động sửa.
9. Sửa alias PROD major thành v2, không bật canary.
10. Invoke PROD và xác minh version v2, ghi nhật ký thao tác.
11. Rollback PROD major về v1, xác minh kết quả.
12. Không xóa v1 trước khi hoàn tất bài và kiểm tra rollback.

### 21.3. Bảng quan sát

| Bước | LATEST | Published versions | Alias PROD | Invoked version qua PROD |
| --- | --- | --- | --- | --- |
| Sau publish v1 | hello-v1 | v1 | chưa có | — |
| Sau tạo PROD | hello-v1 | v1 | v1 | v1 |
| Sau chỉnh LATEST | hello-v2 | v1 | v1 | v1 |
| Sau publish v2 | hello-v2 | v1, v2 | v1 | v1 |
| Sau promote | hello-v2 | v1, v2 | v2 | v2 |
| Sau rollback | hello-v2 | v1, v2 | v1 | v1 |

Bảng này mô tả **logic kỳ vọng**, không phải bản đo từ một tài khoản Alibaba Cloud.

## 22. Bài thực hành B: canary theo trọng số và rollback

Tiếp tục từ bài A. Giả định v1 hoạt động tốt, v2 có thể lỗi với một nhóm payload.

### 22.1. Tạo phiên bản ứng viên có lỗi kiểm soát

Trên **LATEST sandbox**, có thể sửa handler để:
- Trả lỗi với event chứa trường **simulateFailure: true**.
- Trả thành công cho những payload khác.
- Ghi versionId vào log được phép.

Không gửi event độc hại hoặc cố tình tạo loop vô hạn; cần bảo vệ cost/quota và tránh làm ảnh hưởng chức năng khác.

Ví dụ logic:

~~~python
import json

def handler(event, context):
    payload = json.loads(event.decode("utf-8")) if isinstance(event, bytes) else event
    if payload.get("simulateFailure") is True:
        raise RuntimeError("Sandbox controlled canary failure")

    service = getattr(context, "service", None)
    return json.dumps({
        "status": "ok",
        "resolvedVersion": getattr(service, "version_id", "UNKNOWN")
    })
~~~

Đoạn code minh họa cho payload dict/JSON hợp lệ, không bao quát mọi dạng event/SDK. Chỉ dùng sandbox; không deploy lỗi có chủ đích lên function production.

### 22.2. Chuyển traffic

1. Publish candidate version mới, ví dụ v3, sau khi test trực tiếp.
2. Kiểm tra PROD major v1 và không có canary trước khi sửa.
3. Mở Manage Aliases → PROD → Modify.
4. Chọn **Canary Release Version = v3**, **Weight = 5%**, giữ major v1.
5. Đọc lại cấu hình alias, bảo đảm 95/5.
6. Gửi một số request test **qua alias PROD**; ghi resolved version (không chỉ qualifier).
7. Phân tích số lần vào v1/v3. Không yêu cầu đúng 95/5 ở một tập request nhỏ.
8. Gửi một tỷ lệ payload simulateFailure trong sandbox; quan sát error theo version.
9. Khi gate fail, **disable canary** và đưa PROD về v1 100%.
10. Invoke qua PROD lần nữa, xác minh không còn request mới được route vào candidate sau khi cấu hình có hiệu lực.
11. Ghi request IDs, alias mapping trước/sau, quyết định rollback và thời gian khôi phục.
12. Dọn tài nguyên sandbox khi không cần, giữ versions theo chính sách thực hành.

### 22.3. Thí nghiệm thống kê

Giả sử thực hiện 2.000 invocations ở weight 5%; kỳ vọng khoảng **100** lượt vào candidate. Thực tế có thể khác. Hãy báo:
- Tổng invocation.
- Số vào từng resolved version.
- Candidate share quan sát.
- Lỗi riêng của candidate.
- p50/p95 candidate và stable nếu đủ dữ liệu.
- Time from rollback request đến alias readback thành công.
- Số in-flight/async tasks còn cần xử lý.

Không đo rồi kết luận “có đúng 5% user được canary” nếu chỉ đếm invocations.

## 23. Bài thực hành C: trigger và HTTP route phải gọi alias

### 23.1. HTTP trigger

1. Tạo HTTP trigger **trong sandbox** với hình thức auth phù hợp.
2. Gắn trigger tới **alias PROD** thay vì LATEST.
3. Nếu dùng custom domain, trỏ path test tới function + alias PROD.
4. Gọi endpoint được phép và kiểm tra versionId qua log/header nội bộ.
5. Đổi alias PROD (v1 → v2) và xác minh **không phải sửa URL client**.
6. Thử một route cố ý trỏ version v1 trực tiếp để thấy chỉnh PROD không ảnh hưởng nó.
7. Khôi phục cấu hình đúng và ghi chú những entry points khác phải rà soát.

### 23.2. OSS/EventBridge trigger

1. Tạo bucket/prefix sandbox hoặc một event source test.
2. Tạo trigger phù hợp, chọn **Version/Alias = PROD** khi chức năng hỗ trợ.
3. Phát **một event test** duy nhất, có idempotency key.
4. Kiểm tra resolved version và kết quả xử lý.
5. Bật canary 5% và phát nhiều events có kiểm soát.
6. Xác minh retry/destination/task settings độc lập với version snapshot.
7. Không tạo trigger trùng trên cùng event source với hai versions nếu không chủ ý muốn fan-out.
8. Xử lý cleanup và log/anomaly đúng chính sách.

### 23.3. Checklist test negative

| Test | Kỳ vọng |
| --- | --- |
| HTTP trigger trỏ LATEST | Thay alias không làm đường gọi đó chuyển theo PROD |
| Direct Invoke version v1 | Luôn dùng v1 bất kể PROD mapping |
| PROD alias có 5% canary | Có thể thấy v1/v2 trong logs khi đủ sample |
| Candidate IAM sai | Error ở candidate version, không được chữa bằng admin wildcard |
| Candidate DB migration không tương thích | Ngừng release, không thử thêm weight |
| Alias rollback | New alias invocations trở lại stable |
| Async queued work | Có thể còn active/retry; cần reconcile |
| Xóa version đang được reference | Cần từ chối thao tác theo quy trình retention/review |
| Custom domain path trỏ version trực tiếp | Không bị ảnh hưởng bởi PROD |
| Canaries 0 sample | Chưa chứng minh routing hay chất lượng |

## 24. Case study: phát hành function xử lý ảnh từ OSS

### 24.1. Kiến trúc và yêu cầu

Một nền tảng thương mại điện tử chạy trên Alibaba Cloud:

- Người dùng upload ảnh sản phẩm lên **OSS**.
- Sự kiện object mới được đưa tới **Function Compute**.
- Function resize, tạo thumbnail, ghi output về OSS.
- Metadata trong **ApsaraDB RDS** chỉ đánh dấu READY sau khi output hợp lệ.
- Dashboard yêu cầu 99,9% ảnh hợp lệ được xử lý đúng trong thời gian mục tiêu.
- Nhóm phát triển muốn thay thư viện resize không ngừng dịch vụ.

~~~mermaid
flowchart TD
    USER["User upload ảnh"] --> OSS["OSS source bucket"]
    OSS --> EVENT["Event trigger"]
    EVENT --> PROD["FC alias PROD"]
    PROD -->|"Stable major"| V7["Version 7"]
    PROD -->|"Canary 5%"| V8["Version 8"]
    V7 --> OUT["OSS output"]
    V8 --> OUT
    OUT --> RDS["RDS metadata/status"]
    RDS --> API["Spring Boot API đọc status"]
~~~

### 24.2. Rủi ro đặc thù

1. Version 8 có thể tạo ảnh sai format nhưng vẫn trả 200.
2. Event có thể retry; hai executions trùng key có thể ghi đè output.
3. Một ảnh hỏng có thể làm handler hết memory.
4. Schema metadata thay đổi có thể làm API dùng v7/v8 gặp vấn đề.
5. V8 cần thêm quyền truy cập OSS prefix mà v7 không cần.
6. Rollback không xóa thumbnail sai đã được tạo.
7. Nếu API dùng cache/CDN, người dùng có thể vẫn thấy bản sai sau rollback.

### 24.3. Thiết kế phát hành

- Giữ v7 làm stable, publish v8 sau test 100+ mẫu ảnh đa dạng.
- V8 ghi output vào key riêng hoặc tạm, gắn sourceVersion/transformVersion.
- DB dùng unique constraint cho operation ID để chống side effect trùng.
- Canary v8 ở 1%, đo checksum/dimensions/format và tỷ lệ lỗi.
- Tăng 5→10→25→50% khi đủ sample và QA ảnh đạt.
- Khi p95 hoặc business correctness fail, disable canary, giữ v7.
- Chạy reconciliation job tìm output v8 bị lỗi và regenerate bằng logic đúng.
- Sau promote, giữ v7 trong cửa sổ rollback và không contract schema quá sớm.

**Kết luận case:** Với workload xử lý object, chất lượng kết quả và tính idempotent quan trọng ngang với HTTP error/latency. Một canary có 0 exceptions vẫn có thể tạo dữ liệu sai.

## 25. Troubleshooting về version và alias

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
| --- | --- | --- |
| Publish version không thực hiện | LATEST chưa có thay đổi so với version đã publish; permission thiếu | Kiểm tra diff/code/config và RAM |
| Published version có code cũ | Đã publish trước khi deploy LATEST hoặc nhầm region/function | Xem version snapshot và release log |
| Update PROD nhưng request vẫn v1 | Trigger/custom domain/direct invoke trỏ version cụ thể hoặc LATEST | Kiểm tra qualifier từng đường vào |
| Canary 5% nhưng chỉ thấy v1 | Mẫu nhỏ, không có traffic qua alias, metric gộp | Kiểm tra alias readback, resolved version, sample |
| Canary nhận tỷ lệ không chính xác tức thì | Trọng số xác suất, cửa sổ ngắn, retries | Quan sát đủ sample và per-invocation logs |
| Alias chỉ có v1 sau khi publish v2 | Publish không tự sửa alias | Cấu hình alias major/canary có chủ đích |
| V2 log qualifier PROD nhưng tưởng đang v1 | Chỉ ghi qualifier, không ghi resolved versionId | Bổ sung resolved version log/header |
| New version không có trigger | Trigger không nằm trong version snapshot | Gắn đúng alias/version |
| Custom domain vẫn chạy LATEST | Path route ánh xạ sai | Review route version/alias |
| Rollback nhưng lỗi DB còn | Schema/side effects không tự rollback | Reconcile data/migration |
| Version cũ lỗi sau rollback | Secret/RAM/VPC/external dependency thay đổi | Test rollback readiness |
| Async tasks vẫn xử lý v2 | Công việc đã queue/started, qualifier semantics | Xem task status, retry/destination |
| Candidate p99 tăng | Cold start, CPU/memory, VPC init, downstream | So warm/cold + resource config |
| Candidate 403 OSS | Execution role/policy không phù hợp | Xem version snapshot role và RAM |
| FC bị throttled khi tăng canary | Concurrency/quota/elasticity policy | Review alias policy và quota |
| Không xóa được version | Alias/trigger references hoặc legacy FC 2.0 migrated object | Tra dependency và compatibility |
| Xóa version làm PROD lỗi | Alias còn trỏ version đã xóa | Phục hồi mapping và retention policy |
| Hai pipelines tranh alias | Không serialize releases | Lock/optimistic concurrency và audit |
| Monitor không tách version | Log/metric thiếu resolved version | Structured logs và custom dashboard |

### 25.1. Sơ đồ khoanh vùng

~~~mermaid
flowchart TD
    A["Lỗi sau phát hành FC"] --> B{"Request có vào đúng alias PROD?"}
    B -->|Không| C["Kiểm tra trigger, custom domain, SDK qualifier"]
    B -->|Có| D{"Resolved version đúng kỳ vọng?"}
    D -->|Không| E["Readback alias major/canary/weight, pipeline drift"]
    D -->|Có| F{"Lỗi code/latency/side effects?"}
    F -->|Code| G["Rollback alias, logs stack trace và test"]
    F -->|Performance| H["Cold start, instance concurrency, downstream"]
    F -->|Data| I["Halt release, reconcile DB/OSS/events"]
    G --> J["Validate new requests + audit"]
    H --> J
    I --> J
~~~

Không chữa mọi lỗi bằng tăng memory hay cấp RAM wildcard. Hãy tìm đúng đường vào, resolved version, snapshot config và dependency.

## 26. Các bài tập suy luận

### 26.1. Bài A — Version đã publish nhưng khách hàng vẫn dùng code mới nhất

Nhóm vận hành publish version 8, tạo alias PROD trỏ version 7. Nhưng HTTP trigger production vẫn trỏ LATEST; sau khi developer deploy LATEST, người dùng thấy tính năng chưa được phê duyệt.

**Câu hỏi:** Vì sao alias không bảo vệ? **Gợi ý:** Request không đi qua PROD; phải chuyển trigger/custom domain tới alias và kiểm tra lại qualifier.

### 26.2. Bài B — Canary 5% có 100 invocation, không lỗi

Bạn thấy 100 candidate requests không có lỗi và muốn promote 100%.

**Gợi ý:** Mẫu nhỏ không chứng minh an toàn; xét confidence, payload coverage, p95/p99, business correctness, downstream saturation, concurrency/cold start và thời gian theo dõi.

### 26.3. Bài C — Rollback code nhưng dữ liệu vẫn hỏng

V8 tạo object sai và ghi metadata READY. Khi đổi alias về v7, lỗi tiếp tục thấy ở những ảnh đã xử lý.

**Gợi ý:** Rollback chỉ đổi code cho lời gọi mới; cần quarantine/repair output v8, replay idempotent, invalidate cache và rà soát DB.

### 26.4. Bài D — Sau promote, không thể rollback về v7

DB migration đã xóa một field v7 đang đọc.

**Gợi ý:** Thiết kế expand-contract, giữ schema tương thích trong cửa sổ rollback, test version cũ trước khi nâng alias.

### 26.5. Bài E — Triggers bị nhân đôi

Developer tạo trigger OSS mới gọi v8 trong khi trigger cũ gọi v7, rồi nghĩ đó là canary 50/50.

**Gợi ý:** Nếu cả hai triggers cùng nhận mọi event, công việc có thể xử lý gấp đôi. Dùng một đường trigger trỏ alias weighted nếu tích hợp hỗ trợ hoặc thiết kế router có chủ đích.

### 26.6. Bài F — Candidate chậm do cold start

V8 có error rate 0%, nhưng p95 cao hơn v7 lúc chỉ nhận 1%.

**Gợi ý:** Phân biệt cold/warm, so bootstrap dependencies, test đủ sample, xem minimum instances/elasticity alias config, không vội kết luận chỉ do code regression.

### 26.7. Bài G — Alias được update hai lần

Pipeline A chuyển PROD v7→v8 5%; pipeline B lập tức chuyển PROD v7→v9 10%.

**Gợi ý:** Có cạnh tranh release; cần lock/approval/expected-state check, audit và rollback theo version thực tế, không suy từ ý định của pipeline A.

## 27. Checklist trước và sau release production

- [ ] Đúng FC 3.0 function, region, account và environment.
- [ ] LATEST có code/config đã kiểm thử; không để production invoke LATEST ngoài ý định.
- [ ] Published version mới immutable, ghi số, commit SHA, artifact digest và config diff.
- [ ] Runtime, layers, environment, VPC, storage, RAM role của candidate được xác nhận.
- [ ] Triggers và async task settings được kiểm tra **riêng** vì không nằm trong snapshot.
- [ ] HTTP trigger/custom domain/event source/SDK invoke đúng alias PROD.
- [ ] PROD major/canary/weight trước release được lưu làm rollback target.
- [ ] Candidate được test trực tiếp theo version trước khi nhận traffic.
- [ ] Đã kiểm tra database/schema/event/OSS backward compatibility.
- [ ] Event processing có idempotency và lộ trình bù dữ liệu nếu có side effects.
- [ ] Có quyền RAM tối thiểu cho publisher và release controller, có approval/audit.
- [ ] Có canary weights, thời gian quan sát và sample-size gate phù hợp.
- [ ] Metrics/logs/traces phân tách qualifier **và resolved versionId**.
- [ ] Dashboard theo dõi candidate error/timeout/p95/p99/cold start, không chỉ tổng PROD.
- [ ] Có downstream alerts cho RDS, OSS, EventBridge/MNS và chi phí.
- [ ] Alias elasticity/minimum instance policies và quotas được xem xét.
- [ ] Có cơ chế dừng tăng weight khi phát hiện lỗi.
- [ ] Rollback có thể đưa PROD về stable 100%, disable canary và readback.
- [ ] On-call biết rằng in-flight/queued tasks và side effects không tự đảo lại.
- [ ] Published stable version còn tồn tại và vẫn tương thích dependencies hiện tại.
- [ ] Không có pipeline khác tự promote candidate fail sau rollback.
- [ ] Post-release quan sát đủ lâu và ghi kết quả release.
- [ ] Version retention và cleanup không xóa alias/trigger target còn dùng.
- [ ] Có review tác động chi phí FC, logs, minimum instances, network và downstream.

## 28. Tài liệu chính thức và ghi chú phiên bản

Các hướng dẫn Alibaba Cloud dưới đây đã được đối chiếu cho **Function Compute 3.0**, với mốc cập nhật ghi nhận trong tài liệu năm 2026. Khi thao tác Console/API, nên kiểm tra lần nữa bản mới nhất theo account, region và sản phẩm:

1. [Manage versions](https://www.alibabacloud.com/help/en/functioncompute/manage-versions) — published version immutable, phạm vi snapshot, triggers/async settings ngoài snapshot, lưu ý xóa version.
2. [Manage aliases](https://www.alibabacloud.com/help/en/functioncompute/manage-aliases) — major version, canary release version, weight, rollback và các cấu hình gắn alias.
3. [Use versions and aliases to implement canary release](https://www.alibabacloud.com/help/en/functioncompute/use-versions-and-aliases-to-implement-canary-release) — quy trình kiểm thử LATEST, publish version, canary, qualifier/versionId và synchronous response header.
4. [Function Compute 3.0 vs 2.0 compatibility](https://www.alibabacloud.com/help/en/functioncompute/feature-updates-in-function-compute-3) — function-level version/alias và các trường hợp chuyển đổi legacy.
5. [Manage triggers](https://www.alibabacloud.com/help/en/functioncompute/manage-triggers) — trigger lifecycle, event source và lưu ý tích hợp một chiều.
6. [Configure HTTP trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-an-http-trigger-for-a-function-and-invoke-the-function-by-using-http-requests) — Version or Alias của HTTP trigger, auth và cách gọi.
7. [Configure custom domain names](https://www.alibabacloud.com/help/en/functioncompute/configure-custom-domain-names) — path routing tới function/version/alias.
8. [Asynchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation) — async invoke, destinations, event processing và monitoring.
9. [Asynchronous tasks](https://www.alibabacloud.com/help/en/functioncompute/asynchronous-task) — task mode, retries, task ID và điều kiện tác vụ.
10. [Alibaba Cloud Function Compute user guide](https://www.alibabacloud.com/help/en/functioncompute/user-guide-new) — phân biệt FC 3.0 và FC 2.0, Console và các tính năng vận hành.

**Lưu ý tài liệu API cũ:** Một số ví dụ API trên Internet dùng đường dẫn service-level của **FC 2.0**, chẳng hạn trường serviceName trong alias APIs. Không dùng chúng như schema FC 3.0 mà chưa xác minh OpenAPI/SDK phiên bản thật. Các file YAML policy trong bài chỉ là mô hình thiết kế, **không phải template hợp lệ để import trực tiếp**.

**Kết luận:** Published **version** cho phép giữ snapshot function bất biến; **alias** tạo điểm truy cập ổn định; **canary weight** cho phép đưa một phần lượt gọi vào code mới rồi theo dõi trước khi promote. Phát hành an toàn đòi hỏi xác nhận toàn bộ trigger/route đang dùng alias, đo riêng resolved version, quản lý dữ liệu và side effects tương thích, bảo vệ quyền cập nhật PROD, chuẩn bị warm capacity và giữ khả năng rollback. Chuyển alias có thể khôi phục routing cho những invocation mới, nhưng không tự sửa database, OSS object hoặc asynchronous tasks đã xử lý; đó là lý do release phải là **quy trình kiểm soát thay đổi đầu-cuối**, không chỉ một lần nhấn Publish.
