# Compromised dependency: ứng phó khi thành phần phụ thuộc bị xâm phạm

## Mục tiêu bài học

Sau bài học này, người học có thể:

- Nhận biết các cách một dependency hợp pháp bị chiếm quyền hoặc bị thay thế bằng mã độc.
- Xác định ứng dụng, bản dựng, môi trường và dữ liệu có thể đã tiếp xúc với dependency bị xâm phạm.
- Khoanh vùng sự cố, bảo toàn bằng chứng và thu hồi quyền truy cập có nguy cơ bị lộ.
- Loại bỏ phiên bản không đáng tin cậy, dựng lại phần mềm từ nguồn đã xác minh và khôi phục có kiểm soát.
- Cập nhật kiểm kê tài sản, ranh giới tin cậy và biện pháp giảm bề mặt tấn công sau sự cố.

## 1. Dependency bị xâm phạm là gì?

Dependency là thư viện, gói phần mềm, module, image, plugin, công cụ xây dựng hoặc thành phần bên ngoài mà ứng dụng và quy trình phát triển sử dụng. Một dependency bị xâm phạm (*compromised dependency*) khi kẻ tấn công kiểm soát được tài khoản phát hành, mã nguồn, máy chủ phân phối, quy trình xây dựng hoặc hiện vật phân phối của thành phần đó, rồi khiến người dùng nhận hoặc thực thi nội dung không đáng tin cậy.

Tình huống này khác với việc dependency chỉ có lỗ hổng đã biết. Một phiên bản có lỗ hổng có thể vẫn được phát hành bởi maintainer hợp pháp; một dependency bị xâm phạm có thể chứa hành vi độc hại được cố ý đưa vào, kể cả khi chưa có mã định danh CVE hoặc cảnh báo từ nhà cung cấp. Vì vậy, kết quả quét lỗ hổng không đủ để kết luận một gói là an toàn.

Dependency bị xâm phạm có thể tác động đến nhiều lớp:

- **Mã nguồn và máy phát triển:** mã độc chạy khi cài đặt, mở dự án hoặc thực thi công cụ dành cho nhà phát triển.
- **CI/CD và môi trường build:** mã độc chạy trong runner có token, khóa ký, biến môi trường hoặc quyền truy cập kho mã.
- **Artifact và registry nội bộ:** bản dựng chứa mã bị chèn có thể được phát hành tiếp tới nhiều dịch vụ.
- **Môi trường chạy:** mã độc thực thi trong tiến trình ứng dụng, container, function hoặc plugin.
- **Dữ liệu và danh tính:** thông tin xác thực, dữ liệu khách hàng, cấu hình, khóa truy cập và quyền của workload có thể bị lạm dụng.

Điểm quan trọng là phạm vi sự cố không nhất thiết trùng với phạm vi ứng dụng trực tiếp khai báo gói. Một dependency bắc cầu (*transitive dependency*) có thể được kéo vào bởi thư viện khác; một công cụ chỉ dùng trong build vẫn có thể truy cập bí mật của pipeline.

## 2. Các con đường dependency bị xâm phạm

| Con đường | Cách xảy ra | Dấu hiệu cần kiểm tra |
|---|---|---|
| Chiếm tài khoản maintainer | Kẻ tấn công lấy mật khẩu, token hoặc phiên đăng nhập rồi phát hành phiên bản mới | Người phát hành, thời điểm, nội dung release hoặc quyền maintainer thay đổi bất thường |
| Chiếm kho mã nguồn | Tài khoản hoặc nhánh phát hành bị kiểm soát; mã độc được thêm vào trước khi đóng gói | Commit lạ, thay đổi workflow, tag hoặc lịch sử nhánh không khớp quy trình |
| Chiếm quy trình build | Runner, action, plugin hoặc secret của pipeline bị lạm dụng | Build chạy ngoài lịch, bước mới không được phê duyệt, artifact khác với mã nguồn đã duyệt |
| Registry hoặc máy chủ phân phối bị can thiệp | Metadata, tarball, image hoặc gói tải về bị thay thế | Hash khác, nguồn tải không đúng, chữ ký hoặc provenance không hợp lệ |
| Dependency confusion hoặc typosquatting | Hệ thống lấy nhầm gói cùng tên hoặc tên gần giống từ nguồn không đáng tin | Namespace, registry, chủ sở hữu hoặc tên gói khác với nguồn nội bộ dự kiến |
| Dependency bắc cầu bị xâm phạm | Gói được sử dụng gián tiếp kéo phiên bản độc hại vào ứng dụng | Lockfile hoặc SBOM có phiên bản đáng ngờ dù manifest không khai báo trực tiếp |
| Cache hoặc artifact cũ bị đầu độc | Cache dùng chung lưu nội dung không đáng tin cậy và tái sử dụng trong build sau | Nhiều build nhận cùng nội dung bất thường dù không có thay đổi mã nguồn |

