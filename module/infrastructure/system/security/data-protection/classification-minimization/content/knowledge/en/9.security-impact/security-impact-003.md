# Availability impact — tác động khi dữ liệu không sẵn sàng

**Availability impact** là mức độ hậu quả đối với hoạt động của tổ chức, người dùng và các bên liên quan khi **dữ liệu hoặc khả năng sử dụng dữ liệu không còn sẵn sàng đúng lúc, đúng phạm vi và đúng chất lượng cần thiết**. Sự cố có thể là dịch vụ ngừng đáp ứng, dữ liệu bị khóa, bản ghi bị xóa nhầm, đồng bộ chậm, kho tìm kiếm không dùng được hoặc không thể phục hồi bản sao lưu khi cần.

Trong chương **Tác động bảo mật** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, việc đánh giá availability impact giúp đưa quyết định **kiểm kê, phân loại, gắn nhãn, tối thiểu hóa và quản lý vòng đời dữ liệu** vào bối cảnh nghiệp vụ. Không phải dữ liệu nhạy cảm nhất luôn cần khôi phục nhanh nhất; và không phải dữ liệu được phép công khai thì có thể gián đoạn tùy ý.

> **Mục tiêu bài học:** Xác định hậu quả khi một tập dữ liệu không thể dùng; phân biệt tác động đến tính sẵn sàng với tính bí mật và toàn vẹn; thiết lập yêu cầu khôi phục có căn cứ; chọn biện pháp như replica, backup, kiểm soát truy cập, retention, tối thiểu hóa dữ liệu và kiểm thử phục hồi mà không tạo thêm bản sao không cần thiết.

## 1. Tính sẵn sàng của dữ liệu nghĩa là gì?

Trong ba thuộc tính bảo mật thường gọi là **CIA triad**:

| Thuộc tính | Câu hỏi | Ví dụ sự cố |
| --- | --- | --- |
| **Confidentiality — tính bí mật** | Người không được phép có đọc được dữ liệu không? | Địa chỉ người nhận bị lộ từ log. |
| **Integrity — tính toàn vẹn** | Dữ liệu có bị sửa sai, phá hỏng hoặc giả mạo không? | Trạng thái đơn bị đổi nhầm thành “đã giao”. |
| **Availability — tính sẵn sàng** | Người và hệ thống **được phép** có truy cập và sử dụng dữ liệu khi cần không? | Dịch vụ tạo vận đơn không thể đọc địa chỉ giao hàng. |

Ba thuộc tính liên hệ nhưng không đồng nhất. Một kho dữ liệu bị mã hóa bởi ransomware có thể vừa mất tính sẵn sàng, vừa bị ảnh hưởng tính toàn vẹn và tính bí mật nếu dữ liệu bị đánh cắp. Khi lập **availability impact**, ta tập trung vào **hậu quả của việc không thể phục vụ nhu cầu hợp lệ**, đồng thời ghi nhận những tác động CIA khác để đánh giá riêng.

Tính sẵn sàng không chỉ là “server vẫn chạy”:

- **Có thể truy cập:** API, database, khóa mã hóa, mạng và định danh dịch vụ hoạt động.
- **Đúng thời điểm:** thông tin phải đến trước thời hạn nghiệp vụ; báo cáo ngày mai không thay thế được dữ liệu cần ngay để xử lý sự cố hôm nay.
- **Đủ mới:** bản sao chậm hàng giờ có thể vô dụng với điều phối giao hàng thời gian thực.
- **Đủ để sử dụng:** nếu trường quan trọng bị thiếu, schema không còn tương thích hoặc người dùng hợp lệ bị chặn quyền, dữ liệu có thể hiện diện trên đĩa nhưng không hữu dụng.
- **Có thể khôi phục:** khi tài sản chính hỏng, bản sao, công cụ, khóa và quy trình phục hồi phải thực sự dùng được.

Một bản ghi đã được **xóa đúng chính sách** vì hết mục đích không phải tự động là sự cố availability. Sự cố xảy ra khi dữ liệu **vẫn cần hợp lệ** nhưng không còn sẵn sàng, hoặc khi thiết kế retention/xóa khiến nghĩa vụ hay nghiệp vụ chính đáng không thể thực hiện.

## 2. Vì sao phải đánh giá availability impact theo dữ liệu và nghiệp vụ?

Giả sử hai loại thông tin đều ở cơ sở dữ liệu của cửa hàng:

- **Ảnh sản phẩm đã phát hành:** có thể xem công khai, độ bí mật thấp; nhưng mất dữ liệu ảnh trên website đúng giờ cao điểm có thể gây doanh thu giảm.
- **Bản ghi địa chỉ giao hàng:** cần bảo vệ riêng tư; nếu không truy cập được trong ca giao hàng, quá trình đóng gói và giao vận bị dừng.

Mức độ cần bảo vệ **không suy ra chỉ từ một nhãn “sensitive”**. Phải xét **quy trình nào cần dữ liệu**, vào thời điểm nào, có phương án thay thế không và sự cố kéo dài gây hậu quả gì.

Tác động khi thiếu dữ liệu có thể gồm:

| Nhóm tác động | Hậu quả cần đánh giá | Ví dụ |
| --- | --- | --- |
| **Nghiệp vụ** | Không thực hiện được một bước quan trọng, tích tụ công việc tồn đọng. | Không tạo được vận đơn mới. |
| **Khách hàng/người dùng** | Không dùng được dịch vụ, giao dịch bị chậm hoặc mất cơ hội tiếp cận. | Khách không theo dõi được đơn. |
| **Tài chính** | Thất thu, phí xử lý thủ công, đền bù theo cam kết phù hợp. | Phải điều phối giao hàng bằng bảng tính. |
| **An toàn/con người** | Dữ liệu không sẵn sàng có thể cản trở xử lý tình huống khẩn cấp. | Không thấy thông tin liên hệ khẩn cấp của người cần hỗ trợ, nếu có nghiệp vụ như vậy. |
| **Pháp lý/hợp đồng** | Không đáp ứng thời hạn hoặc nghĩa vụ tiếp cận dữ liệu áp dụng. | Không thể cung cấp chứng từ cần thiết trong một quy trình hợp lệ. |
| **Uy tín** | Mất niềm tin vì gián đoạn lặp lại hoặc phản hồi chậm. | Đối tác không nhận được trạng thái dịch vụ đúng hạn. |
| **Điều hành và ứng phó sự cố** | Mất log/audit cần thiết làm chậm xác minh và phục hồi. | Không tra được lịch sử lỗi để xác định phạm vi. |

**Không mặc định** sự cố ở mọi nhóm đều nghiêm trọng như nhau. Tác động phải được lượng giá theo **đối tượng, quy mô, thời gian, thời điểm xảy ra và khả năng vận hành tạm thời**.

## 3. Phân biệt phân loại dữ liệu và mức impact về availability

