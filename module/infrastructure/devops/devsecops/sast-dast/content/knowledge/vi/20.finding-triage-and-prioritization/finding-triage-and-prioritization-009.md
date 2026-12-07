# Đặt thời hạn khắc phục theo mức rủi ro và chủ sở hữu

## 1. Mục tiêu: biến cảnh báo bảo mật thành trách nhiệm có thời hạn

Một pipeline CI/CD có thể tạo ra hàng trăm kết quả từ **Semgrep**, **CodeQL** và **OWASP ZAP**. Nhưng báo cáo có đầy đủ số lượng cảnh báo vẫn chưa trả lời được: *lỗi nào cần sửa trước, ai có thẩm quyền sửa, bao giờ phải xong, và làm sao biết việc sửa có hiệu lực?*

Ví dụ trong một ứng dụng học tập: Semgrep đánh dấu đoạn Java có thể gây SQL injection, CodeQL theo được dữ liệu người dùng tới truy vấn, còn ZAP báo thiếu header bảo vệ trên trang công khai. Nếu nhóm phát triển chỉ gán mức `High` cho cả ba và giao chung vào backlog không có chủ sở hữu, việc tồn đọng sẽ không được kiểm soát. Ngược lại, một cảnh báo có nhãn `Medium` nhưng nằm ở API công khai chứa dữ liệu học viên và đang bị khai thác có thể đòi hỏi phản ứng **khẩn cấp** hơn nhiều cảnh báo `High` thiếu ngữ cảnh khác.

Chủ đề thuộc chương **Phân loại và ưu tiên** của module `DEVSECOPS_SAST_DAST`. Mục tiêu là phân biệt phân tích tĩnh SAST và kiểm thử động DAST, **đọc và xác minh finding, giảm cảnh báo sai, chọn hành động phù hợp**, rồi gắn từng finding với **mức rủi ro, thời hạn khắc phục (remediation deadline), chủ sở hữu và bằng chứng đóng việc** trong quy trình DevSecOps.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **scanner severity**, **rủi ro thực tế**, **ưu tiên xử lý** và **thời hạn cam kết**.
2. Đánh giá rủi ro bằng bằng chứng khai thác, phạm vi truy cập, giá trị tài sản, tác động và kiểm soát bù trừ.
3. Thiết kế SLA/SLO xử lý theo tầng rủi ro, quy tắc bắt đầu đếm thời gian và điều kiện quá hạn.
4. Giao đúng **người chịu trách nhiệm trực tiếp (DRI)** và **người chịu trách nhiệm cuối cùng (accountable owner)**, kể cả khi có nhiều đội cùng tham gia.
5. Xử lý cảnh báo trùng lặp, false positive, phát hiện lại, thay đổi mức ưu tiên và ngoại lệ được phê duyệt mà không làm mất lịch sử.
6. Xác minh bản sửa bằng SAST/DAST, test hồi quy và đối chiếu phiên bản triển khai trước khi đóng finding.
7. Thiết kế quality gate CI/CD và báo cáo chỉ số quá hạn có ý nghĩa.

## 2. Bốn khái niệm cần tách biệt

| Khái niệm | Câu hỏi trả lời | Ví dụ | Sai lầm thường gặp |
| --- | --- | --- | --- |
| **Severity của công cụ** | Rule/scanner đánh giá hiện tượng nghiêm trọng đến đâu? | ZAP: `Medium`; CodeQL: `High` | Xem nhãn của công cụ là kết luận cuối cùng |
| **Rủi ro trong ngữ cảnh** | Với tài sản, cấu hình, phơi lộ và tác động này, tổ chức có thể thiệt hại ra sao? | BOLA trên dữ liệu điểm học viên có tác động lớn | Chấm giống nhau cho production public và demo cô lập |
| **Độ ưu tiên / priority** | Việc nào phải được xử lý trước giữa các rủi ro cạnh tranh? | P0: đang bị khai thác; P1: đường truy cập công khai đã xác minh | Chọn theo độ dễ sửa hoặc số lượng alert |
| **Thời hạn / due date** | Tính từ mốc nào tới lúc nào phải hoàn thành điều kiện đã cam kết? | P1: khắc phục và xác minh trong 7 ngày lịch, theo **chính sách mẫu** | Chỉ ghi “sớm nhất có thể” hoặc reset deadline khi đổi owner |

**Điểm trọng tâm:** không có quy tắc phổ quát rằng `Critical` của mọi scanner phải sửa trong đúng 24 giờ hoặc `Medium` luôn được phép chờ 30 ngày. Thời hạn là **quyết định quản trị rủi ro của tổ chức**, có thể bị ràng buộc thêm bởi hợp đồng, luật, yêu cầu khách hàng và quy trình ứng phó sự cố. Bất kỳ số ngày nào trong bài chỉ dùng để **minh họa cách xây chính sách**, không phải chuẩn SLA áp dụng chung.

### 2.1. Vòng đời finding

```mermaid
flowchart LR
    A["Scanner / test / báo cáo"] --> B["Triage và xác minh"]
    B --> C{"Finding hợp lệ?"}
    C -->|"Không áp dụng / FP"| X["Đóng có lý do + bằng chứng"]
    C -->|"Thiếu thông tin"| H["Needs investigation<br/>owner + mốc triage"]
    C -->|"Đúng"| D["Chấm rủi ro + priority"]
    D --> E["Giao owner + due date<br/>và kế hoạch xử lý"]
    E --> F["Contain / sửa / kiểm soát bù trừ"]
    F --> G["Retest + xác minh bản deploy"]
    G --> I{"Đã đạt tiêu chí đóng?"}
    I -->|"Không"| E
    I -->|"Có"| J["Closed verified<br/>giữ audit trail"]
```

Tùy hệ thống, còn có các trạng thái `duplicate`, `risk_accepted`, `exception_pending`, `reopened` hoặc `not_reproducible`. Phải **định nghĩa trạng thái và người có quyền chuyển trạng thái**, không cho người tạo ticket tự đánh dấu đã sửa khi chưa có bằng chứng.

## 3. Đầu vào để đặt hạn: finding phải đáng tin cậy

### 3.1. Cần kiểm tra trước khi xếp ưu tiên

| Kiểm tra | Câu hỏi | Bằng chứng điển hình |
| --- | --- | --- |
| **Đúng tài sản** | Host/repository/module có thuộc phạm vi đánh giá? | Service ID, route, repo, commit/build, môi trường |
| **Đúng phiên bản** | Scanner và hệ thống chạy có cùng bản đã công bố? | Commit SHA, image digest, deployment ID |
| **Đúng loại** | Đây là SQL injection, BOLA, lộ cấu hình hay chỉ là tín hiệu heuristic? | Source→sink, request/response, code review |
| **Truy cập được** | Lỗ hổng nằm ở API public, sau login, mạng nội bộ hay code chết? | Authn/role, reachable route, network boundary |
| **Tác động có thật** | Có thể đọc/sửa dữ liệu nào hoặc làm gián đoạn chức năng gì? | Dữ liệu fixture, hậu điều kiện, trust boundary |
| **Điều kiện khai thác** | Cần quyền gì, thao tác người dùng hay điều kiện cấu hình đặc biệt? | Preconditions đã được kiểm chứng |
| **Kiểm soát hiện có** | Authz, validation, WAF, sandbox, segmentation có thật sự áp đúng luồng? | Test và config hiện hành |
| **Độ tin cậy** | Confirmed, suspected, false positive, hay coverage gap? | Replay/test, query support, false-positive rationale |

Một finding **chưa đủ thông tin** không được bị “thả trôi” vô thời hạn. Cần giao **người triage**, mốc xác minh và quyết định tạm thời dựa trên nguy cơ. Nếu có dấu hiệu đang bị khai thác hoặc có dữ liệu nhạy cảm bị lộ, phải đi theo quy trình ứng phó tương ứng **ngay cả khi chưa xong toàn bộ triage**.

### 3.2. SAST và DAST cung cấp bằng chứng khác nhau

| Nguồn | Có thể chứng minh tốt | Không tự chứng minh |
| --- | --- | --- |
| **Semgrep** | Mẫu code/cấu hình khớp rule; đường nghi vấn cần review | Mã chắc chắn chạy được và không có lớp kiểm soát khác |
| **CodeQL** | Luồng dữ liệu trong mã và các API theo mô hình/query đang chạy | Route production thực sự reachable, quyền/tenant từ môi trường vận hành |
| **ZAP** | Hành vi HTTP, response, cookie/header, một số lỗi runtime đã quan sát | Mọi role, state, worker và endpoint đều được kiểm tra |
| **API/integration tests** | Trạng thái nghiệp vụ, owner/tenant, postcondition với fixture đã định | Mọi biến thể môi trường thật đã được bao phủ |
| **Manual review** | Chính sách nghiệp vụ, đường dẫn ngoại lệ, tác động/ngữ cảnh | Thay thế hoàn toàn test lặp lại trong CI/CD |
| **Vận hành/telemetry** | Bằng chứng sự cố, exploit attempts, quyền truy cập thực | Bản thân log luôn đầy đủ và không thể sai |

