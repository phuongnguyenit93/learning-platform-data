# Câu hỏi ôn tập và tình huống giải thích lựa chọn quy trình xuất bản

Trong một dự án JVM, không có một cách xuất bản duy nhất phù hợp cho mọi tình huống. Dự án Maven có thể dùng Central Publishing Maven Plugin; pipeline tùy biến có thể điều khiển Central Publisher API; dự án cũ dùng Nexus Staging Plugin có thể tạm chuyển qua OSSRH Staging API compatibility service; còn SNAPSHOT phải đi theo repository riêng. Lựa chọn đúng phụ thuộc vào build tool, mức độ tự động hóa, cách kiểm soát release, cấu trúc module và loại version cần phân phối.

Bài thực hành này giúp người học ôn lại các khái niệm GAV, namespace, POM, chữ ký, checksum, deployment state và CI/CD, sau đó áp dụng chúng để giải thích lựa chọn quy trình. Mỗi tình huống yêu cầu nêu **phương án, lý do, bằng chứng cần kiểm tra và rủi ro nếu chọn sai**. Đáp án mẫu giải thích cách suy luận để người học có thể áp dụng cho dự án khác.

## 1. Mục tiêu ôn tập

Sau bài này, người học có thể:

- Phân biệt release và SNAPSHOT, cùng repository và điều kiện publish của từng loại.
- Giải thích vai trò của groupId, artifactId, version và namespace đã xác minh.
- Chọn giữa Central Publishing Maven Plugin, Central Publisher API và OSSRH compatibility service.
- Giải thích khi nào cần publishing type USER_MANAGED hoặc AUTOMATIC.
- Xác định thành phần cần có trong bundle: POM, JAR, Sources, Javadoc, chữ ký và checksum.
- Phân biệt upload thành công, validation thành công và trạng thái PUBLISHED.
- Chọn cách tổ chức release cho Maven, Gradle và multi-module project.
- Giải thích cách rerun an toàn khi upload timeout hoặc CI bị gián đoạn.
- Đưa ra lý do có căn cứ thay vì chỉ nêu tên plugin hoặc lệnh cần chạy.

## 2. Quy tắc làm bài

Với mỗi câu hỏi hoặc tình huống:

1. Đọc kỹ mục tiêu: phát hành release, chia sẻ SNAPSHOT, duy trì pipeline cũ hay xây workflow mới.
2. Xác định build tool và plugin hiện tại.
3. Xác định ai cần điều khiển validation, approval và publish.
4. Chọn repository/endpoint phù hợp với loại version.
5. Nêu dữ liệu cần lưu để có thể xác minh và xử lý rerun.
6. Giải thích ít nhất một phương án thay thế và lý do chưa chọn phương án đó.

Không đánh giá câu trả lời chỉ bằng việc chọn đúng tên công cụ. Một lời giải tốt phải liên kết lựa chọn với yêu cầu thực tế và chỉ ra cách chứng minh release đã hoàn tất.

## 3. Bảng tham chiếu nhanh để chọn quy trình

| Bối cảnh dự án | Phương án thường phù hợp | Vì sao |
| --- | --- | --- |
| Dự án Maven mới, muốn tích hợp publish vào lifecycle Maven | Central Publishing Maven Plugin | Tích hợp trực tiếp với Maven, hỗ trợ tạo và gửi deployment theo cấu hình Portal |
| Dự án cần điều khiển upload, status, publish và drop từ CI tùy biến | Central Publisher API | CI quản lý deployment ID và từng bước của lifecycle |
| Dự án hiện có nexus-staging-maven-plugin hoặc Gradle Nexus Publish Plugin | OSSRH Staging API compatibility service như bước chuyển tiếp | Giữ được một phần workflow Nexus cũ trong khi chuyển nội dung lên Portal |
| Dự án dùng Maven Deploy Plugin hoặc Gradle maven-publish qua compatibility service | Maven-like PUT API và manual upload | PUT chỉ gửi tệp; cần thao tác manual upload để gom thành deployment Portal |
| Dự án Gradle mới | Bundle theo Maven Repository Layout rồi dùng Portal API, hoặc plugin Gradle cộng đồng đã được đánh giá | Không giả định plugin Nexus cũ là plugin Portal chính thức |
| Chia sẻ bản build chưa ổn định | Central Portal Snapshots repository | SNAPSHOT dùng endpoint riêng và namespace phải được bật tính năng |
| Cần review trước khi công khai release | USER_MANAGED | Deployment được validation rồi chờ người có quyền publish |
| Cho phép publish tự động sau validation | AUTOMATIC | Portal tự chuyển tiếp khi validation thành công |

