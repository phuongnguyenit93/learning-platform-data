# Biểu diễn chủ sở hữu, vòng đời, mức quan trọng và thông tin hỗ trợ

Một **Internal Developer Platform (IDP)** không dừng ở việc cho phép lập trình viên tạo repository, cấp database hoặc triển khai container. Khi một dịch vụ gặp sự cố lúc nửa đêm, nền tảng phải biết **ai chịu trách nhiệm**, dịch vụ đó **đang ở giai đoạn nào**, ảnh hưởng của sự cố **nghiêm trọng đến đâu**, và người xử lý phải **liên hệ, tra cứu, khôi phục** ở đâu. Nếu chỉ có tên dịch vụ và một liên kết tới source code, service catalog chưa thực sự hỗ trợ vận hành.

Trong chương **Mô hình tài nguyên**, bài này tập trung thiết kế bốn nhóm metadata cho hệ thống, dịch vụ, thành phần, tài nguyên và môi trường:

- **Chủ sở hữu (ownership):** ai chịu trách nhiệm chính, ai vận hành, ai được phép thay đổi.
- **Vòng đời (lifecycle):** đối tượng đang được đề xuất, sử dụng, ngừng hỗ trợ hay đã dừng hoạt động.
- **Mức quan trọng (criticality):** mức độ tác động đến hoạt động kinh doanh hoặc người sử dụng khi đối tượng bị lỗi.
- **Thông tin hỗ trợ (support information):** kênh tiếp nhận, lịch trực, quy trình leo thang, runbook và bằng chứng vận hành.

Đây là các thành phần cốt lõi khi thiết kế **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** như một sản phẩm nội bộ: lập trình viên có thể tự tạo dịch vụ, cấp tài nguyên và triển khai theo golden path; đội platform kiểm soát chính sách và vận hành; tổ chức có dữ liệu để đánh giá trải nghiệm nhà phát triển. Các ví dụ là **quy ước tham khảo**, không phải schema bắt buộc của một sản phẩm cụ thể.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **owner chịu trách nhiệm**, **đội vận hành**, **người duy trì mã nguồn**, **người phụ trách dữ liệu** và **đầu mối hỗ trợ**.
2. Biểu diễn ownership bằng tham chiếu tới thực thể Team/Group ổn định, tránh dùng tên người hoặc địa chỉ email làm khóa quan hệ.
3. Thiết kế trạng thái vòng đời, chuyển trạng thái hợp lệ và các điều kiện để kích hoạt, ngừng hỗ trợ hoặc loại bỏ đối tượng.
4. Xây dựng tiêu chí xếp hạng mức quan trọng theo tác động, dữ liệu, thời gian gián đoạn và phạm vi phụ thuộc.
5. Biết khi nào phân loại ở cấp system/service, khi nào cần ghi đè theo môi trường hoặc tài nguyên thực tế.
6. Tạo mẫu metadata có thể phục vụ catalog, self-service API, kiểm soát triển khai, quản lý sự cố và tự động phát hiện dữ liệu không còn đúng.
7. Đánh giá chất lượng metadata qua kịch bản bàn giao ownership, service mất người phụ trách và sự cố production.

## 2. Ví dụ xuyên suốt: dịch vụ đặt chỗ

Giả sử một nền tảng cho thuê có **System** <code>rental-core</code> và **Service** <code>booking</code>. Service này gồm hai **Component** là <code>booking-api</code> và <code>booking-worker</code>, phụ thuộc **Resource** PostgreSQL và hàng đợi thông điệp, và được triển khai ở **Environment** <code>staging</code> và <code>production</code>.

~~~mermaid
flowchart TD
    SYS["System: rental-core"] --> SVC["Service: booking"]
    SVC --> API["Component: booking-api"]
    SVC --> WORKER["Component: booking-worker"]
    SVC --> DB["Resource: booking-db"]
    SVC --> QUEUE["Resource: booking-queue"]
    API --> PROD["Deployment: booking-api / production"]
    DB --> DBI["Resource instance: booking-db / production"]
    PROD --> DBI
~~~

Một ngày, API trả lỗi khiến khách hàng không thể hoàn thành đặt chỗ. Hãy xem bốn câu hỏi phát sinh:

1. **Ai xử lý?** Team sản phẩm đặt chỗ hay team platform đang quản trị PostgreSQL? Ai chỉ đạo xử lý sự cố?
2. **Có nên tiếp tục nhận tính năng mới?** Service đang hoạt động chính thức, hay đã thông báo ngừng dùng và có kế hoạch di chuyển?
3. **Có cần ưu tiên khôi phục ngay?** Đây có phải luồng kinh doanh quan trọng, và production có mức ảnh hưởng khác staging không?
4. **Tìm thông tin ở đâu?** Dashboard, alert, runbook, kênh trực, người liên hệ dự phòng và tài liệu khôi phục nào đáng tin?

Bốn câu trả lời phải được nối bằng **ID thực thể** và được cập nhật theo nguồn có thẩm quyền. Một biểu mẫu yêu cầu nhập “tên người phụ trách” và “độ ưu tiên: cao” không đủ để tự động ra quyết định an toàn.

## 3. Ownership: phân biệt trách nhiệm và quyền thao tác

**Ownership** cho biết đơn vị chịu trách nhiệm giải trình cho một đối tượng trong suốt vòng đời. Trong môi trường có nhiều team, người **sử dụng dịch vụ**, người **xây dựng mã nguồn**, người **vận hành hạ tầng** và người **tiếp nhận sự cố** có thể khác nhau.

### 3.1. Những vai trò thường gặp

| Vai trò | Trách nhiệm tiêu biểu | Ví dụ đối với booking |
| --- | --- | --- |
| **Accountable owner** | Chịu trách nhiệm cuối cùng về mục tiêu, chất lượng, quyết định thay đổi và phối hợp | <code>team-rentals</code> |
| **Maintainer** | Duy trì mã nguồn, pipeline, dependency và thay đổi component | Nhóm phát triển booking |
| **Operator** | Vận hành runtime/hạ tầng, đối soát, backup, nâng cấp nền tảng | Platform team cho PostgreSQL managed |
| **Data owner** | Quyết định cách dùng, lưu giữ, phân loại và bảo vệ dữ liệu | Đơn vị nghiệp vụ quản lý dữ liệu đặt chỗ |
| **Support team** | Nhận câu hỏi, xử lý yêu cầu và điều phối sự cố | Nhóm trực hỗ trợ booking |
| **Security/policy authority** | Xác định các quy tắc quyền, chính sách và ngoại lệ | Nhóm quản trị bảo mật theo tổ chức |

Một team có thể kiêm nhiều vai trò. Ngược lại, **operator không tự động là accountable owner**. Platform team cung cấp dịch vụ PostgreSQL có thể chịu trách nhiệm tình trạng hạ tầng, còn team booking chịu trách nhiệm truy vấn, migration schema, ngưỡng tải và tính đúng đắn của đơn đặt chỗ.

Cần phân định theo mô hình trách nhiệm mà tổ chức thực sự sử dụng, tránh lập danh sách quá nhiều vai trò nhưng không ai có quyền quyết định.

### 3.2. Mỗi đối tượng nên có owner nào?

