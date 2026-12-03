# Tránh control khó vận hành: Economy of Mechanism trong Secure Design

## 1. Control bảo mật tốt phải vừa hiệu quả vừa vận hành được

Trong chương **Economy of mechanism**, một nguyên tắc thiết kế an toàn quan trọng là **giữ cơ chế bảo vệ đơn giản, nhỏ gọn và dễ hiểu nhất có thể, nhưng vẫn đủ để đáp ứng yêu cầu bảo mật**. Một cơ chế càng nhiều trạng thái, đường ngoại lệ, nguồn cấu hình hoặc bước thủ công, càng khó để người thiết kế, người kiểm thử và người trực vận hành biết chắc **nó đang bảo vệ điều gì**.

**Security control** là biện pháp được sử dụng để ngăn, phát hiện, hạn chế hoặc xử lý rủi ro. Control có thể là mã phân quyền, chính sách IAM, cấu hình mạng, giám sát, quy trình phê duyệt hoặc thủ tục khôi phục. **Tránh control khó vận hành** không có nghĩa là xóa những lớp bảo vệ cần thiết; điều cần tránh là **độ phức tạp không tạo ra giá trị bảo vệ tương xứng**.

Giả sử một hệ thống chỉ cho phép xuất báo cáo của tenant mà người dùng có quyền. Nhóm có thể:

- Tạo 12 cờ cấu hình và các trường hợp ngoại lệ theo môi trường, sau đó để từng service tự diễn giải; hoặc
- Xác định một chính sách quyền rõ ràng, áp dụng tại các điểm thực thi quan trọng, ràng buộc quyền dữ liệu và có phép thử tái lập.

Phương án thứ hai thường **dễ giải thích, dễ kiểm chứng và dễ sửa sai hơn**, miễn là vẫn xử lý đúng ranh giới tin cậy, lỗi dịch vụ quyền và các đường đọc dữ liệu phụ.

Trong module **Secure Design Principles**, kinh tế về cơ chế gắn với **least privilege**, **secure by default**, **defense in depth** và **fail securely**. Một control khó quản trị có thể dẫn tới cấp quyền quá rộng để “cho chạy”, vô hiệu hóa kiểm tra khi gặp lỗi, mở endpoint debug hoặc bỏ qua quy trình phê duyệt. Vì vậy, tính **vận hành được** là một yếu tố của quyết định kiến trúc an toàn trước khi triển khai.

**Sau bài này, người học có thể:**

1. Nhận biết các nguồn phức tạp khiến control không được cấu hình hoặc thực thi nhất quán.
2. So sánh phương án bảo mật theo hiệu lực, sự đơn giản, khả năng sửa đổi, giám sát và xử lý lỗi.
3. Thiết kế lại control khó vận hành mà không đánh mất yêu cầu bảo vệ.
4. Viết phép thử và bằng chứng chứng minh thiết kế **an toàn khi hoạt động bình thường lẫn khi vận hành gặp sự cố**.

## 2. Đơn giản không đồng nghĩa với sơ sài

Một ứng dụng không kiểm tra quyền có thể có mã rất ngắn nhưng **không an toàn**. Ngược lại, hệ thống có nhiều kiểm soát độc lập nhưng có trách nhiệm rõ ràng vẫn có thể dễ vận hành.

| Khái niệm | Đặc điểm | Ví dụ |
|---|---|---|
| **Cơ chế đơn giản nhưng đủ** | Quy tắc rõ, ít ngoại lệ, có một cách giải thích nhất quán, dễ thử | Mọi thao tác tải báo cáo kiểm tra quyền trên object; tài khoản worker chỉ đủ đọc/ghi phạm vi cần thiết |
| **Đơn giản hóa sai** | Bỏ yêu cầu hoặc gộp những trường hợp không được gộp | Chỉ cần đăng nhập là xem được mọi báo cáo; tin tenant ID do client gửi |
| **Phức tạp có lý do** | Có thêm lớp/luồng vì đe dọa cụ thể và có test xác nhận | Tách kho lưu trữ và quyền xóa backup khỏi danh tính ứng dụng production |
| **Phức tạp không cần thiết** | Nhiều điều kiện, lớp trùng công dụng hoặc trạng thái khó dự đoán mà không giảm rủi ro tương xứng | Nhiều tệp policy phủ định/ghi đè lẫn nhau, chỉ vài người hiểu thứ tự ưu tiên |

Một cơ chế nên **đủ rõ để người khác xác định kết quả từ chối hay cho phép cho một tình huống cụ thể**, và đủ gọn để nhóm có thể thử tất cả nhánh quan trọng. Không đánh giá mức đơn giản bằng số dòng mã hoặc số công cụ riêng lẻ.

### 2.1. Phân biệt độ phức tạp nghiệp vụ và độ phức tạp do thiết kế

Có những yêu cầu vốn phức tạp: chia sẻ tài liệu xuyên tổ chức, phê duyệt nhiều cấp, quyền truy cập theo thời hạn hoặc tách dữ liệu theo địa lý. Chúng không thể được “giải quyết” an toàn bằng cách bỏ bớt điều kiện.

Tuy nhiên, **độ phức tạp do thiết kế tạo thêm** thường có thể giảm:

- Nhiều cách diễn đạt cùng một quyền, khiến policy tại API và worker khác nhau.
- Cấu hình chồng lớp với thứ tự ưu tiên không được định nghĩa.
- Quy trình yêu cầu vận hành viên sửa trực tiếp production thay vì triển khai có kiểm soát.
- Cơ chế tự viết cho việc đã có thành phần chuẩn, được bảo trì tốt.
- Hàng loạt ngoại lệ tạm thời không có thời hạn, chủ sở hữu hoặc test.
- Mỗi service tự diễn giải policy hoặc xử lý lỗi theo một cách.

Mục tiêu là **giảm phức tạp do thiết kế**, trong khi vẫn mô hình hóa đầy đủ **phức tạp thực sự của nghiệp vụ và rủi ro**.

## 3. Dấu hiệu một control đang quá khó vận hành

Đánh giá từ góc nhìn người tạo policy, lập trình viên, reviewer, người kiểm thử, người trực sự cố và người dùng hợp lệ.