Đây là bảng định hướng. Trước khi triển khai, kiểm tra tài liệu của phiên bản plugin đang dùng, cấu hình namespace và các giới hạn của endpoint.

## 4. Cây quyết định chọn quy trình

~~~text
Bắt đầu
  |
  v
Version có hậu tố -SNAPSHOT?
  | Có
  +----> Namespace đã bật SNAPSHOT?
  |          | Chưa: bật trong Central Portal
  |          | Rồi: dùng snapshot repository riêng
  |
  Không
  |
  v
Đây là release ổn định?
  |
  v
Build tool / tích hợp hiện tại?
  |
  +---- Maven và muốn tích hợp lifecycle
  |        -> Central Publishing Maven Plugin
  |
  +---- CI tùy biến, cần điều khiển deployment
  |        -> Central Publisher API
  |
  +---- Đang dùng Nexus Staging Plugin
  |        -> Đánh giá OSSRH compatibility service
  |
  +---- Maven Deploy / Gradle maven-publish qua compatibility
           -> PUT artifact rồi manual upload
  |
  v
Chọn USER_MANAGED hay AUTOMATIC?
  |
  +---- Cần review người phát hành -> USER_MANAGED
  |
  +---- Cho phép tự publish sau validation -> AUTOMATIC
  |
  v
Kiểm tra PUBLISHED và xác minh artifact từ repository
~~~

Nếu dùng compatibility service, phải xác định plugin gọi Nexus Staging API hay chỉ gửi PUT theo Maven repository layout. Hai loại tích hợp dùng đường dẫn và bước hoàn tất khác nhau.

## 5. Câu hỏi ôn tập

### Câu 1 — GAV và namespace

Một nhóm tạo thư viện có tọa độ:

~~~text
com.example.platform:runtime-api:2.4.0
~~~

Nhóm đã chọn groupId theo tên miền của công ty nhưng chưa đăng ký hoặc xác minh namespace trên Central Portal.

**Câu hỏi:** Có thể bắt đầu upload release ngay không? Cần xác minh điều gì trước?

**Đáp án và giải thích:**

Chưa nên upload. GAV là tọa độ của artifact; namespace xác định quyền sở hữu phạm vi groupId trên Central. Nhóm cần đăng ký/xác minh namespace, kiểm tra tài khoản có quyền publish và bảo đảm groupId của component nằm trong namespace đã xác minh. Tên miền trông hợp lệ không tự chứng minh quyền sở hữu.

**Bằng chứng cần có:** Namespace hiển thị trong Central Portal với trạng thái verified, GAV dự kiến và tài khoản/nhóm có quyền quản lý namespace.

### Câu 2 — POM và artifact của thư viện

Một component có packaging jar chỉ chứa file JAR chính. POM đã có groupId, artifactId và version nhưng chưa có license, developer, SCM, Sources JAR hoặc Javadoc JAR.

**Câu hỏi:** Vì sao bộ tệp chưa sẵn sàng cho Central?

**Đáp án và giải thích:**

POM cần metadata dự án theo yêu cầu publication. Với component có packaging khác pom, cần cung cấp JAR chính cùng Sources JAR và Javadoc JAR tương ứng. Người dùng cần biết license, nguồn mã và thông tin dự án; source và Javadoc hỗ trợ debug, kiểm tra API và sử dụng thư viện. Cần bổ sung checksum và chữ ký theo yêu cầu phát hành trước khi upload.

**Bằng chứng cần có:** POM cuối cùng, danh sách file Maven Repository Layout, nội dung ba JAR, checksum và chữ ký được xác minh.

### Câu 3 — Chọn plugin Maven

