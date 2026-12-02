# Privacy acceptance criteria

## 1. Privacy acceptance criteria là gì?

**Privacy acceptance criteria (tiêu chí nghiệm thu quyền riêng tư)** là tập điều kiện **cụ thể, có thể kiểm tra và có bằng chứng** mà một chức năng, dịch vụ, luồng dữ liệu hoặc bản phát hành phải đáp ứng trước khi được coi là phù hợp với yêu cầu bảo vệ dữ liệu cá nhân đã xác định. Các tiêu chí trả lời câu hỏi: **Khi nào nhóm phát triển có đủ cơ sở để kết luận tính năng đã triển khai đúng yêu cầu quyền riêng tư?**

Ví dụ, yêu cầu “ứng dụng tôn trọng quyền riêng tư” quá chung để nghiệm thu. Một tiêu chí rõ hơn là: “Khi tài khoản thử chưa bật phân tích tùy chọn, thao tác mở màn hình không tạo và không gửi sự kiện phân tích tới SDK; bằng chứng gồm cấu hình SDK, kết quả quan sát network và bản ghi đầu nhận”. Tiêu chí đó chỉ ra **điều kiện đầu vào, hành vi cần kiểm, kết quả mong đợi và bằng chứng**.

Trong chương **Kiểm thử và xác minh** của module **SECURITY_DATA_PROTECTION_PRIVACY**, tiêu chí nghiệm thu giúp đưa **Privacy by Design** vào quy trình phát triển và vận hành. Nó phải bao quát vòng đời dữ liệu cá nhân: xác định mục đích, thu thập tối thiểu, thông báo minh bạch và quyền chủ thể dữ liệu, kiểm soát truy cập/chia sẻ, lưu giữ, xóa, giám sát và đánh giá tác động quyền riêng tư theo bối cảnh áp dụng.

Sau bài học, người học có thể:

1. Chuyển yêu cầu quyền riêng tư từ chính sách hoặc thiết kế thành **điều kiện nghiệm thu có thể kiểm chứng**.
2. Phân biệt **acceptance criterion**, **test case**, **bằng chứng**, **rủi ro còn lại** và quyết định cho phép phát hành.
3. Viết tiêu chí ở dạng **Given–When–Then** cho cả luồng hợp lệ lẫn luồng bị từ chối, mất kết nối và lỗi.
4. Xây ma trận liên kết **mục đích → dữ liệu → chính sách → kiểm soát → test → bằng chứng → owner**.
5. Đánh giá các nhóm kiểm soát trọng yếu: minimization, consent, quyền truy cập, API/search, log, SDK, retention/deletion, quyền dữ liệu và chia sẻ bên thứ ba.
6. Xác định **release gate**, cách xử lý ngoại lệ và kiểm tra lại sau thay đổi mà không tuyên bố an toàn tuyệt đối từ vài test đơn lẻ.

## 2. Tiêu chí nghiệm thu khác yêu cầu, test case và kết luận tuân thủ

| Khái niệm | Câu hỏi chính | Ví dụ minh họa |
| --- | --- | --- |
| **Yêu cầu quyền riêng tư** | Điều gì phải được bảo vệ hoặc thực hiện? | Chỉ thu thập dữ liệu thực sự cần cho đặt lịch. |
| **Acceptance criterion** | Có thể quan sát điều gì để quyết định yêu cầu đã đạt? | Payload đặt lịch không có vị trí GPS, danh bạ và ngày sinh khi chúng không phục vụ mục đích. |
| **Test case** | Kiểm tra theo những bước và dữ liệu cụ thể nào? | Tạo yêu cầu bằng tài khoản test, chặn lưu lượng được phép, xem request tới backend và SDK. |
| **Test evidence** | Có bằng chứng gì về kết quả thực tế? | Kết quả schema check, request mẫu đã biên tập, test report, phiên bản build. |
| **Residual risk** | Rủi ro nào vẫn tồn tại sau khi đạt những tiêu chí đã kiểm? | SDK khác có thể cập nhật hành vi auto-collection trong phiên bản mới. |
| **Release decision** | Ai chấp thuận phát hành, căn cứ nào và còn điều kiện nào? | Owner xác nhận các tiêu chí bắt buộc đạt, mọi ngoại lệ đã được phê duyệt theo quy trình. |
| **Đánh giá tuân thủ pháp luật** | Nghĩa vụ và ngoại lệ theo quy định áp dụng được đáp ứng đến đâu? | Bộ phận chuyên trách rà soát căn cứ xử lý, thông báo, quyền dữ liệu và các yêu cầu thị trường. |

**Vượt qua test kỹ thuật không tự động chứng minh tuân thủ mọi quy định pháp luật.** Mốc thời gian thực hiện quyền, loại dữ liệu phải lưu, yêu cầu consent hoặc tiêu chuẩn đánh giá tác động có thể khác nhau theo quốc gia, ngành, độ tuổi, mục đích và vai trò của tổ chức. Acceptance criteria phải được thiết kế **từ chính sách đã được xác định và phê duyệt**, không lấy một giá trị pháp lý giả định rồi áp dụng toàn bộ sản phẩm.

## 3. Đặc tính của một tiêu chí nghiệm thu tốt

Một privacy acceptance criterion tốt nên có:

- **Mục đích cụ thể:** nêu vì sao một dữ liệu hoặc hành vi được phép/không được phép.
- **Phạm vi rõ ràng:** tính năng, service, môi trường, tenant, vai trò, kênh giao diện, API, SDK, export và các nơi nhận dữ liệu nào nằm trong phạm vi.
- **Điều kiện có thể tái hiện:** trạng thái tài khoản, lựa chọn của người dùng, tuổi/nhóm quyền giả lập, lỗi mạng, dữ liệu đầu vào và cấu hình liên quan.
- **Kết quả quan sát được:** dữ liệu nào có hoặc không xuất hiện, quyền nào được chặn, hệ thống nào xử lý yêu cầu, trạng thái nào được lưu.
- **Tiêu chí đạt/không đạt:** không chỉ “đã xem xét”; nếu có ngưỡng đo được, nó phải có nguồn chính sách và đơn vị đo.
- **Bằng chứng và trách nhiệm:** cần log kiểm thử đã giảm dữ liệu, report, cấu hình, người kiểm và phiên bản bản build.
- **Trường hợp phủ định:** thử người không có quyền, trạng thái chưa đồng ý, token hết hạn, request bị sửa hoặc một bản sao không mong đợi.
- **Liên kết rủi ro:** chỉ ra mối đe dọa hoặc tác động quyền riêng tư mà tiêu chí ngăn ngừa hay giảm nhẹ.

So sánh:

| Tiêu chí yếu | Tiêu chí có thể kiểm chứng |
| --- | --- |
| “Ứng dụng bảo vệ PII tốt.” | “API hồ sơ chỉ trả các trường được allowlist theo vai trò; test với user thuộc tenant khác không nhận hồ sơ hoặc metadata xác nhận sự hiện diện ngoài quyền.” |
| “Không thu thập dữ liệu quá mức.” | “Luồng đặt lịch với dữ liệu thử chỉ gửi trường trong data contract đã duyệt; gateway, event bus và SDK không tự bổ sung location, contact list hoặc nội dung form ngoài mục đích.” |
| “Người dùng có thể từ chối.” | “Khi analytics tùy chọn bị từ chối, không tạo hoặc gửi event analytics ở cold start, foreground, background hay khi queue offline được phát lại.” |
| “Dữ liệu sẽ được xóa.” | “Yêu cầu xóa hợp lệ được xử lý trên các kho đã kiểm kê trong thời hạn do chính sách quy định; bản ghi còn phải lưu có lý do, quyền truy cập và thời hạn riêng; kết quả được đối soát.” |
| “Log đã an toàn.” | “Không ghi password, token, cookie, request body nhạy cảm vào application log, collector, APM và export trong các kịch bản được kiểm; chỉ lưu request ID và mã lỗi chuẩn hóa.” |

