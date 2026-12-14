# Xác định mục tiêu bảo vệ và giả định về bên có khả năng gây hại

Mô hình đe dọa là cách mô tả có hệ thống những gì cần bảo vệ, ai hoặc điều gì có thể gây hại, con đường gây hại có thể xảy ra và mức độ tổn thất nếu sự cố thành công. Với pipeline CI/CD, mô hình này phải xem xét toàn bộ chuỗi từ mã nguồn và định nghĩa workflow đến runner, dependency, secret, artifact và môi trường triển khai. Chỉ liệt kê công cụ quét hoặc lỗ hổng đã biết sẽ không cho biết một kẻ tấn công có thể dùng quyền của job build để lấy credential, thay artifact hay đưa mã không được phê duyệt vào production hay không.

Bài học này tập trung vào hai quyết định nền tảng: xác định mục tiêu bảo vệ và ghi rõ giả định về năng lực của bên có khả năng gây hại. Mục tiêu bảo vệ cho biết điều gì phải được duy trì an toàn. Giả định về đối thủ cho biết mô hình cần chống lại những năng lực nào, trong điều kiện nào và dựa trên ranh giới tin cậy nào. Hai quyết định này giúp nhóm chọn phạm vi, phân tích đường tấn công và đánh giá xem kiểm soát hiện tại có đủ hay không.

Trong phạm vi DEVSECOPS_PIPELINE_SECURITY, mô hình đe dọa phải bao quát ranh giới tin cậy, đặc quyền tối thiểu, nguồn gốc bản dựng, security gate và kiểm toán triển khai. Kết quả cần dùng được trong thiết kế, cấu hình, vận hành và rà soát pipeline, đồng thời chỉ rõ những điều chưa được xác minh.

## 1. Mô hình đe dọa trả lời những câu hỏi nào?

Một mô hình đe dọa có chất lượng cần trả lời được các câu hỏi sau:

- **Điều gì có giá trị cần bảo vệ?** Ví dụ: mã nguồn, workflow, secret, tính toàn vẹn của artifact, quyền triển khai production và bằng chứng kiểm toán.
- **Kết quả nào là không thể chấp nhận?** Ví dụ: mã chưa được review được phát hành, artifact bị thay thế mà không bị phát hiện, credential production bị lộ hoặc một lần triển khai không thể truy ngược.
- **Ai hoặc thành phần nào có thể gây ra kết quả đó?** Ví dụ: người đóng góp từ fork, tài khoản maintainer bị chiếm, dependency độc hại, action bên thứ ba bị xâm nhập, runner bị kiểm soát hoặc người nội bộ lạm dụng quyền.
- **Bên đó có khả năng và quyền gì?** Họ có thể sửa workflow, gửi pull request, chạy script trong job, đọc biến môi trường, truy cập mạng, ghi registry hay phê duyệt deploy?
- **Đường đi nào nối năng lực đó với tài sản?** Ví dụ: pull request chạy trên runner có token ghi repository, sau đó token được dùng để sửa workflow hoặc phát hành artifact.
- **Kiểm soát nào ngăn chặn, phát hiện hoặc giới hạn tác động?** Ví dụ: cô lập runner, token ngắn hạn, quyền theo job, xác minh provenance, phê duyệt độc lập và log chống sửa đổi.
- **Điều gì đang được giả định nhưng chưa được kiểm chứng?** Ví dụ: runner thực sự được hủy sau mỗi job, chỉ workflow được bảo vệ mới nhận credential production hoặc audit log được lưu ở miền quyền độc lập.

Mô hình đe dọa không phải danh sách mọi tình huống tưởng tượng. Nó là một mô tả có phạm vi, có bằng chứng và có thể cập nhật, tập trung vào các đường tấn công có thể ảnh hưởng đáng kể đến mục tiêu bảo vệ.

## 2. Xác định phạm vi và ranh giới hệ thống

Trước khi phân tích đối thủ, cần xác định pipeline nào và phần nào của chuỗi cung ứng nằm trong phạm vi. Nếu phạm vi quá mơ hồ, nhóm dễ bỏ sót thành phần trung gian hoặc nhầm một giả định thành sự thật.

Một phạm vi điển hình bao gồm:

| Thành phần | Nội dung cần xác định |
|---|---|
| Kho mã nguồn | Repository, nhánh, quy tắc review, quyền ghi và quyền quản trị |
| Định nghĩa pipeline | Workflow, template dùng chung, script build, cấu hình trigger và quyền job |
| Nền tảng CI/CD | Dịch vụ điều phối, danh tính workload, token do nền tảng cấp và cấu hình bảo vệ |
| Runner | Runner được quản lý hay tự quản lý, cách cô lập, vòng đời và quyền trên máy chủ |
| Dependency và công cụ | Package, container image, action, plugin, compiler và registry nguồn |
| Secret và danh tính | Secret manager, token, OIDC, role cloud, thời hạn và phạm vi quyền |
| Artifact | Gói phát hành, image, SBOM, provenance, chữ ký và registry |
| Triển khai | Môi trường đích, tài khoản deploy, approval, cấu hình rollout và rollback |
| Audit và giám sát | Nguồn log, quyền đọc/ghi, thời hạn lưu, cảnh báo và quy trình điều tra |

Cần vẽ luồng dữ liệu và quyền giữa các thành phần, đồng thời đánh dấu ranh giới tin cậy. Ví dụ, mã từ pull request là đầu vào có độ tin cậy thấp; runner là môi trường thực thi; secret manager là nguồn cấp credential; registry là nơi lưu artifact; production là môi trường có tác động cao.

