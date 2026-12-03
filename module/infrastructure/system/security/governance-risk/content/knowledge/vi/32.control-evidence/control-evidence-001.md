# Control evidence là gì

## Mở đầu: kiểm soát phải để lại dấu vết có thể kiểm chứng

Một tổ chức quy định mọi tài khoản quản trị phải được rà soát định kỳ. Khi được hỏi kiểm soát này có hoạt động hay không, nhóm vận hành trả lời rằng họ vẫn thực hiện rà soát và không ghi nhận vấn đề đáng kể. Tuy nhiên, nếu không có danh sách tài khoản tại thời điểm rà soát, người xác nhận, tiêu chí kiểm tra, kết quả, các quyền bị phát hiện không phù hợp và bằng chứng xử lý, người đánh giá không thể xác minh lời khẳng định đó. Một chính sách có thể quy định đúng, một công cụ có thể được cấu hình đầy đủ, nhưng tổ chức vẫn chưa chứng minh được kiểm soát đã vận hành trong thực tế.

**Control evidence (bằng chứng kiểm soát)** là thông tin, tài liệu, bản ghi hoặc kết quả quan sát có thể được sử dụng để chứng minh một kiểm soát được thiết kế, triển khai và vận hành như thế nào trong một phạm vi và khoảng thời gian xác định. Bằng chứng giúp người quản lý, chức năng quản trị rủi ro, tuân thủ và kiểm toán xác minh rằng hoạt động kiểm soát đã diễn ra, kết quả được ghi nhận và sai lệch được xử lý.

Trong module **SECURITY_GOVERNANCE_RISK**, bằng chứng kiểm soát kết nối mục tiêu kiểm soát với hoạt động thực tế và kết quả quản lý rủi ro. Nó giúp tổ chức chứng minh rằng biện pháp bảo vệ tài sản, dữ liệu, dịch vụ và quy trình đã được thực hiện; hỗ trợ đánh giá hiệu lực kiểm soát; cung cấp cơ sở cập nhật inherent risk và residual risk; đồng thời tạo dấu vết để giải trình quyết định, ngoại lệ và hành động khắc phục.

Một tài liệu tồn tại trong thư mục không tự động là bằng chứng đầy đủ. Bằng chứng cần liên quan đến mục tiêu kiểm soát, có nguồn gốc rõ, phản ánh đúng kỳ và phạm vi, đủ tin cậy để kiểm tra và được bảo vệ khỏi sửa đổi hoặc truy cập trái phép. Người đánh giá phải có khả năng hiểu bằng chứng thể hiện điều gì, ai tạo ra, khi nào, cho đối tượng nào và kết quả được xử lý ra sao.

## 1. Control evidence là gì?

Control evidence là dấu vết có thể kiểm chứng về một hoạt động, trạng thái hoặc kết quả liên quan đến kiểm soát. Nó có thể ở dạng điện tử hoặc giấy, được tạo tự động hoặc thủ công, đến từ hệ thống nội bộ hoặc bên thứ ba.

Ví dụ:

- Danh sách tài khoản được rà soát cùng xác nhận của chủ sở hữu và các yêu cầu thu hồi quyền.
- Nhật ký hệ thống cho thấy MFA được áp dụng với tài khoản thuộc phạm vi.
- Ticket thay đổi có người yêu cầu, người phê duyệt, kết quả kiểm thử và thời điểm triển khai.
- Báo cáo sao lưu cùng kết quả kiểm thử khôi phục.
- Cảnh báo SIEM, hồ sơ triage và quyết định chuyển cấp.
- Biên bản đào tạo, danh sách người tham gia và kết quả đánh giá.
- Báo cáo rà soát nhà cung cấp cùng các vấn đề được theo dõi đến khi đóng.

Bằng chứng có thể chứng minh các khía cạnh khác nhau của một kiểm soát:

1. **Thiết kế:** kiểm soát được xác định và thiết kế để đạt mục tiêu nào.
2. **Triển khai:** kiểm soát đã được đưa vào hoạt động trên phạm vi nào.
3. **Vận hành:** kiểm soát được thực hiện đúng, đủ và đúng thời điểm trong kỳ.
4. **Kết quả:** kiểm soát phát hiện, ngăn chặn, giới hạn hoặc xử lý sai lệch ra sao.
5. **Giám sát và cải tiến:** hiệu lực được theo dõi, vấn đề được ghi nhận và xử lý thế nào.

### 1.1. Bằng chứng khác với tuyên bố

Tuyên bố là lời giải thích của một cá nhân hoặc đơn vị, chẳng hạn “mọi thay đổi đều được phê duyệt”. Bằng chứng là hồ sơ có thể kiểm tra để xác minh tuyên bố đó, chẳng hạn danh sách thay đổi trong kỳ, bản ghi phê duyệt có thời điểm và kết quả đối chiếu với thay đổi thực tế.

Tuyên bố có thể giúp định hướng kiểm tra, nhưng thường không đủ để chứng minh hiệu lực vận hành nếu thiếu tài liệu hỗ trợ. Ngược lại, một tệp dữ liệu thô không có giải thích cũng có thể khó sử dụng. Bằng chứng hữu ích cần có ngữ cảnh và mối liên hệ với mục tiêu kiểm soát.

### 1.2. Bằng chứng khác với tài liệu quy định

Chính sách, tiêu chuẩn và quy trình thường cho biết tổ chức dự định kiểm soát điều gì và cách thức thực hiện. Chúng là bằng chứng về thiết kế hoặc khuôn khổ quản trị, nhưng không nhất thiết chứng minh kiểm soát đã vận hành.

Ví dụ, quy trình yêu cầu rà soát quyền truy cập mỗi quý chứng minh yêu cầu đã được quy định. Báo cáo rà soát của quý cụ thể, danh sách tài khoản được kiểm tra, xác nhận của chủ sở hữu và hồ sơ xử lý quyền không phù hợp mới cung cấp bằng chứng về việc thực hiện.

### 1.3. Bằng chứng không đồng nghĩa với kết luận

Bằng chứng là dữ liệu đầu vào để người đánh giá đưa ra kết luận. Một báo cáo có thể cho thấy một số hoạt động đã được thực hiện, nhưng chưa đủ để kết luận toàn bộ kiểm soát hiệu quả. Kết luận còn phụ thuộc vào phạm vi, kỳ kiểm tra, cách lấy mẫu, tính đầy đủ, độ tin cậy và tiêu chí đánh giá.

## 2. Vì sao control evidence quan trọng?

**Chứng minh kiểm soát đã được thực hiện.** Bằng chứng cho thấy hoạt động không chỉ được quy định trên giấy mà đã diễn ra trong thực tế.

**Đánh giá hiệu lực kiểm soát.** Người đánh giá có thể kiểm tra thiết kế, phạm vi bao phủ, tính nhất quán và kết quả vận hành.

**Hỗ trợ quyết định rủi ro.** Bằng chứng về kiểm soát giúp xác định mức giảm likelihood hoặc impact có cơ sở hay không, từ đó đánh giá residual risk.

