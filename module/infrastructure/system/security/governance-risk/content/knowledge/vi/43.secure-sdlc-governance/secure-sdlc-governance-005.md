# Security testing gate trong Secure SDLC

Một nhóm phát triển có thể hoàn thành tính năng, chạy bộ kiểm thử chức năng và nhận xác nhận từ chủ sản phẩm, nhưng điều đó chưa đủ để kết luận phần mềm sẵn sàng phát hành. Mã nguồn có thể chứa lỗ hổng, thư viện phụ thuộc có thể có điểm yếu đã biết, cấu hình triển khai có thể mở quyền quá rộng, API có thể cho phép truy cập dữ liệu ngoài phạm vi hoặc bí mật có thể bị đưa vào kho mã. Nếu các vấn đề này chỉ được phát hiện sau khi phát hành, chi phí khắc phục và tác động đến khách hàng thường lớn hơn.

**Security testing gate (cổng kiểm thử an toàn thông tin)** là một điểm kiểm soát chính thức trong vòng đời phát triển phần mềm, tại đó nhóm có thẩm quyền xem xét kết quả kiểm thử bảo mật và bằng chứng liên quan để quyết định một thay đổi, bản dựng hoặc sản phẩm có được chuyển sang giai đoạn tiếp theo hay phát hành hay không. Gate đặt ra tiêu chí rõ ràng, xác định vấn đề nào phải chặn, vấn đề nào có thể xử lý có điều kiện và ai có quyền phê duyệt ngoại lệ.

Trong module **SECURITY_GOVERNANCE_RISK**, security testing gate là cơ chế quản trị để đưa yêu cầu an toàn thông tin vào quyết định phát triển và phát hành. Gate liên kết yêu cầu bảo mật, mô hình đe dọa, kiểm thử, quản lý lỗ hổng, chấp nhận rủi ro, trách nhiệm và bằng chứng. Mục tiêu là giúp tổ chức phát hành phần mềm dựa trên mức rủi ro được hiểu và được phê duyệt, đồng thời bảo đảm các vấn đề chưa xử lý có chủ sở hữu, thời hạn và biện pháp kiểm soát phù hợp.

## 1. Security testing gate là gì?

Security testing gate là một điểm ra quyết định có tiêu chí trong Secure SDLC. Trước khi thay đổi được chuyển tiếp, nhóm đánh giá xem các hoạt động kiểm thử bảo mật cần thiết đã được thực hiện chưa, kết quả có đáp ứng tiêu chí không, phát hiện còn mở có nằm trong giới hạn cho phép không và bằng chứng có đủ để hỗ trợ quyết định không.

Gate có thể được đặt ở nhiều thời điểm:

- Trước khi chấp nhận yêu cầu hoặc đưa tính năng vào kế hoạch phát triển.
- Trước khi hoàn tất thiết kế hoặc phê duyệt kiến trúc.
- Trước khi hợp nhất mã nguồn vào nhánh chính.
- Trước khi tạo bản dựng ứng viên phát hành.
- Trước khi triển khai vào môi trường sản xuất.
- Sau thay đổi trọng yếu hoặc trước khi đóng một đợt khắc phục lỗ hổng.

Gate không nhất thiết là một cuộc kiểm thử duy nhất. Nó có thể tổng hợp kết quả từ SAST, DAST, SCA, kiểm tra bí mật, kiểm thử API, kiểm tra cấu hình hạ tầng, kiểm thử xâm nhập và rà soát thủ công. Các loại kiểm thử được chọn theo kiến trúc, dữ liệu, bề mặt tấn công và mức độ trọng yếu của hệ thống.

### Gate khác với hoạt động kiểm thử

Kiểm thử tạo ra kết quả kỹ thuật. Gate sử dụng kết quả đó cùng tiêu chí, bằng chứng và thẩm quyền để đưa ra quyết định. Một pipeline có thể chạy SAST thành công nhưng gate vẫn không đạt nếu phát hiện lỗ hổng nghiêm trọng chưa được xử lý. Ngược lại, một finding có thể được đánh giá là false positive sau khi có bằng chứng và được người có thẩm quyền xác nhận; khi đó gate có thể tiếp tục theo chính sách.

| Thành phần | Vai trò |
|---|---|
| Security test | Tạo dữ liệu về điểm yếu hoặc hành vi bảo mật |
| Security testing gate | Đánh giá kết quả theo tiêu chí và đưa ra quyết định chuyển giai đoạn |
| Release approval | Xác nhận phát hành theo thẩm quyền và điều kiện vận hành |
| Risk acceptance/waiver | Ghi nhận quyết định có giới hạn đối với rủi ro hoặc tiêu chí chưa đáp ứng |
| Remediation verification | Xác minh vấn đề đã được xử lý và không còn tái hiện trong phạm vi kiểm tra |

## 2. Mục tiêu quản trị của security testing gate

Một gate được thiết kế tốt phục vụ các mục tiêu sau:

- **Ngăn phát hành có rủi ro không thể chấp nhận:** chặn thay đổi có lỗ hổng nghiêm trọng, kiểm soát thiếu hoặc bằng chứng chưa đủ.
- **Đưa bảo mật vào quyết định đúng thời điểm:** phát hiện vấn đề sớm, khi thiết kế và mã nguồn còn dễ điều chỉnh.
- **Áp dụng tiêu chí nhất quán:** các nhóm sản phẩm hiểu rõ điều kiện pass, fail, conditional pass và waiver.
- **Tập trung vào rủi ro thực tế:** mức kiểm thử tương ứng với dữ liệu, chức năng, quyền, mức phơi nhiễm và tác động kinh doanh.
- **Làm rõ trách nhiệm:** xác định ai vận hành kiểm thử, ai xử lý finding, ai quyết định phát hành và ai có quyền chấp nhận rủi ro.
- **Tạo bằng chứng có thể truy vết:** lưu kết quả kiểm thử, phiên bản mã, cấu hình, finding, phê duyệt và trạng thái khắc phục.
- **Hỗ trợ cải tiến liên tục:** dùng xu hướng lỗi, finding tái diễn và thời gian khắc phục để cải thiện quy trình phát triển.

Gate không thể chứng minh phần mềm hoàn toàn không có lỗ hổng. Nó chỉ cung cấp quyết định dựa trên tiêu chí, phạm vi kiểm thử và bằng chứng đã thu thập. Phần mềm vẫn cần giám sát, quản lý lỗ hổng và đánh giá lại sau phát hành.

