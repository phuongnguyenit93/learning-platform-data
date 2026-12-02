# Artifact là gì và quan hệ với mã nguồn tạo ra nó

Trong quy trình triển khai phần mềm, mã nguồn là nơi nhóm phát triển mô tả hành vi mong muốn của ứng dụng, còn **artifact** là sản phẩm cụ thể được tạo ra từ mã nguồn và các đầu vào của quá trình build để kiểm thử, lưu trữ, chuyển giao hoặc triển khai. Artifact có thể là file thực thi, gói cài đặt, thư viện, gói frontend, container image, gói serverless hoặc một đơn vị phân phối khác.

Hiểu đúng quan hệ giữa mã nguồn và artifact giúp nhóm trả lời những câu hỏi quan trọng: phiên bản đang chạy được tạo từ commit nào, build đã sử dụng những phụ thuộc nào, artifact có đúng là bản đã kiểm thử hay không, và làm thế nào để triển khai cùng một nội dung qua staging và production.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, artifact là cầu nối giữa công việc phát triển và môi trường đích. Artifact cần có danh tính rõ ràng, có thể truy vết về nguồn tạo ra nó và được quản lý nhất quán trong suốt vòng đời triển khai.

## 1. Artifact là gì?

Artifact là đầu ra được tạo hoặc đóng gói từ một quy trình kỹ thuật để một hệ thống khác có thể sử dụng. Trong phát triển phần mềm, artifact thường là sản phẩm của bước build, package hoặc publish.

Ví dụ:

- Ứng dụng Java có thể tạo file JAR hoặc WAR.
- Ứng dụng .NET có thể tạo thư mục publish hoặc gói triển khai.
- Ứng dụng frontend có thể tạo bộ HTML, CSS, JavaScript và tài nguyên tĩnh.
- Dịch vụ chạy trong container có thể tạo container image.
- Hàm serverless có thể được đóng gói thành file ZIP hoặc gói triển khai theo định dạng của nền tảng.
- Thư viện dùng chung có thể được đóng gói thành package để các ứng dụng khác sử dụng.
- Hạ tầng khai báo bằng mã có thể được đóng gói thành module hoặc chart có thể phân phối.

Một artifact thường có những đặc điểm sau:

1. **Có nội dung xác định:** chứa mã đã biên dịch, tài nguyên, thư viện hoặc cấu trúc cần thiết để hệ thống tiêu thụ nó.
2. **Có định danh:** được gắn phiên bản, mã build, digest hoặc một định danh duy nhất khác.
3. **Có nguồn gốc:** có thể liên kết với commit, repository, quy trình build và các đầu vào liên quan.
4. **Có thể lưu trữ và truy xuất:** được lưu trong artifact repository, package registry, container registry hoặc kho phân phối phù hợp.
5. **Có thể kiểm tra:** có thể xác minh tính toàn vẹn, chữ ký, metadata và kết quả kiểm thử trước khi triển khai.

Không phải mọi file sinh ra trong thư mục build đều là artifact triển khai. File tạm, log, cache biên dịch và dữ liệu phục vụ debug có thể chỉ là đầu ra trung gian. Một artifact có ý nghĩa triển khai khi nó được xác định là sản phẩm cần lưu giữ, chuyển giao hoặc tiêu thụ ở bước tiếp theo.

## 2. Phân biệt mã nguồn, đầu ra build và artifact

Ba khái niệm này liên quan nhưng không đồng nhất:

| Khái niệm | Nội dung | Vai trò |
|---|---|---|
| Mã nguồn (source code) | File mã, cấu hình build, tài nguyên và định nghĩa phụ thuộc do nhóm phát triển quản lý | Mô tả phần mềm cần tạo ra |
| Đầu ra build (build output) | Các file và kết quả trung gian được công cụ build sinh ra | Phục vụ quá trình biên dịch, kiểm thử hoặc đóng gói |
| Artifact | Sản phẩm được chọn, định danh và lưu giữ để phân phối hoặc triển khai | Là đầu vào cụ thể của các bước tiếp theo trong CI/CD |

Ví dụ, một dự án frontend có thể chứa mã TypeScript, file cấu hình bundler, ảnh và stylesheet. Công cụ build biên dịch TypeScript, tối ưu tài nguyên và sinh ra nhiều file trong thư mục output. Pipeline có thể đóng gói toàn bộ thư mục đó thành một archive có phiên bản, tạo checksum rồi tải lên artifact repository. Archive đã được định danh và lưu trữ là artifact được chuyển giao.