| Đối tượng trong IDP | Owner khuyến nghị | Vai trò bổ sung thường có |
| --- | --- | --- |
| **System** | Team chịu trách nhiệm năng lực sản phẩm | Nhóm kiến trúc, các owner service thành viên |
| **Service** | Một accountable team chính | Maintainers, support team, on-call routing |
| **Component** | Team chịu trách nhiệm phát hành/duy trì | Service owner, code owners |
| **Resource logic** | Team yêu cầu và chịu trách nhiệm mục đích sử dụng | Data owner, platform operator |
| **Resource instance** | Có liên kết truy vết về owner tài nguyên logic | Operator của provider, custodian, cost center |
| **Environment** | Team chịu trách nhiệm chính sách và phạm vi sử dụng | Operator hạ tầng, nhóm kiểm soát truy cập |

Bảng này là điểm khởi đầu. Với resource dùng chung, ví dụ hệ thống message broker của cả công ty, nên có **owner của sản phẩm nền tảng**, **các team tiêu thụ** và quy tắc xử lý sự cố rõ ràng. Không gán toàn bộ consumer thành những “primary owner” ngang nhau vì sẽ khó xác định ai phê duyệt thay đổi hoặc chi phí dùng chung.

### 3.3. Dùng Team ID thay vì tên người

Owner nên là một thực thể có ID ổn định, chẳng hạn <code>team:org-rental/team-rentals</code> hoặc UUID trong directory. Những dữ liệu thay đổi theo thời gian như tên hiển thị, email nhóm, thành viên và lịch trực được tra cứu qua identity/team directory.

Ví dụ biểu diễn **mang tính minh họa**:

~~~yaml
apiVersion: idp.example/v1
kind: Service
metadata:
  id: 8e03b2d6-a452-4c5a-951b-b25a4b7e10af
  slug: booking
  displayName: Booking Service
  tenant: org-rental
spec:
  systemRef: system:org-rental/rental-core
  ownership:
    accountableTeamRef: team:org-rental/team-rentals
    maintainerTeamRefs:
      - team:org-rental/team-rentals
    supportTeamRef: team:org-rental/team-booking-operations
    platformOperatorRefs:
      - team:org-rental/team-platform
~~~

Đây không phải CRD Kubernetes hay schema Backstage có sẵn. Một IDP cụ thể cần định nghĩa cách phân giải ref và ràng buộc trường.

**Bất biến tối thiểu cho service đang hoạt động:** accountable owner phải tồn tại, thuộc phạm vi được phép, không ở trạng thái vô hiệu; người dùng phải tra cứu được kênh liên hệ và điểm leo thang khi owner không phản hồi. Với đối tượng nháp, platform có thể cho phép thiếu owner tạm thời, nhưng trước khi triển khai production cần kiểm tra đủ điều kiện.

### 3.4. Khác biệt giữa ownership và quyền truy cập

Quan hệ <code>Service → ownedBy → Team</code> không tự động có nghĩa mọi thành viên team đều được xóa dữ liệu production. **Authorization** vẫn cần đánh giá hành động, vai trò, môi trường và chính sách.

Ví dụ:

- Thành viên team booking có thể xem service và yêu cầu deploy lên staging.
- Người chịu trách nhiệm phát hành mới được phê duyệt deploy production theo chính sách.
- Operator database có thể điều chỉnh thông số hạ tầng, nhưng không vì thế được tự ý đọc dữ liệu khách hàng.
- Nhóm security có thể chặn một release không đáp ứng chính sách, dù không phải owner dịch vụ.

Tài khoản cá nhân chỉ nên xuất hiện dưới dạng **người thực hiện thao tác** trong audit, không phải duy nhất một khóa owner của service lâu dài. Một người chuyển nhóm hoặc nghỉ việc không được làm biến mất trách nhiệm của đối tượng.

## 4. Quy trình bàn giao ownership

Owner có thể thay đổi khi tổ chức điều chỉnh đội ngũ hoặc chuyển một sản phẩm sang team khác. Khi bàn giao, **service ID, system ID và lịch sử deployment phải được giữ nguyên**; thay đổi là quan hệ quản trị và thông tin liên hệ.

Một quy trình thực tế:

1. **Yêu cầu chuyển giao:** owner hiện tại hoặc người có quyền quản trị chọn team nhận trách nhiệm.
2. **Xác nhận bên nhận:** team mới được xác thực còn hoạt động, có quyền với service và chấp nhận trách nhiệm theo quy trình.
3. **Bàn giao tài liệu:** cập nhật runbook, lịch trực, dashboard, repository, cảnh báo, lịch release và quyền sử dụng tài nguyên.
4. **Chuyển quan hệ owner:** ghi sự kiện với old owner, new owner, người phê duyệt, thời điểm hiệu lực và lý do.
5. **Đối soát:** kiểm tra routing alert và quyền trên CI/CD, cloud, catalog; theo dõi các liên kết cũ chưa chuyển.
6. **Hoàn tất:** xóa quyền không còn cần, đảm bảo vẫn có người xử lý và một kênh fallback trong giai đoạn chuyển tiếp.

~~~mermaid
sequenceDiagram
    actor A as Owner cũ
    participant Portal as IDP Portal/API
    participant Directory as Team Directory
    actor B as Owner mới
    participant Policy as Policy Engine
    participant Catalog as Service Catalog
    A->>Portal: Yêu cầu chuyển ownership
    Portal->>Directory: Kiểm tra team nhận
    Directory-->>Portal: Team còn hoạt động
    Portal->>B: Yêu cầu chấp nhận bàn giao
    B-->>Portal: Đồng ý
    Portal->>Policy: Kiểm tra quyền và điều kiện
    Policy-->>Portal: Cho phép
    Portal->>Catalog: Cập nhật ownerRef + audit
    Portal-->>A: Kết quả và việc cần đối soát
~~~

Nếu team cũ đã giải thể, quy trình có thể cho phép **admin/đơn vị quản trị** thực hiện chuyển giao với audit và phê duyệt phù hợp. Không nên khóa hệ thống trong trạng thái vô chủ chỉ vì owner cũ không còn đăng nhập.

**Một quy tắc tốt:** trước và sau thời điểm chuyển giao, service production luôn có ít nhất một **đường hỗ trợ hợp lệ**. Trong giai đoạn giao trách nhiệm, có thể giữ cả tuyến tiếp nhận cũ và mới nhưng chỉ rõ primary.

## 5. Vòng đời (lifecycle): trạng thái của đối tượng logic

**Lifecycle** mô tả mức độ trưởng thành hoặc trạng thái được tổ chức hỗ trợ của một đối tượng: sắp hình thành, đang phục vụ, chuẩn bị ngừng dùng hay đã dừng hoạt động. Nó khác với **runtime status**: một service đang <code>active</code> có thể <code>Unhealthy</code> trong sự cố; một database ở trạng thái <code>Provisioning</code> chưa chắc làm thay đổi lifecycle của service logic.

### 5.1. Các trạng thái ví dụ cho System/Service

