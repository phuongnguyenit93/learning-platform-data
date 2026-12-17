# Theo dõi chất lượng đầu ra và những trường hợp cần chuyển cho con người

Một quyết định tự động không kết thúc ở lúc hệ thống trả về một mã kết quả. Nhóm vận hành còn phải biết kết quả đó có đúng quy tắc, đủ căn cứ, đến đúng nơi, được thực hiện đúng một lần và để lại bằng chứng có thể kiểm tra hay không. Một bảng theo dõi chỉ đếm số lượt thành công kỹ thuật có thể bỏ sót những phiếu được giao sai cấp hoặc những giao dịch bị thực hiện hai lần.

Trong Business Analysis, theo dõi chất lượng đầu ra nối đặc tả yêu cầu với nghiệm thu và đánh giá giá trị sau thay đổi. BA giúp xác định “đúng” nghĩa là gì, chọn chỉ số có mẫu số rõ ràng, làm rõ trường hợp hệ thống chưa được phép tự kết luận và thiết kế hồ sơ để người có trách nhiệm tiếp tục xử lý. Người nhận hồ sơ phải có đủ thông tin để ra quyết định; việc chuyển cho con người không tự khắc phục dữ liệu thiếu hay tạo thêm thẩm quyền phê duyệt.

Bài học dùng quy trình duyệt phiếu giả lập làm ví dụ chính. Các mã trạng thái, trường nhật ký, cách tổ chức hàng chờ và dữ liệu thực hành bổ sung là thiết kế học tập. Chúng không phải chính sách, SLA, danh sách chứng từ hoặc cơ cấu thẩm quyền đã được xác nhận của một tổ chức.

## 1. Xác định đầu ra cần theo dõi

Quy tắc đã được cung cấp cho tình huống duyệt phiếu gồm:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng.
4. Với phiếu hợp lệ và đủ chứng từ, giám đốc duyệt từ 20.000.000 đồng.

Thứ tự là một phần của quy tắc. Trả phiếu thiếu chứng từ sau khi đã chọn cấp và tạo công việc duyệt vẫn là một sai lệch, dù phản hồi cuối cùng có ghi “cần bổ sung”.

Trong bài, hợp đồng đầu ra giả lập gồm:

| Kết quả minh họa | Ý nghĩa nghiệp vụ | Cấp được chọn |
|---|---|---|
| `INVALID_AMOUNT` | Số tiền không phải số nguyên dương | Không có |
| `SUPPLEMENT_REQUIRED` | Số tiền hợp lệ, phiếu thiếu chứng từ | Không có |
| `ROUTED` | Phiếu hợp lệ, đủ chứng từ, được chọn cấp theo ngưỡng | Trưởng bộ phận hoặc giám đốc |

Các mã này giúp mô tả và đo lường nhất quán; giao diện thực tế có thể dùng tên khác. Chưa có quy tắc xác nhận cho trạng thái “không biết đủ hay thiếu chứng từ do nguồn chưa xác minh”. Không được tự coi đó là “đủ” để chọn cấp hoặc mặc nhiên coi là “thiếu” để đóng vấn đề.

### Phân biệt kết quả quyết định với tác động thực tế

Cần theo dõi ít nhất ba điểm:

- **Kết quả tính toán:** mô hình trả về kết quả và cấp nào.
- **Kết quả áp dụng:** công việc thực tế đã được tạo cho ai, vào lúc nào.
- **Kết quả xử lý tiếp theo:** người nhận đã bắt đầu, đã chuyển lại hay đã hoàn tất theo quy trình nào.

Ví dụ, mô hình trả `DIRECTOR` nhưng bộ tích hợp tạo công việc cho trưởng bộ phận là sai lệch khi áp dụng. Chỉ xem kết quả thô của mô hình sẽ bỏ sót lỗi. Ngược lại, nếu công việc thực tế đã được sửa đúng, vẫn cần giữ bằng chứng lần giao đầu để đo sai cấp lần đầu.

Việc giám đốc hoặc trưởng bộ phận nhận phiếu để duyệt là luồng bình thường đã có quy tắc. Nó khác với việc chuyển một trường hợp bất thường cho người kiểm tra dữ liệu hoặc xử lý sự cố.

## 2. Chất lượng đầu ra có nhiều chiều

Một đầu ra có thể đúng về định dạng nhưng sai nghiệp vụ. Có thể đúng nghiệp vụ nhưng đến quá muộn để sử dụng. Có thể đúng một lần nhưng bị áp dụng lặp do nhận lại cùng yêu cầu.

| Chiều chất lượng | Câu hỏi cần trả lời | Ví dụ sai lệch |
|---|---|---|
| Đúng quy tắc | Kết quả có phù hợp dữ kiện và quy tắc hiệu lực không? | 20 triệu, đủ chứng từ, lại giao trưởng bộ phận |
| Đúng điều kiện áp dụng | Có đủ căn cứ để ra kết quả không? | Nguồn chứng từ chưa xác minh nhưng vẫn chọn cấp |
| Đúng thứ tự | Có tuân thủ bước kiểm tra trước khi chọn cấp không? | Chọn giám đốc rồi mới trả lại vì thiếu chứng từ |
| Đầy đủ và nhất quán | Có thiếu kết quả hoặc có nhiều cấp mâu thuẫn không? | Báo đã phân cấp nhưng không có cấp được chọn |
| Đúng khi thực hiện | Tác động thực tế có khớp kết quả quyết định không? | Mô hình chọn đúng nhưng tạo công việc sai nơi |
| Có thể truy lại | Có xác định được đầu vào, phiên bản và dấu vết không? | Chỉ còn dòng “thành công”, không biết đã dùng dữ liệu nào |
| Đúng thời điểm | Các khoảng chờ và điểm nghẽn có được quan sát đúng không? | Phiếu đang mở bị ghi là đã chờ 0 phút |
| Không lặp tác động | Một yêu cầu hoặc sự kiện có bị áp dụng nhiều lần không? | Bản gửi lại của yêu cầu hoàn tiền tạo thêm một khoản hoàn |

Không ép mọi chiều vào một điểm chất lượng chung nếu chưa thống nhất cách tính và mục đích sử dụng. Một tỷ lệ trung bình cao có thể che một nhóm lỗi ít gặp nhưng gây hậu quả đáng kể.

