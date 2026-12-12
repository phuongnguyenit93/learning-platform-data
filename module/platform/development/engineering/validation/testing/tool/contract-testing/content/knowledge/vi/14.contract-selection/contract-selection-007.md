# Mối liên hệ giữa pending, WIP và provider branch

Một nhóm Java/Spring dùng Pact Broker có thể gặp tình huống gây bối rối: Inventory Service nhận được một Pact mới từ Order Service, **provider verification báo một interaction không khớp**, nhưng job CI của provider vẫn xanh. Trong lần chạy khác, một Pact cũng không khớp lại làm build đỏ. Cùng lúc, một contract thuộc feature branch mà provider **không hề khai báo trong consumer version selectors** vẫn xuất hiện trong danh sách verification.

Ba hiện tượng trên có thể là hành vi có chủ đích của **pending pacts**, **WIP pacts** và **provider branch**. Chúng không phải ba tên khác nhau cho cùng một tính năng:

- **Consumer version selectors** quyết định những Pact nào được chọn một cách tường minh.
- **WIP pacts** giúp Broker đưa thêm một số Pact mới/chưa được hỗ trợ vào phạm vi xác minh, ngoài tập chọn tường minh.
- **Pending status** quyết định một verification **thất bại thực tế** của Pact có được phép không làm đỏ build provider trong giai đoạn chưa chấp nhận hợp đồng hay không.
- **Provider branch** cung cấp ngữ cảnh để Broker biết một Pact đã từng được xác minh thành công trên dòng phát triển provider đó hay chưa.

Mục đích không phải làm yếu kiểm thử, mà là **cho consumer công bố nhu cầu mới sớm, cho provider nhìn thấy và sửa dần, đồng thời vẫn bảo vệ các hợp đồng provider đã hỗ trợ**. Bài học thuộc chương **Chọn hợp đồng**, bám sát workflow Java/Spring với Pact JVM, Pact Broker, provider state và CI/CD. Các ví dụ tên application, version, kết quả và cấu hình chỉ để giải thích cơ chế; khi áp dụng cần khớp phiên bản Pact Broker, Pact specification và Pact JVM đang dùng.

## 1. Bài toán phối hợp phát triển độc lập

Giả sử Order Service gọi Inventory Service:

```http
POST /api/reservations HTTP/1.1
Content-Type: application/json

{"sku":"SKU-1407","quantity":2}
```

Ở phiên bản consumer hiện tại, response cần:

```json
{
  "reservationId": "res-1407",
  "status": "RESERVED"
}
```

Order Service đang phát triển tính năng tự hết hạn giữ hàng, nên Pact mới yêu cầu thêm trường `expiresAt`:

```json
{
  "reservationId": "res-1407",
  "status": "RESERVED",
  "expiresAt": "2026-12-12T11:15:30Z"
}
```

Nhóm consumer muốn publish Pact sớm để Inventory Service biết yêu cầu. Nhưng Inventory Service trên nhánh `main` chưa triển khai `expiresAt`.

Nếu mọi Pact mới đều lập tức làm provider main CI đỏ, producer có thể bị chặn bởi yêu cầu mà chưa có thời gian triển khai. Nếu bỏ qua toàn bộ các Pact mới, provider lại không nhận được tín hiệu thay đổi. Pending và WIP giải quyết hai khía cạnh riêng của bài toán này.

| Câu hỏi | Cơ chế chủ yếu trả lời |
|---|---|
| Provider phải xác minh những Pact nào? | Consumer version selectors |
| Có cần tự động nhìn thấy Pact mới ngoài tập selectors không? | WIP pacts |
| Nếu một Pact chưa được provider branch hỗ trợ mà fail, có làm đỏ build không? | Pending pacts |
| “Đã được hỗ trợ” được đánh giá trong ngữ cảnh phát triển nào? | Provider branch và lịch sử verification |
| Có thể triển khai phiên bản này với các ứng dụng đang chạy không? | Pact Broker compatibility matrix và `can-i-deploy` |

**Điểm mấu chốt:** provider CI xanh không đồng nghĩa mọi Pact được thử đã PASS. Có thể đã có những Pact pending thất bại, được báo cáo và publish là **FAILED**, nhưng không ảnh hưởng exit status của build provider theo chính sách pending.

## 2. Các danh tính và phiên bản phải được xác định trước

Pact Broker ghi nhận các **pacticipant** (ứng dụng tham gia hợp đồng), ví dụ `OrderService` và `InventoryService`. Mỗi pacticipant có nhiều application versions và các version có branch.

```text
Pacticipant: OrderService
  main branch: main
  version O-101, branch main, Pact content P1
  version O-102, branch feature/reservation-expiry, Pact content P2

Pacticipant: InventoryService
  main branch: main
  version I-201, branch main
  version I-202, branch feature/reservation-expiry
```

Phân biệt:

| Đối tượng | Ví dụ | Nó xác định điều gì? |
|---|---|---|
| Consumer pacticipant | `OrderService` | Ai sở hữu kỳ vọng? |
| Consumer application version | `O-102` | Consumer build cụ thể nào công bố Pact? |
| Consumer version branch | `feature/reservation-expiry` | Consumer version đó thuộc dòng phát triển nào? |
| Pact content | `P2` | Interactions/matching rules nào được yêu cầu? |
| Provider pacticipant | `InventoryService` | Ai phải đáp ứng kỳ vọng? |
| Provider application version | `I-201` | Provider build nào đang được verify? |
| **Provider version branch** | `main` hoặc `feature/reservation-expiry` | Lịch sử hỗ trợ Pact được xem trong ngữ cảnh branch nào? |
| Provider main branch | `main` | Dòng phát triển chính của provider pacticipant |
| Deployment environment | `production` | Những application versions nào thực sự đang chạy? |

**Main branch của consumer** dùng để chọn một số Pact consumer. **Provider version branch** dùng để cung cấp ngữ cảnh lịch sử verification/pending cho provider. Dù cả hai tình cờ tên `main`, chúng vẫn là hai thuộc tính của **hai ứng dụng khác nhau**.

Không dùng `main`, `latest` hay `production` làm application version. Version nên là commit SHA/build ID bất biến, còn branch/environment là metadata riêng.

## 3. Consumer version selectors: tập hợp Pact được yêu cầu tường minh

Provider thường khai báo những tiêu chí chọn Pact cần verify, chẳng hạn:

- Bản mới nhất từ **main branch của từng consumer pacticipant**.
- Các Pact của consumer versions **đang deployed hoặc released**.
- Pact trên **matching branch** khi provider và consumer cùng phát triển một tính năng.
- Một consumer branch/version cụ thể khi chủ động kiểm tra trước.

