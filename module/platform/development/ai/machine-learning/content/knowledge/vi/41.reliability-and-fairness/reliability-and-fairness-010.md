# Bảo vệ dữ liệu nhạy cảm và kiểm soát truy cập đặc trưng

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Mỗi bước đều có thể sử dụng dữ liệu cá nhân, dữ liệu nhạy cảm hoặc thông tin nội bộ. Nếu dữ liệu được thu thập đúng nhưng cấp quyền quá rộng, lưu log không an toàn hoặc đưa nhầm trường nhạy cảm vào feature store, rủi ro vẫn xuất hiện trong toàn bộ vòng đời mô hình.

Bảo vệ dữ liệu trong hệ thống học máy không chỉ là ẩn tên người dùng. Cần biết dữ liệu nào nhạy cảm, vì sao pipeline cần dữ liệu đó, ai hoặc dịch vụ nào được phép truy cập, feature nào được phép dùng cho từng mục đích, và cách thu hồi quyền khi mục đích kết thúc. Đồng thời, một số thuộc tính nhạy cảm có thể cần thiết cho kiểm toán công bằng; vì vậy phải tách mục đích đánh giá khỏi quyền sử dụng feature trong dự đoán.

Bài học này trình bày phân loại dữ liệu, tối thiểu hóa, giả danh hóa, mã hóa, RBAC/ABAC, kiểm soát truy cập theo cột/hàng, quản trị feature ở offline và online store, audit log, vòng đời dữ liệu và rủi ro từ model artifact. Ta cũng thực hành một số mẫu kiểm soát trong SQL và Python.

Sau bài học, bạn có thể:

1. Phân biệt định danh trực tiếp, quasi-identifier, dữ liệu cá nhân nhạy cảm và dữ liệu nghiệp vụ mật.
2. Lập danh mục dữ liệu và phân loại feature theo mục đích sử dụng.
3. Áp dụng data minimization, purpose limitation và retention policy.
4. Phân biệt masking, hashing, tokenization, pseudonymization và anonymization.
5. Thiết kế quyền truy cập theo nguyên tắc least privilege với RBAC và ABAC.
6. Kiểm soát quyền đọc theo bảng, hàng, cột và môi trường.
7. Bảo vệ feature trong offline store, online store, pipeline huấn luyện và inference.
8. Ghi audit log hữu ích mà không làm lộ dữ liệu nhạy cảm.
9. Tách dữ liệu dùng cho fairness audit khỏi feature được phép đưa vào mô hình.
10. Xây dựng quy trình cấp quyền, rà soát, thu hồi và xử lý sự cố.

## 1. Vì sao dữ liệu nhạy cảm cần được bảo vệ xuyên suốt ML?

### 1.1. Rủi ro không chỉ nằm ở bảng dữ liệu gốc

Một pipeline ML thường tạo ra nhiều bản sao và biến thể:

- Dữ liệu nguồn trong hệ thống giao dịch.
- Bảng đã làm sạch và bảng feature.
- Snapshot dùng huấn luyện và validation.
- Offline feature store và online feature store.
- Cache, log, file tạm và notebook.
- Model artifact, báo cáo, dashboard và prediction log.
- Bản sao lưu, môi trường thử nghiệm và dữ liệu chia sẻ cho đối tác.

Nếu chỉ bảo vệ database nguồn mà bỏ qua các bản sao, dữ liệu nhạy cảm vẫn có thể bị truy cập qua notebook, bucket, feature store hoặc log. Quyền truy cập phải theo dữ liệu trong toàn bộ vòng đời, kể cả dữ liệu dẫn xuất và artifact có thể tiết lộ thông tin.

### 1.2. Học máy làm tăng bề mặt truy cập

Nhiều vai trò cần dữ liệu cho các mục đích khác nhau:

- Data engineer cần đọc nguồn để xây dựng pipeline.
- Data scientist cần tập dữ liệu phù hợp để thử nghiệm.
- Training service cần đọc feature đã được duyệt.
- Inference service cần một tập feature nhỏ để dự đoán.
- Auditor cần dữ liệu và kết quả phù hợp để kiểm tra fairness.
- Vận hành cần metric và log để xử lý sự cố.

Không phải vai trò nào cũng cần đọc toàn bộ dữ liệu. Nếu cấp quyền rộng cho thuận tiện, một notebook hoặc service bị xâm nhập có thể làm lộ nhiều thông tin hơn mức cần thiết.

### 1.3. Bảo vệ dữ liệu và chất lượng mô hình liên quan với nhau

Kiểm soát truy cập đúng giúp:

- Giảm nguy cơ rò rỉ dữ liệu và sử dụng sai mục đích.
- Hạn chế feature không được phê duyệt đi vào mô hình.
- Giữ nguồn dữ liệu và lineage rõ ràng.
- Tạo khả năng tái lập và kiểm toán.
- Phân tách dữ liệu huấn luyện, inference và fairness evaluation.

Bảo mật không thay thế chất lượng dữ liệu, nhưng là một điều kiện để dữ liệu được dùng đúng cách.

## 2. Phân loại dữ liệu trước khi cấp quyền

### 2.1. Định danh trực tiếp

Định danh trực tiếp là trường có thể nhận diện một cá nhân hoặc tài khoản ngay lập tức, ví dụ:

- Họ tên đầy đủ.
- Số điện thoại hoặc địa chỉ email.
- Số định danh do cơ quan hoặc tổ chức cấp.
- Địa chỉ nhà chi tiết.
- Mã khách hàng nếu có thể tra cứu ngược trực tiếp trong hệ thống nghiệp vụ.

Định danh trực tiếp thường không cần xuất hiện trong bảng feature huấn luyện. Nếu cần liên kết bản ghi, hãy cân nhắc dùng một khóa giả danh riêng và giữ bảng ánh xạ trong vùng kiểm soát chặt.

### 2.2. Quasi-identifier

Quasi-identifier là tổ hợp thuộc tính không nhất thiết nhận diện trực tiếp khi đứng riêng nhưng có thể nhận diện khi kết hợp với dữ liệu khác:

- Ngày sinh hoặc nhóm tuổi chi tiết.
- Mã bưu chính hoặc khu vực nhỏ.
- Nghề nghiệp hiếm.
- Thời điểm giao dịch chính xác.
- Tổ hợp địa điểm và lịch sử hoạt động.