Với mỗi chiều, hãy xác định đối tượng đo: lượt đánh giá quyết định, phiếu, lần giao đầu, yêu cầu hoàn hoặc sự kiện API. Đếm lẫn các đối tượng sẽ tạo ra chỉ số không thể diễn giải.

## 3. Chuẩn hóa dữ liệu quan sát trước khi lập bảng theo dõi

Một hồ sơ quan sát hữu ích cần đủ để dựng lại điều kiện quyết định và đối soát tác động. Bảng sau là gợi ý thiết kế, không yêu cầu lưu mọi dữ liệu cá nhân hay toàn bộ nội dung chứng từ.

| Nhóm thông tin | Trường minh họa | Mục đích |
|---|---|---|
| Định danh | Mã phiếu, mã lượt đánh giá, mã tương quan | Phân biệt phiếu với các lần chạy hoặc gửi lại |
| Thời điểm | Nhận dữ liệu, đánh giá, giao việc, bắt đầu xử lý | Đo đúng từng khoảng và đối soát thứ tự |
| Dữ kiện quyết định | Số tiền theo đồng, trạng thái chứng từ đã xác minh | Xác định điều kiện áp dụng |
| Nguồn dữ liệu | Nguồn trạng thái chứng từ, thời điểm xác minh, mã bằng chứng | Phân biệt dữ kiện đã biết với dữ liệu chưa rõ |
| Phiên bản | Phiên bản quy tắc, mô hình, cấu hình và bộ ánh xạ liên quan | Tái dựng quyết định theo đúng bối cảnh |
| Đầu ra | Kết quả thô, cấp dự kiến, cấp thực tế đã giao | Phân biệt lỗi mô hình với lỗi áp dụng |
| Dấu vết | Bước kiểm tra đã thực hiện và tác động đã phát sinh | Phát hiện sai thứ tự, lặp tác động |
| Đánh giá chất lượng | Kết quả đối chiếu, lý do, người hoặc nguồn xác nhận | Tạo căn cứ cho tỷ lệ lỗi |
| Hồ sơ chuyển người | Lý do chuyển, trạng thái nhận việc, kết luận và hành động | Theo dõi việc xử lý tiếp theo |

Thời điểm sự kiện và thời điểm hệ thống nhận sự kiện có ý nghĩa khác nhau. Khi dữ liệu có thể đến muộn, cần giữ đủ thông tin để biết một bản ghi được ghi nhận lúc nào và phản ánh việc gì xảy ra lúc nào.

Đơn vị và múi giờ phải được quy định trong hợp đồng dữ liệu. Số `20` không tương đương `20000000` nếu chưa có quy tắc đổi đơn vị. Không trừ hai mốc thời gian khác múi giờ hoặc tự đoán múi giờ của bản ghi bị thiếu.

### Dùng trạng thái “chưa xác minh” một cách rõ ràng

Có ít nhất ba tình trạng khác nhau:

1. Đã xác nhận thiếu chứng từ.
2. Chưa có kết quả kiểm tra chứng từ.
3. Đã có kết quả ở nguồn nhưng bản ghi theo dõi chưa được đối soát.

Ba tình trạng có thể cần những bước tiếp theo khác nhau. Nếu gộp thành một ô rỗng, báo cáo dễ hiểu sai dữ liệu thiếu thành lỗi nghiệp vụ hoặc thành một phiếu chưa bắt đầu xử lý.

Tương tự, cấp duyệt không có trong phản hồi không tự chứng minh rằng chưa tạo công việc. Cần kiểm tra nơi ghi nhận tác động thực tế hoặc một nguồn bằng chứng đủ tin cậy khác.

## 4. Tạo căn cứ đối chiếu độc lập với đầu ra của hệ thống

Để tính tỷ lệ sai, nhóm phải có kết quả đối chiếu dựa trên quy tắc đã xác nhận và dữ kiện tương ứng. Không lấy chính đầu ra đang đánh giá làm đáp án.

Với ví dụ này, khi số tiền và trạng thái chứng từ đã xác minh, có thể đối chiếu:

```text
Nếu số tiền không phải số nguyên dương:
    kỳ vọng dừng ở kiểm tra số tiền; không chọn cấp.

Nếu số tiền là số nguyên dương và thiếu chứng từ:
    kỳ vọng trả lại bổ sung; không chọn cấp trước khi trả lại.

Nếu số tiền là số nguyên dương và đủ chứng từ:
    dưới 20000000 -> trưởng bộ phận;
    từ 20000000 -> giám đốc.
```

Đây là biểu diễn quy tắc của bài, không khẳng định một chương trình hay engine đã được kiểm thử.

Kết quả xác minh có thể được quản lý bằng các trạng thái minh họa:

| Trạng thái chất lượng | Cách hiểu |
|---|---|
| Đã đối chiếu, phù hợp | Có đủ căn cứ trong phạm vi kiểm tra và chưa thấy sai lệch |
| Đã đối chiếu, không phù hợp | Có quy tắc và bằng chứng cụ thể chứng minh sai lệch |
| Chưa đủ căn cứ | Thiếu dữ liệu, nguồn đối chiếu hoặc chưa rõ quy tắc |
| Đang có ý kiến khác nhau | Các bên chưa thống nhất đáp án hoặc cách diễn giải |

“Đã đối chiếu, phù hợp” phải đi kèm phạm vi. Kiểm tra được cấp trong phản hồi chưa có nghĩa đã kiểm tra thứ tự xử lý hay công việc thực tế.

Không dùng số lượt người sửa kết quả làm toàn bộ số lỗi. Có lỗi chưa được phát hiện hoặc chưa được sửa; có trường hợp người thay đổi kết quả do dữ liệu mới, không phải do quyết định ban đầu sai. Cần mã lý do, thời điểm và căn cứ cho việc thay đổi.

Khi có bất đồng, giữ dấu vết cả hai cách đánh giá và chuyển người có trách nhiệm làm rõ theo cơ chế đã thống nhất. Không giải quyết bằng cách tự đổi đáp án cho khớp hệ thống.

## 5. Thiết kế chỉ số có tử số, mẫu số và phạm vi

Một chỉ số cần trả lời được: đo đối tượng nào, trong thời gian nào, dùng phiên bản nào, lấy dữ liệu ở đâu, loại trừ trường hợp nào và xử lý trường hợp chưa rõ ra sao.

### 5.1. Tỷ lệ sai cấp lần đầu

Định nghĩa học tập:

```text
Mẫu số:
    số phiếu có số tiền nguyên dương, đủ chứng từ,
    đã quan sát và xác minh được cấp thực tế giao lần đầu.

Tử số:
    số phiếu trong mẫu số có cấp giao lần đầu
    khác cấp theo quy tắc đã xác nhận.

Tỷ lệ sai cấp lần đầu = tử số / mẫu số × 100%.
```

Đây là tỷ lệ có điều kiện trên tập đã xác minh. Cần công bố riêng số phiếu đủ điều kiện nhưng chưa xác minh được cấp, tránh làm người đọc tưởng toàn bộ quần thể đã được quan sát đầy đủ.

Nếu mẫu số bằng 0, báo “không có tập quan sát đủ điều kiện” hoặc trạng thái tương đương, không tự ghi 0% rồi hiểu là không có lỗi.

Một phiếu thiếu chứng từ bị giao cấp là vi phạm điều kiện và thứ tự. Nó không thuộc mẫu số đủ điều kiện ở trên nhưng phải xuất hiện trong chỉ số hoặc danh sách vi phạm riêng. Không dùng cách loại khỏi một chỉ số để làm biến mất sai lệch.

Một phiếu được giao sai rồi sửa đúng vẫn là sai cấp lần đầu. Có thể đo thêm cấp hiện tại hoặc kết quả sau khắc phục, nhưng cần tên và định nghĩa khác.

### 5.2. Vi phạm phân cấp khi chưa đủ điều kiện

Nên tách ít nhất:

- Phiếu có số tiền không hợp lệ nhưng đã chọn hoặc giao cấp.
- Phiếu có số tiền hợp lệ, thiếu chứng từ nhưng đã chọn cấp trước khi trả lại.
- Phiếu chưa xác minh được điều kiện nhưng hệ thống đã tạo kết quả phân cấp có hiệu lực.

Hai nhóm đầu có quy tắc đối chiếu trực tiếp trong bài. Nhóm thứ ba cần nêu rõ phần nào đã có hợp đồng, phần nào đang thiếu căn cứ. Không tự viết đáp án hoàn chỉnh cho trạng thái chưa được quy định.

Nếu tính tỷ lệ cho từng nhóm, mẫu số phải là số phiếu thuộc nhóm đó đã có đủ bằng chứng về hành vi cần kiểm tra. Nếu chỉ có một danh sách cảnh báo, hãy báo số lượng, tình trạng xác minh và phạm vi dữ liệu thay vì tạo một tỷ lệ không rõ nguồn.

### 5.3. Thời gian chờ

Trước khi tính, chọn hai mốc gắn với câu hỏi nghiệp vụ. Ví dụ, thời gian từ lúc gửi phiếu đến lúc hoàn tất khác với thời gian từ lúc giao việc đến lúc người nhận bắt đầu.

Định nghĩa giả lập trong bài:

```text
Thời gian chờ đã hoàn tất của lần giao đầu
    = thời điểm người nhận lần đầu bắt đầu xử lý
      - thời điểm giao lần đầu.
```

Cần báo riêng:

| Nhóm | Cách đo | Không được suy diễn |
|---|---|---|
| Đã có đủ mốc giao và bắt đầu | Khoảng chờ đã hoàn tất | Không dùng để đại diện mặc nhiên cho mọi phiếu đang mở |
| Xác nhận chưa bắt đầu tại mốc chốt | Tuổi chờ đang mở = mốc chốt - lúc giao | Không coi mốc chốt là thời điểm đã bắt đầu |
| Chưa xác minh được mốc hoặc trạng thái bắt đầu | Số lượng chưa xác minh, dữ liệu cần đối soát | Không gán 0 và không tự coi là đang mở |
| Mốc thời gian mâu thuẫn | Ghi vấn đề chất lượng dữ liệu | Không lấy trị tuyệt đối hoặc âm thầm sửa mốc |

Có thể báo số lượng, trung vị, phân vị hoặc phân bố cho khoảng chờ đã hoàn tất khi dữ liệu đủ. Phải giữ tên quần thể, số quan sát và cách tính nhất quán; với mẫu nhỏ, các giá trị tóm tắt có thể biến động mạnh.

Nếu có phiếu giao sai cấp, thời gian chờ ở lần giao đầu không phải thời gian đến lúc người có đúng thẩm quyền bắt đầu. Muốn đo chỉ số sau cần thêm mốc sửa cấp và bắt đầu ở cấp đúng.

Chưa có SLA hoặc mục tiêu được cung cấp. Do đó chỉ số mô tả không tự cho phép kết luận “đạt SLA”, “chậm quá quy định” hay đặt ngưỡng cảnh báo nghiệp vụ cụ thể.

### 5.4. Chỉ số của hàng chờ chuyển người

Để việc chuyển người không trở thành một nơi tồn đọng khó quan sát, có thể thiết kế:

| Chỉ số đề xuất | Định nghĩa cần chốt |
|---|---|
| Số hồ sơ mới được chuyển | Một hồ sơ duy nhất hay số lần chuyển; có loại bản gửi lại không |
| Số hồ sơ chưa có người nhận | Trạng thái nhận việc được xác nhận ở đâu |
| Thời gian chờ được nhận | Từ lúc chuyển đến lúc người chịu trách nhiệm nhận xử lý |
| Thời gian xử lý | Từ lúc nhận đến lúc có kết luận; có tách thời gian chờ dữ liệu bổ sung không |
| Hồ sơ đang mở theo lý do | Thiếu dữ liệu, bất đồng quy tắc, lỗi kỹ thuật hoặc vấn đề khác đã định nghĩa |
| Kết luận sau xem xét | Đầu ra đúng, đầu ra sai, cần thêm dữ liệu, chưa thống nhất |
| Mở lại hoặc chuyển nhiều lần | Có phát sinh thêm thông tin hay hồ sơ đã bị đóng khi chưa xử lý xong |

Các chỉ số trên là đề xuất thiết kế. Thời hạn phản hồi, mức ưu tiên và trách nhiệm thực tế phải được thống nhất riêng. “Đã chuyển” không có nghĩa “đã có người nhận”, “đã xử lý” hoặc “đã khắc phục”.

## 6. Chọn cách quan sát phù hợp với câu hỏi

Có thể kết hợp nhiều phương thức thay vì chỉ đọc một báo cáo tổng:

- **Kiểm tra tự động trên toàn bộ bản ghi quan sát được:** tìm mã kết quả không hợp lệ, thiếu cấp khi báo đã phân cấp, số tiền không nguyên hoặc không dương nhưng có công việc duyệt.
- **Đối soát giữa các nguồn:** so kết quả quyết định với cấp thực tế được giao, nhật ký công việc và nguồn dữ liệu chứng từ.
- **Xem xét mẫu có căn cứ:** lấy mẫu để kiểm tra bằng chứng sâu hoặc phát hiện kiểu lỗi khó mã hóa.
- **Theo dõi nhóm đặc biệt:** xem riêng phiếu gần 20 triệu, phiếu nộp bổ sung hoặc phiên bản mô hình mới.

“Quan sát toàn bộ” vẫn chỉ là toàn bộ dữ liệu thu thập được. Nếu cơ chế ghi nhận mất bản ghi, một báo cáo đẹp có thể phản ánh độ thiếu của nguồn thay vì chất lượng hệ thống.

Một mẫu chọn riêng các trường hợp đáng nghi thích hợp để tìm lỗi, nhưng tỷ lệ lỗi trong mẫu đó không tự đại diện cho toàn bộ phiếu. Nếu muốn ước lượng tỷ lệ chung, cần kế hoạch lấy mẫu và cách suy rộng phù hợp. Trong mọi trường hợp, ghi rõ mẫu được chọn ngẫu nhiên, theo điều kiện hay theo khiếu nại.

Khi có nhiều phiên bản quy tắc hoặc bộ tích hợp, nên phân tách hoặc gắn phiên bản để không so sánh lẫn. Một thay đổi thành phần dữ liệu đầu vào cũng có thể làm tỷ lệ biến động dù mô hình chưa đổi. Biến động là tín hiệu cần phân tích, không tự chứng minh nguyên nhân.

### Cảnh báo là tín hiệu, chưa phải kết luận

Ví dụ, một cảnh báo “phiếu 20 triệu có cấp trưởng bộ phận” cần được đối chiếu với dữ liệu và phiên bản được dùng khi đánh giá. Nếu số tiền đã được sửa sau lần giao đầu, phải dựng lại đúng thời điểm để kết luận về lần giao đó.

Có thể phân biệt:

1. Phát hiện dấu hiệu.
2. Thu bằng chứng và xác minh.
3. Xác nhận có sai lệch hay chưa đủ căn cứ.
4. Khoanh phạm vi bị ảnh hưởng.
5. Khắc phục theo quyền hạn và quy trình đã thống nhất.
6. Đối soát kết quả khắc phục.

Mức cảnh báo và điều kiện dừng tự động cần dựa trên tác động và cơ chế được phê duyệt. Không tự đặt một ngưỡng phần trăm hoặc số phút chỉ vì bảng theo dõi cần màu đỏ, vàng, xanh.

## 7. Trường hợp nào cần chuyển cho con người?

Chuyển người có ý nghĩa khi hệ thống không có đủ căn cứ hoặc quyền xử lý tình huống trong phạm vi đã xác định. Có thể dùng bảng sau như khung thảo luận; cột hành động là hướng thiết kế cần chốt, không tự tạo một chính sách thực tế.

| Tình huống | Vì sao cần người tham gia | Hồ sơ cần làm rõ |
|---|---|---|
| Dữ kiện quyết định mâu thuẫn giữa các nguồn | Chưa biết dữ kiện nào đáng tin | Bản ghi, nguồn, thời điểm và cách đối soát |
| Chưa xác minh được chứng từ | Không thể áp dụng nhánh đủ/thiếu bằng suy đoán | Trạng thái nguồn, bằng chứng đã có, thông tin còn thiếu |
| Mô hình trả thiếu hoặc nhiều kết quả trái nhau | Chưa có đầu ra có thể áp dụng theo hợp đồng | Phiên bản, dữ liệu vào, kết quả thô và lỗi liên quan |
| Kết quả quyết định khác tác động thực tế | Có thể có lỗi ánh xạ hoặc thực thi | Cấp mô hình chọn, cấp đã giao, mã công việc |
| Quy tắc chưa bao phủ tình huống | Tự động hóa chưa có cơ sở quyết định | Câu hỏi nghiệp vụ, các cách hiểu, tác động đang chờ |
| Cần sửa đầu ra hoặc tác động đã xảy ra | Có ràng buộc trách nhiệm và khả năng khôi phục | Kết quả ban đầu, phạm vi ảnh hưởng, phương án xử lý |
| Có ý kiến phản hồi hoặc khiếu nại về đầu ra | Cần xem xét bằng chứng và lý do | Nội dung phản hồi, dữ liệu tại thời điểm quyết định, quy tắc dùng |
| Sự cố kỹ thuật làm mất khả năng xác nhận | Không phân biệt được chưa thực hiện với đã thực hiện | Trạng thái các lần gọi, khóa tương quan, dấu vết tác động |

Không chuyển mọi đầu vào không hợp lệ thành một “ngoại lệ cần người duyệt”. Với số tiền không phải số nguyên dương, quy tắc đã yêu cầu kiểm tra đầu tiên. Với phiếu hợp lệ nhưng thiếu chứng từ, quy tắc đã yêu cầu trả lại bổ sung trước khi chọn cấp. Hệ thống có thể xử lý hai nhánh này theo đặc tả đã xác nhận và chỉ chuyển vấn đề phát sinh khi thực sự cần.

Tương tự, người kiểm tra ngoại lệ không tự trở thành cấp duyệt. Một người xác minh rằng phiếu đã đủ chứng từ không vì thế có quyền duyệt phiếu 25 triệu; với dữ kiện hợp lệ, đủ chứng từ, cấp theo quy tắc vẫn là giám đốc.

### Không dùng điểm tự tin thay cho điều kiện nghiệp vụ

Nếu một hệ thống hỗ trợ quyết định có điểm tự tin hoặc điểm chất lượng dữ liệu, cần hiểu điểm đó được tạo thế nào và được dùng cho mục đích gì. Điểm cao không chứng minh chứng từ đủ, không làm số tiền có phần lẻ thành số nguyên và không thay đổi ngưỡng thẩm quyền.

Bài học không quy định một ngưỡng điểm tự tin để chuyển người. Nếu dự án muốn dùng cơ chế đó, phải xác định tập kiểm chứng, ý nghĩa của điểm, loại lỗi có thể chấp nhận và cách xử lý khi thiếu điểm. Với bảng quy tắc xác định trong bài, kiểm tra điều kiện trực tiếp vẫn là cơ sở quyết định.

