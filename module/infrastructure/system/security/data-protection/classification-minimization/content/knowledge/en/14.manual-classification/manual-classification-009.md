# Label correction — Hiệu chỉnh nhãn phân loại dữ liệu bằng quy trình thủ công

## 1. Label correction là gì?

**Label correction** là việc **xem xét và sửa nhãn phân loại đang được gán cho dữ liệu** khi có bằng chứng rằng nhãn đó sai, không đầy đủ hoặc không còn phù hợp với nội dung và ngữ cảnh xử lý hiện tại. Trong chương **Phân loại thủ công**, thao tác hiệu chỉnh phải có **người chịu trách nhiệm, tiêu chí phân loại, bằng chứng, quyền phê duyệt và dấu vết thay đổi**; không chỉ đơn giản là sửa một giá trị từ `Internal` sang `Confidential` trong bảng metadata.

Ví dụ: một hệ thống DLP tự động gắn nhãn `Internal` cho cột `customer_ref` vì các giá trị trông như mã ngẫu nhiên. Khi data owner kiểm tra và xác nhận cột này có thể nối trực tiếp với hồ sơ khách hàng và lịch sử giao dịch, nhãn cần được xem xét lại, chẳng hạn thành `Confidential` hoặc mức bảo vệ phù hợp hơn theo chính sách. Nếu nhãn ở catalog thay đổi nhưng bản xuất, báo cáo, quyền đọc và các bản sao không đổi, **công việc hiệu chỉnh chưa hoàn tất**.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, label correction góp phần bảo đảm:

- **Classification** phản ánh đúng ý nghĩa dữ liệu và tác động nếu bị tiết lộ hoặc sử dụng sai.
- **Purpose limitation** vẫn có hiệu lực sau khi nhãn thay đổi; nhãn mới không tự tạo quyền xử lý mới.
- **Minimization** được duy trì tại nguồn, ETL, API, log, bản sao, dữ liệu kiểm thử và bên nhận.
- **Masking, quyền truy cập và chia sẻ** được rà soát khi mức nhạy cảm cao hơn hoặc thấp hơn trước.
- **Retention, deletion và lineage** giúp tìm các bản sao chịu ảnh hưởng bởi thay đổi nhãn.

### Kết quả học tập

Sau bài học, người học có thể:

1. Nhận diện lỗi phân loại do người, rule/regex, mô hình, metadata hoặc thay đổi ngữ cảnh.
2. Phân biệt **sửa nhãn sai**, **nâng nhãn**, **hạ nhãn** và **thay đổi ngoại lệ quyền truy cập**.
3. Thiết kế workflow hiệu chỉnh thủ công có kiểm tra quyền, đối chiếu tiêu chí, chứng cứ và phê duyệt.
4. Xử lý nhãn không chắc chắn hoặc bất đồng giữa data owner, security và người vận hành.
5. Ghi nhật ký thay đổi, phiên bản chính sách và lý do để có thể kiểm toán.
6. Lan truyền việc sửa nhãn tới dữ liệu phái sinh, môi trường lưu, log, backup, vendor và pipeline.
7. Viết kế hoạch khắc phục khi nhãn cũ quá thấp đã dẫn tới cấp quyền hoặc chia sẻ vượt phạm vi.
8. Thiết kế test và chỉ số để cải thiện bộ phân loại tự động từ phản hồi đã được xác nhận.

## 2. Vì sao cần label correction khi đã có phân loại tự động?

Phân loại tự động thường bắt đầu từ regex, detector cấu trúc, rule theo tên cột, metadata, mô hình ngôn ngữ hoặc thuật toán máy học. Những phương pháp này hữu ích cho việc mở rộng quy mô, nhưng không thể hiểu chắc chắn mọi trường hợp.

| Nguồn lỗi | Ví dụ | Vì sao cần người xem xét |
|---|---|---|
| **False negative** | Detector không nhận ra đoạn chat tiết lộ một điều khoản hợp đồng mật | Nội dung nhạy cảm không có format cố định |
| **False positive** | Một chuỗi 12 chữ số trong tài liệu hướng dẫn bị nhận nhầm là định danh cá nhân | Khớp cú pháp không chứng minh ý nghĩa |
| **Tên trường gây hiểu nhầm** | `customer_token` được gắn Internal nhưng token truy về hồ sơ cá nhân | Phải hiểu cơ chế tra cứu và quyền liên kết |
| **Schema thay đổi** | Bảng phân tích thêm cột số điện thoại mà policy chưa cập nhật | Metadata cũ không còn phản ánh dữ liệu mới |
| **JOIN / suy luận mới** | Hai bảng riêng lẻ được nối thành tập dữ liệu có danh tính và lịch sử mua | Rủi ro của đầu ra khác nguồn riêng lẻ |
| **Nhãn nguồn đã lỗi thời** | Hợp đồng chuyển sang trạng thái được công bố hợp lệ, nhưng vẫn mang nhãn cũ | Cần xác minh phạm vi thực sự được phép công khai |
| **Thiếu context** | Chuỗi `ORD-1042` trong tài liệu mẫu và trong hồ sơ khách hàng bị gắn giống nhau | Mã có thể tra ra thông tin thật trong một ngữ cảnh |
| **Hệ thống nhận mất metadata** | CSV export không còn thông tin label và mục đích | Dữ liệu đích dễ bị dùng theo mặc định quá rộng |
| **Quy định hoặc chính sách đổi** | Tổ chức cập nhật tiêu chí xếp loại dữ liệu | Cần rà soát nhãn dựa trên phiên bản quy tắc mới |
| **Báo cáo từ người dùng** | Nhân viên thấy log chứa secret nhưng được gắn `Internal` | Cần cơ chế tiếp nhận và khắc phục nhanh |

**Hiệu chỉnh thủ công không phải sự phủ nhận automation.** Một thiết kế trưởng thành dùng detector để phát hiện và đưa ra bằng chứng, còn người có thẩm quyền xử lý tình huống khó, xem xét tác động và xác nhận việc thay đổi chính sách.

Ngược lại, không thể tin rằng cứ có người duyệt là nhãn đúng: người rà soát cũng có thể thiếu ngữ cảnh, bị áp lực thời gian hoặc không có quyền nhìn toàn bộ dữ liệu. Quy trình cần **phân vai, dữ liệu chứng minh, đối chiếu chéo khi rủi ro cao và lịch sử kiểm toán**.

## 3. Phân biệt bốn thao tác thường bị nhầm lẫn

