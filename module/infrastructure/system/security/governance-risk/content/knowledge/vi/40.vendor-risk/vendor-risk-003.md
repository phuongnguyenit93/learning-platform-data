# Đánh giá evidence của vendor

## 1. Evidence của vendor là gì?

Trong quản trị rủi ro bên thứ ba, **vendor evidence (bằng chứng của nhà cung cấp)** là tài liệu, dữ liệu hoặc kết quả kiểm tra mà nhà cung cấp cung cấp để chứng minh cách họ thiết kế, triển khai và vận hành các biện pháp bảo vệ dịch vụ, hệ thống hoặc dữ liệu của tổ chức. Evidence có thể là báo cáo kiểm toán độc lập, chứng nhận, kết quả kiểm thử, chính sách, hồ sơ vận hành, log, biên bản diễn tập hoặc câu trả lời có tài liệu hỗ trợ.

**Đánh giá evidence của vendor** là quá trình xác định bằng chứng có liên quan, đáng tin cậy, đủ phạm vi, còn hiệu lực và đủ sức hỗ trợ kết luận về rủi ro của nhà cung cấp hay không. Người đánh giá cần xem tài liệu chứng minh điều gì, áp dụng cho dịch vụ nào, trong thời kỳ nào, có ngoại lệ gì, ai xác nhận và phần nào vẫn cần kiểm tra thêm.

Ví dụ, một nhà cung cấp SaaS gửi chứng nhận ISO/IEC 27001, báo cáo SOC 2 Type II, bản tóm tắt kiểm thử xâm nhập và chính sách ứng phó sự cố. Bộ tài liệu này có thể hỗ trợ đánh giá hệ thống quản lý an toàn thông tin, một số kiểm soát vận hành và năng lực xử lý sự cố. Tuy nhiên, chứng nhận có thể chỉ bao phủ một pháp nhân hoặc trung tâm dữ liệu; báo cáo SOC có thể loại trừ một dịch vụ; kiểm thử xâm nhập có thể không bao gồm môi trường production. Người đánh giá cần kiểm tra phạm vi và giới hạn trước khi kết luận.

Trong module **SECURITY_GOVERNANCE_RISK**, đánh giá evidence của vendor kết nối phân loại nhà cung cấp, đánh giá rủi ro, liên kết risk với control, kế hoạch treatment, quản lý ngoại lệ và giám sát liên tục. Mục tiêu là giúp tổ chức đưa ra quyết định dựa trên bằng chứng có thể truy vết, phân định trách nhiệm và giải trình được với lãnh đạo, khách hàng hoặc kiểm toán.

## 2. Vì sao cần đánh giá chất lượng bằng chứng?

Nhà cung cấp có thể xử lý dữ liệu nhạy cảm, vận hành hạ tầng trọng yếu, truy cập hệ thống nội bộ hoặc hỗ trợ quy trình kinh doanh. Một tuyên bố như “chúng tôi tuân thủ tiêu chuẩn ngành” chưa cho biết dịch vụ cụ thể có được bảo vệ đúng mức hay không. Tài liệu có thể đúng nhưng không liên quan đến dịch vụ đang mua, đã hết hiệu lực hoặc chỉ phản ánh một thời điểm.

Đánh giá evidence giúp tổ chức:

- Xác minh các tuyên bố về kiểm soát và năng lực bảo mật của nhà cung cấp.
- Hiểu phạm vi dịch vụ, dữ liệu, pháp nhân, địa điểm và nhà thầu phụ được bao phủ.
- Nhận diện kiểm soát yếu, ngoại lệ, phát hiện chưa khắc phục và giới hạn của báo cáo.
- Xác định phần trách nhiệm thuộc nhà cung cấp và phần tổ chức phải tự thực hiện.
- So sánh mức rủi ro với khẩu vị và yêu cầu hợp đồng.
- Quyết định chấp thuận, yêu cầu bổ sung, áp dụng kiểm soát bù trừ hoặc không sử dụng dịch vụ.
- Thiết lập đường cơ sở để theo dõi thay đổi trong suốt vòng đời hợp đồng.

Chất lượng evidence ảnh hưởng trực tiếp đến chất lượng quyết định. Nếu người đánh giá dựa vào chứng nhận không đúng phạm vi hoặc bản câu hỏi tự khai mà không xác minh, tổ chức có thể đánh giá thấp rủi ro và bỏ sót điểm yếu quan trọng.

## 3. Phân biệt claim, evidence và conclusion

Ba khái niệm cần được tách riêng:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Claim – Tuyên bố | Điều nhà cung cấp khẳng định về kiểm soát hoặc dịch vụ | “Tất cả dữ liệu khách hàng đều được mã hóa khi lưu trữ” |
| Evidence – Bằng chứng | Tài liệu hoặc dữ liệu hỗ trợ kiểm tra tuyên bố | Mô tả kiến trúc mã hóa, cấu hình, báo cáo kiểm tra và phạm vi hệ thống |
| Assessment conclusion – Kết luận đánh giá | Nhận định của tổ chức sau khi xem xét claim, evidence, phạm vi và rủi ro | “Có bằng chứng cho mã hóa ở kho dữ liệu chính; chưa xác minh bản xuất và bản sao lưu” |

Không nên chép nguyên câu trả lời của vendor vào kết luận của tổ chức. Cần ghi rõ đâu là tuyên bố của vendor, đâu là bằng chứng đã xem và đâu là nhận định của người đánh giá. Nếu bằng chứng không đủ, kết luận nên là “chưa xác minh” hoặc “cần bổ sung”, không tự suy ra là đạt.

## 4. Các loại evidence thường gặp

### 4.1. Báo cáo kiểm toán hoặc assurance độc lập

Các báo cáo độc lập có thể cung cấp nhận định về thiết kế hoặc hoạt động của một số kiểm soát trong phạm vi xác định. Ví dụ thường gặp:

- **SOC 1:** tập trung vào kiểm soát tại tổ chức dịch vụ có liên quan đến báo cáo tài chính của khách hàng sử dụng dịch vụ.
- **SOC 2:** đánh giá các kiểm soát theo tiêu chí dịch vụ được lựa chọn, thường liên quan đến bảo mật, tính sẵn sàng, toàn vẹn xử lý, bảo mật thông tin hoặc quyền riêng tư.
- **SOC 3:** báo cáo tổng quát hơn, có thể dùng để truyền đạt mức bảo đảm ở phạm vi công khai; thường ít chi tiết kiểm soát hơn báo cáo SOC 2.

Khi xem báo cáo SOC, cần xác định loại báo cáo, loại ý kiến, thời kỳ, dịch vụ và hệ thống được bao phủ, mô tả hệ thống, kiểm soát của nhà cung cấp, kiểm soát mà khách hàng phải tự thực hiện và các ngoại lệ trong kết quả kiểm tra.

SOC 1, SOC 2 và SOC 3 không phải các cấp xếp hạng chất lượng theo thứ tự cao thấp. Chúng có mục tiêu và đối tượng sử dụng khác nhau. Một báo cáo có ý kiến phù hợp vẫn không chứng minh mọi dịch vụ hoặc mọi yêu cầu của tổ chức đều được bao phủ.

### 4.2. Chứng nhận và xác nhận theo tiêu chuẩn

Ví dụ gồm chứng nhận hệ thống quản lý an toàn thông tin ISO/IEC 27001 hoặc chứng nhận theo một tiêu chuẩn khác có liên quan. Cần kiểm tra:

- Tên pháp nhân được chứng nhận.
- Phạm vi chứng nhận, địa điểm và dịch vụ được bao phủ.
- Phiên bản tiêu chuẩn và cơ quan chứng nhận.
- Ngày cấp, ngày hết hiệu lực và tình trạng chứng nhận.
- Phạm vi loại trừ hoặc địa điểm không nằm trong chứng nhận.
- Tính xác thực của chứng nhận qua nguồn xác minh phù hợp.

Chứng nhận hệ thống quản lý không có nghĩa mọi sản phẩm của nhà cung cấp đều tự động nằm trong phạm vi. Cần đọc tuyên bố phạm vi và xác nhận dịch vụ đang mua thực sự được bao phủ.

### 4.3. Kiểm thử bảo mật và đánh giá kỹ thuật

Evidence có thể gồm báo cáo kiểm thử xâm nhập, đánh giá lỗ hổng, rà soát cấu hình, kiểm thử ứng dụng, kiểm thử API, kiểm thử cloud hoặc đánh giá kiến trúc. Cần xem:

- Đơn vị thực hiện và mức độ độc lập.
- Phạm vi, môi trường, tài sản và phương pháp kiểm thử.
- Ngày thực hiện và thời gian báo cáo.
- Các phát hiện, mức độ nghiêm trọng và ảnh hưởng.
- Trạng thái khắc phục, thời gian xử lý và kết quả kiểm thử lại.
- Các giới hạn, loại trừ và điều kiện không được kiểm thử.

Một bản tóm tắt không có chi tiết có thể phù hợp để sàng lọc ban đầu nhưng chưa đủ để đánh giá phát hiện trọng yếu. Có thể yêu cầu bản trích lục đã che thông tin nhạy cảm hoặc xác nhận độc lập về trạng thái khắc phục.

### 4.4. Chính sách, tiêu chuẩn và quy trình

Chính sách và quy trình cho biết nhà cung cấp đã quy định hoạt động quản lý như thế nào. Ví dụ: chính sách quản lý truy cập, quản lý thay đổi, mã hóa, lưu giữ dữ liệu, ứng phó sự cố và quản lý nhà thầu phụ.

Tài liệu chính sách chứng minh có yêu cầu được ban hành; nó không tự chứng minh yêu cầu được thực hiện. Cần kết hợp với hồ sơ vận hành như ticket phê duyệt, log, báo cáo rà soát, kết quả kiểm thử hoặc hồ sơ xử lý sự cố.

### 4.5. Evidence vận hành

Các ví dụ gồm:

- Báo cáo rà soát quyền, danh sách tài khoản và log thu hồi.
- Log xác thực, cảnh báo, hồ sơ điều tra và phản hồi sự cố.
- Báo cáo vá lỗi, theo dõi lỗ hổng và ngoại lệ.
- Hồ sơ sao lưu, kiểm tra tính toàn vẹn và kết quả khôi phục.
- Biên bản diễn tập liên tục kinh doanh và khôi phục thảm họa.
- Hồ sơ đào tạo, kiểm tra nhận thức và quản lý nhân sự.
- Ticket thay đổi, phê duyệt, triển khai và rollback.

Evidence vận hành thường cần xem xét theo một khoảng thời gian hoặc một mẫu giao dịch, thay vì chỉ xem một tài liệu mô tả.

### 4.6. Hồ sơ hợp đồng và quản lý dịch vụ

Hợp đồng, phụ lục xử lý dữ liệu, SLA, danh sách nhà thầu phụ, điều khoản thông báo sự cố, quyền kiểm toán, kế hoạch chấm dứt và thu hồi dữ liệu có thể là bằng chứng về cam kết quản trị. Cần kiểm tra điều khoản có cụ thể, còn hiệu lực, áp dụng cho dịch vụ đang sử dụng và có thể thực thi theo cơ chế hợp đồng hay không.

### 4.7. Câu trả lời bảng hỏi và xác nhận của vendor

Bảng hỏi bảo mật giúp thu thập thông tin có cấu trúc. Tuy nhiên, câu trả lời tự khai chỉ là một nguồn thông tin. Với rủi ro cao, cần yêu cầu tài liệu hỗ trợ, xác minh phạm vi, phỏng vấn, kiểm tra độc lập hoặc điều khoản hợp đồng phù hợp.

## 5. Đọc và đánh giá báo cáo SOC

Báo cáo SOC thường là nguồn evidence quan trọng đối với dịch vụ thuê ngoài, nhưng cần đọc có hệ thống.

### 5.1. SOC Type I và Type II

- **Type I** xem xét mô tả hệ thống và tính phù hợp của thiết kế kiểm soát tại một thời điểm xác định.
- **Type II** xem xét thiết kế và việc vận hành kiểm soát trong một khoảng thời gian, dựa trên các thủ tục kiểm tra được mô tả trong báo cáo.

Type II thường cung cấp thông tin về hoạt động trong một giai đoạn dài hơn, nhưng không tự động phù hợp với mọi quyết định. Cần xem thời kỳ, phạm vi, loại kiểm soát và kết quả kiểm tra thực tế. Type I có thể hữu ích khi dịch vụ mới triển khai hoặc chưa có đủ thời gian để tạo báo cáo Type II, nhưng cần ghi rõ giới hạn về bằng chứng vận hành.

### 5.2. Đọc ý kiến của kiểm toán viên

Xác định loại ý kiến và phần giải thích liên quan. Nếu có ý kiến ngoại trừ hoặc vấn đề cần lưu ý, hãy đọc nội dung cụ thể, phạm vi ảnh hưởng và phản hồi của nhà cung cấp. Không nên chỉ nhìn tiêu đề hoặc phần tóm tắt.

Ngay cả khi ý kiến không có ngoại trừ, người đánh giá vẫn phải xem mục tiêu, phạm vi và tiêu chí của báo cáo. Ý kiến chỉ liên quan đến phạm vi được kiểm toán; nó không phải bảo đảm tuyệt đối rằng không có sự cố hoặc mọi yêu cầu của khách hàng đều được đáp ứng.

### 5.3. Xem phần mô tả hệ thống và phạm vi

Kiểm tra tên dịch vụ, thành phần hệ thống, địa điểm, trung tâm dữ liệu, quy trình, dữ liệu, giao diện và các tổ chức phụ thuộc. So sánh với kiến trúc và dịch vụ thực tế tổ chức sử dụng.

Nếu báo cáo chỉ bao phủ nền tảng lưu trữ nhưng tổ chức sử dụng thêm dịch vụ hỗ trợ, phân tích dữ liệu hoặc cổng quản trị riêng, cần xác định phần nào nằm ngoài phạm vi.

### 5.4. Kiểm tra complementary user entity controls

**Complementary user entity controls (CUECs)** là các kiểm soát mà báo cáo của tổ chức dịch vụ giả định khách hàng sử dụng phải tự thiết kế và vận hành để mục tiêu kiểm soát đạt được.

Ví dụ, vendor có thể cung cấp cơ chế xác thực và log, nhưng khách hàng vẫn phải:

- Cấp quyền đúng người và thu hồi quyền khi nhân sự thay đổi.
- Cấu hình MFA hoặc SSO theo trách nhiệm của mình.
- Rà soát tài khoản và quyền truy cập.
- Giám sát cảnh báo được gửi cho khách hàng.
- Bảo vệ thiết bị và thông tin xác thực của người dùng.

