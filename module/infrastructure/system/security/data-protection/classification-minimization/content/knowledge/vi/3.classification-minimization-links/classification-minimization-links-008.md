# Minimization và cost: dữ liệu ít hơn tác động đến chi phí ra sao?

**Data minimization (tối thiểu hóa dữ liệu)** là nguyên tắc chỉ thu thập, xử lý, chia sẻ và lưu giữ dữ liệu cần thiết cho mục đích được xác định, ở mức chi tiết phù hợp và trong khoảng thời gian cần thiết. Khi đánh giá **cost (chi phí)**, nguyên tắc này tác động đến nhiều khoản hơn phí lưu trữ: dữ liệu cũng phải được truyền tải, lập chỉ mục, truy vấn, sao lưu, bảo vệ, kiểm kê, cấp quyền, xóa và xử lý khi xảy ra sự cố.

Bài học thuộc chương **Mối liên hệ** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Mục tiêu là giải thích quan hệ giữa **phân loại dữ liệu**, **quyết định tối thiểu hóa** và **tổng chi phí trong vòng đời**; vận dụng để đánh giá trade-off khi thiết kế API, hệ thống phân tích, masking, retention, log, bản sao lưu và môi trường kiểm thử.

> **Ý chính:** Không phải cứ giảm số byte là tiết kiệm nhiều tiền hơn. Cần xác định dữ liệu nào thực sự dư thừa, khoản chi nào thay đổi theo dữ liệu, chi phí thực thi biện pháp tối giản và ảnh hưởng đến chất lượng nghiệp vụ.

## 1. Vì sao dữ liệu có chi phí dù được lưu “rẻ”?

Một bản ghi dữ liệu thường đi qua nhiều thành phần:

```mermaid
flowchart LR
    A["Thu thập<br/>Form / API / SDK"] --> B["Xử lý<br/>Validate / Transform"]
    B --> C["Lưu trữ<br/>DB / Object storage"]
    C --> D["Sao chép<br/>Replica / Backup"]
    C --> E["Sử dụng<br/>Query / BI / AI"]
    B --> F["Quan sát<br/>Log / Trace"]
    E --> G["Chia sẻ<br/>Export / Đối tác"]
    C --> H["Hết nhu cầu<br/>Xóa / Tổng hợp"]
    D --> H
    F --> H
    G --> H
```

Một trường dữ liệu “để phòng khi cần” có thể gây ra **chi phí lan truyền**: không chỉ chiếm một cột trong bảng chính mà còn xuất hiện trong message broker, log, snapshot, môi trường thử nghiệm hoặc file xuất. Khi thêm người nhận và bản sao, phạm vi cần bảo vệ cũng tăng theo.

Có thể nhìn chi phí theo ba nhóm:

| Nhóm chi phí | Ví dụ | Tác động thường gặp của tối thiểu hóa |
| --- | --- | --- |
| **Trực tiếp, tính theo mức sử dụng** | GB lưu trữ, GB mạng, số byte được scan, lượt xử lý, số bản sao. | Payload nhỏ hơn, ít bản ghi hơn, retention ngắn hơn có thể giảm lượng tài nguyên tiêu thụ. |
| **Vận hành và thay đổi hệ thống** | Thiết kế schema, ETL, backup/restore, xóa, quản lý phân quyền, hỗ trợ người dùng, đáp ứng yêu cầu dữ liệu. | Ít trường và ít luồng dữ liệu có thể giảm độ phức tạp; thiết kế/di trú ban đầu lại có thể tốn công. |
| **Rủi ro và nghĩa vụ quản trị** | Điều tra sự cố, ứng phó lộ lọt, rà soát truy cập, chứng minh mục đích, xử lý yêu cầu xóa. | Ít dữ liệu nhạy cảm và ít bản sao có thể giảm phạm vi tác động; không thể quy đổi chắc chắn thành khoản tiết kiệm tiền cụ thể. |

**Phân biệt chi phí cố định và biến đổi:** giảm 30% dung lượng không đồng nghĩa hóa đơn giảm 30%. Một máy chủ hoặc hợp đồng đã trả tiền có thể giữ nguyên chi phí đến khi điều chỉnh công suất; một dịch vụ tính theo GB xử lý có thể phản ánh tiết kiệm nhanh hơn. Vì vậy phải đọc đúng cơ chế tính giá và hiện trạng vận hành.