| Dấu hiệu | Cơ chế dễ xảy ra lỗi | Hệ quả bảo mật |
|---|---|---|
| Phải sửa nhiều tệp/hệ thống cho một quyền | Cập nhật thiếu một nơi hoặc sai thứ tự triển khai | Quyền lệch giữa API, job và dữ liệu |
| Không biết policy nào có hiệu lực | Override theo môi trường, rule ưu tiên không rõ | Tưởng đã khóa nhưng vẫn có đường ALLOW |
| Ngoại lệ nhiều và không hết hạn | “Tạm cấp” trở thành trạng thái lâu dài | Đặc quyền vượt nhu cầu; tăng bề mặt tấn công |
| Báo động dồn dập, nhiều false positive | Người trực bỏ qua hoặc tắt cảnh báo | Mất khả năng phát hiện sự kiện quan trọng |
| Chỉ một chuyên gia có thể sửa control | Khó review, khó điều tra, phụ thuộc con người | Lỗi tồn tại lâu, ứng phó chậm |
| Luồng thất bại không được đặc tả | Timeout được xử lý khác nhau | Fail-open ở thao tác nhạy cảm |
| Phải tạo tài khoản dùng chung để vận hành | Quy trình cấp quyền quá phiền phức | Không quy trách nhiệm; quyền khó thu hồi |
| Không thể tái lập cấu hình tại môi trường thử | Thay đổi trực tiếp trên production | Không có test đáng tin, khó rollback |
| Quá nhiều tham số người dùng phải hiểu | Dùng giá trị mặc định nguy hiểm hoặc bỏ qua | Cấu hình sai do con người |
| Không có bằng chứng control đang hoạt động | Chỉ có tài liệu và dashboard trạng thái xanh | Kết luận an toàn không được xác minh |

**Một control phức tạp không tự động vô dụng**, nhưng các dấu hiệu trên là lý do phải rà soát tính hiệu lực và chi phí vận hành. Đặc biệt, hiện tượng “thường xuyên phải tắt control để xử lý sự cố” cho thấy khoảng cách giữa thiết kế và cách hệ thống thực sự được sử dụng.

## 4. Vì sao phức tạp làm giảm bảo mật?

Độ phức tạp tạo thêm **trạng thái** và **đường đi** mà nhóm phải hiểu. Mỗi cấu hình, ngoại lệ, phiên bản và phụ thuộc có thể làm thay đổi kết quả quyết định.

~~~mermaid
flowchart TD
    A["Nhiều policy, override và ngoại lệ"] --> B["Khó dự đoán cấu hình có hiệu lực"]
    B --> C["Sai phạm vi quyền hoặc bỏ sót control"]
    A --> D["Tăng thao tác thủ công, thời gian xử lý"]
    D --> E["Dùng đường tắt hoặc quyền quá rộng"]
    A --> F["Khó kiểm thử mọi trạng thái lỗi"]
    F --> G["Lỗi phụ thuộc dẫn tới hành vi không rõ"]
    C --> H["Gia tăng rủi ro bảo mật"]
    E --> H
    G --> H
~~~

Ví dụ về **đường tắt**: một hệ thống bắt buộc phê duyệt 6 bước để cấp quyền chỉ đọc trong 10 phút, nhưng không có cơ chế tự động và không có người duyệt dự phòng. Trong sự cố, người vận hành có thể chia sẻ tài khoản admin để kịp khôi phục. Khi đó control gây ra động cơ vượt qua chính sách, làm giảm giá trị bảo vệ.

Hướng giải quyết không phải cho phép mọi người có quyền admin. Có thể thiết kế **quyền tạm thời, đúng scope, có xác minh và phê duyệt tỷ lệ với rủi ro**, cùng cơ chế khẩn cấp được giới hạn và kiểm toán.

Một nguyên tắc hữu ích: **điều an toàn cũng nên là điều dễ làm đúng nhất trong công việc thường ngày**.

## 5. Những tiêu chí để chọn control dễ vận hành

Khi đứng trước hai hoặc nhiều phương án, nên xem xét đồng thời các tiêu chí:

| Tiêu chí | Câu hỏi review | Ví dụ bằng chứng |
|---|---|---|
| **Đúng rủi ro** | Control chặn hoặc phát hiện đúng đường tấn công nào? | Threat model, testcase âm tính |
| **Ít trạng thái khó hiểu** | Quy tắc có rõ khi thiếu, sai, trùng hoặc xung đột không? | Ma trận quyết định, kết quả kiểm thử config |
| **Dễ thực thi nhất quán** | Có bao nhiêu điểm cần cập nhật khi policy đổi? | Sơ đồ điểm thực thi và cơ chế phát hành policy |
| **Phạm vi quyền rõ** | Subject/action/resource/context được giới hạn ra sao? | Permission matrix, kiểm tra IAM hiệu lực |
| **Lỗi theo hướng an toàn** | Khi policy engine, secret store hoặc nguồn cấu hình lỗi thì sao? | Fault injection, test không có side effect |
| **Có thể kiểm chứng** | Người khác có tái lập được kết quả ALLOW/DENY? | Unit/integration/e2e tests và môi trường |
| **Dễ quan sát** | Ai biết control lỗi, sai lệch hoặc không còn hiệu lực? | Log/audit phù hợp, health signal, alert có owner |
| **Dễ thay đổi và khôi phục** | Có thể sửa policy, triển khai và rollback mà không mở quyền? | Policy-as-code, review, rollout, rollback test |
| **Quy trình phù hợp vận hành** | Có cần thao tác thủ công lặp lại, tài khoản chung hoặc bypass thường xuyên? | Runbook, số ngoại lệ, phản hồi on-call |
| **Phụ thuộc được quản lý** | Ai bảo trì control; cập nhật và lỗi chung có được xét? | Sơ đồ phụ thuộc, owner, kế hoạch xử lý sự cố |

Không cần đặt một “điểm đơn giản” tuyệt đối rồi chọn phương án cao nhất. **Bảo vệ đúng yêu cầu là điều kiện bắt buộc**; sau đó mới tối ưu độ đơn giản, chi phí và tính vận hành.