**Chú ý:** Một tiêu chí như “không được có dữ liệu nhạy cảm trong mọi log ở mọi thời điểm” có thể là mục tiêu thiết kế phù hợp, nhưng vài lần lấy mẫu không chứng minh được khẳng định tuyệt đối. Hãy quy định **kiểm soát tại nguồn**, phép kiểm schema tự động, thử nghiệm nhiều đường dữ liệu và cơ chế giám sát thay đổi để có bằng chứng mạnh hơn.

## 4. Xây tiêu chí theo luồng dữ liệu và mô hình rủi ro

Không nên bắt đầu từ danh sách checkbox có sẵn mà chưa biết tính năng xử lý dữ liệu nào. Trình tự phù hợp là:

~~~mermaid
flowchart TD
    A[Xác định tính năng và mục đích xử lý] --> B[Kiểm kê dữ liệu và đường đi]
    B --> C[Xác định chủ thể, người nhận, vai trò và rủi ro]
    C --> D[Đối chiếu chính sách và nghĩa vụ áp dụng]
    D --> E[Chọn kiểm soát thiết kế có chủ sở hữu]
    E --> F[Viết acceptance criteria có kết quả quan sát]
    F --> G[Định nghĩa test, dữ liệu thử và bằng chứng]
    G --> H{Đạt điều kiện nghiệm thu?}
    H -- Không --> I[Sửa, đánh giá ngoại lệ hoặc chặn release]
    I --> F
    H -- Có --> J[Xác nhận release gate và kế hoạch giám sát]
    J --> K[Kiểm tra lại khi thay đổi hoặc có sự cố]
~~~

### 4.1. Mô hình hóa một luồng dữ liệu

Với mỗi luồng, mô tả:

1. **Data subject:** người dùng, nhân viên, trẻ em hoặc nhóm cá nhân liên quan.
2. **Purpose:** đặt lịch, vận hành hệ thống, xác thực, phân tích sản phẩm hoặc mục đích khác.
3. **Data elements:** trường thu thập, trường suy ra, ID, metadata, log và nội dung tự do.
4. **Source:** form, mobile SDK, API, thiết bị, tổ chức đối tác hoặc dữ liệu có sẵn.
5. **Transformations:** chuẩn hóa, mask, tokenization, aggregation, scoring, profiling.
6. **Destinations:** cơ sở dữ liệu, search index, event bus, APM, data warehouse, vendor và bản xuất.
7. **Authorization:** vai trò, tenant, quyền theo trường, mục đích, trạng thái đồng ý khi có yêu cầu.
8. **Retention/deletion:** mốc tính thời hạn, nơi lưu, backup/archive, trường hợp giữ hợp lệ.
9. **Rights and notification:** cách thông tin cho chủ thể dữ liệu và xử lý yêu cầu hợp lệ.

Nếu chưa lập được bản đồ luồng dữ liệu, acceptance criteria dễ chỉ kiểm frontend mà bỏ qua bản sao ở log, queue hoặc đối tác.

### 4.2. Lưu traceability để phát hiện lỗ hổng

| Risk ID | Mục đích và dữ liệu | Control ID | AC ID | Test ID | Evidence ID |
| --- | --- | --- | --- | --- | --- |
| R-01 | Thu thập contact list ngoài mục đích đặt lịch | C-MIN-01: allowlist payload | AC-MIN-01 | T-MIN-01 | EV-SCHEMA-01 |
| R-02 | Analytics chạy khi chưa có lựa chọn hợp lệ | C-CONS-01: purpose gate | AC-CONS-01 | T-CONS-01 | EV-NET-02 |
| R-03 | Người thuộc tenant khác thấy hồ sơ | C-AUTH-01: scope từ server | AC-AUTH-01 | T-AUTH-01 | EV-API-03 |
| R-04 | Dữ liệu cá nhân tồn tại trong log debug | C-LOG-01: logging allowlist | AC-LOG-01 | T-LOG-01 | EV-LOG-04 |
| R-05 | Bản xuất ở vendor tồn tại quá mục đích | C-LIFE-01: inventory và retention | AC-LIFE-01 | T-LIFE-01 | EV-LIFE-05 |

Các ID chỉ minh họa. Một yêu cầu có thể cần nhiều test, và một test có thể phục vụ nhiều tiêu chí. Ma trận giúp nhận ra mục tiêu đã có chính sách nhưng **chưa có kiểm soát**, đã có kiểm soát nhưng **chưa có test**, hoặc đã test nhưng **thiếu chứng cứ**.

## 5. Ví dụ xuyên suốt: ứng dụng đặt lịch giả lập

Xét hệ thống **CareSchedule**, ứng dụng đặt lịch tư vấn hư cấu. Người dùng tạo tài khoản để chọn lịch, nhận thông báo xác nhận và có thể **tùy chọn bật thống kê sử dụng**. Nhân viên hỗ trợ chỉ được xem lịch mà họ có thẩm quyền; nhóm phân tích sản phẩm chỉ cần số liệu tổng hợp.

**Đặc tả giả định để học tập:**

- Chức năng đặt lịch cần **mã tài khoản**, thời điểm dự kiến và một kênh liên hệ phù hợp.
- Không cần vị trí GPS, danh bạ điện thoại, ảnh giấy tờ hoặc toàn bộ lịch sử sức khỏe để đặt lịch thông thường.
- Analytics sản phẩm là mục đích tùy chọn **được tổ chức xác định dựa trên consent phù hợp trong ví dụ này**; trạng thái ban đầu không cho phép.
- Nhân viên hỗ trợ có quyền theo nhóm, không được tìm hoặc xuất toàn bộ lịch từ các nhóm khác.
- Dữ liệu phải có thời hạn lưu theo chính sách đã phê duyệt; ví dụ không tự đặt một thời hạn luật định chung cho các thị trường.

Mọi người, tài khoản và thông tin trong các ví dụ đều là **dữ liệu giả lập**. Đây không phải khẳng định về một hệ thống hoặc pháp luật cụ thể.

### 5.1. Danh sách mẫu các tiêu chí cấp tính năng

| ID | Điều kiện nghiệm thu | Kết quả quan sát để đạt |
| --- | --- | --- |
| **AC-MIN-01** | Luồng tạo lịch chỉ thu những trường phục vụ mục đích đã xác định | Payload, bản ghi và event không có trường ngoài danh mục cho phép. |
| **AC-TRANS-01** | Thông báo cung cấp thông tin cần thiết trước khi xử lý theo cách áp dụng | Tài khoản thử thấy nội dung/phiên bản đúng; đường dẫn quyền riêng tư hoạt động. |
| **AC-CONS-01** | Analytics tùy chọn không chạy trước lựa chọn hợp lệ | Không gửi event hoặc ID analytics tới đích tùy chọn khi chưa cho phép. |
| **AC-CONS-02** | Rút lại lựa chọn được áp dụng xuyên luồng | Dừng gửi mới; queue và đường nhận xử lý theo chính sách, có bằng chứng. |
| **AC-AUTH-01** | Không thể đọc dữ liệu của tenant/nhóm khác | API, search, export và thống kê không làm lộ dữ liệu ngoài scope. |
| **AC-FIELD-01** | Trường nhạy cảm chỉ xuất hiện theo quyền riêng | Không bị lộ qua JSON, filter, sort, facet, gợi ý hoặc lỗi. |
| **AC-LOG-01** | Telemetry và log không ghi secret/PII ngoài mục đích | Đối chiếu logger, collector, APM và đích lưu trên các kịch bản thử. |
| **AC-LIFE-01** | Retention và deletion áp dụng đến các nơi lưu đã kiểm kê | Có bằng chứng chính sách và kết quả xử lý trên nguồn, bản sao và vendor tương ứng. |
| **AC-RIGHTS-01** | Yêu cầu quyền dữ liệu hợp lệ được xử lý theo quy trình | Có xác minh người yêu cầu, trạng thái, quyết định và bằng chứng hoàn tất. |
| **AC-SHARE-01** | Chỉ chia sẻ tập dữ liệu và bên nhận đã được phê duyệt | Export/SDK không gửi thêm trường hoặc nơi nhận ngoài data contract. |

