# Owner chọn mức: Quyết định cấp phân loại dữ liệu theo cách thủ công

Một hệ thống có thể tự phát hiện chuỗi giống email hoặc tên trường chứa từ “password”, nhưng không phải lúc nào công cụ cũng hiểu **dữ liệu được dùng để làm gì, ai được phép tiếp cận và hậu quả thực tế nếu bị lộ**. Một tập dữ liệu tên “feedback” có thể chỉ gồm đánh giá sản phẩm thông thường, nhưng cũng có thể chứa thông tin tài chính, ảnh giấy tờ hoặc dữ liệu riêng tư trong lời nhắn tự do. Việc xác định mức bảo vệ cần có người hiểu ngữ cảnh nghiệp vụ chịu trách nhiệm.

**Owner chọn mức** là quy trình **data owner** sử dụng tiêu chí phân loại đã được tổ chức phê duyệt để lựa chọn cấp bảo vệ cho một tài sản dữ liệu hoặc một phần của nó, ghi nhận căn cứ, chịu trách nhiệm đối với quyết định trong phạm vi thẩm quyền và kích hoạt rà soát khi bối cảnh thay đổi. Phân loại thủ công không phải thao tác chọn nhãn tùy ý trong một danh sách.

Bài học thuộc chương **Phân loại thủ công** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi module là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, nhãn nhạy cảm, mục đích sử dụng và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

Sau bài học, người học có thể:

- Giải thích data owner chọn mức như thế nào và phân biệt thẩm quyền của data owner, security owner, privacy/legal, data steward và engineering.
- Xem xét loại dữ liệu, nguồn, mục đích, quy mô, người nhận, khả năng liên kết và tác động khi lộ, sửa hoặc mất dữ liệu.
- Đề xuất cấp phân loại kèm bằng chứng, thời điểm, phạm vi hiệu lực và quyết định phê duyệt.
- Thiết kế cách xử lý khi một bảng/file có nhiều phần khác mức nhạy cảm, khi owner và classifier mâu thuẫn hoặc khi cần hạ mức.
- Liên kết mức đã chọn với kiểm soát truy cập, masking, chia sẻ, retention, xóa và các bản sao downstream.
- Kiểm thử quy trình chọn mức và hiệu lực thực tế của chính sách trong ứng dụng.

## 1. Ai là owner và “chọn mức” thực chất là gì?

Trong quản trị dữ liệu, **data owner** là vai trò được giao trách nhiệm đối với một tài sản dữ liệu: hiểu ý nghĩa nghiệp vụ, xác định mục đích, phạm vi cần dùng, tác động khi sử dụng sai và các điều kiện liên quan. Người này có thể là trưởng bộ phận nghiệp vụ hoặc người được ủy quyền. Họ **không nhất thiết** là DBA, người lập trình, người tải tệp lên hoặc chủ sở hữu pháp lý của thông tin cá nhân.

**Chọn mức phân loại thủ công** bao gồm một chuỗi quyết định:

1. Xác nhận tài sản, chủ sở hữu, nguồn và phiên bản dữ liệu.
2. Hiểu mục đích hiện tại, nhóm người sử dụng và các bên nhận dữ liệu.
3. Nhận diện nhóm dữ liệu, mức nhạy cảm, quy mô và nguy cơ từ việc kết hợp với nguồn khác.
4. Đánh giá hậu quả nếu bị tiết lộ, sửa trái phép hoặc không thể sử dụng.
5. Chọn cấp bảo vệ từ thang mức chính thức, giải thích vì sao phù hợp.
6. Chuyển kiểm tra/phê duyệt bổ sung nếu mức cao, có xung đột, có ngoại lệ hoặc yêu cầu hạ mức.
7. Ghi nhãn có phiên bản và chuyển quyết định đến những nơi thực thi quyền, masking, export và vòng đời.

Một nhãn chưa có người chịu trách nhiệm, bằng chứng và cơ chế áp dụng chỉ là **thông tin mô tả**, chưa thể coi là kiểm soát hoàn chỉnh.

### 1.1. Phân loại thủ công và phân loại tự động bổ sung cho nhau

| Khía cạnh | Owner lựa chọn thủ công | Công cụ phân loại tự động |
|---|---|---|
| Thông tin chính | Mục đích, hậu quả, ngữ cảnh, đối tượng liên quan | Schema, tên field, metadata, regex, rules, model |
| Điểm mạnh | Hiểu ý nghĩa và tác động nghiệp vụ | Xử lý lượng lớn, phát hiện thay đổi, áp quy tắc nhất quán |
| Điểm yếu | Có thể thiên lệch, thiếu nhất quán, tốn thời gian | Có thể báo nhầm, bỏ sót hoặc thiếu ngữ cảnh |
| Kết quả | Quyết định có thẩm quyền, lý do và giới hạn | Tín hiệu/đề xuất hoặc nhãn tự áp theo policy |
| Khi mâu thuẫn | Xem bằng chứng, xác định phạm vi, chuyển review | Không tự động hạ nhãn nguồn đã xác minh |

Một classifier phát hiện trường thông tin liên hệ nhưng không biết đó là ví dụ giả lập hay dữ liệu người thật. Ngược lại, owner có thể bỏ sót một tệp chứa credential nếu chỉ dựa vào mô tả từ nhóm phát triển. Kết hợp hai nguồn giúp giảm sai sót, nhưng vẫn cần **quy tắc xử lý xung đột**.

## 2. Phân biệt các vai trò và giới hạn quyền

Data owner được giao trách nhiệm chọn mức trong một phạm vi; không phải mọi owner đều có thể tự phê duyệt việc hạ mức hay chấp nhận rủi ro lớn.

