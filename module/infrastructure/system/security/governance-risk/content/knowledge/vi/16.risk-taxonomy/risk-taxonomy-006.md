# Third-party risk

## Rủi ro bên thứ ba trong quản trị rủi ro an toàn thông tin

**Third-party risk (rủi ro bên thứ ba)** là khả năng tổ chức chịu tổn thất hoặc không đạt mục tiêu do một bên bên ngoài cung cấp hàng hóa, dịch vụ, công nghệ, nhân lực hoặc xử lý thông tin cho tổ chức. Rủi ro có thể phát sinh từ bảo mật yếu, gián đoạn dịch vụ, sai sót vận hành, vi phạm pháp lý, gian lận, mất khả năng tài chính, thay đổi quyền sở hữu hoặc phụ thuộc vào nhà cung cấp mà tổ chức khó thay thế.

Trong module `SECURITY_GOVERNANCE_RISK`, rủi ro bên thứ ba cần được nhìn nhận như một phần của hồ sơ rủi ro tổ chức. Khi thuê ngoài lưu trữ dữ liệu, vận hành hạ tầng, phát triển phần mềm, hỗ trợ người dùng hoặc xử lý thanh toán, tổ chức có thể chuyển giao một số hoạt động nhưng vẫn chịu trách nhiệm về mục tiêu, nghĩa vụ và tác động đối với khách hàng. Vì vậy, cần nhận diện các bên liên quan, hiểu dịch vụ và dữ liệu được chia sẻ, xác định trách nhiệm, đánh giá rủi ro trước khi hợp tác và theo dõi trong suốt vòng đời quan hệ.

Third-party risk không chỉ là rủi ro an ninh mạng của nhà cung cấp. Nó bao gồm các chiều bảo mật, quyền riêng tư, vận hành, khả năng phục hồi, pháp lý, tuân thủ, tài chính, chiến lược, đạo đức và uy tín. Một nhà cung cấp có chứng chỉ bảo mật vẫn có thể gây rủi ro nếu dịch vụ không đáp ứng yêu cầu phục hồi, hợp đồng thiếu quyền kiểm toán hoặc tổ chức không thể lấy lại dữ liệu khi chấm dứt hợp đồng.

## 1. Bên thứ ba là ai?

Bên thứ ba là tổ chức hoặc cá nhân bên ngoài có quan hệ cung cấp, hỗ trợ hoặc xử lý một phần hoạt động của tổ chức. Phạm vi có thể bao gồm:

| Nhóm bên thứ ba | Hoạt động thường gặp | Ví dụ rủi ro |
|---|---|---|
| Nhà cung cấp công nghệ | Cloud, hosting, SaaS, phần mềm, thiết bị, mạng và bảo mật | Lộ dữ liệu, cấu hình yếu, dịch vụ ngừng hoạt động |
| Nhà cung cấp xử lý dữ liệu | Lưu trữ, phân tích, chăm sóc khách hàng, xử lý giao dịch | Xử lý sai mục đích, truy cập trái phép, chuyển dữ liệu không phù hợp |
| Nhà thầu và đơn vị tư vấn | Phát triển, tích hợp, kiểm thử, vận hành và tư vấn | Mã nguồn chứa lỗ hổng, quyền truy cập kéo dài, xung đột lợi ích |
| Đơn vị thuê ngoài nhân lực | Help desk, vận hành SOC, hỗ trợ kỹ thuật, nhập liệu | Tài khoản dùng chung, nhân sự chưa được kiểm tra hoặc đào tạo |
| Đối tác kinh doanh | Phân phối, đại lý, liên doanh, đối tác tích hợp | Gian lận, vi phạm hợp đồng, lộ thông tin chia sẻ |
| Đơn vị logistics và cơ sở vật chất | Vận chuyển thiết bị, lưu trữ hồ sơ, trung tâm dữ liệu | Mất cắp thiết bị, truy cập vật lý trái phép, gián đoạn chuỗi cung ứng |
| Nhà cung cấp dịch vụ chuyên môn | Pháp lý, kiểm toán, kế toán, tuyển dụng, y tế hoặc dịch vụ chuyên ngành | Lộ hồ sơ, xử lý sai dữ liệu, không đáp ứng nghĩa vụ nghề nghiệp |
| Nhà thầu phụ của nhà cung cấp | Cung cấp hạ tầng, hỗ trợ, xử lý hoặc thành phần phụ thuộc cho nhà cung cấp chính | Rủi ro lan truyền qua bên mà tổ chức không giao kết trực tiếp |

Một quan hệ bên thứ ba có thể tồn tại dù không có hợp đồng mua sắm truyền thống. Ví dụ, tổ chức sử dụng thư viện mã nguồn mở, dịch vụ định danh liên kết, nền tảng phân tích miễn phí hoặc API công cộng. Mức độ kiểm soát hợp đồng có thể khác nhau, nhưng phụ thuộc kỹ thuật và rủi ro vẫn cần được nhận diện.

### Phân biệt bên thứ ba và bên thứ tư

**Bên thứ tư (fourth party)** là nhà cung cấp hoặc tổ chức mà bên thứ ba sử dụng để cung cấp dịch vụ cho tổ chức. Ví dụ, doanh nghiệp thuê nhà cung cấp SaaS; nhà cung cấp SaaS lại dùng một cloud provider để lưu trữ dữ liệu. Cloud provider là bên thứ tư trong chuỗi quan hệ này.

Tổ chức không nhất thiết phải quản lý mọi nhà cung cấp phụ với cùng mức độ chi tiết. Tuy nhiên, cần hiểu các phụ thuộc trọng yếu, dữ liệu hoặc quyền truy cập được chuyển tiếp, cơ chế thông báo thay đổi và khả năng tác động dây chuyền. Một nhà cung cấp chính có thể được đánh giá tốt nhưng vẫn phụ thuộc vào bên thứ tư có rủi ro tập trung hoặc khả năng phục hồi yếu.

## 2. Vì sao cần quản trị rủi ro bên thứ ba?

Sử dụng nhà cung cấp giúp tổ chức tiếp cận chuyên môn, công nghệ và quy mô mà không phải tự xây dựng mọi năng lực. Đồng thời, tổ chức tạo thêm phụ thuộc bên ngoài và có thể mất một phần khả năng quan sát trực tiếp. Rủi ro tăng khi nhà cung cấp xử lý dữ liệu nhạy cảm, có quyền truy cập đặc quyền, hỗ trợ dịch vụ trọng yếu hoặc là nguồn cung khó thay thế.

Quản trị rủi ro bên thứ ba giúp:

- Hiểu nhà cung cấp nào có thể ảnh hưởng đến dữ liệu, hệ thống và dịch vụ trọng yếu.
- Đánh giá năng lực bảo mật, vận hành, tuân thủ và khả năng phục hồi trước khi hợp tác.
- Xác định trách nhiệm của tổ chức, nhà cung cấp và các bên phụ thuộc.
- Đưa yêu cầu an toàn thông tin vào lựa chọn, hợp đồng và nghiệm thu.
- Theo dõi thay đổi, sự cố, phát hiện và tình trạng khắc phục trong suốt hợp đồng.
- Giảm rủi ro tập trung vào một nhà cung cấp, nền tảng hoặc khu vực địa lý.
- Bảo đảm tổ chức có thể chuyển đổi, thu hồi quyền và xử lý dữ liệu khi kết thúc quan hệ.
- Cung cấp bằng chứng cho lãnh đạo, khách hàng, cơ quan quản lý và kiểm toán.

Không nên coi việc ký hợp đồng hoặc nhận một chứng chỉ là đã hoàn tất quản trị rủi ro. Rủi ro thay đổi khi dịch vụ, kiến trúc, dữ liệu, nhân sự, nhà thầu phụ và mối đe dọa thay đổi. Việc đánh giá cần được duy trì theo mức độ trọng yếu và sự kiện.

## 3. Các chiều rủi ro bên thứ ba

