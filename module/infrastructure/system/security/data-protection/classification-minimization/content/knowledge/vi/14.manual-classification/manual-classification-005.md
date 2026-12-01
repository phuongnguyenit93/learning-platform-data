# Default label

## 1. Default label là gì và vì sao quan trọng?

**Default label (nhãn mặc định)** là nhãn bảo vệ được hệ thống hoặc quy trình gán **theo chính sách đã định trước** khi một tài sản dữ liệu mới xuất hiện, chưa có kết quả phân loại cụ thể đáng tin cậy hoặc cần một mức bảo vệ khởi đầu nhất quán. Trong **phân loại thủ công**, default label giúp người tạo dữ liệu, data owner và người rà soát biết tài liệu phải được quản lý thế nào **trước khi có quyết định phân loại chính thức**.

Ví dụ, nhân viên tải lên một PDF chưa được kiểm tra. Chính sách có thể gán nhãn mặc định **INTERNAL** hoặc **CONFIDENTIAL** tùy không gian lưu và loại tài liệu, đồng thời đặt trạng thái **REVIEW_REQUIRED** nếu PDF sẽ được chia sẻ ra ngoài. Khi chưa được xem xét, việc thiếu nhãn không được tự động diễn giải thành quyền công bố cho tất cả mọi người.

Bài **“Default label”** thuộc chương **Phân loại thủ công** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module tập trung thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích và phạm vi chia sẻ; người học thực hành masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời. Vì vậy, bài này không chỉ trình bày cách chọn một tên nhãn: trọng tâm là **chọn mặc định phù hợp, xác minh, thực thi và thay đổi nhãn có kiểm soát**.

Sau bài học, người học có thể:

1. Phân biệt **nhãn mặc định**, **nhãn được xác nhận**, **nhãn bảo vệ đang có hiệu lực** và **trạng thái chờ phân loại**.
2. Đặt default label theo **nguồn, loại dữ liệu, môi trường, mục đích và mức tác động**, thay vì chọn một nhãn giống nhau cho mọi hệ thống.
3. Thiết kế quy tắc **kế thừa, nâng mức, đề nghị hạ mức, ngoại lệ và phê duyệt thủ công**.
4. Dùng nhãn mặc định để bảo vệ dữ liệu chưa được đánh giá nhưng không nhầm nó với căn cứ xử lý hoặc quyền truy cập.
5. Đồng bộ nhãn tới tệp, database, API, message, index, log, bản sao, backup và môi trường kiểm thử.
6. Thiết kế checklist, metadata, bài kiểm thử và chỉ số nhằm đo độ bao phủ và sai lệch nhãn.

## 2. Bốn khái niệm phải tách riêng

Không nên lưu duy nhất một trường `label: INTERNAL` rồi kết luận rằng tài sản đã được kiểm tra. Trong quản trị, cần biết **nhãn đó từ đâu đến** và **quyết định đã tới bước nào**.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Default label** | Nếu chưa biết đủ về nội dung, chính sách yêu cầu bảo vệ khởi đầu thế nào? | CONFIDENTIAL mặc định cho hồ sơ khách hàng mới |
| **Proposed label** | Người tạo, công cụ hay reviewer đề nghị nhãn nào? | INTERNAL do người tạo chọn |
| **Approved/confirmed label** | Nhãn nào đã được người có thẩm quyền hoặc quy tắc được ủy quyền xác nhận? | RESTRICTED cho tệp chứa hồ sơ sức khỏe |
| **Effective protection label** | Khi thực thi quyền lúc này, hệ thống phải dùng mức bảo vệ nào? | RESTRICTED khi chưa hoàn tất yêu cầu hạ mức |
| **Classification status** | Quyết định phân loại đã hoàn tất hay đang chờ kiểm tra? | UNCLASSIFIED, DEFAULTED, REVIEW_REQUIRED, APPROVED |

**Default label không đồng nghĩa approved label.** Một tài liệu mới mang nhãn mặc định CONFIDENTIAL có thể chưa được kiểm tra từng trường hoặc phụ lục. Nó đang được bảo vệ theo chính sách khởi đầu, chứ chưa chắc đã có kết luận cuối cùng về mọi loại thông tin chứa trong đó.

**Trạng thái “chưa phân loại” không phải là một mức bảo vệ thấp.** Tổ chức có thể lưu `classification_status=UNCLASSIFIED` nhưng vẫn áp dụng `effective_label=CONFIDENTIAL` và chặn xuất ra ngoài cho tới khi review. Nếu dùng nhãn UNKNOWN/REVIEW_REQUIRED trong UI, cần mô tả rõ đây là **trạng thái hoặc cờ bổ sung**, không nhất thiết nằm trên cùng thang PUBLIC–RESTRICTED.

### 2.1. Nhãn không phải giấy phép xử lý dữ liệu

Nhãn trả lời **“cần bảo vệ thông tin ở mức nào?”** chứ không tự trả lời **“được phép dùng dữ liệu cho mục đích này không?”**. Ví dụ, một dữ liệu cá nhân được gắn INTERNAL vẫn cần có mục đích, điều kiện xử lý thích hợp, giới hạn người nhận và thời hạn lưu phù hợp. Chữ ký của data owner trên một nhãn không thể thay thế nghĩa vụ pháp lý hoặc đồng ý của cá nhân khi những điều kiện đó được yêu cầu.

Tương tự, người dùng có quyền mở một tài liệu RESTRICTED cho nhiệm vụ hợp lệ không có nghĩa được sao chép tài liệu đó sang công cụ chat, BI hoặc AI tùy ý. **Phân loại, cho phép xử lý và xác thực/phân quyền tại thời điểm truy cập** là các quyết định liên quan nhưng độc lập.

## 3. Vì sao một mặc định hợp lý lại giảm rủi ro?

Trong thực tế, nội dung mới xuất hiện nhanh hơn khả năng rà soát từng đối tượng. Nhãn mặc định tạo **mức bảo vệ ban đầu** để những tệp chưa được đặt nhãn không rơi vào khoảng trống:

- **Chống công khai ngoài ý muốn:** thư mục mới, attachment hoặc bản export không được tạo với quyền chia sẻ công khai chỉ vì chưa có nhãn.
- **Tăng tính nhất quán:** tài liệu cùng nghiệp vụ nhận mức bảo vệ tạm giống nhau trước khi người phụ trách xác minh.
- **Định hướng người tạo:** UI hiển thị nhãn khởi đầu và cảnh báo khi chọn chia sẻ ra ngoài hoặc thêm người nhận.
- **Kích hoạt kiểm soát:** IAM, DLP, policy tải xuống, retention và quy trình review có thể áp dụng ngay từ lúc ingest.
- **Tạo bằng chứng:** bản ghi cho thấy tài sản bắt đầu với chính sách nào, ai đổi nhãn, khi nào và tại sao.
- **Giảm chi phí xử lý sự cố:** ít đối tượng bị xuất dưới trạng thái không rõ nhãn; dễ khoanh vùng các tài sản còn chờ review.

Tuy vậy, một mặc định **quá thấp** có thể gây lộ dữ liệu trước khi phát hiện, trong khi một mặc định **quá cao** với mọi thứ có thể khiến người dùng liên tục xin hạ nhãn, tìm cách vượt kiểm soát hoặc bỏ qua quy trình. Mục tiêu là **mặc định bảo vệ thận trọng có căn cứ**, kết hợp khả năng kiểm tra và điều chỉnh theo bối cảnh.

