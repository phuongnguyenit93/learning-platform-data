# Development boundary: xác định ranh giới của môi trường phát triển

**Development boundary** là ranh giới xác định những con người, thiết bị, hệ thống, dữ liệu và quy trình được phép tham gia vào việc tạo, kiểm thử, đóng gói và chuyển giao phần mềm. Ranh giới này cho biết thành phần nào thuộc phạm vi phát triển, thành phần nào nằm ngoài phạm vi, và những điểm nào cho phép mã nguồn, dữ liệu, danh tính hoặc quyền đi từ miền này sang miền khác.

Trong quản lý bề mặt tấn công, môi trường phát triển cần được xem là một phần của hệ thống cần bảo vệ. Một thay đổi ở kho mã nguồn hoặc pipeline có thể trở thành mã chạy trong production. Một máy trạm lập trình bị chiếm quyền có thể làm lộ thông tin xác thực. Một dependency bên ngoài có thể được đưa vào bản build. Vì vậy, ranh giới phát triển không chỉ bao quanh IDE hay mạng của đội kỹ thuật; nó trải dọc theo chuỗi cung ứng phần mềm từ máy trạm đến môi trường chạy.

Mục tiêu của việc xác định ranh giới là làm rõ:

- Những tài sản và hoạt động nào thuộc phạm vi phát triển.
- Ai hoặc thành phần nào được phép truy cập từng phần của phạm vi.
- Dữ liệu, mã nguồn và artifact đi qua những điểm bàn giao nào.
- Những kiểm soát nào phải được áp dụng tại mỗi ranh giới tin cậy.
- Sự cố ở một miền có thể lan sang miền khác bằng đường nào.

## Development boundary gồm những gì?

Một ranh giới phát triển thường bao gồm nhiều miền có mức độ tin cậy và quyền hạn khác nhau. Phạm vi thực tế phụ thuộc kiến trúc, cách tổ chức đội ngũ và mô hình triển khai, nhưng thường có các thành phần sau:

| Miền | Tài sản và hoạt động điển hình | Điểm cần kiểm soát |
|---|---|---|
| Thiết bị phát triển | Laptop, máy trạm, môi trường lập trình, công cụ debug, container phát triển | Đăng nhập thiết bị, cập nhật, mã hóa ổ đĩa, quyền cục bộ, secret lưu trên máy và kết nối từ xa |
| Danh tính của đội phát triển | Tài khoản nhân viên, nhà thầu, tài khoản đặc quyền, khóa SSH, token truy cập | MFA, SSO, quyền theo vai trò, vòng đời tài khoản, thu hồi quyền và quản lý thông tin xác thực |
| Kho mã nguồn | Repository, nhánh, pull request, issue, cấu hình repository và lịch sử thay đổi | Quyền đọc/ghi, bảo vệ nhánh, phê duyệt, xác minh người đóng góp và bảo vệ secret |
| Hệ thống build và kiểm thử | CI runner, build agent, test runner, công cụ phân tích mã và môi trường kiểm thử | Mức cô lập, nguồn đầu vào, quyền của job, secret được cấp, quyền truy cập mạng và khả năng tái lập build |
| Dependency và công cụ bên ngoài | Package registry, thư viện, image nền, plugin, SaaS và dịch vụ của nhà cung cấp | Nguồn gốc, phiên bản, tính toàn vẹn, giấy phép, quyền tích hợp và quy trình cập nhật |
| Artifact và registry | Gói phần mềm, container image, file cài đặt, SBOM và metadata build | Quyền xuất bản, tính bất biến, chữ ký, nguồn gốc build, lưu giữ và kiểm tra trước khi sử dụng |
| Triển khai và môi trường đích | Hệ thống release, tài khoản triển khai, staging, pre-production và production | Phân tách môi trường, quyền triển khai, phê duyệt, secret theo môi trường và khả năng rollback |

Phạm vi có thể kéo dài ra ngoài tổ chức. Ví dụ, nhà thầu có quyền ghi mã nguồn, nhà cung cấp quản lý runner, dịch vụ SaaS lưu repository hoặc package registry công cộng đều có thể nằm trên đường đi của mã và dữ liệu. Cần ghi nhận các phụ thuộc đó như một phần của bản đồ, kể cả khi tổ chức không trực tiếp quản trị hạ tầng của chúng.

## Ranh giới phát triển không chỉ là ranh giới mạng

