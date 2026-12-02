# OWASP ASVS architecture: kiến trúc tiêu chuẩn xác minh an toàn ứng dụng

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích mục đích của OWASP Application Security Verification Standard (ASVS) và vai trò của tiêu chuẩn trong kiến trúc an toàn ứng dụng.
- Phân biệt ASVS với OWASP Top 10, Web Security Testing Guide và các khung quản trị bảo mật khác.
- Hiểu cấu trúc yêu cầu, mức xác minh, phạm vi áp dụng, bằng chứng và phiên bản của ASVS.
- Chọn mức xác minh phù hợp với rủi ro, dữ liệu, exposure và tác động nghiệp vụ.
- Ánh xạ yêu cầu ASVS vào kiến trúc, trust boundary, thành phần, luồng dữ liệu và quy trình phát triển.
- Xây dựng requirement profile, verification plan và traceability matrix có thể kiểm tra được.
- Kết hợp kiểm thử tự động, review thủ công và kiểm chứng vận hành để đánh giá mức đáp ứng.
- Quản lý ngoại lệ, thay đổi phiên bản và bằng chứng nghiệm thu theo vòng đời sản phẩm.

## 2. OWASP ASVS là gì?

**OWASP Application Security Verification Standard (ASVS)** là một bộ yêu cầu có cấu trúc để xác minh các kiểm soát bảo mật của ứng dụng. Tiêu chuẩn giúp đội phát triển, kiến trúc sư, kiểm thử viên và bên đánh giá thống nhất điều gì cần được bảo vệ, cách xác minh và bằng chứng nào chứng minh yêu cầu đã được đáp ứng.

ASVS cung cấp một ngôn ngữ chung cho các yêu cầu bảo mật có thể kiểm chứng. Thay vì chỉ nói ứng dụng cần an toàn, đội dự án có thể xác định yêu cầu cụ thể về xác thực, quản lý phiên, kiểm soát truy cập, xử lý đầu vào, bảo vệ dữ liệu, giao tiếp, cấu hình và các lĩnh vực liên quan.

ASVS có thể được dùng để:

- Xác định yêu cầu bảo mật ngay từ giai đoạn thiết kế.
- Đưa kiểm soát vào kiến trúc và tiêu chí chấp nhận.
- Hướng dẫn review code, cấu hình và kiểm thử.
- Đánh giá một ứng dụng hiện có theo mức đảm bảo đã chọn.
- Tạo điều kiện trao đổi giữa đội sản phẩm, bảo mật, vận hành và đối tác.
- Theo dõi khoảng trống và kế hoạch khắc phục qua các phiên bản.

ASVS là tiêu chuẩn xác minh yêu cầu bảo mật ứng dụng. Nó không tự tạo ra một kiến trúc hoàn chỉnh, không thay thế threat modeling và cũng không thay thế việc hiểu bối cảnh nghiệp vụ. Đội dự án cần dùng các yêu cầu của tiêu chuẩn để đưa ra quyết định thiết kế phù hợp với rủi ro thực tế.

### 2.1. ASVS và kiến trúc an toàn ứng dụng

Kiến trúc an toàn mô tả cách hệ thống được chia thành thành phần, ranh giới tin cậy, luồng dữ liệu, danh tính, quyền và cơ chế bảo vệ. ASVS cung cấp tập yêu cầu để kiểm tra các cơ chế đó có được thiết kế và triển khai đúng hay không.

Ví dụ, kiến trúc có thể mô tả:

- Người dùng xác thực qua identity provider.
- API gateway xác minh token và chuyển yêu cầu tới service.
- Service kiểm tra quyền trên từng đối tượng.
- Database chỉ nhận kết nối từ workload được phép.
- Audit service ghi lại các hành động nhạy cảm.
- Secret được cấp qua secret manager.

ASVS giúp chuyển các quyết định này thành câu hỏi xác minh có thể kiểm tra: token được xác minh như thế nào, session được bảo vệ ra sao, quyền được áp dụng ở lớp nào, dữ liệu nhạy cảm được bảo vệ khi lưu và truyền như thế nào, và hành động đặc quyền có được ghi nhận hay không.

### 2.2. ASVS không phải danh sách lỗi phổ biến

Một danh sách lỗi phổ biến thường giúp nhận diện nhóm vấn đề hoặc xu hướng. ASVS đi sâu hơn bằng cách cung cấp các yêu cầu để xác minh biện pháp bảo vệ.

| Công cụ hoặc khung | Mục đích chính | Cách dùng cùng ASVS |
|---|---|---|
| OWASP Top 10 | Truyền thông về các nhóm rủi ro ứng dụng phổ biến | Dùng để nâng cao nhận thức và định hướng threat discovery |
| OWASP ASVS | Xác định yêu cầu bảo mật có thể xác minh | Dùng làm baseline yêu cầu và tiêu chí đánh giá |
| OWASP Web Security Testing Guide | Hướng dẫn phương pháp kiểm thử ứng dụng web | Dùng làm tài liệu tham khảo cho cách kiểm tra |
| Threat modeling | Xác định tài sản, mối đe dọa, trust boundary và đường tấn công | Dùng để chọn yêu cầu và ưu tiên kiểm soát |
| Secure SDLC | Tích hợp bảo mật trong vòng đời phát triển | Dùng để phân công thời điểm thực hiện yêu cầu ASVS |
| Security architecture review | Đánh giá quyết định và cấu trúc kiến trúc | Dùng để kiểm tra khả năng đáp ứng yêu cầu trước khi triển khai |

