# Phân bổ unit, integration, UI và end-to-end test theo rủi ro

## Mục tiêu và bối cảnh bài học

Ứng dụng **Kho Di Động** triển khai trên Android và iOS cho nhân viên kho: đăng nhập theo tài khoản, quét hàng, tạo phiếu offline, đồng bộ lên API, chụp ảnh, nhận thông báo và đôi khi mua gói nâng cao. Nếu kiểm thử cùng một luồng “mở app → nhập dữ liệu → bấm lưu” bằng 40 bài end-to-end (E2E) tương tự, bộ kiểm thử dễ chậm, khó tìm nguyên nhân lỗi và không chắc phát hiện được **gửi phiếu hai lần** hoặc **lộ dữ liệu khi chuyển tài khoản**. Ngược lại, nếu chỉ có 300 unit tests mà không thử permission, SQLite migration, bàn phím, mạng yếu hoặc điều hướng sau process death, ứng dụng vẫn có thể lỗi nghiêm trọng trên máy thật.

Bài thuộc chương **Chiến lược kiểm thử**, module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, dùng SDK gốc, xử lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; đồng thời cân nhắc giải pháp đa nền tảng. Chủ đề trực tiếp là **phân bổ unit, integration, UI và end-to-end test theo rủi ro**. Không có ghi chú bổ sung từ đề bài; mọi con số điểm, chi phí và thời lượng phía dưới đều là **mô hình học tập**, không phải tiêu chuẩn mặc định của Android, Apple hay một tổ chức QA.

Sau bài học, bạn có thể:

1. Phân biệt **mục tiêu, phạm vi, môi trường và oracle** của unit, integration, UI component và E2E test, không nhầm “chạy trên thiết bị” với “E2E”.
2. Đánh giá rủi ro theo **khả năng xảy ra, hậu quả, mức phơi nhiễm, khó phát hiện**, có căn cứ từ sự cố và kiến trúc thay vì cảm tính.
3. Chọn **test nhỏ nhất có thể phát hiện lỗi**, bổ sung test ranh giới giữa các thành phần và một số hành trình E2E quan trọng mà không lặp kiểm chứng vô ích.
4. Lập **risk-to-test traceability matrix**, xác định lỗ hổng coverage và trách nhiệm test trên Android/iOS/backend.
5. Tạo ví dụ Kotlin/JUnit, Android instrumented/Compose, Swift/XCTest, iOS UI automation; áp dụng fake clock/network và fixtures ổn định.
6. Phân chia **PR, merge, nightly, pre-release** bằng gate có tín hiệu rõ, xử lý flaky tests, emulator/simulator và thiết bị thật.
7. Bảo đảm offline-first, auth/session, permission, notifications, billing, background work, accessibility, performance và an toàn dữ liệu được kiểm theo **mức thiệt hại nếu lỗi xảy ra**.

## 1. Bốn lớp kiểm thử: đặt ranh giới trước khi đếm số bài

### 1.1. Sơ đồ một luồng nghiệp vụ

```mermaid
flowchart TD
    UI["Android Compose / iOS SwiftUI"] --> VM["ViewModel / Presentation model"]
    VM --> DOMAIN["Use case / business rule"]
    DOMAIN --> REPO["Repository + transaction / mapping"]
    REPO --> DB["Room / SQLite / Core Data / SwiftData"]
    REPO --> API["HTTP client"]
    API --> SERVER["Backend and database"]
    SERVER --> EXT["Push / billing / identity provider"]
    UNIT["Unit tests"] -.-> DOMAIN
    UNIT -.-> VM
    INT["Integration tests"] -.-> REPO
    INT -.-> DB
    UIT["UI tests"] -.-> UI
    E2E["End-to-end tests"] -.-> SERVER
    E2E -.-> EXT
```

Sơ đồ chỉ minh họa các **vùng thường kiểm**, không định nghĩa cứng “một thành phần = một loại test”. Một unit test có thể chạy trên thiết bị nếu cần platform API; một integration test có thể chạy trên host với fake HTTP server; một UI test có thể chỉ render một màn; một E2E test có thể khởi chạy app và đi đến **backend staging** thật. Loại test dựa trên **phạm vi phụ thuộc thật** chứ không dựa tên folder.

### 1.2. Unit test — kiểm quy tắc nhỏ với phụ thuộc được kiểm soát

**Đối tượng:** function/pure reducer, formatter, validator, entitlement/permission decision, state transition, retry/backoff policy, conflict resolver, projection; đôi khi một ViewModel phối hợp với fake repository.

**Ưu thế:** chạy nhanh, cô lập tốt, biết lỗi nằm ở điều kiện nào, test nhiều edge cases; thích hợp PR. **Giới hạn:** không chứng minh giao dịch SQLite hoạt động, HTTP serialization chuẩn, OS thực sự hiển thị UI hoặc WorkManager chạy khi process chết.

Ví dụ cụ thể:

- User nhấn “Lưu phiếu” hai lần nhưng operation ID không đổi → reducer không tạo hai commands.
- Tài khoản A logout rồi callback A tới khi B active → state reducer từ chối.
- Thanh toán `PENDING` → chưa cấp entitlement.
- Revision 8 tới sau revision 9 → projection không bị rollback.
- Định dạng tiền/timestamp xử lý locale, timezone, leap day ở test thuần.

**Test tốt nhất** thường assert **hành vi quan sát được**, không assert mọi private method call/cấu trúc bên trong. Nếu refactor tên class mà business behavior không đổi, unit test không nên vỡ hàng loạt.

### 1.3. Integration test — kiểm hợp đồng giữa các phần

**Đối tượng:** Repository ↔ SQLite/Room/Core Data, serialization ↔ HTTP client/mock server, cache ↔ network, WorkManager ↔ local DB, navigation/VM ↔ real repository trong một phạm vi nhỏ, backend ↔ transactional outbox.

**Ưu thế:** phát hiện lỗi cấu hình schema, transaction, retry, mapping, serialization, concurrency, migrations. **Giới hạn:** fake API không chứng minh toàn bộ backend thật; in-memory DB không tự chứng minh migration từ bản app đã phát hành.

Ví dụ:

- Hai callback đồng thời insert cùng event ID → unique constraint chỉ ghi một dòng.
- Process restart → pending outbox vẫn còn trong SQLite.
- HTTP 401 → refresh token một lần rồi retry có giới hạn; không logout sai.
- Upsert bản ghi server rev 8 sau rev 9 → DB giữ rev 9.
- Database migration từ schema 7 lên 8 giữ attachments và outbox.

**Đặc biệt quan trọng trong mobile:** nhiều lỗi nằm ở **ranh giới lifecycle, local persistence, IPC, OS permission và network**, chứ không ở thuật toán thuần. Vì vậy có ứng dụng cần **nhiều integration tests hơn một biểu đồ “kim tự tháp” cố định**.

### 1.4. UI test — kiểm hiển thị và tương tác của người dùng

**Đối tượng:** màn hình, focus, validation messages, button enabled/disabled, semantics/accessibility label, keyboard/insets, back stack, error/loading/empty states, Dynamic Type và orientation khi áp dụng.

Có hai phạm vi thường gặp:

1. **UI component/screen test:** render một màn với fake repository/state, kích hoạt thao tác và assert kết quả; tương đối nhanh và dễ tìm lỗi.
2. **UI flow test:** điều hướng qua nhiều màn với test doubles, nhưng không nhất thiết chạm backend thật.

Trên Android, **Compose UI Test** dùng semantics/finders/assertions/actions; app dùng View có thể dùng **Espresso**. Trên iOS, **XCTest/XCUIAutomation** có thể thao tác `XCUIApplication`; Xcode còn có **Swift Testing** cho unit tests. Tên công cụ không quyết định phạm vi: một `XCUIApplication` test có thể là UI automation thuần với fake backend hoặc E2E khi dùng backend staging. <https://developer.android.com/develop/ui/compose/testing> · <https://developer.apple.com/documentation/xcode/testing>

### 1.5. End-to-end test — kiểm một hành trình đi qua các ranh giới thật

**Đối tượng:** một số tuyến quan trọng như login → tạo phiếu → đồng bộ server → đăng nhập ở thiết bị thứ hai → dữ liệu xuất hiện đúng một lần, với app + backend + database staging + một số tích hợp thực hoặc sandbox. E2E thường đắt, khó cô lập, dễ bị mạng/dịch vụ ngoài ảnh hưởng nhưng bắt được **sai contract giữa những hệ thống mà unit/integration không thấy**.

**Không nên** có một E2E cho mọi tổ hợp field invalid của form: test các trường hợp đó ở unit/UI, giữ E2E cho **hành trình quyết định doanh thu, dữ liệu, bảo mật hoặc phát hành**.

**Mức độ “end” phải được nói rõ:** “app → fake server” chỉ là **UI/integration flow**, không phải E2E backend production-like. “App → staging API → staging DB → fake payment provider” là E2E cho phần app/backend, nhưng **không kiểm chứng PSP/Store sandbox thật**. Cần công bố ranh giới và thành phần nào đang fake.

### 1.6. So sánh theo mục tiêu và chi phí

| Loại | Phạm vi thường thấy | Tốc độ/tính ổn định tương đối | Lỗi mạnh nhất | Blind spot |
|---|---|---|---|---|
| Unit | Quy tắc/hàm/state | Rất nhanh, cô lập | Nhánh logic, edge case, invariant | Persistence, UI OS |
| Integration | 2+ thành phần qua contract | Nhanh đến trung bình | DB/HTTP/transaction/migration | Hành trình rộng, màn thật |
| UI | Một/một số màn trên emulator/simulator/device | Trung bình đến chậm | Người dùng không thao tác được, layout, focus, semantics | Backend thật nếu fake |
| E2E | App → hệ thống hoặc staging thật | Chậm, phụ thuộc môi trường | Hành trình, auth, contract tổng thể | Khó xác định nguyên nhân, ít tổ hợp |

**Một bài test có thể vừa là integration vừa có UI.** Không cố loại trừ tuyệt đối; khi báo cáo, gắn tag theo **mục tiêu chính** và mô tả những dependency thật. Đừng cộng chồng một bài vào bốn loại để “thổi” số coverage.

## 2. Kim tự tháp là điểm xuất phát, không phải tỷ lệ pháp định

### 2.1. Hình dạng khuyến nghị

```text
                 /\
                /  \        E2E: một số journey quan trọng
               /----\
              / UI   \      UI: trạng thái, navigation, interaction
             /--------\
            /Integration\  DB/network/OS boundary, contracts
           /--------------\
          /      Unit      \  Business invariants, edge cases
         /__________________\
```

Số lượng thường nhiều ở đáy vì test nhỏ **rẻ và báo lỗi rõ**, còn test xuyên hệ thống **chậm và dễ nhiễu**. Tuy nhiên, dự án mobile có hệ thống đồng bộ offline/camera/sensors thì nhiều lỗi quan trọng không thể được kiểm bằng pure unit; phân bổ nên nghiêng thêm về integration/instrumented tests ở **vùng rủi ro cao**, chứ không cố đạt “70% unit, 20% integration, 10% E2E” ở mọi nơi. Apple cũng hướng tới kết hợp nhiều loại test: unit nhanh và cô lập, integration xác nhận kết nối, UI kiểm hành vi. <https://developer.apple.com/documentation/xcode/testing>

### 2.2. Đếm test không bằng đếm độ tin cậy

**500** unit assertions kiểm `formatDate()` không thể thay thế **một** integration test phát hiện đồng bộ tạo hai lệnh xuất kho. Ngược lại, **một** E2E chạy qua 20 màn cũng không thay thế bảng edge-case `null / 0 / max / timezone` ở unit.

Thước đo hữu ích hơn:

- **Rủi ro nào đã có bằng chứng kiểm**, loại test nào và oracle gì?
- Lỗi nào còn không thể được phát hiện bởi suite hiện tại?
- Thời gian từ lúc PR gây lỗi đến khi developer biết và sửa?
- Tỷ lệ test chạy ổn định, số failure thực, số flaky, chi phí bảo trì?
- Các sự cố production có test guard chống tái diễn chưa?

### 2.3. Không dùng UI test để bù thiếu kiến trúc

Nếu một ViewModel chứa 1.500 dòng logic nghiệp vụ khó inject fake repository, nhóm có xu hướng dùng E2E để chạm tới các nhánh. Đây là tín hiệu **thiết kế khó kiểm thử**, không phải lý do tăng E2E vô hạn. Tách domain rule, repository interfaces, injectable clock/dispatcher/client và app-level test seams để kiểm nhỏ đúng ranh giới, giảm phụ thuộc OS.

### 2.4. Phân bổ dựa trên hai chiều

1. **Rủi ro kinh doanh/kỹ thuật:** mất dữ liệu, chuyển sai tài khoản, charge nhầm, lỗi accessibility, gián đoạn tác vụ.
2. **Vị trí lỗi có thể xuất hiện:** domain, DB, serialization, framework lifecycle, màn hình, backend hay third-party.

Đây là lý do không thể chọn test level chỉ từ mức nghiêm trọng. Một rủi ro **“gửi phiếu trùng”** có thể cần **unit test** cho operation ID + **integration test** cho unique constraint/transaction + **một E2E** cho retry sau process death. Còn lỗi text alignment ít hậu quả có thể chỉ cần UI screenshot regression ở một vài cấu hình.

## 3. Chấm rủi ro có thể giải thích và kiểm tra lại

### 3.1. Ba trục ban đầu: xác suất, hậu quả, phơi nhiễm

Một phương pháp đơn giản để xếp hạng ban đầu:

```text
RiskScore = Likelihood × Impact × Exposure

Likelihood (L): 1..5 — khả năng gặp lỗi/sai sót
Impact     (I): 1..5 — thiệt hại nếu lỗi thực sự xảy ra
Exposure   (E): 1..3 — quy mô người dùng/thiết bị/hành trình bị tác động

RiskScore range = 1..75.
```

