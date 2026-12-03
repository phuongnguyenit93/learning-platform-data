# Incident severity

## Mục tiêu bài học

Sau bài học, người học có thể:

- Giải thích incident severity (mức độ nghiêm trọng của sự cố) và vai trò của nó trong quản trị sự cố an toàn thông tin.
- Phân biệt severity với priority, urgency và mức độ ảnh hưởng của một yêu cầu dịch vụ.
- Đánh giá sự cố theo tác động đến dữ liệu, hệ thống, dịch vụ, con người, nghĩa vụ và hoạt động kinh doanh.
- Áp dụng tiêu chí và ngưỡng phân loại để xác định mức độ sự cố nhất quán.
- Chuyển cấp, huy động vai trò phù hợp và điều chỉnh mức độ khi có thông tin mới.
- Ghi nhận căn cứ, quyết định, thời điểm và bằng chứng hỗ trợ phân loại.

## 1. Incident severity là gì?

**Incident severity (mức độ nghiêm trọng của sự cố) là đánh giá về quy mô và mức tác động thực tế hoặc tiềm tàng của một sự cố đối với tổ chức, dữ liệu, hệ thống, dịch vụ, khách hàng và nghĩa vụ liên quan.** Mức độ này giúp tổ chức xác định mức phản ứng cần thiết, cấp quản lý phải tham gia, nguồn lực cần huy động và mức độ truyền thông.

Trong quản trị rủi ro an toàn thông tin, sự cố có thể ảnh hưởng đến tính bảo mật, tính toàn vẹn hoặc tính sẵn sàng của thông tin và hệ thống. Một sự cố cũng có thể gây gián đoạn hoạt động, ảnh hưởng đến khách hàng, làm phát sinh nghĩa vụ thông báo hoặc tạo rủi ro pháp lý, tài chính và uy tín. Phân loại severity giúp tổ chức phản ứng theo mức tác động thay vì chỉ dựa vào loại cảnh báo hoặc tên kỹ thuật của sự kiện.

Ví dụ, hai cảnh báo đăng nhập bất thường có thể có mức độ khác nhau. Một cảnh báo trên tài khoản thử nghiệm không có quyền truy cập dữ liệu có thể chỉ cần điều tra theo quy trình thông thường. Một dấu hiệu tương tự trên tài khoản quản trị có quyền truy cập hệ thống trọng yếu cần được xem xét ở mức cao hơn vì khả năng tác động lớn hơn, ngay cả khi chưa xác nhận dữ liệu đã bị truy cập.

Severity là một đánh giá quản trị dựa trên bằng chứng và tiêu chí đã thống nhất. Nó có thể thay đổi trong quá trình điều tra khi phạm vi, hậu quả hoặc khả năng lan rộng được làm rõ. Mức ban đầu cần đủ thận trọng để kích hoạt phản ứng phù hợp; việc hạ mức cần có căn cứ và người có thẩm quyền xác nhận.

## 2. Phân biệt severity, priority và urgency

Các thuật ngữ này thường được dùng cùng nhau nhưng trả lời những câu hỏi khác nhau.

| Khái niệm | Câu hỏi chính | Ý nghĩa |
|---|---|---|
| Severity | Sự cố nghiêm trọng đến mức nào? | Đánh giá tác động thực tế hoặc tiềm tàng của sự cố. |
| Priority | Việc nào cần được xử lý trước? | Thứ tự phân bổ nguồn lực và công việc so với các sự cố khác. |
| Urgency | Cần hành động nhanh đến mức nào? | Mức độ nhạy cảm về thời gian trước khi tác động tăng hoặc cơ hội xử lý mất đi. |
| Business impact | Hoạt động và mục tiêu nào bị ảnh hưởng? | Mô tả hậu quả đối với quy trình, khách hàng, doanh thu, nghĩa vụ và dịch vụ. |

Một sự cố có severity cao thường cần priority cao, nhưng thứ tự xử lý còn phụ thuộc vào thời gian, khả năng lan rộng và các sự cố đồng thời. Ví dụ, hai sự cố cùng mức severity có thể cần thứ tự xử lý khác nhau nếu một sự cố đang tiếp diễn và một sự cố đã được cô lập.

Urgency không đồng nghĩa với severity. Một lỗi có tác động vừa phải nhưng đang lan nhanh có thể cần hành động tức thời. Ngược lại, một sự cố nghiêm trọng đã được cô lập có thể vẫn cần điều tra sâu và quản lý cấp cao, dù áp lực hành động tức thời đã giảm.

Tổ chức cần định nghĩa riêng các trường severity, priority và trạng thái xử lý trong hệ thống ticket hoặc incident management. Không nên dùng một nhãn duy nhất để thay thế tất cả.

## 3. Nguyên tắc phân loại severity

Một mô hình phân loại hữu ích cần nhất quán, dễ áp dụng trong tình huống thiếu thông tin và có thể giải thích sau sự cố.

### Dựa trên tác động, không chỉ dựa trên loại sự kiện

Tên sự kiện như malware alert, account compromise hay service outage chưa đủ để xác định severity. Cần xem tài sản, dữ liệu, quyền, phạm vi và hậu quả liên quan. Cùng một loại sự kiện có thể tạo ra tác động khác nhau ở các hệ thống khác nhau.

### Xét cả tác động thực tế và tiềm tàng

Khi chưa có đủ bằng chứng, không nên mặc định tác động bằng không. Nếu một tài khoản đặc quyền có dấu hiệu bị xâm phạm, tổ chức cần xét khả năng tài khoản đã được sử dụng để truy cập hoặc thay đổi hệ thống, đồng thời ghi rõ điều gì đã xác nhận và điều gì còn đang điều tra.