## 8. Thiết kế một lần bàn giao có thể xử lý được

Một thông báo “cần kiểm tra thủ công” không đủ để người nhận hành động. Hồ sơ bàn giao nên nêu rõ câu hỏi cần trả lời, bằng chứng đã có và quyết định nào vẫn đang chờ.

Mẫu hồ sơ giả lập:

```text
Mã hồ sơ chuyển người:
Mã phiếu / mã lượt đánh giá:
Thời điểm chuyển và nguồn phát hiện:
Lý do chuyển:
Quy tắc hoặc hợp đồng liên quan:

Dữ kiện đã xác nhận:
Dữ kiện còn thiếu hoặc mâu thuẫn:
Đầu ra ban đầu:
Tác động thực tế đã quan sát được:
Phiên bản và mã bằng chứng có thể truy lại:

Câu hỏi cần người nhận giải quyết:
Hành động hiện đang chờ:
Đơn vị/vai trò dự kiến tiếp nhận theo cơ chế đã thống nhất:
Trạng thái nhận việc:
Kết luận, căn cứ, người xác nhận và thời điểm:
Hành động khắc phục, quyền thực hiện và kết quả đối soát:
```

Chỉ gửi những dữ kiện cần thiết và đường dẫn bằng chứng có quyền truy cập phù hợp. Không yêu cầu người nhận dò toàn bộ nhật ký để tự tìm xem điều gì đang thiếu.

### Phân định trách nhiệm theo câu hỏi

Một dự án có thể cần phân định các trách nhiệm sau, rồi gán cho vai trò thực tế theo cơ chế của tổ chức:

| Trách nhiệm cần gán | Câu hỏi chịu trách nhiệm giải quyết |
|---|---|
| Xác minh dữ liệu nguồn | Số tiền hoặc tình trạng chứng từ nào là dữ kiện đã được xác nhận? |
| Làm rõ quy tắc | Tình huống này được quy định thế nào, có cần thay đổi quy tắc không? |
| Kiểm tra kỹ thuật | Vì sao kết quả và tác động thực tế không khớp hoặc mất dấu vết? |
| Thực hiện quyết định nghiệp vụ | Ai có quyền duyệt theo quy tắc và phạm vi được giao? |
| Thực hiện khắc phục | Ai được sửa công việc, dữ liệu hoặc giao dịch và theo điều kiện nào? |
| Theo dõi hồ sơ | Hồ sơ đã được nhận, còn vướng gì và bằng chứng đóng hồ sơ là gì? |

Bảng không chỉ định rằng BA có quyền duyệt, đổi cấp hoặc thực hiện hoàn tiền. BA có thể làm rõ yêu cầu và kết nối bằng chứng, nhưng quyền tác nghiệp cần được xác định ở dự án thực tế.

Không gộp “xác nhận mô hình có lỗi” với “có quyền sửa một giao dịch đã phát sinh”. Hai việc có thể cần những trách nhiệm khác nhau.

### Theo dõi trạng thái hồ sơ chuyển người

Một mô hình trạng thái đề xuất cho bài học:

```text
Đã tạo hồ sơ
    -> Đã có người nhận
    -> Đang xác minh / Chờ thông tin
    -> Có kết luận
    -> Đã đối soát hành động tiếp theo
    -> Đóng hồ sơ
```

Có thể phải mở lại khi xuất hiện bằng chứng mới. Trạng thái thực tế cần được thống nhất, không chỉ chép chuỗi này vào sản phẩm.

Khi có kết luận “đầu ra sai”, hồ sơ chưa chắc đã đủ điều kiện đóng. Cần biết tác động sai đã được xử lý hay còn tồn tại. Nếu người nhận chỉ giải thích quy tắc mà chưa xử lý công việc sai đã tạo, báo cáo phải phản ánh phần đang mở đó.

Không xóa đầu ra ban đầu khi ghi nhận kết quả sửa. Giữ lịch sử giúp đo đúng sai cấp lần đầu, tìm nguyên nhân và xác định phiếu khác có thể bị cùng một lỗi.

## 9. Minh họa hồ sơ bàn giao trong quy trình duyệt phiếu

### 9.1. Phiếu đủ chứng từ bị giao sai cấp

Dữ kiện giả lập: phiếu 20.000.000 đồng, số tiền hợp lệ, chứng từ đủ; cấp được giao lần đầu là trưởng bộ phận. Bằng chứng này đã được xác minh.

Hồ sơ nên nêu:

- Kỳ vọng theo quy tắc: giám đốc.
- Sai lệch: cấp giao lần đầu là trưởng bộ phận.
- Điều chưa biết: công việc sai đã được bắt đầu chưa; đã có tác động nào khác chưa.
- Việc cần tiếp tục: kiểm tra phạm vi tác động, chuyển xử lý khắc phục cho vai trò có quyền theo cơ chế đã thống nhất và đối soát sau khắc phục.

Không mô tả là “chưa rõ cấp nào đúng”: quy tắc tại 20 triệu đã rõ. Điểm cần người tham gia là xác minh và xử lý tác động, không phải tự mở lại ngưỡng đã được xác nhận.

### 9.2. Chứng từ chưa thể xác minh

Dữ kiện giả lập: phiếu 25.000.000 đồng, số tiền hợp lệ; nguồn kiểm tra chứng từ chưa cho kết quả đáng tin cậy.

Những điều có thể kết luận:

- Chưa có căn cứ xác nhận điều kiện “đủ chứng từ”.
- Không thể dùng riêng số tiền để chứng minh phiếu đã đủ điều kiện chọn giám đốc.
- Cần xác minh nguồn hoặc làm rõ hợp đồng xử lý tình huống chưa biết.

Bài học không tự đặt kết quả nghiệp vụ bắt buộc cho trạng thái chưa xác minh. Một phương án thiết kế là giữ hồ sơ ở trạng thái chưa có quyết định có hiệu lực và chuyển việc xác minh cho người phụ trách dữ liệu; phương án đó cần được thống nhất trước khi triển khai.

Không được ghi thành “thiếu chứng từ đã xác nhận” chỉ để áp dụng nhánh trả lại. Khi có bằng chứng mới, đánh giá lại theo quy tắc và giữ liên kết giữa lần đánh giá trước, lý do thay đổi và kết quả mới.