Dự án dùng Maven, có POM chuẩn và muốn phát hành qua một lệnh deploy trong lifecycle Maven. Nhóm không cần tự xây client HTTP để điều khiển từng trạng thái deployment.

**Câu hỏi:** Nên cân nhắc công cụ nào trước?

**Đáp án và giải thích:**

Central Publishing Maven Plugin là lựa chọn tự nhiên để bắt đầu vì tích hợp với Maven lifecycle và được Sonatype cung cấp cho quy trình Central Publisher Portal. Nhóm cần ghim version plugin, cấu hình publishing server ID và cấp Central Portal user token qua settings.xml hoặc secret store.

Central Publisher API vẫn phù hợp nếu nhóm cần điều khiển sâu hơn từ CI hoặc dùng một bundle được tạo ở job riêng. Nhưng nếu nhu cầu chỉ là tích hợp Maven thông thường, tự viết API client sẽ làm tăng phần mã phải vận hành và xử lý lỗi.

### Câu 4 — Chọn Portal Publisher API

Một tổ chức có pipeline release riêng: build ở một runner, kiểm tra bundle ở runner khác, approval qua hệ thống nội bộ, sau đó publish từ job có quyền hạn chế. Tổ chức muốn lưu deployment ID và quyết định chính xác lúc nào publish.

**Câu hỏi:** Vì sao Portal Publisher API có thể phù hợp hơn việc chỉ chạy một lệnh Maven deploy?

**Đáp án và giải thích:**

Publisher API cho CI khả năng upload bundle, nhận deployment ID, truy vấn status, publish hoặc drop theo lifecycle. Điều này phù hợp với pipeline nhiều gate và approval ngoài Maven. Pipeline cần giữ cùng bundle đã được build/verify, lưu deployment ID bền vững và xử lý timeout bằng cách query deployment hiện có.

Đổi lại, nhóm phải tự triển khai polling, retry có giới hạn, xử lý FAILED, approval và ghi release record. API phù hợp khi lợi ích kiểm soát quy trình lớn hơn phần vận hành bổ sung.

### Câu 5 — USER_MANAGED và AUTOMATIC

Một nhóm nhỏ muốn người phát hành xem Validation Results và xác nhận lần cuối trước khi artifact công khai. Một nhóm khác đã có quy trình kiểm tra tự động đầy đủ và cho phép Portal tự publish ngay khi validation thành công.

**Câu hỏi:** Hai nhóm nên chọn publishing type nào?

**Đáp án và giải thích:**

- Nhóm cần người xác nhận chọn USER_MANAGED. Deployment được upload và validation; khi state là VALIDATED, người có quyền kiểm tra rồi publish.
- Nhóm cho phép tự động hóa sau validation có thể chọn AUTOMATIC. Portal tự tiếp tục publish sau khi validation thành công.

AUTOMATIC không có nghĩa bỏ qua validation. Dù chọn loại nào, CI vẫn phải theo dõi trạng thái cuối và kiểm tra artifact sau publish.

### Câu 6 — Hiểu đúng trạng thái deployment

Upload API trả HTTP 201 và deployment ID. Một phút sau, status API trả HTTP 200 với deploymentState là VALIDATING.

**Câu hỏi:** Có thể đánh dấu release hoàn tất không?

**Đáp án và giải thích:**

Chưa. HTTP 201 cho biết yêu cầu upload đã tạo deployment; HTTP 200 của status API cho biết truy vấn trạng thái thành công. VALIDATING nghĩa là Portal đang kiểm tra bundle. Release chỉ được xem là hoàn tất khi deployment đạt PUBLISHED và artifact có thể tải từ Maven Central.

Pipeline nên lưu deployment ID và tiếp tục polling với khoảng nghỉ, giới hạn thời gian và xử lý lỗi phù hợp.

### Câu 7 — SNAPSHOT không có Validation Results

Nhóm publish version 3.1.0-SNAPSHOT lên Central Portal Snapshots. Upload thành công nhưng nhóm không tìm thấy Validation Results giống release.

**Câu hỏi:** Đây có nhất thiết là lỗi không?

**Đáp án và giải thích:**