Với container, mã nguồn và Dockerfile là đầu vào; quá trình build tạo các layer và image; image được gắn tag, xác định bằng digest và đẩy lên registry là artifact có thể triển khai. Khi cluster kéo image theo digest, nó lấy đúng nội dung đã được định danh.

Một số quy trình dùng trực tiếp một đầu ra build làm artifact, ví dụ file JAR vừa tạo được tải lên repository. Trong trường hợp đó, hai khái niệm có thể trùng về mặt vật lý, nhưng vai trò của chúng vẫn khác nhau: build output nói về cách file được sinh ra; artifact nói về sản phẩm được quản lý và tiêu thụ trong vòng đời phát hành.

## 3. Quan hệ giữa mã nguồn và artifact

Artifact không chỉ được tạo từ một file mã nguồn. Nó thường là kết quả kết hợp nhiều đầu vào:

- Mã nguồn tại một commit hoặc revision xác định.
- Các thư viện và package phụ thuộc.
- Phiên bản compiler, runtime và công cụ build.
- Tập tin cấu hình build, script, plugin và tham số build.
- Tài nguyên tĩnh, file mẫu, schema hoặc mã sinh tự động.
- Base image và các gói hệ điều hành nếu tạo container image.
- Tham số build được phép ảnh hưởng tới nội dung đầu ra.

Có thể mô tả quan hệ này như sau:

**Artifact = Build(source revision, dependencies, toolchain, build configuration, build parameters)**

Đây là biểu thức khái niệm, không phải công thức tính toán. Nó nhấn mạnh rằng chỉ biết commit mã nguồn thường chưa đủ để tái tạo chính xác artifact. Hai lần build cùng một commit nhưng dùng phiên bản compiler, thư viện hoặc base image khác nhau có thể tạo ra kết quả khác nhau.

Sơ đồ khái quát:

~~~mermaid
flowchart TD
    S["Mã nguồn tại commit/revision"] --> B["Quy trình build"]
    D["Thư viện và package phụ thuộc"] --> B
    T["Compiler, runtime và toolchain"] --> B
    C["Build configuration và tham số"] --> B
    R["Tài nguyên và mã sinh tự động"] --> B
    B --> O["Build output"]
    O --> V["Kiểm tra và đóng gói"]
    V --> A["Artifact có định danh"]
    A --> P["Artifact repository / registry"]
    P --> E["Môi trường kiểm thử"]
    P --> F["Môi trường production"]
~~~

Sơ đồ thể hiện một nguyên tắc quan trọng: môi trường kiểm thử và production nên lấy cùng một artifact đã được xác minh. Nếu mỗi môi trường tự build lại từ mã nguồn, nhóm có thể vô tình triển khai các nội dung khác nhau dù cùng ghi một số phiên bản.

### Một commit có thể tạo nhiều artifact

Một commit có thể tạo nhiều artifact khi pipeline build nhiều thành phần hoặc nhiều biến thể:

- Một repository dạng monorepo có thể tạo image cho API, worker và frontend.
- Một thư viện có thể được đóng gói cho nhiều nền tảng.
- Một ứng dụng có thể tạo gói cho Linux, Windows và macOS.
- Một image có thể được build cho nhiều kiến trúc CPU.
- Một bản phát hành có thể bao gồm binary, migration package, chart và metadata.

Vì vậy, không nên giả định một commit luôn tương ứng với duy nhất một artifact. Cần có quan hệ truy vết rõ ràng từ một revision tới tập artifact được tạo ra, và từ mỗi artifact trở lại đúng đầu vào build.

### Nhiều commit có thể tạo artifact khác nhau

Mỗi commit mới có thể thay đổi mã, tài nguyên hoặc cấu hình build. Dù phần thay đổi nhỏ, artifact vẫn nên được định danh riêng để tránh nhầm lẫn. Một tag như **latest** không đủ để xác định nội dung bất biến vì tag có thể được trỏ tới image khác trong tương lai.

## 4. Các loại artifact thường gặp trong triển khai

### 4.1. Gói nhị phân và gói cài đặt

Các ứng dụng được biên dịch có thể tạo file thực thi, JAR, WAR, DLL, package cài đặt hoặc archive. Artifact thường chứa mã đã biên dịch và tài nguyên cần thiết để chạy.