Biểu diễn ý tưởng dưới dạng JSON:

```json
{
  "consumerVersionSelectors": [
    {"mainBranch": true},
    {"deployedOrReleased": true},
    {"matchingBranch": true}
  ]
}
```

Đây là **mô hình khái niệm**, không phải file cấu hình chắc chắn có thể đưa nguyên xi vào mọi Pact JVM/JUnit 5 release. Cú pháp thuộc tính, annotation hoặc system properties thực tế phụ thuộc phiên bản. Ba selector có các ý nghĩa khác nhau:

| Selector | Đối tượng được chọn | Lưu ý |
|---|---|---|
| `mainBranch: true` | Pact từ main branch đã khai báo của **mỗi consumer** | Không có nghĩa mọi consumer đều dùng string `main` |
| `deployedOrReleased: true` | Hợp đồng của consumer versions vẫn được dùng | Cần Broker có thông tin deployment/release |
| `matchingBranch: true` | Pact thuộc consumer branch cùng tên provider version branch khi có | Phải truyền provider branch đúng, không tự khớp mọi feature |

Không có cơ chế nào trong số này tự tạo provider verification result. Selector chỉ **chọn dữ liệu để chạy test**.

### 3.1. Vì sao chỉ chọn main branch chưa đủ?

OrderService đang chạy production ở version O-100, nhưng main đã có O-101 với contract mới. InventoryService khi triển khai phải có thể phục vụ **O-100 đang hoạt động**, ngay cả nếu O-101 mới là Pact latest trên main. Vì vậy, nhiều workflow kết hợp main branch với deployed/released selectors.

Ngược lại, chỉ chọn deployed versions khiến provider không nhìn thấy yêu cầu mới của consumer cho đến khi gần thời điểm triển khai. Cần cân bằng khả năng nhìn thấy tương lai với việc bảo vệ hệ thống hiện tại.

## 4. Pending Pact là gì?

**Pending** là trạng thái cho biết trong ngữ cảnh provider branch phù hợp, một Pact **chưa có lịch sử được xác minh thành công theo tiêu chí pending của Broker**. Khi bật tính năng pending trong provider verification, Pact pending **vẫn được chạy verification thật**.

Nếu verification **FAIL**:

- Matcher vẫn báo mismatch.
- Provider verification result thực tế vẫn là **failure**, cần được publish đúng sự thật nếu pipeline có cấu hình.
- Theo chính sách pending, failure đó có thể **không làm đỏ build provider**.
- Nó **không** tạo bằng chứng tương thích để dùng như PASS khi `can-i-deploy`.

Nếu verification **PASS**:

- Provider version đã chứng minh đáp ứng Pact content đó.
- Result được publish thành công có thể thay đổi cách Broker đánh giá pending cho những lần chạy sau trong ngữ cảnh provider branch.
- Sau khi một Pact được xem là đã được provider branch hỗ trợ, một lần regression khiến chính Pact đó fail có thể là failure **non-pending** và chặn build.

Pending vì vậy là một **cơ chế quản lý tác động của failure tới provider build**, không phải một matcher mới, bộ lọc chọn Pact hoặc lời hứa sẽ hỗ trợ contract.

### 4.1. Pending không tương đương “test bị skip”

Pact pending vẫn phải được chạy để developer nhận biết implementation hiện có hỗ trợ hay chưa. Sự khác biệt nằm ở việc **một failure được xử lý thế nào đối với kết quả build**, không phải ngừng gọi provider.

Ví dụ:

```text
Provider branch: main
Pact P2: pending = true

Actual verification of P2: FAILED
  Expected response field: $.expiresAt
  Actual response: missing field

Reported verification outcome: FAILED
Provider CI status: may remain GREEN because P2 is pending
```

Đây là báo cáo minh họa, không phải log nguyên văn của Pact JVM. Trong thực tế phải kiểm tra settings và kết quả publish để phân biệt failure bị pending điều tiết với một test không chạy.

### 4.2. Pending không đồng nghĩa “không quan trọng”

Một Pact mới pending có thể chính là yêu cầu mà consumer sẽ cần khi triển khai vào production. Việc provider main CI không đỏ ngay **không** có nghĩa có thể triển khai consumer mới an toàn. Cổng triển khai cần xem compatibility của những **application versions cụ thể**.

## 5. Vì sao pending phụ thuộc provider branch?

Hai nhánh provider có thể hỗ trợ cùng Pact ở những mức khác nhau:

```text
InventoryService/main
  Chưa triển khai expiresAt

InventoryService/feature/reservation-expiry
  Đã triển khai expiresAt
```

Giả sử Pact P2 yêu cầu `expiresAt`:

- Trên provider branch `main`, P2 chưa từng verify thành công: có thể được đánh giá pending.
- Trên provider branch `feature/reservation-expiry`, P2 đã verify thành công: P2 có thể không còn pending trên nhánh feature.
- Một verification fail sau khi đã có bằng chứng hỗ trợ trên nhánh feature là tín hiệu regression đáng quan tâm, không nên được đối xử như một yêu cầu hoàn toàn mới.

```mermaid
flowchart TD
    A[Pact content P2] --> B{Provider branch?}
    B -->|main| C[Chưa có verification thành công trên main]
    B -->|feature/expiry| D[Đã verify P2 thành công trên feature]
    C --> E[P2 có thể pending trên main]
    D --> F[P2 có thể non-pending trên feature]
    E --> G[FAIL thực được báo cáo, build có thể không fail]
    F --> H[FAIL sau này là regression cần fail build]
```

**Đây là một minh họa lịch sử**, không phải thuật toán đầy đủ thay thế quy tắc của Broker. Các phiên bản Pact Broker có thể có chi tiết xác định pending dựa trên content lineage, provider branch và verification history khác nhau. Điều cần giữ là: **provider version branch phải được cung cấp chính xác** nếu nhóm muốn pending theo nhánh có ý nghĩa.

### 5.1. Provider version và provider branch khác nhau

Hai lần chạy:

```text
InventoryService I-201  branch main
InventoryService I-202  branch main
```

là hai provider versions khác nhau nhưng thuộc cùng một provider branch. Pending không có nghĩa “mỗi commit mới lại được phép bỏ qua mọi Pact như thể chưa từng hỗ trợ”. Nếu đã có lịch sử thành công cần thiết trên main, việc một commit mới làm Pact đó fail phải được phát hiện như regression.

Ngược lại:

```text
InventoryService I-203  branch feature/reservation-expiry
```

có ngữ cảnh branch khác. Không nên vô tình publish I-203 với provider branch `main` chỉ để được dùng lại kết quả pending hay để làm build xanh.

## 6. WIP Pact là gì?

**WIP (Work In Progress) pacts** là cơ chế lựa chọn Pact giúp provider verifier nhìn thấy những hợp đồng mới, có liên quan và chưa được hỗ trợ trên provider branch, **kể cả khi chúng không được chọn tường minh bởi consumer version selectors**.

Ý tưởng thường gặp:

```text
Explicit consumer selectors:
  OrderService latest main Pact P1
  ShippingService deployed Pact S1

Consumer feature branch publishes:
  OrderService feature/expiry Pact P2

When WIP selection is enabled:
  Broker may additionally include P2 if P2 qualifies as WIP
  for this provider branch and WIP selection policy
```

Không nên diễn giải WIP là “lấy tất cả Pact từ mọi commit, mọi branch, mọi thời đại”. Broker quyết định những Pact **đủ điều kiện WIP** theo logic về consumer branch/latest content, verification history, provider branch và ngưỡng thời gian được cấu hình. Tập Pact thực tế phải được kiểm tra ở mỗi pipeline.

**WIP chủ yếu tác động tới phạm vi chọn Pact.** Nó không phải một nút “đổi tất cả failures thành PASS”. Các Pact WIP được đưa thêm vào quá trình verify và thường phối hợp với pending để failure của nhu cầu mới được ghi nhận mà không chặn provider main build ngay.

### 6.1. Mối liên hệ với pending

| Khái niệm | Vai trò chính | Câu hỏi |
|---|---|---|
| **Selectors** | Chọn Pact tường minh | Chúng ta chủ động cần xác minh những contract nào? |
| **WIP** | Bổ sung Pact mới chưa được hỗ trợ ngoài selectors | Có yêu cầu mới nào cần nhìn thấy sớm không? |
| **Pending** | Điều tiết tác động của verification failure | Một thất bại mới có làm hỏng provider build không? |
| **Provider branch** | Bối cảnh lịch sử hỗ trợ | Trên nhánh provider nào điều kiện pending/WIP được đánh giá? |

Một Pact **được chọn bằng selector vẫn có thể pending**, không cần là WIP. Và một Pact **được chọn vì WIP** vẫn được chạy matcher đầy đủ; việc CI có fail vì mismatch hay không phụ thuộc cơ chế pending và configuration tương ứng.

Đừng nói “WIP chính là pending”. Chúng giải quyết hai phần khác nhau của bài toán tương thích.

## 7. Một ví dụ tổng hợp để phân biệt selected, WIP, pending và non-pending

Giả sử Broker có dữ liệu minh họa:

| Pact | Consumer/source | Được chọn bởi selector tường minh? | Lịch sử trên InventoryService/main |
|---|---|---|---|
| `P1` | OrderService latest main | Có | Đã verify thành công |
| `P2` | OrderService latest feature/expiry | Không | Chưa verify thành công |
| `S1` | ShippingService đang deployed | Có | Đã verify thành công |
| `S2` | ShippingService feature/label | Không | Chưa verify thành công, có thể không đủ điều kiện WIP theo cutoff |
| `B1` | BillingService latest main | Có, nếu liên quan provider | Chưa verify thành công |

Giả sử provider CI bật **pending**, **WIP từ một ngày chính sách cụ thể**, và tất cả Pact đề cập đều là hợp đồng của InventoryService.

Một kết quả có thể xảy ra:

| Pact | Tại sao được chạy? | Pending trên main? | Actual verify | Tác động có thể có tới build |
|---|---|---|---|---|
| `P1` | Selector main branch | Không | PASS | Xanh |
| `P2` | WIP (nếu đủ điều kiện) | Có | FAIL | Được báo đỏ ở interaction, có thể không làm đỏ build |
| `S1` | Selector deployed | Không | PASS | Xanh |
| `S2` | Không được chọn, không đủ WIP | Không áp dụng | Chưa chạy | Không có bằng chứng |
| `B1` | Selector main branch | Có | FAIL | Có thể được điều tiết vì pending |

Bảng trên mang tính **điều kiện**, không bảo đảm mọi deployment Broker sẽ chọn y hệt. Nó làm rõ ba cấp độ:

1. Pact được **chọn hay không**.
2. Pact được đánh dấu **pending hay không** trong provider branch.
3. Actual verification **PASS hay FAIL**.

Không được gộp cả ba thành một cờ “provider compatible=true”.

### 7.1. Một Pact có thể vừa là WIP vừa pending

P2 được thêm bởi WIP vì nằm ngoài selectors và chưa được nhánh provider hỗ trợ. Khi verify thất bại, pending giúp failure không buộc provider main build phải đỏ ngay. Nhưng verification result vẫn cần publish là FAIL; khi OrderService O-feature chuẩn bị deploy, Broker phải thấy rằng provider đang chạy chưa đáp ứng P2.

### 7.2. Một Pact có thể pending nhưng không phải WIP

B1 được chọn **tường minh** theo latest main branch của BillingService. Nếu trên InventoryService/main chưa có verification thành công theo điều kiện pending, B1 có thể được đánh dấu pending. Nó không nhất thiết là WIP vì không phải được thêm ngoài selectors.

## 8. Quy trình đánh giá ở Broker và verifier

```mermaid
flowchart TD
    A[Provider CI xác định provider/version/branch] --> B[Broker xử lý consumer version selectors]
    B --> C{Bật WIP selection?}
    C -->|Có| D[Bổ sung Pact đủ điều kiện WIP]
    C -->|Không| E[Tập Pact được chọn tường minh]
    D --> F[Tập Pact cuối cùng]
    E --> F
    F --> G[Broker cung cấp metadata pending theo ngữ cảnh provider branch]
    G --> H[Verifier chạy từng interaction trên provider thật]
    H --> I{Actual result?}
    I -->|PASS| J[Publish PASS]
    I -->|FAIL| K[Publish FAIL]
    K --> L{Pending được bật và Pact pending?}
    L -->|Có| M[Failure có thể không làm đỏ provider build]
    L -->|Không| N[Provider build FAIL]
    J --> O[Compatibility matrix cập nhật]
    M --> O
    N --> O
    O --> P[can-i-deploy đánh giá theo các version đích]
```

Sơ đồ khái quát các trách nhiệm, không phải mô tả từng HTTP call nội bộ của một phiên bản Broker. Cách verifier biểu diễn metadata pending và tổng hợp exit status thay đổi theo toolchain.

