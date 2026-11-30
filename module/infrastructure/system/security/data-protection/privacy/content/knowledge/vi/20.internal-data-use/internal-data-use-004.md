# Tách dữ liệu production và non-production

> **Chương:** Sử dụng dữ liệu nội bộ  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, minh bạch và quyền của chủ thể; áp dụng Privacy by Design, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Backend/Frontend, QA, Data Engineering, SRE, Security, Product, Privacy/Legal, Data Governance, ML Engineer và người quản trị hạ tầng.  
> **Sản phẩm thực hành:** Một kiến trúc tách production/non-production có kiểm soát dữ liệu, tiêu chuẩn tạo dữ liệu kiểm thử, quy trình ngoại lệ nếu cần dữ liệu thật, bộ test cô lập môi trường và runbook xử lý rò rỉ dữ liệu.

> **Lưu ý pháp lý:** Đây là bài kỹ thuật–quản trị, không phải tư vấn pháp lý. Việc sử dụng dữ liệu cá nhân cho thử nghiệm, phân tích, hỗ trợ hoặc phát triển phần mềm vẫn là hoạt động xử lý cần xác định mục đích, điều kiện hợp lệ, giới hạn và trách nhiệm theo luật áp dụng. Không coi “nội bộ công ty”, “đã mã hóa” hay “chỉ dùng để test” là căn cứ tự động cho phép sao chép dữ liệu thật. Các thời hạn, ngưỡng và mã định danh minh họa trong bài không phải nghĩa vụ pháp lý chung.

## 1. Vấn đề: một bản sao production có thể tạo ra môi trường rủi ro mới

Một doanh nghiệp vận hành ứng dụng học trực tuyến. Database production lưu email, tiến độ học, lịch sử đăng nhập và những yêu cầu hỗ trợ. Để kiểm thử một tính năng tìm kiếm mới, kỹ sư đề nghị:

> “Sao chép database thật sang staging. Sửa mật khẩu admin và đổi tên máy chủ là đủ; dữ liệu chỉ chạy nội bộ.”

Đề xuất tưởng như nhanh và hiệu quả, nhưng tạo ra những câu hỏi nghiêm trọng:

- Liệu staging có cùng mức kiểm soát truy cập, mã hóa, log, backup, phát hiện xâm nhập và phân quyền như production?
- Một developer có quyền trong staging nhưng không được phép xem hồ sơ học viên ở production có bỗng nhiên đọc được chúng không?
- Email/SMS/webhook chạy thử có thể gửi thông báo tới người dùng thật không?
- Snapshot được lưu bao lâu, có nằm trên máy cá nhân hoặc trong CI artifact không?
- Những bản ghi đã được xóa khỏi production có trở lại sau khi staging phục hồi một bản sao cũ không?
- Dữ liệu được dùng để test có thuộc mục đích và điều kiện xử lý đã được đánh giá không?

Nếu chỉ tách **ứng dụng** mà không tách **dữ liệu, quyền, mạng, bí mật, đường truyền và vòng đời**, tổ chức chưa thật sự tách được môi trường.

**Tách dữ liệu production và non-production** là tập hợp nguyên tắc, kiến trúc và biện pháp quản trị bảo đảm các môi trường không phục vụ người dùng thật không mặc nhiên tiếp nhận, truy cập, sử dụng hoặc tái phân phối dữ liệu cá nhân production. Mọi luồng vượt ranh giới phải được biết, có mục đích, được phê duyệt khi cần và kiểm chứng được.

### Sau bài học, bạn có thể

1. Phân biệt dữ liệu, hệ thống, môi trường và các loại truy cập production/non-production.
2. Phân tích các đường rò rỉ qua snapshot, clone database, log, CI/CD, SDK, warehouse, AI và hỗ trợ kỹ thuật.
3. Lựa chọn dữ liệu synthetic, fixture, giả lập, biến đổi/giảm nhận diện cho nhu cầu kiểm thử cụ thể.
4. Thiết kế cô lập tài khoản, mạng, IAM, secrets, kho lưu trữ, telemetry và đường egress.
5. Xây quy trình ngoại lệ hạn chế khi dữ liệu thật thực sự cần thiết, với phê duyệt, TTL và bằng chứng.
6. Kiểm thử, giám sát, phục hồi và xóa những bản sao phù hợp với quyền chủ thể và retention.

## 2. Production và non-production là gì?

### 2.1. Production không chỉ là máy chủ có nhãn prod

**Production** là hệ thống hoặc luồng đang xử lý dữ liệu thật để cung cấp hoạt động kinh doanh thực tế, bao gồm API, database, queue, backup, logging, analytics và những dịch vụ được kết nối. Dữ liệu người dùng thật có thể nằm trong một thành phần không mang tên “production”, nên nhãn môi trường không quyết định bản chất dữ liệu.

**Non-production** là các môi trường không nhằm trực tiếp vận hành dịch vụ thật cho người dùng cuối, như:

| Môi trường | Mục đích | Rủi ro dữ liệu thường gặp |
| --- | --- | --- |
| Local development | Lập trình, debug và thử chức năng | File export trên laptop, git, terminal history, debug log |
| CI/test runner | Unit/integration test, build, scan | Test fixture chứa PII, artifact, cache build và secret |
| Development shared | Tích hợp nhánh, thử API | Dịch vụ thật bị gọi nhầm, tài khoản dev quyền rộng |
| QA/test | Thử nghiệp vụ, hồi quy, test thủ công | Copy hồ sơ thật, ảnh chụp màn hình, dữ liệu nhân viên QA |
| Staging/pre-production | Kiểm thử phiên bản gần production | Snapshot database thật, kết nối vendor thật, callback thật |
| UAT | Người dùng nghiệp vụ nghiệm thu | Báo cáo thử chứa dữ liệu khách hoặc nhân viên |
| Demo/sales | Minh họa tính năng, hội thảo | Sử dụng dữ liệu khách thật trên màn hình công khai |
| Sandbox tích hợp | Thử kết nối vendor/đối tác | Gửi dữ liệu cá nhân vào tài khoản sandbox bên thứ ba |
| DR exercise/lab | Diễn tập khôi phục | Backup production bị đưa sang hạ tầng ít kiểm soát |
| Data science/ML experiment | Khám phá, huấn luyện thử | Notebook, feature extract và model artifact chứa dữ liệu thật |

**Một môi trường có dữ liệu cá nhân thật cần được đánh giá như hoạt động xử lý dữ liệu cá nhân**, bất kể tên của nó là dev, staging, sandbox hay notebook. Tách môi trường không phải mẹo đổi tên database.

### 2.2. Phân biệt dữ liệu và môi trường

| Trạng thái | Môi trường | Dữ liệu | Cách hiểu |
| --- | --- | --- | --- |
| A | Production | Dữ liệu thật | Luồng vận hành chính, vẫn cần bảo vệ và giới hạn mục đích |
| B | Non-production | Dữ liệu synthetic không gắn người thật | Phương án ưu tiên cho phần lớn kiểm thử |
| C | Non-production | Dữ liệu đã biến đổi nhưng vẫn liên kết người thật | Vẫn cần đánh giá và bảo vệ như dữ liệu cá nhân tương ứng |
| D | Non-production | Dữ liệu production nguyên bản | Ngoại lệ rủi ro cao, không phải cấu hình mặc định |
| E | Production | Dữ liệu test | Cũng có rủi ro gây side effect tới người dùng hoặc phân tích thật |

Ví dụ E cho thấy luồng ngược cũng đáng quan tâm: dữ liệu giả được bơm vào production có thể kích hoạt giao dịch thật, gửi email hoặc làm sai dữ liệu phân tích. Quy tắc cô lập nên **hai chiều**, không chỉ chống copy production sang dev.

## 3. Tại sao đây là vấn đề Privacy by Design?

Một bản clone production tạo ra **một mục đích xử lý và một tập nơi lưu mới**, dù mục tiêu chỉ là “test phần mềm”. Dữ liệu từng được thu để cung cấp khóa học không mặc nhiên được dùng rộng rãi trong tất cả môi trường thử, notebook, bản demo hoặc tài khoản vendor.

### Sáu nguyên tắc liên quan

1. **Giới hạn mục đích:** Nêu rõ điều gì cần kiểm thử và vì sao cần dữ liệu tương ứng.
2. **Tối thiểu hóa:** Dùng đúng trường, số lượng, độ chính xác và thời gian cần thiết; ưu tiên không gắn người thật.
3. **Bảo vệ theo thiết kế và mặc định:** Non-production mặc định không có dữ liệu production; các luồng vượt ranh giới phải được mở có chủ ý.
4. **Tính bảo mật và toàn vẹn:** IAM, network, encryption, audit, secrets, khả năng rollback phù hợp rủi ro.
5. **Giới hạn lưu giữ:** Fixture, snapshot, file export và artifact có vòng đời riêng; không để tồn tại vô hạn.
6. **Quyền và trách nhiệm giải trình:** Có thể tìm dữ liệu thật đã bị đưa vào môi trường nào, xử lý yêu cầu liên quan và chứng minh xóa/giữ theo điều kiện áp dụng.

Một môi trường staging có mức bảo mật ngang production **vẫn không tự hợp thức hóa** việc dùng dữ liệu thật: trước tiên phải xác định nhu cầu, điều kiện và dữ liệu tối thiểu. Ngược lại, dữ liệu synthetic vẫn cần kiểm soát an ninh và chất lượng để không gây hại cho production khi chạy thử.

## 4. Nguyên tắc mặc định: không sao chép dữ liệu người dùng thật để test

**Điểm xuất phát an toàn:** Chỉ đưa dữ liệu synthetic hoặc fixture đã được thiết kế cho mục đích test vào non-production. Nếu dữ liệu production cần được sử dụng trong tình huống đặc biệt, phải chứng minh **tại sao dữ liệu synthetic/giả lập/đã tổng hợp không đáp ứng**, đánh giá rủi ro, giới hạn phạm vi và xin phê duyệt theo quy trình.

### Ma trận quyết định nguồn dữ liệu

| Nhu cầu | Lựa chọn ưu tiên | Khi nào cần xem phương án khác? |
| --- | --- | --- |
| Unit test kiểm tra validation | Fixture nhân tạo, input ở biên | Hiếm khi cần dữ liệu người thật |
| Integration test API | User/tenant giả lập và stub dịch vụ ngoài | Khi hành vi vendor không thể mô phỏng, vẫn dùng sandbox và dữ liệu giả |
| E2E test giao diện | Synthetic accounts, hành trình giả | Trường hợp hiếm có issue dữ liệu thực cần điều tra có kiểm soát |
| Load/performance test | Synthetic dataset giữ tính phân phối phù hợp | Cần dữ liệu thống kê đã đánh giá để mô phỏng tải, không cần bản ghi cá nhân |
| Migration rehearsal | Dữ liệu synthetic theo schema và edge cases | Khi cần kiểm tra phân phối thật, ưu tiên đặc trưng tổng hợp hoặc bộ dữ liệu biến đổi đã review |
| Debug lỗi chỉ xảy ra với một hồ sơ | Tái tạo lỗi từ mẫu tối thiểu không định danh | Nếu không tái tạo được, cần quy trình truy cập dữ liệu thật hạn chế |
| Demo cho khách | Demo seed tự tạo | Không dùng hồ sơ của khách khác hoặc bản demo từ production |
| ML prototyping | Synthetic/aggregate/proxy dataset theo mục tiêu | Dữ liệu thật cho nghiên cứu cần đánh giá mục đích, điều kiện và môi trường riêng |
| Diễn tập backup | Bản sao giả/snapshot không có PII khi đủ | Restore production có dữ liệu thật phải có kiểm soát như một hoạt động riêng |

**Không có một phép biến đổi “ẩn danh hóa” đơn giản cho mọi dữ liệu.** Cần đánh giá rủi ro tái nhận diện từ giá trị hiếm, quan hệ, dữ liệu phụ trợ, thời gian, vị trí và tính duy nhất.

## 5. Mô hình đe dọa khi tách production và non-production

Một thiết kế tốt phải phòng cả hành vi ác ý lẫn sai sót nội bộ.

| Tình huống | Đường dữ liệu/rủi ro | Hậu quả tiềm ẩn |
| --- | --- | --- |
| Developer tải production dump | Database → laptop → cloud drive cá nhân | Lộ dữ liệu, thiếu retention, khó thu hồi |
| CI job lấy biến môi trường prod | Secrets → runner → log/artifact | Lộ credential, kết nối hoặc thao tác nhầm production |
| Staging gọi gateway SMS thật | Synthetic/test events → vendor production | Làm phiền người dùng thật, phát sinh thông tin ngoài dự kiến |
| Clone DB chưa biến đổi email | Production → staging → email job | Gửi thư thử đến người dùng thật |
| Mẫu dữ liệu “đã hash” còn liên kết | Dump → non-prod → analyst | Tái nhận diện bằng dữ liệu phụ trợ hoặc khóa ánh xạ |
| Logging khi test | Payload thật → error log/observability | Tạo bản sao ngoài dự kiến, quyền truy cập rộng |
| Sandbox SDK tự thu thông tin thiết bị | Browser test → analytics vendor | Chia sẻ dữ liệu thiết bị/tài khoản người thử ngoài phạm vi |
| Backup restore | Snapshot prod → lab → job xử lý | Tái tạo bản ghi đã xóa, chạy pipeline cũ |
| Dữ liệu production trong model | Feature extract → notebook → model artifact | Ghi nhớ/tiết lộ dữ liệu qua model hoặc checkpoint |
| Môi trường dev dùng chung IAM | Dev credential → prod resources | Vượt ranh giới, xóa/sửa/đọc dữ liệu thật |
| Test artifact không có TTL | Report → object store → lâu dài | Giữ dữ liệu quá mức, khó tìm nguồn |
| SRE thao tác nhầm cluster | Lệnh migration/DELETE sai context | Tác động tới production thật |

