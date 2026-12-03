# Evidence sampling

Khi đánh giá một kiểm soát, nhóm quản trị rủi ro thường cần xem bằng chứng cho thấy kiểm soát đã được thực hiện trong một khoảng thời gian. Ví dụ, để kiểm tra quy trình phê duyệt quyền truy cập, người đánh giá có thể xem các yêu cầu cấp quyền đã phát sinh trong quý. Nếu số lượng giao dịch lớn, việc kiểm tra toàn bộ có thể tốn nhiều thời gian và nguồn lực. **Evidence sampling (lấy mẫu bằng chứng)** là cách lựa chọn một phần các đơn vị từ một tập hợp xác định để kiểm tra, từ đó thu thập thông tin về cách kiểm soát được vận hành.

Lấy mẫu giúp tập trung vào một phạm vi có thể quản lý, nhưng kết quả chỉ có ý nghĩa khi tổng thể được xác định đầy đủ, cách chọn mẫu phù hợp với mục tiêu và các sai lệch được đánh giá đúng. Một mẫu nhỏ được chọn thuận tiện có thể bỏ qua những trường hợp rủi ro cao; một danh sách tổng thể thiếu dữ liệu có thể khiến kết quả kiểm tra có vẻ tốt hơn thực tế.

Trong quản trị rủi ro an toàn thông tin, lấy mẫu bằng chứng hỗ trợ đánh giá hiệu lực vận hành của kiểm soát, kiểm tra tuân thủ quy trình, phát hiện ngoại lệ và cung cấp căn cứ để quyết định có cần mở rộng kiểm tra hoặc đánh giá lại rủi ro hay không. Bài học này trình bày cách thiết kế, chọn, kiểm tra và đánh giá mẫu một cách có thể giải thích và truy vết.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mục đích và giới hạn của việc lấy mẫu bằng chứng.
- Xác định tổng thể, đơn vị lấy mẫu, khung chọn mẫu và kỳ kiểm tra.
- Phân biệt lấy mẫu thống kê và phi thống kê, cũng như các phương pháp chọn mẫu thường dùng.
- Xác định các yếu tố ảnh hưởng đến cỡ mẫu và mức độ tin cậy của kết quả.
- Thực hiện quy trình chọn mẫu, kiểm tra và ghi nhận sai lệch.
- Đánh giá kết quả mẫu, giới hạn suy rộng và nhu cầu mở rộng kiểm tra.
- Lập hồ sơ lấy mẫu có thể tái hiện và phục vụ quản trị, kiểm toán.

## 1. Evidence sampling là gì?

**Evidence sampling** là quá trình chọn một tập con gồm các đơn vị từ một tổng thể đã xác định, sau đó kiểm tra các đơn vị được chọn để thu thập bằng chứng về một đặc tính hoặc hoạt động cần đánh giá. Trong kiểm soát an toàn thông tin, đặc tính cần kiểm tra có thể là việc phê duyệt có được thực hiện trước khi cấp quyền, bản sao lưu có được kiểm tra, thay đổi hệ thống có được phê duyệt hoặc cảnh báo có được xử lý đúng thời hạn.

Ví dụ, một tổ chức có 800 yêu cầu thay đổi quyền truy cập trong một quý. Nhóm đánh giá muốn xác định liệu yêu cầu có được phê duyệt bởi người có thẩm quyền trước khi quyền được cấp hay không. Thay vì kiểm tra toàn bộ 800 yêu cầu, nhóm có thể chọn một mẫu theo phương pháp đã xác định và kiểm tra bằng chứng cho từng yêu cầu được chọn.

Kết quả của mẫu cung cấp thông tin về các đơn vị đã kiểm tra và, tùy phương pháp lấy mẫu, có thể hỗ trợ suy luận về tổng thể. Tuy nhiên, mẫu không bảo đảm phát hiện mọi sai lệch. Cần ghi rõ phương pháp, cỡ mẫu, tiêu chí kiểm tra và giới hạn kết luận.

### 1.1. Các thuật ngữ cơ bản

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| Tổng thể (population) | Toàn bộ đơn vị thuộc phạm vi cần đánh giá | Tất cả yêu cầu cấp quyền phát sinh trong quý |
| Đơn vị lấy mẫu (sampling unit) | Một phần tử riêng lẻ được chọn để kiểm tra | Một yêu cầu cấp quyền kèm hồ sơ phê duyệt |
| Khung chọn mẫu (sampling frame) | Danh sách hoặc nguồn dữ liệu dùng để chọn đơn vị | Báo cáo đầy đủ các yêu cầu từ hệ thống quản lý danh tính |
| Kỳ lấy mẫu | Khoảng thời gian mà tổng thể đại diện | Từ ngày 1/4 đến ngày 30/6 |
| Cỡ mẫu (sample size) | Số đơn vị được chọn để kiểm tra | 40 yêu cầu |
| Tiêu chí kiểm tra | Điều kiện dùng để đánh giá một đơn vị đạt hay không đạt | Có phê duyệt hợp lệ trước thời điểm cấp quyền |
| Sai lệch (deviation) | Trường hợp không đáp ứng tiêu chí kiểm soát | Quyền được cấp trước khi có phê duyệt |
| Tỷ lệ sai lệch quan sát | Số đơn vị sai lệch chia cho số đơn vị đã kiểm tra | 2/40 = 5% trong mẫu |

### 1.2. Lấy mẫu bằng chứng và bằng chứng kiểm soát

Bằng chứng kiểm soát là tài liệu, dữ liệu hoặc dấu vết cho thấy kiểm soát được thiết kế, triển khai hoặc vận hành. Lấy mẫu là cách chọn một phần bằng chứng để kiểm tra. Ví dụ:

- Bằng chứng: nhật ký cấp quyền và phiếu phê duyệt.
- Tổng thể: tất cả yêu cầu cấp quyền trong kỳ.
- Đơn vị lấy mẫu: một yêu cầu cấp quyền cùng các dấu vết liên quan.
- Tiêu chí: phê duyệt đúng thẩm quyền và có trước khi cấp quyền.