Một mạng nội bộ có thể chứa cả máy trạm, runner và hệ thống triển khai với quyền rất khác nhau. Ngược lại, các thành phần nằm ở nhiều mạng hoặc nhiều nhà cung cấp vẫn có thể thuộc cùng một chuỗi phát triển. Vì vậy, không thể chỉ dùng subnet, VPN hoặc firewall để xác định development boundary.

Hãy xem xét đồng thời bốn loại ranh giới:

1. **Ranh giới tổ chức:** ai là nhân viên, nhà thầu, nhà cung cấp hoặc cộng tác viên; ai chịu trách nhiệm phê duyệt và vận hành từng thành phần.
2. **Ranh giới danh tính và quyền:** danh tính nào có thể đọc mã, ghi nhánh, chạy workflow, xuất bản artifact hoặc triển khai vào môi trường đích.
3. **Ranh giới kỹ thuật:** thiết bị, repository, runner, registry, tài khoản cloud và môi trường được kết nối với nhau qua giao thức hoặc cơ chế nào.
4. **Ranh giới dữ liệu:** mã nguồn, secret, dữ liệu kiểm thử, dữ liệu khách hàng và artifact được tạo, lưu, truyền hoặc truy cập ở đâu.

Một thành phần có thể nằm trong phạm vi phát triển về mặt kỹ thuật nhưng do nhà cung cấp quản lý về mặt vận hành. Khi đó, bản đồ cần thể hiện cả thành phần, quyền tích hợp của tổ chức và trách nhiệm kiểm soát của nhà cung cấp. Không nên coi một dịch vụ là đáng tin chỉ vì nó được sử dụng thường xuyên hoặc được kết nối qua tài khoản công ty.

## Luồng tin cậy trong chuỗi phát triển

Sơ đồ sau mô tả một luồng phổ biến. Mỗi mũi tên là một điểm bàn giao cần được hiểu rõ về nguồn gửi, danh tính, dữ liệu và quyền thực thi.

```mermaid
flowchart LR
    DEV[Máy trạm lập trình] -->|Commit / push| SCM[Kho mã nguồn]
    SCM -->|Pull request / merge| CI[CI runner]
    DEP[Package registry / dependency] -->|Gói phụ thuộc| CI
    CI -->|Build và test| ART[Artifact registry]
    ART -->|Artifact đã xác minh| REL[Hệ thống release]
    REL -->|Phê duyệt và triển khai| STG[Staging]
    REL -->|Phê duyệt riêng| PROD[Production]
    ID[Nhà cung cấp danh tính] -.-> DEV
    ID -.-> SCM
    ID -.-> CI
    SEC[Secret manager] -.-> CI
    SEC -.-> REL
```

Sơ đồ không có nghĩa mọi hệ thống phải dùng cùng một công cụ. Điều quan trọng là nhận diện các điểm chuyển đổi tin cậy:

- Từ thiết bị sang repository: người dùng và thiết bị nào được phép gửi mã? Khóa hoặc token được bảo vệ ra sao?
- Từ repository sang CI: thay đổi nào có thể kích hoạt workflow? Mã từ pull request bên ngoài có được chạy trong runner có secret hay quyền nhạy cảm không?
- Từ dependency sang build: gói được lấy từ nguồn nào, có bị thay thế hoặc giả mạo không, và phiên bản có được khóa rõ ràng không?
- Từ CI sang artifact registry: ai hoặc job nào có quyền xuất bản? Artifact có gắn với commit, quy trình build và kết quả kiểm tra cụ thể không?
- Từ registry sang môi trường đích: hệ thống có triển khai đúng artifact đã được kiểm tra không? Quyền triển khai có tách khỏi quyền sửa mã không?

Mỗi điểm bàn giao cần có cơ chế xác minh tương ứng. Ví dụ, xác thực tài khoản không thay thế cho việc kiểm tra quyền trên repository; chữ ký artifact không tự chứng minh mã nguồn an toàn; phê duyệt pull request không đảm bảo runner đã được cô lập. Các kiểm soát bổ sung cho nhau để giảm khả năng một điểm bị chiếm quyền có thể tác động toàn bộ chuỗi.

## Cách xác định phạm vi development boundary

### 1. Xác định mục tiêu và tài sản cần bảo vệ

Ghi rõ sản phẩm, repository, pipeline và môi trường triển khai thuộc phạm vi. Xác định tài sản quan trọng như mã nguồn, secret, khóa ký, artifact, dữ liệu kiểm thử, cấu hình cloud và quyền triển khai production.

