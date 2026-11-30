# Đánh giá rủi ro khi chuyển dữ liệu

> **Chương:** Chuyển dữ liệu xuyên biên giới  
> **Phạm vi:** Đánh giá rủi ro đối với **cá nhân** và điều kiện quản trị khi dữ liệu cá nhân được chuyển, lưu trữ, truy cập hoặc xử lý qua biên giới, bao gồm cloud, SDK, API, AI, đối tác, nhà thầu phụ và truy cập hỗ trợ từ xa. Bài học kết nối với Privacy by Design/Default, giới hạn mục đích, tối thiểu hóa, minh bạch, quyền của chủ thể, kiểm soát chia sẻ, lưu giữ/xóa và đánh giá tác động quyền riêng tư.

> **Lưu ý pháp lý:** Nội dung là tài liệu học tập, không phải ý kiến pháp lý cho một giao dịch. Luật và cơ chế chuyển dữ liệu phải được kiểm tra theo **ngày, phạm vi lãnh thổ, nguồn dữ liệu, vai trò các bên, ngành và loại dữ liệu**. Ví dụ Việt Nam/EU bên dưới dựa trên tài liệu được đối chiếu tại **30/11/2026**; dự án thực cần Legal/Privacy xác nhận quy định và hướng dẫn hiện hành trước khi xử lý.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **chuyển dữ liệu xuyên biên giới** không chỉ là thao tác upload file ra nước ngoài; việc dùng nền tảng ở nước ngoài, replication, CDN, SDK hoặc remote access cũng có thể cần đánh giá theo luật cụ thể.
2. Phân biệt **đánh giá rủi ro chuyển dữ liệu** (risk assessment), **đánh giá tác động chuyển dữ liệu** theo thủ tục luật áp dụng, **Transfer Impact Assessment – TIA** trong bối cảnh GDPR và **PIA/DPIA**; tránh coi các tên gọi là cùng một biểu mẫu.
3. Lập bản đồ **exporter → importer → subprocessor → onward recipient**, xác định dữ liệu, quốc gia, hoạt động, mục đích, quyền truy cập, retention và đường thực tế.
4. Phân tích rủi ro đối với cá nhân: tiếp cận trái phép, giám sát, sử dụng sai mục đích, khó thực hiện quyền, tái nhận diện, phân biệt đối xử, mất tính toàn vẹn và không thể xóa.
5. Đánh giá các biến số quốc gia/vùng nhận: **luật và thực tiễn tiếp cận dữ liệu, khả năng yêu cầu khắc phục, cơ quan giám sát, yêu cầu địa phương**, không tự đánh giá một quốc gia “an toàn” chỉ bằng cảm nhận.
6. Xác định mức **inherent risk**, biện pháp kỹ thuật/hợp đồng/tổ chức, **residual risk** và những điểm không được giải quyết chỉ bằng điểm số.
7. Phân biệt cơ chế pháp lý cho phép chuyển với **biện pháp giảm rủi ro thực tế**, nhất là adequacy, SCC, BCR và supplementary measures khi GDPR áp dụng.
8. Lập hồ sơ chuyển dữ liệu, register, quyết định `APPROVE_SCOPED` / `REVIEW_REQUIRED` / `SUSPEND` với bằng chứng và owner.
9. Xây dựng guard minh họa bằng YAML, PostgreSQL, Java 17/Spring Boot và kiểm thử API/SDK/worker, không dùng mã nguồn để tự động “phán quyết hợp pháp”.
10. Nhận biết trigger rà soát: recipient, quốc gia, trường dữ liệu, mục đích, subprocessor, khóa mã hóa, luật, sự cố và quyền chủ thể thay đổi.

## 1. Tình huống mở đầu: cloud ở nước ngoài, khóa ở trong nước

Một nền tảng học tập thu email, tiến độ, điểm bài kiểm tra và nhật ký sử dụng từ người học tại Việt Nam. Nhóm Product muốn:

- Lưu hồ sơ trong một cloud region ngoài Việt Nam để tăng khả năng sẵn sàng.
- Gửi thống kê sự kiện cho nhà cung cấp analytics ở nước ngoài qua SDK.
- Cho đội hỗ trợ ở một quốc gia khác truy cập khi có ticket.
- Chuyển lịch sử học chi tiết sang nhà cung cấp AI để gợi ý khóa học.
- Sao lưu dữ liệu ở region khác trong cùng tập đoàn cung cấp cloud.

Nhóm kỹ thuật nói: “Tất cả đều dùng TLS và mã hóa at rest. Không có rủi ro.” Nhóm pháp chế nói: “Chỉ cần có hợp đồng với cloud.” Cả hai nhận định đều **chưa đủ dữ kiện**.

Cần biết cụ thể:

1. Dữ liệu nào đi theo **từng nhánh**? Event SDK có ID học viên hay chỉ số tổng hợp?
2. Ai là bên gửi và bên nhận, ai quyết định mục đích? Nhà cung cấp có dùng dữ liệu cho purpose riêng?
3. Ai thực sự có thể **giải mã hoặc truy cập plaintext**, gồm nhân viên hỗ trợ và subprocessor?
4. Những quốc gia/vùng nào tham gia **lưu, xử lý, remote access, log, backup, onward transfer**?
5. Pháp luật nào áp dụng và yêu cầu gì về **hồ sơ, điều kiện, thông tin, cơ chế chuyển, quyền**?
6. Có thể đạt mục đích bằng **dữ liệu tổng hợp, ít trường hơn, xử lý tại nguồn hoặc lưu trong region phù hợp** không?
7. Nếu cá nhân muốn xem/sửa/xóa hoặc phản đối hoạt động thuộc quyền được áp dụng, hệ thống/recipient có thực hiện được không?
8. Nếu bên nhận bị buộc cung cấp dữ liệu theo luật nước sở tại, control nào có hiệu quả trong tình huống cụ thể?
9. Khi có sự cố, rủi ro có tác động đến ai, nghiêm trọng đến mức nào?
10. Ai có thẩm quyền chấp nhận **rủi ro còn lại trong phạm vi được phép**, ai có quyền dừng luồng?

Đánh giá rủi ro là **bài kiểm tra một luồng thực tế**, không phải lá phiếu chung cho một nhà cung cấp hoặc một quốc gia.

## 2. Cross-border transfer là gì, và khi nào cần xem xét?

Về mặt vận hành, một luồng đáng đưa vào inventory có thể gồm:

- Chuyển file hay database từ server nội địa sang server nước ngoài.
- Gửi API payload từ ứng dụng đến một tổ chức ở nước ngoài.
- Dùng **nền tảng ở nước ngoài** để xử lý dữ liệu được thu trong nước.
- Cloud backup, disaster recovery, object replication hoặc log shipping sang region khác.
- Nhân viên/nhà thầu ở quốc gia khác truy cập hỗ trợ, điều tra lỗi, quản trị tài khoản hoặc xem màn hình.
- SDK/pixel chạy trong browser/mobile gửi trực tiếp IP, device ID, URL, hashed email hoặc event cho bên nhận nước ngoài.
- Kết hợp dữ liệu vào warehouse quốc tế, AI inference, training hoặc embedding service.
- Bên nhận trực tiếp chuyển tiếp tới **subprocessor** ở vùng khác.
- Công khai profile trên Internet; ngoài rủi ro công khai, cần phân tích riêng liệu đây có là transfer theo định nghĩa pháp luật áp dụng.

**Không khẳng định mọi hình thức truy cập từ nước ngoài đều luôn được luật mọi nơi định nghĩa là một “transfer” theo cùng điều khoản.** Một ví dụ có thể thuộc phạm vi vận hành để đánh giá rủi ro nhưng không thuộc một định nghĩa pháp lý chuyển dữ liệu trong trường hợp cụ thể. Phải tách hai lớp.

### 2.1. Phân biệt vị trí dữ liệu và khả năng tiếp cận

| Tình huống | Câu hỏi cần xem |
| --- | --- |
| DB đặt tại Việt Nam, support từ nước ngoài có quyền đọc | Remote access có thuộc phạm vi chuyển theo luật liên quan? Ai thấy plaintext? |
| DB đặt tại nước ngoài, staff Việt Nam quản trị | Vùng lưu/backup, vendor và điều kiện pháp lý gì? |
| Khóa mã hóa do exporter giữ | Bên nhận có thể xử lý plaintext hoặc metadata nào? |
| Vendor chỉ giữ ciphertext | Ai giữ khóa, có thể liên kết dữ liệu/metadata không? |
| Cloud region nội địa nhưng telemetry gửi ra nước ngoài | Network, SDK, APM/log, support và subprocessor nào? |
| Dữ liệu đã pseudonymize nhưng liên kết được | Có thể vẫn là dữ liệu cá nhân; ai có khả năng kết hợp? |
| Dữ liệu tổng hợp đã giảm nhận diện | Nhóm nhỏ, truy vấn lặp hoặc dữ liệu nền có cho tái nhận diện không? |

**Data residency không đồng nghĩa data access residency.** Tên region trên hợp đồng không đủ chứng minh toàn bộ processing và hỗ trợ được giới hạn ở đó.

## 3. Ba loại đánh giá thường bị nhầm lẫn

| Khái niệm | Câu hỏi trọng tâm | Đầu ra |
| --- | --- | --- |
| **Cross-border privacy risk assessment** | Hoạt động gây hại gì cho cá nhân và giảm bằng biện pháp nào? | Risk register, phương án, bằng chứng và residual risk |
| **Hồ sơ đánh giá tác động chuyển dữ liệu theo luật Việt Nam khi áp dụng** | Hoạt động có thuộc diện phải lập/nộp, cập nhật hồ sơ theo quy định hiện hành không? | Hồ sơ/phụ lục và thủ tục theo mẫu, phạm vi, ngoại lệ luật |
| **Transfer Impact Assessment – TIA (bối cảnh GDPR)** | Với cơ chế chuyển được chọn, liệu môi trường pháp luật/thực tiễn ở nước nhận có ảnh hưởng đến hiệu quả bảo đảm và cần biện pháp bổ sung không? | Đánh giá transfer cụ thể, luật/thực tiễn, safeguards và kết luận |
| **PIA/DPIA** | Một hoạt động xử lý ảnh hưởng quyền/tự do như thế nào trong vòng đời, phải đánh giá khi nào? | Đánh giá tác động privacy/xử lý theo khung áp dụng |
| **Vendor security assessment** | Nhà cung cấp có kiểm soát security đủ cho rủi ro hệ thống? | Security evidence, remediation, contract inputs |

Chúng **có thể dùng chung dữ kiện**, nhưng **không tự thay nhau**. Ví dụ, một điểm risk nội bộ thấp không tự chứng minh một hồ sơ pháp lý không cần lập. Ngược lại, đã nộp hồ sơ theo quy định không tự chứng minh mọi luồng sau này đều an toàn và đúng mục đích.

### 3.1. Hai cửa quyết định độc lập

- **Cửa pháp lý:** có cơ chế, căn cứ, điều kiện, hồ sơ và thủ tục cần thiết để thực hiện hoạt động không?
- **Cửa privacy/security thực tế:** cách triển khai có bảo vệ quyền cá nhân tới mức phù hợp, giảm thiểu rủi ro còn lại và thực thi control thực không?

Một hoạt động phải xử lý các yêu cầu tương ứng của **cả hai**, không “bù” thiếu luật bằng encryption, cũng không “bù” thiết kế nguy hiểm bằng hợp đồng.

## 4. Khung pháp luật Việt Nam cần đối chiếu tại 30/11/2026

Theo cổng văn bản Chính phủ, **Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15** ban hành ngày 26/06/2025 và có hiệu lực từ **01/01/2026**. **Nghị định 356/2025/NĐ-CP** ban hành ngày 31/12/2025, cũng có hiệu lực từ **01/01/2026**, hướng dẫn một số nội dung của Luật.

Nguồn chính thức:
- [Luật số 91/2025/QH15 – Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=214590&pageid=27160).
- [Nghị định số 356/2025/NĐ-CP – Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=216387&pageid=27160).

### 4.1. Điều 20 Luật 91/2025/QH15: phân loại hoạt động

Trong các nhóm tình huống được Điều 20 mô tả có:

1. Chuyển dữ liệu cá nhân đang lưu tại Việt Nam đến hệ thống lưu trữ ở ngoài lãnh thổ Việt Nam.
2. Tổ chức/cá nhân ở Việt Nam chuyển dữ liệu cá nhân cho tổ chức/cá nhân ở nước ngoài.
3. Sử dụng **nền tảng ngoài lãnh thổ Việt Nam** để xử lý dữ liệu cá nhân thu thập tại Việt Nam trong trường hợp điều luật mô tả.

Luật cũng quy định về **hồ sơ đánh giá tác động chuyển dữ liệu cá nhân xuyên biên giới** và thời hạn gửi hồ sơ **60 ngày kể từ ngày đầu tiên chuyển** trong trường hợp thuộc diện áp dụng, **trừ các trường hợp ngoại lệ được quy định**. Có quy định về cập nhật và xử lý yêu cầu của cơ quan có thẩm quyền.

**Không biến mốc “60 ngày” thành kết luận rằng mọi luồng đều được phép chuyển ngay và không cần xem điều kiện nào khác trước đó.** Trước khi chuyển, vẫn phải đánh giá tính phù hợp của mục đích, dữ liệu, bên nhận, nghĩa vụ khác và khả năng thực hiện hồ sơ theo quy định. Việc thuộc ngoại lệ của yêu cầu **đánh giá tác động chuyển** không mặc nhiên miễn mọi nghĩa vụ bảo vệ dữ liệu.

### 4.2. Ngoại lệ và nghị định hướng dẫn không được dùng máy móc