### Threat model phải có người và mục đích

Không chỉ hỏi “ai tấn công hệ thống?”. Hỏi thêm: **nhân viên nào có thể nhìn thấy dữ liệu thật, vì sao họ cần, bản sao ở đâu, nhà cung cấp nào nhận, dữ liệu còn bao lâu và người dùng có thể thực hiện quyền liên quan không?**

### Phân tích mức độ nghiêm trọng

Đánh giá loại dữ liệu (nhạy cảm, trẻ em, dữ liệu vị trí, tài chính), quy mô, khả năng liên kết, quyền truy cập, nơi lưu, bên nhận, khả năng thu hồi và kiểm chứng. Không chấm rủi ro chỉ dựa vào số MB của file dump: một dòng chứa thông tin nhạy cảm có thể gây tác động lớn.

## 6. Ranh giới cô lập cần thiết kế đồng thời

| Ranh giới | Production | Non-production | Dấu hiệu chưa được tách |
| --- | --- | --- | --- |
| **Tài khoản/tenant dự án cloud** | Owner, chính sách và quyền production | Account/project riêng theo mức rủi ro | Dev admin quản lý cả prod bằng một credential |
| **Identity/IAM** | Phân quyền role/service production | Identity và scope riêng, JIT nếu cần | Role dev có quyền SELECT prod table |
| **Mạng và egress** | Đường kết nối cho luồng chính | Quy tắc mặc định chặn đích production không cần thiết | Staging tự gọi DB prod hoặc gửi SMS thật |
| **Storage và database** | Kho và snapshot production | Kho synthetic, key và lifecycle riêng | Clone DB production vẫn trong staging |
| **Secrets/keys** | KMS/secrets/prod identities | Secrets test không dùng được ở production | Cùng API token vendor cho cả hai |
| **CI/CD** | Pipeline và quyền deploy production có gate | Runner, artifact, permission non-prod tách | Runner dev có thể đọc credential prod |
| **Observability** | Log dữ liệu thật có kiểm soát | Log test, không import log prod thô | Prod logs được copy vào dashboard QA |
| **Bên ngoài** | Vendor account/endpoint production | Sandbox account, recipient giả hoặc sink | Test dùng endpoint sản xuất của vendor |
| **Backup/DR** | Dữ liệu và retention production | Lab restore được xét riêng | Snapshot prod được mở cho mọi tester |
| **Bàn làm việc** | Truy cập production qua công cụ được kiểm soát | Dữ liệu local giả lập | Dump prod nằm trong Downloads của nhân viên |

**Cô lập logic có thể phù hợp trong một số kiến trúc**, nhưng phải chứng minh giới hạn truy cập, cấu hình, quyền, khả năng kiểm chứng và tác động nếu cấu hình sai. Với dữ liệu rủi ro cao, tách account/project, identity, key, network và storage rõ ràng thường làm ranh giới dễ kiểm soát hơn.

## 7. Sơ đồ kiến trúc tham chiếu

~~~mermaid
flowchart LR
    subgraph PROD["Production boundary"]
      PA["Production API"] --> PDB[("Production DB")]
      PA --> PQ["Production events"]
      PDB --> PB[("Protected backup")]
    end
    subgraph CONTROL["Approved data preparation"]
      R["Purpose + privacy review"]
      S["Synthetic generator /<br/>approved transformation"]
      V["Privacy & utility validation"]
      R --> S --> V
    end
    subgraph NONPROD["Non-production boundary"]
      QA["Dev / QA / Staging"] --> NDB[("Test dataset")]
      QA --> STUB["Stub / vendor sandbox"]
      QA --> NLOG["Test-only logging"]
    end
    PDB -.->|"Chỉ ngoại lệ được duyệt,<br/>ít dữ liệu, kiểm soát"| S
    V -->|"Dataset có lineage + TTL"| NDB
    QA -.->|"Không có truy cập prod mặc định"| PA
~~~

### Ý nghĩa của sơ đồ

- Dữ liệu test chuẩn đi từ **bộ tạo synthetic hoặc fixture**, không đi từ production.
- Nếu có một luồng chuẩn bị dữ liệu dựa trên production, nó là **pipeline riêng có phạm vi, điều kiện, người phê duyệt và kiểm soát xuất**.
- Việc biến đổi dữ liệu phải diễn ra **trước khi dữ liệu rời vùng tin cậy**; không copy bản thô sang staging rồi mới chạy script xóa trường.
- Sau biến đổi phải đánh giá rủi ro liên kết/tái nhận diện và giá trị dùng để test.
- Non-production không có credential hay route tới production theo cấu hình mặc định.
- Vendor sandbox cũng là **bên nhận dữ liệu**; không tự coi toàn bộ sandbox an toàn để gửi dữ liệu thật.

## 8. Phương pháp dữ liệu kiểm thử: chọn theo nhu cầu và rủi ro

### 8.1. Fixture nhân tạo

Một tập bản ghi được viết thủ công: học viên giả, lớp giả, đơn hàng giả, trường biên như chuỗi Unicode hoặc nhiều múi giờ. Dùng tốt cho unit test, logic API, quyền và regression. Dễ kiểm soát nhưng có thể chưa phản ánh phân phối phức tạp.

### 8.2. Synthetic data

Dữ liệu được sinh bằng quy tắc, mô hình hoặc trình tạo có kiểm soát **không dùng bản ghi thật trực tiếp**. Ví dụ một triệu sự kiện học giả với cấu trúc thời gian, lớp và trạng thái phù hợp. Nếu generator được huấn luyện trên dữ liệu cá nhân thật, **vẫn cần đánh giá nguy cơ ghi nhớ hoặc tiết lộ**; nhãn “synthetic” không tự chứng minh vô danh.

### 8.3. Masking

Thay thế các giá trị như email, điện thoại, tên bằng giá trị giả. Có hai yêu cầu dễ bị bỏ sót:

1. Tất cả các cột, bảng, file, log và khóa tham chiếu liên quan phải được xử lý, không chỉ bảng users.
2. Cần kiểm tra dữ liệu còn khả năng liên kết qua tổ hợp ngày sinh, mã vùng, lịch sử hoạt động, vị trí, thời gian hoặc ID hiếm.

**Masking không tự đồng nghĩa anonymization.** Một tập dữ liệu bị che tên nhưng còn tất cả hành trình vị trí vẫn có thể nhận diện cá nhân.

### 8.4. Tokenization và pseudonymization

Thay ID bằng token hoặc giá trị bút danh có thể giúp giữ liên kết giữa các bảng để test. Nếu còn bảng ánh xạ, khóa hoặc phương tiện liên kết, dữ liệu thường vẫn cần được quản trị như dữ liệu cá nhân. **Không để bảng ánh xạ nằm trong staging cùng bản dữ liệu đã token hóa** nếu không cần.

### 8.5. Aggregation và thống kê

Thay dữ liệu cấp người bằng số liệu tổng hợp, phân phối thời gian, phân loại theo nhóm. Phù hợp kiểm thử hiệu năng, dashboard hoặc thuật toán không cần record thật. Kiểm tra nhóm quá nhỏ và khả năng truy ngược từ dữ liệu phụ trợ.

### 8.6. Subsetting

Lấy ít hàng hơn **không làm dữ liệu trở nên vô danh**. Nếu lấy 100 hồ sơ thật ngẫu nhiên, vẫn là 100 hồ sơ cá nhân cần mục đích, điều kiện và bảo vệ phù hợp. Subset chỉ giảm số lượng tác động, không tự xóa rủi ro với từng người.

### Bảng so sánh nhanh

| Phương pháp | Giá trị kiểm thử | Rủi ro cần nhớ |
| --- | --- | --- |
| Fixture giả | Tốt cho logic, authorization, edge cases | Chưa bao phủ phân phối thực tế nếu thiết kế kém |
| Synthetic độc lập | Tốt cho volume, schema và kịch bản | Generator có thể tạo dữ liệu quá giống thật; vẫn cần QA |
| Synthetic học từ production | Có thể giữ đặc trưng thống kê | Nguy cơ nhớ/tái tạo record, mục đích dùng nguồn thật |
| Masking | Có thể giữ quan hệ schema | Quasi-identifier và bản sao thô còn tồn tại |
| Tokenization | Giữ join giữa bảng | Token/khóa ánh xạ có thể nhận diện lại |
| Aggregation | Tốt cho phân tích tổng hợp | Nhóm nhỏ và dữ liệu phụ có thể tiết lộ |
| Subset thật | Dữ liệu gần thực tế | Vẫn là dữ liệu cá nhân, dù số lượng ít |

## 9. Tạo dữ liệu synthetic có chất lượng mà không lộ dữ liệu thật

Một bộ test tốt không chỉ tạo tên “Nguyễn Văn A” và email demo. Nó cần mô phỏng **quan hệ và trường hợp biên** có tác động tới nghiệp vụ mà vẫn tránh dùng thông tin người thật.

### Ví dụ: một hệ thống học trực tuyến

| Tính chất | Cách tạo dữ liệu giả |
| --- | --- |
| Nhiều lớp | Sinh lớp và đăng ký học theo khóa ngoại nhất quán |
| Tiến độ | Mô phỏng các trạng thái not_started/in_progress/completed |
| Người có nhiều thiết bị | Mã thiết bị giả nhưng liên kết đúng account test |
| Câu trả lời Unicode | Chuỗi tiếng Việt có dấu, emoji, ký tự nhiều byte |
| Ngày giờ | Thử UTC, vùng giờ, thời gian chuyển ngày |
| Quyền chủ thể | Có case truy cập/xóa/sửa cho chủ thể giả |
| Phân vùng tenant | Tạo cùng record ID ở nhiều tenant để test isolation |
| Dữ liệu đa chủ thể | Một ticket có người mua, người nhận và nhân viên giả |
| Race/duplicate | Tạo event tới sai thứ tự, lặp message và trạng thái cũ |
| Retention | Bản ghi “đến hạn”, “chưa đến hạn” và “có hold hợp lệ” giả lập |

### Quy tắc cho các định danh giả

- Dùng namespace rõ là test, như tenant-demo, user-demo-001, ID không trùng với production.
- Với email, dùng miền được dự trữ cho ví dụ/kiểm thử theo chính sách và đảm bảo không phát email ra Internet thật.
- Với số điện thoại, không lấy số bất kỳ có thể thuộc người thật; dùng định danh giả hoặc sandbox sink không thực hiện cuộc gọi/SMS.
- Với địa chỉ, định danh, ảnh hoặc âm thanh, tránh lấy hồ sơ thật từ internet và gọi đó là “dữ liệu demo”.
- Nếu mock payload giống dữ liệu cá nhân, quản lý output và recipient để test không tự gửi ra ngoài.

**Dữ liệu giả vẫn cần kiểm soát tương tác:** Gửi một “đơn hàng giả” qua cổng thanh toán/giao vận thật có thể gây giao dịch hoặc side effect thật, dù payload không chứa dữ liệu thật.

## 10. Nhu cầu kiểm thử và chiến lược dữ liệu phù hợp

| Loại test | Điều cần chứng minh | Thiết kế dữ liệu |
| --- | --- | --- |
| Unit | Hàm hoạt động với input thường/biên | Fixture độc lập, không cần prod |
| Contract/API | Schema, authorization, errors | Payload synthetic và token test |
| Integration | Dòng giữa các service | Dataset synthetic liên kết khóa; stub/vendor sandbox |
| E2E | Hành trình người dùng | Tài khoản/đơn hàng test và sink thông báo |
| UAT | Người nghiệp vụ xác nhận chức năng | Kịch bản giả đủ thực tế, không dùng hồ sơ khách |
| Performance | Độ trễ, volume, hotspot | Synthetic theo phân phối đã kiểm tra |
| Migration | Tính tương thích, transform, integrity | Dataset synthetic có case phức tạp và kiểm tra checksum |
| Authorization | Sai tenant/IDOR, đặc quyền | Nhiều người/tenant giả, quyền khác nhau |
| Consent | DENIED/GRANTED/WITHDRAWN, version | State giả, duplicate và out-of-order |
| DSAR | Xem/sửa/xóa qua nhiều nơi | Subject giả với data lineage và bản sao mô phỏng |
| Retention | Tự xóa/giữ đúng hạn | Bản ghi giả với đồng hồ/điều kiện mô phỏng |
| Disaster recovery | Restore, integrity, không tái sinh dữ liệu | Snapshot thử; nếu dùng prod phải qua ngoại lệ riêng |
| Analytics/ML | Quy mô, phân phối và chất lượng | Aggregate/synthetic, đánh giá rủi ro model |

### Đừng để yêu cầu “gần production nhất” biến thành “dùng dữ liệu production”

Kiểm thử gần production về **kiến trúc và hành vi** có thể đạt được bằng cùng schema, phiên bản dịch vụ, cấu hình kỹ thuật tương đương và synthetic data đại diện. “Giống production” ở hạ tầng **không yêu cầu** sao chép danh tính, số điện thoại và lịch sử cá nhân của người dùng thật.

## 11. Phân loại và lập bản đồ dữ liệu vượt ranh giới

Một chính sách tách môi trường muốn có hiệu lực phải biết **nguồn nào có dữ liệu người thật** và đường nào có thể mang chúng sang không gian thử nghiệm.

### 11.1. Danh mục tối thiểu cần có

