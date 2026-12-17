# Nhận diện tác động ngoài ý muốn khi mô hình được đưa vào quyết định

## Mục tiêu học tập

Trong chương **Độ tin cậy và công bằng** của module **AI_MACHINE_LEARNING**, một mô hình có thể đạt điểm kiểm thử cao nhưng vẫn gây ra kết quả không mong muốn khi được đưa vào quy trình ra quyết định. Một điểm rủi ro, nhãn phân loại hoặc thứ hạng không tồn tại độc lập: nó được dùng bởi con người, chính sách, giao diện và hệ thống vận hành để phân bổ cơ hội, nguồn lực hoặc nghĩa vụ.

Bài học này tập trung vào cách nhìn toàn bộ hệ thống quyết định, nhận diện ai có thể chịu ảnh hưởng, phân tích cơ chế tạo ra tác động và thiết kế biện pháp kiểm soát trước cũng như sau khi triển khai.

Sau bài học, bạn có thể:

1. Phân biệt chất lượng dự đoán của mô hình với tác động của quyết định được hỗ trợ bởi mô hình.
2. Vẽ chuỗi từ dữ liệu, dự đoán, ngưỡng quyết định đến hành động và kết quả thực tế.
3. Xác định các nhóm liên quan, lợi ích, gánh nặng và dạng tổn hại có thể xảy ra.
4. Nhận diện tác động trực tiếp, gián tiếp, tích lũy và tác động khác nhau giữa các nhóm.
5. Phân tích sai số, tỷ lệ được chọn, calibration và các chỉ số công bằng theo nhóm.
6. Giải thích vì sao không có một chỉ số công bằng duy nhất phù hợp cho mọi bối cảnh.
7. Nhận biết automation bias, proxy variables, feedback loops và selective labels.
8. Đánh giá độ tin cậy, bất định, drift và khả năng vận hành an toàn.
9. Thiết kế human oversight, quyền giải thích phù hợp, khiếu nại và sửa sai.
10. Xây dựng kế hoạch thử nghiệm, giám sát và phản ứng khi phát hiện tác động bất lợi.
11. Dùng bảng dữ liệu để kiểm tra một số chỉ số theo nhóm và diễn giải giới hạn của chúng.
12. Lập hồ sơ đánh giá tác động trước khi đưa mô hình vào quy trình quyết định.

**Thông điệp chính:** Khi mô hình tham gia quyết định, đối tượng cần đánh giá là toàn bộ hệ thống ra quyết định và những hệ quả của nó đối với con người. Điểm số mô hình chỉ là một phần của bức tranh.

## 1. Từ dự đoán đến tác động thực tế

### 1.1. Mô hình không tự đưa ra toàn bộ quyết định

Một mô hình có thể dự đoán xác suất khách hàng trễ hạn, phân loại hồ sơ cần xem xét, xếp hạng ứng viên hoặc dự báo nhu cầu dịch vụ. Tác động xuất hiện khi đầu ra đó được chuyển thành hành động.

Một quy trình quyết định điển hình gồm:

1. Thu thập dữ liệu về cá nhân, tổ chức hoặc tình huống.
2. Biến đổi dữ liệu thành feature.
3. Mô hình tạo score, xác suất, nhãn hoặc thứ hạng.
4. Chính sách hoặc người vận hành áp dụng ngưỡng và quy tắc.
5. Hệ thống thực hiện hành động: chấp thuận, từ chối, ưu tiên, kiểm tra hoặc chuyển tuyến.
6. Người chịu tác động phản ứng với quyết định.
7. Kết quả thực tế được ghi nhận và có thể quay trở lại thành dữ liệu cho các vòng sau.

Ví dụ, mô hình dự đoán rủi ro tín dụng có thể không trực tiếp từ chối khoản vay. Tuy nhiên, nếu chính sách tự động từ chối mọi hồ sơ có score dưới một ngưỡng, score đã trở thành một phần rất quan trọng của quyết định.

### 1.2. Chuỗi tác động

~~~text
Dữ liệu và cách thu thập
          |
          v
Feature và cách biểu diễn
          |
          v
Dự đoán / score / thứ hạng
          |
          v
Ngưỡng + chính sách + người vận hành
          |
          v
Hành động đối với cá nhân
          |
          v
Kết quả và trải nghiệm thực tế
          |
          v
Phản ứng, khiếu nại, hành vi thích nghi
          |
          v
Dữ liệu mới và vòng đời mô hình
          +-------------------------> quay lại hệ thống
~~~

Ở mỗi mắt xích có thể phát sinh vấn đề:

- Dữ liệu thiếu đại diện hoặc được thu thập trong điều kiện không đồng đều.
- Feature là proxy cho một đặc điểm nhạy cảm hoặc phản ánh bất bình đẳng trước đó.
- Mô hình sai nhiều hơn ở một nhóm.
- Ngưỡng quyết định không phù hợp với mục tiêu và mức độ rủi ro.
- Nhân viên quá tin vào score hoặc không có đủ thời gian kiểm tra.
- Quyết định khó khiếu nại hoặc không có cơ chế sửa dữ liệu.
- Hành động làm thay đổi hành vi, khiến dữ liệu tương lai khác dữ liệu huấn luyện.

### 1.3. Phân biệt ba câu hỏi

Khi đánh giá một hệ thống, cần trả lời ba câu hỏi riêng:

| Câu hỏi | Nội dung cần xem xét |
| --- | --- |
| Mô hình dự đoán tốt đến đâu? | Metric, sai số, calibration, độ ổn định, hiệu năng theo nhóm |
| Quy tắc chuyển dự đoán thành hành động có phù hợp không? | Threshold, chính sách, chi phí sai lầm, quyền quyết định và ngoại lệ |
| Hành động tạo ra hệ quả gì? | Cơ hội, lợi ích, gánh nặng, tổn hại, khả năng tiếp cận và quyền sửa sai |

Một mô hình có AUC cao không chứng minh chính sách từ chối dựa trên score là hợp lý. Ngược lại, một chính sách có mục tiêu tốt cũng không thể bù đắp cho mô hình không đáng tin cậy.

### 1.4. Ví dụ: sàng lọc hồ sơ vay

Giả sử một tổ chức dùng mô hình dự đoán xác suất trả nợ đúng hạn. Hệ thống đề xuất:

- Score cao: chuyển hồ sơ sang quy trình xét duyệt nhanh.
- Score trung bình: yêu cầu thêm tài liệu.
- Score thấp: chuyển sang thẩm định chuyên sâu hoặc từ chối theo chính sách.

Những tác động có thể xuất hiện:

- Người có lịch sử tín dụng ngắn bị đánh giá thiếu chắc chắn.
- Người sống ở khu vực ít được phục vụ có thể có dữ liệu lịch sử thưa.
- Một nhóm có tỷ lệ hồ sơ thiếu giấy tờ cao hơn phải bổ sung nhiều lần.
- Người dùng không hiểu lý do bị chuyển tuyến và không biết cách sửa dữ liệu sai.
- Nhân viên xem score như kết luận cuối cùng, dù chính sách yêu cầu đánh giá thêm hoàn cảnh.

Không thể kết luận có hay không có bất công chỉ từ một metric tổng thể. Cần kiểm tra cách hệ thống hoạt động và kết quả theo các nhóm liên quan.

## 2. Xác định phạm vi và bối cảnh quyết định

### 2.1. Mô tả quyết định thật rõ

Trước khi đo lường, hãy viết một câu mô tả chính xác:

- Ai hoặc bộ phận nào sử dụng đầu ra?
- Quyết định nào được hỗ trợ?
- Quyết định tác động đến ai?
- Quyết định diễn ra ở thời điểm nào?
- Hành động có thể đảo ngược không?
- Người bị ảnh hưởng có thể yêu cầu xem xét lại không?

Ví dụ: “Hệ thống xếp hạng hồ sơ để nhân viên ưu tiên gọi xác minh trong ngày” khác rất nhiều so với “Hệ thống tự động từ chối hồ sơ có điểm dưới ngưỡng”. Cùng một mô hình nhưng mức độ ảnh hưởng và yêu cầu kiểm soát khác nhau.

### 2.2. Phân loại mức độ ảnh hưởng

Có thể phân loại quyết định theo hậu quả nếu sai:

| Mức ảnh hưởng | Ví dụ | Cách tiếp cận |
| --- | --- | --- |
| Thấp, dễ đảo ngược | Gợi ý thứ tự bài học, đề xuất nội dung | Thông báo phù hợp, theo dõi khiếu nại và lỗi |
| Trung bình | Ưu tiên yêu cầu hỗ trợ, phân bổ lịch hẹn | Có cơ chế chuyển tuyến, kiểm tra sai lệch và giám sát |
| Cao | Tuyển dụng, tín dụng, giáo dục, bảo hiểm, phúc lợi | Đánh giá tác động sâu, kiểm soát con người, lưu vết và khiếu nại |
| Rất cao hoặc khẩn cấp | Quyết định có thể ảnh hưởng trực tiếp đến an toàn, quyền tự do hoặc dịch vụ thiết yếu | Kiểm soát nghiêm ngặt, xác nhận độc lập, phương án dự phòng và giới hạn tự động hóa |

Bảng này là khung phân tích thực hành, không phải phân loại pháp lý áp dụng cho mọi quốc gia.

### 2.3. Xác định ranh giới hệ thống

Đừng chỉ đánh giá model artifact. Phạm vi nên bao gồm:

- Nguồn dữ liệu và quy trình thu thập.
- Feature engineering và preprocessing.
- Mô hình, threshold và policy rules.
- Giao diện người dùng nội bộ.
- Quy trình đào tạo nhân viên.
- Nhà cung cấp hoặc dịch vụ bên ngoài.
- Quy trình thông báo, khiếu nại và khắc phục.
- Hệ thống lưu log và giám sát sau triển khai.

Nếu một quyết định do nhân viên thực hiện nhưng giao diện chỉ hiển thị một score màu đỏ mà không cung cấp ngữ cảnh, thiết kế giao diện cũng là một phần của hệ thống cần đánh giá.

## 3. Ai có thể chịu ảnh hưởng?

### 3.1. Lập bản đồ stakeholder

Nhóm liên quan không chỉ là người trực tiếp nhận quyết định.

| Stakeholder | Ví dụ | Câu hỏi cần đặt ra |
| --- | --- | --- |
| Người được đánh giá | Người vay, ứng viên, học sinh, bệnh nhân | Có thể mất cơ hội hoặc chịu gánh nặng nào? |
| Người vận hành | Nhân viên thẩm định, tuyển dụng, tư vấn | Có đủ thông tin, quyền hạn và thời gian kiểm tra không? |
| Người phụ thuộc | Gia đình, người chăm sóc, đồng nghiệp | Quyết định ảnh hưởng gián tiếp đến ai? |
| Tổ chức sử dụng | Ngân hàng, trường học, cơ quan dịch vụ | Có chịu rủi ro vận hành, uy tín và trách nhiệm không? |
| Cộng đồng | Khu vực, nhóm ngôn ngữ, nhóm ít được phục vụ | Có bị loại khỏi dịch vụ hoặc cơ hội một cách có hệ thống không? |
| Nhà cung cấp | Đơn vị dữ liệu, nền tảng mô hình | Ai kiểm soát dữ liệu, cập nhật và sự cố? |

### 3.2. Không chỉ nhìn vào nhóm lớn

Một nhóm tổng thể có thể đạt metric tốt trong khi một nhóm nhỏ chịu phần lớn sai lầm. Ví dụ, hiệu năng trung bình có thể bị chi phối bởi nhóm chiếm đa số trong dữ liệu.

Cần xem xét các chiều phân tích có ý nghĩa với bối cảnh:

- Nhóm tuổi hoặc giai đoạn cuộc đời.
- Giới tính hoặc đặc điểm được phép và phù hợp để đánh giá.
- Khu vực địa lý và mức độ tiếp cận dịch vụ.
- Ngôn ngữ, khả năng tiếp cận và nhu cầu hỗ trợ.
- Người dùng mới so với người dùng có lịch sử dài.
- Nhóm có dữ liệu thiếu hoặc chất lượng dữ liệu thấp.
- Các giao điểm của nhiều nhóm, nếu số lượng dữ liệu cho phép.

Không nên thu thập đặc điểm nhạy cảm chỉ vì có thể phân nhóm. Việc thu thập và sử dụng cần có mục đích rõ ràng, căn cứ phù hợp, biện pháp bảo vệ và giới hạn truy cập. Khi không thể sử dụng trực tiếp một thuộc tính, vẫn có thể đánh giá chất lượng dữ liệu, tác động theo khu vực hoặc qua quy trình kiểm tra được kiểm soát phù hợp.

### 3.3. Intersectionality: các nhóm giao nhau

Một người có thể thuộc nhiều nhóm cùng lúc. Sai số ở nhóm giao nhau có thể bị che khuất khi chỉ phân tích từng thuộc tính riêng lẻ.

Ví dụ, hệ thống có thể hoạt động tương đối tốt với nhóm tuổi lớn nói chung và nhóm ở vùng nông thôn nói chung, nhưng kém hơn rõ rệt với người lớn tuổi ở vùng nông thôn có kết nối Internet hạn chế.

Khi phân tích giao nhau:

- Chỉ dùng các nhóm có ý nghĩa trong bối cảnh.
- Báo cáo số lượng mẫu cùng với metric.
- Không diễn giải tỷ lệ từ nhóm có quá ít quan sát như kết luận chắc chắn.
- Dùng khoảng tin cậy hoặc bootstrap khi thích hợp.
- Nếu dữ liệu quá ít, ghi nhận khoảng trống và chọn kiểm thử định tính, kiểm thử quy trình hoặc thu thập thêm dữ liệu phù hợp.

### 3.4. Người chịu tác động cần tham gia đánh giá

Nhóm phát triển có thể không biết người dùng phải mất bao lâu để bổ sung hồ sơ, cách họ hiểu thông báo hoặc hậu quả của việc bị chuyển tuyến nhiều lần.

Có thể tham gia cùng:

- Người từng trải qua quy trình quyết định.
- Nhân viên trực tiếp vận hành.
- Bộ phận hỗ trợ và xử lý khiếu nại.
- Chuyên gia nghiệp vụ.
- Nhóm bảo vệ dữ liệu, an toàn và accessibility.
- Đại diện cộng đồng có liên quan.

Phỏng vấn và quan sát quy trình giúp tìm ra loại tổn hại mà metric kỹ thuật không thể hiện.

## 4. Nhận diện dạng tác động ngoài ý muốn

### 4.1. Tác động trực tiếp

Tác động trực tiếp xảy ra khi đầu ra mô hình làm thay đổi hành động đối với cá nhân.

Ví dụ:
- Hồ sơ bị từ chối.
- Ứng viên không được mời phỏng vấn.
- Người dùng bị chuyển sang hàng chờ lâu hơn.
- Một khu vực nhận ít nguồn lực hơn.

### 4.2. Tác động gián tiếp

Tác động gián tiếp xuất hiện qua các bước trung gian.

Ví dụ, mô hình không từ chối hồ sơ nhưng yêu cầu nhóm người dùng nhất định cung cấp thêm giấy tờ thường xuyên hơn. Chi phí đi lại, thời gian nghỉ làm và khó khăn tiếp cận dịch vụ có thể tạo ra gánh nặng đáng kể.

### 4.3. Tác động tích lũy

Một quyết định đơn lẻ có vẻ nhỏ nhưng lặp lại nhiều lần có thể tạo ra bất lợi:

- Người dùng luôn bị xếp sau trong danh sách ưu tiên.
- Hồ sơ liên tục bị yêu cầu xác minh.
- Một nhóm phải chịu thời gian chờ dài hơn.
- Các lần từ chối nhỏ làm giảm cơ hội tiếp cận cơ hội tiếp theo.

Cần đo số lần lặp, thời gian chờ, số bước bổ sung và kết quả cuối cùng, thay vì chỉ đo một quyết định tại một thời điểm.

### 4.4. Tác động không cân xứng

Một quy tắc áp dụng giống nhau cho tất cả mọi người vẫn có thể tạo ra tác động khác nhau do điều kiện ban đầu không giống nhau.

Ví dụ, yêu cầu tải tài liệu qua một ứng dụng chỉ có thể truy cập bằng điện thoại thông minh có thể tạo gánh nặng lớn hơn cho người dùng có kết nối yếu hoặc cần công nghệ hỗ trợ.

### 4.5. Tác động do phản ứng của con người

Mô hình có thể làm thay đổi cách nhân viên làm việc:

- Nhân viên giảm kiểm tra hồ sơ khi score được đánh dấu “an toàn”.
- Nhân viên ít khi ghi đè đề xuất vì sợ bị đánh giá.
- Người dùng tìm cách thay đổi hành vi để vượt qua score.
- Nhân viên ưu tiên các hồ sơ dễ xử lý nhằm đạt KPI.

Tác động không chỉ đến từ dự đoán sai, mà còn từ cách con người thích nghi với hệ thống.

### 4.6. Tác động do vòng phản hồi

Giả sử hệ thống ưu tiên kiểm tra một số khu vực vì lịch sử ở đó có nhiều vi phạm được ghi nhận. Việc kiểm tra dày hơn có thể tạo ra nhiều bản ghi vi phạm hơn. Dữ liệu mới sau đó khiến mô hình tiếp tục đánh giá khu vực đó có rủi ro cao.

Đây là một feedback loop: quyết định của hệ thống ảnh hưởng đến dữ liệu được quan sát, và dữ liệu đó lại ảnh hưởng đến quyết định tương lai.

### 4.7. Tác động do nhãn chọn lọc

Trong một số quy trình, nhãn thật chỉ được quan sát cho những người đã được chọn hoặc đã nhận dịch vụ.

Ví dụ:
- Chỉ người được cấp khoản vay mới có dữ liệu trả nợ.
- Chỉ ứng viên được tuyển mới có đánh giá hiệu suất sau tuyển dụng.
- Chỉ yêu cầu được xử lý mới có nhãn về kết quả giải quyết.

Nếu dùng các nhãn này như thể chúng đại diện cho toàn bộ dân số, mô hình có thể học từ một tập đã bị chọn lọc. Đây là selective labels và có thể làm sai lệch đánh giá.

### 4.8. Phân biệt sai số, bất lợi và tổn hại

- **Sai số mô hình:** dự đoán khác với nhãn tham chiếu.
- **Bất lợi trong quy trình:** một nhóm phải chịu điều kiện, chi phí hoặc thời gian bất lợi hơn.
- **Tổn hại thực tế:** hậu quả ảnh hưởng đến cơ hội, tài chính, an toàn, quyền lợi hoặc trải nghiệm.

Ba khái niệm có liên hệ nhưng không đồng nhất. Một mô hình có thể có sai số tương tự giữa hai nhóm nhưng threshold hoặc quy trình xử lý khiến một nhóm bị từ chối nhiều hơn. Ngược lại, tỷ lệ dự đoán khác nhau không tự động chứng minh có tổn hại; cần xem bối cảnh, mục tiêu, dữ liệu và hậu quả.

## 5. Công bằng trong hệ thống quyết định

### 5.1. Công bằng không chỉ là một con số

Fairness có nhiều cách định nghĩa. Một chỉ số phù hợp với quyết định tuyển dụng có thể không đủ cho quyết định phân bổ dịch vụ y tế hoặc tín dụng.

Trước khi chọn metric, hãy xác định:

- Ai cần được bảo vệ khỏi loại tổn hại nào?
- Quyết định nào đang được đánh giá?
- Nhãn tham chiếu có đáng tin cậy không?
- Sai lầm loại nào gây hậu quả lớn hơn?
- Có nhóm nào bị thiếu đại diện hoặc có dữ liệu kém chất lượng không?
- Metric đo dự đoán hay đo hành động cuối cùng?

### 5.2. Selection rate và demographic parity

Selection rate của nhóm \(g\) là tỷ lệ thành viên nhóm được chọn:

\[
SR_g=P(\hat{Y}=1\mid A=g),
\]

trong đó:
- \(A\) là thuộc tính nhóm.
- \(\hat{Y}=1\) là hành động được chọn, ví dụ được mời phỏng vấn hoặc được duyệt qua bước sàng lọc.

Demographic parity yêu cầu selection rate tương đương giữa các nhóm:

\[
P(\hat{Y}=1\mid A=a)
=
P(\hat{Y}=1\mid A=b).
\]

Chỉ số này hữu ích để phát hiện khác biệt trong cơ hội được chọn. Tuy nhiên, nó không cho biết chất lượng dự đoán trong từng nhóm và có thể không phản ánh mục tiêu của mọi quy trình.

### 5.3. Tỷ lệ lựa chọn tương đối

Có thể so sánh selection rate của nhóm với tỷ lệ của nhóm tham chiếu:

\[
R_{a,b}=\frac{SR_a}{SR_b}.
\]

Tỷ lệ này dễ diễn giải nhưng không phải kết luận pháp lý phổ quát. Một ngưỡng thường được nhắc đến trong một số hướng dẫn thực hành không thể thay thế việc phân tích bối cảnh, cỡ mẫu, khoảng tin cậy và quy định áp dụng tại nơi triển khai.

Nếu mẫu nhỏ hoặc selection rate nhóm tham chiếu gần bằng 0, tỷ lệ có thể rất không ổn định.

### 5.4. True Positive Rate và Equal Opportunity

Nếu nhãn dương tính là trạng thái mà hệ thống cần nhận diện, True Positive Rate (TPR) của nhóm \(g\) là:

\[
TPR_g=P(\hat{Y}=1\mid Y=1,A=g).
\]

Equal Opportunity thường yêu cầu TPR tương đương giữa các nhóm.

Ví dụ, trong một hệ thống phát hiện người đủ điều kiện nhận hỗ trợ, TPR thấp ở một nhóm có thể đồng nghĩa nhiều người đủ điều kiện bị bỏ sót hơn.

Cần xác định rõ ý nghĩa của nhãn dương tính. Trong một bài toán, dương tính có thể là “đủ điều kiện”; trong bài toán khác có thể là “cần được kiểm tra”. Đảo nghĩa nhãn sẽ làm đảo cách diễn giải.

### 5.5. False Positive Rate và Equalized Odds

False Positive Rate (FPR) là:

\[
FPR_g=P(\hat{Y}=1\mid Y=0,A=g).
\]

Equalized Odds yêu cầu cả TPR và FPR tương đương giữa các nhóm.

Điều này có thể quan trọng khi false positive gây ra kiểm tra, trì hoãn hoặc gánh nặng không cần thiết.

Không nên chọn một metric chỉ vì tên gọi. Hãy liên hệ từng loại lỗi với hậu quả thực tế.

### 5.6. Precision và Positive Predictive Value

Precision của nhóm:

\[
PPV_g=P(Y=1\mid\hat{Y}=1,A=g).
\]

Precision cho biết trong số trường hợp hệ thống đánh dấu dương tính, tỷ lệ thực sự dương tính là bao nhiêu.

Nếu một nhóm có precision thấp, nhóm đó có thể phải chịu nhiều lần kiểm tra không cần thiết hoặc nhận nhiều cảnh báo sai hơn.

### 5.7. Calibration theo nhóm

Một mô hình được calibration khi trong các trường hợp dự đoán xác suất gần \(p\), tỷ lệ kết quả dương tính thực tế xấp xỉ \(p\).

Calibration theo nhóm yêu cầu điều này cũng được xem xét trong từng nhóm:

\[
P(Y=1\mid \hat{P}=p,A=g)\approx p.
\]

Nếu score 0,8 được diễn giải là xác suất 80%, cần kiểm tra xem diễn giải đó có hợp lý với từng nhóm hay không.

Calibration tốt không tự động bảo đảm fairness. Một hệ thống có thể được calibration nhưng vẫn có selection rate khác nhau hoặc gây gánh nặng không đồng đều.

### 5.8. Các chỉ số không phải lúc nào cũng đồng thời thỏa mãn

Khi tỷ lệ nền của kết quả khác nhau giữa các nhóm và mô hình không dự đoán hoàn hảo, một số tiêu chí fairness có thể xung đột. Ví dụ, calibration/PPV parity và equalized odds không phải lúc nào cũng có thể đồng thời đạt được.

Vì vậy:
- Không tuyên bố một mô hình “công bằng tuyệt đối” chỉ vì một metric cân bằng.
- Nêu rõ metric nào được ưu tiên và vì sao.
- Ghi nhận metric nào chưa đạt và loại tổn hại liên quan.
- Đánh giá ảnh hưởng của việc thay đổi threshold.
- Tham vấn người chịu tác động và chuyên gia nghiệp vụ.

### 5.9. Đo cả hành động cuối cùng

Nếu mô hình chỉ xếp hạng nhưng nhân viên có quyền xem xét, cần đo:
- Tỷ lệ được chọn sau khi nhân viên xem xét.
- Tỷ lệ ghi đè score.
- Lý do ghi đè.
- Thời gian xử lý.
- Tỷ lệ yêu cầu bổ sung.
- Tỷ lệ khiếu nại và kết quả giải quyết.