Ví dụ, dịch vụ Java có thể được đóng gói thành file JAR. Hệ thống triển khai tải đúng file JAR từ repository, cung cấp cấu hình môi trường và khởi chạy bằng runtime tương thích.

### 4.2. Container image

Container image là một artifact bao gồm filesystem layers, metadata và cấu hình mặc định cần để tạo container. Image thường được xây dựng từ Dockerfile hoặc một định nghĩa build tương đương.

Một image có thể được tham chiếu bằng tag:

~~~text
registry.example.com/payments-api:2.8.1
~~~

Tag dễ đọc và tiện cho con người, nhưng có thể thay đổi nếu registry cho phép ghi đè. Digest xác định nội dung image theo phép băm:

~~~text
registry.example.com/payments-api@sha256:abcdef...
~~~

Khi triển khai cần bảo đảm dùng đúng image đã kiểm thử, tham chiếu bằng digest giúp loại bỏ sự mơ hồ do tag bị thay đổi. Giá trị digest ở trên chỉ là ví dụ minh họa.

### 4.3. Gói frontend và tài nguyên tĩnh

Ứng dụng frontend thường tạo nhiều file đã được tối ưu, nén và gắn hash vào tên. Artifact có thể là archive hoặc tập file được tải lên web server, object storage hay CDN.

Tên file có hash nội dung giúp cache hiệu quả và giảm khả năng trình duyệt sử dụng nhầm tài nguyên cũ. Tuy nhiên, nhóm vẫn cần quản lý manifest hoặc metadata để biết tập file thuộc về bản build nào.

### 4.4. Gói serverless và function

Một function có thể được đóng gói thành ZIP, image hoặc định dạng triển khai do nền tảng quy định. Artifact cần bao gồm runtime dependencies và entry point phù hợp. Các biến môi trường, quyền thực thi và secret thường được cấu hình ở nền tảng đích.

### 4.5. Artifact mô tả triển khai

Một số file không chứa mã ứng dụng nhưng vẫn là đầu vào quan trọng cho triển khai, ví dụ Helm chart, manifest Kubernetes, package cấu hình hoặc template hạ tầng. Chúng mô tả cách artifact ứng dụng được chạy, số replica, tài nguyên, cổng, probe và cấu hình tham chiếu.

Cần phân biệt artifact ứng dụng với artifact mô tả triển khai. Một container image chứa phần mềm; một chart hoặc manifest mô tả cách nền tảng triển khai phần mềm đó. Một lần phát hành có thể cần cả hai và cần truy vết phiên bản của từng loại.

## 5. Phiên bản, tag, digest và tính bất biến

Artifact cần có định danh ổn định để nhóm có thể biết chính xác nội dung nào đang được kiểm thử hoặc chạy trong một môi trường.

### Phiên bản

Phiên bản thường được đặt theo quy ước như Semantic Versioning, mã build hoặc số phát hành. Ví dụ:

~~~text
payments-api 2.8.1
~~~

Với Semantic Versioning, phiên bản dạng MAJOR.MINOR.PATCH thường diễn đạt mức độ thay đổi tương thích theo quy ước của dự án. Tuy nhiên, số phiên bản là nhãn do quy trình quản lý đặt ra; bản thân nó không chứng minh nội dung artifact giống nhau giữa các lần build.

### Build number và commit identifier

Build number giúp phân biệt các lần chạy pipeline. Commit SHA xác định revision trong hệ thống quản lý mã nguồn. Có thể kết hợp chúng trong metadata hoặc tag:

~~~text
payments-api:2.8.1-build.142
payments-api:git-a1b2c3d
~~~

Tag dạng này dễ truy tìm, nhưng nếu registry cho phép ghi đè thì tag vẫn chưa đảm bảo nội dung bất biến.

### Digest và checksum

Digest là kết quả của hàm băm áp dụng lên nội dung hoặc đối tượng được định danh. Với container image, digest được registry sử dụng để tham chiếu chính xác manifest và nội dung image. Với file archive, checksum có thể được dùng để kiểm tra file tải về có giống file đã phát hành hay không.

Cần phân biệt mục đích:

- **Version/tag:** giúp con người nhận diện phiên bản theo quy ước.
- **Commit identifier:** liên kết với revision mã nguồn.
- **Build identifier:** phân biệt lần chạy quy trình build.
- **Digest/checksum:** xác định hoặc kiểm tra tính toàn vẹn nội dung.