Sơ đồ đơn giản sau minh họa một luồng thường gặp và các ranh giới cần đánh giá:

~~~mermaid
flowchart LR
    A["Người đóng góp và mã nguồn"] --> B["Repository và workflow"]
    B --> C["Nền tảng CI/CD"]
    C --> D["Runner cô lập"]
    D --> E["Dependency và công cụ"]
    D --> F["Secret hoặc danh tính workload"]
    D --> G["Artifact, SBOM và provenance"]
    G --> H["Registry phát hành"]
    H --> I["Job xác minh và phê duyệt"]
    I --> J["Môi trường triển khai"]
    J --> K["Audit và giám sát"]
    classDef untrusted fill:#fff1f0,stroke:#b42318,color:#7a271a
    classDef managed fill:#ecfdf3,stroke:#027a48,color:#05603a
    class A,E untrusted
    class H,I,J,K managed
~~~

Màu sắc trong sơ đồ chỉ minh họa cách phân loại. Trên thực tế, mức độ tin cậy phụ thuộc vào nguồn, danh tính, chính sách và bằng chứng xác minh. Một registry nội bộ vẫn có thể bị xâm nhập; một runner do nhà cung cấp quản lý vẫn cần được đánh giá theo cấu hình và mô hình trách nhiệm chia sẻ.

Khi một thành phần nằm ngoài quyền quản trị trực tiếp của nhóm, không có nghĩa là thành phần đó được bỏ qua. Hãy ghi rõ nhà cung cấp chịu trách nhiệm phần nào, tổ chức chịu trách nhiệm phần nào và bằng chứng nào được dùng để xác nhận các cam kết đó.

## 3. Xác định tài sản cần bảo vệ

Tài sản là dữ liệu, quyền, dịch vụ hoặc bằng chứng có giá trị đối với tổ chức. Với pipeline CI/CD, tài sản không chỉ là mã nguồn. Một số tài sản quan trọng nằm trong chính cơ chế biến mã thành bản phát hành.

| Nhóm tài sản | Ví dụ | Tác động nếu bị xâm phạm |
|---|---|---|
| Mã và cấu hình | Source, workflow, script build, template pipeline | Chèn thay đổi trái phép, bỏ qua kiểm tra hoặc điều khiển output |
| Danh tính và credential | Token repository, OIDC role, cloud key, signing identity | Truy cập tài nguyên vượt quyền, giả mạo job hoặc phát hành |
| Môi trường thực thi | Runner, workspace, cache, image build | Đánh cắp dữ liệu, sửa output, duy trì truy cập hoặc ảnh hưởng job khác |
| Đầu vào build | Dependency, base image, action, plugin, compiler | Thực thi mã độc hoặc tạo output bị cài cắm |
| Artifact phát hành | Package, container image, binary, manifest | Thay đổi phần mềm được phân phối hoặc triển khai |
| Bằng chứng nguồn gốc | SBOM, provenance, attestation, chữ ký | Làm mất khả năng xác minh nguồn và quy trình tạo artifact |
| Quyền triển khai | Production role, approval, deployment token | Đưa phiên bản hoặc cấu hình trái phép vào môi trường thật |
| Bằng chứng vận hành | Audit log, lịch sử phê duyệt, kết quả gate | Che giấu hành động, cản trở điều tra và trách nhiệm giải trình |
| Tính sẵn sàng | CI service, registry, runner pool, release process | Trì hoãn build, phát hành hoặc khôi phục dịch vụ |

Không phải tài sản nào cũng có cùng mức độ quan trọng. Hãy đánh giá giá trị theo tác động kinh doanh, độ nhạy cảm, khả năng phục hồi, phạm vi ảnh hưởng và yêu cầu pháp lý hoặc hợp đồng. Ví dụ, token chỉ đọc mã nguồn có thể có tác động thấp hơn credential có quyền deploy production; tuy nhiên, token đọc source vẫn có thể làm lộ mã độc quyền hoặc thông tin nhạy cảm.

Cũng cần nhận diện tài sản gián tiếp. Cache không nhất thiết là artifact phát hành, nhưng nếu cache có thể ghi được dùng lại trong job có quyền cao thì nó có thể trở thành đầu vào ảnh hưởng đến artifact. Log có thể không chứa mã ứng dụng, nhưng nếu log ghi lại token hoặc quyết định phê duyệt thì nó là tài sản cần bảo vệ.

## 4. Chuyển mục tiêu bảo vệ thành yêu cầu có thể kiểm chứng

Mục tiêu bảo vệ cần mô tả trạng thái mong muốn và cách xác minh. Những câu như "pipeline phải an toàn" quá chung để chọn kiểm soát. Hãy chuyển chúng thành yêu cầu có thể quan sát và kiểm thử.

### 4.1 Tính toàn vẹn của mã và workflow

Chỉ thay đổi được review và được phép mới có thể đi vào nhánh hoặc quy trình phát hành được bảo vệ. Định nghĩa workflow, script build và template dùng chung phải được kiểm soát quyền sửa. Thay đổi làm giảm security gate hoặc tăng quyền job cần được nhận diện và review tương xứng.

Bằng chứng có thể gồm lịch sử review, quy tắc bảo vệ nhánh, quyền CODEOWNERS hoặc cơ chế tương đương, audit thay đổi workflow và kết quả kiểm tra chính sách.