Đối với từng tài sản, ghi nhận hậu quả nếu bị đọc, sửa, xóa hoặc làm gián đoạn. Ví dụ, lộ mã nguồn có thể làm lộ logic nghiệp vụ; lộ secret có thể cho phép truy cập tài nguyên; sửa pipeline có thể đưa mã không được phép vào bản phát hành.

### 2. Liệt kê các tác nhân và danh tính

Liệt kê lập trình viên, reviewer, maintainer, quản trị viên repository, người vận hành CI/CD, nhà thầu, tài khoản dịch vụ và danh tính của nhà cung cấp. Với mỗi danh tính, xác định chủ sở hữu, mục đích, quyền, cách xác thực và quy trình thu hồi.

Đừng chỉ kiểm kê tài khoản con người. Runner, bot cập nhật dependency, ứng dụng OAuth, deploy key và service account đều có thể thực hiện hành động trong chuỗi phát triển. Một token của bot có quyền ghi vào repository hoặc phát hành package cũng là một điểm vào cần được quản lý.

### 3. Vẽ các thành phần và điểm kết nối

Liệt kê thiết bị, repository, hệ thống quản lý danh tính, CI runner, package registry, artifact registry, secret manager và môi trường đích. Ghi rõ kết nối, giao thức, nguồn kích hoạt và dữ liệu đi qua mỗi kết nối.

Đặc biệt chú ý các đường kết nối ít được nhìn thấy như webhook từ repository, plugin CI, runner tự lưu trữ, kết nối từ SaaS, cache dependency và tài khoản cloud được pipeline sử dụng.

### 4. Phân vùng theo mức độ tin cậy và quyền

Chia chuỗi phát triển thành các miền có kiểm soát phù hợp. Ví dụ, mã từ nhánh hoặc pull request chưa được tin cậy có thể chạy kiểm tra trong runner tạm thời với quyền hạn chế; workflow sau khi merge vào nhánh được bảo vệ có thể tạo artifact; triển khai production cần một bước phê duyệt và danh tính riêng.

Ranh giới nên được đặt tại nơi có sự thay đổi về người thực hiện, nguồn dữ liệu, mức tin cậy hoặc quyền. Nếu một workflow có thể vừa nhận mã không đáng tin cậy vừa đọc secret production, đó là dấu hiệu cần xem lại cách phân vùng.

### 5. Ghi lại dữ liệu và quyền đi qua ranh giới

Với mỗi điểm bàn giao, ghi rõ:

| Thuộc tính | Nội dung cần ghi |
|---|---|
| Nguồn và đích | Thành phần nào gửi và thành phần nào nhận? |
| Tác nhân | Người dùng, service account hay job nào khởi tạo? |
| Dữ liệu | Mã nguồn, dependency, secret, artifact hay dữ liệu kiểm thử? |
| Quyền | Đọc, ghi, chạy, ký, xuất bản hay triển khai? |
| Kiểm soát | MFA, review, policy, sandbox, chữ ký, phê duyệt hoặc giới hạn mạng nào được áp dụng? |
| Bằng chứng | Log, commit, build record, chữ ký hoặc ticket nào chứng minh hoạt động? |

### 6. Xác minh phạm vi với chủ sở hữu

Đối chiếu bản đồ với nhóm phát triển, vận hành, cloud, bảo mật và nhà cung cấp có liên quan. Xác nhận thành phần nào đang hoạt động, ai chịu trách nhiệm, kết nối nào còn cần thiết và giả định nào chưa được xác minh. Ghi rõ phần ngoài phạm vi cùng lý do và đầu mối chịu trách nhiệm.

## Ví dụ: ranh giới giữa pull request và production

Một nhóm phát triển ứng dụng web sử dụng repository Git, CI runner, registry container và tài khoản cloud để triển khai. Người đóng góp có thể tạo pull request; khi được review và merge, pipeline tạo image và phát hành lên staging. Một bước phê duyệt riêng cho phép triển khai lên production.

Ranh giới quan trọng nhất nằm giữa mã chưa được tin cậy và workflow có quyền truy cập secret hoặc tài nguyên nhạy cảm. Pull request từ fork có thể chứa thay đổi workflow hoặc mã kiểm thử do người gửi kiểm soát. Nếu job đó được cấp token có quyền ghi repository, secret triển khai hoặc quyền cloud rộng, mã trong pull request có thể sử dụng các quyền đó ngoài mục đích kiểm thử.