**Theo dõi vấn đề và khắc phục.** Hồ sơ cảnh báo, ngoại lệ, ticket và kết quả xác minh giúp theo dõi vấn đề đến khi được xử lý.

**Đáp ứng yêu cầu quản trị và tuân thủ.** Tổ chức có thể giải trình việc thực hiện chính sách, nghĩa vụ hợp đồng và yêu cầu áp dụng.

**Hỗ trợ kiểm toán và đánh giá độc lập.** Bằng chứng có thể truy xuất giúp người đánh giá tái dựng hoạt động mà không chỉ dựa vào phỏng vấn.

**Duy trì tri thức khi thay đổi nhân sự.** Hồ sơ có cấu trúc giúp người tiếp nhận hiểu hoạt động kiểm soát, lịch sử vấn đề và quyết định trước đó.

**Phát hiện điểm yếu của chính kiểm soát.** Việc thu thập bằng chứng có thể cho thấy kiểm soát không có dữ liệu, không bao phủ tài sản hoặc không được thực hiện đúng kỳ.

Bằng chứng không phải mục tiêu tự thân. Tổ chức cần lưu đủ để chứng minh và cải thiện kiểm soát, đồng thời tránh tạo ra lượng hồ sơ lớn nhưng không phục vụ quyết định hoặc kiểm tra.

## 3. Các loại bằng chứng kiểm soát

Có nhiều cách phân loại. Khi thiết kế hồ sơ, tổ chức nên phân loại theo mục tiêu kiểm soát, nguồn, hình thức, thời điểm và khía cạnh cần chứng minh.

### 3.1. Bằng chứng về thiết kế (design evidence)

Bằng chứng thiết kế cho thấy kiểm soát đã được xác định, phê duyệt và thiết kế để xử lý rủi ro phù hợp.

Ví dụ:

- Chính sách và tiêu chuẩn được phê duyệt.
- Mô tả mục tiêu kiểm soát và phạm vi.
- Sơ đồ quy trình và ma trận trách nhiệm.
- Thiết kế kiến trúc bảo mật.
- Ma trận quyền truy cập dự kiến.
- Tài liệu cấu hình chuẩn và tiêu chí kiểm tra.
- Đánh giá rủi ro và quyết định lựa chọn kiểm soát.

Loại bằng chứng này trả lời câu hỏi: kiểm soát được thiết kế để làm gì, áp dụng ở đâu và ai chịu trách nhiệm?

### 3.2. Bằng chứng triển khai (implementation evidence)

Bằng chứng triển khai cho thấy kiểm soát đã được cấu hình, đưa vào sử dụng hoặc áp dụng trên một phạm vi cụ thể.

Ví dụ:

- Báo cáo cấu hình MFA.
- Danh sách máy chủ đã cài tác nhân EDR.
- Bản ghi triển khai quy tắc firewall.
- Danh sách nhân sự được cấp quyền theo vai trò.
- Kết quả triển khai mã hóa cho thiết bị thuộc phạm vi.
- Biên bản nghiệm thu kiểm soát sau khi đưa hệ thống vào vận hành.

Ảnh chụp cấu hình tại một thời điểm có thể chứng minh trạng thái lúc chụp, nhưng không tự chứng minh cấu hình đó được duy trì suốt kỳ.

### 3.3. Bằng chứng vận hành (operating evidence)

Bằng chứng vận hành cho thấy kiểm soát đã được thực hiện trong kỳ theo tần suất, trách nhiệm và tiêu chí đã quy định.

Ví dụ:

- Báo cáo rà soát quyền hằng quý đã được xác nhận.
- Nhật ký sao lưu hằng ngày.
- Ticket thay đổi đã có phê duyệt và kết quả kiểm thử.
- Báo cáo xử lý cảnh báo theo SLA.
- Biên bản đối chiếu giao dịch theo tháng.
- Hồ sơ rà soát tài khoản nhà cung cấp khi kết thúc hợp đồng.

Đối với kiểm soát định kỳ, cần xem nhiều kỳ hoặc mẫu phù hợp để đánh giá tính nhất quán. Một bản ghi duy nhất có thể chứng minh một lần thực hiện, nhưng chưa chắc chứng minh toàn bộ chu kỳ.

### 3.4. Bằng chứng kết quả (outcome evidence)

Bằng chứng kết quả thể hiện điều đã xảy ra sau khi kiểm soát được thực hiện:

- Quyền truy cập không phù hợp đã được thu hồi.
- Lỗ hổng đã được xử lý và xác minh.
- Cảnh báo được điều tra và chuyển thành hồ sơ sự cố.
- Bản sao lưu đã được khôi phục thành công.
- Giao dịch sai lệch đã được điều chỉnh và phê duyệt.
- Hành động kiểm toán đã được đóng sau khi kiểm tra lại.

Kết quả giúp đánh giá kiểm soát có tạo ra tác động mong đợi hay không, nhưng vẫn cần đối chiếu với mục tiêu và phạm vi.

### 3.5. Bằng chứng giám sát và cải tiến

Ví dụ:

- Dashboard theo dõi chỉ số kiểm soát.
- Báo cáo ngoại lệ và kiểm soát không hoạt động.
- Biên bản họp xem xét của quản lý.
- Phân tích nguyên nhân gốc và kế hoạch khắc phục.
- Kết quả kiểm thử lại sau khi sửa lỗi.
- Lịch sử điều chỉnh quy tắc phát hiện.

Loại bằng chứng này cho thấy tổ chức có theo dõi hiệu lực và phản ứng khi kiểm soát suy giảm hay không.

### 3.6. Bằng chứng trực tiếp và gián tiếp

**Bằng chứng trực tiếp** ghi nhận hoạt động hoặc trạng thái cần kiểm tra một cách gần với nguồn phát sinh. Ví dụ, nhật ký hệ thống ghi lại lần đăng nhập, báo cáo phê duyệt thay đổi trong hệ thống workflow hoặc kết quả chạy kiểm thử khôi phục.

**Bằng chứng gián tiếp** hỗ trợ suy luận nhưng không trực tiếp ghi nhận hoạt động. Ví dụ, email xác nhận của quản lý rằng nhóm đã rà soát quyền, hoặc báo cáo tổng hợp không kèm dữ liệu nguồn.

Bằng chứng trực tiếp thường có giá trị xác minh cao hơn nếu nguồn đáng tin và phạm vi phù hợp. Bằng chứng gián tiếp vẫn hữu ích khi kết hợp với nguồn khác, nhưng không nên dùng một lời xác nhận chung để thay thế hồ sơ hoạt động trọng yếu.

### 3.7. Bằng chứng tự động và thủ công

| Loại | Ví dụ | Điểm cần kiểm tra |
| --- | --- | --- |
| Tự động | Nhật ký IAM, báo cáo EDR, kết quả backup, bản ghi workflow | Nguồn tạo, cấu hình, quyền truy cập, tính toàn vẹn và độ đầy đủ |
| Thủ công | Checklist, biên bản rà soát, chữ ký xác nhận, bảng đối chiếu | Người thực hiện, thời điểm, tiêu chí, bằng chứng hỗ trợ và kiểm tra độc lập |

