# Control frequency

Control frequency (tần suất thực hiện kiểm soát) xác định kiểm soát được thực hiện liên tục, theo từng giao dịch, khi có sự kiện kích hoạt hoặc theo một chu kỳ thời gian cụ thể. Tần suất quyết định khoảng thời gian một rủi ro có thể tồn tại mà chưa được kiểm soát, thời điểm sai lệch được phát hiện hoặc ngăn chặn, khối lượng công việc của người vận hành và lượng bằng chứng cần lưu. Vì vậy, tần suất là một thuộc tính quan trọng của thiết kế kiểm soát, cần được lựa chọn dựa trên mục tiêu, kịch bản rủi ro, tốc độ thay đổi và khả năng vận hành.

Trong chương trình SECURITY_GOVERNANCE_RISK, tần suất kiểm soát phải gắn với tài sản, risk scenario, control objective, control owner, phạm vi và tiêu chí hiệu lực. Một kiểm soát có thiết kế phù hợp nhưng thực hiện quá thưa có thể để lại khoảng phơi nhiễm dài. Ngược lại, thực hiện quá dày có thể tạo chi phí, cảnh báo nhiễu và khiến người vận hành bỏ qua bước quan trọng. Tần suất tốt là tần suất đủ kịp thời để đạt mục tiêu kiểm soát, có thể duy trì và có bằng chứng chứng minh việc thực hiện.

## 1. Control frequency là gì?

Control frequency là nhịp thực hiện một hoạt động kiểm soát trong phạm vi được xác định. Nó có thể được mô tả theo thời gian, theo giao dịch hoặc theo sự kiện. Ví dụ:

- Mỗi lần người dùng đăng nhập từ xa, hệ thống yêu cầu MFA.
- Mỗi yêu cầu thay đổi cấu hình production phải được phê duyệt trước khi triển khai.
- Hằng ngày, hệ thống đối chiếu các bản sao lưu với trạng thái hoàn thành.
- Hằng tuần, control owner rà soát cảnh báo truy cập đặc quyền chưa được xử lý.
- Hằng tháng, chủ sở hữu dữ liệu xác nhận danh sách người có quyền truy cập kho dữ liệu nhạy cảm.
- Khi nhân viên nghỉ việc hoặc chuyển vị trí, quyền truy cập phải được điều chỉnh theo sự kiện nhân sự.

Tần suất cần nêu rõ **khi nào**, **bao lâu một lần**, **trên phạm vi nào** và **ai chịu trách nhiệm**. Cụm từ “định kỳ” hoặc “thường xuyên” không đủ rõ nếu không có chu kỳ hoặc điều kiện kích hoạt cụ thể.

### 1.1. Tần suất không phải là tên của control

“Rà soát quyền truy cập” mô tả hoạt động kiểm soát. “Hằng tháng” mô tả tần suất. “Control owner IAM” mô tả trách nhiệm. “Báo cáo rà soát có xác nhận và ticket thu hồi” mô tả bằng chứng. Một control description hoàn chỉnh cần kết hợp các thông tin này.

| Thuộc tính | Câu hỏi | Ví dụ |
|---|---|---|
| Control objective | Kết quả cần đạt là gì? | Chỉ người có nhu cầu hợp lệ mới truy cập dữ liệu khách hàng |
| Control activity | Việc gì được thực hiện? | Rà soát danh sách quyền và thu hồi quyền không còn phù hợp |
| Frequency | Khi nào hoặc bao lâu một lần? | Hằng tháng và khi có thay đổi vai trò |
| Scope | Áp dụng cho ai hoặc tài sản nào? | Tài khoản người dùng và tài khoản đặc quyền của CRM production |
| Owner / operator | Ai chịu trách nhiệm và ai thực hiện? | Data owner chịu trách nhiệm; IAM operator lập báo cáo |
| Evidence | Làm sao chứng minh đã thực hiện? | Danh sách quyền, xác nhận của owner và ticket xử lý |

### 1.2. Tần suất ảnh hưởng đến khoảng phơi nhiễm

Với kiểm soát định kỳ, một sai lệch có thể xuất hiện ngay sau lần kiểm tra và chỉ được phát hiện ở lần kế tiếp. Nếu quyền truy cập sai được cấp ngay sau đợt rà soát hằng tháng, quyền đó có thể tồn tại gần một tháng trước lần kiểm tra tiếp theo, trừ khi có kiểm soát khác phát hiện sớm hơn.

Với kiểm soát theo từng giao dịch hoặc theo sự kiện, hoạt động được kiểm soát ngay tại điểm phát sinh. Ví dụ, phê duyệt trước khi thanh toán có thể ngăn giao dịch không hợp lệ được thực hiện. Tuy nhiên, cách này đòi hỏi hệ thống hoặc quy trình nhận biết đầy đủ mọi giao dịch thuộc phạm vi.

## 2. Phân biệt control frequency với các tần suất liên quan

Trong thực tế, nhiều loại tần suất thường bị dùng lẫn nhau. Cần tách biệt để tránh ghi một lịch kiểm thử thay cho lịch thực hiện kiểm soát.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Control execution frequency | Tần suất hoạt động kiểm soát được thực hiện | Hằng ngày đối chiếu trạng thái backup |
| Monitoring frequency | Tần suất quan sát trạng thái hoặc chỉ số của control/risk | Dashboard cập nhật mỗi 5 phút |
| Control testing frequency | Tần suất kiểm tra độc lập hoặc tự đánh giá hiệu lực control | Lấy mẫu kiểm tra hằng quý |
| Review frequency | Tần suất rà soát lại thiết kế, phạm vi hoặc nhu cầu kiểm soát | Rà soát control khi kiến trúc thay đổi và tối thiểu mỗi năm |
| Reporting frequency | Tần suất tổng hợp và báo cáo kết quả | Báo cáo ngoại lệ kiểm soát hằng tháng |
| Risk assessment frequency | Tần suất đánh giá lại likelihood, impact hoặc risk rating | Đánh giá lại sau sự cố trọng yếu hoặc theo chu kỳ |