| Trường quản trị | Ví dụ | Ai xác nhận |
| --- | --- | --- |
| data_source_ref | DB học viên hoặc object store bài tập | Data Owner/Engineering |
| environment | prod, staging, dev, qa, sandbox | Platform/SRE |
| data_categories | Email, tiến độ, âm thanh, token | Data Owner/Privacy |
| subject_groups | Học viên, người giám hộ, giáo viên | Product/Privacy |
| purpose | Vận hành dịch vụ hoặc kiểm thử được đánh giá | Product/Privacy |
| upstream / downstream | API → queue → warehouse → notebook | Data Engineering |
| access_roles | Support, admin, CI worker, tester | Security/IAM |
| external_recipients | Vendor email/AI/analytics | Vendor Management/Privacy |
| permitted_test_data | Fixture, synthetic, tập biến đổi được duyệt | QA/Data |
| transfer_exception_ref | Hồ sơ ngoại lệ nếu có | Privacy/Approver |
| retention / deletion | Thời hạn, điều kiện và cơ chế kỹ thuật | Data Owner/Privacy/SRE |
| evidence | Test, audit, log truy cập, biên bản xóa | Security/QA/Ops |

### 11.2. Tìm nguồn sao chép ngoài dự kiến

- Các lệnh export thủ công từ BI, Admin console và dashboard.
- Backup/snapshot được mount sang dev/test hoặc DR lab.
- Kênh chia sẻ file, tài liệu, screenshot và video quay lỗi.
- Pipeline ETL/ELT đổi destination hoặc dùng chung data lake.
- Notebooks, cell outputs, model checkpoints và feature caches.
- CI artifacts, build cache, container image layer và terminal history.
- Công cụ observability copy raw request body vào môi trường QA.
- Third-party SDK trong staging dùng cùng API key/tenant production.
- Log support chứa file người dùng gửi và tài liệu xác minh danh tính.

**Data discovery là hoạt động liên tục:** Một inventory không đề cập tới file dump mới tạo hôm qua không có nghĩa file đó không tồn tại.

### 11.3. Mã dữ liệu để kiểm soát

Định danh dataset và mục đích giúp quản lý thay đổi. Ví dụ DS-LEARNER-PROGRESS không chỉ là một bảng; nó có thể gồm các bản sao downstream. Khi ai đó đề xuất copy một phần tiến độ sang sandbox, phải đánh giá **dataset và những trường thực sự mang theo**, kể cả metadata do công cụ tự động thêm.

## 12. Chuyển đổi dữ liệu phải diễn ra trong vùng tin cậy

Sai lầm thường gặp: “Copy raw production vào staging trước, rồi mới chạy script mask”. Trong khoảng giữa, dữ liệu đã bị nhân bản và có thể bị đọc, log, backup hoặc đồng bộ sang vendor ngoài mục đích.

### Pipeline chuẩn bị dữ liệu được kiểm soát

~~~mermaid
flowchart TD
    P["Protected production source"] --> Q["Approved extract scope<br/>purpose + fields + expiry"]
    Q --> T["Transform trong vùng tin cậy<br/>mask/drop/tokenize/synthesize"]
    T --> A["Privacy validation<br/>privacy risk + test utility"]
    A --> G{"Đạt các gate<br/>và phê duyệt?"}
    G -->|"Không"| X["Hủy output<br/>và xử lý lỗi an toàn"]
    G -->|"Có"| B["Export tối thiểu<br/>qua kênh có kiểm soát"]
    B --> N["Non-production isolated store"]
    N --> R["TTL + access review<br/>lineage + destruction"]
~~~

### Các điểm kiểm soát cụ thể

1. **Scope trước khi đọc:** Chọn cột, nhóm bản ghi và thời gian cần thiết; tránh SELECT * nếu không có lý do được duyệt.
2. **Identity có đặc quyền hạn chế:** Job chuẩn bị dữ liệu là workload được xác thực, không chạy bằng tài khoản admin của cá nhân.
3. **Transform trước egress:** Xóa hoặc biến đổi dữ liệu trong vùng có quyền production phù hợp; không đưa raw dump ra staging để xử lý.
4. **Quan hệ dữ liệu:** Giữ những khóa join cần test nhưng không giữ bảng ánh xạ định danh thật trong non-prod nếu không cần.
5. **Review rủi ro:** Xem nhóm nhỏ, trường hiếm, văn bản tự do, URL, thời gian, tọa độ và ID gián tiếp.
6. **Utility test:** Kiểm tra biến đổi còn giữ constraint/schema, cấu trúc và edge cases cần cho kiểm thử.
7. **Destination binding:** Chỉ xuất tới project, bucket, DB và recipient được duyệt, có identity scope.
8. **Audit tối thiểu:** Ghi mã nguồn, phạm vi, phiên bản transform, owner, thời hạn, kết quả mà không tạo bản sao PII trong log.
9. **Cleanup:** Dữ liệu tạm ở job, backup, log và nơi staging phải theo vòng đời được xác định.
10. **Thay đổi:** Khi thêm trường nhạy cảm hoặc thay schema, pipeline biến đổi phải được review lại trước khi xuất.

### Pipeline thất bại phải fail safely

Nếu một cột mới xuất hiện mà transform không biết xử lý, **không tự động giữ nguyên cột đó** rồi chuyển sang staging. Nên từ chối xuất hoặc chặn trường chưa được duyệt, tạo cảnh báo và yêu cầu cập nhật policy/schema.

## 13. Các lỗi nguy hiểm trong masking và giả ẩn danh

Một thuật toán thay email và họ tên có thể bỏ sót dữ liệu trong free-text, JSON, URL, ảnh, file đính kèm hoặc khóa ngoại.

### 13.1. Lỗi biến đổi không nhất quán

Database có bảng learners, enrollments, support_tickets, progress_events. Nếu learner_id được thay ngẫu nhiên từng bảng, test join thất bại. Nhưng nếu giữ nguyên learner_id production, việc kết hợp với log và các nguồn phụ có thể tái nhận diện.

**Giải pháp:** Một mapping thử được tạo/giữ trong vùng tin cậy với phạm vi hạn chế, tạo token nhất quán theo những quan hệ cần test. Không tự công bố dữ liệu đã “ẩn danh tuyệt đối” chỉ vì mapping bị giấu.

### 13.2. Lỗi trường văn bản tự do

Ticket có thể chứa “Tên em là..., số điện thoại..., địa chỉ...”. Chỉ mask cột requester_email không loại được PII trong description, attachment hoặc HTML body. Với dữ liệu tự do, **synthetic fixtures** thường an toàn hơn; nếu vẫn cần biến đổi, phải có đánh giá riêng và không coi regex là bảo đảm loại bỏ toàn bộ thông tin định danh.

### 13.3. Lỗi giá trị duy nhất

Những tổ hợp như vị trí hiếm + giờ đăng nhập + khóa học hiếm có thể nhận diện người, dù bỏ họ tên. Số lượng rất nhỏ ở một nhóm cũng làm phép tổng hợp có nguy cơ tiết lộ. Đánh giá rủi ro theo người có thể truy cập tập dữ liệu và nguồn phụ trợ của họ.

### 13.4. Lỗi sử dụng hash

Hash không có salt hoặc với không gian giá trị nhỏ (ví dụ một tập nhỏ số điện thoại) có thể bị đoán hoặc đối chiếu. HMAC với khóa được giữ riêng có thể giảm nguy cơ liên kết trong một số thiết kế nhưng **vẫn là kỹ thuật bút danh trong nhiều bối cảnh**, không tự chứng minh vô danh.

### 13.5. Lỗi che giá trị nhưng giữ metadata

EXIF ảnh, URL query, IP, user agent, crash report, message headers và ID thiết bị có thể mang dữ liệu nhận diện. Test cả những phần mà schema table không thể hiện.

### Checklist cho dataset biến đổi

- Các trường được phép đã được xác định trước khi extract.
- Tất cả bảng và bản ghi liên quan được xem xét theo lineage.
- Text/attachment/JSON/log/metadata không bị bỏ qua.
- Mapping bí mật không nằm chung nơi với dữ liệu test nếu không cần.
- Không còn raw production values trong output theo các test được thiết kế.
- Đã đánh giá khả năng tái nhận diện và phạm vi giới hạn của kết luận.
- Vẫn đủ chất lượng cho test mà nó được tạo ra.
- Có chủ sở hữu, ngày hết hạn, đường xóa và cách đối chiếu.

## 14. Identity và quyền truy cập: tách không chỉ theo tên môi trường

Môi trường non-production thường có nhiều tài khoản developer, tester, nhà thầu và service bot. Nếu cùng IAM role hoặc token có quyền production, ranh giới kỹ thuật dễ sụp đổ.

### Ma trận quyền minh họa

| Vai trò | Prod read | Prod write | Non-prod read/write | Ghi chú |
| --- | --- | --- | --- | --- |
| Developer thường | Không mặc định | Không | Theo scope môi trường dev | Debug production qua telemetry an toàn hoặc đường đặc biệt |
| QA | Không mặc định | Không | Theo dự án test được cấp | Không cần PII thật để thử quy trình |
| CI runner dev | Không | Không | Chỉ tài nguyên build/test | Không được đọc secret hoặc dump prod |
| Data engineer vận hành | Theo công việc đã duyệt | Theo công việc đã duyệt | Theo môi trường riêng | Identity tách, log/audit, review định kỳ |
| SRE production | JIT theo nhu cầu thực | JIT và phê duyệt phù hợp rủi ro | Tách quyền để tránh nhầm | Break-glass phải có guardrail và audit |
| Vendor tester | Không | Không | Sandbox được xác thực và giới hạn | Không cấp token prod |
| Job chuẩn bị dataset đặc biệt | Chỉ phần nguồn được duyệt | Không cần ghi vào prod nếu thiết kế cho phép | Chỉ ghi dataset đích được duyệt | Phê duyệt, scope, version và expiry |

**Không thể lấy bảng này làm chính sách tuyệt đối cho mọi tổ chức.** Mục tiêu là role và scope được xác định rõ, không cấp cùng một quyền rộng cho cả hai môi trường.

### Biện pháp ưu tiên

- Identity/workload account riêng cho production và non-production.
- Role theo quyền tối thiểu, tách read/write/export và thao tác destructive.
- MFA, SSO, JIT/just-enough-administration cho quyền nhạy cảm khi phù hợp.
- Review quyền của nhân viên chuyển nhóm và nhà thầu hết hợp đồng.
- Không dùng shared administrator account hoặc long-lived token đa môi trường.
- Không để developer có thể tự duyệt request copy production của chính mình khi rủi ro cao.
- Ghi nhật ký truy cập tập trung có phạm vi/retention phù hợp, không log raw PII thừa.

### Hãy bảo vệ cả đường khẩn cấp

Break-glass access phục vụ vận hành có thể cần tồn tại, nhưng phải giới hạn người, thời gian, mục đích, phạm vi, cách giám sát và review sau sự kiện. Không dùng “khẩn cấp” như đường chính để sao chép dữ liệu người dùng sang laptop.

## 15. Network và egress: ngăn kết nối hai chiều ngoài ý định

### Rủi ro từ kết nối vô tình

- Một script chạy staging dùng hostname database production do cấu hình fallback.
- Service ở dev có tuyến mạng tới prod và credential đủ quyền.
- Webhook sandbox trỏ ngược về endpoint thật của doanh nghiệp.
- Staging gửi email/SMS đến người dùng thật vì dùng cùng API key vendor.
- API bên ngoài nhận dữ liệu test cùng tenant production và tự trộn hai luồng.

### Các lớp kiểm soát

| Lớp | Đề xuất |
| --- | --- |
| Project/VPC/Network | Segmentation, route control và giới hạn truy cập theo nhu cầu |
| DNS/config | Endpoint theo môi trường được kiểm tra, không fallback sang prod |
| Firewall/egress | Chỉ đích cần thiết, quan sát destination drift |
| Workload identity | Service được cấp riêng theo môi trường |
| Application gate | Environment binding tại API, tenant/purpose/recipient allowlist |
| Vendor integration | Account sandbox riêng, test sink, credential không có quyền prod |
| Monitoring | Cảnh báo khi non-prod gọi production hoặc dịch vụ thật ngoài dự kiến |

### Mặc định chặn không phải “ngắt Internet toàn bộ”

Một số môi trường cần tải dependency, chạy test bảo mật hoặc truy cập dịch vụ ngoài. Hãy cho phép **những đích và thao tác được chứng minh cần thiết**, không mở toàn bộ production network vì tiện lợi. Biện pháp cần tính tới DNS, proxy, SaaS, service mesh và quyền cloud chứ không chỉ dải IP.

## 16. Secrets, khóa mã hóa và cấu hình môi trường

### 16.1. Tách bí mật bằng đường kỹ thuật

Production và non-production cần những credential có phạm vi riêng khi có thể: DB, object storage, KMS, API token, client secret OAuth, email/SMS provider, webhook signing key, service-to-service identity và secret quản trị.

**Không:** Đặt tất cả trong cùng file config rồi chọn biến ENV=staging. Một lỗi chọn biến hoặc logging có thể lộ khóa production.

**Nên:** Sử dụng secret manager/vault với identity và policy riêng; CI runner không được đọc secrets của production nếu không thuộc một pipeline deploy prod có quyền và gate hợp lệ.

### 16.2. Khóa mã hóa

Không dùng một khóa có thể giải mã cả production và staging nếu kiến trúc có thể tách. Những dataset biến đổi hoặc backup có dữ liệu thật vẫn cần quản lý khóa nghiêm túc. Không coi “mã hóa ở staging” là lý do mặc định được đưa dữ liệu thật sang đó.