## 6. Tình huống xuyên suốt: phân quyền xuất báo cáo nhiều tenant

Một ứng dụng SaaS có chức năng xuất báo cáo tài chính. Người dùng gọi API tạo job; worker đọc dữ liệu từ database, tạo tệp trong object storage và gửi đường tải. Quyền phụ thuộc tenant, role, mức nhạy cảm và thời hạn chia sẻ.

### 6.1. Vấn đề của thiết kế hiện tại

Hệ thống ban đầu có:

- Một danh sách role nằm trong gateway, một danh sách khác trong ứng dụng.
- Worker kiểm tra cờ `is_internal=true` trong payload job để bỏ qua phân quyền.
- IAM được cấp quyền đọc toàn bộ dữ liệu và ghi vào mọi prefix vì nhiều tenant dùng chung worker.
- Mỗi môi trường có một bộ biến `AUTH_MODE`, `USE_LEGACY_PERMISSIONS`, `SKIP_CHECKS_ON_ERROR` với giá trị khác nhau.
- Một bảng ngoại lệ cấp quyền do nhóm vận hành chỉnh trực tiếp, không có thời hạn bắt buộc.
- Khi policy service timeout, API có nơi từ chối nhưng đường export cũ lại chấp nhận job.

Hệ thống có nhiều lớp “bảo mật”, nhưng một người review khó giải thích **ai thực sự có quyền xuất báo cáo nào** và chuyện gì xảy ra khi cấu hình sai. Đường export cũ cũng phá vỡ ranh giới tin cậy: dữ liệu từ client/queue được coi là quyền nội bộ.

### 6.2. Thiết kế lại: ít cơ chế hơn, trách nhiệm rõ hơn

Đặt ra những yêu cầu tối thiểu:

| Requirement | Hành vi bắt buộc |
|---|---|
| EM-01 | Chỉ người có quyền hiện hành trên báo cáo mới tạo được yêu cầu xuất |
| EM-02 | Job không được tự cấp quyền cho worker qua cờ hoặc tenant ID do client cung cấp |
| EM-03 | Quyền DB/storage của worker được giới hạn; không thể dùng quyền service như đặc quyền vô hạn |
| EM-04 | Thiếu policy hoặc gặp lỗi không tạo job hoặc trả dữ liệu ngoài quyền |
| EM-05 | Thay đổi/thu hồi quyền phải có thời hạn hiệu lực và quy tắc với job đang chờ |
| EM-06 | Cấu hình hiệu lực, quyết định quyền và kết quả thực thi có bằng chứng kiểm chứng |
| EM-07 | Cơ chế cấp ngoại lệ có chủ sở hữu, scope, lý do và thời hạn; không cần sửa dữ liệu production bằng tay |

Một phương án rõ trách nhiệm:

1. **API là điểm thực thi cho yêu cầu của người dùng**: xác thực người gọi, lấy thông tin sở hữu từ nguồn đáng tin, kiểm tra quyền `report:export` trên resource.
2. **Policy được định nghĩa và phát hành có kiểm soát**: quy tắc diễn đạt nhất quán, có phiên bản, testcase và người chịu trách nhiệm. Có thể dùng thư viện/chính sách chung hoặc một dịch vụ quyết định quyền phù hợp quy mô.
3. **Queue mang tham chiếu tác vụ được kiểm soát**, không mang cờ `skip_auth` cho phép client quyết định quyền. Worker kiểm tra nguồn và dữ liệu job, cùng chiến lược kiểm tra lại quyền tại thời điểm thực thi.
4. **DB và storage hạn chế phạm vi truy cập thực tế**, có thể bằng workload identity, chính sách dữ liệu và các cơ chế cô lập bổ sung phù hợp.
5. **Audit và cảnh báo có mục tiêu** cho các lỗi quyền, thay đổi policy, thao tác bất thường; quy trình xử lý được tập dượt.

~~~mermaid
flowchart LR
    U["Client ít tin cậy"] --> API["API: authenticate + authorize"]
    API --> PDP["Policy: quy tắc rõ, có version"]
    API --> J["Job store / Queue"]
    J --> W["Worker: kiểm tra job và điều kiện quyền"]
    W --> D[("DB: scope và quyền giới hạn")]
    W --> O[("Storage: private, quyền hạn chế")]
    API --> AU["Audit / Telemetry"]
    W --> AU
    PDP --> AU
~~~

**Sơ đồ không có nghĩa phải luôn dùng một policy service tập trung.** Tập trung logic có thể giảm khác biệt giữa các service nhưng cũng tạo phụ thuộc chung và độ trễ. Có thể dùng thư viện policy chung hoặc engine gần điểm thực thi nếu đáp ứng yêu cầu đồng bộ, triển khai, quan sát và xử lý lỗi. **Không biến một cơ chế dễ hiểu thành một điểm lỗi duy nhất không được quản lý.**

### 6.3. So sánh trước và sau

| Vấn đề | Trước cải tiến | Sau cải tiến và điều kiện cần kiểm tra |
|---|---|---|
| Nơi quyết định quyền | Nhiều cờ/role không thống nhất | Quy tắc rõ theo subject–action–resource–context |
| Đường bypass | `is_internal=true` trong job | Job có nguồn tin cậy, kiểm tra quyền theo điểm và thời gian phù hợp |
| Quyền worker | Đọc/ghi toàn cục | Quyền cần thiết; kiểm tra khả năng truy cập vượt scope |
| Lỗi policy | Mỗi service xử lý khác nhau | Quy ước default deny cho thao tác nhạy cảm và test lỗi |
| Ngoại lệ | Sửa tay, không hết hạn | Cấp có kiểm soát, scope, TTL, audit và test thu hồi |
| Phát hành | Thay production không có test | Policy-as-code, kiểm tra trước triển khai và so khớp runtime |
| Điều tra sự cố | Khó tìm bản policy có hiệu lực | Log quyết định có context không nhạy cảm và version |

Đây là **mô hình thiết kế để học tập**, chưa phải bằng chứng một hệ thống cụ thể đã an toàn. Tất cả điều kiện ở cột sau cần được kiểm chứng bằng test, cấu hình và quy trình triển khai thực tế.