### Dùng ngưỡng chuyển cấp rõ ràng

Các tiêu chí như ảnh hưởng đến dữ liệu nhạy cảm, hệ thống trọng yếu, nhiều khách hàng, an toàn con người hoặc nghĩa vụ bắt buộc có thể tự động yêu cầu chuyển cấp. Một điểm trung bình thấp không nên làm mất hiệu lực của một ngưỡng nghiêm trọng.

### Ưu tiên thận trọng khi thông tin chưa đầy đủ

Nếu chưa xác định được phạm vi nhưng có dấu hiệu đáng tin cậy về tác động nghiêm trọng, nên tạm phân loại ở mức đủ để huy động phản ứng và rà soát lại sau khi có bằng chứng. Ghi rõ mức này là sơ bộ để tránh hiểu nhầm rằng tác động đã được xác nhận.

### Ghi lại lý do và người quyết định

Mỗi lần phân loại hoặc thay đổi severity cần có căn cứ, thời điểm, người đánh giá, người phê duyệt nếu cần và nguồn bằng chứng. Điều này hỗ trợ điều phối, kiểm toán và rút kinh nghiệm.

### Tách phân loại khỏi quy trách nhiệm

Severity mô tả tác động của sự cố, không phải mức độ lỗi của cá nhân hoặc bộ phận. Không nên hạ severity vì lo ngại ảnh hưởng đến chỉ số của đơn vị hoặc nâng severity để quy trách nhiệm cho một nhóm.

## 4. Các chiều tác động cần đánh giá

Không có một yếu tố đơn lẻ nào phản ánh đầy đủ mức độ sự cố. Người đánh giá nên xem xét nhiều chiều, chọn những chiều liên quan và ghi rõ bằng chứng.

### Tính bảo mật (confidentiality)

Đánh giá khả năng thông tin bị xem, tiết lộ hoặc chuyển đến người không có thẩm quyền. Cần xem loại dữ liệu, số lượng bản ghi, độ nhạy cảm, người nhận, khả năng sao chép và bằng chứng truy cập.

Ví dụ: dữ liệu công khai bị công bố lại có tác động khác với dữ liệu định danh, hồ sơ nhân sự, thông tin tài chính hoặc bí mật kinh doanh.

### Tính toàn vẹn (integrity)

Đánh giá khả năng dữ liệu, cấu hình, giao dịch hoặc phần mềm bị sửa đổi trái phép hoặc sai lệch. Cần xem dữ liệu nào bị ảnh hưởng, có thể phát hiện và khôi phục không, quyết định nghiệp vụ nào có thể đã dựa trên dữ liệu sai.

Ví dụ: thay đổi trái phép thông tin tài khoản nhận tiền có thể có tác động lớn dù số lượng bản ghi bị sửa ít.

### Tính sẵn sàng (availability)

Đánh giá mức gián đoạn hoặc suy giảm của hệ thống và dịch vụ, số người dùng bị ảnh hưởng, thời gian gián đoạn, khả năng dùng phương án dự phòng và mức độ đáp ứng RTO/RPO.

Ví dụ: hệ thống nội bộ ít quan trọng ngừng hoạt động trong thời gian ngắn có thể có tác động thấp hơn hệ thống thanh toán hoặc dịch vụ thiết yếu bị gián đoạn.

### Tác động đến con người và khách hàng

Xem xét khả năng ảnh hưởng đến quyền lợi, an toàn, quyền riêng tư, khả năng tiếp cận dịch vụ hoặc trải nghiệm của khách hàng, nhân viên và đối tác. Một sự cố ít hệ thống nhưng ảnh hưởng trực tiếp đến một nhóm người dễ bị tổn thương hoặc một dịch vụ thiết yếu vẫn có thể nghiêm trọng.

### Tác động vận hành và kinh doanh

Đánh giá quy trình nào bị gián đoạn, khả năng tiếp tục hoạt động, mức phụ thuộc, chi phí khôi phục, tổn thất giao dịch và ảnh hưởng đến mục tiêu. Không chỉ đo thời gian hệ thống ngừng hoạt động; cần xem hoạt động nghiệp vụ có thực sự bị dừng hay có phương án thay thế.

### Nghĩa vụ pháp lý, quy định và hợp đồng

Xem xét loại dữ liệu, vai trò của tổ chức, phạm vi địa lý, điều khoản hợp đồng, thời hạn thông báo và nghĩa vụ bảo toàn hồ sơ. Không nên tự kết luận một sự kiện là vi phạm pháp luật chỉ dựa trên dấu hiệu kỹ thuật; cần chuyển pháp chế/tuân thủ đánh giá theo nguồn áp dụng.

### Tài chính và uy tín

Ước lượng chi phí ứng phó, phục hồi, bồi thường, mất doanh thu và tác động đến niềm tin. Cần dùng ngưỡng tài chính đã được tổ chức phê duyệt nếu có; tránh tự đặt một số tiền chung không phù hợp với quy mô và ngành.

### Khả năng lan rộng và phụ thuộc

Xem xét sự cố có thể ảnh hưởng sang hệ thống khác, nhà thầu phụ, khách hàng khác hoặc các thành phần dùng chung không. Phạm vi có thể chưa xác nhận nhưng phụ thuộc kiến trúc có thể làm tăng tác động tiềm tàng.

## 5. Các yếu tố bổ sung: phạm vi, thời gian và khả năng kiểm soát

Ngoài loại tác động, cần đánh giá:

- **Phạm vi:** số lượng người dùng, bản ghi, hệ thống, địa điểm, khách hàng hoặc đơn vị bị ảnh hưởng.
- **Thời gian:** thời điểm bắt đầu, thời gian kéo dài, thời gian phát hiện và tốc độ diễn biến.
- **Trạng thái:** đang tiếp diễn, đã cô lập, đã khôi phục một phần hay đã kiểm soát.
- **Khả năng phục hồi:** có bản sao lưu sử dụng được, phương án dự phòng và khả năng khôi phục trong mục tiêu không.
- **Mức độ chắc chắn:** điều gì đã xác nhận, điều gì là ước lượng và điều gì chưa biết.
- **Tái diễn:** sự cố có lặp lại hoặc cho thấy kiểm soát nền tảng thất bại không.
- **Khả năng phát hiện:** tổ chức có đủ nhật ký và dữ liệu để xác định phạm vi hay không.
- **Mức phụ thuộc:** có nhà cung cấp, nền tảng hoặc dịch vụ chung nào liên quan không.

Thiếu dữ liệu không nhất thiết làm severity thấp hơn. Nếu tổ chức không thể xác định phạm vi do thiếu nhật ký, chính sự thiếu khả năng quan sát có thể làm tăng độ không chắc chắn và yêu cầu chuyển cấp.

## 6. Mô hình severity nhiều mức

Tổ chức thường sử dụng ba đến năm mức để cân bằng tính đơn giản với khả năng phân biệt. Bảng dưới đây là mô hình bốn mức tham khảo; cần điều chỉnh tên, ngưỡng và ví dụ theo ngành, quy mô, khẩu vị rủi ro và yêu cầu nội bộ.

| Mức | Nhãn | Mô tả tổng quát | Phản ứng quản trị tham khảo |
|---|---|---|---|
| SEV-1 | Nghiêm trọng (Critical) | Tác động rất lớn hoặc đe dọa trực tiếp đến dữ liệu/hệ thống trọng yếu, nhiều khách hàng, hoạt động thiết yếu, an toàn con người hoặc nghĩa vụ quan trọng; sự cố có thể đang lan rộng. | Kích hoạt chỉ huy sự cố cấp cao, huy động nhóm liên chức năng, cập nhật lãnh đạo theo nhịp ngắn và xem xét nghĩa vụ thông báo ngay. |
| SEV-2 | Cao (High) | Tác động đáng kể đến dịch vụ quan trọng, dữ liệu nhạy cảm, tài khoản đặc quyền hoặc một nhóm khách hàng/đơn vị; cần phối hợp nhiều nhóm và có nguy cơ mở rộng. | Chuyển cấp quản lý, chỉ định đầu mối điều phối, ưu tiên nguồn lực và theo dõi sát tiến triển. |
| SEV-3 | Trung bình (Moderate) | Tác động có giới hạn, một hệ thống hoặc nhóm người dùng bị ảnh hưởng; có biện pháp kiểm soát hoặc phương án thay thế nhưng cần xử lý có điều phối. | Nhóm phụ trách xử lý theo quy trình, thông báo chủ sở hữu dịch vụ và cập nhật theo mốc quy định. |
| SEV-4 | Thấp (Low) | Tác động nhỏ, phạm vi hẹp, không có dấu hiệu ảnh hưởng đến dữ liệu hoặc dịch vụ trọng yếu; đã được kiểm soát hoặc có thể xử lý theo quy trình thông thường. | Ghi nhận, xử lý tại nhóm phụ trách, theo dõi và tổng hợp xu hướng. |

### Ví dụ ngưỡng định tính

| Chiều tác động | SEV-1 | SEV-2 | SEV-3 | SEV-4 |
|---|---|---|---|---|
| Dữ liệu | Có dấu hiệu mất/tiết lộ/sửa đổi diện rộng hoặc dữ liệu có tác động rất cao. | Dữ liệu nhạy cảm hoặc số lượng đáng kể có thể bị ảnh hưởng. | Phạm vi dữ liệu nhỏ, tác động hạn chế và được kiểm soát. | Không có bằng chứng dữ liệu bị ảnh hưởng; sự kiện giới hạn. |
| Dịch vụ | Dịch vụ thiết yếu hoặc nhiều dịch vụ trọng yếu ngừng hoạt động đáng kể. | Dịch vụ quan trọng suy giảm rõ rệt hoặc phương án dự phòng bị hạn chế. | Một chức năng bị gián đoạn nhưng có cách xử lý thay thế. | Tác động nhỏ, không ảnh hưởng đáng kể đến hoạt động. |
| Khách hàng/người dùng | Ảnh hưởng diện rộng hoặc có nguy cơ gây hậu quả nghiêm trọng. | Một nhóm đáng kể hoặc khách hàng quan trọng bị ảnh hưởng. | Một số người dùng bị ảnh hưởng trong phạm vi hẹp. | Ảnh hưởng rất hạn chế hoặc chưa xác nhận tác động. |
| Nghĩa vụ | Có khả năng kích hoạt nghĩa vụ trọng yếu hoặc thời hạn rất ngắn cần xử lý cấp cao. | Có khả năng phát sinh nghĩa vụ thông báo/tuân thủ cần đánh giá khẩn. | Cần rà soát nghĩa vụ nhưng chưa thấy dấu hiệu tác động lớn. | Chưa thấy nghĩa vụ phát sinh; vẫn ghi nhận nếu cần. |
| Lan rộng | Sự cố đang lan rộng hoặc có thể ảnh hưởng nhiều môi trường/đơn vị. | Có khả năng lan sang hệ thống hoặc bên liên quan khác. | Phạm vi được giới hạn nhưng cần tiếp tục giám sát. | Đã giới hạn trong phạm vi nhỏ. |

