# Ngừng hỗ trợ hợp đồng sau khi xác minh consumer cũ đã ngừng sử dụng

## 1. Vì sao phải xác minh trước khi retire?

Giả sử `inventory-service` cung cấp endpoint `GET /v1/inventory/{sku}` với response:

~~~json
{
  "sku": "SKU-42",
  "quantity": 5,
  "available": true
}
~~~

Provider muốn bỏ trường `available` và chuyển sang `reservable`. Consumer `order-service` đã được cập nhật để dùng trường mới. Nhưng `mobile-api`, một batch job chạy hàng tuần hoặc một partner integration có thể vẫn đọc `available`.

Nếu provider gỡ field ngay sau khi một consumer mới chạy thành công, các client cũ có thể gặp lỗi runtime. **Một consumer đã migrate không chứng minh mọi consumer đã ngừng sử dụng hợp đồng cũ.**

Pact Broker giúp truy vết consumer/provider versions, verification và deployment records. Trước khi retire behavior, nhóm cần kết hợp dữ liệu này với inventory hệ thống và bằng chứng runtime để xác nhận không còn consumer đang hoạt động phụ thuộc vào behavior cũ.

Quy trình an toàn gồm:

1. Xác định chính xác endpoint, field hoặc behavior cần retire.
2. Liệt kê mọi consumer, owner và environment có thể sử dụng nó.
3. Migrate consumer, triển khai phiên bản mới và xác nhận phiên bản cũ đã dừng.
4. Kiểm tra traffic thực tế, batch schedules, retry queues và client bên ngoài.
5. Xác minh provider candidate tương thích với tất cả consumer versions cần giữ.
6. Chỉ sau đó mới gỡ behavior cũ, theo dõi và duy trì phương án rollback.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, các bước này kết nối Pact JVM, Pact Broker, Spring Cloud Contract và CI/CD để phát hiện thay đổi phá vỡ tích hợp giữa các service Java/Spring phát hành độc lập.

## 2. Phân biệt migrate consumer, retire behavior và xóa lịch sử

Ba hoạt động thường bị nhầm:

| Hoạt động | Điều thực sự thay đổi | Ví dụ |
|---|---|---|
| **Migrate consumer** | Client được sửa để dùng API/behavior mới | `order-service` không còn đọc `available` |
| **Retire behavior** | Provider ngừng cam kết cung cấp behavior cũ | Gỡ `available` khỏi response |
| **Xóa/archival lịch sử** | Dữ liệu Pact/version/verification được xử lý theo retention policy | Lưu hồ sơ audit rồi dọn dữ liệu hết hạn |

Consumer đã migrate trong source code chưa chắc đã deploy. Consumer version mới đã deploy chưa chắc mọi instance cũ đã drain. Provider đã gỡ behavior cũng không có nghĩa phải xóa Pact cũ khỏi Broker.

Giữ lịch sử hợp đồng và verification có ích để:

- Điều tra sự cố từ version từng chạy.
- Giải thích vì sao release gate từng pass hoặc fail.
- Truy vết quan hệ consumer/provider versions.
- Hỗ trợ rollback hoặc khôi phục môi trường cũ.
- Đáp ứng chính sách audit và retention.

**Retire behavior là thay đổi API; dọn dữ liệu lịch sử là quyết định quản trị dữ liệu riêng.**

## 3. Bằng chứng nào cho thấy consumer cũ đã ngừng sử dụng?

Không có một dấu hiệu đơn lẻ nào luôn đủ. Cần kết hợp source/version control, Pact Broker, hệ thống deployment và runtime telemetry.

| Nguồn bằng chứng | Có thể xác nhận điều gì? | Giới hạn |
|---|---|---|
| Consumer Pact mới | Code hiện tại không còn mô tả interaction cũ trong pact mới | Không chứng minh version mới đã deploy |
| Git merge/release | Thay đổi migration đã vào nhánh/phát hành chính | Không chứng minh instance cũ đã dừng |
| Broker deployment records | Version consumer nào được ghi nhận đang deployed trong environment | Chỉ đáng tin nếu pipeline ghi nhận đầy đủ |
| Broker release records/selectors | Version nào được đánh dấu released theo workflow đang dùng | Không tự chứng minh runtime traffic đã dừng |
| API gateway/access logs | Có hay không request tới endpoint cũ và caller nào gửi | Cần nhận diện caller; traffic thấp chưa chắc đã retire |
| Consumer/service inventory | Các ứng dụng, batch, partner hoặc client nào phụ thuộc API | Có thể thiếu client bên ngoài |
| Owner confirmation | Nhóm sở hữu xác nhận đã migrate/decommission | Cần đối chiếu deployment và telemetry |
| Thời gian hỗ trợ | Hết khoảng thời gian client cũ được phép tồn tại | Phải phù hợp vòng đời thực tế |

