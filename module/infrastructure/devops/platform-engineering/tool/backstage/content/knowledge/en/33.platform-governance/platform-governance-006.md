# Đánh giá scorecard hoặc tiêu chuẩn phần mềm qua plugin hoặc công cụ được chọn

> **Chương:** Quản trị nền tảng  
> **Mô-đun:** DEVOPS_BACKSTAGE  
> **Phạm vi:** xây dựng cách đánh giá mức độ tuân thủ tiêu chuẩn phần mềm của từng Component trong Backstage; lựa chọn plugin hoặc công cụ phù hợp, thu thập bằng chứng, tính điểm, áp dụng quyền truy cập và đưa kết quả vào quy trình cải tiến.

## 1. Mục tiêu và bối cảnh

Một developer portal chỉ hữu ích khi thông tin trong Software Catalog giúp đội ngũ đưa ra quyết định. Catalog cho biết service nào tồn tại, ai sở hữu, thuộc System nào và tài liệu nằm ở đâu. Tuy nhiên, metadata đầy đủ chưa chứng minh service có kiểm thử, bảo mật, quan sát, backup hay quy trình vận hành đạt chuẩn.

Scorecard biến các tiêu chuẩn nền tảng thành những kiểm tra có thể quan sát. Người dùng có thể xem một Component đang đáp ứng yêu cầu nào, thiếu bằng chứng nào, mức độ quan trọng ra sao và cần làm gì tiếp theo.

Sau bài này, người học có thể:

1. Phân biệt scorecard, software standard, policy gate và dashboard trạng thái.
2. Chọn plugin Backstage hoặc công cụ ngoài dựa trên nguồn dữ liệu, khả năng mở rộng, quyền truy cập và chi phí vận hành.
3. Xác định tiêu chí có thể đo, nguồn sự thật, bằng chứng, chủ sở hữu và chu kỳ cập nhật.
4. Thiết kế cách tính điểm có trọng số nhưng không để điểm trung bình che giấu lỗi nghiêm trọng.
5. Tích hợp kết quả từ Catalog, CI/CD, kiểm thử, security scanner, TechDocs và observability.
6. Hiển thị kết quả đúng Component và đúng người dùng, bảo vệ thông tin nhạy cảm.
7. Quản lý exception có lý do, người phê duyệt, thời hạn và kế hoạch khắc phục.
8. Dùng scorecard để ưu tiên cải tiến và theo dõi xu hướng theo thời gian.

### 1.1. Scorecard giải quyết vấn đề gì?

Giả sử tổ chức có hàng trăm service. Mỗi đội có thể dùng cách khác nhau để mô tả owner, kiểm thử, scan lỗ hổng, dashboard, runbook và quy trình release. Platform team cần trả lời các câu hỏi:

- Service nào chưa có owner rõ ràng?
- Component production nào chưa có tài liệu vận hành?
- Pipeline nào chưa thực hiện kiểm tra bảo mật bắt buộc?
- Service nào không có tín hiệu sức khỏe hoặc alert?
- Bằng chứng nào đã quá hạn hoặc không còn gắn với release hiện tại?
- Đội nào cần hỗ trợ trước khi áp dụng một tiêu chuẩn mới?

Scorecard tổng hợp các câu trả lời theo một bộ tiêu chí thống nhất. Nó giúp nhìn thấy khoảng trống và hành động cải thiện; nó không thay thế đánh giá kỹ thuật chuyên sâu, review bảo mật hoặc quyết định của người chịu trách nhiệm.

### 1.2. Phân biệt bốn khái niệm

| Khái niệm | Mục đích | Ví dụ |
|---|---|---|
| Software standard | Mô tả điều kiện tổ chức mong đợi | Production service phải có owner, runbook và CI |
| Scorecard | Đo mức đáp ứng tiêu chuẩn bằng evidence | 7/9 tiêu chí đạt, còn thiếu backup evidence |
| Policy gate | Quyết định có cho phép hành động hay không | Không release khi còn Critical vulnerability chưa xử lý |
| Dashboard | Hiển thị trạng thái, xu hướng và phân bố | Tỷ lệ service đạt chuẩn theo System hoặc Group |

Một Component có thể đạt điểm tổng cao nhưng vẫn không được phép release nếu vi phạm một hard gate. Điểm scorecard dùng để đánh giá tổng thể; policy gate dùng để chặn một hành động cụ thể theo rủi ro.

## 2. Xác định phạm vi và đối tượng đánh giá

Trước khi chọn plugin, quyết định chính xác scorecard đánh giá loại tài nguyên nào và ở thời điểm nào.

### 2.1. Chọn loại entity

Backstage Software Catalog thường quản lý các entity như:

- **Component:** service, website, library hoặc ứng dụng.
- **API:** giao diện mà Component cung cấp.
- **System:** nhóm các Component và API cùng phục vụ một năng lực.
- **Resource:** database, queue, bucket hoặc tài nguyên hạ tầng.
- **Group/User:** đội và danh tính chịu trách nhiệm.

Không áp dụng cùng một checklist cho mọi kind. Ví dụ, tiêu chí deployment và on-call phù hợp với production service; một library dùng chung có thể cần kiểm tra versioning, release process và ownership nhưng không cần runtime dashboard.

Xác định applicability theo kind, type, lifecycle, criticality hoặc metadata đã được tổ chức chuẩn hóa. Không dùng điều kiện mơ hồ như “service quan trọng” nếu không có field hoặc quy tắc xác định.

### 2.2. Chia profile theo mức độ rủi ro

Ví dụ:

| Profile | Đối tượng | Nhóm yêu cầu |
|---|---|---|
| Prototype | Thử nghiệm, chưa phục vụ production | Owner, repository, cách liên hệ |
| Standard service | Service đang phát triển hoặc vận hành thông thường | Catalog, CI, test, docs, observability |
| Production critical | Service ảnh hưởng nghiệp vụ quan trọng | Toàn bộ standard service và security, SLO, backup, restore, incident readiness |
| Shared library | Package được nhiều Component sử dụng | Owner, versioning, release, dependency/security, docs |

