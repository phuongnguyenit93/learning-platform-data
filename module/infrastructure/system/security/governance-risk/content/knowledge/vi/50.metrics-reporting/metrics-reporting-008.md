# Tránh metric gây hành vi sai

Chỉ số (metric) giúp tổ chức biến trạng thái an toàn thông tin và quản trị rủi ro thành thông tin có thể theo dõi, so sánh và dùng để ra quyết định. Tuy nhiên, chỉ số cũng tác động đến cách con người ưu tiên công việc. Khi một con số được gắn với mục tiêu, đánh giá hiệu suất, tiền thưởng hoặc áp lực báo cáo, nhân viên có thể tập trung tối ưu con số đó thay vì kết quả mà tổ chức thực sự muốn đạt được.

Ví dụ, nếu nhóm vận hành chỉ được đánh giá bằng thời gian đóng ticket, họ có thể đóng ticket sớm khi vấn đề chưa được xử lý triệt để. Nếu bộ phận an toàn thông tin được đánh giá bằng số lượng lỗ hổng đã đóng, họ có thể ưu tiên các lỗ hổng dễ xử lý thay vì các lỗ hổng nguy hiểm nhất. Nếu lãnh đạo đặt mục tiêu “không có sự cố”, nhân viên có thể ngại báo cáo sự cố nhỏ và near miss. Báo cáo khi đó trông tốt hơn trong khi rủi ro thực tế không giảm.

Hiện tượng này thường được giải thích qua định luật Goodhart: khi một thước đo trở thành mục tiêu, nó có thể mất giá trị như một thước đo. Campbell's law cũng cảnh báo rằng việc sử dụng một chỉ số định lượng để ra quyết định càng quan trọng thì áp lực làm sai lệch chỉ số và quá trình mà chỉ số đó đại diện càng lớn. Hai ý tưởng này không có nghĩa là không nên đặt mục tiêu hoặc đo lường. Chúng nhắc tổ chức phải thiết kế hệ thống đo lường có cân bằng, kiểm chứng được và xem xét hành vi mà nó tạo ra.

Bài học này tập trung vào cách nhận diện metric có thể gây hành vi sai, thiết kế chỉ số cân bằng, kiểm soát việc sử dụng chỉ số trong đánh giá hiệu suất và báo cáo GRC, cũng như kiểm tra tác động ngoài dự kiến. Mục tiêu cuối cùng là dùng số liệu để cải thiện khả năng bảo vệ tổ chức, thay vì khuyến khích việc làm đẹp báo cáo.

## 1. Metric có thể thay đổi hành vi như thế nào?

Một metric ban đầu chỉ mô tả một khía cạnh của hoạt động. Khi được đưa vào dashboard hoặc gắn với trách nhiệm, nó bắt đầu ảnh hưởng đến quyết định. Người thực hiện thường sẽ hỏi:

- Chỉ số nào được lãnh đạo chú ý?
- Chỉ số nào ảnh hưởng đến đánh giá hoặc tiền thưởng?
- Công việc nào giúp đạt mục tiêu nhanh nhất?
- Những hoạt động nào không được đo và có thể bị bỏ qua?
- Có cách nào cải thiện con số mà không cần cải thiện kết quả thực tế?

Nếu chỉ đo số ticket đóng, chất lượng xử lý có thể bị bỏ qua. Nếu chỉ đo số ngày chưa có sự cố, việc báo cáo có thể bị trì hoãn. Nếu chỉ đo tỷ lệ hoàn thành đào tạo, người học có thể bấm hoàn tất mà không hiểu nội dung.

### 1.1. Chuỗi tác động của một metric

~~~mermaid
flowchart TD
    A["Tổ chức chọn một metric"] --> B["Đặt mục tiêu, ngưỡng hoặc phần thưởng"]
    B --> C["Nhân viên thay đổi ưu tiên và hành vi"]
    C --> D["Kết quả thực tế thay đổi"]
    C --> E["Phát sinh cách tối ưu con số"]
    E --> F["Dữ liệu có thể bị lệch hoặc mất ý nghĩa"]
    D --> G["Tổ chức ra quyết định dựa trên báo cáo"]
    F --> G
    G --> H["Kiểm tra tác động và điều chỉnh metric"]
~~~

Chuỗi tác động có thể tích cực nếu metric phản ánh đúng kết quả và người thực hiện có quyền cải thiện nó. Nó có thể tiêu cực nếu metric chỉ đo một phần công việc, bỏ qua chất lượng hoặc tạo động cơ che giấu vấn đề.

### 1.2. Metric là mô hình giản lược

Không một chỉ số đơn lẻ nào mô tả toàn bộ trạng thái an toàn thông tin. Tỷ lệ vá lỗ hổng không thể tự nó chứng minh hệ thống an toàn; số sự cố thấp không chứng minh năng lực phát hiện tốt; số cuộc diễn tập hoàn thành không chứng minh tổ chức có thể phục hồi dịch vụ.

Metric luôn dựa trên một định nghĩa, phạm vi, nguồn dữ liệu và giả định. Khi các yếu tố đó thay đổi, ý nghĩa của con số cũng thay đổi. Vì vậy, cần báo cáo cả bối cảnh và giới hạn thay vì trình bày một con số như sự thật đầy đủ.

## 2. Phân biệt các loại chỉ số

Trước khi thiết kế chỉ số, cần xác định nó đang đo điều gì và dùng để ra quyết định nào.

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Metric | Phép đo định lượng hoặc định tính về một trạng thái hay hoạt động | Số tài khoản đặc quyền, thời gian xử lý sự cố |
| KPI | Chỉ số theo dõi hiệu quả thực hiện so với mục tiêu | Tỷ lệ hoàn thành rà soát quyền đúng hạn |
| KRI | Chỉ số cảnh báo mức phơi nhiễm hoặc xu hướng rủi ro | Số lỗ hổng nghiêm trọng quá hạn |
| KCI | Chỉ số theo dõi trạng thái hoặc hiệu quả kiểm soát | Tỷ lệ tài khoản đặc quyền có MFA |
| Target | Mức kết quả mong muốn trong một kỳ | Hoàn thành rà soát quyền trước ngày quy định |
| Threshold | Ngưỡng kích hoạt cảnh báo hoặc hành động | Khi số quyền tạm thời quá hạn lớn hơn ngưỡng |
| Limit | Giới hạn không được vượt nếu không có quyết định xử lý phù hợp | Thời gian gián đoạn tối đa đã được phê duyệt |
| Guardrail metric | Chỉ số bảo vệ chất lượng hoặc giới hạn khi tối ưu một mục tiêu khác | Tỷ lệ ticket mở lại sau khi đóng |

Một metric có thể được sử dụng như KPI hoặc KRI tùy mục đích. Ví dụ, số lượng lỗ hổng nghiêm trọng có thể là KRI để theo dõi phơi nhiễm, đồng thời là đầu vào cho KPI về thời gian xử lý. Cần ghi rõ cách sử dụng để tránh người xem hiểu sai.

### 2.1. Chỉ số dẫn dắt và chỉ số kết quả

- **Leading indicator:** Theo dõi điều kiện hoặc hành vi có thể báo trước rủi ro, như tỷ lệ tài khoản đặc quyền chưa được rà soát.
- **Lagging indicator:** Theo dõi kết quả đã xảy ra, như số sự cố truy cập trái phép hoặc tổn thất.

