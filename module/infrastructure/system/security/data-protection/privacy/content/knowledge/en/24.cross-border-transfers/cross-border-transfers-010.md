# Kiểm tra cấu hình vùng triển khai

Một nền tảng học tập triển khai cơ sở dữ liệu người học ở một vùng cloud đã được chọn. Nhóm kỹ thuật thấy trường `region` trong file cấu hình đúng giá trị, dashboard nhà cung cấp hiển thị đúng vùng, nên đánh dấu **“Dữ liệu không ra ngoài vùng triển khai”**. Vài tuần sau, họ phát hiện hệ thống APM gửi log có email tới một endpoint khác, backup được sao chép sang vùng dự phòng, tính năng AI gửi bài làm qua một API riêng, còn đội hỗ trợ của vendor có thể truy cập thông tin từ một quốc gia khác.

Không nhất thiết mọi hoạt động kể trên đều bị cấm: điều đó phụ thuộc **dữ liệu, vai trò các bên, mục đích, luật và cơ chế chuyển giao áp dụng**. Tuy nhiên, kết luận ban đầu của đội kỹ thuật là **chưa đủ bằng chứng**. Một tham số `region` chỉ mô tả một phần của hệ thống; nó không chứng minh mọi bản sao, luồng xử lý, đường hỗ trợ và quyền truy cập đều nằm trong phạm vi đã đánh giá.

**Kiểm tra cấu hình vùng triển khai** là quy trình xác định và chứng minh **dịch vụ nào lưu hoặc xử lý loại dữ liệu nào, ở vùng nào, khi nào, qua bên nhận và đường truy cập nào**, sau đó đối chiếu kết quả với **thiết kế đã phê duyệt, điều kiện quyền riêng tư và cơ chế kiểm soát kỹ thuật**. Quá trình gồm kiểm kê, kiểm tra cấu hình, xem kiến trúc, quan sát runtime, thử kịch bản sai lệch, vận hành cảnh báo và quản trị thay đổi.

Bài thuộc chương **Chuyển dữ liệu xuyên biên giới** của module **SECURITY_DATA_PROTECTION_PRIVACY**, trong lộ trình tìm hiểu bảo vệ quyền riêng tư suốt vòng đời dữ liệu: xác định mục đích, tối thiểu hóa dữ liệu, thông báo minh bạch, quyền của chủ thể, *Privacy by Design*, chia sẻ và bên xử lý, lưu giữ/xóa dữ liệu, cùng đánh giá tác động quyền riêng tư.

> **Lưu ý pháp lý quan trọng:** “Dữ liệu lưu trong nước”, “xử lý tại một vùng”, “có người từ nước khác truy cập”, “chuyển dữ liệu xuyên biên giới” và “đáp ứng yêu cầu pháp luật” **không phải những khái niệm đồng nghĩa**. Phạm vi hoạt động nào được coi là chuyển giao, yêu cầu về nơi lưu, bên nhận, hợp đồng, cơ chế chuyển, thông báo, đánh giá tác động hay nghĩa vụ khác phụ thuộc **quy định pháp luật hiện hành và bối cảnh cụ thể**. Các vùng, quốc gia, trường cấu hình và ví dụ trong bài **không tạo kết luận pháp lý rằng một khu vực luôn hợp lệ hoặc bị cấm**. Người có trách nhiệm về pháp lý/privacy phải xác nhận điều kiện áp dụng cho từng luồng.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **cloud region, availability zone, địa điểm lưu, địa điểm xử lý, nơi truy cập từ xa và việc chuyển dữ liệu**.
2. Hiểu tại sao cấu hình vùng của database **không đủ** để kết luận vị trí của log, backup, CDN, AI, data warehouse hay subprocessor.
3. Lập bản đồ **dữ liệu – dịch vụ – môi trường – mục đích – vùng – bên nhận – quyền** cho một nền tảng có nhiều thành phần.
4. Xác định điều kiện pháp lý/privacy cần được xem xét **trước khi cho phép** một luồng xử lý hoặc chuyển dữ liệu mới.
5. Thiết lập danh sách vùng được phê duyệt **theo hoạt động và loại dữ liệu**, không dùng một global allowlist cho mọi mục đích.
6. Kiểm tra cấu hình **IaC, cloud console, database replica, backup, object storage, queue, log, KMS, workload AI và vendor API**.
7. Thiết kế guardrail phát hiện resource hoặc endpoint ngoài scope, với **phân quyền sửa, ngoại lệ có hạn và không bỏ qua quyết định chuyên môn**.
8. Kiểm tra failover, disaster recovery, restore, cross-region replication, support access và tác vụ bất đồng bộ.
9. Sử dụng test case, manifest, bằng chứng runtime và cảnh báo để phát hiện drift sau phát hành.
10. Giải quyết tình huống nền tảng học tập đa tenant muốn triển khai tại vùng đã chọn nhưng có các dịch vụ phụ ở nhiều nơi.

## 2. Từ vựng vùng triển khai dễ bị nhầm lẫn

### 2.1. Region

Trong nhiều nền tảng cloud, *region* là một đơn vị địa lý hoặc khu vực hạ tầng được nhà cung cấp định nghĩa. Region có thể có mã kỹ thuật như `region-a` hoặc một mã đặc thù của nhà cung cấp.

**Không suy vùng kỹ thuật bằng tên gần giống địa danh.** Cần xác nhận nhà cung cấp định nghĩa region, nơi lưu và phạm vi của **dịch vụ cụ thể** ra sao.

### 2.2. Availability zone (AZ)

AZ thường là một phần hoặc miền hạ tầng riêng trong một region, tùy cách nhà cung cấp định nghĩa. Đa AZ **khác** đa region. Phân bố giữa nhiều AZ có thể tăng khả năng sẵn sàng nhưng không đủ để xác định mọi hoạt động xử lý đều ở một vị trí pháp lý cụ thể.

### 2.3. Data residency

*Data residency* nói đến **nơi dữ liệu tồn tại/lưu trú** theo một khung nghĩa cụ thể. Cần hỏi nó áp dụng cho **primary storage, bản sao, backup, metadata, log, dữ liệu dẫn xuất hay tất cả những loại nào**.

Một cam kết chỉ nói “customer content at rest resides in region X” có thể không bao phủ **telemetry, service-generated data, nhân viên support hoặc tuyến xử lý**.

### 2.4. Data processing location

Địa điểm xử lý bao gồm nơi hệ thống **phân tích, biến đổi, suy luận, lập chỉ mục, kiểm tra, truyền hoặc thực hiện thao tác trên dữ liệu**. Compute có thể khác vùng database.

### 2.5. Remote access location

Một nhân viên hỗ trợ hoặc subprocessor có thể truy cập dữ liệu qua mạng từ nơi khác mà **không tạo một bản sao database cố định**. Điều này có thể vẫn liên quan đến phân tích chuyển dữ liệu, quyền và bảo mật theo luật áp dụng.

### 2.6. Data localization

Một số chế độ pháp lý hoặc yêu cầu hợp đồng đặt điều kiện **lưu trữ hoặc xử lý tại địa điểm nhất định**. Phạm vi, loại dữ liệu, ngoại lệ, thời điểm và cách chứng minh **khác nhau**; không tự hiểu “localization” luôn đòi mọi packet, secret và metadata đều không rời quốc gia.

### 2.7. Cross-border transfer và onward transfer

*Cross-border transfer* thường đề cập một hoạt động chuyển hoặc cho tiếp cận dữ liệu qua ranh giới pháp lý **theo cách được luật áp dụng định nghĩa**. *Onward transfer* là việc dữ liệu tiếp tục được chuyển đến bên/địa điểm khác sau bên nhận đầu.

**Một đường truyền mạng vượt biên không tự đủ để kết luận có hoặc không có nghĩa vụ chuyển giao**; cần phân tích vai trò, dữ liệu, bên nhận và luật liên quan.

### 2.8. Những cặp cần tách rõ

| Hai khái niệm | Khác nhau ở đâu? |
| --- | --- |
| Region của app và region của database | Compute và storage có thể đặt ở nơi khác. |
| Primary và replica | Replica có thể nhân bản sang vùng riêng. |
| Storage và processing | Dữ liệu được giữ ở một nơi nhưng xử lý ở nơi khác. |
| Encryption key region và data region | Vị trí khóa không chứng minh mọi dữ liệu cùng vùng. |
| Country và cloud region | Region là cấu trúc của nhà cung cấp, không tự là kết luận pháp lý. |
| Endpoint URL và nơi xử lý | DNS/proxy/API gateway có thể định tuyến khác location tưởng tượng. |
| “Không export file” và “không có transfer” | API call, remote access, log và support vẫn có thể liên quan. |
| Cấu hình mong muốn và trạng thái đang chạy | IaC có thể khác tài nguyên được tạo thủ công hoặc cấu hình dịch vụ thực tế. |

## 3. Bài toán kiểm tra phải bắt đầu bằng dữ liệu, không bắt đầu bằng cloud console

Một người quản trị có thể kiểm tra tất cả instance ở region X rồi báo thành công; nhưng **không biết dữ liệu cá nhân đi qua các dịch vụ nào** thì danh sách instance đó thiếu ý nghĩa.

### 3.1. Sáu câu hỏi trước khi kiểm tra cấu hình

1. **Dữ liệu gì?** Hồ sơ người học, bài làm, tiến độ, event, token, log, dữ liệu suy luận.
2. **Của ai?** Người học, nhân viên, trẻ em, giảng viên, bên thứ ba trong tài liệu.
3. **Dùng cho mục đích gì?** Vận hành học, hỗ trợ, bảo mật, phân tích, AI, marketing khi phù hợp.
4. **Đi qua những hệ thống nào?** App, queue, DB, object store, search, backup, CDN, APM, vendor.
5. **Ai được tiếp cận?** Principal nội bộ, customer admin, vendor, subprocessor, support từ xa.
6. **Điều kiện địa điểm và chuyển giao đã được đánh giá là gì?** Pháp luật, hợp đồng, thông báo, quyền và quyết định nội bộ có phạm vi.

### 3.2. Cùng một dữ liệu có thể có nhiều luồng

Ví dụ một email của người học có thể xuất hiện trong:

- Database tài khoản chính.
- Cache phiên hoặc index tìm kiếm.
- Request tới dịch vụ gửi email.
- Trace lỗi tạo tài khoản.
- Báo cáo hỗ trợ có đính kèm CSV.
- Dữ liệu khôi phục, bản chụp hoặc backup.
- Data warehouse phục vụ phân tích khi được phép.
- Vendor ticket nếu kỹ sư copy thông tin.

**Địa điểm của bản gốc không xác định địa điểm của các bản sao.**

### 3.3. Ma trận inventory tối thiểu

| Data category | Nguồn và mục đích | Đường tiếp nhận | Những nơi phải kiểm tra |
| --- | --- | --- | --- |
| Email tài khoản | Đăng nhập, thông báo phù hợp | API đăng ký | DB, log, email vendor, backup, cache. |
| Tiến độ khóa học | Tiếp tục bài học, phản hồi giảng viên | Learning API | Primary, replica, queue, analytics, export. |
| Bài làm/file | Chấm/đưa phản hồi theo điều kiện | Upload | Object store, CDN, scanner, AI nếu có, backup. |
| Nhật ký an ninh | Vận hành và ứng phó sự cố | Gateway/agents | APM/SIEM, alert, support, archive. |
| Kết quả suy luận | Tính năng cá nhân hóa nếu được đánh giá | AI adapter | Model API, output store, vector index, logs. |
| Quyết định quyền/lựa chọn | Thực thi hoạt động theo mục đích | Rights/consent service | State store, queue, recipient coordination, backup. |
| Dữ liệu nhân viên | Quản trị/học tập doanh nghiệp | Tenant import | HR integration, report, export, vendor support. |

Không ghi “non-personal” chỉ vì một cột có mã thay tên. Khả năng nhận diện phải được đánh giá theo ngữ cảnh và nguồn kết hợp.

## 4. Bản đồ vùng theo toàn vòng đời dữ liệu

### 4.1. Các pha cần nhìn

Một data flow liên quan tới vùng triển khai thường trải qua:

1. **Thu và gửi lên:** browser/mobile, DNS, edge, CDN, WAF, API gateway.
2. **Xử lý trước lưu:** validation, upload scanner, service compute, enrichment.
3. **Lưu chính:** database, object store, cache, index.
4. **Xử lý sau lưu:** queue, batch, reporting, ETL, AI.
5. **Dùng tiếp/chia sẻ:** vendor, API đối tác, admin portal, export.
6. **Sao lưu/khôi phục:** snapshot, backup, replicas, DR.
7. **Quan sát và hỗ trợ:** log, trace, metrics, alerts, service tickets.
8. **Kết thúc vòng đời:** xóa, archive, giữ chứng cứ phù hợp, offboarding.

### 4.2. Lược đồ data flow minh họa

~~~mermaid
flowchart TD
    U["Người học / trình duyệt"] --> E["Edge, DNS, CDN, WAF"]
    E --> API["API / compute vùng triển khai"]
    API --> DB["Primary database"]
    API --> OBJ["Object storage: bài làm"]
    API --> Q["Queue / event"]
    DB --> REPL["Replica / search index"]
    DB --> BK["Backup / DR"]
    Q --> JOB["Worker / ETL"]
    JOB --> WH["Warehouse / BI"]
    API --> OBS["Log, tracing, APM / SIEM"]
    OBJ --> SCAN["Scanner / media processor"]
    API --> AI["AI/vendor API nếu có"]
    AI --> SUB["Subprocessor và log vendor"]
    S["Quyết định purpose / luật / privacy / region"] -.-> API
    S -.-> Q
    S -.-> BK
    S -.-> OBS
    S -.-> AI
    I["Định danh / support / admin"] --> API
    I --> DB
