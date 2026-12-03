# Control crosswalk

## 1. Control crosswalk là gì?

**Control crosswalk (bảng đối chiếu kiểm soát)** là cách lập và duy trì mối liên hệ có cấu trúc giữa các yêu cầu từ quy định, tiêu chuẩn, hợp đồng hoặc chính sách với mục tiêu kiểm soát và các biện pháp kiểm soát mà tổ chức áp dụng. Bảng đối chiếu giúp xác định yêu cầu nào được đáp ứng bằng kiểm soát nào, kiểm soát bao phủ phần nào, bằng chứng nằm ở đâu và còn khoảng trống nào cần xử lý.

Trong quản trị an toàn thông tin, một tổ chức thường phải đáp ứng nhiều nguồn yêu cầu cùng lúc. Các yêu cầu có thể dùng thuật ngữ khác nhau nhưng hướng đến mục tiêu tương tự, chẳng hạn quản lý quyền truy cập, bảo vệ dữ liệu, ghi nhận sự kiện, quản lý nhà cung cấp hoặc ứng phó sự cố. Nếu mỗi nguồn yêu cầu được quản lý độc lập, tổ chức dễ tạo ra nhiều bảng kiểm soát trùng lặp, bỏ sót nghĩa vụ hoặc cung cấp bằng chứng không nhất quán.

Control crosswalk tạo một lớp liên kết để tổ chức có thể nhìn thấy:

- Yêu cầu cụ thể nào áp dụng cho tổ chức, dịch vụ, hệ thống hoặc loại dữ liệu nào.
- Mục tiêu kiểm soát nào cần đạt để đáp ứng yêu cầu.
- Control nội bộ nào đang được thiết kế hoặc vận hành để đạt mục tiêu đó.
- Control bao phủ đầy đủ hay chỉ một phần yêu cầu.
- Bằng chứng nào hỗ trợ kết luận và ai chịu trách nhiệm cung cấp.
- Những yêu cầu chưa được đáp ứng, chưa xác minh hoặc cần quyết định xử lý.

Ví dụ, một yêu cầu về quản lý truy cập có thể được hỗ trợ bởi chính sách kiểm soát truy cập, quy trình cấp và thu hồi quyền, MFA, rà soát quyền định kỳ và giám sát hoạt động đặc quyền. Một control như MFA cũng có thể hỗ trợ nhiều yêu cầu khác nhau về xác thực, bảo vệ tài khoản và truy cập từ xa.

Trong module **SECURITY_GOVERNANCE_RISK**, control crosswalk kết nối mapping quy định với risk register, control library, kế hoạch treatment và hồ sơ bằng chứng. Nó giúp lãnh đạo hiểu phạm vi nghĩa vụ, người phụ trách và trạng thái đáp ứng để đưa ra quyết định có căn cứ.

## 2. Phân biệt nguồn yêu cầu, yêu cầu và control

Khi lập crosswalk, cần phân biệt ba lớp thông tin:

| Lớp | Ý nghĩa | Ví dụ |
|---|---|---|
| Source – Nguồn yêu cầu | Văn bản hoặc thỏa thuận tạo ra yêu cầu | Quy định áp dụng, tiêu chuẩn, hợp đồng khách hàng, chính sách nội bộ |
| Requirement – Yêu cầu | Nghĩa vụ hoặc kết quả cụ thể được trích xuất từ nguồn | Phải giới hạn quyền truy cập theo nhu cầu công việc và rà soát khi thay đổi vai trò |
| Control – Kiểm soát | Hoạt động cụ thể tổ chức thiết kế và vận hành để đạt yêu cầu | Chủ sở hữu hệ thống phê duyệt quyền; IAM cấp quyền theo vai trò; quyền được rà soát theo chu kỳ |

Không nên coi tên một tiêu chuẩn hoặc một điều khoản là control. Nguồn yêu cầu cần được phân rã thành các yêu cầu có thể đánh giá. Sau đó, tổ chức mới xác định mục tiêu kiểm soát và control phù hợp.

Ví dụ, câu “bảo vệ thông tin nhạy cảm” quá rộng để đối chiếu trực tiếp. Cần xác định yêu cầu cụ thể hơn: dữ liệu được phân loại, quyền truy cập bị giới hạn, dữ liệu được bảo vệ khi truyền hoặc lưu trữ, hoạt động truy cập được ghi nhận và sự cố được xử lý theo quy trình. Mỗi yêu cầu có thể liên kết với một hoặc nhiều control.

## 3. Crosswalk không đồng nghĩa với chứng nhận tuân thủ

Một bảng đối chiếu cho thấy mối quan hệ giữa yêu cầu và kiểm soát; nó không tự chứng minh rằng tổ chức đã đáp ứng yêu cầu. Việc một control được liên kết với một điều khoản không có nghĩa control đã được triển khai, vận hành hiệu quả hoặc bao phủ đầy đủ.

Cần phân biệt:

- **Mapped:** đã xác định được mối liên hệ giữa yêu cầu và control.
- **Designed:** control được thiết kế với mục tiêu và phạm vi phù hợp.
- **Implemented:** control đã được triển khai trong phạm vi xác định.
- **Operating:** control đang được vận hành theo quy trình và tần suất.
- **Effective:** có bằng chứng phù hợp cho thấy control đạt mục tiêu trong điều kiện thực tế.
- **Compliant:** tổ chức đã đánh giá đầy đủ yêu cầu áp dụng và có cơ sở kết luận đáp ứng theo tiêu chí, phạm vi và kỳ đánh giá xác định.

Một control có thể được mapping nhưng chưa triển khai. Một control đã triển khai có thể chưa có bằng chứng vận hành. Một control hoạt động tốt vẫn có thể chỉ đáp ứng một phần yêu cầu nếu điều khoản còn đòi hỏi hoạt động hoặc phạm vi khác.

Vì vậy, crosswalk là công cụ truy vết và phân tích. Kết luận tuân thủ cần dựa trên đánh giá phạm vi áp dụng, tiêu chí, trạng thái kiểm soát, bằng chứng và các nghĩa vụ liên quan. Việc mapping không thay thế tư vấn pháp lý hoặc quyết định của cơ quan có thẩm quyền.

## 4. Các loại quan hệ trong control crosswalk

Quan hệ giữa requirement và control thường là nhiều – nhiều:

- Một requirement có thể cần nhiều control để đáp ứng các thành phần khác nhau.
- Một control có thể hỗ trợ nhiều requirement từ các nguồn khác nhau.
- Một requirement có thể chỉ được đáp ứng một phần bởi control hiện có.
- Một control có thể liên quan nhưng không đủ để đáp ứng toàn bộ nghĩa vụ.
- Một requirement có thể cần quy trình, công nghệ, hợp đồng và bằng chứng phối hợp.