### 3.1. Không có nhãn mặc định phổ quát

Không thể kết luận rằng mọi tổ chức đều phải chọn INTERNAL hoặc RESTRICTED làm mặc định. Tập nội dung chuẩn bị xuất bản, kho chăm sóc sức khỏe, log vận hành, file báo cáo tổng hợp và dữ liệu thử nghiệm có **nguy cơ và nghĩa vụ khác nhau**.

Chính sách phải quy định **đơn vị áp dụng**: toàn tổ chức, miền dữ liệu, ứng dụng, không gian làm việc, loại tệp, nguồn hoặc nhóm trường. Nếu có nhiều quy tắc, cần xác định **thứ tự ưu tiên và cách xử lý xung đột** để người dùng không lợi dụng kênh có mặc định yếu hơn.

## 4. Thang nhãn mẫu và vị trí của default label

Một tổ chức có thể chọn thang minh họa dưới đây. Tên và mức là **quy ước nội bộ để học**, không phải danh mục pháp lý mặc định.

| Mức | Nhãn | Mô tả ngắn | Ví dụ | Hành vi bảo vệ điển hình |
| --- | --- | --- | --- | --- |
| **L0** | PUBLIC | Nội dung đã được phép công bố | Bài hướng dẫn công khai đã duyệt | Kiểm soát quyền phát hành và tính toàn vẹn |
| **L1** | INTERNAL | Chỉ dành hoạt động nội bộ, hậu quả tiết lộ có giới hạn | Tài liệu quy trình thông thường | Tài khoản tổ chức, phân quyền nội bộ |
| **L2** | CONFIDENTIAL | Có thể gây thiệt hại đáng kể nếu lộ/sửa/dùng sai | Hợp đồng chưa công bố, dữ liệu liên hệ khách hàng | Quyền theo nhiệm vụ, hạn chế export và chia sẻ |
| **L3** | RESTRICTED | Có khả năng gây hậu quả rất nghiêm trọng | Secret còn hiệu lực, nhiều hồ sơ đặc biệt nhạy cảm | Quyền tối thiểu nghiêm ngặt, kiểm soát sao chép |

**PUBLIC không nên có nghĩa là “không cần bảo vệ”.** Một thông báo sản phẩm đã công khai vẫn cần chống sửa trái phép và quản lý quyền xuất bản. Còn INTERNAL không đồng nghĩa dữ liệu không phải dữ liệu cá nhân. Có thể cần nhãn loại dữ liệu bổ sung như `personal_data`, `secret`, `health_context` hoặc `financial` để xác định các kiểm soát không phụ thuộc riêng vào thang L0–L3.

### 4.1. Ví dụ chính sách mặc định theo ngữ cảnh

| Nguồn/hoạt động | Default label minh họa | Trạng thái ban đầu | Điều kiện trước khi mở rộng chia sẻ |
| --- | --- | --- | --- |
| **Bản nháp tài liệu trong workspace nội bộ** | INTERNAL | DEFAULTED | Rà soát nội dung và metadata nếu đưa ra ngoài |
| **Ticket hỗ trợ khách hàng** | CONFIDENTIAL | DEFAULTED hoặc REVIEW_REQUIRED | Kiểm tra dữ liệu cá nhân, attachment và đúng người nhận |
| **Hồ sơ khám có liên kết cá nhân** | RESTRICTED | DEFAULTED | Đáp ứng điều kiện xử lý và quyền theo hồ sơ; review khi đổi mục đích |
| **Kho dữ liệu giao dịch production** | CONFIDENTIAL, có thể nâng theo hậu quả toàn vẹn/sẵn sàng | DEFAULTED | Phân loại chi tiết trường, luồng truy cập và nhãn nguồn |
| **Bản ghi secret hoặc kho credential** | RESTRICTED theo chính sách mẫu | DEFAULTED | Chỉ truy cập qua quy trình quản lý bí mật được duyệt |
| **Tài liệu do bên ngoài upload chưa kiểm tra** | CONFIDENTIAL tạm thời, không chia sẻ công khai | REVIEW_REQUIRED nếu cần phát hành | Kiểm tra file, nội dung/metadata và thẩm quyền |
| **Bản phát hành đã redaction và phê duyệt** | PUBLIC cho **bản dẫn xuất được duyệt** | APPROVED | Kiểm thử không còn thông tin nhạy cảm/metadata không cần |
| **Dữ liệu test giả lập có nguồn gốc rõ** | INTERNAL hoặc mức thích hợp theo môi trường | DEFAULTED | Xác minh không có secret sống hay dữ liệu thật |

Đây là các **ví dụ**, không tự định nghĩa mức sàn bắt buộc cho từng loại dữ liệu ở mọi công ty. Nếu hồ sơ có ràng buộc pháp lý/hợp đồng hoặc hậu quả lớn hơn, phải dùng chính sách được phê duyệt cho trường hợp đó. Cũng không nên tự coi dữ liệu có tên “synthetic” là an toàn nếu thực chất lấy từ bản ghi production.

### 4.2. Default label phải đi kèm hành động an toàn

Nếu hệ thống không thể xác định nhãn do mất registry, thiếu policy hoặc nguồn không tin cậy, xử lý đúng không phải “cho qua vì chưa biết”. Có thể dùng **effective protection phù hợp với mức rủi ro tạm thời, chặn xuất ngoài, yêu cầu review và lưu lý do**. Nhưng cần đặt thời hạn xử lý để queue không trở thành kho dữ liệu nhạy cảm vô hạn.

## 5. Nguồn nào có quyền quyết định nhãn mặc định?

Nguồn nhãn có thể gồm chính sách tổ chức, chính sách miền nghiệp vụ, data catalog, nhãn của nguồn và lựa chọn của người tạo. Chúng có **độ tin cậy và thẩm quyền khác nhau**.

| Nguồn | Có thể dùng làm gì? | Điều không được tự suy ra |
| --- | --- | --- |
| **Policy registry có phê duyệt** | Xác định mức sàn, default label, hành động được phép | Một policy cũ còn áp dụng sau khi đổi dữ liệu/mục đích |
| **Data owner của tài sản nguồn** | Phê duyệt nhãn và phạm vi theo quyền được giao | Owner tự miễn yêu cầu pháp lý hoặc chấp nhận mọi rủi ro |
| **Nhãn nguồn đã xác minh** | Cấp nhãn khởi đầu cho bản sao/luồng kế thừa | Bản dẫn xuất tự được hạ nhãn vì đã đổi định dạng |
| **Người tạo file hoặc message** | Khai báo mục đích, đề xuất nhãn, nhận biết nội dung | `public` do client gửi là quyền công bố có hiệu lực |
| **Bộ phân loại tự động** | Đề xuất category, phát hiện tín hiệu cần nâng nhãn | Confidence cao là bằng chứng đủ để hạ nhãn hoặc xuất Public |
| **Thư mục/bucket/topic** | Cung cấp bối cảnh và giới hạn lưu trữ | Tên kênh luôn phản ánh đúng nội dung bên trong |
| **Reviewer được ủy quyền** | Xác nhận nhãn, xử lý ngoại lệ theo quy trình | Quyền hạ nhãn với mọi tài sản, mọi bên nhận, mọi mục đích |

### 5.1. Tách nhãn gợi ý của giao diện khỏi quyết định thật

