# Label override

Trong chương **Phân loại thủ công** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **label override** là thao tác có kiểm soát cho phép người có thẩm quyền **thay thế một nhãn phân loại hiện tại hoặc nhãn do hệ thống đề xuất** bằng nhãn khác sau khi xem xét dữ liệu thực, mục đích, mức tác động và bằng chứng. Override có thể nhằm sửa lỗi phân loại tự động, khắc phục nhãn kế thừa không còn đúng đối với dữ liệu đã biến đổi, hoặc nâng mức bảo vệ khi phát hiện thông tin quan trọng bị bỏ sót.

Override không phải lệnh “bỏ chặn bằng mọi giá”. Nhãn xác định cách bảo vệ tài sản; quyền chia sẻ, điều kiện pháp lý, retention và trách nhiệm với bản sao vẫn phải được kiểm tra độc lập. Một dữ liệu đang mang nhãn **Restricted** không thể tự trở thành **Public** chỉ vì người dùng muốn gửi email ra ngoài. Ngược lại, một tài liệu công khai được phân loại nhầm là Restricted có thể cần sửa để tránh cản trở công việc hợp lệ, nhưng việc sửa phải đủ căn cứ, có dấu vết và không vô hiệu hóa kiểm soát bắt buộc.

> **Nguyên tắc:** Override là **quyết định quản trị có phạm vi, lý do, thẩm quyền, hiệu lực và khả năng kiểm chứng**, không phải một nút bấm thay thế mọi chính sách. Cần phân biệt nhãn do mô hình dự đoán, nhãn đã phê duyệt, nhãn hiển thị trong giao diện và biện pháp thực thi thực tế ở từng hệ thống.

Bài học tập trung vào cách thiết kế quy trình manual override, tiêu chí nâng/hạ nhãn, phê duyệt, xử lý bất đồng với classifier hoặc DLP, lan truyền thay đổi tới dữ liệu dẫn xuất và quản lý hậu quả ở log, backup, môi trường test, retention và xóa dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa label override và phân biệt nó với label correction, reclassification, declassification và ngoại lệ chia sẻ.
2. Xác định **khi nào cần con người can thiệp**, ai được đề xuất, ai được phê duyệt và ai thực thi.
3. Đánh giá riêng hậu quả **Confidentiality (C), Integrity (I), Availability (A)** cùng các tag nghĩa vụ theo phạm vi áp dụng.
4. Thiết kế yêu cầu override có nhãn trước/sau, phạm vi, lý do, bằng chứng, người duyệt, thời điểm và điều kiện rà soát.
5. Xử lý trường hợp mô hình ML, nhãn kế thừa, dữ liệu thực tế và quy tắc DLP không nhất quán.
6. Tránh dùng override để lách chính sách, xóa dấu vết, mở quyền quá rộng hoặc tự hợp thức hóa việc xử lý dữ liệu.
7. Áp thay đổi đúng phạm vi và kiểm tra **propagation, enforcement, audit**, kể cả trong bản sao, email, file export, API, ETL và hệ thống ngoài.
8. Phân biệt hiệu lực của override nhãn với retention, legal hold, masking, minimization và yêu cầu xóa.
9. Xây quy trình rollback, xử lý sự cố và đánh giá lại sau thay đổi schema, mục đích, bên nhận hoặc luật áp dụng.
10. Thiết kế các bài kiểm thử và chỉ số giám sát chất lượng override.

## 2. Label override thực chất thay đổi điều gì?

Một tài sản có thể trải qua nhiều trạng thái:

- **Original/source label:** nhãn từ dữ liệu nguồn hoặc chủ sở hữu tài sản.
- **Inherited label:** nhãn được truyền qua copy, export, join, email attachment hoặc pipeline.
- **Suggested label:** nhãn mà bộ rule/ML classifier đề xuất.
- **Effective label:** nhãn hiện đang được hệ thống dùng để áp chính sách.
- **Approved label:** nhãn đã được quyết định theo thẩm quyền của tổ chức.
- **Pending override:** đề nghị thay đổi chưa được duyệt hoặc chưa triển khai.

Một trường hợp đơn giản:

~~~text
Nguồn:             orders.delivery_contact
Nhãn đã phê duyệt: CONFIDENTIAL
ML gợi ý:          INTERNAL
Yêu cầu người dùng: chuyển thành PUBLIC để gửi đối tác

Kết luận cần xem:
  - ML gợi ý chưa phải nhãn chính thức.
  - Việc chia sẻ cho đối tác là quyết định riêng.
  - Không có căn cứ hạ nhãn dữ liệu gốc chỉ vì cần gửi.
  - Có thể gửi một tập con tối thiểu qua kênh được phép
    mà vẫn giữ nhãn CONFIDENTIAL.
~~~

Nếu quy trình cho phép người dùng chọn Public trên giao diện rồi lập tức tắt DLP, hệ thống đã đánh đồng **nhãn**, **quyền** và **ngoại lệ**. Đây là lỗ hổng thiết kế.

### 2.1. Bốn khái niệm không được nhập làm một

| Khái niệm | Điều thay đổi | Ví dụ | Kiểm soát cốt lõi |
|---|---|---|---|
| **Label correction** | Sửa nhãn vốn sai so với dữ liệu và rubric | Thông cáo đã duyệt bị gắn Restricted do false positive | Kiểm tra tài liệu, nguồn công bố và người duyệt |
| **Reclassification** | Đánh giá lại khi dữ liệu, mục đích, quy mô hoặc ngữ cảnh đổi | Bảng mới thêm trường sức khỏe | C/I/A, tag nghĩa vụ và kiểm tra bản sao |
| **Declassification/downgrade** | Xác nhận đầu ra không còn cần mức bảo vệ cao như trước | Báo cáo đã tổng hợp, kiểm tra suy ngược và được duyệt | Bằng chứng giảm thông tin và phê duyệt chặt |
| **Policy exception/controlled sharing** | Cho phép hành động cụ thể có điều kiện mà không thay nhãn | Gửi hồ sơ Confidential cho đối tác xử lý đã duyệt | Mục đích, người nhận, trường, thời hạn, audit |

Trong thực tế, “override” có thể bao trùm các thao tác sửa nhãn này ở một giao diện. Nhưng **record và workflow phải lưu đúng loại quyết định**. Nếu ngoại lệ được lưu như hạ nhãn, tài sản sẽ tiếp tục bị xử lý theo mức thấp trong các luồng không liên quan.

### 2.2. Override không sửa lại sự thật lịch sử

Nếu một tài liệu đã bị chia sẻ trước khi phát hiện nhãn sai, đổi nhãn hôm nay không xóa các bản sao đã phát tán hoặc làm những hành động trước đó hợp lệ trở lại. Cần giữ lịch sử, xác định khoảng thời gian bị sai nhãn, nơi đã nhận dữ liệu và có cần xem xét sự cố hay không.

## 3. Nhãn nào được phép override?

Hầu hết tổ chức có thang nhãn nội bộ, ví dụ:

~~~text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
~~~

Đây là **thang minh họa**, không phải danh mục pháp lý bắt buộc. Một hệ thống có thể dùng nhãn theo ba mức hoặc nhiều chiều khác nhau.

### 3.1. Mức tác động C/I/A phải được giữ riêng

Một nhãn tổng hợp có thể che khuất tác động từng thuộc tính:

| Dữ liệu | C | I | A | Điều override phải xem |
|---|---|---|---|---|
| Thông báo công khai đã duyệt | Thấp | Có thể cao | Tùy nhu cầu | Hạ hạn chế đọc không được mở quyền sửa |
| Địa chỉ và thông tin liên hệ giao hàng | Đáng kể | Đáng kể | Theo giờ vận hành | Mức ảnh hưởng lộ/sửa khác nhau |
| Khóa quản trị dịch vụ | Cao/rất cao | Cao/rất cao | Tùy quyền phục hồi | Không hạ vì chuỗi ngắn hoặc đã mã hóa |
| Báo cáo tổng hợp được kiểm tra suy ngược | Có thể thấp hơn nguồn | Có thể cao nếu dùng để ra quyết định | Tùy tần suất | Đánh giá riêng đầu ra, không sửa nhãn nguồn |
| Backup toàn bộ khách hàng | Có thể cao do quy mô | Cao nếu dùng để phục hồi | Theo mục tiêu khôi phục | Bản sao có impact riêng theo phạm vi |

Đừng lấy trung bình C/I/A để hạ nhãn. Một chiều tác động nghiêm trọng có thể quyết định yêu cầu bảo vệ, nhưng chính sách tổng hợp phải là chính sách được phê duyệt.

### 3.2. Nhãn nội bộ và nghĩa vụ pháp lý là hai lớp

Tài sản có thể mang các tag như **personal_data**, **special_category_candidate**, **contractually_restricted** hoặc **payment_data_candidate**. Những tag này cần được xác minh theo luật/tiêu chuẩn/hợp đồng và vai trò thực tế; chúng không nhất thiết là cấp thấp/cao trên cùng một thang.