**Tránh suy luận:** “ZAP không báo” không chứng minh Semgrep là FP nếu ZAP chưa tới route hoặc chưa đăng nhập; “CodeQL thấy taint” chưa đủ chứng minh SQL injection nếu câu truy vấn thực sự dùng parameter binding an toàn; “0 finding” từ pipeline thất bại không phải kết quả an toàn.

### 3.3. Chốt sự thật tối thiểu trước khi tạo deadline

Một bản ghi đủ điều kiện đưa vào backlog bảo mật nên xác định:

- **Finding ID** ổn định và nhóm trùng lặp (nếu có).
- **Tài sản chịu ảnh hưởng**: service, repo, commit, route, package/dependency, môi trường.
- **Lỗi và tác động**: data leak, bypass quyền, RCE, injection, lộ secret, cấu hình sai...
- **Bằng chứng**: code path, rule ID, scan ID, response/trace đã khử nhạy cảm.
- **Tình trạng xác minh** và giả định còn thiếu.
- **Mức rủi ro đã thẩm định**, không chỉ severity của scanner.
- **DRI + accountable owner**, kế hoạch, hạn và người xác minh.

Không đưa mật khẩu, cookie, access token, dữ liệu học viên thật hoặc payload chứa secrets vào ticket chung. Tạo tài liệu bằng chứng đã che dữ liệu, còn bản gốc nhạy cảm cần lưu ở kho theo quy trình incident có phân quyền.

## 4. Đánh giá rủi ro trong ngữ cảnh: không chấm điểm theo nhãn một chiều

### 4.1. Các yếu tố quyết định

| Yếu tố | Câu hỏi cụ thể | Ví dụ |
| --- | --- | --- |
| **Exposure** | Internet, VPN, VPC, tenant hay local only? | API public cho phép khách không đăng nhập |
| **Exploitability** | Cần auth, click người dùng, role cao, điều kiện race? | IDOR qua ID do client chọn |
| **Impact** | Mất bí mật/toàn vẹn/sẵn sàng hoặc sai nghiệp vụ mức nào? | Sửa điểm, rò hồ sơ học viên |
| **Asset criticality** | Tài sản có dữ liệu nhạy cảm hoặc dịch vụ quan trọng không? | Dịch vụ xác thực trung tâm |
| **Evidence confidence** | Đã xác minh bằng test hay chỉ heuristic? | A đọc được bản ghi B với test fixture |
| **Threat activity** | Có khai thác đã xác nhận hoặc tín hiệu đang bị nhắm tới? | Log sự cố liên quan |
| **Reachability** | Đường lỗi có thể tới từ cấu hình deploy không? | Package có CVE nhưng code path không được gọi |
| **Controls** | Lớp bảo vệ có thật, đáng tin và được giám sát? | Network segmentation + authz tại Service |
| **Scope/blast radius** | Bao nhiêu user, tenant, dữ liệu, dịch vụ ảnh hưởng? | Toàn bộ user so với một tenant test |

Một **risk assessment** nên ghi lập luận về những yếu tố chính, không chỉ công thức cho ra một số. Có thể dùng CVSS làm điểm kỹ thuật khởi đầu đối với lỗ hổng phù hợp, nhưng cần xem **môi trường, mối đe dọa và tác động nghiệp vụ** trước khi đặt thời hạn.

### 4.2. CVSS, EPSS, KEV và chứng cứ khai thác

- **CVSS**: hệ thống chấm điểm mức độ nghiêm trọng của lỗ hổng theo các yếu tố kỹ thuật; mức và version cần ghi rõ. CVSS không phải đồng hồ SLA và không tự thay thế chấm rủi ro của tổ chức.
- **EPSS**: ước lượng xác suất khai thác trong khoảng dự báo của mô hình đối với **CVE** được hỗ trợ; xác suất này không phải bằng chứng thực tế đã bị khai thác và không trực tiếp áp vào mọi lỗi logic nghiệp vụ.
- **CISA KEV**: danh mục CVE có **bằng chứng bị khai thác trong thực tế** theo tiêu chí của chương trình; nếu CVE liên quan đúng phiên bản/phạm vi, đó là một tín hiệu ưu tiên mạnh. KEV không bao phủ mọi lỗ hổng, đặc biệt các lỗi tùy biến của ứng dụng không có CVE.
- **Advisory/vendor guidance**: kiểm tra phiên bản ảnh hưởng, config, exploit preconditions và bản vá. CVE trên một dependency không dùng hoặc không reachable có rủi ro khác với service public gọi code vulnerable.
- **Threat intelligence/incident evidence**: bằng chứng có khai thác đang diễn ra, credential đã lộ hay dữ liệu bị truy cập trái phép có thể làm yêu cầu ứng phó **nhanh hơn SLA thông thường**.

**Không chồng số liệu tùy tiện:** CVSS 9.8 + EPSS 0.8 không có nghĩa “risk = 10.6”. Nếu tổ chức dùng một ma trận định lượng, phải giải thích cách hiệu chuẩn và kiểm tra dữ liệu đầu vào; còn bài này dùng phương pháp phân tầng minh bạch và có quyền override được phê duyệt.

### 4.3. Ví dụ đối chiếu hai finding

| Thuộc tính | Finding A | Finding B |
| --- | --- | --- |
| Nguồn | CodeQL/Code review | ZAP passive |
| Hiện tượng | Thiếu kiểm tra quyền đối tượng ở API bảng điểm | Thiếu một header version-hiding trên trang công khai |
| Exposure | API public sau login | Trang public |
| Impact | Student A có thể đọc điểm B (đã xác minh trên fixture) | Tiết lộ tên sản phẩm web server |
| Scanner severity | High hoặc tùy rule | Medium/Informational tùy rule |
| Đánh giá | Rủi ro dữ liệu nghiêm trọng; sửa sớm | Ưu tiên thấp nếu không có tác động bổ sung |

Nhận định cần dựa trên bằng chứng. Nếu Finding B thực tế lộ **version bị CVE khai thác trong ứng dụng đang dùng**, phải điều tra phần mềm dễ tổn thương đó như finding riêng; không chỉ sửa header rồi kết luận đã xử lý CVE.

## 5. Thiết kế thang ưu tiên: ví dụ P0–P3 có lý do rõ ràng

Một cách thiết kế nội bộ là dùng các tầng:

| Tầng | Điều kiện điển hình trong **chính sách mẫu** | Định hướng hành động |
| --- | --- | --- |
| **P0 – Khẩn cấp** | Đang bị khai thác; có rò rỉ secret sản xuất; lỗi có khả năng gây hậu quả cực lớn ngay lập tức | Kích hoạt điều phối khẩn cấp/incident; containment trước, sửa và xác minh theo mốc riêng |
| **P1 – Cao** | Rủi ro cao đã xác minh trên tài sản có phơi lộ/ảnh hưởng lớn, chưa có bằng chứng đang khai thác | Giao owner ngay; ưu tiên phát hành bản sửa, có mốc báo cáo tiến độ |
| **P2 – Trung bình** | Rủi ro đáng kể nhưng có điều kiện khai thác hoặc phạm vi hạn chế, kiểm soát hoạt động tốt | Lập kế hoạch sprint/release cụ thể, theo dõi aging |
| **P3 – Thấp** | Tác động hạn chế, heuristic hoặc hardening sau khi đã phân loại đúng | Đưa vào lịch cải tiến với owner và giới hạn backlog |

Một số tổ chức dùng `Critical/High/Medium/Low` thay cho `P0/P1/P2/P3`, hoặc có thêm mức `P4/Informational`. Điều quan trọng là **bảng mapping công khai** từ risk assessment sang mốc xử lý, kèm cơ chế nâng/hạ ưu tiên có ghi bằng chứng.

### 5.1. Priority không chỉ là severity

Ví dụ một lỗi CodeQL severity `High` nằm trong module thử nghiệm không được build/deploy có thể cần xác minh khả năng ảnh hưởng trước khi xếp P1. Cùng lúc, một lỗi authorization mức `Medium` theo scanner nhưng tác động đến hồ sơ học viên thật, Internet-facing và dễ tái hiện có thể được nâng P1. Khi điều chỉnh phải ghi **lý do, người phê duyệt và thời điểm**.

### 5.2. Tính cấp bách khi phát hiện secret bị lộ