Khi UI tạo tài liệu mới và điền sẵn `INTERNAL`, đó có thể chỉ là **gợi ý nhập liệu**. Trước khi ghi vào catalog và cấp quyền, hệ thống cần gắn nguồn `default_policy`, `user_proposed` hoặc `owner_approved`, ghi version của policy và áp dụng các kiểm soát tương ứng. Người dùng không được nhập chuỗi `RESTRICTED` vào metadata rồi tự chứng minh đã có quyền xem tài liệu cấp đó.

### 5.2. Xử lý xung đột giữa các mặc định

Nếu workspace có default INTERNAL nhưng bản sao được tạo từ tài sản nguồn RESTRICTED, **không được để default của nơi nhận làm yếu nhãn nguồn**. Khi hệ thống nhận một file chưa rõ nguồn và UI đề nghị PUBLIC, chính sách nội dung không rõ vẫn phải được áp dụng cho tới khi có đánh giá hợp lệ.

Không nên chỉ dùng độ ưu tiên số `max(label)` cho mọi trường hợp: một số **category tags** có thể bắt buộc biện pháp riêng (ví dụ secret không vào log) ngay cả khi nhãn tổng thể giống tài sản khác. Thêm vào đó, một bản đã biến đổi có thể được xem xét **hạ nhãn riêng** khi đủ bằng chứng và đúng thẩm quyền, không phải bị khóa vĩnh viễn ở mức của bản gốc.

## 6. Kế thừa nhãn, nâng nhãn và hạ nhãn

Để thiết kế quy tắc thống nhất, cần mô tả những sự kiện tạo đối tượng mới:

| Tình huống | Hành vi mặc định | Điều kiện thay đổi nhãn |
| --- | --- | --- |
| **Tạo file hoàn toàn mới** | Gán default theo không gian/loại nội dung | Review theo mục đích và nhóm dữ liệu thực |
| **Sao chép nguyên tệp hoặc record** | Kế thừa nhãn nguồn ít nhất tới khi đánh giá | Không tự hạ vì đổi bucket/tên/định dạng |
| **Đưa dữ liệu vào message/API** | Giữ nhãn tương ứng payload nguồn và field tags | Producer chọn DTO tối thiểu, consumer xác minh scope |
| **Ghép nhiều nguồn** | Xét tác động nghiêm trọng nhất và khả năng suy luận mới | Data owner/reviewer đánh giá tài sản kết hợp |
| **Tách tài liệu hoặc field** | Giữ nhãn thận trọng cho bản tách | Kiểm tra phần còn lại, metadata, lineage |
| **Redaction hoặc tổng hợp** | Tạo tài sản dẫn xuất với nhãn kế thừa tạm | Chứng minh thông tin nhạy cảm đã loại phù hợp và duyệt nhãn mới |
| **Thay nội dung/phiên bản** | Không mặc định quyết định cũ áp mọi phiên bản | Quét/đánh giá lại nếu thay đổi có ý nghĩa |
| **Chuyển sang bên thứ ba** | Chặn khi thiếu điều kiện chia sẻ hoặc quyền | Review mục đích, bên nhận, thời hạn và nghĩa vụ áp dụng |
| **Phát hiện secret hoặc dữ liệu đặc biệt** | Nâng bảo vệ tạm, hạn chế chia sẻ | Xác minh ảnh hưởng; xử lý sự cố/điều kiện theo chính sách |

### 6.1. Phân biệt “nâng mức bảo vệ tạm” và “nhãn cuối cùng”

Một công cụ phát hiện thông tin nhạy cảm có thể **chặn xuất và nâng effective label** ngay theo policy để giảm rủi ro. Nhưng nếu phát hiện sai, cần quy trình reviewer xác nhận rồi sửa lại. Không nên dùng kết quả detector tự động tạo quyết định pháp lý, cũng không dùng việc phản hồi “false positive” của một người không có thẩm quyền để mở quyền công khai.

### 6.2. Hạ mức được duyệt phải có đơn vị và phạm vi chính xác

Giả sử một tài liệu RESTRICTED được tạo bản phát hành đã xóa phần thông tin khách hàng. Nếu kiểm tra bản phát hành cho thấy nó không còn tiết lộ thông tin cần bảo vệ và data owner hoặc người được ủy quyền cho phép chia sẻ, **chỉ bản dẫn xuất cụ thể ấy** có thể mang nhãn thấp hơn. Bản gốc và các bản sao khác vẫn giữ nhãn, quyền và retention tương ứng.

Điều kiện kiểm tra có thể bao gồm text layer, comment, thuộc tính ẩn, OCR, ảnh, tệp nhúng, nhóm thống kê nhỏ và khả năng ghép dữ liệu ngoài. **Masking giao diện hoặc pseudonymization không tự đủ để coi dữ liệu đã ẩn danh**.

## 7. Quy trình phân loại thủ công bắt đầu từ default label

Một luồng thực tế nên có điểm **nhận diện, gán nhãn tạm, xác minh, phê duyệt, thực thi và rà soát**.

~~~mermaid
flowchart TD
    A[Tạo hoặc nhận tài sản dữ liệu] --> B[Nhận diện owner, nguồn, mục đích và loại tài sản]
    B --> C[Áp default label từ policy đáng tin]
    C --> D[Áp quyền bảo vệ tạm và ghi provenance]
    D --> E{Nội dung/mục đích đã đủ căn cứ?}
    E -->|Chưa| F[REVIEW_REQUIRED, giới hạn chia sẻ]
    F --> G[Reviewer kiểm tra dữ liệu và metadata tối thiểu]
    E -->|Đã rõ| H[Đối chiếu nhãn, tác động và phạm vi]
    G --> H
    H --> I{Giữ, nâng hay đề nghị hạ nhãn?}
    I -->|Giữ hoặc nâng đúng policy| J[Xác nhận hoặc áp quy tắc được ủy quyền]
    I -->|Hạ hoặc chia sẻ ngoài| K[Kiểm tra phép biến đổi và phê duyệt đúng thẩm quyền]
    K --> L{Điều kiện bắt buộc đã đủ?}
    L -->|Không| F
    L -->|Có| J
    J --> M[Ghi approved label, version và lý do]
    M --> N[Đồng bộ IAM, API, index, message, retention]
    N --> O[Kiểm chứng quyền, log và bản sao]
    O --> P[Rà soát khi nội dung/mục đích/người nhận đổi]
~~~

### Bước 1 – Nhận diện tài sản và gán mặc định

Data steward hoặc hệ thống inventory nhận mã tài sản, loại dữ liệu, nguồn, môi trường, owner, người nhận dự kiến và mục đích. Policy có thể tự gán default label. Nếu thông tin còn thiếu hoặc nguồn chưa rõ, đặt cờ **cần xác minh** và không cấp quyền vượt phạm vi an toàn.

### Bước 2 – Cho người tạo dữ liệu kiểm tra

Giao diện nên hiển thị tên nhãn dễ hiểu, ví dụ “Mật: chỉ người được phân công được xem”, kèm **lý do gắn mặc định**. Người tạo có thể đề xuất nhãn nghiêm ngặt hơn hoặc báo rằng dữ liệu chứa thêm trường nhạy cảm. Nếu muốn hạ nhãn, UI yêu cầu mục đích, bên nhận và bằng chứng thích hợp; không đặt nút “Công khai” khiến người dùng bỏ qua quy trình.

### Bước 3 – Review theo nhu cầu và rủi ro