Leading indicator hữu ích để hành động sớm nhưng có thể chỉ là proxy yếu. Lagging indicator phản ánh hậu quả thực tế nhưng thường đến muộn. Một hệ thống đo lường tốt kết hợp cả hai và kiểm tra xem leading indicator có thực sự liên quan đến kết quả hay không.

### 2.2. Đầu vào, hoạt động, đầu ra và kết quả

| Nhóm | Đo điều gì? | Ví dụ an toàn thông tin |
|---|---|---|
| Input | Nguồn lực được cung cấp | Ngân sách, số chuyên viên, giờ đào tạo |
| Activity | Công việc được thực hiện | Số lần rà soát quyền, số lần kiểm thử |
| Output | Sản phẩm trực tiếp của hoạt động | Báo cáo đánh giá, ticket khắc phục |
| Outcome | Thay đổi có ý nghĩa đối với rủi ro hoặc năng lực | Giảm quyền không cần thiết, phục hồi đạt RTO |
| Impact | Ảnh hưởng đến mục tiêu tổ chức | Giảm gián đoạn, giảm tác động đến khách hàng |

Đếm hoạt động hoặc đầu ra thường dễ hơn đo outcome và impact. Tuy nhiên, nếu chỉ đo hoạt động, tổ chức có thể hoàn thành nhiều việc mà không cải thiện rủi ro.

## 3. Các cơ chế tạo hành vi sai

Metric có thể gây lệch hành vi theo nhiều cách. Nhận diện cơ chế giúp tổ chức dự đoán tác động trước khi áp dụng mục tiêu.

### 3.1. Tối ưu proxy thay cho kết quả

Proxy là chỉ số thay thế dùng để đại diện cho một kết quả khó đo trực tiếp. Ví dụ, tỷ lệ nhân viên hoàn thành đào tạo được dùng làm đại diện cho mức độ nhận thức an toàn thông tin. Nhưng hoàn thành khóa học không đồng nghĩa nhân viên có thể nhận diện phishing hoặc xử lý dữ liệu đúng cách.

Nếu proxy trở thành mục tiêu duy nhất, người thực hiện có thể tối ưu proxy mà không cải thiện kết quả. Cần bổ sung bằng chứng về hành vi hoặc outcome.

### 3.2. Chọn việc dễ thay vì việc quan trọng

Khi mục tiêu dựa trên số lượng, người thực hiện có thể chọn các công việc dễ đóng, dễ chứng minh hoặc ít phụ thuộc. Nhóm xử lý lỗ hổng có thể vá nhiều lỗ hổng mức thấp để tăng tỷ lệ hoàn thành trong khi lỗ hổng có thể khai thác trên hệ thống trọng yếu vẫn tồn tại.

Giải pháp là phân loại theo mức độ rủi ro, mức phơi bày, tài sản và khả năng khai thác; đồng thời báo cáo tuổi tồn tại và mức nghiêm trọng của backlog.

### 3.3. Chuyển vấn đề ra khỏi phạm vi đo

Nếu một đơn vị chỉ bị đánh giá bằng ticket trong hệ thống của mình, họ có thể chuyển ticket sang nhóm khác hoặc đóng ticket rồi mở yêu cầu mới. Con số của đơn vị trông tốt hơn nhưng vấn đề vẫn tồn tại.

Cần đo kết quả đầu cuối, lịch sử chuyển giao, ticket mở lại và thời gian vấn đề tồn tại qua các nhóm.

### 3.4. Che giấu, trì hoãn hoặc hạ mức phân loại

Nếu số sự cố được dùng để xếp hạng đơn vị, nhân viên có thể trì hoãn báo cáo hoặc phân loại sự cố thành yêu cầu hỗ trợ thông thường. Khi đó, tổ chức mất dữ liệu về mức phơi nhiễm và khả năng phát hiện.

Cần tách mục tiêu giảm sự cố gây hại khỏi việc khuyến khích báo cáo minh bạch. Báo cáo sớm một near miss có thể là hành vi tốt, ngay cả khi nó làm số lượng báo cáo tăng.

### 3.5. Tối ưu trong kỳ, gây hại dài hạn

Áp lực đạt mục tiêu cuối tháng hoặc cuối quý có thể khiến nhóm trì hoãn nâng cấp, bỏ qua kiểm thử, tắt cảnh báo hoặc chọn biện pháp tạm thời không bền vững. Báo cáo kỳ này tốt lên nhưng nợ kỹ thuật và rủi ro tương lai tăng.

Nên theo dõi cả xu hướng dài hạn, tuổi ngoại lệ, phát hiện lặp lại và chi phí duy trì biện pháp tạm thời.

### 3.6. Làm sai lệch dữ liệu hoặc cách tính

Metric có thể bị tác động bằng cách thay đổi timestamp, định nghĩa mẫu số, bỏ bản ghi khó xử lý, thay đổi phạm vi hoặc chọn thời điểm chụp dữ liệu thuận lợi. Đây có thể là thao túng có chủ ý hoặc kết quả của định nghĩa thiếu rõ ràng.

Cần quản lý định nghĩa, nguồn, phiên bản, quyền sửa dữ liệu và audit trail. Khi thay đổi phương pháp, phải ghi lại ảnh hưởng đến khả năng so sánh.

## 4. Goodhart và Campbell trong quản trị an toàn thông tin

### 4.1. Định luật Goodhart

Khi một thước đo trở thành mục tiêu, người tham gia có động cơ tập trung cải thiện con số. Mối quan hệ giữa metric và kết quả ban đầu có thể suy yếu vì hành vi thay đổi.

Ví dụ: thời gian trung bình xử lý sự cố thấp ban đầu phản ánh khả năng ứng phó nhanh. Khi chỉ số này được dùng làm mục tiêu cứng, nhóm có thể đóng sự cố trước khi xác minh nguyên nhân hoặc chia một sự cố lớn thành nhiều ticket nhỏ. Thời gian báo cáo giảm nhưng chất lượng xử lý không tăng.

### 4.2. Campbell's law

Campbell's law nhấn mạnh rủi ro khi chỉ số định lượng có vai trò lớn trong quyết định xã hội hoặc tổ chức. Áp lực thành tích có thể làm sai lệch dữ liệu và làm hỏng hoạt động mà chỉ số định đại diện.

Ví dụ: nếu đơn vị bị phạt vì có nhiều phát hiện kiểm toán, họ có thể giảm phạm vi kiểm tra hoặc tránh ghi nhận phát hiện. Số phát hiện giảm nhưng khả năng đảm bảo không được cải thiện.

### 4.3. Cách áp dụng hai cảnh báo này

- Không dùng một metric duy nhất làm đại diện cho một mục tiêu phức tạp.
- Xác định hành vi mà metric có thể khuyến khích.
- Bổ sung guardrail và counter-metric để kiểm tra mặt trái.
- Dùng đánh giá định tính và bằng chứng độc lập.
- Không thưởng/phạt máy móc theo số liệu chưa được xác minh.
- Kiểm tra xem metric có còn tương quan với kết quả mong muốn không.
- Rà soát định kỳ khi hành vi hoặc bối cảnh thay đổi.

## 5. Những metric dễ gây hành vi sai

