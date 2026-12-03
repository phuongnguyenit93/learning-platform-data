# Data quality và integrity

Dữ liệu là cơ sở để tổ chức vận hành dịch vụ, quản lý tài sản, đánh giá rủi ro và đưa ra quyết định. Một báo cáo có thể được trình bày đẹp nhưng vẫn dẫn đến quyết định sai nếu dữ liệu đầu vào thiếu, cũ, không nhất quán hoặc bị thay đổi ngoài kiểm soát. Trong môi trường an ninh thông tin, sai lệch dữ liệu còn có thể làm hệ thống cấp sai quyền, bỏ sót cảnh báo, tính sai mức rủi ro, không đáp ứng nghĩa vụ hoặc không thể chứng minh hoạt động đã diễn ra.

**Data quality (chất lượng dữ liệu)** là mức độ dữ liệu đáp ứng yêu cầu sử dụng đã xác định trong một bối cảnh cụ thể. **Data integrity (tính toàn vẹn dữ liệu)** là mức độ dữ liệu được duy trì chính xác, đầy đủ, nhất quán và đáng tin cậy trong suốt vòng đời, đồng thời được bảo vệ trước việc sửa đổi, phá hủy hoặc xử lý trái phép. Hai khái niệm liên quan chặt chẽ: dữ liệu toàn vẹn là điều kiện quan trọng để có chất lượng tốt, còn chất lượng cần được đánh giá theo mục đích sử dụng cụ thể.

Trong module SECURITY_GOVERNANCE_RISK, quản trị chất lượng và tính toàn vẹn dữ liệu kết nối việc nhận diện tài sản, đánh giá tác động, lựa chọn kiểm soát, phân định chủ sở hữu và lưu bằng chứng. Tổ chức cần xác định dữ liệu nào trọng yếu, chất lượng nào cần đạt, ai chịu trách nhiệm, cách phát hiện sai lệch và cách xử lý khi dữ liệu không còn đáng tin cậy.

## 1. Data quality và data integrity là gì?

Chất lượng dữ liệu mô tả mức độ phù hợp của dữ liệu với một nhu cầu sử dụng. Một bộ dữ liệu có thể đủ tốt cho phân tích xu hướng tổng quan nhưng không đủ chính xác để dùng trong giao dịch tài chính hoặc quyết định cấp quyền. Vì vậy, chất lượng không phải thuộc tính tuyệt đối; nó phụ thuộc vào mục đích, người dùng, thời điểm và mức độ rủi ro.

Tính toàn vẹn dữ liệu tập trung vào việc bảo đảm dữ liệu không bị sai lệch hoặc thay đổi trái phép trong quá trình tạo, nhập, lưu trữ, truyền, biến đổi, sử dụng và lưu giữ. Tính toàn vẹn cũng liên quan đến nguồn gốc, lịch sử thay đổi và khả năng xác minh dữ liệu.

Ví dụ, hệ thống quản lý nhân sự là nguồn dữ liệu về tình trạng làm việc. Nếu thông tin ngày nghỉ việc không được cập nhật chính xác hoặc bị đồng bộ chậm sang hệ thống quản lý danh tính, tài khoản của nhân viên cũ có thể vẫn hoạt động. Khi đó, chất lượng dữ liệu nhân sự ảnh hưởng trực tiếp đến hiệu quả kiểm soát truy cập và rủi ro an ninh.

Một ví dụ khác là dữ liệu giao dịch. Nếu số tiền bị thay đổi trong quá trình truyền, tổng hợp hoặc lưu trữ mà không có dấu vết, báo cáo tài chính có thể sai và tổ chức có thể mất khả năng giải trình. Tính toàn vẹn cần được bảo vệ ở cả tầng ứng dụng, cơ sở dữ liệu, tích hợp và quy trình vận hành.

### Chất lượng dữ liệu không chỉ là dữ liệu đúng

Một dữ liệu có thể chính xác nhưng không đầy đủ; đầy đủ nhưng đã lỗi thời; hợp lệ về định dạng nhưng sai về thực tế. Vì vậy, cần đánh giá nhiều chiều cùng lúc.

Ví dụ, ngày sinh 2000-05-10 có thể đúng định dạng và nằm trong khoảng hợp lệ, nhưng vẫn không đúng với hồ sơ gốc của cá nhân. Kiểm tra định dạng chỉ xác minh tính hợp lệ cú pháp, không chứng minh tính chính xác thực tế.

## 2. Phân biệt chất lượng, toàn vẹn và các thuộc tính an ninh khác

Các khái niệm có quan hệ nhưng không đồng nghĩa.

| Khái niệm | Trọng tâm | Ví dụ câu hỏi |
|---|---|---|
| Data quality | Dữ liệu có phù hợp với mục đích sử dụng không? | Dữ liệu khách hàng có đầy đủ, đúng và cập nhật không? |
| Data integrity | Dữ liệu có được duy trì chính xác, đầy đủ và không bị sửa đổi trái phép không? | Có thể phát hiện và truy vết thay đổi dữ liệu không? |
| Confidentiality | Dữ liệu có được bảo vệ khỏi truy cập hoặc tiết lộ trái phép không? | Ai được phép xem hồ sơ? |
| Availability | Dữ liệu có sẵn khi cần không? | Hệ thống có thể truy xuất dữ liệu đúng thời điểm không? |
| Authenticity | Dữ liệu hoặc nguồn dữ liệu có đúng là nguồn được tuyên bố không? | Bản ghi có thực sự đến từ hệ thống nguồn được tin cậy không? |
| Non-repudiation | Có đủ bằng chứng để quy trách nhiệm cho hành động đã thực hiện không? | Có thể chứng minh ai đã ký hoặc phê duyệt giao dịch không? |

Một hệ thống có thể bảo vệ bí mật tốt nhưng vẫn lưu dữ liệu sai. Một bản sao dữ liệu có thể sẵn sàng nhưng đã bị sửa đổi. Một chữ ký số có thể giúp xác minh nguồn gốc và phát hiện thay đổi trên nội dung đã ký, nhưng không tự chứng minh thông tin ban đầu là đúng.

Do đó, chương trình quản trị dữ liệu cần kết hợp yêu cầu chất lượng với các kiểm soát an ninh, quyền riêng tư, quản lý truy cập, sao lưu và kiểm toán.

## 3. Các chiều chất lượng dữ liệu

Tổ chức cần xác định các chiều chất lượng phù hợp với từng loại dữ liệu. Những chiều thường gặp gồm:

| Chiều chất lượng | Ý nghĩa | Ví dụ kiểm tra |
|---|---|---|
| Accuracy – Chính xác | Giá trị phản ánh đúng thực tế hoặc nguồn có thẩm quyền | Đối chiếu địa chỉ giao hàng với hồ sơ xác nhận |
| Completeness – Đầy đủ | Các trường hoặc bản ghi bắt buộc không bị thiếu | Mọi tài khoản đặc quyền có chủ sở hữu |
| Consistency – Nhất quán | Cùng một thông tin không mâu thuẫn giữa hệ thống hoặc quy tắc | Mã khách hàng giống nhau trong CRM và hệ thống hóa đơn |
| Timeliness – Kịp thời | Dữ liệu có sẵn trong thời gian phù hợp với nhu cầu | Trạng thái nghỉ việc được đồng bộ trước thời điểm thu hồi quyền |
| Validity – Hợp lệ | Giá trị tuân theo kiểu, miền, định dạng hoặc quy tắc đã xác định | Ngày giao dịch hợp lệ và mã tiền tệ thuộc danh mục cho phép |
| Uniqueness – Duy nhất | Không có bản ghi trùng ngoài trường hợp được phép | Một mã nhân viên chỉ ánh xạ đến một hồ sơ đang hoạt động |
| Integrity – Toàn vẹn | Dữ liệu và quan hệ được bảo vệ khỏi thay đổi hoặc hư hỏng không được phép | Giao dịch không bị sửa mà không có dấu vết |
| Traceability – Truy vết được | Có thể xác định nguồn, lịch sử và quá trình biến đổi | Truy từ chỉ số báo cáo về bản ghi nguồn |

