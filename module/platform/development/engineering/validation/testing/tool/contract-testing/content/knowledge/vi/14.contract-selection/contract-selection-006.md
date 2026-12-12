# Work In Progress pact và phạm vi includeWipPactsSince

## 1. Vì sao cần xét Work In Progress pacts?

Giả sử `order-service` (consumer) gọi `inventory-service` (provider) qua HTTP. Ở nhánh `main`, consumer chỉ cần dữ liệu tồn kho cơ bản:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"SKU-42","quantity":5}
~~~

Trong khi đó, developer consumer đang phát triển nhánh `feature/reservation` và cần thêm trường `reservable`. Consumer test sinh một pact mới, rồi publish lên Pact Broker với tên nhánh này. Provider vẫn chạy CI trên `main` và chỉ chọn pact mới nhất từ **main branch của các consumer**.

Kết quả: provider CI có thể báo **PASS** với pact cũ, nhưng **không nhìn thấy** pact tính năng mới chưa được chọn trong selectors. Đội provider mất cơ hội phát hiện sớm kỳ vọng `reservable` trước khi hai bên phối hợp phát hành.

**Work In Progress pacts** (viết tắt **WIP pacts**) giải quyết phần việc này: trong workflow Pact Broker hỗ trợ WIP, Broker có thể **tự bổ sung những pact còn trong quá trình phát triển, chưa nằm trong tập chọn tường minh và phù hợp điều kiện WIP**, để provider nhận phản hồi sớm về các consumer contracts mới.

`includeWipPactsSince` là **mốc ngày giới hạn phạm vi xét WIP pacts**. Nó giúp provider không phải tự động kéo vào mọi hợp đồng lịch sử quá cũ chỉ vì đã bật cơ chế WIP.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, nội dung này liên kết Pact JVM consumer test, provider verification Java/Spring, Pact Broker, quản lý branch/version và CI/CD. Bài thuộc chương **Chọn hợp đồng**; mục tiêu là nắm **cách WIP mở rộng tập pact được xác minh và cách giới hạn phạm vi đó đúng mục đích**, không coi WIP là một cơ chế tự xác nhận tính tương thích.

> **Lưu ý phiên bản:** cách biểu diễn selector, thuộc tính bật WIP/pending, tiêu chí WIP chính xác và hành vi kết quả có thể phụ thuộc Pact Broker/Pact JVM và phiên bản công cụ. Các đoạn cấu hình minh họa cần đối chiếu phiên bản đang dùng trước khi đưa vào CI thật. Không giả định mọi bản Pact Broker đời cũ đều hỗ trợ cùng một cấu hình.

## 2. Bốn khái niệm phải tách bạch

| Khái niệm | Trả lời câu hỏi nào? | Tác động |
|---|---|---|
| **Consumer version selector** | Ta **chủ động** muốn kiểm tra những phiên bản consumer nào? | Tạo tập hợp pact được chọn tường minh |
| **WIP pacts** | Có pact đang phát triển nào đáng nhận phản hồi thêm dù **không được chọn tường minh**? | Broker có thể bổ sung pact vào tập verification |
| **`includeWipPactsSince`** | Chỉ xét WIP từ **mốc ngày** nào để không lôi toàn bộ lịch sử cũ vào? | Giới hạn tập ứng viên WIP |
| **Pending pact** | Kết quả của pact mới chưa được provider hỗ trợ nên ảnh hưởng thế nào đến **trạng thái build**? | Phân biệt mismatch cần ghi nhận với khả năng chặn provider build |

Những khái niệm này liên quan nhưng **không đồng nghĩa**:

- Một pact có thể được **chọn tường minh** mà không phải WIP.
- Một pact WIP có thể được **thêm tự động** bên cạnh các pact do selectors đã chọn.
- `includeWipPactsSince` chỉ giới hạn **ứng viên WIP**, không thay thế selectors.
- Pending là trạng thái/ngữ nghĩa **đánh giá kết quả verification**; WIP là câu chuyện **lựa chọn thêm hợp đồng**.

Nếu học nhầm WIP thành “bỏ qua những pact đang thất bại”, pipeline rất dễ trở thành nơi thu thập kết quả FAIL nhưng developer lại hiểu nhầm là provider đã tương thích.

## 3. Pact Broker biết gì về một pact?

Một pact không chỉ là JSON body. Broker lưu và liên kết những thông tin như:

~~~text
Consumer pacticipant: order-service
Consumer version:     C201 (commit/build bất biến)
Consumer branch:      feature/reservation
Provider pacticipant: inventory-service
Pact content:         GET /v1/inventory/{sku}
Published:            thời điểm pact được công bố

Provider version:     P501 (commit/build bất biến)
Provider branch:      main
Verification result:  PASS / FAIL đối với bản pact được xác minh
~~~

Các điều kiện WIP sử dụng **lịch sử và quan hệ phiên bản/nhánh/verifications trong Broker**, chứ không suy đoán trực tiếp từ tên interaction hoặc từ status code trong response.

Ví dụ, `feature/reservation` không tự động là WIP chỉ vì có chữ `feature`. Broker phải xét các quy tắc liên quan đến pact mới, việc được chọn hay chưa, thời điểm và lịch sử verification. Một nhánh `main` cũng có thể có thay đổi mới; ngược lại, một pact từ feature branch đã được xác minh thành công theo ngữ cảnh thích hợp có thể không còn là ứng viên WIP cho cùng phạm vi.

**Đừng đổi tên branch giả để “ép” WIP xuất hiện**. Cần publish đúng consumer version/branch và cấu hình WIP ở phía provider một cách minh bạch.

## 4. Consumer-driven workflow trước khi bật WIP

Luồng bình thường:

~~~mermaid
flowchart TD
    A["order-service consumer Pact tests"] --> B["Publish Pact C-main, branch main"]
    C["order-service feature Pact tests"] --> D["Publish Pact C-feature, branch feature/reservation"]
    B --> E["Pact Broker"]
    D --> E
    E --> F["Provider CI với explicit selector: mainBranch"]
    F --> G["Chọn pact main được chỉ định"]
    G --> H["inventory-service provider verification"]
    H --> I["Publish result cho provider version"]
~~~

Đây là trường hợp **chỉ có selection tường minh**. Pact `C-feature` đã có ở Broker, nhưng nếu không nằm trong selector thì nó có thể **không được kiểm tra** trong lượt provider CI.