| Trạng thái | Ý nghĩa | Thao tác được phép, ví dụ |
| --- | --- | --- |
| **proposed** | Có ý tưởng và mô tả ban đầu, chưa được chấp nhận phục vụ | Bổ sung owner, phạm vi, tài liệu |
| **building** | Đang phát triển, tích hợp và kiểm chứng | Tạo component, tài nguyên dev/staging |
| **active** | Đang được tổ chức hỗ trợ, có người dùng hoặc consumer | Cho phép thay đổi, deploy và vận hành theo policy |
| **deprecated** | Không khuyến khích mở rộng, có đường chuyển đổi | Sửa lỗi, hỗ trợ theo cam kết; giới hạn consumer mới |
| **retired** | Không còn phục vụ traffic/chức năng mới | Chỉ cho phép truy xuất lịch sử, deprovision còn lại |
| **archived** | Giữ bản ghi tối thiểu cho audit và truy vết | Thao tác đọc hạn chế; không deploy/cấp phát mới |

Tên trạng thái và số lượng trạng thái là **quy ước nghiệp vụ**, không phải trạng thái cố định của mọi IDP. Một tổ chức nhỏ có thể bắt đầu bằng <code>draft</code>, <code>active</code>, <code>deprecated</code>, <code>retired</code> nếu quy tắc quản trị vẫn rõ.

### 5.2. Sơ đồ chuyển trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> proposed
    proposed --> building: Đề xuất được duyệt
    building --> active: Đạt readiness gate
    active --> deprecated: Công bố lộ trình ngừng dùng
    deprecated --> active: Hủy deprecation có phê duyệt
    deprecated --> retired: Dừng consumer và xử lý dữ liệu
    retired --> archived: Kết thúc thời gian giữ dữ liệu hoạt động
    proposed --> archived: Hủy đề xuất
    building --> archived: Dừng phát triển
~~~

Không nên cho phép client tự sửa trực tiếp <code>status: retired</code> mà không đi qua các điều kiện bắt buộc. Chuyển trạng thái phải có người/role thực hiện, điều kiện tiền đề, hành động phụ thuộc và nhật ký.

### 5.3. Điều kiện chuyển lifecycle (transition guard)

| Chuyển trạng thái | Điều kiện kiểm tra quan trọng |
| --- | --- |
| <code>proposed → building</code> | Có owner hợp lệ, phạm vi, mục đích, công cụ liên quan và quy tắc tên |
| <code>building → active</code> | Có runbook tối thiểu, support route, alert phù hợp, kiểm tra quyền, tài liệu, chính sách release |
| <code>active → deprecated</code> | Có lý do, ngày thông báo, người phụ trách, thay thế hoặc hướng xử lý consumer |
| <code>deprecated → retired</code> | Không còn traffic/consumer cần thiết; dữ liệu đã xử lý; dependency/binding được tháo đúng quy trình |
| <code>retired → archived</code> | Hoàn thành retention và kiểm toán; đánh dấu tombstone nếu cần chống tái sử dụng ID |

Với đối tượng có tác động lớn, policy có thể thêm xác nhận phê duyệt, change window, kế hoạch rollback. Không nên lấy việc file manifest bị xóa khỏi Git làm bằng chứng duy nhất rằng resource production đã được hủy an toàn.

### 5.4. Lifecycle của Resource và Environment không hoàn toàn giống Service

**Resource logic** có vòng đời của **yêu cầu sử dụng**; **ResourceInstance** có vòng đời **cấp phát thực tế** như <code>Requested → Provisioning → Ready → Updating → Deleting → Deleted</code>, đồng thời có trạng thái lỗi hoặc điều kiện vận hành. Hai lớp khác nhau.

**Environment** có thể là <code>requested</code>, <code>active</code>, <code>draining</code>, <code>retired</code>, tùy cách platform tạo và dọn môi trường. Khi môi trường chuyển cluster, environment logic có thể vẫn <code>active</code> trong khi workload đang được di chuyển.

**Component** có vòng đời liên quan đến khả năng build, duy trì và hỗ trợ, nhưng version/deployment của component là các đối tượng khác. Một component <code>active</code> không có nghĩa mọi deployment của nó đều khỏe.

Nên ghi ít nhất hai nhóm thông tin:

~~~text
Lifecycle logic:    service booking = active
Deployment status:  booking-api @ production = Degraded
Resource status:    postgres @ production = Ready
Support route:      booking production -> tuyến trực hiện hành
~~~

Trộn lẫn lifecycle và health thành một trường “status” sẽ khiến catalog khó dùng: sau một sự cố ngắn, service có thể bị đánh dấu nhầm là đã ngừng hỗ trợ.

## 6. Mức quan trọng (criticality): tác động nếu đối tượng không hoạt động

**Criticality** là phân loại tác động dự kiến khi một dịch vụ hoặc tài nguyên không sẵn sàng hoặc mất tính toàn vẹn. Nó giúp ưu tiên đầu tư vào độ tin cậy, lựa chọn mức bảo vệ và thiết kế cơ chế hỗ trợ.

Criticality không đồng nghĩa:

- **Severity** của một sự cố cụ thể: severity phụ thuộc tác động *đang xảy ra* và hoàn cảnh tại thời điểm đó.
- **Priority** của backlog: việc nào cần làm trước còn phụ thuộc chi phí, thời hạn và mục tiêu.
- **Mức độ bảo mật dữ liệu:** dữ liệu nhạy cảm có thể yêu cầu kiểm soát nghiêm ngặt dù khối lượng traffic thấp.
- **Độ lớn hệ thống:** service nhỏ có thể nằm trên luồng thanh toán/đặt chỗ cực kỳ quan trọng.

### 6.1. Các yếu tố để đánh giá

1. **Tác động nghiệp vụ:** sự cố chặn đặt chỗ, thanh toán, quản lý hợp đồng hay chỉ ảnh hưởng công cụ nội bộ?
2. **Số lượng và loại consumer:** bao nhiêu người dùng/hệ thống phụ thuộc; có đường xử lý thay thế không?
3. **Khả năng hồi phục:** tổ chức chịu được gián đoạn bao lâu và mất dữ liệu tới mức nào?
4. **Tính nhạy cảm và tính toàn vẹn dữ liệu:** hệ quả khi dữ liệu sai, bị lộ hoặc mất.
5. **Phạm vi lan truyền:** một tài nguyên dùng chung lỗi có ảnh hưởng nhiều system không?
6. **Đặc thù thời gian:** tác động có tăng trong giờ cao điểm, thời điểm chốt giao dịch hoặc mùa kinh doanh không?
7. **Ràng buộc hợp đồng/pháp lý:** có cam kết phục vụ hoặc yêu cầu phục hồi phải đáp ứng không?

Nên ghi **lý do phân loại và người phê duyệt**, tránh để <code>criticality: high</code> thành một nhãn tùy ý không thể giải thích.

### 6.2. Ví dụ hệ phân tầng

Dưới đây là **mẫu bốn tier giả định**; các ngưỡng và tên tier phải được tổ chức thống nhất.

| Tier | Mô tả tác động | Ví dụ | Hệ quả vận hành có thể áp dụng |
| --- | --- | --- | --- |
| **Tier 0 – tối quan trọng** | Gián đoạn làm dừng năng lực kinh doanh cốt lõi trên diện rộng | Luồng đặt chỗ/thu tiền trọng yếu ở production | On-call rõ ràng, diễn tập khôi phục, kiểm soát thay đổi chặt |
| **Tier 1 – quan trọng** | Ảnh hưởng đáng kể người dùng hoặc quy trình chính | Quản lý lịch cho thuê có nhiều consumer | Monitoring, runbook, kế hoạch phục hồi được kiểm tra |
| **Tier 2 – hỗ trợ** | Có ảnh hưởng nhưng có thể trì hoãn hoặc có phương án thay thế | Dịch vụ báo cáo nội bộ định kỳ | Hỗ trợ theo khung giờ xác định, kế hoạch backup phù hợp |
| **Tier 3 – thấp** | Tác động hạn chế, thử nghiệm hoặc không trọng yếu | Sandbox dùng học tập | Cơ chế hỗ trợ nhẹ, quota và TTL rõ ràng |