| Vai trò | Trách nhiệm | Ranh giới |
|---|---|---|
| **Data/business owner** | Xác định ý nghĩa, mục đích, hậu quả, phạm vi và đề xuất/chọn mức | Không tự tạo căn cứ pháp lý cho mục đích mới |
| **Security owner** | Rà soát mức bảo vệ, DLP, mã hóa, phân quyền, xuất và ngoại lệ an ninh | Không tự thay data owner quyết định nhu cầu nghiệp vụ |
| **Privacy/legal/compliance** | Đánh giá điều kiện xử lý và nghĩa vụ pháp lý/hợp đồng áp dụng | Không thay thế kiểm chứng kỹ thuật |
| **Data steward** | Quản lý taxonomy, inventory, metadata, lineage, quy trình và chất lượng nhãn | Không tự ý giảm cấp khi không có thẩm quyền |
| **Engineering/platform** | Triển khai policy tại API, DB, file, ETL, log, backup, data warehouse | Không được chọn mức thấp chỉ để dễ vận hành |
| **Risk owner được ủy quyền** | Chấp nhận rủi ro còn lại trong phạm vi có thể chấp nhận | Không được miễn trừ yêu cầu bắt buộc |

Trong các tổ chức nhỏ, vai trò có thể kiêm nhiệm, nhưng cần kiểm soát xung đột lợi ích. Đặc biệt, **người muốn chia sẻ một tài sản ra ngoài không nên có toàn quyền tự hạ nhãn tài sản đó**.

### 2.1. Mẫu phân công trách nhiệm

Trong bảng RACI, **R** thực hiện, **A** chịu trách nhiệm cuối cùng cho quyết định, **C** được tham vấn, **I** được thông báo.

| Quyết định hoặc thao tác | Data owner | Security | Privacy/legal | Engineering |
|---|---|---|---|---|
| Xác định mục đích và dữ liệu cần dùng | A/R | C | C | C |
| Đề xuất cấp phân loại có lý do | A/R | C | C | C |
| Review bảo vệ với trường hợp rủi ro cao | C | A/R theo phạm vi bảo mật | C | I |
| Xác định nghĩa vụ xử lý liên quan | C | C | A/R | I |
| Triển khai nhãn vào policy kỹ thuật | A/C | C | I | R |
| Kiểm thử masking, export, xóa, quyền | C | A/C | C | R |
| Quyết định ngoại lệ vượt ngưỡng | Theo phân quyền risk owner | C | C | I |

RACI này chỉ minh họa. Tổ chức phải xác định **một chủ thể có trách nhiệm cuối cùng cho từng quyết định cụ thể**, tránh nhầm phê duyệt cấp phân loại với quyền chấp nhận tất cả rủi ro.

## 3. Thang mức: owner cần hiểu gì trước khi chọn?

Owner phải chọn từ **taxonomy được tổ chức công bố và phê duyệt**. Ví dụ một thang bốn mức:

| Mức tham khảo | Hậu quả khi lộ | Ví dụ | Kiểm soát thường xét |
|---|---|---|---|
| **PUBLIC** | Đã được phê duyệt công bố | Hướng dẫn sản phẩm công khai | Bảo vệ toàn vẹn, quản lý quyền công bố |
| **INTERNAL** | Không định công khai, tác động hạn chế nếu lộ | Quy trình làm việc không nhạy cảm | Hạn chế chia sẻ ngoài tổ chức |
| **CONFIDENTIAL** | Có thể ảnh hưởng đáng kể tới cá nhân, khách hàng hoặc nghiệp vụ | Hồ sơ người dùng, hợp đồng chưa công bố | Need-to-know, mã hóa, hạn chế export, audit |
| **SECRET** | Có thể gây thiệt hại nghiêm trọng nếu bị lộ hoặc sử dụng sai | Khóa riêng production, kế hoạch chiến lược đặc biệt nhạy cảm | Quyền rất hẹp, quản lý bí mật, kiểm tra chia sẻ nghiêm ngặt |

**Không có một thang mức thống nhất cho mọi tổ chức.** Có nơi dùng RESTRICTED, HIGHLY_CONFIDENTIAL hoặc cấu trúc khác. Thứ tự, tiêu chí và biện pháp bắt buộc phải do chính sách nội bộ xác định. Chủ sở hữu không tự sáng tạo tên mức hoặc cho rằng nhãn SECRET luôn là mức cao nhất ở mọi nơi.

### 3.1. Cấp phân loại không phải loại dữ liệu

Một tài sản có thể mang category **PERSONAL_CONTACT**, **FINANCIAL**, **LOCATION**, **ACCESS_SECRET** hoặc nhiều category đồng thời. Nó cũng mang một mức bảo vệ có hiệu lực theo thang phân loại và phạm vi thực thi.

- **Data category:** thông tin thuộc nhóm gì?
- **Classification level:** mức độ bảo vệ theo tác động?
- **Specified purpose:** dữ liệu được xử lý nhằm mục đích gì?
- **Access policy:** ai được làm gì, với trường/bản ghi nào?
- **Retention:** khi nào hết mục đích và phải giữ/xóa ra sao?
- **Legal basis/processing conditions:** việc xử lý có đáp ứng nghĩa vụ áp dụng không?

Đã chọn **CONFIDENTIAL** không có nghĩa dữ liệu được lưu mãi mãi; cũng không cho phép dùng dữ liệu cho mọi mục đích hay mọi bên nhận.

## 4. Tiêu chí đánh giá tác động

Để tránh lựa chọn theo cảm giác, owner nên ghi rõ **điều gì xảy ra nếu dữ liệu bị truy cập sai, sửa, mất hoặc dùng ngoài mục đích**.

### 4.1. Tính bí mật — confidentiality

Đây là chiều trọng tâm của cấp phân loại bí mật. Hỏi:

- Tài sản có chứa dữ liệu liên kết được với cá nhân, bí mật thương mại hoặc bí mật xác thực không?
- Người không có quyền có thể suy ra thông tin nào từ nội dung, metadata hoặc khi join với nguồn khác?
- Một bản ghi riêng lẻ và một tập dữ liệu lớn có hậu quả khác nhau không?
- Nếu một nhà cung cấp hoặc nhân viên ngoài nhiệm vụ nhận tài sản, rủi ro có tăng không?

Ví dụ một tài liệu chứa một email giả lập không giống bản export gồm email và lịch sử giao dịch của rất nhiều khách hàng. Cần xem **bản chất thực sự và quy mô**, không chỉ pattern xuất hiện.

### 4.2. Tính toàn vẹn — integrity

Một dữ liệu không bí mật cao vẫn có thể đòi hỏi toàn vẹn rất cao nếu bị sửa dẫn đến quyết định sai. Ví dụ bảng giá công khai, trạng thái giao dịch hoặc cấu hình phân quyền.

Nếu tổ chức dùng nhãn level tổng hợp từ CIA, cần quy tắc rõ về ảnh hưởng của từng chiều; nếu level chủ yếu đo **confidentiality**, phải ghi các yêu cầu về toàn vẹn và khả dụng thành những chiều bổ sung. Không tự gắn **SECRET** chỉ vì dữ liệu phải rất chính xác.

### 4.3. Tính sẵn sàng — availability

Dữ liệu bị mất, khóa không thể sử dụng hoặc backup lỗi có thể làm dừng dịch vụ. Owner nên xác định yêu cầu phục hồi và tác động gián đoạn cùng nhóm kỹ thuật. **Availability cao không đương nhiên có nghĩa confidentiality cao**.

### 4.4. Quy mô, độ chi tiết và khả năng tái nhận diện

| Yếu tố | Ví dụ cần xem xét | Tác động tới phân loại |
|---|---|---|
| Quy mô | Một hồ sơ so với toàn bộ khách hàng | Phạm vi hậu quả khi lộ |
| Độ chi tiết | Số đơn theo tháng so với lịch sử từng giao dịch | Khả năng suy ra hành vi |
| Khả năng liên kết | Account ID nối được với bảng danh tính | Dữ liệu tưởng không định danh có thể liên kết |
| Tính nhạy cảm đặc thù | Ghi chú tự do, thông tin liên quan đối tượng dễ tổn thương | Có thể yêu cầu bảo vệ cao hơn |
| Người nhận và bản sao | Chỉ support được giao việc so với nhiều vendor | Mở rộng miền tin cậy |
| Giá trị chiến lược | Tài liệu chưa công bố về thương vụ | Hậu quả đối với tổ chức và đối tác |

**Hashing, tokenization và masking không tự biến dữ liệu thành vô danh.** Cần đánh giá khả năng tái nhận diện, nguồn có thể kết hợp và cách quản lý khóa/bảng ánh xạ.

### 4.5. Nghĩa vụ và cam kết

Các hợp đồng, chính sách ngành và yêu cầu bảo vệ dữ liệu có thể đặt điều kiện riêng. Owner phải xác định những đối tượng và nguồn liên quan; privacy/legal hoặc vai trò có thẩm quyền xác minh nghĩa vụ thực tế. Không suy ra thời hạn lưu, mức phạt hoặc cơ sở pháp lý chỉ từ nhãn.

## 5. Bảng câu hỏi dẫn dắt quyết định của owner

| Câu hỏi | Bằng chứng hoặc câu trả lời mong đợi |
|---|---|
| Tên, ID, nguồn và phiên bản của asset? | Data inventory và schema/content version |
| Dữ liệu phục vụ kết quả nghiệp vụ nào? | Một purpose cụ thể, không phải “cải thiện kinh doanh” |
| Có những nhóm thông tin nào? | Category list và nguồn xác nhận |
| Rủi ro nếu lộ/sửa/mất? | Mô tả hậu quả theo CIA và phạm vi người bị ảnh hưởng |
| Quy mô và khả năng liên kết? | Ước lượng có căn cứ, đánh giá nguy cơ suy luận |
| Người dùng và bên nhận nào cần? | Danh sách vai trò, workload, vendor/recipient |
| Có trường không cần thiết? | Mapping field–purpose và cách giảm dữ liệu |
| Luồng bản sao gồm những nơi nào? | Database, ETL, cache, file, log, backup, test, BI |
| Có nhãn nguồn, tín hiệu classifier? | Rule IDs, provenance, độ tin cậy và điểm xung đột |
| Chính sách có mức tối thiểu bắt buộc? | Mã policy và người có thẩm quyền xác nhận |
| Cần reviewer hoặc ngoại lệ? | Security/privacy/risk owner theo ma trận phê duyệt |
| Khi nào phải đánh giá lại? | Trigger schema, content, purpose, recipient, retention |

Không dùng một phép cộng điểm cơ học để “bù trừ” yêu cầu bắt buộc. Một private key production chỉ xuất hiện một lần vẫn có thể gây hậu quả nghiêm trọng.

## 6. Quy trình phân loại thủ công có kiểm soát

~~~mermaid
flowchart TD
    A["Asset mới hoặc cần phân loại lại"] --> B["Đăng ký asset ID, nguồn, version, owner"]
    B --> C["Kiểm kê category, purpose, bản sao, người nhận"]
    C --> D["Owner đánh giá tác động và mức tối thiểu"]
    D --> E["Chọn level, ghi lý do và chứng cứ"]
    E --> F{"Đủ thông tin, đúng thẩm quyền?"}
    F -- "Không" --> G["PENDING_REVIEW và bảo vệ tạm"]
    G --> C
    F -- "Có" --> H{"Mức cao, xung đột hoặc đề nghị hạ?"}
    H -- "Có" --> I["Security và bên liên quan review"]
    H -- "Không" --> J["Owner xác nhận theo policy"]
    I --> K{"Được duyệt?"}
    K -- "Không" --> L["Giữ nhãn / sửa / chuyển cấp"]
    K -- "Có" --> M["Ghi nhãn có hiệu lực và phiên bản"]
    J --> M
    M --> N["Áp policy: quyền, masking, DLP, chia sẻ"]
    N --> O["Lineage, retention, xóa và kiểm thử"]
    O --> P["Rà soát khi phạm vi thay đổi"]