## 3. Nguyên tắc thiết kế gate

### Dựa trên rủi ro

Không phải mọi thay đổi đều cần cùng một bộ kiểm thử. Thay đổi giao diện tĩnh ít nhạy cảm có thể cần mức kiểm tra khác với thay đổi xác thực, phân quyền, thanh toán hoặc xử lý dữ liệu cá nhân. Mức kiểm thử cần dựa trên tác động nếu xảy ra sự cố, mức phơi nhiễm, độ phức tạp và khả năng khai thác.

### Tiêu chí đo được và có thể giải thích

Điều kiện gate cần cụ thể. “Không có lỗ hổng nguy hiểm” quá mơ hồ nếu không định nghĩa nguồn đánh giá, mức nghiêm trọng, phạm vi và cách xử lý ngoại lệ. Tiêu chí nên nêu rõ loại kiểm thử, phạm vi, ngưỡng, tuổi finding và bằng chứng bắt buộc.

### Tự động hóa phù hợp

Các kiểm tra lặp lại, có quy tắc rõ và phản hồi nhanh nên được tích hợp vào CI/CD. Đánh giá kiến trúc, threat modeling, kiểm thử xâm nhập hoặc quyết định chấp nhận rủi ro có thể cần chuyên gia và phê duyệt thủ công. Tự động hóa giúp thực thi nhất quán nhưng không thay thế xét đoán ở những trường hợp cần bối cảnh.

### Phản hồi sớm và có thể hành động

Khi gate thất bại, nhóm phát triển cần biết finding nào gây chặn, vị trí, mức độ, cách tái hiện, chủ sở hữu và hướng khắc phục. Thông báo chung chung làm tăng thời gian xử lý và khuyến khích tìm cách bỏ qua gate.

### Không bỏ qua dấu vết quyết định

Mọi quyết định pass có điều kiện, waiver hoặc ngoại lệ phải lưu người phê duyệt, lý do, phạm vi, thời hạn, biện pháp bù trừ và điều kiện đóng. Việc sửa trạng thái trong công cụ mà không có căn cứ không phải là bằng chứng chấp nhận rủi ro.

## 4. Xây dựng gate theo vòng đời Secure SDLC

Security testing gate nên xuất hiện ở các giai đoạn phù hợp, không dồn toàn bộ kiểm thử vào trước ngày phát hành.

| Giai đoạn | Mục tiêu bảo mật | Hoạt động/gate tiêu biểu | Bằng chứng |
|---|---|---|---|
| Yêu cầu và lập kế hoạch | Xác định yêu cầu bảo mật và mức rủi ro | Rà soát yêu cầu, phân loại dữ liệu, threat modeling sơ bộ | Yêu cầu bảo mật, risk assessment, danh sách abuse case |
| Thiết kế | Kiểm tra kiến trúc và kiểm soát dự kiến | Security design review, threat model review, kiến trúc định danh và dữ liệu | Sơ đồ luồng dữ liệu, mô hình đe dọa, quyết định thiết kế |
| Phát triển | Phát hiện lỗi trong mã và phụ thuộc | SAST, secret scanning, SCA, linting bảo mật, peer review | Kết quả scan gắn commit, pull request và finding |
| Tích hợp/build | Kiểm tra thành phần và cấu hình đóng gói | Kiểm tra container, IaC, dependency, artifact và provenance | SBOM, image scan, IaC scan, thông tin build |
| Kiểm thử | Xác minh hành vi bảo mật trong ứng dụng chạy | DAST, API testing, fuzzing, kiểm thử xác thực/phân quyền, pentest theo rủi ro | Test report, request/response đã ẩn dữ liệu nhạy cảm, finding |
| Release | Đánh giá điều kiện phát hành | Tổng hợp finding, kiểm tra waiver, xác nhận owner và phê duyệt | Gate decision, risk acceptance, release record |
| Vận hành | Theo dõi rủi ro thay đổi sau phát hành | Continuous monitoring, vulnerability management, retest sau thay đổi | Alert, ticket, patch record, monitoring evidence |

Mỗi gate cần có mục đích riêng. Gate ở giai đoạn phát triển có thể tập trung vào mã và phụ thuộc; gate trước release cần tổng hợp cả kiểm thử động, kiểm thử thủ công, finding còn mở, ngoại lệ và điều kiện vận hành.

## 5. Phân loại ứng dụng và xác định mức kiểm thử

Trước khi chọn bộ kiểm thử, tổ chức cần phân loại ứng dụng hoặc thay đổi. Một mô hình phân tầng có thể xem xét:

- Loại dữ liệu: công khai, nội bộ, bí mật, dữ liệu cá nhân hoặc dữ liệu nhạy cảm.
- Mức trọng yếu của dịch vụ: ảnh hưởng đến doanh thu, hoạt động thiết yếu, an toàn con người hoặc khách hàng.
- Mức phơi nhiễm: Internet-facing, mạng nội bộ, đối tác hoặc chỉ chạy trong môi trường giới hạn.
- Chức năng nhạy cảm: xác thực, phân quyền, thanh toán, quản trị, xuất dữ liệu, mã hóa hoặc xử lý bí mật.
- Mức quyền: user thông thường, service account, admin, workload identity và quyền liên hệ thống.
- Độ phức tạp: microservices, API công khai, tích hợp bên thứ ba, đa tenant hoặc xử lý dữ liệu xuyên biên giới.
- Mức thay đổi: thay đổi nhỏ, thay đổi logic nhạy cảm, thay đổi kiến trúc hoặc nền tảng.

| Tầng tham khảo | Đặc điểm | Mức gate gợi ý |
|---|---|---|
| Cơ bản | Ít dữ liệu nhạy cảm, bề mặt tấn công nhỏ, tác động thấp | Kiểm tra mã và phụ thuộc tự động, rà soát thay đổi phù hợp |
| Nâng cao | Có tài khoản người dùng, dữ liệu nội bộ/khách hàng hoặc tích hợp đáng kể | SAST, SCA, secret scan, DAST/API test theo phạm vi và review thủ công cho chức năng nhạy cảm |
| Trọng yếu | Dữ liệu nhạy cảm, quyền cao, Internet-facing hoặc dịch vụ quan trọng | Bộ kiểm thử nhiều lớp, threat model, kiểm thử chuyên sâu, pentest định kỳ/theo thay đổi và phê duyệt bảo mật |