## 2. Bảy điểm phát sinh chi phí đáng xem xét

| Điểm phát sinh | Cơ chế tạo chi phí | Câu hỏi tối thiểu hóa |
| --- | --- | --- |
| **Thu thập** | Thời gian nhập liệu, tỷ lệ bỏ form, tích hợp SDK, xác minh dữ liệu. | Có thể bỏ câu hỏi không phục vụ mục đích hiện tại không? |
| **Truyền tải và ingest** | Byte qua mạng, queue, streaming, ingestion của log/analytics. | Payload có đang gửi toàn bộ object chỉ để dùng vài trường không? |
| **Lưu trữ và chỉ mục** | Bảng chính, index, object, cache, data warehouse và replica. | Có cần lưu bản gốc, cả lịch sử và mọi phiên bản không? |
| **Xử lý và truy vấn** | Parse, serialize, join, scan, transform, feature engineering. | Có thể chọn ít cột hơn, tổng hợp sớm hơn hoặc dùng cờ kết quả không? |
| **Sao lưu và phục hồi** | Backup, bản sao nhiều vùng, băng thông, thời gian restore, diễn tập. | Có đưa dữ liệu ngắn hạn/không cần thiết vào mọi bản sao không? |
| **Bảo mật và quản trị** | Nhãn phân loại, IAM, key management, masking, giám sát truy cập, kiểm toán. | Có thể tránh thu trường nhạy cảm hoặc giảm nơi trường đó xuất hiện không? |
| **Kết thúc vòng đời** | Job xóa, đồng bộ xóa giữa kho, xử lý export/đối tác, kiểm tra sau restore. | Có thể không tạo dữ liệu ngay từ đầu hoặc đặt TTL ở đúng nơi không? |

Không nên chỉ tối ưu phí storage trong khi log và dữ liệu phân tích vẫn giữ payload đầy đủ. Việc tiết kiệm phải được xét **toàn đường đi của dữ liệu**.

### Chi phí không nằm trên hóa đơn cloud

Dữ liệu thừa còn tạo ra công việc: giải thích vì sao trường được thu, sửa lỗi đồng bộ, tìm bản sao chứa thông tin cá nhân, điều chỉnh quyền truy cập, xử lý thay đổi chính sách lưu giữ, cập nhật hợp đồng nhà cung cấp và đánh giá sự cố. Những chi phí này khó đo theo GB nhưng có thể nhận biết qua **giờ kỹ thuật, số nơi phải thay đổi, số yêu cầu hỗ trợ và thời gian hoàn tất một tác vụ quản trị**.

Dữ liệu chất lượng thấp cũng có giá: nhiều trường không được dùng thường dẫn đến quy tắc đồng bộ và kiểm thử dư thừa, trong khi dữ liệu lỗi thời có thể khiến phân tích sai. Tuy nhiên, loại bỏ một trường **thực sự cần cho kiểm soát gian lận hoặc tính đúng giao dịch** lại có thể làm tăng lỗi và chi phí hỗ trợ. Đánh giá “cần thiết” phải dựa trên thực tế nghiệp vụ.

## 3. Mối liên hệ giữa classification và chi phí

**Data classification** trả lời: *Dữ liệu cần bảo vệ ở mức nào?* **Data minimization** trả lời: *Có cần xử lý dữ liệu này không, cần chi tiết đến đâu, chuyển cho ai và giữ đến khi nào?*

Hai quyết định liên quan nhưng độc lập. Gắn nhãn “nhạy cảm” không khiến việc thu thập mặc nhiên đúng; một trường “nội bộ” cũng có thể hoàn toàn thừa.

| Phân loại theo chính sách ví dụ | Rủi ro / yêu cầu kiểm soát điển hình | Câu hỏi tối thiểu hóa | Ảnh hưởng đến cost |
| --- | --- | --- | --- |
| Công khai | Tính chính xác và tính sẵn sàng. | Có cần sao chép mọi nơi và giữ nhiều phiên bản không? | Giảm số bản sao, băng thông, dữ liệu cũ. |
| Nội bộ | Giới hạn phạm vi tổ chức, kiểm soát quyền. | Báo cáo cần chi tiết từng người hay chỉ tổng hợp? | Có thể giảm scan, kết nối và công việc quản trị. |
| Thông tin cá nhân | Kiểm soát mục đích, truy cập, chia sẻ, xóa. | Có thể không lấy định danh trực tiếp không? | Giảm việc theo dõi luồng PII và xử lý yêu cầu liên quan. |
| Dữ liệu cá nhân nhạy cảm / bí mật cao | Kiểm soát nghiêm ngặt hơn tùy luật và chính sách. | Có thể chỉ dùng kết quả xác minh hoặc token thay vì bản gốc không? | Có thể tránh một số kho, quy trình và phạm vi kiểm soát; vẫn cần biện pháp phù hợp với dữ liệu còn lại. |

