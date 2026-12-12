# Quản lý vòng đời, ngừng hỗ trợ và xóa dữ liệu hợp đồng cũ

## 1. Vì sao dữ liệu hợp đồng cần vòng đời riêng?

Contract testing tạo ra nhiều dữ liệu có giá trị trong suốt quá trình phát triển và vận hành: Pact files, kết quả provider verification, phiên bản consumer/provider, branch và tag, thông tin triển khai, stub artifacts, generated tests và báo cáo CI. Dữ liệu này giúp các nhóm biết phiên bản nào tương thích, vì sao một lần triển khai được cho phép và consumer nào còn phụ thuộc vào provider.

Theo thời gian, hệ thống thay đổi. Một consumer được thay thế, một API được ngừng sử dụng, một nhánh feature bị xóa hoặc một provider chuyển sang event/schema mới. Khi đó dữ liệu hợp đồng cũ có thể trở thành dữ liệu lưu trữ không còn cần thiết. Nếu giữ mọi thứ mãi mãi, Broker và artifact repository khó quản lý, truy vấn chậm hơn, thông tin cũ gây nhiễu và chi phí lưu trữ tăng. Nếu xóa quá sớm, nhóm có thể mất bằng chứng tương thích, làm hỏng pipeline của consumer cũ hoặc không còn khả năng điều tra sự cố.

Vì vậy, vòng đời hợp đồng phải trả lời được bốn câu hỏi:

1. Hợp đồng nào còn được dùng bởi consumer hoặc provider đang hoạt động?
2. Bằng chứng nào cho thấy một phiên bản đã ngừng được triển khai và không còn cần kiểm tra?
3. Ai có quyền phê duyệt việc ngừng hỗ trợ và xóa dữ liệu?
4. Dữ liệu nào phải được giữ lại để kiểm toán, điều tra hoặc đáp ứng chính sách lưu trữ?

Bài này thuộc chương **Vận hành và quản trị** của module ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING. Module thực hành contract testing trong Java/Spring với Pact, Pact Broker và Spring Cloud Contract, từ consumer interactions đến provider verification, sinh stub, quản lý phiên bản, phát hiện breaking changes và tích hợp CI/CD. Vòng đời dữ liệu là phần vận hành nối các kiểm tra trong pipeline với việc quản lý những hợp đồng đã phát hành trong thời gian dài.

Sau bài học, bạn có thể:

- Phân biệt hợp đồng đang hoạt động, bị deprecate, đã retired và dữ liệu đã xóa.
- Xác định consumer/provider còn phụ thuộc vào một hợp đồng.
- Lập kế hoạch deprecation có thời hạn và người chịu trách nhiệm.
- Dọn dữ liệu Pact Broker mà không vô tình xóa bằng chứng triển khai cần thiết.
- Quản lý vòng đời stub artifacts do Spring Cloud Contract tạo ra.
- Thiết kế retention, backup, audit và quy trình phục hồi.
- Tự động hóa cleanup có kiểm soát trong CI/CD.

## 2. Phân biệt hợp đồng, phiên bản và dữ liệu bằng chứng

Trước khi đặt chính sách xóa, cần biết chính xác loại dữ liệu nào đang được quản lý. Một tên service hoặc một Pact file không đại diện cho toàn bộ vòng đời.

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Pacticipant | Consumer hoặc provider được Broker nhận diện | order-service |
| Pact | Hợp đồng giữa một consumer và một provider | order-service ↔ inventory-service |
| Pacticipant version | Phiên bản cụ thể của một participant | commit SHA hoặc build version |
| Branch | Nhánh source gắn với phiên bản participant | main, release/3.x |
| Tag | Nhãn phân loại phiên bản theo convention | production, staging |
| Verification result | Kết quả provider xác minh một Pact version | pass/fail cùng thời điểm |
| Deployment/release record | Bằng chứng participant version được đưa vào môi trường | version đang ở production |
| Stub artifact | JAR chứa stubs do SCC sinh và publish | GAVC với classifier stubs |
| Contract source | File Pact DSL hoặc SCC contract trong repository | test/resources/contracts |
| Build evidence | Log, report, commit, pipeline run | CI run 1842 |

Các đối tượng này có quan hệ nhưng không thể thay thế nhau. Xóa một Pact file không đồng nghĩa xóa code consumer; xóa stub JAR không đồng nghĩa xóa SCC contract source; xóa branch metadata không chứng minh service đã ngừng chạy trong production.

Một chính sách tốt quản lý từng loại dữ liệu theo mục đích, owner và thời hạn lưu trữ. Không áp dụng một lệnh cleanup chung cho toàn bộ repository chỉ vì các file đều liên quan đến contract testing.

## 3. Mô hình vòng đời hợp đồng

Một tổ chức có thể chuẩn hóa vòng đời bằng các trạng thái quản trị sau. Đây là **quy ước governance do tổ chức định nghĩa**, không phải các giá trị trạng thái mặc định mà Pact Broker tự động gán cho mọi Pact.

| Trạng thái | Ý nghĩa | Hành động chính |
|---|---|---|
| Draft | Đang phát triển, chưa được dùng làm bằng chứng phát hành | Review và chạy consumer tests |
| Active | Được consumer/provider sử dụng trong tích hợp hiện tại | Publish, verify và theo dõi compatibility |
| Deprecated | Đã thông báo sẽ ngừng hỗ trợ sau một thời hạn | Ngăn consumer mới phụ thuộc, hỗ trợ migration |
| Retired | Không còn được hỗ trợ trong môi trường mục tiêu | Chặn publish/deploy mới dựa trên phiên bản này |
| Archived | Dữ liệu được giữ để tra cứu/audit nhưng không dùng cho quyết định runtime mới | Read-only theo chính sách |
| Deleted | Dữ liệu đã được xóa khỏi nơi lưu trữ hoạt động | Giữ audit record tối thiểu nếu policy yêu cầu |