Các AC trên còn cần được **cụ thể hóa theo endpoint, người dùng, môi trường, policy version và test data** để thực sự nghiệm thu; bảng đóng vai trò xương sống của traceability.

## 6. Viết tiêu chí theo Given–When–Then

Cú pháp **Given–When–Then** mô tả trạng thái đầu vào, hành động và kết quả quan sát. Một tiêu chí tốt có cả **happy path** và **negative path**. Với quyền riêng tư, negative path thường là nơi phát hiện lỗi nghiêm trọng: người dùng không có quyền, không đồng ý, đối tượng không tồn tại, mạng gián đoạn hoặc quyền vừa bị thu hồi.

### 6.1. Data minimization — chỉ cho phép trường cần thiết

~~~gherkin
Feature: Thu thập tối thiểu khi đặt lịch
  Scenario: Payload không chứa trường ngoài data contract
    Given một tài khoản thử hợp lệ trong CareSchedule
    And data contract của đặt lịch chỉ cho phép account_ref, slot_ref, contact_channel
    When tài khoản gửi yêu cầu đặt lịch với dữ liệu thử hợp lệ
    Then API chỉ nhận và lưu các trường phục vụ mục đích đã định nghĩa
    And event bus và công cụ giám sát không tự bổ sung vị trí, danh bạ hay ngày sinh
    And kiểm tra schema và bản ghi thử ở các nơi nhận đạt kết quả đã định

  Scenario: Client gửi thêm trường ngoài phạm vi
    Given cùng tài khoản thử và hợp đồng dữ liệu
    When request được thêm location_gps và contacts_dump
    Then API từ chối trường không cho phép hoặc loại bỏ chúng theo thiết kế đã duyệt
    And không lưu hoặc forward các giá trị đó tới log, queue, SDK hay kho phân tích
~~~

**Điểm cần quyết định:** API chọn **reject** hay **strip** trường ngoài danh sách phải được quy định trước; không ghi tiêu chí mập mờ cho phép cả hai nếu chúng tạo hệ quả an ninh, kiểm toán hoặc tương thích API khác nhau. Khi reject, log lỗi không được in nguyên payload nhạy cảm.

### 6.2. Consent — không có trạng thái hợp lệ thì không xử lý mục đích tùy chọn

~~~gherkin
Feature: Phân tích sản phẩm tùy chọn
  Scenario: Chưa có consent hợp lệ
    Given tài khoản thử có analytics_preference là UNKNOWN
    And SDK được cấu hình không tự thu thập mục đích này trước lựa chọn hợp lệ
    When ứng dụng khởi động lạnh và mở màn hình đặt lịch
    Then không có sự kiện analytics tùy chọn được gửi hoặc lưu chờ gửi
    And chức năng đặt lịch thiết yếu tiếp tục hoạt động theo căn cứ xử lý của nó

  Scenario: Rút lại consent khi thiết bị offline
    Given tài khoản thử từng cho phép analytics và có sự kiện tùy chọn trong queue
    When người dùng rút lại consent và thiết bị sau đó kết nối lại
    Then client không gửi tiếp các sự kiện bị chặn theo chính sách rút lại
    And server xác minh trạng thái tin cậy trước khi tiếp nhận batch
    And bằng chứng xác nhận kết quả ở client, collector và nơi nhận trong phạm vi kiểm
~~~

Đây là ví dụ cho **một mục đích đã được chính sách xác định dựa vào consent**. Không áp dụng mệnh đề này cho mọi loại log an ninh hay hoạt động thiết yếu nếu chúng có căn cứ xử lý khác được quản trị phù hợp. Với mỗi mục đích, tiêu chí phải ghi rõ thời điểm có hiệu lực, cách xử lý dữ liệu đã thu, trạng thái SDK và queue offline.

### 6.3. Access control — giới hạn trên toàn bộ phép tính

~~~gherkin
Feature: Bảo vệ dữ liệu giữa các tenant
  Scenario: Truy cập bản ghi ngoài tenant
    Given user-A chỉ có quyền trong tenant-A
    And ticket-B chỉ thuộc tenant-B
    When user-A gọi API đọc, search hoặc export với ticket-B
    Then không có dữ liệu ticket-B được trả về
    And total, facet, autocomplete và thông báo lỗi không tiết lộ tài nguyên ngoài quyền
    And không có tác dụng phụ hoặc bản xuất nằm ngoài phạm vi được cấp

  Scenario: Quyền bị thu hồi sau khi cache đã có dữ liệu
    Given user-A từng được phép xem ticket-X
    And kết quả tìm kiếm của ticket-X đã được cache
    When quyền của user-A bị thu hồi
    Then request tiếp theo tuân theo quyền hiện hành
    And cache và index không phục vụ dữ liệu bị cấm theo chính sách thu hồi
~~~

**Không đủ** chỉ loại các hàng ngoài quyền khỏi mảng items: total, score, facets, gợi ý, cursor, lỗi và cache cũng có thể làm lộ sự hiện diện hoặc thuộc tính.

### 6.4. Quyền chủ thể dữ liệu — test cả người yêu cầu không hợp lệ

~~~gherkin
Feature: Xử lý yêu cầu truy cập dữ liệu
  Scenario: Yêu cầu hợp lệ trong phạm vi quyền
    Given chủ thể dữ liệu thử đã xác minh theo quy trình được duyệt
    When họ yêu cầu bản sao dữ liệu thuộc phạm vi được cung cấp theo chính sách
    Then hệ thống ghi nhận mã yêu cầu và thời điểm tiếp nhận
    And chỉ tổng hợp dữ liệu từ nguồn thuộc phạm vi đã được phê duyệt
    And kết quả được cung cấp an toàn trong thời hạn của chính sách áp dụng
    And có chứng cứ về xử lý và trạng thái của từng nguồn liên quan

  Scenario: Người không có quyền yêu cầu dữ liệu của người khác
    Given requester-A không đại diện hợp lệ cho user-B
    When requester-A yêu cầu bản sao hồ sơ của user-B
    Then hệ thống không tiết lộ nội dung hoặc xác nhận ngoài phạm vi được phép
    And lưu audit tối thiểu phục vụ xử lý trường hợp này
~~~

Không đưa một số ngày giải quyết yêu cầu vào acceptance criteria nếu chưa có **nguồn chính sách và luật áp dụng**. Có thể tham chiếu **rights_policy_version** và **deadline_rule_id** trong hệ thống kiểm thử, sau đó xác minh thời hạn theo quy tắc đúng với từng yêu cầu.

## 7. Bộ tiêu chí theo vòng đời dữ liệu cá nhân

### 7.1. Trước khi thu thập: mục đích và minh bạch

**Tiêu chí cần xem xét:**

- Mỗi trường dữ liệu có **purpose ID**, mô tả sử dụng và chủ sở hữu; trường chưa có mục đích không được đưa vào sản phẩm chỉ vì thuận tiện.
- Thông báo phù hợp với **thực tế xử lý**, kể cả telemetry, SDK, bên nhận, thời hạn lưu và quyền liên quan.
- Khi một xử lý cần sự lựa chọn của người dùng, giao diện cho phép thao tác thực sự, không bật mặc định trái chính sách và không dùng thiết kế gây nhầm lẫn.
- Khi mục đích hoặc bên nhận thay đổi quan trọng, hệ thống xác định được khi nào cần đánh giá/thông báo/lựa chọn mới; phiên bản thay đổi được quản lý.