Xóa tên không đồng nghĩa dữ liệu đã ẩn danh. Một tập dữ liệu vẫn có thể tái nhận diện khi kết hợp với nguồn bên ngoài.

### 2.3. Dữ liệu cá nhân nhạy cảm

Dữ liệu nhạy cảm là loại thông tin cần mức bảo vệ cao hơn theo chính sách tổ chức và quy định áp dụng. Tùy bối cảnh, có thể bao gồm dữ liệu về sức khỏe, sinh trắc học, tài chính cá nhân, đời sống riêng tư hoặc các thuộc tính được pháp luật xếp vào nhóm nhạy cảm.

Danh mục chính xác cần được xác định theo quy định hiện hành, mục đích xử lý và chính sách của tổ chức. Không tự suy đoán rằng một trường không nhạy cảm chỉ vì nó không có tên trong ví dụ.

### 2.4. Dữ liệu nghiệp vụ mật

Không phải dữ liệu nhạy cảm nào cũng là dữ liệu cá nhân. Hệ thống ML còn có thể xử lý:

- Giá vốn, biên lợi nhuận và chiến lược giá.
- Bí mật kinh doanh và kế hoạch sản phẩm.
- Quy tắc phát hiện gian lận.
- Thông tin đối tác và hợp đồng.
- Mã nguồn, cấu hình và thông tin vận hành.

Các trường này vẫn cần phân loại và kiểm soát truy cập theo mức độ ảnh hưởng nếu bị lộ.

### 2.5. Dữ liệu dẫn xuất cũng cần phân loại

Feature được tạo từ nhiều nguồn có thể tiết lộ thông tin nhạy cảm dù tên feature không nói rõ điều đó. Ví dụ:

- Một embedding có thể mã hóa thông tin về người hoặc tài liệu nguồn.
- Một nhóm vị trí rất nhỏ có thể làm lộ địa chỉ.
- Một biến tổng hợp có thể suy ra trạng thái sức khỏe.
- Một feature hành vi có thể tiết lộ thuộc tính riêng tư.

Không mặc định feature dẫn xuất là vô hại. Phân loại dựa trên khả năng tiết lộ và mục đích sử dụng thực tế.

## 3. Lập danh mục dữ liệu và feature

### 3.1. Data inventory

Mỗi nguồn dữ liệu nên có hồ sơ:

| Trường | Nội dung cần ghi |
|---|---|
| data_id | Mã nguồn hoặc bảng |
| owner | Đơn vị chịu trách nhiệm |
| description | Nội dung và ý nghĩa |
| classification | Mức phân loại |
| purpose | Mục đích được phê duyệt |
| legal/policy basis | Cơ sở xử lý theo quy định và chính sách |
| source | Hệ thống nguồn |
| retention | Thời hạn lưu và quy tắc xóa |
| access_roles | Vai trò được phép truy cập |
| lineage | Nguồn và các bước biến đổi |

Data inventory giúp trả lời dữ liệu đến từ đâu, ai chịu trách nhiệm và vì sao một pipeline được phép sử dụng.

### 3.2. Feature registry

Mỗi feature nên có metadata riêng:

- Tên và định nghĩa chính xác.
- Nguồn và lineage.
- Công thức biến đổi.
- Đơn vị, kiểu dữ liệu và miền giá trị.
- Thời điểm feature có sẵn.
- Mức phân loại dữ liệu.
- Mục đích sử dụng được phép.
- Nhóm model hoặc service được phép đọc.
- Chủ sở hữu và người phê duyệt.
- Phiên bản và trạng thái (draft, approved, deprecated).

Feature registry không chỉ là từ điển dữ liệu. Nó là nơi công bố feature nào được phép sử dụng trong một ngữ cảnh cụ thể.

### 3.3. Phân loại theo mục đích

Cùng một thuộc tính có thể được xử lý khác nhau theo mục đích:

- Feature phục vụ dự đoán.
- Thuộc tính chỉ dùng để kiểm toán fairness.
- Thuộc tính dùng cho phân tích tổng hợp.
- Thuộc tính chỉ được dùng để hỗ trợ xử lý yêu cầu của chủ thể dữ liệu.

Ví dụ, một thuộc tính nhạy cảm có thể được giữ trong vùng đánh giá hạn chế để đo chênh lệch hiệu năng giữa các nhóm, nhưng không được đưa vào feature vector của inference service nếu chính sách không cho phép.

### 3.4. Data flow và trust boundary

Vẽ luồng dữ liệu từ nguồn đến nơi sử dụng:

```text
Nguồn nghiệp vụ
      |
      v
Vùng ingest có kiểm soát
      |
      v
Làm sạch / phân loại / giả danh hóa
      |
      +----------------------+
      |                      |
      v                      v
Feature store            Vùng fairness audit
được phê duyệt            quyền hạn chế
      |                      |
      v                      v
Training / inference     Báo cáo tổng hợp
      |
      v
Model artifact
      |
      v
Serving có kiểm soát
```

Mỗi mũi tên là một ranh giới cần xác định: ai gọi, danh tính service nào, giao thức nào, dữ liệu nào được truyền và sự kiện nào được ghi log.

## 4. Nguyên tắc tối thiểu hóa và giới hạn mục đích

### 4.1. Data minimization

Chỉ thu thập và xử lý trường thực sự cần cho mục tiêu đã xác định. Trước khi thêm một feature, hãy hỏi:

1. Feature có cải thiện mục tiêu hợp lệ đã định nghĩa không?
2. Có thể dùng feature ít nhạy cảm hơn hoặc dữ liệu tổng hợp không?
3. Có cần giá trị chi tiết hay chỉ cần nhóm/khoảng?
4. Có thể tính feature trong môi trường kiểm soát rồi chỉ chuyển kết quả cần thiết không?
5. Có cần giữ feature sau khi hoàn thành mục đích không?

Feature không dùng hoặc không chứng minh được nhu cầu nên bị loại khỏi dataset và quyền truy cập.

### 4.2. Purpose limitation

Quyền đọc dữ liệu không đồng nghĩa quyền dùng dữ liệu cho mọi mục đích. Dữ liệu được thu thập cho một quy trình có thể không được tự động tái sử dụng cho một mô hình hoặc sản phẩm khác.