| Metric đơn lẻ | Hành vi có thể phát sinh | Điều cần đo bổ sung |
|---|---|---|
| Số ticket đóng | Đóng sớm, chia nhỏ ticket, chọn việc dễ | Ticket mở lại, chất lượng xử lý, mức độ rủi ro |
| MTTR trung bình | Đóng sự cố trước khi phục hồi hoàn toàn | Thời gian đến khôi phục thực, tái diễn, mức độ ảnh hưởng |
| Số sự cố | Không báo cáo hoặc hạ mức phân loại | Near miss, mức độ nghiêm trọng, chất lượng báo cáo và xu hướng phát hiện |
| Tỷ lệ vá lỗ hổng | Ưu tiên lỗ hổng dễ vá | Phơi bày, khả năng khai thác, critical asset, tuổi lỗ hổng |
| Tỷ lệ hoàn thành đào tạo | Bấm hoàn tất mà không học | Kiểm tra kiến thức, hành vi thực tế và kết quả theo vai trò |
| Tỷ lệ click phishing simulation | Né email hoặc không tương tác với mô phỏng | Tỷ lệ báo cáo, hành vi xác minh và thiết kế mô phỏng |
| Số phát hiện kiểm toán | Thu hẹp phạm vi hoặc tránh ghi nhận | Mức độ nghiêm trọng, phát hiện lặp lại, chất lượng khắc phục |
| Số ngày không có sự cố | Che giấu sự kiện hoặc trì hoãn báo cáo | Mức độ minh bạch, near miss, tổn thất và năng lực phát hiện |
| Tỷ lệ tuân thủ | Đánh dấu hoàn thành hình thức | Bằng chứng, phạm vi, hiệu quả vận hành và ngoại lệ |
| Số cuộc diễn tập | Tổ chức bài tập dễ để đạt số lượng | Mục tiêu kiểm tra, phát hiện, retest và năng lực phục hồi |
| Uptime tổng thể | Bỏ qua lỗi ở nhóm người dùng hoặc chức năng trọng yếu | SLI theo hành trình người dùng, lỗi theo khu vực và mức dịch vụ |
| Điểm rủi ro tổng hợp | Điều chỉnh điểm hoặc trọng số để báo cáo đẹp | Thành phần điểm, thay đổi phương pháp, rủi ro vượt appetite |

Không phải các metric trên đều xấu. Chúng trở nên nguy hiểm khi được sử dụng tách rời, không có định nghĩa, không có guardrail hoặc gắn với phần thưởng theo cách khiến người thực hiện tối ưu con số.

## 6. Nguyên tắc thiết kế metric an toàn

### 6.1. Bắt đầu từ quyết định cần hỗ trợ

Trước khi chọn metric, hãy hỏi:

- Ai sẽ dùng số liệu?
- Họ cần đưa ra quyết định nào?
- Quyết định cần được đưa ra sớm đến mức nào?
- Metric có thể thay đổi hành động cụ thể nào?
- Nếu số liệu tăng hoặc giảm, người dùng sẽ làm gì?

Nếu không có quyết định hoặc hành động liên quan, metric có thể không cần được thu thập thường xuyên.

### 6.2. Đo outcome khi có thể

Ưu tiên đo kết quả có ý nghĩa, ví dụ dữ liệu có thể khôi phục trong RPO, quyền không còn phù hợp được thu hồi, lỗ hổng rủi ro cao được giảm phơi bày hoặc sự cố không tái diễn. Nếu chỉ đo output, hãy nêu rõ giới hạn và liên kết nó với outcome cần kiểm chứng.

### 6.3. Dùng bộ chỉ số cân bằng

Mỗi mục tiêu quan trọng nên có nhiều góc nhìn bổ trợ:

- Tốc độ và chất lượng.
- Khối lượng và mức độ rủi ro.
- Phòng ngừa và phát hiện.
- Kết quả và trải nghiệm người dùng.
- Tuân thủ và hiệu quả kiểm soát.
- Kết quả ngắn hạn và xu hướng dài hạn.

Không cần tạo quá nhiều metric. Chọn số ít chỉ số có ý nghĩa và hiểu được mối quan hệ giữa chúng.

### 6.4. Bổ sung guardrail và counter-metric

Guardrail bảo vệ một giới hạn hoặc chất lượng không được hy sinh khi tối ưu metric chính. Counter-metric cung cấp góc nhìn đối trọng để phát hiện tác dụng phụ.

Ví dụ, nếu mục tiêu là giảm MTTR, guardrail có thể là tỷ lệ sự cố mở lại và tỷ lệ khôi phục được xác minh. Nếu mục tiêu là tăng tỷ lệ vá đúng hạn, counter-metric có thể là tỷ lệ thay đổi gây gián đoạn hoặc rollback.

### 6.5. Phân đoạn theo rủi ro

Không gộp mọi hệ thống, dữ liệu và sự cố vào một tỷ lệ. Nên phân đoạn theo:

- Mức trọng yếu của tài sản và dịch vụ.
- Mức nhạy cảm của dữ liệu.
- Mức độ phơi bày Internet.
- Khả năng khai thác và mức nghiêm trọng.
- Đơn vị, môi trường và khu vực.
- Loại nhà cung cấp và mức phụ thuộc.
- Vai trò và nhóm người dùng.

Một tỷ lệ trung bình toàn tổ chức có thể che giấu nhóm nhỏ nhưng rủi ro cao.

### 6.6. Không tạo động cơ đổ lỗi

Chỉ số nên giúp phát hiện vấn đề trong hệ thống và cải thiện năng lực. Nếu mọi lỗi đều bị gắn với đánh giá cá nhân, nhân viên có thể ngại báo cáo và chia sẻ bài học. Cần phân biệt sai sót thiện chí, vấn đề quy trình, thiếu nguồn lực và hành vi cố ý vi phạm.

## 7. Thiết kế metric theo cấu trúc chuẩn

Một metric nên có hồ sơ định nghĩa (metric specification) trước khi đưa vào dashboard hoặc gắn với mục tiêu.

| Trường | Câu hỏi cần trả lời |
|---|---|
| Mã và tên | Metric có định danh ổn định và tên dễ hiểu không? |
| Mục đích | Quyết định hoặc mục tiêu nào được hỗ trợ? |
| Định nghĩa | Chính xác điều gì được đếm hoặc đo? |
| Công thức | Tử số, mẫu số, đơn vị và cách xử lý ngoại lệ là gì? |
| Phạm vi | Hệ thống, nhóm, thời gian và đối tượng nào thuộc phạm vi? |
| Nguồn | Dữ liệu lấy từ hệ thống hoặc hồ sơ nào? |
| Tần suất | Thu thập và báo cáo khi nào? |
| Owner | Ai chịu trách nhiệm định nghĩa, chất lượng và phản hồi? |
| Target | Mức mong muốn và căn cứ đặt mục tiêu? |
| Threshold/limit | Khi nào cảnh báo hoặc chuyển cấp? |
| Guardrail | Chất lượng hoặc giới hạn nào phải được bảo vệ? |
| Hành động | Người nhận làm gì khi chỉ số thay đổi? |
| Giới hạn | Metric không đo được điều gì? |
| Phiên bản | Định nghĩa hoặc công thức đã thay đổi khi nào? |
| Bằng chứng | Có thể truy xuất dữ liệu gốc và lịch sử tính toán không? |

### 7.1. Ví dụ metric specification

**Tên:** Tỷ lệ lỗ hổng nghiêm trọng quá hạn trên tài sản trọng yếu.