Không nên coi việc hoàn thành một checklist ASVS là bằng chứng duy nhất rằng ứng dụng không có lỗ hổng. Một ứng dụng có thể đáp ứng nhiều yêu cầu nhưng vẫn có lỗi nghiệp vụ riêng hoặc cấu hình triển khai chưa được kiểm tra.

## 3. Kiến trúc cấu trúc của ASVS

Khi tổ chức áp dụng ASVS, cần hiểu các lớp thông tin liên quan và cách chúng kết hợp.

### 3.1. Phiên bản tiêu chuẩn

Mỗi bộ yêu cầu thuộc một phiên bản cụ thể. Phiên bản xác định nội dung, cách tổ chức và định danh yêu cầu. Khi đánh giá, phải ghi rõ phiên bản được dùng để tránh việc người đánh giá và đội phát triển hiểu các mã yêu cầu khác nhau.

Một hồ sơ đánh giá nên ghi:

- Tên tiêu chuẩn và phiên bản.
- Ngày hoặc thời điểm chốt baseline.
- Nguồn tài liệu chính thức.
- Phạm vi ứng dụng và môi trường.
- Mức xác minh được chọn.
- Các profile hoặc yêu cầu bổ sung của tổ chức.
- Cách xử lý yêu cầu không áp dụng.

Không dùng số thứ tự yêu cầu từ một phiên bản cũ như thể chúng luôn giữ nguyên trong phiên bản mới. Khi nâng cấp tiêu chuẩn, cần đối chiếu nội dung và ý nghĩa yêu cầu thay vì chỉ so sánh mã.

### 3.2. Nhóm yêu cầu và mã định danh

ASVS tổ chức yêu cầu theo các lĩnh vực bảo mật. Mỗi yêu cầu có định danh trong phiên bản tương ứng, giúp liên kết giữa tài liệu, thiết kế, test case và báo cáo.

Trong thực tế, một yêu cầu có thể liên quan tới nhiều thành phần. Ví dụ, yêu cầu về kiểm soát truy cập có thể ảnh hưởng tới API gateway, service, repository layer và giao diện quản trị.

Khi lưu định danh, cần giữ cả:

- Phiên bản ASVS.
- Mã yêu cầu.
- Nội dung yêu cầu theo phiên bản.
- Mức xác minh áp dụng.
- Thành phần hoặc luồng liên quan.
- Phương pháp kiểm tra và bằng chứng.

### 3.3. Requirement là đơn vị có thể xác minh

Một yêu cầu ASVS cần được diễn giải thành một điều kiện có thể đánh giá. Người thực hiện cần biết:

- Hệ thống hoặc thành phần nào nằm trong phạm vi.
- Điều kiện nào phải đúng.
- Hành vi mong đợi là gì.
- Bằng chứng nào chứng minh điều kiện được đáp ứng.
- Cách xử lý nếu yêu cầu không áp dụng hoặc chưa đạt.

Không biến yêu cầu thành câu khẳng định chung như “đã bảo mật” hoặc “đã dùng mã hóa”. Cần chỉ ra thuật toán, cấu hình, vị trí thực thi, cách quản lý khóa và cách kiểm tra theo ngữ cảnh phù hợp.

### 3.4. Mức xác minh

ASVS xác định các mức xác minh với độ nghiêm ngặt tăng dần. Mỗi mức hướng tới loại ứng dụng và mức rủi ro khác nhau. Các mức thường được diễn giải như sau:

| Mức | Định hướng | Bối cảnh sử dụng điển hình |
|---|---|---|
| Level 1 | Mức cơ bản, phù hợp với ứng dụng có rủi ro thấp hơn và cần kiểm tra các biện pháp nền tảng | Website thông tin, ứng dụng đơn giản, dữ liệu ít nhạy cảm |
| Level 2 | Mức phổ biến cho phần lớn ứng dụng có dữ liệu hoặc chức năng nghiệp vụ quan trọng | Ứng dụng doanh nghiệp, dịch vụ khách hàng, API xử lý dữ liệu |
| Level 3 | Mức đảm bảo cao hơn cho hệ thống có rủi ro rất cao hoặc tác động lớn | Hệ thống trọng yếu, tài chính, dữ liệu nhạy cảm hoặc chức năng đặc quyền rộng |

Các mô tả trên giúp định hướng lựa chọn, không phải quy tắc phân loại tự động. Cần đọc yêu cầu của đúng phiên bản ASVS và xem xét hướng dẫn chính thức trước khi cam kết mức tuân thủ.

Mức cao hơn thường đòi hỏi phạm vi kiểm tra sâu hơn, bằng chứng chặt chẽ hơn và xác minh nhiều điều kiện hơn. Không nên chọn Level 3 chỉ vì muốn có nhãn bảo mật cao nếu đội dự án không có khả năng đáp ứng và duy trì các yêu cầu tương ứng.

### 3.5. Phạm vi và khả năng áp dụng

Một yêu cầu có thể áp dụng cho một số thành phần nhưng không áp dụng cho thành phần khác. Ví dụ, yêu cầu liên quan tới upload tệp không áp dụng cho một service không nhận hoặc xử lý tệp. Tuy nhiên, kết luận không áp dụng phải dựa trên bằng chứng kiến trúc và luồng dữ liệu.

Các trạng thái thường dùng trong profile nội bộ:

- Applicable: yêu cầu nằm trong phạm vi.
- Not applicable: yêu cầu không phù hợp với chức năng hoặc kiến trúc đã xác minh.
- Implemented: kiểm soát đã được triển khai.
- Verified: đã có bằng chứng kiểm tra đạt.
- Gap: chưa đáp ứng hoặc bằng chứng chưa đủ.
- Exception: có quyết định chấp nhận rủi ro hoặc biện pháp thay thế được phê duyệt.