### 16.3. Phân tách cấu hình

| Cấu hình | Cảnh báo |
| --- | --- |
| DATABASE_URL | Có thể trỏ nhầm production |
| STORAGE_BUCKET | Bucket test có thể trỏ cùng kho thật |
| EMAIL_API_KEY | Có thể gửi thư thực khi chạy test |
| TELEMETRY_TOKEN | Dữ liệu dev có thể đi vào workspace prod hoặc ngược lại |
| CALLBACK_BASE_URL | Webhook đích có thể nhận dữ liệu hoặc thao tác thật |
| AI_PROVIDER_KEY | Request test có thể lưu trong tài khoản/dự án thật |
| KMS_KEY_ID | Token prod có thể mở kho dữ liệu thật |
| FEATURE_FLAGS | Có thể bật job/SDK thu ngoài điều kiện |

Kiểm tra cấu hình tự động trước deploy, giám sát secret drift và test chủ động rằng credential non-prod **không** thao tác được production.

## 17. CI/CD và IaC: cô lập phải có thể tái tạo

### 17.1. CI runner không phải nơi tin cậy mặc định

CI/CD thường chạy code từ nhiều nhánh, cộng tác viên và dependency. Nếu runner có credential đọc prod DB hoặc chứa production dump làm fixture, một lỗi dependency hoặc script test có thể tiết lộ dữ liệu.

### 17.2. Control cần áp dụng

1. Runner theo trust level; job từ pull request không có quyền đọc secret prod.
2. Production deploy có quyền và approval riêng, không dùng chung token dev.
3. Test data generator chạy tạo synthetic fixture, không kéo prod record tự động.
4. Build artifact, logs, cache và test reports có lifecycle/TTL và không chứa PII thật.
5. Container image, code repository, docs và notebook không chứa dump hoặc config secret.
6. IaC guardrail để ngăn public bucket, network path không cần và quyền quá rộng.
7. Có automated test kiểm tra credential non-prod bị từ chối tại prod.
8. Pipeline dùng sandbox endpoint, không gọi payment/email/SMS production theo mặc định.
9. Nếu chạy migration trên production, tách pipeline cùng gate và quyền rõ; thử trên synthetic trước.
10. Review thay đổi cấu hình, version và đường phát hiện drift sau release.

### 17.3. Git và artifact là môi trường lưu dữ liệu

Một file CSV chứa hồ sơ khách vô tình commit vào repository có thể xuất hiện trong lịch sử Git, fork, cache hoặc bản sao. Xóa file khỏi working tree **không có nghĩa đã thu hồi mọi bản sao**. Khi phát hiện, cần kích hoạt quy trình đánh giá sự cố và remediation phù hợp thay vì chỉ revert commit.

### Ví dụ policy-as-code ở mức nguyên tắc

~~~yaml
environment_class: "non-production"
default_dataset_policy: "synthetic_only"
required_isolation:
  separate_workload_identity: true
  deny_production_secrets: true
  deny_default_production_db_route: true
  vendor_sandbox_credentials: true
  no_public_test_data_storage: true
  audit_dataset_exports: true
  protect_ci_artifacts: true
exceptions:
  real_data_transfer: "requires_approved_process"
  automatic_expiry_and_cleanup: true
release_checks:
  fail_if_production_endpoint_in_test_config: true
  fail_if_unapproved_data_fixture_detected: true
  verify_cross_environment_permissions: true
~~~

Đây là mẫu yêu cầu, **không phải cấu hình có thể đưa trực tiếp vào một công cụ IaC cụ thể**. Cần hiện thực bằng guardrail/hạ tầng và test đúng nền tảng sử dụng.

## 18. Logging và observability: đường rò rỉ dễ bị xem nhẹ

Các công cụ quan sát thường nhận nhiều metadata hơn đội phát triển mong muốn: URL, IP, request body, stack trace, session ID, user ID, nội dung của field có lỗi.

### Bốn tình huống

**A. Sao chép log production sang dev:** Log chứa dữ liệu người dùng thật được nhập vào hệ thống nhiều tester có quyền đọc.

**B. Dùng chung workspace telemetry:** Event prod và dev bị trộn, làm analyst xem dữ liệu không đúng phạm vi hoặc dashboard demo chứa thông tin thật.

**C. Exception logging:** Khi validation lỗi, middleware serialize toàn bộ body, kể cả dữ liệu thừa không bao giờ được lưu vào database chính.

**D. Debug session recording:** Công cụ quay lại hành vi người dùng hoặc chụp màn hình từ staging nhưng tester đang dùng tài khoản production có dữ liệu thật.

### Cách xử lý

- Tách project/workspace/tenant telemetry và token ingest theo môi trường.
- Hạn chế record payload, URL query, cookies, headers, form fields và attachments.
- Bảo vệ và giới hạn quyền đọc dữ liệu telemetry như một nguồn dữ liệu cá nhân.
- Không copy log thô để tái tạo lỗi khi có thể dùng redacted event, correlation ID hoặc synthetic reproduction.
- Tự động test bằng chuỗi canary giả để phát hiện PII bị ghi trong nhánh lỗi.
- Có retention, access review, security monitoring và deletion process tương ứng.

**Quan trọng:** Một giá trị hash trong log vẫn có thể là identifier có khả năng liên kết, đặc biệt khi dùng ổn định xuyên dịch vụ. Không tự gọi toàn bộ audit metadata là vô danh.

## 19. Tích hợp vendor và sandbox bên ngoài

Một nhà cung cấp có thể cung cấp môi trường sandbox để developer thử API, nhưng điều đó **không đồng nghĩa được phép đưa dữ liệu thật vào**. Sandbox của vendor là một bên nhận có quyền, mục đích, vùng lưu, retention, subprocessor và cách xử lý sự cố cần được hiểu.

### 19.1. Phân biệt endpoint và account

| Thành phần | Production | Sandbox/Test |
| --- | --- | --- |
| API credentials | Credential và scope cho dịch vụ thật | Credential thử nghiệm riêng |
| Tenant/account | Tài khoản vận hành chứa dữ liệu thật | Tenant thử được tạo theo chính sách |
| Recipient | Người nhận thực của nghiệp vụ | Test sink, inbox hoặc stub không gửi bên ngoài |
| Dataset | Chỉ trường cho mục đích được duyệt | Synthetic/test records |
| Webhook | Callback xử lý sự kiện thật | Callback cô lập, không ghi vào prod |
| Billing/side effect | Có thể phát sinh thanh toán/gửi hàng | Chế độ test phải chứng minh không tạo side effect thật |
| Logs | Metadata production hạn chế | Test logs không lẫn production payload |

### 19.2. Năm câu hỏi trước khi bật sandbox

1. Vendor dùng dữ liệu sandbox cho những mục đích nào; có lưu để training/analytics không?
2. Dữ liệu test có tự chuyển vào production vendor hay dùng chung kho/log không?
3. Có subprocessor, hỗ trợ từ xa hoặc vị trí xử lý nào khác?
4. Có khả năng tạo side effect thật như SMS, email, thanh toán hoặc giao hàng không?
5. Có API xóa và cơ chế kết thúc sandbox project không?

**Kiểm thử API thanh toán:** Chỉ dùng card/transaction test chính thức của nhà cung cấp trong sandbox được xác định; không dùng thẻ thanh toán thật của người dùng hay tổ chức để “thử một giao dịch nhỏ” nếu không có quy trình hợp lệ riêng.

### 19.3. Khi phát hiện cấu hình trỏ nhầm endpoint thật

Chặn traffic mới, thu hồi credential bị sử dụng sai nếu cần, xác định request nào đã đi tới vendor, dataset/subject bị ảnh hưởng, đánh giá nghĩa vụ và khắc phục theo quy trình sự cố. Đừng chỉ sửa URL rồi coi như dữ liệu chưa từng được gửi.

## 20. Debug lỗi production mà không cần dump production vào máy cá nhân

Một lỗi hiếm chỉ xảy ra với một bản ghi cụ thể; nhóm kỹ thuật muốn export hồ sơ đó về laptop để dễ tái tạo. Trước khi làm, hỏi **đã thử những phương án ít dữ liệu hơn chưa?**

### Thứ tự ưu tiên chẩn đoán

1. Dùng telemetry/tình trạng lỗi có metadata tối thiểu và correlation ID.
2. Tái tạo trên dữ liệu synthetic dựa theo **cấu trúc lỗi**, không lấy nội dung cá nhân thật.
3. Dùng fixture mô phỏng trường hợp biên: ký tự lạ, giá trị thiếu, chuỗi quá dài, quan hệ bảng bất thường.
4. Chạy diagnostic trong production với quyền và query hẹp, không tạo export không cần thiết.
5. Dùng công cụ hỗ trợ đã phân quyền như read-only view, masked viewer hoặc một job xác minh kết quả tại chỗ.
6. Nếu vẫn không đủ, mở **quy trình ngoại lệ** với bằng chứng nhu cầu, điều kiện, scope và kế hoạch xóa.

### Ví dụ: lỗi parse tên Unicode

Không cần lấy 100.000 tên thật để tìm lỗi với ký tự tổ hợp. Tạo fixture Unicode như một chuỗi có dấu, ký tự ghép, emoji và khoảng trắng. Thử parse, normalize, sort và giới hạn độ dài trên dữ liệu nhân tạo.

### Ví dụ: một record có quan hệ bất thường

Nếu lỗi do một người học vừa thuộc nhiều khóa vừa có trạng thái hủy đăng ký, hãy tái tạo **đồ thị quan hệ** trên user-demo thay vì copy email, IP và toàn bộ lịch sử thực. Nếu phải xem dữ liệu nguồn để xác định mẫu quan hệ, truy cập tại chỗ bởi người có quyền trong thời gian cần thiết thường ít rủi ro hơn export.

### Không chụp screenshot bừa bãi

Một ảnh màn hình production chứa tên, địa chỉ, điểm, hồ sơ sức khỏe hoặc ticket có người thứ ba vẫn là bản sao dữ liệu cá nhân. Khi ghi issue, dùng nội dung giả/che phù hợp và kiểm tra metadata/attachment. Không tải ảnh lên công cụ issue bên ngoài chưa được đánh giá.

## 21. Data engineering, BI và ML experiment

Không gian làm việc phân tích thường có xu hướng linh hoạt: một analyst có thể export CSV, kết nối notebook, dựng dashboard thử hoặc chia sẻ model. **Tự phục vụ dữ liệu không đồng nghĩa tự do nhân bản dữ liệu cá nhân**.

### 21.1. Data warehouse không phải bản staging tự do

Nếu warehouse có dữ liệu production, nó thuộc phạm vi xử lý thực và cần kiểm soát theo mục đích, quyền và retention tương ứng. Tạo schema dev trong cùng warehouse **không tự tách dữ liệu** nếu analyst vẫn có thể query bảng prod rồi lưu copy vào schema mới.

### 21.2. Notebook và artifact

Kiểm tra:

- Dataset mount, token truy cập và nơi notebook chạy.
- Cell output có in sample rows chứa PII hay không.
- Auto-save, checkpoint, notebook history và git sync.
- Feature store hoặc vector database có giữ identifier liên kết không.
- Dữ liệu dùng làm embedding, prompt và evaluation output.
- Model artifact có khả năng ghi nhớ hoặc tiết lộ dữ liệu nguồn không.
- Hệ thống MLOps có đẩy artifact sang registry hoặc vendor chưa được duyệt không.

### 21.3. Synthetic model không tự vô danh

Một mô hình tạo dữ liệu synthetic được huấn luyện trên hồ sơ thật có thể tiết lộ các ví dụ đã thấy, nhất là mẫu rất hiếm hoặc mô hình overfit. Cần đánh giá privacy risk, độ giống record, khả năng suy luận hoặc trích xuất trong phạm vi phù hợp, cùng mục đích xử lý nguồn thật. Không coi nhãn synthetic là chứng chỉ ẩn danh.

### 21.4. Kiến trúc dữ liệu phân tích an toàn hơn

Với yêu cầu chỉ kiểm tra dashboard:

**Production analytics → dữ liệu tổng hợp/đặc trưng đã review → generator synthetic → dashboard test**.

Không cần cung cấp bảng sự kiện chi tiết cấp người cho mọi analyst hoặc môi trường BI thử nghiệm. Khi có nhu cầu nghiên cứu thực dùng dữ liệu cá nhân, đánh giá đó là **hoạt động riêng** với quyền, điều kiện, hạ tầng và retention phù hợp; không gọi nó là “non-prod nên nhẹ hơn”.

## 22. Quyền chủ thể, retention và dữ liệu trong môi trường thử nghiệm

Một lỗi quan trọng xảy ra khi người dùng yêu cầu xóa hồ sơ, production đã xử lý nhưng bản sao dữ liệu thật trong staging vẫn tồn tại. Dữ liệu bị giữ ngoài hệ thống chính có thể bị bỏ sót vì tổ chức xem nó chỉ là test data.

### 22.1. Thực hiện quyền phải xét những bản sao thực

Nếu một bản sao non-production **vẫn chứa dữ liệu cá nhân có liên kết đến chủ thể**, cần xem nó trong bản đồ dữ liệu và quy trình quyền phù hợp: định vị, đánh giá, áp dụng xóa/sửa/hạn chế hoặc ngoại lệ theo luật và mục đích.

