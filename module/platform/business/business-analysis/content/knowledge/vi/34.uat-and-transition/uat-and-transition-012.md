# Đánh giá mức sẵn sàng và nguyên nhân người dùng phản đối thay đổi

Một người dùng nói “tôi chưa muốn chuyển sang hệ thống mới” có thể đang thiếu thông tin, chưa được thực hành, không có quyền truy cập hoặc thấy một bước mới làm tăng công việc. Họ cũng có thể chỉ ra một kiểm soát bị thiếu hoặc một chỉ số đang phản ánh sai trách nhiệm của mình. Gắn tất cả vào nhãn “ngại thay đổi” sẽ làm mất thông tin cần để triển khai đúng.

Đánh giá mức sẵn sàng là xác định **nhóm nào có thể thực hiện công việc nào, trong điều kiện nào và còn thiếu điều gì**. Phân tích ý kiến phản đối giúp tìm giả thuyết nguyên nhân, kiểm tra bằng chứng và lựa chọn biện pháp phù hợp. Mục tiêu không phải làm biến mất mọi ý kiến bất đồng, mà là giúp các bên hiểu tác động, bảo vệ yêu cầu bắt buộc và có đủ điều kiện thực hiện thay đổi.

Bài học thuộc chương **Nghiệm thu và chuyển đổi** của BUSINESS_ANALYSIS. Nội dung nối khảo sát nhu cầu, phân tích quy trình và quyền/trách nhiệm với UAT, chuẩn bị sử dụng và đánh giá sau thay đổi. Mọi nhóm, mã, cuộc khảo sát, quan sát tác vụ, kết quả và phân công dưới đây đều là **giả lập phục vụ học tập**; không có người dùng thật được khảo sát hoặc một đợt chuyển đổi thực tế được thực hiện.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Tách mức sẵn sàng của cá nhân, nhóm công việc và điều kiện tổ chức/hệ thống.
- Phân biệt đồng ý về mục tiêu, khả năng thực hiện tác vụ, cơ hội thực hành và quyền/điều kiện làm việc.
- Ghi ý kiến phản đối thành vấn đề có bối cảnh và giả thuyết kiểm tra được, thay vì quy kết thái độ.
- Kết hợp khảo sát, phỏng vấn, quan sát tác vụ và dữ liệu vận hành phù hợp.
- Đọc dữ liệu mẫu có giới hạn, không gộp sai nhóm hoặc biến số lựa chọn thành số người.
- Chọn biện pháp, chủ trách nhiệm và bằng chứng theo dõi tương ứng nguyên nhân đã được xác nhận.
- Trình kết luận sẵn sàng có phạm vi, điểm còn chặn và quyết định cần từ đúng người.

## 2. Mức sẵn sàng không chỉ là mức đồng ý

Một người ủng hộ mục tiêu có thể chưa được cấp quyền. Một người chưa đồng ý với cách thiết kế vẫn có thể thực hiện đúng tác vụ trong ca đã thử. Người đã học xong có thể chưa có thời gian, dữ liệu hoặc sự hỗ trợ để làm việc trong điều kiện thật.

Có thể tổ chức việc đánh giá theo các chiều sau. Đây là **khung làm việc của bài học**, không phải một thang chuẩn dùng chung:

| Chiều | Câu hỏi | Bằng chứng gợi ý |
|---|---|---|
| Hiểu mục tiêu và tác động | Người dùng biết lý do, việc gì thay đổi và điều gì thuộc trách nhiệm không? | Diễn giải bằng lời của họ, câu hỏi còn mở, nguồn thông tin đã nhận |
| Giá trị và mức đồng thuận | Họ thấy lợi ích/chi phí nào, đồng ý phần nào và bất đồng phần nào? | Ý kiến có tình huống, điều kiện chấp nhận, tác động thực tế |
| Khả năng thực hiện | Có làm đúng tác vụ thuộc vai trò với dữ liệu/tiêu chí đã chốt không? | Quan sát tự làm, làm sau trợ giúp, lỗi và phần chưa hoàn thành |
| Điều kiện làm việc | Có tài khoản/quyền, thiết bị, dữ liệu, thời gian và phụ thuộc cần thiết không? | Kiểm tra truy cập, nguồn dữ liệu, lịch làm việc và ranh giới hệ thống |
| Quy trình và trách nhiệm | Bước mới, bàn giao, ngoại lệ và người chịu trách nhiệm có rõ/khả thi không? | Đi qua kịch bản, đối chiếu quy trình, đầu mối đã tiếp nhận |
| Hỗ trợ và theo dõi | Khi không làm được hoặc kết quả chưa rõ, ai hỗ trợ đến khi giải quyết? | Kênh/ca trực, dữ liệu cần cung cấp, diễn tập xử lý và điều kiện đóng |

Không cộng các chiều thành một điểm tổng rồi dùng điểm cao ở hiểu mục tiêu để bù việc không có quyền hoặc vi phạm quy tắc. Một điều kiện bắt buộc chưa đáp ứng vẫn cần được giải quyết cho phần sử dụng liên quan.

### 2.1. Ba cấp độ cần nhìn cùng nhau

- **Cá nhân/vai trò:** hiểu, thực hiện được và biết tìm hỗ trợ trong tác vụ của mình.
- **Nhóm/quy trình:** các vai trò bàn giao được, có dữ liệu và trách nhiệm xuyên bước.
- **Tổ chức/hệ thống:** danh mục, quyền, cấu hình, nguồn lực, chính sách và hỗ trợ cho phép công việc diễn ra.

Đào tạo một người không sửa được một danh mục người duyệt hết hiệu lực. Sửa giao diện không tự tạo thời gian thực hành cho một nhóm đang phải xử lý hai quy trình song song. Xác định đúng cấp giúp giao việc đúng đầu mối.

### 2.2. Sẵn sàng cho phạm vi nào?

Cần nêu vai trò, tác vụ, đơn vị, dữ liệu, kênh và thời điểm dự kiến. “DV-A đã sẵn sàng” quá rộng nếu chỉ quan sát một số người lập trên môi trường thử. Có thể có đủ bằng chứng cho một tác vụ, còn vai trò người duyệt hoặc báo cáo vẫn cần xử lý.

Một phạm vi nhỏ cũng có thể bị ảnh hưởng bởi điều kiện chung. Không tự coi thử ít người thì quyền, dữ liệu và đầu mối hỗ trợ không còn quan trọng. Nếu đề nghị giới hạn sử dụng, biện pháp giới hạn phải thực hiện được và được xem xét đúng thẩm quyền.

## 3. Nghe ý kiến phản đối bằng câu hỏi về công việc

Một phát biểu nên được làm rõ ở bốn phần:

1. **Người/vai trò và tình huống:** xảy ra khi họ làm việc gì, với dữ liệu, trạng thái và điều kiện nào?
2. **Điều họ lo ngại hoặc không chấp nhận:** phần nào của thay đổi, hậu quả nào đối với họ hoặc người khác?
3. **Bằng chứng/kinh nghiệm:** đã trực tiếp quan sát, nghe thông tin hay đang dự đoán?
4. **Điều kiện giúp giải quyết:** cần làm rõ, sửa, thực hành, có quyền hoặc có quyết định nào?

Ví dụ, thay vì hỏi “vì sao anh/chị không hợp tác?”, có thể hỏi:

> Trong bước gửi phiếu, phần nào khiến anh/chị chưa muốn dùng? Có thể đi qua một trường hợp cụ thể, chỉ ra thông tin phải nhập lại hoặc kết quả chưa tin được không?

Câu hỏi mở không có nghĩa mặc định mọi đề nghị đều được thực hiện. Nó giúp xác định điều cần kiểm tra trước khi giữ/sửa phương án. Khi ý kiến muốn bỏ một kiểm soát bắt buộc, BA giải thích căn cứ và cùng tìm cách thực hiện phù hợp trong giới hạn đó.