*Bảng chỉ minh họa; tên lớp phân loại, tiêu chí gắn nhãn và yêu cầu kiểm soát phải theo chính sách thực tế của tổ chức.*

Một cách ưu tiên review là xét **lượng dữ liệu × độ nhạy cảm × số nơi xuất hiện × thời gian tồn tại**, rồi kiểm tra tính cần thiết. Đây chỉ là **heuristic sắp xếp công việc**, không phải công thức tính rủi ro pháp lý hay xác suất xảy ra sự cố. Một tập dữ liệu nhỏ vẫn có thể rất rủi ro nếu chứa bí mật đặc biệt nhạy cảm.

### Ví dụ: xác minh điều kiện độ tuổi

Một ứng dụng chỉ cần biết khách hàng **đủ tuổi cho một dịch vụ**. Nếu quy trình xác minh đáng tin cậy cho phép, lưu kết quả `is_eligible = true` và bằng chứng tối thiểu thay vì ngày sinh đầy đủ có thể giảm dữ liệu nhạy cảm cần bảo vệ. Đổi lại, thiết kế phải bảo đảm khả năng chứng minh quyết định, chống giả mạo và xử lý khi cần xác minh lại. Không nên giả định cờ boolean tự thân đủ đáp ứng mọi yêu cầu.

## 4. Mô hình ước tính tổng chi phí sở hữu dữ liệu

Để tránh chỉ nhìn dung lượng, mô hình khái niệm **Total Cost of Ownership (TCO)** cho một tập dữ liệu có thể viết:

```text
TCO(data) =
    C_collection
  + C_ingestion_and_transfer
  + C_storage_and_replicas
  + C_query_and_processing
  + C_backup_and_restore
  + C_security_and_governance
  + C_retention_and_deletion
  + C_operational_change
  + Expected_impact_of_data_risk
```

Các thành phần cần được **định nghĩa không chồng lặp** khi đo thực tế. Chẳng hạn, phí “ingestion” của dịch vụ quan sát có thể đã bao gồm lưu trữ; cộng thêm phí lưu trữ giả định cho cùng dữ liệu sẽ tính trùng. Thành phần *Expected impact of data risk* chỉ nên dùng khi có mô hình, dữ liệu và giả định đủ tin cậy; không được coi là chi phí sẽ xảy ra.

So sánh hai thiết kế bằng **chi phí tăng/giảm thực sự**:

```text
Net benefit of minimization
  = Avoided ongoing costs
  + Avoided rework / operational costs (when measurable)
  - One-time implementation cost
  - Additional recurring cost
  - Value lost or new business risk (if any)
```

Khi so sánh nhiều năm, phải xét thời điểm phát sinh chi phí, thay đổi lưu lượng, mức tăng dữ liệu, công suất tài nguyên và chính sách retention. Nếu dùng chiết khấu dòng tiền hay giả định giá dịch vụ, cần ghi rõ nguồn và phương pháp.

### Điều kiện để nói “tiết kiệm”

Giả sử một thay đổi cắt 60% dung lượng log nhưng tổ chức trả gói cố định trong năm hiện tại: **dung lượng giảm là kết quả đo được; tiết kiệm tiền ngay chưa chắc xảy ra**. Ngược lại, nếu công cụ tính phí theo GB ingest và log đã vượt ngưỡng gói, cắt log có thể giảm phí rõ hơn. Không nên báo cáo khoản “tiết kiệm” chỉ từ byte giảm mà thiếu dữ liệu hóa đơn/công suất.

## 5. Ví dụ định lượng: tối giản payload sự kiện

Giả sử nền tảng phát sinh **5 triệu sự kiện mỗi ngày** phục vụ báo cáo số lượt theo loại thao tác. Dữ liệu đang gửi chứa cả hồ sơ và thông tin thiết bị không cần cho phép đếm. Sau khi thiết kế lại event schema, payload trung bình giảm từ **1,2 KB** xuống **0,2 KB**.