Hậu quả không nhất thiết là phát hành đã không an toàn — feature branch có thể chưa deploy — nhưng mất cơ hội nhận phản hồi sớm từ provider. Khi hai nhóm muốn triển khai liên tục và phối hợp ít hơn, khoảng trống này trở nên quan trọng.

## 5. Điều gì thay đổi khi bật WIP?

Vẫn chọn những pact quan trọng bằng selector, đồng thời yêu cầu Broker tìm thêm các ứng viên WIP phù hợp:

~~~mermaid
flowchart TD
    A["Provider version + branch"] --> B["Pact Broker"]
    C["Explicit consumer version selectors"] --> B
    D["Enable WIP + includeWipPactsSince"] --> B
    B --> E["Tập pact được chọn tường minh"]
    B --> F["Ứng viên WIP hợp lệ theo Broker"]
    E --> G["Tập pact cuối cùng cho provider verification"]
    F --> G
    G --> H["Pact JVM chạy từng interaction trên Spring provider"]
    H --> I["Ghi PASS/FAIL theo pact và provider version"]
~~~

Có thể hình dung:

~~~text
Pacts được chọn để verify
    = pacts theo selector chủ động
      + pacts WIP bổ sung do Broker xét được
      - trùng lặp đã được Broker xử lý theo quy tắc lựa chọn
~~~

Đây là công thức **khái niệm**, không phải định nghĩa toán học đầy đủ về tập WIP trong mọi phiên bản. Broker còn áp dụng điều kiện về phiên bản nội dung pact, nhánh provider và lịch sử verification. Không nên tự viết script lọc các pact “chưa từng PASS ở đâu” rồi khẳng định chúng tương đương hoàn toàn với WIP selection của Broker.

### WIP không thay thế explicit selectors

Nếu mục tiêu bắt buộc là bảo vệ những consumer **đang deployed production**, hãy dùng selectors/deployment metadata thích hợp. Đừng chờ các pact đó được chọn như WIP: WIP được thiết kế để bổ sung **thay đổi đang phát triển**, không đại diện cho danh sách đầy đủ những tích hợp cần an toàn trước deployment.

## 6. “Work In Progress” nghĩa là gì về mặt lựa chọn?

Ở mức vận hành, hãy nghĩ về WIP như những bản pact mới đáng được provider biết đến, **chưa được tập selectors hiện tại chọn** và còn trong trạng thái cần phản hồi đối với **ngữ cảnh provider đang verify**. Khi Pact Broker tính toán WIP, nó dựa trên metadata/lịch sử verification chứ không dựa vào một flag `wip=true` do consumer tự thêm vào JSON.

Một kịch bản:

| Pact | Consumer branch | Tình hình minh họa | Nhận xét |
|---|---|---|---|
| A | `main` | Được selector `mainBranch` chọn | Không cần thêm từ WIP lần nữa |
| B | `feature/reservation` | Pact mới, chưa được chọn và chưa được provider branch hỗ trợ theo lịch sử liên quan | Có thể là WIP candidate |
| C | `feature/legacy-ui` | Pact cũ, không được chọn, ngoài mốc ngày WIP đã đặt | Có thể không được tự thêm |
| D | `feature/reporting` | Pact đã được xác minh trong phạm vi liên quan | Cần xét lịch sử/quy tắc Broker, không kết luận từ tên branch |

Từ **“có thể”** ở đây có chủ đích: eligibility do Pact Broker xác định dựa trên dữ liệu thực, không phải chỉ từ một bảng do người viết tưởng tượng. Khi cần chắc chắn ứng viên nào được chọn, xem **danh sách pact thực tế Broker trả về cho provider verification**.

### Một consumer có nhiều phiên bản trên cùng nhánh

Giả sử nhánh `feature/reservation` publish C201, C202 rồi C203. WIP selection không phải một vòng lặp nhằm verify **mọi commit đã từng publish trên nhánh**. Các workflow selectors thông thường chú trọng những phiên bản pact mới nhất/phù hợp theo nhánh và các điều kiện Broker. Nếu muốn kiểm tra chính xác một consumer version lịch sử, hãy dùng selector/version cụ thể thay vì kỳ vọng WIP kéo toàn bộ lịch sử.

### Không phải “tất cả pact chưa verify”

Người mới thường định nghĩa:

> “Pact nào chưa có PASS thì tự động là WIP mãi mãi.”

Định nghĩa này quá rộng. Lịch sử xác minh có thể phụ thuộc provider branch, pact content và phiên bản; mốc `includeWipPactsSince` cũng loại bớt ứng viên cũ. Pact đã bị thay thế bởi nội dung mới trên nhánh cũng không nhất thiết cần được chọn như một ứng viên độc lập. Chính Broker là nguồn quyết định tập WIP được truy vấn.

## 7. `includeWipPactsSince` làm gì?

`includeWipPactsSince` là tham số cấu hình giới hạn **thời gian bắt đầu xét WIP pacts**. Trong nhiều tích hợp, giá trị là ngày lịch theo ISO:

~~~text
YYYY-MM-DD
~~~

Ví dụ:

~~~text
includeWipPactsSince = 2026-10-01
~~~

Ý nghĩa thực hành: khi lấy thêm các ứng viên WIP, Broker dùng mốc ngày này để **không kéo theo lịch sử pact quá cũ ngoài phạm vi WIP được quan tâm**, theo quy tắc ngày publish/thay đổi pact được hỗ trợ bởi phiên bản Broker.

Đây là điểm quan trọng:

- Nó **không** có nghĩa “chỉ chạy verification từ ngày 01/10/2026”.
- Nó **không** thay thế version của consumer/provider.
- Nó **không** có nghĩa “chỉ xét commit Git từ ngày 01/10/2026” bằng cách đọc Git.
- Nó **không** lọc từng HTTP interaction theo ngày bên trong pact.
- Nó **không** loại pact được chọn tường minh chỉ vì pact đó đã tồn tại trước ngày cutoff.
- Nó **không** tự tạo bằng chứng PASS cho các WIP mới.

### “Since” không phải giới hạn của mọi hợp đồng

Giả sử selector chủ động chọn pact consumer C-main đã publish từ tháng 8, còn WIP cutoff là 01/10:

~~~text
Explicit selector:
  mainBranch -> C-main (publish từ 2026-08)

WIP selection:
  includeWipPactsSince -> 2026-10-01
~~~