Các chiều này có thể chồng lấn. Ví dụ, tính toàn vẹn thường bao gồm yêu cầu nhất quán và đầy đủ; tuy nhiên, việc tách chiều giúp tổ chức xác định quy tắc đo và trách nhiệm cụ thể.

Không phải mọi chiều đều quan trọng như nhau với mọi bộ dữ liệu. Dữ liệu vị trí phục vụ điều phối có thể cần tính kịp thời cao; dữ liệu giao dịch cần độ chính xác, toàn vẹn và truy vết; danh mục tài sản cần đầy đủ và cập nhật.

## 4. Xác định dữ liệu trọng yếu và mục đích sử dụng

Không thể quản trị mọi trường dữ liệu với cùng mức kiểm soát. Tổ chức cần xác định dữ liệu trọng yếu (critical data) dựa trên tác động nếu dữ liệu sai, thiếu, cũ hoặc bị thay đổi.

Các câu hỏi xác định mức độ trọng yếu:

- Dữ liệu hỗ trợ quyết định hoặc quy trình kinh doanh nào?
- Nếu dữ liệu sai, ai hoặc hoạt động nào bị ảnh hưởng?
- Dữ liệu có liên quan đến quyền truy cập, tiền, khách hàng, nghĩa vụ hoặc an toàn không?
- Có thể phát hiện sai lệch trước khi gây hậu quả không?
- Mất bao lâu để khôi phục hoặc tái tạo dữ liệu?
- Dữ liệu có được chia sẻ cho hệ thống hoặc bên thứ ba khác không?
- Có yêu cầu pháp lý, hợp đồng hoặc lưu giữ liên quan không?

Ví dụ về dữ liệu trọng yếu trong quản trị an ninh thông tin:

| Nhóm dữ liệu | Tác động nếu sai hoặc thiếu |
|---|---|
| Danh mục tài sản | Bỏ sót hệ thống cần bảo vệ hoặc đánh giá rủi ro |
| Dữ liệu nhân sự | Thu hồi quyền chậm, cấp quyền sai hoặc không xác định được chủ sở hữu |
| Danh sách tài khoản và quyền | Tạo quyền vượt nhu cầu hoặc bỏ sót tài khoản đặc quyền |
| Risk register | Đánh giá sai mức rủi ro và ưu tiên xử lý |
| Control register | Không xác định được kiểm soát, owner hoặc bằng chứng |
| Nhật ký sự kiện | Điều tra sai, bỏ sót sự kiện hoặc không tái dựng được diễn biến |
| Dữ liệu giao dịch | Sai lệch tài chính, tranh chấp và vi phạm nghĩa vụ |
| Danh mục nghĩa vụ | Bỏ sót yêu cầu tuân thủ hoặc thời hạn bắt buộc |

Một trường dữ liệu trọng yếu thường được gọi là Critical Data Element (CDE). Tổ chức cần định nghĩa CDE, chủ sở hữu, nguồn có thẩm quyền, quy tắc chất lượng, mức chấp nhận và quy trình xử lý sai lệch.

## 5. Xác định yêu cầu chất lượng theo mục đích sử dụng

Yêu cầu chất lượng cần được xây dựng trước khi đo lường. Nếu chỉ thu thập các chỉ số có sẵn mà không biết quyết định nào phụ thuộc dữ liệu, tổ chức có thể đo nhiều thứ nhưng bỏ sót điều quan trọng.

Một yêu cầu chất lượng nên nêu:

- Tên và định nghĩa dữ liệu.
- Mục đích sử dụng và quy trình phụ thuộc.
- Nguồn có thẩm quyền (system of record).
- Chủ sở hữu dữ liệu và người quản lý dữ liệu.
- Chiều chất lượng cần kiểm soát.
- Quy tắc kiểm tra và cách tính.
- Ngưỡng đạt, cảnh báo và không đạt.
- Tần suất kiểm tra.
- Nguồn bằng chứng và nơi lưu.
- Hành động khi vi phạm ngưỡng.

Ví dụ, dữ liệu tình trạng nhân sự được dùng để thu hồi quyền truy cập. Yêu cầu có thể là: mọi thay đổi trạng thái nghỉ việc phải được ghi nhận từ nguồn nhân sự có thẩm quyền và chuyển đến IAM trong khoảng thời gian nội bộ đã phê duyệt; các bản ghi thiếu mã nhân viên hoặc thời điểm hiệu lực phải được đưa vào hàng đợi xử lý; trường hợp không đồng bộ cần cảnh báo và có người chịu trách nhiệm.

Không nên tự đặt một ngưỡng chung cho mọi dữ liệu. Mức chấp nhận phải dựa trên tác động, tốc độ thay đổi, khả năng phát hiện và khẩu vị rủi ro.

## 6. Data profiling – Khảo sát chất lượng dữ liệu

Data profiling là hoạt động phân tích cấu trúc, nội dung và quan hệ của dữ liệu để hiểu tình trạng hiện tại, phát hiện mẫu bất thường và thiết lập đường cơ sở.

Các kiểm tra profiling phổ biến:

- Số lượng bản ghi và tỷ lệ trường bị thiếu.
- Giá trị nhỏ nhất, lớn nhất, trung bình và phân bố.
- Số lượng giá trị duy nhất và bản ghi trùng.
- Giá trị nằm ngoài miền hoặc sai định dạng.
- Quan hệ khóa chính, khóa ngoại và bản ghi mồ côi.
- Tần suất cập nhật và độ trễ.
- Phân bố theo nguồn, đơn vị hoặc thời gian.
- Thay đổi bất thường về số lượng hoặc mẫu dữ liệu.
- Tỷ lệ bản ghi bị loại hoặc đưa vào vùng cách ly.

Ví dụ, một bảng tài khoản có 100.000 bản ghi. Profiling phát hiện 4% tài khoản thiếu chủ sở hữu, 1,5% có mã nhân viên không tồn tại trong nguồn nhân sự và một số tài khoản trùng định danh. Những phát hiện này cần được phân tích theo mức độ ảnh hưởng: tài khoản đặc quyền thiếu owner có thể cần xử lý trước các tài khoản thử nghiệm đã ngừng sử dụng.

Profiling giúp phát hiện và mô tả vấn đề, nhưng không tự xác định giá trị đúng. Việc sửa dữ liệu cần có nguồn chuẩn, quy tắc nghiệp vụ, người phê duyệt và dấu vết thay đổi. Không nên tự động điền giá trị mặc định chỉ để làm giảm tỷ lệ dữ liệu thiếu.

## 7. Quy tắc chất lượng dữ liệu

Quy tắc chất lượng (data quality rule) chuyển yêu cầu thành điều kiện có thể kiểm tra. Một quy tắc nên có mã, định nghĩa, phạm vi, phương pháp đo và hành động khi không đạt.