Profile là policy của tổ chức, không phải thuộc tính tự động của Backstage. Cần định nghĩa ai được phép gán profile, cách review và lịch sử thay đổi.

### 2.3. Chọn phạm vi thời gian

Scorecard có thể phản ánh:

- **Snapshot hiện tại:** trạng thái mới nhất của một Component.
- **Trạng thái tại release:** bằng chứng gắn với commit/image digest.
- **Xu hướng:** điểm và các tiêu chí thay đổi qua ngày/tuần/tháng.
- **Portfolio view:** tổng hợp theo Group, System hoặc profile.

Không trộn bằng chứng từ các thời điểm khác nhau mà không ghi timestamp. Một scan bảo mật của commit cũ không chứng minh image đang chạy hiện tại đã được scan.

## 3. Xác định tiêu chuẩn và tiêu chí có thể kiểm tra

Tiêu chuẩn tốt phải diễn đạt được điều kiện, cách xác minh, nguồn dữ liệu và hành động khi không đạt.

### 3.1. Nhóm tiêu chuẩn tham khảo

| Nhóm | Tiêu chí ví dụ | Nguồn evidence |
|---|---|---|
| Ownership & Catalog | Có owner hợp lệ, System, lifecycle và metadata bắt buộc | Software Catalog |
| Documentation | Có TechDocs, runbook và hướng dẫn hỗ trợ | TechDocs/repository |
| CI/CD | Có pipeline chuẩn và lần chạy gần nhất đạt | CI provider |
| Quality | Có unit/integration test và quality threshold | CI/test report/quality tool |
| Security | Có dependency scan, SAST và xử lý finding nghiêm trọng | SAST/SCA/container scanner |
| Supply chain | Artifact có provenance, SBOM và quy trình ký phù hợp | Build platform/registry |
| Operations | Có dashboard, alert, log và trace cần thiết | Observability platform |
| Reliability | Có SLO, backup/restore evidence và runbook sự cố | SLO/backup/incident tools |
| Release | Có quy trình promotion, approval và rollback | CD/GitOps platform |
| Access | Quyền repository, deployment và portal theo nguyên tắc least privilege | SCM/IAM/audit system |

Không bắt buộc mọi Component phải đáp ứng tất cả tiêu chí. Dùng profile và applicability để tránh chấm sai đối tượng.

### 3.2. Viết tiêu chí theo cấu trúc rõ ràng

Mỗi tiêu chí nên trả lời:

1. **What:** điều kiện cần đạt là gì?
2. **Why:** rủi ro hoặc giá trị nào được kiểm soát?
3. **Scope:** áp dụng cho loại entity/profile nào?
4. **Source:** hệ thống nào là nguồn sự thật?
5. **Evidence:** dữ liệu nào chứng minh đạt?
6. **Freshness:** bằng chứng có hiệu lực trong bao lâu?
7. **Evaluation:** phép kiểm tra và ngưỡng là gì?
8. **Severity:** ảnh hưởng nếu không đạt?
9. **Owner:** ai xử lý khi fail?
10. **Remediation:** bước tiếp theo là gì?

Ví dụ tiêu chí “có owner” chưa đủ nếu chỉ kiểm tra chuỗi `spec.owner` không rỗng. Cần xác nhận entity reference phân giải tới Group/User tồn tại, có owner chịu trách nhiệm và metadata không trỏ tới một nhóm đã ngừng hoạt động.

### 3.3. Tránh tiêu chí không đo được

Các câu như “code tốt”, “service an toàn”, “tài liệu đầy đủ” không thể tự động chấm nếu không định nghĩa phép kiểm tra.

Chuyển thành điều kiện có thể xác minh:

- “Code tốt” → test suite bắt buộc pass, quality threshold do tổ chức chọn được đáp ứng.
- “Service an toàn” → scan của release hiện tại không có finding vượt severity gate chưa được chấp nhận.
- “Có tài liệu” → entity có TechDocs reference hợp lệ và trang runbook được publish, truy cập được bởi nhóm vận hành.
- “Có monitoring” → dashboard và alert được liên kết, có dữ liệu trong cửa sổ gần nhất.
- “Có backup” → có bản backup thành công và bằng chứng restore drill còn hiệu lực.

Không đặt ngưỡng phần trăm coverage hoặc tuổi bằng chứng theo một con số phổ quát. Chọn ngưỡng theo rủi ro, SLO và chính sách nội bộ, sau đó ghi rõ trong phiên bản tiêu chuẩn.

### 3.4. Kết hợp Software Templates để ngăn lỗi từ đầu

Software Templates/Scaffolder là cơ chế tạo service theo skeleton và quy ước của nền tảng. Template có thể cung cấp sẵn catalog descriptor, owner field, cấu trúc TechDocs, pipeline, test workflow và các file cấu hình chuẩn. Đây là kiểm soát phòng ngừa: giúp Component mới bắt đầu đúng chuẩn ngay khi được tạo.

Scorecard là kiểm soát phát hiện: nó xác minh trạng thái thực tế sau khi repository được tạo và trong suốt vòng đời. Không nên chỉ chấm PASS vì một Component từng được tạo từ template. Template có thể đã lỗi thời hoặc repository đã thay đổi sau đó. Evidence nên kiểm tra kết quả hiện tại, ví dụ owner resolve được, pipeline tồn tại, TechDocs build thành công và policy file còn hiệu lực.

Có thể ghi template ID/version vào metadata hoặc build provenance nếu tổ chức cần truy vết. Annotation riêng của tổ chức phải được đặt namespace riêng và validate; không coi đó là annotation mặc định của Backstage. Với service cũ không sinh từ template, áp dụng cùng tiêu chí đầu ra và có thể lập lộ trình migration thay vì tự động đánh FAIL chỉ vì thiếu template provenance.