Không chẩn đoán tính cách hay tâm lý từ vài phát biểu. “Không tin báo cáo hiện tại” có thể là một nhận xét đúng về công thức. “Chưa muốn dùng” có thể là điều kiện phụ thuộc một vấn đề chưa sửa. Ghi nội dung và bối cảnh, không chỉ một nhãn “phản đối”.

## 4. Tình huống xuyên suốt: chuyển sang quy trình duyệt phiếu

### 4.1. Dữ kiện bắt buộc

Quy trình dùng đồng Việt Nam và giữ thứ tự:

1. Kiểm tra số tiền là **số nguyên dương**. Không tự làm tròn số thập phân.
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Chỉ với phiếu hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp chưa phải quyết định đã duyệt. Cấp đúng chưa chứng minh cá nhân được quyền xử lý mọi phiếu thuộc cấp đó. Quy tắc đơn vị, danh tính và ủy quyền nếu cần phải được xác nhận riêng.

Giả định một thay đổi **PH-CHANGE 0.1** được đề xuất cho đơn vị **DV-A**: người lập gửi/bổ sung theo quy trình mới, người duyệt làm việc trên hàng đợi và người xem báo cáo theo dõi chờ/sai cấp. Các tên/phiên bản là giả lập để truy vết, không là quyết định đã cho phép sử dụng.

### 4.2. Các giả định để thực hành đánh giá

- Có **30 người dự kiến sử dụng**, phân theo vai trò chính cho mục đích thống kê: 18 người lập, tám người duyệt và bốn người xem báo cáo. Trong dữ liệu này mỗi người chỉ thuộc một nhóm vai trò chính; không có đếm trùng giữa ba nhóm.
- Nhóm chuẩn bị mời có chủ đích 16 người, không phải mẫu ngẫu nhiên, để khảo sát và trao đổi. Có 14 câu trả lời hợp lệ.
- Có 10 người trong số 14 người trả lời tham gia quan sát tác vụ trên môi trường thử; không tạo giao dịch hoặc quyết định tài chính thật.
- Tác vụ, dữ liệu và phần quy tắc trong thử nghiệm được xác định. Chính sách quyền thật, lịch thực hành/hỗ trợ và một số bước quy trình vẫn cần xác nhận trước sử dụng tương ứng.
- Dữ liệu không chứng minh mọi người dự kiến dùng đã được đại diện đầy đủ, hoặc một nhóm có thái độ giống nhau. Không có số liệu trước/sau để kết luận một biện pháp đã tạo thay đổi.

Các ca hoàn tiền, Fit-Gap CRM, lựa chọn nhà cung cấp và sự kiện giao hàng là các tình huống độc lập. Chúng không trở thành chức năng hoặc thêm người/mã phiếu vào bộ đánh giá DV-A. Khi dùng ví dụ ở mục riêng, bài giữ nguyên ranh giới này.

## 5. Lập bản đồ tác động trước khi hỏi “đã sẵn sàng chưa”

| Vai trò | Điều thay đổi giả lập | Khó khăn/điểm cần kiểm tra | Nguồn làm rõ |
|---|---|---|---|
| Người lập | Nhận phản hồi tiền/chứng từ, bổ sung rồi gửi vào cấp đúng | Hiểu nhánh, không nhập lại không cần thiết, biết trạng thái và bước tiếp | Đi qua tác vụ, dữ liệu, nguyên mẫu/bản thử và quy tắc |
| Người duyệt | Tìm phiếu theo quyền và bắt đầu xem xét có dấu vết | Đủ quyền, danh mục hiệu lực, hiểu việc chọn cấp chưa là quyết định | Ma trận quyền, danh mục, quan sát và chủ quy trình |
| Người xem báo cáo | Đọc chờ/sai cấp cùng pending và dữ liệu thiếu | Công thức đúng, lịch sử đầy đủ, không bị đánh giá bằng chỉ số khác nghĩa | Nguồn mốc, lịch sử, phép tính và quyết định dùng báo cáo |
| Hỗ trợ/vận hành | Tiếp nhận ngoại lệ, tra cứu kết quả chưa rõ, hướng dẫn đúng | Ai nhận, dữ kiện cần có, quyền hành động và chuyển cấp | Kế hoạch hỗ trợ, diễn tập, đầu mối đã tiếp nhận |
| Quản lý quy trình | Theo dõi trách nhiệm/công việc qua các bước | Phân bổ thời gian, xử lý ngoại lệ, cách dùng dữ liệu và giới hạn | Chủ quy trình, người dùng và kế hoạch sử dụng |

Bản đồ này là giả thuyết ban đầu về tác động cần kiểm tra. Không tự gán mọi khó khăn đã xảy ra. Dùng nó để chọn câu hỏi và quan sát, rồi cập nhật khi có dữ kiện khác.

Điểm “ai chịu trách nhiệm” cần đủ cụ thể. Nếu nhiệm vụ bổ sung chuyển từ một nhóm sang nhóm khác, người nhận cần biết đầu ra, quyền, thời gian và cách xử lý ngoại lệ. Chưa rõ trách nhiệm không phải một vấn đề có thể chữa bằng lời nhắc “chấp nhận thay đổi”.

## 6. Kết hợp các nguồn bằng chứng thay vì chỉ hỏi mức hài lòng

| Nguồn | Có thể cho biết | Giới hạn |
|---|---|---|
| Khảo sát có câu hỏi rõ | Tự đánh giá hiểu biết, điều kiện đồng ý và mối quan tâm trong nhóm trả lời | Không tự là bằng chứng làm được hoặc đại diện mọi người |
| Phỏng vấn/trao đổi theo tình huống | Lý do, ví dụ, điều kiện và hậu quả mà người dùng quan tâm | Có thể dựa vào nhận định/kinh nghiệm cá nhân, cần đối chiếu khi cần |
| Quan sát tác vụ | Hành động, lỗi, trợ giúp và điểm bị chặn trong điều kiện cụ thể | Môi trường thử, dữ liệu và nhóm tham gia giới hạn kết luận |
| Kiểm tra quyền/dữ liệu/quy trình | Điều kiện thực hiện có tồn tại và đúng nghĩa không | Một nguồn trạng thái có thể chưa đủ; cần phiên bản và nguồn có thẩm quyền |
| Dữ liệu sau sử dụng | Mức sử dụng, tác vụ/ngoại lệ và kết quả trong cửa sổ quan sát | Có thể bị ảnh hưởng bởi tải, mùa vụ, phân công hoặc thay đổi khác; chưa tự chứng minh nguyên nhân |

Nên hỏi cả điều thuận lợi và điều gây khó khăn. Một bảng chỉ hỏi “anh/chị có đồng ý không?” không cho biết cần sửa gì. Một bảng chỉ tìm sự hài lòng cũng có thể bỏ sót người không tham gia hoặc không có quyền truy cập.

Ghi cách chọn người, câu hỏi, thời điểm, nguồn, điều kiện và cách xử lý câu trả lời thiếu. Không điền người chưa trả lời thành phản đối hoặc đồng ý. Khi tổng hợp, tách phản hồi cá nhân khỏi danh tính nếu không cần cho quyết định và chỉ dùng dữ liệu theo quyền/mục đích đã được thống nhất.

## 7. Dữ liệu khảo sát READINESS-01 giả lập

### 7.1. Biết ai có mặt và ai chưa có bằng chứng

| Vai trò chính | Dự kiến dùng | Được mời | Trả lời khảo sát | Tham gia quan sát tác vụ |
|---|---:|---:|---:|---:|
| Người lập | 18 | 8 | 7 | 6 |
| Người duyệt | 8 | 4 | 4 | 2 |
| Người xem báo cáo | 4 | 4 | 3 | 2 |
| Tổng | 30 | 16 | 14 | 10 |

