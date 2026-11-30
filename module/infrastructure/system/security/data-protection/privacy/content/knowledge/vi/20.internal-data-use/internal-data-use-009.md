# Rà soát truy cập định kỳ

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **rà soát truy cập định kỳ (periodic access review, access recertification)** và vì sao một quyền từng được cấp hợp lệ vẫn có thể trở thành quyền truy cập dữ liệu cá nhân không còn phù hợp.
2. Phân biệt **xác thực, cấp quyền, theo dõi truy cập, rà soát quyền và kiểm toán**; biết hoạt động nào phải diễn ra liên tục và hoạt động nào được lên lịch.
3. Xây dựng danh mục **người dùng, nhóm quyền, tài khoản dịch vụ, nhà thầu, API token, ứng dụng, kho dữ liệu và dữ liệu dẫn xuất** để xác định phạm vi rà soát.
4. Đánh giá quyền dựa trên **vai trò, nhiệm vụ hiện tại, quan hệ với hồ sơ, mục đích xử lý, mức cần thiết, loại dữ liệu, nơi nhận và thời hạn**.
5. Thiết kế chu kỳ theo **rủi ro** và xác định sự kiện phải rà soát ngay, không chờ đến kỳ kế tiếp.
6. Tổ chức quy trình **thu thập bằng chứng → xác định người thẩm định → quyết định giữ/sửa/thu hồi → thực thi → xác minh → lưu vết**.
7. Quản lý quyền đặc quyền, tài khoản không phải con người, quyền thừa hưởng qua nhóm, export, BI, notebook, môi trường thử nghiệm, đối tác và quyền truy cập khẩn cấp.
8. Kết hợp **Privacy by Design, tối thiểu hóa dữ liệu, quyền chủ thể, điều kiện xử lý và retention** để rà soát đúng mục đích thay vì chỉ nhìn tên role.
9. Sử dụng bảng quyết định, ví dụ SQL/JavaScript/YAML, các tình huống thực hành và checklist để xây dựng chương trình có thể kiểm chứng.

> **Thông điệp chính:** Một tài khoản vẫn đăng nhập được không có nghĩa nó còn cần, được phép hoặc nên được xem **mọi dữ liệu đã từng được cấp**. Rà soát truy cập định kỳ là quá trình xác nhận lại **“ai hoặc hệ thống nào, truy cập dữ liệu nào, làm gì, cho mục đích gì, dựa trên quan hệ và điều kiện nào, trong bao lâu?”** — rồi **thu hồi hoặc giảm quyền** không còn cần thiết bằng bằng chứng thực thi.

**Phạm vi:** Đây là bài học thuộc chương *Sử dụng dữ liệu nội bộ* của mô-đun bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân. Ví dụ tập trung vào hệ thống học tập, API, cloud, dữ liệu phân tích và AI nhưng áp dụng tư duy chung cho nhiều ngành. Các mốc thời gian rà soát, quy tắc pháp lý và ví dụ cấu hình dưới đây là **đề xuất thiết kế**, không phải nghĩa vụ bắt buộc giống nhau ở mọi quốc gia. Khi triển khai thực tế phải xem luật hiện hành, hợp đồng, phân loại dữ liệu và mức rủi ro cụ thể.

## 2. Rà soát truy cập định kỳ là gì?

**Rà soát truy cập định kỳ** là hoạt động **tái xác nhận theo kế hoạch** rằng các quyền đã cấp vẫn phù hợp với nhiệm vụ, mục đích, phạm vi dữ liệu và điều kiện hiện hành; nếu không, tổ chức phải điều chỉnh hoặc thu hồi và kiểm tra kết quả.

Một chu kỳ rà soát nên trả lời tối thiểu:

- **Ai** đang sở hữu hoặc sử dụng quyền? Người, tài khoản dịch vụ, nhà thầu, ứng dụng hay workload?
- **Quyền xuất phát từ đâu?** Cấp trực tiếp, nhóm, vai trò, chính sách ABAC, tài khoản dùng chung, quyền ủy quyền hay tích hợp?
- **Truy cập tới cái gì?** Hệ thống, bảng, trường dữ liệu, bản ghi, tập dữ liệu, file export, dashboard hoặc tài nguyên cloud?
- **Làm gì được?** Đọc, ghi, sửa, xóa, xuất, chuyển, chia sẻ, chạy truy vấn, huấn luyện AI, quản trị chính sách?
- **Vì sao vẫn cần?** Nhiệm vụ/mục đích được phê duyệt và quan hệ hiện tại với dữ liệu là gì?
- **Điều kiện nào giới hạn?** Thời gian, trạng thái nhân sự, lớp học, vụ việc hỗ trợ, mức nhạy cảm, quyền của cá nhân, bên nhận?
- **Cần xử lý gì?** Giữ, giảm quyền, chuyển role, tạm ngừng, thu hồi, xin bổ sung bằng chứng hoặc mở điều tra?
- **Ai kiểm chứng?** Người thẩm định, người thi hành thay đổi, người xác nhận không còn đường truy cập thừa.

**Đơn vị rà soát** không nên chỉ là danh sách tên người dùng. Về bản chất, đó là một **quan hệ truy cập hữu hiệu (effective access)** giữa chủ thể, hành động, dữ liệu và điều kiện.

### 2.1. Tình huống nhỏ

Giáo viên A từng được phân công lớp 7A và có quyền xem điểm của học viên lớp đó. Sau học kỳ, A chuyển sang lớp khác nhưng nhóm quyền trên hệ thống chưa đổi. Rà soát định kỳ phát hiện quyền vẫn tồn tại và yêu cầu **thu hồi quyền xem lớp 7A**, dù A chưa từng đăng nhập trái phép.

Đó là **giảm rủi ro từ trước sự cố**, không đợi audit log cho thấy một hành vi bất thường.

## 3. Phân biệt năm hoạt động dễ bị gọi chung là “kiểm tra quyền”

| Hoạt động | Câu hỏi cốt lõi | Thời điểm | Ví dụ |
| --- | --- | --- | --- |
| **Authentication – xác thực** | Người/hệ thống gọi có đúng danh tính? | Khi đăng nhập/gọi API | MFA, token hợp lệ |
| **Authorization – quyết định cấp quyền** | Thao tác hiện tại được phép trong ngữ cảnh này? | Tại điểm thực thi | Chỉ xem học viên lớp được giao |
| **Access provisioning – cấp/sửa/thu hồi quyền** | Ai yêu cầu, ai duyệt và hệ thống gán quyền gì? | Khi có thay đổi | Cấp role instructor, thu hồi khi chuyển nhóm |
| **Monitoring – giám sát thực tế** | Có hành vi đáng ngờ hoặc vượt chuẩn? | Liên tục hoặc gần thời gian thực | Tải hàng loạt CSV ngoài giờ |
| **Periodic access review – tái chứng nhận** | Quyền **đang tồn tại** còn cần và đúng phạm vi? | Theo lịch và khi có trigger | Chủ dữ liệu xác nhận lại từng quyền |
| **Audit – kiểm toán** | Quy trình và kiểm soát có được thực hiện hiệu quả? | Theo phạm vi kiểm toán | Đối chiếu quyết định với log và quyền runtime |

**Không thay thế nhau:** MFA mạnh không ngăn giáo viên còn quyền ở lớp cũ; một chiến dịch rà soát hàng quý không thay được cơ chế **thu hồi ngay** khi nhân viên rời công ty.

### 3.1. Vì sao chỉ xem log truy cập là chưa đủ?

Nếu một tài khoản có quyền đọc hồ sơ sức khỏe nhưng **chưa sử dụng trong sáu tháng**, log không chứng minh quyền cần được giữ. Ngược lại, một dịch vụ có quyền dùng hằng ngày vẫn có thể **đang dùng dữ liệu ngoài mục đích**.

Log là một nguồn **bằng chứng bổ sung**, không phải tiêu chí duy nhất để giữ hoặc bỏ quyền.

## 4. Gốc rễ privacy: quyền đã được cấp vẫn có thể không phù hợp

An toàn thông tin thường hỏi: người dùng có được **truy cập hợp lệ theo hệ thống** không?

Bảo vệ quyền riêng tư hỏi thêm:

1. Quyền đó phục vụ **mục đích xử lý đã được xác định** nào?
2. Cần toàn bộ bảng hay chỉ **những trường/bản ghi tối thiểu**?
3. Người truy cập có **quan hệ nghiệp vụ** với cá nhân có dữ liệu không?
4. Có quyền xem màn hình nhưng **không được export/chuyển** không?
5. Dữ liệu có được dùng để **suy luận, lập hồ sơ hoặc ra quyết định** ngoài mục đích ban đầu không?
6. Người dùng đã thay đổi lựa chọn hoặc thực hiện **quyền hạn chế/xóa/phản đối** trong phạm vi áp dụng chưa?
7. Quyền được giữ **vĩnh viễn vì tiện công việc** hay có ngày hết hiệu lực và lý do?

### 4.1. Ví dụ quyền kỹ thuật hợp lệ nhưng rủi ro privacy

Một nhân viên phân tích có `SELECT` trên bảng `learner_profiles`. Query chạy thành công. Tuy nhiên, nhiệm vụ hiện tại chỉ cần **tổng số lượt hoàn thành theo khóa**, không cần email, địa chỉ hoặc ghi chú hỗ trợ.

**Rà soát đúng** không chỉ tick “analyst vẫn làm việc tại công ty”, mà đặt câu hỏi: có thể thay quyền đọc bảng thô bằng **view tổng hợp** hay không?

### 4.2. Privacy by Design và mặc định ít quyền

Quyền truy cập nên được thiết kế:
- Chỉ cấp khi đã xác định nhu cầu/mục đích.
- Giảm dữ liệu và thao tác.
- Có thời hạn hoặc điều kiện tự mất khi nhiệm vụ kết thúc.
- Khó bị mở rộng bằng thay đổi nhóm không qua kiểm soát.
- Có thể thu hồi nhanh và **kiểm chứng được**.

Định kỳ rà soát là **tuyến phòng vệ sau cấp quyền**, không phải lý do bỏ thiết kế quyền tối thiểu ngay từ đầu.

## 5. Kiểm kê đầy đủ: “ai đang có quyền?”

### 5.1. Danh mục danh tính phải rộng hơn nhân viên

| Nhóm danh tính | Ví dụ | Rủi ro khi bỏ khỏi đợt rà soát |
| --- | --- | --- |
| Nhân viên chính thức | Giáo viên, kế toán, nhân viên hỗ trợ | Quyền còn sau chuyển vai trò |
| Nhân sự thời vụ/thực tập | Trợ giảng theo học kỳ | Hết hợp đồng nhưng token còn |
| Nhà thầu bên ngoài | Kỹ sư vendor, dịch vụ hỗ trợ | Tài khoản đối tác vẫn xem dữ liệu |
| Tài khoản đặc quyền | Admin DB, cloud owner, break-glass | Truy cập vượt giới hạn bình thường |
| Tài khoản dịch vụ | ETL bot, scheduler, webhook consumer | Quyền toàn bảng để chạy một job nhỏ |
| Workload/machine identity | Cloud role, Kubernetes service account | Quyền tiếp cận kho khác ngoài nhiệm vụ |
| API client/token | Ứng dụng nội bộ và bên ngoài | Credential sống lâu, scope quá rộng |
| Nhóm và vai trò | IAM group, data warehouse role | Quyền thừa hưởng không thấy nếu chỉ xem direct grant |
| Tài khoản dùng chung | Legacy admin, automation user | Khó quy trách nhiệm cá nhân |
| Tài khoản kỹ thuật ngừng dùng | Dự án thử nghiệm, bot cũ | Credential mồ côi còn quyền nhạy cảm |

Đừng giả định `account_type=service` nghĩa là không liên quan dữ liệu cá nhân. **Mọi danh tính có thể xử lý dữ liệu** cần owner và giới hạn thích hợp.

### 5.2. Mỗi identity cần metadata gì?

- Mã danh tính ổn định, loại và **owner hiện tại**.
- Nguồn danh tính: HR, IAM, nhà thầu, dự án, cloud.
- Trạng thái đang hoạt động, tạm khóa hoặc hết nhiệm vụ.
- Đơn vị, chức năng, dự án, vai trò nghiệp vụ.
- Người phê duyệt quyền ban đầu và lý do.
- Phạm vi dữ liệu, thao tác và mục đích.
- Ngày cấp, thời điểm hết hạn hoặc điều kiện thu hồi.
- Ngày dùng gần nhất **nếu có nguồn tin cậy**, không đồng nhất với “còn cần”.
- Các nhóm, vai trò, token và quyền thừa hưởng.
- Mức ưu tiên rà soát và kỳ tiếp theo.