Luồng tổng quát:

~~~mermaid
flowchart TD
    A["Draft"] --> B["Active"]
    B --> C["Deprecated"]
    C --> D{"Đã hết consumer đang dùng?"}
    D -->|Chưa| C
    D -->|Có| E["Retired"]
    E --> F{"Cần giữ bằng chứng?"}
    F -->|Có| G["Archived"]
    F -->|Không, đã hết retention| H["Deleted"]
    G --> H
~~~

Điểm quan trọng là deprecation và deletion là hai quyết định khác nhau. Deprecation thông báo thay đổi chính sách hỗ trợ. Deletion là thao tác dữ liệu có thể không đảo ngược. Thời gian từ deprecation đến deletion phải đủ để consumer migration, rollout và xác minh.

## 4. Vòng đời từ lúc tạo đến lúc kết thúc

### 4.1. Tạo và phát hành hợp đồng

Consumer viết expectation bằng Pact hoặc nhóm provider viết contract DSL bằng Spring Cloud Contract. Các contract tests xác nhận request/response hoặc message interactions cần thiết. Sau khi build tạo ra artifact, hợp đồng và kết quả xác minh được publish tới nơi lưu trữ phù hợp.

Ở giai đoạn này, cần gắn metadata đủ để nhận diện:

- Consumer/provider name.
- Version gắn với commit/build bất biến.
- Branch hoặc tag có ý nghĩa.
- Ngày publish và pipeline run.
- Owner/team.
- Môi trường deployment nếu có record tương ứng.

Không dùng một version cố định cho nhiều nội dung khác nhau. Nếu cùng version có thể bị ghi đè, lịch sử xác minh sẽ khó giải thích và việc cleanup có thể xóa nhầm bằng chứng.

### 4.2. Xác minh và sử dụng

Provider verification xác nhận provider đáp ứng Pact đã publish hoặc SCC-generated tests. Consumer pipeline có thể lấy stub artifacts để kiểm tra tích hợp. Trước khi deploy, pipeline có thể truy vấn compatibility giữa phiên bản consumer/provider dự kiến.

Các kết quả này cần gắn với participant version cụ thể. Một kết quả pass của commit cũ không chứng minh commit mới vẫn tương thích.

### 4.3. Duy trì

Trong thời gian hoạt động, nhóm cần:

- Theo dõi các consumer đang triển khai.
- Cập nhật branch/version metadata theo quy trình release.
- Lưu verification results cần thiết.
- Theo dõi stub artifacts đang được downstream projects resolve.
- Xử lý consumer cũ còn chạy trong production.
- Ghi nhận các thay đổi schema/API và quyết định tương thích.

### 4.4. Ngừng hỗ trợ và thu hồi

Khi một API hoặc event version được thay thế, nhóm công bố deprecation, đưa ra mốc ngừng hỗ trợ, xác minh consumer đã migration, ngăn phát hành mới phụ thuộc vào contract cũ rồi mới retire. Việc xóa dữ liệu diễn ra sau khi hết thời hạn lưu trữ và có phê duyệt.

## 5. Xác định dữ liệu nào thực sự đã cũ

Một Pact hoặc stub không trở thành obsolete chỉ vì không có thay đổi trong vài tháng. Có thể consumer ít phát hành nhưng vẫn chạy trong production. Có thể một nhánh release dài hạn vẫn được hỗ trợ. Có thể một bản stub cũ đang được dùng trong pipeline bảo trì.

Trước khi đánh dấu obsolete, hãy thu thập bằng chứng từ nhiều nguồn:

1. Danh sách consumer/provider owners và repository.
2. Phiên bản đang deploy ở từng environment.
3. Branches/tags và lần publish gần nhất.
4. Kết quả verification gần đây.
5. Kết quả truy vấn compatibility cho các phiên bản sắp triển khai.
6. Lịch phát hành và thời hạn hỗ trợ của consumer.
7. Lịch sử download/resolution artifact nếu artifact repository cung cấp.
8. Thông tin vận hành hoặc telemetry chứng minh consumer đã ngừng gửi/nhận traffic.

Không phải nguồn nào cũng có sẵn trong Pact Broker. Broker cung cấp dữ liệu về participants, contracts và verification; thông tin deployment phụ thuộc vào việc pipeline có publish deployment/release records hay không. Artifact repository có thể cung cấp download metadata tùy sản phẩm và cấu hình.

### Bảng đánh giá

| Tín hiệu | Có thể kết luận gì? | Chưa thể kết luận gì? |
|---|---|---|
| Branch đã bị xóa | Nhánh source không còn trong Git remote | Consumer từ nhánh đó không còn deploy |
| Không có Pact publish gần đây | Không thấy bản Pact mới trong khoảng thời gian quan sát | Consumer đã ngừng hoạt động |
| Verification cũ | Không có bằng chứng verify mới trong dữ liệu đang xem | Provider hiện tại chắc chắn không tương thích |
| Deployment record đã kết thúc | Một version đã được đánh dấu ngừng ở environment đó | Không còn environment khác dùng version |
| Artifact ít download | Ít lượt tải theo metric repository cung cấp | Không có cache hoặc pipeline nội bộ đang dùng |
| Owner xác nhận migration xong | Có xác nhận nghiệp vụ từ team chịu trách nhiệm | Tất cả bản cài đặt ngoài inventory đã biến mất |