Ví dụ, yêu cầu quản lý truy cập của nhân viên và nhà cung cấp có thể liên kết với:

1. Chính sách quản lý danh tính và quyền truy cập.
2. Quy trình cấp, thay đổi và thu hồi quyền.
3. MFA cho truy cập từ xa và truy cập đặc quyền.
4. Rà soát quyền theo chu kỳ và khi thay đổi vai trò.
5. Giám sát và lưu log hoạt động truy cập.

Ngược lại, quy trình thu hồi quyền có thể hỗ trợ yêu cầu từ chính sách nội bộ, hợp đồng khách hàng và quy định bảo vệ dữ liệu. Crosswalk cần ghi rõ từng quan hệ thay vì sao chép cùng một câu mô tả vào nhiều bảng không liên kết.

### 4.1. Các loại quan hệ mapping

| Quan hệ | Ý nghĩa | Khi sử dụng |
|---|---|---|
| Direct mapping | Control trực tiếp xử lý nội dung chính của requirement | Control thực hiện đúng hoạt động được yêu cầu |
| Supporting mapping | Control hỗ trợ một phần mục tiêu hoặc tạo điều kiện để requirement được đáp ứng | Một quy trình phụ trợ, log hoặc cơ chế giám sát |
| Partial coverage | Control chỉ bao phủ một phần phạm vi hoặc thành phần yêu cầu | Chưa áp dụng cho mọi hệ thống, người dùng hoặc loại dữ liệu |
| Inherited mapping | Control được cung cấp bởi nền tảng, dịch vụ dùng chung hoặc nhà cung cấp | Dịch vụ cloud, trung tâm dữ liệu hoặc nền tảng định danh tập trung |
| Not mapped | Chưa xác định được control phù hợp | Yêu cầu mới hoặc chưa được phân tích |
| Not applicable | Có căn cứ cho thấy requirement không áp dụng trong phạm vi đã xác định | Tổ chức không thực hiện hoạt động thuộc điều khoản đó |

Các nhãn trên là ví dụ. Tổ chức cần định nghĩa rõ ý nghĩa và cách sử dụng trong phương pháp nội bộ. Không nên dùng “Not applicable” chỉ vì chưa có bằng chứng hoặc chưa tìm được control.

### 4.2. Mapping control-to-control

Ngoài quan hệ requirement-to-control, tổ chức có thể xây dựng **control-to-control crosswalk** để đối chiếu các bộ khung, tiêu chuẩn hoặc danh mục kiểm soát với nhau. Ví dụ, một control nội bộ về rà soát quyền có thể được liên hệ với nhiều control reference trong các framework khác nhau.

Mapping giữa hai bộ khung chỉ thể hiện sự tương đồng về chủ đề hoặc mục tiêu. Nội dung, phạm vi, tần suất, đối tượng và bằng chứng có thể khác nhau. Không nên tuyên bố hai control tương đương hoàn toàn nếu chưa phân tích từng thành phần.

## 5. Xác định nguồn yêu cầu và phạm vi áp dụng

Trước khi lập crosswalk, tổ chức cần xác định nguồn nào có liên quan và vì sao. Các nguồn có thể gồm:

- Quy định pháp luật và yêu cầu của cơ quan quản lý tại nơi tổ chức hoạt động.
- Nghĩa vụ theo giấy phép, điều kiện kinh doanh hoặc yêu cầu ngành.
- Hợp đồng khách hàng, thỏa thuận xử lý dữ liệu và cam kết dịch vụ.
- Tiêu chuẩn hoặc framework mà tổ chức tự nguyện áp dụng hoặc cam kết đạt được.
- Chính sách, quy trình và tiêu chuẩn nội bộ.
- Yêu cầu từ công ty mẹ, đối tác hoặc chương trình bảo đảm của bên thứ ba.

Không phải mọi nguồn đều có cùng tính chất. Một quy định bắt buộc, một điều khoản hợp đồng và một framework tự nguyện có cơ sở áp dụng và hậu quả khác nhau. Crosswalk cần ghi rõ loại nguồn, cơ sở áp dụng và chủ sở hữu xác nhận.

### 5.1. Các câu hỏi xác định applicability

Đối với từng nguồn yêu cầu, cần xem xét:

1. Pháp nhân hoặc đơn vị nào thuộc phạm vi?
2. Tổ chức hoạt động tại quốc gia, khu vực hoặc ngành nào có liên quan?
3. Tổ chức cung cấp sản phẩm, dịch vụ hoặc xử lý dữ liệu gì?
4. Vai trò của tổ chức là bên kiểm soát dữ liệu, bên xử lý, nhà cung cấp hay khách hàng?
5. Loại dữ liệu, hệ thống và đối tượng nào được đề cập?
6. Điều kiện kích hoạt nghĩa vụ đã xảy ra hay chưa?
7. Nghĩa vụ có hiệu lực từ ngày nào và có thay đổi theo phiên bản không?
8. Có ngoại lệ, ngưỡng hoặc điều kiện áp dụng nào cần xác minh không?

Kết luận applicability nên có căn cứ và người xác nhận phù hợp, thường gồm pháp chế, tuân thủ, quản trị rủi ro và chủ sở hữu nghiệp vụ. Không nên suy ra một quy định áp dụng chỉ từ tên ngành hoặc vị trí văn phòng.

### 5.2. Phân biệt không áp dụng và chưa xác định

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Applicable | Có căn cứ xác định yêu cầu áp dụng | Đưa vào phạm vi mapping và đánh giá |
| Not applicable | Có căn cứ xác định điều kiện áp dụng không được đáp ứng | Ghi lý do, bằng chứng và người xác nhận |
| Pending determination | Chưa đủ thông tin để kết luận | Giao người xác minh và ngày cần kết luận |
| Partially applicable | Chỉ một phần pháp nhân, dịch vụ, dữ liệu hoặc hoạt động thuộc phạm vi | Ghi rõ phần áp dụng và phần không áp dụng |

Trạng thái Pending determination không được xem là Not applicable. Nếu chưa rõ, cần giữ yêu cầu trong danh sách chờ xác định và theo dõi cho đến khi có kết luận.

## 6. Phân rã yêu cầu thành các đơn vị có thể đối chiếu

Một điều khoản có thể chứa nhiều nghĩa vụ. Nếu mapping cả điều khoản với một control duy nhất, tổ chức có thể bỏ sót thành phần quan trọng.

Ví dụ, một yêu cầu tổng hợp có thể bao gồm:

- Xác định danh tính người dùng.
- Phê duyệt quyền theo nhu cầu công việc.
- Cấp quyền tối thiểu.
- Rà soát quyền định kỳ.
- Thu hồi quyền khi chấm dứt hoặc thay đổi vai trò.
- Lưu bằng chứng và xử lý ngoại lệ.

Nên phân rã thành requirement statement riêng, mỗi statement có thể được đánh giá và liên kết với control cụ thể. Cần giữ tham chiếu đến điều khoản gốc để không mất ngữ cảnh.

### 6.1. Viết requirement statement rõ ràng

Một requirement statement tốt thường nêu:

- Chủ thể hoặc đối tượng chịu yêu cầu.
- Hành động hoặc kết quả phải đạt.
- Phạm vi hệ thống, dữ liệu hoặc hoạt động.
- Tần suất, thời điểm hoặc điều kiện kích hoạt nếu có.
- Kết quả hoặc bằng chứng cần duy trì.
- Tham chiếu chính xác đến nguồn gốc.

Ví dụ chưa đủ rõ: “Quản lý quyền truy cập”.

Ví dụ đã phân rã: “Tổ chức phải phê duyệt quyền truy cập vào hệ thống xử lý dữ liệu khách hàng theo vai trò và nhu cầu công việc trước khi cấp quyền; thay đổi quyền phải được phê duyệt; quyền không còn cần thiết phải được thu hồi theo quy trình.”

Không được tự thêm nghĩa vụ mà nguồn không yêu cầu. Khi diễn giải để phục vụ mapping, cần giữ nguyên ý nghĩa của văn bản gốc và phân biệt phần trích xuất với hướng dẫn nội bộ.

## 7. Xây dựng control library làm nguồn đối chiếu

Control library là danh mục kiểm soát chuẩn của tổ chức. Nó giúp nhiều nhóm sử dụng chung định nghĩa và tránh tạo ra nhiều bản ghi trùng lặp cho cùng một hoạt động.

Mỗi control nên có:

| Trường | Nội dung |
|---|---|
| Control ID | Mã định danh ổn định |
| Control title | Tên kiểm soát ngắn gọn |
| Control objective | Mục tiêu kiểm soát |
| Control description | Hoạt động, người thực hiện, phạm vi và tần suất |
| Control type | Administrative, technical hoặc physical |
| Control function | Preventive, detective, corrective hoặc recovery |
| Control owner | Người hoặc vai trò chịu trách nhiệm |
| Scope | Hệ thống, dữ liệu, đơn vị, môi trường được bao phủ |
| Frequency | Liên tục, theo sự kiện hoặc theo chu kỳ |
| Implementation status | Planned, implemented, operating hoặc retired theo quy ước |
| Evidence source | Log, báo cáo, ticket, biên bản hoặc kết quả kiểm thử |
| Dependencies | Hệ thống, quy trình hoặc nhà cung cấp phụ thuộc |
| Review date | Ngày rà soát mô tả và hiệu lực |

Mã control cần ổn định ngay cả khi tên hiển thị thay đổi. Nếu control được thay thế hoặc ngừng sử dụng, cần giữ lịch sử phiên bản và thời điểm hiệu lực để mapping trong các kỳ trước vẫn truy vết được.

### 7.1. Mô tả control có thể kiểm chứng

Có thể dùng cấu trúc:

> **[Vai trò]** thực hiện **[hoạt động]** đối với **[phạm vi]** theo **[tần suất/điều kiện]** bằng **[công cụ/quy trình]**; **[vai trò rà soát]** kiểm tra kết quả, ngoại lệ được xử lý theo **[quy trình]** và bằng chứng được lưu tại **[nguồn]**.

Ví dụ: “Nhóm quản trị danh tính rà soát quyền đặc quyền trên các hệ thống production mỗi tháng, đối chiếu với danh sách nhân sự và yêu cầu công việc; chủ sở hữu hệ thống phê duyệt quyền cần giữ lại; quyền không còn hợp lệ được thu hồi và báo cáo rà soát được lưu trong hệ thống quản lý truy cập.”

Mô tả như vậy giúp đánh giá phạm vi, tần suất, trách nhiệm và bằng chứng. Một dòng như “đảm bảo quyền truy cập an toàn” không đủ để xác định hoạt động kiểm soát thực tế.

## 8. Thiết kế cấu trúc control crosswalk

Crosswalk có thể được lưu trong bảng tính, hệ thống GRC hoặc cơ sở dữ liệu. Dù dùng công cụ nào, cần tách thông tin nguồn, requirement, control và quan hệ mapping để hỗ trợ quan hệ nhiều – nhiều.

### 8.1. Các thực thể chính

| Thực thể | Vai trò | Ví dụ mã |
|---|---|---|
| Source | Văn bản hoặc thỏa thuận gốc | SRC-PRIV-01 |
| Requirement | Nghĩa vụ đã được phân rã | REQ-ACCESS-03 |
| Control | Kiểm soát nội bộ | CTL-IAM-02 |
| Mapping link | Quan hệ giữa requirement và control | MAP-REQ-CTL-008 |
| Evidence | Bằng chứng hỗ trợ đánh giá | EVD-IAM-2026-Q4-01 |
| Assessment | Kết quả đánh giá coverage và hiệu lực | ASM-MAP-2026-01 |
| Gap/action | Khoảng trống và hành động xử lý | GAP-REG-004 |

### 8.2. Trường của một mapping link

Mỗi quan hệ requirement-control nên ghi:

- Requirement ID và Control ID.
- Loại quan hệ: direct, supporting, partial, inherited hoặc loại đã chuẩn hóa.
- Mục tiêu và phần nội dung được đáp ứng.
- Phạm vi bao phủ: pháp nhân, dịch vụ, hệ thống, dữ liệu, người dùng và môi trường.
- Mức coverage và lý do.
- Trạng thái thiết kế, triển khai và vận hành của control.
- Tham chiếu bằng chứng và kỳ đánh giá.
- Giới hạn, ngoại lệ và giả định.
- Người xác nhận, ngày đánh giá và lịch sử thay đổi.

### 8.3. Không gộp trạng thái thành một nhãn duy nhất

Một trường “compliant = yes” thường không đủ thông tin. Nên tách ít nhất:

1. Applicability của requirement.
2. Mapping status giữa requirement và control.
3. Coverage của control đối với requirement.
4. Design effectiveness.
5. Implementation status.
6. Operating effectiveness.
7. Evidence status và kết luận đánh giá.

Việc tách trạng thái giúp nhận diện trường hợp đã mapping nhưng control chưa triển khai, control đã triển khai nhưng chưa kiểm thử hoặc control vận hành tốt nhưng chỉ bao phủ một phần nghĩa vụ.