**Không suy ra SLA/SLO cụ thể chỉ từ tên tier.** Chẳng hạn, Tier 0 không tự động có nghĩa “99,99%”, phản hồi trong năm phút hoặc RTO bằng một giờ. Những giá trị đó phải được phê duyệt theo yêu cầu thực tế và khả năng cung cấp.

### 6.3. Kết nối với SLO, RTO và RPO

- **SLO (Service Level Objective):** mục tiêu đo lường chất lượng cung cấp dịch vụ, ví dụ tỷ lệ thành công của yêu cầu đặt chỗ trong một khoảng thời gian.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục khả năng phục vụ sau sự cố gây gián đoạn.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận theo thời gian, ví dụ phục hồi tới điểm cách thời điểm sự cố không quá 15 phút.

Ví dụ **minh họa** sau là lựa chọn của một tổ chức giả định, không phải khuyến nghị mặc định:

~~~yaml
criticality:
  tier: tier-0
  rationale: "Neu booking production ngung, khach hang khong the tao don"
  approvedBy: team:org-rental/team-reliability
reliabilityObjectives:
  availabilitySLO:
    target: 0.999
    window: 30d
  rto: 2h
  rpo: 15m
~~~

RTO/RPO có thể gắn ở cấp service hoặc tập dữ liệu/resource tùy tổ chức. Với PostgreSQL, RPO liên quan đến chiến lược backup/replication; với API không lưu trạng thái, phương án khôi phục lại khác. Cần kiểm chứng thực tế qua diễn tập thay vì chỉ nhập thông số vào YAML.

### 6.4. Criticality có thể phụ thuộc môi trường

Một **Service** có criticality logic gắn với chức năng kinh doanh. Tác động triển khai có thể khác nhau:

| Đối tượng | Criticality/impact giả định | Lý do |
| --- | --- | --- |
| <code>booking</code> (logic) | Tier 0 | Luồng đặt chỗ là chức năng cốt lõi |
| <code>booking@production</code> | Tier 0 | Phục vụ người dùng thực |
| <code>booking@staging</code> | Tier 2 cho mục đích vận hành môi trường | Dùng kiểm thử; sự cố không trực tiếp chặn khách hàng |
| <code>booking-db@production</code> | Tác động tương ứng luồng đặt chỗ | Dữ liệu vận hành quan trọng |
| <code>demo-booking@preview</code> | Tier 3 | Môi trường thử nghiệm ngắn hạn |

Không nhất thiết ghi đè tier ở mọi nơi. Có thể lưu **criticality khai báo ở service** và **operational impact theo environment** riêng, với quy tắc kế thừa minh bạch. Điều quan trọng là người trực biết sự cố trên staging không tự động được đối xử như sự cố production.

### 6.5. Không lấy mức quan trọng của dependency một cách máy móc

Nếu service Tier 0 phụ thuộc một hàng đợi dùng chung, hàng đợi đó có thể cần mức bảo vệ tương ứng, nhưng cách đánh giá cần xem:

- Queue có thực sự nằm trên đường quan trọng của giao dịch hay chỉ xử lý thông báo chậm?
- Có retry, buffer, circuit breaker hoặc khả năng suy giảm chức năng an toàn không?
- Queue dùng chung cho những service/tổ chức nào?
- Khi queue lỗi, giao dịch mới có bị chặn hoàn toàn hay chỉ chậm gửi email?

Nên dùng **đồ thị dependency + phân tích tác động**, không tự động tăng tier mọi thành phần lên mức cao nhất của mọi consumer. Việc tăng tier tự động có thể làm tăng chi phí, gây alert quá mức và che khuất nơi thực sự cần đầu tư.

## 7. Thông tin hỗ trợ: từ catalog tới người xử lý thực tế

**Support information** là tập thông tin giúp developer, người vận hành hoặc nhân viên hỗ trợ tìm đúng đầu mối và tài liệu để giải quyết vấn đề. Nó phải dùng được khi sản phẩm đang có sự cố, không chỉ khi mọi hệ thống đều khỏe.

### 7.1. Bộ trường thông tin hỗ trợ

| Trường | Ý nghĩa | Khuyến nghị |
| --- | --- | --- |
| <code>supportTeamRef</code> | Team tiếp nhận ban đầu | Dùng ID team ổn định |
| <code>supportChannelRef</code> | Kênh đặt câu hỏi/yêu cầu | Tham chiếu kênh được duy trì, không gán duy nhất cho một cá nhân |
| <code>onCallScheduleRef</code> | Lịch trực có người phụ trách theo thời điểm | Liên kết tới hệ thống trực hiện hành |
| <code>escalationPolicyRef</code> | Quy tắc chuyển tới người/nhóm tiếp theo | Cần tuyến dự phòng khi không xác nhận sự cố |
| <code>runbookRef</code> | Hướng dẫn chẩn đoán và khôi phục | Đủ cụ thể để thực hiện trong sự cố |
| <code>dashboardRefs</code> | Bảng đo health, latency, throughput, lỗi | Gắn đúng service và environment |
| <code>logTraceRefs</code> | Liên kết log/trace hoặc cách tìm | Tránh lưu dữ liệu nhạy cảm trực tiếp |
| <code>docsRef</code> | Mô tả API, kiến trúc, cách sử dụng | Phù hợp với revision/hợp đồng hiện hành |
| <code>supportHours</code> | Khung giờ tiếp nhận yêu cầu thường | Tách khỏi quy tắc phản hồi sự cố nghiêm trọng |
| <code>lastVerifiedAt</code> | Lần xác minh kênh/tài liệu gần nhất | Dùng để cảnh báo metadata lỗi thời |

**Owner** xác định ai chịu trách nhiệm lâu dài; **support route** xác định cách tiếp cận người xử lý **ở thời điểm hiện tại**. Một người trực có thể thay đổi theo ca, nên không nhập tên cá nhân đang trực làm owner cố định của service.

### 7.2. Hai tuyến hỗ trợ khác nhau

**Hỗ trợ thông thường:** hỏi cách dùng API, yêu cầu cấp quota, lỗi cấu hình môi trường dev, đề xuất thay đổi. Có thể tiếp nhận qua ticket hoặc kênh nhóm với khung giờ làm việc rõ.

**Ứng phó sự cố:** hệ thống production suy giảm hoặc mất dữ liệu. Cần alerting, on-call, escalation, incident commander và cơ chế liên lạc cho người liên quan. Quy tắc này gắn với mức độ ảnh hưởng thực tế và chính sách phân loại sự cố.

Một service Tier 0 có thể có kênh hỏi đáp thông thường theo giờ hành chính nhưng vẫn cần tuyến trực khi có sự cố production. Không gộp hai nhu cầu này vào một trường <code>contact</code> mơ hồ.

### 7.3. Mẫu metadata hỗ trợ

