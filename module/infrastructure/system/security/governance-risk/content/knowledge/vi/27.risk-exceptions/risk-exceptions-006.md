# Theo dõi ngoại lệ

Trong quản trị an ninh thông tin, đôi khi một hệ thống hoặc quy trình chưa thể đáp ứng đầy đủ chính sách, tiêu chuẩn hay yêu cầu kiểm soát của tổ chức. Nguyên nhân có thể là giới hạn kỹ thuật, phụ thuộc nhà cung cấp, yêu cầu vận hành, kế hoạch chuyển đổi hoặc chi phí triển khai. Tổ chức có thể xem xét cấp **ngoại lệ rủi ro (risk exception)** trong phạm vi và thời hạn được phê duyệt, kèm các biện pháp kiểm soát thay thế phù hợp.

Ngoại lệ chỉ có ý nghĩa quản trị khi được theo dõi trong suốt thời gian hiệu lực. Nếu tổ chức chỉ phê duyệt rồi lưu hồ sơ, ngoại lệ có thể bị quên, kéo dài quá hạn hoặc trở thành cách vận hành mặc định. Theo dõi ngoại lệ giúp xác nhận điều kiện được phê duyệt vẫn được đáp ứng, kiểm soát bù trừ còn hiệu lực, rủi ro không vượt giới hạn và kế hoạch khắc phục đang tiến triển.

Bài học tập trung vào cách tổ chức quản lý ngoại lệ từ lúc được phê duyệt đến khi đóng, gia hạn hoặc thu hồi. Nội dung đặt trong phạm vi SECURITY_GOVERNANCE_RISK: nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó và theo dõi rủi ro còn lại. Hồ sơ theo dõi cần phân định trách nhiệm và lưu bằng chứng đủ để hỗ trợ quyết định quản lý, kiểm toán.

## 1. Ngoại lệ rủi ro và mục đích theo dõi

**Ngoại lệ rủi ro** là sự chấp thuận có thẩm quyền cho phép một tài sản, hệ thống, quy trình hoặc hoạt động tạm thời không đáp ứng một yêu cầu kiểm soát, chính sách hoặc tiêu chuẩn đã xác định. Ngoại lệ thường được áp dụng trong phạm vi cụ thể, có lý do, điều kiện, thời hạn và người chịu trách nhiệm.

Ví dụ:

- Một máy chủ cũ chưa thể nâng cấp ngay vì ứng dụng phụ thuộc phiên bản hệ điều hành hiện tại.
- Một nhóm vận hành cần quyền truy cập đặc biệt trong thời gian xử lý sự cố hoặc chuyển đổi hệ thống.
- Một nhà cung cấp chưa hoàn thành một yêu cầu bảo mật trong thời gian hợp đồng chuyển tiếp.
- Một ứng dụng chưa thể áp dụng xác thực đa yếu tố do giới hạn kỹ thuật, trong khi tổ chức đang triển khai giải pháp thay thế.

Ngoại lệ không xóa bỏ yêu cầu gốc. Nó ghi nhận rằng tổ chức cho phép một sai khác có kiểm soát trong điều kiện đã phê duyệt. Rủi ro phát sinh từ sai khác đó cần được đánh giá, chấp nhận theo đúng thẩm quyền và theo dõi cho đến khi ngoại lệ kết thúc.

Theo dõi ngoại lệ nhằm bảo đảm:

1. Phạm vi, lý do và thời hạn vẫn đúng với quyết định đã phê duyệt.
2. Các biện pháp kiểm soát bù trừ được triển khai và vận hành.
3. Mức rủi ro còn lại vẫn nằm trong giới hạn được chấp nhận.
4. Kế hoạch khắc phục có tiến độ, người phụ trách và bằng chứng.
5. Các mốc rà soát, cảnh báo và chuyển cấp được thực hiện đúng hạn.
6. Ngoại lệ được đóng, gia hạn hoặc thu hồi dựa trên đánh giá mới.

Một ngoại lệ có thời hạn nhưng không có người theo dõi sẽ dễ trở thành ngoại lệ vô thời hạn. Vì vậy, theo dõi là một phần của quyết định phê duyệt, không phải công việc hành chính tùy chọn.

## 2. Phân biệt ngoại lệ, chấp nhận rủi ro và miễn trừ

Các khái niệm này có liên hệ nhưng có mục đích khác nhau. Tổ chức cần định nghĩa nhất quán trong chính sách.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Ngoại lệ (exception) | Cho phép sai khác khỏi một yêu cầu cụ thể trong phạm vi và thời hạn xác định | Cho phép máy chủ chưa nâng cấp trong sáu tuần |
| Chấp nhận rủi ro (risk acceptance) | Quyết định có thẩm quyền tiếp tục hoạt động với phần rủi ro đã được đánh giá | Chấp nhận rủi ro còn lại của hệ thống sau khi áp dụng kiểm soát |
| Miễn trừ (waiver) | Thuật ngữ chính sách dùng để chỉ việc miễn áp dụng một yêu cầu trong điều kiện nhất định; phạm vi và thời hạn tùy quy định nội bộ | Miễn một tiêu chí kiểm soát cho loại hệ thống đã được xác định |
| Kiểm soát bù trừ (compensating control) | Biện pháp thay thế hoặc bổ sung nhằm giảm khả năng hoặc tác động của rủi ro do yêu cầu gốc chưa được đáp ứng | Cô lập mạng, giới hạn truy cập và tăng giám sát trong khi chờ nâng cấp |
| Kế hoạch khắc phục (remediation plan) | Công việc và mốc thời gian để đưa hệ thống trở lại đáp ứng yêu cầu | Nâng cấp nền tảng và kiểm thử trước ngày hết hạn |

