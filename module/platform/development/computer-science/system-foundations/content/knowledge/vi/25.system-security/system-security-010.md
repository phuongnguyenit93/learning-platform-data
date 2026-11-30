# Cập nhật thành phần, xác minh nguồn gốc và giảm rủi ro phụ thuộc

Một ứng dụng hiện đại hiếm khi được xây dựng hoàn toàn từ mã nguồn do nhóm phát triển tự viết. Nó thường dùng thư viện, framework, gói hệ điều hành, image container, công cụ build và dịch vụ bên ngoài. Những thành phần này giúp tăng tốc phát triển, nhưng mỗi phụ thuộc cũng mở rộng bề mặt tấn công và tạo thêm một mắt xích trong chuỗi cung ứng phần mềm.

Một lỗ hổng trong thư viện gián tiếp, một gói bị thay thế trên registry hoặc một bản build được tạo từ nguồn không rõ ràng đều có thể ảnh hưởng đến sản phẩm. Vì vậy, bảo vệ hệ thống cần quản lý vòng đời phụ thuộc, cập nhật có kiểm soát và xác minh nguồn gốc của thành phần trước khi đưa chúng vào build hoặc triển khai.

## 1. Chuỗi cung ứng phần mềm và rủi ro phụ thuộc

Chuỗi cung ứng phần mềm (software supply chain) là tập hợp con người, quy trình, hệ thống và thành phần tham gia tạo, phân phối và vận hành phần mềm. Một đường đi điển hình có thể gồm:

~~~mermaid
flowchart LR
    A["Mã nguồn và nhà phát triển"] --> B["Kho mã và hệ thống CI"]
    C["Thư viện, công cụ, image"] --> B
    B --> D["Build và kiểm thử"]
    D --> E["Artifact phát hành"]
    E --> F["Registry hoặc kho phân phối"]
    F --> G["Môi trường triển khai"]
~~~

Mỗi bước có thể trở thành điểm bị tấn công:

- Tài khoản nhà phát triển hoặc maintainer bị chiếm quyền.
- Kho mã bị sửa trái phép hoặc pipeline build chạy mã không được kiểm soát.
- Gói phụ thuộc bị thay thế, bị chiếm namespace hoặc phát hành phiên bản độc hại.
- Registry hoặc máy chủ phân phối bị xâm nhập.
- Artifact được tạo từ mã nguồn khác với mã đã review.
- Quy trình triển khai dùng thông tin xác thực quá rộng hoặc tải thành phần mới trong lúc chạy.

Một ứng dụng có thể không có lỗ hổng trong phần mã tự viết nhưng vẫn chịu rủi ro từ thư viện, compiler, action CI, base image hoặc công cụ đóng gói. Bảo vệ chuỗi cung ứng vì vậy phải bao phủ cả thành phần trực tiếp và gián tiếp.

## 2. Phân loại phụ thuộc và hiểu phạm vi ảnh hưởng

Phụ thuộc trực tiếp là thành phần được khai báo rõ trong dự án. Phụ thuộc gián tiếp (transitive dependency) là thành phần được một phụ thuộc khác kéo vào. Ví dụ, ứng dụng dùng thư viện HTTP; thư viện đó lại dùng parser và thư viện mã hóa. Một lỗ hổng trong parser có thể ảnh hưởng đến ứng dụng dù nhóm phát triển chưa từng khai báo parser trực tiếp.

Các loại phụ thuộc thường gặp:

| Loại | Ví dụ | Rủi ro cần quản lý |
|---|---|---|
| Runtime dependency | Thư viện được nạp khi ứng dụng chạy | Lỗ hổng có thể bị khai thác trong môi trường production |
| Development dependency | Framework kiểm thử, formatter, linter | Có thể chạy mã trong máy phát triển hoặc CI |
| Build dependency | Compiler, linker, plugin build | Có thể tác động đến artifact được tạo |
| Container/base image | Image hệ điều hành, runtime, package bên trong | Có thể chứa gói lỗi thời hoặc cấu hình không an toàn |
| CI/CD action và plugin | Action, runner extension, plugin triển khai | Có thể truy cập mã nguồn, secret và quyền triển khai |
| Dịch vụ bên ngoài | API, SaaS, registry | Rủi ro về quyền truy cập, tính sẵn sàng và nhà cung cấp |