Một mô hình phân loại chỉ xét **confidentiality** có thể không đủ để ra quyết định backup hoặc phục hồi. Ví dụ thông tin Public không cần che với công chúng, nhưng hệ thống phân phối tài liệu có thể là một dịch vụ trọng yếu. Ngược lại, một hồ sơ bí mật đã lưu trữ cho mục đích tuân thủ có thể cần bảo vệ truy cập nghiêm ngặt, song không nhất thiết phải có độ trễ truy xuất vài mili giây.

Mẫu ma trận nhiều chiều:

| Tài sản dữ liệu minh họa | Confidentiality impact | Availability impact | Lập luận |
| --- | --- | --- | --- |
| Tài liệu hướng dẫn Public có vai trò chính trong xử lý sự cố | Thấp | Trung bình hoặc cao tùy dịch vụ | Không bí mật nhưng gián đoạn có thể cản trở ứng phó. |
| Địa chỉ của đơn đang chờ giao | Cao | Cao trong ca xử lý đơn | Vừa cần bảo vệ cá nhân vừa cần sẵn sàng đúng giờ. |
| Bí mật dùng giải mã dữ liệu hoạt động | Rất cao | Có thể rất cao | Mất khả năng dùng khóa khiến dữ liệu vẫn còn nhưng không đọc được. |
| Bản nháp kế hoạch nội bộ chưa đến hạn dùng | Trung bình/cao | Có thể thấp tại thời điểm hiện tại | Cần bảo vệ nội dung, nhưng chưa có nhu cầu truy cập tức thời. |
| Bảng thống kê tổng hợp chỉ dùng cho báo cáo quý | Có thể thấp | Tùy thời hạn báo cáo và khả năng tái tạo | Có thể tính lại từ nguồn nếu nguồn còn và đủ thời gian. |
| Nhật ký thay đổi bảo đảm tính đúng nghiệp vụ | Tùy nội dung | Cao nếu là nguồn duy nhất để khôi phục | Mất nhật ký có thể không thể đối chiếu sự kiện đã xảy ra. |

Đây là **phân loại minh họa**, không phải quy định bắt buộc hay kết luận cho một hệ thống cụ thể. Tổ chức cần định nghĩa tiêu chí và cấp độ tương ứng với nhu cầu của mình; cùng một tài sản có thể thay đổi mức tác động theo **vòng đời, mùa vụ hoặc thời điểm khẩn cấp**.

## 4. Các dạng thiếu sẵn sàng cần nhận diện khi lập inventory

Không nên chỉ kiểm tra “database có backup không?”. Sự cố khả dụng có nhiều nguồn:

| Tình huống | Cơ chế | Dữ liệu có thể còn trên đĩa không? |
| --- | --- | --- |
| Dịch vụ/database bị dừng | Hạ tầng, cập nhật lỗi, quá tải. | Có; nhưng ứng dụng không truy cập được. |
| Tấn công từ chối dịch vụ hoặc nghẽn tài nguyên | Hết năng lực phục vụ request hợp lệ. | Có; nhưng không đáp ứng đúng hạn. |
| Lỗi mạng hoặc cấu hình truy cập | Service không kết nối được DB/đối tác. | Có. |
| Mất khóa giải mã hoặc lỗi xác thực | Không thể giải mã hoặc tài khoản dịch vụ hợp lệ bị chặn. | Có; nhưng không dùng được. |
| Lỗi logic/xóa nhầm | Dữ liệu cần thiết bị sửa hoặc xóa. | Có thể không; hoặc chỉ còn trong lịch sử/backup. |
| Replica lag, cache lỗi thời | Bản sao không theo kịp dữ liệu nguồn. | Có; nhưng không đủ mới. |
| Queue bị ùn, DLQ không được xử lý | Sự kiện chưa đến consumer đúng hạn. | Có; nhưng chưa được xử lý. |
| Ransomware hoặc thao tác phá hoại | Dữ liệu, khóa hoặc backup bị mã hóa/hủy. | Có thể còn byte nhưng không sử dụng được. |
| Xóa/retention đặt sai | Job làm hết hạn dữ liệu trước mốc cần giữ. | Có thể mất khỏi nguồn; phục hồi tùy bản sao hợp lệ. |
| Lỗi phục hồi | Bản backup không đọc được hoặc thiếu dependency. | Backup tồn tại nhưng không thể khôi phục dịch vụ. |

**Cơ chế sai khác nhau thì biện pháp khác nhau:** read replica có thể giúp khi một máy hỏng, nhưng không nhất thiết cứu được dữ liệu bị xóa nhầm nếu thao tác xóa đã replicate. Backup có thể hữu ích cho lỗi logic, nhưng nếu chỉ lưu cùng hệ thống quyền với production, kẻ tấn công có thể phá cả hai. Phải kiểm thử theo từng kiểu hỏng, không chỉ ghi “có HA”.

## 5. Cách đánh giá mức độ tác động: BIA và thời gian gián đoạn

**Business Impact Analysis (BIA)** là cách xác định quy trình quan trọng, phụ thuộc dữ liệu/hệ thống, tác động theo thời gian và mức gián đoạn có thể chấp nhận. Nó hỗ trợ thiết lập ưu tiên phục hồi.

### Bước 1 — Xác định quy trình và điểm cần dữ liệu

Đừng bắt đầu chỉ từ hostname. Hỏi quy trình **“xác nhận đơn và giao hàng”** phụ thuộc vào những dữ liệu nào: tồn kho, đơn, địa chỉ, trạng thái thanh toán, mã vận đơn, xác thực dịch vụ, log đối soát? Từng nhóm có thể có mức ưu tiên khác nhau.

### Bước 2 — Xác định tình huống mất khả dụng cụ thể

Phân biệt không đọc được toàn bộ DB, một bảng bị khóa, dữ liệu mới không đồng bộ, API chậm hoặc thiếu trường. Tình huống khác nhau tạo tác động khác nhau và yêu cầu phục hồi khác nhau.

### Bước 3 — Đánh giá hậu quả theo thời gian

Một khung đơn giản:

| Thời gian không sẵn sàng | Câu hỏi đánh giá |
| --- | --- |
| Những phút đầu | Có giao dịch bị từ chối, lỗi khách hàng, chặn thao tác quan trọng nào không? |
| Sau một khoảng ngắn vận hành | Backlog tích lũy ra sao? Có chuyển xử lý thủ công hoặc chế độ giảm chức năng không? |
| Khi kéo dài qua ca/ngày | Có đứt cam kết với khách/đối tác, mất khả năng đối soát, tăng lỗi xử lý bù không? |
| Khi vượt ngưỡng chấp nhận | Các hậu quả nào trở nên không thể chấp nhận theo quy định, an toàn hoặc nghĩa vụ kinh doanh? |

Không dùng mốc giống nhau cho mọi dịch vụ. Mốc phải do **business/data owner** xác định dựa trên tác động có thể chứng minh.

### Bước 4 — Đánh giá khả năng thay thế