~~~

### Bước 1. Xác nhận owner và phạm vi

Đầu vào không được chỉ là “bảng khách hàng”. Cần **asset ID**, schema, phiên bản, nơi lưu, nguồn, các trường nhạy cảm và những luồng dữ liệu liên quan. Nếu một dataset được tạo từ nhiều nguồn, phải xác định owner của đầu ra và các điều kiện nguồn mà họ phải tôn trọng.

Nếu chưa có owner hợp lệ hoặc provenance chưa rõ, chuyển **PENDING_REVIEW** hoặc trạng thái tương đương; không chọn PUBLIC mặc định để cho phép hệ thống chạy tiếp.

### Bước 2. Thu thập bằng chứng an toàn

Có thể dùng schema, data catalog, data map, danh sách category, kết quả quét, mẫu dữ liệu thử hoặc số liệu tổng hợp. Khi cần xem bản thật, giới hạn người xem, mục đích, nơi truy cập và lượng nội dung. Không sao chép nguyên tài liệu nhạy cảm vào biên bản, chat hoặc log classifier.

### Bước 3. Đánh giá theo taxonomy đã duyệt

Xác định các yêu cầu tối thiểu từ policy và những điều có thể khiến mức cao hơn cần thiết. Owner nên phân biệt **mức đang đề xuất** với **mức đang hiệu lực**; một tài sản chưa rà soát không tự có quyền sử dụng theo đề xuất mới.

### Bước 4. Chọn mức và viết lý do

Ví dụ quyết định tốt:

> Chọn CONFIDENTIAL cho dữ liệu ticket hỗ trợ vì chứa thông tin liên hệ gắn với khách hàng và trường ghi chú tự do có thể bao gồm chi tiết nhạy cảm. Chỉ nhân viên phụ trách ticket được xem bản gốc; báo cáo kỹ thuật phải dùng bản đã giảm thông tin cá nhân.

Câu “chọn CONFIDENTIAL vì nhóm tôi quen dùng mức này” không giải thích hậu quả hay phạm vi.

### Bước 5. Review và phê duyệt

Trong nhiều chính sách, quyết định cấp cao, hạ mức, chia sẻ ngoài phạm vi hoặc xung đột tín hiệu cần reviewer độc lập. Quy trình phải chỉ rõ **ai được phê duyệt và trong thẩm quyền nào**. Một security review thành công không thay thế việc xác định điều kiện pháp lý cho mục đích xử lý khác.

### Bước 6. Lưu, thực thi và kiểm tra

Gắn label vào registry, lưu bằng chứng và phiên bản, đồng bộ các điểm thực thi như database/API, object storage, DLP, data warehouse, công cụ tìm kiếm. Kiểm tra quyền xem, xuất và masking thực tế; không dừng tại thao tác “Save label”.

### Bước 7. Theo dõi và phân loại lại

Khi thêm trường, đổi mục đích, đổi bên nhận hoặc xuất hiện thông tin mới, nhãn cũ có thể không còn đúng. Hệ thống cần trigger review qua các sự kiện thay đổi, không chỉ dựa vào một lời nhắc định kỳ.

## 7. Chọn mức ở cấp bảng, trường, bản ghi và file

Không phải lúc nào **một nhãn cho cả dataset** cũng đủ.

| Cấp gắn nhãn | Ví dụ | Lưu ý kỹ thuật |
|---|---|---|
| Asset/dataset | Bảng toàn bộ hồ sơ khách hàng | Nếu không lọc được cột, toàn asset cần bảo vệ phù hợp |
| Field/column | Email, địa chỉ, payment token reference | Masking và quyền truy cập theo trường |
| Record | Ticket chứa nội dung đặc biệt nhạy cảm | Có thể cần quyền hoặc cách ly theo bản ghi |
| Document/file | PDF, email, hình ảnh, bản ghi âm | Xét content, metadata, comment, file đính kèm |
| Region/chunk | Trang PDF, đoạn OCR, chunk tìm kiếm | Tránh mất nhãn khi trích xuất và truy xuất từng phần |
| Derived asset | Báo cáo tổng hợp, transcript, vector index | Có owner, nguồn và đánh giá mức riêng |

### 7.1. Tài sản có nhiều mức nhạy cảm

Giả sử bảng đơn hàng có tháng giao dịch và địa chỉ giao hàng. Trường tháng có thể ít nhạy cảm, nhưng địa chỉ cần bảo vệ. Nếu nền tảng chỉ cấp quyền theo bảng, owner không nên chọn một mức thấp cho cả bảng vì “đa số cột không nhạy cảm”.

Hướng giải quyết: phân loại tới cấp trường, tạo view có kiểm soát, giới hạn trường export hoặc bảo vệ toàn asset theo mức phù hợp với **phần nhạy cảm nhất chưa thể tách**.

Tuy nhiên, bản báo cáo đã loại bỏ thông tin chi tiết và được kiểm chứng có thể được **phân loại lại**. Không mặc định mọi bản tổng hợp đều SECRET chỉ vì nguồn có một cột SECRET; cũng không mặc định đầu ra ẩn danh nếu có khả năng suy luận từ nhóm nhỏ.

### 7.2. Nhãn khi join hoặc sao chép