Đây là mô hình minh họa. Tổ chức cần định nghĩa tiêu chí phân tầng và bộ kiểm thử tương ứng. Không nên dùng nhãn tầng thay cho đánh giá cụ thể về thay đổi; một thay đổi nhỏ trên chức năng thanh toán vẫn có thể có rủi ro cao.

## 6. Các loại kiểm thử bảo mật thường được đưa vào gate

### Static Application Security Testing (SAST)

SAST phân tích mã nguồn hoặc mã đã biên dịch để tìm mẫu lỗi bảo mật mà không cần ứng dụng chạy. Có thể phát hiện injection, xử lý dữ liệu không an toàn, lỗi xác thực hoặc sử dụng API nguy hiểm. SAST cần cấu hình phù hợp ngôn ngữ, framework và kiến trúc. Kết quả có thể có false positive và không chứng minh được hành vi thực tế của ứng dụng.

### Software Composition Analysis (SCA)

SCA xác định thư viện và thành phần bên thứ ba, đối chiếu phiên bản với lỗ hổng đã biết, giấy phép hoặc chính sách thành phần. Gate cần xem xét khả năng thành phần bị ảnh hưởng, mức độ sử dụng, khả năng khai thác, bản vá hoặc biện pháp giảm thiểu. Không phải mọi dependency có CVE đều có thể khai thác trong ứng dụng, nhưng không nên tự động bỏ qua chỉ vì chưa thấy dấu hiệu khai thác.

### Secret scanning

Secret scanning tìm khóa API, token, mật khẩu, chứng thư hoặc bí mật vô tình xuất hiện trong mã, lịch sử commit, cấu hình và artifact. Nếu phát hiện bí mật thật, cần thu hồi hoặc xoay vòng; chỉ xóa chuỗi khỏi commit mới không làm bí mật cũ mất hiệu lực.

### Dynamic Application Security Testing (DAST)

DAST kiểm tra ứng dụng đang chạy thông qua giao diện hoặc giao thức. Nó có thể phát hiện một số lỗi cấu hình, injection, xác thực và hành vi HTTP không an toàn. Chất lượng phụ thuộc môi trường, phạm vi crawler, tài khoản kiểm thử và khả năng tiếp cận chức năng. DAST không nhìn thấy toàn bộ logic nội bộ và có thể bỏ sót luồng cần đăng nhập hoặc chức năng ít được sử dụng.

### API security testing

Kiểm tra API cần tập trung vào xác thực, phân quyền ở cấp đối tượng và chức năng, kiểm soát tenant, giới hạn tốc độ, kiểm tra đầu vào, xử lý lỗi, lộ dữ liệu và cấu hình giao tiếp. Kiểm tra phải xác minh cả trường hợp truy cập hợp lệ lẫn truy cập vượt quyền, bao gồm thay đổi định danh tài nguyên và vai trò.

### Infrastructure as Code (IaC) và configuration scanning

Kiểm tra template hạ tầng, manifest, policy và cấu hình triển khai để tìm quyền quá rộng, dịch vụ công khai ngoài dự kiến, mã hóa thiếu, lưu trữ không an toàn hoặc cấu hình mạng yếu. Cần đối chiếu kết quả với môi trường thực tế vì cấu hình runtime có thể khác template.

### Container, image và artifact scanning

Kiểm tra image, package hệ điều hành, thư viện, cấu hình container, user chạy tiến trình, capability, secret và provenance. Gate nên yêu cầu artifact được truy vết đến commit/build, dùng nguồn tin cậy và không chứa thành phần bị cấm theo chính sách.

### Fuzz testing

Fuzzing đưa dữ liệu đầu vào đa dạng hoặc bất thường vào parser, giao thức và API để tìm crash, lỗi bộ nhớ hoặc hành vi không mong đợi. Cần xác định phạm vi, giới hạn tài nguyên và cách xử lý lỗi tái hiện được.

### Penetration testing và security review thủ công

Kiểm thử xâm nhập mô phỏng hành vi tấn công trong phạm vi được phê duyệt để xác minh khả năng khai thác và tác động. Rà soát thủ công có thể đánh giá logic nghiệp vụ, luồng quyền, threat model và các tình huống khó tự động hóa. Hai hoạt động này thường phù hợp với hệ thống trọng yếu hoặc thay đổi có rủi ro cao, không nhất thiết chạy toàn bộ ở mọi commit.

### Kiểm thử bảo mật bổ sung

Tùy hệ thống, gate có thể bao gồm kiểm tra cấu hình TLS, xác minh mã hóa, kiểm tra quyền trên cloud, kiểm thử mobile, kiểm thử bảo vệ dữ liệu, kiểm tra logging, kiểm thử phục hồi và xác minh kiểm soát chuỗi cung ứng phần mềm.

## 7. Xác định tiêu chí pass, fail và conditional pass

Gate phải chuyển kết quả kỹ thuật thành tiêu chí ra quyết định rõ ràng. Tiêu chí cần được phê duyệt trước khi kiểm thử để tránh thay đổi ngưỡng nhằm hợp thức hóa một bản phát hành.

### Trạng thái gate tham khảo

| Trạng thái | Điều kiện | Hành động |
|---|---|---|
| Pass | Kiểm thử bắt buộc đã chạy; tiêu chí đạt; không còn finding chặn; bằng chứng đầy đủ | Cho phép chuyển giai đoạn theo quy trình |
| Fail/Blocked | Có finding vượt ngưỡng, kiểm thử bắt buộc thất bại hoặc bằng chứng trọng yếu thiếu | Chặn merge/release; tạo hành động khắc phục |
| Conditional pass | Chỉ còn vấn đề trong giới hạn được phép và có quyết định/điều kiện được phê duyệt | Cho phép có giới hạn, owner, deadline, kiểm soát bù trừ và theo dõi |
| Waived | Một tiêu chí được miễn tạm thời bởi người có thẩm quyền theo quy trình | Ghi căn cứ, phạm vi, thời hạn và điều kiện hết hiệu lực |
| Not run/Unknown | Kiểm thử chưa thực hiện, không có dữ liệu hoặc phạm vi chưa xác minh | Không được coi là pass; cần kiểm thử hoặc quyết định theo chính sách |