Một số gói thực thi script trong quá trình cài đặt hoặc có plugin được nạp tự động. Một số khác chỉ chạy khi ứng dụng gọi một hàm cụ thể. Do đó, cần xác định cả việc gói có mặt trong môi trường lẫn điều kiện khiến mã của nó được thực thi.

## 3. Mô hình đường tấn công và bề mặt bị ảnh hưởng

Một đường tấn công thường gặp bắt đầu ở tài khoản phát hành hoặc pipeline của nhà cung cấp. Phiên bản độc hại được đẩy lên registry, sau đó được một dependency trực tiếp hoặc bắc cầu kéo vào CI. Runner có quyền truy cập secret thực thi mã độc; mã độc lấy token hoặc khóa, rồi dùng danh tính đó để truy cập kho mã, registry, cloud hoặc hệ thống dữ liệu.

```mermaid
flowchart TD
    A[Chiếm tài khoản maintainer hoặc pipeline] --> B[Phát hành package độc hại]
    B --> C[Registry phân phối phiên bản bị xâm phạm]
    C --> D[Ứng dụng hoặc dependency bắc cầu kéo package vào]
    D --> E[Máy phát triển hoặc CI thực thi mã package]
    E --> F[Secret và quyền của runner có nguy cơ bị lộ]
    F --> G[Truy cập kho mã, registry, cloud hoặc dữ liệu]
    G --> H[Artifact độc hại được phát hành tiếp]
```

Khi điều tra, hãy lập bản đồ các tài sản và ranh giới tin cậy liên quan:

1. **Nguồn dependency:** registry công khai, registry riêng, kho mã của nhà cung cấp, mirror và cache.
2. **Điểm kéo dependency vào:** manifest, lockfile, file cấu hình build, image nền, plugin và workflow CI.
3. **Nơi thực thi:** máy lập trình, runner, máy build, môi trường kiểm thử, staging, production và hệ thống triển khai.
4. **Danh tính và quyền:** token registry, tài khoản dịch vụ, khóa ký, cloud role, quyền truy cập source control và secret được inject vào job.
5. **Luồng dữ liệu:** dữ liệu được dependency đọc, gửi qua mạng, ghi vào log, lưu trong artifact hoặc truyền sang dịch vụ khác.
6. **Đường phát hành:** artifact nào được tạo từ build bị ảnh hưởng, đã ký hay chưa, được triển khai đến đâu và có được phân phối cho khách hàng hay đối tác không.

Sơ đồ này giúp xác định phạm vi theo bằng chứng. Chỉ thấy một package trong lockfile chưa chứng minh mã độc đã chạy; ngược lại, không thấy package trong manifest trực tiếp cũng chưa chứng minh hệ thống không bị ảnh hưởng.

## 4. Dấu hiệu phát hiện và nguồn bằng chứng

Không nên phụ thuộc vào một cảnh báo đơn lẻ. Hãy kết hợp dữ liệu từ quản lý dependency, registry, source control, CI/CD, endpoint, mạng và hệ thống runtime.

### 4.1. Dấu hiệu ở package và registry

- Phiên bản mới xuất hiện ngoài lịch phát hành hoặc không có thay đổi tương ứng trong kho mã nguồn.
- Tác giả, maintainer, namespace, URL tải hoặc registry của package thay đổi bất thường.
- Hash của tarball, image hoặc artifact không khớp với giá trị đã ghi nhận từ nguồn đáng tin cậy.
- Chữ ký, chứng thực build hoặc thông tin provenance thiếu, không hợp lệ hoặc trỏ tới workflow không được phép.
- Package thêm script cài đặt, binary, dependency mới, mã đã làm rối hoặc quyền truy cập không phù hợp với chức năng công bố.

### 4.2. Dấu hiệu ở máy phát triển và CI/CD

