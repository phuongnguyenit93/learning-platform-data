# Quy tắc phân loại và xử lý

**Chương:** Quản trị chính sách  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Một đội sản phẩm xuất báo cáo tiến độ học viên cho quản trị viên doanh nghiệp. Tệp được đặt tên `progress-public.csv` vì nó không chứa mật khẩu hoặc thông tin thanh toán, nên người thực hiện cho rằng có thể gửi qua liên kết chia sẻ. Thực tế, tệp có mã nhân viên, tên, thời gian đăng nhập, khóa học cá nhân và một điểm dự đoán “nguy cơ bỏ học”. Dù không có trường được gọi là “bí mật”, tổ hợp này có thể nhận diện người học, tiết lộ hành vi, gây hiểu sai về năng lực và vượt phạm vi báo cáo doanh nghiệp.

Vấn đề không chỉ là **đặt sai nhãn**. Tổ chức chưa chuyển việc phân loại thành **quy tắc xử lý**: dữ liệu nào thuộc phạm vi mục đích, ai được xem, có thể xuất hay chia sẻ tới ai, cần mức bảo vệ nào, khi nào hết hạn và cá nhân có thể thực hiện quyền ra sao.

**Quy tắc phân loại và xử lý** là hệ thống quyết định có kiểm soát để **nhận diện bản chất và bối cảnh của dữ liệu**, gắn các **nhãn/thuộc tính quản trị phù hợp**, rồi áp dụng **hạn chế và biện pháp xử lý** trong toàn vòng đời dữ liệu. Phân loại không có ích nếu một hệ thống vẫn có thể gửi dữ liệu ngoài quyền chỉ vì tệp được đặt tên “internal”.

> **Giới hạn pháp lý:** “Dữ liệu cá nhân”, “dữ liệu nhạy cảm”, nhóm dữ liệu có bảo vệ tăng cường, căn cứ xử lý, nghĩa vụ thông báo, chuyển dữ liệu và quyền của chủ thể phải được xác định theo pháp luật thực sự áp dụng. Các cấp PUBLIC / INTERNAL / CONFIDENTIAL / RESTRICTED trong bài là **mô hình nhãn bảo mật nội bộ minh họa**, không phải hệ phân loại pháp lý phổ quát. Không được dùng nhãn nội bộ để tự quyết dữ liệu nào được phép xử lý hoặc không cần đáp ứng yêu cầu pháp luật. Bài là hướng dẫn thiết kế và quản trị, không thay thế rà soát pháp lý.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **phân loại dữ liệu (classification)** với **quy tắc xử lý (handling rules)**, và với **đánh giá căn cứ/phạm vi xử lý theo luật**.
2. Nhận diện dữ liệu cá nhân trực tiếp, gián tiếp, dữ liệu suy luận, tập kết hợp, tài liệu chứa thông tin cá nhân và dữ liệu có mức tác động cao.
3. Thiết kế mô hình phân loại **đa chiều** gồm khả năng nhận diện, tính nhạy cảm theo bối cảnh, mục đích, người nhận, nguồn và vòng đời.
4. Xây dựng ma trận kiểm soát cho **thu thập, lưu trữ, truy cập, chia sẻ, xuất dữ liệu, log, phân tích, lưu giữ và xóa**.
5. Hiểu cách quản lý **ngoại lệ, xung đột chính sách, Owner, thay đổi nhãn và phân quyền B2B/B2C**.
6. Chuyển chính sách thành **data contract, metadata, rule test và bằng chứng** để kiểm tra hệ thống thực thi đúng.
7. Áp dụng quy tắc trong tình huống LearnHub, nhận diện lỗi thường gặp và lựa chọn biện pháp theo Privacy by Design.

## 2. Vì sao phân loại phải đi cùng xử lý?

Một nhãn như `CONFIDENTIAL` có thể giúp người dùng biết dữ liệu cần bảo vệ, nhưng **không tự trả lời**:

- Có **căn cứ và mục đích** xử lý dữ liệu này chưa?
- Có **cần** thu trường này để hoàn thành chức năng không?
- Có được dùng cho **mục đích thứ hai** mà đội phân tích mới đề xuất không?
- Quản trị viên doanh nghiệp A có được xem dữ liệu của học viên thuộc **khóa tự mua** không?
- Log, BI, bản export và đối tác có **được nhận cùng một mức dữ liệu** không?
- Dữ liệu được giữ **đến sự kiện/tiêu chí nào**, ngoại lệ có căn cứ ra sao?
- Khi có yêu cầu truy cập, sửa hoặc xóa, **những nơi nào phải được kiểm tra**?

Chính sách tốt phải có chuỗi **phân loại → quyết định xử lý → kiểm soát kỹ thuật/vận hành → bằng chứng**.

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Phân loại** | Dữ liệu có những thuộc tính và mức rủi ro gì? | Email có thể nhận diện; điểm suy luận có thể gây tác động tới cơ hội người học. |
| **Mục đích** | Dữ liệu được sử dụng để làm gì? | Gửi lời nhắc về khóa do doanh nghiệp phân công. |
| **Phạm vi quyền** | Chủ thể, bên nhận và điều kiện nào liên quan? | Chỉ quản trị viên đúng chương trình và tenant đã được phân quyền. |
| **Quy tắc xử lý** | Hành động nào được phép/cần hạn chế? | API báo cáo không trả lịch sử khóa cá nhân hoặc ticket hỗ trợ. |
| **Biện pháp thực thi** | Kiểm soát được đặt ở đâu? | Authorization record-level, allowlist trường, retention job. |
| **Bằng chứng** | Làm sao biết quy tắc có hiệu lực? | Test API/export, schema snapshot, truy vết vendor và kiểm tra quyền. |

**Không đồng nhất “được phép đọc theo nhãn bảo mật” với “được phép dùng cho mục đích mới”.** Một nhân viên Data có thể được cấp quyền vào kho dữ liệu để vận hành, nhưng chưa chắc được sử dụng toàn bộ bản ghi cho mục đích marketing hoặc đánh giá nhân sự.

## 3. Ba tầng quản trị: nguyên tắc, chính sách và quy tắc vận hành

Một tổ chức có thể phân tách tài liệu để tránh chính sách chỉ mang tính khẩu hiệu:

| Tầng | Chức năng | Ví dụ |
|---|---|---|
| **Nguyên tắc/quy định cấp tổ chức** | Nêu cam kết và ranh giới chung. | Dữ liệu cá nhân chỉ được xử lý cho mục đích cụ thể với điều kiện phù hợp; thu thập giới hạn cần thiết. |
| **Chính sách và tiêu chuẩn dữ liệu** | Định nghĩa cấp phân loại, vai trò, kiểm soát tối thiểu và ngoại lệ. | Dữ liệu RESTRICTED cần quyền truy cập hẹp và kiểm soát xuất có bằng chứng. |
| **Quy tắc vận hành / data contract / runbook** | Chuyển yêu cầu thành điều kiện có thể kiểm thử. | Endpoint báo cáo chỉ trả `course_assignment_id` và `completion_state` thuộc tenant được phép. |

Các tầng cần **nhất quán**: chính sách không được dùng để vô hiệu hóa luật, còn quy tắc kỹ thuật không được mở rộng phạm vi trái với chính sách đã phê duyệt.

### Một ví dụ về khoảng trống thường gặp

**Nguyên tắc:** “Chúng tôi bảo vệ thông tin riêng tư của người học.”  
**Chính sách:** “Dữ liệu học tập là CONFIDENTIAL.”  
**Nhưng API:** trả toàn bộ lịch sử học cho mọi quản trị viên cùng tên miền email.

Đây là lỗi về **thực thi mục đích và phân quyền**, không thể sửa chỉ bằng việc đổi nhãn thành RESTRICTED trong một tài liệu.

## 4. Đừng phân loại theo một chiều duy nhất

Dữ liệu không chỉ có thuộc tính “nhạy cảm hay không”. Nên xét ít nhất năm chiều:

1. **Khả năng nhận diện và liên kết:** trực tiếp, gián tiếp, mã giả, dữ liệu dẫn xuất, tổng hợp hoặc được chứng minh là ẩn danh trong bối cảnh.
2. **Mức độ tác động/nhạy cảm theo bối cảnh:** tiết lộ có thể gây hậu quả gì với cá nhân và tổ chức; có nhóm được luật bảo vệ tăng cường không?
3. **Mục đích và điều kiện xử lý:** dữ liệu phục vụ chức năng nào, căn cứ và giới hạn dùng tiếp được đánh giá ra sao?
4. **Ranh giới người nhận/truy cập:** chủ thể, nhân viên theo nhiệm vụ, khách hàng B2B, đối tác, nhà cung cấp, người ngoài tổ chức.
5. **Vòng đời và trạng thái:** mới thu, đang dùng, được kết hợp/suy luận, lưu trữ, xuất, chờ xóa, đang giữ theo ngoại lệ hoặc đã xử lý kết thúc.

Có thể bổ sung **nguồn, vị trí lưu, quốc gia xử lý, hợp đồng, thời hạn, quyền liên quan, hệ thống/bản sao và Owner**. Đây là metadata quản trị, không phải một nhãn “tốt/xấu” cố định cho toàn bộ dữ liệu.

### Ví dụ một bản ghi có nhiều chiều

Một điểm hoàn thành khóa có thể đồng thời là:

- **PERSONAL_INDIRECT:** gắn với mã học viên có thể liên kết về danh tính.
- **CONFIDENTIAL:** nhãn hạn chế truy cập nội bộ.
- **PURPOSE=TRAINING_PROGRESS:** phục vụ theo dõi tiến độ.
- **TENANT=A / PROGRAM=P1:** giới hạn trong chương trình đã phân công.
- **RECIPIENT_SCOPE=AUTHORIZED_TRAINING_ADMIN:** nhóm được phép nhận theo điều kiện đã xác minh.
- **RETENTION=POLICY_REF_PENDING:** chưa có quy tắc lưu được phê duyệt, phải được xử lý trước khi bật hoạt động tương ứng.

Một bộ nhãn không có nghĩa các điều kiện ấy đã được **phê duyệt hợp lệ**. Metadata thiếu hoặc sai phải kích hoạt review, không tự coi thành cho phép.

## 5. Phân biệt dữ liệu cá nhân với nhãn bảo mật nội bộ

**Dữ liệu cá nhân** không nhất thiết chứa tên hoặc số căn cước. Trong nhiều bối cảnh, thông tin nhận diện một người **trực tiếp hoặc gián tiếp**, hoặc có thể liên kết với người đó bằng phương tiện phù hợp, vẫn cần quản trị như dữ liệu cá nhân.