Không. SNAPSHOT đi qua repository riêng, không chạy component validation như release. Nhóm cần kiểm tra namespace đã bật SNAPSHOT, endpoint đúng, metadata/artifact có thể tải và consumer Maven/Gradle resolve được bản thử nghiệm. Chất lượng của SNAPSHOT phải được kiểm tra bằng test và CI của nhóm.

Không gửi version SNAPSHOT qua release deployment workflow để mong nhận cùng trạng thái validation.

### Câu 8 — Parent POM trong multi-module project

Project có parent POM và ba module con. Build reactor thành công, nhưng một consumer độc lập báo Non-resolvable parent POM khi tải module con từ Central.

**Câu hỏi:** Cần điều tra điều gì?

**Đáp án và giải thích:**

Build reactor có thể lấy parent từ relativePath hoặc local Maven repository. Điều đó không chứng minh parent đã được publish. Kiểm tra parent POM có nằm trong release bundle hoặc đã được publish trước, GAV của parent trong POM con có chính xác không và toàn bộ ancestor chain có thể resolve không.

Tạo consumer fixture ngoài checkout với local repository mới và relativePath rỗng để kiểm tra việc tải parent từ repository.

### Câu 9 — OSSRH compatibility

Một dự án đang dùng nexus-staging-maven-plugin và muốn giảm thay đổi khi OSSRH đã dừng hoạt động.

**Câu hỏi:** Có thể cân nhắc đường chuyển nào? Close có nghĩa gì?

**Đáp án và giải thích:**

Có thể đánh giá OSSRH Staging API compatibility service nếu phiên bản plugin và workflow nằm trong phạm vi tương thích. Cần thay endpoint cũ bằng compatibility endpoint, đổi OSSRH token sang Central Portal user token và kiểm tra plugin/version.

Trong workflow này, close chuyển staging repository lên Central Publisher Portal. Close không đồng nghĩa deployment đã PUBLISHED; cần tìm deployment trên Portal, kiểm tra validation và publish theo publishing type.

### Câu 10 — Maven-like PUT API

Một pipeline dùng Gradle maven-publish gửi các file qua PUT tới OSSRH Staging API compatibility endpoint. PUT trả thành công nhưng không có deployment trên Portal.

**Câu hỏi:** Bước nào có thể đang thiếu?

**Đáp án và giải thích:**

Maven-like PUT API không tự biết ranh giới của một deployment. Sau khi upload đủ POM, JAR, classifier, chữ ký và checksum, pipeline cần gọi manual upload endpoint từ cùng egress IP để chuyển repository thành deployment Portal. Nếu không thể gọi ngay, dùng manual search để tìm repository key rồi upload repository đó.

Repository key của compatibility service và Portal deployment ID là hai định danh khác nhau.

### Câu 11 — Release GAV đã PUBLISHED

Một nhóm phát hiện JAR có lỗi sau khi version 1.5.0 đã PUBLISHED. Nhóm muốn upload lại file đã sửa nhưng giữ nguyên GAV.

**Câu hỏi:** Nên xử lý thế nào?

**Đáp án và giải thích:**

Không ghi đè component đã publish. Release GAV trên Maven Central là bất biến. Sửa source, tăng version, build lại, test, ký, tạo checksum và phát hành version mới, ví dụ 1.5.1. Ghi release note hoặc thông báo thay đổi theo quy trình của dự án.

### Câu 12 — Upload timeout và rerun

CI timeout ngay sau khi gửi upload request và chưa nhận được deployment ID. Job rerun tự động sắp chạy lại upload.

**Câu hỏi:** Cần làm gì trước khi gửi lại?

**Đáp án và giải thích:**

Tra cứu Central Portal theo deployment name, namespace/GAV và thời điểm upload để xác định request trước có tạo deployment hay không. Nếu tìm được deployment, lưu ID và tiếp tục status polling. Nếu chưa xác định, không upload mù quáng vì có thể tạo deployment trùng.

Với deployment đã có ID, rerun nên query status bằng ID đó, không tạo bundle mới hoặc upload lại.

## 6. Tình huống lựa chọn quy trình

Ở phần này, hãy đọc bối cảnh và viết lời giải trước khi xem đáp án mẫu. Mỗi tình huống nên trả lời bốn điểm: chọn quy trình nào, vì sao, kiểm tra gì và điều gì sẽ khiến lựa chọn đó không còn phù hợp.