Một tín hiệu đơn lẻ hiếm khi đủ. Kết luận retirement cần kết hợp inventory kỹ thuật, xác nhận owner và bằng chứng triển khai.

## 6. Điều kiện trước khi deprecate

Không nên thông báo ngừng hỗ trợ khi nhóm chưa biết ai đang dùng hợp đồng. Trước khi deprecate, cần:

- Có owner chịu trách nhiệm cho provider/API.
- Có danh sách consumer đã biết.
- Có phiên bản thay thế và migration guide.
- Có đánh giá breaking changes.
- Có ngày bắt đầu deprecation và ngày dự kiến retire.
- Có cách kiểm tra consumer đã chuyển sang phiên bản mới.
- Có quy trình xử lý consumer không thể migration đúng hạn.
- Có kế hoạch rollback nếu migration làm gián đoạn dịch vụ.

Nếu không tìm được một consumer, đừng mặc định consumer đó không tồn tại. Hãy ghi nhận mức độ không chắc chắn, kiểm tra deployment inventory và trao đổi với owner hệ thống.

### Ví dụ thông báo deprecation

Một provider có endpoint hoặc message schema cũ đang được ba consumer sử dụng. Nhóm provider công bố phiên bản thay thế, liệt kê field/behavior thay đổi, đưa ra thời hạn migration và yêu cầu từng consumer owner xác nhận version đã triển khai.

Thông báo cần nêu:

| Nội dung | Ví dụ |
|---|---|
| Contract bị deprecate | inventory-service v1 Pact/message schema |
| Phiên bản thay thế | inventory-service v2 |
| Lý do | Thay đổi semantics của reservation result |
| Ngày thông báo | Ngày phát hành thông báo |
| Ngày ngừng nhận consumer mới | Mốc policy |
| Ngày dự kiến retire | Sau khi consumer đã migration |
| Owner | Team inventory |
| Hỗ trợ | Kênh liên hệ và migration guide |

Ngày trong ví dụ triển khai phải dựa trên release cadence, SLA và thời gian rollout thực tế của tổ chức; không có một thời hạn chung phù hợp với mọi hệ thống.

## 7. Xác minh consumer cũ đã ngừng sử dụng

Đây là điều kiện quan trọng nhất trước khi xóa contract data. Cần chứng minh không còn deployment đang phụ thuộc vào version cũ trong phạm vi hỗ trợ.

### 7.1. Kiểm tra deployment inventory

Lập danh sách consumer và phiên bản đang chạy ở mọi môi trường cần quản lý:

| Consumer | Environment | Version hiện tại | Contract cũ còn cần? | Owner xác nhận |
|---|---|---|---|---|
| order-service | production | 5.4.2 | Không | Team Orders |
| checkout-service | production | 3.1.0 | Có | Team Checkout |
| fulfillment-service | staging | 2.8.0 | Không | Team Fulfillment |

Đây là dữ liệu minh họa. Cần lấy dữ liệu thực từ deployment platform hoặc inventory chính thức. Một consumer có thể có nhiều replicas nhưng cùng version; cần kiểm tra cả các environment phụ như disaster recovery hoặc regional deployment nếu chúng nằm trong phạm vi hỗ trợ.

### 7.2. Dùng thông tin deployment/release trong Pact Broker

Nếu pipeline ghi nhận deployment hoặc release vào Pact Broker, các record này giúp xác định participant version nào đang được dùng trong environment. Trước khi retire:

1. Xác nhận mọi deployment đang hoạt động đã chuyển sang version mới.
2. Kiểm tra các deployment cũ đã được đánh dấu kết thúc theo quy trình.
3. Kiểm tra các môi trường còn được hỗ trợ, không chỉ production chính.
4. Giữ lại lịch sử deployment theo retention policy.

Nếu tổ chức không publish deployment records, Broker không thể tự suy ra mọi workload đang chạy. Khi đó phải đối chiếu deployment inventory bên ngoài và xác nhận owner.

### 7.3. Dùng can-i-deploy đúng mục đích

Pact Broker hỗ trợ truy vấn compatibility trước deployment thông qua workflow can-i-deploy. Truy vấn này trả lời liệu phiên bản được chọn có tương thích với các phiên bản liên quan đã được Broker ghi nhận theo selectors và environment records hay không.

can-i-deploy là một kiểm tra compatibility/deployment gate. Nó không tự chứng minh mọi consumer trên toàn tổ chức đã ngừng sử dụng một contract cũ. Kết quả phụ thuộc vào:

- Participant/version được chọn.
- Branch hoặc tag selectors.
- Environment và deployment records.
- Pact và verification results mà Broker đang lưu.
- Cách pipeline publish metadata.

Do đó, không dùng một kết quả can-i-deploy pass như bằng chứng duy nhất cho việc xóa. Kết hợp nó với inventory, branch/version review và xác nhận từ consumer owners.

### 7.4. Xử lý consumer không còn được quản lý

Một consumer có thể bị bỏ quên, đã chuyển ownership hoặc nằm ngoài hệ thống deployment inventory. Khi không xác định được owner:

- Đưa participant vào danh sách cần điều tra.
- Tìm repository/build metadata và team chịu trách nhiệm.
- Kiểm tra traffic/telemetry nếu có.
- Đặt thời hạn phản hồi trước khi retire.
- Escalate theo governance policy nếu vẫn không có owner.

Không xóa participant chỉ để làm Broker gọn hơn khi chưa xác định được tác động.

## 8. Deprecation, retirement và deletion khác nhau

Ba bước này nên có điều kiện vào/ra rõ ràng.

### Deprecation