Không nhất thiết mở review thủ công cho từng bản ghi hàng ngày nếu policy được phê duyệt cho phép một luồng ổn định. Nhưng **mục đích mới, tệp không kiểm tra được, hạ nhãn, chia sẻ ngoài, dữ liệu nhạy cảm xuất hiện hoặc xung đột với nguồn** cần được rà soát theo quy định. Reviewer chỉ được xem phần dữ liệu cần cho quyết định trong phạm vi quyền.

### Bước 4 – Ghi nhận quyết định có thể truy vết

Kết quả gồm **asset ID/version, nhãn trước/sau, nhãn mặc định và nguồn, người quyết định, vai trò, lý do, mục đích, phạm vi, thời điểm, điều kiện và tham chiếu bằng chứng**. Với thay đổi hạn chế chia sẻ, ghi lại kênh/bên nhận nào bị ảnh hưởng. Không sao chép thông tin nhạy cảm thô vào ticket để chứng minh.

### Bước 5 – Thực thi trước khi mở quyền

Khi người có thẩm quyền phê duyệt nhãn mới, kỹ thuật phải xác minh rằng ACL, field projection, search/index, file link, queue và consumer được đồng bộ. **Một bản ghi catalog ghi PUBLIC nhưng object storage vẫn công khai cả tệp gốc chứa dữ liệu nhạy cảm** là thất bại quản trị, dù nút Approve đã được bấm đúng.

### Bước 6 – Tái đánh giá khi có thay đổi

Nhãn được xác nhận theo **phiên bản và phạm vi**. Khi tài liệu thay nội dung, bổ sung attachment, ghép nguồn, thêm bên nhận, chuyển SaaS hoặc đổi retention, cần xác định quyết định cũ còn áp dụng không. Không dựa vào thời điểm “đã review một lần” để bỏ qua dữ liệu mới.

## 8. Ma trận quyết định cho người phân loại thủ công

| Tình huống | Nhãn đang có | Người dùng đề xuất | Quyết định an toàn |
| --- | --- | --- | --- |
| Tài liệu mới trong workspace nội bộ thông thường | Default INTERNAL | Giữ INTERNAL | Xác nhận khi đủ căn cứ, tiếp tục quyền nội bộ |
| Ticket chứa số liên hệ khách hàng | Default CONFIDENTIAL | INTERNAL | Giữ bảo vệ, yêu cầu lý do và review nếu muốn hạ |
| PDF không đọc được, chuẩn bị chia sẻ công khai | Default CONFIDENTIAL | PUBLIC | Chặn phát hành, yêu cầu kiểm tra bổ sung |
| Ảnh chuẩn bị đăng nhưng còn GPS EXIF | Default INTERNAL | PUBLIC | Tạo bản phát hành đã loại GPS, kiểm tra và duyệt riêng |
| Bảng tổng hợp từ hồ sơ nhạy cảm | Kế thừa RESTRICTED tạm | INTERNAL | Xác minh nhóm nhỏ, khả năng tái nhận dạng, phạm vi nhận |
| Kho secret/tệp chứa API token hoạt động | Default RESTRICTED hoặc phát hiện nâng mức | INTERNAL | Không hạ theo đề nghị thông thường; xử lý secret và quyền |
| Hướng dẫn đã qua quy trình công bố | Approved PUBLIC cho bản phát hành | Giữ PUBLIC | Duy trì tính toàn vẹn, đánh giá lại khi đổi phiên bản |
| Event chuyển từ hệ thống dữ liệu Mật sang broker có default INTERNAL | Nguồn CONFIDENTIAL | INTERNAL của topic | Giữ mức bảo vệ theo nguồn/payload, xem schema và consumer |

**Nhãn mặc định là điểm xuất phát, không phải giới hạn tối đa.** Khi một loại dữ liệu có tính nhạy cảm cao hơn dự kiến, chính sách phải cho phép nâng bảo vệ kịp thời. Khi có bằng chứng dữ liệu thực sự ít nhạy cảm hơn, chính sách phải có đường hạ mức hợp lệ để không tạo rào cản vô lý.

## 9. Metadata record mô tả nhãn mặc định

Một ví dụ YAML minh họa giúp tách **mặc định, đề xuất, xác nhận và quyền hiện hành**. Không nên lưu nội dung khách hàng thật trong metadata quản trị.

~~~yaml
asset_id: support.attachment-204
asset_version: 3
source_system: customer-support-platform
content_kind: user_uploaded_pdf
data_owner: customer-support-data-owner
data_steward: support-domain-steward
technical_owner: support-engineering
purpose_id: resolve_support_case
classification:
  policy_id: support-content-classification-v2
  taxonomy_version: 3
  default_label: CONFIDENTIAL
  default_source: approved-support-ingestion-policy
  inherited_label: null
  proposed_label: INTERNAL
  proposed_by: uploader
  approved_label: null
  status: REVIEW_REQUIRED
  effective_protection_label: CONFIDENTIAL
  reason_codes:
    - external_release_requested
    - attachment_metadata_not_fully_verified
  evidence_refs:
    - support-attachment-scan-ref
    - support-data-purpose-review-ref
review:
  assigned_role: authorized-document-reviewer
  decision: null
  approval_ref: null
  restrict_external_sharing_until_approved: true
access_scope:
  tenant_ref: customer-support-tenant
  permitted_roles:
    - assigned-support-agent
  allowed_operations:
    - view_for_case_resolution
  bulk_export: false
storage_locations:
  - private-support-object-store
  - access-controlled-preview-store
  - approved-support-backup
log_policy: metadata_only
test_data_policy: synthetic_by_default
retention_rule_ref: approved-support-retention
deletion_workflow_ref: support-attachment-deletion
reassessment_triggers:
  - content_version_changed
  - new_recipient
  - public_release_requested
  - data_category_changed
  - retention_policy_changed
~~~

Các mã như `approved-support-retention` hay `support-attachment-scan-ref` chỉ là **tham chiếu giả định phục vụ học tập**. `approved_label: null` có nghĩa tài sản này **chưa có nhãn cụ thể được xác nhận** trong hồ sơ minh họa; không được biến `proposed_label: INTERNAL` thành quyền tải công khai. `effective_protection_label` thể hiện bảo vệ tạm, chứ không khẳng định mọi điều kiện xử lý hợp pháp đã được đáp ứng.

### 9.1. Trường tối thiểu cho audit

| Trường | Ý nghĩa |
| --- | --- |
| `asset_id` + `asset_version` | Không áp quyết định nhãn của file cũ lên nội dung phiên bản mới |
| `default_label` + `default_source` | Biết nhãn khởi đầu do chính sách nào áp |
| `proposed_label` + `proposed_by` | Phân biệt đề nghị của người dùng/model với quyết định |
| `approved_label` + `approved_by_ref` | Truy vết người hoặc quy tắc có quyền xác nhận |
| `classification_status` | Biết luồng đang chờ, được duyệt hay đã hết hiệu lực |
| `effective_label` | Mức bảo vệ mà enforcement phải áp tại thời điểm đó |
| `purpose_id` + `recipient_scope` | Không dùng nhãn thay cho giới hạn mục đích và bên nhận |
| `retention_rule_ref` + `deletion_workflow_ref` | Gắn vòng đời ngay từ đầu |
| `evidence_refs` + `review_triggers` | Xem được cơ sở và điều kiện đánh giá lại |

## 10. Mã giả: áp dụng mặc định và xử lý yêu cầu đổi nhãn