| Ví dụ | Cần xem xét gì? | Kết luận thực hành |
|---|---|---|
| Họ tên và email cá nhân. | Nhận diện trực tiếp và liên kết tài khoản. | Thường là dữ liệu cá nhân. |
| ID học viên nội bộ. | Có bảng ánh xạ, API hoặc hệ thống khác để xác định người không? | Thường vẫn là dữ liệu cá nhân có thể liên kết. |
| Địa chỉ IP, cookie ID, device ID. | Có thể liên kết phiên, thiết bị, tài khoản hay người dùng không? | Phải đánh giá theo bối cảnh; không tự xem là vô danh. |
| Trạng thái hoàn thành và điểm bài thi. | Có gắn với mã tài khoản hoặc báo cáo theo từng người không? | Có thể là dữ liệu cá nhân về kết quả học tập. |
| Điểm AI về nguy cơ bỏ học. | Có gắn một cá nhân và ảnh hưởng cách họ được đối xử không? | Dữ liệu suy luận có thể là dữ liệu cá nhân và tác động cao. |
| Ticket hỗ trợ. | Có nội dung liên hệ, tình huống cá nhân hay đính kèm không? | Cần phân loại cả tài liệu và các trường bên trong. |
| Báo cáo tổng hợp số người hoàn thành. | Có nhóm nhỏ, bộ lọc tổ hợp hoặc đường tái nhận diện không? | Có thể giảm rủi ro nhưng phải kiểm tra khả năng suy diễn. |
| Mã giả được băm hoặc thay thế. | Có bảng ánh xạ hay khả năng nối dữ liệu? | Không mặc định là ẩn danh. |
| Bảng đã xóa cột tên. | Các cột còn lại có đủ để nhận diện qua nguồn khác không? | “Không có tên” chưa đủ chứng minh phi cá nhân. |

**Một tài liệu gắn nhãn PUBLIC cũng có thể chứa dữ liệu cá nhân** (ví dụ ảnh hồ sơ được công khai theo một mục đích cụ thể). Việc thông tin đã công khai **không tự tạo quyền tái sử dụng cho mọi mục đích**.

## 6. Dữ liệu có mức bảo vệ tăng cường: xét pháp luật và hậu quả

Các chế độ pháp luật có thể quy định những loại dữ liệu cần điều kiện xử lý hoặc bảo vệ đặc biệt, nhưng **danh mục không giống nhau ở mọi quốc gia**. Khi áp dụng, phải xem đúng định nghĩa và yêu cầu liên quan.

Ngoài nhóm dữ liệu được luật xác định, tổ chức cần xem **tác hại theo bối cảnh**:

| Loại/thực tế xử lý | Rủi ro cần cân nhắc | Cách phân loại/điều phối |
|---|---|---|
| Dữ liệu sức khỏe trong ticket hỗ trợ. | Lộ thông tin riêng tư, phân biệt đối xử, tổn thương tâm lý. | Kiểm tra nhóm bảo vệ theo luật, hạn chế người xem và việc xuất ticket. |
| Thông tin tài chính/thanh toán. | Gian lận, lộ tình trạng giao dịch, mạo danh. | Phân quyền hẹp, giảm trường và kiểm tra yêu cầu ngành/liên quan. |
| Giấy tờ định danh hoặc bằng chứng xác minh. | Mạo danh, hậu quả lâu dài nếu lộ. | Không yêu cầu tùy tiện; giới hạn truy cập/lưu giữ, xóa khi không còn cần. |
| Dữ liệu xác thực, mật khẩu, token. | Chiếm tài khoản hoặc truy cập hệ thống. | Kiểm soát bí mật riêng; không gửi vào analytics, log hay ticket thường. |
| Dữ liệu trẻ em/người cần bảo vệ đặc biệt. | Khả năng hiểu/quyền đại diện, tác động lâu dài. | Đánh giá quy định, mục đích và rủi ro tăng cường theo hoạt động. |
| Điểm dự đoán năng lực hoặc rủi ro bỏ học. | Gán nhãn, mất cơ hội, kết luận sai. | Xem mức tác động, người nhận và quyền sửa/giải thích; không chỉ xem tên trường. |
| Vị trí, lịch trình hoặc dữ liệu liên hệ chi tiết. | Bị theo dõi, quấy rối hoặc mất an toàn trong tình huống cụ thể. | Giảm độ chính xác/tần suất, giới hạn xuất và thời hạn. |

**Không tự gọi mọi dữ liệu được gắn RESTRICTED là “dữ liệu nhạy cảm theo luật”.** Nhãn bảo mật nội bộ có thể rộng hơn hoặc khác định nghĩa pháp lý; hai hệ thống phân loại phải liên kết nhưng không đánh đồng.

## 7. Mô hình bốn cấp bảo mật nội bộ minh họa

Nhiều tổ chức sử dụng các cấp như PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED. Bảng dưới chỉ minh họa **cách gắn nhãn quản trị**, không thay đổi nghĩa vụ pháp luật hoặc tự cấp quyền xử lý.

| Cấp | Ý nghĩa nội bộ | Ví dụ trong LearnHub | Kiểm soát tham khảo |
|---|---|---|---|
| **PUBLIC** | Nội dung đã được phê duyệt để công bố cho đối tượng được xác định. | Danh mục khóa công khai, hướng dẫn dùng tính năng. | Kiểm soát thay đổi, không chèn dữ liệu cá nhân ngoài phạm vi công bố. |
| **INTERNAL** | Thông tin vận hành chỉ phục vụ người trong tổ chức được phép. | Tài liệu quy trình nội bộ không chứa hồ sơ cá nhân. | Xác thực tổ chức và chia sẻ có giới hạn. |
| **CONFIDENTIAL** | Dữ liệu công bố sai người có thể gây tác hại đáng kể. | Hồ sơ tài khoản, tiến độ gắn danh tính, danh sách học viên. | Truy cập theo nhiệm vụ, bảo vệ truyền/lưu, giám sát xuất/chia sẻ. |
| **RESTRICTED** | Cần kiểm soát tăng cường theo rủi ro, ví dụ thông tin xác minh rất nhạy cảm hoặc suy luận tác động cao. | Giấy tờ xác minh, dữ liệu sức khỏe trong ticket, kết quả phân tích nhạy cảm. | Quyền hẹp, phê duyệt đặc thù, hạn chế bản sao, kiểm soát truy xuất và thời hạn. |

**Ba lưu ý bắt buộc khi áp dụng:**

1. **Phân loại dựa trên nội dung thực tế và bối cảnh, không chỉ tên tệp, nhãn thư mục hay nơi lưu.**
2. **PUBLIC không phải miễn quy định dữ liệu cá nhân**; đã công bố theo một mục đích không đồng nghĩa tự do thu gom và tái sử dụng.
3. **RESTRICTED không phải cấm mọi xử lý**; hoạt động cần thiết, có điều kiện phù hợp và kiểm soát tương xứng có thể được thực hiện theo quy trình đã xác minh.

## 8. Quy trình quyết định phân loại cho một dữ liệu mới

Trước khi gắn nhãn, cần biết dữ liệu thực sự là gì và được dùng thế nào.

~~~mermaid
flowchart TD
    A["Phát hiện trường / tập / tài liệu / đầu ra mới"] --> B["Xác định nguồn, chủ thể và mục đích"]
    B --> C{"Có thể nhận diện/liên kết tới người?"}
    C -->|"Có hoặc chưa chắc"| D["Gắn thuộc tính dữ liệu cá nhân và review"]
    C -->|"Đã chứng minh không trong bối cảnh"| E["Ghi cơ sở và điều kiện ẩn danh/tổng hợp"]
    D --> F["Xem nhạy cảm theo luật, ngữ cảnh, tác hại"]
    E --> F
    F --> G["Xác định cấp bảo mật nội bộ"]
    G --> H["Gắn purpose, tenant, recipients, retention, Owner"]
    H --> I{"Điều kiện xử lý và quyền đã được xác minh?"}
    I -->|"Chưa"| J["Chặn xử lý chưa được phê duyệt; bổ sung review"]
    I -->|"Rồi"| K["Ban hành quy tắc thu, dùng, chia sẻ, lưu, xóa"]
    K --> L["Thực thi và test trên API, pipeline, export, vendor"]
    L --> M["Theo dõi thay đổi và tái phân loại"]
~~~

### Các bước áp dụng

1. Xác định **đơn vị được phân loại**: trường, bản ghi, tập dữ liệu, tài liệu, dashboard, ảnh chụp, model output, bản export hay backup.
2. Làm rõ **khả năng liên kết với cá nhân**; không dựa vào việc có tên hay không.
3. Xem **mục đích, loại người nhận, quan hệ quyền lực và hậu quả nếu dùng sai**.
4. Đánh dấu nhóm cần đánh giá điều kiện pháp luật hoặc bảo vệ tăng cường.
5. Chọn **mức hạn chế nội bộ** và quy tắc tương ứng, ghi lý do.
6. Gắn **Owner, hệ thống, thời hạn/tiêu chí, điều kiện chia sẻ và quyền liên quan**.
7. Kiểm thử hoạt động thực tế và xem lại khi dữ liệu được kết hợp/tái sử dụng.

Nếu thiếu thông tin nền tảng, chính sách nên định nghĩa trạng thái **REVIEW_REQUIRED** hoặc áp dụng kiểm soát tạm thời tương xứng. Không tự kết luận dữ liệu “an toàn” chỉ vì bộ phân loại tự động không phát hiện từ khóa.

## 9. Khi nào phải nâng hoặc xem lại mức phân loại?

Phân loại không phải việc làm một lần. Tập dữ liệu có thể thay đổi bản chất khi được **kết hợp, suy luận hoặc chia sẻ**.

| Thay đổi | Vì sao cần xem lại? |
|---|---|
| Thêm email hoặc mã học viên vào bảng thống kê. | Tăng khả năng gắn báo cáo với cá nhân. |
| Gộp hai tập có ID chung. | Có thể tạo hồ sơ hành vi sâu dù từng bảng riêng lẻ có vẻ ít nhạy cảm. |
| Kết hợp dữ liệu B2B với lịch sử khóa B2C. | Thay đổi mục đích/người nhận, nguy cơ vượt phạm vi. |
| Tạo điểm AI từ log. | Xuất hiện dữ liệu suy luận có tác hại riêng và điều kiện sử dụng khác. |
| Bật export/download hoặc chia sẻ link. | Phát sinh bản sao ngoài hệ thống, quyền và thời hạn khó kiểm soát hơn. |
| Thêm SDK hoặc nhà cung cấp. | Có bên nhận/mục đích/địa điểm xử lý mới. |
| Thay đổi đối tượng sử dụng hoặc luật áp dụng. | Điều kiện minh bạch, quyền, bảo vệ tăng cường hoặc chuyển dữ liệu có thể thay đổi. |
| Dữ liệu đã tổng hợp/ẩn danh thực sự theo phương pháp được xem xét. | Có thể thay đổi khả năng nhận diện, nhưng cần bằng chứng và đánh giá lại khi ngữ cảnh đổi. |