## 4. Lựa chọn plugin hoặc công cụ đánh giá

Có ba hướng phổ biến. Chúng có thể kết hợp, nhưng cần xác định một nguồn chịu trách nhiệm cho mỗi loại fact.

### 4.1. Plugin Tech Insights trong hệ sinh thái Backstage

Tech Insights là một lựa chọn trong hệ sinh thái cộng đồng Backstage để thu thập facts và hiển thị các checks/scorecards trên entity. Mô hình khái niệm thường gồm:

- **Fact retriever:** lấy dữ liệu từ Catalog hoặc hệ thống tích hợp.
- **Fact:** giá trị đã thu thập, có ngữ cảnh entity và thời điểm.
- **Check:** quy tắc đánh giá fact theo điều kiện.
- **Scorecard/check result:** kết quả kiểm tra gắn với entity.
- **Frontend plugin:** hiển thị trạng thái và thông tin giúp người dùng xử lý.

Phù hợp khi tổ chức muốn trải nghiệm đánh giá nằm ngay trong portal và có thể viết retriever/check cho nguồn dữ liệu riêng.

Trước khi chọn, kiểm tra phiên bản package, backend/frontend API, cách đăng ký retriever, cách lưu kết quả và khả năng tương thích với phiên bản Backstage đang triển khai. Plugin cộng đồng có thể thay đổi API theo release; không sao chép cấu hình từ một phiên bản khác mà chưa kiểm chứng.

### 4.2. Tự xây dựng plugin hoặc service scorecard

Chọn hướng custom khi:

- Tiêu chuẩn nghiệp vụ đặc thù.
- Cần workflow exception hoặc approval riêng.
- Có nhiều nguồn dữ liệu không được plugin hiện có hỗ trợ.
- Cần logic đánh giá theo System, tenant hoặc profile phức tạp.
- Cần kiểm soát chặt cách lưu evidence, audit và quyền truy cập.

Kiến trúc nên tách phần thu thập dữ liệu, chuẩn hóa fact, đánh giá policy và hiển thị UI. Tránh nhúng toàn bộ logic vào React component hoặc gọi trực tiếp các hệ thống ngoài từ browser.

### 4.3. Dùng công cụ chuyên biệt bên ngoài

Một số tiêu chí được đánh giá tốt hơn bởi công cụ chuyên dụng:

| Nhu cầu | Nhóm công cụ có thể dùng |
|---|---|
| Code quality và coverage | SonarQube hoặc quality platform tương đương |
| SAST/SCA và vulnerability | Snyk, GitHub/GitLab security hoặc scanner được tổ chức chọn |
| Supply-chain posture | SBOM, provenance, signing và OpenSSF Scorecard cho repository phù hợp |
| CI/CD | GitHub Actions, GitLab CI, Jenkins hoặc nền tảng build nội bộ |
| Kubernetes/IaC policy | OPA/Conftest, policy engine hoặc admission controller |
| Observability/SLO | Prometheus/Grafana hoặc nền tảng observability hiện có |
| Backup/restore | Hệ thống backup, database platform và kết quả restore drill |

Backstage có thể hiển thị trạng thái hoặc liên kết tới công cụ nguồn. Không nên viết lại logic chuyên môn của scanner trong plugin nếu công cụ nguồn đã cung cấp kết quả đáng tin cậy và có API phù hợp.

### 4.4. Ma trận lựa chọn

| Tiêu chí lựa chọn | Tech Insights/plugin | Custom plugin/service | Công cụ ngoài |
|---|---|---|---|
| Trải nghiệm ngay trong Catalog | Tốt khi tương thích | Có thể thiết kế theo nhu cầu | Cần tích hợp UI/link/API |
| Tiêu chuẩn riêng | Qua retriever/check phù hợp | Linh hoạt cao | Tùy API/export |
| Nguồn dữ liệu chuyên môn | Cần adapter | Cần adapter | Thường có sẵn |
| Vận hành | Theo vòng đời plugin | Đội platform chịu trách nhiệm | Theo vendor/tool |
| Workflow exception | Phụ thuộc khả năng plugin | Có thể tùy biến | Có thể có sẵn |
| Audit/permission | Phải xác minh implementation | Chủ động thiết kế | Phụ thuộc tool và integration |
| Chi phí | Công sức tích hợp/vận hành | Chi phí phát triển và bảo trì | License, hạ tầng và tích hợp |

### 4.5. Câu hỏi trước khi quyết định

- Có thể lấy fact theo entity ref ổn định không?
- API có hỗ trợ service account quyền chỉ đọc không?
- Dữ liệu có timestamp, commit, image digest hoặc release ID không?
- Có thể phân biệt FAIL với UNKNOWN và lỗi thu thập không?
- Có hỗ trợ phân quyền theo user/group/resource không?
- Có thể giới hạn tần suất gọi API và xử lý rate limit không?
- Có cách lưu audit trail và lịch sử thay đổi policy không?
- Có thể export hoặc thay công cụ mà không mất dữ liệu chuẩn hóa không?
- Ai chịu trách nhiệm cập nhật adapter khi API bên ngoài đổi?

## 5. Thiết kế kiến trúc dữ liệu scorecard

Dùng một luồng thống nhất để kết quả có thể so sánh giữa các nguồn.

~~~text
Backstage Software Catalog
          |
          | entityRef, kind, owner, profile
          v
   Scorecard Orchestrator
          |
          +------ Catalog facts
          +------ CI/CD adapter
          +------ Security adapter
          +------ TechDocs adapter
          +------ Observability adapter
          +------ Backup / SLO adapter
          |
          v
   Normalized Fact Store
          |
          v
   Policy / Check Evaluator
          |
          +------ PASS / FAIL
          +------ UNKNOWN / NOT_APPLICABLE
          +------ EXEMPT with approval
          |
          v
   Scorecard Result + Evidence
          |
          +------ Backstage entity page
          +------ Portfolio dashboard
          +------ CI/CD policy gate (nếu được cấu hình)
          +------ Remediation workflow