Nếu hạ nhãn Confidential xuống Internal sau khi đã biến đổi dữ liệu, **không được tự động xóa tag pháp lý** nếu đầu ra vẫn thuộc phạm vi nghĩa vụ. Ngược lại, nếu dữ liệu đã thực sự được ẩn danh trong bối cảnh phù hợp, việc điều chỉnh tag cần đánh giá độc lập, có bằng chứng và thẩm quyền.

### 3.3. Không dùng override làm cơ sở xử lý

Một đơn vị có thể ký hợp đồng với đối tác, nhưng điều đó không cho phép hạ nhãn mọi thông tin để gửi đi. Việc được xử lý và chia sẻ phụ thuộc **mục đích, điều kiện áp dụng, vai trò các bên và phạm vi dữ liệu**, không chỉ nhãn.

## 4. Khi nào người dùng có lý do đề nghị override?

Một số trường hợp hợp lệ hoặc đáng điều tra:

1. **False positive từ rule/ML:** một mẫu giả lập giống số định danh bị gắn Restricted.
2. **False negative:** mô hình bỏ sót tệp đính kèm, chuỗi email cũ hoặc mã liên kết tới người thật; người dùng đề xuất nâng nhãn.
3. **Nhãn kế thừa không còn mô tả đầu ra:** tệp nguồn Confidential được tổng hợp và kiểm tra suy ngược, tạo sản phẩm mới ít nhạy cảm hơn.
4. **Sai phạm vi:** nhãn của cả database được dùng cho một view chỉ chứa phần thông tin đã được phép công bố.
5. **Thay đổi nghiệp vụ:** tài liệu chưa công bố trở thành thông cáo được phê duyệt phát hành.
6. **Phát hiện nguồn mới:** file tưởng Internal thực tế chứa dữ liệu đối tác chịu cam kết bảo mật.
7. **Rà soát định kỳ:** taxonomy hoặc rubric mới khiến nhãn cũ không còn phù hợp.
8. **Sự cố/điều tra:** cần nâng nhãn tạm để ngăn phát tán khi đang xác minh.
9. **Lỗi metadata khi chuyển hệ thống:** nhãn bị rơi hoặc được ánh xạ sai giữa hai nền tảng.
10. **Bất đồng giữa owner và hệ thống:** nguồn dữ liệu có nhãn chính thức khác dự đoán của classifier.

**Không phải lý do đủ:** “DLP đang chặn công việc”, “đối tác yêu cầu”, “muốn giảm số cảnh báo” hoặc “data đã mã hóa”. Những vấn đề này có thể cần sửa luồng nghiệp vụ, cấp quyền chia sẻ có kiểm soát hoặc điều chỉnh cấu hình, nhưng không tự chứng minh mức nhãn sai.

## 5. Hướng thay đổi: nâng, hạ, giữ hoặc tách phạm vi

| Loại yêu cầu | Rủi ro chính | Cách xử lý điển hình |
|---|---|---|
| **Upgrade:** Internal → Confidential | Nếu chậm áp, dữ liệu có thể tiếp tục bị lộ | Cho phép áp bảo vệ tạm có thời hạn, thông báo owner và xác minh |
| **Downgrade:** Restricted → Internal | Hạ sai khiến quyền/export rộng hơn | Yêu cầu bằng chứng mạnh, review độc lập và kiểm chứng đầu ra |
| **Correction cùng mức:** sửa metadata/type/tag | Dữ liệu vẫn có thể chịu nghĩa vụ khác | Xác minh thay đổi và lưu audit |
| **No change:** bác đề nghị | Người dùng có thể tìm cách bypass | Giải thích có căn cứ, cung cấp quy trình xử lý hợp lệ |
| **Split:** tách dataset thành hai output nhãn khác nhau | Nhầm bản tách với nguồn, bỏ sót dữ liệu còn lại | Định danh asset mới, lineage và nhãn riêng |
| **Temporary protective classification** | Nhãn tạm bị giữ mãi hoặc bị coi đã duyệt | Owner, expiry/review date, kiểm soát tạm và rà soát |
| **Controlled access exception** | Biến ngoại lệ thành hạ nhãn toàn cục | Quyền theo action, người nhận, mục đích và thời hạn |

### 5.1. Vì sao nâng nhãn có thể ưu tiên xử lý nhanh?

Nếu người quản trị phát hiện một file gắn Public nhưng chứa dữ liệu liên hệ số lượng lớn, tiếp tục công bố trong lúc chờ nhiều vòng duyệt có thể làm hậu quả tăng. Hệ thống có thể áp **biện pháp tạm hạn chế chia sẻ** ngay theo quy trình sự cố, đồng thời mở hồ sơ review chính thức.

Điều này không có nghĩa bất kỳ ai cũng được sửa nhãn đã phê duyệt vĩnh viễn. Cần phân biệt **quyền báo nguy cơ**, **quyền áp bảo vệ tạm** và **quyền phê duyệt nhãn cuối**.

### 5.2. Vì sao hạ nhãn cần thẩm định chặt hơn?

Một lần hạ nhãn sai có thể tự động mở rộng người đọc, cho phép gửi email ngoài hoặc bỏ cảnh báo DLP. Vì vậy, một yêu cầu downgrade nên có:

- Nguồn và nhãn đã được xác minh.
- Tài sản đầu ra, trường/bản ghi và bản sao được yêu cầu thay nhãn.
- Mô tả phép biến đổi hoặc lý do kết luận nhãn trước sai.
- Đánh giá khả năng liên kết, suy ngược hoặc khôi phục thông tin.
- C/I/A đầu ra và các tag nghĩa vụ còn áp dụng.
- Mục đích, người nhận dự kiến và điều kiện sử dụng.
- Kết quả kiểm thử kỹ thuật, người phê duyệt độc lập và audit.

### 5.3. Khi không phải hạ nhãn, hãy giữ nhãn và xin quyền chia sẻ

Ví dụ hồ sơ khách hàng Confidential cần gửi cho đơn vị giao vận để thực hiện vận đơn. Nên tạo **payload tối thiểu**, xác định bên nhận, dùng API/luồng được duyệt và giữ nhãn đúng trên dữ liệu. Đổi cả kho khách hàng thành Public chỉ để vượt DLP là sai bản chất.

## 6. Phạm vi của override phải chính xác

Một quyết định nhãn có thể áp ở các cấp:

- **Field/column:** một trường cụ thể.
- **Row/record:** một bản ghi hoặc tập bản ghi có điều kiện.
- **Dataset/table:** toàn bộ tập ở một phiên bản hoặc phạm vi dữ liệu.
- **View/query result:** đầu ra đã giới hạn trường, hàng và quyền.
- **File/document:** đối tượng có thể chứa cả phần ẩn và metadata.
- **Email/message:** body, quoted history, attachment, link được truy cập.
- **Pipeline output:** dữ liệu sau biến đổi theo một phiên bản job.
- **Container:** mức bảo vệ của folder, bucket hoặc hệ thống lưu.
- **Time-bounded distribution:** một bản phát hành cho đối tượng nhận cụ thể.

**Một override cho output không tự sửa nhãn source.** Nếu một báo cáo tổng hợp được duyệt Internal, bảng giao dịch gốc vẫn có thể là Confidential hoặc Restricted. Hãy tạo asset ID riêng cho báo cáo, lưu lineage và quyết định của nó.

### 6.1. File chứa nhiều phần

Một file XLSX có sheet công khai và sheet chứa danh sách khách hàng. Không được hạ nhãn cả workbook vì sheet đầu tiên chỉ có số liệu tổng hợp. Cần xem sheet ẩn, comment, công thức, vùng dữ liệu, ảnh và metadata có thể truy xuất.

Tương tự, PDF che văn bản bằng hình chữ nhật nhưng còn text layer không phải đã redaction an toàn. Chỉ xem hình ảnh hiển thị không đủ để quyết định override.

### 6.2. Quy mô và khả năng liên kết

Một mã khách hàng tưởng không định danh có thể liên kết tới CRM. Một báo cáo theo nhóm nhỏ có thể tiết lộ người duy nhất trong nhóm. Khi hạ nhãn, cần đánh giá khả năng liên kết với **nguồn dữ liệu mà người nhận thực tế có thể tiếp cận**, không chỉ xem file cô lập.

### 6.3. Quyền hạn theo đối tượng chứa

Nếu file được hạ nhãn nhưng bucket chứa nó vẫn có quyền hạn chế, không phải tự động mở bucket. Ngược lại, một tài sản Confidential được đưa vào folder Internal không làm tài sản thành Internal. Môi trường đích phải đáp ứng yêu cầu bảo vệ của nội dung.

## 7. Ai được đề xuất, phê duyệt và thực thi?

Quản trị tốt tách các hành động:

| Vai trò | Trách nhiệm |
|---|---|
| **Người dùng/author** | Phát hiện nhãn có vẻ sai, gửi yêu cầu và cung cấp lý do |
| **Data owner** | Xác nhận mục đích, hậu quả nghiệp vụ và quyết định theo thẩm quyền |
| **Data steward** | Duy trì data dictionary, label taxonomy, lineage, hồ sơ review |
| **Data custodian** | Triển khai thay đổi nhãn/quyền ở hệ thống và kiểm chứng các bản sao |
| **Security** | Cung cấp rubric C/I/A, kiểm tra khả năng bỏ sót và kiểm soát DLP |
| **Privacy/Legal/Compliance** | Xác minh nghĩa vụ áp dụng, giới hạn chia sẻ và điều kiện ngoại lệ |
| **Approver độc lập** | Kiểm tra yêu cầu hạ nhãn hoặc công bố theo mức rủi ro |
| **ML/Data science** | Phân tích false positive/false negative, model drift và phản hồi gán nhãn |

**Data owner**, **steward** và **custodian** là vai trò quản trị nội bộ; không tự động tương đương với các tư cách pháp lý như controller/processor theo luật áp dụng.

### 7.1. Quy tắc bốn mắt (four-eyes principle)

Với downgrade tác động cao, người đề nghị không nên là người duy nhất phê duyệt. Có thể yêu cầu Data owner cùng Security hoặc người có thẩm quyền độc lập tùy chính sách.

Quy tắc này không chỉ là “hai lần bấm Approve”. Người duyệt cần đọc phạm vi, bằng chứng, xem kết quả biến đổi và có quyền từ chối. Hệ thống phải kiểm tra danh tính, phân quyền và ngăn cùng một người sử dụng hai tài khoản để vượt quy trình theo khả năng áp dụng.

### 7.2. RACI minh họa

| Hoạt động | Requester | Data owner | Security | Privacy/Legal | Custodian |
|---|---|---|---|---|---|
| Phát hiện sai nhãn và tạo yêu cầu | R | C | C | C khi liên quan | I |
| Xác minh nội dung và mục đích | C | A/R | C | C | R về hệ thống |
| Phân tích impact C/I/A | I | A | R | C | C |
| Đánh giá tag nghĩa vụ | I | C | C | A/R theo quy trình | I |
| Quyết định downgrade | I | A theo thẩm quyền | C/đồng phê duyệt khi yêu cầu | C | I |
| Áp nhãn/quyền vào hệ thống | I | A về yêu cầu | C | C | R |
| Kiểm tra propagation và enforcement | I | A | R kiểm tra | C | R triển khai |
| Rà soát hết hiệu lực, rollback | C | A | R tham vấn | C | R thao tác |

RACI chỉ là mẫu. Với tổ chức có quy định riêng, cần định nghĩa một đầu mối chịu trách nhiệm cuối cùng cho từng quyết định, thay vì suy từ chức danh.

## 8. Quy trình label override từ đề nghị tới hoàn tất

~~~mermaid
flowchart TD
    A["Phát hiện nhãn có thể sai"] --> B["Tạo yêu cầu + asset ID + phạm vi"]
    B --> C["Thu thập nhãn nguồn, lineage, dữ liệu được phép xem"]
    C --> D["Đánh giá C/I/A, nghĩa vụ, mục đích, người nhận"]
    D --> E{"Loại thay đổi?"}
    E -->|Nâng bảo vệ| F["Bảo vệ tạm khi cần + review"]
    E -->|Hạ hoặc sửa nhãn| G["Kiểm chứng nội dung và bằng chứng"]
    E -->|Chỉ cần chia sẻ| H["Giữ nhãn; đánh giá ngoại lệ chia sẻ"]
    F --> I["Phê duyệt theo thẩm quyền"]
    G --> I
    H --> I
    I --> J{"Đủ điều kiện?"}
    J -->|Không| K["Từ chối / yêu cầu bổ sung / giữ nguyên"]
    J -->|Có| L["Ghi quyết định có version và phạm vi"]
    L --> M["Áp thay đổi tại nơi được duyệt"]
    M --> N["Kiểm tra quyền, DLP, bản sao, downstream"]
    N --> O{"Thực thi đúng?"}
    O -->|Không| P["Rollback / bảo vệ tạm / xử lý lỗi"]
    O -->|Có| Q["Đóng hồ sơ, audit và đặt review trigger"]
~~~

### Bước 1 — Định danh chính xác tài sản

Dùng asset ID, hệ thống, phiên bản dữ liệu, loại đối tượng và scope. Không để biểu mẫu chỉ ghi “file dự án” hoặc “thư khách hàng” vì có thể có nhiều bản.

### Bước 2 — Thu thập nhãn hiện hành và provenance

Xem nhãn nguồn, nhãn kế thừa, nhãn ML đề xuất, kết quả DLP và trạng thái phê duyệt. Lưu cả **policy version** và **model version** nếu hệ thống tự động tham gia.

### Bước 3 — Mô tả lý do đổi nhãn

Yêu cầu người đề nghị xác định **thực tế nào chứng minh nhãn đang sai hoặc ngữ cảnh đã thay đổi**, không chỉ “cần gửi gấp”. Có thể đính kèm tham chiếu tới bằng chứng trong kho có phân quyền.

### Bước 4 — Đánh giá tác động và nghĩa vụ

Đánh giá C/I/A, khả năng suy ngược, quy mô, người nhận, vai trò các bên, ràng buộc pháp lý/hợp đồng và những trường còn tồn tại. Không suy nhãn từ tên folder hay độ dài dữ liệu.

### Bước 5 — Chọn đúng loại quyết định

Nếu cần chia sẻ dữ liệu đúng nhãn qua kênh được phép, hãy dùng workflow controlled sharing. Nếu là sửa nhãn, hạ nhãn hoặc phân loại lại vì phép biến đổi, phải có decision record thích hợp.

### Bước 6 — Phê duyệt

Xác minh người có thẩm quyền, nguyên tắc bốn mắt nếu cần, phạm vi và ngày hiệu lực. Không cho phép một quyền admin kỹ thuật tự thay thế phê duyệt nghiệp vụ/pháp lý.

### Bước 7 — Áp và kiểm chứng

Custodian cập nhật nhãn tại đúng đối tượng và kiểm tra **enforcement**: IAM, export, DLP, email, API, storage, cache, search, downstream. Nếu metadata đã thay mà quyền chưa đổi, trạng thái chưa hoàn tất.

### Bước 8 — Theo dõi và rà soát

Ghi điều kiện tái đánh giá khi schema, dữ liệu, mô hình, bên nhận, mục đích hoặc chính sách đổi. Với override tạm, dùng **expiry hoặc review deadline rõ ràng**; không biến temporary thành permanent do quên theo dõi.

## 9. Phân biệt ba trạng thái: requested, approved, effective

Một hệ thống workflow nên ghi tối thiểu:

~~~text
REQUESTED:
  Người dùng đã gửi yêu cầu, chưa đổi nhãn thực thi.

APPROVED:
  Người có thẩm quyền đồng ý trong scope xác định.

EFFECTIVE:
  Hệ thống đã áp đúng quyết định, qua kiểm chứng triển khai.

EXPIRED/REVOKED/SUPERSEDED:
  Quyết định không còn là nguồn điều khiển hiện hành.
~~~

Điểm quan trọng: **approved không đồng nghĩa effective**. Nếu một API không hỗ trợ sensitivity label hoặc file được export ra định dạng làm mất metadata, cần cơ chế bù hoặc dừng chia sẻ đến khi bảo vệ ở đích đáp ứng chính sách.

### 9.1. Xử lý lỗi trạng thái

Ví dụ nhãn đã được đổi trong data catalog nhưng một bản download cũ vẫn có quyền công khai. Không đánh dấu hoàn tất. Cần đối chiếu bản copy, quyền thực tế và xem xét yêu cầu thu hồi/khắc phục.

### 9.2. Tính nhất quán khi có yêu cầu cạnh tranh

Hai người cùng yêu cầu override một tài sản:

- Yêu cầu A muốn hạ Confidential → Internal.
- Yêu cầu B phát hiện trường mới khiến cần nâng → Restricted.

Nếu A được duyệt trên phiên bản cũ, không được áp bừa lên bản hiện tại. Sử dụng **optimistic concurrency/version check**: quyết định chỉ có hiệu lực đối với asset version, source label version và policy version đã đánh giá. Khi nguồn đổi, yêu cầu cũ phải được rà soát.

## 10. Điều kiện để downgrade hoặc declassification

Một yêu cầu hạ nhãn có thể hợp lệ khi:

- Nhãn cũ được gắn sai do false positive và có bằng chứng đối chứng.
- Dữ liệu nguồn đã được biến đổi tạo thành output thực sự ít nhạy cảm hơn.
- Nội dung đã được công bố hợp lệ theo đúng phạm vi và không còn phần nhạy cảm cần hạn chế.
- Một phần dữ liệu được tách khỏi tập chứa trường nhạy cảm, tạo asset mới và được đánh giá lại.

Quy trình phải chứng minh **điều gì thay đổi** và **vì sao hậu quả giảm**.

### 10.1. Masking trên UI chưa đủ

Giả sử:

~~~text
Database:
  phone = 0901234567
  label = CONFIDENTIAL

Browser display:
  phone = ******4567

Network response:
  phone = 0901234567
~~~