Không nên nhầm việc chọn một số tệp bất kỳ từ thư mục với lấy mẫu có phương pháp. Người đánh giá cần biết các tệp đó đại diện cho tổng thể nào, được chọn theo cách nào và kết quả có thể hỗ trợ kết luận gì.

### 1.3. Khi nào nên lấy mẫu?

Lấy mẫu phù hợp khi:

- Tổng thể có nhiều giao dịch hoặc sự kiện lặp lại.
- Kiểm tra toàn bộ không khả thi về thời gian hoặc nguồn lực.
- Mục tiêu là đánh giá việc thực hiện kiểm soát trong một kỳ.
- Có thể xác định tổng thể và thu thập bằng chứng cho từng đơn vị được chọn.

Không nên chỉ dựa vào lấy mẫu khi cần xác minh toàn bộ một nhóm nhỏ có rủi ro rất cao, khi nghĩa vụ yêu cầu kiểm tra toàn bộ, hoặc khi một sự kiện đơn lẻ có thể gây hậu quả nghiêm trọng. Trong các trường hợp đó, có thể kiểm tra 100% nhóm liên quan, kết hợp lấy mẫu cho phần còn lại hoặc dùng phân tích dữ liệu để rà soát toàn bộ tổng thể.

## 2. Thiết kế kế hoạch lấy mẫu

Trước khi chọn mẫu, người đánh giá phải xác định câu hỏi cần trả lời. Kế hoạch lấy mẫu không bắt đầu từ câu hỏi “kiểm tra bao nhiêu hồ sơ?” mà bắt đầu từ mục tiêu kiểm soát và loại kết luận cần đưa ra.

### 2.1. Xác định mục tiêu kiểm tra

Mục tiêu cần nêu rõ kiểm soát nào được đánh giá và đặc tính nào cần xác minh. Ví dụ:

- Kiểm tra các yêu cầu cấp quyền có được phê duyệt trước khi cấp.
- Kiểm tra thay đổi cấu hình quan trọng có được thử nghiệm và phê duyệt.
- Kiểm tra cảnh báo an ninh có được phân công và xử lý trong thời hạn.
- Kiểm tra bản sao lưu có được thực hiện và có kết quả thử khôi phục.
- Kiểm tra tài khoản của nhân viên nghỉ việc có được vô hiệu hóa đúng hạn.

Một kiểm soát có thể có nhiều đặc tính. Nếu mục tiêu là kiểm tra cả phê duyệt, tính đúng đắn của quyền và việc thu hồi quyền sau khi thay đổi vai trò, cần xác định từng tiêu chí riêng để tránh một kết luận “đạt” che khuất một khía cạnh chưa được kiểm tra.

### 2.2. Xác định tổng thể

Tổng thể là tập hợp tất cả các đơn vị thuộc phạm vi đánh giá. Cần xác định:

- Loại đơn vị: giao dịch, tài khoản, thay đổi, cảnh báo, kỳ sao lưu hay hồ sơ nhà cung cấp.
- Hệ thống hoặc đơn vị tạo dữ liệu.
- Kỳ thời gian.
- Điều kiện đưa một đơn vị vào hoặc loại khỏi tổng thể.
- Số lượng đơn vị và cách xác minh số lượng.

Ví dụ, nếu đánh giá phê duyệt quyền truy cập trong quý II, tổng thể có thể là mọi yêu cầu cấp, thay đổi và nâng quyền được hoàn tất trong quý. Cần quyết định có bao gồm yêu cầu khẩn cấp, tài khoản dịch vụ, quyền tạm thời và các yêu cầu bị hủy hay không. Quyết định này phải phù hợp mục tiêu kiểm tra và được ghi nhận.

### 2.3. Kiểm tra tính đầy đủ của khung chọn mẫu

Khung chọn mẫu phải phản ánh tổng thể. Nếu báo cáo chỉ lấy dữ liệu từ một ứng dụng nhưng kiểm soát áp dụng cho nhiều ứng dụng, mẫu không đại diện cho phạm vi đã tuyên bố.

Có thể kiểm tra tính đầy đủ bằng cách:

- Đối chiếu số lượng với báo cáo độc lập hoặc nguồn hệ thống khác.
- Kiểm tra khoảng thời gian, dấu thời gian và điều kiện lọc.
- Tìm bản ghi trùng, thiếu hoặc bị loại khỏi báo cáo.
- Xác minh các loại tài khoản, giao dịch hoặc hệ thống có trong phạm vi.
- So sánh với danh mục tài sản hoặc nguồn dữ liệu chuẩn.

Nếu không thể chứng minh tính đầy đủ, cần nêu giới hạn và đánh giá ảnh hưởng đến kết luận. Không nên âm thầm coi một danh sách không đầy đủ là tổng thể hoàn chỉnh.

### 2.4. Xác định đơn vị lấy mẫu

Đơn vị lấy mẫu phải phù hợp với tiêu chí kiểm tra. Ví dụ:

- Với phê duyệt quyền, đơn vị có thể là một yêu cầu cấp quyền cùng bản ghi phê duyệt và nhật ký thực hiện.
- Với sao lưu, đơn vị có thể là một lần chạy sao lưu của một hệ thống hoặc một lần thử khôi phục.
- Với xử lý cảnh báo, đơn vị có thể là một cảnh báo đã được tạo trong kỳ, bao gồm thời điểm tạo, phân công và kết quả xử lý.
- Với rà soát nhà cung cấp, đơn vị có thể là một nhà cung cấp hoặc một kỳ đánh giá nhà cung cấp.

Nếu đơn vị lấy mẫu quá rộng, người kiểm tra khó xác định chính xác tiêu chí nào được đánh giá. Nếu quá nhỏ, các bằng chứng cần thiết có thể bị tách rời và mất bối cảnh. Hãy định nghĩa rõ hồ sơ nào cấu thành một đơn vị.

## 3. Các phương pháp chọn mẫu

Phương pháp chọn mẫu cần phù hợp với mục tiêu, tổng thể, rủi ro và khả năng suy rộng kết quả. Hai nhóm lớn là lấy mẫu thống kê và lấy mẫu phi thống kê.