Các con số chỉ là **giả định bài tập**, dùng **đơn vị thập phân**: 1 KB = 1.000 byte, 1 GB = 1.000.000.000 byte. Chưa xét nén, metadata record, overhead index hoặc kích thước biến thiên.

| Chỉ tiêu | Trước tối giản | Sau tối giản | Chênh lệch |
| --- | ---: | ---: | ---: |
| Sự kiện/ngày | 5.000.000 | 5.000.000 | Không đổi |
| Kích thước/sự kiện | 1,2 KB | 0,2 KB | Giảm 1,0 KB |
| Dữ liệu thô/ngày | 6 GB | 1 GB | Giảm 5 GB |
| Dữ liệu thô/30 ngày | 180 GB | 30 GB | Giảm 150 GB |
| Nếu có 3 bản sao tương đương trong cửa sổ 30 ngày | 540 GB | 90 GB | Giảm 450 GB |

Cách tính hàng ngày:

```text
Trước = 5.000.000 event/ngày × 1.200 byte/event
      = 6.000.000.000 byte/ngày = 6 GB/ngày

Sau   = 5.000.000 event/ngày × 200 byte/event
      = 1.000.000.000 byte/ngày = 1 GB/ngày

Chênh = 5 GB/ngày; tỷ lệ giảm phần payload = 5/6 ≈ 83,3%
```

**Diễn giải đúng:**

- Đã giảm **khối lượng payload ước tính**, chưa thể kết luận hóa đơn storage, logging hoặc network giảm đúng 83,3%.
- Ba bản sao trong bảng chỉ là mô hình minh họa. Bản sao thực có thể nén, khấu trừ trùng lặp, sử dụng tier giá khác hoặc lưu retention khác nhau.
- Nếu chỉ cần báo cáo số lượt mỗi ngày, có thể **tổng hợp trước khi lưu** để giảm dữ liệu thêm nữa, nhưng phải kiểm tra yêu cầu về phân tích thời gian, khắc phục sự cố và nhóm người dùng nhỏ.
- Xóa `user_id`, địa chỉ, email khỏi event analytics giúp hạn chế chi phí quản trị liên quan đến định danh; nhưng cần rà soát các luồng khác vì cùng dữ liệu có thể tồn tại trong cơ sở dữ liệu giao dịch.

### Quy đổi khối lượng sang tiền thế nào?

Giả sử **riêng cho bài tập** một hạng mục lưu trữ tính 0,20 đơn vị tiền/GB-tháng, toàn bộ dữ liệu thô 30 ngày được tính theo giả định đó và các bản sao không tính chung. Chỉ tiêu cơ sở tương ứng là:

```text
Trước = 180 GB × 0,20 = 36 đơn vị tiền/tháng
Sau   =  30 GB × 0,20 =  6 đơn vị tiền/tháng
Chênh = 30 đơn vị tiền/tháng
```

Đây **không phải báo giá thị trường** và chưa gồm phí ingest, xử lý, network, index, replica, backup, thuế hay mức cam kết dịch vụ. Hãy thay bằng số liệu thực từ billing và xác nhận cơ chế tính phí trước khi dùng để phê duyệt đầu tư.

## 6. Lựa chọn kỹ thuật: giảm dữ liệu ở đâu để có lợi nhất?

