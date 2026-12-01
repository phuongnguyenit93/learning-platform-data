# Biểu diễn chủ sở hữu, vòng đời, mức quan trọng và thông tin hỗ trợ

Một resource catalog chỉ hữu ích khi người dùng có thể hiểu tài nguyên là gì, ai chịu trách nhiệm, tài nguyên đang ở giai đoạn nào, mức độ ảnh hưởng nếu xảy ra sự cố và cần liên hệ ở đâu để được hỗ trợ. Nếu catalog chỉ lưu tên, loại tài nguyên và đường dẫn kỹ thuật, lập trình viên vẫn phải tìm thông tin qua nhiều hệ thống khi muốn sử dụng hoặc xử lý một dịch vụ.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Mô hình tài nguyên cần cung cấp metadata nhất quán để service catalog, self-service API, chính sách bảo vệ và công cụ vận hành cùng hiểu một đối tượng theo cách tương thích. Bài này tập trung vào bốn nhóm thông tin quan trọng: chủ sở hữu (ownership), vòng đời (lifecycle), mức quan trọng (criticality) và thông tin hỗ trợ (support information).

## 1. Vì sao resource model cần metadata vận hành?

Một tài nguyên kỹ thuật không tồn tại độc lập. Nó thường thuộc về một dịch vụ, được một nhóm quản lý, phụ thuộc vào các thành phần khác và có người dùng hoặc quy trình nghiệp vụ chịu ảnh hưởng khi nó ngừng hoạt động.

Ví dụ, một database có thể được tạo tự động từ self-service API. Để vận hành database đó an toàn, tổ chức cần biết:

- Database phục vụ dịch vụ hoặc sản phẩm nào?
- Nhóm nào chịu trách nhiệm về cấu hình, dữ liệu và thay đổi?
- Ai tiếp nhận cảnh báo và yêu cầu hỗ trợ?
- Database đang hoạt động, được nâng cấp, sắp ngừng sử dụng hay đã retired?
- Nếu database mất khả năng phục vụ, mức độ ảnh hưởng đến nghiệp vụ là gì?
- Runbook, dashboard và quy trình khôi phục nằm ở đâu?

Những câu trả lời này không thể chỉ nằm trong trí nhớ của một kỹ sư hoặc một ticket cũ. Chúng cần được biểu diễn thành metadata có cấu trúc, có quy tắc kiểm tra và có người chịu trách nhiệm cập nhật.

Metadata vận hành đem lại một số giá trị trực tiếp:

| Giá trị | Cách metadata hỗ trợ |
|---|---|
| Tìm đúng người | Liên kết tài nguyên với owning team và kênh hỗ trợ |
| Điều phối sự cố | Xác định mức quan trọng, nhóm trực, runbook và đường escalation |
| Quản lý thay đổi | Biết trạng thái vòng đời và các mốc cần phê duyệt |
| Áp dụng chính sách | Chọn quy tắc phù hợp theo loại tài nguyên, môi trường và criticality |
| Quản lý chi phí | Gắn tài nguyên với nhóm, sản phẩm hoặc cost center chịu trách nhiệm |
| Lập kế hoạch nâng cấp | Tìm tài nguyên dùng phiên bản cũ hoặc sắp hết hỗ trợ |
| Kiểm tra phụ thuộc | Hiểu dịch vụ nào có thể bị ảnh hưởng khi tài nguyên thay đổi |

## 2. Phân biệt đối tượng, quan hệ và metadata

Trước khi thiết kế các trường dữ liệu, cần phân biệt ba khái niệm.

- **Đối tượng (entity):** thực thể cần quản lý, chẳng hạn service, database, queue, cluster, namespace, repository hoặc môi trường.
- **Quan hệ (relationship):** cách các đối tượng liên kết với nhau, ví dụ database được service `orders-api` sử dụng, service thuộc sản phẩm đặt hàng hoặc chạy trên cluster `prod-vn-01`.
- **Metadata:** thuộc tính mô tả đối tượng hoặc quan hệ, ví dụ tên, owner, lifecycle, criticality, môi trường và đường dẫn runbook.

Không nên nhồi tất cả thông tin vào một trường văn bản tự do. Ví dụ, trường `description` ghi “database của team order, quan trọng, liên hệ qua chat” không thể dùng đáng tin cậy để lọc tài nguyên, tự động định tuyến sự cố hay kiểm tra chính sách.

Một resource model tốt dùng các trường có ý nghĩa rõ, kiểu dữ liệu xác định và tham chiếu đến những thực thể dùng chung. Tên nhóm nên là một định danh ổn định, không phải tên hiển thị có thể thay đổi. Đường dẫn hỗ trợ nên trỏ đến tài liệu hoặc kênh có quyền truy cập phù hợp.

### 2.1. Các lớp thông tin cơ bản

Có thể tổ chức metadata theo các lớp sau:

| Lớp | Ví dụ trường | Mục đích |
|---|---|---|
| Định danh | `id`, `name`, `kind`, `environment` | Nhận diện duy nhất và phân loại đối tượng |
| Mô tả | `description`, `system`, `domain`, `tags` | Giải thích chức năng và ngữ cảnh |
| Sở hữu | `owner`, `technicalOwner`, `supportGroup` | Xác định trách nhiệm quản lý và hỗ trợ |
| Vòng đời | `lifecycle`, `createdAt`, `reviewAt`, `retirementDate` | Theo dõi giai đoạn và mốc quản lý |
| Mức quan trọng | `criticality`, `availabilityTarget`, `recoveryTier` | Hỗ trợ quyết định vận hành và khôi phục |
| Hỗ trợ | `supportChannel`, `onCall`, `runbook`, `dashboard` | Giúp người dùng tìm trợ giúp và xử lý vấn đề |
| Quan hệ | `dependsOn`, `partOf`, `consumes`, `provides` | Mô tả phụ thuộc và phạm vi ảnh hưởng |
| Quản trị dữ liệu | `sourceOfTruth`, `lastVerifiedAt`, `metadataVersion` | Đánh giá nguồn và độ mới của thông tin |

Đây là cách nhóm khái niệm. Tên trường cụ thể cần tuân theo schema của nền tảng và quy ước của tổ chức. Tránh tạo nhiều trường có nghĩa gần giống nhau nếu chưa định nghĩa rõ cách sử dụng.

## 3. Biểu diễn chủ sở hữu và trách nhiệm

Ownership cho biết ai chịu trách nhiệm về một tài nguyên hoặc dịch vụ trong suốt vòng đời. Đây là thông tin quan trọng khi cần phê duyệt thay đổi, xử lý cảnh báo, rà soát quyền và quyết định nâng cấp hoặc ngừng sử dụng.

### 3.1. Phân biệt owner với người liên hệ

Một nhóm có thể có nhiều người tham gia, nhưng cần xác định rõ trách nhiệm chính:

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Owning team | Chịu trách nhiệm tổng thể về tài nguyên hoặc dịch vụ; quyết định thay đổi và duy trì metadata |
| Technical owner | Điều phối các quyết định kỹ thuật, cấu hình, nâng cấp và xử lý vấn đề kỹ thuật |
| Product owner hoặc business owner | Xác định mục đích, giá trị nghiệp vụ và chấp nhận tác động đến người dùng |
| Support group | Tiếp nhận yêu cầu và hỗ trợ theo phạm vi dịch vụ đã công bố |
| On-call rotation | Tiếp nhận cảnh báo và sự cố theo lịch trực |
| Approver | Phê duyệt một số thay đổi hoặc ngoại lệ theo chính sách |

Trong tổ chức nhỏ, một nhóm hoặc một người có thể đảm nhiệm nhiều vai trò. Resource model vẫn nên phân biệt ý nghĩa của vai trò để khi tổ chức phát triển, trách nhiệm không bị nhập nhằng.

`owner` nên tham chiếu đến một team ID ổn định, ví dụ `team-order-platform`, thay vì lưu tên một cá nhân. Cá nhân có thể chuyển nhóm hoặc nghỉ việc; định danh nhóm và kênh hỗ trợ có vòng đời ổn định hơn. Nếu cần người liên hệ trực tiếp, hãy lưu qua hệ thống danh bạ hoặc lịch trực có quyền kiểm soát và quy trình cập nhật.

### 3.2. Chỉ định owner có trách nhiệm thực tế

Một trường owner không có ý nghĩa nếu nhóm được ghi tên không biết mình chịu trách nhiệm hoặc không có quyền thực hiện công việc. Khi gán ownership, cần xác định:

- Nhóm có hiểu phạm vi tài nguyên mà họ sở hữu không?
- Nhóm có quyền truy cập và công cụ cần thiết để hỗ trợ không?
- Nhóm có nhận được cảnh báo và yêu cầu phù hợp không?
- Có quy trình bàn giao khi nhóm thay đổi hoặc giải thể không?
- Có nhóm dự phòng hoặc đường escalation khi owner không phản hồi không?

Không nên gán owner chung chung như `platform-team` cho mọi tài nguyên chỉ để trường dữ liệu không bị trống. Nhóm nền tảng có thể sở hữu dịch vụ cung cấp năng lực dùng chung, nhưng nhóm ứng dụng vẫn cần sở hữu dịch vụ và dữ liệu nghiệp vụ của mình.

### 3.3. Mô hình ownership nhiều lớp

Với một ứng dụng sử dụng nhiều tài nguyên, trách nhiệm có thể được phân chia:

```mermaid
flowchart TD
    P[Product: Order Management] --> S[Service: orders-api]
    S --> DB[Resource: orders-db]
    S --> Q[Resource: orders-events]
    S --> C[Resource: orders-cache]
    P -. business owner .-> PO[Product owner]
    S -. service owner .-> ST[Application team]
    DB -. database operation .-> DT[Data platform team]
    Q -. messaging operation .-> MT[Messaging platform team]
    C -. platform operation .-> CT[Infrastructure team]
```

Trong ví dụ này, application team chịu trách nhiệm về hành vi và cách sử dụng database của dịch vụ; data platform team chịu trách nhiệm về năng lực database dùng chung và hạ tầng quản lý nó. Hai trách nhiệm liên quan nhưng không đồng nhất. Mô hình cần thể hiện ranh giới đó để tránh tình trạng mỗi bên nghĩ bên kia sẽ xử lý.

### 3.4. Quy tắc chất lượng cho ownership

Một số kiểm tra nên được áp dụng khi tạo hoặc cập nhật metadata:

- `owner` phải tham chiếu đến team tồn tại trong danh mục nhóm.
- Nhóm owner phải có kênh liên hệ hoặc support route hợp lệ.
- Tài nguyên production hoặc có criticality cao cần owner rõ ràng và cơ chế trực phù hợp.
- Không dùng email cá nhân làm định danh duy nhất nếu tổ chức có alias hoặc group mailbox.
- Khi chuyển owner, phải cập nhật cả tài nguyên liên quan và trách nhiệm đang mở.
- Định kỳ phát hiện tài nguyên có owner không tồn tại, không phản hồi hoặc không còn phù hợp.

## 4. Biểu diễn vòng đời tài nguyên

Lifecycle mô tả tài nguyên đang ở giai đoạn nào trong quá trình được đề xuất, tạo, sử dụng, thay đổi và ngừng hoạt động. Nó giúp người dùng hiểu tài nguyên có còn được hỗ trợ hay không và giúp nền tảng thực hiện quy trình quản lý phù hợp.

### 4.1. Một vòng đời tham khảo

Tùy loại tài nguyên, có thể sử dụng các giai đoạn sau:

| Giai đoạn | Ý nghĩa | Hành động quản lý |
|---|---|---|
| `proposed` | Đang được đề xuất hoặc chờ xem xét | Xác định owner, mục đích, chi phí và yêu cầu bảo vệ |
| `provisioning` | Đang được tạo hoặc cấu hình | Theo dõi workflow, kiểm tra policy và ghi nhận kết quả |
| `active` | Đang được sử dụng và hỗ trợ | Theo dõi sức khỏe, quyền, chi phí và thay đổi |
| `deprecated` | Đã thông báo sẽ ngừng khuyến nghị hoặc hỗ trợ theo lộ trình | Thông báo owner, đề xuất thay thế và thời hạn di chuyển |
| `decommissioning` | Đang thực hiện quy trình ngừng hoạt động | Kiểm tra phụ thuộc, backup, phê duyệt và xử lý dữ liệu |
| `retired` | Đã ngừng hoạt động và đóng vòng đời | Lưu bằng chứng cần thiết, thu hồi quyền và cập nhật catalog |

Không phải mọi tài nguyên đều cần tất cả trạng thái. Ví dụ, một tài nguyên thử nghiệm ngắn hạn có thể chuyển từ `provisioning` sang `active`, rồi đến `decommissioning` và `retired`. Một dịch vụ lâu dài có thể cần giai đoạn `deprecated` đủ dài để các nhóm chuyển đổi.

### 4.2. Phân biệt lifecycle với trạng thái kỹ thuật

Đây là hai khái niệm dễ bị trộn lẫn:

- **Lifecycle** mô tả vị trí của tài nguyên trong chính sách và vòng đời quản lý. `deprecated` nghĩa là tổ chức đang hướng người dùng rời khỏi tài nguyên đó.
- **Operational state** mô tả tình trạng hiện tại của hệ thống. Ví dụ `healthy`, `degraded`, `unavailable` hoặc `unknown`.

Một dịch vụ có thể vẫn `active` nhưng operational state là `unavailable` trong lúc xảy ra sự cố. Một dịch vụ có thể `deprecated` nhưng vẫn `healthy` và tiếp tục phục vụ người dùng trong thời gian di chuyển. Nếu dùng chung một trường `status`, các quyết định vận hành và quản lý vòng đời sẽ dễ bị nhầm lẫn.

### 4.3. Mô hình chuyển trạng thái

```mermaid
stateDiagram-v2
    [*] --> proposed
    proposed --> provisioning: approved
    provisioning --> active: provisioned and verified
    provisioning --> proposed: rejected or retry required
    active --> deprecated: replacement announced
    deprecated --> active: deprecation cancelled
    deprecated --> decommissioning: migration approved
    active --> decommissioning: retirement approved
    decommissioning --> retired: dependencies removed and data handled
    retired --> [*]
```

Các chuyển trạng thái cần có điều kiện và người chịu trách nhiệm. Không nên cho phép một tài nguyên production chuyển thẳng sang `retired` chỉ vì một người dùng nhấn nút xóa. Trước khi ngừng, cần kiểm tra phụ thuộc, dữ liệu, nghĩa vụ lưu giữ, backup, quyền và tác động nghiệp vụ.

### 4.4. Các mốc thời gian vòng đời

Ngoài trường `lifecycle`, có thể lưu các mốc:

- `createdAt`: thời điểm tài nguyên được tạo.
- `activatedAt`: thời điểm bắt đầu được sử dụng chính thức.
- `lastReviewedAt`: lần gần nhất owner xác nhận metadata và trạng thái.
- `deprecationAnnouncedAt`: thời điểm thông báo ngừng khuyến nghị hoặc hỗ trợ.
- `retirementDate`: ngày dự kiến ngừng hoạt động.
- `retiredAt`: thời điểm đã hoàn tất ngừng hoạt động.

Ngày dự kiến và ngày thực tế cần được phân biệt. Một tài nguyên có thể trễ kế hoạch retirement vì còn phụ thuộc hoặc chưa hoàn tất di chuyển. Việc cập nhật ngày không nên xóa lịch sử quyết định và lý do trì hoãn.

### 4.5. Quản lý tài nguyên hết hạn và tài nguyên tạm thời

Tài nguyên phát triển và thử nghiệm thường có vòng đời ngắn hơn production. Có thể dùng `expiresAt`, `ttl` hoặc chính sách thời hạn theo môi trường để phát hiện tài nguyên không còn cần thiết.

Quy trình hết hạn nên có các bước:

1. Thông báo cho owner trước thời điểm hết hạn.
2. Cho phép gia hạn nếu có lý do và quyền phù hợp.
3. Kiểm tra tài nguyên còn được sử dụng hoặc có phụ thuộc không.
4. Xử lý dữ liệu theo chính sách lưu giữ và backup.
5. Thu hồi tài nguyên và cập nhật catalog sau khi xác minh.

Không nên tự động xóa tài nguyên chỉ dựa trên tuổi đời nếu chưa kiểm tra môi trường, criticality, dữ liệu và phụ thuộc. TTL là cơ chế quản lý có kiểm soát, không phải lý do để bỏ qua trách nhiệm vận hành.

## 5. Biểu diễn mức quan trọng (criticality)

Criticality thể hiện mức độ ảnh hưởng đến nghiệp vụ và người dùng nếu một dịch vụ hoặc tài nguyên bị suy giảm hay ngừng hoạt động. Nó giúp tổ chức xác định mức đầu tư cho độ tin cậy, giám sát, hỗ trợ, bảo vệ và khôi phục.

### 5.1. Criticality không đồng nghĩa với môi trường hoặc phân loại dữ liệu

Một số thuộc tính liên quan nhưng cần tách riêng:

- **Environment:** nơi tài nguyên chạy, ví dụ development, staging hoặc production.
- **Criticality:** mức độ ảnh hưởng nếu tài nguyên không đáp ứng chức năng.
- **Data classification:** mức nhạy cảm và yêu cầu bảo vệ của dữ liệu.
- **Availability target/SLO:** mục tiêu chất lượng dịch vụ đã cam kết hoặc thống nhất.
- **Recovery objectives:** yêu cầu về thời gian và mức mất dữ liệu chấp nhận được khi khôi phục.

Một hệ thống production không nhất thiết có cùng criticality với mọi hệ thống production khác. Một môi trường staging dùng dữ liệu nhạy cảm vẫn cần kiểm soát dữ liệu phù hợp. Criticality cao cũng không tự động có nghĩa dữ liệu thuộc loại bí mật. Các chiều này có thể ảnh hưởng lẫn nhau nhưng không nên thay thế cho nhau.

### 5.2. Xây dựng thang criticality có định nghĩa

Tổ chức có thể dùng bốn mức tham khảo. Tên mức và tiêu chí phải được thống nhất trong chính sách nội bộ; ví dụ sau không phải chuẩn bắt buộc chung:

| Mức | Mô tả tác động | Ví dụ minh họa | Kỳ vọng vận hành thường gặp |
|---|---|---|---|
| `C1 - Critical` | Gián đoạn gây ảnh hưởng nghiêm trọng đến hoạt động cốt lõi, an toàn, nghĩa vụ hoặc doanh thu lớn | Hệ thống xử lý giao dịch cốt lõi | Giám sát liên tục, on-call rõ ràng, kế hoạch khôi phục được kiểm thử và escalation ưu tiên |
| `C2 - High` | Gián đoạn ảnh hưởng lớn đến một sản phẩm hoặc nhiều nhóm người dùng | API phục vụ luồng nghiệp vụ quan trọng | Cảnh báo có người nhận, runbook, mục tiêu phục hồi và quy trình sự cố được xác định |
| `C3 - Standard` | Gián đoạn gây ảnh hưởng giới hạn, có cách làm việc thay thế hoặc có thể chờ khắc phục | Dịch vụ nội bộ không chặn luồng cốt lõi | Giám sát phù hợp, hỗ trợ trong giờ làm việc hoặc theo thỏa thuận |
| `C4 - Low` | Ảnh hưởng thấp, thường là công cụ thử nghiệm hoặc tài nguyên không trọng yếu | Môi trường sandbox dùng dữ liệu giả | Hỗ trợ theo nỗ lực hợp lý, thời hạn tồn tại và chính sách dọn dẹp rõ |

Không nên gán criticality chỉ dựa trên tên ứng dụng hoặc ý kiến của một người. Cần xem xét:

- Mức độ ảnh hưởng đến người dùng và quy trình nghiệp vụ.
- Số lượng người dùng, dịch vụ hoặc khu vực bị tác động.
- Thời gian gián đoạn có thể chấp nhận.
- Khả năng có giải pháp thay thế hoặc quy trình thủ công.
- Nghĩa vụ pháp lý, hợp đồng hoặc cam kết dịch vụ.
- Phạm vi lan truyền khi tài nguyên phụ thuộc bị lỗi.
- Tác động đến an toàn, dữ liệu, tài chính và uy tín.

### 5.3. Liên kết criticality với yêu cầu vận hành

Criticality chỉ hữu ích khi nó dẫn đến hành động cụ thể. Có thể dùng nó làm đầu vào để xác định:

| Khía cạnh | Điều cần xác định theo criticality |
|---|---|
| Monitoring | Tập tín hiệu, độ trễ cảnh báo và mức độ bao phủ giám sát |
| On-call | Có trực 24/7 hay hỗ trợ theo giờ, nhóm nào nhận cảnh báo |
| Incident response | Mức ưu tiên, đường escalation và vai trò chỉ huy sự cố |
| Backup và recovery | Tần suất backup, kiểm thử restore, RTO/RPO phù hợp |
| Change management | Mức kiểm tra, phê duyệt và kế hoạch rollback |
| Capacity | Dự phòng, giới hạn tài nguyên và kiểm tra tải |
| Documentation | Runbook, sơ đồ phụ thuộc, liên hệ và quy trình khôi phục |
| Review | Tần suất đánh giá owner, criticality, SLO và metadata |