Điểm quan trọng là **actual result được xác định trước khi quyết định tác động tới build**. Nếu provider thực trả `200` thay vì `201`, matcher vẫn phải kết luận FAIL, ngay cả khi Pact đang pending.

## 9. Bật pending cần những điều kiện nào?

Trước khi bật, nhóm phải bảo đảm:

1. Dùng Pact Broker/Pact JVM provider verifier có hỗ trợ pending phù hợp với phiên bản cài đặt.
2. Các Pact được publish vào Broker và có liên kết consumer version/branch đúng.
3. Provider verification lấy Pact và metadata cần thiết từ Broker, không chỉ đọc một file JSON cục bộ không có lịch sử Broker.
4. Provider version được xác định bằng build/commit bất biến.
5. **Provider version branch** được cung cấp chính xác cho verification khi workflow đánh giá theo branch.
6. Provider verification results được publish để Broker có thể biết Pact nào đã được hỗ trợ.
7. CI hiển thị rõ actual mismatches, pending trạng thái và số interactions đã chạy.
8. Deployment gate dùng compatibility evidence, không chỉ exit code của provider job.

Nếu thiếu điều kiện 6, một Pact có thể cứ được coi là chưa có bằng chứng thành công và quy trình pending không tiến triển như mong đợi.

### 9.1. Bật pending không phải tắt assertions

Đây là hai tình huống khác nhau:

```text
A. Pact P2 pending=true
   Provider actual: missing $.expiresAt
   Matcher result: FAIL
   Provider CI status: GREEN under pending policy
   Broker verification: FAIL

B. Test bị skip
   Không gọi provider, không kiểm tra $.expiresAt
   Provider CI status: GREEN
   Broker verification: không có kết quả mới
```

Chỉ A là hành vi pending đúng mục đích. B không tạo bằng chứng và phải được đánh dấu rõ là “not verified”.

## 10. Khai báo provider branch: dữ liệu không thể suy từ tên consumer

Trong CI, version của provider nên có cả:

```text
Provider pacticipant: InventoryService
Provider application version: 5c14e9a... (immutable)
Provider branch: main
```

Khi chạy ở feature branch:

```text
Provider pacticipant: InventoryService
Provider application version: 7a2d118... (immutable)
Provider branch: feature/reservation-expiry
```

**Provider branch không phải consumer branch.** Nếu pipeline provider đang chạy `main`, đừng truyền `feature/reservation-expiry` chỉ vì Pact mới đến từ consumer feature branch. Tên branch phải phản ánh **mã provider được build và verify**.

Một quy trình CI tốt:

- Lấy commit/build identity từ source checkout hoặc artifact provenance.
- Lấy branch thực từ CI context đáng tin cậy, cẩn thận với detached HEAD, pull request refs và merge commits.
- Truyền version và branch qua cấu hình Pact JVM provider verification mà toolchain đang dùng hỗ trợ.
- Publish kết quả verification gắn đúng provider version.
- Đảm bảo tên pacticipant khớp với `@Provider("InventoryService")`.

### 10.1. Nhầm provider branch có thể tạo false confidence

Ví dụ mã provider thực chạy từ `feature/expiry` nhưng pipeline báo `main`. Khi đó Broker có thể xem một verification PASS trên feature như thành công của dòng main, ảnh hưởng tới phân loại pending của những Pact khác trên main.

Ngược lại, nếu mỗi lần main CI lại báo branch khác nhau theo tên job hoặc timestamp, lịch sử hỗ trợ sẽ phân mảnh, khiến Pact mà main đã hỗ trợ có thể vẫn bị hiểu là mới/pending.

Cần version/branch metadata **ổn định, có provenance**, không bịa dựa trên môi trường hoặc nhãn tùy tiện.

## 11. Minh họa cấu hình Pact JVM provider verification

Ở Spring Boot, JUnit Jupiter có thể khởi chạy Pact provider verification bằng test template:

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("InventoryService")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryPactProviderTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        if (context != null) {
            context.setTarget(new HttpTestTarget("localhost", port));
        }
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU-1407 has at least two units available")
    void available() {
        inventoryTestFixture.replaceAvailable("SKU-1407", 5);
    }
}
```

`inventoryTestFixture` là test utility do dự án tự xây, không phải lớp sẵn có của Pact. Code cần có bean/imports và provider implementation thật để chạy. Phần nguồn Pact từ Broker và consumer selectors được tách khỏi class trên vì cú pháp annotation/overload/system property cụ thể có thể khác theo bản Pact JVM.

Một cấu hình **minh họa ý định**, không phải copy-paste trực tiếp vào bất kỳ bản Pact JVM nào:

```yaml
pactProviderVerificationConcept:
  provider: InventoryService
  providerVersion: "<immutable-commit-or-build-id>"
  providerVersionBranch: "main"
  pactSource: "Pact Broker"
  consumerVersionSelectors:
    - mainBranch: true
    - deployedOrReleased: true
    - matchingBranch: true
  enablePendingPacts: true
  includeWipPactsSince: "2026-01-01"
  publishVerificationResults: true