Đo fairness trên dự đoán mà bỏ qua hành động thực tế có thể bỏ lỡ tác động quan trọng nhất.

## 6. Độ tin cậy và khả năng vận hành

### 6.1. Reliability là điều kiện của quyết định có trách nhiệm

Một mô hình có thể đạt metric tốt trên validation nhưng không đáng tin cậy trong môi trường thực tế nếu:
- Dữ liệu đầu vào thay đổi.
- Hệ thống gặp giá trị thiếu hoặc sai định dạng.
- Dự đoán ngoài phân phối huấn luyện.
- Hiệu năng giảm mạnh ở nhóm ít dữ liệu.
- Kết quả không ổn định giữa các lần chạy.
- Không có cách xử lý khi model hoặc dịch vụ gặp sự cố.

Độ tin cậy cần được xem xét trên cả mô hình, dữ liệu, hạ tầng và quy trình ra quyết định.

### 6.2. Error analysis theo nhóm và theo tình huống

Không chỉ xem metric tổng thể. Hãy phân tích lỗi theo:
- Nhóm người dùng.
- Loại hồ sơ.
- Khu vực.
- Mức độ thiếu dữ liệu.
- Thời gian và phiên bản mô hình.
- Các trường hợp gần ngưỡng.
- Tình huống mới hoặc hiếm.

Cần lưu ý số lượng mẫu. Một metric ước lượng từ 12 trường hợp không có cùng độ chắc chắn với metric từ 12.000 trường hợp.

### 6.3. Calibration và uncertainty

Một score xác suất chỉ có ý nghĩa khi được diễn giải đúng. Nếu mô hình không calibration, nhân viên có thể hiểu sai mức rủi ro.

Khi mô hình không chắc chắn hoặc đầu vào khác xa dữ liệu đã thấy, hệ thống có thể:
- Chuyển sang người có chuyên môn.
- Yêu cầu thêm thông tin.
- Đưa ra trạng thái “không đủ cơ sở”.
- Không tự động đưa ra quyết định bất lợi.

Không nên biến thiếu dữ liệu thành score thấp mặc định nếu chưa chứng minh lựa chọn đó phù hợp và không gây tác động bất lợi.

### 6.4. Distribution shift và drift

Dữ liệu triển khai có thể khác dữ liệu huấn luyện do:
- Thay đổi kinh tế hoặc chính sách.
- Thay đổi hành vi người dùng.
- Thay đổi quy trình thu thập.
- Mở rộng sang khu vực hoặc nhóm mới.
- Feature bị thay đổi hoặc mất nguồn.

Cần theo dõi:
- Feature distribution.
- Tỷ lệ missing.
- Score distribution.
- Metric khi nhãn đã có.
- Calibration.
- Error rate theo nhóm.
- Tỷ lệ chuyển tuyến, từ chối và khiếu nại.

Drift trong feature không nhất thiết đồng nghĩa hiệu năng đã giảm; nhưng là tín hiệu cần điều tra. Khi nhãn đến trễ, cần phân biệt chưa có nhãn với mô hình đang hoạt động tốt.

### 6.5. Robustness với điều kiện bất thường

Kiểm tra hệ thống trong các tình huống:
- Dữ liệu thiếu.
- Giá trị cực đoan.
- Định dạng không hợp lệ.
- Dữ liệu cũ hoặc không đồng bộ.
- Người dùng có nhu cầu hỗ trợ đặc biệt.
- Hệ thống ngoài bị gián đoạn.
- Mô hình trả về score ngoài miền hợp lệ.

Thiết kế fallback rõ ràng. Không nên để lỗi kỹ thuật âm thầm biến thành quyết định từ chối.

## 7. Proxy variables và dữ liệu lịch sử

### 7.1. Proxy có thể mang thông tin nhạy cảm

Một feature có thể không trực tiếp chứa thuộc tính nhạy cảm nhưng vẫn tương quan với nó.

Ví dụ:
- Mã bưu chính có thể phản ánh khu vực cư trú.
- Khoảng cách đến chi nhánh có thể phản ánh khả năng tiếp cận.
- Lịch sử mua hàng có thể phản ánh mức thu nhập hoặc lối sống.
- Khoảng trống trong lịch sử việc làm có thể liên quan đến trách nhiệm chăm sóc hoặc điều kiện sức khỏe.

Không thể kết luận một feature là phù hợp chỉ vì nó không có tên là thuộc tính nhạy cảm.

### 7.2. Dữ liệu lịch sử có thể chứa quyết định cũ

Nếu dữ liệu huấn luyện lấy từ các quyết định trước đây, mô hình có thể học lại quy tắc cũ và tái tạo những khác biệt vốn tồn tại trong quy trình.

Cần hỏi:
- Nhãn được tạo ra như thế nào?
- Ai có cơ hội xuất hiện trong dữ liệu?
- Ai bị loại khỏi quy trình trước khi có nhãn?
- Nhãn có đo đúng khái niệm cần dự đoán không?
- Có biến nào chỉ phản ánh quyết định cũ thay vì trạng thái thực tế không?

### 7.3. Correlation không phải causal effect

Một mô hình dự đoán tốt không chứng minh rằng feature là nguyên nhân của kết quả.

Ví dụ, một feature có tương quan với việc một người được tuyển có thể phản ánh cách nhà tuyển dụng trước đây chọn người, chứ không chứng minh feature đó làm tăng năng lực làm việc.

Nếu câu hỏi là “thay đổi chính sách này có cải thiện kết quả không?”, cần phương pháp đánh giá tác động nhân quả phù hợp. Chỉ so sánh correlation hoặc feature importance là chưa đủ.

### 7.4. Feature importance không phải lời giải thích đầy đủ

Feature importance, SHAP hoặc các phương pháp giải thích khác có thể giúp hiểu mô hình sử dụng thông tin nào. Tuy nhiên:
- Importance không chứng minh quan hệ nhân quả.
- Các feature tương quan có thể chia sẻ hoặc thay thế importance.
- Explanation có thể không ổn định giữa các điểm dữ liệu.
- Giải thích cho kỹ sư không nhất thiết là giải thích hữu ích cho người chịu quyết định.

Cần kết hợp giải thích mô hình với phân tích quy trình, kiểm tra dữ liệu và phản hồi người dùng.

## 8. Automation bias và vai trò của con người

### 8.1. Automation bias

Automation bias xảy ra khi con người quá tin vào đầu ra tự động và giảm mức độ kiểm tra độc lập.

Biểu hiện:
- Nhân viên chấp nhận score dù hồ sơ có bằng chứng mâu thuẫn.
- Cảnh báo của mô hình được ưu tiên hơn quan sát trực tiếp.
- Nhân viên ngại ghi đè vì nghĩ mô hình chính xác hơn.
- Người vận hành không biết mô hình có giới hạn ở nhóm hoặc tình huống nào.

### 8.2. Human-in-the-loop phải có ý nghĩa thực chất

Chỉ thêm nút “duyệt” cho con người không tạo ra oversight có hiệu quả.

Người xem xét cần:
- Được đào tạo về mục đích và giới hạn của mô hình.
- Có đủ thông tin để kiểm tra độc lập.
- Có thời gian và quyền ghi đè.
- Không bị phạt vì ghi đè hợp lý.
- Biết cách xử lý dữ liệu thiếu hoặc trường hợp ngoài phân phối.
- Có quy trình chuyển cấp khi rủi ro cao.

Nếu nhân viên không thể thay đổi kết quả hoặc không có đủ thông tin, việc con người xuất hiện trong quy trình chỉ mang tính hình thức.

### 8.3. Thiết kế giao diện hỗ trợ phán đoán

Một giao diện tốt nên:
- Nêu rõ score là dự đoán hay khuyến nghị.
- Hiển thị mức bất định và giới hạn áp dụng khi phù hợp.
- Không dùng màu sắc hoặc nhãn gây hiểu lầm như “chắc chắn an toàn”.
- Hiển thị thông tin cần thiết để kiểm tra.
- Cho phép ghi nhận lý do override.
- Tránh mặc định chọn sẵn phương án bất lợi.
- Có đường dẫn đến quy trình hỗ trợ hoặc escalation.

### 8.4. Đo chất lượng human review