~~~

### 5.1. Dùng entity reference làm khóa liên kết

Mỗi fact cần gắn với một định danh Catalog ổn định, thường là entity reference gồm kind, namespace và name. Không liên kết chỉ bằng tên hiển thị vì tên có thể trùng hoặc thay đổi.

Nếu dữ liệu ngoài dùng repository slug, project ID hoặc cloud resource ID, lưu mapping có kiểm soát tới entity ref. Catalog annotation có thể hỗ trợ mapping, nhưng annotation cần được chuẩn hóa và validate.

Ví dụ metadata Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: API xử lý đơn hàng
  annotations:
    github.com/project-slug: acme-platform/orders-api
    backstage.io/techdocs-ref: dir:.
    acme.io/scorecard-profile: production-service
spec:
  type: service
  lifecycle: production
  owner: group:default/commerce-team
  system: commerce
~~~

Trong ví dụ, `acme.io/scorecard-profile` là annotation riêng của tổ chức, không phải annotation mặc định của Backstage. SCM annotation phải khớp integration đang dùng. Owner và System cần trỏ tới entity hợp lệ.

### 5.2. Chuẩn hóa fact

Một fact nên có ít nhất:

| Field | Ý nghĩa |
|---|---|
| entityRef | Component/API/System được đánh giá |
| factId | Tên fact ổn định |
| value | Giá trị hoặc trạng thái có kiểu |
| source | Hệ thống nguồn |
| collectedAt | Thời điểm thu thập |
| validUntil | Hạn hiệu lực nếu có |
| sourceVersion | Commit, build, scan hoặc release ID |
| evidenceRef | Link hoặc ID tới bằng chứng |
| collectorVersion | Phiên bản adapter/retriever |
| error | Lỗi thu thập đã chuẩn hóa, không chứa secret |

Không chỉ lưu boolean. Ví dụ fact `criticalVulnerabilityCount` cần giữ số lượng, severity policy, scan ID và thời điểm scan để người đọc hiểu vì sao check fail.

### 5.3. Phân biệt trạng thái

Dùng các trạng thái rõ ràng:

- **PASS:** có evidence mới, phép kiểm tra đạt.
- **FAIL:** evidence hợp lệ cho thấy điều kiện không đạt.
- **UNKNOWN:** thiếu dữ liệu, lỗi truy vấn, evidence quá hạn hoặc nguồn chưa sẵn sàng.
- **NOT_APPLICABLE:** tiêu chí không áp dụng cho profile/entity này theo quy tắc đã định nghĩa.
- **EXEMPT:** có exception được phê duyệt và còn hiệu lực.

Không biến lỗi API thành FAIL của service. Nếu scanner không truy cập được, kết quả là UNKNOWN/collection error; nếu scanner chạy thành công và phát hiện vi phạm, đó là FAIL.

## 6. Xây dựng bộ tiêu chí và trọng số

### 6.1. Ví dụ profile production service

Bảng dưới là ví dụ để bắt đầu thảo luận. Trọng số, ngưỡng và hard gate cần được điều chỉnh theo chính sách tổ chức.

| ID | Tiêu chí | Trọng số | Mức độ | Nguồn |
|---|---|---:|---|---|
| C01 | Owner tồn tại và resolve được | 10 | Critical | Catalog |
| C02 | TechDocs/runbook được publish | 10 | High | TechDocs |
| C03 | Pipeline chuẩn chạy thành công gần nhất | 10 | High | CI/CD |
| C04 | Test suite bắt buộc đạt | 10 | High | CI/test report |
| C05 | Không có Critical finding chưa xử lý | 20 | Critical gate | Security scanner |
| C06 | Artifact có SBOM/provenance theo policy | 10 | High | Build/registry |
| C07 | Dashboard và alert liên kết hợp lệ | 10 | High | Observability |
| C08 | SLO hoặc health objective được khai báo | 5 | Medium | SLO platform |
| C09 | Backup/restore evidence còn hiệu lực | 10 | Critical với profile phù hợp | Backup platform |
| C10 | Quy trình release/rollback có tài liệu | 5 | Medium | CI/CD/TechDocs |

Tổng trọng số ví dụ là 100. Với library hoặc prototype, profile có thể bỏ qua tiêu chí runtime/backup theo applicability đã phê duyệt.

### 6.2. Mô hình tính điểm

Một mô hình đơn giản:

\[
Score = 100 \times
\frac{\sum weight_i \text{ của tiêu chí PASS}}
{\sum weight_i \text{ của mọi tiêu chí áp dụng}}
\]

- FAIL không được cộng điểm.
- UNKNOWN vẫn nằm trong mẫu số và không được tính như PASS; đồng thời hiển thị riêng số tiêu chí chưa có evidence.
- NOT_APPLICABLE chỉ được loại khỏi mẫu số khi quy tắc profile cho phép.
- EXEMPT chỉ được xử lý theo chính sách exception; phải hiển thị riêng để người xem không nhầm với PASS.

Ví dụ: 8 tiêu chí áp dụng có tổng trọng số 80; 6 tiêu chí PASS có tổng trọng số 60; 1 FAIL trọng số 10 và 1 UNKNOWN trọng số 10. Score là 75/100, nhưng kết quả phải hiển thị “1 FAIL, 1 UNKNOWN” và không được coi là hoàn toàn đạt chuẩn.

### 6.3. Hard gate độc lập với điểm

Một số tiêu chí không nên được bù bằng điểm cao ở nhóm khác:

- Critical vulnerability vượt ngưỡng policy.
- Không xác định được owner của production service.
- Không có evidence backup/restore đối với hệ thống được phân loại critical.
- Artifact production không có provenance/signature theo yêu cầu bắt buộc.
- Permission hoặc secret exposure vi phạm điều kiện bảo mật.