Hợp đồng vẫn có thể được verify và consumer hiện tại vẫn được phép chạy, nhưng nhóm thông báo sẽ không tiếp tục hỗ trợ lâu dài. Trong giai đoạn này:

- Không khuyến khích consumer mới dùng contract cũ.
- Có migration path.
- Theo dõi consumer còn lại.
- Có ngày review lại.
- Pipeline có thể cảnh báo khi một consumer mới publish Pact dựa trên API cũ.

### Retirement

Hợp đồng đã hết thời gian hỗ trợ theo policy. Hệ thống có thể:

- Chặn deployment mới dùng contract cũ.
- Dừng publish stub version cũ.
- Đánh dấu source/artifact là read-only hoặc archived.
- Giữ dữ liệu cần thiết cho audit và rollback theo retention.

Retirement không nhất thiết đòi xóa ngay dữ liệu lịch sử.

### Deletion

Chỉ thực hiện khi:

- Không còn consumer/provider đang hoạt động phụ thuộc dữ liệu.
- Đã hoàn tất retention period.
- Không có legal hold hoặc điều tra đang mở.
- Đã backup/export nếu policy yêu cầu.
- Owner và data steward đã phê duyệt.
- Có kế hoạch và log để truy vết thao tác.

Deletion có thể xóa dữ liệu khỏi Broker hoặc artifact repository, nhưng không nên tự ý xóa Git history, deployment evidence hay audit logs nếu chúng thuộc chính sách lưu trữ khác.

## 9. Quản lý Pact Broker data

Pact Broker có thể lưu nhiều loại dữ liệu liên quan:

- Pact documents giữa consumer/provider.
- Participant names và versions.
- Branch/tag metadata.
- Provider verification results.
- Metadata liên quan đến deployment/release nếu pipeline publish.
- Webhook/event history tùy cách triển khai.

Các chức năng và quan hệ dữ liệu cụ thể phụ thuộc phiên bản Broker và cách tổ chức tích hợp. Trước khi cleanup, cần kiểm tra tài liệu của đúng phiên bản Broker/CLI đang vận hành và xác định thao tác sẽ ảnh hưởng tới những record nào.

### 9.1. Xóa Pact file không giống xóa participant version

Một Pact là hợp đồng giữa một cặp consumer/provider. Một participant version có thể liên quan đến nhiều Pact với nhiều provider. Xóa dữ liệu của một Pact có phạm vi khác với xóa participant version hoặc participant.

| Phạm vi | Tác động cần đánh giá |
|---|---|
| Một Pact version | Mất nội dung contract cụ thể giữa một cặp participant |
| Một participant version | Có thể ảnh hưởng nhiều Pact/verification liên quan tới version đó |
| Branch/tag metadata | Mất nhãn để chọn version hoặc tra cứu lịch sử |
| Participant | Có thể ảnh hưởng toàn bộ quan hệ contract của consumer/provider đó |
| Verification history | Mất bằng chứng provider đã verify một Pact ở thời điểm nào |

Không chọn phạm vi xóa rộng hơn mục tiêu. Nếu chỉ muốn loại một Pact cũ, không xóa toàn bộ participant chứa Pact đó.

### 9.2. Branch và tag cleanup

Branch/tag là metadata giúp lựa chọn participant versions. Khi một feature branch đã merge hoặc bị xóa, metadata branch có thể trở nên không cần thiết. Tuy nhiên, branch release hoặc tag production có thể vẫn được dùng để chọn version.

Trước khi xóa branch/tag:

1. Xác nhận branch không còn được deploy.
2. Kiểm tra selectors trong consumer/provider pipelines.
3. Kiểm tra branch/tag có được dùng cho môi trường release hoặc can-i-deploy không.
4. Xác nhận không có release line còn được hỗ trợ dựa trên nhãn đó.
5. Lưu lại mapping cần thiết nếu audit yêu cầu.

Không dùng việc Git branch bị xóa làm điều kiện duy nhất để xóa branch metadata trong Broker.

### 9.3. Không xóa verification evidence quá sớm

Verification result cho biết provider version nào đã verify Pact version nào. Đây là bằng chứng quan trọng khi điều tra:

- Vì sao deployment được phép.
- Consumer nào được provider verify.
- Lần verify gần nhất xảy ra khi nào.
- Provider version nào chưa được kiểm tra.

Nếu cần giảm dung lượng, áp dụng retention theo tuổi và giá trị audit, có thể export evidence trước khi xóa theo policy. Không xóa verification history chỉ vì contract đã được deprecate.

### 9.4. Dùng Broker API/CLI có kiểm soát

Pact Broker có API và công cụ CLI cho các thao tác quản trị dữ liệu. Tên lệnh, options, authentication và hành vi xóa phụ thuộc phiên bản công cụ. Vì vậy:

- Đọc tài liệu tương ứng với Broker/CLI version đang cài.
- Xác định chính xác participant, version, branch, tag hoặc Pact cần tác động.
- Ưu tiên chế độ preview/dry-run nếu phiên bản công cụ hỗ trợ.
- Chạy thử trong môi trường staging hoặc bản Broker đã restore.
- Kiểm tra lại các selectors và deployment compatibility sau cleanup.
- Ghi lại người thực hiện, thời điểm, lý do và phạm vi.

Không sao chép một lệnh xóa từ tài liệu của phiên bản khác mà chưa kiểm tra semantics. Không chạy cleanup diện rộng với token có quyền quản trị cao nếu chỉ cần xóa một phạm vi nhỏ.

## 10. Quản lý vòng đời stub artifacts của Spring Cloud Contract