Một thiết kế có kiểm soát sẽ phân tách các bước:

1. Pull request chạy kiểm tra trong runner tạm thời, không có secret production và chỉ có quyền đọc cần thiết.
2. Việc merge vào nhánh được bảo vệ yêu cầu review và các kiểm tra bắt buộc.
3. Pipeline tin cậy tạo artifact, ghi nhận commit nguồn, dependency và kết quả build.
4. Artifact được lưu trong registry với quyền xuất bản hạn chế và không bị thay đổi âm thầm sau khi phát hành.
5. Staging và production sử dụng danh tính triển khai riêng; production yêu cầu phê duyệt theo chính sách.
6. Nhật ký lưu lại ai hoặc workflow nào tạo artifact, phê duyệt và triển khai phiên bản đó.

| Ranh giới | Rủi ro cần xem xét | Kiểm soát phù hợp |
|---|---|---|
| Người đóng góp → repository | Tài khoản bị chiếm quyền hoặc thay đổi không được xem xét | MFA, quyền tối thiểu, bảo vệ nhánh, review và log thay đổi |
| Pull request → CI runner | Mã chưa tin cậy chạy trong môi trường có secret | Runner tạm thời, cô lập job, giới hạn token, không cấp secret nhạy cảm cho job không tin cậy |
| Dependency → build | Gói bị thay thế, dependency không rõ nguồn | Khóa phiên bản, kiểm tra nguồn, rà soát lỗ hổng và chính sách dependency |
| Build → artifact registry | Artifact giả mạo hoặc không truy được nguồn gốc | Quyền xuất bản hạn chế, metadata build, chữ ký và lưu trữ có kiểm soát |
| Artifact → production | Triển khai sai phiên bản hoặc vượt quyền | Artifact bất biến, phê duyệt, danh tính triển khai riêng và audit log |

Ví dụ này cho thấy development boundary là tập hợp nhiều ranh giới nhỏ. Bảo vệ một repository là chưa đủ nếu runner, registry hoặc quyền triển khai vẫn có thể bị lạm dụng để tác động production.

## Kiểm soát cần gắn với từng miền

Các biện pháp sau giúp giới hạn khả năng một sự cố trong môi trường phát triển lan sang phần còn lại của hệ thống:

- **Thiết bị và tài khoản:** yêu cầu thiết bị được quản lý, mã hóa ổ đĩa, cập nhật bảo mật, MFA và quyền quản trị cục bộ có kiểm soát. Thu hồi phiên và thông tin xác thực khi thiết bị hoặc tài khoản bị mất kiểm soát.
- **Repository:** giới hạn quyền ghi, bảo vệ nhánh quan trọng, yêu cầu review độc lập cho thay đổi nhạy cảm, kiểm soát ứng dụng OAuth và quét secret trước khi mã được hợp nhất.
- **CI/CD:** phân tách workflow tin cậy và không tin cậy, dùng runner tạm thời hoặc cô lập, giới hạn quyền token theo job, kiểm soát plugin và hạn chế kết nối ra ngoài khi không cần thiết.
- **Secret:** lưu trong secret manager, cấp theo nhu cầu và theo môi trường, tránh ghi vào mã hoặc log, giới hạn thời hạn và luân chuyển khi có nghi ngờ lộ lọt.
- **Dependency:** khóa phiên bản, kiểm tra nguồn gói, rà soát thay đổi bất thường, theo dõi lỗ hổng và lưu thông tin thành phần phần mềm (SBOM) khi phù hợp.
- **Artifact:** gắn artifact với commit và build record, kiểm tra chữ ký hoặc attestation theo chính sách, giới hạn quyền ghi registry và thúc đẩy cùng một artifact đã xác minh qua các môi trường.
- **Triển khai:** tách quyền phát triển khỏi quyền production, yêu cầu phê duyệt cho thay đổi có tác động lớn, sử dụng danh tính riêng cho deploy và ghi log các lần phát hành.
- **Môi trường kiểm thử:** dùng dữ liệu tổng hợp hoặc đã được che giấu khi có thể; nếu cần dữ liệu thật, phải có mục đích, quyền truy cập, thời hạn lưu và biện pháp bảo vệ tương ứng.

