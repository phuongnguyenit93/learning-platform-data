# Tách dữ liệu vận hành và phân tích

Một nền tảng học tập có bảng `students` lưu tài khoản, email, thông tin ghi danh và kết quả học. Ban đầu, bộ phận học vụ dùng bảng này để cấp quyền vào khóa, chấm điểm và cấp chứng chỉ. Sau đó, nhóm phân tích được cấp quyền đọc toàn bộ database để xây dashboard “hiệu quả học tập”; một dashboard khác nối dữ liệu điểm với danh sách CRM để gợi ý bán khóa mới. Báo cáo chạy nhanh, nhưng người tạo biểu đồ đã xem dữ liệu cá nhân vượt nhu cầu, dữ liệu lịch sử được lưu lâu hơn hoạt động gốc và yêu cầu xóa ở hệ thống học tập không đến được kho phân tích.

Vấn đề không chỉ nằm ở một câu SQL thiếu `WHERE`. **Dữ liệu cần để vận hành cho một cá nhân không mặc nhiên là dữ liệu được phép dùng để phân tích mọi mục đích.** Khi cùng kho và cùng quyền phục vụ cả hai nhóm, ranh giới giữa cung cấp dịch vụ, đánh giá chất lượng, thống kê và tiếp thị rất dễ bị xóa nhòa.

Bài thuộc chương **Sử dụng dữ liệu nội bộ** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Trọng tâm **tách dữ liệu vận hành và phân tích** (*operational/analytical data separation*) là thiết kế các ranh giới kỹ thuật và tổ chức để dữ liệu được thu, truyền, truy cập, biến đổi, tổng hợp, lưu giữ và xóa theo **mục đích đã xác định, điều kiện xử lý, mức cần thiết và quyền của chủ thể**. Chủ đề kết nối trực tiếp với Privacy by Design, giới hạn mục đích, giảm thu thập, thông báo minh bạch, đồng ý và lựa chọn khi áp dụng, chia sẻ, quản lý nhà cung cấp, vòng đời dữ liệu và đánh giá tác động quyền riêng tư.

> **Nguyên tắc:** Tách dữ liệu vận hành và phân tích phải tách **khả năng dùng dữ liệu cho mục đích khác**, không đơn thuần tách nơi lưu. Một warehouse đặt trong tài khoản cloud khác nhưng nhận toàn bộ hồ sơ và cho mọi analyst nối dữ liệu tùy ý **chưa phải** phương án bảo vệ quyền riêng tư hiệu quả.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt dữ liệu vận hành, dữ liệu phân tích, báo cáo tổng hợp và dữ liệu dẫn xuất; giải thích vì sao cách phân chia **theo mục đích** quan trọng hơn nhãn OLTP/OLAP.
2. Đánh giá một luồng `source → event/ETL → warehouse → dashboard/AI` theo các câu hỏi: ai, dữ liệu nào, vì sao, bên nhận nào, trong bao lâu và người dùng có quyền gì.
3. Lựa chọn phương án phân tách vật lý, logic, theo cột/hàng, theo dataset, consumer, tenant và mục đích.
4. Thiết kế data contract có whitelist trường, purpose ID, source lineage, phân quyền và retention.
5. Áp dụng aggregation, pseudonymization hoặc anonymization đúng bản chất, không coi `hash(email)` là tự động ẩn danh.
6. Xây kiến trúc warehouse nhiều vùng: raw được kiểm soát, chuẩn hóa, dataset theo mục đích, bản tổng hợp và xuất dữ liệu có hạn.
7. Thiết kế quyền truy cập, row-/column-level policy, purpose-bound service accounts và kiểm soát export.
8. Đối soát sửa, xóa, hạn chế, phản đối và thay đổi/rút sự đồng ý giữa dữ liệu nguồn, cache, event, warehouse, feature store và nhà cung cấp.
9. Lập kiểm thử âm tính để phát hiện dùng sai mục đích, rò rỉ chéo tenant, tái định danh, replay hoặc dữ liệu quay lại từ backup.
10. Đánh giá ảnh hưởng tới chủ thể dữ liệu và chứng minh ranh giới thực sự có hiệu lực, thay vì chỉ dựa trên sơ đồ kiến trúc.

## 2. Định nghĩa: “vận hành” và “phân tích” không phải nhãn pháp lý

**Dữ liệu vận hành** (*operational data*) phục vụ hoạt động cụ thể của hệ thống: xác thực, ghi danh, lưu bài nộp, chấm điểm, ghi nhận giao dịch, gửi thông báo dịch vụ, hỗ trợ hoặc cấp chứng chỉ. Dữ liệu này thường nằm trong hệ thống OLTP, API và các dịch vụ có độ chính xác theo bản ghi.

**Dữ liệu phân tích** (*analytical data*) phục vụ đo lường, báo cáo, thống kê, thử nghiệm, tìm xu hướng, lập mô hình hoặc dự đoán. Nó có thể nằm ở warehouse, lakehouse, OLAP database, notebook, BI, feature store hay một bảng vật hóa trong cùng database.

**Dữ liệu dẫn xuất** gồm các kết quả sinh từ dữ liệu khác: tỷ lệ hoàn thành khóa, “nguy cơ bỏ học”, điểm tương tác, phân khúc khách hàng, embedding hoặc dự báo.

| Khía cạnh | Vận hành | Phân tích |
| --- | --- | --- |
| Câu hỏi | “Học viên A đã nộp bài 4 chưa?” | “Tỷ lệ hoàn thành bài 4 theo tuần là bao nhiêu?” |
| Dữ liệu cần | Bản ghi đúng người, đúng khóa, trạng thái | Trường được chọn, nhiều kỳ, đôi khi chỉ số tổng hợp |
| Độ tươi | Thường gần thời gian thực | Tùy nhu cầu: giờ, ngày, đợt |
| Khóa định danh | Có thể cần ID người dùng | Có thể giảm độ định danh hoặc tổng hợp |
| Quyền điển hình | Theo tác vụ, tài khoản và tenant | Theo dataset, purpose, vai trò, cột và mức chi tiết |
| Hạn lưu | Theo nghiệp vụ, nghĩa vụ và quyền | Theo mục đích phân tích, có thể khác nguồn |
| Rủi ro đặc thù | Sai người, sai quyền, sai kết quả | Ghép nhiều nguồn, tái nhận diện, tái sử dụng mục đích |

**Không được suy ra** rằng dữ liệu vào OLAP thì hết là dữ liệu cá nhân, hoặc “dùng nội bộ” thì có thể xử lý tùy ý. Các dữ liệu mang ID giả danh hoặc dự báo gắn với người học vẫn có thể liên kết đến một cá nhân.

## 3. Ba ranh giới phải tách cùng lúc

Một thiết kế tốt xét **ba lớp khác nhau**.

1. **Ranh giới kỹ thuật:** nguồn, storage, database, schema, data pipeline, network và tài khoản dịch vụ.
2. **Ranh giới quyền hạn:** ai được đọc trường nào, tại tenant nào, để làm gì, có thể export/join/đưa vào model không.
3. **Ranh giới mục đích và pháp lý:** một hoạt động phân tích cụ thể có được thực hiện trên nhóm dữ liệu, chủ thể và thời gian đó theo quy định áp dụng không.

```mermaid
flowchart TD
    OP["Operational System: chính xác theo bản ghi"] --> G{"Purpose + Minimization Gate"}
    G -->|"Phục vụ báo cáo được duyệt"| T["Dataset thu gọn / giảm định danh"]
    G -->|"Không đủ điều kiện"| X["Không chuyển cho phân tích"]
    T --> D["Analytical Storage với owner và retention"]
    D --> A{"Role + Tenant + Purpose Policy"}
    A --> BI["Dashboard tổng hợp"]
    A --> R["Phân tích cấp người nếu thật sự cần và được phép"]
    A --> M["Model/AI nếu đánh giá riêng"]
    OP --> DS["Rights Orchestrator"]
    DS --> D
    DS --> BI
    DS --> M
```

Tách database nhưng giữ một tài khoản quản trị truy cập cả nguồn lẫn analytics là **tách vật lý nhưng chưa tách quyền**. Tách quyền nhưng vẫn copy dữ liệu vượt mục đích vào kho phân tích là **tách quyền nhưng chưa tách mục đích**. Nói “chỉ dùng số liệu tổng hợp” nhưng dashboard có drill-down tới email cá nhân là **tách hiển thị bề mặt chứ chưa tách khả năng sử dụng**.

## 4. Vì sao phải tách? Những tác động cụ thể tới cá nhân

| Rủi ro | Tình huống | Tác động đối với học viên |
| --- | --- | --- |
| Dùng sai mục đích | Điểm thi phục vụ chứng chỉ được ghép với quảng cáo | Bị phân loại và tiếp thị ngoài kỳ vọng |
| Thu thừa | Warehouse sao chép cả nội dung ticket/hồ sơ cá nhân | Mất quyền kiểm soát dữ liệu không cần thiết |
| Tiếp xúc quá rộng | Analyst có quyền tải danh sách kèm email và điểm | Tăng rủi ro tiết lộ, lạm dụng |
| Liên kết chéo | Dữ liệu từ hai trường nối bằng global ID | Lộ ngữ cảnh học tập giữa tổ chức |
| Lưu giữ quá hạn | Raw event và export BI giữ vô thời hạn | Dữ liệu tiếp tục được dùng sau hết mục đích |
| Không chính xác | Profile sửa ở nguồn nhưng score dẫn xuất không đổi | Đánh giá sai năng lực hoặc hành vi |
| Khó thực hiện quyền | Xóa tại Learning DB nhưng warehouse còn | Yêu cầu quyền bị thực hiện không đầy đủ |
| Tái nhận diện | Dashboard thống kê nhóm chỉ có 1–2 người | Suy ra điểm của từng học viên |
| Ảnh hưởng quyết định | Mô hình dùng lịch sử học để sàng lọc học bổng | Rủi ro bất công, thiếu giải thích và sửa sai |
| Không minh bạch | Thông báo chỉ nói “vận hành khóa học” | Chủ thể không biết có phân tích cá nhân hóa |

**Privacy harm không đòi hỏi một vụ tấn công.** Một analyst có quyền truy cập đúng kỹ thuật nhưng sử dụng dữ liệu ngoài hoạt động được phê duyệt cũng có thể gây tác động đáng kể.

## 5. Căn cứ nguyên tắc theo pháp luật và chuẩn thực hành

### 5.1. Khung Việt Nam cần đối chiếu

**Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15** được ban hành ngày 26/06/2025, có hiệu lực từ **01/01/2026**. Khi một tổ chức thu, sử dụng hoặc tổng hợp dữ liệu cá nhân để phân tích, những nguyên tắc cần được rà soát gồm:

- **Điều 9:** nếu hoạt động dựa trên sự đồng ý, sự đồng ý phải phù hợp yêu cầu về tự nguyện, nội dung, tính rõ ràng và **theo từng mục đích**; không lấy im lặng làm đồng ý.
- **Điều 11:** về thu thập, phân tích và tổng hợp dữ liệu; khoản 1 quy định việc thu cần sự đồng ý trước, **trừ trường hợp pháp luật có quy định khác**, và khoản 3 liên quan hoạt động phân tích/tổng hợp từ nguồn được phép xử lý.
- **Điều 19:** các trường hợp xử lý không cần sự đồng ý theo điều kiện của luật; cần đánh giá chính xác, không tự suy rằng “cải tiến sản phẩm” đương nhiên thuộc ngoại lệ.
- Các điều về quyền của chủ thể, lưu giữ, chia sẻ và đánh giá tác động cùng **Nghị định 356/2025/NĐ-CP** có thể liên quan tùy tổ chức, nhóm dữ liệu và hoạt động.