Bằng chứng tự động không mặc nhiên đáng tin hơn. Nếu công cụ cấu hình sai, thiếu phạm vi hoặc người có quyền có thể sửa nhật ký, dữ liệu tự động vẫn có thể không đáng tin. Bằng chứng thủ công có thể có giá trị nếu quy trình được kiểm soát và có xác nhận phù hợp.

## 4. Thuộc tính của bằng chứng tốt

Bằng chứng cần đáp ứng các thuộc tính phù hợp với mục đích sử dụng. Có thể dùng các tiêu chí sau để đánh giá:

| Thuộc tính | Ý nghĩa | Câu hỏi kiểm tra |
| --- | --- | --- |
| Liên quan (relevance) | Gắn trực tiếp với mục tiêu kiểm soát và rủi ro | Bằng chứng có chứng minh đúng điều cần kiểm tra không? |
| Đầy đủ (completeness) | Bao phủ đối tượng, kỳ và hoạt động cần thiết | Có bỏ sót hệ thống, tài khoản, kỳ hoặc ngoại lệ không? |
| Chính xác (accuracy) | Nội dung phản ánh đúng sự kiện và giá trị | Dữ liệu có sai, thiếu hoặc bị nhập nhầm không? |
| Xác thực (authenticity) | Có thể xác định nguồn tạo và tính hợp lệ | Ai tạo, từ hệ thống nào và có thể xác minh không? |
| Toàn vẹn (integrity) | Không bị sửa đổi hoặc xóa trái phép mà không để lại dấu vết | Có kiểm soát truy cập, dấu thời gian hoặc nhật ký thay đổi không? |
| Kịp thời (timeliness) | Được tạo và lưu trong khoảng thời gian phù hợp | Bằng chứng có phản ánh đúng kỳ đánh giá không? |
| Có thể truy xuất (traceability) | Có thể lần từ bằng chứng đến kiểm soát, rủi ro và nguồn | Có mã tham chiếu và đường dẫn hồ sơ không? |
| Có thể đọc hiểu (understandability) | Người đánh giá hiểu nội dung và ngữ cảnh | Có định nghĩa, đơn vị, phạm vi và giải thích cần thiết không? |
| Có thể tái thực hiện (reproducibility) | Có đủ thông tin để lặp lại hoặc xác minh phép kiểm tra | Có tiêu chí, dữ liệu đầu vào và phương pháp không? |

Không phải mọi loại bằng chứng đều cần đáp ứng mỗi thuộc tính ở cùng mức. Ví dụ, một biên bản phê duyệt cần xác thực người phê duyệt và thời điểm; một tập dữ liệu dùng để kiểm tra bao phủ cần có phạm vi, bộ lọc và quy tắc trích xuất.

### 4.1. Bằng chứng phải phù hợp với kỳ đánh giá

Nếu kiểm soát được đánh giá trong quý II, báo cáo của quý I có thể cung cấp bối cảnh nhưng không chứng minh kiểm soát đã hoạt động trong quý II. Nếu dùng bằng chứng ngoài kỳ, cần giải thích vì sao nó vẫn phù hợp và cần bổ sung bằng chứng cho phần thời gian còn thiếu.

### 4.2. Bằng chứng phải phản ánh đúng phạm vi

Một báo cáo cấu hình cho 80 máy chủ không chứng minh kiểm soát đã bao phủ 100 máy chủ nếu danh mục tài sản có 100 máy. Cần đối chiếu mẫu số, phạm vi và ngoại lệ. Nếu một số hệ thống không thể áp dụng kiểm soát, phải ghi rõ và đánh giá rủi ro liên quan.

### 4.3. Bằng chứng phải có ngữ cảnh

Một ảnh chụp màn hình không có ngày, tên hệ thống, người thực hiện hoặc mô tả thao tác có thể khó xác minh. Một báo cáo số liệu không có định nghĩa trường hoặc bộ lọc cũng có thể bị hiểu sai. Ngữ cảnh tối thiểu cần đủ để người khác hiểu bằng chứng phản ánh điều gì.

## 5. Bằng chứng cho từng giai đoạn của kiểm soát

Một kiểm soát thường được đánh giá qua thiết kế, triển khai và vận hành. Bằng chứng cần được lựa chọn theo câu hỏi của từng giai đoạn.

### 5.1. Kiểm tra thiết kế

Người đánh giá có thể xem:

- Mục tiêu kiểm soát.
- Rủi ro hoặc yêu cầu mà kiểm soát xử lý.
- Chủ sở hữu và người thực hiện.
- Tần suất hoặc điều kiện kích hoạt.
- Tiêu chí hoàn thành và xử lý ngoại lệ.
- Phân tách nhiệm vụ và thẩm quyền.
- Dữ liệu đầu vào và kết quả đầu ra.

Ví dụ: quy trình rà soát quyền phải xác định ai tạo danh sách, ai xác nhận quyền, ai phê duyệt ngoại lệ, thời hạn xử lý quyền thừa và cách lưu bằng chứng.

### 5.2. Kiểm tra triển khai

Người đánh giá có thể xem:

- Cấu hình trên hệ thống thực tế.
- Danh sách tài sản và tài khoản thuộc phạm vi.
- Bản ghi triển khai hoặc nghiệm thu.
- Quyền truy cập của người vận hành.
- Kết quả kiểm tra sau triển khai.
- Các ngoại lệ và thành phần chưa được bao phủ.

Ví dụ: nếu quy định yêu cầu MFA cho tài khoản quản trị, cần đối chiếu danh sách tài khoản quản trị với báo cáo trạng thái MFA để phát hiện tài khoản bị bỏ sót.

### 5.3. Kiểm tra vận hành

Người đánh giá có thể xem:

- Hồ sơ thực hiện theo từng kỳ.
- Dữ liệu đầu vào được sử dụng.
- Người thực hiện và người phê duyệt.
- Kết quả kiểm tra và các ngoại lệ.
- Hành động xử lý sai lệch.
- Bằng chứng hoàn tất và xác minh.
- Tính đúng hạn và tính nhất quán.

Ví dụ: đối với rà soát quyền hằng quý, cần xem danh sách tài khoản tại thời điểm rà soát, xác nhận của chủ sở hữu, các quyền bị đánh dấu, ticket thu hồi và xác nhận hoàn tất.

## 6. Vòng đời quản lý control evidence

Bằng chứng nên được quản lý theo vòng đời để bảo đảm có thể sử dụng trong hoạt động, đánh giá và kiểm toán.

~~~mermaid
flowchart TD
    A[Liên kết bằng chứng với mục tiêu kiểm soát] --> B[Xác định loại, nguồn và phạm vi]
    B --> C[Thu thập hoặc tạo bằng chứng]
    C --> D[Kiểm tra chất lượng và ngữ cảnh]
    D --> E[Lưu trữ, phân quyền và lập chỉ mục]
    E --> F[Sử dụng để giám sát/đánh giá]
    F --> G[Ghi nhận kết luận và hành động]
    G --> H[Rà soát thời hạn lưu và hủy an toàn]
    H --> I[Theo dõi lịch sử và khả năng truy xuất]
