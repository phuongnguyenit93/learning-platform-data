# Phân loại mức độ quan trọng

Một tổ chức có thể sử dụng hàng trăm bên thứ ba: nhà cung cấp đám mây, đơn vị xử lý thanh toán, nhà cung cấp phần mềm, dịch vụ lưu trữ, đơn vị vận hành trung tâm dữ liệu, tư vấn, nhà thầu bảo trì và đối tác xử lý dữ liệu. Mức độ ảnh hưởng nếu từng bên ngừng cung cấp dịch vụ, bị xâm phạm hoặc không thực hiện nghĩa vụ rất khác nhau. Nếu áp dụng cùng một mức kiểm tra cho tất cả, tổ chức có thể dành quá nhiều nguồn lực cho nhà cung cấp ít ảnh hưởng và bỏ sót những phụ thuộc có thể làm gián đoạn dịch vụ trọng yếu.

**Phân loại mức độ quan trọng của bên thứ ba (third-party criticality classification)** là quá trình xác định mức độ quan trọng của một nhà cung cấp, đối tác hoặc dịch vụ thuê ngoài đối với mục tiêu, hoạt động, dữ liệu và nghĩa vụ của tổ chức. Kết quả phân loại giúp xác định mức thẩm định trước hợp tác, yêu cầu hợp đồng, kiểm soát an toàn thông tin, tần suất giám sát, mức độ bảo đảm và kế hoạch thoát khỏi quan hệ.

Trong module SECURITY_GOVERNANCE_RISK, phân loại mức độ quan trọng là đầu vào cho quản trị rủi ro bên thứ ba. Tổ chức cần xem xét dịch vụ thực tế, dữ liệu và quyền truy cập, tác động khi gián đoạn, khả năng thay thế, phụ thuộc và nghĩa vụ liên quan. Kết quả cần có căn cứ, owner, thời điểm rà soát và liên kết với đánh giá rủi ro của bên thứ ba.

## 1. Mức độ quan trọng của bên thứ ba là gì?

Mức độ quan trọng (criticality) mô tả mức độ mà tổ chức phụ thuộc vào một bên thứ ba hoặc dịch vụ của bên đó để duy trì mục tiêu và hoạt động. Một bên thứ ba có mức độ quan trọng cao thường có một hoặc nhiều đặc điểm:

- Cung cấp dịch vụ thiết yếu hoặc hỗ trợ quy trình kinh doanh trọng yếu.
- Xử lý, lưu trữ hoặc truyền dữ liệu nhạy cảm, dữ liệu cá nhân hoặc thông tin mật.
- Có quyền truy cập đặc quyền, kết nối sâu hoặc khả năng thay đổi hệ thống của tổ chức.
- Khi ngừng hoạt động có thể gây gián đoạn lớn, tổn thất đáng kể hoặc ảnh hưởng đến khách hàng.
- Khó thay thế, thời gian chuyển đổi dài hoặc thiếu phương án dự phòng khả thi.
- Tạo ra phụ thuộc tập trung hoặc ảnh hưởng đồng thời đến nhiều đơn vị.
- Có vai trò trong việc đáp ứng nghĩa vụ pháp lý, quy định, giấy phép hoặc cam kết hợp đồng.

Criticality không chỉ phản ánh quy mô nhà cung cấp hoặc giá trị hợp đồng. Một nhà cung cấp nhỏ có thể rất quan trọng nếu vận hành một thành phần duy nhất mà dịch vụ trọng yếu phụ thuộc vào. Ngược lại, một hợp đồng có giá trị lớn chưa chắc có mức criticality cao nếu dịch vụ dễ thay thế và không tiếp cận dữ liệu hoặc hệ thống quan trọng.

## 2. Phân biệt criticality với mức rủi ro bên thứ ba

Criticality và risk rating có liên quan nhưng trả lời hai câu hỏi khác nhau.

- **Criticality:** Nếu quan hệ hoặc dịch vụ này bị gián đoạn, bị xâm phạm hoặc không còn sẵn có, tổ chức sẽ bị ảnh hưởng nghiêm trọng đến mức nào và phụ thuộc ra sao?
- **Third-party risk:** Với bối cảnh, mối đe dọa, điểm yếu và kiểm soát hiện tại, khả năng xảy ra và tác động của một kịch bản rủi ro là bao nhiêu?

Một bên thứ ba có criticality cao không đồng nghĩa chắc chắn có risk rating cao. Nhà cung cấp dịch vụ thiết yếu có thể có kiểm soát trưởng thành và bằng chứng tốt, làm residual risk ở mức chấp nhận được. Ngược lại, một nhà cung cấp criticality trung bình vẫn có thể có rủi ro cao nếu có lỗ hổng nghiêm trọng, kiểm soát yếu hoặc dấu hiệu sự cố.

| Khái niệm | Trọng tâm | Câu hỏi điển hình |
|---|---|---|
| Criticality | Mức độ quan trọng và phụ thuộc của tổ chức | Dịch vụ này có thể thay thế không? Nếu dừng, hoạt động nào bị ảnh hưởng? |
| Inherent third-party risk | Rủi ro trước khi tính hiệu lực kiểm soát | Những kịch bản nào có thể xảy ra nếu chưa xét kiểm soát? |
| Residual third-party risk | Rủi ro còn lại sau khi xem xét kiểm soát thực tế | Kiểm soát của tổ chức và nhà cung cấp giảm rủi ro đến mức nào? |
| Supplier performance | Khả năng thực hiện nghĩa vụ và chất lượng dịch vụ | Nhà cung cấp có đáp ứng SLA, chất lượng và cam kết không? |
| Financial viability | Khả năng tài chính duy trì hoạt động | Nhà cung cấp có đủ năng lực tài chính để tiếp tục cung cấp dịch vụ không? |