Nếu tổ chức không triển khai CUECs, kết quả assurance của vendor không đủ để chứng minh toàn bộ môi trường sử dụng dịch vụ được kiểm soát. Cần chuyển CUECs thành control nội bộ, gán owner và lưu bằng chứng.

### 5.5. Kiểm tra subservice organizations

Vendor có thể dựa vào nhà cung cấp hạ tầng, trung tâm dữ liệu, dịch vụ định danh hoặc đơn vị xử lý khác. Báo cáo có thể sử dụng phương pháp **carve-out** hoặc **inclusive**:

- Với carve-out, kiểm soát của tổ chức dịch vụ phụ thuộc có thể không nằm trong phạm vi kiểm tra chi tiết của báo cáo chính. Cần xem báo cáo riêng hoặc evidence bổ sung của đơn vị phụ thuộc.
- Với inclusive, một số kiểm soát của tổ chức dịch vụ phụ thuộc được đưa vào phạm vi báo cáo theo cách mô tả trong tài liệu.

Không nên giả định rằng mọi nhà cung cấp hạ tầng của vendor đều đã được kiểm toán trong cùng báo cáo. Cần kiểm tra mô tả hệ thống, phần tổ chức phụ thuộc và các giới hạn.

### 5.6. Xem test results và exceptions

Đọc mô tả thủ tục kiểm tra, số mẫu, kết quả và ngoại lệ. Với mỗi ngoại lệ, cần xác định:

- Control nào bị ảnh hưởng?
- Thời điểm và phạm vi ngoại lệ?
- Có phải sự kiện đơn lẻ hay vấn đề lặp lại?
- Nguyên nhân và ảnh hưởng đến dịch vụ của tổ chức?
- Vendor đã khắc phục hoặc có biện pháp bù trừ nào?
- Có kiểm thử lại hoặc evidence xác nhận đóng phát hiện không?

Một ngoại lệ không nhất thiết làm toàn bộ báo cáo mất giá trị. Tuy nhiên, tổ chức phải đánh giá mức liên quan đến risk scenario của mình và quyết định có cần hành động bổ sung hay không.

### 5.7. Xử lý khoảng trống giữa kỳ báo cáo

Nếu báo cáo SOC kết thúc trước ngày đánh giá, có thể yêu cầu **bridge letter** hoặc thông tin cập nhật về thay đổi và sự kiện kể từ ngày kết thúc kỳ báo cáo. Bridge letter thường là xác nhận do vendor cung cấp, không mặc nhiên là một cuộc kiểm toán độc lập mới.

Hãy kiểm tra thời gian từ ngày kết thúc báo cáo đến ngày hiện tại, thay đổi lớn, sự cố trọng yếu, thay đổi nhà thầu phụ và các phát hiện mới. Nếu khoảng trống dài hoặc rủi ro cao, cần evidence bổ sung hoặc đánh giá trực tiếp phù hợp.

## 6. Đánh giá chứng nhận và báo cáo kiểm thử

### 6.1. Kiểm tra chứng nhận

Với chứng nhận như ISO/IEC 27001, hãy xác minh:

1. Chứng nhận có đúng pháp nhân ký hợp đồng không?
2. Phạm vi có bao gồm dịch vụ và địa điểm liên quan không?
3. Phiên bản tiêu chuẩn và thời hạn có phù hợp không?
4. Cơ quan chứng nhận có đủ tư cách theo cơ chế công nhận phù hợp không?
5. Có địa điểm, quy trình hoặc dịch vụ trọng yếu bị loại trừ không?
6. Có thông tin về đình chỉ, thu hồi hoặc thay đổi phạm vi không?

Chứng nhận hệ thống quản lý cho thấy tổ chức đã trải qua quá trình đánh giá theo phạm vi được nêu. Nó không thay thế đánh giá từng control, không chứng minh không có lỗ hổng và không bảo đảm mọi cấu hình của khách hàng đều an toàn.

### 6.2. Kiểm tra báo cáo penetration test

Một báo cáo kiểm thử xâm nhập nên được xem xét theo:

- Đơn vị kiểm thử, tính độc lập và năng lực phù hợp.
- Mục tiêu, phạm vi, môi trường và thời điểm.
- Phương pháp và giới hạn kiểm thử.
- Phát hiện theo mức độ, ảnh hưởng và khả năng khai thác.
- Kế hoạch khắc phục và người chịu trách nhiệm.
- Kết quả retest hoặc evidence xác nhận khắc phục.
- Những hệ thống, API, thành phần hoặc loại kiểm thử bị loại trừ.

Không nên chỉ nhận một thư xác nhận “đã kiểm thử” nếu không biết phạm vi và kết quả. Với phát hiện nghiêm trọng, cần xác minh trạng thái khắc phục trước khi chấp thuận rủi ro.

### 6.3. Kiểm tra báo cáo vulnerability assessment

Báo cáo quét lỗ hổng có thể hữu ích để đánh giá mức độ cập nhật và quản lý điểm yếu, nhưng cần xem phạm vi tài sản, thời điểm quét, công cụ, cấu hình xác thực, độ bao phủ, false positive, cách ưu tiên và thời gian khắc phục. Một báo cáo sạch không chứng minh hệ thống không có lỗ hổng; có thể có tài sản không được quét hoặc loại lỗ hổng không được công cụ phát hiện.

### 6.4. Kiểm tra BCP/DR và khôi phục

Evidence có thể gồm kế hoạch liên tục kinh doanh, kế hoạch khôi phục thảm họa, kết quả diễn tập, RTO/RPO mục tiêu và kết quả thực tế. Cần xem:

- Kịch bản gián đoạn và hệ thống được bao phủ.
- Thời điểm, phạm vi và người tham gia diễn tập.
- Dữ liệu và dịch vụ có được khôi phục đầy đủ không.
- RTO/RPO thực tế có đạt mục tiêu không.
- Vấn đề phát hiện và hành động khắc phục.
- Phụ thuộc vào cloud, viễn thông, nhân sự và nhà cung cấp phụ.

Một tài liệu DR được phê duyệt không chứng minh khả năng khôi phục đã được kiểm thử thành công. Cần xem kết quả diễn tập và bằng chứng khôi phục thực tế.

## 7. Tiêu chí đánh giá chất lượng evidence

Có thể đánh giá evidence theo các chiều sau:

| Tiêu chí | Câu hỏi | Dấu hiệu evidence tốt |
|---|---|---|
| Relevance – Tính liên quan | Bằng chứng có hỗ trợ đúng risk và control đang xem xét không? | Nội dung gắn trực tiếp với dịch vụ, dữ liệu và yêu cầu |
| Scope – Phạm vi | Có bao phủ đúng pháp nhân, địa điểm, hệ thống và quy trình không? | Phạm vi được mô tả rõ, khớp với dịch vụ tổ chức sử dụng |
| Authenticity – Tính xác thực | Có thể xác minh nguồn và tính toàn vẹn không? | Có nguồn phát hành, chữ ký hoặc cơ chế xác minh phù hợp |
| Independence – Tính độc lập | Bằng chứng có được tạo hoặc xác nhận bởi bên đủ độc lập không? | Có đánh giá độc lập phù hợp với mục tiêu và phạm vi |
| Currency – Tính cập nhật | Bằng chứng có còn phản ánh trạng thái hiện tại không? | Thời kỳ, ngày phát hành và tình trạng hiệu lực rõ |
| Completeness – Tính đầy đủ | Có đủ nội dung, kết quả, ngoại lệ và giới hạn không? | Không chỉ có trang bìa hoặc câu tuyên bố chung |
| Reliability – Độ tin cậy | Nguồn, phương pháp và dữ liệu có đáng tin không? | Phương pháp phù hợp, kết quả có thể kiểm tra |
| Traceability – Khả năng truy vết | Có thể liên kết đến requirement, control, owner và quyết định không? | Có mã tham chiếu, nguồn lưu và người xác nhận |
| Remediation – Khắc phục | Phát hiện có được xử lý và xác minh không? | Có owner, thời hạn, trạng thái và retest hoặc bằng chứng đóng |