**Bằng chứng:** danh mục trường, bản đồ luồng dữ liệu, màn hình thông báo và bản phát hành được kiểm, cấu hình lựa chọn, kết quả quan sát SDK/network và quyết định của owner.

### 7.2. Thu thập và lưu trữ: data minimization

- Server chỉ chấp nhận field và kiểu dữ liệu được cho phép; không nhận tùy ý object có metadata mới.
- Không ghi mật khẩu, OTP, token, nội dung nhạy cảm ngoài mục đích vào URL, log hoặc telemetry.
- Trường bắt buộc được phân biệt với trường tùy chọn; có kiểm thử luồng thiếu trường tùy chọn.
- Có biện pháp chống nhập dữ liệu tự do vào metadata, tag, error message hoặc sự kiện analytics ngoài chính sách.
- Khi cần giả danh hóa, cơ chế ánh xạ, vòng đời và khả năng liên kết được quản lý; **mã hash/token không tự động là dữ liệu vô danh**.

**Bằng chứng:** schema test, API contract, log/trace đã giảm dữ liệu, diff giữa payload dự kiến và payload thực nhận, cùng kết quả kiểm tra nơi lưu.

### 7.3. Sử dụng: hạn chế mục đích và quyền

- Mọi endpoint có kiểm tra **authentication** và **authorization** đúng đối tượng, trường dữ liệu, tenant và mục đích.
- Filter/search không cung cấp thông tin về bản ghi ngoài quyền qua total, facet, suggestion, sort hoặc khác biệt phản hồi có thể khai thác.
- Công việc nền, service account và truy vấn phân tích có quyền riêng, không mặc định dùng quyền quản trị toàn cục.
- Quyền không bị bỏ qua ở tầng cache, export, tìm kiếm semantic/vector hoặc API downstream.
- Các mục đích tùy chọn bị tắt hoặc rút lại không tiếp tục nhận dữ liệu qua SDK, queue hoặc pipeline.

**Bằng chứng:** test phân quyền nhiều vai trò, thử giữa tenant, trace đường đi request, kiểm tra cache và kết quả thử truy vấn phủ định.

### 7.4. Chia sẻ: bên nhận và giới hạn dữ liệu

- Danh sách exporter, webhook, SDK và vendor khớp với data flow đã được phê duyệt.
- Chỉ trường cần cho **mục đích được phép** được gửi; đường export không vượt phạm vi quyền của người gọi.
- Cấu hình của bên xử lý, vùng xử lý, phân quyền và retention được xác minh trong phạm vi có thể kiểm.
- Dữ liệu được chia sẻ có biện pháp bảo vệ khi truyền và cơ chế xử lý yêu cầu liên quan theo trách nhiệm của từng bên.
- Những đầu ra thống kê được đánh giá rủi ro suy diễn, nhất là nhóm nhỏ và nhiều truy vấn chồng lấn.

**Bằng chứng:** egress inventory, network destination, hợp đồng dữ liệu, test export, cấu hình nhà cung cấp và phê duyệt cần thiết.

### 7.5. Lưu giữ và xóa: không chỉ xóa bảng chính

- Có chính sách retention **theo loại dữ liệu và mục đích**, gồm sự kiện bắt đầu tính thời hạn.
- Quá trình hết hạn hoặc yêu cầu xóa hợp lệ được thực hiện tới các kho và bản sao **nằm trong phạm vi xử lý**, ví dụ DB, search index, cache, object storage, analytics, vendor và export.
- Backup và lưu trữ cần giữ hợp lệ có kiểm soát phục hồi, quyền đọc, quy trình hết hạn và cách áp dụng yêu cầu sau restore.
- Các trường hợp ngoại lệ vì bảo mật, điều tra hoặc nghĩa vụ pháp lý được ghi **lý do, quyền sử dụng hạn chế và thời hạn/điều kiện đánh giá lại**, không bị dùng để tiếp tục xử lý mục đích đã hết.
- Có bằng chứng đối soát, không chỉ thông điệp UI “xóa thành công”.

**Bằng chứng:** retention policy version, deletion job result, manifest nơi nhận, reconciliation report và test phục hồi/không hồi sinh dữ liệu bị xóa.

### 7.6. Giám sát và xử lý sự cố

- Các đường log, APM, error report và cảnh báo không tự ghi credential hoặc payload nhạy cảm ngoài mục đích.
- Thay đổi log level, thêm SDK hoặc exporter mới phải được kiểm tra và giám sát.
- Có quy trình ghi nhận sự cố dữ liệu cá nhân, bảo quản bằng chứng, phân quyền điều tra và timeline phân biệt **xảy ra – phát hiện – xác nhận – hành động**.
- Các quyết định thông báo và thời hạn được đánh giá theo **quy định và vai trò áp dụng**, không gắn một công thức pháp lý giả định cho mọi vụ việc.

**Bằng chứng:** kiểm thử log, schema, quyền dashboard/export, playbook ứng phó, thử bàn giấy (*tabletop exercise*) và tài liệu quyết định có quyền phù hợp.

## 8. Biên và trường hợp đặc biệt cần nghiệm thu

Một hệ thống có thể đạt khi người dùng thực hiện đúng luồng thông thường nhưng thất bại ngay khi xuất hiện **lỗi, chuyển trạng thái hoặc sử dụng sai quyền**. Vì vậy cần kiểm ít nhất những nhóm sau:

| Nhóm biên | Tình huống thử | Điều cần chứng minh |
| --- | --- | --- |
| **Chưa xác định trạng thái** | Consent UNKNOWN, người dùng chưa chọn, policy service tạm lỗi | Mục đích cần consent không tự động bật; dịch vụ thiết yếu được xử lý theo chính sách riêng. |
| **Đổi trạng thái** | Rút lại consent, đổi vai trò, thu hồi quyền, kết thúc hợp đồng | Luồng mới và bộ đệm không dùng trạng thái cũ ngoài phạm vi được phép. |
| **Offline và retry** | Mobile queue tích lũy event rồi mạng phục hồi | Không phát lại dữ liệu bị chặn; server kiểm lại trạng thái đáng tin cậy. |
| **Chia sẻ thiết bị** | Người A đăng xuất, người B đăng nhập | Không gắn sai telemetry hoặc cache cá nhân của A cho B. |
| **Đổi tenant** | Thay tenant ID trong request, filter hoặc cursor | Server chỉ dùng tenant được xác thực/ủy quyền; không lộ dữ liệu ngoài quyền. |
| **Nhóm nhỏ** | Báo cáo chỉ có một người; hai truy vấn khác nhau đúng một người | Không suy diễn thông tin cá nhân vượt chính sách thống kê. |
| **Lỗi hệ thống** | Exception, debug flag, trace sampling, network timeout | Log/SDK không ghi nguyên request body, secret hoặc thông tin riêng tư. |
| **Phục hồi dữ liệu** | Restore từ snapshot có bản ghi trước khi xóa | Dữ liệu đã xóa không được phục hồi thành bản hoạt động ngoài chính sách. |
| **Nâng cấp** | SDK, API schema, search mapping, feature flag mới | Không xuất hiện trường/đích nhận mới chưa được xét duyệt. |
| **Trẻ em và dữ liệu nhạy cảm** | Consent của người đại diện chưa xác minh hoặc hết hiệu lực | Luồng có điều kiện được chặn; xác minh thẩm quyền và quyền của trẻ theo chính sách. |
| **Yêu cầu gian lận** | Người A yêu cầu tải hoặc xóa hồ sơ của B | Không tiết lộ hoặc thay đổi dữ liệu B; có audit phù hợp. |