Không nên dùng một nhãn “High” duy nhất cho tất cả các khái niệm. Cần đặt tên rõ ràng như Criticality Tier, Inherent Risk Rating và Residual Risk Rating để tránh nhầm lẫn trong báo cáo.

## 3. Phân loại theo dịch vụ và quan hệ cụ thể

Một nhà cung cấp có thể cung cấp nhiều dịch vụ với mức độ quan trọng khác nhau. Ví dụ, cùng một công ty có thể cung cấp nền tảng lưu trữ hồ sơ khách hàng và dịch vụ in tài liệu nội bộ. Không nên tự động gán cùng một tier cho mọi dịch vụ chỉ vì chúng có cùng pháp nhân.

Nên xác định đối tượng phân loại theo quan hệ dịch vụ:

- **Third-party entity:** pháp nhân hoặc tổ chức cung cấp.
- **Service/product:** dịch vụ hoặc sản phẩm cụ thể được sử dụng.
- **Business relationship:** quan hệ hợp tác, hợp đồng hoặc phạm vi thuê ngoài.
- **Data processing activity:** hoạt động xử lý dữ liệu do bên thứ ba thực hiện.
- **Subcontractor/fourth party:** nhà thầu phụ hoặc bên tiếp theo tham gia cung cấp dịch vụ.

Một hồ sơ có thể có một tier cho từng dịch vụ và một mức tổng hợp cho nhà cung cấp. Khi cần mức tổng hợp, có thể lấy tier cao nhất trong các dịch vụ đang hoạt động hoặc dùng quy tắc tổng hợp đã được phê duyệt. Phải giữ liên kết đến từng dịch vụ để không che khuất khác biệt về phạm vi.

## 4. Mục tiêu của việc phân loại

Phân loại mức độ quan trọng giúp tổ chức:

1. Ưu tiên nguồn lực thẩm định cho các quan hệ có tác động lớn.
2. Xác định yêu cầu bảo mật, quyền riêng tư, khả dụng và phục hồi phù hợp.
3. Thiết lập mức độ kiểm tra trước khi ký hợp đồng hoặc cho phép truy cập.
4. Xác định điều khoản hợp đồng, quyền kiểm tra, thông báo sự cố và nghĩa vụ hỗ trợ.
5. Quyết định tần suất giám sát, đánh giá lại và yêu cầu bằng chứng.
6. Xác định phụ thuộc tập trung và rủi ro lan truyền giữa các đơn vị.
7. Lập kế hoạch liên tục hoạt động, phương án thay thế và chấm dứt quan hệ.
8. Cung cấp góc nhìn nhất quán cho risk owner, procurement, legal, compliance, security và ban điều hành.

Phân loại là một cơ chế định hướng mức độ quản trị. Nó không thay thế thẩm định an toàn thông tin, đánh giá quyền riêng tư, rà soát pháp lý, đánh giá tài chính hoặc quyết định chấp nhận rủi ro khi các hoạt động đó cần thiết.

## 5. Các tiêu chí đánh giá mức độ quan trọng

Tổ chức nên chọn tiêu chí phản ánh cách bên thứ ba có thể ảnh hưởng đến mục tiêu. Các tiêu chí dưới đây là nhóm tham khảo; trọng số và ngưỡng cần điều chỉnh theo ngành, quy mô, nghĩa vụ và khẩu vị rủi ro.

### Tác động đến hoạt động và dịch vụ

- Dịch vụ có hỗ trợ quy trình trọng yếu hoặc hoạt động thiết yếu không?
- Nếu dịch vụ ngừng, thời gian gián đoạn có thể chịu đựng là bao lâu?
- Có ảnh hưởng đến doanh thu, giao dịch, khách hàng hoặc khả năng cung cấp dịch vụ không?
- Có thể vận hành thủ công hoặc dùng phương án thay thế không?
- Mức độ ảnh hưởng có lan sang nhiều BU hoặc hệ thống không?

### Mức độ nhạy cảm của dữ liệu

- Bên thứ ba có xử lý dữ liệu cá nhân, dữ liệu tài chính, thông tin xác thực hoặc dữ liệu mật không?
- Khối lượng, số lượng chủ thể dữ liệu và phạm vi xử lý là bao nhiêu?
- Dữ liệu có được lưu trữ, truy cập, truyền hoặc sao chép ở đâu?
- Bên thứ ba có thể truy cập dữ liệu trực tiếp hay chỉ xử lý dữ liệu đã giảm định danh?
- Hậu quả nếu dữ liệu bị lộ, sửa đổi, mất hoặc không thể truy cập là gì?

### Quyền truy cập và kết nối

- Bên thứ ba có quyền quản trị, truy cập từ xa hoặc tài khoản đặc quyền không?
- Có kết nối trực tiếp vào mạng, API, hệ thống sản xuất hoặc môi trường đám mây không?
- Có thể triển khai mã, thay đổi cấu hình hoặc truy cập hệ thống khác không?
- Có sử dụng danh tính, khóa, chứng thư hoặc tài khoản dịch vụ của tổ chức không?

### Khả năng thay thế và thời gian chuyển đổi

- Có nhà cung cấp thay thế phù hợp không?
- Thời gian chuyển đổi, di chuyển dữ liệu và kiểm thử là bao lâu?
- Có phụ thuộc công nghệ độc quyền hoặc định dạng dữ liệu khó chuyển không?
- Có thể tiếp tục vận hành nếu nhà cung cấp chấm dứt dịch vụ không?

### Mức độ phụ thuộc và tập trung

- Có bao nhiêu dịch vụ hoặc BU phụ thuộc vào nhà cung cấp?
- Nhà cung cấp có dùng nhà thầu phụ quan trọng hoặc một nền tảng dùng chung không?
- Có điểm lỗi đơn (single point of failure) không?
- Nhiều nhà cung cấp có cùng phụ thuộc một hạ tầng hoặc nhà thầu phụ không?