~~~

**Mỗi nút và mũi tên là một mục cần kiểm tra địa điểm**, không phải khẳng định chúng phải có mặt hoặc đặt khác vùng. Công cụ có thể triển khai nhiều dịch vụ trong một region; cũng có thành phần “global” không bảo đảm phạm vi theo cách kỳ vọng.

### 4.3. Cần biểu diễn gì trong data map?

Với mỗi luồng: mã hệ thống, loại dữ liệu, nhóm chủ thể, mục đích, source/destination, region mong muốn, region quan sát được, bên quyết định/bên xử lý, subprocessor, vai trò truy cập từ xa, nơi log, nơi backup, thời gian lưu, cơ chế xóa và người chịu trách nhiệm.

## 5. Định nghĩa “phạm vi vùng được phép” cho đúng hoạt động

### 5.1. Không tạo một allowlist cho mọi thứ rồi coi xong

Có thể tổ chức có **nhiều quy tắc địa điểm** theo loại dữ liệu hoặc mục đích đã được đánh giá. Ví dụ một dịch vụ gửi email có thể cần tuyến xử lý và bên nhận khác hệ thống lưu bài làm.

Thiết kế nên tách:

- `storage_region_policy` cho từng data class.
- `processing_region_policy` cho từng workload.
- `backup_and_replication_policy`.
- `support_access_policy`.
- `recipient_and_transfer_policy` cho vendor/subprocessor.
- `logging_telemetry_policy`.
- `allowed_fallback_or_dr_regions` khi có điều kiện phù hợp.

Tất cả phải được **ràng buộc bởi đánh giá pháp lý và privacy**, không chỉ mong muốn kỹ thuật.

### 5.2. Phân biệt desired, approved và observed

| Loại trạng thái | Ý nghĩa | Bằng chứng |
| --- | --- | --- |
| **Desired** | Kiến trúc mong muốn. | Design docs, ADR, IaC. |
| **Approved** | Phạm vi đã được người có thẩm quyền chấp thuận theo điều kiện. | Decision record, hợp đồng, đánh giá. |
| **Configured** | Các tham số hiện khai báo. | IaC state, cloud console, runtime config. |
| **Observed** | Dịch vụ thật đang chạy/gửi dữ liệu ở đâu. | Resource inventory, network trace, audit, test DR. |
| **Verified** | Kết luận đối chiếu điều kiện với thực tế trong phạm vi rõ. | Kết quả test, review và hạn đánh giá lại. |

Một hệ thống có `desired = approved` nhưng `observed` khác **không được tự coi là đạt**.

### 5.3. Một ngoại lệ cần phạm vi và hiệu lực

Nếu có chuyển dữ liệu để khôi phục khẩn cấp hoặc nhà cung cấp cụ thể, quyết định cần ghi mục đích, loại dữ liệu, điều kiện, bên nhận, thời hạn, ai phê duyệt và cách giám sát. Không nên tồn tại ngoại lệ `allow_any_region_forever` để “đỡ làm khó vận hành”.

## 6. Cổng pháp lý và quyền riêng tư trước cổng cấu hình

### 6.1. Cấu hình vùng là kiểm soát kỹ thuật

Việc chọn vùng có thể giúp đáp ứng một **điều kiện được xác định**, nhưng **không tự tạo căn cứ để xử lý hoặc chuyển dữ liệu**. Cần xác định ai đang gửi, ai nhận, vai trò, mục đích, dữ liệu và nghĩa vụ theo luật áp dụng.

### 6.2. Bộ câu hỏi bắt buộc về ngữ cảnh

1. Hoạt động xử lý và mục đích đã được định nghĩa chưa?
2. Loại dữ liệu nào có thể chịu yêu cầu đặc thù theo luật/hợp đồng?
3. Bên gửi, bên nhận, bên xử lý phụ và pháp nhân nào tham gia?
4. Nơi lưu, nơi xử lý, remote support và onward transfer thực tế ra sao?
5. Hoạt động nào được coi là chuyển dữ liệu theo chế độ pháp lý liên quan?
6. Cơ sở, cơ chế, thủ tục hoặc điều kiện chuyển nào cần được xem xét?
7. Nghĩa vụ minh bạch, quyền của chủ thể và tác động có được đánh giá?
8. Có yêu cầu đánh giá tác động, hồ sơ, thông báo hoặc bước phê duyệt riêng không?
9. Nếu vendor đổi vùng hoặc subprocessor, điều kiện còn đúng không?
10. Nếu không đủ điều kiện, có thể **ngừng, giảm dữ liệu hoặc chọn kiến trúc khác** không?

### 6.3. Không đánh đồng lưu tại chỗ với không có chia sẻ

Một DB ở một quốc gia có thể cho phép vendor từ nơi khác truy vấn dữ liệu. Ngược lại, chuyển qua mạng trong cùng hệ thống không tự được phân loại bằng một nhãn duy nhất cho mọi luật. Cần **phân tích cụ thể theo vai trò, nơi tiếp cận, mục đích và điều kiện**.

### 6.4. Không chờ cloud resource có dữ liệu rồi mới hỏi Legal

Cần thực hiện đánh giá trước khi **dữ liệu cá nhân thật** được đưa đến luồng mới. Một test có dữ liệu giả có thể hỗ trợ kỹ thuật, nhưng không thay quyết định khi bật production.

## 7. Kiểm tra cấu hình vùng mặc định trong cloud

### 7.1. Default region thường chỉ là lựa chọn cho một công cụ

CLI, SDK, IaC provider hoặc bảng điều khiển có thể chọn vùng mặc định cho các lời gọi. Nhưng:

- Resource có thể được tạo với tham số vùng riêng.
- Một số dịch vụ có phạm vi global hoặc multi-region.
- Tool hoặc account khác có default khác.
- Feature mới có thể chọn vùng khác nếu cấu hình rỗng.
- Resource cũ không tự di chuyển khi đổi default.
- Bên nhận và đường log có thể độc lập với default.

**Một biến môi trường `DEFAULT_REGION` không chứng minh toàn bộ tài nguyên đúng vùng.**

### 7.2. Kiểm kê theo account, project, subscription và môi trường

Đừng chỉ kiểm tra production account chính. Cần biết:

- Dev/staging/test có vô tình dùng bản sao production không?
- Các project của team AI, BI, security, support dùng vùng nào?
- Resource do vendor managed service tạo có xuất hiện ở account khác không?
- Tài nguyên được tạo thủ công ngoài IaC có bị bỏ sót không?
- Có account khôi phục/DR chỉ chạy khi sự cố không?
- Có đường multi-tenant/shared infrastructure cần scope riêng không?

### 7.3. Global service không phải “không có dữ liệu”

DNS, identity, certificate, monitoring hoặc management plane có thể là dịch vụ có phạm vi toàn cầu theo kiến trúc nhà cung cấp. Cần đọc **đặc tính dịch vụ cụ thể** và dữ liệu được xử lý: record name, IP, user identifier, request metadata, token và audit.

Không khẳng định mọi dịch vụ global đều lưu dữ liệu cá nhân ở ngoài vùng; cũng không mặc định chúng đều đáp ứng mọi yêu cầu vùng.

### 7.4. Cấu hình endpoint chính xác

Có thể cần endpoint riêng theo vùng cho API hoặc vendor. Một hostname như `api.vendor.example` không đủ bằng chứng nơi xử lý. Cần đối chiếu **tài liệu, cấu hình dịch vụ, request thực tế, vùng xử lý cam kết và các đường phụ**.

## 8. Infrastructure as Code và policy-as-code

### 8.1. Vì sao kiểm tra IaC?

IaC giúp mô tả dự kiến: nơi triển khai compute, database, storage, queue, KMS và nơi sao lưu. Có thể review trước khi tạo resource và phát hiện thay đổi vùng trong pull request.

Nhưng **IaC không phải nguồn duy nhất**: có console changes, autoscaling, managed resources, external vendor và trạng thái runtime.

### 8.2. Các kiểm tra cấu hình nên có

- Vùng được khai báo rõ ở từng provider/module cần thiết.
- Không dùng wildcard region khi scope yêu cầu giới hạn.
- Không có resource chứa dữ liệu cá nhân được tạo ở vùng chưa duyệt.
- Database replica, object replication và backup destination được liệt kê.
- KMS/key-service phù hợp với dữ liệu và điều kiện đã đánh giá.
- Log exporter, monitoring workspace và object archive được gắn region.
- Môi trường tạm không chứa bản sao dữ liệu thật ngoài phạm vi.
- DR/failover không tự hoạt động ở region chưa được đánh giá.
- Service có tính năng global/multi-region được đánh dấu **cần thẩm định riêng**.
- Ngoại lệ có owner, ticket, scope và hạn.

### 8.3. Mẫu policy-as-code ý niệm

~~~yaml
# MẪU HỌC TẬP — không phải cú pháp policy engine của cloud nào.
policy_id: learning-data-location-demo-v1
status: illustrative_not_approved
data_class: learner_personal_records
purpose_scope:
  - learning-service-delivery
environment_scope:
  - production
desired:
  primary_storage_region: region-approved-A
  workload_processing_regions:
    - region-approved-A
  backup_regions:
    - region-approved-A
  telemetry_regions:
    - region-approved-A
  vendor_api_recipients: []
deny_by_default:
  unlisted_new_regions: true
  unreviewed_cross_region_replication: true
  new_vendor_endpoint_without_review: true
review_required:
  - global_service_with_personal_data
  - remote_support_from_unassessed_location
  - new_subprocessor_or_transfer
  - disaster_recovery_region_change
  - new_ai_workload_or_log_sink
approval_ref: pending_real_review
owner: learning-data-governance
example_only: true
~~~

### 8.4. Lưu ý về “deny by default”

Chặn resource ngoài danh sách có thể giảm sai cấu hình, nhưng **không được phá hỏng khả năng khôi phục dịch vụ không có phương án dự phòng**. Thiết kế DR/khẩn cấp từ trước với scope và điều kiện rõ; không tạo đường `allow_all_regions` khi stress.

### 8.5. Kết hợp pre-deploy và post-deploy

- **Pre-deploy:** static analysis IaC, policy evaluation, code review.
- **Deploy-time:** quyền tạo tài nguyên, hạn vùng, kiểm tra resource spec.
- **Post-deploy:** inventory tài nguyên thật, cấu hình dịch vụ, network và event.
- **Periodic:** drift detection, vendor change, test restore/failover.
- **Decommission:** xóa bản tạm, thu hồi quyền và xác minh dữ liệu không còn ngoài vòng đời.

**Chỉ kiểm tra trước khi merge là chưa đủ nếu một thay đổi console có thể làm lệch trạng thái chạy.**

## 9. Database: primary, replica, search và cache

### 9.1. Primary database

Kiểm tra cả **vùng, instance/cluster, storage, data encryption, read endpoint, quản trị và backup policy**. Một endpoint database ở vùng đúng chưa chứng minh log, backup hoặc replica cùng vùng.

### 9.2. Read replica và multi-region database

Một replica có thể được tạo để giảm độ trễ hoặc phục hồi. Cần xác định **nơi bản sao thực sự tồn tại, dữ liệu được replicate, ai đọc được và cách ngừng replication**.

Một số database cung cấp tính năng global/multi-region, read cache hoặc failover tự động. Không bật mặc định nếu chưa biết phạm vi xử lý thực tế và điều kiện liên quan.

### 9.3. Search index và vector database

Search index có thể chứa tên, nội dung bài tập hoặc embedding liên kết người học. Kiểm tra **index cluster, snapshot, ingest pipeline, query logs và replication**, không tự coi index “chỉ là dữ liệu phụ”.

### 9.4. Cache và session store

Cache có thể chứa object người học, token, kết quả bài kiểm tra hoặc dữ liệu nhạy cảm trong key/value. Xác định region, cross-region cache, TTL, eviction, snapshot và quyền debug.

Không dùng key dạng email/số điện thoại nếu có cách dùng mã phù hợp; bản thân tên key có thể xuất hiện trong log.

### 9.5. Connection pooling và read routing

Một router đọc có thể điều hướng query sang replica khác vùng. Cần thử **đường xử lý thật của các loại request**, không chỉ đường ghi. Nếu có failover, xem routing thay đổi thế nào.

### 9.6. Chỉ số kiểm tra hữu ích

- Resource region và trạng thái health.
- Replication topology và destination.
- Snapshot/backup locations.
- Active connection endpoints.
- Query/slow-log destination.
- Dữ liệu trong index/cache có thuộc nhóm được đánh giá không.
- Hạn và quyền đọc của tài khoản admin, vendor/support.

## 10. Backup, snapshot, DR và failover

### 10.1. Vùng backup có thể khác vùng primary

Khôi phục có thể là mục tiêu hợp lệ của tổ chức, nhưng việc sao chép dữ liệu sang vùng dự phòng cần được **đánh giá và ghi rõ**. Cấu hình “cross-region backup enabled” không được coi là một chi tiết vô hại.

### 10.2. Phân biệt các lớp bản sao