Không nhất thiết mọi evidence phải đạt cùng mức độc lập. Một bảng câu hỏi tự khai có thể phù hợp để sàng lọc rủi ro thấp; với nhà cung cấp trọng yếu xử lý dữ liệu nhạy cảm, cần bằng chứng độc lập và xác minh sâu hơn.

## 8. Đánh giá tính cập nhật và thời kỳ bằng chứng

Evidence có thể chính xác tại thời điểm phát hành nhưng không còn phản ánh trạng thái hiện tại. Cần xem ngày tạo, ngày kết thúc kỳ, thời hạn hiệu lực, ngày kiểm tra gần nhất và các thay đổi kể từ đó.

Tính cập nhật phụ thuộc loại bằng chứng và tốc độ thay đổi của dịch vụ:

- Chứng nhận có thời hạn hiệu lực, nhưng vẫn cần xác minh phạm vi và thay đổi trọng yếu.
- Báo cáo SOC Type II phản ánh một giai đoạn đã qua; cần xem khoảng trống đến ngày đánh giá.
- Penetration test có thể nhanh chóng lỗi thời sau khi kiến trúc hoặc ứng dụng thay đổi đáng kể.
- Danh sách subprocessor cần được cập nhật khi vendor thay đổi nhà thầu phụ.
- Kết quả diễn tập DR cần được xem xét sau thay đổi lớn về hệ thống hoặc phụ thuộc.
- Chính sách cần đúng phiên bản và đã được phê duyệt, nhưng vẫn cần evidence vận hành.

Tổ chức có thể thiết lập chu kỳ rà soát theo mức rủi ro, ví dụ kiểm tra hàng năm cho evidence assurance tổng thể và rà soát sớm khi có thay đổi trọng yếu. Chu kỳ cụ thể cần căn cứ vào nghĩa vụ, hợp đồng, tốc độ thay đổi và mức độ trọng yếu; không có một thời hạn chung phù hợp cho mọi vendor.

### 8.1. Xác định thời gian bao phủ

Khi xem một báo cáo theo kỳ, ghi rõ:

- Ngày bắt đầu và kết thúc kỳ báo cáo.
- Ngày phát hành.
- Ngày ký hợp đồng hoặc bắt đầu sử dụng dịch vụ.
- Ngày đánh giá hiện tại.
- Khoảng thời gian chưa được bao phủ.
- Thay đổi hoặc sự cố phát sinh trong khoảng trống.

Nếu tổ chức sử dụng dịch vụ trước kỳ báo cáo hoặc sau kỳ báo cáo, cần xác định phần nào chưa có bằng chứng và biện pháp bổ sung.

## 9. Kiểm tra phạm vi dịch vụ và shared responsibility

Nhà cung cấp thường chịu trách nhiệm một phần trong mô hình dịch vụ. Tổ chức sử dụng dịch vụ vẫn có trách nhiệm với cấu hình, danh tính, dữ liệu, thiết bị đầu cuối và quy trình của mình.

Ví dụ với dịch vụ cloud:

- Vendor có thể chịu trách nhiệm bảo vệ hạ tầng vật lý và lớp nền tảng.
- Khách hàng có thể chịu trách nhiệm cấu hình quyền, phân loại dữ liệu, quản lý khóa, thiết lập log và bảo vệ tài khoản.
- Một số trách nhiệm được chia sẻ, chẳng hạn quản lý lỗ hổng, ứng phó sự cố và khôi phục.

Không nên giả định vendor chịu trách nhiệm cho mọi lớp bảo mật. Cần đọc ma trận shared responsibility, hợp đồng, tài liệu kiến trúc và xác nhận các nghĩa vụ của khách hàng. Các nghĩa vụ này cần được chuyển thành control nội bộ có owner và evidence.

### 9.1. Kiểm tra phạm vi theo luồng dữ liệu

Vẽ hoặc xem sơ đồ dữ liệu để xác định:

1. Dữ liệu được thu thập từ đâu.
2. Dữ liệu được truyền qua thành phần nào.
3. Dữ liệu được lưu tại đâu và trong bao lâu.
4. Ai có thể truy cập, kể cả nhân sự vendor và subprocessor.
5. Dữ liệu được sao lưu hoặc xuất sang hệ thống nào.
6. Cách dữ liệu được trả lại, xóa hoặc xử lý khi kết thúc hợp đồng.

Sau đó so sánh luồng dữ liệu với phạm vi evidence. Nếu báo cáo không bao phủ thành phần lưu trữ bản sao hoặc dịch vụ hỗ trợ, cần đánh giá phần thiếu.

## 10. Đánh giá nhà thầu phụ và chuỗi cung ứng

Vendor có thể sử dụng subprocessor hoặc nhà cung cấp hạ tầng để cung cấp dịch vụ. Rủi ro có thể lan truyền qua nhiều lớp, vì vậy cần xem:

- Danh sách subprocessor và chức năng của từng bên.
- Dữ liệu hoặc quyền mà mỗi bên được tiếp cận.
- Địa điểm xử lý và lưu trữ.
- Evidence assurance của các bên trọng yếu.
- Điều khoản thông báo khi thay đổi subprocessor.
- Cơ chế quản lý, giám sát và xử lý sự cố trong chuỗi cung ứng.
- Trách nhiệm của vendor chính đối với hoạt động của bên phụ thuộc.

Không nhất thiết phải thu thập cùng một bộ tài liệu cho mọi nhà thầu phụ. Cần ưu tiên bên có quyền truy cập dữ liệu nhạy cảm, vận hành thành phần trọng yếu hoặc có khả năng làm gián đoạn dịch vụ. Với phần được carve-out khỏi báo cáo assurance, cần đánh giá evidence riêng hoặc xác định biện pháp bù trừ.

## 11. Quy trình đánh giá evidence của vendor

### Bước 1. Phân loại vendor và xác định mức độ trọng yếu

Xem xét loại dịch vụ, dữ liệu, quyền truy cập, mức phụ thuộc, khả năng thay thế, tác động gián đoạn và nghĩa vụ liên quan. Kết quả phân loại quyết định chiều sâu và tần suất thu thập evidence.

### Bước 2. Xác định yêu cầu cần xác minh

Liên kết vendor với risk scenario, requirement, control objective và điều khoản hợp đồng. Xác định điều tổ chức cần chứng minh: bảo mật dữ liệu, quản lý truy cập, tính sẵn sàng, ứng phó sự cố, khôi phục hay quản lý subprocessor.

### Bước 3. Lập danh sách evidence yêu cầu

Chọn evidence phù hợp với rủi ro. Nêu loại tài liệu, phạm vi, kỳ báo cáo, nội dung cần có và mức độ chi tiết. Yêu cầu vừa đủ để đánh giá; tránh thu thập tài liệu không liên quan hoặc dữ liệu nhạy cảm không cần thiết.

### Bước 4. Tiếp nhận và xác minh nguồn