### Nghĩa vụ pháp lý, quy định và hợp đồng

- Dịch vụ có liên quan đến dữ liệu hoặc hoạt động chịu yêu cầu pháp lý đặc thù không?
- Tổ chức có nghĩa vụ thông báo, lưu trữ, kiểm toán hoặc bảo đảm liên tục hoạt động không?
- Có cam kết với khách hàng, đối tác, cơ quan quản lý hoặc điều kiện giấy phép không?
- Nhà cung cấp có thực hiện chức năng được ủy quyền hoặc hoạt động thay mặt tổ chức không?

### Địa lý và khả năng phục hồi

- Dịch vụ hoặc dữ liệu được đặt tại khu vực nào?
- Có phụ thuộc vào một địa điểm, vùng đám mây hoặc tuyến kết nối không?
- Nhà cung cấp có phương án dự phòng, phục hồi thảm họa và năng lực ứng phó không?
- Có rủi ro địa chính trị, thiên tai hoặc gián đoạn hạ tầng liên quan không?

## 6. Xây dựng thang điểm và trọng số

Một cách tiếp cận có thể là chấm từng tiêu chí theo thang 0–4, sau đó quy đổi theo trọng số. Cách này hỗ trợ so sánh và giải thích, nhưng điểm số chỉ có ý nghĩa khi định nghĩa rõ và được hiệu chỉnh bằng dữ liệu thực tế.

### Thang điểm tham khảo

| Điểm | Mức độ | Diễn giải tổng quát |
|---:|---|---|
| 0 | Không đáng kể/không áp dụng | Không có phụ thuộc hoặc ảnh hưởng đáng kể trong phạm vi quan hệ |
| 1 | Thấp | Ảnh hưởng giới hạn, dễ thay thế, dữ liệu và quyền truy cập hạn chế |
| 2 | Trung bình | Ảnh hưởng có thể quản lý, có phương án thay thế nhưng cần thời gian hoặc nguồn lực |
| 3 | Cao | Ảnh hưởng đáng kể, phụ thuộc rõ ràng, dữ liệu nhạy cảm hoặc chuyển đổi phức tạp |
| 4 | Rất cao/nghiêm trọng | Dịch vụ thiết yếu, tác động diện rộng, khó thay thế hoặc có hậu quả nghiêm trọng |

### Ví dụ trọng số

| Tiêu chí | Trọng số minh họa |
|---|---:|
| Tác động đến hoạt động và dịch vụ | 25% |
| Dữ liệu và quyền riêng tư | 20% |
| Quyền truy cập và kết nối | 15% |
| Khả năng thay thế và thời gian chuyển đổi | 15% |
| Phụ thuộc và tập trung | 10% |
| Nghĩa vụ pháp lý/quy định/hợp đồng | 10% |
| Địa lý và khả năng phục hồi | 5% |
| **Tổng** | **100%** |

Điểm tổng có thể tính theo công thức:

\[
Criticality\ Score = \sum_{i=1}^{n} w_i \times \frac{s_i}{4} \times 100
\]

Trong đó `w_i` là trọng số dạng số thập phân của tiêu chí `i`, `s_i` là điểm từ 0 đến 4. Kết quả nằm trong khoảng 0–100 nếu tổng trọng số bằng 1.

Ví dụ, một dịch vụ có điểm lần lượt là 4, 3, 4, 3, 4, 2 và 3 theo thứ tự tiêu chí trên:

\[
\begin{aligned}
Score ={}& 0,25\times\frac{4}{4}\times100 + 0,20\times\frac{3}{4}\times100 \\
&+ 0,15\times\frac{4}{4}\times100 + 0,15\times\frac{3}{4}\times100 \\
&+ 0,10\times\frac{4}{4}\times100 + 0,10\times\frac{2}{4}\times100 \\
&+ 0,05\times\frac{3}{4}\times100 = 83,75
\end{aligned}
\]

Kết quả 83,75 là điểm criticality minh họa. Nó không phải xác suất sự cố hoặc điểm residual risk.

### Ngưỡng phân loại tham khảo

| Điểm | Tier | Mức độ quan trọng |
|---:|---|---|
| 75–100 | Tier 1 | Critical – trọng yếu |
| 55–74,99 | Tier 2 | High – cao |
| 30–54,99 | Tier 3 | Medium – trung bình |
| 0–29,99 | Tier 4 | Low – thấp |

Các trọng số và ngưỡng trên chỉ là ví dụ để xây dựng phương pháp. Tổ chức cần hiệu chỉnh dựa trên bối cảnh, kết quả đánh giá, mức chịu đựng gián đoạn và yêu cầu áp dụng. Không có một bộ trọng số hoặc ngưỡng điểm chung bắt buộc cho mọi tổ chức.

## 7. Quy tắc nâng tier bắt buộc (override)

Chấm điểm có thể che khuất một tiêu chí rất nghiêm trọng nếu các tiêu chí khác thấp. Vì vậy, nên xác định một số điều kiện bắt buộc nâng tier hoặc chuyển đánh giá chuyên sâu, bất kể điểm tổng.

Ví dụ trigger cần xem xét nâng lên Tier 1 hoặc Tier 2:

- Bên thứ ba vận hành dịch vụ thiết yếu hoặc thành phần không có phương án thay thế khả thi.
- Có quyền truy cập đặc quyền vào môi trường sản xuất hoặc hệ thống trọng yếu.
- Xử lý dữ liệu cá nhân nhạy cảm, dữ liệu tài chính hoặc thông tin mật với phạm vi lớn.
- Có khả năng ảnh hưởng đến nhiều BU hoặc nhiều dịch vụ trọng yếu cùng lúc.
- Là nhà cung cấp duy nhất hoặc tạo phụ thuộc tập trung đáng kể.
- Có vai trò thực hiện chức năng quan trọng theo nghĩa vụ pháp lý hoặc quy định áp dụng.
- Sự cố tại nhà cung cấp có thể làm tổ chức không đáp ứng yêu cầu phục hồi hoặc nghĩa vụ với khách hàng.