| Vị trí tối giản | Ví dụ kỹ thuật | Lợi ích có thể đo | Điều kiện đánh đổi |
| --- | --- | --- | --- |
| **Ngay ở nguồn** | Form chỉ xin thuộc tính cần; SDK không thu định danh nếu không phục vụ mục đích. | Giảm dữ liệu đi vào toàn bộ chuỗi. | Có thể phải thay trải nghiệm, hợp đồng hoặc luồng xác minh. |
| **Trước truyền tải** | API dựng DTO theo tác vụ; event chỉ gồm mã và trạng thái cần thiết. | Giảm byte qua mạng, queue và các kho nhận. | Subscriber phải tương thích schema; đôi khi cần truy vấn bổ sung. |
| **Trước lưu trữ** | Chỉ lưu cờ đã xác minh; tổng hợp số liệu theo ngày. | Giảm dung lượng, index, phạm vi kiểm soát. | Mất khả năng truy vấn chi tiết chưa nằm trong mục đích hiện tại; phải làm rõ nhu cầu. |
| **Trong truy vấn** | `SELECT` các cột cần thay vì `SELECT *`; giới hạn tập dữ liệu và thời gian. | Có thể giảm byte đọc/trả về hoặc chi phí scan tùy engine. | Không phải engine nào cũng giảm chi phí tương ứng; cần đo trên hệ thống thật. |
| **Trong log và trace** | Chỉ ghi mã lỗi, `request_id`, độ trễ; redact PII/token. | Giảm ingest, truy vấn và nguy cơ lộ dữ liệu. | Phải giữ đủ thông tin chẩn đoán; đặt cơ chế debug có kiểm soát khi cần. |
| **Theo vòng đời** | TTL, phân tầng lưu trữ, xóa bản ghi hết nhu cầu, rút gọn lịch sử. | Giảm tồn đọng và số hệ thống phải bảo vệ lâu dài. | Phải bảo đảm nghĩa vụ lưu trữ, tính nhất quán khi xóa và khôi phục. |
| **Trong môi trường test** | Synthetic data và tập mẫu nhỏ. | Giảm bảo vệ dữ liệu thật, chi phí lưu bản sao lớn. | Dữ liệu giả phải đủ bao phủ các trường hợp biên có liên quan. |

Một ví dụ SQL cho báo cáo số đơn hoàn tất theo ngày và vùng:

```sql
-- Tránh tạo bản xuất chứa tất cả cột của khách hàng nếu mục đích chỉ là đếm
SELECT
    CAST(completed_at AS DATE) AS completed_date,
    delivery_region,
    COUNT(*) AS completed_order_count
FROM orders
WHERE status = 'COMPLETED'
GROUP BY CAST(completed_at AS DATE), delivery_region;
```

Truy vấn giúp **giảm các trường đi ra báo cáo**; nó không tự xóa dữ liệu nguồn hoặc bảo đảm mọi hệ quản trị đều scan ít byte hơn. Nếu lưu bảng tổng hợp riêng, phải có quy tắc cập nhật, giới hạn nhóm nhỏ để giảm khả năng tái nhận diện và vòng đời của dữ liệu tổng hợp.

## 7. Tối giản có chi phí và trade-off gì?

Có những tình huống quyết định “ít dữ liệu nhất” lại làm tăng chi phí khác. Thiết kế cần ghi rõ trade-off:

| Biện pháp | Chi phí hoặc rủi ro phát sinh | Cách đánh giá |
| --- | --- | --- |
| Thay event/DTO có chứa dữ liệu dư | Migration producer/consumer, kiểm thử tương thích, sửa dashboard. | Xem số dịch vụ phụ thuộc và lộ trình chuyển schema. |
| Tổng hợp trước, xóa bản chi tiết sớm | Mất khả năng phân tích sâu hoặc điều tra một số lỗi. | Xác định mục đích phân tích thật, khoảng thời gian cần chi tiết và phương án giám sát thay thế. |
| Tokenization/pseudonymization | Hạ tầng token vault, quản lý mapping, key và truy vấn bổ sung. | Chỉ dùng nếu cần liên kết mà không muốn chia sẻ định danh trực tiếp; vẫn coi dữ liệu có khả năng liên kết là cần bảo vệ. |
| Xóa sau TTL | Job định kỳ, reindex, tải I/O, xử lý lỗi, kiểm tra bản sao. | Phân bổ tài nguyên, chọn batch và theo dõi xóa thất bại; tránh gây gián đoạn vận hành. |
| Chặn thuộc tính ngoài schema | Client cũ có thể lỗi; phát sinh công việc nâng cấp. | Versioning, kiểm thử hợp đồng và kế hoạch chuyển đổi. |
| Không lưu payload request debug | Khó tái hiện một số lỗi hiếm. | Dùng correlation ID, metadata có chủ đích; bật thu thập giới hạn, thời hạn ngắn và quyền thích hợp khi điều tra cụ thể. |
| Dùng dữ liệu thử nghiệm tổng hợp | Tạo fixture và kịch bản đặc biệt mất công. | Đo độ phủ, sai khác phân phối và những trường hợp hiếm cần kiểm thử. |