| Thao tác | Mục tiêu | Ví dụ | Điểm kiểm soát |
|---|---|---|---|
| **Correction — sửa lỗi** | Chỉnh nhãn vốn được gán sai theo tiêu chí áp dụng | Một file chứa thông tin định danh bị gắn Internal, cần Restricted | Căn cứ bằng chứng và phạm vi bản sao bị ảnh hưởng |
| **Reclassification — phân loại lại** | Đánh giá nhãn khi nội dung hoặc ngữ cảnh thay đổi | Dataset sau JOIN có khả năng nhận diện cao hơn | Đánh giá đầu ra và lineage; cập nhật quyền |
| **Declassification — hạ mức bảo vệ** | Giảm mức sau khi có đủ căn cứ và được duyệt | Báo cáo đã tổng hợp đủ an toàn, không còn dữ liệu nhận diện theo đánh giá | Chứng minh giảm nhạy cảm; kiểm tra rủi ro suy luận |
| **Access exception — ngoại lệ truy cập** | Cấp quyền tạm thời cho một actor hoặc use case | Điều tra viên được xem một file Restricted trong thời gian giới hạn | Không đổi nhãn file; tách quy trình exception |

Ví dụ: một manager yêu cầu đổi `Restricted` thành `Internal` chỉ để nhóm BI dễ truy cập. Đó **không phải lý do đủ để hiệu chỉnh nhãn**. Nếu dữ liệu vẫn nhạy cảm, lựa chọn đúng có thể là một báo cáo đã giảm trường, quyền đặc thù có điều kiện hoặc quyết định không chia sẻ.

### 3.1. Nâng nhãn và hạ nhãn không có rủi ro đối xứng

**Nâng nhãn** (`Internal → Confidential` hoặc `Confidential → Restricted`) thường cần thực thi nhanh để giảm nguy cơ tiếp tục tiết lộ. Có thể áp **biện pháp bảo vệ tạm thời** trước khi hồ sơ được hoàn thiện, theo quy trình sự cố và quyền khẩn cấp của tổ chức.

**Hạ nhãn** (`Restricted → Confidential` hoặc `Confidential → Internal`) có thể mở rộng người nhận và quyền sử dụng. Vì vậy thường cần **bằng chứng mạnh hơn, người phê duyệt được ủy quyền và kiểm tra kỹ đầu ra** trước khi thay đổi quyền.

Không đồng nhất “nâng nhãn khẩn cấp” với “khẳng định đã xảy ra vi phạm dữ liệu”: trạng thái phát hiện sai nhãn và trạng thái điều tra sự cố cần được ghi riêng.

## 4. Đơn vị dữ liệu nào được sửa nhãn?

Một quyết định label correction phải xác định chính xác **đối tượng** chứ không chỉ tên bảng.

| Đơn vị | Ví dụ | Cần lưu ý |
|---|---|---|
| **Hệ thống/kho lưu** | Bucket lưu attachment | Mức bảo vệ mặc định phải đủ cho dữ liệu nhạy cảm nhất |
| **Dataset/bảng** | `commerce.orders` | Có thể chứa trường khác nhau về mức độ |
| **Cột/trường** | `customers.phone` | Hữu ích để masking, projection, hợp đồng dữ liệu |
| **Dòng/bản ghi** | Nhóm bản ghi thuộc một vụ việc hoặc tenant | Phân quyền dòng có thể phức tạp và phải kiểm thử |
| **Document/file** | Báo cáo PDF, CSV, ảnh hóa đơn | Metadata có thể mất khi tải xuống hoặc chuyển định dạng |
| **Tin nhắn/span** | Một câu chat có secret | Thread có thể cần bảo vệ theo tin nhạy cảm nhất |
| **Kết quả truy vấn/JOIN** | Hồ sơ khách hàng đã kết hợp | Đánh giá lại suy luận và khả năng nối định danh |
| **Tập dẫn xuất** | Bản tóm tắt, embedding, model artifact | Không mặc định nhãn thấp hơn chỉ vì dạng biểu diễn khác |

Quy tắc chung: **sửa ở độ chi tiết phù hợp với nơi rủi ro tồn tại**, rồi xác định mức bảo vệ hiệu lực của vùng chứa. Nếu một file có đoạn Restricted nhưng hệ thống chỉ cấp quyền đọc ở cấp file, toàn bộ file phải được bảo vệ phù hợp, trừ khi có công nghệ tách quyền được kiểm chứng.

Một thay đổi nhãn cho `customers.email` không tự thay đổi chính sách cho `orders.order_total`; nhưng một pipeline đã xuất email cùng doanh thu phải được xem xét.

## 5. Tiêu chí quyết định nhãn đúng

Một hệ thống minh họa có bốn mức:

~~~text
Public < Internal < Confidential < Restricted
~~~

Thứ tự này thể hiện **mức bảo vệ tăng dần** trong chính sách ví dụ, không phải chuẩn pháp lý chung.

| Mức | Nội dung điển hình | Câu hỏi khi hiệu chỉnh |
|---|---|---|
| **Public** | Dữ liệu đã được phê duyệt công bố | Có thật sự được công bố hợp lệ, hay chỉ xuất hiện trên một kênh chưa kiểm soát? |
| **Internal** | Thông tin nội bộ thông thường | Nếu người ngoài nhận được, tác động bảo mật hoặc uy tín có đáng kể không? |
| **Confidential** | Điều khoản thương mại, dữ liệu giao dịch chi tiết, định danh gián tiếp | Có khả năng nối với người cụ thể, ràng buộc đối tác hoặc nguy cơ kinh doanh đáng kể? |
| **Restricted** | Dữ liệu có tác động rất cao, bí mật xác thực, thông tin liên hệ/định danh cần bảo vệ đặc biệt theo chính sách | Có hậu quả nghiêm trọng, quyền xử lý đặc biệt hoặc nghĩa vụ bảo vệ cao hơn? |

Khi rà soát, đánh giá đồng thời:

1. **Nội dung thực tế:** dữ liệu là gì, có mô tả bằng ngôn ngữ tự do hoặc attachment không?
2. **Ý nghĩa nghiệp vụ:** mã nào có khả năng tra cứu, làm bằng chứng hoặc kích hoạt giao dịch?
3. **Khả năng liên kết:** dữ liệu có thể JOIN với nguồn khác, truy ngược, suy ra cá nhân?
4. **Tác động:** hậu quả khi đọc, sửa, tiết lộ hoặc sử dụng sai.
5. **Ngữ cảnh thu thập:** dữ liệu được cung cấp để làm gì, kỳ vọng về chia sẻ là gì?
6. **Nguồn và người nhận:** ai có quyền thực sự, có nhà cung cấp/bên nhận tiếp không?
7. **Đầu ra:** masking, tổng hợp, hashing hoặc mã hóa có làm thay đổi mức rủi ro thực tế?
8. **Chính sách và nghĩa vụ:** yêu cầu cụ thể áp dụng theo lĩnh vực, hợp đồng, địa phương.

**Không dùng tên trường, số lượng bản ghi hoặc việc dữ liệu “đã mã hóa” làm tiêu chí duy nhất.** Encryption bảo vệ đường xử lý/lưu nhưng không loại bỏ bản chất nhạy cảm nếu có thể giải mã.

## 6. Khi nào mở yêu cầu label correction?

Các tín hiệu thường kích hoạt yêu cầu:

- Một nhân viên phát hiện nhãn chưa tương xứng với dữ liệu nhìn thấy.
- DLP/regex hoặc model đưa ra kết quả xung đột với nhãn trong catalog.
- Một data owner rà soát thấy source đã thay đổi schema.
- Có sự cố hoặc near-miss do gửi nhầm dữ liệu đến người nhận.
- Báo cáo audit phát hiện quyền quá rộng cho dataset được gắn nhãn thấp.
- Tập phái sinh hoặc JOIN tạo ra thông tin có thể nhận diện.
- Một bản export làm mất metadata nhãn hoặc data map chưa ghi đích.
- Quy định, hợp đồng hoặc tiêu chí phân loại của tổ chức thay đổi.
- Tập dữ liệu đã biến đổi và chủ sở hữu đề nghị xem xét **hạ nhãn**.
- Một chủ thể hoặc đối tác gửi yêu cầu liên quan đến xử lý, chia sẻ hoặc xóa.

### 6.1. Một yêu cầu phải nêu được gì?

Hồ sơ khởi tạo tối thiểu:

| Trường | Mô tả |
|---|---|
| `request_id` | Mã yêu cầu, không chứa dữ liệu nhạy cảm |
| `asset_ref` | Đường dẫn hoặc ID của tài sản/trường cần sửa |
| `current_label` | Nhãn hiệu lực đang ghi trong catalog |
| `proposed_label` | Nhãn đề nghị, có thể là `needs_review` khi chưa đủ thông tin |
| `reason_category` | False positive, false negative, schema change, join inference, policy update… |
| `description` | Giải thích vì sao nhãn cũ có thể sai, không chép raw secret |
| `evidence_refs` | Tham chiếu đến chứng cứ nằm trong vùng được bảo vệ |
| `requester` | Người yêu cầu và vai trò |
| `data_owner` | Đơn vị sở hữu và người phối hợp |
| `risk_level` | Rủi ro nếu tiếp tục dùng nhãn cũ |
| `affected_flows` | Những luồng downstream đã biết |
| `status` | Trạng thái đang xử lý của yêu cầu |
| `timestamps` | Thời điểm yêu cầu, đánh giá, quyết định và áp dụng |

Không để người đề nghị sửa nhãn tự cấp quyền cho mình bằng cách nhập `proposed_label: public`. **Đề xuất** và **quyết định** là hai đối tượng khác nhau.

## 7. Workflow hiệu chỉnh thủ công có phê duyệt

### Bước 1 — Tiếp nhận, xác thực và phân loại ưu tiên

Xác định requester, asset và lý do. Chỉ cho phép người được phân quyền xem dữ liệu thật, kể cả khi họ là người báo lỗi. Gắn mức ưu tiên dựa trên hậu quả nếu nhãn cũ bị dùng tiếp.

Nếu nghi dữ liệu Restricted đang nằm ở bucket công khai, cần áp **biện pháp chặn truy cập và xử lý sự cố theo quy trình** ngay khi có căn cứ phù hợp; không chờ cuộc họp duyệt nhãn mới.

### Bước 2 — Thu thập bằng chứng tối thiểu

Sử dụng dữ liệu mẫu được phép, schema, lineage, catalog và ngữ cảnh nghiệp vụ. Khi có thể, tránh nhân bản dữ liệu nhạy cảm vào ticket hoặc email. Chứng cứ có thể là:

- Tên dataset và schema version.
- Nhãn nguồn và rule/model version đã phát sinh nhãn.
- Loại thông tin phát hiện, ví dụ `personal_contact` hoặc `contract_terms`.
- Kết quả validator/ngữ cảnh mà không lưu match nguyên văn.
- Chính sách hoặc hợp đồng liên quan.
- Danh sách luồng đang nhận dữ liệu.

Khi cần xem bản rõ để kết luận, dùng giao diện hạn quyền, truy cập theo phiên có audit và tránh ghi nguyên nội dung vào hồ sơ công khai.

### Bước 3 — So sánh theo chính sách và bối cảnh

Reviewer đánh giá nội dung/khả năng liên kết, mục đích, người nhận và tác động. Nếu dữ liệu đang ở dạng đã biến đổi, phải xét **khả năng tái nhận dạng**, nhóm nhỏ và dữ liệu gốc/bảng tra cứu có tồn tại không.

### Bước 4 — Đánh giá hậu quả khi sửa

Trước khi phê duyệt, lập danh sách:

- Những dataset/phái sinh/luồng nào bị ảnh hưởng?
- Có người dùng nào sẽ **mất quyền hợp lệ** hoặc được **mở thêm quyền**?
- Có báo cáo/API/BI/ETL nào từng tiết lộ dữ liệu quá phạm vi do nhãn cũ?
- Data contract, masking, logging và DLP phải đổi ra sao?
- Mục đích, bên nhận và retention có cần một quy trình review riêng?
- Có công cụ nào không hiểu nhãn mới hoặc sẽ tự hạ nhãn lần sau?

### Bước 5 — Quyết định bởi người có thẩm quyền

Quyết định nên có các kết quả:

| Trạng thái | Ý nghĩa |
|---|---|
| `approved` | Đủ chứng cứ, sửa nhãn theo đúng phạm vi |
| `approved_with_conditions` | Chấp thuận sau khi hoàn tất điều kiện; chưa mở quyền cho đến khi đạt |
| `needs_evidence` | Chưa đủ thông tin, bảo vệ thận trọng trong khi thu thập |
| `escalated` | Chuyển data owner/security/privacy/legal hoặc cấp có thẩm quyền cao hơn |
| `rejected` | Không đủ căn cứ sửa nhãn; lưu lý do để truy vết |
| `superseded` | Yêu cầu đã được thay thế bởi quyết định mới hơn có dẫn chiếu |

Với thay đổi giảm mức bảo vệ, thường cần **phê duyệt tách biệt** với người đề nghị. Hình thức “hai người duyệt” tùy chính sách và độ nhạy cảm, không phải quy tắc bắt buộc cho mọi asset.

### Bước 6 — Ghi phiên bản và cập nhật nguồn chân lý

Cập nhật nơi quản lý nhãn được tổ chức công nhận (**source of truth**), tăng version và ghi quyết định. Không sửa/xóa lịch sử khiến audit không còn biết trước đây dữ liệu mang nhãn gì.

### Bước 7 — Lan truyền thay đổi và thực thi kiểm soát

Cập nhật catalog, metadata đích, quyền, view, DLP, masking, API, ETL, data contract, export và các hệ thống downstream liên quan. Đánh giá lại retention và quyền chia sẻ nếu mục đích/người nhận thay đổi.

### Bước 8 — Xác minh, đóng yêu cầu và theo dõi

Kiểm tra cả **metadata** và **enforcement**. Nếu một kho chưa thể sửa nhãn, ghi rõ tình trạng chưa hoàn tất, owner và biện pháp hạn chế tạm thời. Một yêu cầu không được đánh dấu “applied everywhere” chỉ vì catalog nguồn đã thay đổi.