```

**Chú ý:** đây là schema minh họa để giải thích các tham số, **không phải** file cấu hình chuẩn của Spring Boot hay Pact JVM. Khi áp dụng thực tế, cần chuyển ý định trên sang cấu hình được bản Pact JVM/provider plugin đang sử dụng công nhận, chẳng hạn những thuộc tính tương ứng trên `@PactBroker`, `@VersionSelector`, system properties hoặc cấu hình Gradle/Maven. Đừng tự tạo file YAML này và kỳ vọng thư viện tự đọc.

Điểm phải bảo toàn bất kể cú pháp:

- Provider name là tên pacticipant của ứng dụng đang verify.
- Provider version và branch đến từ build thật.
- Selectors chỉ định tập consumer Pact cần kiểm tra.
- Pending và WIP được bật một cách minh thị, với ngưỡng thời gian được review.
- Verification results được publish theo actual outcome.

## 12. Tại sao WIP cần mốc thời gian?

Khi bắt đầu dùng WIP trong một Broker đã có nhiều năm lịch sử, việc tự động kéo mọi Pact chưa verify từ những branch cũ có thể tạo một khối lượng test không cần thiết, làm nhiễu CI. Một tùy chọn kiểu **include WIP pacts since** cho phép nhóm giới hạn phạm vi theo mốc thời gian chính sách.

Ví dụ:

```text
Provider branch: InventoryService/main
WIP selection enabled
WIP since: 2026-01-01
```

Cách hiểu đúng:

- Mốc thời gian giúp kiểm soát **tập ứng viên WIP** mà Broker xét.
- Nó **không** làm Pact cũ biến mất khỏi selectors tường minh như deployed/released.
- Nó **không** sửa nội dung Pact hoặc lịch sử provider verification.
- Nó **không** có nghĩa mọi Pact được publish sau ngày đó đều tự động trở thành WIP.
- Tiêu chí chi tiết về creation/branch date và khả năng lựa chọn tùy Broker version, nên kiểm tra contract list thực tế.

Chọn mốc theo ngày bắt đầu rollout tính năng và mức sẵn sàng của nhóm, không tùy tiện đổi mỗi ngày để “giữ xanh CI”. Việc di chuyển mốc có thể khiến các Pact đang theo dõi biến mất khỏi phạm vi WIP mà không có ai xử lý.

### 12.1. WIP không đồng nghĩa mọi feature contract đều phải chạy

Một consumer có thể có hàng trăm commit trên branch thử nghiệm. Broker thường không phải công cụ chọn tất cả lịch sử commit đó vào một lần provider verification. WIP được thiết kế để đưa **những nội dung liên quan theo điều kiện hiện tại** vào phạm vi; nhóm cần quan sát danh sách Pact được chọn, không mặc định “mọi feature branch đều được cover”.

## 13. Pending và WIP trong một dòng thời gian phát triển

Xét các mốc minh họa:

**T0 — Hợp đồng ổn định:** OrderService main version O-10 publish Pact P1. InventoryService main I-10 verify P1 PASS và publish kết quả.

**T1 — Consumer phát triển yêu cầu mới:** OrderService feature branch O-11 publish Pact P2 cần `expiresAt`. P2 chưa nằm trong main-branch/deployed selectors của InventoryService.

**T2 — WIP selection:** InventoryService main CI có thể nhận P2 như WIP nếu P2 đủ điều kiện. P2 FAIL vì provider chưa có `expiresAt`.

**T3 — Pending policy:** Vì P2 chưa có lịch sử hỗ trợ trong bối cảnh InventoryService/main, failure có thể không làm provider main CI đỏ. Nhưng Broker ghi nhận P2 FAIL đối với provider build đã test.

**T4 — Provider feature implementation:** InventoryService feature branch I-11 triển khai `expiresAt`, verify P2 PASS, publish kết quả với provider branch `feature/reservation-expiry`.

**T5 — Kiểm soát regression:** Trong bối cảnh nhánh feature đã hỗ trợ P2, nếu một commit tiếp theo làm P2 FAIL, đó không còn là failure “mới xuất hiện chưa từng hỗ trợ” trên dòng phát triển đó.

**T6 — Merge và triển khai:** Sau khi implementation được merge vào main, InventoryService main version I-12 verify P2 PASS và publish đúng provider version/branch. OrderService O-11 chỉ nên deploy khi `can-i-deploy` cho thấy các provider versions liên quan ở môi trường đích đáp ứng P2.

```mermaid
sequenceDiagram
    participant OC as OrderService CI
    participant B as Pact Broker
    participant PM as InventoryService/main CI
    participant PF as InventoryService/feature CI
    OC->>B: Publish P2 từ consumer feature version
    PM->>B: Chọn main/deployed và WIP
    B-->>PM: P1 + P2 nếu P2 đủ điều kiện WIP
    PM->>PM: P1 PASS, P2 FAIL (pending)
    PM->>B: Publish P1 PASS, P2 FAIL
    PF->>B: Chọn P2 qua matching branch/selector phù hợp
    PF->>PF: Implementation mới đáp ứng P2
    PF->>B: Publish P2 PASS trên feature provider version
    PM->>PM: Sau merge, verify lại P2 trên main
    PM->>B: Publish P2 PASS trên main provider version
    OC->>B: can-i-deploy consumer version vào môi trường đích
```

**T4 không tự bằng T6.** Feature provider đã verify thành công chưa có nghĩa version chạy ở production hoặc main cũng đã có chính implementation đó. Để deploy consumer an toàn, cần bằng chứng gắn với các version thực sự liên quan.

## 14. Ma trận minh họa: pending thay đổi theo provider branch

Giả sử cùng Pact P2 nhưng hai provider branches có lịch sử:

| Provider branch | Provider version mới đang verify | Đã có PASS phù hợp với P2 trên branch? | Pending P2 (minh họa) |
|---|---|---|---|
| `main` | `I-210` | Chưa | Có thể pending |
| `feature/expiry` | `I-211` | Đã có | Có thể non-pending |
| `hotfix/stock` | `I-212` | Chưa | Có thể pending |

Trong ví dụ, cùng một **Pact content P2** có thể mang trạng thái pending khác nhau theo **provider branch**. Nhóm phải tránh một cách hiểu sai: “P2 đã PASS ở feature, vậy mọi provider branch đều đã hỗ trợ”.

Tuy nhiên, cách Broker xác định pending thực tế còn có thể chịu ảnh hưởng của lịch sử thành công, content identity và version lineages; bảng này chỉ diễn đạt trực giác per-branch. Đừng tự tính pending bằng cách tìm một string version trong Git rồi áp dụng cho tất cả Pact. Dùng metadata Broker đã trả cho verifier.

### 14.1. Khi merge code không làm metadata tự hoàn tất

Merge code từ `feature/expiry` sang `main` không tự publish verification result cho provider version mới trên `main`. Phải chạy provider verifier trên build main (hoặc cơ chế xác minh được workflow chấp nhận) và công bố kết quả. Nếu không, Broker có thể thiếu bằng chứng cho version sắp deploy, dù developer biết merge chứa code đúng.

## 15. Pending trong provider branch có làm main CI luôn xanh không?

**Không.** Một chiến lược tốt bảo vệ những hợp đồng provider branch đã hỗ trợ:

```text
Pact P1:
  Previously verified successfully on InventoryService/main.
  New provider main build fails P1.
  => Regression: non-pending failure should break provider CI.

Pact P2:
  Newly published requirement, not yet supported on main.
  New provider main build fails P2.
  => Pending failure may be visible but not break provider CI.

Pact P3:
  New requirement, provider main build passes.
  => Publish success; future regressions should be treated seriously.