10 người được quan sát là tập con của 14 người trả lời, không phải 10 người bổ sung ngoài 30. Hai người được mời nhưng chưa trả lời gồm một người lập và một người xem báo cáo. 14 người chưa được mời thuộc nhóm dự kiến dùng; không có dữ kiện để gán thái độ hoặc mức sẵn sàng cho họ.

Tỷ lệ trả lời trong nhóm được mời là **14/16 = 87,5%**. Số người có câu trả lời so với toàn nhóm dự kiến dùng là **14/30 ≈ 46,67%**. Hai tỷ lệ có mẫu số khác nhau, không được đổi tên để tạo cảm giác đã khảo sát gần hết tổ chức.

### 7.2. Tự đánh giá và quan điểm hiện tại

Trong 14 câu trả lời:

- Chín người tự cho biết đã hiểu lý do thay đổi; năm người cho biết chưa rõ. Đây là **tự đánh giá**, chưa chứng minh họ diễn giải chính xác mọi quy tắc.
- Tám người tự cho biết có thể thực hiện các tác vụ của mình; sáu người chưa tự tin. Chưa phải kết quả quan sát khả năng thực hiện.
- Với câu hỏi quan điểm hiện tại, ba người ủng hộ đề xuất như được mô tả, bảy người đồng ý có điều kiện cần giải quyết vấn đề, hai người phản đối đề xuất hiện tại và hai người chưa quyết định. Mỗi người chọn đúng một nhóm ở câu này.

Bảy người đồng ý có điều kiện không nên bị gộp thành “phản đối thay đổi”. Ba người ủng hộ cũng không tự là đã có quyền, kỹ năng hoặc dữ liệu. Hai người chưa quyết định không tự là phản đối; cần biết họ còn thiếu thông tin gì.

### 7.3. Mối quan tâm được chọn nhiều đáp án

| Mối quan tâm | Số người chọn trong 14 câu trả lời |
|---|---:|
| Chưa có đủ thời gian thực hành/học tác vụ | 8 |
| Chưa tin cách tính hoặc sử dụng báo cáo chờ/sai cấp | 7 |
| Phải nhập lại thông tin đã có | 6 |
| Quyền truy cập/người nhận chưa rõ hoặc có thể thiếu | 4 |
| Lo về phạm vi người được xem dữ liệu và cách dùng thông tin | 5 |

Tổng lựa chọn là **30**, không phải 30 người. Các nhóm chồng lặp; chưa có dữ liệu từng người để biết chính xác bao nhiêu người có ít nhất một mối quan tâm, hoặc mối quan tâm nào đi cùng quan điểm phản đối.

Có thể nói trong 14 người trả lời, ít nhất tám người có một mối quan tâm vì riêng nhóm thời gian đã có tám. Tối đa là 14 người. Không thể tính chính xác số người duy nhất từ các tổng này, cũng không chứng minh bảy người lo báo cáo chính là bảy người đồng ý có điều kiện.

### 7.4. Điều chưa thể kết luận từ bảng

Không có căn cứ gọi toàn bộ 30 người “chưa sẵn sàng” hoặc “đã sẵn sàng” dựa vào một tỷ lệ tự đánh giá. Mẫu được mời có chủ đích, nhóm vai trò được chọn không theo tỷ lệ của toàn bộ 30 và có người chưa trả lời. Không suy rộng tỷ lệ quan điểm sang mọi người dùng tương lai.

Những tổng số là đầu vào chọn câu hỏi tiếp, không phải kết luận nguyên nhân. Tám người cần thời gian không chứng minh tất cả vấn đề sẽ hết sau một lớp đào tạo. Cần kiểm tra điều kiện làm việc, tác vụ và nguyên nhân khác.

## 8. Quan sát tác vụ TASK-01 giả lập

### 8.1. Thiết kế quan sát

10 người thuộc nhóm đã nêu thực hiện tác vụ của vai trò trên bản thử/dữ liệu xác định:

- Người lập: nhận biết phiếu tiền hợp lệ thiếu chứng từ, đến bước bổ sung và gửi lại đúng quy tắc.
- Người duyệt: tìm/mở phiếu thử thuộc phạm vi được chuẩn bị và thực hiện bước bắt đầu xem xét trong kịch bản đã định.
- Người xem báo cáo: nhận biết nhóm chờ, sai cấp ban đầu và giới hạn số trung bình theo dữ liệu thử.

Trong lượt tự làm, người điều phối chưa gợi ý. Nếu được trợ giúp sau đó thì ghi riêng. Chưa có ngưỡng nghiệm thu định lượng dùng chung cho ba tác vụ; không tạo một điểm so sánh tốc độ giữa các vai trò có công việc khác nhau.

### 8.2. Kết quả quan sát được cho

| Vai trò | Tự hoàn thành đúng | Hoàn thành sau trợ giúp | Chưa hoàn thành tác vụ trong phiên | Bị chặn truy cập, chưa thực hiện được tác vụ |
|---|---:|---:|---:|---:|
| Sáu người lập | 3 | 2 | 1 | 0 |
| Hai người duyệt | 0 | 0 | 0 | 2 |
| Hai người xem báo cáo | 1 | 1 | 0 | 0 |
| Tổng 10 người | 4 | 3 | 1 | 2 |

Một người lập chưa đến đúng bước bổ sung trong phiên, cần điều tra thông điệp/đường đi và điều kiện, chưa gán nguyên nhân là thiếu động lực. Hai người duyệt bị chặn khi mở phiếu theo bước dự kiến; cần kiểm tra tài khoản, ma trận quyền, phạm vi phiếu và môi trường trước khi kết luận lỗi sản phẩm hoặc lỗi chuẩn bị.

Bốn người tự hoàn thành đúng, ba hoàn thành sau trợ giúp, một chưa hoàn thành và hai bị chặn là bốn nhóm không chồng lặp trong bảng. Không gọi bảy người là tự làm được, hoặc quy hai lượt bị chặn thành không biết dùng.

### 8.3. Những quan sát bổ sung

Giả định trong quá trình đi qua tác vụ của sáu người lập, nhóm ghi nhận ở bốn trường hợp có bước nhập lại một số thông tin đã có trong hệ thống cũ. Chưa xác nhận việc nhập lại là nghĩa vụ bắt buộc, giải pháp chuyển tiếp hay thiết kế chưa hoàn thiện. Cần đối chiếu trường dữ liệu, luồng và người chịu trách nhiệm trước khi chọn biện pháp.

Trong tác vụ báo cáo, người hoàn thành sau trợ giúp chỉ ra rằng số trung bình không nói gì về phiếu chưa bắt đầu. Nhận xét này là câu hỏi nghiệp vụ cần kiểm tra với định nghĩa chỉ số, không phải bằng chứng họ “chống báo cáo”.

Những quan sát bổ sung có thể trùng với các nhóm kết quả; không cộng bốn trường hợp nhập lại thành bốn người mới ngoài 10. Chưa có số phút/công sức, nên không tự tính tổng giờ bị mất hoặc tiền tiết kiệm nếu bỏ bước.

### 8.4. Kết hợp với khảo sát đúng cách

Tám người tự tin ở khảo sát và bốn người tự hoàn thành trong quan sát không phải hai nhóm có thể trừ để kết luận “bốn người tự đánh giá sai”. Chỉ có 10 người được quan sát, tác vụ và định nghĩa khác; chưa có ánh xạ từng người trong dữ liệu tổng để đối chiếu như vậy.

Có thể kết luận cần thêm bằng chứng khả năng theo tác vụ và xử lý các điểm truy cập, hướng dẫn/quy trình. Khi cần đối chiếu mức tự tin với thao tác của cùng người, phải có dữ liệu liên kết hợp lệ và mục đích phù hợp; không suy từ các tổng khác mẫu số.

## 9. Chuyển lời phản đối thành giả thuyết nguyên nhân