Các trường hợp này phải được đưa vào test fixture và điều kiện nghiệm thu của những tính năng liên quan. Không cần mọi tính năng đều có mọi ca thử, nhưng việc **loại trừ một loại rủi ro** cần có lý do được ghi nhận.

## 9. Tiêu chí riêng cho trẻ em, dữ liệu nhạy cảm và đánh giá tác động

Một sản phẩm xử lý dữ liệu trẻ em hoặc dữ liệu nhạy cảm cần acceptance criteria cho **độ tuổi/nhóm quyền, người có thẩm quyền, hạn chế chia sẻ và các dữ liệu đặc biệt**. Không giả định một mốc tuổi chung cho mọi quốc gia hay dịch vụ.

Ví dụ:

- **AC-CHILD-01:** Khi một mục đích theo chính sách phải có sự đồng ý của người đại diện đã xác minh, trạng thái **chưa rõ/chờ xác minh/đã rút lại** không cho phép mục đích đó xử lý dữ liệu.
- **AC-CHILD-02:** Người đại diện không còn thẩm quyền hoặc đang có tranh chấp không tự động được xem nội dung riêng tư của trẻ; yêu cầu được xử lý theo quy trình có thẩm quyền và điều kiện an toàn.
- **AC-SENS-01:** Các luồng phân tích và log không chứa chẩn đoán, nội dung riêng tư, vị trí chính xác hoặc trường nhạy cảm không phục vụ mục đích đã duyệt.
- **AC-DPIA-01:** Nếu đánh giá sơ bộ xác định xử lý thuộc phạm vi phải đánh giá tác động quyền riêng tư theo chính sách/quy định áp dụng, tính năng không đi qua release gate trước khi đánh giá và hành động bắt buộc được phê duyệt.

**Không nên dùng sự đồng ý để biện minh cho thu thập quá mức.** Ngay cả khi lựa chọn hợp lệ, các giới hạn về mục đích, dữ liệu tối thiểu, người nhận và bảo mật vẫn cần được nghiệm thu độc lập.

## 10. Bằng chứng nghiệm thu: chứng minh điều gì và bảo vệ ra sao?

Một tiêu chí không nên được đánh dấu **PASS** chỉ vì developer trả lời “đã sửa”. Cần xác định **kiểu bằng chứng**, phạm vi quan sát, người kiểm và mức tin cậy. Cũng không được tạo thêm rò rỉ bằng cách đưa thông tin cá nhân thật vào ảnh chụp hoặc báo cáo test.

| Loại bằng chứng | Dùng để xác minh | Giới hạn thường gặp |
| --- | --- | --- |
| **Test runner report** | Trường hợp Given–When–Then đạt/không đạt trên build cụ thể | Chỉ chứng minh các ca đã chạy, phụ thuộc fixture và môi trường. |
| **Schema/contract validation** | Field và kiểu dữ liệu được cho phép trong payload | Không tự chứng minh SDK hoặc kênh khác không thu thập. |
| **API response đã biên tập** | Quyền trên hàng/trường, trạng thái lỗi và endpoint | Có thể bỏ sót cache, export và các luồng nền. |
| **Network capture được phép với dữ liệu giả lập** | Đích nhận, thời điểm gửi, payload trong phạm vi quan sát | Có thể bỏ lỡ batch gửi muộn, TLS interception không được phép hoặc dữ liệu phía server. |
| **Cấu hình logger/SDK/vendor** | Auto-capture, field filtering, retention và exporter | Cấu hình không luôn phản ánh chính xác hành vi runtime. |
| **Log đối soát deletion** | Kho đã xử lý, thời gian, kết quả và ngoại lệ | Có thể không bao quát bản export ngoài hệ thống. |
| **Ảnh giao diện thử** | Thông báo, lựa chọn, luồng quyền và trạng thái hiển thị | UI đúng không chứng minh backend thực thi đúng. |
| **Biên bản phê duyệt và risk review** | Ai chấp nhận điều kiện và rủi ro còn lại | Không thay test kỹ thuật. |

### 10.1. Metadata nên gắn với bằng chứng

Một gói evidence tối thiểu nên gồm:

~~~json
{
  "acceptance_criterion_id": "AC-CONS-02",
  "test_case_id": "T-CONS-02",
  "result": "PASS",
  "build_id": "careschedule-test-2026-11",
  "environment": "controlled-test",
  "policy_version": "privacy-policy-example-v3",
  "test_data_set": "synthetic-fixture-01",
  "tested_at": "2026-11-30T03:00:00Z",
  "evidence_refs": ["EV-NET-02", "EV-BACKEND-02"],
  "reviewer_role": "privacy-test-reviewer",
  "limitations": "Chưa bao gồm SDK khác được bật qua remote configuration"
}
~~~

Đây là **dữ liệu giả lập**, không phải báo cáo kiểm thử thật. Nên ghi phiên bản ứng dụng, cấu hình feature flag, phiên bản SDK, điều kiện quyền và scope. Khi một tiêu chí chỉ kiểm được một phần, kết quả phải là **PARTIAL / NOT_VERIFIED** hoặc trạng thái tương đương theo quy trình, không giả làm PASS.

### 10.2. Dữ liệu thử và kiểm soát truy cập evidence

- Dùng **tài khoản giả lập, định danh thử và dữ liệu synthetic** để kiểm các đường đi.
- Không đưa mật khẩu, token, hồ sơ khách hàng thật hoặc dữ liệu trẻ em thật vào log kiểm thử, screenshot hoặc ticket.
- Lưu evidence trong nơi có phân quyền, thời hạn giữ, quy trình xóa và lịch sử truy cập phù hợp.
- Khi bắt buộc điều tra bản ghi production, làm trong phạm vi được phê duyệt và dùng bản trích đã giảm thiểu nội dung; không tải hàng loạt dữ liệu thật về môi trường phát triển cá nhân.
- Ghi rõ bằng chứng nào chỉ là **mẫu lấy từ một thời điểm**, không chứng minh mọi trạng thái liên tục.

## 11. Ví dụ kiểm tra tự động theo data contract

Đoạn TypeScript thuần sau là ví dụ minh họa một lớp validation đầu vào **trước khi ghi hoặc chuyển tiếp sự kiện analytics tùy chọn**. Nó thể hiện những thuộc tính có thể kiểm bằng unit test, không thay cho phân quyền, cấu hình SDK, audit và các kiểm tra end-to-end.

~~~typescript
type AnalyticsDecision = "UNKNOWN" | "DENIED" | "GRANTED" | "WITHDRAWN";

const allowedEventFields = new Set([
  "event_name",
  "screen",
  "duration_bucket",
  "schema_version",
]);

const allowedScreens = new Set(["HOME", "CALENDAR", "SETTINGS"]);
const allowedBuckets = new Set(["0-499ms", "500-999ms", "1000ms+"]);

type AnalyticsEvent = {
  event_name: string;
  screen: string;
  duration_bucket: string;
  schema_version: number;
};

function mayQueueOptionalAnalytics(
  decision: AnalyticsDecision,
  fields: Record<string, unknown>
): fields is AnalyticsEvent {
  // Mục đích minh họa này chỉ xử lý dựa trên consent còn hiệu lực.
  if (decision !== "GRANTED") return false;
  if (Object.keys(fields).some((key) => !allowedEventFields.has(key))) {
    return false;
  }
  if (fields.event_name !== "screen_rendered") return false;
  if (typeof fields.screen !== "string" ||
      !allowedScreens.has(fields.screen)) return false;
  if (typeof fields.duration_bucket !== "string" ||
      !allowedBuckets.has(fields.duration_bucket)) return false;
  return fields.schema_version === 1;
}