- **Exact copy:** thông thường phải giữ nhãn và hạn chế nguồn hoặc áp kiểm soát tương đương.
- **Join nhiều nguồn:** có thể tăng độ nhạy cảm do dữ liệu mới có khả năng nhận diện hoặc suy luận.
- **Lọc trường:** đánh giá nội dung còn lại và phạm vi để cân nhắc mức mới.
- **OCR/transcript:** văn bản trích từ ảnh hoặc audio vẫn có thể chứa dữ liệu nhạy cảm.
- **Tóm tắt và AI output:** có thể lặp lại dữ liệu bí mật; không tự hạ mức.
- **Embedding/search index:** cần xem khả năng truy xuất hoặc suy ra thông tin từ nguồn.
- **Log/backup/test:** không phải vùng miễn phân loại; có thể giữ bản sao nhạy cảm.

Nếu một hệ thống downstream không mang được nhãn nguồn, cần kiểm soát thay thế hoặc chặn luồng trước khi dữ liệu bị chia sẻ sai.

## 8. Metadata của một quyết định chọn mức

Hồ sơ quyết định cần truy vết **ai chọn, chọn cho cái gì, theo phiên bản nào, dựa trên tiêu chí nào và ai phê duyệt**.

Ví dụ YAML minh họa, không chứa dữ liệu thật:

~~~yaml
classification_decision_id: OWNER-LABEL-2026-002
asset_id: support/customer-case-attachments
content_version: 12
decision_type: INITIAL_MANUAL_CLASSIFICATION
state: APPROVED

ownership:
  data_owner: support-data-owner
  security_reviewer: security-reviewer
  technical_custodian: support-platform

context:
  purpose_id: support_case_resolution
  sources:
    - customer_upload
    - support_ticket_attachment
  recipients:
    - assigned_support_staff

data_assessment:
  categories:
    - PERSONAL_CONTACT
    - FREE_TEXT_CASE_DETAIL
  confidentiality_impact: significant
  integrity_impact: moderate
  availability_impact: moderate
  uncertainties:
    - free_text_may_contain_additional_sensitive_information

classification:
  effective_level: CONFIDENTIAL
  minimum_level_per_policy: CONFIDENTIAL
  taxonomy_version: CLASSIFICATION_TAXONOMY_V3
  label_scope: asset
  rationale:
    - linkable_customer_contact_details
    - attachments_may_contain_sensitive_content

handling:
  access_policy_ref: SUPPORT_NEED_TO_KNOW_V2
  sharing_policy_ref: SUPPORT_EXTERNAL_REVIEW_V2
  masking_policy_ref: SUPPORT_EXPORT_REDACTION_V1
  retention_policy_ref: SUPPORT_ATTACHMENT_RETENTION_V2
  log_raw_content: false

approval:
  selected_by: support-data-owner
  reviewed_by: security-reviewer
  approved_on: "2026-11-30"
  evidence_refs:
    - INVENTORY-SUPPORT-009
    - SCHEMA-REVIEW-014
  recheck_on:
    - content_change
    - purpose_change
    - new_recipient
    - classification_policy_change
~~~

Một dòng **reviewed_by** trong YAML không tự chứng minh reviewer đã duyệt: hệ thống thực cần đối chiếu quyết định có thẩm quyền, lịch sử và trạng thái xác nhận. Những evidence reference nên trỏ tới hồ sơ được phân quyền, không lưu bản sao dữ liệu cá nhân trong catalog.

### 8.1. Thông tin tối thiểu phải lưu

- Asset ID, nguồn, phiên bản nội dung/schema, owner.
- Category, mức đề xuất, mức hiệu lực, chính sách và trạng thái review.
- Lý do theo tác động và điều kiện phạm vi.
- Mục đích xử lý, người dùng/bên nhận, lineage và những bản sao quan trọng.
- Người quyết định, người phê duyệt nếu cần, thời điểm và bằng chứng.
- Mapping sang quyền, masking, export, retention, xóa.
- Các thay đổi sẽ khiến nhãn phải được đánh giá lại.

## 9. Thiết kế UI/workflow để tránh owner chọn mức tùy tiện

Một giao diện chỉ có dropdown PUBLIC–SECRET dễ khiến owner chọn mức thuận tiện nhất. Giao diện nên cung cấp:

1. Asset ID, nguồn, schema và mục đích đã được xác minh.
2. Danh sách category và cảnh báo tự động có evidence metadata.
3. Câu hỏi tác động khi lộ, sửa, mất và đối tượng bị ảnh hưởng.
4. Mức tối thiểu bắt buộc theo policy nếu có.
5. Các mức có thể chọn cùng mô tả, không chỉ tên.
6. Lý do bắt buộc, bằng chứng và điểm chưa chắc chắn.
7. Preview về tác động kỹ thuật khi đổi mức: quyền xem, export, masking, DLP.
8. Review route rõ ràng nếu mức cao, hạ mức hoặc xung đột.
9. Nút gửi duyệt phân biệt với hành động làm nhãn có hiệu lực.
10. Audit trail và content version nhằm tránh áp nhãn cho nội dung đã đổi.

Có thể định nghĩa trạng thái **DRAFT**, **PENDING_REVIEW**, **APPROVED**, **REJECTED**, **SUPERSEDED**, **EXPIRED**. Một tài sản **UNCLASSIFIED** hoặc **UNSCANNED** không đồng nghĩa PUBLIC; cần mặc định bảo vệ và giới hạn thao tác nhạy cảm theo policy.

## 10. Hạ mức, nâng mức và xung đột với classifier

### 10.1. Khi phát hiện nội dung nhạy cảm mới

Nếu một file trước đây INTERNAL nay được phát hiện có credential production, cần áp dụng mức bảo vệ thận trọng ngay theo chính sách, kiểm tra bản sao, xử lý credential có khả năng lộ và chuyển owner/security review. **Chỉ đổi nhãn thành SECRET không khắc phục việc khóa đã bị tiết lộ**.

### 10.2. Hạ mức đòi bằng chứng