Không phải mọi phụ thuộc đều có cùng mức rủi ro. Cần xem xét chức năng, vị trí thực thi, quyền mà thành phần được cấp, dữ liệu nó xử lý, mức độ phơi lộ mạng và khả năng cập nhật. Một công cụ build chỉ chạy trong CI vẫn đáng quan tâm nếu nó có quyền đọc secret hoặc ký artifact.

### 2.1. Xác định phụ thuộc thực tế

Manifest mô tả những gói dự án yêu cầu; lockfile ghi lại phiên bản cụ thể và thường cả thông tin integrity. Tuy nhiên, chỉ nhìn manifest cấp cao là chưa đủ vì cây phụ thuộc có thể rất sâu.

Nên tạo inventory từ các nguồn:

- Manifest và lockfile của từng hệ sinh thái.
- Kết quả phân tích dependency tree của package manager.
- Danh sách package trong image container và image base.
- Compiler, SDK, plugin, action và toolchain dùng trong pipeline.
- Thành phần được tải hoặc cài trong quá trình build và runtime.

Inventory cần ghi nhận tên, phiên bản, hệ sinh thái, nguồn tải, giấy phép, trạng thái hỗ trợ, quan hệ phụ thuộc và nhóm chịu trách nhiệm. Với thành phần nội bộ, cần có định danh và nơi phát hành có thể truy vết.

## 3. Cập nhật phụ thuộc là một phần của bảo trì bảo mật

Phần mềm và thư viện liên tục thay đổi. Maintainer có thể sửa lỗi, vá lỗ hổng, thay đổi API hoặc ngừng hỗ trợ phiên bản cũ. Giữ mọi phụ thuộc ở phiên bản ban đầu trong thời gian dài làm tăng nguy cơ tích lũy lỗ hổng và khiến việc nâng cấp sau này khó hơn.

Mặt khác, cập nhật ngay mọi phiên bản mới mà không kiểm tra có thể đưa lỗi tương thích, thay đổi hành vi hoặc mã độc vào sản phẩm. Quy trình tốt cần cân bằng tính kịp thời với khả năng kiểm soát.

### 3.1. Các loại cập nhật

- **Bản vá bảo mật:** sửa lỗ hổng đã xác định. Cần đánh giá mức độ nghiêm trọng, khả năng khai thác, mức phơi lộ và phạm vi ảnh hưởng.
- **Bản sửa lỗi:** khắc phục lỗi chức năng hoặc độ ổn định, có thể gián tiếp giảm rủi ro bảo mật.
- **Cập nhật tương thích:** nâng phiên bản trong cùng nhánh hoặc phiên bản chính để nhận sửa lỗi và cải tiến.
- **Nâng cấp phiên bản chính:** có thể thay đổi API, cấu hình, hành vi hoặc yêu cầu runtime; cần kế hoạch migration và kiểm thử đầy đủ.
- **Thay thế phụ thuộc:** chuyển sang dự án khác khi thư viện cũ không còn được bảo trì, có rủi ro cao hoặc không còn đáp ứng yêu cầu.

Không nên đánh giá cập nhật chỉ theo số phiên bản. Cần đọc release notes, advisory bảo mật, thay đổi API, điều kiện hỗ trợ và nguồn phát hành.

### 3.2. Đánh giá mức ưu tiên

Mức độ nghiêm trọng của CVE là một đầu vào, không phải toàn bộ quyết định. Một lỗ hổng có điểm CVSS cao nhưng thành phần không được sử dụng trong cấu hình triển khai có thể có mức phơi lộ khác với lỗ hổng có thể khai thác từ mạng trong chức năng đang mở công khai.

Khi ưu tiên, hãy xem xét:

- Thành phần có mặt trong artifact hoặc môi trường đang chạy không?
- Phiên bản bị ảnh hưởng có đúng với phiên bản đang dùng không?
- Chức năng dễ bị tổn thương có được gọi hoặc bật không?
- Kẻ tấn công có thể tiếp cận đầu vào liên quan không?
- Có exploit công khai hoặc dấu hiệu khai thác thực tế không?
- Lỗ hổng có thể dẫn đến thực thi mã, lộ dữ liệu, leo thang quyền hay từ chối dịch vụ không?
- Có bản vá, workaround hoặc phiên bản thay thế an toàn không?
- Việc cập nhật có nguy cơ gây gián đoạn dịch vụ hoặc mất tương thích không?