### Tình huống A — Thư viện Maven mới, một lần phát hành có người duyệt

**Bối cảnh**

Nhóm phát triển một thư viện Java đơn module bằng Maven. POM và test đã ổn định. Mỗi release được tạo từ Git tag. Người phát hành cần xem Validation Results trước khi công khai version. Nhóm không có nhu cầu tích hợp approval với hệ thống ngoài.

**Yêu cầu**

Chọn plugin/API và publishing type. Liệt kê các bước từ build đến khi consumer tải được artifact.

**Đáp án mẫu**

Chọn Central Publishing Maven Plugin kết hợp USER_MANAGED. Lý do là dự án dùng Maven và cần một bước xác nhận thủ công sau validation; plugin tích hợp lifecycle Maven, còn USER_MANAGED giữ quyền publish ở người phát hành.

Luồng đề xuất:

1. Xác minh namespace và tạo Central Portal user token.
2. Ghim Maven Wrapper, JDK và plugin version.
3. Build/test từ Git tag, tạo JAR, Sources, Javadoc và POM metadata.
4. Ký artifact, tạo checksum và kiểm tra bundle.
5. Chạy publish lifecycle theo cấu hình plugin.
6. Lưu deployment ID và theo dõi tới VALIDATED.
7. Người có quyền review Validation Results và publish.
8. Theo dõi tới PUBLISHED, tải POM/JAR và chạy consumer smoke test.

Nếu tổ chức sau này cần approval ngoài Maven hoặc muốn tách build và publish thành nhiều job, có thể cân nhắc Portal Publisher API.

### Tình huống B — CI tùy biến nhiều gate và artifact store bất biến

**Bối cảnh**

Nhóm có pipeline gồm build, test, ký, security scan, approval và publish. Bundle được lưu trong artifact store bất biến. Job publish không được checkout source hoặc chạy compiler lại. Hệ thống cần lưu deployment ID để tiếp tục nếu runner bị gián đoạn.

**Yêu cầu**

Chọn cách tích hợp Central và mô tả cách bảo đảm đúng bộ bytes được phát hành.

**Đáp án mẫu**

Chọn Central Publisher API và USER_MANAGED nếu approval của tổ chức phải xảy ra trước thao tác publish cuối. Build job tạo Maven Repository Layout bundle, ký và tạo manifest/checksum. Bundle được lưu bất biến cùng SHA-256. Verify job kiểm tra POM, GAV, classifier, checksum và chữ ký. Approval gate duyệt chính bundle đó. Publish job tải lại archive, so SHA-256, upload và lưu deployment ID.

Nếu job upload timeout sau khi có ID, query status bằng ID. Nếu timeout trước khi có ID, tra Portal trước khi upload lại. Không build lại hoặc ký lại ở publish job. Khi VALIDATED, thực hiện approval/publish rồi xác minh artifact remote.

Lựa chọn này có chi phí vận hành cao hơn plugin Maven vì nhóm phải duy trì client API và xử lý polling/retry, nhưng phù hợp với yêu cầu tách quyền và nhiều gate.

### Tình huống C — Dự án Gradle đang dùng plugin Nexus cũ

**Bối cảnh**

Một dự án Gradle nhiều module đã dùng gradle-nexus/publish-plugin trong nhiều năm. Nhóm muốn chuyển sang Central Portal trong một sprint, hạn chế sửa cấu trúc build và chưa có thời gian viết client API riêng.

**Yêu cầu**

Đề xuất phương án ngắn hạn và tiêu chí để quyết định có giữ nó lâu dài không.

**Đáp án mẫu**

Đánh giá OSSRH Staging API compatibility service vì plugin hiện tại dùng mô hình Nexus Repository Manager 2 Staging API và có thể nằm trong nhóm plugin đã được kiểm tra tương thích. Cập nhật endpoint sang compatibility service, thay token bằng Portal user token, thử trên GAV mới và xác nhận thao tác close tạo deployment trên Portal.