Ví dụ, một hệ thống có thể thực thi MFA ở mỗi lần đăng nhập, giám sát sự kiện đăng nhập liên tục, kiểm thử cấu hình MFA hằng quý và báo cáo mức bao phủ MFA hằng tháng. Đây là bốn lịch khác nhau. Việc kiểm thử hằng quý không có nghĩa MFA chỉ được thực hiện hằng quý.

### 2.1. Continuous control và continuous monitoring

Continuous control là kiểm soát được áp dụng liên tục hoặc tại mọi lần phát sinh điều kiện thuộc phạm vi, chẳng hạn policy engine tự động từ chối một yêu cầu không đáp ứng. Continuous monitoring là việc quan sát trạng thái hoặc sự kiện liên tục để phát hiện thay đổi, sai lệch hay dấu hiệu bất thường. Một control có thể chạy liên tục nhưng không được giám sát đầy đủ; ngược lại, hệ thống có thể giám sát liên tục một quy trình mà hoạt động kiểm soát vẫn chỉ được thực hiện theo lịch.

### 2.2. Thực hiện theo lịch và thực hiện theo sự kiện

Kiểm soát theo lịch chạy vào những thời điểm hoặc chu kỳ xác định. Kiểm soát theo sự kiện được kích hoạt khi có thay đổi hoặc điều kiện cụ thể, ví dụ nhân viên nghỉ việc, tài sản mới được đưa vào vận hành, nhà cung cấp thay đổi quyền truy cập hoặc phát hiện lỗ hổng nghiêm trọng. Nhiều control cần kết hợp cả hai: rà soát định kỳ để kiểm tra tổng thể và rà soát theo sự kiện để phản ứng kịp thời.

## 3. Các mô hình tần suất kiểm soát

Không phải control nào cũng phù hợp với lịch theo ngày hoặc tháng. Có thể lựa chọn một hoặc kết hợp nhiều mô hình dưới đây.

| Mô hình | Mô tả | Ví dụ phù hợp | Điểm cần chú ý |
|---|---|---|---|
| Continuous / always-on | Cơ chế thực thi hoặc đánh giá liên tục | Policy enforcement, chặn cấu hình không an toàn | Cần giám sát lỗi, khả năng bypass và phụ thuộc nền tảng |
| Per transaction / per request | Thực hiện mỗi lần giao dịch hoặc yêu cầu phát sinh | Phê duyệt thanh toán, kiểm tra quyền trước khi truy cập | Phải bao phủ mọi luồng giao dịch và xử lý lỗi an toàn |
| Event-driven | Kích hoạt khi có sự kiện xác định | Thu hồi quyền khi nhân viên nghỉ việc | Phải nhận sự kiện đầy đủ và có SLA xử lý |
| Real-time / near real-time | Xử lý ngay hoặc gần thời điểm sự kiện | Kiểm tra token, chặn truy cập bất thường | Cần định nghĩa độ trễ chấp nhận được |
| Batch | Xử lý tập hợp theo lô | Đối chiếu giao dịch hoặc danh sách tài khoản mỗi đêm | Độ trễ phụ thuộc thời điểm gom và chạy batch |
| Daily | Thực hiện mỗi ngày hoặc mỗi ngày làm việc | Kiểm tra job quan trọng, rà soát cảnh báo ưu tiên cao | Phải xác định ngày nghỉ và giờ hoàn thành |
| Weekly | Thực hiện hằng tuần | Rà soát hàng đợi ngoại lệ hoặc quyền tạm thời | Có thể không phù hợp với quyền có tác động tức thời lớn |
| Monthly | Thực hiện hằng tháng | Xác nhận quyền truy cập theo vai trò | Cần xác định ngày chốt dữ liệu và thời hạn phản hồi |
| Quarterly | Thực hiện mỗi quý | Rà soát control owner, kiểm tra một số cấu hình ít biến động | Có thể quá thưa với tài sản hoặc rủi ro thay đổi nhanh |
| Annual | Thực hiện hằng năm | Xem xét lại chính sách hoặc đánh giá tổng thể | Không thay thế các hoạt động kiểm soát vận hành thường xuyên |
| Ad hoc / on demand | Thực hiện khi có yêu cầu hoặc dấu hiệu cụ thể | Đánh giá trước một thay đổi đặc biệt | Cần quy định ai được kích hoạt và thời hạn đáp ứng |

Các chu kỳ trên là cách mô tả, không phải lịch chuẩn bắt buộc. Tổ chức phải chọn dựa trên rủi ro, yêu cầu bên ngoài, tốc độ thay đổi và năng lực vận hành.

## 4. Các yếu tố quyết định tần suất

Tần suất cần được thiết kế theo rủi ro và mục tiêu kiểm soát. Một control có thể cần thực hiện mỗi giao dịch với hệ thống thanh toán, trong khi một control khác chỉ cần rà soát theo quý nếu tài sản ít thay đổi và có các lớp bảo vệ khác.

### 4.1. Mức độ nghiêm trọng của rủi ro

Nếu một sai lệch có thể gây hậu quả lớn, ảnh hưởng dữ liệu nhạy cảm, dịch vụ trọng yếu hoặc nghĩa vụ bắt buộc, khoảng thời gian chưa phát hiện sai lệch cần được giới hạn chặt. Điều này thường dẫn đến thực thi theo giao dịch, theo sự kiện hoặc chu kỳ ngắn hơn.

### 4.2. Tốc độ thay đổi của đối tượng được kiểm soát