| Loại dữ liệu non-prod | Cần quản trị thế nào? |
| --- | --- |
| Synthetic độc lập, không gắn người thật | Không xử lý như bản ghi người thật chỉ vì cùng định dạng; vẫn có lifecycle và bảo mật |
| Fixture tự tạo với email test | Bảo vệ kênh gửi và không tạo side effect thật |
| Bút danh từ production còn khả năng liên kết | Xem rủi ro và nghĩa vụ như dữ liệu có thể liên quan cá nhân |
| Masked snapshot còn quasi-identifiers | Không tự cho là vô danh; kiểm tra và quản lý phạm vi |
| Raw production dump được phê duyệt tạm thời | Có lineage/owner/TTL, áp dụng quyền và xóa trong phạm vi phù hợp |
| Logs có dữ liệu thật | Xem như nguồn dữ liệu cá nhân, retention và truy cập riêng |

### 22.2. Không giữ bản sao vô thời hạn

Thời hạn cho một dataset thử phải gắn với **mục đích test và các điều kiện pháp lý/kiểm soát áp dụng**. Một vòng đời có thể là: tạo → dùng → khóa/đóng → xóa dữ liệu tạm → kiểm tra các bản sao liên quan → giữ metadata audit tối thiểu theo chính sách. Không tự đặt một thời hạn cố định cho mọi loại dữ liệu và quốc gia.

### 22.3. Khi production đã xóa nhưng staging snapshot cũ được restore

Nếu staging dùng dữ liệu cá nhân từ production, restore backup có thể tái tạo thông tin đã xử lý xóa hợp lệ. Cần **restore guard**: kiểm tra trạng thái dữ liệu, áp dụng các quyết định xóa/hạn chế cần thiết trước khi cho môi trường dùng, hoặc tránh restore dữ liệu thật bằng thiết kế synthetic.

### 22.4. Giảm nhu cầu xử lý quyền bằng cách không sao chép từ đầu

Một lợi ích thực tế lớn của dữ liệu synthetic độc lập là giảm số nơi có dữ liệu người thật. **Data minimization ở bước tạo dataset** thường rẻ và đáng tin cậy hơn chuỗi công cụ tìm/xóa các bản sao test phát sinh tự do sau đó.

## 23. Quy trình ngoại lệ khi thật sự cần dữ liệu production

Có những trường hợp khó tái tạo lỗi trên synthetic: dữ liệu quan hệ hiếm, migration có rủi ro cao, tái hiện tình trạng chất lượng dữ liệu, điều tra sự cố cụ thể. **Ngoại lệ không phải quyền mặc định** và phải được đánh giá trước khi chuyển dữ liệu.

### Chín bước thực hiện có kiểm soát

1. **Mô tả mục đích cụ thể:** Lỗi/vấn đề nào, tiêu chí thành công và vì sao không thể xử lý bằng synthetic?
2. **Đánh giá phương án thay thế:** Fixture, biến đổi, tổng hợp, query tại chỗ, hỗ trợ production có giám sát.
3. **Xác định dữ liệu tối thiểu:** Dataset, trường, bản ghi, nhóm chủ thể, thời gian, loại dữ liệu nhạy cảm.
4. **Privacy/Legal review:** Điều kiện xử lý, nghĩa vụ minh bạch/quyền, yêu cầu ngành, chuyển dữ liệu nếu có.
5. **Security/Data/Infrastructure review:** Truy cập, cô lập môi trường, masking, khóa, kênh, egress, logging, rủi ro thứ cấp.
6. **Phê duyệt có thẩm quyền:** Người quyết định đúng phạm vi, tách phê duyệt khỏi người thực thi ở trường hợp rủi ro cao.
7. **Chuẩn bị và chuyển có kiểm soát:** Transform trước egress, identity tạm thời, destination allowlist, mã tham chiếu và kiểm tra output.
8. **Giới hạn thời hạn và theo dõi:** Expiry, owner, giám sát truy cập, phát hiện bản sao ngoài danh sách, điều kiện tạm ngừng.
9. **Xóa/thu hồi và xác minh:** Hết nhu cầu thì hủy bản tạm, artifact, credential, đối chiếu bằng chứng và đóng yêu cầu.

### Hồ sơ tối thiểu của một ngoại lệ

| Trường | Câu hỏi |
| --- | --- |
| exception_id | Có thể truy vết quyết định không? |
| business_justification | Vì sao cần dữ liệu này? |
| alternatives_attempted | Đã thử synthetic/fixture/at-source debug chưa? |
| source_scope | Những bảng, cột, bản ghi, thời gian nào? |
| transformation_plan | Biện pháp giảm dữ liệu, masking và rủi ro còn lại? |
| recipient_environment | Dữ liệu sẽ vào project/account/vùng nào? |
| actor/access | Ai có quyền và trong bao lâu? |
| legal_privacy_review | Điều kiện và quyền/retention được đánh giá ra sao? |
| security_controls | Network, IAM, key, log, copy restriction? |
| approver | Ai có thẩm quyền đồng ý trong phạm vi này? |
| created_at / expires_at | Khi nào việc dùng được phép bắt đầu và chấm dứt? |
| deletion_evidence | Bằng chứng đã xóa và xử lý bản sao? |
| residual_risk | Điều chưa thể loại bỏ và người chịu trách nhiệm? |

### Những yêu cầu không đủ để phê duyệt

“Chúng tôi cần dữ liệu thật vì bug khó”, “đã mã hóa ổ đĩa”, “mọi người đều là nhân viên nội bộ” hoặc “chỉ dùng 3 ngày” đều **không tự thay thế** đánh giá mục đích, phạm vi, quyền, data flow và bảo vệ.

### Ngoại lệ không thể hợp thức hóa điều trái luật

Người chấp nhận rủi ro vận hành không có quyền miễn những điều kiện xử lý bắt buộc theo pháp luật. Nếu dữ liệu không được phép dùng cho mục đích kiểm thử đó, phương án đúng là **không thực hiện luồng** hoặc thay thiết kế, không ký một mẫu waiver nội bộ.

## 24. Mẫu yêu cầu ngoại lệ dữ liệu production

Ví dụ sau **chỉ có dữ liệu giả lập**, chưa phải biểu mẫu pháp lý hay phê duyệt thật.

~~~yaml
exception_id: "EXC-PROD-DATA-DEMO-003"
requester_role: "Data Platform Engineer"
business_owner: "Learning Product"
source_environment: "production"
target_environment: "isolated-test-project"
purpose: "Tái hiện lỗi join giữa tiến độ và đăng ký học"
reason_synthetic_not_sufficient:
  status: "requires_written_evidence"
  alternatives:
    - "synthetic_graph_with_edge_cases"
    - "diagnostic_query_at_source"
data_scope:
  dataset_refs:
    - "DS-COURSE-PROGRESS"
    - "DS-ENROLLMENTS"
  approved_fields: []
  excluded_by_default:
    - "name"
    - "email"
    - "phone"
    - "free_text"
    - "device_identifiers"
  subject_scope: "not_yet_approved"
transform:
  run_inside_trusted_boundary: true
  transformation_version: "pending"
  linkage_risk_assessment: "pending"
access_and_isolation:
  tenant_project: "isolated-test-project"
  time_bound_identity: true
  prohibit_vendor_egress: true
  no_local_laptop_copies: true
  no_raw_pii_in_logs: true
  encrypt_and_audit_access: true
approval:
  privacy_legal: "PENDING"
  security: "PENDING"
  data_owner: "PENDING"
  risk_approver: "PENDING"
effective_at: null
expires_at: null
cleanup:
  delete_dataset_and_intermediate_files: true
  revoke_temporary_access: true
  inspect_backup_and_artifacts: true
  deletion_evidence_ref: "PENDING"
release_gate:
  allow_live_data_transfer: false
~~~

### Diễn giải

- **approved_fields trống** đồng nghĩa chưa được cấp quyền xuất, không phải SELECT *.
- **PENDING** là trạng thái cần giải quyết, không phải hình thức phê duyệt tự động.
- **expires_at null** nghĩa là chưa được duyệt khoảng thời gian, không có quyền giữ vô hạn.
- **no_local_laptop_copies** giảm khả năng thất lạc, nhưng phải kiểm tra cả lịch sử notebook, artifact và các dịch vụ cloud được dùng.
- **deletion_evidence_ref** trỏ tới chứng cứ được phân quyền, không chứa bản dump.

## 25. Pseudocode: cổng cấp dữ liệu test theo chính sách

Giả mã minh họa cách phân quyền và yêu cầu điều kiện trước khi cho xuất một tập dữ liệu. Hệ thống thật cần thêm xác thực, transaction, kiểm soát thay đổi, khả năng audit và kiểm thử phù hợp.

~~~typescript
type DataRequest = {
  sourceEnvironment: "production" | "non-production";
  targetEnvironment: "non-production";
  datasetId: string;
  fields: string[];
  purposeId: string;
  targetProjectId: string;
  exceptionId?: string;
};

type Decision =
  | { kind: "ALLOW_SYNTHETIC" }
  | { kind: "ALLOW_RESTRICTED"; approvalVersion: number }
  | { kind: "BLOCK"; reason: string };

async function evaluateDataRequest(
  actor: VerifiedWorkloadIdentity,
  request: DataRequest
): Promise<Decision> {
  if (!await isAuthorizedForProject(actor, request.targetProjectId)) {
    return { kind: "BLOCK", reason: "INVALID_TARGET_OR_ACTOR" };
  }

  if (request.sourceEnvironment === "non-production") {
    const classification = await classifyApprovedTestDataset(
      request.datasetId
    );
    if (classification !== "SAFE_SYNTHETIC") {
      return { kind: "BLOCK", reason: "TEST_DATA_UNVERIFIED" };
    }
    return { kind: "ALLOW_SYNTHETIC" };
  }

  // Không tự cho phép đưa production data vào non-prod.
  if (!request.exceptionId) {
    return { kind: "BLOCK", reason: "PRODUCTION_TRANSFER_NOT_APPROVED" };
  }

  const approval = await loadActiveSignedException(request.exceptionId);
  if (!approval || !approval.covers(request) ||
      !approval.isWithinApprovedWindow()) {
    return { kind: "BLOCK", reason: "EXCEPTION_SCOPE_OR_TTL_INVALID" };
  }

  if (!request.fields.every(
    f => approval.approvedFields.includes(f)
  )) {
    return { kind: "BLOCK", reason: "FIELD_OUTSIDE_APPROVAL" };
  }

  if (!await verifyIsolationAndTransformPolicy(
    actor, request, approval
  )) {
    return { kind: "BLOCK", reason: "CONTROLS_NOT_VERIFIED" };
  }

  return {
    kind: "ALLOW_RESTRICTED",
    approvalVersion: approval.version
  };
}

// Sau ALLOW_RESTRICTED:
// 1. Đọc tối thiểu nguồn trong vùng tin cậy.
// 2. Biến đổi và kiểm chứng TRƯỚC khi xuất.
// 3. Ràng buộc phiên bản phê duyệt để tránh race.
// 4. Dùng identity, recipient, TTL được duyệt.
// 5. Ghi metadata/audit; lập lịch cleanup và xác minh.
~~~

### Những gì pseudocode không bảo đảm

Không có lời giải sẵn cho đánh giá tính ẩn danh, cơ sở pháp lý, các ngoại lệ, kiểm tra chất lượng masking, tuyến mạng, quyền cloud hoặc race condition. Cổng này phải được thiết kế cùng **Privacy/Legal, Security, Data Owner, Platform và QA**. Không dùng đoạn ví dụ để cấp quyền tự động ngoài môi trường được kiểm soát.

## 26. Khi có sự cố lộ dữ liệu production trong non-production

Giả sử một developer phát hiện file prod-users.csv đã được upload vào bucket QA và link tạm gửi qua công cụ chat. Không đủ nếu chỉ xóa file ở bucket.

### Quy trình ứng phó mười bước

1. **Ghi nhận:** Tạo incident/case, thời điểm phát hiện, ai đang xử lý và phạm vi chưa rõ.
2. **Containment:** Ngăn chia sẻ hoặc đọc tiếp, khóa URL/credential và tạm dừng pipeline liên quan.
3. **Bảo vệ bằng chứng cần thiết:** Không sao chép thêm toàn bộ file; dùng metadata và quyền hạn thích hợp.
4. **Xác định nguồn và dữ liệu:** Tập trường, chủ thể, độ nhạy cảm, số lượng ước tính có căn cứ.
5. **Định vị mọi bản sao:** CI artifact, Git history, snapshot, log, máy cá nhân, cloud drive, vendor.
6. **Kiểm tra truy cập thực tế:** Dựa trên audit/log có sẵn, nêu rõ những khoảng thời gian không có dữ liệu chứng minh.
7. **Chuyển Privacy/Legal:** Đánh giá quyền cá nhân, hậu quả và nghĩa vụ thông báo/báo cáo theo khung áp dụng.
8. **Xử lý và xác minh:** Xóa/thu hồi/khắc phục các bản sao theo phương án; theo dõi điểm còn mở.
9. **Sửa nguyên nhân gốc:** Cô lập role, pipeline, code review, artifact retention và guardrail.
10. **Đối chiếu/đóng:** Hồ sơ nêu phần đã xác minh, giới hạn, residual risk và người chịu trách nhiệm.

### Những kết luận cần tránh

- “Không có ai tải xuống” khi access logging không được bật đầy đủ.
- “Đã xóa” khi chỉ xóa một object nhưng bản sao khác vẫn tồn tại.
- “Dữ liệu đã mã hóa nên không có rủi ro” khi khóa cũng bị lộ hoặc người có quyền đã đọc.
- “Là môi trường nội bộ nên không cần điều tra” khi có bên ngoài hoặc nhân viên không có nhu cầu truy cập.

