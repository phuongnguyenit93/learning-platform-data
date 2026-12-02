# Xử lý khi nhà cung cấp bị sự cố

> **Chương:** Bên xử lý và bên thứ ba  
> **Phạm vi:** Phát hiện, xác minh, ngăn chặn, đánh giá tác động đến dữ liệu cá nhân, phối hợp nghĩa vụ và khôi phục khi **nhà cung cấp, bên xử lý dữ liệu hoặc nhà thầu phụ** gặp sự cố. Bài học liên hệ quản lý bên thứ ba với giới hạn mục đích, tối thiểu hóa, minh bạch, quyền chủ thể, Privacy by Design/Default, lưu giữ, xóa dữ liệu và đánh giá rủi ro quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **sự cố dịch vụ**, **sự cố an ninh**, **sự cố liên quan dữ liệu cá nhân** và **vi phạm dữ liệu cá nhân theo luật áp dụng**, không vội kết luận chỉ từ tiêu đề thông báo của vendor.
2. Xác định **chuỗi trách nhiệm** giữa tổ chức, nhà cung cấp trực tiếp, processor, controller độc lập, joint arrangement và subprocessor theo hoạt động và pháp luật liên quan.
3. Điều phối vòng đời xử lý: **phát hiện → tiếp nhận → xác thực → khoanh vùng → đánh giá dữ liệu/chủ thể → xem nghĩa vụ → ứng phó → khôi phục → xác minh → học lại**.
4. Lập **hồ sơ sự cố có bằng chứng**: thời gian, nguồn báo tin, hệ thống, mục đích, loại dữ liệu, bản ghi/chủ thể, quốc gia, nhà thầu phụ, ảnh hưởng tới tính bí mật, toàn vẹn, sẵn sàng và rủi ro quyền riêng tư.
5. Thiết kế hành động containment **đúng phạm vi** như ngừng API/SDK/đồng bộ, thu hồi token, khóa export, tạm dừng vendor, cô lập queue mà vẫn bảo vệ dịch vụ thiết yếu có điều kiện độc lập.
6. Phân biệt thông báo của vendor cho tổ chức với quyết định/thực hiện thông báo **cơ quan có thẩm quyền hoặc cá nhân** theo vai trò và luật áp dụng; không tự đặt một deadline chung cho mọi trường hợp.
7. Thực hiện kiểm tra **thỏa thuận xử lý, SLA/notification clause, incident contacts, hợp đồng nhà thầu phụ, điều kiện chuyển dữ liệu và bảo đảm xóa/khôi phục**.
8. Xây dựng playbook, registry, bảng quyết định, kiểm soát Java/Spring Boot, PostgreSQL và JUnit để hỗ trợ phản ứng có thể kiểm toán.
9. Tổ chức tabletop exercise, xác minh kết quả phục hồi, thực hiện quyền chủ thể và ngăn nhà cung cấp bị sự cố làm **lộ, dùng tiếp hoặc tái xuất dữ liệu** ngoài mục đích.
10. Giải thích vì sao **nhà cung cấp có hợp đồng, có chứng nhận hoặc có SLA** không làm tổ chức mất đi trách nhiệm cần thực hiện đối với dữ liệu cá nhân.

## 1. Tình huống mở đầu: nhà cung cấp email báo bị xâm nhập

Một nền tảng học tập dùng nhà cung cấp gửi email để chuyển mã xác nhận và thông báo khóa học. Vào một buổi sáng, vendor gửi thông báo:

> “Chúng tôi phát hiện hoạt động bất thường trong môi trường hỗ trợ kỹ thuật. Đang điều tra và chưa xác định phạm vi khách hàng bị ảnh hưởng.”

Nhóm kỹ thuật có ba phản ứng khác nhau:

- **Nhóm A:** “Vendor có chứng chỉ bảo mật, chắc không ảnh hưởng; cứ chạy tiếp.”
- **Nhóm B:** “Đã bị hack thì 100% email học viên bị lộ; phải thông báo ngay cho tất cả.”
- **Nhóm C:** “Dừng mọi tích hợp, bao gồm cả email xác thực bắt buộc, rồi chờ kết luận.”

Cả ba cách đều thiếu một bước thiết yếu: **xác minh thực tế và đánh giá có cấu trúc**.

Câu hỏi cần làm rõ:

- Tổ chức có dùng **dịch vụ, tenant, môi trường hoặc phiên bản bị ảnh hưởng** không?
- Vendor chỉ thấy đăng nhập bất thường, hay đã có truy cập tới **dữ liệu của khách hàng**?
- Vendor nhận và giữ những trường nào: email, tên, token, nội dung thư, IP, log, dữ liệu đính kèm?
- Có dấu hiệu **truy cập, sao chép, sửa, xóa hoặc ngừng khả dụng** của dữ liệu cá nhân không?
- API key, webhook secret, OAuth token hoặc kênh hỗ trợ từ xa có bị ảnh hưởng không?
- Có tác động tới **học viên**, kể cả khi không chứng minh được exfiltration?
- Cơ chế dự phòng nào đã được phê duyệt và có thể dùng mà **không tự chia sẻ dữ liệu sang vendor mới**?
- Nghĩa vụ phản ứng/thông báo được xác định theo luật, vai trò và thời điểm nào?

**Mục đích của quy trình không phải chọn giữa hoảng loạn và bỏ qua.** Mục đích là **hành động nhanh trên phần đã biết**, kiểm soát rủi ro chưa biết, ghi nhận giả định, bổ sung bằng chứng và điều chỉnh quyết định khi thông tin mới xuất hiện.

### 1.1. Không lẫn thông báo sơ bộ với kết luận cuối

Một câu “no evidence of data exfiltration” có nghĩa **chưa có bằng chứng được tìm thấy** theo phạm vi kiểm tra, không nhất thiết chứng minh không có truy cập hoặc không có rủi ro. Ngược lại, câu “security incident” không tự chứng minh dữ liệu cá nhân đã bị tiết lộ.

Tổ chức cần phân biệt:

- **Fact:** đã xác minh bằng nguồn/bằng chứng đủ tin cậy.
- **Vendor claim:** nhà cung cấp báo, cần kiểm tra phạm vi và độ tin cậy.
- **Hypothesis:** giả thuyết để điều tra, chưa coi là sự thật.
- **Unknown:** thông tin còn thiếu; có owner và hạn kiểm tra nội bộ.
- **Decision:** hành động được chọn trên cơ sở những gì đã biết lúc đó.

Dòng thời gian phải giữ các phiên bản quyết định, không sửa lịch sử để làm như thể đã biết kết quả từ đầu.

## 2. Phân loại sự cố: không phải outage nào cũng là breach

| Loại tình huống | Ví dụ | Cần xem gì? |
| --- | --- | --- |
| **Sự cố sẵn sàng dịch vụ** | Email API ngừng hoạt động | Có ảnh hưởng đến khả năng truy cập/sử dụng dữ liệu hoặc quyền của cá nhân không? |
| **Sự cố bảo mật** | Credential vendor bị lộ, truy cập trái phép | Quyền nào bị chiếm, dữ liệu/hệ thống nào có thể tiếp cận? |
| **Lộ bí mật thông tin** | Xuất file nhầm khách hàng, log công khai | Những trường nào được xem/tải và bởi ai? |
| **Sai lệch tính toàn vẹn** | Vendor sửa điểm/trạng thái học sai | Quyết định, quyền hoặc dịch vụ nào bị ảnh hưởng? |
| **Mất hoặc phá hủy dữ liệu** | Ransomware làm dữ liệu không thể phục hồi | Có mất tính sẵn sàng hoặc mất dữ liệu cá nhân trong phạm vi luật không? |
| **Sử dụng ngoài mục đích** | Vendor dùng ticket để huấn luyện AI trái phạm vi | Mục đích/điều kiện xử lý và người nhận thực tế |
| **Subprocessor incident** | Nhà thầu phụ của vendor bị xâm nhập | Dữ liệu nào đi qua chuỗi xử lý tiếp? |
| **Sự cố nghi ngờ** | Bất thường chưa kiểm chứng | Containment và evidence cần thu trước khi kết luận |

**Confidentiality, integrity và availability** đều có thể tác động đến dữ liệu cá nhân. Một sự cố mã hóa tống tiền không nhất thiết có bằng chứng dữ liệu bị tải ra, nhưng mất khả năng truy cập hồ sơ có thể gây thiệt hại đáng kể cho cá nhân và nghĩa vụ cung cấp dịch vụ.

### 2.1. Sự cố an ninh khác đánh giá privacy

Một sự cố có thể không làm dữ liệu rời hệ thống nhưng khiến hồ sơ bệnh nhân sai, học viên mất bằng chứng hoàn thành hoặc người dùng không truy cập được dữ liệu để thực hiện quyền.

Ngược lại, một việc chia sẻ dữ liệu **đúng cơ chế truy cập kỹ thuật** nhưng cho mục đích mới không được phép có thể tạo privacy incident dù không có exploit.

Vì vậy phải phối hợp **Security Incident Response** và **Privacy Incident Response**, không giao toàn bộ việc ra quyết định quyền riêng tư chỉ cho công cụ SIEM.

### 2.2. Không tự gắn nhãn pháp lý

“Personal data breach” và nghĩa vụ thông báo có định nghĩa, ngưỡng và ngoại lệ theo **pháp luật áp dụng**. Ví dụ một số khung luật quy định vai trò và mốc thông báo cụ thể; không áp dụng chung một mốc cho mọi nhà cung cấp, quốc gia hoặc ngành.

Bài học hướng dẫn **quy trình xác minh và điều phối**, không đưa ra ý kiến pháp lý cho một vụ việc thực tế. Legal/Privacy cần kiểm tra quy định đang có hiệu lực tại nơi liên quan.

## 3. Ai là bên xử lý, ai chịu trách nhiệm khi vendor gặp sự cố?

Tên gọi trong hợp đồng mua sắm không tự quyết định vai trò.

- **Tổ chức quyết định mục đích xử lý:** có thể có nghĩa vụ quản trị, bảo vệ và phản ứng đối với hoạt động do mình quyết định, tùy khung luật.
- **Processor/bên xử lý theo chỉ dẫn:** thực hiện xử lý trong phạm vi quan hệ, thường có nghĩa vụ hỗ trợ, bảo mật và thông báo bên giao xử lý theo luật/hợp đồng liên quan.
- **Controller độc lập:** có thể tự quyết định mục đích riêng trong một hoạt động, nên cần phân tích nghĩa vụ riêng của họ.
- **Joint arrangement:** nếu các bên thực sự cùng quyết định các yếu tố được luật liên quan định nghĩa, trách nhiệm cần được xác định theo thực tế và thỏa thuận phù hợp.
- **Subprocessor:** bên xử lý tiếp mà vendor sử dụng, có thể nắm một phần dữ liệu hoặc cung cấp dịch vụ hỗ trợ.
- **Nhân viên và nhà thầu có quyền truy cập:** cần giới hạn theo nhiệm vụ; không suy họ là “third party” theo mọi luật chỉ vì có tài khoản.

Một doanh nghiệp SaaS có thể là processor ở luồng gửi thư, nhưng có vai trò khác đối với một mục đích phân tích riêng. **Đánh giá theo hoạt động bị sự cố**, không chỉ theo nhãn toàn công ty.

### 3.1. Sơ đồ trách nhiệm và luồng dữ liệu