### 4.2 Tính toàn vẹn của quá trình build

Build phải sử dụng commit và đầu vào đã xác định. Runner, công cụ, dependency và cấu hình có ảnh hưởng đến output cần được quản lý. Một job không được phép sửa đầu vào hoặc kết quả của job khác ngoài phạm vi đã định.

Bằng chứng có thể gồm commit ID, lockfile, digest dependency, phiên bản image runner, cấu hình job, log build và thông tin về môi trường thực thi.

### 4.3 Tính toàn vẹn và nguồn gốc artifact

Artifact phát hành phải gắn với digest xác định và có bằng chứng cho biết nó được tạo từ nguồn, builder và workflow nào. Hệ thống tiêu thụ phải xác minh chữ ký hoặc attestation theo chính sách trước khi triển khai.

Bằng chứng có thể gồm digest, SBOM, provenance, danh tính signer, kết quả xác minh và liên kết giữa artifact với lần build.

### 4.4 Bảo mật secret và danh tính

Chỉ job có nhu cầu hợp lệ mới nhận credential, với phạm vi và thời hạn tối thiểu. Mã chưa tin cậy không được tiếp cận secret phát hành hoặc quyền triển khai. Credential không được ghi vào log, cache hoặc artifact.

Bằng chứng có thể gồm cấu hình quyền job, điều kiện OIDC, chính sách secret manager, lịch sử cấp credential và kết quả rà soát log.

### 4.5 Tách biệt quyền và kiểm soát triển khai

Quyền build, publish, approve và deploy phải được phân chia theo mức độ tin cậy. Artifact chỉ được triển khai vào môi trường đã định sau khi xác minh và đáp ứng các điều kiện phê duyệt.

Bằng chứng có thể gồm role riêng theo môi trường, policy approval, danh tính deploy, lịch sử phê duyệt, digest được triển khai và log triển khai.

### 4.6 Khả năng kiểm toán và điều tra

Một lần phát hành phải có thể truy ngược từ môi trường đang chạy về artifact, digest, commit, workflow run, builder, kết quả gate và người hoặc workload phê duyệt. Log phải có khả năng chống sửa đổi và quyền truy cập được kiểm soát.

Bằng chứng có thể gồm audit log tập trung, liên kết sự kiện, dấu thời gian, quyền truy cập log, thời hạn lưu và thử nghiệm truy vết một lần triển khai.

### 4.7 Tính sẵn sàng và khả năng khôi phục

Pipeline, registry và cơ chế phát hành phải có khả năng phục hồi trước lỗi, cạn tài nguyên hoặc hành vi phá hoại. Việc bảo vệ tính toàn vẹn không nên làm mất khả năng phát hành bản sửa lỗi khẩn cấp theo quy trình được kiểm soát.

Bằng chứng có thể gồm giới hạn tài nguyên, kế hoạch dự phòng, quy trình rollback, kiểm thử khôi phục và chỉ số thời gian phục hồi.

## 5. Xác định bên có khả năng gây hại theo năng lực

Trong mô hình đe dọa, đối thủ không nhất thiết là một cá nhân cụ thể. Đối thủ có thể là người, nhóm, tài khoản bị chiếm, mã độc, dependency, dịch vụ hoặc thành phần hạ tầng bị xâm nhập. Điều cần mô tả là năng lực và quyền mà bên đó có thể sử dụng.

Một danh sách đối thủ tham khảo cho pipeline CI/CD:

| Nhóm đối thủ | Năng lực có thể có | Tài sản hoặc mục tiêu thường bị nhắm đến |
|---|---|---|
| Người đóng góp không đáng tin cậy | Gửi pull request, thay đổi source hoặc kích hoạt job xử lý mã | Runner, token job, cache, workflow |
| Tài khoản maintainer bị chiếm | Review hoặc merge thay đổi, sửa cấu hình, truy cập secret tùy quyền | Mã nguồn, workflow, quyền phát hành |
| Người nội bộ lạm dụng quyền | Dùng quyền hợp lệ ngoài mục đích, thay đổi approval hoặc xóa dấu vết nếu được phép | Artifact, registry, production, audit |
| Dependency hoặc nhà cung cấp bị xâm nhập | Phân phối package, action, image hoặc công cụ bị thay đổi | Đầu vào build, runner, artifact |
| Tài khoản hoặc dịch vụ bên thứ ba bị chiếm | Truy cập integration, webhook, app token hoặc registry theo quyền được cấp | Repository, pipeline, artifact |
| Kẻ tấn công đã chiếm runner | Đọc workspace, tiến trình, biến môi trường, token và dữ liệu cache trong phạm vi truy cập | Secret, output build, job liên quan |
| Kẻ tấn công có credential cloud hoặc registry | Gọi API, đọc/ghi tài nguyên theo role hoặc token bị lộ | Artifact, môi trường triển khai, dữ liệu |
| Kẻ tấn công vào nền tảng CI/CD | Tác động control plane hoặc dịch vụ điều phối trong phạm vi xâm nhập | Workflow, runner, danh tính workload, log |
| Kẻ tấn công gây gián đoạn | Làm cạn runner, quota, registry hoặc dịch vụ phụ thuộc | Tính sẵn sàng của build và phát hành |

Không nên mặc định tất cả đối thủ có cùng năng lực. Một người gửi pull request từ fork thường không có quyền quản trị repository. Tuy nhiên, nếu pipeline cấp secret hoặc token quá rộng cho job chạy mã đó, người gửi có thể khai thác quyền mà job được cấp. Một dependency bị xâm nhập có thể không có quyền truy cập repository, nhưng script cài đặt của nó có thể chạy trong runner và sử dụng các quyền hiện diện tại thời điểm cài đặt.

