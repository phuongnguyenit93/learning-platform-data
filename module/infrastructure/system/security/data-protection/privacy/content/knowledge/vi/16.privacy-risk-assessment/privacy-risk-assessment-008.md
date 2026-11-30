# Rủi ro từ thay đổi kiến trúc

Một nền tảng học tập trước đây dùng một ứng dụng đơn khối, lưu hồ sơ học viên và điểm trong một cơ sở dữ liệu nội bộ. Nhóm kỹ thuật quyết định tách thành microservices, đưa sự kiện học tập lên message broker, đẩy dữ liệu vào data warehouse và dùng dịch vụ AI bên ngoài để gợi ý lộ trình học. Về hiệu năng, kiến trúc mới có thể tốt hơn. Nhưng trước đây dữ liệu điểm chỉ ở Learning Service, nay nó xuất hiện trong sự kiện, hàng đợi lỗi, log, kho phân tích, feature store và có thể được chuyển tới đối tác. **Mỗi thay đổi đường đi, bản sao, người nhận hoặc mục đích xử lý đều có thể làm thay đổi rủi ro đối với quyền riêng tư — ngay cả khi không phát sinh một cuộc tấn công.**

Bài thuộc chương **Đánh giá rủi ro privacy** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Trọng tâm là **rủi ro từ thay đổi kiến trúc** (*privacy risks introduced by architectural change*): cách phát hiện thay đổi tác động đến dữ liệu cá nhân, mô hình hóa trước/sau, phân tích hậu quả đối với chủ thể dữ liệu, thiết kế kiểm soát và xác định khi nào phải rà soát hoặc cập nhật hồ sơ đánh giá tác động. Bài liên kết với Privacy by Design, giới hạn mục đích, tối thiểu hóa, minh bạch, lawful basis, consent, chia sẻ, lưu giữ, xóa và quyền của chủ thể.

> **Luận điểm cốt lõi:** “Không đổi tính năng người dùng thấy” **không có nghĩa** “không đổi hoạt động xử lý dữ liệu cá nhân”. Khi thay kiến trúc, phải hỏi: **dữ liệu gì đi qua ranh giới mới, ai có thể nhìn thấy hoặc sử dụng nó, tồn tại thêm ở đâu/bao lâu, có làm thay đổi mục đích và khả năng thực hiện quyền không, và bằng chứng nào chứng minh các giới hạn vẫn có hiệu lực?**

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích tại sao một thay đổi kiến trúc kỹ thuật có thể tạo **rủi ro privacy mới** ngay cả khi các chức năng kinh doanh không đổi.
2. Phân biệt rủi ro an toàn thông tin với rủi ro tới quyền, sự tự chủ và lợi ích của chủ thể dữ liệu.
3. Lập bản đồ kiến trúc và luồng dữ liệu **trước–sau** thay đổi: nguồn, bản sao, biến đổi, quyền truy cập, nhà nhận, nơi lưu và retention.
4. Nhận diện rủi ro đặc trưng của microservices, event streaming, data lake, cloud, multi-tenant, SDK, AI/ML, API và hệ thống bên thứ ba.
5. Xây **trigger rà soát tác động** trước khi triển khai hoặc khi rủi ro hoạt động xử lý thay đổi.
6. Sử dụng kịch bản rủi ro, thang mức độ ảnh hưởng và khả năng xảy ra một cách thận trọng; phân biệt rủi ro gốc với rủi ro còn lại.
7. Thiết kế kiểm soát cụ thể: purpose binding, dữ liệu tối thiểu, tenant isolation, schema contracts, retention, xóa xuyên hệ thống, consent gates, audit và đối soát.
8. Liên kết đánh giá rủi ro vào ADR, pull request, CI/CD, canary, giám sát production và quản trị vendor.
9. Xây các ca kiểm thử phủ sự kiện cũ, replay, restore, chia sẻ ngoài phạm vi và các tình huống “không có sự cố bảo mật nhưng vẫn có tác động privacy”.
10. Biết giới hạn của đánh giá tự động: kết quả kỹ thuật hỗ trợ quyết định, **không thay thế** kết luận về luật áp dụng và tác động đối với con người.

## 2. Thế nào là một thay đổi kiến trúc có liên quan tới privacy?

**Thay đổi kiến trúc** là thay đổi cấu trúc hệ thống, thành phần, quan hệ, luồng dữ liệu, quyền điều khiển hoặc cách vận hành. Nó có thể xảy ra mà không xuất hiện trong giao diện người dùng.

Ví dụ:

| Thay đổi | Điều được quảng bá | Câu hỏi privacy bị bỏ quên |
| --- | --- | --- |
| Monolith → microservices | Tăng khả năng mở rộng | Có thêm bản sao, token dịch vụ, event và owner nào? |
| Đồng bộ REST → event bus | Giảm phụ thuộc dịch vụ | Payload còn trong queue, DLQ, replay và consumer mới bao lâu? |
| Database → data lake | Phân tích nhanh hơn | Dữ liệu từ nhiều mục đích có bị nối lại và tái sử dụng không? |
| On-prem → cloud region mới | Giảm chi phí | Vị trí xử lý, bên nhận, quyền quản trị và chuyển dữ liệu có đổi? |
| Single tenant → multi-tenant | Tiết kiệm vận hành | Có nguy cơ đọc, export hoặc phân tích chéo tổ chức không? |
| Tích hợp SDK/AI vendor | Ra mắt tính năng nhanh | Dữ liệu được gửi, lưu, tái dùng hoặc suy luận ở đâu? |
| Thêm cache và search index | Tăng tốc truy vấn | Dữ liệu sửa/xóa có được cập nhật ở bản sao này không? |
| Bổ sung observability | Dễ chẩn đoán | Log, trace có chứa email, bài nộp hoặc token không? |
| Thay chính sách backup | Khôi phục tốt hơn | Có tạo thêm bản sao lâu sống và khôi phục trạng thái cũ không? |

Không phải **mọi** thay đổi kiến trúc đều dẫn tới rủi ro cao hoặc bắt buộc có cùng một thủ tục đánh giá. Bước đầu là **sàng lọc phạm vi thay đổi và tác động**; sau đó quyết định mức đánh giá theo pháp luật, mức rủi ro và quy trình tổ chức.

### 2.1. Phân biệt thay đổi nhỏ với thay đổi có ý nghĩa

Cập nhật giao diện thống kê nhưng không thay nguồn, mục đích, người nhận hoặc quyền có thể có tác động privacy thấp. Ngược lại, một thay đổi chỉ một dòng cấu hình `collectAllEvents: true` có thể phát sinh thu thập trên quy mô lớn. **Số dòng code không đo mức rủi ro privacy.**

## 3. Rủi ro privacy khác gì rủi ro an ninh?

**Rủi ro an ninh** thường xem xét mất tính bí mật, toàn vẹn, khả dụng do truy cập, sửa đổi hoặc gián đoạn trái phép. **Rủi ro privacy** rộng hơn: ngay cả xử lý “được phép về mặt kỹ thuật” có thể gây tác động không mong muốn tới cá nhân nếu mục đích, mức thu thập, thời hạn, tính minh bạch hoặc quyền kiểm soát không phù hợp.

| Tình huống | Có nhất thiết là security incident? | Privacy risk vẫn có thể tồn tại |
| --- | --- | --- |
| Dữ liệu học viên gửi tới vendor theo API có TLS | Không | Bên nhận/mục đích mới chưa được đánh giá, thông báo thiếu |
| ETL ghép điểm với hành vi quảng cáo bằng tài khoản dịch vụ hợp lệ | Không | Sử dụng sai mục đích, phân loại và lập hồ sơ ngoài kỳ vọng |
| Log lưu địa chỉ email và payload nhạy cảm lâu hơn dự kiến | Không cần có kẻ tấn công | Tăng lưu giữ và bề mặt tiếp xúc |
| Tenant A nhìn thấy điểm Tenant B do lỗi IAM | Có | Đồng thời là vi phạm riêng tư và an ninh |
| Không thể xóa dữ liệu ở feature store | Không | Quyền của chủ thể không được thực hiện |
| Mô hình dự đoán sai khiến học viên mất cơ hội học bổng | Có thể không | Quyết định không công bằng, dữ liệu suy luận và thiếu giải thích |
| Kho dữ liệu mã hóa tốt nhưng mọi nhân viên analytics xem được | Không nhất thiết đã bị tấn công | Quyền truy cập quá rộng so với mục đích |

Hướng dẫn **NIST Privacy Framework** coi quản trị privacy risk là hoạt động bảo vệ cá nhân trong quản trị rủi ro tổ chức; không nên giới hạn danh mục rủi ro vào CVE hay kết quả pentest.

## 4. Đặt cá nhân ở trung tâm thay vì chỉ chấm mức tổn thất của công ty

Một lỗi thường gặp trong đánh giá rủi ro là chỉ hỏi: “Công ty có bị phạt không?” Điều quan trọng hơn là **ai chịu ảnh hưởng và ảnh hưởng như thế nào**.

Các hậu quả đáng xem xét:

- Lộ điểm, hồ sơ sức khỏe, thông tin liên hệ hoặc tài liệu riêng của học viên.
- Bị theo dõi quá mức hoặc bị liên kết hành vi giữa các ngữ cảnh không mong đợi.
- Bị suy đoán về khả năng học tập, hoàn cảnh hoặc xu hướng cá nhân.
- Bị tiếp thị, từ chối cơ hội hoặc đối xử khác biệt từ dữ liệu sai/thiếu.
- Mất khả năng từ chối, rút đồng ý, truy cập, sửa hoặc xóa.
- Không biết bên nào nhận dữ liệu hoặc không có kênh phản đối.
- Dữ liệu của trẻ em hoặc người dễ bị tổn thương bị xử lý ngoài bối cảnh.
- Bị ảnh hưởng kéo dài vì dữ liệu được sao chép, lưu giữ hoặc khôi phục lại.

Các tác động có thể **phi vật chất**: giảm quyền tự chủ, áp lực, mất riêng tư, tổn hại danh tiếng, khó chứng minh quyền hoặc mất niềm tin. Không nên chấm “thấp” chỉ vì chưa định lượng được tiền.

## 5. Cơ sở pháp lý và tài liệu tham chiếu

### 5.1. Việt Nam: hồ sơ đánh giá tác động xử lý dữ liệu cá nhân

**Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15**, có hiệu lực từ **01/01/2026**, quy định về đánh giá tác động xử lý dữ liệu cá nhân tại **Điều 21** và cập nhật hồ sơ tại **Điều 22**, cùng các trường hợp và đối tượng áp dụng.

**Nghị định 356/2025/NĐ-CP**, có hiệu lực từ **01/01/2026**, quy định chi tiết tại **Điều 19–20** về nội dung, thủ tục hồ sơ đánh giá tác động và việc cập nhật. Những nội dung quan trọng đối với thay đổi kiến trúc gồm:

- Mô tả **mục đích, loại dữ liệu, hoạt động xử lý và sơ đồ luồng dữ liệu**;
- Phương án bảo vệ dữ liệu, **sơ đồ thiết kế hệ thống**, cách xin đồng ý khi có liên quan, lưu giữ/xóa/hủy;
- Đánh giá tuân thủ, ảnh hưởng và rủi ro, hậu quả không mong muốn, biện pháp giảm/loại bỏ;
- Cập nhật hồ sơ khi có thay đổi theo **những trường hợp và mốc tương ứng của luật/nghị định**.

Một dự án chuyển từ một DB sang event bus hoặc cloud có thể làm **sơ đồ, bên xử lý, mục đích, luồng, chính sách lưu/xóa hoặc biện pháp bảo vệ trong hồ sơ không còn đúng**. Phải đánh giá có cần cập nhật hồ sơ và thủ tục liên quan, không dùng câu “đây chỉ là thay hạ tầng” để bỏ qua. **Không tự kết luận mọi thay đổi kiến trúc đều có cùng hạn cập nhật**; các trường hợp cập nhật định kỳ hoặc ngay có điều kiện cụ thể.

### 5.2. GDPR: Article 25 và DPIA ở Article 35

Theo **GDPR**:

- **Điều 25** yêu cầu bảo vệ dữ liệu theo thiết kế và theo mặc định.
- **Điều 35(1)** yêu cầu DPIA **trước khi xử lý** khi một loại hoạt động xử lý có khả năng dẫn đến **rủi ro cao** đối với quyền và tự do của cá nhân, xét bản chất, phạm vi, bối cảnh, mục đích và công nghệ.
- **Điều 35(7)** nêu thành phần đánh giá, gồm mô tả xử lý, tính cần thiết/tương xứng, rủi ro và biện pháp giảm thiểu.
- **Điều 35(11)** yêu cầu rà soát khi cần, ít nhất khi rủi ro của hoạt động xử lý thay đổi.
- **Điều 36** liên quan tham vấn trước với cơ quan giám sát trong điều kiện được quy định; không được thay bằng một bước đánh dấu tùy ý trong Jira.

DPIA theo GDPR **không đồng nhất về đối tượng, tiêu chí kích hoạt, nội dung hay thủ tục** với hồ sơ đánh giá tác động tại Việt Nam. Với sản phẩm phục vụ nhiều khu vực, cần xác định **luật thực sự áp dụng cho hoạt động nào**.

### 5.3. Tài liệu kỹ thuật tham chiếu

NIST Privacy Framework là bộ công cụ **tự nguyện** để giúp tổ chức xác định và quản trị rủi ro privacy; không tự mang nghĩa một chứng nhận tuân thủ. Có thể dùng để tổ chức các hoạt động nhận diện, quản trị, kiểm soát, truyền đạt và bảo vệ dữ liệu.

Nội dung bài là hướng dẫn học thuật, kỹ thuật và vận hành; không phải kết luận pháp lý cho một doanh nghiệp cụ thể. Khi triển khai phải đối chiếu nguồn luật, hợp đồng và tính chất hoạt động.

## 6. Xác định “đơn vị thay đổi” trước khi đánh giá

Không nên dùng tiêu đề pull request làm phạm vi duy nhất. Đánh giá nên xem một **architecture change unit** có cấu trúc:

| Thành phần | Ví dụ |
| --- | --- |
| `changeId` | `ARCH-PRIV-008` |
| Tính năng/luồng | Cập nhật tiến độ học sang pipeline phân tích |
| Trước thay đổi | Learning DB nội bộ, API đọc trực tiếp |
| Sau thay đổi | DB → event broker → ETL → warehouse → model |
| Mục đích | Báo cáo học tập, có nguy cơ mở rộng sang quảng cáo |
| Loại dữ liệu | Student ID, course ID, điểm, event thời gian |
| Nhóm chủ thể | Học viên, gồm trẻ em nếu sản phẩm có |
| Các bên | Controller, cloud provider, data processor, vendor |
| Môi trường/khu vực | Production, backup, khu vực xử lý |
| Chính sách thay đổi | Quyền truy cập, consent, retention, deletion |
| Các phụ thuộc | SDK, ETL, CRM, BI, quyền DSAR |
| Người quyết định | Product/data/privacy/security/engineering owner |

**Đơn vị đánh giá phù hợp** thường là **hoạt động xử lý và dữ liệu bị tác động**, không đơn giản là repository, pod hay dịch vụ.

### 6.1. Phân biệt *change delta* với hiện trạng

Đánh giá cả:

- **Before:** những gì đã được thiết kế, phê duyệt và đang vận hành;
- **After:** cách dữ liệu sẽ thực sự đi, nơi lưu và hành động mới;
- **Delta:** ranh giới, dữ liệu, người nhận, mục đích, thời hạn, quyền và kiểm soát khác đi;
- **Cumulative impact:** nhiều thay đổi nhỏ kết hợp thành dữ liệu/khả năng xử lý lớn hơn.

Một migration giữ nguyên sơ đồ logic nhưng tăng quyền service account từ một bảng lên toàn warehouse vẫn là **thay đổi rủi ro đáng kể**.

## 7. Vẽ bản đồ luồng dữ liệu trước–sau

### 7.1. Trước thay đổi

```mermaid
flowchart LR
    U["Học viên"] --> A["Learning Monolith"]
    A --> DB[("Learning DB")]
    DB --> R["Báo cáo nội bộ có giới hạn"]
    A --> N["Email dịch vụ khi cần"]
```

### 7.2. Sau thay đổi

```mermaid
flowchart LR
    U["Học viên"] --> API["Learning API"]
    API --> DB[("Learning DB")]
    API --> B["Event Broker"]
    B --> DLQ["Dead-letter Queue"]
    B --> ETL["Stream ETL"]
    ETL --> WH[("Data Warehouse")]
    WH --> BI["BI Dashboard"]
    WH --> FEAT["Feature Store"]
    FEAT --> AI["AI/ML Service"]
    AI --> V["External Processor nếu dùng"]
    DB --> BACK["Backup / Replica"]
    API --> OBS["Logs / Traces"]
    B --> OBS
    ETL --> OBS
```

Không phải tất cả mũi tên trên đều là vi phạm. Nhưng mỗi **nút mới** có thể phát sinh câu hỏi: dữ liệu nào, vì sao cần, ai có quyền, thuộc mục đích gì, giữ bao lâu, có thể xóa và khôi phục thế nào?

### 7.3. Bảng delta để kiểm tra

| Thuộc tính | Trước | Sau | Điều cần đánh giá |
| --- | --- | --- | --- |
| Bản sao dữ liệu | DB chính | DB, broker, DLQ, warehouse, cache | Tăng retention và bề mặt tiếp xúc? |
| Bên nhận | Nội bộ | Nội bộ + processor mới | Vai trò, hợp đồng, minh bạch, vị trí |
| Mục đích | Theo dõi học | Theo dõi + phân tích + dự đoán | Mở rộng mục đích/lawful basis? |
| Định danh | Student ID ở backend | ID xuất hiện trong nhiều event | Linkability và rủi ro suy luận? |
| Quyền truy cập | Nhóm học vụ | Data engineers/analysts/service accounts | Least privilege, tenant separation? |
| Xóa | DB theo ID | DB + queue + features + warehouse | Xóa/restrict/replay có đầy đủ? |
| Giám sát | Log API tối thiểu | Distributed traces | Có log payload/PII quá mức? |

**Không đánh giá chỉ từ sơ đồ do kiến trúc sư vẽ.** Xác nhận bằng event schema, cấu hình cloud, quyền, quy tắc ETL và dữ liệu quan sát được trong môi trường thử nghiệm.

## 8. Phân loại trigger thay đổi kiến trúc

Các trigger nên tự động chuyển một thay đổi vào bước **privacy impact screening**:

| Trigger | Ví dụ | Câu hỏi cần làm rõ |
| --- | --- | --- |
| Thêm loại dữ liệu | SDK mới thu device ID hoặc location | Có cần, có thông báo và căn cứ phù hợp? |
| Thêm mục đích | Điểm học được dùng gợi ý việc làm | Mục đích mới có tương thích/được phép không? |
| Thêm bên nhận | Gửi event sang vendor | Vai trò, hợp đồng, điều kiện chia sẻ? |
| Đổi khu vực/xuyên biên giới | Bật region backup khác | Nghĩa vụ chuyển dữ liệu và tiếp cận? |
| Thay cơ chế định danh | Thay email bằng stable global ID | Có tăng liên kết chéo bối cảnh? |
| Thay topology dữ liệu | Nguồn nội bộ → event bus | Bản sao/consumer/retention mới? |
| Thay quyền | Service account nhận quyền đọc mọi tenant | Truy cập quá mức và phân lập dữ liệu? |
| Thay lưu giữ | Chuyển log từ 7 ngày thành 180 ngày | Mục đích, tối thiểu hóa và xóa? |
| Thay cách chấm/ra quyết định | AI tạo đánh giá học viên | Rủi ro phân loại và quyền giải thích? |
| Thay cơ chế xóa | Xóa soft-delete thay vì hard-delete | Quyền và retention thực tế có đổi? |
| Thay kiến trúc backup | Snapshot vùng mới | Restore, bản sao còn sống và vị trí? |
| Thay nhóm người dùng | Thêm học viên nhỏ tuổi | Điều kiện bảo vệ bổ sung? |
| Mở rộng quy mô | Từ một lớp sang toàn trường | Phạm vi/tác động/lượng người tăng? |

**Trigger ≠ kết luận đã có rủi ro cao.** Trigger yêu cầu **xem xét có cấu trúc**. Người có trách nhiệm quyết định mức độ, kiểm soát và nghĩa vụ cụ thể.

## 9. Microservices: quyền và dữ liệu phân tán