Kết quả có thể là:

- **Compliant:** đạt ngưỡng điểm và tất cả hard gate.
- **Needs attention:** điểm chưa đạt hoặc có vi phạm không nghiêm trọng.
- **Blocked:** có hard gate fail.
- **Incomplete:** có UNKNOWN ảnh hưởng tới quyết định.

Không dùng một con số tổng để che trạng thái Blocked hoặc Incomplete.

### 6.4. Kiểm tra freshness của evidence

Mỗi tiêu chí có chu kỳ hiệu lực riêng:

| Evidence | Freshness cần cân nhắc |
|---|---|
| Catalog owner | Kiểm tra khi entity thay đổi và theo chu kỳ đồng bộ |
| CI pipeline | Gắn với commit/branch hoặc release cụ thể |
| SAST/SCA | Gắn với commit/image digest và thời điểm scan |
| TechDocs | Gắn với source revision và publish timestamp |
| Observability | Có dữ liệu trong cửa sổ gần nhất |
| Backup/restore | Theo chu kỳ backup và restore drill |
| Provenance/SBOM | Gắn với artifact digest |

Evidence quá hạn trở thành UNKNOWN hoặc trạng thái stale theo policy. Không giữ PASS vô thời hạn chỉ vì một lần kiểm tra từng thành công.

## 7. Ví dụ đặc tả policy trung lập

Mẫu YAML sau là cấu trúc minh họa để mô tả policy, không phải schema cấu hình chính thức của Tech Insights hay một plugin cụ thể. Khi triển khai, chuyển các field sang API/schema của công cụ đã chọn.

~~~yaml
policy:
  id: production-service-v1
  title: Production Service Standard
  appliesTo:
    kind: Component
    type: service
    profile: production-service
  scoring:
    passWeight: weighted
    unknownCountsAsPass: false
  criteria:
    - id: owner-resolved
      title: Owner hợp lệ
      weight: 10
      severity: critical
      source: catalog
      fact: owner.resolved
      operator: equals
      expected: true
      freshness: 24h
      remediation: Bổ sung owner trỏ tới Group hợp lệ

    - id: pipeline-success
      title: Pipeline đạt
      weight: 10
      severity: high
      source: ci
      fact: latestRequiredPipeline.status
      operator: equals
      expected: success
      freshness: 24h
      remediation: Xử lý pipeline failure và chạy lại

    - id: no-critical-vulnerability
      title: Không có Critical finding chưa xử lý
      weight: 20
      severity: critical
      source: security
      fact: openCriticalCount
      operator: equals
      expected: 0
      freshness: 24h
      hardGate: true
      remediation: Khắc phục hoặc xử lý exception theo policy

    - id: techdocs-published
      title: TechDocs đã publish
      weight: 10
      severity: high
      source: techdocs
      fact: published
      operator: equals
      expected: true
      freshness: 7d
      remediation: Sửa build/publisher và publish tài liệu
~~~

`freshness` trong ví dụ là thời hạn minh họa. Cần dùng đơn vị, cú pháp và phép so sánh được policy engine thực tế hỗ trợ. Không nạp trực tiếp file này vào plugin nếu chưa chuyển đổi và validate schema.

## 8. Tích hợp scorecard vào Backstage

### 8.1. Với Tech Insights hoặc plugin có sẵn

Quy trình tổng quát:

1. Xác nhận plugin tương thích với phiên bản Backstage và package manager của repository.
2. Cài các package frontend/backend cần thiết theo tài liệu đúng release.
3. Đăng ký plugin/router/backend module theo cấu trúc app hiện tại.
4. Xác định fact retriever cho từng nguồn dữ liệu.
5. Đăng ký checks và profile áp dụng cho từng entity.
6. Cấu hình quyền truy cập, secret reference, timeout và retry.
7. Gắn UI vào entity page hoặc trang tổng quan.
8. Chạy test với entity fixture có kết quả PASS, FAIL và UNKNOWN.
9. Xác minh kết quả không rò rỉ thông tin giữa các user.
10. Triển khai staging trước khi đưa vào portal dùng chung.

Tên package, import path, backend registration và config key thay đổi theo phiên bản plugin. Dùng đúng tài liệu của release đã khóa trong repository; không giả định một đoạn cấu hình có thể dùng cho mọi Backstage version.

### 8.2. Với custom plugin/service

Chia thành các module:

- **Catalog resolver:** nhận entity ref, đọc metadata và profile.
- **Collectors/adapters:** lấy facts từ CI, scanner, TechDocs, observability và backup.
- **Normalizer:** chuyển response khác nhau thành fact có schema chung.
- **Evaluator:** áp dụng policy version, weight, freshness, hard gate và exception.
- **Evidence store:** lưu source, timestamp, version, result và link.
- **API layer:** cung cấp scorecard theo entity và portfolio.
- **Frontend:** hiển thị điểm, trạng thái, evidence và remediation.

Giữ evaluator độc lập với giao diện để có thể dùng cùng logic trong portal, CI/CD và báo cáo.

### 8.3. Với công cụ ngoài

Có thể chọn một trong ba cách đồng bộ:

**Pull:** Backstage backend gọi API công cụ ngoài theo lịch hoặc khi người dùng mở trang. Dễ triển khai nhưng cần quản lý rate limit, timeout, cache và credential.

**Push:** CI/CD hoặc công cụ nguồn gửi kết quả đã ký/được xác thực về scorecard service sau mỗi lần build/scan. Kết quả gần release và dễ gắn commit/digest, nhưng cần xác thực webhook, chống replay và xử lý event trùng.

**Scheduled aggregation:** một job định kỳ thu thập nhiều nguồn, chuẩn hóa fact rồi cập nhật scorecard. Cách này phù hợp portfolio lớn và tránh gọi mọi API khi người dùng tải trang, nhưng cần hiển thị độ trễ dữ liệu.