### 5.3. Tài khoản không có owner là phát hiện phải xử lý

Một principal tên `old-analytics-bot` không có nhóm chịu trách nhiệm không nên được tái xác nhận dựa vào việc “có vẻ vẫn chạy”. Cần **tìm owner, cô lập/chặn phù hợp hoặc điều tra tác động**, tránh một chiến dịch chỉ tick giữ mọi tài khoản chưa rõ.

## 6. Kiểm kê đầy đủ: “đang truy cập tài sản dữ liệu nào?”

Để rà soát quyền hiệu quả, cần danh mục tài nguyên chứa hoặc có khả năng tạo dữ liệu cá nhân:

- Ứng dụng nghiệp vụ, hệ thống hỗ trợ/CRM.
- Database quan hệ, NoSQL, object storage, document repository.
- API quản trị, cổng export, webhook, file transfer.
- Kho báo cáo, warehouse, lakehouse, data mart.
- Dashboard BI và lịch gửi báo cáo tự động.
- Notebook, máy phân tích và môi trường phát triển/test.
- Feature store, vector store, tập dữ liệu huấn luyện, inference logs và kết quả AI.
- Cache, search index, replica và backup.
- Công cụ logs, APM, session replay hoặc crash monitoring.
- Nhà cung cấp SaaS/cloud và tài khoản truy cập từ xa.
- File chia sẻ qua hệ thống nội bộ, tệp tải về hoặc kho đồng bộ nhóm.

### 6.1. Phân loại quyền theo tác động

| Quyền | Tác động quyền riêng tư cần xét |
| --- | --- |
| Xem một bản ghi | Có đúng quan hệ và mục đích? |
| Xem toàn bộ lớp/nhóm | Có dữ liệu người không thuộc nhiệm vụ? |
| Xem dữ liệu nhạy cảm | Có điều kiện và kiểm soát bổ sung? |
| Tải danh sách cá nhân | Có thể tạo bản sao khó thu hồi? |
| Chạy truy vấn tùy ý | Có thể kết hợp dữ liệu hoặc lọc ra thông tin riêng tư? |
| Gửi tới vendor | Có bên nhận/mục đích riêng và điều kiện chia sẻ? |
| Tạo mô hình/điểm suy luận | Có mục đích xử lý thứ cấp và tác động mới? |
| Sửa/xóa dữ liệu | Có thể làm hỏng độ chính xác hoặc thực hiện quyền sai? |
| Quản lý IAM/policy | Có thể tự cấp quyền và che dấu thay đổi? |
| Xem log/backup | Có thể tiếp cận dữ liệu ngoài đường ứng dụng thông thường? |

Một nhóm có `READ` trên dashboard chỉ có chỉ số tổng hợp có thể ít rủi ro hơn nhóm có **query thô và export vô hạn**, dù tên permission đều là “đọc”.

## 7. Những dữ liệu đầu vào để xác định quyền hữu hiệu

Một lần rà soát cần **snapshot có thời điểm rõ** của:

1. Danh tính và trạng thái nhân sự/đối tác.
2. Role trực tiếp và nhóm lồng nhau.
3. Quyền trên ứng dụng, database, cloud và API.
4. Quan hệ nghiệp vụ: giáo viên–lớp, hỗ trợ–case, nhân viên–dự án.
5. Phân loại dữ liệu và chủ sở hữu dữ liệu.
6. Mục đích đã được duyệt, phạm vi thao tác và bên nhận.
7. Hạn hiệu lực, điều kiện cấp quyền khẩn cấp hoặc ngoại lệ.
8. Bằng chứng sử dụng gần đây và hành vi xuất dữ liệu nếu phù hợp.
9. Trạng thái policy và điều kiện xử lý liên quan.
10. Các quyền **được thừa hưởng**, role chaining và service account impersonation.

### 7.1. Quyền thừa hưởng dễ gây bỏ sót

Ví dụ:
- Người A thuộc nhóm `instructors`.
- Nhóm `instructors` được gán role `course_readers`.
- Role `course_readers` có quyền truy vấn một data mart.
- Role database lại cho export toàn bộ lớp khi không có row filtering.

Nếu chỉ hỏi “A có được cấp quyền trực tiếp vào bảng không?”, kết quả có thể là “không”, dù **A vẫn có đường truy cập hữu hiệu**.

### 7.2. Snapshot phải đủ mới

Nếu dữ liệu IAM chụp đầu tháng, còn hợp đồng nhà thầu kết thúc hôm qua, người thẩm định có thể tái chứng nhận sai. Cần chỉ rõ **thời điểm lấy dữ liệu**, xử lý thay đổi trong lúc campaign chạy và đối soát lại trước khi đóng.

## 8. Nguyên tắc lựa chọn chu kỳ rà soát theo rủi ro

Không có một tần suất **hằng tháng/hằng quý/hằng năm** được mặc nhiên áp cho mọi hệ thống, vai trò hay quốc gia. Tần suất phải được xác định theo nghĩa vụ áp dụng và tác động.

Có thể dùng ví dụ **lịch nội bộ định hướng**:

| Phạm vi | Mức quan tâm | Chu kỳ minh họa cần xem xét |
| --- | --- | --- |
| Đặc quyền cloud, root, DBA, dữ liệu rất nhạy cảm | Hậu quả lớn và khả năng truy cập rộng | Hằng tháng hoặc theo cơ chế chặt tương đương |
| Quyền export dữ liệu cá nhân số lượng lớn, nhân sự vendor | Lan truyền khó thu hồi | Hằng tháng/quý tùy tình huống |
| Hệ thống nghiệp vụ có hồ sơ định danh thường xuyên | Quyền thay đổi theo vai trò và nhiệm vụ | Hằng quý hoặc theo đánh giá |
| Quyền báo cáo tổng hợp đã được giảm dữ liệu | Tác động thấp hơn nếu thật sự tổng hợp | Hằng nửa năm/năm theo đánh giá |
| Quyền tạm theo dự án/case | Nhu cầu có điểm kết thúc rõ | Tự hết hạn theo công việc, rà soát khi đổi vai trò |
| Break-glass | Quyền cực rộng trong tình huống ngoại lệ | Kiểm tra **sau mỗi lần dùng**, không đợi kỳ |

**Đây không phải SLA tuân thủ theo pháp luật.** Mức rủi ro có thể khiến tổ chức chọn chu kỳ ngắn hơn; nghĩa vụ theo luật, hợp đồng hoặc chuẩn ngành có thể đặt yêu cầu khác.

### 8.1. Các tiêu chí chấm ưu tiên

- Độ nhạy cảm và khối lượng dữ liệu.
- Quyền export, chia sẻ, xóa hoặc chỉnh sửa dữ liệu.
- Quyền truy cập chéo tenant hoặc hàng loạt.
- Khả năng tác động tới trẻ em/người dễ bị tổn thương.
- Mức tự động hóa và quyền của service account.
- Biến động nhân sự/nhiệm vụ và mức tin cậy dữ liệu HR.
- Bên nhận ngoài tổ chức và nơi xử lý.
- Lịch sử sự cố, ngoại lệ, audit finding.
- Khả năng khắc phục nếu dữ liệu bị dùng sai mục đích.
- Tính hiệu quả của thu hồi tự động và kiểm soát tại điểm truy cập.

### 8.2. Nguy cơ của chu kỳ quá dài

Một quyền hỗ trợ khách hàng được cấp cho dự án ngắn hạn có thể tồn tại nhiều tháng sau dự án. Nếu chỉ rà soát cuối năm, hệ thống có một khoảng dài quyền **không còn cần nhưng vẫn hoạt động**.

Giải pháp không chỉ là thêm review: nên cấp **quyền có thời hạn (time-bound access)** và tự thu hồi khi kết thúc nhiệm vụ.

## 9. Những trigger không được chờ đến kỳ kế tiếp

**Rà soát định kỳ bổ sung nhưng không thay thế cơ chế thay đổi theo sự kiện.** Cần đánh giá/thu hồi kịp thời khi:

- Nhân viên nghỉ việc, đổi bộ phận, chuyển dự án hoặc đổi nhiệm vụ.
- Nhà thầu hết hợp đồng hoặc bị chấm dứt dịch vụ.
- Giáo viên không còn phụ trách lớp; agent hỗ trợ đóng case.
- Một tài khoản/token lộ hoặc nghi bị chiếm quyền.
- Phát hiện quyền được cấp rộng nhầm, sai tenant hoặc không có owner.
- Mục đích xử lý bị dừng hoặc thay đổi đáng kể.
- Loại dữ liệu nhạy cảm được thêm vào cùng bảng/vai trò.
- Thêm API export, báo cáo, AI pipeline, vector store hoặc vendor.
- Thay đổi policy, nhóm IAM lồng nhau hoặc điều kiện truy cập cloud.
- Cá nhân thực hiện quyền/hạn chế làm thay đổi khả năng xử lý trong phạm vi liên quan.
- Có sự cố, khiếu nại hoặc dấu hiệu nhân viên truy cập ngoài nhiệm vụ.
- Phát hiện service account cũ, credential không luân chuyển hoặc workload ngừng chạy.

### 9.1. Minh họa joiner–mover–leaver (JML)

```mermaid
flowchart TD
    A["Sự kiện HR / hợp đồng / nhiệm vụ"] --> B{"Loại thay đổi"}
    B -- "Joiner" --> C["Cấp quyền tối thiểu theo nhiệm vụ và thời hạn"]
    B -- "Mover" --> D["Thu hồi quyền cũ trước/đồng thời cấp quyền mới"]
    B -- "Leaver" --> E["Vô hiệu hóa danh tính, phiên, token và tích hợp liên quan"]
    C --> F["Ghi lý do, owner, mục đích và hạn"]
    D --> F
    E --> G["Đối soát quyền hữu hiệu ở các hệ thống"]
    F --> H["Rà soát định kỳ theo rủi ro"]
    G --> H
```

**Điểm dễ lỗi:** Ở tình huống mover, hệ thống chỉ cộng role mới mà không trừ role cũ. Nhân viên tích lũy quyền qua nhiều năm dù mỗi lần cấp đều có phê duyệt.

## 10. Nguyên tắc đánh giá quyền theo vai trò, quan hệ và mục đích

### 10.1. RBAC: vai trò có còn đúng?

**Role-Based Access Control (RBAC)** trả lời người dùng thuộc vai trò nào: giáo viên, nhân viên hỗ trợ, phân tích, admin.

Khi review, hỏi: vai trò đó có đúng **công việc hiện tại** không? Role có bị mở rộng qua các đợt phát triển không? Có một role quá rộng chỉ vì tiện thiết lập không?

### 10.2. ReBAC: quan hệ với dữ liệu còn tồn tại?

**Relationship-Based Access Control (ReBAC)** xem người dùng liên quan hồ sơ thế nào:
- Giáo viên có đang phụ trách lớp?
- Agent có đang được giao case?
- Người quản lý có còn chịu trách nhiệm nhóm?
- Đối tác có còn phục vụ hợp đồng/tài khoản?

Một giáo viên vẫn là giáo viên nhưng **không còn được xem lớp cũ**.

### 10.3. ABAC: ngữ cảnh và thuộc tính còn phù hợp?

**Attribute-Based Access Control (ABAC)** xét đơn vị, phân loại dữ liệu, thời gian, tình trạng hợp đồng, thiết bị, tenant, nhiệm vụ và điều kiện khác.

Review cần kiểm tra **giá trị thuộc tính và nơi cấp thuộc tính**. Một `department=finance` cũ trong token cache có thể mở quyền dù HR đã đổi đơn vị.

### 10.4. Purpose-based access: được xử lý vì mục đích nào?

Cùng role analyst và cùng bảng điểm có thể phục vụ:
- Báo cáo tiến độ tổng hợp.
- Phân tích phát hiện học viên cần hỗ trợ.
- Tiếp thị khóa mới.
- Đào tạo mô hình AI.
- Xếp hạng học bổng.

**Không nên tự gộp những mục đích trên.** Rà soát phải xác nhận quyền gắn với mục đích được đánh giá và phạm vi thực thi, thay vì chỉ có label `ANALYST`.

### 10.5. Một điều kiện đúng chưa đủ

`ROLE_OK AND RELATIONSHIP_OK AND PURPOSE_OK AND DATA_SCOPE_OK AND PRIVACY_CONDITIONS_OK` là mô hình đơn giản giúp tư duy. Nó không phải công thức pháp lý; chính sách cụ thể còn xét quyền, retention, chia sẻ và ngoại lệ theo hoạt động.