**Lưu ý:** phép nhân là **heuristic**, không phải xác suất khoa học, và chưa tự phản ánh chất lượng test hiện có. Hai rủi ro cùng điểm chưa chắc tương đương: rủi ro **rò dữ liệu sức khỏe/khách hàng** có thể cần ưu tiên bắt buộc dù điểm số nhỏ hơn lỗi UI rất phổ biến. Tổ chức có thể dùng severity × likelihood, FMEA/RPN (severity/occurrence/detectability) hoặc risk band. Phải định nghĩa thang điểm, nguồn bằng chứng và các **hard gates** riêng cho security/privacy/compliance.

### 3.2. Rubric nhất quán cho nhóm phát triển

| Điểm L | Khả năng xảy ra | Chỉ báo |
|---|---|---|
| 1 | Hiếm | Chưa từng gặp, thay đổi hẹp, dependency ổn định |
| 2 | Thấp | Có trường hợp đặc biệt hoặc một platform/phiên bản cụ thể |
| 3 | Trung bình | Vừa đổi code/SDK, vài báo cáo lỗi hoặc contract phức tạp |
| 4 | Cao | Nhiều đường đua, offline/lifecycle/async, lịch sử lỗi lặp |
| 5 | Rất cao | Lỗi dễ tái hiện hoặc đang phát sinh trong sản phẩm |

| Điểm I | Thiệt hại | Ví dụ |
|---|---|---|
| 1 | Thẩm mỹ nhỏ | Spacing không chuẩn nhưng người dùng thao tác được |
| 2 | Bất tiện có workaround | Màn danh sách tải lại chậm |
| 3 | Gián đoạn tính năng | Không tìm được phiếu bằng filter |
| 4 | Công việc quan trọng bị chặn | Không mở được app, mất phiên làm việc |
| 5 | Nghiêm trọng | Mất dữ liệu không thể khôi phục, lộ tài khoản, thu tiền sai, lỗi quyền nghiêm trọng |

| Điểm E | Phơi nhiễm | Diễn giải |
|---|---|---|
| 1 | Hẹp | Ít người dùng, tính năng thử nghiệm có quyền kiểm soát |
| 2 | Vừa | Một nhóm khách hàng, một số thiết bị/thị trường |
| 3 | Rộng | Tất cả login, outbox, navigation chính, màn có lượt dùng lớn |

Giá trị ví dụ là **tiêu chí thảo luận**, không dùng thay phân tích quyền riêng tư theo pháp luật hay tiêu chuẩn tổ chức. Thường cần lấy dữ liệu từ production incidents, support tickets, device crash clusters, code churn, API stability, latency, quy mô user và kế hoạch release.

### 3.3. Danh sách rủi ro có tính toán cho Kho Di Động

| ID | Failure mode | L | I | E | Điểm |
|---|---|---:|---:|---:|---:|
| R-01 | Retry outbox gây **tạo phiếu trùng trên server** | 4 | 5 | 3 | **60** |
| R-02 | App khởi động crash sau nâng phiên bản/migration | 4 | 4 | 3 | **48** |
| R-03 | Callback tài khoản A ghi/hiển thị dữ liệu sang B | 3 | 5 | 3 | **45** |
| R-04 | Billing purchase đã refund nhưng Pro vẫn được mở | 3 | 5 | 2 | **30** |
| R-05 | Deep link mở resource chưa kiểm quyền | 3 | 5 | 2 | **30** |
| R-06 | Màn nút xác nhận không đọc được bằng screen reader | 3 | 3 | 3 | **27** |
| R-07 | Push retry tạo hai banner cho một event | 4 | 3 | 2 | **24** |
| R-08 | Sai dấu phân cách trong một nhãn analytics phụ | 4 | 1 | 3 | **12** |

Tổng các điểm ở bảng **không phải “tổng rủi ro 276” có ý nghĩa xác suất**; chỉ dùng để xếp hạng ban đầu và thảo luận phạm vi. R-04/R-05 có điểm 30 vẫn cần gate bảo mật/tài chính nghiêm túc. Nếu rủi ro là mức tổn hại không chấp nhận được, **không lấy chi phí test cao làm lý do bỏ qua**.

### 3.4. Khả năng phát hiện hiện tại thay đổi ưu tiên đầu tư

Hai rủi ro cùng điểm 45 có thể cần đầu tư khác nhau:

- Rủi ro A đã có unit + integration + server alerts hiệu quả; tỷ lệ còn lọt production thấp.
- Rủi ro B chưa có test account switching, chỉ có một smoke test login; nguy cơ lọt cao.

Đánh giá thêm:

```text
Residual risk = potential impact after the controls currently in place
Testing priority ≈ high residual risk × confidence gap
```

Không biến kết quả phép nhân này thành tỷ lệ “30% chance” nếu chưa có dữ liệu thống kê. Hãy lưu **coverage evidence**: test ID, assert gì, chạy ở đâu, gần nhất lúc nào, lỗi nào nó đã phát hiện và **failure mode nào còn hở**.

### 3.5. Chọn test dựa trên cơ chế lỗi

Ví dụ R-01 (score 60): nguyên nhân có thể ở cả ba nơi:

1. **Logic:** client tạo operation ID mới trên mỗi retry → kiểm **unit**.
2. **Storage:** SQLite/Room transaction chưa lưu outbox atomic hoặc server thiếu unique constraint → kiểm **integration**.
3. **Runtime:** app bị kill giữa upload và ACK, mở lại rồi gửi lại → kiểm **E2E recovery** với backend staging.

Tạo **ba lớp bằng chứng khác nhau**, không làm ba E2E gần như giống nhau. E2E chỉ cần một/few “sentinel journeys” xuyên hệ thống sau khi invariant đã được khóa bằng test nhỏ.

### 3.6. Quy tắc chọn tầng thấp nhất đủ phát hiện

```mermaid
flowchart TD
    START["Failure mode và oracle rõ?"] --> Q1{"Chỉ cần logic thuần?"}
    Q1 -->|"Có"| U["Unit: table/property/edge-case"]
    Q1 -->|"Không"| Q2{"Phải kiểm contract DB/HTTP/OS adapter?"}
    Q2 -->|"Có"| I["Integration / instrumented boundary"]
    Q2 -->|"Không"| Q3{"Phải thấy trạng thái / tương tác màn thật?"}
    Q3 -->|"Có"| UI["UI screen test"]
    Q3 -->|"Không"| E["E2E: toàn hành trình và backend/staging"]
    U --> GAP{"Còn ranh giới không được kiểm?"}
    I --> GAP
    UI --> GAP
    E --> GAP
    GAP -->|"Có, ảnh hưởng cao"| ADD["Bổ sung test ở boundary hoặc sentinel E2E"]
    GAP -->|"Không"| DONE["Ghi evidence và owner"]
```

Không diễn giải flowchart thành thuật toán tự chọn **duy nhất một loại test**; cùng một failure mode nghiêm trọng có thể cần **nhiều kiểm chứng độc lập**. Nó giúp dừng thói quen bắt mọi thứ chạy qua UI.

### 3.7. Mô hình lợi ích biên theo chi phí

Đối với một test candidate `t` và các rủi ro còn chưa được kiểm:

```text
MarginalValue(t) =
    Ước lượng mức giảm rủi ro chưa có kiểm soát nhờ t

Cost(t) =
    Thời gian thực thi + độ khó viết/bảo trì + độ nhiễu + hạ tầng

Ưu tiên thảo luận ≈ MarginalValue(t) / Cost(t)
```

**Không cộng cơ học** “unit phát hiện 80% + integration 90% = 170%”: cùng một bug có thể bị cả hai cùng bắt, các tỷ lệ phụ thuộc nhau và là giả định khó kiểm chứng. Nếu nhóm dùng điểm số **detection confidence**, cần ghi **giả định** và tránh biến chúng thành xác suất toán học. Dùng lợi ích biên để chọn **một test bù lỗ hổng còn lại**, thay vì nhân số test trùng.

## 4. Risk-to-test traceability: từ rủi ro tới một tập test có mục đích

### 4.1. Ma trận phân bổ ban đầu

| Rủi ro | Unit tests trọng tâm | Integration/contract | UI tests | E2E sentinel |
|---|---|---|---|---|
| **R-01 outbox trùng** | Operation ID, retry policy | DB unique, server idempotency, transaction | Một trạng thái “chờ đồng bộ” | Offline save → crash → reconnect → đúng một phiếu |
| **R-02 crash migration** | Schema mapping/defaults | Migration vN→vN+1 từ DB fixture | Màn mở sau migrate | Upgrade build cũ có dữ liệu → launch build mới |
| **R-03 A→B leak** | Session epoch/owner reducer | Scoped queries, cache isolation | Logout/login + empty state | A tạo dữ liệu → B login → không thấy A |
| **R-04 billing refund** | Entitlement state machine | Signed webhook/API verify + ledger | Pro banner/restore/manage | Store sandbox purchase → refund → revoke |
| **R-05 deep link auth** | Route validator | Backend authorization 403 | Deep link shows safe denial | Open old A link under B; no access |
| **R-06 accessibility** | Formatting/labels helper | Semantics mapping nếu cần | TalkBack/VoiceOver, font lớn | Không nhất thiết E2E cho mọi label |
| **R-07 push duplicate** | Event ID dedup reducer | Inbox unique + projection | Một group summary/child | Một notification journey khi background nếu là launch-critical |
| **R-08 analytics label** | Formatter property test | Contract schema khi cần | Thường không | Không, trừ compliance/measurement đặc biệt |

Ma trận thể hiện **các bằng chứng khác nhau**; ô trống không tự là lỗ hổng nếu tầng khác đủ chứng minh, nhưng phải có **lý do**. Ví dụ E2E cho từng pixel/label dễ đắt mà ít giá trị; UI accessibility mới là tầng quan trọng.

### 4.2. Tách test case khỏi test run

```text
Test case ID: OFF-INT-02
Failure mode: duplicated outbox POST after uncertain ACK
Expected invariant: <= 1 logical server operation for same idempotency key
Test level: backend + local DB integration
Environment: ephemeral DB + mock HTTP replies
Trigger: one timeout, then retry
Oracle: server row count = 1 and client outbox ACKED
Execution stage: PR
Owner: mobile + backend
Evidence: last green run, incident link if applicable
```

Một case ID không phải một test run. Nếu cùng case chạy 20 lần trên 20 thiết bị, báo cáo **20 executions**, không “20 trường hợp rủi ro đã bao phủ”. Khi tính flaky rate hoặc pass rate, dùng đúng mẫu số là số executions của suite cần đo.

### 4.3. Chọn oracle mà người dùng thật quan tâm

**Sai:** “Nút Save có nhận click”, “HTTP 200”, “một ViewModel method được gọi”.

**Đúng:** “Có đúng một phiếu tồn tại trên server”, “kết quả hiển thị không lộ dữ liệu tài khoản khác”, “số dư không giảm lần hai”, “màn khôi phục sau xoay vẫn giữ nội dung”, “voice assistant có nhãn rõ”.

Oracle có thể bao gồm nhiều giá trị:

```text
Given: account A, operation OP-42, offline save + 2 retries
When: server ACK first POST but client loses response
Then:
    serverOperations(OP-42) == 1
    clientOutboxStatus(OP-42) == ACKED eventually
    shownSuccessCount == 1 logical completion
    account B cannot query OP-42
```

Không đặt `HTTP POST count == 1` làm oracle khi retry là yêu cầu thiết kế: có thể có hai network attempts nhưng **một side effect nghiệp vụ**.

### 4.4. Test dữ liệu cực trị ở tầng thích hợp

| Dạng dữ liệu | Kiểm ưu tiên |
|---|---|
 Empty/null/malformed input | Unit validation |
 Boundary 0/max/overflow/locale/timezone | Unit/property tests |
 SQLite schema migration, rollback | Integration/device |
 Race đồng thời, transaction interleave | Integration/concurrency |
 Permission grant/deny, system dialogs | UI/device |
 Screen rotation, foldable, multiwindow | UI/device |
 Network timeouts, 401/409/500, retries | Unit policy + integration |
 Real StoreKit/Play Billing sandbox | E2E/sandbox theo rủi ro |
 Backend auth + multiple devices | Integration + targeted E2E |

**Một loại dữ liệu không nhất thiết chỉ có một tầng**: ví dụ mã lỗi HTTP 409 cần unit logic phân nhánh **và** integration test bảo đảm DTO/HTTP status được truyền đúng từ API client.

## 5. Kotlin/JUnit: unit test bảo vệ invariant nghiệp vụ

### 5.1. Thiết kế hàm thuần cho operation ID

Một thao tác lưu phiếu offline có `operationId` bền vững. Khi client retry, phải giữ **cùng ID và cùng payload**. Nếu cùng ID nhưng payload khác, phải báo **conflict**, không sửa lén nội dung của thao tác đã gửi.

```kotlin
data class SaveOperation(
    val accountKey: String,
    val operationId: String,
    val payloadHash: String
)

sealed interface SaveDecision {
    data object CreateNew : SaveDecision
    data object AlreadyQueued : SaveDecision
    data object RejectCrossAccount : SaveDecision
    data object RejectPayloadMismatch : SaveDecision
}

fun decideSave(
    incoming: SaveOperation,
    existing: SaveOperation?
): SaveDecision {
    if (existing == null) return SaveDecision.CreateNew
    if (incoming.accountKey != existing.accountKey) {
        return SaveDecision.RejectCrossAccount
    }
    if (incoming.operationId != existing.operationId) {
        return SaveDecision.CreateNew
    }
    if (incoming.payloadHash != existing.payloadHash) {
        return SaveDecision.RejectPayloadMismatch
    }
    return SaveDecision.AlreadyQueued
}
```

**Phạm vi của ví dụ:** `existing` là bản ghi cùng **key lookup** được repository lựa chọn; nếu trong DB có nhiều operations, repository phải lookup theo `(accountKey,operationId)` và enforce uniqueness. Hàm không phải hệ thống chống gian lận: `payloadHash` nên được tạo nhất quán từ payload canonical, server phải xác minh authorization và idempotency key. Nếu operation ID trùng giữa accounts nhưng hệ thống định nghĩa namespace theo account, không coi đó là cross-account conflict một cách máy móc; ví dụ chỉ minh họa rủi ro khi kết quả lookup bị đưa nhầm account và phải từ chối an toàn.