Đây là bước chuyển tiếp, không phải Nexus cũ được khôi phục đầy đủ. Cần kiểm tra giới hạn per-user/IP, plugin version và hành vi close. Nếu CI phân tán nhiều runner/IP hoặc cần kiểm soát deployment rõ hơn, đánh giá chuyển sang Portal Publisher API hoặc giải pháp Gradle cộng đồng có maintainer đáng tin.

### Tình huống D — Gradle maven-publish và không có deployment

**Bối cảnh**

Một pipeline dùng Gradle maven-publish PUT các file tới compatibility deploy/maven2 endpoint. Log cho thấy tất cả PUT đều thành công nhưng Central Portal không xuất hiện deployment.

**Yêu cầu**

Giải thích nguyên nhân có thể xảy ra và bước hoàn tất.

**Đáp án mẫu**

Gradle maven-publish là Maven-like publisher, không phát tín hiệu Nexus staging close. Sau khi tất cả file được PUT, cần POST manual upload/defaultRepository/<namespace> từ cùng IP đã upload. Nếu pipeline không giữ được runner, dùng manual search để lấy repository key rồi gọi manual upload/repository/<key>. Lưu Portal deployment ID từ kết quả chuyển đổi và theo dõi state trên Portal.

Nếu PUT request được chia qua nhiều egress IP, kiểm tra giới hạn phân nhóm repository theo IP. Có thể gom upload và manual upload vào cùng runner hoặc chuyển sang Portal API trực tiếp.

### Tình huống E — SNAPSHOT để nhóm ứng dụng tích hợp liên tục

**Bối cảnh**

Thư viện API đang thay đổi hàng ngày. Ba nhóm ứng dụng cần dùng bản mới nhất từ nhánh develop để kiểm tra tích hợp. Chưa có yêu cầu phát hành release chính thức.

**Yêu cầu**

Chọn version, namespace, endpoint và cách kiểm chứng. Nêu vì sao không nên dùng release workflow.

**Đáp án mẫu**

Dùng version kết thúc bằng -SNAPSHOT, bật SNAPSHOT publishing trên namespace trong Central Portal và publish tới Central Portal Snapshots repository. Maven có thể dùng Central Publishing Maven Plugin phiên bản hỗ trợ SNAPSHOT hoặc Maven Deploy Plugin với snapshotRepository. Gradle có thể dùng maven-publish trỏ tới snapshot endpoint.

Consumer khai báo snapshot repository riêng và bật snapshots. Khi kiểm tra bản mới, dùng Maven -U hoặc Gradle --refresh-dependencies có chủ đích. Lưu commit SHA của từng build vì cùng version SNAPSHOT có thể được cập nhật. SNAPSHOT không chạy component validation như release và được dọn sau 90 ngày; test CI của nhóm phải đảm nhận kiểm tra chất lượng.

Không dùng release workflow vì SNAPSHOT không phải version bất biến và không được xử lý như release deployment.

### Tình huống F — Multi-module có parent và BOM

**Bối cảnh**

Một project Maven có parent POM, BOM và bốn module JAR. Parent/BOM chứa dependencyManagement và pluginManagement. Nhóm muốn publish một lần để các consumer có thể dùng bất kỳ module nào.

**Yêu cầu**

Nêu thành phần cần có trong release set và cách xác minh khả năng consume.

**Đáp án mẫu**

Lập danh sách GAV cho parent POM, BOM và bốn module JAR. Parent/BOM có packaging pom nên artifact chính là POM; không tạo JAR giả. Mỗi module JAR cần POM, JAR chính, Sources JAR, Javadoc JAR, chữ ký và checksum theo yêu cầu. Kiểm tra POM con tham chiếu đúng parent/BOM và các ancestor đều có thể resolve.

Có thể publish trong cùng reactor/bundle nếu plugin và cấu hình hỗ trợ tất cả module. Nếu tách deployment, publish parent/BOM trước, xác minh chúng tải được rồi mới publish child. Sau PUBLISHED, tạo consumer project ngoài checkout với local Maven repository mới và dependency tree để chứng minh cả parent, BOM lẫn module resolve từ repository công khai.

### Tình huống G — Release đã VALIDATED nhưng chưa công khai

**Bối cảnh**