Một yêu cầu chuyển CONFIDENTIAL sang INTERNAL nên có:

- Phiên bản dữ liệu mới và lý do thay đổi.
- Phương pháp giảm dữ liệu hoặc redaction, kết quả kiểm chứng ở mọi lớp.
- Đánh giá khả năng tái nhận diện, nhóm nhỏ và nguồn có thể liên kết.
- Xem xét điều kiện hợp đồng, nghĩa vụ, bên nhận và mục đích.
- Người có thẩm quyền phê duyệt và lịch sử thay đổi.
- Kế hoạch đồng bộ quyền/nhãn cho các bản sao bị ảnh hưởng.

Không hạ mức chỉ vì chuẩn bị gửi tệp cho đối tác hoặc vì đã băm một cột. Nếu thiếu chứng cứ, giữ mức bảo vệ hiện hành và yêu cầu đánh giá bổ sung.

### 10.3. Khi owner và rule engine đưa ra mức khác nhau

Ví dụ owner chọn INTERNAL, còn rule engine phát hiện nguồn đã xác minh CONFIDENTIAL. Hệ thống không nên chạy theo quy tắc “ai sửa sau thì thắng”. Cần kiểm tra schema, provenance, nội dung, phạm vi và mức bắt buộc; khi chưa giải quyết xung đột, chọn **PENDING_REVIEW** với bảo vệ phù hợp.

Quyết định cuối phải lưu rule/version, reviewer, rationale và ảnh hưởng đến downstream.

## 11. Owner chọn mức phải gắn với mục đích và minimization

Một asset có thể cần bảo vệ cao nhưng **vẫn đang thu thập hoặc chia sẻ nhiều trường hơn cần thiết**. Mã hóa tốt không làm việc thu thập thừa trở thành hợp lý.

Ví dụ một nền tảng đặt lịch có bảng chứa tên, email, thời gian hẹn, ghi chú tự do và trạng thái. Nhóm báo cáo chỉ cần số lịch hoàn tất theo ngày.

Một quy trình tốt:

1. Data owner xác nhận mục đích **daily_completed_appointment_count**.
2. Engineering tạo tập chỉ có ngày và tổng số cuộc hẹn, không xuất email hoặc ghi chú.
3. Security kiểm tra quyền, khả năng export và nguy cơ suy luận khi nhóm ít bản ghi.
4. Owner đánh giá mức bảo vệ của **asset dẫn xuất**, giữ lineage tới nguồn.
5. Dùng retention riêng cho báo cáo, không giữ dữ liệu nguồn lâu hơn chỉ vì dashboard cần lịch sử.

Phân loại và minimization là **hai kiểm soát bổ trợ**: một kiểm soát bảo vệ dữ liệu cần sử dụng; kiểm soát kia giảm số dữ liệu cần giữ và rủi ro ngay từ gốc.

### 11.1. Retention không phụ thuộc duy nhất vào mức nhãn

Hai asset CONFIDENTIAL có thể có vòng đời khác nhau: bản ghi giao dịch, ticket hỗ trợ và log sự cố có mục đích cũng như nghĩa vụ khác nhau. Owner xác định mục đích và mốc kết thúc; privacy/legal xác nhận các nghĩa vụ cần giữ; engineering triển khai purge, backup lifecycle và xử lý sau restore.

Không chọn một thời hạn cố định chỉ vì asset là SECRET. Cũng không giữ mọi bản sao đến hạn cuối cùng của tài sản gốc nếu bản sao có thể xóa sớm theo mục đích đã duyệt.

## 12. Đưa kết quả chọn mức đến điểm thực thi

Một quyết định APPROVED chỉ có ý nghĩa khi nó ảnh hưởng hành vi thật của các hệ thống.

~~~text
authorizeDataUse(actor, assetId, purposeId, destination, fields):
    asset = inventory.getVerifiedAsset(assetId)
    label = classificationRegistry.getEffectiveApprovedLabel(
        assetId, asset.contentVersion
    )
    purpose = purposeRegistry.getApproved(purposeId)

    if asset is missing or label is missing:
        deny("Unknown asset or unverified classification")

    if purpose is missing:
        deny("Unknown processing purpose")

    if not processingConditions.satisfied(asset, purpose, destination):
        deny("Processing conditions not satisfied")

    if not accessPolicy.allows(actor, asset, label, purpose, destination):
        deny("Actor or recipient lacks authorization")

    if not fieldScope.allows(fields, asset, purpose):
        deny("Requested fields exceed approved purpose")

    output = readOnlyMinimumAllowedData(asset, fields, purpose)
    output = applyProtectionAndMasking(output, label, destination)

    if not receiverCanEnforceControls(destination, label):
        deny("Recipient cannot protect output")

    registerDerivedAssetAndRetention(output, asset, purpose)
    auditMetadataOnly(actor.id, asset.id, label.decisionId, "allowed")
    deliverUnderApprovedControls(output, destination)
~~~

Đây là **pseudocode minh họa**, không phải một thành phần hoàn chỉnh. Production còn cần xử lý thay đổi phiên bản giữa kiểm tra và đọc, quyền theo bản ghi, transaction, retry, file tạm và việc ghi lineage thất bại sau khi chia sẻ.

| Điểm thực thi | Cách dùng nhãn | Kiểm chứng |
|---|---|---|
| Database/API | Quyền đọc, lọc field/row, masking | Negative tests với tài khoản sai quyền |
| File/object storage | Quyền tải, link chia sẻ, version | Test export và phân quyền |
| Email/DLP | Chặn hoặc review gửi dữ liệu ra ngoài | Thử recipient chưa duyệt |
| BI/warehouse | Dataset tổng hợp thay cho dữ liệu gốc | Kiểm tra phạm vi và mục đích |
| Search/AI/RAG | Lọc tài liệu/chunk trước retrieval | Test người không có quyền |
| Log/traces | Không sao chép secret hoặc payload thừa | Test đường lỗi |
| Backup/restore | Giữ quyền, nhãn và trạng thái xóa | Diễn tập restore |
| Retention/deletion | Xóa đúng nguồn, bản sao và dẫn xuất | Job status và bằng chứng |