Đoạn dưới đây minh họa **tách logic gán nhãn với quyền hạ nhãn**. Nó không phải bộ phân loại production hoặc một nguồn quyết định điều kiện pháp lý.

~~~python
ORDER = {"PUBLIC": 0, "INTERNAL": 1, "CONFIDENTIAL": 2, "RESTRICTED": 3}

def stricter(*labels):
    valid = [x for x in labels if x in ORDER]
    if not valid:
        raise ValueError("No trusted classification label")
    return max(valid, key=lambda x: ORDER[x])

def start_classification(asset, context, trusted_policy):
    default = trusted_policy.default_for(
        data_domain=asset.domain,
        source=context.source,
        environment=context.environment,
    )
    if default not in ORDER:
        return {"status": "REVIEW_REQUIRED",
                "share_externally": False,
                "reason": "unknown_default"}

    inherited = asset.verified_source_label
    effective = stricter(default, inherited) if inherited else default
    return {
        "status": "DEFAULTED",
        "default_label": default,
        "default_policy_id": trusted_policy.id,
        "effective_label": effective,
        "share_externally": False,
    }

def request_label_change(asset, proposed, actor, policy):
    if proposed not in ORDER:
        return {"status": "REVIEW_REQUIRED", "reason": "unknown_label"}

    current = asset.effective_label
    if ORDER[proposed] >= ORDER[current]:
        # Bảo vệ có thể tăng ngay theo quy tắc đã duyệt;
        # bước xác nhận cuối tùy policy và dữ liệu thực tế.
        return policy.queue_or_apply_tightening(asset, proposed, actor)

    # Đề nghị giảm mức bảo vệ không tự trở thành quyền.
    return {
        "status": "REVIEW_REQUIRED",
        "effective_label": current,
        "proposed_label": proposed,
        "requires": [
            "valid_authority",
            "current_asset_version",
            "scope_and_purpose_review",
            "evidence_for_downgrade_or_derivation",
        ],
    }

def activate_approved_label(asset, decision, trusted_review_service):
    if not trusted_review_service.is_authorized_decision(decision, asset):
        raise PermissionError("Invalid or out-of-scope approval")
    if decision.asset_version != asset.current_version:
        raise ValueError("Asset changed; reassessment required")
    if not trusted_review_service.required_conditions_met(decision):
        raise ValueError("Conditions not verified")
    return trusted_review_service.publish_policy_update(decision)
~~~

**Giới hạn của ví dụ:** hàm `start_classification` đặt `share_externally: False` như một **mặc định bảo vệ tạm của chính sách ví dụ**, không có nghĩa mọi môi trường đều phải cấm mọi loại dữ liệu phát hành. Với tài liệu PUBLIC đã được phê duyệt, quy trình phát hành có thể được tự động hóa theo policy. Việc xử lý mất registry, nhãn nguồn nhiều chiều, thay tenant, quyền trong broker và trạng thái propagation cần triển khai riêng.

Ngoài ra, **nhãn cao hơn không tự động cho phép người nhận xử lý dữ liệu**. Mọi quyết định truy cập vẫn phải xác thực danh tính, purpose, tenant, record scope và quyền được cấp. Không lấy giá trị `label` tự khai trong request làm căn cứ hạ nhãn hoặc cấp quyền.

## 11. Default label phải được thực thi ở đâu?

| Điểm xử lý | Điều có thể sai | Kiểm soát và kiểm chứng |
| --- | --- | --- |
| **Ứng dụng tạo tài liệu** | Người dùng lưu file không có nhãn, sau đó chia sẻ theo mặc định mở | Tự gắn default theo context; UI hiển thị trạng thái và hạn chia sẻ |
| **Database/schema** | Cột mới chứa thông tin cá nhân nhưng catalog chưa có nhãn | Default theo miền, rà soát schema, quyền và truy vấn dữ liệu |
| **Object storage** | Bucket mới có quyền public hoặc gắn label yếu hơn nội dung | Chính sách bucket, tag từ nguồn tin cậy, kiểm tra quyền tải |
| **API/DTO** | Trả toàn bộ entity mặc dù consumer chỉ cần vài trường | Field scope, record scope, quyền tại server, contract test |
| **Message/broker** | Header label bị mất; consumer tin nhãn từ client | Schema/policy reference đáng tin, ACL và test propagation |
| **BI/warehouse** | Sao chép cột nhạy cảm vào báo cáo, quên nhãn nguồn | Tổng hợp tại nguồn, lineage, review trước khi hạ mức |
| **Search/preview/OCR** | Index và thumbnail vẫn hiển thị theo nhãn cũ | Đồng bộ ACL/nhãn, test quyền sau đổi nhãn/xóa |
| **Log/trace/error tracking** | Ghi nguyên payload, tên file, token hoặc thông tin nhạy cảm | Log sự kiện tối thiểu, masking/redaction đúng, kiểm tra đường lỗi |
| **Cache/queue/DLQ** | Bản sao tạm vượt quyền hoặc tồn tại vô hạn | TTL/retention, hạn người đọc, redrive theo policy hiện hành |
| **Backup/snapshot** | Restore dữ liệu với nhãn/quyền cũ hoặc dữ liệu đã xóa | Restore test, áp lại thay đổi quyền và yêu cầu xóa |
| **Staging/test** | Copy production rồi gán nhãn INTERNAL vì “chỉ để test” | Synthetic data mặc định, ngoại lệ được phê duyệt và giới hạn thời hạn |
| **SaaS/đối tác** | Không mang nhãn hoặc thời hạn giữ sang bên nhận | Hợp đồng dữ liệu, mục đích, trường, quyền, lịch giữ và bằng chứng |

### 11.1. Nhãn không nhất thiết nằm trong cùng một trường ở mọi hệ thống

Một database có thể gắn nhãn ở catalog/schema, tệp có metadata/tag, message có header hoặc policy ID, còn API quyết định theo hợp đồng dữ liệu. Điều quan trọng là **có cơ chế liên kết đáng tin và thực thi cùng ý nghĩa**, chứ không phải ép mọi tài sản có thuộc tính kỹ thuật giống nhau.

Nếu consumer không hỗ trợ nhãn, phải xác định **cách bảo vệ tương đương** (ví dụ phân vùng dữ liệu, ACL chặt và hợp đồng chia sẻ) hoặc không gửi dữ liệu nhạy cảm qua luồng ấy. Không coi việc mất header là một dấu hiệu cho phép xử lý tự do.

## 12. Default label và tối thiểu hóa dữ liệu

Một nhãn RESTRICTED không tự giải quyết việc thu thập hay sao chép quá mức. Default label phải đi cùng những câu hỏi thiết kế:

| Chiều | Câu hỏi | Hành động phù hợp |
| --- | --- | --- |
| **Thu thập** | Mục đích đã xác định chưa? Có cần toàn bộ nội dung? | Không thu trường không cần, chỉ nhận dữ liệu phục vụ chức năng |
| **Chi tiết** | Chỉ cần kết quả/boolean hay giá trị gốc? | Trả thuộc tính tối thiểu, giảm độ chi tiết |
| **Đối tượng** | Có cần toàn bộ khách hàng hay chỉ đơn đang xử lý? | Phân quyền bản ghi theo nhiệm vụ, tenant, thời gian |
| **Người nhận** | BI, log, hỗ trợ, đối tác có cần dữ liệu gốc? | Tổng hợp, tham chiếu opaque, masking hoặc tách DTO |
| **Bản sao** | Có cần thêm file export, search index, staging snapshot? | Chặn bản sao dư; gắn nhãn và kiểm soát bản cần thiết |
| **Vòng đời** | Khi nào mục đích kết thúc và nghĩa vụ giữ hết? | Retention cụ thể, TTL, xóa/khử nhận dạng và bằng chứng |