~~~mermaid
flowchart TD
    A["Phát hiện nhãn nghi sai"] --> B["Tạo request<br/>xác thực + phạm vi"]
    B --> C["Thu thập evidence tối thiểu<br/>lineage + context"]
    C --> D{"Có rủi ro phơi lộ<br/>khẩn cấp?"}
    D -->|"Có"| E["Containment tạm thời<br/>theo quy trình"]
    D -->|"Không"| F["Đánh giá theo policy"]
    E --> F
    F --> G{"Quyết định reviewer"}
    G -->|"Cần chứng cứ"| H["needs_evidence<br/>giữ bảo vệ thận trọng"]
    G -->|"Từ chối"| I["Rejected + lý do"]
    G -->|"Duyệt / có điều kiện"| J["Versioned label decision"]
    J --> K["Update registry + lineage<br/>enforcement tại downstream"]
    K --> L{"Đã kiểm chứng?"}
    L -->|"Chưa"| M["Theo dõi phần còn tồn<br/>không đóng hoàn tất"]
    L -->|"Rồi"| N["Closed + audit evidence"]
~~~

## 8. Quyền và vai trò trong manual label correction

| Vai trò | Trách nhiệm phù hợp |
|---|---|
| **Requester** | Báo nghi vấn, nêu asset và bằng chứng ban đầu; không tự quyết quyền của mình |
| **Data owner** | Xác nhận ý nghĩa nghiệp vụ, mục đích, người nhận và nhãn mong muốn |
| **Data steward** | Duy trì taxonomy, data catalog, lineage và hồ sơ đánh giá |
| **Security reviewer** | Xem tác động bảo mật, phân quyền, masking, khả năng lộ và biện pháp tạm |
| **Privacy/compliance** | Xem điều kiện xử lý, bảo vệ chủ thể, nghĩa vụ và thay đổi phạm vi theo bối cảnh |
| **System/DB/platform owner** | Áp nhãn, sửa ACL, ETL/CI và bằng chứng thực thi |
| **Approver được ủy quyền** | Phê duyệt mức nhãn/ngoại lệ trong thẩm quyền, nêu lý do |
| **Auditor** | Kiểm tra dấu vết và sự tách biệt trách nhiệm; không nhất thiết cần xem dữ liệu thô |

Tùy tổ chức, một người có thể giữ nhiều vai trò. Điều quan trọng là **quyền truy cập, quyền sửa metadata, quyền duyệt hạ nhãn và quyền bật chia sẻ** không bị gộp vô điều kiện trong một tài khoản.

### 8.1. Quy tắc phê duyệt theo hướng thay đổi

| Hướng thay đổi | Rủi ro chính | Biện pháp nên xem xét |
|---|---|---|
| Nâng nhãn | Bản sao cũ vẫn có quyền rộng, làm gián đoạn luồng nếu chặn ngay | Bảo vệ tạm thời, tìm downstream và kế hoạch cập nhật |
| Hạ nhãn | Mở rộng người nhận và sử dụng dữ liệu không còn được bảo vệ | Đánh giá nội dung/khả năng suy luận, phê duyệt độc lập và test quyền |
| Đổi category/tag | Chuyển sai luồng retention hoặc DLP | Kiểm tra mapping category → policy |
| Chuyển `unknown` sang nhãn xác định | Quyết định trên bằng chứng chưa đầy đủ | Kiểm tra nguồn chứng cứ, confidence và reviewer |
| Chỉnh nhãn vì thay policy | Ảnh hưởng diện rộng tới asset theo nhiều phiên bản | Migration plan, có rollback và đối chiếu |

## 9. Hồ sơ request và decision minh họa

Hồ sơ sau dùng **dữ liệu giả định**, không phải cấu hình tiêu chuẩn của một hệ thống cụ thể.

~~~yaml
correction_id: label-fix-2026-014
asset:
  id: analytics.customer_activity
  field: customer_ref
  source_classification: internal
  current_effective_label: internal
request:
  requested_by: data-steward
  reason_code: indirect_identifier_misclassified
  proposed_label: confidential
  description: >
    Customer reference can be joined with authorized customer records
    to reveal purchase activity for an identifiable account.
  evidence_refs:
    - protected-review/label-fix-2026-014/lineage
    - protected-review/label-fix-2026-014/authorization-test
assessment:
  business_context_confirmed: true
  linkability_risk: confirmed
  affected_assets:
    - analytics.customer_activity
    - analytics.customer_activity_export
    - analytics.customer_lookup_view
  purpose_review: unchanged_but_verified
  recipient_review: required
  retention_review: required
decision:
  status: approved_with_conditions
  approved_label: confidential
  approver_role: data-owner
  independent_security_review: completed
  conditions:
    - restrict_existing_warehouse_access
    - verify_export_recipients
    - update_downstream_data_contracts
execution:
  label_policy_version: classification-v4
  label_version_before: 3
  label_version_after: 4
  registry_updated: true
  downstream_verified: false
  access_policy_verified: false
  closure_status: remediation_in_progress
~~~

**Lưu ý:** `approved_with_conditions` không có nghĩa mọi quyền đã được cập nhật. `closure_status: remediation_in_progress` là trạng thái đúng khi vẫn còn bước phải thực hiện; không phát hành xác nhận hoàn tất sớm.

Một hồ sơ thực tế nên có `created_at`, `reviewed_at`, `effective_at`, ID quyết định, chữ ký/audit, thời điểm hoàn thành từng điều kiện, trạng thái từ chối và version của taxonomy. Không lưu raw dữ liệu cá nhân hoặc secret trong mô tả/yêu cầu nếu tham chiếu chứng cứ bảo vệ đã đủ.

## 10. Quy tắc metadata và lịch sử thay đổi

Thay đổi nhãn cần **được định danh phiên bản và có nguồn gốc**. Có thể lưu hai lớp:

- **Current effective label:** trạng thái đang có hiệu lực dùng bởi API/ETL/policy engine.
- **Immutable correction history:** sự kiện ai đề nghị, lý do, evidence, phê duyệt, giá trị trước/sau và phạm vi áp dụng.

Ví dụ bảng logic:

~~~text
data_label_registry(
    asset_id,
    scope_type,             -- dataset / column / record / object
    scope_key,
    effective_label,
    policy_version,
    label_version,
    reviewed_at
)

data_label_corrections(
    correction_id,
    asset_id,
    scope_type,
    scope_key,
    old_label,
    proposed_label,
    approved_label,
    reason_code,
    evidence_refs,
    requested_by,
    approved_by,
    decision_status,
    created_at,
    decided_at,
    applied_at
)

label_propagation_jobs(
    correction_id,
    destination_asset,
    apply_status,
    verify_status,
    last_attempt_at
)
~~~

Đây là mô hình tham khảo, không phải DDL triển khai trực tiếp. Cần xác định cách bảo vệ ID bản ghi, tham chiếu chứng cứ và audit lịch sử theo chính sách; không để bảng lịch sử trở thành nguồn rò rỉ mới.

### 10.1. Chống cập nhật đồng thời gây ghi đè

Nếu hai reviewer cùng sửa một asset, yêu cầu **optimistic concurrency** hoặc cơ chế khóa phù hợp:

~~~text
function approveCorrection(request, reviewer):
    requireAuthorizedReviewer(reviewer, request.asset, request.direction)
    require(request.status == "ready_for_decision")

    current = labelRegistry.get(request.asset, request.scope)
    require(current.version == request.expected_label_version)

    evidence = loadProtectedEvidence(request.evidence_refs)
    decision = evaluateUnderCurrentPolicy(request, evidence)

    if decision.requiresMoreEvidence:
        return markNeedsEvidence(request)

    atomically:
        appendImmutableDecisionEvent(request, reviewer, decision)
        updateLabelIfVersionMatches(
            request.asset,
            request.scope,
            expectedVersion = current.version,
            newVersion = current.version + 1,
            newLabel = decision.approvedLabel
        )
        enqueuePropagationWithIdempotencyKey(request.id)

    return "approved_pending_propagation"
~~~

`atomically` là mục tiêu thiết kế, không phải cú pháp ngôn ngữ. Trong hệ thống phân tán, cập nhật registry và gửi thông điệp có thể cần **transactional outbox**, cơ chế retry và idempotency; không mặc định hai dịch vụ commit cùng một transaction.

Cũng cần kiểm tra **phiên bản policy hiện hành**: một request tạo từ trước khi taxonomy thay đổi có thể phải xem xét lại thay vì áp theo tiêu chí cũ.

## 11. Xử lý bất đồng và những trường hợp chưa đủ bằng chứng

Một phần khó nhất của manual classification là khi các bên **đọc cùng dữ liệu nhưng kết luận khác nhau**.

Ví dụ:

- Data owner đề nghị Internal vì trường chỉ chứa `customer_ref`.
- Security reviewer đề nghị Confidential vì trường nối trực tiếp được với bảng giao dịch.
- Analytics owner đề nghị Public vì họ chỉ dùng dataset trong một dashboard tổng hợp.

Cách giải quyết không phải bỏ phiếu chọn mức giữa. Cần xác định **đối tượng phân loại**:

1. `customer_ref` trong dataset có thể tra cứu vẫn có rủi ro nhận diện.
2. Dashboard tổng hợp là **tài sản đầu ra khác**, có thể được đánh giá nhãn riêng khi có bằng chứng giảm nhạy cảm.
3. Quyền analytics và mục đích xử lý không mặc nhiên hợp lệ chỉ vì nội dung có nhãn thấp.
4. Quyết định hạ nhãn phải xác minh bản xuất còn khả năng tái nhận diện hay không.

### 11.1. Lộ trình khi bất đồng kéo dài

- Ghi rõ các quan điểm và bằng chứng, tránh “vì tôi là owner nên tôi quyết”.
- Xác định tiêu chí phân loại nào đang tranh chấp.
- Yêu cầu kiểm tra lineage, khả năng nối, dữ liệu nguồn, quyền thực tế và kết quả truy vấn.
- Áp **bảo vệ thận trọng tạm thời** cho phần chưa chắc chắn, đặc biệt trước khi export.
- Escalate đến người/phòng ban có thẩm quyền theo chính sách.
- Ghi kết luận và lý do bác bỏ phương án khác để dùng khi audit và review sau.

Trạng thái `needs_evidence` hoặc `escalated` phải là trạng thái thật trong workflow, không bị hệ thống tự đổi sang “approved” sau một khoảng thời gian chờ.

## 12. Lan truyền label correction tới các hệ thống downstream

Sửa một nhãn **không tự sửa các dữ liệu đã được copy**. Cần dựa vào data inventory và lineage để tìm ảnh hưởng.

~~~mermaid
flowchart LR
    A[("Nguồn<br/>customer_ref<br/>Internal -> Confidential")] --> B["Label registry<br/>versioned decision"]
    B --> C["Data lineage<br/>impact analysis"]
    C --> D[("Warehouse / BI<br/>ACL, view, schema")]
    C --> E[("API / cache<br/>DTO, masking, TTL")]
    C --> F[("Exports / partner<br/>recipient + contract")]
    C --> G[("Logs / index / QA<br/>copies + retention")]
    C --> H[("Backup / restore<br/>re-apply policy")]
    D --> I["Verification + audit"]
    E --> I
    F --> I
    G --> I
    H --> I
~~~

### 12.1. Bảng đánh giá tác động khi nhãn tăng

| Vị trí | Câu hỏi kiểm tra | Biện pháp |
|---|---|---|
| **Database/view** | Ai đang có quyền bảng/cột? | Rà `GRANT`, row/column policy và tài khoản dịch vụ |
| **API** | DTO có xuất trường không cần? | Giảm cột, kiểm tra quyền tenant/record, masking |
| **BI/warehouse** | Người dùng có thể truy vấn trực tiếp hoặc export? | View chuyên biệt, kiểm tra schema allowlist và quyền |
| **ETL/staging** | Job có lưu dữ liệu nhạy cảm trong tệp tạm? | ACL, encryption, TTL và cleanup |
| **Queue/DLQ** | Payload mang mã và thiếu metadata nhãn? | Contract, quyền consumer, retention của DLQ |
| **Search/vector index** | Dữ liệu hoặc ID có thể truy ngược? | Access filter, rà soát index và reindex nếu cần |
| **Log/APM** | Có giá trị thật hoặc data sample không? | Omit/redact tại nguồn, xử lý dữ liệu cũ theo chính sách |
| **QA/test** | Có clone dữ liệu thật không? | Ưu tiên dữ liệu giả lập, kiểm soát ngoại lệ và xóa bản sao |
| **Backup/replica** | Nhãn/ACL và yêu cầu xóa có tồn tại sau restore? | Lifecycle, re-apply policies và restore test |
| **Vendor/export** | Có bên nhận nào từng có quyền do nhãn cũ? | Review hợp đồng, scope, onward transfer và xử lý bản sao |

### 12.2. Hạ nhãn không có nghĩa phải gỡ mọi kiểm soát

Khi một báo cáo tổng hợp được phê duyệt giảm mức từ Confidential xuống Internal, chính sách vẫn có thể yêu cầu:

- Chỉ cho phép sử dụng trong **mục đích báo cáo đã duyệt**.
- Không gửi cho bên nhận bên ngoài nếu chưa có review.
- Giữ giới hạn retention, bảo vệ tính toàn vẹn và audit.
- Không cung cấp lại dữ liệu nguồn hoặc khóa JOIN.
- Ngăn người dùng truy vấn nhóm quá nhỏ hoặc phép tính chênh lệch có thể suy luận.

**Classification level** và **quyền sử dụng** là hai chiều riêng. Hạ nhãn không tự động làm dữ liệu trở thành Public.

### 12.3. Sửa nhãn cho dữ liệu phái sinh

Nếu nguồn đã bị gắn thấp, các sản phẩm tạo từ nguồn có thể đã kế thừa nhãn không đúng. Nhưng không được nâng hoặc hạ **mù quáng**:

- Bản copy nguyên vẹn: thường giữ mức bảo vệ nguồn.
- Projection chỉ còn trường không nhạy cảm: cần đánh giá nội dung thực tế.
- JOIN làm tăng khả năng liên kết: có thể cần nâng hơn nhãn nguồn.
- Aggregation: kiểm tra nhóm nhỏ, suy luận và khả năng kết hợp báo cáo.
- Tokenization/hash/encryption: không tự hạ nhãn.
- LLM summary/embedding: phải xem nguy cơ tiết lộ hoặc truy xuất lại thông tin.

Thực hiện **impact analysis theo cạnh lineage** trước khi ghi nhãn cho đích, và lưu bằng chứng/ngoại lệ khi kết luận khác quy tắc kế thừa mặc định.

## 13. Correction và mục đích xử lý, retention, deletion

Sai nhãn phân loại có thể khiến dữ liệu bị dùng hoặc lưu ngoài phạm vi. Sau correction, cần tách ba đánh giá:

| Chiều | Câu hỏi | Hành động có thể cần |
|---|---|---|
| **Purpose** | Dữ liệu đang được dùng đúng mục đích đã được phê duyệt không? | Purpose change review nếu có mục đích mới |
| **Recipient** | Bên nhận/nhà thầu phụ nào có thể đọc và dùng tiếp? | Thu hồi quyền, review luồng chia sẻ hoặc cập nhật contract |
| **Retention/deletion** | Có bản sao giữ lâu hơn cần thiết hoặc đã hết mục đích? | Điều chỉnh TTL, xóa/ẩn theo chính sách và theo dõi đích |

Ví dụ một trường số điện thoại bị gắn Internal rồi đẩy sang hệ thống analytics. Sau khi sửa thành Restricted, không chỉ tăng nhãn ở catalog mà còn phải xem **có cần số điện thoại trong báo cáo hay không**. Nếu không, việc **loại trường khỏi pipeline và xử lý bản sao không cần** có thể an toàn hơn chỉ tăng quyền bảo vệ.

### 13.1. Không dùng thời hạn lưu cố định theo tên nhãn

Nhãn `Restricted` không có nghĩa tất cả dữ liệu được giữ cùng số ngày. Thời hạn đến từ mục đích, hợp đồng, nghĩa vụ, chính sách và hoàn cảnh thực tế. Correction có thể làm lộ ra các bản sao dư thừa cần xử lý, nhưng không tự xóa dữ liệu phải giữ vì nghĩa vụ hợp lệ.

Khi xóa thông tin, cần theo dõi **primary, replica, cache, search index, vector store, ETL staging, log, export, nhà cung cấp và backup**. Nếu backup không hỗ trợ xóa từng bản ghi ngay, phải có vòng đời và kiểm soát **tái áp yêu cầu xóa/nhãn khi khôi phục**.

## 14. Label correction và nguy cơ sự cố bảo mật

Một **nhãn sai** chưa tự chứng minh rằng dữ liệu đã bị truy cập trái phép. Tuy nhiên, nếu nhãn thấp dẫn đến quyền hoặc chia sẻ quá rộng, có thể cần mở điều tra.

### 14.1. Ba trạng thái cần phân biệt

| Trạng thái | Ví dụ | Cách xử lý |
|---|---|---|
| **Metadata error, no confirmed exposure** | Cột nhạy cảm mang nhãn thấp, nhưng quyền DB vẫn chặt | Sửa nhãn, xác minh quyền, ghi bằng chứng |
| **Potential exposure, unconfirmed access** | File nhãn thấp nằm trong bucket có ACL không phù hợp, chưa rõ ai đọc | Containment, điều tra log, không giả định chưa có truy cập |
| **Confirmed unauthorized access/disclosure** | Audit xác nhận tài khoản không được phép tải dữ liệu | Thực hiện quy trình xử lý sự cố và nghĩa vụ áp dụng, song song correction |

Không báo “không ai xem dữ liệu” chỉ vì không tìm thấy log nếu nguồn log không bao phủ đầy đủ. Ngược lại, không khẳng định “đã bị đánh cắp” chỉ từ việc thấy nhãn sai.

### 14.2. Nguyên tắc containment khi nâng nhãn

- Tạm giới hạn những đường export/ACL nghi gây rủi ro.
- Bảo toàn bằng chứng thích hợp, tránh tự xóa log điều tra.
- Xác định trường, bản ghi, khoảng thời gian và các bản sao có khả năng ảnh hưởng.
- Phối hợp security/privacy/legal khi có dữ liệu cá nhân hoặc nghĩa vụ liên quan.
- Áp kiểm soát nguồn và downstream, sau đó kiểm thử hồi quy.
- Cập nhật kết luận khi có chứng cứ mới và ghi rõ độ tin cậy.

Các nghĩa vụ thông báo và thời hạn cụ thể phụ thuộc quy định/quan hệ áp dụng, không được suy từ mức label đơn thuần.

## 15. Kiểm thử quy trình label correction

Một hệ thống chỉ kiểm tra việc giá trị label trong database đổi thành công vẫn có thể thất bại về bảo mật. Phải kiểm thử **workflow, phân quyền, propagation và enforcement**.

| Test | Điều kiện | Kỳ vọng |
|---|---|---|
| **Requester không có quyền duyệt** | User đề nghị Restricted → Internal | Không tự cập nhật nhãn hoặc mở quyền |
| **Reviewer thiếu thẩm quyền** | Reviewer chỉ duyệt mức Internal nhưng yêu cầu Restricted | Chặn hoặc chuyển cấp có thẩm quyền |
| **Nâng nhãn khẩn cấp** | DLP tìm secret trong file Internal | Áp bảo vệ tạm phù hợp, mở review và xử lý secret |
| **Hạ nhãn thiếu evidence** | Chỉ ghi “cho tiện báo cáo” | `needs_evidence` hoặc từ chối |
| **Reviewer bất đồng** | Data owner và security đánh giá khác | Escalate, giữ nhãn an toàn khi chưa quyết |
| **Concurrent update** | Hai correction trên cùng asset/version | Không silent overwrite; phát hiện conflict |
| **Policy update** | Request dùng taxonomy cũ | Revalidate theo policy version hiện tại |
| **Propagation sau nâng nhãn** | Nguồn lên Restricted, warehouse còn Internal | Phát hiện lệch và chặn quyền không phù hợp |
| **Dữ liệu phái sinh** | Summary đã bỏ email | Không tự hạ nếu còn ID/linkability |
| **Export mất metadata** | CSV tải khỏi object store | Registry/manifest và quyền export vẫn có hiệu lực |
| **API response** | Client không có quyền Restricted | Không nhận payload bản rõ dù UI đã masking |
| **QA clone** | Snapshot production gắn nhãn mới | Không mở quyền rộng ở test |
| **Log/APM** | Correction từ Internal lên Restricted | Kiểm tra log quá khứ và ngăn ghi mới |
| **Restore backup** | Khôi phục snapshot chứa nhãn cũ | Reapply current label/policy và yêu cầu xóa |
| **Propagation retry** | Consumer timeout giữa chừng | Job idempotent, status không báo verified khi chưa đạt |
| **Audit immutability** | Reviewer sửa lại lý do sau duyệt | Lưu amendment/version, không xóa lịch sử |
| **New recipient** | Sau sửa nhãn có vendor mới | Trigger review mục đích/bên nhận |
| **Close request** | Vẫn còn destination `pending` | Không đánh dấu completed everywhere |