Không có một trường nào thay thế hoàn toàn các trường còn lại.

### Tính bất biến

Sau khi artifact được công bố, nội dung của nó nên được giữ nguyên. Nếu cần thay đổi mã hoặc phụ thuộc, pipeline tạo artifact mới với định danh mới. Việc ghi đè một tag đã được sử dụng có thể khiến staging và production kéo về hai nội dung khác nhau dù cấu hình ghi cùng một tag.

Quy tắc bất biến giúp:

- Tái hiện kết quả kiểm thử.
- So sánh đúng phiên bản giữa các môi trường.
- Điều tra sự cố theo nội dung đã triển khai.
- Khôi phục artifact trước đó mà không phải build lại.
- Đáp ứng yêu cầu kiểm toán và truy xuất nguồn gốc.

Registry có thể hỗ trợ chính sách immutable tag, quyền ghi hạn chế, retention và kiểm soát xóa. Nhóm cần thiết lập chính sách phù hợp với vòng đời phát hành và yêu cầu lưu trữ.

## 6. Build có khả năng tái lập và kiểm soát đầu vào

Một build có khả năng tái lập (reproducible build) là quy trình mà cùng các đầu vào được kiểm soát có thể tạo ra kết quả giống nhau theo tiêu chí đã định. Với build hoàn toàn xác định, cùng mã nguồn, phụ thuộc, toolchain và tham số sẽ tạo ra cùng nội dung artifact.

Trong thực tế, build có thể khác nhau do:

- Phụ thuộc dùng phiên bản động hoặc không được khóa.
- Base image thay đổi nhưng Dockerfile không cố định digest.
- Compiler, plugin hoặc package manager tự cập nhật.
- Timestamp, thứ tự file hoặc metadata môi trường được nhúng vào gói.
- Script build tải dữ liệu mới nhất từ một nguồn bên ngoài.
- Biến môi trường hoặc tham số không được ghi nhận.

Để tăng khả năng tái lập:

1. Khóa phiên bản thư viện và công cụ.
2. Quản lý lockfile và manifest phụ thuộc trong hệ thống quản lý mã nguồn.
3. Dùng base image và toolchain có định danh rõ ràng.
4. Hạn chế tải tài nguyên không kiểm soát trong lúc build.
5. Ghi nhận tham số và biến môi trường có ảnh hưởng tới nội dung artifact.
6. Chuẩn hóa môi trường build và loại bỏ nguồn thay đổi không cần thiết.
7. Lưu metadata để có thể truy lại đầu vào của từng artifact.

Khả năng tái lập không đồng nghĩa với việc phải build lại mỗi lần triển khai. Trong một pipeline đáng tin cậy, build tạo artifact một lần; các môi trường tiếp theo promotion chính artifact đó. Reproducibility giúp kiểm chứng hoặc tái tạo khi cần, còn promotion bảo đảm các môi trường dùng cùng nội dung đã kiểm thử.

## 7. Metadata và nguồn gốc artifact

Artifact cần mang theo hoặc liên kết tới thông tin giải thích nó được tạo ra như thế nào. Metadata có thể được lưu trong registry, manifest, file đính kèm hoặc hệ thống quản lý build.

Một bộ metadata thường hữu ích gồm:

| Trường | Ý nghĩa |
|---|---|
| Artifact name | Tên sản phẩm hoặc thành phần |
| Version | Phiên bản do dự án quản lý |
| Digest | Định danh nội dung hoặc checksum |
| Source repository | Repository chứa mã nguồn |
| Source revision | Commit hoặc revision tạo artifact |
| Build run | Mã lần chạy pipeline |
| Build time | Thời điểm tạo |
| Builder/toolchain | Công cụ và môi trường build |
| Dependencies | Các thư viện hoặc thành phần phụ thuộc |
| Test results | Kết quả kiểm tra gắn với artifact |
| Signature/provenance | Thông tin xác minh nguồn gốc và tính toàn vẹn |

Ví dụ metadata rút gọn:

~~~yaml
artifact:
  name: payments-api
  version: 2.8.1
  digest: sha256:abcdef123456...
source:
  repository: https://git.example.com/commerce/payments-api
  revision: a1b2c3d4
build:
  run_id: pipeline-142
  toolchain: jdk-21
  result: passed