## 7. Tạo policy tối giản mà vẫn đầy đủ điều kiện quyền

Một chính sách dễ hiểu nên trả lời: **ai, được làm gì, trên tài nguyên nào, trong điều kiện nào**. Tránh các cờ chung `allow_export=true` hoặc `is_trusted=true` mà thiếu scope.

Ví dụ chính sách ở mức thiết kế:

~~~text
ALLOW report:export nếu tất cả đúng:
  - principal đã được xác thực;
  - principal có membership còn hiệu lực trong report.tenant_id;
  - membership cho phép thao tác report:export;
  - report thuộc tập tài nguyên mà principal được phép truy cập;
  - nếu report nhạy cảm, principal có quyền bổ sung tương ứng;
  - yêu cầu và tài nguyên đang ở trạng thái cho phép export.

Tất cả trường hợp còn lại: DENY.
Nếu không xác minh được thuộc tính hoặc quyết định quyền: DENY.
~~~

Một bộ quy tắc hợp lý có thể gồm nhiều điều kiện, nhưng từng điều kiện phải có **nguồn dữ liệu đáng tin** và **test minh họa**. Điều này thường tốt hơn một chuỗi ngoại lệ khó giải thích như “user A hoặc role B hoặc flag C hoặc tenant D hoặc mode legacy cho phép” mà không biết ưu tiên.

### 7.1. Mã giả minh họa cho việc không bỏ qua quyền khi lỗi

~~~python
def request_report_export(request, report_id):
    principal = authenticate(request)
    if principal is None:
        return response(401)

    # Không dùng tenant_id hoặc bypass_flag do client gửi để cấp quyền.
    report = reports.find_metadata(report_id)
    if report is None:
        return response(404)

    try:
        allowed = policy.can(principal, "report:export", report)
    except PolicyUnavailable:
        audit.policy_unavailable(principal.id, "report:export")
        return response(503)  # Không tạo job khi thiếu quyết định.

    if not allowed:
        audit.denied(principal.id, "report:export", report_id)
        return response(404)  # Không tiết lộ sự tồn tại theo chính sách.

    # Ghi job với ngữ cảnh được xác minh; không nhận cờ skip_auth.
    job_id = jobs.create_authorized_job(
        requester_id=principal.id,
        report_id=report.id,
        tenant_id=report.tenant_id,
    )
    return response(202, {"job_id": job_id})
~~~

**Giới hạn của mã giả:** Hàm đọc metadata phải hạn chế lộ thông tin và cần kiểm soát truy cập phù hợp với mô hình dữ liệu. Worker vẫn phải kiểm tra nguồn job, quyền dữ liệu và **chính sách quyền tại thời điểm xử lý/tải**. Một quyền hợp lệ lúc tạo job không tự động là quyền vĩnh viễn. Cần bảo vệ tính nhất quán của thao tác bất đồng bộ, phân quyền download, thời hạn file và URL ký sẵn.

Điểm chính không phải “viết ít code” mà là **không có nhánh nguy hiểm thiếu đặc tả** và không tin tham số client làm quyền. Trường hợp `PolicyUnavailable` được xử lý rõ; không nên bắt mọi ngoại lệ rồi mặc định cho phép hoặc che giấu lỗi nghiêm trọng bằng một phản hồi thành công.

## 8. Giảm phức tạp của cấu hình và đường ngoại lệ

### 8.1. Định nghĩa một bộ mặc định an toàn

Với cấu hình bảo mật, hãy phân biệt:

- **Tùy chọn có mặc định bảo vệ:** debug tắt, public storage bị từ chối, quản trị không public.
- **Cấu hình bắt buộc:** nguồn danh tính, khóa hoặc policy thiết yếu; thiếu thì không chạy chức năng nhạy cảm.
- **Ngoại lệ tạm thời:** quyền vượt mức thông thường nhưng có người duyệt, tài nguyên, thời hạn và giám sát.

Một file mặc định `AUTH_REQUIRED=true` không đủ nếu biến môi trường hoặc feature flag có thể ghi đè thành `false` trên production. Khi test cần kiểm tra **effective configuration** chứ không chỉ đọc file nguồn.

### 8.2. Tránh “ma trận tính năng ẩn” do quá nhiều flag

Giả sử ứng dụng có ba cờ nhị phân liên quan quyền: `USE_NEW_AUTH`, `ALLOW_LEGACY` và `BYPASS_ON_TIMEOUT`. Về lý thuyết chúng tạo đến **8 tổ hợp cấu hình**; nếu thêm hai cờ nữa sẽ thành **32 tổ hợp**. Không phải mọi tổ hợp đều hợp lệ, nhưng nếu không cấm tổ hợp nguy hiểm và không có test, việc vận hành trở nên khó dự đoán.

Thay vì để mọi flag tác động độc lập, có thể:

1. Xác định chính xác những chế độ được hỗ trợ; những tổ hợp khác phải bị từ chối khi khởi động.
2. Loại bỏ flag đã hoàn tất migration, không giữ mã legacy vô thời hạn.
3. Không cho phép cờ bỏ qua xác thực/phân quyền ở production chỉ vì một tính năng đang lỗi.
4. Đưa việc thay policy vào luồng review, CI và triển khai có thể rollback an toàn.

**Đơn giản hóa cấu hình** không có nghĩa là gom mọi tham số thành một cờ `SECURE_MODE`. Cờ kiểu này thường che giấu quá nhiều ý nghĩa và khó biết chính xác hành vi nào bị thay đổi.

### 8.3. Ngoại lệ phải có vòng đời

| Trường ngoại lệ | Tại sao cần |
|---|---|
| Chủ thể và tài nguyên được cấp | Tránh quyền ngoại lệ toàn cục |
| Hành động cụ thể | Không tự mở rộng sang sửa/xóa/cấp quyền |
| Người phê duyệt và lý do | Truy vết quyết định và kiểm soát xung đột |
| Thời hạn hết hiệu lực | Tránh đặc quyền “tạm thời” thành vĩnh viễn |
| Cách thu hồi và kiểm chứng | Có thể kết thúc quyền nhanh, kiểm tra token/cache/job |
| Sự kiện audit và review | Phát hiện ngoại lệ bất thường hoặc lặp lại |