**Break-even** là một cách thảo luận chi phí kỹ thuật: nếu một thay đổi tốn 120 giờ phát triển và dự kiến tiết kiệm chi phí vận hành tương đương 10 giờ mỗi tháng, thời gian hoàn vốn đơn giản là khoảng 12 tháng, *nếu* chi phí theo giờ so sánh được và mức tiết kiệm thực sự xảy ra. Đây không phải lý do duy nhất quyết định: giảm dữ liệu nhạy cảm không cần thiết còn liên quan đến nghĩa vụ bảo vệ, yêu cầu của người dùng và giảm phạm vi rủi ro, ngay cả khi lợi ích tiền mặt khó tính.

Không nên cắt bỏ dữ liệu bắt buộc cho giao dịch, an toàn, phát hiện gian lận hoặc nghĩa vụ lưu giữ chỉ vì chi phí. Mục tiêu là **đủ dữ liệu cần thiết, được bảo vệ và quản lý đúng**, chứ không tối thiểu hóa một chỉ số byte bằng mọi giá.

## 8. Retention, xóa và bản sao: nơi cost tích lũy theo thời gian

Nếu dữ liệu mới được ghi mỗi ngày nhưng không có quy tắc hết hạn, chi phí dễ tăng theo thời gian. Với dòng sự kiện ổn định, một mô hình đơn giản:

```text
Active raw volume ≈ Daily retained bytes × Retention days
Total footprint   ≈ Active raw volume × Effective copy factor
```

Mô hình chỉ dùng để ước lượng ban đầu. **Effective copy factor** phải phản ánh đúng replica, backup, index, compression, dung lượng phụ và thời hạn của từng bản sao. Không được nhân cơ học nếu mỗi bản sao có chính sách khác nhau.

Ví dụ, giữ 1 GB/ngày trong 30 ngày tạo khoảng 30 GB dữ liệu thô đang được giữ; giữ 180 ngày tạo khoảng 180 GB. Việc giảm retention phải đi từ **mục đích và nghĩa vụ áp dụng**, sau đó mới đánh giá tiết kiệm, không chọn số ngày tùy tiện theo ngân sách.

### Thiết kế xóa trước khi phát sinh dữ liệu

Một chính sách vòng đời khả thi cần nêu:

1. **Dữ liệu nào**: loại dữ liệu và nơi lưu, kể cả cache, index, queue lỗi, analytics và file export.
2. **Vì sao giữ**: mục đích, người chịu trách nhiệm và ngoại lệ như yêu cầu lưu giữ có căn cứ.
3. **Giữ đến khi nào**: sự kiện bắt đầu, mốc kết thúc, thời hạn cụ thể theo chính sách được phê duyệt.
4. **Xử lý ra sao**: xóa, tổng hợp, ẩn danh hóa có kiểm chứng, hạn chế sử dụng hoặc chuyển sang dạng ít chi tiết hơn.
5. **Xác minh thế nào**: audit sự kiện xóa, phát hiện lỗi và xử lý dữ liệu đã xóa khi khôi phục backup.

**Backup** thường khó xóa từng bản ghi ngay lập tức, vì nó phục vụ phục hồi theo snapshot. Thiết kế phải quy định thời hạn lưu backup, quyền phục hồi, xử lý dữ liệu đã xóa sau restore và hạn chế việc dữ liệu phục hồi bị đưa lại vào luồng sử dụng bình thường. Không hứa “xóa vĩnh viễn ở mọi bản sao trong vài giây” nếu kiến trúc không hỗ trợ.

**Log** là ví dụ cost kép: có thể tốn tiền ingest/retention và làm tăng chi phí xử lý sự cố bảo mật nếu payload chứa dữ liệu cá nhân. Tối giản log nên bắt đầu bằng log cấu trúc, không ghi bí mật, giới hạn trường có thể nhận diện và cấu hình retention theo mục đích chẩn đoán.

## 9. Đo hiệu quả: từ byte đến chỉ số vận hành

Trước khi tối ưu, chọn **baseline** và điều kiện so sánh: cùng lưu lượng, cùng thời gian, cùng chính sách backup và cùng nhu cầu nghiệp vụ. Có thể dùng bảng sau:

| Chỉ số | Cách đo | Ý nghĩa | Lưu ý |
| --- | --- | --- | --- |
| Byte/event hoặc byte/request | Kích thước payload phân phối theo p50/p95 và trung bình. | Hiệu quả giảm thuộc tính gửi. | Kích thước trung bình có thể che giấu outlier. |
| GB ingest/ngày | Metrics của collector/stream/log service. | Chi phí đầu vào theo dữ liệu. | Tách log hệ thống, event nghiệp vụ và retry. |
| GB đang lưu theo loại | Dung lượng thực của DB/index/object/backup. | Footprint và tăng trưởng. | Phân biệt logical bytes và billed bytes. |
| Số nơi chứa dữ liệu cá nhân | Data inventory và sơ đồ luồng xác minh. | Mức lan truyền dữ liệu. | Không có nghĩa tất cả nơi đều có rủi ro như nhau. |
| Tỷ lệ trường có mục đích được duyệt | Số trường có owner/mục đích/retention / tổng số trường. | Chất lượng quản trị. | Không đồng nghĩa với việc mọi mục đích đều hợp lý. |
| Bản ghi quá hạn | Số bản ghi quá mốc hoặc tác vụ xóa thất bại. | Hiệu quả retention. | Cần ghi ngoại lệ hợp lệ riêng. |
| Giờ vận hành liên quan dữ liệu | Giờ hỗ trợ, migration, yêu cầu truy xuất/xóa. | Chi phí quản trị khó thấy. | Theo dõi cùng độ lớn và số yêu cầu. |
| Chi phí thực tế theo hạng mục | Hóa đơn và dashboard FinOps/infra. | Lợi ích tiền có thể kiểm chứng. | So với mức cam kết giá và sử dụng tài nguyên chung. |

### Quy trình đo trước/sau

1. **Chốt giả thuyết:** “Loại ba thuộc tính khỏi event X sẽ giảm GB ingest/ngày mà không ảnh hưởng phép đếm Y.”
2. **Lập baseline:** số sự kiện, payload trung bình, tỷ lệ lỗi, thời gian xử lý, khối lượng storage và giá/hóa đơn liên quan.
3. **Thiết kế phương án mới:** xác nhận thuộc tính nào bỏ, có cần schema version và retention mới không.
4. **Kiểm thử nghiệp vụ:** báo cáo, phát hiện lỗi, audit và các consumer còn hoạt động đúng.
5. **Đo lại trên cùng điều kiện:** tránh so một ngày ít traffic với một ngày cao điểm rồi nhận toàn bộ chênh lệch là tiết kiệm.
6. **Ghi kết quả:** phân biệt **giảm tài nguyên**, **giảm chi phí đã hạch toán** và **giảm rủi ro khó định lượng**.

Nếu có nhiều thay đổi đồng thời, hãy gắn mốc phát hành và đối chiếu traffic để tránh quy toàn bộ biến động billing cho việc tối giản. Một KPI giảm byte mà làm tăng lỗi giao hàng hoặc bỏ sót cảnh báo gian lận là một quyết định sai.

## 10. Anti-pattern cần tránh

### “Rẻ nên cứ thu thập tất cả”

Phí lưu GB có thể nhỏ, nhưng các luồng kiểm soát, thời hạn giữ và yêu cầu xóa vẫn phải xử lý. Khi một trường chưa có mục đích rõ, chi phí phù hợp nhất để tránh là **không tạo dữ liệu đó**.

### “Đã mask/mã hóa thì không còn chi phí dữ liệu nhạy cảm”

Masking thường chỉ thay đổi giá trị **hiển thị**; bản gốc có thể còn ở database. Mã hóa giúp bảo mật ở những trạng thái nhất định, nhưng dữ liệu vẫn phải được phân quyền, luân chuyển khóa, sao lưu và xóa. Hai kỹ thuật không tự thay thế minimization.

### “Giảm storage là giảm toàn bộ TCO”

Một hệ thống chỉ giảm database nhưng vẫn phát event đầy đủ, giữ log dài ngày và sao chép sang công cụ BI có thể tiết kiệm ít hơn dự kiến. Phải theo dõi **nhiều nơi chứa** và **nhiều khoản phí**.

### “Xóa hết thật nhanh sẽ luôn tiết kiệm”

Retention ngắn không phù hợp có thể vi phạm nghĩa vụ lưu giữ hoặc làm hỏng điều tra, đối soát và hỗ trợ khách hàng. Thiết kế phải tách dữ liệu thật sự cần giữ khỏi dữ liệu tồn đọng không căn cứ.

### “Tối giản dữ liệu thì mất khả năng phân tích”

Nhiều nhu cầu phân tích chỉ cần tổng hợp, lấy mẫu hoặc nhóm thời gian/khu vực. Tuy nhiên, không được khẳng định dữ liệu đã ẩn danh chỉ vì bỏ tên: các nhóm nhỏ, ID còn liên kết hoặc kết hợp với nguồn khác vẫn có thể tái nhận diện.