| Bản sao | Câu hỏi |
| --- | --- |
| Backup tự động | Nơi lưu, thời hạn, quyền, bản mã hóa, điều kiện restore? |
| Snapshot thủ công | Ai tạo, lưu ở đâu, có quên xóa bản test? |
| Cross-region replication | Dữ liệu nào, đồng bộ theo lịch hay liên tục, khi nào dừng? |
| Disaster recovery standby | Có dữ liệu thật, sẵn sàng đọc, hay chỉ tạo infrastructure? |
| Restore vào test | Có làm dữ liệu production xuất hiện tại vùng/môi trường chưa duyệt? |
| Archive/long-term retention | Bản lưu lâu dài ở dịch vụ/region nào, access policy ra sao? |

### 10.3. Failover không được là quyết định privacy bất ngờ

Một sự cố region có thể kích hoạt **automatic failover** đến nơi khác. Nếu nơi dự phòng chưa được đánh giá, hệ thống có thể chuyển dữ liệu ngoài phạm vi trong khoảnh khắc đội vận hành đang tập trung khôi phục.

Thiết kế nên có:

1. Danh sách DR region đã được đánh giá theo loại dữ liệu.
2. Runbook và người quyết định khi cần.
3. Kiểm tra trạng thái điều kiện pháp lý/privacy theo kịch bản.
4. Thử failover/restore bằng dữ liệu giả hoặc phạm vi được phép.
5. Giám sát transfer/replica thực tế.
6. Cơ chế quay về hoặc tiếp tục an toàn.
7. Xác minh bản sao/credential khi hết sự kiện.

### 10.4. Khẩn cấp không tự miễn điều kiện

Không mặc định “mất vùng chính” cho phép chuyển mọi dữ liệu đến bất kỳ nơi nào. Trong khẩn cấp, có thể phải áp dụng những quy định/ngoại lệ cụ thể theo luật, **không suy từ áp lực vận hành**.

### 10.5. Backup có thể làm sống lại quyết định cũ

Sau restore, quyền đã thu hồi, yêu cầu xóa, cờ lựa chọn hoặc chương trình chia sẻ đã ngừng có thể trở về trạng thái cũ. Cần quy trình **reconcile quyết định hiện hành** trước khi phục vụ dữ liệu trở lại.

### 10.6. Diễn tập có kiểm soát

Kiểm thử DR không nhất thiết phải phục hồi **toàn bộ dữ liệu người học thật** ở vùng khác. Có thể dùng dữ liệu giả, tập nhỏ được phép hoặc mô phỏng cấu hình để xác minh hành vi trước khi thực hiện hoạt động dữ liệu thực tế.

## 11. Log, metrics, tracing, APM và SIEM

### 11.1. “Chỉ metadata” chưa chắc không phải dữ liệu cá nhân

IP, user ID, token fingerprint, URL bài học, timestamp và chuỗi hành vi có thể cho phép liên kết đến cá nhân. Cần xem **loại trường, mức nhận diện và bên tiếp cận**.

### 11.2. Những điểm log dễ thoát khỏi vùng đã chọn

- Agent gửi log trực tiếp đến SaaS observability.
- API gateway ghi full request/response body.
- Error reporting đính kèm payload khi exception.
- Trace có URL hoặc header chứa định danh.
- SIEM tập trung log từ nhiều cloud account.
- Alert gửi vào email/chat/ticket của vendor.
- Session recording support lưu màn hình có dữ liệu cá nhân.
- Log archive hoặc object storage được sao chép sang vùng khác.

### 11.3. Kiểm tra cần làm

| Câu hỏi | Bằng chứng |
| --- | --- |
| Log sink thuộc dịch vụ/region nào? | Config của agent, exporter, endpoint, account. |
| Payload có dữ liệu cá nhân nào? | Test có dữ liệu giả, schema/field inspection. |
| Có vendor/subprocessor nào tiếp cận log? | Hợp đồng, dataflow, role, support model. |
| Retention được đặt ở đâu và có hiệu lực thực? | Console/config, kiểm tra dọn log. |
| Alert có tự đính kèm dữ liệu thô? | Test incident/notification. |
| Khi xóa hoặc hạn chế dữ liệu theo điều kiện, log xử lý thế nào? | Retention/rights analysis, ngoại lệ và evidence. |

### 11.4. Không sửa sai bằng cách tắt toàn bộ audit vô điều kiện

Audit có thể cần thiết cho an ninh, pháp lý và xử lý sự cố. Hướng hợp lý thường là **chỉ ghi metadata cần thiết, che nội dung, phân quyền xem, giới hạn nơi lưu và hạn phù hợp**. Nếu luật yêu cầu giữ một số bằng chứng, phải phân biệt mục đích chứng cứ với dùng lại dữ liệu.

## 12. Object storage, file upload, CDN và xử lý nội dung

### 12.1. File người dùng chứa nhiều lớp dữ liệu

Một bài nộp có thể chứa tên người học, tên bạn học, hình ảnh, tài liệu nội bộ, metadata ảnh hoặc dữ liệu nhạy cảm. Cấu hình bucket đúng vùng **chưa chứng minh toàn bộ đường xử lý upload đúng phạm vi**.

### 12.2. Những dịch vụ phụ cần kiểm tra

- Virus/malware scanning.
- Chuyển đổi tài liệu hoặc thumbnail.
- OCR và trích xuất nội dung.
- Media transcoding.
- Indexing và tìm kiếm.
- CDN/edge cache.
- Backup/snapshot và object versioning.
- Preview/attachment trong support ticket.
- AI summarization hoặc moderation khi có.
- Cơ chế chia sẻ link và tải xuống.

### 12.3. CDN và edge

Một CDN có thể phục vụ và cache nội dung ở nhiều nơi theo cấu hình và đặc tính dịch vụ. Cần phân biệt **file công khai**, **file có kiểm soát** và **dữ liệu cá nhân được tải**. Hỏi về cache location, policy, TTL, invalidation, signed URL, log, bên vận hành và khả năng chặn caching ngoài phạm vi khi cần.

Không mặc định “origin bucket đúng vùng” nghĩa **mọi edge luôn đúng vùng**.

### 12.4. Link hết hạn không thu hồi bản đã tải

Một signed URL có hạn giúp giới hạn truy cập trong tương lai, không đảm bảo file đã được tải biến mất khỏi thiết bị hoặc hệ thống bên nhận. Điều này quan trọng khi xác định **nơi dữ liệu có thể tồn tại ngoài vùng**.

### 12.5. Object metadata

Tên file, đường dẫn, tag, content type, EXIF và thumbnail có thể mang dữ liệu cá nhân. Data minimization và kiểm tra vùng cần bao gồm **metadata và bản dẫn xuất**, không chỉ nội dung file.

## 13. Queue, stream, webhook, ETL và data warehouse

### 13.1. Message broker có thể tạo bản sao riêng

Một event hoàn thành khóa có thể ở queue, dead-letter, log và consumer store. Kiểm tra broker region, replication, retention, access, replay và destination của consumer.

### 13.2. Streaming/CDC

Change data capture có thể liên tục đẩy thay đổi DB tới warehouse hoặc dịch vụ khác. Một lần bật connector có thể tạo **luồng chuyển dữ liệu kéo dài**, do đó phải xét mục đích, phạm vi, region, schema drift và điều kiện chấm dứt.

### 13.3. Batch ETL và tài khoản dịch vụ

Một job có thể chạy ở region khác DB và xuất tệp tạm sang object storage. Nên kiểm tra **compute region, read endpoint, staging bucket, job logs, temporary files, orchestration và target warehouse**.

### 13.4. Warehouse và BI

Kho dữ liệu có thể tập hợp nhiều tenant và dữ liệu hành vi chi tiết. Tính năng chia sẻ dataset tới workspace khác, scheduled report/email và data extract cần **kiểm tra vùng/bên nhận riêng**.

### 13.5. Khi dừng chuyển dữ liệu

Nếu một mục đích hoặc hợp đồng kết thúc, dừng mỗi scheduler chính chưa đủ. Cần kiểm tra **queue backlog, retry, CDC connector, API token, webhook, worker và bản giao đã tạo** để không có transfer sau thời điểm cần dừng.

### 13.6. Event replay

Một event cũ có thể được phát lại sau thay đổi quyền hoặc điều kiện chuyển giao. Với những thao tác liên quan, worker phải xét **trạng thái hiện hành** và dữ liệu thực sự cần xử lý thay vì coi event lịch sử là quyền vĩnh viễn.

## 14. KMS, secret, key management và dữ liệu mã hóa

### 14.1. Key region không đủ kết luận data region

Khóa mã hóa có thể đặt ở vùng được duyệt nhưng dữ liệu mã hóa đã sao chép tới vùng khác. **Mã hóa bảo vệ một số rủi ro bảo mật, không biến một hoạt động chuyển dữ liệu thành không tồn tại**.

### 14.2. Kiểm tra những yếu tố nào?

- Dữ liệu được lưu ở vùng nào.
- Khóa nào được dùng, ai có quyền gọi decrypt.
- Khả năng export/replicate key và cách dùng multi-region key nếu có.
- Secret manager có chứa token/dữ liệu nhạy cảm hay không, ở đâu.
- Log của KMS/HSM/secret retrieval đi đâu.
- Recovery key, backup secret và support access.
- Cơ chế thu hồi key và ảnh hưởng đến backup/DR.

### 14.3. Rủi ro của việc “bảo vệ bằng encryption rồi gửi đi”

Dữ liệu mã hóa vẫn có thể được bên nhận giải mã theo hợp đồng/kỹ thuật hoặc liên kết với cá nhân qua metadata. Việc xem điều kiện chuyển dữ liệu phải dựa **hoạt động và luật áp dụng**, không chỉ trạng thái encrypted.

### 14.4. Backup key và phục hồi

Nếu dữ liệu backup được giữ ở một nơi nhưng khóa không khả dụng khi DR, khôi phục có thể thất bại. Ngược lại, **đồng bộ khóa sang nhiều vùng** cần được đánh giá cùng dữ liệu và quyền truy cập, không tự bật cho tiện.

## 15. Danh tính, quản trị hệ thống và hỗ trợ từ xa

### 15.1. Có quyền truy cập từ xa không đồng nghĩa có database copy

Một nhân viên support có thể đọc màn hình từ nước khác. Đây có thể là hoạt động **tiếp cận dữ liệu từ nơi khác** cần xem trong phân tích pháp lý và quyền riêng tư, mặc dù DB vẫn ở vùng đã chọn.

### 15.2. Ma trận truy cập nên bao gồm

| Ai | Truy cập cái gì | Từ đâu | Trong điều kiện nào |
| --- | --- | --- | --- |
| SRE nội bộ | Cấu hình và log vận hành. | Thiết bị/kênh được quản trị. | Theo nhiệm vụ, quyền tối thiểu và audit. |
| Support agent | Trạng thái ticket/metadata người học. | Công cụ support của tổ chức. | Chỉ đúng hồ sơ và mục đích. |
| Vendor engineer | Hạ tầng hoặc diagnostic view. | Vùng/kênh được đánh giá. | JIT, phê duyệt, hạn quyền, ghi nhận. |
| Database admin | Bản ghi production khi cần. | Truy cập được kiểm soát. | Scope/hành động cụ thể và hậu kiểm. |
| Account recovery | Đường khôi phục tài khoản/admin. | Cơ chế dự phòng. | Runbook khẩn, định danh và evidence. |

### 15.3. Phân biệt quyền admin hạ tầng và quyền đọc nội dung

Kỹ sư cần sửa network hoặc IAM không nhất thiết được xem bài làm người học. Có thể tách quyền **điều khiển tài nguyên** và quyền **đọc dữ liệu cá nhân**.

### 15.4. Break-glass không phải bypass luật

Tình huống nghiêm trọng có thể cần cơ chế dự phòng đã thiết kế; nó không tự cho phép mọi địa điểm, mọi bên nhận hoặc mọi mục đích xử lý. Cần có **điều kiện, giới hạn thời gian, giám sát, thu hồi và hậu kiểm** theo thực tế.

### 15.5. Support recording

Nếu phiên remote support được ghi hình, bản ghi có thể chứa dữ liệu cá nhân và trở thành một bản sao khác vùng. Phải xác định **nơi lưu, người được xem, mục đích và thời hạn**, đồng thời cân nhắc cách che hoặc không ghi thông tin không cần.

## 16. AI, inference, embedding và dịch vụ mô hình bên ngoài

### 16.1. Model endpoint có thể khác nơi dữ liệu gốc

Một DB ở region X, nhưng API AI xử lý prompt ở region Y hoặc dịch vụ có phạm vi không rõ. Cần xác định **nơi inference thực tế**, log, file, model provider và bên xử lý phụ.

### 16.2. Dữ liệu AI gồm nhiều lớp

- Prompt và chỉ dẫn người dùng.
- Context được truy xuất từ bài học, bài nộp hoặc tài liệu.
- Metadata request, token, user ID khi có.
- Tệp upload, hình ảnh, âm thanh.
- Output và thông tin suy luận về người học.
- Embedding/vector gắn với bản ghi.
- Safety/abuse logs và telemetry.
- Cache, feedback, model training khi có.
- Subprocessor hoặc nhà cung cấp mô hình nền.

### 16.3. “Không dùng để training” chưa đủ