- Job cài dependency tạo tiến trình con, truy cập file nhạy cảm hoặc kết nối mạng không nằm trong hành vi dự kiến.
- Runner đọc secret không cần thiết cho bước build, hoặc token được dùng từ IP, thời điểm hay workload khác thường.
- Workflow, action, plugin, biến môi trường, cache key hoặc quyền của runner bị thay đổi ngoài quy trình duyệt.
- Artifact có hash khác với bản dựng tái lập từ commit và dependency đã xác minh.
- Có truy cập bất thường vào kho mã, registry, cloud API hoặc dịch vụ quản lý secret sau khi cài package.

### 4.3. Dấu hiệu ở runtime

- Tiến trình ứng dụng tạo kết nối ra ngoài tới domain hoặc địa chỉ chưa được phê duyệt.
- Xuất hiện tiến trình con, file, scheduled task hoặc thay đổi cấu hình không thuộc chức năng của ứng dụng.
- Lưu lượng truyền dữ liệu, mức sử dụng CPU, lỗi xác thực hoặc hành vi truy cập dữ liệu thay đổi đột ngột.
- Token hoặc tài khoản dịch vụ được sử dụng ngoài workload và thời gian dự kiến.

### 4.4. Bằng chứng cần bảo toàn

Ghi nhận thời điểm phát hiện và múi giờ; cảnh báo ban đầu; manifest và lockfile; SBOM nếu có; phiên bản, hash và nguồn tải package; log registry; commit, tag và workflow liên quan; log CI; hash artifact; log endpoint, DNS, proxy, firewall, cloud audit và runtime. Lưu bản sao ở vị trí có kiểm soát truy cập, giữ nguyên dấu thời gian và ghi người thu thập.

Không cài lại package đáng ngờ trên máy đang điều tra chỉ để xem nó hoạt động ra sao. Nếu cần phân tích động, sử dụng môi trường cô lập đã được phê duyệt, không chứa secret thật và không có đường truy cập ngoài không cần thiết.

## 5. Quy trình ứng phó sự cố

### Bước 1 — Xác nhận tín hiệu và mở hồ sơ sự cố

Ghi rõ package, phiên bản, hệ sinh thái, nguồn cảnh báo, thời điểm và tài sản đầu tiên có bằng chứng liên quan. Phân biệt ba trạng thái:

- **Nghi vấn:** có cảnh báo hoặc dấu hiệu bất thường nhưng chưa xác minh được package và phạm vi.
- **Có khả năng bị ảnh hưởng:** dependency đã xuất hiện trong môi trường hoặc build liên quan, nhưng chưa xác định mã độc đã thực thi.
- **Đã xác nhận xâm phạm:** có bằng chứng về package độc hại, thực thi trái phép, truy cập secret hoặc hành vi tấn công liên quan.

Chỉ định người điều phối sự cố, người phụ trách kỹ thuật và người ghi nhật ký quyết định. Thống nhất kênh trao đổi nội bộ được kiểm soát; ghi lại mọi thay đổi khẩn cấp.

### Bước 2 — Khoanh vùng nhanh

Ưu tiên chặn khả năng tiếp tục phát tán và thực thi:

1. Tạm dừng pipeline hoặc release có khả năng kéo phiên bản bị xâm phạm.
2. Chặn phiên bản hoặc hash đáng ngờ tại registry proxy, policy dependency hoặc hệ thống build; áp dụng phạm vi chặn rõ ràng để tránh vô tình chặn nhầm các gói hợp lệ.
3. Cô lập runner, máy build hoặc workload có bằng chứng thực thi đáng ngờ theo quy trình ứng cứu của tổ chức.
4. Tạm dừng phân phối artifact nghi vấn và xác định các môi trường đã nhận artifact đó.
5. Thu hồi token, khóa và phiên truy cập có khả năng đã lộ; vô hiệu hóa quyền của tài khoản hoặc workflow bị chiếm quyền.

Nếu runner có thể đã đọc secret, cần xem secret đó là có nguy cơ bị lộ cho tới khi điều tra chứng minh ngược lại. Thực hiện thu hồi trước, sau đó cấp lại thông tin xác thực mới qua kênh tin cậy. Xác định mọi nơi secret được tái sử dụng; không chỉ đổi giá trị trong một pipeline.