Theo dõi:
- Tỷ lệ override.
- Tỷ lệ override theo nhóm và tình huống.
- Lý do override.
- Kết quả sau khi override.
- Tỷ lệ nhân viên phát hiện lỗi trong mẫu kiểm tra.
- Thời gian xem xét.
- Mức độ nhất quán giữa người đánh giá.

Tỷ lệ override thấp không tự động là tốt. Có thể mô hình rất phù hợp, nhưng cũng có thể nhân viên không có quyền hoặc không dám ghi đè.

## 9. Giải thích, thông báo và quyền sửa sai

### 9.1. Người chịu tác động cần biết điều gì?

Thông báo phù hợp thường cần giúp người dùng hiểu:
- Hệ thống đã hỗ trợ loại quyết định nào.
- Kết quả hiện tại là gì.
- Bước tiếp theo là gì.
- Thông tin nào có thể cần xác minh.
- Cách yêu cầu xem xét lại hoặc sửa dữ liệu.
- Kênh liên hệ khi có lỗi.

Mức độ chi tiết phải phù hợp với bối cảnh, quyền riêng tư, bảo mật và yêu cầu áp dụng.

### 9.2. Giải thích hữu ích cần gắn với hành động

Một thông báo như “điểm rủi ro cao” thường không đủ hữu ích.

Một giải thích thực tế hơn có thể nêu:
- Hồ sơ đang thiếu loại thông tin nào.
- Thông tin nào cần được xác minh.
- Quy trình sẽ tiếp tục ra sao.
- Người dùng có thể bổ sung hoặc sửa dữ liệu ở đâu.

Không nên đưa ra lý do giả hoặc diễn giải một tương quan như nguyên nhân chắc chắn.

### 9.3. Contestability và redress

Một hệ thống có trách nhiệm cần cho phép người chịu tác động:
- Yêu cầu xem xét lại.
- Báo dữ liệu sai.
- Cung cấp ngữ cảnh bị thiếu.
- Nhận phản hồi về kết quả xử lý.
- Được chuyển đến người có thẩm quyền khi cần.

Cần theo dõi cả số lượng yêu cầu và kết quả giải quyết. Khiếu nại ít không nhất thiết chứng minh hệ thống không có vấn đề; người dùng có thể không biết quyền của mình hoặc không đủ khả năng thực hiện quy trình.

## 10. Đánh giá tác động trước khi triển khai

### 10.1. Xây dựng impact assessment

Trước khi triển khai, lập bảng đánh giá theo từng rủi ro:

| Thành phần | Nội dung ghi nhận |
| --- | --- |
| Quyết định | Hành động được hỗ trợ hoặc tự động hóa |
| Stakeholder | Ai có thể hưởng lợi hoặc chịu ảnh hưởng |
| Tác động dự kiến | Lợi ích, gánh nặng và tổn hại |
| Cơ chế gây tác động | Feature, score, threshold, quy trình hoặc hành vi |
| Khả năng xảy ra | Thấp, trung bình, cao; kèm bằng chứng |
| Mức độ nghiêm trọng | Hậu quả nếu xảy ra |
| Khả năng phát hiện | Có thể nhận ra sớm đến đâu |
| Biện pháp giảm thiểu | Thay đổi dữ liệu, model, policy hoặc quy trình |
| Chủ sở hữu | Ai theo dõi và chịu trách nhiệm |
| Điều kiện dừng | Khi nào phải tạm dừng hoặc quay lại quy trình cũ |

### 10.2. Phân tích theo kịch bản

Không chỉ hỏi “mô hình hoạt động tốt trong điều kiện bình thường không?”. Hãy xây dựng các tình huống:

- Người dùng mới chưa có lịch sử.
- Người dùng có dữ liệu thiếu.
- Một nhóm ít xuất hiện trong tập huấn luyện.
- Người dùng cần công nghệ hỗ trợ.
- Dữ liệu bị trễ hoặc sai.
- Một feature quan trọng thay đổi định nghĩa.
- Score ở rất gần threshold.
- Mô hình và người vận hành đưa ra kết luận khác nhau.
- Hệ thống downstream bị lỗi.

Với mỗi kịch bản, ghi lại quyết định, hậu quả và cách fallback.

### 10.3. Thử nghiệm offline

Trước khi chạy thật:
- Kiểm tra metric tổng thể và theo nhóm.
- Kiểm tra calibration.
- Phân tích false positive và false negative.
- Kiểm tra dữ liệu thiếu và out-of-distribution.
- Thử nhiều threshold.
- Đánh giá độ ổn định theo thời gian và seed.
- Kiểm tra quy trình giải thích, khiếu nại và override.

Offline evaluation không thể tái tạo đầy đủ hành vi người dùng và phản ứng của nhân viên, nên cần các bước kiểm tra vận hành.

### 10.4. Shadow mode

Trong shadow mode, mô hình chạy trên dữ liệu thực nhưng đầu ra chưa được dùng để quyết định chính thức.

Có thể quan sát:
- Score và phân phối score.
- Khác biệt với quy trình hiện tại.
- Tỷ lệ thiếu dữ liệu.
- Độ trễ và lỗi kỹ thuật.
- Nhóm hoặc tình huống có kết quả bất thường.

Shadow mode giúp phát hiện vấn đề vận hành nhưng không đo đầy đủ tác động vì đầu ra chưa làm thay đổi quyết định thực tế.

### 10.5. Pilot có kiểm soát

Nếu thử nghiệm trực tiếp, cần:
- Phạm vi giới hạn và xác định trước.
- Giám sát của người có thẩm quyền.
- Điều kiện dừng rõ ràng.
- Cơ chế khắc phục khi có quyết định sai.
- Theo dõi nhóm chịu tác động.
- Đảm bảo người tham gia không bị đặt vào rủi ro không chấp nhận được.

Không nên ngẫu nhiên hóa quyền tiếp cận dịch vụ thiết yếu hoặc quyền lợi quan trọng chỉ để có một thử nghiệm thuận tiện. Thiết kế đánh giá cần xem xét đạo đức, tính hợp lệ và bối cảnh áp dụng.

## 11. Giám sát sau triển khai

### 11.1. Giám sát nhiều lớp

Một dashboard chỉ có accuracy không đủ. Có thể tổ chức theo các lớp:

| Lớp giám sát | Chỉ số hoặc tín hiệu |
| --- | --- |
| Dữ liệu | Missing rate, schema errors, distribution shift |
| Mô hình | AUC, precision, recall, calibration, uncertainty |
| Công bằng | Selection rate, TPR/FPR, PPV và coverage theo nhóm |
| Quy trình | Tỷ lệ chuyển tuyến, override, thời gian xử lý |
| Tác động | Khiếu nại, quyết định được sửa, cơ hội hoặc gánh nặng |
| Vận hành | Latency, availability, lỗi tích hợp, fallback |
| Quản trị | Phiên bản, người phê duyệt, sự cố, hành động khắc phục |

### 11.2. Nhãn đến trễ

Trong nhiều quyết định, kết quả thật chỉ xuất hiện sau một thời gian.

Ví dụ:
- Khả năng trả nợ chỉ biết sau nhiều kỳ thanh toán.
- Hiệu suất tuyển dụng chỉ được quan sát sau một thời gian làm việc.
- Kết quả điều trị có thể cần theo dõi lâu dài.

Không nên diễn giải “chưa có nhãn” là “dự đoán đúng”. Hãy theo dõi label coverage, độ trễ nhãn và cohort đã đủ thời gian quan sát.

### 11.3. Monitoring theo nhóm

Mỗi metric nên đi kèm:
- Số lượng mẫu.
- Khoảng thời gian.
- Phiên bản mô hình.
- Định nghĩa nhóm.
- Định nghĩa nhãn.
- Threshold và policy version.
- Khoảng tin cậy hoặc mức bất định.

Nếu một nhóm có ít mẫu, có thể gộp cửa sổ thời gian hợp lý hoặc sử dụng kiểm tra định tính, nhưng phải ghi rõ giới hạn.

### 11.4. Cảnh báo và ngưỡng hành động

Không phải mọi thay đổi đều cần dừng hệ thống. Nên phân biệt:

- **Theo dõi:** biến động nhỏ, chưa đủ bằng chứng.
- **Điều tra:** metric hoặc quy trình vượt ngưỡng cảnh báo.
- **Giảm phạm vi:** chuyển một số trường hợp sang review thủ công.
- **Tạm dừng:** có bằng chứng về tổn hại nghiêm trọng hoặc lỗi không thể kiểm soát.
- **Khôi phục:** quay lại phiên bản hoặc quy trình dự phòng đã được phê duyệt.