- Mục đích: Cảnh báo phơi bày kỹ thuật kéo dài trên tài sản có tác động cao.
- Định nghĩa: Tỷ lệ lỗ hổng được phân loại nghiêm trọng, đã quá SLA xử lý, trên tổng số lỗ hổng nghiêm trọng thuộc phạm vi tài sản trọng yếu.
- Tử số: Số lỗ hổng đáp ứng cả điều kiện mức nghiêm trọng, quá hạn và tài sản trọng yếu.
- Mẫu số: Tổng lỗ hổng nghiêm trọng còn mở trên tài sản trọng yếu tại thời điểm chụp.
- Nguồn: Vulnerability management và asset inventory.
- Phân đoạn: Theo Internet exposure, hệ thống sản xuất, khả năng khai thác và owner.
- Guardrail: Không giảm số bằng cách hạ mức nghiêm trọng nếu không có căn cứ và phê duyệt.
- Hành động: Owner đánh giá biện pháp giảm phơi bày; nhóm an toàn thông tin chuyển cấp theo ngưỡng.
- Giới hạn: Chỉ số không phản ánh đầy đủ lỗ hổng chưa được phát hiện hoặc tài sản chưa có trong inventory.

## 8. Công thức, mẫu số và phạm vi

Nhiều hành vi sai bắt nguồn từ công thức mơ hồ. Tổ chức cần xác định tử số, mẫu số, thời điểm chụp, phạm vi đủ điều kiện và cách xử lý dữ liệu thiếu.

### 8.1. Tỷ lệ

Một tỷ lệ tổng quát:

\[
\text{Tỷ lệ} = \frac{\text{Số trường hợp đáp ứng điều kiện}}{\text{Tổng số trường hợp đủ điều kiện}} \times 100\%
\]

Ví dụ, tỷ lệ tài khoản đặc quyền có MFA phải tính trên số tài khoản đặc quyền đang hoạt động thuộc phạm vi. Cần quy định cách xử lý tài khoản dịch vụ, tài khoản khẩn cấp, tài khoản bị khóa và ngoại lệ được phê duyệt. Không được tự ý loại trường hợp khó xử lý khỏi mẫu số.

### 8.2. Mẫu số thay đổi

Nếu mẫu số thay đổi giữa các kỳ, tỷ lệ có thể cải thiện hoặc xấu đi mà không phản ánh thay đổi kiểm soát. Ví dụ, tỷ lệ vá đúng hạn tăng khi nhóm loại các tài sản chưa được inventory khỏi phạm vi.

Cần báo cáo cả:

- Tử số và mẫu số.
- Tỷ lệ.
- Số lượng tài sản hoặc trường hợp ngoài phạm vi.
- Tỷ lệ bao phủ inventory.
- Thay đổi phạm vi và lý do.

### 8.3. Trung bình và phân vị

Giá trị trung bình có thể che giấu một số trường hợp rất chậm. Với thời gian xử lý sự cố hoặc khắc phục lỗ hổng, nên cân nhắc median, percentile như P90 hoặc P95 và phân bố theo mức nghiêm trọng.

Ví dụ, MTTR trung bình là 4 giờ có thể che giấu 5% sự cố kéo dài nhiều ngày. Báo cáo cần cho thấy cả phân vị cao và sự cố vượt mục tiêu.

### 8.4. Định nghĩa thời gian

Với thời gian xử lý, cần quy định:

- Mốc bắt đầu: phát hiện, xác nhận, tạo ticket hay kích hoạt quy trình?
- Mốc kết thúc: đóng ticket, cô lập, khôi phục dịch vụ hay xác minh hoàn toàn?
- Có tính thời gian chờ nhà cung cấp hoặc người dùng không?
- Có loại trừ thời gian ngoài giờ không?
- Ticket tạm dừng hoặc mở lại được xử lý thế nào?

Không nên dùng một tên như MTTR mà không xác định R là response, repair hay recovery. Tên và định nghĩa cần nhất quán trong toàn bộ báo cáo.

### 8.5. Tỷ lệ không phải xác suất

Một tỷ lệ hoàn thành hoặc tỷ lệ phát hiện không tự động là xác suất rủi ro. Không nên diễn giải điểm số ordinal hoặc tỷ lệ hoạt động thành xác suất tổn thất nếu chưa có mô hình và dữ liệu phù hợp.

## 9. Thiết kế bộ chỉ số cân bằng

Một mục tiêu an toàn thông tin nên được theo dõi bằng một nhóm chỉ số bổ trợ, không chỉ một con số duy nhất.

### 9.1. Ví dụ: Quản lý lỗ hổng

| Góc nhìn | Metric | Câu hỏi |
|---|---|---|
| Phơi bày | Số lỗ hổng nghiêm trọng trên tài sản Internet-facing | Mức nguy hiểm hiện tại là bao nhiêu? |
| Tốc độ | Thời gian đến khi giảm phơi bày hoặc khắc phục | Tổ chức phản ứng nhanh đến đâu? |
| Chất lượng | Tỷ lệ tái xuất hiện hoặc rollback sau vá | Biện pháp có bền vững không? |
| Bao phủ | Tỷ lệ tài sản trọng yếu được quét | Có đang bỏ sót tài sản không? |
| Backlog | Tuổi của lỗ hổng quá hạn theo mức rủi ro | Vấn đề nào tồn tại lâu? |
| Tác động | Sự cố hoặc gián đoạn do lỗ hổng | Kết quả cuối cùng ra sao? |

### 9.2. Ví dụ: Ứng phó sự cố

| Góc nhìn | Metric | Câu hỏi |
|---|---|---|
| Phát hiện | Thời gian từ hoạt động bất thường đến phát hiện | Có nhận biết sớm không? |
| Phản ứng | Thời gian đến hành động ngăn chặn đầu tiên | Có giảm lan rộng kịp thời không? |
| Khôi phục | Thời gian đến khi dịch vụ đạt mức hoạt động yêu cầu | Dịch vụ phục hồi ra sao? |
| Chất lượng | Tỷ lệ sự cố tái diễn cùng nguyên nhân | Đã xử lý nguyên nhân gốc chưa? |
| Văn hóa | Tỷ lệ near miss được báo cáo và xử lý | Nhân viên có chủ động chia sẻ không? |
| Tác động | Mức ảnh hưởng đến khách hàng, dữ liệu và hoạt động | Hậu quả thực tế là gì? |

### 9.3. Ví dụ: Đào tạo nhận thức

| Góc nhìn | Metric | Câu hỏi |
|---|---|---|
| Bao phủ | Tỷ lệ nhóm mục tiêu được tiếp cận nội dung | Ai chưa được đào tạo? |
| Kiến thức | Kết quả kiểm tra theo tình huống | Người học hiểu gì? |
| Hành vi | Tỷ lệ báo cáo email đáng ngờ qua kênh đúng | Nhân viên làm gì khi gặp nguy cơ? |
| Tác động | Số sự cố do hành vi có thể phòng ngừa và mức thiệt hại | Rủi ro có giảm không? |
| Guardrail | Tỷ lệ báo cáo sai hoặc gây gián đoạn do mô phỏng | Chương trình có tạo tác dụng phụ không? |

Không nên dùng tỷ lệ click trong phishing simulation làm thước đo duy nhất hoặc cơ sở xếp hạng cá nhân. Thiết kế mô phỏng, nhóm đối tượng và khả năng báo cáo ảnh hưởng lớn đến kết quả.

## 10. Tránh tạo động cơ sai bằng mục tiêu và phần thưởng