Hãy phân biệt rõ:

- **Danh tính:** ai hoặc thành phần nào đang thực hiện hành động.
- **Năng lực:** hành động kỹ thuật nào có thể thực hiện.
- **Quyền:** hệ thống cho phép danh tính đó làm gì.
- **Cơ hội:** điều kiện nào khiến năng lực có thể được sử dụng.
- **Mục tiêu:** tài sản hoặc kết quả mà hành động có thể tác động.

Một mô hình tốt không gán động cơ chắc chắn cho một đối thủ khi chưa có bằng chứng. Có thể ghi nhận động cơ giả định như lợi ích tài chính, phá hoại hoặc đánh cắp sở hữu trí tuệ, nhưng việc ưu tiên kiểm soát nên dựa chủ yếu vào năng lực, đường tấn công và tác động.

## 6. Ghi rõ giả định về đối thủ

Giả định là điều được chấp nhận làm cơ sở phân tích nhưng chưa chắc đúng trong mọi tình huống. Nếu không ghi rõ, nhóm có thể vô tình dựa vào những điều kiện không tồn tại, chẳng hạn cho rằng runner luôn sạch, secret luôn được che trong log hoặc người phê duyệt không thể bị chiếm tài khoản.

Mỗi giả định nên nêu nội dung, lý do, bằng chứng hiện có, mức độ tin cậy, người chịu trách nhiệm xác minh và ảnh hưởng nếu giả định sai.

Ví dụ:

| Giả định | Bằng chứng cần tìm | Nếu giả định sai |
|---|---|---|
| Job xử lý pull request từ fork không nhận secret phát hành | Cấu hình workflow, quyền job và thử nghiệm truy cập secret | Mã không tin cậy có thể lấy credential và mở rộng quyền |
| Runner của job không tin cậy được cô lập và hủy sau khi chạy | Cấu hình runner, log vòng đời, thử nghiệm job liên tiếp | Mã hoặc dữ liệu độc hại có thể tồn tại và ảnh hưởng job sau |
| Token CI có thời hạn ngắn và phạm vi hẹp | Cấu hình token, role và log cấp credential | Token bị lộ có thể bị dùng để truy cập nhiều tài nguyên |
| Chỉ artifact đã xác minh mới được triển khai | Policy deploy và kết quả xác minh trong log | Artifact thay thế hoặc không rõ nguồn có thể vào production |
| Người sửa workflow không thể tự bỏ qua mọi gate | Quy tắc review, branch protection, approval độc lập | Một tài khoản bị chiếm có thể thay workflow và vô hiệu hóa kiểm soát |
| Audit log được bảo vệ độc lập với quyền deploy | Cấu hình lưu trữ, quyền xóa và thời hạn lưu | Người triển khai có thể che giấu hành động |
| Nhà cung cấp CI/CD bảo vệ control plane theo cam kết đã thỏa thuận | Tài liệu bảo mật, chứng nhận, SLA và thông tin sự cố | Phân tích có thể bỏ sót rủi ro từ nền tảng hoặc trách nhiệm của tổ chức |

Không được xem một cam kết chung của nhà cung cấp là bằng chứng rằng mọi cấu hình cụ thể đều an toàn. Ví dụ, nền tảng có thể hỗ trợ runner tạm thời nhưng tổ chức vẫn cấu hình runner lâu dài; nền tảng có thể hỗ trợ OIDC nhưng role trust policy vẫn quá rộng.

Nên phân loại giả định theo mức độ tin cậy:

- **Đã xác minh:** có cấu hình, log hoặc thử nghiệm hỗ trợ.
- **Có cơ sở nhưng chưa xác minh đầy đủ:** có tài liệu hoặc cam kết, nhưng chưa kiểm tra trong môi trường thực tế.
- **Chưa biết:** thiếu thông tin hoặc không thể xác nhận.
- **Không áp dụng:** đã chứng minh thành phần hoặc đường đi không tồn tại trong phạm vi.

Giả định có tác động cao nhưng chưa xác minh cần trở thành công việc cụ thể. Có thể gán người phụ trách, hạn xác minh và biện pháp tạm thời để giảm rủi ro.

## 7. Xác định mức năng lực và quyền của đối thủ

Để tránh phân tích chung chung, hãy mô tả các mức năng lực mà đối thủ có thể đạt được. Một mô hình tham khảo:

| Mức | Năng lực giả định | Ví dụ trong pipeline |
|---|---|---|
| A. Đầu vào chưa tin cậy | Kiểm soát nội dung gửi vào nhưng chưa có quyền repository | Gửi pull request, package hoặc dữ liệu build độc hại |
| B. Thực thi trong job hạn chế | Có thể chạy mã trong job nhưng chỉ có quyền thấp | Thực thi script test hoặc hook dependency trên runner |
| C. Truy cập runner hoặc token job | Đọc dữ liệu trong phạm vi runner và sử dụng credential hiện diện | Đọc workspace, biến môi trường hoặc token của job |
| D. Quyền ghi repository hoặc registry | Sửa workflow, mã nguồn hoặc artifact theo quyền được cấp | Thay đổi pipeline hoặc ghi đè package |
| E. Quyền publish hoặc deploy | Đưa artifact vào kho phát hành hoặc môi trường đích | Phát hành phiên bản trái phép hoặc thay đổi production |
| F. Kiểm soát thành phần nền tảng | Tác động nền tảng điều phối, danh tính hoặc runner ở mức hạ tầng | Giả mạo kết quả job hoặc ảnh hưởng nhiều repository |