**Nguyên tắc kế thừa có điều kiện:** bản sao hoặc kết quả kết hợp không được tự “hạ cấp” chỉ do đổi định dạng. Tuy nhiên, không phải mọi sản phẩm tổng hợp đều phải mang mãi nhãn của mọi nguồn gốc; cần phương pháp đánh giá **khả năng tái nhận diện, mục đích, người nhận và tác hại** được phê duyệt trước khi hạ cấp.

## 10. Một tập dữ liệu có thể chứa nhiều loại trường

Phân loại chỉ ở cấp file có thể **quá thô**, nhưng chỉ phân loại theo từng cột lại có thể **bỏ qua rủi ro kết hợp**.

### Ví dụ bảng học viên

| Trường | Nhận diện | Rủi ro và ngữ cảnh | Quy tắc cần đánh giá |
|---|---|---|---|
| `learner_ref` | Mã gián tiếp, thường liên kết được. | Liên kết hồ sơ và nhiều dịch vụ. | Kiểm soát bảng ánh xạ, authorization record-level. |
| `display_name` | Có thể nhận diện trực tiếp hoặc qua ngữ cảnh. | Lộ danh sách người tham gia khóa. | Chỉ hiển thị người nhận có quyền. |
| `course_ref` | Có thể gián tiếp khi gắn cá nhân. | Khóa học có thể tiết lộ sở thích hoặc hoàn cảnh. | Tách chương trình B2B và khóa cá nhân. |
| `completion_state` | Dữ liệu học tập gắn người. | Có thể bị hiểu như năng lực hoặc hiệu suất. | Giải thích đúng và giới hạn người nhận. |
| `support_message` | Văn bản tự do có thể có nhiều dữ liệu. | Nội dung bất ngờ, nhạy cảm hoặc dữ liệu người thứ ba. | Hạn chế đọc, tìm từ khóa không đủ, xử lý đính kèm. |
| `risk_score` | Dữ liệu suy luận gắn người. | Gán nhãn sai, mất cơ hội khi chia sẻ cho quản lý. | Đánh giá AI, mục đích, giới hạn sử dụng, quyền sửa. |

Một báo cáo xuất ba cột có thể cần **đánh giá lại cả tập** do các trường ghép với nhau làm tăng mức liên kết. **Row-level authorization** vẫn bắt buộc dù toàn bộ bảng có cùng nhãn CONFIDENTIAL.

## 11. Ma trận quy tắc xử lý theo vòng đời

Một nhãn chỉ có giá trị khi gắn với hành động. Dưới đây là **ma trận tham khảo**, cần điều chỉnh theo bối cảnh, luật và hệ thống thực tế.

| Hoạt động | PUBLIC được phê duyệt | INTERNAL | CONFIDENTIAL | RESTRICTED |
|---|---|---|---|---|
| **Thu thập** | Chỉ khi có mục đích cụ thể nếu liên quan cá nhân. | Thu theo nhu cầu nghiệp vụ. | Thu tối thiểu, thông báo/điều kiện xử lý phù hợp. | Rà soát tăng cường về cần thiết, điều kiện và nguồn. |
| **Lưu trữ** | Bảo đảm đúng nội dung đã công bố. | Không để môi trường công khai ngoài ý muốn. | Kiểm soát truy cập, bảo vệ dữ liệu và thời hạn. | Quyền hẹp, theo dõi truy xuất, bảo vệ tăng cường. |
| **Truy cập** | Theo phạm vi công bố thực tế. | Người dùng nội bộ có nhiệm vụ. | Cấp quyền theo vai trò/bản ghi/mục đích. | Cấp quyền nghiêm ngặt theo nhiệm vụ và review. |
| **Sao chép/Export** | Kiểm soát phiên bản và tính hợp lệ khi phát hành. | Chỉ chia sẻ trong phạm vi cần. | Giới hạn trường/người nhận, lưu dấu phù hợp. | Phê duyệt đặc thù theo quy trình và kênh an toàn. |
| **Chia sẻ đối tác** | Không tự cho phép tái sử dụng dữ liệu cá nhân. | Cần nhu cầu và điều khoản phù hợp. | Đánh giá mục đích, vai trò, hợp đồng, transfer và minimization. | Tăng mức review, hạn chế payload và bằng chứng. |
| **Analytics/AI** | Vẫn kiểm tra căn cứ/mục đích nếu có cá nhân. | Chỉ dùng trong phạm vi được đánh giá. | Giảm trường/định danh, xem dữ liệu suy luận. | Đánh giá tác động, người nhận và hạn chế sử dụng. |
| **Lưu giữ/Xóa** | Theo mục đích/luật của dữ liệu thật. | Theo lịch dữ liệu nội bộ. | Retention từng loại, kiểm soát bản sao và yêu cầu quyền. | Lịch chặt, ngoại lệ rõ, đối soát hệ thống liên quan. |
| **Sự cố** | Đánh giá nội dung và tác động thực. | Xem rủi ro vận hành. | Xem cá nhân bị ảnh hưởng, bên nhận và nghĩa vụ áp dụng. | Chuyển xử lý ưu tiên theo tác hại và quy trình. |

**Không diễn giải ma trận như một bảng “được phép xử lý” tự động.** Quyền truy cập nội bộ và các biện pháp kỹ thuật **không thay thế** điều kiện pháp luật hoặc mục đích được đánh giá; luật áp dụng có thể yêu cầu biện pháp bổ sung cho dữ liệu ở bất kỳ cấp nào.

## 12. Quy tắc thu thập: mục đích trước, dữ liệu sau

**Classification** giúp xác định mức bảo vệ, nhưng câu hỏi đầu tiên khi thu phải là **có cần xử lý dữ liệu này không?**. Dữ liệu thu thừa không trở nên phù hợp chỉ vì đã mã hóa và dán nhãn.

### Quy trình Product và Data phối hợp

1. PM mô tả **mục đích cụ thể** và giá trị người dùng.
2. Data Owner/Engineering liệt kê **trường, nguồn, tần suất, độ chi tiết và người nhận** dự kiến.
3. Privacy/Legal đánh giá **căn cứ, điều kiện xử lý, nhóm chủ thể và nghĩa vụ** tương ứng.
4. Security/Data Governance gắn **mức phân loại và biện pháp**.
5. Product ghi **những trường loại bỏ theo thiết kế** và tiêu chí cần xem lại.
6. Engineering triển khai **allowlist**, validation và test payload ở các điểm thu.
7. Khi thêm trường hoặc nguồn, kích hoạt **review thay đổi** thay vì tái sử dụng phê duyệt cũ một cách tự động.

### Ví dụ

Để lưu bài gần nhất, có thể cần mã khóa, mã bài và trạng thái gắn với tài khoản; không mặc định cần ngày sinh, địa chỉ nhà, GPS hay toàn bộ lần click. Nếu tính năng bảo mật riêng cần IP/log, hãy xác định **mục đích an toàn riêng**, quyền và thời hạn thay vì gộp vào “tiến độ học”.

## 13. Quy tắc sử dụng: mục đích không đi theo nhãn bảo mật

Một bảng có nhãn CONFIDENTIAL có thể phục vụ **nhiều mục đích tách biệt**, mỗi mục đích có điều kiện và người nhận khác nhau.

| Dữ liệu | Mục đích được đề xuất | Câu hỏi trước khi dùng |
|---|---|---|
| Email | Đăng nhập tài khoản. | Có cần cho xác thực/dịch vụ không, xử lý và thông báo thế nào? |
| Email | Tiếp thị khóa mới. | Căn cứ/lựa chọn riêng khi áp dụng là gì, người dùng rút lại ra sao? |
| Tiến độ khóa | Cho người học tiếp tục bài. | Có cần điểm từng câu hay chỉ mã bài/trạng thái? |
| Tiến độ khóa | Báo cáo chương trình doanh nghiệp. | Chương trình nào, đối tượng nào, quyền người nhận ở đâu? |
| Log truy cập | Bảo vệ tài khoản và chẩn đoán lỗi. | Có giới hạn mục đích, nội dung, người đọc và thời hạn không? |
| Log truy cập | Chấm năng suất lao động. | Đây có phải mục đích mới, có hợp lệ và tương xứng không? |
| Điểm AI | Gợi ý hỗ trợ học viên. | Có độ tin cậy, giới hạn kết quả và đường phản hồi không? |
| Điểm AI | Phân loại nhân sự. | Tác động đến cơ hội, căn cứ, quyền, người nhận và PIA/DPIA ra sao? |

**Sở hữu dữ liệu hoặc khả năng đọc nó không đồng nghĩa được dùng cho mọi mục đích.** Quy tắc nên gắn quyền sử dụng với `purpose_id` hoặc cơ chế tương đương, và có người đánh giá khi mục đích mở rộng đáng kể.

## 14. Quy tắc lưu trữ và bảo vệ thông tin

Các biện pháp lưu trữ phụ thuộc tính chất dữ liệu, mức tác động, hệ thống và rủi ro. Không nên viết chính sách rằng “chỉ RESTRICTED mới cần bảo mật”: dữ liệu cá nhân ở cấp khác vẫn phải được bảo vệ thích hợp.

### Các kiểm soát thường cần xem xét

- **Phân vùng và giới hạn quyền:** môi trường production/test, tenant, ứng dụng, kho BI, dữ liệu ticket.
- **Mã hóa truyền/lưu khi phù hợp:** cùng quy trình quản lý khóa và quyền truy xuất, không chỉ một checkbox cấu hình.
- **Quản lý secrets:** mật khẩu/token không lưu ở cột hoặc log thông thường; dùng cơ chế phù hợp.
- **Giảm dữ liệu trong log/APM:** tránh request body chứa số định danh, nội dung hỗ trợ, OTP, token.
- **Cấp quyền theo nhiệm vụ:** không cho mọi analyst, Support hoặc quản trị viên truy cập toàn bộ.
- **Chống sao chép ngoài kiểm soát:** download, email, clipboard, backup, export và môi trường thử nghiệm.
- **Kiểm soát toàn vẹn:** tránh dữ liệu sai kéo dài gây tác hại đối với cá nhân.
- **Quản lý bản sao và thời hạn:** xác định nơi nào giữ dữ liệu, ai chịu trách nhiệm và khi nào cần xử lý.

**Mã hóa và phân loại không giải quyết giới hạn mục đích.** Một đội có quyền giải mã vẫn có thể dùng dữ liệu ngoài mục đích đã đánh giá; do đó cần kết hợp kiểm soát sử dụng, đào tạo, giám sát và governance.

## 15. Quy tắc truy cập: ai được xem gì, để làm gì?

Quyền truy cập phải gắn **vai trò, bản ghi, phạm vi tenant/chương trình, mục đích và điều kiện**. Chỉ kiểm tra “đã đăng nhập” là không đủ.