Không thể hạ nhãn **API response** dựa trên giao diện đã masking. Phải giảm dữ liệu ở đúng điểm chia sẻ, xác minh response, log và export. Sau khi tạo output thật sự được giới hạn trường, có thể xem xét nhãn riêng cho output đó.

### 10.2. Tokenization và pseudonymization chưa tự làm dữ liệu vô danh

Một mã token có thể giải ra giá trị gốc qua vault; mã người dùng có thể liên kết với CRM. Khi đánh giá downgrade phải xem ai có bảng ánh xạ, quyền truy xuất và dữ liệu bổ trợ. Tag nghĩa vụ về dữ liệu cá nhân có thể vẫn áp dụng.

### 10.3. Aggregation cần kiểm tra suy ngược

Báo cáo theo ngày/khu vực có thể có nhóm chỉ một người. Người nhận có dữ liệu khác có thể suy ra người đó và thông tin giao dịch. Do vậy, GROUP BY hoặc loại bỏ cột tên **không tự chứng minh Public**. Cần đánh giá nhóm nhỏ, truy vấn lặp, quyền drill-down, khả năng kết hợp và người nhận.

### 10.4. Redaction tài liệu phải loại dữ liệu thực

Một lớp hình đen chồng lên nội dung PDF chưa chắc xóa text layer. Trước khi công bố bản “đã che”, cần xác minh dữ liệu không thể truy xuất từ nội dung, comment, metadata hoặc attachment của chính bản đó trong phạm vi kiểm tra hợp lý. Bản gốc giữ nguyên mức bảo vệ.

## 11. Khi hệ thống ML classifier và người dùng bất đồng

Học máy có thể dự đoán nhãn dựa trên mẫu dữ liệu huấn luyện. Dự đoán này là **candidate**, không tự thay một nhãn được phê duyệt.

| Tình huống | Phản ứng đề xuất |
|---|---|
| Model gợi ý Public, nguồn đã duyệt Confidential | Giữ nhãn nguồn, kiểm tra model và dữ liệu thực; không tự hạ |
| Model gợi ý Restricted, owner nghĩ Internal | Xem detection evidence, false positive và rubric; review |
| Attachment không đọc được, model gợi ý Internal | Đặt trạng thái partial/unknown; không xem toàn tài liệu đã an toàn |
| Model bỏ sót file có token | Nâng bảo vệ tạm, xử lý nguồn và bổ sung test |
| Người duyệt xác nhận nhãn ML sai | Ghi correction cùng lý do và nhãn gold theo quy trình |
| Người dùng liên tục override mọi cảnh báo | Kiểm tra lạm dụng quyền và chất lượng cảnh báo, không dùng trực tiếp làm training truth |

### 11.1. Feedback loop không được biến thành data poisoning

Nếu mọi override của người dùng cuối được tự động đưa vào training set, một nhóm có thể cố tình gắn Public cho dữ liệu nhạy cảm để model học sai. Chỉ dùng **feedback đã được adjudicate** với người có thẩm quyền, taxonomy version, phạm vi và nguồn đáng tin để retrain.

### 11.2. Không đo thành công bằng số override giảm về 0

Một classifier có ít override chưa chắc tốt: người dùng có thể ngại báo sai hoặc không có quyền sửa. Một hệ thống có nhiều override có thể do model yếu, taxonomy mơ hồ, nguồn dữ liệu đổi hoặc chính sách chặn quá rộng. Cần phân tích **lý do và hậu quả**, không chỉ đếm.

### 11.3. Confidence không thay phê duyệt

Score 0,99 của model không nhất thiết là xác suất đúng 99%, nhất là khi chưa calibration hoặc dữ liệu mới khác phân bố train. Override vẫn cần bằng chứng và tiêu chí theo hậu quả, đặc biệt trước khi hạ nhãn/công bố.

## 12. Override và label inheritance

Một tài sản có thể có nhiều bản sao và dẫn xuất. Khi nhãn thay đổi, cần xem quan hệ nguồn–đích:

~~~mermaid
flowchart LR
    A["orders.delivery_contact\nNhãn nguồn"] -->|Copy| B["Raw export\nNhãn kế thừa"]
    A -->|Join| C["Analytics joined\nImpact có thể tăng"]
    A -->|Mask / select| D["Delivery API view\nNhãn output riêng"]
    A -->|Backup| E["Snapshot\nNhãn theo nội dung và quy mô"]
    C -->|Aggregate + review| F["Summary report\nCó thể reclassify"]
    D -->|Transfer| G["Delivery partner\nKiểm soát theo hợp đồng"]
    B -->|Email| H["Attachment / mailbox\nCopy và nhãn"]
~~~

### 12.1. Nếu nâng nhãn nguồn

Một bảng trước đây Internal được xác định có nhiều dữ liệu cá nhân nên nâng lên Confidential. Cần:

1. Xác định các bản sao nguyên nội dung.
2. Tìm pipeline và output phụ thuộc theo data lineage.
3. Kiểm tra quyền ở mỗi đích và chặn chia sẻ không phù hợp khi cần.
4. Cập nhật metadata/nhãn/quyền cho bản sao thực sự chứa dữ liệu liên quan.
5. Rà soát các báo cáo dẫn xuất đã được hạ nhãn trước đó, không tự áp máy móc nếu nội dung đã giảm thực sự.
6. Ghi kết quả, điểm không thể xác minh và ngoại lệ cần xử lý.

### 12.2. Nếu hạ nhãn một output

Một bản báo cáo được kiểm tra và duyệt Internal không có nghĩa raw staging, snapshot, log hoặc database nguồn cùng được hạ. Cần record riêng cho **output asset** và giữ nguyên nhãn nguồn.

### 12.3. Nếu phát hiện phân loại cũ đã sai

Với lịch sử nhãn Public nhưng thực tế file Confidential, cần xác định các bản xuất/điểm chia sẻ đã hoạt động trong thời gian sai nhãn. Việc sửa hiện tại không làm các hành động cũ biến mất; có thể cần đánh giá sự cố.

## 13. Metadata và bằng chứng cho một yêu cầu override

Một decision record nên có các trường sau:

| Trường | Vì sao cần |
|---|---|
| **request_id / asset_id** | Xác định yêu cầu và tài sản chính xác |
| **asset_version / scope** | Tránh áp quyết định cho dữ liệu khác phiên bản |
| **current_label / requested_label** | Ghi rõ chuyển đổi |
| **change_type** | Upgrade, correction, downgrade, reclassification hay ngoại lệ chia sẻ |
| **original_source / inheritance** | Biết nguồn nhãn và các bản sao có thể bị ảnh hưởng |
| **purpose / intended_recipient** | Xác định bối cảnh, không hợp thức hóa mục đích khác |
| **C/I/A assessment** | Hậu quả từng chiều và lý do |
| **obligation tags** | Luật/hợp đồng và điều kiện còn áp dụng |
| **justification / evidence_refs** | Lý do và chứng cứ không chứa dữ liệu thật không cần thiết |
| **requester / approver** | Thẩm quyền và tách trách nhiệm |
| **approval_state / effective_state** | Tránh ghi nhầm duyệt là đã triển khai |
| **validity / review_trigger** | Hết hiệu lực hoặc đánh giá lại khi thay đổi |
| **policy/model versions** | Có thể kiểm chứng vì sao nhãn cũ được tạo |
| **downstream impact** | Bản sao, quyền, log, API, email, backup, test |
| **audit_events** | Ghi lịch sử thay đổi, không ghi đè bản cũ |

### 13.1. Tách record với nội dung nhạy cảm

Không đính nguyên email khách, số thẻ, secret hoặc hồ sơ sức khỏe vào ticket override chỉ để chứng minh “nó nhạy cảm”. Nên tham chiếu đến tài sản gốc qua kho có phân quyền; chứng cứ có thể là schema, thống kê số lượng, loại trường và kết quả kiểm tra.

### 13.2. Lý do phải được cấu trúc và giải thích

Chỉ ghi “business need” hoặc “false positive” là chưa đủ. Ví dụ tốt hơn:

- **reason_code:** REDACTED_OUTPUT_VERIFIED.
- **change_scope:** bản PDF đã redaction, không phải DOCX nguồn.
- **evidence_ref:** hồ sơ kiểm tra trích xuất và nội dung metadata.
- **approved_purpose:** gửi thông báo công khai đã duyệt.
- **remaining_conditions:** vẫn bảo vệ tính toàn vẹn, quyền sửa và bản gốc.

## 14. YAML minh họa hồ sơ manual override

Mẫu dưới đây là **record quản trị do ví dụ giả định**, không phải file YAML của bài học và không tự tạo quyết định có hiệu lực.

~~~yaml
override_request_id: OVR-DOC-2026-0041
record_type: label_override
status: pending_review

target:
  asset_id: docs.delivery_summary_public_candidate
  asset_version: "v3"
  scope:
    unit: reviewed_pdf_output
    includes: [approved_summary_pages]
    excludes: [raw_order_table, source_document]

source_classification:
  source_asset_id: orders.delivery_contact
  current_effective_label: CONFIDENTIAL
  source_label_version: "12"
  inherited_label: CONFIDENTIAL