Quyền truy cập, cấu hình cloud, tài khoản nhà cung cấp và API có thể thay đổi liên tục. Một danh mục tài sản ít biến động có thể phù hợp với rà soát theo tháng hoặc quý nếu có cơ chế cập nhật sự kiện. Tần suất cần phản ánh tốc độ thay đổi thực tế, không chỉ dựa vào lịch cố định.

### 4.3. Tốc độ phát sinh và mức độ phơi nhiễm

Nếu hàng nghìn giao dịch phát sinh mỗi ngày, kiểm soát theo mẫu hoặc theo lô cần được đánh giá xem có bỏ sót sự kiện quan trọng hay không. Với hành động có thể gây thiệt hại ngay, kiểm tra trước hoặc tại thời điểm giao dịch thường phù hợp hơn kiểm tra sau một tuần.

### 4.4. Khả năng phát hiện bằng các kiểm soát khác

Một kiểm soát định kỳ có thể được hỗ trợ bởi giám sát liên tục hoặc cảnh báo theo sự kiện. Khi các lớp phát hiện đáng tin cậy và có phản ứng nhanh, tổ chức có thể đánh giá lại chu kỳ của một số hoạt động thủ công. Tuy nhiên, không nên kéo dài tần suất chỉ dựa trên giả định rằng một dashboard đang hoạt động; cần có bằng chứng cảnh báo được xử lý và bao phủ đúng phạm vi.

### 4.5. Yêu cầu pháp lý, quy định và hợp đồng

Một số yêu cầu bên ngoài quy định rõ chu kỳ, thời hạn hoặc sự kiện phải thực hiện. Các yêu cầu này là giới hạn tối thiểu cần tuân thủ. Lịch nội bộ có thể chặt hơn dựa trên rủi ro nhưng không được làm chậm hoặc thay thế nghĩa vụ bắt buộc.

### 4.6. Đặc tính của control

Một số control tự động được thực thi mỗi khi sự kiện xảy ra; một số control cần người xem xét và phán đoán. Tần suất của hoạt động thủ công phải tính đến thời gian chuẩn bị, khối lượng hồ sơ, thời gian phê duyệt và khả năng bố trí người thay thế.

### 4.7. Khả năng vận hành và chi phí

Chu kỳ quá dày có thể tiêu tốn nguồn lực, tạo thao tác hình thức hoặc làm giảm chất lượng rà soát. Cần xem xét tự động hóa, phân tầng theo mức rủi ro, lấy mẫu có căn cứ hoặc phân bổ trách nhiệm để duy trì tính khả thi. Không nên giảm tần suất chỉ để tiết kiệm nếu rủi ro còn lại vượt giới hạn chấp nhận.

### 4.8. Lịch sử sự cố và kết quả kiểm thử

Nếu control thường xuyên phát hiện sai lệch, có nhiều ngoại lệ hoặc từng thất bại, cần xem xét tăng tần suất, thay đổi trigger hoặc thiết kế lại control. Nếu nhiều kỳ liên tiếp không phát hiện sai lệch, điều đó không tự động chứng minh có thể giảm tần suất; cần xác minh chất lượng kiểm tra, phạm vi và khả năng phát hiện.

### 4.9. Phụ thuộc và thời gian phản ứng

Nếu control phụ thuộc nhà cung cấp, batch job, nguồn dữ liệu hoặc người phê duyệt, lịch thực hiện phải tính đến độ trễ của các phụ thuộc. Với kiểm soát theo sự kiện, cần quy định thời gian tối đa từ lúc sự kiện phát sinh đến lúc hoàn thành hành động.

## 5. Quy trình lựa chọn control frequency

Một quy trình có cấu trúc giúp tần suất được chọn có căn cứ và có thể giải thích.

```mermaid
flowchart TD
    A[Xác định mục tiêu và risk scenario] --> B[Mô tả control activity và phạm vi]
    B --> C[Xác định thời điểm cần phòng ngừa hoặc phát hiện]
    C --> D[Đánh giá tốc độ thay đổi và mức phơi nhiễm]
    D --> E[Xem xét nghĩa vụ, phụ thuộc và năng lực vận hành]
    E --> F[Chọn mô hình và chu kỳ thực hiện]
    F --> G[Đặt SLA, owner và bằng chứng]
    G --> H[Kiểm thử tính kịp thời và tính khả thi]
    H --> I[Phê duyệt và triển khai]
    I --> J[Theo dõi kết quả và rà soát tần suất]
    J --> D
```

### 5.1. Bước 1 – Xác định mục tiêu và kịch bản

Ghi rõ tài sản, mục tiêu, nguyên nhân, sự kiện và hậu quả. Tần suất phải phục vụ một mục tiêu cụ thể, chẳng hạn ngăn cấp quyền trái phép trước khi người dùng truy cập hoặc phát hiện tài khoản không còn phù hợp trong thời gian giới hạn.

### 5.2. Bước 2 – Mô tả hoạt động kiểm soát

Xác định hành động cụ thể, điểm thực thi, đối tượng, phạm vi và đầu ra. Nếu chưa biết chính xác control kiểm tra điều gì, rất khó chọn tần suất hợp lý.

### 5.3. Bước 3 – Xác định thời điểm can thiệp cần thiết

Hỏi liệu control phải ngăn sự kiện trước khi xảy ra, kiểm tra ngay tại giao dịch, phản ứng khi có thay đổi hay rà soát một trạng thái đã tồn tại. Xác định độ trễ tối đa mà tổ chức có thể chấp nhận trước khi sai lệch tạo ra hậu quả.

### 5.4. Bước 4 – Đánh giá biến động và khối lượng

Ước lượng số lượng giao dịch, số lần thay đổi, tốc độ cấp quyền, số tài sản và tần suất phát sinh sự kiện. Dữ liệu lịch sử có thể giúp xác định khung giờ cao điểm, chu kỳ biến động hoặc thời điểm cần rà soát.