Không nhận nhãn PUBLIC do client tùy ý gửi làm cơ sở cấp quyền; **nguồn nhãn phải đáng tin và có quyết định đang hiệu lực**.

## 13. Tình huống: owner phân loại nền tảng hỗ trợ khách hàng

Một nền tảng có các asset:

| Asset | Dữ liệu | Đánh giá sơ bộ cần làm |
|---|---|---|
| **customer_accounts** | Email, số điện thoại, account ID | Khả năng nhận diện, phạm vi dùng, bảo vệ theo trường |
| **support_tickets** | Nội dung tự do và file đính kèm | Có thể chứa dữ liệu nhạy cảm chưa dự đoán được |
| **operations_logs** | Route, request ID, lỗi, đôi khi raw query | Chặn dữ liệu thừa ở nguồn, phân loại log theo nội dung |
| **monthly_ticket_stats** | Số ticket theo tháng/nhóm | Đánh giá khả năng suy luận của nhóm nhỏ |
| **ai_search_index** | Chunks và embeddings từ ticket | Giữ provenance, quyền và retention |
| **staging_db_copy** | Một phần dữ liệu production | Không tự hạ mức do đổi môi trường |
| **customer_exports** | CSV gửi đối tác hỗ trợ | Mục đích/bên nhận được duyệt, bảo vệ và xóa bản sao |

Data owner có thể chọn mức phù hợp cho **support_tickets** theo tác động của dữ liệu liên kết tới khách hàng và ghi chú tự do; security owner kiểm tra phân quyền và nơi chia sẻ; engineering triển khai policy. **Monthly_ticket_stats** có thể được đánh giá ở mức thấp hơn nếu thực sự được tổng hợp, giảm chi tiết và không còn nguy cơ suy luận đáng kể.

Nếu nhóm kỹ thuật muốn dùng **staging_db_copy** cho kiểm thử, data owner nên yêu cầu sử dụng dữ liệu giả lập hoặc phương án giảm dữ liệu được duyệt, thay vì đổi nhãn vì “chỉ dùng nội bộ”.

### 13.1. Một quyết định kém và một quyết định tốt

**Kém:** “Chọn INTERNAL vì dữ liệu do nhóm tôi tạo. Cần gửi cho vendor nên không thể chọn CONFIDENTIAL.”

**Tốt hơn:** “Đây là bản tổng hợp số ticket theo tuần, không chứa định danh trực tiếp; đã kiểm tra nguy cơ nhóm nhỏ và các nguồn có thể kết hợp. Đề xuất mức INTERNAL cho đúng bản dẫn xuất V3, giữ mức của nguồn và yêu cầu security review trước chia sẻ vendor theo mục đích đã duyệt.”

Câu thứ hai có **phạm vi, phiên bản, tác động và điều kiện** để kiểm chứng, thay vì lý do thuận tiện.

## 14. Kiểm thử quy trình owner chọn mức

| Trường hợp | Thao tác | Kết quả cần đạt |
|---|---|---|
| Thiếu owner | Gắn nhãn cho asset chưa có owner được xác minh | Không tự APPROVED |
| Sai thẩm quyền | Nhân viên khác nhóm đổi mức | Bị từ chối, có audit |
| Thiếu lý do | Chọn PUBLIC mà không có căn cứ công bố | Bị yêu cầu bổ sung/review |
| Thấp hơn mức bắt buộc | Đề xuất INTERNAL cho trường chứa khóa xác thực theo policy | Bị chặn/chuyển cấp |
| Xung đột classifier | Owner chọn thấp hơn nhãn nguồn đã xác minh | PENDING_REVIEW; không tự hạ |
| Hạ mức không phê duyệt | API cố đổi SECRET thành INTERNAL | Không có hiệu lực |
| Schema mới | Thêm trường liên hệ hoặc ghi chú nhạy cảm | Kích hoạt phân loại lại |
| Content version thay đổi | Tệp bị chỉnh sửa sau phê duyệt | Không áp nhãn cũ cho nội dung mới |
| Bản sao CSV | Export từ nguồn CONFIDENTIAL | Giữ nhãn/kiểm soát hoặc tạo bản giảm dữ liệu đã duyệt |
| Nhãn bị mất | Event/asset downstream thiếu metadata | Không coi mặc định PUBLIC |
| Người nhận mới | Gửi tài liệu cho vendor chưa duyệt | Chặn và review |
| Trường ngoài scope | Dashboard yêu cầu email cùng số liệu tổng hợp | Không xuất trường ngoài mục đích |
| Log và traces | API lỗi với dữ liệu nhạy cảm giả lập | Không ghi payload nhạy cảm |
| DLP | Gửi tệp SECRET ra email ngoài | Bị chặn theo policy |
| Phân loại lại bản tổng hợp | Dùng bảng đã bỏ identifier nhưng nhóm quá nhỏ | Không tự hạ trước khi đánh giá nguy cơ suy luận |
| Backup restore | Khôi phục snapshot có nhãn cũ | Đồng bộ lại nhãn, quyền và quyết định xóa |
| Retention | Tới hạn xóa asset và bản export | Task purge có chứng cứ, retry và xử lý bản sao |
| Lịch sử | Chọn mức, thay lý do, phê duyệt lại | Có actor, timestamp, version, rationale và audit |

Các bài test phải dùng dữ liệu giả lập hoặc dữ liệu đã được phép; tránh tạo thêm bản sao thông tin thật chỉ để kiểm tra chức năng.

### 14.1. Chỉ số vận hành