Khoản 6 Điều 20 của Luật có những trường hợp không phải thực hiện quy định về đánh giá tác động chuyển, chẳng hạn một số trường hợp do cơ quan nhà nước có thẩm quyền thực hiện, chủ thể tự chuyển dữ liệu và các tình huống được Luật/Chính phủ xác định. Nghị định 356/2025/NĐ-CP quy định thêm các trường hợp và **điều kiện, trình tự, thành phần hồ sơ**, bao gồm biểu mẫu theo quy định.

Bài học **không coi danh sách ví dụ là tư vấn miễn trừ**. Với doanh nghiệp thật phải:

- Kiểm tra **đúng điều/khoản** của Luật và Nghị định đang có hiệu lực.
- Đánh giá điều kiện cụ thể của từng ngoại lệ, không chỉ nhìn tên hoạt động.
- Kiểm tra nghĩa vụ bảo vệ dữ liệu và những luật chuyên ngành khác.
- Xác nhận với Legal/Privacy về **mẫu hồ sơ, thời điểm, cách nộp, quy trình cập nhật và thay đổi có thể phát sinh**.
- Giữ tài liệu chứng minh lý do áp dụng hoặc không áp dụng một thủ tục.

### 4.3. Risk assessment nội bộ không phải bản sao tự động của hồ sơ pháp lý

Một `risk_score=4` hoặc tài liệu kỹ thuật tự soạn không đồng nghĩa **hồ sơ theo mẫu** mà pháp luật yêu cầu. Ngược lại, một hồ sơ đã được chuẩn bị/nộp không thay việc:

- Kiểm soát SDK, logging, backup, replication và hỗ trợ từ xa.
- Kiểm thử quyền và field data minimization.
- Rà soát recipient/subprocessor và địa bàn thật.
- Bảo vệ quyền truy cập, sửa, xóa và việc rút lựa chọn khi áp dụng.
- Theo dõi sự cố và cập nhật dữ liệu thực tế trong hồ sơ.

Nếu xử lý **dữ liệu thuộc loại quan trọng, cốt lõi, chuyên ngành hoặc chịu điều kiện khác**, phải xét mối quan hệ giữa các luật, không tự kết luận chỉ một văn bản là đủ.

## 5. Khi GDPR áp dụng: cơ chế chuyển và TIA là hai việc liên quan

GDPR Chapter V thiết lập cơ chế cho chuyển dữ liệu cá nhân tới nước thứ ba/tổ chức quốc tế trong phạm vi áp dụng, với mục tiêu bảo vệ tiếp tục theo dữ liệu.

Các công cụ có thể gồm:

- **Adequacy decision:** quyết định công nhận mức bảo vệ phù hợp đối với quốc gia/vùng/cơ chế theo phạm vi của quyết định.
- **Standard Contractual Clauses (SCCs):** bộ điều khoản mẫu được phê chuẩn cho các hoạt động chuyển thích hợp; chọn đúng module, các bên, annex và trường hợp.
- **Binding Corporate Rules (BCRs):** quy tắc ràng buộc nội bộ tập đoàn theo điều kiện được phê duyệt và hoạt động thích hợp.
- Các cơ chế/derogations khác trong trường hợp và điều kiện được quy định.