const safeEvent = {
  event_name: "screen_rendered",
  screen: "CALENDAR",
  duration_bucket: "500-999ms",
  schema_version: 1,
};

const unsafeEvent = {
  ...safeEvent,
  email: "synthetic@example.test",
};

console.assert(mayQueueOptionalAnalytics("UNKNOWN", safeEvent) === false);
console.assert(mayQueueOptionalAnalytics("DENIED", safeEvent) === false);
console.assert(mayQueueOptionalAnalytics("GRANTED", safeEvent) === true);
console.assert(mayQueueOptionalAnalytics("WITHDRAWN", safeEvent) === false);
console.assert(mayQueueOptionalAnalytics("GRANTED", unsafeEvent) === false);
~~~

**Giải thích và giới hạn:**

1. Việc từ chối trường **email** ở ví dụ là một tiêu chí cụ thể của schema analytics, không có nghĩa email bị cấm dùng cho mọi nghiệp vụ.
2. Danh sách trường phải được quản lý theo mục đích, không nới tùy ý chỉ vì analytics vendor hỗ trợ nhiều tham số.
3. Quyết định **GRANTED** phải đến từ trạng thái đáng tin cậy và còn hiệu lực, không chỉ là chuỗi do client tự khai.
4. Wrapper không ngăn một SDK tự thu thập dữ liệu trước khi hàm này được gọi; cần kiểm tra native startup, network và backend.
5. Cần xác minh dữ liệu **không được enqueue** khi chưa cho phép, đồng thời xử lý queue đang chờ và việc thu hồi theo chính sách.
6. **console.assert** ở đây chỉ minh họa ý tưởng test; trong dự án thật dùng test runner, assertion ném lỗi khi thất bại, kiểm tra kết quả và lưu report có build ID.

### 11.1. Từ unit test tới end-to-end

| Tầng kiểm thử | Điều kiểm tra được | Điều chưa được chứng minh nếu chỉ kiểm tầng đó |
| --- | --- | --- |
| Unit test hàm validation | Decision gate, schema, giá trị enum, các ca phủ định | SDK và backend thật có tuân thủ hay không |
| Integration test API/queue | Trường vào/ra, quyền, retry, event bus, trạng thái server | SDK khởi tạo hoặc gửi trực tiếp ngoài pipeline |
| Contract test vendor | Field/endpoint, thay đổi schema và mapping | Retention và export thực tế nếu không có quyền kiểm tra |
| End-to-end trên app | Cold start, opt-out, offline, logout và luồng network | Mọi tình huống của mọi thiết bị, OS, phiên bản |
| Kiểm tra sau triển khai | Cấu hình runtime, sample event, quyền production | Bảo đảm tuyệt đối rằng không bao giờ có dữ liệu sai trong tương lai |

**Cần có cả kiểm tra tĩnh và động.** Một bài unit test PASS không thay thế kiểm tra toàn bộ luồng dữ liệu, đặc biệt khi có SDK, background job hoặc nhà cung cấp ngoài.

## 12. Quy tắc nghiệm thu tại CI/CD và release gate

Không có một ngưỡng chung cho mọi sản phẩm. Tổ chức nên xác định **loại tiêu chí bắt buộc, người có quyền phê duyệt, cách phân loại phát hiện và chính sách ngoại lệ** dựa trên rủi ro.

### 12.1. Trạng thái kết quả

| Trạng thái | Ý nghĩa |
| --- | --- |
| **PASS** | Đã kiểm đủ điều kiện trong phạm vi đã định và evidence đạt kỳ vọng. |
| **FAIL** | Quan sát thấy vi phạm kết quả mong đợi; cần sửa hoặc xử lý theo quy trình. |
| **BLOCKED** | Chưa thể chạy test vì phụ thuộc môi trường, công cụ hoặc dữ liệu thử; không được coi là đạt. |
| **NOT_VERIFIED** | Chưa có đủ bằng chứng cho một phần hoặc toàn bộ phạm vi. |
| **NOT_APPLICABLE** | Có quyết định giải thích vì sao tiêu chí không áp dụng cho tính năng này. |
| **EXCEPTION_APPROVED** | Có ngoại lệ được phê duyệt theo thẩm quyền, phạm vi, thời hạn và biện pháp giảm thiểu; không đồng nghĩa PASS. |

Ví dụ tổ chức có thể định nghĩa **stop-ship** khi hệ thống gửi dữ liệu sang vendor ngoài mục đích, người dùng ngoài quyền đọc được hồ sơ hoặc một tiêu chí xử lý dữ liệu trẻ em bắt buộc chưa được đáp ứng. Mức ưu tiên thực tế tùy loại dữ liệu, khả năng khai thác, phạm vi ảnh hưởng và nghĩa vụ áp dụng.

### 12.2. Release gate minh họa

~~~mermaid
flowchart TD
    A[Build và data-flow inventory] --> B[Chạy tests tự động và kiểm tra cấu hình]
    B --> C[Đối chiếu AC coverage và evidence]
    C --> D{Có FAIL nghiêm trọng hoặc AC bắt buộc chưa xác minh?}
    D -- Có --> E[Chặn phát hành; phân công sửa và kiểm lại]
    E --> B
    D -- Không --> F[Review các rủi ro còn lại và ngoại lệ]
    F --> G{Đã có phê duyệt đúng thẩm quyền?}
    G -- Không --> E
    G -- Có --> H[Quyết định phát hành, lưu phiên bản evidence]
    H --> I[Giám sát runtime và tái kiểm khi thay đổi]
~~~

**Đừng biến EXCEPTION_APPROVED thành một cách tự động bỏ qua lỗi.** Ngoại lệ cần có: lý do, phạm vi, mức ảnh hưởng, owner, người phê duyệt, biện pháp giảm thiểu, thời hạn đánh giá lại và điều kiện phải dừng xử lý nếu rủi ro tăng. Một phát hiện có nghĩa vụ bắt buộc không thể được “chấp nhận” trái pháp luật bằng một checkbox nội bộ.

### 12.3. Những thay đổi cần kích hoạt kiểm tra lại

- Thêm trường mới vào form, API, data warehouse hoặc log.
- Đổi mục đích xử lý, thông báo, consent flow, quyền của vai trò hoặc quy tắc chia sẻ.
- Tích hợp SDK/vendor mới, thay endpoint, cập nhật phiên bản SDK hoặc bật auto-collection.
- Sửa search/filter, aggregation, export, cache hoặc search index.
- Đổi quy tắc retention, backup, restore, xóa hoặc xử lý yêu cầu dữ liệu.
- Chuyển thị trường, nhóm đối tượng, độ tuổi hoặc quốc gia phục vụ.
- Sau sự cố rò rỉ, phát hiện lỗ hổng hoặc đánh giá tác động phát sinh yêu cầu mới.

## 13. Tổ chức công việc: ai chịu trách nhiệm cho mỗi tiêu chí?

Privacy acceptance criteria là trách nhiệm chung có phân công. **Không giao toàn bộ cho QA**, vì QA không thể tự quyết định một mục đích xử lý đã có căn cứ hợp lệ hay một ngoại lệ có thể được chấp nhận.

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| **Product owner** | Xác nhận mục đích, hành vi sản phẩm, tính năng thiết yếu/tùy chọn và tác động nếu từ chối. |
| **Privacy/legal owner** | Xác định nghĩa vụ, chính sách, yêu cầu quyền dữ liệu, thẩm quyền phê duyệt và điều kiện đánh giá tác động. |
| **Data owner / data steward** | Kiểm kê trường, data contract, phạm vi chia sẻ, phân loại dữ liệu và retention. |
| **Engineering** | Triển khai kiểm soát ở API, SDK, pipeline, cache, storage và công cụ quan sát. |
| **Security** | Rà soát quyền truy cập, secret, audit, rò rỉ qua log, mối đe dọa và ứng phó sự cố. |
| **QA / test engineer** | Chuyển AC thành ca thử, chạy kiểm thử, thu evidence, theo dõi regression và coverage. |
| **Operations / SRE** | Xác minh runtime, cấu hình, retention job, backup, log, alerts và điều kiện vận hành. |
| **Release approver** | Cân nhắc bằng chứng, phát hiện, ngoại lệ và quyết định theo quyền được giao. |