Quy tắc override cần nêu rõ trigger, tier tối thiểu, người xác nhận và bằng chứng. Nếu đánh giá chuyên môn kết luận không cần nâng tier, phải ghi lý do và người phê duyệt ngoại lệ của quy tắc.

## 8. Các tier và yêu cầu quản trị tương ứng

Kết quả phân loại cần dẫn đến các yêu cầu quản trị cụ thể. Nếu tier chỉ là nhãn báo cáo mà không thay đổi mức thẩm định hoặc giám sát, nó ít giá trị.

| Tier | Đặc điểm | Mức quản trị gợi ý |
|---|---|---|
| Tier 1 – Critical | Dịch vụ thiết yếu, dữ liệu rất nhạy cảm, quyền truy cập sâu, khó thay thế hoặc ảnh hưởng diện rộng | Thẩm định chuyên sâu trước hợp tác; đánh giá security/privacy/legal; rà soát hợp đồng chi tiết; quyền kiểm tra/bảo đảm; giám sát liên tục hoặc theo quý; kiểm thử phục hồi và exit plan; báo cáo cấp điều hành |
| Tier 2 – High | Dịch vụ quan trọng, xử lý dữ liệu nhạy cảm hoặc có kết nối đáng kể; có thể thay thế nhưng mất thời gian | Thẩm định đầy đủ; kiểm tra kiểm soát trọng yếu; điều khoản bảo mật, sự cố, phụ thuộc và chấm dứt; rà soát định kỳ ít nhất theo chu kỳ tổ chức xác định; theo dõi action và KRI |
| Tier 3 – Medium | Dịch vụ hỗ trợ hoạt động nhưng tác động giới hạn hơn, có phương án thay thế khả thi | Thẩm định tiêu chuẩn theo rủi ro; xác minh kiểm soát phù hợp; điều khoản bảo mật cơ bản; rà soát định kỳ hoặc khi có thay đổi trọng yếu |
| Tier 4 – Low | Dịch vụ ít ảnh hưởng, không xử lý dữ liệu nhạy cảm và không có quyền truy cập đáng kể | Kiểm tra tối thiểu về pháp nhân, hợp đồng, bảo mật cơ bản và xung đột lợi ích; rà soát theo sự kiện hoặc chu kỳ phù hợp |

Tần suất cụ thể cần được quy định trong chính sách và điều chỉnh theo thay đổi, sự cố, kết quả giám sát hoặc yêu cầu pháp lý. Bảng trên là mô hình tham khảo, không thay thế nghĩa vụ bắt buộc hoặc quy định ngành.

## 9. Quy trình phân loại mức độ quan trọng

Một quy trình có thể triển khai theo tám bước:

### Bước 1: Xác định quan hệ và dịch vụ

Ghi nhận pháp nhân, dịch vụ/sản phẩm, đơn vị sử dụng, phạm vi hợp đồng, thời hạn và nhà thầu phụ đã biết. Phân loại ở cấp dịch vụ khi một nhà cung cấp cung cấp nhiều dịch vụ có tính chất khác nhau.

### Bước 2: Thu thập thông tin từ đơn vị nghiệp vụ

Xác định mục tiêu được hỗ trợ, mức độ trọng yếu của dịch vụ, tác động nếu gián đoạn, thời gian chịu đựng và phương án thay thế. Yêu cầu business owner xác nhận thông tin.

### Bước 3: Xác định dữ liệu và quyền truy cập

Làm rõ loại dữ liệu, khối lượng, vị trí xử lý, quyền truy cập, kết nối hệ thống, tài khoản đặc quyền và hoạt động xử lý thay mặt tổ chức.

### Bước 4: Đánh giá phụ thuộc và khả năng thay thế

Xem xét nhà thầu phụ, nền tảng dùng chung, mức tập trung, thời gian di chuyển dữ liệu, khả năng chuyển nhà cung cấp và kế hoạch liên tục hoạt động.

### Bước 5: Chấm điểm và áp dụng override

Chấm từng tiêu chí theo thang đã phê duyệt, tính điểm tổng nếu sử dụng mô hình định lượng và kiểm tra trigger nâng tier. Ghi căn cứ và mức độ tin cậy.

### Bước 6: Rà soát liên chức năng

Procurement, business owner, Information Security, Privacy, Legal, Compliance, IT/Architecture và Risk/GRC tham gia theo mức độ liên quan. Bất đồng về tier cần được ghi nhận và giải quyết theo thẩm quyền.

### Bước 7: Phê duyệt và đăng ký

Người có thẩm quyền xác nhận tier, lý do, phạm vi, yêu cầu quản trị và ngày đánh giá lại. Lưu kết quả vào danh mục bên thứ ba và liên kết risk register.

### Bước 8: Rà soát lại theo lịch và sự kiện

Đánh giá lại khi dịch vụ, dữ liệu, quyền truy cập, nhà thầu phụ, cấu trúc tổ chức hoặc mức phụ thuộc thay đổi; đồng thời rà soát theo chu kỳ đã quy định.

```mermaid
flowchart TD
    A[Đăng ký nhà cung cấp và dịch vụ] --> B[Thu thập thông tin nghiệp vụ]
    B --> C[Xác định dữ liệu, quyền truy cập và kết nối]
    C --> D[Đánh giá phụ thuộc và khả năng thay thế]
    D --> E[Chấm điểm criticality]
    E --> F[Kiểm tra trigger nâng tier]
    F --> G[Rà soát liên chức năng]
    G --> H[Phê duyệt và ghi danh mục]
    H --> I[Áp dụng mức thẩm định/giám sát theo tier]
    I --> J[Rà soát định kỳ hoặc khi có thay đổi]
    J --> E
```