```mermaid
flowchart TD
    LEARNER[Học viên / chủ thể] --> PLATFORM[Nền tảng học tập]
    PLATFORM --> VENDOR[Nhà cung cấp email trực tiếp]
    VENDOR --> SUB[Subprocessor / hạ tầng gửi thư]
    VENDOR --> SUPPORT[Hệ thống hỗ trợ vendor]
    PLATFORM --> INTERNAL[Security + Privacy + Legal + Data Owner]
    VENDOR -.-> ALERT[Thông báo sự cố và bằng chứng]
    SUB -.-> ALERT
    ALERT --> INTERNAL
    INTERNAL --> TRIAGE{Đánh giá dữ liệu và tác động}
    TRIAGE --> CONTAIN[Containment & recovery]
    TRIAGE --> NOTIFY[Quyết định thông báo theo luật]
    TRIAGE --> RIGHTS[Rights & vendor coordination]
    CONTAIN --> VERIFY[Kiểm chứng khôi phục, đóng sự cố]
```

Sơ đồ là **một tình huống giả định**, không khẳng định mọi vendor có đúng cấu trúc nhà thầu phụ trên. Phải kiểm chứng data flow thực tế, kể cả log, backup, remote access và hệ thống hỗ trợ.

### 3.2. Trách nhiệm không biến mất khi ký hợp đồng

Hợp đồng có thể phân bổ trách nhiệm vận hành, kiểm tra, hỗ trợ, indemnity hoặc thông báo. Tuy nhiên một câu “vendor chịu hoàn toàn trách nhiệm” không tự xóa các nghĩa vụ của tổ chức theo luật áp dụng hoặc trách nhiệm với chủ thể.

**Hợp đồng là một công cụ quản trị; bằng chứng hệ thống và đánh giá pháp lý vẫn cần thiết.**

## 4. Chuẩn bị trước sự cố: điều kiện của một phản ứng hiệu quả

Nếu đến lúc vendor báo sự cố mới đi tìm tên vendor, contract, DPO/contact hoặc nơi lưu dữ liệu thì thời gian xử lý dễ bị kéo dài.

Trước khi có sự cố, nên duy trì:

| Tài sản chuẩn bị | Nội dung tối thiểu |
| --- | --- |
| **Vendor register** | Pháp nhân, owner, dịch vụ, contact khẩn, status, hợp đồng |
| **Processing/data-flow inventory** | Dữ liệu, purpose, chủ thể, hệ thống nguồn, recipient, vùng xử lý |
| **Subprocessor map** | Bên xử lý tiếp và luồng dữ liệu, trigger thay đổi |
| **Access & secrets inventory** | Tài khoản, OAuth grants, API key, webhook, VPN, remote access |
| **Retention & deletion map** | Dữ liệu chính, logs, cache, backup, thời hạn, quyền |
| **Incident communication tree** | Security, Privacy, Legal, Product, Vendor Owner, lãnh đạo, truyền thông |
| **Notification decision playbook** | Ai kiểm tra luật, ai ra quyết định và ai gửi thông báo |
| **Service dependency map** | Dịch vụ nào phụ thuộc vendor, phương án fallback đã được review |
| **Evidence collection plan** | Log có thể lấy, nơi lưu an toàn, hash, chain of custody |
| **Vendor exercise/review** | Kịch bản tabletop, kiểm thử thu hồi token và failover |

Các tài sản này **không tự là bằng chứng tuân thủ đầy đủ**. Phải kiểm tra chúng phản ánh hệ thống đang chạy, không chỉ giấy tờ phiên bản cũ.

### 4.1. Điều khoản incident cần được rà soát trước khi ký

Theo vai trò và luật áp dụng, thỏa thuận/vendor addendum có thể cần:

1. Kênh liên hệ khẩn cấp và người chịu trách nhiệm.
2. Những loại sự cố phải báo và **thời điểm bắt đầu nghĩa vụ báo** theo điều kiện thực tế.
3. Nội dung thông báo ban đầu và lịch cập nhật.
4. Hỗ trợ truy xuất log, phân tích phạm vi, forensic và giảm rủi ro.
5. Bảo toàn bằng chứng có kiểm soát và bảo mật dữ liệu.
6. Hỗ trợ đánh giá/nghĩa vụ thông báo cơ quan hoặc cá nhân.
7. Nghĩa vụ của subprocessor và chuỗi thông tin đi lên.
8. Cách phối hợp containment, khôi phục, kiểm tra an toàn, quyền truy cập.
9. Hành động xóa/trả dữ liệu, bản sao và quyền khi chấm dứt.
10. Trách nhiệm khi thay địa bàn, vai trò, mục đích hoặc phát sinh bên nhận mới.
11. Cơ chế kiểm tra và nhận bằng chứng phù hợp; giới hạn chia sẻ forensic report nhạy cảm.
12. Điều kiện kết thúc sự cố, RCA, remediation và theo dõi.

**Không bịa SLA pháp lý chung.** Hợp đồng có thể đặt thời hạn tác nghiệp nghiêm hơn hoặc khác luật; phải đánh giá đồng thời **mốc theo luật, mốc theo hợp đồng và mốc nội bộ**, không dùng mốc chậm hơn để trì hoãn nghĩa vụ sớm hơn nếu thực sự áp dụng.

## 5. Vòng đời xử lý sự cố nhà cung cấp

```mermaid
flowchart TD
    DETECT[Phát hiện/thông báo vendor] --> REGISTER[Ghi nhận incident & xác thực nguồn tin]
    REGISTER --> TRIAGE[Khoanh dịch vụ, hệ thống, dữ liệu và thời gian]
    TRIAGE --> DECIDE{Có nguy cơ hiện hành cần containment?}
    DECIDE -->|Có| CONTAIN[Giới hạn luồng, token, SDK, quyền]
    DECIDE -->|Chưa rõ| MONITOR[Điều tra có kiểm soát & theo dõi]
    CONTAIN --> ASSESS[Đánh giá CIA, privacy harms, subject impact]
    MONITOR --> ASSESS
    ASSESS --> LEGAL[Review luật, vai trò và quyết định thông báo]
    LEGAL --> COORD[Phối hợp vendor, subprocessor, subjects/authority khi cần]
    COORD --> REMEDIATE[Khắc phục và khôi phục theo tiêu chí]
    REMEDIATE --> VALIDATE[Kiểm chứng dữ liệu, quyền, token, jobs và vendor evidence]
    VALIDATE --> GATE{Đủ điều kiện đóng hoặc bật lại?}
    GATE -->|Chưa| REMEDIATE
    GATE -->|Đủ| CLOSE[Đóng phần việc có bằng chứng]
    CLOSE --> LEARN[RCA, CAPA, contract & risk review]
```

Các bước có thể **diễn ra song song**. Ví dụ containment không nhất thiết chờ vendor kết luận hết phạm vi, nhưng thông báo đối ngoại cần bảo đảm **đúng sự thật và đúng nghĩa vụ**. Một kết luận mới có thể khiến phải mở lại đánh giá đã đưa ra trước đó.

### 5.1. Các mốc thời gian phải được ghi riêng

- **Event time:** lúc sự kiện thật xảy ra, có thể chưa xác định.
- **Vendor discovery time:** khi vendor phát hiện.
- **Vendor knowledge/assessment time:** thời điểm vendor có thông tin theo yêu cầu pháp luật/hợp đồng nếu có.
- **Vendor notification time:** vendor gửi và bên mình nhận.
- **Organization discovery/knowledge time:** theo khung áp dụng và dữ kiện có thể chứng minh.
- **Containment action time:** khi quyền/luồng thực sự bị hạn chế.
- **Legal decision time:** lúc có kết luận thông báo hoặc quyết định chưa đủ thông tin.
- **Recovery validation time:** lúc đã kiểm tra phục hồi.
- **Closure time:** khi các nghĩa vụ theo dõi và khắc phục được xử lý hoặc được phân công tiếp.

Không “điều chỉnh” thời gian đầu chỉ vì vendor cập nhật bản thông báo sau; giữ lịch sử và nguồn của mỗi timestamp.

## 6. Tiếp nhận thông báo: xác thực nguồn trước khi hành động nguy hiểm

Một email với tiêu đề “URGENT: Vendor breached, click here” có thể là **phishing** lợi dụng sự cố thật.

Các bước thực hành:

1. Ghi lại nội dung, người nhận, thời điểm và kênh.
2. Kiểm tra domain, chữ ký, ticket và người liên hệ qua **kênh đã biết trước**.
3. Không nhập password hoặc tải tool mới theo một link không xác minh.
4. Kiểm tra incident advisory/status chính thức khi có quyền tiếp cận.
5. Liên hệ vendor qua account manager/security contact đã có trong registry.
6. Xác minh phạm vi tenant, dịch vụ, khu vực và loại dữ liệu trước khi kết luận.
7. Không gửi thêm danh sách dữ liệu chủ thể cho email đáng ngờ để “xác nhận ảnh hưởng”.
8. Ghi `source_verified` và phương pháp xác minh; nguồn chưa xác minh vẫn có thể kích hoạt **cảnh giác/giới hạn tạm** theo rủi ro.

### 6.1. Khi thông báo rất ít thông tin

Vendor có thể chỉ biết “có dấu hiệu bất thường”. Đội phản ứng cần **mở investigation**, gán severity sơ bộ và đặt câu hỏi có cấu trúc.

Không nên chờ báo cáo cuối mới bảo vệ token có nguy cơ bị lộ. Nhưng cũng không tuyên bố tất cả dữ liệu cá nhân đã bị đánh cắp chỉ vì có advisory chung.

## 7. Bộ câu hỏi cần gửi nhà cung cấp

| Câu hỏi | Vì sao cần |
| --- | --- |
| Sự cố bắt đầu/phát hiện/ngăn chặn khi nào, theo timezone nào? | Tái dựng timeline và đánh giá nghĩa vụ |
| Dịch vụ, tenant, environment, region nào bị ảnh hưởng? | Phân biệt ảnh hưởng chung với dữ liệu của mình |
| Actor/credential/asset nào bị kiểm soát? | Đánh giá khả năng truy cập dữ liệu |
| Có bằng chứng truy cập, đọc, sao chép, chỉnh sửa, xóa, mã hóa không? | Xác định confidentiality/integrity/availability |
| Những data categories/fields nào vendor lưu hoặc xử lý? | Phạm vi cá nhân và độ nhạy |
| Có attachment, nội dung thư, access token, link đăng nhập hay dữ liệu thanh toán? | Mức ảnh hưởng và hành động phòng vệ |
| Những nhóm chủ thể và bản ghi nào có thể liên quan? | Đánh giá người dùng và nghĩa vụ |
| Có tài nguyên, key hoặc log của **khách hàng khác** bị lẫn không? | Rủi ro cross-tenant |
| Có subprocessor hoặc vùng hỗ trợ từ xa liên quan không? | Dòng dữ liệu và chuyển tiếp |
| Vendor đã containment gì, lúc nào và dựa trên bằng chứng nào? | Đánh giá phần còn rủi ro |
| Có dấu hiệu attacker persistence hoặc data exfil route chưa xử lý? | Quyết định bật lại |
| Có ảnh hưởng đến tính toàn vẹn hoặc khả dụng của dữ liệu không? | Khôi phục và hậu quả cho cá nhân |
| Chúng ta cần rotate/revoke gì, thay cấu hình nào? | Hành động kỹ thuật của mình |
| Log, artifacts, indicators nào có thể chia sẻ an toàn? | Forensic và xác minh |
| Vendor còn thiếu thông tin gì, khi nào cập nhật? | Quản lý bất định |
| Có nghĩa vụ hỗ trợ notification hoặc DSAR gì? | Phân định và điều phối |
| Bản sao còn tồn tại ở đâu: logs, queue, backup, subprocessor? | Retention, deletion và follow-up |
| Có thể cung cấp RCA/CAPA và bằng chứng fix không? | Recovery criteria và tránh tái diễn |

**Không cần gửi toàn bộ database khách hàng cho vendor để họ lọc**. Ưu tiên định danh sự kiện hoặc mã tham chiếu tối thiểu, kênh được bảo vệ và cơ chế đối soát có phạm vi.