| Người nhận | Có thể cần theo nhiệm vụ và điều kiện | Không tự được xem |
|---|---|---|
| Người học | Dữ liệu học và lựa chọn của chính họ. | Hồ sơ, điểm, ticket của người khác. |
| Quản trị viên doanh nghiệp A | Trường báo cáo khóa được phân công trong chương trình A theo quyền. | Khóa B2C tự mua, dữ liệu doanh nghiệp B, ticket hỗ trợ riêng tư. |
| Support | Dữ liệu tối thiểu để xử lý một trường hợp. | Toàn bộ tài khoản, thông tin xác minh hoặc lịch sử học không liên quan. |
| Analyst | Dữ liệu phân tích phù hợp về mức định danh và mục đích. | Bảng ánh xạ danh tính và hồ sơ nhạy cảm khi chỉ cần tổng hợp. |
| Security/Incident Response | Bằng chứng an toàn cần cho điều tra. | Quyền dùng log cho quảng cáo hoặc đánh giá nhân sự chưa được đánh giá. |
| Vendor gửi email | Địa chỉ đích, nội dung thông báo và mã cần gửi. | Điểm dự đoán, câu trả lời bài thi, giấy tờ xác minh. |
| Privacy/Legal/kiểm toán | Thông tin/bằng chứng cần cho chức năng đã xác định. | Quyền xem mọi dữ liệu gốc vô điều kiện. |

### Kiểm thử bắt buộc theo ngữ cảnh

- Tài khoản doanh nghiệp A sửa `tenant_id` trong request thành B: backend có từ chối không?
- Quản trị viên xuất CSV: bản xuất có cùng hạn chế với dashboard không?
- Một học viên có cả khóa cá nhân và khóa doanh nghiệp: có bị gộp sai do cùng email?
- Support dùng đường dẫn trực tiếp hoặc API khác: có xem được ticket ngoài vụ việc?
- Một quyền bị thu hồi: cache, phiên truy cập và token có phản ánh thay đổi phù hợp không?

**Nhãn phân loại là điều kiện bổ sung, không thay thế authorization cấp bản ghi.** Cả bảng đều CONFIDENTIAL nhưng hai tenant vẫn phải tách quyền truy cập.

## 16. Quy tắc chia sẻ và chuyển dữ liệu cho bên thứ ba

Khi dữ liệu đi đến nhà cung cấp hoặc tổ chức khác, cần xét **mục đích, vai trò, căn cứ/chế độ luật, người nhận, trường dữ liệu, điều kiện chuyển và toàn vòng đời**.

### Checklist trước khi bật một luồng chia sẻ

1. **Bên nhận là ai?** Bộ phận nội bộ, khách hàng B2B, processor theo chỉ dẫn, bên độc lập hoặc nhà thầu phụ?
2. **Vai trò từng bên theo hoạt động là gì?** Không suy ra chỉ từ nhãn hợp đồng.
3. **Mục đích cụ thể** của bên nhận; có mục đích độc lập như quảng cáo/huấn luyện AI không?
4. **Những trường nào cần?** Có thể gửi một mã/thuộc tính tối thiểu thay vì cả hồ sơ không?
5. **Quyền/căn cứ xử lý và điều kiện chia sẻ**, gồm yêu cầu chuyển dữ liệu khi áp dụng, đã được đánh giá chưa?
6. **Kênh truyền và quyền nhận** an toàn; có thể thay vì gửi email kèm file là cổng truy cập có xác thực không?
7. **Retention, xóa/trả dữ liệu, backup, subprocessor** và bằng chứng phối hợp được quy định thế nào?
8. Nếu cá nhân thực hiện quyền hoặc có sự cố, **ai thông báo và theo dõi kết quả**?

Trong những chế độ pháp lý phân biệt **controller** (bên quyết định mục đích/phương tiện xử lý) và **processor** (bên xử lý theo chỉ dẫn), cần xác định vai trò theo **hoạt động thực tế**, không chỉ tên hợp đồng hoặc nhãn công nghệ. Một nhà cung cấp có thể có vai trò khác nhau đối với các hoạt động khác nhau; điều kiện chia sẻ, xử lý theo chỉ dẫn và hỗ trợ quyền của chủ thể phải được đánh giá tương ứng.

### Tình huống sai

Đội Product gửi bản export có tất cả email, điểm, lịch sử hỗ trợ và điểm AI cho vendor chỉ để gửi lời nhắc học. Đây có thể là **quá rộng so với mục đích**, dù vendor cam kết mã hóa mạnh.

### Tình huống đúng hướng

Dịch vụ thông báo nhận một **payload tối thiểu theo data contract**, xử lý theo chỉ dẫn và phạm vi hợp lệ, được kiểm tra field allowlist, thời hạn và quyền. Hợp đồng tốt vẫn cần được đối chiếu với hành vi request/response thực tế.

## 17. Quy tắc với tài liệu tự do, tệp đính kèm và bản export

Những rủi ro lớn nằm ngoài các bảng đã gắn metadata: **CSV, Excel, PDF, ảnh màn hình, thư điện tử, ticket, tài liệu Google/Office, bản in và file xuất từ dashboard**.

### Nguyên tắc xử lý

- Phân loại **theo nội dung thực tế**, không theo đuôi tệp hoặc tên do người dùng đặt.
- Khi tạo bản export, **kế thừa ràng buộc cần thiết** về dữ liệu cá nhân, người nhận, mục đích và thời hạn; không tự “hạ cấp” vì đã thành CSV.
- Giảm cột và số bản ghi **trước khi xuất**, không chỉ che cột trong giao diện xem.
- Hạn chế chia sẻ link rộng, link không xác thực hoặc thời hạn không kiểm soát.
- Có phương án **thu hồi quyền truy cập, xử lý bản sao và theo dõi** khi bản export được tạo.
- Với tài liệu tự do, xem cả **nội dung nhúng, metadata, ghi chú, lịch sử phiên bản và ảnh chụp** nếu liên quan.
- Dùng kênh trao đổi thích hợp, không chuyển dữ liệu thật vào công cụ demo hoặc nhóm chat không phân quyền.

### Một anti-pattern

Dữ liệu trong database được gắn nhãn RESTRICTED, nhưng nhân viên tải xuống rồi lưu vào thư mục “Team shared” với tên `report_public_2026.csv`. Nhãn của nguồn **không tự biến thành biện pháp kỹ thuật** trong thư mục đích; chính sách cần xét chuỗi export → truyền → lưu → xóa.

## 18. Telemetry, log và dữ liệu dẫn xuất: không phải “phi dữ liệu cá nhân”

Dữ liệu do hệ thống tạo ra cũng có thể liên kết với con người:

| Nguồn | Ví dụ | Câu hỏi phân loại |
|---|---|---|
| **Access log** | IP, thời gian, account reference, endpoint. | Có thể nhận diện/liên kết tài khoản không? Mục đích an toàn và thời hạn? |
| **App event** | Lần click, bài mở, thiết bị, session ID. | Có tạo hồ sơ hành vi dài hạn, có cần mức chi tiết đó không? |
| **Analytics dataset** | Tổng hợp lượt học theo chương trình. | Nhóm có đủ lớn, có thể suy ra cá nhân qua bộ lọc không? |
| **Search index/cache** | Bản sao một phần hồ sơ người dùng. | Quyền, TTL và xóa có theo nguồn không? |
| **AI embedding/score** | Vector đại diện, điểm nguy cơ bỏ học. | Có liên kết người, suy ra thông tin riêng tư hoặc gây tác động? |
| **Training dataset** | Các bản ghi lịch sử/nhãn làm mục tiêu học. | Đã xem mục đích, nguồn, bên nhận, thời hạn và quyền chưa? |

Không được tự coi log là “dữ liệu kỹ thuật nên không thuộc privacy”. Đồng thời không mặc định mọi log phải xóa ngay: an toàn hệ thống có thể cần xử lý dữ liệu giới hạn theo căn cứ/mục đích phù hợp. Phải phân biệt **mục đích bảo mật** với **theo dõi hành vi hoặc đánh giá nhân sự**.

## 19. Phân loại dữ liệu suy luận và AI

Một model có thể tạo **dữ liệu mới về cá nhân**, dù đầu vào chỉ gồm những trường có vẻ phổ thông. Đầu ra có thể gây tác hại lớn khi được dùng để ra quyết định.

### Case: điểm nguy cơ bỏ khóa

- **Đầu vào:** trạng thái hoàn thành, thời điểm học, hạn khóa.
- **Đầu ra:** `dropout_risk_score` gắn với người học.
- **Ngữ cảnh:** đội hỗ trợ dùng để gửi gợi ý; sau đó HR muốn nhận để chọn người đào tạo nâng cao.

**Cần xem hai lớp phân loại:**

1. **Dữ liệu:** điểm suy luận có liên kết với người, độ tin cậy, khả năng sai và nhạy cảm theo tác động.
2. **Hoạt động:** mục đích hỗ trợ học khác với quyết định về cơ hội nhân sự; người nhận và hậu quả khác.

### Quy tắc quản trị đề xuất

- Không đưa điểm/embedding vào `PUBLIC` chỉ vì chúng là số hoặc vector không có tên.
- Không dùng đầu ra suy luận cho mục đích mới mà chưa đánh giá; **model card** không phải căn cứ pháp lý.
- Ghi **nguồn đặc trưng, version, Owner, người nhận, điều kiện xử lý, thời hạn và cách phản hồi lỗi**.
- Kiểm tra chất lượng dữ liệu, sai lệch và cách giải thích; không biến tương quan thành khẳng định nguyên nhân.
- Nếu hoạt động có thể tác động đáng kể tới cá nhân, xem nhu cầu **PIA/DPIA và điều kiện quyết định tự động theo luật áp dụng**.
- Thiết kế đường sửa dữ liệu gốc, xử lý kết quả lỗi thời và rủi ro tồn dư ở BI/vendor/model output.

## 20. Retention: nhãn không phải thời hạn lưu

Một chính sách sai thường viết: “Dữ liệu CONFIDENTIAL giữ 3 năm, RESTRICTED giữ 1 năm”. **Chỉ nhãn bảo mật không đủ để xác định thời hạn hợp lệ**; lịch giữ cần dựa trên mục đích, nhu cầu thực tế, điều kiện luật, loại dữ liệu và ngoại lệ.