Khi metric được gắn với đánh giá nhân sự hoặc tiền thưởng, rủi ro gaming tăng lên. Cần xem xét kỹ cách sử dụng.

### 10.1. Không thưởng theo một chỉ số đơn lẻ

Nếu thưởng nhóm theo số ticket đóng, nhóm có thể hy sinh chất lượng. Nếu thưởng theo số lỗ hổng được vá, nhóm có thể chọn lỗ hổng dễ. Nếu phạt theo số sự cố, nhân viên có thể không báo cáo.

Kết quả an toàn thông tin thường phụ thuộc nhiều yếu tố ngoài quyền kiểm soát của một cá nhân. Không nên gán toàn bộ kết quả rủi ro cho một nhân viên hoặc nhóm mà không xem xét phạm vi trách nhiệm, nguồn lực, độ phức tạp và phụ thuộc.

### 10.2. Kết hợp kết quả và hành vi mong muốn

Khi đánh giá hiệu suất, có thể xem xét:

- Chất lượng và tính đầy đủ của xử lý.
- Khả năng ưu tiên theo rủi ro.
- Tính minh bạch và báo cáo sớm.
- Hợp tác liên nhóm.
- Khả năng phát hiện nguyên nhân và ngăn tái diễn.
- Chất lượng bằng chứng và tuân thủ quy trình.
- Hành động cải tiến đã được xác minh.

Không nên đánh giá nhân viên tiêu cực chỉ vì họ báo cáo nhiều sự cố hoặc phát hiện. Cần xem xét liệu báo cáo có trung thực, có căn cứ và giúp tổ chức giảm rủi ro hay không.

### 10.3. Dùng mục tiêu theo dải và ngưỡng

Với một số chỉ số, mục tiêu hợp lý là nằm trong dải hoặc không vượt giới hạn, thay vì tối đa hóa hoặc tối thiểu hóa bằng mọi giá. Ví dụ, mục tiêu số lượng báo cáo near miss không nên là càng thấp càng tốt; tổ chức có thể theo dõi mức độ tham gia, chất lượng báo cáo và tỷ lệ hành động được hoàn thành.

### 10.4. Phân biệt trách nhiệm với khả năng kiểm soát

Người chịu trách nhiệm cần có quyền, nguồn lực và dữ liệu để tác động đến metric. Nếu một nhóm bị đánh giá bằng SLA phụ thuộc vào nhà cung cấp mà họ không có quyền hợp đồng hoặc cơ chế chuyển cấp, chỉ số có thể tạo cảm giác bất công và khuyến khích thao túng timestamp.

## 11. Phát hiện và kiểm soát metric gaming

Metric gaming là hành vi tối ưu hoặc thao túng chỉ số để đạt kết quả báo cáo mà không cải thiện mục tiêu thực. Không phải mọi sai lệch đều là gian lận; một số xuất phát từ quy trình hoặc định nghĩa thiếu rõ ràng. Tổ chức cần thiết kế kiểm soát phát hiện cả hai loại.

### 11.1. Dấu hiệu cảnh báo

- Chỉ số cải thiện đột ngột mà không có thay đổi kiểm soát tương ứng.
- Số ticket đóng tăng nhưng tỷ lệ mở lại cũng tăng.
- Số sự cố giảm trong khi near miss và báo cáo nhân viên cũng giảm bất thường.
- Mẫu số hoặc phạm vi thay đổi vào cuối kỳ.
- Tỷ lệ tuân thủ tăng nhưng bằng chứng thiếu hoặc quá cũ.
- Nhiều trường hợp được chuyển sang trạng thái ngoại lệ hoặc loại khỏi báo cáo.
- Thời gian xử lý có nhiều timestamp trùng nhau hoặc thay đổi bất thường.
- Số lỗ hổng giảm nhưng inventory hoặc tỷ lệ quét cũng giảm.
- Các nhóm có kết quả gần như hoàn hảo nhưng vẫn có sự cố nghiêm trọng.
- Người thực hiện có thể sửa dữ liệu gốc mà không có audit trail.

### 11.2. Kiểm soát dữ liệu

- Phân quyền sửa dữ liệu và tách người nhập với người phê duyệt khi cần.
- Lưu nguồn gốc, timestamp và lịch sử thay đổi.
- Đối soát với hệ thống nguồn độc lập.
- Lưu snapshot dữ liệu và phiên bản công thức cho mỗi kỳ báo cáo.
- Kiểm tra bản ghi bị xóa, loại trừ, chuyển nhóm hoặc mở lại.
- Theo dõi thay đổi mẫu số và phạm vi.
- Lấy mẫu hồ sơ gốc để xác minh kết quả.

### 11.3. Kiểm tra hành vi

Trong review, không chỉ hỏi “con số có đúng không?” mà còn hỏi:

- Người thực hiện đã thay đổi cách làm nào để đạt mục tiêu?
- Có hoạt động quan trọng nào bị bỏ qua vì không được đo?
- Có công việc nào được chia nhỏ hoặc chuyển trạng thái để cải thiện số liệu?
- Người báo cáo có chịu áp lực che giấu vấn đề không?
- Chỉ số có tạo tác động tiêu cực đến khách hàng, an toàn hoặc chất lượng không?
- Có thể đạt mục tiêu bằng cách làm sai lệch mục đích ban đầu không?

## 12. Chất lượng dữ liệu và tính so sánh

Metric chỉ đáng tin khi dữ liệu có chất lượng phù hợp. Một dashboard chính xác về mặt tính toán vẫn có thể gây hiểu sai nếu nguồn dữ liệu thiếu hoặc phạm vi không đại diện.

### 12.1. Các chiều chất lượng dữ liệu

| Chiều | Ý nghĩa | Câu hỏi |
|---|---|---|
| Completeness | Độ đầy đủ | Có thiếu hệ thống, nhóm hoặc bản ghi không? |
| Accuracy | Độ chính xác | Dữ liệu có phản ánh đúng trạng thái thực tế không? |
| Timeliness | Tính kịp thời | Dữ liệu đã đủ mới để ra quyết định chưa? |
| Consistency | Tính nhất quán | Các nguồn có dùng cùng định nghĩa và đơn vị không? |
| Validity | Tính hợp lệ | Giá trị có nằm trong miền và định dạng được phép không? |
| Lineage | Nguồn gốc | Có truy vết được nguồn, phép biến đổi và phiên bản không? |

### 12.2. Data freshness

Dashboard cần hiển thị thời điểm dữ liệu được cập nhật gần nhất. Nếu connector bị lỗi hoặc dữ liệu quá hạn, phải thể hiện trạng thái stale hoặc unavailable thay vì giữ màu xanh như thể dữ liệu mới nhất.

### 12.3. Thay đổi định nghĩa

Khi đổi cách tính, phạm vi hoặc hệ thống nguồn, cần:

1. Ghi phiên bản cũ và mới.
2. Nêu lý do thay đổi.
3. Xác định kỳ nào bị ảnh hưởng.
4. Tính lại dữ liệu lịch sử nếu có thể và phù hợp.
5. Nếu không thể so sánh, đánh dấu điểm gãy chuỗi thời gian.
6. Thông báo người dùng dashboard.

Không nên nối hai chuỗi dữ liệu có định nghĩa khác nhau mà không chú thích.

## 13. Thiết kế dashboard không khuyến khích hành vi sai