### 12.1. Ví dụ: hệ thống hỗ trợ nhận ảnh giấy tờ

Khách hàng gửi ảnh giấy tờ để giải quyết một yêu cầu cụ thể. Workspace có default INTERNAL, nhưng nội dung ảnh có thể chứa thông tin định danh cần bảo vệ cao hơn. Một quy trình đúng:

1. **Gắn mức bảo vệ tạm thận trọng** khi upload, không để file được chia sẻ theo mặc định của kênh chat chung.
2. Kiểm tra **mục đích, quyền và mức dữ liệu thật sự cần**: có thể chỉ cần xác thực một thuộc tính mà không giữ cả ảnh sau đó.
3. Review nâng nhãn khi xác định loại thông tin; chỉ nhân viên được giao mới xem được.
4. Không gửi ảnh sang báo cáo BI hoặc log; dữ liệu test dùng file giả.
5. Xác định lịch giữ/xóa, xử lý thumbnail, OCR, search, file tạm và backup theo chính sách.

**Kết luận của ví dụ:** default label của workspace chỉ là điểm khởi đầu, không phải lý do để bỏ qua loại nội dung thực tế và các điểm sao chép.

### 12.2. Default label quá nghiêm chưa chắc làm giảm thu thập

Một ứng dụng gán RESTRICTED cho tất cả bản ghi nhưng vẫn thu địa chỉ, ngày sinh, nội dung chat và toàn bộ lịch sử giao dịch để “phòng khi cần” vẫn có rủi ro lớn. Phân loại giúp lựa chọn kiểm soát; **business necessity và data minimization** giúp quyết định dữ liệu nào **không nên tồn tại từ đầu**.

## 13. Retention và xóa khi nhãn thay đổi

Nhãn có thể ảnh hưởng yêu cầu quyền và mức bảo vệ, nhưng **không được dùng làm công thức duy nhất quyết định thời hạn giữ**. Dữ liệu CONFIDENTIAL không tự cần giữ lâu hơn INTERNAL; retention phải dựa trên mục đích, loại hồ sơ, nghĩa vụ áp dụng và mục tiêu vận hành/khôi phục được duyệt.

| Vị trí/bản sao | Vấn đề khi thay nhãn | Cách kiểm soát |
| --- | --- | --- |
| **Tệp nguồn** | Nhãn đã tăng nhưng link cũ còn hiệu lực | Thu hồi/hạn link và cập nhật quyền thực |
| **Search index/preview** | Snippet còn hiển thị cho người từng được xem | Đồng bộ ACL, xóa/invalidate cache |
| **Analytics/AI/embedding** | Bản tóm tắt hoặc vector giữ thông tin từ nguồn | Đánh giá nhãn dẫn xuất, purpose, người nhận và vòng đời |
| **File export đã tải** | File rời khỏi kiểm soát trung tâm | Ghi phạm vi bên nhận, áp chính sách và xử lý sự cố nếu cần |
| **Queue/DLQ** | Message cũ giữ label/policy đã hết hiệu lực | Retention, redrive với kiểm tra policy hiện hành |
| **Log** | Có giá trị nhạy cảm trong metadata lỗi | Ngừng ghi dư, xử lý bản đã phát sinh theo quy trình |
| **Backup/version history** | Restore có thể phục hồi nhãn và quyền cũ | Kiểm tra/áp lại sự kiện đổi nhãn, xóa, thu hồi quyền |
| **Staging/test** | Bản production cũ không được gắn nhãn đúng | Synthetic data, kiểm kê ngoại lệ và TTL |

### 13.1. Xóa dữ liệu không đồng nghĩa chỉ xóa nhãn

Khi một yêu cầu xóa hợp lệ hoặc kết thúc retention, việc đổi nhãn thành `DELETED` mà không xử lý bản ghi/tệp thực tế **không phải xóa dữ liệu**. Cần xác định nguồn, bản sao, cache, index, tệp dẫn xuất, queue, export và đối tác. Nếu backup bất biến chưa cho phép xóa riêng ngay, áp dụng chính sách hết hạn, giới hạn quyền khôi phục và quy trình không hồi sinh dữ liệu đã bị xóa sau restore.

### 13.2. Không hạ nhãn chỉ vì tệp đã cũ

Việc một tài liệu đã tồn tại lâu không tự giảm rủi ro tiết lộ hoặc nghĩa vụ bảo vệ. Một tài liệu có thể được giải mật hoặc được phê duyệt phát hành theo quy trình, nhưng quyết định phải dựa vào **nội dung, tác động, bên nhận, thời điểm và nghĩa vụ đang áp dụng**, chứ không tự chuyển PUBLIC khi hết một năm.

## 14. Thực thi và kiểm thử chính sách default label

Để xác minh quy trình không chỉ tồn tại trên giấy, hãy xây dựng các bài kiểm thử **đường thành công và đường phủ định**:

| Trường hợp | Kết quả kỳ vọng |
| --- | --- |
| Tài liệu mới không có nhãn trong workspace nội bộ | Nhận default từ policy, ghi nguồn và áp ACL phù hợp |
| Người dùng sửa nhãn mặc định thành PUBLIC | Không tự mở quyền nếu chưa đủ phê duyệt |
| Sao chép file RESTRICTED sang workspace mặc định INTERNAL | Nhãn nguồn và quyền không tự bị hạ |
| Tài liệu có phần nhúng nhạy cảm/scan lỗi | Cần review, không coi là “không phát hiện” |
| Công cụ phát hiện secret trong nội dung | Bảo vệ tạm ở mức phù hợp, chuyển xử lý bảo mật khi cần |
| Data owner duyệt bản redaction riêng | Chỉ bản dẫn xuất đã kiểm tra nhận nhãn/phạm vi mới |
| Policy registry không truy cập được | Không mặc nhiên cho xuất ngoài hoặc gán PUBLIC |
| Message qua broker bị mất header nhãn | Consumer dùng policy đáng tin hoặc từ chối theo quy tắc |
| API trả dữ liệu ngoài tenant dù đúng nhãn | Bị từ chối bởi kiểm tra bản ghi và tenant |
| Nhãn nguồn nâng từ INTERNAL lên RESTRICTED | Search, preview, API, export và bên nhận được xử lý theo policy |
| Hết retention hoặc yêu cầu xóa hợp lệ | Xử lý nguồn và bản dẫn xuất; ghi rõ ngoại lệ backup hợp lệ |
| Khôi phục backup trước lần đổi nhãn | Áp lại nhãn mới, thu hồi quyền và yêu cầu xóa trước khi mở |
| Dữ liệu staging mang nhãn “test” nhưng có secret sống | Bị nhận diện và xử lý, không coi test là miễn kiểm soát |

### 14.1. Các chỉ số quản trị

