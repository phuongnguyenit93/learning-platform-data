# Vai trò của pipeline trong chuỗi cung ứng phần mềm

Pipeline CI/CD là chuỗi công việc tự động tiếp nhận thay đổi, kiểm tra, đóng gói và đưa phần mềm đến môi trường sử dụng. CI (Continuous Integration) giúp tích hợp và kiểm chứng thay đổi thường xuyên; CD (Continuous Delivery hoặc Continuous Deployment) quản lý việc chuẩn bị và triển khai bản phát hành. Trong chuỗi cung ứng phần mềm, pipeline là nơi mã nguồn và các đầu vào khác được biến thành artifact có thể phân phối. Pipeline cũng là một ranh giới tin cậy quan trọng: một thay đổi được pipeline chấp nhận có thể đi qua nhiều hệ thống, sử dụng thông tin xác thực và cuối cùng chạy trong môi trường thật.

Vì vậy, bảo vệ pipeline CI/CD phải bao quát toàn bộ đường đi từ mã nguồn và định nghĩa workflow đến runner, dependency, secret, artifact phát hành và bước triển khai. Một bộ quét lỗ hổng đơn lẻ không thể bảo vệ toàn bộ đường đi này. Mục tiêu là bảo đảm mỗi bước chỉ có quyền cần thiết, đầu vào được kiểm soát, kết quả có thể xác minh nguồn gốc và mọi quyết định phát hành đều để lại bằng chứng kiểm toán.

## 1. Pipeline nằm ở đâu trong chuỗi cung ứng phần mềm?

Chuỗi cung ứng phần mềm gồm nhiều thành phần phối hợp: kho mã nguồn, người đóng góp, cấu hình pipeline, nền tảng CI/CD, máy thực thi (runner), công cụ build, thư viện và image phụ thuộc, hệ thống quản lý secret, kho artifact, registry, môi trường triển khai và người vận hành. Pipeline kết nối các thành phần này và điều khiển cách một thay đổi trở thành phần mềm được phát hành.

Một luồng thường gặp có thể biểu diễn như sau:

~~~mermaid
flowchart LR
    A["Mã nguồn và cấu hình workflow"] --> B["Trigger và kiểm tra chính sách"]
    B --> C["Runner và môi trường build"]
    C --> D["Resolve dependency và build"]
    D --> E["Test và security gate"]
    E --> F["Artifact và SBOM"]
    F --> G["Provenance và chữ ký"]
    G --> H["Registry hoặc kho phát hành"]
    H --> I["Xác minh và phê duyệt triển khai"]
    I --> J["Môi trường đích"]
    J --> K["Audit, giám sát và rollback"]
~~~

Mỗi chặng trả lời một câu hỏi bảo mật khác nhau:

| Chặng | Vai trò | Câu hỏi cần kiểm soát |
|---|---|---|
| Mã nguồn và workflow | Xác định nội dung sẽ được thực thi | Ai được sửa mã và định nghĩa pipeline? Thay đổi đã được review chưa? |
| Trigger và chính sách | Quyết định khi nào, với sự kiện nào pipeline chạy | Sự kiện từ nhánh hoặc fork không tin cậy có được cấp quyền quá mức không? |
| Runner | Thực thi lệnh và xử lý dữ liệu build | Runner có bị dùng chung, tồn dư dữ liệu hoặc có quyền quản trị không? |
| Dependency và công cụ | Cung cấp thành phần để build | Có xác định được phiên bản, nguồn tải và tính toàn vẹn không? |
| Secret và danh tính | Cấp quyền truy cập tài nguyên | Job nào thực sự cần quyền, trong bao lâu và trên phạm vi nào? |
| Artifact và registry | Lưu kết quả build | Có xác định được chính xác artifact và ngăn việc thay thế âm thầm không? |
| Triển khai | Đưa artifact vào môi trường đích | Có xác minh đúng artifact, đúng môi trường và đúng người phê duyệt không? |
| Audit | Lưu lại bằng chứng vận hành | Có thể truy ngược một phiên bản đang chạy về commit và lần build tương ứng không? |