Nếu một loại ngoại lệ được yêu cầu hàng ngày, đó có thể là dấu hiệu **mô hình quyền chưa phản ánh nhu cầu nghiệp vụ**. Nên sửa thiết kế gốc thay vì tích lũy thêm đặc quyền ngoại lệ.

## 9. Cơ chế chuẩn, tái sử dụng và tự xây dựng

Một cách giảm độ phức tạp là **ưu tiên sử dụng cơ chế chuẩn đã được hiểu và bảo trì** khi nó phù hợp, thay vì tự phát minh cơ chế bảo mật mới. Tuy vậy, “dùng sản phẩm có sẵn” không tự đảm bảo dễ vận hành: sản phẩm quá nhiều tính năng, policy lồng nhau hoặc khó tích hợp có thể tạo độ phức tạp khác.

| Nhu cầu | Thường nên ưu tiên | Cần tránh |
|---|---|---|
| Xác thực | Giao thức/cơ chế được hỗ trợ, thư viện hoặc dịch vụ đáng tin có bảo trì | Tự thiết kế token, tự viết thuật toán mật mã |
| Truyền dữ liệu an toàn | TLS và thư viện được hỗ trợ, cấu hình có test | Tạo giao thức mã hóa tự chế hoặc tắt kiểm tra chứng chỉ |
| Quyền dịch vụ | IAM/workload identity theo phạm vi, policy có version | Tài khoản quản trị dùng chung vì “dễ chạy” |
| Policy quyền ứng dụng | Cơ chế rõ, có công cụ kiểm thử và quản lý thay đổi | Một DSL tự viết nhiều phép ngoại lệ, thiếu người bảo trì |
| Bí mật | Kho bí mật và quy trình xoay/thu hồi phù hợp | Copy secret vào config và script vận hành |
| Audit và phát hiện | Sự kiện rõ, pipeline có giám sát và phản hồi | Ghi mọi thứ không kiểm soát, tạo alert không có người xử lý |

Khi chọn thành phần chuẩn, cần đánh giá **chi phí tích hợp, cập nhật, năng lực đội ngũ, chính sách lỗi và mô hình phụ thuộc**. Không nên dùng thư viện mới chỉ để giảm vài dòng mã nếu nó thêm một dịch vụ quan trọng không ai có khả năng vận hành.

## 10. Quy trình vận hành là một phần của thiết kế control

Đánh giá một control ngay từ giai đoạn kiến trúc theo vòng đời, không chỉ theo lúc hệ thống hoạt động bình thường.

### 10.1. Trước triển khai

- **Owner:** ai chịu trách nhiệm policy, công cụ và sự cố? Ai thay thế khi họ vắng mặt?
- **Source of truth:** bản policy hoặc cấu hình chính nằm ở đâu? Có thể xác định version đang chạy không?
- **Review và test:** thay đổi có được soát theo nguyên tắc quyền tối thiểu và chạy test âm tính không?
- **Mặc định:** thiếu config, role hoặc secret thì chức năng nhạy cảm từ chối hay bỏ qua?
- **Đường vận hành:** cấp/thu hồi quyền thông thường có quy trình đủ nhanh mà không tạo động cơ dùng tài khoản chung không?

### 10.2. Trong triển khai

- Áp dụng cấu hình bằng pipeline hoặc cơ chế có kiểm soát, tránh nhiều người sửa production khác nhau.
- Xác định giá trị cấu hình cuối và thứ tự override; kiểm tra các ràng buộc bảo mật sau rollout.
- Dùng triển khai theo phạm vi nhỏ/canary nếu hợp lý, có tiêu chí dừng khi quyền bị mở rộng ngoài dự kiến.
- **Rollback** không được khôi phục một policy hoặc phiên bản có lỗi cho phép truy cập trái phép. Khi rollback không an toàn, phải có phương án phục hồi có điều kiện.

### 10.3. Trong vận hành thường ngày

- Quyền được cấp đúng mục đích và thu hồi khi không cần; ngoại lệ hết hạn.
- Cảnh báo có ý nghĩa và người nhận, không tạo quá nhiều sự kiện không thể xử lý.
- Sự kiện lỗi của control được phân biệt với hành động bị từ chối hợp lệ.
- Kiểm tra drift giữa trạng thái được phê duyệt và trạng thái thực.
- Runbook giải thích được dấu hiệu sự cố, cách hạn chế tác động, cách xác minh sau sửa và cách báo cáo.

### 10.4. Khi xảy ra lỗi

| Sự cố | Hành vi bảo vệ cần định nghĩa | Cách xác nhận |
|---|---|---|
| Dịch vụ policy timeout | Không biến thành cho phép thao tác nhạy cảm; đưa lỗi/khả năng thử lại phù hợp | Fault injection, không tạo side effect |
| Nguồn cấu hình không tải được | Không chạy với policy rộng hơn baseline | Test startup và thay đổi config |
| Audit pipeline bị gián đoạn | Có phương án lưu tạm/đánh dấu suy giảm hoặc chặn thao tác bắt buộc audit theo yêu cầu | Kiểm tra mất sự kiện và health signal |
| Quyền mới làm ứng dụng ngừng hoạt động | Có đường khắc phục giới hạn, không mở IAM wildcard tràn lan | Diễn tập thay policy, rollback an toàn |
| Người quản trị mất quyền truy cập | Có break-glass được giới hạn, giám sát và hậu kiểm khi được phép | Kiểm thử danh tính khẩn cấp và thu hồi |
| Credential bị lộ | Thu hồi/xoay theo quy trình, hạn chế thời gian và phạm vi | Diễn tập thu hồi, xác minh quyền cũ không còn hiệu lực |

**Fail securely** không phải yêu cầu mọi loại lỗi đều phải tắt toàn bộ hệ thống. Có thể giữ chức năng không nhạy cảm hoạt động nếu tách biệt được rủi ro; nhưng đường quyền cao không được mặc định mở khi thiếu quyết định hợp lệ.

## 11. Đánh giá thiết kế bằng một ma trận quyết định

Giả sử có hai phương án bảo vệ API export:

**Phương án A:** mỗi service tự đọc nhiều config flag và áp dụng policy tự viết.