“Không có finding” và “không có kết quả kiểm thử” là hai trạng thái khác nhau. Gate cần phân biệt scanner không phát hiện vấn đề với scanner không chạy, chạy sai target hoặc không bao phủ phần thay đổi.

### Tiêu chí chặn tham khảo

Gate có thể chặn khi:

- Phát hiện lỗ hổng Critical hoặc High theo chính sách đã phê duyệt và chưa có biện pháp xử lý được chấp nhận.
- Có secret thật hoặc credential có khả năng còn hiệu lực trong mã, artifact hoặc log.
- Chức năng nhạy cảm có lỗi xác thực/phân quyền cho phép truy cập trái phép.
- Thành phần có lỗ hổng đã biết và có khả năng khai thác phù hợp với bối cảnh hệ thống.
- Cấu hình tạo ra phơi nhiễm không được phép, chẳng hạn kho dữ liệu nhạy cảm công khai.
- Thiếu kiểm thử bắt buộc đối với thay đổi có rủi ro cao.
- Finding trước đó được yêu cầu khắc phục trước release nhưng chưa được xác minh.
- Không có người sở hữu hoặc quyết định cho rủi ro vượt ngưỡng.

Tiêu chí cụ thể cần xét mức nghiêm trọng, khả năng khai thác, phơi nhiễm, quyền cần có, tác động, biện pháp giảm thiểu và yêu cầu tổ chức. Không nên chỉ dùng một điểm CVSS làm quyết định tự động trong mọi tình huống.

## 8. Phân loại và ưu tiên finding

Kết quả kiểm thử cần được chuyển thành finding có thể quản lý. Một finding nên chứa:

- Mã định danh và tiêu đề ngắn.
- Thành phần, phiên bản, commit hoặc artifact bị ảnh hưởng.
- Mô tả điều kiện và cách tái hiện trong phạm vi an toàn.
- Loại điểm yếu và nguồn phát hiện.
- Mức nghiêm trọng, khả năng khai thác và tác động.
- Phạm vi ảnh hưởng và dữ liệu/chức năng liên quan.
- Bằng chứng, log hoặc tham chiếu kết quả scan.
- Người sở hữu, thời hạn và trạng thái xử lý.
- Biện pháp khắc phục hoặc giảm thiểu tạm thời.
- Kết quả retest và quyết định đóng.

### Không chỉ dựa vào điểm kỹ thuật

Mức ưu tiên nên kết hợp:

- Mức nghiêm trọng của điểm yếu.
- Có khai thác thực tế hoặc bằng chứng khai thác hay không.
- Ứng dụng có phơi nhiễm Internet hoặc đối tác không.
- Có cần quyền đặc biệt hoặc tương tác người dùng không.
- Dữ liệu và quy trình bị ảnh hưởng có trọng yếu không.
- Có biện pháp giảm thiểu hoặc lớp bảo vệ độc lập không.
- Thời gian tồn tại, phạm vi và khả năng lan rộng.
- Nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu nội bộ.

Ví dụ, một lỗ hổng có điểm số cao trong thư viện không được sử dụng ở đường chạy sản xuất có thể cần đánh giá khác với lỗi phân quyền có điểm số thấp hơn nhưng cho phép người dùng đọc dữ liệu khách hàng khác. Lý do ưu tiên phải được ghi lại và có thể xem xét lại khi bối cảnh thay đổi.

## 9. Quản lý false positive và finding trùng lặp

Scanner có thể báo finding không áp dụng, trùng lặp hoặc đã được kiểm soát bởi cấu hình cụ thể. Việc loại bỏ finding cần có quy trình, không được tùy tiện tắt rule để làm xanh gate.

Một quyết định false positive nên ghi:

- Mã finding và rule/scanner tạo ra.
- Phiên bản mã, artifact và phạm vi đã xác minh.
- Lý do kỹ thuật chứng minh điều kiện khai thác không tồn tại hoặc finding không áp dụng.
- Bằng chứng kiểm tra và người xác nhận.
- Ngày xem xét lại nếu điều kiện có thể thay đổi.

Nếu finding được miễn vì chấp nhận rủi ro, trạng thái đó phải là waiver/risk acceptance, không gắn nhãn false positive. Finding trùng lặp có thể được liên kết về một hồ sơ gốc, nhưng cần bảo đảm mọi thành phần bị ảnh hưởng đều được theo dõi.

## 10. Quy trình xử lý finding trước gate

Khi phát hiện vấn đề, nhóm nên:

1. Xác nhận finding có thể tái hiện và đúng phạm vi.
2. Xác định commit, package, artifact và môi trường bị ảnh hưởng.
3. Đánh giá mức độ, khả năng khai thác và tác động.
4. Giao owner và thời hạn theo mức ưu tiên.
5. Chọn biện pháp sửa lỗi hoặc giảm thiểu tạm thời.
6. Cập nhật mã nguồn/cấu hình và chạy lại kiểm thử liên quan.
7. Kiểm tra regression để bảo đảm sửa lỗi không tạo lỗi mới.
8. Lưu bằng chứng retest và cập nhật trạng thái finding.
9. Đóng finding khi tiêu chí được đáp ứng hoặc trình waiver đúng thẩm quyền.

Finding không nên được đóng chỉ vì ticket đã chuyển sang Done. Cần bằng chứng rằng lỗi đã được sửa trong phiên bản sẽ phát hành và kiểm tra lại cho kết quả phù hợp.

## 11. Waiver và risk acceptance tại security gate

Có trường hợp tổ chức chưa thể sửa finding trước thời điểm phát hành, ví dụ phụ thuộc nhà cung cấp, thay đổi lớn hoặc hệ thống cũ. Gate có thể hỗ trợ ngoại lệ có kiểm soát nếu chính sách cho phép và người có thẩm quyền chấp nhận rủi ro.

Waiver không xóa finding và không biến phần mềm thành an toàn hơn. Nó ghi nhận quyết định tạm thời tiếp tục trong một phạm vi và điều kiện nhất định.

### Hồ sơ waiver cần có

- Finding và phiên bản bị ảnh hưởng.
- Mô tả lỗ hổng, mức độ và tác động tiềm tàng.
- Lý do chưa thể khắc phục trước release.
- Phạm vi chấp nhận và hệ thống/người dùng chịu ảnh hưởng.
- Biện pháp bù trừ và cách giám sát.
- Người sở hữu rủi ro và người phê duyệt đúng thẩm quyền.
- Ngày hết hạn, thời hạn khắc phục và tiêu chí đóng.
- Điều kiện làm waiver mất hiệu lực, chẳng hạn thay đổi phạm vi hoặc xuất hiện khai thác mới.
- Bằng chứng và lịch sử quyết định.