**Pact Broker không tự quan sát toàn bộ traffic production.** Nếu client không publish Pact, không record deployment hoặc nằm ngoài tổ chức như mobile app/partner, Broker có thể không biết client đó tồn tại.

Vì vậy, kết luận “không còn consumer” phải dựa trên inventory đã xác định và dữ liệu vận hành tương ứng. Không suy ra từ việc selector không trả về pact nào.

## 4. Ví dụ: ngừng hỗ trợ một field response

Provider hiện trả:

~~~json
{
  "sku": "SKU-42",
  "quantity": 5,
  "available": true
}
~~~

Behavior mới:

~~~json
{
  "sku": "SKU-42",
  "quantity": 5,
  "reservable": true
}
~~~

Consumer inventory:

| Consumer | Behavior đang dùng | Trạng thái migration |
|---|---|---|
| `order-service` | Đọc `available` | Code đã đổi, cần xác nhận deployment |
| `mobile-api` | Đọc `available` | Đang rollout bản mới |
| `warehouse-batch` | Đọc `available` | Chưa rõ owner và chu kỳ chạy |
| `partner-portal` | Gọi API cũ | Client bên ngoài, có lịch hỗ trợ riêng |

Chỉ khi `order-service` deploy xong vẫn chưa đủ để provider bỏ `available`. Phải xử lý mobile, batch và partner portal; đồng thời xác minh mọi environment liên quan.

Một thay đổi có vẻ nhỏ vẫn có thể phá consumer: xóa field optional có thể làm strict deserializer lỗi; đổi kiểu số, enum, nullability, status code hoặc header cũng có thể làm client hoạt động sai. **Mọi behavior consumer đã phụ thuộc đều cần được xem xét.**

## 5. Bước 1 — xác định chính xác phạm vi retire

Ghi rõ:

- Endpoint/path và HTTP method nào?
- Request parameters và headers nào?
- Response status, headers và fields nào?
- Có authentication scopes hoặc error behavior nào?
- Provider versions nào đang cung cấp behavior?
- Thay đổi sẽ bỏ một field, một response variant hay toàn bộ endpoint?

Ví dụ:

~~~text
Provider: inventory-service
Behavior cũ:
  GET /v1/inventory/{sku}
  response field: available (boolean)

Behavior mới:
  GET /v2/inventory/{sku}
  response field: reservable (boolean)

Retirement target:
  Ngừng hỗ trợ field available trên v1,
  sau đó mới ngừng endpoint v1 theo lịch riêng.
~~~

Phạm vi cụ thể tránh kết luận mơ hồ như “API cũ không còn dùng”. Endpoint vẫn có thể cần cho consumer A trong khi chỉ một field được thay thế cho consumer B.

### Tách retire field khỏi retire endpoint

Nếu có thể, chia thành các mốc:

1. Ngừng tạo consumer code mới phụ thuộc behavior cũ.
2. Công bố behavior mới và duy trì khả năng tương thích trong thời gian chuyển đổi.
3. Migrate consumer hiện có.
4. Xác minh không còn consumer cần field/endpoint cũ.
5. Loại bỏ behavior cũ trong provider.
6. Ngừng endpoint cũ sau khi mọi consumer đã chuyển.

Không cần gỡ toàn bộ API version chỉ vì một field không còn cần thiết.

## 6. Bước 2 — lập inventory consumer và environment

Danh sách consumer cần bao gồm:

- Microservices nội bộ.
- Web, mobile và desktop applications.
- Batch, scheduled jobs, workers và data pipelines.
- Consumer theo tenant/region riêng.
- Partner, vendor và client bên ngoài.
- Admin tools, scripts vận hành và integration không thuộc repository ứng dụng.

Với mỗi consumer, ghi:

| Trường | Câu hỏi |
|---|---|
| Consumer name | Ai gọi provider? |
| Owner | Nhóm nào chịu trách nhiệm? |
| Version đang dùng | Build/version nào đang chạy? |
| Environment/region | Đang chạy ở đâu? |
| Contract dependency | Phụ thuộc endpoint/field/behavior nào? |
| Migration target | Version nào đã bỏ dependency cũ? |
| Deployment state | Bản mới đã rollout, bản cũ đã drain chưa? |
| Runtime evidence | Lần cuối thấy request cũ là khi nào? |
| Rollback window | Có thể quay lại version cũ trong bao lâu? |
| External deadline | Có thời hạn hỗ trợ hoặc xác nhận của partner không? |