Không nên tự động gán một RTO, RPO hoặc SLO cụ thể chỉ từ nhãn `C1` hay `C2` nếu tổ chức chưa định nghĩa ma trận chính sách tương ứng. Criticality là đầu vào để thỏa thuận yêu cầu, còn các mục tiêu cần được chủ sở hữu nghiệp vụ và kỹ thuật xác nhận.

### 5.4. Đánh giá criticality ở đúng cấp

Một database có thể phục vụ nhiều dịch vụ với mức độ quan trọng khác nhau. Khi đó, cần xác định criticality của database dựa trên tác động của các consumer và cách kiến trúc xử lý sự cố. Không nên chỉ sao chép nhãn của một dịch vụ sang mọi tài nguyên phụ thuộc.

Nếu một tài nguyên dùng chung phục vụ nhiều consumer, có thể xác định mức quan trọng theo tác động lớn nhất đã được xác minh, hoặc lưu quan hệ consumer để đánh giá theo kịch bản. Quy tắc phải rõ để tránh một tài nguyên bị nâng mức tùy tiện hoặc bị đánh giá thấp vì chỉ nhìn một consumer.

## 6. Biểu diễn thông tin hỗ trợ

Thông tin hỗ trợ giúp người dùng và người vận hành biết cách tìm trợ giúp, xử lý sự cố và hiểu giới hạn hỗ trợ. Đây là phần metadata cần thiết để self-service không kết thúc ở thời điểm tài nguyên được cấp phát.

### 6.1. Những trường hỗ trợ nên có

| Trường | Nội dung và mục đích |
|---|---|
| `supportGroup` | Nhóm tiếp nhận yêu cầu hoặc sự cố theo phạm vi đã thống nhất |
| `supportChannel` | Kênh hỗ trợ chính thức, ví dụ portal hoặc group alias |
| `onCall` | Liên kết đến lịch trực hoặc hệ thống paging có kiểm soát truy cập |
| `supportHours` | Khung giờ hỗ trợ và múi giờ áp dụng |
| `escalationPolicy` | Hướng dẫn chuyển cấp khi không nhận được phản hồi hoặc mức độ ảnh hưởng tăng |
| `runbook` | Tài liệu hướng dẫn chẩn đoán và xử lý tình huống thường gặp |
| `dashboard` | Bảng điều khiển theo dõi sức khỏe và hiệu năng |
| `logs` hoặc `tracing` | Liên kết đến hệ thống log và trace nếu người dùng được phép truy cập |
| `serviceLevel` | Tham chiếu đến SLO hoặc thỏa thuận hỗ trợ đã công bố |
| `knownLimitations` | Giới hạn, hành vi đặc biệt và trường hợp không được hỗ trợ |

Không phải mọi tài nguyên đều cần mọi trường. Một queue dùng chung có thể liên kết đến runbook và dashboard của nền tảng; một dịch vụ ứng dụng cần thêm tài liệu nghiệp vụ, on-call của application team và hướng dẫn rollback.

### 6.2. Liên kết thay vì sao chép thông tin thay đổi thường xuyên

Lịch trực, thành viên nhóm, dashboard và runbook có thể thay đổi thường xuyên. Nếu sao chép danh sách người trực hoặc số điện thoại vào từng tài nguyên, dữ liệu sẽ nhanh chóng lỗi thời.

Nên lưu tham chiếu ổn định đến nguồn có thẩm quyền, ví dụ team ID, group alias, URL lịch trực hoặc URL runbook. Hệ thống tiêu thụ metadata có thể hiển thị tên nhóm và trạng thái liên hệ hiện tại khi người dùng xem catalog.

Đường dẫn phải được kiểm tra định kỳ. Một URL tồn tại nhưng người dùng không có quyền truy cập vẫn không phải thông tin hỗ trợ hữu ích. Có thể kiểm tra liên kết, quyền truy cập và thời điểm xác minh tự động trong pipeline metadata.

### 6.3. Phân biệt hỗ trợ người dùng với hỗ trợ vận hành

Một tài nguyên có thể có nhiều kênh hỗ trợ:

- **Developer support:** câu hỏi về cách sử dụng API, template, quota hoặc workflow.
- **Service support:** vấn đề về hành vi của ứng dụng và nghiệp vụ do owning team xử lý.
- **Platform operations:** lỗi hạ tầng dùng chung, control plane hoặc hệ thống cấp phát do đội nền tảng xử lý.
- **Security support:** sự cố hoặc câu hỏi về quyền, secrets và chính sách bảo mật.

Nếu chỉ có một kênh chung, yêu cầu dễ bị chuyển vòng. Resource model nên làm rõ loại hỗ trợ và nhóm tiếp nhận đầu tiên, đồng thời cung cấp đường chuyển tiếp khi vấn đề thuộc trách nhiệm của nhóm khác.

## 7. Kết hợp bốn nhóm thông tin trong một resource descriptor

Một resource descriptor là bản mô tả có cấu trúc cho một đối tượng. Ví dụ dưới đây minh họa cách biểu diễn dịch vụ `orders-api` cùng owner, lifecycle, criticality và thông tin hỗ trợ:

```yaml
apiVersion: platform.example.io/v1
kind: Service
metadata:
  id: orders-api
  name: Orders API
  description: API xử lý vòng đời đơn hàng
  environment: production
  tags:
    - commerce
    - customer-facing
spec:
  ownership:
    owner: team-order-platform
    technicalOwner: team-order-platform
    businessOwner: product-order-management
  lifecycle:
    stage: active
    createdAt: "2025-04-12"
    lastReviewedAt: "2026-11-15"
  reliability:
    criticality: C2
    availabilityTarget: "99.9%"
    recoveryProfile: business-critical
  support:
    supportGroup: team-order-platform
    supportChannel: "https://support.example.internal/orders"
    onCall: "https://oncall.example.internal/schedules/orders"
    runbook: "https://docs.example.internal/runbooks/orders-api"
    dashboard: "https://observe.example.internal/d/orders-api"
    supportHours: "24x7 for production incidents"
  relations:
    dependsOn:
      - resource: orders-db
      - resource: orders-events
```

Các domain `platform.example.io` và URL ở trên chỉ là ví dụ. Schema thực tế cần được version hóa và kiểm tra theo hệ thống của tổ chức. Ví dụ cũng không thay thế tài liệu cấu hình thực thi của từng công cụ.

### 7.1. Đọc descriptor theo mục đích

- `metadata` nhận diện dịch vụ và cung cấp ngữ cảnh để tìm kiếm.
- `ownership` xác định nhóm chịu trách nhiệm ở góc nhìn kỹ thuật và nghiệp vụ.
- `lifecycle` cho biết dịch vụ đang được hỗ trợ và sử dụng ở giai đoạn nào.
- `reliability` lưu criticality và tham chiếu đến mục tiêu độ tin cậy đã thống nhất.
- `support` cung cấp đường liên hệ, lịch trực, runbook và dashboard.
- `relations` liên kết các tài nguyên phụ thuộc để đánh giá phạm vi ảnh hưởng.

Trong triển khai thực tế, có thể tách các phần này thành entity riêng hoặc tham chiếu đến catalog khác. Điều quan trọng là định nghĩa có thẩm quyền, không tạo bản sao mâu thuẫn.

### 7.2. Ví dụ descriptor cho một database

```yaml
apiVersion: platform.example.io/v1
kind: Database
metadata:
  id: orders-db
  name: Orders PostgreSQL
  environment: production
spec:
  ownership:
    owner: team-order-platform
    platformOperator: team-data-platform
  lifecycle:
    stage: active
    lastReviewedAt: "2026-11-15"
  reliability:
    criticality: C2
    backupProfile: standard-prod
    recoveryProfile: business-critical
  support:
    supportGroup: team-data-platform
    supportChannel: "https://support.example.internal/data-platform"
    runbook: "https://docs.example.internal/runbooks/postgres"
    dashboard: "https://observe.example.internal/d/orders-db"
  relations:
    consumedBy:
      - service: orders-api
```

Ở đây, `team-order-platform` chịu trách nhiệm về cách dịch vụ sử dụng và quản lý dữ liệu của mình; `team-data-platform` vận hành nền tảng database. Nếu xảy ra lỗi truy vấn do ứng dụng, application team điều tra; nếu cluster database gặp sự cố, data platform team tiếp nhận theo runbook. Cả hai nhóm cần có cơ chế phối hợp rõ.

## 8. Quy tắc kiểm tra và duy trì chất lượng metadata

Metadata chỉ đáng tin khi có quy tắc xác thực, nguồn dữ liệu và quy trình duy trì. Không nên xem việc điền đủ trường lúc tạo tài nguyên là bảo đảm rằng thông tin sẽ đúng mãi.

### 8.1. Quy tắc schema

Một schema có thể kiểm tra:

- Các trường bắt buộc theo loại tài nguyên và môi trường.
- Kiểu dữ liệu, định dạng ngày, enum và quy tắc đặt tên.
- `owner` và `supportGroup` tham chiếu đến nhóm tồn tại.
- `criticality` nằm trong tập giá trị được định nghĩa.
- `lifecycle.stage` là trạng thái hợp lệ và chuyển đổi được cho phép.
- URL hỗ trợ có định dạng đúng và có thể truy cập bởi đối tượng phù hợp.
- Các mốc thời gian hợp lý, ví dụ ngày retirement không sớm hơn ngày tạo.
- Quan hệ phụ thuộc trỏ đến entity tồn tại và không tạo vòng lặp trái với mô hình.

Trường bắt buộc có thể thay đổi theo môi trường. Một sandbox không nhất thiết cần lịch trực 24/7; một production service mức `C1` cần owner, escalation, runbook và yêu cầu khôi phục rõ ràng.

### 8.2. Quy tắc theo criticality và lifecycle

Ví dụ về policy:

| Điều kiện | Kiểm tra hoặc hành động |
|---|---|
| `environment=production` | Phải có owner, support route và thông tin vận hành tối thiểu |
| `criticality=C1` | Phải có on-call, runbook, dashboard và recovery profile đã được xác nhận |
| `lifecycle=deprecated` | Phải có ngày retirement dự kiến, thông tin thay thế và owner chịu trách nhiệm di chuyển |
| `lifecycle=decommissioning` | Phải có phê duyệt, kiểm tra phụ thuộc và kế hoạch xử lý dữ liệu |
| `lifecycle=retired` | Không được nhận yêu cầu cấp phát mới; quyền và liên kết vận hành cần được đóng theo chính sách |
| Owner không còn tồn tại | Tạo cảnh báo metadata và yêu cầu gán lại ownership |