Luật không nói rằng “cứ đưa vào database riêng thì được phép dùng cho mọi phân tích”. Phải xem **nguồn dữ liệu có được xử lý hợp lệ, mục đích nào, ai được dùng, cần minh bạch và điều kiện cụ thể nào**.

### 5.2. GDPR của Liên minh châu Âu

Khi **GDPR** thực sự áp dụng:

- **Điều 5(1)(a)–(f)**: hợp pháp, công bằng, minh bạch; giới hạn mục đích; tối thiểu hóa; chính xác; lưu giữ giới hạn; toàn vẹn và bảo mật.
- **Điều 6**: căn cứ xử lý phù hợp và các điều kiện cho hoạt động mới; cần đánh giá tương thích mục đích tiếp theo khi có liên quan, không suy từ việc cùng tổ chức.
- **Điều 9**: điều kiện riêng khi xử lý các nhóm dữ liệu đặc biệt theo GDPR.
- **Điều 25**: bảo vệ dữ liệu theo thiết kế và theo mặc định; nêu các biện pháp như pseudonymization và hạn chế lượng, phạm vi xử lý, lưu giữ, khả năng truy cập.
- **Điều 28/30**: nghĩa vụ liên quan bên xử lý và hồ sơ hoạt động xử lý theo trường hợp.
- **Điều 35**: DPIA trước khi xử lý khi loại hoạt động có khả năng tạo rủi ro cao.
- **Điều 89(1)**: biện pháp bảo vệ với xử lý nghiên cứu, thống kê và những mục đích thuộc phạm vi điều này. **Không phải ngoại lệ tổng quát để dùng mọi dữ liệu “cho nghiên cứu”.**

**GDPR và pháp luật Việt Nam có cơ chế, thuật ngữ và phạm vi áp dụng khác nhau.** Mẫu kỹ thuật của bài nhằm triển khai kiểm soát; không tự xác lập lawful basis hay thay thế hồ sơ pháp lý.

### 5.3. Khung tham chiếu

NIST Privacy Framework hỗ trợ quản trị rủi ro privacy theo hoạt động xử lý. Một biện pháp như tách quyền, hạn chế truy vấn hoặc giảm dữ liệu có thể hỗ trợ thực hiện nguyên tắc; **không nên coi việc áp dụng framework là chứng nhận tuân thủ luật**.

## 6. Bước 1: kiểm kê luồng vận hành trước khi mở phân tích

Trước khi tạo data lake, cần có **data inventory và data-flow map** mô tả:

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `sourceSystemId` | Hệ thống vận hành nguồn | `learning_service` |
| `sourceOfTruth` | Nơi có quyền sửa dữ liệu gốc | `grades_db` |
| `dataClass` | Nhóm dữ liệu | Điểm, tiến độ, tài khoản, ticket |
| `sourcePurposeId` | Mục đích hiện tại | `course_delivery` |
| `analysisPurposeId` | Mục đích phân tích đề xuất | `learning_quality_metrics` |
| `subjectGroups` | Nhóm người liên quan | Học viên, trẻ em khi có |
| `identifiers` | Khóa liên kết | `studentId`, `tenantId` |
| `authorizedRecipients` | Consumer/vai trò đã duyệt | BI service, nhóm học vụ |
| `dataPath` | Đường truyền và bản sao | DB → outbox → ETL → warehouse |
| `retentionRuleRef` | Quy tắc vòng đời | Theo mục đích và điều kiện |
| `rightsMechanism` | Tìm, sửa, hạn chế, xóa | Subject mapping + reconciliation |
| `policyOwner` | Người phê duyệt/duy trì | Data owner + privacy review |
| `lastVerifiedAt` | Lần đối soát kiến trúc | Timestamp có nguồn |

Bản đồ nên gồm **cache, index, log, dead-letter queue, data export, notebook, model feature và backup**, không chỉ những bảng SQL được vẽ trong sơ đồ kiến trúc chính.

### 6.1. Phải ghi cả *purpose delta*

Ví dụ dữ liệu điểm được thu để vận hành và cấp chứng chỉ. Nếu Data Team đề xuất phân tích xem khóa nào có tỷ lệ trượt cao, cần đánh giá phân tích chất lượng ở mức cần thiết. Nếu Marketing đề xuất dùng điểm từng người để quyết định quảng cáo khóa “dành cho người học yếu”, đó là **một mục đích và tác động khác**, không tự được phép chỉ vì cùng dùng trường `score`.

## 7. Bước 2: phân loại mục đích phân tích

Không nên gộp mọi việc vào mã `analytics`.

| Purpose ID minh họa | Câu hỏi nghiệp vụ | Dữ liệu tối thiểu có thể cân nhắc | Dạng đầu ra |
| --- | --- | --- | --- |
| `course_quality_aggregate` | Bài nào nhiều người chưa hoàn thành? | Course ID, lesson ID, trạng thái, kỳ | Thống kê có ngưỡng bảo vệ |
| `service_reliability_metrics` | Tỷ lệ lỗi khi nộp bài? | Mã lỗi, thời gian, loại phiên | Metric tổng hợp |
| `student_progress_support` | Ai cần được hỗ trợ học tập? | ID theo lớp, tiến độ phù hợp | Danh sách người cần hỗ trợ có phân quyền |
| `fraud_security_monitoring` | Có hành vi bất thường? | Log và tín hiệu cần thiết | Cảnh báo theo quy trình an ninh |
| `product_experiment_metrics` | Một thay đổi giao diện có cải thiện hiệu quả? | Event mục tiêu, nhóm thử và thời điểm | Metric giảm định danh |
| `personalized_recommendation` | Nên gợi ý khóa gì cho một người? | Tập feature được đánh giá | Gợi ý liên kết cá nhân |
| `marketing_segmentation` | Nhóm nào được nhắm quảng cáo? | Điều kiện/phạm vi tiếp thị riêng nếu hợp lệ | Phân khúc, có rủi ro hồ sơ hóa |
| `research_statistical_study` | Có xu hướng nào phục vụ nghiên cứu? | Dataset và biện pháp bảo vệ theo nghiên cứu | Thống kê hoặc nghiên cứu theo điều kiện |

Việc đặt tên mục đích **không tạo căn cứ xử lý**. Trước khi cấp dữ liệu cần xác định điều kiện pháp lý, tính tương thích khi áp dụng, tính cần thiết, thông báo và quyền. Nếu không có đủ điều kiện cho mục đích tiếp thị, **không cấp nguồn chỉ vì analyst dùng tên dataset “quality_metrics”**.

## 8. Bước 3: chọn mức dữ liệu thấp nhất còn đáp ứng nhu cầu

Có thể xem thứ tự ưu tiên từ ít liên kết cá nhân đến nhiều hơn:

1. **Chỉ số tổng hợp không gắn người** với ngưỡng nhóm và bảo vệ truy vấn phù hợp.
2. **Dataset đã giảm định danh** nhưng còn liên kết trong giới hạn, dùng cho mục đích cụ thể.
3. **Pseudonymous row-level data** cần cho phân tích theo chuỗi, vẫn phải quản lý như dữ liệu cá nhân khi có thể liên kết.
4. **Row-level có ID cá nhân/nhạy cảm**, chỉ khi nhu cầu đã được chứng minh và đủ điều kiện.
5. **Full operational replica**, thường là lựa chọn rủi ro cao, đòi chứng minh sự cần thiết đặc biệt; không phải mặc định.

### 8.1. Ví dụ thay dữ liệu bằng metric

Yêu cầu nghiệp vụ: “Tỷ lệ hoàn thành khóa C trong tháng 11 là bao nhiêu?”

**Cách rủi ro cao:** xuất tất cả `student_id, full_name, email, score, submission_text, completion_timestamp` cho nhà phân tích, rồi họ tự đếm.

**Cách giảm:** tính số người đủ điều kiện và số hoàn thành trong lớp/trình tính đã phân quyền; chỉ công bố kết quả nhóm đáp ứng ngưỡng bảo vệ thích hợp. Nếu còn nguy cơ suy ra cá nhân vì nhóm rất nhỏ hoặc truy vấn chồng nhau, phải áp dụng kiểm soát bổ sung.

**Khác biệt quan trọng:** một dataset “chỉ có course ID và count” vẫn có thể bị suy đoán khi lớp chỉ có một học viên hoặc người xem biết chính xác ai thuộc nhóm. Không được lấy việc bỏ email làm bằng chứng chắc chắn đã ẩn danh.

## 9. Các mức phân tách kiến trúc

| Mô hình | Khả năng bảo vệ | Rủi ro/giới hạn |
| --- | --- | --- |
| Cùng DB, các view theo role | Dễ bắt đầu, có kiểm soát mức logic | Owner/DB admin vẫn có thể đọc nhiều; dễ join |
| Schema vận hành và schema analytics riêng | Tách quyền đọc/ghi, version và retention | Vẫn chung hạ tầng; cross-schema permissions cần kiểm soát |
| Warehouse tài khoản/schema riêng | Dễ áp least privilege, data contract | Nếu copy full raw và quyền rộng, privacy không cải thiện |
| Datamart theo purpose | Cấp đúng trường cho từng use case | Nhiều datamart làm phát sinh nhiều bản sao/retention |
| Aggregate-only service | Hạn chế dữ liệu gắn cá nhân cho báo cáo | Không đáp ứng mọi bài toán row-level; cần chống suy ra người |
| Tách compute + secure enclave/sandbox | Cách ly workload nhạy cảm | Tốn chi phí, vẫn cần lawful purpose và evidence |
| Federated query/analysis in place | Tránh nhân bản dữ liệu khi phù hợp | Query runtime có thể vẫn đọc thừa, cần policy mạnh |
| Privacy-preserving computation khác | Có thể giảm dữ liệu lộ tùy phương pháp | Không tự chứng minh ẩn danh, có giới hạn utility/rủi ro |

Không có mẫu nào tốt cho mọi tổ chức. Câu hỏi đúng là **mức phân tách đủ để ngăn rủi ro cụ thể với nguồn lực, tính năng, pháp luật và khả năng vận hành của mình**.

### 9.1. Phân tách lưu trữ khác phân tách mục đích

Một công ty có thể có hai warehouse độc lập, nhưng analyst giữ token đọc cả hai và có thể kết hợp dữ liệu qua laptop. Để bảo vệ thật sự, cần kiểm soát:

- Quyền theo mục đích, dataset, cột, hàng và tenant;
- Truy cập export và notebook;
- Khả năng join với mapping định danh;
- Service account và credential;
- Lưu tạm, file chia sẻ và báo cáo;
- Mục đích downstream khi kết quả được chuyển sang sản phẩm/CRM;
- Audit và kiểm thử các đường bypass.

## 10. Kiến trúc khuyến nghị: operational → governed analytics

```mermaid
flowchart LR
    U["Học viên"] --> OP["Operational APIs: Auth/Enrollment/Grades"]
    OP --> OLTP[("Operational DB")]
    OP --> OUT["Transactional Outbox có scope"]
    OUT --> BUS["Event Bus topic hạn chế"]
    OLTP --> EX["Approved Extractor / CDC Filter"]
    BUS --> G{"Purpose + Schema + Identity Gate"}
    EX --> G
    G -->|"Không đạt"| STOP["Dừng/quarantine hợp lệ"]
    G -->|"Đạt"| Z1[("Restricted Landing Zone")]
    Z1 --> Z2["Quality + Minimization"]
    Z2 --> Z3[("Purpose-specific Datamarts")]
    Z3 --> AGG["Aggregate reporting"]
    Z3 --> ROW["Authorized person-level analytics"]
    Z3 -. "Đánh giá riêng" .-> AI["Feature/AI"]
    OP --> RIGHTS["Rights Orchestrator"]
    RIGHTS --> Z1
    RIGHTS --> Z3
    RIGHTS --> AI
```