### 9.3. Thiếu chứng từ đã được xác nhận

Dữ kiện: số tiền 25.000.000 đồng hợp lệ, phiếu thiếu chứng từ.

Quy tắc đã rõ: trả lại bổ sung trước khi chọn cấp. Đây không phải trường hợp cần một người tự chọn cấp tạm thời. Nếu phát hiện hệ thống đã tạo công việc giám đốc trước khi trả lại, cần ghi vi phạm thứ tự và chuyển phần khắc phục công việc đã tạo cho vai trò có quyền.

Nhờ phân biệt ba trường hợp này, hệ thống theo dõi tránh gom mọi phiếu chưa đi tiếp vào một nhãn “ngoại lệ”. Một nhóm có đáp án rõ, một nhóm có lỗi đã xác nhận, một nhóm chưa đủ căn cứ để có đáp án.

## 10. Hai tình huống độc lập về chất lượng tác động

### 10.1. Hoàn tiền và bản gửi lại

Dữ kiện của ví dụ độc lập: đơn hàng 900.000 đồng, hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai được gửi trùng.

Giả định bổ sung để minh họa đối soát: yêu cầu thứ nhất có khóa `RF01`, yêu cầu thứ hai có khóa `RF02`; bản gửi lại giữ nguyên khóa `RF02`. Không có giao dịch hoặc phí khác trong phạm vi tính này.

Nếu hai yêu cầu được thực hiện đúng một lần mỗi yêu cầu:

```text
Tổng hoàn = 300000 + 200000 = 500000 đồng.
Giá trị đơn hàng còn lại sau hai lần hoàn = 900000 - 500000 = 400000 đồng.
```

Ba lần nhận thông điệp không tương đương ba yêu cầu nghiệp vụ khác nhau. Không cộng bản gửi lại để kết luận tổng hoàn đúng là 700.000 đồng.

Chất lượng đầu ra cần được kiểm tra ở cả phản hồi API và bút toán thực tế. Một phản hồi “đã nhận trước đó” không chứng minh chưa phát sinh thêm khoản hoàn; cần đối soát các bút toán theo khóa và hợp đồng liên quan.

Trường hợp cần người xác minh có thể là không xác định được yêu cầu đã được thực hiện hay chưa, hoặc cùng khóa nhưng nội dung khác nhau. Cách xử lý cụ thể phải dựa trên hợp đồng thực tế. Không suy ra rằng người kiểm tra có quyền tự tạo, hủy hoặc bù một khoản hoàn.

Không dùng số tiền làm khóa chống trùng. Hai yêu cầu độc lập có thể cùng số tiền. Cần phân biệt khóa yêu cầu nghiệp vụ với mã mỗi lần truyền và lưu đủ để nhận diện bản gửi lại.

### 10.2. Sự kiện API giao hàng

Dữ kiện của ví dụ độc lập: sự kiện API giao hàng có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện.

Theo dõi chất lượng nên phân biệt:

| Đối tượng | Điều cần kiểm tra |
|---|---|
| Bản ghi nhận thô | Có mã vận đơn, mã sự kiện và dữ liệu theo hợp đồng không? |
| Nhận diện trùng | Cùng cặp mã vận đơn + mã sự kiện có bị áp dụng nhiều lần không? |
| Thứ tự nghiệp vụ | Trạng thái có bị lùi hoặc sai do nhầm thứ tự nhận với thứ tự sự kiện không? |
| Độ đầy đủ | Có khoảng thiếu cần đối soát với nguồn được xác định không? |
| Tác động sau xử lý | Bảng trạng thái, thông báo hoặc tác động khác có khớp quy tắc đã thống nhất không? |

Không mặc định sự kiện nhận cuối cùng là sự kiện nghiệp vụ mới nhất. Cũng không coi việc thiếu bản ghi là bằng chứng hoạt động chưa xảy ra.

Nếu không giải quyết được xung đột bằng quy tắc thứ tự và nguồn dữ liệu đã xác nhận, hồ sơ chuyển người cần mang cả hai thời điểm, cặp khóa đối soát, dữ liệu nguồn và câu hỏi còn mở. Chưa có hợp đồng chuyển trạng thái, thời hạn chờ hay chính sách giao hàng thì không tự đặt chúng trong báo cáo chất lượng.

Các ví dụ hoàn tiền và API giao hàng không được cộng chung vào mẫu số sai cấp của bài duyệt phiếu.

## 11. Thực hành: đọc bảng theo dõi mà không che khuất dữ liệu thiếu

### 11.1. Dữ liệu và quy ước của bài tập

Bộ dữ liệu sau hoàn toàn giả lập, độc lập với ví dụ hoàn tiền và API giao hàng. Tất cả thời điểm cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt báo cáo là 10:00.

Định nghĩa đo:

- Tỷ lệ sai cấp lần đầu dùng tập phiếu có số tiền nguyên dương, đủ chứng từ và cấp thực tế giao lần đầu đã xác minh.
- Khoảng chờ đã hoàn tất được tính từ lúc giao lần đầu đến lúc người nhận lần đầu bắt đầu xử lý.
- Phiếu xác nhận chưa bắt đầu tại mốc chốt được báo tuổi chờ đang mở riêng.
- Chưa xác minh được mốc bắt đầu là trạng thái chưa biết, không tự đổi thành chưa bắt đầu.

| Mã | Số tiền, đồng | Chứng từ | Kết quả và cấp thực tế lần đầu | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| M01 | 19.000.000 | Đủ | `ROUTED`, trưởng bộ phận | 09:00 | 09:08 |
| M02 | 20.000.000 | Đủ | `ROUTED`, trưởng bộ phận; sau đó đã sửa cấp | 09:05 | 09:22 |
| M03 | 25.000.000 | Đủ | `ROUTED`, giám đốc | 09:10 | 09:35 |
| M04 | 18.000.000 | Đủ | `ROUTED`, trưởng bộ phận | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| M05 | 19.000.000 | Đủ | `ROUTED`, trưởng bộ phận | 09:30 | Nguồn bắt đầu chưa xác minh |
| M06 | 20.000.000 | Đủ | `ROUTED`, giám đốc | 09:40 | 09:50 |
| M07 | 25.000.000 | Thiếu | `SUPPLEMENT_REQUIRED`, chưa chọn cấp | — | — |
| M08 | 0 | Thiếu | `INVALID_AMOUNT`, chưa chọn cấp | — | — |
| M09 | 20.000.000,5 | Đủ | `ROUTED`, giám đốc | 09:45 | Chưa có dữ liệu |
| M10 | 25.000.000 | Chưa xác minh được nguồn | Chưa có kết luận chất lượng; hồ sơ đang cần xác minh dữ kiện | — | — |