Pact C-main vẫn có thể được chọn **vì selector chủ động**. Cutoff chỉ áp dụng cho **tập WIP bổ sung**, không xóa pact trong tập explicit. Nếu provider build bất ngờ “không thấy C-main”, nguyên nhân không thể chỉ suy là nó cũ hơn `includeWipPactsSince`; phải kiểm tra selectors.

### Ngày là mốc selection, không phải thời hạn sử dụng

Một pact từ tháng 10 không tự “hết hạn” vào tháng 11. Khi đã có verification và dữ liệu deployment, nó tiếp tục có giá trị lịch sử phù hợp. `includeWipPactsSince` chỉ giúp xác định **có xét nó như WIP candidate trong một truy vấn selection hay không**.

## 8. Mốc ngày được tính dựa trên dữ liệu nào?

Điểm dễ sai là nghĩ Broker nhìn vào `git log` hoặc tên branch để so ngày. Broker chủ yếu có dữ liệu pact/version/publication và lịch sử verification do các pipeline đã publish.

Nếu cùng một nội dung pact đã được publish từ lâu, rồi một consumer version mới lại publish **nội dung y hệt** sau cutoff, kết quả WIP eligibility có thể phụ thuộc quy tắc của Broker về **thời điểm nội dung pact được ghi nhận/đổi**. Vì thế:

1. Không dùng ngày của commit code như thể nó chắc chắn là ngày của pact trong Broker.
2. Không giả định publish lại pact cũ với version mới sẽ luôn biến nó thành WIP “mới”.
3. Không giả định một pact thay đổi nội dung sau cutoff vẫn là “pact cũ” chỉ vì branch xuất hiện từ lâu.
4. Khi điều tra, xem timeline/history và bản nội dung pact thực sự mà Broker lựa chọn.

Một cách đọc an toàn là: **mốc WIP được Broker áp dụng lên lịch sử hợp đồng mà Broker biết**, theo quy tắc của phiên bản đang dùng; nó không trực tiếp áp dụng lên lịch sử Git.

### Ví dụ có thay đổi nội dung

~~~text
2026-08-15: Consumer branch publish Pact X1 (không có reservable).
2026-10-10: Consumer branch publish Pact X2 (thêm reservable).
2026-10-01: Provider đặt includeWipPactsSince.
~~~

Pact X2 thể hiện thay đổi hợp đồng mới sau cutoff. Nó là một ứng viên cần Broker xét theo luật WIP nếu các điều kiện khác thỏa, dù branch đã được tạo từ tháng 8. Đây là lý do không nên dùng “ngày tạo branch” để thay thế `includeWipPactsSince`.

Ngược lại, nếu X1 chỉ được **publish lại nguyên nội dung** với một version khác, khả năng chọn WIP phải được hiểu theo mô hình version/content của Broker, không tự coi mỗi lần publish lại là một hợp đồng mới khác biệt.

## 9. Bật WIP trong Pact JVM: cấu hình minh họa

Trong Pact JVM provider verification với nguồn Pact Broker, cần cấu hình các phần:

1. Tên provider pacticipant.
2. URL và authentication tới Broker.
3. Consumer version selectors chủ động.
4. Provider version và provider branch hiện tại.
5. Pending/WIP support và mốc `includeWipPactsSince`.
6. Publish verification results nếu muốn Broker có bằng chứng.

Ví dụ **ý định cấu hình**:

~~~text
Provider: inventory-service
Provider version: P501
Provider branch: main

Consumer version selectors:
  - mainBranch
  - deployedOrReleased

Enable pending pacts: true
Include WIP pacts since: 2026-10-01
Publish verification results: true
~~~

Đây **không phải** file cấu hình có thể nạp trực tiếp. Nó làm rõ trách nhiệm của từng tùy chọn trước khi chuyển thành Pact JVM annotation/JVM properties tương ứng.

### Tùy chọn JVM thường gặp

Ở các phiên bản Pact JVM có hỗ trợ cấu hình WIP thông qua JVM properties, có thể gặp những key dạng:

~~~properties
pactbroker.enablePending=true
pactbroker.includeWipPactsSince=2026-10-01
pact.provider.version=P501
pact.provider.branch=main
pact.verifier.publishResults=true
~~~

**Cú pháp minh họa, phụ thuộc phiên bản Pact JVM**: hãy xác nhận key của thư viện, cách cấu hình pending/WIP, và cách chuyển JVM system properties vào JVM đang chạy tests. Một số phiên bản cũng có thuộc tính trên `@PactBroker`; cách dùng annotation và khả năng selector cần đối chiếu bản dependency cụ thể. Không trộn các ví dụ cũ/mới và kết luận một property không được đọc là tính năng WIP hỏng.

Với Gradle, lưu ý `-D` truyền vào **Gradle daemon** không nhất thiết tự tới JVM test worker nếu test task chưa chuyển system properties. Với Maven Surefire/Failsafe, phải xác nhận JUnit provider tests chạy trong phase và fork được cấu hình tương ứng. Bài này chỉ mô tả cấu hình, không yêu cầu chạy Gradle/Maven hay kiểm tra project.

### Mẫu annotation ở mức cấu trúc

~~~java
@Provider("inventory-service")
@PactBroker(
    // URL, authentication, selectors và WIP/pending options
    // theo phiên bản Pact JVM JUnit5 mà dự án chọn.
)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {
    // @BeforeEach setTarget(...)
    // @State(...) cho từng loại dữ liệu
    // @TestTemplate + PactVerificationInvocationContextProvider
    // context.verifyInteraction()
}
~~~

Đây là **khung kiến trúc**, không phải class Java đã có đủ imports hoặc cú pháp annotation hoàn chỉnh để build. Chưa xác định phiên bản Pact JVM và chính xác selectors thì không nên gắn một signature chi tiết chưa được kiểm tra vào mã production.

## 10. Provider verification vẫn phải gửi request thật

Việc bật WIP chỉ thay đổi **tập Pact được lấy để verify**, không thay đổi bản chất verification:

~~~java
@TestTemplate
@ExtendWith(PactVerificationInvocationContextProvider.class)
void verifyPactInteraction(PactVerificationContext context) {
    context.verifyInteraction();
}
~~~

Một provider test Java/Spring có thể có:

~~~java
@LocalServerPort
int port;

@BeforeEach
void configureTarget(PactVerificationContext context) {
    context.setTarget(new HttpTestTarget("localhost", port));
}