Pipeline là một phần của chuỗi cung ứng, không phải một công cụ đứng ngoài chuỗi cung ứng. Nếu workflow bị sửa trái phép, runner bị chiếm quyền, dependency bị thay thế hoặc credential bị lộ, kết quả build có thể bị tác động ngay cả khi mã ứng dụng không có lỗ hổng rõ ràng.

## 2. Xác định ranh giới tin cậy

Ranh giới tin cậy là điểm mà dữ liệu, mã lệnh, danh tính hoặc quyền truy cập đi từ một miền kiểm soát sang miền khác. Khi thiết kế pipeline, cần nhận diện nơi dữ liệu không tin cậy được xử lý và nơi một job có thể sử dụng quyền của hệ thống khác.

Các ranh giới quan trọng gồm:

| Ranh giới | Rủi ro điển hình | Kiểm soát cần có |
|---|---|---|
| Pull request, fork và nhánh được bảo vệ | Mã do người ngoài hoặc người chưa được duyệt cung cấp có thể được thực thi trong CI | Bắt buộc review, bảo vệ nhánh, giới hạn quyền token và không cấp secret cho job xử lý mã không tin cậy |
| Mã nguồn và workflow | Thay đổi workflow có thể thêm lệnh, thay runner hoặc lấy secret | Review thay đổi workflow, phân quyền CODEOWNERS hoặc cơ chế tương đương, kiểm soát quyền sửa cấu hình phát hành |
| Nền tảng CI/CD và runner | Runner có thể bị chiếm quyền hoặc để lại token, file và tiến trình từ job trước | Runner tạm thời, cô lập job, cập nhật image, giới hạn mạng và hủy môi trường sau khi chạy |
| Runner và dependency | Dependency hoặc action bị thay thế có thể thực thi mã trong lúc build | Khóa phiên bản, xác minh nguồn và checksum/chữ ký, dùng registry đáng tin cậy |
| Job và secret | Mã build có thể đọc hoặc gửi credential ra ngoài | Secret theo job và môi trường, credential ngắn hạn, quyền tối thiểu, hạn chế log và mạng ra ngoài |
| Build và registry | Artifact có thể bị thay thế, ghi đè hoặc gắn nhãn sai | Định danh bằng digest, quyền ghi hạn chế, lưu trữ bất biến khi phù hợp, ký và xác minh artifact |
| Pipeline và môi trường triển khai | Một job build có thể có quyền triển khai ngoài ý muốn | Tách job triển khai, bảo vệ môi trường, phê duyệt và danh tính triển khai riêng |

Đặc biệt, mã trong pull request phải được xem là đầu vào chưa tin cậy cho đến khi được kiểm tra và chấp nhận. Mã này có thể chạy script build, test hoặc hook của package manager. Nếu job vừa thực thi mã đó vừa giữ token ghi vào repository, credential cloud hoặc secret phát hành, mã độc có thể sử dụng quyền của job. Việc che giá trị secret trong log không ngăn được mã độc gửi secret qua mạng hoặc mã hóa nó trước khi ghi ra log.

Với nền tảng có sự kiện chạy workflow bằng quyền của repository đích, cần hiểu rõ sự khác nhau giữa quyền của sự kiện và độ tin cậy của mã được checkout. Ví dụ, trong GitHub Actions, sự kiện pull_request_target có ngữ cảnh quyền của repository gốc; không được checkout rồi thực thi mã pull request chưa tin cậy trong workflow có quyền đó. Tên sự kiện hoặc trạng thái workflow thành công không tự chứng minh nội dung được thực thi là an toàn.

Một sơ đồ luồng dữ liệu nên đánh dấu tối thiểu: nguồn của từng đầu vào, danh tính thực thi, quyền được cấp, nơi lưu artifact và điểm cần phê duyệt. Sơ đồ này giúp phát hiện các đường đi mà mã không tin cậy có thể chạm tới secret hoặc tài nguyên phát hành.

## 3. Áp dụng đặc quyền tối thiểu cho từng job