### 5.5. Bước 5 – Xem xét nghĩa vụ và lớp kiểm soát khác

Xác định yêu cầu bắt buộc, control phụ thuộc, giám sát, cảnh báo và response. Tần suất của một control không nên được thiết kế tách rời khỏi các lớp khác trong control framework.

### 5.6. Bước 6 – Chọn cadence và trigger

Chọn thực hiện liên tục, theo giao dịch, theo sự kiện, theo batch hoặc theo lịch. Nếu dùng lịch, xác định rõ chu kỳ, ngày chốt, thời hạn hoàn tất và cách xử lý ngày nghỉ. Nếu dùng sự kiện, xác định nguồn phát sự kiện, điều kiện kích hoạt, SLA và cơ chế xử lý khi không nhận được sự kiện.

### 5.7. Bước 7 – Xác định owner, SLA và bằng chứng

Chỉ định người chịu trách nhiệm, người thực hiện, người dự phòng và cấp chuyển tiếp. Xác định thời gian tối đa để hoàn thành, bằng chứng bắt buộc, nơi lưu trữ và cách xác minh.

### 5.8. Bước 8 – Kiểm thử và phê duyệt

Kiểm thử xem tần suất có đủ nhanh để đạt mục tiêu, có bao phủ toàn bộ đối tượng và có khả năng thực hiện ổn định không. Phê duyệt cần ghi căn cứ, giả định và ngày rà soát lại.

### 5.9. Bước 9 – Theo dõi và điều chỉnh

Theo dõi tỷ lệ hoàn thành đúng hạn, sai lệch phát hiện, thời gian xử lý, khối lượng công việc và các trường hợp bỏ sót. Điều chỉnh khi rủi ro, tài sản, kiến trúc, nghĩa vụ hoặc hiệu lực control thay đổi.

## 6. Chọn tần suất theo loại hoạt động kiểm soát

Một số dạng hoạt động có đặc điểm tần suất điển hình. Đây là gợi ý thiết kế, cần điều chỉnh theo rủi ro và phạm vi thực tế.

| Hoạt động | Tần suất thường phù hợp để xem xét | Lý do và điều kiện |
|---|---|---|
| Xác thực người dùng | Mỗi lần truy cập hoặc khi rủi ro phiên thay đổi | Kiểm tra tại điểm truy cập để ngăn truy cập trái phép |
| Phê duyệt giao dịch nhạy cảm | Mỗi giao dịch trước khi thực hiện | Ngăn giao dịch không hợp lệ trước khi tạo hậu quả |
| Cấp hoặc thay đổi quyền | Mỗi yêu cầu cấp quyền và mỗi sự kiện thay đổi nhân sự/vai trò | Quyền cần phù hợp ngay tại thời điểm thay đổi |
| Rà soát quyền truy cập | Theo chu kỳ dựa trên mức độ trọng yếu, kèm trigger khi thay đổi | Phát hiện quyền tồn đọng hoặc không còn nhu cầu |
| Quản lý cấu hình an toàn | Tự động kiểm tra liên tục hoặc theo mỗi thay đổi; rà soát định kỳ | Cấu hình có thể thay đổi nhanh và drift sau triển khai |
| Phê duyệt thay đổi production | Mỗi thay đổi trước triển khai | Kiểm soát tại thời điểm thay đổi |
| Quản lý bản vá | Theo mức độ nghiêm trọng và thời hạn xử lý; đánh giá lại khi có cảnh báo mới | Mức phơi nhiễm và threat thay đổi theo thời gian |
| Rà soát log và cảnh báo | Liên tục hoặc theo SLA dựa trên mức độ cảnh báo | Giảm thời gian phát hiện và phản ứng |
| Xác nhận backup | Theo từng job; kiểm tra kết quả tổng hợp theo ngày hoặc chu kỳ phù hợp | Cần biết ngay khi job thất bại để xử lý trước cửa sổ backup tiếp theo |
| Kiểm thử restore | Theo lịch và sau thay đổi trọng yếu | Chứng minh khả năng khôi phục, không chỉ xác nhận backup job thành công |
| Đánh giá nhà cung cấp | Trước khi sử dụng, khi thay đổi trọng yếu và theo chu kỳ dựa trên rủi ro | Rủi ro thay đổi theo dịch vụ, dữ liệu và mức phụ thuộc |
| Đào tạo nhận thức | Khi onboarding, khi thay đổi vai trò và định kỳ theo chương trình | Kiến thức cần được duy trì và cập nhật |

Không nên áp dụng cùng một chu kỳ cho mọi tài khoản, tài sản hoặc nhà cung cấp. Có thể phân tầng theo criticality, mức nhạy cảm dữ liệu, quyền đặc quyền, mức phơi nhiễm Internet và lịch sử sai lệch.

## 7. Tần suất theo rủi ro và mức độ trọng yếu

Một cách tiếp cận thực tế là phân tầng đối tượng và chọn cadence tương ứng, sau đó xác nhận bằng dữ liệu vận hành. Bảng dưới đây chỉ minh họa cách suy nghĩ, không phải lịch bắt buộc:

| Nhóm đối tượng | Đặc điểm | Cách thiết kế tần suất có thể xem xét |
|---|---|---|
| Rất trọng yếu | Dữ liệu nhạy cảm, quyền quản trị, dịch vụ thiết yếu hoặc tác động nghiêm trọng | Kiểm soát tại mỗi lần truy cập/giao dịch hoặc theo sự kiện; giám sát liên tục; rà soát ngắn chu kỳ |
| Trọng yếu | Ảnh hưởng đáng kể đến hoạt động hoặc khách hàng | Theo sự kiện kết hợp lịch định kỳ; rà soát và kiểm thử thường xuyên hơn tài sản thông thường |
| Thông thường | Tác động hạn chế, biến động vừa phải | Chu kỳ định kỳ phù hợp với thay đổi và các lớp kiểm soát khác |
| Thấp / ít biến động | Tài sản ít nhạy cảm, phạm vi nhỏ, có thể phục hồi dễ dàng | Chu kỳ dài hơn có thể phù hợp nếu có trigger khi thay đổi và bằng chứng về mức rủi ro |