Cần phân biệt “gói có CVE” với “ứng dụng có thể bị khai thác”. Scanner có thể báo một gói bị ảnh hưởng nhưng không biết đầy đủ cấu hình, luồng dữ liệu và cách ứng dụng sử dụng thành phần. Kết quả tự động cần được xác minh theo ngữ cảnh.

## 4. Khóa phiên bản và quản lý tính lặp lại

Dependency pinning là việc xác định phiên bản cụ thể mà dự án chấp nhận. Lockfile thường ghi lại phiên bản chính xác của cả cây phụ thuộc, đôi khi kèm hash hoặc thông tin nguồn tải. Nhờ vậy, các lần cài đặt có thể tái tạo cùng một tập phiên bản hơn so với việc chỉ khai báo một dải phiên bản rộng.

Ví dụ, một manifest cho phép mọi phiên bản tương thích trong một dải có thể cài phiên bản khác nhau vào hai thời điểm. Lockfile giúp cố định lựa chọn cụ thể đã được kiểm thử.

### 4.1. Lockfile giải quyết vấn đề gì?

- Ghi nhận phiên bản cụ thể của phụ thuộc trực tiếp và gián tiếp.
- Giảm khác biệt giữa máy lập trình, CI và môi trường build.
- Giúp review thay đổi dependency như một phần của thay đổi mã nguồn.
- Có thể lưu thông tin integrity để phát hiện nội dung gói không khớp.
- Hỗ trợ tái tạo build và điều tra phiên bản từng được phát hành.

Lockfile không chứng minh gói an toàn. Nếu phiên bản bị khóa chứa lỗ hổng hoặc maintainer phát hành mã độc đúng lúc lockfile được cập nhật, dự án vẫn có thể gặp rủi ro. Lockfile cũng không thay thế xác minh nguồn, chữ ký, provenance hoặc kiểm thử.

### 4.2. Ví dụ theo hệ sinh thái

Với npm, dự án thường commit package-lock.json và dùng npm ci trong CI để cài đặt theo lockfile:

~~~sh
npm ci
~~~

npm ci yêu cầu lockfile phù hợp với manifest và được thiết kế cho cài đặt sạch, lặp lại. Nó không tự động chứng minh package đã được kiểm tra bảo mật.

Với Python, dự án có thể khóa phiên bản và hash của các gói trong requirements file, sau đó yêu cầu pip kiểm tra hash:

~~~sh
python -m pip install --require-hashes -r requirements.txt
~~~

Mỗi gói được cài cần có hash hợp lệ trong file yêu cầu. Hash phải được tạo từ artifact đã được xác minh và file chứa hash phải đến từ nguồn tin cậy. Nếu người tấn công có thể sửa cả gói lẫn file hash, kiểm tra hash sẽ không bảo vệ được.

Với Go, go.mod khai báo module và go.sum lưu checksum của module đã dùng. Có thể kiểm tra nội dung module trong module cache bằng:

~~~sh
go mod verify
~~~

Cơ chế checksum của hệ sinh thái có đặc điểm riêng. Nhóm phát triển cần dùng đúng quy trình của package manager, giữ lockfile hoặc checksum trong kiểm soát phiên bản và review mọi thay đổi dependency.

### 4.3. Pinning quá chặt cũng có chi phí

Khóa phiên bản giúp tính lặp lại, nhưng có thể khiến dự án bỏ lỡ bản vá nếu không có quy trình nâng cấp thường xuyên. Không nên xem lockfile là lý do để trì hoãn cập nhật vô thời hạn.

Một chính sách thực tế là:

1. Khóa phiên bản được dùng trong từng build.
2. Tự động phát hiện bản cập nhật và advisory mới.
3. Tạo thay đổi nâng cấp có phạm vi rõ ràng.
4. Kiểm thử, review và phát hành theo mức độ rủi ro.
5. Cập nhật lockfile cùng manifest và hồ sơ phát hành.

## 5. Xác minh nguồn gốc và tính toàn vẹn của thành phần