### Phối hợp

Security điều tra kỹ thuật và containment; Platform/Data xác định đường dữ liệu và sửa; Privacy/Legal xác định nghĩa vụ; Business Owner đánh giá hoạt động; SRE và Vendor Management theo dõi hạ tầng/bên nhận. RACI chính thức phải ghi ai có quyền phê duyệt quyết định và ai theo dõi đóng việc.

## 27. Vận hành backup và disaster recovery không làm mờ ranh giới

**Diễn tập khôi phục** là hoạt động hữu ích cho tính sẵn sàng, nhưng nếu restore production vào một lab có quyền rộng hơn thì có thể tạo rủi ro quyền riêng tư mới.

### Ba mô hình diễn tập

| Mô hình | Ưu tiên/điều kiện |
| --- | --- |
| DR bằng synthetic data | Ưu tiên cho nhiều phép kiểm thử backup/restore và vận hành |
| DR trong vùng production/protected boundary | Có thể cần với kiểm tra hồi phục thật, quyền và kiểm soát tương ứng |
| DR trên non-prod dùng bản sao thật | Ngoại lệ cần scope, mục đích, đánh giá, phê duyệt, TTL và kế hoạch xóa |

### Các biện pháp tránh rủi ro

- Không dùng backup production làm “bộ seed data” thường trực cho staging.
- Khi restore dữ liệu thật, áp dụng phân quyền và chính sách bảo vệ theo **mức dữ liệu**, không theo nhãn lab.
- Hạn chế outbound để không gửi thông báo hoặc webhook thật sau restore.
- Kiểm soát test accounts và các secrets đã có trong snapshot.
- Xem xét quyết định xóa/hạn chế đã phát sinh sau thời điểm tạo snapshot.
- Test việc làm sạch snapshot, cache, file export và ảnh/log sau diễn tập.
- Ghi biên bản phạm vi đã kiểm chứng và phần có giới hạn kỹ thuật.

### Test phục hồi quan trọng

Tạo một bản ghi test có trạng thái xóa/hạn chế sau khi snapshot được tạo, chạy restore trong môi trường phù hợp, kiểm tra bản ghi đó **không được đưa vào hoạt động xử lý trái trạng thái mới**. Với dữ liệu thật, quy tắc cụ thể cần được quyết định theo luật và hệ thống, không chỉ một trường isDeleted.

## 28. Case study A — Staging của ứng dụng đặt hàng gửi SMS thật

### Bối cảnh

Một sàn thương mại điện tử dùng staging để thử quy trình giao hàng. Đội phát triển clone các đơn hàng production vào staging, thay tên người mua nhưng **quên biến đổi số điện thoại người nhận**. Staging dùng cùng SMS provider account với production. Khi chạy E2E, hàng trăm tin “Đơn của bạn đã được xác nhận” được gửi đến người nhận thật.

### 28.1. Phân tích nguyên nhân

| Thành phần | Lỗi quản trị/kỹ thuật | Hậu quả |
| --- | --- | --- |
| Nguồn dữ liệu | Clone production không có phê duyệt và field minimization | Dữ liệu người nhận thật lọt sang staging |
| Masking | Chỉ thay tên, bỏ trường điện thoại trong đơn hàng | PII vẫn liên kết được với người thật |
| Credential | SMS prod và test dùng chung | Tác vụ thử tạo side effect thật |
| Egress | Không chặn staging gửi đến endpoint/tenant production | Không có lớp phòng vệ bổ sung |
| Observability | Không cảnh báo lượng SMS bất thường từ staging | Phát hiện muộn |
| Retention | Không rõ snapshot staging được giữ bao lâu | Rủi ro lặp lại |

### 28.2. Phương án thiết kế đúng hơn

1. Dùng đơn hàng synthetic chứa người mua/người nhận giả và trạng thái giao vận giả.
2. Tách credential, tenant và endpoint vendor cho môi trường test.
3. Dùng SMS sink hoặc stub không thực hiện gửi tin thật.
4. Ràng buộc environment ở API gateway và deny egress tới kênh prod.
5. Tạo test automatic kiểm tra không có giá trị liên hệ thật trong dataset.
6. Đảm bảo nếu cấu hình sai ở một lớp, lớp còn lại vẫn chặn side effect.
7. Khi sự cố đã xảy ra, điều tra phạm vi người nhận, thời điểm, phản hồi và nghĩa vụ theo quy trình có thẩm quyền.

### 28.3. Những điều cần kiểm chứng

Không chỉ kiểm tra “đổi mật khẩu prod”. Chứng minh staging không gọi được production vendor bằng credential riêng; contact numbers là giá trị test không thể gửi; người dùng thật không nhận tin; log test không sao chép nội dung thông báo gắn người thật; snapshot cũ đã xử lý phù hợp.

### 28.4. Bài học

**Một sai sót dữ liệu và một sai sót cấu hình đã cộng hưởng thành sự cố.** Phân tách phải đa lớp: data minimization, identity, recipient binding và egress control.

## 29. Case study B — Lỗi phân quyền trong SaaS nhiều tenant

### Bối cảnh

Một SaaS phục vụ nhiều trường học. Trong database, hai trường có thể dùng cùng mã học viên nội bộ do dữ liệu phân vùng theo tenant. QA tải một subset production để test API export và quyết định giữ nguyên mã học viên vì tiện join. Một tài khoản QA được cấp quyền đọc mọi tenant trong staging.

### 29.1. Rủi ro

- Subset vẫn là dữ liệu cá nhân nếu còn khả năng liên kết.
- QA có thể xem hồ sơ ngoài nhu cầu và ngoài tenant được giao.
- API export có thể thiếu tenant binding vì test data không được thiết kế để bắt lỗi.
- Những mã nội bộ được giữ có thể liên kết trở lại production qua log hoặc tài liệu khác.
- Một bản xuất báo cáo staging có thể chứa dữ liệu của người học thật.

### 29.2. Kế hoạch cải tiến

| Lĩnh vực | Biện pháp |
| --- | --- |
| Test data | Sinh tenant-demo-A/B với ID trùng có chủ đích để test isolation |
| Relationship | Sinh dữ liệu liên kết khóa giả có tính nhất quán |
| IAM | Role QA theo scope, không cấp quyền vượt tenant mặc định |
| API | Check principal–tenant–record phía server |
| Export | Field allowlist, trạng thái dữ liệu và recipient phù hợp |
| Logging | Không ghi thông tin học viên thật trong response/error |
| Test | Wrong-tenant, IDOR/BOLA, privilege escalation và enumeration |

### 29.3. Test thiết yếu

Tạo learner-demo-1007 ở tenant-A và tenant-B. Người thuộc tenant-A gọi endpoint với record ID 1007 nhưng tenant-B: phải bị từ chối và không tiết lộ thông tin của tenant-B. Điều này không cần dữ liệu thật mà vẫn thử được lỗi phân quyền nghiêm trọng.

### 29.4. Bài học

**Dữ liệu synthetic có thể mạnh hơn dữ liệu thật cho kiểm thử bảo mật**, vì nó cho phép dựng tình huống đối kháng có chủ đích mà không làm lộ người dùng.

## 30. Case study C — Data science clone dữ liệu tiến độ học

### Bối cảnh

Đội Data muốn thử model dự đoán học viên có nguy cơ bỏ học. Họ lấy snapshot tiến độ, điểm kiểm tra, lịch sử click và ghi chú hỗ trợ, gửi vào notebook cloud. Kỹ sư nói đã “ẩn danh” vì đổi user_id thành SHA-256 và xóa cột email. Notebook auto-save các hàng mẫu; model checkpoint lưu vào registry do vendor quản lý.

### 30.1. Các điểm cần đánh giá

1. Đầu vào có những trường thực sự cần cho mục tiêu thử mô hình không?
2. “SHA-256 của user_id” có thể được đối chiếu với nguồn khác hoặc đoán không?
3. Text ghi chú hỗ trợ có chứa số điện thoại, tên người nhà, sức khỏe hay địa chỉ không?
4. Có trẻ em hoặc nhóm chủ thể cần đánh giá tác động kỹ hơn không?
5. Cloud notebook, registry và dịch vụ AI có vai trò, mục đích, retention và vị trí xử lý nào?
6. Có thể kiểm tra thuật toán trên synthetic data/aggregate trước không?
7. Model có lưu dấu vết của record thật và khả năng tiết lộ qua đầu ra không?
8. Nếu người học thực hiện quyền liên quan, các feature/model/output cần được xem xét thế nào?

### 30.2. Phương án thực hành

**Giai đoạn thiết kế:** Dùng synthetic learner journey hoặc dữ liệu tổng hợp để thử feature engineering, schema, hiệu năng và độ ổn định.

**Nếu nghiên cứu cần dữ liệu thật:** Xác định một **hoạt động xử lý có đánh giá riêng**; giới hạn dataset, chủ thể, trường, quyền, môi trường, vendor, lưu, truy cập, audit và kế hoạch xử lý cuối. Không gọi dataset thật “test” để tránh trách nhiệm.

**Model validation:** Kiểm tra rủi ro ghi nhớ/tái nhận diện và mục đích dùng dữ liệu, không kết luận model checkpoint vô danh chỉ vì không còn tên người.

### 30.3. Kết luận

Chính sách tách môi trường cần bao phủ notebook, warehouse, feature store và model registry; không chỉ dev database. Đặc biệt, **dữ liệu được dẫn xuất từ production vẫn có thể liên quan tới cá nhân**.

## 31. RACI: ai chịu trách nhiệm cho việc dùng dữ liệu nội bộ?

RACI giúp tránh tình trạng mỗi nhóm nghĩ rằng nhóm khác đã phê duyệt việc clone dữ liệu. **R = thực hiện; A = chịu trách nhiệm cuối cho công việc được nêu; C = tham vấn; I = được thông tin.** Bảng dưới là ví dụ, tổ chức cần chỉnh theo thẩm quyền và luật.

| Công việc | Product/Data Owner | Privacy/Legal | Security | Platform/SRE | Data/Engineering | QA |
| --- | --- | --- | --- | --- | --- | --- |
| Xác định nhu cầu, mục đích và dữ liệu tối thiểu | A/R | C | C | I | C | C |
| Xác minh điều kiện xử lý dữ liệu thật cho mục đích test | C | A/R | C | I | C | C |
| Phân loại dữ liệu và data map | A về nhu cầu dữ liệu | C | C | C | R | I |
| Thiết kế ranh giới IAM/network/keys | C | C | A về yêu cầu security | R | R theo service | I |
| Tạo synthetic fixtures và test coverage | C | C | C | C | R | A về chất lượng test |
| Thiết kế pipeline transform trong vùng tin cậy | C | C | C/Reviewer | R phần hạ tầng | A/R cho pipeline | C |
| Phê duyệt ngoại lệ và rủi ro còn lại | A theo thẩm quyền nghiệp vụ/risk | A về điều kiện pháp lý | C | C | C | I |
| Thực thi xuất dữ liệu đã được duyệt | I | I | C/Review | R cho đường truyền | A/R cho thao tác dữ liệu | I |
| Xóa dữ liệu test và thu hồi quyền | A về đóng nhu cầu | C | C/Review | R về hạ tầng | R về dữ liệu | C |
| Phát hiện sự cố/chống truy cập sai | I | C | A/R về kỹ thuật security | R | R | I |
| Quyết định nghĩa vụ thông báo/báo cáo sự cố | C | A/R | C bằng chứng | C | C | I |

**Lưu ý:** Hàng “phê duyệt ngoại lệ” có các trách nhiệm khác nhau theo chiều nghiệp vụ và pháp lý; trong RACI chính thức hãy **tách** quyết định nhu cầu/rủi ro khỏi quyết định điều kiện pháp luật để mỗi quyết định có A rõ, cùng người có quyền phê duyệt cuối theo quy trình. Không được dùng phê duyệt rủi ro để bỏ qua nghĩa vụ luật.

### Quy tắc bốn mắt

Với việc xuất dữ liệu thật có rủi ro cao, người yêu cầu và người phê duyệt không nên là một; người thực thi không nên tự tăng scope mà không có quyết định mới. Thiết kế phê duyệt có thể theo mức rủi ro, nhưng phải có audit và khả năng thu hồi.

## 32. Kế hoạch triển khai tách môi trường theo giai đoạn

### Giai đoạn 1 — Nhìn thấy thực trạng

Liệt kê environment, cloud projects, database, snapshot, data lake, vendor sandbox, secrets, IAM role, log và đường production→non-production. Tìm nơi có dữ liệu cá nhân thật và chủ sở hữu. Dùng đánh giá rủi ro để ưu tiên thay vì cố sửa mọi nơi cùng lúc.

**Đầu ra:** Sơ đồ luồng, danh mục dataset/môi trường, quyền, những bản sao chưa rõ và risk register.

### Giai đoạn 2 — Dừng các đường nhân bản không cần thiết

Chặn việc clone production tự động, loại bỏ credential prod khỏi runner dev, tách vendor sandbox, cấm export không có scope, có chính sách đích rõ. Cung cấp synthetic fixtures để đội phát triển không phải tự sao chép dữ liệu.

**Đầu ra:** Guardrail IAM/egress/CI, nguồn dữ liệu test chuẩn và quy trình cấp dataset.

### Giai đoạn 3 — Xử lý bản sao hiện hữu

Phân loại bản sao cũ và đánh giá khả năng xóa, biến đổi hoặc chuyển về vùng được kiểm soát; xem artifact, Git, logs, laptop, backup, notebooks, cloud drive và vendor. Không xóa bằng chứng thuộc nghĩa vụ hợp lệ hoặc dữ liệu quan trọng cho điều tra một cách tùy tiện; phối hợp Privacy/Legal và Security khi cần.