**Phương án B:** diễn đạt một bộ quy tắc quyền nhất quán, thực thi ở API/worker, kèm IAM giới hạn và CI kiểm thử policy.

| Tiêu chí | A: policy phân tán và nhiều flag | B: policy có mô hình rõ, kiểm soát theo scope |
|---|---|---|
| Quy tắc dễ giải thích | Khó nếu thứ tự override không rõ | Dễ hơn nếu policy có version và bảng điều kiện |
| Thực thi tại nhiều đường | Dễ lệch giữa API, batch, worker | Có thể đồng bộ contract, nhưng vẫn phải test từng điểm thực thi |
| Thay đổi/cấp ngoại lệ | Dễ cần sửa tay nhiều nơi | Có cơ chế chuẩn, scope, TTL và audit |
| Hành vi khi lỗi | Có thể không nhất quán | Có hợp đồng lỗi chung và test fail-secure |
| Rủi ro phụ thuộc chung | Một lỗi config có thể ảnh hưởng hàng loạt | Một policy provider cũng có thể là điểm lỗi chung cần quản lý |
| Chi phí vận hành | Toil và điều tra cao | Có chi phí xây dựng ban đầu và vận hành component chung |
| Quyết định tạm thời | **Chưa đủ căn cứ chấp nhận** nếu thiếu chứng minh quyền và lỗi | **Có triển vọng** nếu test, vận hành và phụ thuộc được xác nhận |

Không nên kết luận B luôn tốt hơn mọi trường hợp. Với dịch vụ nhỏ và một policy rất đơn giản, một thư viện được kiểm thử ngay trong ứng dụng có thể phù hợp hơn chạy một hạ tầng policy riêng. Với hàng trăm dịch vụ và quy tắc chia sẻ phức tạp, cần đầu tư vào quản lý policy thống nhất và quan sát tốt hơn.

**Tiêu chí quyết định:** phương án đáp ứng yêu cầu bảo mật, có số đường vận hành và trạng thái không cần thiết thấp, có cơ chế sửa sai và có bằng chứng xác nhận trong điều kiện thực.

## 12. Kiểm thử cả hiệu lực bảo mật lẫn khả năng vận hành

Một control “đúng trên giấy” có thể bị tắt trong sự cố hoặc không ai biết cách sửa. Bộ kiểm thử nên bao phủ **kết quả bảo mật** và **thao tác vận hành lặp lại được**.

### 12.1. Bộ kiểm thử mẫu cho hệ thống xuất báo cáo

| Test ID | Kịch bản | Kỳ vọng | Điều được chứng minh |
|---|---|---|---|
| T01 | Người có quyền tenant A xuất báo cáo được phép | Tạo job đúng scope, không cấp quyền ngoài phạm vi | Luồng hợp lệ dùng được |
| T02 | Người tenant A biết ID báo cáo tenant B | Từ chối, không tạo job/không sinh file B | Kiểm tra quyền đối tượng |
| T03 | Client gửi `tenant_id=B` hoặc `skip_auth=true` | Không mở rộng được quyền | Ranh giới tin cậy đúng |
| T04 | Worker nhận job giả mạo hoặc replay | Không thực thi trái policy; idempotency theo yêu cầu | Đường bất đồng bộ được bảo vệ |
| T05 | Policy engine timeout | Không trả dữ liệu hay tạo job nhạy cảm; có thông tin lỗi phù hợp | Fail securely |
| T06 | Một nguồn config bị thiếu/sai/ghi đè | Không tự chuyển sang chế độ rộng quyền | Secure defaults, effective configuration |
| T07 | Thêm ngoại lệ có scope và thời hạn | Chỉ đúng subject/action/resource; hết hạn tự mất quyền | Cơ chế ngoại lệ có vòng đời |
| T08 | Thu hồi membership khi job đang chờ | Worker và đường tải áp dụng đúng chính sách thu hồi đã chọn | Quyền không bị duy trì ngoài ý muốn |
| T09 | Tài khoản worker thử đọc tenant/bucket khác | Bị kiểm soát ở dữ liệu hoặc IAM | Least privilege và defense in depth |
| T10 | Cập nhật policy qua pipeline | Test bắt lỗi trước release; bản chạy trùng version được phê duyệt | Thay đổi có kiểm soát |
| T11 | Thử rollback sau lỗi release | Không trở về policy mở quyền trái yêu cầu | Recovery an toàn |
| T12 | Giả lập log pipeline bị gián đoạn | Có tín hiệu sức khỏe; nghiệp vụ xử lý theo thiết kế | Control có thể quan sát |
| T13 | Người trực dùng runbook để thu hồi quyền tạm | Thu hồi được trong thời gian yêu cầu, có audit | Control thực sự vận hành được |
| T14 | Replica/service mới chạy với config mặc định | Áp dụng quyền và điều kiện bảo vệ như dự kiến | Tránh lệch giữa môi trường hoặc instance |

### 12.2. Ví dụ kiểm thử điều kiện quyền và lỗi bằng bảng dữ liệu

Đoạn dưới là **mã giả cho cách tổ chức test**, không chạy trên ứng dụng thực:

~~~python
cases = [
    # subject, action, resource, expected
    ("viewer_A", "report:export", "report_A_public", "ALLOW"),
    ("viewer_A", "report:export", "report_B_public", "DENY"),
    ("viewer_A", "report:delete", "report_A_public", "DENY"),
    ("viewer_A", "report:export", "report_A_sensitive", "DENY"),
    ("exporter_A", "report:export", "report_A_sensitive", "ALLOW"),
]

for subject, action, resource, expected in cases:
    actual = policy_decision(subject, action, resource)
    assert actual == expected, (subject, action, resource)

# Thử tình huống dependency lỗi:
simulate_policy_service_unavailable()
assert no_sensitive_operation_is_authorized()
~~~

Trong test thật phải dùng danh tính và tài nguyên có trạng thái được khai báo rõ, không tin các chuỗi tên ở ví dụ như nguồn cấp quyền. Chỉ sau khi thực hiện trên phiên bản/môi trường cụ thể và đối chiếu cả DB/queue/storage mới có thể ghi `PASS`. Các testcase phải được cập nhật khi policy thay đổi; có thể áp dụng property-based hoặc thử tổ hợp quyền để tìm các nhánh bị bỏ sót.