## 10. Thời điểm phân loại và tái phân loại

Phân loại nên được thực hiện đủ sớm để ảnh hưởng đến quyết định lựa chọn và thiết kế quan hệ, thay vì chờ đến khi hợp đồng đã ký và dữ liệu đã được chuyển giao.

### Trước khi hợp tác

Thực hiện phân loại sơ bộ trong giai đoạn intake/procurement để xác định mức thẩm định cần thiết. Nếu chưa có đủ thông tin, có thể dùng tier tạm thời bảo thủ và yêu cầu bổ sung trước khi cấp quyền hoặc đưa dịch vụ vào vận hành.

### Trước khi đưa vào sử dụng

Xác nhận lại tier dựa trên kiến trúc, luồng dữ liệu, quyền truy cập, hợp đồng cuối cùng và nhà thầu phụ thực tế. Nếu phạm vi thay đổi so với đề xuất ban đầu, cần đánh giá lại.

### Trong thời gian hợp tác

Rà soát theo lịch và theo sự kiện. Các trigger thường gặp:

- Bên thứ ba bắt đầu xử lý loại dữ liệu nhạy cảm hơn hoặc khối lượng lớn hơn.
- Dịch vụ được dùng bởi thêm BU hoặc trở thành phụ thuộc cho quy trình trọng yếu.
- Bên thứ ba được cấp quyền truy cập mới hoặc kết nối sâu hơn.
- Thay đổi nhà thầu phụ, địa điểm xử lý hoặc kiến trúc dịch vụ.
- Có sự cố, vi phạm, phát hiện kiểm toán hoặc suy giảm hiệu suất đáng kể.
- Nhà cung cấp thay đổi quyền sở hữu, tình hình tài chính hoặc năng lực vận hành.
- Có thay đổi pháp lý, quy định hoặc hợp đồng làm tăng nghĩa vụ.

### Khi chấm dứt quan hệ

Xác nhận dịch vụ đã ngừng, quyền truy cập bị thu hồi, dữ liệu được trả lại hoặc xóa theo thỏa thuận, tài sản và thông tin xác thực được xử lý, và phụ thuộc đã được chuyển giao. Tier lịch sử cần được lưu để truy vết, nhưng trạng thái quan hệ chuyển sang inactive/terminated.

## 11. Phân loại nhà thầu phụ và fourth party

Rủi ro không dừng ở nhà cung cấp ký hợp đồng trực tiếp. Bên thứ ba có thể sử dụng nhà thầu phụ, nền tảng hoặc nhà cung cấp hạ tầng khác để thực hiện dịch vụ. Đây là chuỗi cung ứng bên thứ ba (third-party/fourth-party chain).

Khi đánh giá, cần hỏi:

- Nhà cung cấp sử dụng những nhà thầu phụ nào cho dịch vụ trong phạm vi?
- Nhà thầu phụ có xử lý dữ liệu, lưu trữ hoặc truy cập hệ thống không?
- Có thể thay đổi nhà thầu phụ mà không thông báo hoặc không cần chấp thuận không?
- Có quyền kiểm tra hoặc nhận bằng chứng về kiểm soát của nhà thầu phụ không?
- Sự cố tại nhà thầu phụ có thể ảnh hưởng đến dịch vụ chính như thế nào?
- Có phụ thuộc tập trung vào một nền tảng hoặc hạ tầng ở cấp sâu hơn không?

Không nhất thiết phải phân loại mọi nhà cung cấp ở mọi tầng với cùng mức chi tiết. Mức độ thẩm định cần tương xứng với khả năng ảnh hưởng đến dịch vụ và dữ liệu của tổ chức. Với Tier 1 và Tier 2, cần có khả năng nhận diện và giám sát các nhà thầu phụ trọng yếu, cũng như quyền yêu cầu thông báo khi có thay đổi quan trọng.

## 12. Liên kết tier với thẩm định trước hợp tác

Tier xác định mức độ sâu của due diligence. Tùy chính sách, các nhóm nội dung có thể gồm:

| Nội dung thẩm định | Tier 1 – Critical | Tier 2 – High | Tier 3 – Medium | Tier 4 – Low |
|---|---|---|---|---|
| Xác minh pháp nhân và chủ sở hữu | Đầy đủ, xác minh sâu | Đầy đủ | Cơ bản | Cơ bản |
| An toàn thông tin | Đánh giá chuyên sâu, bằng chứng kiểm soát và kiểm thử phù hợp | Đánh giá đầy đủ các kiểm soát trọng yếu | Bảng hỏi và bằng chứng theo phạm vi | Kiểm tra tối thiểu phù hợp |
| Quyền riêng tư/dữ liệu | Đánh giá chi tiết vai trò xử lý, luồng dữ liệu, vị trí và biện pháp | Đánh giá khi có dữ liệu cá nhân/nhạy cảm | Theo phạm vi dữ liệu | Chỉ khi có xử lý dữ liệu liên quan |
| Liên tục hoạt động/DR | Đánh giá BCP/DR, kết quả kiểm thử và phụ thuộc | Đánh giá kế hoạch và bằng chứng phù hợp | Xem xét năng lực phục hồi cơ bản | Theo mức phụ thuộc |
| Nhà thầu phụ | Lập bản đồ và đánh giá các bên trọng yếu | Xác định nhà thầu phụ liên quan | Xác định nếu có xử lý dữ liệu/truy cập | Theo sự liên quan |
| Tài chính và vận hành | Đánh giá khả năng duy trì dịch vụ và phụ thuộc | Đánh giá phù hợp | Kiểm tra cơ bản | Theo nhu cầu |
| Pháp lý/hợp đồng | Rà soát điều khoản chi tiết và quyền kiểm tra | Rà soát điều khoản trọng yếu | Điều khoản chuẩn phù hợp | Điều khoản cơ bản |