Không dùng tên Git branch làm bằng chứng consumer đang chạy. Branch đã merge hoặc bị xóa không chứng minh version tương ứng đã rời production.

## 7. Bước 3 — xác định consumer versions còn deployed trong Broker

Pact Broker lưu thông tin version và deployment khi pipeline công bố đúng cách. Trước khi retire behavior, xác định consumer versions còn được ghi nhận deployed trong từng environment liên quan.

Ví dụ:

~~~text
Environment: production
  order-service: C119
  mobile-api: M44
  warehouse-batch: B18

Environment: staging
  order-service: C120
  mobile-api: M45
  warehouse-batch: B19
~~~

Nếu provider muốn bỏ field `available`, hãy kiểm tra pact của C119, M44 và B18 còn phụ thuộc field này hay không. C120/M45/B19 có thể đã migrate nhưng chúng không thay thế những version cũ vẫn deployed trong production.

Selectors như `deployedOrReleased` hữu ích trong provider verification để chọn consumer versions có ý nghĩa với release workflow. Tuy nhiên, selector chỉ chọn dữ liệu; nó không tự bảo đảm deployment records đầy đủ hoặc chính xác.

### Đừng chỉ nhìn pact mới nhất trên main

~~~text
order-service:
  C119, branch main, deployed production
  C120, branch main, mới publish, chưa deployed
~~~

Nếu chỉ xem pact mới nhất trên main, nhóm có thể thấy C120 đã bỏ `available` rồi kết luận behavior cũ không còn cần. Production vẫn chạy C119 và có thể tiếp tục gọi field cũ.

**Consumer đang deployed quan trọng hơn consumer mới nhất vừa publish** khi đánh giá việc retire provider behavior.

## 8. Bước 4 — bảo đảm deployment records phản ánh thực tế

Deployment records hữu ích khi được cập nhật đúng lúc:

- Sau rollout consumer version mới thành công, pipeline ghi nhận version mới deployed.
- Khi version cũ đã drain/undeployed hoàn toàn, pipeline ghi nhận undeployment theo workflow Broker.
- Nếu rollback về version cũ, trạng thái environment phải được cập nhật lại đúng thực tế.

Ví dụ ghi nhận consumer version mới:

~~~bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version "$CONSUMER_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Khi version cũ thực sự không còn deployed, có thể dùng lệnh ghi nhận undeployment mà Pact Broker CLI hỗ trợ:

~~~bash
pact-broker record-undeployment \
  --pacticipant order-service \
  --version "$OLD_CONSUMER_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Đây là ví dụ cấu trúc, chưa chạy; cần xác nhận cú pháp, quyền và hỗ trợ của phiên bản CLI/Broker thực tế.

**Không record-undeployment chỉ vì version mới đã build hoặc pass test.** Chỉ ghi nhận sau khi version cũ thực sự không còn chạy hoặc được phục vụ trong environment theo định nghĩa deployment của tổ chức.

### Rollout song song cần được xử lý cẩn thận

Trong blue/green, canary hoặc rolling deployment, version cũ và mới có thể cùng tồn tại. Nếu instance cũ vẫn nhận request, consumer cũ vẫn còn hoạt động. Chờ rollout hoàn tất, connection draining và job cũ dừng trước khi đánh dấu version cũ đã undeploy.

## 9. Bước 5 — đọc các Pact cũ và xác định dependency

Với từng consumer version còn hoạt động:

1. Lấy đúng pact artifact/version tương ứng.
2. Xác định interaction nào phụ thuộc behavior sắp retire.
3. Kiểm tra consumer version mới đã loại dependency cũ chưa.
4. Xác minh provider version mới vẫn đáp ứng mọi consumer versions cần giữ.
5. Nếu consumer vẫn cần behavior cũ, tiếp tục hỗ trợ hoặc phối hợp migration.

Ví dụ:

| Consumer pact | Yêu cầu `available`? | Version deployed? | Có thể retire field? |
|---|---|---|---|
| order-service C119 | Có | Production | Chưa |
| order-service C120 | Không | Staging | Chưa đủ; cần xác minh production |
| mobile-api M44 | Có | Production | Chưa |
| mobile-api M45 | Không | Chưa deployed | Chưa đủ |
| warehouse-batch B18 | Có | Production | Chưa |