### 3.1. Lấy mẫu thống kê

Lấy mẫu thống kê sử dụng lý thuyết xác suất để lựa chọn đơn vị và đánh giá kết quả. Khi thiết kế phù hợp, phương pháp này cho phép ước lượng mức sai lệch của tổng thể và lượng hóa rủi ro lấy mẫu với các giả định rõ ràng.

Các phương pháp chọn phổ biến:

- **Ngẫu nhiên đơn giản (simple random sampling):** mỗi đơn vị trong tổng thể có cơ hội được chọn như nhau. Cần có danh sách đầy đủ và cách tạo lựa chọn ngẫu nhiên có thể tái hiện.
- **Hệ thống (systematic sampling):** chọn một điểm bắt đầu ngẫu nhiên rồi lấy mỗi đơn vị thứ k trong danh sách. Cần kiểm tra danh sách không có chu kỳ làm sai lệch kết quả.
- **Phân tầng (stratified sampling):** chia tổng thể thành các nhóm tương đối đồng nhất, sau đó chọn mẫu trong từng nhóm. Ví dụ, tách tài khoản đặc quyền và tài khoản thông thường.
- **Theo cụm (cluster sampling):** chọn một số cụm rồi kiểm tra các đơn vị trong cụm được chọn. Phương pháp này có thể giảm chi phí thu thập nhưng cần xem xét sự khác biệt giữa các cụm khi suy luận.

### 3.2. Lấy mẫu phi thống kê

Lấy mẫu phi thống kê dựa trên phán đoán chuyên môn, mục tiêu kiểm tra và hiểu biết về rủi ro. Người đánh giá có thể chọn:

- **Mẫu có chủ đích:** chọn các trường hợp có đặc điểm quan trọng, như quyền đặc biệt, giao dịch giá trị lớn hoặc thay đổi khẩn cấp.
- **Mẫu thuận tiện:** chọn các hồ sơ dễ tiếp cận. Cách này có nguy cơ thiên lệch cao và không nên dùng để suy rộng tỷ lệ sai lệch cho toàn bộ tổng thể.
- **Mẫu theo tiêu chí rủi ro:** ưu tiên các đơn vị có dấu hiệu bất thường, thời điểm nhạy cảm hoặc lịch sử sai lệch.

Lấy mẫu phi thống kê có thể hữu ích để điều tra vấn đề cụ thể hoặc kiểm tra các trường hợp trọng yếu. Tuy nhiên, kết quả phải được diễn giải trong giới hạn của cách chọn. Nếu chỉ chọn các giao dịch rủi ro cao, tỷ lệ sai lệch trong mẫu không đại diện cho tỷ lệ sai lệch của toàn bộ giao dịch.

### 3.3. So sánh hai nhóm phương pháp

| Khía cạnh | Thống kê | Phi thống kê |
|---|---|---|
| Cơ sở chọn | Xác suất và quy tắc chọn xác định | Phán đoán chuyên môn và tiêu chí |
| Mục đích | Hỗ trợ suy luận định lượng về tổng thể | Tập trung vào tình huống hoặc khu vực quan tâm |
| Rủi ro lấy mẫu | Có thể lượng hóa theo thiết kế và giả định | Khó lượng hóa bằng xác suất |
| Yêu cầu dữ liệu | Thường cần khung chọn mẫu đầy đủ và lựa chọn có thể tái hiện | Vẫn cần xác định tổng thể và ghi rõ cách chọn |
| Giới hạn | Phụ thuộc giả định, chất lượng tổng thể và cách thực hiện | Dễ chịu thiên lệch lựa chọn, khó suy rộng |

Không có phương pháp nào tự động tốt hơn trong mọi tình huống. Cần chọn theo câu hỏi kiểm tra. Có thể kết hợp hai nhóm: chọn ngẫu nhiên để đánh giá tổng thể và kiểm tra bổ sung một số trường hợp rủi ro cao ngoài mẫu ngẫu nhiên. Hai phần cần được báo cáo riêng để tránh trộn lẫn kết quả.

## 4. Xác định cỡ mẫu

Cỡ mẫu là số đơn vị được chọn để kiểm tra. Cỡ mẫu cần đủ để hỗ trợ mục tiêu đánh giá nhưng cũng phải khả thi về nguồn lực. Không nên dùng một con số cố định cho mọi kiểm soát hoặc mọi kỳ.

### 4.1. Các yếu tố ảnh hưởng

| Yếu tố | Ảnh hưởng đến cỡ mẫu |
|---|---|
| Mức độ tin cậy mong muốn | Mức tin cậy cao hơn thường cần mẫu lớn hơn |
| Tỷ lệ sai lệch dự kiến | Sai lệch dự kiến cao hơn thường cần nhiều thông tin hơn |
| Tỷ lệ sai lệch có thể chấp nhận | Mức sai lệch cho phép càng thấp, yêu cầu mẫu thường càng lớn |
| Quy mô và cấu trúc tổng thể | Tổng thể nhỏ, phân tầng hoặc không đồng nhất có thể cần cách chọn riêng |
| Mức độ rủi ro | Kiểm soát liên quan rủi ro cao thường cần kiểm tra sâu hơn |
| Mục tiêu sử dụng kết quả | Suy luận định lượng cần thiết kế chặt chẽ hơn kiểm tra thăm dò |
| Độ tin cậy của dữ liệu | Bằng chứng khó thu thập hoặc không đầy đủ có thể làm tăng nhu cầu xác minh |
| Chi phí kiểm tra | Giới hạn nguồn lực cần được cân nhắc và ghi nhận |

### 4.2. Cỡ mẫu trong lấy mẫu thống kê

Với kiểm tra thuộc tính, người đánh giá thường quan tâm đến tỷ lệ sai lệch trong tổng thể. Thiết kế thống kê cần xác định trước các yếu tố như:

- **Mức tin cậy:** mức độ tin tưởng được đặt ra cho kết luận thống kê theo thiết kế.
- **Tỷ lệ sai lệch kỳ vọng:** ước lượng ban đầu về mức sai lệch có thể xuất hiện.
- **Tỷ lệ sai lệch có thể chấp nhận (tolerable deviation rate):** mức sai lệch tối đa mà người đánh giá vẫn có thể chấp nhận cho mục tiêu cụ thể.
- **Quy mô tổng thể:** số đơn vị thuộc phạm vi.
- **Cách chọn và phân bố mẫu:** ngẫu nhiên đơn giản, phân tầng hoặc thiết kế khác.

Khi tỷ lệ sai lệch kỳ vọng gần với mức có thể chấp nhận, việc phân biệt hai mức này khó hơn và thường cần mẫu lớn hơn. Mức tin cậy càng cao, cỡ mẫu thường càng tăng. Với tổng thể rất lớn, tăng gấp nhiều lần quy mô tổng thể không nhất thiết làm cỡ mẫu tăng tương ứng; với tổng thể nhỏ, quy mô tổng thể có thể ảnh hưởng đáng kể.

Việc tính cỡ mẫu thống kê nên dùng phương pháp hoặc công cụ phù hợp với loại kiểm tra và giả định. Hồ sơ phải lưu các tham số, phiên bản công cụ hoặc bảng tra và kết quả tính. Không nên chọn một cỡ mẫu theo thói quen rồi gọi đó là mẫu thống kê nếu không có cơ sở xác suất.

### 4.3. Cỡ mẫu phi thống kê

Với lấy mẫu phi thống kê, người đánh giá xác định cỡ mẫu dựa trên mức độ rủi ro, tính đồng nhất của tổng thể, hiểu biết về kiểm soát, mục tiêu và nguồn lực. Cần ghi rõ lý do chọn số lượng, các nhóm được bao phủ và giới hạn của kết luận.

Ví dụ, nhóm đánh giá có thể chọn một số yêu cầu cấp quyền từ từng tháng và từng hệ thống để bảo đảm các giai đoạn khác nhau được xem xét. Đây có thể là mẫu theo phán đoán, không nên trình bày như một ước lượng thống kê về tỷ lệ sai lệch toàn tổng thể.

### 4.4. Không đồng nhất cỡ mẫu lớn với kết luận chắc chắn

Một mẫu lớn vẫn có thể sai lệch nếu khung chọn mẫu thiếu, phương pháp chọn thiên lệch hoặc tiêu chí kiểm tra không nhất quán. Ngược lại, mẫu nhỏ có chủ đích có thể hữu ích để phát hiện một vấn đề nghiêm trọng nhưng không chứng minh vấn đề phổ biến đến mức nào.

Chất lượng kết luận phụ thuộc vào toàn bộ thiết kế: mục tiêu, tổng thể, đơn vị, phương pháp chọn, cỡ mẫu, tiêu chí, bằng chứng và cách đánh giá sai lệch.

## 5. Thực hiện quy trình lấy mẫu

Quy trình dưới đây giúp việc chọn và kiểm tra mẫu có thể tái hiện:

1. Xác định mục tiêu kiểm tra và kiểm soát liên quan.
2. Xác định tổng thể, kỳ kiểm tra và đơn vị lấy mẫu.
3. Thu thập khung chọn mẫu và kiểm tra tính đầy đủ.
4. Chọn phương pháp lấy mẫu và xác định cỡ mẫu.
5. Ghi lại cách chọn, điểm bắt đầu hoặc hạt giống ngẫu nhiên nếu có.
6. Lấy danh sách các đơn vị được chọn và lưu mã tham chiếu.
7. Thu thập bằng chứng cho từng đơn vị.
8. Kiểm tra theo cùng một tiêu chí và ghi kết quả.
9. Phân loại sai lệch, làm rõ nguyên nhân và đánh giá ảnh hưởng.
10. Tổng hợp kết quả, nêu giới hạn và đề xuất hành động.

<CodeBlock language="mermaid" editable>
flowchart TD
    A["Mục tiêu kiểm tra"] --> B["Xác định tổng thể và đơn vị"]
    B --> C["Kiểm tra khung chọn mẫu"]
    C --> D["Chọn phương pháp và cỡ mẫu"]
    D --> E["Lựa chọn đơn vị"]
    E --> F["Thu thập và kiểm tra bằng chứng"]
    F --> G["Ghi nhận sai lệch"]
    G --> H["Đánh giá kết quả và giới hạn"]
    H --> I["Báo cáo và hành động tiếp theo"]
</CodeBlock>

### 5.1. Ghi lại lựa chọn mẫu

Đối với mẫu thống kê, lưu cách tạo lựa chọn, danh sách tổng thể tại thời điểm chọn, tham số và cách tái hiện. Với mẫu phi thống kê, lưu tiêu chí phán đoán, lý do ưu tiên và cách bảo đảm các phần cần thiết được xem xét.

Không thay thế một đơn vị được chọn chỉ vì hồ sơ khó tìm hoặc kết quả bất lợi. Nếu đơn vị không có bằng chứng, cần ghi nhận đây có thể là sai lệch hoặc giới hạn kiểm tra, sau đó xử lý theo tiêu chí đã xác định. Nếu phải thay thế do đơn vị không thuộc tổng thể hoặc lỗi dữ liệu, cần ghi lý do và cách xử lý.

### 5.2. Kiểm tra từng đơn vị

Áp dụng cùng tiêu chí cho tất cả đơn vị trong mẫu. Với mỗi đơn vị, ghi:

- Mã hoặc định danh đơn vị.
- Nguồn bằng chứng và ngày thu thập.
- Tiêu chí đã kiểm tra.
- Kết quả đạt, không đạt hoặc chưa thể kết luận.
- Mô tả sai lệch và bằng chứng liên quan.
- Người kiểm tra và ngày thực hiện.
- Hành động xác minh bổ sung nếu cần.

Nếu tiêu chí thay đổi giữa chừng, cần đánh giá ảnh hưởng đến các đơn vị đã kiểm tra và có thể phải kiểm tra lại để bảo đảm tính nhất quán.