Mỗi experiment và production model cần gắn với mục đích được phê duyệt. Khi mục đích thay đổi, cần đánh giá lại cơ sở xử lý, phạm vi dữ liệu, thông báo, quyền truy cập và thời hạn lưu theo chính sách áp dụng.

### 4.3. Tách môi trường

Nên tách:

- Development: dữ liệu tổng hợp hoặc đã giảm định danh khi có thể.
- Training: snapshot và feature được phê duyệt.
- Validation/test: quyền hạn chế và quy tắc không dùng để phát triển tùy tiện.
- Production inference: chỉ đọc feature cần cho dự đoán.
- Audit: quyền truy cập riêng cho kiểm toán và phân tích.

Không sao chép dữ liệu production nhạy cảm sang laptop hoặc notebook cá nhân chỉ để thử nghiệm nhanh.

### 4.4. Retention và xóa

Định nghĩa thời hạn lưu cho:

- Dữ liệu nguồn và bản sao.
- Snapshot train/validation/test.
- Feature store.
- Log và prediction records.
- Model artifact và checkpoint.
- Bản sao lưu.

Khi hết mục đích hoặc đến hạn, áp dụng quy trình xóa hoặc xử lý tiếp theo theo policy. Cần tính đến bản sao, cache, index, backup và dữ liệu dẫn xuất; xóa một bảng nguồn chưa chắc đã xóa hết mọi bản sao.

### 4.5. Tái sử dụng dữ liệu đã được phê duyệt

Trước khi tái sử dụng dataset cũ, kiểm tra:

- Mục đích mới có tương thích không?
- Thời hạn lưu còn hiệu lực không?
- Phạm vi feature có thay đổi không?
- Quyền truy cập có bao phủ người và service mới không?
- Có cần loại bỏ hoặc làm mới trường nhạy cảm không?

Không coi việc dữ liệu đã tồn tại trong data lake là sự cho phép mặc định để dùng cho bất kỳ mô hình nào.

## 5. Các kỹ thuật giảm lộ dữ liệu

### 5.1. Masking

Masking che một phần giá trị để hiển thị hoặc chia sẻ có giới hạn, ví dụ chỉ hiển thị vài ký tự cuối của số điện thoại. Masking hữu ích cho màn hình vận hành, nhưng không nhất thiết bảo vệ dữ liệu trong storage hoặc ngăn tái nhận diện.

### 5.2. Hashing

Hashing biến đầu vào thành digest. Hash thông thường không thể đảo ngược trực tiếp, nhưng hash của giá trị có miền nhỏ hoặc dễ đoán có thể bị dò bằng dictionary hoặc brute force.

Vì vậy:

- Không dùng hash không khóa của email/số điện thoại làm biện pháp bảo vệ duy nhất.
- Không xem hash là ẩn danh tuyệt đối.
- Nếu cần tạo mã ổn định để liên kết, cân nhắc HMAC với khóa bí mật được quản lý riêng.

### 5.3. Pseudonymization và tokenization

**Pseudonymization (giả danh hóa)** thay định danh trực tiếp bằng mã giả. Bảng ánh xạ vẫn tồn tại ở một vùng riêng nên dữ liệu có thể được liên kết lại bởi bên có quyền.

**Tokenization** thay giá trị bằng token được quản lý bởi một dịch vụ hoặc vault. Dịch vụ giữ ánh xạ token–giá trị gốc và kiểm soát thao tác detokenize.

Hai kỹ thuật giảm việc định danh trực tiếp xuất hiện trong pipeline, nhưng dữ liệu vẫn có thể là dữ liệu cá nhân nếu có khả năng liên kết lại.

### 5.4. Anonymization

Anonymization hướng đến việc làm cho cá nhân không thể được nhận diện bằng các phương tiện hợp lý trong bối cảnh sử dụng. Đây là yêu cầu khó hơn xóa tên hoặc thay ID.

Tổ hợp quasi-identifier, dữ liệu hiếm, thông tin thời gian và nguồn ngoài có thể khiến dữ liệu tưởng đã ẩn danh vẫn bị tái nhận diện. Cần đánh giá rủi ro trên toàn bộ bản phát hành và bối cảnh, không chỉ từng cột.

### 5.5. Aggregation và generalization

Có thể giảm độ chi tiết bằng cách:

- Gộp tuổi thành nhóm.
- Gộp địa điểm thành vùng lớn hơn.
- Tổng hợp theo tuần thay vì timestamp chính xác.
- Chỉ chia sẻ số liệu nhóm có support đủ lớn.

Aggregation/generalization có thể giảm rủi ro nhưng không tự bảo đảm riêng tư. Nhóm nhỏ, nhiều lần truy vấn hoặc phép trừ giữa các báo cáo vẫn có thể làm lộ thông tin.

### 5.6. Differential privacy

Differential privacy (DP) là một khung bảo vệ riêng tư định lượng, thường thêm nhiễu được kiểm soát vào kết quả thống kê hoặc quy trình huấn luyện để giới hạn ảnh hưởng của một cá nhân lên đầu ra.

DP cần:

- Định nghĩa đơn vị bảo vệ (ví dụ cá nhân hay bản ghi).
- Chọn cơ chế và ngân sách riêng tư như epsilon/delta.
- Theo dõi composition khi chạy nhiều truy vấn hoặc nhiều lần huấn luyện.
- Kiểm tra utility sau khi thêm nhiễu.

Không thể gọi một quy trình là differential privacy chỉ vì nó thêm random noise. Phải có cơ chế, giả định và accounting phù hợp.

### 5.7. Mã hóa

Mã hóa bảo vệ dữ liệu khi lưu trữ (at rest) và khi truyền (in transit). Cần:

- Quản lý khóa riêng khỏi dữ liệu được mã hóa.
- Hạn chế ai có thể giải mã.
- Luân chuyển và thu hồi khóa.
- Không ghi khóa hoặc plaintext vào log.
- Kiểm soát bản sao và backup.

Mã hóa không ngăn người dùng có quyền hợp lệ đọc dữ liệu plaintext; do đó vẫn cần authorization và audit.

## 6. Kiểm soát truy cập: authentication và authorization