Một nhà cung cấp có thể tạo nhiều loại rủi ro cùng lúc. Taxonomy giúp phân loại nguyên nhân và tác động để tránh chỉ nhìn vào câu hỏi bảo mật kỹ thuật.

| Chiều rủi ro | Nội dung cần xem xét | Ví dụ |
|---|---|---|
| An toàn thông tin | Bảo mật, toàn vẹn, sẵn sàng, kiểm soát truy cập, mã hóa, giám sát và ứng phó | Nhân viên nhà cung cấp truy cập dữ liệu khách hàng trái phép |
| Quyền riêng tư và dữ liệu | Mục đích xử lý, căn cứ, vị trí, chuyển dữ liệu, lưu giữ, xóa và quyền của chủ thể dữ liệu | Dữ liệu cá nhân được chuyển đến bên thầu phụ chưa được đánh giá |
| Vận hành và chất lượng dịch vụ | Năng lực cung cấp, lỗi, SLA, hỗ trợ, bảo trì và thay đổi | Nền tảng xử lý giao dịch bị gián đoạn trong giờ cao điểm |
| Khả năng phục hồi và liên tục | Sao lưu, khôi phục, dự phòng, kế hoạch liên tục và diễn tập | Nhà cung cấp không khôi phục được dịch vụ trong thời gian cần thiết |
| Pháp lý và tuân thủ | Nghĩa vụ luật định, giấy phép, quy định ngành, hợp đồng và yêu cầu khách hàng | Dịch vụ xử lý dữ liệu không đáp ứng yêu cầu lưu trữ hoặc thông báo |
| Tài chính và thương mại | Khả năng thanh toán, mô hình giá, tăng giá, bảo hiểm và tính bền vững | Nhà cung cấp mất khả năng tài chính hoặc tăng phí đột ngột |
| Chiến lược và phụ thuộc | Khả năng thay thế, lock-in, công nghệ độc quyền và mức tập trung | Một nền tảng duy nhất hỗ trợ nhiều dịch vụ trọng yếu |
| Chuỗi cung ứng và bên thứ tư | Nhà thầu phụ, thành phần phần mềm, nguồn cung và phụ thuộc gián tiếp | Bên thầu phụ bị xâm nhập làm lộ dữ liệu của nhiều khách hàng |
| Nhân sự và đạo đức | Kiểm tra nhân sự, đào tạo, hành vi, xung đột lợi ích và điều kiện lao động | Nhân viên hỗ trợ dùng tài khoản chung hoặc chia sẻ dữ liệu ngoài mục đích |
| Uy tín và truyền thông | Phản ứng của khách hàng, công chúng, đối tác và cơ quan quản lý | Sự cố tại nhà cung cấp làm giảm niềm tin vào tổ chức sử dụng dịch vụ |

Không phải chiều rủi ro nào cũng có mức quan trọng như nhau cho mọi dịch vụ. Nhà cung cấp xử lý dữ liệu khách hàng có thể cần đánh giá sâu về quyền riêng tư; nhà cung cấp điện hoặc mạng cho trung tâm dữ liệu cần tập trung vào liên tục dịch vụ và khả năng phục hồi; nhà cung cấp tư vấn có thể cần chú trọng tính bảo mật và xung đột lợi ích.

## 4. Nhận diện phạm vi và lập danh mục bên thứ ba

Quản trị bắt đầu bằng việc xác định các bên bên ngoài đang cung cấp hoặc có khả năng truy cập vào tài sản, dữ liệu và dịch vụ của tổ chức. Danh sách chỉ lấy từ bộ phận mua sắm thường chưa đủ vì có thể bỏ sót SaaS do đơn vị tự đăng ký, nhà thầu phụ, thư viện phần mềm, dịch vụ miễn phí và hợp đồng cũ.

Nguồn nhận diện có thể gồm:

- Hệ thống mua sắm, hợp đồng, hóa đơn và thanh toán.
- Danh mục nhà cung cấp, hệ thống quản lý dịch vụ và CMDB.
- Hồ sơ dự án, kiến trúc, tích hợp API và luồng dữ liệu.
- Danh sách ứng dụng SaaS, cloud account và dịch vụ đăng nhập liên kết.
- Hệ thống IAM, tài khoản truy cập từ xa và tài khoản của nhà cung cấp.
- Danh mục phần mềm, SBOM, thư viện và dịch vụ phụ thuộc.
- Xác nhận từ chủ sở hữu nghiệp vụ, hệ thống và dữ liệu.
- Hồ sơ sự cố, kiểm toán, đánh giá bảo mật và yêu cầu khách hàng.

Danh mục bên thứ ba nên có mã định danh duy nhất và liên kết với các dịch vụ, hợp đồng, tài sản và risk record liên quan. Một nhà cung cấp có thể cung cấp nhiều dịch vụ với mức rủi ro khác nhau; không nên chỉ gán một mức rủi ro tổng thể cho pháp nhân rồi áp dụng cho mọi dịch vụ.

### Trường thông tin của third-party register

| Trường | Mục đích |
|---|---|
| Vendor ID | Định danh duy nhất của nhà cung cấp |
| Tên pháp nhân và tên thương mại | Nhận diện đúng đơn vị giao kết và đơn vị thực hiện |
| Dịch vụ | Mô tả hàng hóa, dịch vụ, nền tảng hoặc hoạt động thuê ngoài |
| Business owner | Người chịu trách nhiệm về mục đích và nhu cầu sử dụng |
| Contract owner | Người quản lý hợp đồng và nghĩa vụ thương mại |
| Technical/service owner | Người phụ trách tích hợp, vận hành và phụ thuộc kỹ thuật |
| Data access | Loại dữ liệu được chia sẻ, xử lý hoặc có thể truy cập |
| Access profile | Quyền truy cập, tài khoản, API, truy cập từ xa và quyền đặc quyền |
| Criticality/risk tier | Mức trọng yếu và phân tầng rủi ro của dịch vụ |
| Data location | Vị trí lưu trữ, xử lý và vùng địa lý liên quan |
| Subcontractors | Bên thầu phụ và dịch vụ phụ thuộc trọng yếu đã biết |
| Contract dates | Ngày bắt đầu, hết hạn, gia hạn và điều kiện chấm dứt |
| Security requirements | Yêu cầu kiểm soát, thông báo sự cố, kiểm toán và phục hồi |
| Assessment status | Trạng thái thẩm định, phát hiện và hành động khắc phục |
| Monitoring cadence | Chu kỳ theo dõi và sự kiện kích hoạt đánh giá lại |
| Exit arrangements | Chuyển giao, xuất dữ liệu, thu hồi quyền và xác nhận xóa |

## 5. Phân tầng mức độ trọng yếu của nhà cung cấp

Không phải mọi nhà cung cấp đều cần cùng mức thẩm định và giám sát. Tổ chức nên phân tầng dựa trên mức độ dịch vụ và tác động nếu nhà cung cấp bị xâm nhập, gián đoạn hoặc không thực hiện nghĩa vụ.

Các tiêu chí thường xem xét:

- Mức nhạy cảm và khối lượng dữ liệu được xử lý.
- Khả năng truy cập hệ thống, mạng, mã nguồn hoặc tài khoản đặc quyền.
- Mức độ quan trọng của dịch vụ đối với hoạt động và khách hàng.
- Thời gian gián đoạn có thể chấp nhận và khả năng thay thế.
- Mức độ phụ thuộc vào nhà cung cấp và các bên thầu phụ.
- Nghĩa vụ pháp lý, hợp đồng, giấy phép và yêu cầu ngành.
- Phạm vi địa lý, khu vực pháp lý và luồng chuyển dữ liệu.
- Khả năng tập trung rủi ro nếu nhiều dịch vụ dùng chung nhà cung cấp.
- Mức độ tiếp xúc với môi trường production hoặc dữ liệu thực.

Một thang phân tầng minh họa:

| Mức | Đặc điểm | Cách quản trị tham khảo |
|---|---|---|
| **Trọng yếu (critical)** | Hỗ trợ dịch vụ trọng yếu, xử lý dữ liệu rất nhạy cảm, có quyền đặc quyền rộng hoặc khó thay thế | Thẩm định sâu trước khi ký, điều khoản chặt, phê duyệt cấp cao, giám sát thường xuyên và kế hoạch thoát được kiểm thử |
| **Cao (high)** | Xử lý dữ liệu quan trọng hoặc hỗ trợ quy trình có tác động đáng kể | Đánh giá bảo mật và vận hành chi tiết, theo dõi phát hiện, rà soát định kỳ và kiểm tra bằng chứng |
| **Trung bình (medium)** | Có truy cập hoặc xử lý dữ liệu giới hạn, tác động có thể kiểm soát và có phương án thay thế | Thẩm định theo bộ câu hỏi phù hợp, điều khoản chuẩn và theo dõi theo chu kỳ |
| **Thấp (low)** | Không xử lý dữ liệu nhạy cảm, không có quyền truy cập hệ thống trọng yếu và dễ thay thế | Kiểm tra cơ bản, điều khoản tiêu chuẩn và rà soát khi có thay đổi |

Các mức trên chỉ là ví dụ về cấu trúc. Tổ chức cần định nghĩa tiêu chí và ngưỡng phù hợp với khẩu vị rủi ro, nghĩa vụ và bối cảnh của mình. Không nên phân tầng chỉ theo giá trị hợp đồng hoặc quy mô nhà cung cấp; một dịch vụ nhỏ có quyền truy cập production có thể tạo rủi ro rất cao.

### Đánh giá dịch vụ thay vì chỉ đánh giá pháp nhân

Một tập đoàn cung cấp nhiều dịch vụ có thể có nền tảng bảo mật tốt ở dịch vụ A nhưng dịch vụ B được vận hành bởi một công ty con hoặc bên thầu phụ khác. Đánh giá cần xác định đúng phạm vi pháp nhân, dịch vụ, địa điểm, hệ thống, thời kỳ và trách nhiệm. Kết quả thẩm định cấp doanh nghiệp chỉ là một đầu vào; cần kiểm tra xem nó có bao phủ dịch vụ tổ chức đang sử dụng không.

## 6. Đánh giá rủi ro trước khi lựa chọn và ký hợp đồng

Thẩm định trước hợp đồng (pre-contract due diligence) giúp tổ chức xác định nhà cung cấp có đáp ứng yêu cầu và rủi ro có thể được quản lý trong điều kiện đề xuất hay không. Việc đánh giá cần diễn ra đủ sớm để kết quả có thể ảnh hưởng đến lựa chọn, kiến trúc, phạm vi dữ liệu và điều khoản hợp đồng.

Quy trình thẩm định có thể gồm:

1. Xác định nhu cầu nghiệp vụ, dịch vụ, dữ liệu, người dùng và mục tiêu sử dụng.
2. Xác định mức trọng yếu và phạm vi rủi ro sơ bộ.
3. Lập bản đồ luồng dữ liệu, quyền truy cập, vị trí xử lý và bên thầu phụ.
4. Gửi bộ câu hỏi hoặc yêu cầu bằng chứng phù hợp với mức rủi ro.
5. Đánh giá năng lực bảo mật, quyền riêng tư, vận hành, phục hồi, tuân thủ và tài chính.
6. Xem xét kết quả kiểm toán, chứng chỉ, kiểm thử, sự cố và phát hiện chưa khắc phục.
7. Thực hiện phỏng vấn, workshop kỹ thuật hoặc kiểm tra bổ sung khi cần.
8. Ghi nhận rủi ro, khoảng trống, giả định và biện pháp giảm thiểu.
9. Quyết định lựa chọn, yêu cầu điều chỉnh, đặt điều kiện hoặc từ chối theo thẩm quyền.
10. Chuyển yêu cầu đã thống nhất vào hợp đồng, kế hoạch triển khai và hồ sơ nhà cung cấp.

### Nội dung thẩm định an toàn thông tin

Tùy dịch vụ, có thể xem xét:

- Governance, chính sách, phân công trách nhiệm và quản lý rủi ro.
- Quản lý danh tính, MFA, quyền đặc quyền và truy cập từ xa.
- Phân đoạn mạng, bảo vệ endpoint, cấu hình và quản lý lỗ hổng.
- Mã hóa dữ liệu khi truyền và lưu, quản lý khóa và bí mật.
- Logging, giám sát, phát hiện và ứng phó sự cố.
- Phát triển phần mềm an toàn, quản lý thay đổi và kiểm thử.
- Sao lưu, khôi phục, dự phòng và diễn tập liên tục dịch vụ.
- Quản lý nhân sự, đào tạo, kiểm tra phù hợp và thu hồi quyền.
- Quản lý nhà thầu phụ, chuỗi cung ứng phần mềm và bên thứ tư.
- Quyền riêng tư, mục đích xử lý, lưu giữ, xóa và chuyển dữ liệu.
- Kiểm toán độc lập, chứng chỉ, phạm vi báo cáo và phát hiện tồn đọng.

Không phải câu trả lời “Có” trong bảng hỏi đã là bằng chứng. Reviewer cần xem nguồn, thời kỳ, phạm vi và khả năng áp dụng cho dịch vụ. Nếu nhà cung cấp cung cấp báo cáo assurance, cần đọc phần phạm vi, ngoại lệ, kiểm soát phụ thuộc khách hàng và các phát hiện thay vì chỉ kiểm tra trang bìa.

## 7. Đánh giá bằng chứng từ nhà cung cấp

Nhà cung cấp có thể cung cấp chứng chỉ, báo cáo kiểm toán, kết quả penetration test, chính sách, sơ đồ kiến trúc, kết quả diễn tập và bảng câu hỏi. Mỗi loại bằng chứng có giá trị và giới hạn riêng.

| Loại bằng chứng | Có thể hỗ trợ xác minh | Cần kiểm tra giới hạn |
|---|---|---|
| Chứng chỉ hệ thống quản lý | Phạm vi hệ thống quản lý và chu kỳ chứng nhận | Pháp nhân, địa điểm, dịch vụ và thời hạn có bao phủ không; chứng chỉ không tự chứng minh mọi kiểm soát vận hành tốt |
| Báo cáo kiểm toán/assurance | Thiết kế và vận hành một số kiểm soát trong kỳ báo cáo | Phạm vi, loại báo cáo, ngoại lệ, mẫu kiểm tra và kiểm soát phía khách hàng |
| Penetration test | Một số điểm yếu kỹ thuật trong phạm vi kiểm thử | Thời điểm, phạm vi, phương pháp, loại kiểm thử và tình trạng khắc phục |
| Bảng hỏi tự đánh giá | Cách nhà cung cấp mô tả chính sách và thực hành | Là tuyên bố của nhà cung cấp; cần xác minh các câu trả lời trọng yếu |
| Kết quả diễn tập | Năng lực thực hiện một kịch bản phục hồi hoặc ứng phó | Kịch bản, phạm vi, người tham gia, kết quả và bài học |
| Hồ sơ cấu hình hoặc demo | Trạng thái một cấu hình hoặc chức năng cụ thể | Có thể chỉ phản ánh thời điểm và môi trường được trình bày |
| SLA và báo cáo dịch vụ | Hiệu suất, tính sẵn sàng và vi phạm cam kết | Định nghĩa cách đo, loại trừ, cửa sổ bảo trì và mức độ đầy đủ |

Khi bằng chứng chưa đủ, tổ chức có thể yêu cầu thông tin bổ sung, điều kiện hợp đồng, kiểm tra độc lập hoặc biện pháp bù trừ. Nếu không thể có bằng chứng do mô hình dịch vụ, cần đánh giá liệu rủi ro còn lại có thể chấp nhận được và có phương án thay thế hay không.

## 8. Shared responsibility và ranh giới kiểm soát