### Ranh giới của waiver

Không dùng waiver để bỏ qua nghĩa vụ pháp luật hoặc hợp đồng mà tổ chức không có quyền miễn trừ. Không chấp nhận rủi ro vượt thẩm quyền. Không gia hạn tự động. Khi phát hiện khai thác thực tế, thay đổi tác động hoặc biện pháp bù trừ thất bại, cần đánh giá lại và có thể dừng phát hành hoặc cô lập tính năng.

### Ví dụ waiver có điều kiện

Một ứng dụng nội bộ có finding mức trung bình trong thư viện giao diện; phiên bản đã sửa chưa tương thích với một thành phần khác và cần thêm thời gian kiểm thử. Tổ chức đánh giá rằng thành phần không xử lý dữ liệu nhạy cảm, đường khai thác bị giới hạn bởi cấu hình và có biện pháp giám sát. Người sở hữu rủi ro cùng cấp phê duyệt có thẩm quyền có thể cho phép phát hành có thời hạn, giới hạn phạm vi và yêu cầu cập nhật phiên bản trước ngày đã định. Gate ghi conditional pass/waived theo quy tắc nội bộ, không xóa finding khỏi hồ sơ.

## 12. Bằng chứng bắt buộc cho một quyết định gate

Một quyết định gate cần có đủ bằng chứng để người khác có thể tái dựng kết quả và hiểu vì sao thay đổi được cho phép hoặc bị chặn.

| Nhóm bằng chứng | Nội dung gợi ý |
|---|---|
| Định danh thay đổi | Repository, commit, pull request, build ID, artifact digest và phiên bản |
| Phạm vi kiểm thử | Ứng dụng, module, API, môi trường, loại dữ liệu và chức năng được kiểm tra |
| Công cụ và cấu hình | Tên/phiên bản scanner, rule set, cấu hình, thời điểm và trạng thái thực thi |
| Kết quả | Report, finding, mức độ, false positive đã xác minh và vùng chưa kiểm tra |
| Xử lý | Ticket, owner, deadline, patch, retest và trạng thái đóng |
| Rủi ro được chấp nhận | Waiver, biện pháp bù trừ, người phê duyệt, thời hạn và điều kiện |
| Quyết định gate | Pass/fail/conditional/waived, người quyết định và thời điểm |
| Release linkage | Bản dựng được phê duyệt, môi trường triển khai và lịch sử triển khai |

Bằng chứng cần được bảo vệ khỏi sửa đổi trái phép, có quyền truy cập phù hợp và lưu theo chính sách. Không nên lưu secret, dữ liệu cá nhân thật hoặc thông tin nhạy cảm không cần thiết trong báo cáo scan. Khi cần chia sẻ bằng chứng, phải che dữ liệu nhạy cảm và tuân thủ quy tắc phân loại thông tin.

## 13. Tích hợp gate vào CI/CD

CI/CD có thể tự động thực thi một số tiêu chí ngay khi có commit, pull request, build hoặc yêu cầu phát hành. Thiết kế pipeline cần cân bằng tốc độ phản hồi với độ bao phủ và độ tin cậy.

### Vị trí tích hợp

- **Commit/pre-commit:** kiểm tra secret và một số quy tắc mã nhanh.
- **Pull request:** SAST, SCA, kiểm tra IaC, policy và review bắt buộc.
- **Build:** quét dependency, container image, artifact và SBOM.
- **Deploy to test/staging:** DAST, API test và kiểm thử cấu hình trong môi trường đại diện.
- **Release approval:** tổng hợp finding, waiver, kiểm thử thủ công và quyết định có thẩm quyền.
- **Production monitoring:** theo dõi lỗ hổng mới, cấu hình lệch và sự kiện bảo mật sau phát hành.

### Thiết kế pipeline an toàn

- Chạy scanner với phiên bản và rule set được quản lý.
- Bảo vệ token, credential và quyền truy cập pipeline.
- Tách quyền sửa mã, phê duyệt và triển khai theo mức rủi ro.
- Gắn kết quả với commit và artifact bất biến.
- Ngăn dùng artifact khác với artifact đã được kiểm tra.
- Xử lý timeout, scanner lỗi và kết quả thiếu dữ liệu theo trạng thái rõ ràng.
- Có cơ chế baseline cho finding cũ nhưng không che finding mới.
- Quản lý rule suppression, ngoại lệ và thay đổi cấu hình scanner.
- Lưu log và kết quả để truy vết.

### Không đồng nhất lỗi công cụ với pass

Nếu scanner không khởi chạy, mất kết nối, không phân tích được module hoặc chỉ quét một phần target, pipeline phải thể hiện “not run”, “incomplete” hoặc “unknown”. Không được chuyển thành pass chỉ vì không có finding trong output. Chính sách cần xác định khi nào lỗi công cụ làm chặn gate và khi nào có thể dùng thủ tục thay thế được phê duyệt.

## 14. Quản lý baseline và nợ bảo mật

Ở hệ thống cũ, có thể tồn tại finding từ trước khi gate được áp dụng. Nếu chặn toàn bộ phát triển ngay lập tức, tổ chức có thể tạo động lực tắt công cụ. Baseline giúp ghi nhận trạng thái hiện có, nhưng cần quản lý để không làm giảm yêu cầu đối với thay đổi mới.

Một cách áp dụng:

- Chụp baseline theo phiên bản, phạm vi và ngày cụ thể.
- Không cho phép finding mới vượt tiêu chí chặn.
- Không làm tăng mức độ hoặc phạm vi của finding cũ mà không đánh giá.
- Giao owner và thời hạn xử lý nợ bảo mật theo mức độ.
- Tách finding cũ khỏi finding mới trong báo cáo.
- Xem xét lại baseline khi thay đổi kiến trúc, mức phơi nhiễm hoặc xuất hiện khai thác mới.
- Chỉ đóng finding khi có retest hoặc bằng chứng giảm thiểu được chấp nhận.

Baseline không phải giấy phép giữ vô thời hạn lỗ hổng nghiêm trọng. Rủi ro tồn đọng cần được báo cáo và chấp nhận theo đúng thẩm quyền.