**Giải thích:** hệ thống vận hành chịu trách nhiệm nguồn có thẩm quyền; data extraction chỉ chọn trường cần và đúng tenant; landing zone có hạn lưu/owner; các datamart tách mục đích; output bị kiểm soát. Rights orchestrator phải biết mọi nơi đã dùng dữ liệu để cập nhật khi có yêu cầu phù hợp.

### 10.1. Không bắt đầu bằng `SELECT *`

Một kiến trúc `CDC → raw_lake → mọi consumer` thường được chọn vì “sau này dùng đến”. Nếu chưa xác định mục đích và giới hạn, nó tạo một kho kết hợp dữ liệu cực rộng. Nên ưu tiên **data contract cho từng nhóm trường và mục đích**, không phụ thuộc tên bảng hoặc auto-discovery không có gate.

## 11. Data lake/lakehouse nên có các vùng với quyền khác nhau

| Vùng | Mục đích | Dữ liệu có thể có | Kiểm soát |
| --- | --- | --- | --- |
| `restricted_landing` | Kiểm tra dữ liệu được phép nhận | Chỉ payload có scope cần thiết | ACL hẹp, TTL, không cho analyst tự do đọc |
| `validated_core` | Chuẩn hóa dữ liệu đúng nguồn và chất lượng | ID theo scope, field whitelist | Lineage, quality, version và retention |
| `purpose_marts` | Dataset cho từng mục đích được duyệt | Chỉ trường/kỳ/tenant phù hợp | ABAC/RLS/column masking, account riêng |
| `aggregate_publication` | Metric ít liên kết đến cá nhân | Group metrics với guardrail | Small-group suppression, query review |
| `restricted_personal_analytics` | Phân tích theo cá nhân được phép | Pseudonymous hoặc identifiable khi cần | Quyền tạm, purpose, hạn export |
| `sandbox_experiments` | Thử nghiệm/đánh giá mô hình | Dữ liệu tổng hợp/giả lập ưu tiên | No production export mặc định, TTL |
| `published_reports` | Báo cáo đến người được phép | Chỉ output đã kiểm tra | Nhóm người nhận, thời hạn và version |

Đừng cho rằng “raw zone” có thể nhận mọi dữ liệu rồi mới được phép đánh giá. **Bản thân việc copy vào raw cũng là một hoạt động xử lý**, cần điều kiện, dữ liệu và retention phù hợp từ trước.

## 12. Lọc dữ liệu ngay ở điểm xuất: *select before replicate*

Bài toán: làm dashboard số người hoàn thành theo khóa.

**Phản mẫu:**

```sql
-- Không sử dụng như cách mặc định cho dữ liệu phân tích.
CREATE TABLE analytics_raw_students AS
SELECT * FROM operational.students;
```

Cách này xuất mọi trường hiện tại và tự động mang theo các trường mới sau mỗi migration nếu CDC tương tự được bật. Thay vào đó, thiết kế truy vấn/ETL được duyệt:

```sql
-- Ví dụ minh họa, dựa trên nguồn đã có quyền và purpose hợp lệ.
SELECT
    e.tenant_id,
    e.course_id,
    DATE_TRUNC('week', e.completed_at) AS completion_week,
    COUNT(*) AS completed_enrollments
FROM operational.enrollments AS e
WHERE e.status = 'completed'
  AND e.tenant_id = :authorized_tenant_id
  AND e.completed_at >= :approved_start
  AND e.completed_at < :approved_end
GROUP BY
    e.tenant_id,
    e.course_id,
    DATE_TRUNC('week', e.completed_at);
```

**Lưu ý:** ví dụ đếm enrollment, **không đếm số người duy nhất** nếu một người có thể ghi danh lại. Nếu metric phải là số người, cần thiết kế logic loại trùng phù hợp trong vùng có quyền rồi chỉ xuất kết quả. Các biến tenant và khoảng thời gian phải đến từ backend/plan đã phê duyệt; query không tự xác định căn cứ xử lý.

### 12.1. “Giảm trường” không đủ nếu xuất sai mục đích

Một dataset chỉ có `student_id, completion_status` vẫn có thể dùng cho nhắm quảng cáo theo điểm. Cần kiểm soát **consumer, mục đích downstream và quyền kết hợp**, không chỉ số lượng cột.

## 13. Pseudonymization: hữu ích nhưng không phải ẩn danh

Có thể thay `student_id` bằng mã scope-specific để giảm tiếp xúc ở datamart. Nhưng dữ liệu vẫn có thể liên kết với người nhờ bảng ánh xạ, khóa liên kết, dữ liệu bổ trợ hoặc cấu trúc hành vi.

| Kỹ thuật | Giảm rủi ro thế nào | Không nên suy ra |
| --- | --- | --- |
| Opaque random ID | Không chứa email trực tiếp | Không thể liên kết nếu mapping còn |
| HMAC với khóa bí mật và context | Khó đoán ID từ email nếu quản trị đúng | Hoàn toàn ẩn danh; cùng scope vẫn liên kết |
| Salted hash | Giảm đoán trực tiếp trong vài bối cảnh | Email đã mã hóa băm tự hết tính cá nhân |
| Bucket hóa tuổi/điểm | Giảm chi tiết | Không còn khả năng tái nhận diện |
| Tổng hợp có ngưỡng nhóm | Giảm suy ra người qua một kết quả | An toàn trước mọi chuỗi truy vấn |
| Differential privacy được thiết kế phù hợp | Có thể giới hạn tiết lộ thống kê theo mô hình | Không cần phân tích mục đích, epsilon, ngân sách riêng tư |
| Synthetic data | Tránh dùng trực tiếp hồ sơ thật khi được tạo/đánh giá đúng | Mọi tập tổng hợp chắc chắn không ghi nhớ dữ liệu thật |

### 13.1. Tách ánh xạ định danh khỏi datamart

```mermaid
flowchart LR
    ID[("Identity Service: student_id")] --> M["Scoped Token Service"]
    M --> X[("Crosswalk: quyền hẹp + audit")]
    M --> P["Analytics subject token per purpose/tenant"]
    P --> D[("Datamart: token + metrics")]
    D --> BI["Biểu đồ đã duyệt"]
    X --> R["Rights lookup / correction / erasure"]
    R --> D
```

Mục tiêu là **nhóm phân tích không có quyền đọc crosswalk mặc định**. Nhưng người xử lý DSAR có thẩm quyền vẫn cần cơ chế tìm các bản ghi liên quan để sửa/xóa khi áp dụng. “Xóa mapping để không ai tìm lại được” có thể phá cơ chế quyền mà không chắc làm dữ liệu ẩn danh thực chất.

### 13.2. Scope token theo mục đích

Nếu một token ổn định được dùng cho báo cáo học tập, tiếp thị, nhân sự và chống gian lận, tổ chức vô tình tạo **global correlator**. Khi có thể, chọn token theo **tenant và mục đích**, kiểm soát rekey/reidentification. Nếu cần nối hai nguồn, phải có review rõ thay vì dùng một mã toàn cầu để nối vô điều kiện.

## 14. Tổng hợp và nguy cơ tiết lộ từ nhóm nhỏ

Một báo cáo “trung bình điểm ở nhóm có một người” gần như tiết lộ điểm cá nhân. Ngay cả nhóm có vài người cũng có thể suy ra điểm nếu người xem biết những người khác.

Các kỹ thuật cần cân nhắc:

- Chỉ công bố nhóm đủ lớn theo rủi ro và bối cảnh;
- Gom khóa, kỳ hoặc địa bàn để tránh nhóm quá nhỏ;
- Chặn drill-down sang hàng dữ liệu cá nhân nếu không có quyền/điều kiện phù hợp;
- Hạn chế truy vấn lặp, lọc giao nhau hoặc **differencing attack**;
- Với thống kê nhạy cảm/khối lượng lớn, cân nhắc differential privacy có đánh giá utility và ngân sách;
- Kiểm tra dimension và linkability trước khi đưa bảng ra người nhận;
- Tránh các giá trị “không công bố” có thể suy luận bằng phép trừ từ tổng.

### 14.1. Ví dụ phép suy đoán qua hai báo cáo

Báo cáo A: “Lớp X có 20 học viên, điểm trung bình 8,0.” Báo cáo B: “Lớp X không tính học viên Y có 19 học viên, điểm trung bình 8,1.” Một người có thể suy ra gần đúng điểm Y từ hiệu hai tổng, dù dashboard không hiện email hoặc điểm từng người.

**Kích thước nhóm tối thiểu không phải phép chứng minh an toàn tuyệt đối.** Cần xem tập truy vấn, điều người xem biết và mức tác động nếu suy ra thông tin.

## 15. Kiểm soát quyền: role, attribute, purpose và tenant

RBAC (*role-based access control*) có thể trả lời “ai là analyst”; nhưng chưa đủ để quyết định “analyst này được xem dữ liệu này **cho mục đích nào và tenant nào**”.

Một policy có thể dựa trên:

- `principalRole`: chức danh và nhiệm vụ;
- `approvedPurposeId`: mục đích đã được đánh giá;
- `datasetClass`: mức nhạy cảm và loại dữ liệu;
- `tenantScope`: phân vùng tổ chức/lớp;
- `allowedColumns`, `allowedRows`: giới hạn trường/bản ghi;
- `approvalRef`: phê duyệt hoặc ticket công việc;
- `accessExpiry`: quyền tạm theo phiên;
- `outputPolicy`: có được export, publish hoặc join hay không;
- `legalConditionRef` và trạng thái quyền/consent khi liên quan.

**Purpose phải đến từ backend và cơ chế phân quyền tin cậy.** Không chấp nhận người gọi gắn `purposeId="research"` trong HTTP header rồi được đọc mọi dữ liệu.

### 15.1. Ranh giới quyền trên nền tảng học nhiều tenant

Giảng viên lớp A được xem điểm trong lớp A để đánh giá học tập **không có nghĩa** được mở dashboard của lớp B. Một analyst của trường X có thể xem tỷ lệ hoàn thành của trường X theo thỏa thuận; **không được dùng cùng account để join điểm toàn bộ các trường**.

Không đánh đồng một mã học viên duy nhất toàn cầu với quyền truy cập toàn cục.

## 16. Ví dụ PostgreSQL: RLS bảo vệ tenant nhưng không tạo lawful purpose

Giả định một datamart có các cột: `tenant_id, analytics_subject_id, course_id, completion_percent`. Kỹ sư có thể sử dụng PostgreSQL Row-Level Security như một lớp:

```sql
-- Ví dụ minh họa: yêu cầu DB role thường không được BYPASSRLS.
ALTER TABLE analytics.course_progress ENABLE ROW LEVEL SECURITY;
ALTER TABLE analytics.course_progress FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_analytics_read
ON analytics.course_progress
FOR SELECT
TO analytics_reader
USING (
    tenant_id = current_setting('app.authorized_tenant_id', true)
);

GRANT SELECT (
    tenant_id,
    course_id,
    completion_percent
) ON analytics.course_progress TO analytics_reader;
```

**Giới hạn quan trọng:**

- `app.authorized_tenant_id` chỉ an toàn khi giá trị được set bằng **ngữ cảnh xác thực đáng tin** và role ứng dụng không tự thay tenant tùy ý. Một custom GUC có thể được set trong session; production cần kiểm soát cách gán, role, session pooling và đường bypass.
- Owner, superuser hoặc role có `BYPASSRLS` có thể có quyền khác; cần cấu hình/quy trình kiểm soát thực tế.
- RLS trên một bảng không bảo vệ file export, search index, cache, BI extract hoặc vendor.
- Một chính sách theo tenant không kiểm tra purpose. Với dữ liệu chỉ được dùng cho một mục đích, còn cần dataset/role/service authorization và policy tại điểm truy cập.
- Một người có thể được phép thấy aggregate nhưng không được thấy phân tích cấp cá nhân; hai mức output cần tách thêm.