Đây là cách quản lý trạng thái trong hồ sơ dự án; cần phân biệt chúng với trạng thái hoặc thuật ngữ chính thức của công cụ đánh giá đang sử dụng.

## 4. Chọn mức ASVS theo rủi ro

### 4.1. Đánh giá bối cảnh ứng dụng

Trước khi chọn mức, cần đánh giá:

- Loại dữ liệu ứng dụng xử lý.
- Số lượng người dùng và tenant.
- Mức độ phơi bày ra Internet.
- Chức năng tài chính, quản trị hoặc phê duyệt.
- Khả năng ảnh hưởng tới hệ thống khác.
- Quyền của service account và workload.
- Yêu cầu hợp đồng, pháp lý và khách hàng.
- Mức độ phức tạp và khả năng duy trì kiểm soát.
- Tác động nếu dữ liệu bị lộ, sửa hoặc mất tính sẵn sàng.

Không chỉ dựa trên nhãn “internal” hay “public”. Một ứng dụng nội bộ có quyền truy cập toàn bộ dữ liệu khách hàng hoặc cloud control plane có thể có rủi ro rất cao.

### 4.2. Phân tích exposure và trust boundary

Vẽ các ranh giới tin cậy:

- Internet tới edge, WAF hoặc API gateway.
- Gateway tới service và service mesh.
- Service tới database, cache và message broker.
- Workload tới cloud metadata, control plane và secret manager.
- Ứng dụng tới identity provider và hệ thống đối tác.
- Người dùng đặc quyền tới giao diện quản trị.
- CI/CD tới source, artifact registry và production.

Với mỗi ranh giới, xác định danh tính, giao thức, dữ liệu, quyền và biện pháp kiểm soát. ASVS giúp kiểm tra yêu cầu liên quan được áp dụng ở nơi phù hợp.

### 4.3. Chọn mức và ghi lại lý do

Một quyết định chọn mức nên có:

- Mức được chọn.
- Tài sản và chức năng thuộc phạm vi.
- Dữ liệu và tác động nghiệp vụ.
- Trust boundary và exposure.
- Yêu cầu bổ sung ngoài baseline.
- Các nhóm yêu cầu quan trọng.
- Người phê duyệt và thời điểm review.

Nếu có nhiều ứng dụng hoặc module, có thể dùng mức khác nhau theo phạm vi, nhưng phải bảo đảm ranh giới rõ và không để thành phần dùng chung bị bỏ sót.

### 4.4. Nâng mức khi bối cảnh thay đổi

Cần xem xét lại mức xác minh khi:

- Ứng dụng bắt đầu xử lý dữ liệu nhạy cảm hơn.
- API được mở cho đối tác hoặc Internet.
- Chức năng quản trị hoặc thanh toán được bổ sung.
- Hệ thống được hợp nhất với tenant hoặc identity provider mới.
- Một sự cố cho thấy tác động vượt dự kiến.
- Yêu cầu khách hàng, hợp đồng hoặc pháp lý thay đổi.
- Kiến trúc chuyển sang mô hình nhiều dịch vụ hoặc cloud mới.

Mức ASVS không nên được xem là quyết định vĩnh viễn. Nó gắn với phạm vi và bối cảnh của một phiên bản sản phẩm.

## 5. Ánh xạ ASVS vào kiến trúc ứng dụng

### 5.1. Từ yêu cầu tới thành phần

Một yêu cầu bảo mật cần được gắn với nơi thực thi. Ví dụ:

| Lĩnh vực kiểm soát | Thành phần kiến trúc có thể liên quan | Câu hỏi thiết kế |
|---|---|---|
| Authentication | Identity provider, gateway, application service | Danh tính được xác minh ở đâu và bằng cơ chế nào? |
| Session management | Web frontend, API, session store | Session được tạo, gia hạn, thu hồi và bảo vệ ra sao? |
| Access control | Gateway, service, policy engine, repository | Quyền được kiểm tra theo chủ thể, hành động, tài nguyên và ngữ cảnh ở đâu? |
| Input validation | API boundary, parser, business service | Dữ liệu không tin cậy được xác thực trước khi sử dụng như thế nào? |
| Output encoding | Template engine, frontend, API response | Dữ liệu được xuất ra đúng ngữ cảnh như thế nào? |
| Cryptography | Application, TLS termination, KMS, HSM | Thuật toán, khóa và vòng đời mật mã được quản lý ra sao? |
| Data protection | Database, object storage, cache, backup | Dữ liệu được phân loại, giảm thiểu, mã hóa và xóa thế nào? |
| Logging and monitoring | Application, gateway, SIEM | Sự kiện bảo mật được ghi và bảo vệ như thế nào? |
| File handling | Upload service, scanner, object storage | Tệp được kiểm tra, lưu trữ và phân phối an toàn ra sao? |
| API and service communication | API gateway, service mesh, partner integration | Danh tính dịch vụ, quyền và dữ liệu truyền được kiểm soát thế nào? |

Bảng này là cách ánh xạ kiến trúc minh họa, không phải danh sách mã yêu cầu chính thức của ASVS.

### 5.2. Tạo traceability giữa requirement và architecture

Với mỗi yêu cầu được chọn, ghi:

- Requirement ID và phiên bản.
- Mô tả điều kiện cần đáp ứng.
- Thành phần hoặc trust boundary liên quan.
- Kiểm soát thiết kế.
- Người chịu trách nhiệm.
- Phương pháp xác minh.
- Bằng chứng cần thu thập.
- Trạng thái và khoảng trống.
- Liên kết tới threat hoặc risk liên quan.