Xác minh nguồn gốc trả lời câu hỏi: thành phần này đến từ đâu, do ai hoặc quy trình nào tạo ra, và có đúng là artifact dự kiến hay không? Tính toàn vẹn trả lời câu hỏi: nội dung nhận được có bị thay đổi so với nội dung được công bố hoặc ký hay không?

Các cơ chế thường dùng gồm checksum, chữ ký số, provenance và attestations. Chúng bổ sung cho nhau.

### 5.1. Checksum và hash

Hash mật mã như SHA-256 tạo ra dấu vân tay có độ dài cố định từ nội dung. Khi tải một artifact, có thể tính hash và so sánh với giá trị được công bố qua kênh tin cậy.

~~~sh
sha256sum artifact.tar.gz
sha256sum --check SHA256SUMS
~~~

Checksum hữu ích để phát hiện nội dung bị hỏng hoặc không khớp với bản công bố. Nhưng checksum tự nó không xác thực người phát hành. Nếu artifact và file checksum đều được tải từ cùng một nguồn đã bị xâm nhập, kẻ tấn công có thể thay cả hai.

Vì vậy, hash cần được đối chiếu với giá trị được phân phối qua một kênh tin cậy hoặc được bảo vệ bằng chữ ký số.

### 5.2. Chữ ký số

Chữ ký số dùng khóa riêng để ký dữ liệu hoặc hash của dữ liệu; bên xác minh dùng khóa công khai tương ứng để kiểm tra chữ ký. Nếu chữ ký hợp lệ, nội dung được xác minh khớp với nội dung đã ký và có quan hệ với khóa ký.

Tuy nhiên, chữ ký hợp lệ không tự động chứng minh phần mềm an toàn. Nó chứng minh một khóa đã ký nội dung. Người nhận vẫn phải xác định:

- Khóa công khai có thực sự thuộc nhà phát hành dự kiến không?
- Khóa có bị thu hồi hoặc lộ không?
- Danh tính người ký có được xác minh theo chính sách không?
- Chữ ký bao phủ đúng artifact và metadata cần thiết không?
- Artifact có được tạo từ mã nguồn và quy trình đã review không?

Ví dụ với GnuPG, quy trình khái quát là kiểm tra chữ ký detached của gói:

~~~sh
gpg --verify artifact.tar.gz.asc artifact.tar.gz
~~~

Lệnh này chỉ có ý nghĩa khi khóa công khai của nhà phát hành đã được lấy và xác minh qua nguồn đáng tin cậy. Thông báo chữ ký hợp lệ từ một khóa không xác định không đủ để quyết định tin cậy artifact.

### 5.3. Provenance và attestation

Provenance là thông tin mô tả nguồn đầu vào và quy trình tạo ra artifact, chẳng hạn:

- Kho mã và revision được dùng.
- Danh tính hệ thống hoặc workflow build.
- Thời điểm và môi trường build.
- Builder, toolchain và các tham số quan trọng.
- Các dependency hoặc nguồn đầu vào.
- Định danh artifact được tạo.

Attestation là một tuyên bố có cấu trúc được gắn với một chủ thể hoặc artifact và có thể được ký để xác minh. Provenance có thể được phát hành dưới dạng attestation.

Một provenance đáng tin cậy giúp người nhận kiểm tra artifact có được tạo bởi builder được chấp thuận, từ revision mong đợi và theo quy trình đã định hay không. Nó làm tăng khả năng truy vết và phát hiện build không rõ nguồn gốc.

SLSA là một khung thực hành nhằm nâng mức bảo đảm cho chuỗi cung ứng phần mềm, trong đó provenance và mức độ bảo vệ quy trình build là những khía cạnh quan trọng. In-toto cung cấp mô hình mô tả và xác minh các bước trong chuỗi cung ứng. Sigstore cung cấp hệ sinh thái ký và xác minh artifact, có thể kết hợp danh tính và transparency log.

Các chuẩn và công cụ này không tự động bảo đảm mã nguồn không có lỗ hổng. Chúng giúp kiểm chứng nguồn gốc và quy trình tạo artifact, từ đó giảm nguy cơ artifact bị thay thế hoặc được tạo từ một build không được phép.

## 6. SBOM: danh mục thành phần phần mềm

Software Bill of Materials (SBOM) là danh mục các thành phần có trong một phần mềm hoặc artifact. SBOM có thể mô tả tên gói, phiên bản, nhà cung cấp, định danh, quan hệ phụ thuộc, giấy phép và thông tin hash tùy định dạng.