**Đầu ra:** Remediation log, bằng chứng xử lý, quyền đã thu hồi và điểm chưa thể xác minh.

### Giai đoạn 4 — Cố định vào SDLC

Thêm môi trường và dữ liệu kiểm thử vào threat model, architecture review, PR template, release gates, onboarding developer và vendor due diligence. Kiểm thử định kỳ cô lập môi trường và khả năng tái sinh sau restore.

**Đầu ra:** Standard, tests, ownership, monitoring, mẫu ngoại lệ và lịch review.

### Giai đoạn 5 — Giám sát drift

Một lần tách thành công không bảo đảm mãi mãi. Những thay đổi về cloud account, network route, SDK, CI, vendor, feature store, code logging hoặc người có quyền đều có thể mở lại luồng. Kết hợp phát hiện drift và event-driven review.

**Đầu ra:** Chỉ số rủi ro có owner, cảnh báo thực tế, kiểm tra lại khi thay đổi và hồ sơ đã được cập nhật.

### Ưu tiên công việc

Ưu tiên trước những vị trí chứa dữ liệu nhạy cảm/trẻ em, nơi có quyền rộng hoặc Internet egress, các bản sao không có owner, credential dùng chung prod/dev và pipeline sao chép tự động. Đừng chỉ dựa vào dễ hay khó sửa để quyết định rủi ro.

## 33. Kiểm thử cô lập môi trường và dữ liệu

Một bộ test phải có **negative tests**: cố tình tạo hành vi không được phép để chứng minh bị chặn. Chỉ test chức năng thành công trong staging là chưa đủ.

| Mã | Thử nghiệm | Kết quả mong đợi |
| --- | --- | --- |
| ISO-01 | Dev service dùng DB URL production | Kết nối bị từ chối hoặc deployment bị chặn |
| ISO-02 | CI runner PR yêu cầu production secret | Secret không thể truy cập |
| ISO-03 | Staging gọi vendor SMS production | Không gửi tin thật; route/credential bị chặn |
| ISO-04 | API key test dùng trên production tenant | Không có quyền |
| ISO-05 | QA role query production dataset | Truy cập bị từ chối hoặc cần đường JIT có thẩm quyền riêng |
| ISO-06 | Test fixture chứa giá trị PII canary giả lập | Kiểm tra phát hiện và chặn nơi lưu/route sai |
| ISO-07 | API nhận field ngoài allowlist | Không lưu hoặc export trường dư |
| ISO-08 | Schema thêm cột nhạy cảm chưa có transform | Pipeline chuẩn bị test data dừng an toàn |
| ISO-09 | Dataset masking chứa free-text và attachment | Đánh giá riêng và không đưa raw text ra non-prod |
| ISO-10 | Bản ghi có quasi-identifiers hiếm | Risk review phát hiện nguy cơ nhận diện |
| ISO-11 | Generator synthetic tạo trùng bản ghi thật | Kiểm tra overlap/leakage theo phạm vi nguồn nếu có |
| ISO-12 | Non-prod export tới endpoint lạ | Recipient/egress policy chặn |
| ISO-13 | Developer upload production dump vào CI artifact | Guardrail/cảnh báo và quy trình xử lý |
| ISO-14 | Test log ghi raw request chứa canary | Redaction và log check phát hiện vi phạm |
| ISO-15 | Notebook auto-save output nhạy cảm | Kiểm soát lưu, quyền và cleanup phù hợp |
| ISO-16 | Tenant-A đọc record Tenant-B cùng ID | Authorization từ chối, không lộ dữ liệu |
| ISO-17 | Synthetic email trỏ tới mailbox bên ngoài | Sink/recipient validation chặn gửi không chủ đích |
| ISO-18 | Request copy prod không có exception | Không cấp quyền chuyển dữ liệu |
| ISO-19 | Exception hết hạn nhưng job vẫn chạy | Job bị chặn, quyền bị thu hồi |
| ISO-20 | Destination khác project được duyệt | Chặn xuất |
| ISO-21 | Sau test, dataset tạm còn quá hạn | Có cảnh báo/cleanup và bằng chứng |
| ISO-22 | Xóa subject rồi restore snapshot cũ | Không tái kích hoạt dữ liệu đã phải xóa hợp lệ |
| ISO-23 | CI cache/image layer còn file dump | Test phát hiện artifact và không phát hành |
| ISO-24 | Vendor sandbox bật data retention/training ngoài ý định | Phải được đánh giá, không dùng dữ liệu thật mặc định |
| ISO-25 | Mất policy service cho export | Không fail-open để gửi dữ liệu |
| ISO-26 | Hệ thống nhầm ENV=test với prod | Safeguard ngăn side effect hay thao tác prod |
| ISO-27 | Dữ liệu thử được ghi vào warehouse production | Luồng bị cô lập hoặc đánh dấu/xử lý đúng |
| ISO-28 | Nhân viên nghỉ việc vẫn có access test chứa PII | Access review/thu hồi đúng chính sách |
| ISO-29 | Sau offboarding, vendor vẫn có webhook/secret | Thu hồi, vô hiệu hóa và xác minh |
| ISO-30 | File demo được chia sẻ công khai | Không có dữ liệu người thật hoặc thông tin bí mật ngoài phạm vi |

### Quan sát đúng điểm side effect

Nếu test yêu cầu non-prod không gọi được production database, chỉ xem log ứng dụng chưa đủ. Kiểm tra credential, network route, audit ở tài nguyên đích hoặc cách quan sát tương đương. Nếu muốn chứng minh không có email thật được gửi, kiểm tra vendor/test sink, không chỉ bộ đếm nội bộ.

### Dùng dữ liệu test an toàn

Không cố tình dùng hồ sơ cá nhân thật để chứng minh bộ lọc có hoạt động. Dùng giá trị canary giả lập, tenant mẫu và endpoint thử. Với phép thử ảnh hưởng hệ thống thật, cần kế hoạch phù hợp rủi ro, owner và biện pháp hạn chế tác động.

## 34. Những sai lầm phổ biến và cách khắc phục

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| “Staging không public nên copy dữ liệu thật là ổn” | Quyền rộng, backup/log và vendor vẫn có thể thấy PII | Đánh giá mục đích, dữ liệu, quyền; mặc định synthetic |
| “Đã đổi tên và email tức là ẩn danh” | Trường hiếm, text, vị trí, ID vẫn liên kết người thật | Review biến đổi và rủi ro tái nhận diện |
| Hash ID production rồi dùng toàn bộ hồ sơ | Có thể đối chiếu, suy luận hoặc đoán | Giảm nguồn, tách khóa, kiểm tra khả năng liên kết |
| Copy dữ liệu trước rồi mask sau | Raw dump đã ra khỏi boundary | Transform trong vùng tin cậy trước export |
| Test dùng chung API key production | Gửi SMS/email/giao dịch thật | Credential, tenant, endpoint và sink riêng |
| Dev role có quyền đọc prod DB | Vượt phạm vi công việc, dễ rò dữ liệu | IAM least privilege, JIT và access review |
| Dùng chung telemetry workspace | Trộn test/prod, chia sẻ log sai scope | Tách workspace, token và retention |
| Lưu dump trong Git, CI cache hoặc notebook | Tạo nhiều bản sao khó thu hồi | Scanner, artifact policy, synthetic fixtures và incident process |
| Sao chép log production để debug | PII lọt vào hệ thống nhiều người truy cập | Redacted telemetry, at-source diagnostics |
| Dùng một bộ fixture sơ sài | Bỏ sót lỗi boundary và nghiệp vụ | Synthetic edge cases, dữ liệu quan hệ và test âm tính |
| Dùng subset production vì “chỉ 100 rows” | Vẫn là dữ liệu cá nhân | Đánh giá từng trường/người và cân nhắc synthetic |
| Vendor sandbox được coi vô hại | Dữ liệu có thể đi tới vendor/huấn luyện/log | Đánh giá recipient, policy và test side effects |
| Chỉ tách network, vẫn dùng chung secrets | Một token vẫn truy cập cả hai bên | Tách workload identity và keys |
| Chặn trên UI, batch vẫn dùng prod data | Luồng phụ vượt ranh giới | Enforce ở API, queue, job và data storage |
| Mất policy thì cho phép export | Fail-open với dữ liệu thật | Block/review và đường khôi phục an toàn |
| Snapshot test giữ vô hạn | Vi phạm giới hạn lưu và tăng bề mặt rủi ro | TTL, owner, kiểm tra cleanup |
| DSAR chỉ tìm ở production chính | Bản sao non-prod còn tồn tại | Inventory theo dữ liệu thật, quyền và deletion propagation |
| Restore dữ liệu cũ mà không xét quyền mới | Dữ liệu đã xóa bị tái sinh | Restore guard và test hồi quy |
| Mã hóa staging nên bỏ qua các kiểm soát khác | Không giải quyết mục đích, ranh giới và quyền | Defense in depth và Privacy by Design |
| Khi phát hiện lộ dữ liệu chỉ xóa một file | Những bản sao và truy cập khác vẫn tồn tại | Incident response với inventory, containment, evidence |
| Chính sách có nhưng không có test | Không chứng minh thực tế đã cô lập | IaC/CI guardrail, negative tests và periodic review |

### Dấu hiệu thiết kế tốt

Người lập trình mới có thể tự tạo bộ dữ liệu test đủ dùng **mà không phải xin quyền production**. Nếu cần điều tra sự cố thực, có kênh an toàn được phân quyền. Các pipeline tự ngăn export thiếu scope. Người vận hành biết nơi dữ liệu thật tồn tại, khi nào bản sao hết hạn và những gì còn chưa xác minh.

## 35. Bài tập thực hành có định hướng

### Bài tập A — Thiết kế lại staging của hệ thống e-commerce

Hệ thống staging được seed bằng production snapshot mỗi tuần. Tập dữ liệu có tên, địa chỉ, điện thoại, email, ghi chú đơn hàng và ID người nhận. Staging dùng cùng SMS provider account với production.

**Yêu cầu:**

1. Vẽ ranh giới dữ liệu, mạng, IAM, secrets và vendor.
2. Nêu ít nhất năm đường rò rỉ hoặc side effect.
3. Thiết kế bộ synthetic orders giữ quan hệ người mua/người nhận/đơn hàng.
4. Chọn biện pháp chống gửi SMS thật dù code gọi nhầm.
5. Lập kế hoạch xử lý snapshot cũ và bằng chứng cleanup.

**Gợi ý:** Tách nhiều lớp; đừng chỉ thay tên khách và gọi đó là masking đủ. Egress sink và credentials riêng rất quan trọng.

### Bài tập B — Debug lỗi sản xuất ở một tài khoản hiếm

Một số người học có ký tự Unicode đặc biệt trong tên khiến chức năng xuất chứng chỉ lỗi. Developer đề nghị copy 10.000 hồ sơ production về laptop.

**Yêu cầu:**

1. Chứng minh có thể tái tạo bằng fixture Unicode nào.
2. Đặt giới hạn thông tin tối thiểu nếu phải xem tại nguồn.
3. Viết lý do không cần copy toàn bộ bảng.
4. Nêu yêu cầu đối với screenshot/log/issue tracker.
5. Chỉ ra khi nào cần kích hoạt quy trình ngoại lệ.

**Gợi ý:** Chọn input tổ hợp ký tự, độ dài và case biên; không cần email, lịch sử học hoặc số điện thoại thật.

### Bài tập C — Kiểm tra dữ liệu đã mask có còn cá nhân không

Một dataset được loại bỏ email/tên, thay user_id bằng hash, nhưng giữ ngày sinh, mã bưu chính, lịch sử truy cập và chuỗi ghi chú tự do. Dữ liệu được chia sẻ cho nhiều tester.

**Yêu cầu:**

1. Liệt kê các quasi-identifier và trường có khả năng chứa PII.
2. Phân biệt masking, pseudonymization và anonymization.
3. Đề xuất phương án synthetic/aggregation thay thế.
4. Thiết kế cách kiểm tra rủi ro liên kết và chất lượng dữ liệu test.
5. Xác định ai có thẩm quyền duyệt việc sử dụng còn lại.

**Gợi ý:** Bỏ hai trường định danh không đảm bảo tập dữ liệu không liên quan người thật. Khả năng tái nhận diện phụ thuộc nguồn dữ liệu phụ trợ và người có thể tiếp cận.

### Bài tập D — CI pipeline có quyền production

Một runner tự host build và deploy mọi môi trường. Token production được cung cấp dưới biến chung; pull request từ nhánh feature có thể chạy script và đọc biến đó.

**Yêu cầu:**

1. Xác định trust boundary giữa PR, CI job, artifact và production.
2. Thiết kế workload identity và quyền riêng theo cấp độ pipeline.
3. Viết tối thiểu năm test chống lộ secret/copy data.
4. Đề xuất guardrail IaC và cách bảo vệ cache/log.
5. Nêu phản ứng khi một token có thể đã bị lộ qua build log.

**Gợi ý:** Mục tiêu là PR không có quyền prod dù cố tình truy cập, không chỉ che biến trong UI.

### Bài tập E — Đội Data muốn thử mô hình mới

Một đội muốn dùng hồ sơ hỗ trợ và tiến độ học viên cho mô hình phát hiện nguy cơ bỏ học. Họ định clone dữ liệu sang notebook cloud, lấy sample rows và lưu checkpoint vào registry của vendor.

**Yêu cầu:**