Dữ liệu có thể được tái tạo từ nguồn khác không? Có bản sao đủ mới không? Có quy trình thủ công có thể duy trì hoạt động không? Việc chuyển sang chế độ dự phòng có làm lộ thêm dữ liệu cá nhân hoặc mất kiểm soát không?

Ví dụ, nhân viên có thể truy vấn trạng thái từ đối tác vận chuyển trong trường hợp khẩn cấp; nhưng nếu phải tải file chứa toàn bộ địa chỉ ra máy cá nhân thì **rủi ro bảo mật mới** có thể vượt lợi ích.

### Bước 5 — Chấm mức tác động theo tiêu chí có định nghĩa

Một rubric **mang tính mẫu**, phải hiệu chỉnh theo chính sách của tổ chức:

| Mức availability impact | Hậu quả điển hình | Hướng ưu tiên |
| --- | --- | --- |
| **Low** | Chậm việc không gấp, có thể tái tạo và không gây ảnh hưởng đáng kể. | Phục hồi theo kế hoạch thông thường. |
| **Moderate** | Một bộ phận bị gián đoạn; có cách thay thế nhưng tốn thời gian/công sức. | Có mục tiêu khôi phục và giám sát rõ ràng. |
| **High** | Nghiệp vụ chính/khách hàng bị ảnh hưởng lớn, backlog hoặc nghĩa vụ dễ bị vi phạm. | Thiết kế phục hồi ưu tiên, kiểm thử định kỳ và cảnh báo. |
| **Critical** | Có khả năng gây hậu quả nghiêm trọng cho con người, tổ chức hoặc nghĩa vụ thiết yếu nếu kéo dài. | Điều phối phục hồi đặc biệt, bảo vệ độc lập, diễn tập và giám sát chặt. |

**Tuyệt đối không** coi các cấp trên là thang đo rủi ro pháp lý chuẩn hoặc suy ra một RTO cố định từ nhãn. Phải gắn từng mức với ngưỡng tổ chức đã phê duyệt và tình huống thực tế.

## 6. Các mục tiêu thời gian: MTD/MAO, RTO, RPO và độ mới dữ liệu

Ba khái niệm thường bị dùng lẫn:

| Thuật ngữ | Diễn giải | Ví dụ minh họa |
| --- | --- | --- |
| **MTD/MAO** (Maximum Tolerable Downtime / Maximum Acceptable Outage) | Khoảng gián đoạn tối đa mà nghiệp vụ có thể chịu trước khi hậu quả không chấp nhận được, theo cách tổ chức định nghĩa. | Bộ phận giao hàng xác định không thể chờ quá một ca xử lý. |
| **RTO** (Recovery Time Objective) | Mục tiêu thời gian từ khi gián đoạn đến khi **khôi phục khả năng cung cấp dịch vụ ở mức đã xác định**. | Mục tiêu khôi phục API tạo vận đơn trong 30 phút. |
| **RPO** (Recovery Point Objective) | Giới hạn **lượng dữ liệu mất có thể chấp nhận, tính theo thời gian**, khi khôi phục về một điểm dữ liệu trước sự cố. | Không muốn mất các thay đổi đã ghi nhận từ hơn 5 phút trước điểm sự cố. |

Cần xem xét thêm:

- **Freshness/lag objective:** nếu replica, warehouse hoặc cache vẫn chạy nhưng dữ liệu chậm, độ trễ tối đa chấp nhận được là bao nhiêu?
- **Service level objective (SLO):** tỷ lệ request thành công, độ trễ hoặc thời gian khả dụng được cam kết theo kỳ quan sát. SLO không phải tên khác của RTO.
- **Restore throughput:** khôi phục xong snapshot chưa đồng nghĩa xử lý xong backlog, phát lại event hoặc xác minh nhất quán nghiệp vụ.
- **Dependencies:** RTO của dịch vụ phải tính đến kết nối mạng, khóa mã hóa, hệ thống xác thực, DNS, nhà cung cấp và dữ liệu cần thiết khác.

**RTO và RPO là mục tiêu thiết kế**, không phải bằng chứng hệ thống sẽ đạt. Muốn xác nhận cần diễn tập và đo. Một backup được tạo mỗi giờ không tự chứng minh RPO một giờ nếu job thất bại, snapshot hỏng hoặc transaction chưa được ghi đầy đủ.

### Ví dụ phân biệt

Nếu hệ thống ngừng 20 phút rồi truy cập lại được nhưng dữ liệu gần nhất là từ 2 giờ trước, thì thời gian ngừng dịch vụ và lượng dữ liệu có nguy cơ mất là **hai vấn đề khác nhau**. Khi đánh giá phải ghi cả kết quả **khôi phục truy cập** lẫn **điểm dữ liệu có thể phục hồi**.

## 7. Ví dụ xuyên suốt: dữ liệu phục vụ giao hàng

**Bối cảnh giả định:** ứng dụng thương mại điện tử có dịch vụ xác nhận đơn, đọc địa chỉ nhận và gửi thông tin cần thiết cho hãng vận chuyển. Dữ liệu nguồn còn được sao chép sang read replica, cache, event broker, backup và hệ thống thống kê.

### 7.1. Bản đồ phụ thuộc

```mermaid
flowchart LR
    U["Nhân viên/khách hàng hợp lệ"] --> O["Order Service"]
    O --> DB[("Orders DB")]
    O --> A["Delivery Contact API"]
    A --> DB
    O --> Q["Order Event Broker"]
    Q --> S["Shipping Adapter"]
    S --> P["Hãng vận chuyển"]
    DB --> R[("Read Replica")]
    DB --> B[("Backup / Snapshot")]
    Q --> W[("Analytics Aggregate")]
    O --> L[("Operational Logs")]
    K["Identity + Key Management"] --> O
    K --> DB
```

Việc Orders DB khả dụng chưa bảo đảm nghiệp vụ hoạt động nếu **Identity/Key Management** hoặc mạng sang hãng vận chuyển bị lỗi. Ngược lại, warehouse ngừng 30 phút có thể không cản giao hàng trực tiếp nếu không nằm trên đường xử lý đơn. Cần phân tích **mức quan trọng theo vai trò trong quy trình**.

### 7.2. Ma trận impact theo tài sản