Trong ví dụ, có ít nhất ba version production vẫn phụ thuộc field cũ. Bỏ field lúc này sẽ phá compatibility.

### Pact không phải inventory đầy đủ của mọi client

Nếu partner portal không publish Pact hoặc batch job không có deployment record, Broker có thể không liệt kê chúng. Cần đối chiếu API gateway/access logs, service catalog, owner confirmation và tài liệu tích hợp. **Không thấy pact không đồng nghĩa không có caller.**

## 10. Bước 6 — verify provider với consumer contracts cần giữ

Sau migration, provider cần chạy verification với các consumer contracts còn phải hỗ trợ.

Ví dụ Pact JVM/JUnit 5 với Spring Boot:

~~~java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 exists with five units")
    void availableSku() {
        fixture.replaceSku("SKU-42", 5);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Đây là khung minh họa, cần imports, dependencies, Broker URL/auth, selectors và fixture do dự án cung cấp. Provider phải chạy trên implementation Spring thật và test database cô lập.

Kết quả verification phải publish gắn đúng provider version. PASS trên P50 không chứng minh P49 tương thích; PASS với consumer C120 không chứng minh consumer C119 đã được hỗ trợ.

Provider CI thường kết hợp:

- Main branch contracts để theo dõi phát triển ổn định.
- Deployed/released consumer versions để bảo vệ những client đang sử dụng.
- Matching branch hoặc WIP contracts để nhận phản hồi sớm cho thay đổi đang phát triển.

Khi retire behavior, trọng tâm là **consumer versions còn được triển khai hoặc phát hành và các client thực sự cần giữ**, không chỉ pact mới nhất.

## 11. Bước 7 — can-i-deploy provider candidate trước removal

Giả sử provider tạo version P50 đã loại `available`. Trước khi đưa P50 vào production, hỏi Broker liệu P50 có tương thích với các consumer versions được ghi nhận đang hoạt động ở production:

~~~bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version "$PROVIDER_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Đây là **provider deployment gate**:

- Pacticipant là provider `inventory-service`.
- Version là P50, đúng bản dựng sẽ triển khai.
- Environment là production.
- Broker xét consumer versions có liên quan đang được ghi nhận trong environment và verification evidence tương ứng.

Nếu C119 hoặc M44 vẫn deployed production và còn yêu cầu `available`, P50 không nên được coi là tương thích. Gate cần chặn rollout theo policy.

Khi gate FAIL hoặc thiếu dữ liệu:

1. Xác định consumer version nào còn phụ thuộc behavior cũ.
2. Kiểm tra deployment records và pact tương ứng.
3. Migrate consumer hoặc tiếp tục hỗ trợ behavior cũ.
4. Chạy provider verification lại trên P50 khi đã thay đổi.
5. Hỏi gate lại sau khi có bằng chứng mới.

**Không bỏ qua FAIL bằng cách xóa pact hoặc đánh dấu consumer undeployed giả.** Điều đó che rủi ro chứ không làm client ngừng gọi API.

## 12. Bước 8 — triển khai provider và ghi nhận deployment

Khi P50 đã vượt qua gate:

1. Triển khai đúng artifact P50.
2. Hoàn tất rollout, health checks và draining.
3. Xác nhận endpoint/field cũ đã ngừng được phục vụ theo kế hoạch.
4. Sau rollout thành công, ghi nhận provider deployment:

~~~bash
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version "$PROVIDER_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Lệnh chỉ minh họa; cấu hình phải phù hợp CLI/Broker version. Gate PASS là quyết định cho phép triển khai, không phải deployment record. Chỉ ghi nhận P50 sau khi nó thực sự được rollout thành công.

Nếu provider mới triển khai một phần rồi rollback, không để Broker tin rằng P50 vẫn là version đang chạy nếu thực tế đã quay lại P49. Deployment metadata phải phản ánh trạng thái thực tế.

## 13. Bằng chứng runtime ngoài Pact Broker

Broker có thể cho biết những versions đã được publish và record, nhưng hệ thống runtime giúp xác nhận request thật đã dừng.

### API gateway và access logs

Theo dõi:

- Request tới path cũ.
- Caller identity/service account/client ID.
- User-agent hoặc client version khi xác định được.
- Region, tenant, environment và thời điểm.
- Response status và số lượng request theo thời gian.

Không chỉ đếm tổng request. Nếu batch job chạy mỗi tuần, việc không thấy request trong hai ngày không chứng minh job đã nghỉ. Quan sát qua **ít nhất một chu kỳ chạy đầy đủ** và khoảng dự phòng phù hợp.

### Metrics theo consumer

Ví dụ metric khái niệm:

~~~text
http.server.requests{
  service="inventory-service",
  route="/v1/inventory/{sku}",
  caller="warehouse-batch",
  client_version="B18"
}
~~~

Tránh đưa dữ liệu nhạy cảm hoặc cardinality quá cao vào labels. Mục tiêu là xác định caller và version nào còn sử dụng behavior cũ.

### Mobile và external clients

Ứng dụng mobile có thể tồn tại lâu trên thiết bị người dùng và không cập nhật ngay. Partner API có thể có SLA/thời hạn hỗ trợ riêng. Cần:

- Xác định phiên bản client tối thiểu được hỗ trợ.
- Xem telemetry theo client version và active devices.
- Công bố thời hạn deprecation/removal.
- Thông báo và lấy xác nhận từ partner theo thỏa thuận.
- Có biện pháp upgrade/migrate khi client cũ hết thời hạn.

Không áp dụng quy tắc “đã undeploy service” cho mobile client nếu ứng dụng vẫn được cài và có thể gọi API.

## 14. Đặt thời gian quan sát và tiêu chí hoàn tất

Không có số ngày cố định phù hợp mọi consumer. Chọn thời gian dựa trên vòng đời thật:

| Loại consumer | Yếu tố quyết định thời gian quan sát |
|---|---|
| Microservice liên tục | Rollout, connection draining, autoscaling và rollback window |
| Batch hàng ngày/tuần/tháng | Phải bao phủ chu kỳ chạy tương ứng |
| Scheduled job hiếm | Lịch chạy, retry và các lần chạy bù |
| Mobile client | Active device window, chính sách update và thời hạn hỗ trợ |
| Partner/external API | Hợp đồng dịch vụ, lịch thông báo và xác nhận đối tác |
| Data pipeline/replay | Backfill, replay queue và dữ liệu lưu trữ có thể xử lý lại |

Tiêu chí hoàn tất có thể gồm:

1. Mọi consumer đã biết có owner và trạng thái migration rõ.
2. Tất cả consumer versions phụ thuộc behavior cũ đã migrate hoặc được xác nhận decommission.
3. Các versions cũ không còn deployed trong environments cần bảo vệ.
4. Runtime telemetry không còn request thuộc phạm vi retire qua thời gian quan sát đã định.
5. Batch/scheduled jobs đã chạy qua đủ chu kỳ; queues/retries không còn request cũ chờ xử lý.
6. Partner/mobile clients đã đạt điều kiện hỗ trợ hoặc có biện pháp kết thúc hỗ trợ.
7. Provider candidate bỏ behavior cũ pass verification/gate với consumer versions cần giữ.
8. Owner provider, consumer và vận hành chấp thuận mốc removal.

Không đặt tiêu chí chỉ là “không thấy request trong 24 giờ” nếu hệ thống có job hàng tuần hoặc client không hoạt động liên tục.

## 15. Decommission consumer cũ và cập nhật Broker records

Khi một consumer cũ thực sự dừng:

1. Xác nhận migration/decommission hoàn tất.
2. Kiểm tra không còn instance, job, worker hoặc client cũ hoạt động.
3. Ghi nhận undeployment cho version cũ trong từng environment liên quan bằng workflow Broker/CLI được hỗ trợ.
4. Giữ deployment records của version mới.
5. Kiểm tra lại tập consumer versions mà provider release gate sẽ đối chiếu.

Ví dụ:

~~~text
Trước migration:
  production:
    order-service C119
    mobile-api M44

Sau migration và rollout:
  production:
    order-service C120
    mobile-api M45

Sau khi C119 và M44 đã drain:
  record undeployment C119
  record undeployment M44
~~~

Chỉ cập nhật records sau khi hệ thống thực sự đã chuyển. Nếu C119 vẫn tồn tại ở một region hoặc worker queue, chưa thể kết luận nó đã ngừng sử dụng.

### Không xóa Pact cũ để làm sạch selector

Pact cũ có thể cần cho audit, reproduction và lịch sử tương thích. Ghi nhận version cũ không còn deployed khác hoàn toàn với xóa version/pact khỏi Broker. Dùng deployment metadata để phản ánh trạng thái; áp dụng retention/archive riêng nếu có chính sách.

## 16. Nếu phát hiện traffic cũ sau khi retire?

Giả sử P50 đã triển khai và team thấy request tới behavior cũ từ `warehouse-batch`:

1. Xác định caller, version, region và tần suất.
2. Kiểm tra đó là traffic thực, retry cũ, replay hoặc health probe.
3. Đánh giá tác động và quyết định rollback, khôi phục compatibility tạm thời hoặc sửa consumer.
4. Không giả mạo deployment records để làm gate tiếp theo pass.
5. Cập nhật migration inventory và thông báo owner.
6. Sau khi consumer migrate/decommission thật, chạy lại quy trình retire.

Nếu có thể giữ behavior cũ trong thời gian ngắn mà không tạo rủi ro, provider có thể triển khai compatibility shim hoặc route cũ sang implementation mới. Nếu behavior đã bị xóa và traffic gây lỗi, rollback có thể giảm tác động; quyết định phải dựa trên khả năng tương thích của các phiên bản hiện có.

### Rollback không phải lúc nào cũng an toàn

Nếu consumer mới đã gửi request theo API v2 hoặc ghi dữ liệu theo schema mới, quay provider về phiên bản cũ có thể tạo lỗi ngược. Cần có chiến lược tương thích hai chiều hoặc rollback plan đã thử nghiệm trước removal. Không mặc định rollback code là đủ nếu database/schema đã thay đổi không tương thích.

## 17. Deprecation trước removal

Với API được nhiều consumer sử dụng, nên có hai mốc:

- **Deprecation:** thông báo behavior cũ sẽ bị ngừng hỗ trợ, cung cấp hướng migration và deadline.
- **Removal/retirement:** provider thực sự loại bỏ behavior sau khi điều kiện hoàn tất đã đạt.

Kế hoạch ví dụ:

| Giai đoạn | Provider | Consumer | Evidence |
|---|---|---|---|
| Announce | Công bố behavior mới và thời hạn cũ | Nhận thông báo | API docs, owner acknowledgment |
| Migrate | Duy trì behavior cũ và mới | Cập nhật Pact/client | Consumer tests và Pact version mới |
| Rollout | Hỗ trợ cả hai trong thời gian chuyển | Deploy version mới | Broker deployment records |
| Observe | Đo traffic behavior cũ | Drain versions cũ | Gateway logs, traces, batch schedules |
| Gate | Verify provider candidate | Xác nhận consumer cần giữ đã migrate | Pact verification, can-i-deploy |
| Remove | Bỏ behavior cũ | Không còn client phụ thuộc | Release/deployment evidence và telemetry |

Header deprecation/sunset hoặc tài liệu API có thể truyền thông thời hạn theo chuẩn/chính sách tổ chức. Header thông báo không thay thế việc xác minh consumer đã migrate.

## 18. Tác động của branch, WIP và pending

Consumer branch mới có thể publish Pact không còn dùng behavior cũ, nhưng chưa chắc đã merge hoặc deploy. WIP pacts giúp provider nhận phản hồi sớm từ contracts đang phát triển; chúng không chứng minh consumer cũ đã ngừng hoạt động.

Khi retire:

- **Main branch Pact:** cho biết hướng phát triển ổn định của consumer.
- **Deployed/released versions:** cho biết versions cần bảo vệ trong release workflow.
- **Matching branch/WIP:** giúp phát hiện thay đổi consumer đang phát triển.
- **Pending result:** có thể ảnh hưởng cách provider CI xử lý mismatch mới, nhưng không biến mismatch thành PASS.
- **Deployment records:** là dữ liệu xác định versions được ghi nhận trong environment.

Không dùng WIP pact mới pass để thay thế bằng chứng undeployment của consumer cũ. Không dùng pending FAIL làm lý do bỏ qua provider release gate.

## 19. Liên hệ Spring Cloud Contract và stub artifacts

Nếu provider dùng Spring Cloud Contract (SCC), việc retire contract còn liên quan đến:

- Contract DSL trong provider repository.
- Generated provider tests.
- Consumer stubs được publish cho consumer builds.
- Version của stub artifact trong Maven/Gradle repository.

Khi ngừng hỗ trợ contract cũ, cần kiểm tra consumer nào còn resolve stub version cũ hoặc chạy với contract cũ. Tuy nhiên, **stub artifact đã tồn tại trong Maven repository không đồng nghĩa consumer đang dùng nó trong production**; xóa stub khỏi repository cũng không làm consumer đang chạy ngừng gọi provider.

Quy trình:

1. Tìm consumer builds/dependencies đang dùng stub/contract version cũ.
2. Phát hành stub/contract mới và migrate consumer.
3. Xác nhận consumer artifact mới đã rollout.
4. Quan sát traffic/provider runtime và xác nhận version cũ đã ngừng.
5. Chỉ sau đó loại contract cũ khỏi provider source theo kế hoạch.
6. Áp dụng retention cho stub artifact cũ theo chính sách package registry, tránh xóa sớm khiến nhánh cần rebuild không còn dependency.

Pact Broker và Maven artifact repository là hai nơi quản lý dữ liệu khác nhau. Deployment records ở Broker không tự phản ánh dependency resolution của Maven; cần pipeline hoặc inventory riêng cho SCC.

## 20. Các kết luận dễ sai

| Nhận định | Vì sao chưa đủ | Bằng chứng cần thêm |
|---|---|---|
| Consumer mới đã merge vào main | Version cũ có thể vẫn chạy | Deployment records và runtime inventory |
| Consumer Pact mới không còn field cũ | Pact cũ có thể vẫn deployed | Deployed consumer versions từng environment |
| Broker không trả pact nào cho branch feature | Consumer có thể nằm ngoài selectors hoặc chưa publish | Inventory, selector đúng và telemetry |
| Không thấy request trong một ngày | Batch/mobile/partner có thể hoạt động không thường xuyên | Quan sát đủ chu kỳ và thời gian hỗ trợ |
| Version cũ đã được đánh dấu undeployed | Record có thể sai nếu cập nhật trước rollout | Kiểm tra runtime và deployment orchestration |
| Provider P50 pass với consumer C120 | Consumer C119/M44 vẫn có thể đang chạy | Kiểm tra tất cả deployed consumer versions |
| Stub cũ đã xóa khỏi Maven | Consumer đã build vẫn có thể gọi API cũ | Runtime traffic và consumer rollout |
| API cũ không còn trong OpenAPI mới | Code provider có thể vẫn phục vụ hoặc client vẫn gọi | Test runtime, access logs và owner confirmation |
| Pending WIP failure không chặn provider CI | Behavior mới vẫn có thể chưa tương thích | Verification result và can-i-deploy |
| Pact cũ không còn cần cho gate | Lịch sử vẫn cần cho audit/reproduction | Retention policy, không xóa tùy tiện |

## 21. Quy trình retire end-to-end

~~~mermaid
flowchart TD
    A["Xác định behavior/API cần retire"] --> B["Lập inventory consumer và environment"]
    B --> C["Migrate consumer sang contract mới"]
    C --> D["Deploy consumer versions mới"]
    D --> E["Record deployment versions mới"]
    E --> F["Drain và undeploy versions cũ"]
    F --> G["Đối chiếu Broker + telemetry + owner confirmation"]
    G --> H{"Còn caller phụ thuộc behavior cũ?"}
    H -->|Có hoặc chưa rõ| I["Tiếp tục hỗ trợ, migrate hoặc điều tra"]
    I --> C
    H -->|Không, đủ thời gian quan sát| J["Verify provider candidate với consumer cần giữ"]
    J --> K["can-i-deploy provider candidate vào từng environment"]
    K --> L{"Gate đạt và đủ evidence?"}
    L -->|Không| I
    L -->|Có| M["Deploy provider candidate loại behavior cũ"]
    M --> N["Monitor traffic, health và error rate"]
    N --> O{"Có caller cũ hoặc regression?"}
    O -->|Có| P["Khôi phục compatibility/rollback theo plan"]
    O -->|Không| Q["Hoàn tất retirement; giữ lịch sử theo retention"]
~~~

Sơ đồ thể hiện thứ tự kiểm soát. Nhóm có thể migrate nhiều consumer song song, nhưng chỉ chuyển sang removal khi điều kiện consumer và environment liên quan đã được xác nhận.

## 22. Bài tập thực hành: retire trường `available`

**Bối cảnh:** `inventory-service` muốn bỏ trường `available` khỏi `GET /v1/inventory/{sku}`. Provider mới cung cấp `reservable`. Các consumer:

| Consumer | Version production | Trạng thái |
|---|---|---|
| order-service | C119 | Pact còn yêu cầu `available` |
| mobile-api | M44 | Pact còn yêu cầu `available` |
| warehouse-batch | B18 | Pact còn yêu cầu `available` |
| partner-portal | Không có Pact trong Broker | Partner xác nhận đang dùng API v1 |

Các bản mới C120, M45 và B19 đã publish Pact không còn yêu cầu `available` nhưng mới chỉ ở staging.

### Yêu cầu

1. Giải thích vì sao chưa thể bỏ `available` dù cả ba Pact mới đã publish.
2. Xác định bằng chứng cần có trước khi đánh dấu C119/M44/B18 undeployed.
3. Đề xuất cách xác minh partner portal đã migrate nếu nó không publish Pact.
4. Nêu thời gian quan sát phù hợp cho warehouse batch và lý do.
5. Thiết kế provider verification cho version P50 bỏ `available`, gồm những consumer versions cần giữ.
6. Viết lệnh `can-i-deploy` cho provider P50 vào production.
7. Nêu thời điểm hợp lệ để `record-deployment` P50.
8. Giải thích vì sao không xóa Pact cũ ngay khi đã retire behavior.
9. Nếu access logs phát hiện partner cũ vẫn gọi API sau removal, đưa ra các bước giảm tác động.
10. Nếu provider dùng SCC, xác định stub/dependency records nào cần kiểm tra.

### Gợi ý trình tự

~~~text
1. Giữ behavior available trong provider.
2. Deploy C120/M45/B19 vào từng environment.
3. Xác minh instance cũ C119/M44/B18 đã drain và ngừng chạy.
4. Quan sát traffic cũ qua đủ chu kỳ batch và thời gian hỗ trợ partner/mobile.
5. Ghi nhận undeployment của versions cũ sau khi thực tế dừng.
6. Verify provider P50 với consumer versions còn được hỗ trợ.
7. can-i-deploy inventory-service P50 tới production.
8. Nếu gate đạt, rollout P50.
9. Sau rollout thành công, record-deployment P50.
10. Theo dõi traffic/error và giữ lịch sử theo retention.
~~~

## 23. Checklist trước khi ngừng hỗ trợ một contract

- [ ] Đã xác định endpoint, field, status, header hoặc behavior cần retire.
- [ ] Có inventory consumer nội bộ, external, mobile, batch và integration scripts.
- [ ] Mỗi consumer có owner và version đang dùng được xác định.
- [ ] Consumer mới đã build, test và publish contract đúng version.
- [ ] Consumer mới đã deploy vào mọi environment liên quan.
- [ ] Version cũ đã drain/undeploy thật, không chỉ merge hoặc xóa branch.
- [ ] Broker deployment records phản ánh đúng consumer versions đang chạy.
- [ ] External/mobile clients đã được xử lý theo thời hạn hỗ trợ riêng.
- [ ] Runtime telemetry không còn caller cũ trong thời gian quan sát phù hợp.
- [ ] Batch, retry, replay và scheduled jobs đã qua đủ chu kỳ.
- [ ] Provider candidate đã verify với mọi consumer versions cần giữ.
- [ ] Provider can-i-deploy gate đạt cho từng environment trước removal.
- [ ] Artifact deploy đúng là provider version đã được kiểm tra.
- [ ] Provider deployment chỉ được record sau rollout thành công.
- [ ] Có monitor, rollback/compatibility plan và owner xử lý sự cố.
- [ ] Pact/stub/verification history được giữ theo retention policy.
- [ ] Nếu dùng SCC, đã kiểm tra consumer dependency vào stub artifacts cũ.

## 24. Tổng kết

**Ngừng hỗ trợ hợp đồng sau khi xác minh consumer cũ đã ngừng sử dụng** là quy trình nhiều bằng chứng, không phải thao tác xóa endpoint hoặc xóa Pact file. Trước tiên xác định behavior cần retire, lập inventory consumer, migrate và deploy phiên bản mới, xác nhận version cũ đã thực sự undeploy, rồi đối chiếu runtime telemetry và các client ngoài Broker.

Pact Broker giúp truy vết consumer/provider versions đã publish, verify và được ghi nhận deployed. Provider verification cùng `can-i-deploy` giúp kiểm tra candidate provider version có tương thích với các consumer versions cần giữ trong environment đích hay không. Tuy nhiên, Broker chỉ phản ánh dữ liệu được publish; mobile clients, partner integrations, batch jobs và traffic thực tế cần được xác minh bằng hệ thống vận hành và owner tương ứng.

Chỉ sau khi mọi consumer cần giữ đã migrate hoặc decommission, thời gian quan sát phù hợp đã hoàn tất và provider candidate vượt qua release gate, nhóm mới nên loại bỏ behavior cũ. **Ghi nhận deployment/undeployment đúng thực tế, giữ lịch sử theo retention policy và chuẩn bị rollback** giúp quá trình tiến hóa contract an toàn, có thể truy vết và không làm gián đoạn consumer vẫn còn hoạt động.