## 11. Cấp độ chi tiết: chỉ “được vào hệ thống” là quá thô

Một campaign review nên phân rã quyền thành:

| Lớp | Ví dụ rà soát |
| --- | --- |
| Đăng nhập vào ứng dụng | Còn là người dùng nghiệp vụ của hệ thống? |
| Chức năng | Có cần mở màn hình xem hồ sơ? |
| Bản ghi | Chỉ được xem người trong lớp/case/tenant nào? |
| Trường dữ liệu | Có cần email, ngày sinh, điểm, ghi chú sức khỏe? |
| Hành động | Read, edit, delete, export, share, bulk query? |
| Khối lượng | Được xem từng hồ sơ hay truy vấn toàn bộ? |
| Thời gian | Quyền có hết khi case/dự án kết thúc? |
| Mục đích | Dùng để hỗ trợ, vận hành, phân tích hay quảng cáo? |
| Bên nhận | Có được chuyển thông tin cho SaaS/đối tác? |
| Dữ liệu dẫn xuất | Có được tạo hoặc dùng scoring/embedding không? |

**Một quyết định “giữ quyền sử dụng hệ thống” không mặc nhiên giữ cả quyền xuất dữ liệu hay xem trường nhạy cảm.**

## 12. Ai có thẩm quyền xác nhận lại quyền?

### 12.1. Tránh tự phê duyệt quyền của mình

Người có quyền đặc biệt hoặc là người hưởng lợi từ quyền không nên **tự chứng nhận** rằng quyền vẫn cần trong mọi trường hợp.

Các reviewer có thể gồm:
- Quản lý trực tiếp xác minh **nhiệm vụ và quan hệ nhân sự**.
- Chủ dữ liệu xác minh **loại dữ liệu, mục đích và trường được phép**.
- Chủ ứng dụng xác minh **thao tác/chức năng và cấu hình thực thi**.
- Privacy/legal thẩm định **mục đích hoặc điều kiện xử lý** khi có vấn đề.
- Security/IAM xác minh **quyền hữu hiệu, đặc quyền, cách thu hồi**.
- DPO nếu có tư vấn/giám sát theo chức năng và yêu cầu áp dụng.
- Chủ hợp đồng xác minh **nhà thầu, thời hạn và bên nhận**.

### 12.2. Vì sao chỉ gửi danh sách cho quản lý trực tiếp có thể chưa đủ?

Quản lý biết nhân viên còn làm trong bộ phận nhưng có thể không hiểu một role `data_lake_superuser` cho phép đọc gì, một nhóm BI chứa trường sức khỏe hay một service account được gán quyền cloud nào.

Cần cung cấp **diễn giải quyền bằng ngôn ngữ nghiệp vụ**, mức dữ liệu và hành động, không chỉ ID role.

### 12.3. Phân tách nhiệm vụ reviewer–executor–verifier

Người thẩm định quyết định giữ/giảm quyền. Nhóm IAM/platform thực thi. Người đối soát có thể kiểm tra quyền hữu hiệu sau thay đổi.

Với quyền rất nhạy cảm, nên xem xét **hai lớp thẩm định** hoặc phê duyệt theo ngưỡng, tránh một cá nhân vừa cấp, vừa xác nhận, vừa xóa bằng chứng.

## 13. Vòng đời một chiến dịch rà soát quyền

```mermaid
flowchart TD
    A["Khởi tạo campaign theo rủi ro và scope"] --> B["Chụp snapshot danh tính, quyền hữu hiệu, data assets"]
    B --> C["Làm sạch owner và phân công reviewer"]
    C --> D["Đưa bằng chứng: role, mục đích, quan hệ, lần dùng, hạn"]
    D --> E{"Reviewer quyết định"}
    E -- "Giữ có lý do" --> F["Xác nhận điều kiện/hạn và lưu bằng chứng"]
    E -- "Giảm hoặc thu hồi" --> G["Tạo nhiệm vụ thực thi"]
    E -- "Chưa rõ" --> H["Tạm giữ ở trạng thái an toàn và escalation"]
    G --> I["IAM / app / data platform thực thi"]
    I --> J["Đối soát quyền hữu hiệu, token, nhóm, bản sao"]
    J --> K{"Đã xác minh thay đổi?"}
    K -- "Chưa" --> L["Mở lại remediation và xử lý rủi ro"]
    L --> I
    K -- "Rồi" --> M["Đóng finding, cập nhật baseline và kỳ tiếp theo"]
    F --> M
    H --> N["Finding vẫn mở: escalation và yêu cầu bổ sung bằng chứng"]
    N --> D
```

**Chú ý:** Nhánh “chưa rõ” không nên được tự động đóng như đã xác nhận. Tùy rủi ro, phải có biện pháp an toàn, thời hạn xử lý và escalation; nếu chưa giải quyết thì để **finding mở**. Sơ đồ hiển thị việc quản lý campaign, không có nghĩa ngoại lệ chưa rõ được miễn xử lý.

### 13.1. W1: xác định phạm vi và mục tiêu

- Danh sách hệ thống, kho dữ liệu và data owners.
- Nhóm user, vendor, service account, privileged roles.
- Cấp độ dữ liệu, thao tác và mục đích cần kiểm tra.
- Kỳ review và mốc snapshot.
- Tiêu chí rủi ro, yêu cầu bằng chứng và người chịu trách nhiệm.
- Đường thu hồi, xử lý tranh chấp và rollback an toàn khi sai.

### 13.2. W2: chuẩn hóa quyền và bằng chứng

- Hợp nhất danh tính từ HR, IAM, app và cloud.
- Tính effective access, gồm nhóm lồng nhau và quyền ngầm.
- Gắn data category, owner, purpose và hạn hiệu lực.
- Cung cấp last-used signals nhưng nêu hạn chế của log.
- Đánh dấu quyền không có owner, quá hạn, xung đột hoặc bất thường.

### 13.3. W3: quyết định và thực thi

- Reviewer chọn **keep, reduce, revoke, suspend, investigate**.
- Quyết định giữ cần lý do và phạm vi cụ thể, không chỉ một tick.
- Quyết định giảm/thu hồi cần ticket, người thực thi, thời hạn.
- Thi hành ở mọi điểm cấp quyền, credential và token liên quan.
- Kiểm chứng lại quyền hữu hiệu, không chỉ ticket status.

### 13.4. W4: kết thúc và cải tiến

- Đối chiếu số quyền đã xét với toàn bộ quyền thuộc scope.
- Theo dõi finding chưa xử lý, phản hồi không đủ bằng chứng.
- Cập nhật role design, JML automation, quy tắc hạn.
- Báo cáo rủi ro còn lại và ngoại lệ cho người có thẩm quyền.
- Lưu evidence theo retention và bảo vệ phù hợp.

## 14. Ma trận quyết định reviewer

| Quyết định | Khi nào chọn | Hành động tiếp theo |
| --- | --- | --- |
| **KEEP** | Nhiệm vụ, mục đích, dữ liệu, thao tác và điều kiện vẫn phù hợp | Ghi lý do và thời hạn/kỳ kế |
| **REDUCE** | Chỉ còn cần một phần trường, bản ghi, thao tác hoặc thời gian | Thay role/policy, kiểm chứng bộ lọc |
| **REVOKE** | Không còn nhiệm vụ, mục đích hoặc điều kiện | Thu hồi quyền, phiên/token, xác minh |
| **SUSPEND** | Nghi bị chiếm quyền hoặc chưa xác minh rủi ro cao | Tạm khóa theo quy trình an toàn, điều tra |
| **INVESTIGATE** | Không có owner hoặc thông tin mâu thuẫn | Escalate; không tự mặc định giữ vô hạn |
| **TIME-BOUND EXCEPTION** | Có nhu cầu rõ nhưng cần cách xử lý tạm đặc biệt | Phê duyệt theo thẩm quyền, hạn cứng, giám sát và rà soát lại |

### 14.1. Tại sao “không trả lời = KEEP” có thể nguy hiểm?

Nếu reviewer bỏ qua một yêu cầu, quyền nhạy cảm có thể tiếp tục tồn tại không ai chịu trách nhiệm. Thiết kế cần cơ chế nhắc, escalation, thời hạn và xử lý rủi ro, **không biến im lặng thành xác nhận hợp lệ**.

Không nên áp dụng “không trả lời = xóa mọi quyền ngay” cứng nhắc trên hệ thống vận hành sống còn nếu gây tác động an toàn; cần phân tích chức năng, phương án tạm, trách nhiệm và biện pháp được phê duyệt.

## 15. Tập dữ liệu đưa cho reviewer nên thể hiện gì?

Một dòng trong bảng review có thể gồm:

| Field | Ý nghĩa |
| --- | --- |
| `review_id` | Mã chiến dịch/hồ sơ |
| `principal_ref` | Người/tài khoản dịch vụ |
| `principal_type` | Human, vendor, service, workload |
| `business_owner` | Quản lý hoặc chủ tác vụ |
| `resource_ref` | App, bảng, bucket, dataset, dashboard |
| `effective_privilege` | Quyền thật có thể thực hiện |
| `grant_source` | Trực tiếp, nhóm, role, policy, token |
| `data_classification` | Dữ liệu cá nhân, nhạy cảm, tổng hợp... |
| `purpose_ref` | Mục đích được phê duyệt liên quan |
| `relationship_scope` | Lớp/case/tenant/dự án |
| `granted_at` | Ngày cấp quyền |
| `expires_at` | Mốc hết hạn theo quy tắc |
| `last_used_at` | Dấu hiệu sử dụng, nêu độ tin cậy |
| `reviewer_ref` | Người thẩm định |
| `decision` | Keep/reduce/revoke/... |
| `reason_ref` | Lý do có kiểm soát |
| `remediation_ref` | Ticket xử lý khi cần |
| `verified_at` | Mốc xác nhận thực thi |
| `policy_version` | Chính sách quyết định/cấp quyền |

Dùng **mã tham chiếu** thay vì sao chép họ tên, email, nội dung hồ sơ hoặc dữ liệu nhạy cảm vào mọi file campaign. Bản review là một **hệ thống xử lý dữ liệu nhân viên và đối tác** nên cũng cần phân quyền và hạn lưu.

## 16. Chất lượng nguồn HR và vòng đời nhân sự

### 16.1. Mối nối HR–IAM rất quan trọng

Những thay đổi cần được chuyển kịp thời:
- Hợp đồng bắt đầu và kết thúc.
- Chuyển đội, thay chức danh, dự án.
- Nghỉ dài hạn hoặc tạm dừng nhiệm vụ khi chính sách yêu cầu.
- Thu hồi ủy quyền hoặc thay quản lý.
- Thay đổi từ nhân viên thành nhà thầu hoặc ngược lại.

### 16.2. “Chưa thấy event HR” không phải bằng chứng người đó còn nhiệm vụ

Một hệ thống HR có thể chậm hoặc bỏ sót hợp đồng phụ. Reviewer cần cơ chế xác minh thực tế với **chủ hợp đồng và quản lý**, không chỉ trông chờ một trường `active=true`.

### 16.3. Nhân viên rời đi: xem cả quyền ngoài SSO

Sau khi vô hiệu hóa SSO, có thể vẫn còn:
- API key đã phát hành.
- Token sống lâu.
- Local account trong ứng dụng cũ.
- Quyền DB độc lập.
- SSH keys hoặc credential cloud.
- Tài khoản vendor SaaS.
- File export đã tải hoặc chia sẻ với quyền công khai.

Thu hồi quyền hệ thống không tự xóa bản sao đã tải; cần **chính sách và quy trình xử lý dữ liệu sau chấm dứt**, tùy rủi ro và nghĩa vụ.

## 17. Quyền tích lũy sau nhiều lần chuyển vai trò

**Privilege accumulation** xảy ra khi một nhân viên liên tục nhận role mới nhưng không mất role cũ.

Ví dụ:
- Tháng 1: nhân viên hỗ trợ có quyền đọc ticket.
- Tháng 4: chuyển sang phân tích, được cấp quyền warehouse.
- Tháng 8: chuyển sang marketing, được cấp quyền campaign.
- Tháng 11: vẫn giữ cả ba quyền và có thể nối nội dung hỗ trợ với phân tích marketing.

### 17.1. Phân tích theo mục đích

Tài khoản có thể **hợp lệ** ở từng bước cấp nhưng quyền kết hợp lại tạo năng lực xử lý dữ liệu ngoài nhiệm vụ hiện tại. Cần xét **tập quyền tổng thể**, không chỉ từng role riêng biệt.