Không phải mọi nhóm cần cùng một bộ công cụ. Điều cần bảo đảm là mỗi ranh giới có chủ sở hữu, quy tắc truy cập, cơ chế xác minh và bằng chứng đủ để điều tra khi xảy ra sự cố.

## Duy trì ranh giới khi hệ thống thay đổi

Development boundary thay đổi khi tổ chức thêm repository, chuyển CI sang nhà cung cấp mới, cấp quyền cho nhà thầu, thay runner, bổ sung package registry hoặc tạo đường triển khai mới. Vì vậy, bản đồ phải được cập nhật cùng các thay đổi kiến trúc và quy trình.

Nên đánh giá lại ranh giới khi có các sự kiện như:

- Thêm hoặc loại bỏ người dùng, nhóm, nhà thầu hay nhà cung cấp có quyền truy cập.
- Thay đổi quyền repository, ứng dụng OAuth, deploy key hoặc service account.
- Thêm workflow, runner, plugin CI, nguồn dependency hoặc registry.
- Thay đổi cách lưu secret, ký artifact hoặc phát hành phần mềm.
- Tạo môi trường mới, kết nối staging với production hoặc thay đổi quyền cloud.
- Phát hiện secret bị lộ, runner bị xâm nhập, dependency đáng ngờ hoặc thay đổi trái phép.

Một bản ghi thay đổi nên có người yêu cầu, người phê duyệt, tài sản bị ảnh hưởng, ranh giới thay đổi, quyền hoặc dữ liệu mới được mở, biện pháp kiểm soát và ngày xác minh. Khi một thành phần bị ngừng sử dụng, cần thu hồi token, khóa, webhook, quyền tích hợp và tài nguyên liên quan; xóa một repository hoặc job khỏi danh sách chưa chắc đã đóng hết các đường truy cập.

## Những nhầm lẫn thường gặp

- **Chỉ máy trạm lập trình mới thuộc môi trường phát triển.** Kho mã nguồn, runner, dependency, registry và quyền triển khai đều có thể tác động đến phần mềm được phát hành.
- **Runner nằm trong mạng nội bộ nên mặc nhiên đáng tin.** Mã từ pull request hoặc dependency có thể là đầu vào chưa tin cậy; runner cần được cô lập theo nguồn kích hoạt và quyền được cấp.
- **Mọi job CI đều cần cùng một secret.** Mỗi job chỉ nên nhận thông tin xác thực cần cho nhiệm vụ cụ thể; job kiểm tra mã không cần quyền triển khai production.
- **Staging có thể dùng dữ liệu production mà không cần đánh giá.** Dữ liệu sao chép vẫn mang rủi ro riêng tư và có thể bị truy cập qua tài khoản hoặc công cụ kiểm thử.
- **Artifact đã được ký thì chắc chắn an toàn.** Chữ ký giúp xác minh nguồn gốc và tính toàn vẹn theo một khóa tin cậy; nó không chứng minh mã không có lỗ hổng hoặc quy trình build không bị xâm phạm.
- **Ranh giới chỉ cần vẽ một lần.** Quyền, nhà cung cấp, công cụ và pipeline thay đổi liên tục; bản đồ cũ có thể bỏ sót đường vào mới.

## Tự kiểm tra

1. Vì sao development boundary cần bao gồm cả CI runner và artifact registry?
2. Những rủi ro nào xuất hiện khi pull request từ nguồn chưa tin cậy chạy trong job có quyền đọc secret?
3. Phân biệt quyền ghi repository, quyền xuất bản artifact và quyền triển khai production. Vì sao nên tách chúng?
4. Khi sử dụng nhà cung cấp CI/CD bên ngoài, cần ghi nhận những thành phần và trách nhiệm nào trong bản đồ ranh giới?
5. Những thay đổi nào cần kích hoạt việc đánh giá lại development boundary?

## Kết luận

Development boundary xác định phạm vi và các điểm chuyển giao tin cậy trong toàn bộ quá trình tạo và phát hành phần mềm. Muốn quản lý bề mặt tấn công của miền này, cần kiểm kê con người, thiết bị, danh tính, repository, runner, dependency, artifact và môi trường đích; sau đó làm rõ dữ liệu và quyền đi qua từng ranh giới. Việc phân tách quyền, cô lập đầu vào chưa tin cậy, bảo vệ secret, xác minh artifact và theo dõi thay đổi giúp hạn chế khả năng một sự cố ở khâu phát triển lan đến production.