Nguồn tham khảo chính thức:
- [Ủy ban châu Âu – Rules on international data transfers](https://commission.europa.eu/law/law-topic/data-protection/international-dimension-data-protection/rules-international-data-transfers_en).
- [Ủy ban châu Âu – Standard Contractual Clauses](https://commission.europa.eu/law/law-topic/data-protection/international-dimension-data-protection/standard-contractual-clauses-scc_sw).
- [EDPB – Recommendations 01/2020 về biện pháp bổ sung cho transfer tools](https://www.edpb.europa.eu/public-consultations/recommendations-012020-on-measures-that-supplement-transfer-tools-to-ensure_en).

### 5.1. TIA: điều khoản hợp đồng có thật sự hiệu quả tại nơi nhận?

Khi dùng một cơ chế phù hợp như SCC trong bối cảnh cần đánh giá, không chỉ kiểm tra **đã ký chưa**. Cần xem:

1. Bên nhận là ai, ở đâu, vai trò gì?
2. Dữ liệu và mục đích nào được chuyển?
3. Luật và thực tiễn tại nơi nhận có thể ảnh hưởng việc tuân thủ các cam kết?
4. Cơ quan có thẩm quyền ở nơi nhận có những quyền yêu cầu/truy cập nào liên quan?
5. Chủ thể dữ liệu có cơ chế bảo vệ/quyền khắc phục hiệu quả trong bối cảnh đó không?
6. Biện pháp bổ sung **kỹ thuật, hợp đồng, tổ chức** có thực sự giảm rủi ro đó không?
7. Có thể bảo đảm mức bảo vệ yêu cầu cho transfer cụ thể không?
8. Phải ngừng/chuyển phương án nếu không có biện pháp hiệu quả trong tình huống không?

**SCC không phải bùa miễn rủi ro**; encryption cũng không tự có hiệu quả nếu importer có khóa và buộc phải xử lý toàn bộ plaintext trong môi trường bị đánh giá. Cần căn cứ vào **bên nhận, dữ liệu, luồng, khả năng truy cập và luật/thực tiễn**.

### 5.2. Không sao chép TIA châu Âu thành thủ tục Việt Nam

Một hồ sơ TIA theo hướng dẫn EDPB không tự là hồ sơ đánh giá tác động chuyển dữ liệu theo Luật 91/2025/QH15; một bộ SCC cũng không tự thay biểu mẫu/nghĩa vụ Việt Nam.

Một tổ chức hoạt động đa quốc gia có thể cần **nhiều đánh giá song song**, với các điểm dữ liệu dùng chung nhưng kết luận pháp lý riêng.

## 6. Vẽ đường đi thật của dữ liệu, kể cả các nhánh không trực quan

```mermaid
flowchart TD
    USER[Người học tại Việt Nam] --> WEB[Web / Mobile]
    WEB --> API[Learning API]
    WEB -.-> SDK[Analytics SDK ngoài nước]
    API --> DB[(Database vùng chính)]
    API --> MAIL[Email provider nước ngoài]
    API --> QUEUE[Queue / Events]
    QUEUE --> REPORT[Warehouse / BI]
    QUEUE --> AI{AI use case được đánh giá?}
    AI -->|Chưa| BLOCK[Chưa truyền dữ liệu]
    AI -->|Đủ điều kiện| MODEL[Approved AI recipient]
    DB --> BACKUP[(Backup / Replica vùng khác)]
    DB --> SUPPORT[Remote Support nước khác]
    MAIL --> SUB[Subprocessor của email vendor]
    REPORT --> EXPORT{Xuất dữ liệu thứ cấp?}
    EXPORT -->|Chưa duyệt| STOP[Không export]
    EXPORT -->|Đủ điều kiện| ALLOW[Recipient theo scope]
    REG[Purpose + Transfer + Recipient Registry] -.-> API
    REG -.-> SDK
    REG -.-> MAIL
    REG -.-> AI
    REG -.-> BACKUP
```

Một bài đánh giá chỉ ghi “DB ở Singapore” có thể bỏ sót:

- SDK gửi dữ liệu **trực tiếp từ thiết bị**.
- Vendor/email giữ bản sao trong delivery log.
- Service A chuyển log đến observability provider ở region khác.
- Support remote xem plaintext trong buổi gọi.
- Kỹ sư dùng dữ liệu production để debug trong notebook cá nhân.
- Warehouse export sang dashboard khách hàng toàn cầu.
- AI vendor dùng prompt cho mục đích riêng theo điều khoản khác.
- Subprocessor có quyền từ region khác.
- Backup/recovery failover tự chuyển nơi lưu.

**Inventory phải mô tả cả những gì có khả năng xảy ra và đã xảy ra**, và đánh dấu chưa xác minh khi thiếu evidence.

## 7. Transfer register: bản ghi cho từng hoạt động, không chỉ từng quốc gia

Một tập đoàn có nhiều dịch vụ ở cùng một nước nhưng xử lý dữ liệu cho mục đích khác nhau. Ngược lại một nhà cung cấp có thể xử lý cùng dữ liệu ở nhiều vùng và qua nhiều subprocessor.

### 7.1. Thông tin cần thu

| Thuộc tính | Ví dụ/ý nghĩa |
| --- | --- |
| `transfer_activity_id` | Mã ổn định của từng hoạt động |
| `source_processing_purpose` | Mục đích đã đánh giá của bên gửi |
| `exporter` / `importer` | Pháp nhân, service, vai trò và owner |
| `onward_recipients` | Nhà xử lý tiếp, người nhận phụ và purpose |
| `subject_groups` | Người học, trẻ em, nhân viên, khách hàng |
| `data_categories` / `fields` | Loại/trường, dữ liệu suy luận, thông tin đặc biệt |
| `record_scope` | Đối tượng, tenant, số bản ghi, khoảng thời gian |
| `processing_operations` | Lưu, đọc, suy luận, huấn luyện, gửi, sao lưu |
| `locations` | Vùng lưu, xử lý, remote admin, backup và support |
| `access_to_plaintext` | Ai có khóa/khả năng xem nội dung và metadata |
| `transfer_trigger` | Event/SDK/API/worker/backup schedule |
| `legal_review_ref` | Kết luận cơ chế và nghĩa vụ pháp lý theo phạm vi |
| `risk_review_ref` | Đánh giá rủi ro riêng cho transfer |
| `agreement/safeguard_refs` | Hợp đồng, biện pháp đã triển khai |
| `notice/choice/rights_ref` | Minh bạch, điều kiện và thực thi quyền |
| `retention/deletion_ref` | Thời gian và điểm kết thúc tại importer |
| `owner/approval/version` | Trách nhiệm, hiệu lực, lịch sử |
| `runtime_evidence` | Network logs, data contract, test và audit |
| `review_triggers` | Thay đổi quốc gia, subprocessor, khóa, mục đích |

### 7.2. Không tự điền `risk=LOW` cho một country

Quốc gia là **một chiều của rủi ro**, không phải kết luận toàn bộ. Hai luồng tới cùng quốc gia có thể rất khác:

- Luồng A: báo cáo aggregate thật sự không thể nhận diện sau đánh giá, không có dữ liệu cá nhân cần chuyển.
- Luồng B: full profile của trẻ em và sức khỏe, bên nhận thấy plaintext, có quyền dùng tiếp rộng.
- Luồng C: ciphertext được tạo ở nguồn, importer không nắm khóa nhưng vẫn có metadata và khả năng xử lý cần xem.

Kết quả đánh giá dựa vào **các thuộc tính của luồng**, không lấy điểm bình quân của quốc gia để quyết định cho cả ba.

## 8. Phân tích mục đích, tính cần thiết và phương án không chuyển

Trước khi hỏi “có thể chuyển hợp pháp theo cơ chế nào?”, nên hỏi **có nhất thiết phải chuyển dữ liệu cá nhân ở độ chi tiết này không?**

Ví dụ để cải thiện nội dung bài học, Product chỉ cần số hoàn thành theo khóa/tuần. Phương án:

1. Gửi full event từng người sang warehouse quốc tế.
2. Gửi event không tên nhưng UUID bền vững, có khả năng liên kết.
3. Tính aggregate trong vùng được phép rồi chuyển số liệu.
4. Không chuyển, chạy báo cáo tại nguồn và chỉ trả dashboard.
5. Dùng dữ liệu tổng hợp giả lập cho giai đoạn thử nghiệm.

Nếu mục tiêu đạt được bằng phương án 3 hoặc 4, rủi ro transfer có thể **giảm rất nhiều**, nhưng vẫn cần xác minh aggregate không cho tái nhận diện qua nhóm quá nhỏ hoặc nguồn khác.

### 8.1. Các mức giảm dữ liệu

| Chiều | Câu hỏi | Phương án giảm |
| --- | --- | --- |
| Field | Có cần email, số điện thoại, điểm chi tiết? | Field allowlist, projection, summary |
| Độ chính xác | Cần vị trí GPS/giây chính xác không? | Nhóm theo vùng/tuần |
| Định danh | Có cần ID bền vững cho importer? | Token theo purpose, aggregate phù hợp |
| Dung lượng | Cần toàn bộ dữ liệu lịch sử? | Chỉ khoảng thời gian, subset đúng nhiệm vụ |
| Tần suất | Cần stream mỗi click? | Batch aggregate có kiểm soát |
| Thời gian | Cần lưu bao lâu ở importer? | TTL và deletion contract |
| Người nhận | Có cần nhiều vendor? | Giới hạn recipient, xử lý tại nguồn |
| Mục đích tiếp | Vendor có dùng để train/marketing riêng? | Chặn independent use khi không phù hợp |

### 8.2. Không nhầm pseudonymization với anonymization

UUID, hashed email, device ID và embedding có thể **vẫn liên kết được tới cá nhân**. Pseudonymization giảm rủi ro trong một số thiết kế nhưng không tự làm dữ liệu rời khỏi phạm vi bảo vệ. Phải xem bên nhận có dữ liệu đối chiếu, khả năng suy luận và các thao tác thực tế.

## 9. Risk taxonomy: điều gì có thể gây hại cho cá nhân?

| Nhóm rủi ro | Kịch bản cụ thể | Hậu quả privacy có thể có |
| --- | --- | --- |
| Tiết lộ trái phép | Importer/vị trí remote bị xâm nhập | Phishing, gian lận, quấy rối, mất an toàn |
| Mục đích bị mở rộng | Vendor dùng progress data để quảng cáo | Mất quyền kiểm soát, profiling ngoài kỳ vọng |
| Onward transfer | Subprocessor ở nước khác nhận dữ liệu thô | Mất minh bạch và khả năng thực thi nghĩa vụ |
| Tiếp cận theo yêu cầu cơ quan nước nhận | Bên nhận phải cung cấp dữ liệu trong điều kiện luật cụ thể | Quyền riêng tư có thể bị ảnh hưởng, khó khắc phục |
| Thiếu quyền khắc phục | Cá nhân không thể xử lý khiếu nại hoặc thực thi quyền | Khó truy cập/sửa/xóa, mất kiểm soát lâu dài |
| Data localization/sector restrictions | Luồng bị giới hạn bởi luật đặc thù | Phải dừng, vi phạm, ảnh hưởng dịch vụ |
| Data integrity | Bản sao bên nhận bị sửa hoặc đồng bộ ngược | Quyết định sai về cá nhân |
| Availability | Vendor ngừng hoạt động, không có backup phù hợp | Không truy cập được tài khoản/quyền khi cần |
| Linkage/reidentification | Importer ghép events với danh tính | Giám sát, phát hiện thuộc tính riêng |
| Model inference | AI tạo điểm rủi ro học viên | Đối xử bất lợi, định kiến, thiếu giải thích |
| Retention/purpose expiry | Importer giữ và dùng sau khi purpose kết thúc | Dữ liệu tiếp tục bị xử lý ngoài phạm vi |
| Incident coordination | Vendor không cung cấp evidence/rights support | Người dùng không được bảo vệ, notification chậm |
| Cross-tenant/cloud config | Backup/public bucket lộ sang bên khác | Tiết lộ diện rộng |
| Key/secret mismanagement | Importer nắm khóa và bị yêu cầu/chiếm quyền | Encryption không bảo vệ như dự kiến |

**Risk statement tốt xuất phát từ hoạt động và tác động lên người có dữ liệu**, không chỉ “vendor chưa có ISO” hay “quốc gia A có điểm rủi ro cao”.

### 9.1. Cấu trúc risk statement

```text
Hoạt động / dữ liệu / bên nhận
  → yếu tố làm rủi ro phát sinh
  → sự kiện xử lý/tiết lộ không mong muốn
  → hậu quả cụ thể đối với nhóm chủ thể
```

Ví dụ:

> “Hệ thống gửi lịch sử học định danh của học viên trẻ em sang dịch vụ AI ở nước ngoài; importer có thể dùng dữ liệu cho training và onward recipients chưa rõ; việc liên kết lịch sử với danh tính có thể tạo hồ sơ hành vi, gây kỳ thị, mất quyền tự quyết và làm khó việc xóa dữ liệu của người học.”

Đề xuất mitigation phải giải quyết **yếu tố nguyên nhân**, chẳng hạn không gửi lịch sử thô, cấm training riêng bằng biện pháp phù hợp, xác minh onward recipients, giới hạn retention và kiểm thử thực tế.

## 10. Rủi ro quốc gia nhận: đánh giá luật và thực tiễn, không phán đoán cảm tính

### 10.1. Những yếu tố cần nghiên cứu

1. Luật liên quan đến xử lý, an ninh, giám sát và truy cập dữ liệu của cơ quan công quyền.
2. Thực tiễn yêu cầu dữ liệu đối với loại importer và loại thông tin trong use case.
3. Giới hạn, điều kiện giám sát độc lập và quyền khắc phục của người bị ảnh hưởng.
4. Mức thực thi của cơ chế bảo vệ và thỏa thuận chuyển trong bối cảnh cụ thể.
5. Khả năng importer thực hiện nghĩa vụ thông báo về yêu cầu dữ liệu khi luật cho phép.
6. Có yêu cầu lưu trữ nội địa hoặc hạn chế chuyển với dữ liệu/ngành cụ thể không.
7. Trách nhiệm pháp lý, khả năng xử lý yêu cầu của chủ thể xuyên biên giới.
8. Subprocessor, hỗ trợ từ xa và quốc gia onward khác.
9. Có sự thay đổi pháp luật, quyết định adequacy hoặc án/quyết định quản lý liên quan không.
10. Chất lượng bằng chứng từ văn bản chính thức, cơ quan giám sát, nghiên cứu và thực tiễn đã được kiểm tra.

### 10.2. Không lấy một báo cáo “Country Risk: Green” thay phân tích

Một bảng risk score của nhà cung cấp có thể làm **tín hiệu khởi đầu**, không thể thay:

- Ngành, loại dữ liệu và chính đối tượng importer.
- Mục đích và trường thực tế sẽ xử lý.
- Khả năng importer nhìn plaintext, nhận metadata hay giữ khóa.
- Hoạt động theo hợp đồng và các yêu cầu hợp pháp tại nước nhận.
- Truy cập hỗ trợ từ nước thứ ba.
- Quyền của cá nhân và đường khắc phục hiệu quả.

Một nước không có adequacy decision theo một cơ chế châu Âu **không tự đồng nghĩa mọi transfer đến đó đều bị cấm**; và có adequacy decision trong phạm vi nhất định cũng không tự xóa rủi ro security, misuse hoặc retention của một vendor cụ thể.

### 10.3. Bằng chứng và mức bất định

Nên lưu:

```text
source_ref + publication_date + accessed_at
+ applicable_jurisdiction + specific_question
+ facts_supported + limitations + reviewer
```

Với nhận định khó xác minh như “cơ quan nước nhận luôn yêu cầu dữ liệu loại này”, phải tìm căn cứ đáng tin hoặc ghi **chưa rõ**. Không thay đánh giá pháp luật bằng định kiến đối với quốc gia hoặc đối tác.

## 11. Khung đánh giá tác động theo cá nhân

Tập trung vào tác động khi xảy ra sự kiện, không chỉ tổn thất của công ty.

| Câu hỏi | Ví dụ |
| --- | --- |
| Ai có thể bị ảnh hưởng? | Người học, trẻ em, nhân viên, người giám hộ, khách hàng |
| Điều gì có thể bị suy ra? | Khả năng học tập, sức khỏe, hành vi, vị trí |
| Ai có khả năng sử dụng thông tin? | Vendor staff, hacker, nhà thầu phụ, bên nhận độc lập |
| Hậu quả trực tiếp? | Phishing, gian lận, mất an toàn, mất thông tin riêng |
| Hậu quả gián tiếp? | Kỳ thị, giám sát, quyết định bất lợi hoặc giảm cơ hội |
| Cá nhân có biết/kiểm soát không? | Notice, choice, rights, redress |
| Tác động kéo dài bao lâu? | TTL, backup, onward copies, AI artifacts |
| Có thể đảo ngược không? | Xóa thực tế, reidentification, bản sao công khai |
| Có phương án ít xâm lấn? | Aggregate, xử lý tại nguồn, giảm field |
| Bằng chứng nào chứng minh mitigation? | Test, key custody, recipient audit, rights completion |

### 11.1. Nhóm cần được xem kỹ hơn

- **Trẻ em và người dễ bị tổn thương**, có thể chịu hậu quả không cân xứng.
- **Dữ liệu nhạy cảm** hoặc suy luận có thể tạo hậu quả nghiêm trọng.
- Nhóm bị giám sát, phụ thuộc nơi làm việc hoặc tổ chức cung cấp dịch vụ.
- Người có ít khả năng thực hiện quyền hoặc yêu cầu khắc phục tại nước nhận.
- Tập dữ liệu có thể liên kết với lịch sử công khai/đối tác để nhận diện lại.

Không tự giả định một cá nhân thuộc nhóm dễ tổn thương chỉ dựa vào một thuộc tính không được chứng minh; đánh giá theo bối cảnh và quy định.

## 12. Định lượng hỗ trợ thảo luận: inherent và residual risk

Một mô hình **minh họa nội bộ**, không phải công thức pháp lý:

- **Likelihood (L):** 1 = rất khó xảy ra theo evidence, 5 = khả năng cao theo bối cảnh.
- **Severity (S):** 1 = tác động thấp, 5 = tổn hại nghiêm trọng đối với cá nhân.
- **Risk band = L × S** dùng để ưu tiên kiểm soát, **không phải xác suất 0–100%**.

| Điểm minh họa | Diễn giải nội bộ | Hành động gợi ý |
| --- | --- | --- |
| 1–4 | Ưu tiên thấp hơn, vẫn cần điều kiện hợp lệ | Kiểm soát cơ bản, review thay đổi |
| 5–9 | Cần mitigation rõ | Owner, test, monitor |
| 10–15 | Ưu tiên cao | Review chuyên sâu, giảm dữ liệu trước transfer |
| 16–25 | Cần escalation rất cao | Không bật luồng mới nếu chưa xử lý điều kiện/rủi ro |

**Điểm số và ngưỡng trên do bài học đặt để minh họa.** Không lấy `L×S≥15` làm tiêu chí pháp lý cho TIA, DPIA hoặc hồ sơ Việt Nam; những nghĩa vụ đó xuất phát từ luật và đặc điểm xử lý. Ngay cả risk score thấp cũng không thể “bù” thiếu điều kiện chuyển bắt buộc.

### 12.1. Inherent risk vs residual risk

Ví dụ transfer full history gồm học viên dưới 18 tuổi cho AI:

```text
Trước control: L=4, S=5 → 20/25 (minh họa)
Sau giảm field, tách định danh, hạn quyền, hạn lưu,
kiểm chứng vendor & key custody:
L=2, S=5 → 10/25 (minh họa)
```

S vẫn có thể cao vì nếu sự kiện xảy ra, hậu quả vẫn nghiêm trọng. Không hạ điểm chỉ vì **có chữ “encrypted” trong tài liệu**. Cần evidence cho cả hiệu quả mitigation và tính ổn định khi law/recipient thay đổi.

### 12.2. Định lượng không thay câu chuyện nhân quả

Một risk register chỉ có:

```text
Risk=12, owner=IT, mitigation=encrypt
```

là quá mơ hồ. Phải có scenario, loại dữ liệu, subject group, recipient, destination, evidence, control design, test, residual, reviewer và quyết định xử lý.

## 13. Quy trình đánh giá từng bước, có thể lặp lại

```mermaid
flowchart TD
    REQUEST[Đề xuất chuyển hoặc thay đổi transfer] --> MAP[Vẽ source → recipient → onward + locations]
    MAP --> NECESSITY[Chứng minh mục đích, field, scope và alternatives]
    NECESSITY --> LEGAL[Legal: luật, vai trò, điều kiện, transfer mechanism / hồ sơ]
    LEGAL --> THREATS[Đánh giá destination law/practice + technical/privacy threats]
    THREATS --> RISK[Risk statements + inherent impact]
    RISK --> CONTROL[Biện pháp kỹ thuật, hợp đồng, tổ chức]
    CONTROL --> EVIDENCE[Kiểm chứng efficacy + residual risk]
    EVIDENCE --> DECISION{Đủ điều kiện và rủi ro xử lý được?}
    DECISION -->|Không| STOP[Không bật / sửa thiết kế / chọn phương án khác]
    DECISION -->|Chờ| REVIEW[Review thêm bằng chứng và quyền]
    REVIEW --> LEGAL
    DECISION -->|Có| APPROVE[Phê duyệt đúng scope và effective dates]
    APPROVE --> IMPLEMENT[Policy gates, DTO, keys, retention, tests]
    IMPLEMENT --> MONITOR[Quan sát runtime, rights, incident, change]
    MONITOR --> MAP
```

### Bước 1: lập sơ đồ và danh mục

Xác định exporter, importer, processor, subprocessor, quốc gia, luồng client/backend, remote access, backup, log, AI, event, và bên có khả năng thấy plaintext.

### Bước 2: giảm dữ liệu trước khi chuyển

Chứng minh từng field, row, retention; kiểm tra có thể dùng aggregate, anonymous data thật sự, local processing hoặc edge computation không.

### Bước 3: legal gate riêng

Legal/Privacy xác định luật nào áp dụng, phạm vi chuyển, căn cứ/điều kiện, ngoại lệ thực sự, thủ tục/hồ sơ và transfer tool khi cần. Không lấy score nội bộ thay quyết định này.

### Bước 4: đánh giá destination/recipient/processing

Xem luật/thực tiễn tiếp cận dữ liệu, quyền khắc phục, mục đích bên nhận, quyền truy cập của nhân viên, nhà thầu phụ, bảo mật, key custody và incident readiness.

### Bước 5: ghi rủi ro và người bị ảnh hưởng

Mỗi kịch bản có trigger, harm, impact, likelihood, evidence, affected groups và unknowns.

### Bước 6: thiết kế biện pháp bổ sung

Ưu tiên loại bỏ dữ liệu không cần; sau đó dùng encryption/key management, segmentation, pseudonymization có kiểm tra, hợp đồng/onward, access controls, audit, rights workflows và vendor evidence.

### Bước 7: đo hiệu quả/đánh giá rủi ro còn lại

Không coi control “đã có” là hiệu quả nếu chưa test. Đặc biệt phải kiểm chứng importer có thể thấy plaintext trong thực tế không.

### Bước 8: quyết định và đưa vào vận hành

Chỉ mở flow đã đủ điều kiện, owner có thẩm quyền, có lịch kiểm tra, policy và runtime controls. Nếu không đạt yêu cầu, **không bắt đầu hoặc tạm dừng** trong phạm vi cần thiết, thay đổi thiết kế.

### Bước 9: rà soát theo sự kiện

Đổi quốc gia, vendor, subprocessor, hợp đồng, purpose, AI model, quyền remote, luật, encryption key, retention hoặc incident đều có thể khiến đánh giá trước đó lỗi thời.

## 14. Biện pháp kỹ thuật: đánh giá hiệu quả trong threat model cụ thể

| Biện pháp | Có thể giúp | Không tự giải quyết |
| --- | --- | --- |
| TLS/mTLS | Bảo vệ kênh truyền, xác thực service khi đúng cấu hình | Importer nhận plaintext để xử lý |
| Encryption at rest | Giảm rủi ro từ media/storage access | Admin/ứng dụng có khóa hoặc key leakage |
| Client-side/envelope encryption với khóa ngoài quyền importer | Có thể bảo vệ nội dung trong một số use case | Metadata, yêu cầu importer phải xử lý plaintext |
| Key separation và HSM/KMS policy | Giới hạn truy cập khóa và kiểm tra sử dụng | Quyền quản trị/key export sai cấu hình |
| Pseudonymization | Giảm liên kết trực tiếp khi tách mapping | Importer có dữ liệu phụ hoặc linkable identifiers |
| Data minimization/aggregation | Giảm dữ liệu cá nhân chuyển | Reidentification qua nhóm nhỏ |
| Tenant isolation, ABAC/RBAC/ReBAC | Giới hạn người và bản ghi | Bên nhận dùng dữ liệu đúng quyền nhưng sai purpose |
| DLP/egress allowlist | Giảm gửi nhầm endpoint/field | Vendor dùng tiếp ngoài phạm vi |
| Remote session JIT/recording | Giảm quyền support và giám sát | Nghĩa vụ luật hay quyền khắc phục |
| Retention TTL, deletion receipts | Giảm tồn tại bản sao | Backup/AI artifacts hoặc subprocessor chưa được xem |
| Incident SLA, monitoring | Tăng phát hiện và phối hợp | Mất quyền bảo vệ trước sự cố đã xảy ra |

### 14.1. Biện pháp crypto phải khớp nơi cần xử lý plaintext

Nếu importer cần đọc từng hồ sơ để huấn luyện AI, encryption khi truyền và lúc lưu **không ngăn importer nhìn dữ liệu khi xử lý**. Không gọi hoạt động đó “không có plaintext risk”.

Ngược lại, khi bên nhận chỉ giữ ciphertext và không có khóa, biện pháp có thể hữu ích hơn cho một số rủi ro, nhưng vẫn xem metadata, backup, key recovery, quản trị, sự kiện lộ khóa và khả năng truy cập từ xa.

### 14.2. Data minimization thường hiệu quả hơn chỉ tăng thêm hợp đồng

Nếu gửi ít dữ liệu hoặc không gửi, một số kịch bản mất khả năng xảy ra hoặc giảm impact. Ví dụ không gửi hồ sơ cá nhân cho reporting vendor khi chỉ cần aggregate có thể giảm exposure ngay cả khi vendor bị sự cố.

**Giảm dữ liệu không có nghĩa tự bỏ qua luật:** kết quả aggregate có thể còn khả năng nhận diện, và những nghĩa vụ về chuyển dữ liệu khác vẫn phải được đánh giá theo tình huống.

## 15. Biện pháp hợp đồng và tổ chức

| Biện pháp | Câu hỏi hiệu quả |
| --- | --- |
| Data processing/transfer agreement | Có đúng vai trò, purpose, categories và điều kiện áp dụng? |
| SCC/BCR hoặc công cụ tương ứng, nếu GDPR cần | Có phù hợp flow, parties, annex, tình trạng pháp lý và thực tế không? |
| Subprocessor approval/change | Có biết chuyển tiếp cho ai, ở đâu, vì sao và được thông báo khi đổi? |
| Ban/giới hạn independent use | Vendor có thể train/marketing bằng dữ liệu không; control nào đi kèm? |
| Government access handling | Vendor có quy trình nhận/chống/đánh giá yêu cầu hợp pháp phù hợp, thông báo khi được phép? |
| Incident notification | Có kênh, nội dung, mốc, owner và sự hỗ trợ thiết thực không? |
| DSAR/rights cooperation | Có tìm/sửa/xóa/hạn chế dữ liệu ở importer và subprocessor không? |
| Audit, certification, independent review | Evidence có khớp chính service, phiên bản và data flow? |
| Retention/deletion/return | Có bằng chứng thực thi và cơ chế backup/restore không? |
| Fallback/offboarding | Có thể ngừng/revoke/thu hồi mà không tạo transfer ngoài scope? |

### 15.1. Hợp đồng không có hiệu quả nếu luật/thực tiễn làm control không hoạt động

Trong bối cảnh TIA theo GDPR khi cần, nếu một biện pháp hợp đồng không thể bảo đảm nội dung trước những quyền tiếp cận có liên quan, nó phải được xem là **chưa đủ** trừ khi có biện pháp bổ sung hiệu quả trong hoàn cảnh cụ thể.

Không tự tuyên bố một nước/nhà cung cấp đáp ứng hoặc không đáp ứng mức bảo vệ chỉ vì có hoặc không có một điều khoản. Phải xem **bằng chứng pháp lý và kỹ thuật**.

## 16. Case study A: báo cáo học tập aggregate thay vì full history

**Bối cảnh:** Nền tảng tại Việt Nam muốn gửi số liệu sang BI provider ở nước ngoài để đo tỷ lệ hoàn thành bài.

**Đề xuất ban đầu:**
```text
EXPORT learner_id, email, lesson_id, completed_at, device_id,
       test_score, referral_source
FOR ALL LEARNERS
TO external-analytics-warehouse
```

Đây là dữ liệu quá rộng nếu chỉ cần số lượng hoàn thành theo khóa/tuần.

### 16.1. Thiết kế thay thế

```sql
-- Tính toán tại nguồn; ví dụ PostgreSQL.
SELECT course_id,
       DATE_TRUNC('week', completed_at) AS completion_week,
       COUNT(*) AS completion_count
FROM lesson_completion
WHERE completed_at IS NOT NULL
GROUP BY course_id, DATE_TRUNC('week', completed_at);
```

Sau đó xét **ngưỡng nhóm nhỏ, khả năng liên kết, mục đích bên nhận và khả năng nhận diện** trước khi xác định dữ liệu kết quả còn là dữ liệu cá nhân hay không.

### 16.2. Bảng so sánh rủi ro

| Tiêu chí | Full event export | Báo cáo tổng hợp có đánh giá |
| --- | --- | --- |
| Định danh bền vững | Có email/learner ID | Không bắt buộc |
| Chi tiết hành vi | Lịch sử theo cá nhân | Số lượng theo khoảng |
| Khả năng ghép dataset | Cao hơn khi đủ định danh | Có thể thấp hơn, cần kiểm tra nhóm nhỏ |
| Tác động khi vendor lộ dữ liệu | Có thể rộng, gắn người thật | Tùy thiết kế và người nhận |
| Hỗ trợ DSAR | Nhiều bản sao định danh | Ít bản sao định danh hơn nếu aggregate thật |
| Khả năng dùng tiếp | AI/profiling thuận tiện hơn | Hạn chế hơn theo mức tổng hợp |
| Legal classification | Cần review | Vẫn cần xác định liệu còn dữ liệu cá nhân |

**Kết luận case A:** Chọn cách ít xâm lấn phù hợp mục tiêu, rồi vẫn kiểm tra điều kiện và evidence. Không “trộn” quyết định transfer với quyết định dữ liệu đã vô danh.

## 17. Case study B: cơ sở dữ liệu nội địa, đội hỗ trợ truy cập từ nước ngoài

**Bối cảnh:** Dữ liệu học viên nằm trong một vùng lưu trữ ở Việt Nam. Công ty thuê đội hỗ trợ ở nước khác, được truy cập `admin console` để giải quyết sự cố.

Nhóm vận hành kết luận: “Không chuyển vì database vẫn ở Việt Nam.” Đây là **suy luận thiếu**. Đánh giá rủi ro vẫn phải nhìn vào khả năng nhìn dữ liệu và điểm truy cập thực tế; phân loại pháp lý theo định nghĩa và hoàn cảnh của luật đang áp dụng.

### 17.1. Các câu hỏi cần trả lời

| Chiều | Dữ kiện cần xác minh |
| --- | --- |
| Ai truy cập? | Pháp nhân, hợp đồng, nhóm nhân viên, service identity |
| Từ đâu? | Nước/vùng remote login, VPN, proxy, remote desktop |
| Quyền gì? | Xem màn hình, query DB, export CSV, decrypt, download |
| Dữ liệu nào? | Tên, email, điểm, log, hồ sơ hỗ trợ, tài liệu nhạy cảm |
| Mục đích? | Hỗ trợ ticket cụ thể hay quản trị mọi tenant |
| Thời gian? | JIT 30 phút, phiên kéo dài, quyền thường trực |
| Bản sao? | Screenshot, clipboard, local disk, session recording |
| Bảo vệ? | MFA, approval, least privilege, masking, DLP, audit |
| Luật? | Khả năng truy cập từ xa và xử lý ngoài lãnh thổ thuộc diện nào? |
| Quyền chủ thể? | Có thể thực hiện yêu cầu mà không tạo bản sao mới không? |

### 17.2. Phương án giảm rủi ro

1. Chỉ hỗ trợ qua **ticket được giao**, phân quyền theo đối tượng/tenant.
2. Trả dữ liệu đã masking; hạn quyền unmask nếu thật sự cần.
3. Chạy các thao tác chẩn đoán tại nguồn, trả trạng thái hoặc log tối thiểu.
4. Dùng session JIT, approval, MFA, audit và tự thu hồi.
5. Không cho download/copy toàn bộ khi nhiệm vụ không cần; kiểm tra hiệu quả DLP.
6. Đánh giá nơi giữ session recording, screenshot và log; chúng có thể là **một luồng xử lý khác**.
7. Khi đổi nhân viên, nước truy cập hoặc vendor support, kích hoạt review.
8. Xác định legal gate và đánh giá rủi ro còn lại trước khi bật hoạt động.

**Bài học:** “Dữ liệu lưu trong nước” có thể đúng nhưng **không trả lời đủ** câu hỏi dữ liệu có được xử lý hoặc tiếp cận ngoài nước hay không và quyền cá nhân được bảo vệ thế nào.

## 18. Case study C: chuyển dữ liệu tới nhà cung cấp AI để dự đoán bỏ học

**Bối cảnh:** Nền tảng đề nghị gửi email, lịch sử bài học, điểm kiểm tra, hành vi click và một số ghi chú hỗ trợ tới AI vendor để dự đoán ai có khả năng bỏ học.

### 18.1. Phân biệt mục đích trước khi đánh giá transfer

- **Inference:** dự đoán cho nhóm học viên cần hỗ trợ trong phạm vi cụ thể.
- **Training/fine-tuning:** sử dụng các bản ghi để xây hoặc sửa mô hình.
- **Vendor service monitoring:** log, xử lý sự cố, chống lạm dụng.
- **Vendor model improvement:** dùng dữ liệu khách để cải tiến sản phẩm riêng.
- **Downstream decision:** kết quả dự đoán có ảnh hưởng việc học, ưu tiên, học phí hoặc quyền lợi?

Một hợp đồng inference **không tự cho phép** training hoặc profiling độc lập. Mỗi mục đích cần xem căn cứ, notice, quyền, data fields, thời hạn và bên nhận.

### 18.2. Kịch bản rủi ro

| Kịch bản | Harm đối với cá nhân | Biện pháp có thể xem |
| --- | --- | --- |
| Vendor thấy full profile | Tiết lộ chi tiết hành vi và thông tin riêng | Giảm trường, xử lý local, role/field controls |
| Dùng dữ liệu để train chung | Mất quyền kiểm soát sử dụng tiếp | Review độc lập, contract, technical controls |
| Embedding liên kết được với cá nhân | Tái nhận diện và truy vết | Đánh giá linkage, giảm ID/bản sao |
| Dự đoán sai | Học viên bị đánh giá bất lợi | Human review, accuracy/fairness, quyền khi áp dụng |
| Log prompt không giới hạn | Dữ liệu kéo dài sau use case | Vendor retention, deletion evidence |
| Nhà thầu phụ không rõ | Mất dấu người nhận/địa bàn | Subprocessor mapping và change gate |
| Yêu cầu truy cập theo luật nước nhận | Khả năng quyền cá nhân bị ảnh hưởng | Destination assessment và hiệu quả safeguards |
| Data breach tại importer | Phishing, quấy rối, hồ sơ nhạy cảm bị lộ | Data minimization, security, incident response |

### 18.3. Thử phương án ít xâm lấn

- Thiết kế mô hình chỉ dựa trên **aggregate hoặc đặc trưng cần thiết**.
- Huấn luyện thử bằng **dữ liệu giả lập** hoặc dữ liệu tổng hợp đã được kiểm chứng.
- Dùng xử lý tại nguồn để giảm dữ liệu ra ngoài.
- Tách mapping danh tính khỏi đầu vào khi phù hợp; đánh giá khả năng tái liên kết.
- Tránh nhập thông tin của trẻ em/người thứ ba ngoài use case.
- Kiểm tra training/inference logs, output, backups và quyền xóa.
- Phân tích mức bảo vệ của vendor đối với plaintext.
- Chỉ mở transfer khi các **điều kiện pháp lý và privacy risk** liên quan đã được giải quyết.

**Kết luận case C:** Biện pháp “encrypt data in transit” là cần cho bảo mật kênh, nhưng không giải quyết rủi ro vendor **cần thấy plaintext để train**. Không nên ghi `risk_eliminated=true` chỉ vì TLS hoạt động.

## 19. Onward transfer và chuỗi nhà thầu phụ

Một đường dữ liệu có thể dài hơn một bước:

```mermaid
sequenceDiagram
    participant U as Người học
    participant V as Nền tảng tại Việt Nam
    participant P as Processor ở nước A
    participant S as Subprocessor ở nước B
    participant R as Nhóm support ở nước C
    U->>V: Dữ liệu theo purpose
    V->>P: Trường tối thiểu, đã review
    P->>S: Phần dữ liệu xử lý tiếp
    R-->>P: Truy cập hỗ trợ từ xa theo quyền
    P-->>V: Cập nhật subprocessor / locations
    V->>V: Re-assess transfer paths + legal gates
    V-->>P: Chấp thuận có phạm vi hoặc yêu cầu ngừng
    P-->>V: Evidence về quyền, lưu giữ và xóa
```

Hình trên **chỉ mô tả tình huống giả định**, không gán cấu trúc nhà thầu phụ cho một vendor cụ thể.

### 19.1. Chuỗi xử lý cần được đánh giá ở mỗi bước liên quan

- Ai quyết định mục đích ở bước onward?
- Bên tiếp theo có quyền đọc plaintext, metadata hay chỉ ciphertext?
- Quốc gia/vùng nào mới xuất hiện?
- Có điều khoản, bảo đảm hoặc quy định áp dụng cho onward transfer đó không?
- Vendor đầu tiên có biết và kiểm soát thay đổi không?
- Có cơ chế thông báo/approval theo hợp đồng và pháp luật?
- Quyền của chủ thể có thực hiện xuyên chuỗi không?
- Xóa/trả dữ liệu và backup có được điều phối?
- Đường xử lý nào có thể dừng khi phát hiện rủi ro?

**Không giả định vendor có danh sách subprocessor nghĩa là toàn bộ onward processing đã đáp ứng luật.** Cần kiểm tra **mục đích, thực tế, vị trí, phạm vi và bằng chứng**.

### 19.2. Rà soát khu vực theo phiên bản

Một vendor có thể bổ sung region hoặc subprocessor mà không đổi tên hợp đồng. Vì vậy nên quản lý **version** của:

```text
recipient + service + purpose + data_fields + locations
+ onward_recipients + encryption_key_custody + retention
```

Bất kỳ thay đổi quan trọng nào trong tuple phải kích hoạt **đối chiếu transfer assessment**, không chỉ cập nhật danh sách tên công ty.

## 20. Risk register chi tiết: từ nguyên nhân tới quyết định

Ví dụ cho hoạt động `learning-ai-features-v1`:

| Risk ID | Sự kiện và harm | Inherent (minh họa) | Mitigation | Evidence cần | Residual (minh họa) |
| --- | --- | --- | --- | --- | --- |
| R1 | Importer nhìn full progress để tạo hồ sơ ngoài mục đích | L4×S4=16 | Giảm field, chặn independent use, scoped adapter | Contract + payload test | L2×S4=8 |
| R2 | Subprocessor ở vùng chưa được review có bản sao | L4×S4=16 | Onward map, approval/change notification, egress | Register + audit | Chưa đánh giá |
| R3 | Khó thực hiện quyền xóa qua training artifacts | L3×S5=15 | Không train bằng PII thô, evidence deletion limits | Vendor demo/contract/test | Chưa xác minh |
| R4 | Remote support xem dữ liệu sai tenant | L3×S4=12 | JIT, ABAC, tenant filter, session audit | Negative tests | L1×S4=4 |
| R5 | Yêu cầu tiếp cận theo pháp luật nước nhận | Theo TIA thực tế | Key design/supplementary review | Legal analysis + crypto model | Chưa kết luận |
| R6 | Restore backup phát lại transfer đã bị suspend | L3×S3=9 | Rights/policy replay, send-time gate | Restore test | L1×S3=3 |

Các giá trị là **bài tập**, không phải đánh giá thật đối với một quốc gia hay vendor. Với R5, không gán điểm tùy ý khi thông tin pháp luật hoặc kỹ thuật quan trọng còn thiếu; yêu cầu review chuyên môn.

### 20.1. Những trường mà risk register không nên thiếu

- Event, nguyên nhân, recipient, destination và phạm vi dữ liệu.
- Nhóm chủ thể và hậu quả cụ thể.
- Nguồn bằng chứng và độ tin cậy.
- Inherent likelihood/severity, hoặc lý do chưa thể ước tính.
- Biện pháp kỹ thuật/hợp đồng/tổ chức **gắn với đúng risk**.
- Owner triển khai và owner độc lập xác minh.
- Kết quả test, giới hạn của control.
- Residual risk và unknowns còn lại.
- Điều kiện pháp lý đã kiểm tra **riêng**.
- Trạng thái `OPEN`, `MITIGATING`, `VERIFIED`, `SUSPENDED` có ý nghĩa rõ.
- Ngày review, trigger cập nhật, kết luận và approver.

### 20.2. Không dùng risk acceptance để bỏ qua luật

Giả sử `residualRisk=6`, nhưng hoạt động chưa xác minh nghĩa vụ hồ sơ/chuyển dữ liệu hoặc cơ chế chuyển theo luật áp dụng. Không được `APPROVED` chỉ vì điểm nằm dưới threshold nội bộ.

Rủi ro chỉ có thể được chấp nhận theo **thẩm quyền và phạm vi pháp luật cho phép**. Khi điều kiện bắt buộc chưa đủ, hành động đúng có thể là **không chuyển, tạm dừng hoặc thiết kế lại**.

## 21. Các loại quyết định có thể thực thi

| Quyết định | Ý nghĩa | Hành động |
| --- | --- | --- |
| `APPROVE_SCOPED` | Đủ điều kiện cho activity + recipient + fields + location + purpose cụ thể | Chạy với kiểm soát và thời hạn |
| `CONDITIONAL` | Có thể thực hiện nếu hoàn tất điều kiện đã nêu | Chưa bật trước khi xác minh điều kiện |
| `REVIEW_REQUIRED` | Chưa đủ facts/legal/evidence, không thể kết luận | Không chạy luồng mới; yêu cầu review |
| `REDESIGN` | Luồng quá rộng/rủi ro chưa thể giảm nhưng có phương án khác | Giảm trường, local processing, thay recipient |
| `SUSPEND` | Luồng đang chạy phải ngừng trong phạm vi cần thiết | Chặn outbound, queue, token; theo dõi rights |
| `DENY` | Không được phép theo quyết định/căn cứ áp dụng | Không kích hoạt; lưu lý do và đường đề xuất lại |

Quyết định cần có:

```text
decision_id + legal_review_ref + risk_review_ref
+ approved_purpose + recipient + locations
+ allowed_fields + operations + subject_scope
+ valid_from/until + approver + evidence + triggers
```

`APPROVE_SCOPED` không phải `APPROVE_ALL_FUTURE_DATA`.

### 21.1. Cập nhật runtime cần đủ nhanh và đúng phạm vi

Nếu vendor bị suspend, một worker dùng cache permit ngày trước vẫn có thể gửi dữ liệu. Cần thiết kế policy version, TTL/invalidation, send-time check, key revocation và monitoring thích hợp.

Ngược lại, **một sự cố ở SDK analytics** không tự chứng minh email xác thực với vendor khác phải bị dừng; nên có gate theo **transfer activity**, không một công tắc ảnh hưởng mọi dịch vụ.

## 22. Quản trị trách nhiệm (RACI minh họa)

| Công việc | Product/Processing Owner | Data Owner | Privacy Owner | Legal/DPO theo vai trò | Vendor Owner | Security/Engineering |
| --- | --- | --- | --- | --- | --- | --- |
| Đề xuất mục đích chuyển | **A/R** | C | C | C | C | C |
| Map dữ liệu/field/chủ thể | C | **A/R** | C | C khi cần | C | R lineage |
| Phân loại luật, hồ sơ, cơ chế chuyển | C | C | R điều phối | **A/C chuyên môn** theo thẩm quyền thực | C | I |
| Đánh giá risk/harm tới cá nhân | C | R dữ liệu | **A/R** privacy workflow | C | C | R evidence |
| Destination law / TIA khi cần | C | C | R workflow | **A/C chuyên môn** | R vendor facts | C crypto |
| Vendor/subprocessor/onward | C | C | C | C | **A/R** | R technical controls |
| Thiết kế encryption, DTO, IAM, egress | C | C | C | I | C | **A/R** |
| Test field, region, key, transfer gate | I | R scope | C | I | C | **A/R** |
| Decision/approval scope | **A** nghiệp vụ theo thẩm quyền | R field | R privacy gate | C luật | C | R implementation |
| DSAR/retention across borders | C | **A** dữ liệu | R coordination | C ngoại lệ | R vendor | R execution |
| Incident và đình chỉ | C | R ảnh hưởng | R privacy | C notification | R recipient | **A/R** containment |
| Periodic/re-trigger review | R purpose | R field | **A/R** điều phối | C nếu luật đổi | R vendor update | R runtime |

RACI là **ví dụ nội bộ**, không tự xác định ai là controller/processor hoặc thẩm quyền DPO theo luật. Người phê duyệt rủi ro nghiệp vụ không thể thay quyết định pháp lý bắt buộc.

### 22.1. Escalation khi có bất đồng

Nếu Product muốn bật AI trong tuần nhưng Legal thiếu thông tin về onward recipients, Security chưa xác minh key custody và Privacy chưa có kết luận rủi ro:

1. Ghi rõ facts và thiếu sót.
2. So sánh phương án không chuyển/giảm dữ liệu.
3. Chỉ phê duyệt phần **đã đủ điều kiện**, không mở cả dataset.
4. Nếu không có phương án hợp lệ, tạm dừng use case liên quan.
5. Assign owner cho mỗi evidence và điều kiện.
6. Re-review sau khi có chứng cứ, không tự chuyển `PENDING` thành `APPROVED` theo deadline sản phẩm.

## 23. YAML: hồ sơ đánh giá một transfer chưa phê duyệt

```yaml
transfer_activity_id: learning-report-cross-border-v1
status: DRAFT
source_processing_activity: weekly-course-completion-report
sender_purpose: improve_course_content_using_weekly_aggregates
data_owner: learning-data-owner
privacy_owner: privacy-program-owner
processing_owner: learning-product-owner

exporter:
  legal_entity_ref: organization-in-vietnam
  source_system: learning-reporting-service
  trusted_service_identity: reporting-worker

importer:
  recipient_id: analytics-service-candidate
  legal_entity_ref: PENDING_VENDOR_VERIFICATION
  role_review_ref: PENDING_LEGAL_ROLE_REVIEW
  recipient_purpose: store_and_display_aggregated_report
  independent_use_allowed: false
  onward_recipients: PENDING_SUBPROCESSOR_REVIEW

data:
  subject_groups:
    - learners
  source_fields:
    - course_id
    - completed_at
  outbound_fields:
    - course_id
    - completion_week
    - completion_count
  precise_identifiers_allowed: false
  record_scope: authorized_tenant_courses_only
  reidentification_risk_review: PENDING

locations:
  exporter_region: VN
  importer_storage_country: PENDING
  importer_processing_countries: PENDING
  remote_support_countries: PENDING
  backup_countries: PENDING

legal:
  applicability_review_ref: PENDING
  vietnam_cross_border_dossier_review: PENDING
  gdpr_chapter_v_applicability: PENDING
  transfer_mechanism_ref: PENDING_IF_REQUIRED
  privacy_notice_review_ref: PENDING
  subject_rights_ref: learner-rights-workflow

risk:
  inherent_review_ref: PENDING
  destination_law_and_practice_ref: PENDING
  controls_evidence_ref: PENDING
  residual_review_ref: PENDING
  pia_dpia_screening_ref: PENDING

technical:
  approved_recipient_endpoint_ref: PENDING
  field_allowlist_version: v1-draft
  key_custody_review_ref: PENDING
  queue_and_backup_review_ref: PENDING
  deletion_and_retention_ref: PENDING

decision:
  state: NOT_APPROVED
  approver: null
  effective_from: null
  effective_until: null
  outbound_enabled: false

review_triggers:
  - new_purpose
  - new_field
  - new_recipient
  - new_country_or_remote_access
  - new_subprocessor
  - changed_encryption_key_custody
  - changed_retention_or_rights
  - new_ai_or_sdk_processing
  - relevant_law_or_incident_change
```

**Đây là minh họa DRAFT**, không phải hồ sơ nộp theo mẫu pháp luật Việt Nam hay một TIA theo chuẩn EU đã hoàn tất. Trạng thái `PENDING` và `NOT_APPROVED` không được runtime coi là giấy phép transfer.

## 24. PostgreSQL: lưu quyết định chuyển theo đúng phạm vi

Đây là schema ví dụ cho **metadata quản trị**, không chứa full hồ sơ người học.

```sql
CREATE TABLE privacy_transfer_activity (
    transfer_activity_id TEXT PRIMARY KEY,
    sender_purpose TEXT NOT NULL,
    importer_id TEXT NOT NULL,
    importer_purpose TEXT NOT NULL,
    primary_destination_country TEXT,
    owner_id TEXT NOT NULL,
    approval_state TEXT NOT NULL CHECK (
      approval_state IN (
        'DRAFT', 'UNDER_REVIEW', 'APPROVE_SCOPED',
        'SUSPENDED', 'RETIRED'
      )
    ),
    legal_review_ref TEXT,
    risk_review_ref TEXT,
    residual_risk_review_ref TEXT,
    rights_workflow_ref TEXT,
    retention_policy_ref TEXT,
    approved_at TIMESTAMPTZ,
    effective_from TIMESTAMPTZ,
    effective_until TIMESTAMPTZ
);

CREATE TABLE privacy_transfer_allowed_field (
    transfer_activity_id TEXT NOT NULL
      REFERENCES privacy_transfer_activity(transfer_activity_id),
    field_key TEXT NOT NULL,
    PRIMARY KEY (transfer_activity_id, field_key)
);

CREATE TABLE privacy_transfer_destination (
    transfer_activity_id TEXT NOT NULL
      REFERENCES privacy_transfer_activity(transfer_activity_id),
    destination_country TEXT NOT NULL,
    access_mode TEXT NOT NULL CHECK (
      access_mode IN (
        'STORAGE', 'PROCESSING', 'REMOTE_ACCESS',
        'BACKUP', 'ONWARD'
      )
    ),
    PRIMARY KEY (
      transfer_activity_id, destination_country, access_mode
    )
);

CREATE TABLE privacy_transfer_decision_event (
    decision_event_id UUID PRIMARY KEY,
    transfer_activity_id TEXT NOT NULL,
    actor_reference TEXT NOT NULL,
    importer_reference TEXT NOT NULL,
    policy_version TEXT,
    outcome TEXT NOT NULL CHECK (
      outcome IN (
        'PERMIT_SCOPED', 'REVIEW_REQUIRED',
        'DENY', 'SUSPEND'
      )
    ),
    reason_code TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL
);
```

**Giới hạn:** Production cần còn **versioned approval, issuer/recipient roles, subprocessor links, tenant/resource scope, legal conditions, access controls, secure audit, incident triggers, retention evidence, storage region/endpoint, privacy rights và chính sách read-only của registry**. `primary_destination_country` không thay bảng liệt kê **mọi** nơi xử lý.

### 24.1. Kiểm tra transfer đang approved nhưng thiếu đánh giá

```sql
SELECT transfer_activity_id, importer_id, owner_id
FROM privacy_transfer_activity
WHERE approval_state = 'APPROVE_SCOPED'
  AND (
    legal_review_ref IS NULL
    OR risk_review_ref IS NULL
    OR residual_risk_review_ref IS NULL
    OR approved_at IS NULL
  );
```

Đây là **metadata quality alert**, không tự kết luận vi phạm luật. Mọi `NOT_APPLICABLE` phải có review và lý do, không chỉ bỏ NULL hoặc bịa reference.

### 24.2. Kiểm tra expired approval

```sql
SELECT transfer_activity_id, importer_id, effective_until
FROM privacy_transfer_activity
WHERE approval_state = 'APPROVE_SCOPED'
  AND effective_until IS NOT NULL
  AND effective_until <= CURRENT_TIMESTAMP;
```

Rule hết hạn phải **không còn permit ở runtime**, kể cả worker, queue và cache. Việc có row trong database không tự chứng minh transfer vẫn đang diễn ra; cần đối chiếu network egress và jobs.

### 24.3. So sánh destination được ghi với actual runtime

```sql
-- Bảng actual_transfer_observation là nguồn telemetry
-- GIẢ ĐỊNH, phải thiết kế và bảo vệ riêng trong ứng dụng.
SELECT o.transfer_activity_id, o.destination_country
FROM actual_transfer_observation AS o
LEFT JOIN privacy_transfer_destination AS d
  ON d.transfer_activity_id = o.transfer_activity_id
 AND d.destination_country = o.destination_country
 AND d.access_mode = o.access_mode
WHERE d.transfer_activity_id IS NULL;
```

Bài học **không định nghĩa** bảng `actual_transfer_observation` trong DDL phía trên; ví dụ minh họa đối soát data plane với policy plane. Telemetry không được lưu full PII/token chỉ để đo transfer.

## 25. Java 17 / Spring Boot: guard transfer theo approval và destination

Mã sau là **lát cắt kiến trúc**, không phải ứng dụng có thể biên dịch độc lập. Các interface catalog, principal, authentication, service identity và adapter phải được triển khai. Guard **chỉ thực thi policy đã review**, không tự tính kết luận pháp lý.

### 25.1. Định nghĩa request và decision

```java
import java.util.Set;

public enum TransferDecision {
    PERMIT_SCOPED,
    REVIEW_REQUIRED,
    SUSPEND,
    DENY
}

public record TransferContext(
    String transferActivityId,
    String authenticatedServiceId,
    String senderPurpose,
    String importerId,
    String destinationCountry,
    String subjectReference,
    String tenantReference,
    String resourceReference,
    String operation,
    Set<String> requestedFields
) {}

public record TransferResult(
    TransferDecision decision,
    String reasonCode,
    String policyVersion
) {}
```

### 25.2. Interface tách control

```java
import java.util.Optional;
import java.util.Set;

public interface ApprovedTransferCatalog {
    Optional<ApprovedTransferPolicy> findCurrentApproved(
        String transferActivityId);
}

public interface ApprovedTransferPolicy {
    String version();
    boolean suspended();
    boolean actorAllowed(String serviceId);
    boolean purposeAllowed(String senderPurpose);
    boolean importerAllowed(String importerId);
    boolean destinationAllowed(
        String importerId, String destinationCountry);
    boolean operationAllowed(String operation);
    Set<String> allowedFields();
    boolean requiresCurrentSubjectChoice();
}

public interface TransferResourceAuthorization {
    boolean canTransfer(
        String serviceId, String tenantReference,
        String resourceReference, String subjectReference);
}

public interface TransferSubjectCondition {
    boolean isSatisfied(
        String subjectReference, String senderPurpose,
        String importerId);
}
```

`TransferSubjectCondition` minh họa một kiểm tra trạng thái liên quan đúng chủ thể/purpose khi **hoạt động cần điều kiện đó**. Không áp consent cho mọi transfer; nhiều điều kiện có thể được review ở mức activity, và việc thực thi quyền khác cũng cần triển khai theo use case.

### 25.3. Guard mặc định không cho transfer nếu thiếu policy

```java
import org.springframework.stereotype.Service;

@Service
public class TransferPolicyGuard {
    private final ApprovedTransferCatalog catalog;
    private final TransferResourceAuthorization resources;
    private final TransferSubjectCondition subjectConditions;

    public TransferPolicyGuard(
            ApprovedTransferCatalog catalog,
            TransferResourceAuthorization resources,
            TransferSubjectCondition subjectConditions) {
        this.catalog = catalog;
        this.resources = resources;
        this.subjectConditions = subjectConditions;
    }

    public TransferResult evaluate(TransferContext c) {
        if (c == null
                || c.transferActivityId() == null
                || c.authenticatedServiceId() == null
                || c.senderPurpose() == null
                || c.importerId() == null
                || c.destinationCountry() == null
                || c.subjectReference() == null
                || c.tenantReference() == null
                || c.resourceReference() == null
                || c.operation() == null
                || c.requestedFields() == null) {
            return deny("INVALID_CONTEXT");
        }

        var p = catalog.findCurrentApproved(
            c.transferActivityId()).orElse(null);
        if (p == null) {
            return new TransferResult(
                TransferDecision.REVIEW_REQUIRED,
                "NO_CURRENT_APPROVED_TRANSFER", "none");
        }

        if (p.suspended()) {
            return new TransferResult(
                TransferDecision.SUSPEND,
                "TRANSFER_SUSPENDED", p.version());
        }

        if (!p.actorAllowed(c.authenticatedServiceId())
                || !p.purposeAllowed(c.senderPurpose())
                || !p.importerAllowed(c.importerId())
                || !p.destinationAllowed(
                    c.importerId(), c.destinationCountry())
                || !p.operationAllowed(c.operation())
                || !p.allowedFields().containsAll(
                    c.requestedFields())) {
            return deny("ACTOR_PURPOSE_DESTINATION_OR_FIELD_OUT_OF_SCOPE");
        }

        if (!resources.canTransfer(
                c.authenticatedServiceId(),
                c.tenantReference(),
                c.resourceReference(),
                c.subjectReference())) {
            return deny("SUBJECT_RESOURCE_NOT_AUTHORIZED");
        }

        if (p.requiresCurrentSubjectChoice()
                && !subjectConditions.isSatisfied(
                    c.subjectReference(),
                    c.senderPurpose(),
                    c.importerId())) {
            return deny("SUBJECT_CONDITION_NOT_SATISFIED");
        }

        return new TransferResult(
            TransferDecision.PERMIT_SCOPED,
            "SCOPED_POLICY_PASSED", p.version());
    }

    private static TransferResult deny(String reason) {
        return new TransferResult(
            TransferDecision.DENY, reason, "none");
    }
}
```

**Những điều mà ví dụ chưa giải quyết:**

- `destinationCountry` do caller khai **không phải bằng chứng nơi dữ liệu thật đến**; adapter phải lấy đích từ **trusted importer/endpoint registry** và đối soát egress, remote access, onward processing.
- `authenticatedServiceId`, tenant và subject mapping phải từ **identity được xác thực**. Không dùng JSON client để tự chọn quyền.
- `findCurrentApproved` phải xác minh authority, legal review, risk review, hiệu lực/version; không đưa `DRAFT` vào.
- Guard kiểm tra một subject/resource; batch transfer cần **scope theo tập** hoặc kiểm tra từng phần theo thiết kế, không dùng một permit để export mọi người.
- Key custody, location, transfer tool, subprocessor, vendor agreement, retention, rights, incident state cần được quản trị ở **policy review** và runtime nơi thích hợp.
- Cần bảo vệ **TOCTOU** giữa quyết định và gửi, invalidation cache, retries và thu hồi khi `SUSPEND`.
- `PERMIT_SCOPED` chỉ có ý nghĩa cho **chính các trường yêu cầu**; data reader/DTO phải bảo đảm không có trường khác.
- Không dùng response `PERMIT` từ security code thay kết luận luật hoặc hồ sơ phải nộp.

### 25.4. Worker chỉ gửi typed payload tới adapter được duyệt

```java
import java.util.Set;
import java.util.UUID;
import com.fasterxml.jackson.annotation.JsonProperty;
import org.springframework.stereotype.Service;

public record CourseReportPayload(
    @JsonProperty("course_id") UUID courseId,
    @JsonProperty("completion_week") String completionWeek,
    @JsonProperty("completion_count") long completionCount
) {}

@Service
public class CourseReportTransferWorker {
    private final TransferPolicyGuard transferGuard;
    private final ScopedCourseReportReader reportReader;
    private final ApprovedAnalyticsImporter importer;

    public CourseReportTransferWorker(
            TransferPolicyGuard transferGuard,
            ScopedCourseReportReader reportReader,
            ApprovedAnalyticsImporter importer) {
        this.transferGuard = transferGuard;
        this.reportReader = reportReader;
        this.importer = importer;
    }

    public void send(
            AuthenticatedWorker actor,
            UUID tenantId,
            UUID reportId,
            String subjectScopeRef) {

        var context = new TransferContext(
            "learning-report-cross-border-v1",
            actor.serviceId(),
            "improve_course_content_using_weekly_aggregates",
            "analytics-service-candidate",
            "DESTINATION_FROM_TRUSTED_REGISTRY",
            subjectScopeRef,
            tenantId.toString(),
            reportId.toString(),
            "SEND_AGGREGATE",
            Set.of(
                "course_id",
                "completion_week",
                "completion_count")
        );

        var decision = transferGuard.evaluate(context);
        if (decision.decision()
                != TransferDecision.PERMIT_SCOPED) {
            throw new TransferNotAuthorizedException(
                decision.reasonCode());
        }

        // Đọc theo tenant và resource, đúng ba field;
        // importer adapter trỏ endpoint đã review ở phía server.
        CourseReportPayload payload =
            reportReader.readAuthorizedAggregate(
                actor, tenantId, reportId);

        importer.send(payload);
    }
}
```

`ScopedCourseReportReader`, `ApprovedAnalyticsImporter`, `AuthenticatedWorker` và exception là những thành phần **giả định**. Chuỗi `DESTINATION_FROM_TRUSTED_REGISTRY` là **placeholder để minh họa**, không phải quốc gia hợp lệ. Ứng dụng thật phải resolve destination từ registry đáng tin **trước khi evaluate**, không hardcode placeholder hoặc tin client input.

**Lưu ý:** Nếu báo cáo aggregate thực sự không còn là dữ liệu cá nhân theo đánh giá đáng tin cậy, có thể phát sinh phân loại pháp lý khác cho dữ liệu đầu ra; không tự suy chỉ vì DTO không có tên. Kiểm soát dữ liệu nguồn vẫn cần.

## 26. JUnit và kiểm thử E2E: denial phải dẫn đến không có outbound

### 26.1. Unit test khi không có approved transfer

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.Optional;
import java.util.Set;
import org.junit.jupiter.api.Test;

class TransferPolicyGuardTest {
    @Test
    void missingApprovedTransferDoesNotPermit() {
        var catalog = mock(ApprovedTransferCatalog.class);
        var resources = mock(TransferResourceAuthorization.class);
        var subject = mock(TransferSubjectCondition.class);

        when(catalog.findCurrentApproved("new-ai-export"))
            .thenReturn(Optional.empty());

        var guard = new TransferPolicyGuard(
            catalog, resources, subject);

        var result = guard.evaluate(new TransferContext(
            "new-ai-export",
            "learning-ai-worker",
            "train-external-model",
            "unreviewed-importer",
            "UNVERIFIED_COUNTRY",
            "learner-ref",
            "tenant-ref",
            "dataset-ref",
            "BULK_EXPORT",
            Set.of("email", "lessonHistory")
        ));

        assertEquals(
            TransferDecision.REVIEW_REQUIRED,
            result.decision());
        verifyNoInteractions(resources, subject);
    }
}
```

Unit test chỉ xác nhận **guard không permit thiếu policy**. Nó chưa chứng minh API không gửi dữ liệu, data classification đúng hay một điều kiện pháp lý đã đủ.

### 26.2. Exact-field JSON contract test

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class CourseReportPayloadTest {
    @Test
    void exportsOnlyApprovedAggregateFields()
            throws Exception {
        var payload = new CourseReportPayload(
            UUID.fromString(
                "11111111-1111-4111-8111-111111111111"),
            "2026-W48", 42L);

        var mapper = new ObjectMapper();
        var json = mapper.readTree(
            mapper.writeValueAsString(payload));

        Set<String> fields = new HashSet<>();
        json.fieldNames().forEachRemaining(fields::add);

        assertEquals(Set.of(
            "course_id", "completion_week", "completion_count"),
            fields);
    }
}
```

Ví dụ dùng `@JsonProperty` để bảo đảm JSON thực gửi có tên trường **snake_case** đúng với `requestedFields` trong policy. **Không cho phép sai lệch tên trường khiến policy kiểm tra một set còn serializer thực gửi set khác**.

### 26.3. E2E test matrix

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| Transfer chưa có approved legal/risk review | Không gửi |
| Policy `SUSPENDED` | Không có outbound; worker không retry vô hạn |
| Importer chưa duyệt | Không đổi recipient qua URL client |
| Điểm đến được caller khai khác endpoint thật | Guard/adapter phát hiện và chặn/alert |
| Thêm `email` vào DTO aggregate | Exact-field test fail |
| Tenant A yêu cầu report tenant B | Không đọc hoặc gửi dữ liệu B |
| Người dùng rút lựa chọn của purpose cần consent | Re-check trước send-time |
| Dịch vụ có căn cứ độc lập | Không phụ thuộc nhầm vào marketing consent |
| Queue retry sau khi vendor đổi region | Không dùng permit cũ |
| SDK gửi trước khi đủ điều kiện | Không có network request trái scope |
| Storage country vẫn cũ, remote support country mới | Trigger review |
| Subprocessor đổi | Change gate và đối chiếu hợp đồng |
| Importer có quyền decrypt ngoài thiết kế | Key test/control review fail |
| Đánh giá báo cáo nhóm một người | Cảnh báo khả năng tái nhận diện |
| DSAR xóa tại nguồn, chưa gửi vendor | Không báo quyền hoàn thành toàn tuyến |
| Restore backup snapshot trước quyết định `SUSPEND` | Trạng thái/policy được tái áp trước traffic |
| Egress kết nối endpoint chưa có trong registry | Alert và hạn chế theo chính sách |
| Log của decision | Không chứa token, payload hoặc full PII |
| Contract approved nhưng technical egress vượt field | Chặn hoặc kích hoạt incident |
| Có thay đổi luật hoặc quyết định transfer mechanism | Re-review trước/đúng thời điểm cần |

### 26.4. Kiểm tra không chỉ API

Một integration test chỉ check `status=403` chưa chứng minh không có background send đã chạy. Cần kiểm tra network mock/record, queue consumer, browser SDK, subprocessor đổi, tokens, exports và storage replication khi có thể.

## 27. Incident và quyền chủ thể xuyên chuỗi quốc gia

Một importer xảy ra sự cố có thể có nhiều bản sao ở:

- Primary storage.
- Log/telemetry và debugging.
- Search index, cache, queue/DLQ.
- Backup và DR region khác.
- Notebook, AI training artifact, embeddings.
- Subprocessor hoặc remote support workspace.

### 27.1. Phân loại tác động

1. Dữ liệu bị truy cập hoặc lộ trái phép? Ai có thể thấy plaintext?
2. Dữ liệu bị sửa sai khiến hồ sơ/quyết định về cá nhân sai?
3. Dữ liệu không còn khả dụng hoặc bị mất?
4. Dữ liệu bị dùng tiếp cho mục đích chưa được đánh giá?
5. Có nguy cơ tái nhận diện hoặc liên kết?
6. Có nghĩa vụ incident/notification ở Việt Nam, EU hay nơi liên quan?
7. Có thể ngừng transfer mà vẫn đáp ứng phần dịch vụ thiết yếu an toàn?
8. Những quyền DSAR, xóa, sửa, hạn chế hoặc rút lựa chọn đang chờ bị ảnh hưởng thế nào?
9. Có cần dừng/khắc phục transfer tool hoặc địa bàn?
10. Ai có evidence và trách nhiệm làm việc với vendor/subprocessor?

**Không đặt một deadline thông báo chung cho mọi vụ.** Xác định luật áp dụng, vai trò, mốc thời gian và nghĩa vụ thực tế. Khi chưa có bằng chứng về exfil, vẫn xem integrity/availability và rủi ro quyền riêng tư.

### 27.2. DSAR không kết thúc khi chỉ gửi email cho importer

```mermaid
sequenceDiagram
    participant S as Chủ thể
    participant P as Privacy/DSAR
    participant O as Data Owner
    participant E as Exporter Systems
    participant I as Importer
    participant U as Subprocessor
    S->>P: Yêu cầu theo quyền áp dụng
    P->>P: Xác minh chủ thể và phạm vi
    P->>O: Xác định datasets, transfers và ngoại lệ
    O->>E: Truy vấn/giới hạn dữ liệu nguồn
    E->>I: Yêu cầu sửa/xóa/hạn chế đúng scope
    I->>U: Phối hợp onward copies khi cần
    U-->>I: Evidence hoặc phần còn tồn
    I-->>E: Kết quả và giới hạn
    E-->>P: Trạng thái verified/partial/exception
    P-->>S: Phản hồi trung thực theo luật
```

Nếu importer mới **ACKNOWLEDGED**, không trả lời rằng đã **DELETED_EVERYWHERE**. Một yêu cầu xóa có thể có ngoại lệ theo nghĩa vụ xác minh; ngoại lệ của một bản ghi không tạo quyền dùng bản ghi đó cho quảng cáo hoặc AI khác.

### 27.3. Backup/restore và thay đổi chính sách

Khi restore snapshot cũ, phải replay/reconcile:

- Quyết định xóa/hạn chế và trạng thái consent/objection.
- Vendor/transfer activity đã bị suspend.
- API keys và access grants đã thu hồi.
- Các subprocessor hoặc quốc gia đã bị loại khỏi phạm vi.
- Data retention/disposition đã đến hạn.
- Những job/queue có thể phát dữ liệu thêm.

Một backup khôi phục thành công **chưa phải khôi phục tuân thủ privacy** nếu quyền và policy bị phục hồi ngược.

## 28. Monitoring rủi ro sau khi approval

| Chỉ số hoặc evidence | Muốn phát hiện | Cần nhớ |
| --- | --- | --- |
| Outbound endpoint vs transfer registry | Data flow mới chưa review | Cả SDK và backend |
| Actual processing locations vs approved | Region/remote access drift | Không chỉ DB primary region |
| New subprocessor disclosures | Onward recipient mới | Vendor self-report cần kiểm chứng |
| Field count and exact-field diff | Payload mở rộng | Không log PII đầy đủ |
| Policy versions used by worker | Permit stale khi đã suspend | Test cache/queue |
| Key access and crypto controls | Importer có plaintext ngoài thiết kế? | KMS logs, threat model |
| Transfer-related DSAR completion | Quyền có đi tới importer? | ACK khác hành động |
| Vendor retention/deletion evidence | Bản sao được quản trị? | Backup và subprocessor |
| Incident response and notification reviews | Khi có sự cố thì phối hợp đúng? | Role/law/time khác nhau |
| Change in local law/practice | Transfer safeguards còn hiệu quả? | Legal review có ngày |
| Number of unknown locations | Bản đồ incomplete | Không tính unknown như safe |
| Approved transfers without current owner | Thiếu accountability | Cần review/recertification |
| PIA/DPIA/TIA legal triggers | Nghĩa vụ mới? | Không dùng điểm L×S tùy ý |
| Residual risk mitigation tests | Control hiệu quả thực? | Evidence thay lời hứa |

### 28.1. Audit minimization

Không dùng mục đích đánh giá transfer để thu mọi email/điểm và lưu vào log. Audit có thể giữ:

```text
activity_id + policy_version + actor_ref
+ importer_ref + destination_category
+ operation + decision + reason_code + timestamp
+ bounded_correlation_id
```

Các reference này cũng có thể là dữ liệu cá nhân hoặc metadata nhạy cảm, cần quyền, retention và bảo vệ riêng.

## 29. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai/thiếu | Cách đúng hơn |
| --- | --- | --- |
| “DB ở trong nước nên không có transfer risk” | SDK, remote support, logs có thể ra nước ngoài | Map data plane thực |
| “Dùng TLS thì transfer an toàn” | Importer có thể đọc plaintext | Phân tích key custody, purpose và laws |
| “Đã ký NDA/SCC là xong” | Contract không tự bảo vệ trước mọi rủi ro | Kiểm tra đúng tool, TIA và supplementary measures nếu cần |
| “Mọi hoạt động Việt Nam phải dùng SCC” | SCC là công cụ theo bối cảnh GDPR | Đánh giá luật áp dụng riêng |
| “TIA châu Âu bằng hồ sơ chuyển theo Việt Nam” | Yêu cầu pháp lý khác nhau | Hai legal gates độc lập khi cùng áp dụng |
| “Mọi hoạt động chuyển đều phải có consent” | Căn cứ/điều kiện có thể khác | Review theo purpose và luật |
| “Miễn hồ sơ nghĩa là miễn bảo vệ dữ liệu” | Ngoại lệ thủ tục không tự miễn luật khác | Ghi rõ scope ngoại lệ |
| “Country adequacy nghĩa là vendor không có rủi ro” | Security, purpose, retention vẫn cần đánh giá | Vendor/flow-specific risk |
| “Không có adequacy là cấm tuyệt đối mọi transfer” | Có cơ chế khác theo điều kiện GDPR | Kiểm tra đúng công cụ và safeguards |
| “Cloud region = nơi duy nhất xử lý” | Có log, support, backup và onward | Inventory tất cả locations |
| “Dữ liệu đã hash là anonymous” | Có thể tái liên kết | Kiểm tra reidentification |
| “Risk=LOW nên không cần legal dossier” | Điểm nội bộ không thay luật | Legal assessment trước approval |
| “Risk score 20 chắc vi phạm pháp luật” | Severity không chứng minh nghĩa vụ hay vi phạm | Phân biệt harm, law và evidence |
| “Bên nhận có ISO nên law/practice không ảnh hưởng” | Security certification không đổi luật sở tại | Destination law assessment |
| “Importer lưu ciphertext nên chẳng có dữ liệu cá nhân” | Metadata, key, context có thể liên kết | Kiểm tra pháp lý và kỹ thuật |
| “Data Owner approve là đủ” | Có thể còn nghĩa vụ Legal/Privacy | Governance đúng thẩm quyền |
| “Vendor không biết subprocessor thì cứ tiếp tục” | Không rõ nơi nhận và quyền | Review/chặn phạm vi chưa đủ |
| “Không cần xem quyền xóa vì data ra nước ngoài” | Rights vẫn cần thực hiện khi áp dụng | Contract/technical workflow |
| “Chỉ đổi region trong YAML” | Data plane có thể không đổi | Egress/infra verification |
| “Job đã enqueue thì được gửi sau khi suspend” | Điều kiện thay đổi | Send-time recheck |
| “Tắt DB là hết chuyển” | SDK, webhook, backup vẫn chạy | Containment toàn data flow |
| “Data export chỉ có email nên ít rủi ro” | Email có thể gắn lịch sử nhạy cảm và phishing | Contextual impact |
| “Đã phê duyệt vendor A thì mọi API của A được phép” | Service/purpose/field khác nhau | Transfer policy theo activity |
| “Xóa ở DB nguồn là xóa tại importer” | Có onward/backup/caches | Rights orchestration và evidence |
| “Một law review từ năm trước dùng mãi” | Luật, practice, vendor, key có thể đổi | Review theo event và định kỳ |
| “Nếu thiếu facts thì tự ghi L=1” | Không biết không đồng nghĩa nguy cơ thấp | `UNKNOWN`, cần evidence |

## 30. Bài tập tình huống

### Bài tập 1 — Cloud primary ở ngoài nước

**Bối cảnh:** Hồ sơ học viên từ Việt Nam được lưu tại cloud region nước A, DR ở nước B. Vendor nói dữ liệu “được mã hóa”.

**Yêu cầu:** Vẽ luồng, xác định role, vùng, quyền khóa, loại dữ liệu, việc cần review theo luật và 5 câu hỏi để vendor chứng minh control.

*Gợi ý:* Xem plaintext, backup, admin, subprocessor và retention; không chỉ at-rest encryption.

### Bài tập 2 — SDK gửi event trực tiếp từ browser

**Bối cảnh:** Trang học chạy analytics SDK gửi UUID học viên, URL bài học và device ID tới endpoint nước ngoài.

**Yêu cầu:** Phân biệt luồng client/backend, khả năng liên kết, mục đích và địa bàn nhận; thiết kế test network và phương án giảm dữ liệu.

*Gợi ý:* Backend API guard không tự chặn SDK direct egress.

### Bài tập 3 — Remote support trên DB nội địa

**Bối cảnh:** Database ở Việt Nam nhưng vendor support ở nước khác có thể xem dữ liệu thật qua màn hình điều khiển.

**Yêu cầu:** Phân tích transfer classification, access scope, JIT, screen recording, luật/role và test thu hồi.

*Gợi ý:* Data residency khác quyền truy cập từ xa.

### Bài tập 4 — Dự đoán bỏ học bằng AI

**Bối cảnh:** AI provider yêu cầu lịch sử học, email, kết quả bài kiểm tra và ghi chú riêng tư để training.

**Yêu cầu:** Viết risk statement, đề xuất 3 phương án không/ít chuyển, đánh giá mục đích riêng vendor, key custody và quyền của chủ thể.

*Gợi ý:* TLS không che nội dung với vendor cần đọc plaintext.

### Bài tập 5 — Chọn transfer mechanism

**Bối cảnh:** Một công ty thuộc phạm vi GDPR chuyển dữ liệu đến importer ở nước thứ ba không có cơ chế adequacy tương ứng trong hoạt động cụ thể.

**Yêu cầu:** Liệt kê các câu hỏi để chọn legal transfer tool, đánh giá SCC/TIA nếu phù hợp và supplementary measures.

*Gợi ý:* Không mặc định một derogation áp dụng thường xuyên; xác minh trường hợp với Legal.

### Bài tập 6 — Hồ sơ Việt Nam năm 2026

**Bối cảnh:** Một doanh nghiệp Việt Nam định dùng nền tảng cloud ngoài nước để xử lý dữ liệu người học thu tại Việt Nam.

**Yêu cầu:** Đối chiếu Luật 91/2025/QH15 Điều 20 và Nghị định 356/2025/NĐ-CP, xác định điều kiện thuộc diện áp dụng/ngoại lệ, loại hồ sơ, owner và nguồn dữ kiện kỹ thuật cần thiết.

*Gợi ý:* Phân biệt quy định hồ sơ với risk assessment nội bộ; không tự kết luận miễn trừ chỉ vì tên dịch vụ.

### Bài tập 7 — Sự cố ở subprocessor nước B

**Bối cảnh:** Importer nước A thông báo subprocessor nước B bị lộ metadata; chưa rõ liệu email học viên có bị ảnh hưởng.

**Yêu cầu:** Thiết kế incident triage, questions to vendor, containment, impact và decision re-review.

*Gợi ý:* Phân biệt facts, claim, unknown; không tự báo “mọi dữ liệu đã lộ”.

### Bài tập 8 — Chứng minh tổng hợp thật sự giảm rủi ro

**Bối cảnh:** Nhóm BI xuất số lượng hoàn thành theo khóa/tuần; vài khóa chỉ có 1 học viên.

**Yêu cầu:** Phân tích tái nhận diện theo nhóm nhỏ, query, người nhận, tần suất xuất và cách giảm rủi ro.

*Gợi ý:* Aggregate chưa chắc đã vô danh khi có auxiliary data.

### Bài tập 9 — Vendor đổi quốc gia remote support

**Bối cảnh:** DB region không đổi, vendor thêm nhóm hỗ trợ ở nước mới.

**Yêu cầu:** Xác định trigger, nơi cần cập nhật register, legal/TIA/risk review, hợp đồng và test JIT.

*Gợi ý:* Chỉ kiểm tra vùng lưu trữ là chưa đủ.

### Bài tập 10 — Transfer policy cache cũ

**Bối cảnh:** Transfer bị suspend, nhưng report worker còn cache `APPROVE_SCOPED` và gửi tiếp qua retry.

**Yêu cầu:** Thiết kế version/invalidation, send-time gate, queue hold, outbound test và khôi phục sau sự cố.

*Gợi ý:* Approval phải có thời gian và scope; retry không tự kế thừa quyền cũ.

### Bài tập 11 — Key custody gây hiểu lầm

**Bối cảnh:** Vendor tuyên bố “customer-managed keys” nhưng nhân viên họ có thể kích hoạt job decrypt thông qua một service role.

**Yêu cầu:** Phân tích trust boundary, quyền sử dụng key, log, KMS grant, threat model và điều kiện hiệu quả của encryption.

*Gợi ý:* Tên tính năng không chứng minh importer không thể đọc plaintext.

### Bài tập 12 — Yêu cầu xóa xuyên ba nước

**Bối cảnh:** Người dùng yêu cầu xóa; dữ liệu có ở primary DB, analytics warehouse nước A, AI artifact nước B và backup nước C.

**Yêu cầu:** Thiết kế state machine, vendor rights workflow, ngoại lệ retention, bằng chứng xóa và restore reconciliation.

*Gợi ý:* `VENDOR_ACKNOWLEDGED` khác `ACTION_VERIFIED`.

### Bài tập 13 — Đánh giá hai phương án kiến trúc

**Bối cảnh:** A: full history tới global AI vendor. B: feature extraction tại nguồn, chỉ gửi thống kê không định danh khi đủ mục đích.

**Yêu cầu:** So sánh inherent/privacy harm, chi phí control, legal applicability, quyền và residual risk; lập decision memo có bằng chứng.

*Gợi ý:* Không cho điểm quốc gia bằng định kiến; rủi ro theo activity và importer.

## 31. Checklist đánh giá rủi ro khi chuyển dữ liệu

### Phạm vi và mapping

- [ ] Có processing purpose cụ thể, Data Owner và Processing Owner.
- [ ] Xác định **exporter, importer, subprocessor và onward recipients** theo hoạt động.
- [ ] Có quốc gia/vùng lưu trữ, xử lý, remote support, backup, AI logs và analytics.
- [ ] Đã đối soát backend, mobile/web SDK, queue, ETL, BI, logs và cloud replication.
- [ ] Có data categories, trường, độ chi tiết, bản ghi, tenant, tần suất và retention.
- [ ] Có phân biệt ciphertext/plaintext/metadata, key custody và khả năng liên kết.
- [ ] Đã đánh giá phương án **không chuyển hoặc giảm dữ liệu**.

### Legal và quyền

- [ ] Đã xác định luật áp dụng theo thời điểm, vai trò, địa bàn và nguồn dữ liệu.
- [ ] Với Việt Nam, khi liên quan đã đối chiếu **Luật 91/2025/QH15, Nghị định 356/2025/NĐ-CP và văn bản sửa đổi/hướng dẫn mới**.
- [ ] Đã kiểm tra scope Điều 20, nghĩa vụ hồ sơ, ngoại lệ và các thủ tục được áp dụng theo trường hợp.
- [ ] Với GDPR khi áp dụng, đã kiểm tra Chapter V, transfer mechanism và TIA/supplementary measures khi cần.
- [ ] Không dùng SCC để thay hồ sơ Việt Nam hoặc vice versa.
- [ ] Có review mục đích bên gửi/bên nhận, independent use, contract và notice.
- [ ] Consent/preference khi cần được xác minh **đúng chủ thể, đúng purpose**.
- [ ] Quyền truy cập, sửa, xóa, hạn chế, phản đối và redress được phân tích theo luật áp dụng.
- [ ] Data localization, ngành, dữ liệu đặc biệt/trẻ em và yêu cầu khác đã được kiểm tra nếu liên quan.
- [ ] Không lấy điểm risk nội bộ để miễn legal obligations.

### Risk và safeguard

- [ ] Mỗi risk statement có sự kiện, nguyên nhân, nhóm chủ thể và hậu quả cụ thể.
- [ ] Đã đánh giá destination law/practice với nguồn ngày và giới hạn rõ.
- [ ] Đã xem tiếp cận dữ liệu theo yêu cầu nhà nước trong ngữ cảnh đúng importer/flow.
- [ ] Đã đánh giá khả năng thực thi quyền và biện pháp khắc phục.
- [ ] Có inherent risk, mitigation và residual risk hoặc `UNKNOWN` khi thiếu evidence.
- [ ] Đã test **effectiveness** của encryption, key separation và access policies.
- [ ] Có field/recipient allowlist, object/tenant checks và egress control.
- [ ] Onward transfers có contract, location, change process và retention tương ứng.
- [ ] Dữ liệu pseudonym/aggregate đã được xem khả năng tái nhận diện.
- [ ] Có PIA/DPIA/TIA/impact dossier riêng theo yêu cầu thực, không lẫn khái niệm.
- [ ] Chưa dùng risk acceptance để hợp thức hóa mục đích/luồng bị giới hạn.

### Triển khai, giám sát và vòng đời

- [ ] Approval có purpose, recipient, locations, fields, owner, reviewer, hiệu lực và version.
- [ ] `DRAFT`, `PENDING`, `REVIEW_REQUIRED` không được runtime coi là permit.
- [ ] Không tin destination/purpose do client tự khai để cấp quyền.
- [ ] DTO/projection và network contract test giới hạn đúng trường.
- [ ] Worker/queue/retry có send-time policy checks và logic suspend.
- [ ] Có evidence actual endpoint/region, không chỉ cấu hình vendor.
- [ ] Vendor support có least privilege, JIT và quyền remote được review.
- [ ] Rights workflow liên kết importer, subprocessor, backup và AI artifacts.
- [ ] Incident response có khả năng dừng đúng luồng, thu hồi key và thông báo theo luật khi cần.
- [ ] Restore không làm hồi sinh trạng thái consent/permission/transfer cũ.
- [ ] Có review trigger khi luật, purpose, data, recipient, country, key custody hoặc retention thay đổi.
- [ ] Có quyền xem/retention riêng cho evidence và audit, không lưu full PII trong logs.
- [ ] Khi không có bảo đảm hiệu quả trong phạm vi luật yêu cầu, có phương án **không chuyển/đình chỉ/thay thiết kế**.

## 32. Mẫu kết luận một báo cáo đánh giá

Một báo cáo có thể kết thúc bằng bảng:

| Mục | Nội dung phải điền |
| --- | --- |
| Hoạt động | Purpose, exporter, importer, dataset, subject groups |
| Phạm vi | Fields, recipients, locations, remote access, onward |
| Legal outcome | Luật áp dụng, hồ sơ/transfer tool cần, reviewer, thời điểm |
| Alternatives | Local processing, aggregate, reduced fields và kết quả so sánh |
| Main harms | Risk statements tập trung vào chủ thể |
| Destination assessment | Luật/thực tiễn, evidence, giới hạn và người review |
| Safeguards | Crypto, key custody, minimization, contract, rights, retention |
| Validation | Test ID, date, kết quả, lỗi chưa xử lý |
| Residual risk | Theo scenario, kể cả unknowns, không chỉ tổng điểm |
| Decision | `APPROVE_SCOPED`, `REVIEW_REQUIRED`, `REDESIGN`, `SUSPEND` |
| Conditions | Owner, deadline nội bộ, expiry và trigger re-review |
| Operational controls | Policy version, egress, monitoring, DSAR, incident |
| Sign-off | Người có thẩm quyền và tham chiếu đánh giá chuyên môn |

### 32.1. Ví dụ diễn giải kết luận đúng mức

> “Use case báo cáo tuần được đề xuất gửi dataset aggregate qua importer X; chưa chứng minh importer không thể tái nhận diện ở nhóm dưới ngưỡng đã xác định và chưa hoàn tất xác minh vùng backup. Pháp lý đang rà soát diện hồ sơ và điều kiện theo quy định áp dụng. **Kết luận: REVIEW_REQUIRED, không bật chuyển dữ liệu mới**. Data Owner kiểm tra aggregation; Vendor Owner bổ sung map vùng; Engineering làm network/field test; Privacy/Legal đánh giá lại khi đủ evidence.”

Cách viết này tốt hơn “Risk low – approved by IT” vì phân biệt **sự thật, điều còn thiếu, điều kiện pháp lý và người chịu trách nhiệm**.

## 33. Nguồn học và phạm vi diễn giải

Các nguồn chính thức dùng để kiểm tra **khung pháp luật tổng quát**, không phải chứng thư tuân thủ cho một hệ thống cụ thể:

1. **Quốc hội Việt Nam**, [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160), đặc biệt Điều 20–22 khi đánh giá hoạt động xuyên biên giới và hồ sơ.
2. **Chính phủ Việt Nam**, [Nghị định số 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160), về quy trình và nội dung hướng dẫn tương ứng.
3. **European Commission**, [Rules on international data transfers](https://commission.europa.eu/law/law-topic/data-protection/international-dimension-data-protection/rules-international-data-transfers_en).
4. **European Commission**, [Standard Contractual Clauses (SCC)](https://commission.europa.eu/law/law-topic/data-protection/international-dimension-data-protection/standard-contractual-clauses-scc_sw).
5. **EDPB**, [Recommendations 01/2020 – Supplementary Measures](https://www.edpb.europa.eu/public-consultations/recommendations-012020-on-measures-that-supplement-transfer-tools-to-ensure_en).
6. **EU legal text**, [Commission Implementing Decision (EU) 2021/914 về SCC](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=celex%3A32021D0914).

**Mốc đối chiếu: 30/11/2026.** Khi áp dụng thật, kiểm tra bản mới nhất, văn bản sửa đổi, hướng dẫn cơ quan có thẩm quyền, luật chuyên ngành, những quyết định còn hiệu lực và nghĩa vụ theo vai trò của tổ chức. Không dựa vào bản dịch hoặc bản tóm lược khi cần một kết luận pháp lý có hiệu lực.

## 34. Tổng kết

1. **Đánh giá rủi ro khi chuyển dữ liệu là đánh giá một hoạt động cụ thể**, không chỉ tên quốc gia hay cloud provider.
2. **Đường đi thực tế rộng hơn vị trí máy chủ:** SDK, API, logs, support từ xa, replication, AI và subprocessor có thể tạo thêm điểm tiếp cận hoặc bên nhận.
3. **Legal gate và risk gate độc lập nhưng liên quan:** hồ sơ/cơ chế chuyển theo luật không tự chứng minh data minimization, crypto, retention và rights; điểm risk thấp không miễn thủ tục luật.
4. **Khung Việt Nam năm 2026** và **GDPR Chapter V khi áp dụng** có yêu cầu riêng; không đồng nhất hồ sơ đánh giá chuyển dữ liệu của Việt Nam với TIA/SCC ở EU.
5. **Rủi ro phải mô tả từ góc nhìn cá nhân:** tiết lộ, giám sát, dùng sai mục đích, khó khắc phục, tái nhận diện, không thể xóa và tác động tới quyết định.
6. **Biện pháp bổ sung cần hiệu quả trong hoàn cảnh thật:** TLS, encryption at rest, SCC và chứng nhận riêng lẻ không tự giải quyết mọi rủi ro khi importer cần plaintext hoặc thiếu quyền khắc phục.
7. **Giảm dữ liệu trước khi chuyển** thường là biện pháp mạnh: aggregate, ít trường, xử lý tại nguồn hoặc không chuyển nếu vẫn đạt mục tiêu.
8. **Transfer phải có version, owner, expiry và kiểm chứng:** recipient/destination/field/purpose gate, SDK/network tests, rights, retention, incident và re-review theo sự kiện.
9. **Khi thiếu điều kiện bắt buộc hoặc không có safeguard hiệu quả trong phạm vi yêu cầu, phải dừng hoặc thiết kế lại**, không dùng `APPROVED` hoặc risk acceptance để vượt qua.

> **Câu hỏi cuối bài:** “Dữ liệu cá nhân **nào của ai**, đi qua **những nước, nhà cung cấp và quyền truy cập nào**, phục vụ **mục đích nào**, có thể gây **hại gì cho cá nhân**, có **cơ chế pháp lý và biện pháp thực sự hiệu quả nào**, và bằng chứng kiểm thử nào cho thấy chúng ta có thể **ngừng, sửa, xóa hoặc khắc phục** khi điều kiện thay đổi?”