Ngay cả khi điều khoản cấm training, vendor vẫn có thể xử lý hoặc giữ **prompt, log chống lạm dụng, cache và metadata** theo điều kiện riêng. Bài kiểm tra vùng cần xem **mỗi lớp dữ liệu**.

### 16.4. Retrieval theo tenant và vùng

Một vector index được tạo từ dữ liệu tenant A và B có thể đưa đoạn của tenant B vào prompt của người học tenant A nếu thiếu ràng buộc. Đây vừa là lỗi quyền riêng tư vừa có thể thành **chuyển dữ liệu tới bên nhận ngoài scope** khi model API được gọi.

### 16.5. Lựa chọn ít dữ liệu hơn

Có thể gợi ý khóa học từ **chủ đề người học vừa chọn** thay vì chuyển toàn bộ lịch sử, điểm và bài làm. Mục tiêu đầu tiên là **không cần gửi dữ liệu không cần**, sau đó mới xem vùng triển khai và các điều kiện áp dụng.

### 16.6. Kiểm tra region của feature, không chỉ tài khoản vendor

Một nhà cung cấp có thể có các tính năng và gói dịch vụ với **phạm vi xử lý khác nhau**. Đừng áp đặc tính của API A cho API B, hoặc của một model/region cho tất cả model nếu không có bằng chứng.

## 17. Đặt data location vào vòng đời quyền của chủ thể

### 17.1. Quyền có thể phải thực thi trên dữ liệu ở nhiều vùng

Khi người học yêu cầu truy cập, sửa, xóa hoặc phản đối theo điều kiện áp dụng, cần biết dữ liệu của họ tồn tại ở **nguồn, bản sao, bên nhận, log, backup, AI và các vùng liên quan**.

Một nguồn location inventory giúp xác định ai cần phối hợp; không tự quyết định quyền hoặc ngoại lệ.

### 17.2. Dữ liệu xóa ở vùng chính nhưng còn bản sao

Chạy lệnh xóa DB chính chưa đủ để kết luận mọi bản sao đã được xử lý. Cần xem **replica, cache, search, queue, object versioning, backup, vendor và data product dẫn xuất**, cùng ngoại lệ lưu giữ hợp lệ.

### 17.3. Phân biệt xóa, hạn chế xử lý và giữ chứng cứ

Một số dữ liệu có thể phải giữ cho mục đích được xác định theo luật/điều kiện riêng. **Việc giữ lại không tự cho phép tiếp tục sync sang vùng hoặc bên nhận khác**. Cần mục đích, quyền truy cập và thời hạn phù hợp.

### 17.4. Khi người dùng rút lại lựa chọn cho hoạt động tùy chọn

Nếu một luồng xử lý/chia sẻ thực sự dựa trên sự đồng ý, thay đổi lựa chọn phải được xử lý theo điều kiện áp dụng. **Không dùng token của worker làm bằng chứng luồng còn được phép** sau khi trạng thái mục đích thay đổi.

### 17.5. Dữ liệu của người thứ ba trong file

Một file do học viên tải lên có thể chứa ảnh, lời kể hoặc danh tính của người khác. Chuyển file sang vùng/vendor ngoài phải đánh giá **cả dữ liệu người thứ ba**, không chỉ account owner.

## 18. Hồ sơ cấu hình vùng — mẫu một nguồn sự thật

Một **location register** nên mô tả phạm vi đã phê duyệt và vị trí quan sát được, không chỉ danh sách mã region.

~~~yaml
# MẪU HỌC TẬP — không phải policy pháp lý hoặc cấu hình cloud sẵn dùng.
location_review_id: REGION-CHECK-DEMO-010
review_status: draft_not_approved
service_name: SECURITY_DATA_PROTECTION_PRIVACY
system_ref: learning-platform
scope:
  environment: production
  data_categories:
    - learner_account_data
    - learning_progress
    - uploaded_assessments
  purposes:
    - course_delivery
    - teacher_feedback_when_applicable
  tenants_ref: scoped-learning-tenants
decision:
  applicable_law_and_contract_review_ref: pending
  cross_border_transfer_analysis_ref: pending
  notice_and_rights_review_ref: pending
  authorized_approver_ref: null
desired:
  primary_database_region: REGION-APPROVED-A
  object_storage_region: REGION-APPROVED-A
  compute_regions:
    - REGION-APPROVED-A
  backup_regions: []
  replication_regions: []
  monitoring_locations: []
  ai_processing_locations: []
  remote_support_locations: []
  allowed_recipient_refs: []
observed:
  resource_inventory_ref: pending
  network_egress_ref: pending
  support_access_report_ref: pending
  vendor_subprocessor_review_ref: pending
  disaster_recovery_test_ref: pending
controls:
  allow_new_region_only_after_review: true
  failover_region_requires_scope_verification: true
  schema_and_egress_monitoring_required: true
  runtime_location_check_required_for_relevant_dataflows: true
findings:
  - id: REGION-FINDING-DEMO-01
    issue: backup_destination_not_yet_verified
    status: open
    gate: no_unreviewed_production_copy
approval:
  decision: blocked_pending_evidence
  effective_from: null
  effective_until: null
  scope_verified_at: null
example_only: true
~~~

### 18.1. Không suy từ tên trường “approved” ra phê duyệt thật

`REGION-APPROVED-A` là placeholder minh họa. Trong hệ thống thật, quyết định phải gắn **địa điểm, dịch vụ, nhóm dữ liệu, mục đích, điều kiện, người chịu trách nhiệm, bằng chứng và mốc hiệu lực**.

### 18.2. Trường chưa rõ phải là finding

Nếu backup location chưa rõ, đừng để `backup_regions: []` rồi tuyên bố không có backup. Phải phân biệt **“không tồn tại, đã kiểm chứng”** với **“chưa có thông tin”**.

### 18.3. Một hồ sơ không thay kiểm tra runtime

Hồ sơ giúp đối chiếu, nhưng không chứng minh các tài nguyên/endpoint thực tế đều tuân thủ. Bước tiếp theo là kiểm kê tài nguyên, kiểm thử và đánh giá sai lệch.


## 19. Quy trình kiểm tra cấu hình vùng từ thiết kế đến thực tế

### 19.1. Bước 1 — Xác định scope

Chỉ rõ:

- Dịch vụ, tài khoản cloud, project, tenant và môi trường nào được xem.
- Những loại dữ liệu cá nhân nào có thể đi qua.
- Mục đích xử lý, luồng chia sẻ và bên nhận liên quan.
- Phạm vi địa điểm nào đã được **phê duyệt có căn cứ**.
- Ai quản lý chính sách, ai kiểm thử, ai kết luận rủi ro còn lại.

Không bắt đầu bằng thao tác “đổi tất cả region về X” khi **chưa biết địa điểm X có phù hợp với các hoạt động liên quan hay không**.

### 19.2. Bước 2 — Kiểm kê desired và observed

So sánh:

- IaC/config trong source.
- Tài nguyên thật ở cloud control plane.
- Endpoint/config thực tế trong ứng dụng.
- Network egress và data sink.
- Bên nhận/vendor/subprocessor.
- Backup/DR và kịch bản khôi phục.
- Credential/support access và vị trí sử dụng khi liên quan.

Một script liệt kê instance ở một account là **một phần** của inventory, không chứng minh sự đầy đủ toàn hệ thống.

### 19.3. Bước 3 — Chọn phương thức kiểm tra

| Nhóm kiểm tra | Phương pháp |
| --- | --- |
| Resource location | API/console inventory, IaC state, configuration policy. |
| Data location | Data lineage, storage object metadata, service architecture, test. |
| Endpoint/recipient | Cấu hình client, egress gateway, network trace, DNS/route theo bối cảnh. |
| Vendor processing | Hợp đồng, tính năng/gói thực, subprocessor, support/telemetry docs. |
| Quyền remote | IAM/PAM, access log theo phạm vi, support model. |
| DR/backup | Replication settings, backup policy, restore/failover drills. |
| Dữ liệu thực sự gửi | Test synthetic payload, logging mask, schema inspection. |
| Điều kiện pháp lý | Hồ sơ đánh giá, quyết định phạm vi và nghĩa vụ áp dụng. |

### 19.4. Bước 4 — Ghi finding thay vì chỉ một dấu X

Với mỗi sai lệch, ghi: resource/luồng, data class, desired, configured, observed, mức độ, bằng chứng, owner, biện pháp khắc phục, điều kiện chặn, kết quả retest.

### 19.5. Bước 5 — Kiểm chứng khắc phục

Đừng đóng finding chỉ vì một pull request được merge. Cần xác nhận **tài nguyên đã đổi, luồng gửi đúng, bản sao ngoài scope đã được đánh giá/xử lý và job cũ không tiếp tục tạo dữ liệu mới**.

### 19.6. Bước 6 — Lưu hồ sơ và trigger đánh giá lại

Quyết định nên có **phiên bản, ngày xác minh, hệ thống được bao phủ, giới hạn và mốc review**. Khi SDK, service, provider, region, subprocessor hoặc luồng dữ liệu thay đổi, không mặc định bằng chứng cũ còn đủ.

## 20. Kiểm tra cloud resource và IaC bằng ma trận

Một hệ thống có thể chạy đa cloud hoặc dùng nhiều dịch vụ managed. Bảng sau là **danh mục mục tiêu kiểm tra**, không phải khẳng định mọi nhà cung cấp cung cấp cùng thuộc tính hay API.

| Resource | Cấu hình cần xem | Bằng chứng runtime | Sai lệch phổ biến |
| --- | --- | --- | --- |
| Compute VM/container/serverless | Region/zone, network, image, environment. | Inventory instance/workload, deploy events. | Worker mới ở default region khác. |
| Database | Primary, replica, read routing, backup. | Cluster topology, snapshot report. | Replica/backup ở vùng chưa review. |
| Object store | Bucket region, replication, versioning, lifecycle. | Object metadata và replication status. | File upload đúng vùng nhưng copy tự động nơi khác. |
| Cache | Node region, replica, snapshot. | Cache cluster và policy. | Session data được mirror ngoài scope. |
| Search/vector index | Index location, ingest, snapshot, query log. | Resource inventory, test retrieval. | Embedding lưu khác nơi DB gốc. |
| Queue/stream | Broker region, replication, DLQ, retention. | Broker/consumer inspection. | Event bị đẩy qua cluster chung khác vùng. |
| ETL/batch | Runtime, staging, output, orchestration. | Job run record, artifact location. | Temporary export nằm ở project khác. |
| Monitoring/APM | Collector, exporter, SaaS endpoint, log retention. | Network trace, console, sample redacted log. | Log chứa email đến endpoint global. |
| CDN/edge | Origin, cache policy, edge behavior, logs. | Test với dữ liệu giả, vendor assurance. | File cá nhân bị cache ở edge ngoài scope. |
| KMS/secrets | Key location, replication, access rights. | Key inventory và audit. | Copy secret/khóa sang vùng mới. |
| AI/ML | Inference endpoint, model service, logs, vector index. | Vendor terms, API config, trace. | Prompt đi theo routing/model mặc định. |
| Identity/support | IdP, remote operator, session recording. | Access model, audit/location analysis. | Support từ xa có thể xem dữ liệu. |
| Backup/DR | Snapshot destination, failover target, restore region. | Backup inventory, DR test. | Automatic failover ra ngoài danh sách duyệt. |

### 20.1. Không nên dùng một kết quả kiểm tra thay tất cả

Kiểm tra resource location bằng cloud API **không thấy được** dữ liệu vendor nhận qua HTTP. Kiểm tra egress **không biết** log nội bộ của vendor được lưu ở đâu. Hai nguồn cần **đối chiếu**, không thay thế.

### 20.2. Inventory có thể bị thiếu khi phân quyền thấp

Nếu công cụ rà soát không có quyền liệt kê một số tài khoản hoặc vùng, kết luận đúng là **“chưa kiểm tra đủ”**, không phải **“không tồn tại resource”**. Ghi giới hạn quyền kiểm tra và owner cần xử lý.

## 21. Policy-as-code chặn vùng không nằm trong scope

### 21.1. Những điểm có thể áp chính sách

1. **Source review:** quy tắc cho các module IaC.
2. **CI/CD:** chặn pull request tạo resource ngoài vùng đã đánh giá.
3. **Cloud governance:** giới hạn quyền tạo hoặc thay resource theo điều kiện phù hợp.
4. **Runtime:** adapter kiểm tra endpoint/bên nhận trước khi gửi dữ liệu.
5. **Configuration drift:** cảnh báo khi tài nguyên thật khác IaC/decision record.
6. **Data catalog:** gắn data class, purpose và yêu cầu vùng vào tài sản dữ liệu.

Một policy chỉ kiểm tra `region` của VM không đủ cho **backup, log, CDN, AI và remote support**.

### 21.2. Dạng dữ liệu đầu vào policy

~~~json
{
  "request_id": "REGION-POLICY-DEMO-010",
  "environment": "production",
  "data_class": "learner_personal_records",
  "purpose_ref": "course_delivery",
  "resource_type": "database_replica",
  "target_region": "REGION-CANDIDATE-B",
  "approved_region_set_ref": "REGION-APPROVAL-DEMO-V1",
  "resource_owner": "learning-infrastructure",
  "evidence_status": "not_verified",
  "example_only": true
}
~~~

### 21.3. Guardrail cần kiểm tra phạm vi

Một policy tốt kiểm tra **data class + purpose + resource type + target + môi trường + phiên bản quyết định + hiệu lực**, thay vì chỉ đối chiếu target với danh sách vùng chung.