| Dữ liệu | Mục đích | Mốc cần xác định | Điều cần kiểm tra |
|---|---|---|---|
| Tiến độ học | Tiếp tục học/chứng nhận theo chương trình. | Kết thúc khóa, tài khoản hoặc quan hệ chương trình theo rule đã phê duyệt. | Có nghĩa vụ giữ chứng nhận, ai nhận, khi nào hết nhu cầu? |
| Hồ sơ giao dịch | Thanh toán/hoàn tiền và nghĩa vụ chứng từ. | Mốc và tiêu chí theo nghĩa vụ thực tế. | Không dùng ngoại lệ chứng từ để giữ toàn bộ ticket/AI score. |
| Log an toàn | Phát hiện sự cố và bảo vệ tài khoản. | Kỳ chẩn đoán/an toàn và ngoại lệ điều tra hợp lệ. | Quyền, độ chi tiết, access logs và lịch giữ. |
| Ticket hỗ trợ | Giải quyết vấn đề. | Đóng vụ việc cộng tiêu chí lưu theo nhu cầu hợp lệ. | Đính kèm chứa dữ liệu nhạy cảm và bản sao vendor. |
| Dữ liệu analytics | Báo cáo theo mục đích đã đánh giá. | Kỳ phân tích và quy tắc xử lý nguồn/dẫn xuất. | Có thể tổng hợp hoặc giảm định danh sớm hơn không? |
| Điểm AI | Hỗ trợ theo mục đích riêng. | Hết thời hạn hữu ích của đầu ra/model theo điều kiện đã phê duyệt. | Không để điểm sai tiếp tục lan sang quyết định sau. |

### Một quy tắc lưu giữ đầy đủ cần

- Nhóm dữ liệu và mục đích.
- Chủ thể, Owner và hệ thống/bên nhận.
- Mốc bắt đầu và **thời hạn hoặc tiêu chí được phê duyệt**.
- Điều kiện ngoại lệ có căn cứ, người đánh giá và ngày rà soát.
- Hành động khi hết hạn: xóa, hạn chế hoặc ẩn danh phù hợp.
- Bằng chứng thực thi và cơ chế xử lý bản sao, backup, restore.
- Trigger khi mục đích, loại dữ liệu hoặc luật thay đổi.

**Không đặt số ngày giả định** trong chính sách lớp học rồi áp cho môi trường thật. Giá trị `TO_BE_APPROVED` nên được xem là **blocker cần giải quyết** cho hoạt động liên quan, không phải lịch lưu hợp lệ.

## 21. Xóa, khôi phục và xử lý bản sao

Dữ liệu có thể tồn tại trong **DB chính, cache, warehouse, file export, search index, tập huấn luyện, nhà cung cấp và backup**. Phân loại và retention cần được phổ biến qua các luồng ấy.

~~~mermaid
flowchart TD
    A["Source record và policy metadata"] --> B["DB chính"]
    A --> C["Events / warehouse"]
    A --> D["Search / cache"]
    A --> E["Vendor / export"]
    A --> F["Backup / restore"]
    G["Retention hoặc yêu cầu quyền"] --> H["Xác định phạm vi và ngoại lệ hợp lệ"]
    H --> B
    H --> C
    H --> D
    H --> E
    H --> F
    B --> I["Đối soát kết quả và bằng chứng"]
    C --> I
    D --> I
    E --> I
    F --> I
    I --> J["Phản hồi đúng trạng thái"]
~~~

### Kiểm soát cần có

1. Bản sao phải có **nguồn, mục đích, Owner, phạm vi xử lý và lịch giữ** hoặc mối liên hệ tới rule nguồn.
2. Khi mục đích kết thúc, chạy quy trình xóa/hạn chế/ẩn danh **trong phạm vi được đánh giá**, kể cả nơi cần đồng bộ.
3. Bản sao lưu có thể có điều kiện kỹ thuật/luật khác; cần **giới hạn truy cập/sử dụng, thời hạn, và áp lại quyết định khi restore** khi phù hợp.
4. Không khẳng định “đã xóa mọi nơi” chỉ vì API ở database chính trả thành công.
5. Ngoại lệ giữ dữ liệu phải **cụ thể và có căn cứ**, không biến thành “giữ vô thời hạn để tuân thủ”.

**Xóa dữ liệu là một quy tắc xử lý theo mục đích và pháp luật, không phải chỉ chuyển nhãn bảo mật từ CONFIDENTIAL sang ARCHIVED.**

## 22. Quyền của chủ thể dữ liệu và nhãn phân loại

Người dùng có thể có quyền yêu cầu được thông tin, truy cập, sửa, xóa, hạn chế, phản đối, rút đồng ý hoặc quyền khác **theo chế độ áp dụng**. Nhãn bảo mật nội bộ **không phải lý do tự động từ chối** một yêu cầu quyền hợp lệ.

| Yêu cầu | Phân loại giúp gì? | Cần làm thêm |
|---|---|---|
| **Truy cập/thông tin** | Xác định kho có dữ liệu cá nhân và mức bảo vệ khi cung cấp. | Xác minh, đánh giá quyền/phạm vi và bảo vệ dữ liệu người thứ ba. |
| **Sửa dữ liệu** | Tìm bảng nguồn và dữ liệu dẫn xuất có thể bị ảnh hưởng. | Xác minh thông tin đúng, đồng bộ và đối soát nơi nhận. |
| **Xóa dữ liệu** | Truy dữ liệu theo nguồn/mục đích/bản sao. | Xem căn cứ, ngoại lệ lưu hợp lệ, trạng thái job và phản hồi trung thực. |
| **Rút đồng ý** | Tìm những luồng phụ thuộc purpose/consent state. | Dừng phần xử lý tương ứng khi áp dụng, đồng bộ SDK/queue/vendor. |
| **Phản đối/hạn chế** | Xác định hệ thống có thể giới hạn cách dùng. | Xem điều kiện luật, quyền và hiệu lực trên downstream. |
| **Yêu cầu giải thích kết quả** | Định vị input/output model, version, Owner. | Giải thích có ý nghĩa, độ bất định và quyền khi pháp luật đòi hỏi. |

**Quyền được biết và bí mật bảo mật cần được cân bằng theo luật**: có thể hạn chế một số chi tiết kỹ thuật hoặc dữ liệu người khác, nhưng không thể dùng nhãn RESTRICTED như lý do chung để phủ nhận mọi thông tin bắt buộc phải cung cấp.

## 23. Mẫu metadata phân loại và xử lý

Một `data_catalog` hoặc `data_contract` nên giữ metadata đủ để đội vận hành biết **nhãn, lý do, mục đích, người nhận, lưu giữ và trách nhiệm**. YAML sau là **mô hình minh họa chưa được phê duyệt**, không phải chính sách có hiệu lực.

~~~yaml
dataset_id: learnhub_assigned_course_progress
service_name: SECURITY_DATA_PROTECTION_PRIVACY
governance_status: DRAFT_REQUIRES_REVIEW
data_owner: learning_data_owner
policy_owner: privacy_governance
description: progress_for_assigned_training_programs
identifiability:
  type: PERSONAL_INDIRECT
  linkage: learner_reference_maps_to_account
internal_security_classification: CONFIDENTIAL
sensitivity_review:
  context: employment_learning_record
  special_category_under_law: REVIEW_REQUIRED
data_subject_groups:
  - assigned_program_learners
processing_purposes:
  - id: TRAINING_PROGRESS
    justification: deliver_assigned_program
  - id: TRAINING_REPORTING
    justification: report_assigned_program_only
legal_basis_review: PENDING_CONTEXTUAL_REVIEW
data_fields:
  - learner_reference
  - tenant_reference
  - assigned_program_reference
  - course_reference
  - completion_state
excluded_from_this_dataset:
  - private_support_messages
  - personal_purchase_history
  - biometric_data
allowed_recipient_scopes:
  - learner_self
  - authorized_training_admin_in_assigned_program
allowed_uses:
  - resume_learning
  - report_assigned_program_completion
prohibited_without_new_review:
  - employee_performance_scoring
  - third_party_advertising
  - unrelated_model_training
retention:
  trigger: APPROVAL_REQUIRED
  duration_or_criteria: APPROVAL_REQUIRED
  exception_policy_ref: APPROVAL_REQUIRED
rights_workflow_ref: PRIVACY_REQUESTS
access_policy_ref: VERIFIED_ROW_LEVEL_AND_TENANT_SCOPE
sharing_review_ref: B2B_REPORTING_REVIEW
downstream_systems:
  - learning_db
  - authorized_reporting_pipeline
review_triggers:
  - new_field
  - new_recipient
  - purpose_change
  - model_training_request
  - retention_change
  - new_legal_context
~~~

### Cách đọc mẫu

- `PERSONAL_INDIRECT` thể hiện dữ liệu liên kết được với cá nhân qua mã.
- `CONFIDENTIAL` là mức bảo mật nội bộ; **không nói lên căn cứ pháp lý**.
- `TRAINING_PROGRESS` và `TRAINING_REPORTING` là **hai mục đích cần đánh giá**, không phải giấy phép dùng lại vô hạn.
- `APPROVAL_REQUIRED` và `PENDING_CONTEXTUAL_REVIEW` là **trạng thái chưa sẵn sàng**, không phải giá trị production.
- `allowed_recipient_scopes` yêu cầu **kiểm soát kỹ thuật theo bản ghi/chương trình**, không chỉ dựa vào lời mô tả.
- Khi thêm model AI, mục đích và đầu ra cần được xem lại, không tự kế thừa phạm vi phê duyệt cũ.

## 24. Quy tắc máy thực thi được: hỗ trợ, không thay thế đánh giá

Nhiều biện pháp có thể được mã hóa thành **policy-as-code**, ví dụ hạn chế ai xem một trường, test allowed consumer hoặc chặn export ngoài tenant. Nhưng **máy không tự xác định chính xác căn cứ pháp luật của mọi trường hợp**.

### Giả mã kiểm soát một yêu cầu export

~~~text
function authorizeExport(request, dataset, policy):
    if not authenticated(request.actor):
        return DENY("unauthenticated")

    if policy.governance_status != "APPROVED":
        return REVIEW("policy_not_approved")

    if not purposeAllowed(request.purpose, policy):
        return DENY("purpose_not_allowed")

    if not authorizedForTenantAndProgram(
        actor=request.actor,
        tenant=request.tenant,
        program=request.program
    ):
        return DENY("scope_not_authorized")

    if not recipientAllowed(request.recipient, request.purpose, policy):
        return DENY("recipient_not_allowed")

    allowedFields = approvedFieldsForPurpose(
        policy=policy,
        purpose=request.purpose,
        recipient=request.recipient
    )
    if not subset(request.requestedFields, allowedFields):
        return DENY("fields_outside_allowlist")

    if requiresSpecialReview(dataset, request):
        return REVIEW("human_review_required")

    return ALLOW_WITH_OBLIGATIONS(
        audit=minimizedAuditMetadata(request),
        transport=approvedSecureChannel(request),
        expiration=approvedExportRetention(request)
    )
~~~

**Giả mã không phải production code.** Hệ thống thật cần quản lý phiên/ủy quyền, chống IDOR/BOLA, độ tin cậy của request context, phân quyền từng record, khả năng thu hồi quyền, xử lý lỗi, audit an toàn và đúng thẩm quyền của bên ra quyết định. Không cho client tự khai rằng một yêu cầu đã được Legal phê duyệt.

### Một điểm cần hiểu