Với dịch vụ cloud, SaaS và thuê ngoài, trách nhiệm thường được chia sẻ. Nhà cung cấp có thể chịu trách nhiệm về hạ tầng hoặc nền tảng, trong khi khách hàng vẫn chịu trách nhiệm về dữ liệu, cấu hình, danh tính và cách sử dụng dịch vụ.

Ví dụ với dịch vụ cloud:

| Miền kiểm soát | Nhà cung cấp có thể chịu trách nhiệm | Khách hàng thường cần chịu trách nhiệm |
|---|---|---|
| Cơ sở vật chất | Bảo vệ trung tâm dữ liệu, nguồn điện và thiết bị | Xác định yêu cầu dịch vụ, vị trí và mức tin cậy phù hợp |
| Hạ tầng nền tảng | Vận hành phần cứng và lớp ảo hóa theo mô hình dịch vụ | Cấu hình tài nguyên, phân đoạn và quyền trên phần khách hàng quản lý |
| Danh tính | Bảo vệ hệ thống quản trị của nhà cung cấp | Quản lý tài khoản, role, MFA và quyền người dùng của tenant |
| Dữ liệu | Bảo vệ nền tảng lưu trữ theo cam kết | Phân loại, quyền truy cập, cấu hình chia sẻ, lưu giữ và xóa dữ liệu |
| Ứng dụng | Cung cấp và bảo trì phần mềm theo hợp đồng | Cấu hình, quản lý người dùng, tích hợp và dữ liệu đầu vào |
| Log và giám sát | Cung cấp khả năng ghi nhận theo dịch vụ | Bật cấu hình, chọn log cần thu, giám sát và xử lý cảnh báo thuộc phạm vi khách hàng |
| Sao lưu và phục hồi | Cung cấp chức năng hoặc hạ tầng theo cam kết | Chọn cấu hình, tần suất, phạm vi và kiểm thử khôi phục theo yêu cầu nghiệp vụ |

Bảng trên chỉ minh họa; ranh giới thực tế thay đổi theo IaaS, PaaS, SaaS và hợp đồng. Tổ chức cần dùng tài liệu mô hình trách nhiệm của dịch vụ cụ thể, xác nhận bằng hợp đồng và kiểm tra cấu hình thực tế. Không nên mặc định nhà cung cấp chịu trách nhiệm cho mọi lớp chỉ vì dịch vụ được gọi là “managed”.

## 9. Đưa yêu cầu vào hợp đồng

Kết quả thẩm định cần chuyển thành nghĩa vụ có thể thực thi. Điều khoản bảo mật nên cụ thể, phù hợp mức rủi ro và được pháp chế, mua sắm, an toàn thông tin cùng chủ sở hữu dịch vụ xem xét.

Các chủ đề hợp đồng thường gồm:

- Phạm vi dịch vụ, dữ liệu, mục đích xử lý và vai trò của các bên.
- Yêu cầu bảo mật tối thiểu, tiêu chuẩn và kiểm soát áp dụng.
- Quản lý danh tính, quyền đặc quyền, truy cập từ xa và thu hồi quyền.
- Mã hóa, quản lý khóa, lưu trữ, sao lưu và phục hồi.
- Logging, giám sát, lưu bằng chứng và cung cấp báo cáo.
- Thông báo sự cố trong thời hạn đã thỏa thuận và nghĩa vụ hỗ trợ điều tra.
- Quyền đánh giá, kiểm toán hoặc nhận báo cáo assurance phù hợp.
- Quản lý nhà thầu phụ, thay đổi bên xử lý và chuyển dữ liệu.
- Vị trí dữ liệu, chuyển dữ liệu xuyên biên giới và nghĩa vụ liên quan.
- SLA, RTO/RPO hoặc mục tiêu phục hồi khi phù hợp với dịch vụ.
- Quản lý lỗ hổng, bản vá, thay đổi và thông báo rủi ro trọng yếu.
- Bảo mật nhân sự, đào tạo, cam kết và xử lý vi phạm.
- Quyền sở hữu dữ liệu, khả năng xuất dữ liệu, định dạng và hỗ trợ chuyển đổi.
- Chấm dứt, thu hồi quyền, xóa dữ liệu, xác nhận xóa và lưu giữ theo nghĩa vụ.
- Trách nhiệm, bồi thường, bảo hiểm và xử lý tranh chấp theo đánh giá pháp lý.

Điều khoản cần đủ rõ để xác định ai phải làm gì, trong thời hạn nào, cung cấp bằng chứng gì và hậu quả khi không thực hiện. Các cam kết chung như “nhà cung cấp sẽ bảo đảm an toàn thông tin ở mức phù hợp” khó kiểm chứng nếu không có tiêu chí hoặc phụ lục cụ thể.

### Điều khoản thông báo sự cố

Hợp đồng nên xác định sự kiện nào phải thông báo, kênh liên hệ, thời hạn ban đầu, nội dung tối thiểu, tần suất cập nhật và nghĩa vụ phối hợp. Cần làm rõ nhà cung cấp phải thông báo cả khi nghi ngờ ảnh hưởng đến dữ liệu hoặc dịch vụ của tổ chức, không chỉ khi đã xác định đầy đủ nguyên nhân. Thời hạn hợp đồng cần tương thích với thời hạn pháp lý và khả năng ứng phó của tổ chức.

## 10. Quản lý vòng đời bên thứ ba

Rủi ro cần được quản lý từ lúc phát sinh nhu cầu đến khi quan hệ kết thúc. Một vòng đời tham khảo gồm:

1. **Yêu cầu và lập kế hoạch:** xác định nhu cầu, mục tiêu, dữ liệu, phạm vi và mức trọng yếu.
2. **Sàng lọc và lựa chọn:** xác định nhà cung cấp đủ điều kiện và so sánh phương án.
3. **Thẩm định:** đánh giá bảo mật, quyền riêng tư, vận hành, tài chính, pháp lý và phụ thuộc.
4. **Phê duyệt rủi ro:** xem xét khoảng trống, biện pháp giảm thiểu và rủi ro còn lại.
5. **Đàm phán và ký hợp đồng:** đưa yêu cầu và quyền giám sát vào nghĩa vụ.
6. **Onboarding và triển khai:** cấp quyền tối thiểu, xác nhận luồng dữ liệu, cấu hình và kiểm tra trước vận hành.
7. **Vận hành và giám sát:** theo dõi SLA, sự cố, thay đổi, bằng chứng và hành động khắc phục.
8. **Đánh giá lại:** thực hiện theo chu kỳ hoặc khi có thay đổi/sự kiện.
9. **Gia hạn hoặc thay đổi:** đánh giá nhu cầu, điều khoản, mức rủi ro và khả năng thay thế trước khi gia hạn.
10. **Chấm dứt và thoát:** thu hồi quyền, chuyển giao dữ liệu, xóa bản sao, đóng tích hợp và xác nhận hoàn tất.

```mermaid
flowchart TD
    A[Nhu cầu sử dụng dịch vụ] --> B[Sàng lọc và phân tầng trọng yếu]
    B --> C[Due diligence và đánh giá rủi ro]
    C --> D{Rủi ro có thể quản lý?}
    D -->|Không| X[Từ chối hoặc thiết kế phương án khác]
    D -->|Có, có điều kiện| E[Phê duyệt và đàm phán điều khoản]
    E --> F[Onboarding và kiểm tra trước vận hành]
    F --> G[Giám sát và rà soát định kỳ]
    G --> H{Có thay đổi hoặc sự cố?}
    H -->|Có| I[Đánh giá lại và xử lý]
    I --> G
    H -->|Không| J{Gia hạn hay chấm dứt?}
    J -->|Gia hạn| C
    J -->|Chấm dứt| K[Exit: thu hồi quyền, chuyển/xóa dữ liệu]
    K --> L[Đóng hồ sơ và lưu bằng chứng]
```

## 11. Onboarding và cấp quyền an toàn

Trước khi nhà cung cấp truy cập hệ thống hoặc dữ liệu, tổ chức cần xác nhận các điều kiện đã được đáp ứng. Việc onboarding có thể gồm:

- Xác minh pháp nhân, nhân sự và đầu mối liên hệ.
- Chỉ định business owner, contract owner và technical owner.
- Xác định phạm vi dữ liệu, hệ thống, môi trường và mục đích truy cập.
- Cấp danh tính riêng cho từng cá nhân hoặc workload khi khả thi.
- Áp dụng MFA, quyền tối thiểu, thời hạn truy cập và cơ chế phê duyệt.
- Dùng kênh truy cập được kiểm soát, ghi log và giám sát phiên đặc quyền.
- Quy định tài khoản khẩn cấp, tài khoản dịch vụ và xử lý khi nhân sự thay đổi.
- Xác nhận đào tạo, cam kết bảo mật và yêu cầu xử lý dữ liệu.
- Kiểm tra tích hợp, luồng dữ liệu, cấu hình và quy trình ứng phó.

Không nên dùng tài khoản chia sẻ nếu có thể cấp danh tính riêng. Nếu một thiết bị hoặc dịch vụ yêu cầu tài khoản dùng chung vì giới hạn kỹ thuật, cần có owner, kho lưu trữ bí mật, kiểm soát truy cập, luân chuyển, ghi nhận sử dụng và biện pháp giám sát phù hợp.

## 12. Giám sát trong thời gian cung cấp dịch vụ

Sau khi dịch vụ đi vào hoạt động, tổ chức cần theo dõi xem nhà cung cấp còn đáp ứng yêu cầu và giả định rủi ro ban đầu hay không. Cường độ giám sát dựa trên mức trọng yếu, thay đổi và kết quả trước đó.

Các hoạt động giám sát có thể gồm:

- Theo dõi SLA, tính sẵn sàng, thời gian phản hồi và chất lượng dịch vụ.
- Rà soát báo cáo kiểm toán, chứng chỉ và kết quả kiểm thử mới.
- Theo dõi lỗ hổng, sự cố, cảnh báo và phát hiện liên quan.
- Xem xét thay đổi về pháp nhân, quyền sở hữu, địa điểm, nền tảng và bên thầu phụ.
- Rà soát tài khoản, quyền truy cập, danh tính nhà cung cấp và phiên đặc quyền.
- Xác minh việc khắc phục phát hiện và ngoại lệ.
- Kiểm tra diễn tập phục hồi, sao lưu, khôi phục và kế hoạch liên tục.
- Theo dõi tình hình tài chính, tranh chấp hoặc dấu hiệu nhà cung cấp mất khả năng cung cấp.
- Đánh giá rủi ro tập trung và mức độ phụ thuộc vào dịch vụ dùng chung.

Một chứng chỉ hoặc báo cáo kiểm toán có thời hạn không thay thế giám sát liên tục. Khi có thay đổi quan trọng hoặc sự cố, tổ chức cần đánh giá lại ngay cả khi kỳ đánh giá định kỳ chưa đến.

### Tần suất giám sát theo mức rủi ro

| Mức trọng yếu | Cách giám sát tham khảo |
|---|---|
| Trọng yếu | Theo dõi chỉ số dịch vụ thường xuyên; rà soát bằng chứng và rủi ro theo chu kỳ ngắn; báo cáo sự cố/thay đổi trọng yếu ngay; kiểm tra kế hoạch thoát và phục hồi |
| Cao | Theo dõi SLA và phát hiện; đánh giá định kỳ; rà soát quyền và báo cáo assurance; theo dõi hành động khắc phục |
| Trung bình | Rà soát theo chu kỳ phù hợp; cập nhật khi có thay đổi; kiểm tra hồ sơ và cam kết trọng yếu |
| Thấp | Theo dõi hợp đồng và sự kiện cơ bản; đánh giá lại khi phạm vi, dữ liệu hoặc quyền truy cập thay đổi |

Chu kỳ cụ thể cần được định nghĩa trong quy trình nội bộ, dựa trên rủi ro và nghĩa vụ. Không nên áp dụng lịch minh họa như một ngưỡng phổ quát cho mọi nhà cung cấp.

## 13. Quản lý thay đổi và rủi ro bên thứ tư

Nhà cung cấp có thể thay đổi nền tảng, địa điểm, bên thầu phụ, mô hình hỗ trợ, quyền sở hữu hoặc điều kiện tài chính. Những thay đổi này có thể làm thay đổi hồ sơ rủi ro ngay cả khi chức năng dịch vụ đối với người dùng không đổi.

Hợp đồng và quy trình cần xác định thay đổi nào phải được thông báo trước hoặc phê duyệt. Các sự kiện quan trọng gồm:

- Thêm hoặc thay thế bên thầu phụ xử lý dữ liệu hoặc vận hành hệ thống.
- Chuyển dữ liệu sang vùng địa lý hoặc pháp nhân khác.
- Thay đổi quyền truy cập, mô hình hỗ trợ hoặc kiến trúc tích hợp.
- Thay đổi nền tảng, cơ chế mã hóa, lưu trữ hoặc sao lưu.
- Sáp nhập, mua lại, chuyển quyền sở hữu hoặc tái cấu trúc nhà cung cấp.
- Ngừng một tính năng, thay đổi SLA hoặc thông báo hết hỗ trợ.
- Sự cố nghiêm trọng, vi phạm hoặc phát hiện kiểm toán trọng yếu.

Đối với bên thứ tư, cần biết nhà cung cấp chính sử dụng những phụ thuộc nào có thể ảnh hưởng đáng kể đến dịch vụ. Tổ chức có thể yêu cầu nhà cung cấp công bố danh sách bên thầu phụ trọng yếu, thông báo thay đổi, nêu trách nhiệm, cung cấp bằng chứng phù hợp và bảo đảm các nghĩa vụ bảo mật được truyền xuống chuỗi cung ứng.

Không phải lúc nào tổ chức cũng có quyền kiểm toán trực tiếp mọi bên thứ tư. Khi đó, có thể sử dụng báo cáo assurance của nhà cung cấp chính, quyền yêu cầu thông tin, kiểm tra độc lập theo phạm vi, hoặc điều khoản bảo đảm nhà cung cấp chính chịu trách nhiệm về bên thầu phụ. Cần đánh giá liệu các cơ chế đó có đủ để quản lý rủi ro thực tế hay không.

## 14. Rủi ro tập trung và phụ thuộc nhà cung cấp

Rủi ro tập trung (concentration risk) xuất hiện khi nhiều dịch vụ hoặc hoạt động trọng yếu phụ thuộc vào cùng một nhà cung cấp, nền tảng, khu vực địa lý hoặc chuỗi bên thầu phụ. Một sự cố đơn lẻ có thể ảnh hưởng đồng thời đến nhiều dịch vụ.

Ví dụ, tổ chức có thể dùng cùng một cloud provider cho hệ thống khách hàng, dữ liệu phân tích và nền tảng dự phòng. Nếu khu vực cloud đó gặp sự cố lớn, cả hệ thống chính lẫn một phần phương án dự phòng có thể bị ảnh hưởng.

Khi đánh giá tập trung, cần xem xét:

- Bao nhiêu dịch vụ và quy trình trọng yếu phụ thuộc vào cùng một nhà cung cấp?
- Các dịch vụ có dùng chung vùng địa lý, hạ tầng, danh tính hoặc bên thầu phụ không?
- Nhà cung cấp có khả năng thay thế thực tế hay không?
- Thời gian, chi phí và rủi ro chuyển đổi là bao nhiêu?
- Dữ liệu có thể xuất theo định dạng sử dụng được không?
- Có thể vận hành tạm thời hoặc chuyển sang nhà cung cấp khác không?
- Kế hoạch liên tục có thực sự độc lập với điểm lỗi chung không?
- Tổ chức có thể khôi phục từ bản sao do mình kiểm soát không?