## 6. Đánh giá sai lệch trong mẫu

Sai lệch là trường hợp đơn vị được kiểm tra không đáp ứng tiêu chí đã xác định. Cần phân biệt sai lệch của kiểm soát với thiếu sót trong bằng chứng hoặc hạn chế của quy trình kiểm tra.

### 6.1. Phân loại sai lệch

Ví dụ với kiểm soát phê duyệt quyền:

- Không có phê duyệt.
- Phê duyệt được thực hiện sau khi quyền đã cấp.
- Người phê duyệt không có thẩm quyền.
- Phạm vi quyền được cấp khác với nội dung được phê duyệt.
- Thiếu bằng chứng để xác minh thời điểm hoặc người thực hiện.
- Hồ sơ bị thiếu hoặc không thể truy xuất.

Việc thiếu bằng chứng có thể phản ánh kiểm soát không được thực hiện, hoặc hoạt động đã thực hiện nhưng không lưu hồ sơ theo yêu cầu. Cả hai đều cần được xử lý; nhóm đánh giá phải xác minh trước khi kết luận nguyên nhân.

### 6.2. Phân biệt ngoại lệ và sai sót không liên quan

Không phải mọi khác biệt trong hồ sơ đều là sai lệch của kiểm soát. Ví dụ, một yêu cầu bị hủy trước khi cấp quyền có thể không thuộc tổng thể giao dịch đã hoàn tất, tùy mục tiêu kiểm tra. Một lỗi định dạng ngày tháng có thể không ảnh hưởng tiêu chí phê duyệt nếu thời điểm được chứng minh từ nguồn đáng tin cậy khác.

Người đánh giá cần xác định:

- Đơn vị có thuộc tổng thể không?
- Tiêu chí có áp dụng cho đơn vị đó không?
- Sai lệch có thực sự cho thấy kiểm soát không đạt không?
- Có bằng chứng thay thế đáng tin cậy không?
- Việc phân loại có nhất quán với các đơn vị khác không?

### 6.3. Tỷ lệ sai lệch quan sát

Với kiểm tra thuộc tính, tỷ lệ sai lệch quan sát trong mẫu được tính:

\[
\text{Tỷ lệ sai lệch quan sát} =
\frac{\text{Số đơn vị có sai lệch}}{\text{Tổng số đơn vị đã kiểm tra}}
\times 100\%
\]

Ví dụ, nhóm đánh giá kiểm tra 40 yêu cầu cấp quyền và phát hiện 2 yêu cầu không có phê duyệt trước khi cấp. Tỷ lệ sai lệch quan sát là:

\[
\frac{2}{40}\times 100\%=5\%
\]

Con số 5% mô tả mẫu đã kiểm tra. Nếu dùng mẫu phi thống kê, không thể tự động kết luận rằng chính xác 5% tổng thể có sai lệch. Nếu dùng mẫu thống kê, cần tính đến thiết kế, mức tin cậy và rủi ro lấy mẫu trước khi suy rộng.

### 6.4. Điều tra nguyên nhân và phạm vi

Với mỗi sai lệch, cần tìm hiểu nguyên nhân và khả năng ảnh hưởng đến các đơn vị khác. Một sai lệch có thể do:

- Người thực hiện không hiểu tiêu chí hoặc thiếu đào tạo.
- Quy trình phê duyệt không rõ hoặc có bước bàn giao bị bỏ qua.
- Công cụ cho phép cấp quyền trước khi có phê duyệt.
- Dữ liệu tổng thể hoặc hồ sơ bằng chứng không đầy đủ.
- Ngoại lệ khẩn cấp không được rà soát sau khi xử lý.

Nếu phát hiện một lỗi có thể ảnh hưởng diện rộng, cần mở rộng kiểm tra hoặc thực hiện phân tích toàn bộ dữ liệu phù hợp. Không nên chỉ ghi nhận tỷ lệ sai lệch mà bỏ qua mức độ nghiêm trọng của từng trường hợp.

## 7. Đánh giá kết quả và rủi ro lấy mẫu

Rủi ro lấy mẫu (sampling risk) là khả năng kết luận dựa trên mẫu khác với kết luận có thể đạt được nếu kiểm tra toàn bộ tổng thể. Ví dụ, mẫu có thể không chứa các trường hợp sai lệch hiếm nhưng nghiêm trọng. Rủi ro này tồn tại ngay cả khi người đánh giá thực hiện đúng quy trình.

Ngoài rủi ro lấy mẫu còn có **rủi ro ngoài lấy mẫu (non-sampling risk)**, phát sinh do tiêu chí sai, người kiểm tra hiểu sai bằng chứng, dữ liệu bị lọc thiếu hoặc thủ tục không được thực hiện đúng. Tăng cỡ mẫu không tự khắc phục được các lỗi này.

### 7.1. Đánh giá theo loại lấy mẫu

- Với mẫu thống kê, so sánh kết quả với tiêu chí và giới hạn sai lệch, đồng thời sử dụng ước lượng hoặc giới hạn thống kê phù hợp với thiết kế.
- Với mẫu phi thống kê, đánh giá bản chất, mức độ và nguyên nhân của sai lệch; kết luận cần giới hạn ở phạm vi bằng chứng đã kiểm tra.
- Với mẫu có chủ đích tập trung vào trường hợp rủi ro cao, báo cáo rõ mục tiêu phát hiện hoặc điều tra; không dùng tỷ lệ trong mẫu để đại diện tổng thể.

### 7.2. Không có sai lệch không đồng nghĩa không có rủi ro

Nếu không phát hiện sai lệch trong mẫu, điều đó chỉ cho biết các đơn vị được kiểm tra đáp ứng tiêu chí theo bằng chứng đã xem. Tổng thể vẫn có thể chứa sai lệch chưa được chọn. Với lấy mẫu thống kê, mức độ tự tin về tỷ lệ sai lệch cần được đánh giá theo cỡ mẫu và thiết kế; với lấy mẫu phi thống kê, kết luận càng cần thận trọng.