Có thể kết hợp: push cho CI/security evidence, pull cho Catalog metadata và scheduled aggregation cho observability/backup.

### 8.4. Không gọi công cụ ngoài trực tiếp từ browser

Credential của SCM, scanner hoặc cloud API phải được giữ ở backend/secret manager. Frontend chỉ gọi API portal đã kiểm soát quyền. Backend nên:

- Dùng service identity quyền read-only khi có thể.
- Giới hạn endpoint, project và repository scope.
- Không log secret hoặc payload nhạy cảm.
- Áp dụng timeout, retry/backoff và rate limit.
- Chuẩn hóa lỗi nguồn thành UNKNOWN/collection error.
- Cache theo entity và freshness; không dùng chung cache nếu kết quả phụ thuộc quyền.
- Theo dõi request ID và nguồn bằng chứng.

## 9. Hiển thị scorecard và hành động khắc phục

### 9.1. Entity page

Một scorecard hữu ích nên cho biết:

- Profile và policy version đang áp dụng.
- Điểm tổng và thời điểm đánh giá.
- Số tiêu chí PASS, FAIL, UNKNOWN, EXEMPT.
- Hard gate đang chặn.
- Evidence source, thời điểm và release/commit liên quan.
- Owner chịu trách nhiệm.
- Hướng dẫn khắc phục và link tới hệ thống nguồn.

Không chỉ hiển thị màu xanh/đỏ. Người dùng phải biết vì sao tiêu chí fail và bằng chứng nào cần cập nhật.

### 9.2. Portfolio dashboard

Tổng hợp theo Group/System/profile giúp platform team phát hiện xu hướng:

- Tỷ lệ Component đạt chuẩn theo nhóm.
- Tiêu chí thường xuyên fail nhất.
- Số evidence stale hoặc UNKNOWN.
- Hard gate đang mở.
- Thời gian trung bình để khắc phục.
- Tiến độ theo policy version.
- Số exception sắp hết hạn.

Khi so sánh nhóm, phải dùng cùng profile và policy version hoặc ghi rõ khác biệt. Không xếp hạng các đội bằng một con số nếu phạm vi service, criticality và applicability khác nhau.

### 9.3. Remediation workflow

Mỗi FAIL nên tạo hành động có thể thực hiện:

1. Nêu tiêu chí và tác động.
2. Chỉ ra evidence và thời điểm.
3. Gán owner dựa trên Catalog hoặc workflow của tổ chức.
4. Đưa link hướng dẫn, template hoặc runbook.
5. Đặt thời hạn theo severity.
6. Cập nhật kết quả sau khi nguồn thay đổi.
7. Đóng remediation khi evidence mới đạt, không chỉ khi người dùng bấm “resolved”.

Scorecard không nên trở thành bảng xếp hạng để phạt đội thiếu dữ liệu. Mục tiêu là giúp họ nhìn thấy tiêu chuẩn, tìm đúng nguồn và cải thiện theo mức rủi ro.

## 10. Quản trị danh tính, quyền truy cập và bảo mật

Scorecard có thể chứa thông tin nhạy cảm như lỗ hổng, repository nội bộ, trạng thái backup, điểm yếu vận hành và hệ thống critical. Cần thiết kế quyền từ đầu.

### 10.1. Phân quyền theo vai trò và tài nguyên

Ví dụ:

| Đối tượng | Quyền phù hợp |
|---|---|
| Developer | Xem scorecard của Component được phép truy cập và remediation liên quan |
| Component owner | Xem evidence chi tiết, cập nhật remediation hoặc đề nghị exception |
| Platform team | Quản lý policy/profile và xem portfolio trong phạm vi trách nhiệm |
| Security team | Xem security findings/evidence theo phạm vi được cấp |
| Approver | Phê duyệt exception theo policy |
| Portal admin | Quản trị plugin/cấu hình; không mặc định có quyền thay mọi policy decision |

Tên role là ví dụ. Ánh xạ tới identity resolver, User/Group entity và permission policy thực tế.

### 10.2. Thực thi quyền ở backend

- Xác thực user và resolve identity nhất quán.
- Kiểm tra quyền đọc entity trước khi trả scorecard/evidence.
- Kiểm tra quyền riêng cho trường nhạy cảm hoặc finding chi tiết.
- Không dựa vào việc ẩn card/field trên frontend.
- Kiểm tra cả API trực tiếp, export, portfolio dashboard và cache.
- Không để user đoán entity ref để đọc scorecard của Component khác.
- Ghi audit cho thay đổi policy, exception và thao tác quản trị.

### 10.3. Quản lý secret và integration

- Lưu token trong secret manager hoặc cơ chế secret của môi trường.
- Dùng scope read-only và tách credential theo nguồn.
- Luân chuyển token và theo dõi expiry.
- Không đưa token vào Catalog annotation, template parameter, log hoặc TechDocs.
- Xác minh TLS, endpoint allowlist và network policy.
- Có phương án thu hồi credential khi integration bị nghi ngờ lộ.

### 10.4. Chống giả mạo evidence

Với push integration/webhook:

- Xác thực chữ ký hoặc danh tính gửi.
- Kiểm tra timestamp và chống replay.
- Gắn evidence với repository/project, commit và artifact digest.
- Chấp nhận event idempotently để tránh nhân đôi.
- Không tin score do frontend gửi lên.
- Lưu raw reference hoặc checksum theo yêu cầu audit.
- Phân biệt kết quả scanner nguồn với kết quả đã được policy engine diễn giải.

## 11. Exception, waiver và thay đổi tiêu chuẩn

Không phải mọi tiêu chí đều áp dụng cho mọi service. Nhưng bỏ qua tiêu chí không được thực hiện bằng cách xóa check hoặc chỉnh điểm tùy tiện.

### 11.1. Khi nào cần exception?

Ví dụ:

- Service cũ chưa thể chuyển sang pipeline chuẩn ngay.
- Hệ thống vendor không hỗ trợ một loại telemetry.
- Một tiêu chí không áp dụng cho library hoặc batch job.
- Finding có kế hoạch khắc phục theo thời hạn đã được security phê duyệt.
- Dependency bên ngoài chưa cung cấp evidence.

### 11.2. Trường thông tin bắt buộc

Một exception nên có:

- Entity/profile và criterion ID.
- Lý do nghiệp vụ/kỹ thuật.
- Phạm vi và rủi ro được chấp nhận.
- Biện pháp bù trừ.
- Người đề xuất và approver có thẩm quyền.
- Ngày bắt đầu, ngày hết hạn.
- Ticket/remediation owner.
- Lịch review và điều kiện thu hồi.

Exception hết hạn phải quay lại FAIL/UNKNOWN theo policy, không tự động được gia hạn. Critical gate chỉ được waiver nếu chính sách bảo mật cho phép và đúng thẩm quyền.

### 11.3. Version hóa policy

Khi thay đổi trọng số, ngưỡng hoặc nguồn fact:

1. Tăng policy version.
2. Ghi lý do và ngày hiệu lực.
3. Chạy thử trên tập Component đại diện.
4. So sánh kết quả trước/sau.
5. Đánh giá tác động đến hard gate và exception.
6. Thông báo owner và approver.
7. Giữ lịch sử kết quả theo policy version.

Không so sánh scorecard qua hai policy version như thể công thức không đổi. Dashboard phải cho biết phiên bản tiêu chuẩn đang áp dụng.

## 12. Vận hành, quan sát và xử lý lỗi scorecard

### 12.1. Theo dõi pipeline đánh giá

Các tín hiệu nên có:

| Metric/log | Điều cần biết |
|---|---|
| Collector success/failure | Nguồn nào đang không thu thập được |
| Collection duration | Job có vượt thời gian dự kiến |
| Fact freshness lag | Bằng chứng chậm bao lâu so với source |
| UNKNOWN count | Tiêu chí nào thiếu dữ liệu |
| Evaluation duration | Policy engine có chậm |
| API latency/error | Trải nghiệm trên portal |
| External API rate limit | Có vượt giới hạn nhà cung cấp |
| Evidence write failure | Kết quả có được lưu đầy đủ |
| Policy version distribution | Component đang theo profile/version nào |
| Exception expiry | Waiver nào sắp hết hạn |

Tách lỗi collector khỏi lỗi tiêu chí. Scanner không phản hồi là UNKNOWN; scanner phản hồi thành công với finding vượt ngưỡng là FAIL.

### 12.2. Runbook khi scorecard không cập nhật

1. Kiểm tra policy version và thời điểm đánh giá gần nhất.
2. Kiểm tra entity ref/profile và Catalog metadata.
3. Kiểm tra collector schedule, log, credential và rate limit.
4. Xác minh nguồn bên ngoài có kết quả mới không.
5. Kiểm tra fact normalization và source version.
6. Kiểm tra evaluator/check error và evidence persistence.
7. Kiểm tra cache/refresh ở frontend/API.
8. Chạy lại một Component fixture trước khi chạy lại toàn bộ portfolio.
9. Xác minh trạng thái PASS/FAIL/UNKNOWN và hard gate.
10. Ghi nguyên nhân và thời gian khôi phục.

Không sửa score thủ công để che lỗi dữ liệu. Nếu cần override khẩn cấp, dùng exception có audit và thời hạn.

### 12.3. Runbook khi điểm bất thường

Nếu nhiều Component cùng giảm điểm sau một release:

- Kiểm tra policy version có thay đổi không.
- Kiểm tra mapping/normalizer của collector.
- Kiểm tra source API thay đổi schema hoặc quyền.
- So sánh raw fact với normalized fact.
- Chọn một Component đại diện để tái hiện.
- Tạm dừng promotion policy mới nếu hard gate có thể bị đánh giá sai.
- Sửa adapter/policy và tính lại trong phạm vi đã kiểm soát.
- Lưu kết quả trước/sau để giải thích biến động.

## 13. Quy trình triển khai scorecard từ thử nghiệm tới vận hành

### Giai đoạn A — Khám phá

1. Chọn một nhóm Component đại diện.
2. Phỏng vấn owner, platform, security và operations.
3. Thu thập tiêu chuẩn hiện hành và nguồn evidence.
4. Phân loại tiêu chí thành hard gate, weighted check và informational.
5. Xác định profile/applicability.

### Giai đoạn B — Thiết kế

1. Viết criterion với điều kiện, nguồn, freshness, severity và remediation.
2. Chọn plugin/công cụ và integration pattern.
3. Thiết kế fact schema, entity mapping và policy version.
4. Xác định quyền truy cập và secret handling.
5. Chọn ngưỡng điểm và quy tắc UNKNOWN/EXEMPT.

### Giai đoạn C — Prototype

1. Tích hợp một nguồn Catalog và một nguồn CI/security.
2. Tạo fixture PASS, FAIL, UNKNOWN và NOT_APPLICABLE.
3. Hiển thị scorecard trên một entity page.
4. Kiểm tra evidence link và remediation.
5. Test permission bằng nhiều user/Group.
6. Đo thời gian thu thập và truy vấn.

### Giai đoạn D — Pilot

1. Mở rộng sang một System hoặc một nhóm service.
2. Chạy scorecard ở chế độ quan sát trước khi dùng làm release gate.
3. Thu phản hồi từ owner.
4. Điều chỉnh tiêu chí gây false positive hoặc thiếu evidence.
5. Kiểm tra exception workflow và policy version.
6. Báo cáo độ bao phủ, freshness và thời gian khắc phục.

### Giai đoạn E — Vận hành