## 9. Đánh giá coverage và mức độ đáp ứng

Coverage cho biết control đáp ứng phần nào của requirement trong phạm vi đã xác định. Có thể dùng thang định tính sau:

| Mức | Nhãn | Ý nghĩa |
|---|---|---|
| 0 | None | Chưa có control phù hợp hoặc chưa xác định được control |
| 1 | Partial | Control chỉ đáp ứng một số thành phần hoặc một phần phạm vi |
| 2 | Substantial | Phần lớn yêu cầu được hỗ trợ nhưng còn khoảng trống cần xử lý |
| 3 | Full | Các thành phần và phạm vi áp dụng đã được bao phủ theo tiêu chí đã xác định |
| N/A | Not applicable | Requirement không áp dụng, có căn cứ và người xác nhận |
| TBD | To be determined | Chưa đủ thông tin để đánh giá |

Thang trên chỉ là ví dụ. “Full” không tự động đồng nghĩa “Compliant”; vẫn cần kiểm tra trạng thái vận hành, hiệu lực và bằng chứng. Tổ chức cũng cần định nghĩa cách đánh giá khi một requirement chứa nhiều thành phần.

### 9.1. Coverage theo thành phần

Giả sử requirement yêu cầu cấp quyền theo phê duyệt, rà soát định kỳ và thu hồi khi thay đổi vai trò. Control library hiện có:

- Quy trình cấp quyền được phê duyệt.
- Rà soát quyền hằng quý.
- Quy trình offboarding nhân viên nhưng chưa bao gồm nhà cung cấp.

Requirement chưa được bao phủ đầy đủ vì thu hồi quyền chỉ áp dụng cho một nhóm đối tượng. Crosswalk cần ghi partial coverage, chỉ rõ phần thiếu là quyền của nhà cung cấp và tạo gap để xử lý.

### 9.2. Coverage theo phạm vi

Một control có thể đáp ứng yêu cầu đối với hệ thống production nhưng chưa áp dụng cho development, tài khoản dịch vụ hoặc môi trường cloud. Cần kiểm tra phạm vi thực tế thay vì suy ra từ tên control.

### 9.3. Tránh tính điểm coverage cơ học

Nếu dùng điểm 0–3, phải định nghĩa ý nghĩa từng mức. Không nên lấy trung bình các điểm requirement để kết luận mức tuân thủ tổng thể nếu các nghĩa vụ có mức trọng yếu khác nhau hoặc có điều kiện bắt buộc. Một yêu cầu quan trọng chưa được đáp ứng không thể bị che khuất bởi nhiều yêu cầu ít trọng yếu đã hoàn thành.

## 10. Xác minh bằng chứng cho mapping

Mỗi liên kết quan trọng cần có bằng chứng phù hợp để hỗ trợ kết luận. Bằng chứng có thể gồm:

- Chính sách, quy trình và tiêu chuẩn cấu hình đã được phê duyệt.
- Danh mục tài sản, dữ liệu, tài khoản và nhà cung cấp.
- Cấu hình hệ thống, báo cáo độ bao phủ và log.
- Ticket cấp quyền, phê duyệt thay đổi và biên bản rà soát.
- Kết quả kiểm thử, diễn tập, đánh giá độc lập và khắc phục phát hiện.
- Hợp đồng, báo cáo assurance của nhà cung cấp và hồ sơ giám sát dịch vụ.
- Hồ sơ đào tạo, xác nhận trách nhiệm và kết quả đánh giá nhận thức.

Bằng chứng cần có nguồn, thời điểm, phạm vi, người xác nhận và khả năng truy xuất. Một tài liệu chính sách chứng minh yêu cầu đã được quy định, nhưng không chứng minh quy trình được thực hiện. Một báo cáo cấu hình chứng minh trạng thái tại thời điểm thu thập, nhưng có thể không chứng minh hoạt động liên tục trong cả kỳ.

### 10.1. Kiểm tra chất lượng bằng chứng

Đánh giá bằng chứng theo các câu hỏi:

1. Có liên quan trực tiếp đến requirement và control không?
2. Có bao phủ đúng hệ thống, pháp nhân, dữ liệu và thời kỳ không?
3. Nguồn có đáng tin cậy và được bảo vệ khỏi sửa đổi trái phép không?
4. Bằng chứng có đầy đủ, cập nhật và có thể truy xuất không?
5. Có người chịu trách nhiệm xác nhận không?
6. Có ngoại lệ hoặc khoảng trống nào chưa được phản ánh không?

Nếu thiếu bằng chứng, trạng thái nên là chưa xác minh hoặc cần bổ sung. Không được coi thiếu bằng chứng là bằng chứng rằng control không tồn tại; đồng thời cũng không được coi nó là bằng chứng control hoạt động tốt.

## 11. Phát hiện và quản lý compliance gap

Compliance gap là khoảng cách giữa yêu cầu áp dụng và trạng thái kiểm soát hoặc bằng chứng thực tế. Gap có thể xuất hiện ở nhiều lớp:

| Loại gap | Ví dụ | Hướng xử lý |
|---|---|---|
| Applicability gap | Chưa xác định nghĩa vụ có áp dụng cho dịch vụ mới hay không | Xác minh phạm vi với pháp chế/tuân thủ và chủ sở hữu dịch vụ |
| Requirement gap | Chưa phân rã điều khoản thành các nghĩa vụ có thể đánh giá | Làm rõ requirement statement và tham chiếu nguồn |
| Mapping gap | Chưa liên kết requirement với control phù hợp | Phân tích mục tiêu và tạo mapping link |
| Design gap | Control hiện có không xử lý đầy đủ nội dung yêu cầu | Thiết kế lại hoặc bổ sung control |
| Implementation gap | Control được thiết kế nhưng chưa triển khai | Lập treatment action và kế hoạch triển khai |
| Operating gap | Control đã triển khai nhưng không được thực hiện đúng hoặc đều | Khắc phục quy trình, trách nhiệm và giám sát |
| Evidence gap | Chưa có bằng chứng đủ để xác minh | Xác định nguồn, chủ sở hữu và cách lưu bằng chứng |
| Scope gap | Một số hệ thống, đơn vị hoặc loại dữ liệu chưa được bao phủ | Mở rộng phạm vi và đánh giá lại |

Mỗi gap cần có mã, requirement liên quan, control liên quan, mức độ, ảnh hưởng, owner, hành động, thời hạn và tiêu chí đóng. Nếu gap tạo ra rủi ro vượt khẩu vị hoặc liên quan nghĩa vụ có thời hạn, cần chuyển cấp theo quy trình quản trị.