Dashboard nên giúp người xem hiểu trạng thái, xu hướng, mức độ tin cậy và hành động cần thực hiện.

### 13.1. Hiển thị nhiều góc nhìn

Một dashboard GRC có thể gồm:

- Kết quả chính và metric cân bằng.
- Phân đoạn theo mức trọng yếu và phạm vi.
- Xu hướng theo thời gian.
- Phân bố và percentile thay vì chỉ trung bình.
- Mẫu số, số lượng tuyệt đối và độ bao phủ.
- Ngày cập nhật và trạng thái chất lượng dữ liệu.
- Ngưỡng, limit và hành động khi vượt.
- Ngoại lệ, dữ liệu chưa xác minh và giới hạn đo.

### 13.2. Tránh xếp hạng thiếu ngữ cảnh

Xếp hạng đơn vị hoặc cá nhân có thể khuyến khích che giấu vấn đề, chọn phạm vi dễ và cạnh tranh không lành mạnh. Nếu cần so sánh, phải chuẩn hóa theo quy mô, mức phơi bày, độ phức tạp và phạm vi trách nhiệm. Báo cáo nên tập trung vào xu hướng, nguyên nhân và cơ hội cải thiện.

### 13.3. Dùng narrative đi cùng số liệu

Mỗi báo cáo quan trọng nên giải thích:

- Điều gì đã thay đổi?
- Vì sao thay đổi?
- Mức tin cậy của dữ liệu?
- Rủi ro hoặc tác động nào cần chú ý?
- Có tác dụng phụ hoặc trade-off nào?
- Ai cần hành động và khi nào?

Không nên chỉ tô màu xanh, vàng, đỏ mà không có diễn giải và hành động.

## 14. Ví dụ thực hành: MTTR và chất lượng xử lý sự cố

### 14.1. Metric ban đầu

Một SOC đặt mục tiêu giảm Mean Time to Resolve (MTTR) xuống dưới bốn giờ. Sau hai quý, báo cáo cho thấy MTTR giảm từ tám giờ xuống ba giờ. Lãnh đạo kết luận năng lực ứng phó đã cải thiện.

Tuy nhiên, review mẫu hồ sơ phát hiện:

- Một số ticket được đóng khi đã cô lập dấu hiệu ban đầu nhưng chưa xác minh phạm vi.
- Sự cố chờ nhà cung cấp được chuyển sang trạng thái “pending external” và không còn tính vào thời gian.
- Sự cố tái diễn được tạo ticket mới, khiến thời gian mỗi ticket ngắn.
- Một số sự cố có tác động lớn được phân loại thấp hơn để tránh ảnh hưởng KPI.

MTTR giảm nhưng thời gian đến khi rủi ro được kiểm soát thực tế không giảm tương ứng.

### 14.2. Thiết kế lại bộ đo

| Góc nhìn | Metric mới | Guardrail / counter-metric |
|---|---|---|
| Tốc độ phản ứng | Thời gian từ xác nhận đến hành động ngăn chặn đầu tiên | Tỷ lệ hành động ngăn chặn được xác minh |
| Khôi phục | Thời gian đến khi dịch vụ đạt mức hoạt động yêu cầu | Tỷ lệ sự cố mở lại và sự cố tái diễn |
| Chất lượng điều tra | Tỷ lệ sự cố có phạm vi, nguyên nhân và tác động được xác nhận | Tỷ lệ hồ sơ thiếu bằng chứng |
| Mức độ rủi ro | Thời gian phơi bày của sự cố mức cao | Phân bố theo mức nghiêm trọng và tài sản |
| Học hỏi | Tỷ lệ hành động khắc phục nguyên nhân gốc được xác minh | Số phát hiện lặp lại |

### 14.3. Quy tắc báo cáo

- Giữ nguyên ticket gốc và liên kết ticket phát sinh.
- Không loại thời gian chờ nhà cung cấp khỏi tổng thời gian phơi bày; có thể báo thêm thời gian nội bộ và thời gian phụ thuộc.
- Phân biệt containment, eradication, recovery và closure.
- Dùng median và P90 theo mức độ nghiêm trọng.
- Lấy mẫu xác minh ticket đóng.
- Không thưởng chỉ dựa trên MTTR.

### 14.4. Kết luận

MTTR vẫn có thể hữu ích, nhưng cần định nghĩa rõ trạng thái kết thúc và kết hợp với chất lượng khôi phục, tái diễn và mức độ phơi bày. Mục tiêu là giảm thời gian rủi ro tồn tại, không phải chỉ giảm thời gian ticket mở.

## 15. Ví dụ thực hành: Tỷ lệ hoàn thành đào tạo

### 15.1. Metric ban đầu

Doanh nghiệp đặt mục tiêu 100% nhân viên hoàn thành khóa đào tạo an toàn thông tin. Nhóm đào tạo gửi nhiều lời nhắc và báo cáo tỷ lệ hoàn thành đạt 99%.

Phản hồi sau khóa học cho thấy một số nhân viên mở bài học rồi để chạy nền; nhóm bán hàng không biết cách xác minh yêu cầu thay đổi tài khoản ngân hàng; nhân viên hỗ trợ không biết cách báo cáo email đáng ngờ.

### 15.2. Bộ đo cân bằng

- Bao phủ: tỷ lệ nhân viên thuộc nhóm mục tiêu được tiếp cận.
- Hoàn thành: tỷ lệ hoàn thành khóa theo vai trò.
- Kiến thức: kết quả câu hỏi tình huống.
- Hành vi: tỷ lệ báo cáo email đáng ngờ qua kênh đúng.
- Outcome: tỷ lệ quy trình nhạy cảm được thực hiện đúng trong mẫu kiểm tra.
- Guardrail: thời gian đào tạo, khả năng tiếp cận và phản hồi về nội dung.

### 15.3. Hành động

Thiết kế lộ trình theo vai trò, thêm tình huống thanh toán và dữ liệu khách hàng, kiểm tra kiến thức ngắn sau khóa, diễn tập có kiểm soát và đo hành vi báo cáo. Không dùng điểm phishing simulation đơn lẻ để xếp hạng cá nhân hoặc làm nhân viên sợ báo cáo.

## 16. Ví dụ thực hành: Tỷ lệ vá lỗ hổng

### 16.1. Metric ban đầu

Nhóm hạ tầng được giao mục tiêu vá 95% lỗ hổng trong SLA. Tỷ lệ đạt 97%, nhưng một số tài sản quan trọng không được inventory đầy đủ và lỗ hổng có thể khai thác trên hệ thống công khai vẫn còn mở.

### 16.2. Bộ đo thay thế

| Metric | Mục đích |
|---|---|
| Tỷ lệ tài sản trọng yếu được quét | Đo độ bao phủ |
| Số lỗ hổng có thể khai thác trên tài sản Internet-facing | Đo phơi bày |
| Tuổi lỗ hổng nghiêm trọng quá hạn | Đo thời gian tồn tại |
| Thời gian đến khi giảm phơi bày | Đo hành động giảm rủi ro |
| Tỷ lệ thay đổi vá gây rollback | Đo chất lượng thay đổi |
| Tỷ lệ tái xuất hiện | Đo độ bền của khắc phục |
| Số ngoại lệ và tuổi ngoại lệ | Đo rủi ro được chấp nhận tạm thời |

### 16.3. Quy tắc chống gaming