```

Đây chính là tác dụng của pending: **không khóa provider vào mọi yêu cầu mới tức thì, nhưng không che regression đối với contract đã chấp nhận**. Nếu CI bỏ qua mọi verification failure vô điều kiện bằng `ignoreFailures` hoặc bắt mọi exception rồi thoát 0, đó không phải pending Pact đúng nghĩa.

### 15.1. Tại sao phải publish kết quả PASS?

Broker cần lịch sử verification đáng tin để biết một Pact đã được provider branch chấp nhận. Nếu job PASS nhưng không publish, lần sau Broker có thể vẫn coi Pact chưa có bằng chứng và classification không tiến triển như nhóm mong đợi.

Hãy cấu hình provider app version, branch và publish verification results chính xác. Không đăng thủ công một kết quả PASS mà chưa chạy verifier.

## 16. Khi nào một verification failure còn phải chặn CI?

Không phải failure nào cũng nên được phép đi qua vì pending. Tổ chức cần ít nhất những ranh giới sau:

| Trường hợp | Cách xử lý mong đợi |
|---|---|
| Pact đã được provider branch hỗ trợ, nay fail | Chặn provider build như regression |
| Pact mới, pending, actual mismatch | Publish FAIL; có thể không chặn provider build |
| Không tải được Pact vì Broker/token/network lỗi | Báo lỗi hạ tầng, không gọi đó là “pending pass” |
| Không có interaction nào được thực thi | Báo rõ “not verified”; kiểm soát bằng CI policy |
| Provider state setup fail | Điều tra fixture/quyền, không âm thầm bỏ qua |
| Sai provider version/branch metadata | Sửa provenance, không publish kết quả đáng ngờ |
| Verifier hoặc Pact specification không tương thích | Sửa toolchain/config, không dùng pending để che |
| Consumer sắp deploy đòi Pact mới nhưng provider chưa PASS | `can-i-deploy` phải dùng bằng chứng thực, không suy từ màu xanh provider CI |

Tùy cách Pact JVM xử lý lỗi ở mức setup, test invocation hoặc broker loading, CI có thể cần **gate riêng** cho các lỗi không phải matcher mismatch. Đừng dựa duy nhất vào exit code tổng hợp khi bật pending.

## 17. can-i-deploy khác hoàn toàn với pending

Đây là điểm cần nắm vững nhất trong vận hành.

**Pending** trả lời theo ngữ cảnh provider build: “Một failure của contract mới có nhất thiết làm đỏ job provider ngay lúc này không?”

**can-i-deploy** trả lời theo ngữ cảnh môi trường và version: “Đã có đủ bằng chứng rằng application version sắp deploy tương thích với các versions có liên quan ở nơi sẽ deploy chưa?”

Ví dụ:

```text
Consumer: OrderService O-102
Pact: P2 requires expiresAt

Provider: InventoryService I-201, deployed in production
Actual verification of I-201 against P2: FAILED
Pending in provider main job: true
Provider job exit code: 0 under pending policy
```

Kết luận:

- Provider CI có thể xanh để đội InventoryService tiếp tục phát triển.
- Nhưng **O-102 không thể được xem là tương thích với I-201 chỉ vì CI provider xanh**.
- Broker vẫn cần actual verification result P2=FAIL hoặc đánh dấu thiếu bằng chứng nếu kết quả chưa được công bố.
- `can-i-deploy` dùng trạng thái tương thích theo Pact contents và application versions, không thay failure thành PASS chỉ vì pending.

Lệnh minh họa khi dùng Pact Broker CLI:

```bash
pact-broker can-i-deploy \
  --pacticipant "OrderService" \
  --version "<immutable-consumer-version>" \
  --to-environment "production"
```

CLI flags, authentication và configuration cần khớp bản đang cài. Câu hỏi hướng đến consumer version sắp được đưa vào môi trường mà InventoryService đang chạy một provider version cụ thể. Không cần một trường `pending=false` trong lệnh để “ép tương thích”; actual verification evidence mới là yếu tố quyết định.

### 17.1. Chưa verify không đồng nghĩa fail do code, nhưng cũng không phải PASS

Nếu P2 chưa được InventoryService I-201 verify, Broker thiếu bằng chứng. Nếu đã verify và mismatch, có bằng chứng không tương thích. Hai tình huống có nguyên nhân khác nhau nhưng đều không cho phép suy rằng O-102 an toàn.

Pipeline cần báo rõ “incompatible”, “unknown/missing evidence” hoặc trạng thái tương ứng do Broker trả, thay vì gom hết thành “test passed” khi provider job có exit status 0.

## 18. Quan hệ với provider main branch và consumer main branch

Có hai thông tin dễ nhầm tên:

```text
OrderService main branch: main
InventoryService main branch: master

OrderService version O-105:
  branch main
  Pact P3

InventoryService version I-225:
  branch feature/expiry
  verifying P3
```

Khi provider CI dùng `mainBranch: true` để chọn consumer versions, nó hỏi **main branch của OrderService** (trong ví dụ `main`). Khi tính pending cho verification của I-225, hệ thống cần biết **provider version branch** là `feature/expiry`, không phải `master` và cũng không phải consumer `main`.

Do đó:

- `mainBranch: true` trong selectors là **điều kiện chọn consumer Pact**.
- `providerVersionBranch` là **ngữ cảnh version của provider hiện đang được kiểm tra**.
- Pacticipant main branch của provider là **cấu hình danh tính ứng dụng**, không phải giá trị phải truyền cho mọi build nếu build đang ở feature branch.

Một InventoryService provider version chạy trên `feature/expiry` mà báo branch `master` có thể làm sai lịch sử pending. Một OrderService phiên bản trên feature branch không được chọn chỉ vì InventoryService feature branch có cùng tên, trừ khi pipeline bật matching-branch selection hoặc selector tương ứng.

## 19. Phân tích ba ca dễ nhầm lẫn

### Ca A — Pact được chọn bởi mainBranch, nhưng vẫn pending

```text
Selectors: latest consumer main branch
Chosen: P3 from OrderService/main
InventoryService/main has never passed P3
Result: P3 FAIL
```

P3 được chọn **tường minh**. Nó có thể pending vì provider main chưa hỗ trợ. Như vậy pending **không** có nghĩa chỉ áp dụng cho WIP.

### Ca B — Pact được chọn do WIP dù feature branch không trong selectors

```text
Selectors: latest main + deployed versions
OrderService/feature/expiry publishes P4
WIP enabled and P4 qualifies
Chosen: P4 additionally
Result on InventoryService/main: FAIL
```

P4 được kiểm tra sớm mà không cần thêm feature branch cụ thể vào cấu hình selectors. Nó có thể pending nếu điều kiện áp dụng được đáp ứng. Nhưng P4 chưa được xác minh thành công nên consumer version cần P4 vẫn không thể coi là safe-to-deploy.

### Ca C — Đã PASS trên feature, fail trên main

```text
InventoryService/feature/expiry:
  P4 PASS published