Một yêu cầu có thể được thực thi ở nhiều lớp. Ví dụ, authorization có thể được kiểm tra tại gateway để chặn request không hợp lệ, nhưng service vẫn cần kiểm tra quyền trên đối tượng vì gateway không có đủ ngữ cảnh nghiệp vụ.

### 5.3. Phân biệt kiểm soát kiến trúc và kiểm soát triển khai

**Kiểm soát kiến trúc** xác định cơ chế và vị trí bảo vệ. Ví dụ, mọi thao tác thay đổi dữ liệu phải đi qua authorization policy ở service layer.

**Kiểm soát triển khai** hiện thực cơ chế đó. Ví dụ, middleware gọi policy engine và repository chỉ trả về đối tượng trong phạm vi quyền.

**Kiểm soát vận hành** duy trì hiệu lực. Ví dụ, policy change có audit, quyền quản trị được giới hạn và log được giám sát.

Một quyết định kiến trúc tốt vẫn có thể thất bại nếu triển khai sai hoặc vận hành không duy trì cấu hình.

### 5.4. Thiết kế để kiểm thử được

Từ đầu, kiến trúc nên cung cấp cách quan sát và kiểm tra:

- Log hoặc audit event cho hành động nhạy cảm.
- Test interface hoặc môi trường kiểm thử đại diện.
- Cấu hình có thể kiểm tra và version control.
- Danh tính thử nghiệm với vai trò và quyền khác nhau.
- Tài liệu luồng dữ liệu và trust boundary.
- Bằng chứng về TLS, certificate, key management và policy.
- Cơ chế tái lập build và liên kết artifact với phiên bản source.

Nếu không thể xác định bằng chứng nào chứng minh một yêu cầu đã đạt, cần làm rõ yêu cầu và cách kiểm tra trước khi phát hành.

## 6. Các lĩnh vực bảo mật cần được phản ánh trong kiến trúc

### 6.1. Authentication và identity lifecycle

Thiết kế cần xác định:

- Nguồn danh tính và giao thức liên kết.
- Chính sách xác thực cho người dùng, quản trị viên và workload.
- MFA hoặc xác thực tăng cường cho thao tác nhạy cảm.
- Cơ chế provisioning, deprovisioning và thu hồi.
- Quy trình khôi phục tài khoản.
- Ràng buộc audience, issuer và thời hạn token.
- Bảo vệ credential và chống brute force hoặc credential stuffing.

Không giả định xác thực thành công đồng nghĩa người dùng được phép truy cập mọi tài nguyên. Authorization cần được đánh giá riêng theo nghiệp vụ.

### 6.2. Session management

Kiến trúc cần mô tả:

- Nơi tạo và lưu session.
- Cookie attribute và bảo vệ phía client.
- Thời gian idle và absolute timeout.
- Session renewal và session fixation defense.
- Thu hồi session khi logout, đổi mật khẩu hoặc phát hiện compromise.
- CSRF protection khi dùng cookie tự động gửi.
- Cách đồng bộ trạng thái session giữa nhiều instance.

### 6.3. Authorization và multi-tenancy

- Áp dụng default deny và least privilege.
- Kiểm tra quyền ở phía máy chủ cho từng hành động.
- Ràng buộc tenant và ownership ở truy vấn dữ liệu.
- Bảo vệ thuộc tính nhạy cảm khỏi mass assignment.
- Kiểm soát chức năng quản trị và luồng phê duyệt.
- Ghi audit cho thay đổi quyền và hành động đặc quyền.
- Kiểm thử truy cập ngang, dọc và xuyên tenant.

### 6.4. Validation, encoding và injection defense

- Xác định schema đầu vào tại từng boundary.
- Kiểm tra kiểu, độ dài, miền giá trị và quan hệ dữ liệu.
- Dùng parameterized query cho truy vấn dữ liệu.
- Encode output theo đúng ngữ cảnh HTML, JavaScript, URL hoặc CSS.
- Tránh ghép lệnh shell từ dữ liệu không tin cậy.
- Hạn chế parser, deserialization và định dạng phức tạp.
- Xử lý redirect, URL fetch và SSRF ở cả ứng dụng lẫn network egress.

Validation và encoding có mục đích khác nhau. Validation xác định dữ liệu có hợp lệ với nghiệp vụ hay không; encoding giúp dữ liệu được diễn giải an toàn trong ngữ cảnh đầu ra.

### 6.5. Cryptography và key management

Kiến trúc cần xác định:

- TLS và mTLS ở các kết nối phù hợp.
- Thuật toán và cấu hình được tổ chức chấp nhận.
- Nơi tạo, lưu và sử dụng khóa.
- Phân tách quyền quản trị và quyền sử dụng khóa.
- Rotation, revocation, backup và recovery.
- Mã hóa dữ liệu khi lưu và truyền.
- Quản lý secret và credential của workload.

Không tự thiết kế thuật toán mật mã. Sử dụng thư viện và dịch vụ mật mã được duy trì, cấu hình đúng và có quy trình quản lý khóa.

### 6.6. Data protection và privacy

- Phân loại dữ liệu và xác định mục đích xử lý.
- Thu thập tối thiểu và giới hạn thời gian lưu.
- Kiểm soát quyền truy cập và luồng chia sẻ.
- Mã hóa và quản lý khóa phù hợp.
- Xóa hoặc ẩn danh dữ liệu theo chính sách.
- Bảo vệ backup, export, cache và log.
- Tránh đưa dữ liệu nhạy cảm vào thông báo lỗi hoặc telemetry.

### 6.7. Error handling, logging và monitoring