## 8. Triage: dữ liệu nào thực sự có khả năng bị ảnh hưởng?

Một vendor có thể có nhiều hệ thống; không phải hệ thống nào cũng lưu cùng dữ liệu.

Ví dụ nhà cung cấp email:

| Hệ thống vendor | Dữ liệu có thể tồn tại theo hợp đồng/cấu hình | Cần xác minh |
| --- | --- | --- |
| API gửi thư | Email, template variables, ticket reference | Có lưu request body, trong bao lâu? |
| Delivery queue | Địa chỉ, nội dung thư và trạng thái | TTL và bản sao khi retry |
| Suppression list | Email/nhận diện hạn chế gửi | Căn cứ lưu và quyền |
| Dashboard support | Logs, ticket và snapshot nội dung | Quyền support và truy cập thực |
| Delivery logs | Event timestamp, recipient, IP hoặc metadata | Độ chi tiết, retention |
| Subprocessor | Phần dữ liệu cần cho chuyển thư | Bên nào và vùng nào? |
| Backup/archival | Bản sao phục hồi hoặc nghĩa vụ lưu | Có thể truy cập plaintext? |
| Công cụ giám sát | Trace, request ID, lỗi gửi | Có PII trong trace không? |

Bảng này là **danh mục giả định để hỏi**, không khẳng định mọi provider giữ email hay dữ liệu cụ thể ở tất cả các nơi trên.

### 8.1. Ba mức phạm vi cần ghi

- **Confirmed affected:** có bằng chứng dữ liệu/bản ghi bị truy cập, sửa, mất hoặc trở nên không khả dụng.
- **Plausibly affected / exposure window:** dữ liệu có thể đã bị tiếp cận theo quyền và thời điểm bị xâm nhập, cần điều tra.
- **Currently no evidence / unknown:** chưa thấy bằng chứng hoặc chưa có đủ log; phải mô tả **giới hạn kiểm tra**, không thay bằng “an toàn tuyệt đối”.

Một đợt forensic có thể làm thay đổi từng mức. Cần cập nhật báo cáo, quyết định kỹ thuật và communication khi phạm vi biến động.

### 8.2. Lập tập chủ thể bị ảnh hưởng không thu thừa

Sử dụng data lineage và vendor account data:

```text
affected_vendor_tenant
+ affected_service
+ exposure_start/end
+ outbound_delivery_records
+ field/payload schema versions
+ recipient-subprocessor paths
→ estimated/confirmed affected subjects
```

Không export nguyên bảng học viên vào máy analyst để đếm. Dùng truy vấn **theo khoảng thời gian, tenant và activity**, ưu tiên mã tham chiếu được quản trị; chuyển danh tính đầy đủ chỉ cho nhóm thực sự có nhiệm vụ liên hệ theo điều kiện phù hợp.

## 9. Đánh giá tác động đối với chủ thể: CIA không chỉ là số bản ghi

| Tác động | Ví dụ với vendor | Hậu quả có thể tới cá nhân |
| --- | --- | --- |
| **Confidentiality** | Email và metadata tài khoản bị lộ | Phishing có mục tiêu, quấy rối, lộ tham gia khóa |
| **Integrity** | Trạng thái hoàn thành khóa bị sửa | Mất chứng nhận, đánh giá sai |
| **Availability** | Nền tảng lưu tiến độ không sẵn sàng | Không truy cập được bài học/hồ sơ khi cần |
| **Linkability** | Dataset pseudonym gắn được với người thật | Theo dõi, tạo hồ sơ ngoài kỳ vọng |
| **Purpose misuse** | Vendor dùng ticket cho training riêng | Mất quyền kiểm soát, suy luận nhạy cảm |
| **Identity/credential misuse** | Token reset hoặc link đăng nhập bị lộ | Chiếm tài khoản hoặc truy cập trái phép |
| **Financial/safety** | Dữ liệu thanh toán/liên hệ bị dùng gian lận | Thiệt hại tiền bạc, an toàn |
| **Discrimination/profiling** | Điểm hoặc thông tin đặc biệt bị lộ | Kỳ thị, tác động cơ hội học/làm |

Không tự quy đổi **số record** thành mức rủi ro duy nhất. Một hồ sơ rất nhạy cảm có thể gây hại nghiêm trọng hơn hàng nghìn event thống kê; mặt khác số lượng lớn làm phạm vi hậu quả tăng.

### 9.1. Những yếu tố cần đánh giá

1. Loại dữ liệu, tính nhạy cảm theo bối cảnh.
2. Số người/bản ghi và mức chắc chắn.
3. Có trẻ em hoặc nhóm dễ bị tổn thương không.
4. Khả năng liên kết với dữ liệu ngoài.
5. Credential, token, dữ liệu định danh hoặc hành vi nào bị tác động.
6. Người đã/ có thể nhận dữ liệu và khả năng lạm dụng.
7. Thời gian dữ liệu có thể bị truy cập.
8. Biện pháp bảo vệ có **thực sự hiệu quả** không (ví dụ mã hóa và bảo vệ khóa).
9. Tác động tới quyền/truy cập/sửa/xóa và nghĩa vụ cung cấp dịch vụ.
10. Các biện pháp đã containment có giảm rủi ro còn lại không.
11. Có hệ quả pháp lý, hợp đồng hoặc hoạt động ở nhiều khu vực không.
12. Mức bất định và nguồn bằng chứng tương ứng.

### 9.2. Mã hóa không phải lá bùa miễn đánh giá

Nếu dữ liệu được mã hóa và khóa không bị lộ, rủi ro truy cập nội dung có thể thấp hơn; nhưng cần kiểm tra thuật toán, cách quản lý khóa, secret, endpoint và **dữ liệu ở trạng thái xử lý**. Token, metadata hoặc khóa đi kèm có thể bị lộ dù database mã hóa.

Không tự kết luận “encrypted therefore no incident” hoặc “encrypted therefore no notification” mà không phân tích theo luật/rủi ro.

## 10. Quyết định containment: ngăn trong phạm vi bị ảnh hưởng

Các biện pháp có thể bao gồm:

- Tạm dừng chia sẻ dữ liệu cá nhân sang recipient hoặc pipeline bị ảnh hưởng.
- Thu hồi/rotate API keys, OAuth grants, client secrets, webhook secrets và account sessions.
- Giới hạn quyền vendor remote support và quyền quản trị tạm thời.
- Tắt SDK/event mới, webhook hoặc bulk export liên quan.
- Cô lập queue/DLQ để ngăn retry gửi dữ liệu thêm.
- Chặn outbound domain/route bị ảnh hưởng theo policy và network.
- Áp dụng data minimization hoặc chế độ vận hành giảm chức năng.
- Giữ đường dự phòng được phê duyệt cho hoạt động thiết yếu, nếu đủ điều kiện.
- Theo dõi dấu hiệu rò rỉ và kiểm tra audit theo phạm vi tối thiểu.

### 10.1. Cân bằng với an toàn và tính liên tục

Không phải mọi sự cố vendor đều cần **tắt mọi hệ thống**. Ví dụ email giao dịch có thể cần cho xác thực và truy cập tài khoản; dừng nó có thể làm người dùng mất quyền sử dụng dịch vụ.

Tổ chức nên:

1. Xác định **luồng nào có thể bị ảnh hưởng**.
2. Nếu có rủi ro cao, ưu tiên containment phần có thể tiết lộ thêm dữ liệu.
3. Đánh giá hậu quả của việc ngừng dịch vụ đối với cá nhân.
4. Nếu có fallback, chỉ dùng **bên nhận và purpose đã được đánh giá**; không tự đưa dữ liệu sang nhà cung cấp chưa review.
5. Ghi quyết định, người phê duyệt, điều kiện và thời điểm kiểm tra lại.
6. Điều chỉnh phạm vi khi có chứng cứ mới.

Đây là **fail-safe theo hoạt động**, không phải một cờ `blockAllVendors` cho toàn hệ thống.

### 10.2. Không làm hỏng bằng chứng khi containment

Thu hồi token nhanh có thể quan trọng, nhưng cần lưu **metadata và log cần thiết** trước hoặc song song trong phạm vi an toàn. Không giữ token hoạt động chỉ để “có bằng chứng”; thường có thể bảo toàn reference, sự kiện và bản sao forensic được bảo vệ thay vì giữ credential còn sử dụng được.

## 11. Thu thập và bảo toàn bằng chứng không tạo sự cố privacy thứ hai

Forensic evidence có thể chứa dữ liệu cá nhân, credentials, log IP và nội dung tin nhắn. Việc điều tra cần được **giới hạn mục đích và đặc quyền**.

### 11.1. Chain of custody đơn giản

| Trường | Mục tiêu |
| --- | --- |
| Evidence ID | Định danh duy nhất |
| Source/collector | Ai và từ hệ thống nào |
| Collection timestamp/timezone | Khi lấy và theo nguồn thời gian |
| Source range | Tenant/service/time window |
| Integrity hash | Phát hiện file bị đổi, không tự chứng minh tính xác thực nguồn |
| Storage location | Kho có kiểm soát và encryption |
| Access log | Ai mở/chuyển bằng chứng và vì sao |
| Transformation log | Redaction, filtering, export đã làm |
| Retention/hold | Khi nào xét xóa hoặc bảo toàn |
| Disclosure record | Bằng chứng đã chuyển cho vendor, cơ quan, luật sư hay forensic firm |

### 11.2. Không copy toàn bộ PII vào chat hoặc ticket

Những lỗi phổ biến:

- Dán nguyên request body, token hoặc hồ sơ nhạy cảm vào kênh chat rộng.
- Đính kèm export lớn trong ticket vendor không được đánh giá.
- Gửi log tới tài khoản email cá nhân của nhân viên.
- Cho mọi người trong incident channel xem ảnh giấy tờ hoặc dữ liệu sức khỏe.
- Giữ bản forensic trên máy cá nhân không có owner.
- Đưa dữ liệu sự cố vào một công cụ AI ngoài hợp đồng để “tóm tắt nhanh”.

Ưu tiên **scope, masking, hash an toàn, quyền theo nhiệm vụ**, truy vết việc truy cập và retention riêng cho evidence. Một incident được điều tra nghiêm túc không đồng nghĩa được phép dùng dữ liệu cho mục đích khác.

## 12. Phân công điều phối: một người không thể tự làm hết

| Công việc | Incident Commander / Security | Privacy Owner | Legal / DPO theo vai trò | Vendor Owner | Data/Processing Owner | Engineering/SRE |
| --- | --- | --- | --- | --- | --- | --- |
| Nhận và xác minh advisory | **A/R** | I | I | R liên hệ | I | C |
| Khoanh hệ thống và credential | **A** kỹ thuật | C tác động | I | R vendor facts | C | **R** |
| Xác định dữ liệu/chủ thể | R evidence | R privacy impact | C | R dữ kiện vendor | **A/R** data scope | R data lineage |
| Đánh giá nghĩa vụ luật/thông báo | C | **R** điều phối | **A/chuyên môn** theo thẩm quyền | C vendor | C | C bằng chứng |
| Quyết định ngừng/fallback luồng | **A** ứng phó kỹ thuật theo governance | C | C nếu nghĩa vụ | C | **R** ảnh hưởng nghiệp vụ | **R** thực thi |
| Thông tin cho chủ thể | C facts | **A/R** privacy communication | C review | C đồng bộ lời vendor | C | I |
| Phối hợp quyền chủ thể | C | **A/R** workflow | C ngoại lệ | R vendor action | R tập dữ liệu | R execution |
| Khôi phục và xác minh kiểm soát | **A** security readiness | C privacy conditions | C khi cần | R vendor evidence | C nghiệp vụ | **R** kỹ thuật |
| RCA/CAPA và vendor recertification | **A/R** | R privacy lessons | C | **R** contractual follow-up | C | **R** controls |
| Đóng incident và phần tồn | **A** theo governance | R rights/legal tasks | C | R hợp đồng | C | R monitoring |