### 5.2. Unit tests cho nhiều nhánh giá rẻ

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class SaveDecisionTest {
    private val existing = SaveOperation(
        accountKey = "A",
        operationId = "OP-42",
        payloadHash = "sha256:old"
    )

    @Test
    fun sameIdAndPayloadIsNotANewOperation() {
        assertEquals(
            SaveDecision.AlreadyQueued,
            decideSave(existing.copy(), existing)
        )
    }

    @Test
    fun sameIdDifferentPayloadRequiresConflictResolution() {
        assertEquals(
            SaveDecision.RejectPayloadMismatch,
            decideSave(
                existing.copy(payloadHash = "sha256:new"),
                existing
            )
        )
    }

    @Test
    fun callbackFromAnotherAccountCannotReuseState() {
        assertEquals(
            SaveDecision.RejectCrossAccount,
            decideSave(
                existing.copy(accountKey = "B"),
                existing
            )
        )
    }

    @Test
    fun newIdCanCreateNewOperation() {
        assertEquals(
            SaveDecision.CreateNew,
            decideSave(
                existing.copy(operationId = "OP-43"),
                existing
            )
        )
    }
}
```

**Rủi ro bao phủ:** R-01 retry/dedup rule và R-03 account scope ở tầng domain. **Không bao phủ:** Room transaction thực, app process death, server đã commit nhưng client mất ACK, màn Save bị disable hay không. Cần test tầng khác cho những failure modes đó. Kết quả của unit test nhanh, dễ chẩn đoán, thích hợp PR.

### 5.3. Fake clock và deterministic async

Không dùng `Thread.sleep(3000)` để test retry/backoff. Tách thời gian/điều phối:

```kotlin
import java.time.Duration
import java.time.Instant

interface ClockPort {
    fun now(): Instant
}

class FakeClock(var instant: Instant) : ClockPort {
    override fun now(): Instant = instant
    fun advance(by: Duration) {
        instant = instant.plus(by)
    }
}

fun isRetryDue(
    now: Instant,
    nextAttemptAt: Instant,
    cancelled: Boolean
): Boolean = !cancelled && !now.isBefore(nextAttemptAt)
```

Với coroutine, dùng công cụ test tương ứng `kotlinx-coroutines-test` và `runTest` / test dispatcher để điều khiển scheduler thay vì chờ thời gian thật; UI test phải xử lý main dispatcher/Compose clock theo framework. Fake clock giúp test **trước, bằng, sau deadline** nhanh và ổn định.

## 6. Android integration: Room, WorkManager và HTTP boundary

### 6.1. DB uniqueness là điều unit test không thể giả thay

Một repository có thể gọi `decideSave()` đúng nhưng vẫn tạo hai dòng nếu **hai coroutine đọc “chưa có” cùng lúc** rồi insert. Đặt uniqueness ở DB/server theo identity thật:

```kotlin
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.Index
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.RoomDatabase

@Entity(
    tableName = "outbox",
    indices = [Index(
        value = ["accountKey", "operationId"],
        unique = true
    )]
)
data class StoredOutbox(
    @PrimaryKey val localId: String,
    val accountKey: String,
    val operationId: String,
    val payloadHash: String
)

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.IGNORE)
    suspend fun insertIfNew(item: StoredOutbox): Long

    @Query(
        "SELECT COUNT(*) FROM outbox " +
        "WHERE accountKey = :account AND operationId = :operation"
    )
    suspend fun countIdentity(
        account: String,
        operation: String
    ): Int
}