Biện pháp có thể gồm đa dạng hóa nhà cung cấp, kiến trúc đa vùng hoặc đa nền tảng, lưu bản sao độc lập, chuẩn hóa định dạng dữ liệu, kiểm thử portability, giới hạn mức tập trung và xây dựng phương án vận hành thay thế. Đa dạng hóa cũng tạo thêm độ phức tạp và chi phí; cần cân nhắc tổng rủi ro thay vì mặc định nhiều nhà cung cấp luôn an toàn hơn.

## 15. Ứng phó sự cố liên quan đến nhà cung cấp

Khi nhà cung cấp gặp sự cố, tổ chức cần phối hợp nhanh nhưng vẫn duy trì quyền kiểm soát đối với quyết định và nghĩa vụ của mình. Kế hoạch ứng phó cần xác định đầu mối liên hệ, ngưỡng thông báo, dữ liệu cần cung cấp và cách phối hợp điều tra.

Các bước thường gồm:

1. Nhận thông báo hoặc phát hiện sự cố qua giám sát nội bộ.
2. Xác định dịch vụ, dữ liệu, tài sản, môi trường và bên thầu phụ bị ảnh hưởng.
3. Kích hoạt incident response và business continuity theo mức độ nghiêm trọng.
4. Yêu cầu nhà cung cấp cung cấp thông tin, log, phạm vi, biện pháp cô lập và tiến độ.
5. Đánh giá tác động đến khách hàng, nghĩa vụ pháp lý, hợp đồng và hoạt động.
6. Quyết định giới hạn kết nối, thu hồi quyền, chuyển dịch vụ hoặc tạm ngừng xử lý nếu cần.
7. Bảo toàn bằng chứng và phối hợp điều tra theo trách nhiệm đã thỏa thuận.
8. Thực hiện thông báo theo yêu cầu và thẩm quyền.
9. Theo dõi khôi phục, xác minh an toàn trước khi kết nối lại.
10. Đánh giá sau sự cố, nguyên nhân gốc, rủi ro còn lại và hành động ngăn tái diễn.

Tổ chức không nên chỉ dựa vào thông báo tổng quát của nhà cung cấp như “đã xử lý xong”. Cần biết dịch vụ nào bị ảnh hưởng, dữ liệu nào có thể liên quan, biện pháp nào đã thực hiện và bằng chứng nào hỗ trợ kết luận. Nếu thông tin chưa đầy đủ, cần ghi rõ bất định và áp dụng biện pháp tạm thời tương xứng.

## 16. Kết thúc quan hệ và kế hoạch thoát (exit management)

Kết thúc hợp đồng là giai đoạn có rủi ro đáng kể. Nếu không chuẩn bị trước, tổ chức có thể mất quyền truy cập dữ liệu, không chuyển được dịch vụ, để sót tài khoản nhà cung cấp hoặc tiếp tục lưu dữ liệu ở hệ thống bên ngoài.

Kế hoạch thoát nên xác định:

- Điều kiện kích hoạt và người có quyền quyết định chấm dứt.
- Dịch vụ, dữ liệu, hệ thống, tài khoản và tích hợp cần xử lý.
- Phương án chuyển dữ liệu, định dạng, thời hạn và kiểm tra tính toàn vẹn.
- Nguồn lực, chi phí, lịch chuyển đổi và phương án dự phòng.
- Thu hồi tài khoản, token, chứng thư, khóa và quyền truy cập từ xa.
- Ngừng kết nối, API, agent, VPN và quyền hỗ trợ.
- Xóa dữ liệu, bản sao và thông tin xác thực theo nghĩa vụ lưu giữ.
- Xác nhận xóa hoặc bàn giao từ nhà cung cấp và bên thầu phụ.
- Xử lý thiết bị, hồ sơ, tài liệu và tài sản vật lý.
- Lưu bằng chứng, đóng hợp đồng và chuyển trách nhiệm vận hành.

Với nhà cung cấp trọng yếu, kế hoạch thoát cần được xem xét và kiểm thử trước khi xảy ra khủng hoảng. Tổ chức nên biết thời gian thực tế để xuất dữ liệu, chuyển workload, thiết lập quyền và khôi phục hoạt động. Một điều khoản cho phép chấm dứt hợp đồng không đồng nghĩa tổ chức có thể rời dịch vụ ngay mà không gián đoạn.

## 17. Vai trò và trách nhiệm

Quản trị rủi ro bên thứ ba cần sự phối hợp giữa nghiệp vụ, mua sắm, pháp chế, an toàn thông tin, quản trị rủi ro, công nghệ và các chủ sở hữu dịch vụ.

| Vai trò | Trách nhiệm thường gặp |
|---|---|
| Business/service owner | Xác định nhu cầu, mục đích, tác động nghiệp vụ, mức trọng yếu và rủi ro của dịch vụ |
| Vendor/contract owner | Quản lý quan hệ, hợp đồng, SLA, gia hạn, thay đổi và hồ sơ nhà cung cấp |
| Risk owner | Chịu trách nhiệm về rủi ro còn lại và quyết định ứng phó/chấp nhận trong thẩm quyền |
| Security function | Đưa ra yêu cầu, thẩm định bảo mật, theo dõi phát hiện và thách thức đánh giá |
| Privacy/data protection function | Đánh giá dữ liệu cá nhân, mục đích xử lý, chuyển dữ liệu và quyền của chủ thể dữ liệu |
| Procurement | Tổ chức lựa chọn, kiểm tra điều kiện mua sắm và đưa yêu cầu vào quy trình hợp đồng |
| Legal/compliance | Rà soát nghĩa vụ pháp lý, hợp đồng, quyền kiểm toán, trách nhiệm và thông báo |
| Technical owner/IT operations | Đánh giá kiến trúc, tích hợp, quyền truy cập, cấu hình và khả năng vận hành |
| Business continuity/incident response | Đánh giá phục hồi, phụ thuộc, kế hoạch liên tục và phối hợp sự cố |
| Internal audit/assurance | Đánh giá độc lập hiệu quả governance và kiểm soát theo mandate |

Một người có thể kiêm nhiều vai trò, nhưng cần xác định rõ ai sở hữu dịch vụ, ai sở hữu rủi ro, ai quản lý hợp đồng và ai có quyền phê duyệt ngoại lệ. Không nên để bộ phận mua sắm tự quyết định chấp nhận rủi ro an toàn thông tin chỉ vì họ quản lý quan hệ thương mại.

### Ma trận RACI tham khảo

| Hoạt động | Business owner | Procurement/contract owner | Security/risk | Legal/privacy | Technical owner | Risk approver |
|---|---|---|---|---|---|---|
| Xác định nhu cầu và phạm vi | A/R | C | C | C | C | I |
| Phân tầng trọng yếu | A/R | C | R/C | C | C | I |
| Thẩm định bảo mật | C | I | A/R | C | R/C | I |
| Rà soát điều khoản | C | R | C | A/R | C | I |
| Chấp thuận lựa chọn nhà cung cấp | A/R theo mandate | R/C | C | C | C | A theo ngưỡng |
| Chấp nhận rủi ro còn lại | R/đề xuất | C | C/challenge | C | C | A/R |
| Giám sát dịch vụ | A | R | R/C | C | R | I |
| Xử lý sự cố | A theo dịch vụ | C | R/C | C | R | I hoặc quyết định theo ngưỡng |
| Exit và thu hồi quyền | A | R | C | C | R | I hoặc phê duyệt theo ngưỡng |

RACI cần được điều chỉnh theo cơ cấu và chính sách ủy quyền thực tế. Mỗi hoạt động quan trọng nên có một người chịu trách nhiệm cuối cùng; vai trò tham vấn không làm thay đổi trách nhiệm của owner.

## 18. Đánh giá rủi ro và quyết định chấp nhận

Kết quả thẩm định cần được chuyển thành hồ sơ rủi ro có thể theo dõi. Một risk scenario nên mô tả tài sản, mối đe dọa, điểm yếu, sự kiện, hậu quả và các kiểm soát hiện có.