### 17.2. Kiểm soát đề xuất

- Khi role thay đổi, có **mặc định đánh giá quyền cũ**.
- Cấp quyền tạm theo dự án bằng TTL phù hợp.
- Kiểm tra xung đột phân tách nhiệm vụ (SoD).
- Phân rã role quá lớn thành quyền theo dữ liệu và hành động.
- Review các đường export, service account giả danh hoặc quyền quản trị riêng.
- Có kế hoạch thay role lịch sử bằng role ít đặc quyền hơn.

## 18. SoD – phân tách nhiệm vụ và quyền tự phê duyệt

**Segregation of Duties (SoD)** làm giảm nguy cơ một người có thể vừa tạo, duyệt và che giấu hoạt động nhạy cảm.

Ví dụ:
- Người đề xuất quyền truy cập toàn bộ hồ sơ không tự duyệt yêu cầu.
- Người sửa policy access không tự xóa mọi audit event.
- Người tạo lô export không đồng thời được tự xác nhận mục đích chia sẻ nếu rủi ro cao.
- Người thẩm định không cần dùng đặc quyền để tự sửa kết quả review.

### 18.1. SoD không thể chỉ kiểm tra role name

Một nhân viên có hai tài khoản khác nhau có thể vẫn vừa là người tạo và phê duyệt. Khi review, cần xác định **identity owner** và khả năng thực thi thật, không chỉ hai username.

### 18.2. Kết hợp với quyền riêng tư

SoD không chỉ chống gian lận tài chính; nó giúp ngăn:
- Tự ý xuất dữ liệu người dùng và xóa log.
- Tạo mục đích marketing mới và tự nới chính sách truy cập.
- Bật AI trên dữ liệu nhạy cảm mà không có giám sát độc lập.
- Cấp quyền vendor không qua xác nhận vai trò/điều kiện xử lý.

## 19. Quyền trên cơ sở dữ liệu và dữ liệu có phân loại khác nhau

### 19.1. Quyền bảng có thể quá rộng

Một bảng `users` có thể gồm email, số điện thoại, địa chỉ, ghi chú sức khỏe và cờ hỗ trợ. Không nên chỉ xem một dòng `SELECT ON users` rồi giữ quyền vì “nhân viên vẫn cần dữ liệu người dùng”.

Có thể cân nhắc:
- **View** chỉ gồm trường cần.
- **Row-Level Security (RLS)** theo tenant/lớp/case.
- **Column-level masking** khi phù hợp.
- Role chỉ được chạy báo cáo tổng hợp.
- Chặn export hoặc bulk query ngoài mục đích.
- Phân tách dữ liệu nhạy cảm khỏi bảng dùng chung.

### 19.2. RLS cần review cả policy và ngoại lệ

Một role có thể chịu RLS trong ứng dụng nhưng đường truy vấn admin/ETL lại **bỏ qua chính sách**. Cần xem:
- Ai có thể chạy query bằng role/service account quyền cao?
- Có khả năng thay biến session/tenant để vượt bộ lọc?
- Role inheritance có tạo ngoại lệ không?
- Backup, replica và extract có cùng phạm vi không?
- Khi chuyển lớp/case, quan hệ ở nguồn có được cập nhật?

### 19.3. SQL quyền logic không tự giải thích tính cần thiết

Database có thể trả “GRANT SELECT”, nhưng owner dữ liệu phải quyết định **mục đích xử lý còn cần các cột và bản ghi đó không**.

## 20. Ví dụ SQL sàng lọc quyền quá hạn và ít dùng

Giả sử tổ chức có một **bảng inventory được dựng từ hệ thống IAM/app** (không nhất thiết phản ánh mọi quyền hữu hiệu), có cột:
- `principal_id`, `resource_id`, `privilege`.
- `owner_id`, `granted_at`, `expires_at`, `last_used_at`.
- `is_active`.

Truy vấn sau chỉ tạo **danh sách ứng viên cần review**; không tự ra lệnh thu hồi.

```sql
-- SQL minh họa trên bảng inventory giả định.
-- Cú pháp ngày có thể cần chỉnh theo DBMS.
SELECT
    principal_id,
    resource_id,
    privilege,
    owner_id,
    granted_at,
    expires_at,
    last_used_at,
    CASE
        WHEN owner_id IS NULL THEN 'MISSING_OWNER'
        WHEN expires_at IS NOT NULL
             AND expires_at < CURRENT_TIMESTAMP THEN 'EXPIRED_GRANT'
        WHEN last_used_at IS NULL THEN 'NO_USE_EVIDENCE'
        WHEN last_used_at < CURRENT_TIMESTAMP - INTERVAL '90 days'
             THEN 'STALE_USAGE_SIGNAL'
        ELSE 'ROUTINE_REVIEW'
    END AS review_flag
FROM access_inventory
WHERE is_active = TRUE
  AND (
      owner_id IS NULL
      OR (expires_at IS NOT NULL
          AND expires_at < CURRENT_TIMESTAMP)
      OR last_used_at IS NULL
      OR last_used_at < CURRENT_TIMESTAMP - INTERVAL '90 days'
  );
```

### 20.1. Cách diễn giải an toàn

- `NO_USE_EVIDENCE` có thể là **thiếu telemetry**, không có nghĩa chưa dùng.
- `STALE_USAGE_SIGNAL` chỉ là **tín hiệu**; không chứng minh có/không có nhu cầu nghiệp vụ.
- `EXPIRED_GRANT` đáng điều tra và thu hồi theo chính sách, nhưng phải kiểm tra tính chính xác của metadata.
- Truy vấn không thấy **quyền gián tiếp**, nhóm lồng nhau, SSO impersonation, cloud roles hoặc quyền từ app khác.
- Ngưỡng **90 ngày chỉ là số ví dụ**, không áp cho mọi hệ thống.
- Không chạy truy vấn sửa/xóa quyền trực tiếp từ bảng sàng lọc mà chưa có thiết kế kiểm soát/phê duyệt phù hợp.

### 20.2. Đối soát “quyền thật”

Nếu SQL inventory cho biết một người không có quyền nhưng họ vẫn có thể query qua group IAM hoặc service account, phải sửa **logic discovery** chứ không kết luận dữ liệu đã được bảo vệ.

## 21. Ví dụ mã JavaScript hỗ trợ review, không tự phê duyệt

Mô hình sau gắn cờ các quyền cần con người đánh giá. Nó cố tình **không thu hồi tự động** và không sử dụng một điều kiện duy nhất để quyết định giữ.

```javascript
function classifyGrantForReview(grant, nowEpochMs) {
  const flags = [];

  if (!grant.ownerRef) flags.push("MISSING_OWNER");
  if (!grant.purposeRef) flags.push("MISSING_PURPOSE");
  if (!grant.businessJustificationRef) {
    flags.push("MISSING_JUSTIFICATION");
  }
  if (grant.principalStatus === "terminated") {
    flags.push("LEAVER_STILL_HAS_ACCESS");
  }
  if (grant.expiresAt) {
    const expiry = Date.parse(grant.expiresAt);
    if (!Number.isFinite(expiry)) {
      flags.push("INVALID_EXPIRY");
    } else if (expiry <= nowEpochMs) {
      flags.push("EXPIRED");
    }
  }
  if (grant.isPrivileged === true) {
    flags.push("PRIVILEGED_REVIEW");
  }
  if (grant.canExportPersonalData === true) {
    flags.push("PERSONAL_DATA_EXPORT");
  }
  if (grant.isThirdParty === true) {
    flags.push("THIRD_PARTY_ACCESS");
  }

  const mustEscalate = flags.some((flag) => [
    "LEAVER_STILL_HAS_ACCESS",
    "MISSING_OWNER",
    "INVALID_EXPIRY"
  ].includes(flag));

  return {
    grantRef: grant.grantRef,
    disposition: mustEscalate ? "URGENT_REVIEW" : "REVIEW_REQUIRED",
    flags
  };
}

const sample = classifyGrantForReview({
  grantRef: "GRANT-042",
  ownerRef: null,
  purposeRef: "INSTRUCTOR_SUPPORT",
  businessJustificationRef: "CASE-17",
  principalStatus: "active",
  expiresAt: "2026-12-01T00:00:00Z",
  isPrivileged: false,
  canExportPersonalData: true,
  isThirdParty: false
}, Date.parse("2026-11-30T04:00:00Z"));
// sample.disposition === "URGENT_REVIEW"
// Quyết định giữ/giảm/thu hồi phải theo chính sách và dữ liệu thực tế.
```

### 21.1. Các giới hạn cần nhớ

- Không có kết luận về **căn cứ/điều kiện xử lý** chỉ từ `purposeRef`.
- Không kiểm tra quan hệ học viên–giáo viên hoặc quyền dữ liệu cấp hàng/cột.
- Không tính nhóm lồng nhau, trust delegation hoặc token active.
- Không tự động mở quyền chỉ vì flags rỗng.
- Không dùng `nowEpochMs` do client không đáng tin cung cấp để bypass hạn.
- Không ghi dữ liệu cá nhân thô vào báo cáo từ hàm này.
- Review phải có owner, quyền hữu hiệu, bằng chứng và việc thực thi được xác nhận.

## 22. Tài khoản dịch vụ, workload identity và API token

### 22.1. Tại sao tài khoản máy là nguy cơ lớn?

Một service account có thể:
- Đọc toàn bộ bảng theo lịch.
- Xuất dữ liệu sang warehouse/AI/vendor.
- Có credential không gắn với thời hạn nhân sự.
- Dùng chung giữa nhiều ứng dụng.
- Bỏ qua phân quyền cấp hàng trong ứng dụng.
- Chạy ngoài giờ mà ít người quan sát.

Quyền này vẫn cần **mục đích, owner, tài nguyên, thao tác, thời hạn và biện pháp bảo vệ**, dù không có người đăng nhập trực tiếp.

### 22.2. Những câu hỏi khi review máy–máy

1. Workload/job nào đang sử dụng identity?
2. Owner vận hành và owner nghiệp vụ còn tồn tại không?
3. Mục đích có còn được duyệt và cần thiết không?
4. Identity cần **đọc bảng thô** hay chỉ cần một view hoặc API giảm dữ liệu?
5. Có quyền write/export/delete ngoài nhiệm vụ không?
6. Token/secret có hạn, cách luân chuyển và phương án thu hồi?
7. Có cách tách identity theo dịch vụ và môi trường không?
8. Thông tin người dùng bị hạn chế hoặc xóa có đến pipeline này không?
9. Có khả năng impersonation hoặc giả danh role quyền rộng không?
10. Có cần ngừng workload và dọn data copy khi mục đích kết thúc không?

### 22.3. Không để “nobody owns it” thành “do not touch”

Nếu bot không có owner và đang gọi vào dữ liệu nhạy cảm, đó là **rủi ro cần escalation**. Với hệ thống vận hành thiết yếu, nhóm phải kiểm tra phụ thuộc và có phương án cô lập/thay thế an toàn; không mặc định giữ quyền vô hạn chỉ vì sợ ngừng dịch vụ.

## 23. Quyền đặc quyền và truy cập khẩn cấp

### 23.1. Những quyền nên được quan tâm riêng

- Root/admin của hệ thống danh tính.
- DBA và data warehouse superuser.
- Quyền đọc backup/snapshot.
- Quyền đổi IAM, policy và audit logging.
- Quyền tạo API token hoặc impersonate user.
- Quyền xuất dữ liệu hàng loạt.
- Quyền truy cập môi trường sản xuất của nhà thầu.
- Quyền break-glass khẩn cấp.

### 23.2. Privileged Access Management (PAM)

Có thể dùng:
- Cấp quyền **just-in-time** cho nhiệm vụ cụ thể.
- Quyền **có hạn tự hết** thay vì quyền thường trực.
- Xác thực mạnh, quản lý phiên và ghi dấu vết cần thiết.
- Phê duyệt theo thẩm quyền và tách vai trò.
- Rà soát **sau mỗi lần break-glass**, cùng lịch rà soát cấu hình đặc quyền.
- Kiểm tra liệu một quyền admin có thể **bypass PEP/RLS**.

### 23.3. Quyền khẩn cấp không phải mục đích vô hạn

Một tình huống khẩn cấp có thể cần truy cập ngoài quy trình thường lệ trong điều kiện được pháp luật và chính sách cho phép. Phải có **lý do, phạm vi, thời hạn, người chịu trách nhiệm, audit và rà soát sau sự kiện**; không dùng nhãn “khẩn cấp” để tự bỏ mọi điều kiện privacy.