### 15.1. Kiểm tra trạng thái đúng nghĩa

Cần tách:

- `decision_status = approved`: quyết định đã được phê duyệt.
- `registry_status = updated`: catalog chính đã cập nhật.
- `propagation_status = partial`: một số đích chưa đồng bộ.
- `enforcement_status = unverified`: chưa chứng minh quyền hoặc masking hiệu lực.
- `closure_status = open`: hồ sơ chưa được đóng hoàn tất.

Tách trạng thái giúp tránh tình huống dashboard hiện “100% labels corrected” chỉ vì hàng metadata đã được ghi, dù hệ thống nhận vẫn cho truy cập sai.

## 16. Biến correction thành vòng phản hồi cải thiện automation

Manual correction tạo dữ liệu hữu ích để nâng chất lượng detector/ML, nhưng cần quản lý **nguồn phản hồi và quyền sử dụng**.

### 16.1. Phân tích nguyên nhân gốc của lỗi

| Nguyên nhân | Hành động cải thiện |
|---|---|
| Regex bỏ sót định dạng mới | Bổ sung mẫu, validator và test âm/dương |
| Regex khớp nhầm mã nghiệp vụ | Tăng kiểm tra ngữ cảnh, schema và nguồn |
| Model không hiểu thuật ngữ nội bộ | Cập nhật taxonomy và bộ đánh giá có quyền |
| Mapping cột không chính xác | Sửa lineage, catalog và rule transform |
| Quy trình hạ nhãn quá lỏng | Tăng điều kiện evidence và tách quyền duyệt |
| Dữ liệu mới tự xuất do `SELECT *` | Schema allowlist, kiểm thử contract và CI |
| Nhãn bị mất qua queue/export | Metadata envelope, registry và kiểm tra consumer |

### 16.2. Không mặc định dùng raw dữ liệu nhạy cảm làm tập train

Một quyết định correction có thể chứa tham chiếu đến chat, hợp đồng hoặc secret thật. Việc tái sử dụng những tài liệu đó cho huấn luyện mô hình **là một hoạt động xử lý riêng cần đánh giá mục đích, quyền, bên nhận và retention**.

Các lựa chọn an toàn hơn:

- Lưu **loại lỗi, ngữ cảnh trừu tượng và rule/model version** mà không sao chép giá trị nhạy cảm.
- Tạo ca kiểm thử giả lập giữ đặc điểm định dạng.
- Dùng bộ dữ liệu đã biến đổi, tối thiểu hóa và được phê duyệt.
- Giới hạn người được xem evidence thật khi bắt buộc.
- Đánh giá rủi ro rò rỉ qua embedding, checkpoint, log và model output.
- Có cơ chế loại/cập nhật dữ liệu đánh giá khi phạm vi xử lý kết thúc.

### 16.3. Chỉ số đo lường phù hợp

Có thể theo dõi:

- Tỷ lệ correction theo loại lỗi và nguồn dữ liệu.
- Số correction **nâng** và **hạ**, theo mức tác động.
- Thời gian từ phát hiện tới containment đối với trường hợp rủi ro cao.
- Tỷ lệ hồ sơ thiếu evidence, tỷ lệ escalated, tỷ lệ bị từ chối.
- Tỷ lệ propagation hoàn tất và đã kiểm chứng theo destination.
- Số lần tái diễn cùng loại lỗi sau rule update.
- Precision/recall của detector theo loại dữ liệu và bộ test đại diện.

Không dùng số correction giảm xuống làm bằng chứng duy nhất rằng hệ thống phân loại tốt hơn: số lượng còn bị ảnh hưởng bởi khối lượng dữ liệu được quét, khả năng phát hiện và mức độ chủ động của người báo lỗi.

## 17. Tình huống thực hành: hiệu chỉnh nhãn cho dữ liệu thương mại

Một nền tảng thương mại lưu:

~~~text
customers(
    customer_id, full_name, email, phone
)
orders(
    order_id, customer_id, order_total, status, placed_at
)
partner_terms(
    partner_id, negotiated_discount, contract_end
)
analytics_exports(
    export_id, dataset_ref, recipient_ref, created_at
)
~~~

Dữ liệu thực tế có thể đã được đưa sang warehouse, hỗ trợ khách hàng, nhà cung cấp thông báo và kho backup.

### 17.1. Bốn yêu cầu hiệu chỉnh

**Tình huống A — Hạ nhãn mã khách hàng:** một detector gắn `customer_id` là Restricted vì chuỗi có hình thức giống mã định danh đặc biệt. Data owner đề xuất Confidential do trường chỉ là mã nội bộ. Tuy nhiên, mã có thể tra ngược qua bảng `customers`.

**Tình huống B — Nâng nhãn điều khoản đối tác:** trường `negotiated_discount` đang là Internal trong data catalog. Hợp đồng ghi đây là điều khoản không được tiết lộ; một số báo cáo BI đã có cột này.

**Tình huống C — Hạ nhãn báo cáo đã tổng hợp:** bảng `monthly_revenue_by_region` không chứa tên/email, chỉ có tháng, vùng, số đơn và tổng doanh thu. Một vài vùng chỉ có một đơn trong tháng.

**Tình huống D — Sửa nhãn chat hỗ trợ:** một message chứa dữ liệu liên hệ và ảnh hóa đơn nhưng bộ phân loại tự động chỉ gắn Internal vì text trích xuất từ ảnh thất bại. Transcript đã được gửi đến dịch vụ tóm tắt AI.

### 17.2. Yêu cầu cho người học

1. Với mỗi tình huống, chỉ rõ **asset/scope**, nhãn hiện tại, nhãn đề xuất và lý do cần evidence.
2. Phân biệt yêu cầu nào là **sửa sai**, yêu cầu nào là **hạ nhãn có điều kiện** và yêu cầu nào cần phân loại lại dựa trên dữ liệu đầu ra.
3. Xác định những vai trò cần tham gia và điều kiện phê duyệt, đặc biệt với đề nghị hạ nhãn.
4. Đánh giá tác động tới người nhận, mục đích, quyền đọc, masking và retention.
5. Viết một `correction_request` YAML cho một tình huống, chỉ dùng ID/metadata giả định.
6. Vẽ hoặc liệt kê lineage tới ít nhất năm loại đích: API, warehouse, log, backup, nhà cung cấp.
7. Đề xuất ba bài kiểm thử xác nhận nhãn mới **đã được áp dụng** chứ không chỉ ghi trong catalog.
8. Mô tả trường hợp cần containment/incident assessment và cách phân biệt sự cố đã xác nhận với nghi vấn.
9. Đưa ra kế hoạch không dùng dữ liệu thật quá mức trong bộ regression test.
10. Chỉ định điều kiện để yêu cầu được đóng là **verified**.