Quy tắc `purposeAllowed` chỉ có thể thực thi nếu tổ chức đã **xác định và phê duyệt purpose** bằng quy trình thích hợp. Việc máy trả `ALLOW` **không có nghĩa tự động đã đáp ứng mọi nghĩa vụ pháp luật**.

## 25. Xung đột giữa nhiều quy tắc xử lý

Trong môi trường thực tế, một bản ghi có thể chịu **nhiều điều kiện đồng thời**: luật, hợp đồng, chính sách bảo mật, mục đích, yêu cầu của chủ thể, retention exception, legal hold hoặc hạn chế theo chương trình B2B.

### Phương pháp giải quyết

1. Xác định **các yêu cầu bắt buộc theo luật** và nguồn áp dụng chính xác; không coi chính sách nội bộ có thể miễn trừ.
2. Xem **mục đích và quyền của người yêu cầu**, không chỉ nhóm bảo mật dữ liệu.
3. Đối chiếu **hợp đồng/quan hệ giữa các bên** trong phạm vi không trái luật.
4. Xác định **biện pháp giảm dữ liệu hoặc hạn chế sử dụng** phù hợp với đồng thời nhiều yêu cầu.
5. Chuyển xung đột không rõ sang **Privacy/Legal/Data Owner** thay vì tự giải bằng một công thức sắp thứ tự tuyệt đối.
6. Ghi **quyết định, căn cứ, phạm vi, người phê duyệt và trigger rà soát**.

### Ví dụ: xóa tài khoản và chứng từ giao dịch

Một cá nhân yêu cầu xóa dữ liệu. Tiến độ học và nội dung ticket có thể có lịch xử lý khác chứng từ giao dịch còn nghĩa vụ giữ hợp lệ. Không được suy ra “vì RESTRICTED nên không được xóa” hoặc “vì yêu cầu xóa nên mọi chứng từ phải bị hủy ngay”. Phải đánh giá **từng nhóm, căn cứ, thời hạn và ngoại lệ**; phần còn giữ cần có mục đích và quyền truy cập giới hạn.

### Ví dụ: điều tra sự cố

Log cần cho điều tra có thể có căn cứ giữ riêng, nhưng điều đó không cho phép tái dùng log cho tiếp thị hay giám sát nhân sự. Một `legal_hold` hoặc ngoại lệ hợp lệ phải **có điều kiện, phạm vi và thời điểm rà soát**, không chỉ là cờ vô thời hạn.

## 26. Ngoại lệ chính sách: không để trở thành đường tắt vĩnh viễn

Đôi khi có nhu cầu truy cập đặc biệt để xử lý sự cố, khôi phục dữ liệu hoặc thực hiện yêu cầu có căn cứ. Ngoại lệ phải **được quản trị và giới hạn**, không phải lý do bỏ qua phân loại.

| Trường ngoại lệ | Nội dung phải ghi |
|---|---|
| **Yêu cầu và bối cảnh** | Hành động nào không thể thực hiện theo quy tắc chuẩn, vì sao? |
| **Dữ liệu và mục đích** | Nhóm, bản ghi, hệ thống, thời gian, mục đích cụ thể. |
| **Người yêu cầu và người phê duyệt** | Vai trò, thẩm quyền và rủi ro xung đột lợi ích. |
| **Đánh giá pháp luật và quyền** | Có điều kiện bắt buộc hoặc hạn chế không thể miễn không? |
| **Phương án thay thế** | Có thể dùng dữ liệu giả, tổng hợp, giảm định danh hoặc quyền hẹp hơn không? |
| **Thời hạn và điều kiện kết thúc** | Quyền tạm thời tồn tại tới khi nào, ai thu hồi? |
| **Kiểm soát bổ sung** | Giám sát, hạn chế export, kênh an toàn, ghi bằng chứng tối thiểu. |
| **Hậu kiểm** | Đã thu hồi, xóa bản sao tạm và rà soát nguyên nhân chưa? |

**Phê duyệt của quản lý không thể hợp pháp hóa xử lý trái luật.** Nếu ngoại lệ xung đột điều kiện bắt buộc, phải đổi thiết kế hoặc từ chối hoạt động ấy, thay vì đặt trạng thái `APPROVED_EXCEPTION`.

## 27. Phân loại sự cố và tác hại tới cá nhân

Một sự cố liên quan dữ liệu không chỉ được phân cấp theo giá trị hệ thống hoặc số bản ghi. Cần xem **cá nhân có thể bị ảnh hưởng gì**, đặc biệt khi nội dung bị lộ, suy luận sai, chia sẻ ngoài ngữ cảnh hoặc tồn dư dữ liệu.

| Sự kiện giả định | Vì sao nhãn đơn lẻ chưa đủ? | Cần làm |
|---|---|---|
| Lộ danh sách email học viên một khóa nhạy cảm. | Dù chỉ là email, việc tham gia khóa có thể tiết lộ hoàn cảnh riêng. | Đánh giá người nhận, khả năng liên kết và tác hại. |
| Xuất nhầm điểm AI cho HR. | Sự cố có thể là **dùng sai người nhận/mục đích**, không phải hack. | Chặn chia sẻ, đánh giá tác hại và quy trình ứng phó phù hợp. |
| File giấy tờ xác minh bị gửi nhầm. | Nguy cơ mạo danh và tác hại kéo dài cao. | Chuyển Security/Privacy, bảo vệ dữ liệu, cân nhắc nghĩa vụ thông báo theo luật. |
| Log tài khoản lưu lâu không đúng lịch. | Chưa chắc có lộ dữ liệu nhưng tăng nguy cơ truy cập/dùng lại. | Đánh giá retention, nguồn, bản sao và giải pháp khắc phục. |
| Dashboard nhóm nhỏ cho phép suy ra điểm từng người. | “Dữ liệu tổng hợp” vẫn có rủi ro tái nhận diện. | Giới hạn chi tiết/bộ lọc, rà soát truy cập và nội dung công bố. |

Không tự kết luận nghĩa vụ thông báo sự cố chỉ từ mức RESTRICTED; quy trình pháp lý cần xem **sự kiện, dữ liệu, tác hại, luật áp dụng và điều kiện kích hoạt**. Đồng thời không chờ khiếu nại của người dùng mới xử lý một rủi ro đang diễn ra.

## 28. RACI trong quản trị phân loại và xử lý

Ma trận sau chỉ là ví dụ phân vai nội bộ; trách nhiệm thực tế phải được tổ chức phê duyệt. **R** = thực hiện; **A** = chịu trách nhiệm cuối cùng theo quản trị nội bộ; **C** = tham vấn; **I** = thông báo.

| Công việc | Data Owner / Business | Privacy / Legal | Security / Governance | Engineering / Data | Product / Ops |
|---|---|---|---|---|---|
| Xác định mục đích, giá trị, nhóm dữ liệu cần. | **A** | C | C | R/C | **R** |
| Đánh giá căn cứ pháp lý, quyền và nhóm bảo vệ. | C | **A/R** theo thẩm quyền | C | C | C |
| Định nghĩa taxonomy và chính sách xử lý. | C | C | **A/R** | C | C |
| Gắn nhãn cho dataset, chỉ định Owner. | **A/R** | C | C | **R** hỗ trợ kỹ thuật | C |
| Triển khai truy cập, schema, export, log, retention. | C | C | C | **A/R** | C |
| Phê duyệt ngoại lệ trong phạm vi có thẩm quyền. | C/A tùy trường hợp | C/A với điều kiện pháp luật | **R** điều phối | C | I |
| Kiểm thử điều kiện xử lý và bằng chứng. | C | C | **R** kiểm soát | **R** kỹ thuật | **A** readiness trong thẩm quyền |
| Theo dõi yêu cầu quyền và xử lý bản sao. | C | C/điều kiện | C | R theo hệ thống | **R** điều phối |
| Rà soát khi mục đích hoặc luật thay đổi. | **A** về mục đích | **R** pháp lý | **R** chính sách | C | R về tính năng |

**RACI không được dùng để chuyển nghĩa vụ pháp lý của tổ chức sang một nhân viên không có thẩm quyền.** Với trường hợp cụ thể, cần làm rõ ai có quyền quyết định phát hành, phê duyệt căn cứ, hoặc yêu cầu dừng xử lý.

## 29. Thay đổi chính sách và quản lý phiên bản

Dữ liệu biến đổi khi sản phẩm đổi. Governance cần có đường rà soát khi:

- Thêm trường hoặc nguồn dữ liệu.
- Chuyển từ mục đích hỗ trợ sang phân tích hoặc tiếp thị.
- Thêm báo cáo doanh nghiệp, người nhận hoặc nhóm quyền.
- Triển khai model mới, embedding, scoring hoặc suy luận.
- Thêm SDK, vendor, subprocessor hoặc điểm truyền dữ liệu.
- Mở thị trường/chế độ luật mới.
- Đổi retention rule, điều kiện xóa hoặc trạng thái backup.
- Phát hiện lỗ hổng phân quyền hoặc sự cố chia sẻ sai.
- Người dùng phản ánh thông báo, quyền hoặc quyết định tự động.
- Dữ liệu được tổng hợp, giảm định danh hoặc có yêu cầu hạ cấp nhãn.

### Một change record nên có

| Trường | Tác dụng |
|---|---|
| `policy_version` / `dataset_version` | Xác định quy tắc đang được áp dụng vào lúc nào. |
| `change_reason` | Vì sao thay đổi, chức năng nào cần? |
| `data_scope_diff` | Trường, bản ghi, nguồn hoặc độ định danh mới. |
| `recipient_scope_diff` | Bên nhận/consumer/tenant mới. |
| `legal_privacy_review` | Điều kiện xử lý cần đánh giá lại. |
| `security_controls_diff` | Truy cập, truyền, log, export, bảo mật. |
| `retention_and_rights_impact` | Bản sao, thời hạn, xóa và quyền chủ thể. |
| `tests_and_owner` | Bằng chứng, người thực thi và phê duyệt theo quy trình. |
| `rollback_or_mitigation` | Cách ngăn rủi ro nếu triển khai không đúng. |

**Không “hạ nhãn” để lách quyền export.** Thay đổi phân loại cần quyết định có cơ sở, không chỉ sửa YAML hoặc kéo thả file sang thư mục khác.

## 30. Kiểm thử chính sách thay vì chỉ kiểm tra tài liệu

Một chính sách có 100 trang vẫn không chứng minh API, báo cáo, SDK hoặc vendor đang tuân thủ. Cần **test cases theo đường xử lý dữ liệu thực**.