Các hành động tự động cần có giới hạn an toàn. Ví dụ, phát hiện `owner` không hợp lệ nên tạo cảnh báo hoặc chặn một thay đổi có rủi ro phù hợp; không tự động xóa một dịch vụ production.

### 8.3. Nguồn dữ liệu có thẩm quyền

Không phải mọi trường đều nên được cập nhật từ cùng một nơi. Có thể xác định nguồn chính theo từng nhóm dữ liệu:

| Dữ liệu | Nguồn có thể là nguồn chính |
|---|---|
| Team ID và group alias | Hệ thống danh tính hoặc danh mục tổ chức |
| Repository và template version | Hệ thống quản lý mã nguồn |
| Resource configuration | Cloud API, IaC state hoặc hệ thống provisioning |
| Lifecycle decision | Quy trình quản lý sản phẩm hoặc change management |
| Criticality và mục tiêu nghiệp vụ | Chủ sở hữu nghiệp vụ phối hợp với kiến trúc/vận hành |
| On-call và support route | Hệ thống lịch trực và hỗ trợ |
| Dashboard và runbook | Hệ thống observability và tài liệu vận hành |

Catalog có thể tổng hợp các nguồn này, nhưng cần biết trường nào do ai quản lý và khi nào dữ liệu được đồng bộ. Tránh cho phép nhiều hệ thống cùng ghi một trường mà không có quy tắc phân xử.

### 8.4. Theo dõi độ mới và xác nhận định kỳ

Một số trường như owner, lifecycle và criticality có thể thay đổi khi nhóm tái tổ chức, sản phẩm thay đổi hoặc kiến trúc được cập nhật. Có thể lưu:

- `lastVerifiedAt`: thời điểm dữ liệu được xác nhận.
- `verifiedBy`: team hoặc quy trình đã xác nhận.
- `sourceOfTruth`: hệ thống nguồn của trường dữ liệu.
- `reviewDueAt`: thời điểm cần xem xét lại.

Tần suất review có thể khác nhau theo criticality. Tài nguyên `C1` cần được rà soát thường xuyên hơn sandbox. Khi metadata quá hạn, hệ thống có thể nhắc owner hoặc tạo tác vụ xác minh; không nên âm thầm coi dữ liệu cũ là chính xác.

### 8.5. Tránh metadata tự do và dữ liệu nhạy cảm

Không lưu password, API token, private key, secret hoặc dữ liệu cá nhân không cần thiết trong resource descriptor. Metadata có thể hiển thị trên catalog và được đồng bộ sang nhiều hệ thống, vì vậy cần xem nó như dữ liệu có phạm vi chia sẻ rộng hơn cấu hình bí mật.

Với thông tin hỗ trợ nhạy cảm, chỉ lưu tham chiếu có kiểm soát truy cập. Không đưa số điện thoại cá nhân hoặc lịch trực chi tiết vào trường công khai nếu hệ thống danh bạ hoặc paging đã cung cấp endpoint phù hợp.

## 9. Quy trình cập nhật metadata trong vòng đời tài nguyên

Metadata cần được cập nhật cùng với những sự kiện làm thay đổi trách nhiệm hoặc trạng thái của tài nguyên.

```mermaid
flowchart TD
    A[Khởi tạo yêu cầu tài nguyên] --> B[Thu thập owner, mục đích và criticality]
    B --> C[Validate schema và policy]
    C --> D{Đạt yêu cầu?}
    D -->|Không| E[Trả lỗi và hướng dẫn bổ sung]
    E --> B
    D -->|Có| F[Provision tài nguyên]
    F --> G[Đăng ký descriptor vào catalog]
    G --> H[Kiểm tra support links và quan hệ]
    H --> I[Theo dõi và review định kỳ]
    I --> J{Có thay đổi vòng đời hoặc owner?}
    J -->|Có| K[Cập nhật metadata và xác minh]
    K --> I
    J -->|Ngừng sử dụng| L[Kiểm tra phụ thuộc, dữ liệu và phê duyệt]
    L --> M[Decommission và xác nhận retired]
```

Các điểm kích hoạt cập nhật thường gồm:

- Tạo dịch vụ hoặc tài nguyên mới.
- Thay đổi owning team hoặc support group.
- Chuyển môi trường hoặc thay đổi criticality.
- Bắt đầu deprecation hoặc thay thế tài nguyên.
- Thay đổi SLO, recovery profile hoặc lịch trực.
- Hoàn tất migration hoặc decommission.
- Review định kỳ phát hiện thông tin không còn đúng.

Nên tự động cập nhật các trường có nguồn dữ liệu đáng tin cậy và yêu cầu owner xác nhận các quyết định cần con người. Ví dụ, hệ thống có thể đồng bộ group alias từ identity provider, nhưng thay đổi criticality cần đánh giá tác động và xác nhận của người có thẩm quyền.

## 10. Sử dụng metadata trong các năng lực của IDP

### 10.1. Service catalog và khám phá

Catalog có thể dùng owner, lifecycle, criticality và support information để lọc, hiển thị và điều hướng. Người dùng có thể tìm các dịch vụ đang active, xem nhóm sở hữu, mở runbook hoặc biết dịch vụ đã deprecated để chọn giải pháp thay thế.