Hai định dạng phổ biến là SPDX và CycloneDX. SBOM có thể được tạo trong quá trình build hoặc phân tích artifact đã đóng gói.

### 6.1. SBOM giúp ích như thế nào?

- Biết ứng dụng chứa thành phần nào, kể cả phụ thuộc gián tiếp.
- Tìm các artifact bị ảnh hưởng khi có advisory hoặc CVE mới.
- Hỗ trợ đánh giá giấy phép và nghĩa vụ phân phối.
- Cung cấp dữ liệu cho kiểm kê, quản lý vòng đời và ứng phó sự cố.
- Giúp khách hàng và nhóm vận hành hiểu thành phần được phát hành.

SBOM chỉ hữu ích khi phản ánh đúng artifact thực tế. SBOM tạo từ manifest có thể bỏ sót gói được cài thêm trong image hoặc dependency được tải trong build. Cần xác định phạm vi và thời điểm tạo SBOM, sau đó gắn nó với digest của artifact tương ứng.

### 6.2. SBOM không phải chứng nhận an toàn

Một SBOM đầy đủ không chứng minh các thành phần không có lỗ hổng. Nó là danh mục để truy vấn và phân tích. Một số thông tin có thể thiếu, tên gói có thể không chuẩn hóa hoặc phiên bản không đủ để ánh xạ chính xác đến advisory.

Nên kết hợp SBOM với:

- Quét lỗ hổng theo cơ sở dữ liệu advisory phù hợp.
- Kiểm tra nguồn và chữ ký.
- Phân tích cấu hình, cách sử dụng và mức phơi lộ.
- Chính sách giấy phép và trạng thái bảo trì.
- Kiểm thử và review thay đổi.

## 7. Rủi ro thường gặp trong chuỗi cung ứng

### 7.1. Chiếm quyền maintainer hoặc tài khoản phát hành

Kẻ tấn công có thể chiếm tài khoản của người duy trì gói, lấy token phát hành hoặc khai thác quy trình publish yếu để phát hành phiên bản độc hại. Gói có tên và lịch sử đáng tin cậy vẫn có thể bị xâm nhập nếu tài khoản hoặc pipeline phát hành bị chiếm.

Biện pháp giảm rủi ro gồm xác thực đa yếu tố, token ngắn hạn, phân quyền phát hành, bảo vệ nhánh, review bắt buộc và xác minh chữ ký/provenance.

### 7.2. Typosquatting và dependency confusion

Typosquatting lợi dụng việc người dùng gõ nhầm tên gói hoặc chọn gói có tên gần giống một gói phổ biến. Dependency confusion xảy ra khi công cụ phân giải dependency chọn nhầm gói cùng tên từ registry công khai thay vì registry nội bộ do cấu hình ưu tiên nguồn không chặt chẽ.

Nên:

- Dùng namespace nội bộ rõ ràng và được bảo vệ.
- Cấu hình registry theo phạm vi gói.
- Tránh tự động tìm gói nội bộ trên registry công khai.
- Review dependency mới, nhất là gói có tên gần giống gói hiện có.
- Kiểm tra maintainer, lịch sử phát hành, nguồn repository và metadata.

### 7.3. Gói bị bỏ hoang hoặc không còn được bảo trì

Một dự án không còn maintainer có thể không nhận bản vá dù có lỗ hổng mới. Một dự án vẫn phát hành thường xuyên nhưng thiếu review hoặc minh bạch cũng có thể tạo rủi ro.

Theo dõi ngày phát hành gần nhất, hoạt động bảo trì, chính sách hỗ trợ phiên bản, thời gian phản hồi issue, quy trình xử lý lỗ hổng và khả năng thay thế. Số lượng sao hoặc lượt tải không phải bằng chứng đủ về độ tin cậy.

### 7.4. Build script và lifecycle script

Một số package manager cho phép gói chạy script khi cài đặt hoặc build. Script có thể thực thi trong máy lập trình hoặc CI, nơi có token, khóa ký và quyền truy cập repository.

Giảm rủi ro bằng cách:

- Hạn chế chạy script cài đặt tự động khi không cần thiết.
- Chạy build trong môi trường cô lập, có quyền tối thiểu.
- Không đưa secret dài hạn vào job chạy mã từ pull request không tin cậy.
- Dùng token ngắn hạn, giới hạn repository và phạm vi thao tác.
- Review thay đổi script, plugin và action như review mã nguồn.
- Ghi lại log và provenance của build.

### 7.5. Base image và thành phần hệ điều hành

Image container có thể chứa hàng trăm gói hệ điều hành. Dùng tag như latest khiến nội dung image có thể thay đổi giữa các lần build. Pin image theo digest giúp xác định chính xác nội dung đầu vào, nhưng vẫn cần quy trình cập nhật digest khi có bản vá.

Nên dùng image tối giản, chỉ cài gói cần thiết, quét image được tạo và theo dõi trạng thái hỗ trợ của base image. Việc giảm kích thước image không tự động bảo đảm an toàn, nhưng giảm số thành phần cũng làm giảm bề mặt cần quản lý.

## 8. Quy trình cập nhật phụ thuộc có kiểm soát

Một quy trình thực tế nên biến thay đổi dependency thành thay đổi có thể review, kiểm thử, truy vết và rollback.

~~~mermaid
flowchart TD
    A["Inventory và theo dõi advisory"] --> B["Đánh giá mức độ ảnh hưởng"]
    B --> C["Chọn phiên bản hoặc bản vá"]
    C --> D["Cập nhật manifest và lockfile"]
    D --> E["Kiểm tra nguồn, hash, chữ ký"]
    E --> F["Build trong môi trường kiểm soát"]
    F --> G["Test và quét bảo mật"]
    G --> H{"Đạt tiêu chí?"}
    H -->|"Không"| I["Điều tra, sửa hoặc rollback"]
    H -->|"Có"| J["Review và phát hành"]
    J --> K["Theo dõi sau triển khai"]
~~~

### 8.1. Inventory và phát hiện thay đổi

Duy trì danh sách phụ thuộc của từng ứng dụng và artifact. Tự động kiểm tra advisory và bản cập nhật, nhưng cần phân loại kết quả theo phiên bản thực tế và phạm vi sử dụng.

Công cụ tự động có thể tạo pull request nâng phiên bản, nhưng không nên tự động merge mọi thay đổi. Các bản nâng cấp lớn, dependency mới hoặc thay đổi nguồn registry cần review kỹ hơn.

### 8.2. Kiểm tra thay đổi trước khi build

Review diff của manifest và lockfile. Một thay đổi nhỏ ở manifest có thể kéo theo hàng chục dependency gián tiếp mới. Xác minh nguồn registry, tên gói, phiên bản, hash và metadata.

Nếu gói có chữ ký hoặc provenance, xác minh theo danh tính và builder được chấp thuận. Không chấp nhận chỉ vì một checksum được đặt cạnh artifact nếu chưa biết ai cung cấp checksum đó.

### 8.3. Build và kiểm thử trong môi trường cô lập

Pipeline nên:

- Dùng runner và image build được quản lý.
- Tách quyền build khỏi quyền phát hành khi phù hợp.
- Giới hạn network access và nguồn tải dependency.
- Dùng cache có kiểm soát và xác minh nội dung cache.
- Không cấp secret triển khai cho job không cần chúng.
- Chạy unit test, integration test và kiểm thử tương thích.
- Quét lỗ hổng trên dependency và artifact cuối cùng.
- Tạo SBOM và provenance gắn với digest artifact.

Build cô lập giúp giảm ảnh hưởng nếu một dependency hoặc script cài đặt độc hại. Tuy nhiên, môi trường build vẫn cần được vá và bảo vệ.

### 8.4. Triển khai theo giai đoạn và theo dõi

Với dịch vụ quan trọng, triển khai theo canary hoặc từng nhóm nhỏ để quan sát lỗi trước khi mở rộng. Theo dõi crash, latency, error rate, log, tài nguyên và cảnh báo bảo mật. Có kế hoạch rollback hoặc roll-forward rõ ràng.

Rollback không phải lúc nào cũng an toàn: phiên bản mới có thể đã thay đổi schema dữ liệu hoặc định dạng lưu trữ. Cần kiểm tra khả năng tương thích ngược và quy trình migration trước khi phát hành.

## 9. Quản lý phụ thuộc trong CI/CD