Khi tách monolith thành nhiều dịch vụ, có thể phát sinh các dạng rủi ro:

1. **Quyền dịch vụ mở rộng:** account của Notification Service truy cập trực tiếp Learning DB thay vì đọc một API đã giới hạn dữ liệu.
2. **Bản sao không được quản trị:** mỗi dịch vụ lưu một bản hồ sơ để tăng tốc.
3. **Mất context mục đích:** từ API có `purposeId`, payload đi tiếp chỉ còn `studentId`.
4. **Quên tenant:** một dịch vụ mới không kiểm tra tenant khi đọc ID duy nhất.
5. **Drift phiên bản:** dịch vụ A đã xử lý rút consent, B còn dùng cache cũ.
6. **Chuỗi processor:** dịch vụ gọi SDK hoặc vendor mà data map chưa liệt kê.
7. **Sửa/xóa nửa chừng:** request đi qua nhiều service nhưng chỉ một nơi cập nhật.

### 9.1. Kiểm soát

- **Data ownership:** xác định source of record và owner của từng data class.
- **Contract/API allowlist:** chỉ chia sẻ trường cần cho mục đích đã duyệt.
- **Service identity:** xác thực service-to-service và giới hạn quyền theo hành động/tenant.
- **Purpose binding:** đưa ngữ cảnh xử lý vào policy enforcement, không chỉ log.
- **Distributed rights orchestration:** xử lý sửa, hạn chế, xóa và đối soát trên từng đích.
- **Privacy review cho dependency mới:** mỗi consumer được bổ sung cần được xét dữ liệu/mục đích.

Không dùng số lượng microservice làm chỉ số privacy; quan trọng là **số đường dữ liệu, người có quyền và giới hạn thật**.

## 10. Event streaming: dữ liệu tồn tại ở nơi không ai nhớ

Message broker cho phép dịch vụ tách rời, nhưng cũng tạo nhiều vòng đời dữ liệu:

- Event được **ghi bền vững** để consumer đọc sau;
- Retention topic có thể dài hơn mong muốn;
- Replication tới nhiều vùng hoặc cluster;
- Dead-letter queue chứa lỗi parse và payload nhạy cảm;
- Replay/backfill phát lại dữ liệu sau khi chủ thể rút đồng ý hoặc yêu cầu xóa;
- Consumer mới đọc lại lịch sử cho mục đích chưa được xét;
- Schema evolution thêm trường cá nhân không cần.

### 10.1. Phản mẫu và hợp đồng tối thiểu

**Phản mẫu:**

```json
{
  "eventType": "LessonViewed",
  "studentEmail": "learner@example.test",
  "fullName": "Nguyen Demo",
  "fullSubmissionText": "private study notes",
  "courseId": "C-10",
  "eventTime": "2026-11-20T08:00:00Z"
}
```

Sự kiện “đã xem bài” hiếm khi cần **họ tên, email và toàn bộ bài làm** cho mọi consumer.

**Ví dụ tối thiểu hơn (giả lập):**

```json
{
  "schemaVersion": 4,
  "eventType": "LessonViewed",
  "subjectRef": "scoped-token-123",
  "tenantRef": "tenant-A",
  "purposeId": "learning_progress",
  "courseId": "C-10",
  "eventTime": "2026-11-20T08:00:00Z",
  "dataPolicyVersion": "purpose-policy-v8"
}
```

Khi `subjectRef` còn liên kết tới cá nhân, nó vẫn cần bảo vệ. Một mã giả danh **không mặc nhiên là ẩn danh**.

### 10.2. Những câu hỏi kiểm soát event

- Event có thực sự cần lưu định danh cá nhân hay chỉ cần số liệu tổng hợp?
- Topic, cluster, mirror và DLQ có retention được quản trị không?
- Consumer ACL có giới hạn đúng mục đích, môi trường và tenant?
- Schema registry có phát hiện trường dữ liệu nhạy cảm mới?
- Data subjects có thể yêu cầu tìm, sửa/xóa/hạn chế dữ liệu trong consumer và bản sao không?
- Replay có kiểm tra quyền và trạng thái có hiệu lực hoặc áp dụng quy tắc loại trừ thích hợp?
- Có bằng chứng consumer đã cập nhật sau thay đổi chính sách, không chỉ “đã gửi sự kiện”?

**Chỉ đặt TTL trên topic không giải quyết các bản sao đã đi vào warehouse, logs, vendor hoặc file export.**

## 11. ETL, warehouse và nguy cơ *purpose drift*

Pipeline ETL thường khiến dữ liệu từ mục đích A được dùng cho mục đích B dễ dàng hơn.

Ví dụ:

- Sự kiện học dùng đo tiến độ trong Learning Service;
- ETL nối chúng với email và lịch sử mua khóa học;
- BI hiển thị phân khúc học viên theo điểm và tình trạng tài chính;
- CRM dùng kết quả để gửi quảng cáo;
- Feature store dùng kết quả cho mô hình tuyển chọn.

Dù mỗi bước có account hợp lệ và mã hóa tốt, tổng chuỗi có thể vượt **phạm vi được giải thích, căn cứ xử lý hoặc tính cần thiết**.

### 11.1. Bảng kiểm soát pipeline

| Rủi ro | Biện pháp |
| --- | --- |
| Dùng `SELECT *` làm xuất trường mới không cần | Allowlist schema ở source và sink |
| Join giữa hai mục đích không được đánh giá | Policy cho phép join theo purpose và lineage |
| Export không có hạn lưu | TTL, data lifecycle, inventory và owner |
| BI mặc định truy cập toàn tenant | Row-level security và scope theo mục đích |
| Dữ liệu pseudonym dễ nối lại | Giới hạn mapping, phân quyền và đánh giá linkability |
| Snapshot phân tích không xử lý xóa | Có pipeline xóa/refresh theo subject và hệ quả |
| Backfill tái tạo dữ liệu đã bị hạn chế | Điều kiện loại trừ và kiểm tra ở điểm ghi |
| Mô hình dùng feature sai/bị tranh chấp | Data quality, lineage và khả năng cập nhật |

### 11.2. Ví dụ SQL giới hạn trường

```sql
-- Ví dụ giả định: chỉ chọn trường cần cho báo cáo học tập.
SELECT
    tenant_id,
    scoped_subject_id,
    course_id,
    completion_percent
FROM approved_learning_progress
WHERE tenant_id = :authorized_tenant
  AND processing_purpose = 'learning_progress';
```

Điều kiện SQL chỉ là một lớp. Cần có **nguồn `processing_purpose` đáng tin, role của service, hạn chế join và chính sách sink**. Nếu ứng dụng cho client tự đặt purpose, bộ lọc không bảo vệ được gì.

## 12. Cloud migration: khu vực lưu, quyền hạ tầng và bản sao ẩn

Chuyển workload sang cloud hoặc từ vùng này sang vùng khác cần phân biệt:

- **Vị trí lưu**: dữ liệu chính, replica, snapshot, CDN và log;
- **Vị trí xử lý**: dịch vụ phân tích, hỗ trợ, vận hành hoặc vendor truy cập;
- **Bên cung cấp**: trách nhiệm của cloud provider và các bên khác;
- **Quyền quản trị**: service account, support access, break-glass;
- **Sao lưu và phục hồi**: bản snapshot lưu ở đâu, ai có thể restore;
- **Bản sao điều tra/log**: telemetry có thể ở hệ thống tập trung vùng khác;
- **Chuyển dữ liệu ra nước ngoài**: có điều kiện và hồ sơ phải đánh giá riêng theo luật áp dụng khi xảy ra.

### 12.1. Không nhầm region của DB với toàn bộ luồng dữ liệu

DB ở Region A không chứng minh **mọi dữ liệu** ở Region A. Một công cụ observability có thể nhận trace tại Region B; vendor email hoặc AI có thể xử lý ở vùng khác; backup sao chép sang Region C. Cần lập **residency/transfer map theo luồng**, không chỉ chụp cấu hình một database.

**Không phải cứ dùng cloud là rủi ro cao**, cũng không phải triển khai nội bộ là an toàn tuyệt đối. Đánh giá phải dựa trên dữ liệu, quyền, mục đích, các bên và cơ chế bảo vệ cụ thể.

## 13. Multi-tenant và thay đổi ranh giới tổ chức

Thay đổi từ database-per-tenant sang shared database thường tạo rủi ro **cross-tenant data leakage**. Đối với nền tảng học, một học viên có thể thuộc nhiều lớp/trường nhưng dữ liệu mỗi tổ chức có thể có mục đích và quyền khác nhau.

Các điểm phải kiểm tra:

- Mọi truy vấn có xác thực tenant từ backend hay client có thể tự khai?
- Row-level security có được kiểm chứng cho cả API và analytics/BI?
- Cache key có chứa tenant và scope không?
- Object storage path và signed URL có giới hạn chủ thể/tenant?
- Event partition hoặc topic có kiểm soát quyền tương ứng?
- Search index có hỗ trợ tenant isolation?
- Export và webhook có map đúng tổ chức nhận dữ liệu?
- Những nhân viên được cấp quyền cross-tenant có mục đích cần thiết và audit không?

Một ID toàn cục không tự cấp quyền truy cập toàn cục. **Khóa định danh và quyền đọc là hai khái niệm khác nhau.**

## 14. SDK và thư viện bên thứ ba: thay đổi nhỏ có thể thu dữ liệu lớn

Thêm một SDK phân tích, crash report, quảng cáo hoặc hỗ trợ có thể:

- Thu device ID, IP, event, URL, nội dung màn hình hoặc session replay;
- Chạy **trước** màn hình lựa chọn quyền riêng tư;
- Gửi dữ liệu cho bên nhận chưa có trong data map;
- Tạo bản ghi riêng có retention và chính sách khác;
- Tự động cập nhật cấu hình và thay đổi payload;
- Ghi thông tin nhạy cảm khi người dùng nhập tự do.

### 14.1. Kiểm soát theo lifecycle của SDK

1. Xác định **mục đích** thực sự và đánh giá căn cứ/điều kiện xử lý.
2. Kiểm kê **những trường SDK có thể thu**, không chỉ tên vendor.
3. Chặn khởi tạo hoặc truyền dữ liệu cho mục đích cần lựa chọn chưa hợp lệ.
4. Thiết lập chế độ tối thiểu dữ liệu và loại trường nhạy cảm.
5. Kiểm thử payload trên web/mobile ở trạng thái chưa chọn, từ chối, đồng ý, rút.
6. Quản lý version, cấu hình từ xa, bên nhận, region và retention.
7. Khi ngừng mục đích hoặc vendor, ngừng thu và xử lý dữ liệu đã tồn tại theo nghĩa vụ.