Ví dụ nhằm minh họa **một lớp bảo vệ**, không phải recipe production hoàn chỉnh.

## 17. Data contract giữa vận hành và phân tích

Thay vì “đội BI cần quyền đọc database”, hãy ký một **hợp đồng dữ liệu có owner và version**.

```yaml
contractId: learning-quality-aggregate-v3
producer: learning_service
consumer: approved_learning_quality_pipeline
sourcePurpose: course_delivery
targetPurpose: course_quality_aggregate
dataClasses:
  - scoped_course_reference
  - lesson_completion_event
allowedFields:
  - tenant_ref
  - course_ref
  - lesson_ref
  - completion_date_bucket
explicitlyExcludedFields:
  - learner_email
  - full_name
  - support_ticket_text
  - full_submission_content
identityModel: no_direct_identifier_in_export
tenantBoundary: mandatory
legalReviewRef: REVIEW-REQUIRED
noticeReviewRef: NOTICE-REQUIRED
retentionRuleRef: ANALYTICS-RETENTION-APPROVED
qualityChecks:
  - schema_allowlist
  - tenant_scope
  - event_de_duplication
  - small_group_output_review
rightsPropagation: required_when_data_remain_linkable
consumers:
  - learning_quality_dashboard
forbiddenConsumers:
  - marketing_crm
  - independent_advertising
reviewStatus: pending
changeTriggers:
  - new_field
  - new_purpose
  - new_recipient
  - new_tenant_scope
  - retention_change
  - identity_resolution_change
```

Đây là mẫu giáo dục. `reviewStatus` do server/process quản trị cung cấp, không phải flag client tự đặt để hợp thức hóa hoạt động. Quyền và dữ liệu thật phải được test ở producer, event, warehouse và output.

## 18. CDC, event bus và ETL: không phát tán dữ liệu thừa

**Change Data Capture (CDC)** hoặc event streaming hữu ích để cấp dữ liệu phân tích, nhưng pipeline “phản chiếu mọi thay đổi của bảng vận hành” dễ sao chép các trường không cần.

### 18.1. Event schema được giảm

**Phản mẫu:**

```json
{
  "eventType": "LessonCompleted",
  "studentId": "STUDENT-123",
  "studentEmail": "example@sample.test",
  "fullName": "Nguoi Hoc Demo",
  "supportCaseText": "noi dung rieng tu",
  "courseId": "C-12",
  "score": 85,
  "eventAt": "2026-11-20T10:00:00Z"
}
```

**Ví dụ gần mục đích hơn:**

```json
{
  "schemaVersion": 3,
  "eventType": "LessonCompleted",
  "tenantRef": "SCHOOL-A",
  "courseRef": "C-12",
  "lessonRef": "L-03",
  "eventDateBucket": "2026-11-20",
  "purposeRef": "course_quality_aggregate",
  "eventId": "EVENT-EXAMPLE-001"
}
```

Bản sau giúp phân tích xu hướng số sự kiện nhưng **không tự đếm số học viên duy nhất**, và có thể còn rủi ro suy luận trong lớp nhỏ. Nếu thực sự cần đếm người duy nhất, nên tạo phép đếm trong vùng có quyền hoặc dùng khóa giả danh theo scope đã đánh giá. Không tự thêm `studentId` vào mọi event “để tiện”.

### 18.2. Chọn sink ngay từ điểm xuất

```text
Operational source:
  - nghiệp vụ, quyền và tính chính xác theo bản ghi

Approved extractor:
  - schema allowlist, purpose, tenant, legal/notice review
  - giảm cột và độ định danh khi có thể

Event/ETL:
  - ACL theo consumer, TTL/DLQ, dedupe, version, replay policy

Purpose-specific datamart:
  - access controls, lineage, retention, rights propagation

Reports:
  - aggregate guardrails / restricted personal-level output
```

**Topic được mã hóa không thay thế purpose review.** Producer có thể phát sự kiện đúng, nhưng một consumer tiếp thị đọc lại toàn bộ lịch sử sẽ tạo mục đích mới ngoài phạm vi.

## 19. Xử lý dữ liệu cũ khi thêm mục đích phân tích mới

Một tình huống khó: doanh nghiệp có mười năm dữ liệu vận hành và muốn huấn luyện mô hình dự báo hoàn thành khóa. Việc dữ liệu vẫn còn trong DB không có nghĩa mọi bản ghi được phép dùng tiếp.

Cần đánh giá:

1. **Nguồn thu và thông báo ban đầu:** dữ liệu được thu trong bối cảnh nào?
2. **Mục đích mới:** có tương thích với mục đích cũ không trong luật áp dụng, hoặc cần điều kiện mới?
3. **Loại dữ liệu:** có chứa điểm nhạy cảm, dữ liệu trẻ em, ticket, sức khỏe hoặc người thứ ba không?
4. **Tính cần thiết:** có thể dùng số liệu tổng hợp, giả lập, ít năm hơn hoặc ít cột hơn?
5. **Tình trạng quyền:** có yêu cầu hạn chế, phản đối, xóa hoặc rút đồng ý liên quan không?
6. **Bên xử lý/địa lý:** có vendor, cloud hoặc chuyển dữ liệu mới?
7. **Retention:** dữ liệu gốc và feature có còn được phép giữ?
8. **Tác động tới con người:** mô hình dùng hỗ trợ hay quyết định ảnh hưởng quyền lợi?
9. **Minh bạch:** lời giải thích đang công bố có phản ánh hoạt động không?
10. **Bằng chứng:** quyết định, owner, đánh giá tác động và kiểm thử có ghi lại không?

Không dùng “data already exists” làm câu trả lời cho bất kỳ câu hỏi nào ở trên.

### 19.1. Nhắc về phân tích thống kê và nghiên cứu

Trong GDPR có quy định cụ thể về xử lý tiếp cho thống kê/nghiên cứu cùng biện pháp bảo vệ khi các điều kiện liên quan được đáp ứng; **đó không phải quyền miễn mọi nghĩa vụ**. Với Việt Nam phải xem Điều 11 và những quy định tương ứng, không sao chép ngoại lệ hoặc căn cứ của EU sang mọi hoạt động trong nước.

## 20. Đồng ý, phản đối và điều kiện xử lý khi tách mục đích

Một màn hình “Cho phép đo chất lượng khóa học” không nhất thiết cho phép cả ba hoạt động:

1. Đếm số lượt hoàn thành ở mức tổng hợp để cải thiện nội dung.
2. Dự đoán năng lực học tập của từng cá nhân.
3. Dùng kết quả học tập để phân khúc quảng cáo.

Ba hoạt động khác nhau về **mục đích, loại dữ liệu, độ định danh, hệ quả đối với cá nhân và có thể cả căn cứ/điều kiện pháp lý**. Bất kỳ hoạt động nào dựa trên consent phải đáp ứng yêu cầu đồng ý cụ thể theo luật áp dụng; hoạt động dùng căn cứ/ngoại lệ khác vẫn cần đánh giá và minh bạch thích hợp.

### 20.1. Trạng thái tại điểm xuất và điểm dùng

```mermaid
sequenceDiagram
    participant U as Học viên
    participant P as Preference/Policy Service
    participant O as Operational Service
    participant E as ETL / Event Consumer
    participant W as Analytical Datamart
    U->>P: Thay đổi lựa chọn thuộc mục đích A
    P-->>O: Policy version + hiệu lực
    P-->>E: Thay đổi trạng thái
    E->>P: Kiểm tra quyền hiện hành trước khi xử lý
    alt Đủ điều kiện cho purpose A
        E->>W: Ghi trường và dòng đúng scope
    else Không còn đủ điều kiện
        E-->>W: Ngừng pipeline/mục đích A và xử lý dữ liệu cũ theo quy định
    end
    W-->>P: Kết quả đối soát trạng thái theo scope
```

**Chỉ nhận sự kiện `ConsentChanged` không đủ** nếu pipeline không kiểm tra điều kiện có hiệu lực khi chạy, nhất là với queue chậm, retry và backfill. Nếu một hoạt động được phép xử lý theo căn cứ khác, rút consent cho mục đích A cũng **không phải lệnh xóa mọi dữ liệu** ở mục đích B; cần phân biệt phần nào chịu tác động.

### 20.2. Không trao quyết định pháp lý cho client

Một request có `purposeId="internal_analytics"` do frontend gửi không tự hợp lệ. Producer/ETL phải lấy **purpose được phê duyệt theo hoạt động, quyền thực tế của consumer và trạng thái chủ thể** từ nguồn tin cậy. Analytics Service không được đổi trường purpose trong payload để vượt giới hạn.

## 21. Quyền của chủ thể ở mô hình nhiều kho dữ liệu

Khi dữ liệu vận hành và phân tích được tách, quyền của chủ thể không thể dừng ở hệ thống nguồn.

| Quyền/yêu cầu | Hệ thống vận hành | Hệ thống phân tích | Khó khăn đặc thù |
| --- | --- | --- | --- |
| Truy cập/cung cấp | Tìm hồ sơ, bài nộp, điểm | Tìm datamart, feature, output còn liên kết | Pseudonym hoặc bảng dẫn xuất không có email |
| Chỉnh sửa | Sửa nguồn có thẩm quyền | Cập nhật bản sao, chỉ số cá nhân và tính lại khi cần | Báo cáo và feature dùng phiên bản cũ |
| Hạn chế xử lý | Đánh dấu scope hạn chế | Chặn consumer/query, hạn chế export và backfill | Warehouse chỉ biết event cũ |
| Phản đối | Phân loại mục đích và điều kiện | Ngừng hoặc đánh giá hoạt động theo quyền áp dụng | Nhầm chỉ số chất lượng với tiếp thị |
| Rút đồng ý | Ghi hiệu lực của lựa chọn theo mục đích | Ngừng hoạt động phụ thuộc consent phù hợp | Worker có snapshot consent cũ |
| Xóa/kết thúc | Xác định phần được xóa và ngoại lệ giữ | Xử lý row-level, feature, raw, export và processor | Replica, snapshot, backup, mô hình |
| Yêu cầu giải thích | Cung cấp thông tin xử lý liên quan | Nêu đúng các nhóm dữ liệu, mục đích và bên nhận | Data lineage thiếu hoặc sai |

**Không phải mọi yêu cầu đều dẫn tới xóa tất cả bản sao.** Cần phân tích điều kiện áp dụng, nghĩa vụ giữ, quyền của người khác và hoạt động có mục đích riêng. Nhưng cũng không được viện lý do “warehouse là nội bộ” để loại khỏi phạm vi rà soát.

### 21.1. Đường tìm dữ liệu theo ID

```text
Verified subject identity
  ├─ operational_student_id
  │   ├─ enrollment / grade / submission
  │   └─ source change version
  ├─ analytics crosswalk (restricted)
  │   ├─ tenant + purpose scoped token
  │   └─ warehouse rows / derived features
  ├─ report exports / BI cache
  ├─ third-party processor (nếu có)
  └─ backup / restore rights replay controls
```

Chỉ người được giao xử lý quyền mới nên được truy cập công cụ mapping đủ thẩm quyền. **Không cấp crosswalk cho mọi analyst** để thuận tiện join.

## 22. Source of truth, phiên bản và độ chính xác của dữ liệu

Dữ liệu nguồn có thể đổi sau khi warehouse đã trích xuất:

- Học viên sửa tên hiển thị.
- Giảng viên điều chỉnh điểm do chấm sai.
- Một bài nộp bị hủy theo kết luận kiểm tra.
- Khóa học chuyển trạng thái.
- Một yêu cầu hạn chế xử lý có hiệu lực.
- Một ID bị merge do trước đây tạo hai tài khoản.

Nếu analytics không có **version và lineage**, báo cáo có thể dựa trên giá trị đã sai mà người dùng không có cơ chế nhận biết.

### 22.1. Chiến lược đồng bộ phù hợp

| Kiểu dữ liệu | Phương án | Lưu ý |
| --- | --- | --- |
| Hồ sơ liên hệ | Upsert theo ID ổn định và source version | Tránh email làm khóa duy nhất |
| Trạng thái ghi danh | Sự kiện đổi trạng thái, thứ tự/version | Không để event cũ ghi ngược |
| Điểm được đính chính | Source correction event + tính lại chỉ số liên quan | Cần cơ chế audit giá trị lịch sử hợp lệ |
| Snapshot thống kê | Tính lại theo kỳ khi nguồn thay | Tránh double count và stale cache |
| Feature cá nhân | Recompute/retire feature với provenance | Model/consumer có thể vẫn dùng feature cũ |
| Kết quả công bố | Gắn reporting period và data version | Không tự sửa báo cáo đã phát hành nếu quy trình không cho phép |

### 22.2. Phân biệt lịch sử chính xác và dữ liệu lỗi thời

Một hệ thống có thể cần lưu **điểm tại thời điểm cấp chứng chỉ** và **điểm đã được đính chính sau đó** để giải trình. Không tự ghi đè mọi lịch sử hay giữ mọi lịch sử vô hạn; phải xác định mục đích, nguồn thẩm quyền, tính đúng theo thời gian và retention.

## 23. Retention không được “kế thừa vô hạn” từ nguồn

Một operational DB có thể giữ hồ sơ theo nghĩa vụ học vụ. Datamart phân tích **không mặc nhiên được giữ cùng thời hạn** nếu mục đích khác không cần thời gian đó.

| Bản sao | Câu hỏi vòng đời | Hướng kiểm soát |
| --- | --- | --- |
| Operational row | Còn cần để cung cấp dịch vụ/chứng từ? | Rule theo mục đích và nghĩa vụ |
| Event broker | Cần replay trong bao lâu? | Topic TTL, consumer ACL, DLQ riêng |
| Restricted landing | Cần kiểm tra dữ liệu bao lâu? | TTL ngắn đã phê duyệt, xóa file thừa |
| Validated datamart | Cần lịch sử đến mức nào? | Rolling window hoặc aggregation |
| Notebook/CSV export | Có thật sự cần tồn tại lâu? | Hạn tải/xuất, vùng quản lý, TTL |
| BI cache/index | Có thể phục hồi từ nguồn? | TTL, invalidation, quyền xem |
| Feature store | Feature cũ còn giá trị và hợp lệ? | Version, hạn lưu, rights hook |
| Model artifact | Có còn liên kết với dữ liệu cá nhân? | Đánh giá training/provenance và nghĩa vụ |
| Backup/snapshot | Restore có tái xuất hiện dữ liệu không? | Quy trình reapply rights, hạn sao lưu |
| Third-party processor | Khi kết thúc mục đích xử lý ra sao? | Hợp đồng, xác nhận và đối soát |

### 23.1. Xóa ở nguồn chưa là kết thúc

```mermaid
flowchart TD
    A["Quyết định quyền hoặc retention event"] --> B["Operational Source"]
    A --> C["Rights / Lifecycle Registry"]
    C --> D["Event + Retry Policy"]
    C --> E["Datamart + BI Cache"]
    C --> F["Feature Store / Model Pipeline"]
    C --> G["Processor / Vendor"]
    C --> H["Backup Restore Control"]
    B --> I["Reconciliation Evidence"]
    D --> I
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J{"Các đích cần xử lý đã xác minh?"}
    J -->|"Chưa"| K["Theo dõi partial/failure và khắc phục"]
    J -->|"Đạt"| L["Phản hồi trung thực theo scope"]
```

Không dùng nhãn `completed` cho toàn bộ workflow chỉ vì một lệnh xóa chạy thành công trong OLTP. Cần bằng chứng các đích đã được xử lý theo phạm vi và ngoại lệ áp dụng.

## 24. Replay, backfill và restore: ba nguồn làm dữ liệu “hồi sinh”

**Replay** là phát lại message; **backfill** là tái tính hoặc nạp lại dữ liệu lịch sử; **restore** là khôi phục snapshot. Cả ba đều có thể mang lại dữ liệu cá nhân mà trước đó đã được sửa, hạn chế hoặc xóa.

Ví dụ:

1. Học viên A rút đồng ý cho mục đích phân tích cá nhân hóa.
2. Consumer tức thời ngừng xử lý.
3. Một tháng sau team dữ liệu chạy backfill từ bản sao sự kiện cũ.
4. ETL không kiểm tra trạng thái có hiệu lực và tái tạo profile của A.
5. Datamart xuất profile sang CRM.

Nguyên nhân: **xử lý quyền chỉ gắn với một lần xóa bảng chứ không gắn với quy tắc mọi lần sử dụng tiếp theo**.

### 24.1. Phòng ngừa theo lớp

- Lưu quyết định quyền/consent có version và thời gian hiệu lực theo mục đích.
- Dùng *point-of-use authorization* trước khi ghi hay gửi dữ liệu mới.
- Từ chối job có policy version quá cũ hoặc re-evaluate đúng phạm vi.
- Truy vết bản ghi nào thuộc chủ thể và mục đích nào để giải quyết quyền.
- Thiết kế quyền/chính sách sau snapshot được phát lại trước khi restore vào production.
- Đối soát những đích không thể tìm/xóa theo bản ghi thay vì giấu giới hạn.
- Phân biệt dữ liệu được phép giữ vì nghĩa vụ khác với dữ liệu không được tiếp tục dùng cho một mục đích đã ngừng.

**Tombstone** là một kỹ thuật đánh dấu nhưng bản thân nó có thể chứa định danh cá nhân và cần retention/bảo mật. Dùng tombstone cũng không tự giải quyết việc processor bên ngoài còn bản sao.

## 25. Sandbox phân tích, notebook, export và chia sẻ kết quả

Nhiều rủi ro xảy ra **sau** khi datamart đã có policy: analyst tải CSV ra máy cá nhân, copy sang sheet chia sẻ, gửi ảnh chụp dashboard hoặc chạy notebook có log payload.

Kiểm soát cần xét:

- Cấp dữ liệu qua workspace được quản lý thay vì gửi file thô;
- Dùng dữ liệu giả lập/tổng hợp cho phát triển, debug và demo khi phù hợp;
- Giới hạn download, copy và public share theo loại dữ liệu/mục đích;
- Cấp quyền tạm theo ticket, role, tenant, owner và expiration;
- Review truy vấn có nguy cơ join/reidentification hoặc export số lượng lớn;
- Kiểm tra đường kết nối notebook → bên ngoài, model endpoint, Git repo và object bucket;
- Không gửi thông tin cá nhân vào log, trace, exception, chat hỗ trợ;
- Có quy trình xóa notebook/output chứa dữ liệu cá nhân theo vòng đời;
- Tách quyền khám phá metadata với quyền xem nội dung cá nhân;
- Giám sát có mục đích và dữ liệu tối thiểu, không theo dõi nhân viên quá mức.

### 25.1. Dataset nghiên cứu khác dataset production

Một phân tích thử nghiệm nên bắt đầu bằng **dữ liệu synthetic** nếu đủ để test logic. Nếu nghiên cứu thực sự cần bản ghi production, việc cấp quyền phải **tương xứng**, có purpose/legal assessment, giới hạn cột/người/kỳ, kiểm soát đầu ra, hạn lưu và review bên nhận. Không biến chữ “research” trong tên notebook thành giấy phép sử dụng vô hạn.

## 26. AI, ML và feature store: mục đích mới có thể ẩn trong output

Một mô hình đề xuất bài học có thể cần feature “đã hoàn thành kiến thức nền” thay vì toàn bộ điểm, email và nội dung hỗ trợ. Đưa dữ liệu vận hành vào feature store tạo **dữ liệu dẫn xuất** có thể liên kết đến một cá nhân.

| Thành phần | Rủi ro | Câu hỏi kiểm soát |
| --- | --- | --- |
| Training dataset | Dữ liệu lịch sử khác mục đích | Nguồn, luật, nhóm chủ thể, retention |
| Feature store | Tạo profile lâu dài | Feature nào thật sự cần, ai đọc, thời hạn |
| Inference output | Nhãn dự đoán sai | Giải thích, xác minh, sửa hoặc khiếu nại khi áp dụng |
| Embeddings/vector DB | Có thể tìm ngược tài liệu cá nhân | Metadata, quyền, xóa vector và index |
| Model logs | Prompt hoặc ID lọt vào công cụ quan sát | Redact trước khi ghi, hạn lưu |
| Vendor API | Payload đi ngoài tổ chức | Vai trò, mục đích, region, hợp đồng |
| Re-training/backfill | Dữ liệu bị hạn chế được dùng lại | Review hiệu lực quyền và pipeline |
| Decision automation | Tác động đến chứng chỉ/học bổng | Đánh giá rủi ro/quyền theo luật áp dụng |

**Tách dataset khỏi OLTP không giải quyết tự động rủi ro AI.** Phải xem output và hệ quả trên cá nhân, không chỉ input. Cũng không tự khẳng định có thể “untrain” một mô hình bằng cách xóa một row; cần đánh giá biện pháp và giới hạn kỹ thuật cụ thể.

## 27. Bên xử lý và BI/analytics SaaS

Nếu dùng công cụ BI hoặc analytics SaaS bên ngoài, một dashboard “nội bộ” có thể vẫn gửi dữ liệu tới processor hoặc bên nhận độc lập.

Cần ghi:

1. Vai trò và quyết định mục đích của từng bên.
2. Loại dữ liệu gửi đi và cách loại trường thừa.
3. Nơi lưu/xử lý, quyền hỗ trợ từ xa và subprocessor.
4. Hợp đồng/chỉ dẫn, mức bảo vệ, retention và offboarding.
5. Có dùng dữ liệu để phát triển dịch vụ hoặc huấn luyện mô hình không?
6. Có kênh trả lời DSAR, sửa/hạn chế/xóa và cung cấp evidence không?
7. Có chuyển dữ liệu tới một controller độc lập cho mục đích khác không?
8. Có cần đánh giá chuyển dữ liệu xuyên biên giới và thủ tục tương ứng không?

Không mặc định “dùng TLS, hợp đồng DPA và region trong nước” giải quyết mọi điều kiện. Cũng không mặc định **mọi vendor được gọi là processor**; phải đánh giá vai trò thực tế.

## 28. Giám sát và chứng minh ranh giới có hiệu lực

Các chỉ số giúp nhóm quản trị phát hiện drift:

| Chỉ số | Tác dụng | Giới hạn |
| --- | --- | --- |
| Tỷ lệ dataset có purpose/owner | Biết phạm vi governance | Inventory có thể còn thiếu |
| Số trường data contract không được duyệt | Phát hiện schema creep | Cần quan sát cả raw payload |
| Số truy vấn vi phạm tenant/column guard | Phát hiện sai quyền | Không đợi tới khi lộ thực tế |
| Số export chứa ID cá nhân | Kiểm soát output | Metadata phải được bảo vệ |
| Số consumer mới của topic | Phát hiện purpose drift | Consumer cùng tên có thể đổi mục đích |
| Tỷ lệ quyền DSAR đã đối soát | Đánh giá khả năng thực hiện quyền | Ticket đóng không đồng nghĩa đủ đích |
| Dung lượng/tuổi raw và DLQ | Giám sát retention | Dung lượng nhỏ vẫn có thể nhạy cảm |
| Số dataset nhóm quá nhỏ | Phát hiện disclosure risk | Kích thước nhóm chưa là thước đo đủ |
| Tỷ lệ runtime payload khớp contract | Phát hiện copy dữ liệu thừa | Cần test schema/field thực tế |
| Tỷ lệ backfill tôn trọng trạng thái quyền | Kiểm chứng chống data resurrection | Chỉ số cần diễn tập và chứng cứ |

**Không cần thu lịch sử học chi tiết của từng nhân viên phân tích để “đo privacy”.** Ưu tiên audit truy cập có mục đích, thống kê kỹ thuật và quyền xem log hẹp.

### 28.1. Evidence tối thiểu

Một lần review có thể lưu:

- Data map và purpose registry version;
- Schema/contract version, owner và approval;
- ACL/RLS/ABAC test results;
- Mẫu payload thử nghiệm không có dữ liệu thật;
- Số row/field, kiểm tra retention và status;
- Quy trình/quy tắc rights propagation;
- Phiên bản dashboard, metric definition, publish scope;
- Risk register, người phê duyệt và hạn rà soát.

**Không cần giữ toàn bộ hồ sơ học viên trong audit để chứng minh đã bảo vệ chúng**.

## 29. Mô hình YAML policy: mỗi datamart có một mục đích

```yaml
datasetId: course_quality_aggregate
owner: learning_analytics_data_owner
producer: approved_learning_metrics_extractor
purposeId: course_quality_aggregate
legalAssessmentRef: LEGAL-REVIEW-PENDING
dataClasses:
  - course_reference
  - weekly_completion_count
tenantScope: mandatory
identificationLevel: aggregated_with_disclosure_review
directIdentifiersAllowed: false
crosswalkAccess: not_required
allowedConsumers:
  - course_quality_dashboard
deniedConsumers:
  - marketing_campaign_worker
  - independent_advertising_sdk
rawAccess:
  roles:
    - platform_privacy_engineering_when_approved
  defaultDenied: true
outputRules:
  requireSmallGroupRiskCheck: true
  exportScope: approved_internal_aggregate_only
retention:
  ruleRef: ANALYTICS-QUALITY-RETENTION
  expiryAction: delete_or_reaggregate_as_approved
rights:
  upstreamSourceRef: learning_operational_db
  propagationRef: rights_reconciliation_workflow
  restoreReapplyRequired: true
reviewTriggers:
  - new_data_field
  - new_use_case
  - new_consumer
  - new_external_recipient
  - retention_change
  - identity_mapping_change
approvalStatus: pending
```

Trường `approvalStatus: pending` nhắc rằng **policy không phải căn cứ pháp lý tự thân**. Một hệ thống thực phải đọc policy từ nguồn quản trị đáng tin và từ chối khi chưa đủ điều kiện; không cho consumer tự đổi `purposeId` để được cấp quyền.

## 30. Ví dụ TypeScript: cổng cho phép analytics theo purpose và cột

Đoạn mã mang tính giáo dục minh họa **phần đánh giá kỹ thuật** trên một quyết định đã được phê duyệt từ backend. Không tự xác định lawful basis hoặc xử lý mọi ngoại lệ.

```ts
type AnalystPrincipal = {
  principalId: string;
  roles: readonly string[];
  authorizedTenants: readonly string[];
  approvedPurposeIds: readonly string[];
};

type DatasetPolicy = {
  datasetId: string;
  tenantId: string;
  purposeId: string;
  allowedRoles: readonly string[];
  allowedColumns: readonly string[];
  active: boolean;
  policyVersion: number;
};

type AnalyticsQueryRequest = {
  datasetId: string;
  tenantId: string;
  purposeId: string;
  columns: readonly string[];
};

type PolicyDecision =
  | { allow: true; version: number }
  | { allow: false; reason: string };

function authorizeAnalytics(
  principal: AnalystPrincipal,
  policy: DatasetPolicy,
  request: AnalyticsQueryRequest,
): PolicyDecision {
  if (!policy.active) return { allow: false, reason: "inactive_policy" };
  if (request.datasetId !== policy.datasetId) {
    return { allow: false, reason: "dataset_mismatch" };
  }
  if (
    request.tenantId !== policy.tenantId ||
    !principal.authorizedTenants.includes(request.tenantId)
  ) {
    return { allow: false, reason: "tenant_denied" };
  }
  if (
    request.purposeId !== policy.purposeId ||
    !principal.approvedPurposeIds.includes(request.purposeId)
  ) {
    return { allow: false, reason: "purpose_denied" };
  }
  if (!principal.roles.some((r) => policy.allowedRoles.includes(r))) {
    return { allow: false, reason: "role_denied" };
  }
  if (
    request.columns.length === 0 ||
    request.columns.some((c) => !policy.allowedColumns.includes(c))
  ) {
    return { allow: false, reason: "column_denied" };
  }
  return { allow: true, version: policy.policyVersion };
}
```

### 30.1. Ranh giới bảo mật của ví dụ

- `principal` phải đến từ authentication/authorization tin cậy; không dùng role/tenant/purpose do client tự khai.
- `policy` phải được lấy từ registry được phê duyệt, có version và quyền quản trị.
- `request.columns` chỉ là tên trường; query builder thực tế phải giới hạn danh sách dataset, phép join, filter, SQL injection và đường export.
- Query cho `aggregate` khác query cho `row-level`: còn cần policy **theo hàng, mức chi tiết, small-group guard và quyền truy xuất dữ liệu cá nhân**.
- Một policy allow có thể vẫn cần xét trạng thái DSAR, consent/điều kiện processing và retention cho bản ghi/kỳ.
- Cổng này không tự quản lý dữ liệu khi đã xuất thành file hoặc notebook.
- Không chuyển `authorizeAnalytics` thành endpoint chung cho phép chạy SQL do người dùng nhập.
- Code không chứng minh một mục đích hợp pháp; đó là công việc đánh giá độc lập.

## 31. Unit test và kiểm thử tích hợp mẫu

```ts
import { describe, expect, it } from "vitest";

const principal: AnalystPrincipal = {
  principalId: "analyst-demo",
  roles: ["learning_metrics_reader"],
  authorizedTenants: ["school-A"],
  approvedPurposeIds: ["course_quality_aggregate"],
};

const policy: DatasetPolicy = {
  datasetId: "course_quality_mart",
  tenantId: "school-A",
  purposeId: "course_quality_aggregate",
  allowedRoles: ["learning_metrics_reader"],
  allowedColumns: ["course_id", "completion_week", "completed_count"],
  active: true,
  policyVersion: 7,
};

const request: AnalyticsQueryRequest = {
  datasetId: "course_quality_mart",
  tenantId: "school-A",
  purposeId: "course_quality_aggregate",
  columns: ["course_id", "completed_count"],
};

describe("operational/analytics boundary", () => {
  it("allows a scoped aggregate query", () => {
    expect(authorizeAnalytics(principal, policy, request))
      .toEqual({ allow: true, version: 7 });
  });

  it("denies a request for direct identifiers", () => {
    expect(authorizeAnalytics(principal, policy, {
      ...request,
      columns: ["course_id", "student_email"],
    })).toEqual({ allow: false, reason: "column_denied" });
  });

  it("denies cross-tenant access", () => {
    expect(authorizeAnalytics(principal, policy, {
      ...request,
      tenantId: "school-B",
    })).toEqual({ allow: false, reason: "tenant_denied" });
  });

  it("does not reuse learning metrics permission for marketing", () => {
    expect(authorizeAnalytics(principal, policy, {
      ...request,
      purposeId: "marketing_segmentation",
    })).toEqual({ allow: false, reason: "purpose_denied" });
  });

  it("rejects a suspended policy", () => {
    expect(authorizeAnalytics(principal, {
      ...policy,
      active: false,
    }, request)).toEqual({
      allow: false,
      reason: "inactive_policy",
    });
  });
});
```

Đây là test **logic minh họa**, chưa chạy trong repository. Test tích hợp cần kiểm tra backend không cho tùy ý tạo `principal`, database không bypass RLS, consumer không thể đọc topic ngoài scope, dashboard không drill-down, file export không lọt data class mới, replay không hồi sinh bản ghi và trạng thái quyền được đối soát.

## 32. Ma trận kiểm thử phân tách vận hành – phân tích