## 12. Quy trình xây dựng control crosswalk

### Bước 1. Xác định mục tiêu và phạm vi

Nêu rõ vì sao cần lập crosswalk: phục vụ đánh giá một nguồn quy định, chuẩn bị kiểm toán, đánh giá khách hàng, quản lý nhiều framework hay theo dõi chương trình tuân thủ. Xác định pháp nhân, dịch vụ, hệ thống, dữ liệu, đơn vị và kỳ đánh giá.

### Bước 2. Lập danh mục nguồn yêu cầu

Ghi nguồn, loại văn bản, phiên bản, ngày hiệu lực, chủ sở hữu, cơ sở áp dụng và trạng thái xác định applicability. Dùng bản nguồn được kiểm soát và giữ tham chiếu chính xác.

### Bước 3. Xác định applicability

Phân tích điều kiện áp dụng theo hoạt động, pháp nhân, khu vực, dữ liệu và quan hệ hợp đồng. Ghi căn cứ và người xác nhận. Đưa các nội dung chưa rõ vào danh sách chờ xác định.

### Bước 4. Phân rã requirement

Trích xuất điều khoản và tách thành các requirement statement có thể đánh giá. Giữ tham chiếu đến điều khoản gốc, không làm mất điều kiện, ngoại lệ hoặc thời hạn.

### Bước 5. Chuẩn hóa control library

Rà soát control nội bộ hiện có, loại bỏ mô tả trùng lặp, chuẩn hóa mã, mục tiêu, phạm vi, owner, tần suất và bằng chứng. Phân biệt control hiện tại với control đang dự kiến.

### Bước 6. Tạo mapping link

Liên kết từng requirement với control phù hợp. Ghi loại quan hệ, mục tiêu, phạm vi bao phủ, giới hạn và lý do. Nếu không có control, đánh dấu chưa mapping và mở gap.

### Bước 7. Đánh giá coverage và trạng thái

Đánh giá coverage theo từng thành phần và phạm vi. Kiểm tra riêng thiết kế, triển khai, vận hành và bằng chứng. Không dùng một nhãn duy nhất thay cho các trạng thái này.

### Bước 8. Xác minh với chủ sở hữu

Requirement owner, control owner, pháp chế, tuân thủ và chủ sở hữu nghiệp vụ xác nhận phần thuộc trách nhiệm của mình. Ghi nhận bất đồng, giả định và thông tin còn thiếu.

### Bước 9. Lập gap và kế hoạch xử lý

Ưu tiên gap theo nghĩa vụ, mức rủi ro, thời hạn, tác động và khả năng thực hiện. Giao owner, nguồn lực, thời hạn và tiêu chí nghiệm thu. Xem xét biện pháp tạm thời nếu cần.

### Bước 10. Phê duyệt và duy trì

Phê duyệt phạm vi, kết quả mapping, ngoại lệ và kế hoạch xử lý theo thẩm quyền. Đặt lịch rà soát và điều kiện cập nhật khi nguồn yêu cầu, control, dịch vụ hoặc phạm vi thay đổi.