**Một cờ consent tại frontend không đủ** nếu SDK gửi event từ auto-init trước khi cờ được kiểm tra.

## 15. AI/ML và dữ liệu suy luận: rủi ro không chỉ nằm ở input

Thêm mô hình gợi ý hoặc chấm tự động có thể tạo **dữ liệu cá nhân mới** như điểm dự đoán, nhãn khả năng bỏ học hoặc phân nhóm hành vi.

| Câu hỏi | Vì sao quan trọng |
| --- | --- |
| Mô hình nhận những trường nào? | Có dùng dữ liệu nhạy cảm/không cần thiết? |
| Đầu ra lưu theo ai? | Feature hoặc score có liên kết tới cá nhân không? |
| Mục đích suy luận là gì? | Tư vấn học hay quyết định học vụ/quảng cáo? |
| Bên ngoài nhận prompt, file, embedding nào? | Vendor, quyền và retention phải được đánh giá |
| Input/output được lưu cho huấn luyện không? | Mục đích thứ cấp cần kiểm tra |
| Có dữ liệu trẻ em không? | Rủi ro và điều kiện bảo vệ bổ sung |
| Người học biết và có đường kiểm tra hay sửa không? | Minh bạch, độ chính xác, quyền |
| Mô hình gây quyết định ảnh hưởng đáng kể? | Có thể phát sinh nghĩa vụ đánh giá đặc biệt theo luật |

### 15.1. Sai lầm về embedding

Một vector embedding không có tên người dùng vẫn có thể liên kết tới tài liệu cá nhân qua metadata, index hoặc truy vấn tương tự. Nếu chuyển search sang vector database, cần xem:

- Phạm vi metadata, khóa nối và tenant;
- Khả năng loại/xóa vector khi tài liệu nguồn bị xóa;
- Lưu giữ ở index, cache, snapshot và vendor;
- Khả năng lộ nội dung qua truy vấn hoặc đầu ra sinh;
- Tái tạo embedding sau backfill;
- Quyền sử dụng dữ liệu cho mục đích huấn luyện hoặc cải tiến mô hình.

Không tự khẳng định “đã chuyển sang embedding nên dữ liệu đã ẩn danh”.

## 16. Observability, logs và traces: khi công cụ hỗ trợ tạo kho dữ liệu mới

Distributed tracing có thể truyền URL, query string, headers, token, email hoặc payload sang một hệ thống trung tâm. Rủi ro dễ bị bỏ qua vì đội phát triển coi log là “không phải dữ liệu sản phẩm”.

**Những câu hỏi cần hỏi:**

- Có log body của request chứa bài làm, email, số điện thoại, thông tin sức khỏe không?
- Trace có chứa `Authorization` hoặc token truy cập?
- Log có tenant/source purpose và phân quyền xem phù hợp?
- Retention log có dài hơn mục đích chẩn đoán không?
- Có processor/vendor tiếp nhận log hoặc công cụ hỗ trợ từ xa?
- Log lỗi có copy payload sang Slack/ticket/screenshot không?
- Khi xóa/hạn chế, phần dữ liệu trong log và kho dẫn xuất có được xem xét theo luật và policy không?

### 16.1. Redaction trước điểm gửi

Ưu tiên **không tạo dữ liệu nhạy cảm** trong log. Nếu cần log kỹ thuật, ghi code lỗi, correlation ID đã bảo vệ, tên service và thông số tối thiểu. Redact sau khi gửi sang vendor có thể đã quá muộn.

Test cần giả lập payload có dữ liệu nhạy cảm và kiểm tra **cả trace, error reporting, DLQ và dashboard**, không chỉ logger chính.

## 17. Backup, retention và quyền xóa sau thay đổi topology

Thêm snapshot, replica, cache, archive hoặc event replay làm tăng khả năng **dữ liệu tồn tại lâu hơn mục đích** và khó thực hiện quyền.

Ví dụ:

- DB chính xóa email theo một yêu cầu hợp lệ;
- Event cũ còn trong broker, ETL chạy lại;
- Warehouse tái tạo hàng dữ liệu đã xóa;
- Snapshot được restore sau sự cố;
- User vừa đóng tài khoản lại xuất hiện trong CRM.

### 17.1. Kiểm soát vòng đời cần có

- Inventory mọi bản sao: production, search, cache, analytics, backup, vendor;
- Owner và retention cho mỗi bản sao;
- Phân biệt xóa vật lý, hạn chế xử lý và lưu giữ có căn cứ khác;
- Xử lý sự kiện cũ và luồng backfill để dữ liệu không hồi sinh;
- Restore playbook áp dụng lại các quyết định quyền/consent mới hơn snapshot;
- Đối soát đã gửi yêu cầu với đã thực hiện và đã xác minh;
- Kênh liên hệ và thông báo trung thực cho chủ thể.

Không áp dụng một lệnh `DELETE users` rồi tuyên bố “đã xóa mọi nơi”. Ngược lại, không phải mọi backup đều có thể xóa từng record; cần đánh giá đúng điều kiện và phương án bảo vệ theo luật áp dụng.

## 18. Quyền chủ thể khi dữ liệu trở nên phân tán

Một thay đổi kiến trúc phải được kiểm tra với ít nhất bốn luồng quyền điển hình:

| Yêu cầu | Rủi ro kiến trúc | Bài kiểm tra |
| --- | --- | --- |
| Truy cập/cung cấp | Kho mới không được inventory; pseudonym không tìm lại được | Có search plan theo subject, data map và độ tin cậy |
| Chỉnh sửa | Source đã sửa, cache/model/BI vẫn dùng giá trị cũ | Có lineage, version và reconciliation |
| Rút đồng ý/phản đối/hạn chế | Queue hoặc SDK tiếp tục xử lý trạng thái cũ | Kiểm tra tại điểm dùng và đồng bộ đúng mục đích |
| Xóa/kết thúc | Data lake, vendor hoặc replay tái tạo dữ liệu | Có deletion graph, tombstone/retention policy phù hợp và restore test |

Quyền và điều kiện của mỗi yêu cầu cần được xác định theo khuôn khổ pháp luật. **Không phải mọi yêu cầu dẫn tới cùng hành động**, nhưng việc chuyển hệ thống không được làm quyền đã có trở nên bất khả thi mà không có đánh giá và biện pháp xử lý.

### 18.1. Những ràng buộc kiến trúc cần đưa vào thiết kế sớm

- Stable, scoped subject ID và mapping có bảo vệ;
- Data lineage từ nguồn tới bản sao/dẫn xuất;
- Cơ chế tìm dữ liệu theo subject và purpose;
- Khả năng ngừng xử lý tại điểm sử dụng;
- Cách sửa, xóa, hạn chế và đối soát ở mọi consumer cần thiết;
- Quản lý thời gian hiệu lực của lựa chọn và phiên bản policy;
- Vendor API/contract hỗ trợ thực thi quyền;
- Lưu giữ/backup có kiểm soát.

Nếu một data lake chỉ cho truy vấn theo tháng nhưng không thể xác định dữ liệu theo chủ thể, cần xem rủi ro **trước khi** thiết kế ETL nạp dữ liệu cá nhân vào đó.

## 19. Mô hình hóa kịch bản rủi ro theo *data flow*

Để tránh đánh giá quá trừu tượng, mỗi rủi ro nên có **tác nhân, dữ liệu, đường đi, điều kiện, hậu quả và kiểm soát**.

**Mẫu kịch bản:**

```text
WHEN  [thay đổi kiến trúc/điều kiện xảy ra]
AND   [điểm kiểm soát bị thiếu hoặc không còn phù hợp]
THEN  [dữ liệu/hoạt động xử lý có thể vượt phạm vi]
LEADS TO [tác động cụ thể đối với cá nhân]
DETECTED BY [bằng chứng/kiểm thử/giám sát]
MITIGATED BY [kiểm soát và người chịu trách nhiệm]
```

Ví dụ:

> Khi bổ sung consumer Marketing vào topic `LearningProgressUpdated` và topic vẫn chứa điểm chi tiết, nếu broker chỉ kiểm tra quyền đọc topic mà không kiểm soát mục đích, marketing có thể xây phân khúc theo kết quả học **ngoài hoạt động đã được đánh giá**. Hậu quả là học viên bị lập hồ sơ/tiếp thị ngoài kỳ vọng. Giảm rủi ro bằng event theo dữ liệu tối thiểu, consumer approval, policy theo mục đích, quản lý ACL và negative test trước phát hành.

### 19.1. Các nhóm kịch bản nên rà soát

1. **Disclosure:** dữ liệu tới người nhận không được phép hoặc người khác.
2. **Purpose drift:** dữ liệu được dùng cho mục đích thứ cấp không có căn cứ/phạm vi thích hợp.
3. **Overcollection:** thu nhiều trường hoặc theo dõi quá chi tiết.
4. **Overretention:** bản sao dữ liệu tồn tại quá thời hạn/tiêu chí.
5. **Linkability:** ghép các nguồn làm tăng khả năng nhận diện hoặc suy luận.
6. **Inaccuracy:** dữ liệu sai/lỗi thời dẫn tới quyết định không phù hợp.
7. **Loss of agency:** không thể biết, chọn, rút, phản đối hoặc thực hiện quyền.
8. **Exclusion/unfair effect:** dữ liệu dẫn xuất ảnh hưởng cơ hội hoặc quyền lợi.
9. **Governance gap:** không rõ bên kiểm soát, owner hoặc trách nhiệm vendor.
10. **Recovery drift:** replay/restore làm quay lại dữ liệu/trạng thái không còn hiệu lực.

## 20. Chấm rủi ro: có ích nhưng không thay thế phán đoán

Có thể dùng một ma trận nội bộ gồm:

- **Likelihood (L)**: khả năng kịch bản xảy ra trong bối cảnh kiểm soát, mức phức tạp và kinh nghiệm vận hành.
- **Severity (S)**: mức độ tác động tới **quyền, tự do và lợi ích cá nhân**, xét loại dữ liệu, khả năng liên kết, nhóm dễ bị tổn thương, số người và thời gian tác động.