Khoanh vùng cần cân bằng giữa ngăn chặn và bảo toàn bằng chứng. Ghi lại trạng thái, log và hash cần thiết trước khi tắt hoặc tái tạo máy, trừ khi nguy cơ đang diễn ra buộc phải hành động tức thời. Mọi ngoại lệ phải được ghi vào nhật ký sự cố.

### Bước 3 — Xác định phạm vi ảnh hưởng

Tạo danh sách phiên bản bị nghi ngờ và truy vết chúng trong toàn bộ vòng đời phần mềm:

- Dự án và dịch vụ nào có package trong manifest, lockfile, SBOM, image hoặc artifact?
- Package được kéo trực tiếp hay gián tiếp? Dependency nào đưa nó vào?
- Phiên bản được tải vào thời điểm nào, từ registry nào, với hash nào?
- Build nào đã cài package? Job đó có chạy lifecycle script hoặc bước thực thi mã package không?
- Runner có secret, quyền mạng, quyền ghi registry, quyền ký hoặc quyền triển khai nào?
- Artifact từ build đó đã được lưu, ký, phát hành hoặc triển khai ở môi trường nào?
- Trong khoảng thời gian có nguy cơ, có dấu hiệu truy cập dữ liệu, đánh cắp thông tin xác thực hoặc di chuyển ngang không?

Kết hợp SBOM, lockfile, log tải package, lịch sử build và dữ liệu triển khai. SBOM cho biết thành phần được ghi nhận tại một thời điểm; nó không tự chứng minh thành phần đã chạy hay chưa bị thay thế sau khi tạo SBOM. Nếu thiếu dữ liệu, ghi rõ khoảng trống và mở rộng phạm vi điều tra theo mức quyền của môi trường đã tiếp xúc.

Ví dụ các lệnh kiểm kê phụ thuộc (chạy trong bản sao dự án hoặc môi trường điều tra đã được phê duyệt):

```bash
# Node.js: xem cây dependency đã cài
npm ls --all

# Node.js: tìm lý do một package xuất hiện trong cây dependency
# Thay ten-package-name bằng tên package cần kiểm tra
npm explain ten-package-name

# .NET: liệt kê cả dependency bắc cầu
dotnet list package --include-transitive

# Python: ghi nhận các package của môi trường hiện tại
python -m pip freeze

# Go: xem module được nhúng trong binary đã build
go version -m ./ten-binary
```

Các lệnh trên hỗ trợ kiểm kê, không thay thế việc đối chiếu hash, nguồn tải, log cài đặt và artifact. Chúng có thể cho kết quả khác nhau tùy lockfile, môi trường và phiên bản công cụ. Không chạy lệnh cài đặt hoặc cập nhật dependency trong môi trường nghi vấn trước khi đã kiểm soát rủi ro thực thi.

### Bước 4 — Đánh giá mức độ và tác động

Đánh giá theo bằng chứng về khả năng thực thi và quyền mà dependency có thể tiếp cận. Các câu hỏi trọng tâm:

- Mã độc có được tải xuống, giải nén, cài đặt hoặc thực thi không?
- Nó chạy trong môi trường build hay runtime? Có chạy trong máy lập trình của maintainer không?
- Nó có quyền đọc secret, file cấu hình, source code, dữ liệu khách hàng hoặc metadata cloud không?
- Kết nối mạng ra ngoài có xảy ra không? Đích đến và dữ liệu gửi đi là gì?
- Artifact bị ảnh hưởng có được ký bằng khóa tin cậy hoặc triển khai tới production không?
- Token, khóa hoặc tài khoản có thể bị sử dụng lại ở hệ thống khác không?

| Mức độ | Tình huống tham khảo | Hành động ưu tiên |
|---|---|---|
| Nghiêm trọng | Có bằng chứng mã độc chạy với quyền cao, secret/khóa ký bị truy cập, dữ liệu bị lấy đi hoặc artifact độc hại đã vào production | Kích hoạt quy trình sự cố nghiêm trọng; cô lập, thu hồi quyền, đánh giá phạm vi toàn bộ hệ thống liên quan và điều phối thông báo |
| Cao | Package độc hại đã chạy trong CI hoặc runtime có quyền đáng kể, nhưng chưa xác nhận được việc lấy dữ liệu | Dừng build/release liên quan, cô lập môi trường, luân chuyển secret có nguy cơ và truy vết artifact |
| Trung bình | Phiên bản bị xâm phạm có mặt trong môi trường nhưng chưa có bằng chứng thực thi; quyền tiếp cận hạn chế | Chặn phiên bản, xác minh đường thực thi, rà soát log và thay thế dependency có kiểm soát |
| Chưa xác định | Chỉ có cảnh báo chưa được xác minh, chưa thấy phiên bản trong tài sản đã kiểm kê | Xác minh nguồn cảnh báo, hoàn thiện inventory và tiếp tục giám sát theo thời hạn được giao |