### 21.4. Đừng cho admin tự thêm vùng từ màn hình yêu cầu

Nếu caller có thể gửi `approved=true` hoặc sửa `allowed_regions` trong payload rồi được qua cổng, chính sách không có hiệu lực. Phải lấy quyết định từ **nguồn tin cậy**, được quản trị thay đổi và phân tách quyền.

### 21.5. Giám sát hoạt động tạo resource

Chặn tạo là hữu ích, nhưng một tài nguyên có thể đổi replication setting qua API khác hoặc bật tính năng mới. Cần theo dõi **cả lifecycle**, không chỉ create event.

## 22. Pseudocode kiểm tra vùng theo ngữ cảnh

Đoạn TypeScript sau minh họa cách hệ thống đánh giá **phạm vi một hành động xử lý**. Nó không tự kết luận luật hay tính hợp pháp của một hoạt động chuyển dữ liệu.

~~~typescript
type LocationDecision =
  | { effect: "deny"; reason: string }
  | { effect: "review"; reason: string }
  | {
      effect: "allow";
      policyVersion: string;
      obligation: "minimal_location_audit";
    };

type RegionScope = {
  policyVersion: string;
  status: "draft" | "active" | "suspended" | "revoked";
  dataClass: string;
  purposeId: string;
  permittedDestinations: string[];
  validFromMs: number;
  validUntilMs: number;
};

type TrustedLocationRequest = {
  policy: RegionScope | null;
  dataClass: string;
  purposeId: string;
  destinationId: string;
  nowMs: number;
  applicableConditionsVerified: boolean;
  recipientVerified: boolean;
  dataFlowVerified: boolean;
  unresolvedBlockingFinding: boolean;
};

function evaluateDataLocation(
  input: TrustedLocationRequest
): LocationDecision {
  // Mẫu logic kỹ thuật: không tự phân loại chuyển giao theo pháp luật.
  // Policy, recipient và time phải từ nguồn backend đáng tin cậy.
  const p = input.policy;
  if (p === null || p.status !== "active") {
    return { effect: "deny", reason: "location_policy_not_active" };
  }

  if (!input.applicableConditionsVerified) {
    return { effect: "review", reason: "privacy_conditions_unverified" };
  }
  if (!input.recipientVerified || !input.dataFlowVerified) {
    return { effect: "review", reason: "recipient_or_flow_unverified" };
  }
  if (input.unresolvedBlockingFinding) {
    return { effect: "deny", reason: "blocking_finding_open" };
  }
  if (input.nowMs < p.validFromMs || input.nowMs >= p.validUntilMs) {
    return { effect: "deny", reason: "approval_window_invalid" };
  }
  if (p.dataClass !== input.dataClass ||
      p.purposeId !== input.purposeId) {
    return { effect: "deny", reason: "scope_mismatch" };
  }
  if (!p.permittedDestinations.includes(input.destinationId)) {
    return { effect: "deny", reason: "destination_not_in_scope" };
  }

  return {
    effect: "allow",
    policyVersion: p.policyVersion,
    obligation: "minimal_location_audit"
  };
}
~~~

### 22.1. Giới hạn của hàm

Hàm chưa xác định **destination có thật sự là nơi xử lý cuối không**, chưa phân tích luật, role hay khả năng nhận diện dữ liệu. Với dịch vụ cloud/AI thật, cần mapping **endpoint → service → region/processing terms → subprocessor** từ nguồn được xác minh.

### 22.2. Kiểm tra ở thời điểm thực thi

Một job được enqueue khi vùng còn trong scope có thể chạy **sau khi phê duyệt đã hết hạn** hoặc khi vendor chuyển endpoint. Hệ thống cần kiểm tra điều kiện liên quan trước khi thực sự gửi/lưu dữ liệu ở đích.

### 22.3. Race condition và thời điểm quan sát

Ngay cả khi kiểm tra ở lúc bắt đầu, endpoint có thể đổi routing giữa kiểm tra và gửi. Cần xem **cơ chế pinning/config control, phiên bản và giám sát thực tế** theo kiến trúc, không tuyên bố có thể kiểm soát tuyệt đối mọi tuyến hạ tầng.

### 22.4. Khi nguồn chính sách không sẵn sàng

Đối với luồng có dữ liệu nhạy cảm, không tự sử dụng `allow_any_destination` khi policy engine lỗi. Kênh khẩn nếu cần phải được **thiết kế riêng, có điều kiện và bằng chứng**, thay vì tùy tiện bỏ kiểm tra.

## 23. Kiểm thử Terraform/IaC dạng minh họa

Ví dụ dưới đây là **HCL giả lập** nhằm chỉ ra các vị trí phải xem; `hypothetical_database` không phải resource type có sẵn để chạy.

~~~hcl
# PSEUDOCODE HCL - KHONG AP DUNG TRUC TIEP CHO CLOUD PROVIDER.
variable "approved_primary_region" {
  type = string
}

variable "approved_backup_regions" {
  type = list(string)
}

resource "hypothetical_database" "learner_progress" {
  region          = var.approved_primary_region
  data_class      = "learner_personal_records"
  purpose_id      = "course_delivery"
  backup_regions  = var.approved_backup_regions
  enable_global_replication = false
}

resource "hypothetical_log_sink" "api_logs" {
  region = var.approved_primary_region
  redact_fields = ["email", "assessment_content", "auth_token"]
}
~~~

### 23.1. Điều đúng cần rút ra

- Region của từng resource cần tường minh khi liên quan.
- Backup/replication phải có danh sách và review.
- Log sink độc lập với database.
- Có thể dùng data class và purpose để chọn rule.
- Cần phát hiện **các tài nguyên không do IaC kiểm soát**.

### 23.2. Điều không được suy ra

Không phải thêm `region` và `redact_fields` vào file là cloud tự hỗ trợ các thuộc tính đó. **Cú pháp thực, hành vi dịch vụ và giới hạn địa điểm phải xác minh theo tài liệu hiện hành của provider đang dùng**, sau đó kiểm thử trên hệ thống.

### 23.3. Kiểm soát thay đổi

Một pull request thay `approved_backup_regions` không nên được duyệt chỉ vì pass syntax. Phải đối chiếu **quyết định cho phép vùng của backup và điều kiện chuyển dữ liệu tương ứng** trước khi triển khai.

## 24. Kiểm tra network egress và endpoint đích

### 24.1. Kết nối đến hostname không chứng minh địa điểm dữ liệu

DNS có thể trả IP khác nhau, endpoint có thể đặt sau CDN/proxy hoặc dịch vụ SaaS có nhiều tầng xử lý. Phép tra IP địa lý chỉ là **tín hiệu thô**, không đủ kết luận luật hoặc vị trí xử lý thật.

### 24.2. Cần kết hợp những nguồn nào?

- API/SDK config, endpoint và account của vendor.
- Network flow và egress gateway logs **đã giảm dữ liệu**.
- Dịch vụ và region theo hợp đồng/tài liệu có phạm vi.
- Subprocessor và support/backup/telemetry.
- Trace test cho từng nhánh upload, lỗi, retry.
- Data lineage để biết **loại dữ liệu nào** đi qua endpoint.
- Bằng chứng cấu hình region của vendor đúng gói sản phẩm.

### 24.3. Egress allowlist

Một egress policy có thể chỉ cho phép request tới **đích được đánh giá**, giảm lỗi vô tình gửi sang endpoint không có trong scope. Nhưng:

- IP/domain có thể thay theo vendor.
- Một domain có thể phục vụ nhiều chức năng với mục đích khác.
- HTTPS có thể che nội dung khỏi thiết bị mạng; phải kiểm tra payload ở nơi phù hợp.
- Webhook/callback có thể tạo đường ngược vào hệ thống.
- Một đích hợp lệ vẫn có thể nhận **dữ liệu thừa**.

Vì vậy cần kết hợp **địa chỉ đích, danh tính service, purpose và data contract**, không chỉ firewall.

### 24.4. Đừng ghi payload cá nhân để làm bằng chứng

Dùng synthetic payload trong test; trong vận hành ghi **destination ref, policy version, action, data class và kết quả** thay vì body đầy đủ khi không cần.

## 25. Kiểm tra runtime: không chỉ đọc cấu hình mong muốn

### 25.1. Kịch bản thử kỹ thuật

Thử với dữ liệu giả đại diện cho các nhóm:

- Đăng ký tài khoản và email thông báo.
- Lưu tiến độ và đọc từ replica.
- Upload/chấm bài và tạo thumbnail.
- Xử lý lỗi sinh trace.
- Event hoàn thành học đi qua queue và BI.
- Gợi ý AI từ chủ đề được chọn.
- Backup/restore hoặc DR diễn tập.
- Nhà cung cấp support truy cập một nguồn mô phỏng.
- Xóa/tạm dừng theo điều kiện và xử lý job đang chờ.

### 25.2. Thu những bằng chứng gì?

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| DB chính thực sự ở đâu? | Resource inventory/cluster topology. |
| Read query đến đâu? | Routing và replica inspection. |
| File có bị cache ở edge không? | CDN behavior test và cấu hình đã kiểm chứng. |
| Log/tracing gửi đi đâu? | Exporter config và network trace. |
| Event và DLQ ở đâu? | Broker resources, consumer destinations. |
| AI xử lý request ở đâu? | Endpoint, hợp đồng/tài liệu có phạm vi và runtime config. |
| Support có quyền từ xa gì? | Role/access design, audit được bảo vệ. |
| Backup/failover tạo bản sao ở đâu? | Backup inventory và DR test. |
| Xóa/hạn chế dữ liệu có đi tới nơi liên quan? | Workflow result theo điều kiện áp dụng. |

### 25.3. Không test toàn bộ bằng production data

Một buổi kiểm thử vùng không nhất thiết cần **sao chép dữ liệu học viên thật ra nhiều nơi để quan sát**. Dùng dữ liệu giả, môi trường test hoặc test cấu hình có kiểm soát. Nếu phải xử lý dữ liệu cá nhân thật, cần đánh giá mục đích, căn cứ, scope và điều kiện phù hợp trước.

### 25.4. Cơ chế test không được tự mở rộng quyền

Một script kiểm thử có thể cần quyền liệt kê tài nguyên nhưng **không cần đọc toàn bộ nội dung bài làm**. Phân quyền theo nhiệm vụ, log metadata và tránh lưu secret trong báo cáo.

## 26. Bảng test case âm tính: phát hiện sai vùng

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Tạo database mới ngoài vùng đã duyệt. | Bị chặn hoặc phát hiện và không được đưa dữ liệu thật vào khi chưa giải quyết. |
| Bật cross-region replica ngoài scope. | Guardrail từ chối/chặn dữ liệu liên quan. |
| Bật automatic backup copy tới destination chưa review. | Không có bản sao production ngoài scope. |
| Resource đang chạy do tạo thủ công, không có trong IaC. | Drift inventory phát hiện; yêu cầu owner và quyết định. |
| Worker tự chọn default region khác. | Không xử lý dữ liệu liên quan ở đích chưa duyệt. |
| Cloud service có phạm vi global chưa đánh giá. | Tạo finding cần giải thích; không tự coi đạt. |
| Log agent gửi email test đến endpoint mới. | Phát hiện egress và sửa, không để log thừa. |
| Trace chứa nguyên request body. | Masking/minimization test không đạt. |
| CDN tự cache file người học ngoài cấu hình mong muốn. | Ngừng đường rủi ro, review và sửa cache policy. |
| Database có read route sang replica khác vùng. | Test phát hiện và áp đúng giới hạn routing. |
| API AI đổi model/region mặc định. | Không tự gửi dữ liệu cá nhân chưa được đánh giá. |
| Vendor thêm subprocessor xử lý log. | Trigger privacy/vendor review theo điều kiện. |
| Support đăng nhập từ địa điểm khác scope. | Hành động được kiểm soát và xem lại nghĩa vụ/role. |
| Failover diễn ra sang vùng chưa duyệt. | Kịch bản phải được phòng ngừa/kiểm soát từ thiết kế, không tạo ngoại lệ vô hạn. |
| Backlog queue vẫn gửi sau khi program bị thu hồi. | Recheck trạng thái hiện hành, ngừng luồng khi cần. |
| KMS key nằm vùng đúng nhưng backup dữ liệu sai vùng. | Finding đối với bản sao; không đánh dấu đạt nhờ vị trí key. |
| Restore làm sống lại cấu hình sync đã tắt. | Áp lại trạng thái hiện hành trước phục vụ. |
| Dashboard chỉ hiện region chính nhưng API kiểm kê thiếu tài khoản phụ. | Báo thiếu độ bao phủ, không kết luận không có tài nguyên. |
| Một nhóm người học chuyển tenant. | Job/export theo tenant và điều kiện mới, không dùng membership cũ. |
| Quyền xóa đã xử lý ở nguồn nhưng replica vẫn còn bản. | Phối hợp xử lý theo nghĩa vụ, kiểm tra từng nguồn. |
| Nhà cung cấp nói “EU region” nhưng support/log chưa rõ. | Kết luận cần bằng chứng, không tự đồng ý hoặc kết luận trái luật. |
| Một endpoint có IP thay liên tục qua CDN. | Không coi geolocation IP là nguồn kết luận duy nhất. |

### 26.1. Test phải ghi phạm vi