| Test ID | Kịch bản | Kết quả kỳ vọng |
|---|---|---|
| **POL-01** | Một bảng có ID học viên nhưng không có tên. | Vẫn được nhận diện là có thể liên kết tới cá nhân, không tự PUBLIC. |
| **POL-02** | Thêm điểm AI vào báo cáo. | Kích hoạt đánh giá mục đích, tác hại và người nhận; không kế thừa phê duyệt cũ tự động. |
| **POL-03** | Quản trị viên doanh nghiệp A export khóa của B. | Backend chặn cross-tenant; CSV không vượt scope. |
| **POL-04** | Một học viên có khóa B2C và B2B chung email. | Báo cáo B2B không chứa lịch sử tự mua ngoài phạm vi. |
| **POL-05** | API hiển thị ba trường nhưng response chứa thêm số điện thoại. | Test allowlist phát hiện và không chấp nhận dữ liệu thừa. |
| **POL-06** | Vendor gửi email nhận toàn bộ object học viên. | Policy chặn hoặc yêu cầu giảm payload và review. |
| **POL-07** | Dataset thiếu Owner hoặc retention rule. | Không tự gắn “đã phê duyệt”; đưa vào hàng chờ review. |
| **POL-08** | Người dùng rút đồng ý mục đích tùy chọn. | Những luồng phụ thuộc mục đích ấy thực hiện thay đổi theo điều kiện áp dụng. |
| **POL-09** | Job xóa DB chính thành công, BI và vendor còn dữ liệu. | Giữ trạng thái còn chờ, đối soát, không báo hoàn tất toàn bộ. |
| **POL-10** | Tệp CSV có nhãn PUBLIC nhưng chứa dữ liệu người học. | Dò nội dung, đánh giá lại nhãn và ngăn chia sẻ ngoài phạm vi. |
| **POL-11** | Nhân viên dùng log an toàn để chấm năng suất. | Kiểm soát purpose/approval phát hiện cách dùng ngoài phạm vi. |
| **POL-12** | Hai bản export từ nhóm rất nhỏ có thể ghép lại để suy ra cá nhân. | Review ngưỡng/bộ lọc và rủi ro tái nhận diện. |
| **POL-13** | Một ngoại lệ cấp quyền tạm kết thúc. | Quyền bị thu hồi, bản sao tạm được xử lý theo rule và có bằng chứng. |
| **POL-14** | Restore backup sau yêu cầu xóa. | Quy trình xử lý lại quyết định dữ liệu trong phạm vi phù hợp. |

**Không dùng dữ liệu cá nhân thật trong test khi có thể dùng dữ liệu giả/tổng hợp.** Khi cần thử nghiệm với dữ liệu thật, phải đánh giá mục đích và kiểm soát riêng.

## 31. Theo dõi hiệu lực của chính sách

Một dashboard governance nên giúp phát hiện **sai lệch giữa nhãn, mục đích và hành vi**. Không coi “100% dataset có nhãn” là đủ.

| Chỉ số | Câu hỏi quản trị | Cảnh báo |
|---|---|---|
| Tỷ lệ dataset có Owner, purpose và nguồn rõ. | Có thể truy trách nhiệm và đánh giá cần thiết không? | Gắn nhãn tự động không chứng minh nội dung chính xác. |
| Tỷ lệ trường mới qua review. | Có bỏ sót thay đổi schema/event không? | Số ticket review không thay kết quả kiểm thử. |
| Số payload ngoài allowlist. | API/SDK/export có gửi dư dữ liệu không? | Một lỗi nghiêm trọng có thể quan trọng hơn nhiều lỗi nhỏ. |
| Lỗi cross-tenant và quyền bản ghi. | Có tiết lộ dữ liệu sai người nhận không? | Không có lỗi phát hiện có thể do thiếu test. |
| Dataset thiếu retention hoặc chính sách hết hiệu lực. | Có nguy cơ lưu vô thời hạn không? | Không tự đặt một thời hạn chung theo mức nhãn. |
| Số bên nhận/vendor chưa xác minh mục đích. | Dữ liệu đang tới đâu, ai được sử dụng? | Hợp đồng ký không chứng minh payload đúng. |
| Hoạt động AI mới chưa được đánh giá. | Có dữ liệu suy luận hoặc mục đích mới chưa review? | Không chỉ xem số model. |
| Kết quả DSAR còn chờ ở downstream. | Có thể sửa/xóa đúng nơi và phản hồi thật không? | Ticket đóng không đồng nghĩa mọi bản sao đã xử lý. |
| Ngoại lệ quá hạn. | Quyền tạm và bản sao có bị duy trì vô hạn không? | Phải xem mức tác hại, không chỉ số lượng. |
| Lệch notice–system. | Cá nhân được thông tin đúng với xử lý thực tế không? | Một thay đổi kỹ thuật có thể làm nội dung cũ sai. |

### Đánh giá định kỳ bằng mẫu có rủi ro

Thay vì chỉ rà toàn bộ checkbox, có thể chọn một tập dữ liệu có **nhiều downstream hoặc chia sẻ B2B/AI**, truy từ nguồn đến export, retention, vendor và yêu cầu quyền. Ghi lại **bằng chứng thực thi**, Owner và việc khắc phục; ưu tiên theo tác hại với cá nhân, không chỉ độ dễ sửa.

## 32. Case study: phân loại báo cáo LearnHub

**Bối cảnh giả định:** LearnHub phục vụ tài khoản cá nhân B2C và chương trình đào tạo B2B. Khách hàng doanh nghiệp A yêu cầu báo cáo “toàn bộ hoạt động học tập của nhân viên để tối ưu nhân sự”. Product có sẵn dataset gồm mã học viên, email, khóa, trạng thái, điểm bài kiểm tra, thời điểm đăng nhập, ticket hỗ trợ và điểm AI nguy cơ bỏ khóa.

### 32.1. Tách mục đích và dữ liệu

| Nhóm | Mục đích có thể liên quan | Quyết định ban đầu |
|---|---|---|
| Trạng thái hoàn thành khóa được doanh nghiệp phân công. | Báo cáo chương trình trong phạm vi có quyền. | Xem xét cung cấp theo điều kiện và data contract đã xác minh. |
| Khóa học B2C tự mua. | Cung cấp dịch vụ cá nhân. | Không tự đưa vào báo cáo doanh nghiệp. |
| Điểm bài kiểm tra từng câu. | Đánh giá học tập theo mục đích cụ thể. | Không mặc định cần cho báo cáo hoàn thành. |
| Lịch đăng nhập chi tiết. | An toàn/telemetry theo mục đích riêng. | Không tự tái sử dụng để chấm năng suất. |
| Ticket hỗ trợ. | Giải quyết vấn đề cá nhân. | Không tự xuất cho quản trị viên chương trình. |
| Điểm AI nguy cơ bỏ khóa. | Hỗ trợ/đề xuất nếu được triển khai hợp lệ. | Đánh giá riêng tác động, sai lệch, người nhận và căn cứ. |

### 32.2. Phân loại nhiều chiều

Dataset nguồn có **dữ liệu cá nhân**, một số trường có thể gây tác động cao, và có nhiều **mục đích/người nhận** khác nhau. Vì vậy **không nên xuất nguyên dataset** rồi gắn `CONFIDENTIAL` và gửi cho quản trị viên A. Bản báo cáo cần được thiết kế lại theo **đúng mục đích được phép**, tenant, chương trình, cột, thời hạn và quyền.

### 32.3. Chính sách xử lý mục tiêu

- Endpoint chỉ trả **học viên thuộc chương trình A có quyền**; backend không tin `tenant_id` do client tự khai.
- Chỉ dùng các trường đã đánh giá cần thiết, ví dụ mã học viên theo chương trình và trạng thái hoàn thành.
- Không đưa khóa B2C, ticket, log an toàn hoặc điểm AI vào export mặc định.
- Nếu có tệp tải xuống, áp dụng kênh an toàn, giới hạn người nhận và kiểm soát bản sao hợp lý.
- Định nghĩa retention cho báo cáo, job xuất, BI và hợp đồng bên nhận.
- Giải thích cho học viên dữ liệu nào được báo cáo trong bối cảnh doanh nghiệp và các quyền liên quan.
- Nếu doanh nghiệp muốn đánh giá năng suất, đây có thể là **mục đích khác** cần đánh giá riêng; không tự mở rộng vì đã có dữ liệu.

### 32.4. Đường thực thi

~~~mermaid
flowchart TD
    A["Dataset nguồn: nhiều trường và mục đích"] --> B["Policy: purpose + tenant + field classification"]
    B --> C{"Có quyền và purpose báo cáo phù hợp?"}
    C -->|"Không"| D["Không xuất; review nhu cầu mới"]
    C -->|"Có"| E["Lọc record theo chương trình được cấp"]
    E --> F["Allowlist cột cần thiết"]
    F --> G["Report B2B được kiểm soát"]
    G --> H["Export an toàn và theo dõi bản sao"]
    H --> I["Retention, DSAR và đối soát"]
~~~

### 32.5. Kiểm chứng

Test với tài khoản mẫu có khóa cá nhân và khóa thuộc hai doanh nghiệp; thử API và CSV, sửa ID trong request, kiểm tra payload của vendor, xóa/hạn chế theo phạm vi có căn cứ và kiểm tra thông báo dành cho học viên. Nếu chỉ dashboard đúng mà tệp export còn lộ dữ liệu B2C thì **quy tắc xử lý vẫn thất bại**.

### 32.6. Quyết định khi chưa đủ thông tin

Giả sử đội chưa xác định được công ty A có quyền nhận điểm cá nhân chi tiết hoặc chưa có retention rule cho file export. **Không tự cho phát hành “tạm” vì nhãn đã gắn**. PM và Data Owner cần giảm phạm vi, Privacy/Legal đánh giá điều kiện, Engineering cập nhật contract và test; quyền phát hành theo quy trình tổ chức.

## 33. Những hiểu lầm thường gặp