~~~

Đây là cấu trúc minh họa. Mỗi tổ chức có thể dùng schema metadata hoặc định dạng provenance khác nhau. Điều quan trọng là thông tin phải được tạo tự động từ pipeline và liên kết đúng với artifact tương ứng.

### Provenance

Provenance mô tả nguồn gốc và quá trình tạo artifact: mã nguồn nào, builder nào, quy trình nào và đầu vào nào đã được sử dụng. Nó giúp nhóm xác minh một artifact có được tạo từ pipeline được tin cậy hay không.

Nếu artifact được tải lên registry mà không có thông tin nguồn gốc, nhóm có thể biết tên và tag nhưng khó chứng minh nó đến từ commit hoặc build nào. Metadata provenance làm cho mối quan hệ giữa mã nguồn và artifact có thể kiểm tra được.

### Software Bill of Materials (SBOM)

SBOM là danh mục các thành phần phần mềm được đưa vào một sản phẩm, thường gồm thư viện, package và phiên bản. SBOM giúp nhận diện phụ thuộc, đánh giá ảnh hưởng khi có lỗ hổng bảo mật và đáp ứng yêu cầu quản trị chuỗi cung ứng phần mềm.

SBOM không thay thế metadata về commit hoặc build. Nó trả lời câu hỏi “artifact chứa những thành phần nào?”, trong khi provenance trả lời “artifact được tạo ra từ đâu và bằng quy trình nào?”. Hai loại thông tin bổ trợ cho nhau.

## 8. Kiểm tra artifact trước khi chuyển giao

Artifact nên được kiểm tra trước khi được đưa vào kho dùng chung hoặc cho phép triển khai. Các kiểm tra tùy thuộc loại sản phẩm và mức độ rủi ro.

Một pipeline có thể thực hiện:

- Kiểm tra build và unit test.
- Kiểm tra cấu trúc gói, entry point và file bắt buộc.
- Kiểm tra tương thích runtime hoặc kiến trúc CPU.
- Quét lỗ hổng trong thư viện và base image.
- Kiểm tra license của dependency theo chính sách.
- Kiểm tra secret bị đóng gói nhầm trong file hoặc image.
- Sinh checksum, SBOM và metadata provenance.
- Ký artifact hoặc xác minh chữ ký theo quy trình bảo mật.

Kết quả kiểm tra cần gắn với đúng digest hoặc định danh artifact. Nếu nhóm build lại sau khi kiểm thử, kết quả cũ không tự động áp dụng cho artifact mới vì nội dung có thể đã thay đổi.

### Ký và xác minh artifact

Chữ ký số giúp xác nhận artifact được ký bởi danh tính hoặc hệ thống được tin cậy và nội dung không bị thay đổi sau khi ký. Hệ thống triển khai có thể xác minh chữ ký trước khi chấp nhận artifact.

Chữ ký không tự chứng minh phần mềm không có lỗi hoặc an toàn tuyệt đối. Nó cung cấp bằng chứng về nguồn ký và tính toàn vẹn. Nhóm vẫn cần kiểm thử, quét bảo mật và kiểm tra chính sách nguồn gốc.

## 9. Artifact và cấu hình môi trường

Một artifact thường nên chứa phần mềm và những tài nguyên cần thiết để chạy, trong khi cấu hình phụ thuộc vào môi trường được cung cấp tại thời điểm triển khai.

Ví dụ, cùng image payments-api có thể được dùng ở staging và production, nhưng:

- Database endpoint khác nhau.
- API URL của nhà cung cấp có thể trỏ tới sandbox hoặc production.
- Secret và certificate khác nhau.
- Số replica, giới hạn CPU/bộ nhớ và mức log có thể khác nhau.
- Chính sách mạng và quyền truy cập khác nhau.

Không nên nhúng password, API key hoặc dữ liệu bí mật vào image. Nếu secret nằm trong layer image, việc xóa file ở layer sau không bảo đảm secret biến mất khỏi các layer trước. Cấu hình và secret cần được quản lý qua cơ chế phù hợp của môi trường đích hoặc secret manager.

Một artifact có thể chứa default config không nhạy cảm, nhưng giá trị thực tế của môi trường nên được truyền qua biến môi trường, file cấu hình được mount hoặc hệ thống cấu hình chuyên dụng. Khi triển khai, cần ghi nhận cấu hình phiên bản nào được áp dụng mà không làm lộ giá trị secret.