~~~yaml
# Gia lap schema IDP noi bo; khong phai cau hinh cua mot cong cu cu the
apiVersion: idp.example/v1
kind: Service
metadata:
  id: 8e03b2d6-a452-4c5a-951b-b25a4b7e10af
  slug: booking
  tenant: org-rental
spec:
  ownership:
    accountableTeamRef: team:org-rental/team-rentals
    maintainerTeamRefs:
      - team:org-rental/team-rentals
    supportTeamRef: team:org-rental/team-booking-operations
  lifecycle:
    phase: active
    effectiveAt: "2026-10-01T00:00:00Z"
  criticality:
    tier: tier-0
    rationale: "Dong dat cho production la luong nghiep vu cot loi"
    lastReviewedAt: "2026-11-01T00:00:00Z"
  support:
    general:
      channelRef: support-channel:booking-help
      supportHours: "Mon-Fri 09:00-18:00 Asia/Ho_Chi_Minh"
    incident:
      onCallScheduleRef: oncall:booking-primary
      escalationPolicyRef: escalation:booking-prod
    runbookRef: docs:booking-operations
    dashboardRefs:
      - dashboard:booking-production-overview
    observabilityRef: observability:booking-production
    lastVerifiedAt: "2026-11-20T00:00:00Z"
~~~

Các giá trị <code>support-channel:...</code> và <code>docs:...</code> là **reference nội bộ giả định**, không phải URL có thật. Trong triển khai thực tế, registry cần phân giải ref thành địa chỉ đúng và kiểm tra quyền truy cập.

**Không lưu** password, token on-call, số điện thoại cá nhân không có lý do chính đáng, thông tin liên hệ bí mật hoặc khóa API trong manifest catalog. Liên kết tới secret manager, IAM hay công cụ trực nên tuân thủ phân quyền và chính sách dữ liệu của tổ chức.

## 8. Mô hình kết hợp bốn nhóm metadata trong service catalog

Một cách tiếp cận là lưu thông tin khai báo ổn định trong phần <code>spec</code> và đưa dữ liệu quan sát/đối soát vào phần <code>status</code> do hệ thống có thẩm quyền cập nhật.

~~~yaml
apiVersion: idp.example/v1
kind: Service
metadata:
  id: 8e03b2d6-a452-4c5a-951b-b25a4b7e10af
  tenant: org-rental
  slug: booking
  displayName: Booking Service
  generation: 12
spec:
  systemRef: system:org-rental/rental-core
  ownership:
    accountableTeamRef: team:org-rental/team-rentals
    maintainerTeamRefs:
      - team:org-rental/team-rentals
    operatorTeamRefs:
      - team:org-rental/team-platform
    supportTeamRef: team:org-rental/team-booking-operations
  lifecycle:
    phase: active
  criticality:
    tier: tier-0
    rationale: "Chan dat cho => giam doanh thu va trai nghiem khach hang"
  support:
    generalChannelRef: support-channel:booking-help
    onCallScheduleRef: oncall:booking-primary
    escalationPolicyRef: escalation:booking-prod
    runbookRef: docs:booking-operations
status:
  observedGeneration: 12
  conditions:
    - type: OwnershipValid
      status: "True"
      checkedAt: "2026-11-20T00:00:00Z"
    - type: SupportRouteVerified
      status: "True"
      checkedAt: "2026-11-20T00:00:00Z"
~~~

**Diễn giải:**

- <code>metadata.id</code> là ID bất biến; đổi slug hoặc team không thay ID.
- <code>spec.ownership</code> gồm các ref đến team; quyền thay đổi phụ thuộc vai trò.
- <code>spec.lifecycle</code> biểu diễn ý định/quyết định quản trị; thay phase cần qua API kiểm soát.
- <code>spec.criticality</code> được đề xuất và phê duyệt theo quy định, không suy ra duy nhất từ lượng CPU hay số pod.
- <code>spec.support</code> liên kết tới hệ thống trực/tài liệu có nguồn riêng.
- <code>status.conditions</code> phản ánh **kết quả kiểm tra** của bộ đối soát; không phải trường cho developer tự tuyên bố mọi điều kiện đã đạt.

Bản ghi ví dụ **không bao gồm runtime health** vì sức khỏe nên lấy từ triển khai và observability tương ứng theo môi trường. Catalog có thể tổng hợp các chỉ số đó thành một trang truy vấn mà không nhân bản nguồn dữ liệu.

### 8.1. Ai được sửa trường nào?

| Nhóm thông tin | Người hoặc hệ thống cập nhật | Kiểm tra thường cần |
| --- | --- | --- |
| Display name, mô tả, tài liệu | Owner/maintainer được phân quyền | Schema, nội dung bắt buộc |
| Accountable owner | Workflow chuyển ownership | Bên nhận hợp lệ, audit, kiểm tra quyền |
| Lifecycle | Owner hoặc quản trị qua transition API | Điều kiện chuyển pha, dependency và retention |
| Criticality | Owner đề xuất, vai trò được phép phê duyệt | Tác động, lý do và chu kỳ rà soát |
| Support route | Owner hoặc tích hợp công cụ trực | Resolve được, tuyến fallback, thời gian xác minh |
| Conditions/observed status | Registry validator/controller | Có nguồn tin, timestamp, generation |

Mọi thay đổi cần có dấu vết người/hệ thống tạo, thời điểm, giá trị trước/sau và lý do khi dữ liệu có ảnh hưởng vận hành. Nhật ký giúp điều tra sự cố và xử lý xung đột khi nhiều công cụ cùng đồng bộ.

## 9. Kiểm tra điều kiện trước khi cho tự phục vụ

Một IDP cung cấp self-service API cần quyết định **khi nào được phép tạo resource hoặc deploy**, dựa trên metadata và môi trường.

Ví dụ chính sách giả định cho deploy production:

~~~text
ALLOW deploy(component, production) khi:
  1. service của component tồn tại và lifecycle = active;
  2. accountableTeamRef phân giải thành team đang hoạt động;
  3. người gọi có quyền deploy production theo policy;
  4. criticality được khai báo và đã được phê duyệt nếu bắt buộc;
  5. kênh on-call, escalation và runbook production hợp lệ;
  6. có kiểm tra bảo mật, thay đổi và tạo tác theo golden path;
  7. resource binding đáp ứng ranh giới environment và data policy.
Nếu thiếu:
  trả mã lỗi rõ, nêu trường cần hoàn thiện và đường dẫn tự phục vụ.
~~~

Với staging, nền tảng có thể cho phép service đang <code>building</code> và thiếu một số điều kiện vận hành nghiêm ngặt, miễn không vi phạm kiểm soát bảo mật chung. Sự khác biệt nên thể hiện trong **policy theo môi trường**, thay vì hardcode trực tiếp trong từng template.

### 9.1. Không biến catalog thành nút thắt thủ công

Nếu developer phải tạo ticket cho mọi thay đổi mô tả, owner hay support route, IDP sẽ mất tính tự phục vụ. Nên tự động hóa ở mức phù hợp:

- Manifest mới sinh từ template mang sẵn owner của team tạo, đường dẫn tài liệu và các trường tối thiểu.
- IDP kiểm tra team, support route và criticality theo schema.
- Developer sửa metadata được phân quyền bằng GitOps hoặc API có audit.
- Những thay đổi tác động cao (chuyển owner, retired production, hạ criticality, xóa resource quan trọng) có workflow phê duyệt tương ứng.
- Thông báo lỗi chỉ rõ lý do và thao tác khắc phục; không yêu cầu người dùng tìm một nhóm bí ẩn để hỏi.