~~~

### 6.1. Xác định nhu cầu bằng chứng

Trước khi thu thập, cần xác định:

- Kiểm soát và mục tiêu nào cần chứng minh?
- Rủi ro, tài sản và phạm vi nào liên quan?
- Bằng chứng dùng cho vận hành, quản lý, tuân thủ hay kiểm toán?
- Kỳ đánh giá và tần suất cần có?
- Ai cần tạo, xác nhận, xem và phê duyệt?
- Cần lưu loại dữ liệu nào và trong bao lâu?

### 6.2. Thu thập

Thu thập từ nguồn được xác định, ghi lại thời điểm, người thực hiện, phạm vi và phương pháp. Với dữ liệu trích xuất, cần lưu truy vấn, bộ lọc, thời gian trích xuất và nguồn hệ thống nếu điều đó ảnh hưởng đến kết quả.

### 6.3. Xác minh chất lượng

Kiểm tra bằng chứng có đúng kỳ, đúng phạm vi, đầy đủ, xác thực và có thể đọc hiểu không. Nếu phát hiện thiếu dữ liệu hoặc lỗi, cần ghi nhận và yêu cầu bổ sung; không tự suy đoán rằng phần thiếu đã được thực hiện.

### 6.4. Lưu trữ và lập chỉ mục

Gắn bằng chứng với Control ID, Risk ID, kỳ đánh giá, hệ thống, owner và mã tham chiếu. Lưu trữ ở nơi được phê duyệt với quyền truy cập phù hợp. Nên dùng cấu trúc nhất quán để người khác có thể tìm thấy mà không phụ thuộc vào người tạo.

### 6.5. Sử dụng và ghi kết quả

Khi sử dụng bằng chứng để đánh giá, ghi rõ bằng chứng nào được xem, tiêu chí nào áp dụng, kết quả và giới hạn. Nếu phát hiện thiếu sót, tạo hành động hoặc vấn đề có owner, due date và trạng thái.

### 6.6. Lưu giữ và hủy

Thời hạn lưu cần theo chính sách lưu trữ, nghĩa vụ pháp lý/hợp đồng và mục đích sử dụng. Khi hết thời hạn, dữ liệu cần được hủy an toàn hoặc ẩn danh theo quy định. Nếu có yêu cầu bảo toàn hồ sơ hoặc legal hold, phải tuân theo cơ chế tương ứng.

## 7. Liên kết bằng chứng với risk, control và objective

Để bằng chứng có thể truy xuất, tổ chức cần duy trì mối liên hệ giữa mục tiêu, rủi ro, kiểm soát, hoạt động và bằng chứng.

Một chuỗi tham chiếu có thể gồm:

~~~text
Business / Security objective
  -> Risk ID and risk scenario
    -> Control ID and control objective
      -> Control activity / frequency
        -> Evidence ID and evidence source
          -> Test procedure and result
            -> Finding / action / decision
~~~

Ví dụ:

| Thành phần | Ví dụ |
| --- | --- |
| Objective | Bảo vệ dữ liệu khách hàng khỏi truy cập trái phép |
| Risk ID | R-CRM-014 |
| Risk scenario | Tài khoản đặc quyền bị chiếm đoạt và dùng để xuất dữ liệu |
| Control ID | AC-PRIV-03 |
| Control objective | Chỉ người được phê duyệt mới có quyền đặc quyền và quyền được rà soát định kỳ |
| Control activity | Chủ sở hữu hệ thống rà soát danh sách quyền mỗi quý |
| Evidence ID | EV-AC-PRIV-2026-Q2 |
| Evidence | Danh sách quyền, xác nhận rà soát, ticket thu hồi và kết quả xác minh |
| Test result | 1 tài khoản không còn cần thiết đã được thu hồi trong thời hạn |
| Follow-up | Theo dõi nguyên nhân cấp quyền và cập nhật quy trình offboarding |

Mã trên chỉ minh họa. Tổ chức cần dùng quy ước định danh thống nhất. Mỗi bằng chứng có thể liên quan đến nhiều kiểm soát, nhưng mối liên hệ và mục đích sử dụng cần được mô tả rõ.

### 7.1. Ma trận bằng chứng

Evidence matrix có thể giúp theo dõi yêu cầu và tình trạng thu thập:

| Control ID | Mục tiêu kiểm soát | Evidence cần có | Kỳ | Owner | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| AC-01 | Rà soát quyền | Danh sách quyền, xác nhận, ticket xử lý | Quý II | IAM owner | Đã thu thập |
| CHG-02 | Phê duyệt thay đổi | Yêu cầu, phê duyệt, kiểm thử, triển khai | Quý II | IT owner | Thiếu mẫu kiểm thử |
| BKP-03 | Khôi phục được dữ liệu | Nhật ký backup và kết quả restore test | Quý II | Backup owner | Đang xác minh |
| LOG-04 | Phát hiện hoạt động bất thường | Quy tắc, cảnh báo, triage và SLA | Quý II | SOC owner | Đã thu thập |

Evidence matrix không thay thế hồ sơ gốc. Nó là chỉ mục giúp biết bằng chứng nào cần có, ai chịu trách nhiệm và tình trạng đáp ứng.

## 8. Ví dụ bằng chứng theo các nhóm kiểm soát an toàn thông tin

### 8.1. Quản lý truy cập

Mục tiêu: chỉ người được phép có quyền phù hợp với nhiệm vụ.

Bằng chứng có thể gồm:

- Danh sách tài khoản và quyền tại thời điểm trích xuất.
- Yêu cầu cấp quyền và phê duyệt.
- Bản ghi thay đổi vai trò hoặc nhóm.
- Kết quả rà soát quyền định kỳ.
- Ticket thu hồi quyền khi nhân sự nghỉ việc hoặc chuyển vị trí.
- Báo cáo tài khoản không hoạt động và tài khoản đặc quyền.

Điểm cần kiểm tra: danh sách có đầy đủ tài khoản người dùng, dịch vụ và tài khoản đặc quyền không; người phê duyệt có đúng thẩm quyền không; quyền bị đánh dấu đã được thu hồi và xác minh chưa.

### 8.2. Quản lý thay đổi

Mục tiêu: thay đổi hệ thống được đánh giá, phê duyệt, kiểm thử và triển khai có kiểm soát.

Bằng chứng có thể gồm:

- Change request và đánh giá tác động.
- Phê duyệt trước triển khai.
- Kết quả kiểm thử và kế hoạch rollback.
- Nhật ký triển khai và người thực hiện.
- Kết quả xác minh sau thay đổi.
- Hồ sơ thay đổi khẩn cấp và rà soát sau triển khai.

Điểm cần kiểm tra: phê duyệt có trước thời điểm triển khai không; thay đổi khẩn cấp có được rà soát sau đó không; thay đổi thực tế có khớp với phạm vi được duyệt không.