Đặc quyền tối thiểu nghĩa là mỗi người dùng, token, runner và job chỉ nhận đúng quyền cần để hoàn thành nhiệm vụ, trong thời gian cần thiết. Pipeline nên phân quyền ở cấp job hoặc bước nhỏ nhất mà nền tảng hỗ trợ, thay vì cấp một credential rộng cho toàn bộ workflow.

Một cách chia quyền tham khảo:

| Loại job | Quyền phù hợp | Quyền nên tránh |
|---|---|---|
| Kiểm tra pull request | Đọc mã nguồn và dependency; chạy test trong môi trường cô lập | Secret triển khai, quyền ghi repository hoặc quyền publish |
| Build | Đọc source, lấy dependency và ghi output vào vùng làm việc của job | Quyền quản trị runner, quyền triển khai production |
| Kiểm tra artifact | Đọc artifact, tạo báo cáo hoặc attestation theo chính sách | Quyền thay đổi source hoặc ghi đè artifact đã phát hành |
| Publish | Ghi vào đúng repository hoặc registry được chỉ định | Quyền quản trị toàn bộ registry hoặc tài khoản cloud |
| Deploy | Đọc artifact đã được xác minh và truy cập đúng môi trường đích | Quyền build lại tùy ý hoặc truy cập mọi môi trường |

Các nguyên tắc thực hành:

- Đặt quyền mặc định ở mức không có quyền hoặc chỉ đọc; khai báo rõ quyền ghi tại job thực sự cần.
- Dùng danh tính riêng cho kiểm tra, publish và deploy. Không tái sử dụng một token có quyền rộng cho mọi giai đoạn.
- Ưu tiên danh tính liên kết workload (workload identity) và OIDC để đổi danh tính job lấy credential ngắn hạn. Giới hạn điều kiện cấp credential theo repository, nhánh, workflow, audience và môi trường.
- Nếu buộc phải dùng secret dài hạn, lưu trong secret manager, giới hạn người và job được truy cập, xoay vòng định kỳ và ghi nhận việc sử dụng.
- Không đưa secret vào biến build có thể được ghi vào artifact, cache, log hoặc metadata.
- Không cấp secret production cho job xử lý pull request từ fork hoặc nguồn chưa tin cậy.
- Hạn chế quyền mạng ra ngoài của runner để giảm khả năng gửi dữ liệu ra ngoài và tải mã từ nguồn tùy ý.
- Tách quyền phê duyệt khỏi quyền thực thi khi quy trình phát hành yêu cầu kiểm soát hai người hoặc phê duyệt độc lập.

Credential ngắn hạn giúp giảm thời gian một thông tin xác thực bị lộ có thể bị lạm dụng, nhưng không tự giải quyết vấn đề quyền quá rộng. Một token chỉ tồn tại vài phút vẫn nguy hiểm nếu trong vài phút đó nó có quyền quản trị hoặc có thể phát hành mã tùy ý.

## 4. Bảo vệ runner và môi trường thực thi

Runner là nơi lệnh từ repository, dependency và công cụ build thực sự chạy. Vì vậy, runner là một phần của bề mặt tấn công. Kẻ tấn công chiếm được runner có thể đọc dữ liệu trong workspace, lấy token đang hiện diện, sửa output hoặc tác động đến job khác nếu môi trường bị dùng chung không an toàn.

Các biện pháp quan trọng:

1. **Ưu tiên runner tạm thời.** Cấp một môi trường sạch cho job, rồi hủy hoặc tái tạo sau khi hoàn tất. Không để workspace, credential, tiến trình nền hoặc file tạm tồn tại cho job tiếp theo.
2. **Cô lập các job có mức tin cậy khác nhau.** Job từ fork, job build thông thường và job phát hành không nên dùng chung một máy có quyền hoặc dữ liệu nhạy cảm.
3. **Giảm đặc quyền của tiến trình build.** Tránh chạy toàn bộ job bằng quyền quản trị; hạn chế quyền truy cập Docker socket, host filesystem, thiết bị và namespace của máy chủ.
4. **Quản lý image runner như một thành phần phần mềm.** Dùng image có nguồn gốc rõ ràng, cập nhật bản vá, loại bỏ công cụ không cần thiết và kiểm soát cách image được thay đổi.
5. **Giới hạn kết nối mạng.** Chỉ cho phép truy cập các registry, dịch vụ và endpoint cần thiết. Theo dõi kết nối bất thường và tránh cho job tải script tùy ý từ Internet rồi thực thi.
6. **Bảo vệ cache và workspace.** Không dùng chung cache có thể ghi giữa các miền tin cậy khác nhau nếu chưa có cơ chế phân vùng và xác minh. Không xem cache là dữ liệu đáng tin cậy chỉ vì nó được tạo trong CI.
7. **Ghi log và cập nhật runner.** Theo dõi phiên bản, cấu hình, sự kiện truy cập và tình trạng bản vá; thu hồi runner có dấu hiệu bị xâm nhập.

Runner tự quản lý cần có chủ sở hữu, quy trình cập nhật và kế hoạch thu hồi. Nếu tổ chức không thể bảo đảm cô lập, vá lỗi và kiểm toán runner, nên cân nhắc dịch vụ runner được quản lý với các thuộc tính bảo mật phù hợp.

## 5. Kiểm soát dependency và công cụ build

Pipeline thường tải thư viện, image container, action, plugin và công cụ từ nhiều nguồn. Mỗi thành phần được tải về có thể thực thi mã hoặc ảnh hưởng đến artifact. Rủi ro không chỉ đến từ lỗ hổng đã biết mà còn từ dependency bị chiếm quyền, package giả mạo, phiên bản bị thay thế hoặc nguồn phân phối không đáng tin cậy.

Các kiểm soát nên kết hợp với nhau:

- Khai báo dependency trực tiếp và bắc cầu trong manifest, đồng thời commit lockfile để các lần build giải quyết cùng một tập phiên bản.
- Ưu tiên phiên bản bất biến hoặc digest cho container image và action; tránh tham chiếu nhánh di động hoặc tag có thể bị thay đổi.
- Khi nền tảng hỗ trợ, pin action hoặc workflow tái sử dụng bằng commit hash đầy đủ đã được kiểm tra.
- Xác minh checksum, chữ ký hoặc metadata nguồn khi hệ sinh thái cung cấp; không tự coi HTTPS là bằng chứng rằng package đúng nhà phát hành.
- Dùng registry nội bộ hoặc proxy có kiểm soát để quản lý nguồn, lưu cache, kiểm tra và thu hồi dependency.
- Quét lỗ hổng dependency định kỳ và khi có thay đổi; đánh giá khả năng bị khai thác, phạm vi sử dụng và mức độ phơi bày của thành phần.
- Theo dõi công cụ build, compiler, plugin và base image như dependency. Chúng có thể tác động đến output ngay cả khi dependency ứng dụng không đổi.
- Hạn chế script cài đặt và hook tự động khi không cần thiết; thực thi chúng trong runner cô lập với quyền thấp.

Lockfile giúp cố định phiên bản được giải quyết, nhưng không chứng minh package đó an toàn hoặc đến từ đúng nhà phát hành. Pin commit hash giúp cố định nội dung action được tham chiếu, nhưng vẫn cần kiểm tra nhà cung cấp và cập nhật có chủ đích khi có bản sửa lỗi. Kiểm soát dependency là quá trình quản lý nguồn gốc, tính toàn vẹn và rủi ro, không chỉ là chọn một công cụ quét.

## 6. Chứng minh nguồn gốc của bản dựng

Provenance (bằng chứng nguồn gốc bản dựng) mô tả artifact được tạo ra như thế nào: từ mã nguồn nào, bởi builder nào, theo workflow nào và với những đầu vào nào. Bằng chứng này giúp bên nhận kiểm tra artifact có thực sự đến từ quy trình được tổ chức cho phép hay không.

Một provenance hữu ích thường liên kết được:

- **Artifact:** tên và digest của output. Digest là định danh nội dung, giúp phân biệt chính xác hai artifact dù chúng có cùng tên hoặc tag.
- **Nguồn:** repository, commit cụ thể và ref hoặc nhánh đã kích hoạt build.
- **Builder:** danh tính nền tảng hoặc workload đã thực hiện build.
- **Quy trình:** workflow, phiên bản định nghĩa workflow, lần chạy và tham số quan trọng.
- **Đầu vào:** dependency, base image và các thành phần ảnh hưởng đáng kể đến kết quả.
- **Thời điểm và ngữ cảnh:** thời gian build, sự kiện kích hoạt và thông tin cần thiết để đối chiếu với chính sách.

Cần phân biệt ba loại bằng chứng thường được dùng cùng nhau:

| Thành phần | Câu hỏi trả lời | Giới hạn |
|---|---|---|
| SBOM (Software Bill of Materials) | Artifact chứa những thành phần phần mềm nào? | Không tự chứng minh artifact được build từ commit hoặc workflow nào |
| Provenance | Artifact được tạo từ nguồn và quy trình nào? | Không tự chứng minh mọi đầu vào đều an toàn hoặc mã không có lỗ hổng |
| Chữ ký số | Danh tính nào đã ký digest hoặc attestation này, và nội dung có bị thay đổi không? | Chữ ký hợp lệ không có nghĩa người ký hoặc quy trình ký được chính sách tin cậy |

Quy trình phát hành nên tạo SBOM và provenance gắn với digest của artifact. Chữ ký có thể được tạo bằng khóa được bảo vệ trong KMS/HSM hoặc cơ chế ký không khóa dài hạn dựa trên danh tính workload, tùy nền tảng. Danh tính ký phải được giới hạn để chỉ job phát hành được phép tạo chữ ký cho loại artifact tương ứng.

Ở bước triển khai, hệ thống xác minh cần kiểm tra ít nhất:

1. Chữ ký hoặc attestation hợp lệ và gắn đúng digest của artifact đang triển khai.
2. Danh tính builder và workflow nằm trong danh sách được tin cậy.
3. Repository, commit và ref đáp ứng chính sách, chẳng hạn commit đã được review và đến từ nhánh được bảo vệ.
4. Artifact được tạo bởi lần build được phép, với các kiểm tra bắt buộc đã hoàn tất.
5. SBOM và kết quả đánh giá dependency đáp ứng ngưỡng rủi ro của tổ chức.

Chỉ tạo attestation mà không xác minh ở nơi tiêu thụ sẽ không tạo ra kiểm soát hiệu quả. Tương tự, kiểm tra chữ ký nhưng bỏ qua danh tính signer, nguồn và digest có thể chấp nhận artifact được ký bởi một workload không đáng tin cậy. Chính sách phải xác định ai được phép build, ai được phép ký và artifact nào được phép triển khai.

Một nguyên tắc quan trọng là **build một lần, quảng bá cùng một artifact qua các môi trường**. Sau khi artifact đã được kiểm tra và ký, môi trường staging và production nên nhận cùng digest đó. Nếu build lại riêng cho production, output mới có thể khác với output đã được kiểm tra; khi đó bằng chứng của bản build trước không còn chứng minh cho artifact đang chạy. Nếu cần cấu hình theo môi trường, hãy đưa cấu hình vào cơ chế triển khai có kiểm soát và ghi nhận nó trong audit.

Provenance cũng khác với reproducible build (bản dựng có thể tái lập). Reproducible build hướng đến việc các bên độc lập dùng cùng đầu vào có thể tạo ra output giống nhau. Provenance ghi lại nguồn và quy trình đã tạo output cụ thể. Hai kỹ thuật có thể bổ trợ nhau nhưng không thay thế nhau.

## 7. Đặt security gate đúng vị trí

Security gate là điều kiện chính sách phải đạt trước khi pipeline chuyển sang bước tiếp theo. Gate hiệu quả kết hợp kiểm tra tự động với quy tắc xử lý ngoại lệ rõ ràng. Nếu đặt gate quá muộn, artifact không an toàn có thể đã được publish hoặc triển khai. Nếu gate tạo quá nhiều cảnh báo không liên quan, nhóm phát triển có thể mất niềm tin và tìm cách bỏ qua nó.