**RACI là ví dụ tổ chức**, không tự xác định controller, processor hoặc chức năng DPO theo luật. Một người có thể mang nhiều vai trò ở tổ chức nhỏ, nhưng cần quản trị xung đột, quyền phê duyệt, giám sát và bằng chứng tương xứng.

### 12.1. Incident commander không tự quyết kết luận pháp lý

Nhóm Security có thể xác định thông số kỹ thuật và containment, nhưng việc áp dụng quy định thông báo, quyền và nghĩa vụ hợp đồng cần sự tham gia đúng vai trò. Ngược lại, Legal cần dữ kiện kỹ thuật đủ rõ và có mức bất định, không chỉ một câu “vendor hacked”.

## 13. Ma trận quyết định thông báo: tách các mối quan hệ

| Cặp gửi–nhận | Nội dung | Cần đánh giá |
| --- | --- | --- |
| **Vendor → Tổ chức** | Advisory, dữ liệu bị ảnh hưởng, timeline, evidence | Nghĩa vụ vendor theo vai trò/hợp đồng và luật |
| **Vendor → Subprocessor hoặc ngược lại** | Chuỗi điều tra và containment | Onward processing, trách nhiệm chuyển báo cáo |
| **Tổ chức → Cơ quan có thẩm quyền** | Nếu luật áp dụng yêu cầu | Ngưỡng, thời hạn, format, cơ quan, nội dung |
| **Tổ chức → Chủ thể dữ liệu** | Nếu có nghĩa vụ hoặc phương án bảo vệ phù hợp | Mức nguy cơ, tính rõ ràng, hành động người dùng cần |
| **Tổ chức → Đối tác khác** | Nếu họ cần ngăn thiệt hại hoặc thực hiện nghĩa vụ | Phạm vi thông tin và bảo mật |
| **Tổ chức → Nhân viên/nội bộ** | Chỉ những người cần hành động | Không lan truyền PII hoặc kết luận chưa có bằng chứng |
| **Tổ chức → Công chúng/truyền thông** | Khi có nghĩa vụ hoặc quyết định được review | Đúng sự thật, nhất quán, không tiết lộ dữ liệu thêm |

### 13.1. Một incident có thể kích hoạt nhiều đồng hồ

Cần lưu:

- Thời điểm vendor phát hiện;
- Thời điểm tổ chức nhận thông tin;
- Thời điểm tổ chức có nhận biết theo tiêu chuẩn luật áp dụng, nếu khác;
- Thời điểm nhận dữ kiện mới làm thay đổi mức độ;
- Các deadline nội bộ/hợp đồng/luật **đã được Legal xác minh**;
- Thời điểm quyết định báo hoặc không báo, lý do;
- Thời điểm gửi, bằng chứng gửi và bổ sung thông tin.

**Không tự đưa ra một deadline pháp lý chung** hoặc giả định nghĩa vụ của processor giống controller ở mọi nơi. Một hợp đồng quy định vendor phải thông báo “ngay” cũng cần được diễn giải theo điều khoản và luật, không suy thành một con số do kỹ sư đặt.

### 13.2. Thông báo sơ bộ có thể cần cập nhật

Khi chưa có toàn bộ thông tin, một khung pháp luật hoặc hợp đồng có thể cho phép/yêu cầu báo ban đầu và bổ sung sau theo điều kiện. Không chờ báo cáo cuối nếu thực sự có nghĩa vụ sớm hơn; nhưng **không bịa số liệu hoặc khẳng định chắc chắn**.

Câu chữ nên phân biệt:

- “Đã xác nhận …”
- “Theo thông tin nhà cung cấp cung cấp tính đến thời điểm …”
- “Chưa xác định được …”
- “Chúng tôi đã tạm dừng/thu hồi …”
- “Những hành động bảo vệ tài khoản được khuyến nghị là …” khi thực sự phù hợp.

Không dùng câu “không có rủi ro” khi vẫn còn bất định đáng kể.

## 14. Thông điệp cho người dùng phải giúp họ hành động

Một thông báo đúng trách nhiệm nên đủ để người nhận hiểu:

1. Sự cố liên quan dịch vụ nào, theo mức thông tin xác thực.
2. Loại dữ liệu nào của họ có thể hoặc đã bị ảnh hưởng, với mức bất định rõ.
3. Những hậu quả đáng quan tâm, tránh phỏng đoán giật gân.
4. Tổ chức đã thực hiện containment và khắc phục gì.
5. Người dùng nên làm gì: kiểm tra tài khoản, cảnh giác phishing, đổi credential nếu có lý do, hỗ trợ xác thực…
6. Nơi liên hệ và kênh hỗ trợ tin cậy.
7. Cập nhật tiếp theo sẽ được công bố qua kênh nào khi có thông tin.
8. Những quyền liên quan và cách gửi yêu cầu theo luật áp dụng.

**Không ép người dùng thay mật khẩu** nếu chưa có lý do ảnh hưởng credential tương ứng, nhưng cũng không lược bỏ khuyến nghị cần thiết nếu token/reset link thực sự bị lộ. Đánh giá theo dữ liệu và rủi ro cụ thể.

### 14.1. Không tiết lộ thêm trong chính thông báo

Email nhóm gửi với `To:` chứa toàn bộ địa chỉ người bị ảnh hưởng có thể tạo **một sự cố mới**. Dùng kênh gửi riêng, provider được đánh giá và kiểm tra field/recipient scope trước khi phát.

Thông báo cần dễ tiếp cận, ngắn gọn và có thể hiểu; tránh che hậu quả trong ngôn ngữ pháp lý thuần túy.

## 15. Subprocessor incident: vendor cũng có chuỗi bên nhận

Một nhà cung cấp có thể nhận thông tin từ subprocessor rồi chuyển thông báo lên tổ chức. Cần biết **chuỗi thực sự**, không tự giả định chỉ có vendor cấp một.

```mermaid
sequenceDiagram
    participant Sub as Subprocessor
    participant Vendor as Vendor trực tiếp
    participant Org as Tổ chức sử dụng dịch vụ
    participant Sec as Security/Privacy/Legal
    participant User as Chủ thể
    Sub->>Vendor: Phát hiện sự cố (thông tin sơ bộ)
    Vendor->>Vendor: Xác minh và containment
    Vendor->>Org: Thông báo theo vai trò/hợp đồng
    Org->>Sec: Triage dữ liệu, nguy cơ, nghĩa vụ
    Sec-->>Vendor: Yêu cầu facts, evidence, cập nhật
    Vendor-->>Sub: Thu thập facts theo chuỗi xử lý
    Sub-->>Vendor: Tình trạng kiểm chứng/khắc phục
    Vendor-->>Org: Thông tin bổ sung, ảnh hưởng cụ thể
    Sec->>Org: Quyết định hành động, thông báo nếu cần
    Org->>User: Thông tin theo điều kiện luật/rủi ro khi áp dụng
    Vendor->>Org: Báo cáo remediation và bằng chứng
    Org->>Sec: Kiểm tra recovery và rights
```

### 15.1. Không chấp nhận vòng lặp “không ai sở hữu”

Nếu vendor nói “subprocessor chịu trách nhiệm” và subprocessor nói “chỉ báo vendor”, tổ chức vẫn cần một **đầu mối vendor trực tiếp** có nghĩa vụ phối hợp theo quan hệ đã ký và đánh giá pháp lý.

Trong vendor register ghi rõ:

- Ai là người nhận thông báo sự cố;
- Ai có thẩm quyền yêu cầu chứng cứ;
- Ai hỗ trợ tính phạm vi chủ thể;
- Ai thực hiện thu hồi/xóa/khôi phục trong chuỗi;
- Cơ chế escalation khi vendor chậm hoặc từ chối cung cấp dữ liệu cần thiết.

## 16. Vendor AI, SDK, analytics: các biến thể khó thấy

### 16.1. SDK analytics gửi sự kiện ngoài phạm vi

Vendor bị lỗi cấu hình hoặc thay SDK khiến `learnerId`, email băm và URL chứa token đi tới endpoint ngoài danh mục.

Cần:

- Tạm dừng event/SDK có nguy cơ.
- Kiểm tra browser/mobile network và phiên bản SDK.
- Xác định chính xác endpoint, fields, khoảng thời gian và subprocessor.
- Đánh giá hashed identifier vẫn có thể liên kết về cá nhân.
- Xác định ai nhận và họ có dùng tiếp cho mục đích khác không.
- Khắc phục cấu hình, kiểm thử trước khi bật lại.
- Xem nghĩa vụ incident, quyền và retention theo luật/vai trò.

### 16.2. AI vendor bị lộ prompt hoặc training data

Một ticket hỗ trợ có thể chứa email, ghi chú riêng và dữ liệu của người thứ ba. Prompt, response, embeddings và logs có thể là **bản sao riêng** ngoài hệ thống nguồn.

Hỏi:

- Dữ liệu nào được gửi để inference?
- Vendor giữ prompt/response/log cho hoạt động nào và bao lâu?
- Có dùng để huấn luyện mô hình riêng hay cung cấp onward không?
- Những tenant, workspace, model version nào bị ảnh hưởng?
- Có thể thu hồi token, khóa API, dừng gửi và đổi endpoint không?
- Có thể xác minh hành động deletion hoặc hạn chế tiếp tục xử lý không?
- Output sai/đã được dùng để ra quyết định về người có dữ liệu không?
- Có nhóm nhạy cảm/trẻ em hoặc tác động lớn cần PIA/DPIA bổ sung không?

Không coi “no training” được quảng cáo là bằng chứng không có logging hoặc bản sao; phải kiểm tra hợp đồng, cấu hình và dữ kiện sự cố.

### 16.3. Vendor support bị chiếm tài khoản

Nếu tài khoản hỗ trợ có thể mở hồ sơ nhiều tenant:

- Thu hồi remote session, token và JIT grants.
- Kiểm tra phạm vi ticket và hồ sơ thực sự được xem.
- Giới hạn quyền break-glass và audit việc dùng.
- Đối chiếu logs với resource/tenant; tránh tải toàn bộ hồ sơ để điều tra.
- Xác định có hành vi sửa dữ liệu hoặc export hàng loạt không.
- Đánh giá lại nguyên tắc least privilege với nhà cung cấp.

## 17. Sự cố ransomware hoặc mất tính khả dụng ở nhà cung cấp

Một bên lưu trữ/processor bị ransomware có thể khiến dữ liệu không truy cập được. Ngay cả khi chưa biết có lộ dữ liệu, **khả năng phục hồi, integrity và quyền của cá nhân** cần được xem.

### 17.1. Những điểm cần xác minh

- Backup có độc lập, an toàn và có thể phục hồi không?
- Bản snapshot nào có thể bị sửa hoặc mã hóa cùng nguồn?
- Dữ liệu nào bị mất và có thể khôi phục đến mốc nào?
- Có **RPO/RTO** trong thỏa thuận hoặc BCP đã được phê duyệt không?
- Những giao dịch hoặc quyết định nào có thể thiếu/sai sau restore?
- Có logs/queue để đối soát bản ghi chưa đồng bộ không?
- Có dữ liệu đã xóa/hạn chế theo yêu cầu cần **không được phục hồi vào sử dụng**?
- Phải thông tin cho người dùng thế nào nếu tính khả dụng ảnh hưởng quyền hoặc dịch vụ?
- Có dấu hiệu exfil ngoài mất sẵn sàng không?

**RPO/RTO là mục tiêu khả năng phục hồi, không tự là thời hạn thông báo privacy.** Không trộn các đồng hồ.