Mỗi kết quả cần biết **dịch vụ, build, môi trường, data class, mục đích, ngày và đường kiểm thử**. “Pass” cho một endpoint không có nghĩa toàn hệ thống đã được kiểm tra.

### 26.2. Kết quả fail không tự có nghĩa đã có vi phạm pháp luật

Một cấu hình ngoài scope **có thể gây rủi ro hoặc đã tạo hoạt động cần xử lý**. Cần điều tra dữ liệu thật đã đi chưa, điều kiện áp dụng và nghĩa vụ, rồi quyết định ứng phó; không tự phân loại vi phạm pháp lý chỉ từ một cảnh báo.

## 27. Minh họa JSON bằng chứng kiểm tra vùng

~~~json
{
  "check_id": "REGION-CHECK-EVIDENCE-DEMO-010",
  "system_ref": "learning-platform",
  "environment": "synthetic-test",
  "data_class": "learner_personal_records",
  "purpose_ref": "course_delivery",
  "resource_ref": "demo-backup-job",
  "configuration_region": "REGION-APPROVED-A",
  "observed_destination_region": "REGION-CANDIDATE-B",
  "expected_scope_ref": "REGION-APPROVAL-DEMO-V1",
  "result": "requires_review",
  "source": "controlled_configuration_and_runtime_test",
  "payload_personal_data_logged": false,
  "evidence_ref": "SAFE-TEST-TRACE-010",
  "owner": "learning-infrastructure",
  "blocking_effect": "no_unreviewed_production_copy",
  "reviewer_ref": null,
  "verified_at": null,
  "example_only": true
}
~~~

### 27.1. Bằng chứng phải phản ánh sự không chắc chắn

`observed_destination_region` có thể là vùng tài nguyên theo control plane, không nhất thiết đã chứng minh nơi xử lý của một vendor. Khi chỉ có suy luận, nên ghi **nguồn và giới hạn bằng chứng**, tránh diễn đạt như đo trực tiếp.

### 27.2. Đừng lưu dữ liệu để chứng minh dữ liệu không ra ngoài

Audit của location policy có thể chỉ cần ID tài nguyên, loại data, vùng theo config/observed, thời điểm và policy version. Không cần đính kèm bài tập thật hoặc toàn bộ truy vấn vào mỗi sự kiện.

## 28. Xử lý phát hiện cấu hình sai vùng

### 28.1. Quy trình khắc phục

1. **Phát hiện:** drift ở IaC, resource, vendor endpoint hoặc runtime.
2. **Xác định dữ liệu:** loại, quy mô, chủ thể, thời điểm, mục đích.
3. **Phạm vi thật:** đã tạo resource hay đã thực sự xử lý/chuyển dữ liệu?
4. **Giới hạn tác động:** dừng hoặc cô lập luồng phù hợp, bảo toàn bằng chứng an toàn.
5. **Đánh giá:** privacy/legal/security/incident owner xác định rủi ro và nghĩa vụ.
6. **Khắc phục:** đổi config, hủy replica/sink, dọn dữ liệu, thu hồi token, thông báo bên nhận nếu phù hợp.
7. **Kiểm chứng:** test lại dataflow, xem bản sao/backup và job còn chờ.
8. **Kết thúc:** có bản ghi quyết định, tình trạng còn tồn và biện pháp tránh tái diễn.

### 28.2. Không xóa log hoặc bằng chứng tùy tiện

Nếu có nghi vấn dữ liệu đi ngoài scope, cần **bảo toàn chứng cứ tối thiểu theo quy trình và luật áp dụng**. Không tự xóa mọi bản ghi để làm hệ thống trông như chưa từng xảy ra sự kiện.

### 28.3. Khắc phục không chỉ là sửa tham số

Chuyển primary DB về đúng vùng không tự xóa **backup, object copy, log, cache hoặc dữ liệu downstream** đã phát sinh nơi khác. Có thể cần quy trình với vendor và xử lý các bản sao.

### 28.4. Không hợp thức hóa hồi tố

Một đường truyền dữ liệu đã xảy ra ngoài scope phải được đánh giá và xử lý đúng sự thật. Đừng tạo approval có ngày lùi hoặc sửa finding thành “đã được duyệt từ trước” để né điều tra.

## 29. Kiểm soát thay đổi khi nâng cấp hệ thống

### 29.1. Những thay đổi nên kích hoạt review

- Tạo region hoặc account mới.
- Đổi cơ sở dữ liệu từ single-region sang global/multi-region.
- Bật replication, backup copy hoặc archive.
- Chuyển log/APM/SIEM sang nhà cung cấp khác.
- Thêm CDN, feature edge compute hoặc scanner file.
- Đổi service email/SMS/push/analytics.
- Thêm AI, model hoặc inference endpoint.
- Thêm data warehouse, vector index, search replica.
- Mở support ở địa điểm hoặc bên nhận mới.
- Thay data class, mục đích, tenant hoặc nhóm người có dữ liệu.
- Đổi điều khoản, vùng xử lý hoặc subprocessor của vendor.
- Thay DR runbook hoặc auto-failover.
- Đổi môi trường test từ dữ liệu giả sang dữ liệu production.

### 29.2. Không chỉ xem diff của code

Vendor có thể đổi hành vi theo **gói dịch vụ, model, thông số mặc định hoặc điều khoản** mà không cần sửa code của nền tảng. Cần theo dõi thay đổi từ **nhiều nguồn**, không chỉ Git diff.

### 29.3. Change approval phải có scope

Một phê duyệt cho region bổ sung đối với **log an ninh đã giảm dữ liệu** không tự cho phép **backup bài làm hoặc AI prompt** trong cùng region. Ghi data class/purpose/service và thời hạn.

### 29.4. Cơ chế rollback

Trước deploy cần biết nếu phát hiện sai vùng sẽ **dừng egress, revert config, thu hồi credential hoặc dọn resource**, đồng thời xem dữ liệu đã gửi/bản sao đang tồn. Rollback code không phải xóa dữ liệu downstream.

## 30. Trách nhiệm của các nhóm và RACI

RACI phân biệt người thực hiện (**R**), người chịu trách nhiệm quyết định trong phân cấp (**A**), người tham vấn (**C**) và người được thông tin (**I**). Ma trận dưới đây là **ví dụ vận hành**, không thay vai trò pháp lý của các tổ chức.

| Hoạt động | Product/Data owner | Cloud/Platform | Privacy/Legal | Security/Vendor | QA/Compliance |
| --- | --- | --- | --- | --- | --- |
| Xác định dữ liệu, mục đích và người nhận | **A/R** | C | C | C | I |
| Phân tích yêu cầu địa điểm/chuyển theo luật | C | C | **A/R** chuyên môn | C | I |
| Lập data map và location register | **A** | **R** | C | C | C |
| Thiết kế vùng primary/replica/backup | C | **A/R** kỹ thuật | C | C | C |
| Thẩm định vendor/subprocessor/support locations | C | C | C | **A/R** trong phạm vi | C |
| Thiết kế policy-as-code, guardrails, IAM | C | **R** | C | **A** theo kiểm soát | C |
| Kiểm thử runtime và DR | C | **R** | C | C | **A** điều phối kết quả |
| Quyết định đưa luồng vào production | **A** hoặc người được phân cấp | C | C | C | R kiểm tra hồ sơ |
| Xử lý sai lệch và sự cố dữ liệu | A điều phối hoặc incident owner | R khắc phục | R nghĩa vụ privacy | R điều tra | R bằng chứng |
| Review thay đổi vùng/nhà cung cấp | A scope | R cấu hình | R điều kiện | R vendor | R theo dõi |
| Thu hồi và dọn bản sao khi kết thúc | **A** | **R** | C | R với vendor | R kiểm chứng |

### 30.1. Không biến chữ ký DPO thành việc chuyển mọi trách nhiệm

Vai trò và tính độc lập của DPO (nếu có) được xác định theo luật áp dụng. Người quản lý hệ thống và người quyết định hoạt động xử lý vẫn phải làm đúng trách nhiệm của mình; không dùng DPO làm “người ký thay” để hợp thức hóa một luồng chưa đủ điều kiện.

### 30.2. Owner của resource khác owner của dữ liệu

Một cloud engineer có thể quản lý bucket nhưng **không tự có quyền quyết định đem mọi dữ liệu trong bucket sang vùng mới**. Cần owner của hoạt động xử lý và quyết định có thẩm quyền tương ứng.

## 31. Chỉ số và cảnh báo hiệu quả kiểm soát vùng

| Chỉ số / KRI | Ý nghĩa | Giới hạn cần lưu ý |
| --- | --- | --- |
| Tỷ lệ resource có owner/data class/location được xác minh. | Mức độ bao phủ inventory. | “Có nhãn” chưa chứng minh nhãn đúng. |
| Số resource ở ngoài vùng được duyệt theo scope. | Phát hiện drift cấu hình. | Cần xem dữ liệu thật có đi vào không. |
| Số luồng egress tới vendor/endpoint chưa review. | Rủi ro chia sẻ/chuyển ngoài phạm vi. | Địa chỉ IP không xác định đầy đủ nơi xử lý. |
| Số backup/replica không có vị trí và retention rõ. | Khoảng trống vòng đời. | Bản sao có thể nằm ở dịch vụ managed. |
| Số global service chưa được đánh giá data types. | Khoảng trống dịch vụ có phạm vi rộng. | Global không tự là vi phạm. |
| Số SDK/AI endpoints thay mà không review. | Thay đổi luồng và địa điểm. | Tài liệu phải đối chiếu runtime. |
| Số quyền support từ xa chưa có giới hạn. | Nguy cơ truy cập dữ liệu ngoài scope. | Cần xem chức năng support có đọc dữ liệu hay không. |
| Tỷ lệ change request qua region policy gate. | Bao phủ kiểm soát trước deploy. | Đường console/vendor có thể nằm ngoài CI. |
| Số trường hợp failover sang nơi chưa đánh giá. | Rủi ro DR chưa đủ kiểm soát. | Không kết luận tự động về nghĩa vụ pháp lý. |
| Số bản sao còn tồn sau khi chấm dứt. | Rủi ro retention và downstream. | Cần phân biệt chứng cứ giữ hợp lệ. |
| Số finding overdue chưa owner. | Quản trị khắc phục yếu. | Mức độ quan trọng theo dữ liệu/ảnh hưởng. |
| Tỷ lệ runtime test có bằng chứng gần đây. | Độ tin cậy của đánh giá. | Test trên một đường không chứng minh mọi đường. |

### 31.1. Đừng chỉ đo “100% deployment ở đúng vùng”

Có thể toàn bộ compute ở vùng được duyệt nhưng **APM, vendor AI hoặc tài khoản support** vẫn tạo đường tiếp cận khác. KPI phải nhìn **dataflow, recipient và quyền**, không chỉ số lượng VM.

### 31.2. Đừng dùng cảnh báo để thu thêm dữ liệu cá nhân

Alert có thể chứa resource ID, policy ID, data class, finding và owner. Không cần đưa nguyên bài làm, email hoặc mật khẩu vào kênh chat giám sát.

## 32. Kịch bản xuyên suốt: nền tảng học tập đa tenant

### 32.1. Bối cảnh

Một nền tảng học tập phục vụ nhiều doanh nghiệp, có người học trực tiếp và một số chương trình dành cho người nhỏ tuổi. Dữ liệu gồm:

- Tài khoản, email và thông tin liên lạc.
- Lớp/khóa học và tiến độ.
- Kết quả kiểm tra, file bài làm.
- Log hỗ trợ và an ninh.
- Báo cáo nhóm, event phân tích.
- Tính năng gợi ý AI nếu được bật.
- Lựa chọn/quyền của cá nhân và lịch sử xử lý quyền.

Tổ chức xác định cần đánh giá một **phạm vi vùng triển khai** cho hoạt động dịch vụ học. Đây là tình huống mô phỏng: **không chọn một vùng thật và không kết luận nghĩa vụ pháp lý cụ thể**.

### 32.2. Kiến trúc ban đầu được đề xuất

| Thành phần | Cấu hình được kể lại | Câu hỏi còn thiếu |
| --- | --- | --- |
| API và database chính | `REGION-A`. | Có replica, read routing, backup nào khác vùng? |
| File bài làm | Bucket `REGION-A`. | CDN, malware scanning, thumbnail và file preview ở đâu? |
| Log/APM | “SaaS observability”. | Collector, retention, log payload, nơi xử lý/support? |
| Queue sự kiện | Broker managed. | Broker/DLQ/consumer và backup vùng nào? |
| Warehouse/BI | Account khác của team analytics. | Location, tenant scope, export, bên nhận? |
| Email service | Vendor thứ ba. | Recipient, region, log, subprocessor? |
| AI recommendations | API model ngoài. | Prompt, inference, log, subprocessor, dữ liệu suy luận? |
| DR | “Auto failover enabled”. | Region và điều kiện khôi phục có được duyệt chưa? |
| Support | Vendor engineer có thể hỗ trợ khẩn. | Từ đâu, xem dữ liệu gì, JIT và ghi phiên? |

### 32.3. Sai lầm ban đầu

Kỹ sư kết luận **“đạt”** vì DB chính có `REGION-A`. Không có data map hoặc kiểm tra log, queue, backup và AI. Kết luận này **vượt bằng chứng đang có**.

### 32.4. Phương án kiểm tra theo lớp