Ngưỡng cần dựa trên mức rủi ro và mục tiêu nghiệp vụ, không đặt chỉ để dashboard trông ổn định.

### 11.5. Incident response

Khi phát hiện tác động ngoài ý muốn:

1. Ghi nhận sự cố và thời điểm phát hiện.
2. Xác định phiên bản model, policy, dữ liệu và nhóm bị ảnh hưởng.
3. Hạn chế hoặc tạm dừng hành động có nguy cơ.
4. Bảo toàn log và bằng chứng cần thiết.
5. Chuyển các trường hợp phù hợp sang quy trình review an toàn.
6. Thông báo cho chủ sở hữu và các bên cần biết theo quy trình.
7. Xác định nguyên nhân gốc: data, model, threshold, giao diện hay vận hành.
8. Khắc phục và kiểm thử lại.
9. Xem xét các quyết định đã bị ảnh hưởng và phương án sửa sai.
10. Ghi nhận bài học và cập nhật monitoring.

## 12. Ví dụ thực hành: kiểm tra chỉ số theo nhóm

Giả sử một nhóm phân tích có bảng kết quả của hệ thống sàng lọc. Mỗi dòng là một trường hợp đã có nhãn tham chiếu và quyết định cuối cùng.

Các cột:
- group: nhóm được phép dùng trong đánh giá.
- y_true: nhãn tham chiếu, 1 nghĩa là đủ điều kiện.
- y_pred: quyết định của hệ thống, 1 nghĩa là được chọn.

Ví dụ sau tính selection rate, TPR, FPR và precision theo nhóm. Dữ liệu minh họa không đại diện cho một tổ chức hoặc dân số thực tế.

### 12.1. Tạo dữ liệu minh họa và hàm metric

~~~python
import pandas as pd

def safe_rate(numerator, denominator):
    if denominator == 0:
        return float("nan")
    return numerator / denominator

def group_metrics(frame):
    rows = []

    for group, part in frame.groupby("group", dropna=False):
        y_true = part["y_true"].astype(int)
        y_pred = part["y_pred"].astype(int)

        tp = int(((y_true == 1) & (y_pred == 1)).sum())
        fp = int(((y_true == 0) & (y_pred == 1)).sum())
        tn = int(((y_true == 0) & (y_pred == 0)).sum())
        fn = int(((y_true == 1) & (y_pred == 0)).sum())

        rows.append({
            "group": group,
            "n": len(part),
            "selection_rate": safe_rate(
                int((y_pred == 1).sum()),
                len(part),
            ),
            "tpr": safe_rate(tp, tp + fn),
            "fpr": safe_rate(fp, fp + tn),
            "precision": safe_rate(tp, tp + fp),
            "positive_prevalence": safe_rate(
                int((y_true == 1).sum()),
                len(part),
            ),
        })

    return pd.DataFrame(rows)

data = pd.DataFrame({
    "group": ["A"] * 10 + ["B"] * 10,
    "y_true": [
        1, 1, 1, 1, 1, 0, 0, 0, 0, 0,
        1, 1, 1, 1, 1, 0, 0, 0, 0, 0,
    ],
    "y_pred": [
        1, 1, 1, 1, 0, 1, 0, 0, 0, 0,
        1, 1, 0, 0, 0, 1, 1, 1, 0, 0,
    ],
})

report = group_metrics(data)
print(report.round(3))
~~~

### 12.2. Đọc kết quả

Khi đọc bảng metric:
- Selection rate cho biết tỷ lệ được chọn.
- TPR cho biết tỷ lệ trường hợp đủ điều kiện được chọn.
- FPR cho biết tỷ lệ trường hợp không đủ điều kiện nhưng vẫn được chọn.
- Precision cho biết tỷ lệ đủ điều kiện trong số trường hợp được chọn.
- Positive prevalence cho biết tỷ lệ nhãn dương tính trong dữ liệu quan sát.

Với bộ dữ liệu nhỏ như ví dụ, mỗi trường hợp có thể làm tỷ lệ thay đổi đáng kể. Không nên dùng các con số này để kết luận về công bằng trong một hệ thống thực tế.

### 12.3. Thêm khoảng tin cậy bằng bootstrap

Một cách đơn giản để hiểu độ bất định là lấy mẫu lại các quan sát trong từng nhóm. Ví dụ dưới đây minh họa bootstrap cho selection rate; với dữ liệu phụ thuộc theo người dùng hoặc cụm, cần bootstrap theo đơn vị độc lập phù hợp thay vì lấy từng dòng tùy ý.

~~~python
import numpy as np

def bootstrap_selection_rate(
    frame,
    group_value,
    n_bootstrap=2000,
    seed=42,
):
    part = frame.loc[frame["group"] == group_value]
    values = part["y_pred"].to_numpy(dtype=float)

    if len(values) == 0:
        return None

    rng = np.random.default_rng(seed)
    estimates = []

    for _ in range(n_bootstrap):
        sample = rng.choice(
            values,
            size=len(values),
            replace=True,
        )
        estimates.append(sample.mean())

    return {
        "estimate": float(values.mean()),
        "ci_low": float(np.quantile(estimates, 0.025)),
        "ci_high": float(np.quantile(estimates, 0.975)),
        "n": len(values),
    }

for group in sorted(data["group"].unique()):
    print(
        group,
        bootstrap_selection_rate(data, group),
    )
~~~

Khoảng tin cậy bootstrap phản ánh biến động lấy mẫu theo thiết kế đã chọn. Nó không sửa được thiên lệch do dữ liệu thiếu đại diện, nhãn sai hoặc quy trình chọn lọc.

### 12.4. Những gì đoạn code chưa trả lời

Đoạn code trên chỉ tính metric mô tả trên dữ liệu đã có. Nó không thể tự xác định:
- Nhãn tham chiếu có công bằng hoặc chính xác không.
- Các nhóm có cùng cơ hội xuất hiện trong dữ liệu không.
- Ngưỡng có phù hợp với hậu quả nghiệp vụ không.
- Khác biệt có nguyên nhân từ mô hình hay quy trình downstream.
- Có tổn hại thực tế nào đã xảy ra không.
- Việc sử dụng thuộc tính nhóm có phù hợp với bối cảnh và yêu cầu bảo vệ dữ liệu không.

Metric là điểm bắt đầu cho điều tra, không phải phán quyết cuối cùng.

## 13. Case study: ưu tiên hồ sơ hỗ trợ dịch vụ

Một đơn vị hỗ trợ cộng đồng nhận nhiều yêu cầu hơn khả năng xử lý trong ngày. Đơn vị xây dựng mô hình dự đoán hồ sơ nào cần được xử lý trước. Score cao được đưa lên đầu hàng đợi.

### 13.1. Mục tiêu ban đầu

Mục tiêu được mô tả là “giảm thời gian chờ cho các trường hợp cần hỗ trợ khẩn cấp”.

Tuy nhiên, nhóm phát triển dùng dữ liệu lịch sử về thời gian xử lý và mức độ hoàn tất. Những người trước đây đã được phục vụ đầy đủ có nhiều bản ghi hơn. Người dùng ở khu vực khó tiếp cận có dữ liệu ít và thiếu nhất quán.

### 13.2. Dấu hiệu tác động ngoài ý muốn

Sau khi thử nghiệm, nhóm nhận thấy:
- Một số khu vực có tỷ lệ hồ sơ bị xếp cuối hàng đợi cao.
- Người dùng mới có score bất ổn do thiếu lịch sử.
- Nhân viên thường xử lý hồ sơ có score cao trước, kể cả khi có thông tin mới về tình trạng khẩn cấp.
- Người dùng bị yêu cầu bổ sung giấy tờ nhiều lần.
- Dữ liệu phản hồi tập trung ở nhóm được xử lý nhanh, khiến mô hình có ít thông tin về nhóm chờ lâu.

### 13.3. Phân tích nguyên nhân

Có thể có nhiều nguyên nhân cùng lúc:

1. **Data coverage:** dữ liệu lịch sử không đại diện cho người dùng mới và khu vực ít được phục vụ.
2. **Proxy:** lịch sử tương tác và khoảng cách có thể phản ánh khả năng tiếp cận dịch vụ.
3. **Objective mismatch:** thời gian hoàn tất trong lịch sử không tương đương mức độ khẩn cấp hiện tại.
4. **Threshold/policy:** score được dùng để sắp hàng đợi mà không có quy tắc ưu tiên tình huống khẩn cấp.
5. **Automation bias:** nhân viên quá tin vào thứ hạng.
6. **Feedback loop:** hồ sơ được xử lý sớm tạo ra nhiều nhãn và dữ liệu hơn cho mô hình.