Một tiêu chí nên có **một người chủ trì chịu trách nhiệm kết quả**, nhưng có thể cần nhiều người xác nhận từng bằng chứng. Ví dụ quyền xóa dữ liệu liên quan backend, vendor, retention và pháp lý; một ảnh giao diện “đã xóa” không đủ để một nhóm đơn lẻ kết luận.

## 14. Ma trận nghiệm thu hoàn chỉnh cho một bản phát hành

Bảng sau là ví dụ **minh họa cách tổ chức bằng chứng** cho CareSchedule, không phải kết quả kiểm thử thật.

| AC ID | Điều kiểm | Ca thử chính | Evidence mong đợi | Gate |
| --- | --- | --- | --- | --- |
| AC-MIN-01 | Payload đặt lịch chỉ có trường được phê duyệt | Schema test, request thừa field, kiểm queue/log | EV-SCHEMA, EV-NET, EV-STORE | Bắt buộc |
| AC-TRANS-01 | Thông báo phù hợp mục đích/phiên bản | UI và content review, trường hợp chưa đọc thông báo | EV-UI, NOTICE-VERSION | Bắt buộc theo chính sách |
| AC-CONS-01 | Analytics chặn khi UNKNOWN/DENIED | Cold start, background, network capture | EV-SDK, EV-NET, EV-VENDOR | Bắt buộc nếu mục đích dựa vào consent |
| AC-CONS-02 | Rút lại dừng pipeline tùy chọn | Offline queue, đồng bộ server, retry | EV-QUEUE, EV-INGEST | Bắt buộc nếu mục đích dựa vào consent |
| AC-AUTH-01 | Scope đúng vai trò và tenant | API, cache, search, export, thử đối tượng ngoài quyền | EV-AUTH, EV-SEARCH | Bắt buộc |
| AC-FIELD-01 | Không lộ qua filter/count/facet | Negative query, facet, suggestion, cursor | EV-INFERENCE | Tùy rủi ro, thường quan trọng |
| AC-LOG-01 | Không ghi secret hoặc payload không cần thiết | Crash, lỗi API, debug, APM trace | EV-LOG, EV-APM | Bắt buộc với secret |
| AC-LIFE-01 | Chính sách retention/deletion hoạt động | Job, backup restore, vendor reconciliation | EV-RETENTION, EV-DELETE | Bắt buộc theo phạm vi |
| AC-RIGHTS-01 | Thực hiện quyền với xác minh phù hợp | Yêu cầu hợp lệ và giả mạo | EV-REQUEST, EV-AUDIT | Bắt buộc theo quy định |
| AC-SHARE-01 | Chỉ chia sẻ tới các đích được duyệt | Egress, export, vendor config | EV-DESTINATION | Bắt buộc |

**Cách đọc gate:** “Bắt buộc theo chính sách” chỉ có ý nghĩa khi chính sách và yêu cầu đã được xác định cụ thể. Nếu một feature **không xử lý analytics**, các AC analytics có thể được xác nhận NOT_APPLICABLE kèm lý do; không nên tạo một bản kiểm thử giả hoặc tự đánh dấu PASS.

## 15. Sai lầm thường gặp và cách tránh

| Sai lầm | Rủi ro | Cách sửa |
| --- | --- | --- |
| Chỉ viết “compliant with privacy law” | Không kiểm được và có thể che giấu nghĩa vụ chưa phân tích | Chuyển thành điều kiện đo được theo policy ID và thị trường áp dụng. |
| Chỉ kiểm một màn hình consent | SDK hoặc backend vẫn thu dữ liệu trước/ngoài giao diện | Thử cold start, offline, vendor, queue và ingestion. |
| Chỉ kiểm API trả dữ liệu | Search counts, facets, cache và export vẫn lộ thông tin | Kiểm quyền trên mọi đầu ra và phép tính dẫn tới đầu ra. |
| Chỉ kiểm xóa ở database chính | Search index, backup hoặc nhà cung cấp vẫn giữ bản sao | Đối soát data inventory và đường xóa xuyên hệ thống. |
| Gọi hash/token là anonymization | Vẫn có liên kết hoặc khả năng tái định danh | Xem dữ liệu theo bối cảnh và mô hình rủi ro nhận diện. |
| Xem unit test PASS là đủ | SDK/runtime thực tế có thể khác code được kiểm | Kết hợp unit, integration, E2E, config và evidence đích nhận. |
| Dùng dữ liệu khách hàng thật để kiểm test âm tính | Tạo thêm nguy cơ lộ và tác động tới người thật | Sử dụng dữ liệu giả lập, tài khoản thử và phạm vi được cấp phép. |
| Chọn ngưỡng pháp lý tùy tiện | Sai hạn/điều kiện đối với thị trường cụ thể | Lấy chính sách được duyệt làm nguồn, có owner và phiên bản. |
| Ghi nhận FAIL thành “accepted” không có quy trình | Rủi ro chưa được quản trị và release thiếu căn cứ | Tách PASS, FAIL, NOT_VERIFIED và ngoại lệ được phê duyệt đúng thẩm quyền. |
| Không tái kiểm khi cập nhật SDK | Auto-capture hoặc endpoint mới làm đổi data flow | Regression test và theo dõi runtime sau thay đổi. |
| Bằng chứng là ảnh chứa PII hoặc token thật | Tạo thêm bản sao nhạy cảm trong ticket và báo cáo | Dùng fixture giả, redact phù hợp và kho evidence có quyền. |

## 16. Bài tập vận dụng

### Tình huống A — Một tiêu chí nghe hay nhưng không thể kiểm

Product owner viết: “Ứng dụng phải bảo mật toàn diện và tuyệt đối không vi phạm quyền riêng tư”.

**Câu hỏi:** Hãy viết lại ít nhất ba tiêu chí có thể nghiệm thu cho luồng đặt lịch.

**Gợi ý:** (1) Chỉ nhận/lưu trường đã phê duyệt, loại các trường thừa; (2) user ngoài tenant không đọc/không suy ra sự tồn tại hồ sơ; (3) log và trace không chứa token hay payload nhạy cảm trong các luồng thử. Mỗi tiêu chí cần phạm vi, test và bằng chứng.

### Tình huống B — Analytics tắt nhưng vẫn có network request

QA thử trạng thái DENIED; giao diện hiển thị analytics đã tắt. Khi khởi động lại app, một SDK gửi sự kiện app_open với installation ID đến vendor.

**Câu hỏi:** Có thể đánh dấu AC-CONS-01 PASS vì frontend đúng không?

**Gợi ý:** Không. Cần phân tích sự kiện/SDK thuộc mục đích nào và chính sách tương ứng. Nếu đây là analytics tùy chọn bị chặn, test thất bại; cần cấu hình thu thập ở nguồn và thử lại qua network/đích nhận. Không suy ra mọi request tới vendor đều trái quy định nếu chưa xét mục đích và dữ liệu, nhưng cũng không được chỉ tin vào UI.

### Tình huống C — Người dùng xóa tài khoản

Một API trả HTTP 200 và UI báo “đã xóa”, nhưng người dùng thử vẫn xuất hiện trong kết quả search và một bản CSV xuất tuần trước.