Deployment USER_MANAGED đã VALIDATED. Người phát hành đang chờ product owner xác nhận nội dung release note. Một thành viên muốn chạy lại upload để “đảm bảo file đã lên”.

**Yêu cầu**

Chọn hành động tiếp theo và giải thích điều không nên làm.

**Đáp án mẫu**

Giữ deployment hiện tại và chờ approval. Khi product owner xác nhận, người có quyền publish deployment đã VALIDATED bằng Portal UI hoặc API. Không upload lại bundle vì Portal đã có deployment được validation; upload lại có thể tạo deployment trùng hoặc gây nhầm lẫn. Nếu cần kiểm tra file, xem nội dung deployment/Validation Results và checksum của bundle đã lưu.

### Tình huống H — Sửa lỗi sau khi release PUBLISHED

**Bối cảnh**

Consumer phát hiện lỗi trong version 4.2.0. Nhóm đã sửa source và muốn upload JAR mới vào đúng GAV 4.2.0 để không phải yêu cầu consumer đổi dependency.

**Yêu cầu**

Đề xuất cách xử lý phù hợp với tính bất biến của Maven Central.

**Đáp án mẫu**

Không thay nội dung GAV đã PUBLISHED. Tạo version mới, ví dụ 4.2.1, cập nhật release notes, build/test/ký/checksum và publish theo workflow release. Thông báo consumer nâng dependency. Nếu cần giảm ảnh hưởng, có thể phát hành patch release nhanh nhưng vẫn phải dùng GAV mới.

## 7. Mẫu cấu trúc cho một lời giải có căn cứ

Khi viết báo cáo lựa chọn quy trình cho dự án thực tế, dùng cấu trúc:

~~~text
Mục tiêu:
Loại publication: RELEASE / SNAPSHOT
Build tool:
Tích hợp hiện tại:
Namespace và GAV:
Quy trình được chọn:
Publishing type:
Endpoint/repository:

Lý do chọn:
1.
2.
3.

Bước kiểm chứng:
1. Build và kiểm tra artifact.
2. Upload và lưu deployment ID (nếu là release).
3. Validation/publish hoặc kiểm tra SNAPSHOT repository.
4. Consumer test từ cache sạch.

Phương án thay thế:
Lý do chưa chọn:

Rủi ro và cách giảm thiểu:
Tiêu chí nghiệm thu:
~~~

Một lời giải có chất lượng cần nêu được bằng chứng quan sát được. Ví dụ “dùng Publisher API vì linh hoạt” chưa đủ; cần giải thích pipeline cần approval riêng, deployment ID được lưu bền vững và rerun phải query status thay vì upload lại.

## 8. Bài tập ghép tình huống với quy trình

Ghép mỗi tình huống với phương án phù hợp nhất:

| Tình huống | Phương án |
| --- | --- |
| 1. Maven project mới, publish theo lifecycle, có người review validation | A. USER_MANAGED với Central Publishing Maven Plugin |
| 2. Pipeline có nhiều gate, cần giữ deployment ID và điều khiển status | B. Central Publisher API |
| 3. Dự án đang dùng Nexus Staging Plugin, cần chuyển nhanh | C. OSSRH Staging API compatibility service |
| 4. Gradle maven-publish PUT qua compatibility endpoint | D. Manual upload sau PUT, cùng IP |
| 5. Nhánh develop chia sẻ bản chưa ổn định | E. SNAPSHOT repository, namespace enabled |
| 6. Tổ chức cho phép tự publish sau validation | F. AUTOMATIC publishing type |

**Đáp án:** 1-A, 2-B, 3-C, 4-D, 5-E, 6-F.

**Giải thích:** Mỗi phương án tương ứng một đặc điểm quyết định: build tool/lifecycle, mức điều khiển CI, API cũ đang dùng, kiểu PUT không có close signal, loại version và chính sách approval. Không chọn phương án chỉ vì nhóm đã quen với tên plugin.

## 9. Những lỗi lập luận cần tránh