### 13.4. Biện pháp khắc phục

- Định nghĩa lại mục tiêu theo nhu cầu hỗ trợ và mức độ khẩn cấp, có chuyên gia nghiệp vụ xác nhận.
- Bổ sung cơ chế ưu tiên bắt buộc cho các tình huống khẩn cấp được xác minh.
- Cho phép người dùng mới được đánh giá bằng thông tin hiện tại thay vì bị phạt vì thiếu lịch sử.
- Kiểm tra coverage và chất lượng dữ liệu theo khu vực.
- Đo thời gian chờ, tỷ lệ hoàn tất, số lần bổ sung giấy tờ và khiếu nại theo nhóm.
- Đào tạo nhân viên về giới hạn của score và quyền override.
- Chạy shadow mode trước khi bật lại việc dùng score để xếp hàng.
- Đặt điều kiện tạm dừng nếu nhóm nào đó bị trì hoãn nghiêm trọng hoặc dữ liệu đầu vào mất ổn định.

### 13.5. Bài học

Một mô hình có thể tối ưu đúng metric đã được giao nhưng metric đó không đại diện đầy đủ cho mục tiêu xã hội hoặc nghiệp vụ. Cần kiểm tra mục tiêu, dữ liệu, quy tắc vận hành và hệ quả đối với người dùng như một hệ thống thống nhất.

## 14. Ma trận ưu tiên rủi ro

Có thể dùng ma trận đơn giản để xếp thứ tự điều tra. Đây là công cụ quản lý nội bộ, không thay thế đánh giá chuyên môn.

| Khả năng xảy ra | Mức độ nghiêm trọng | Ưu tiên xử lý |
| --- | --- | --- |
| Thấp | Thấp | Theo dõi định kỳ |
| Cao | Thấp | Giảm xác suất, giám sát |
| Thấp | Cao | Chuẩn bị biện pháp phòng ngừa và phương án ứng phó |
| Cao | Cao | Không triển khai hoặc tạm dừng cho đến khi kiểm soát được |

Khi đánh giá, đừng chỉ ghi nhãn thấp/trung bình/cao. Nên đính kèm:
- Bằng chứng và nguồn dữ liệu.
- Nhóm có thể chịu ảnh hưởng.
- Thời gian phơi nhiễm.
- Khả năng đảo ngược quyết định.
- Mức độ dễ phát hiện.
- Người chịu trách nhiệm.
- Hành động và thời hạn.

Một sự cố ít xảy ra nhưng có hậu quả nghiêm trọng vẫn cần được ưu tiên.

## 15. Quy trình xử lý khi phát hiện tác động bất lợi

Một quy trình thực tế có thể gồm:

### Bước 1. Xác nhận tín hiệu

Kiểm tra định nghĩa metric, số lượng mẫu, khoảng thời gian, phiên bản model và policy. Loại trừ lỗi tính toán hoặc thay đổi schema.

### Bước 2. Khoanh vùng

Xác định:
- Ai bị ảnh hưởng.
- Quyết định nào đã xảy ra.
- Từ thời điểm nào.
- Bao nhiêu trường hợp có thể liên quan.
- Có nhóm hoặc tình huống cụ thể nào bị ảnh hưởng nhiều hơn.

### Bước 3. Giảm thiểu ngay

Tùy mức độ:
- Tắt một nhánh tự động.
- Tăng tỷ lệ review thủ công.
- Tạm thời dùng quy trình dự phòng.
- Ngừng dùng feature hoặc nguồn dữ liệu đang lỗi.
- Tạm dừng mô hình nếu không thể bảo đảm quyết định an toàn.

### Bước 4. Điều tra nguyên nhân gốc

Kiểm tra dữ liệu, feature, model, threshold, policy, giao diện, đào tạo nhân viên và tích hợp hệ thống. Không mặc định mọi sự cố đều do thuật toán.

### Bước 5. Khắc phục người bị ảnh hưởng

Xem xét:
- Quyết định nào cần được đánh giá lại.
- Dữ liệu nào cần sửa.
- Có cần khôi phục quyền lợi hoặc cơ hội không.
- Người dùng cần được thông báo thế nào.
- Khiếu nại tồn đọng cần được giải quyết ra sao.

### Bước 6. Xác nhận trước khi bật lại

Kiểm thử lại theo nhóm, kịch bản, phiên bản dữ liệu và quy trình thực tế. Chỉ bật lại khi điều kiện an toàn đã được xác nhận bởi người có thẩm quyền.

### Bước 7. Học từ sự cố

Ghi lại nguyên nhân, tác động, thời gian phản ứng, biện pháp và thay đổi cần thiết trong quy trình quản trị.

## 16. Hồ sơ đánh giá tác động tối thiểu

Một hồ sơ có thể gồm các mục:

1. **Mục đích:** vấn đề và quyết định mà mô hình hỗ trợ.
2. **Phạm vi:** người dùng, khu vực, thời gian và hệ thống downstream.
3. **Stakeholder:** nhóm hưởng lợi, nhóm chịu ảnh hưởng và người vận hành.
4. **Dữ liệu:** nguồn, chất lượng, coverage, nhãn và giới hạn.
5. **Mô hình:** loại đầu ra, metric tổng thể và metric theo nhóm.
6. **Chính sách:** threshold, ngoại lệ, quyền override và cách chuyển tuyến.
7. **Tác động:** lợi ích, gánh nặng, tổn hại trực tiếp và gián tiếp.
8. **Rủi ro:** khả năng xảy ra, mức nghiêm trọng và khả năng phát hiện.
9. **Biện pháp:** giảm thiểu, fallback, thông báo và khiếu nại.
10. **Giám sát:** chỉ số, cửa sổ thời gian, ngưỡng cảnh báo và người phụ trách.
11. **Điều kiện dừng:** dấu hiệu phải giảm phạm vi hoặc tạm dừng.
12. **Phê duyệt:** người chịu trách nhiệm và ngày xem xét lại.

Hồ sơ cần được cập nhật khi thay đổi dữ liệu, model, threshold, mục đích sử dụng, nhóm người dùng hoặc chính sách.

## 17. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
| --- | --- | --- |
| Chỉ báo cáo accuracy tổng thể | Che khuất lỗi ở nhóm nhỏ | Báo cáo metric theo nhóm và cỡ mẫu |
| Coi fairness là một metric duy nhất | Mỗi metric phản ánh một loại yêu cầu | Xác định loại tổn hại và tiêu chí phù hợp |
| Dùng thuộc tính proxy mà không kiểm tra | Có thể tái tạo khác biệt lịch sử | Kiểm tra feature, nguồn và tác động |
| Tin nhãn lịch sử tuyệt đối | Nhãn có thể phản ánh quyết định cũ | Kiểm tra quy trình tạo nhãn và selective labels |
| Xem score là quyết định | Bỏ qua threshold và policy | Đánh giá hành động cuối cùng |
| Có human review nhưng không có quyền override | Giám sát chỉ mang tính hình thức | Cấp quyền, thời gian và đào tạo |
| Không đo khiếu nại | Không biết người dùng có thể sửa sai không | Theo dõi yêu cầu và kết quả giải quyết |
| Không theo dõi nhãn đến trễ | Nhầm thiếu dữ liệu với hiệu năng tốt | Theo dõi label coverage và maturity |
| Dùng test set nhiều lần để chọn mô hình | Làm mất tính độc lập của đánh giá | Giữ test độc lập, dùng validation cho lựa chọn |
| Chỉ kiểm tra trước triển khai | Không phát hiện drift và feedback loop | Giám sát liên tục và định kỳ đánh giá lại |
| Không có fallback | Lỗi kỹ thuật có thể thành quyết định bất lợi | Thiết kế quy trình dự phòng |
| Chỉ sửa mô hình khi có sự cố | Nguyên nhân có thể nằm ở policy hoặc giao diện | Điều tra toàn bộ hệ thống |

## 18. Bài tập tự kiểm tra

### Bài 1. Phân biệt metric và tác động

Một mô hình có AUC cao nhưng một nhóm phải bổ sung giấy tờ nhiều hơn gấp đôi.