| Chỉ số | Cách đo | Cần tránh hiểu nhầm |
| --- | --- | --- |
| **Default coverage** | Tài sản mới đã có nhãn bảo vệ từ policy / tổng tài sản mới phát hiện | Không chứng minh nhãn đã đúng với nội dung |
| **Tỷ lệ chờ phân loại** | Tài sản ở DEFAULTED/REVIEW_REQUIRED quá hạn / tổng đối tượng cần review | Cần tách mức rủi ro, không chỉ đếm số lượng |
| **Sai lệch với nhãn nguồn** | Bản sao có nhãn yếu hơn nhãn nguồn nhưng chưa có bằng chứng | Phải xem bản dẫn xuất đã được duyệt riêng hay chưa |
| **Unauthorized downgrade attempts** | Đề nghị hạ nhãn thiếu quyền hoặc không đủ điều kiện | Không coi mọi đề nghị là hành vi xấu; xem UX và chính sách |
| **Propagation latency** | Từ khi quyết định đổi nhãn đến khi downstream thực thi | Độ trễ cao có thể tạo thời gian phơi lộ |
| **Số xuất bản sai nhãn** | Tài sản được phát hành dù điều kiện nhãn/chia sẻ chưa đạt | Ưu tiên điều tra đường thất bại, không chỉ sửa metadata |
| **Review override rate** | Tỷ lệ người có quyền sửa nhãn mặc định/đề xuất | Tỷ lệ cao có thể báo hiệu default không phù hợp |
| **Tỷ lệ xóa có bằng chứng** | Yêu cầu được xác minh tại điểm hỗ trợ xóa / tổng yêu cầu hợp lệ | Phân biệt backup với lịch hết hạn hoặc nghĩa vụ giữ |

Một default coverage 100% có thể **che giấu rủi ro** nếu mọi tệp đều bị gán INTERNAL bất kể nội dung, hoặc label được ghi nhưng không được thực thi tại object storage. Chỉ số nên đi kèm kiểm toán mẫu, test quyền phủ định và kiểm tra file/luồng ngoài danh mục.

## 15. Vai trò và thẩm quyền trong phân loại thủ công

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| **Data owner** | Xác nhận chính sách phân loại theo tài sản, phê duyệt hạ nhãn/chia sẻ đúng thẩm quyền |
| **Data steward** | Quản lý inventory, taxonomy, default theo miền, bằng chứng và chất lượng nhãn |
| **Người tạo dữ liệu** | Mô tả mục đích, nhận biết nội dung, đề xuất nâng hoặc sửa nhãn khi có căn cứ |
| **Reviewer được ủy quyền** | Xác minh nhãn trong phạm vi tài sản, yêu cầu bổ sung và chuyển cấp khi cần |
| **Security** | Đánh giá tác động, phát hiện secret, kiểm soát quyền và ngoại lệ rủi ro |
| **Privacy/Legal** | Kiểm tra điều kiện xử lý, giới hạn mục đích/chia sẻ và nghĩa vụ liên quan |
| **Engineering/Custodian** | Thực thi policy, cập nhật nhãn, ACL, log, backup, test và luồng xóa |
| **Business/Product owner** | Xác định đầu ra cần thiết, dữ liệu tối thiểu và hậu quả nếu bảo vệ gây gián đoạn |
| **Bên nhận/đối tác** | Tôn trọng phạm vi sử dụng, thời hạn giữ và yêu cầu xử lý bản sao |

### 15.1. Khi nào cần chuyển cấp?

- Người dùng muốn **hạ nhãn** để chia sẻ công khai hoặc gửi cho đối tác mới.
- Tài sản có dấu hiệu dữ liệu cá nhân đặc biệt, secret, dữ liệu hợp nhất hoặc rủi ro suy luận.
- Nhiều owner có yêu cầu khác nhau với dữ liệu nguồn/đầu ra dẫn xuất.
- Chính sách hoặc phân loại nhãn đang mâu thuẫn; không rõ ai có quyền phê duyệt.
- Luồng xử lý đã được dùng trong production nhưng **chưa biết nguồn nhãn**, hoặc nhãn đã được phát hiện sai.
- Ngoại lệ yêu cầu giảm mức kiểm soát hoặc thay retention vượt phạm vi người tạo.

Không có phản hồi từ owner trong thời hạn xử lý **không phải sự đồng ý mặc định**. Hàng đợi cần chủ trách nhiệm, SLA và cơ chế leo thang, đồng thời giữ bảo vệ tạm trong khi chờ.

## 16. Những sai lầm phổ biến với default label

| Sai lầm | Hậu quả | Phương án sửa |
| --- | --- | --- |
| “Không có nhãn nghĩa là Public” | Tệp nhạy cảm có thể bị công bố trước khi kiểm tra | Áp default an toàn và trạng thái cần review |
| “Default INTERNAL là đủ cho mọi nguồn” | Bỏ sót secret, hồ sơ cá nhân hoặc dữ liệu nhạy cảm trong file tự do | Default theo domain/môi trường, kiểm tra nội dung |
| “Mọi thứ phải RESTRICTED vĩnh viễn” | Quá tải phê duyệt, khó tìm thông tin hợp lệ và tạo đường vòng | Phân loại theo tác động; có quy trình hạ nhãn được kiểm chứng |
| “Người tải tệp tự chọn nhãn là xong” | Người dùng có thể nhầm hoặc cố ý chọn mức thấp | Tách đề xuất và phê duyệt, xét nguồn/policy |
| “Thư mục công khai thì file nào cũng Public” | Tệp được di chuyển hoặc dán nhầm có thể rò rỉ | Kiểm tra ở ranh giới chia sẻ và kế thừa nhãn |
| “Bản OCR/tóm tắt luôn ít nhạy cảm hơn gốc” | Dữ liệu dẫn xuất vẫn tiết lộ thông tin | Giữ lineage, rà soát nhãn đầu ra |
| “Masking màn hình đã hạ mức dữ liệu” | Bản gốc, index và log vẫn chứa giá trị | Tách bản dẫn xuất, kiểm chứng redaction và điểm lưu |
| “Label là quyền” | Hệ thống không kiểm tra người nhận, tenant, purpose | IAM/ABAC theo bản ghi và mục đích |
| “Có backup thì có thể giữ file vô thời hạn” | Bản sao tăng phơi lộ và khó xử lý xóa | RPO/RTO, retention và quyền restore theo policy |
| “File test không cần nhãn” | Snapshot production có thể bị phát tán từ staging | Dữ liệu giả và xử lý ngoại lệ rõ ràng |
| “Quyết định nhãn một lần áp mọi version” | Nội dung mới hoặc metadata nhúng bị bỏ sót | Rà soát khi thay version, nguồn, mục đích và bên nhận |
| “Chỉ cần thấy nhãn trong catalog” | API, search hoặc link tải vẫn mở sai quyền | Kiểm thử thực thi và đồng bộ toàn tuyến |

## 17. Bài tập tình huống: thiết kế default label cho hệ thống tài liệu

**Bối cảnh:** Một công ty dùng một dịch vụ lưu tài liệu chung cho nhóm Marketing, Support và Finance. Tất cả file mới mặc định INTERNAL. Dịch vụ cũng tự tạo thumbnail và OCR, đẩy nội dung vào search index và giữ backup. Người tạo có thể đổi nhãn thành PUBLIC ngay trước khi chia sẻ. Gần đây xảy ra các trường hợp:

- **Tài liệu A:** ảnh sản phẩm chuẩn bị đăng, có GPS EXIF và tên nhân viên trong metadata.
- **Tài liệu B:** PDF do khách hàng tải lên trong ticket hỗ trợ, chứa ảnh giấy tờ và thông tin liên hệ.
- **Tài liệu C:** bản báo cáo tài chính chưa công bố, được chuyển từ workspace Finance sang Marketing.
- **Tài liệu D:** tệp thống kê số đơn theo tháng đã tổng hợp từ dữ liệu khách hàng; nhóm BI muốn xuất sang SaaS.
- **Tài liệu E:** bản phát hành đã được redaction và data owner duyệt; lần sau nhân viên thay phần phụ lục rồi tái sử dụng link công khai cũ.

Ứng dụng chỉ lưu `label` và `updated_at`; chưa có thông tin người duyệt, mục đích, lineage hoặc lịch retention cho OCR/index.

### 17.1. Câu hỏi thực hành

1. Vì sao default INTERNAL cho toàn bộ dịch vụ không đủ? Có thể dùng chính sách khởi đầu theo từng không gian/nguồn thế nào?
2. Tài liệu A–E cần được xử lý ở trạng thái mặc định, chờ review, giữ/nâng/hạ nhãn hoặc chặn phát hành ra sao?
3. Thiết kế tối thiểu **một schema metadata** phân biệt default, đề nghị, phê duyệt và effective label.
4. Những trường hợp nào cần data owner, security hoặc privacy/legal? Tại sao người tạo không được tự cấp quyền PUBLIC?
5. Đề xuất cách giảm dữ liệu cho BI, search, thumbnail, OCR, log, staging và bản export.
6. Khi đổi nhãn hoặc yêu cầu xóa, những hệ thống nào phải nhận cập nhật và xác minh?
7. Nêu ít nhất năm bài kiểm thử phủ định và các bằng chứng cần có trước khi mở lại link phát hành.

### 17.2. Đáp án định hướng

**Câu 1:** Default chung không phản ánh sự khác nhau giữa dữ liệu ảnh chuẩn bị công bố, hồ sơ hỗ trợ, báo cáo tài chính và thống kê. Có thể đặt default theo miền, chính sách nguồn và môi trường, kết hợp mức sàn và quy tắc kế thừa; không để workspace mới có nhãn thấp tự hạ nhãn tài sản đã được phê duyệt ở nguồn.

**Câu 2:** Tài liệu A cần xem EXIF và tạo bản phát hành đã loại metadata không cần; B phải được bảo vệ như dữ liệu có tính cá nhân nhạy cảm và review đúng quyền; C kế thừa mức bảo vệ tài chính từ nguồn, không phụ thuộc default Marketing; D cần kiểm tra nhóm nhỏ, phép ghép và mục đích/điều kiện chia sẻ trước khi hạ nhãn; E phải **đánh giá lại version** vì phụ lục thay đổi, không được coi link cũ là quyền công bố phiên bản mới.

**Câu 3:** Lưu asset/version, default label + policy source, proposed + proposer, approved + authority, effective protection, status, category, purpose, recipient, evidence, retention và downstream references. Nếu approved label chưa có, phải thấy rõ trạng thái chờ và bảo vệ tạm.

**Câu 4:** Data owner xác nhận nhãn/phạm vi; security xử lý rủi ro secret, chia sẻ hoặc sự cố; privacy/legal đánh giá điều kiện xử lý và nghĩa vụ áp dụng khi liên quan dữ liệu cá nhân. Người tạo có thể biết nhu cầu nghiệp vụ, nhưng không tự có thẩm quyền bỏ mọi điều kiện và quyền của các chủ thể liên quan.

**Câu 5:** BI chỉ nhận chỉ số tổng hợp đã xem xét; search đồng bộ ACL và không index những trường không cần; OCR/thumbnail chỉ phục vụ chức năng có căn cứ và có TTL/lifecycle; log không chứa payload nhạy cảm; test dùng dữ liệu giả; export giới hạn người nhận và thời gian.

**Câu 6:** Kho nguồn, API, object store, link chia sẻ, search/preview, OCR, cache, BI, message, queue/DLQ, backup, đối tác và môi trường thử nghiệm phải được rà soát theo data map. Khi xóa hợp lệ, xử lý bản sao/khôi phục theo retention và nghĩa vụ áp dụng; không tuyên bố “đã xóa mọi nơi” nếu backup hợp lệ chưa đến hạn.

**Câu 7:** Thử người gửi tự đặt PUBLIC cho file nhạy cảm; copy file Finance sang Marketing; link tài liệu E trỏ phiên bản thay đổi; index vẫn thấy snippet sau nâng nhãn; API xem file khác tenant; parser thiếu attachment; restore backup làm hồi sinh quyền cũ. Bằng chứng gồm lịch sử nhãn/authority, test quyền, kết quả kiểm tra bản phát hành, data map, chính sách lifecycle và xác nhận từ owner.

## 18. Checklist thiết kế Default label

- [ ] Có thang nhãn, mô tả hậu quả và category tags được phê duyệt.
- [ ] Default được xác định theo **ngữ cảnh, nguồn, loại tài sản, môi trường và mục đích** khi phù hợp.
- [ ] Không coi tài sản thiếu nhãn là PUBLIC; có trạng thái chờ và mức bảo vệ tạm.
- [ ] Hệ thống lưu tách **default, proposed, approved, effective label và classification status**.
- [ ] Có quy tắc kế thừa từ tài sản nguồn và bản sao, xử lý nhãn mâu thuẫn.
- [ ] Phát hiện thông tin nhạy cảm mới có thể tăng mức bảo vệ kịp thời.
- [ ] Hạ nhãn, chia sẻ ngoài và bản dẫn xuất có review/bằng chứng theo đúng thẩm quyền.
- [ ] Người dùng không thể đổi header/tag hay nhãn UI để tự vượt policy.
- [ ] Nhãn không thay mục đích, căn cứ/điều kiện xử lý hoặc quyền tại request.
- [ ] Có data owner, steward, security/privacy và reviewer đúng vai trò.
- [ ] API, database, object storage, message, search/index, BI và hệ thống bên nhận thực thi nhãn phù hợp.
- [ ] Các bản tạm, cache, log, queue/DLQ, backup và test không mất ngữ cảnh phân loại.
- [ ] Dữ liệu dùng cho báo cáo, AI và kiểm thử được tối thiểu hóa; không sao chép raw payload vô cớ.
- [ ] Retention và xóa được xác định theo mục đích/nghĩa vụ, không chỉ theo tên nhãn.
- [ ] Có test quyền phủ định, version mới, nhãn nguồn thay đổi, policy thiếu và restore từ backup.
- [ ] Có audit trail, provenance, người phê duyệt, evidence refs và lịch rà soát.
- [ ] Có chỉ số theo dõi độ bao phủ, sai lệch, yêu cầu hạ nhãn và chậm propagation.
- [ ] Thay nguồn, nội dung, trường, bên nhận, mục đích hoặc nơi lưu sẽ kích hoạt đánh giá lại.

**Ghi nhớ:** default label là **mức bảo vệ khởi đầu có kiểm soát**, không phải khẳng định đã hiểu toàn bộ dữ liệu và cũng không phải quyền sử dụng dữ liệu. Thiết kế đúng phải chỉ rõ **default từ chính sách nào, nhãn nào đang có hiệu lực, ai được xác nhận hoặc thay đổi, thay đổi áp dụng tới phiên bản/bản sao nào**. Khi kết hợp quy trình phân loại thủ công với purpose, minimization, access control, retention và xóa dữ liệu, tổ chức vừa tránh lộ thông tin chưa kiểm tra vừa duy trì được các luồng nghiệp vụ hợp lệ.