| ID | Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| SPLIT-01 | Analyst đọc trực tiếp bảng vận hành `students` | Bị từ chối nếu không có nhiệm vụ/phê duyệt phù hợp |
| SPLIT-02 | Data mart chỉ cần course count nhưng extractor dùng `SELECT *` | Contract review chặn |
| SPLIT-03 | Mới thêm cột ngày sinh vào operational schema | Không tự xuất sang analytics |
| SPLIT-04 | Producer có quyền source nhưng consumer mới chưa duyệt | Topic/dataset ACL chặn |
| SPLIT-05 | Mục đích báo cáo chất lượng bị đổi nhãn thành tiếp thị | Policy backend không cho đổi mục đích tùy ý |
| SPLIT-06 | Người dùng chỉ có tenant A truy vấn tenant B | Chặn tại backend và tầng dữ liệu |
| SPLIT-07 | Cache key BI thiếu tenant | Kiểm thử phát hiện lộ chéo tổ chức |
| SPLIT-08 | RLS bật nhưng application role có BYPASSRLS | Phát hiện cấu hình vượt ranh giới |
| SPLIT-09 | Query session cho phép client tự set tenant GUC | Không dùng giá trị client không tin cậy làm quyết định |
| SPLIT-10 | Dataset bỏ email nhưng giữ token toàn cục | Đánh giá linkability, không tuyên bố ẩn danh |
| SPLIT-11 | Analyst đọc bảng crosswalk | Từ chối khi không có quyền DSAR/identity cần thiết |
| SPLIT-12 | Kết quả thống kê nhóm chỉ có một học viên | Không tự công bố giá trị có thể nhận diện |
| SPLIT-13 | Hai dashboard chồng nhau cho phép suy điểm một người | Review khả năng differencing; giới hạn output |
| SPLIT-14 | Dashboard có nút drill-down tới từng ID | Quyền cấp hàng khác quyền đọc tổng hợp |
| SPLIT-15 | Dữ liệu raw nằm ở vùng landing nhưng mọi notebook đọc được | Test fail, thu hẹp quyền |
| SPLIT-16 | Landing file không có TTL | Retention control báo lỗi |
| SPLIT-17 | Analyst tải CSV vào laptop ngoài quản lý | Policy/export controls xử lý và phát hiện |
| SPLIT-18 | BI snapshot giữ lâu hơn mục đích | Phát hiện retention drift |
| SPLIT-19 | Schema event có thêm `submission_text` | Gate chặn trường ngoài whitelist |
| SPLIT-20 | DLQ chứa payload nhạy cảm trong lỗi ETL | Redact/ACL/TTL và cleanup phù hợp |
| SPLIT-21 | Một consumer Marketing subscribe topic tiến độ | Chặn không đủ purpose/recipient approval |
| SPLIT-22 | Nhân viên đổi purpose ID trong request | Backend từ chối nếu không có quyền/phê duyệt |
| SPLIT-23 | Gói dữ liệu gửi sang AI vendor ngoài danh mục | Chặn/đánh giá recipient và lawful scope |
| SPLIT-24 | Crosswalk token dùng chung cho nhiều trường | Đánh giá nguy cơ liên kết chéo và ngăn |
| SPLIT-25 | Người học đổi email trong operational DB | Datamart không dùng email cũ làm khóa sai |
| SPLIT-26 | Điểm học được đính chính | Recompute dataset/feature thuộc scope có bằng chứng |
| SPLIT-27 | Event correction đến trễ | Không ghi đè bản dữ liệu mới bằng version cũ |
| SPLIT-28 | Học viên yêu cầu xem dữ liệu có thể liên kết trong warehouse | Có identity lookup có kiểm soát và scope |
| SPLIT-29 | Yêu cầu sửa đã xong ở nguồn, BI vẫn hiển thị lỗi | Không kết luận hoàn tất trước đối soát |
| SPLIT-30 | Consent cho purpose A bị rút | Ngừng các hoạt động phụ thuộc consent tương ứng |
| SPLIT-31 | Rút consent mục đích quảng cáo nhưng vẫn có nghĩa vụ lưu chứng chỉ | Không xóa sai dữ liệu hợp lệ ở mục đích khác |
| SPLIT-32 | Queue job tạo trước thay đổi lựa chọn | Kiểm tra trạng thái hiệu lực tại điểm dùng |
| SPLIT-33 | Replay dữ liệu lịch sử sau yêu cầu xóa | Không tạo lại xử lý không được phép |
| SPLIT-34 | Restore backup chứa dữ liệu trước khi sửa/xóa | Reapply quyền sau snapshot trước serving |
| SPLIT-35 | Model feature được tạo từ dữ liệu bị hạn chế | Review/recompute/retire theo phạm vi áp dụng |
| SPLIT-36 | Vector index vẫn chứa dữ liệu đã xử lý quyền | Kiểm tra khả năng xóa/update index và bản sao |
| SPLIT-37 | Raw logging ghi token, email, toàn bài làm | Giảm dữ liệu ở điểm phát log |
| SPLIT-38 | Tổng hợp sai vì đếm enrollment thay vì học viên duy nhất | Metric definition/test phát hiện |
| SPLIT-39 | Dữ liệu từ trẻ em được thêm vào dataset quảng cáo | Review điều kiện bảo vệ riêng, không tự đưa vào |
| SPLIT-40 | Đối tác BI tuyên bố “không lưu” nhưng có backup | Kiểm tra hợp đồng, dữ liệu, retention và evidence |
| SPLIT-41 | Analyst cấp quyền rộng vì “làm nội bộ” | Least privilege theo nhiệm vụ/tenant/purpose |
| SPLIT-42 | Hệ thống analytics mới chưa có chủ sở hữu | Release gate yêu cầu owner và data map |
| SPLIT-43 | Chuyển warehouse sang cloud region khác | Đánh giá region/log/backup và transfer khi liên quan |
| SPLIT-44 | Dataset đã được ẩn tên nhưng có nhóm hiếm | Không tự tuyên bố anonymized |
| SPLIT-45 | Đường export gửi dữ liệu cá nhân sang chat hỗ trợ | Phát hiện/chặn ngoài scope |
| SPLIT-46 | Notebook được dùng để huấn luyện mô hình khác mục đích | Review use case, không hợp thức hóa qua tên “nghiên cứu” |
| SPLIT-47 | Không có connector DSAR vào feature store | Ghi điểm mù và xử lý trước dùng khi cần |
| SPLIT-48 | Tất cả unit test pass nhưng runtime có trường mới ra ngoài | Integration/network/data-flow test fail |
| SPLIT-49 | Phân tích được dùng quyết định cơ hội học bổng | Rà soát accuracy, công bằng, minh bạch và tác động |
| SPLIT-50 | Tách hai database nhưng tài khoản quản trị và export chung | Không coi là tách ranh giới đầy đủ |

**Phương pháp:** Mỗi ca phải chỉ rõ dữ liệu giả lập, purpose và legal review state, actor, tenant, phiên bản policy, câu lệnh/sự kiện, kết quả kỳ vọng, evidence và bước xử lý khi thất bại. Kiểm thử **quyền từ chối** quan trọng không kém kiểm thử đường “happy path”.

## 33. Case study: tách hệ thống học tập và dashboard phân tích

### 33.1. Bối cảnh

Nền tảng A phục vụ nhiều trường, vận hành:

- `identity_db`: tài khoản, email và ID;
- `enrollment_db`: lớp, khóa, trạng thái;
- `grade_db`: điểm, lịch sử đính chính;
- `submission_store`: bài làm cá nhân và nhóm;
- `support_service`: ticket có nội dung tự do.

Đội quản lý muốn:

1. Dashboard tỷ lệ hoàn thành khóa theo trường.
2. Danh sách học viên có nguy cơ cần hỗ trợ học tập.
3. Gợi ý khóa mới mang tính cá nhân hóa.
4. Phân khúc quảng cáo dựa trên tiến độ và điểm.

Đề xuất ban đầu là copy mọi bảng vào warehouse, cấp cho analyst quyền `SELECT *` rồi để mỗi dashboard tự join. Thiết kế này **không phù hợp làm mặc định**.

### 33.2. Phân tách mục đích

| Mục đích | Có cần nhận diện người? | Phương án kỹ thuật để đánh giá |
| --- | --- | --- |
| Dashboard hoàn thành theo trường | Thường không cần ở output | Count/group theo tenant, kiểm soát nhóm nhỏ |
| Hỗ trợ học viên chậm tiến độ | Có thể cần, trong phạm vi được phép | Datamart theo lớp/giáo viên, quyền hạn hẹp |
| Gợi ý khóa | Có thể dùng một số feature | Đánh giá riêng data classes/AI/vendor và lựa chọn |
| Quảng cáo theo điểm | Mục đích khác, tác động đáng kể | **Không tự bật** từ mục đích học tập; cần review độc lập |
| Sửa điểm/chứng chỉ | Cần source chính xác | Quyền sửa tại operational DB và đối soát datamart |

### 33.3. Kiến trúc sau thiết kế lại

```mermaid
flowchart TD
    S["Identity / Enrollment / Grades"] --> C["Approved Data Contracts"]
    C --> P{"Purpose + Minimization Gate"}
    P --> M1[("Aggregate Quality Mart")]
    P --> M2[("Restricted Learner Support Mart")]
    P -. "Chỉ khi đánh giá riêng" .-> M3[("Recommendation Features")]
    P -. "Không tự cho phép" .-> M4["Marketing Segmentation"]
    M1 --> B1["Dashboard theo trường"]
    M2 --> B2["Giảng viên/phụ trách được duyệt"]
    M3 --> B3["Dịch vụ gợi ý khi đủ điều kiện"]
    S --> R["Rights + Source Version Registry"]
    R --> M1
    R --> M2
    R --> M3
```

Các đầu ra có owner khác nhau. Mục đích quảng cáo chưa được duyệt **không có datamart hoặc consumer hoạt động**, thay vì tạo trước rồi hứa chỉ dùng khi cần.

### 33.4. Thử nghiệm trước phát hành

- Tạo dữ liệu giả gồm hai trường, một học viên thuộc hai khóa, điểm bị đính chính và một lớp có chỉ một người.
- Đảm bảo báo cáo trường A không đọc/gián tiếp suy dữ liệu trường B.
- Chứng minh dashboard không hiện email/số điện thoại và có biện pháp với nhóm nhỏ.
- Chứng minh account BI không thể đọc `submission_store` hoặc bảng crosswalk.
- Chứng minh `SELECT *`/trường mới bị contract chặn.
- Chứng minh yêu cầu sửa điểm được cập nhật ở datamart liên quan.
- Chứng minh job backfill không tái tạo dữ liệu đã bị xử lý quyền không phù hợp.
- Chứng minh SDK/AI/CRM không nhận payload vượt mục đích.
- Xác nhận thời hạn giữ của landing, event, warehouse và file export.
- Đối chiếu thông báo cho học viên với luồng và những bên nhận thật.

### 33.5. Điều kiện đóng việc

Chỉ nói “đã tách dữ liệu” khi có bằng chứng về **lượng dữ liệu thu, mục đích, quyền, tenant, nguồn, retention, quyền chủ thể và đầu ra**. Hệ thống có thể còn giới hạn kỹ thuật phải ghi rõ; không dùng một sơ đồ đẹp để thay kết quả test.

## 34. Quy trình triển khai từng bước cho đội phát triển

| Giai đoạn | Việc cần làm | Điều kiện chuyển bước |
| --- | --- | --- |
| 1. Khảo sát | Lập bản đồ operational sources, consumers, purpose và rights | Biết dữ liệu nào, từ đâu, ai dùng |
| 2. Phân loại | Phân biệt aggregate, per-person support, AI và marketing | Có review điều kiện/tác động cho từng mục đích |
| 3. Thiết kế | Datamart theo mục đích, schema allowlist, ID scoping | Có chủ sở hữu, version, retention và test plan |
| 4. Xây kỹ thuật | Producer filter, policy gate, tenant/RLS, audit tối thiểu | Negative tests qua các điểm truy cập |
| 5. Dữ liệu thử | Synthetic data, tính đúng metric, small-group guard | Không dùng dữ liệu thật ngoài điều kiện |
| 6. Lifecycle | DSAR mapping, sửa/xóa, replay và restore | Có đối soát và cách xử lý giới hạn |
| 7. Review | Data owner, privacy/legal/security khi liên quan | Những điều kiện bắt buộc đã đáp ứng |
| 8. Go-live | Canary/scope đã được phép, phát hành có rollback | Runtime payload khớp contract |
| 9. Vận hành | Drift monitoring, định kỳ access review/rights test | Rủi ro mới được xử lý đúng owner |

### 34.1. “Di chuyển sang warehouse” cũng là hoạt động xử lý

Không lấy lý do “dự án hạ tầng” để bỏ bước đánh giá. Tạo bản sao, cấp quyền, thay khu vực lưu hoặc bật event consumer đều có thể làm thay đổi mục đích, mức tiếp xúc và rủi ro.

## 35. Phản mẫu và cách sửa

| Phản mẫu | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Dữ liệu nội bộ thì được dùng cho mọi việc” | Mục đích và căn cứ không tự mở rộng | Purpose-specific legal/notice review |
| “Có OLAP riêng là đã đủ privacy” | Quyền/export và dữ liệu vẫn quá rộng | Tách kỹ thuật + quyền + purpose |
| “Raw zone nhận hết cho linh hoạt” | Copy dữ liệu chưa cần và tăng retention | Lọc trước replicate, whitelist |
| “Chỉ bỏ email là ẩn danh” | Token/đặc trưng vẫn có thể liên kết | Đánh giá linkability và crosswalk |
| “Hash student ID toàn cục để tiện join” | Tạo global correlator | Token theo tenant/purpose khi khả thi |
| “RBAC analyst là đủ” | Vai trò không nói purpose/tenant/row | ABAC/RLS/field/export controls |
| “Dashboard chỉ có count nên không lộ” | Nhóm nhỏ hoặc phép trừ làm lộ | Aggregation disclosure review |
| “Sao lưu thì không cần xét DSAR” | Restore có thể làm dữ liệu quay lại | Rights replay và restore drill |
| “Consent tắt ở UI nghĩa là warehouse đã sạch” | Queue, snapshot, vendor chưa xử lý | Point-of-use policy + reconciliation |
| “Xóa ở nguồn là đủ” | Datamart và feature còn | Lineage/deletion graph |
| “Analyst dùng tài khoản admin để chạy báo cáo” | Vượt least privilege | Scoped service account hoặc datamart |
| “Dữ liệu suy luận không phải dữ liệu cá nhân” | Profile có thể ảnh hưởng người | Đánh giá output/accuracy/rights |
| “Đặt tên nghiên cứu là được phép” | Mục đích có điều kiện pháp lý | Review hoạt động thật theo luật |
| “Mã hóa khiến dữ liệu không còn cá nhân” | Khi có khóa/phương tiện nhận diện, vẫn liên kết | Phân loại chính xác |
| “Đóng notebook là xóa file export” | File, cache và checkpoint vẫn tồn tại | Lưu trong workspace quản lý với retention |
| “100% pipeline xanh nghĩa là đúng mục đích” | Test thường chỉ nhìn thành công truyền dữ liệu | Negative tests và runtime monitoring |