@State("SKU-42 exists with five units")
void setupInventory() {
    inventoryFixture.replaceSku("SKU-42", 5);
}
~~~

Ví dụ chỉ trình bày phần JUnit5/Pact JVM/Spring cần quan tâm; `inventoryFixture` do dự án tự viết, và lớp test cần cấu hình `@Provider`, Pact Broker, Spring test context, imports, dependencies. Khi Broker thêm WIP pact, `PactVerificationInvocationContextProvider` tạo invocation cho tương tác của các pact đã được chọn theo cơ chế tương ứng.

Nếu WIP pact mới yêu cầu state `"SKU-42 can be reserved"` nhưng provider chưa có handler, verification có thể thất bại vì **chưa chuẩn bị được provider state**, trước cả khi so sánh JSON. Đây là một tín hiệu hữu ích để hai nhóm phối hợp, không phải lỗi của `includeWipPactsSince`.

## 11. Phân biệt ba trạng thái: được chọn, chạy FAIL và chặn build

Một trường hợp cụ thể:

~~~text
Provider branch: main, version P501
Explicit pact:  order-service C-main
WIP pact:       order-service C-feature, thêm trường reservable

Kết quả:
  C-main:     verification PASS
  C-feature:  verification FAIL (provider chưa trả reservable)
~~~

Cần hỏi **ba câu khác nhau**:

1. **Có được chọn để chạy không?** WIP giúp C-feature đi vào phạm vi.
2. **Có thật sự tương thích không?** FAIL nghĩa là provider P501 **chưa đáp ứng** interaction C-feature.
3. **CI build có bị fail ngay không?** Phụ thuộc cơ chế pending/WIP và chính sách pipeline; một mismatch ở pact mới có thể được ghi nhận mà không nhất thiết chặn provider branch đã ổn định.

Không gộp câu 2 và câu 3 thành một kết luận. **Build xanh không luôn đồng nghĩa tất cả pact được verify đã PASS.**

### Pending pacts là gì?

Một pact mới có thể được coi là **pending** trong phạm vi provider branch khi chưa được provider hỗ trợ thành công theo lịch sử liên quan. Khi pending behavior được bật, một verification failure cho pact pending có thể được **ghi nhận là thất bại của tương tác** nhưng **không buộc provider build thất bại theo cùng cách như pact đã được hỗ trợ**.

Điều này giúp consumer có thể publish một yêu cầu mới, provider nhận phản hồi sớm và cả hai nhóm phát triển độc lập, thay vì nhánh provider ổn định bị chặn chỉ vì nhu cầu mới chưa được triển khai.

Tuy nhiên:

- Pending **không biến FAIL thành PASS** trong Broker.
- Pending **không cho phép deploy** một consumer mới đang phụ thuộc vào behavior chưa được provider thực hiện.
- Pending **không có nghĩa các mismatch lâu năm không bao giờ phải sửa**.
- Một pact đã được hỗ trợ thành công rồi trở nên không tương thích lại có ý nghĩa khác một pact mới chưa được hỗ trợ; cần xét lịch sử và chính sách provider branch.

### WIP và pending phối hợp thế nào?

Trong những workflow Pact Broker/Pact JVM hỗ trợ, WIP selection được thiết kế cùng khả năng xử lý pending để **thêm pact chưa được yêu cầu trực tiếp mà không phá nhịp độ provider CI chỉ vì consumer vừa giới thiệu kỳ vọng mới**.

Điểm cần quan sát ở báo cáo:

~~~text
Selected from explicit selectors:
  order-service C-main -> PASS

Selected as WIP:
  order-service C-feature -> FAIL, pending according to Broker context

Provider CI outcome:
  evaluate with pending semantics of configured tool/version
~~~

Đây là **báo cáo ý niệm**, không phải output nguyên văn từ Pact JVM. Luôn phân biệt **verification outcome** với **test process exit/CI job status**; một bên nói về tương thích, bên kia nói pipeline có chặn lượt build hiện tại hay không.

## 12. Điều gì xảy ra khi một WIP pact được provider hỗ trợ?

Tiếp tục ví dụ:

~~~text
Ngày A:
  C-feature yêu cầu reservable
  Provider P501 thiếu reservable
  Verification(C-feature, P501) = FAIL

Ngày B:
  Provider P502 thêm reservable
  Verification(C-feature, P502) = PASS
~~~

Lúc này Broker có thêm bằng chứng tương thích cho provider version/branch đã được xác minh. Tùy quy tắc WIP của Broker, pact đó có thể không còn được xem là WIP cho cùng ngữ cảnh, hoặc selection thay đổi dựa trên lịch sử mới.

**Không xóa pact khỏi Broker** chỉ vì nó đã PASS. Pact/version/verification records vẫn là cơ sở để truy vấn tương thích giữa những phiên bản đã phát hành. Việc cleanup/retention có mục đích riêng, không phải cơ chế cốt lõi để “đánh dấu WIP đã xong”.

### WIP không tự động triển khai bất kỳ phía nào

Provider P502 pass với C-feature không có nghĩa P502 đã deployed. Consumer C-feature cũng chưa chắc được merge/release. Hai service cần pipeline triển khai riêng với `can-i-deploy` và deployment metadata thích hợp trước khi khẳng định cặp version đó đang vận hành an toàn.

## 13. Phạm vi WIP cutoff: ví dụ nhiều ngày và nhiều nhánh

Giả sử provider test ngày **12/12/2026**, cấu hình:

~~~text
includeWipPactsSince = 2026-10-01
~~~

Broker có các hợp đồng minh họa:

| Mã | Consumer branch | Mốc thay đổi hợp đồng | Được selector tường minh chọn? | Ý nghĩa |
|---|---|---|---|---|
| A | `main` | 2026-08-10 | Có | **Vẫn chạy** vì explicit selector |
| B | `feature/reservation` | 2026-11-03 | Không | **Đủ mới để xét WIP** nếu thỏa các điều kiện khác |
| C | `feature/reporting` | 2026-07-20 | Không | Có thể **nằm ngoài mốc WIP**, nếu không có thay đổi hợp đồng mới |
| D | `feature/returns` | 2026-10-15 | Không | Có thể là WIP candidate nếu còn cần provider branch hỗ trợ |
| E | `feature/legacy` | 2026-09-01, rồi có pact content thay đổi 2026-12-05 | Không | Phải xét bản nội dung mới và luật Broker, không chỉ ngày tạo branch |

Điều có thể nói chắc từ ví dụ:

1. Cấu hình cutoff **không loại A khỏi explicit selector**.
2. B và D nằm trong khoảng thời gian cần xét WIP, nhưng **không mặc nhiên** là WIP nếu các điều kiện Broker khác không thỏa.
3. C là trường hợp thể hiện vì sao cần cutoff.
4. E minh họa lý do phải phân biệt **ngày tạo branch** với **mốc thay đổi pact content**.

**Không dùng bảng này để tự thay thuật toán WIP của Broker.** Kết quả cuối cùng phải lấy từ truy vấn thực tế và lịch sử verification ở Broker đang vận hành.

## 14. Chọn mốc ngày nào cho `includeWipPactsSince`?

Một số chiến lược:

| Chiến lược mốc ngày | Ưu điểm | Rủi ro |
|---|---|---|
| Từ ngày tổ chức bắt đầu dùng Pact Broker đáng tin cậy | Dễ giải thích, hợp với dữ liệu từ lúc áp dụng | Có thể kéo nhiều pact cũ về sau |
| Từ ngày bắt đầu rollout tính năng WIP | Giới hạn scope rõ cho pilot | Có thể bỏ qua contract mới đã publish ngay trước rollout |
| Một mốc đủ gần trong quá khứ do hai nhóm thống nhất | Giảm nhiễu ban đầu | Cần kiểm tra những nhánh đang phát triển dài ngày |
| Mốc quá xa trong quá khứ | Khám phá nhiều ứng viên cũ | Chi phí verification và độ nhiễu cao |
| Ngày hiện tại mỗi lần chạy | Giảm số pact được tự thêm | Có thể **bỏ sót yêu cầu mới của hôm qua**; không phải mặc định nên dùng |

Một quy trình lựa chọn hợp lý:

1. Xác định **các nhánh consumer đang phát triển** cần nhận phản hồi sớm.
2. Xác định từ khi nào dữ liệu pact/branch/version trên Broker là đủ tin cậy.
3. Chọn mốc ngày **cố định có chủ đích** cho giai đoạn pilot, ví dụ `2026-10-01`.
4. Quan sát danh sách các pact **được thêm bởi WIP** và số lượt verification phát sinh.
5. Điều chỉnh mốc nếu quá rộng/quá hẹp, có giải thích và kiểm tra hệ quả.
6. Giữ selectors cho deployed/main/versions quan trọng **độc lập với cutoff**.

Không cần dùng một mốc duy nhất cho mọi provider nếu nhu cầu và lịch sử onboarding khác nhau. Nhưng nếu mỗi đội tự chọn mốc tùy tiện không tài liệu hóa, rất khó so sánh vì sao provider này nhìn thấy WIP contract còn provider kia thì không.

## 15. Không dùng ngày động để “tối ưu số test” một cách mù quáng

Phản ví dụ về ý định:

~~~text
Mỗi CI run:
  includeWipPactsSince = hôm nay
~~~

Nếu consumer publish thay đổi ngày hôm qua, hôm nay nó có thể không được xét như WIP theo cutoff mới. Một pipeline xanh vì **không kiểm tra hợp đồng cần nhận phản hồi** là tín hiệu sai.

Nếu muốn giảm số lần verification:

- Xác định rõ khối lượng pact nào đang bị thêm tự động.
- Tối ưu test fixtures và khả năng chạy HTTP provider test.
- Phân biệt quick feedback jobs với release safety jobs theo chính sách.
- Duy trì explicit selectors để bảo vệ production consumers.
- Xem lại retention/lịch sử và cutoff dựa trên mục tiêu, không dùng “hôm nay” như lối tắt.

`includeWipPactsSince` là công cụ quản lý phạm vi, không phải nút “ẩn đi những mismatch chưa muốn thấy”.

## 16. WIP đi cùng các consumer version selectors như thế nào?

Một chiến lược provider CI thực tế thường phối hợp:

~~~text
Required baseline:
  - consumer main branches
  - consumer versions deployed/released

Early feedback:
  - optional matching consumer branch
  - WIP pacts since a selected date
~~~

### `mainBranch` — bảo vệ hợp đồng ổn định

Selector này nhắm vào main branch theo metadata của từng consumer, không buộc mọi repository phải dùng đúng chuỗi branch `main`. Nếu consumer đang dùng `trunk` hoặc `master`, cần bảo đảm Broker biết main branch phù hợp.

### `deployedOrReleased` — bảo vệ consumer đang sử dụng

Đây là yếu tố rất quan trọng trước rollout provider: consumer đang chạy production có thể là version cũ, không phải commit mới nhất trên main branch. Cần metadata deployment/release đúng.

### `matchingBranch` — phối hợp cùng tên nhánh

Nếu consumer và provider đều có `feature/reservation`, selector matching branch giúp provider chủ động chọn pact trên nhánh tương ứng. Nếu consumer branch đã được chọn như vậy, pact của nó không cần được WIP tự thêm một lần nữa.

Khi hai repository đặt tên nhánh khác nhau, `matchingBranch` không tự biết hai công việc liên quan. WIP có thể giúp khám phá thêm pact mới; nếu cần kiểm tra **một consumer branch cụ thể**, dùng explicit selector thích hợp chứ đừng trông cậy vào WIP tình cờ chọn đúng.

## 17. Tại sao provider branch quan trọng khi xét WIP?

Provider branch không chỉ xuất hiện trong log. Nó giúp Broker hiểu **ngữ cảnh provider đang phát triển và lịch sử hỗ trợ pact**.

Ví dụ:

~~~text
Provider inventory-service:
  P501, branch main
  P502, branch feature/reservation

Consumer order-service:
  C201, branch feature/reservation
~~~

Provider P502 có thể đã pass C201 trên `feature/reservation`, trong khi P501 trên `main` chưa hỗ trợ. Không được suy rằng một PASS của P502 chứng minh P501 trên main đã hỗ trợ. WIP/pending semantics và selection có thể xem xét lịch sử theo provider branch tương ứng.

Do đó, provider CI cần publish **provider version và provider branch thực của code đang kiểm tra**:

~~~properties
pact.provider.version=P501
pact.provider.branch=main
~~~

Khi chạy P502, không được giữ nguyên version/branch P501. Ngược lại, nếu verifier chọn pact từ consumer feature branch, nó vẫn phải publish **branch của provider**, không copy branch của consumer vào metadata provider.

### Branch không thay thế version