### “Tiết kiệm 80% byte nghĩa là hóa đơn giảm 80%”

Giá cloud phụ thuộc mức sử dụng thực, nén, bản sao, dung lượng đã cấp phát, yêu cầu truy vấn và điều khoản thương mại. Chỉ nên báo chi phí tiết kiệm khi có số liệu giá và hóa đơn liên quan.

## 11. Bài tập tình huống: log của dịch vụ xác thực

Một API xác thực có 20 triệu request/ngày. Nhóm phát triển hiện ghi toàn bộ request body, bao gồm email và nhiều metadata của thiết bị, để xử lý lỗi. Công cụ log tính phí theo dung lượng ingest; log được lưu 90 ngày và còn được sao chép cho môi trường phân tích. Nhóm vận hành chỉ thường xuyên truy vấn mã lỗi, độ trễ, thời điểm, loại client và mã tương quan yêu cầu.

**Nhiệm vụ:**

1. Xác định trường nào thực sự cần cho mục đích chẩn đoán thường ngày; trường nào có thể loại bỏ, rút gọn hoặc chỉ ghi khi có quy trình điều tra được phê duyệt.
2. Giải thích đường đi của dữ liệu có thể làm phát sinh cost (ingest, index, copy, retention, quyền truy cập).
3. Đề xuất cách đo hiệu quả thay đổi log và các chỉ số bảo đảm khả năng chẩn đoán không suy giảm.
4. Chỉ ra yếu tố nào phải được xác minh trước khi ước tính tiết kiệm bằng tiền.

**Gợi ý lời giải:** Log cấu trúc có thể gồm `request_id`, mã lỗi, trạng thái phản hồi, độ trễ, thời điểm và loại client đã chuẩn hóa nếu cần thiết. Không ghi password, token, toàn bộ body hoặc email đầy đủ vào log mặc định. Nếu cần tương quan chống lạm dụng hoặc điều tra, hãy xác định mục đích riêng, dữ liệu nhỏ nhất đủ dùng và retention riêng theo chính sách. Đặt baseline GB ingest/ngày và billed bytes, đo sau thay đổi trên traffic tương đương, theo dõi tỷ lệ điều tra lỗi thành công và thời gian tìm nguyên nhân. Phải kiểm tra cơ chế giá, ảnh hưởng nén, chỉ mục, backup và chi phí migration trước khi kết luận lợi ích tài chính.

## 12. Checklist review kiến trúc về minimization và cost

- [ ] Mỗi trường dữ liệu có mục đích, nơi sử dụng và chủ sở hữu rõ ràng.
- [ ] Đã kiểm tra bỏ trường, giảm độ chi tiết, chỉ thu khi phát sinh nhu cầu hoặc tổng hợp trước khi lưu.
- [ ] Đã phân loại/gắn nhãn nhạy cảm theo chính sách và xác định kiểm soát tương ứng.
- [ ] Đã kiểm kê nơi dữ liệu xuất hiện: API, queue, log, DB, cache, search, analytics, đối tác, export, backup và test.
- [ ] Đã phân biệt chi phí cố định, chi phí theo mức sử dụng và chi phí triển khai thay đổi.
- [ ] Đã mô tả retention/xóa và cách dữ liệu bị xóa được xử lý khi khôi phục.
- [ ] Đã kiểm tra ảnh hưởng tới chất lượng dịch vụ, kiểm toán, chẩn đoán, gian lận và nghĩa vụ lưu giữ.
- [ ] Đã đặt baseline đo dung lượng **và** chi phí thực tế; kết luận tiết kiệm có giả định và nguồn đo.
- [ ] Có kế hoạch schema migration, kiểm thử tương thích, owner và theo dõi sau triển khai.

**Kết luận:** Data minimization thường giúp **tránh chi phí phát sinh do dữ liệu không cần thiết và các bản sao của nó** trong toàn vòng đời. Cách làm đúng là bắt đầu từ mục đích và phân loại dữ liệu, thiết kế giới hạn thu thập/chia sẻ/retention, sau đó đo chi phí thực sự thay đổi. Một phương án tốt vừa duy trì yêu cầu nghiệp vụ, vừa giảm lượng dữ liệu và phạm vi phải quản trị ở những điểm có giá trị rõ ràng.