proposed_change:
  kind: downgrade_after_verified_transformation
  requested_label: INTERNAL
  reason_code: VERIFIED_DATA_MINIMIZATION
  purpose: internal_operations_reporting
  external_publication_requested: false

impact_review:
  confidentiality: LOW
  integrity: MODERATE
  availability: LOW
  scale: internal_illustrative_scale
  rationale: direct_identifiers_removed_and_output_reviewed
  caveats:
    - small_group_inference_check_required

obligation_review:
  status: pending_legal_or_privacy_review
  references:
    - controlled_regulatory_assessment
  remaining_restrictions:
    - no_external_publication_without_separate_review

evidence:
  transformation_version: summary-pipeline-v3
  output_schema_ref: controlled_schema_reference
  redaction_test_ref: protected_test_reference
  lineage_ref: controlled_lineage_graph

governance:
  requested_by_role: reporting_author
  data_owner_role: order_data_owner
  security_reviewer_role: security_classifier_reviewer
  privacy_reviewer_role: privacy_when_applicable
  four_eyes_required: true
  approvers: []
  approved_at: null

execution:
  effective: false
  target_policy_version: null
  downstream_verified: false
  rollback_reference: approved_rollback_plan

validity:
  applicable_only_to_asset_version: "v3"
  review_triggers:
    - source_field_change
    - transformation_change
    - new_recipient
    - output_group_granularity_change
    - regulatory_or_policy_change
~~~

Trong ví dụ, trường **status: pending_review** và **effective: false** thể hiện rõ yêu cầu chưa được phê duyệt. Không tự chuyển approved chỉ vì YAML có sẵn trường approvers. Trạng thái của hồ sơ này khác với field status của file metadata bài học.

### 14.1. Khi nào mẫu trên không còn phù hợp?

Nếu bản PDF thay trang, báo cáo thêm bộ lọc drill-down hoặc trích xuất lại từ nguồn với schema mới, quyết định “chỉ cho v3” phải bị đánh giá lại. Một override cho một phiên bản không tự có hiệu lực với mọi phiên bản tương lai.

## 15. Pseudocode thực thi override an toàn

~~~text
function requestLabelOverride(actor, asset, proposedLabel, rationale):
    assert actor.canRequestOverride(asset)
    assert rationale.hasDocumentedReason()
    assert asset.hasStableIdentityAndVersion()

    request = createImmutableRequestRecord(
        assetId = asset.id,
        expectedAssetVersion = asset.version,
        currentEffectiveLabel = asset.effectiveLabel,
        sourceLineageVersion = asset.lineageVersion,
        requestedLabel = proposedLabel,
        reason = rationale.reference,
        state = "REQUESTED"
    )

    if isHigherProtection(proposedLabel, asset.effectiveLabel):
        applyProvisionalProtectionIfPolicyAllows(request)

    return request.id


function approveOverride(approver, requestId):
    request = loadRequest(requestId)
    assert approver.isAuthorizedFor(request.changeType, request.assetId)
    assert request.hasRequiredEvidence()
    assert not violatesSeparationOfDuties(approver, request)
    assert currentAssetVersion(request.assetId) == request.expectedAssetVersion
    assert currentPolicyVersionIsCompatible(request)

    assessment = evaluateCIAObligationsAndOutputScope(request)
    if assessment.requiresMoreEvidence():
        return setReviewState(request, "NEEDS_MORE_EVIDENCE")

    if request.isDowngrade():
        assert assessment.declassificationEvidenceIsValid()
        assert requiredIndependentApprovalsSatisfied(request)

    decision = appendApprovedDecision(request, approver, assessment)
    return decision.id


function applyApprovedOverride(custodian, decisionId):
    decision = loadApprovedDecision(decisionId)
    assert custodian.canApplyInScope(decision.scope)
    assert decision.isCurrentAndNotExpired()
    assert assetAndPolicyVersionsStillMatch(decision)

    applyClassificationToExactScope(decision)
    updatePolicyBindingsAndDownstreamWhereRequired(decision)

    validation = verifyEffectiveLabelAndEnforcement(decision)
    if not validation.passed:
        containOrRollback(decision)
        appendAuditEvent(decision.id, "APPLY_FAILED", validation.reference)
        return "NOT_EFFECTIVE"

    appendAuditEvent(decision.id, "EFFECTIVE", validation.reference)
    return "EFFECTIVE"
~~~

Đây là pseudocode học thuật, không phải mã production. Hệ thống thật còn phải xử lý race condition, retry, idempotency, đồng bộ nhiều kho, lỗi API và không thể hoàn tác một số hành động chia sẻ. **Rollback metadata không thu hồi được dữ liệu đã rời khỏi quyền quản trị**, vì thế cần đánh giá các bản sao và người nhận khi có sự cố.

### 15.1. Không cho phép “self-approval” qua API

Ngay cả khi giao diện có nút duyệt hai bước, backend phải thực thi kiểm tra thẩm quyền. Không tin vào tham số requester_id hoặc is_admin do client tự gửi. Danh tính phải được xác thực và quyết định ghi vào audit có thể kiểm tra.

### 15.2. Kiểm tra bất biến của quyết định

Một decision record đã duyệt cần lưu lịch sử có thể truy vết: không ghi đè nhãn cũ và lý do để chỉ còn giá trị mới. Có thể dùng append-only audit hoặc cơ chế lưu phiên bản được bảo vệ, tùy hạ tầng và yêu cầu tổ chức.

## 16. Override trong email và tệp đính kèm

Email có subject, body, quoted history, file đính kèm, link và metadata người nhận. Một người muốn hạ nhãn của email phải kiểm tra **toàn bộ phần có thể đến người nhận**.

Ví dụ:

~~~text
Subject:               INTERNAL
Body:                  INTERNAL
Quoted history:        CONFIDENTIAL
Attached spreadsheet:  RESTRICTED
Whole message:         RESTRICTED (theo quy tắc bảo thủ)
~~~

Không thể hạ cả email xuống Internal chỉ vì body mới được viết không có nội dung nhạy cảm. Có thể soạn một email mới, bỏ quoted history, thay attachment bằng bản đã giảm trường và kiểm tra link. Sau đó **đánh giá output mới** với nhãn riêng, không đổi nhãn thread gốc.

### 16.1. Link cũng có thể truyền quyền truy cập

Thay file Confidential bằng link “anyone with link” không tự giảm rủi ro. Hệ thống phải kiểm tra scope, người có quyền truy cập, thời hạn, download, log và khả năng chia sẻ tiếp. Một URL chứa token có quyền truy cập có thể là thông tin nhạy cảm.

### 16.2. Override DLP không đồng nghĩa downgrade

Một cảnh báo DLP có thể bị false positive do chuỗi giả lập giống số định danh. Nếu người có thẩm quyền xác minh đúng là dữ liệu synthetic và cho phép gửi, quyết định có thể là **override cảnh báo cụ thể** hoặc sửa nhãn đầu ra. Không tự hạ toàn bộ loại dữ liệu nguồn hoặc vô hiệu hóa pattern cho mọi email.

## 17. Override trong database, API và ETL

### 17.1. Database và data catalog

Data catalog có thể lưu field-level label, trong khi database chỉ áp RBAC ở cấp bảng. Nếu một trường được downgrade nhưng dữ liệu còn lại trong bảng vẫn Confidential, không được mở quyền đọc toàn bảng. Cần view, column security hoặc cơ chế phân tách phù hợp.

### 17.2. API response

Một endpoint có thể có dữ liệu khác nhau tùy người dùng. Không hạ nhãn endpoint như một khối nếu có role nhận payload chứa thông tin nhạy cảm. Tạo response profile và quyết định theo **field allowlist, row scope, role, purpose**.

### 17.3. ETL và báo cáo

Pipeline kết hợp hai nguồn có thể tạo tập mới nhạy cảm hơn nguồn riêng vì linkability. Việc owner đã duyệt một báo cáo tổng hợp không có nghĩa mọi bảng staging và raw output trong pipeline được hạ. Cần lưu transform version và quyết định riêng cho từng asset.

### 17.4. Message broker

Event có thể có schema mới thêm trường dữ liệu cá nhân. Nếu chỉ nhãn cũ được kế thừa, consumer có thể nhận dữ liệu không tương xứng với quyền. Khi schema thay đổi, cần kiểm tra lại nhãn, consumer scope, retention và dead-letter queue.

### 17.5. Đối tác ngoài

Bên nhận dùng thang nhãn khác có thể cần mapping và thỏa thuận kiểm soát tương ứng. Không tự đổi Restricted thành Internal vì hệ thống đối tác chỉ hỗ trợ mức Internal. Nếu không có cách thực thi phù hợp, phải dùng kênh khác hoặc dừng chia sẻ theo policy.

## 18. Kết nối override với minimization và masking

Trong nhiều trường hợp, người dùng yêu cầu downgrade vì tài sản khó chia sẻ. Giải pháp đúng có thể là **tối thiểu hóa hoặc masking**, không phải sửa nhãn gốc.