Ví dụ: “Nếu nhà cung cấp hỗ trợ ứng dụng CRM không thu hồi tài khoản của nhân viên đã rời dự án, tài khoản có thể bị sử dụng trái phép để truy cập dữ liệu khách hàng, gây lộ thông tin và ảnh hưởng nghĩa vụ hợp đồng.”

Khi đánh giá, cần xem xét:

- Rủi ro vốn có trước khi tính đến kiểm soát.
- Kiểm soát của nhà cung cấp và kiểm soát thuộc trách nhiệm của tổ chức.
- Bằng chứng về thiết kế và hiệu quả vận hành.
- Phụ thuộc bên thứ tư và điểm tập trung.
- Tác động đến bảo mật, toàn vẹn, sẵn sàng, quyền riêng tư, pháp lý và hoạt động.
- Rủi ro còn lại sau kiểm soát và mức độ bất định.
- Phương án giảm thiểu, chuyển giao, tránh hoặc chấp nhận rủi ro.
- Người có thẩm quyền, thời hạn và điều kiện xem xét lại.

Nếu rủi ro còn lại vượt khẩu vị, tổ chức cần xử lý hoặc chuyển cấp theo quy định. Việc nhà cung cấp đồng ý chịu trách nhiệm theo hợp đồng không tự động làm rủi ro biến mất; tổ chức vẫn có thể chịu tác động trực tiếp đối với khách hàng, hoạt động hoặc nghĩa vụ của mình.

## 19. Chỉ số và báo cáo third-party risk

Chỉ số giúp lãnh đạo nhận biết mức độ phơi nhiễm và chất lượng quản trị nhà cung cấp. Cần kết hợp chỉ số về danh mục, thẩm định, kiểm soát, sự cố và khả năng thoát.

| Góc nhìn | Chỉ số minh họa | Câu hỏi quản trị |
|---|---|---|
| Phạm vi | Tỷ lệ nhà cung cấp trọng yếu có owner và hồ sơ dịch vụ đầy đủ | Tổ chức có biết ai cung cấp dịch vụ trọng yếu không? |
| Thẩm định | Tỷ lệ nhà cung cấp trọng yếu được thẩm định trước hợp đồng hoặc trước khi truy cập | Rủi ro có được xem xét trước khi phát sinh phụ thuộc không? |
| Phát hiện | Số phát hiện nghiêm trọng chưa khắc phục và tuổi phát hiện | Khoảng trống nào còn tồn tại và kéo dài bao lâu? |
| Hợp đồng | Tỷ lệ hợp đồng trọng yếu có điều khoản bảo mật, thông báo sự cố, kiểm toán và exit phù hợp | Nghĩa vụ có thể thực thi và kiểm chứng không? |
| Truy cập | Số tài khoản nhà cung cấp quá hạn hoặc không có owner; tỷ lệ quyền được rà soát | Quyền truy cập có được kiểm soát trong vòng đời không? |
| Sự cố | Số sự cố liên quan nhà cung cấp, thời gian thông báo và thời gian khôi phục | Năng lực phối hợp và phản ứng có đáp ứng không? |
| Tập trung | Tỷ lệ dịch vụ trọng yếu phụ thuộc vào một nhà cung cấp/nền tảng/khu vực | Có điểm lỗi chung hoặc lock-in đáng kể không? |
| Exit | Tỷ lệ nhà cung cấp trọng yếu có kế hoạch thoát được kiểm thử | Tổ chức có thể chuyển đổi trong điều kiện thực tế không? |

Mỗi chỉ số cần có định nghĩa, phạm vi, nguồn dữ liệu, owner, tần suất và ngưỡng hành động. Ví dụ, tỷ lệ thẩm định hoàn tất cao không chứng minh rủi ro thấp nếu thẩm định chỉ dựa trên bảng hỏi hoặc bỏ qua dịch vụ và bên thầu phụ thực tế. Báo cáo cần giải thích mức độ nghiêm trọng, xu hướng và các trường hợp chưa xác minh.

## 20. Tình huống thực hành: nhà cung cấp SaaS xử lý dữ liệu khách hàng

Một doanh nghiệp sử dụng nền tảng SaaS để quản lý yêu cầu hỗ trợ khách hàng. Nhà cung cấp lưu trữ hồ sơ khách hàng, tệp đính kèm và lịch sử trao đổi; nhân viên của nhà cung cấp có thể hỗ trợ xử lý sự cố. Nhà cung cấp dùng một cloud provider và một dịch vụ email bên ngoài.

### Nhận diện và phân tầng

Business owner xác định dịch vụ hỗ trợ khách hàng có ảnh hưởng đáng kể đến hoạt động và xử lý dữ liệu nhạy cảm. Nhà cung cấp được xếp nhóm trọng yếu hoặc cao theo tiêu chí nội bộ. Hồ sơ ghi nhận dữ liệu, tài khoản quản trị, vị trí xử lý, tích hợp, cloud provider và dịch vụ email.

### Thẩm định

Nhóm an toàn thông tin xem xét IAM, MFA, phân quyền, mã hóa, logging, ứng phó sự cố, kiểm thử và quản lý bên thầu phụ. Privacy/legal xem xét mục đích xử lý, vị trí dữ liệu, thời hạn lưu, chuyển dữ liệu và điều khoản xử lý dữ liệu. Nhóm vận hành đánh giá SLA, sao lưu, phục hồi và khả năng xuất dữ liệu.

Nhà cung cấp gửi chứng chỉ và báo cáo assurance. Reviewer kiểm tra phạm vi dịch vụ, pháp nhân, thời kỳ, ngoại lệ và các kiểm soát khách hàng phải tự cấu hình. Báo cáo cho thấy hạ tầng cloud được đánh giá, nhưng việc phân quyền trong tenant và cấu hình chia sẻ dữ liệu thuộc trách nhiệm khách hàng.

### Hợp đồng và onboarding

Hợp đồng quy định yêu cầu MFA cho truy cập quản trị, thông báo sự cố, quyền nhận báo cáo, phê duyệt bên thầu phụ trọng yếu, vị trí xử lý, hỗ trợ xuất dữ liệu và xác nhận xóa khi chấm dứt. Trước khi vận hành, tổ chức cấu hình SSO, giới hạn quyền hỗ trợ, bật log, kiểm tra tích hợp và xác định đầu mối ứng phó.

### Giám sát và sự cố

Trong kỳ giám sát, nhà cung cấp thông báo thay đổi cloud region và thêm một bên thầu phụ xử lý email. Tổ chức đánh giá tác động đến vị trí dữ liệu và luồng thông tin, yêu cầu bằng chứng và phê duyệt theo quy trình. Sau đó, một tài khoản hỗ trợ bị nghi ngờ truy cập bất thường. Tổ chức yêu cầu nhà cung cấp bảo toàn log, thu hồi phiên, xác định hồ sơ có thể bị truy cập và cập nhật theo thời hạn đã thỏa thuận.

### Exit

Khi tổ chức quyết định chuyển nền tảng, kế hoạch exit yêu cầu xuất hồ sơ và tệp đính kèm theo định dạng đã thống nhất, xác minh số lượng và tính toàn vẹn, chuyển tích hợp, thu hồi tài khoản nhà cung cấp, xóa dữ liệu và bản sao theo nghĩa vụ, nhận xác nhận xóa và lưu bằng chứng. Risk owner xem xét rủi ro trong giai đoạn chuyển tiếp.

Tình huống cho thấy third-party risk không kết thúc ở bước thẩm định. Tổ chức cần quản lý cả rủi ro kỹ thuật, dữ liệu, hợp đồng, bên thầu phụ, thay đổi và khả năng rời dịch vụ.