- Trả lỗi đủ hữu ích cho client nhưng không tiết lộ stack trace, secret hoặc dữ liệu nội bộ.
- Ghi sự kiện xác thực, authorization, thay đổi cấu hình và thao tác đặc quyền.
- Đồng bộ thời gian và gắn correlation ID.
- Bảo vệ log khỏi sửa đổi và truy cập trái phép.
- Quy định retention và phân quyền truy cập log.
- Tạo cảnh báo cho hành vi bất thường và lỗi bảo mật lặp lại.

### 6.8. File, upload và nội dung không tin cậy

- Kiểm tra loại nội dung thực tế và giới hạn kích thước.
- Đổi tên và lưu tệp ngoài web root khi phù hợp.
- Quét malware hoặc kiểm tra nội dung theo rủi ro.
- Ngăn thực thi tệp upload.
- Kiểm tra quyền download và chia sẻ.
- Giới hạn archive extraction và xử lý đường dẫn.
- Quản lý link tải xuống và thời hạn truy cập.

### 6.9. API và service-to-service

- Xác thực client và workload identity.
- Kiểm tra authorization theo object, function và property.
- Giới hạn rate, payload và resource consumption.
- Kiểm soát schema, version và lỗi API.
- Bảo vệ webhook, callback và signature verification.
- Quản lý CORS và origin theo nhu cầu.
- Kiểm soát egress và endpoint bên thứ ba.

### 6.10. Configuration và supply chain

- Quản lý cấu hình theo môi trường và kiểm soát thay đổi.
- Tắt chức năng debug và endpoint không cần thiết.
- Quét dependency, image và artifact.
- Tạo SBOM và liên kết với artifact.
- Xác minh nguồn package, chữ ký và provenance khi có.
- Bảo vệ CI/CD runner, token và deployment identity.
- Giới hạn quyền truy cập registry và production.

## 7. Xây dựng ASVS requirement profile

### 7.1. Profile là gì?

Requirement profile là tập yêu cầu được lựa chọn và tổ chức để áp dụng cho một loại ứng dụng, sản phẩm hoặc nhóm hệ thống. Profile có thể bao gồm baseline theo mức ASVS, yêu cầu bổ sung theo ngành hoặc dữ liệu và quy tắc áp dụng của tổ chức.

Profile giúp tránh việc mỗi dự án tự chọn yêu cầu tùy ý. Nó tạo ra chuẩn chung nhưng vẫn cho phép bổ sung kiểm soát theo rủi ro.

### 7.2. Cách xây dựng profile

1. Chốt phiên bản ASVS.
2. Xác định hệ thống, thành phần và môi trường trong phạm vi.
3. Chọn mức xác minh theo rủi ro.
4. Lấy các yêu cầu thuộc mức đã chọn theo phiên bản chính thức.
5. Ánh xạ yêu cầu vào thành phần và trust boundary.
6. Xác định yêu cầu không áp dụng cùng bằng chứng.
7. Bổ sung yêu cầu riêng từ threat model, hợp đồng hoặc chính sách.
8. Giao owner và phương pháp xác minh.
9. Phê duyệt profile và đưa vào quy trình SDLC.
10. Review khi kiến trúc hoặc phiên bản tiêu chuẩn thay đổi.

### 7.3. Không tùy tiện loại bỏ yêu cầu

Nếu một yêu cầu được đánh giá không áp dụng, cần có lý do và bằng chứng. Ví dụ, hệ thống không có chức năng upload tệp thì yêu cầu liên quan có thể không áp dụng trong phạm vi đã xác minh. Nhưng nếu một service nhận tệp qua API nội bộ hoặc message queue, không thể loại bỏ yêu cầu chỉ vì giao diện web không có nút upload.

Nếu yêu cầu khó thực hiện, ghi nhận gap hoặc exception, xác định biện pháp bù đắp và người phê duyệt. Không đổi trạng thái thành đạt chỉ để hoàn thành checklist.

### 7.4. Mẫu profile ở mức khái niệm

~~~yaml
asvs_profile:
  application: customer-portal
  standard:
    name: OWASP ASVS
    version: pinned-version
    verification_level: 2
  scope:
    components:
      - web-frontend
      - api-gateway
      - customer-service
      - identity-integration
      - data-store
    environments:
      - production
      - staging
  requirement_selection:
    baseline: selected-level-requirements
    additional_controls:
      - tenant-isolation
      - sensitive-export-audit
  evidence:
    owner: application-security
    repository: security-evidence
  review:
    approved_by: security-architecture
    review_on_change: true
~~~

Đây là mẫu hồ sơ nội bộ minh họa, không phải định dạng dữ liệu chính thức của OWASP. Các trường và tên trạng thái cần được điều chỉnh theo công cụ quản lý yêu cầu của tổ chức.

## 8. Tích hợp ASVS vào Secure SDLC

### 8.1. Giai đoạn yêu cầu và khởi tạo

- Phân loại ứng dụng và dữ liệu.
- Xác định owner, phạm vi và mức ASVS.
- Tạo requirement profile.
- Xác định yêu cầu pháp lý, hợp đồng và policy.
- Đưa tiêu chí bảo mật vào Definition of Ready và Definition of Done.
- Lập kế hoạch bằng chứng và nguồn kiểm thử.

### 8.2. Giai đoạn kiến trúc và thiết kế

- Lập sơ đồ thành phần và luồng dữ liệu.
- Xác định trust boundary và entry point.
- Thực hiện threat modeling.
- Ánh xạ yêu cầu ASVS tới thành phần.
- Review authentication, authorization, session, crypto và data protection.
- Ghi quyết định kiến trúc và trade-off.
- Thiết kế testability và auditability.

### 8.3. Giai đoạn phát triển