Pipeline có quyền đọc mã nguồn, tạo artifact, truy cập registry và đôi khi phát hành hoặc triển khai production. Do đó, CI/CD là một phần quan trọng của bề mặt tấn công chuỗi cung ứng.

Một số nguyên tắc:

- Pin action, plugin và tool theo phiên bản hoặc digest bất biến khi hệ sinh thái hỗ trợ.
- Ưu tiên action chính thức hoặc đã được đánh giá, giới hạn quyền của token.
- Dùng protected branch, review bắt buộc và kiểm soát thay đổi workflow.
- Tách pipeline kiểm thử mã không tin cậy khỏi pipeline phát hành.
- Dùng runner tạm thời hoặc tái tạo sạch khi phù hợp.
- Giữ secret ngoài log và chỉ cấp cho job cần thiết.
- Ký artifact trong bước phát hành được kiểm soát.
- Lưu metadata để truy ngược artifact về revision và lần build.

Không nên để một pull request từ nguồn không tin cậy chạy job có quyền phát hành, truy cập khóa ký hoặc secret production. Nếu cần kiểm thử, hãy dùng môi trường và quyền hạn riêng.

## 10. Xử lý khi phát hiện dependency bị xâm nhập

Khi có thông tin một gói bị xâm nhập hoặc phát hành phiên bản độc hại, phản ứng cần nhanh nhưng có kiểm soát. Không chỉ gỡ phiên bản khỏi manifest rồi coi sự cố đã kết thúc.

Quy trình ứng phó có thể gồm:

1. **Xác định phạm vi:** tìm mọi ứng dụng, branch, image và artifact đã dùng phiên bản bị ảnh hưởng.
2. **Đối chiếu thời gian:** xác định khi nào phiên bản được tải, build, phát hành và triển khai.
3. **Cô lập:** ngăn pipeline tiếp tục lấy gói độc hại; chặn phiên bản hoặc nguồn tải theo chính sách.
4. **Đánh giá thực thi:** xác định package có chạy script cài đặt, build hay runtime không và có quyền nào.
5. **Kiểm tra dấu hiệu xâm nhập:** xem log CI, token sử dụng, tiến trình, thay đổi mã và hoạt động mạng liên quan.
6. **Thay thế an toàn:** chuyển sang phiên bản đã xác minh hoặc bản thay thế, tạo artifact mới và triển khai theo quy trình ứng phó.
7. **Xử lý thông tin xác thực:** thu hồi hoặc xoay vòng secret nếu có khả năng bị lộ.
8. **Lưu bằng chứng:** giữ log, digest, SBOM, provenance và thông tin thời điểm để phục vụ điều tra.
9. **Rút kinh nghiệm:** cập nhật chính sách registry, quyền pipeline, kiểm soát phát hành và cảnh báo.

Nếu package có khả năng đã thực thi mã trong CI, cần xem runner và secret mà job có thể truy cập như một phần phạm vi sự cố. Xóa package khỏi cache không đủ nếu mã độc đã chạy và có thể đã sao chép thông tin xác thực.

## 11. Đo lường hiệu quả quản lý phụ thuộc

Một quy trình tốt cần có chỉ số để biết rủi ro đang giảm hay tăng. Một số chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ artifact có SBOM | Mức độ bao phủ inventory thành phần |
| Tỷ lệ artifact có provenance hợp lệ | Khả năng truy vết nguồn và quy trình build |
| Số dependency hết hỗ trợ | Mức phụ thuộc vào thành phần không còn nhận bản vá |
| Thời gian từ advisory đến đánh giá | Tốc độ xác định phạm vi ảnh hưởng |
| Thời gian từ bản vá đến triển khai | Khả năng đưa bản sửa vào môi trường thực tế |
| Số dependency không rõ nguồn | Mức độ kiểm soát registry và nguồn tải |
| Tỷ lệ build tái tạo được | Mức độ nhất quán giữa các lần build |
| Số pipeline có quyền vượt nhu cầu | Mức độ tuân thủ nguyên tắc quyền tối thiểu |

Không nên tối ưu một chỉ số đơn lẻ. Ví dụ, tăng tỷ lệ cập nhật nhanh nhưng bỏ qua kiểm thử có thể làm tăng sự cố vận hành. Mục tiêu là giảm thời gian phơi lộ trước lỗ hổng trong khi vẫn duy trì tính ổn định và khả năng truy vết.