### 7.1. Tăng tần suất khi có dấu hiệu bất thường

Các trigger có thể yêu cầu tăng tần suất hoặc rà soát ngay:

- Phát hiện incident, near miss hoặc control failure.
- Tài sản được phân loại lại thành trọng yếu hoặc xử lý dữ liệu nhạy cảm hơn.
- Quyền đặc quyền hoặc phạm vi truy cập tăng.
- Có thay đổi lớn về kiến trúc, nhà cung cấp hoặc luồng dữ liệu.
- Xuất hiện threat hoặc vulnerability mới có mức độ nghiêm trọng cao.
- Control liên tục phát hiện sai lệch hoặc có tỷ lệ quá hạn tăng.
- Nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu khách hàng thay đổi.

### 7.2. Giảm tần suất cần có căn cứ

Có thể xem xét giảm chu kỳ nếu đối tượng ít biến động hơn, kiểm soát tự động đáng tin cậy hơn, dữ liệu cho thấy sai lệch thấp trong thời gian đủ dài và rủi ro còn lại vẫn trong giới hạn. Quyết định phải có đánh giá tác động, phê duyệt và ngày rà soát lại. Không nên giảm chỉ vì nhiều kỳ liên tiếp không phát hiện vấn đề nếu chất lượng kiểm tra hoặc phạm vi chưa được xác minh.

## 8. Thiết kế lịch cho kiểm soát theo sự kiện

Kiểm soát theo sự kiện thường bị bỏ sót vì tài liệu chỉ ghi tên trigger mà không mô tả cách nhận, xử lý và chứng minh sự kiện.

Một thiết kế event-driven cần xác định:

- **Event source:** hệ thống hoặc vai trò tạo sự kiện.
- **Trigger condition:** điều kiện cụ thể khiến control phải chạy.
- **Detection / receipt time:** thời điểm tổ chức nhận biết sự kiện.
- **Execution SLA:** thời gian tối đa để hoàn thành kiểm soát.
- **Owner / fallback:** người xử lý và người thay thế khi không sẵn sàng.
- **Failure handling:** cách xử lý khi event bị mất, trễ hoặc trùng lặp.
- **Evidence:** event ID, thời gian nhận, thời gian xử lý, kết quả và ngoại lệ.

Ví dụ, khi HR xác nhận nhân viên nghỉ việc, hệ thống IAM nhận sự kiện và thu hồi quyền trong thời hạn quy định. Cần kiểm tra cả tài khoản trực tiếp, tài khoản đặc quyền, token, phiên đăng nhập và quyền ở các ứng dụng tích hợp. Nếu nguồn HR không gửi sự kiện, tổ chức cần có đối soát độc lập để phát hiện tài khoản còn hoạt động.

### 8.1. Sự kiện phải có SLA rõ ràng

“Thu hồi ngay khi nhân viên nghỉ việc” có thể không đủ rõ. Cần xác định thời điểm bắt đầu tính SLA, ví dụ thời điểm HR xác nhận ngày chấm dứt, thời điểm nhận thông báo hay thời điểm kết thúc ca làm việc; đồng thời xác định thời hạn tối đa, múi giờ và cách xử lý sự kiện ngoài giờ.

### 8.2. Kiểm soát theo sự kiện vẫn cần đối soát định kỳ

Event-driven control có thể bỏ sót nếu nguồn sự kiện không đầy đủ hoặc tích hợp bị lỗi. Đối soát định kỳ giữa danh sách nhân sự, tài khoản và quyền truy cập giúp phát hiện sự kiện chưa được xử lý. Đây là lớp bổ sung, không phải lý do để bỏ qua SLA xử lý sự kiện.

## 9. Tần suất thủ công, bán tự động và tự động

Mức độ tự động hóa ảnh hưởng đến khả năng thực hiện control thường xuyên, nhưng không tự động chứng minh hiệu lực.

| Cách thực hiện | Đặc điểm | Ưu điểm | Rủi ro cần quản lý |
|---|---|---|---|
| Manual | Con người thực hiện theo lịch hoặc sự kiện | Linh hoạt, xử lý được bối cảnh và ngoại lệ phức tạp | Trễ hạn, bỏ sót, sai sót, phụ thuộc nhân sự |
| Semi-automated | Hệ thống thu thập và kiểm tra, người dùng xem xét hoặc phê duyệt | Giảm thao tác và giữ được phán đoán của con người | Người duyệt có thể không xem kỹ; dữ liệu đầu vào có thể sai |
| Automated | Hệ thống thực thi quy tắc hoặc hành động tự động | Nhất quán, nhanh và có thể chạy theo từng sự kiện | Lỗi cấu hình lan rộng, phụ thuộc nền tảng, khó xử lý ngoại lệ |

Với control tự động, cần xác định tần suất chạy của job, thời điểm cập nhật dữ liệu, độ trễ, retry, cơ chế xử lý lỗi và người nhận cảnh báo. Một job chạy mỗi giờ nhưng dữ liệu đầu vào chỉ đồng bộ mỗi ngày thực chất không tạo ra kiểm soát theo giờ trên dữ liệu mới.

## 10. Xác định SLA, thời điểm hoàn thành và ngày đến hạn

Tần suất chỉ có thể kiểm chứng khi tổ chức định nghĩa thời điểm bắt đầu và kết thúc của mỗi lần thực hiện.