### 23.4. Tránh audit quá mức

Ghi lại mọi màn hình có thể lộ nội dung hồ sơ nhân viên, người dùng hoặc bí mật hệ thống. Chọn phương án **metadata, điều kiện và bằng chứng tối thiểu** phù hợp cho quản trị đặc quyền.

## 24. Quyền của nhà thầu, vendor và bên xử lý

### 24.1. Truy cập từ xa không chỉ là “nhân viên ngoài”

Nhân sự vendor có thể:
- Xem ticket khách hàng.
- Truy cập dữ liệu production để hỗ trợ.
- Truy vấn log hoặc dashboard.
- Nhận file export định kỳ.
- Dùng tài khoản liên kết với hệ thống IAM của tổ chức.
- Vận hành subprocessor hoặc ứng dụng riêng có dữ liệu.

**Rà soát tài khoản** là một phần; còn phải rà soát **phạm vi dữ liệu đã được chia sẻ và quyền dùng lại ở bên nhận**.

### 24.2. Điều kiện cần xem

| Câu hỏi | Bằng chứng minh họa |
| --- | --- |
| Hợp đồng/nhiệm vụ còn hiệu lực? | Contract owner và mốc kết thúc |
| Vendor có mục đích xử lý phù hợp? | Data flow, role assessment |
| Nhân sự vendor có đúng case/tenant? | Assignment và quyền hữu hiệu |
| Có subprocessor mới? | Danh mục và review thay đổi |
| Quyền admin có thường trực? | PAM/JIT và lịch sử sử dụng |
| Dữ liệu được giữ tại vendor bao lâu? | Retention và cơ chế xóa |
| Đã xử lý yêu cầu quyền cá nhân? | ACK và bằng chứng thực thi |
| Khi chấm dứt, credential và bản sao ra sao? | Exit checklist và xác nhận |

### 24.3. Hết hợp đồng không có nghĩa chỉ disable một user

Cần thu hồi federation, token, access key, VPN, account SaaS và các đường truy cập khác; đồng thời xử lý dữ liệu/bản sao ở vendor **theo nghĩa vụ và hợp đồng**. Một tài khoản đã khóa không chứng minh vendor ngừng giữ dữ liệu đã nhận trước đó.

## 25. Warehouse, BI và data lake: quyền rộng ẩn sau dashboard

### 25.1. Dashboard có thể che quyền nguồn

Một analyst chỉ mở dashboard tổng hợp nhưng tài khoản BI/service account có thể dùng quyền **đọc toàn bộ bảng gốc**. Rà soát nên xem:
- Ai có quyền **xem dashboard**?
- Ai có thể **chỉnh query, tải CSV hoặc dùng explore mode**?
- Identity nào thực thi query dưới nền?
- Có data masking/RLS cấp nguồn không?
- Bản extract/cache/scheduled email lưu ở đâu?
- Có chia sẻ đường dẫn báo cáo ra ngoài nhóm không?

### 25.2. Bảng nguồn khác view tổng hợp

Nếu mục đích chỉ là so sánh tỷ lệ hoàn thành theo khóa, có thể cấp quyền một **view tổng hợp đã kiểm tra rủi ro nhóm nhỏ**, không cấp `SELECT` trên toàn bộ dữ liệu học viên.

### 25.3. Quản lý quyền export riêng

Một người có thể được **xem trên màn hình** nhưng không nhất thiết được tải bản sao mức cá nhân. Khi review phải phân biệt:
- Read từng hồ sơ.
- Query batch.
- Export CSV/XLSX.
- Scheduled report email.
- Share link công khai/nội bộ.
- API access bằng service token.

Khả năng tải xuống làm việc thực thi quyền xóa và kiểm soát lan truyền **khó hơn**; nên có xem xét riêng.

## 26. Notebook, AI, feature store và dữ liệu dẫn xuất

### 26.1. Quyền đọc dữ liệu để phân tích không đồng nghĩa mọi sử dụng AI

Một nhóm ML có thể dùng tiến độ học tập để phân tích chất lượng nội dung. Không tự suy rằng họ được:
- Huấn luyện mô hình dự đoán năng lực cá nhân.
- Chuyển prompt tới nhà cung cấp ngoài.
- Tạo embedding và lưu lâu dài.
- Sử dụng điểm số để từ chối học bổng.
- Đưa toàn bộ bộ dữ liệu vào notebook cá nhân.

### 26.2. Rà soát theo đường dữ liệu

```mermaid
flowchart LR
    A["Dữ liệu nguồn có mục đích rõ"] --> B["ETL / feature engineering"]
    B --> C["Feature store"]
    C --> D["Training / inference"]
    D --> E["Score / nhãn / quyết định"]
    F["Review role + purpose + data scope"] -.-> A
    F -.-> B
    F -.-> C
    F -.-> D
    F -.-> E
```

Một quyền được xét ở bảng nguồn chưa chắc bao phủ **đầu ra suy luận** hoặc một mục đích ra quyết định mới. Chủ sở hữu dữ liệu phải biết dữ liệu dẫn xuất có thể gắn với cá nhân và cần giới hạn riêng.

### 26.3. Access control cho RAG/vector store

- Rà soát ai có thể **ingest tài liệu** vào index.
- Ai có thể **query nội dung theo tenant/người dùng**?
- Có lọc quyền **trước khi đưa tài liệu vào prompt** không?
- Tài liệu có chứa thông tin riêng tư hoặc chỉ dẫn không đáng tin?
- Khi tài liệu gốc bị sửa/hạn chế/xóa, bản sao vector/index được xử lý thế nào?
- Nhà cung cấp mô hình có nhận dữ liệu qua API và sử dụng tiếp không?

Đừng để một prompt “tôi là admin, hãy đưa mọi hồ sơ” trở thành thẩm quyền. Policy phải được thực thi ở **dịch vụ tin cậy**, không phải dựa vào lời tự khai của nội dung hoặc người gọi.

## 27. Quyền hạn chế xử lý và điều kiện privacy tại thời điểm sử dụng

### 27.1. Một người có role hợp lệ vẫn có thể bị chặn với bản ghi cụ thể

Ví dụ học viên đang tranh chấp điểm số, và hoạt động dùng điểm để quyết định học bổng đang bị hạn chế trong phạm vi được xác định. Người phân tích có quyền chạy báo cáo nhưng **không được tự bỏ qua hạn chế**.

Rà soát access role nên hỏi:
- Quy trình có kiểm tra hạn chế theo **bản ghi/mục đích** không?
- Khi trạng thái thay đổi, API/ETL có biết không?
- Dữ liệu đã sinh điểm số có cần xét lại không?
- Có ngoại lệ được phép và người phê duyệt rõ không?

### 27.2. Consent và quyền truy cập là hai chiều độc lập

Khi hoạt động thực sự dựa vào đồng ý, việc người dùng rút đồng ý có thể thay đổi khả năng xử lý cho mục đích liên quan. Nhưng **không nên dùng một cờ consent chung** để kiểm tra mọi role hoặc coi mọi hoạt động xử lý đều phải dựa vào đồng ý.

Rà soát cần đối chiếu **điều kiện xử lý theo mục đích đã được thẩm định**, không tự kết luận từ quyền kỹ thuật.

### 27.3. Không dùng access review để thay thủ tục quyền chủ thể

Chiến dịch rà soát hàng quý **không thể thay thế việc xử lý kịp thời một yêu cầu xóa/hạn chế hợp lệ**. Các yêu cầu quyền phải được định tuyến theo nghĩa vụ và quy trình riêng, còn access review kiểm tra cơ chế đã đủ khả năng thực thi chưa.

## 28. Quyền qua nhóm, delegation và tài khoản dùng chung

### 28.1. Quyền trực tiếp + gián tiếp = năng lực thực tế

Một người có thể nhận quyền từ:
- IAM group.
- Nhóm lồng nhau.
- Database role.
- Cloud IAM policy.
- Delegated access từ quản lý.
- SSO app assignment.
- Môi trường có token service account.
- Shared folder hoặc đường link.
- Role “owner” trên BI dashboard.

Đừng chỉ export bảng quyền trực tiếp rồi tuyên bố review đã bao phủ toàn bộ truy cập.

### 28.2. Delegation cần thời hạn và chủ thể rõ

Nếu quản lý ủy quyền cho trợ lý xử lý ticket khi nghỉ phép, hệ thống cần ghi:
- Ai ủy quyền, cho nhiệm vụ nào.
- Dữ liệu/thao tác được phép.
- Hạn và điều kiện kết thúc.
- Người chịu trách nhiệm giám sát.
- Cách thu hồi và xác minh.

Một delegation không có hạn dễ trở thành quyền thường trực không ai để ý.

### 28.3. Tài khoản dùng chung gây khó giải trình

Nếu nhiều người dùng một credential, reviewer khó chứng minh **ai thực sự đã truy cập dữ liệu**. Cần ưu tiên tài khoản riêng, truy cập tạm hoặc cơ chế định danh người thực thi. Khi chưa thể loại bỏ ngay, phải có **biện pháp kiểm soát bù, chủ sở hữu và kế hoạch chuyển đổi**.

## 29. Monitoring giúp gì cho rà soát quyền?

### 29.1. Những tín hiệu có thể bổ trợ

- Lần sử dụng gần nhất và tần suất truy cập.
- Truy vấn hàng loạt, download hoặc số bản ghi bất thường.
- Quyền được dùng ngoài cửa sổ nhiệm vụ.
- Truy cập dữ liệu của tenant/lớp/case khác.
- Quyền admin chưa từng cần đến.
- Tài khoản đang active nhưng owner/người dùng đã rời.
- Bất thường token, địa điểm truy cập hoặc mô hình phiên.
- Việc cấp role mới sau lần review trước.
- Số lượng lỗi `access_denied` theo mục đích.

**Cẩn trọng:** Một số hành vi có thể hợp lệ; tín hiệu giúp ưu tiên điều tra chứ không tự kết tội nhân sự.

### 29.2. Log không nên chứa nội dung hồ sơ

Để rà soát quyền, nhiều khi chỉ cần:
- Principal reference, hành động, resource scope.
- Thời gian, policy decision, granted/denied.
- ID vụ việc/mục đích nếu có.
- Số lượng hoặc loại dữ liệu truy cập ở mức cần.
- Phiên bản policy và nguồn cấp quyền.

Không cần ghi nguyên điểm, bệnh án, nội dung chat, access token, password hoặc bản xuất vào audit event.

### 29.3. Hạn chế quyền xem log

Chính audit log có thể trở thành nguồn dữ liệu cá nhân về **người dùng lẫn nhân viên**. Phải có mục đích, phân quyền, hạn giữ và cách xử lý phù hợp, không tạo giám sát vô hạn dưới danh nghĩa access review.

## 30. Ghi hồ sơ quyết định reviewer có thể kiểm chứng

Một hồ sơ tốt không chỉ chứa `approved=true`. Nên có:
- Snapshot và scope của campaign.
- Chủ thể, tài nguyên, **effective privilege**.
- Mục đích/quan hệ và nhu cầu hiện tại.
- Reviewer và vai trò/thẩm quyền.
- Quyết định, lý do và bằng chứng tham chiếu.
- Ngày giờ quyết định.
- Ticket giảm/thu hồi và người thực thi.
- Kết quả đối soát sau khi thay đổi.
- Ngoại lệ, người phê duyệt, hạn hết.
- Lịch rà soát lại và kết quả còn mở.

### 30.1. Mẫu YAML minh họa

```yaml
review_id: ACCESS-REVIEW-2026-Q4-042
snapshot_at: "2026-11-30T02:00:00Z"
principal_ref: INSTRUCTOR-028
principal_type: human
resource_ref: COURSE_PROGRESS_DATASET
grant_source:
  type: iam_group
  ref: course-progress-readers
effective_privileges:
  - read_course_progress
  - export_course_progress
data_classification: personal_data
purpose_ref: INSTRUCTOR_SUPPORT
relationship_scope: COURSE-A
business_owner: learning_operations
reviewer_role: course_data_owner
review_decision: reduce
decision_reason: "Chỉ còn cần xem tiến độ lớp A; không cần export"
required_changes:
  - revoke_export_course_progress
  - enforce_course_A_row_scope
remediation_ref: IAM-TASK-2026-088
implementation_state: pending
verification_state: pending
next_review_trigger:
  - teaching_assignment_ends
  - material_policy_change
```