### 8.3. Sao lưu và phục hồi

Mục tiêu: dữ liệu có thể được khôi phục theo yêu cầu.

Bằng chứng có thể gồm:

- Chính sách và lịch sao lưu.
- Nhật ký kết quả từng lần chạy.
- Báo cáo lỗi và ticket xử lý.
- Kết quả kiểm thử khôi phục.
- Thời gian thực tế so với RTO/RPO.
- Bằng chứng phân tách quyền và bảo vệ bản sao lưu.

Một báo cáo “backup thành công” không chứng minh dữ liệu có thể phục hồi. Kết quả restore test là bằng chứng quan trọng để xác minh khả năng khôi phục.

### 8.4. Giám sát và ứng phó sự cố

Mục tiêu: sự kiện đáng ngờ được phát hiện, phân loại và xử lý đúng hạn.

Bằng chứng có thể gồm:

- Danh sách nguồn log và phạm vi bao phủ.
- Phiên bản quy tắc phát hiện.
- Cảnh báo và timestamp.
- Hồ sơ triage, điều tra và chuyển cấp.
- Ticket ứng phó và hành động khống chế.
- Báo cáo SLA và bài học sau sự cố.

Điểm cần kiểm tra: dữ liệu có được gửi liên tục không; cảnh báo có người tiếp nhận không; sự kiện nghiêm trọng có được chuyển cấp đúng hạn không.

### 8.5. Quản lý lỗ hổng

Mục tiêu: lỗ hổng được nhận diện, ưu tiên và xử lý theo thời hạn.

Bằng chứng có thể gồm:

- Báo cáo quét và danh mục tài sản.
- Phân loại mức nghiêm trọng và khả năng khai thác.
- Ticket xử lý và phê duyệt ngoại lệ.
- Bằng chứng vá lỗi hoặc biện pháp bù đắp.
- Kết quả quét lại sau khắc phục.
- Báo cáo lỗ hổng quá hạn.

Điểm cần kiểm tra: tài sản có được bao phủ không; lỗ hổng được xử lý có được xác minh lại không; ngoại lệ có owner, thời hạn và quyết định hợp lệ không.

### 8.6. Đào tạo và nhận thức

Mục tiêu: người lao động hiểu và thực hiện trách nhiệm an toàn thông tin.

Bằng chứng có thể gồm:

- Kế hoạch và nội dung đào tạo.
- Danh sách đối tượng phải tham gia.
- Hồ sơ hoàn thành và kết quả kiểm tra.
- Kết quả diễn tập phishing hoặc bài tập nhận thức.
- Hành động bổ sung cho nhóm chưa hoàn thành.

Danh sách gửi email đào tạo không chứng minh người nhận đã hoàn thành hoặc hiểu nội dung. Cần đối chiếu người tham gia, kết quả và các trường hợp chưa hoàn thành.

### 8.7. Quản lý nhà cung cấp

Mục tiêu: rủi ro từ bên thứ ba được đánh giá và theo dõi.

Bằng chứng có thể gồm:

- Đánh giá rủi ro trước khi ký hợp đồng.
- Điều khoản an toàn thông tin và quyền kiểm toán.
- Báo cáo bảo đảm hoặc chứng nhận phù hợp.
- Báo cáo sự cố và thông báo thay đổi.
- Đánh giá định kỳ và theo dõi hành động.
- Hồ sơ thu hồi quyền khi kết thúc dịch vụ.

Báo cáo của nhà cung cấp là nguồn bên ngoài; cần xem phạm vi, kỳ, đơn vị đánh giá, ngoại lệ và mức độ phù hợp với dịch vụ tổ chức đang sử dụng.

## 9. Đánh giá độ tin cậy của nguồn bằng chứng

Độ tin cậy phụ thuộc vào nguồn tạo, cách tạo, khả năng kiểm soát thay đổi và tính độc lập. Người đánh giá nên xem xét:

- **Nguồn gốc:** bằng chứng được tạo bởi hệ thống hoặc người nào?
- **Năng lực và trách nhiệm:** người tạo có hiểu quy trình và được giao trách nhiệm không?
- **Tính độc lập:** bằng chứng có được xác nhận bởi người khác với người thực hiện không?
- **Kiểm soát hệ thống:** quyền truy cập, thay đổi và xóa dữ liệu có được kiểm soát không?
- **Phương pháp tạo:** báo cáo được tạo tự động, nhập thủ công hay tổng hợp từ nhiều nguồn?
- **Tính đầy đủ:** có thể xác định toàn bộ tập dữ liệu và các bản ghi bị loại không?
- **Tính nhất quán:** dữ liệu có phù hợp với nguồn khác và kỳ trước không?
- **Khả năng tái lập:** người khác có thể lặp lại truy vấn hoặc kiểm tra không?

Ví dụ, báo cáo được xuất trực tiếp từ hệ thống có phân quyền và nhật ký truy cập thường dễ xác minh hơn bảng tính do một cá nhân tự tổng hợp. Tuy vậy, vẫn cần kiểm tra bộ lọc, thời điểm trích xuất và tính đầy đủ của nguồn.

### 9.1. Bằng chứng do đơn vị tự tạo

Bằng chứng do chính đơn vị vận hành kiểm soát tạo ra là nguồn quan trọng, nhưng người đánh giá cần xem khả năng thiên lệch hoặc thiếu độc lập. Có thể tăng độ tin cậy bằng:

- Đối chiếu với dữ liệu nguồn độc lập.
- Kiểm tra mẫu ngẫu nhiên.
- Quan sát hoặc thực hiện lại một bước.
- Xác nhận của người có thẩm quyền.
- Kiểm tra nhật ký thay đổi và quyền truy cập.

### 9.2. Bằng chứng từ bên thứ ba

Bằng chứng bên thứ ba có thể cung cấp góc nhìn độc lập, nhưng cần xác định phạm vi và thời kỳ. Một báo cáo chứng nhận hoặc bảo đảm có thể không bao phủ tất cả dịch vụ, địa điểm, hệ thống con hoặc thời gian mà tổ chức quan tâm.

Người sử dụng cần đọc phần phạm vi, ngoại lệ, ý kiến, kỳ kiểm tra và trách nhiệm của khách hàng trong báo cáo. Nếu có khoảng trống, tổ chức cần bổ sung bằng chứng hoặc kiểm soát riêng.

## 10. Thu thập và kiểm tra bằng chứng

### 10.1. Xác định tập hợp và mẫu

Trước khi chọn mẫu, cần biết tổng thể là gì: tất cả tài khoản, tất cả thay đổi, tất cả cảnh báo hay tất cả lần sao lưu trong kỳ. Nếu không có tổng thể đáng tin, mẫu có thể không đại diện.

Phương pháp chọn mẫu có thể gồm:

- Chọn ngẫu nhiên để giảm thiên lệch lựa chọn.
- Chọn theo rủi ro đối với giao dịch hoặc tài sản trọng yếu.
- Chọn theo thời gian để bao phủ đầu kỳ, giữa kỳ và cuối kỳ.
- Chọn các trường hợp ngoại lệ, thất bại hoặc quá hạn.
- Kiểm tra toàn bộ khi tổng thể nhỏ hoặc hậu quả sai lệch rất lớn.