### 10.2. Self-service API và template

Khi tạo tài nguyên, API có thể yêu cầu owner, môi trường và mục đích; template có thể điền các giá trị mặc định hợp lệ. Workflow kiểm tra policy dựa trên criticality, môi trường và loại tài nguyên. Khi hoàn tất, descriptor được đăng ký hoặc cập nhật trong catalog.

### 10.3. Guardrail và policy-as-code

Policy có thể ngăn tạo tài nguyên production không có owner, yêu cầu thông tin hỗ trợ cho criticality cao hoặc không cho phép cấp phát mới từ một resource đã retired. Điều kiện phải được giải thích rõ và cung cấp cách khắc phục.

### 10.4. Incident response và observability

Khi có cảnh báo, hệ thống có thể dùng resource ID để tìm owner, on-call, criticality, dashboard và runbook. Quan hệ phụ thuộc giúp xác định dịch vụ chịu ảnh hưởng. Điều này rút ngắn thời gian tìm người và thu thập ngữ cảnh ban đầu.

### 10.5. Quản lý chi phí và vòng đời

Owner và product metadata giúp phân bổ chi phí, yêu cầu xác nhận tài nguyên chưa sử dụng và tìm những thành phần đã hết vòng đời. Lifecycle cho phép lập kế hoạch deprecation, migration và decommission theo nhóm chịu trách nhiệm.

## 11. Những sai lầm thường gặp

- **Dùng tên cá nhân làm owner duy nhất:** thông tin nhanh lỗi thời khi nhân sự thay đổi. Hãy dùng team ID ổn định và liên kết danh bạ khi cần.
- **Gán một owner chung cho mọi tài nguyên:** trách nhiệm thực tế bị che khuất và cảnh báo chuyển sai nhóm. Hãy phân biệt owner dịch vụ với nhóm vận hành hạ tầng.
- **Trộn lifecycle với trạng thái sức khỏe:** tài nguyên `active` có thể đang `unavailable`; tài nguyên `deprecated` vẫn có thể `healthy`. Hãy dùng các trường riêng.
- **Dùng criticality thay cho data classification:** mức tác động nghiệp vụ và độ nhạy cảm dữ liệu là hai chiều khác nhau. Cần mô hình hóa riêng.
- **Gán criticality theo môi trường:** không phải mọi dịch vụ production có cùng tác động. Hãy đánh giá theo kịch bản nghiệp vụ và phụ thuộc.
- **Chỉ lưu link mà không kiểm tra:** runbook hoặc dashboard không truy cập được sẽ không giúp khi xảy ra sự cố. Cần kiểm tra liên kết và quyền định kỳ.
- **Cho phép metadata tự do:** giá trị không thống nhất khiến lọc và policy thất bại. Hãy dùng enum, ID tham chiếu và schema có version.
- **Không cập nhật khi chuyển owner hoặc ngừng dịch vụ:** catalog nhanh chóng mất độ tin cậy. Hãy gắn cập nhật metadata với workflow thay đổi.
- **Lưu bí mật trong descriptor:** dữ liệu có thể bị đồng bộ rộng. Hãy lưu secret trong hệ thống chuyên dụng và chỉ tham chiếu khi cần.
- **Bắt mọi tài nguyên điền cùng một bộ trường:** tạo gánh nặng cho tài nguyên đơn giản và dữ liệu giả. Hãy áp dụng yêu cầu theo loại tài nguyên, môi trường và criticality.

## 12. Checklist cho một resource descriptor sẵn sàng vận hành

Trước khi đưa một tài nguyên vào catalog hoặc cho phép sử dụng qua self-service, hãy kiểm tra:

- [ ] Tài nguyên có ID ổn định, loại và môi trường rõ ràng.
- [ ] Owner tham chiếu đến nhóm tồn tại và đã nhận trách nhiệm.
- [ ] Vai trò owner, technical owner, business owner và support group được phân biệt khi cần.
- [ ] Lifecycle phản ánh đúng giai đoạn quản lý; operational state được lưu riêng.
- [ ] Criticality có định nghĩa và được xác nhận theo tác động nghiệp vụ.
- [ ] Yêu cầu về availability, recovery và data classification được quản lý ở các trường phù hợp.
- [ ] Kênh hỗ trợ, lịch trực, runbook và dashboard có liên kết hợp lệ.
- [ ] Quan hệ phụ thuộc và consumer quan trọng được khai báo.
- [ ] Schema, policy và quy tắc chuyển trạng thái được kiểm tra tự động.
- [ ] Nguồn dữ liệu có thẩm quyền và thời điểm xác minh được ghi nhận.
- [ ] Có quy trình review, chuyển owner, deprecation và retirement.
- [ ] Descriptor không chứa secret hoặc dữ liệu nhạy cảm không cần thiết.

Biểu diễn đúng ownership, lifecycle, criticality và support information giúp resource model trở thành nền tảng chung cho khám phá, tự phục vụ, quản trị và vận hành. Khi metadata có định nghĩa rõ, nguồn đáng tin cậy và quy trình cập nhật, lập trình viên biết mình đang sử dụng tài nguyên nào, ai chịu trách nhiệm và cần làm gì tiếp theo; đội nền tảng cũng có cơ sở để áp dụng chính sách và cải tiến dịch vụ một cách nhất quán.