### 17.2. Restore không kết thúc incident

Sau restore cần:

1. Kiểm tra nguồn snapshot và malware/persistence.
2. Xác nhận integrity của dữ liệu phục hồi.
3. Áp lại **quyền đã thu hồi, trạng thái consent/objection/restriction, các quyết định xóa** sau ngày snapshot.
4. Reconcile queue và webhook, ngăn gửi trùng hoặc sang vendor bị suspend.
5. Kiểm tra tenant, object authorization và khóa đã rotate.
6. Kiểm thử dữ liệu không đi ngoài mục đích khi bật traffic.
7. Theo dõi hậu kiểm và hoàn tất các quyền còn tồn.

Một backup được khôi phục thành công **không chứng minh** mọi luồng xử lý đã trở lại phạm vi được phép.

## 18. Dòng dữ liệu bị lộ và hạn chế chia sẻ thêm khi điều tra

Khi sự cố cần đánh giá bên nhận, dễ phát sinh “copy cho tiện”:

```text
Vendor advisory
 -> internal incident chat
 -> attached full user CSV
 -> external forensic mailbox
 -> personal analyst notebook
 -> AI summary assistant
```

Trong ví dụ trên, hoạt động ứng phó lại tạo ra **nhiều recipient mới** cho dữ liệu cá nhân. Mỗi bước cần xem mục đích, quyền, data minimization và nghĩa vụ.

Thực hành tốt hơn:

- Chỉ nhóm có nhiệm vụ và clearance phù hợp được truy cập.
- Tập affected subjects được tạo **theo truy vấn có scope**, không phải full export tự do.
- Danh sách liên hệ được cấp riêng cho nhóm notification.
- Bằng chứng forensic lưu trong kho kiểm soát với quyền theo nhiệm vụ.
- Vendor/đơn vị forensic mới phải được đánh giá theo vai trò và luật khi liên quan.
- Redaction và metadata là mặc định khi có thể; giữ bản gốc ở nơi an toàn khi cần chứng cứ.

## 19. Quản lý quyền chủ thể trong sự cố của vendor

Một sự cố có thể làm tăng yêu cầu truy cập, sửa, xóa, phản đối, hạn chế hoặc rút đồng ý. Hệ thống phản ứng cần biết **dữ liệu đang ở đâu và người nhận nào có bản sao**.

| Yêu cầu/sự kiện | Cần làm gì |
| --- | --- |
| Chủ thể hỏi liệu mình bị ảnh hưởng | Kiểm tra bằng chứng theo subject scope, trả lời trung thực về bất định |
| Yêu cầu truy cập | Xác định dữ liệu đang do bên nào giữ và phạm vi luật áp dụng |
| Sửa dữ liệu bị thao túng | Xác minh bản đúng, propagate corrections khi cần |
| Xóa dữ liệu hết mục đích | Điều phối vendor/subprocessor, ngoại lệ retention riêng |
| Rút đồng ý tiếp thị | Ngăn sender/queue tương ứng, không tự tắt dịch vụ có căn cứ khác |
| Hạn chế/phản đối | Xem điều kiện, purpose và phạm vi phải ngừng |
| Yêu cầu xác minh vendor đã xóa | Phân biệt xác nhận nhận yêu cầu và bằng chứng hoàn tất |
| Restore backup | Không hồi sinh dữ liệu đã bị xóa/hạn chế vào pipeline cũ |

### 19.1. Bằng chứng thực thi ở recipient

Các trạng thái nên tách biệt:

```text
RECEIVED
 -> SCOPED
 -> SENT_TO_VENDOR
 -> VENDOR_ACKNOWLEDGED
 -> VENDOR_ACTION_IN_PROGRESS
 -> VERIFIED / PARTIAL / EXCEPTION_REVIEW
 -> SUBJECT_RESPONSE
```

`ACKNOWLEDGED` không có nghĩa “vendor đã xóa”. `VERIFIED` cần bằng chứng tương ứng phạm vi và khả năng kiểm chứng thực tế; không hứa xóa mọi bản sao ngoài kiểm soát nếu chưa có kết quả.

## 20. Kịch bản fallback: giữ dịch vụ nhưng không tự mở recipient mới

Giả sử nhà cung cấp email A bị suspend, Product muốn lập tức chuyển sang B. Nếu B chưa được rà soát, chuyển dữ liệu khách sang B có thể gây một **luồng chia sẻ mới ngoài mục đích/điều kiện**.

Quy trình:

1. Xác định những chức năng có thể tạm ngừng mà không gây hại đáng kể.
2. Với chức năng thiết yếu, xem phương án B đã có trong **approved fallback register** chưa.
3. Kiểm tra B nhận loại dữ liệu nào, vì mục đích gì, vai trò và nơi xử lý.
4. Xác định điều kiện legal/notice/contract/choice khi áp dụng.
5. Giới hạn payload, operation và retention; không gửi nguyên entity.
6. Chuyển traffic theo feature flag có quyền, audit và rollback.
7. Kiểm thử lỗi kết nối, retry, duplicate, recipient thật và trạng thái dữ liệu.
8. Khi A phục hồi, không tự bật lại quyền nếu chưa đủ tiêu chí.

### 20.1. Đừng gửi lại tất cả dữ liệu lịch sử cho vendor mới

Nếu B chỉ cần email cho giao dịch hiện tại, không tự chuyển cả lịch sử học và mọi email trước đây “để đồng bộ”. Xử lý backlog theo **nhiệm vụ và quyền còn hiệu lực**, tránh thông báo trùng hoặc gửi cho người đã yêu cầu ngừng.

## 21. YAML: mẫu hồ sơ incident nhà cung cấp

Mẫu giảng dạy sau **chưa phải hồ sơ sự cố đã xảy ra**. `UNKNOWN` và `PENDING` là trạng thái cần xác minh, không được hiểu là kết luận.

```yaml
incident_id: vendor-incident-example-001
status: INVESTIGATING
incident_type:
  - SUSPECTED_UNAUTHORIZED_ACCESS
vendor:
  recipient_id: transactional-email-provider
  contract_ref: PENDING_LOOKUP
  vendor_owner: vendor-management-team
  legal_role_review_ref: PENDING_REVIEW
  subprocessor_impact: UNKNOWN
reports:
  initial_channel: vendor-security-contact
  source_verified: false
  first_received_at: null
  vendor_discovered_at: null
  incident_start_at: UNKNOWN
  last_vendor_update_at: null
scope:
  affected_service: email-delivery
  affected_tenants: UNKNOWN
  exposure_window: UNKNOWN
  affected_data_categories: UNKNOWN
  confirmed_affected_subject_count: UNKNOWN
  possibly_affected_subject_count: UNKNOWN
  data_confidentiality: UNKNOWN
  data_integrity: UNKNOWN
  data_availability: UNKNOWN
  recipient_independent_use: UNKNOWN
  processing_locations: UNKNOWN
assessment:
  evidence_status: PENDING
  privacy_harm_review: PENDING
  applicable_law_review: PENDING
  notification_decision: PENDING
  dsar_effect_review: PENDING
  pia_dpia_reassessment: PENDING
containment:
  outbound_share: REVIEW_REQUIRED
  api_credentials: REVIEW_ROTATION
  remote_support_access: REVIEW_SUSPENSION
  queue_retry: REVIEW_HOLD
  approved_fallback: NONE_CONFIRMED
recovery:
  vendor_rca: PENDING
  credential_validation: PENDING
  permission_validation: PENDING
  data_integrity_check: PENDING
  rights_reconciliation: PENDING
  resume_decision: NOT_APPROVED
ownership:
  incident_commander: security-ir
  privacy_owner: privacy-program
  data_owner: learning-data-owner
  legal_reviewer: assigned-legal-reviewer
  vendor_owner: vendor-management-team
review_triggers:
  - new_vendor_facts
  - confirmed_data_access
  - new_subprocessor_impact
  - change_affected_subjects
  - legal_condition_change
  - restore_or_reenable_requested
```

### 21.1. Trạng thái phải thể hiện chính xác điều đã làm

Ví dụ:

- `INVESTIGATING`: đang xác minh; chưa kết luận phạm vi.
- `CONTAINMENT_ACTIVE`: đã áp dụng một số biện pháp containment đã ghi bằng chứng.
- `IMPACT_ASSESSED`: có đánh giá ở thời điểm cụ thể, có thể cập nhật.
- `NOTIFICATION_REVIEWED`: đã có quyết định theo thẩm quyền và luật.
- `RECOVERY_VALIDATION`: đang kiểm tra trước khi bật lại.
- `MONITORING`: đã khôi phục có điều kiện, còn giám sát.
- `CLOSED_WITH_ACTIONS`: những phần chính xong, CAPA/rights có owner và lịch riêng.

Không đơn giản chuyển từ `NEW` sang `CLOSED` khi vendor nói “resolved” mà chưa kiểm tra **dữ liệu, quyền, nghĩa vụ, thông báo và luồng khôi phục** của tổ chức.

## 22. PostgreSQL: incident register và trace decisions

Schema mẫu chỉ chứa metadata, tránh tạo một kho bản sao dữ liệu học viên.

```sql
CREATE TABLE vendor_incident (
    incident_id UUID PRIMARY KEY,
    vendor_id TEXT NOT NULL,
    service_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN (
        'NEW', 'INVESTIGATING', 'CONTAINMENT_ACTIVE',
        'IMPACT_ASSESSED', 'RECOVERY_VALIDATION',
        'MONITORING', 'CLOSED_WITH_ACTIONS'
      )
    ),
    source_verified BOOLEAN NOT NULL DEFAULT FALSE,
    first_received_at TIMESTAMPTZ NOT NULL,
    vendor_discovered_at TIMESTAMPTZ,
    exposure_start_at TIMESTAMPTZ,
    exposure_end_at TIMESTAMPTZ,
    affected_data_categories TEXT[],
    affected_subject_count_estimate BIGINT,
    data_impact_confidentiality TEXT,
    data_impact_integrity TEXT,
    data_impact_availability TEXT,
    privacy_review_ref TEXT,
    legal_review_ref TEXT,
    notification_decision_ref TEXT,
    containment_decision_ref TEXT,
    recovery_validation_ref TEXT,
    incident_commander TEXT NOT NULL,
    vendor_owner TEXT NOT NULL,
    last_updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE vendor_incident_action (
    action_id UUID PRIMARY KEY,
    incident_id UUID NOT NULL
       REFERENCES vendor_incident(incident_id),
    action_type TEXT NOT NULL,
    action_status TEXT NOT NULL CHECK (
      action_status IN (
        'PLANNED', 'IN_PROGRESS', 'SUCCEEDED',
        'FAILED', 'NOT_APPLICABLE'
      )
    ),
    assigned_owner TEXT NOT NULL,
    evidence_reference TEXT,
    performed_at TIMESTAMPTZ,
    recorded_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE vendor_incident_fact (
    fact_id UUID PRIMARY KEY,
    incident_id UUID NOT NULL
       REFERENCES vendor_incident(incident_id),
    fact_type TEXT NOT NULL,
    confidence TEXT NOT NULL CHECK (
      confidence IN ('CONFIRMED', 'VENDOR_CLAIM',
                     'HYPOTHESIS', 'UNKNOWN')
    ),
    source_reference TEXT,
    noted_at TIMESTAMPTZ NOT NULL,
    superseded_by UUID
);
```

Trong production cần thêm **authorization, tenant segregation, integrity/audit, versioned decisions, timezone source, retention, evidence chain-of-custody và hạn chế quyền truy cập**. Không đưa dữ liệu cá nhân nhạy cảm hoặc token vào `fact_type` hay trường comment tùy tiện.

### 22.1. Truy vấn tìm incident chưa có review pháp lý