Metadata là **cơ chế tạo điều kiện cho vận hành tự động**, không chỉ là biểu mẫu để điền cho đủ.

### 9.2. Ví dụ phản hồi API khi còn thiếu điều kiện

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{
  "code": "SERVICE_NOT_READY_FOR_PRODUCTION",
  "serviceId": "8e03b2d6-a452-4c5a-951b-b25a4b7e10af",
  "violations": [
    {
      "field": "spec.support.onCallScheduleRef",
      "reason": "UNRESOLVED_REFERENCE"
    },
    {
      "field": "spec.criticality",
      "reason": "APPROVAL_REQUIRED"
    }
  ]
}
~~~

Đây là hợp đồng minh họa. Với API thực, cần chọn mã HTTP phù hợp semantics, chuẩn hóa mã lỗi, kiểm tra quyền trước khi tiết lộ dữ liệu, hỗ trợ correlation ID và chỉ trả nội dung mà caller được phép xem.

## 10. Kịch bản vận hành: service booking gặp sự cố

Giả sử <code>booking-api@production</code> có tỷ lệ lỗi tăng mạnh. Dữ liệu catalog và runtime kết hợp như sau:

~~~mermaid
sequenceDiagram
    participant Obs as Observability
    participant Route as Incident Routing
    participant Catalog as IDP Catalog
    participant OnCall as On-call Booking
    participant Platform as Platform Operator
    Obs->>Route: Alert: error rate vượt ngưỡng
    Route->>Catalog: Tra serviceId, env và criticality
    Catalog-->>Route: Tier 0, owner, on-call, runbook
    Route->>OnCall: Kích hoạt tuyến trực
    OnCall->>Catalog: Truy vấn dependency và resource binding
    Catalog-->>OnCall: booking-db production, runbook, dashboard
    OnCall->>Platform: Yêu cầu hỗ trợ nếu DB bị lỗi
    Platform-->>OnCall: Trạng thái hạ tầng và hành động khôi phục
    OnCall->>Route: Cập nhật tình trạng và hướng xử lý
~~~

**Các điểm cần hiểu:**

1. Alert đến từ **observability** và triển khai thực tế. Catalog cung cấp **ngữ cảnh** chứ không tự quyết định service đang khỏe chỉ bằng lifecycle.
2. Criticality giúp chọn tuyến xử lý theo chính sách; **severity incident** vẫn phải tính từ mức ảnh hưởng thực tế tại thời điểm sự cố.
3. Nếu lỗi do PostgreSQL managed service, platform operator hỗ trợ xử lý hạ tầng; booking owner vẫn điều phối tác động lên chức năng đặt chỗ theo phân công.
4. Runbook cần mô tả cách khoanh vùng, kiểm tra phụ thuộc, rollback hoặc suy giảm chức năng an toàn; không nên chỉ là link tới trang mô tả chung.
5. Sau sự cố, thay đổi ownership, runbook hoặc mức quan trọng nếu phát hiện đánh giá chưa đúng; lưu audit để tra cứu về sau.

### 10.1. Khi kênh hỗ trợ bị lỗi hoặc không có người trực

Metadata có đầy đủ ref nhưng **không phân giải được** hoặc lịch trực không có người nhận thì về vận hành vẫn là thiếu thông tin. Nên kiểm tra:

- Kênh hỗ trợ còn tồn tại và nhóm có quyền truy cập.
- Lịch trực có người được phân công cho khung thời gian cần thiết.
- Escalation policy có đích hợp lệ và nhánh fallback.
- Runbook có thể mở bằng tài khoản của người trực và đủ bước áp dụng.
- Dashboard/alert trỏ đúng service và environment.

Nếu tuyến chính không hoạt động, platform có thể báo lỗi validation, cảnh báo owner và chuyển tiếp theo tuyến dự phòng được cấu hình. Không nên dùng danh sách số điện thoại cá nhân hardcode trong repository làm phương án dự phòng lâu dài.

## 11. Quản lý mức quan trọng và vòng đời theo quan hệ phụ thuộc

Lúc retire một service hoặc hạ criticality, IDP phải biết các đối tượng nào bị ảnh hưởng. Ví dụ <code>booking</code> được dự định thay bằng <code>reservation-v2</code>.

Luồng kiểm tra trước khi retire:

1. Truy vấn các service hoặc consumer đang gọi booking.
2. Tìm các component và deployment còn hoạt động trong các environment.
3. Kiểm tra resource logic, resource instance và binding liên quan.
4. Rà soát dữ liệu, retention, backup, hợp đồng và phương án chuyển đổi.
5. Thông báo owner/consumer có liên quan, công bố ngày kết thúc hỗ trợ.
6. Xác nhận không còn traffic quan trọng hoặc có phương án chuyển hướng đã kiểm chứng.
7. Dừng deployment và deprovision tài nguyên theo quy trình riêng, sau đó cập nhật lifecycle.

~~~mermaid
flowchart TD
    START["Yêu cầu retire service"] --> OWN["Xác thực owner và quyền"]
    OWN --> DEPS["Truy vấn consumer, deployment, resource binding"]
    DEPS --> SAFE{"Còn consumer hoặc dữ liệu cần xử lý?"}
    SAFE -->|"Có"| PLAN["Lập kế hoạch migration, retention và thông báo"]
    PLAN --> VERIFY["Kiểm chứng hoàn tất chuyển đổi"]
    SAFE -->|"Không"| VERIFY
    VERIFY --> GATE{"Đạt điều kiện retire?"}
    GATE -->|"Không"| HOLD["Giữ deprecated; trả blockers cụ thể"]
    GATE -->|"Có"| STOP["Dừng phục vụ và xử lý hạ tầng có kiểm soát"]
    STOP --> AUDIT["Ghi retired, audit và giữ tombstone"]
~~~

**Không xóa dây chuyền mọi resource ngay khi service đổi <code>lifecycle</code>**. Một database có thể chứa dữ liệu cần giữ hoặc đang được service khác sử dụng; tài nguyên dùng chung phải được kiểm tra tất cả consumer và quy tắc sở hữu.

### 11.1. Khi team sở hữu bị giải thể

Nếu directory báo một owner không còn hoạt động, IDP nên đánh dấu <code>OwnershipValid=False</code> (hoặc condition tương đương), phát hiện service bị ảnh hưởng và mở workflow tái phân công. Với production, cần tuyến hỗ trợ dự phòng có thẩm quyền cho tới khi tìm được owner mới.

Việc một team đã giải thể không có nghĩa service đã <code>retired</code>. Đây là **vấn đề quản trị ownership** cần giải quyết, không phải một transition lifecycle tự động.

### 11.2. Khi phụ thuộc dùng chung có độ quan trọng cao

Ví dụ một hệ thống queue dùng cho booking và một dịch vụ báo cáo. Chính sách bảo vệ queue nên dựa trên tổng tác động của các consumer, khả năng xử lý khi queue gián đoạn và quyền sở hữu của nền tảng queue. Độ quan trọng cần có lý do, chứ không chỉ là phép <code>max()</code> từ tier của consumer.

Thông tin hỗ trợ của queue nên hướng đến **operator của hệ thống queue**; runbook booking vẫn cần mô tả cách xử lý khi queue chậm hoặc không khả dụng.