Đây là khung tham khảo. Áp dụng quy định phân loại sự cố và ngưỡng thông báo của tổ chức. Khi thiếu log hoặc inventory, không tự động hạ mức độ; cần ghi nhận độ không chắc chắn và lý do chọn phạm vi điều tra.

### Bước 5 — Loại bỏ và dựng lại từ nguồn tin cậy

Sau khi đã chặn sự cố và xác định phiên bản thay thế đáng tin cậy:

1. Chọn phiên bản đã được xác minh từ registry và maintainer tin cậy; kiểm tra thông báo bảo mật, hash, chữ ký hoặc provenance khi hệ sinh thái hỗ trợ.
2. Cập nhật manifest và lockfile bằng quy trình review; kiểm tra diff để phát hiện thay đổi ngoài dự kiến trong toàn bộ cây dependency.
3. Xóa hoặc vô hiệu hóa cache và artifact có liên quan theo chính sách lưu giữ bằng chứng. Lưu bản phục vụ điều tra trước khi loại bỏ.
4. Dựng lại trong runner sạch từ commit đã duyệt, image nền đã xác minh và nguồn dependency được phép. Giới hạn secret và quyền mạng của job build.
5. Tạo lại SBOM, ghi hash artifact, nguồn build, phiên bản công cụ và thông tin provenance cần thiết.
6. Xác minh artifact mới không chứa phiên bản bị chặn và không có dấu hiệu bất thường trước khi phát hành.

Không coi việc xóa thư mục package hoặc đổi một dòng version là đã xử lý xong. Nếu mã độc đã chạy, máy build, token, khóa ký, artifact và dữ liệu mà nó có thể truy cập đều cần được đánh giá riêng. Nếu khóa ký bị lộ, cần xử lý việc thu hồi và thay thế theo quy trình quản lý khóa; việc build lại đơn thuần không làm chữ ký cũ trở nên đáng tin cậy.

### Bước 6 — Khôi phục và giám sát

Triển khai artifact đã xác minh theo từng giai đoạn. Bắt đầu ở môi trường kiểm thử, kiểm tra chức năng và log, sau đó triển khai theo nhóm nhỏ hoặc canary nếu kiến trúc hỗ trợ. Theo dõi kết nối mạng, hành vi tiến trình, lỗi xác thực, quyền truy cập và cảnh báo từ endpoint/cloud.

Chỉ mở lại pipeline hoặc phát hành khi các điều kiện đã được đáp ứng: phiên bản đáng ngờ bị chặn; runner và secret liên quan đã được xử lý; artifact mới được xác minh; chủ sở hữu dịch vụ chấp nhận rủi ro còn lại; và có người chịu trách nhiệm theo dõi sau khôi phục.

### Bước 7 — Đóng sự cố và rút kinh nghiệm

Hồ sơ đóng sự cố cần nêu rõ nguyên nhân gốc, đường xâm nhập, tài sản và dữ liệu có thể bị ảnh hưởng, thời gian tồn tại, hành động đã thực hiện, bằng chứng còn thiếu, quyết định chấp nhận rủi ro và người chịu trách nhiệm cho từng việc tiếp theo. Cập nhật inventory dependency, danh sách nguồn được phép, policy CI, quy trình quản lý secret và playbook ứng phó.

Nếu có nghĩa vụ thông báo cho khách hàng, đối tác, nhà cung cấp hoặc cơ quan có thẩm quyền, phối hợp với bộ phận phụ trách theo chính sách và yêu cầu pháp lý áp dụng. Thông tin thông báo phải dựa trên dữ kiện đã xác minh và phân biệt rõ điều đã biết với điều đang điều tra.

## 6. Ví dụ tình huống

Một dịch vụ xử lý ảnh khai báo thư viện `image-resizer`. Một bản phát hành mới của thư viện này bị phát hiện có script cài đặt tạo kết nối ra ngoài. Thư viện được cài trong CI; runner có token đọc kho mã và token đẩy image lên registry nội bộ.