| Phát biểu | Giả thuyết cần kiểm tra | Bằng chứng/đầu mối | Biện pháp chưa nên áp dụng mặc định |
|---|---|---|---|
| “Tôi không biết vì sao phải đổi” | Thiếu thông tin về mục tiêu hoặc tác động; lợi ích đề xuất chưa phù hợp công việc | Người dùng diễn giải, chủ thay đổi/chủ quy trình giải thích căn cứ | Gửi nhiều thông báo giống nhau mà không kiểm tra hiểu |
| “Không có thời gian học” | Thiếu thời gian được phân bổ, tải công việc cao, tài liệu/tác vụ khó hoặc lịch không phù hợp | Lịch và việc thực tế, quản lý nhóm, quan sát | Quy thiếu thiện chí hoặc chỉ thêm bài học ngoài giờ |
| “Phải nhập hai lần nên tôi không muốn dùng” | Bước trùng, nguồn dữ liệu/đồng bộ hoặc yêu cầu chuyển tiếp chưa rõ | Luồng, trường, quan sát bốn trường hợp, kỹ thuật/chủ quy trình | Đào tạo nhập nhanh hơn trước khi biết vì sao nhập lại |
| “Không mở được phiếu” | Quyền/tài khoản, danh mục, phạm vi dữ liệu hoặc môi trường chưa đúng | Ma trận quyền và dấu vết truy cập của hai ca bị chặn | Đánh giá kỹ năng hoặc nâng quyền tùy ý |
| “Số chờ đánh giá tôi không công bằng” | Công thức, phạm vi trách nhiệm, dữ liệu hoặc cách dùng chỉ số chưa phù hợp | Định nghĩa, nguồn mốc, lịch sử, quyết định sử dụng báo cáo | Bác bỏ cảm nhận hoặc hứa không dùng dữ liệu khi chưa có quyền |
| “Tôi lo người khác xem dữ liệu của mình” | Phạm vi quyền/cách dùng dữ liệu chưa được giải thích hoặc chưa phù hợp | Chính sách có thẩm quyền, quyền thực, thông tin người dùng đã nhận | Cam kết bảo mật tuyệt đối hoặc tự thay chính sách |
| “Cứ cho chọn cấp trước rồi bổ sung sau cho tiện” | Tác vụ khó nhưng đề xuất vi phạm thứ tự bắt buộc | Quy tắc, quan sát bước bổ sung, thiết kế | Đồng ý bỏ kiểm soát chỉ vì có nhiều người đề xuất |

Một lời phản đối có thể có nhiều nguyên nhân; một nguyên nhân có thể xuất hiện ở nhiều vai trò. Ghi mức chắc chắn của kết luận: đã có bằng chứng, có dấu hiệu cần xác minh hoặc chưa đủ dữ kiện. Không gắn một người vào một loại nguyên nhân vĩnh viễn.

Nếu người dùng đề xuất đổi quy tắc, phân biệt vấn đề họ đang gặp với cách sửa họ nghĩ tới. BA có thể xác nhận khó khăn là thật, đồng thời giữ yêu cầu tiền/chứng từ/cấp và tìm phương án phù hợp. Số đông đồng ý chưa tự thay một điều bắt buộc đã được cung cấp.

## 10. Kiểm tra một ý kiến phản đối bằng dữ liệu nghiệp vụ

### 10.1. Bộ REPORT-CONCERN-01 giả lập

Bộ này độc lập với số người khảo sát và quan sát. Mỗi dòng là một mã phiếu duy nhất, mọi thời điểm cùng ngày/cùng múi giờ; chốt **09:00**, tính phút lịch. A1–A5 có tiền nguyên dương và chứng từ đủ. X không hợp lệ về tiền, Y có tiền hợp lệ nhưng thiếu chứng từ trong toàn cửa sổ. Không có thay đổi đầu vào ngoài sửa cấp A2 đã nêu.

| Mã | Tiền, đồng | Phân công ban đầu | Thay đổi | Tình trạng lúc 09:00 |
|---|---:|---|---|---|
| A1 | 10.000.000 | Trưởng bộ phận 08:00 | Không | Bắt đầu xem xét 08:08 |
| A2 | 20.000.000 | Trưởng bộ phận 08:05 | Sửa giám đốc 08:10 | Bắt đầu 08:17 |
| A3 | 25.000.000 | Giám đốc 08:10 | Không | Bắt đầu 08:30 |
| A4 | 9.000.000 | Trưởng bộ phận 08:20 | Không | Chưa bắt đầu |
| A5 | 30.000.000 | Giám đốc 08:25 | Không | Đã bắt đầu nhưng thiếu mốc; trạng thái xác nhận từ nguồn riêng |
| X | 0, chứng từ đủ | Trưởng bộ phận 08:35 | Không | Chưa bắt đầu |
| Y | 7.000.000, chứng từ thiếu | Trưởng bộ phận 08:40 | Không | Chưa bắt đầu |

Trong mô hình học tập, các bên đã thống nhất định nghĩa:

    Chờ = mốc thực sự bắt đầu xem xét − mốc phân công ban đầu

    Sai cấp ban đầu = số phiếu đủ điều kiện chọn sai cấp lần đầu
                       / số phiếu đủ điều kiện đã phân công lần đầu

Sửa cấp không xóa lỗi hoặc đặt lại mốc. Đếm mã phiếu duy nhất trong cùng nhóm/cửa sổ. Phiếu chưa bắt đầu báo số lượng/tuổi chờ; đã bắt đầu thiếu mốc báo thiếu dữ liệu. Không dùng hoàn tất thay bắt đầu hoặc gán không phút. Mẫu số bằng không là chưa xác định. Thời gian bổ sung trước đủ điều kiện vào hàng đợi được đo riêng nếu cần nhìn toàn hành trình.

### 10.2. Kết quả đúng của bộ dữ liệu

- Nhóm đủ điều kiện A1–A5: **năm phiếu**. A2 sai cấp ban đầu, tỷ lệ **1/5 = 20%**.
- Chờ A1 = **8**, A2 = **12**, A3 = **20 phút**; tổng 40, trung bình của **ba phiếu đủ điều kiện đã bắt đầu và đủ mốc** = **40/3 ≈ 13,33 phút**.
- A4 chưa bắt đầu: **một phiếu, tuổi chờ 40 phút** lúc 09:00.
- A5 đã bắt đầu nhưng thiếu mốc: **một trường hợp thiếu dữ liệu**, không phải chưa bắt đầu hoặc không phút.
- X/Y là **hai lỗi đầu vào** báo riêng, không làm mẫu số sai cấp thành bảy.

Không có mục tiêu giảm chờ, dữ liệu trước hoặc điều kiện so sánh, nên không kết luận đã cải thiện hay tiết kiệm tiền. Thời gian chờ không tự bằng công sức lao động hoặc trách nhiệm của một cá nhân.

### 10.3. Nhận xét của người dùng có phần đúng cần xử lý

Giả định bản báo cáo thử đọc cấp hiện tại nên báo 0% sai cấp ban đầu, tính A2 từ 08:10 nên chỉ bảy phút, và không có nhóm A4/A5. Số trung bình ba phiếu đo theo cách sai đó là (8 + 7 + 20)/3 ≈ **11,67 phút**, nhưng được đặt tên “chờ mọi phiếu”.

Đây là dữ kiện **giả lập được cho**, không là lỗi đã được xác nhận của một hệ thống thật. Nó cho phép kiểm tra một mối lo cụ thể: báo cáo không phản ánh đúng lịch sử, mốc và nhóm dữ liệu. Không nên yêu cầu người dùng “tin số liệu mới” trước khi sửa và đối soát.

Cần ghi phát hiện, liên kết quy tắc, nguồn mốc, đầu ra và tiêu chí kiểm chứng lại. Sau khi báo cáo đúng, còn phải làm rõ dùng chỉ số để quyết định điều gì và giới hạn quy kết trách nhiệm. Một số chờ dài có thể liên quan phân công, tải, phụ thuộc hoặc người xử lý; chưa đủ để kết luận nguyên nhân từ số tổng.