Ghi ngày nhận, người cung cấp, nguồn phát hành, phiên bản và cách xác minh tính xác thực. Kiểm tra quyền truy cập, tính toàn vẹn và nơi lưu trữ.

### Bước 5. Kiểm tra phạm vi và tính cập nhật

Đối chiếu pháp nhân, dịch vụ, địa điểm, hệ thống, dữ liệu, kỳ báo cáo và các bên phụ thuộc với phạm vi thực tế tổ chức sử dụng. Ghi rõ khoảng trống thời gian và phần bị loại trừ.

### Bước 6. Đánh giá nội dung, kết quả và ngoại lệ

Đọc kết luận, phát hiện, mẫu kiểm tra, giới hạn và phản hồi khắc phục. Xác định control nào được hỗ trợ, control nào chưa được chứng minh và phần nào cần thêm evidence.

### Bước 7. Đánh giá shared responsibility

Xác định control do vendor thực hiện, control do tổ chức thực hiện và control chia sẻ. Chuyển trách nhiệm của tổ chức thành hành động nội bộ, có owner và bằng chứng.

### Bước 8. Xác định gap và mức rủi ro còn lại

Ghi nhận evidence gap, control gap, ngoại lệ và giả định. Đánh giá ảnh hưởng đến risk, so sánh với khẩu vị và xác định cần bổ sung kiểm soát hoặc điều kiện hợp đồng nào.

### Bước 9. Đưa ra quyết định và phê duyệt

Có thể chấp thuận, chấp thuận có điều kiện, yêu cầu bổ sung, giới hạn phạm vi, trì hoãn kết nối, áp dụng biện pháp bù trừ hoặc không sử dụng vendor. Quyết định cần đúng thẩm quyền và có căn cứ.

### Bước 10. Lưu hồ sơ và theo dõi liên tục

Lưu evidence, kết quả đánh giá, gap, owner, thời hạn, quyết định và lịch rà soát. Cập nhật khi vendor thay đổi dịch vụ, có sự cố, thay đổi subprocessor, hết hạn chứng nhận hoặc xuất hiện báo cáo mới.