Phương pháp và kích thước mẫu cần phù hợp mục tiêu, mức rủi ro, tần suất kiểm soát và phương pháp đánh giá. Không có một cỡ mẫu cố định phù hợp với mọi kiểm soát.

### 10.2. Kiểm tra bằng chứng

Với mỗi mẫu, người đánh giá có thể:

1. Xác định bản ghi có thuộc tổng thể và kỳ đánh giá không.
2. Kiểm tra nguồn, thời điểm và mã định danh.
3. Đối chiếu với tiêu chí hoặc yêu cầu kiểm soát.
4. Xác minh người thực hiện và người phê duyệt.
5. Kiểm tra kết quả và các ngoại lệ.
6. Xác minh hành động khắc phục đã hoàn tất nếu có.
7. Ghi kết quả, giới hạn và tham chiếu bằng chứng.

### 10.3. Phỏng vấn, quan sát và thực hiện lại

Bằng chứng tài liệu có thể được bổ sung bằng:

- **Inquiry:** hỏi người vận hành về cách thực hiện và xử lý ngoại lệ.
- **Observation:** quan sát hoạt động kiểm soát tại thời điểm diễn ra.
- **Inspection:** kiểm tra tài liệu, nhật ký, cấu hình và hồ sơ.
- **Reperformance:** tự thực hiện lại bước kiểm tra hoặc đối chiếu để xác nhận kết quả.

Phỏng vấn một mình thường không đủ để chứng minh kiểm soát vận hành liên tục. Quan sát chỉ cho thấy hoạt động tại thời điểm quan sát; cần kết hợp hồ sơ kỳ trước hoặc dữ liệu khác khi đánh giá cả kỳ.

### 10.4. Xử lý bằng chứng thiếu hoặc không nhất quán

Nếu bằng chứng không đầy đủ, không rõ nguồn hoặc mâu thuẫn với dữ liệu khác:

- Ghi rõ nội dung thiếu và ảnh hưởng đến kết luận.
- Yêu cầu đơn vị cung cấp dữ liệu nguồn hoặc giải thích.
- Đối chiếu với nguồn độc lập nếu có.
- Mở rộng mẫu hoặc thực hiện lại phép kiểm tra khi phù hợp.
- Ghi nhận ngoại lệ hoặc phát hiện nếu tiêu chí không được đáp ứng.
- Không tự điền giá trị thiếu hoặc coi thiếu bằng chứng là đã đạt.

Thiếu bằng chứng không phải lúc nào cũng chứng minh kiểm soát không được thực hiện. Tuy nhiên, tổ chức không thể khẳng định hiệu lực nếu không có cơ sở kiểm chứng đủ phù hợp.

## 11. Tính toàn vẹn, bảo mật và lưu giữ bằng chứng

Bằng chứng kiểm soát có thể chứa thông tin nhạy cảm: danh sách tài khoản, địa chỉ mạng, lỗ hổng, dữ liệu khách hàng, hồ sơ nhân sự, chi phí sự cố và thông tin nhà cung cấp. Vì vậy, việc quản lý bằng chứng cũng cần được kiểm soát.

### 11.1. Phân loại và giới hạn truy cập

- Phân loại bằng chứng theo mức độ nhạy cảm.
- Chỉ cấp quyền cho người có nhu cầu công việc.
- Tách quyền tạo, xác nhận, phê duyệt và xóa khi phù hợp.
- Dùng kho lưu trữ được phê duyệt và có kiểm soát truy cập.
- Không chia sẻ dữ liệu cá nhân hoặc thông tin bảo mật vượt mục đích.
- Ghi nhận truy cập, tải xuống và thay đổi khi cần.

### 11.2. Bảo vệ tính toàn vẹn

Tùy loại dữ liệu, tổ chức có thể dùng:

- Nhật ký chỉ ghi thêm hoặc kho lưu trữ chống sửa đổi.
- Phân quyền chặt chẽ và xác thực mạnh.
- Dấu thời gian và nhật ký truy cập.
- Hash hoặc chữ ký số để phát hiện thay đổi.
- Sao lưu và kiểm tra khả năng khôi phục.
- Quy trình phê duyệt khi chỉnh sửa hoặc hủy hồ sơ.

Hash có thể giúp phát hiện dữ liệu thay đổi so với giá trị đã ghi nhận, nhưng không tự chứng minh nguồn ban đầu đáng tin hoặc người tạo có thẩm quyền. Cần kết hợp với kiểm soát nguồn và chuỗi lưu giữ.

### 11.3. Chuỗi lưu giữ (chain of custody)

Với bằng chứng có thể phục vụ điều tra hoặc tranh chấp, cần ghi ai thu thập, thời điểm, nguồn, cách trích xuất, nơi lưu, lần bàn giao và người nhận. Việc này giúp chứng minh bằng chứng không bị thay đổi ngoài kiểm soát trong quá trình xử lý.

### 11.4. Thời hạn lưu giữ

Thời hạn lưu cần căn cứ:

- Chính sách quản lý hồ sơ của tổ chức.
- Nghĩa vụ pháp lý và quy định áp dụng.
- Điều khoản hợp đồng.
- Nhu cầu kiểm toán, điều tra và quản lý rủi ro.
- Mục đích xử lý dữ liệu cá nhân.
- Yêu cầu bảo toàn hồ sơ khi có tranh chấp hoặc điều tra.

Không nên lưu mọi bằng chứng vô thời hạn. Khi hết mục đích và thời hạn hợp lệ, cần hủy an toàn hoặc ẩn danh theo quy trình. Trường hợp có legal hold hoặc yêu cầu bảo toàn, phải tạm dừng việc hủy theo chỉ thị có thẩm quyền.

## 12. Quản lý bằng chứng trong hệ thống và kho lưu trữ

Một kho bằng chứng cần giúp người dùng tìm, kiểm tra và truy xuất hồ sơ mà không làm mất ngữ cảnh.

### 12.1. Metadata nên có

| Trường | Ý nghĩa |
| --- | --- |
| Evidence ID | Mã tham chiếu duy nhất |
| Evidence title | Tên mô tả ngắn |
| Control ID | Kiểm soát liên quan |
| Risk ID / Scenario ID | Rủi ro và kịch bản liên quan |
| Evidence type | Thiết kế, triển khai, vận hành, kết quả hoặc giám sát |
| Source system | Hệ thống hoặc người tạo |
| Scope | Tài sản, đơn vị, tài khoản hoặc quy trình |
| Period covered | Kỳ mà bằng chứng phản ánh |
| Created/extracted date | Ngày tạo hoặc trích xuất |
| Owner/collector | Người chịu trách nhiệm và người thu thập |
| Reviewer/approver | Người kiểm tra hoặc xác nhận |
| Method/filter | Cách tạo, truy vấn hoặc chọn mẫu |
| Classification | Mức phân loại thông tin |
| Retention date | Ngày hoặc quy tắc hết hạn lưu |
| Version/hash | Phiên bản hoặc dấu kiểm tra toàn vẹn nếu áp dụng |
| Location/reference | Vị trí hoặc đường dẫn tham chiếu |
| Status | Đang thu thập, đã xác minh, thiếu, hết hạn hoặc đã lưu trữ |