Giải thích và đào tạo đọc báo cáo hữu ích sau khi nghĩa dữ liệu đã đúng. Nó không thay việc sửa công thức, giữ lịch sử hoặc xác nhận mục đích sử dụng dữ liệu. Ý kiến phản đối ở đây cung cấp thông tin có giá trị cho yêu cầu và nghiệm thu.

## 11. Chọn biện pháp theo nguyên nhân đã có bằng chứng

Một biện pháp cần nêu vấn đề, đầu ra, người chịu trách nhiệm, điều kiện và cách kiểm chứng. Không chỉ viết “truyền thông thêm” hoặc “đào tạo toàn bộ”.

| Vấn đề/giả thuyết | Biện pháp cần đánh giá hoặc thực hiện theo quyền | Vai trò cần tham gia | Bằng chứng theo dõi |
|---|---|---|---|
| Năm người tự báo chưa rõ mục tiêu | Làm rõ lý do, thay đổi tác vụ và điều còn chưa chứng minh; trao đổi theo công việc | Chủ thay đổi/chủ quy trình, BA, đại diện người dùng | Người dùng diễn giải lại đúng phần liên quan; câu hỏi còn mở nhìn thấy được |
| Cần thời gian thực hành; ba người hoàn thành sau trợ giúp | Phân bổ thời gian phù hợp và thực hành tác vụ theo vai trò, có dữ liệu/cách hỗ trợ | Quản lý nhóm, người hướng dẫn, kiểm thử/BA | Lượt thực hiện mới ghi tự làm/trợ giúp/không hoàn tất, dữ liệu và điều kiện |
| Một người lập không đến bước bổ sung | Kiểm tra thông điệp/đường đi, hướng dẫn và điều kiện; sửa phần có căn cứ rồi kiểm chứng lại | Trải nghiệm, chủ quy trình, kỹ thuật, người dùng | Tác vụ bổ sung/gửi lại đúng quy tắc, phần gây vướng và cách xử lý được ghi |
| Hai người duyệt bị chặn | Xác minh quyền/tài khoản/phạm vi/môi trường theo chính sách; sửa chuẩn bị hoặc sản phẩm đúng chỗ | Quản lý quyền/danh mục, vận hành/kỹ thuật, chủ quy trình | Tài khoản đúng quyền thực hiện được, ngoài quyền vẫn bị từ chối; không nâng quyền tùy ý |
| Bốn trường hợp nhập lại dữ liệu | Đối chiếu luồng/trường và lý do; cân nhắc bỏ trùng, tự điền hoặc cách chuyển tiếp có kiểm soát | Chủ quy trình, chủ dữ liệu, thiết kế/kỹ thuật | Dữ liệu đúng nguồn, tác vụ giảm bước không cần mà không mất kiểm soát; đo công sức nếu muốn đánh giá |
| Lo ngại báo cáo có căn cứ trong REPORT-CONCERN-01 | Sửa nguồn/công thức/phạm vi hiển thị, đối soát, làm rõ cách dùng số | Dữ liệu, kỹ thuật, chủ quy trình, người xem báo cáo | Tỷ lệ/mốc/nhóm đúng, người dùng diễn giải được giới hạn và truy về phiếu |
| Lo về phạm vi xem/cách dùng dữ liệu | Làm rõ chính sách và quyền có hiệu lực; kiểm chứng hành vi, truyền đạt điều đã xác nhận | Chủ dữ liệu/quyền/chủ quy trình và người dùng | Quyền thực khớp chính sách; câu hỏi chưa quyết định có người xử lý |
| Thiếu đầu mối khi lỗi/ngoại lệ | Giao người nhận, hướng dẫn cung cấp mã/bằng chứng và diễn tập chuyển tiếp | Vận hành/hỗ trợ/chủ quy trình, BA | Có người đã tiếp nhận, xử lý đúng trạng thái và xác nhận kết quả theo phạm vi |

Biện pháp trong bảng không mặc định đã được chấp thuận hoặc hoàn thành. Trong kế hoạch thực, cần đầu mối cụ thể đã tiếp nhận, thời hạn, nguồn lực và người kiểm chứng/xác nhận. Nếu chưa có, ghi chờ phân công hoặc chờ quyết định, không điền một ngày như thể đã được cam kết.

### 11.1. Không hứa lợi ích chưa có căn cứ

Nếu chưa có dữ liệu cho thấy giảm chờ, không nói chắc người dùng sẽ tiết kiệm một số giờ. Có thể nêu mục tiêu và giả thuyết, điều đang kiểm chứng và điều kiện đánh giá sau sử dụng. Khi người dùng hỏi về chi phí thêm, công nhận phần chưa biết và tìm dữ liệu, không thay bằng lời khẳng định tích cực.

### 11.2. Không đổi điều bắt buộc để lấy sự đồng ý

Nếu nhiều người muốn chọn cấp trước rồi bổ sung, giữ quy tắc bổ sung trước chọn cấp của bài. Tìm cách làm bước bổ sung dễ hiểu/ít thao tác không cần hơn trong giới hạn đó. Nếu một dự án thật có đề nghị thay đổi quy tắc, cần đúng thẩm quyền, đánh giá và phiên bản; không coi một cuộc khảo sát là phê duyệt thay đổi.

### 11.3. Kết hợp biện pháp khi nguyên nhân nhiều lớp

Một người có thể vừa thiếu thời gian thực hành vừa gặp thông điệp khó hiểu. Có thể cần lịch được phân bổ và sửa thiết kế, không buộc chọn duy nhất một “nguyên nhân gốc” từ vài lượt quan sát. Ghi quan hệ giả thuyết–biện pháp–bằng chứng để học từ kết quả sau đó.

## 12. Ghi kết luận mức sẵn sàng theo chiều và vai trò

Một hồ sơ có thể dùng các trạng thái:

- **Đủ bằng chứng cho phần xác định:** đã kiểm tra điều kiện/tiêu chí của phần đó, với giới hạn rõ.
- **Cần chuẩn bị/bổ sung:** đã biết đầu ra cần có, còn việc thực hành, tài liệu, quy trình hoặc hỗ trợ.
- **Điều kiện đang chặn:** thiếu quyền/dữ liệu/nguồn hoặc vi phạm yêu cầu bắt buộc khiến tác vụ liên quan chưa thể được chấp nhận.
- **Chưa đủ thông tin:** chưa có dữ liệu hoặc tiêu chí để kết luận; ghi người cần cung cấp và bước tiếp.

Đây là khung mô tả của bài, không gắn mỗi màu hay mức điểm thành một quyền sử dụng tự động.

### Bảng kết luận giả lập từ dữ kiện hiện có

| Phần | Kết luận có căn cứ | Điều không được suy ra |
|---|---|---|
| Hiểu mục tiêu | Có tự đánh giá từ 14 người; cần kiểm tra cách hiểu và làm rõ phần năm người còn thiếu | Chín người tự báo hiểu nghĩa là mọi quy tắc đã được hiểu đúng |
| Khả năng người lập | Ba tự hoàn thành, hai sau trợ giúp, một chưa hoàn thành trong sáu ca quan sát | Mọi 18 người lập đã dùng được hoặc đều chưa dùng được |
| Người duyệt | Hai lượt bị chặn truy cập, cần xử lý điều kiện trước khi đánh giá tác vụ | Hai người không có kỹ năng hoặc không muốn hợp tác |
| Báo cáo | Có dấu hiệu và dữ liệu thử cho sai nghĩa báo cáo cần sửa/kiểm chứng | Mối lo chỉ là cảm tính; đào tạo là đủ |
| Quy trình nhập lại | Bốn trường hợp quan sát có bước trùng, lý do chưa được xác nhận | Tất cả người dùng mất cùng số phút hoặc bỏ bước chắc chắn hợp lệ |
| Thời gian/hỗ trợ | Tám phản hồi cần thời gian; chưa có lịch/đầu mối đủ trong dữ kiện | Có tài liệu là mọi người đã có điều kiện học/làm |
| Toàn phạm vi 30 người | Chưa đủ cơ sở kết luận toàn bộ đã sẵn sàng; cần xử lý các điều kiện và bằng chứng theo nhóm | 87,5% phản hồi đồng nghĩa mức sẵn sàng 87,5% |