Ngoài ra, kiểm soát có thể được thực hiện đúng nhưng vẫn không xử lý đầy đủ rủi ro do thiết kế không phù hợp. Vì vậy, đánh giá hiệu lực vận hành không thay thế đánh giá hiệu quả thiết kế.

### 7.3. Khi nào cần mở rộng kiểm tra?

Cân nhắc mở rộng khi:

- Có sai lệch nghiêm trọng hoặc có thể gây hậu quả lớn.
- Nhiều sai lệch có cùng nguyên nhân hoặc tập trung trong một đơn vị.
- Kết quả vượt ngưỡng sai lệch đã xác định.
- Tổng thể không đầy đủ hoặc có dấu hiệu dữ liệu bị bỏ sót.
- Có nghi ngờ về tính toàn vẹn của bằng chứng.
- Kiểm soát có thay đổi trong kỳ hoặc được vận hành không nhất quán.
- Kết quả mẫu không đủ để trả lời câu hỏi đánh giá.

Mở rộng có thể gồm tăng mẫu, lấy mẫu bổ sung ở tầng có rủi ro cao, kiểm tra toàn bộ một nhóm hoặc dùng phân tích dữ liệu. Cần ghi lý do và mục tiêu của thủ tục mở rộng.

## 8. Ví dụ thực hành: lấy mẫu kiểm tra phê duyệt quyền truy cập

Một tổ chức muốn đánh giá kiểm soát yêu cầu phê duyệt trước khi cấp quyền truy cập vào hệ thống quản lý hồ sơ khách hàng. Trong quý, hệ thống ghi nhận 240 yêu cầu cấp hoặc thay đổi quyền đã hoàn tất.

### 8.1. Thiết kế kế hoạch

| Nội dung | Kế hoạch minh họa |
|---|---|
| Mục tiêu | Xác minh quyền được cấp đúng phạm vi và có phê duyệt hợp lệ trước khi thực hiện |
| Tổng thể | 240 yêu cầu cấp hoặc thay đổi quyền hoàn tất trong quý |
| Đơn vị lấy mẫu | Một yêu cầu cùng phê duyệt và nhật ký cấp quyền |
| Khung chọn mẫu | Báo cáo yêu cầu từ hệ thống quản lý danh tính, đối chiếu với nhật ký ứng dụng |
| Phương pháp | Chọn ngẫu nhiên đơn giản cho phần kiểm tra tổng thể; bổ sung kiểm tra có chủ đích với yêu cầu khẩn cấp |
| Tiêu chí | Có người phê duyệt đúng thẩm quyền, phê duyệt trước thời điểm cấp, quyền cấp phù hợp yêu cầu |
| Bằng chứng | Yêu cầu, phê duyệt, dấu thời gian, nhật ký cấp quyền và hồ sơ ngoại lệ |

Cỡ mẫu được xác định theo phương pháp đánh giá và mức độ tin cậy cần thiết. Nếu nhóm sử dụng phương pháp thống kê, cần lưu các tham số tính cỡ mẫu. Nếu dùng phán đoán chuyên môn, cần ghi lý do lựa chọn số lượng và giới hạn suy rộng.

### 8.2. Thực hiện kiểm tra

Với từng yêu cầu được chọn, người đánh giá:

1. Xác minh mã yêu cầu và thời điểm hoàn tất.
2. Kiểm tra người yêu cầu và người phê duyệt.
3. Xác định người phê duyệt có thẩm quyền cho loại quyền đó không.
4. So sánh thời điểm phê duyệt với thời điểm cấp quyền.
5. Đối chiếu quyền được cấp với quyền được yêu cầu và phê duyệt.
6. Kiểm tra hồ sơ ngoại lệ nếu là yêu cầu khẩn cấp.
7. Ghi kết quả và tham chiếu bằng chứng.

### 8.3. Đánh giá phát hiện

Giả sử trong 40 yêu cầu được chọn ngẫu nhiên, có 2 yêu cầu thiếu phê duyệt trước thời điểm cấp. Người đánh giá không chỉ ghi tỷ lệ 5% mà cần xác minh:

- Hai yêu cầu thuộc cùng một nhóm vận hành hay hai đơn vị khác nhau?
- Có phải quy trình khẩn cấp được dùng sai hoặc không có bước rà soát sau?
- Quyền được cấp có phải quyền đặc biệt hoặc truy cập dữ liệu nhạy cảm không?
- Có thể truy vấn toàn bộ nhật ký để tìm các trường hợp tương tự không?
- Sai lệch là cá biệt hay do cấu hình hệ thống cho phép cấp quyền trước phê duyệt?

Nếu hai trường hợp có cùng nguyên nhân từ một quy trình khẩn cấp, cần xem xét toàn bộ yêu cầu khẩn cấp trong kỳ. Kết quả mở rộng được báo cáo riêng với mẫu ban đầu. Chủ sở hữu kiểm soát cần xác định hành động khắc phục, thời hạn và cách xác minh kiểm soát đã hoạt động trở lại.

Ví dụ này minh họa cách tổ chức lấy mẫu và xử lý sai lệch; số lượng mẫu và tỷ lệ quan sát không phải ngưỡng mặc định cho mọi tổ chức.

## 9. Ghi nhận và báo cáo hồ sơ lấy mẫu

Hồ sơ cần đủ để một người khác hiểu vì sao mẫu được chọn, tái hiện cách chọn nếu phù hợp và đánh giá tính hợp lý của kết luận.

### 9.1. Nội dung tối thiểu của hồ sơ