- Dùng secure coding standard tương ứng.
- Review code theo nhóm yêu cầu.
- Quét secret, dependency và mã nguồn.
- Kiểm tra schema, validation và output encoding.
- Kiểm tra quyền theo object, function và property.
- Lưu bằng chứng code review và kết quả pipeline.

### 8.4. Giai đoạn build và kiểm thử

- Chạy SAST, SCA, secret scanning và cấu hình scan.
- Dùng unit test và integration test cho kiểm soát bảo mật.
- Thực hiện DAST và kiểm thử API.
- Review cấu hình triển khai và network policy.
- Kiểm thử âm cho quyền và trust boundary.
- Kiểm thử thủ công các yêu cầu không thể tự động hóa.
- Ghi rõ test version, môi trường, kết quả và giới hạn.

### 8.5. Giai đoạn release và vận hành

- Xác nhận các yêu cầu bắt buộc đã được kiểm chứng.
- Review finding và ngoại lệ còn mở.
- Kiểm tra artifact và cấu hình thực tế.
- Gắn kết quả với release hoặc build digest.
- Theo dõi log, cảnh báo và thay đổi kiến trúc.
- Đánh giá lại khi có thay đổi lớn hoặc advisory mới.

### 8.6. Sơ đồ tích hợp

~~~mermaid
flowchart TD
    A[Phân loại ứng dụng và rủi ro] --> B[Chọn phiên bản và mức ASVS]
    B --> C[Tạo requirement profile]
    C --> D[Threat model và kiến trúc]
    D --> E[Ánh xạ yêu cầu tới thành phần]
    E --> F[Thiết kế và phát triển]
    F --> G[Kiểm thử tự động và thủ công]
    G --> H[Thu thập bằng chứng]
    H --> I{Đạt tiêu chí release?}
    I -->|Không| J[Khắc phục hoặc phê duyệt exception]
    J --> G
    I -->|Có| K[Phát hành và giám sát]
    K --> L[Review khi có thay đổi]
    L --> C
~~~

## 9. Phương pháp xác minh và bằng chứng

### 9.1. Chọn phương pháp phù hợp

| Phương pháp | Phù hợp để kiểm tra | Giới hạn |
|---|---|---|
| Architecture review | Trust boundary, luồng dữ liệu, quyết định thiết kế | Không chứng minh code thực thi đúng |
| Code review | Logic, validation, authorization và xử lý lỗi | Có thể bỏ sót cấu hình runtime |
| SAST | Một số lỗi trong mã nguồn | Có false positive và không bao phủ mọi logic |
| SCA | Dependency và lỗ hổng thành phần | Không chứng minh khả năng khai thác thực tế |
| DAST | Hành vi ứng dụng đang chạy | Khó bao phủ mọi trạng thái và đường nghiệp vụ |
| API testing | Authentication, authorization, schema và giới hạn API | Phụ thuộc chất lượng test data và coverage |
| Configuration review | TLS, headers, secrets, access policy và deployment | Cần đúng môi trường và thời điểm |
| Penetration testing | Khả năng khai thác kết hợp và đường tấn công | Là ảnh chụp theo phạm vi và thời điểm |
| Operational evidence | Log, audit, key lifecycle và monitoring | Không thay thế kiểm tra thiết kế và code |

Không có một công cụ duy nhất có thể xác minh toàn bộ yêu cầu ASVS. Chọn phương pháp dựa trên bản chất yêu cầu và rủi ro nếu kiểm soát thất bại.

### 9.2. Bằng chứng tốt

Bằng chứng cần cho phép một người đánh giá độc lập hiểu điều gì đã được kiểm tra và kết quả ra sao.

Một bộ bằng chứng có thể gồm:

- Requirement ID và phiên bản.
- Phạm vi thành phần và môi trường.
- Tiêu chí chấp nhận.
- Test case hoặc review procedure.
- Thời điểm và người thực hiện.
- Công cụ, phiên bản và cấu hình liên quan.
- Kết quả, log hoặc ảnh chụp đã loại bỏ dữ liệu nhạy cảm.
- Finding, exception và quyết định xử lý.
- Liên kết tới build hoặc release cụ thể.

Ảnh chụp màn hình đơn lẻ thường không đủ nếu không thể xác định môi trường, thời điểm và điều kiện kiểm tra. Ưu tiên evidence có thể tái lập và liên kết được với artifact hoặc phiên bản hệ thống.

### 9.3. Ma trận truy xuất yêu cầu

| Trường | Ví dụ nội dung |
|---|---|
| Standard version | Phiên bản ASVS đã chốt |
| Requirement ID | Mã yêu cầu trong phiên bản đó |
| Requirement summary | Điều kiện cần xác minh |
| Component | API, frontend, identity hoặc database |
| Design control | Quyết định hoặc cơ chế bảo vệ |
| Owner | Nhóm chịu trách nhiệm |
| Verification method | Review, test, scan hoặc inspection |
| Evidence reference | Test run, report, commit hoặc config |
| Status | Verified, gap, N/A hoặc exception theo quy ước nội bộ |
| Review date | Ngày đánh giá gần nhất |

Mỗi yêu cầu phải có một đường truy xuất từ tiêu chuẩn tới thiết kế, triển khai, kiểm thử và bằng chứng. Nếu một yêu cầu liên quan nhiều thành phần, cần giữ từng liên kết thay vì chỉ ghi một owner chung.

### 9.4. Tiêu chí kết luận

Kết luận cho mỗi yêu cầu nên là một trong các trạng thái nội bộ được định nghĩa rõ:

- Đạt: có bằng chứng phù hợp với điều kiện yêu cầu.
- Không đạt: có bằng chứng cho thấy kiểm soát thiếu hoặc sai.
- Chưa xác minh: chưa có bằng chứng đủ.
- Không áp dụng: có lý do và bằng chứng về phạm vi.
- Ngoại lệ: rủi ro còn lại đã được người có thẩm quyền chấp nhận trong thời hạn.

Không chuyển trạng thái chưa xác minh thành đạt chỉ vì không tìm thấy lỗi trong một lần quét.

## 10. Quản lý ngoại lệ và thay đổi tiêu chuẩn

### 10.1. Ngoại lệ có kiểm soát

Mỗi exception nên ghi:

- Requirement ID và phiên bản.
- Thành phần và môi trường.
- Lý do chưa đáp ứng.
- Rủi ro và tác động.
- Biện pháp bù đắp.
- Owner và người phê duyệt.
- Ngày hết hạn và lịch review.
- Điều kiện đóng hoặc chuyển sang remediation.

Ngoại lệ không được dùng để che giấu khoảng trống. Nếu yêu cầu liên quan tới rủi ro nghiêm trọng, cần đánh giá xem có thể phát hành hay không theo policy của tổ chức.

### 10.2. Nâng cấp phiên bản ASVS

Khi tiêu chuẩn có phiên bản mới:

1. Xác định phiên bản hiện dùng trong từng profile.
2. Đọc thay đổi chính thức giữa các phiên bản.
3. Đối chiếu yêu cầu được thêm, sửa, bỏ hoặc đổi định danh.
4. Xác định yêu cầu cũ còn phù hợp hay cần thay thế.
5. Đánh giá tác động lên kiến trúc và test suite.
6. Cập nhật requirement profile và traceability matrix.
7. Chạy gap assessment và lập kế hoạch chuyển đổi.
8. Ghi ngày bắt đầu áp dụng và thời hạn hoàn tất.

Không cập nhật mã yêu cầu tự động mà không kiểm tra nội dung. Một mã giống nhau ở hai phiên bản không đảm bảo ý nghĩa hoàn toàn giống nhau.

### 10.3. Thay đổi kiến trúc

Kích hoạt review ASVS khi:

- Thêm API hoặc chức năng mới.
- Thay đổi identity provider hoặc mô hình session.
- Tách hoặc hợp nhất service.
- Thêm tenant hoặc thay đổi data classification.
- Đưa dịch vụ lên cloud hoặc thay đổi network boundary.
- Thay đổi hệ thống thanh toán, upload hoặc export.
- Thêm nhà cung cấp hoặc tích hợp mới.
- Thay đổi cơ chế mã hóa, secret management hoặc logging.

## 11. Ví dụ thực tế: áp dụng ASVS cho cổng khách hàng

Một cổng khách hàng cung cấp đăng nhập, xem hóa đơn, cập nhật thông tin cá nhân và tải báo cáo. Kiến trúc gồm web frontend, API gateway, customer service, identity provider, database và object storage.

### 11.1. Xác định bối cảnh

- Dữ liệu gồm thông tin cá nhân và hóa đơn.
- API có thể truy cập từ Internet.
- Có nhiều tenant doanh nghiệp.
- Người dùng thường và quản trị viên có quyền khác nhau.
- Báo cáo được lưu dưới dạng tệp.
- Identity provider hỗ trợ MFA và federation.

Đội kiến trúc chọn mức xác minh dựa trên rủi ro và yêu cầu sản phẩm, sau đó chốt phiên bản ASVS dùng làm baseline.

### 11.2. Ánh xạ yêu cầu vào thành phần

| Thành phần | Rủi ro cần kiểm soát | Hướng thiết kế và xác minh |
|---|---|---|
| Web frontend | Session theft, CSRF, XSS | Cookie phù hợp, CSRF defense, output encoding và test trình duyệt |
| Identity provider | Account takeover, token misuse | MFA, token validation, session revocation và audit |
| API gateway | Request sai, rate abuse | TLS, authentication, request limits và logging |
| Customer service | IDOR, cross-tenant access | Authorization trên object và tenant ở server-side |
| Database | Data exposure, privilege misuse | Least privilege, parameterized query và audit |
| Object storage | File exposure và link sharing | Private access, signed URL giới hạn và kiểm tra quyền |
| Monitoring | Thiếu dấu vết sự cố | Audit event, correlation ID và alert |

### 11.3. Tạo test và bằng chứng

- Người dùng A không đọc được hóa đơn của người dùng B.
- Người dùng tenant A không truy cập được tài nguyên tenant B.
- Token hết hạn hoặc sai audience bị từ chối.
- Logout và revoke session làm mất hiệu lực phiên theo thiết kế.
- Upload hoặc download kiểm tra đúng quyền và loại nội dung.
- API không trả về trường quản trị ngoài phạm vi.
- Log ghi lại hành động nhạy cảm nhưng không lưu token hoặc dữ liệu bí mật.
- Artifact và cấu hình production gắn được với kết quả kiểm tra.

### 11.4. Đánh giá kết quả

Nếu API gateway xác minh token nhưng customer service không kiểm tra ownership, yêu cầu authorization vẫn chưa đạt. Nếu một test chỉ kiểm tra giao diện không hiển thị nút tải hóa đơn, nó chưa chứng minh API download được bảo vệ. Bằng chứng phải kiểm tra đường thực thi thực tế ở server-side.

## 12. Những sai lầm thường gặp khi áp dụng ASVS