### 20.1. Ví dụ thang mức 1–5

| Mức | Khả năng xảy ra (L) | Tác động (S) đối với chủ thể |
| --- | --- | --- |
| 1 | Rất khó trong điều kiện hiện tại, có bằng chứng kiểm soát | Bất tiện ngắn, phạm vi rất hẹp |
| 2 | Ít xảy ra, cần nhiều điều kiện đồng thời | Tác động hạn chế và có thể khắc phục |
| 3 | Có thể xảy ra, phụ thuộc quy trình/hệ thống | Ảnh hưởng rõ đến kiểm soát dữ liệu hoặc quyền |
| 4 | Dễ xảy ra trong một số luồng, điểm kiểm soát yếu | Tác động lớn, kéo dài hoặc tới nhóm dễ bị tổn thương |
| 5 | Gần như chắc khi gặp luồng nhất định hoặc đã thấy lặp lại | Tổn hại nghiêm trọng/khó khắc phục, ảnh hưởng đáng kể |

Cách tính minh họa:

```text
inherent_score = likelihood_before_controls * severity
residual_score = likelihood_after_controls  * severity_after_controls

1..4   -> theo dõi thông thường
5..9   -> cần kế hoạch giảm thiểu/owner
10..14 -> cần review privacy/security cấp phù hợp
15..25 -> không phát hành khi chưa xử lý và phê duyệt đúng quy trình
```

**Đây là thang giả định để học đánh giá**, không phải các ngưỡng pháp lý của Việt Nam, GDPR hay NIST. Nhân hai số thứ bậc chỉ để **xếp ưu tiên**, không tạo ra một xác suất chính xác. Nhiều rủi ro ràng buộc nguyên tắc xử lý hoặc ảnh hưởng nghiêm trọng **không thể được “chấp nhận” chỉ vì score thấp**.

### 20.2. Rủi ro gốc, kiểm soát và rủi ro còn lại

| Kịch bản | L trước | S trước | Kiểm soát đề xuất | L/S còn lại giả định |
| --- | ---: | ---: | --- | --- |
| Marketing đọc topic tiến độ chứa điểm | 4 | 4 | Topic purpose-specific, policy ACL, payload allowlist | 2 / 3 |
| Tenant A xuất dữ liệu B từ shared DB | 3 | 5 | RLS, backend auth, cross-tenant tests | 1 / 5 |
| DLQ chứa bài nộp vô thời hạn | 4 | 3 | Redaction, TTL, owner, sweep và audit | 2 / 2 |
| Restore làm hồi sinh hồ sơ đã xóa | 3 | 4 | Rights replay, restore gate, kiểm thử định kỳ | 1 / 3 |
| Vendor AI giữ prompt ngoài mục đích | 3 | 5 | Data minimization, hợp đồng, cơ chế cấu hình/kiểm chứng | 2 / 4 |

Các con số **hoàn toàn minh họa**, phải được thay bằng dữ liệu và phương pháp của tổ chức. Không có biện pháp nào được coi là hiệu quả chỉ vì đã ghi tên trên slide; cần **kiểm chứng vận hành**.

## 21. Kiểm soát Privacy by Design theo các lớp kiến trúc

| Lớp | Kiểm soát chủ chốt | Bằng chứng |
| --- | --- | --- |
| Product/purpose | Purpose registry, lawful review, thông báo đúng hoạt động | Hồ sơ mục đích và approval |
| UI/consent | Lựa chọn theo mục đích, không tự bật hoạt động cần consent | UX và network tests |
| API/gateway | Identity, tenant/purpose policy, trường dữ liệu tối thiểu | Auth tests, access logs có bảo vệ |
| Data model | Owner, classification, source of record, retention | Schema review, inventory |
| Event | Allowlist payload, topic ACL, consumer approval, TTL/DLQ | Schema contract, replay test |
| ETL/analytics | Lineage, purpose-specific datasets, column/RLS | Pipeline tests, access review |
| Cloud/IAM | Least privilege, region/transfer map, secret management | IaC diff và review |
| AI/ML | Giới hạn input, output, mục đích, vendor và quyền | Data card/model assessment |
| Vendor | Data processing terms, recipient scope, rights cooperation | Hợp đồng, result evidence |
| Lifecycle | Deletion/rectification, backup restore, retention | End-to-end rights tests |
| Observability | Không log payload nhạy cảm, TTL, phân quyền | Log sampling/scan kiểm soát |
| Operations | Incident response, drift monitoring, owner | Dashboards và runbooks |

**Defense in depth** giúp khi một lớp lỗi không tự động làm toàn bộ luồng vượt phạm vi. Tuy nhiên, không nên thêm nhiều lớp thu log dữ liệu chỉ để chứng minh đã quản trị.

## 22. Hồ sơ quyết định kiến trúc và hồ sơ đánh giá rủi ro

Một thay đổi cần có **Architecture Decision Record (ADR)** liên kết với hồ sơ rủi ro privacy. ADR trả lời *vì sao chọn kiến trúc*, còn đánh giá privacy trả lời *tác động tới cá nhân và điều kiện xử lý*.

### 22.1. Mẫu YAML giả lập cho hồ sơ thay đổi

```yaml
changeId: ARCH-PRIV-008
title: "Di chuyển sự kiện học tập sang event bus và warehouse"
version: 2
architectureBefore: "learning-service -> operational-db"
architectureAfter: "learning-service -> broker -> etl -> warehouse"
processingPurposes:
  - learning_progress
dataClasses:
  - scoped_student_reference
  - course_progress
  - completion_score
subjectGroups:
  - learners
newRecipients:
  - analytics_processor_under_review
newStorage:
  - event_topic
  - dead_letter_queue
  - analytics_warehouse
riskTriggers:
  - new_data_copy
  - new_processor
  - replay_and_retention
  - expanded_linkability
assessment:
  applicableLawReview: pending
  lawfulBasisReview: pending
  noticeReview: pending
  rightsImpactReview: pending
  transferReview: pending
  riskScenarios:
    - riskId: RISK-EVENT-01
      impact: purpose_drift
      initialRating: high
      mitigationRef: CONTROL-CONSUMER-SCOPE
      residualRating: to_be_verified
release:
  privacyOwnerApproval: pending
  dataOwnerApproval: pending
  securityReview: pending
  evidenceRefs: []
```

**Không được coi `approved` trong YAML là kết luận hợp lệ nếu không có quy trình phê duyệt thật.** Đây là mẫu học tập. Một hồ sơ pháp lý bắt buộc phải theo biểu mẫu và thủ tục tương ứng của luật áp dụng, không được thay bằng ADR này.

### 22.2. Liên kết evidence

Nên truy vết:

```text
Architecture Change
  -> Data Flow Delta
  -> Affected Purposes / Data Classes / Recipients
  -> Legal + Privacy Screening
  -> Risk Scenarios
  -> Controls / Owners
  -> Tests + Evidence
  -> Residual Risk + Decision
  -> Release Gate
  -> Runtime Monitoring / Reassessment
```

Mỗi mũi tên là một câu hỏi kiểm chứng. Một thay đổi có thể bị **chặn phát hành** vì thiếu bằng chứng, không chỉ vì phát hiện lỗ hổng đã khai thác.

## 23. Tích hợp đánh giá vào SDLC và CI/CD

### 23.1. Điểm kiểm soát trước merge

Khi PR thay đổi schema, event, IAM, SDK, cấu hình region hoặc retention, có thể tự động yêu cầu khai báo:

- Có thêm **data class** mới không?
- Có thêm **purpose** mới hoặc consumer mới không?
- Có đưa dữ liệu qua ranh giới tổ chức/địa lý không?
- Có thay đổi quyền dịch vụ hoặc tenant isolation không?
- Có phát sinh bản sao/TTL/backup mới không?
- Có ảnh hưởng truy cập, sửa, xóa, hạn chế, phản đối hay đồng ý không?
- Có cập nhật data map, notice, hợp đồng vendor và đánh giá tác động khi cần không?

Tự động hóa có thể **phát hiện dấu hiệu**; quyết định pháp lý/rủi ro cần owner phù hợp.

### 23.2. Các gate theo vòng đời

```mermaid
flowchart TD
    A["Design/ADR + change manifest"] --> B["Data-flow diff và trigger screening"]
    B --> C{"Có delta liên quan privacy?"}
    C -->|"Không có, đã chứng minh"| D["Lưu evidence và review theo mức cần"]
    C -->|"Có hoặc chưa rõ"| E["Privacy risk assessment + legal review"]
    E --> F["Controls, owners và residual risk"]
    F --> G["Schema/IaC/API/DSAR tests"]
    G --> H{"Điều kiện phát hành đã đạt?"}
    H -->|"Chưa"| I["Sửa thiết kế, giảm dữ liệu hoặc dừng scope"]
    I --> E
    H -->|"Có"| J["Phê duyệt / canary / release"]
    J --> K["Runtime monitoring + drift + incident response"]
    K --> L{"Có thay đổi rủi ro/mục đích?"}
    L -->|"Có"| E
    L -->|"Không"| D
```

### 23.3. Canary không phải lý do bỏ qua nghĩa vụ trước xử lý

Có thể dùng canary để kiểm chứng hành vi runtime với dữ liệu thử nghiệm hoặc phạm vi được phép. Nhưng **không dùng dữ liệu cá nhân thật để thử một hoạt động chưa có căn cứ hoặc kiểm soát bắt buộc**. Canary phục vụ xác minh kỹ thuật **sau** khi các điều kiện áp dụng cho hoạt động đó đã được đáp ứng.

## 24. Ví dụ TypeScript: phát hiện delta cần review

Đoạn mã sau chỉ là **screening hỗ trợ**, không tự chấm tuân thủ pháp luật.