## 12. Kiểm tra dữ liệu không còn đúng và tự động đối soát

Metadata catalog nhanh chóng lỗi thời nếu chỉ được nhập khi tạo dịch vụ. IDP cần cơ chế kiểm tra định kỳ hoặc theo sự kiện với các nguồn liên quan.

| Điều cần kiểm tra | Nguồn có thẩm quyền | Biểu hiện lỗi |
| --- | --- | --- |
| Owner còn hoạt động | Team/identity directory | Owner ref không phân giải hoặc team đã đóng |
| Support route hoạt động | Công cụ hỗ trợ/on-call | Kênh bị xóa, lịch trực trống |
| Runbook tồn tại | Tài liệu kỹ thuật | Link hỏng, bị hạn chế quyền truy cập |
| Lifecycle khớp thực tế | Registry + deployment/traffic | Service <code>retired</code> vẫn có traffic production |
| Criticality còn phù hợp | Quy trình rà soát của owner | Không được review lâu, thêm consumer mới nhưng chưa phân tích |
| Resource ownership hợp lệ | Resource registry + cloud inventory | Instance không truy được resource logic hoặc owner |
| Environment policy đúng | Environment registry + runtime | Production được ánh xạ sai phạm vi hoặc thiếu operator |

### 12.1. Tách chất lượng metadata và tình trạng sức khỏe

Một service có thể:

- **Metadata hợp lệ, runtime lỗi:** đầy đủ owner/on-call/runbook nhưng API đang trả 500.
- **Metadata thiếu, runtime khỏe:** API hoạt động nhưng không ai biết nên gọi ai khi gặp vấn đề.
- **Cả hai lỗi:** hệ thống vừa không hoạt động vừa thiếu thông tin hỗ trợ.
- **Cả hai đạt:** có đường vận hành đáng tin, nhưng vẫn cần rà soát liên tục.

Do đó nên có các condition **OwnershipValid**, **SupportRouteVerified**, **CriticalityReviewed**, **LifecycleConsistent** riêng, thay vì một cờ <code>Healthy</code> trộn mọi khía cạnh.

### 12.2. Đo chất lượng metadata và trải nghiệm nhà phát triển

Các chỉ số có thể giúp đội platform cải thiện sản phẩm nội bộ:

| Chỉ số | Cách đo tham khảo | Ý nghĩa |
| --- | --- | --- |
| **Owner coverage** | % service active có owner hợp lệ | Tỷ lệ service không bị vô chủ |
| **Support coverage** | % service production có tuyến trực và runbook hợp lệ | Mức sẵn sàng hỗ trợ |
| **Stale metadata rate** | % bản ghi chưa xác minh quá ngưỡng quy định | Rủi ro thông tin lỗi thời |
| **Criticality review coverage** | % service thuộc nhóm yêu cầu review đã được phê duyệt đúng hạn | Độ tin cậy của phân loại |
| **Ownership handover lead time** | Thời gian từ yêu cầu tới bàn giao hoàn tất | Mức thuận tiện khi thay đổi tổ chức |
| **Self-service block rate** | % yêu cầu deploy bị chặn vì thiếu metadata | Ma sát developer gặp khi triển khai |
| **Time to find responder** | Thời gian từ alert tới tìm được tuyến xử lý hợp lệ | Giá trị thực tế của support metadata |
| **Successful guided resolution** | % lỗi metadata có hướng dẫn và được sửa thành công | Khả năng tự phục vụ của portal |

Đừng chỉ chạy chiến dịch “điền đủ 100% trường” nếu các giá trị không thực sự dùng được. Ví dụ <code>runbookRef</code> có nội dung nhưng người trực không mở được vẫn không đạt mục tiêu. Cần kết hợp tỷ lệ đầy đủ với **khả năng phân giải được**, độ mới và kết quả thực tế.

## 13. Thiết kế trải nghiệm portal và API

Developer thường cần thấy các thông tin này trong cùng trang service:

- **Thông tin đầu trang:** tên, system, owner chính, lifecycle và criticality.
- **Hỗ trợ:** kênh hỏi đáp, người trực hiện hành, escalation và runbook theo environment.
- **Vận hành:** deployment đang chạy, health, incident gần đây, alert và dashboard.
- **Phụ thuộc:** resource/service liên quan, owner của phụ thuộc và mức ảnh hưởng.
- **Thao tác:** cập nhật metadata, xin tài nguyên, deploy, yêu cầu chuyển owner hoặc chuyển lifecycle theo quyền.

Không nên buộc developer phân biệt toàn bộ chi tiết về <code>accountableTeamRef</code> hay <code>observedGeneration</code> để thực hiện công việc thường nhật. Giao diện dùng ngôn ngữ dễ hiểu: “Nhóm chịu trách nhiệm”, “Tình trạng vòng đời”, “Liên hệ hỗ trợ”, “Điều kiện cần hoàn tất trước khi triển khai production”.

### 13.1. Các thao tác API cần tách biệt

Một vài API minh họa:

~~~http
GET  /api/v1/services/{serviceId}
GET  /api/v1/services/{serviceId}/support
POST /api/v1/services/{serviceId}/ownership-transfers
POST /api/v1/services/{serviceId}/lifecycle-transitions
POST /api/v1/services/{serviceId}/criticality-reviews
GET  /api/v1/services/{serviceId}/readiness?environment=production
~~~

Các endpoint trên chỉ là **thiết kế tham khảo**, không phải API chuẩn của công cụ nào. Tách thao tác nhạy cảm thành workflow riêng giúp kiểm tra quyền, approval, audit và điều kiện transition tốt hơn so với việc cho mọi caller sửa trực tiếp một document JSON.

Khi ghi dữ liệu có thể bị nhiều người sửa đồng thời, nên dùng **optimistic concurrency** (ví dụ ETag hoặc generation). Với hành động bất đồng bộ, trả **operation ID** để theo dõi, dùng idempotency key nếu client có thể retry. Khi phản hồi lỗi, nêu rõ trường sai, điều kiện chưa đạt và bước khắc phục; tránh tiết lộ thông tin về các đối tượng mà người gọi không có quyền xem.

## 14. Chất lượng vận hành: quy tắc kiểm soát tối thiểu

Một bộ ràng buộc ban đầu có thể gồm:

1. Mỗi **service active** có đúng một accountable owner chính, được phân giải qua Team directory.
2. Service **production** phải có support route và cơ chế leo thang tương ứng với chính sách tác động.
3. Mỗi criticality tier có định nghĩa tác động, người phê duyệt và chu kỳ rà soát.
4. Thay đổi owner và chuyển sang <code>retired</code> phải có audit; thay đổi mang rủi ro cao cần phê duyệt.
5. Không dùng lifecycle để thay thế health của deployment/resource instance.
6. Khi retire, nền tảng phải kiểm tra consumer, deployment, binding, dữ liệu và retention.
7. Metadata khai báo và observed condition được ghi bởi hệ thống/người có thẩm quyền riêng.
8. Ref owner, runbook, on-call và escalation phải được kiểm tra **có thể phân giải và truy cập phù hợp**.
9. Việc thiếu một điều kiện không nên trả lỗi chung chung; phải nêu được đường sửa qua portal/API.
10. Khi owner hoặc route mất hiệu lực, nền tảng có cách phát hiện và cơ chế điều phối chịu trách nhiệm khắc phục.