## 15. Vai trò và trách nhiệm

Gate cần có chủ sở hữu quy trình và ma trận trách nhiệm rõ ràng.

| Vai trò | Trách nhiệm |
|---|---|
| Product owner/business owner | Xác định mức trọng yếu, tác động kinh doanh và ưu tiên phát hành |
| Engineering/development | Sửa mã, xử lý finding, cung cấp thông tin thay đổi và bằng chứng khắc phục |
| Application security/AppSec | Xây tiêu chí, hướng dẫn kiểm thử, triage finding và tư vấn rủi ro |
| QA/test engineering | Tổ chức kiểm thử, quản lý test evidence và regression |
| DevOps/platform | Duy trì pipeline, bảo vệ build/deploy và cấu hình môi trường |
| Security governance/GRC | Quản lý chính sách gate, ngoại lệ, hồ sơ và báo cáo rủi ro |
| Risk owner | Đánh giá residual risk và đề xuất chấp nhận trong thẩm quyền |
| Release manager/change authority | Điều phối quyết định phát hành theo quy trình và điều kiện đã phê duyệt |
| Cấp có thẩm quyền | Phê duyệt waiver hoặc risk acceptance theo mức độ và khẩu vị |
| Internal audit | Đánh giá độc lập thiết kế và vận hành quy trình gate; không vận hành gate thay nhóm quản lý |

Không nên để cùng một người tự tạo finding, tự phân loại, tự miễn finding và tự phê duyệt phát hành đối với hệ thống trọng yếu mà không có kiểm tra độc lập. Mức phân tách cần phù hợp quy mô tổ chức và rủi ro.

## 16. Ma trận quyết định gate tham khảo

Tổ chức có thể dùng ma trận để xác định hành động theo kết quả kiểm thử. Các ngưỡng phải được tùy chỉnh và phê duyệt theo chính sách.

| Kết quả kiểm thử | Finding còn mở | Bằng chứng | Quyết định gợi ý |
|---|---|---|---|
| Tất cả kiểm thử bắt buộc hoàn tất, đạt tiêu chí | Không có finding chặn | Đầy đủ và liên kết đúng build | Pass |
| Kiểm thử hoàn tất | Có finding trong ngưỡng cho phép, owner và deadline rõ | Có đánh giá và phê duyệt nếu cần | Conditional pass |
| Kiểm thử hoàn tất | Có finding vượt ngưỡng hoặc thiếu kiểm soát trọng yếu | Có bằng chứng xác nhận | Fail/Blocked |
| Một kiểm thử bắt buộc không chạy hoặc phạm vi thiếu | Chưa thể kết luận | Không đủ bằng chứng | Not run/Unknown; xử lý theo quy tắc gate |
| Finding được chứng minh không áp dụng | Không còn vấn đề thực tế trong phạm vi đã xác minh | Có bằng chứng false-positive review | Đóng finding theo quy trình; gate đánh giá lại |
| Finding chưa xử lý nhưng có waiver hợp lệ | Rủi ro được chấp nhận có giới hạn | Có owner, approver, expiry và biện pháp bù trừ | Waived/Conditional theo chính sách |

Ma trận chỉ là cơ chế hỗ trợ. Người ra quyết định cần xem xét bối cảnh hệ thống, nghĩa vụ, mức độ rủi ro và tính đầy đủ của bằng chứng, không chỉ nhìn trạng thái màu trên dashboard.

## 17. Quy trình vận hành security testing gate

Một quy trình điển hình gồm các bước:

### Bước 1: Đăng ký thay đổi và phân loại rủi ro

Xác định ứng dụng, chủ sở hữu, dữ liệu, mức phơi nhiễm, chức năng nhạy cảm và loại thay đổi. Chọn mức gate tương ứng.

### Bước 2: Xác định yêu cầu và bộ kiểm thử

Chọn kiểm thử tự động và thủ công cần thực hiện, phạm vi, môi trường, tiêu chí pass/fail và bằng chứng cần lưu.

### Bước 3: Thực hiện kiểm thử

Chạy công cụ trong pipeline hoặc môi trường kiểm thử. Ghi nhận phiên bản công cụ, cấu hình, commit, build và trạng thái thực thi.

### Bước 4: Triage kết quả

Xác minh finding, loại bỏ trùng lặp, phân loại mức độ, đánh giá tác động và giao owner.

### Bước 5: Khắc phục hoặc đề xuất waiver

Nhóm phát triển sửa lỗi và chạy lại kiểm thử. Nếu chưa thể khắc phục, lập hồ sơ waiver và trình người có thẩm quyền.

### Bước 6: Xác minh bằng chứng

Kiểm tra finding đã đóng, retest đạt, phạm vi đủ và waiver còn hiệu lực. Xác nhận artifact được phát hành là artifact đã được kiểm thử.

### Bước 7: Ra quyết định gate

Ghi pass, fail, conditional pass, waived hoặc not run/unknown. Nêu người quyết định, căn cứ, điều kiện và thời điểm.

### Bước 8: Theo dõi sau quyết định

Theo dõi deadline, waiver, finding còn mở, thay đổi môi trường và tín hiệu mới. Nếu điều kiện thay đổi, mở lại đánh giá hoặc dừng triển khai theo quy trình.

```mermaid
flowchart TD
    A[Đăng ký thay đổi] --> B[Phân loại rủi ro và chọn gate]
    B --> C[Chọn bộ kiểm thử và tiêu chí]
    C --> D[Chạy kiểm thử và thu thập bằng chứng]
    D --> E[Triage và ưu tiên finding]
    E --> F{Finding vượt ngưỡng?}
    F -->|Có| G[Khắc phục và retest]
    G --> E
    F -->|Chưa| H{Còn finding cần chấp nhận?}
    H -->|Có| I[Trình waiver/risk acceptance]
    H -->|Không| J[Xác minh bằng chứng và artifact]
    I --> J
    J --> K{Đủ điều kiện gate?}
    K -->|Không| L[Blocked/Not run]
    K -->|Có| M[Pass/Conditional/Waived theo chính sách]
    M --> N[Theo dõi sau quyết định và release]
```

## 18. Ví dụ thực hành: thay đổi API xử lý dữ liệu khách hàng