Các mức trên là cách tổ chức tư duy, không phải thang đo chuẩn và không khẳng định mọi đối thủ có thể leo thang tuần tự. Một tài khoản có quyền deploy có thể gây tác động trực tiếp mà không cần chiếm runner; một dependency độc hại có thể chạy mã trong build mà không cần có tài khoản repository.

Đối với mỗi mức, cần trả lời: quyền nào thực sự được cấp, quyền nào có thể bị kế thừa, dữ liệu nào có thể đọc, API nào có thể gọi, mạng nào có thể truy cập và phạm vi ảnh hưởng tối đa là gì. Điều này giúp chuyển mô tả đối thủ thành các kịch bản có thể kiểm chứng.

## 8. Dùng mục tiêu và giả định để xây dựng kịch bản đe dọa

Kịch bản đe dọa nên mô tả một chuỗi nhân quả đủ cụ thể để kiểm tra. Có thể dùng cấu trúc:

**Nguồn gây hại → năng lực hoặc quyền → điểm vào → ranh giới bị vượt qua → tài sản bị tác động → hậu quả → kiểm soát hiện có.**

Ví dụ:

| Kịch bản | Chuỗi tác động | Mục tiêu bị đe dọa |
|---|---|---|
| Pull request độc hại lấy token | Mã chưa tin cậy được chạy trong job có token ghi repository; token bị đọc và sử dụng | Tính toàn vẹn repository và workflow |
| Dependency bị xâm nhập | Package độc hại chạy script cài đặt trong runner; đọc credential hoặc sửa output | Secret và tính toàn vẹn artifact |
| Runner dùng lại bị nhiễm | Job trước để lại file hoặc tiến trình; job sau có quyền cao hơn bị tác động | Cô lập job và quyền phát hành |
| Workflow bị sửa | Tài khoản có quyền thay đổi workflow thêm bước bỏ qua gate hoặc lấy secret | Mã nguồn, chính sách kiểm tra và credential |
| Artifact bị thay thế | Token ghi registry bị lộ; artifact cùng tên bị ghi đè hoặc tag bị chuyển | Tính toàn vẹn artifact và nguồn gốc |
| Provenance không đáng tin | Job không được phép tạo attestation nhưng có thể dùng danh tính ký | Khả năng xác minh nguồn gốc |
| Approval bị lạm dụng | Tài khoản phê duyệt bị chiếm hoặc quy trình không tách người tạo và người duyệt | Kiểm soát triển khai production |
| Audit bị xóa | Danh tính deploy có quyền sửa log của chính lần deploy | Khả năng điều tra và trách nhiệm giải trình |
| Tấn công từ chối dịch vụ | Runner hoặc quota bị làm cạn, registry không truy cập được | Tính sẵn sàng của CI/CD |

Mỗi kịch bản cần được kiểm tra bằng câu hỏi: điều kiện tiên quyết có thật không; đối thủ cần quyền nào; kiểm soát nào chặn đường đi; nếu kiểm soát thất bại thì phát hiện ở đâu; phạm vi tác động có thể lan tới đâu.

Không nên coi một kịch bản là khả thi chỉ vì về lý thuyết có thể xảy ra. Cần kiểm tra cấu hình thực tế, quyền hiệu lực, sự kiện kích hoạt, network path và cách nền tảng xử lý danh tính. Đồng thời, không được bỏ qua kịch bản chỉ vì chưa từng xảy ra; thiếu sự cố trong quá khứ không chứng minh rằng đường tấn công không tồn tại.

## 9. Áp dụng STRIDE cho pipeline CI/CD

STRIDE là phương pháp phân loại mối đe dọa theo sáu nhóm. Đây là công cụ hỗ trợ rà soát có cấu trúc; không phải mọi nhóm đều quan trọng như nhau ở mọi thành phần.

| Nhóm | Ý nghĩa | Ví dụ trong pipeline |
|---|---|---|
| Spoofing – Giả mạo | Giả danh một người, dịch vụ hoặc workload được tin cậy | Giả mạo danh tính builder hoặc dùng token bị đánh cắp |
| Tampering – Can thiệp | Thay đổi dữ liệu, cấu hình hoặc kết quả | Sửa workflow, dependency, cache hoặc artifact |
| Repudiation – Chối bỏ | Không thể chứng minh ai đã thực hiện hành động | Thiếu audit về người phê duyệt hoặc lần deploy |
| Information Disclosure – Lộ thông tin | Dữ liệu nhạy cảm bị đọc hoặc gửi ra ngoài | Secret bị ghi vào log hoặc lấy từ runner |
| Denial of Service – Từ chối dịch vụ | Làm hệ thống không thể hoạt động bình thường | Làm cạn runner, quota hoặc registry |
| Elevation of Privilege – Leo thang đặc quyền | Có quyền cao hơn phạm vi được phép | Job build dùng token có quyền publish hoặc deploy |

Ví dụ, với runner:

- Giả mạo: một workload không được phép sử dụng danh tính của runner đáng tin cậy.
- Can thiệp: tiến trình hoặc file của job trước ảnh hưởng đến job sau.
- Chối bỏ: không có log liên kết job với danh tính và image runner.
- Lộ thông tin: mã chạy trong job đọc credential hoặc workspace.
- Từ chối dịch vụ: job giữ runner hoặc làm cạn tài nguyên.
- Leo thang đặc quyền: tiến trình build truy cập host hoặc quyền quản trị vượt nhu cầu.