\`\`\`mermaid
flowchart TD
    A[Xác định mục tiêu và phạm vi] --> B[Lập danh mục nguồn yêu cầu]
    B --> C[Xác định applicability]
    C --> D[Phân rã requirement]
    D --> E[Chuẩn hóa control library]
    E --> F[Tạo mapping link]
    F --> G[Đánh giá coverage và bằng chứng]
    G --> H[Xác minh với owner]
    H --> I[Lập gap và kế hoạch xử lý]
    I --> J[Phê duyệt và duy trì]
\`\`\`

## 13. Ví dụ thực tế: đối chiếu yêu cầu quản lý truy cập

### 13.1. Bối cảnh

Một doanh nghiệp cung cấp dịch vụ trực tuyến xử lý dữ liệu khách hàng và sử dụng nhà cung cấp để hỗ trợ hạ tầng. Tổ chức có các nguồn yêu cầu nội bộ, hợp đồng khách hàng và một framework an toàn thông tin được lựa chọn làm cơ sở tham chiếu. Các nguồn này đều có nội dung liên quan đến quản lý danh tính và quyền truy cập, nhưng cách diễn đạt và phạm vi không hoàn toàn giống nhau.

Để minh họa phương pháp, các requirement dưới đây được viết theo dạng tổng quát, không trích dẫn điều khoản pháp luật hoặc tiêu chuẩn cụ thể. Khi áp dụng thực tế, phải đối chiếu văn bản có hiệu lực và phạm vi áp dụng đã xác nhận.

### 13.2. Requirement được phân rã

| Requirement ID | Nguồn giả định | Requirement statement |
|---|---|---|
| REQ-ACC-01 | Chính sách nội bộ | Quyền truy cập phải được phê duyệt theo vai trò và nhu cầu công việc trước khi cấp |
| REQ-ACC-02 | Hợp đồng khách hàng | Truy cập vào dữ liệu khách hàng phải được giới hạn cho người được ủy quyền |
| REQ-ACC-03 | Framework tham chiếu | Tài khoản đặc quyền phải được quản lý và giám sát phù hợp |
| REQ-ACC-04 | Chính sách nội bộ | Quyền phải được rà soát định kỳ và khi thay đổi vai trò hoặc chấm dứt công việc |
| REQ-ACC-05 | Hợp đồng khách hàng | Truy cập từ nhà cung cấp phải được kiểm soát và có thể truy vết |

### 13.3. Control library

| Control ID | Control | Owner | Chức năng |
|---|---|---|---|
| CTL-IAM-01 | Cấp quyền theo vai trò sau khi có phê duyệt của chủ sở hữu | Nhóm IAM | Phòng ngừa |
| CTL-IAM-02 | Rà soát quyền định kỳ và khi có thay đổi nhân sự | Chủ sở hữu hệ thống | Phòng ngừa/khắc phục |
| CTL-PAM-03 | Quản lý tài khoản đặc quyền, MFA và cấp quyền đúng thời gian | Nhóm PAM | Phòng ngừa |
| CTL-LOG-04 | Ghi log và cảnh báo hoạt động truy cập đặc quyền | Nhóm giám sát an toàn thông tin | Phát hiện |
| CTL-TP-05 | Phê duyệt, giới hạn và thu hồi quyền truy cập của nhà cung cấp | Quản lý nhà cung cấp và IAM | Phòng ngừa/khắc phục |

### 13.4. Bảng crosswalk minh họa

| Requirement | Control liên kết | Quan hệ | Coverage ban đầu | Ghi chú |
|---|---|---|---|---|
| REQ-ACC-01 | CTL-IAM-01 | Direct | Substantial | Chưa xác nhận mọi ứng dụng đều dùng quy trình tập trung |
| REQ-ACC-02 | CTL-IAM-01, CTL-IAM-02 | Direct/Supporting | Partial | Cần kiểm tra quyền xuất dữ liệu và tài khoản dịch vụ |
| REQ-ACC-03 | CTL-PAM-03, CTL-LOG-04 | Direct/Supporting | Partial | Một số tài khoản khẩn cấp chưa nằm trong danh mục PAM |
| REQ-ACC-04 | CTL-IAM-02 | Direct | Partial | Chưa có bằng chứng rà soát ở tất cả hệ thống trong kỳ |
| REQ-ACC-05 | CTL-TP-05, CTL-LOG-04 | Direct/Supporting | Partial | Log từ một số phiên hỗ trợ chưa được gửi tập trung |

Bảng này cho thấy một control có thể liên kết với nhiều requirement và một requirement có thể cần nhiều control. Coverage được ghi là Partial hoặc Substantial để phản ánh khoảng trống cần xác minh; không nên kết luận tuân thủ chỉ từ việc đã có liên kết.

### 13.5. Gap và hành động

Các khoảng trống minh họa:

1. Danh mục tài khoản đặc quyền chưa bao gồm tài khoản khẩn cấp.
2. Một số ứng dụng chưa tham gia quy trình rà soát quyền tập trung.
3. Log của một số phiên hỗ trợ nhà cung cấp chưa được gửi vào hệ thống giám sát.
4. Chưa có bằng chứng đầy đủ cho kỳ rà soát quyền gần nhất.

Hành động có thể gồm mở rộng danh mục PAM, tích hợp ứng dụng, chuẩn hóa log, rà soát quyền theo phạm vi và kiểm tra mẫu. Mỗi gap cần có owner, thời hạn, tiêu chí đóng và bằng chứng. Risk owner đánh giá mức rủi ro còn lại trong thời gian chờ; nếu vượt khẩu vị, cần biện pháp tạm thời và phê duyệt phù hợp.

## 14. Mapping giữa nhiều framework và tránh nhân bản kiểm soát

Một tổ chức có thể cần đối chiếu nhiều nguồn yêu cầu. Thay vì tạo một bộ control riêng cho từng nguồn, có thể duy trì một control library nội bộ và liên kết nhiều requirement đến cùng control khi nội dung thực sự phù hợp.

Lợi ích của cách làm này:

- Giảm mô tả kiểm soát trùng lặp.
- Dùng chung bằng chứng khi phạm vi và kỳ đánh giá tương thích.
- Nhận diện một thay đổi control ảnh hưởng đến nhiều requirement.
- Tổng hợp gap và ưu tiên đầu tư theo mục tiêu chung.
- Duy trì lịch sử và trách nhiệm tại một nguồn dữ liệu chuẩn.

Tuy nhiên, không được ép các yêu cầu khác nhau vào cùng một control chỉ để giảm số lượng. Một yêu cầu có thể đòi hỏi thời hạn, phạm vi, phê duyệt hoặc bằng chứng riêng. Cần bổ sung control hoặc mapping link riêng nếu control hiện tại chưa đáp ứng đủ.

### 14.1. Khi nào có thể tái sử dụng bằng chứng?

Bằng chứng có thể được tái sử dụng nếu:

- Cùng hệ thống, pháp nhân, dữ liệu và phạm vi.
- Cùng kỳ đánh giá hoặc thời điểm bằng chứng phù hợp.
- Bằng chứng đáp ứng đúng nội dung của từng requirement.
- Nguồn, tính toàn vẹn và người xác nhận đáng tin cậy.
- Không có yêu cầu riêng về hình thức hoặc thời gian lưu trữ.

Ví dụ, một báo cáo rà soát quyền có thể hỗ trợ nhiều requirement liên quan đến quản lý truy cập nếu báo cáo bao phủ đúng đối tượng và thời kỳ. Nhưng báo cáo chỉ gồm nhân viên không thể chứng minh quyền của nhà cung cấp đã được rà soát.

## 15. Quản lý phiên bản, thời hạn và thay đổi nguồn yêu cầu

Regulatory mapping không phải hoạt động làm một lần rồi giữ nguyên. Nguồn yêu cầu có thể được sửa đổi, thay thế, hết hiệu lực hoặc áp dụng theo giai đoạn. Control và phạm vi kinh doanh cũng thay đổi.

Đối với mỗi source, nên lưu:

- Tên và loại nguồn.
- Cơ quan ban hành hoặc bên phát hành.
- Số hiệu, phiên bản hoặc ngày phát hành nếu có.
- Ngày có hiệu lực và thời điểm hết hiệu lực nếu xác định được.
- Phạm vi pháp nhân, dịch vụ, hoạt động hoặc dữ liệu.
- Chủ sở hữu theo dõi và nguồn tham chiếu chính thức.
- Ngày kiểm tra gần nhất và lịch sử thay đổi.

Khi nguồn thay đổi, cần xác định requirement nào bị ảnh hưởng, mapping link nào cần rà soát, control nào cần sửa và gap nào phát sinh. Không nên ghi đè nội dung cũ mà không giữ phiên bản, vì tổ chức cần giải thích cơ sở đánh giá ở từng thời kỳ.

### 15.1. Sự kiện kích hoạt rà soát

- Có văn bản mới, sửa đổi, thay thế hoặc hướng dẫn mới từ nguồn có thẩm quyền.
- Tổ chức mở dịch vụ, thị trường hoặc pháp nhân mới.
- Thay đổi vai trò xử lý dữ liệu hoặc quan hệ hợp đồng.
- Có thay đổi lớn về kiến trúc, nhà cung cấp hoặc luồng dữ liệu.
- Control được thiết kế lại, tạm dừng hoặc ngừng sử dụng.
- Kiểm toán, đánh giá độc lập hoặc sự cố phát hiện khoảng trống.
- Có thay đổi trong kết luận applicability hoặc cách diễn giải nghĩa vụ.

## 16. Vai trò và trách nhiệm

- **Legal/Compliance owner:** xác định nguồn, điều kiện áp dụng, diễn giải nghĩa vụ theo phạm vi chuyên môn và thông báo thay đổi.
- **Regulatory mapping owner:** duy trì phương pháp, cấu trúc dữ liệu, phiên bản và tính nhất quán của crosswalk.
- **Requirement owner:** xác nhận cách diễn giải và phạm vi của requirement thuộc lĩnh vực phụ trách.
- **Risk owner:** xem xét rủi ro phát sinh từ gap, quyết định xử lý trong thẩm quyền và theo dõi residual risk.
- **Control owner:** xác nhận mô tả, phạm vi, trạng thái vận hành và bằng chứng của control.
- **Chủ sở hữu nghiệp vụ/dữ liệu:** cung cấp thông tin về dịch vụ, dữ liệu, quy trình và tác động.
- **Nhóm an toàn thông tin:** tư vấn control, kiến trúc, mối đe dọa và bằng chứng kỹ thuật.
- **Internal audit hoặc chức năng bảo đảm độc lập:** đánh giá độc lập phương pháp, quy trình và bằng chứng theo phạm vi được giao.
- **Lãnh đạo có thẩm quyền:** phê duyệt nguồn lực, chấp nhận rủi ro và quyết định xử lý gap vượt ngưỡng.

Không nên giao toàn bộ trách nhiệm mapping cho một nhóm tuân thủ nếu nhóm đó không có đủ thông tin về hệ thống và hoạt động kiểm soát. Mapping cần sự xác nhận của người hiểu nguồn yêu cầu và người sở hữu control.

## 17. Mẫu dữ liệu control crosswalk

Ví dụ YAML dưới đây minh họa cách tách source, requirement, control và mapping link. Các giá trị là dữ liệu giả định phục vụ học tập, không phải kết luận về một quy định cụ thể.

\`\`\`yaml
sources:
  - source_id: SRC-INT-ACCESS-01
    title: Chính sách quản lý truy cập nội bộ
    source_type: Internal policy
    version: 2.0
    effective_date: 2026-01-01
    applicability_status: Applicable
    owner: Bộ phận quản trị rủi ro

requirements:
  - requirement_id: REQ-ACC-01
    source_id: SRC-INT-ACCESS-01
    reference: Section 4.2
    statement: >-
      Quyền truy cập phải được phê duyệt theo vai trò và nhu cầu công việc
      trước khi cấp; quyền không còn cần thiết phải được thu hồi.
    applicability: Applicable
    requirement_owner: Chủ sở hữu quy trình IAM

controls:
  - control_id: CTL-IAM-01
    title: Cấp quyền theo vai trò sau phê duyệt
    objective: Chỉ cấp quyền phù hợp cho danh tính được phê duyệt
    description: >-
      Nhóm IAM cấp quyền sau khi nhận phê duyệt của chủ sở hữu hệ thống;
      yêu cầu và kết quả cấp quyền được lưu trong hệ thống quản lý truy cập.
    control_owner: Nhóm IAM
    function: Preventive
    implementation_status: Operating
    scope:
      - Hệ thống production thuộc phạm vi
    evidence_sources:
      - Ticket cấp quyền
      - Log thay đổi quyền
      - Ma trận vai trò

mapping_links:
  - mapping_id: MAP-001
    requirement_id: REQ-ACC-01
    control_id: CTL-IAM-01
    relationship: Direct
    coverage: Partial
    coverage_rationale: >-
      Quy trình cấp quyền đã có nhưng cần xác minh phạm vi thu hồi quyền
      của tài khoản nhà cung cấp và tài khoản dịch vụ.
    design_assessment: Adequate
    implementation_status: Operating
    operating_effectiveness: Pending assessment
    evidence_refs:
      - EVD-IAM-REQUEST-2026-Q4
      - EVD-IAM-CHANGELOG-2026-Q4
    limitations:
      - Chưa có bằng chứng cho toàn bộ tài khoản dịch vụ
    assessed_by: Requirement owner và control owner
    assessed_date: 2026-12-03

gaps:
  - gap_id: GAP-ACC-01
    requirement_id: REQ-ACC-01
    mapping_id: MAP-001
    description: Chưa xác minh đầy đủ việc thu hồi quyền của tài khoản dịch vụ
    owner: Chủ sở hữu ứng dụng
    action: Lập danh mục và rà soát quyền tài khoản dịch vụ
    due_date: 2027-01-31
    status: Planned

review:
  next_review_date: 2027-03-31
  triggers:
    - Thay đổi chính sách
    - Thêm hệ thống production
    - Thay đổi control owner
    - Phát hiện kiểm toán hoặc sự cố liên quan
\`\`\`

Trong triển khai thực tế, cần dùng mã định danh duy nhất, tham chiếu bằng chứng có thể truy xuất và danh mục trạng thái đã chuẩn hóa. Ngày, phiên bản và kết luận trong ví dụ chỉ minh họa cấu trúc. Không sao chép thành kết luận tuân thủ nếu chưa được xác minh.

## 18. Báo cáo kết quả crosswalk

Báo cáo cho lãnh đạo nên phản ánh cả mức độ mapping và chất lượng kiểm soát. Một số chỉ số có thể theo dõi:

- Tổng số source và requirement trong phạm vi.
- Số requirement Applicable, Not applicable và Pending determination.
- Số requirement chưa có mapping link.
- Số requirement có coverage None, Partial, Substantial và Full.
- Số control chưa có owner hoặc chưa xác định phạm vi.
- Số mapping link thiếu bằng chứng hoặc quá hạn đánh giá.
- Số control gap theo mức độ và thời hạn.
- Số gap liên quan đến nghĩa vụ có thời hạn hoặc rủi ro vượt khẩu vị.
- Số mapping bị ảnh hưởng bởi thay đổi nguồn hoặc control.

Khi trình bày tỷ lệ, cần nêu rõ mẫu số và tiêu chí. Ví dụ, “95% requirement đã được mapping” không có nghĩa 95% yêu cầu đã được đáp ứng. Cần báo cáo riêng mapping status, coverage, implementation, operating effectiveness và evidence status.

### 18.1. Ví dụ bảng tổng hợp

| Chỉ số | Giá trị minh họa | Diễn giải |
|---|---:|---|
| Requirement trong phạm vi | 120 | Tổng sau khi xác định applicability |
| Đã có mapping link | 105 | Có ít nhất một control liên quan |
| Coverage Full | 62 | Cần tiếp tục xác minh hiệu lực và bằng chứng |
| Coverage Partial/Substantial | 43 | Có phần nội dung hoặc phạm vi còn thiếu |
| Chưa mapping | 15 | Cần phân tích control phù hợp |
| Gap đang mở | 28 | Có thể nhiều gap liên quan một requirement |
| Mapping thiếu bằng chứng | 19 | Chưa đủ cơ sở kết luận |

Các con số trên chỉ minh họa cách trình bày. Không cộng các nhóm nếu chúng không cùng đơn vị đếm; một requirement có thể có nhiều mapping link và một gap có thể ảnh hưởng nhiều requirement.

## 19. Sai lầm thường gặp khi lập control crosswalk

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Mapping theo tên điều khoản mà không phân rã | Bỏ sót thành phần nghĩa vụ | Tạo requirement statement có thể đánh giá và giữ tham chiếu gốc |
| Coi có mapping là đã tuân thủ | Tạo cảm giác đáp ứng giả | Đánh giá riêng coverage, triển khai, vận hành và bằng chứng |
| Coi framework và quy định có giá trị như nhau | Nhầm tính chất và cơ sở áp dụng | Ghi rõ loại nguồn, nghĩa vụ và cơ sở áp dụng |
| Dùng Not applicable khi chưa rõ | Che giấu nghĩa vụ chưa xác định | Dùng Pending determination và giao người xác minh |
| Ép một control đáp ứng toàn bộ requirement | Bỏ qua phần phạm vi hoặc hoạt động còn thiếu | Đánh giá coverage theo từng thành phần |
| Nhân bản control cho từng framework | Tăng gánh nặng và tạo mô tả mâu thuẫn | Duy trì control library chuẩn và mapping link nhiều – nhiều |
| Tái sử dụng bằng chứng không cùng phạm vi | Bằng chứng không hỗ trợ kết luận | Kiểm tra pháp nhân, hệ thống, thời kỳ và đối tượng |
| Không lưu phiên bản nguồn | Không giải thích được cơ sở mapping ở kỳ trước | Quản lý version, effective date và lịch sử thay đổi |
| Chỉ báo cáo tỷ lệ mapping | Lãnh đạo không thấy gap thực tế | Báo cáo thêm coverage, hiệu lực, bằng chứng và gap |
| Không có owner cho requirement hoặc control | Mapping không được xác nhận và cập nhật | Phân công requirement owner và control owner |
| Tính điểm coverage trung bình cơ học | Nghĩa vụ trọng yếu bị che khuất | Áp dụng quy tắc ưu tiên và chuyển cấp theo mức độ |

## 20. Bài tập thực hành

Một doanh nghiệp cung cấp nền tảng thương mại điện tử có các nguồn yêu cầu nội bộ, hợp đồng với khách hàng doanh nghiệp và yêu cầu từ một framework an toàn thông tin mà doanh nghiệp cam kết áp dụng. Các nguồn đều đề cập đến bảo vệ dữ liệu khách hàng, quản lý quyền truy cập và ghi nhận hoạt động truy cập.

Qua rà soát, doanh nghiệp có MFA cho nhân viên, quy trình cấp quyền theo ticket và hệ thống SIEM. Tuy nhiên, tài khoản dịch vụ chưa có danh mục đầy đủ; một số nhà cung cấp truy cập qua tài khoản dùng chung; log của một ứng dụng chưa được gửi về SIEM; biên bản rà soát quyền chỉ bao phủ nhóm nhân viên chính thức.

Hãy thực hiện các yêu cầu:

1. Xác định các source và phân biệt loại nguồn, cơ sở áp dụng.
2. Phân rã ít nhất bốn requirement statement có thể đánh giá.
3. Tạo control library với mã, mục tiêu, owner, phạm vi và bằng chứng.
4. Lập bảng mapping requirement-to-control, ghi rõ direct hoặc supporting.
5. Đánh giá coverage theo từng requirement và nêu căn cứ.
6. Xác định ít nhất bốn compliance gap.
7. Đề xuất owner, hành động, thời hạn và tiêu chí đóng cho mỗi gap.
8. Nêu cách xác minh applicability, bằng chứng và trạng thái đáp ứng trước khi báo cáo.

**Gợi ý phân tích:** Không nên coi ba nguồn yêu cầu có cùng tính chất. Cần xác định điều khoản hợp đồng và cam kết framework thực sự áp dụng cho dịch vụ, pháp nhân và kỳ đánh giá nào. Requirement có thể gồm phê duyệt quyền trước khi cấp, bảo vệ tài khoản đặc quyền, quản lý danh tính máy, ghi nhận hoạt động truy cập và rà soát quyền khi thay đổi vai trò. MFA và ticket có thể hỗ trợ nhưng chưa bao phủ tài khoản dùng chung hoặc tài khoản dịch vụ. SIEM không thể hỗ trợ phát hiện cho ứng dụng chưa gửi log. Các gap cần gồm danh mục tài khoản dịch vụ, danh tính riêng cho nhà cung cấp, tích hợp log và mở rộng phạm vi rà soát quyền. Sau khi hành động hoàn thành, kiểm tra phạm vi thực tế, log, cấu hình và hồ sơ rà soát; chỉ kết luận đáp ứng khi có bằng chứng phù hợp với từng requirement.

## 21. Checklist trước khi phê duyệt crosswalk

- [ ] Mục tiêu, pháp nhân, dịch vụ, hệ thống và kỳ đánh giá được xác định.
- [ ] Nguồn yêu cầu có phiên bản, ngày hiệu lực và chủ sở hữu.
- [ ] Applicability được xác định có căn cứ và người xác nhận.
- [ ] Requirement được phân rã, giữ tham chiếu đến điều khoản gốc.
- [ ] Control library có mã ổn định và mô tả có thể kiểm chứng.
- [ ] Mapping link nêu rõ mục đích, loại quan hệ và phạm vi.
- [ ] Coverage được đánh giá theo thành phần và đối tượng áp dụng.
- [ ] Design, implementation, operation và evidence được tách riêng.
- [ ] Bằng chứng có nguồn, thời điểm, phạm vi và người xác nhận.
- [ ] Gap có mức độ, owner, hành động, thời hạn và tiêu chí đóng.
- [ ] Các kết luận Not applicable có căn cứ, không dùng thay cho Pending.
- [ ] Phiên bản, lịch sử thay đổi và ngày rà soát được lưu.
- [ ] Báo cáo không đánh đồng tỷ lệ mapping với tỷ lệ tuân thủ.
- [ ] Requirement owner, control owner và người phê duyệt đã xác nhận.

## 22. Kết luận

Control crosswalk tạo mối liên hệ có cấu trúc giữa nguồn yêu cầu, requirement, mục tiêu kiểm soát, control và bằng chứng. Để mapping đáng tin cậy, tổ chức cần xác định đúng applicability, phân rã yêu cầu, duy trì control library chuẩn, ghi rõ loại quan hệ và đánh giá coverage theo phạm vi thực tế. Trạng thái mapping phải được tách khỏi thiết kế, triển khai, hiệu lực vận hành và kết luận tuân thủ. Khi gap được giao owner, có hành động và tiêu chí xác minh, crosswalk trở thành công cụ giúp quản lý nghĩa vụ, giảm trùng lặp, ưu tiên cải thiện và giải trình với lãnh đạo, khách hàng hoặc kiểm toán.
