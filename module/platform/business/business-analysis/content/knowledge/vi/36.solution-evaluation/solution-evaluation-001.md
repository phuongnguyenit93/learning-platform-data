# Lập kế hoạch đánh giá sau triển khai theo thời điểm tạo giá trị

## 1. Mục tiêu của bài học

Một tuần sau triển khai, nhóm có thể biết hệ thống đã nhận dữ liệu nhưng chưa biết người dùng đã đổi cách làm hay công việc phía sau có bớt trễ. Ba tháng sau, nhóm có thể thu được nhiều số liệu nhưng đã bỏ lỡ thời điểm cần sửa một lỗi định tuyến ngay từ ngày đầu. Lịch đánh giá phải theo **cơ chế tạo giá trị và khả năng quan sát**, không chỉ theo ngày kết thúc dự án.

Bài học giúp BA chuẩn bị các câu hỏi, mốc, dữ liệu, trách nhiệm và hành động sau triển khai. Kế hoạch được chuẩn bị trước khi thay đổi diễn ra để còn đường cơ sở và liên kết nguồn, nhưng tiếp tục được dùng khi giải pháp đã hoạt động. Đánh giá không kết thúc ở việc xác nhận đã deploy, cũng không phải một cuộc họp cuối kỳ chỉ để báo cáo thành công.

Sau bài này, người học có thể:

- Phân biệt thời điểm triển khai, áp dụng, kết quả xuất hiện và dữ liệu có thể dùng để kết luận.
- Nối từng giá trị kỳ vọng với thay đổi hành vi/quy trình, giả định và độ trễ cần quan sát.
- Lập lịch nhiều điểm kiểm tra với câu hỏi khác nhau, cùng điều kiện dữ liệu và quyết định liên quan.
- Chọn cohort, baseline, target ứng viên và cách theo dõi hồ sơ còn mở/chưa biết.
- Phân biệt theo dõi tuân thủ, đánh giá kết quả, đánh giá đóng góp và hiện thực hóa giá trị.
- Bàn giao người nhận, nguồn lực đánh giá và hành động khi giá trị chưa có, dữ liệu thiếu hoặc phát hiện lỗi.

Mọi tên giải pháp, nhóm, mã, kỳ, mốc và dữ liệu bổ sung trong bài đều là **giả lập hoặc đề xuất**, không là lịch, SLA hay kết quả thực của tổ chức. Quy tắc/dữ kiện nguồn được nêu tại ca tương ứng. Các bộ dữ liệu độc lập không cộng chung; bài không triển khai, gửi thông báo, thu dữ liệu hoặc thực hiện giao dịch thật.

## 2. Đánh giá sau triển khai phải theo câu hỏi về giá trị

### 2.1. Bàn giao giải pháp khác đạt giá trị

Có thể có nhiều lớp bằng chứng:

| Câu hỏi | Bằng chứng phù hợp | Chưa tự chứng minh |
|---|---|---|
| Đã đưa bản giải pháp vào hoạt động? | bản/cấu hình, kết quả kiểm tra và phạm vi đã mở | mọi nhóm đã áp dụng hoặc dữ liệu đã đúng |
| Người/công việc đích đã dùng đúng? | nhiệm vụ thực, quyền, mức sử dụng và ngoại lệ | chờ/sai cấp đã cải thiện |
| Kết quả trực tiếp đổi ra sao? | chỉ số vận hành có định nghĩa, tập đo và nguồn | toàn bộ thay đổi do riêng giải pháp |
| Giá trị rộng hơn có xuất hiện? | công việc phụ thuộc, chi phí/chất lượng, người hưởng/chịu tác động | giá trị ròng bền vững hoặc có thể mở mọi nơi |
| Điều gì đang cản giá trị? | dữ liệu cơ chế, giới hạn giải pháp và tổ chức | luôn cần thêm tính năng hoặc đào tạo thêm |