## 21. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ đánh giá nhà cung cấp trước khi ký | Rủi ro thay đổi nhưng không được nhận diện trong thời gian hợp tác | Duy trì giám sát và đánh giá lại theo sự kiện |
| Dùng một bộ câu hỏi cho mọi nhà cung cấp | Tốn nguồn lực và có thể bỏ sót rủi ro đặc thù | Phân tầng và tailoring theo dịch vụ, dữ liệu và quyền truy cập |
| Chỉ đánh giá pháp nhân, không đánh giá dịch vụ | Bỏ qua khác biệt về phạm vi, địa điểm và bên thầu phụ | Xác định đúng dịch vụ, hệ thống, thời kỳ và mô hình vận hành |
| Coi chứng chỉ là bằng chứng đầy đủ | Không phát hiện ngoại lệ hoặc trách nhiệm khách hàng | Kiểm tra phạm vi, báo cáo, phát hiện và bằng chứng bổ sung |
| Không nhận diện bên thứ tư | Điểm yếu trong chuỗi phụ thuộc bị bỏ sót | Yêu cầu thông tin bên thầu phụ trọng yếu và thông báo thay đổi |
| Cho rằng thuê ngoài chuyển toàn bộ trách nhiệm | Tổ chức không quản lý rủi ro và nghĩa vụ của mình | Xác định shared responsibility và owner nội bộ |
| Hợp đồng chỉ có cam kết chung | Khó yêu cầu thông báo, bằng chứng hoặc khắc phục | Đưa yêu cầu, thời hạn, quyền và tiêu chí cụ thể vào hợp đồng |
| Không rà soát quyền truy cập nhà cung cấp | Tài khoản cũ hoặc quyền quá rộng còn tồn tại | Cấp quyền tối thiểu, định danh riêng và thu hồi theo vòng đời |
| Không xem xét tập trung và lock-in | Nhiều dịch vụ có thể bị ảnh hưởng bởi một sự cố | Đánh giá phụ thuộc chung và kiểm thử phương án thay thế |
| Không kiểm thử kế hoạch exit | Không thể chuyển dịch vụ hoặc lấy dữ liệu khi cần | Lập kế hoạch sớm và diễn tập chuyển đổi |
| Chấp nhận rủi ro không có thời hạn | Ngoại lệ kéo dài mà không được xem xét | Ghi người phê duyệt, biện pháp bù trừ và ngày xem xét lại |

## 22. Quy trình rà soát định kỳ hồ sơ bên thứ ba

Một đợt rà soát định kỳ có thể thực hiện theo trình tự:

1. Xác định danh sách nhà cung cấp và dịch vụ thuộc kỳ rà soát.
2. Xác nhận owner, mức trọng yếu, dữ liệu và quyền truy cập hiện tại.
3. Kiểm tra thay đổi về pháp nhân, dịch vụ, vị trí, kiến trúc và bên thầu phụ.
4. Rà soát báo cáo assurance, chứng chỉ, SLA, sự cố và phát hiện mới.
5. Đối chiếu quyền truy cập, tài khoản và phiên hỗ trợ của nhà cung cấp.
6. Đánh giá tình trạng khắc phục và ngoại lệ còn hiệu lực.
7. Xem xét phụ thuộc tập trung, khả năng thay thế và phương án liên tục.
8. Cập nhật hồ sơ rủi ro, chỉ số và mức phân tầng.
9. Xác định hành động, người phụ trách, thời hạn và quyết định cần chuyển cấp.
10. Lưu bằng chứng và xác định ngày hoặc sự kiện rà soát tiếp theo.

## 23. Mẫu hồ sơ đánh giá rủi ro bên thứ ba

| Trường | Nội dung cần ghi |
|---|---|
| Vendor/service ID | Mã nhà cung cấp và dịch vụ được đánh giá |
| Business owner | Người chịu trách nhiệm về nhu cầu và tác động nghiệp vụ |
| Contract owner | Người quản lý hợp đồng và gia hạn |
| Service description | Chức năng, phạm vi, SLA và môi trường |
| Data and access | Dữ liệu xử lý, vị trí, quyền truy cập và tích hợp |
| Criticality | Mức trọng yếu và căn cứ phân tầng |
| Subcontractors | Bên thầu phụ và phụ thuộc trọng yếu |
| Risk scenarios | Kịch bản rủi ro và tài sản chịu ảnh hưởng |
| Due diligence | Phạm vi, phương pháp, nguồn bằng chứng và giới hạn |
| Existing controls | Kiểm soát của nhà cung cấp và khách hàng |
| Findings | Khoảng trống, nguyên nhân, tác động và mức ưu tiên |
| Residual risk | Rủi ro còn lại sau kiểm soát |
| Treatment/acceptance | Phương án xử lý, owner và người phê duyệt |
| Contract clauses | Nghĩa vụ bảo mật, sự cố, kiểm toán, bên thầu phụ và exit |
| Monitoring plan | Chỉ số, nguồn, tần suất và trigger đánh giá lại |
| Exit plan | Chuyển dữ liệu, thu hồi quyền, xóa và xác nhận |
| Review date | Ngày đánh giá và sự kiện kích hoạt lần tiếp theo |

Hồ sơ nên liên kết đến bằng chứng gốc hoặc bản trích xuất có kiểm soát. Không nên lưu bí mật truy cập, token hoặc dữ liệu cá nhân không cần thiết trong hồ sơ đánh giá. Thông tin nhạy cảm của nhà cung cấp cần được phân quyền và lưu giữ theo mục đích.

## Tự kiểm tra

Khi thiết lập hoặc rà soát chương trình third-party risk, hãy tự hỏi:

- Tổ chức đã nhận diện đầy đủ nhà cung cấp, dịch vụ, SaaS và phụ thuộc liên quan chưa?
- Mỗi dịch vụ có business owner, contract owner và technical owner rõ ràng không?
- Phân tầng có dựa trên dữ liệu, quyền truy cập, mức trọng yếu và khả năng thay thế không?
- Thẩm định có diễn ra trước khi dữ liệu hoặc quyền truy cập được cấp không?
- Bằng chứng có đúng phạm vi dịch vụ, pháp nhân, địa điểm và thời kỳ không?
- Shared responsibility và bên thầu phụ trọng yếu có được xác định không?
- Hợp đồng có yêu cầu bảo mật, thông báo sự cố, kiểm toán và exit đủ cụ thể không?
- Quyền truy cập nhà cung cấp có được cấp tối thiểu, rà soát và thu hồi đúng lúc không?
- Có giám sát SLA, sự cố, thay đổi, phát hiện và rủi ro tập trung không?
- Rủi ro còn lại có owner, quyết định đúng thẩm quyền và thời hạn xem xét không?
- Kế hoạch exit có thể thực hiện và đã được kiểm thử khi cần chưa?

Nếu chưa thể trả lời, cần ghi rõ khoảng trống, người phụ trách và bước xác minh. Việc thiếu thông tin từ nhà cung cấp cũng là một yếu tố cần xem xét trong đánh giá rủi ro; không nên mặc định phần chưa biết là an toàn.

## Kết luận

Third-party risk bao gồm rủi ro phát sinh từ nhà cung cấp, đối tác, nhà thầu phụ và các phụ thuộc bên ngoài có thể ảnh hưởng đến dữ liệu, hệ thống, dịch vụ và mục tiêu của tổ chức. Quản trị hiệu quả cần nhận diện đúng dịch vụ và chuỗi phụ thuộc, phân tầng theo mức trọng yếu, thẩm định trước khi hợp tác, xác định shared responsibility, đưa nghĩa vụ vào hợp đồng và giám sát trong suốt vòng đời.

Tổ chức cần theo dõi cả bảo mật, quyền riêng tư, vận hành, phục hồi, pháp lý, tài chính, tập trung và khả năng thoát. Khi có thay đổi hoặc sự cố, thông tin phải được chuyển đến đúng owner và cấp quyết định; rủi ro còn lại cần được đánh giá và chấp nhận đúng thẩm quyền. Danh mục, hồ sơ thẩm định, hợp đồng, bằng chứng giám sát và kế hoạch exit tạo thành chuỗi bằng chứng giúp tổ chức chứng minh trách nhiệm và chủ động quản lý phụ thuộc bên ngoài.