### 10.1. Định nghĩa cửa sổ thực hiện

Ví dụ, “hằng ngày” có thể nghĩa là mỗi ngày theo lịch, mỗi ngày làm việc hoặc mỗi chu kỳ 24 giờ. “Hằng tháng” có thể là ngày làm việc cuối cùng của tháng, ngày cố định hoặc trong vòng N ngày kể từ ngày chốt dữ liệu. Cần ghi rõ cách tính để tránh các đơn vị thực hiện khác nhau.

### 10.2. Phân biệt frequency với completion SLA

Frequency xác định control phải chạy bao lâu một lần. Completion SLA xác định một lần thực hiện phải hoàn thành trong bao lâu kể từ mốc bắt đầu. Ví dụ, sự kiện cấp quyền phát sinh ngay khi có yêu cầu; control phải được phê duyệt trước khi quyền được cấp. Một lịch rà soát hằng tháng có thể có SLA hoàn tất trong năm ngày làm việc kể từ ngày chốt danh sách.

### 10.3. Xử lý ngày nghỉ và trường hợp đặc biệt

Quy định cần xác định:

- Ngày làm việc, ngày nghỉ và lịch theo múi giờ nào.
- Nếu ngày đến hạn rơi vào ngày nghỉ thì chuyển trước hay sau ngày nghỉ.
- Cách xử lý sự kiện ngoài giờ hoặc trong thời gian bảo trì.
- Người thay thế khi owner vắng mặt.
- Cơ chế khẩn cấp và phê duyệt hồi tố nếu chính sách cho phép.
- Cách ghi nhận lần thực hiện bị bỏ lỡ hoặc hoàn thành muộn.

Không nên âm thầm dời ngày đến hạn khi control không được thực hiện. Mọi ngoại lệ về lịch cần có lý do, người chấp thuận và bằng chứng.

## 11. Bằng chứng về tần suất thực hiện

Bằng chứng phải cho biết control đã được thực hiện đúng chu kỳ, trên đúng phạm vi, bởi đúng người và tạo ra kết quả gì.

Một bản ghi thực hiện có thể bao gồm:

| Trường | Nội dung |
|---|---|
| Control ID | Mã định danh kiểm soát |
| Execution ID | Mã của lần thực hiện cụ thể |
| Scheduled period | Kỳ hoặc sự kiện cần được kiểm soát |
| Scope / population | Đối tượng được kiểm tra hoặc xử lý |
| Trigger / start time | Sự kiện hoặc thời điểm bắt đầu |
| Due time / SLA | Hạn hoàn thành |
| Completion time | Thời điểm hoàn thành thực tế |
| Operator / approver | Người thực hiện và người phê duyệt nếu có |
| Result | Pass, fail, exception, partial hoặc trạng thái được định nghĩa |
| Exception / finding | Sai lệch phát hiện và mã liên kết |
| Evidence reference | Liên kết đến log, báo cáo, ticket hoặc biên bản |
| Review / sign-off | Xác nhận của owner hoặc người kiểm tra |

Ví dụ, bằng chứng rà soát quyền hằng tháng cần có danh sách đầy đủ tài khoản tại ngày chốt, xác nhận của data owner, các quyền bị từ chối hoặc cần thu hồi, ticket xử lý, ngày hoàn thành và người xác nhận. Một email “đã rà soát xong” không đủ nếu không cho biết phạm vi và kết quả.

### 11.1. Tính toàn vẹn của bằng chứng

Bằng chứng cần được lưu tại nơi có kiểm soát truy cập, thời hạn lưu giữ và lịch sử thay đổi. Với log tự động, cần bảo vệ đồng hồ hệ thống, quyền quản trị và tính toàn vẹn của nguồn. Với bằng chứng thủ công, cần xác định người lập, người phê duyệt và thời điểm.

## 12. Chỉ số đánh giá việc thực hiện theo tần suất

Chỉ số giúp xác định control có chạy đúng lịch và có tạo kết quả hữu ích hay không. Cần kết hợp chỉ số đúng hạn với chất lượng và phạm vi.

| Chỉ số | Cách hiểu hoặc công thức | Ý nghĩa |
|---|---|---|
| On-time execution rate | Số lần hoàn thành đúng hạn / tổng số lần đến hạn | Đo kỷ luật thực hiện |
| Missed execution rate | Số lần không thực hiện / tổng số lần đến hạn | Phát hiện khoảng trống kiểm soát |
| Late execution rate | Số lần hoàn thành sau SLA / tổng số lần đến hạn | Đo độ trễ |
| Average completion delay | Tổng thời gian trễ / số lần trễ | Đo mức chậm trung bình |
| Event response time | Thời gian từ lúc nhận event đến khi control hoàn thành | Đo khả năng phản ứng theo sự kiện |
| Scope coverage | Số đối tượng được kiểm soát / tổng số đối tượng thuộc phạm vi | Phát hiện bỏ sót population |
| Exception rate | Số trường hợp ngoại lệ / số lần hoặc đối tượng được kiểm soát | Theo dõi sai lệch và nhu cầu điều chỉnh |
| Evidence completeness | Số lần có đủ bằng chứng / tổng số lần thực hiện | Đo khả năng chứng minh |
| Control failure rate | Số lần kiểm soát không đạt / tổng số lần thực hiện | Đo kết quả kiểm soát |

### 12.1. Ví dụ tính on-time execution rate

Trong một quý, kiểm soát rà soát quyền phải thực hiện ba lần, mỗi lần trên toàn bộ tài khoản CRM production. Hai lần hoàn thành trong SLA; một lần hoàn thành trễ hai ngày.


\[
\text{On-time execution rate} = \frac{2}{3} \times 100\% = 66.7\%
\]