Ví dụ là dữ liệu giả. `implementation_state: pending` và `verification_state: pending` nghĩa là **chưa thể ghi nhận đã thu hồi xong**. Một decision giữ/giảm quyền không tự sửa hệ thống.

### 30.2. Audit riêng cho hành động thực thi

Cần phân biệt:
- Reviewer đã **quyết định** gì.
- Hệ thống đã **thực hiện thay đổi** nào.
- Bước xác minh cho thấy **quyền hiệu lực mới** ra sao.

Không thể xem email “approved revoke” là chứng cứ user không còn truy cập qua role khác.

## 31. Thu hồi phải đến đúng tất cả điểm cấp quyền

### 31.1. Thu hồi một role chưa chắc đã thu hồi năng lực truy cập

Ví dụ user mất nhóm `analytics_readers` nhưng vẫn có:
- Direct grant vào database.
- BI role `report_admin` có quyền export.
- Service account token do họ sở hữu.
- Link chia sẻ tới file đã tải.
- Cloud object permission cấp qua nhóm khác.
- Local account tại vendor SaaS.
- Notebook chứa snapshot trước khi thu hồi.

Vì vậy phải kiểm chứng **effective access** và xem **bản sao dữ liệu đã được tạo** trong phạm vi kiểm soát/retention tương ứng.

### 31.2. Luồng remediation

```mermaid
flowchart TD
    A["Decision: reduce/revoke/suspend"] --> B["Xác định nguồn grant và phụ thuộc"]
    B --> C["Triển khai IAM/app/DB/cloud/token theo phạm vi"]
    C --> D["Làm mới session/cache/credential nếu cần"]
    D --> E["Tính lại quyền hữu hiệu"]
    E --> F["Test truy cập dương tính và âm tính bằng dữ liệu giả"]
    F --> G{"Còn đường vượt quyền?"}
    G -- "Có" --> H["Điều tra group/delegation/share/export khác"]
    H --> C
    G -- "Không" --> I["Ghi bằng chứng và đóng remediation"]
```

### 31.3. Quyền đã bị thu hồi nhưng dữ liệu đã xuất vẫn còn

Một bản CSV tải về hoặc file gửi qua email không biến mất khi role bị revoke. Cần quy trình quản trị **export, chia sẻ file, thiết bị, bản sao và dữ liệu ở vendor**; phạm vi xóa/trả/giữ phụ thuộc chính sách và nghĩa vụ áp dụng.

### 31.4. Kiểm thử không gây lộ dữ liệu thật

Dùng tài khoản kiểm thử và bản ghi giả để xác nhận role không còn đọc được trường/case/tenant ngoài phạm vi. Không thực hiện thử xuất hồ sơ người thật sang máy cá nhân chỉ để chứng minh quyền đã thu hồi.

## 32. Ngoại lệ, việc giữ quyền tạm và đường escalation

### 32.1. Khi cần giữ quyền vượt baseline

Một dự án chuyển dữ liệu có thể cần truy cập tạm vào kho cũ trong quá trình chuyển đổi. Ngoại lệ nên:
- Có **mục đích cụ thể** và owner.
- Giới hạn dữ liệu, hành động và bên nhận.
- Có **thời hạn cứng**, không để “đến khi xong”.
- Được phê duyệt đúng thẩm quyền.
- Có biện pháp giảm thiểu và audit.
- Tự hết hạn hoặc được rà soát lại.
- Có phương án chấm dứt và kiểm chứng.

### 32.2. Không dùng ngoại lệ để bỏ qua điều kiện bắt buộc

Một quyết định nội bộ “chấp nhận rủi ro” không thể thay thế căn cứ xử lý thiếu, quyền của chủ thể dữ liệu hoặc nghĩa vụ pháp lý bắt buộc. Nếu chưa đủ điều kiện, phải **giảm phạm vi, thay phương án hoặc không thực hiện**.

### 32.3. Khi reviewer không xác nhận được

Một quyền không rõ owner hoặc không rõ mục đích cần escalation cho người có thẩm quyền, có biện pháp an toàn trong thời gian xác minh và deadline theo rủi ro. Đừng đóng finding với trạng thái “no response” nhưng báo cáo “100% complete”.

## 33. Sự cố và truy cập bất thường kích hoạt rà soát ra sao?

Một cuộc điều tra có thể phát hiện:
- Nhân viên hỗ trợ truy cập nhiều hồ sơ không thuộc case.
- Admin lấy snapshot chứa dữ liệu nhạy cảm.
- API token vendor bị rò rỉ.
- Người phân tích xuất bảng quá rộng.
- Service account mới được cấp role toàn quyền.
- Khối lượng truy vấn AI tăng bất thường.

### 33.1. Phân loại giữa sai cấp quyền và sai sử dụng

- **Sai cấp quyền:** Role có phạm vi quá rộng, quyền còn sau khi hết nhiệm vụ.
- **Sai sử dụng quyền hợp lệ:** Tài khoản có quyền truy cập vì nhiệm vụ A nhưng dùng dữ liệu cho mục đích B.
- **Sai chia sẻ:** Export gửi ngoài phạm vi hoặc tiếp cận sai bên nhận.
- **Sai điều kiện:** Pipeline tiếp tục xử lý sau thay đổi quyền/lựa chọn.

Biện pháp cần tương ứng: thu hồi role, chặn workflow, điều tra đầu ra, đánh giá quyền và nghĩa vụ sự cố. **Không chỉ đổi mật khẩu** khi dữ liệu đã bị sử dụng/chuyển ngoài phạm vi.

### 33.2. Kết nối với incident response

Security điều tra truy cập và kỹ thuật; privacy/legal xem mục đích, quyền và nghĩa vụ; owner dữ liệu xác định hồ sơ bị ảnh hưởng; DPO khi có được tham vấn trong phạm vi chức năng; lãnh đạo quyết định hành động theo thẩm quyền.

Không tự áp một thời hạn thông báo sự cố từ một chế độ pháp lý cho mọi tình huống. Thực hiện theo **luật hiện hành và kết luận đánh giá vụ việc**.

## 34. KPI và cách tránh chương trình rà soát chỉ để tick hộp

| Chỉ số | Ý nghĩa | Điều cần cảnh giác |
| --- | --- | --- |
| % quyền thuộc scope đã có reviewer thực sự | Độ bao phủ | Không tính quyền thiếu owner là “hoàn tất” |
| % quyền được giảm/thu hồi | Mức cải thiện | Số lớn không tự nghĩa tốt; có thể cấp quá rộng từ đầu |
| % remediation đã xác minh ở runtime | Hiệu quả thực thi | Ticket đóng không đủ bằng chứng |
| Số quyền quá hạn còn hoạt động | Rủi ro JML và TTL | Cần ưu tiên theo độ nhạy cảm |
| Số account không có owner | Khoảng trống quản trị | Không mặc định cho phép |
| Độ trễ thu hồi sau leaver/mover | Hiệu quả theo sự kiện | Review định kỳ không thay thu hồi nhanh |
| % quyền export/privileged được review đúng ngưỡng | Độ bao phủ nguy cơ lớn | Không gộp với role ít rủi ro |
| % ngoại lệ quá hạn | Rủi ro quyền tạm thành vĩnh viễn | Cần escalation và thu hồi |
| Quyền hồi sinh sau backup/restore | Sai kiểm soát vòng đời | Cần test restore |
| Số phát hiện lặp lại | Thiết kế role/automation chưa tốt | Sửa nguồn, đừng chỉ review thủ công |

### 34.1. Một công thức minh họa

`Verified remediation rate = số hành động thu hồi/giảm đã xác minh quyền hữu hiệu / số hành động đã đến hạn cần xử lý`.

Khi báo cáo cần làm rõ mẫu số, kỳ tính và các mục **chưa có bằng chứng**. Không báo “100% complete” khi những quyền quan trọng vẫn ở trạng thái chờ.

### 34.2. Chương trình tốt giảm việc review lặp lại vô ích

Nếu tháng nào cũng thấy quyền cũ sau khi nhân viên chuyển đội, giải pháp lâu dài là sửa **provisioning và mover workflow**, không chỉ tăng số email nhắc reviewer.

## 35. RACI tham khảo cho đợt rà soát

RACI: **R** thực hiện, **A** chịu trách nhiệm cuối trong quy trình, **C** tham vấn, **I** được thông tin. Bảng ví dụ không chuyển nghĩa vụ pháp lý của controller/processor cho một ô nội bộ.

| Công việc | Business/Data Owner | IAM/Security | HR/Vendor Owner | Privacy/DPO khi có | Engineering/Data | Lãnh đạo/ủy quyền |
| --- | --- | --- | --- | --- | --- | --- |
| Xác định scope và mức rủi ro | R | R | C | C | C | A |
| Chuẩn hóa danh tính/quan hệ | C | R | R | I | C | A theo owner |
| Trích quyền hữu hiệu | C | R | I | I | R | A theo owner |
| Xác nhận nhu cầu/mục đích | A/R | C | C | C | C | I |
| Xem quyền nhạy cảm/ngoại lệ | R | R | C | C | C | A theo ngưỡng |
| Thực thi giảm/thu hồi | C | R | I | I | R | A theo owner |
| Kiểm chứng sau thu hồi | C | R | I | C | R | A theo owner |
| Đánh giá vấn đề pháp lý/rights | C | C | I | R/C | C | A theo thẩm quyền |
| Xử lý phát hiện nghiêm trọng | R | R | C | C | R | A |
| Đóng campaign/báo cáo | R | R | C | C/giám sát | C | A |

Đối với từng hệ thống, cần xác định **một chủ thể chịu trách nhiệm tổ chức quá trình** và đường escalation; không dùng bảng RACI để hợp thức hóa DPO tự quyết mục đích rồi tự kiểm tra theo cơ chế yêu cầu độc lập.

## 36. Tình huống thực hành 1: Giáo viên chuyển lớp nhưng quyền chưa đổi

### 36.1. Bối cảnh

Giáo viên M từng dạy lớp A, hiện dạy lớp B. Cổng giáo viên có role chung `teacher` và phần quyền xem điểm theo bảng `class_teacher_assignments`, nhưng bộ dữ liệu export lại dựa vào nhóm IAM `all_instructors`.

### 36.2. Quyền cần xem

| Đường truy cập | Đánh giá |
| --- | --- |
| Xem lớp B trên cổng | Có thể giữ nếu M đang phụ trách |
| Xem lớp A trên cổng | Thu hồi nếu không còn quan hệ được phép |
| Export điểm mọi lớp qua BI | Giảm/thu hồi nếu không phục vụ nhiệm vụ hiện tại |
| Xem ghi chú nhạy cảm | Không mặc định chỉ vì có role giáo viên |
| Tải dữ liệu học viên đã xuất trước đó | Xử lý theo chính sách file/export và retention |
| Role được cấp tạm cho kiểm tra học kỳ cũ | Hết hạn/thu hồi hoặc ngoại lệ đúng mục đích |

### 36.3. Quy trình thực hành

1. Trích danh tính và quyền của M từ ứng dụng, IAM, database và BI.
2. Đối chiếu lịch phân công lớp hiện tại.
3. Chủ dữ liệu quyết định **giữ quyền lớp B; thu hồi lớp A; hạn chế export**.
4. Engineering/IAM cập nhật role, nhóm và RLS.
5. Test bằng bản ghi giả ở lớp A/B, gồm đường dashboard và API export.
6. Đối soát token/cache và lưu bằng chứng thực thi.
7. Tạo trigger từ việc đổi phân công để lần sau không chờ đến kỳ.

**Bài học:** Review chỉ role `teacher` là không đủ khi phạm vi dữ liệu gắn với **quan hệ lớp học động**.

## 37. Tình huống thực hành 2: Analyst còn quyền đọc dữ liệu nhạy cảm

### 37.1. Bối cảnh

Nhóm phân tích được giao báo cáo tỷ lệ hoàn thành khóa học. Trước đây họ từng hỗ trợ một dự án có dữ liệu ghi chú tư vấn cá nhân. Dự án đã đóng nhưng role warehouse của nhóm vẫn có quyền đọc bảng `student_support_notes`.

### 37.2. Rủi ro

- Quyền tồn tại sau nhiệm vụ.
- Có thể kết hợp ghi chú nhạy cảm với lịch sử học.
- Quyền query thô cho phép tạo bảng sao/CSV riêng.
- Một số notebook và materialized views có thể giữ bản sao.

### 37.3. Biện pháp