| Trường | Nội dung |
|---|---|
| Mã kiểm soát | Mã và tên kiểm soát được đánh giá |
| Mục tiêu | Câu hỏi hoặc đặc tính cần kiểm tra |
| Tổng thể | Định nghĩa, quy mô, nguồn và kỳ thời gian |
| Đơn vị lấy mẫu | Mô tả chính xác một đơn vị |
| Khung chọn mẫu | Nguồn dữ liệu, ngày trích xuất, bộ lọc và kiểm tra tính đầy đủ |
| Phương pháp | Thống kê hay phi thống kê; kỹ thuật cụ thể |
| Cỡ mẫu | Số lượng và căn cứ xác định |
| Quy tắc chọn | Cách tạo lựa chọn, tiêu chí phân tầng hoặc phán đoán |
| Tiêu chí kiểm tra | Điều kiện đạt, không đạt và chưa thể kết luận |
| Kết quả | Đơn vị đã kiểm tra, sai lệch và bằng chứng tham chiếu |
| Đánh giá | Ảnh hưởng, giới hạn suy rộng và rủi ro lấy mẫu |
| Hành động | Mở rộng, khắc phục, người phụ trách và thời hạn |
| Người thực hiện | Người chọn mẫu, người kiểm tra và người rà soát |

### 9.2. Bảng kết quả mẫu

Một bảng làm việc có thể dùng các cột:

| Mã đơn vị | Ngày | Bằng chứng tham chiếu | Tiêu chí 1 | Tiêu chí 2 | Kết quả | Ghi chú sai lệch |
|---|---|---|---|---|---|---|
| REQ-001 | 05/04 | EV-001 | Đạt | Đạt | Đạt | |
| REQ-014 | 12/04 | EV-014 | Không đạt | Đạt | Sai lệch | Phê duyệt sau khi cấp |
| REQ-027 | 20/04 | EV-027 | Đạt | Đạt | Đạt | |

Trong hồ sơ thật, cần thay các mã minh họa bằng định danh có thể truy xuất và bảo vệ dữ liệu theo chính sách. Nếu một tiêu chí không thể kiểm tra vì thiếu bằng chứng, ghi “chưa thể kết luận” và nêu hành động xác minh; không tự coi là đạt.

### 9.3. Cách trình bày kết luận

Báo cáo nên nêu:

- Mục tiêu và phạm vi kiểm tra.
- Phương pháp, cỡ mẫu và cơ sở chọn mẫu.
- Tính đầy đủ của tổng thể và các giới hạn.
- Kết quả quan sát, sai lệch và mức độ nghiêm trọng.
- Cách xử lý hoặc mở rộng kiểm tra.
- Kết luận có giới hạn phù hợp với phương pháp.
- Hành động, người phụ trách và thời hạn.

Không nên chỉ báo cáo “đã kiểm tra 40 hồ sơ, đạt 95%” mà không nêu tổng thể, tiêu chí, cách chọn và hai trường hợp không đạt. Tỷ lệ không có ngữ cảnh có thể dẫn đến quyết định sai.

## 10. Vai trò và trách nhiệm

Lấy mẫu bằng chứng cần sự phối hợp giữa người sở hữu kiểm soát, người cung cấp dữ liệu và người đánh giá.

- **Chủ sở hữu kiểm soát:** xác nhận mục tiêu, phạm vi và cách hoạt động; cung cấp nguồn bằng chứng và giải thích ngoại lệ.
- **Người vận hành kiểm soát:** cung cấp hồ sơ thực hiện và làm rõ các bước đã tiến hành.
- **Người đánh giá:** thiết kế mẫu, chọn đơn vị, kiểm tra bằng chứng, ghi nhận sai lệch và đưa ra kết luận trong phạm vi.
- **Chủ sở hữu rủi ro:** xem xét ảnh hưởng của sai lệch, đánh giá rủi ro còn lại và quyết định hành động theo thẩm quyền.
- **Bộ phận quản trị rủi ro hoặc kiểm soát nội bộ:** hướng dẫn phương pháp, kiểm tra chất lượng hồ sơ và theo dõi hành động.
- **Kiểm toán nội bộ hoặc bên đánh giá độc lập:** thực hiện đánh giá theo phạm vi, tiêu chuẩn và mức độ độc lập được giao.

Người đánh giá cần giữ tính khách quan khi chọn mẫu và phân loại kết quả. Chủ sở hữu kiểm soát có thể giải thích bằng chứng nhưng không nên tự loại bỏ đơn vị khỏi mẫu chỉ vì kết quả bất lợi.

## 11. Lỗi thường gặp khi lấy mẫu

| Lỗi | Rủi ro tạo ra | Cách hạn chế |
|---|---|---|
| Không xác định rõ tổng thể | Mẫu không phản ánh đúng phạm vi kiểm soát | Ghi rõ hệ thống, kỳ, loại đơn vị và tiêu chí bao gồm |
| Khung chọn mẫu thiếu | Một số nhóm giao dịch không có cơ hội được chọn | Đối chiếu với nguồn dữ liệu độc lập và kiểm tra tính đầy đủ |
| Chọn hồ sơ dễ tìm | Tạo thiên lệch và bỏ qua trường hợp khó truy xuất | Dùng phương pháp chọn đã xác định, ghi mọi trường hợp không tìm được |
| Thay đơn vị có sai lệch | Làm kết quả tốt giả tạo | Không thay thế chỉ vì kết quả bất lợi; ghi nhận và xử lý theo quy tắc |
| Dùng mẫu rủi ro cao để suy rộng tổng thể | Kết luận sai về tỷ lệ sai lệch chung | Báo cáo riêng mẫu có chủ đích và mẫu đại diện |
| Cỡ mẫu theo thói quen | Không có căn cứ cho mức tin cậy hoặc độ bao phủ | Ghi yếu tố và lý do xác định cỡ mẫu |
| Tiêu chí không nhất quán | Kết quả giữa các đơn vị không so sánh được | Xây tiêu chí trước khi kiểm tra và hiệu chỉnh có kiểm soát |
| Coi thiếu bằng chứng là đạt | Bỏ qua kiểm soát không thể chứng minh | Phân loại “chưa thể kết luận” và xác minh |
| Suy rộng quá mức | Kết luận vượt ngoài khả năng của thiết kế | Nêu giới hạn thống kê hoặc giới hạn phán đoán |
| Không điều tra nguyên nhân | Sai lệch lặp lại nhưng không được xử lý | Phân tích nguyên nhân, phạm vi và hành động khắc phục |
| Chỉ nhìn tỷ lệ, bỏ qua mức độ | Một sai lệch nghiêm trọng bị xem nhẹ | Đánh giá cả tần suất, bản chất và tác động từng trường hợp |