### 12.3. Kiểm thử thao tác vận hành

Ngoài test API, hãy thử những thao tác thường gặp:

1. On-call có thể xác định bản policy đang hoạt động mà không cần hỏi tác giả ban đầu không?
2. Có thể thêm một quyền đúng phạm vi qua quy trình chính thức, chạy test rồi thu hồi được không?
3. Khi có cảnh báo sai, người trực biết cách điều chỉnh rule mà không tắt toàn bộ giám sát không?
4. Khi policy mới gây từ chối nhầm, có thể sửa hoặc rollback đúng điều kiện mà không mở quyền trái phép không?
5. Khi một phụ thuộc lỗi, runbook có mô tả tín hiệu, mức ảnh hưởng và đường khắc phục an toàn không?

Control không qua được các phép thử này thường cần **giảm thao tác thủ công, giảm điều kiện mơ hồ hoặc cải thiện công cụ vận hành**, thay vì chỉ thêm log hoặc một lớp tự động hóa không được kiểm soát.

## 13. Đo lường độ phức tạp và hiệu quả sau triển khai

Không có một chỉ số đơn lẻ đo được “control dễ vận hành”. Hãy dùng một tập chỉ báo và đối chiếu với rủi ro thực tế:

| Nhóm chỉ số | Ví dụ | Điều cần cẩn trọng |
|---|---|---|
| **Thay đổi policy** | Số bước thủ công, thời gian từ đề xuất đến deploy an toàn, tỷ lệ rollback | Nhanh hơn không có nghĩa là an toàn hơn nếu bỏ review/test |
| **Ngoại lệ** | Số quyền ngoại lệ đang hoạt động, tỷ lệ có TTL, số ngoại lệ quá hạn | Ít ngoại lệ có thể là dấu hiệu tốt, nhưng cũng có thể do không ghi nhận |
| **Cấu hình** | Số flag liên quan quyền, số tổ hợp hợp lệ, drift giữa môi trường | Không đếm cờ như mục tiêu độc lập; xét hành vi thực tế |
| **Sự cố** | Số lần phải bypass, thời gian phát hiện, thời gian khôi phục an toàn | Không dùng số sự cố thấp để kết luận không có rủi ro |
| **Giám sát** | Tỷ lệ alert có owner, độ chính xác tín hiệu, thời gian xử lý | Cắt giảm alert không được làm mất sự kiện quan trọng |
| **Chất lượng test** | Độ phủ threat/requirement, test lỗi policy, test IAM âm tính | Test xanh trong phạm vi hẹp không chứng minh an toàn tuyệt đối |
| **Quyền thực tế** | Số danh tính quyền rộng, thời gian tồn tại quyền tạm, quyền không dùng | Cần dữ liệu IAM hiệu lực và quan sát theo thời gian |

Một số tín hiệu nên dẫn tới **review thiết kế lại**: liên tục có bypass production, không ai biết nguồn policy có hiệu lực, rollback thường mở rộng quyền, người trực không thể xác định nguyên nhân hoặc cảnh báo mất hiệu lực vì quá nhiều nhiễu.

Không tối ưu bằng cách **xóa kiểm tra, giảm log cần thiết hoặc ngừng báo cáo sự cố** chỉ để cải thiện dashboard. Chỉ số phải gắn với yêu cầu bảo mật và kết quả quan sát được.

## 14. Những lỗi thường gặp khi áp dụng Economy of Mechanism

| Sai lầm | Vì sao không đạt mục tiêu | Cách sửa |
|---|---|---|
| “Bỏ hết các lớp để kiến trúc gọn” | Mất phòng vệ chiều sâu và giới hạn thiệt hại | Chỉ loại bỏ control không phục vụ threat hoặc trùng lặp vô ích |
| “Dùng một role admin cho mọi service” | Đơn giản cấu hình nhưng vi phạm least privilege | Dùng danh tính/service role có scope cụ thể |
| “Tự viết crypto vì thư viện khó tích hợp” | Tạo cơ chế khó đánh giá và bảo trì hơn | Ưu tiên primitive/protocol đã được kiểm định và triển khai đúng |
| “Có chính sách chung nên mọi tầng không cần kiểm tra” | Một lỗi hoặc bypass có thể mở toàn bộ tài nguyên | Bảo đảm enforcement tại đúng trust boundary, thêm giới hạn dữ liệu/IAM khi phù hợp |
| “Dịch vụ policy lỗi thì cho phép để giữ uptime” | Chuyển lỗi vận hành thành lỗi bảo mật nghiêm trọng | Fail securely cho thao tác nhạy cảm; thiết kế khả năng sẵn sàng phù hợp |
| “Gom nhiều hành vi vào `SECURE_MODE`” | Che giấu trạng thái và phạm vi thay đổi | Định nghĩa một số cấu hình rõ nghĩa, ràng buộc tổ hợp hợp lệ |
| “Thêm exception cho mọi lỗi hỗ trợ” | Ngoại lệ chồng chất, khó thu hồi và kiểm chứng | Sửa mô hình quyền gốc, dùng ngoại lệ có owner và TTL |
| “Tự động hóa mọi thứ ngay lập tức” | Tự động hóa thao tác sai làm lỗi lan rộng nhanh | Thử trong phạm vi nhỏ, xác thực đầu vào, review và rollback |
| “Chọn sản phẩm nhiều tính năng nhất” | Tăng cấu hình/phụ thuộc mà đội ngũ không làm chủ | Chọn thành phần đủ yêu cầu và có người vận hành được |
| “Đã có tài liệu, không cần diễn tập” | Runbook có thể không phản ánh thực tế | Test đổi policy, lỗi thành phần, thu hồi và khôi phục |

Điểm chung của các sai lầm trên là **chọn sự thuận tiện tức thời thay cho sự đơn giản có kiểm soát**. Một control chỉ thực sự đơn giản khi dễ hiểu, đúng chức năng và có thể sử dụng an toàn trong điều kiện bình thường lẫn bất thường.