Việc thẩm định cần dựa trên bằng chứng tương xứng. Một chứng chỉ hoặc báo cáo bảo đảm có thể hỗ trợ đánh giá nhưng không tự động chứng minh mọi hệ thống, địa điểm, dịch vụ và nhà thầu phụ trong phạm vi đều được bao phủ.

## 13. Liên kết tier với hợp đồng và kiểm soát

Mức độ quan trọng nên ảnh hưởng đến nội dung hợp đồng và yêu cầu kiểm soát. Tùy dịch vụ, hợp đồng có thể cần quy định:

- Phạm vi dịch vụ, mức SLA và mục tiêu khả dụng/phục hồi.
- Yêu cầu bảo mật, mã hóa, quản lý danh tính và phân tách dữ liệu.
- Quyền truy cập, hỗ trợ từ xa và quản lý tài khoản đặc quyền.
- Thông báo sự cố, phối hợp điều tra và bảo toàn bằng chứng.
- Thông báo thay đổi nhà thầu phụ, địa điểm hoặc kiến trúc quan trọng.
- Quyền kiểm tra, nhận báo cáo bảo đảm và khắc phục phát hiện.
- Nghĩa vụ lưu trữ, trả lại, xóa dữ liệu và xác nhận khi chấm dứt.
- Hỗ trợ liên tục hoạt động, phục hồi và kế hoạch thoát.
- Quyền chấm dứt hoặc biện pháp khi nhà cung cấp không đáp ứng yêu cầu.

Tier không tự tạo ra điều khoản pháp lý. Legal/Procurement cần chuyển yêu cầu quản trị thành điều khoản hợp đồng phù hợp với loại quan hệ và luật áp dụng.

## 14. Liên kết tier với giám sát trong vòng đời

Sau khi bắt đầu sử dụng dịch vụ, tổ chức cần duy trì giám sát theo tier và theo mức rủi ro thực tế.

| Hoạt động giám sát | Tier 1 | Tier 2 | Tier 3 | Tier 4 |
|---|---|---|---|---|
| Rà soát hồ sơ rủi ro | Liên tục theo trigger và định kỳ thường xuyên | Định kỳ theo chính sách | Định kỳ phù hợp | Theo sự kiện hoặc chu kỳ dài hơn |
| Đánh giá an toàn thông tin | Bằng chứng chuyên sâu, kiểm tra theo kế hoạch | Rà soát kiểm soát trọng yếu | Rà soát tiêu chuẩn | Khi có thay đổi hoặc tín hiệu rủi ro |
| Theo dõi sự cố và SLA | Theo dõi sát, chuyển cấp nhanh | Theo dõi định kỳ và sự kiện | Theo báo cáo dịch vụ | Theo hợp đồng và sự kiện |
| Rà soát nhà thầu phụ | Theo dõi thay đổi và phụ thuộc trọng yếu | Rà soát các bên liên quan | Theo phạm vi xử lý | Khi phát sinh liên quan |
| Kiểm thử BCP/DR | Xem xét kết quả và tham gia kiểm thử khi cần | Rà soát bằng chứng kiểm thử | Xem xét năng lực phục hồi | Theo mức phụ thuộc |
| Exit planning | Kế hoạch chi tiết và được kiểm tra | Kế hoạch phù hợp | Phương án chuyển đổi cơ bản | Quy trình chấm dứt thông thường |

Chu kỳ cụ thể cần do tổ chức quy định. Sự cố nghiêm trọng, thay đổi quyền truy cập, thay đổi dữ liệu hoặc suy giảm dịch vụ có thể kích hoạt rà soát ngay mà không chờ đến kỳ định sẵn.

## 15. Ví dụ phân loại các nhà cung cấp

Một tổ chức sử dụng bốn dịch vụ bên thứ ba. Bảng sau minh họa cách phân loại dựa trên vai trò và phụ thuộc:

| Dịch vụ bên thứ ba | Đặc điểm | Tier minh họa | Lý do |
|---|---|---|---|
| Nền tảng đám mây chạy ứng dụng giao dịch | Lưu trữ dữ liệu khách hàng, môi trường sản xuất, phụ thuộc nhiều BU, khó di chuyển nhanh | Tier 1 – Critical | Tác động lớn nếu gián đoạn hoặc bị xâm phạm; phụ thuộc tập trung |
| Đơn vị xử lý bảng lương | Xử lý dữ liệu nhân sự và tài khoản ngân hàng, có thời hạn xử lý định kỳ, có phương án chuyển đổi nhưng cần thời gian | Tier 2 – High | Dữ liệu nhạy cảm và nghĩa vụ vận hành, nhưng phạm vi dịch vụ giới hạn hơn |
| Dịch vụ gửi email marketing | Xử lý danh sách liên hệ đã được giới hạn, có thể chuyển sang nhà cung cấp khác | Tier 3 – Medium | Có dữ liệu và tác động nghiệp vụ nhưng khả năng thay thế tương đối tốt |
| Nhà cung cấp văn phòng phẩm | Không truy cập hệ thống, không xử lý dữ liệu nhạy cảm, dễ thay thế | Tier 4 – Low | Mức phụ thuộc và tác động an toàn thông tin thấp |

Đây chỉ là kết quả minh họa. Nếu dịch vụ email marketing xử lý lượng lớn dữ liệu cá nhân nhạy cảm hoặc có quyền truy cập sâu, tier có thể phải nâng lên. Nếu đơn vị xử lý bảng lương là nhà cung cấp duy nhất và việc gián đoạn có thể làm tổ chức không đáp ứng nghĩa vụ quan trọng, cần xem xét trigger nâng tier.