~~~text
Sai:
  provider version = main

Đúng về nguyên tắc:
  provider version = commit SHA/build artifact ID bất biến
  provider branch  = main
~~~

Nếu dùng mỗi `main` làm version, kết quả verification của các commit khác nhau có thể bị gán sai cho cùng định danh, khiến tính toán tương thích thiếu đáng tin cậy.

## 18. Trường hợp WIP pact thất bại: làm gì trước?

Giả sử `C-feature` yêu cầu response:

~~~json
{
  "sku": "SKU-42",
  "quantity": 5,
  "reservable": true
}
~~~

Provider P501 trả:

~~~json
{
  "sku": "SKU-42",
  "quantity": 5
}
~~~

Mismatch là thiếu trường `reservable`. Cách xử lý:

1. Kiểm tra pact này là **được chọn tường minh hay được WIP bổ sung**.
2. Xác định consumer version/branch, provider version/branch.
3. Xem state được chuẩn bị có đúng không; không nhầm fixture lỗi với breaking change.
4. Kiểm tra matcher: pact có thật sự yêu cầu `reservable` hay chỉ body example không ràng buộc trường đó theo cách dự kiến?
5. Trao đổi với consumer về ý nghĩa field, khả năng đáp ứng và thời điểm triển khai.
6. Nếu provider chưa triển khai, coi FAIL là phản hồi sớm; không sửa pact JSON bằng tay để che sai khác.
7. Nếu consumer sắp deploy, cần provider version đã pass và release gate phù hợp; pending build status không đủ.

Không xóa feature pact chỉ vì nó đang đỏ. WIP có giá trị chính bởi **phản hồi thất bại sớm** trước khi kỳ vọng mới vào production.

## 19. Tình huống có nhiều consumer và nhiều nhánh

Một provider `inventory-service` phục vụ ba consumer:

- `order-service`: cần số lượng tồn kho và `reservable`.
- `mobile-api`: cần nhãn hiển thị và trạng thái hiển thị.
- `shipping-service`: cần thông tin kho giao hàng.

Broker có các pact:

| Consumer | Branch | Pact content | Trạng thái chọn minh họa |
|---|---|---|---|
| order-service | main | quantity | Explicit main |
| order-service | feature/reservation | quantity + reservable | WIP candidate |
| mobile-api | main | displayLabel | Explicit main |
| mobile-api | feature/new-badge | displayLabel + badge | WIP candidate |
| shipping-service | main | warehouseCode | Explicit main |
| shipping-service | legacy-experiment | schema cũ | Có thể ngoài cutoff |

Khi bật WIP, provider CI có thể nhận thêm hơn một pact mới từ nhiều consumer. Điều đó hữu ích cho hợp tác sớm, nhưng cũng ảnh hưởng:

- Số interaction chạy và thời gian CI.
- Số provider states cần chuẩn bị.
- Khả năng tranh chấp test database khi các interaction chạy song song.
- Phân tích log: lỗi nào thuộc baseline quan trọng, lỗi nào là WIP feedback?

Một báo cáo nên thể hiện nguồn lựa chọn (explicit/WIP), consumer branch/version, provider branch/version và kết quả verification. Đừng chỉ báo “provider tests passed” mà không biết pact nào đã chạy.

## 20. Quy trình nhận diện pact nào được chọn thực tế

Trước khi tin kết quả WIP, người vận hành nên có khả năng trả lời:

1. Provider build đang chạy từ **commit và branch** nào?
2. Những **consumer selectors** nào được cấu hình?
3. `includeWipPactsSince` đang là ngày nào?
4. Pending/WIP có được tool/version hỗ trợ và thực sự bật không?
5. Có bao nhiêu pact được chọn **tường minh**?
6. Có bao nhiêu pact được Broker **bổ sung như WIP**?
7. Pact mới nhất của những nhánh cần quan tâm có nằm trong tập đó không?
8. Có pact nào bị **bỏ sót** do cutoff quá mới, thiếu branch metadata, hoặc lịch sử publish không?
9. Có pact nào fail và được xem là pending nên CI job vẫn xanh không?
10. Kết quả đã được **publish vào Broker** theo đúng provider version chưa?

Từ log/tooling có thể trình bày một báo cáo khái niệm:

~~~text
Provider build:
  inventory-service P501, branch main

Selection:
  explicit: order-service C-main
  explicit: mobile-api M-main
  WIP: order-service C-feature
  WIP: mobile-api M-feature

Verification:
  C-main      PASS
  M-main      PASS
  C-feature   FAIL (pending)
  M-feature   PASS
~~~

Đây là **báo cáo minh họa**, không phải format output cam kết của Pact JVM. Nếu không nhìn thấy nguồn lựa chọn, vẫn có thể tra cứu metadata ở Broker và cấu hình CI để xác định phạm vi.

## 21. Khi nào WIP không được chọn như mong đợi?

| Hiện tượng | Nguyên nhân có thể | Điều cần kiểm tra |
|---|---|---|
| Không có WIP nào | Chưa bật WIP, thiếu cấu hình pending, phiên bản không hỗ trợ, hoặc thực sự không có ứng viên | Kiểm tra config, Broker và tập pact thực |
| Pact feature mới không xuất hiện | Ngày cutoff quá mới hoặc không đủ điều kiện WIP | Timeline publish/content và điều kiện Broker |
| Pact đã được selected tường minh không hiện với nhãn WIP | Nó đã là explicit selection | Kiểm tra nguồn chọn; đây có thể là hành vi đúng |
| Pact của branch khác không được chọn | Không có ứng viên theo luật WIP; selectors không bao gồm branch đó | Đừng mặc định WIP tương đương “all branches” |
| WIP kéo quá nhiều pact | Cutoff quá xa, nhiều nhánh đang phát triển hoặc workflow chưa có cleanup phù hợp | Đo danh sách và thảo luận scope |
| Provider CI đỏ vì pact feature | Pending semantics chưa bật/không đúng version hoặc pact không pending | Xem tính chất từng verification failure |
| CI xanh nhưng can-i-deploy vẫn chặn | WIP/pending mismatch chưa tương thích; thiếu verification khác | Kiểm tra compatibility matrix thực |
| Pact mới bị lỗi state | Provider chưa có `@State` handler hoặc fixture sai | So tên state, params và data setup |
| Một consumer deployed không được chọn | Không dùng deployed/released selector hoặc metadata triển khai sai | Sửa baseline selection độc lập với WIP |
| Kết quả gắn nhầm provider branch | CI publish branch không trùng code checkout | Kiểm tra provider version/branch |
| Pact xuất hiện dù cũ hơn ngày cutoff | Pact thuộc explicit selector, hoặc nội dung mới có mốc liên quan | Phân biệt hai nguồn selection |
| WIP không tái hiện khi chạy local | Local dùng cấu hình/credentials/branch khác CI | So sánh metadata và source pacts |