## 12. Danh sách kiểm tra cho người thực hiện

Trước khi chọn mẫu:

- Mục tiêu kiểm tra và tiêu chí đã rõ chưa?
- Tổng thể và kỳ thời gian đã được định nghĩa chưa?
- Khung chọn mẫu có đầy đủ và đáng tin cậy không?
- Đơn vị lấy mẫu có phù hợp với bằng chứng cần kiểm tra không?
- Phương pháp và cỡ mẫu có căn cứ không?
- Quy tắc chọn và cách xử lý đơn vị không thể kiểm tra đã được xác định chưa?

Trong khi kiểm tra:

- Mỗi đơn vị có được kiểm tra theo cùng tiêu chí không?
- Bằng chứng có nguồn gốc và phạm vi phù hợp không?
- Sai lệch có được mô tả cụ thể và tham chiếu được không?
- Trường hợp thiếu bằng chứng có được phân biệt với trường hợp đạt không?
- Có dấu hiệu sai lệch mang tính hệ thống cần mở rộng kiểm tra không?

Khi kết luận:

- Kết quả có giới hạn đúng theo phương pháp chọn mẫu không?
- Có nêu tỷ lệ quan sát và cách diễn giải phù hợp không?
- Đã xem xét mức độ nghiêm trọng và nguyên nhân của từng sai lệch chưa?
- Có ghi hành động, người phụ trách và thời hạn không?
- Hồ sơ có đủ để người khác tái hiện hoặc rà soát không?

## 13. Tự kiểm tra

### Câu hỏi 1

Một người đánh giá chọn 20 hồ sơ gần nhất vì chúng dễ truy cập và phát hiện không có sai lệch. Có thể kết luận kiểm soát hoạt động hiệu quả trong cả năm không? Vì sao?

**Gợi ý:** không thể kết luận như vậy. Mẫu thuận tiện tập trung vào hồ sơ gần nhất, có thể bỏ sót các thời điểm khác hoặc các nhóm giao dịch khác. Cần xác định tổng thể cả năm, phương pháp chọn phù hợp và giới hạn của mẫu.

### Câu hỏi 2

Vì sao cần xác minh tính đầy đủ của khung chọn mẫu trước khi chọn đơn vị?

**Gợi ý:** nếu danh sách thiếu giao dịch, hệ thống hoặc nhóm tài khoản, những đơn vị đó không có cơ hội được chọn. Kết quả có thể chỉ phản ánh phần dữ liệu có mặt trong danh sách và làm sai lệch kết luận.

### Câu hỏi 3

Nhóm đánh giá chọn ngẫu nhiên 50 yêu cầu cấp quyền và phát hiện 3 yêu cầu thiếu phê duyệt. Nhóm nên làm gì trước khi kết luận?

**Gợi ý:** xác minh từng trường hợp, phân loại sai lệch, kiểm tra thời điểm và thẩm quyền phê duyệt, tìm nguyên nhân chung, đánh giá mức độ ảnh hưởng và xem xét thiết kế lấy mẫu trước khi suy rộng. Nếu có dấu hiệu vấn đề hệ thống, cần mở rộng kiểm tra.

### Câu hỏi 4

Một nhóm chọn có chủ đích toàn bộ giao dịch có quyền đặc biệt. Tỷ lệ sai lệch trong nhóm này có thể được dùng để ước lượng tỷ lệ sai lệch của mọi giao dịch không?

**Gợi ý:** không, vì nhóm được chọn theo đặc điểm rủi ro và không có cơ hội chọn đồng đều như mẫu xác suất. Kết quả phù hợp để đánh giá nhóm quyền đặc biệt hoặc điều tra vấn đề cụ thể, cần báo cáo đúng phạm vi.

### Bài tập thực hành

Chọn một kiểm soát giả định, chẳng hạn phê duyệt quyền truy cập, rà soát nhà cung cấp, quản lý thay đổi hoặc xử lý cảnh báo. Hãy lập kế hoạch lấy mẫu:

| Nội dung | Yêu cầu |
|---|---|
| Mục tiêu | Nêu đặc tính kiểm soát cần kiểm tra |
| Tổng thể | Định nghĩa loại đơn vị, kỳ thời gian và quy mô dự kiến |
| Khung chọn mẫu | Nêu nguồn dữ liệu và cách xác minh tính đầy đủ |
| Đơn vị lấy mẫu | Mô tả hồ sơ hoặc sự kiện cấu thành một đơn vị |
| Phương pháp | Chọn thống kê hoặc phi thống kê và giải thích lý do |
| Cỡ mẫu | Nêu cơ sở xác định, các giả định và giới hạn |
| Tiêu chí | Viết điều kiện đạt, sai lệch và chưa thể kết luận |
| Đánh giá | Nêu cách xử lý sai lệch và điều kiện mở rộng kiểm tra |
| Hồ sơ | Xác định dữ liệu cần lưu để người khác rà soát lại |

Sau khi lập kế hoạch, hãy kiểm tra xem một người khác có thể tái hiện tổng thể, cách chọn và tiêu chí kiểm tra từ hồ sơ hay không. Nếu không, cần bổ sung định nghĩa, nguồn hoặc quy tắc lựa chọn.

## Ghi nhớ

Evidence sampling là cách chọn một phần đơn vị từ tổng thể để kiểm tra bằng chứng về một đặc tính kiểm soát. Kết quả chỉ đáng tin khi mục tiêu, tổng thể, đơn vị, khung chọn mẫu, phương pháp và tiêu chí được xác định rõ. Lấy mẫu thống kê có thể hỗ trợ suy luận định lượng khi đáp ứng các giả định; lấy mẫu phi thống kê hữu ích cho kiểm tra có chủ đích nhưng cần giới hạn kết luận. Người đánh giá phải ghi nhận sai lệch, xem xét rủi ro lấy mẫu và ngoài lấy mẫu, mở rộng kiểm tra khi cần và lưu hồ sơ đủ để truy vết.