Những quy tắc này cần **được điều chỉnh theo quy mô tổ chức**. Dự án thử nghiệm có thể không cần on-call 24/7, nhưng vẫn nên biết ai sở hữu và cách hỏi đáp; dịch vụ production quan trọng cần chính sách nghiêm ngặt hơn.

## 15. Bài thực hành: thiết kế metadata và policy cho hệ thống cho thuê

**Bối cảnh:** một tổ chức có ba dịch vụ trong hệ thống <code>rental-core</code>:

| Service | Chức năng | Môi trường | Chủ sở hữu hiện tại |
| --- | --- | --- | --- |
| <code>booking</code> | Tạo và quản lý đơn đặt chỗ | staging, production | <code>team-rentals</code> |
| <code>notification</code> | Gửi email thông báo | staging, production | <code>team-messaging</code> |
| <code>reporting</code> | Tổng hợp báo cáo nội bộ | dev, production | Chưa gán owner hợp lệ |

Nhóm platform muốn cho developer tự tạo database, hàng đợi và triển khai từ template. Đồng thời, <code>notification</code> dự kiến được thay bằng dịch vụ mới trong ba tháng tới; <code>reporting</code> hiện đang phục vụ báo cáo nội bộ nhưng không có kênh hỗ trợ rõ ràng.

### 15.1. Bài tập

1. Chọn **accountable owner**, **operator** và **support team** cho từng service và tài nguyên quan trọng. Với <code>reporting</code> đang thiếu owner, xác định trạng thái metadata cần báo và cách xử lý.
2. Xếp **criticality** cho ba dịch vụ, trình bày bằng chứng và giả định. Có thể chọn Tier 0–3 theo rubric ở phần 6; không có đáp án tier duy nhất nếu thiếu dữ liệu tác động.
3. Đề xuất lifecycle của từng service. Với <code>notification</code>, xác định khi nào nên chuyển <code>active → deprecated</code> và những điều kiện trước <code>retired</code>.
4. Viết một bản ghi YAML cho <code>booking</code> có ownership, lifecycle, criticality, kênh hỗ trợ, on-call, escalation và runbook.
5. Định nghĩa readiness gate cho deploy <code>booking</code> lên production; giải thích vì sao staging có thể dùng gate khác.
6. Viết quy trình bàn giao ownership của <code>reporting</code> để vừa giữ nguyên ID service, vừa bảo đảm có kênh hỗ trợ.
7. Chỉ ra các truy vấn dependency và runtime cần thực hiện trước khi retire <code>notification</code> hoặc xóa queue dùng chung.
8. Chọn ba metric để biết quy trình self-service có đang làm developer thuận tiện hơn hay không.

### 15.2. Một hướng giải tham khảo

**Booking:** owner <code>team-rentals</code>, operator PostgreSQL có thể là <code>team-platform</code> theo hợp đồng vận hành, support route do tổ chức phân công; có thể đề xuất criticality cao vì ảnh hưởng trực tiếp khả năng tạo đơn. Production cần on-call, runbook, readiness gate và dashboard phù hợp. Staging có thể có support hours khác vì tác động trực tiếp thấp hơn.

**Notification:** owner <code>team-messaging</code>; criticality phụ thuộc việc email chậm có chặn giao dịch hay không. Trước khi deprecated cần thông báo consumer và chuẩn bị dịch vụ thay thế. Chỉ retired sau khi các consumer đã chuyển, dữ liệu/queue được xử lý và các deployment được dừng theo quy trình.

**Reporting:** owner thiếu là **lỗi metadata**. Không tự gán platform team làm accountable owner nếu platform chỉ cung cấp hạ tầng. Cần xác định đơn vị nghiệp vụ nhận trách nhiệm, cập nhật owner qua workflow và bổ sung kênh hỗ trợ; có thể chặn thay đổi production mới cho tới khi đạt yêu cầu theo policy.

**Metrics:** owner coverage, support coverage và self-service block rate là ba chỉ số dễ bắt đầu; kết hợp thêm thời gian tìm người xử lý nếu muốn đo hiệu quả vận hành.

### 15.3. Câu hỏi tự kiểm tra

**Câu 1.** Một service đang <code>active</code> nhưng deployment production lỗi. Có nên chuyển lifecycle sang <code>retired</code>?  
**Đáp án:** Không. Lỗi runtime được thể hiện ở health/status triển khai và incident. <code>Retired</code> là quyết định ngừng sử dụng dịch vụ.

**Câu 2.** Database do platform team quản lý thì platform team có luôn là owner nghiệp vụ của dữ liệu không?  
**Đáp án:** Không. Cần tách operator hạ tầng, owner của resource logic và trách nhiệm quản trị dữ liệu.

**Câu 3.** Tại sao không lưu số điện thoại cá nhân đang trực làm thông tin hỗ trợ duy nhất?  
**Đáp án:** Ca trực thay đổi, người có thể nghỉ/chuyển nhóm và dữ liệu liên hệ cá nhân cần bảo vệ. Nên dùng on-call schedule/escalation reference có nguồn riêng.

**Câu 4.** Tier 0 của service có tự động quyết định severity của mọi alert staging không?  
**Đáp án:** Không. Criticality mô tả tác động tiềm năng; severity dựa trên tác động sự cố hiện tại và ngữ cảnh environment.

**Câu 5.** Một service muốn retired nhưng có hai consumer chưa chuyển đổi. Nền tảng nên làm gì?  
**Đáp án:** Giữ trạng thái hỗ trợ theo policy, nêu blockers, yêu cầu kế hoạch migration và xác nhận consumer trước khi retire.

**Câu 6.** Tại sao “có runbookRef” chưa đồng nghĩa “sẵn sàng hỗ trợ”?  
**Đáp án:** Runbook có thể không tồn tại, thiếu quyền truy cập, lỗi thời hoặc không mô tả cách xử lý thực tế; cần kiểm tra khả năng sử dụng.

**Câu 7.** Team sở hữu đổi tên; có cần cấp service ID mới không?  
**Đáp án:** Không. Quan hệ ownership nên tham chiếu Team ID ổn định; đổi tên hiển thị không làm thay danh tính service.

## 16. Tổng kết và hướng áp dụng

Bốn nhóm metadata trả lời bốn nhu cầu khác nhau nhưng liên kết chặt chẽ: **ownership** cho biết trách nhiệm; **lifecycle** cho biết đối tượng đang được hỗ trợ ở giai đoạn nào; **criticality** cho biết tác động nếu đối tượng suy giảm; **support information** cho biết cách tìm người và tài liệu để hành động. Không nên nén tất cả thành một trường <code>status</code> hoặc một nhãn <code>owner</code> không kiểm chứng.

Khi những trường này gắn với **ID ổn định**, **quan hệ giữa System, Service, Component, Resource và Environment**, **policy theo môi trường**, cùng cơ chế **đối soát dữ liệu có thẩm quyền**, service catalog trở thành công cụ vận hành có ích. Self-service API và golden path có thể tự cấp tài nguyên, triển khai trong ranh giới chính sách và trả hướng dẫn rõ khi còn thiếu điều kiện. Đội platform đồng thời có cơ sở để đo độ đầy đủ, chất lượng hỗ trợ, thời gian xử lý và ma sát mà developer gặp trong toàn bộ vòng đời phát triển dịch vụ.