InventoryService/main:
  P4 FAIL
```

Không suy rằng PASS trên feature đồng nghĩa main compatible. Phải biết provider version nào đã verify, thuộc branch nào và version nào đang hoặc sẽ deploy. Nếu main chưa chứa code của feature, việc P4 fail trên main vẫn phản ánh thực tế. Mục tiêu là triển khai main/provider version phù hợp rồi verify/PASS, không đổi metadata để “lấy” success của feature.

## 20. Những sai lầm cấu hình phổ biến

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Đồng nhất WIP với pending | Không biết Pact được chọn vì lý do gì | Báo cáo selection reason và pending riêng |
| Xem pending FAIL là PASS | False confidence khi triển khai | Publish actual FAIL; can-i-deploy dùng matrix |
| Không truyền provider version branch | Pending/WIP thiếu ngữ cảnh theo nhánh | Cung cấp branch thật của provider build |
| Mọi provider CI đều báo branch `main` | Trộn kết quả feature vào main history | Dùng CI source branch có provenance |
| Dùng consumer branch làm provider branch | Classification sai | Tách metadata hai pacticipants |
| Dùng `mainBranch:true` nhưng không khai main branch consumer | Chọn thiếu Pact | Khai báo main branch cho từng consumer pacticipant |
| Dùng WIP và chọn cutoff quá mới | Bỏ lỡ Pact cần theo dõi | Review ngày rollout và danh sách WIP |
| Dùng cutoff quá cũ không kiểm soát | Nhiều Pact lịch sử gây nhiễu | Phạm vi theo chính sách và báo cáo |
| Provider CI không publish results | Broker không học được success/failure | Publish theo provider version, kiểm tra outcome |
| Xóa Pact khỏi selectors để hết đỏ | Bỏ mất bằng chứng của deployed consumer | Dùng selectors phù hợp, sửa incompatibility thật |
| Chỉ chọn latest main | Bỏ sót consumer cũ đang production | Kết hợp deployed/released selectors |
| Chỉ chọn matching branch | Có thể không chọn interaction nào | Có baseline selectors và kiểm tra số tests |
| Nuốt mọi test failures | Che cả regression và lỗi setup | Để cơ chế pending xử lý đúng loại failure |
| Xem WIP là mọi feature Pact | Đánh giá sai coverage | Xem tập Pact và tiêu chí đủ điều kiện thực |
| Publish PASS thủ công cho Pact pending | Dữ liệu tương thích bị giả mạo | Chỉ công bố kết quả verifier thật |
| Coi provider main xanh nghĩa consumer feature deploy được | Triển khai khi chưa đủ bằng chứng | Chạy can-i-deploy theo version/environment |

### 20.1. Không phải mọi pipeline xanh đều đáng tin như nhau

Có ít nhất bốn khả năng:

1. Tất cả Pact được chọn đều PASS.
2. Một vài Pact pending FAIL nhưng build policy cho phép xanh.
3. Không có Pact nào được chọn hoặc executed.
4. CI đã ignore failures/skip tests sai cách.

Chỉ trường hợp 1 chứng minh mọi interaction được chạy đều tương thích. Trường hợp 2 là cơ chế phối hợp phát triển có chủ đích, cần hiển thị rõ; trường hợp 3 và 4 là vấn đề chất lượng pipeline cần xử lý.

## 21. Thiết kế báo cáo CI không che mất pending/WIP

Một bản tổng hợp hữu ích cho đội InventoryService:

```text
Provider pacticipant: InventoryService
Provider app version: I-225
Provider version branch: main

Pact selection:
  P1 - OrderService/main       - explicit selector
  S1 - ShippingService/deploy  - explicit selector
  P2 - OrderService/feature    - WIP selection

Pact verification:
  P1 - PASS  - non-pending
  S1 - PASS  - non-pending
  P2 - FAIL  - pending
       Mismatch: missing response field $.expiresAt

Actual compatibility with P2: NO
Provider build outcome: GREEN under pending policy
Deploy gate for consumer requiring P2: NOT SATISFIED
```

Đây là cấu trúc báo cáo **minh họa** do nhóm có thể xây dựng, không phải format mặc định của Pact JVM. Một report tốt cần cho người đọc biết:

- Tập Pact được chọn và lý do chọn.
- Provider application version và branch thật.
- Mỗi Pact có pending không, actual verification PASS/FAIL.
- Mismatch quan trọng nếu có.
- Tổng số interactions đã chạy.
- Sự khác biệt giữa provider build outcome và `can-i-deploy`.

Không biến báo cáo CI thành danh sách “success” chỉ vì test command trả exit code 0.

## 22. Kết hợp Spring Cloud Contract mà không nhầm ý nghĩa

Trong cùng hệ thống Java/Spring, nhóm có thể dùng Spring Cloud Contract (SCC) để tạo provider generated tests và stubs từ DSL Groovy/YAML. Các kiểm thử đó có thể phát hiện vi phạm hợp đồng ở phía provider và giúp consumer chạy dựa trên stub.

Tuy nhiên:

- **Pending/WIP/provider branch** ở bài này là ngữ nghĩa quản lý Pact Broker và Pact provider verification, không phải các thuộc tính tự động có ở mọi SCC generated test.
- Một stub SCC được tải thành công không chứng minh provider hiện tại có actual verification PASS với Pact mới.
- Kết quả Pact Broker `can-i-deploy` dựa trên Pact content và verification evidence đã được công bố trong Broker, không tự tổng hợp kết quả SCC nếu không có tích hợp được thiết kế riêng.
- Nếu hệ thống dùng cả Pact lẫn SCC, cần phân biệt nguồn contract, version của application, build artifact và gate tương ứng để tránh “hai công cụ đều xanh” nhưng vẫn thiếu một mảnh bằng chứng quan trọng.

Điểm giao nhau là nguyên tắc: **contract phải phản ánh nhu cầu consumer, provider phải xác minh implementation thật, dữ liệu test phải cô lập và kết quả phải truy vết theo phiên bản**.

## 23. Bài thực hành: dự đoán kết quả trước khi chạy

Cho dữ liệu giả định:

```text
Provider: InventoryService
Branch: main
Version: I-300

Selectors:
  latest consumer main branch
  deployed or released versions

WIP enabled: yes
Pending enabled: yes
WIP since: 2026-01-01