## 16. Ví dụ chấm điểm một dịch vụ

Một tổ chức thuê dịch vụ quản lý danh tính để xác thực nhân viên và quản trị viên cho nhiều hệ thống. Dịch vụ có kết nối trực tiếp, xử lý dữ liệu định danh và khó thay thế trong ngắn hạn.

| Tiêu chí | Trọng số | Điểm 0–4 | Điểm quy đổi |
|---|---:|---:|---:|
| Tác động hoạt động | 25% | 4 | 25,00 |
| Dữ liệu/quyền riêng tư | 20% | 3 | 15,00 |
| Quyền truy cập/kết nối | 15% | 4 | 15,00 |
| Khả năng thay thế | 15% | 3 | 11,25 |
| Phụ thuộc/tập trung | 10% | 4 | 10,00 |
| Nghĩa vụ | 10% | 2 | 5,00 |
| Địa lý/phục hồi | 5% | 3 | 3,75 |
| **Tổng** | **100%** |  | **85,00** |

Điểm 85 thuộc Tier 1 theo ngưỡng minh họa. Ngoài điểm số, dịch vụ còn thỏa trigger về quyền truy cập sâu và phụ thuộc nhiều hệ thống. Vì vậy, tổ chức cần áp dụng thẩm định và giám sát ở mức critical, đồng thời đánh giá rủi ro cụ thể của dịch vụ.

## 17. Hồ sơ và bằng chứng cần lưu

Để phân loại có thể kiểm tra và cập nhật, hồ sơ cần ghi:

- Mã nhà cung cấp, mã dịch vụ và đơn vị sử dụng.
- Mô tả dịch vụ, phạm vi hợp đồng và ngày hiệu lực.
- BU sở hữu quan hệ và business owner.
- Loại dữ liệu, luồng dữ liệu, vị trí xử lý và quyền truy cập.
- Danh mục hệ thống, quy trình và dịch vụ phụ thuộc.
- Kết quả đánh giá từng tiêu chí, trọng số, điểm tổng và tier.
- Trigger nâng tier đã xem xét và kết quả áp dụng.
- Giả định, dữ liệu thiếu, mức độ tin cậy và lý do ngoại lệ.
- Ý kiến rà soát của Security, Privacy, Legal, Compliance, Procurement và Risk/GRC khi phù hợp.
- Người phê duyệt, ngày phân loại và ngày rà soát tiếp theo.
- Bằng chứng thẩm định, hợp đồng, sơ đồ kiến trúc, báo cáo kiểm soát và kết quả kiểm thử.
- Lịch sử thay đổi tier, lý do và người xác nhận.

Thông tin về kiến trúc, dữ liệu, quyền truy cập và nhà cung cấp có thể nhạy cảm. Cần phân loại hồ sơ, giới hạn quyền truy cập, lưu bằng chứng tại kho được phê duyệt và giữ tham chiếu để tránh nhiều bản sao không đồng bộ.

## 18. Chỉ số quản lý danh mục bên thứ ba

Tổ chức có thể theo dõi các chỉ số để đánh giá chất lượng phân loại và mức độ kiểm soát danh mục:

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Tỷ lệ nhà cung cấp được phân loại | Quan hệ đang hoạt động có tier / tổng quan hệ thuộc phạm vi | Đo mức bao phủ của chương trình |
| Tỷ lệ Tier 1/2 có thẩm định hợp lệ | Quan hệ Tier 1/2 có hồ sơ due diligence còn hiệu lực / tổng quan hệ Tier 1/2 | Đo chất lượng thẩm định trọng yếu |
| Đánh giá quá hạn | Số quan hệ đến hạn nhưng chưa tái đánh giá | Phát hiện hồ sơ lỗi thời |
| Tỷ lệ phân loại được xác nhận | Hồ sơ có business owner và người phê duyệt xác nhận / tổng hồ sơ | Đo trách nhiệm và độ tin cậy |
| Số thay đổi tier | Số quan hệ được nâng/hạ tier trong kỳ | Phản ánh thay đổi dịch vụ, dữ liệu hoặc phụ thuộc |
| Mức tập trung nhà cung cấp | Tỷ lệ dịch vụ/BU phụ thuộc vào nhà cung cấp hoặc nền tảng chung | Nhận diện điểm tập trung |
| Tỷ lệ Tier 1 có exit plan | Quan hệ Tier 1 có kế hoạch thoát được rà soát / tổng quan hệ Tier 1 | Đánh giá khả năng thay thế và liên tục |
| Sự cố theo tier | Số sự cố và mức tác động theo tier | Hỗ trợ hiệu chỉnh tiêu chí và giám sát |

Không nên dùng số lượng Tier 1 thấp làm mục tiêu nếu điều đó dẫn đến hạ tier không có căn cứ. Mục tiêu của phân loại là phản ánh đúng mức độ quan trọng và giúp áp dụng kiểm soát tương xứng.

## 19. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm thường gặp |
|---|---|
| Business/service owner | Mô tả nhu cầu, dịch vụ, tác động và mức độ phụ thuộc; xác nhận tier |
| Procurement/vendor management | Đăng ký nhà cung cấp, điều phối intake, hợp đồng và danh mục quan hệ |
| Information Security | Đánh giá quyền truy cập, dữ liệu, kiểm soát bảo mật và bằng chứng an toàn |
| Privacy/Data Protection | Xem xét dữ liệu cá nhân, vai trò xử lý, luồng dữ liệu và nghĩa vụ quyền riêng tư |
| Legal/Compliance | Đánh giá nghĩa vụ pháp lý, quy định, hợp đồng và yêu cầu ngành |
| IT/Architecture/Operations | Cung cấp kiến trúc, tích hợp, phụ thuộc, khả năng phục hồi và phương án thay thế |
| Risk/GRC | Duy trì phương pháp, tiêu chí, trọng số, ngưỡng và kiểm tra tính nhất quán |
| Finance | Hỗ trợ đánh giá tác động tài chính và khả năng tài chính của nhà cung cấp khi cần |
| Approver/risk authority | Phê duyệt tier hoặc ngoại lệ theo thẩm quyền đã quy định |
| Internal Audit | Đánh giá độc lập thiết kế và hiệu lực của chương trình quản trị bên thứ ba |