### 6.1. Authentication

Authentication xác minh danh tính: người dùng hoặc service là ai. Có thể dùng SSO, MFA, workload identity, certificate hoặc cơ chế xác thực do nền tảng hỗ trợ.

### 6.2. Authorization

Authorization quyết định danh tính đó được phép làm gì trên tài nguyên nào, với điều kiện nào. Ví dụ:

- Đọc một bảng feature đã được phê duyệt.
- Đọc một số cột nhưng không đọc định danh.
- Chỉ truy cập hàng thuộc tenant được giao.
- Chỉ chạy inference, không tải dữ liệu huấn luyện.
- Chỉ truy cập trong môi trường và thời gian được phê duyệt.

Xác thực thành công không đồng nghĩa được quyền truy cập mọi dữ liệu.

### 6.3. Least privilege

Nguyên tắc least privilege cấp quyền nhỏ nhất đủ để hoàn thành nhiệm vụ:

- Chỉ cấp đúng bảng, cột, hàng và thao tác cần thiết.
- Ưu tiên quyền tạm thời có thời hạn.
- Tách quyền đọc, ghi, quản trị và giải mã.
- Không dùng tài khoản cá nhân làm service account.
- Không dùng chung credential giữa nhiều pipeline.
- Rà soát và thu hồi quyền khi vai trò hoặc mục đích thay đổi.

### 6.4. RBAC

Role-Based Access Control gán quyền cho vai trò, sau đó gán người dùng hoặc service vào vai trò:

| Vai trò | Quyền điển hình |
|---|---|
| data_ingest | Ghi vùng raw được chỉ định |
| feature_builder | Đọc nguồn cần thiết, ghi feature đã duyệt |
| ml_trainer | Đọc feature và label được phê duyệt |
| inference_service | Đọc feature online tối thiểu |
| fairness_auditor | Đọc dữ liệu audit trong vùng hạn chế |
| platform_admin | Quản trị nền tảng theo quy trình kiểm soát riêng |

RBAC dễ quản lý khi quyền tương đối ổn định theo vai trò. Cần tránh tạo quá nhiều role gần giống nhau hoặc cấp role rộng chỉ để giải quyết một yêu cầu ngắn hạn.

### 6.5. ABAC

Attribute-Based Access Control quyết định dựa trên thuộc tính của subject, resource, action và context:

- Subject: người dùng/service, team, tenant, clearance.
- Resource: classification, owner, purpose, environment.
- Action: read, write, export, decrypt, train.
- Context: thời gian, thiết bị, vị trí mạng, ticket hoặc trạng thái phê duyệt.

Ví dụ chính sách: một service thuộc team risk chỉ được đọc feature classification=internal, purpose=fraud-scoring, environment=production và không được đọc cột direct_identifier.

ABAC linh hoạt hơn khi quyền phụ thuộc nhiều thuộc tính, nhưng policy cần được kiểm thử và giám sát vì điều kiện phức tạp dễ tạo lỗi cấu hình.

### 6.6. Kết hợp RBAC và ABAC

Có thể dùng RBAC để xác định vai trò cơ bản, sau đó dùng ABAC để giới hạn theo mục đích, classification, tenant hoặc môi trường. Ví dụ, vai trò ml_trainer chỉ được đọc dataset khi dataset có trạng thái approved và experiment có purpose phù hợp.

## 7. Kiểm soát theo bảng, hàng, cột và feature

### 7.1. Table-level access

Không cấp quyền đọc toàn bộ schema nếu service chỉ cần một vài bảng. Tách raw, curated, feature và audit schemas giúp đặt policy riêng.

### 7.2. Column-level access

Một bảng có thể chứa cả feature cần thiết và định danh trực tiếp. Cấp quyền theo cột hoặc tạo view đã loại trường không cần thiết.

Ví dụ SQL theo cú pháp PostgreSQL:

```sql
CREATE ROLE ml_training NOLOGIN;

GRANT USAGE ON SCHEMA curated TO ml_training;
GRANT SELECT (sample_key, feature_age_band, feature_activity_30d, label)
ON TABLE curated.training_features
TO ml_training;
```

Đoạn lệnh chỉ minh họa quyền cột. Cần xác minh quyền kế thừa từ role khác, quyền schema, view, function và quyền quản trị; không cho rằng một GRANT hẹp sẽ tự thu hồi quyền rộng đã có.

### 7.3. Row-level access

Row-level security giới hạn bản ghi theo tenant, khu vực hoặc phạm vi phụ trách. Ví dụ, người dùng chỉ đọc được các hàng thuộc tenant được cấp.

Policy cần được kiểm thử với:

- Người dùng không có tenant.
- Tenant không tồn tại.
- Service account.
- Truy vấn join và view.
- Quyền owner/bypass của database.

Một policy sai có thể vô tình cho phép đọc toàn bộ hàng; không chỉ kiểm tra bằng tài khoản quản trị.

### 7.4. Feature-level allowlist

Mỗi model nên khai báo danh sách feature được phê duyệt. Pipeline phải từ chối feature không nằm trong allowlist hoặc có trạng thái deprecated/blocked.

Allowlist nên gắn với:

- Model ID/version.
- Feature name/version.
- Purpose.
- Data classification.
- Approval record.
- Effective date và expiry nếu có.

Không chỉ dựa vào tên cột để quyết định quyền; một feature có tên trung tính vẫn có thể dẫn xuất từ dữ liệu nhạy cảm.

### 7.5. Quyền ghi và sửa feature

Quyền ghi cần chặt không kém quyền đọc:

- Ai được publish feature mới?
- Ai được sửa định nghĩa hoặc lineage?
- Ai được thay đổi classification?
- Ai được deprecate hoặc xóa feature?
- Có cần review độc lập trước khi đưa vào production không?

Một thay đổi công thức feature có thể thay đổi hành vi model mà không đổi tên cột. Versioning và audit giúp phát hiện điều này.

## 8. Bảo vệ feature trong vòng đời ML

### 8.1. Ingestion

Ở bước ingest:

- Xác thực danh tính nguồn và service.
- Chỉ nhận schema đã đăng ký.
- Kiểm tra classification và purpose.
- Loại hoặc cách ly trường không được phê duyệt.
- Mã hóa khi truyền và lưu.
- Ghi lineage và sự kiện truy cập.