| Nhu cầu | Cách làm phù hợp | Có cần hạ nhãn nguồn? |
|---|---|---|
| Đối tác chỉ cần địa chỉ của đơn được giao | API theo bản ghi/trường, đúng mục đích | Không |
| Báo cáo chỉ cần tổng số giao dịch | Tạo output aggregate, kiểm tra suy ngược | Không; có thể review nhãn output |
| Nhân viên chỉ cần 4 số cuối điện thoại | Server-side masking theo role | Không |
| QA cần tái hiện lỗi | Synthetic data hoặc bản biến đổi đã duyệt | Không |
| Công bố báo cáo khách hàng | Redaction thật, kiểm tra và phê duyệt công bố | Không; tạo bản phát hành riêng |
| Email chứa token bị DLP chặn | Không gửi token qua email, dùng secret manager | Không |
| Dữ liệu chứa nhãn sai do classifier | Review và correction có bằng chứng | Chỉ sửa đúng asset bị sai |

**Chuyển dữ liệu sang dạng ít thông tin hơn là một hành động thiết kế**. Nếu output đã được giảm và có quyết định hạ nhãn hợp lệ, nhãn mới chỉ áp cho output đó, không được lan ngược về nguồn.

### 18.1. Nhãn thấp không tự mở rộng purpose

Một báo cáo Internal vẫn chỉ được dùng cho các mục đích đã được phê duyệt. Classification không thay thế hợp đồng hoặc điều kiện hợp pháp của việc dùng dữ liệu cho quảng cáo, phân tích, mô hình AI hoặc chia sẻ tiếp.

## 19. Override và retention, xóa dữ liệu

Classification xác định **cách bảo vệ**; retention xác định **giữ vì sao, bao lâu, mốc bắt đầu và xử lý khi hết hạn**.

Ví dụ một bản ghi có C cao vì chứa địa chỉ giao hàng và một số trường cần giữ theo nghĩa vụ chứng từ. Hạ nhãn của báo cáo đã bỏ địa chỉ **không** quyết định rằng database gốc được xóa sớm hay giữ lâu. Việc giữ/xóa phải dựa trên mục đích và căn cứ riêng.

### 19.1. Không dùng override để kéo dài hạn giữ

Nếu một tài sản được chuyển từ Confidential xuống Internal, retention không tự chuyển sang “giữ vô thời hạn”. Các trường hợp sau cần xét độc lập:

- Mục đích cũ đã kết thúc chưa?
- Nghĩa vụ bảo tồn nào vẫn còn hiệu lực?
- Trigger retention thuộc bản gốc hay bản xuất?
- Dữ liệu còn tại cache, search, log, file export hoặc bên nhận không?
- Có yêu cầu xóa hợp lệ hoặc hold đang mở không?

### 19.2. Không bỏ legal hold bằng nhãn thấp

Một hồ sơ cần giữ trong phạm vi một yêu cầu bảo tồn được phê duyệt không tự hết nghĩa vụ vì đổi nhãn. Việc giải tỏa hold cần thẩm quyền và hồ sơ riêng; nhãn không thay thế quy trình đó.

### 19.3. Khi nhãn được sửa vì có dữ liệu nhạy cảm bị bỏ sót

Nếu sau review phát hiện log hoặc test đã lưu dữ liệu Confidential nhưng gắn nhãn Internal, cần rà soát retention, quyền, bản sao và việc sử dụng trước đó. Chỉ đổi label không xóa được thông tin đã xuất sai hoặc quá hạn.

## 20. Log, backup, test và các bản sao không thể quên

### 20.1. Log và audit

Audit của override cần đủ để biết **ai quyết định gì, khi nào và dựa trên bằng chứng nào**, nhưng không nên chép nguyên nội dung nhạy cảm vào log.

Ví dụ event:

~~~text
event_id=OVR-EVT-481
override_id=OVR-DOC-2026-0041
asset_ref=DOC-OUTPUT-771
old_label=CONFIDENTIAL
new_label=INTERNAL
decision_type=DOWNGRADE_REVIEWED_OUTPUT
actor_role=approved_reviewer
policy_version=9
state=APPROVED_NOT_YET_EFFECTIVE
evidence_ref=CONTROLLED-REVIEW-REF
~~~

Không ghi số thẻ, token, dữ liệu khách hàng hoặc tài liệu đầy đủ vào audit. Bản thân asset_ref hoặc tên dự án đôi khi có thể tiết lộ thông tin, nên audit cũng phải được phân loại và có quyền/retention phù hợp.

### 20.2. Backup và snapshot

Backup chứa bản copy dữ liệu nhạy cảm vẫn cần bảo vệ theo nội dung/quy mô, kể cả khi một output riêng đã downgrade. Khi restore snapshot cũ, hệ thống có thể phục hồi nhãn hoặc chính sách trước đó; cần kiểm tra **label version, access rules, deletion state và retention state hiện hành** trước khi đưa dữ liệu vào sử dụng.

### 20.3. Môi trường test

Copy production sang test không làm dữ liệu tự thành Internal. Nếu nhóm muốn override nhãn ở test để tiện phát triển, nên kiểm tra liệu có thể thay bằng synthetic data hoặc biến đổi giảm dữ liệu có kiểm chứng hay không. Nếu vẫn dùng dữ liệu thật, quyền và kiểm soát phải phù hợp.

### 20.4. File export và thiết bị

Một người có thể tải file trước khi nhãn được nâng. Sau khi quyết định mới có hiệu lực, các file cũ ở thiết bị, email, folder chung hoặc SaaS có thể chưa được cập nhật. Cần lineage, chính sách kiểm tra/thu hồi nơi có quyền và xác nhận các khoảng trống không kiểm soát được.

## 21. Rollback, revocation và xử lý sai sót

Không phải override nào cũng đúng ngay lần đầu. Cần chuẩn bị cách dừng hoặc đảo quyết định trong phạm vi kỹ thuật cho phép.

### 21.1. Khi phát hiện hạ nhãn sai

1. **Chặn tiếp tục mở rộng chia sẻ** theo quy trình sự cố.
2. **Nâng bảo vệ tạm** cho tài sản và bản sao được xác định.
3. **Xác định thời điểm** nhãn thấp bắt đầu có hiệu lực.
4. **Truy xuất audit** những action export, download, email, API hoặc sharing đã diễn ra.
5. **Khoanh vùng người nhận và bản sao** đã tiếp cận dữ liệu.
6. **Khôi phục nhãn/quyền đúng** và kiểm tra enforcement.
7. **Đánh giá nghĩa vụ thông báo hoặc biện pháp khắc phục** với đầu mối Security/Privacy/Legal có thẩm quyền.
8. **Sửa lỗi gốc**: rubric thiếu, classifier sai, người duyệt thiếu thông tin, bug chuyển nhãn hoặc thao tác nhầm.
9. **Ghi bằng chứng và kiểm thử regression**.

**Rollback nhãn không kéo dữ liệu đã phát tán quay lại.** Cần nêu rõ phần đã kiểm chứng, phần phụ thuộc bên ngoài và công việc còn mở.

### 21.2. Khi upgrade gây chặn công việc hợp lệ

Có thể giải quyết bằng phạm vi dữ liệu tối thiểu, view riêng, role-specific access hoặc workflow controlled sharing, không hạ bừa nhãn gốc. Nếu nhãn upgrade thực sự sai, mở review correction và cung cấp bằng chứng.

### 21.3. Revocation của quyết định

Quyết định có thể bị thu hồi khi hết thời hạn, phát hiện thông tin mới hoặc thay đổi pháp lý/policy. Lịch sử phải được giữ theo chế độ lưu hồ sơ thích hợp; không xóa dấu vết quyết định cũ chỉ vì nó không còn hiệu lực.

## 22. Monitoring và chất lượng quản trị override

Một chương trình manual classification có thể đánh giá bằng các chỉ số:

| Chỉ số | Câu hỏi mà chỉ số giúp trả lời |
|---|---|
| Override requests theo loại | Người dùng chủ yếu sửa false positive, downgrade hay upgrade? |
| Tỷ lệ approved/rejected theo lý do | Rubric hoặc workflow có quá mơ hồ không? |
| Thời gian review theo hậu quả | Yêu cầu mức cao có được ưu tiên đúng không? |
| Tỷ lệ yêu cầu thiếu evidence | Người dùng có được hướng dẫn tạo request đủ thông tin không? |
| Tỷ lệ self-approval bị chặn | SoD có được thực thi tại backend không? |
| Tỷ lệ effective sau approved | Catalog và hệ thống đích có đồng bộ nhãn/quyền không? |
| Số bản sao/downstream chưa cập nhật | Có điểm mù trong lineage/propagation không? |
| Override hết hạn nhưng còn effective | Temporary label có bị bỏ quên không? |
| Tỷ lệ rollback hoặc override bị đảo | Chất lượng quyết định có cần cải thiện không? |
| Số lần downgrade trước sự cố | Hạ nhãn có tạo đường rò dữ liệu không? |
| Tỷ lệ conflicts với ML/DLP | Cần cải thiện classifier, mẫu dữ liệu hay rule? |
| Bất đồng giữa các reviewer | Có cần hiệu chỉnh rubric và đào tạo không? |