Không nên áp dụng bảng như một phép cộng điểm máy móc. Một tác động đặc biệt nghiêm trọng có thể quyết định mức severity dù các chiều khác thấp. Ngược lại, nhiều tác động trung bình kết hợp có thể làm tổng thể nghiêm trọng hơn từng yếu tố riêng lẻ.

## 7. Phương pháp chấm điểm và quy tắc chuyển mức

Một số tổ chức dùng thang điểm để hỗ trợ tính nhất quán. Nếu sử dụng, cần xác định tiêu chí, trọng số, ngưỡng và cách xử lý dữ liệu chưa biết trước khi có sự cố.

### Chấm điểm theo chiều tác động

Có thể chấm mỗi chiều từ 1 đến 4, trong đó 1 là thấp và 4 là rất cao. Các chiều có thể gồm bảo mật, toàn vẹn, sẵn sàng, khách hàng, nghĩa vụ, tài chính và lan rộng. Người đánh giá cần ghi lý do cho từng điểm và nguồn bằng chứng.

Không nên lấy trung bình cộng rồi mặc định đó là severity. Ví dụ, một sự cố có tác động rất cao đến dữ liệu nhạy cảm nhưng tác động vận hành thấp vẫn có thể cần SEV-1 hoặc SEV-2 tùy ngưỡng của tổ chức. Trung bình cộng có thể làm loãng chiều tác động quan trọng.

### Dùng quy tắc “mức cao nhất có căn cứ”

Một cách tiếp cận thận trọng là xác định mức theo chiều tác động cao nhất có căn cứ, sau đó xem xét bối cảnh và các yếu tố kết hợp. Nếu một ngưỡng bắt buộc được chạm tới, áp dụng mức tối thiểu tương ứng. Quy tắc này giúp tránh việc điểm thấp ở các chiều ít liên quan làm giảm mức của một tác động nghiêm trọng.

### Xử lý thông tin chưa biết

Khi thiếu thông tin, ghi rõ mức độ tin cậy và điều tra cần thiết. Nếu có dấu hiệu đáng tin cậy về tác động cao, có thể tạm xếp mức cao để kích hoạt phản ứng; sau đó rà soát khi bằng chứng rõ hơn. Không tự động chấm điểm thấp cho trường “chưa xác định”.

### Ngưỡng bắt buộc chuyển cấp

Tổ chức có thể định nghĩa các điều kiện luôn yêu cầu chuyển cấp, bất kể tổng điểm:

- Tài khoản đặc quyền hoặc cơ chế bảo mật cốt lõi có dấu hiệu bị xâm phạm.
- Dữ liệu nhạy cảm, dữ liệu cá nhân hoặc bí mật kinh doanh có thể bị truy cập trái phép.
- Dịch vụ trọng yếu vượt ngưỡng gián đoạn đã phê duyệt.
- Có nguy cơ ảnh hưởng đến an toàn con người hoặc hoạt động thiết yếu.
- Có khả năng phát sinh nghĩa vụ thông báo trong thời hạn ngắn.
- Sự cố ảnh hưởng đến nhiều đơn vị, khách hàng hoặc nhà cung cấp.
- Không thể xác định phạm vi do thiếu bằng chứng quan trọng và có dấu hiệu lan rộng.

Các ngưỡng cần được phê duyệt trong quy trình và liên kết với ma trận chuyển cấp. Người trực không nên tự hạ mức vì chưa có đủ bằng chứng nếu điều kiện chuyển cấp đã được đáp ứng.

## 8. Quy trình phân loại ban đầu

Phân loại ban đầu cần diễn ra đủ nhanh để kích hoạt ứng phó, nhưng vẫn có căn cứ tối thiểu.

```mermaid
flowchart TD
    A[Tiếp nhận cảnh báo hoặc báo cáo sự cố] --> B[Xác minh thông tin ban đầu]
    B --> C[Xác định tài sản, dữ liệu và dịch vụ liên quan]
    C --> D[Đánh giá các chiều tác động và phạm vi]
    D --> E[Kiểm tra ngưỡng chuyển cấp bắt buộc]
    E --> F[Đề xuất severity sơ bộ và độ tin cậy]
    F --> G{Cần chuyển cấp ngay?}
    G -->|Có| H[Kích hoạt vai trò và nguồn lực tương ứng]
    G -->|Không| I[Phân công xử lý theo mức]
    H --> J[Ghi quyết định và mốc đánh giá lại]
    I --> J
    J --> K[Cập nhật severity khi có bằng chứng mới]
```

Các bước chính:

1. **Tiếp nhận:** ghi thời điểm, nguồn báo cáo, mô tả, hệ thống và người liên hệ.
2. **Xác minh sơ bộ:** phân biệt cảnh báo, sự kiện và dấu hiệu sự cố; không trì hoãn chuyển cấp nếu có ngưỡng nghiêm trọng.
3. **Xác định phạm vi:** tài sản, dữ liệu, dịch vụ, người dùng, nhà cung cấp và môi trường liên quan.
4. **Đánh giá tác động:** xem xét các chiều phù hợp và tác động tiềm tàng.
5. **Kiểm tra ngưỡng:** xác định có điều kiện bắt buộc chuyển cấp hay không.
6. **Đề xuất mức:** ghi severity sơ bộ, độ tin cậy, giả định và thông tin còn thiếu.
7. **Kích hoạt phản ứng:** thông báo đúng vai trò, ưu tiên và nhịp cập nhật.
8. **Đặt thời điểm đánh giá lại:** xác định ai cập nhật severity và khi nào cần xem xét tiếp.