Nhóm ứng phó thực hiện các bước sau:

1. Tạm dừng workflow build và chặn phiên bản đáng ngờ tại registry proxy.
2. Ghi lại log của các runner đã cài phiên bản đó, hash package, lockfile, log mạng và danh sách artifact được tạo trong khoảng thời gian liên quan.
3. Truy vấn inventory để tìm cả dịch vụ khai báo trực tiếp lẫn dịch vụ nhận package qua dependency bắc cầu.
4. Đối chiếu thời điểm cài đặt với log tiến trình và kết nối mạng. Xác định runner nào đã thực thi script và secret nào job đó có thể đọc.
5. Thu hồi token có nguy cơ, kiểm tra lịch sử sử dụng token, thay token mới và rà soát quyền ghi registry.
6. Dựng lại runner sạch, ghim phiên bản đã xác minh, tạo artifact mới và kiểm tra hash/SBOM trước khi triển khai.
7. Theo dõi registry, source control và cloud audit để phát hiện hành vi sử dụng thông tin xác thực cũ hoặc artifact không được phép.

Giả sử inventory cho thấy một dịch vụ khác chỉ có package trong lockfile của môi trường kiểm thử, nhưng chưa có log chứng minh script cài đặt đã chạy. Dịch vụ đó vẫn phải được ghi nhận là có khả năng tiếp xúc; nhóm điều tra tiếp tục xác minh cách cài đặt, runner và quyền truy cập trước khi kết luận mức ảnh hưởng. Việc package không được gọi trong luồng xử lý ảnh không đủ để loại trừ nguy cơ từ script cài đặt.

## 7. Phân công và thông tin cần trao đổi

| Vai trò | Trách nhiệm chính |
|---|---|
| Incident commander | Điều phối mức độ, thứ tự hành động, người tham gia và quyết định khôi phục |
| Chủ sở hữu ứng dụng | Cung cấp dependency inventory, luồng dữ liệu, môi trường triển khai và xác nhận chức năng sau khôi phục |
| Nhóm nền tảng/CI | Dừng pipeline, cô lập runner, kiểm tra cache, artifact, quyền build và provenance |
| Nhóm IAM/cloud | Thu hồi và cấp lại thông tin xác thực, kiểm tra quyền, audit log và dấu hiệu truy cập trái phép |
| Nhóm an ninh | Phân tích bằng chứng, xác định IOC, đánh giá phạm vi và đề xuất biện pháp ngăn chặn |
| Nhóm pháp chế/riêng tư/truyền thông | Đánh giá nghĩa vụ thông báo và điều phối nội dung trao đổi theo chính sách |

Khi bàn giao giữa các nhóm, luôn nêu package và phiên bản, hash, nguồn tải, thời gian, tài sản liên quan, trạng thái bằng chứng, quyền đã thu hồi, hành động còn mở và người nhận trách nhiệm. Tránh gửi secret hoặc dữ liệu nhạy cảm nguyên văn trong kênh trao đổi sự cố.

## 8. Biện pháp giảm khả năng tái diễn

Ứng phó tốt cần đi cùng giảm bề mặt tấn công của chuỗi cung ứng:

- Duy trì inventory dependency trực tiếp và bắc cầu; tạo SBOM cho artifact quan trọng và cập nhật theo từng bản phát hành.
- Dùng lockfile, review thay đổi dependency và giới hạn registry/namespace được phép; kiểm soát nguồn nội bộ để giảm nguy cơ dependency confusion.
- Xác minh hash, chữ ký và provenance khi có thể; ưu tiên quy trình phát hành có danh tính maintainer và build được xác thực.
- Giới hạn quyền của runner theo từng job; dùng token ngắn hạn, quyền tối thiểu và secret chỉ được cấp cho bước thực sự cần.
- Hạn chế kết nối mạng ra ngoài của môi trường build; ghi log việc tải package, truy cập secret và phát hành artifact.
- Kiểm soát script cài đặt, plugin và action bên thứ ba; ghim phiên bản hoặc commit đã review cho các thành phần chạy trong CI.
- Tách build khỏi môi trường production; không đưa dữ liệu khách hàng hoặc khóa production vào job không cần chúng.
- Duy trì khả năng dựng lại từ nguồn tin cậy, kiểm thử playbook thu hồi token và chặn package, đồng thời diễn tập tình huống dependency bắc cầu bị xâm phạm.