Không đưa dữ liệu nhạy cảm vào vùng raw dùng chung mà không có owner và policy.

### 8.2. Offline feature store

Offline store phục vụ lịch sử và training. Kiểm soát:

- Quyền đọc theo dataset, feature và purpose.
- Snapshot bất biến cho experiment.
- Retention cho snapshot và bản xuất.
- Không cho notebook tùy ý export dữ liệu nhạy cảm.
- Audit việc truy vấn và tải dữ liệu.
- Phân biệt dữ liệu production với dữ liệu đã giả danh hoặc tổng hợp.

### 8.3. Online feature store

Online store phục vụ inference có yêu cầu latency. Nên:

- Dùng service identity riêng.
- Chỉ cấp feature cần thiết cho model version.
- Giới hạn key lookup và tenant scope.
- Không trả về raw identifiers nếu không cần.
- Bảo vệ cache và replication.
- Ghi log metadata truy cập mà không log plaintext nhạy cảm.

### 8.4. Training pipeline

Training service chỉ đọc dataset và feature đã phê duyệt. Quy trình cần:

1. Xác thực experiment purpose và dataset version.
2. Kiểm tra feature allowlist.
3. Kiểm tra classification và access grant.
4. Lấy snapshot có lineage.
5. Chạy trong môi trường được kiểm soát.
6. Ghi metadata và audit event.
7. Hạn chế export dữ liệu hoặc artifact ra ngoài.

### 8.5. Inference pipeline

Inference service nên có quyền tối thiểu để đọc đúng feature online cần thiết. Không nên cấp quyền đọc bảng raw hoặc bảng fairness audit nếu model không cần chúng.

Nếu feature bị thu hồi hoặc thay đổi classification, cần có cơ chế chặn model version cũ hoặc chuyển sang feature thay thế đã duyệt.

### 8.6. Notebook và môi trường phát triển

Notebook là nơi dễ tạo bản sao ngoài kiểm soát. Áp dụng:

- Dùng dữ liệu tổng hợp hoặc đã giảm định danh khi có thể.
- Giới hạn thời gian và phạm vi quyền.
- Không lưu dữ liệu nhạy cảm trong output notebook đã chia sẻ.
- Không commit credential hoặc file dữ liệu vào Git.
- Kiểm soát download, clipboard và export theo policy.
- Xóa file tạm và thu hồi workspace khi kết thúc.

### 8.7. Model artifact và output

Model có thể ghi nhớ hoặc tiết lộ một phần thông tin huấn luyện. Các output, embedding, explanation và prediction log cũng có thể chứa thông tin nhạy cảm.

Vì vậy:

- Giới hạn ai được tải hoặc gọi model artifact.
- Kiểm tra rủi ro memorization và membership inference khi phù hợp.
- Không log raw prompt/input nếu không cần.
- Hạn chế output có thể tiết lộ dữ liệu huấn luyện.
- Version và kiểm tra checksum artifact.
- Áp dụng retention cho prediction logs và explanation reports.

## 9. Dữ liệu nhạy cảm và fairness audit

### 9.1. Vì sao đôi khi cần thuộc tính nhạy cảm?

Để đánh giá fairness, có thể cần so sánh error rate, false negative, calibration hoặc coverage giữa các nhóm. Nếu không có thông tin nhóm phù hợp, ta có thể không phát hiện được một nhóm đang chịu bất lợi.

Điều này không có nghĩa mọi model đều được phép dùng thuộc tính nhạy cảm làm feature dự đoán. Cần phân biệt:

- Dữ liệu dùng để audit/đánh giá.
- Dữ liệu được phép dùng để huấn luyện.
- Dữ liệu được phép dùng khi inference.
- Dữ liệu được phép đưa vào báo cáo chia sẻ.

### 9.2. Tách vùng fairness audit

Một kiến trúc có thể:

1. Giữ thuộc tính nhạy cảm trong vùng riêng có quyền hạn chế.
2. Dùng khóa giả danh để liên kết với prediction records.
3. Chỉ cho fairness audit service đọc mapping hoặc thuộc tính cần thiết.
4. Tính metric theo nhóm trong môi trường kiểm soát.
5. Chỉ xuất báo cáo tổng hợp đã kiểm tra ngưỡng support.
6. Không đưa thuộc tính nhạy cảm vào inference feature vector nếu chưa được phê duyệt.

Tách vùng không loại bỏ nghĩa vụ bảo vệ dữ liệu; nó giúp giới hạn số thành phần có thể truy cập.

### 9.3. Proxy features

Ngay cả khi loại một thuộc tính nhạy cảm, feature khác có thể đóng vai trò proxy. Ví dụ vùng địa lý, lịch sử giao dịch hoặc hành vi có thể tương quan với thuộc tính được bảo vệ.

Không thể kết luận đã loại bỏ ảnh hưởng nhạy cảm chỉ bằng cách xóa một cột. Cần kiểm tra feature lineage, tương quan, hiệu năng theo nhóm và tác động của mô hình trong bối cảnh sử dụng.

### 9.4. Báo cáo fairness và nhóm nhỏ

Báo cáo theo nhóm có thể làm lộ thông tin cá nhân nếu nhóm quá nhỏ. Nên:

- Đặt ngưỡng support tối thiểu theo policy.
- Gộp nhóm khi phù hợp và không làm sai ý nghĩa.
- Hạn chế người nhận báo cáo chi tiết.
- Tránh công bố bảng chéo có thể suy ra một cá nhân.
- Ghi rõ giới hạn thống kê khi số mẫu nhỏ.

## 10. Audit log và giám sát truy cập

### 10.1. Sự kiện cần ghi

Audit log nên ghi tối thiểu:

- Actor hoặc service identity.
- Action (read, write, export, decrypt, publish, delete).
- Resource ID và classification.
- Purpose hoặc ticket liên quan.
- Thời điểm và kết quả (success/denied).
- Môi trường và nguồn truy cập.
- Policy/version đã quyết định quyền.

Không cần ghi toàn bộ giá trị feature hoặc payload nhạy cảm để chứng minh một lần truy cập.

### 10.2. Không biến audit log thành nơi rò rỉ

Tránh ghi:

- Password, API key, access token.
- Email, số điện thoại hoặc định danh trực tiếp.
- Raw request body có dữ liệu nhạy cảm.
- Giá trị feature nhạy cảm nếu không có mục đích rõ.
- Nội dung exception chứa toàn bộ bản ghi.

Có thể ghi sample key giả danh, resource ID, số lượng hàng và trạng thái policy thay vì payload.

### 10.3. Giám sát bất thường

Các tín hiệu cần xem:

- Đọc lượng dữ liệu tăng đột biến.
- Truy vấn ngoài giờ hoặc ngoài mạng tin cậy.
- Service đọc bảng/cột chưa từng dùng.
- Export hàng loạt hoặc tải artifact bất thường.
- Nhiều lần bị từ chối quyền.
- Truy cập sau khi role hoặc ticket hết hạn.

Alert cần có owner, mức độ ưu tiên và quy trình điều tra. Một cảnh báo không có người nhận sẽ không giúp giảm rủi ro.

### 10.4. Rà soát quyền định kỳ

Định kỳ kiểm tra:

- Ai đang có quyền?
- Quyền có còn phục vụ mục đích ban đầu không?
- Có role thừa hoặc quyền kế thừa rộng không?
- Service account có được dùng đúng pipeline không?
- Credential có cần rotate không?
- Quyền tạm thời đã hết hạn và bị thu hồi chưa?

Rà soát sau khi đổi team, đổi vai trò, kết thúc dự án hoặc có sự cố.

## 11. Quy trình cấp quyền và thu hồi

### 11.1. Yêu cầu cấp quyền

Một yêu cầu hợp lệ nên nêu:

- Người/service cần quyền.
- Dataset hoặc feature cụ thể.
- Mục đích và experiment/model liên quan.
- Action cần thiết.
- Thời hạn.
- Môi trường.
- Người owner phê duyệt.

Yêu cầu “cấp quyền đọc toàn bộ data lake để nghiên cứu” không đủ cụ thể để áp dụng least privilege.

### 11.2. Phê duyệt và cấp quyền

Quy trình gợi ý:

1. Owner dữ liệu xác minh mục đích và classification.
2. Security/privacy reviewer kiểm tra yêu cầu nếu cần.
3. Chọn role hoặc policy nhỏ nhất đáp ứng công việc.
4. Cấp quyền có thời hạn.
5. Ghi approval ID và policy version.
6. Kiểm tra bằng tài khoản đúng vai trò.

Người yêu cầu không nên tự phê duyệt quyền truy cập đặc quyền của chính mình.

### 11.3. Thu hồi

Thu hồi khi:

- Công việc hoặc experiment kết thúc.
- Nhân sự chuyển vai trò hoặc rời tổ chức.
- Service bị ngừng hoặc thay thế.
- Mục đích xử lý không còn phù hợp.
- Có dấu hiệu credential bị lộ.
- Dataset hoặc feature đổi classification.

Thu hồi phải bao gồm role, token, key, quyền trên storage, cache và bản sao nếu có.

### 11.4. Break-glass access

Trong sự cố, có thể cần quyền khẩn cấp. Break-glass cần:

- Lý do và ticket.
- Thời hạn rất ngắn.
- MFA hoặc xác minh mạnh.
- Ghi log đầy đủ.
- Thông báo cho owner/security.
- Rà soát sau khi sử dụng và thu hồi ngay.

Không dùng break-glass làm con đường truy cập thường xuyên.

## 12. Ví dụ thực hành

### 12.1. Giả danh hóa định danh bằng HMAC

Ví dụ dưới đây tạo mã giả danh ổn định trong một phạm vi hệ thống. Khóa phải được lấy từ secret manager hoặc KMS, không hard-code, không commit vào mã nguồn và không ghi vào log:

```python
import hashlib
import hmac


def pseudonymize_identifier(
    canonical_value: str,
    secret_key: bytes,
    purpose: str,
) -> str:
    # Canonicalize according to the source system's identifier rules.
    # Include purpose to prevent unnecessary cross-purpose token linking.
    message = f"{purpose}:{canonical_value}".encode("utf-8")
    digest = hmac.new(
        secret_key,
        message,
        hashlib.sha256,
    )
    return digest.hexdigest()


# secret_key được cấp an toàn từ secret manager tại runtime.
customer_token = pseudonymize_identifier(
    canonical_customer_identifier,
    secret_key,
    purpose="risk-training",
)
```

HMAC có khóa giúp giảm nguy cơ dò từ điển so với hash không khóa. Chuẩn hóa định danh phải theo quy tắc của hệ thống nguồn; không tự động viết thường mọi loại ID vì có hệ thống phân biệt chữ hoa/chữ thường. Thêm purpose vào thông điệp đầu vào hoặc dùng khóa riêng theo miền giúp tránh liên kết token giữa các mục đích không liên quan. Tuy nhiên, token vẫn có thể liên kết các bản ghi trong cùng phạm vi và có thể là dữ liệu giả danh, không phải dữ liệu ẩn danh. Bảo vệ khóa, quản lý phiên bản/luân chuyển khóa và giới hạn nơi được phép tạo token.

### 12.2. Kiểm tra feature allowlist

Một bước kiểm tra đơn giản trước khi tạo dataset huấn luyện:

```python
APPROVED_FEATURES = {
    "feature_age_band",
    "feature_activity_30d",
    "feature_transaction_count_7d",
}


def validate_feature_selection(selected_features):
    selected = set(selected_features)
    unexpected = selected - APPROVED_FEATURES
    if unexpected:
        raise ValueError(
            f"Unapproved features requested: {sorted(unexpected)}"
        )


validate_feature_selection(model_feature_columns)
```

Trong hệ thống thật, allowlist cần được tải từ registry có version và chữ ký/quyền kiểm soát phù hợp; không chỉ dựa vào hằng số trong notebook. Cũng cần xác minh feature classification và purpose.

### 12.3. Tạo view chỉ chứa trường cần cho training

Ví dụ SQL minh họa tách định danh khỏi bảng huấn luyện:

```sql
CREATE VIEW curated.ml_training_view AS
SELECT
    pseudonymous_sample_key,
    feature_age_band,
    feature_activity_30d,
    feature_transaction_count_7d,
    target_label
FROM curated.approved_feature_snapshot;

GRANT SELECT ON curated.ml_training_view TO ml_training;
REVOKE ALL ON curated.customer_identity_map FROM ml_training;
```

View giúp đơn giản hóa tập trường được đọc. Cần kiểm tra owner, quyền thực thi view, quyền nền tảng và khả năng truy cập bảng nguồn qua đường khác. Một view không tự bảo đảm mọi quyền đã được thu hẹp.

### 12.4. Audit event không chứa payload

```python
from datetime import datetime, timezone


def build_access_event(
    actor_id,
    action,
    resource_id,
    purpose,
    decision,
    row_count=None,
):
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "actor_id": actor_id,
        "action": action,
        "resource_id": resource_id,
        "purpose": purpose,
        "decision": decision,
        "row_count": row_count,
    }
```

Audit event chỉ ghi metadata cần thiết. Hệ thống log cần quyền ghi append-only, retention phù hợp và giới hạn người được đọc log.

## 13. Đánh giá rủi ro và kiểm thử kiểm soát

### 13.1. Threat modeling

Xác định:

- Tài sản cần bảo vệ: định danh, feature, label, key, model artifact.
- Actor: người dùng, service, quản trị viên, đối tác.
- Trust boundary: network, workspace, storage, feature store, model endpoint.
- Threat: truy cập trái phép, export nhầm, lạm dụng quyền, tái nhận diện, rò rỉ qua log hoặc model output.
- Control: authorization, encryption, minimization, audit, retention và incident response.

Threat model cần gắn với kiến trúc thực tế, không chỉ là danh sách rủi ro chung.

### 13.2. Kiểm thử quyền

Với mỗi role, tạo ma trận allow/deny:

| Actor | Resource | Action | Kết quả mong đợi |
|---|---|---|---|
| ml_trainer | approved feature view | read | Allow |
| ml_trainer | identity map | read | Deny |
| inference_service | required online features | read | Allow |
| inference_service | fairness audit table | read | Deny |
| fairness_auditor | restricted audit view | read | Allow |
| notebook_user | raw sensitive export | export | Deny |

Kiểm thử cả đường truy cập trực tiếp, view, API, cache và service-to-service. Không chỉ kiểm tra giao diện người dùng.

### 13.3. Kiểm thử thay đổi policy

Khi policy thay đổi:

1. Chạy unit test cho rule allow/deny.
2. Kiểm thử role kế thừa và quyền mặc định.
3. Kiểm tra service account ở từng môi trường.
4. Kiểm tra cache và token cũ.
5. Rà soát log cho các quyền mới.
6. Có kế hoạch rollback nếu policy chặn nhầm luồng hợp lệ.

### 13.4. Kiểm tra dữ liệu sau biến đổi

Sau masking, tokenization hoặc aggregation:

- Xác nhận không còn định danh trực tiếp ngoài phạm vi cho phép.
- Kiểm tra khóa giả danh không bị lộ.
- Đánh giá khả năng liên kết với nguồn bên ngoài.
- Kiểm tra nhóm nhỏ và giá trị hiếm.
- Xác minh chất lượng feature và metric không bị thay đổi ngoài dự kiến.

Giảm dữ liệu nhận diện có thể làm thay đổi khả năng liên kết và utility. Cần đo cả rủi ro lẫn tác động lên mô hình.

## 14. Xử lý sự cố dữ liệu và truy cập

### 14.1. Dấu hiệu sự cố

Ví dụ:

- Credential hoặc token xuất hiện trong log/Git.
- Một service đọc bảng nhạy cảm ngoài allowlist.
- Snapshot chứa định danh được chia sẻ nhầm.
- Feature store trả về dữ liệu sai tenant.
- Model artifact hoặc prediction log bị tải bất thường.

### 14.2. Các bước phản ứng ban đầu

1. Hạn chế hoặc chặn đường truy cập đang gây rủi ro.
2. Thu hồi hoặc rotate credential/key có khả năng bị lộ.
3. Bảo toàn audit log và bằng chứng cần điều tra.
4. Xác định dữ liệu, chủ thể, hệ thống và khoảng thời gian bị ảnh hưởng.
5. Thông báo cho owner, security/privacy và bộ phận có trách nhiệm theo quy trình.
6. Thực hiện nghĩa vụ thông báo hoặc xử lý theo policy và quy định áp dụng.
7. Khắc phục, kiểm thử và ghi lại bài học sau sự cố.

Không xóa log hoặc dữ liệu bằng chứng chỉ để làm sạch môi trường. Việc xử lý thông báo và nghĩa vụ pháp lý phải theo đầu mối có thẩm quyền của tổ chức.

### 14.3. Sau sự cố

Rà soát nguyên nhân gốc:

- Quyền cấp quá rộng?
- Secret management yếu?
- Policy không được kiểm thử?
- Dữ liệu bị sao chép ngoài vùng kiểm soát?
- Logging chứa payload?
- Không có owner hoặc quy trình thu hồi?

Chuyển kết quả thành hành động có người phụ trách, thời hạn và tiêu chí xác nhận.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ xóa tên rồi gọi dữ liệu là ẩn danh | Quasi-identifier vẫn có thể tái nhận diện | Đánh giá liên kết và bối cảnh phát hành |
| Dùng hash không khóa cho email/điện thoại | Dễ bị dò từ điển | Dùng tokenization hoặc HMAC có khóa khi phù hợp |
| Cấp quyền toàn bộ data lake | Tăng bề mặt rò rỉ | Least privilege theo bảng/cột/hàng |
| Dùng chung service account | Không truy vết được actor thực | Danh tính riêng cho từng service |
| Coi authentication là authorization | Người đã đăng nhập có thể đọc quá rộng | Áp dụng policy truy cập riêng |
| Chỉ kiểm soát bảng nguồn | Bản sao, cache và feature store vẫn lộ | Theo dõi lineage toàn vòng đời |
| Đưa thuộc tính audit vào feature model | Dùng sai mục đích | Tách fairness audit khỏi inference |
| Bỏ qua proxy features | Thuộc tính nhạy cảm vẫn có thể được suy ra | Rà soát lineage và fairness theo nhóm |
| Ghi raw payload vào log | Log trở thành kho dữ liệu nhạy cảm | Chỉ ghi metadata cần thiết |
| Không có thời hạn quyền | Quyền cũ tồn tại lâu dài | Cấp quyền tạm thời và rà soát định kỳ |
| Nghĩ encryption thay thế access control | Người có quyền vẫn đọc plaintext | Kết hợp encryption và authorization |
| Không quản lý model artifact | Artifact bị tải hoặc dùng ngoài mục đích | Version, checksum và quyền truy cập |
| Chia sẻ báo cáo nhóm quá nhỏ | Có thể suy ra cá nhân | Ngưỡng support và kiểm tra disclosure |
| Thêm noise rồi tuyên bố DP | Không có bảo đảm riêng tư định lượng | Dùng cơ chế và privacy accounting phù hợp |