Phân loại ban đầu không cần chờ điều tra hoàn tất. Mục đích là lựa chọn phản ứng phù hợp trong khi tiếp tục xác minh.

## 9. Rà soát và thay đổi severity trong quá trình xử lý

Severity là đánh giá động. Khi có thông tin mới, mức độ có thể tăng hoặc giảm.

### Khi nào cần tăng severity?

- Phát hiện thêm hệ thống, tài khoản, khách hàng hoặc dữ liệu bị ảnh hưởng.
- Xác nhận truy cập trái phép, trích xuất dữ liệu hoặc thay đổi dữ liệu.
- Sự cố lan sang môi trường khác hoặc nhà thầu phụ.
- Phương án dự phòng không hoạt động hoặc thời gian gián đoạn vượt ngưỡng.
- Phát hiện nghĩa vụ thông báo hoặc tác động pháp lý đáng kể.
- Kiểm soát ban đầu thất bại, sự cố tái diễn hoặc không thể cô lập.
- Bằng chứng mới cho thấy tác động tiềm tàng lớn hơn đánh giá ban đầu.

### Khi nào có thể giảm severity?

- Phạm vi được xác minh nhỏ hơn và có bằng chứng đáng tin cậy.
- Tài khoản hoặc thành phần bị ảnh hưởng đã được cô lập, không có dấu hiệu lan rộng trong phạm vi kiểm tra phù hợp.
- Dữ liệu được xác nhận không bị truy cập hoặc thay đổi theo tiêu chí điều tra đã thống nhất.
- Dịch vụ đã phục hồi và tác động còn lại được kiểm soát.
- Nghĩa vụ và ảnh hưởng đến khách hàng được đánh giá đầy đủ, không còn ngưỡng cao hơn.

Việc giảm severity cần thận trọng. “Chưa tìm thấy bằng chứng” không luôn đồng nghĩa với “không xảy ra”, nhất là khi nhật ký không đầy đủ hoặc thời gian lưu không bao phủ toàn bộ giai đoạn. Cần ghi giới hạn điều tra và người có thẩm quyền xác nhận.

### Nhật ký thay đổi severity

Mỗi lần thay đổi cần lưu mức trước, mức sau, thời điểm, người quyết định, lý do, bằng chứng mới, tác động đến nguồn lực và bên đã được thông báo. Nếu mức thay đổi làm giảm nhịp cập nhật hoặc giải phóng nguồn lực, cần xác nhận rằng các nhóm liên quan đã nhận được thông tin.

## 10. Severity và quy trình escalation

Escalation (chuyển cấp) là việc chuyển thông tin và quyền điều phối đến cấp hoặc nhóm có thẩm quyền phù hợp khi sự cố vượt khả năng xử lý, ngưỡng tác động hoặc điều kiện đã quy định.

Ma trận chuyển cấp cần nêu:

- Mức severity và ngưỡng kích hoạt.
- Người chịu trách nhiệm phân loại ban đầu.
- Người có quyền xác nhận hoặc thay đổi mức.
- Nhóm kỹ thuật, nghiệp vụ và quản lý cần được huy động.
- Thời hạn thông báo và kênh liên hệ.
- Người chỉ huy sự cố và người thay thế.
- Nhịp cập nhật, định dạng báo cáo và cơ chế ghi nhận quyết định.
- Điều kiện kết thúc chuyển cấp hoặc bàn giao sang giai đoạn phục hồi.

Ví dụ ma trận vai trò:

| Mức | Vai trò điều phối | Nhóm tham gia thường gặp | Báo cáo quản lý |
|---|---|---|---|
| SEV-1 | Incident commander cấp tổ chức hoặc người được chỉ định | An toàn thông tin, SOC/IR, IT, chủ dịch vụ, pháp chế/tuân thủ, quyền riêng tư, truyền thông, quản lý liên tục và lãnh đạo liên quan. | Lãnh đạo cấp cao theo nhịp đã quy định; cân nhắc kích hoạt cơ chế khủng hoảng. |
| SEV-2 | Incident manager hoặc trưởng nhóm ứng phó | Nhóm kỹ thuật liên quan, chủ dịch vụ, an toàn thông tin, pháp chế/tuân thủ khi cần. | Lãnh đạo đơn vị và chủ sở hữu rủi ro. |
| SEV-3 | Trưởng nhóm vận hành/ứng phó được giao | Nhóm hệ thống, chủ sở hữu ứng dụng và hỗ trợ cần thiết. | Quản lý chức năng theo quy trình. |
| SEV-4 | Nhóm phụ trách hoặc service desk | Người xử lý và chủ sở hữu tài sản khi cần. | Tổng hợp theo báo cáo vận hành. |

Ma trận là ví dụ, cần điều chỉnh theo quy mô và cơ cấu. Một tổ chức nhỏ có thể kết hợp vai trò nhưng vẫn phải xác định rõ người ra quyết định, người thực hiện và người được thông báo.

## 11. Severity và truyền thông sự cố

Severity ảnh hưởng đến cách thức và tần suất truyền thông, nhưng không nên dùng mức độ như căn cứ duy nhất để quyết định mọi thông báo bên ngoài.

### Truyền thông nội bộ

Người nhận thường gồm nhóm ứng phó, chủ sở hữu dịch vụ, lãnh đạo, pháp chế/tuân thủ, quyền riêng tư, nhân sự, quản lý nhà cung cấp và bộ phận hỗ trợ khách hàng. Nội dung cần nêu mức hiện tại, điều đã xác nhận, điều chưa biết, tác động, hành động và mốc cập nhật.

### Thông báo cho khách hàng và đối tác