```ts
type ArchitectureManifest = {
  purposes: readonly string[];
  dataClasses: readonly string[];
  recipients: readonly string[];
  regions: readonly string[];
  processingSystems: readonly string[];
  ttlDaysByStore: Readonly<Record<string, number | null>>;
  crossTenantAnalytics: boolean;
};

type ReviewTrigger =
  | "new_purpose"
  | "new_data_class"
  | "new_recipient"
  | "new_region"
  | "new_processing_system"
  | "retention_change"
  | "cross_tenant_change";

function added(
  before: readonly string[],
  after: readonly string[],
): string[] {
  const old = new Set(before);
  return after.filter((item) => !old.has(item));
}

function screenArchitectureChange(
  before: ArchitectureManifest,
  after: ArchitectureManifest,
): ReviewTrigger[] {
  const triggers: ReviewTrigger[] = [];
  if (added(before.purposes, after.purposes).length) {
    triggers.push("new_purpose");
  }
  if (added(before.dataClasses, after.dataClasses).length) {
    triggers.push("new_data_class");
  }
  if (added(before.recipients, after.recipients).length) {
    triggers.push("new_recipient");
  }
  if (added(before.regions, after.regions).length) {
    triggers.push("new_region");
  }
  if (added(before.processingSystems, after.processingSystems).length) {
    triggers.push("new_processing_system");
  }

  const allStores = new Set([
    ...Object.keys(before.ttlDaysByStore),
    ...Object.keys(after.ttlDaysByStore),
  ]);
  if ([...allStores].some((store) =>
    before.ttlDaysByStore[store] !== after.ttlDaysByStore[store]
  )) {
    triggers.push("retention_change");
  }
  if (before.crossTenantAnalytics !== after.crossTenantAnalytics) {
    triggers.push("cross_tenant_change");
  }
  return [...new Set(triggers)];
}
```

**Giới hạn:**

- Số `ttlDays` không phản ánh đủ chính sách xóa, bản sao và điều kiện lưu trữ.
- Manifest có thể không đầy đủ hoặc không đúng runtime; cần đối chiếu IaC, code, network flows.
- Hàm chỉ thấy thay đổi tập hợp, không phát hiện **giảm quyền nhưng làm sai chức năng**, thay recipient giữ tên cũ nhưng đổi vai trò, hoặc ý nghĩa purpose thay đổi dù ID không đổi.
- Thêm region không tự chứng minh có chuyển dữ liệu xuyên biên giới; đó là **trigger cần xác minh**.
- Tính khả thi của DSAR và ảnh hưởng tới người dùng không thể suy ra từ manifest đơn giản.
- Không tự gọi `screenArchitectureChange` từ input client để cho phép phát hành; cần manifest có nguồn và quyền phê duyệt tin cậy.

### 24.1. Kiểm thử Vitest minh họa

```ts
import { describe, expect, it } from "vitest";

const before: ArchitectureManifest = {
  purposes: ["learning_progress"],
  dataClasses: ["scoped_student_id", "course_id"],
  recipients: ["internal_learning_service"],
  regions: ["region-a"],
  processingSystems: ["learning_db"],
  ttlDaysByStore: { learning_db: 365 },
  crossTenantAnalytics: false,
};

describe("architecture privacy screening", () => {
  it("flags an added recipient and processing system", () => {
    const after: ArchitectureManifest = {
      ...before,
      recipients: [...before.recipients, "new_analytics_vendor"],
      processingSystems: [...before.processingSystems, "warehouse"],
    };
    expect(screenArchitectureChange(before, after))
      .toEqual(expect.arrayContaining([
        "new_recipient",
        "new_processing_system",
      ]));
  });

  it("flags retention change even without new data fields", () => {
    const after: ArchitectureManifest = {
      ...before,
      ttlDaysByStore: { learning_db: 730 },
    };
    expect(screenArchitectureChange(before, after))
      .toContain("retention_change");
  });

  it("does not manufacture a legal conclusion", () => {
    expect(screenArchitectureChange(before, before)).toEqual([]);
    // Không có trigger trong manifest không chứng minh
    // đã kiểm tra mọi hoạt động thực tế.
  });
});
```

Test chỉ chứng minh hàm phát hiện một vài dấu hiệu. Cần thêm **integration tests**, diff event schema, IAM, cấu hình vendor, data map, chính sách quyền và runtime payload.

## 25. Kiểm thử quyền riêng tư sau khi thay kiến trúc

Một đội có thể có 100% unit test pass và không thấy CVE, nhưng vẫn sai dữ liệu/mục đích vì **kiểm thử không quan sát đúng luồng**.

### 25.1. Ma trận test tình huống

| ID | Thay đổi hoặc sự cố | Kết quả cần chứng minh |
| --- | --- | --- |
| ARCH-01 | Tách Learning API thành microservice | Không mở rộng trường hoặc bên nhận ngoài phạm vi |
| ARCH-02 | Service mới dùng account đọc toàn database | Có least privilege và giới hạn dữ liệu cần thiết |
| ARCH-03 | Consumer Marketing được thêm vào topic điểm học | Policy chặn purpose không được phê duyệt |
| ARCH-04 | Event schema bổ sung số điện thoại | Schema/data-review gate phát hiện |
| ARCH-05 | Topic có TTL mới dài hơn | Trigger retention review và cập nhật hồ sơ khi cần |
| ARCH-06 | DLQ lưu payload bài làm | Redaction, retention, quyền truy cập và xử lý lỗi |
| ARCH-07 | Replay event cũ sau rút đồng ý | Không tái tạo xử lý ngoài scope hiệu lực |
| ARCH-08 | Event đến sai thứ tự | Quyết định quyền/consent mới không bị ghi đè |
| ARCH-09 | Một consumer xử lý event hai lần | Idempotency, không tạo bản sao vô hạn |
| ARCH-10 | Analytics nối điểm với email cho quảng cáo | Chỉ thực hiện nếu mục đích/điều kiện được đánh giá |
| ARCH-11 | Warehouse dùng `SELECT *` | Contract test chặn trường mới ngoài allowlist |
| ARCH-12 | Bảng phân tích chỉ có pseudonym | Đánh giá khả năng liên kết, không tự coi ẩn danh |
| ARCH-13 | Tenant A truy vấn dữ liệu B qua BI | Bị chặn và audit thích hợp |
| ARCH-14 | Cache key thiếu tenant | Test phát hiện dữ liệu chéo tổ chức |
| ARCH-15 | Object URL thiếu scope/thời hạn | Không cho truy cập trái quyền |
| ARCH-16 | Thêm cloud region hoặc log sink | Có bản đồ vị trí xử lý và đánh giá luật/chia sẻ |
| ARCH-17 | Backup được tạo ở vùng mới | Snapshot/retention/restore nằm trong inventory |
| ARCH-18 | Vendor AI nhận nội dung ticket nhạy cảm | Chặn dữ liệu thừa, đánh giá mục đích và bên nhận |
| ARCH-19 | Embedding lưu metadata liên kết học viên | Xem là dữ liệu có thể liên kết, bảo vệ phù hợp |
| ARCH-20 | Model tạo nhãn ảnh hưởng học bổng | Review hậu quả, nguồn, minh bạch và quyền tương ứng |
| ARCH-21 | SDK quảng cáo tự gửi event trước lựa chọn cần thiết | Không truyền dữ liệu ngoài điều kiện |
| ARCH-22 | Người dùng tắt tiếp thị sau khi job xếp hàng | Worker kiểm tra trạng thái hiệu lực ở điểm dùng |
| ARCH-23 | Xóa ở DB nhưng còn trong feature store | Đối soát chưa hoàn tất, khắc phục |
| ARCH-24 | Restore snapshot trước yêu cầu xóa | Áp dụng lại xử lý quyền mới trước phục vụ |
| ARCH-25 | Email ở CRM được sửa nhưng event cũ ghi ngược | Version/correction event chặn stale update |
| ARCH-26 | Trace mới ghi Authorization token | Có redaction trước khi gửi, giám sát và phản ứng |
| ARCH-27 | Search index giữ hồ sơ đã hạn chế | Kiểm soát sử dụng và cập nhật ở điểm truy vấn |
| ARCH-28 | Xuất báo cáo cho đối tác mới | Vai trò, mục đích, loại dữ liệu và phạm vi được duyệt |
| ARCH-29 | Bên nhận xác nhận “đã tiếp nhận” yêu cầu xóa | Không tự coi là đã thực thi/đối soát |
| ARCH-30 | Một service mới chưa có owner/data map | Gate yêu cầu hoàn thiện inventory |
| ARCH-31 | Copy UI nói không chia sẻ nhưng có flow mới | Review minh bạch và sửa trước khi xử lý |
| ARCH-32 | Client gửi `purposeId` giả để vượt policy | Backend xác minh và không dùng mục đích tự khai |
| ARCH-33 | Học viên là trẻ em và dữ liệu vào feature mới | Đánh giá bảo vệ bổ sung và quyền đại diện |
| ARCH-34 | Thay đổi kiến trúc được gắn “infra-only” | Diff dữ liệu/ACL/event phát hiện tác động thật |
| ARCH-35 | CI pass nhưng production vendor ghi dữ liệu ngoài chính sách | Runtime monitoring cảnh báo và dừng flow phù hợp |
| ARCH-36 | Một nguồn phân tích không có connector DSAR | Đánh giá rủi ro thực thi quyền trước go-live |
| ARCH-37 | Canary có dữ liệu thật trước khi hoàn tất review | Chặn xử lý chưa đáp ứng điều kiện |
| ARCH-38 | Event log chứa thông tin người thứ ba trong bài nhóm | Giới hạn, che dữ liệu và tránh tiết lộ |
| ARCH-39 | Bỏ vendor cũ nhưng snapshot/export còn | Offboarding và retention/rights được kiểm chứng |
| ARCH-40 | Thêm báo cáo aggregate nhóm rất nhỏ | Đánh giá khả năng tái nhận diện và ngưỡng phù hợp |

**Với mỗi test** phải có điều kiện trước, dữ liệu giả lập, bản kiến trúc/policy, hành động, expected behavior và bằng chứng từ **đích thực thi thật**. Một test chỉ nhìn HTTP 200 không chứng minh consumer, vendor, logs hoặc backup đã tuân thủ.

## 26. Case study: monolith → event-driven analytics → AI gợi ý

### 26.1. Bối cảnh

Nền tảng A có khoảng nhiều khóa học và đang muốn cung cấp dashboard tiến độ. Hệ thống cũ:

- Learning DB giữ bài làm, điểm, danh sách khóa;
- Một báo cáo nội bộ tổng hợp số học viên hoàn thành;
- Bộ phận hỗ trợ chỉ xem thông tin được phân quyền;
- Quyền sửa/xóa được thực hiện tại một workflow đơn giản.

Thiết kế mới đề xuất:

1. Phát `LearningEvent` sau mỗi hoạt động.
2. Gửi toàn bộ event qua broker.
3. Nạp vào warehouse để BI.
4. Tạo feature học tập theo cá nhân.
5. Gửi feature và một phần nội dung ticket tới vendor AI để gợi ý.
6. Dùng cùng feature cho CRM quảng cáo.
7. Giữ mọi event “để dễ đào tạo mô hình sau này”.

### 26.2. Phân tích theo nhóm rủi ro

| Rủi ro | Điều kiện gây ra | Ảnh hưởng tới chủ thể |
| --- | --- | --- |
| Mở rộng mục đích | Gợi ý học + CRM quảng cáo cùng nguồn | Lập hồ sơ ngoài kỳ vọng |
| Thu thừa | Toàn bộ nội dung ticket trong event | Lộ ngữ cảnh nhạy cảm, xử lý quá mức |
| Linkability | Student ID ổn định ở mọi pipeline | Ghép học tập, hành vi và liên hệ |
| Overretention | Giữ event vô thời hạn | Dữ liệu tiếp tục tồn tại sau hết mục đích |
| Bên nhận mới | Vendor AI | Chia sẻ không được giải thích/đánh giá |
| Quyền chủ thể | Feature store không hỗ trợ tìm/xóa theo subject | Khó thực hiện yêu cầu xóa/sửa/hạn chế |
| Observability | Trace log cả prompt/ticket | Bản sao nhạy cảm khác ngoài data map |
| Replay/restore | Event cũ nạp lại dữ liệu | Dữ liệu đã xử lý quyền bị tái sinh |
| Bảo vệ trẻ em | Có học viên nhỏ tuổi | Hậu quả nghiêm trọng và yêu cầu bảo vệ bổ sung |

### 26.3. Thiết kế lại theo Privacy by Design

**Phương án đề xuất:**

1. Xác định **mục đích riêng** cho dashboard tiến độ, gợi ý học, quảng cáo; đánh giá căn cứ/điều kiện xử lý và sự cần thiết trước.
2. Dùng event schema **tối thiểu** cho tiến độ: mã chủ thể theo scope, course ID, loại hoạt động và thời gian cần thiết; không đưa toàn ticket vào.
3. Xây **một luồng aggregate** cho báo cáo lớp và **luồng có định danh** chỉ khi mục đích cần, có quyền phù hợp.
4. Tạo data lineage từ nguồn, broker, warehouse, feature store, AI tới mọi bên nhận.
5. Giới hạn vendor AI theo loại dữ liệu, mục đích, retention, quyền và hợp đồng.
6. **Tách CRM quảng cáo** khỏi gợi ý học; không dùng cùng feature tự động khi chưa có điều kiện và lựa chọn tương ứng.
7. Định nghĩa TTL, xử lý DLQ và retention cho broker/warehouse/feature, backup và file export.
8. Có workflow DSAR xuyên hệ thống; áp dụng version, restriction/consent gates ở consumer, backfill và restore.
9. Thử với dữ liệu giả lập, đánh giá tác động và kiểm chứng payload runtime trước khi bật cho dữ liệu thật.
10. Rà soát thông báo quyền riêng tư và UI theo đúng những luồng đã được duyệt.

### 26.4. Quyết định phát hành

**Không nên phát hành phạm vi đầy đủ** nếu vẫn còn:

- Một consumer chưa rõ mục đích hoặc quyền;
- Vendor chưa có trách nhiệm/dữ liệu/region được đánh giá;
- Sự kiện chứa dữ liệu thừa và retention vô thời hạn;
- Không thể thực hiện quyền trên feature store;
- Không thể chứng minh SDK/queue/pipeline tuân theo thay đổi lựa chọn;
- Chưa có kết luận/approval rủi ro cần thiết.

Có thể **giảm phạm vi** bằng cách chỉ triển khai dashboard tổng hợp không liên kết cá nhân, chưa chuyển dữ liệu cho AI/CRM và chưa tạo feature rủi ro cao, **nếu phương án thu hẹp đã đáp ứng điều kiện áp dụng**. Đây là phương pháp giảm rủi ro bằng kiến trúc, không phải chỉ thêm một policy document.

## 27. Giám sát sau phát hành: rủi ro đổi theo thời gian

Một thiết kế được duyệt hôm nay có thể lệch sau một tháng do consumer mới, SDK update, vendor config hoặc nhu cầu sản phẩm.

### 27.1. Theo dõi drift

- **Schema drift:** trường PII mới xuất hiện trong event/ETL/API.
- **Recipient drift:** endpoint/bucket/region mới nhận dữ liệu.
- **Purpose drift:** consumer mới hoặc join giữa các purpose.
- **Permission drift:** quyền IAM tăng hoặc RLS bị vô hiệu.
- **Retention drift:** TTL đổi, DLQ tăng, snapshot bị giữ thêm.
- **Identity drift:** xuất hiện ID toàn cục cho phép nối cross-context.
- **Rights drift:** tỷ lệ DSAR lỗi tại hệ thống mới; dữ liệu bị hồi sinh.
- **Documentation drift:** data map, notice, hồ sơ tác động không khớp runtime.

### 27.2. Chỉ số vận hành

| Chỉ số | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Tỷ lệ thay đổi có privacy screening | Độ bao phủ review | Screening không chứng minh tuân thủ |
| Số flow chưa có owner/purpose | Lỗ hổng governance | Cần rà soát cả những flow chưa biết |
| Số trường nhạy cảm ngoài schema allowlist | Phát hiện thu thừa | Cần kiểm tra false positive/negative |
| Số consumer mới chưa review | Nguy cơ purpose drift | Phải kiểm tra quyền vận hành thật |
| Số bản sao/quy tắc retention chưa xác minh | Nguy cơ giữ quá hạn | Inventory có thể lỗi thời |
| Số request quyền chưa đối soát | Khả năng đáp ứng quyền | Không chỉ tính ticket đã đóng |
| Số lỗi tenant isolation | Tách dữ liệu không đủ | Không chờ tới khi có dữ liệu thật bị lộ |
| Số lần replay/restore làm hồi sinh dữ liệu | Chất lượng lifecycle | Cần test định kỳ |
| Tỷ lệ rủi ro còn lại có owner và hạn xử lý | Tính trách nhiệm | Không đồng nghĩa rủi ro đã giảm |
| Tỷ lệ payload runtime khớp registry | Tính nhất quán dữ liệu/mục đích | Phải kiểm tra mẫu và các môi trường phù hợp |

**Đừng đo quá mức hành vi của từng học viên để giám sát privacy.** Ưu tiên metadata kỹ thuật, kiểm thử tổng hợp và sự kiện quản trị có giới hạn.

## 28. Khi kiểm soát thất bại: quy trình phản ứng

Ví dụ giám sát phát hiện một consumer mới đã nhận điểm học và email cho mục đích không được đánh giá:

1. **Giới hạn luồng:** vô hiệu consumer/ACL hoặc dừng truyền dữ liệu ngoài scope khi an toàn và phù hợp.
2. **Bảo toàn bằng chứng tối thiểu:** lưu mốc, schema, endpoint, số bản ghi và phạm vi ảnh hưởng có kiểm soát.
3. **Xác định sự thật:** những chủ thể, dữ liệu, bên nhận, mục đích và thời gian nào bị ảnh hưởng?
4. **Đánh giá privacy + security + pháp lý:** có phải sự cố bảo vệ dữ liệu, nghĩa vụ thông báo hay vi phạm điều kiện xử lý không?
5. **Khắc phục dữ liệu:** ngừng xử lý, xóa/hạn chế/điều phối bên nhận và xử lý bản sao theo quy định.
6. **Xem quyền chủ thể:** có người yêu cầu rút, phản đối, xóa hoặc sửa bị ảnh hưởng không?
7. **Sửa gốc kiến trúc:** policy và consumer approval, schema gating, data map, IAM, retention.
8. **Kiểm thử hồi quy:** tái tạo tình huống với dữ liệu giả lập, kiểm chứng không còn luồng sai.
9. **Cập nhật đánh giá tác động/hồ sơ nếu áp dụng:** ghi điều kiện, hậu quả và kiểm soát mới.
10. **Phản hồi/đối soát:** theo dõi biện pháp khắc phục thật, không coi “đã gửi lệnh” là xong.

**Không giả định mọi phát hiện đều bắt buộc cùng một hình thức hoặc hạn thông báo.** Nghĩa vụ phụ thuộc pháp luật, loại vi phạm, mức rủi ro và trường hợp cụ thể; cần người có trách nhiệm rà soát.

## 29. Phản mẫu khi đánh giá thay đổi kiến trúc

| Phản mẫu | Vì sao nguy hiểm | Hướng đúng hơn |
| --- | --- | --- |
| “Chỉ thay hạ tầng, không ảnh hưởng privacy” | Thay quyền, vị trí, người nhận và bản sao | Data-flow diff trước–sau |
| “Có TLS và mã hóa nên được phép dùng dữ liệu” | Security không thay thế purpose/lawful review | Đánh giá căn cứ, mục đích, tính cần thiết |
| “Tăng retention để dễ debug không cần review” | Giữ dữ liệu vượt mục đích | Quy tắc lưu, owner, hạn và bằng chứng |
| “DLQ không phải database” | DLQ vẫn giữ payload cá nhân | Inventory, ACL, TTL và redaction |
| “Pseudonym ID = ẩn danh” | Có thể nối lại cá nhân | Đánh giá linkability và mapping |
| “Tất cả consumer nội bộ đều được đọc” | Mục đích và quyền khác nhau | Policy theo consumer/purpose |
| “Cloud region DB là vị trí tất cả dữ liệu” | Log, vendor và backup ở nơi khác | Transfer/residency map |
| “Thêm AI chỉ cần badge AI” | Input/output/bên nhận có thể đổi | Phân tích dataflow, notice và quyền |
| “Đã có PIA năm trước nên đủ” | Rủi ro thay đổi, hồ sơ lỗi thời | Reassessment trigger/đối soát |
| “Score thấp nên bỏ qua luật” | Điều kiện xử lý không quy đổi thành điểm | Compliance review tách biệt |
| “CI xanh nghĩa là privacy đạt” | Test không quan sát mục đích/vận hành | UX + API + event + vendor + DSAR tests |
| “Xóa DB là đủ” | Feature, event và backup còn | Deletion graph/restore control |
| “Vendor xác nhận đã nhận yêu cầu là đã xóa” | Chưa biết thực thi | Evidence và reconciliation |
| “Tất cả tác động là tiền phạt doanh nghiệp” | Bỏ qua quyền và tổn hại chủ thể | Impact model lấy cá nhân làm trung tâm |
| “Không có log thì không có dữ liệu” | Có thể mất bằng chứng hoặc thiếu inventory | Giám sát thích hợp, giới hạn kết luận |