STRIDE giúp tránh bỏ sót loại tác động, nhưng cần kết hợp với hiểu biết về pipeline và giả định đã ghi nhận. Chẳng hạn, giả mạo danh tính builder chỉ là rủi ro thực tế nếu có con đường tạo hoặc sử dụng danh tính đó mà không đáp ứng điều kiện tin cậy.

## 10. Ưu tiên rủi ro theo tác động và khả năng xảy ra

Sau khi lập kịch bản, nhóm cần xác định thứ tự xử lý. Có thể dùng mô hình định tính gồm:

- **Tác động:** mức thiệt hại đối với bí mật, tính toàn vẹn, tính sẵn sàng, tuân thủ và hoạt động kinh doanh.
- **Khả năng xảy ra:** mức độ dễ tiếp cận, số điều kiện tiên quyết, độ phổ biến của điểm yếu, mức độ phơi bày và năng lực cần có.
- **Phạm vi ảnh hưởng:** một job, một repository, nhiều dự án, registry chung hay production.
- **Khả năng phát hiện:** kiểm soát giám sát có nhận biết được hành vi và tạo bằng chứng kịp thời không.
- **Khả năng khôi phục:** có thể thu hồi credential, thay artifact, khôi phục runner và rollback an toàn không.

Ví dụ bảng ưu tiên định tính:

| Kịch bản | Tác động tiềm tàng | Khả năng xảy ra cần xem xét | Ưu tiên gợi ý |
|---|---|---|---|
| Job từ fork có secret production | Rất cao | Cao nếu cấu hình hiện tại cấp secret | Khẩn cấp |
| Token build có quyền ghi registry dùng chung | Cao | Phụ thuộc mức phơi bày runner và token | Cao |
| Cache không phân vùng giữa job tin cậy và không tin cậy | Cao | Phụ thuộc cách cache được ghi và phục hồi | Cao |
| Thiếu log một trường metadata không nhạy cảm | Thấp đến trung bình | Có thể thường gặp | Theo kế hoạch |
| Runner lỗi thời nhưng đã cô lập và không có credential | Tùy bối cảnh | Phụ thuộc khả năng khai thác và đường truy cập | Cần đánh giá |

Bảng chỉ minh họa cách suy nghĩ, không phải kết quả đánh giá cho một hệ thống cụ thể. Không thể gán mức rủi ro cuối cùng nếu chưa có cấu hình, bằng chứng và bối cảnh vận hành.

Một cách chấm điểm đơn giản có thể dùng thang thấp, trung bình, cao cho tác động và khả năng xảy ra. Nếu tổ chức dùng công thức số, cần định nghĩa rõ cách chấm, ngưỡng ưu tiên và người chấp nhận rủi ro. Điểm số không thay thế nhận định chuyên môn: một kịch bản ít xảy ra nhưng có thể làm mất kiểm soát toàn bộ quy trình phát hành vẫn có thể cần xử lý trước.

## 11. Đánh giá kiểm soát và rủi ro còn lại

Mỗi kịch bản nên được liên kết với một hoặc nhiều kiểm soát. Kiểm soát có thể ngăn chặn, phát hiện, giới hạn tác động hoặc hỗ trợ khôi phục.

| Mục tiêu | Kiểm soát phòng ngừa | Kiểm soát phát hiện hoặc khôi phục |
|---|---|---|
| Bảo vệ workflow | Review bắt buộc, quyền sửa hạn chế, policy check | Audit thay đổi, cảnh báo thay đổi quyền hoặc gate |
| Cô lập mã không tin cậy | Runner tạm thời, không cấp secret, network egress hạn chế | Theo dõi hành vi runner, hủy runner và thu hồi token |
| Bảo vệ dependency | Lockfile, pin phiên bản, xác minh nguồn, registry kiểm soát | SCA, theo dõi package bị thu hồi và quy trình thay thế dependency |
| Bảo vệ secret | OIDC ngắn hạn, quyền tối thiểu, secret theo môi trường | Audit truy cập, phát hiện sử dụng bất thường và thu hồi credential |
| Bảo vệ artifact | Digest, quyền ghi giới hạn, ký và provenance | Xác minh tại deploy, phát hiện thay đổi digest và thu hồi bản phát hành |
| Bảo vệ triển khai | Approval, role riêng, policy môi trường | Audit độc lập, health check và rollback |
| Bảo vệ audit | Quyền ghi tách biệt, lưu trữ chống sửa đổi | Kiểm tra tính đầy đủ, cảnh báo mất log và thử nghiệm truy vết |

Không nên đánh giá kiểm soát chỉ bằng việc tính năng đã được bật. Ví dụ, có chữ ký không chứng minh artifact được bảo vệ nếu bước deploy không xác minh; có approval không chứng minh phê duyệt độc lập nếu người tạo và người duyệt có thể là cùng một tài khoản; có runner tạm thời không chứng minh job được cô lập nếu chúng vẫn dùng chung credential hoặc cache ghi được.

Rủi ro còn lại là phần rủi ro vẫn tồn tại sau khi áp dụng kiểm soát. Cần ghi rõ kiểm soát nào đang hoạt động, bằng chứng mới nhất, giới hạn, chủ sở hữu rủi ro và quyết định xử lý. Nếu một kiểm soát phụ thuộc vào giả định chưa xác minh, không nên ghi nhận rủi ro đã được xử lý hoàn toàn.