IIBA mô tả Solution Evaluation là đánh giá hoạt động/giá trị của giải pháp đang được sử dụng, tìm giới hạn và khuyến nghị tăng giá trị. Điều này có thể áp dụng cho một phần giải pháp hoặc phạm vi thử, không chỉ một hệ thống đã triển khai toàn bộ. Tham khảo [IIBA Global Business Analysis Core Standard, Solution Evaluation](https://www.iiba.org/globalassets/standards-and-resources/core-standard/iiba-core-standard.pdf).

Một UAT đạt hỗ trợ kết luận về ca/bản/dữ liệu/phụ thuộc đã thử, chưa thay dữ liệu vận hành sau triển khai. Một số chức năng bàn giao là đầu ra, chưa tự là kết quả công việc hoặc tác động kinh doanh. Cần giữ đúng nghĩa khi chọn thời điểm hỏi.

### 2.2. Không chỉ hẹn một lần 30 hoặc 90 ngày

Mốc cố định có thể thuận tiện để bố trí nguồn lực, nhưng cần lý do vì sao ở đó câu hỏi đã có thể trả lời. Công việc hàng ngày có thể cho tín hiệu sớm; công việc chỉ xuất hiện cuối tháng cần qua chu kỳ liên quan; lợi ích phụ thuộc hoàn tất hồ sơ cũ hoặc bước ngoài hệ thống có thể tới muộn hơn.

Một tháng ít lỗi có thể do chưa có đủ hồ sơ biên hoặc người dùng chưa dùng luồng mới. Một quý chưa có giá trị cũng có thể do phụ thuộc chưa thay đổi, chứ không chỉ vì phải chờ thêm. Kế hoạch cần vừa có mốc xem tình trạng vừa có điều kiện đủ bằng chứng; không dùng câu “giá trị cần thời gian” để kéo dài vô hạn việc chưa có người nhận.

Các mốc tuần/tháng trong bài là gợi ý học tập để minh họa, không là quy chuẩn phải sao chép. Chọn theo giá trị, tần suất, thời gian hoàn tất, độ trễ dữ liệu, mức bất định và quyết định cần đưa ra.

### 2.3. Theo dõi, đánh giá và nghiệm thu có liên quan nhưng không thay nhau

Theo dõi giúp biết hoạt động/kết quả đang ở đâu và phát hiện bất thường. Đánh giá đặt câu hỏi vì sao, hiệu quả tới đâu, cho ai và nên làm gì. Nghiệm thu xác nhận tiêu chí trong phạm vi/quyền được xác định. Chúng có thể dùng chung evidence nhưng có câu hỏi khác nhau.

Một cảnh báo sai cấp cần người tiếp nhận ngay theo cơ chế vận hành, không chờ buổi đánh giá giá trị quý sau. Ngược lại, không có cảnh báo trong ngày đầu chưa đủ kết luận giải pháp tạo lợi ích dài hạn. Một cuộc họp giá trị không tự cấp quyền triển khai hoặc thay đổi quy tắc; quyền theo quyết định đã được giao.

## 3. Bốn đồng hồ cần giữ riêng

### 3.1. Từ bản chạy được tới giá trị được quan sát

| Đồng hồ | Mốc có nghĩa | Ví dụ giả lập |
|---|---|---|
| Kỹ thuật | bản/cấu hình sẵn và được mở trong phạm vi | T0 deploy B1, nhưng nhóm chưa dùng ngay |
| Áp dụng nghiệp vụ | người/hồ sơ thực sự bắt đầu dùng thay đổi | nhóm A bắt đầu ở TA, nhóm B ở TB |
| Cơ chế/kết quả | công việc đủ thời gian đi qua đường tạo giá trị | phiếu đã định tuyến, người nhận bắt đầu xử lý, công việc phụ thuộc tiếp tục |
| Dữ liệu/bằng chứng | nguồn ghi/cập nhật/đối soát đủ tới mốc để phân tích | log tới muộn, kết quả chưa biết, bản báo cáo phản ánh tới thời điểm cắt |

T0, TA và TB là ký hiệu **đề xuất**, không phải ngày thực. Nếu TA sau T0, báo sau một tuần kể từ T0 không có nghĩa đã có một tuần phơi lộ với luồng mới. Nếu nhóm B dùng sau A, không gộp mọi hồ sơ theo một ngày triển khai chung mà bỏ mức áp dụng.

Một operation có thể đã xong ở đích nhưng bên gửi chưa biết; một bản sao còn cũ không tự là công việc chưa hoàn tất. Cần ghi mốc xảy ra, nhận, xử lý, cập nhật và trích dữ liệu phù hợp câu hỏi. Không đặt mọi mốc bằng thời gian API trả thành công.

### 3.2. Ba độ trễ thường gặp

- **Độ trễ áp dụng:** quyền, đào tạo, hồ sơ cũ hoặc phân luồng khiến đầu ra đã có nhưng chưa được dùng đầy đủ.
- **Độ trễ tạo kết quả:** công việc phải đi qua hàng đợi, chu kỳ hoặc bước phụ thuộc trước khi thay đổi mong đợi xuất hiện.
- **Độ trễ quan sát:** kết quả đã xảy ra nhưng log/nguồn ngoài/báo cáo cần thời gian ghi và đối soát để xác nhận.

Có thể nhiều loại cùng hiện diện. Nếu chưa thấy số cải thiện, phải xem đang thiếu cơ chế nào hoặc evidence nào, không tự kết luận thất bại hoặc thành công. Nếu chỉ báo rất sớm, ghi nó là tín hiệu/đầu ra/áp dụng đúng phạm vi, chưa thay kết quả về sau.

Độ trễ cần có giả thuyết, căn cứ và điểm kiểm tra. Nếu nguồn không bao giờ cung cấp được mốc cần thiết, chờ lâu hơn không tự tạo evidence. Nếu người dùng chưa có quyền, kéo lịch đánh giá không giải quyết được vấn đề áp dụng; cần người nhận xử lý quyền theo chính sách.

### 3.3. Thời điểm xem lại và điều kiện kết luận khác nhau

Ví dụ **đề xuất**: hẹn xem tình trạng sau tuần đầu kể từ TA để phát hiện vấn đề áp dụng, nhưng chỉ đánh giá mức chờ của cohort khi có khoảng theo dõi được chốt và báo đầy đủ phần mở/chưa biết. Đến lịch vẫn họp/ghi tình trạng dù chưa đủ kết luận; không đổi actual thành đạt để giữ lịch.

Cần tránh hai cực: kết luận quá sớm khi chỉ hồ sơ nhanh đã xong, hoặc đợi mọi hồ sơ đóng rồi bỏ lỡ backlog/người bị ảnh hưởng. Có thể đánh giá chờ kết thúc cùng tuổi mở ở một mốc cắt, nêu phần chưa trưởng thành, và theo dõi cohort tiếp ở mốc sau. Nếu dùng phương pháp chuyên sâu cho thời gian chưa hoàn tất, cần dữ liệu/chuyên môn phù hợp; không tự biến hồ sơ còn mở thành thời gian kết thúc.

## 4. Nối giá trị kỳ vọng với điểm đánh giá

### 4.1. Thẻ giá trị và câu hỏi đánh giá

Mẫu **đề xuất** cho mỗi giá trị:

```text
Mã/bản, nhu cầu/mục tiêu liên quan và nhóm hưởng/chịu tác động:
Giải pháp/thay đổi được áp dụng, phạm vi và mốc theo nhóm:
Kết quả kỳ vọng, cơ chế và các phụ thuộc/giả định:
Điều kiện nghiệp vụ/quyền không được vi phạm:
Chỉ số/baseline/target ứng viên hoặc đã được xác nhận:
Khi nào cơ chế bắt đầu hoạt động và vì sao kết quả có thể xuất hiện:
Cohort/khoảng theo dõi/mốc cắt và độ trễ dữ liệu:
Nguồn, khóa, bản dữ kiện, chất lượng/độ bao phủ và phần chưa biết:
Thiết kế đánh giá, mức khẳng định và giới hạn:
Lịch xem tình trạng, điều kiện kết luận, tín hiệu kích hoạt sớm:
Owner giá trị/dữ liệu/đánh giá/vận hành, nguồn lực sau dự án:
Quyết định có thể đưa ra, người có quyền và bước khi chưa đạt:
```

Không cần mỗi giá trị có một cuộc họp riêng nếu cùng mốc/nguồn/người nhận; có thể gộp hoạt động nhưng giữ câu hỏi/điều kiện riêng. Không đưa một chỉ số vào nhiều lợi ích rồi cộng hai lần giá trị kinh tế.

Service Manual Scotland nhấn mạnh người sở hữu lợi ích và trách nhiệm tiếp tục sau đời dự án, theo dõi dựa trên baseline cùng giả định tới lợi ích. Bài tham khảo cách quản lý liên tục đó, không áp vai trò hoặc quy định chính phủ Scotland cho mọi tổ chức. Xem [Benefits management](https://servicemanual.gov.scot/benefits-management).

### 4.2. Từ câu hỏi quyết định về thời điểm thu bằng chứng

Nếu cần quyết định mở thêm nhóm ở một thời điểm, xác định câu hỏi nào phải trả lời trước đó. Dữ liệu để trả lời có thể phải được ghi ngay từ lúc nhận hồ sơ, dù phân tích kết quả tới sau. Lập kế hoạch ngược từ quyết định tới cohort, nguồn, thời gian theo dõi và nguồn lực.

Không tự rút ngắn khoảng theo dõi hoặc bỏ nhóm chờ lâu chỉ vì lịch mở rộng tới gần. Có thể đổi phạm vi/quyết định có căn cứ, chứ không thay nghĩa chỉ số. Nếu một phần chưa được chứng minh nhưng đã có quyền thực hiện một phạm vi giới hạn khi đủ điều kiện, tiếp tục theo cơ chế đó; không thêm cổng phê duyệt vô nguồn cho mọi lần cập nhật evidence.

Một đánh giá có thể kết luận chưa đủ dữ liệu cho tác động, đồng thời đủ căn cứ sửa một giới hạn cụ thể. Người nhận cần biết lựa chọn nào đang được hỗ trợ, phần nào còn bất định và bằng chứng nào sẽ làm thay đổi quyết định.

## 5. Ví dụ trung tâm: kế hoạch cho thay đổi luồng phiếu

### 5.1. Mục tiêu, quy tắc và phạm vi giả lập

Nhóm A dự kiến áp dụng luồng tiếp nhận/định tuyến phiếu mới ở TA; nhóm B có thể áp dụng sau ở TB nếu quyết định/phụ thuộc cho phép. Nhu cầu giả lập là đúng cấp, giảm chuyển sai người và phần chờ không cần thiết; có thể góp phần làm công việc phụ thuộc ít trễ hơn. Chưa có dữ kiện chứng minh tổ chức thật đang chờ bao lâu hoặc giải pháp đã tạo lợi ích.

Quy tắc nguồn bắt buộc:

1. Trước tiên số tiền phải là **số nguyên dương**, đơn vị đồng.
2. Tiền hợp lệ nhưng thiếu chứng từ: **trả bổ sung trước khi chọn cấp**.
3. Tiền hợp lệ và đủ chứng từ: dưới 20000000 đồng trưởng bộ phận; từ 20000000 đồng giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp, với định nghĩa cụ thể cần xác nhận.

FULL là đã xác minh đủ cho đúng bộ chứng từ/bản. Có tệp tải lên hoặc hasAttachment không tự là FULL. MISSING là thiếu đã xác nhận; UNKNOWN/lỗi nguồn chưa tự là đủ hoặc thiếu đã xác nhận. Hướng chờ xác minh là **đề xuất cần chốt**, không phải cấp duyệt mới của nguồn.

0/MISSING xử lý tiền sai trước, chưa cấp. 12000000/MISSING trả bổ sung trước cấp. 19999999/FULL trưởng bộ phận, 20000000/FULL giám đốc. Không làm tròn hoặc sửa số tiền để đi cấp khác. Mục tiêu tốc độ không cho phép bỏ xác minh, duyệt sai thẩm quyền hoặc tạo tác vụ trùng.

### 5.2. Chuỗi tạo giá trị và bằng chứng theo thời điểm

| Mắt xích đề xuất | Kết quả cần quan sát | Khi có thể bắt đầu hỏi | Điều chưa nên suy |
|---|---|---|---|
| Nguồn/rule/quyền sẵn | dữ liệu đúng nghĩa, luồng đúng điều kiện, chủ thể làm đúng phần được giao | trước TA và ngay khi có phát sinh thực liên quan | chưa chứng minh giá trị vận hành từ UAT |
| Áp dụng đúng | nhóm đích tìm được việc, dùng đúng luồng, hỗ trợ có người nhận | từ TA, khi nhiệm vụ thực xuất hiện | tham dự đào tạo hoặc đăng nhập không bằng tự làm đúng |
| Đúng cấp và ít chuyển lại | cấp thực đầu đúng nguồn, ít sửa chuyển do lỗi | từ các lần định tuyến đầu, tiếp tục theo kỳ/cohort | một số ca đúng không chứng minh mọi kênh hoặc mức giảm do giải pháp |
| Chờ tại cấp thay đổi | chờ kết thúc, tuổi mở, phần thiếu và phân bố theo nhóm | khi cohort có thời gian đi qua hàng đợi; báo tình trạng sớm và theo dõi tiếp | chỉ ca nhanh đã bắt đầu không đại diện cả cohort |
| Công việc phụ thuộc tốt hơn | ít chậm việc có liên kết tới phiếu, chất lượng không giảm | sau khi công việc liên quan có cơ hội hoàn tất chu kỳ cần thiết | chờ duyệt giảm chưa tự là mọi công việc sau đó nhanh hơn |
| Giá trị bền vững | kết quả còn duy trì, chi phí/gánh nặng/ảnh hưởng khác được xem | qua chu kỳ và điều kiện vận hành có ý nghĩa | một tuần thuận lợi hoặc ước tính ban đầu chưa là lợi ích đã hiện thực |

Không phải mọi dự án cần đợi đủ tất cả hàng để quyết định một sửa lỗi hoặc phạm vi hẹp. Mỗi hàng có câu hỏi/quyết định riêng. Nếu công việc phụ thuộc không có mã nối tới phiếu, cần chuẩn bị phép liên kết/nguồn trước hoặc ghi giới hạn, không chờ ba tháng rồi mới biết không thể đánh giá.

### 5.3. Lịch mẫu theo mốc áp dụng, có điều kiện dữ liệu

Các mốc sau là **đề xuất học tập**, không phải lịch chuẩn, SLA hay cam kết thực. Chọn độ rộng thật theo tần suất/chu kỳ/rủi ro và khả năng thu bằng chứng.

| Điểm kiểm tra đề xuất | Câu hỏi chính | Dữ liệu/điều kiện cần | Người nhận đề xuất và quyết định có thể hỗ trợ |
|---|---|---|---|
| Trước TA | có giữ được cách làm cũ và kế hoạch tạo giá trị không? | baseline/định nghĩa, nguồn log, bản/quyền, mốc áp dụng, ca sai tiền/chứng từ/cấp/retry và nguồn lực đánh giá | chủ nghiệp vụ/dữ liệu/giải pháp; giải quyết thiếu trước phần phụ thuộc |
| Từ phát sinh đầu tiên và trong kỳ vận hành | có vi phạm điều kiện bắt buộc, kết quả chưa rõ hoặc người dùng bị chặn không? | tác vụ/cấp thực, tiền/chứng từ/bản, lỗi quyền, ý định và tác động; nguồn cảnh báo/đối soát | vận hành/chủ hệ thống/nghiệp vụ; xử lý theo cơ chế, không chờ điểm đánh giá sau |
| Khoảng cuối tuần áp dụng đầu | nhóm A có thật sự dùng được và cơ chế hoạt động không? | mức áp dụng/nhiệm vụ, trợ giúp, tác vụ đúng người, số ca/tập/mốc và log thiếu | owner áp dụng/BA/vận hành; sửa nguồn/quyền/hướng dẫn theo bằng chứng |
| Khi cohort đủ khoảng theo dõi; ví dụ xem lại ở TA+4 tuần | chờ/sai cấp quan sát thay đổi thế nào, phần nào còn mở? | cùng định nghĩa/cohort/thời gian theo dõi với baseline, phần mở/chưa biết, cơ cấu/người xử lý và dữ liệu tới mốc | owner chỉ số/giá trị và người phân tích; tiếp tục, điều chỉnh hoặc thu thêm evidence có lý do |
| Sau chu kỳ công việc phụ thuộc phù hợp; ví dụ TA+8 tuần nếu đủ điều kiện | kết quả trực tiếp có chuyển thành lợi ích cho công việc phía sau? | liên kết phiếu–công việc, trạng thái/chu kỳ hoàn tất, độ trễ nguồn ngoài, giả thuyết khác | chủ công việc phụ thuộc/owner giá trị; đánh giá giới hạn hoặc điều chỉnh mắt xích |
| Qua chu kỳ vận hành khác hoặc khi có thay đổi quan trọng | kết quả có duy trì, có tác động phụ hoặc chi phí mới không? | kỳ cao điểm/nhóm liên quan, chi phí nguồn lực, issue, áp dụng theo bản và thay đổi khác | owner giá trị/vận hành/người quyết định; duy trì/điều chỉnh/mở rộng trong quyền |

Không tự gọi TA+4 hoặc TA+8 là thời điểm đã đủ kết luận. Nếu tới lịch mà cohort chưa có cơ hội hoàn tất hoặc log chưa đủ, ghi tình trạng, lý do, hành động thu/khắc phục và điểm xem tiếp. Nếu đủ dữ kiện sớm hơn cho một câu hỏi hẹp, có thể dùng nó theo quyền thay vì đợi ngày hẹn; vẫn giữ giới hạn.

Không hoãn xử lý lỗi sai cấp, sai quyền hoặc tác động trùng tới điểm đánh giá giá trị. Nếu nguồn vụ việc thật đã xác nhận, thực hiện cơ chế tiếp nhận/khắc phục được giao. Những mốc sau không cấp quyền cho lỗi tiếp tục chỉ để đủ cỡ tập đánh giá.

### 5.4. Các điều kiện khiến lịch phải được xem lại

Nhóm áp dụng muộn, chỉ một phần nhiệm vụ dùng mới, nguồn dữ liệu đổi, kỳ cao điểm chưa tới, thay người/quyền, sự cố tích hợp hoặc thay chính sách có thể làm lịch/giả định không còn phù hợp. Ghi cái gì đổi, phạm vi chịu ảnh hưởng và điều chỉnh kế hoạch có bản/lý do.

Không dời mốc âm thầm mỗi khi số chưa tốt. Phân biệt **chưa đủ thời gian/cơ hội tạo kết quả**, **không có dữ liệu để biết**, **cơ chế chưa được áp dụng** và **kết quả đã có nhưng không đạt**. Mỗi loại cần hành động khác; chỉ chờ thêm không giải quyết mọi trường hợp.

Nếu target hoặc phạm vi cần đổi, giữ target cũ và actual/giới hạn theo bản cũ, quyết định/lý do/hiệu lực bản mới. Sửa một lỗi định nghĩa/bằng chứng đúng thì tính lại từ nguồn tin cậy khi có thể, không giữ số sai cho nhất quán; cũng không viết lại lịch sử như mọi người từng biết kết quả mới ngay từ đầu.

## 6. Thiết kế dữ liệu đủ để đánh giá đúng lúc

### 6.1. Cohort và thời gian theo dõi

Một cohort có thể là phiếu đủ điều kiện vào hàng đợi trong một kỳ sau TA, được theo dõi tới mốc cắt cụ thể. Nó khác tập phiếu bắt đầu xử lý trong kỳ hoặc tập mọi phiếu còn mở tại cuối kỳ. Cần chốt cách chọn theo câu hỏi và giữ thời gian theo dõi tương ứng khi so trước–sau.

Nếu nhóm A có mười ngày áp dụng còn nhóm B chỉ hai ngày, cùng mốc lịch không có cùng độ trưởng thành. Có thể báo riêng theo thời gian từ áp dụng/cohort, với giới hạn về bối cảnh. Nếu hồ sơ cũ đi qua mốc chuyển, giữ phiên bản dữ kiện/luồng, tác vụ và mốc gốc; không tự gán toàn thời gian chờ cho một bản mới.

Ví dụ **giả lập độc lập** về một cohort mười tác vụ ở một mốc sớm:

| Phần của cohort | Dữ kiện | Kết luận ở mốc này |
|---|---|---|
| 3 đã bắt đầu | chờ 20, 30, 40 phút | mean chờ kết thúc 30 phút trên đúng ba ca |
| 5 được xác nhận còn chờ | tuổi mở 60, 90, 120, 180, 240 phút | còn một phần lớn công việc chờ; các tuổi chưa là thời gian kết thúc |
| 2 thiếu mốc và chưa rõ trạng thái | chưa có nguồn xác định | chưa biết, không gán đang mở hoặc 0 |

Không báo cả mười trung bình 30 hoặc mọi tác vụ chờ không quá 40. Tới một mốc sau, có thể nhận thêm mốc/kết quả cho cùng cohort rồi cập nhật bản phân tích với lịch sử; không cộng những tác vụ cũ như đối tượng mới. Việc còn mở có thể là tín hiệu giá trị chưa tạo được, không chỉ là lý do bỏ khỏi mẫu.

### 6.2. Chờ và sai cấp cần định nghĩa có nguồn

Các công thức sau là **đề xuất cần xác nhận**, không tự là SLA:

```text
Chờ tại cấp đã kết thúc = bắt đầu xử lý − vào hàng đợi cấp duyệt
Tuổi mở = mốc báo cáo − vào hàng đợi, khi xác nhận còn chờ
Sai cấp lần đầu = phiếu đủ điều kiện có cấp thực đầu sai theo nguồn
                 / phiếu đủ điều kiện đã định tuyến lần đầu × 100%
```

Vào hàng đợi ở sau tiền/FULL đạt và tác vụ đã ghi; bắt đầu xử lý khác phê duyệt xong. Chờ tiếp nhận/xác minh/bổ sung hoặc toàn hành trình cần chỉ số riêng. Mốc cùng đơn vị/múi giờ/lịch, nguồn, task/lần và dữ kiện/bản phải rõ. UI nhận API thành công chưa tự là mốc vào hàng đợi.

Bộ thời gian **giả lập khác**, độc lập với cohort mười tác vụ: W1 vào 08:00/bắt đầu 08:30 có chờ kết thúc 30 phút; W2 vào 08:10, xác nhận còn chờ tại 11:00 có tuổi mở 170 phút/chưa chờ kết thúc; W3 thiếu mốc bắt đầu và chưa rõ trạng thái là chưa biết. Không gán W2/W3 bằng 0 hoặc trộn tuổi mở vào mean chờ kết thúc. Mean trên phần chờ kết thúc chỉ là 30 phút trên W1, không cả ba.

Cấp thực đầu cần nguồn tác vụ, so với quy tắc đúng theo cùng dữ kiện/bản, không chỉ cấp mong muốn trong request. Sửa cấp sau giữ sai đầu; dữ kiện thay đổi hợp lệ cần lịch sử để phân biệt. Phiếu tiền sai/MISSING vẫn định tuyến là vấn đề điều kiện tiếp nhận riêng dù ngoài mẫu số đủ điều kiện; sai người quyết định là vấn đề quyền riêng dù cấp đúng.

Tập **giả lập độc lập** có 20 phiếu đủ điều kiện, 18 đủ log cấp đầu gồm 17 đúng/1 sai; 2 chưa xác nhận cấp thực. Sai cấp quan sát 1/18≈5.56%, bao phủ 18/20=90%, toàn 20 chưa biết. Không báo 1/20 như hai log thiếu đều đúng. 90% không là ngưỡng chấp nhận đã được cho; mẫu số 0 không tự là 0% lỗi.

Nếu các log thiếu tập trung ở kênh khó hoặc nguồn có độ trễ khác nhau, tập quan sát có thể chưa đại diện. Cần kế hoạch thu/đối soát đủ nguồn, không chờ lâu hơn rồi tự coi thiếu là đúng. Độ bao phủ đủ trường chưa tự chứng minh mốc/cấp đúng nghĩa.

### 6.3. Baseline, target và bằng chứng sau cần cùng nghĩa

Baseline cần kỳ/cohort/mốc, số ca/phân bố/phần mở, nguồn/bản và bối cảnh trước thay đổi. Target cần mức/chiều/phạm vi/mốc, cơ sở khả năng/giả định và người xác nhận. Nếu chưa có dữ kiện, ghi chưa đủ hoặc mục tiêu ứng viên thay vì dùng số giả làm cam kết thật.

Với tác vụ chuyển từ nguồn sang đích, giữ mốc hàng đợi/cấp đầu và quan hệ. Nếu vào lúc 08:00, chuyển lúc 10:00, bắt đầu 10:30, chờ theo định nghĩa là 150 phút, không 30 từ ngày chuyển. Các mốc này là minh họa giả lập; giữ cùng nguồn/lịch trước khi tính.

Khi đổi định nghĩa, chẳng hạn trước gửi→duyệt xong còn sau hàng đợi→bắt đầu, không gọi hai số khác nghĩa là hiệu quả. Lưu bản, tính lại lịch sử từ nguồn tin cậy khi có thể hoặc báo giới hạn. Không tự tạo dữ kiện thiếu, hạ target sau khi thấy actual hoặc chọn lại kỳ baseline để tăng mức cải thiện.

## 7. Lập kế hoạch đánh giá đủ để hỗ trợ mức kết luận

### 7.1. Đánh giá phải được thiết kế trước khi cần kết quả

Nếu muốn nói thay đổi do giải pháp, cần từ sớm xem cách tạo nhóm so sánh/cohort, điều kiện áp dụng, nguồn dữ liệu và thay đổi đồng thời. Sau khi mọi nhóm dùng, baseline mất hoặc cơ cấu thay đổi mà không lưu, có thể khó tái dựng bằng chứng phù hợp.

Magenta Book nêu đánh giá được chuẩn bị và sử dụng trước, trong, sau can thiệp, với câu hỏi khác nhau ở từng giai đoạn. Bài tham khảo cách tích hợp này, không áp quy trình chính phủ Anh cho tổ chức. Xem [Magenta Book — Central Government guidance on evaluation](https://www.gov.uk/government/publications/the-magenta-book/magenta-book-central-government-guidance-on-evaluation-html).

Không nhất thiết mọi quyết định cần thử nghiệm ngẫu nhiên. Chọn thiết kế tương xứng câu hỏi/rủi ro, có thể cần chuyên môn dữ liệu/đánh giá. Một before–after mô tả đúng vẫn hữu ích; nó chưa tự là đối chứng cho điều sẽ xảy ra ở kỳ sau nếu không đổi. Nhóm khác bất kỳ chưa tự tương đương; triển khai theo đợt chưa tự là thử nghiệm hợp lệ nếu chọn nhóm theo khả năng hoặc ảnh hưởng lẫn nhau.

### 7.2. Cơ chế và giải thích cạnh tranh phải có kế hoạch thu

Ví dụ giả thuyết: định tuyến đúng giảm chuyển nhầm, giúp người đúng nhận sớm rồi giảm chờ. Cần dữ liệu số lần chuyển/lý do, task/cấp/mốc, cách dùng thật và năng lực người nhận. Nếu chỉ đếm số phiếu đã được API nhận, chưa kiểm tra được cơ chế đó.

Cùng lúc ghi lưu lượng/cơ cấu tiền/chứng từ/kênh, nhân sự/quyền/lịch làm, backlog, thay đổi khác và nguồn đo theo phần có cơ sở quan trọng. Nếu thêm người đúng lúc triển khai, chờ giảm có thể gồm cả tác dụng nhân sự. Nếu log tốt hơn làm thấy nhiều sai cấp, tỷ lệ tăng chưa tự là thực thi xấu đi. Không tự gán một trong các nguyên nhân khi chưa có evidence.

Nếu tổng tỷ lệ tốt lên, xem các nhóm liên quan; thay đổi cơ cấu có thể làm tổng đổi dù từng nhóm không đổi. Giữ cỡ tập/độ bao phủ và định nghĩa nhóm trước/sau. Không lấy tỷ lệ cao ở một nhóm nhỏ để quy lỗi cho cá nhân/đơn vị ngoài phần bằng chứng.

### 7.3. Ước tính giá trị khác giá trị đã hiện thực

Giảm chờ không tự giảm công sức lao động; giảm công sức chưa tự là tiền mặt tiết kiệm. Năng lực rảnh có thể được dùng cho việc khác, không cắt được chi phí. Công việc phụ thuộc còn có nút thắt riêng, nên chờ duyệt giảm chưa chắc chuyển thành ít trễ toàn hành trình.

Nếu đánh giá kinh tế thuộc nhu cầu, cần chi phí triển khai/vận hành/hỗ trợ/thay đổi, cách dùng năng lực và lợi ích có nguồn/giả định, tránh tính hai lần. Một proxy như số lần chuyển ít hơn có thể hỗ trợ giả thuyết, chưa thay benefit cuối nếu chưa có liên hệ đáng tin. Ghi forecast/ước tính khác actual; chưa có dữ kiện bài để tính ROI thật.

Cũng xem ai nhận lợi ích và ai gánh thêm việc. Giảm chờ tại cấp nhưng người gửi phải làm thêm, nhóm ít dùng bị bỏ hoặc hỗ trợ quá tải là các ảnh hưởng cần hỏi theo nguồn, không actual đã xảy ra. Giá trị ròng bền vững cần một câu hỏi và khoảng theo dõi phù hợp, không chỉ một mốc thắng lợi sớm.

## 8. Bàn giao trách nhiệm, lịch và hành động

### 8.1. Một dòng kế hoạch đánh giá phải đi tới quyết định

Mẫu **đề xuất**:

| Trường | Ví dụ nội dung cần điền cho một điểm đánh giá |
|---|---|
| Mã/bản và câu hỏi | EV-WAIT@1: sau áp dụng, chờ của cohort nhóm A thay đổi thế nào? |
| Kết quả/giá trị liên quan | chờ tại cấp giảm mà điều kiện/cấp/quyền và công việc khác vẫn đúng |
| Thời điểm/căn cứ | lịch xem tình trạng theo TA; kết luận theo khoảng theo dõi/cohort và dữ liệu tới mốc đã xác nhận |
| Phạm vi/so sánh | nhóm, kênh, bản, mốc nghiệp vụ, baseline/thiết kế so và yếu tố liên quan |
| Evidence | nguồn tác vụ/hồ sơ, log/mốc, cấp đầu, phần mở/chưa biết và đối soát |
| Người nhận | người tạo dữ liệu, phân tích, owner giá trị và người quyết định phần cần hành động |
| Nguồn lực | quyền truy cập, khả năng phân tích/đối soát, thời gian và người thay thế theo cơ chế |
| Sản phẩm của đánh giá | số liệu/phân bố/giới hạn, phân tích cơ chế, lựa chọn và đề xuất |
| Điều kiện/hành động | đủ để kết luận gì, thiếu gì thì làm gì, điều gì cần xử lý sớm hoặc xem lại phạm vi |
| Lịch sử | bản kế hoạch, actual, issue, quyết định và bước theo dõi tiếp |

EV-WAIT@1 là mã minh họa, không phải evidence đã tồn tại. Khi dùng thật, ghi người/cơ chế đã nhận trách nhiệm và nguồn có thể kiểm tra, không chỉ để owner là “đội dự án”. Người sở hữu lợi ích không nhất thiết tự chạy truy vấn, nhưng cần có trách nhiệm với việc lợi ích chưa xuất hiện và quyết định phần thuộc quyền.

Lập kế hoạch gồm cả chi phí/thời gian đánh giá sau dự án, nguồn dữ liệu còn truy cập được, quyền chia sẻ và người thay thế. Chỉ thu phần cần cho câu hỏi qua nguồn/quyền phù hợp; không phát tán token, hồ sơ nhạy cảm hoặc toàn bộ chứng từ trong báo cáo chung. Bài không đặt một quy định lưu trữ pháp lý phổ quát; thời hạn/cách giữ theo cơ chế tổ chức được xác nhận.

### 8.2. Kết quả không đạt cần được phân loại đúng

| Tình trạng giả lập tại điểm đánh giá | Kết luận hiện tại | Hành động đề xuất theo nguyên nhân đã có bằng chứng |
|---|---|---|
| Người dùng chưa có quyền hoặc chưa được nhận công việc | cơ chế áp dụng chưa hoạt động đủ | xử lý quyền/quan hệ/nguồn theo chính sách; không chỉ dời lịch chờ lợi ích |
| Đã áp dụng nhưng nhiều hồ sơ chưa có cơ hội kết thúc | kết quả một phần chưa đủ trưởng thành | báo tuổi mở/trạng thái, theo dõi cohort tiếp và điểm xem lại có lý do |
| Nguồn không ghi mốc/khóa cần | chưa quan sát được kết quả đầy đủ | khôi phục từ nguồn tin cậy nếu có, sửa ghi dữ liệu/định nghĩa, giữ giới hạn |
| Đủ dữ liệu, chờ không giảm | kết quả quan sát chưa đạt mục tiêu | kiểm tra cơ chế/nút thắt/giả định và phương án; không gọi vẫn đang chờ giá trị mà không có căn cứ |
| Chờ giảm nhưng toàn hành trình không đổi | kết quả cục bộ chưa chuyển thành lợi ích rộng | xem công việc phụ thuộc/gánh nặng chuyển khâu, không tự khẳng định ROI |
| Phát hiện sai cấp/thiếu chứng từ vẫn tạo tác vụ | vi phạm điều kiện nguồn trong phần được xác nhận | xử lý issue/tác động ngay theo cơ chế, bảo toàn bằng chứng và thử lại đúng phần |
| Chỉ số đạt nhưng nhóm khác bị ảnh hưởng xấu | kết quả không đồng đều, có vấn đề cần xem | phân nhóm/cơ chế/quyền/khả năng tiếp cận và lựa chọn điều chỉnh |

Các nguyên nhân trong bảng là giả lập. Nếu chưa biết, ghi điều quan sát, giả thuyết và dữ kiện cần thêm, không tự kết luận người dùng không chịu đổi hay phần mềm kém. Một kế hoạch đánh giá có thể dẫn tới không thay đổi giải pháp, sửa giải pháp, điều chỉnh công việc/nguồn lực, cải thiện nguồn đo hoặc thu thêm evidence; lựa chọn theo câu hỏi và quyền, không mặc định luôn thêm tính năng.

### 8.3. Tín hiệu phải xử lý sớm và điểm xem lại theo lịch

Tín hiệu nghiệp vụ bắt buộc như sai cấp, bỏ chứng từ, quyết định trái quyền, tác động trùng hoặc hồ sơ không có người nhận cần được nối cơ chế vận hành từ đầu. Không cần chờ đủ tháng/cỡ mẫu để một phiếu 20 triệu/FULL được sửa đúng phần đã rõ. Dữ kiện một ca chỉ chứng minh phạm vi ca đó; phần ảnh hưởng rộng hơn vẫn cần điều tra.

Các tín hiệu giá trị như mức sử dụng thấp, backlog tăng hoặc công việc phụ thuộc chưa đổi có thể kích hoạt phân tích sớm. Ngưỡng cụ thể nếu dùng cần có nguồn/lý do và người nhận, không tự dùng một tỷ lệ bất kỳ của bài làm SLA. Một cảnh báo cần việc xử lý/đối soát và điều kiện đóng, không chỉ một ô đỏ trên dashboard.

Khi đánh giá có điều kiện trước mở rộng, ghi rõ phần chưa đủ và bằng chứng cần có. Nếu người có quyền đã cho thực hiện phạm vi khi các điều kiện xác nhận đạt, tiếp tục theo đó; không tạo cổng hỏi lại chỉ vì đến lịch báo cáo. Nếu điều kiện hết hiệu lực hoặc phạm vi đổi, lưu tình trạng/ảnh hưởng và điểm quyết định phù hợp.

### 8.4. Lưu actual và bài học để dùng được sau này

Giữ bản giải pháp/cấu hình, thời điểm áp dụng theo nhóm, định nghĩa chỉ số, tập/mốc dữ liệu và bối cảnh. Bằng chứng cần lần xuống hồ sơ/ý định/tác vụ hoặc nguồn công việc phụ thuộc phù hợp. Một ảnh biểu đồ không đủ thay nguồn truy vết khi cần xác minh.

Trong báo cáo, tách target/dự báo, quan sát, phân tích giả thuyết và quyết định. Ghi khớp/không khớp/chưa đủ dữ liệu cho từng câu hỏi; không gán cả giải pháp là đạt chỉ vì một số. Một dự án đã đóng có thể còn owner giá trị/issue/điểm theo dõi; bàn giao đó phải có người nhận và điều kiện kết thúc hoặc chuyển về theo dõi thường lệ.

Nếu cập nhật kế hoạch, giữ bản trước, lý do, mốc hiệu lực và evidence mới. Giữ issue/run sai cùng run sau sửa. Sửa code hay đóng ticket chưa tự khắc phục tiền/tác vụ/quyết định/tin đã tạo; đối soát và khắc phục trong quyền cần kết quả riêng. Rollback không tự mang mọi dữ liệu phát sinh mới về nguồn cũ.

## 9. Đặt thời điểm đánh giá trong các ca độc lập của module

### 9.1. Hoàn tiền: theo dõi tác động ngay, giá trị rộng hơn tới sau

Đơn hàng giả lập 900000 đồng có hai ý định hoàn 300000 và 200000; yêu cầu thứ hai gửi trùng. Khi hai khoản đã được nguồn xác nhận thành công, expected tổng hoàn 500000, còn 400000. Replay không tạo khoản thứ ba. Các khoản hoàn là số nguyên dương; ngưỡng cấp duyệt phiếu 20 triệu không tự áp sang quyền/điều kiện hoàn tiền.

Ngay từ các tác động đầu, kế hoạch phải kiểm tra ý định/nội dung/lần nhận, giao dịch nguồn/trạng thái và số dư. Ba receipts có thể chỉ hai ý định/tác động; cùng tiền không tự là trùng, cùng mã khác nội dung cần hợp đồng xung đột. Nguồn đã hoàn nhưng bên gọi chưa biết thì tra/đối soát trước retry theo cơ chế, không tạo mã mới tùy ý.

Một ca replay có kiểm soát và nguồn tiền đúng hỗ trợ phạm vi bản/đường đã thử. Đánh giá tỷ lệ lỗi vận hành/công sức đối soát cần kỳ/cohort/độ bao phủ và cách so phù hợp. Tác động tới niềm tin/giữ chân khách nếu là nhu cầu thì cần định nghĩa, chu kỳ có cơ hội quan sát và giải thích khác; không suy từ một đơn hàng hoặc lịch 30 ngày.

Màn hình còn 400000/response giống nhau chưa chứng minh nguồn chỉ ghi đúng hai khoản. Nếu replay ghi thêm 200000 thì tổng 700000/còn 200000 là actual sai cần xử lý trong quyền, không chờ buổi đánh giá lợi ích và không sửa expected. 500000 là tiền hoàn, chưa là tiền tiết kiệm hoặc ROI. Bài không hoàn tiền thật.

### 9.2. Fit-Gap: hai CRM, các thời điểm trả lời các câu hỏi khác

So sánh **hai phương án CRM**, giả lập CRM-A/CRM-B. Trong đánh giá lựa chọn, bộ tiêu chí và Fit-Gap có nguồn/phiên bản/evidence hỗ trợ quyết định phương án; chưa tự là lợi ích vận hành sau dùng. Hai bên cần cùng chuẩn nhu cầu, cấu hình/phiên bản và mức bằng chứng; không sửa nhu cầu để hợp bên ưa thích.

Prototype/mock do nhóm dựng chưa chứng minh năng lực sản phẩm thực; demo tốt chưa là UAT hoặc giá trị thực đã đạt. Chưa đủ đáp ứng/chi phí thì chưa chọn thắng. Nếu phương án được chọn và áp dụng về sau, lịch đánh giá kết quả cần mốc sử dụng, thay đổi dữ liệu/quyền/hành vi, chu kỳ công việc và câu hỏi giá trị tương ứng.

Không dùng ngày hoàn thành bảng Fit-Gap làm mốc mọi người đã dùng CRM. Không dùng số tính năng fit thay thời gian người dùng có cơ hội nhận lợi ích. Kết quả lựa chọn, nghiệm thu, áp dụng và đánh giá tác động cần được ghi đúng phạm vi; không có một ngày triển khai chung thay mọi mốc đó.

### 9.3. Nhà cung cấp: ba hồ sơ độc lập với CRM

Có **ba hồ sơ riêng**; bên chưa chứng minh đủ điều kiện phải loại trước chấm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện bắt buộc: chỉ NCC-1/NCC-3 vào chấm ở lần xét này. Giá/điểm không bù điều kiện chưa chứng minh; chưa có điểm/trọng số thì chưa xếp hai bên còn lại.

Điều kiện trước chấm phải được kiểm tra ở thời điểm đó, không đưa NCC-2 vào rồi hẹn đánh giá sau ký kết. Nếu được phép bổ sung/xét lại, giữ nguồn/bằng chứng/kết luận/phiên bản từng lần, không viết lại quá khứ thành đủ từ đầu. Không dùng hồ sơ/điểm CRM thay dữ liệu ba hồ sơ.

Nếu nhà cung cấp được chọn và bắt đầu cung cấp, đánh giá kết quả thực phải theo mốc dịch vụ/sản phẩm/chu kỳ có nghĩa và điều kiện hợp đồng được xác nhận. Kỳ đánh giá chất lượng cung cấp khác kỳ đánh giá quy trình lựa chọn; hồ sơ chấm xong chưa chứng minh hiệu quả sử dụng. Chưa có dữ kiện trong bài để đặt một SLA hay hạn đánh giá thật.

### 9.4. API giao hàng: nhận, xử lý, đối soát và kết quả có đồng hồ riêng

Đối soát theo mã vận đơn/mã sự kiện. Ví dụ **giả lập bổ sung**: nguồn xác nhận thứ tự nghiệp vụ E1→E2→E3 cho WB001, đích nhận E1,E3,E3,E2. Có bốn receipts/ba cặp khóa duy nhất; E3 trùng, E2 muộn; cuối chuỗi E2 đã có. Không suy thứ tự từ tên mã hoặc mạng nhận.

Kế hoạch cần mốc/nguồn nhận, trạng thái xử lý và kết quả/tác động. Đã thấy khóa chưa tự xong; bản trùng cần nối cùng công việc để tra/tiếp tục, không tạo thêm tác động. E2 cũ không được làm lùi vì tới sau E3; cùng khóa khác nội dung cần giải quyết xung đột theo hợp đồng.

Ngay sau E3 chưa thấy E2 không đủ gọi thất lạc; cần tập kỳ vọng, mốc/hạn theo dõi và đối soát hai bên đã được chốt. eventId rỗng trong một bản đã nhận là lỗi định danh khác sự kiện không tới. API 2xx xác nhận phạm vi lời hứa, chưa tự là nghiệp vụ xong. Một đánh giá theo lịch tháng không thay đối soát cần làm theo điều kiện sự kiện/hợp đồng.

Nếu sửa cơ chế nhận/gửi lại, ca đầu có thể kiểm tra hành vi trên chuỗi này, còn đánh giá giảm lỗi vận hành cần nhiều dữ liệu/phạm vi/cohort phù hợp. Giá trị cho công việc phía sau có độ trễ/nguồn riêng. Đề chưa cho nghĩa trạng thái/chính sách thông báo cụ thể, không tự gán E3 là Đã giao hoặc thêm điều kiện từ tình huống khác. Bài không gửi lại sự kiện thật.

## 10. Bài tập thực hành

Dùng dữ liệu giả lập, chỉ soạn kế hoạch/thẻ chỉ số/đề xuất. Không triển khai, thu thập dữ liệu, gửi yêu cầu hay giao dịch thật. Làm trước khi xem phần tự đối chiếu.

### Bài 1. Bốn đồng hồ và câu hỏi đúng lúc

Giả lập T0 deploy, TA nhóm A bắt đầu dùng sau T0, TB nhóm B áp dụng muộn hơn. Hồ sơ nhóm A có cả tác vụ bắt đầu nhanh, còn chờ và chưa biết; công việc phụ thuộc chỉ được xác nhận kết quả sau một chu kỳ riêng. Một người muốn họp đúng T0+30 ngày để chốt mọi lợi ích cho cả hai nhóm.

Lập bảng mốc kỹ thuật/áp dụng/kết quả/dữ liệu và giải thích câu hỏi nào có thể hỏi sớm, câu hỏi nào cần điều kiện theo dõi khác. Đề xuất lịch xem tình trạng và điều kiện kết luận; không tự đặt một số ngày chuẩn cho mọi lợi ích. Nếu thấy sai cấp ở ngày đầu, có chờ lịch 30 ngày không?

### Bài 2. Thẻ giá trị và lịch đánh giá phiếu

Dùng nhu cầu đúng cấp/giảm chờ và quy tắc tiền nguyên dương trước; tiền hợp lệ/MISSING trả bổ sung trước cấp; FULL/hợp lệ dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc. Viết một thẻ giá trị, ít nhất ba điểm kiểm tra có câu hỏi/nguồn/cohort/owner/việc tiếp theo và một giả định giữa chờ giảm với công việc phụ thuộc tốt hơn.

Với 0/MISSING, 12000000/MISSING, 19999999/FULL, 20000000/FULL và 12000000/chỉ có tệp/UNKNOWN, nêu expected đúng. Tách điều kiện bắt buộc với mục tiêu/điểm đánh giá có thể chờ thêm evidence. Không coi tạo tác vụ là duyệt xong hoặc chi tiền.

### Bài 3. Cohort chưa đủ trưởng thành

Dùng đúng cohort mười tác vụ phần 6.1: ba đã bắt đầu có chờ 20, 30, 40 phút; năm còn chờ có tuổi mở 60, 90, 120, 180, 240 phút; hai thiếu mốc/chưa rõ trạng thái. Người soạn muốn ghi “mean 30 phút, mọi tác vụ chờ không quá 40 phút, đã đạt lợi ích”.

Viết lại số liệu và giới hạn. Tới lịch xem lại mà chưa đủ điều kiện kết luận, cần làm gì? Nêu cách theo dõi tiếp cùng cohort, dữ liệu/phiên bản cần giữ và vì sao chưa được gọi nhóm chưa biết là đang mở hoặc 0.

### Bài 4. Mốc, cấp đầu và dữ liệu thiếu

Các tập độc lập:

- W1 vào 08:00/bắt đầu 08:30; W2 vào 08:10, xác nhận chờ lúc 11:00; W3 thiếu mốc bắt đầu/chưa rõ trạng thái.
- Hai mươi phiếu đủ điều kiện, 18 đủ log cấp đầu gồm 17 đúng/1 sai, 2 chưa biết.
- Một tác vụ vào 08:00, chuyển hệ thống 10:00, bắt đầu 10:30.

Tính đại lượng/tỷ lệ/bao phủ có thể báo, giữ phần chưa biết. Có dùng giờ nạp thay hàng đợi hoặc cấp sửa sau thay cấp đầu không? Nếu đổi định nghĩa sau triển khai, làm sao giữ khả năng so sánh? Có đủ để quy mọi chênh cho giải pháp không?

### Bài 5. Bàn giao và hành động khi chưa đạt

Đội dự án sắp kết thúc; owner một lợi ích chưa được điền. Tới điểm đánh giá, người dùng chưa có quyền nhận tác vụ, nguồn cũng không ghi mốc cần đo. Một người đề nghị dời lịch thêm ba tháng và ghi lợi ích sẽ đến sau.

Soạn dòng kế hoạch/biên bản tình trạng với quan sát/giả thuyết/việc cần làm, owner dữ liệu/giá trị/vận hành/đánh giá, điều kiện/kỳ xem lại và lựa chọn quyết định trong quyền. Phân biệt thiếu áp dụng, thiếu dữ liệu, chưa đủ thời gian và kết quả đo được không đạt. Có tự động cần thêm tính năng hoặc đào tạo mọi người không?

### Bài 6. Các ca độc lập

**a. Hoàn tiền.** Đơn 900000, hai ý định 300000/200000, thứ hai trùng. Tính expected tổng/còn lại khi đã xác nhận; nêu điểm cần kiểm tra ngay và câu hỏi giá trị cần kỳ/nguồn riêng. Không dùng ngưỡng phiếu làm quyền hoàn.

**b. Fit-Gap.** Hai CRM-A/CRM-B chỉ có mock/prototype một phần, thiếu đáp ứng/chi phí. Phân biệt thời điểm đánh giá lựa chọn và giá trị sau áp dụng; có chọn thắng/ghi toàn bộ fit không?

**c. Nhà cung cấp.** Ba hồ sơ độc lập CRM; NCC-1/NCC-3 chứng minh đủ, NCC-2 chưa chứng minh điều kiện bắt buộc. Có đưa NCC-2 vào chấm rồi hẹn đánh giá sau không? Chưa điểm/trọng số có xếp hai bên không? Mốc chấm hồ sơ có thay mốc đánh giá cung cấp thực không?

**d. API.** Nguồn xác nhận E1→E2→E3/WB001, nhận E1,E3,E3,E2. Đếm receipts/khóa duy nhất, chỉ trùng/muộn/thiếu cuối và nêu bằng chứng trước gọi thất lạc. Lịch tháng có thay điều kiện đối soát nguồn–đích không? API nhận có tự là tác động hoàn tất không?

## 11. Gợi ý tự đối chiếu

Các gợi ý là expected của bài giả lập, không là actual hay quyết định thật. Một lịch khác vẫn phù hợp nếu có cơ sở từ cơ chế, chu kỳ, dữ liệu, câu hỏi và quyền được giao.

### 11.1. Đối chiếu Bài 1

T0 chỉ mốc kỹ thuật. TA/TB là mốc áp dụng của từng nhóm, có thể không cùng ngày hoặc cùng mức sử dụng. Kết quả trực tiếp cần thời gian để công việc đi qua hàng đợi; công việc phụ thuộc có chu kỳ riêng. Dữ liệu còn có mốc xảy ra/ghi/cập nhật/trích và giới hạn nguồn. T0+30 ngày không tự đại diện một độ trưởng thành chung cho cả hai nhóm.

Có thể kiểm tra nguồn/quyền/bản trước áp dụng, theo dõi điều kiện đúng từ phát sinh đầu, xem việc áp dụng/nhiệm vụ sau khoảng phù hợp và đánh giá outcome trên cohort đủ thời gian với phần mở/chưa biết. Kỳ công việc phụ thuộc và duy trì giá trị cần câu hỏi/nguồn riêng. Mốc lịch giúp tổ chức xem tình trạng; điều kiện dữ liệu quyết định kết luận nào được phép.

Không đợi 30 ngày để xử lý sai cấp được xác nhận. Ca sai cần bằng chứng và cơ chế xử lý/khắc phục trong quyền, còn phạm vi ảnh hưởng rộng hơn cần điều tra. Một ca đúng hoặc không thấy lỗi trong kỳ ngắn cũng chưa chứng minh mọi kết quả/tác động đã đạt.

### 11.2. Đối chiếu Bài 2

Thẻ giá trị có thể hướng tới đúng cấp/ít chuyển lại và chờ phù hợp, nối tới công việc phụ thuộc ít trễ. Cần phạm vi nhóm/kênh/bản/mốc áp dụng, cơ chế/giả định, chỉ số/baseline/target ứng viên, nguồn/cohort/mốc cắt, độ bao phủ và người nhận hành động. Owner giá trị vẫn cần sau dự án; người phân tích/nguồn dữ liệu có thể khác owner đó.

Ba điểm phù hợp có thể là trước TA xác minh nguồn/phép đo và điều kiện; sớm sau áp dụng xem người dùng thực sự nhận việc/cơ chế; khi cohort có thời gian quan sát xem chờ/sai cấp và phần mở. Nếu hỏi lợi ích công việc phụ thuộc, thêm điểm theo chu kỳ và nguồn tương ứng. Những mốc tuần ở ví dụ là đề xuất, không tự SLA.

Giả định giữa chờ giảm và lợi ích rộng hơn: duyệt phiếu là một nguyên nhân có ý nghĩa của trễ việc, bước sau đủ năng lực và quyết định giữ chất lượng. Cần liên kết công việc–phiếu và xem nguyên nhân khác, không chỉ số phút trong hàng đợi.

Expected: 0/MISSING xử lý tiền sai trước/chưa cấp; 12000000/MISSING trả bổ sung trước cấp; 19999999/FULL trưởng bộ phận; 20000000/FULL giám đốc. Có tệp/UNKNOWN chưa là FULL, theo cơ chế xác minh được chốt; hướng chờ xác minh là đề xuất, khác MISSING đã xác nhận. Tạo tác vụ đúng cấp chưa là được duyệt hoặc chi tiền. Những điều kiện bắt buộc không được bỏ để mục tiêu tốc độ hoặc lịch lợi ích đạt.

### 11.3. Đối chiếu Bài 3

Ba tác vụ đã bắt đầu có tổng chờ 90 phút, mean 30 phút trên đúng ba ca. Năm còn chờ có các tuổi mở đã cho, trong đó có 240 phút, nên không nói mọi tác vụ chờ không quá 40. Hai chưa biết trạng thái/mốc cần xác minh; không tự là còn mở hoặc 0. Chưa có mean chờ đã kết thúc cho cả mười.

Báo trạng thái tại mốc, phần đủ bằng chứng, cơ hội quan sát và giới hạn. Có thể theo dõi tiếp cùng cohort tới mốc phù hợp và thu/đối soát hai trường hợp thiếu; mỗi bản phân tích giữ dữ kiện tới mốc và quan hệ với bản trước. Khi năm tác vụ mở bắt đầu, bổ sung mốc của chính chúng, không cộng thành năm đối tượng mới. Bản báo cáo sau không viết ngược kết quả mới vào snapshot cũ như đã biết lúc đó.

Nếu công việc chưa có đủ thời gian, cần xem tiếp với lý do; nếu đã chờ quá điều kiện cần quan tâm thì đó có thể là tín hiệu phân tích sớm, không được bỏ khỏi mẫu. Nếu không có nguồn mốc, chờ thêm tự nó không giải quyết; cần sửa khả năng quan sát. Lịch hẹn tới vẫn phải báo tình trạng/việc tiếp theo, không gán lợi ích đạt cho đủ tiến độ.

### 11.4. Đối chiếu Bài 4

W1 có chờ kết thúc 30 phút; W2 có tuổi mở 170 phút lúc 11:00/chưa có chờ kết thúc; W3 chưa biết. Không trộn tuổi mở vào mean chờ kết thúc hoặc gán mốc thiếu thành 0. Hai mươi phiếu có sai cấp quan sát 1/18≈5.56%, bao phủ 18/20=90%, toàn 20 chưa xác định. Không lấy 1/20 vì hai thiếu log chưa chắc đúng; mẫu số 0 không tự là 0% lỗi.

Tác vụ vào 08:00, chuyển 10:00, bắt đầu 10:30 có chờ 150 phút theo định nghĩa giữ mốc gốc, không 30 từ giờ chuyển. Cấp sửa sau không xóa sai đầu; dữ kiện đổi hợp lệ cần bản/lịch sử để phân biệt. Người quyết định sai quyền hoặc phiếu không đủ điều kiện vẫn định tuyến là vấn đề riêng, không để ngoài mẫu số rồi quên.

Định nghĩa đổi cần bản/lý do/hiệu lực; tính lại từ nguồn tin cậy khi có thể hoặc báo khác nghĩa/giới hạn, không tự tạo dữ kiện. Baseline/actual khác nhau chưa tự là phần thay đổi do riêng giải pháp; cần thiết kế/bối cảnh/cơ chế và dữ liệu phù hợp. Các số giả lập chưa chứng minh giá trị thực.

### 11.5. Đối chiếu Bài 5

Ghi quan sát người dùng chưa có quyền và thiếu nguồn mốc, phạm vi/bản/nhóm bị ảnh hưởng, chưa kết luận do không muốn dùng hoặc phần mềm không hữu ích. Cần chủ quyền/nghiệp vụ giải quyết quyền theo chính sách; chủ dữ liệu/chỉ số giải quyết nguồn/khóa/mốc; vận hành nhận hỗ trợ và issue; owner giá trị/người có quyền quyết định nhận lựa chọn tiếp theo. Người đánh giá/phân tích và nguồn lực sau dự án phải được ghi rõ.

Chưa áp dụng đủ nghĩa là cơ chế chưa hoạt động đủ; thiếu dữ liệu nghĩa là chưa biết kết quả; chưa đủ thời gian nghĩa là công việc chưa có cơ hội tạo kết quả; đủ dữ liệu nhưng không đạt là kết quả thực cần phân tích. Không gộp chúng thành lợi ích sẽ tới sau hoặc chỉ dời ba tháng không người nhận. Mốc xem lại phải gắn việc/dữ kiện cần có và hành động khi chưa đạt.

Có thể khôi phục dữ liệu từ nguồn tin cậy, sửa ghi nhận/quyền, thử nhiệm vụ hoặc xem lại giả định/phạm vi theo bằng chứng. Không tự thêm tính năng/đào tạo mọi người khi chưa xác minh nguyên nhân. Việc đã được giao và đủ điều kiện thì tiếp tục; phần mở rộng/tác động ngoài quyền cần quyết định đúng trách nhiệm, không tạo cổng xin lại cho mọi dòng kế hoạch.

### 11.6. Đối chiếu Bài 6

**a. Hoàn tiền:** expected tổng 500000/còn 400000 sau hai khoản thành công, bản trùng không khoản thứ ba. Từ tác động đầu phải kiểm tra ý định/nội dung/lần, giao dịch nguồn/trạng thái/số dư và không lặp; không chờ lịch lợi ích để sửa một khoản lặp đã rõ. Cùng tiền không tự là trùng; cùng mã khác nội dung cần hợp đồng; nguồn đã hoàn mà phía gọi chưa biết cần tra/đối soát trước retry. Đánh giá tỷ lệ lỗi vận hành hoặc công sức cần kỳ/cohort phù hợp; giữ chân khách/giá trị kinh tế có nguồn/chu kỳ/giải thích khác, không suy từ một đơn. 500000 chưa là tiền tiết kiệm, ngưỡng phiếu không là quyền hoàn. Không hoàn thật.

**b. Fit-Gap:** hai CRM vẫn là hai phương án. Đánh giá lựa chọn dùng tiêu chí/evidence khả năng theo sản phẩm/cấu hình/phiên bản, mock/prototype chỉ phần mô phỏng. Chưa đủ đáp ứng/chi phí thì chưa toàn bộ fit/chọn thắng; không đổi nhu cầu theo bên ưa thích. Giá trị sau áp dụng có mốc dùng/chu kỳ/câu hỏi riêng, không lấy ngày hoàn thành bảng Fit-Gap làm mốc mọi người dùng CRM hoặc số chức năng làm lợi ích vận hành.

**c. Nhà cung cấp:** NCC-2 chưa chứng minh đủ phải loại trước chấm, chỉ NCC-1/NCC-3 vào chấm; giá/điểm không bù, chưa điểm/trọng số thì chưa xếp hai bên. Không đưa vào rồi hẹn sau đánh giá điều kiện trước. Bổ sung/xét lại nếu được phép giữ nguồn/bằng chứng/kết luận/phiên bản từng lần; ca độc lập CRM. Chấm hồ sơ khác đánh giá cung cấp thực sau bắt đầu dịch vụ theo chu kỳ/phạm vi/hợp đồng, chưa có SLA thật từ bài.

**d. API:** bốn receipts/ba cặp khóa duy nhất, E3 trùng/E2 muộn theo nguồn, cuối chuỗi E2 có rồi. Cần tập kỳ vọng, mốc/hạn và đối soát nguồn–đích trước gọi thất lạc; eventId rỗng trong bản nhận là lỗi dữ liệu khác. Nhận/2xx theo hợp đồng chưa tự xử lý/tác động xong; đã thấy khóa cũng chưa xong, cần nối trạng thái cùng công việc. Không để E2 cũ làm lùi chỉ vì tới sau hoặc cùng khóa khác nội dung bị ghi đè tùy ý. Lịch tháng không thay cơ chế đối soát theo điều kiện; đánh giá giá trị rộng cần dữ liệu/kỳ riêng. Đề chưa cho trạng thái/chính sách thông báo cụ thể thì không tự thêm.

## 12. Những lỗi thường gặp khi hẹn đánh giá sau triển khai

| Lỗi | Cách sửa kế hoạch |
|---|---|
| Một mốc 30/90 ngày để chốt mọi lợi ích | gắn câu hỏi với áp dụng, cơ chế, chu kỳ và dữ liệu đủ điều kiện |
| Ngày deploy là ngày mọi người đã dùng | giữ mốc áp dụng theo nhóm/cohort, mức thực dùng và phiên bản |
| Đến lịch thì phải ghi lợi ích đạt | báo tình trạng/giới hạn và việc tiếp theo, không thay actual bằng target |
| Chỉ chờ thêm khi quyền/nguồn mốc còn thiếu | giao đúng việc khắc phục, owner và điểm kiểm tra |
| Chỉ lấy hồ sơ đã xong sớm | giữ phần mở/tuổi tồn/chưa biết và thời gian theo dõi cohort |
| Cohort kỳ sau chưa đủ cơ hội nhưng so như đã kết thúc | dùng cách chọn/quan sát tương ứng hoặc nêu giới hạn |
| Hồ sơ mở hoặc log thiếu gán 0/đúng | giữ trạng thái chưa biết, số ca/độ bao phủ và nguồn đối soát |
| UAT/đã bàn giao được dùng như lợi ích vận hành | tách bằng chứng readiness, áp dụng, kết quả và giá trị rộng |
| Sai cấp/hoàn trùng chờ buổi đánh giá cuối kỳ | xử lý điều kiện bắt buộc theo cơ chế ngay khi được xác nhận |
| Tạo tác vụ là đã duyệt, nhận API là giao dịch xong | định nghĩa mức hoàn tất và quan sát nơi tạo tác động |
| Đổi hệ thống đặt lại mốc chờ/cấp đầu | giữ lịch sử/dữ kiện/bản và liên kết tác vụ/lần |
| Trước–sau tốt lên tự là do giải pháp | chuẩn bị thiết kế/cơ chế/bối cảnh và giới hạn khẳng định |
| Giảm phút chờ tự thành tiền đã tiết kiệm | tách chờ/công sức/năng lực/cost, ước tính khác actual |
| Dời mốc/hạ target không lưu lý do | quản lý bản/phạm vi/hiệu lực, giữ quyết định và actual trước |
| Dự án đóng nên không còn owner lợi ích | bàn giao người nhận, dữ liệu/quyền và nguồn lực sau dự án |
| Một proxy được cộng thành nhiều lợi ích | kiểm tra đường tạo giá trị và tránh tính hai lần |
| Kết quả tổng tốt che nhóm bị ảnh hưởng xấu | phân nhóm có nghĩa, giữ cỡ tập/bao phủ và tác động ngoài dự kiến |
| Lịch đánh giá trở thành cổng hỏi lại mọi thao tác | dùng đúng quyền/điều kiện đã giao, chỉ xem lại phần cần quyết định mới |

Một kế hoạch đánh giá dùng được chỉ ra khi nào từng câu hỏi có thể trả lời, bằng chứng nào phải được ghi từ trước, ai nhận hành động và điều gì còn chưa đủ để kết luận. Nhờ đó nhóm theo dõi giá trị liên tục và xử lý đúng lúc, thay vì chờ một ngày kỷ niệm triển khai rồi cố gom mọi thay đổi thành thành công của giải pháp.