1. **“CONFIDENTIAL nghĩa là có căn cứ pháp lý để thu.”** Nhãn bảo mật không tạo điều kiện xử lý hợp pháp.
2. **“Không có họ tên tức là ẩn danh.”** ID, cookie, IP, lịch sử và tổ hợp trường có thể tái nhận diện.
3. **“Tệp PUBLIC thì ai dùng thế nào cũng được.”** Thông tin cá nhân đã công khai vẫn có phạm vi xử lý và nghĩa vụ liên quan.
4. **“Dữ liệu mã hóa không cần xem purpose.”** Bảo mật không thay kiểm soát sử dụng.
5. **“Một bảng chỉ cần một nhãn.”** Trường khác nhau và dữ liệu kết hợp có thể tạo rủi ro mới.
6. **“Dữ liệu kỹ thuật không thuộc privacy.”** Log, event và telemetry có thể gắn cá nhân.
7. **“Phân loại xong là bất biến.”** Ghép dữ liệu, AI, vendor và thay mục đích cần review.
8. **“Có quyền vào warehouse nghĩa là được phân tích cho mọi mục đích.”** Quyền kỹ thuật không đồng nghĩa được tái sử dụng không giới hạn.
9. **“Khách hàng B2B trả tiền nên xem được mọi dữ liệu.”** Cần giới hạn theo chương trình, tenant, mục đích và quyền.
10. **“Ẩn cột trên UI là đủ.”** API, CSV, cache và log có thể vẫn truyền dữ liệu.
11. **“Vendor ký hợp đồng là xong.”** Cần kiểm tra payload, vai trò, bên nhận, thời hạn và xử lý thực tế.
12. **“RESTRICTED không cần trả lời yêu cầu truy cập.”** Nhãn không tự miễn nghĩa vụ đối với quyền hợp lệ.
13. **“Retention chỉ dựa vào mức bảo mật.”** Mục đích, luật và ngoại lệ mới là yếu tố quyết định.
14. **“Xóa database chính là xóa mọi nơi.”** Còn bản sao, warehouse, vendor, backup và tập dẫn xuất.
15. **“Một nhân viên quản lý có thể phê duyệt mọi ngoại lệ.”** Có điều kiện pháp luật không thể miễn trừ.
16. **“Classifier không phát hiện từ khóa nhạy cảm là an toàn.”** Nội dung ngữ cảnh, suy luận và data combination vẫn có rủi ro.
17. **“Điểm AI chỉ là con số nên không nhạy cảm.”** Kết quả có thể ảnh hưởng danh dự/cơ hội của cá nhân.
18. **“Bằng chứng là có file YAML.”** Metadata cần khớp hành vi API/event/export/job.
19. **“Nhóm nhỏ được tổng hợp là đã vô danh.”** Bộ lọc kết hợp có thể làm lộ từng cá nhân.
20. **“Thêm một policy chỉ làm chậm kỹ thuật.”** Quy tắc rõ có thể ngăn thiết kế lại tốn kém và giúp đội triển khai nhất quán.

## 34. Bài tập có lời giải

### Bài 1 — Cột không có tên

**Tình huống:** `learner_ref`, mã khóa và điểm được lưu trong bảng không có email/tên. Một analyst muốn công bố bảng là phi cá nhân.

**Gợi ý:** Kiểm tra khả năng liên kết qua bảng ánh xạ, ID ổn định và dữ liệu ngoài hệ thống. Có thể vẫn là dữ liệu cá nhân gián tiếp. Cần phân loại theo **bối cảnh và người nhận**, không chỉ thiếu trường tên.

### Bài 2 — Nhãn bảo mật và mục đích mới

**Tình huống:** log an toàn là CONFIDENTIAL. HR muốn xem để đánh giá giờ làm việc.

**Gợi ý:** Nhãn không quyết định sự phù hợp mục đích. Đây có thể là cách dùng mới cần xem căn cứ, tính tương xứng, quan hệ lao động, minh bạch, người nhận và tác hại. Không tự cấp quyền chỉ vì HR có tài khoản nội bộ.

### Bài 3 — Vendor xử lý email nhắc học

**Tình huống:** vendor cần gửi email, nhưng API gửi nguyên hồ sơ có số điện thoại, điểm bài thi và ticket.

**Gợi ý:** Thiết kế payload allowlist theo mục đích. Đánh giá vai trò vendor, điều kiện chia sẻ, bảo vệ truyền, retention và quyền. Chữ ký hợp đồng không biện minh cho trường thừa.

### Bài 4 — Kết hợp hai tập

**Tình huống:** một dashboard dùng dữ liệu tổng hợp theo nhóm 3 người và có bộ lọc lớp/ca học cho phép suy ra điểm cá nhân.

**Gợi ý:** Rủi ro tái nhận diện có thể xuất hiện dù mỗi bảng ban đầu ít chi tiết. Rà soát ngưỡng, bộ lọc, người nhận, cách công bố và bằng chứng về mức tổng hợp phù hợp.

### Bài 5 — Tự hạ cấp nhãn

**Tình huống:** đội phát triển đổi `classification: RESTRICTED` thành `INTERNAL` để đường export không cần phê duyệt.

**Gợi ý:** Đây là né kiểm soát. Phải đánh giá lại dựa trên nội dung, khả năng liên kết, tác hại, mục đích, người nhận và quy trình có thẩm quyền; không hạ nhãn chỉ để mở quyền.

### Bài 6 — Retention theo cấp nhãn

**Tình huống:** PM đề nghị giữ mọi dữ liệu CONFIDENTIAL trong 3 năm để dễ cấu hình.

**Gợi ý:** Một thời hạn chung có thể không phù hợp từng mục đích/nghĩa vụ. Phải xây retention schedule theo nhóm dữ liệu, trigger, luật và ngoại lệ, bao gồm hệ thống/bản sao.

### Bài 7 — Người học yêu cầu xóa

**Tình huống:** đã xóa dữ liệu ở Learning DB nhưng điểm suy luận còn trong BI và nhà cung cấp chưa phản hồi.

**Gợi ý:** Đọc quy tắc xử lý trên toàn luồng, đánh giá phạm vi quyền và ngoại lệ, đối soát downstream; không tuyên bố hoàn tất khi còn chờ. Nhãn không thay workflow.

### Bài 8 — AI score và doanh nghiệp

**Tình huống:** điểm nguy cơ bỏ khóa ban đầu dùng để gửi gợi ý cho học viên; doanh nghiệp yêu cầu dùng điểm làm thước đo kỷ luật.

**Gợi ý:** Có mục đích/người nhận/hệ quả mới; cần đánh giá căn cứ, tính cần thiết, tác hại, mô hình, minh bạch, quyền và PIA/DPIA khi phù hợp. Không kế thừa phê duyệt chỉ vì trường vẫn là CONFIDENTIAL.

### Bài 9 — Xác minh danh tính

**Tình huống:** hệ thống yêu cầu ảnh giấy tờ tùy thân để người dùng hỏi thông tin chung về cách rút đồng ý.

**Gợi ý:** Có dấu hiệu thu và xác minh quá mức. Có thể trả lời hướng dẫn chung không cần xác minh danh tính sâu; với thao tác nhạy cảm, kiểm tra tương xứng theo rủi ro và điều kiện luật.

### Bài 10 — Tự động phân loại sai

**Tình huống:** hệ thống classifier không nhận diện thông tin cá nhân trong ghi chú tự do nên gắn PUBLIC và tự đồng bộ lên trang trợ giúp.

**Gợi ý:** Không dùng auto-classification như quyết định pháp lý cuối cùng. Cần kiểm soát nội dung, review khi chưa chắc, tách môi trường/tài liệu hướng nội bộ và test xuất bản.

## 35. Checklist triển khai quy tắc phân loại và xử lý

- [ ] Đã có **taxonomy nhãn nội bộ** rõ ràng, và phân biệt nó với định nghĩa dữ liệu cá nhân/nhạy cảm theo luật?
- [ ] Có phân loại ở mức **trường, tập, tài liệu, bản sao và dữ liệu dẫn xuất** khi cần?
- [ ] Đã xem **nhận diện trực tiếp, gián tiếp, mã giả, liên kết, tổng hợp và tái nhận diện**?
- [ ] Mỗi dataset có **Owner, nguồn, mục đích, nhóm chủ thể và người nhận** được xác định?
- [ ] Các trường và sự kiện thu thập có **lý do cần thiết**, không giữ chỉ vì “có thể dùng sau”?
- [ ] Mục đích mới, AI hoặc bên nhận mới có **cơ chế review riêng**, không tự kế thừa nhãn cũ?
- [ ] Đã đánh giá **căn cứ/điều kiện pháp luật** liên quan, thay vì coi classification là giấy phép xử lý?
- [ ] Có quy tắc **Privacy by Default** và giới hạn hoạt động tùy chọn khi pháp luật yêu cầu?
- [ ] Có **authorization theo record, tenant, chương trình và nhiệm vụ** ở backend?
- [ ] API, event, log, export và vendor có **field allowlist** và test payload thật?
- [ ] Bản export và tài liệu tự do có **kiểm soát nội dung, người nhận, kênh và thời hạn**?
- [ ] Có xem **dữ liệu suy luận, embedding, AI output và tập huấn luyện** trong inventory?
- [ ] Nhà cung cấp có hợp đồng/điều kiện phù hợp, **mục đích, dữ liệu, subprocessor và đường xóa** được đánh giá?
- [ ] Retention được xác định theo **mục đích, nghĩa vụ và trigger**, không chỉ theo nhãn bảo mật?
- [ ] Các bản sao **DB/BI/cache/search/export/vendor/backup** có Owner và cơ chế đối soát khi xử lý?
- [ ] Quyền của cá nhân được thiết kế với **intake, xác minh, tìm dữ liệu, sửa/xóa/đối soát** theo điều kiện áp dụng?
- [ ] Có quy trình xử lý **xung đột, legal hold, ngoại lệ tạm và thu hồi quyền**?
- [ ] Có **RACI, policy version, change triggers và audit evidence**?
- [ ] Test đã bao phủ **cross-tenant, field leakage, SDK, AI, retention, policy exception và restore**?
- [ ] Metrics có đo **hiệu lực thực tế và tác hại với cá nhân**, không chỉ phần trăm dataset được dán nhãn?
- [ ] Không phát hành hoạt động còn **thiếu phê duyệt bắt buộc, Owner, mục đích hoặc biện pháp cần thiết**?
- [ ] Các trường hợp chưa chắc đã được gắn **REVIEW_REQUIRED** và giao người xử lý, thay vì tự hạ rủi ro?

## 36. Ghi nhớ

**Quy tắc phân loại và xử lý** không phải là một bảng màu sắc hoặc cách đặt nhãn tệp. Đó là cơ chế nối **bản chất dữ liệu và tác hại có thể xảy ra** với **mục đích được đánh giá, người nhận được phép, biện pháp bảo vệ, thời hạn và cách thực hiện quyền**. Nhãn nội bộ giúp tổ chức áp dụng kiểm soát nhất quán, nhưng không tự xác lập căn cứ pháp lý, không loại bỏ quyền của cá nhân và không thay thế đánh giá ngữ cảnh.

Hãy dùng chuỗi tư duy: **Dữ liệu gì → có liên kết tới ai → nhạy cảm trong bối cảnh nào → xử lý nhằm mục đích gì → ai được nhận → biện pháp nào áp dụng ở từng giai đoạn → giữ/xóa thế nào → bằng chứng gì chứng minh hệ thống làm đúng**. Khi một thay đổi thêm dữ liệu, đầu ra AI, nhà cung cấp hoặc mục đích, cần **xem lại cả nhãn lẫn quy tắc xử lý** thay vì chỉ sửa metadata.

**Ghi nhớ cuối:** Quản trị chính sách chỉ có giá trị khi Privacy by Design được thực thi trong API, luồng dữ liệu, phân quyền, thông báo, báo cáo, nhà cung cấp và hệ thống lưu/xóa — để **đúng dữ liệu, đúng mục đích, đúng người, đúng thời gian và có thể kiểm chứng**.