Nếu scanner tìm thấy credential còn hiệu lực trong repository public hoặc response runtime, phản ứng đầu tiên có thể là **thu hồi/rotate ngay theo quy trình sự cố**. Không đợi hết thời hạn sửa code để tiếp tục để secret hoạt động. Việc xóa secret khỏi một commit **không tự thu hồi secret đã bị lộ**; cần theo dõi cả containment, rotation, loại bỏ khỏi nguồn/artefact, kiểm tra sử dụng bất thường và biện pháp ngừa tái diễn.

## 6. Đặt SLA khắc phục: thời hạn mẫu theo rủi ro

### 6.1. Phân biệt thời gian phản hồi, cô lập và sửa xong

Một policy thường cần nhiều đồng hồ:

| Mốc | Ý nghĩa | Bằng chứng hoàn tất |
| --- | --- | --- |
| **Acknowledge/ownership** | Đội phụ trách đã nhận và xác định DRI | Ticket được gán, owner xác nhận |
| **Triage deadline** | Phải xác minh tác động, phạm vi, mức rủi ro | Quyết định triage có bằng chứng |
| **Containment deadline** | Phải giảm khả năng khai thác/tác động trước khi sửa lâu dài | Rule/rotation/feature restriction được kiểm tra |
| **Remediation deadline** | Bản sửa hoặc giải pháp được chấp thuận đã triển khai đúng phạm vi | Artifact/build và deployment evidence |
| **Verification deadline** | Retest, kiểm tra hồi quy và xác nhận không còn đường lỗi | Kết quả SAST/DAST/API test, reviewer |
| **Exception expiry** | Khi nào quyền chấp nhận rủi ro tạm thời chấm dứt | Ngày hết hạn, điều kiện tái đánh giá |

Nếu tổ chức định nghĩa “SLA khắc phục” là thời điểm **đã sửa và được xác minh**, không được coi PR merge là đủ. Nếu tổ chức có mốc triển khai và mốc retest riêng, phải hiển thị cả hai và dùng **đúng định nghĩa được phê duyệt** khi tính quá hạn.

### 6.2. Bảng thời hạn minh họa

| Mức | Nhận việc/triage | Containment (nếu cần) | Sửa và xác minh tối đa* | Giám sát |
| --- | --- | --- | --- | --- |
| **P0** | Ngay theo cơ chế trực/on-call | Mục tiêu trong 4 giờ | Mục tiêu 72 giờ, hoặc phương án ứng phó được chỉ huy phê duyệt | Theo dõi liên tục |
| **P1** | 1 ngày lịch | Theo risk review | 7 ngày lịch | Báo tiến độ ít nhất hằng ngày |
| **P2** | 3 ngày lịch | Khi có kiểm soát cần bổ sung | 30 ngày lịch | Theo dõi hằng tuần |
| **P3** | 5 ngày làm việc | Thường không cần riêng | 90 ngày lịch | Theo dõi trong kế hoạch cải tiến |
| **Informational** | Theo chu kỳ triage | Không áp dụng | Theo backlog/roadmap đã phê duyệt | Không để mất owner |

*Các con số **chỉ minh họa** một chính sách nội bộ để học cách vận hành; không phải yêu cầu của OpenAI, OWASP, CVSS, ZAP hay pháp luật. SLA thực tế phải được chủ hệ thống và đơn vị quản trị rủi ro phê duyệt, có thể nghiêm ngặt hơn vì hợp đồng, cơ quan quản lý hoặc hoạt động đang bị khai thác.*

Ở P0, **containment** có thể là vô hiệu hóa chức năng nguy hiểm, chặn đường truy cập, rotate secret hoặc thu hồi quyền, miễn là kiểm soát thực sự có hiệu lực và không tạo rủi ro khác. Containment **không nhất thiết là remediation vĩnh viễn**; vẫn cần ghi due date để sửa nguyên nhân và kiểm tra hồi quy.

### 6.3. Một chính sách tốt phải trả lời rõ

- Hạn được tính theo **giờ/ngày lịch** hay **giờ/ngày làm việc**?
- Dùng **múi giờ nào** và ngày lễ của khu vực nào?
- Điểm bắt đầu là **thời điểm phát hiện**, **xác minh**, hay **khi tiếp nhận rủi ro**?
- Với dấu hiệu khẩn cấp chưa xác minh, phải có phản ứng theo thời hạn nào?
- Cuối tuần, ngày nghỉ, giờ ngoài ca có tính không?
- Trong trạng thái chờ bên thứ ba, đồng hồ có tiếp tục chạy hay được phép tạm dừng?
- Ai có quyền thay deadline khi mức rủi ro thay đổi?
- Điều kiện nào xác nhận hoàn tất: merge, deploy, scan sạch hay retest và sign-off?
- Một ngoại lệ tạm thời có cần hết hạn và phê duyệt cấp cao không?

Nếu các điểm này không được ghi trong policy, hai nhóm sẽ tính “đúng hạn” khác nhau dù dùng cùng bảng ngày.

## 7. Quy tắc đồng hồ SLA và ngày đến hạn

### 7.1. Các thời điểm tối thiểu

```text
detected_at       = thời điểm hệ thống ghi nhận finding lần đầu
reported_at       = thời điểm tạo ticket/đưa vào hệ thống quản lý
triaged_at        = thời điểm có quyết định xác minh và mức rủi ro
accepted_at       = thời điểm owner xác nhận trách nhiệm
sla_start_at      = mốc tính SLA theo chính sách
due_at            = hạn đã tính cho tầng rủi ro/định nghĩa SLA
mitigated_at      = lúc kiểm soát tạm có hiệu lực và được xác minh
fixed_at          = lúc bản sửa đã triển khai trên phạm vi cần thiết
verified_at       = lúc retest được chấp thuận
closed_at         = lúc finding đóng theo quy trình
```

Một số trường hợp có thể cần `exception_approved_at`, `exception_expires_at`, `reopened_at` và `last_seen_at`. **Không ghi đè `detected_at` khi cùng finding xuất hiện lại**; giữ lịch sử audit để đo tuổi tồn đọng.

### 7.2. Ví dụ ngày lịch với múi giờ Việt Nam

Giả sử chính sách minh họa định nghĩa:

- P1 phải **được sửa và xác minh trong 7 ngày lịch** tính từ khi xác nhận finding.
- `triaged_at = 2026-12-07T09:00:00+07:00`.
- `sla_start_at = triaged_at`; không có ngoại lệ được chấp thuận.

Khi đó:

```text
SLA duration = 7 * 24 giờ
start        = 2026-12-07 09:00 (Asia/Ho_Chi_Minh)
due_at       = 2026-12-14 09:00 (Asia/Ho_Chi_Minh)
```

Nếu deployment và retest được xác nhận **2026-12-14 10:00**, finding **trễ 1 giờ** theo chính sách này. Nếu chỉ merge PR vào 2026-12-13 nhưng chưa deploy, vẫn chưa đạt điều kiện đóng.

### 7.3. Nếu dùng ngày làm việc

Giả sử P2 có mục tiêu **10 ngày làm việc** kể từ sáng thứ Hai 2026-12-07, với tuần làm việc thứ Hai–thứ Sáu và **không tính ngày lễ** để minh họa. Nếu đếm từ **ngày làm việc tiếp theo** sau ngày nhận:

```text
Ngày nhận:          thứ Hai 2026-12-07
Ngày làm việc 1:    thứ Ba 2026-12-08
...
Ngày làm việc 10:   thứ Hai 2026-12-21
```

Nếu tổ chức đếm ngày nhận là ngày 1, kết quả sẽ khác. Vì vậy phải quy định **inclusive/exclusive start**, giờ cutoff và lịch nghỉ. Các ngày trên chỉ là ví dụ tính; policy thực tế có thể có ngày lễ, timezone hoặc ca trực riêng.

### 7.4. Công thức báo cáo overdue

Với finding chưa đóng:

\[
\mathrm{overdueDuration} = \max(0,\mathrm{now}-\mathrm{dueAt})
\]

Với finding đã đóng đạt định nghĩa:

\[
\mathrm{remediationTime} = \mathrm{verifiedAt}-\mathrm{slaStartAt}
\]

Nếu có tạm dừng hợp lệ, tính theo quy tắc đã được phê duyệt và **vẫn lưu gross elapsed time** để không che tổng thời gian tài sản ở trạng thái rủi ro. Việc chuyển ticket sang `Waiting for vendor` không tự khiến đồng hồ đứng lại.

### 7.5. Không reset deadline để “cải thiện số liệu”

Không được tự làm mới SLA khi:

- Chuyển owner từ backend sang platform/SRE.
- Đổi công cụ từ Semgrep sang CodeQL hoặc ZAP cùng chứng minh lỗi.
- Chia một finding thành nhiều subtask mà lỗi gốc vẫn tồn tại.
- Mở PR mới thay cho PR thất bại.
- Tìm thấy lại cùng lỗi ở scan kế tiếp.
- Chuyển ticket sang sprint sau hoặc đổi label.

Nếu severity thay đổi do **bằng chứng mới**, lưu `original_due_at`, `revised_due_at`, lý do, người phê duyệt và thời điểm hiệu lực. Chính sách nên quy định rủi ro tăng được xử lý **sớm hơn**, không dùng phân loại lại vô căn cứ để kéo dài sự tồn tại của lỗi.

## 8. Giao đúng chủ sở hữu: ai sửa, ai chịu trách nhiệm, ai xác minh?

### 8.1. Các vai trò

| Vai trò | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Finding triager / AppSec** | Xác minh, chấm rủi ro, tư vấn cách sửa và retest | AppSec engineer |
| **Directly Responsible Individual (DRI)** | Lập kế hoạch và điều phối công việc sửa hằng ngày | Backend engineer phụ trách API |
| **Accountable owner** | Chịu trách nhiệm cuối về kết quả đúng hạn và các quyết định ưu tiên/nguồn lực | Engineering manager hoặc service owner |
| **Remediation contributors** | Thực hiện phần công việc phụ thuộc | SRE, frontend, database, platform |
| **Verifier** | Kiểm chứng bản sửa và bằng chứng đóng | AppSec/QA độc lập phù hợp chính sách |
| **Risk acceptance authority** | Chấp thuận ngoại lệ, kiểm soát bù trừ và hết hạn | Người/ủy ban được tổ chức trao quyền |
| **Incident response** | Xử lý khi có dấu hiệu khai thác thực tế | Security operations/on-call |

Một ticket có thể có **nhiều người góp sức nhưng chỉ nên có một DRI rõ ràng** tại một thời điểm. Người quản lý dịch vụ chịu accountability không vì thế nhất thiết là người trực tiếp sửa mã.

### 8.2. RACI mẫu

| Hoạt động | AppSec | DRI kỹ thuật | Service owner | Risk authority |
| --- | --- | --- | --- | --- |
| Xác minh finding | **R** | C | I | I |
| Chấm rủi ro và đề xuất priority | **R** | C | A/C | I |
| Gán DRI/due date | C | R | **A** | I |
| Thiết kế và triển khai bản sửa | C | **R** | **A** | I |
| Xác minh sửa | **R** | C | A | I |
| Chấp nhận ngoại lệ có thời hạn | C | C | R | **A** |
| Điều phối P0/incident | R theo chuyên môn | R theo dịch vụ | A theo tổ chức | Theo chính sách incident |

`R` = Responsible (thực hiện), `A` = Accountable (chịu trách nhiệm cuối), `C` = Consulted, `I` = Informed. Đây là **mẫu RACI**, không áp đặt tổ chức nào cũng phải dùng đúng bảng này; mục tiêu là tránh trường hợp “mọi người cùng sở hữu” thực chất thành “không ai chịu trách nhiệm”.

### 8.3. Cách chọn owner khi finding trải qua nhiều thành phần

Ví dụ lỗi TLS header ở reverse proxy do platform quản lý:

- **DRI:** kỹ sư platform sửa cấu hình.
- **Accountable owner:** service owner chịu tác động và cam kết đúng hạn.
- **AppSec:** xác minh policy, retest response từ bên ngoài.
- **SRE:** hỗ trợ rollout, kiểm tra instance drift.

Ví dụ BOLA trong `GET /api/reports/{id}`:

- **DRI:** backend engineer sở hữu Service/Repository.
- **Accountable owner:** team lead hoặc engineering manager của dịch vụ.
- **AppSec:** xác minh tài khoản A/B, đúng policy và test sau sửa.

Không tự giao mặc định **mọi** finding cho AppSec chỉ vì AppSec là người phát hiện. Bên **sở hữu code, cấu hình hoặc khả năng triển khai** phải được gắn trách nhiệm thực tế.

### 8.4. Khi owner chưa xác định

Ticket `unassigned` là rủi ro vận hành. Một quy tắc tốt:

1. Dùng service catalog/repo ownership/on-call map **nếu tổ chức có sẵn**.
2. Chỉ định người triage tạm thời và mốc giải quyết ownership.
3. Escalate tới service owner/engineering leader nếu không có DRI.
4. Không dừng đồng hồ SLA chỉ vì chưa tìm được người sửa.
5. Ghi mọi lần chuyển owner và lý do mà vẫn giữ timeline/due date.

Nếu tài sản đã bị bỏ rơi nhưng vẫn public, phải báo người chịu trách nhiệm vận hành hoặc quy trình quản trị rủi ro để giảm exposure; không đóng finding chỉ vì không biết đội sở hữu.

## 9. Mẫu ticket: đủ dữ liệu để chủ sở hữu có thể hành động

### 9.1. Các trường bắt buộc

| Nhóm | Trường | Mục đích |
| --- | --- | --- |
| Định danh | `finding_id`, `canonical_id`, `source_refs` | Liên kết scanner và trùng lặp |
| Bối cảnh | `service`, `asset`, `environment`, `commit` | Đúng nơi phải sửa |
| Rủi ro | `classification`, `risk_tier`, `impact`, `reachability` | Giải thích ưu tiên |
| Ownership | `dri`, `accountable_owner`, `verifier` | Có người thực hiện/kiểm chứng |
| Thời gian | `detected_at`, `triaged_at`, `sla_start_at`, `due_at` | Đo tuổi và quá hạn |
| Hành động | `remediation_plan`, `containment`, `dependencies` | Có kế hoạch thực tế |
| Kiểm chứng | `acceptance_criteria`, `test_refs`, `deployment` | Đóng bằng bằng chứng |
| Quản trị | `exception`, `risk_approval`, `history` | Audit thay đổi và ngoại lệ |

### 9.2. Ví dụ YAML ticket độc lập với hệ thống quản lý

```yaml
finding_id: "SEC-EXAMPLE-1207"
canonical_id: "SEC-EXAMPLE-1207"
sources:
  - type: "CodeQL"
    rule_id: "example-authorization-review"
    run_id: "codeql-run-042"
  - type: "DAST"
    tool: "ZAP"
    run_id: "zap-run-073"
asset:
  service: "learning-report-api-example"
  environment: "staging"
  repository: "learning-report-api"
  commit: "commit-under-test"
  endpoint: "GET /api/reports/{id}"
finding:
  category: "object-level authorization"
  classification: "confirmed"
  risk_tier: "P1"
  rationale: >-
    Student A can read report belonging to Student B
    in a controlled staging fixture; release exposure
    must be assessed before promotion.
ownership:
  dri: "backend-report-team-assignee"
  accountable_owner: "report-service-owner"
  verifier: "appsec-reviewer"
timeline:
  detected_at: "2026-12-07T08:45:00+07:00"
  triaged_at: "2026-12-07T09:00:00+07:00"
  sla_start_at: "2026-12-07T09:00:00+07:00"
  due_at: "2026-12-14T09:00:00+07:00"
  original_due_at: "2026-12-14T09:00:00+07:00"
remediation:
  plan: "Enforce ownership and tenant constraints in service/repository"
  containment: "Restrict exposure until remediation is verified"
  target_build: "next-approved-release"
acceptance:
  - "Student A cannot read Student B report"
  - "Student A can still read own report"
  - "Correct tenant and role checks run at service layer"
  - "Fix deployed to the affected environment"
  - "Authorized retest and regression tests pass"
status: "in_progress"
exception:
  approved: false
  expires_at: null
evidence:
  request_response: "redacted-evidence-reference"
  real_credentials_in_ticket: false
```

**Toàn bộ ví dụ là giả định.** Không gán `confirmed` hoặc `P1` cho một hệ thống thực nếu chưa có bằng chứng. Trường `due_at` phản ánh chính sách minh họa “7 ngày lịch kể từ triaged_at” và không có yêu cầu pháp lý/incident khẩn cấp thay thế.

### 9.3. Kết quả việc giao task phải kiểm chứng được

Một ticket chỉ ghi “fix security issue” là chưa đủ. DRI cần biết:

- **Đầu vào tái hiện an toàn:** test user, test object, endpoint, điều kiện.
- **Đường sửa:** mã/cấu hình/package nào, kiểm soát nào thiếu.
- **Hậu điều kiện:** dữ liệu người không có quyền không được lộ; header xuất hiện đúng; scan config không phát tán secret.
- **Điều kiện không bị hỏng:** người dùng đúng quyền vẫn truy cập chức năng; latency và nghiệp vụ ổn định.
- **Địa điểm xác minh:** commit, build, deployment và người xác nhận.