Việc thông báo phụ thuộc tác động, hợp đồng, vai trò của tổ chức và nghĩa vụ áp dụng. Cần có người phê duyệt nội dung, xác minh dữ liệu và phối hợp truyền thông. Không nên gửi thông tin suy đoán hoặc tiết lộ chi tiết điều tra có thể làm tăng rủi ro.

### Thông báo cho cơ quan quản lý hoặc cá nhân

Nghĩa vụ và thời hạn cần được pháp chế/tuân thủ và chức năng quyền riêng tư xác minh theo văn bản cụ thể, loại dữ liệu, phạm vi địa lý và vai trò của tổ chức. Không có một thời hạn chung áp dụng cho mọi sự cố. Severity cao có thể làm tăng tính khẩn cấp nhưng không thay thế việc phân tích điều kiện pháp lý.

### Cập nhật khi severity thay đổi

Khi mức tăng hoặc giảm, cần thông báo cho các vai trò có quyết định hoặc hành động bị ảnh hưởng. Không nên để lãnh đạo tiếp tục sử dụng một báo cáo mức cũ sau khi tình hình đã thay đổi.

## 12. Vai trò và trách nhiệm trong phân loại

| Vai trò | Trách nhiệm liên quan đến severity |
|---|---|
| Người phát hiện/đầu mối tiếp nhận | Báo cáo kịp thời, cung cấp dấu hiệu và thông tin ban đầu; không tự kết luận vượt thẩm quyền. |
| SOC/nhóm giám sát | Xác minh cảnh báo, cung cấp dữ liệu kỹ thuật, nhận diện phạm vi sơ bộ. |
| Incident manager/incident commander | Điều phối phân loại, xác nhận mức theo thẩm quyền, huy động nguồn lực và cập nhật quyết định. |
| Chủ sở hữu hệ thống/dịch vụ | Đánh giá tác động đến dịch vụ, người dùng, phụ thuộc và khả năng phục hồi. |
| Chủ sở hữu dữ liệu | Đánh giá loại dữ liệu, độ nhạy cảm, phạm vi và tác động đến dữ liệu. |
| Pháp chế/tuân thủ/quyền riêng tư | Đánh giá nghĩa vụ, điều kiện thông báo, yêu cầu bảo toàn và rủi ro pháp lý. |
| Truyền thông/quan hệ khách hàng | Chuẩn bị thông điệp đã được phê duyệt và điều phối kênh thông tin. |
| Lãnh đạo có thẩm quyền | Quyết định ưu tiên, nguồn lực, chấp nhận rủi ro và hành động ở cấp tổ chức. |
| Ghi nhận sự cố | Duy trì dòng thời gian, nhật ký quyết định, thay đổi severity và danh sách việc cần làm. |

Người phân loại cần có quyền truy cập thông tin cần thiết và hiểu tiêu chí. Nếu các nhóm bất đồng, incident commander hoặc cấp được quy định phải đưa ra quyết định tạm thời, ghi nhận ý kiến và chỉ định cách xác minh tiếp.

## 13. Hồ sơ và bằng chứng phân loại severity

Hồ sơ cần giúp người đọc sau này hiểu vì sao tổ chức chọn một mức, ai đã quyết định và thông tin nào có tại thời điểm đó.

| Trường hồ sơ | Nội dung |
|---|---|
| Incident ID | Mã sự cố duy nhất. |
| Thời điểm phát hiện/tiếp nhận | Ngày giờ, múi giờ, nguồn báo cáo. |
| Mô tả và loại sự kiện | Dấu hiệu, hệ thống, tài khoản và hoạt động liên quan. |
| Tài sản/dịch vụ | Chủ sở hữu, mức quan trọng, môi trường và phụ thuộc. |
| Dữ liệu | Loại, độ nhạy cảm, phạm vi và trạng thái ảnh hưởng. |
| Tác động theo chiều | Bảo mật, toàn vẹn, sẵn sàng, khách hàng, vận hành, nghĩa vụ, tài chính và uy tín. |
| Severity ban đầu | Mức, thời điểm, người đánh giá và độ tin cậy. |
| Ngưỡng chuyển cấp | Điều kiện nào được đáp ứng và cách áp dụng. |
| Căn cứ/bằng chứng | Nhật ký, cảnh báo, xác nhận hệ thống, báo cáo và nguồn dữ liệu. |
| Thông tin chưa biết | Giả định, giới hạn điều tra và kế hoạch xác minh. |
| Quyết định escalation | Người được thông báo, nhóm huy động và thời điểm. |
| Lịch sử thay đổi | Mức trước/sau, lý do, bằng chứng mới và người phê duyệt. |
| Tác động truyền thông | Bên cần thông báo, người phê duyệt và trạng thái đánh giá nghĩa vụ. |

Không cần mọi trường đều có kết luận ngay lúc tiếp nhận. Có thể ghi “đang xác minh” và cập nhật. Điều quan trọng là phân biệt thông tin chưa biết với thông tin đã được kiểm tra và không phát hiện.

## 14. Ví dụ tổng hợp: sự cố tài khoản quản trị trên nền tảng đám mây

Một tổ chức sử dụng nền tảng đám mây để vận hành cổng khách hàng. Nhóm giám sát phát hiện đăng nhập bất thường vào một tài khoản quản trị của nhà cung cấp dịch vụ. Tài khoản có quyền thay đổi cấu hình môi trường và xem một số dữ liệu khách hàng. Ban đầu chưa xác định có thao tác trái phép thành công hay không.

### Phân loại ban đầu