### 22.1. Cảnh báo hành vi đáng ngờ

Một nhóm liên tục hạ Confidential → Public ngay trước khi export ra ngoài là tín hiệu cần kiểm tra; một tài khoản duyệt nhiều yêu cầu ngoài giờ hoặc hạ nhãn mà không có bằng chứng cũng vậy. Không kết luận hành vi xấu chỉ từ số lượng, nhưng cần audit và review.

### 22.2. Không lấy số lượng override ít làm KPI duy nhất

Nếu yêu cầu khó gửi hoặc người dùng sợ bị từ chối, số override thấp có thể chỉ thể hiện **không ai báo sai nhãn**. Quan trọng hơn là tỷ lệ lỗi được phát hiện và xử lý đúng, độ tin cậy nhãn, khả năng thực thi ở đích và hậu quả được phòng ngừa.

## 23. Bộ kiểm thử cho label override workflow

| Test case | Kết quả mong đợi |
|---|---|
| Người không có quyền gửi yêu cầu | Có thể báo nghi vấn nếu policy cho phép, nhưng không trực tiếp sửa nhãn |
| Người đề nghị tự duyệt downgrade tác động cao | Từ chối self-approval |
| Approver có quyền nhưng thiếu bằng chứng | Để NEEDS_MORE_EVIDENCE |
| File Confidential được sao sang nơi mới | Không tự hạ khi metadata bị mất |
| Model dự đoán Public trái nhãn nguồn | Không tự override; tạo conflict review |
| Attachment không quét được | Không duyệt hạ nhãn chỉ vì không thấy dữ liệu nhạy cảm |
| Báo cáo aggregate có nhóm một người | Không tự công bố Public |
| PDF redaction còn text layer | Kiểm thử bắt lỗi và từ chối downgrade |
| Mẫu đã biến đổi hợp lệ | Chỉ áp nhãn đầu ra được phê duyệt, giữ nhãn nguồn |
| Yêu cầu đã duyệt nhưng tài sản đổi version | Không áp quyết định cũ; yêu cầu review mới |
| Yêu cầu hạ nhãn để gửi đối tác | Điều hướng sang controlled sharing nếu không có căn cứ hạ |
| Temporary override hết hạn | Kích hoạt review hoặc quay về chính sách bảo vệ phù hợp; audit |
| Nhãn thay trong catalog, bucket vẫn public | Đánh dấu triển khai thất bại, xử lý quyền |
| Override source làm thay đổi downstream | Xem lineage và cập nhật/đánh giá từng bản sao |
| Hai tổ chức có nhãn “Restricted” khác nghĩa | Không mapping chỉ theo tên |
| Người dùng sửa nhãn để né DLP | Kiểm tra thẩm quyền, ghi audit, từ chối nếu không hợp lệ |
| Email body Internal, attachment Restricted | Không hạ toàn thư khi attachment còn |
| Backup restore mang nhãn cũ | Kiểm tra label/policy hiện hành trước khi phục vụ |
| Dữ liệu test sao từ production | Giữ yêu cầu bảo vệ theo dữ liệu thật |
| Hạ nhãn không thay retention | Giữ policy vòng đời riêng, không kéo dài tự động |
| Revocation override | Không xóa lịch sử; xử lý nhãn/quyền hiện hành |
| Yêu cầu lỗi giữa nhiều hệ thống | Có retry/idempotency và phát hiện trạng thái partial |
| Người dùng chỉ đổi nhãn hiển thị | Kiểm tra enforcement; không đánh dấu effective giả |
| Model retrain từ override chưa review | Không nhận vào ground truth chính thức |
| Sửa nhãn sau khi đã gửi nhầm | Xác định người nhận/bản sao và cân nhắc quy trình sự cố |

### 23.1. Kiểm tra quyền theo vai trò

Bài test phải bao gồm API gọi trực tiếp, không chỉ thao tác trên UI. Ví dụ một requester sửa request JSON thành role=approver phải bị từ chối bởi kiểm soát danh tính backend; người dùng không thể thay asset_id sang tài sản khác rồi kế thừa quyền phê duyệt sai phạm vi.

### 23.2. Kiểm thử propagation

Kiểm tra một thay đổi nhãn trên file có được phản ánh trong search index, DLP, email gateway và hệ thống đích hỗ trợ nhãn hay không. Nếu không hỗ trợ propagation, chính sách phải chỉ rõ biện pháp thay thế và trạng thái thực thi.

## 24. Tình huống xuyên suốt: báo cáo hỗ trợ và dữ liệu giao hàng

Một nền tảng đặt hàng có bảng **orders.delivery_contact** nhãn Confidential, dùng cho giao hàng và hỗ trợ. Nhóm báo cáo muốn tạo dashboard thống kê các trường hợp giao trễ theo ngày và khu vực.

### 24.1. Yêu cầu ban đầu

Data analyst xuất bảng có tên, số điện thoại, địa chỉ và mã đơn, sau đó dùng GROUP BY tạo báo cáo. Bộ tự động kế thừa nhãn của báo cáo là Confidential. Analyst cho rằng kết quả chỉ có ngày, khu vực và số đơn nên muốn đổi sang Internal.

**Không được tự duyệt ngay**. Phải xác minh:

- Output có thật sự chỉ gồm nhóm thống kê đã được duyệt?
- Dashboard có cho drill-down về từng đơn hoặc export raw rows không?
- Khu vực/ngày có nhóm chỉ một hoặc rất ít người không?
- Có người nhận nào có thể kết hợp với dữ liệu phụ để suy ngược không?
- Report có lưu hidden fields, cache, query result hoặc file export khác không?
- Data owner và Security có đồng ý impact C/I/A mới không?
- Tag nghĩa vụ và retention của output có được xác định riêng không?

### 24.2. Quyết định đúng phạm vi

Nếu báo cáo đã được giảm dữ liệu và kiểm tra có căn cứ, tổ chức có thể phê duyệt **Internal cho một output có ID/phiên bản cụ thể**, không sửa bảng gốc. Nếu chưa có bằng chứng về nhóm nhỏ, giữ provisional Confidential hoặc yêu cầu điều chỉnh dữ liệu.

### 24.3. Các bản sao phải quản lý riêng

- **Raw staging:** vẫn chứa thông tin giao hàng; giữ nhãn tương xứng.
- **Dashboard summary:** nhãn đã được duyệt cho đầu ra cụ thể.
- **Export CSV của summary:** cần kiểm tra trường và nhãn đầu ra, không tự gắn Public.
- **Log BI:** xem có câu SQL, tham số, mã đơn hoặc payload nhạy cảm không.
- **Backup/raw snapshots:** tiếp tục bảo vệ theo dữ liệu chứa bên trong.
- **Dev/test:** dùng dữ liệu giả lập hoặc bản giảm dữ liệu đã xác minh.

### 24.4. Nếu dashboard đổi sau ba tháng

Nhóm BI thêm tính năng drill-down để xem tên người nhận. Quyết định Internal cũ có thể không còn đúng. Trigger schema/view change phải đưa đầu ra vào review và hạn chế chia sẻ khi cần. Nếu hệ thống tiếp tục dùng override cũ vô thời hạn, đó là **label drift**.

## 25. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Hướng khắc phục |
|---|---|---|
| Override chỉ vì muốn gửi email | DLP và kiểm soát mục đích bị lách | Giữ nhãn, dùng controlled sharing |
| Người đề nghị tự phê duyệt | Thiếu tách trách nhiệm | SoD và review độc lập theo mức hậu quả |
| Hạ nhãn toàn database vì một view ít nhạy cảm | Mở quyền dữ liệu gốc | Tạo output asset và nhãn riêng |
| Nhãn Public được tự gán khi scan lỗi | File chưa kiểm tra có thể chứa dữ liệu nhạy cảm | Unknown/needs_review và bảo vệ tạm |
| Coi score ML cao là thẩm quyền | Mô hình có thể tự tin mà sai | Ground truth, review và rubric |
| Hash, token hoặc mã hóa xong là Public | Dữ liệu vẫn có thể liên kết/giải mã | Đánh giá thực tế trước declassification |
| Gộp C/I/A bằng trung bình | Che khuất hậu quả nghiêm trọng | Duy trì vector và quy tắc approved |
| Hạ nhãn bằng comment “false positive” | Không có bằng chứng | Reason code, evidence và adjudication |
| Override không có asset version | Quyết định cũ áp nhầm dữ liệu mới | Version check và trigger re-review |
| Metadata đổi nhưng quyền không đổi | Nhãn chỉ là hình thức | Kiểm chứng enforcement ở đích |
| Sửa nhãn source vì output tổng hợp | Hạ toàn bộ các bản sao thô | Giữ lineage và phạm vi chính xác |
| Override không có expiry/review | Nhãn tạm tồn tại vô thời hạn | Review deadline và điều kiện thay đổi |
| Xóa audit khi rollback | Mất trách nhiệm giải trình | Bản ghi lịch sử được bảo vệ |
| DLP audit log chứa nguyên dữ liệu thật | Công cụ bảo vệ tạo bản sao rò rỉ | Giảm dữ liệu và phân quyền audit |
| Hạ nhãn để giảm retention | Nhầm phân loại với vòng đời | Retention theo mục đích/nghĩa vụ |
| Không xem bản sao đã gửi | Vẫn có dữ liệu ở downstream | Data map và xử lý sự cố theo phạm vi |
| Override test data từ production thành Internal | Môi trường test thiếu bảo vệ | Synthetic hoặc ngoại lệ có kiểm soát |
| Tự train lại model từ mọi override | Tích lũy nhãn sai và poisoning | Chỉ feedback đã adjudicate |