| Tài sản | Khi không sẵn sàng | Đối tượng bị ảnh hưởng | Hướng mục tiêu |
| --- | --- | --- | --- |
| Đơn hàng đang xử lý | Không xác nhận/tra trạng thái và không giao tiếp chính xác với vận chuyển. | Người mua, kho, đội giao hàng. | Ưu tiên cao, RTO/RPO do BIA quyết định. |
| Địa chỉ và liên hệ cần giao | Không tạo vận đơn hoặc xử lý ngoại lệ giao hàng. | Kho và đơn vị giao. | Sẵn sàng vào thời điểm xử lý đơn, kiểm soát quyền nghiêm ngặt. |
| Kho báo cáo tổng hợp | Dashboard tạm không cập nhật; có thể tái tạo. | Nhóm phân tích. | Đánh giá thời hạn cần báo cáo; thường không cùng mức với xử lý đơn thời gian thực. |
| Log vận hành | Khó chẩn đoán và đối soát lỗi, nhất là khi có sự cố lớn. | SRE/hỗ trợ. | Cần đủ thông tin và độ bền theo mục đích, không cần ghi toàn bộ PII. |
| Backup + công cụ/khóa restore | Không phục hồi được khi dữ liệu chính hỏng. | Toàn bộ nghiệp vụ phụ thuộc. | Kiểm soát độc lập và diễn tập khôi phục thực tế. |
| Cache thông tin đơn | Giảm tốc hoặc sai trạng thái nếu cache lỗi; mức độ phụ thuộc tùy kiến trúc. | API đọc, nhân viên, khách hàng. | Xác định fallback, TTL và cách tránh dữ liệu cũ. |

Các mức ở bảng mang tính **định hướng**, không phải cam kết sẵn sàng đã được phê duyệt.

### 7.3. Ví dụ đặt mục tiêu phục hồi

Giả sử nhóm nghiệp vụ xác định luồng tạo vận đơn là quan trọng và **đề xuất**:

```yaml
business_process: shipment_creation
data_asset: active_orders
availability_impact: HIGH
failure_mode: "Không đọc được đơn đang xử lý"
rto_target: "30m"
rpo_target: "5m"
freshness_target: "Dữ liệu trạng thái vận đơn đủ mới theo yêu cầu vận hành"
dependencies:
  - order_database
  - identity_service
  - decryption_keys
  - shipping_provider_link
owner: fulfillment_team
validation:
  - backup_restore_drill
  - failover_test
  - replay_reconciliation_test
approval_status: "proposed"
```

Đây là **ví dụ tài liệu**, không phải YAML cấu hình tự động bảo đảm RTO/RPO. Giá trị phải được thống nhất giữa chủ nghiệp vụ, SRE, bảo mật và các bên liên quan. `approval_status: proposed` giúp phân biệt mục tiêu giả định với cam kết vận hành thực tế.

**Cần tránh:** “Vì địa chỉ giao hàng nhạy cảm nên phải replication đến mọi vùng và giữ mọi bản sao vô hạn”. Mở rộng replication có thể tăng khả năng phục hồi nhưng đồng thời tăng **nơi chứa dữ liệu cá nhân**, phạm vi kiểm soát và chi phí; cần thiết kế có giới hạn.

## 8. Tối thiểu hóa dữ liệu ảnh hưởng đến availability như thế nào?

Data minimization có thể **tăng khả năng phục hồi** khi loại dữ liệu không cần thiết khỏi đường xử lý chính, giảm số thành phần phải đồng bộ và rút ngắn khối lượng phục hồi. Nhưng **tối thiểu hóa sai** có thể làm mất thông tin cần để thực hiện dịch vụ hoặc đối soát sau sự cố.

| Quyết định minimization | Lợi ích cho availability | Nguy cơ nếu triển khai thiếu đánh giá |
| --- | --- | --- |
| Không thu thập trường thừa | Ít dữ liệu phải validate, bảo vệ, backup và đồng bộ. | Bỏ nhầm trường cần cho giao dịch, xác minh hoặc phục hồi. |
| Projection API/event theo mục đích | Payload nhỏ; consumer ít phụ thuộc schema lớn. | Thiếu khóa tham chiếu, version hoặc trạng thái cần để xử lý đúng. |
| Dùng thống kê tổng hợp | Giảm kích thước kho phân tích và thời gian tái tạo. | Không thể điều tra chi tiết nếu chi tiết là một mục đích hợp lệ chưa được ghi nhận. |
| Xử lý tạm rồi xóa ngay | Giảm tồn đọng, bản sao và phạm vi rủi ro. | Xóa quá sớm làm mất dữ liệu cần cho rollback/đối soát/ nghĩa vụ giữ. |
| TTL cho cache, queue và log | Giảm backlog không cần thiết, dung lượng và áp lực phục hồi. | TTL ngắn hơn thời gian cần retry/điều tra có thể khiến phục hồi không hoàn chỉnh. |
| Chỉ tạo backup theo tập dữ liệu cần phục hồi | Thu hẹp khối lượng và quyền restore. | Bỏ qua metadata, key/mapping, cấu hình hoặc quan hệ phụ thuộc thiết yếu. |
| Dữ liệu tổng hợp/giả trong test | Tránh thêm bản sao PII; giảm rủi ro môi trường thấp bảo vệ. | Bộ test không bao phủ lỗi phân phối, tương thích hoặc restore thực tế nếu không thiết kế đủ. |

### Tối ưu theo **giá trị cần phục hồi**, không theo byte tối thiểu

Câu hỏi chính không phải “làm sao xóa nhiều nhất?”, mà là:

1. **Tập trường/bản ghi nào thật sự cần để hoàn thành nghiệp vụ khi bình thường và khi phục hồi?**
2. **Có thể tái tạo dữ liệu đó từ nguồn được bảo vệ khác không; mất bao lâu?**
3. **Những trường nào chỉ phục vụ mục đích lịch sử hoặc kiểm toán có thể được giữ riêng và hạn chế truy cập?**
4. **Có thể khôi phục bằng trạng thái tối thiểu + nhật ký sự kiện thích hợp thay vì nhiều bản copy đầy đủ không?**
5. **Thiết kế đó có còn đáp ứng retention, xóa dữ liệu và nghĩa vụ áp dụng không?**

Ví dụ, event “đơn đã giao” phục vụ dashboard có thể chỉ cần mã đơn, trạng thái và thời điểm. Nhưng luồng **replay** cần thêm `event_id` hoặc thông tin thứ tự phù hợp để xử lý trùng và thứ tự. Đừng bỏ metadata phục hồi chỉ vì nó không xuất hiện trên màn hình.

## 9. Backup, replication và restore: khác nhau về mục đích

| Cơ chế | Chủ yếu hỗ trợ | Không tự giải quyết |
| --- | --- | --- |
| **High availability / failover** | Duy trì dịch vụ khi một node/zone gặp lỗi. | Logic dữ liệu bị xóa sai, lỗi ứng dụng hoặc tấn công lan toàn cụm. |
| **Replica** | Tăng khả năng đọc, giảm phụ thuộc vào một node. | Xóa nhầm hoặc ghi sai có thể replicate; chậm đồng bộ vẫn xảy ra. |
| **Backup / point-in-time recovery** | Khôi phục về trạng thái lưu trước lỗi logic/phá hoại theo khả năng hệ thống. | Không đảm bảo dữ liệu mới nhất, RTO hoặc khả năng restore nếu chưa thử. |
| **Archive** | Lưu dữ liệu cần giữ lâu hoặc ít truy cập. | Không mặc nhiên đáp ứng truy vấn trực tuyến nhanh; truy xuất có thể chậm. |
| **Event replay** | Tái dựng trạng thái từ lịch sử sự kiện nếu đủ và đúng. | Không thay thế nguồn sự kiện tin cậy, idempotency, ordering và kiểm tra tính nhất quán. |
| **Cache** | Giảm độ trễ và tải nguồn, đôi khi hỗ trợ đọc tạm. | Không nên là bản sao duy nhất của dữ liệu cần bền vững. |
| **Offline/isolated recovery copy** | Tăng khả năng sống sót khi hệ thống chính bị xâm phạm. | Vẫn cần bảo vệ, thử restore và quản lý retention/quyền. |