Pacts:
  P1: latest OrderService/main; previously PASS on provider main
  P2: OrderService/feature/expiry; new and WIP-eligible
  S1: deployed ShippingService; previously PASS on provider main
  B1: latest BillingService/main; never PASS on provider main

Actual:
  P1 PASS
  P2 FAIL
  S1 FAIL
  B1 FAIL
```

Tự phân tích:

**Câu 1 — Pact nào được chọn tường minh?** P1 và B1 bởi main-branch selector; S1 bởi deployed/released selector.

**Câu 2 — Pact nào có thể được bổ sung nhờ WIP?** P2 nếu thỏa đúng các điều kiện WIP của Broker đang dùng và mốc thời gian đã cấu hình.

**Câu 3 — P2 FAIL có bắt buộc làm provider build đỏ không?** Nếu P2 được đánh giá pending và cơ chế pending đã bật đúng, failure được ghi nhận nhưng có thể không làm đỏ build.

**Câu 4 — S1 FAIL có nên làm build đỏ không?** Có; S1 đã được provider main hỗ trợ theo giả định, nên đây là regression non-pending.

**Câu 5 — B1 FAIL có thể pending dù không phải WIP không?** Có. B1 do selector main-branch chọn tường minh nhưng chưa được provider main hỗ trợ.

**Câu 6 — Kết quả build cuối là gì?** Vì S1 non-pending FAIL, provider build **phải thất bại** theo cơ chế thông thường, bất kể P2/B1 là pending.

**Câu 7 — Nếu sửa S1 để PASS, có thể deploy một consumer cần P2 không?** Không được kết luận vậy. P2 vẫn FAIL, nên compatibility cho consumer version yêu cầu P2 chưa được chứng minh.

**Câu 8 — Nếu provider chuyển sang branch `feature/expiry` thì pending P2 vẫn như cũ?** Không nên giả định. Broker đánh giá dựa trên lịch sử của provider branch tương ứng; phải cung cấp branch thật và xem metadata pending thực được trả.

Bài thực hành hoàn thành khi người học không nhầm “được chọn”, “được đánh dấu pending”, “kết quả verifier” và “có thể deploy”.

## 24. Quy trình xử lý một Pact mới thất bại mà không gây tắc nghẽn

Khi provider CI xuất hiện một pending/WIP failure:

1. **Xác nhận Pact thực sự mới:** xem consumer pacticipant, version, branch và Pact content identity.
2. **Đọc interaction/mismatch:** biết rõ provider đang thiếu field, status, header hay message shape nào.
3. **Kiểm tra provider state:** xác định mismatch không xuất phát từ test fixture sai.
4. **Thông báo cho consumer owner:** thống nhất yêu cầu, thời điểm rollout và khả năng giữ tương thích ngược.
5. **Tạo provider change trên nhánh phù hợp:** dùng feature branch hoặc triển khai bổ sung không phá client cũ.
6. **Verify Pact mới trên feature:** publish actual result với provider version và branch chính xác.
7. **Giữ main regression tests:** những Pact đã hỗ trợ và Pact của deployed consumers phải tiếp tục được xác minh.
8. **Merge và verify provider main:** không chỉ dựa vào success trên feature.
9. **Đánh giá can-i-deploy:** consumer mới chỉ triển khai khi các provider versions liên quan có bằng chứng.
10. **Record deployment/release:** cập nhật dữ liệu môi trường để các lần kiểm tra sau không bỏ sót version đang chạy.

Chính sách pending làm công việc phối hợp **linh hoạt hơn**, không phải cho phép phát hành một contract mà provider thực sự chưa đáp ứng.

## 25. Checklist vận hành pending, WIP và provider branch

- [ ] Tên consumer/provider pacticipants ổn định và giống giữa Pact JSON, Broker, JUnit tests.
- [ ] Consumer versions được publish với immutable version, branch và Pact content đúng.
- [ ] Main branch được khai báo riêng cho từng consumer pacticipant.
- [ ] Provider version là build/commit bất biến.
- [ ] **Provider version branch** phản ánh đúng branch của code được verify.
- [ ] Không dùng consumer branch làm provider branch.
- [ ] Selectors main/deployed/matching được cấu hình theo mục tiêu verification.
- [ ] Đã hiểu main branch selector khác provider version branch.
- [ ] WIP selection được bật có chủ đích và giới hạn bằng mốc thời gian được review.
- [ ] Đã xác nhận những Pact WIP thực tế được Broker thêm, không đoán từ tên branch.
- [ ] Pending được bật trong toolchain hỗ trợ và actual failure vẫn được báo cáo.
- [ ] Provider verification results được publish theo provider version/branch.
- [ ] Pact pending FAIL không bị ghi thành verification PASS.
- [ ] Pact đã được hỗ trợ và nay fail được xem là regression, không che bằng ignore-failures.
- [ ] Không để CI xanh khi 0 Pact/0 interaction được chạy mà không có lý do rõ.
- [ ] Lỗi tải Broker, auth, setup state, môi trường và runtime không bị gắn nhãn nhầm pending PASS.
- [ ] Provider verification chạy trên implementation thật, không chỉ mock/stub.
- [ ] Data fixture cô lập, lặp lại được và không đụng production.
- [ ] CI report hiển thị selection reason, pending flag, actual PASS/FAIL và provider branch.
- [ ] Feature branch PASS không được suy thành main/provider production PASS.
- [ ] can-i-deploy dùng đúng pacticipant, app version và target environment.
- [ ] Deployed/released consumer versions vẫn được xét ngay cả khi không còn là latest main.
- [ ] Pending/WIP không thay thế security, stateful, broker integration hoặc nghiệp vụ tests.
- [ ] Broker token, Pact artifacts và logs không chứa secrets/PII production.
- [ ] Mọi thay đổi policy/cutoff/branch được review vì có thể thay đổi tập Pact được kiểm tra.

**Kết luận:** **WIP** trả lời “có nên kéo thêm những Pact mới đủ điều kiện vào lần xác minh không?”, **pending** trả lời “một Pact chưa được hỗ trợ thất bại có nhất thiết làm đỏ provider build không?”, còn **provider branch** xác định ngữ cảnh lịch sử để đánh giá việc hỗ trợ Pact. Ba cơ chế phải đi cùng consumer version selectors, application versions bất biến và verification results thực tế. Một pending/WIP Pact thất bại vẫn là **không tương thích** cho cặp phiên bản liên quan; chỉ có bằng chứng provider verification PASS và một cổng `can-i-deploy` xét đúng môi trường mới giúp quyết định triển khai đáng tin cậy.