## 22. Những cách dùng WIP sai mục đích

### Sai lầm A — bật WIP thay cho kiểm thử consumer production

~~~text
Provider release CI:
  only WIP pacts
  no deployed/released selector
~~~

Pipeline có thể bỏ sót consumer đang dùng phiên bản cũ. **WIP để mở rộng feedback, không phải để thu hẹp safety baseline.**

### Sai lầm B — cho rằng pending FAIL tương đương PASS

~~~text
WIP feature pact: verification FAIL
CI job: xanh do pending policy
Kết luận sai: provider đã hỗ trợ feature
~~~

Kết luận đúng: provider **chưa tương thích với pact đó** theo kết quả verification, dù CI có thể không bị chặn ở nhánh provider đang ổn định. Consumer feature phải đợi bằng chứng tương thích thích hợp trước khi triển khai.

### Sai lầm C — đặt cutoff là hôm nay ở mọi lần chạy

Những thay đổi hợp đồng đã publish trong vài ngày qua có thể bị bỏ sót. Dùng một cutoff có chủ đích và đánh giá phạm vi.

### Sai lầm D — chỉnh version/branch metadata để WIP “tự tìm thấy”

Gắn `consumer branch=main` cho một pact ở `feature/reservation` có thể làm selector main chọn nó và tạo ảo tưởng rằng workflow đã đúng. Điều này phá hỏng truy vết nguồn code. Hãy sửa selectors hoặc publish metadata đúng.

### Sai lầm E — dùng WIP thay cho provider state isolation

Nếu pact mới đã được chọn, verifier vẫn phải chuẩn bị dữ liệu bằng `@State` và test database phù hợp. Bật WIP không tự seed database hoặc sửa transaction.

## 23. Dùng WIP trong CI/CD nhiều nhánh

Một mẫu tổ chức có ba nhóm pipeline:

| Pipeline | Mục đích chính | Chiến lược hợp đồng |
|---|---|---|
| **Consumer PR CI** | Phát hiện client sai request/response | Chạy consumer Pact tests, publish pact với source version/branch theo chính sách |
| **Provider main CI** | Bảo vệ service ổn định và nhận feedback sớm | Select baseline main/deployed; bổ sung WIP với cutoff; xử lý pending đúng |
| **Release CI** | Quyết định version sắp deploy có tương thích môi trường đích | `can-i-deploy` trên versions/environments thực, không suy từ WIP job xanh |

Sơ đồ:

~~~mermaid
flowchart TD
    C["Consumer PR / branch CI"] --> P["Publish Pact với version + branch"]
    P --> B["Pact Broker"]
    M["Provider main CI"] --> Q["Explicit selectors + WIP since cutoff"]
    Q --> B
    B --> V["Provider verification: Spring Boot + Pact JVM"]
    V --> O{"Verification result"}
    O -->|PASS| R["Publish PASS theo provider version/branch"]
    O -->|FAIL, pending| S["Publish FAIL; feedback sớm theo policy"]
    O -->|FAIL, non-pending| T["Chặn provider build"]
    R --> B
    S --> B
    T --> B
    D["Release CI"] --> G["can-i-deploy cho environment đích"]
    G --> B
    G --> H{"Đủ bằng chứng?"}
    H -->|Có| I["Deploy, sau đó record deployment"]
    H -->|Không| J["Dừng rollout và xử lý khoảng trống"]
~~~

Đây là luồng **logic**. Những kết quả cụ thể được publish và cách tool phản ánh pending failures phụ thuộc phiên bản/config. Về nguyên tắc, phải giữ được **mismatch result** trong Broker để release gate không hiểu sai.

### Không publish verification từ working tree chưa commit

Nếu developer chạy provider verification trên code local chưa commit rồi publish result dưới provider version của CI, Broker có bằng chứng gắn sai artifact. WIP không sửa được lỗi này. Trong local development, chỉ publish khi có cơ chế định danh build rõ, còn không hãy để kết quả ở phạm vi local.

## 24. Liên hệ Pact Broker nguồn mở và PactFlow

WIP/pending là những khái niệm gắn với workflow **Pact Broker consumer-driven**, giúp phối hợp nhiều team. PactFlow có workflow gắn với hệ sinh thái Pact nhưng là nền tảng thương mại có thêm các khả năng khác; không nên mặc định mọi gói hoặc mode đều dùng chính xác các tuỳ chọn CLI/JVM của Broker OSS.

Khi dùng WIP:

- Xác định nền tảng/phiên bản hỗ trợ selection và pending như mong muốn.
- Xác nhận người dùng/token CI được phép đọc pact và publish results.
- Giữ tên consumer/provider và version/branch chính xác.
- Quan sát metadata selection thực tế.
- Phân biệt Pact consumer-driven verification với **bi-directional contract testing**, nơi workflow kết hợp consumer expectations với provider contract/evidence theo cách khác.

`includeWipPactsSince` trong bài là phạm vi của **WIP selection** cho Pact provider verification; đừng nhầm nó với cutoff của lịch sử OpenAPI hoặc một hệ thống stub khác.

## 25. Liên hệ Spring Cloud Contract

Spring Cloud Contract (SCC) có cách định nghĩa hợp đồng, sinh provider tests và consumer stubs riêng. WIP pacts được mô tả ở đây là khả năng **selection của Pact Broker** dành cho hợp đồng Pact, không tự động áp dụng với mọi SCC contract DSL.

Nếu tổ chức cùng dùng SCC và Pact:

1. Xác định workflow nào là nguồn hợp đồng có thẩm quyền ở từng ranh giới.
2. Không gộp một file SCC DSL vào tập WIP Pact chỉ vì nó cũng là “contract”.
3. Nếu có tích hợp qua PactFlow hoặc công cụ khác, xác nhận định dạng và evidence thật sự được hỗ trợ.
4. Vẫn kiểm tra consumer client thật, provider implementation thật và các nhánh lỗi nghiệp vụ thích hợp.
5. Không xem “WIP enabled” như bằng chứng Spring Cloud Contract stubs đã được cập nhật.