## 12. Những nhầm lẫn thường gặp

- **Lockfile bảo đảm dependency an toàn:** lockfile giúp tái tạo phiên bản; nó không chứng minh phiên bản đó không có lỗ hổng.
- **Hash hợp lệ chứng minh nhà phát hành đáng tin:** hash chỉ xác nhận nội dung khớp với giá trị so sánh; cần nguồn tin cậy hoặc chữ ký để xác thực nguồn.
- **Chữ ký hợp lệ nghĩa là phần mềm không có mã độc:** chữ ký gắn artifact với khóa ký; cần xác minh danh tính, quy trình và nội dung.
- **SBOM là chứng nhận bảo mật:** SBOM là danh mục thành phần, không phải kết quả chứng minh mọi thành phần an toàn.
- **Không dùng trực tiếp một thư viện nghĩa là không bị ảnh hưởng:** dependency gián tiếp có thể đưa thư viện đó vào ứng dụng.
- **Cập nhật phiên bản mới nhất luôn là lựa chọn tốt nhất:** cần xem tương thích, nguồn phát hành, release notes và kết quả kiểm thử.
- **Quét lỗ hổng không có cảnh báo nghĩa là không có rủi ro:** dữ liệu advisory có thể thiếu hoặc chưa nhận diện được phiên bản; scanner cũng không bao phủ mọi kiểu tấn công.
- **Chỉ cần bảo vệ mã nguồn:** build runner, registry, action, compiler và secret đều thuộc chuỗi cung ứng.
- **Xóa phiên bản bị xâm nhập khỏi manifest là đủ:** artifact đã build, cache, môi trường triển khai và secret có thể đã bị ảnh hưởng.

## 13. Checklist bảo vệ phụ thuộc

Trước khi đưa một thành phần vào dự án hoặc phát hành bản build, hãy kiểm tra:

- [ ] Đã xác định phụ thuộc trực tiếp và gián tiếp.
- [ ] Có manifest và lockfile được quản lý trong kiểm soát phiên bản.
- [ ] Đã kiểm tra maintainer, nguồn registry, lịch sử phát hành và trạng thái hỗ trợ.
- [ ] Đã đánh giá advisory bảo mật và phạm vi sử dụng thực tế.
- [ ] Phiên bản và nội dung gói được cố định hoặc xác minh theo cơ chế của hệ sinh thái.
- [ ] Checksum được lấy từ nguồn tin cậy; chữ ký được xác minh với khóa và danh tính phù hợp.
- [ ] Provenance được kiểm tra khi có yêu cầu bảo đảm nguồn gốc build.
- [ ] SBOM gắn với đúng artifact được phát hành.
- [ ] Build chạy trong môi trường cô lập với quyền tối thiểu.
- [ ] CI/CD action, plugin, base image và toolchain được quản lý như dependency.
- [ ] Thay đổi được kiểm thử, review và triển khai theo giai đoạn phù hợp.
- [ ] Có quy trình ứng phó khi package hoặc maintainer bị xâm nhập.
- [ ] Có kế hoạch cập nhật, thay thế và loại bỏ thành phần hết hỗ trợ.

## 14. Kết luận

Phụ thuộc phần mềm là một phần của hệ thống cần được quản lý như tài sản bảo mật. Việc kiểm kê phụ thuộc trực tiếp và gián tiếp, khóa phiên bản, cập nhật có kiểm soát và theo dõi advisory giúp giảm thời gian phơi lộ trước lỗ hổng. Xác minh checksum, chữ ký, provenance và SBOM giúp kiểm tra tính toàn vẹn, nguồn gốc và thành phần của artifact.

Không có một công cụ riêng lẻ nào bảo đảm chuỗi cung ứng an toàn. Cần kết hợp nguồn phát hành đáng tin cậy, quyền tối thiểu, build cô lập, kiểm thử, review, truy vết và quy trình ứng phó sự cố. Khi mỗi dependency và artifact đều có nguồn gốc, phiên bản và người chịu trách nhiệm rõ ràng, tổ chức có thể cập nhật nhanh hơn mà vẫn kiểm soát được rủi ro và độ tin cậy của hệ thống.