Đặt tiêu chí đóng trước khi sửa giúp tránh tranh luận “đã sửa vì PR merge” khi production vẫn chạy bản lỗi.

## 10. Khử trùng lặp và liên kết nhiều nguồn finding

Một lỗi có thể xuất hiện từ:

- Semgrep match pattern Java.
- CodeQL thấy cùng đường luồng dữ liệu.
- ZAP xác minh cùng API qua HTTP.
- Người kiểm thử thủ công ghi lại kịch bản phân quyền.
- CI scan đợt sau báo cùng rule với line number khác.

Nếu tạo năm ticket độc lập, có thể gây **năm hạn và năm owner cho một nguyên nhân**; thống kê backlog bị thổi phồng. Nhưng nếu gộp quá rộng, hai lỗi thực sự khác nhau có thể bị bỏ qua.

### 10.1. Điều kiện cân nhắc gộp

| Thuộc tính | Cần đối chiếu |
| --- | --- |
| Asset/service | Cùng dịch vụ, môi trường, đường deploy? |
| Root cause | Cùng hàm/policy/config gây lỗi? |
| Affected behavior | Cùng endpoint/operation/loại dữ liệu? |
| Remediation | Một thay đổi có loại bỏ được mọi đường lỗi không? |
| Verification | Có thể retest từng đường quan sát trong một plan không? |
| Timeline | Finding cũ đang mở hay đã xác minh rồi tái phát? |

**Không gộp chỉ vì cùng CWE hoặc cùng severity.** Hai API cùng bị BOLA nhưng thuộc các Service khác nhau thường cần owner, thay đổi và test riêng; ngược lại một lỗi library chung có thể ảnh hưởng nhiều service và cần một **initiative** chung với các **subtask triển khai riêng**.

### 10.2. Giữ hạn của finding gốc

Nếu ZAP phát hiện lại một finding CodeQL đã được xác nhận, thêm nguồn ZAP như **bằng chứng tăng confidence/impact**, không tự tạo deadline mới để làm “trẻ hóa” backlog. Nếu lỗi đã đóng rồi **tái xuất hiện ở bản phát hành mới**, lập liên kết regression/reopened, giữ record cũ và tính timeline mới theo policy về recurrence; không xóa lịch sử từng tồn tại.

### 10.3. Ví dụ khác nhau giữa “một root cause” và “hai root causes”

**Một root cause:** Controller và Service cùng dùng phương thức repository thiếu owner filter; CodeQL và ZAP nói về cùng endpoint và test A/B. Có thể một ticket canonical, hai nguồn evidence.

**Hai root causes:** endpoint detail thiếu owner filter **và** endpoint export dùng một SQL query riêng thiếu tenant filter. Dù cùng loại BOLA, nên có **hai đường remediation và hai test**; có thể liên kết trong một epic nếu cùng service.

## 11. Chọn biện pháp xử lý phù hợp với deadline

### 11.1. Ba lớp hành động

1. **Containment/mitigation khẩn cấp:** chặn truy cập nguy hiểm, thu hồi secret, vô hiệu hóa chức năng, ràng buộc mạng, giảm exposure.
2. **Remediation bền vững:** sửa validation/authorization, thay dependency, nâng thư viện, sửa cấu hình, thiết kế lại trust boundary hoặc loại bỏ chức năng nguy hiểm.
3. **Verification và phòng tái diễn:** positive/negative tests, SAST/DAST retest, xác minh build deploy, monitoring và owner ký nhận.

Ví dụ một lỗi SQL injection:

```java
// Anti-pattern minh họa: dữ liệu HTTP đi thẳng vào chuỗi SQL.
String sql = "SELECT * FROM reports WHERE owner = '" + owner + "'";
```

Biện pháp bền vững là **parameterized query**, kiểm tra authorization trên kết quả và test hồi quy:

```java
// Minh họa cách binding giá trị thay vì nối SQL.
PreparedStatement ps = connection.prepareStatement(
    "SELECT * FROM reports WHERE owner = ?"
);
ps.setString(1, owner);
```

WAF chặn một số request có thể giảm exposure **tạm thời**, nhưng không thay thế việc sửa truy vấn hoặc xác minh mọi đường input. Không đóng finding với trạng thái `fixed` chỉ vì WAF được thêm nếu policy yêu cầu sửa root cause.

### 11.2. Thời hạn của dependency vulnerability

SCA/dependency advisory (dù không nằm trong ba công cụ nêu trong module) có thể cung cấp bối cảnh bổ sung. Khi ưu tiên:

- Đúng package, phiên bản và dependency path có mặt trong **artifact runtime**?
- Có bản vá/vendor mitigation khả dụng không?
- Code vulnerable có reachable theo ứng dụng không?
- Có known exploitation hoặc exploit preconditions phù hợp không?
- Upgrade có breaking change và cần regression test nào?

Nếu chưa có bản vá, vẫn cần owner và thời hạn **giảm exposure/kiểm soát bù trừ**, ngoại lệ có hạn và kế hoạch thay thế; không nên đánh dấu finding “false positive” chỉ vì bản vá khó triển khai.

### 11.3. Khi remediation có phụ thuộc nhiều đội

Ví dụ header được CDN sinh, muốn sửa cần platform thay config và backend kiểm thử:

- Một **DRI** chịu điều phối.
- Phân rã task: cấu hình CDN, test edge, rollout, xác minh regression.
- Ghi dependency owner, mốc trung gian và rủi ro chậm.
- Escalate sớm khi milestone có khả năng trễ; không đợi qua due date mới thông báo.

Việc phụ thuộc đội khác là lý do **đưa vào kế hoạch**, không mặc nhiên là lý do reset SLA.

## 12. Ngoại lệ, chấp nhận rủi ro và kiểm soát bù trừ

### 12.1. Khi nào cần ngoại lệ?

Một lỗi đã xác nhận có thể không thể sửa trong thời hạn chuẩn do vendor chưa có bản vá, phải thay kiến trúc hoặc release nguy hiểm hơn việc tạm chấp nhận rủi ro. Khi đó tổ chức có thể xét **time-bound exception/risk acceptance** nếu thuộc thẩm quyền và phù hợp chính sách.

**Ngoại lệ không phải false positive.** Finding vẫn là lỗi, rủi ro vẫn tồn tại; chỉ có quyết định quản trị về cách xử lý và mốc tái xem xét.

### 12.2. Hồ sơ xin ngoại lệ cần gì?

| Trường | Ví dụ nội dung |
| --- | --- |
| Finding/asset | ID, service, environment, owner |
| Tác động | Dữ liệu hoặc chức năng có thể bị ảnh hưởng |
| Lý do không sửa đúng hạn | Vendor dependency, migration, risk of outage |
| Biện pháp bù trừ | Giảm exposure, feature restriction, logging/monitoring, authz |
| Bằng chứng kiểm soát | Test hoặc config cho thấy biện pháp đang có hiệu lực |
| Residual risk | Rủi ro còn lại sau mitigation |
| Người phê duyệt | Risk authority có thẩm quyền, không chỉ DRI tự ký |
| Hết hạn | Ngày/giờ hết hạn cụ thể và điều kiện thu hồi |
| Kế hoạch bền vững | Mốc bản vá, thử nghiệm, rollout và retest |
| Tái đánh giá | Khi threat intel thay đổi, exploit xảy ra hoặc control mất hiệu lực |

**Không tự động tạm dừng đồng hồ** khi gửi đơn xin ngoại lệ. Chỉ thay trạng thái SLA/decision sau khi **được người có thẩm quyền phê duyệt** theo quy trình; giữ bản ghi original deadline và lịch sử thay đổi.

### 12.3. Các ngoại lệ không nên dùng để che sự cố

Nếu có bằng chứng credential đang bị lạm dụng, dữ liệu cá nhân đã lộ hoặc một lỗ hổng đang bị khai thác, cần tuân theo quy trình **incident response** ngay cả khi đã có exception trong backlog. Quyết định chấp nhận rủi ro trước đây phải được tái đánh giá khi threat landscape thay đổi.

### 12.4. Kiểm soát bù trừ có thể thất bại

Ví dụ “API chỉ reachable qua VPN” không đủ nếu endpoint khác public qua gateway mới, hoặc tenant khác dùng chung service và có đường vào. “WAF block exploit” cần kiểm tra rule đang áp trên **đường request thực** và không chặn nhầm chức năng. Hãy gắn test/monitoring cho compensating controls và yêu cầu retest khi deploy cấu hình mới.

## 13. Escalation khi có nguy cơ quá hạn

Một SLA không có escalation dễ trở thành con số trang trí. Mẫu quy trình:

| Thời điểm/tín hiệu | Hành động mẫu |
| --- | --- |
| **Khi tạo confirmed P0/P1** | Nhắc DRI và service owner, xác nhận deadline, containment và người kiểm chứng |
| **Đến mốc triage** | Nếu chưa đủ thông tin, escalates người có quyền quyết định; không âm thầm gác lại |
| **Trước deadline theo ngưỡng chính sách** | Cập nhật tiến độ, blocker, ngày deploy, kế hoạch retest |
| **Đã quá hạn** | Thông báo accountable owner và risk governance, ghi lý do/ảnh hưởng |
| **Vượt hạn kéo dài hoặc risk tăng** | Xem xét giảm exposure, incident process hoặc ngoại lệ được phê duyệt |
| **Bản sửa thất bại khi retest** | Reopen/giữ trạng thái chưa hoàn tất, không coi PR mới là hoàn thành |

Đối với P0, escalation thường cần on-call/incident coordination tức thời, không đợi chu kỳ nhắc việc hằng tuần. Với P3, có thể dùng review theo sprint nhưng **vẫn phải biết người chịu trách nhiệm và tuổi tồn đọng**.

### 13.1. Cập nhật trạng thái có thể dùng ngay

Một bản cập nhật ngắn nên gồm:

```text
Finding: SEC-EXAMPLE-1207
Risk: P1 (confirmed BOLA, student report API)
DRI: backend-report-team-assignee
Accountable: report-service-owner
Due: 2026-12-14 09:00 +07:00
Current: remediation in review
Containment: temporary restriction verified in staging
Blocker: awaiting security regression test
Next milestone: deploy approved build + A/B retest
Risk of missing due: elevated
Decision requested: approve additional rollout resources
```

Không đưa token/request chứa dữ liệu cá nhân vào nội dung cập nhật. Link đến bằng chứng có quyền thay cho copy raw output của scanner.

## 14. CI/CD: biến thời hạn thành các quality gate có căn cứ

### 14.1. Phân biệt new finding, existing debt và finding đã fix

| Trường hợp | Chính sách CI/CD có thể áp dụng | Điều cần giữ |
| --- | --- | --- |
| PR tạo finding P0/P1 đã xác minh | Chặn merge hoặc yêu cầu phê duyệt bảo mật có căn cứ | Link finding, false-positive process và owner |
| P1 tồn tại từ trước, chưa quá hạn | Kế hoạch fix, theo dõi thời hạn, không chặn mọi commit không liên quan một cách mù quáng | Baseline và drift tracking |
| P1 đã quá hạn | Escalate và quality gate theo release policy | Audit nguyên nhân/exception |
| P2/P3 mới | Tạo ticket và due date theo policy; xét block tùy tác động | DRI, accepted risk, scheduled fix |
| Scanner/runner thất bại | Báo `scan_incomplete/tool_error` | Không biến “0 alerts” thành PASS |
| Finding suspected | Triage deadline riêng; chưa tự kết luận true positive | Người triage, dữ liệu cần bổ sung |
| Finding false positive đã chứng minh | Suppression có scope, lý do và thời hạn review | Không tắt rule toàn cục vô điều kiện |
| Finding đã sửa trong PR nhưng chưa deploy | `fixed_in_code`, chưa `verified_closed` | Deployment target và kế hoạch retest |

Policy gate có thể khác theo branch, service criticality, môi trường và mức rủi ro. Không nên để một rule pattern yếu tạo hàng loạt lỗi blocking; thay vào đó phân tách **tín hiệu review** và **confirmed security risk**.

### 14.2. Gắn deadline vào pipeline mà không bóp méo thực tế

Một pipeline mẫu có thể gồm:

```mermaid
flowchart TD
    A["PR / scheduled scan"] --> B["Semgrep / CodeQL / ZAP"]
    B --> C{"Scanner chạy hợp lệ?"}
    C -->|"Không"| D["Scan incomplete<br/>retry/escalate"]
    C -->|"Có"| E["Normalize + fingerprint + correlate"]
    E --> F["Triage confidence + asset risk"]
    F --> G["Owner + priority + deadline"]
    G --> H{"Policy gate?"}
    H -->|"Confirmed blocker"| I["Fail gate / require approved exception"]
    H -->|"Non-blocking tracked"| J["Ticket + SLA monitoring"]
    H -->|"FP có bằng chứng"| K["Scoped suppression + review"]
    I --> L["Fix + deploy + retest"]
    J --> L
    L --> M["Verified closure + metrics"]
```

**Không tự động triage mọi kết quả DAST thành confirmed**. Một rule ZAP có thể báo thiếu header trên response 302 login chứ không phải trang cần bảo vệ; cần xem coverage, route, browser behavior và tác động. Mặt khác, nếu test xác nhận học viên A đọc được báo cáo B trái quyền, không nên hạ priority chỉ vì không có CVSS.

### 14.3. Tách tiêu chí “scanner chạy thành công” khỏi “ứng dụng an toàn”

```text
execution_status       = completed | partial | canceled | tool_error
coverage_status        = sufficient | incomplete | blocked | unknown
finding_status         = confirmed | suspected | false_positive | ...
risk_tier              = P0 | P1 | P2 | P3 | informational
ownership_status       = assigned | unassigned | escalated
remediation_status     = open | in_progress | mitigated | fixed_in_code | ...
sla_status             = on_track | due_soon | overdue | approved_exception
security_gate_decision = pass_in_scope | fail | not_evaluated | exception
```

Một run `completed` có thể tìm thấy lỗi P0; một run `tool_error` có thể có báo cáo trống. **Không lấy exit code chung của một scanner làm thước đo riêng cho tất cả trường trên**, vì mã thoát của wrapper có thể biểu thị cảnh báo vượt ngưỡng chứ không chỉ lỗi công cụ.

### 14.4. Hạn không làm thay đổi tiêu chí sửa đúng

Nếu gần đến hạn P1, không nên cho phép một suppression trống lý do làm pipeline xanh rồi tự đóng finding. Chỉ được:

- Sửa có test và triển khai.
- Áp containment có bằng chứng, duy trì deadline remediation vĩnh viễn.
- Xin exception trong phạm vi và thẩm quyền nếu tổ chức cho phép.
- Triage lại trên bằng chứng mới có kiểm toán.

“Đổi severity để không bị quá hạn” và “tắt rule để giảm backlog” không phải biện pháp khắc phục bảo mật.

## 15. Định nghĩa hoàn tất: sửa, triển khai, xác minh và đóng

### 15.1. Các cột mốc khác nhau

| Trạng thái | Ý nghĩa | Chưa đủ để đóng nếu... |
| --- | --- | --- |
| `in_progress` | Đang phân tích/sửa | Chưa có thay đổi hoặc test |
| `fixed_in_code` | Mã/config đã thay, PR merged | Bản lỗi vẫn chạy ở deployment đích |
| `deployed` | Bản sửa đã triển khai | Chưa xác minh đúng build/route/role |
| `mitigated` | Kiểm soát giảm exposure đang có hiệu lực | Root cause còn tồn tại và policy yêu cầu sửa vĩnh viễn |
| `verified` | Retest + regression đáp ứng acceptance criteria | Có thể còn cần sign-off/audit theo quy trình |
| `closed` | Hoàn thành theo chính sách | Phải lưu version/time/evidence |
| `risk_accepted` | Chấp nhận rủi ro có thời hạn | Không đồng nghĩa fixed hoặc FP |

### 15.2. Ví dụ điều kiện đóng của từng loại lỗi

**BOLA/IDOR:**

- Với account A, tài nguyên của B **bị từ chối**.
- Với account B, tài nguyên của B **vẫn truy cập đúng**.
- Không có side effect trái quyền trong DB/event/cache.
- Các endpoint detail, list, export, bulk có liên quan đều được kiểm tra phù hợp.
- Bản sửa đã được triển khai và xác minh trên môi trường chịu ảnh hưởng.

**SQL injection:**

- Input không tin cậy được bind kiểu/parameter đúng ở vị trí cần thiết.
- CodeQL/Semgrep hoặc manual review cho thấy đường mã nguy hiểm đã được sửa.
- API/integration test xác nhận chức năng hợp lệ và các trường hợp input đặc biệt không thể thay đổi ý nghĩa truy vấn trái policy.
- Không lộ SQL error trong response.

**Lộ debug/stack trace:**

- Response public không chứa stack/class/path hoặc secret.
- Lỗi vẫn trả HTTP status đúng và request ID.
- Actuator/management endpoint nhạy cảm bị hạn chế theo network/authz.
- Retest qua proxy/edge ở build đã phát hành.

**CVE trên dependency:**

- Artifact runtime sử dụng phiên bản không bị ảnh hưởng hoặc mitigation vendor phù hợp.
- SBOM/dependency graph và test phù hợp xác nhận thay đổi đã có hiệu lực.
- Không kết luận chỉ bằng việc thay version trong một file mà không rebuild/deploy.