Một chiến lược thực tế thường kết hợp nhiều cơ chế, nhưng mỗi bản sao bổ sung phải được ghi trong **data inventory/data map**, có **owner, vị trí, nhãn nhạy cảm, quyền, thời hạn, mục đích và đường xóa**.

### Khi bản sao làm tăng rủi ro bảo mật

Để đạt availability cao, tổ chức có thể muốn lưu dữ liệu ở nhiều vùng, nhiều tài khoản hoặc nhà cung cấp. Điều này có thể tăng khả năng khôi phục khi một vùng lỗi, nhưng đồng thời tạo:

- Nhiều nơi phải quản lý quyền và khóa.
- Nhiều nơi chứa dữ liệu cá nhân, đôi khi ở vùng pháp lý khác.
- Bản snapshot lịch sử có dữ liệu đã bị xóa khỏi production.
- Rủi ro bị truy cập ngoài mục đích từ môi trường phục hồi hoặc test.
- Khả năng một bản ghi cũ được tái tạo khi rollback.

Do đó, backup không phải lý do để bỏ minimization. Cần xác định **phạm vi và lớp dữ liệu phục hồi cần thiết**, giới hạn quyền restore, bảo vệ khóa, quy định retention, đồng thời thiết kế cách áp dụng lại thay đổi/xóa dữ liệu sau khôi phục.

## 10. Thiết kế khả dụng theo vòng đời dữ liệu

Đánh giá availability impact nên xuất hiện ở **mọi giai đoạn**, không chỉ khi dữ liệu đang hoạt động.

| Giai đoạn | Nhu cầu availability | Câu hỏi bảo vệ |
| --- | --- | --- |
| **Thu thập** | Nhận dữ liệu đúng lúc, tránh mất giao dịch hợp lệ. | Có queue hoặc retry an toàn? Có tránh duplicate không? |
| **Xử lý** | Truy cập đủ thông tin để hoàn thành tác vụ. | Có dependency ẩn như API định danh hay key vault không? |
| **Lưu trữ hoạt động** | Đọc/ghi theo SLO và quyền được cấp. | Replication, lỗi vùng, capacity và failover được kiểm thử ra sao? |
| **Chia sẻ/đồng bộ** | Gửi đúng trường đến đúng người nhận, đúng hạn. | Lag, retry, DLQ, contract và khả năng đối soát khi bên nhận down? |
| **Phân tích** | Trả dữ liệu đủ mới theo hạn dùng báo cáo. | Có thể tái tạo từ nguồn sau sự cố? Có phải giữ bản chi tiết không? |
| **Backup/archive** | Phục hồi được khi mục đích hợp lệ yêu cầu. | Backup có nguyên vẹn, đủ keys/schema, thời hạn và quyền restore? |
| **Hết hạn/xóa** | Không tiếp tục dùng dữ liệu hết mục đích. | Cơ chế xóa có gây lỗi cho dữ liệu còn cần hợp lệ không? |
| **Restore/replay** | Khôi phục dữ liệu cần thiết mà không tạo lại thông tin phải xóa. | Áp dụng lại tombstone, thay đổi quyền, đồng ý và chính sách mới thế nào? |

**Không giữ dữ liệu mãi để “đảm bảo availability”.** Dữ liệu hết mục đích và không có nghĩa vụ giữ phải được xử lý theo chính sách; nếu cần lưu một phần để chứng minh giao dịch hoặc điều tra hợp lệ, chỉ giữ phần có căn cứ và hạn chế truy cập, không mở rộng sang mọi bản sao.

## 11. Các kiểm soát kỹ thuật quan trọng

### 11.1. Giảm điểm lỗi đơn lẻ

Các thành phần then chốt như database, service discovery, DNS, identity, khóa giải mã và storage thường cần được xét theo **đường phụ thuộc đầy đủ**. Không phải cứ nhân đôi database là loại được single point of failure nếu cả hai bản sao cùng phụ thuộc một key vault không có phương án phục hồi.

### 11.2. Fallback và graceful degradation

Nếu dịch vụ đề xuất sản phẩm không sẵn sàng, trang vẫn có thể hiển thị catalog đã duyệt. Nếu dashboard chi tiết bị lỗi, có thể hiển thị thông báo trạng thái hoặc số liệu đã được xác minh là đủ mới.

Nhưng không nên fallback sang **dữ liệu nhạy cảm chưa duyệt**, snapshot quá cũ gây quyết định sai, hoặc mở rộng quyền đọc để “giúp hệ thống hoạt động”. Đặt giới hạn rõ: chức năng nào được phép giảm cấp, dữ liệu có thể cũ tối đa bao nhiêu và khi nào phải ngừng tác vụ thay vì trả thông tin sai.

### 11.3. Retry có giới hạn, idempotency và xử lý backlog

Khi mạng hoặc đối tác không sẵn sàng:

- Thử lại có giới hạn và **exponential backoff** để tránh làm hệ thống quá tải thêm.
- Dùng `event_id` hoặc khóa phù hợp để consumer xử lý lại mà không tạo đơn/gửi thông báo trùng ngoài mong muốn.
- Theo dõi **queue lag**, tuổi bản ghi chờ, DLQ và tác vụ đối soát.
- Có cơ chế dừng nhận thêm việc khi không thể bảo đảm xử lý an toàn.
- Thiết kế **cách phục hồi sau khi bên nhận hoạt động lại**, không chỉ cách ghi queue.

Đừng đặt TTL queue ngắn tùy ý nếu giao dịch còn cần được xử lý sau gián đoạn; nhưng cũng đừng giữ event chứa PII không giới hạn chỉ vì chưa có công cụ replay.

### 11.4. Phân quyền và bảo vệ kênh khôi phục

Thông tin backup và khóa giải mã rất nhạy cảm. Người có quyền đọc dữ liệu hoạt động không nhất thiết cần quyền **tải toàn bộ backup**. Quyền xóa backup và quyền quản trị production nên được tách và giám sát theo chính sách để giảm nguy cơ phá hoại đồng thời.

Hạn chế tài khoản đặc quyền, giữ audit có thể sử dụng khi sự cố xảy ra và bảo vệ đường khôi phục độc lập ở mức phù hợp. Mục tiêu là đủ khả năng phục hồi **mà không tạo quyền truy cập dữ liệu quá rộng**.