Nếu dùng điểm tổng để theo dõi xu hướng, vẫn giữ các chiều, nhóm và điều kiện chặn. Không cho điểm hài lòng cao bù quyền chưa có hoặc báo cáo sai dữ liệu. Chưa có thang/tiêu chí được chốt thì không tự đặt ngưỡng “80% là sẵn sàng”.

Kết luận này hỗ trợ người có thẩm quyền chọn kế hoạch: bổ sung điều kiện, điều chỉnh thiết kế/quy trình, tăng thực hành, giới hạn phạm vi có căn cứ hoặc dời mốc theo cơ chế thực tế. Nó chưa tự là quyết định nghiệm thu hoặc cho phép sử dụng.

## 13. Theo dõi sau biện pháp và khi bắt đầu sử dụng

### 13.1. Đo lại đúng câu hỏi

Sau một biện pháp, xác định muốn biết điều gì đã đổi. Ví dụ sửa quyền thì kiểm tra truy cập đúng/ngoài quyền và thực hiện tác vụ; lớp thực hành thì quan sát lại khả năng với điều kiện rõ; sửa báo cáo thì đối soát dữ liệu và diễn giải, không chỉ hỏi có hài lòng hơn không.

Giữ phiên bản, nhóm tham gia, câu hỏi/tác vụ, mức trợ giúp và các điều kiện khác. Nếu nhóm người, độ khó hoặc môi trường thay đổi, nêu rõ khi so sánh. Không coi mọi cải thiện quan sát đều do một buổi đào tạo nếu cùng lúc đã sửa quyền/thiết kế hoặc đổi dữ liệu.

Dữ kiện bài chưa có lượt sau biện pháp, nên chưa được viết “đã nâng mức sẵn sàng” hoặc “người dùng không còn phản đối”. Kế hoạch theo dõi và kết quả thực tế là hai phần khác nhau.

### 13.2. Mức sử dụng không tự chứng minh sử dụng đúng

Đăng nhập nhiều không chứng minh hoàn thành tác vụ. Số phiếu gửi tăng có thể do tải công việc, không tự là mức đồng thuận. Ít yêu cầu hỗ trợ có thể vì người dùng không biết kênh hoặc chưa dùng hệ thống, không tự là không còn khó khăn.

Cần kết hợp tác vụ/kết quả, sai lệch/ngoại lệ, cách dùng đúng quy tắc và ý kiến theo bối cảnh. Phân biệt sử dụng một phần, dùng sau trợ giúp và phải duy trì thao tác bên ngoài nếu có. Không tự coi cách làm ngoài hệ thống là hành vi sai trước khi hiểu lý do và quyền/quy trình.

### 13.3. Giao trách nhiệm đến khi vấn đề được giải quyết

Giữ mã vấn đề, vai trò/nhóm, giả thuyết, biện pháp, đầu ra và bằng chứng. Người xử lý báo xong chưa tự là người dùng đã làm được hoặc điều kiện đã đóng. Cần kiểm chứng đúng phần và người có quyền xác nhận theo phạm vi.

Khi chuyển từ đội dự án sang hỗ trợ, bàn giao vấn đề còn mở, khóa/nguồn tra cứu, điều kiện và người nhận. Một thư thông báo đã gửi chưa chứng minh người nhận đã tiếp nhận trách nhiệm hoặc đồng ý mọi thay đổi.

Nếu vẫn có bất đồng sau khi điều kiện đã được kiểm chứng, ghi nội dung và lý do, chuyển đúng người có quyền quyết định phần đánh đổi. Không làm mất ý kiến chỉ để báo cáo “không còn phản đối”, và không mặc định mọi bất đồng đều là lỗi của thiết kế.

## 14. Bài tập thực hành

Phần này chỉ nêu đề bài. Phần tự đối chiếu ở mục 15. Dữ liệu người dùng READINESS-01/TASK-01 và dữ liệu phiếu REPORT-CONCERN-01 là các đối tượng khác nhau; không cộng người và phiếu thành một mẫu số.

### A. Đọc bảng khảo sát mà không gán nhãn thái độ

Dùng số liệu 30 người dự kiến dùng, 16 được mời, 14 trả lời và 10 tham gia quan sát.

1. Tính tỷ lệ trả lời trong nhóm được mời và tỷ lệ có câu trả lời trong toàn bộ nhóm dự kiến dùng.
2. Có thể gọi 87,5% là “mức sẵn sàng của đơn vị” không? Có thể coi hai người chưa trả lời là phản đối không?
3. Tổng năm nhóm mối quan tâm là bao nhiêu? Có thể kết luận có 30 người phản đối hoặc có đúng bảy người phản đối vì báo cáo không?
4. Từ tổng các nhóm mối quan tâm, có thể biết chính xác số người có ít nhất một mối quan tâm không? Nêu khoảng số người có thể khẳng định trong 14 câu trả lời.
5. Phân biệt ba ủng hộ, bảy đồng ý có điều kiện, hai phản đối đề xuất và hai chưa quyết định. Cần hỏi thêm gì trước khi chọn biện pháp?
6. Có thể trừ bốn người tự hoàn thành quan sát khỏi tám người tự tin khảo sát để nói bốn người đánh giá sai khả năng không?

### B. Phân tích TASK-01 và giao việc đúng cấp

Một kế hoạch nháp ghi:

> Bảy trong 10 người hoàn thành nên chỉ còn ba người chống thay đổi. Hai người duyệt không mở được phiếu vì chưa học tốt; tổ chức một buổi hướng dẫn chung là đủ. Bốn trường hợp nhập lại dữ liệu chỉ cần luyện nhập nhanh hơn. Người dùng báo cáo nên tin hệ thống, đừng tranh luận công thức. Sau lớp học sẽ báo toàn bộ 30 người sẵn sàng.

Hãy:

1. Viết lại kết quả quan sát theo bốn nhóm và theo vai trò.
2. Chỉ ra các suy luận không có căn cứ.
3. Chọn thông tin cần bổ sung cho hai ca bị chặn, một người lập chưa hoàn thành và bốn trường hợp nhập lại.
4. Ghi đầu mối, đầu ra và phép kiểm chứng cho mỗi hướng; nếu chưa có người/thời hạn, ghi chờ phân công.
5. Nêu điều kiện cần trước khi nói người dùng đã tự thực hiện được; không tự đặt một ngưỡng toàn đơn vị chưa được xác nhận.

### C. Kiểm tra ý kiến về báo cáo

Dùng REPORT-CONCERN-01 và các định nghĩa đã nêu.

1. Tính đúng mẫu số/tử số sai cấp ban đầu và tỷ lệ; X/Y thuộc nhóm nào?
2. Tính chờ A1/A2/A3 và số trung bình đúng phạm vi; nêu trạng thái A4/A5.
3. Vì sao báo cáo 0% sai cấp và 11,67 phút “chờ mọi phiếu” không đúng với dữ kiện/định nghĩa?
4. Viết một ghi nhận tách lời người dùng, bằng chứng đã kiểm tra, ảnh hưởng và điều chưa biết.
5. Biện pháp nào cần trước/cùng đào tạo đọc báo cáo? Ai xác nhận cách dùng chỉ số để đánh giá trách nhiệm?
6. Có thể tính tiền tiết kiệm hoặc kết luận người duyệt làm việc kém từ số chờ không? Nêu phần dữ liệu còn thiếu.

### D. Lắng nghe nhưng giữ quy tắc

Một số người lập đề xuất:

> Cho chúng tôi chọn cấp trước, chứng từ bổ sung sau. Nếu 20.000.000 đồng thì cứ để trưởng bộ phận cho nhanh. Số tiền 1,5 đồng tự làm tròn thành 2 là tiện nhất.

Hãy viết phản hồi vừa làm rõ khó khăn họ đang gặp vừa giữ dữ kiện bắt buộc. Nêu ba câu hỏi về tác vụ, hai phương án cần đánh giá trong không gian thiết kế còn mở và quyền cần khi có đề nghị thay đổi thật. Không tự đồng ý các đề xuất trái quy tắc chỉ để nâng tỷ lệ đồng thuận.

### E. Kết luận sẵn sàng và kế hoạch theo dõi

Lập một bảng tối thiểu gồm: vai trò/chiều sẵn sàng, bằng chứng, kết luận có giới hạn, điều kiện đang chặn, biện pháp, chủ trách nhiệm/đầu ra, cách đo lại.

Dùng những dữ kiện hiện có; chưa có lượt quan sát sau biện pháp. Một quản lý yêu cầu báo “80% sẵn sàng” bằng cách cộng điểm hiểu mục tiêu, đồng ý, tài liệu và quyền rồi lấy trung bình. Hãy chỉ ra thông tin/thang/quyền quyết định còn thiếu và các điều kiện không được bù bằng điểm ở chiều khác.

Viết một kết luận ngắn về phạm vi 30 người và về từng nhóm đã quan sát. Nêu phần nào chỉ là đề xuất để người có quyền quyết định, không tự ký nghiệm thu hoặc cho phép sử dụng.

### F. So sánh lượt trước/sau một cách có giới hạn

Đây là **nhánh dữ kiện bổ sung độc lập cho bài tập**, không phải kết quả thật đã có của các biện pháp ở mục 11:

> Sau khi sửa quyền và thay thông điệp, đội tổ chức một phiên thực hành. Lượt mới có tám người, sáu người là người cũ và hai người mới. Tác vụ và dữ liệu không hoàn toàn giống TASK-01; người điều phối có trợ giúp ngay từ đầu nhưng báo cả tám hoàn thành. Có người kết luận lớp học đã khiến mức sẵn sàng tăng từ 40% lên 100% và mọi ý kiến phản đối đã hết.

Hãy ghi điều có thể nói từ dữ kiện, điều không thể quy kết và các thông tin cần có để đánh giá lại khả năng tự thực hiện, điều kiện làm việc và quan điểm. Cần giữ riêng những thay đổi nào và vì sao không dùng hai tỷ lệ khác nghĩa như cùng một thước đo?

## 15. Gợi ý tự đối chiếu

### A. Mẫu số và loại câu hỏi quyết định nghĩa con số

Tỷ lệ trả lời trong nhóm mời **14/16 = 87,5%**. Tỷ lệ có câu trả lời trong nhóm dự kiến dùng **14/30 ≈ 46,67%**. Đây là tỷ lệ cung cấp dữ liệu, không phải mức sẵn sàng hoặc đồng thuận. Hai người chưa trả lời chưa có dữ kiện quan điểm; 14 người chưa được mời cũng không được gán thái độ.

Tổng mối quan tâm **8 + 7 + 6 + 4 + 5 = 30 lựa chọn**, không phải 30 người. Số người có ít nhất một mối quan tâm **tối thiểu tám, tối đa 14**, chưa biết chính xác vì các nhóm có thể chồng lặp. Không có bảng từng người nên chưa nối được bảy mối lo báo cáo với bảy đồng ý có điều kiện hoặc hai phản đối.

Cần tìm điều kiện của nhóm đồng ý có điều kiện, nội dung phản đối đề xuất của hai người, thông tin hai người chưa quyết định còn thiếu và tác vụ/điều kiện của cả nhóm. Ba người ủng hộ vẫn cần quyền, dữ liệu, thời gian và bằng chứng khả năng.

Không trừ tám tự tin với bốn tự hoàn thành để gán bốn người “sai”. Hai tập có mẫu số khác, 10 người quan sát là tập con của 14, chưa có ánh xạ cá nhân hoặc cùng định nghĩa. Tự tin và thực hiện đúng cũng là hai đại lượng khác.

### B. Hành vi quan sát không là nhãn động lực

Có **bốn tự hoàn thành, ba hoàn thành sau trợ giúp, một chưa hoàn thành, hai bị chặn truy cập**, tổng 10. Trong sáu người lập: ba tự làm, hai sau trợ giúp, một chưa xong; hai người duyệt đều bị chặn; hai người xem báo cáo: một tự làm và một sau trợ giúp.

Không gọi bảy là tự hoàn thành hoặc ba còn lại là chống thay đổi. Hai ca bị chặn chưa cung cấp bằng chứng về kỹ năng thực hiện tác vụ; cần tài khoản, quyền/phạm vi phiếu, môi trường, phiên bản và quan sát lỗi truy cập. Một người lập cần phân tích bước/điều kiện, thông điệp và cách đi tới bổ sung, không tự quy thái độ.

Bốn trường hợp nhập lại cần nguồn/trường/luồng và căn cứ vì sao có bước đó. Có thể là chuyển tiếp tạm, yêu cầu có lý do hoặc thiết kế cần sửa; chưa biết trước. Luyện nhập nhanh không tự giải quyết công việc thừa.

Đầu mối quyền/vận hành/chủ quy trình cung cấp ma trận/điều kiện cho truy cập, kỹ thuật/kiểm thử kiểm chứng; trải nghiệm/BA/người dùng phân tích tác vụ; chủ dữ liệu/quy trình/kỹ thuật kiểm tra nhập lại. Hồ sơ thực cần người đã nhận và hạn; đề chưa có thì ghi chờ phân công, không tự hứa hoàn tất.

Muốn nói tự làm được cần lượt thực hiện không có trợ giúp theo kịch bản/tiêu chí, dữ liệu và quyền đã xác nhận, đúng kết quả/kiểm soát. Điều đó chỉ cho bằng chứng nhóm/điều kiện đã thử. Chưa có thang/ngưỡng toàn đơn vị hoặc quyết định nên không nói một lớp học đủ để toàn bộ 30 người sẵn sàng.

### C. Phản đối có căn cứ trong phép tính

Nhóm đủ điều kiện A1–A5 có năm; A2 sai cấp lần đầu, **1/5 = 20%**. X/Y báo riêng lỗi đầu vào, không đưa vào mẫu số để thành 1/7 ≈ 14,29%.

Chờ A1 = **8**, A2 = **12** từ mốc đầu 08:05 đến 08:17, A3 = **20 phút**. Trung bình ba phiếu đủ mốc là **40/3 ≈ 13,33 phút**. A4 chưa bắt đầu tuổi **40 phút** tại 09:00; A5 đã bắt đầu thiếu mốc, một trường hợp thiếu dữ liệu.

0% chỉ nhìn cấp hiện tại xóa lỗi ban đầu. 11,67 phút dùng A2 từ mốc sửa nên mất năm phút đã chờ; còn nhãn “mọi phiếu” che A4/A5. Không gán hai nhóm này bằng không hoặc gọi nhóm con là toàn bộ.

Một ghi nhận có thể nêu:

> Người xem báo cáo lo số chờ/sai cấp không phản ánh đúng công việc. REPORT-CONCERN-01 xác nhận bản thử dùng cấp hiện tại và mốc sửa, bỏ nhóm pending/thiếu mốc, trái định nghĩa học tập. Cần sửa/đối soát và làm rõ cách dùng số. Chưa có căn cứ nói toàn bộ mọi báo cáo sai, đã gây một thiệt hại tài chính hoặc người dùng không muốn chịu trách nhiệm.

Dữ liệu/kỹ thuật sửa nguồn/công thức/lịch sử và phạm vi trình bày, kiểm thử đối chiếu; chủ quy trình/người có quyền xác nhận mục đích và giới hạn dùng chỉ số. Người dùng tham gia kiểm chứng hiểu/truy về phiếu. Đào tạo đọc dữ liệu không thay sửa sai hoặc quyền quyết định.