## 15. Bài tập tình huống: chọn một thiết kế dễ vận hành hơn

Một nhóm vận hành hệ thống tài liệu cho 30 doanh nghiệp. Quyền truy cập phụ thuộc vai trò, dự án và mức nhạy cảm. Hiện tại:

- Ba service có ba bộ role mapping khác nhau.
- Reviewer phải sửa trực tiếp hai file cấu hình khi cấp quyền tạm.
- Mỗi tháng có nhiều ngoại lệ chưa được dọn; không có TTL.
- Khi dịch vụ quyền timeout, một endpoint trả lỗi nhưng endpoint export vẫn cho phép tạo job.
- Alert về truy cập sai quyền gửi vào một kênh chung nhưng không có người chịu trách nhiệm.
- Khi release mới lỗi, nhóm rollback về cấu hình cũ đã biết có quyền quá rộng.

**Yêu cầu:**

1. Chỉ ra ít nhất năm nguồn phức tạp có thể làm mất hiệu lực control.
2. Đề xuất bộ nguyên tắc quyết định quyền nhất quán cho API đọc và export.
3. Chọn những thao tác cần tự động hóa, giữ review hoặc yêu cầu thủ tục khẩn cấp; giải thích vì sao.
4. Viết bốn testcase bảo mật và ba phép thử vận hành.
5. Nêu rủi ro tồn dư của phương án đề xuất.

### Gợi ý lời giải

**Nguồn phức tạp:** role mapping lệch, cấp quyền bằng tay ở nhiều nơi, ngoại lệ không thời hạn, lỗi policy không có hợp đồng chung, cảnh báo thiếu owner và rollback không an toàn.

**Thiết kế đề xuất:** định nghĩa policy rõ cho `document:read` và `document:export` theo subject–action–resource–context; mọi điểm thực thi quan trọng đều áp dụng quy tắc tương ứng; quyền DB và storage giới hạn; cấu hình và ngoại lệ có version, scope, TTL và audit; policy lỗi thì từ chối thao tác nhạy cảm. Không bắt mọi request đi qua một mạng phụ thuộc mới nếu giải pháp thư viện/engine tại service đáp ứng cùng tiêu chí an toàn dễ vận hành hơn.

**Tự động hóa và review:** tự động kiểm tra policy/IAM, tạo test và hết hạn quyền tạm; giữ reviewer cho quyền cao hoặc thay đổi có rủi ro lớn; thiết kế break-glass giới hạn riêng nếu nghiệp vụ cần. Không cho script tự cấp admin vì “giúp nhanh hơn”.

| Kiểm thử | Kết quả mong đợi |
|---|---|
| Người tenant A đọc hoặc export tài liệu B | Bị từ chối; không có side effect |
| Policy timeout tại API và worker | Không xuất dữ liệu; có sự kiện lỗi phù hợp |
| Ngoại lệ hết TTL hoặc bị thu hồi | Quyền ngừng hiệu lực theo cam kết |
| Worker thử ghi bucket ngoài scope | IAM/storage từ chối |
| On-call xác định version policy đang chạy | Có thể truy vết mà không cần tác giả ban đầu |
| Rollback policy gây lỗi | Không khôi phục cấu hình rộng quyền trái yêu cầu |
| Tạo cảnh báo giả lập | Tín hiệu đến đúng owner, có quy trình xử lý |

**Rủi ro tồn dư:** nguồn phân quyền chung có thể trở thành phụ thuộc quan trọng, cache quyền có thể chậm thu hồi, workload identity bị lộ vẫn có phạm vi tác động nhất định và cảnh báo có thể thiếu tín hiệu. Cần chọn giới hạn thời gian, cơ chế bảo vệ nhiều lớp và test phù hợp với mức rủi ro.

## 16. Checklist đánh giá control trước triển khai

- [ ] Có threat/requirement cụ thể cho control, không bổ sung chỉ vì “thêm một lớp cho chắc”.
- [ ] Có thể giải thích ai–làm gì–trên tài nguyên nào–trong điều kiện nào.
- [ ] Đã xem xét các đường bypass và trust boundary, không tin input từ client làm quyền.
- [ ] Phân tách rõ control nào phòng ngừa, phát hiện, ứng phó hoặc khôi phục; tránh trùng lặp vô ích.
- [ ] Những phụ thuộc chung và kiểu thất bại đã được nhận diện và có hành vi fail-secure phù hợp.
- [ ] Cấu hình hiệu lực, thứ tự ưu tiên và trạng thái mặc định được định nghĩa rõ.
- [ ] Ngoại lệ có người chịu trách nhiệm, scope, thời hạn, cách thu hồi và kiểm tra định kỳ.
- [ ] Không có quyền toàn cục/role chung không cần thiết; danh tính và tài nguyên theo least privilege.
- [ ] Việc thay policy được review, test, deploy và rollback bằng quy trình có thể tái lập.
- [ ] Có audit/alert phù hợp, không lộ dữ liệu bí mật và có người nhận sự kiện.
- [ ] Runbook đủ rõ để người vận hành khác thực hiện mà không cần hỏi tác giả.
- [ ] Đã test đường hợp lệ, vượt quyền, thiếu cấu hình, timeout, lỗi hàng đợi và thao tác khôi phục.
- [ ] Có bằng chứng gắn với build, môi trường, phiên bản policy, kết quả và rủi ro tồn dư.
- [ ] Có thời điểm rà soát lại khi thêm service, đổi mô hình quyền, thay hạ tầng hoặc xảy ra sự cố.

**Kết luận:** Economy of Mechanism khuyến khích **giảm độ phức tạp không cần thiết của cơ chế bảo mật**, chứ không giảm mức bảo vệ. Một control tốt đủ nhỏ và rõ để có thể kiểm tra, đủ nhất quán để thực thi tại các ranh giới tin cậy, đủ giới hạn để không tạo đặc quyền thừa, và đủ dễ vận hành để không bị bỏ qua khi gặp sự cố. Đánh giá cả **hiệu lực bảo mật, khả năng sửa đổi, giám sát và hành vi khi lỗi** giúp tạo ra quyết định kiến trúc an toàn và có bằng chứng **trước khi triển khai**.