Chỉ số cho thấy lịch thực hiện chưa được đáp ứng đầy đủ. Tuy nhiên, cần xem xét thêm lần rà soát bị trễ có làm quyền không phù hợp tồn tại lâu hơn hay không, phạm vi có đầy đủ và sai lệch phát hiện có được xử lý không. Không nên chỉ nhìn tỷ lệ đúng hạn mà bỏ qua chất lượng kiểm soát.

### 12.2. Theo dõi xu hướng và phân tầng

Nên phân tích theo control owner, loại tài sản, mức criticality, loại control và đơn vị. Tỷ lệ hoàn thành chung 98% có thể che giấu việc một control trọng yếu luôn trễ. Dashboard nên thể hiện số lần bỏ lỡ, tuổi quá hạn, mức rủi ro liên quan và tình trạng hành động khắc phục.

## 13. Xử lý ngoại lệ và control không thực hiện đúng lịch

Một lần thực hiện bị bỏ lỡ hoặc trễ hạn cần được ghi nhận và đánh giá tác động, không được xóa khỏi số liệu để giữ KPI.

Quy trình xử lý nên gồm:

1. Ghi nhận kỳ hoặc sự kiện bị bỏ lỡ, thời điểm phát hiện và phạm vi.
2. Xác định nguyên nhân: thiếu nhân sự, lỗi job, nguồn dữ liệu, phụ thuộc, lịch không khả thi hoặc lỗi thiết kế.
3. Đánh giá khoảng phơi nhiễm và risk scenario có thể bị ảnh hưởng.
4. Thực hiện kiểm soát bù hoặc hành động tức thời nếu cần.
5. Thông báo risk owner và cấp quản lý theo ngưỡng.
6. Hoàn thành hoạt động bị bỏ lỡ nếu vẫn còn giá trị, nhưng ghi đúng thời điểm thực tế.
7. Phân tích nguyên nhân gốc và cập nhật kế hoạch, nguồn lực hoặc thiết kế.
8. Theo dõi đến khi hành động khắc phục được xác minh.

### 13.1. Không thực hiện bù bằng cách ghi lùi ngày

Nếu control được thực hiện trễ, bằng chứng phải phản ánh ngày thực hiện thật. Không được ghi ngày như thể hoạt động đã diễn ra đúng hạn. Việc hoàn thành bù có thể giảm rủi ro tiếp diễn nhưng không xóa sự kiện kiểm soát bị bỏ lỡ.

### 13.2. Khi nào cần chuyển cấp?

Chuyển cấp khi control trọng yếu bị bỏ lỡ, sai lệch có thể gây hậu quả nghiêm trọng, cùng một control trễ lặp lại, nguồn dữ liệu không sẵn sàng hoặc owner không phản hồi. Cần xác định ngưỡng chuyển cấp, người nhận và thời hạn phản hồi trong quy trình.

## 14. Ví dụ xuyên suốt: tần suất rà soát quyền truy cập CRM

Một tổ chức sử dụng CRM lưu dữ liệu khách hàng. Nhân viên, nhà cung cấp và tài khoản tích hợp có quyền khác nhau. Mục tiêu kiểm soát là bảo đảm quyền truy cập còn phù hợp với nhiệm vụ và được thu hồi khi không còn nhu cầu.

### 14.1. Kịch bản và control objective

**Risk scenario:** Do quyền truy cập không được cập nhật khi nhân viên chuyển vị trí hoặc nhà cung cấp kết thúc hợp đồng, người không còn nhu cầu có thể tiếp tục truy cập và trích xuất dữ liệu khách hàng.

**Control objective:** Mọi quyền truy cập CRM phải phù hợp với vai trò, được phê duyệt và được thu hồi trong thời hạn quy định khi có thay đổi.

### 14.2. Thiết kế tần suất nhiều lớp

| Hoạt động | Tần suất / trigger | Lý do |
|---|---|---|
| Phê duyệt cấp quyền | Mỗi yêu cầu, trước khi cấp | Ngăn quyền không có căn cứ ngay tại điểm cấp |
| Điều chỉnh quyền | Mỗi sự kiện chuyển vị trí hoặc thay đổi nhiệm vụ | Tránh quyền cũ tiếp tục tồn tại |
| Thu hồi quyền | Khi nghỉ việc, kết thúc hợp đồng hoặc không còn nhu cầu, theo SLA | Giảm thời gian tài khoản còn hoạt động |
| Rà soát quyền người dùng | Hằng tháng hoặc chu kỳ được phê duyệt theo mức rủi ro | Phát hiện quyền tồn đọng và sai lệch không được kích hoạt bởi event |
| Rà soát tài khoản đặc quyền | Chu kỳ ngắn hơn và theo sự kiện thay đổi | Quyền có tác động lớn cần kiểm tra chặt hơn |
| Đối soát tài khoản | Hằng ngày hoặc theo lịch phù hợp với dữ liệu nguồn | Phát hiện tài khoản không khớp với danh sách nhân sự/nhà cung cấp |

Các chu kỳ cụ thể phải được xác nhận từ risk assessment, số lượng tài khoản, khả năng tích hợp HR/IAM và nghĩa vụ. Bảng thể hiện cách phối hợp giữa kiểm soát theo giao dịch, theo sự kiện và định kỳ.

### 14.3. Xác định SLA và bằng chứng

Yêu cầu cấp quyền phải được phê duyệt trước khi cấp. Sự kiện nghỉ việc phải tạo ticket thu hồi, lưu thời điểm nhận sự kiện và thời điểm hoàn thành. Rà soát hằng tháng cần lưu population đầy đủ, xác nhận của owner và các ticket xử lý quyền không phù hợp.

### 14.4. Rà soát lại tần suất