## 26. Bài tập tình huống

### Tình huống A — DLP chặn nhầm chuỗi giả

Một email mô tả dữ liệu kiểm thử có chuỗi trông giống mã định danh, nhưng không chứa thông tin người thật. DLP gắn nhãn Restricted; nhân viên muốn gửi tài liệu kỹ thuật cho đối tác đã duyệt.

**Câu hỏi:** Có nên đổi policy toàn hệ thống để bỏ quy tắc phát hiện không?

**Gợi ý:** Không. Cần xác minh mẫu synthetic, phạm vi và người nhận. Có thể tạo correction cho asset hoặc ngoại lệ DLP cụ thể có thời hạn; không xóa quy tắc bảo vệ những nội dung thật khác. Lưu feedback đã được kiểm tra để cải thiện classifier.

### Tình huống B — Đổi nhãn do đã có mã hóa

Một bảng chứa thông tin cá nhân được mã hóa. Quản trị viên muốn đổi Confidential → Internal vì “không ai đọc được nếu không có khóa”.

**Câu hỏi:** Có đủ căn cứ không?

**Gợi ý:** Không. Mã hóa là kiểm soát, không tự làm hậu quả khi dữ liệu bị giải mã trái phép thấp đi. Cần đánh giá nội dung, khóa, quyền và mục đích; không dùng kỹ thuật bảo vệ làm lý do hạ nhãn.

### Tình huống C — PDF che nội dung

Một báo cáo Restricted được tạo PDF với khối đen phủ tên và số điện thoại. Người tạo muốn phát hành Public. Kiểm tra kỹ thuật cho thấy text layer vẫn chứa thông tin gốc.

**Câu hỏi:** Quyết định nào phù hợp?

**Gợi ý:** Từ chối downgrade. Thực hiện redaction loại bỏ dữ liệu thật, kiểm tra metadata/attachment và nội dung trích xuất. Chỉ phê duyệt bản output mới sau kiểm chứng và review nội dung được công bố.

### Tình huống D — Báo cáo aggregate có nhóm nhỏ

Một báo cáo được tính theo ngày và khu vực, đa số nhóm lớn nhưng có nhóm chỉ một khách. Model đề xuất Internal. Analyst yêu cầu hạ từ Confidential xuống Public vì không còn tên.

**Câu hỏi:** Tại sao model không đủ để duyệt?

**Gợi ý:** Cần xét suy ngược và người nhận, filter/drill-down, dữ liệu phụ, mục đích, impact và nghĩa vụ. Có thể phải gộp nhóm, ẩn ô nhỏ, giảm chi tiết và xin phê duyệt output.

### Tình huống E — Override hết hiệu lực

Một ngoại lệ chia sẻ dữ liệu Confidential với nhà cung cấp được duyệt trong một tháng. Sau hai tháng, quyền export vẫn mở; đội vận hành cho rằng “label override đã được duyệt”.

**Câu hỏi:** Sai ở đâu?

**Gợi ý:** Ngoại lệ chia sẻ khác downgrade nhãn. Cần scope theo người nhận/mục đích/thời hạn và cơ chế hết hiệu lực tự kiểm tra. Thu hồi quyền quá hạn, xác định các export đã phát sinh và xem xét sự cố nếu có.

### Tình huống F — Nhãn nguồn thay đổi sau approval

Một yêu cầu hạ nhãn được duyệt cho dataset v2. Trước khi custodian áp thay đổi, v3 đã thêm trường thông tin sức khỏe.

**Câu hỏi:** Có thể áp approval cũ không?

**Gợi ý:** Không. Decision phải kiểm tra asset/source/policy version; thay đổi schema làm cơ sở đánh giá cũ không đầy đủ. Giữ bảo vệ phù hợp, yêu cầu review lại.

### Tình huống G — Sao chép production sang QA

Bảng production Restricted được sao sang QA. Đội QA muốn đổi nhãn thành Internal để nhiều người dễ debug.

**Câu hỏi:** Cần chọn giải pháp nào?

**Gợi ý:** Không hạ do đổi môi trường. Ưu tiên dữ liệu giả lập hoặc bản biến đổi đã kiểm chứng; nếu cần dữ liệu thật, phải có phê duyệt riêng, bảo vệ tương xứng, retention, kiểm soát snapshot/log và xóa.

### Tình huống H — Override ML bị lạm dụng

Một nhóm liên tục sửa nhãn Confidential do model đề xuất thành Public, với lý do “khách hàng cần dữ liệu”. Các sửa này tự động được đưa vào training set.

**Câu hỏi:** Rủi ro lớn nhất?

**Gợi ý:** Lách kiểm soát và data poisoning. Tách quyền request, approve, effective; giải quyết yêu cầu chia sẻ đúng mục đích và chỉ đưa review đã adjudicate vào dữ liệu huấn luyện.

### Tình huống I — Đã sửa nhãn nhưng bản cũ vẫn được tải

Tài liệu Public được xác định chứa dữ liệu nhạy cảm và nâng lên Confidential. Catalog đã cập nhật nhưng file cũ trong shared drive và email attachment vẫn truy cập được.

**Câu hỏi:** Có thể báo hoàn tất không?

**Gợi ý:** Chưa. Cần lineage, khoanh vùng bản sao, thu hồi/điều chỉnh quyền khi kiểm soát được, kiểm tra người nhận và xem xét quy trình sự cố. Nhãn và quyền ở nguồn không thay mọi bản sao đã phát tán.

## 27. Checklist đánh giá trước khi hoàn tất override

- [ ] Đã xác định asset ID, phiên bản và scope field/record/dataset/output chính xác.
- [ ] Có nhãn hiện hành, nhãn nguồn, nhãn ML đề xuất và lineage liên quan.
- [ ] Xác định đúng loại: correction, upgrade, downgrade, reclassification hay controlled sharing.
- [ ] Đã đánh giá C/I/A và hậu quả, quy mô, khả năng liên kết.
- [ ] Đã ghi tag nghĩa vụ và phạm vi luật/hợp đồng cần xem xét khi liên quan.
- [ ] Lý do cụ thể và bằng chứng được lưu bằng reference có phân quyền.
- [ ] Người request, người review và người approve đúng thẩm quyền, có SoD khi cần.
- [ ] Upgrade khẩn có biện pháp bảo vệ tạm và thời hạn review.
- [ ] Downgrade có bằng chứng giảm thông tin hoặc chứng minh nhãn trước sai.
- [ ] Không hạ nhãn chỉ vì mã hóa, masking UI, pseudonymization hoặc muốn qua DLP.
- [ ] Tài sản nguồn giữ nhãn đúng nếu override chỉ áp cho output riêng.
- [ ] Có kiểm tra hidden fields, quoted history, attachment, metadata và link khi liên quan.
- [ ] Có kiểm tra source/asset/policy version trước khi duyệt và áp.
- [ ] Có trạng thái rõ REQUESTED, APPROVED, EFFECTIVE và REVOKED/EXPIRED.
- [ ] Label thay đổi được truyền hoặc ánh xạ đúng nơi cần; quyền thực thi được kiểm chứng.
- [ ] Data map thể hiện bản sao, export, email, SaaS, API, log, backup và test.
- [ ] Retention, legal hold, xóa và mục đích được đánh giá **riêng**, không suy từ nhãn.
- [ ] Có audit lịch sử, rollback/containment và kế hoạch xử lý triển khai từng phần.
- [ ] Override tạm có expiry hoặc review deadline; không tự biến thành vĩnh viễn.
- [ ] Feedback cho ML được adjudicate, không lấy tự động từ mọi override.
- [ ] Có test regression và bằng chứng chính sách đang hoạt động.
- [ ] Có trigger re-review khi nội dung, quy mô, schema, người nhận hoặc quy định thay đổi.

---

**Điểm cần ghi nhớ:** **Label override** là một **quyết định có thẩm quyền và bằng chứng** để sửa hoặc thay nhãn trên **đúng tài sản và phiên bản**, không phải cách bỏ qua kiểm soát. Nâng nhãn cần phản ứng kịp thời khi phát hiện dữ liệu nhạy cảm; hạ nhãn cần chứng minh nội dung, hậu quả hoặc bối cảnh đã thực sự thay đổi. Luôn phân biệt **nhãn**, **quyền chia sẻ**, **nghĩa vụ xử lý** và **retention**, duy trì lịch sử phê duyệt, áp enforcement tại hệ thống đích và kiểm tra các bản sao trong data lineage. Chỉ khi quyết định được áp và kiểm chứng thực tế, override mới có thể được xem là hoàn tất về mặt vận hành.