| Lập luận chưa đủ | Vì sao chưa đủ | Cách lập luận tốt hơn |
| --- | --- | --- |
| “Upload thành công nghĩa là release xong” | Upload mới tạo deployment; validation/publish còn ở phía sau | Nêu deployment ID, state PUBLISHED và kiểm tra artifact remote |
| “Close thành công nghĩa là Central đã publish” | Close compatibility chuyển staging repository lên Portal | Kiểm tra deployment Portal và tiếp tục validation/publish |
| “GAV đúng nên được phép publish” | GAV không chứng minh quyền namespace | Xác minh namespace và quyền tài khoản |
| “Có JAR là đủ” | Thiếu POM metadata, Sources/Javadoc, checksum hoặc chữ ký | Kiểm tra toàn bộ publication file set |
| “SNAPSHOT không có Validation Results là lỗi” | SNAPSHOT không qua component validation như release | Kiểm tra namespace, endpoint, metadata và consumer |
| “Có thể upload lại GAV release để sửa lỗi” | Release component đã publish là bất biến | Tạo version mới và thông báo consumer |
| “Rerun cứ chạy upload lại” | Có thể tạo deployment trùng sau timeout | Query deployment cũ bằng ID hoặc tra Portal trước |
| “Gradle maven-publish tương đương Nexus Staging Plugin” | PUT không tự tạo ranh giới deployment | Gọi manual upload hoặc dùng Portal API |
| “BOM thay thế parent POM” | BOM import dependency constraints; parent là quan hệ kế thừa | Chọn đúng cơ chế theo mục đích cấu hình |

## 10. Tiêu chí chấm điểm

| Năng lực | Điểm |
| --- | ---: |
| Phân biệt release, SNAPSHOT và điều kiện namespace | 15 |
| Chọn đúng plugin/API theo build tool và CI | 20 |
| Giải thích publishing type và deployment lifecycle | 15 |
| Xác định đúng GAV, POM, classifier, chữ ký và checksum | 15 |
| Giải thích xử lý multi-module/parent/BOM | 10 |
| Đưa ra cách rerun và xử lý lỗi an toàn | 10 |
| Nêu bằng chứng consumer/post-publish verification | 10 |
| Trình bày rõ phương án thay thế và rủi ro | 5 |
| **Tổng** | **100** |

Gợi ý mức đánh giá:

- **90–100:** Chọn quy trình phù hợp, giải thích được trade-off và có bằng chứng nghiệm thu đầy đủ.
- **75–89:** Chọn đúng hướng chính nhưng còn thiếu một vài kiểm tra hoặc xử lý lỗi.
- **60–74:** Nắm được công cụ nhưng chưa liên kết lựa chọn với trạng thái release và nhu cầu CI.
- **Dưới 60:** Cần ôn lại GAV/namespace, release/SNAPSHOT, validation/publish và cách xác minh artifact.

## 11. Bài nộp

Mỗi người học nộp:

1. Câu trả lời cho 12 câu hỏi ôn tập.
2. Lời giải cho ít nhất 4 trong 8 tình huống, trong đó bắt buộc có một tình huống release và một tình huống SNAPSHOT.
3. Bảng ghép tình huống với quy trình.
4. Một báo cáo ngắn theo mẫu cấu trúc ở mục 7.
5. Danh sách bằng chứng sẽ thu thập để chứng minh release đã hoàn tất.

Người học có thể chọn các tình huống khác nhau, nhưng phải giải thích rõ giả định. Nếu dự án không dùng một công cụ nào đó, vẫn cần nêu điều kiện khiến công cụ đó phù hợp hoặc không phù hợp.

## Tài liệu tham khảo chính thức

- [Sonatype: Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — Central Publishing Maven Plugin.
- [Sonatype: Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — upload, status, publish và drop deployment.
- [Sonatype: Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/) — compatibility service, manual upload và giới hạn.
- [Sonatype: Publishing -SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/) — bật namespace, publish và consume SNAPSHOT.
- [Sonatype: Publishing Requirements](https://central.sonatype.org/publish/requirements/) — GAV, POM metadata, Sources/Javadoc, checksum và chữ ký.
- [Sonatype: Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/) — validation, publishing và deployment lifecycle.

Các tình huống và GAV trong bài là giả định phục vụ học tập. Trước khi áp dụng cho dự án thật, kiểm tra tài liệu Sonatype và phiên bản plugin đang dùng; không dùng namespace ví dụ để phát hành artifact.