## 12. Ví dụ xuyên suốt: bảo vệ đường đi từ pull request đến production

Giả sử một repository có pipeline chạy test cho pull request, build package sau khi merge, publish vào registry và triển khai lên production.

**Mục tiêu bảo vệ:**

1. Mã chưa được review không thể tạo bản phát hành production.
2. Job kiểm tra pull request không thể lấy secret phát hành hoặc ghi registry.
3. Artifact triển khai phải khớp digest và provenance của lần build được cho phép.
4. Mọi lần phê duyệt và triển khai phải có audit truy ngược được.

**Giả định cần xác minh:**

- Job từ fork chạy với quyền đọc và không nhận secret phát hành.
- Runner của job không tin cậy được hủy sau khi chạy và không dùng cache ghi chung với job phát hành.
- Job publish chỉ chạy sau khi commit đã được merge vào nhánh được bảo vệ.
- Danh tính OIDC chỉ được cấp role theo repository, workflow, ref và môi trường cụ thể.
- Job deploy xác minh digest, signer, builder và provenance trước khi triển khai.
- Audit log được lưu ở nơi danh tính deploy không thể tự xóa.

**Bên có khả năng gây hại:**

- Người gửi pull request muốn đưa mã độc vào quy trình build.
- Maintainer có tài khoản bị chiếm và có quyền sửa workflow.
- Dependency hoặc action bên thứ ba bị xâm nhập.
- Kẻ tấn công lấy được quyền trên runner hoặc token của job.
- Người có quyền triển khai lạm dụng approval hoặc cố che giấu thay đổi.

**Một đường tấn công cần kiểm tra:**

1. Pull request chứa script được thực thi trong quá trình cài dependency hoặc chạy test.
2. Job chạy script trên runner có token hoặc secret.
3. Script tìm cách đọc credential hoặc gửi dữ liệu ra ngoài.
4. Credential có quyền ghi repository hoặc registry.
5. Kẻ tấn công dùng credential để thay đổi workflow hoặc artifact.
6. Nếu deploy chỉ tin tag hoặc trạng thái job thành công, artifact bị thay thế có thể được đưa vào production.

Để đánh giá đường đi này, nhóm cần kiểm tra cấu hình quyền hiệu lực, secret có được cấp ở thời điểm chạy hay không, runner có thể truy cập endpoint nào, token có quyền gì và registry có cho ghi đè hay không. Sau đó kiểm thử các kiểm soát: job không tin cậy không nhận secret; token không thể ghi registry; runner được hủy; artifact được xác minh bằng digest và provenance; deploy bị chặn nếu signer hoặc builder không đáp ứng policy.

Nếu một giả định không đúng, hãy cập nhật mô hình và đánh giá lại rủi ro. Ví dụ, nếu runner không thể hủy ngay sau mỗi job, cần xem xét cách cô lập bổ sung, xóa workspace, thu hồi credential và tách pool runner theo mức tin cậy.

## 13. Ghi lại mô hình đe dọa thành tài liệu có thể vận hành

Một mô hình đe dọa nên ngắn gọn đủ để nhóm duy trì nhưng cụ thể đủ để kỹ sư và người kiểm toán sử dụng. Có thể tổ chức thành các phần:

| Phần | Nội dung tối thiểu |
|---|---|
| Bối cảnh và phạm vi | Repository, pipeline, môi trường, hệ thống liên quan và phần nằm ngoài phạm vi |
| Sơ đồ hệ thống | Thành phần, luồng dữ liệu, danh tính và ranh giới tin cậy |
| Tài sản | Tài sản, giá trị, chủ sở hữu và tác động khi bị xâm phạm |
| Mục tiêu bảo vệ | Trạng thái an toàn mong muốn và bằng chứng kiểm chứng |
| Đối thủ | Nhóm đối thủ, năng lực, quyền và cơ hội tiếp cận |
| Giả định | Nội dung, căn cứ, độ tin cậy, chủ sở hữu và hạn xác minh |
| Kịch bản đe dọa | Điểm vào, đường tấn công, tài sản bị tác động và hậu quả |
| Đánh giá rủi ro | Tác động, khả năng xảy ra, phạm vi và mức ưu tiên |
| Kiểm soát | Phòng ngừa, phát hiện, khôi phục và bằng chứng |
| Rủi ro còn lại | Giới hạn, quyết định chấp nhận hoặc kế hoạch xử lý |
| Lịch sử cập nhật | Người thay đổi, lý do, thời điểm và bằng chứng mới |

Một bản ghi kịch bản có thể dùng cấu trúc sau:

~~~text
ID:
Tên kịch bản:
Thành phần và ranh giới liên quan:
Tài sản bị tác động:
Mục tiêu bảo vệ bị vi phạm:
Bên có khả năng gây hại:
Năng lực và quyền cần có:
Giả định và điều kiện tiên quyết:
Chuỗi tác động:
Tác động và phạm vi:
Kiểm soát phòng ngừa:
Kiểm soát phát hiện:
Phương án khôi phục:
Bằng chứng xác minh:
Rủi ro còn lại:
Chủ sở hữu và ngày xem xét:
~~~