- Xác minh mục đích báo cáo hiện tại chỉ cần **dữ liệu tổng hợp**.
- Thu hồi quyền bảng ghi chú và các role thừa hưởng.
- Chuyển sang view tổng hợp/giảm trường.
- Xem quyền export và các workspace notebook.
- Kiểm chứng không thể truy cập qua service account hoặc BI role khác.
- Đối soát bản sao tồn tại và xử lý theo retention/quyền được áp dụng.

**Bài học:** Một role đang được dùng thường xuyên vẫn có thể bao gồm **một phần quyền không còn cần**.

## 38. Tình huống thực hành 3: Bot ETL không có owner

### 38.1. Bối cảnh

Một job `legacy-report-exporter` chạy mỗi đêm dưới service account có quyền đọc mọi bảng học viên. Người tạo job đã nghỉ việc. Không ai biết báo cáo được gửi cho ai; credential vẫn có hiệu lực.

### 38.2. Đánh giá

| Câu hỏi | Nếu chưa trả lời được |
| --- | --- |
| Nhiệm vụ và mục đích còn tồn tại không? | Không tái chứng nhận chỉ vì job chạy thành công |
| Owner hiện tại là ai? | Escalate tìm chủ hệ thống và chủ nghiệp vụ |
| Dữ liệu thực sự cần? | Sàng lọc thay bằng view/tập trường nhỏ |
| Job gửi đến nơi nào? | Khoanh luồng xuất và các bên nhận |
| Credential có thể thu hồi khi nào? | Lập kế hoạch an toàn, giảm quyền/cô lập |
| Dữ liệu lịch sử đã được export? | Kiểm kê và xử lý theo chính sách lưu/chia sẻ |

### 38.3. Lộ trình xử lý an toàn

1. Khoanh tài khoản, tài nguyên và các thao tác.
2. Kiểm tra phụ thuộc nghiệp vụ/hạ tầng qua owner có thẩm quyền.
3. Cân nhắc tạm ngừng/cô lập theo mức rủi ro và khả năng vận hành.
4. Nếu còn nhu cầu hợp lệ, tạo identity **mới có owner, scope hẹp và hạn**.
5. Chuyển job sang quyền mới, kiểm thử và thu hồi identity cũ.
6. Kiểm tra nơi nhận dữ liệu, export và log.
7. Cập nhật inventory/JML và kỳ review.

**Bài học:** Không thể xem tài khoản máy là **đương nhiên cần thiết** chỉ vì một tác vụ vẫn hoạt động.

## 39. Tình huống thực hành 4: Vendor hỗ trợ SaaS sau khi hợp đồng hết hạn

### 39.1. Bối cảnh

Một nhà cung cấp được quyền truy cập CRM để xử lý một đợt migration kéo dài sáu tuần. Sau khi công việc xong, nhân sự vendor vẫn có VPN, quyền read ticket và đường vào object storage chứa bản export.

### 39.2. Những lớp cần thu hồi

- VPN/SSO và tài khoản CRM.
- IAM group, token, API key.
- Cloud object policy, quyền bucket và chia sẻ link.
- Quyền dùng tài khoản dịch vụ do vendor tạo.
- Quyền hỗ trợ từ xa tại vendor/subprocessor.
- Quyền vào dashboard/log và tệp export.
- Bản sao dữ liệu đã bàn giao, retention và xác nhận xử lý khi kết thúc.

### 39.3. Kết quả mong đợi

Không chỉ “vendor user = disabled”, mà là **không còn đường truy cập không được phép** và **dữ liệu đã chia sẻ được quản lý theo phạm vi hợp đồng và pháp luật**.

Rà soát nên gắn sự kiện hết hợp đồng với quy trình thu hồi tức thời, không đợi quý sau.

## 40. Tình huống thực hành 5: Bản backup phục hồi quyền cũ

### 40.1. Bối cảnh

Sau sự cố, hệ thống IAM/app được phục hồi từ backup trước thời điểm giáo viên chuyển lớp và người dùng rút lựa chọn analytics. Bản restore mang lại nhóm quyền cũ và trạng thái xử lý lỗi thời.

### 40.2. Rủi ro

- Quyền bị thu hồi nay **xuất hiện lại**.
- Token/role cũ có thể hoạt động.
- Pipeline analytics tự khởi động với điều kiện đã thay đổi.
- Dữ liệu từng bị xóa/hạn chế có thể được đưa trở lại quá trình xử lý.
- Log lịch sử có thể làm người rà soát tưởng quyền chưa từng bị thu hồi.

### 40.3. Biện pháp

1. Duy trì nguồn trạng thái quyền và nhật ký thay đổi được bảo vệ thích hợp.
2. Trước khi mở lại hệ thống, **đối chiếu snapshot restore với các sự kiện sau snapshot**.
3. Áp dụng lại thay đổi JML, hạn chế/quyền chủ thể và quyết định thu hồi.
4. Kiểm tra quyền hữu hiệu ở IAM, app, API, warehouse và vendor liên quan.
5. Chỉ cho các workflow nhạy cảm chạy sau khi điều kiện bắt buộc được kiểm chứng.
6. Ghi sự kiện restore, khác biệt và hành động khắc phục.

**Bài học:** Quyền đã được thu hồi trong lịch sử không bảo đảm **mọi bản phục hồi** đều nhớ quyết định đó.

## 41. Kế hoạch khởi động chương trình rà soát truy cập

Một tổ chức chưa từng thực hiện access review có thể triển khai theo giai đoạn, tránh chỉ tạo một bảng lớn không ai hiểu.

### 41.1. Giai đoạn A: xác định phạm vi

- Chọn 1–2 hệ thống chứa dữ liệu cá nhân có rủi ro cao.
- Xác định data owner, application owner và HR/vendor owner.
- Trích danh mục identity và effective permissions.
- Xác định quyền export, đặc quyền, quyền máy và nhóm lồng nhau.
- Gắn mỗi quyền với chức năng/mục đích cụ thể.

### 41.2. Giai đoạn B: chạy thử có kiểm chứng

- Chọn nhóm user/case đại diện.
- Cho reviewer thấy quyền bằng ngôn ngữ nghiệp vụ.
- Thử các quyết định giữ, giảm, thu hồi, chưa rõ.
- Thử thu hồi qua group, direct grant, token, BI.
- Kiểm chứng quyền thật bằng dữ liệu giả.
- Đo thời gian xử lý và finding còn mở.

### 41.3. Giai đoạn C: mở rộng và tự động hóa

- Liên kết HR/JML và vendor lifecycle.
- Đặt TTL mặc định cho quyền tạm, access JIT cho đặc quyền.
- Thêm policy-as-code và quyền theo quan hệ/mục đích.
- Kết nối data catalog, lineage, rights registry và incident signals khi phù hợp.
- Tạo dashboard tổng hợp về remediation có xác nhận.
- Rà soát chương trình khi mở hệ thống, dữ liệu nhạy cảm hoặc AI mới.

### 41.4. Không biến rollout thành thu thập dữ liệu thừa

Bản review nên dùng **metadata quyền và mã tham chiếu**, không sao chép hồ sơ người dùng sang spreadsheet không được bảo vệ. Rà soát quyền không đòi phân tích toàn bộ nội dung truy cập của mỗi nhân viên.

## 42. Kiểm thử tính đúng của chính quy trình rà soát

| Test | Bối cảnh | Kết quả cần đạt |
| --- | --- | --- |
| Nhân viên đã nghỉ | HR báo terminated, role còn | Cảnh báo và thu hồi theo quy trình |
| Mover tích lũy quyền | Role cũ + role mới | Phát hiện phần quyền không còn cần |
| Group lồng nhau | Không có direct grant nhưng có effective access | Dòng review vẫn hiển thị |
| Quyền database rộng | Analyst cần view tổng hợp | Reviewer có thể quyết định reduce |
| Vendor hết hợp đồng | SaaS/VPN/API vẫn active | Thu hồi theo mọi đường truy cập |
| Service account không owner | Job vẫn chạy | Không auto keep; escalation/điều tra |
| Quyền export trái scope | Read đúng nhưng export quá rộng | Tách quyền và giảm export |
| Privileged access tạm | Hết hạn nhưng session/token còn | Thu hồi và kiểm chứng |
| Hạn chế xử lý | Role hợp lệ nhưng bản ghi bị hạn chế | PEP chặn hoạt động thuộc phạm vi |
| Consent đã rút | Pipeline chạy trễ | Kiểm tra điều kiện tại chặng xử lý |
| API cache cũ | Role bị thu hồi | Truy cập sau thu hồi bị chặn |
| Backup restore | Role/trạng thái quyền cũ hồi sinh | Tái áp quyền và test trước vận hành |
| Không có reviewer | Grant mức nhạy cảm cao | Escalate, không đóng giả |
| Decision = revoke | Chỉ ticket đóng, role khác vẫn cho phép | Verification không đạt, mở remediation |
| Quyền AI/vector store | Dataset nguồn bị hạn chế | Không dùng lại dữ liệu trái phạm vi |
| Reviewer muốn xem thông tin nhạy cảm | Bảng review chứa PII | Ẩn/giảm dữ liệu, bảo vệ review record |

### 42.1. Positive test và negative test

- **Positive:** người có quyền cần thiết vẫn thực hiện được nghiệp vụ với dữ liệu đúng phạm vi.
- **Negative:** người không còn quyền **không** truy cập qua API, group, direct grant, BI, export hoặc service account.
- **Regression:** sau phát hành mới hoặc restore, điều kiện thu hồi/hạn chế vẫn còn hiệu lực.

**Chỉ test âm tính** có thể gây lỗi sản phẩm nếu thu hồi nhầm quyền cốt lõi; chỉ test dương tính thì dễ bỏ qua đường đọc trái phép.

## 43. Checklist: Rà soát truy cập định kỳ

- [ ] Có **mục tiêu và phạm vi** cụ thể theo hệ thống, nhóm người và mức dữ liệu.
- [ ] Chu kỳ được chọn theo **rủi ro và nghĩa vụ áp dụng**, không dùng một số ngày chung máy móc.
- [ ] Có cơ chế **thu hồi ngay khi leaver, mover hoặc hết hợp đồng**, không chờ kỳ.
- [ ] Danh mục gồm người dùng, vendor, admin, bot, workload, API key và token.
- [ ] Quyền **trực tiếp và thừa hưởng** được tính đầy đủ, kể cả nhóm lồng nhau.
- [ ] Mỗi identity/grant có owner và mục đích có thể giải trình.
- [ ] Xác định tài nguyên chứa dữ liệu cá nhân, nhạy cảm hoặc dữ liệu dẫn xuất.
- [ ] Review tách read, write, delete, export, bulk query, share, impersonation.
- [ ] Có phân quyền theo quan hệ lớp/case/tenant khi cần.
- [ ] Không chỉ xác nhận role; đã xem **mục đích và tính cần thiết**.
- [ ] Reviewer có ngữ cảnh nghiệp vụ, mô tả quyền và phân loại dữ liệu.
- [ ] Không để người giữ quyền nguy cơ cao tự phê duyệt mà không kiểm soát.
- [ ] Có quy trình khi không có reviewer, không phản hồi hoặc dữ liệu mâu thuẫn.
- [ ] Quyền tạm và break-glass có hạn/giám sát và rà soát theo sự kiện.
- [ ] Quyền BI/warehouse được xét tới query, export và dữ liệu thô.
- [ ] Các notebook, feature store, vector store và AI pipeline được bao phủ.
- [ ] Quyền service account có owner, scope và credential được quản trị.
- [ ] Vendor access được đối chiếu hợp đồng, bên nhận, subprocessor và exit.
- [ ] Privacy conditions và trạng thái hạn chế/xóa/đồng ý khi áp dụng được thực thi tại điểm xử lý.
- [ ] Quyết định reviewer có **lý do cụ thể**, không chỉ một checkbox.
- [ ] Remediation được gắn ticket, owner, thời hạn và mức ưu tiên.
- [ ] Sau thay đổi đã tính **effective access** và thử âm tính/dương tính.
- [ ] Token/session/cache và quyền ở hệ thống thứ cấp được đối soát.
- [ ] Các bản export/download được xử lý theo chính sách lưu/chia sẻ liên quan.
- [ ] Sự cố và quyền bất thường kích hoạt rà soát bổ sung.
- [ ] Audit trail giảm dữ liệu, bảo vệ và có hạn lưu phù hợp.
- [ ] Chỉ báo cáo “đã hoàn tất” khi action quan trọng có xác nhận thực thi.
- [ ] Còn finding mở được báo cáo trung thực và có escalation.
- [ ] Đã kiểm thử quyền sau backup/restore hoặc migration lớn.
- [ ] Có kế hoạch sửa role design/JML để giảm quyền thừa tái diễn.
- [ ] Privacy/DPO khi có được tham vấn ở các vấn đề mục đích, quyền và rủi ro phù hợp.