- Chọn mức xác minh chỉ dựa trên tên loại ứng dụng.
- Dùng checklist mà không xác định phạm vi thành phần.
- Dùng mã yêu cầu từ phiên bản cũ mà không ghi phiên bản.
- Coi kết quả SAST hoặc DAST là bằng chứng cho toàn bộ tiêu chuẩn.
- Đánh dấu N/A mà không có lý do và bằng chứng.
- Chỉ kiểm tra giao diện mà bỏ qua API và tác vụ nền.
- Không liên kết requirement với owner và thành phần kiến trúc.
- Không kiểm tra cấu hình triển khai thực tế.
- Chỉ đánh giá một lần trước phát hành rồi không review khi kiến trúc thay đổi.
- Dùng exception vô thời hạn.
- Gộp nhiều yêu cầu khác nhau vào một test không có tiêu chí riêng.
- Coi chứng nhận hoặc báo cáo đánh giá là bảo đảm không còn lỗ hổng.

Để tránh các vấn đề này, hãy giữ traceability rõ, chọn phương pháp xác minh phù hợp và cập nhật profile theo vòng đời sản phẩm.

## 13. Chỉ số quản trị ASVS

| Chỉ số | Ý nghĩa |
|---|---|
| Requirement coverage | Tỷ lệ yêu cầu trong profile đã được phân loại và giao owner |
| Verification coverage | Tỷ lệ yêu cầu có phương pháp và bằng chứng kiểm tra |
| Verified pass rate | Tỷ lệ yêu cầu đã xác minh đạt |
| Open gap count | Số yêu cầu chưa đáp ứng hoặc thiếu bằng chứng |
| Exception age | Thời gian ngoại lệ còn hiệu lực |
| Evidence freshness | Mức cập nhật của bằng chứng so với release hiện tại |
| Architecture mapping coverage | Tỷ lệ yêu cầu đã liên kết với thành phần và trust boundary |
| Change review coverage | Tỷ lệ thay đổi kiến trúc đã được đánh giá tác động ASVS |
| Remediation lead time | Thời gian xử lý khoảng trống từ lúc phát hiện tới khi xác minh đóng |

Không tối ưu một chỉ số riêng lẻ. Tỷ lệ pass cao có thể gây hiểu nhầm nếu phạm vi quá hẹp hoặc nhiều yêu cầu bị đánh dấu không áp dụng. Báo cáo cần đi kèm coverage, exception, chất lượng bằng chứng và phiên bản sản phẩm.

## 14. Checklist kiến trúc và triển khai ASVS

- [ ] Đã chốt phiên bản ASVS và nguồn tiêu chuẩn.
- [ ] Đã xác định phạm vi ứng dụng, API, service và môi trường.
- [ ] Đã chọn mức xác minh theo rủi ro và có lý do.
- [ ] Đã lập requirement profile và quy tắc xử lý N/A.
- [ ] Đã lập sơ đồ thành phần, luồng dữ liệu và trust boundary.
- [ ] Đã ánh xạ yêu cầu tới thành phần, owner và kiểm soát thiết kế.
- [ ] Đã xác định phương pháp xác minh cho từng yêu cầu.
- [ ] Đã tích hợp yêu cầu vào SDLC và tiêu chí release.
- [ ] Đã kết hợp kiểm thử tự động, review và kiểm chứng thủ công.
- [ ] Bằng chứng gắn với phiên bản, môi trường và artifact cụ thể.
- [ ] Gap và exception có owner, biện pháp xử lý và thời hạn.
- [ ] Có quy trình nâng cấp phiên bản ASVS và đánh giá lại profile.
- [ ] Thay đổi kiến trúc kích hoạt review các yêu cầu liên quan.
- [ ] Có chỉ số coverage, verification, exception và remediation.

## 15. Bài tập tự kiểm tra

**Bài tập 1 — Chọn mức xác minh**

Một ứng dụng nội bộ mới được mở cho đối tác và bắt đầu xử lý dữ liệu cá nhân. Hãy xác định những yếu tố cần đánh giá trước khi chọn mức ASVS.

**Gợi ý:** xem xét exposure, dữ liệu, tenant, chức năng, quyền, trust boundary, tác động nghiệp vụ và yêu cầu hợp đồng. Ghi rõ lý do chọn mức và phạm vi.

**Bài tập 2 — Ánh xạ yêu cầu vào kiến trúc**

Một API gateway xác minh token nhưng service xử lý dữ liệu không kiểm tra quyền sở hữu đối tượng. Hãy phân tích khoảng trống và đề xuất cách ánh xạ yêu cầu authorization vào các thành phần.

**Gợi ý:** phân biệt authentication ở gateway với authorization nghiệp vụ tại service; kiểm tra object, action, tenant và property; tạo test âm và bằng chứng server-side.

**Bài tập 3 — Đánh giá bằng chứng**

Một dự án có báo cáo DAST sạch và đánh dấu toàn bộ yêu cầu ASVS là đạt. Hãy giải thích vì sao bằng chứng này chưa đủ và đề xuất các loại xác minh bổ sung.

**Gợi ý:** DAST không bao phủ mọi yêu cầu hoặc đường nghiệp vụ. Kết hợp architecture review, code review, SAST, SCA, API test, configuration review, manual verification và bằng chứng vận hành.

## 16. Kết luận

OWASP ASVS cung cấp một cấu trúc yêu cầu để xác minh các kiểm soát bảo mật ứng dụng theo mức đảm bảo phù hợp. Khi đưa ASVS vào kiến trúc, đội dự án cần chốt phiên bản và phạm vi, chọn mức theo rủi ro, ánh xạ yêu cầu tới thành phần và trust boundary, xác định phương pháp kiểm tra, lưu bằng chứng và quản lý ngoại lệ. Tích hợp các bước này vào Secure SDLC giúp yêu cầu bảo mật có thể truy xuất từ thiết kế tới triển khai, kiểm thử và vận hành, đồng thời duy trì hiệu lực khi ứng dụng thay đổi.