Nhóm tiếp nhận ghi nhận thời điểm, tài khoản, nền tảng và nguồn cảnh báo. Vì đây là tài khoản có quyền cao và có thể truy cập dữ liệu khách hàng, sự cố được tạm phân loại SEV-2 hoặc mức cao tương ứng trong mô hình nội bộ, đồng thời chuyển cấp để xác minh. Đây là mức sơ bộ dựa trên tác động tiềm tàng, không phải kết luận dữ liệu đã bị truy cập.

### Thu thập bằng chứng

Nhóm IAM và nhà cung cấp xác minh trạng thái tài khoản, lịch sử đăng nhập và phiên hoạt động. Nhóm vận hành kiểm tra thay đổi cấu hình; chủ sở hữu dữ liệu xác định loại dữ liệu mà tài khoản có thể truy cập. Pháp chế/tuân thủ và quyền riêng tư đánh giá điều kiện nghĩa vụ nếu có bằng chứng truy cập dữ liệu.

### Cập nhật mức độ

Nếu xác minh tài khoản không đăng nhập thành công, không có phiên hoạt động và phạm vi nhật ký đủ tin cậy, severity có thể được xem xét giảm sau khi người có thẩm quyền xác nhận. Nếu phát hiện phiên đã truy cập dữ liệu nhạy cảm hoặc thay đổi cấu hình có thể ảnh hưởng nhiều khách hàng, severity cần tăng theo ngưỡng đã định.

### Hồ sơ quyết định

Nhật ký sự cố cần lưu mức ban đầu, các chiều tác động, bằng chứng, giới hạn nhật ký, quyết định chuyển cấp và lý do thay đổi mức. Không nên xóa nhận định ban đầu khi hạ severity; lịch sử cho thấy tổ chức đã phản ứng thận trọng dựa trên thông tin tại thời điểm đó.

## 15. Tình huống khác cần chú ý

### Ransomware hoặc mã độc ảnh hưởng đến dịch vụ

Severity cần xét số hệ thống và đơn vị bị ảnh hưởng, khả năng lan rộng, tình trạng dữ liệu, khả năng khôi phục, mức gián đoạn và sự tồn tại của phương án dự phòng. Không nên chỉ dựa vào số thiết bị có cảnh báo. Một máy chủ có vai trò trọng yếu có thể gây tác động lớn hơn nhiều thiết bị đầu cuối ít quan trọng.

### Rò rỉ dữ liệu giới hạn

Số lượng bản ghi không phải yếu tố duy nhất. Cần xét độ nhạy cảm, khả năng nhận diện cá nhân, quyền truy cập của người nhận, thời gian phơi lộ, khả năng thu hồi và nghĩa vụ liên quan. Một lượng nhỏ dữ liệu có độ nhạy cảm cao vẫn có thể tạo tác động nghiêm trọng.

### Gián đoạn dịch vụ

Đánh giá dịch vụ nào bị ảnh hưởng, người dùng nào không thể tiếp tục công việc, thời gian gián đoạn, tác động dây chuyền và khả năng phục hồi. Một trang nội bộ không trọng yếu có thể được xử lý khác với dịch vụ thanh toán, y tế hoặc hệ thống hỗ trợ hoạt động thiết yếu.

### Sự cố tại nhà cung cấp

Không chỉ xét dịch vụ trực tiếp bị gián đoạn. Cần xem dữ liệu của tổ chức, nhà thầu phụ, thành phần dùng chung, quyền truy cập từ xa và khả năng nhà cung cấp cung cấp bằng chứng. Nếu phạm vi chưa rõ nhưng có dấu hiệu ảnh hưởng đến dịch vụ trọng yếu, cần chuyển cấp sớm.

## 16. Theo dõi chất lượng phân loại

Tổ chức có thể sử dụng chỉ số để đánh giá việc phân loại có nhất quán và hỗ trợ phản ứng hiệu quả hay không.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Thời gian từ tiếp nhận đến phân loại ban đầu | Đo tốc độ đánh giá sơ bộ. | Cần phân biệt thời gian chờ thông tin và thời gian xử lý. |
| Tỷ lệ sự cố được phân loại trong SLA | Đo việc tuân thủ thời hạn phân loại theo quy trình. | Phân tích theo mức độ và ca trực. |
| Tỷ lệ thay đổi severity | Cho thấy mức độ biến động của đánh giá ban đầu. | Tăng không nhất thiết là lỗi; cần xem nguyên nhân và chất lượng thông tin ban đầu. |
| Tỷ lệ hạ severity không có bằng chứng mới | Cảnh báo quyết định thay đổi thiếu căn cứ. | Rà soát mẫu và thẩm quyền quyết định. |
| Tỷ lệ sự cố vượt ngưỡng nhưng không chuyển cấp đúng hạn | Đánh giá hiệu lực escalation. | Đây là chỉ số cần xử lý ưu tiên. |
| Tỷ lệ hồ sơ có đủ căn cứ phân loại | Đo khả năng truy vết quyết định. | Xét cả bằng chứng và thông tin chưa biết. |
| Tỷ lệ tái phân loại sau kiểm toán/sau sự cố | Cho thấy tiêu chí hoặc đào tạo có thể cần cải thiện. | Phân tích theo loại sự cố và đơn vị. |

Chỉ số cần có định nghĩa, nguồn dữ liệu, người sở hữu, tần suất và ngưỡng. Không nên đặt mục tiêu “không thay đổi severity”; phân loại cần được cập nhật khi bằng chứng thay đổi. Mục tiêu là quyết định có căn cứ, đúng lúc và được ghi nhận.

## 17. Lỗi thường gặp khi xác định incident severity