Các biện pháp này không loại bỏ hoàn toàn rủi ro từ nhà cung cấp. Chúng giảm số điểm có thể bị tấn công, giới hạn quyền mà dependency có thể sử dụng và giúp phát hiện, khoanh vùng sự cố nhanh hơn.

## 9. Checklist xử lý nhanh

- [ ] Ghi nhận package, phiên bản, hash, nguồn cảnh báo và thời điểm.
- [ ] Mở hồ sơ sự cố, chỉ định người điều phối và lưu nhật ký quyết định.
- [ ] Tạm dừng build/release liên quan; chặn phiên bản hoặc hash đáng ngờ.
- [ ] Bảo toàn log, lockfile, SBOM, artifact và bằng chứng từ registry/CI/runtime.
- [ ] Xác định dependency trực tiếp, bắc cầu, môi trường cài đặt và đường thực thi.
- [ ] Liệt kê runner, workload, artifact, secret, khóa và dữ liệu có thể đã tiếp xúc.
- [ ] Cô lập môi trường có bằng chứng xâm phạm; thu hồi và cấp lại thông tin xác thực có nguy cơ.
- [ ] Dựng lại từ nguồn, runner và dependency đã xác minh; tạo SBOM và kiểm tra artifact.
- [ ] Khôi phục theo giai đoạn, giám sát và ghi nhận rủi ro còn lại.
- [ ] Cập nhật inventory, policy, playbook và các hành động phòng ngừa có người phụ trách.

## 10. Những sai lầm cần tránh

**Chỉ chạy công cụ quét lỗ hổng.** Package độc hại có thể chưa có CVE. Cần đối chiếu phiên bản, hash, nguồn phát hành, hành vi thực thi và log.

**Chỉ sửa dependency trực tiếp.** Package đáng ngờ có thể được kéo vào gián tiếp hoặc nằm trong image nền, plugin và công cụ build. Cần truy vết toàn bộ cây dependency và artifact.

**Chỉ xóa package rồi tiếp tục build.** Runner, cache, secret, khóa ký và artifact cũ có thể vẫn bị ảnh hưởng. Cần xử lý cả môi trường thực thi và quyền đã tiếp xúc.

**Tin rằng package chưa được gọi thì không thể gây hại.** Script cài đặt, hook build hoặc plugin có thể chạy trước khi ứng dụng gọi API của package.

**Xóa log hoặc tái tạo máy trước khi lưu bằng chứng.** Việc đó có thể làm mất dữ liệu để xác định phạm vi và chứng minh hành động đã xảy ra. Hãy bảo toàn bằng chứng phù hợp trước khi thay đổi môi trường, trừ trường hợp cần chặn nguy cơ tức thời.

**Đóng sự cố ngay khi build thành công.** Build thành công không chứng minh artifact sạch, secret an toàn hoặc token cũ không còn bị lạm dụng. Cần xác minh và giám sát sau khôi phục.

## 11. Tự kiểm tra

1. Vì sao dependency có trong lockfile nhưng chưa có bằng chứng thực thi vẫn cần được điều tra?
2. Những nguồn dữ liệu nào giúp xác định một package bị xâm phạm đã đi vào CI và artifact nào được tạo từ build đó?
3. Nếu runner có thể đã đọc token registry, cần xử lý những tài sản và quyền nào ngoài việc đổi phiên bản package?
4. Vì sao SBOM và công cụ quét lỗ hổng không thể tự mình chứng minh một artifact an toàn?
5. Những điều kiện nào cần được xác minh trước khi mở lại pipeline và phát hành?

## Kết luận

Dependency bị xâm phạm là sự cố chuỗi cung ứng có thể lan từ một package sang máy phát triển, CI/CD, artifact, danh tính và dữ liệu. Phản ứng hiệu quả cần kết hợp kiểm kê dependency, bảo toàn bằng chứng, khoanh vùng, đánh giá quyền đã tiếp xúc, thu hồi thông tin xác thực, dựng lại từ nguồn tin cậy và giám sát sau khôi phục. Mỗi sự cố cũng cần làm rõ điểm yếu trong inventory, ranh giới tin cậy và quyền của quy trình build để giảm khả năng lặp lại.