### 12.2. Đặt tên và tổ chức thư mục

Quy ước đặt tên nên nhất quán, có mã kiểm soát, kỳ và loại bằng chứng. Ví dụ:

~~~text
EV-AC-PRIV-2026-Q2-access-review.xlsx
EV-CHG-BASE-2026-04-change-sample.pdf
EV-BKP-RESTORE-2026-Q2-test-report.pdf
~~~

Tên trên chỉ minh họa. Không nên đưa dữ liệu cá nhân hoặc thông tin nhạy cảm vào tên tệp. Cần tránh tên chung như final.xlsx, evidence-new.pdf hoặc screenshot1.png vì khó truy xuất và dễ nhầm phiên bản.

### 12.3. Phiên bản và lịch sử

Nếu bằng chứng được cập nhật hoặc bổ sung, cần lưu lịch sử phiên bản hoặc hồ sơ thay đổi. Không nên ghi đè bản đã được sử dụng cho một kết luận kiểm toán mà không giữ bản gốc và lý do sửa.

Nếu phát hiện bằng chứng sai, cần đánh dấu, ghi lý do, người xác nhận và cung cấp bản thay thế. Bản cũ có thể cần được giữ để giải thích lịch sử đánh giá.

## 13. Bằng chứng và đánh giá hiệu lực kiểm soát

Bằng chứng là cơ sở để đánh giá hiệu lực, nhưng cần áp dụng tiêu chí phù hợp.

### 13.1. Đánh giá design effectiveness

Câu hỏi:

- Kiểm soát có xử lý đúng nguyên nhân hoặc sự kiện trong kịch bản không?
- Mục tiêu, phạm vi và trách nhiệm có rõ không?
- Tần suất và tiêu chí có phù hợp với mức rủi ro không?
- Có cơ chế xử lý ngoại lệ và thất bại không?
- Có sự phân tách nhiệm vụ phù hợp không?

Bằng chứng thường gồm chính sách, quy trình, thiết kế, ma trận trách nhiệm và hồ sơ phê duyệt.

### 13.2. Đánh giá implementation

Câu hỏi:

- Kiểm soát đã được cấu hình hoặc đưa vào sử dụng chưa?
- Phạm vi thực tế có khớp với phạm vi yêu cầu không?
- Có tài sản, tài khoản hoặc đơn vị nào bị bỏ sót không?
- Người vận hành có được cấp quyền và hướng dẫn phù hợp không?

Bằng chứng thường gồm cấu hình, danh sách tài sản, kết quả triển khai và nghiệm thu.

### 13.3. Đánh giá operating effectiveness

Câu hỏi:

- Kiểm soát có được thực hiện đúng tần suất trong kỳ không?
- Người thực hiện và người phê duyệt có đúng vai trò không?
- Các ngoại lệ có được phát hiện và xử lý không?
- Kết quả có được xác minh và lưu lại không?
- Có bằng chứng cho thấy kiểm soát hoạt động nhất quán không?

Bằng chứng thường gồm hồ sơ từng lần thực hiện, nhật ký, ticket, kết quả kiểm tra và hành động khắc phục.

### 13.4. Bằng chứng và mức residual risk

Nếu tổ chức đánh giá residual risk thấp hơn inherent risk vì có kiểm soát, cần bằng chứng cho thấy kiểm soát thực sự hoạt động và ảnh hưởng đến likelihood hoặc impact. Ví dụ, báo cáo MFA chỉ chứng minh cấu hình trong phạm vi được báo cáo; cần đối chiếu với danh sách tài khoản để xác định mức bao phủ. Một báo cáo backup thành công không chứng minh dữ liệu có thể phục hồi; cần kết quả kiểm thử restore.

Nếu bằng chứng thiếu, lỗi thời hoặc không đáng tin, mức giảm rủi ro cần được xem xét thận trọng. Không nên giảm điểm chỉ vì kiểm soát đã được mua, cấu hình hoặc mô tả trong chính sách.

## 14. Bằng chứng trong các hoạt động quản trị rủi ro

Control evidence liên kết với nhiều bước trong vòng đời quản lý rủi ro:

| Hoạt động | Bằng chứng điển hình | Giá trị quản trị |
| --- | --- | --- |
| Nhận diện rủi ro | Báo cáo sự cố, phát hiện, đánh giá tài sản, threat intelligence | Giải thích nguồn và cơ sở hình thành kịch bản |
| Đánh giá rủi ro | Dữ liệu, giả định, phương pháp và kết quả đánh giá | Cho phép tái dựng likelihood, impact và mức rủi ro |
| Xử lý rủi ro | Kế hoạch, phê duyệt, ticket, kết quả triển khai | Theo dõi hành động và tiến độ |
| Đánh giá residual risk | Báo cáo kiểm tra kiểm soát, ngoại lệ và kết quả thử nghiệm | Xác minh mức rủi ro sau kiểm soát |
| Chấp nhận rủi ro | Hồ sơ trình, phân tích, quyết định và điều kiện | Chứng minh thẩm quyền và căn cứ chấp nhận |
| Quản lý ngoại lệ | Đề nghị, ngày hiệu lực/hết hạn, kiểm soát bù đắp và gia hạn | Theo dõi sai lệch có thời hạn |
| Giám sát | Dashboard, cảnh báo, review và chỉ số | Nhận biết thay đổi và quá hạn |
| Kiểm toán | Chương trình kiểm tra, mẫu, kết quả và phát hiện | Cung cấp cơ sở đánh giá độc lập |

## 15. Vai trò và trách nhiệm quản lý bằng chứng

| Vai trò | Trách nhiệm |
| --- | --- |
| Control owner | Xác định bằng chứng cần có, bảo đảm kiểm soát được thực hiện và hồ sơ được lưu |
| Control operator | Tạo hoặc thu thập hồ sơ hoạt động, ghi nhận kết quả và ngoại lệ |
| Evidence owner | Chịu trách nhiệm về nguồn, chất lượng, quyền truy cập và lưu giữ bằng chứng |
| Risk owner | Sử dụng bằng chứng để đánh giá rủi ro và quyết định xử lý |
| GRC/risk management | Định nghĩa chuẩn, theo dõi tình trạng bằng chứng và liên kết với risk register |
| IT/System owner | Bảo đảm nguồn dữ liệu, nhật ký, quyền truy cập và khả năng trích xuất |
| Legal/Privacy/Compliance | Tư vấn quyền sử dụng, bảo vệ, lưu giữ và chia sẻ dữ liệu |
| Internal control/assurance | Kiểm tra thiết kế, vận hành và mức đầy đủ của hồ sơ |
| Internal audit | Đánh giá độc lập và lưu bằng chứng kiểm toán theo quy trình |
| Approver/management | Xem xét kết quả, chấp nhận rủi ro hoặc yêu cầu hành động theo thẩm quyền |