Spring Cloud Contract có thể tạo stub artifacts để consumer dùng trong kiểm thử. Các artifacts thường được publish vào Maven-compatible repository và được định danh bằng tọa độ như:

- groupId.
- artifactId.
- version.
- classifier, thường là stubs.
- packaging/type tùy cách build publish.

Consumer Stub Runner dùng các tọa độ này để resolve artifact. Vì vậy, xóa một stub JAR có thể làm hỏng pipeline của consumer đang build lại, kể cả khi ứng dụng đã chạy production không gọi trực tiếp artifact repository.

### 10.1. Phân biệt source contract và published stub

| Dữ liệu | Nơi thường lưu | Vai trò |
|---|---|---|
| SCC contract DSL | Git repository của provider | Source để sinh tests/stubs |
| Generated tests | Build output | Verify provider |
| Stub JAR | Artifact repository | Consumer tests dùng |
| Build reports | CI artifact storage | Bằng chứng build/verification |

Xóa stub JAR không nên kéo theo xóa contract DSL hoặc generated test source khỏi Git. Source contract có thể cần giữ để tái tạo stub hoặc điều tra lịch sử.

### 10.2. Điều kiện xóa stub artifact

Trước khi xóa một GAVC:

1. Xác định tất cả consumer repositories có cấu hình tọa độ đó.
2. Kiểm tra build pipelines còn resolve version đó không.
3. Xác nhận consumer đã chuyển sang stub version mới.
4. Kiểm tra release/maintenance branches còn được hỗ trợ.
5. Xác nhận repository retention policy cho release và snapshot artifacts.
6. Giữ source contract và build evidence theo policy.

Một stub artifact có thể không còn được deploy nhưng vẫn cần để build lại một release branch cũ. Hãy hỏi cả consumer maintenance owners.

### 10.3. Snapshot và release artifacts

Snapshot thường có thể được cập nhật theo repository policy, trong khi release version nên được xem là bất biến. Cách repository quản lý timestamped snapshots và metadata phụ thuộc sản phẩm.

Không dùng một snapshot mutable làm bằng chứng duy nhất cho build tái lập. Với pipeline release hoặc regression quan trọng, pin release version bất biến và ghi provider commit/build metadata.

### 10.4. Cleanup tại artifact repository

Repository manager có thể cung cấp retention policies, component cleanup hoặc API quản trị. Cấu hình phải phù hợp với:

- Classifier stubs.
- Release versions đang được consumer pin.
- Snapshot retention.
- Release branches còn hỗ trợ.
- Build reproducibility và audit policy.

Không xóa toàn bộ artifact theo groupId chỉ vì một service đã đổi tên. Kiểm tra GAVC cụ thể và dependencies của downstream consumers trước khi chạy retention job.

## 11. Lưu trữ contract source và Git history

Pact consumer tests và SCC contracts thường được lưu trong source repository. Việc một contract đã retired không nhất thiết có nghĩa phải xóa file source ngay.

Giữ source history có ích khi:

- Điều tra breaking change đã xảy ra trong quá khứ.
- Tái tạo stub artifact cho release branch cũ.
- Hiểu vì sao một consumer từng yêu cầu field hoặc behavior cụ thể.
- So sánh schema qua các lần migration.
- Đáp ứng audit hoặc incident review.

Nếu repository quá lớn, có thể tổ chức archive theo service/version hoặc dùng repository retention policy. Không rewrite Git history để xóa contract cũ nếu chưa có phê duyệt và đánh giá ảnh hưởng đến clones, tags, release branches và audit.

## 12. Chính sách retention và phân loại dữ liệu

Không phải mọi dữ liệu hợp đồng cần cùng thời hạn lưu trữ. Thiết kế retention theo mục đích và yêu cầu tổ chức.

| Loại dữ liệu | Mục đích giữ | Tiêu chí kết thúc |
|---|---|---|
| Pact đang hoạt động | Compatibility và provider verification | Không còn participant version đang dùng |
| Pact đã retired | Điều tra/audit lịch sử | Hết retention và không có hold |
| Verification results | Bằng chứng kiểm tra | Theo audit/incident policy |
| Deployment records | Truy vết version đã triển khai | Theo release/deployment retention |
| Branch/tag metadata | Selectors và lịch sử phát hành | Branch/tag không còn được dùng |
| SCC stub artifacts | Consumer build/replay | Không còn consumer/maintenance branch phụ thuộc |
| SCC source contracts | Source of truth và lịch sử | Theo source repository policy |
| CI reports | Chẩn đoán pipeline | Theo CI artifact retention |

Thời hạn cụ thể do tổ chức quyết định dựa trên compliance, hợp đồng thương mại, SLA, release cadence và chi phí. Không lấy một số ngày cố định áp dụng cho mọi module.

### Phân loại mức độ nhạy cảm

Contract files thường chứa dữ liệu mẫu. Cần kiểm tra:

- Có PII hoặc dữ liệu khách hàng thật không?
- Có token, secret hoặc URL nội bộ nhúng trong payload không?
- Có thông tin kiến trúc nhạy cảm không?
- Ai được đọc Broker/artifact repository?
- Backup có cùng access controls và encryption không?

Ưu tiên dữ liệu giả lập và loại bỏ secrets trước khi publish. Nếu contract cũ chứa dữ liệu nhạy cảm, thực hiện quy trình incident/data remediation riêng; không chỉ xóa một record rồi giả định mọi bản sao đã biến mất.

## 13. Legal hold, incident và yêu cầu giữ bằng chứng

Một hợp đồng đã retired vẫn có thể liên quan đến incident hoặc tranh chấp. Trước cleanup, cần kiểm tra:

- Có incident đang điều tra liên quan phiên bản đó không?
- Có audit request hoặc legal hold không?
- Có yêu cầu lưu bằng chứng release/verification không?
- Có bản sao trong backup, CI artifacts hoặc archive không?
- Ai là data owner có quyền giải phóng hold?

Khi có hold, tạm dừng deletion trong phạm vi dữ liệu liên quan và ghi rõ lý do. Việc hold phải có owner và thời điểm review; không để ngoại lệ trở thành lưu trữ vô hạn không kiểm soát.

## 14. Quy trình cleanup an toàn

Một cleanup có thể thực hiện theo các bước sau:

### Bước 1: lập inventory

Xuất danh sách Pact participants, versions, branches, tags, pacts và verification results trong phạm vi service. Thu thập thêm deployment inventory và SCC artifact coordinates từ hệ thống liên quan.

### Bước 2: xác định owner và dependency

Gán owner cho provider, từng consumer và artifact. Liệt kê các pipeline/release branch có thể còn dùng dữ liệu.

### Bước 3: phân loại trạng thái

Đánh dấu active, deprecated, retired hoặc archived theo policy nội bộ. Lưu lý do và evidence cho mỗi quyết định.

### Bước 4: thông báo và chờ migration

Thông báo consumer owners, ngày deprecation, ngày retire và cách chuyển đổi. Không xóa trong thời gian migration window.

### Bước 5: kiểm tra lần cuối

Xác nhận deployment inventory, can-i-deploy context, branch/tag selectors, CI references và artifact resolution. Yêu cầu owner xác nhận không còn consumer được hỗ trợ phụ thuộc.

### Bước 6: kiểm tra retention và hold

Xác nhận retention period đã kết thúc, không có legal hold/incident và backup/export đã hoàn tất nếu policy yêu cầu.

### Bước 7: phê duyệt

Yêu cầu provider owner và data/platform owner phê duyệt phạm vi xóa. Với participant dùng chung hoặc artifact có nhiều consumer, cần thêm owner của các bên phụ thuộc.

### Bước 8: xóa theo phạm vi nhỏ nhất

Xóa đúng record/artifact đã phê duyệt. Thực hiện theo từng nhóm nhỏ, quan sát lỗi và dừng nếu có dấu hiệu consumer pipeline bị ảnh hưởng.

### Bước 9: xác minh sau cleanup

- Kiểm tra các participant/versions còn lại.
- Chạy truy vấn compatibility cần thiết.
- Kiểm tra consumer builds không còn resolve artifact đã xóa.
- Xác nhận deployment records/audit evidence được giữ đúng policy.
- Ghi lại kết quả và người thực hiện.

### Bước 10: cập nhật inventory

Đóng ticket cleanup, lưu phạm vi, thời điểm, phê duyệt, công cụ/version đã dùng và bằng chứng xác minh.

~~~mermaid
flowchart TD
    A["Inventory dữ liệu"] --> B["Xác định owner và consumer"]
    B --> C["Deprecate và thông báo"]
    C --> D["Theo dõi migration"]
    D --> E{"Còn deployment hoặc consumer?"}
    E -->|Có| D
    E -->|Không| F["Kiểm tra retention và legal hold"]
    F --> G{"Đủ điều kiện xóa?"}
    G -->|Không| H["Archive/giữ lại và đặt ngày review"]
    G -->|Có| I["Phê duyệt phạm vi"]
    I --> J["Cleanup có kiểm soát"]
    J --> K["Verify và audit"]
~~~

## 15. Ví dụ thực tế: retire Pact của consumer cũ

Giả sử inventory-service có Pact với order-service v2 và v3. order-service v2 đã được thay bằng v3 nhưng một môi trường production phụ vẫn chạy phiên bản cũ.

### Tình trạng ban đầu

| Consumer version | Environment | Trạng thái |
|---|---|---|
| order-service 2.9.4 | production-region-b | Còn hoạt động |
| order-service 3.2.1 | production-region-a | Đã hoạt động |
| order-service 3.2.1 | staging | Đã hoạt động |

Không thể xóa Pact v2 chỉ vì production-region-a đã dùng v3. Consumer v2 vẫn được triển khai ở region-b.

### Kế hoạch

1. Provider công bố v2 deprecated và v3 là phiên bản thay thế.
2. Team Orders lập kế hoạch nâng region-b.
3. Pipeline tiếp tục verify Pact v2 trong migration window.
4. Sau rollout, deployment inventory xác nhận không còn order-service v2.
5. Team Orders xác nhận maintenance branch không còn cần stub v2.
6. Team Inventory kiểm tra can-i-deploy và verification records cho version mới.
7. Data owner xác nhận retention và audit requirements.
8. Pact v2 được archive hoặc xóa sau phê duyệt; stub artifact cũ được xử lý theo repository policy riêng.

Điểm cần nhớ: Pact Broker data và SCC stub artifacts có thể nằm ở hai hệ thống khác nhau. Hoàn tất cleanup ở Broker không tự động cleanup Maven repository, và ngược lại.

## 16. Ví dụ thực tế: xóa stub artifact SCC nhưng giữ source contract

Giả sử provider inventory-service publish:

~~~text
groupId: com.example.platform
artifactId: inventory-service
version: 1.8.0
classifier: stubs
~~~

Consumer checkout-service đã chuyển sang 2.0.0. Tuy nhiên, một maintenance branch của consumer vẫn build lại release 1.x và resolve stub 1.8.0.

Quyết định:

- Chưa xóa stub 1.8.0 trong khi maintenance branch còn được hỗ trợ.
- Giữ SCC contract source trong Git để có thể tái tạo artifact và điều tra.
- Đánh dấu 1.8.0 không dùng cho consumer mới theo policy.
- Khi maintenance branch kết thúc hỗ trợ và hết retention, xóa artifact theo quy trình của repository manager.
- Giữ release evidence theo audit policy.

Không dùng số lượt download bằng 0 trong một tuần làm bằng chứng đủ mạnh nếu artifact repository không ghi nhận cache hoặc build agents nội bộ.

## 17. Tự động hóa governance trong CI/CD

Cleanup an toàn cần dữ liệu đáng tin cậy. Pipeline có thể hỗ trợ governance bằng cách:

- Publish Pact và provider verification results với version/branch metadata nhất quán.
- Ghi nhận deployment/release records khi triển khai.
- Chạy can-i-deploy trước deployment theo environment selectors đúng.
- Xuất inventory participant/version/branch định kỳ.
- Phát hiện version hoặc branch không có owner.
- Cảnh báo consumer vẫn dùng contract đã deprecate.
- Phát hiện stub coordinates cũ còn trong build configuration.
- Tạo report candidate cleanup thay vì xóa tự động ngay.

### Chia cleanup thành hai giai đoạn

**Giai đoạn 1 — đề xuất:** job định kỳ tạo danh sách candidate dựa trên tuổi dữ liệu, branch state, deployment inventory và owner metadata. Job không xóa.

**Giai đoạn 2 — thực thi:** sau khi owner review và phê duyệt, job chỉ xóa các IDs/coordinates đã được duyệt. Kết quả được lưu vào audit log.

Đối với production Broker và artifact repositories, tránh tự động xóa dựa duy nhất trên last-updated timestamp. Một consumer cũ có thể không publish thường xuyên nhưng vẫn đang chạy.

### Policy example

~~~yaml
contractLifecycle:
  owner: inventory-platform
  deprecation:
    notifyConsumers: true
    requireMigrationEvidence: true
  retirement:
    requireNoActiveDeployments: true
    requireOwnerApproval: true
  deletion:
    requireRetentionExpired: true
    requireNoLegalHold: true
    requireBackupOrArchive: true
    executeMode: approval-required
~~~

Đây là ví dụ policy do nhóm tự định nghĩa, không phải cấu hình native của Pact Broker hoặc Spring Cloud Contract. Cần chuyển các điều kiện thành checks phù hợp với hệ thống inventory và quyền hạn thực tế.

## 18. Backup, archive và khả năng phục hồi

Trước khi xóa dữ liệu có giá trị lịch sử, xác định cách khôi phục:

- Pact Broker database backup có được kiểm tra restore không?
- Pact documents có thể export theo API/tooling đang dùng không?
- Stub artifacts có bản sao immutable trong archive repository không?
- Git source contracts có được mirror/backup không?
- CI reports có retention riêng không?
- Backup có mã hóa và giới hạn quyền truy cập không?

Backup chỉ có giá trị khi có thể restore. Định kỳ kiểm tra khả năng phục hồi trên môi trường tách biệt và xác nhận metadata relationships còn nguyên.

Archive nên có index để tìm:

- Consumer/provider.
- Pact version hoặc artifact GAVC.
- Commit/build reference.
- Ngày archive.
- Lý do retire.
- Owner và ticket phê duyệt.
- Vị trí lưu trữ và retention expiry.

Không để archive trở thành một kho không có owner, không có index và không có ngày review.

## 19. Audit trail và quyền thực hiện

Deletion cần được truy vết. Audit record tối thiểu nên ghi:

| Trường | Mục đích |
|---|---|
| Request/ticket ID | Liên kết yêu cầu |
| Object identifiers | Participant, version, Pact hoặc GAVC |
| Reason | Vì sao cần xóa |
| Evidence | Inventory/deployment/owner confirmations |
| Approvers | Người phê duyệt |
| Operator/service identity | Ai hoặc job nào thực hiện |
| Timestamp | Khi nào thực hiện |
| Tool/version | Broker CLI/API hoặc repository manager version |
| Result | Thành công, thất bại hoặc một phần |
| Recovery reference | Backup/archive liên quan |

Phân tách quyền đề xuất cleanup và quyền thực hiện deletion. Service account tự động nên chỉ có quyền tối thiểu cho phạm vi cần thiết. Không dùng tài khoản admin dùng chung nếu có thể xác định identity của người/job.

## 20. Những lỗi quản trị thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Xóa Pact ngay khi consumer đổi branch | Consumer release cũ có thể còn chạy | Kiểm deployment inventory và maintenance branches |
| Coi không publish gần đây là không còn sử dụng | Consumer ít release vẫn bị ảnh hưởng | Dùng nhiều nguồn evidence |
| Xóa participant thay vì một version | Ảnh hưởng nhiều Pact liên quan | Chọn phạm vi nhỏ nhất |
| Xóa verification history khi deprecate | Mất bằng chứng release/incident | Retain hoặc archive theo policy |
| Xóa branch metadata đang dùng làm selector | Pipeline không tìm được version phù hợp | Kiểm selectors và deployment workflows |
| Xóa SCC stub trước khi consumer migration | Consumer builds fail | Tìm GAVC trong downstream repositories |
| Xóa source contract cùng stub artifact | Mất khả năng tái tạo và điều tra | Quản lý source và artifact riêng |
| Giữ snapshot mutable vô thời hạn | Build khó tái lập | Pin release artifacts và đặt snapshot retention |
| Cleanup theo timestamp đơn lẻ | Xóa nhầm dữ liệu còn hoạt động | Kết hợp owner/deployment evidence |
| Không backup hoặc audit | Khó phục hồi và giải trình | Backup, approval và audit trail |
| Xóa trong lúc có incident/legal hold | Mất bằng chứng cần thiết | Kiểm tra hold trước deletion |