## 36. Checklist rà soát phân tách dữ liệu vận hành và phân tích

- [ ] Xác định riêng mục đích vận hành và từng mục đích phân tích thực tế.
- [ ] Xem luật áp dụng, căn cứ/điều kiện xử lý, tương thích mục đích và nghĩa vụ minh bạch.
- [ ] Không dùng nhãn “nội bộ” hoặc “nghiên cứu” như quyền xử lý mặc định.
- [ ] Có data inventory/lineage gồm source, event, warehouse, cache, export, AI, backup, bên nhận.
- [ ] Có producer, consumer, data owner và người phê duyệt cho từng dataset.
- [ ] Lọc dữ liệu ở điểm xuất; có whitelist schema và không tự `SELECT *`.
- [ ] Lựa chọn aggregate khi đủ; chỉ dùng per-person khi có nhu cầu/điều kiện.
- [ ] Có kiểm tra nhóm nhỏ, drill-down và truy vấn chồng lấp để giảm suy ra cá nhân.
- [ ] Token giả danh được phân quyền, scope theo mục đích/tenant khi phù hợp.
- [ ] Crosswalk được giữ riêng, không mặc định cấp cho analyst.
- [ ] Service identity, IAM, RLS/ABAC và row/column masking được kiểm thử với quyền thật.
- [ ] Client không thể tự đặt purpose/tenant để vượt policy.
- [ ] Quyền export, notebook, file share, API/model endpoint được giới hạn.
- [ ] Các vùng landing, validated, datamart, output có retention và owner.
- [ ] Event/DLQ/log có data minimization và TTL, không ghi payload nhạy cảm vượt phạm vi.
- [ ] Consumer mới hoặc schema thay đổi phải qua purpose/data contract review.
- [ ] Không tự đưa dữ liệu học, điểm hoặc ticket vào CRM/quảng cáo.
- [ ] Nếu sử dụng AI, đánh giá input/output, feature, vendor và tác động tới cá nhân.
- [ ] Có cơ chế tìm dữ liệu phân tích theo subject khi còn liên kết để phục vụ quyền.
- [ ] Sửa điểm/email ở nguồn được đối soát với bản sao/dẫn xuất theo scope.
- [ ] Rút consent/phản đối/hạn chế đúng mục đích và điều kiện, không xóa nhầm dữ liệu khác.
- [ ] Replay, backfill và restore không tái khởi động xử lý đã bị giới hạn.
- [ ] Backup, SaaS processor và transfer/region đã được rà soát khi liên quan.
- [ ] Kiểm thử âm tính cross-tenant, cross-purpose, row-level, export và small-group.
- [ ] Có bằng chứng chính xác về việc chặn luồng trái mục đích ở runtime.
- [ ] Có đánh giá tác động privacy khi tính chất/phạm vi/rủi ro hoạt động đòi hỏi.
- [ ] Có giám sát drift, action owner và kiểm tra định kỳ, không dùng log quá mức.
- [ ] Bằng chứng tuân thủ giữ dữ liệu tối thiểu, có quyền và retention riêng.

## 37. Câu hỏi tự kiểm tra và bài tập thực hành

### 37.1. Câu hỏi

1. Điểm khác nhau giữa operational data, analytical data và derived data là gì?
2. Vì sao tách hai database không nhất thiết ngăn sử dụng sai mục đích?
3. Nêu ba ranh giới cần kiểm soát: kỹ thuật, quyền hạn và pháp lý/mục đích.
4. Bài toán “đếm người hoàn thành” có thể giải quyết mà không xuất email từng học viên không?
5. Vì sao `SELECT *` trong CDC/ETL là một nguồn rủi ro khi schema thay đổi?
6. Một mục đích `course_quality_aggregate` có cho phép phân khúc quảng cáo theo điểm không?
7. Pseudonym ID khác dữ liệu ẩn danh thực sự ở điểm nào?
8. Vì sao dùng cùng token ở tất cả tenant và mục đích làm tăng linkability?
9. Một báo cáo có nhóm hai học viên có thể tiết lộ gì, kể cả khi không có tên?
10. RLS bảo vệ những gì và còn những đường bypass nào cần xét?
11. Vì sao `purposeId` do client gửi không thể tự quyết định quyền truy vấn?
12. Một lớp course enrollment có thể có hai bản ghi cho cùng học viên. Metric nào bị ảnh hưởng?
13. Điều gì xảy ra nếu sửa điểm tại source nhưng không cập nhật feature store?
14. Rút consent tiếp thị có phải lệnh xóa tất cả chứng chỉ hợp lệ không?
15. Job backfill phải làm gì để không tái tạo dữ liệu đã xóa/hạn chế sai phạm vi?
16. Data warehouse không có email nhưng có token và crosswalk: có thể còn dữ liệu cá nhân không?
17. Một analyst xuất CSV sang laptop; ranh giới nào đã bị vượt qua?
18. Vì sao AI tạo score theo học viên cần được đánh giá cả output và tác động?
19. Điều 11 Luật 91/2025/QH15 liên quan thu thập, phân tích, tổng hợp như thế nào?
20. GDPR Điều 5/25 hỗ trợ nguyên tắc giảm dữ liệu và quyền truy cập mặc định ra sao?
21. Khi nào phải xem khả năng làm DPIA hoặc hồ sơ đánh giá tác động tương ứng?
22. Có bằng chứng nào cho thấy một datamart thật sự chỉ phục vụ mục đích được phép?
23. Vì sao không thể coi “không tìm thấy” trong analytics là bằng chứng không có dữ liệu ở mọi sink?
24. Làm thế nào để kiểm chứng sau restore rằng quyền của học viên còn hiệu lực?

### 37.2. Bài tập tổng hợp

Giả sử một nền tảng A có:

- `identity_db` giữ email, thông tin tài khoản;
- `learning_db` giữ điểm, tiến độ và chứng chỉ;
- `submission_bucket` giữ bài nộp có thể chứa dữ liệu nhiều người;
- `support_service` giữ ticket hỗ trợ;
- `event_broker` ghi sự kiện học tập;
- `analytics_warehouse` chứa raw events và các bảng tổng hợp;
- `feature_store` chứa nguy cơ bỏ học dự đoán;
- `marketing_crm` muốn lấy dữ liệu để giới thiệu khóa nâng cao;
- `backup_archive` có snapshot theo lịch.

Tổ chức phục vụ nhiều trường, một học viên có thể thuộc hai tenant. Có yêu cầu tạo dashboard hoàn thành theo lớp và hỗ trợ học viên cần can thiệp. Song song, Marketing đề xuất nhắm quảng cáo từ điểm, còn Data Team muốn thử AI trên lịch sử ticket.

**Hãy thực hiện:**

1. Vẽ **before/after data-flow diagram** cho vận hành, thống kê, hỗ trợ cá nhân, AI và marketing.
2. Lập bảng **purpose → data classes → source → output granularity → consumer → condition/legal review → retention**.
3. Xác định ít nhất **mười trường dữ liệu** cần loại hoặc giảm ở một trong các luồng đề xuất.
4. Thiết kế các vùng landing, validated, datamart theo mục đích và báo cáo aggregate; nêu owner.
5. Phân tích hai lựa chọn: chỉ số tính tại operational DB so với copy row-level vào warehouse.
6. Thiết kế scoped pseudonym token và quyền crosswalk phục vụ DSAR, không cho mọi analyst tái định danh.
7. Viết một SQL query cho metric theo tenant **không dùng `SELECT *`**, giải thích đúng đơn vị đếm.
8. Thiết kế điều kiện chặn query/consumer với purpose không được duyệt.
9. Xử lý dữ liệu nhóm nhỏ, truy vấn chồng lấp và khả năng suy đoán điểm từng người.
10. Vẽ deletion/rectification graph cho source, event, warehouse, feature, BI, vendor và backup.
11. Viết ít nhất **12 test cases** gồm cross-tenant, purpose drift, export, schema mới, consent, replay, restore và quyền chủ thể.
12. Đề xuất cách giảm phạm vi phát hành nếu chưa thể hợp thức hóa hoặc kiểm soát luồng AI/Marketing.
13. Chọn các KPI chứng minh phân tách hiệu quả **mà không phải thu thêm hành vi chi tiết của học viên/nhân viên**.

**Tiêu chí:** Một lời giải đạt yêu cầu phải thể hiện **cơ sở/mục đích của từng luồng, dữ liệu ít nhất có thể, khả năng ngăn join/export không thuộc scope, quyền theo tenant, retention và cơ chế thực thi quyền có bằng chứng**. Câu “đã đưa sang warehouse riêng” một mình không đủ.

## 38. Ghi nhớ và nguồn đối chiếu

- **Tách vận hành và phân tích là tách ranh giới mục đích, quyền và vòng đời**, không chỉ tách database.
- **Dùng ít dữ liệu nhất phù hợp mục đích:** aggregate trước khi copy, whitelist trường, hạn chế thông tin định danh trực tiếp.
- **Dữ liệu có pseudonym, embedding hoặc feature vẫn có thể là dữ liệu cá nhân** khi còn khả năng liên kết.
- **Analytics không tự có quyền dùng lại dữ liệu vận hành cho quảng cáo hoặc mô hình mới**.
- **Cấp quyền theo role, tenant, purpose, row/column, export và người nhận**, với policy phía server.
- **Giữ được source lineage và identity mapping có bảo vệ** để sửa, xóa, hạn chế và đối soát khi áp dụng.
- **Event, DLQ, BI cache, notebook, backup và processor đều có vòng đời**; ngăn backfill hoặc restore làm dữ liệu quay lại.
- **Đo hiệu quả bằng test đường sai và bằng chứng runtime**, không chỉ status job hoặc ảnh sơ đồ.

**Tài liệu chính thức để đối chiếu:**

1. [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) — xem Điều 9, Điều 11, Điều 19 và các quy định liên quan về quyền, hoạt động xử lý, đánh giá tác động.
2. [Nghị định 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) — văn bản hướng dẫn thi hành Luật Bảo vệ dữ liệu cá nhân; đối chiếu điều kiện cụ thể theo hoạt động.
3. [GDPR — Quy định (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) — đặc biệt Điều 5, 6, 9, 25, 28, 30, 35 và 89.
4. [Ủy ban châu Âu — Principles of the GDPR](https://commission.europa.eu/law/law-topic/data-protection/information-business-and-organisations/principles-gdpr_en) — giải thích nguyên tắc giới hạn mục đích và tối thiểu hóa.
5. [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — khung tham chiếu tự nguyện về quản trị rủi ro quyền riêng tư.

Bài là tài liệu **học tập và thiết kế hệ thống**, không phải kết luận pháp lý cho một dataset hoặc tổ chức cụ thể. Trước khi đưa dữ liệu thật vào phân tích, phải xác nhận **luật áp dụng, mục đích, điều kiện xử lý, vai trò các bên và tác động với người học**.

Câu hỏi cuối cùng trước khi mở quyền đọc cho một báo cáo: **“Người xem có thực sự cần dữ liệu cá nhân này để trả lời câu hỏi của họ không, họ có quyền dùng nó cho mục đích này không, và chúng ta có thể chứng minh rằng họ không thể dùng thêm ngoài phạm vi đã duyệt không?”**