## 10. Lưu trữ và chuyển giao artifact

Sau khi kiểm tra, artifact được lưu trong nơi phân phối phù hợp:

- Artifact repository cho file JAR, ZIP, package hoặc thư viện.
- Container registry cho container image.
- Package registry cho package ngôn ngữ hoặc thư viện.
- Object storage hoặc CDN cho tài nguyên frontend.
- Kho lưu trữ nội bộ cho gói triển khai hoặc manifest.

Kho lưu trữ cần hỗ trợ quyền truy cập, kiểm soát phiên bản, tính toàn vẹn, retention và khả năng truy xuất ổn định. Pipeline triển khai chỉ nên lấy artifact từ nguồn đã được phê duyệt.

Một quy trình promotion điển hình:

1. Build artifact từ commit đã xác định.
2. Kiểm tra và tạo metadata cho artifact.
3. Đẩy artifact lên repository/registry.
4. Triển khai artifact đó vào môi trường kiểm thử.
5. Xác minh kết quả kiểm thử và điều kiện phát hành.
6. Promotion cùng artifact sang production.
7. Ghi lại digest và môi trường đang sử dụng.

Không cần build lại khi chuyển từ staging sang production nếu không có yêu cầu kỹ thuật đặc biệt. Nếu build lại, nhóm phải xem đó là artifact mới và chạy lại các bước xác minh phù hợp.

~~~mermaid
flowchart TD
    A["Commit được chọn"] --> B["Build với đầu vào đã khóa"]
    B --> C["Artifact"]
    C --> D["Kiểm tra, quét và ký"]
    D --> E{"Đạt chính sách?"}
    E -->|Không| X["Từ chối và điều tra"]
    E -->|Đạt| F["Lưu vào repository"]
    F --> G["Deploy staging"]
    G --> H{"Kiểm thử đạt?"}
    H -->|Không| Y["Sửa nguồn và tạo artifact mới"]
    H -->|Đạt| I["Promotion cùng digest"]
    I --> J["Deploy production"]
    J --> K["Ghi nhận phiên bản đang chạy"]
~~~

## 11. Truy vết từ môi trường đang chạy về mã nguồn

Khi một sự cố xuất hiện trong production, nhóm cần đi ngược từ hệ thống đang chạy về artifact, build và mã nguồn.

Một chuỗi truy vết có thể là:

1. Xác định service, phiên bản và digest đang chạy.
2. Tra digest trong registry để lấy artifact tương ứng.
3. Tra metadata hoặc provenance để xác định build run và source revision.
4. Mở kết quả pipeline để xem đầu vào, toolchain và kết quả kiểm thử.
5. Tra commit trong hệ thống quản lý mã nguồn.
6. So sánh với phiên bản trước để xác định thay đổi có liên quan.

Chiều ngược lại cũng quan trọng: từ commit có thể tìm ra artifact nào được tạo, artifact được promotion tới môi trường nào và hiện còn được triển khai ở đâu.

Bảng sau minh họa một bản ghi triển khai:

| Môi trường | Artifact | Digest | Source revision | Build |
|---|---|---|---|---|
| Development | payments-api:2.8.1 | sha256:abc... | a1b2c3d4 | 142 |
| Staging | payments-api:2.8.1 | sha256:abc... | a1b2c3d4 | 142 |
| Production | payments-api:2.8.1 | sha256:abc... | a1b2c3d4 | 142 |

Các digest trong bảng chỉ mang tính minh họa. Việc cùng digest ở cả ba môi trường cho thấy các môi trường sử dụng cùng nội dung artifact. Nếu tag giống nhau nhưng digest khác, nhóm cần điều tra vì nội dung thực tế đã khác nhau.

## 12. Xử lý artifact lỗi và khôi phục

Artifact có thể gặp vấn đề sau khi được tạo hoặc khi đưa vào môi trường đích:

- Build thiếu file hoặc đóng gói sai entry point.
- Artifact được tạo với dependency hoặc base image không mong muốn.
- Digest hoặc checksum không khớp sau khi tải.
- Chữ ký không hợp lệ hoặc provenance không đáp ứng chính sách.
- Artifact tương thích ở staging nhưng lỗi ở production do runtime hoặc kiến trúc khác.
- Tag bị ghi đè khiến môi trường lấy nhầm nội dung.