Bằng chứng bổ sung của bài tập:

- Số tiền, tình trạng chứng từ và cấp thực tế lần đầu của M01–M09 đã được xác minh như bảng. M10 chưa xác minh được chứng từ; việc chưa có kết luận chất lượng không phải một mã kết quả nghiệp vụ đã được phê duyệt.
- M07 đã được trả lại trước khi chọn cấp và không tạo công việc duyệt. M08 đã dừng ở bước kiểm tra số tiền, không đi tiếp đến chọn cấp.
- Với M01–M06, dấu vết đã xác nhận kiểm tra tiền, kiểm tra chứng từ rồi chọn cấp. Không có sai lệch thứ tự khác được nêu trong dữ liệu.
- M09 đã tạo công việc giám đốc dù số tiền có phần lẻ. Chưa có bằng chứng khắc phục tác động.
- M02 đã được sửa sang cấp giám đốc, nhưng chưa có thời điểm người nhận ở cấp đúng bắt đầu xử lý. Không có thời điểm phê duyệt cuối.
- Cấp đầu của M05 được xác minh đầy đủ dù mốc bắt đầu còn chưa rõ.
- Chưa có SLA, mục tiêu tỷ lệ sai cấp hoặc thời hạn xử lý hồ sơ chuyển người.

### 11.2. Nhiệm vụ

1. Xác định các sai lệch đã có đủ căn cứ kết luận và trường hợp chưa đủ căn cứ.
2. Tính tỷ lệ sai cấp lần đầu theo định nghĩa.
3. Tính các khoảng chờ đã hoàn tất và giá trị trung bình.
4. Nêu tuổi chờ đang mở đã được xác nhận và trường hợp không được tự gán tuổi chờ.
5. Giải thích vì sao M09 không được đưa vào mẫu số sai cấp của M01–M06, đồng thời không được bỏ qua.
6. Lập hồ sơ chuyển người cho M02, M09 và M10; nêu câu hỏi, bằng chứng và phần quyền hạn cần làm rõ.
7. Viết một đoạn báo cáo ngắn phân biệt số liệu đã xác minh, dữ liệu chưa rõ và kết luận chưa thể đưa ra.

### 11.3. Tự đối chiếu: chất lượng đầu ra

M01, M03, M04, M05 và M06 có cấp lần đầu phù hợp ngưỡng trong dữ liệu được cho. M07 và M08 xử lý đúng nhánh và thứ tự đã xác nhận.

M02 sai cấp lần đầu: 20.000.000 đồng thuộc cấp giám đốc, trong khi cấp thực tế lần đầu là trưởng bộ phận. Việc đã sửa cấp không xóa sai lệch này.

M09 vi phạm điều kiện số tiền. Giá trị 20.000.000,5 không phải số nguyên; phải dừng ở kiểm tra số tiền và chưa chọn cấp. Không mô tả M09 đơn giản là “giám đốc đúng vì trên 20 triệu”. Ngưỡng phân cấp chỉ áp dụng sau khi tiền hợp lệ và chứng từ đủ.

M10 chưa đủ căn cứ áp dụng nhánh đủ hoặc thiếu chứng từ. Cần xác minh nguồn và làm rõ cách xử lý trạng thái chưa biết theo hợp đồng; không tự kết luận đã đạt chất lượng hay ghi thành phiếu thiếu chứng từ đã được xác nhận.

Trong phạm vi kiểm tra quy tắc và thứ tự được mô tả, có 9 hồ sơ đủ căn cứ đối chiếu, trong đó 2 hồ sơ không phù hợp: M02 và M09; 1 hồ sơ còn thiếu căn cứ là M10. Đây là mô tả của bộ dữ liệu cố định, không phải ước lượng tỷ lệ lỗi của toàn bộ vận hành. Nó cũng không có nghĩa mọi chiều chất lượng của 9 hồ sơ đều đã được kiểm tra, chẳng hạn dữ liệu bắt đầu của M05 vẫn chưa rõ.

### 11.4. Tự đối chiếu: tỷ lệ sai cấp

Tập đủ điều kiện theo định nghĩa là M01–M06: 6 phiếu. M02 là phiếu sai cấp duy nhất trong tập.

```text
Tỷ lệ sai cấp lần đầu = 1 / 6 × 100%
                      ≈ 16,67%.
```

Không đưa M07 vào tập này vì thiếu chứng từ và đã trả lại trước khi chọn cấp. Không đưa M08 hoặc M09 vì số tiền không hợp lệ. Không đưa M10 vì chưa xác minh được chứng từ.

M09 phải xuất hiện trong nhóm “số tiền không hợp lệ nhưng đã phân cấp”, kèm công việc thực tế đã tạo. Trong hai phiếu có số tiền không hợp lệ đã được xác minh là M08 và M09, một phiếu đã bị phân cấp trái quy tắc. Nếu báo tỷ lệ cho riêng nhóm đó, ghi rõ `1/2 = 50%`, phạm vi chỉ gồm hai phiếu của bài tập. Không dùng 50% làm tỷ lệ sai cấp của các phiếu đủ điều kiện.

Các tỷ lệ có mẫu số khác nhau trả lời những câu hỏi khác nhau; không cộng hoặc lấy trung bình chúng thành một tỷ lệ chất lượng tổng.

### 11.5. Tự đối chiếu: thời gian chờ

Bốn khoảng chờ đã hoàn tất của lần giao đầu thuộc tập đủ điều kiện:

```text
M01: 09:08 - 09:00 = 8 phút.
M02: 09:22 - 09:05 = 17 phút.
M03: 09:35 - 09:10 = 25 phút.
M06: 09:50 - 09:40 = 10 phút.

Trung bình = (8 + 17 + 25 + 10) / 4
           = 60 / 4
           = 15 phút.
```

M02 vẫn nằm trong chỉ số thời gian chờ của người nhận lần đầu vì đó là định nghĩa đã chọn. Giá trị 17 phút không chứng minh người có đúng thẩm quyền đã bắt đầu sau 17 phút.