\`\`\`mermaid
flowchart TD
    A[Phân loại vendor và mức trọng yếu] --> B[Xác định risk và yêu cầu cần xác minh]
    B --> C[Lập danh sách evidence]
    C --> D[Tiếp nhận và xác minh nguồn]
    D --> E[Kiểm tra phạm vi và tính cập nhật]
    E --> F[Đánh giá nội dung, ngoại lệ và khắc phục]
    F --> G[Kiểm tra shared responsibility]
    G --> H[Đánh giá gap và residual risk]
    H --> I[Quyết định và phê duyệt]
    I --> J[Lưu hồ sơ và giám sát liên tục]
\`\`\`

## 12. Mức độ kiểm tra theo rủi ro

Chiều sâu đánh giá cần tương xứng với mức rủi ro. Có thể sử dụng mô hình ba mức tham khảo:

| Mức vendor | Đặc điểm | Cách đánh giá evidence |
|---|---|---|
| Thấp | Không xử lý dữ liệu nhạy cảm, không có quyền truy cập nội bộ, dễ thay thế | Bảng hỏi cơ bản, điều khoản hợp đồng, xác nhận các kiểm soát tối thiểu |
| Trung bình | Có xử lý dữ liệu nghiệp vụ hoặc phụ thuộc ở mức đáng kể | Bảng hỏi có evidence, chính sách liên quan, chứng nhận/báo cáo phù hợp, kiểm tra gap chính |
| Cao/Trọng yếu | Xử lý dữ liệu nhạy cảm, truy cập hệ thống trọng yếu, ảnh hưởng lớn đến dịch vụ hoặc khó thay thế | Đánh giá chuyên sâu, báo cáo độc lập, kiểm tra phạm vi và ngoại lệ, bằng chứng vận hành, subprocessor, BCP/DR, điều khoản kiểm toán và giám sát định kỳ |

Đây là mô hình tham khảo, không phải phân loại bắt buộc. Tổ chức cần định nghĩa tiêu chí theo bối cảnh và nghĩa vụ của mình. Một vendor nhỏ nhưng có quyền truy cập quản trị vào hệ thống trọng yếu vẫn có thể cần đánh giá sâu.

## 13. Chấm điểm và kết luận evidence

Một thang điểm nội bộ có thể hỗ trợ so sánh, nhưng không nên thay thế nhận định chuyên môn. Ví dụ, mỗi tiêu chí có thể được xếp từ 1 đến 4:

| Điểm | Nhãn | Ý nghĩa |
|---|---|---|
| 1 | Yếu | Không liên quan, không xác thực được hoặc thiếu phạm vi trọng yếu |
| 2 | Hạn chế | Có liên quan nhưng thiếu nội dung, thời kỳ hoặc bằng chứng hỗ trợ |
| 3 | Tốt | Phù hợp, có phạm vi và nguồn đáng tin; còn một số giới hạn cần ghi nhận |
| 4 | Mạnh | Phù hợp trực tiếp, phạm vi rõ, cập nhật, có xác minh độc lập và kết quả khắc phục rõ ràng |

Có thể đánh giá từng chiều: relevance, scope, authenticity, independence, currency, completeness, reliability, traceability và remediation. Không nên cộng điểm cơ học để kết luận vendor an toàn. Một thiếu sót trọng yếu về phạm vi hoặc một phát hiện nghiêm trọng chưa khắc phục có thể cần chuyển cấp dù tổng điểm cao.

### 13.1. Các trạng thái kết luận

| Trạng thái | Ý nghĩa |
|---|---|
| Sufficient | Evidence đủ hỗ trợ kết luận trong phạm vi và kỳ đánh giá đã xác định |
| Sufficient with limitations | Evidence có ích nhưng còn giới hạn hoặc điều kiện cần theo dõi |
| Insufficient | Evidence không đủ để hỗ trợ kết luận cần thiết |
| Not verified | Chưa xác minh được nguồn, phạm vi hoặc tính xác thực |
| Not provided | Vendor chưa cung cấp evidence đã yêu cầu |
| Not applicable | Evidence hoặc yêu cầu không liên quan, có căn cứ |

“Sufficient” chỉ có nghĩa đủ cho mục tiêu đánh giá đã nêu, không có nghĩa vendor không có rủi ro. Cần ghi rõ yêu cầu nào được hỗ trợ và phần nào chưa được xác minh.

## 14. Xử lý phát hiện và ngoại lệ trong evidence

Khi báo cáo có phát hiện hoặc vendor không cung cấp tài liệu, cần xác định mức ảnh hưởng:

1. Control nào liên quan đến risk scenario của tổ chức?
2. Phát hiện có thuộc dịch vụ và môi trường đang sử dụng không?
3. Mức nghiêm trọng, thời gian tồn tại và khả năng khai thác là gì?
4. Vendor đã có hành động khắc phục, người chịu trách nhiệm và thời hạn chưa?
5. Có kết quả retest hoặc bằng chứng độc lập xác nhận đóng không?
6. Tổ chức có thể áp dụng biện pháp bù trừ trong thời gian chờ không?
7. Có cần hạn chế dữ liệu, quyền truy cập hoặc chức năng sử dụng không?

Nếu vendor không cung cấp báo cáo chi tiết vì bảo mật, có thể xem xét bản trích lục đã che thông tin, xác nhận từ đơn vị đánh giá độc lập, phiên đánh giá có giám sát hoặc điều khoản hợp đồng cho phép kiểm tra phù hợp. Việc không cung cấp tài liệu không tự chứng minh vendor có vấn đề, nhưng tạo ra khoảng trống assurance cần được ghi nhận.

### 14.1. Phân biệt finding và gap của tổ chức

Finding trong báo cáo vendor có thể là phát hiện của kiểm toán viên đối với vendor. Gap của tổ chức có thể phát sinh vì tổ chức chưa thực hiện CUEC, chưa xác minh phạm vi hoặc chưa có bằng chứng cho control nội bộ. Hai loại cần được theo dõi riêng và liên kết khi có quan hệ.

Ví dụ, báo cáo vendor yêu cầu khách hàng rà soát quyền hàng quý. Nếu tổ chức không thực hiện, đây là gap thuộc trách nhiệm khách hàng, dù vendor đã vận hành phần kiểm soát của họ.

## 15. Ví dụ thực tế: đánh giá evidence của nhà cung cấp SaaS

### 15.1. Bối cảnh

Một doanh nghiệp sử dụng nền tảng SaaS để lưu hồ sơ khách hàng, xử lý yêu cầu hỗ trợ và tích hợp với hệ thống quản lý danh tính nội bộ. Vendor cung cấp:

- Chứng nhận ISO/IEC 27001.
- Báo cáo SOC 2 Type II.
- Bản tóm tắt penetration test gần nhất.
- Chính sách ứng phó sự cố.
- Danh sách subprocessor.
- Bảng mô tả shared responsibility.

Dịch vụ được phân loại trọng yếu vì xử lý dữ liệu khách hàng và được tích hợp với hệ thống nội bộ.

### 15.2. Kết quả kiểm tra phạm vi

Nhóm đánh giá phát hiện:

- Chứng nhận ISO bao phủ pháp nhân vận hành nền tảng chính nhưng chưa rõ một địa điểm hỗ trợ.
- Báo cáo SOC 2 bao phủ dịch vụ lõi và trung tâm dữ liệu chính; một dịch vụ phân tích được cung cấp bởi subservice organization theo carve-out.
- Kỳ báo cáo SOC kết thúc trước ngày đánh giá hiện tại vài tháng.
- Penetration test bao gồm ứng dụng web nhưng không bao gồm một số API tích hợp riêng.
- Chính sách ứng phó sự cố có quy định vai trò và quy trình, nhưng chưa có evidence diễn tập gần nhất.
- Danh sách subprocessor có ngày cập nhật, nhưng hợp đồng cần làm rõ thời hạn thông báo khi thay đổi.

### 15.3. Bảng đánh giá evidence

| Evidence | Điểm hỗ trợ | Giới hạn | Kết luận ban đầu |
|---|---|---|---|
| ISO/IEC 27001 certificate | Hỗ trợ đánh giá hệ thống quản lý an toàn thông tin | Cần xác minh phạm vi pháp nhân và địa điểm hỗ trợ | Sufficient with limitations |
| SOC 2 Type II | Hỗ trợ đánh giá thiết kế và vận hành các control trong kỳ | Dịch vụ phân tích bị carve-out; có khoảng trống sau kỳ báo cáo | Sufficient with limitations |
| Penetration test summary | Hỗ trợ đánh giá một số điểm yếu ứng dụng web | API tích hợp riêng chưa được kiểm thử | Insufficient for API scope |
| Incident response policy | Cho thấy quy trình và vai trò được quy định | Chưa có bằng chứng diễn tập hoặc hiệu lực vận hành | Sufficient for design only |
| Subprocessor list | Nhận diện các bên tham gia xử lý | Cần xác minh thay đổi và evidence của bên phụ thuộc trọng yếu | Sufficient with limitations |
| Shared responsibility matrix | Làm rõ trách nhiệm vendor và khách hàng | Cần chuyển các trách nhiệm khách hàng thành control nội bộ | Sufficient for responsibility mapping |

### 15.4. Gap và hành động

1. Yêu cầu vendor xác nhận phạm vi chứng nhận đối với địa điểm hỗ trợ hoặc cung cấp evidence bổ sung.
2. Yêu cầu báo cáo assurance phù hợp cho subservice organization hoặc biện pháp kiểm soát thay thế.
3. Yêu cầu kết quả kiểm thử API tích hợp hoặc tổ chức đánh giá bổ sung theo thỏa thuận.
4. Xin bridge letter hoặc thông tin cập nhật về thay đổi, sự cố và phát hiện kể từ ngày kết thúc SOC report.
5. Xác minh kết quả diễn tập ứng phó sự cố và thời gian thông báo.
6. Chuyển CUECs thành control nội bộ: SSO/MFA, rà soát quyền, giám sát log, quản lý dữ liệu và thu hồi quyền.
7. Rà soát điều khoản thông báo thay đổi subprocessor và quyền yêu cầu evidence.

### 15.5. Quyết định quản trị

Giả sử các gap chưa làm rõ API và subservice organization có ảnh hưởng đáng kể đến dữ liệu khách hàng. Risk owner có thể đề xuất chấp thuận có điều kiện nếu vendor đồng ý cung cấp evidence bổ sung trong thời hạn xác định, tổ chức giới hạn dữ liệu hoặc chức năng có rủi ro và áp dụng giám sát tăng cường. Nếu vendor không thể cung cấp assurance cần thiết hoặc rủi ro còn lại vượt khẩu vị, cần xem xét không mở rộng sử dụng, hạn chế tích hợp hoặc chọn nhà cung cấp khác.

Quyết định phải ghi rõ điều kiện, owner, thời hạn, bằng chứng cần nhận, KRI và cấp phê duyệt. Ví dụ này minh họa phương pháp; không phải kết luận về một vendor thực tế.

## 16. Quản lý evidence và bảo mật tài liệu

Evidence của vendor có thể chứa thông tin nhạy cảm như sơ đồ mạng, lỗ hổng, cấu hình, log, dữ liệu khách hàng và thông tin nhà thầu phụ. Tổ chức cần:

- Chỉ yêu cầu thông tin cần thiết cho mục tiêu đánh giá.
- Xác định người được quyền nhận và xem tài liệu.
- Dùng kênh truyền và kho lưu trữ được phê duyệt.
- Bảo vệ tài liệu theo mức độ nhạy cảm và nghĩa vụ hợp đồng.
- Ghi nguồn, ngày nhận, phiên bản, kỳ báo cáo và người xác minh.
- Không sửa nội dung gốc; nếu tạo bản trích lục hoặc che thông tin, lưu mối liên hệ với bản gốc.
- Đặt thời hạn lưu giữ và quy tắc hủy phù hợp.
- Ghi nhận quyền chia sẻ với kiểm toán viên hoặc bên đánh giá khác.

Không đưa mật khẩu, khóa bí mật hoặc dữ liệu cá nhân không cần thiết vào hồ sơ đánh giá. Nếu vendor chỉ cho xem tài liệu trong môi trường hạn chế, cần ghi nhận thời điểm, phạm vi được xem, người tham gia và kết quả xác minh.

## 17. Theo dõi evidence trong suốt vòng đời vendor

Đánh giá evidence không kết thúc khi ký hợp đồng. Cần xác định lịch cập nhật và các sự kiện kích hoạt rà soát:

- Báo cáo SOC hoặc chứng nhận hết hạn hoặc có phiên bản mới.
- Vendor thay đổi dịch vụ, kiến trúc, địa điểm hoặc subprocessor.
- Có sự cố bảo mật, gián đoạn hoặc phát hiện kiểm toán mới.
- Vendor thay đổi chính sách, quyền truy cập hoặc cách xử lý dữ liệu.
- Có thay đổi lớn trong luồng dữ liệu hoặc tích hợp của tổ chức.
- Hành động khắc phục quá hạn hoặc evidence không còn được cung cấp.
- Hợp đồng gia hạn, thay đổi hoặc chuẩn bị kết thúc.

Mỗi evidence cần có ngày rà soát tiếp theo, owner, trạng thái và điều kiện yêu cầu cập nhật. Với vendor trọng yếu, tổ chức có thể theo dõi thông tin sự cố và thay đổi quan trọng giữa các kỳ đánh giá chính thức.

### 17.1. Chỉ số theo dõi

- Tỷ lệ vendor trọng yếu có evidence assurance còn phù hợp.
- Số evidence hết hạn hoặc chưa được cập nhật.
- Số gap nghiêm trọng chưa có kế hoạch khắc phục.
- Số phát hiện quá hạn hoặc chưa có retest.
- Số subprocessor trọng yếu chưa có evidence.
- Số CUEC chưa được tổ chức triển khai.
- Số vendor không đáp ứng thời hạn cung cấp evidence theo hợp đồng.
- Số quyết định chấp thuận có điều kiện sắp đến hạn rà soát.

Khi báo cáo tỷ lệ, cần nêu mẫu số và phạm vi vendor. Không nên gộp vendor ít trọng yếu với vendor xử lý dữ liệu nhạy cảm mà không phân tầng.

## 18. Mẫu hồ sơ đánh giá evidence vendor

YAML dưới đây minh họa cấu trúc ghi nhận một lần đánh giá. Giá trị, mã và ngày là dữ liệu giả định phục vụ học tập.

\`\`\`yaml
vendor_assessment_id: VRA-EXAMPLE-01
vendor_id: VND-SAAS-01
vendor_name: Nhà cung cấp nền tảng SaaS minh họa
service: Nền tảng lưu trữ và xử lý hồ sơ khách hàng
criticality: High
data_categories:
  - Thông tin khách hàng
  - Lịch sử yêu cầu hỗ trợ
access_profile:
  - Tích hợp SSO
  - Truy cập API
  - Hỗ trợ quản trị từ xa theo phê duyệt
assessment_date: 2026-12-03
assessor: Bộ phận quản trị rủi ro bên thứ ba

evidence_items:
  - evidence_id: EVD-001
    type: ISO certificate
    title: Chứng nhận hệ thống quản lý an toàn thông tin
    issuer: Cơ quan chứng nhận được xác minh
    issue_date: 2026-02-01
    expiry_date: 2027-01-31
    scope: Pháp nhân vận hành dịch vụ lõi
    relevance: High
    authenticity: Verified
    currency: Current
    limitations:
      - Chưa xác nhận địa điểm hỗ trợ
    conclusion: Sufficient with limitations

  - evidence_id: EVD-002
    type: SOC 2 Type II
    period_start: 2025-10-01
    period_end: 2026-09-30
    report_date: 2026-11-15
    scope: Dịch vụ SaaS lõi
    opinion: Đã xem xét theo nội dung báo cáo
    exceptions:
      - Một số kiểm soát cần đánh giá ảnh hưởng theo phạm vi sử dụng
    subservice_method: Carve-out
    limitations:
      - Cần evidence của subservice organization
      - Cần thông tin cập nhật sau ngày kết thúc kỳ
    conclusion: Sufficient with limitations

  - evidence_id: EVD-003
    type: Penetration test summary
    test_date: 2026-08-10
    scope: Ứng dụng web chính
    exclusions:
      - API tích hợp riêng
    remediation_status: Một số phát hiện đang chờ xác minh
    conclusion: Insufficient for excluded API scope

requirements_mapping:
  - requirement_id: REQ-DATA-01
    control_objective: Bảo vệ dữ liệu khách hàng
    evidence_refs:
      - EVD-001
      - EVD-002
    coverage: Partial
  - requirement_id: REQ-APP-02
    control_objective: Kiểm thử bảo mật ứng dụng và API
    evidence_refs:
      - EVD-003
    coverage: Partial

shared_responsibility:
  vendor_controls:
    - Bảo vệ hạ tầng dịch vụ theo phạm vi hợp đồng
    - Vận hành quy trình ứng phó sự cố của nền tảng
  customer_controls:
    - Cấu hình SSO và MFA
    - Rà soát quyền người dùng
    - Giám sát log được cung cấp
    - Quản lý dữ liệu và yêu cầu xóa dữ liệu

gaps:
  - gap_id: VGAP-001
    description: Chưa có evidence phù hợp cho API tích hợp riêng
    severity: High
    owner: Chủ sở hữu tích hợp
    action: Yêu cầu kiểm thử API và xác minh khắc phục
    due_date: 2027-01-15
    status: Open
  - gap_id: VGAP-002
    description: Chưa có evidence của subservice organization
    severity: Medium
    owner: Quản lý nhà cung cấp
    action: Thu thập assurance hoặc biện pháp thay thế
    due_date: 2027-01-20
    status: Open

overall_assessment:
  evidence_quality: Sufficient with limitations
  residual_risk: Pending risk owner review
  decision: Conditional approval under review
  approver: Người có thẩm quyền theo ma trận phân quyền
  next_review_date: 2027-03-31
review_triggers:
  - Sự cố bảo mật trọng yếu
  - Thay đổi subprocessor
  - Báo cáo assurance mới
  - Gap nghiêm trọng quá hạn
\`\`\`

Trong hồ sơ thực tế, cần dùng mã vendor và evidence của hệ thống nội bộ, xác minh ngày và phạm vi từ tài liệu gốc, đồng thời bảo vệ thông tin nhạy cảm. Không sao chép giá trị minh họa thành kết luận đã được xác nhận.

## 19. Vai trò và trách nhiệm

- **Vendor relationship owner:** quản lý quan hệ thương mại, yêu cầu evidence theo hợp đồng và theo dõi cam kết của vendor.
- **Risk owner:** chịu trách nhiệm về đánh giá rủi ro, mức rủi ro còn lại và đề xuất quyết định.
- **Control owner:** xác nhận kiểm soát nội bộ liên quan, bao gồm CUECs mà tổ chức phải thực hiện.
- **Nhóm an toàn thông tin:** đánh giá evidence kỹ thuật, kiến trúc, lỗ hổng, giám sát và ứng phó sự cố.
- **Pháp chế/tuân thủ:** xem xét nghĩa vụ, điều khoản, phạm vi dữ liệu và quyền kiểm tra.
- **Mua sắm:** bảo đảm yêu cầu evidence, thông báo sự cố, subprocessor và quyền đánh giá được đưa vào quy trình lựa chọn, hợp đồng.
- **Chủ sở hữu nghiệp vụ/dữ liệu:** xác nhận mức độ trọng yếu, loại dữ liệu, luồng xử lý và tác động vận hành.
- **Quản trị rủi ro bên thứ ba:** duy trì phương pháp, hồ sơ, lịch rà soát và báo cáo danh mục.
- **Người phê duyệt:** quyết định chấp thuận, chấp thuận có điều kiện hoặc từ chối theo thẩm quyền.
- **Kiểm toán nội bộ:** đánh giá độc lập quy trình và bằng chứng theo phạm vi được giao.

Một người có thể kiêm nhiệm nhiều vai trò ở tổ chức nhỏ, nhưng trách nhiệm và quyền phê duyệt cần được ghi rõ. Người đánh giá evidence không nên tự phê duyệt ngoại lệ vượt thẩm quyền của mình.

## 20. Sai lầm thường gặp khi đánh giá evidence của vendor

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ xem chứng nhận hoặc logo | Không biết dịch vụ và địa điểm có nằm trong phạm vi không | Đọc scope, pháp nhân, thời hạn và phần loại trừ |
| Coi SOC Type II là bảo đảm tuyệt đối | Bỏ qua kỳ báo cáo, ngoại lệ và CUECs | Đọc mô tả hệ thống, test results, CUECs và subservice organizations |
| Dùng báo cáo cũ mà không xem khoảng trống | Bỏ sót thay đổi hoặc sự cố sau kỳ báo cáo | Yêu cầu bridge information hoặc evidence cập nhật |
| Chỉ nhận bảng hỏi tự khai | Tuyên bố không được xác minh | Yêu cầu tài liệu hỗ trợ hoặc assurance độc lập theo mức rủi ro |
| Không kiểm tra API hoặc tích hợp ngoài phạm vi | Bỏ sót thành phần tổ chức thực sự sử dụng | So sánh phạm vi test với kiến trúc và luồng dữ liệu |
| Bỏ qua carve-out | Không đánh giá nhà cung cấp phụ thuộc | Thu thập evidence riêng hoặc biện pháp thay thế |
| Nhầm chính sách với vận hành | Đánh giá quá cao hiệu lực kiểm soát | Kết hợp policy với log, ticket, báo cáo và kết quả kiểm tra |
| Không chuyển CUECs thành control nội bộ | Vendor đạt yêu cầu nhưng khách hàng không thực hiện phần trách nhiệm của mình | Gán owner, tần suất và evidence cho từng CUEC |
| Không theo dõi phát hiện chưa khắc phục | Gap kéo dài mà không có quyết định | Ghi owner, thời hạn, retest và residual risk |
| Thu thập quá nhiều tài liệu nhạy cảm | Tăng rủi ro lưu trữ và chia sẻ | Áp dụng yêu cầu evidence tối thiểu theo rủi ro |
| Coi thiếu evidence là đạt | Tạo kết luận không có căn cứ | Dùng trạng thái chưa xác minh và yêu cầu bổ sung |
| Không cập nhật khi vendor thay đổi | Đánh giá không còn phản ánh dịch vụ hiện tại | Đặt sự kiện kích hoạt và lịch rà soát |

## 21. Bài tập thực hành

Một doanh nghiệp thuê vendor cung cấp nền tảng quản lý nhân sự trên cloud. Dịch vụ lưu thông tin nhân viên, dữ liệu lương và hồ sơ hợp đồng. Vendor cung cấp chứng nhận ISO/IEC 27001, báo cáo SOC 2 Type II, bản tóm tắt penetration test và bảng hỏi bảo mật đã điền.

Khi xem xét, nhóm đánh giá nhận thấy:

- Chứng nhận bao phủ pháp nhân cung cấp nền tảng nhưng chưa rõ một địa điểm hỗ trợ.
- SOC 2 có kỳ báo cáo kết thúc cách ngày đánh giá hiện tại vài tháng.
- Báo cáo SOC nêu CUECs yêu cầu khách hàng rà soát quyền người dùng và giám sát log.
- Một dịch vụ lưu trữ phụ được carve-out.
- Penetration test chỉ bao gồm ứng dụng web, không bao gồm API tích hợp tính lương.
- Bảng hỏi trả lời “Yes” cho mã hóa dữ liệu nhưng không đính kèm tài liệu hỗ trợ.

Hãy thực hiện:

1. Phân loại từng evidence và xác định tuyên bố mà nó hỗ trợ.
2. Kiểm tra phạm vi, thời kỳ và giới hạn của từng tài liệu.
3. Xác định các CUECs mà doanh nghiệp phải thực hiện.
4. Đánh giá evidence cho API tích hợp và dịch vụ lưu trữ phụ.
5. Chỉ ra ít nhất bốn evidence gap hoặc control gap.
6. Đề xuất evidence bổ sung, owner và thời hạn.
7. Xác định điều kiện để chấp thuận có điều kiện hoặc từ chối dịch vụ.
8. Đề xuất lịch theo dõi evidence trong thời gian hợp đồng.

**Gợi ý phân tích:** Chứng nhận cần xác minh phạm vi địa điểm hỗ trợ. SOC 2 cần đọc mô tả hệ thống, CUECs, phần carve-out và thông tin sau ngày kết thúc kỳ. Doanh nghiệp phải tự rà soát quyền và giám sát log; không thể dựa vào SOC report để thay thế các hoạt động đó. API tính lương chưa được kiểm thử nên cần báo cáo kiểm thử bổ sung hoặc đánh giá riêng. Dịch vụ lưu trữ phụ cần evidence assurance hoặc biện pháp thay thế. Tuyên bố mã hóa trong bảng hỏi cần được hỗ trợ bằng tài liệu kiến trúc, mô tả mã hóa, xác nhận độc lập hoặc evidence phù hợp. Risk owner xem xét residual risk và trình phê duyệt theo thẩm quyền; nếu gap trọng yếu chưa được xử lý, có thể giới hạn dữ liệu, chức năng hoặc trì hoãn tích hợp.

## 22. Checklist trước khi kết luận đánh giá vendor

- [ ] Vendor và dịch vụ được phân loại theo mức độ trọng yếu.
- [ ] Risk scenario, dữ liệu, quyền truy cập và luồng xử lý đã được xác định.
- [ ] Evidence được liên kết với requirement và control objective cụ thể.
- [ ] Nguồn phát hành và tính xác thực được kiểm tra.
- [ ] Pháp nhân, dịch vụ, địa điểm và hệ thống nằm trong phạm vi đã được xác nhận.
- [ ] Kỳ báo cáo, ngày phát hành và khoảng trống thời gian được ghi nhận.
- [ ] Ý kiến, ngoại lệ, phát hiện và trạng thái khắc phục đã được xem xét.
- [ ] CUECs và shared responsibility đã được chuyển thành control nội bộ.
- [ ] Subservice organizations và subprocessor trọng yếu được đánh giá.
- [ ] Penetration test và vulnerability evidence bao phủ đúng dịch vụ, API và môi trường.
- [ ] Evidence vận hành được phân biệt với chính sách và tuyên bố.
- [ ] Evidence gap, control gap và residual risk có owner và hành động.
- [ ] Quyết định chấp thuận có điều kiện hoặc từ chối đúng thẩm quyền.
- [ ] Tài liệu được lưu, bảo vệ và truy xuất theo quy định.
- [ ] Lịch rà soát và sự kiện kích hoạt cập nhật đã được xác định.

## 23. Kết luận

Đánh giá evidence của vendor là quá trình kiểm tra xem tài liệu và dữ liệu nhà cung cấp cung cấp có liên quan, đúng phạm vi, xác thực, cập nhật, đầy đủ và đủ tin cậy để hỗ trợ quyết định hay không. Người đánh giá cần đọc kỹ báo cáo assurance, chứng nhận, kết quả kiểm thử, phát hiện, CUECs, subservice organizations và khoảng trống thời gian; đồng thời phân biệt tuyên bố với bằng chứng và kết luận. Khi evidence được liên kết với requirement, control, risk owner và hành động xử lý gap, tổ chức có thể đánh giá nhà cung cấp theo mức rủi ro, quản lý trách nhiệm chia sẻ và duy trì giám sát trong suốt vòng đời dịch vụ.