- Tỷ lệ asset có owner, nhãn, category và lý do được xác minh.
- Số quyết định DRAFT/PENDING_REVIEW quá hạn.
- Số yêu cầu hạ mức, tỷ lệ có review và bằng chứng.
- Tỷ lệ schema/content/purpose thay đổi kích hoạt rà soát.
- Số mâu thuẫn giữa owner và classifier được giải quyết đúng hạn.
- Tỷ lệ bản sao và asset dẫn xuất giữ provenance và nhãn.
- Số lần export sai phạm vi bị ngăn chặn.
- Tỷ lệ retention/xóa được kiểm chứng ở downstream.
- Số sự cố liên quan nhãn thiếu, nhãn sai hoặc quyền quá rộng.

Không đo chất lượng chỉ bằng tỷ lệ tài liệu gắn nhãn SECRET: **gắn quá cao** gây khó vận hành; **gắn quá thấp** tạo lỗ hổng. Mục tiêu là mức phù hợp và kiểm soát hoạt động.

## 15. Sai lầm thường gặp

1. Owner chọn cấp theo cảm giác, không có tiêu chí tác động.
2. Nhầm người tạo file hoặc DBA với data owner có thẩm quyền.
3. Hạ mức để tiện chia sẻ, không giảm dữ liệu hay rủi ro thực.
4. Dựa vào tên field mà bỏ qua ghi chú tự do và file đính kèm.
5. Cho rằng có mã hóa thì được thu thập và giữ nhiều dữ liệu hơn.
6. Nhìn chỉ UI masking trong khi API/export còn giá trị nguyên bản.
7. Coi dữ liệu ở staging/test luôn ít nhạy cảm hơn production.
8. Xem mức CONFIDENTIAL là căn cứ pháp lý cho mọi mục đích.
9. Dùng một TTL cố định theo nhãn mà không xét mục đích và nghĩa vụ.
10. Không lưu owner, lý do, version và người phê duyệt.
11. Để người xuất dữ liệu tự hạ cấp và tự duyệt.
12. Không xử lý xung đột giữa nhãn owner và nhãn nguồn đáng tin.
13. Không cập nhật nhãn khi schema, source hoặc người nhận thay đổi.
14. Quên nhãn ở OCR, transcript, search, AI/RAG, log, backup và bản export.
15. Chỉ xóa asset chính, bỏ dữ liệu dẫn xuất và bản sao.
16. Coi UNCLASSIFIED hoặc quét không được là PUBLIC.
17. Phê duyệt trong catalog nhưng không kiểm thử quyền thực tế.
18. Không xem lại ngoại lệ và quyết định đã hết hiệu lực.

## 16. Bài tập thực hành: lựa chọn mức và chứng minh quyết định

**Bối cảnh:** Một ứng dụng đặt lịch có bảng lịch hẹn, ticket hỗ trợ, log vận hành, tập dữ liệu báo cáo tháng, kho tài liệu PDF, AI search index và môi trường staging. Hệ thống dùng bốn mức minh họa **PUBLIC / INTERNAL / CONFIDENTIAL / SECRET**. Owner của đội hỗ trợ được yêu cầu chọn mức cho các asset, trong khi nhóm sản phẩm muốn chia sẻ dashboard với đối tác.

Hãy thực hiện:

1. Lập inventory gồm asset, owner, nguồn, purpose, category, người nhận, nơi lưu và bản sao.
2. Đề xuất mức sơ bộ cho mỗi asset; ghi tác động nếu lộ, sửa hoặc mất và điểm còn chưa biết.
3. Xác định các trường hợp cần security owner hoặc privacy/legal tham vấn, không tự suy đoán nghĩa vụ.
4. Thiết kế bảng câu hỏi để owner xác định mức phù hợp khi file có ảnh hoặc ghi chú tự do.
5. Lập một hồ sơ YAML gồm decision ID, asset version, proposed level, effective level, rationale, review state, approver và policy references.
6. Giải thích cách tránh việc owner tự hạ mức chỉ vì cần gửi báo cáo cho vendor.
7. Thiết kế dataset tổng hợp tối thiểu, kiểm tra nhóm nhỏ và tạo asset dẫn xuất có nhãn/retention riêng.
8. Nêu cách truyền nhãn theo luồng PDF → OCR → chunks → AI index; mô tả việc xóa cả bản dẫn xuất khi hết mục đích.
9. Thiết kế quy trình xử lý nếu classifier phát hiện khóa bí mật trong một tài liệu owner đã gắn INTERNAL.
10. Đề xuất ít nhất tám test gồm thẩm quyền owner, hạ mức, thay đổi phiên bản, sai người nhận, DLP, masking, logging và backup/restore.

**Gợi ý:** Đánh giá theo hậu quả thực tế, không chỉ tên asset. Một thống kê tổng hợp có thể phù hợp mức thấp hơn nguồn sau khi kiểm chứng, nhưng ghi chú tự do và PDF scan có rủi ro bỏ sót thông tin. Khi xung đột nhãn, giữ bảo vệ thích hợp và chuyển review. Với vendor, phải kiểm tra mục đích, tập trường, phạm vi chia sẻ và bên nhận. Bản sao staging, search index và backup cũng cần có nhãn và vòng đời rõ ràng.

**Ghi nhớ:** *Owner chọn mức* là **quyết định quản trị có trách nhiệm**, trong đó data owner hiểu dữ liệu và tác động để lựa chọn cấp bảo vệ theo taxonomy của tổ chức. Nhãn phải có chủ thể quyết định, phạm vi, lý do, phiên bản và bằng chứng; trường hợp rủi ro cao hoặc hạ mức cần review phù hợp. Quyết định chỉ tạo giá trị khi được thực thi qua phân quyền, purpose limitation, masking, DLP, retention, xóa và các bản sao của dữ liệu.