Một nhóm phát triển bổ sung API cho phép nhân viên tra cứu hồ sơ khách hàng. API sử dụng token, có endpoint tìm kiếm và trả về một số trường dữ liệu cá nhân. Thay đổi được xếp vào tầng rủi ro nâng cao do xử lý dữ liệu khách hàng và có thể được truy cập từ mạng đối tác.

### Yêu cầu kiểm thử

- SAST cho mã xử lý đầu vào, xác thực và phân quyền.
- SCA cho thư viện API và dependency.
- Secret scanning cho repository và artifact.
- API security testing cho xác thực, phân quyền ở cấp đối tượng, giới hạn truy vấn và lộ dữ liệu.
- DAST trên môi trường staging với tài khoản và dữ liệu kiểm thử phù hợp.
- Review thủ công cho logic truy cập dữ liệu và threat model.

### Finding minh họa

Kiểm thử phát hiện endpoint chỉ xác thực token nhưng không xác minh người dùng có quyền truy cập hồ sơ được yêu cầu. Người dùng có thể thay đổi định danh trong request để truy vấn hồ sơ khác. Finding được ưu tiên cao vì liên quan đến truy cập trái phép dữ liệu khách hàng.

### Quyết định gate

Gate ở trạng thái Blocked. Nhóm phát triển bổ sung kiểm tra quyền ở cấp đối tượng phía máy chủ, thêm test âm tính cho nhiều vai trò và chạy lại API test. Sau khi retest xác nhận tài khoản không có quyền bị từ chối, finding được đóng bằng bằng chứng gắn với commit và build ứng viên. Gate được đánh giá lại trước khi release.

Ví dụ cho thấy một pipeline có thể không có lỗi SAST nghiêm trọng nhưng gate vẫn phải chặn nếu kiểm thử hành vi phát hiện lỗi phân quyền có tác động lớn.

## 19. Ví dụ thực hành: thư viện có lỗ hổng và waiver

Một dịch vụ nội bộ sử dụng thư viện bên thứ ba có lỗ hổng đã biết. Scanner SCA phát hiện phiên bản nằm trong dải bị ảnh hưởng. Nhóm xác minh chức năng dễ bị ảnh hưởng không được gọi trong cấu hình hiện tại, nhưng thư viện vẫn nằm trong artifact và có thể được kích hoạt nếu cấu hình thay đổi.

Nhóm đánh giá phiên bản, khả năng khai thác, mức phơi nhiễm, đường gọi, quyền cần có và phương án nâng cấp. Nếu chưa thể nâng cấp trước release, nhóm có thể đề xuất biện pháp giảm thiểu như vô hiệu hóa module liên quan, giới hạn truy cập và giám sát. Chủ sở hữu rủi ro trình cấp có thẩm quyền xem xét waiver có thời hạn.

Waiver cần ghi rõ build, phiên bản thư viện, phạm vi, bằng chứng đánh giá, biện pháp bù trừ, owner, approver, hạn khắc phục và điều kiện hết hiệu lực. Nếu phiên bản mới được phát hành, cấu hình thay đổi hoặc có khai thác thực tế, đánh giá phải được mở lại. Gate không được xóa finding chỉ vì waiver đã được phê duyệt.

## 20. Chỉ số theo dõi hiệu quả gate

Chỉ số cần phản ánh khả năng phát hiện, xử lý và ngăn rủi ro đi qua gate, thay vì chỉ đo số lần scanner chạy.

| Chỉ số | Ý nghĩa | Lưu ý diễn giải |
|---|---|---|
| Tỷ lệ thay đổi thuộc phạm vi có gate | Mức độ bao phủ | Mẫu số cần xác định từ danh mục ứng dụng/thay đổi |
| Tỷ lệ kiểm thử bắt buộc hoàn tất | Mức độ thực thi | Phân biệt hoàn tất với chạy lỗi hoặc thiếu target |
| Số finding theo mức độ và tuổi | Quy mô nợ bảo mật | Phân tích theo ứng dụng, owner và thời gian tồn tại |
| Thời gian trung vị từ phát hiện đến khắc phục | Tốc độ xử lý | Phân tích riêng theo mức độ và loại finding |
| Tỷ lệ finding tái xuất hiện | Chất lượng sửa lỗi và phòng ngừa | Xác định nguyên nhân và thành phần tái diễn |
| Tỷ lệ gate bị block | Khả năng phát hiện vấn đề trước release | Tăng có thể do kiểm soát tốt hơn hoặc chất lượng thay đổi giảm; cần phân tích |
| Tỷ lệ waiver còn hiệu lực/quá hạn | Mức độ phụ thuộc vào ngoại lệ | Theo dõi owner, deadline và điều kiện hết hiệu lực |
| Tỷ lệ false positive được xác minh | Chất lượng triage và rule | Không khuyến khích tăng tỷ lệ loại bỏ để làm đẹp báo cáo |
| Tỷ lệ finding được retest trước khi đóng | Chất lượng xác minh khắc phục | Xác định ngoại lệ và lý do không retest |
| Sự cố sau phát hành liên quan lỗi đã có dấu hiệu trước gate | Hiệu quả tổng thể của gate | Phân tích nguyên nhân, phạm vi test và tiêu chí đã dùng |

Mỗi chỉ số cần định nghĩa, nguồn dữ liệu, owner, tần suất và ngưỡng hành động. Không nên dùng một KPI đơn lẻ để đánh giá chất lượng bảo mật. Ví dụ, tỷ lệ gate pass cao có thể phản ánh chất lượng tốt hoặc tiêu chí quá dễ; cần kết hợp với sự cố, finding tái diễn và kết quả kiểm thử độc lập.

## 21. Quản trị thay đổi tiêu chí và công cụ gate

Tiêu chí gate, rule scanner và danh sách kiểm thử cần được quản lý như một phần của hệ thống quản trị. Thay đổi tiêu chí có thể ảnh hưởng đến nhiều sản phẩm và quyết định phát hành.

Tổ chức nên:

- Có chủ sở hữu cho policy, rule set và cấu hình gate.
- Đánh giá tác động trước khi thay đổi ngưỡng hoặc tắt một rule.
- Kiểm thử rule mới trên phạm vi đại diện trước khi áp dụng rộng.
- Lưu phiên bản tiêu chí và ngày hiệu lực.
- Thông báo thay đổi cho nhóm phát triển, QA, vận hành và risk owner.
- Rà soát false positive và false negative theo xu hướng.
- Theo dõi công cụ hết hỗ trợ, scanner lỗi hoặc nguồn dữ liệu không còn cập nhật.
- Có cơ chế rollback an toàn nếu thay đổi gate gây lỗi ngoài dự kiến.