Có thể bố trí gate theo vòng đời:

| Thời điểm | Kiểm tra gợi ý | Điều kiện chuyển bước |
|---|---|---|
| Pull request | Review, test, SAST, secret scanning, kiểm tra cấu hình IaC và workflow | Không có lỗi chính sách nghiêm trọng; các kiểm tra bắt buộc đã hoàn tất |
| Trước hoặc trong build | SCA, xác minh dependency, kiểm tra base image và công cụ build | Đầu vào đáp ứng chính sách nguồn và phiên bản |
| Sau build | Test artifact, quét container/package, tạo SBOM và provenance | Artifact được định danh bằng digest; kết quả kiểm tra được liên kết với đúng digest |
| Trước publish | Kiểm tra chữ ký, quyền publish, metadata và chính sách phát hành | Chỉ artifact đủ điều kiện mới được ghi vào registry phát hành |
| Trước deploy | Xác minh provenance, chữ ký, digest, phê duyệt và chính sách môi trường | Artifact và lần triển khai đều được phép |
| Sau deploy | Smoke test, health check, giám sát và kiểm tra thay đổi | Ghi nhận kết quả; kích hoạt rollback khi điều kiện vận hành không đạt |

Không phải mọi cảnh báo đều cần chặn pipeline. Tổ chức nên định nghĩa ngưỡng dựa trên mức độ nghiêm trọng, khả năng khai thác, khả năng tiếp cận của thành phần bị ảnh hưởng, mức độ phơi bày của dịch vụ và khả năng khắc phục. Ví dụ, lỗ hổng nghiêm trọng có exploit đang được khai thác trong thành phần được ứng dụng sử dụng có thể phải chặn phát hành; một cảnh báo ít rủi ro ở thành phần không được nạp có thể cần theo dõi và xử lý theo thời hạn khác.

Ngoại lệ cần có người chịu trách nhiệm, lý do, phạm vi, biện pháp giảm thiểu và ngày hết hạn. Không nên tạo một nút bỏ qua chung có thể dùng vô thời hạn. Mọi lần bỏ qua gate phải được ghi vào audit và có thể truy vấn. Các kiểm tra bắt buộc nên được gắn với chính sách bảo vệ nhánh hoặc môi trường để việc đổi workflow không thể âm thầm loại bỏ chúng.

Các công cụ như SAST, SCA, secret scanning, IaC scanning, container scanning và kiểm tra license cung cấp tín hiệu khác nhau. Không công cụ nào bao phủ toàn bộ rủi ro. Kết quả cần được liên kết với commit hoặc digest tương ứng để tránh dùng báo cáo của một phiên bản cho artifact khác.

## 8. Kiểm soát bước phát hành và triển khai

Triển khai là thời điểm artifact rời khỏi môi trường build và được cấp quyền chạy trong môi trường đích. Quyền deploy thường có tác động lớn hơn quyền kiểm tra mã, vì vậy cần được tách biệt và bảo vệ.

Một quy trình triển khai có kiểm soát nên:

- Chỉ nhận artifact từ registry hoặc kho phát hành đã được phê duyệt.
- Xác minh digest, chữ ký và provenance ngay trước khi triển khai; không chỉ dựa vào tên tag như latest.
- Dùng danh tính riêng cho từng môi trường. Job triển khai staging không nên tự động có quyền triển khai production.
- Dùng credential ngắn hạn và chỉ cấp cho job sau khi các điều kiện phê duyệt được đáp ứng.
- Bảo vệ môi trường production bằng approval, policy và giới hạn người có quyền phê duyệt.
- Ghi lại phiên bản cấu hình triển khai, tham số, manifest, target cluster hoặc tài nguyên đích và kết quả thực thi.
- Dùng chiến lược rollout, health check và rollback đã được thử nghiệm; rollback phải trỏ về artifact đã biết digest và đã được xác minh.