### 11.5. Khả năng phục hồi phải được kiểm thử

Một kế hoạch chỉ trên giấy không chứng minh khả năng đáp ứng RTO/RPO. Bài kiểm tra nên bao gồm **thao tác khôi phục thật**, xác thực dữ liệu, khởi động dependencies, phục hồi kết nối và xử lý giao dịch tồn đọng. Đo thời gian theo từng công đoạn để thấy nút thắt ở đâu.

Không dùng bản sao production chứa dữ liệu cá nhân trong môi trường test theo mặc định; có thể kiểm thử quy trình với bộ dữ liệu tổng hợp đủ đại diện và có môi trường kiểm soát riêng khi cần thử tính đúng đắn của khôi phục thực tế.

## 12. Diễn tập khôi phục và xử lý dữ liệu đã xóa

Một bài diễn tập availability phải xét cả **sự nhất quán** và **quyền riêng tư** sau khi dịch vụ hoạt động trở lại.

```mermaid
sequenceDiagram
    participant SRE as SRE/Incident commander
    participant Owner as Data owner
    participant Backup as Backup/Restore
    participant DB as Restored database
    participant Events as Deletion/change ledger
    participant App as Application/API
    SRE->>Owner: Xác định tập dữ liệu, mục đích và điểm khôi phục
    SRE->>Backup: Kiểm tra bản sao, quyền và khóa
    Backup-->>DB: Phục hồi dữ liệu theo điểm đã chọn
    SRE->>Events: Lấy thay đổi/xóa sau điểm khôi phục
    Events-->>DB: Áp dụng lại thay đổi theo quy trình nhất quán
    Owner->>DB: Kiểm tra trạng thái và dữ liệu phải hạn chế/xóa
    SRE->>App: Kiểm thử truy cập, xử lý đơn và đối soát
    App-->>SRE: Kết quả kiểm thử và backlog còn lại
    SRE->>Owner: Ghi RTO/RPO thực tế và sai lệch cần sửa
```

Sơ đồ mang tính khái niệm; cơ chế **deletion/change ledger** hoặc tombstone phải được thiết kế trước, đủ tin cậy và bảo vệ theo nhu cầu. Không giữ vô hạn mọi chi tiết cá nhân trong ledger chỉ để tiện phục hồi. Khi xử lý dữ liệu phải giữ do nghĩa vụ áp dụng, phải phân biệt rõ **phần cần lưu** và **phần không còn được sử dụng**.

### Các bước xác minh sau restore

1. **Dữ liệu phục hồi có dùng được không?** Schema, index, phiên bản ứng dụng, mã hóa, khóa, quyền và dependency có tương thích?
2. **Có mất giao dịch hợp lệ không?** Đối chiếu đơn, payment/shipments hoặc dữ liệu nguồn tin cậy theo cơ chế hợp lệ.
3. **Có tái xuất hiện bản ghi phải xóa không?** Kiểm tra trạng thái xóa, thay đổi lựa chọn/đồng ý hoặc giới hạn truy cập sau điểm snapshot.
4. **Có tác vụ bị xử lý trùng không?** Kiểm tra retry/replay và idempotency.
5. **Các bản sao khác đã được đồng bộ chưa?** Cache, search index, warehouse, queue, đối tác và log vận hành.
6. **RTO/RPO và chất lượng có đạt không?** Tính đến thời gian kiểm thử, đối soát và đưa luồng nghiệp vụ trở lại an toàn.

Nếu bước phục hồi cần hành động pháp lý/quyền riêng tư riêng, ghi vấn đề và người phụ trách. **Không đưa dữ liệu phục hồi chưa được kiểm soát trở lại phục vụ chính thức chỉ để đạt một chỉ tiêu thời gian.**

## 13. Ví dụ lượng hóa tác động và phân biệt backlog với mất dữ liệu

Giả sử dịch vụ xử lý trung bình **100 yêu cầu tạo vận đơn mỗi phút**. Nếu API tạo vận đơn tạm ngừng **20 phút**, khối lượng công việc có thể bị ảnh hưởng khoảng **2.000 yêu cầu**, *nếu lưu lượng ổn định, không có fallback và tất cả yêu cầu đều phát sinh trong khoảng gián đoạn*.

Tuy nhiên, không được suy ra “mất 2.000 đơn” chỉ từ con số đó:

- Nếu request bị từ chối và client thử lại an toàn, đó có thể là **giao dịch bị chậm**, không phải dữ liệu bị mất.
- Nếu các yêu cầu đã được **xác nhận bền vững trong queue**, có thể cần xử lý backlog khi dịch vụ hoạt động lại.
- Nếu API trả thành công nhưng không lưu giao dịch bền vững, có thể có **mất dữ liệu thật**, cần đối chiếu.
- Nếu một phần request được tạo lại không có idempotency, có thể phát sinh **đơn trùng**, ảnh hưởng tính toàn vẹn.
- Nếu backlog vượt thời hạn giao hàng, tác động nghiệp vụ có thể cao hơn chỉ số thời gian outage.

Tương tự, **RPO 5 phút** không có nghĩa chắc chắn đã mất đúng 5 phút dữ liệu: đó là **giới hạn mục tiêu** cần kiểm chứng theo phương pháp khôi phục và tình huống thực tế.

Một mẫu ghi nhận tác động:

```yaml
incident_scenario: shipment_api_unavailable
asset: active_order_data
business_process: shipment_creation
failure_duration_observed: "20m"
incoming_rate_estimate: "100 requests/min"
estimated_affected_requests: 2000
confirmed_lost_records: "not_determined"
confirmed_backlog: "requires_queue_and_client_evidence"
impact_dimensions:
  - customer_delay
  - operations_backlog
  - reconciliation_work
rto_target: "Theo mục tiêu được phê duyệt"
rpo_target: "Theo mục tiêu được phê duyệt"
next_actions:
  - "Đối chiếu queue và đơn đã xác nhận"
  - "Kiểm tra retry/idempotency"
  - "Đo thời gian khôi phục thực tế"
```

Dùng các trường `not_determined` khi chưa có dữ liệu, tránh gộp số request bị ảnh hưởng thành số mất mát đã được xác nhận.

## 14. Ghi availability impact trong data inventory và data map

Kết quả BIA cần quay lại thiết kế dữ liệu để áp dụng được. Ngoài nhãn confidentiality và owner, hồ sơ có thể gắn thêm:

| Trường | Ý nghĩa |
| --- | --- |
| `data_asset_id` | Tập dữ liệu cụ thể, tránh đánh giá chung chung toàn server. |
| `business_processes` | Quy trình và hoạt động phụ thuộc dữ liệu. |
| `data_owner` / `technical_owner` | Người xác định tác động và người thực thi bảo vệ. |
| `availability_impact` | Mức tác động và lý do theo tiêu chí tổ chức. |
| `failure_scenarios` | Những kiểu thiếu sẵn sàng được đánh giá. |
| `dependency_map` | Cơ sở dữ liệu, network, auth, key, queue, đối tác và backup liên quan. |
| `rto_target`, `rpo_target` | Mục tiêu đề xuất/được duyệt cùng trạng thái. |
| `freshness_requirement` | Độ mới tối đa có thể chấp nhận ở bản sao/công cụ báo cáo. |
| `recovery_strategy` | Replica, snapshot, replay, manual fallback, đối soát. |
| `data_classification` | Nhãn nhạy cảm riêng; không suy trực tiếp từ availability. |
| `minimization_and_retention` | Dữ liệu nào cần giữ, ở đâu và trong bao lâu để phục hồi. |
| `validation_evidence` | Link diễn tập, kết quả restore, owner duyệt, ngày đánh giá. |

### Ví dụ metadata tích hợp

```yaml
asset_id: active_order_data
business_processes: [checkout, shipment_creation]
classification:
  confidentiality: "personal_and_internal"
  availability_impact: "HIGH"
impact_rationale: "Gián đoạn tạo vận đơn và điều phối kho"
data_owner: fulfillment_team
technical_owner: order_platform_team
availability:
  rto_target: "30m"
  rpo_target: "5m"
  approval_state: "proposed"
  critical_dependencies:
    - orders_db
    - identity
    - key_management
    - outbound_shipment_connectivity
recovery:
  strategy: "Replica + backup restore + event reconciliation"
  last_drill: "not_yet_verified"
minimization:
  shipment_payload: "Chỉ thông tin cần cho đơn vị vận chuyển"
  logs: "Chỉ metadata chẩn đoán; không ghi body mặc định"
retention:
  active_orders: "Theo nhu cầu giao dịch và chính sách"
  backups: "Theo vòng đời sao lưu được duyệt"
review_triggers:
  - new_data_copy
  - rto_rpo_change
  - schema_or_retention_change
  - recovery_test_failure
```

Bản YAML là **mẫu metadata thiết kế**, không phải cấu hình bảo vệ tự động. Các mục tiêu, nhãn và chiến lược phải được phê duyệt và đo lại theo hệ thống thực tế.

## 15. Đo lường và kiểm chứng sau triển khai

Không nên dựa vào một chỉ số “uptime của database” duy nhất. Đo theo nhu cầu người dùng và khả năng sử dụng dữ liệu:

| Chỉ số/SLI | Câu hỏi | Cách đo gợi ý |
| --- | --- | --- |
| **Tỷ lệ request hữu ích thành công** | Người dùng hợp lệ có hoàn tất thao tác cần dữ liệu không? | Số tác vụ thành công / số tác vụ hợp lệ trong kỳ, xác định rõ ngoại lệ. |
| **Latency phân vị** | Có đủ nhanh cho quy trình cần dữ liệu không? | p95/p99 theo API quan trọng, nhất là khi failover. |
| **Data freshness/replication lag** | Bản sao có đủ mới để sử dụng không? | Chênh thời gian cập nhật/nhận hoặc checkpoint theo pipeline. |
| **Queue age và backlog** | Dữ liệu đang chờ xử lý bao lâu? | Tuổi event cũ nhất, số message tồn, DLQ. |
| **Restore success** | Backup có thực sự phục hồi được không? | Tỷ lệ và chi tiết lần diễn tập thành công; kiểm tra tính sử dụng của dữ liệu. |
| **Actual recovery time** | Thực tế khôi phục có đạt mục tiêu không? | Đo từ mốc sự cố đến lúc tác vụ nghiệp vụ trở lại mức đã định. |
| **Actual recovery point** | Điểm dữ liệu được khôi phục cách sự cố bao xa? | So checkpoint và giao dịch bền vững đã xác minh. |
| **Data loss/duplicate count** | Có mất hay xử lý trùng giao dịch không? | Đối soát transaction IDs, nguồn độc lập và log phù hợp. |
| **Deletion reapplication after restore** | Dữ liệu từng phải xóa có bị khôi phục trái chính sách không? | Test tombstone, hạn chế sử dụng và dữ liệu ở index/cache. |
| **Recovery access audit** | Quyền restore và export có bị lạm dụng không? | Kiểm toán hoạt động đặc quyền và thay đổi quyền. |

**Lưu ý cách đo:** một yêu cầu không thành công vì input sai không phải sự cố availability; một API trả HTTP 200 nhưng trả trạng thái đã lỗi thời cũng có thể **không đạt yêu cầu nghiệp vụ**. Định nghĩa SLI phải phản ánh kết quả thực, không chỉ số HTTP hoặc trạng thái process.

Các chỉ số cần có ngưỡng, owner, nguồn đo và quy trình ứng phó. SLO cao không giải quyết được việc **không thể phục hồi đúng dữ liệu** khi xảy ra lỗi logic; vì vậy phải kết hợp đo khả dụng và diễn tập phục hồi.

## 16. Các anti-pattern cần tránh

**“Dữ liệu Public thì availability impact thấp.”** Không đúng. Trang công khai chứa hướng dẫn an toàn, tài liệu cập nhật sự cố hoặc dịch vụ phục vụ hàng triệu người có thể cần mức sẵn sàng cao.

**“Dữ liệu bí mật thì RTO luôn ngắn nhất.”** Confidentiality và availability là hai chiều khác nhau. Hồ sơ rất nhạy cảm lưu trong archive có thể cần bảo vệ quyền mạnh hơn nhưng không phải truy xuất trong giây, nếu không có nghĩa vụ khác.

**“Có replica tức là an toàn trước xóa nhầm.”** Replication thường sao chép cả lỗi logic. Cần backup/khả năng point-in-time restore và quy trình đối soát.

**“Backup hoàn thành là phục hồi được.”** Chưa chứng minh được tính đọc được, đủ khóa/schema, tương thích ứng dụng, thời gian restore và xử lý backlog. Phải thử.

**“Để phục hồi nhanh, hãy giữ mọi dữ liệu mãi mãi.”** Vi phạm mục tiêu minimization/retention, tăng bản sao PII và chi phí. Phải giữ **đủ dữ liệu có căn cứ** cho mục tiêu phục hồi, không phải toàn bộ dữ liệu mãi mãi.

**“RTO 30 phút nghĩa là mọi sự cố sẽ hết trong 30 phút.”** RTO là **mục tiêu**, không tự tạo cam kết thực tế. Độ bao phủ và sai số cần được nêu trong kịch bản đo.

**“Khôi phục backup xong thì phục vụ ngay.”** Có thể phát lại dữ liệu đã bị xóa, lặp giao dịch hoặc không tương thích schema. Cần kiểm tra, đối soát và áp dụng lại trạng thái xóa/quyền theo thiết kế.

**“Log chỉ dùng cho debug, không liên quan availability.”** Thiếu metadata giám sát và audit có thể kéo dài thời gian xử lý sự cố; nhưng ghi toàn bộ PII để dễ debug lại mở rộng rủi ro. Cần log tối thiểu nhưng đủ cho chẩn đoán.