@Database(entities = [StoredOutbox::class], version = 1)
abstract class OutboxDb : RoomDatabase() {
    abstract fun outbox(): OutboxDao
}
```

**Chú ý:** `IGNORE` khiến duplicate insert không thành dòng mới; repository phải **phân biệt duplicate cùng payload với cùng ID payload khác** bằng cách read lại và đối chiếu hash. Không coi `IGNORE` tự bảo đảm conflict safe: nó chỉ bảo vệ **uniqueness**. Với nghiệp vụ nhiều bảng/side effects, dùng Room `withTransaction` để đảm bảo commit atomic.

### 6.2. Android instrumented test với Room thật

```kotlin
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class OutboxDatabaseTest {
    private lateinit var db: OutboxDb

    @Before
    fun setUp() {
        db = Room.inMemoryDatabaseBuilder(
            ApplicationProvider.getApplicationContext(),
            OutboxDb::class.java
        ).build()
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun duplicateOperationHasOnlyOneDbRow() = runBlocking {
        val row = StoredOutbox(
            localId = "local-42",
            accountKey = "A",
            operationId = "OP-42",
            payloadHash = "hash-42"
        )
        db.outbox().insertIfNew(row)
        db.outbox().insertIfNew(
            row.copy(localId = "another-local-id")
        )

        assertEquals(
            1,
            db.outbox().countIdentity("A", "OP-42")
        )
    }
}
```

Đây là test **instrumented DB integration** trên emulator/device, không phải pure JVM unit. Dùng in-memory database để kiểm uniqueness/DAO, nhưng **không kiểm migration file thật**: phải có migration tests với DB fixture lưu từ schema phiên bản cũ và process restart thật. Nếu dùng destructive migration trong production, có thể mất outbox quan trọng; rủi ro này cần gate riêng.

### 6.3. HTTP integration: timeout sau server commit

Một `MockWebServer` hoặc fake HTTP server có thể trả lần đầu **timeout** rồi lần sau **200** cho cùng operation ID. Test theo contract:

```text
Given:
    outbox OP-42 account A hash H
    first response is lost after request sent
When:
    repository retries with same operationId
Then:
    both requests carry Idempotency-Key: OP-42
    request body hashes remain H
    final local status ACKED
    no new OP-43 is generated just because timeout
```

Test ở client với fake server xác nhận **client retry behavior**; muốn chắc server không commit hai phiếu phải có **server integration test** với DB unique idempotency và E2E staging. Không dùng `serverRequestCount == 1` làm kỳ vọng khi thiết kế yêu cầu retry.

### 6.4. WorkManager và vòng đời thật

Kiểm WorkManager ở tầng **worker/persistence integration** với test helper hoặc instrumented tests phù hợp; inject repository và fake network. Những rủi ro cần kiểm:

- Work request được enqueue với **unique work name/tag** phù hợp.
- Constraint mạng/charging được mô hình hóa đúng, không tạo duplicate jobs.
- Coroutine cancellation thực sự dừng phần việc có thể dừng; không tự cho đó là **rollback server commit**.
- Khi logout A, worker A không sử dụng session B và callback cũ không apply vào B.
- Process death giữa local DB commit và WorkManager schedule → có reconciliation từ outbox.

**Không kỳ vọng WorkManager chạy đúng phút** trên mọi OS/device. Test deterministic policy và một số device E2E background transitions; không dùng background execution timing tuyệt đối làm oracle vì hệ điều hành có quyền trì hoãn.

## 7. Android UI tests: Compose, Views và sự kiện hệ thống

### 7.1. Compose semantics và test ID

```kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

@Composable
fun SaveButtonForTest(onSave: () -> Unit) {
    Button(
        onClick = onSave,
        modifier = Modifier.testTag("save-form")
    ) {
        Text("Lưu phiếu")
    }
}

class SaveButtonComposeTest {
    @get:Rule val composeRule = createComposeRule()

    @Test
    fun tappingSaveInvokesTheUserAction() {
        var clicks = 0
        composeRule.setContent {
            SaveButtonForTest(onSave = { clicks++ })
        }

        composeRule.onNodeWithTag("save-form")
            .assertExists()
            .performClick()

        composeRule.runOnIdle {
            assertEquals(1, clicks)
        }
    }
}
```

Đây là **UI component test**: nó xác minh button thực sự nhận thao tác nhưng **không chứng minh lưu thành công**. Trong app thật cần kết nối tới `SaveScreen` với ViewModel/fake repository, assert loading/error/success và khả năng bấm lặp. `testTag` là công cụ định vị test; **accessibility label** cho TalkBack vẫn phải thiết kế riêng bằng `contentDescription`/semantics phù hợp. Tránh test UI chỉ dựa vào vị trí pixel.

### 7.2. Compose test synchronization

Compose UI tests có cơ chế **đợi UI idle và virtual clock** cho các thao tác trong Compose, nhưng không đồng bộ tự động với mọi hoạt động ngoài framework như network background, WorkManager hoặc thread tùy biến. Khi test treo:

1. Xác định công việc nào không thuộc Compose scheduler.
2. Inject fake API/clock/test dispatcher; không chờ network thật khi test UI màn.
3. Dùng điều kiện trạng thái rõ `waitUntil` hoặc instrumentation idling resources nếu thật cần, có **timeout**.
4. Không dùng `Thread.sleep` để “làm cho xanh” vì sẽ gây flaky trên CI chậm.

Tài liệu: <https://developer.android.com/develop/ui/compose/testing/synchronization>.

### 7.3. UI test màn hình không thay device permission test

Một fake ViewModel có thể đưa màn hình vào trạng thái “Không có quyền camera”, đủ để kiểm **copy/CTA**. Nhưng nó không chứng minh:

- Android thực sự trả permission từ `ActivityResultContracts.RequestPermission`.
- User chọn “Don't ask again”/tắt quyền trong Settings rồi quay lại app.
- Camera bị app khác chiếm, ứng dụng chuyển background giữa capture.
- Orientation/multiwindow thay kích thước preview thật.

Đó là **instrumented/device UI** và một số E2E có kiểm soát. Dùng test account và fixture ảnh không chứa dữ liệu khách hàng thật.

### 7.4. Espresso/UI Automator cần dùng đúng trường hợp

- **Espresso** phù hợp View-based UI và thao tác bên trong app ở test environment.
- **Compose testing API** phù hợp semantics của Compose.
- **UI Automator** hữu ích khi cần tương tác ngoài app, như system settings/permission dialogs, nhưng test phụ thuộc OS/language/OEM nhiều hơn.
- Thử số lượng **tối thiểu** các system-dialog E2E trong gate quan trọng; không chạy mọi permutation trên mọi PR.

Đặc biệt khi app dùng **hybrid Compose + Views**, kiểm navigation/focus giữa hai hệ UI với một ít instrumented tests, tránh giả test Compose component đủ kiểm full app.

## 8. iOS: Swift XCTest, networking integration và UI automation

### 8.1. Swift: unit test cho một domain invariant

Tình huống giống Android: transaction lưu phiếu có `operationID`, `accountID` và `payloadHash`; cùng ID/payload là retry, không phải operation mới.

```swift
import Foundation
import XCTest

struct QueuedOperation: Equatable {
    let accountID: String
    let operationID: String
    let payloadHash: String
}

enum QueueDecision: Equatable {
    case create
    case duplicate
    case rejectAccountMismatch
    case rejectPayloadMismatch
}

func decideQueue(
    incoming: QueuedOperation,
    existing: QueuedOperation?
) -> QueueDecision {
    guard let existing else { return .create }
    guard incoming.accountID == existing.accountID else {
        return .rejectAccountMismatch
    }
    guard incoming.operationID == existing.operationID else {
        return .create
    }
    guard incoming.payloadHash == existing.payloadHash else {
        return .rejectPayloadMismatch
    }
    return .duplicate
}

final class QueueDecisionTests: XCTestCase {
    private let old = QueuedOperation(
        accountID: "A",
        operationID: "OP-42",
        payloadHash: "hash-42"
    )

    func testDuplicateDoesNotCreateSecondOperation() {
        XCTAssertEqual(decideQueue(incoming: old, existing: old),
                       .duplicate)
    }

    func testMismatchCannotModifyOldOperation() {
        let changed = QueuedOperation(
            accountID: "A", operationID: "OP-42",
            payloadHash: "different-hash"
        )
        XCTAssertEqual(
            decideQueue(incoming: changed, existing: old),
            .rejectPayloadMismatch
        )
    }

    func testAccountIsolation() {
        let b = QueuedOperation(
            accountID: "B", operationID: "OP-42",
            payloadHash: "hash-42"
        )
        XCTAssertEqual(
            decideQueue(incoming: b, existing: old),
            .rejectAccountMismatch
        )
    }
}
```

Đây là **XCTest unit tests chạy trên Mac/simulator theo cấu hình target**, không xác minh SQLite/Core Data thực hoặc hành vi OS. Với project mới, **Swift Testing** (`@Test`, `#expect`) cũng phù hợp cho unit tests trong Xcode hỗ trợ; chọn framework theo deployment, CI và khả năng dùng chung code, không ép rewrite toàn bộ XCTest khi vẫn hữu ích. <https://developer.apple.com/documentation/xcode/testing>

### 8.2. Kiểm HTTP decoding và status không chờ backend production

Với `URLSession`, inject `URLSessionConfiguration`/custom `URLProtocol` trong tests để giả lập response 503, timeouts và malformed JSON. Ví dụ **network integration ở tầng client adapter**:

```swift
import Foundation
import XCTest

final class StubURLProtocol: URLProtocol {
    override class func canInit(with request: URLRequest) -> Bool {
        request.url?.host == "api.example.invalid"
    }

    override class func canonicalRequest(
        for request: URLRequest
    ) -> URLRequest {
        request
    }

    override func startLoading() {
        guard let url = request.url,
              let response = HTTPURLResponse(
                  url: url,
                  statusCode: 503,
                  httpVersion: nil,
                  headerFields: ["Content-Type": "application/json"]
              ) else {
            client?.urlProtocol(self, didFailWithError: URLError(.badURL))
            return
        }

        client?.urlProtocol(self, didReceive: response,
                            cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(
            self,
            didLoad: Data(#"{"error":"unavailable"}"#.utf8)
        )
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}

final class NetworkAdapterTests: XCTestCase {
    func testHTTP503IsObservable() async throws {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [StubURLProtocol.self]
        let session = URLSession(configuration: configuration)
        defer { session.invalidateAndCancel() }

        let url = URL(string: "https://api.example.invalid/forms")!
        let (_, response) = try await session.data(from: url)
        XCTAssertEqual(
            (response as? HTTPURLResponse)?.statusCode,
            503
        )
    }
}
```

**Giới hạn:** test này xác nhận URL loading adapter và mock HTTP transport, chưa chứng minh repository phân biệt 503/retry, chưa chứng minh TLS/ATS certificate thực hay API backend. Với background `URLSession`, behavior/callback cần **device/integration tests** riêng; custom `URLProtocol` không thay được mọi network subsystem hoặc background transfer behavior của iOS.

### 8.3. Core Data/SwiftData và migration

Các failure modes cần integration:

1. Tạo local record trong transaction, crash/relaunch rồi mở vẫn thấy.
2. Unique constraints/merge policy khi push và API refresh cùng ghi một event.
3. Migration từ **schema phiên bản đã release**, không chỉ tạo empty store theo schema mới.
4. File/protected storage khi thiết bị bị khóa hoặc scene background.
5. Account A logout → local queries của B không trả record của A; policy purge/retain được tôn trọng.

**In-memory persistence tests** hữu ích để kiểm predicate/merge, nhưng **không phát hiện tất cả lỗi migration, disk encryption, file protection và crash recovery**. Các rủi ro đó cần fixture store có dữ liệu và thiết bị/simulator.

### 8.4. UI automation với XCUIApplication

```swift
import XCTest

final class SaveFormUITests: XCTestCase {
    @MainActor
    func testSaveFailureHasReadableFeedback() {
        let app = XCUIApplication()
        app.launchArguments += [
            "-ui-testing",
            "-fixture-save-error"
        ]
        app.launch()

        let saveButton = app.buttons["save-form"]
        XCTAssertTrue(
            saveButton.waitForExistence(timeout: 5)
        )
        saveButton.tap()

        let feedback = app.staticTexts["save-error"]
        XCTAssertTrue(
            feedback.waitForExistence(timeout: 5)
        )
    }
}
```

Ứng dụng phải hỗ trợ các launch arguments trên **test target/fixture seam** và đặt `accessibilityIdentifier` tương ứng. Không coi đối số `-ui-testing` là biện pháp xác thực cho bản phát hành; test mode không được biến thành **bypass entitlement/auth/permission nguy hiểm có thể kích hoạt trong bản production**.

Test UI này xác nhận user được thấy lỗi khi lưu, không chứng minh backend có một event/DB unique. Đó là lý do nó đi **cùng** unit/integration tests, không nhân đôi mọi trường hợp domain vào UI.

### 8.5. XCTest UI và animation, keyboard, dynamic type

Để giảm flaky:

- Tìm elements theo `accessibilityIdentifier`/semantic role thay vì “nút thứ ba từ dưới”.
- Chờ **điều kiện quan sát được** bằng `waitForExistence(timeout:)`, không sleep một khoảng đoán.
- Tạo fixture dữ liệu/reset per test để tránh trạng thái từ bài trước.
- Test keyboard, focus, sheet, nav stack và Dynamic Type trên các cỡ màn có ý nghĩa.
- Với animation/polling async, bật test clock hoặc test-specific deterministic state khi phù hợp, không che mất hành vi thật.
- Đừng chụp screenshot golden cho mọi pixel trên mọi simulator: thay đổi font/locale/OS sẽ gây nhiễu; chỉ snapshot những layout cần guard.

### 8.6. Test background và scene lifecycle

Khi ứng dụng lên background hoặc bị OS terminate, không có bảo đảm mọi `Task`, background URLSession hoặc BGTaskScheduler sẽ chạy đúng thời điểm. Chia test thành:

- **Unit**: cancellation semantics, idempotent operation state, session fence.
- **Integration**: persistent state, operation resumption, background URLSession delegate mapping khi phù hợp.
- **Device E2E**: force app background/relaunch, network toggles, dữ liệu nhất quán; phải định nghĩa điều kiện có thể kiểm soát.

**Không dùng một sleep cố định chờ BGTaskScheduler fire rồi gọi đó là pass/fail tuyệt đối.** Thiết kế phải chịu việc tác vụ bị trì hoãn/hủy, và test kiểm **tính an toàn + khả năng tiếp tục**, không chỉ thời điểm scheduler chạy.

## 9. E2E: chọn một số hành trình chứa ranh giới khó nhất

### 9.1. E2E scenario cho offline-first

```mermaid
sequenceDiagram
    actor Tester
    participant A as Android app
    participant Local as Room outbox
    participant API as Staging backend
    participant DB as Staging database
    Tester->>A: Login account A; disable network
    Tester->>A: Create form with operation OP-42
    A->>Local: Persist form + outbox atomically
    Tester->>A: Kill/relaunch app
    Tester->>A: Enable network
    A->>API: POST form with OP-42
    API->>DB: Idempotent transaction; commit once
    API--xA: ACK response lost
    A->>API: Retry POST same OP-42
    API-->>A: Already accepted, same logical result
    A->>Local: Mark OP-42 ACKED
    Tester->>API: Query account A forms
    API-->>Tester: Exactly one new form
```

Hành trình này phải có **khả năng chủ động tạo mất ACK ở môi trường staging**, không ngắt mạng ngẫu nhiên rồi hy vọng trùng thời điểm. Khi viết E2E, reset environment/fixture, giữ operation ID và capture `serverRowCount`/outbox trạng thái. Nếu test dùng fake API thay staging DB thì nó là UI/integration, **không đủ chứng minh server idempotency**.

### 9.2. E2E tài khoản A/B

```text
Precondition:
    Test account A owns private form F-19.
    Test account B has no permission to F-19.

Steps:
    A logs in; opens F-19; logs out.
    B logs in on same device without clearing all app data.
    B opens recently-used list and deep link to F-19.

Assertions:
    B cannot see A's private title/content.
    Backend returns unauthorized/not found according to policy.
    Local cache is scoped to current session/account.
    Back navigation cannot reveal A's previous screen.
```

Nên có **unit** session-epoch reducer, **integration** scoped DB/access API tests và **một** E2E đổi account. Không cố viết một E2E cho mọi API resource nếu backend authorization policy được kiểm bằng contract/integration suite.

### 9.3. E2E liên quan Store/Push/Location

- **Play Billing / StoreKit:** dùng sandbox/license testers, không thu tiền thật. Test pending/complete/refund/restore và entitlement backend, không chạy mọi biến thể gia hạn dài ngày trên PR.
- **Push:** provider sandbox hoặc test push, OS permission, foreground/background, deep link; không giả provider accepted = user saw.
- **Location:** fake location cho logic/geofence decision; một vài device tests cho permission/background khi cần, không đưa tọa độ người dùng thật vào fixture.
- **Camera/media:** sample assets được cấp phép, giới hạn bộ nhớ, orientation, denial/cancel/retry; một số device tests trên phần cứng thật nếu chức năng critical.
- **App links/deep links:** điều hướng thật từ outside app; kiểm URL matching và authorization, không chỉ router unit test.

### 9.4. Không đặt nhiều dữ liệu thật vào E2E environment

Môi trường test phải có account/test secrets riêng, database reset/isolated tenant, cleanup sau test, dữ liệu giả không chứa PII và quota cho provider. Nếu test email/push phải dùng test inbox/test device tokens; không gửi thông báo tới khách hàng production.

### 9.5. Test contract xuyên backend và client

Đừng đợi E2E mới phát hiện backend đổi JSON key từ `formId` thành `id`. Dùng **contract/schema tests**:

```text
Backend contract: formStatus = DRAFT | SYNCING | SYNCED | CONFLICT
Android serializer: rejects unknown/invalid state safely
iOS Codable mapper: handles nullable/deprecated fields

Contract test:
    API emits a response matching published schema
    client deserializers accept supported variants
    incompatible change fails before UI E2E
```

Đối với API backward compatibility, hãy kiểm app version cũ thường còn được cài ở thiết bị. Không bắt buộc E2E mọi build cũ trong mỗi PR; dùng schema/contract matrix và pre-release compatibility tests tập trung những breaking changes.

## 10. Ma trận môi trường: emulator, simulator và thiết bị thật

### 10.1. Rủi ro không phân đều theo hệ điều hành

| Nhóm rủi ro | Android | iOS | Lớp thử ưu tiên |
|---|---|---|---|
| Business validation | Kotlin/JVM | Swift unit | Unit/host |
| DB constraints/migration | Room/SQLite | Core Data/SwiftData/SQLite | Integration + migration fixtures |
| Compose/SwiftUI view state | Compose semantics | SwiftUI + XCTest UI | UI |
| Permission/system dialogs | Runtime permissions/OEM | TCC authorization/settings | Device UI |
| Background scheduling | WorkManager/FGS | BGTaskScheduler/background URLSession | Adapter integration + device |
| Process death | Activity recreation/process kill | Scene/app termination | UI/device/E2E |
| Push notification handling | FCM+NotificationManager | APNs+UNUserNotificationCenter | Integration + selected device |
| Billing | Play Billing Sandbox | StoreKit sandbox | Contract + sandbox E2E |
| Accessibility | TalkBack/font scale | VoiceOver/Dynamic Type | UI/manual+automation |
| Size variants | Tablet/foldable/multiwindow | iPhone/iPad/split view | Representative device matrix |

Một số lỗi là **platform-independent logic** và chỉ cần được kiểm ở core module/domain của từng codebase hoặc shared module; lỗi SDK/capability thì phải có test **trên nền tảng thực**, không suy “Android đã xanh thì iOS chắc đúng”.

### 10.2. Chọn môi trường theo đặc điểm lỗi

- **Local unit runner:** tốt cho fast feedback, pure logic, serialization với fake.
- **Android emulator:** tốt cho permission, rotation, lifecycle, Compose UI, Room, regression CI.
- **iOS Simulator:** tốt cho XCTest, SwiftUI, kích thước màn, nhiều luồng UI; không giả toàn bộ khả năng phần cứng.
- **Thiết bị thật:** camera, Bluetooth/NFC, sensors, background restrictions, pin/memory, OEM differences, biometrics, App/Play service behavior đặc thù.
- **Staging backend:** kiểm transaction, auth, migrations và compatibility xuyên client/server.
- **Sandbox provider:** chỉ khi cần hành vi Play Billing/StoreKit/APNs/FCM/PSP có tính thực tế; không mặc định mọi CI build cần một mua hàng sandbox.

### 10.3. Không cần nhân chéo toàn bộ tổ hợp

Nếu có 5 phiên bản OS × 4 kích cỡ × 3 trạng thái mạng × 2 orientation × 4 trạng thái permission = **480 tổ hợp** chỉ cho một nền tảng. Test toàn bộ trên mỗi PR vừa tốn kém vừa làm suite không đáng tin. Thay vào đó:

1. **Bắt buộc** test trên min supported OS, current target-representative OS và các OS có bug history.
2. Chọn một số **pairwise/representative combinations** có khả năng bắt lỗi tương tác; không gọi pairwise là đảm bảo mọi lỗi ba chiều.
3. Dành **device-specific E2E** cho crash/privacy/payment/camera/background critical.
4. Chạy coverage rộng hơn ở **nightly/release** và trên production telemetry sau phát hành.
5. Khi có incident theo model/OEM mới, **bổ sung đúng cấu hình đó** vào test matrix.

### 10.4. Device matrix minh họa cho một tuần phát hành

| Môi trường | Case đại diện | Thời điểm |
|---|---|---|
| Android emulator, phiên bản hỗ trợ thấp | Login, migration, basic form | Merge/nightly |
| Android emulator, phiên bản mới | Permission, Compose, insets, navigation | PR smoke/merge |
| Android tablet hoặc foldable thật | Adaptive UI, camera, landscape | Pre-release |
| Android hãng có giới hạn background thực | Retry/sync sau background | Nightly/manual pre-release |
| iPhone Simulator bản iOS thấp còn hỗ trợ | SwiftUI navigation, data migration | Merge |
| iPhone Simulator bản iOS mới | Form keyboard, state, layout | PR smoke/merge |
| iPad thật | Split view, media, large text | Pre-release |
| iPhone thật | Camera, push/deep link, background | Nightly/pre-release |

Đây là **gợi ý**, không phải lịch bắt buộc. Thiết bị thực và phiên bản phải đến từ product's support matrix và crash/usage telemetry; tránh gắn cứng số phiên bản đã lỗi thời vào bài học như một chuẩn vĩnh viễn.

## 11. Phân bổ theo PR, merge, nightly và pre-release

### 11.1. Mục tiêu là nhanh ở PR nhưng đủ bằng chứng trước release

Một bộ test 2 giờ trong mọi PR khiến developer chờ lâu, thường có xu hướng bỏ qua. Một PR chỉ có unit tests 30 giây thì lại có thể bỏ sót lỗi schema/permission. Giải pháp thường là **test stages**:

| Giai đoạn | Mục tiêu | Bộ test ưu tiên | Mức gate |
|---|---|---|---|
| **Local** | Fast feedback ngay khi sửa code | Changed unit tests, linter, static checks | Developer feedback |
| **PR** | Chặn regression sớm và có lý do | Unit core + critical integration + UI smoke nhỏ | Required |
| **Merge/mainline** | Kiểm tương tác các thay đổi | Full unit + integration + nhiều UI flows | Required before merge/release candidate |
| **Nightly** | Mở rộng device/network/async variation | Full UI, targeted E2E, stress, migration, sandbox | Report, block release khi rủi ro cao |
| **Pre-release** | Kiểm phân phối và platform thực | Real devices, upgrade, billing sandbox, security/a11y/perf | Release gate |
| **Production** | Phát hiện rủi ro ngoài test lab | Crash/ANR/metrics, canary/rollout | Rollback/hold release theo tín hiệu |

**Không có tỷ lệ test tuyệt đối**: app chỉ có CRUD offline sẽ phân bổ khác app nhiều camera, vị trí/background, thanh toán và login liên hệ backend. Nhưng **bảo vệ dữ liệu, quyền và idempotency** phải có test chạy thường xuyên, không chỉ chờ “cuối sprint”.

### 11.2. Ví dụ ngân sách wall-clock với ba CI lanes

Một pipeline minh họa có 3 runners chạy song song:

| Stage | Runner A | Runner B | Runner C | Overhead giả định | Critical path |
|---|---|---|---|---:|---:|
| PR | Unit **2 phút** | Integration **6 phút** | UI smoke **8 phút** | 2 phút | **10 phút** |
| Merge | Unit **3 phút** | Integration **13 phút** | UI **18 phút** | 3 phút | **21 phút** |
| Nightly | Full integration **35 phút** | Device matrix **75 phút** | E2E **55 phút** | 10 phút | **85 phút** |
| Pre-release | Upgrade/migration **90 phút** | Real device runs **180 phút** | Sandbox journeys **120 phút** | 20 phút | **200 phút** |

Với các tác vụ độc lập, critical path xấp xỉ:

```text
WallClock = pipeline overhead + max(lane durations)

PR       = 2  + max(2, 6, 8)     = 10 minutes
Merge    = 3  + max(3, 13, 18)   = 21 minutes
Nightly  = 10 + max(35, 75, 55) = 85 minutes
Release  = 20 + max(90, 180, 120) = 200 minutes
```

Đây là **bài toán năng lực CI giả định**, không phải thời lượng chuẩn của công cụ. Khi stages phụ thuộc nhau, build/simulator boot chậm, thiếu runners hoặc test tranh chấp tài nguyên, **không được lấy max** đơn giản; phải mô hình hóa dependency graph, queue time và cache. Độ lệch p95 thường quan trọng hơn số phút chạy nhanh nhất.

### 11.3. PR selection không được bỏ invariant trọng yếu

Một chiến lược hiệu quả:

- **Always-run core**: auth/account scope, outbox idempotency, entitlement, data migrations/contracts có rủi ro cao.
- **Changed-code selection**: UI/module-specific tests khi PR chạm code liên quan.
- **Dependency impact**: khi đổi networking/shared repository/core schema, chạy rộng hơn theo consumers.
- **Small UI smoke**: app launch, login, form create, error/retry, navigation chính.
- **Escalation rule**: thay manifest/permission, target SDK, build config, navigation/deep links, crypto/auth, DB schema → yêu cầu suite tương ứng.

Đừng chỉ kiểm tên file thay đổi, vì một thay đổi trong interceptor/session có thể làm hỏng các màn không được sửa trực tiếp. Một đường CI chọn test có **bằng chứng dependency map** và fall back full suite khi không chắc.

### 11.4. Gates theo rủi ro

Ví dụ policy:

1. **P0/privacy/security/data-loss invariant**: phải có test green và review bằng chứng thích hợp trước merge/release; không được quarantine một test đang phát hiện lỗi nghiêm trọng mà vẫn ship.
2. **P1/core flow**: integration/UI smoke phải green; nếu flaky cần điều tra trong sprint, giữ workaround release minh bạch.
3. **P2/secondary UX**: có thể chuyển test tốn thời gian sang nightly với biện pháp quan sát, trừ khi thay đổi liên quan trực tiếp.
4. **P3/cosmetic**: unit/snapshot ở phạm vi hợp lý, không phải blocker E2E toàn bộ sản phẩm.

**Không được đánh đồng flaky với test vô giá trị**. Khi một bài privacy gate thỉnh thoảng đỏ, phải chứng minh đó là lỗi test/hạ tầng hay lỗi race thật trong app trước khi nới gate.

### 11.5. Thời điểm test chọn theo rủi ro release

Tăng test theo thay đổi:

| Loại thay đổi | Bộ test bổ sung cần cân nhắc |
|---|---|
| Tối ưu text label | UI semantics/accessibility/locale |
| Đổi schema Room/Core Data | Migration fixture từ các versions đã release |
| Đổi refresh token/SSO | Auth concurrency, session isolation, deep-link tests |
| Đổi WorkManager BG policy | Background/device recovery tests |
| Đổi camera/file provider | Permission/rotation/storage/device tests |
| Đổi push payload format | Backend contract, inbox dedup, tap routing |
| Đổi IAP/StoreKit/Play SDK | Sandbox purchases, restore, pending/refund |
| Đổi min/target OS/SDK | Platform compatibility, permission/settings, release device matrix |
| Đổi UI framework Compose/SwiftUI | Navigation, focus, back stack, a11y, screenshots |

Rủi ro không thay đổi theo số dòng code: một dòng thay đổi identity token hoặc permission có thể nguy hiểm hơn 500 dòng đổi màu.

## 12. Flaky tests: đo, phân loại và sửa thay vì giấu

### 12.1. Phân biệt false alarm và regression thật

Một test đỏ không đồng nghĩa app luôn lỗi; một test xanh cũng không chứng minh không có bug. Phải phân loại:

| Phân loại | Dấu hiệu | Hành động |
|---|---|---|
| **Product regression** | Hành vi sai khi chạy có kiểm soát, tái hiện | Sửa app; test là guard |
| **Test bug** | Oracle sai, fixture/setup hỏng, query sai | Sửa test |
| **Environmental flake** | CI runner/simulator boot, network/sandbox unavailable, quota | Ổn định môi trường, retry infra có kiểm soát |
| **Concurrency/race flake** | Order/timing khác nhau gây assertion sai | Điều tra vì có thể là **bug thật** trong app |
| **Legitimate platform variation** | OS/locale/Firebase/notification behavior khác | Chọn invariant đúng, cấu hình test matrix |

**Không luôn “rerun 3 lần, nếu một lần xanh thì merge”**: một race gây mất dữ liệu có thể chỉ lộ 1% executions. Quarantine chỉ khi có owner, ticket, deadline, risk assessment và suite thay thế; không quarantine critical auth/data/financial tests rồi tuyên bố release an toàn.

### 12.2. Tính tỷ lệ trên đúng mẫu số

Giả sử một suite được chạy **240 lần** ở CI; trong đó **12 executions báo đỏ**, sau khi điều tra:

- **9 executions** do fixture/network test environment không ổn định, không phải behavior app.
- **3 executions** do regression thực sự.

```text
Observed red execution rate = 12 / 240 = 5.00%
Environment-related red rate = 9 / 240 = 3.75%
Confirmed regression red rate = 3 / 240 = 1.25%
```

Đây là **tỷ lệ executions**, không phải “9 bài flaky” hay “3 production bugs”. Nếu người viết báo cáo “test cases pass rate” phải định nghĩa mẫu số khác (số cases duy nhất, số run, số reruns). Đừng dùng chỉ số pass sau retry để che tỷ lệ đỏ ban đầu.

### 12.3. Nguyên nhân thường gặp trong mobile

- **Sleep cố định** chờ response/animation; CI device load biến thiên.
- Dựa vào **thứ tự** các test hoặc DB/token/staging state từ case trước.
- Dùng API/provider thật cho test màn có thể fake.
- Chạy nhiều jobs cùng account và cùng fixture ID gây dữ liệu tranh chấp.
- Dựa vào clock/tz/locale máy chạy.
- Test tìm nút theo text chưa bản địa hóa hoặc index vị trí.
- Thiết bị/simulator không reset permission/app data đủ mức.
- Chờ background task đúng deadline mặc dù OS không đảm bảo.
- Dùng production push/OTP/sandbox payment có rate limits trong mọi PR.
- Assertion nhìn thấy banner OS vốn có thể bị user/Focus/notification settings suppress.

### 12.4. Bản sửa test có ý nghĩa

| Triệu chứng | Sửa căn bản |
|---|---|
| `Thread.sleep(2000)` thỉnh thoảng đỏ | Await state / virtual clock / test dispatcher |
| Test B phụ thuộc dữ liệu test A | Fixture isolated DB/schema/account per test |
| Chờ server staging “có thể online” | Fake server cho integration; staging E2E riêng |
| Tap nhầm field sau đổi font | AccessibilityIdentifier/semantics ID |
| Retry làm assertion count sai | Assert logical side effects, not transport count |
| Clock đổi DST/UTC | Inject clock, explicit timezone |
| Thường đỏ khi có hai CI jobs | Unique account/tenant/operationId, isolated resources |
| Background worker không fire đúng phút | Assert eventual state or deterministic worker adapter |
| Snapshot khác device DPI/font | Targeted devices, stable config, behavior assertions |
| Emulator permission dialog khác | Platform-aware assertions, limited OS matrix |

### 12.5. Rerun có ích nhưng không được đánh tráo

Được phép dùng **rerun để chẩn đoán** và giảm downtime khi xác nhận là infrastructure flake, nhưng lưu cả lần chạy đầu và rerun trong telemetry. Gate nên phân biệt:

```text
Initial result: FAIL
Rerun result: PASS
Classification: intermittent; investigation still open
```

Không gắn nhãn `PASSED` tuyệt đối nếu có **rủi ro app behavior race** chưa hiểu. Trong phạm vi payment/privacy/data-loss, flaky phải được xử lý như bằng chứng cần điều tra, không phải tiếng ồn có thể bỏ qua.

## 13. Coverage, mutation, telemetry và kiểm soát chất lượng

### 13.1. Code coverage có tác dụng gì?

**Line/branch coverage** cho biết mã đã được chạy qua, không chứng minh assert đúng. Coverage 95% vẫn có thể không test trường hợp **server đã commit nhưng mất ACK**; còn coverage thấp ở một UI generated file không nhất thiết là rủi ro cao.

Nên dùng coverage để:

- Phát hiện **unexecuted branches** trong code mới.
- Gợi ý thiếu tests ở state machine/error handling/permission.
- Theo dõi module nào có **lỗ hổng test thực** sau refactor.

**Không chỉ yêu cầu “toàn repo 80%” rồi tuyên bố bảo mật đã đạt**. Áp dụng risk-specific branch/invariant coverage cho code quan trọng, kết hợp integration/E2E evidence. Tỷ lệ 80% nếu có là **team threshold tùy chọn**, không phải chuẩn Android/Apple.

### 13.2. Mutation testing giúp kiểm chất lượng assertions

Ví dụ unit test `retryCount <= 3` chạy nhưng không assert đúng điều kiện biên. Mutation tool đổi `<=` thành `<`; nếu test vẫn xanh, chứng tỏ **assert/fixtures không phân biệt behavior này**. Dùng mutation testing có chọn lọc cho pure domain/high-risk reducers, tránh chạy toàn bộ UI E2E mutation trên mỗi PR vì chi phí lớn.

### 13.3. Từ incident production về test portfolio

Khi production phát hiện “A logout, B login nhưng push A vẫn mở F-19”:

1. Chặn lộ dữ liệu/giảm thiểu tác động, điều tra root cause.
2. Tạo **unit** session generation race test.
3. Tạo **integration** cache/account-scoped query test.
4. Tạo **device UI** scenario nếu back stack/deep link là nguyên nhân.
5. Tạo **một E2E** cho tuyến account switch quan trọng nếu suite hiện chưa có.
6. Ghi lại incident ID, test IDs, lớp bảo vệ và nơi test chạy trong CI.

Không đổ tất cả regressions vào E2E: đó là cách khiến suite tăng không kiểm soát. Chọn **tầng phát hiện tốt nhất theo nguyên nhân thật**.

### 13.4. Chất lượng release không chỉ là test pass

Một release gate có thể bao gồm:

- Tình trạng **critical invariants** và kết quả suite trên target SDK/OS.
- Crash-free sessions, ANR/hangs, cold start, jank, memory regressions.
- Privacy/security review, permission flows, backup/local storage handling.
- Rollout/canary metrics, rollback plan và version compatibility.
- Store policy, accessibility, billing sandbox và deep link verification khi áp dụng.
- Số bug P0/P1 còn mở và risk acceptance được phê duyệt.

Một E2E green khi staging đang healthy **không đảm bảo production khỏe** sau phát hành; production observability bổ sung chứ không thay test.

### 13.5. Dashboard nên có những trường nào?

```text
Risk ID
Business capability
Owner / platform(s)
Severity, exposure, likelihood
Controls and test case IDs
Test level(s), environment(s)
Last green timestamp and build SHA
Flaky executions / total executions
Mean + p95 runtime
Known blind spots
Recent incidents linked
Release block / accepted residual risk
```

Để dashboard dùng được, dữ liệu cần tự động từ CI/test reports khi có thể, còn **risk justification** do nhóm chịu trách nhiệm. Không tốn công duy trì “100% traceability” giả với hàng trăm rows không ai rà lại.

## 14. Ma trận 90 trường hợp kiểm thử theo rủi ro

Các test IDs `TS-001` đến `TS-090` là **đề xuất lựa chọn và kết quả kỳ vọng**, không phải 90 bài E2E cần chạy trên mọi PR. Chọn **tầng thấp nhất có tín hiệu**, thêm integration/device tests cho đúng ranh giới và một số sentinel journeys. Khi một test có nhiều loại phụ thuộc, ghi mục tiêu và môi trường cụ thể trong test spec.

### 14.1. Mô hình rủi ro và phân loại loại test

| ID | Trường hợp / oracle | Tầng trọng tâm |
|---|---|---|
| TS-001 | R-01 tính `L4 × I5 × E3 = 60` | Unit/portfolio |
| TS-002 | R-08 tính `L4 × I1 × E3 = 12` | Unit/portfolio |
| TS-003 | Một rủi ro privacy điểm thấp vẫn có hard gate | Review/security |
| TS-004 | Mỗi risk ID có ít nhất một test evidence/acceptance | Traceability review |
| TS-005 | UI flow với fake server không bị ghi nhãn “full backend E2E” | Test inventory |
| TS-006 | Unit on-device không mặc nhiên là UI E2E | Test inventory |
| TS-007 | Một E2E không được cộng thành bốn case chỉ vì chạm nhiều tầng | Reporting |
| TS-008 | Rủi ro thay đổi theo incident mới, priority được cập nhật | Risk review |
| TS-009 | Critical auth test không bị bỏ vì changed-file selection | CI configuration |
| TS-010 | Test oracle mô tả business outcome, không chỉ method-call count | Peer review |

### 14.2. Unit/domain: invariants và edge cases

| ID | Trường hợp / oracle | Tầng trọng tâm |
|---|---|---|
| TS-011 | Save OP-42 cùng ID/payload retry → `AlreadyQueued` | Kotlin/Swift unit |
| TS-012 | OP-42 cùng ID, payload đổi → conflict | Unit |
| TS-013 | Account B callback dùng dữ liệu A → reject | Unit |
| TS-014 | Rev 8 tới sau rev 9 → projection không rollback | Unit |
| TS-015 | Validation rỗng, Unicode, max length, whitespace đúng | Unit table-driven |
| TS-016 | Refresh token concurrent requests → một refresh theo policy | Unit concurrency |
| TS-017 | Retry due chính xác trước/bằng/sau deadline | Fake clock unit |
| TS-018 | Cancellation không bị bắt nhầm thành generic network error | Unit async |
| TS-019 | Purchase pending → không grant credits | Unit entitlement |
| TS-020 | Refund/revocation → không giữ paid feature từ giao dịch đó | Unit entitlement |

### 14.3. Database/storage/HTTP integration

| ID | Trường hợp / oracle | Tầng trọng tâm |
|---|---|---|
| TS-021 | Hai inserts cùng account+operation ID → một row | Room/SQLite integration |
| TS-022 | Same ID khác payload → detected mismatch, không silent overwrite | Repository+DB |
| TS-023 | Lưu form + outbox atomic, crash không còn dữ liệu nửa chừng | Persistent DB integration |
| TS-024 | Migration v7→v8 giữ phiếu, attachments, outbox | Migration test |
| TS-025 | Database reset/purge account A không xóa B | DB integration |
| TS-026 | HTTP 503 parse thành retryable error, không success | HTTP adapter |
| TS-027 | HTTP 401 refresh/reauth theo contract, không vòng lặp vô hạn | Repository integration |
| TS-028 | Response DTO thiếu optional field được xử lý an toàn | Contract/serialization |
| TS-029 | Multipart file upload retry không tạo file server duplicate | Client+server integration |
| TS-030 | Concurrent local updates dùng transaction, không lost update | DB concurrency |

### 14.4. Android platform và UI

| ID | Trường hợp / oracle | Tầng trọng tâm |
|---|---|---|
| TS-031 | Compose Save button hiện và click hoạt động | Compose UI |
| TS-032 | Compose form required field hiển thị lỗi, focus đúng | Compose UI |
| TS-033 | Keyboard hiện không che nút submit quan trọng | Android device UI |
| TS-034 | Screen rotation giữ bản nháp theo lifecycle policy | Android instrumented |
| TS-035 | Process death/recreate dùng SavedState/DB đúng | Android device/integration |
| TS-036 | Permission camera denied → màn fallback, không crash | Android UI/permission |
| TS-037 | Permission được cấp lại qua Settings → UI cập nhật | Android device UI |
| TS-038 | WorkManager retry giữ operation ID khi constraints đổi | Worker integration |
| TS-039 | Logout A hủy account-scoped work, không dùng token B | Worker+auth integration |
| TS-040 | Android app links mở resource đúng và có auth check | Android device E2E |

### 14.5. iOS platform và UI

| ID | Trường hợp / oracle | Tầng trọng tâm |
|---|---|---|
| TS-041 | Swift reducer duplicate/save conflict giống Android rule | XCTest unit |
| TS-042 | URLSession 503 mock trả đúng status/error mapping | URLProtocol integration |
| TS-043 | SwiftUI form validation message có accessibility identifier | XCTest UI |
| TS-044 | Dynamic Type lớn không cắt CTA chính | iPhone/iPad UI |
| TS-045 | VoiceOver đọc nhãn và thứ tự form hợp lý | UI/accessibility |
| TS-046 | Scene background rồi foreground vẫn thấy draft | iOS lifecycle integration |
| TS-047 | Core Data migration từ store fixture giữ dữ liệu | Persistence integration |
| TS-048 | App relaunch sau force terminate giữ outbox pending | iOS device |
| TS-049 | Camera permission denied/allowed route đúng | iOS device UI |
| TS-050 | Deep link từ ngoài app từ chối resource A dưới session B | iOS device E2E |

### 14.6. Network/backend/auth và offline E2E

| ID | Trường hợp / oracle | Tầng trọng tâm |
|---|---|---|
| TS-051 | Backend POST OP-42 trùng → một business record | Server integration |
| TS-052 | Client mất ACK rồi retry → cùng ID, một logical record | Targeted staging E2E |
| TS-053 | App lưu offline, force relaunch, reconnect → eventual sync | E2E |
| TS-054 | A login/logout/B login không lộ A cache/back stack | Auth E2E |
| TS-055 | Backend 403 dù deep link có resource ID hợp lệ | API authorization integration |
| TS-056 | Token refresh lỗi → không gửi retry với token người khác | Security integration |
| TS-057 | Time zone/DST không làm trễ/quên deadline offline | Unit + integration |
| TS-058 | Large upload/radio interruption không mất dữ liệu nháp | Device E2E |
| TS-059 | Server/client version lệch vẫn tuân schema hỗ trợ | Consumer-provider contract |
| TS-060 | Account A/B dùng same local resource ID không trộn scope | DB+server integration |

### 14.7. Notifications, billing, privacy và sensors

| ID | Trường hợp / oracle | Tầng trọng tâm |
|---|---|---|
| TS-061 | FCM/APNs callback lặp không tăng inbox/badge hai lần | Integration |
| TS-062 | Push được OS hiển thị và app local không double-post | Selected device test |
| TS-063 | User tap notification cũ fetch current resource | Device E2E |
| TS-064 | Play Billing pending không cấp entitlement | Unit + Play sandbox |
| TS-065 | StoreKit pending/Ask to Buy hoàn tất sau app relaunch | iOS sandbox |
| TS-066 | Refund webhook trùng không tạo grant lại | Backend integration |
| TS-067 | Subscription recovered sau grace/hold cập nhật đúng Pro | Sandbox + backend |
| TS-068 | Camera rotation/large file không leak memory/corrupt ảnh | Device performance |
| TS-069 | Location permission approximate/restricted có fallback | Device UI |
| TS-070 | Màn khóa không hiện nội dung riêng tư của tài khoản khác | Privacy device/manual+auto |

### 14.8. CI reliability và quality signals

| ID | Trường hợp / oracle | Tầng trọng tâm |
|---|---|---|
| TS-071 | PR luôn chạy auth/outbox high-risk invariant | CI policy |
| TS-072 | Migration code change tự kích hoạt migration test | CI impact selection |
| TS-073 | PR critical path tính theo runners song song thật | Pipeline metrics |
| TS-074 | Flaky executions được ghi gồm initial fail/rerun result | CI telemetry |
| TS-075 | Test bị lỗi do fixture không bị gọi là app regression | Failure classification |
| TS-076 | Race flake nghiêm trọng không bị tự quarantine rồi merge | Release gate |
| TS-077 | Test input không chứa PII/production push tokens | Security scanning |
| TS-078 | Nightly detect stale API/schema mismatch | Contract/nightly |
| TS-079 | Rollout có crash/ANR/performance alert và rollback plan | Release operations |
| TS-080 | Incident production tạo regression tests đúng tầng | Post-incident review |

### 14.9. Accessibility, device matrix và release gates

| ID | Trường hợp / oracle | Tầng trọng tâm |
|---|---|---|
| TS-081 | TalkBack label màn form đúng, nút nhấn đọc được | Android accessibility |
| TS-082 | VoiceOver focus order đúng, SwiftUI form có labels | iOS accessibility |
| TS-083 | Font scale/Dynamic Type lớn giữ nội dung thiết yếu | Device UI |
| TS-084 | Foldable/tablet/multiwindow không mất trạng thái | Android device |
| TS-085 | iPad split view/rotation không che CTA | iOS device |
| TS-086 | OS hỗ trợ thấp và mới nhất theo project đều launch | Compatibility |
| TS-087 | E2E staging dùng account/test fixtures độc lập | Environment validation |
| TS-088 | Billing sandbox không chạm người dùng/tiền thật | Sandbox safety |
| TS-089 | Không có P0 data-loss/privacy open trước release | Release gate |
| TS-090 | Test reports kèm environment, test ID, build SHA, owner | Traceability |

### 14.10. Mô hình kiểm thử không biến thành số lượng cố định

Ma trận trên chỉ là **danh mục lựa chọn**. Ví dụ team có thể hiện thực `TS-011` bằng 5 unit cases, `TS-052` bằng 1 staging E2E và `TS-033` bằng 2 màn hình/thiết bị; vậy tổng “90 test IDs” **không có nghĩa luôn đúng 90 test methods hoặc 90 executions**. Độ rộng suite phải được đánh giá theo **rủi ro đã được kiểm chứng**, không theo sức nặng của con số.

## 15. Bài thực hành: phân bổ kiểm thử cho lần phát hành ứng dụng kho

### 15.1. Hướng dẫn chung và giả định

Nhóm phát triển **Kho Di Động** có một phiên bản sắp phát hành trên Android và iOS. Backend hỗ trợ login, outbox, quản lý phiếu và account authorization; ứng dụng hỗ trợ offline, camera, push và một chức năng Pro. Người học đóng vai **mobile quality lead** thiết kế portfolio test trong thời gian/hạ tầng có hạn.

Quy tắc:

1. **Nhánh A–F độc lập**, không cộng điểm rủi ro/ngân sách/thời lượng/test runs giữa các nhánh.
2. Risk score trong bài dùng đúng `L × I × E`, với `L,I ∈ [1,5]`, `E ∈ [1,3]`.
3. **Chi phí** trong nhánh B là **effort points tùy ý**, không phải số phút CI; không trộn hai đơn vị.
4. Time budgets trong nhánh C dùng **phút** và giả định các lanes chạy độc lập song song, overhead được cộng đúng một lần.
5. Phần flakiness nhánh D dùng **executions** làm mẫu số, không phải test cases.
6. Khi có hard gate privacy/data-loss, không được “tối ưu tỷ lệ test” để bỏ nó nếu ngân sách thiếu.
7. Những con số và cấu hình chỉ là **dữ liệu học tập**, không phải yêu cầu chính thức của một store hay OS.

### 15.2. Nhánh A — Chấm tám rủi ro

Đội có tám rủi ro độc lập; điểm `L`, `I`, `E` đã được calibration theo rubric của nhóm:

| ID | Failure mode | L | I | E |
|---|---|---:|---:|---:|
| A1 | Retry tạo hai phiếu trên server | 4 | 5 | 3 |
| A2 | Crash app lúc startup sau migration | 4 | 4 | 3 |
| A3 | A logout/B login, lộ dữ liệu A | 3 | 5 | 3 |
| A4 | Refund Pro nhưng quyền không thu hồi | 3 | 5 | 2 |
| A5 | Deep link mở tài liệu không có quyền | 3 | 5 | 2 |
| A6 | Nút xác nhận không đọc được bằng screen reader | 3 | 3 | 3 |
| A7 | Push trùng thành hai banners | 4 | 3 | 2 |
| A8 | Format analytics label sai dấu | 4 | 1 | 3 |

Yêu cầu:

1. Tính **score cho cả tám rủi ro**.
2. Xếp **ba rủi ro có điểm cao nhất** theo thứ tự giảm dần.
3. Có bao nhiêu rủi ro có `score >= 40`?
4. Nếu sửa kiến trúc giúp A1 giảm `L` từ **4 xuống 2** (giả định I/E giữ nguyên), score mới của A1 là bao nhiêu?
5. Có nên bỏ A4/A5 vì chúng thấp điểm hơn A2 không? Giải thích về hard gates.
6. Rủi ro nào phù hợp hơn với **UI accessibility test** thay vì chỉ E2E?

### 15.3. Nhánh B — Chọn bộ test trong 17 effort points

Đây là một **nhánh riêng**, chỉ xét một failure mode nghiêm trọng: **OP-42 gửi lặp sau timeout và tạo phiếu trùng**. Nhóm đã phân tích có bốn cơ chế lỗi cần chứng minh riêng: (a) operation ID không đổi, (b) local DB không có outbox trùng, (c) backend idempotency commit một lần, (d) process death và mất ACK không phá end-to-end reconciliation.

Candidate tests:

| ID | Test | Effort points | Mechanism kiểm chứng |
|---|---|---:|---|
| B-U1 | Unit operation ID/retry reducer | 2 | a |
| B-I1 | Room unique index + transaction integration | 3 | b |
| B-I2 | Backend API/DB idempotency integration | 4 | c |
| B-E1 | Offline save → kill → reconnect → lost ACK → đúng một phiếu staging E2E | 8 | d, đồng thời đi qua a/b/c |
| B-UI1 | Save screen shows error state | 3 | UX error message, không riêng cơ chế a–d |
| B-U2 | Analytics label formatting | 1 | Không liên quan failure mode OP-42 |

Quy tắc quyết định của bài: **phải có bằng chứng trực tiếp cho mỗi cơ chế a,b,c,d**; B-E1 có thể đi qua các ranh giới nhưng **không thay test nhỏ kiểm chứng riêng a,b,c**, vì nếu E2E lỗi rất khó xác định nguyên nhân. Ngân sách đúng **17 effort points**.

Câu hỏi:

1. Chọn bộ test nào để đáp ứng bốn cơ chế và đúng ngân sách?
2. Tổng effort points bằng bao nhiêu?
3. Vì sao không thay B-I2 bằng B-UI1 chỉ vì UI trông dễ nhìn?
4. Nếu ngân sách bị giảm xuống **12** nhưng bốn cơ chế vẫn bắt buộc, có lời giải trong các candidates không? Nhóm phải làm gì?
5. Nếu bỏ bớt E2E và chỉ giữ ba test nhỏ, lỗ hổng nào còn lại?
6. Nếu thêm regression bảo vệ màn error, nó là ưu tiên có thể bổ sung khi nào?

### 15.4. Nhánh C — Tính wall-clock CI với các lanes song song

Nhóm có **3 runners độc lập**, các test lanes của cùng stage có thể chạy song song từ đầu; giả định setup/teardown overhead chỉ tính một lần **sau** khi lane chậm nhất xong, không có queue/dependency ẩn:

| Stage | Lane A | Lane B | Lane C | Overhead |
|---|---:|---:|---:|---:|
| PR | 2 phút | 6 phút | 8 phút | 2 phút |
| Merge | 3 phút | 13 phút | 18 phút | 3 phút |
| Nightly | 35 phút | 75 phút | 55 phút | 10 phút |
| Pre-release | 90 phút | 180 phút | 120 phút | 20 phút |

Câu hỏi:

1. Tính wall-clock cho **mỗi stage** theo giả định.
2. PR có đạt mục tiêu **không quá 10 phút** không?
3. Nếu PR chỉ còn **một runner**, phải chạy ba lanes nối tiếp và vẫn overhead 2 phút, PR mất bao nhiêu phút?
4. PR song song tiết kiệm bao nhiêu phút so với một runner?
5. Stage nào có critical path lâu nhất? Lane nào quyết định?
6. Nếu Lane C của Merge tăng từ 18 lên 24 phút do emulator boot chậm, Merge mới mất bao lâu?
7. Vì sao không dùng công thức `overhead + max(lane)` khi các lanes thực sự có dependency?

### 15.5. Nhánh D — Phân biệt flaky với product regression

Một suite chạy **240 executions** trong 2 tuần. **12 executions đỏ**. Điều tra log cho thấy:

- **9 executions** thất bại vì test fixture/network test environment chưa sẵn sàng (đã loại trừ lỗi behavior của ứng dụng cho đúng dữ kiện bài).
- **3 executions** phát hiện regression thật của chức năng lưu phiếu.
- Phần còn lại **228 executions** xanh ngay lần đầu.

Câu hỏi:

1. Observed **red rate** theo executions là bao nhiêu %?
2. **Environment-related red rate** là bao nhiêu %?
3. **Confirmed regression red rate** là bao nhiêu %?
4. Tỷ lệ executions xanh ngay lần đầu là bao nhiêu %?
5. Nếu sửa triệt để 9 lỗi environment và những yếu tố khác không đổi, observed red rate kỳ vọng theo mẫu số cũ là bao nhiêu %?
6. Có nên rerun rồi coi 3 product regression là “flaky” chỉ vì lần sau xanh không?
7. Một test account leak thỉnh thoảng đỏ có nên quarantine khỏi release gate mà không điều tra không?

### 15.6. Nhánh E — Network attempts khác logical writes

Độc lập với mọi nhánh khác, một thiết bị của account A tạo **12 phiếu khác nhau** ở chế độ offline; mỗi phiếu có một **idempotency key/operation ID riêng**. Khi có mạng:

- App gửi **12 POST attempts ban đầu**.
- Vì một số ACK không chắc chắn, app gửi thêm **5 retry attempts** tương ứng với **năm operation IDs đã có**, **không tạo IDs mới**.
- Backend thực thi **unique idempotency** theo `(accountKey,operationID)`; tất cả 12 logical operations cuối cùng được chấp nhận và commit.
- Không có lỗi ngoài phạm vi mô tả.

Câu hỏi:

1. Có bao nhiêu **distinct operations** từ người dùng?
2. Có bao nhiêu **HTTP POST attempts** tổng cộng?
3. Có bao nhiêu attempts vượt quá số logical operations?
4. Backend tạo đúng bao nhiêu **logical records**?
5. Nếu test assert `POST count == logical record count`, test có đúng không?
6. Test level nào chứng minh **client giữ stable operation ID**, level nào chứng minh **server có unique commit**, level nào chứng minh **process death + resume**?
7. Nếu app gán ID mới cho năm retries, hậu quả có thể là gì?

### 15.7. Nhánh F — Test matrix thiết bị và độ bao phủ cấu hình

Một sprint muốn kiểm trên:

**Android:** 3 nhóm phiên bản OS × 2 form factors × 2 network states, tất cả tổ hợp của ba trục.

**iOS:** 2 nhóm phiên bản OS × 2 form factors × 2 login states, tất cả tổ hợp của ba trục.

Giả định các biến thuộc hai nền tảng không kết hợp chéo thành một app test configuration; Android configs và iOS configs là hai tập độc lập. PR chỉ có thời gian chạy **4 cấu hình đại diện**, nightly có thể chạy đủ mọi cấu hình. Các cấu hình được chọn đã được xác định trước theo rủi ro, không chọn ngẫu nhiên.

Câu hỏi:

1. Android có bao nhiêu combinations?
2. iOS có bao nhiêu combinations?
3. Tổng configurations trên hai nền tảng là bao nhiêu?
4. PR chạy 4 cấu hình đại diện tương đương bao nhiêu % **số cấu hình đầy đủ**?
5. Chạy 4/20 configurations có chứng minh đã giảm 20% rủi ro không?
6. Nếu Android có rủi ro camera ở một OEM cụ thể nhưng OEM không nằm trong các trục trên, cần bổ sung gì?
7. Một số test logic có phải chạy đủ 20 cấu hình không, hay có thể chạy ở host-level?

### 15.8. Sản phẩm nhóm cần nộp

1. Risk register có `ID, L, I, E, score, owner, business impact, existing controls`.
2. Traceability matrix: mỗi rủi ro quan trọng có **unit/integration/UI/E2E rationale** và test oracle rõ.
3. Một sơ đồ offline retry/E2E staging đi qua các ranh giới thực, có rollback/recovery assertions.
4. Một unit test Kotlin hoặc Swift cho domain invariant và một integration test persistence/HTTP.
5. Một UI test Android Compose hoặc iOS XCUIApplication với fake state và accessibility identifiers.
6. Bộ CI stages theo rủi ro với ngân sách, số runners và critical path.
7. Kế hoạch xử lý flakiness/reporting và chính sách release gate không bỏ qua P0.
8. Đáp án các phép tính A–F, ghi rõ giả định và không cộng số từ nhánh khác.
9. Danh sách **test cases đáng làm trước** (chọn từ TS-001..TS-090) và những lỗ hổng còn lại.

## 16. Đáp án và đối chiếu bài thực hành

### 16.1. Nhánh A — Tám điểm rủi ro

Áp dụng đúng `score = L × I × E`:

| Risk | Phép tính | Kết quả |
|---|---|---:|
| A1 | `4 × 5 × 3` | **60** |
| A2 | `4 × 4 × 3` | **48** |
| A3 | `3 × 5 × 3` | **45** |
| A4 | `3 × 5 × 2` | **30** |
| A5 | `3 × 5 × 2` | **30** |
| A6 | `3 × 3 × 3` | **27** |
| A7 | `4 × 3 × 2` | **24** |
| A8 | `4 × 1 × 3` | **12** |

Thứ tự **ba cao nhất: A1 (60) → A2 (48) → A3 (45)**; số rủi ro có `score >= 40` là **3**. Khi A1 cải tiến giảm `L: 4 → 2` và giữ `I=5, E=3` thì **score mới = 2 × 5 × 3 = 30**; đây là **điểm đánh giá lại**, không chứng minh rủi ro giảm từ “60% xuống 30%”.

A4 là tài chính và A5 là authorization/privacy, đều có hậu quả cao nên **không được bỏ qua chỉ vì điểm thấp hơn A2**. Các test security/financial correctness cần hard gate/validation riêng. A6 phù hợp **UI accessibility/semantics/VoiceOver/TalkBack**; không cần một E2E dài qua backend để kiểm nhãn nút.

### 16.2. Nhánh B — Bốn cơ chế, đúng 17 effort points

Theo quy tắc bài: cần test nhỏ riêng cho **a, b, c** và một sentinel **d**; do đó chọn:

```text
B-U1 (unit stable operation ID)          = 2 points
B-I1 (Room uniqueness/transaction)       = 3 points
B-I2 (backend idempotency DB)            = 4 points
B-E1 (offline -> kill -> retry E2E)      = 8 points
                                           --------
Total                                     = 17 points
```

B-UI1 kiểm màn hiển thị lỗi, **không thay** backend idempotency (c) hoặc process-death journey (d). B-U2 analytics formatting không liên quan failure mode đang xét. Với ngân sách **12**, theo giả định bắt buộc có đủ bốn cơ chế và các candidate costs không đổi, **không có giải pháp hợp lệ**; đội phải **xin tăng ngân sách, giảm scope release/đưa rủi ro sang một giai đoạn khác có kiểm soát**, hoặc thiết kế lại test giảm chi phí **mà vẫn giữ bằng chứng**, chứ không tuyên bố “đủ test”.

Nếu bỏ B-E1 chỉ giữ 2+3+4=**9 points**, logic/DB/client-server boundaries đã được test nhưng chưa có bằng chứng **full journey sau process death + lost ACK** hoạt động. B-UI1 (3 points) có thể bổ sung ở **ngân sách UX riêng** khi error feedback là một rủi ro cần bảo vệ; không thể xem nó thay một trong bốn mandatory mechanisms.

### 16.3. Nhánh C — Critical path theo ba runners

```text
PR         = 2  + max(2, 6, 8)     = 10 minutes
Merge      = 3  + max(3, 13, 18)   = 21 minutes
Nightly    = 10 + max(35, 75, 55) = 85 minutes
Pre-release= 20 + max(90, 180, 120) = 200 minutes
```

- PR đạt mục tiêu **không quá 10 phút** nếu giả định ba lanes cùng bắt đầu, overhead đúng 2 phút và không có thời gian queue.
- Một runner phải chạy nối tiếp PR: `2 + 6 + 8 + 2 = 18` phút.
- Chạy song song tiết kiệm **18 − 10 = 8 phút**.
- Pre-release có critical path lâu nhất: **Lane B = 180 phút**, cộng 20 overhead thành 200 phút.
- Nếu Merge Lane C tăng 18 → 24, wall-clock mới = `3 + max(3, 13, 24) = 27` phút.

Nếu giữa các lanes có phụ thuộc hoặc thiếu runners, không lấy `max` độc lập: phải lập **dependency graph**, cộng những giai đoạn tuần tự và chờ queue/build artifacts. Ngay cả trong ví dụ, số phút là **giả định**, cần đo p95 thực ở CI.

### 16.4. Nhánh D — 12 lần đỏ trong 240 executions

```text
Observed red rate:
    12 / 240 × 100 = 5.00%

Environment-related red rate:
    9 / 240 × 100 = 3.75%

Confirmed regression red rate:
    3 / 240 × 100 = 1.25%

First-run green rate:
    228 / 240 × 100 = 95.00%

Hypothetical red rate after removing 9 environment failures,
    assuming 240 executions and 3 regressions unchanged:
    3 / 240 × 100 = 1.25%
```

Đây không phải “5% người dùng bị lỗi” hay “9 test cases flaky”: mẫu số là **executions của suite trong hai tuần**. Ba regressions thật không được dán nhãn flaky chỉ vì rerun đôi khi xanh. Một bài account leak đỏ không ổn định phải **điều tra race/fixture trước khi quyết định release**, không tự quarantine khỏi gate.

### 16.5. Nhánh E — 17 HTTP POST nhưng chỉ 12 logical records

```text
Distinct user-created operation IDs = 12
Initial HTTP POST attempts          = 12
Retry HTTP POST attempts            = 5

Total HTTP POST attempts            = 12 + 5 = 17
Extra attempts beyond logical ops   = 17 - 12 = 5
Backend logical committed records   = 12
```

Assert `POST count == logical record count` là **sai** với thiết kế retry; hai requests có thể cùng idempotency key nhưng chỉ tạo **một side effect**. Unit test chứng minh client **giữ operation ID** khi retry; backend integration test chứng minh **unique commit**; targeted E2E chứng minh **outbox persist, process death, mất ACK và resume**. Nếu client tạo IDs mới cho năm retries, backend có thể coi đó là **operations khác** và tạo tới **17** records nếu không có một lớp dedup nghiệp vụ khác — mâu thuẫn invariant 12.

### 16.6. Nhánh F — Hai ma trận không kết hợp chéo

```text
Android = 3 OS × 2 form factors × 2 network states
        = 12 configurations

iOS = 2 OS × 2 form factors × 2 login states
    = 8 configurations

Total configurations = 12 + 8 = 20

PR samples 4 configs:
    4 / 20 × 100 = 20% of configurations.
```

**20% cấu hình không có nghĩa 20% rủi ro đã được giảm**: một smoke test trên thiết bị quan trọng có thể bắt lỗi lớn, còn 10 cấu hình tương tự có thể chỉ lặp thông tin. Nếu OEM cụ thể có rủi ro camera/background, thêm **device/vendor/OS dimension hoặc case mục tiêu** vào ma trận. Pure domain unit tests không cần nhân 20 cấu hình: chạy host, rồi dùng integration/device/UI tests cho ranh giới platform.

### 16.7. Một portfolio đề xuất sau bài học

Để tránh chỉ trả lời bằng bảng số lượng, nhóm có thể trình bày:

1. **Risk R-01 (outbox duplicate):** unit stable ID; Room DB unique; backend idempotency integration; 1 E2E crash/retry.
2. **R-02 (startup migration):** migration fixtures từ các bản release; device startup smoke; build-upgrade scenario pre-release.
3. **R-03 (account leak):** unit session fence, DB account scopes, auth API contract; 1 E2E A→B.
4. **R-04/R-05 (billing/deep link):** source verification/authorization tests; limited sandbox/device journey.
5. **R-06 (accessibility):** screen semantics/VoiceOver/TalkBack, large text; không cần E2E backend trên mọi màn.
6. **R-07 (notifications):** event ID dedup/inbox integration, một device test cho auto-display/callback.
7. **R-08 (analytics label):** unit string format hoặc schema contract; không chặn E2E.

Điểm quan trọng là **rủi ro, cơ chế lỗi, tầng test, oracle, thời điểm chạy và owner** phải liên kết được. Không có “tỷ lệ đúng” chỉ dựa vào số lượng `@Test` của từng loại.

## 17. Anti-patterns: tại sao rất nhiều test vẫn không an toàn

| Sai lầm | Hậu quả | Cách thay |
|---|---|---|
| Áp dụng cứng “70/20/10” cho mọi app | Không phản ánh offline/OS/permission risks | Risk-based portfolio |
| Đếm số test methods là chất lượng | 500 tests yếu có thể bỏ mất 1 invariant dữ liệu | Risk evidence + oracles |
| Gắn nhãn mọi Android instrumented test là E2E | Báo cáo sai phạm vi | Ghi dependencies thật |
| Chạy mọi field validation qua E2E | CI chậm, khó chẩn đoán | Unit/property + UI representative |
| Chỉ unit test DAO mock mà bỏ DB unique/migration | Production duplicate/loss | Real persistence integration |
| Chỉ mock HTTP 200 | Không kiểm 401/409/500/timeout | Status/contract/failure matrix |
| Assert method gọi đúng số lần thay business outcome | Pass dù backend bị duplicate | Logical records/authorization oracle |
| Assert POST attempts đúng bằng logical writes | Flaky với retry hợp lệ | Stable idempotency key + one commit |
| Chỉ test “happy path” | Mất dữ liệu khi offline/process death | Risk-driven failure injection |
| Cho E2E vào production DB | Rò dữ liệu, gây tác động khách hàng | Isolated staging/test tenants |
| Dùng production IAP thật trong CI | Mất tiền, sai hóa đơn, lộ tài khoản | Sandbox/license testers |
| Dùng token/ảnh/PII thật làm fixture | Rủi ro dữ liệu nhạy cảm | Synthetic fixtures and redaction |
| `Thread.sleep` để chờ async | CI chậm và flaky | Virtual clock/test dispatcher/state wait |
| Test dựa vào thứ tự case trước | Không thể chạy song song ổn định | Fixtures isolated per case |
| Thường xuyên reset DB thủ công chung | Các jobs CI tranh chấp dữ liệu | Isolated tenant/database |
| Tin network provider luôn sẵn sàng | E2E đỏ vì môi trường, khó tìm product bug | Contract fakes cho PR, sandbox riêng |
| UI test tìm nút theo pixel hoặc child index | Vỡ khi đổi bố cục/locale | Semantics/accessibility ID |
| Snapshot toàn bộ UI mọi OS | Nhiễu fonts/scale không liên quan behavior | Selective golden + semantic assertions |
| `testTag` được coi là TalkBack label | A11y regression vẫn lọt | Test user-facing semantics |
| Mock permission rồi coi đã test OS permission | Crash khi người dùng từ chối thật | Device permission tests |
| Emulator xanh nên chắc camera/Bluetooth ngoài đời chạy | Hardware/OEM behavior khác | Real device sentinel |
| Chỉ test màn khi foreground | Lỗi background/scene/process death | Lifecycle/device integration |
| Chờ BGTaskScheduler chạy đúng 1 phút | False negatives do OS scheduling | Test eventual state/cancellation |
| CI chỉ chạy tests của files đổi | Shared auth/network change làm hỏng nơi khác | Dependency-aware + core always-run |
| Bỏ test security khỏi gate vì tốn phút | Ship nguy cơ cao | Hard gates, tối ưu runner/architecture |
| Coi flaky rerun pass là bug không có | Product race có thể vẫn tồn tại | Keep first failure; investigate |
| Quarantine auth/data-loss test không deadline | Không còn guard quan trọng | Owner/expiry/risk review |
| Đo pass rate bằng số lần retry thành công | Che flake ẩn | Initial executions + reruns riêng |
| Dùng code coverage % làm tiêu chí duy nhất | Lọt lỗi logic/contract | Branch/risk/mutation/incident analysis |
| Test cả 480 tổ hợp trên mọi PR | Queue chậm và suite bị bỏ qua | Representative + targeted nightly matrix |
| Không test OS hỗ trợ thấp nhất | Crash ở người dùng vẫn được hỗ trợ | Support-matrix testing |
| Test UI giả server rồi gọi là backend E2E | Không chứng minh auth/transaction thật | Explicit scope + staging sentinel |
| Không kiểm app version cũ với API mới | Client deserialize lỗi | Contract/backward-compatibility tests |
| Một production incident chỉ tạo thêm E2E dài | Suite phình, khó gỡ lỗi | Root-cause test ở tầng nhỏ nhất đủ bảo vệ |
| Không giữ build SHA/environment trong test report | Không tái hiện được failure | Traceability metadata |
| Chỉ test trước release, không có canary metrics | Lỗi thiết bị thật phát hiện muộn | Post-release telemetry + rollback |

### 17.1. Dấu hiệu một portfolio đang mất cân đối

**Quá nhiều E2E:** PR kéo dài hàng giờ, failure phụ thuộc staging, developer phải rerun nhiều lần, thay đổi copy nhỏ làm vỡ test, nhưng bug mất dữ liệu vẫn lọt. Hành động: chuyển những assertions domain xuống unit và ranh giới contract xuống integration, giữ ít sentinel journeys.

**Quá nhiều unit:** nhanh và coverage cao nhưng app crash ngay khi nâng schema, camera permissions lỗi, người dùng không nhập được form, push đến sai account. Hành động: thêm **integration trên persistence/OS adapters** và **UI/device tests đại diện**, không vội thêm 300 unit formatter.

**Thiếu test liên kết backend:** Android/iOS đều pass màn có fake repository nhưng API staging trả schema khác, auth 403 xử lý sai hoặc POST duplicated. Hành động: consumer/provider contracts, server idempotency integration và một số E2E xuyên backend.

**Quá phụ thuộc manual QA:** các regression lặp sau release do thiếu automated checks cho lỗi đã hiểu, QA phải làm lại cùng các bước mỗi sprint. Hành động: tự động hóa **invariants ổn định và có thể điều khiển**, giữ manual exploratory cho UX/hardware/các kịch bản khó mô hình hóa.

## 18. Checklist áp dụng trong dự án Android/iOS

### 18.1. Xác định rủi ro và test ownership

1. [ ] Có danh mục critical journeys (login, offline save, sync, permissions, purchase nếu có, logout, deep links).
2. [ ] Mỗi risk entry có mô tả **failure mode**, business impact và đối tượng ảnh hưởng.
3. [ ] Các trục Likelihood/Impact/Exposure được hiểu thống nhất.
4. [ ] Điểm rủi ro dựa vào incident/telemetry/kiến trúc, không phải một người tự đoán.
5. [ ] Security/privacy/financial/data-loss có **hard gates riêng**.
6. [ ] Có owner chịu trách nhiệm test/điều tra.
7. [ ] Mỗi high-risk item có test evidence và lỗ hổng được ghi rõ.
8. [ ] Sau mỗi incident, cập nhật risk register và tests ở tầng thích hợp.

### 18.2. Unit tests

9. [ ] Các domain invariants có pure tests table-driven.
10. [ ] Retry/idempotency/session generation/authorization reducers có edge cases.
11. [ ] Đã test trước/bằng/sau deadline bằng fake clock.
12. [ ] Không dùng network/DB thật nếu unit không cần chúng.
13. [ ] Có test property/invalid input và boundary theo risk.
14. [ ] Không assert private implementation details quá nhiều.
15. [ ] Test code có fixtures đặt tên rõ và deterministic.
16. [ ] Coroutine/async cancellation không bị swallow thành success.

### 18.3. Integration và persistence

17. [ ] Room/SQLite/Core Data/SwiftData có test constraints, transaction và isolation.
18. [ ] Có migration fixture từ schema/bản build đã phát hành.
19. [ ] HTTP clients có contract tests cho success/error/nullable fields.
20. [ ] Backend authorization và idempotency được kiểm trên DB thật cô lập.
21. [ ] Timeout sau server commit không tạo logical write thứ hai.
22. [ ] Outbox giữ được state qua app restart/process death.
23. [ ] Concurrency tests không dựa vào scheduler “may mắn”.
24. [ ] Server fake/mock được mô tả ranh giới, không gọi là E2E thật.

### 18.4. UI, accessibility và thiết bị

25. [ ] Android Compose/Espresso/View tests dùng semantics/IDs phù hợp.
26. [ ] iOS XCTest/XCUIAutomation tests dùng accessibility identifiers/labels.
27. [ ] Error/loading/empty/success state của màn quan trọng được kiểm.
28. [ ] Keyboard/focus/back navigation/rotation có test theo hành trình.
29. [ ] Camera, location, push permission grant/deny có device tests.
30. [ ] TalkBack/VoiceOver và font lớn được kiểm với người dùng thực/automation khi thích hợp.
31. [ ] Có min supported OS và đại diện phiên bản mới theo policy của dự án.
32. [ ] Tablet/iPad/foldable/multiwindow được chọn theo usage và risk.
33. [ ] Device matrix có cả những OEM/hardware từng xảy ra lỗi.

### 18.5. E2E và môi trường

34. [ ] Mỗi E2E có hành trình độc lập, idempotent cleanup và expected business outcome.
35. [ ] Staging/test environment không chứa PII production.
36. [ ] Authentication/test tokens không nằm trong mã nguồn công khai hoặc logs.
37. [ ] E2E biết rõ phần nào là provider thật, sandbox hay fake.
38. [ ] Offline → process death → reconnect được test trong một sentinel journey.
39. [ ] Cross-account login/logout và deep link authorization có sentinel.
40. [ ] Billing sandbox hoặc push test providers chỉ dùng nếu sản phẩm cần.
41. [ ] Backend data reset/fixture có isolation giữa concurrent CI jobs.

### 18.6. CI, chất lượng và phát hành

42. [ ] PR chạy nhanh nhưng bao gồm critical invariant always-run.
43. [ ] Merge/nightly mở rộng integration/UI/device/E2E hợp lý.
44. [ ] Pre-release có upgrade/migration và platform sandbox khi cần.
45. [ ] Wall-clock metrics dùng queue/parallelism/p95 thay vì chỉ cộng thời lượng.
46. [ ] Flaky classification phân biệt test issue với app race thật.
47. [ ] Rerun được ghi log; initial failures không bị che.
48. [ ] Quarantine có owner/expiry/alternative gate và risk review.
49. [ ] Coverage được đối chiếu với bug/invariant, không chỉ theo một tỷ lệ cứng.
50. [ ] Release không có P0 data loss/privacy test failure chưa giải quyết.
51. [ ] Crash/ANR/performance telemetry, canary và rollback plan được chuẩn bị.
52. [ ] Test artifact lưu build SHA, môi trường, test ID và logs cần thiết nhưng **không chứa secrets**.
53. [ ] Sau thay đổi API/framework/OS SDK, đọc migration/docs chính thức và cập nhật test matrix.

## 19. Tài liệu chính thức và hướng mở rộng

Các tài liệu dưới đây là điểm khởi đầu để triển khai; **kiểm phiên bản công cụ/thư viện của dự án** trước khi copy snippet, vì Xcode, AndroidX, Gradle và công cụ kiểm thử được cập nhật theo thời gian.

| Nền tảng / chủ đề | Tài liệu |
|---|---|
| Android testing fundamentals | [Android Developers — Fundamentals of testing](https://developer.android.com/training/testing/fundamentals) |
| Android local vs instrumented | [Android Developers — Instrumented tests](https://developer.android.com/training/testing/instrumented-tests) |
| Compose test APIs | [Compose testing overview](https://developer.android.com/develop/ui/compose/testing) |
| Compose finders/actions | [Compose testing APIs](https://developer.android.com/develop/ui/compose/testing/apis) |
| Compose sync/virtual clock | [Compose synchronization](https://developer.android.com/develop/ui/compose/testing/synchronization) |
| Compose semantics/a11y | [Compose semantics](https://developer.android.com/develop/ui/compose/testing/semantics) |
| Android testing overview | [Android Developers — Test your app](https://developer.android.com/training/testing) |
| Xcode testing strategy | [Apple Developer — Testing](https://developer.apple.com/documentation/xcode/testing) |
| XCTest unit/performance/UI | [Apple Developer — XCTest](https://developer.apple.com/documentation/xctest) |
| iOS UI automation | [Apple Developer — XCUIAutomation](https://developer.apple.com/documentation/xcuiautomation) |
| XCUIApplication/lifecycle | [Apple Developer — XCUIApplication](https://developer.apple.com/documentation/xcuiautomation/xcuiapplication) |
| Swift Testing | [Apple Developer — Swift Testing](https://developer.apple.com/documentation/testing) |

Về tư duy phương pháp, có thể nghiên cứu thêm **test pyramid, test trophy, contract testing, mutation testing, FMEA** và **risk-based testing**. Đây là các **mô hình hỗ trợ quyết định**, không một mô hình nào đủ thay risk register, kiến trúc hệ thống, dữ liệu sự cố và yêu cầu người dùng của một app cụ thể.

## 20. Kết luận

**Phân bổ unit, integration, UI và end-to-end tests theo rủi ro** bắt đầu bằng một câu hỏi: **“Nếu lỗi này lọt ra production, hậu quả là gì, nó có thể xuất hiện ở ranh giới nào và test nào chứng minh được invariant đó với chi phí/tín hiệu tốt nhất?”** Unit tests thích hợp cho logic và edge cases; integration tests cho DB/HTTP/concurrency/contracts; UI tests cho tương tác/semantics/lifecycle; E2E cho một số hành trình qua backend và OS/provider thật hoặc sandbox. Không phải tất cả lỗi đều cần E2E, cũng không thể dùng unit coverage thay việc kiểm một migration hay một deep link không được phép.

Một portfolio đáng tin có **traceability từ rủi ro → failure mechanism → oracle → test level → môi trường → CI gate**, có quyền ưu tiên data loss/security/privacy dù ngân sách gấp, có cảnh báo rõ khi flaky, và có **production telemetry/rollback** bổ trợ. Với Android/iOS, việc kiểm thử không chỉ là hàm xử lý dữ liệu mà còn là **Room/Core Data migrations, session/account scope, permission, camera, push, background, offline và UX có thể truy cập**.

**Điểm cần nhớ:** **Chọn số lượng và tầng test theo rủi ro còn hở, không theo tỷ lệ cố định hoặc tổng số dòng test. Test nhỏ để tìm lỗi nhanh, integration để bảo vệ ranh giới, UI để bảo vệ trải nghiệm và E2E để kiểm một số hành trình quyết định — sau đó đo và cải tiến từ sự cố thực tế.**