- **Dựa vào tên cảnh báo:** cùng một loại cảnh báo có thể có tác động rất khác tùy tài sản và quyền liên quan.
- **Chỉ xét tác động đã xác nhận:** bỏ qua tác động tiềm tàng khi chưa đủ dữ liệu, khiến phản ứng chậm.
- **Dùng điểm trung bình làm loãng tác động lớn:** một chiều nghiêm trọng bị che bởi nhiều chiều thấp.
- **Nhầm severity với urgency:** xử lý nhanh không nhất thiết đồng nghĩa tác động nghiêm trọng và ngược lại.
- **Không có ngưỡng chuyển cấp:** người trực tự quyết theo cảm nhận và kết quả không nhất quán.
- **Hạ mức vì thiếu thông tin:** “chưa biết” bị coi như “không ảnh hưởng”.
- **Không đánh giá lại:** mức ban đầu tiếp tục được dùng dù phạm vi và hậu quả đã thay đổi.
- **Không ghi lý do thay đổi:** không thể giải thích quyết định với lãnh đạo hoặc kiểm toán viên.
- **Chỉ xét hệ thống, bỏ qua dữ liệu và con người:** đánh giá thấp tác động đến khách hàng, nhân viên hoặc nghĩa vụ.
- **Không xét phụ thuộc bên thứ ba:** bỏ sót tác động dây chuyền qua nhà cung cấp hoặc thành phần dùng chung.
- **Đồng nhất phục hồi dịch vụ với kết thúc sự cố:** dữ liệu, nguyên nhân và nghĩa vụ có thể vẫn chưa được giải quyết.
- **Dùng severity để đánh giá hiệu suất cá nhân:** tạo động cơ hạ mức hoặc che giấu sự cố.

## 18. Bài tập áp dụng

Một doanh nghiệp cung cấp dịch vụ đặt hàng trực tuyến nhận được ba báo cáo trong cùng một buổi:

- Một ứng dụng nội bộ không trọng yếu bị gián đoạn trong thời gian ngắn; người dùng có phương án làm việc thay thế.
- Một tài khoản quản trị trên môi trường sản xuất có đăng nhập bất thường; chưa xác định phiên truy cập có thành công hay không.
- Một nhà cung cấp thông báo có sự cố tại thành phần lưu trữ dùng chung; chưa rõ dữ liệu của doanh nghiệp có nằm trong phạm vi bị ảnh hưởng hay không.

**Yêu cầu:**

1. Phân biệt severity, priority và urgency cho từng báo cáo.
2. Xác định các chiều tác động cần đánh giá và thông tin còn thiếu.
3. Đề xuất severity ban đầu và giải thích căn cứ, giả định, độ tin cậy.
4. Xác định điều kiện nào cần chuyển cấp ngay dù chưa xác nhận toàn bộ tác động.
5. Phân công vai trò và nhóm cần tham gia xác minh.
6. Nêu bằng chứng cần thu thập và thời điểm đánh giá lại severity.
7. Mô tả điều kiện có thể làm tăng hoặc giảm mức sau khi có thông tin mới.
8. Xác định nội dung cần ghi trong nhật ký quyết định và thông báo nội bộ.

**Gợi ý phân tích:**

- Ứng dụng nội bộ có phương án thay thế có thể có severity thấp hơn, nhưng cần xác minh thời gian gián đoạn và quy trình phụ thuộc.
- Tài khoản quản trị có quyền cao cần được xem xét thận trọng; xác minh nhật ký xác thực, phiên hoạt động, thay đổi cấu hình và phạm vi truy cập.
- Sự cố nhà cung cấp cần xác định dịch vụ, vùng lưu trữ, dữ liệu và nhà thầu phụ liên quan; chưa rõ phạm vi không đồng nghĩa không có tác động.
- Mức ban đầu cần dựa trên tiêu chí và ngưỡng của tổ chức; có thể tạm xếp cao hơn để huy động nhóm khi có dấu hiệu đáng tin cậy về tác động lớn.
- Khi có bằng chứng mới, ghi mức trước/sau, lý do, người quyết định và tác động đến escalation.

## Ghi nhớ

- Incident severity đánh giá mức tác động thực tế hoặc tiềm tàng của sự cố đối với dữ liệu, hệ thống, dịch vụ, con người, nghĩa vụ và hoạt động.
- Severity khác với priority và urgency; cần quản lý các trường này riêng biệt.
- Đánh giá nhiều chiều: bảo mật, toàn vẹn, sẵn sàng, khách hàng, vận hành, nghĩa vụ, tài chính, uy tín và khả năng lan rộng.
- Khi thông tin chưa đầy đủ, ghi rõ điều đã biết/chưa biết và áp dụng ngưỡng chuyển cấp; không mặc định chưa biết là không ảnh hưởng.
- Mô hình severity cần có tiêu chí, ngưỡng, vai trò, thời hạn và phản ứng tương ứng.
- Không dùng điểm trung bình để làm loãng một tác động nghiêm trọng; cần xét ngưỡng bắt buộc và mức cao nhất có căn cứ.
- Severity có thể tăng hoặc giảm khi có bằng chứng mới; mọi thay đổi phải có lý do, người quyết định và lịch sử.
- Hồ sơ cần liên kết phân loại, bằng chứng, escalation, truyền thông và quyết định.

Phân loại incident severity nhất quán giúp tổ chức huy động đúng nguồn lực, chuyển cấp kịp thời và truyền đạt mức tác động có căn cứ. Khi tiêu chí rõ ràng, quyết định được cập nhật theo bằng chứng và lịch sử được lưu đầy đủ, hoạt động ứng phó sự cố trở nên minh bạch và hỗ trợ tốt hơn cho quản trị rủi ro an toàn thông tin.