- Không loại tài sản khỏi phạm vi nếu chưa có phê duyệt và lý do.
- Giữ lại lịch sử mức nghiêm trọng và mọi thay đổi phân loại.
- Báo cáo cả số lượng và tỷ lệ.
- Phân đoạn theo khả năng khai thác, phơi bày và mức trọng yếu.
- Theo dõi thời gian giảm phơi bày nếu chưa thể vá ngay.
- Xác minh mẫu các bản ghi đã đóng.

## 17. Ví dụ thực hành: Số sự cố và văn hóa báo cáo

Một đơn vị muốn báo cáo “không có sự cố” trong quý để đạt mục tiêu. Nhân viên ngại ghi nhận near miss vì sợ bị đánh giá. Kết quả, nhóm quản trị nhận ít dữ liệu hơn về hành vi phishing và sai sót cấu hình.

Tổ chức nên phân biệt:

- Số sự cố đã xác nhận.
- Số near miss.
- Số báo cáo đáng ngờ.
- Tỷ lệ báo cáo đúng kênh và kịp thời.
- Mức độ nghiêm trọng và tác động.
- Tỷ lệ hành động khắc phục hoàn thành.
- Mức độ lặp lại cùng nguyên nhân.

Số lượng báo cáo tăng có thể phản ánh văn hóa minh bạch tốt hơn, đặc biệt khi nhân viên bắt đầu báo cáo sớm. Cần xem chất lượng và kết quả xử lý thay vì mặc định rằng nhiều báo cáo là hiệu suất kém.

## 18. Quy trình đánh giá một metric trước khi áp dụng

~~~mermaid
flowchart TD
    A["Xác định quyết định cần hỗ trợ"] --> B["Chọn outcome và proxy phù hợp"]
    B --> C["Viết định nghĩa, phạm vi và công thức"]
    C --> D["Dự đoán hành vi có thể phát sinh"]
    D --> E["Thiết kế guardrail và counter-metric"]
    E --> F["Kiểm tra nguồn và chất lượng dữ liệu"]
    F --> G["Pilot không gắn thưởng/phạt"]
    G --> H["Quan sát số liệu và hành vi thực tế"]
    H --> I{"Có gaming hoặc tác dụng phụ?"}
    I -->|Có| J["Sửa metric, mục tiêu hoặc cách sử dụng"]
    I -->|Không| K["Phê duyệt và đưa vào vận hành"]
    J --> G
    K --> L["Rà soát định kỳ"]
~~~

### 18.1. Câu hỏi kiểm tra trước khi phát hành

1. Metric đo kết quả hay chỉ đo hoạt động?
2. Nó có phải proxy không, và proxy có được kiểm chứng không?
3. Người thực hiện có thể cải thiện con số mà không cải thiện kết quả không?
4. Có thể đạt mục tiêu bằng cách loại trường hợp khó khỏi phạm vi không?
5. Metric có khuyến khích che giấu, trì hoãn hoặc hạ mức phân loại không?
6. Có thể làm giảm chất lượng, an toàn hoặc trải nghiệm khách hàng không?
7. Có guardrail và counter-metric phù hợp không?
8. Dữ liệu có thể được kiểm tra độc lập không?
9. Người chịu trách nhiệm có quyền và nguồn lực để tác động không?
10. Metric sẽ được sử dụng ra sao trong đánh giá cá nhân hoặc đơn vị?

## 19. Quản trị vòng đời metric

Metric cần có chủ sở hữu và vòng đời giống các tài sản quản trị khác.

### 19.1. Các trạng thái vòng đời

- **Proposed:** Đề xuất và nêu quyết định cần hỗ trợ.
- **Designed:** Có định nghĩa, công thức, phạm vi và guardrail.
- **Piloting:** Đang thử nghiệm để kiểm tra dữ liệu và tác động hành vi.
- **Approved:** Được phê duyệt để sử dụng chính thức.
- **Active:** Được thu thập và báo cáo.
- **Under review:** Đang xem xét do thay đổi bối cảnh hoặc dấu hiệu gaming.
- **Deprecated:** Không còn phù hợp; ngừng dùng và lưu lịch sử.

### 19.2. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Metric owner | Chịu trách nhiệm mục đích, định nghĩa và hành động khi vượt ngưỡng |
| Data owner | Bảo đảm nguồn dữ liệu, chất lượng và quyền truy cập |
| Analyst / reporting team | Tính toán, kiểm tra và trình bày chỉ số |
| Control / risk owner | Giải thích trạng thái kiểm soát và rủi ro liên quan |
| HR / performance management | Kiểm tra cách sử dụng metric trong đánh giá nhân sự |
| Risk / compliance governance | Rà soát tác động đến khẩu vị, nghĩa vụ và quản trị |
| Internal audit | Đánh giá độc lập thiết kế và độ tin cậy của hệ thống đo |
| Executive sponsor | Phê duyệt mục tiêu và cách sử dụng ở cấp quản trị |

### 19.3. Quy tắc thay đổi

Thay đổi định nghĩa, công thức, mẫu số, nguồn hoặc target cần được ghi nhận và phê duyệt theo mức ảnh hưởng. Nếu thay đổi có thể làm thay đổi đánh giá hiệu suất hoặc trạng thái tuân thủ, phải thông báo trước và đánh giá lại dữ liệu lịch sử khi phù hợp.

### 19.4. Khi nào nên ngừng một metric?

Nên xem xét loại bỏ hoặc thiết kế lại khi:

- Metric không còn hỗ trợ quyết định.
- Proxy không còn liên quan đến outcome.
- Dữ liệu không đủ tin cậy hoặc chi phí thu thập vượt giá trị.
- Metric tạo hành vi sai lặp lại.
- Có metric khác phản ánh kết quả tốt hơn.
- Bối cảnh hoặc quy trình thay đổi khiến chuỗi dữ liệu không còn so sánh được.

Không nên giữ một metric chỉ vì đã thu thập nhiều năm hoặc vì nó làm dashboard trông đầy đủ.

## 20. Báo cáo chỉ số cho lãnh đạo

Báo cáo lãnh đạo cần tập trung vào mức phơi nhiễm, thay đổi, quyết định và hành động. Tránh tạo bảng xếp hạng chỉ để gây áp lực cho các đơn vị.

Một báo cáo có thể có:

1. Mục tiêu và phạm vi kỳ báo cáo.
2. Ba đến năm rủi ro hoặc xu hướng quan trọng.
3. Metric chính cùng guardrail.
4. Phân đoạn theo tài sản hoặc dịch vụ trọng yếu.
5. Sự kiện bất thường và nguyên nhân.
6. Chất lượng dữ liệu và phần chưa xác minh.
7. Hành động cần thực hiện, owner và thời hạn.
8. Quyết định hoặc nguồn lực cần lãnh đạo phê duyệt.

### 20.1. Ví dụ narrative

Thay vì chỉ báo cáo “tỷ lệ vá đúng hạn đạt 97%”, báo cáo có thể nêu:

> Tỷ lệ vá đúng hạn tăng từ kỳ trước, nhưng hai lỗ hổng có thể khai thác trên tài sản Internet-facing vẫn quá hạn. Độ bao phủ quét trên tài sản trọng yếu đạt 92%; phần chưa được quét tập trung ở một môi trường do nhà cung cấp quản lý. Nhóm đã áp dụng biện pháp giảm phơi bày tạm thời và đang yêu cầu nhà cung cấp hoàn tất kiểm tra. Lãnh đạo cần quyết định có ưu tiên nguồn lực để thay thế thành phần cũ trong kỳ này hay không.