```sql
SELECT incident_id, vendor_id, status, first_received_at
FROM vendor_incident
WHERE status <> 'CLOSED_WITH_ACTIONS'
  AND legal_review_ref IS NULL
ORDER BY first_received_at;
```

Đây là **cảnh báo để điều phối**, không tự khẳng định mọi incident đều có nghĩa vụ thông báo. Những tình huống không áp dụng cần được ghi nhận **theo review có lý do**, không đơn giản xóa cột.

### 22.2. Tìm hành động containment chưa có bằng chứng hoàn tất

```sql
SELECT i.incident_id, i.vendor_id,
       a.action_type, a.action_status, a.assigned_owner
FROM vendor_incident i
JOIN vendor_incident_action a
  ON a.incident_id = i.incident_id
WHERE a.action_type IN (
    'REVOKE_CREDENTIAL', 'SUSPEND_OUTBOUND',
    'DISABLE_REMOTE_ACCESS'
  )
  AND (
    a.action_status <> 'SUCCEEDED'
    OR a.evidence_reference IS NULL
  );
```

`SUCCEEDED` do ai bấm không đủ để chứng minh token không còn dùng được; cần **evidence runtime** tương ứng (ví dụ token revoked, API request bị từ chối, network không còn gọi vendor).

### 22.3. Truy vấn kiểm tra timeline bất hợp lý

```sql
SELECT incident_id, vendor_id,
       exposure_start_at, exposure_end_at
FROM vendor_incident
WHERE exposure_start_at IS NOT NULL
  AND exposure_end_at IS NOT NULL
  AND exposure_end_at < exposure_start_at;
```

Một chuỗi thời gian sai có thể do timezone, timestamp nguồn, vendor cập nhật hoặc nhập liệu lỗi. Không tự chỉnh sự thật để làm dữ liệu “đẹp”; kiểm tra nguồn và giữ lịch sử.

## 23. Java 17/Spring Boot: gate ngừng gửi theo trạng thái vendor

Mục tiêu code mẫu: **không để một worker tiếp tục gửi dữ liệu cá nhân sang vendor đang bị tạm dừng hoặc chưa đủ điều kiện khôi phục**. Đây là **lát cắt kiến trúc**, không phải ứng dụng production hoàn chỉnh.

### 23.1. Mô hình vendor state

```java
public enum VendorOperationalState {
    ACTIVE,
    INVESTIGATING,
    SUSPENDED,
    RECOVERY_VALIDATION,
    RETIRED
}

public enum VendorSendDecision {
    PERMIT,
    HOLD,
    DENY
}

public record VendorSendContext(
    String vendorId,
    String sharingActivityId,
    String recipientPurposeId,
    String trustedServiceIdentity,
    String authorizedResourceReference
) {}

public record VendorSendResult(
    VendorSendDecision decision,
    String reasonCode,
    String policyVersion
) {}
```

Tách **trạng thái vận hành của vendor** khỏi một quyết định pháp lý hoặc phán đoán dữ liệu đã bị lộ. `INVESTIGATING` không tự chứng minh breach; trong ví dụ, policy lựa chọn **HOLD các luồng có nguy cơ** trong khi xác minh.

### 23.2. Interface nguồn trạng thái có hiệu lực

```java
import java.util.Optional;

public record ApprovedVendorState(
    VendorOperationalState state,
    String policyVersion,
    boolean sharingApprovedForActivity
) {}

public interface VendorStateRegistry {
    Optional<ApprovedVendorState> findCurrent(
        String vendorId, String sharingActivityId);
}

public interface ShareScopeAuthorization {
    boolean permitted(
        String trustedServiceIdentity,
        String sharingActivityId,
        String recipientPurposeId,
        String authorizedResourceReference);
}
```

`VendorStateRegistry` phải là nguồn tin cậy, có **quyền thay đổi, trạng thái và phiên bản đã review**; không cho webhook chưa xác thực tự chỉnh `ACTIVE` hoặc `SUSPENDED`. Có thể cần một cơ chế quarantine tạm khi tín hiệu rủi ro đáng tin, nhưng việc bật lại phải theo approval và kiểm chứng.

### 23.3. Policy service không coi thiếu thông tin là permit

```java
import org.springframework.stereotype.Service;

@Service
public class VendorSendGuard {
    private final VendorStateRegistry states;
    private final ShareScopeAuthorization scope;

    public VendorSendGuard(
            VendorStateRegistry states,
            ShareScopeAuthorization scope) {
        this.states = states;
        this.scope = scope;
    }

    public VendorSendResult evaluate(VendorSendContext c) {
        if (c == null
                || c.vendorId() == null
                || c.sharingActivityId() == null
                || c.recipientPurposeId() == null
                || c.trustedServiceIdentity() == null
                || c.authorizedResourceReference() == null) {
            return new VendorSendResult(
                VendorSendDecision.DENY, "INVALID_CONTEXT", "none");
        }

        var record = states.findCurrent(
            c.vendorId(), c.sharingActivityId()).orElse(null);

        if (record == null) {
            return new VendorSendResult(
                VendorSendDecision.HOLD,
                "UNKNOWN_VENDOR_OR_ACTIVITY_STATE", "none");
        }

        if (record.state() == VendorOperationalState.SUSPENDED
                || record.state() == VendorOperationalState.RETIRED) {
            return new VendorSendResult(
                VendorSendDecision.DENY,
                "VENDOR_NOT_AVAILABLE_FOR_SHARING",
                record.policyVersion());
        }

        if (record.state() == VendorOperationalState.INVESTIGATING
                || record.state()
                    == VendorOperationalState.RECOVERY_VALIDATION) {
            return new VendorSendResult(
                VendorSendDecision.HOLD,
                "VENDOR_AWAITING_VERIFICATION",
                record.policyVersion());
        }

        if (!record.sharingApprovedForActivity()
                || !scope.permitted(
                    c.trustedServiceIdentity(),
                    c.sharingActivityId(),
                    c.recipientPurposeId(),
                    c.authorizedResourceReference())) {
            return new VendorSendResult(
                VendorSendDecision.DENY,
                "SHARING_SCOPE_NOT_APPROVED",
                record.policyVersion());
        }

        return new VendorSendResult(
            VendorSendDecision.PERMIT,
            "SCOPED_ACTIVE_VENDOR",
            record.policyVersion());
    }
}
```

**Đây chỉ là một lớp kiểm soát.** Production còn phải:

- Xác thực service identity; không tin giá trị `trustedServiceIdentity` do client tự nhập.
- Kiểm tra **recipient endpoint, tenant, subject, allowed fields, operation, volume** và điều kiện pháp luật/choice phù hợp.
- Dùng registry **effective-at-time**, có authority và version; kiểm tra cache stale.
- Chặn ở network/data reader/adapter để tránh đường khác bypass guard.
- Phân biệt retry tạm thời `HOLD` với `DENY` do scope, và không retry vô hạn.
- Đối với dịch vụ thiết yếu, có **đường fallback riêng đã được phê duyệt**, không đổi endpoint thành vendor B bằng một URL động.
- Áp dụng send-time recheck khi worker lấy dữ liệu từ queue.
- Có kiểm soát TOCTOU giữa quyết định, đọc dữ liệu và gửi thực tế.
- Audit metadata, không log payload và token.
- Không coi `ACTIVE` là bằng chứng vendor không còn rủi ro hoặc hoạt động đã đáp ứng mọi nghĩa vụ.

### 23.4. Service gửi dùng DTO và check trước outbound

```java
import java.util.UUID;
import org.springframework.stereotype.Service;

public record TransactionalEmailPayload(
    String attendeeEmail,
    UUID ticketReference,
    String eventTitle
) {}

@Service
public class TicketSendWorker {
    private final VendorSendGuard vendorSendGuard;
    private final AuthorizedTicketReader ticketReader;
    private final ApprovedEmailAdapter emailAdapter;

    public TicketSendWorker(
            VendorSendGuard vendorSendGuard,
            AuthorizedTicketReader ticketReader,
            ApprovedEmailAdapter emailAdapter) {
        this.vendorSendGuard = vendorSendGuard;
        this.ticketReader = ticketReader;
        this.emailAdapter = emailAdapter;
    }

    public void send(
            AuthenticatedWorker worker,
            UUID registrationId) {
        var c = new VendorSendContext(
            "approved-email-provider",
            "send-registered-ticket",
            "transactional-delivery",
            worker.serviceIdentity(),
            registrationId.toString()
        );

        var decision = vendorSendGuard.evaluate(c);
        if (decision.decision() != VendorSendDecision.PERMIT) {
            throw new VendorSharingOnHoldException(
                decision.reasonCode());
        }

        // Query phải kiểm tra tenant, subject và fields
        // tương ứng với registration/processing purpose.
        TransactionalEmailPayload payload =
            ticketReader.readAuthorizedEmailProjection(
                worker, registrationId);

        // Adapter chỉ đến endpoint + credential đã được duyệt.
        emailAdapter.send(payload);
    }
}
```

`AuthorizedTicketReader`, `ApprovedEmailAdapter`, `AuthenticatedWorker` và exception là **thành phần giả định** do ứng dụng triển khai. Đoạn code không tự xử lý mọi loại sự cố. Việc `HOLD` và `DENY` cùng ném exception ở worker mẫu cần được **phân loại trong job runner** để retry/alert đúng.

Không đưa full entity hoặc lịch sử học vào email vendor chỉ vì trường đó có trong DB.

## 24. JUnit: test ngăn vendor bị suspend nhận dữ liệu