Business owner cần xác nhận tầm quan trọng của dịch vụ đối với hoạt động. Các chức năng chuyên môn cung cấp góc nhìn về dữ liệu, bảo mật, pháp lý và phụ thuộc. Risk/GRC quản trị phương pháp và phản biện, nhưng không thay thế trách nhiệm của đơn vị sở hữu dịch vụ.

## 20. Những sai lệch thường gặp

- **Phân loại theo giá trị hợp đồng:** bỏ qua phụ thuộc, dữ liệu, quyền truy cập và tác động nếu dịch vụ dừng.
- **Chỉ phân loại theo tên nhà cung cấp:** không phân biệt các dịch vụ khác nhau do cùng một pháp nhân cung cấp.
- **Nhầm criticality với risk rating:** coi nhà cung cấp trọng yếu là chắc chắn có rủi ro cao hoặc ngược lại.
- **Chấm điểm không có định nghĩa:** các BU hiểu thang điểm khác nhau, dẫn đến kết quả không thể so sánh.
- **Không có trigger nâng tier:** điểm trung bình che khuất một yếu tố có hậu quả rất nghiêm trọng.
- **Bỏ qua nhà thầu phụ:** không nhìn thấy phụ thuộc ở các tầng sâu hơn của chuỗi cung ứng.
- **Không xét khả năng thay thế:** đánh giá thấp nhà cung cấp duy nhất hoặc thời gian chuyển đổi dài.
- **Không tái phân loại khi thay đổi:** tier cũ không phản ánh dữ liệu, quyền truy cập hoặc dịch vụ mới.
- **Áp dụng cùng một due diligence cho mọi tier:** lãng phí nguồn lực hoặc thẩm định chưa đủ sâu.
- **Xem chứng chỉ là bằng chứng đầy đủ:** không kiểm tra phạm vi, thời hạn, ngoại lệ và dịch vụ được bao phủ.
- **Không có owner và ngày rà soát:** kết quả phân loại không được duy trì.
- **Không liên kết với hợp đồng và giám sát:** tier không tạo ra thay đổi trong quản trị thực tế.

## 21. Liên hệ với các khung và tiêu chuẩn

Các khung và tiêu chuẩn hỗ trợ việc xác định mức độ quan trọng, phân tích phụ thuộc và áp dụng biện pháp quản trị bên thứ ba. Tổ chức cần đối chiếu phiên bản và nghĩa vụ áp dụng cho ngành của mình.

- **ISO/IEC 27001** yêu cầu tổ chức xác định bối cảnh, đánh giá và xử lý rủi ro an toàn thông tin, đồng thời kiểm soát các quan hệ cung cấp liên quan trong phạm vi hệ thống quản lý.
- **ISO/IEC 27002** có hướng dẫn về an toàn thông tin trong quan hệ với nhà cung cấp và quản lý dịch vụ ICT; các yêu cầu cần được áp dụng theo bối cảnh và rủi ro.
- **ISO/IEC 27036** cung cấp hướng dẫn về an toàn thông tin trong quan hệ với nhà cung cấp; có thể hỗ trợ thiết kế quy trình phân loại, thẩm định, hợp đồng và giám sát.
- **NIST Cybersecurity Framework 2.0** hỗ trợ quản trị rủi ro chuỗi cung ứng và xác định vai trò, chính sách, phụ thuộc và hoạt động giám sát.
- **NIST SP 800-161** cung cấp hướng dẫn quản lý rủi ro an ninh mạng trong chuỗi cung ứng hệ thống và dịch vụ; có thể hỗ trợ phân loại nhà cung cấp và ưu tiên thẩm định theo mức độ quan trọng.
- **COBIT** hỗ trợ liên kết mục tiêu quản trị, trách nhiệm và giám sát nhà cung cấp với mục tiêu doanh nghiệp.

Các tài liệu tham chiếu không quy định một thang tier hoặc trọng số duy nhất phù hợp cho mọi tổ chức. Cần thiết lập tiêu chí và mức quản trị dựa trên bối cảnh, nghĩa vụ và mức chịu đựng rủi ro của tổ chức.

## Kết luận

Phân loại mức độ quan trọng giúp tổ chức hiểu bên thứ ba nào tạo ra phụ thuộc đáng kể đối với hoạt động, dữ liệu, hệ thống và nghĩa vụ. Kết quả cần dựa trên dịch vụ thực tế, tác động nếu gián đoạn, độ nhạy cảm dữ liệu, quyền truy cập, khả năng thay thế, phụ thuộc tập trung và yêu cầu pháp lý/hợp đồng.

Một mô hình phân loại tốt có tiêu chí và thang điểm rõ ràng, quy tắc nâng tier cho trường hợp đặc biệt, trách nhiệm xác nhận và lịch tái phân loại. Tier phải dẫn đến mức thẩm định, điều khoản, giám sát và kế hoạch thoát tương xứng. Khi được liên kết với risk register và bằng chứng, phân loại giúp tổ chức tập trung nguồn lực vào những quan hệ có ảnh hưởng lớn và duy trì quản trị rủi ro bên thứ ba trong suốt vòng đời hợp tác.