1. **Data owner** lập danh mục trường và nhóm chủ thể.
2. **Privacy/Legal** xác định scope/điều kiện chuyển và nơi xử lý cần được đánh giá.
3. **Cloud team** liệt kê resource thật, replica, backup, multi-region settings.
4. **Engineering** kiểm tra mọi endpoint/SDK/worker, data contract và network.
5. **Vendor management** rà subprocessor, điều khoản, địa điểm lưu/xử lý/support.
6. **Security** xem IAM/JIT, mã hóa, log minimization, kill switch.
7. **QA** tạo test data giả để kiểm chứng upload, event, lỗi, AI, restore.
8. **Người có thẩm quyền** quyết định đúng phạm vi và điều kiện chưa hoàn tất.

### 32.5. Phát hiện 1 — Log lỗi có email và bài làm

Agent APM gửi payload sang dịch vụ khác nơi đã được kể ban đầu. Đây là **finding về bản đồ dữ liệu, minimization và địa điểm**.

Hành động phù hợp:

- Xác định log nào thực sự có dữ liệu cá nhân, thời điểm và người nhận.
- Đánh giá nghĩa vụ và rủi ro, không tự coi “đã mã hóa” là đủ.
- Che/remove nội dung không cần, thay cấu hình exporter nếu phù hợp.
- Kiểm chứng trace bằng dữ liệu giả và đánh giá bản sao đã tồn.
- Cập nhật data map, scope và release test.

### 32.6. Phát hiện 2 — Backup chạy đến vùng dự phòng chưa được rà

Đội vận hành nói “để an toàn khi mất vùng chính”. Đây có thể là nhu cầu hợp lệ, nhưng **không làm bước đánh giá điều kiện chuyển dữ liệu biến mất**.

Hành động: xác định loại backup, mốc, vùng thật, quyền, thời hạn; xem yêu cầu pháp lý/hợp đồng; chọn phương án DR phù hợp đã được xét và kiểm tra việc sao chép đang tồn.

### 32.7. Phát hiện 3 — Thư viện AI tự chọn endpoint

Bản SDK được cập nhật và gọi model endpoint khác cấu hình mà product tưởng đang dùng. Việc **đổi model hoặc default routing** cần review về bên nhận, địa điểm xử lý, dữ liệu đầu vào và log.

Nếu chưa đủ bằng chứng, giữ tính năng AI ở trạng thái **không gửi dữ liệu cá nhân thật**, nhưng không nhất thiết dừng chức năng học chính khi có thể tách biệt.

### 32.8. Phát hiện 4 — CDN giữ file bài tập

Một số file upload có nội dung người thứ ba. Cần kiểm tra signed URL, cache policy, vùng/đặc tính edge, log và thời hạn; cân nhắc **không cache nội dung cá nhân** ở những đường không cần, dựa trên yêu cầu dịch vụ và kiểm soát đã đánh giá.

### 32.9. Phát hiện 5 — Support từ xa

Vendor vận hành có quyền mở dashboard diagnostics. Tùy giao diện, họ có thể chỉ thấy metric hoặc cả email/hồ sơ người học. Cần xác định **loại dữ liệu thật, nơi truy cập, vai trò, thỏa thuận, thời hạn, session audit và điều kiện pháp lý**. Không tự đánh đồng remote access với bản sao DB, nhưng cũng không bỏ qua.

### 32.10. Đánh giá kết quả cuối

| Hạng mục | Trạng thái học tập minh họa | Quyết định |
| --- | --- | --- |
| Primary DB | Đã xác minh nằm trong scope mong muốn. | Chỉ kết luận đối với primary DB. |
| Backup/DR | Chưa xác minh điều kiện vùng dự phòng. | Chặn bản sao ngoài phạm vi đang đánh giá, hoàn thiện phương án DR. |
| APM/log | Payload và đích khác scope dự kiến. | Khắc phục minimization, đánh giá dữ liệu đã gửi, retest. |
| CDN file cá nhân | Thiếu thông tin cache/dataflow. | Điều chỉnh thiết kế theo mức cần và đánh giá. |
| AI model API | Endpoint/region/vendor chưa được xác minh. | Pilot giả hoặc giữ tính năng chưa bật với dữ liệu thật. |
| Support access | Chưa xác định rõ quyền và địa điểm. | Review, giới hạn và kiểm chứng. |
| Core course delivery | Có thể tiếp tục trong phạm vi đã đủ điều kiện. | Tách tính năng phụ chưa đủ khỏi luồng chính khi khả thi. |

**Không phải mọi phát hiện đều là kết luận vi phạm luật.** Bảng nêu cách xử lý quản trị và kỹ thuật trước khi khẳng định một hoạt động nằm trong phạm vi được duyệt.

### 32.11. Khi người học yêu cầu xóa

Nguồn dữ liệu ở DB chính không phải nơi duy nhất cần xem. Ticket quyền phải có khả năng tìm bản sao ở **backup, file, index, queue, log, AI/vendor, BI và các region liên quan**, rồi xử lý theo quyền/ngoại lệ thực tế.

### 32.12. Khi khôi phục thảm họa

DR test phải kiểm tra **data location và trạng thái xử lý quyền hiện hành**, không chỉ thời gian máy chủ phục hồi. Không dùng việc khôi phục thành công để mặc nhiên hợp thức hóa bản sao ở nơi chưa đánh giá.

## 33. Những tình huống khó cần phân biệt

### 33.1. Ứng dụng chạy một vùng nhưng người dùng ở nhiều quốc gia

Vị trí của người dùng, nơi dữ liệu được thu và nơi server xử lý có thể khác. **Không suy toàn bộ nghĩa vụ chuyển giao chỉ từ địa chỉ IP người dùng**, cũng không suy dữ liệu được phép xử lý ở bất kỳ đâu chỉ vì người dùng truy cập từ nước khác.

### 33.2. Một request chỉ đi qua router ở nước khác

Đường truyền kỹ thuật, xử lý dữ liệu bởi bên nhận và nơi dữ liệu được lưu là những yếu tố khác nhau. Cần đánh giá theo **định nghĩa và điều kiện pháp lý cụ thể**, không khẳng định mọi hop mạng là một hoạt động chuyển giao độc lập.

### 33.3. Vendor nói “dữ liệu khách hàng nằm ở region X”

Hỏi chính xác **customer data, service-generated data, telemetry, log, support, backup và subprocessor** có nằm trong cam kết không. Không lấy tên marketing của tính năng “data residency” làm điều kiện pháp lý đầy đủ.

### 33.4. App deploy ở vùng khác để giảm độ trễ

Có thể tạo nhu cầu vận hành thật, nhưng phải xem **dữ liệu nào được xử lý ở compute mới, cách cache, nơi log và pháp lý áp dụng**. Nếu không phù hợp, cân nhắc phân phối nội dung tĩnh hoặc phương án ít dữ liệu cá nhân hơn.

### 33.5. Multiregion active-active

Kiến trúc active-active có thể sao chép bản ghi và trạng thái phiên giữa các vùng theo thời gian thực. Không thể kết luận chỉ từ một cờ “primary region”. Cần **topology, data class, conflict resolution, cache và recovery paths**.

### 33.6. Dịch vụ email có region riêng

Email có thể được gửi qua hạ tầng, log và nhà cung cấp phụ khác luồng học tập. Phải phân biệt **nội dung thông báo thiết yếu và marketing theo điều kiện**, địa chỉ liên lạc, người nhận, metadata và nơi xử lý.

### 33.7. Dữ liệu của trẻ em trong file nộp bài

Một học viên lớn tuổi có thể tải tài liệu chứa thông tin trẻ em. Kiểm tra data class theo **nội dung thực tế hoặc khả năng tồn tại của nhóm dữ liệu**, không chỉ tuổi của tài khoản upload.

### 33.8. Sự cố thiếu region inventory

Không nên kết luận “không có bản sao ngoài phạm vi” chỉ vì công cụ audit không có quyền liệt kê backup ở account phụ. Trạng thái đúng là **không đủ bằng chứng** và cần hành động khắc phục.

### 33.9. Log có dữ liệu nhưng được mã hóa end-to-end

Mã hóa có thể giúp giảm rủi ro truy cập, nhưng không tự thay phân tích **địa điểm, bên nhận, quyền giải mã, mục đích và luật áp dụng**.

### 33.10. Vendor nhận dữ liệu đã băm

Một hash cố định hoặc pseudonymous ID có thể vẫn liên kết được với cá nhân qua bảng nối hay tập dữ liệu khác. **Không mặc định hash làm dữ liệu vô danh** hoặc tự bỏ qua đánh giá chuyển giao.

## 34. Những ngộ nhận và lỗi điển hình

| Ngộ nhận | Vì sao sai hoặc thiếu? | Cách xử lý |
| --- | --- | --- |
| “Chọn region cho DB là xong.” | Có log, replica, backup, CDN, AI, support. | Data map toàn hệ thống và runtime tests. |
| “AZ khác đồng nghĩa quốc gia khác.” | AZ/region được nhà cung cấp định nghĩa riêng. | Xác minh topology/dịch vụ cụ thể. |
| “Một region nằm trong quốc gia là mọi xử lý đều trong quốc gia.” | Global services, vendor và remote access có thể khác. | Kiểm tra storage, processing, access và onward transfer. |
| “Dữ liệu mã hóa thì không có chuyển giao.” | Encryption không thay hoạt động/bên nhận. | Đánh giá điều kiện áp dụng, vị trí và key access. |
| “KMS cùng vùng thì mọi data đúng vùng.” | Data copy/log có thể ở nơi khác. | Kiểm tra riêng storage, backup, egress. |
| “Default region quyết định mọi tài nguyên.” | Dịch vụ/tài khoản/module có override. | Inventory và policy-as-code theo resource. |
| “Global service không chứa dữ liệu cá nhân.” | Metadata, ID hoặc log có thể liên quan. | Xem dịch vụ và dữ liệu thật. |
| “IP geolocation chứng minh server xử lý ở đó.” | Proxy/CDN/DNS và SaaS routing phức tạp. | Kết hợp dataflow, vendor terms và kiểm chứng. |
| “Có chứng chỉ bảo mật là đủ địa điểm hợp lệ.” | Chứng chỉ không thay phân tích chuyển giao. | Legal/privacy scope + config/runtime evidence. |
| “Chỉ file export mới là chuyển dữ liệu.” | API, support, SDK, log cũng có thể liên quan. | Kiểm tra đường tiếp cận và xử lý. |
| “Một lần phê duyệt cho mọi vùng DR.” | Scope/data/luật/recipient có thể khác. | Review từng vùng và kịch bản. |
| “Tắt replication là xóa mọi bản cũ.” | Backup, snapshot, archive còn tồn. | Inventory và xử lý bản sao theo điều kiện. |
| “Không thấy resource trong console nghĩa là không có.” | Quyền account hoặc managed resource bị bỏ sót. | Ghi phạm vi kiểm kê và thiếu bằng chứng. |
| “Mọi transfer ngoài biên đều bị cấm.” | Luật và cơ chế cho phép có thể khác. | Phân tích bối cảnh, không kết luận tuyệt đối. |
| “Mọi dữ liệu trong một vùng là tuân thủ pháp luật.” | Mục đích/căn cứ/quyền có thể vẫn sai. | Đánh giá privacy suốt vòng đời. |
| “Bật AI không ảnh hưởng location vì DB không đổi.” | Prompt/inference/log có thể qua vendor riêng. | Review từng model/API, data contract và output. |
| “Chỉ kiểm tra IaC khi merge.” | Console drift, SDK, vendor thay đổi ngoài Git. | Post-deploy, runtime và periodic checks. |
| “Điều tra sai vùng chỉ cần sửa config.” | Dữ liệu đã gửi có thể tồn tại nơi khác. | Incident, retention, vendor coordination và retest. |
| “Đã xóa DB chính nên đã đáp ứng mọi quyền.” | Replica, log, backup và output có thể còn. | Rights mapping và xác minh từng nguồn. |
| “Dùng break-glass được miễn mọi điều kiện.” | Khẩn cấp không tự tạo căn cứ pháp lý. | Runbook, điều kiện, hạn, audit và hậu kiểm. |

## 35. Bộ câu hỏi tự kiểm tra

**Câu 1.** Vì sao cấu hình `region` cho database không chứng minh toàn bộ hệ thống xử lý dữ liệu ở vùng đó?

**Gợi ý:** Còn replica, backup, log, CDN, queue, ETL, AI, vendor và support từ xa.

**Câu 2.** Sự khác nhau giữa storage location và processing location là gì?

**Gợi ý:** Dữ liệu có thể nằm ở một nơi nhưng được phân tích, suy luận hoặc xử lý ở nơi khác.

**Câu 3.** Có thể kết luận chuyển dữ liệu xuyên biên giới chỉ từ địa chỉ IP của API không?

**Gợi ý:** Không. Cần xác định dịch vụ, vai trò, dữ liệu, nơi xử lý, bên nhận và định nghĩa pháp luật áp dụng.

**Câu 4.** Multi-AZ có luôn là multi-region không?

**Gợi ý:** Không. Phải xác nhận cấu trúc vùng/zone của nhà cung cấp và dịch vụ cụ thể.

**Câu 5.** Một dịch vụ có “data residency region X” có đủ để bỏ qua log và support không?

**Gợi ý:** Không. Cần xem phạm vi cam kết và các lớp dữ liệu/đường truy cập.

**Câu 6.** Khi nào nên ghi `pending_evidence` thay vì `pass`?