Tài liệu phải phản ánh cấu hình thực tế. Nếu một workflow được thay đổi, runner mới được thêm, role cloud được mở rộng hoặc registry được thay thế, mô hình cần được xem xét lại. Không nên để tài liệu mô hình đe dọa chỉ được tạo một lần trong giai đoạn thiết kế rồi tách rời khỏi vận hành.

## 14. Khi nào cần cập nhật mô hình?

Mô hình đe dọa cần được rà soát định kỳ và khi có thay đổi đáng kể. Các sự kiện kích hoạt thường gặp gồm:

- Thêm repository, workflow tái sử dụng, runner pool hoặc nền tảng CI/CD mới.
- Thay đổi cách xác thực, OIDC trust policy, secret manager hoặc quyền cloud.
- Thêm registry, nguồn dependency, action, plugin hoặc công cụ build mới.
- Thay đổi quy trình ký, tạo provenance, xác minh artifact hoặc SBOM.
- Thay đổi approval, môi trường deploy, quyền production hoặc quy trình rollback.
- Phát hiện secret bị lộ, runner bị xâm nhập, dependency độc hại hoặc artifact không rõ nguồn.
- Có thay đổi lớn trong yêu cầu tuân thủ, mức độ nhạy cảm hoặc mô hình vận hành.

Khi rà soát, hãy xác nhận các giả định quan trọng bằng bằng chứng mới. Một giả định từng đúng có thể trở nên sai sau khi nhóm thêm job, đổi quyền mặc định hoặc tái sử dụng workflow. Mỗi thay đổi cần được đánh giá theo tác động tới tài sản, ranh giới tin cậy và đường tấn công.

## 15. Những lỗi thường gặp khi xác định mục tiêu và giả định

- **Chỉ coi mã nguồn là tài sản:** bỏ qua workflow, runner, credential, artifact và bằng chứng nguồn gốc.
- **Mô tả đối thủ quá chung:** dùng cụm từ như "hacker" mà không nêu năng lực, quyền, điểm vào và cơ hội thực tế.
- **Đồng nhất xác thực với tin cậy:** một token hợp lệ có thể đã bị đánh cắp hoặc được cấp quá rộng.
- **Coi nhà cung cấp là vùng tin cậy tuyệt đối:** bỏ qua trách nhiệm cấu hình, quyền integration và bằng chứng về control plane.
- **Giả định runner sạch mà không kiểm chứng:** không xem xét cache, workspace, tiến trình và credential còn tồn tại.
- **Coi trạng thái build thành công là bằng chứng an toàn:** bỏ qua nguồn của commit, builder, artifact digest và security gate.
- **Chỉ kiểm tra chữ ký mà không kiểm tra danh tính:** chấp nhận artifact do signer không được phép tạo.
- **Bỏ qua khả năng lạm dụng quyền hợp lệ:** không xem xét tài khoản nội bộ hoặc maintainer bị chiếm.
- **Không ghi rủi ro còn lại:** khiến người vận hành tưởng rằng mọi kịch bản đã được giải quyết.
- **Không cập nhật sau thay đổi:** mô hình dần không còn phản ánh kiến trúc và quyền thực tế.

## 16. Tiêu chí hoàn thành một vòng xác định mục tiêu và giả định

Một vòng mô hình hóa có thể được xem là đủ cơ sở để chuyển sang phân tích chi tiết khi nhóm có thể xác nhận:

1. Phạm vi pipeline, thành phần, luồng dữ liệu và ranh giới tin cậy đã được xác định.
2. Tài sản quan trọng có chủ sở hữu và tác động khi bị xâm phạm.
3. Mục tiêu bảo vệ được viết thành yêu cầu có thể kiểm chứng.
4. Các nhóm đối thủ được mô tả bằng năng lực, quyền và cơ hội cụ thể.
5. Giả định quan trọng có căn cứ, trạng thái xác minh và người chịu trách nhiệm.
6. Các kịch bản đe dọa chính liên kết được đối thủ, điểm vào, tài sản và hậu quả.
7. Kiểm soát hiện có có bằng chứng vận hành; rủi ro còn lại được ghi nhận.
8. Có thời điểm hoặc sự kiện kích hoạt cho lần rà soát tiếp theo.

Nếu thiếu dữ liệu về quyền thực tế, cấu hình runner, trust policy hoặc audit, hãy ghi rõ phần chưa biết và tạo nhiệm vụ xác minh. Không nên thay khoảng trống bằng giả định thuận tiện.

## 17. Khung và tài liệu tham chiếu

Các tài liệu sau có thể hỗ trợ quá trình xác định mục tiêu và giả định:

- **NIST SP 800-154 (Draft), Guide to Data-Centric System Threat Modeling:** tài liệu dự thảo hướng dẫn cách tiếp cận mô hình đe dọa tập trung vào dữ liệu và hệ thống.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** thực hành phát triển phần mềm an toàn trong vòng đời phần mềm.
- **OWASP Threat Modeling:** phương pháp xác định tài sản, tác nhân, mối đe dọa, kiểm soát và rủi ro.
- **OWASP CI/CD Security Cheat Sheet:** các rủi ro và kiểm soát đặc thù của pipeline CI/CD.
- **SLSA:** mô hình tăng cường bảo đảm cho quy trình build và nguồn gốc artifact.
- **in-toto:** cách mô tả và xác minh các bước trong chuỗi cung ứng phần mềm.

Các tài liệu tham chiếu cung cấp phương pháp và thuật ngữ. Mô hình cuối cùng vẫn phải dựa trên kiến trúc, quyền, cấu hình và bằng chứng của pipeline đang vận hành.