### 17.3. Gợi ý đáp án

| Tình huống | Hướng xử lý có căn cứ | Điểm cần kiểm chứng |
|---|---|---|
| **A** | Đánh giá token có thể tra ngược, quyền người nhận và rủi ro nối; không hạ nhãn chỉ vì “mã nội bộ” | Khả năng liên kết, người có quyền bảng tra cứu, dữ liệu phái sinh |
| **B** | Có cơ sở mạnh để nâng lên Confidential hoặc mức thích hợp theo chính sách; rà luồng BI và exports | Hợp đồng, quyền hiện hành, đã từng phát tán hay chưa, masking/retention |
| **C** | Có thể đề nghị hạ nhãn cho **báo cáo đầu ra** sau đánh giá rủi ro suy luận nhóm nhỏ và mục đích | Nhóm ít đơn, truy vấn chênh lệch, khóa nối, vị trí lưu |
| **D** | Giữ bảo vệ thận trọng, đánh giá ảnh và nội dung thực tế, xét nâng nhãn, kiểm tra bên nhận AI | File chưa scan, log prompt/response, provider, quyền và deletion |

Trong **B**, cần đặc biệt phân biệt “đã có cấu hình BI đọc được” với “đã có người đọc/tải xuống”: điều sau cần bằng chứng. Trong **C**, việc không có tên hoặc email chưa đảm bảo báo cáo không tiết lộ thông tin của người duy nhất trong nhóm. Trong **D**, không thể coi OCR thất bại là bằng chứng ảnh an toàn.

Một lời giải tốt phải có đủ: **mức nhãn, lý do theo tiêu chí, người duyệt, nguồn bằng chứng, phiên bản, phạm vi downstream, quyền đang áp dụng, trạng thái khắc phục và test xác minh**.

## 18. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Sửa nhãn theo yêu cầu tiện truy cập | Mở rộng quyền sai mục đích | Tách label correction khỏi access exception |
| Hạ nhãn dựa vào tên trường | Định danh gián tiếp vẫn có thể nối | Xem context, JOIN và quyền tra cứu |
| Coi nhãn do người sửa luôn chính xác | Quyết định chủ quan hoặc thiếu chuyên môn | Reviewer có thẩm quyền, bằng chứng và audit |
| Coi evidence của classifier là kết luận cuối | False positive/negative vẫn xảy ra | Kiểm tra thông tin và nghiệp vụ |
| Duyệt hạ nhãn rồi tự mở quyền ngay | Chưa kiểm tra mục đích, người nhận và đầu ra | Policy checks độc lập, xác minh điều kiện |
| Nâng nhãn nhưng không rà quyền cũ | Bản sao vẫn bị đọc ngoài phạm vi | Impact analysis, containment, downstream remediation |
| Chỉ cập nhật catalog | API/warehouse/export tiếp tục dùng chính sách cũ | Propagation jobs và enforcement tests |
| Không có version/kiểm soát đồng thời | Nhãn mới bị ghi đè bởi yêu cầu cũ | Expected version, immutable log, idempotency |
| Xóa lịch sử sau khi sửa sai | Không thể audit hành động đã xảy ra | Giữ event history và thêm amendment |
| Lưu raw PII/secret trong ticket | Tạo một bản sao nhạy cảm mới | Evidence references, masking, hạn quyền |
| Coi hash/mã hóa là lý do hạ nhãn | Vẫn có thể tái định danh hoặc giải mã | Đánh giá threat model và khả năng liên kết |
| Hạ nhãn toàn bộ bảng vì một view an toàn | Nguồn vẫn có dữ liệu nhạy cảm | Nhãn riêng cho output đã được đánh giá |
| Không xử lý bản sao QA/backup | Dữ liệu cũ tái xuất khi restore | Lifecycle và re-apply current label/deletion |
| Đánh đồng nhãn sai với đã có sự cố | Báo cáo vượt quá bằng chứng | Phân biệt metadata error, potential exposure và confirmed access |
| Đóng yêu cầu ngay khi reviewer bấm Approve | Điều kiện/đích chưa được cập nhật | Trạng thái decision, propagation, enforcement và closure riêng |
| Dùng mọi correction làm dữ liệu huấn luyện | Vượt mục đích, rò rỉ qua bộ train | Review mục đích và dùng test data tối thiểu |

## 19. Checklist trước khi đóng một yêu cầu label correction

- [ ] Asset, scope, phiên bản nhãn hiện tại và nhãn đề nghị được định danh rõ.
- [ ] Có lý do và bằng chứng tối thiểu theo tiêu chí phân loại của tổ chức.
- [ ] Đã phân biệt correction, reclassification, declassification và ngoại lệ quyền.
- [ ] Đã xem khả năng liên kết, suy luận, dữ liệu phái sinh và ngữ cảnh nghiệp vụ.
- [ ] Reviewer và approver có đúng thẩm quyền, nhất là với hạ nhãn.
- [ ] Trường hợp rủi ro khẩn cấp có biện pháp bảo vệ tạm thời và phối hợp xử lý.
- [ ] Không chép raw secret hoặc PII không cần vào ticket/evidence metadata.
- [ ] Quyết định, người duyệt, lý do, thời điểm và policy/label version được lưu.
- [ ] Thay đổi đồng thời hoặc đề nghị dựa vào phiên bản cũ được xử lý an toàn.
- [ ] Inventory và lineage đủ để tìm API, ETL, warehouse, file, log, queue, backup, QA và vendor liên quan.
- [ ] Các quyền, view, masking, DLP và schema allowlist đã được rà soát và áp dụng.
- [ ] Việc hạ nhãn không tự mở mục đích hoặc bên nhận chưa được duyệt.
- [ ] Retention và deletion được rà lại đối với nguồn và bản sao phát sinh.
- [ ] Dữ liệu phái sinh được đánh giá theo nội dung thực tế, không chỉ copy level.
- [ ] Có biên bản phân biệt sự cố đã xác nhận với rủi ro phơi lộ chưa rõ.
- [ ] Từng destination có trạng thái áp dụng và kết quả xác minh riêng.
- [ ] Có test về quyền truy cập, export, log và khôi phục backup nếu liên quan.
- [ ] Đã theo dõi nguyên nhân gốc và đưa bài học vào quy tắc phân loại/kiểm thử phù hợp.
- [ ] Chỉ đóng là `verified` khi các điều kiện/phần khắc phục thiết yếu đã hoàn tất hoặc ngoại lệ còn lại được quản lý rõ.

**Điểm cần ghi nhớ:** *Label correction* không phải thao tác thay một chữ trong data catalog. Đó là **quyết định có trách nhiệm về mức bảo vệ dữ liệu**, dựa trên tiêu chí và chứng cứ, được ghi phiên bản và thực thi đến mọi luồng chịu ảnh hưởng. Chỉ khi **nhãn đúng, quyền đúng, mục đích đúng và bản sao được quản lý đúng** thì việc hiệu chỉnh mới thực sự làm giảm rủi ro.