| Nhóm | Mục tiêu | Ví dụ |
|---|---|---|
| Required field | Trường bắt buộc không được thiếu | Mọi tài sản trọng yếu phải có owner |
| Domain/range | Giá trị thuộc tập hoặc khoảng hợp lệ | Mức độ rủi ro chỉ nhận giá trị theo thang đã phê duyệt |
| Format | Giá trị tuân theo định dạng | Mã tài sản theo mẫu định danh thống nhất |
| Referential integrity | Quan hệ tham chiếu hợp lệ | Mọi Control ID phải tham chiếu đến một kiểm soát tồn tại |
| Uniqueness | Không trùng khóa định danh | Mỗi mã nhà cung cấp là duy nhất |
| Cross-field | Các trường liên quan phải logic | Ngày kết thúc không trước ngày bắt đầu |
| Cross-system | Dữ liệu giữa các hệ thống phù hợp | Trạng thái nhân sự và trạng thái tài khoản được đối chiếu |
| Timeliness | Dữ liệu được cập nhật đúng thời hạn | Thay đổi nhân sự được đồng bộ trong SLA nội bộ |
| Reconciliation | Tổng hoặc số lượng khớp giữa nguồn và đích | Tổng giao dịch nguồn khớp tổng dữ liệu sau nạp |
| Integrity verification | Phát hiện thay đổi hoặc hư hỏng | Hash của tệp đối chiếu với giá trị đã ghi nhận đáng tin cậy |

Mỗi quy tắc cần có người hiểu nghiệp vụ và người chịu trách nhiệm kỹ thuật. Chủ sở hữu dữ liệu xác nhận ý nghĩa và ngưỡng; nhóm kỹ thuật triển khai phép kiểm tra; GRC hoặc quản trị dữ liệu theo dõi kết quả theo mô hình tổ chức.

Nếu quy tắc thay đổi, cần lưu phiên bản, lý do, người phê duyệt và ngày hiệu lực. Thay đổi ngưỡng có thể làm thay đổi kết luận chất lượng trong báo cáo, vì vậy cần quản lý như một thay đổi có kiểm soát.

## 8. Kiểm tra chất lượng ở các giai đoạn của vòng đời dữ liệu

Kiểm tra càng gần thời điểm dữ liệu được tạo hoặc thay đổi thì càng dễ xác định nguyên nhân. Tuy nhiên, tổ chức vẫn cần kiểm tra ở các giai đoạn sau vì lỗi có thể phát sinh trong tích hợp, biến đổi hoặc lưu trữ.

| Giai đoạn | Rủi ro chất lượng | Kiểm soát gợi ý |
|---|---|---|
| Tạo dữ liệu | Nhập sai, thiếu hoặc dùng giá trị không hợp lệ | Kiểm tra biểu mẫu, danh mục chuẩn và hướng dẫn |
| Thu thập/ingestion | Mất bản ghi, sai kiểu hoặc sai nguồn | Schema validation, đếm bản ghi và kiểm tra nguồn |
| Truyền dữ liệu | Mất gói, sửa đổi hoặc lặp dữ liệu | Mã hóa kênh, checksum, retry có kiểm soát và định danh giao dịch |
| Biến đổi | Sai logic, làm tròn hoặc ánh xạ nhầm | Kiểm thử pipeline, đối chiếu trước/sau và versioning |
| Lưu trữ | Hư hỏng, sửa đổi trái phép hoặc mất liên kết | Quyền tối thiểu, constraint, backup và audit log |
| Sử dụng | Diễn giải sai hoặc dùng dữ liệu ngoài mục đích | Data catalog, định nghĩa, kiểm soát truy cập và đào tạo |
| Chia sẻ | Sai đối tượng, thiếu trường hoặc sai phiên bản | Data contract, phê duyệt và kiểm tra trước chia sẻ |
| Lưu giữ/xóa | Lưu quá hạn hoặc xóa nhầm | Retention policy, legal hold và xác minh xóa |
| Lưu trữ dài hạn | Mất khả năng đọc hoặc xác minh | Định dạng bền vững, kiểm tra định kỳ và bảo toàn metadata |

Một hệ thống kiểm tra chất lượng tốt không chỉ kiểm tra lúc nạp dữ liệu. Nó cần theo dõi cả quá trình biến đổi và sử dụng để phát hiện dữ liệu trở nên lỗi thời hoặc không còn phù hợp.

## 9. Bảo vệ tính toàn vẹn ở tầng cơ sở dữ liệu

Cơ sở dữ liệu cung cấp nhiều cơ chế giúp bảo đảm tính nhất quán và toàn vẹn ở mức cấu trúc.

### 9.1. Constraint

Các ràng buộc có thể ngăn dữ liệu không hợp lệ được ghi vào:

- Primary key: bảo đảm khóa chính không rỗng và duy nhất.
- Foreign key: bảo đảm quan hệ tham chiếu đến bản ghi tồn tại.
- NOT NULL: ngăn trường bắt buộc bị thiếu.
- UNIQUE: ngăn giá trị trùng trong phạm vi xác định.
- CHECK: kiểm tra điều kiện trên giá trị.
- Data type: giới hạn kiểu dữ liệu được lưu.

Ví dụ SQL minh họa:

~~~sql
CREATE TABLE control_owner (
    owner_id       VARCHAR(40) PRIMARY KEY,
    display_name   VARCHAR(200) NOT NULL,
    email          VARCHAR(320) NOT NULL UNIQUE,
    active         BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE control_record (
    control_id     VARCHAR(40) PRIMARY KEY,
    owner_id       VARCHAR(40) NOT NULL,
    status         VARCHAR(20) NOT NULL,
    review_date    DATE,
    CONSTRAINT fk_control_owner
        FOREIGN KEY (owner_id) REFERENCES control_owner(owner_id),
    CONSTRAINT ck_control_status
        CHECK (status IN ('DRAFT', 'ACTIVE', 'RETIRED'))
);
~~~

Constraint giúp ngăn một số sai lệch cấu trúc nhưng không chứng minh giá trị đúng với thực tế. Một email có thể đúng định dạng và duy nhất nhưng vẫn thuộc về người không còn làm việc. Cần kết hợp quy tắc nghiệp vụ và đối chiếu nguồn.

### 9.2. Giao dịch và tính nhất quán

Giao dịch cơ sở dữ liệu cần được thiết kế để một nhóm thay đổi liên quan được thực hiện đầy đủ hoặc không được áp dụng một phần. Các thuộc tính ACID thường được dùng để mô tả giao dịch:

- Atomicity: các thao tác trong giao dịch cùng thành công hoặc cùng bị hủy.
- Consistency: giao dịch đưa dữ liệu từ trạng thái hợp lệ này sang trạng thái hợp lệ khác theo các ràng buộc.
- Isolation: giao dịch đồng thời không gây ra kết quả sai ngoài mức cô lập được chọn.
- Durability: thay đổi đã xác nhận được duy trì theo cam kết của hệ thống.

ACID không tự bảo đảm logic nghiệp vụ đúng. Một giao dịch có thể hoàn toàn tuân thủ ACID nhưng vẫn ghi sai giá trị do ứng dụng truyền dữ liệu sai.

### 9.3. Audit log và lịch sử thay đổi

Đối với dữ liệu trọng yếu, cần ghi lại ai thay đổi, thay đổi gì, khi nào, từ đâu và theo cơ chế nào. Nhật ký cần được bảo vệ khỏi sửa hoặc xóa trái phép; quyền quản trị nhật ký nên được tách khỏi quyền thay đổi dữ liệu khi phù hợp.

Không phải mọi trường dữ liệu đều cần lưu toàn bộ lịch sử. Phạm vi log cần dựa trên tác động, yêu cầu truy vết, quyền riêng tư, dung lượng và thời hạn lưu giữ.

## 10. Kiểm tra tính toàn vẹn bằng hash và chữ ký

Hash mật mã có thể giúp phát hiện dữ liệu hoặc tệp đã thay đổi so với giá trị tham chiếu. Khi tính hash trên cùng một nội dung bằng cùng thuật toán, thay đổi nội dung thường dẫn đến giá trị hash khác.

Ví dụ, tổ chức có thể tính SHA-256 cho một tệp xuất và lưu giá trị hash trong một hệ thống kiểm soát riêng. Khi cần xác minh, tính lại hash và so sánh với giá trị đã ghi nhận đáng tin cậy.

~~~text
Tệp dữ liệu
    |
    v
Tính SHA-256
    |
    v
Lưu hash trong nơi được bảo vệ
    |
    v
Khi kiểm tra: tính lại hash
    |
    +--> Khớp: nội dung phù hợp với giá trị tham chiếu
    |
    +--> Khác: cần điều tra thay đổi hoặc hư hỏng
~~~

Hash chỉ chứng minh nội dung hiện tại khớp với giá trị tham chiếu đã lưu. Nếu kẻ tấn công có thể sửa cả tệp và giá trị hash, phép so sánh không còn đáng tin cậy. Vì vậy, giá trị tham chiếu cần được bảo vệ bằng quyền truy cập, chữ ký, MAC hoặc lưu trữ tách biệt phù hợp.

Digital signature dùng khóa riêng để ký và khóa công khai tương ứng để xác minh, giúp hỗ trợ kiểm tra tính toàn vẹn và nguồn ký. Message Authentication Code (MAC) dùng bí mật chung để xác thực thông điệp giữa các bên có khóa. Hash thông thường không xác thực nguồn gửi; nó cũng không chứng minh nội dung ban đầu đúng.

Cần chọn cơ chế theo mục tiêu, mô hình tin cậy và vòng đời khóa. Việc quản lý khóa, thu hồi chứng thư, phân quyền ký và bảo vệ thiết bị ký cũng là một phần của kiểm soát toàn vẹn.

## 11. Tính toàn vẹn trong tích hợp và pipeline dữ liệu

Dữ liệu thường đi qua nhiều hệ thống: ứng dụng nguồn, hàng đợi, API, ETL/ELT, kho dữ liệu và báo cáo. Mỗi bước có thể gây mất bản ghi, trùng lặp, thay đổi kiểu hoặc sai logic.

Các kiểm soát thường dùng:

- Định nghĩa schema và version cho dữ liệu trao đổi.
- Xác thực cấu trúc, kiểu, miền và trường bắt buộc.
- Gắn mã giao dịch hoặc mã sự kiện duy nhất.
- Kiểm tra số lượng bản ghi trước và sau truyền.
- Đối chiếu tổng kiểm soát (control totals) hoặc tổng tiền khi phù hợp.
- Thiết kế cơ chế retry không tạo bản ghi trùng ngoài ý muốn.
- Ghi nhận bản ghi lỗi và đưa vào vùng cách ly.
- Lưu lịch sử pipeline, phiên bản mã và tham số chạy.
- Kiểm tra nguồn, thời điểm và kết quả mỗi lần nạp.
- Theo dõi độ trễ và trạng thái hoàn tất.

### Ví dụ đối chiếu dữ liệu

Một hệ thống giao dịch gửi 10.000 bản ghi sang kho dữ liệu. Pipeline cần kiểm tra:

1. Số bản ghi nhận được có phù hợp với số bản ghi nguồn không?
2. Có mã giao dịch bị trùng không?
3. Tổng giá trị giao dịch có khớp theo quy tắc nghiệp vụ không?
4. Có bản ghi bị loại hoặc đưa vào vùng cách ly không?
5. Các bản ghi lỗi có được xử lý và nạp lại đúng cách không?
6. Báo cáo cuối cùng có chỉ rõ thời điểm dữ liệu được cập nhật không?

Đối chiếu tổng số không đủ để chứng minh từng bản ghi chính xác. Có thể cần kết hợp kiểm tra khóa, tổng tiền, phân bố, mẫu và đối chiếu chi tiết theo mức độ rủi ro.

## 12. Data lineage và nguồn gốc dữ liệu

Data lineage (truy vết dữ liệu) mô tả dữ liệu đến từ đâu, được biến đổi như thế nào, đi qua hệ thống nào và được sử dụng ở đâu. Lineage giúp phân tích ảnh hưởng khi nguồn thay đổi hoặc khi phát hiện sai lệch.

Một bản đồ lineage có thể gồm:

- Nguồn tạo dữ liệu.
- Người hoặc hệ thống chịu trách nhiệm.
- Thời điểm và phương thức thu thập.
- Các bước biến đổi, làm sạch và tổng hợp.
- Hệ thống trung gian và đích.
- Quy tắc nghiệp vụ được áp dụng.
- Phiên bản schema, mã pipeline và cấu hình.
- Báo cáo, quyết định hoặc dịch vụ sử dụng dữ liệu.

Ví dụ:

~~~text
HR System
   |
   v
Identity Integration
   |
   v
IAM Account Status
   |
   v
Access Review Dashboard
   |
   v
Control Monitoring / Risk Reporting
~~~

Nếu dữ liệu nhân sự sai hoặc chậm, tổ chức có thể truy vết ảnh hưởng đến trạng thái tài khoản, báo cáo rà soát quyền và chỉ số rủi ro. Không có lineage, việc xác định nguồn gốc sai lệch và phạm vi dữ liệu bị ảnh hưởng sẽ khó hơn.

Lineage cần được duy trì khi hệ thống hoặc pipeline thay đổi. Một sơ đồ cũ không phản ánh luồng dữ liệu thực tế có thể tạo cảm giác kiểm soát sai.

## 13. Quản trị dữ liệu chủ và dữ liệu tham chiếu

Master data là dữ liệu cốt lõi mô tả các thực thể dùng chung như khách hàng, nhân viên, nhà cung cấp, sản phẩm hoặc tài sản. Reference data là các danh mục chuẩn dùng để phân loại hoặc diễn giải dữ liệu như mã quốc gia, loại trạng thái, mức độ rủi ro hoặc đơn vị tiền tệ.

Nếu mỗi hệ thống tự duy trì một phiên bản không đồng bộ, tổ chức có thể tạo ra nhiều mã định danh cho cùng một thực thể hoặc diễn giải khác nhau về cùng trạng thái.

Các thực hành cần có:

- Xác định nguồn có thẩm quyền cho từng miền dữ liệu.
- Định nghĩa khóa định danh và quy tắc ghép bản ghi.
- Quản lý danh mục giá trị được phép.
- Quy định ai được tạo, sửa, hợp nhất hoặc ngừng sử dụng bản ghi.
- Lưu lịch sử thay đổi và ngày hiệu lực.
- Đối chiếu các hệ thống tiêu thụ dữ liệu.
- Xử lý bản ghi trùng và xung đột theo quy tắc được phê duyệt.

Ví dụ, danh mục nhân viên có thể được quản lý tại hệ thống nhân sự; IAM sử dụng thông tin đó để cấp và thu hồi quyền. IAM không nên tự ý thay đổi tình trạng làm việc của nhân viên. Nếu nguồn nhân sự sai, cần chuyển vấn đề đến data owner của miền nhân sự và ghi nhận tác động tới các hệ thống phụ thuộc.

## 14. Phòng ngừa, phát hiện và khắc phục sai lệch

Kiểm soát chất lượng và toàn vẹn có thể được phân thành ba nhóm.

### 14.1. Kiểm soát phòng ngừa

Ngăn dữ liệu sai hoặc thay đổi trái phép trước khi được chấp nhận:

- Biểu mẫu có kiểm tra trường và miền giá trị.
- Constraint tại cơ sở dữ liệu.
- Kiểm soát truy cập theo vai trò và nguyên tắc đặc quyền tối thiểu.
- Phân tách người tạo và người phê duyệt với giao dịch trọng yếu.
- Schema validation và data contract.
- Phê duyệt thay đổi dữ liệu chủ.
- Kiểm tra đầu vào và xác thực nguồn.

### 14.2. Kiểm soát phát hiện

Phát hiện sai lệch sau hoặc trong khi dữ liệu được xử lý:

- Profiling và kiểm tra quy tắc định kỳ.
- Đối chiếu dữ liệu nguồn và đích.
- Phát hiện bản ghi trùng hoặc bất thường.
- Audit log và cảnh báo thay đổi nhạy cảm.
- Kiểm tra hash hoặc chữ ký.
- Theo dõi độ trễ và tỷ lệ lỗi.
- Rà soát mẫu và xác nhận của data owner.

### 14.3. Kiểm soát khắc phục

Đưa dữ liệu và quy trình trở lại trạng thái đáng tin cậy:

- Cách ly bản ghi không đạt.
- Khôi phục từ nguồn có thẩm quyền hoặc bản sao đáng tin cậy.
- Sửa dữ liệu theo quy trình được phê duyệt.
- Tái chạy pipeline sau khi sửa nguyên nhân.
- Thông báo cho hệ thống và người sử dụng bị ảnh hưởng.
- Đánh giá tác động đến quyết định đã dùng dữ liệu sai.
- Cập nhật quy tắc, kiểm soát và đào tạo.

Một chương trình trưởng thành cần kết hợp cả ba nhóm. Chỉ phát hiện mà không khắc phục sẽ tạo hàng đợi lỗi kéo dài; chỉ sửa dữ liệu mà không xử lý nguyên nhân sẽ khiến vấn đề tái diễn.

## 15. Quản lý ngoại lệ và dữ liệu không đạt

Không phải bản ghi lỗi nào cũng có thể tự động loại bỏ. Một số trường hợp cần người có chuyên môn xác minh hoặc cần giữ lại để xử lý sau.

Tổ chức nên xác định:

- Điều kiện đưa dữ liệu vào vùng cách ly (quarantine).
- Người nhận và thời hạn xử lý.
- Quy tắc sửa, loại bỏ hoặc nạp lại.
- Cách bảo toàn dữ liệu gốc và lịch sử.
- Điều kiện cho phép tiếp tục xử lý.
- Cách thông báo đến hệ thống tiêu thụ.
- Cách xử lý dữ liệu không thể sửa hoặc không có nguồn chuẩn.
- Cách ghi nhận ngoại lệ và người phê duyệt.

Ví dụ, một bản ghi tài sản thiếu owner không nên tự động gán cho quản lý hệ thống gần nhất. Bản ghi cần được đánh dấu chưa hoàn chỉnh, giao cho đơn vị có thẩm quyền xác định owner và hạn chế việc sử dụng trong báo cáo yêu cầu trách nhiệm rõ ràng.

Vùng cách ly nên có quyền truy cập hạn chế, thời hạn lưu, mã lý do, nguồn, thời điểm và trạng thái xử lý. Không nên dùng vùng cách ly như nơi lưu dữ liệu lỗi vô thời hạn. Cần có chỉ số về tuổi bản ghi, số lượng lỗi và tỷ lệ tái diễn.

## 16. Đo lường chất lượng dữ liệu

Chỉ số cần gắn với mục tiêu sử dụng và có định nghĩa rõ ràng. Một số công thức minh họa:

~~~text
Completeness =
(Số bản ghi có đủ trường bắt buộc
 / Tổng số bản ghi thuộc phạm vi) x 100%
~~~

~~~text
Validity =
(Số giá trị thỏa mãn quy tắc hợp lệ
 / Tổng số giá trị được kiểm tra) x 100%
~~~

~~~text
Uniqueness =
(Số bản ghi không trùng theo khóa xác định
 / Tổng số bản ghi thuộc phạm vi) x 100%
~~~

~~~text
Reconciliation rate =
(Số bản ghi hoặc tổng kiểm soát khớp theo tiêu chí
 / Tổng số bản ghi hoặc tổng kiểm soát cần đối chiếu) x 100%
~~~

~~~text
Data latency =
Thời điểm dữ liệu sẵn sàng sử dụng
- Thời điểm dữ liệu được tạo hoặc cập nhật tại nguồn
~~~

Cần thống nhất múi giờ, mốc bắt đầu và mốc kết thúc khi tính độ trễ. Với dữ liệu theo sự kiện, có thể đo theo từng bản ghi hoặc phân vị của toàn bộ tập dữ liệu.

~~~text
Error rate =
(Số bản ghi không đạt quy tắc
 / Tổng số bản ghi được kiểm tra) x 100%
~~~

Không nên gộp mọi chiều thành một điểm duy nhất nếu không có trọng số và giải thích. Một bộ dữ liệu có 99,9% đầy đủ nhưng chứa một sai lệch ở trường quyết định quyền truy cập vẫn có thể có rủi ro cao.

## 17. Thiết kế ngưỡng chất lượng và cảnh báo

Ngưỡng cần phản ánh tác động của sai lệch, khả năng phát hiện và nhu cầu sử dụng.

Có thể dùng ba mức:

- Đạt: dữ liệu nằm trong giới hạn đã phê duyệt; tiếp tục sử dụng và theo dõi.
- Cảnh báo: chất lượng suy giảm hoặc có xu hướng tiến gần giới hạn; cần phân tích nguyên nhân và theo dõi tăng cường.
- Không đạt: vi phạm ngưỡng hoặc quy tắc trọng yếu; cần cách ly, hạn chế sử dụng, khắc phục và chuyển cấp.

Ví dụ minh họa cho dữ liệu tài khoản đặc quyền:

| Mức | Điều kiện minh họa | Hành động |
|---|---|---|
| Đạt | 100% tài khoản trong phạm vi có owner và nguồn phê duyệt | Tiếp tục rà soát theo lịch |
| Cảnh báo | Có bản ghi thiếu metadata nhưng chưa có quyền đặc quyền hoạt động | Xác minh và bổ sung trong thời hạn |
| Không đạt | Tài khoản đặc quyền đang hoạt động nhưng không có owner hoặc căn cứ cấp quyền | Hạn chế/thu hồi theo quy trình, điều tra và chuyển cấp |

Ngưỡng thực tế cần do chủ sở hữu dữ liệu, chủ sở hữu rủi ro và vai trò có thẩm quyền xác định. Không nên dùng ngưỡng 100% cho mọi chiều nếu có ngoại lệ hợp lệ, nhưng ngoại lệ phải có căn cứ, người phê duyệt, phạm vi và thời hạn.

## 18. Data contract và trách nhiệm giữa hệ thống

Data contract là thỏa thuận giữa bên cung cấp và bên tiêu thụ dữ liệu về cấu trúc, ngữ nghĩa, chất lượng, thời điểm, quyền sử dụng và cách thông báo thay đổi.

Một data contract có thể xác định:

- Tên dataset, bảng hoặc sự kiện.
- Schema, kiểu và trường bắt buộc.
- Định nghĩa nghiệp vụ của từng trường.
- Khóa và quy tắc duy nhất.
- Tần suất, độ trễ và cửa sổ cập nhật.
- Quy tắc chất lượng và ngưỡng.
- Nguồn dữ liệu và owner.
- Phân loại dữ liệu và quyền truy cập.
- Cách xử lý bản ghi lỗi.
- Phiên bản và thông báo thay đổi.
- Cam kết về tính sẵn sàng và hỗ trợ.
- Bằng chứng và cách giám sát.

Ví dụ, hệ thống nhân sự cung cấp sự kiện thay đổi trạng thái nhân viên cho IAM. Data contract cần xác định mã nhân viên, trạng thái, thời điểm hiệu lực, loại sự kiện, quy tắc duy nhất và thời hạn đồng bộ. Nếu schema thay đổi, hệ thống tiêu thụ cần được thông báo và có thời gian chuyển đổi phù hợp.

Data contract giúp giảm sự phụ thuộc vào hiểu biết ngầm giữa các nhóm. Tuy nhiên, nó không thay thế việc xác định nguồn có thẩm quyền, phân quyền và quản trị thay đổi.

## 19. Vai trò và trách nhiệm quản trị dữ liệu

Chất lượng dữ liệu là trách nhiệm chung nhưng không nên là trách nhiệm không tên. Cần phân định vai trò theo miền dữ liệu và hoạt động.

| Vai trò | Trách nhiệm |
|---|---|
| Data owner | Chịu trách nhiệm về mục đích, định nghĩa, chất lượng và quyền quyết định đối với miền dữ liệu |
| Data steward | Duy trì định nghĩa, quy tắc, metadata, theo dõi lỗi và phối hợp xử lý |
| Data custodian/platform owner | Bảo vệ nền tảng lưu trữ, sao lưu, quyền truy cập và vận hành kỹ thuật |
| Data producer | Tạo hoặc cung cấp dữ liệu theo schema và quy tắc đã thỏa thuận |
| Data consumer | Sử dụng dữ liệu đúng mục đích, báo lỗi và không diễn giải vượt giới hạn |
| Application/system owner | Quản lý hệ thống tạo, xử lý hoặc lưu dữ liệu |
| Security | Thiết kế kiểm soát bảo mật, toàn vẹn, truy cập, log và ứng phó |
| GRC/tuân thủ | Theo dõi nghĩa vụ, rủi ro, bằng chứng và báo cáo |
| Kiểm toán nội bộ | Đánh giá độc lập quản trị, kiểm soát và bằng chứng theo phạm vi |

### RACI minh họa

| Hoạt động | Data owner | Data steward | IT/custodian | Security | Consumer |
|---|---|---|---|---|---|
| Định nghĩa dữ liệu | A | R | C | C | C |
| Xác định quy tắc chất lượng | A | R | C | C | C |
| Triển khai kiểm tra kỹ thuật | C | C | A/R | C | I |
| Phân quyền và bảo vệ toàn vẹn | C | I | R | A/R | I |
| Theo dõi lỗi chất lượng | A | R | R | C | C |
| Phê duyệt sửa dữ liệu trọng yếu | A | R | C | C | I |
| Báo cáo rủi ro dữ liệu | A | R | C | R | I |

RACI phải được điều chỉnh theo mô hình tổ chức. Với dữ liệu trọng yếu, cần xác định rõ người có quyền phê duyệt sửa đổi và người xác minh kết quả. Người vận hành nền tảng không mặc nhiên có quyền quyết định ý nghĩa nghiệp vụ của dữ liệu.

## 20. Tích hợp data quality vào kiến trúc và quy trình phát triển

Chất lượng và toàn vẹn nên được thiết kế ngay từ đầu thay vì chỉ xử lý khi dữ liệu đã vào kho.

Các điểm tích hợp:

- Khi thiết kế: xác định CDE, nguồn chuẩn, schema và quy tắc.
- Khi phát triển: kiểm thử validation, constraint và logic biến đổi.
- Khi tích hợp: kiểm tra data contract, phiên bản và đối chiếu.
- Khi phát hành: xác nhận quy tắc trọng yếu và cơ chế cảnh báo.
- Khi vận hành: profiling định kỳ, theo dõi độ trễ và lỗi.
- Khi thay đổi: đánh giá ảnh hưởng đến consumer, báo cáo và kiểm soát.
- Khi ngừng hệ thống: chuyển giao, lưu giữ và xử lý dữ liệu theo căn cứ.

~~~text
Source
  |
  v
Schema and source validation
  |
  +--> Fail / Quarantine --> Issue queue --> Data owner review
  |
  v
Transformation checks
  |
  v
Reconciliation and integrity checks
  |
  +--> Fail / Quarantine --> Remediation
  |
  v
Publish to consumer
  |
  v
Monitoring, lineage and evidence
~~~

Với dữ liệu có ảnh hưởng lớn, không nên cho phép bản ghi không đạt đi tiếp mà không có quyết định. Tùy trường hợp, hệ thống có thể dừng toàn bộ batch, cách ly bản ghi lỗi hoặc cho phép tiếp tục trong giới hạn có kiểm soát. Lựa chọn cần dựa trên khả năng cô lập, tính toàn vẹn giao dịch và tác động đến người sử dụng.

## 21. Xử lý sự cố về chất lượng hoặc tính toàn vẹn dữ liệu

Một sự cố dữ liệu có thể bắt nguồn từ lỗi ứng dụng, sai cấu hình, thao tác nhầm, tích hợp lỗi, hỏng phương tiện, phần mềm độc hại hoặc truy cập trái phép.

Quy trình xử lý nên gồm:

1. Phát hiện và ghi nhận dấu hiệu sai lệch.
2. Xác định tập dữ liệu, hệ thống, thời gian và người dùng bị ảnh hưởng.
3. Bảo vệ dữ liệu gốc, log và bằng chứng liên quan.
4. Đánh giá mức độ tin cậy của dữ liệu hiện tại.
5. Hạn chế việc sử dụng hoặc lan truyền dữ liệu sai.
6. Xác định nguồn chuẩn hoặc bản sao có thể tin cậy.
7. Khôi phục, sửa hoặc tái tạo dữ liệu theo phê duyệt.
8. Đối chiếu sau khắc phục và xác minh hệ thống tiêu thụ.
9. Đánh giá ảnh hưởng đến quyết định, giao dịch và nghĩa vụ.
10. Phân tích nguyên nhân gốc và cải thiện kiểm soát.

Không nên ghi đè dữ liệu sai ngay khi phát hiện nếu cần bảo toàn bằng chứng hoặc điều tra. Cần xác định cách giữ bản gốc, bản đã sửa, người phê duyệt và thời điểm.

Nếu dữ liệu sai đã được dùng để cấp quyền, phê duyệt giao dịch hoặc báo cáo rủi ro, tổ chức cần đánh giá các quyết định đã bị ảnh hưởng. Khôi phục dữ liệu không tự động đảo ngược hậu quả đã xảy ra.

## 22. Bằng chứng và khả năng kiểm toán

Bằng chứng cần chứng minh yêu cầu chất lượng được xác định, kiểm soát được triển khai và kết quả được theo dõi.

| Nhóm | Ví dụ |
|---|---|
| Định nghĩa và chính sách | Data dictionary, tiêu chuẩn chất lượng, phân loại dữ liệu |
| Phân công | Quyết định data owner, RACI và quyền phê duyệt |
| Quy tắc | Danh mục rule, phiên bản, ngưỡng và test case |
| Profiling | Báo cáo tỷ lệ thiếu, trùng, sai miền và độ trễ |
| Vận hành | Log pipeline, kết quả validation, reconciliation và ticket |
| Toàn vẹn | Audit log, hash, chữ ký, báo cáo kiểm tra và kiểm soát khóa |
| Khắc phục | Yêu cầu sửa, phê duyệt, dữ liệu trước/sau và kết quả xác minh |
| Giám sát | Dashboard, cảnh báo, KPI/KRI/KCI và báo cáo xu hướng |
| Thay đổi | Phiên bản schema, phê duyệt thay đổi và thông báo consumer |
| Sự cố | Incident record, phạm vi ảnh hưởng, quyết định và bài học |

Bằng chứng cần có nguồn, thời điểm, phạm vi, người tạo hoặc xác nhận và khả năng truy xuất. Cần bảo vệ dữ liệu nhạy cảm trong hồ sơ, áp dụng quyền tối thiểu và thời hạn lưu giữ phù hợp.

Một ảnh chụp dashboard tại một thời điểm có thể minh họa trạng thái, nhưng không tự chứng minh chất lượng duy trì xuyên suốt một kỳ. Với kiểm soát định kỳ, cần lưu lịch sử kết quả và xử lý sai lệch.

## 23. Quản lý nhà cung cấp và dữ liệu bên thứ ba

Khi nhà cung cấp tạo, lưu trữ hoặc biến đổi dữ liệu, tổ chức cần xác định trách nhiệm chất lượng và toàn vẹn trong hợp đồng và hoạt động giám sát.

Các nội dung cần làm rõ:

- Nguồn và quyền sở hữu dữ liệu.
- Schema, định nghĩa và quy tắc chất lượng.
- Tần suất cập nhật và mức độ trễ chấp nhận.
- Cơ chế thông báo khi dữ liệu thiếu hoặc sai.
- Kiểm soát truy cập và lịch sử thay đổi.
- Quyền yêu cầu bằng chứng và kiểm tra.
- Sao lưu, khôi phục và xử lý dữ liệu bị hỏng.
- Nhà thầu phụ và luồng dữ liệu tiếp theo.
- Định dạng xuất dữ liệu và khả năng chuyển đổi.
- Nghĩa vụ lưu giữ, hoàn trả và xóa khi kết thúc.

Báo cáo chứng nhận hoặc assurance của nhà cung cấp có thể là một nguồn bằng chứng, nhưng cần kiểm tra phạm vi, kỳ và kiểm soát thực tế liên quan. Tổ chức vẫn cần xác minh dữ liệu nhận được có đáp ứng yêu cầu của mình hay không.

## 24. Ví dụ thực hành: Chất lượng dữ liệu nhân sự phục vụ thu hồi quyền

Một tổ chức sử dụng hệ thống nhân sự làm nguồn thông tin nhân viên và IAM để cấp quyền truy cập. Khi nhân viên nghỉ việc hoặc chuyển bộ phận, hệ thống nhân sự phát sự kiện để IAM cập nhật tài khoản và quyền.

### 24.1. Rủi ro

Nếu dữ liệu nhân sự thiếu mã định danh, trạng thái không cập nhật, thời điểm hiệu lực sai hoặc sự kiện bị mất, IAM có thể không thu hồi quyền đúng lúc. Hậu quả có thể là tài khoản không còn hợp lệ vẫn truy cập hệ thống, hoặc nhân viên hợp lệ bị khóa nhầm.

### 24.2. Yêu cầu chất lượng

| Trường dữ liệu | Yêu cầu |
|---|---|
| Employee ID | Bắt buộc, duy nhất và ổn định |
| Employment status | Thuộc danh mục trạng thái được phê duyệt |
| Effective date | Có giá trị hợp lệ và không mâu thuẫn với lịch sử |
| Department | Tham chiếu đến danh mục đơn vị hiện hành |
| Manager ID | Tham chiếu đến nhân viên/quản lý hợp lệ khi yêu cầu |
| Event ID | Duy nhất để phát hiện sự kiện lặp |
| Updated timestamp | Có nguồn thời gian và múi giờ thống nhất |

### 24.3. Kiểm soát

- Kiểm tra schema và trường bắt buộc khi nhận sự kiện.
- Đối chiếu Employee ID với nguồn nhân sự.
- Theo dõi độ trễ từ thời điểm hiệu lực đến khi IAM cập nhật.
- Dùng Event ID để phát hiện sự kiện trùng.
- Cách ly sự kiện thiếu hoặc sai dữ liệu.
- Cảnh báo khi không đồng bộ trong ngưỡng đã phê duyệt.
- Lưu nhật ký nhận, xử lý, lỗi và xác nhận.
- Rà soát mẫu trạng thái nhân sự với trạng thái tài khoản.

### 24.4. Chỉ số

- Tỷ lệ sự kiện có đủ trường bắt buộc.
- Tỷ lệ Employee ID hợp lệ.
- Tỷ lệ sự kiện được xử lý đúng hạn.
- Số sự kiện bị cách ly quá hạn.
- Số tài khoản không khớp trạng thái nhân sự.
- Tỷ lệ sự kiện trùng hoặc bị mất.
- Thời gian trung vị và phân vị cao của độ trễ đồng bộ.

### 24.5. Xử lý sai lệch

Nếu một nhân viên đã nghỉ nhưng tài khoản vẫn hoạt động, tổ chức cần xác minh nguồn, thời điểm hiệu lực và trạng thái tài khoản; hạn chế hoặc thu hồi quyền theo quy trình; kiểm tra nhật ký truy cập trong khoảng thời gian bị ảnh hưởng; sửa luồng đồng bộ và xác minh lại. Không nên chỉ sửa một bản ghi mà bỏ qua việc xác định có các tài khoản khác bị ảnh hưởng hay không.

## 25. Ví dụ thực hành: Toàn vẹn dữ liệu giao dịch trong pipeline

Một nền tảng thương mại điện tử nhận giao dịch từ nhiều dịch vụ và tổng hợp vào kho dữ liệu để lập báo cáo doanh thu. Pipeline có thể tạo sai lệch nếu mất sự kiện, nạp trùng, ánh xạ sai tiền tệ hoặc biến đổi giá trị không đúng.

Các kiểm soát cần xem xét:

- Mã giao dịch duy nhất và quy tắc idempotency.
- Schema có phiên bản và kiểm tra kiểu.
- Đối chiếu số lượng bản ghi giữa nguồn và đích.
- Đối chiếu tổng giá trị theo tiền tệ và kỳ.
- Kiểm tra bản ghi thiếu khóa hoặc tham chiếu không hợp lệ.
- Lưu phiên bản mã pipeline và tham số chạy.
- Cách ly bản ghi lỗi, không âm thầm bỏ qua.
- Kiểm tra lại sau khi nạp bù hoặc chạy lại.
- Ghi nhận thời điểm dữ liệu sẵn sàng cho báo cáo.

Ví dụ, nguồn có 50.000 giao dịch nhưng kho dữ liệu chỉ có 49.970 bản ghi. Nhóm cần xác định 30 bản ghi thiếu do lỗi truyền, bị loại theo quy tắc hay chưa đến thời điểm nạp. Nếu chạy lại pipeline, cần bảo đảm không tạo bản ghi trùng. Sau khi xử lý, cần đối chiếu lại số lượng và tổng giá trị, kiểm tra mẫu và cập nhật báo cáo bị ảnh hưởng.

## 26. Những sai lầm thường gặp

- Chỉ đo độ đầy đủ. Dữ liệu đủ trường vẫn có thể sai, cũ, trùng hoặc không nhất quán.
- Đồng nhất hợp lệ định dạng với chính xác thực tế. Giá trị có thể đúng kiểu nhưng sai nguồn hoặc sai nghiệp vụ.
- Không xác định nguồn có thẩm quyền. Nhiều hệ thống có thể giữ giá trị khác nhau; cần biết nguồn nào được dùng để xác minh và sửa.
- Tự động sửa dữ liệu mà không có quy tắc. Có thể làm mất thông tin gốc hoặc tạo sai lệch mới. Cần phê duyệt và lưu lịch sử.
- Chỉ kiểm tra khi nạp dữ liệu. Lỗi có thể phát sinh trong biến đổi, lưu trữ, chia sẻ và sử dụng.
- Dùng hash như bằng chứng rằng dữ liệu đúng. Hash chỉ hỗ trợ phát hiện thay đổi so với giá trị tham chiếu; nó không chứng minh nội dung ban đầu chính xác hoặc nguồn gửi hợp lệ.
- Không quản lý thay đổi schema. Consumer có thể diễn giải sai hoặc bỏ trường khi nguồn thay đổi.
- Bỏ qua dữ liệu lỗi trong pipeline. Cần cách ly, theo dõi và xử lý; không âm thầm loại bỏ bản ghi.
- Gộp mọi chiều thành một điểm số. Điểm tổng có thể che giấu một sai lệch trọng yếu.
- Không đánh giá ảnh hưởng đến quyết định đã dùng dữ liệu sai. Sửa dữ liệu hiện tại chưa xử lý hậu quả trong quá khứ.
- Không có owner cho quy tắc chất lượng. Quy tắc sẽ khó được cập nhật và ngoại lệ dễ tồn tại không kiểm soát.

## 27. Bài tập tình huống

Một công ty quản lý tài sản CNTT sử dụng dữ liệu từ ba nguồn: hệ thống mua sắm, nền tảng quản lý cấu hình và công cụ quản lý danh tính. Báo cáo rủi ro cho thấy:

- 8% tài sản không có owner.
- Một số thiết bị xuất hiện hai lần với mã khác nhau.
- Trạng thái hệ điều hành trong kho tài sản chậm cập nhật.
- Một số tài sản đã ngừng sử dụng vẫn được ghi nhận là đang hoạt động.
- Dashboard rủi ro dùng dữ liệu tổng hợp nhưng không có lineage rõ ràng.

### Nhiệm vụ

1. Xác định dữ liệu trọng yếu và các quy trình phụ thuộc.
2. Phân loại các vấn đề theo chiều chất lượng.
3. Đề xuất nguồn có thẩm quyền cho từng trường dữ liệu.
4. Viết ít nhất năm quy tắc chất lượng có thể kiểm tra.
5. Đề xuất chỉ số, ngưỡng và cơ chế cảnh báo.
6. Phân công data owner, steward, custodian và consumer.
7. Đề xuất cách xử lý bản ghi trùng, thiếu owner và lỗi thời.
8. Xác định bằng chứng cần lưu để chứng minh kết quả khắc phục.
9. Đánh giá ảnh hưởng của dữ liệu sai đến risk register và quyết định quản lý.

### Gợi ý phân tích

Tài sản CNTT là dữ liệu trọng yếu vì nó hỗ trợ quản lý lỗ hổng, phân bổ trách nhiệm, đánh giá tác động và ưu tiên kiểm soát. Các vấn đề gồm: thiếu owner là thiếu completeness; mã thiết bị trùng là vấn đề uniqueness; trạng thái hệ điều hành chậm là timeliness; tài sản đã ngừng sử dụng nhưng còn active có thể là accuracy và consistency; thiếu lineage là vấn đề traceability.

Nguồn có thẩm quyền có thể khác nhau theo trường. Hệ thống mua sắm có thể là nguồn về hợp đồng và ngày mua; CMDB có thể là nguồn về cấu hình và trạng thái kỹ thuật; IAM có thể là nguồn về danh tính và quyền. Không nên chọn một hệ thống làm nguồn chuẩn cho mọi thuộc tính nếu nó không có trách nhiệm tạo dữ liệu đó.

Quy tắc có thể gồm: mọi tài sản trọng yếu phải có owner; mã định danh thiết bị duy nhất theo phạm vi; trạng thái tài sản phải thuộc danh mục cho phép; ngày cập nhật cấu hình không vượt ngưỡng; mọi bản ghi dashboard phải truy ngược được nguồn và thời điểm; tài sản đã nghỉ sử dụng không được tính vào tập đang hoạt động nếu không có ngoại lệ.

Bản ghi trùng cần được đối chiếu bằng thuộc tính đáng tin cậy trước khi hợp nhất. Owner thiếu cần được giao cho đơn vị có thẩm quyền xác nhận. Dữ liệu lỗi thời cần được đồng bộ hoặc đánh dấu độ tin cậy thấp. Sau khắc phục, cần kiểm tra lại báo cáo và đánh giá liệu quyết định rủi ro trước đó có cần điều chỉnh.

## 28. Tự kiểm tra kiến thức

**Câu 1.** Data quality được đánh giá theo nguyên tắc nào?

- A. Mọi bộ dữ liệu phải có cùng một ngưỡng chất lượng.
- B. Dữ liệu phải phù hợp với mục đích sử dụng và yêu cầu đã xác định.
- C. Chỉ cần dữ liệu không rỗng.
- D. Chỉ cần hệ thống có sao lưu.

Đáp án: **B**. Chất lượng phụ thuộc mục đích, bối cảnh, người dùng và mức độ rủi ro.

**Câu 2.** Một trường dữ liệu đúng định dạng nhưng sai với hồ sơ nguồn phản ánh vấn đề gì?

Đáp án gợi ý: Giá trị hợp lệ về định dạng nhưng không chính xác về thực tế. Cần phân biệt validity với accuracy.

**Câu 3.** Hash có chứng minh dữ liệu ban đầu là đúng không?

Đáp án: **Không**. Hash hỗ trợ phát hiện thay đổi so với giá trị tham chiếu đáng tin cậy; nó không xác nhận nội dung ban đầu đúng hoặc nguồn tạo dữ liệu hợp lệ.

**Câu 4.** Vì sao cần xác định nguồn có thẩm quyền cho từng trường dữ liệu?

Đáp án gợi ý: Để biết căn cứ xác minh và nơi yêu cầu sửa khi các hệ thống không nhất quán; tránh nhiều nhóm tự sửa cùng một dữ liệu theo các giá trị khác nhau.

**Câu 5.** Data profiling có tự động sửa dữ liệu không?

Đáp án: **Không**. Profiling khảo sát và phát hiện mẫu, thiếu sót hoặc bất thường. Sửa dữ liệu cần quy tắc, nguồn chuẩn, người phê duyệt và lịch sử.

**Câu 6.** Vì sao cần theo dõi cả dữ liệu trong pipeline sau khi nạp?

Đáp án gợi ý: Vì dữ liệu có thể bị mất, trùng, biến đổi sai hoặc lỗi thời trong quá trình truyền, biến đổi và sử dụng.

**Câu 7.** Khi phát hiện dữ liệu sai đã được dùng trong quyết định cấp quyền, cần làm gì?

Đáp án gợi ý: Sửa hoặc khôi phục dữ liệu theo quy trình, xác định phạm vi và thời gian ảnh hưởng, rà soát các quyết định/quyền đã cấp, xử lý rủi ro phát sinh và lưu bằng chứng.

---

Quản trị data quality và integrity giúp tổ chức dựa vào dữ liệu đáng tin cậy khi vận hành, đánh giá rủi ro và chứng minh việc thực hiện kiểm soát. Khi dữ liệu trọng yếu có nguồn chuẩn, yêu cầu chất lượng, quy tắc kiểm tra, chủ sở hữu, kiểm soát toàn vẹn, lineage và quy trình khắc phục, tổ chức có thể phát hiện sai lệch sớm, giới hạn tác động và duy trì khả năng giải trình trong suốt vòng đời dữ liệu.