## 21. Checklist trước khi retire và xóa dữ liệu

### Trước deprecation

- [ ] Đã xác định owner của provider và từng consumer.
- [ ] Có inventory các participant versions và deployments.
- [ ] Có phiên bản thay thế và migration guide.
- [ ] Đã đánh giá breaking changes.
- [ ] Có ngày thông báo, ngày retire dự kiến và thời gian migration.
- [ ] Đã xác định cách chặn consumer mới dùng contract cũ.

### Trước retirement

- [ ] Không còn deployment đang hoạt động phụ thuộc contract cũ trong phạm vi hỗ trợ.
- [ ] Maintenance/release branches đã được kiểm tra.
- [ ] Consumer owners đã xác nhận migration.
- [ ] Pact Broker deployment/release records đã được đối chiếu nếu có.
- [ ] can-i-deploy được dùng đúng selectors/environment, như một bằng chứng bổ sung.
- [ ] Không còn CI pipeline cần stub artifact cũ.
- [ ] Đã xử lý các consumer không có owner theo governance process.

### Trước deletion

- [ ] Đã phân biệt Pact, participant version, branch/tag, verification result và stub artifact.
- [ ] Phạm vi xóa nhỏ nhất đã được xác định.
- [ ] Retention period đã hết.
- [ ] Không có legal hold hoặc incident đang mở.
- [ ] Backup/archive đã hoàn tất và có thể truy xuất.
- [ ] Provider, consumer và data owners đã phê duyệt.
- [ ] Đã kiểm tra tài liệu đúng version của Broker/CLI/repository manager.
- [ ] Preview/dry-run đã được xem xét nếu công cụ hỗ trợ.
- [ ] Có audit record và kế hoạch xác minh sau cleanup.

### Sau deletion

- [ ] Đã xác nhận đúng dữ liệu được xóa.
- [ ] Các Pact/version còn lại vẫn truy vấn được.
- [ ] Consumer builds không còn tham chiếu artifact đã xóa.
- [ ] Compatibility/deployment gates vẫn hoạt động.
- [ ] Audit trail và backup reference được lưu.
- [ ] Inventory và ticket được cập nhật.

## 22. Bài tập thực hành: lập kế hoạch retire một contract cũ

**Bối cảnh:** payment-service thay event PaymentAuthorized v1 bằng PaymentAuthorized v2. Các consumer gồm order-service, billing-service và notification-service. Provider publish Pact Broker data; stub artifacts của SCC được publish vào Maven repository.

Thông tin inventory:

| Consumer | Production version | Trạng thái migration |
|---|---|---|
| order-service | 6.2.0 | Đã dùng v2 |
| billing-service | 4.8.1 | Đang dùng v1 |
| notification-service | 3.5.0 | Đã dùng v2 |

Billing-service có maintenance branch 4.x còn được hỗ trợ. Một pipeline cũ vẫn resolve SCC stub artifact version 1.4.0.

### Yêu cầu

1. Xác định vì sao chưa thể xóa Pact v1.
2. Liệt kê owner/evidence cần thu thập từ billing-service.
3. Đề xuất deprecation notice và migration window.
4. Xác định cách dùng deployment records và can-i-deploy trong quyết định.
5. Tìm các pipeline còn resolve stub 1.4.0.
6. Phân biệt dữ liệu cần archive với dữ liệu có thể xóa sau retention.
7. Đề xuất approvals và audit fields.
8. Mô tả bước kiểm tra sau khi cleanup.

### Sản phẩm cần nộp

- Bảng inventory consumer/version/environment.
- Kế hoạch deprecation và mốc retire.
- Danh sách Pact Broker objects và SCC GAVC bị ảnh hưởng.
- Điều kiện go/no-go trước deletion.
- Checklist xác minh và audit record.

Không đưa ra quyết định xóa chỉ dựa trên số lượng publish hoặc download. Bằng chứng quan trọng là không còn deployment/maintenance workflow được hỗ trợ phụ thuộc vào dữ liệu đó.

## 23. Tổng kết

Quản lý vòng đời hợp đồng là quá trình có kiểm soát từ draft, active, deprecated, retired, archived đến deleted. Các trạng thái này là quy ước governance; công cụ lưu trữ chỉ cung cấp một phần metadata và bằng chứng. Nhóm phải kết hợp Pact Broker records, deployment inventory, consumer owners, CI references và artifact repository data để biết contract nào thực sự không còn được dùng.

Trước khi xóa Pact hoặc SCC stub, cần chứng minh consumer cũ đã ngừng sử dụng trong mọi environment và maintenance branch thuộc phạm vi hỗ trợ. can-i-deploy hỗ trợ kiểm tra compatibility cho selectors/environment được chỉ định, nhưng không thay thế inventory và xác nhận owner. Pact files, participant versions, branch/tag metadata, verification history, deployment records và stub artifacts có phạm vi ảnh hưởng khác nhau; hãy xóa đúng đối tượng nhỏ nhất sau khi deprecation window, retention, backup và approvals hoàn tất.

Một quy trình tốt tạo inventory, thông báo deprecation, theo dõi migration, xác minh không còn dependency, kiểm tra legal hold, phê duyệt, cleanup từng phạm vi nhỏ và lưu audit trail. Giữ source contracts và bằng chứng lịch sử theo chính sách giúp tổ chức có thể giải thích quyết định triển khai trước đây, tái tạo stub khi cần và điều tra sự cố mà không giữ vô hạn mọi dữ liệu vận hành.