Nếu phát hiện nhiều quyền tồn đọng giữa hai kỳ rà soát, có thể cần tăng tần suất, cải thiện event integration hoặc bổ sung đối soát tự động. Nếu quyền thay đổi rất ít nhưng nguồn HR/IAM đáng tin cậy và trigger được xử lý kịp thời, tổ chức có thể xem xét chu kỳ rà soát tổng thể khác, với điều kiện có căn cứ và phê duyệt.

## 15. Sai lầm thường gặp khi thiết kế control frequency

- **Chỉ ghi “định kỳ”:** không xác định chu kỳ, mốc bắt đầu và hạn hoàn thành.
- **Dùng cùng tần suất cho mọi tài sản:** bỏ qua criticality, dữ liệu và tốc độ thay đổi.
- **Nhầm lịch kiểm thử với lịch thực hiện:** kiểm thử hằng quý không có nghĩa control chỉ cần chạy hằng quý.
- **Chỉ dùng lịch định kỳ cho sự kiện tức thời:** quyền không bị thu hồi kịp khi nhân viên nghỉ việc hoặc chuyển vai trò.
- **Không xác định SLA:** biết event đã xảy ra nhưng không biết bao lâu phải xử lý.
- **Không tính ngày nghỉ và múi giờ:** các đơn vị hiểu ngày đến hạn khác nhau.
- **Giả định tự động hóa là liên tục:** job chạy theo giờ nhưng dữ liệu nguồn cập nhật mỗi ngày.
- **Không kiểm tra population:** báo cáo đúng hạn nhưng bỏ sót một nhóm tài khoản hoặc tài sản.
- **Tăng tần suất nhưng không tăng năng lực:** tạo backlog và thực hiện hình thức.
- **Giảm tần suất chỉ vì không phát hiện lỗi:** bỏ qua giới hạn của phương pháp kiểm tra.
- **Không ghi nhận lần bỏ lỡ:** làm sai KPI và che giấu khoảng phơi nhiễm.
- **Không rà soát khi rủi ro thay đổi:** lịch cũ tiếp tục áp dụng dù tài sản hoặc threat đã khác.

## 16. Tự kiểm tra thiết kế tần suất

Khi xây dựng hoặc rà soát một control, hãy tự hỏi:

- Control objective và risk scenario đã được xác định rõ chưa?
- Control phải chạy theo giao dịch, theo sự kiện, liên tục hay theo lịch?
- Tần suất có giới hạn khoảng phơi nhiễm ở mức chấp nhận được không?
- Tốc độ thay đổi của tài sản, quyền, cấu hình và dữ liệu đã được xem xét chưa?
- Có nghĩa vụ pháp lý, hợp đồng hoặc SLA quy định thời hạn không?
- Đã phân biệt execution frequency, monitoring frequency và testing frequency chưa?
- Trigger, nguồn sự kiện, SLA, múi giờ và ngày nghỉ có rõ không?
- Phạm vi và population được kiểm soát có thể xác minh không?
- Owner, operator, người thay thế và cơ chế chuyển cấp đã được chỉ định chưa?
- Có bằng chứng cho từng lần thực hiện và lịch sử các lần bị bỏ lỡ không?
- Tần suất có khả thi với nguồn lực và khối lượng công việc không?
- Có điều kiện tăng, giảm hoặc rà soát lại tần suất khi rủi ro thay đổi không?

## 17. Bài tập áp dụng

Một doanh nghiệp có hệ thống CRM với 1.200 tài khoản người dùng, 35 tài khoản đặc quyền và 18 tài khoản nhà cung cấp. Hiện tại, quyền truy cập được rà soát mỗi quý. Trong hai quý gần nhất, tổ chức phát hiện một số tài khoản nhân viên đã chuyển vị trí vẫn giữ quyền cũ; hai tài khoản nhà cung cấp tiếp tục hoạt động sau khi hợp đồng kết thúc. Hệ thống IAM có thể nhận sự kiện từ HR nhưng chưa tích hợp với quy trình kết thúc hợp đồng nhà cung cấp.

Hãy thực hiện:

1. Xác định risk scenario và control objective của hoạt động rà soát quyền.
2. Phân biệt hoạt động nào cần thực hiện theo từng yêu cầu, theo sự kiện và theo lịch.
3. Đề xuất tần suất phù hợp cho tài khoản thông thường, tài khoản đặc quyền và tài khoản nhà cung cấp; nêu căn cứ.
4. Xác định event source, trigger và SLA cho sự kiện nhân viên chuyển vị trí hoặc nghỉ việc.
5. Đề xuất cách kiểm soát tài khoản nhà cung cấp khi chưa có tích hợp tự động.
6. Nêu bằng chứng cần lưu cho mỗi lần thực hiện và cách đo on-time execution rate.
7. Đề xuất trigger để tăng tần suất hoặc chuyển cấp khi phát hiện quyền tồn đọng.
8. Giải thích cách đánh giá lại tần suất sau khi tích hợp IAM với hệ thống quản lý nhà cung cấp.

Một phương án tốt cần kết hợp phê duyệt trước khi cấp, xử lý theo sự kiện khi thay đổi nhân sự/hợp đồng và rà soát định kỳ để phát hiện các trường hợp event bị bỏ sót. Cần xác định SLA và bằng chứng cho từng luồng.

Control frequency là một quyết định thiết kế ảnh hưởng trực tiếp đến thời gian rủi ro có thể tồn tại trước khi được ngăn chặn hoặc xử lý. Khi tần suất được lựa chọn dựa trên mục tiêu, mức độ trọng yếu, tốc độ thay đổi, nghĩa vụ và năng lực vận hành, tổ chức có thể cân bằng giữa tính kịp thời và khả năng duy trì. Việc ghi rõ chu kỳ, trigger, SLA, phạm vi, owner và bằng chứng giúp kiểm soát có thể kiểm chứng, hỗ trợ đánh giá hiệu lực và điều chỉnh khi bối cảnh rủi ro thay đổi.