Audit trail của một lần triển khai nên trả lời được: ai hoặc workload nào khởi tạo; ai phê duyệt; commit và workflow run nào tạo artifact; digest nào được triển khai; provenance và chữ ký nào đã được xác minh; triển khai vào môi trường nào; cấu hình nào được áp dụng; kết quả và hành động khắc phục ra sao. Log cần được bảo vệ khỏi sửa hoặc xóa bởi chính danh tính có quyền triển khai, đồng thời được lưu đủ lâu để phục vụ điều tra và yêu cầu kiểm toán.

Nếu cần cơ chế break-glass cho sự cố khẩn cấp, cơ chế này phải có phạm vi hẹp, thời hạn ngắn, người chịu trách nhiệm và audit riêng. Việc khẩn cấp không nên làm mất khả năng xác định artifact nào đã chạy và ai đã cho phép nó chạy.

## 9. Luồng pipeline tham chiếu có kiểm soát

Một luồng tổng quát có thể triển khai theo trình tự sau:

1. **Tiếp nhận thay đổi:** kiểm tra danh tính người đóng góp, trạng thái review, nhánh đích và chính sách bảo vệ repository. Mã từ fork được xử lý trong job không có secret và chỉ có quyền đọc cần thiết.
2. **Chuẩn bị môi trường:** cấp runner tạm thời, image đã được quản lý và quyền truy cập tối thiểu. Tách runner theo mức độ tin cậy của job.
3. **Xác minh đầu vào:** checkout commit cụ thể, dùng lockfile, xác minh nguồn dependency và phiên bản công cụ. Ghi lại các đầu vào có ảnh hưởng đến build.
4. **Kiểm tra và build:** chạy test, SAST, SCA, secret scanning và các kiểm tra cấu hình phù hợp. Chỉ build từ commit đã được xác định.
5. **Đánh giá output:** quét artifact, tạo SBOM, tính digest và kiểm tra các gate phát hành.
6. **Tạo bằng chứng:** tạo provenance liên kết digest với source, builder, workflow và đầu vào; ký artifact hoặc attestation bằng danh tính được phép.
7. **Publish:** dùng job có quyền ghi giới hạn để đẩy artifact vào registry. Không cho job kiểm tra pull request quyền ghi vào registry phát hành.
8. **Deploy:** xác minh lại digest, chữ ký, provenance và chính sách môi trường; yêu cầu approval nếu cần; dùng danh tính triển khai riêng.
9. **Ghi nhận và theo dõi:** lưu audit, xác nhận tình trạng dịch vụ, theo dõi bất thường và giữ đường rollback đến artifact đã xác minh.

Ví dụ, một pull request thêm dependency mới. Job kiểm tra chạy trên runner tạm thời, không có secret phát hành và chỉ đọc repository. Pipeline kiểm tra lockfile, nguồn package, kết quả SCA và test. Sau khi pull request được review và merge, pipeline phát hành build từ commit đã bảo vệ, tạo SBOM và provenance, rồi ký artifact theo digest. Job deploy kiểm tra rằng digest đang yêu cầu đúng với digest trong provenance, builder và workflow được cho phép, các gate đã đạt và người có thẩm quyền đã phê duyệt. Khi triển khai hoàn tất, audit liên kết commit, lần build, artifact và môi trường production. Nếu phát hiện vấn đề, nhóm vận hành có thể xác định chính xác artifact cần rollback.

## 10. Đánh giá hiệu quả bảo vệ pipeline

Bảo vệ pipeline cần được đo lường và xem xét khi repository, runner, dependency hoặc nền tảng CI/CD thay đổi. Một số chỉ số có thể theo dõi:

- Tỷ lệ workflow dùng quyền mặc định hạn chế và khai báo quyền rõ ràng ở cấp job.
- Tỷ lệ job xử lý mã không tin cậy không được cấp secret hoặc quyền publish/deploy.
- Tỷ lệ runner tạm thời, được vá và có cấu hình chuẩn.
- Tỷ lệ artifact phát hành có SBOM, provenance và chữ ký hợp lệ.
- Tỷ lệ lần triển khai xác minh digest và provenance trước khi chạy.
- Số ngoại lệ security gate đang mở, thời gian tồn tại và số ngoại lệ quá hạn.
- Thời gian từ khi phát hiện dependency hoặc runner có rủi ro đến khi khắc phục.
- Tỷ lệ sự kiện publish và deploy có đầy đủ dữ liệu audit để truy ngược.

Các chỉ số cần phản ánh chất lượng kiểm soát, không chỉ số lượng lần quét. Ví dụ, tỷ lệ artifact được ký cao không có nhiều ý nghĩa nếu hệ thống triển khai không xác minh chữ ký hoặc chấp nhận mọi danh tính ký. Tương tự, runner tạm thời không đủ an toàn nếu mỗi job vẫn được cấp credential quản trị.

Khi rà soát một pipeline, hãy lần theo một artifact thực tế từ commit đến môi trường đang chạy. Xác định ai có thể sửa workflow, job nào thực thi mã chưa tin cậy, runner nào chạy mã đó, dependency đến từ đâu, credential nào hiện diện, digest nào được publish, provenance được xác minh ở đâu và audit có thể chứng minh quyết định triển khai hay không. Cách rà soát theo một đường đi cụ thể thường làm lộ các khoảng trống quyền hạn và bằng chứng rõ hơn việc chỉ kiểm tra danh sách công cụ.

## 11. Những sai lầm thường gặp

- **Chỉ bảo vệ mã nguồn:** repository có review tốt nhưng workflow, runner hoặc dependency vẫn có thể bị sửa hay chiếm quyền.
- **Dùng chung một token cho mọi job:** một lỗ hổng trong bước test có thể trở thành quyền publish hoặc deploy.
- **Cấp secret cho pull request không tin cậy:** script build hoặc dependency có thể đọc và làm lộ credential.
- **Dùng runner lâu dài cho nhiều miền tin cậy:** dữ liệu và quyền còn sót lại có thể bị job sau khai thác.
- **Chỉ dùng tag để nhận diện artifact:** tag có thể bị di chuyển; cần xác minh digest của nội dung thực tế.
- **Ký nhưng không xác minh:** chữ ký không có tác dụng bảo vệ nếu bước deploy không kiểm tra danh tính signer, attestation và chính sách.
- **Build lại ở production:** artifact chạy thực tế có thể khác artifact đã được test và phê duyệt.
- **Cho phép bỏ qua gate không thời hạn:** ngoại lệ không có chủ sở hữu và ngày hết hạn sẽ trở thành đường phát hành mặc định.
- **Lưu log trong cùng miền quyền có thể sửa log:** người có quyền deploy có thể xóa dấu vết nếu audit không được bảo vệ độc lập.

## 12. Khung tham chiếu

Có thể dùng các khung và định dạng sau để thiết kế, đánh giá hoặc chuẩn hóa kiểm soát:

- **NIST Secure Software Development Framework (SSDF), SP 800-218:** các thực hành phát triển phần mềm an toàn trong toàn bộ vòng đời.
- **SLSA (Supply-chain Levels for Software Artifacts):** mô hình tăng cường bảo đảm cho quy trình build và provenance.
- **in-toto:** mô hình mô tả và xác minh các bước trong chuỗi cung ứng phần mềm.
- **Sigstore:** hệ sinh thái hỗ trợ ký và xác minh artifact, container image và attestation.
- **SPDX và CycloneDX:** các định dạng phổ biến để biểu diễn SBOM.
- **OWASP CI/CD Security Cheat Sheet:** các rủi ro và biện pháp thực hành khi bảo vệ pipeline CI/CD.

Các khung này cung cấp ngôn ngữ và mô hình kiểm soát để tổ chức áp dụng. Cần chọn yêu cầu phù hợp với kiến trúc, mức độ rủi ro và khả năng vận hành của hệ thống, sau đó xác minh bằng cấu hình thực tế và bằng chứng từ các lần build, publish, deploy.