### 24.1. Vendor không có trạng thái được duyệt thì HOLD

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class VendorSendGuardTest {

    private VendorSendContext context() {
        return new VendorSendContext(
            "approved-email-provider",
            "send-registered-ticket",
            "transactional-delivery",
            "trusted-ticket-worker",
            "registration-ref");
    }

    @Test
    void missingVendorStateDoesNotPermit() {
        var states = mock(VendorStateRegistry.class);
        var scope = mock(ShareScopeAuthorization.class);
        when(states.findCurrent(
            "approved-email-provider", "send-registered-ticket"))
            .thenReturn(Optional.empty());

        var result = new VendorSendGuard(
            states, scope).evaluate(context());

        assertEquals(VendorSendDecision.HOLD, result.decision());
        verifyNoInteractions(scope);
    }

    @Test
    void suspendedVendorIsDenied() {
        var states = mock(VendorStateRegistry.class);
        var scope = mock(ShareScopeAuthorization.class);
        when(states.findCurrent(
            "approved-email-provider", "send-registered-ticket"))
            .thenReturn(Optional.of(
                new ApprovedVendorState(
                    VendorOperationalState.SUSPENDED, "v2", true)));

        var result = new VendorSendGuard(
            states, scope).evaluate(context());

        assertEquals(VendorSendDecision.DENY, result.decision());
        verifyNoInteractions(scope);
    }

    @Test
    void activeVendorStillNeedsShareScope() {
        var states = mock(VendorStateRegistry.class);
        var scope = mock(ShareScopeAuthorization.class);
        when(states.findCurrent(
            "approved-email-provider", "send-registered-ticket"))
            .thenReturn(Optional.of(
                new ApprovedVendorState(
                    VendorOperationalState.ACTIVE, "v3", true)));

        // Mặc định mock trả false: operation chưa đủ scope.
        var result = new VendorSendGuard(
            states, scope).evaluate(context());

        assertEquals(VendorSendDecision.DENY, result.decision());
        verify(scope).permitted(
            "trusted-ticket-worker",
            "send-registered-ticket",
            "transactional-delivery",
            "registration-ref");
    }
}
```

Unit test chỉ kiểm tra logic guard với stub. Nó **không chứng minh** token đã bị thu hồi ở vendor hoặc outbound network đã tắt.

### 24.2. Test integration cần có

| Kịch bản | Kỳ vọng |
| --- | --- |
| Vendor `SUSPENDED` | Không có outbound request |
| Vendor `INVESTIGATING` theo policy hold | Không gửi luồng bị hold; có cảnh báo đúng |
| Vendor `RECOVERY_VALIDATION` | Chưa tự bật gửi |
| Vendor trở lại `ACTIVE` nhưng purpose chưa duyệt | Không gửi |
| Service account lộ key, key đã revoked | Request từ key cũ không còn được chấp nhận |
| Worker retry event cũ | Đọc trạng thái vendor/choice hiện hành trước gửi |
| Vendor A lỗi, fallback B chưa duyệt | Không tự gửi sang B |
| Vendor B đã duyệt đúng purpose/field | Chỉ gửi payload tối thiểu đúng người |
| Outbound endpoint đổi ngoài registry | Test/egress policy phát hiện và chặn |
| Nguồn bị lộ `healthNote` trong entity | Typed DTO không tự mở field |
| Tenant A, registration ID tenant B | Không truy cập hoặc gửi dữ liệu tenant B |
| Vendor bị lỗi và DB restore snapshot cũ | Trạng thái suspend/revoke vẫn được tái áp |
| SDK gửi event trước điều kiện áp dụng | Không có network request chưa đủ điều kiện |
| Bên nhận xác nhận xóa | Workflow phân biệt ACK và verification |
| Audit sự cố | Không sao chép full request/PII/secret |

## 25. Xác thực webhook báo sự cố: không tin payload chưa kiểm tra

Một tích hợp có thể nhận webhook tự động từ vendor. Nếu bất kỳ client nào gọi được endpoint rồi gửi `vendorStatus=ACTIVE`, họ có thể mở lại luồng chia sẻ trái phép.

### 25.1. Các kiểm soát cần thiết

- Xác minh **chữ ký hoặc cơ chế authentication** theo tài liệu vendor, secret/certificate từ nguồn an toàn.
- Chống replay bằng timestamp, nonce hoặc event ID phù hợp.
- Ràng buộc thông báo với **vendor account/tenant thật**.
- Parse schema có allowlist, giới hạn kích thước.
- Idempotent khi vendor retry.
- Không log toàn bộ payload chứa dữ liệu cá nhân hoặc secret.
- Không tự chuyển `SUSPENDED` sang `ACTIVE` chỉ theo một event “resolved”.
- Ghi ticket và yêu cầu phê duyệt recovery dựa trên bằng chứng.
- Có cơ chế khẩn cấp cô lập vendor khi nguồn thông báo không tin cậy nhưng có rủi ro cao, theo quy trình đã thiết kế.

### 25.2. State transition nên có điều kiện

```text
ACTIVE
  -> INVESTIGATING
  -> SUSPENDED / CONTAINMENT_ACTIVE
  -> RECOVERY_VALIDATION
  -> ACTIVE  [chỉ khi kiểm tra và phê duyệt thành công]
  -> MONITORING