**Gợi ý:** Khi không xác minh được resource, bản sao, vendor, điều kiện pháp lý hoặc quyền truy cập liên quan.

**Câu 7.** KMS key lưu đúng vùng có tự khiến bản backup dữ liệu ở vùng khác phù hợp không?

**Gợi ý:** Không. Vị trí khóa và dữ liệu là hai vấn đề riêng; encryption không thay điều kiện chuyển.

**Câu 8.** Vì sao một AI API có thể làm thay đổi phân tích location dù database không đổi?

**Gợi ý:** Prompt, context, log và output có thể được xử lý bởi vendor/model ở nơi khác.

**Câu 9.** Có nên coi egress allowlist theo IP là cơ chế đủ duy nhất không?

**Gợi ý:** Không. IP, CDN, domain và dịch vụ có thể thay; cần purpose, recipient, data contract và vendor mapping.

**Câu 10.** Khi đổi default region trong CLI, có tự di chuyển tất cả tài nguyên cũ không?

**Gợi ý:** Không. Cần inventory thực tế và cấu hình từng dịch vụ/tài khoản.

**Câu 11.** Một read replica ở vùng mới cần xem gì ngoài thông số region?

**Gợi ý:** Dữ liệu gì được replicate, ai đọc, quyền, backup, log, mục đích, luật và khả năng dừng.

**Câu 12.** Vì sao DR test không nên mặc định dùng toàn bộ hồ sơ người học thật?

**Gợi ý:** Có thể kiểm tra bằng dữ liệu giả hoặc phạm vi được phép, tránh tạo bản sao thừa.

**Câu 13.** Một người hỗ trợ từ xa xem dữ liệu nhưng không tải file. Có thể bỏ qua kiểm tra privacy không?

**Gợi ý:** Không. Tiếp cận từ xa cũng cần phân tích theo vai trò và luật áp dụng.

**Câu 14.** Bảng kê tài nguyên không liệt kê được account khác vì thiếu quyền. Kết luận nào đúng?

**Gợi ý:** Chưa đủ bao phủ, không phải không có tài nguyên.

**Câu 15.** Một log exporter chứa email chuyển sang SaaS mới. Nên kiểm tra và làm gì?

**Gợi ý:** Xác định luồng, scope, điều kiện, dừng/giảm dữ liệu, đánh giá bản đã gửi và retest.

**Câu 16.** Khi có yêu cầu xóa, chỉ xóa bản ở primary DB có đủ không?

**Gợi ý:** Không tự kết luận; xem replica, cache, index, backup, vendor, AI và ngoại lệ hợp lệ.

**Câu 17.** Khi restore backup cũ, những trạng thái nào có thể cần tái áp dụng?

**Gợi ý:** Quyền, lựa chọn, yêu cầu xóa/hạn chế, grant, cấu hình chuyển dữ liệu đã dừng.

**Câu 18.** Một CDN có thể làm kiểm tra vùng phức tạp hơn thế nào?

**Gợi ý:** Edge cache, log và bản sao nội dung có thể đi khác origin; cần xem đặc tính dịch vụ.

**Câu 19.** Tại sao policy-as-code không tự bảo đảm compliance?

**Gợi ý:** IaC có thể thiếu runtime/vendor; một vùng đúng không xác lập căn cứ/mục đích pháp lý.

**Câu 20.** Một job được enqueue khi region còn approved nhưng chạy sau khi policy bị thu hồi. Cần làm gì?

**Gợi ý:** Kiểm tra chính sách hiện hành trước xử lý khi liên quan, không chỉ khi enqueue.

**Câu 21.** Vì sao không nên dùng `allow_all_regions` khi IdP/region chính lỗi?

**Gợi ý:** Đường khẩn cần được thiết kế, đánh giá và giám sát từ trước, không bỏ hết kiểm soát.

**Câu 22.** Nếu một resource ngoài scope chưa có dữ liệu thật, có nên tự báo đã vi phạm luật không?

**Gợi ý:** Cần điều tra trạng thái, dữ liệu và điều kiện; phân biệt rủi ro cấu hình với hoạt động đã xảy ra.

**Câu 23.** Khi vendor đổi subprocessor lưu telemetry, bằng chứng nào cần cập nhật?

**Gợi ý:** Recipient dataflow, nơi xử lý, terms/contract, điều kiện chuyển, location register và test phù hợp.

**Câu 24.** Tại sao dữ liệu đã bỏ tên vẫn có thể phải kiểm tra location?

**Gợi ý:** Mã, metadata, embedding hoặc nguồn kết hợp vẫn có thể nhận diện cá nhân.

## 36. Checklist sử dụng trực tiếp khi kiểm tra cấu hình vùng

### A. Phạm vi và điều kiện

- [ ] Đã xác định dịch vụ, môi trường, account/project, tenant và owner.
- [ ] Có data map theo nhóm dữ liệu, mục đích và chủ thể.
- [ ] Có phân tích nơi lưu, nơi xử lý, remote access và các bên nhận.
- [ ] Đã xác định luật/hợp đồng/điều kiện liên quan theo đúng hoạt động.
- [ ] Không đồng nhất chọn vùng với quyền xử lý hoặc chuyển dữ liệu.
- [ ] Phân biệt desired, approved, configured, observed và verified.
- [ ] Có quyết định vùng với scope, phiên bản, người có thẩm quyền và hiệu lực.
- [ ] Dữ liệu trẻ em, nhân viên, nhạy cảm và người thứ ba được xem khi liên quan.
- [ ] Đã xem yêu cầu PIA/DPIA/đánh giá tác động nếu điều kiện/rủi ro yêu cầu.
- [ ] Không coi một quốc gia/region luôn hợp lệ hoặc luôn bị cấm khi chưa đánh giá.

### B. Cloud, hạ tầng và bản sao

- [ ] Đã kiểm tra default region và override của từng module cần thiết.
- [ ] Có inventory resource thật ở mọi account/environment liên quan.
- [ ] Có đánh giá các dịch vụ global/multi-region nếu xử lý dữ liệu cá nhân.
- [ ] Đã kiểm tra primary database và read replicas.
- [ ] Đã kiểm tra object storage, file versioning và replication.
- [ ] Đã kiểm tra cache, search, vector index và snapshots.
- [ ] Đã kiểm tra queue, dead-letter, streaming/CDC và ETL staging.
- [ ] Đã kiểm tra backup region, retention và restore location.
- [ ] Đã kiểm tra DR target và automatic/manual failover path.
- [ ] Đã kiểm tra KMS/secret/key replication và quyền decrypt.
- [ ] Đã kiểm tra CDN/edge, file processor, thumbnail, virus scan.
- [ ] Có cơ chế phát hiện resource không nằm trong IaC.

### C. Vendor, mạng và quyền truy cập

- [ ] Endpoint/egress được đối chiếu với bên nhận và data contract.
- [ ] Không kết luận nơi xử lý chỉ từ IP hoặc tên domain.
- [ ] Đã xem vendor service, gói, model/SDK và version thật.
- [ ] Có thông tin subprocessor, log, support, nơi lưu và nơi xử lý.
- [ ] Đã kiểm tra log/APM/SIEM/alert không gửi dữ liệu thừa ngoài scope.
- [ ] Đã kiểm tra remote support access và session recording khi liên quan.
- [ ] Có IAM/PAM/JIT/hạn quyền và kiểm chứng revocation khi phù hợp.
- [ ] Đã xem AI prompt, retrieval, embedding, output và model provider.
- [ ] Có cách dừng endpoint không được duyệt mà không mở wildcard để thay thế.
- [ ] Thay vendor/region/subprocessor tạo trigger review theo nghĩa vụ.

### D. Kiểm chứng và sự cố

- [ ] IaC và resource policy được kiểm tra trước deploy.
- [ ] Runtime inventory và network trace được đối chiếu sau deploy.
- [ ] Dùng dữ liệu giả khi có thể để kiểm thử các nhánh.
- [ ] Có negative tests cho replica, backup, AI, log và CDN sai vùng.
- [ ] Có diễn tập failover/restore với data location được xác minh.
- [ ] Có test job retry/replay và policy hết hiệu lực.
- [ ] Có phát hiện drift từ console, SDK/vendor ngoài Git.
- [ ] Finding có source, bằng chứng, owner, độ rủi ro và điều kiện chặn.
- [ ] Không đóng finding chỉ bằng việc merge code khi bản sao ngoài scope còn.
- [ ] Sai lệch được xử lý trung thực theo quy trình sự cố/nghĩa vụ khi cần.
- [ ] Audit ghi metadata tối thiểu, không chép payload cá nhân thừa.

### E. Vòng đời và tái đánh giá

- [ ] Có bản đồ nơi dữ liệu tồn tại khi người học thực hiện quyền.
- [ ] Có cơ chế xử lý replica, backup, cache, index, queue, vendor theo điều kiện.
- [ ] Không coi xóa nguồn là xóa tự động mọi bản sao.
- [ ] Có quy tắc retention riêng cho data, log, evidence và ngoại lệ giữ hợp lệ.
- [ ] Đã xác định luồng/người nhận phải dừng khi mục đích hoặc hợp đồng kết thúc.
- [ ] Restore không làm sống lại quyền hoặc transfer policy cũ.
- [ ] Có kỳ review và trigger khi thêm data class, mục đích, region, vendor, AI.
- [ ] Đã phân công trách nhiệm giữa data owner, infra, privacy/legal, security và QA.
- [ ] Báo cáo kết luận nêu rõ **scope đã xác minh và giới hạn bằng chứng**.
- [ ] Còn điều kiện chưa rõ thì ghi pending/review, không tự đánh dấu approved.

Checklist là công cụ quản trị và kiểm thử, **không phải giấy chứng nhận tuân thủ pháp luật**. Việc kiểm tra vùng triển khai phải được thực hiện cùng với đánh giá hoạt động xử lý và luồng chia sẻ thực tế.

## 37. Mẫu kết luận sau một đợt rà soát

Một kết luận hữu ích không chỉ viết “Pass: Đúng region”, mà phải nêu rõ phạm vi và phần còn thiếu.

~~~text
KẾT QUẢ ĐÁNH GIÁ VÙNG — MẪU HỌC TẬP

Dịch vụ: Nền tảng học tập (mô phỏng)
Môi trường: Synthetic test / dữ liệu giả
Data classes: hồ sơ và tiến độ học được mô phỏng
Mục đích: course delivery demo
Phiên bản hồ sơ: REGION-APPROVAL-DEMO-V1

Đã kiểm tra:
- Primary DB và app compute theo inventory được cung cấp.
- Một đường upload và một đường queue với dữ liệu giả.
- Log exporter của bản build test.

Chưa xác minh:
- Backup/restore region thực tế của production.
- CDN edge cache đối với file người học.
- Vendor AI và các nơi xử lý phụ.
- Remote support access theo vùng/điều kiện.
- Nghĩa vụ pháp lý cho chuyển giao production.

Phát hiện cần xử lý:
- REGION-FINDING-DEMO-01: backup destination pending.
- REGION-FINDING-DEMO-02: vendor processing location pending.

Kết luận:
Không đủ bằng chứng để xác nhận toàn bộ production dataflow
nằm trong phạm vi vùng đã phê duyệt. Không bật các luồng
chưa được đánh giá; giao owner xác minh và review trước quyết định.

Trạng thái: NOT_APPROVED_FOR_UNREVIEWED_PERSONAL_DATA_FLOW
~~~

### 37.1. “Chưa đủ bằng chứng” là một kết luận có giá trị

Không cần biến mọi báo cáo thành pass/fail tuyệt đối. Trong hệ thống phức tạp, quan trọng là **trình bày trung thực những gì đã thấy, điều chưa biết, phạm vi rủi ro và quyết định được phép**.

### 37.2. Khi một phần hệ thống đạt

Có thể **xác nhận riêng một đường** (ví dụ primary DB và API) mà vẫn để những đường khác ở trạng thái pending. Không nên mở rộng kết luận một phần thành xác nhận tổng thể.

## 38. Kết luận

**Kiểm tra cấu hình vùng triển khai** không phải thao tác nhìn một tham số `region`, mà là quá trình **đối chiếu thiết kế đã đánh giá với tài nguyên, luồng xử lý, bản sao, bên nhận và quyền truy cập thật**. Một kiến trúc gồm database, queue, log, backup, CDN, AI, support và DR có thể đặt nhiều loại dữ liệu ở nhiều nơi ngay cả khi ứng dụng chính dùng một region.

Một chương trình kiểm soát đáng tin cậy cần **bản đồ dữ liệu, phạm vi được phê duyệt theo mục đích, kiểm kê resource và endpoint, IaC guardrail, test runtime, phát hiện drift, cơ chế chặn/khắc phục, quản trị vendor và tái đánh giá khi thay đổi**. Vùng triển khai phải được xem cùng với **căn cứ xử lý, thông báo minh bạch, quyền chủ thể, giới hạn mục đích, tối thiểu hóa, lưu giữ/xóa và đánh giá tác động** theo luật/hợp đồng áp dụng.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, câu hỏi quan trọng không phải **“Chúng ta đã chọn region nào?”**, mà là **“Dữ liệu của ai đang được lưu, xử lý, sao chép và tiếp cận tại những nơi nào; điều kiện nào cho phép từng luồng; bằng chứng nào xác minh thực tế; và hệ thống sẽ dừng, khắc phục, thông báo hoặc tái đánh giá thế nào khi vùng hoặc bên nhận thay đổi?”**