Cách xử lý phụ thuộc nguyên nhân:

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Ứng dụng không khởi động do thiếu file | Đóng gói sai hoặc thiếu tài nguyên | Sửa quy trình package, build artifact mới và kiểm tra lại |
| Không thể tải artifact | Sai quyền, repository hoặc định danh | Kiểm tra quyền truy cập, đường dẫn và metadata |
| Checksum/digest không khớp | File bị hỏng hoặc nội dung không đúng | Từ chối artifact, truy xuất lại từ nguồn tin cậy và điều tra |
| Chữ ký không hợp lệ | Sai danh tính ký hoặc artifact đã thay đổi | Không triển khai; xác minh chữ ký và nguồn gốc |
| Chỉ lỗi trên một môi trường | Khác biệt runtime, cấu hình hoặc kiến trúc | So sánh điều kiện môi trường và kiểm thử lại |
| Phiên bản mới gây lỗi sau rollout | Artifact hoặc thay đổi đi kèm không tương thích | Dừng mở rộng, chuyển về artifact đã xác minh trước đó và xử lý dữ liệu liên quan |

Khôi phục ứng dụng thường cần artifact trước đó đã được lưu giữ và xác minh. Không nên phụ thuộc vào việc build lại mã nguồn cũ trong lúc sự cố đang diễn ra vì toolchain hoặc dependency có thể đã thay đổi. Tuy nhiên, quay về artifact cũ không tự động hoàn tác migration hoặc dữ liệu đã ghi bởi phiên bản mới; kế hoạch dữ liệu phải được đánh giá riêng.

## 13. Những nhầm lẫn thường gặp

**“Artifact chính là mã nguồn.”** Mã nguồn mô tả phần mềm; artifact là sản phẩm được tạo từ mã nguồn cùng các đầu vào build và được chuẩn bị để tiêu thụ.

**“Cùng commit thì chắc chắn tạo ra cùng artifact.”** Kết quả còn phụ thuộc dependency, toolchain, cấu hình, tham số và môi trường build. Muốn kiểm chứng cần kiểm soát các đầu vào đó.

**“Cùng tag có nghĩa cùng nội dung.”** Tag có thể bị ghi đè. Digest hoặc checksum mới giúp xác định nội dung cụ thể.

**“Build thành công nghĩa là có thể triển khai production.”** Build chỉ xác nhận các bước đã cấu hình trong pipeline build. Artifact vẫn cần kiểm tra bảo mật, tính toàn vẹn, tương thích và điều kiện của môi trường đích.

**“Staging và production có thể build riêng miễn là cùng version.”** Hai lần build có thể tạo nội dung khác nhau. Promotion cùng artifact đã kiểm thử giúp duy trì tính nhất quán.

**“Chỉ cần lưu file JAR hoặc image là đủ.”** Nếu không lưu commit, build run, dependency và metadata, nhóm khó truy vết nguồn gốc hoặc giải thích artifact được tạo như thế nào.

## 14. Câu hỏi cần trả lời khi quản lý artifact

Trước khi cho phép một artifact đi vào môi trường đích, nhóm nên trả lời được:

- Artifact này đại diện cho thành phần và phiên bản nào?
- Nó được tạo từ repository và commit nào?
- Những dependency, toolchain và tham số build nào đã được sử dụng?
- Artifact có digest hoặc checksum nào?
- Kết quả kiểm thử, quét bảo mật và xác minh chữ ký gắn với đúng artifact này không?
- Artifact được lưu ở repository/registry nào và ai có quyền ghi hoặc đọc?
- Staging và production có đang sử dụng cùng digest không?
- Cấu hình và secret được cung cấp từ đâu khi triển khai?
- Nếu cần khôi phục, artifact trước đó còn được lưu và có thể truy xuất không?
- Có thể truy từ artifact đang chạy về build run và commit nguồn không?

Khi những thông tin này được ghi nhận tự động, artifact trở thành một đơn vị triển khai có thể kiểm chứng. Nhóm có thể biết chính xác nội dung nào được đưa vào môi trường đích, tái hiện kết quả kiểm thử, điều tra lỗi theo nguồn tạo ra và promotion cùng một phiên bản qua các môi trường. Đây là nền tảng để vận hành CI/CD có kiểm soát và khôi phục an toàn khi một lần triển khai gặp vấn đề.