```

Mô hình thực có thể cần các nhánh `RETIRED`, `CLOSED`, partial suspend theo service/purpose; **một trạng thái toàn vendor có thể quá rộng**. Cần model scope theo tenant/service/sharing activity để tránh tắt mọi luồng không liên quan.

## 26. Điều kiện bật lại vendor: “vendor nói đã fix” chưa đủ

Trước khi resume cần bằng chứng phù hợp rủi ro:

1. Sự cố đã được containment, tài khoản bị chiếm và persistence được xử lý.
2. Secret/token liên quan đã được rotate/revoke/đối soát.
3. Vendor đã xác nhận phạm vi ảnh hưởng theo dữ kiện có sẵn và cập nhật phần chưa rõ.
4. Những bản ghi bị sửa/mất được sửa hoặc có kế hoạch reconciliation với người bị ảnh hưởng.
5. Control gây lỗi đã được sửa và kiểm thử.
6. Subprocessor và remote access liên quan được đánh giá.
7. Privacy/Legal review đã xử lý quyết định thông báo và việc tiếp tục xử lý.
8. Retention, DSAR và những yêu cầu xóa/hạn chế đang mở được kiểm tra.
9. Data contract, purpose/recipient/field allowlist không bị mở rộng tùy tiện.
10. Rollback và giám sát sau resume được chuẩn bị.
11. Người có thẩm quyền phê duyệt phần scope được phép mở lại.
12. Có bằng chứng nội bộ rằng outbound network thực sự đi đúng đích.

**Không đợi mọi hoạt động hậu kiểm hoàn tất** nếu có thể mở lại một phạm vi an toàn với điều kiện và giám sát phù hợp; nhưng không bỏ qua những điều kiện **thiết yếu** còn chưa được đáp ứng.

### 26.1. Không xem chứng nhận là bằng chứng fix cụ thể

Một chứng chỉ bảo mật hoặc báo cáo kiểm toán độc lập hữu ích cho đánh giá tổng thể, nhưng không tự chứng minh root cause của sự cố mới đã được xử lý hoặc credential cũ đã bị vô hiệu hóa.

Yêu cầu **evidence theo nguyên nhân và hệ thống ảnh hưởng**, có thể gồm kiểm thử, log, report redacted hoặc xác nhận của bên kiểm chứng phù hợp. Không nhất thiết yêu cầu vendor công khai mọi bí mật nội bộ; thông tin cần đủ để ra quyết định rủi ro.

## 27. Root Cause Analysis (RCA) và CAPA

**RCA** tìm nguyên nhân và đường phát sinh sự cố. **CAPA** (Corrective and Preventive Actions) quy định hành động sửa và phòng ngừa, với owner và bằng chứng.

Ví dụ:

| Root cause hoặc yếu tố góp phần | Corrective action | Preventive control |
| --- | --- | --- |
| Token vendor quá rộng | Thu hồi/rotate, hạn audience/scope | Identity riêng, review secret và token TTL |
| SDK gửi PII không thuộc hợp đồng | Tắt event, giảm payload | Network/contract tests trong CI |
| Support account quyền vĩnh viễn | Thu hồi, thay JIT | Role/ticket scope, recertification |
| Backup phục hồi trạng thái đã rút consent | Reconcile decision logs | Restore test với rights replay |
| Không biết subprocessor nào xử lý | Bổ sung vendor facts/map | Contract/change notification và review |
| Logging full request body | Redact/purge theo chính sách | Log safe-by-default và test |
| Offboarding chỉ tắt dashboard | Thu hồi API, webhook, queues | Offboarding checklist có runtime evidence |
| Chậm xác định affected subjects | Xây indexed data lineage | Incident-ready data catalog & scoped query |
| Vendor không có contact khẩn | Thiết lập contact có xác thực | Periodic incident exercise |

**Không đóng CAPA vì ticket đổi sang `DONE`**. Nên có tiêu chí kiểm chứng, chủ sở hữu và trigger rà soát khi service, code hoặc vendor thay đổi.

## 28. Đo lường hiệu quả quy trình ứng phó

| Chỉ số | Ý nghĩa | Cảnh báo khi diễn giải |
| --- | --- | --- |
| Thời gian từ báo vendor đến xác thực nguồn | Chất lượng escalation | Không chỉ tối ưu tốc độ mà bỏ nguồn tin |
| Thời gian đến containment scoped | Năng lực giảm rủi ro | Tốc độ không chứng minh scope đúng |
| Tỷ lệ vendor có incident contact cập nhật | Mức sẵn sàng | Có contact không bảo đảm phản hồi |
| Tỷ lệ incident có timeline và source confidence | Khả năng giải trình | Cần đối chiếu sự kiện thực |
| Tỷ lệ affected datasets có data lineage | Độ bao phủ | Bản đồ có thể chưa bao gồm SDK/log |
| Tỷ lệ quyết định thông báo có legal review | Kiểm soát nghĩa vụ | Không suy mọi incident đều phải báo |
| Tỷ lệ key/remote grant được thu hồi có evidence | Containment thực sự | Registry change không bằng runtime |
| Số rights requests còn chờ vendor | Tác động tới chủ thể | ACK khác hoàn thành |
| Tỷ lệ vendor được resume có validation record | An toàn khôi phục | Evidence phải liên quan root cause |
| Tỷ lệ CAPA test lại thành công | Ngăn tái diễn | Test phải bao quát luồng thật |
| Số luồng SDK/egress ngoài register | Rủi ro bên nhận ẩn | Phải xem cả browser/mobile |
| Số sự cố được gắn “không ảnh hưởng” rồi đổi kết luận | Chất lượng triage | Cập nhật kết luận có thể là điều tra trưởng thành |

Đừng tối ưu KPI bằng cách **giảm số incident được ghi nhận**. Việc phát hiện sớm các tín hiệu đáng tin và ghi đúng mức bất định thường tốt hơn bỏ sót.

## 29. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Vendor có chứng nhận nên không thể bị lộ” | Bỏ qua kiểm chứng | Dựa trên facts và phạm vi sự cố |
| “Vendor breach nghĩa là tất cả dữ liệu bị lộ” | Truyền thông sai, nguồn lực lãng phí | Phân loại confirmed/possible/unknown |
| Chỉ nhìn exfil, bỏ integrity/availability | Bỏ tác động tới chủ thể | Đánh giá CIA và privacy harms |
| Chờ vendor RCA cuối mới containment | Tiếp tục phát dữ liệu có nguy cơ | Bảo vệ theo evidence/risk hiện có |
| Tắt mọi service vì một SDK phụ lỗi | Gián đoạn dịch vụ cần thiết | Scoped containment, fallback đã duyệt |
| Email nghi phishing được coi là chỉ dẫn vendor | Có thể bị chiếm tài khoản | Xác minh nguồn qua kênh tin cậy |
| Gửi full PII để vendor tự lọc | Tạo disclosure mới | Truy vấn/đối soát theo phạm vi |
| Lấy hợp đồng thay đánh giá luật | Có thể sai nghĩa vụ | Legal review theo vai trò, luật và thời điểm |
| Dùng một deadline cho mọi vụ | Thông báo chậm hoặc sai | Theo luật, vai trò, thời điểm, contract |
| Công bố “no risk” khi còn unknown | Mất tính trung thực | Nêu mức bất định và cập nhật |
| Coi vendor ACK là đã xóa | Rights request chưa xử lý | Theo dõi execution evidence |
| Vendor “resolved” là tự mở lại | Credential/policy có thể vẫn nguy hiểm | Recovery validation và phê duyệt |
| Rotate token nhưng không đóng remote session | Vẫn còn đường truy cập | Inventory toàn bộ grants/sessions |
| Chỉ tắt API, quên SDK/queue | Tiếp tục chia sẻ | Egress, event, browser checks |
| Fallback vendor chưa được duyệt | Disclosure mới ngoài scope | Approved fallback register |
| Full request logging để điều tra | Tạo bản sao PII mới | Metadata tối thiểu, chain-of-custody |
| Restore backup rồi gửi lại marketing đã rút | Dùng dữ liệu không còn điều kiện | Rights/choice replay và send-time gate |
| Không rà subprocessor | Mất dấu nơi dữ liệu đi | Vendor chain, dataflow, contract |
| Data owner không tham gia | Không biết field/subject nào ảnh hưởng | RACI và data lineage |
| Privacy owner tự được cho phải quyết mọi việc | Mơ hồ thẩm quyền | Xác định owner, reviewer, approver |
| Dùng số record làm severity duy nhất | Bỏ qua dữ liệu đặc biệt/tác động | Contextual privacy harm assessment |
| Công khai forensic report không redaction | Lộ thêm dữ liệu/đường tấn công | Need-to-know và disclosure control |
| Đóng incident không có CAPA test | Lỗi tái diễn | Owner, evidence, review trigger |

## 30. Bài tập tình huống

### Bài tập 1 – Thông báo chung từ vendor

**Bối cảnh:** Vendor email nói “hoạt động bất thường”, chưa biết tenant nào bị ảnh hưởng.

**Yêu cầu:** Liệt kê 10 câu hỏi cần gửi, phân biệt fact/claim/unknown, đề xuất containment sơ bộ và communication nội bộ.

*Gợi ý:* Không kết luận lộ dữ liệu khi chỉ có advisory; vẫn kiểm tra credentials và các luồng đang chạy.

### Bài tập 2 – Credential vendor bị lộ

**Bối cảnh:** API key gửi SMS có quyền gửi hàng loạt và xem logs, nghi bị lộ.

**Yêu cầu:** Phân tích phạm vi, rotation/revocation, session, audit, tác động tới người dùng và cách kiểm chứng key cũ không còn dùng được.

*Gợi ý:* Tách scope read/send/admin; không coi việc đổi key trong config là bằng chứng key cũ đã bị revoke.

### Bài tập 3 – Vendor ransomware, chưa có exfil

**Bối cảnh:** Dữ liệu tiến độ lưu tại một processor không truy cập được, vendor nói chưa có bằng chứng dữ liệu bị tải ra.

**Yêu cầu:** Đánh giá confidentiality/integrity/availability, ảnh hưởng tới người học, nguồn backup, quyền và nghĩa vụ thông báo cần xem.

*Gợi ý:* Không có exfil được xác nhận không đồng nghĩa không có privacy harm.

### Bài tập 4 – Incident ở subprocessor

**Bối cảnh:** Nhà thầu phụ của email vendor bị xâm nhập. Vendor chính chuyển tiếp một thông báo không có field scope.

**Yêu cầu:** Vẽ chuỗi recipient, đầu mối phải cung cấp facts, tài liệu/hợp đồng cần xem và cách đối chiếu dữ liệu thật.

*Gợi ý:* Không để trách nhiệm rơi vào khoảng giữa vendor và subprocessor.

### Bài tập 5 – Đội marketing muốn tự chuyển vendor

**Bối cảnh:** Nhà cung cấp A bị suspend, nhóm Marketing muốn xuất toàn bộ email sang nhà cung cấp B chưa review.

**Yêu cầu:** Đề xuất approved fallback, dữ liệu tối thiểu, quyền, recipient role, retention và điều kiện trước khi gửi.

*Gợi ý:* Incident không phải lý do bỏ qua đánh giá dữ liệu và bên nhận.

### Bài tập 6 – SDK gửi email băm ngoài mục đích

**Bối cảnh:** SDK bị cấu hình sai gửi hashed email, device ID và URL khóa học sang một endpoint mới.

**Yêu cầu:** Thiết kế network inspection, phân tích khả năng liên kết, containment, vendor facts, notice/choice review và CAPA.

*Gợi ý:* Hash email không tự trở thành vô danh.

### Bài tập 7 – Công cụ AI bị lộ prompt

**Bối cảnh:** Vendor AI báo lộ logs suy luận, một số ticket chứa sức khỏe và dữ liệu người thứ ba.

**Yêu cầu:** Phân tích loại dữ liệu, mục đích inference/monitoring/training, ảnh hưởng, quyền, hợp đồng, quyền hạn nhân viên và khả năng xóa.

*Gợi ý:* Prompt/log/embedding có thể là các bản sao cần quản lý riêng.

### Bài tập 8 – Thông báo chưa đủ dữ kiện

**Bối cảnh:** Vendor có hai bản update mâu thuẫn: đầu tiên “không ảnh hưởng dữ liệu khách hàng”, sau đó xác nhận có truy cập metadata.

**Yêu cầu:** Lập timeline có source confidence, phương án quyết định lại notification và nội dung cập nhật trung thực.

*Gợi ý:* Không xóa ghi chú cũ; bổ sung thông tin mới cùng lý do thay đổi kết luận.

### Bài tập 9 – Khôi phục backup và quyền đã rút

**Bối cảnh:** Sau restore, bảng consent ở thời điểm trước khi học viên rút đăng ký bản tin được phục hồi.

**Yêu cầu:** Đề xuất rights replay, worker gate, reconciliation, test tích hợp và bằng chứng khôi phục an toàn.

*Gợi ý:* DB restore thành công không đủ cho privacy recovery.

### Bài tập 10 – Người dùng yêu cầu dữ liệu vụ sự cố

**Bối cảnh:** Học viên hỏi mình có bị ảnh hưởng không, vendor chỉ cung cấp tenant và thời gian, không có danh sách email chính xác.

**Yêu cầu:** Xác định câu trả lời trung thực, cách xây affected set theo data lineage, những gì chưa biết và quy trình quyền.

*Gợi ý:* Tránh trả lời “không bị ảnh hưởng” chỉ vì chưa có danh sách.

### Bài tập 11 – Thiết kế incident gate bằng Java

**Bối cảnh:** Worker chỉ kiểm tra `vendor.active=true` từ cache được tạo tuần trước rồi gửi nguyên `UserEntity` trong retry.

**Yêu cầu:** Thiết kế `VendorSendGuard`, cache invalidation, send-time check, DTO allowlist, recipient fixed adapter và JUnit tests.

*Gợi ý:* Trạng thái vendor và approval purpose cần được kiểm tra, không tự dùng permit cũ.

### Bài tập 12 – Vendor RCA và tiêu chí bật lại

**Bối cảnh:** Vendor nói “issue fixed”, nhưng chưa có bằng chứng thu hồi key hoặc kiểm tra subprocessor.

**Yêu cầu:** Lập recovery checklist, phân biệt blocker với CAPA hậu kiểm, xác định approver và điều kiện mở lại có phạm vi.

*Gợi ý:* Bật lại chỉ phần kiểm chứng đủ; không coi email resolved là evidence toàn diện.

## 31. Checklist ứng phó sự cố nhà cung cấp

### Trước sự cố

- [ ] Vendor/processor/subprocessor inventory có owner, contact khẩn và cách xác minh danh tính.
- [ ] Data-flow và purpose-to-recipient mapping phản ánh hệ thống/SDK/queue/cloud thật.
- [ ] Đã xác định data categories, độ nhạy, nhóm chủ thể, retention và nơi xử lý.
- [ ] Hợp đồng và điều khoản incident có kênh, nội dung, trách nhiệm và hỗ trợ phù hợp.
- [ ] Tổ chức có owner xác định nghĩa vụ pháp luật theo role và vùng áp dụng.
- [ ] Tài khoản vendor, API key, quyền remote, webhook và token có inventory/thu hồi.
- [ ] Có phương án fallback đã đánh giá trước cho chức năng thiết yếu khi cần.
- [ ] Có quy trình evidence, chain-of-custody, retention và access hạn chế.
- [ ] Có diễn tập sự cố ở vendor và kiểm thử thu hồi/bật lại theo phạm vi.

### Khi phát hiện

- [ ] Advisory đã được xác thực nguồn, incident có ID và timeline.
- [ ] Đã tách confirmed facts, vendor claims, hypotheses và unknowns.
- [ ] Đã xác định service, tenant, subprocessor, region và khoảng thời gian liên quan.
- [ ] Đã xem tác động tới confidentiality, integrity, availability và quyền riêng tư.
- [ ] Đã hỏi vendor về payload/fields, logs, access, exfil, deletion và recovery.
- [ ] Đã áp dụng containment scoped phù hợp mức bất định và rủi ro.
- [ ] Token, remote access, SDK, queue, export và outbound được kiểm tra.
- [ ] Incident Commander, Data Owner, Privacy, Legal, Vendor Owner đã tham gia đúng nhiệm vụ.
- [ ] Mỗi deadline/notification duty được rà soát theo luật/hợp đồng và nguồn thời gian.
- [ ] Đã xác định/ước lượng affected subjects theo dữ liệu tối thiểu và nguồn tin cậy.
- [ ] Thông tin cho người dùng/authority nếu cần đúng tình trạng bằng chứng.
- [ ] Forensic evidence được bảo vệ và không tạo disclosure PII tràn lan.
- [ ] Quyền và yêu cầu đang mở của chủ thể được tính tới trong containment.

### Khi phục hồi và đóng

- [ ] Vendor containment và phạm vi ảnh hưởng có bằng chứng phù hợp.
- [ ] Credential/session/grant liên quan đã revoke/rotate và có test runtime.
- [ ] Data integrity, availability và bản sao được đối soát.
- [ ] Quyền, lựa chọn, xóa/hạn chế sau snapshot được tái áp khi restore.
- [ ] SDK, worker, queue/retry, webhook, recipient allowlist được kiểm thử trước resume.
- [ ] Fallback mới không dùng recipient chưa được đánh giá.
- [ ] Vendor/subprocessor xử lý retention và rights theo nghĩa vụ, có trạng thái thật.
- [ ] Đã xem các thông báo bổ sung nếu phạm vi thay đổi.
- [ ] Privacy/Legal review các nghĩa vụ và hành động chưa hoàn tất.
- [ ] Người/cấp có thẩm quyền phê duyệt scope mở lại và điều kiện giám sát.
- [ ] RCA có nguyên nhân, yếu tố góp phần và bằng chứng; CAPA có owner và tiêu chí kiểm tra.
- [ ] Vendor risk/contract và data inventory được cập nhật khi cần.
- [ ] Không ghi `CLOSED` nếu các phần quan trọng chưa xong mà không có owner theo dõi.
- [ ] Audit incident và bằng chứng có quyền/retention tương xứng; không giữ full PII tùy tiện.

## 32. Tổng kết

1. **Sự cố nhà cung cấp không tự đồng nghĩa mọi dữ liệu cá nhân bị lộ, và outage không tự vô hại**. Cần xem tính bí mật, toàn vẹn, sẵn sàng và ảnh hưởng thực tế tới chủ thể.
2. **Vendor notice là đầu vào điều tra, không phải kết luận cuối.** Phải xác thực, phân biệt fact/claim/unknown và cập nhật khi có chứng cứ mới.
3. **Tổ chức cần biết chuỗi xử lý:** vendor, subprocessor, tenant, field, nơi lưu, log, backup, quyền remote và mục đích xử lý tiếp.
4. **Containment đúng phạm vi** ngăn dữ liệu tiếp tục rời hệ thống, nhưng không tự cắt dịch vụ thiết yếu có phương án hợp lệ; fallback cũng là một luồng chia sẻ cần đánh giá.
5. **Thông báo pháp lý phụ thuộc vai trò, loại sự cố, luật áp dụng, thời điểm và rủi ro.** Không tự dùng một deadline hoặc kết luận cho mọi sự cố.
6. **Phối hợp Security, Privacy, Legal, Data Owner, Vendor Owner và Engineering** cần có trách nhiệm, evidence và quyền phê duyệt rõ.
7. **Khôi phục phải được kiểm chứng:** key đã thu hồi, dữ liệu đúng, policy còn hiệu lực, queue/SDK ngừng gửi sai và quyết định xóa/rút lựa chọn không bị phục hồi ngược.
8. **Thành công không chỉ là dịch vụ xanh trở lại:** phải bảo vệ quyền chủ thể, xử lý bên nhận, hoàn tất thông báo/nghĩa vụ, điều tra nguyên nhân và kiểm thử phòng ngừa tái diễn.

> **Câu hỏi tổng kết:** “Nếu vendor ngừng hoạt động hoặc bị truy cập trái phép ngay lúc này, chúng ta biết chính xác **dữ liệu cá nhân nào của ai** đang ở đó, có thể **ngừng và xác minh luồng nhận** ra sao, có đủ bằng chứng để **quyết định nghĩa vụ và bảo vệ người dùng** không, và ai chịu trách nhiệm **kiểm chứng phục hồi** trước khi chia sẻ tiếp?”