Narrative này cho thấy mẫu số, phần chưa được đo, rủi ro cụ thể và quyết định cần thiết.

## 21. Vai trò của văn hóa và tâm lý an toàn

Metric tốt không thể bù đắp một môi trường mà nhân viên sợ báo cáo. Tổ chức cần tạo điều kiện để nhân viên nêu vấn đề, thừa nhận sai sót và chia sẻ near miss mà không bị quy kết thiếu căn cứ.

Một số thực hành:

- Lãnh đạo phản hồi tích cực với báo cáo sớm và trung thực.
- Phân biệt lỗi vô ý, thiếu năng lực, lỗi hệ thống và hành vi cố ý vi phạm.
- Không dùng số lượng báo cáo đơn lẻ để đánh giá cá nhân.
- Chia sẻ bài học từ sự cố mà không tiết lộ thông tin không cần thiết.
- Cho phép phản biện định nghĩa và cách tính metric.
- Đưa tác dụng phụ của metric vào các buổi review.
- Công khai cách sử dụng dữ liệu trong đánh giá hiệu suất.

Tâm lý an toàn không có nghĩa miễn trách nhiệm. Hành vi cố ý gian lận, che giấu hoặc vi phạm chính sách vẫn cần được xử lý theo quy trình. Mục tiêu là bảo đảm người báo cáo thiện chí không bị trừng phạt chỉ vì họ làm lộ ra vấn đề mà tổ chức cần biết.

## 22. Những sai lầm thường gặp

- **Dùng một metric để đại diện cho mục tiêu phức tạp:** Bỏ qua chất lượng, phạm vi và tác động.
- **Đặt target trước khi xác định dữ liệu:** Tạo mục tiêu không có căn cứ.
- **Chỉ đo số lượng:** Khuyến khích chọn việc dễ và bỏ qua việc quan trọng.
- **Không công bố mẫu số:** Tỷ lệ đẹp nhưng không biết phạm vi.
- **Dùng trung bình duy nhất:** Che giấu các trường hợp cực đoan.
- **Gắn thưởng/phạt máy móc:** Tăng động cơ gaming và che giấu.
- **Không có guardrail:** Tối ưu tốc độ bằng cách hy sinh chất lượng.
- **Đánh đồng báo cáo nhiều với hiệu suất kém:** Làm suy yếu văn hóa báo cáo.
- **Không kiểm tra nguồn:** Dashboard có thể dựa trên dữ liệu lỗi thời hoặc thiếu.
- **Không quản lý phiên bản:** So sánh sai giữa các kỳ.
- **Không phân đoạn:** Che giấu rủi ro ở tài sản trọng yếu.
- **Không ngừng metric lỗi thời:** Duy trì công việc thu thập không tạo giá trị.

## 23. Tự kiểm tra và bài tập áp dụng

Trước khi phê duyệt một metric, hãy tự hỏi:

1. Metric này hỗ trợ quyết định nào?
2. Nó đo outcome, output hay chỉ activity?
3. Proxy có được kiểm chứng không?
4. Hành vi sai nào có thể phát sinh khi metric trở thành target?
5. Có thể thao túng tử số, mẫu số, timestamp hoặc phạm vi không?
6. Guardrail nào bảo vệ chất lượng và an toàn?
7. Có cần phân đoạn theo mức rủi ro không?
8. Dữ liệu có nguồn gốc và chất lượng đủ tin cậy không?
9. Ai chịu trách nhiệm và có quyền hành động không?
10. Khi nào cần rà soát hoặc ngừng metric?

### 23.1. Bài tập capstone

Một tổ chức đặt ba mục tiêu cho bộ phận an toàn thông tin:

- Giảm thời gian xử lý sự cố.
- Tăng tỷ lệ vá lỗ hổng đúng hạn.
- Đạt 100% nhân viên hoàn thành đào tạo.

Sau hai quý, dashboard cho thấy cả ba mục tiêu đều đạt. Tuy nhiên, một đợt kiểm tra độc lập phát hiện ticket sự cố bị đóng sớm, lỗ hổng trên tài sản trọng yếu chưa được xử lý và nhân viên không nhớ cách báo cáo email đáng ngờ.

Hãy thực hiện các nhiệm vụ:

**Phần A – Chẩn đoán hành vi**

- Xác định metric nào đang được dùng làm proxy.
- Nêu ít nhất hai cách metric có thể tạo gaming hoặc tác dụng phụ.
- Phân biệt vấn đề dữ liệu, vấn đề thiết kế metric và vấn đề văn hóa.

**Phần B – Thiết kế lại bộ đo**

- Thiết kế bộ metric cân bằng cho ứng phó sự cố, quản lý lỗ hổng và đào tạo.
- Có ít nhất một metric outcome, một leading indicator và một guardrail cho mỗi mục tiêu.
- Định nghĩa tử số, mẫu số, phạm vi, nguồn, tần suất và owner.

**Phần C – Quản trị**

- Xác định cách sử dụng metric trong báo cáo lãnh đạo và đánh giá hiệu suất.
- Đề xuất kiểm soát dữ liệu và audit trail để phát hiện gaming.
- Thiết kế quy trình review khi chỉ số cải thiện đột ngột nhưng outcome không thay đổi.

**Phần D – Thử nghiệm**

- Chọn một metric và chạy pilot không gắn thưởng/phạt.
- Phỏng vấn người thực hiện về hành vi họ thay đổi.
- So sánh số liệu với mẫu hồ sơ gốc.
- Ghi nhận tác dụng phụ và đề xuất điều chỉnh.

### 23.2. Rubric đánh giá

| Tiêu chí | Trọng số | Biểu hiện đạt yêu cầu |
|---|---:|---|
| Nhận diện proxy và hành vi sai | 20% | Giải thích rõ cơ chế gây gaming và tác dụng phụ |
| Chất lượng metric mới | 25% | Định nghĩa, công thức, phạm vi và nguồn rõ ràng |
| Bộ chỉ số cân bằng | 20% | Có outcome, leading, lagging và guardrail phù hợp |
| Governance và dữ liệu | 15% | Có owner, audit trail, kiểm soát thay đổi và review |
| Pilot và kiểm chứng | 15% | Có bằng chứng so sánh metric với hành vi/kết quả thực |
| Giải trình | 5% | Nêu rõ giả định, giới hạn và quyết định |

### 23.3. Sản phẩm cần nộp

- Danh sách metric hiện tại và rủi ro hành vi.
- Metric specification cho bộ chỉ số mới.
- Bảng metric chính, guardrail và counter-metric.
- Quy tắc dữ liệu, mẫu số, phân đoạn và phiên bản.
- Kế hoạch pilot và phương pháp kiểm chứng.
- Dashboard hoặc báo cáo narrative mẫu.
- Biên bản quyết định và lịch rà soát.

Metric có ích khi nó giúp tổ chức hiểu rõ hơn về rủi ro và đưa ra hành động tốt hơn. Muốn tránh metric gây hành vi sai, tổ chức phải xem xét đồng thời định nghĩa, dữ liệu, mục tiêu, phần thưởng, văn hóa và tác dụng phụ. Đo lường tốt không phải là tạo ra những con số đẹp; đó là tạo bằng chứng đủ tin cậy để cải thiện kiểm soát, bảo vệ hoạt động và ra quyết định có trách nhiệm.