**“Đã có mục tiêu availability thì phải replicate tới bất kỳ vùng nào.”** Phạm vi vị trí lưu, bảo vệ dữ liệu cá nhân, chia sẻ xuyên biên giới và quyền quản trị vẫn phải được xem xét theo chính sách/pháp luật áp dụng.

## 17. Checklist đánh giá availability impact trước khi phê duyệt thiết kế

- [ ] Đã xác định chính xác **tài sản dữ liệu**, chủ sở hữu và quy trình sử dụng.
- [ ] Đã mô tả các kịch bản thiếu sẵn sàng: outage, lỗi quyền/khóa, xóa nhầm, corruption, lag và restore thất bại.
- [ ] Đã đánh giá tác động theo **thời gian, quy mô, người dùng, tài chính, nghĩa vụ và khả năng vận hành tạm**.
- [ ] Nhãn **availability impact** được xác định riêng với confidentiality/integrity.
- [ ] Có mục tiêu **RTO, RPO và độ mới dữ liệu** với người phê duyệt và trạng thái rõ ràng.
- [ ] Có bản đồ phụ thuộc gồm DB, queue, identity, key management, mạng, đối tác, log, backup.
- [ ] Đã chọn phương án dự phòng phục hồi và thử tính phù hợp với từng kiểu lỗi.
- [ ] Đã đánh giá tối thiểu hóa dữ liệu, bảo đảm không bỏ nhầm thông tin cần cho giao dịch/restore.
- [ ] Mọi replica, snapshot, archive, log, cache, DLQ và bản sao test đều có owner, nhãn, quyền, retention và đường xóa.
- [ ] Có kế hoạch khôi phục không tái tạo trái chính sách dữ liệu đã xóa hoặc thay đổi lựa chọn.
- [ ] Đã thử restore, kiểm tra dữ liệu và đo RTO/RPO thực tế; chưa thử phải ghi rõ “chưa xác minh”.
- [ ] Có KPI/SLI phù hợp người dùng và hành động khi vượt ngưỡng.
- [ ] Có cơ chế review lại khi thay đổi schema, nguồn, luồng, nhu cầu nghiệp vụ, retention, hạ tầng hoặc nhà cung cấp.

## 18. Bài tập thực hành: phân loại và chọn biện pháp phục hồi

**Tình huống:** hệ thống bán hàng có bốn tập dữ liệu:

1. **Catalog Public**: tên sản phẩm, giá đang công bố và mô tả; website dùng để nhận đơn.
2. **Đơn đang xử lý**: trạng thái đơn, địa chỉ giao nhận, thanh toán đã xác nhận.
3. **Báo cáo tổng hợp theo quý**: số đơn theo tháng, có thể tái tính từ giao dịch còn đủ căn cứ lưu.
4. **Backup và khóa giải mã**: phục vụ khôi phục dữ liệu giao dịch khi sự cố.

Hạ tầng có một read replica, backup mỗi ngày, queue event trạng thái đơn và log vận hành. Nhóm sản phẩm đề xuất **cùng một mức availability**, giữ toàn bộ payload của các event trong backup vô hạn và cho phép staging khôi phục production để thử nghiệm.

**Yêu cầu:**

1. Xếp mức availability impact **theo tiêu chí tự định nghĩa**, nêu lý do và thời điểm nghiệp vụ nào làm mức độ thay đổi. Phân biệt rõ nhãn confidentiality.
2. Chỉ ra những tình huống replica **không giải quyết** và tình huống backup có thể hỗ trợ.
3. Đề xuất dữ liệu tối thiểu cần giữ trong event trạng thái và thông tin cần để replay/đối soát.
4. Thiết kế RTO/RPO dạng **mục tiêu đề xuất** cho ít nhất một quy trình; nêu bằng chứng cần thu để chấp nhận mục tiêu.
5. Thiết kế kế hoạch kiểm thử restore không đưa dữ liệu cá nhân thật sang staging theo mặc định.
6. Giải thích cách xử lý bản ghi đã xóa trước lúc backup cũ được phục hồi.

### Gợi ý lời giải

- Catalog Public có confidentiality impact thấp nhưng availability impact có thể cao trong giờ bán hàng. Đơn đang xử lý thường cần khả dụng cao vào ca giao nhận và có tính nhạy cảm. Báo cáo quý có thể phục hồi chậm hơn nếu vẫn tái tính được và chưa đến hạn. Backup và khóa giải mã là **dependency thiết yếu**; mất khả năng dùng chúng có thể làm hoạt động phục hồi thất bại.
- Read replica không tự bảo vệ trước xóa nhầm đã được nhân bản, mã hóa phá hoại lan rộng hoặc lỗi logic ứng dụng. Backup cần được giữ độc lập, bảo vệ và kiểm thử khôi phục.
- Event trạng thái có thể gồm `event_id`, `order_id`, trạng thái, thời điểm và version/thứ tự nếu cần để xử lý lại; **không cần** mặc định kèm tên, số điện thoại, địa chỉ trong mọi event. Consumer cần dữ liệu chi tiết nên qua API có kiểm soát.
- RTO/RPO phải dựa trên BIA và được thử bằng kịch bản đủ tương đồng; đo thời gian phục hồi API, backlog, điểm dữ liệu và độ nhất quán, không chỉ thời gian máy chủ khởi động.
- Test thông thường dùng synthetic data; trường hợp thật sự cần kiểm tra điều kiện đặc thù với dữ liệu thật phải qua quy trình kiểm soát, hạn chế bản ghi/trường và thời hạn.
- Sau restore, dùng nguồn sự kiện thay đổi/xóa tin cậy hoặc quy trình tương đương để áp dụng lại trạng thái theo chính sách, đối soát dữ liệu nguồn và chỉ đưa hệ thống trở lại hoạt động sau kiểm tra.

**Tiêu chí tự đánh giá:** bài làm phải giải thích được tại sao **mức nhạy cảm khác mức tác động khi không sẵn sàng**, vì sao **replica khác backup**, và cách **minimization + retention + restore** cùng tồn tại mà không làm mất dữ liệu có nhu cầu hợp lệ hoặc tái xuất hiện dữ liệu đã phải xóa.

**Kết luận:** Availability impact là tác động khi người hoặc hệ thống được phép **không thể sử dụng dữ liệu cần thiết đúng thời điểm**. Đánh giá đúng đòi hỏi nhìn theo nghiệp vụ, phụ thuộc, thời gian và khả năng khôi phục; dùng kết quả để chọn mục tiêu và kiểm soát. Với dữ liệu đã được phân loại và kiểm kê đầy đủ, tổ chức có thể xây dựng khả năng sẵn sàng **mà vẫn giữ đúng nguyên tắc tối thiểu hóa, bảo vệ bản sao và vòng đời dữ liệu**.