### 15.3. Không thể xác minh ngay vì DAST không tới route?

Nếu authenticated scan thất bại, không gắn `verified` chỉ vì SAST không còn alert. Có thể sử dụng **bằng chứng thay thế được phê duyệt** như integration test chạy cùng build, nhưng cần ghi giới hạn và kế hoạch test runtime. Không biến scan-incomplete thành false positive.

## 16. Chỉ số theo dõi SLA và backlog

### 16.1. Những chỉ số có ý nghĩa

| Chỉ số | Cách hiểu | Cảnh báo khi dùng sai |
| --- | --- | --- |
| **Open findings** | Số finding canonical chưa đóng | Duplicate làm số phình to |
| **Overdue open findings** | Finding mở có `now > due_at` | Không tính ticket thiếu due date như “on time” |
| **On-time closure rate** | Tỷ lệ finding đủ điều kiện được verified/closed trước hạn | Nếu chỉ tính ticket đã đóng sẽ bị survivorship bias |
| **Median/P90 remediation time** | Thời gian xử lý từ SLA start tới verified | Không trộn P0 và P3 thành một số gây hiểu nhầm |
| **Aging by risk tier** | Tuổi tồn đọng theo P0–P3 | Cần tính cả chưa đóng |
| **Unassigned backlog** | Finding chưa có DRI/accountable | Là rủi ro quản trị cần ưu tiên |
| **Exception exposure** | Số lượng/tuổi/giá trị rủi ro có ngoại lệ | Không tính exception là fixed |
| **Reopen/recurrence rate** | Lỗi quay lại sau khi đã đóng | Cần phân biệt regression và scan duplicate |
| **Coverage and scan health** | Các service/routes được scan đủ và tool hoạt động | `0 findings` có thể do scanner không chạy |

### 16.2. Công thức minh họa

Tại một thời điểm báo cáo `t`:

\[
\operatorname{overdueOpen}(t)
= \left|\{f \mid f \text{ còn mở và } t > dueAt(f)\}\right|
\]

Nếu cohort gồm các finding **đã đến hạn** tính tới `t`, có thể đo:

\[
\operatorname{onTimeRate}(t)
= \frac{\#\{\text{finding trong cohort đã verified đúng hạn}\}}
{\#\{\text{finding trong cohort đã đến hạn}\}}
\]

Công thức này khác “tỷ lệ đúng hạn trong số ticket đã đóng”. Tính theo cohort đã đến hạn giúp **không giấu finding quá hạn vẫn còn mở**. Cần định nghĩa rõ ngoại lệ, tài sản đã decommission, duplicate, risk accepted và việc sửa đã deploy nhưng chưa verified.

### 16.3. Ví dụ tính tỷ lệ

Giả sử kỳ báo cáo có 10 finding thuộc cohort đã đến hạn:

- 6 được verified trước hoặc đúng deadline.
- 2 verified sau deadline.
- 2 còn mở và đã overdue.

Khi đó:

```text
On-time rate của cohort = 6 / 10 = 60%
Overdue open              = 2
Late closed               = 2
```

Nếu chỉ tính 6/8 ticket đã đóng, sẽ ra 75% và **bỏ sót hai ticket quá hạn còn mở**. Đó là lý do cần định nghĩa mẫu số trước khi đưa lên dashboard.

### 16.4. Thống kê không được khuyến khích hành vi xấu

- Đội có nhiều scanner tốt có thể phát hiện nhiều finding hơn; số lượng thô chưa phản ánh chất lượng bảo mật kém hơn.
- Đóng ticket bằng false-positive nhầm lẫn hoặc suppression đại trà sẽ “đẹp số” nhưng không giảm exposure.
- Đặt lại `detected_at` khi đổi owner sẽ làm MTTR thấp giả.
- Chỉ đếm CVE và bỏ lỗi business logic làm thiếu góc nhìn.
- Chỉ đo số lỗi đã sửa mà không nhìn số lỗi **mới tạo ra** sẽ che tốc độ phát sinh.

Đánh giá cùng **mức rủi ro, coverage, hiệu quả retest và tác động nghiệp vụ** mới có ý nghĩa.

## 17. Case study: cùng một ngày, ba loại finding cần ba deadline

Giả sử vào **2026-12-07**, nhóm DevSecOps đánh giá dịch vụ học tập trong staging với kế hoạch release production.

### 17.1. Finding A – BOLA đã xác minh

- **Nguồn:** ZAP/API test có tài khoản A và B.
- **Bằng chứng:** A đọc được hồ sơ điểm thuộc B trong fixture, policy không cho phép.
- **Môi trường:** staging; đường API tương ứng dự kiến public sau release.
- **Rủi ro:** dữ liệu học viên, cần kiểm tra exposure trước release.
- **Đánh giá:** có thể xếp `P1` theo chính sách mẫu; nếu đã có exploit thực tế trên production thì phải nâng mức/đi theo incident.
- **DRI:** backend owner của API báo cáo.
- **Hành động:** kiểm tra owner/tenant tại Service/Repository; regression test positive/negative.
- **Due:** nếu `triaged_at=2026-12-07 09:00 +07:00` và P1 7 ngày lịch, `2026-12-14 09:00 +07:00`.
- **Gate:** không để tính năng lỗi được promote sang release theo policy, ngay cả khi chưa hết đồng hồ backlog.

**Bài học:** deadline khắc phục không đồng nghĩa được phép phát hành lỗi cho đến ngày đó. Release gate có thể chặt hơn SLA backlog.

### 17.2. Finding B – Cảnh báo SQL injection chưa xác minh

- **Nguồn:** Semgrep pattern đánh dấu chuỗi SQL được nối từ biến.
- **Tình trạng:** CodeQL query chưa chứng minh reachability và chưa có DAST request tới luồng này.
- **Phân loại:** `suspected / needs investigation`, không mặc định true positive.
- **Owner triage:** kỹ sư backend và AppSec với **mốc triage ngắn**, đặc biệt nếu route public.
- **Điều kiện nâng priority:** chứng minh input ngoài tin cậy tới SQL string thực sự chạy, không có parameter binding, impact.
- **Kết quả triage giả định:** code chỉ nằm trong test fixture chưa deploy hoặc đã binding ở helper; có thể `not_applicable`/FP **nếu có bằng chứng**.

**Bài học:** mốc xác minh riêng giúp không trì hoãn nguy cơ thật, đồng thời tránh phạt một đội bằng SLA confirmed lỗi mà công cụ mới chỉ dự đoán.

### 17.3. Finding C – Fingerprinting phiên bản qua header

- **Nguồn:** ZAP passive báo `Server: example-server/1.2.3` trên trang công khai.
- **Bằng chứng:** response header cuối đúng như scanner ghi nhận.
- **Tác động đã biết:** tiết lộ công nghệ/phiên bản; chưa có bằng chứng phần mềm có CVE phù hợp.
- **Đánh giá:** `P3` hoặc informational theo policy mẫu, cần kiểm tra quản lý vá lỗi riêng.
- **DRI:** platform team phụ trách reverse proxy.
- **Kế hoạch:** giảm banner khi phù hợp, xác minh response ở edge, duy trì patch management.
- **Due:** có thể theo chu kỳ hardening P3 90 ngày lịch nếu được phê duyệt.

**Bài học:** không đồng nhất fingerprinting và lỗ hổng thực thi mã; cũng không bỏ qua việc xác minh phần mềm có được cập nhật.

### 17.4. Bảng tổng hợp quyết định

| Finding | Confidence | Rủi ro mẫu | DRI | Hành động tiếp theo |
| --- | --- | --- | --- | --- |
| A – BOLA | Confirmed | P1, có thể tăng nếu production impact | Backend API | Chặn release theo policy, sửa authz, retest |
| B – Nối chuỗi SQL | Suspected | Triage khẩn theo exposure, chưa chốt | Backend + AppSec | Xác minh source→sink và runtime reachability |
| C – Server version banner | Confirmed observation | P3/Info khi impact thấp | Platform | Hardening + xác minh patch status |

Mọi mức ưu tiên trong case study là **giả định để giảng dạy**, không phải kết quả đánh giá một hệ thống thật.

## 18. Bài tập thực hành có đáp án

### Bài 1 – Tính hạn và trạng thái quá hạn

Chính sách mẫu quy định `P2 = 30 ngày lịch` từ `triaged_at`. Finding được triage lúc **2026-12-07 15:00 +07:00**. Khi nào đến hạn? Nếu verified lúc **2027-01-07 15:00 +07:00** thì có đúng hạn không?

**Đáp án:** hạn là **2027-01-06 15:00 +07:00** vì tháng 12 có 31 ngày và cộng 30 × 24 giờ từ ngày 7/12 tới ngày 6/1. Verified 2027-01-07 lúc 15:00 là **trễ 1 ngày**. Nếu policy tính ngày làm việc thì cần lịch làm việc và quy tắc đếm khác.

### Bài 2 – Đổi owner có đổi deadline?

Backend nhận finding P1, sau đó phát hiện lỗi do gateway và chuyển cho Platform. Deadline ban đầu còn 2 ngày.

**Đáp án:** Không tự động đổi deadline. Ghi lịch sử chuyển, DRI mới, người accountable và mốc thực tế; nếu không thể đúng hạn, escalate và xử lý ngoại lệ/containment theo quy trình, giữ original due date.

### Bài 3 – PR đã merge nhưng ZAP vẫn tái hiện

Đội dev merge thay đổi, đóng ticket `fixed`. ZAP staging vẫn cho user A đọc được tài nguyên B.

**Đáp án:** Chưa đạt tiêu chí đóng. Kiểm tra bản deploy có đúng commit, các API khác dùng cùng policy, cache/tenant/fixture và cách retest. Giữ/reopen finding cùng audit history; không tạo ID mới để reset SLA.

### Bài 4 – Scanner High nhưng chưa tới được route

CodeQL báo High trong Java, còn ZAP chỉ nhận `302` về login. Có thể hạ xuống P3 vì “DAST không tìm thấy” không?

**Đáp án:** Không. ZAP có **coverage/authentication gap**. Cần kiểm tra source→sink, đúng build, route/role và điều kiện thực thi. Khi chưa rõ, gắn người triage cùng deadline phù hợp; rủi ro cao có thể yêu cầu containment thận trọng.

### Bài 5 – Vendor chưa có bản vá

Một CVE có liên quan đúng dependency runtime, exploit preconditions đáng lo ngại, vendor chưa phát hành bản vá. DRI muốn đóng `false_positive`.

**Đáp án:** Không được gọi FP vì khó sửa. Xem xét exposure, vô hiệu hóa chức năng, network isolation hoặc vendor mitigation; lưu kế hoạch nâng cấp và xin **ngoại lệ có thời hạn** nếu policy cho phép. Theo dõi threat intel và tái đánh giá thường xuyên.

### Bài 6 – Chọn mẫu số đúng

Có 12 finding đã đến hạn: 7 verified đúng hạn, 3 verified trễ, 2 còn mở quá hạn. Tỷ lệ đúng hạn là bao nhiêu?

**Đáp án:** `7 / 12 ≈ 58,3%` theo cohort đã đến hạn. Không dùng `7 / 10 = 70%` vì hai finding quá hạn còn mở vẫn thuộc cohort.

### Bài 7 – Hai scanner, một finding

Semgrep và CodeQL cùng báo một đường mã injection; ZAP xác minh chính endpoint đó. Nên tạo ba ticket?

**Đáp án:** Nếu cùng root cause và cùng remediation, tạo/giữ **một canonical finding** kèm ba nguồn bằng chứng, một deadline, một DRI. Nếu ZAP chỉ ra endpoint khác có root cause độc lập, cần ticket riêng hoặc subtask có owner/acceptance criteria riêng.

### Bài 8 – Containment có phải hoàn tất?

SRE tạm chặn endpoint ngoài Internet, nhưng code lỗi vẫn có thể truy cập từ mạng nội bộ; bản vá chưa deploy.

**Đáp án:** Ghi `mitigated` với bằng chứng test đường vào đang chặn và rủi ro còn lại; **chưa `verified_fixed`** nếu policy yêu cầu loại bỏ root cause. Giữ due date remediation và theo dõi hiệu lực containment.

## 19. Các sai lầm vận hành thường gặp

| Anti-pattern | Hậu quả | Thay bằng |
| --- | --- | --- |
| “Critical của scanner = P0” không xem ngữ cảnh | Lãng phí năng lực hoặc ưu tiên sai | Risk review có bằng chứng và override |
| Chưa xác minh đã chốt deadline dài | Có thể bỏ lỡ lỗi đang khai thác | Mốc triage ngắn + response thận trọng |
| Ticket không DRI | Không ai chủ động sửa | Một DRI và một accountable owner |
| Deadline là “sprint sau” | Không đo được overdue | Timestamp, múi giờ và quy tắc lịch rõ |
| Reset SLA khi đổi owner/scan lại | Số liệu đẹp giả, rủi ro tồn đọng | Giữ original due date và audit history |
| Merge PR là closed | Production có thể vẫn lỗi | Deploy + retest + sign-off |
| Đánh dấu FP để giảm backlog | Lỗ hổng thật bị mất dấu | Evidence, reviewer và scoped suppression |
| Suppress toàn bộ rule Semgrep/CodeQL | Bỏ sót lỗi mới | Suppression hẹp, lý do, thời hạn review |
| WAF được thêm thì đóng “fixed” | Root cause còn nguy hiểm | Track mitigation và remediation riêng |
| SLA thiếu ngoại lệ có hạn | Risk acceptance vô thời hạn | Thẩm quyền, expiry và tái đánh giá |
| Chỉ đo ticket đã đóng | Giấu quá hạn còn mở | Cohort đã đến hạn + backlog aging |
| ZAP “0 alerts” khi auth thất bại | False assurance | Execution/coverage gate trước security gate |
| Dùng dữ liệu thật trong evidence | Tăng phạm vi rò rỉ | Test fixture, masking, quyền artifact |

## 20. Checklist thực hành trước khi duyệt SLA khắc phục

- [ ] Finding gắn đúng service, asset, commit/build, môi trường và nguồn công cụ.
- [ ] Đã xem coverage của Semgrep/CodeQL/ZAP; không coi scan incomplete là không có lỗi.
- [ ] Có kết luận `confirmed / suspected / false_positive / not_applicable / coverage_gap` với bằng chứng.
- [ ] Rủi ro được đánh giá qua exposure, exploitability, impact, asset criticality và controls hiện có.
- [ ] Có xem CVSS/EPSS/KEV/advisory khi phù hợp mà không đánh đồng chúng với SLA.
- [ ] Có tầng priority theo policy tổ chức, ghi rõ override và người phê duyệt.
- [ ] Có DRI **cụ thể**, accountable owner và verifier; không để `unassigned` tồn đọng.
- [ ] SLA định nghĩa rõ **mốc bắt đầu, ngày lịch/làm việc, timezone, cutoff và ngày kết thúc**.
- [ ] Có mốc triage cho suspected finding; P0/incident có cơ chế hành động ngay.
- [ ] Có containment riêng khi phải giảm rủi ro trước khi sửa bền vững.
- [ ] Due date tồn tại dưới dạng timestamp, không chỉ chữ “ASAP” hoặc “next sprint”.
- [ ] Khi đổi owner/risk tier, original deadline và audit history không bị xóa.
- [ ] Finding trùng được liên kết bằng canonical ID; không gộp các root cause độc lập một cách tùy tiện.
- [ ] Kế hoạch remediation mô tả nguyên nhân, biện pháp sửa, dependency, milestone và phương án rollback.
- [ ] Exception phải có thẩm quyền phê duyệt, biện pháp bù trừ, residual risk và ngày hết hạn.
- [ ] Có escalation trước và sau hạn; blocker được báo sớm, không đợi overdue mới xử lý.
- [ ] CI/CD phân biệt security findings, scan/tool error, coverage incomplete và false-positive suppression.
- [ ] Không đóng `fixed` chỉ vì PR merged; phải kiểm tra artifact deploy và retest theo acceptance criteria.
- [ ] Test sau sửa gồm ca đúng quyền/hợp lệ và ca trái quyền/input xấu, kiểm tra hậu điều kiện.
- [ ] Dashboard hiển thị số overdue mở, tuổi backlog, đúng hạn theo cohort, recurrence và exception.
- [ ] Mọi report/ticket đã khử token, secret, cookie và dữ liệu cá nhân khỏi bằng chứng chia sẻ.
- [ ] Chủ sản phẩm, service owner và AppSec hiểu rõ hạn SLA không phải giấy phép phát hành lỗi trước thời hạn.

**Ghi nhớ:** Ưu tiên bảo mật không kết thúc ở việc dán nhãn `Critical/High/Medium/Low`. Một finding chỉ có thể được quản lý khi **được xác minh đúng phạm vi, xếp rủi ro theo ngữ cảnh, gán người thực sự có khả năng sửa, đặt hạn theo quy tắc minh bạch và đóng bằng bằng chứng triển khai/kiểm chứng**. SAST giúp tìm đường mã, DAST xác minh hành vi thực tế, còn quy trình ownership–SLA–CI/CD bảo đảm phát hiện không biến thành tồn đọng vô thời hạn.