1. Tách mục đích vận hành học tập khỏi mục đích phát triển mô hình.
2. Liệt kê dataset, dữ liệu nhạy cảm, dữ liệu người thứ ba và bên nhận.
3. Thiết kế giai đoạn synthetic prototype.
4. Nếu cần dữ liệu thật, mô tả hồ sơ review và môi trường kiểm soát.
5. Đề xuất test model/data leakage và phương án xóa artifact.

**Gợi ý:** Dữ liệu dẫn xuất và checkpoint không tự trở nên ẩn danh; vendor model registry phải nằm trong bản đồ bên nhận.

### Bài tập F — Restore dữ liệu vào DR lab

SRE lên kế hoạch diễn tập từ backup production hai tháng trước. Từ lúc đó một số chủ thể đã được xử lý yêu cầu xóa và một số quyền truy cập đã bị thu hồi. Lab có network riêng nhưng dùng IAM chung.

**Yêu cầu:**

1. Đánh giá dữ liệu trong snapshot và các quyết định quyền đã thay đổi.
2. Đề xuất synthetic DR hoặc điều kiện cần cho trường hợp buộc dùng dữ liệu thật.
3. Thiết kế restore guard, credential tách, egress restrictions và cleanup.
4. Viết kiểm thử chống dữ liệu tái sinh và lệnh nhầm production.
5. Phân định trách nhiệm SRE, Security, Privacy và Data Owner.

**Gợi ý:** Network riêng chưa đủ nếu role và khóa vẫn có quyền production; DR test không được trở thành nguồn cung cấp dữ liệu thật thường trực cho staging.

### Bài tập G — Production dump bị đẩy lên Git

Một file JSON chứa 200 bản ghi thật bị commit vào repository private, sau đó pull request được chạy trên CI có log và artifact. File đã được xóa ở commit tiếp theo.

**Yêu cầu:**

1. Nêu vì sao xóa ở working tree chưa giải quyết xong.
2. Vẽ đường dữ liệu tới lịch sử Git, fork, cache, runner và người có quyền.
3. Viết kế hoạch containment, điều tra, remediation, owner và evidence.
4. Đề xuất phòng ngừa bằng synthetic fixtures, scanner, reviewer và CI policy.
5. Phân biệt điều đã xác minh và điều chưa thể biết về truy cập.

**Gợi ý:** Không tự suy ra rằng repository private đồng nghĩa chưa có bên không được phép tiếp cận; đánh giá theo dữ kiện, không suy đoán.

### Thang tự đánh giá

Chấm từng tiêu chí: **0 = chưa thể thực hiện; 1 = mô tả được; 2 = mô tả kèm owner và bằng chứng kiểm chứng**.

| Tiêu chí | Đạt mức 2 khi |
| --- | --- |
| Data flow và mục đích | Tìm được mọi đường data/secret, biết dataset và người chịu trách nhiệm |
| Dữ liệu thay thế | Chọn synthetic/fixture/masking phù hợp và biết giới hạn |
| Isolation | Có IAM, network, keys, storage, vendor và CI guardrail |
| Exception governance | Biết điều kiện, scope, approval, TTL và cleanup |
| Quyền và vòng đời | Có retention, DSAR, backup/restore và điều kiện xóa |
| Kiểm thử/vận hành | Có negative tests, giám sát, sự cố và bằng chứng |

Mục tiêu tự học có thể đặt **10/12 điểm** và có ít nhất hai phép kiểm thử negative được quan sát tại điểm xử lý thực tế. Đây không phải chứng nhận tuân thủ pháp lý.

## 36. Checklist review trước khi mở non-production

### Mục đích và dữ liệu

- [ ] Mỗi môi trường có owner, mục tiêu sử dụng và mức độ tin cậy được xác định.
- [ ] Đã lập danh mục dataset, luồng, nơi lưu, nhóm chủ thể và nguồn dữ liệu thật.
- [ ] Dữ liệu synthetic/fixture được ưu tiên mặc định cho kiểm thử.
- [ ] Không có clone production tự động không được review.
- [ ] Các trường và số lượng dữ liệu test được giới hạn theo kịch bản cần thiết.
- [ ] Nếu biến đổi dữ liệu thật, transform chạy trước khi ra khỏi vùng tin cậy.
- [ ] Masking/tokenization được đánh giá rủi ro liên kết và không bị gọi nhầm là ẩn danh.
- [ ] Các file/text/attachment, log, metadata, ảnh và feature data được xem xét.

### Ranh giới kỹ thuật

- [ ] Production và non-production có quyền/workload identity riêng.
- [ ] Dev/CI không đọc credential hoặc database prod theo mặc định.
- [ ] Mạng, route, DNS, egress và destination binding được kiểm tra.
- [ ] Storage/backup/test artifacts không public và có lifecycle phù hợp.
- [ ] KMS/secrets/API token phân tách, quyền nhỏ nhất và có rotation.
- [ ] CI/CD có gate môi trường, bảo vệ artifact và không dùng fixture thật.
- [ ] Telemetry/log không trộn dữ liệu prod/test, không ghi raw PII thừa.
- [ ] Vendor sandbox có credentials, tenant và sink riêng; side effects thật bị chặn.
- [ ] Không có production data tự chuyển vào notebook, Git, model registry hoặc cloud drive.

### Quản trị ngoại lệ

- [ ] Có quy trình yêu cầu và review trước khi dùng dữ liệu production.
- [ ] Ngoại lệ ghi rõ mục đích, phương án thay thế đã xét và dữ liệu tối thiểu.
- [ ] Privacy/Legal xác minh điều kiện, Security kiểm tra rủi ro và người có thẩm quyền phê duyệt.
- [ ] Quyền truy cập là tạm thời, có giới hạn scope và kênh truyền được duyệt.
- [ ] Có ngày kết thúc, owner, cleanup và xác minh bản sao/artifact.
- [ ] Nếu một điều kiện bắt buộc chưa đạt, side effect rủi ro không được chạy.

### Vòng đời, quyền và kiểm thử

- [ ] Retention áp dụng cả dữ liệu thử có liên quan cá nhân, log, snapshot và bản export.
- [ ] Nếu có PII thật trong non-prod, data map/DSAR xét đến những nơi đó.
- [ ] Restore không làm tái sinh dữ liệu đã xử lý xóa/hạn chế hợp lệ.
- [ ] Negative tests chứng minh sai tenant, prod credential, vendor endpoint và export ngoài phạm vi bị chặn.
- [ ] Test dùng canary giả, không dùng thông tin người dùng thật để thử rò rỉ.
- [ ] Có alert và runbook khi phát hiện data/secret vượt môi trường.
- [ ] Bằng chứng test/incident có quyền, retention và không tạo thêm bản sao PII không cần.
- [ ] Thay đổi schema, pipeline, SDK, vendor, network, IAM kích hoạt review lại.

### Điều kiện hoàn thành

Một người không tham gia thiết kế có thể chọn bất kỳ dataset test nào rồi lần theo:

**Nhu cầu test → nguồn dữ liệu → tính chất synthetic/cá nhân → biện pháp giảm dữ liệu → phê duyệt → nơi lưu/quyền → tuyến và recipient → test cô lập → retention/xóa → bằng chứng**.

Nếu không biết dữ liệu có thật hay không, ai có quyền hoặc nó sẽ được xóa ở đâu, phải ghi **điểm chưa xác minh và owner**, không tự tick “an toàn” chỉ vì bucket có nhãn staging.

## 37. Câu hỏi tự kiểm tra cuối bài

1. Tại sao một staging có HTTPS và mã hóa database vẫn không tự được phép chứa dữ liệu production?
2. Phân biệt môi trường production/non-production với dữ liệu thật/giả thế nào?
3. Vì sao tách ranh giới phải bao gồm identity, secrets, network, logs, CI và vendor?
4. Một subset 100 hồ sơ thật có được coi là không còn dữ liệu cá nhân không?
5. Synthetic data khác masked production data ở điểm quan trọng nào?
6. Vì sao synthetic generator được huấn luyện từ dữ liệu thật vẫn phải được đánh giá?
7. Tại sao hashing user ID không tự trở thành anonymization?
8. Quasi-identifier có thể tạo nguy cơ nhận diện lại như thế nào?
9. Vì sao không nên copy raw dump sang staging rồi mới chạy masking?
10. Những dữ liệu nhạy cảm nào có thể nằm trong free-text hoặc ảnh đính kèm ngoài schema?
11. Vì sao kiểm thử near-production không nhất thiết dùng thông tin người thật?
12. Những điểm nào cần kiểm tra trước khi staging gọi sandbox của vendor?
13. CI runner có thể làm lộ production secrets qua những đường nào?
14. Test wrong-tenant nên dùng dữ liệu gì để vẫn có giá trị và an toàn?
15. Nếu một người rút đồng ý ở production, job chờ trong non-prod có phải được xem xét không?
16. Khi DSAR yêu cầu xóa, bản sao test còn liên quan tới chủ thể được quản lý thế nào?
17. Restore snapshot cũ có thể tái sinh dữ liệu đã xóa ra sao?
18. Ngoại lệ dữ liệu thật cần những điều kiện và phê duyệt gì?
19. Khi phát hiện file dump trong Git, vì sao xóa commit mới không đủ?
20. Vì sao một security incident có thể xảy ra dù dữ liệu chưa ra khỏi tổ chức?
21. Những test nào chứng minh staging không gửi SMS/transaction thật?
22. RACI cần phân định những quyết định nào giữa Product, Security, Privacy và Data?
23. Một bộ log đầy đủ request body vì mục đích debug có thể tạo vấn đề gì?
24. Khi thay schema hoặc SDK, những phép thử phân tách nào phải chạy lại?

**Gợi ý trả lời:** Tách môi trường là tách dữ liệu, quyền, đường truyền, bí mật, vendor và vòng đời. Synthetic/fixture được ưu tiên vì tránh tạo bản sao người dùng thật. Masking, hash hoặc token không tự xóa khả năng liên kết; biến đổi trước egress và đánh giá rủi ro. CI, logs, backup, notebook và sandbox cũng là môi trường xử lý cần kiểm soát. Ngoại lệ phải có mục đích, phê duyệt, scope, TTL và bằng chứng cleanup. Test ở điểm side effect, không suy luận từ việc thiếu log. Quyền chủ thể và retention phải theo dữ liệu thật ở mọi nơi, không chỉ database production.

## 38. Tài liệu tham khảo và định hướng áp dụng

1. **GDPR, Regulation (EU) 2016/679**, đặc biệt Điều 5 về nguyên tắc xử lý, Điều 25 về bảo vệ dữ liệu theo thiết kế/mặc định và Điều 32 về bảo mật xử lý. Văn bản chính thức: [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **NIST Privacy Framework**, hướng tiếp cận quản lý rủi ro quyền riêng tư khi thu, dùng, lưu, chia sẻ và xóa dữ liệu: [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
3. **NIST SP 800-188, De-Identifying Government Datasets**, tham khảo cách tư duy về giảm nhận diện và rủi ro công bố tập dữ liệu. [NIST Publications](https://csrc.nist.gov/publications/detail/sp/800-188/final).
4. **NIST SP 800-53**, các nhóm kiểm soát an ninh/quyền riêng tư, truy cập, kiểm toán, phân tách và quản trị hệ thống; cần chọn phiên bản và control phù hợp bối cảnh: [NIST SP 800-53](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final).
5. **OWASP Cheat Sheet Series**, những hướng dẫn về kiểm soát truy cập, log an toàn, bí mật và xử lý lỗi: [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/).
6. **Việt Nam — Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15**, cùng văn bản hướng dẫn có hiệu lực như Nghị định 356/2025/NĐ-CP; khi sử dụng dữ liệu cá nhân trong nội bộ hoặc môi trường thử cần đối chiếu quy định thực tế về hoạt động xử lý, mục đích, vai trò, quyền và yêu cầu khác. Tra cứu: [Công báo Chính phủ](https://congbao.chinhphu.vn/), [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/).

**Nguyên tắc đọc tài liệu:** Luật và văn bản có hiệu lực giúp xác định nghĩa vụ; NIST/OWASP và tiêu chuẩn nội bộ giúp thiết kế kiểm soát. Không tự kết luận một kỹ thuật masking hay cấu hình cloud được chứng nhận là đủ để xử lý mọi dữ liệu cá nhân trong non-production.

## 39. Ghi nhớ và áp dụng

**Tách production và non-production không phải chỉ tách máy chủ: đó là tách mục đích, dữ liệu, quyền, đường truyền, bên nhận và vòng đời.** Mặc định dùng synthetic hoặc fixture có chủ đích, kiểm thử với môi trường được cô lập. Nếu cần sử dụng dữ liệu thật, phải có lý do có thể giải trình, đánh giá phù hợp, phạm vi tối thiểu, bảo vệ tương xứng, phê duyệt có thẩm quyền, thời hạn và chứng cứ xử lý sau cùng.

Trong dự án tiếp theo, hãy chọn **một ứng dụng có production, staging, CI và ít nhất một vendor**, vẽ các ranh giới và mọi đường dữ liệu, thay một bản clone production bằng **bộ dữ liệu synthetic có năm edge cases**, triển khai **ba negative tests cô lập**, mô phỏng **một lỗi gửi dữ liệu sai môi trường**, rồi viết runbook khắc phục và điều kiện xóa dataset test. Khi bạn chứng minh được rằng luồng thử nghiệm không cần truy cập người dùng thật và các trường hợp đặc biệt được quản trị rõ, bạn đã biến *Privacy by Design* thành một **nguyên tắc sử dụng dữ liệu nội bộ có thể kiểm chứng**.