Mục tiêu là tránh để hai hệ thống hợp đồng cùng tồn tại nhưng các release gates lại trả lời những câu hỏi khác nhau mà đội ngũ không nhận ra.

## 26. Thực hành: thiết kế scope WIP cho một provider

**Bối cảnh:** ngày 12/12/2026, `inventory-service` đang chạy provider version P501 trên `main`. Broker có những phiên bản hợp đồng:

| Pact | Consumer branch | Mốc thay đổi pact | Mô tả |
|---|---|---|---|
| C100 | `main` | 2026-08-15 | `GET inventory` có `quantity` |
| C110 | `feature/reservation` | 2026-11-20 | Thêm `reservable` |
| M200 | `main` | 2026-09-03 | `GET inventory` có `displayLabel` |
| M210 | `feature/badges` | 2026-12-01 | Thêm `badge` |
| S300 | `legacy-pilot` | 2026-05-10 | Hợp đồng thử nghiệm cũ |

### Phần A — phân tích selection

1. Chọn explicit selectors để bảo vệ `main` và các consumer versions đang deployed/released.
2. Đặt `includeWipPactsSince=2026-10-01`. Những pact nào **có thể** là WIP candidates? Những điều kiện khác nào cần Broker xác nhận?
3. Giải thích vì sao C100 và M200 **không biến mất** chỉ vì trước cutoff.
4. Nếu `legacy-pilot` thay đổi nội dung Pact vào 05/12/2026, điều gì cần điều tra trước khi kết luận nó bị loại?
5. Tại sao không đặt cutoff cố định là ngày chạy CI?

### Phần B — provider verification

1. Viết một provider-state handler chuẩn bị SKU-42 và số lượng 5.
2. Dùng JUnit 5 `@TestTemplate`, Pact JVM `PactVerificationInvocationContextProvider` và `context.verifyInteraction()`.
3. Giả sử C110 yêu cầu `reservable=true` nhưng provider P501 chưa trả trường này. Ghi nhận mismatch nào cần quan sát?
4. Nếu C110 pending và CI xanh, có thể deploy consumer C110 không? Giải thích bằng **verification result**, không dựa chỉ vào build status.
5. Nếu P502 sửa được `reservable`, những metadata version/branch cần publish để Broker thấy kết quả?

### Phần C — CI/CD

1. Thiết kế log phân biệt explicit và WIP pact selection.
2. Đề xuất cách kiểm tra rằng provider CI không chạy **0 interactions** một cách âm thầm.
3. Mô tả `can-i-deploy` trước deployment và `record-deployment` sau deployment thành công.
4. Khi WIP kéo thêm nhiều pact trên nhánh bỏ dở, đề xuất cách giảm nhiễu mà không làm mất baseline production safety.
5. Nếu consumer branch chưa được publish với metadata đúng, cách khắc phục ở **nguồn publish** là gì?

### Gợi ý lời giải phân loại

~~~text
Explicit:
  C100, M200 (nếu selectors mainBranch chọn các version đó)

Potential WIP additions:
  C110, M210 (mới hơn cutoff, nếu Broker xác định chúng là WIP)

Potentially excluded by cutoff:
  S300, nếu không có thay đổi nội dung pact phù hợp từ cutoff

Provider:
  P501, branch main

Lưu ý:
  Quyết định cuối do Broker tính theo selection/history,
  không chỉ do bảng ngày minh họa.
~~~

## 27. Checklist trước khi bật `includeWipPactsSince` trong CI

- [ ] Có Pact Broker/Pact JVM version hỗ trợ workflow WIP/pending mong muốn.
- [ ] Consumer đã publish pact với **consumer version bất biến** và **consumer branch chính xác**.
- [ ] Provider CI biết đúng **provider version/branch** của bản dựng đang chạy.
- [ ] Explicit selectors bảo vệ các consumer chính và những phiên bản đang deployed/released.
- [ ] Đã bật WIP/pending theo cấu hình thực của tool/version.
- [ ] `includeWipPactsSince` là ngày ISO hợp lệ và **mốc có chủ đích**.
- [ ] Hiểu cutoff chỉ giới hạn WIP additions, không xóa explicit selections.
- [ ] Không lấy ngày commit/branch làm ngày pact trong Broker nếu chưa chứng minh.
- [ ] Có cách quan sát pact nào được thêm như WIP và lý do lựa chọn.
- [ ] Không mặc định mỗi pact chưa PASS đều được chọn WIP mãi mãi.
- [ ] Provider test thực sự chạy Spring implementation và chuẩn bị `@State` fixtures cần thiết.
- [ ] Mismatch của pact WIP được phân biệt với trạng thái CI build có thể chịu tác động pending.
- [ ] Không suy pending FAIL hoặc job xanh thành tương thích.
- [ ] Provider verification results được publish đúng provider version.
- [ ] `can-i-deploy` được dùng với environment/version thực trước rollout.
- [ ] Sau rollout thành công có ghi nhận deployment để Broker hiểu hệ thống đang chạy.
- [ ] Không dùng WIP thay thế bảo vệ các consumer production hoặc các kiểm thử nghiệp vụ/bảo mật.

## 28. Tổng kết

**Work In Progress pacts** giúp Pact Broker đưa những hợp đồng consumer đang phát triển vào tầm nhìn của provider **ngoài tập chọn tường minh**, nhờ đó các nhóm nhận phản hồi sớm về thay đổi API trước khi phụ thuộc lẫn nhau trong quá trình phát hành.

**`includeWipPactsSince`** là mốc ngày giới hạn **tập ứng viên WIP được xét thêm**, giúp tránh kéo toàn bộ lịch sử pact cũ vào provider CI. Nó **không** thay thế explicit selectors, không tự xác định version đang deployed và không tạo verification PASS.

Để sử dụng an toàn trong Java/Spring, hãy kết hợp **consumer versions/branches đúng, selectors bảo vệ main/deployed consumers, WIP với cutoff hợp lý, pending semantics được hiểu đúng, provider verification chạy thật và kết quả publish theo provider version**. Phân biệt rõ **pact được chọn**, **pact có tương thích hay không**, và **CI có bị chặn hay không**. Chỉ khi giữ được ba ranh giới đó, WIP mới giúp phối hợp contract testing hiệu quả mà không làm mờ bằng chứng cần thiết cho quyết định triển khai.