Việc tắt scanner hoặc giảm mức nghiêm trọng để vượt gate cần được kiểm soát như một thay đổi có rủi ro, có phê duyệt và bằng chứng. Không nên để từng nhóm tự điều chỉnh tiêu chí trên pipeline sản xuất.

## 22. Kiểm thử khẩn cấp và thay đổi ngoài quy trình chuẩn

Trong một số trường hợp, tổ chức cần phát hành bản sửa lỗi khẩn cấp để khắc phục sự cố hoặc lỗ hổng đang bị khai thác. Quy trình khẩn cấp có thể rút ngắn một số bước nhưng không loại bỏ trách nhiệm quản trị rủi ro.

Quy trình cần xác định:

- Điều kiện được coi là khẩn cấp và người có quyền kích hoạt.
- Bộ kiểm thử tối thiểu không được bỏ qua, chẳng hạn kiểm tra thay đổi, secret và test bảo mật liên quan.
- Người phê duyệt và cách ghi nhận quyết định ngoài giờ.
- Phạm vi triển khai và phương án rollback.
- Giám sát tăng cường sau phát hành.
- Hạn hoàn tất kiểm thử còn thiếu và rà soát sau triển khai.
- Điều kiện dừng hoặc thu hồi nếu phát sinh rủi ro mới.

Quy trình khẩn cấp phải có hồ sơ riêng và được rà soát sau sự kiện. Không nên biến ngoại lệ khẩn cấp thành con đường phát hành thường xuyên.

## 23. Những sai lầm thường gặp

- **Chỉ chạy scanner trước release:** bỏ lỡ cơ hội phát hiện vấn đề trong yêu cầu, thiết kế và phát triển.
- **Coi pipeline xanh là an toàn:** scanner có thể thiếu phạm vi, rule hoặc dữ liệu; cần xem kết quả và trạng thái thực thi.
- **Dùng cùng bộ kiểm thử cho mọi ứng dụng:** không phản ánh khác biệt về dữ liệu, quyền, phơi nhiễm và tác động.
- **Chỉ dựa vào CVSS:** bỏ qua khả năng khai thác, bối cảnh triển khai và tác động kinh doanh.
- **Không phân biệt not run với pass:** tạo cảm giác kiểm soát giả.
- **Đóng finding không retest:** không chứng minh bản phát hành đã sửa lỗi.
- **Xóa finding sau khi waiver:** làm mất lịch sử rủi ro và điều kiện chấp nhận.
- **Waiver không có thời hạn:** khiến ngoại lệ trở thành trạng thái mặc định.
- **Không gắn kết quả với artifact:** có thể phát hành một build khác với build đã được kiểm thử.
- **Tắt rule để giảm lỗi:** làm suy giảm kiểm soát mà không có đánh giá tác động.
- **Không quản lý finding cũ:** baseline có thể che lấp lỗ hổng mới hoặc nghiêm trọng.
- **Không theo dõi sau release:** bỏ qua lỗ hổng mới, thay đổi cấu hình và rủi ro runtime.

## 24. Cách áp dụng security testing gate trong thực tế

Khi thiết lập gate cho một sản phẩm hoặc hệ thống, nhóm có thể triển khai theo trình tự:

1. **Xác định owner và phạm vi:** chọn ứng dụng, dịch vụ, repository, artifact và người chịu trách nhiệm.
2. **Phân loại rủi ro:** xem dữ liệu, quyền, bề mặt tấn công, tác động và thay đổi.
3. **Chọn gate theo giai đoạn:** xác định điểm kiểm soát trong yêu cầu, thiết kế, code, build, test, release và vận hành.
4. **Chọn bộ kiểm thử:** xác định SAST, SCA, secret, DAST, API, IaC, container, fuzzing, pentest và review thủ công cần thiết.
5. **Định nghĩa tiêu chí:** nêu pass/fail, finding chặn, yêu cầu bằng chứng, cách xử lý false positive và điều kiện not run.
6. **Tích hợp CI/CD:** gắn kết quả với commit/build, bảo vệ pipeline và xử lý lỗi công cụ rõ ràng.
7. **Thiết lập quy trình finding:** phân loại, owner, deadline, remediation, retest và đóng.
8. **Thiết lập waiver:** yêu cầu căn cứ, approver, thời hạn, biện pháp bù trừ và điều kiện hết hiệu lực.
9. **Ghi quyết định gate:** lưu trạng thái, bằng chứng, artifact và người quyết định.
10. **Theo dõi và cải tiến:** xem KPI, sự cố sau release, finding tái diễn và thay đổi môi trường để điều chỉnh gate.

### Danh sách tự kiểm tra

- [ ] Ứng dụng và thay đổi đã được phân loại theo mức rủi ro.
- [ ] Gate có tiêu chí pass/fail được phê duyệt và dễ hiểu.
- [ ] Bộ kiểm thử phù hợp với kiến trúc, dữ liệu và bề mặt tấn công.
- [ ] Trạng thái scanner lỗi, thiếu phạm vi và not run được phân biệt với pass.
- [ ] Finding có mức độ, owner, deadline và bằng chứng.
- [ ] Finding chặn được khắc phục và retest trên artifact phát hành.
- [ ] False positive có căn cứ và người xác minh.
- [ ] Waiver có thẩm quyền, thời hạn, biện pháp bù trừ và điều kiện hết hiệu lực.
- [ ] Kết quả gate liên kết đúng commit, build và release.
- [ ] Có giám sát sau phát hành và quy trình đánh giá lại khi thay đổi.

Security testing gate giúp tổ chức đưa kiểm thử bảo mật vào quyết định phát triển và phát hành một cách có kỷ luật. Khi mức gate dựa trên rủi ro, tiêu chí rõ ràng, công cụ được tích hợp đúng, finding được xử lý và quyết định ngoại lệ có thể truy vết, tổ chức có thể giảm khả năng đưa lỗ hổng nghiêm trọng vào sản xuất mà vẫn duy trì tốc độ phát triển phù hợp. Gate là một phần của Secure SDLC; hiệu quả lâu dài còn phụ thuộc vào giám sát, quản lý lỗ hổng và cải tiến liên tục sau phát hành.