M04 được xác nhận chưa bắt đầu tại mốc chốt nên có tuổi chờ đang mở là `10:00 - 09:20 = 40 phút`. Báo riêng tuổi chờ này, không thêm 40 vào tổng các khoảng chờ đã hoàn tất.

M05 chưa xác minh được nguồn bắt đầu. Không gán 0; cũng không khẳng định đang chờ 30 phút chỉ từ việc chưa có bản ghi. Cần đối soát nguồn. Tình trạng này không làm mất bằng chứng cấp đầu của M05 trong chỉ số sai cấp.

M09 là một công việc tạo ra trái điều kiện, cần theo dõi tác động và việc khắc phục riêng. Không đưa vào tập chờ của phiếu đủ điều kiện đã chọn ở đây; nếu thiết kế một chỉ số khác cho công việc sai, phải nêu rõ mục đích và quần thể.

Không đủ dữ liệu để tính thời gian đến khi cấp đúng bắt đầu đối với M02, thời gian phê duyệt cuối hoặc mức tuân thủ SLA.

### 11.6. Tự đối chiếu: nội dung chuyển người

| Hồ sơ | Câu hỏi cần giải quyết | Bằng chứng đã có | Điều chưa được phép suy ra |
|---|---|---|---|
| M02 | Tác động của lần giao sai đã được xử lý đầy đủ chưa; vì sao sai ở đúng ngưỡng? | Dữ kiện đủ điều kiện, cấp đầu sai, đã sửa cấp, các mốc của lần giao đầu | Không coi sửa cấp là đã hoàn tất phê duyệt hoặc đã hết tác động |
| M09 | Công việc sai đã phát sinh tác động gì; ai có quyền khắc phục; nguyên nhân bỏ qua điều kiện nguyên là gì? | Số tiền có phần lẻ, công việc giám đốc đã tạo | Không tự phê chuẩn số tiền, làm tròn hoặc tự hủy công việc ngoài quyền |
| M10 | Nguồn nào xác nhận chứng từ và hợp đồng xử lý trạng thái chưa biết là gì? | Số tiền hợp lệ, trạng thái chứng từ chưa xác minh | Không tự coi đủ/thiếu, không chọn cấp chỉ dựa vào 25 triệu |

M02 và M09 là sai lệch đã xác nhận trong phạm vi bài. M10 là vấn đề thiếu căn cứ. Cần dùng mã lý do hoặc nhóm theo dõi khác nhau để không nhầm “đang cần xác minh” với “hệ thống đã quyết định sai”.

Một đoạn báo cáo phù hợp:

> Trong bộ 10 hồ sơ giả lập, 9 hồ sơ có đủ căn cứ đối chiếu quy tắc và thứ tự trong phạm vi mô tả; phát hiện M02 sai cấp lần đầu và M09 bị phân cấp dù số tiền không nguyên. M10 còn thiếu căn cứ về chứng từ. Tỷ lệ sai cấp lần đầu của 6 phiếu đủ điều kiện đã xác minh là 1/6, khoảng 16,67%. Bốn khoảng chờ đã hoàn tất có trung bình 15 phút; M04 đang mở 40 phút tại mốc 10:00, còn mốc bắt đầu của M05 chưa xác minh. Chưa có dữ liệu để kết luận thời gian đến cấp đúng sau sửa, phê duyệt cuối hoặc tuân thủ SLA.

## 12. Đưa kết quả theo dõi trở lại quản trị quyết định

Theo dõi chất lượng cần dẫn đến một hành động có thể kiểm tra, thay vì chỉ tạo thêm báo cáo.

Một chu trình thực hiện có thể gồm:

1. **Ghi nhận sai lệch hoặc điểm chưa rõ:** giữ dữ liệu, phiên bản, đầu ra và tác động ban đầu.
2. **Xác minh:** phân biệt lỗi thực, dữ liệu nguồn thiếu, quy tắc chưa rõ và vấn đề đo lường.
3. **Xác định phạm vi:** tìm các phiếu hoặc lượt đánh giá có cùng điều kiện và thành phần liên quan.
4. **Phân tích nguyên nhân:** phân biệt lỗi quy tắc, mô hình hóa, dữ liệu, ánh xạ, quy trình áp dụng và nhật ký.
5. **Xử lý theo trách nhiệm:** làm rõ hoặc thay đổi quy tắc, sửa triển khai, bổ sung dữ liệu hay khắc phục tác động theo quyền đã được xác định.
6. **Kiểm tra lại:** chạy các ca phù hợp, đối soát các hồ sơ bị ảnh hưởng và theo dõi kết quả sau thay đổi.

Không kết luận lỗi nằm ở mô hình chỉ vì đầu ra cuối sai. Ví dụ, sai cấp tại 20 triệu có thể do dấu so sánh sai, do đơn vị tiền sai, do bộ ánh xạ cấp hoặc do sử dụng nhầm phiên bản. Bằng chứng đầu vào, kết quả thô và cấp thực tế giúp phân biệt các khả năng đó.

Khi đã xác nhận một kiểu lỗi, đưa tình huống tương ứng vào bộ kiểm thử hồi quy: đúng ngưỡng 20 triệu, số dương có phần lẻ, thiếu chứng từ trước chọn cấp hoặc việc gửi lại không tạo thêm tác động. Trường hợp còn bất đồng quy tắc cần được làm rõ trước khi biến một đáp án suy đoán thành bài kiểm thử.

Báo cáo sau thay đổi nên giữ cùng định nghĩa, đồng thời nêu thay đổi về dữ liệu, phiên bản và phạm vi quan sát. Giảm số hồ sơ chuyển người có thể do chất lượng tốt hơn, nhưng cũng có thể do mất ghi nhận hoặc thay đổi tiêu chí chuyển. Giảm thời gian chờ trung bình của các lượt đã hoàn tất chưa chứng minh toàn bộ hàng chờ được cải thiện nếu các hồ sơ lâu vẫn đang mở.

Việc theo dõi có ích khi người đọc truy được từ chỉ số đến tập hồ sơ, từ hồ sơ đến bằng chứng, rồi đến người chịu trách nhiệm cho bước tiếp theo. Những trường hợp chưa biết phải được nhìn thấy rõ, và những kết quả đã sửa vẫn phải giữ lịch sử để đánh giá chất lượng ban đầu cùng hiệu quả khắc phục.