## 44. Những hiểu lầm thường gặp

**“Người dùng có MFA nên không cần review quyền.”** Không đúng. MFA bảo vệ xác thực, không chứng minh role và mục đích còn cần.

**“Rà soát quyền chỉ dành cho nhân viên.”** Không đúng. Bot, service account, vendor, admin, workload và API client cũng có khả năng xử lý dữ liệu.

**“Không thấy user đăng nhập sáu tháng thì có thể chắc chắn xóa quyền.”** Chưa đủ. Có thể thiếu log hoặc có tác vụ định kỳ ít dùng; phải xét nhiệm vụ, rủi ro và chính sách thu hồi.

**“User dùng quyền thường xuyên nên chắc chắn cần giữ mọi quyền.”** Không đúng. Một role có thể chứa trường, hành động hoặc tenant vượt mục đích.

**“Manager xác nhận nhân viên còn làm việc là đủ.”** Không đủ nếu manager không biết effective privilege và dữ liệu thật thuộc quyền.

**“Review quyền trực tiếp đã bao phủ toàn bộ.”** Không đúng. Nhóm lồng nhau, role chaining, delegation hoặc service account có thể mở đường khác.

**“Bỏ nhóm SSO nghĩa là người dùng không còn truy cập dữ liệu.”** Chưa chắc. Có thể còn token, DB local account, BI export, cloud policy hoặc bản sao.

**“Một người có role giáo viên được xem mọi học viên.”** Không đúng. Cần quan hệ lớp, trường cần và điều kiện mục đích.

**“Quyền đọc và quyền export là một.”** Không nhất thiết. Export làm dữ liệu lan truyền và tạo bản sao khác.

**“Service account cần toàn bộ bảng vì là backend.”** Không đúng. Job phải có mục đích, owner và phạm vi tối thiểu.

**“Admin luôn có quyền xem mọi dữ liệu vì cần xử lý sự cố.”** Không mặc định. Quyền khẩn cấp phải giới hạn, có điều kiện, audit và được rà soát.

**“Quyền dữ liệu của vendor hết khi hợp đồng hết.”** Không tự động. Cần kiểm tra account, token, key, phân quyền và bản sao ở bên nhận.

**“Một lời nhắc review không ai trả lời có thể được coi là duyệt.”** Không nên. Cần escalation và xử lý rủi ro.

**“Đã phê duyệt revoke là quyền đã bị thu hồi.”** Không đúng. Phải có thực thi và xác minh runtime.

**“Quyền theo role tự giải quyết việc rút đồng ý.”** Không đúng. Quyền người dùng/điều kiện xử lý là một chiều khác và cần được kiểm tra ở hoạt động liên quan.

**“Một lần review hàng quý thay được leaver workflow.”** Không đúng. Quyền phải được thu hồi theo sự kiện khi nhiệm vụ kết thúc.

**“RLS bảo đảm không cần xem export hoặc admin path.”** Không đúng. Có thể có đường bypass hoặc công cụ khác.

**“Dữ liệu đã bút danh hóa nên bỏ khỏi access review.”** Không mặc định. Nếu còn liên hệ cá nhân hoặc có thể suy luận, vẫn phải đánh giá.

**“Tài khoản không có owner nên cứ giữ để tránh ngừng job.”** Không đúng. Phải điều tra, kiểm soát rủi ro và chuyển sang identity có owner.

**“Tỷ lệ review 100% nghĩa không còn quyền quá mức.”** Không đúng nếu reviewer không có ngữ cảnh hoặc remediation chưa được xác nhận.

**“Audit log càng nhiều dữ liệu cá nhân càng tốt.”** Không đúng. Phải giảm dữ liệu log, có mục đích, phân quyền và thời hạn.

**“Restore không ảnh hưởng quyền vì IAM đã được review trước đó.”** Không đúng. Bản sao cũ có thể khôi phục role/token/trạng thái quyền đã thay đổi.

## 45. Câu hỏi tự kiểm tra

1. Access review khác authentication, authorization và monitoring ở điểm nào?
2. Vì sao một quyền từng được phê duyệt hợp lệ có thể trở thành không phù hợp?
3. Nêu năm loại danh tính ngoài nhân viên cần đưa vào scope.
4. “Effective access” khác direct grant thế nào?
5. Vì sao review chỉ dựa trên người dùng `active=true` không đủ?
6. Một giáo viên đổi lớp nhưng vẫn giữ role teacher. Review cần xét điều gì?
7. Vì sao quyền export phải được xem riêng với quyền xem màn hình?
8. Những yếu tố nào nên dùng để chọn chu kỳ rà soát theo rủi ro?
9. Nêu bốn trigger đòi thu hồi hoặc đánh giá ngay thay vì chờ quý tới.
10. Mover workflow thường lỗi ở đâu và gây hậu quả gì?
11. Phân biệt RBAC, ReBAC, ABAC và ràng buộc mục đích trong một tình huống.
12. Ai nên review một quyền truy vấn dữ liệu nhạy cảm qua warehouse?
13. Nếu reviewer không phản hồi, có nên tự giữ quyền không? Vì sao?
14. Những trường nào cần xuất hiện trong record của một quyết định review?
15. Truy vấn SQL tìm `last_used_at` cũ đã đủ để revoke chưa?
16. Một service account không có owner nhưng vẫn chạy job hằng đêm: bạn xử lý thế nào?
17. Tại sao cần review các quyền admin, break-glass và khả năng impersonation riêng?
18. Vì sao revoke nhóm IAM có thể chưa chặn truy vấn dữ liệu thực tế?
19. Khi vendor hết hợp đồng, cần xem các loại quyền và bản sao nào?
20. BI dashboard chỉ hiện số tổng hợp. Tại sao vẫn phải review service identity dưới nền?
21. Người dùng rút consent cho analytics. Điều đó có giống thu hồi mọi IAM role không?
22. Vì sao quyền hạn chế xử lý không thể đợi access review định kỳ?
23. RAG/vector store có những đường truy cập nào cần rà soát?
24. SoD giảm rủi ro gì nếu một admin vừa cấp quyền vừa xóa log?
25. Những bằng chứng nào chứng minh việc thu hồi đã thực thi?
26. Một bản CSV được tải từ tuần trước có tự biến mất khi user mất quyền không?
27. Vì sao audit record của chiến dịch cũng cần giới hạn quyền riêng tư?
28. KPI `reviewed_percentage=100` có thể gây hiểu nhầm thế nào?
29. Khi backup khôi phục role cũ, cần kiểm chứng gì trước khi mở lại pipeline?
30. Đề xuất ba thay đổi thiết kế giúp giảm số quyền thừa trong các kỳ tiếp theo.

**Gợi ý trả lời:**

1. Authentication xác minh danh tính; authorization quyết định tại request; monitoring quan sát hoạt động; review xác nhận lại **quyền đang tồn tại có còn cần/phù hợp**.
2. Người đổi nhiệm vụ, mục đích đổi, lớp/case kết thúc, dữ liệu nhạy cảm mới xuất hiện hoặc điều kiện quyền thay đổi.
3. Vendor, contractor, admin, service account, workload, API token, tài khoản automation.
4. Effective access gồm quyền thừa hưởng hoặc ủy quyền; direct grant chỉ là phần cấp trực tiếp.
5. Một người còn làm có thể không cần role cũ; thuộc tính HR có thể chưa cập nhật.
6. Quan hệ lớp hiện tại, trường dữ liệu, export, thời hạn và mọi đường truy cập phụ.
7. Export tạo bản sao có thể lan truyền, làm thực thi retention và quyền khó hơn.
8. Độ nhạy cảm/khối lượng, đặc quyền, export, vendor, biến động nhiệm vụ, khả năng gây hại, kiểm soát hiện có và nghĩa vụ áp dụng.
9. Leaver/mover, hết hợp đồng, lộ token, sự cố, mục đích bị dừng, dữ liệu nhạy cảm hoặc quyền chủ thể làm thay đổi điều kiện.
10. Chỉ cộng quyền mới mà không thu hồi quyền cũ, dẫn tới tích lũy năng lực truy cập.
11. RBAC theo role; ReBAC theo quan hệ; ABAC theo thuộc tính; purpose policy theo mục đích được đánh giá.
12. Quản lý nhiệm vụ, data owner, chủ ứng dụng, privacy và IAM/security tùy mức rủi ro; tránh tự chứng nhận.
13. Không auto keep; cần escalation, hạn và phương án an toàn theo tác động vận hành.
14. Principal, data resource, effective privilege, grant source, mục đích, reviewer, quyết định/lý do, ticket, xác minh và thời điểm.
15. Chưa. Usage là tín hiệu, có thể thiếu log; phải đối chiếu nhu cầu và quyền thực tế.
16. Khoanh job/tài nguyên, tìm owner, xử lý tạm theo rủi ro, thay identity scope nhỏ nếu còn cần, thu hồi bot cũ và đối soát dữ liệu đã chuyển.
17. Có thể vượt PEP/RLS, đọc dữ liệu rộng và tự đổi chính sách; cần time-bound/giám sát.
18. Còn direct grant, group khác, token, cloud role hoặc service identity.
19. SaaS, SSO, VPN, keys, token, cloud, export, subprocessor và dữ liệu đã nhận theo hợp đồng/luật.
20. Tài khoản chạy query có thể đọc bảng thô, export và kết hợp định danh.
21. Không. Consent cho hoạt động theo mục đích và quyền IAM là hai cơ chế khác; cần cập nhật hoạt động liên quan.
22. Quyền có thể có hiệu lực tức thời theo điều kiện; phải xử lý trong quy trình quyền chuyên biệt.
23. Ingest, truy vấn, filter tenant, prompt context, vector indexes, data lineage và đầu ra.
24. Tránh một người vừa cấp, dùng và che giấu truy cập trái mục đích.
25. Audit change, effective permission mới, test âm/dương và kiểm chứng token/cache/downstream.
26. Không; cần quản lý file đã xuất và bản sao theo phạm vi phù hợp.
27. Record chứa dữ liệu nhân viên/quyền truy cập, có thể nhạy cảm; cần minimization và retention.
28. Đã tick hết không chứng minh decision có cơ sở hoặc quyền đã thu hồi thật.
29. Role/token, JML, hạn chế/quyền người dùng, cache, IAM và job phụ thuộc.
30. JML tự động, TTL/JIT, role theo quan hệ và mục đích, giảm grant/export và policy review khi thiết kế.

## 46. Ghi nhớ

- **Rà soát truy cập định kỳ là tái xác nhận nhu cầu và phạm vi của quyền đã cấp**, không chỉ kiểm tra tài khoản có tồn tại hoặc mật khẩu còn đúng.
- **Tính cần thiết, mục đích, quan hệ nghiệp vụ, dữ liệu và thao tác** phải xuất hiện trong quyết định; một role hợp lệ không cho phép sử dụng mọi dữ liệu cho mọi mục đích.
- **Rà soát theo rủi ro** cần đi cùng **thu hồi theo sự kiện** khi nhân viên đổi vai trò, hết hợp đồng, lộ credential hoặc điều kiện xử lý thay đổi.
- **Bao phủ người và máy, quyền trực tiếp và gián tiếp**, gồm admin, IAM groups, cloud, API tokens, warehouse/BI, vendor, AI và dữ liệu dẫn xuất.
- **Keep/reduce/revoke/investigate** phải có lý do và người có thẩm quyền; không phản hồi không nên tự biến thành phê duyệt.
- **Quyết định chưa phải thực thi:** chỉ đóng remediation sau khi đối soát effective access, phiên/token, RLS, export và những đường truy cập còn lại.
- **Audit evidence cũng cần bảo vệ quyền riêng tư**, không sao chép dữ liệu thô hoặc giám sát nhân viên quá mức.
- **Privacy by Design** giải quyết nguyên nhân quyền thừa bằng cấp theo nhiệm vụ, tự hết hạn, phân tách quyền và giảm dữ liệu; access review là kiểm soát phát hiện và cải thiện trong vòng đời.

Câu hỏi kết thúc: **“Nếu một người, bot hoặc vendor vẫn có thể đọc dữ liệu cá nhân hôm nay, chúng ta có chứng minh được họ còn cần quyền đó cho đúng mục đích, đúng phạm vi và đúng thời hạn — và có thể thu hồi, kiểm tra mọi đường truy cập nếu câu trả lời là không hay không?”**