Một ngoại lệ thường kéo theo quyết định chấp nhận phần rủi ro còn lại, nhưng hai quyết định không hoàn toàn đồng nhất. Ngoại lệ mô tả yêu cầu nào được phép sai khác; chấp nhận rủi ro xác nhận ai có thẩm quyền đồng ý với phần rủi ro phát sinh. Hồ sơ có thể kết hợp hai nội dung nhưng cần thể hiện rõ cả hai.

Miễn trừ không nên được dùng như cách bỏ qua yêu cầu không giới hạn. Nếu chính sách nội bộ cho phép miễn trừ, quy trình vẫn cần xác định người phê duyệt, căn cứ, phạm vi, thời hạn và cơ chế xem xét lại.

Kiểm soát bù trừ không làm cho yêu cầu gốc tự động được đáp ứng. Nó chỉ giúp giảm rủi ro trong thời gian ngoại lệ tồn tại. Khi ngoại lệ kết thúc, tổ chức cần xác minh yêu cầu gốc đã được đáp ứng hoặc có quyết định quản lý mới theo đúng chính sách.

## 3. Vòng đời của một ngoại lệ

Một quy trình theo dõi tốt cần bao quát toàn bộ vòng đời:

\`\`\`text
Yêu cầu ngoại lệ
      |
      v
Đánh giá và đề xuất
      |
      v
Phê duyệt hoặc từ chối
      |
      v
Đăng ký và triển khai điều kiện
      |
      v
Theo dõi định kỳ / theo sự kiện
      |
      +------> Rủi ro tăng hoặc kiểm soát mất hiệu lực
      |                  |
      |                  v
      |             Chuyển cấp / thu hồi / xử lý khẩn cấp
      |
      v
Đánh giá trước ngày hết hạn
      |
      +------> Đóng ngoại lệ
      |
      +------> Gia hạn có căn cứ và phê duyệt mới
      |
      +------> Thu hồi hoặc thay đổi phạm vi
\`\`\`

Có thể chia vòng đời thành các trạng thái sau:

| Trạng thái | Ý nghĩa | Điều kiện chuyển trạng thái |
|---|---|---|
| Draft | Yêu cầu đang được chuẩn bị | Hoàn tất thông tin và gửi đánh giá |
| Under review | Đang đánh giá rủi ro và kiểm soát | Có kết luận và đề xuất trình phê duyệt |
| Approved | Đã được phê duyệt, chờ hoặc đang đáp ứng điều kiện bắt đầu | Các điều kiện khởi động đã được xác minh |
| Active | Ngoại lệ đang có hiệu lực | Theo dõi theo lịch và theo sự kiện |
| At risk | Có dấu hiệu vi phạm điều kiện, tiến độ hoặc ngưỡng rủi ro | Chuyển cấp và có hành động xử lý |
| Expired | Đã quá ngày hết hiệu lực mà chưa có quyết định mới | Dừng ngoại lệ hoặc xử lý theo quy trình khẩn cấp |
| Renewal pending | Đang xem xét gia hạn trước khi hết hạn | Phê duyệt mới hoặc từ chối gia hạn |
| Closed | Ngoại lệ đã kết thúc và hồ sơ được hoàn tất | Xác minh điều kiện đóng và lưu bằng chứng |
| Revoked | Ngoại lệ bị thu hồi trước hạn | Thông báo, thực hiện biện pháp cần thiết và xác minh trạng thái |

Tên trạng thái có thể khác nhau giữa các công cụ. Điều quan trọng là định nghĩa rõ ý nghĩa, người được phép thay đổi trạng thái và bằng chứng cần có cho mỗi lần chuyển.

Không nên tự động chuyển ngoại lệ sang Active chỉ vì đã có chữ ký phê duyệt nếu các điều kiện bắt đầu chưa được hoàn thành. Tương tự, không nên đánh dấu Closed chỉ vì ngày hết hạn đã qua. Cần xác minh hệ thống đã trở lại tuân thủ, đã ngừng hoạt động hoặc đã có quyết định thay thế phù hợp.

## 4. Thiết lập hồ sơ theo dõi ngoại lệ

Mỗi ngoại lệ cần một mã định danh duy nhất để liên kết yêu cầu, đánh giá rủi ro, quyết định, bằng chứng và lịch sử xử lý. Hồ sơ tối thiểu nên có các trường sau:

| Nhóm thông tin | Trường cần ghi | Mục đích |
|---|---|---|
| Nhận diện | Mã ngoại lệ, tên, ngày yêu cầu | Tra cứu và liên kết hồ sơ |
| Phạm vi | Đơn vị, hệ thống, tài sản, môi trường, dữ liệu, địa điểm hoặc nhà cung cấp | Xác định ngoại lệ áp dụng ở đâu |
| Yêu cầu gốc | Chính sách, tiêu chuẩn, điều khoản hoặc kiểm soát chưa đáp ứng | Làm rõ sai khác được đề nghị |
| Lý do | Nguyên nhân, phụ thuộc, giới hạn kỹ thuật hoặc vận hành | Giải thích vì sao cần ngoại lệ |
| Rủi ro | Kịch bản, khả năng, tác động và mức rủi ro | Cung cấp căn cứ đánh giá |
| Kiểm soát bù trừ | Biện pháp, người vận hành, tần suất và bằng chứng | Giảm rủi ro trong thời gian ngoại lệ |
| Quyết định | Người phê duyệt, ngày, cấp thẩm quyền và điều kiện | Chứng minh phê duyệt hợp lệ |
| Thời hạn | Ngày hiệu lực, ngày hết hạn, ngày rà soát | Kiểm soát thời gian tồn tại |
| Khắc phục | Hành động, người phụ trách, mốc hoàn thành và phụ thuộc | Đưa hệ thống trở lại đáp ứng yêu cầu |
| Theo dõi | Chỉ báo, ngưỡng, tần suất, kết quả và người xác nhận | Phát hiện thay đổi và sai lệch |
| Lịch sử | Gia hạn, thay đổi phạm vi, sự cố, chuyển cấp, đóng hoặc thu hồi | Bảo toàn dấu vết quyết định |

Mô tả ngoại lệ cần đủ cụ thể để người đọc biết chính xác yêu cầu nào chưa được đáp ứng. “Máy chủ chưa an toàn” là quá rộng. “Máy chủ ứng dụng X tại môi trường sản xuất chưa áp dụng bản vá Y do phụ thuộc phiên bản thư viện Z; phạm vi ngoại lệ giới hạn ở hai máy chủ có mã tài sản A và B” sẽ dễ đánh giá và kiểm soát hơn.

Không nên gộp nhiều hệ thống, yêu cầu hoặc chủ sở hữu khác nhau vào một ngoại lệ chung nếu chúng có mức rủi ro và thời hạn khác nhau. Nếu một yêu cầu ngoại lệ bao gồm nhiều tài sản, cần liệt kê rõ từng tài sản và xác định cách theo dõi riêng khi điều kiện không giống nhau.

## 5. Xác định nội dung cần theo dõi

Theo dõi ngoại lệ cần bao gồm ít nhất bốn nhóm: rủi ro, kiểm soát bù trừ, tiến độ khắc phục và điều kiện phê duyệt.

### 5.1. Theo dõi rủi ro

Kiểm tra khả năng xảy ra, tác động và mức rủi ro còn lại có thay đổi không. Các yếu tố cần xem xét:

- Mối đe dọa hoặc kỹ thuật tấn công mới liên quan đến điểm yếu.
- Tài sản hoặc dữ liệu mới được đưa vào phạm vi.
- Mức độ phơi lộ mạng hoặc số lượng người dùng thay đổi.
- Xuất hiện sự cố, cảnh báo hoặc dấu hiệu khai thác.
- Tác động tiềm tàng tăng do hệ thống trở nên trọng yếu hơn.
- Khẩu vị, giới hạn hoặc nghĩa vụ của tổ chức thay đổi.

Nếu giả định ban đầu không còn đúng, cần đánh giá lại ngay cả khi chưa đến kỳ rà soát.

### 5.2. Theo dõi kiểm soát bù trừ

Mỗi kiểm soát bù trừ phải có cách xác minh. Ví dụ:

| Kiểm soát bù trừ | Bằng chứng có thể kiểm tra |
|---|---|
| Phân đoạn mạng | Cấu hình mạng, kết quả kiểm tra luồng truy cập và danh sách nguồn được phép |
| Giới hạn quyền quản trị | Danh sách tài khoản, kết quả rà soát quyền và nhật ký truy cập |
| Giám sát tăng cường | Cấu hình cảnh báo, báo cáo sự kiện, hồ sơ xử lý cảnh báo |
| Sao lưu thường xuyên | Nhật ký sao lưu, kết quả kiểm tra tính toàn vẹn và biên bản khôi phục |
| Hạn chế chức năng | Cấu hình ứng dụng, kiểm thử chức năng bị giới hạn và xác nhận của chủ sở hữu |
| Giám sát nhà cung cấp | Báo cáo dịch vụ, thông báo sự cố, biên bản rà soát và bằng chứng hợp đồng |

Cần kiểm tra cả thiết kế và vận hành. Một chính sách ghi rằng quyền được rà soát hằng tuần chưa chứng minh việc rà soát đã diễn ra. Bằng chứng cần thể hiện ngày thực hiện, người thực hiện, phạm vi và kết quả.

### 5.3. Theo dõi kế hoạch khắc phục

Một ngoại lệ thường được cấp vì tổ chức cần thời gian để đáp ứng yêu cầu. Vì vậy, tiến độ khắc phục là chỉ báo quan trọng.

Theo dõi:

- Công việc đã hoàn thành và công việc còn lại.
- Người chịu trách nhiệm và người phụ thuộc.
- Mốc kiểm thử, triển khai và nghiệm thu.
- Chi phí hoặc nguồn lực đã được bố trí.
- Nguyên nhân chậm tiến độ và ảnh hưởng đến ngày hết hạn.
- Bằng chứng xác nhận yêu cầu gốc đã được đáp ứng.

Nếu tiến độ bị trễ, chủ sở hữu ngoại lệ cần cập nhật rủi ro và đề xuất phương án. Việc gia hạn không nên trở thành cách xử lý mặc định cho một kế hoạch thiếu nguồn lực hoặc không có cam kết thực hiện.

### 5.4. Theo dõi điều kiện phê duyệt

Quyết định có thể kèm điều kiện như chỉ áp dụng cho một môi trường, không xử lý dữ liệu nhạy cảm, chỉ cho phép truy cập từ mạng quản trị hoặc phải rà soát quyền theo tuần. Mỗi điều kiện cần được chuyển thành mục kiểm tra có người phụ trách, thời hạn và bằng chứng.

Nếu một điều kiện bị vi phạm, trạng thái ngoại lệ cần được đánh giá lại. Vi phạm điều kiện có thể khiến cơ sở phê duyệt không còn hợp lệ.

## 6. Thiết kế lịch theo dõi và các mốc rà soát

Tần suất theo dõi cần dựa trên mức rủi ro, thời gian tồn tại, tốc độ thay đổi và hiệu lực của kiểm soát. Không phải mọi ngoại lệ đều cần cùng một lịch.

Một cách tham khảo:

| Mức độ rủi ro hoặc đặc điểm | Nhịp theo dõi tham khảo | Ví dụ nội dung |
|---|---|---|
| Cao hoặc liên quan tài sản trọng yếu | Theo dõi liên tục hoặc hằng ngày; rà soát chính thức hằng tuần | Cảnh báo, truy cập, sự cố, kiểm soát bù trừ và tiến độ |
| Trung bình | Hằng tuần hoặc hai tuần một lần; rà soát chính thức hằng tháng | Tình trạng kiểm soát, mốc khắc phục, thay đổi phạm vi |
| Thấp, phạm vi ổn định | Hằng tháng; rà soát theo kỳ đã phê duyệt | Điều kiện ngoại lệ, tiến độ và ngày hết hạn |
| Ngoại lệ ngắn hạn hoặc có thay đổi nhanh | Theo từng mốc triển khai và sự kiện | Kiểm tra trước/sau thay đổi, điều kiện tiếp tục |

Đây là lịch tham khảo, tổ chức cần điều chỉnh theo chính sách, khẩu vị, mức độ phơi lộ và yêu cầu áp dụng. Theo dõi liên tục bằng hệ thống cảnh báo không thay thế việc rà soát có người chịu trách nhiệm.

Nên đặt các mốc trước ngày hết hạn, ví dụ:

- Trước 30 ngày: chủ sở hữu xác nhận tiến độ khắc phục và khả năng hoàn thành.
- Trước 14 ngày: đánh giá lại rủi ro, kiểm soát bù trừ và chuẩn bị hồ sơ gia hạn nếu cần.
- Trước 7 ngày: cấp có thẩm quyền xem xét quyết định tiếp theo.
- Đến ngày hết hạn: ngoại lệ phải được đóng, thu hồi hoặc có quyết định gia hạn mới đã phê duyệt.

Khoảng thời gian cụ thể tùy theo thời lượng ngoại lệ và quy trình tổ chức. Với ngoại lệ rất ngắn, các mốc có thể được thiết kế theo tỷ lệ thời gian hoặc gắn với các cổng kiểm soát của dự án.

## 7. Chỉ báo và ngưỡng cảnh báo

Chỉ báo theo dõi ngoại lệ nên phản ánh tình trạng thực tế, không chỉ đếm số lượng hồ sơ. Có thể phân loại như sau:

| Nhóm chỉ báo | Ví dụ | Dấu hiệu cần hành động |
|---|---|---|
| Tuân thủ điều kiện | Tỷ lệ điều kiện phê duyệt được đáp ứng | Điều kiện trọng yếu không được thực hiện |
| Hiệu lực kiểm soát | Tỷ lệ lần kiểm tra kiểm soát đạt yêu cầu | Kiểm soát bù trừ thất bại hoặc không có bằng chứng |
| Tiến độ khắc phục | Tỷ lệ mốc hoàn thành đúng hạn | Mốc quan trọng bị trễ hoặc kế hoạch không còn khả thi |
| Thời hạn | Số ngày còn lại đến ngày hết hạn | Ngoại lệ gần hết hạn nhưng chưa có quyết định |
| Rủi ro | Số ngoại lệ có mức rủi ro tăng hoặc vượt giới hạn | Mức rủi ro vượt khẩu vị hoặc năng lực chịu đựng |
| Sự cố | Số cảnh báo hoặc sự cố liên quan đến phạm vi | Có dấu hiệu khai thác hoặc sự cố thực tế |
| Chất lượng hồ sơ | Tỷ lệ hồ sơ có chủ sở hữu, bằng chứng và ngày rà soát hợp lệ | Hồ sơ thiếu dữ liệu hoặc không có người chịu trách nhiệm |

Một số chỉ số danh mục có thể được tính:

- Tỷ lệ ngoại lệ còn hiệu lực có chủ sở hữu được xác nhận.
- Tỷ lệ ngoại lệ có ngày hết hạn và lịch rà soát.
- Tỷ lệ kiểm soát bù trừ được kiểm tra đúng lịch.
- Tỷ lệ mốc khắc phục hoàn thành đúng hạn.
- Số ngoại lệ quá hạn chưa có quyết định mới.
- Số lần gia hạn trung bình theo loại yêu cầu.
- Số ngoại lệ có rủi ro vượt giới hạn hoặc có sự cố liên quan.

Không nên đặt mục tiêu “giảm số ngoại lệ” một cách máy móc. Số lượng thấp có thể do kiểm soát tốt, nhưng cũng có thể do đơn vị không báo cáo sai khác. Cần kết hợp số lượng với mức độ trọng yếu, tuổi ngoại lệ, chất lượng bằng chứng và mức rủi ro.

### Ví dụ ngưỡng cảnh báo

Một tổ chức có thể quy định:

- Cảnh báo vàng khi còn 30 ngày đến hạn mà kế hoạch khắc phục chưa đạt mốc trung gian.
- Cảnh báo cam khi kiểm soát bù trừ bỏ lỡ một lần kiểm tra hoặc mốc quan trọng bị trễ.
- Cảnh báo đỏ khi ngoại lệ hết hạn, kiểm soát trọng yếu mất hiệu lực, xuất hiện dấu hiệu khai thác hoặc rủi ro vượt giới hạn.

Ngưỡng thực tế cần được phê duyệt và gắn với hành động cụ thể. Màu cảnh báo chỉ là cách trình bày; điều quan trọng là ai nhận cảnh báo, phải phản hồi trong bao lâu và quyết định nào cần được chuyển cấp.

## 8. Xử lý ngoại lệ quá hạn, vi phạm điều kiện và rủi ro tăng

Ngoại lệ quá hạn hoặc mất điều kiện phê duyệt cần được xử lý kịp thời. Không nên tự động coi ngoại lệ vẫn hợp lệ chỉ vì hồ sơ cũ còn tồn tại trong hệ thống.

### 8.1. Ngoại lệ gần hết hạn

Khi ngoại lệ gần hết hạn, chủ sở hữu cần:

1. Xác nhận tiến độ khắc phục và bằng chứng.
2. Đánh giá xem yêu cầu gốc đã được đáp ứng chưa.
3. Cập nhật mức rủi ro và hiệu lực kiểm soát bù trừ.
4. Đề xuất đóng, gia hạn hoặc thu hồi.
5. Trình cấp có thẩm quyền trước ngày hết hạn.

Nếu không có quyết định gia hạn hợp lệ trước ngày hết hạn, tổ chức cần thực hiện quy trình hết hạn đã quy định, bao gồm dừng hoạt động sai khác hoặc áp dụng biện pháp khẩn cấp để đưa rủi ro về giới hạn.

### 8.2. Ngoại lệ đã hết hạn

Khi phát hiện ngoại lệ quá hạn:

- Ghi nhận ngày hết hạn và thời điểm phát hiện.
- Xác định hệ thống hoặc hoạt động còn đang sử dụng sai khác hay không.
- Thông báo chủ sở hữu và cấp quản lý phù hợp.
- Đánh giá ngay rủi ro hiện tại và điều kiện kiểm soát.
- Xác định hành động tạm thời, thời hạn hoàn thành và người chịu trách nhiệm.
- Chuyển cấp nếu ngoại lệ liên quan tài sản trọng yếu, nghĩa vụ bắt buộc hoặc rủi ro vượt giới hạn.

Không được sửa ngày phê duyệt cũ hoặc ghi lùi ngày để làm cho ngoại lệ có vẻ còn hiệu lực. Mọi quyết định mới cần có ngày thực tế và dấu vết phê duyệt.

### 8.3. Kiểm soát bù trừ không hoạt động

Nếu kiểm soát bù trừ bị lỗi, không có bằng chứng hoặc không còn phù hợp, giả định trong quyết định phê duyệt có thể không còn đúng. Chủ sở hữu cần đánh giá lại mức rủi ro, kích hoạt biện pháp thay thế, hạn chế hoạt động hoặc đề xuất thu hồi ngoại lệ.

Ví dụ, nếu ngoại lệ cho phép máy chủ cũ vận hành với điều kiện cô lập mạng nhưng kiểm tra phát hiện một kết nối mới ra Internet, tổ chức cần xác minh phạm vi ảnh hưởng và xử lý ngay. Không nên chờ kỳ rà soát kế tiếp.

### 8.4. Rủi ro tăng hoặc xuất hiện sự cố

Nếu có dấu hiệu khai thác, truy cập trái phép hoặc sự cố thực tế, cần kích hoạt quy trình ứng phó sự cố phù hợp. Hồ sơ ngoại lệ giúp xác định điều kiện đã được chấp nhận và các kiểm soát được kỳ vọng, nhưng không thay thế quy trình ứng phó.

Sau sự cố, cần đánh giá lại quyết định ngoại lệ, xem xét thu hồi hoặc thay đổi điều kiện, cập nhật bằng chứng và xác định bài học để ngăn lặp lại.

## 9. Gia hạn ngoại lệ có kiểm soát

Gia hạn là một quyết định mới về việc tiếp tục cho phép sai khác. Không nên gia hạn tự động chỉ vì công việc khắc phục chưa hoàn thành.

Hồ sơ gia hạn cần nêu:

- Lý do chưa thể đáp ứng yêu cầu gốc.
- Phần việc đã hoàn thành và phần còn lại.
- Nguyên nhân chậm tiến độ và trách nhiệm liên quan.
- Mức rủi ro hiện tại và thay đổi kể từ lần phê duyệt trước.
- Bằng chứng về hiệu lực kiểm soát bù trừ.
- Các phương án thay thế đã xem xét.
- Thời hạn gia hạn đề xuất và mốc khắc phục mới.
- Người có thẩm quyền phê duyệt và điều kiện bổ sung.

Nếu ngoại lệ được gia hạn nhiều lần, cần xem xét nguyên nhân mang tính hệ thống: ngân sách chưa được bố trí, kiến trúc không phù hợp, nhà cung cấp không đáp ứng, kế hoạch không thực tế hoặc chính sách đặt ra yêu cầu không khả thi. Khi đó, có thể cần một chương trình khắc phục dài hạn hoặc xem xét thay đổi chính sách qua quy trình quản trị chính thức.

Việc gia hạn không được dùng để che giấu tình trạng không tuân thủ kéo dài. Báo cáo cần thể hiện số lần gia hạn, tuổi ngoại lệ và lý do để lãnh đạo đánh giá liệu rủi ro có đang được quản lý hiệu quả hay không.

## 10. Đóng hoặc thu hồi ngoại lệ

Ngoại lệ có thể kết thúc theo nhiều cách:

**Đóng do đã khắc phục:** yêu cầu gốc đã được đáp ứng và có bằng chứng xác minh. Ví dụ, bản vá đã được triển khai, kiểm thử thành công và cấu hình được rà soát.

**Đóng do tài sản hoặc hoạt động không còn tồn tại:** hệ thống đã ngừng vận hành, dữ liệu đã được xử lý theo quy trình và các kết nối liên quan đã bị loại bỏ. Cần có xác nhận của chủ sở hữu tài sản.

**Thu hồi trước hạn:** điều kiện phê duyệt bị vi phạm, rủi ro tăng, xuất hiện sự cố hoặc quyết định quản lý thay đổi. Tổ chức cần xác định cách dừng sai khác và kiểm soát tác động.

**Thay thế bằng quyết định mới:** phạm vi hoặc yêu cầu thay đổi đáng kể. Ngoại lệ cũ cần được đóng hoặc thu hồi, hồ sơ mới được tạo và liên kết với lịch sử cũ.

Trước khi đóng, cần xác minh:

1. Yêu cầu gốc đã được đáp ứng hoặc hoạt động đã chấm dứt.
2. Kiểm soát bù trừ tạm thời đã được loại bỏ an toàn hoặc được chuyển thành kiểm soát vận hành chính thức.
3. Không còn quyền truy cập, cấu hình hoặc phụ thuộc ngoài phạm vi.
4. Bằng chứng nghiệm thu và xác nhận của chủ sở hữu đã được lưu.
5. Sổ đăng ký được cập nhật trạng thái, ngày đóng và lý do.

Không nên đóng ngoại lệ chỉ vì kế hoạch đã được đánh dấu hoàn thành. Cần bằng chứng xác nhận trạng thái thực tế của hệ thống.

## 11. Trách nhiệm trong hoạt động theo dõi

Theo dõi ngoại lệ là trách nhiệm phối hợp. Mỗi vai trò cần có nhiệm vụ rõ ràng.

| Vai trò | Trách nhiệm |
|---|---|
| Người yêu cầu ngoại lệ | Cung cấp thông tin chính xác, phạm vi, lý do và kế hoạch khắc phục |
| Chủ sở hữu rủi ro | Chịu trách nhiệm tổng thể về đánh giá, điều kiện, theo dõi, báo cáo và đề xuất đóng hoặc gia hạn |
| Chủ sở hữu tài sản | Xác nhận giá trị tài sản, tác động hoạt động và thay đổi phạm vi |
| Chủ sở hữu kiểm soát | Vận hành kiểm soát bù trừ và cung cấp bằng chứng đúng lịch |
| Bộ phận an ninh thông tin | Hỗ trợ đánh giá, theo dõi ngưỡng, rà soát bằng chứng và tư vấn xử lý |
| Quản lý đơn vị | Bảo đảm nguồn lực, xử lý chậm tiến độ và chuyển cấp khi cần |
| Pháp chế/tuân thủ | Làm rõ nghĩa vụ pháp lý, hợp đồng và yêu cầu bắt buộc |
| Cấp phê duyệt | Quyết định gia hạn, thay đổi hoặc thu hồi theo thẩm quyền |
| Quản trị rủi ro hoặc bộ phận điều phối | Duy trì sổ đăng ký, nhắc mốc, tổng hợp chỉ báo và báo cáo danh mục |
| Kiểm toán nội bộ | Đánh giá độc lập tính đầy đủ của hồ sơ, tuân thủ quy trình và dấu vết kiểm soát |

Chủ sở hữu rủi ro không nhất thiết tự vận hành tất cả kiểm soát, nhưng phải bảo đảm có người thực hiện và có bằng chứng. Bộ phận điều phối có thể gửi nhắc hạn và tổng hợp báo cáo, song trách nhiệm xử lý ngoại lệ vẫn thuộc về các vai trò được giao.

## 12. Báo cáo ngoại lệ cho lãnh đạo và kiểm toán

Báo cáo cần hỗ trợ quyết định. Một danh sách dài các ngoại lệ mà không có phân tích xu hướng sẽ khó cho lãnh đạo biết nơi cần ưu tiên.

Một báo cáo định kỳ có thể gồm:

| Nội dung | Thông tin cần trình bày |
|---|---|
| Tổng quan danh mục | Tổng số ngoại lệ đang hiệu lực, mới tạo, đã đóng và đã thu hồi |
| Mức độ rủi ro | Phân bố theo mức rủi ro và mức trọng yếu của tài sản |
| Tình trạng thời hạn | Số ngoại lệ sắp hết hạn, quá hạn và đang chờ gia hạn |
| Kiểm soát bù trừ | Tỷ lệ kiểm tra đúng lịch, số lần thất bại và các kiểm soát trọng yếu mất hiệu lực |
| Kế hoạch khắc phục | Mốc đúng hạn, mốc trễ, nguyên nhân và phụ thuộc |
| Gia hạn | Số lần gia hạn, tuổi ngoại lệ và lý do lặp lại |
| Sự cố và vi phạm | Sự cố liên quan, điều kiện bị vi phạm và hành động đã thực hiện |
| Quyết định cần hỗ trợ | Ngoại lệ vượt thẩm quyền, cần nguồn lực hoặc cần thay đổi kế hoạch |

Báo cáo cho kiểm toán nên cho phép truy ngược từ một ngoại lệ đến:

- Yêu cầu gốc và lý do sai khác.
- Đánh giá rủi ro và căn cứ.
- Người phê duyệt, thẩm quyền và ngày quyết định.
- Điều kiện, thời hạn và kiểm soát bù trừ.
- Bằng chứng theo dõi từng kỳ.
- Lịch sử cảnh báo, chuyển cấp và gia hạn.
- Bằng chứng đóng hoặc thu hồi.

Bằng chứng cần được lưu theo quy định lưu trữ của tổ chức, có quyền truy cập phù hợp và bảo đảm tính toàn vẹn. Không nên chỉ giữ kết quả tổng hợp mà bỏ mất dữ liệu gốc cần thiết để xác minh.

## 13. Ví dụ thực hành: Theo dõi ngoại lệ máy chủ chưa nâng cấp

Một hệ thống nội bộ cần thêm hai tháng để chuyển sang nền tảng mới. Chính sách yêu cầu máy chủ phải dùng phiên bản hệ điều hành còn được hỗ trợ, nhưng ứng dụng hiện tại phụ thuộc thư viện chưa tương thích. Ngoại lệ được phê duyệt trong 60 ngày với điều kiện máy chủ nằm trong mạng riêng, chỉ nhóm quản trị được truy cập và nhật ký được giám sát.

### Hồ sơ ngoại lệ ban đầu

| Trường | Giá trị minh họa |
|---|---|
| Mã ngoại lệ | EX-2026-014 |
| Tài sản | Hai máy chủ ứng dụng quản lý hồ sơ nội bộ |
| Yêu cầu gốc | Sử dụng phiên bản hệ điều hành còn được hỗ trợ |
| Lý do | Ứng dụng phụ thuộc thư viện cũ; nâng cấp ngay có nguy cơ làm gián đoạn nghiệp vụ |
| Kịch bản | Điểm yếu trên hệ điều hành có thể bị khai thác, dẫn đến truy cập trái phép hoặc gián đoạn |
| Kiểm soát bù trừ | Phân đoạn mạng, giới hạn quyền quản trị, giám sát nhật ký, sao lưu |
| Chủ sở hữu rủi ro | Quản lý hệ thống nghiệp vụ |
| Chủ sở hữu khắc phục | Trưởng nhóm nền tảng |
| Thời hạn | 60 ngày kể từ ngày được phê duyệt |
| Ngày rà soát | Hằng tuần và trước hạn theo lịch |
| Điều kiện dừng | Dấu hiệu khai thác, kiểm soát mạng mất hiệu lực hoặc thay đổi phạm vi |

### Lịch theo dõi minh họa

| Thời điểm | Công việc | Bằng chứng |
|---|---|---|
| Ngày 0 | Xác nhận cấu hình mạng, quyền truy cập và giám sát | Biên bản kiểm tra ban đầu |
| Ngày 7 | Rà soát quyền quản trị và nhật ký | Báo cáo rà soát tuần 1 |
| Ngày 14 | Kiểm tra cảnh báo, sao lưu và tiến độ tương thích | Nhật ký, kết quả sao lưu, báo cáo tiến độ |
| Ngày 30 | Đánh giá giữa kỳ và cập nhật rủi ro | Biên bản rà soát giữa kỳ |
| Ngày 45 | Xác nhận kế hoạch chuyển đổi, chuẩn bị kiểm thử | Kế hoạch triển khai và kết quả kiểm thử |
| Ngày 53 | Đánh giá đóng hoặc gia hạn | Hồ sơ đánh giá trước hạn |
| Ngày 60 | Xác minh trạng thái cuối và đóng hoặc thực hiện quyết định mới | Biên bản nghiệm thu hoặc phê duyệt gia hạn |

### Tình huống phát sinh

Ở ngày 20, nhóm giám sát phát hiện một kết nối mới từ máy chủ đến mạng bên ngoài. Đây là thay đổi so với điều kiện phê duyệt. Chủ sở hữu cần xác minh nguồn kết nối, đánh giá ảnh hưởng và kiểm tra liệu phân đoạn mạng còn hiệu lực không. Nếu kết nối không được phép, cần chặn hoặc cô lập theo quy trình, ghi nhận sự kiện, đánh giá lại rủi ro và thông báo cấp có thẩm quyền.

Ở ngày 45, nhóm nền tảng thông báo việc chuyển đổi chậm thêm ba tuần do lỗi tương thích. Chủ sở hữu không tự động kéo dài ngoại lệ. Họ cần cập nhật đánh giá rủi ro, xem xét phương án thay thế, kiểm tra hiệu lực kiểm soát bù trừ và trình hồ sơ gia hạn trước ngày hết hạn. Cấp phê duyệt có thể yêu cầu thêm kiểm soát, giới hạn hoạt động hoặc quyết định dừng hệ thống.

Ví dụ cho thấy theo dõi ngoại lệ phải kết nối điều kiện phê duyệt với bằng chứng thực tế. Một thay đổi nhỏ về cấu hình hoặc tiến độ có thể làm cơ sở của quyết định ban đầu không còn đúng.

## 14. Những sai lầm thường gặp khi theo dõi ngoại lệ

**Chỉ nhắc ngày hết hạn.** Theo dõi còn phải kiểm tra rủi ro, kiểm soát bù trừ, tiến độ và điều kiện phê duyệt.

**Để chủ sở hữu không rõ ràng.** Nếu không có người chịu trách nhiệm, cảnh báo và mốc khắc phục dễ bị bỏ qua.

**Dùng một lịch rà soát cho mọi ngoại lệ.** Tần suất cần dựa trên mức rủi ro, tài sản và tốc độ thay đổi.

**Chỉ dựa vào lời xác nhận.** Cần bằng chứng về quyền truy cập, cấu hình, kiểm thử, nhật ký và kết quả vận hành.

**Gia hạn tự động khi quá hạn.** Gia hạn phải là quyết định mới, có đánh giá và phê duyệt đúng thẩm quyền.

**Không ghi nhận vi phạm điều kiện.** Vi phạm cần được ghi lại, đánh giá tác động và chuyển cấp theo mức độ.

**Đóng hồ sơ khi kế hoạch hoàn thành trên giấy.** Cần xác minh hệ thống thực tế đã đáp ứng yêu cầu hoặc hoạt động đã chấm dứt.

**Chỉ báo cáo số lượng ngoại lệ.** Lãnh đạo cần biết mức rủi ro, tuổi ngoại lệ, xu hướng gia hạn, kiểm soát thất bại và quyết định cần hỗ trợ.

## 15. Tự kiểm tra kiến thức

**Câu 1.** Mục tiêu quan trọng nhất của việc theo dõi ngoại lệ là gì?

- A. Giảm số lượng hồ sơ bằng cách đóng tự động khi hết hạn.
- B. Xác nhận điều kiện, kiểm soát bù trừ, rủi ro và tiến độ khắc phục trong suốt thời gian ngoại lệ có hiệu lực.
- C. Chuyển trách nhiệm cho bộ phận an ninh thông tin.
- D. Bỏ qua yêu cầu gốc khi đã có phê duyệt.

Đáp án: **B**. Theo dõi bảo đảm quyết định tiếp tục dựa trên điều kiện và bằng chứng còn phù hợp.

**Câu 2.** Ngoại lệ đã hết hạn nhưng hệ thống vẫn đang hoạt động theo sai khác được phê duyệt trước đây. Có thể xem ngoại lệ vẫn hợp lệ không?

Đáp án: **Không**. Cần xử lý theo quy trình hết hạn, đánh giá rủi ro và đưa hệ thống trở lại tuân thủ hoặc có quyết định mới hợp lệ trước khi tiếp tục.

**Câu 3.** Vì sao kiểm soát bù trừ phải có bằng chứng vận hành?

Đáp án gợi ý: Vì quyết định ngoại lệ thường dựa trên giả định rằng kiểm soát bù trừ làm giảm rủi ro. Nếu không có bằng chứng, tổ chức không thể xác nhận kiểm soát được triển khai và hoạt động như dự kiến.

**Câu 4.** Một ngoại lệ được gia hạn lần thứ ba vì kế hoạch khắc phục liên tục trễ. Cần xem xét điều gì?

Đáp án gợi ý: Cần đánh giá lại tính khả thi, nguyên nhân chậm, nguồn lực, phụ thuộc, mức rủi ro và phương án thay thế. Việc gia hạn lặp lại có thể cho thấy vấn đề hệ thống cần được lãnh đạo xử lý.

**Câu 5.** Khi kiểm soát bù trừ mất hiệu lực, chủ sở hữu cần làm gì?

Đáp án gợi ý: Xác minh sự cố, đánh giá lại rủi ro, kích hoạt kiểm soát thay thế hoặc hạn chế hoạt động, thông báo và chuyển cấp theo thẩm quyền; đồng thời lưu bằng chứng và quyết định.

**Câu 6.** Điều kiện nào cần được xác minh trước khi đóng ngoại lệ?

Đáp án gợi ý: Yêu cầu gốc đã được đáp ứng hoặc hoạt động đã chấm dứt; kiểm soát tạm thời được xử lý an toàn; phạm vi và quyền truy cập đã được xác minh; bằng chứng nghiệm thu và xác nhận của chủ sở hữu đã được lưu.

---

Theo dõi ngoại lệ giúp tổ chức duy trì kỷ luật quản trị trong khoảng thời gian một yêu cầu kiểm soát chưa được đáp ứng. Khi mỗi ngoại lệ có phạm vi, chủ sở hữu, thời hạn, điều kiện, kiểm soát bù trừ, bằng chứng và cơ chế chuyển cấp rõ ràng, tổ chức có thể phát hiện sai lệch sớm, quyết định gia hạn hoặc thu hồi có căn cứ và bảo đảm ngoại lệ thực sự kết thúc khi điều kiện cho phép.