## 16. Bài tập tự luyện

**Bài 1 — Phân loại.** Một bảng có email, nhóm tuổi, mã vùng, lịch sử mua hàng và embedding được tạo từ nội dung hỗ trợ khách hàng. Hãy phân loại các trường và giải thích vì sao embedding cũng cần đánh giá rủi ro.

**Bài 2 — Tối thiểu hóa.** Model inference chỉ cần nhóm tuổi và số giao dịch 30 ngày. Bảng nguồn còn có tên, email, địa chỉ và số điện thoại. Nên thiết kế view/feature như thế nào?

**Bài 3 — Giả danh hóa.** Vì sao thay email bằng SHA-256(email) không nhất thiết bảo vệ tốt? HMAC khác ở điểm nào?

**Bài 4 — RBAC/ABAC.** Một training service chỉ được đọc feature đã duyệt cho experiment có purpose=credit-risk trong môi trường training. Hãy nêu thuộc tính subject, resource, action và context cần kiểm tra.

**Bài 5 — Row-level security.** Một service phục vụ nhiều tenant. Vì sao kiểm soát theo bảng/cột chưa đủ?

**Bài 6 — Fairness audit.** Vì sao có thể cần thuộc tính nhạy cảm trong vùng audit nhưng không đưa nó vào feature vector của inference?

**Bài 7 — Audit log.** Hãy nêu sáu trường nên ghi cho một sự kiện đọc feature và ba loại dữ liệu không nên ghi vào log.

**Bài 8 — Retention.** Khi xóa một dataset snapshot, cần kiểm tra những bản sao hoặc artifact nào khác?

**Bài 9 — Proxy.** Đã loại một thuộc tính nhạy cảm khỏi model nhưng feature địa lý và hành vi vẫn tương quan với nó. Cần kiểm tra gì trước khi kết luận rủi ro đã được giải quyết?

**Bài 10 — Sự cố.** Một token truy cập online feature store bị commit vào Git. Nêu các bước phản ứng ban đầu và cách xác nhận đã khắc phục.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Email là định danh trực tiếp; nhóm tuổi và mã vùng có thể là quasi-identifier; lịch sử mua hàng có thể tiết lộ hành vi; embedding có thể mã hóa hoặc cho phép suy ra thông tin từ nội dung gốc. Phân loại theo khả năng nhận diện và mục đích.
2. Tạo view chỉ gồm khóa giả danh, nhóm tuổi và số giao dịch; loại định danh trực tiếp; cấp quyền cột cho inference service; kiểm tra lineage và purpose.
3. Email có miền giá trị dễ đoán nên hash không khóa có thể bị dò từ điển. HMAC dùng khóa bí mật để tạo digest và giảm khả năng dò nếu khóa được bảo vệ; token vẫn là dữ liệu giả danh, không tự động ẩn danh.
4. Subject: service identity/team; resource: feature classification, approval state và purpose; action: read; context: experiment ID, environment, thời hạn và approval ticket.
5. Vì service có thể đọc hàng của tenant khác trong cùng bảng. Cần row-level policy và kiểm thử tenant isolation, cả qua view/API/cache.
6. Thuộc tính có thể cần để đo chênh lệch lỗi giữa nhóm; quyền audit được giới hạn riêng, còn inference chỉ đọc feature đã duyệt theo mục đích dự đoán.
7. Actor, action, resource, purpose, timestamp, decision, environment hoặc row count. Không ghi password/token, raw identifiers hay raw payload nhạy cảm.
8. Offline/online feature store, notebook, cache, export, log, backup, model training snapshot, artifact và báo cáo dẫn xuất.
9. Kiểm tra feature lineage, quan hệ/proxy, metric theo nhóm, error slices và tác động trên tập đánh giá phù hợp; không kết luận chỉ từ việc xóa một cột.
10. Thu hồi/rotate token, kiểm tra phạm vi truy cập và log sử dụng, loại secret khỏi repository theo quy trình, cập nhật secret manager, triển khai credential mới, kiểm thử service, rà soát bản sao và ghi nhận sự cố.

</details>

## 17. Tổng kết

Bảo vệ dữ liệu nhạy cảm bắt đầu từ việc biết dữ liệu nào đang được xử lý, vì sao cần nó và ai có quyền truy cập. Hãy phân loại định danh trực tiếp, quasi-identifier, dữ liệu nhạy cảm, dữ liệu nghiệp vụ mật và feature dẫn xuất; ghi data inventory, feature registry, lineage, purpose và retention.

Áp dụng data minimization, purpose limitation, giả danh hóa hoặc tokenization khi phù hợp, mã hóa và quản lý khóa. Authentication xác minh danh tính; authorization quyết định quyền. RBAC và ABAC cần được kết hợp với least privilege, kiểm soát theo bảng/hàng/cột/feature, quyền tạm thời, audit log và quy trình thu hồi.

Kiểm soát phải xuyên suốt offline/online feature store, training, inference, notebook, model artifact và báo cáo. Thuộc tính nhạy cảm có thể cần cho fairness audit nhưng phải tách mục đích, vùng lưu trữ và quyền truy cập khỏi feature serving. Cuối cùng, hãy kiểm thử cả đường allow lẫn deny, theo dõi truy cập bất thường và chuẩn bị quy trình phản ứng sự cố. Một hệ thống ML đáng tin cậy cần vừa sử dụng đúng dữ liệu, vừa chứng minh được dữ liệu đã được bảo vệ và truy cập theo đúng mục đích.