**Câu hỏi:** AUC cao có chứng minh hệ thống không gây bất lợi không?

**Tự đối chiếu:** Không. AUC đo khả năng xếp hạng, không đo toàn bộ gánh nặng trong quy trình. Cần kiểm tra tỷ lệ bổ sung, thời gian, lý do và kết quả theo nhóm.

### Bài 2. Xác định chuỗi quyết định

Một mô hình dự đoán rủi ro, sau đó policy tự động chuyển hồ sơ score thấp sang trạng thái từ chối.

**Câu hỏi:** Những thành phần nào cần được đánh giá?

**Tự đối chiếu:** Dữ liệu, feature, model, calibration, threshold, policy, giao diện, thông báo và quy trình khiếu nại.

### Bài 3. Selection rate

Nhóm A có 40 trong 100 người được chọn; nhóm B có 20 trong 100 người được chọn.

**Câu hỏi:** Selection rate của mỗi nhóm là bao nhiêu và kết luận nào chưa thể đưa ra?

**Tự đối chiếu:** Nhóm A là 40%, nhóm B là 20%. Có thể nhận diện chênh lệch tỷ lệ được chọn, nhưng chưa thể kết luận nguyên nhân hoặc tính công bằng nếu chưa xem nhãn, bối cảnh, cỡ mẫu, tiêu chí và hậu quả.

### Bài 4. Equal Opportunity

Một hệ thống có TPR thấp hơn rõ rệt ở nhóm B.

**Câu hỏi:** Điều này có thể có nghĩa gì?

**Tự đối chiếu:** Trong số người thực sự thuộc lớp dương tính, nhóm B có tỷ lệ được nhận diện thấp hơn, tức có thể bị bỏ sót nhiều hơn. Cần kiểm tra nhãn, số mẫu và hậu quả của false negative.

### Bài 5. Calibration

Hai nhóm nhận score 0,8 nhưng tỷ lệ kết quả dương tính thực tế khác nhau đáng kể.

**Câu hỏi:** Cần kiểm tra điều gì?

**Tự đối chiếu:** Calibration theo nhóm, coverage và cách tạo nhãn. Score cùng giá trị có thể không mang cùng ý nghĩa xác suất ở hai nhóm.

### Bài 6. Feedback loop

Khu vực bị đánh dấu rủi ro cao được kiểm tra thường xuyên hơn, từ đó tạo thêm nhiều bản ghi vi phạm.

**Câu hỏi:** Vì sao dữ liệu tương lai có thể củng cố đánh giá ban đầu?

**Tự đối chiếu:** Quyết định kiểm tra làm thay đổi cơ hội quan sát nhãn. Dữ liệu thu được không còn là mẫu thụ động của toàn bộ khu vực.

### Bài 7. Automation bias

Nhân viên luôn chọn phương án score đề xuất dù có bằng chứng mới trái ngược.

**Câu hỏi:** Có thể cải thiện bằng cách thêm một nút xác nhận không?

**Tự đối chiếu:** Không đủ. Cần đào tạo, thông tin kiểm tra, quyền override thực chất, thời gian và cơ chế theo dõi chất lượng review.

### Bài 8. Nhãn chọn lọc

Chỉ hồ sơ được duyệt mới có kết quả trả nợ.

**Câu hỏi:** Có thể dùng dữ liệu trả nợ đó để đánh giá chính xác mọi hồ sơ bị từ chối không?

**Tự đối chiếu:** Không trực tiếp. Nhãn chỉ quan sát ở nhóm được duyệt, gây selective labels. Cần phương pháp đánh giá và giả định phù hợp.

### Bài 9. Shadow mode

Mô hình chạy trên dữ liệu thực nhưng không ảnh hưởng quyết định.

**Câu hỏi:** Shadow mode giúp kiểm tra điều gì và chưa thể trả lời điều gì?

**Tự đối chiếu:** Có thể kiểm tra score, độ trễ, missing data, lỗi và khác biệt với quy trình hiện tại. Chưa đo đầy đủ tác động do hành vi người dùng và nhân viên chưa bị thay đổi bởi đầu ra.

### Bài 10. Điều kiện tạm dừng

Một nhóm có tỷ lệ từ chối tăng đột biến sau khi đổi phiên bản model.

**Câu hỏi:** Nên làm gì trước khi kết luận nguyên nhân?

**Tự đối chiếu:** Xác nhận metric, cỡ mẫu, phiên bản, threshold và dữ liệu; khoanh vùng ảnh hưởng; áp dụng biện pháp giảm thiểu nếu có rủi ro; điều tra model, policy và vận hành.

## 19. Checklist trước và sau triển khai

### Trước triển khai

- [ ] Mô tả rõ quyết định và hành động mà mô hình hỗ trợ.
- [ ] Xác định người dùng, stakeholder và nhóm có thể chịu ảnh hưởng.
- [ ] Phân loại mức độ ảnh hưởng và khả năng đảo ngược.
- [ ] Kiểm tra nguồn dữ liệu, coverage, nhãn và selective labels.
- [ ] Kiểm tra feature proxy và dữ liệu lịch sử.
- [ ] Đánh giá metric tổng thể và theo nhóm.
- [ ] Đánh giá selection rate, TPR, FPR, precision và calibration khi phù hợp.
- [ ] Ghi rõ metric fairness được chọn và giới hạn của nó.
- [ ] Kiểm tra threshold, policy rules và ngoại lệ.
- [ ] Kiểm thử tình huống thiếu dữ liệu, out-of-distribution và score gần ngưỡng.
- [ ] Thiết kế human review có quyền override thực chất.
- [ ] Có thông báo, khiếu nại và quy trình sửa dữ liệu.
- [ ] Chạy offline evaluation và shadow mode phù hợp.
- [ ] Xác định ngưỡng cảnh báo, điều kiện dừng và fallback.
- [ ] Chỉ định người chịu trách nhiệm phê duyệt và giám sát.

### Sau triển khai

- [ ] Theo dõi dữ liệu, model, policy và hạ tầng.
- [ ] Theo dõi metric và tác động theo nhóm.
- [ ] Ghi nhận số mẫu và độ trễ nhãn.
- [ ] Theo dõi override, khiếu nại và quyết định được sửa.
- [ ] Kiểm tra feedback loops và thay đổi hành vi.
- [ ] Điều tra các cảnh báo thay vì chỉ nhìn dashboard.
- [ ] Tạm dừng hoặc giảm phạm vi khi vượt điều kiện an toàn.
- [ ] Đánh giá lại khi đổi dữ liệu, model, threshold hoặc mục đích.
- [ ] Xem xét và khắc phục các quyết định đã bị ảnh hưởng.
- [ ] Lưu bằng chứng, quyết định và hành động khắc phục.

## Ghi nhớ

Tác động ngoài ý muốn xuất hiện khi dự đoán được chuyển thành hành động trong một bối cảnh cụ thể. Vì vậy, phải đánh giá chuỗi dữ liệu, feature, mô hình, threshold, policy, người vận hành và kết quả thực tế. Một metric tổng thể tốt không bảo đảm mọi nhóm đều nhận được chất lượng hoặc cơ hội tương đương.

Công bằng có nhiều định nghĩa: selection rate, demographic parity, equal opportunity, equalized odds, precision và calibration trả lời những câu hỏi khác nhau. Không có chỉ số đơn lẻ phù hợp cho mọi quyết định; cần liên hệ metric với loại sai lầm, hậu quả và bối cảnh.

Độ tin cậy còn phụ thuộc vào dữ liệu, bất định, drift, robustness, giao diện và quy trình dự phòng. Human review chỉ có ý nghĩa khi người vận hành có thông tin, thời gian, kỹ năng và quyền thay đổi kết quả. Người chịu tác động cần biết cách yêu cầu giải thích, sửa dữ liệu và khiếu nại.

Trước triển khai, hãy lập bản đồ stakeholder, đánh giá rủi ro theo kịch bản, kiểm tra metric theo nhóm và thử nghiệm có kiểm soát. Sau triển khai, theo dõi cả chất lượng dự đoán lẫn hành động, thời gian chờ, override, khiếu nại và hệ quả thực tế. Khi có tín hiệu tổn hại, cần khoanh vùng, giảm thiểu, điều tra nguyên nhân gốc và khắc phục người bị ảnh hưởng.

Một hệ thống quyết định đáng tin cậy phải có cách nhận ra khi nó sai, giới hạn tác động của sai lầm và cho phép con người sửa lại quyết định.