1. Công bố tiêu chuẩn và người chịu trách nhiệm.
2. Lên lịch thu thập phù hợp với từng nguồn.
3. Bật hard gate theo lộ trình và mức rủi ro.
4. Theo dõi freshness, collector failure và exception expiry.
5. Review policy định kỳ.
6. Gỡ bỏ tiêu chí không còn giá trị và thay thế bằng kiểm tra có evidence tốt hơn.

## 14. Bài thực hành: xây dựng scorecard cho một production service

**Bối cảnh:** nhóm Platform muốn đánh giá các service production trong System `commerce`. Portal đã có Software Catalog, TechDocs và một plugin hiển thị pipeline. Tổ chức đang dùng một công cụ scan bảo mật và một nền tảng observability.

### Nhiệm vụ

1. Chọn 3 Component fixture: một service đạt chuẩn, một service thiếu tài liệu và một service có finding bảo mật.
2. Xác định owner, System, lifecycle và scorecard profile cho từng entity.
3. Viết tối thiểu 8 tiêu chí thuộc Catalog, CI, security, TechDocs và operations.
4. Đánh dấu tiêu chí nào là hard gate, tiêu chí nào tính điểm.
5. Ghi nguồn sự thật, fact ID, freshness và remediation cho từng tiêu chí.
6. Chọn Tech Insights, custom plugin hoặc công cụ ngoài; giải thích lựa chọn bằng ma trận ở mục 4.
7. Thiết kế fact schema có entity ref, source, collectedAt, sourceVersion và evidenceRef.
8. Tính điểm cho fixture có PASS/FAIL/UNKNOWN; chứng minh UNKNOWN không được coi là PASS.
9. Hiển thị scorecard trên entity page và dashboard theo Group/System.
10. Test quyền với developer, owner, platform và security user.
11. Mô phỏng scanner timeout và xác nhận kết quả chuyển thành UNKNOWN.
12. Mô phỏng hard gate fail và xác nhận trạng thái Blocked dù điểm tổng cao.
13. Tạo một exception có approver, lý do, thời hạn và remediation ticket.
14. Thu hồi quyền của một user test và xác minh API/cache không còn trả evidence.
15. Viết release record cho policy version đầu tiên.

### Mẫu kết quả

| Trường | Giá trị |
|---|---|
| Entity ref | |
| Profile | |
| Policy version | |
| Evaluation time | |
| Overall score | |
| PASS / FAIL / UNKNOWN | |
| Hard gate status | |
| Evidence freshness | |
| Exception ID/expiry | |
| Owner/remediation | |
| Permission test | PASS / FAIL |
| Decision | Compliant / Needs attention / Blocked / Incomplete |

### Câu hỏi tự đánh giá

1. Vì sao score 90/100 vẫn có thể bị Blocked?  
   *Vì một hard gate quan trọng có thể fail; điểm trung bình không được bù cho vi phạm critical.*

2. Scanner timeout nên được tính là FAIL hay UNKNOWN?  
   *UNKNOWN hoặc collection error; chưa có bằng chứng để kết luận service vi phạm.*

3. Vì sao mỗi fact cần sourceVersion và collectedAt?  
   *Để biết evidence thuộc commit/release nào và có còn mới khi đánh giá hay không.*

4. Vì sao không nên gọi scanner API trực tiếp từ browser?  
   *Credential có thể bị lộ, khó áp dụng quyền thống nhất và khó kiểm soát rate limit.*

5. Khi nào dùng plugin có sẵn, custom plugin hoặc công cụ ngoài?  
   *Dựa trên khả năng tương thích, nguồn fact, workflow, quyền, audit và chi phí bảo trì.*

6. Exception cần có thời hạn vì sao?  
   *Để waiver không trở thành trạng thái miễn trừ vĩnh viễn và buộc có người chịu trách nhiệm khắc phục.*

## 15. Checklist nghiệm thu scorecard

**Tiêu chuẩn**

- [ ] Đã xác định entity kind/type/profile áp dụng.
- [ ] Mỗi tiêu chí có điều kiện, nguồn, evidence, freshness, severity và remediation.
- [ ] Hard gate được tách khỏi điểm tổng.
- [ ] PASS, FAIL, UNKNOWN, NOT_APPLICABLE và EXEMPT được phân biệt.
- [ ] Policy có version và lịch sử thay đổi.

**Tích hợp**

- [ ] Plugin/công cụ tương thích với release Backstage.
- [ ] Fact liên kết bằng entity ref ổn định.
- [ ] Adapter xử lý timeout, retry, rate limit và lỗi schema.
- [ ] Evidence có timestamp và source version.
- [ ] Secret chỉ được dùng ở backend và có scope tối thiểu.
- [ ] Không gọi dịch vụ ngoài trực tiếp từ browser bằng credential bí mật.

**Quyền và bảo mật**

- [ ] Backend kiểm tra quyền đọc scorecard và evidence.
- [ ] User chỉ xem tài nguyên trong phạm vi được phép.
- [ ] Cache không làm lộ dữ liệu giữa các user.
- [ ] Webhook/push evidence được xác thực và chống replay.
- [ ] Exception có approver, lý do, thời hạn và audit.
- [ ] Export/dashboard tuân theo cùng quy tắc phân quyền.

**Vận hành**

- [ ] Có dashboard collector, freshness, UNKNOWN và evaluation errors.
- [ ] Có runbook khi scorecard không cập nhật hoặc điểm bất thường.
- [ ] Có remediation workflow và owner.
- [ ] Pilot được đánh giá trước khi bật hard gate.
- [ ] Policy được review và công bố cho các đội liên quan.

**Kết quả mong đợi:** mỗi Component có scorecard giải thích được, dựa trên bằng chứng mới và có nguồn rõ ràng. Người phát triển biết cần cải thiện điều gì; owner biết ai chịu trách nhiệm; platform/security biết tiêu chuẩn đang được áp dụng ra sao. Scorecard tạo ra quyết định nhất quán khi được kết hợp với policy gate, quyền truy cập backend và quy trình exception có thời hạn.