Người tạo bằng chứng, người xác nhận và người đánh giá có thể là các vai trò khác nhau. Với kiểm soát trọng yếu, cần xem xét phân tách nhiệm vụ để giảm nguy cơ tự tạo, tự xác nhận và tự kết luận mà không có kiểm tra độc lập.

## 16. Chỉ số theo dõi chất lượng bằng chứng

Tổ chức có thể theo dõi một số chỉ số:

| Chỉ số | Ý nghĩa | Câu hỏi |
| --- | --- | --- |
| Evidence coverage | Tỷ lệ kiểm soát có đủ bằng chứng theo yêu cầu | Có kiểm soát nào không có hồ sơ cần thiết? |
| Evidence completeness | Tỷ lệ hồ sơ đáp ứng các trường bắt buộc | Hồ sơ có thiếu kỳ, phạm vi, owner hoặc kết quả không? |
| Evidence timeliness | Tỷ lệ bằng chứng được tạo/lưu đúng hạn | Có chậm trễ trong ghi nhận không? |
| Evidence rejection rate | Tỷ lệ bằng chứng bị từ chối do không phù hợp hoặc thiếu | Chất lượng thu thập có vấn đề gì? |
| Traceability rate | Tỷ lệ bằng chứng liên kết được với Control ID/Risk ID | Có thể truy xuất từ rủi ro đến hồ sơ không? |
| Overdue evidence requests | Số yêu cầu bằng chứng quá hạn | Đơn vị nào cần hỗ trợ hoặc chuyển cấp? |
| Stale evidence count | Số hồ sơ đã quá kỳ hoặc không còn phản ánh trạng thái hiện tại | Có đang dùng dữ liệu lỗi thời không? |
| Remediation evidence closure | Tỷ lệ hành động có bằng chứng xác minh hoàn tất | Khắc phục có được kiểm tra lại không? |

Chỉ số cần có định nghĩa, mẫu số, kỳ báo cáo, nguồn và chủ sở hữu. Không nên tối ưu tỷ lệ hồ sơ được tải lên nếu chất lượng và tính liên quan không được kiểm tra.

## 17. Những sai lầm thường gặp

- **Coi chính sách là bằng chứng vận hành.** Chính sách cho thấy yêu cầu, chưa chứng minh hoạt động đã được thực hiện.
- **Lưu tệp nhưng không có ngữ cảnh.** Không biết tệp liên quan đến kiểm soát, kỳ, phạm vi hay người tạo nào.
- **Dùng ảnh chụp màn hình làm bằng chứng duy nhất.** Ảnh có thể thiếu nguồn, thời điểm, phạm vi và khả năng xác minh.
- **Không đối chiếu với tổng thể.** Một báo cáo mẫu không chứng minh tất cả tài sản thuộc phạm vi đã được bao phủ.
- **Dùng bằng chứng ngoài kỳ.** Hồ sơ cũ không phản ánh hoạt động trong kỳ đánh giá hiện tại.
- **Nhầm cấu hình với hiệu lực.** Công cụ đã bật không chứng minh cảnh báo được xử lý hoặc kiểm soát đạt mục tiêu.
- **Thiếu lịch sử chỉnh sửa.** Bản ghi bị ghi đè khiến không thể tái dựng quyết định.
- **Không bảo vệ bằng chứng.** Người không có thẩm quyền có thể xem, sửa hoặc xóa hồ sơ.
- **Lưu quá nhiều dữ liệu nhạy cảm.** Thu thập vượt mục đích làm tăng rủi ro riêng tư và chi phí quản lý.
- **Không ghi nhận bằng chứng thiếu.** Khoảng trống bị che khuất và kết luận trở nên thiếu căn cứ.
- **Dùng xác nhận miệng thay cho hồ sơ trọng yếu.** Không có cơ sở độc lập để kiểm tra.
- **Không liên kết với risk register.** Bằng chứng tồn tại nhưng không hỗ trợ đánh giá hoặc quyết định rủi ro.
- **Đóng hành động khi chỉ có cam kết.** Chưa có bằng chứng xác minh kết quả khắc phục.
- **Chỉ đo số lượng tệp.** Không phản ánh độ tin cậy, đầy đủ và khả năng truy xuất.

## 18. Tự kiểm tra một bộ control evidence

Khi chuẩn bị hoặc rà soát bằng chứng kiểm soát, hãy tự hỏi:

1. Bằng chứng gắn với mục tiêu kiểm soát và kịch bản rủi ro nào?
2. Nó chứng minh thiết kế, triển khai, vận hành hay kết quả?
3. Nguồn tạo, người chịu trách nhiệm và thời điểm có xác định được không?
4. Kỳ và phạm vi có khớp với mục tiêu đánh giá không?
5. Có đối chiếu với tổng thể tài sản, tài khoản hoặc giao dịch không?
6. Dữ liệu có đầy đủ, chính xác, xác thực và toàn vẹn không?
7. Phương pháp trích xuất, bộ lọc và cách chọn mẫu có thể tái lập không?
8. Người đánh giá có hiểu ngữ cảnh và tiêu chí không?
9. Ngoại lệ, sai lệch và hành động khắc phục có được ghi nhận không?
10. Bằng chứng có liên kết đến Control ID, Risk ID và kỳ đánh giá không?
11. Quyền truy cập, phân loại và thời hạn lưu có phù hợp không?
12. Có lịch sử phiên bản và thay đổi cần thiết không?
13. Có thể truy xuất từ kết luận về kiểm soát về hồ sơ nguồn không?
14. Bằng chứng có đủ cơ sở để hỗ trợ kết luận về residual risk không?

Nếu chưa trả lời rõ, cần ghi nhận khoảng trống và yêu cầu bổ sung hoặc thực hiện kiểm tra khác. Không nên kết luận kiểm soát hiệu quả chỉ dựa trên một hồ sơ thiếu nguồn hoặc không đúng phạm vi.

## Kết luận

Control evidence là thông tin và hồ sơ có thể kiểm chứng để chứng minh kiểm soát được thiết kế, triển khai và vận hành như thế nào. Bằng chứng có thể là chính sách, cấu hình, nhật ký, báo cáo, ticket, kết quả thử nghiệm hoặc hồ sơ rà soát; mỗi loại cần được sử dụng đúng mục đích và kỳ đánh giá.

Bằng chứng tốt phải liên quan, đầy đủ, chính xác, xác thực, toàn vẹn, kịp thời và có thể truy xuất. Tổ chức cần quản lý bằng chứng theo vòng đời từ xác định nhu cầu, thu thập, xác minh, lưu trữ, sử dụng đến lưu giữ hoặc hủy an toàn. Khi bằng chứng được liên kết với mục tiêu kiểm soát, Risk ID, Control ID, chủ sở hữu và kết quả xử lý, tổ chức có thể đánh giá hiệu lực một cách có căn cứ, cập nhật residual risk và giải trình quyết định trước quản lý cũng như kiểm toán.