**Câu hỏi:** Test case nào còn thiếu và nên ghi kết quả ra sao?

**Gợi ý:** Thiếu đối soát index và bản export theo trách nhiệm xử lý. Ghi FAIL hoặc NOT_VERIFIED cho phạm vi chưa đạt, không đánh dấu PASS từ HTTP 200. Cần xem chính sách và nghĩa vụ để quyết định biện pháp xóa/hạn chế sử dụng cho từng bản sao.

### Tình huống D — Quyền đọc bị thu hồi sau khi cache được tạo

Một nhân viên từng được xem bản ghi khi còn thuộc nhóm A. Sau khi chuyển nhóm B, cache vẫn trả bản ghi của nhóm A.

**Câu hỏi:** Cần sửa acceptance criterion và thử những điểm nào?

**Gợi ý:** Bổ sung điều kiện sau thay đổi quyền: request mới phải áp dụng scope hiện hành; kiểm API, cache key/invalidation, search, export và background service. Bằng chứng cần bao gồm quyền trước/sau, phản hồi và bản ghi đã được giảm dữ liệu.

### Tình huống E — Feature mới dành cho trẻ em

Ứng dụng học tập thêm phân tích hành vi tùy chọn cho trẻ em. Nhóm kỹ thuật chỉ dùng một checkbox “phụ huynh đồng ý” mà không kiểm tra người đại diện hay điều kiện áp dụng.

**Câu hỏi:** Những AC nào cần bổ sung?

**Gợi ý:** Chính sách xác định khi nào cần sự đồng ý của ai, cơ chế xác minh thẩm quyền phù hợp, trạng thái UNKNOWN/PENDING, lựa chọn tách mục đích, rút lại trên SDK/queue/backend, kiểm thông báo cho trẻ và người đại diện, và quy trình thay đổi quyền hoặc tuổi. Không dùng một ngưỡng tuổi phổ quát.

## 17. Checklist chuẩn bị nghiệm thu

Trước khi trình duyệt phát hành, nhóm có thể tự đối chiếu:

- [ ] Có danh sách mục đích, trường dữ liệu, owner, nguồn và nơi nhận cập nhật theo phiên bản sắp phát hành.
- [ ] Có căn cứ chính sách/quy định đã xác định và mã tham chiếu cho các AC yêu cầu pháp lý.
- [ ] Các AC diễn đạt bằng **đầu vào – hành vi – kết quả quan sát – điều kiện đạt – bằng chứng**.
- [ ] Có ca phủ định cho thiếu quyền, sai tenant, trạng thái chưa đồng ý, rút lại và lỗi hệ thống.
- [ ] Đã rà soát các kênh dữ liệu ngoài UI: SDK, API, search index, queue, log, APM, backup và export.
- [ ] Dữ liệu kiểm thử giả lập, không tạo bản sao không cần thiết của hồ sơ cá nhân thật.
- [ ] Có test cho data minimization, thông báo/lựa chọn khi áp dụng, kiểm soát mục đích và phân quyền.
- [ ] Có test cho quyền của chủ thể dữ liệu, retention, deletion, sao lưu/khôi phục và vendor trong phạm vi liên quan.
- [ ] Các AC liên quan trẻ em hoặc dữ liệu nhạy cảm đã được kiểm theo chính sách riêng.
- [ ] Kết quả PASS/FAIL/BLOCKED/NOT_VERIFIED/NOT_APPLICABLE rõ ràng, không dùng nhãn “đã kiểm” thay PASS.
- [ ] Bằng chứng gắn build, environment, policy version, test data và giới hạn phạm vi.
- [ ] Các phát hiện còn tồn tại được đánh giá, giao owner, xử lý hoặc có ngoại lệ hợp lệ, đúng thẩm quyền.
- [ ] Release approver có đủ bằng chứng để quyết định, không dựa duy nhất vào tỷ lệ test tổng thể.
- [ ] Đã xác định tín hiệu giám sát và các thay đổi kích hoạt **regression privacy testing** sau phát hành.

## 18. Câu hỏi tự kiểm tra

1. Vì sao câu “sản phẩm bảo vệ dữ liệu cá nhân” chưa phải privacy acceptance criterion?
2. Một tiêu chí PASS khi frontend không hiện PII có đủ để kết luận API, queue, log và SDK đều không lộ PII không?
3. Khác nhau giữa **test case** và **test evidence** là gì?
4. Khi dùng consent cho analytics tùy chọn, cần kiểm những trạng thái nào ngoài GRANTED?
5. Vì sao một API chỉ trả total, facet hoặc autocomplete vẫn cần kiểm quyền và suy diễn?
6. Một yêu cầu xóa dữ liệu chỉ thành công tại DB chính. Bước nào còn phải kiểm?
7. Khi nào có thể đánh dấu NOT_APPLICABLE, và vì sao không thay nó bằng PASS?
8. Nếu một yêu cầu pháp lý chưa được làm rõ cho thị trường mới, có nên tự đưa ra một hạn thời gian rồi nghiệm thu không?
9. Vì sao release gate cần phân biệt FAIL, BLOCKED và ngoại lệ đã được phê duyệt?
10. Những thay đổi kỹ thuật nào có thể khiến một tiêu chí trước đây từng PASS phải được kiểm lại?

**Gợi ý đáp án:**

1. Chưa chỉ ra điều kiện, hành vi quan sát, test và bằng chứng.
2. Không; cần xác minh từng đường xử lý trong phạm vi, đặc biệt nơi ghi/copy dữ liệu.
3. Test case mô tả cách thử; evidence là kết quả, cấu hình và dấu vết chứng minh thực tế thử.
4. UNKNOWN, DENIED, WITHDRAWN, trạng thái hết hiệu lực/cần rà soát, offline queue và server nhận batch.
5. Những đầu ra đó có thể làm lộ sự hiện diện, thuộc tính hoặc thông tin nhóm nhỏ, kể cả khi không trả hồ sơ.
6. Đối soát search, cache, export, vendor, backup, các căn cứ giữ lại và trạng thái xử lý theo chính sách.
7. Khi mục đích hoặc thành phần không tồn tại trong phạm vi và có lý do được xác minh; PASS chỉ dành cho yêu cầu đã được kiểm đạt.
8. Không; cần làm rõ luật, vai trò và chính sách được duyệt trước khi đặt tiêu chí.
9. Chúng thể hiện các trạng thái khác nhau của rủi ro và bằng chứng, ảnh hưởng tới quyền quyết định phát hành.
10. Thêm trường, đổi schema/SDK/vendor, thay quyền, cache/search, mục đích, chính sách hoặc luồng xóa.

## 19. Ghi nhớ

**Privacy acceptance criteria biến nguyên tắc quyền riêng tư thành các điều kiện có thể kiểm chứng và truy vết.** Chúng cần rõ mục đích, dữ liệu, người nhận, phạm vi quyền, tình huống phủ định, kết quả quan sát và bằng chứng; không nên chỉ là checkbox “tuân thủ quyền riêng tư” hoặc một lời xác nhận chưa có dữ liệu kiểm thử.

Trong **Privacy by Design**, bắt đầu từ bản đồ xử lý và rủi ro, đối chiếu chính sách đã được phê duyệt, xây tiêu chí cho **toàn vòng đời dữ liệu** rồi kiểm bằng dữ liệu giả lập qua UI, API, SDK, log, search, backup và vendor. Chỉ đưa tiêu chí vào trạng thái PASS khi có bằng chứng phù hợp; công khai giới hạn, xử lý thất bại và kiểm tra lại khi hệ thống thay đổi. **Nghiệm thu tốt không hứa an toàn tuyệt đối, mà tạo cơ sở đáng tin cậy để quyết định, giám sát và cải tiến.**