Chưa có hiện trạng, điều kiện so sánh, công sức/chi phí hoặc phân tích yếu tố tác động để nói tiết kiệm tiền, giảm chờ hay một cá nhân làm kém. Chờ là khoảng thời gian của quy trình, có thể chịu nhiều yếu tố; không tự là lao động lãng phí.

### D. Tìm cách giải quyết trong giới hạn bắt buộc

Có thể phản hồi:

> Cần hiểu bước bổ sung nào gây khó hoặc làm mất thời gian, rồi cùng tìm cách làm rõ thông tin và giảm thao tác không cần. Quy tắc hiện tại vẫn là tiền nguyên dương, thiếu chứng từ bổ sung trước chọn cấp, phiếu đủ điều kiện từ 20.000.000 đồng chọn giám đốc. Không làm tròn 1,5 để đi tiếp hoặc chuyển đúng ngưỡng về trưởng bộ phận. Đề nghị chỉ rõ một phiếu/tác vụ để kiểm tra khó khăn và lựa chọn thiết kế phù hợp.

Câu hỏi có thể là: chứng từ nào khó xác định/tìm, thông tin nào phải nhập lại, người lập không biết bước tiếp ở đâu và cần ai hỗ trợ. Phương án để đánh giá gồm hướng dẫn theo trường hợp và đường bổ sung rõ, giữ dữ liệu đã có đúng nguồn; hoặc loại bước nhập trùng có căn cứ. Chúng không tự là phương án đã được chấp thuận hoặc đảm bảo có lợi.

Nếu có đề nghị đổi quy tắc thật, cần đúng người có thẩm quyền, căn cứ, ảnh hưởng và phiên bản. Trong bài giữ dữ kiện bắt buộc; không lấy khảo sát/ý kiến số đông làm thay quyết định đó.

### E. Kết luận theo phần, không phải trung bình thay điều kiện

Bảng có thể theo mục 12: tự đánh giá hiểu biết cần kiểm tra thêm; người lập có ba tự làm/hai trợ giúp/một chưa xong trong mẫu; người duyệt bị chặn chưa đánh giá tác vụ; báo cáo có sai nghĩa trong dữ liệu thử; lịch thực hành/hỗ trợ và nguyên nhân nhập lại còn cần xác nhận.

Không có thang/ngưỡng được chốt để báo 80%. Điểm hiểu/đồng ý/tài liệu không bù việc thiếu quyền, báo cáo sai hoặc quy tắc bắt buộc chưa đáp ứng. Cần người chịu trách nhiệm xác nhận căn cứ tiêu chí, điều kiện và quyền quyết định; không tự tạo một số tổng có vẻ chính xác.

Một kết luận ngắn:

> Chưa đủ cơ sở xác nhận toàn bộ 30 người dự kiến dùng đã sẵn sàng. Trong nhóm quan sát có bốn tự hoàn thành, ba sau trợ giúp, một chưa hoàn thành và hai bị chặn; cần xử lý quyền/điều kiện, kiểm tra quy trình nhập lại, sửa/đối soát báo cáo và tổ chức thực hành có điều kiện phù hợp. Khảo sát cung cấp quan điểm/mối quan tâm của 14 người, không đại diện chắc chắn mọi người hoặc chứng minh nguyên nhân. Kế hoạch và phạm vi sử dụng cần đúng người xem xét sau khi có bằng chứng cho các phần còn thiếu.

Có thể tiếp tục phân tích, chuẩn bị dữ liệu/tác vụ, làm rõ mục tiêu và các việc độc lập được giao. Phần sử dụng phụ thuộc điều kiện chặn không được tự coi đã đạt. Chưa có lượt sau nên mọi kết luận hiệu quả biện pháp vẫn là kế hoạch, không phải thành quả.

### F. Hai tỷ lệ không cùng định nghĩa

Có thể nói tám người trong lượt mới hoàn thành khi có trợ giúp theo dữ kiện. Không gọi đó là tỷ lệ tự thực hiện, không khẳng định không còn phản đối vì đề chưa thu quan điểm sau.

Lượt trước 4/10 tự hoàn thành trong một bộ tác vụ; lượt mới 8/8 hoàn thành có trợ giúp, nhóm và dữ liệu khác. Không so thành tăng mức sẵn sàng từ 40% lên 100%. Cần mã/liên kết nhóm phù hợp, tiêu chí, độ khó, quyền, mức trợ giúp và điều kiện mới; ghi phần thay đổi khi so sánh.

Cùng lúc sửa quyền, thay thông điệp và thực hành nên chưa quy toàn bộ kết quả cho lớp học. Có thể thiết kế theo dõi để biết mỗi điểm đang được giải quyết đến đâu, giữ lịch sử và giới hạn; không nhất thiết hứa tách được tác động nhân quả của từng biện pháp khi dữ liệu không đủ.

## 16. Mẫu hồ sơ sẵn sàng và phân tích phản đối

| Trường | Nội dung cần ghi |
|---|---|
| Phạm vi thay đổi | Phiên bản, công việc, đơn vị, vai trò, dữ liệu, kênh và thời điểm dự kiến |
| Bản đồ tác động | Việc gì thay đổi, ai nhận/bàn giao, quyền/thời gian/phụ thuộc nào cần có |
| Nhóm và mẫu | Dự kiến dùng, được mời, trả lời, quan sát; cách chọn và người chưa có dữ liệu |
| Ý kiến nguyên gốc có bối cảnh | Điều người dùng lo/ngại/bất đồng, tình huống và điều kiện mong muốn |
| Bằng chứng | Khảo sát, phỏng vấn, tác vụ, quyền, quy trình, nguồn mốc/dữ liệu; phiên bản và giới hạn |
| Giả thuyết/kết luận nguyên nhân | Điều đã xác nhận, có dấu hiệu hoặc chưa biết; hậu quả và mức chắc chắn |
| Chiều sẵn sàng | Hiểu, đồng thuận, khả năng, điều kiện, trách nhiệm và hỗ trợ theo vai trò |
| Điều kiện đang chặn | Tác vụ nào không thể thực hiện/chấp nhận, tiêu chí bắt buộc và nguồn xác nhận |
| Biện pháp/đầu ra | Sửa, làm rõ, thực hành, phân bổ thời gian, quyền hoặc hỗ trợ; căn cứ chọn |
| Trách nhiệm | Chủ xử lý đã tiếp nhận, nguồn lực/hạn, người kiểm chứng và người có quyền quyết định |
| Theo dõi | Câu hỏi/tác vụ/chỉ số, mẫu số, mức trợ giúp, điều kiện so sánh và phần chưa thể quy kết |
| Kết luận/giới hạn | Phần có bằng chứng, phần chưa đủ, đề xuất phạm vi và điều không được tự suy ra |
| Lịch sử | Ý kiến/giả thuyết/biện pháp thay đổi, phiên bản, kết quả trước/sau và quyết định |

Trước khi chốt một biện pháp, cần biết nó đang giải quyết điều gì đã được quan sát hoặc giả thuyết nào còn phải kiểm tra. Trước khi kết luận sẵn sàng, cần biết nhóm nào thực hiện được tác vụ nào và điều kiện nào vẫn chưa có. Trước khi báo hiệu quả, cần có dữ liệu sau biện pháp và giữ giới hạn so sánh.

Lắng nghe phản đối theo bối cảnh giúp nhóm thấy cả khó khăn cá nhân lẫn vấn đề quy trình, quyền và dữ liệu. Khi các nguyên nhân được kiểm tra và giao đúng người xử lý, sự đồng thuận có cơ sở hơn và quyết định sử dụng dựa vào bằng chứng thay vì một tỷ lệ hài lòng hoặc việc không còn ai lên tiếng.