## 30. Checklist trước khi chấp nhận thay đổi kiến trúc

- [ ] Mô tả rõ **before, after và delta** của hoạt động xử lý dữ liệu cá nhân.
- [ ] Đã xác định chủ thể, nhóm dễ bị tổn thương, dữ liệu và mức độ nhạy cảm.
- [ ] Purpose registry, lawful assessment và thông báo phản ánh hoạt động sau thay đổi.
- [ ] Có trigger để xem yêu cầu hồ sơ đánh giá tác động/cập nhật theo pháp luật áp dụng.
- [ ] Data flow map và data lineage có mọi đích mới, consumer, processor, vendor và vị trí.
- [ ] Đã đánh giá việc thêm mục đích, khả năng nối dữ liệu hoặc suy luận cá nhân.
- [ ] Không thu/đẩy trường dữ liệu ngoài nhu cầu; có schema allowlist.
- [ ] Service account, tenant isolation, API và IAM được kiểm tra ở backend.
- [ ] Event/topic/DLQ/replay có scope, quyền, retention và kiểm soát lỗi.
- [ ] ETL/warehouse/BI/feature store không tự mở rộng mục đích hoặc người đọc.
- [ ] Log/traces/crash reports không chứa payload nhạy cảm ngoài phạm vi.
- [ ] Region, chuyển dữ liệu và quyền bên thứ ba được rà soát khi có liên quan.
- [ ] AI/SDK có kiểm soát input/output, bên nhận và vòng đời dữ liệu.
- [ ] Có cách thực hiện truy cập, sửa, hạn chế, phản đối, rút và xóa trên các đích mới.
- [ ] Backup/restore và backfill không phục hồi trạng thái đã bị xử lý quyền.
- [ ] Risk register có kịch bản cụ thể, ảnh hưởng tới cá nhân, owner, kiểm soát và bằng chứng.
- [ ] Rủi ro còn lại được xem xét/phê duyệt đúng thẩm quyền, không chỉ gán score.
- [ ] Có test cross-tenant, purpose drift, payload, consent, vendor và DSAR.
- [ ] Đã đối chiếu copy UI, privacy notice, hợp đồng và runtime.
- [ ] Có kế hoạch canary hợp lệ, rollback, giám sát drift và phản ứng sự cố.
- [ ] Các điểm mù được ghi nhận trung thực, không chấp nhận phát hành khi thiếu điều kiện bắt buộc.
- [ ] ADR, PIA/DPIA/hồ sơ tương ứng và kiểm soát liên quan đã được cập nhật theo kết quả review.

## 31. Câu hỏi tự kiểm tra và bài tập

### 31.1. Câu hỏi

1. Vì sao tách monolith thành microservices có thể làm rủi ro privacy tăng dù giao diện không đổi?
2. Kể ba kịch bản xử lý dữ liệu **có quyền kỹ thuật** nhưng vẫn có privacy risk.
3. Phân biệt **thay đổi kiến trúc** với **thay đổi mục đích xử lý**; vì sao có thể liên quan nhau?
4. Khi chuyển sang event streaming, những bản sao nào thường bị bỏ sót trong data map?
5. Một topic chứa điểm học được Marketing Service đọc. Câu hỏi về privacy nào cần trả lời trước?
6. Vì sao mã giả danh ổn định không mặc nhiên làm dữ liệu trở thành ẩn danh?
7. Chuyển DB sang region mới có chứng minh toàn bộ dữ liệu chỉ ở region đó không? Vì sao?
8. Khi nào phải rà soát khả năng thực hiện quyền truy cập, sửa, hạn chế và xóa sau thay đổi?
9. Tại sao một bản backup có thể làm dữ liệu “hồi sinh” và xử lý tình huống ấy thế nào?
10. GDPR Điều 35 khác gì với khung hồ sơ đánh giá tác động của Việt Nam ở mức nguyên tắc?
11. Trên thang L × S, vì sao không nên dùng score thấp để tự bỏ qua nghĩa vụ pháp lý?
12. Chỉ số consent hoặc tỷ lệ test pass có đủ chứng minh một hệ thống minh bạch và có mục đích hợp lệ không?
13. Một SDK bắt đầu thu dữ liệu khi trang vừa tải, trước lựa chọn người dùng; nên kiểm thử điểm nào?
14. Đâu là dữ liệu cá nhân có thể được sinh ra từ mô hình AI ngoài input người dùng?
15. Vai trò của data lineage và purpose registry trong đánh giá thay đổi là gì?
16. Nếu một vendor chưa xác nhận xóa dữ liệu, có được coi workflow hoàn tất không?
17. Làm sao phát hiện drift giữa tài liệu đánh giá và dữ liệu thực đang truyền?
18. Nêu một thay đổi kiến trúc có thể **giảm** rủi ro và cách kiểm chứng mức giảm.

### 31.2. Bài tập thực hành

Giả sử một nền tảng học có kiến trúc hiện tại:

- `identity_db` — tài khoản và liên hệ;
- `learning_db` — bài nộp, điểm, tiến độ;
- `support_service` — ticket;
- `notification_service` — gửi lịch học;
- `backup_archive` — snapshot theo lịch.

Dự án mới đề xuất:

- Phát event tiến độ lên `event_broker`;
- Nạp sang `analytics_warehouse` và `feature_store`;
- Gửi một số feature cho `recommendation_ai_vendor`;
- Kết nối CRM để tiếp thị khóa học mới;
- Chuyển backup sang cloud region khác;
- Tăng retention log từ 14 lên 180 ngày.

Hãy thực hiện:

1. Vẽ **hai sơ đồ luồng trước/sau**, đánh dấu hệ thống, vai trò, ranh giới tenant, bên nhận và nơi lưu.
2. Lập bảng **delta** cho loại dữ liệu, mục đích, bản sao, bên nhận, region, retention và khả năng thực hiện quyền.
3. Viết ít nhất **sáu risk scenarios** có điều kiện khởi phát, hậu quả **đối với học viên**, khả năng xảy ra, mức độ nghiêm trọng và biện pháp giảm thiểu.
4. Tách rõ **gợi ý khóa học**, **báo cáo tiến độ** và **quảng cáo CRM**, đánh giá khả năng mở rộng mục đích.
5. Đề xuất event schema tối thiểu, consumer policy, retention cho DLQ và cơ chế replay tôn trọng quyền.
6. Thiết kế **deletion/rectification graph** cho DB, warehouse, feature, AI và vendor.
7. Tạo mẫu **change risk register** cùng trạng thái phê duyệt và các bằng chứng cần có.
8. Viết ít nhất **mười ca kiểm thử**, gồm cross-tenant, schema field mới, vendor, cloud region, log payload, replay, restore và DSAR.
9. Nêu phần nào cần đánh giá dưới luật Việt Nam và khi nào cần xem xét DPIA theo GDPR nếu áp dụng, **không coi hai thủ tục là một**.
10. Đề xuất cách giảm phạm vi phát hành khi không thể xử lý ngay mọi rủi ro.

**Tiêu chí đánh giá:** Lời giải tốt cho thấy **dữ liệu và mục đích biến đổi ra sao, rủi ro cụ thể với con người là gì, kiểm soát đặt ở điểm nào, ai chịu trách nhiệm và bằng chứng nào cho phép chấp nhận phát hành**.

## 32. Ghi nhớ và nguồn tham khảo

- **Kiến trúc là quyết định về luồng dữ liệu cá nhân.** Thay vùng lưu, consumer, quyền hoặc cách ghép dữ liệu đều có thể đổi privacy risk.
- **Không có breach vẫn có privacy harm.** Mục đích thứ cấp, thu thừa và quyết định thiếu công bằng đều cần đánh giá.
- **Đánh giá before/after, không chỉ nhìn tính năng.** Chú ý bản sao, bên nhận, retention, khu vực, quyền và dữ liệu dẫn xuất.
- **Rủi ro phải mô tả hậu quả đối với chủ thể**, không chỉ tiền phạt hoặc thời gian downtime.
- **Privacy by Design** ưu tiên dữ liệu tối thiểu, purpose binding, tenant isolation, kiểm soát event, quyền và vòng đời.
- **Rủi ro gốc khác rủi ro còn lại**; biện pháp chỉ có giá trị khi có bằng chứng hoạt động.
- **Đánh giá tác động là hoạt động sống.** Cần trigger rà soát khi rủi ro hoặc hoạt động xử lý thay đổi.
- **Quy trình pháp lý khác nhau giữa Việt Nam và GDPR.** Phải đánh giá trường hợp và thời hạn cụ thể theo quy định thực sự áp dụng.

**Nguồn chính thức và khung tham chiếu:**

1. [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160), đặc biệt Điều 21–22 về đánh giá và cập nhật hồ sơ đánh giá tác động (Cổng văn bản Chính phủ).
2. [Nghị định số 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160), đặc biệt Điều 19–20 về hồ sơ và cập nhật hồ sơ đánh giá tác động (Cổng văn bản Chính phủ).
3. [GDPR — Quy định (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), đặc biệt Điều 5, 25, 35–36 (EUR-Lex).
4. [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — khung tự nguyện giúp tổ chức nhận diện và quản trị privacy risk.
5. [EDPB — Data Protection Impact Assessment](https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/data-protection-impact-assessments-dpia-and-determining_en) — tài liệu hướng dẫn về đánh giá tác động và tiêu chí rủi ro cao khi áp dụng GDPR.

Bài học hướng dẫn **đánh giá và thiết kế hệ thống**, không đưa ra phán quyết pháp lý tự động. Từng thay đổi phải được xét theo pháp luật, quy mô, loại dữ liệu, bên nhận, hợp đồng và điều kiện thực tế.

Khi review một sơ đồ kiến trúc mới, hãy hỏi: **“Sau thay đổi, người nào có thể bị ảnh hưởng bởi dữ liệu đi xa hơn, được giữ lâu hơn, được ghép nhiều hơn hoặc khó kiểm soát hơn — và chúng ta có bằng chứng gì rằng điều đó đã được ngăn ngừa hoặc giảm thiểu?”**
