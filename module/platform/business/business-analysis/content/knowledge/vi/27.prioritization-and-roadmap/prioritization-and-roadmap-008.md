# Xây dựng roadmap gắn với mục tiêu thay vì chỉ danh sách tính năng

## 1. Roadmap cần giải thích tổ chức muốn thay đổi điều gì

Một roadmap chỉ ghi “quý này làm biểu mẫu, quý sau làm báo cáo, tiếp theo thêm thông báo” cho biết một số việc dự định xây. Nó chưa giải thích vấn đề nào cần giải quyết, vì sao thứ tự đó hợp lý, kết quả nào được coi là thành công và khi nào nên đổi hướng.

Roadmap gắn với mục tiêu mô tả các kết quả tổ chức muốn đạt theo thời gian hoặc theo mức sẵn sàng. Tính năng, thay đổi quy trình, dữ liệu và trách nhiệm là những cách thực hiện giả thuyết để đạt kết quả đó. Chúng vẫn cần được mô tả và quản lý, nhưng không phải bằng chứng rằng mục tiêu đã đạt.

Ví dụ, “có bảng điều khiển hàng chờ” là đầu ra. “Người phụ trách phát hiện và xử lý được phiếu chờ lâu trong phạm vi quyền” là một kết quả về hành vi. “Chờ giảm mà không tăng sai cấp hoặc bỏ sót phiếu khó” là một kết quả vận hành cần đo. Nếu bảng điều khiển được giao đủ nhưng người dùng không hành động hoặc dữ liệu sai nghĩa, roadmap chưa đạt mục tiêu chỉ bằng việc đánh dấu tính năng hoàn thành.

Sau bài học, người học có thể:

- Phân biệt đầu ra, thay đổi hành vi, kết quả vận hành và giá trị.
- Viết mục tiêu có đối tượng, chỉ số, đường cơ sở, điều kiện và người chịu trách nhiệm.
- Nối mục tiêu với giả thuyết, hạng mục và phép kiểm chứng.
- Tổ chức roadmap theo kết quả cùng mức bằng chứng và phụ thuộc.
- Giữ điều kiện nghiệp vụ bắt buộc khi thay đổi cách thực hiện.
- Cập nhật roadmap khi học được điều mới, thay vì chỉ dời ngày của tính năng cũ.

**Tình huống học tập:** cải tiến quy trình duyệt phiếu chi phí có hỗ trợ hệ thống. Các khối lượng, số đo, mục tiêu số, vai trò và nhịp thực hiện bổ sung đều là giả định, không phải dữ liệu tổ chức hoặc kết quả triển khai thật. Bài không ghép ca hoàn tiền, CRM, ba nhà cung cấp hay API giao hàng vào cùng roadmap.

## 2. Phân biệt các lớp từ nhu cầu tới giá trị

| Lớp | Câu hỏi | Ví dụ trong luồng duyệt |
|---|---|---|
| Vấn đề hoặc cơ hội | Điều gì đang ảnh hưởng đến công việc? | Phiếu được giao sai cấp, người gửi khó biết đang chờ ai |
| Mục tiêu | Tình trạng nào muốn thay đổi cho ai? | Phiếu đủ điều kiện đến đúng cấp ngay lần đầu |
| Hành vi hoặc năng lực | Người hoặc hệ thống cần làm khác điều gì? | Kiểm tra đúng đầu vào, dùng danh mục người duyệt được quản lý |
| Giả thuyết giải pháp | Cách thực hiện nào có thể tạo thay đổi? | Bảng quy tắc và một luồng kiểm tra trước phân công |
| Đầu ra | Cần tạo hoặc thay đổi hiện vật gì? | Biểu mẫu, cấu hình, hướng dẫn, danh mục và dữ liệu sự kiện |
| Bằng chứng kết quả | Biết thành công bằng cách nào? | Cấp giao đầu, lịch sử sửa, tỷ lệ sai cấp và các ca biên |
| Giá trị | Vì sao kết quả đó có ích? | Ít sửa việc, trách nhiệm rõ hơn, giảm rủi ro sai thẩm quyền |

Các lớp có quan hệ nhưng không tự động suy ra nhau. Giao một biểu mẫu không chứng minh đầu vào đúng. Tỷ lệ sai cấp giảm chưa chứng minh tiết kiệm tiền nếu chưa biết công sức và khoản chi nào thay đổi.

Mục tiêu cũng không phải một tên tính năng viết lại bằng từ “nâng cao”. “Nâng cao trải nghiệm bằng thông báo” đã khóa một cách làm. Có thể viết “người gửi biết trạng thái và việc cần làm tiếp theo trong phạm vi được phép”, rồi khảo sát xem màn hình trạng thái, thông báo hay thay cách bàn giao phù hợp hơn.

Một roadmap có mục tiêu vẫn cần hạng mục cụ thể để đội làm việc. Điểm khác là mỗi hạng mục dẫn được về một kết quả và có cách xem lại nếu giả thuyết không đúng. Không phải bỏ hết tính năng khỏi tài liệu; cần đặt chúng đúng vai trò.

## 3. Roadmap, kế hoạch phát hành và backlog phục vụ quyết định khác nhau

| Hiện vật | Nội dung chính | Ví dụ |
|---|---|---|
| Roadmap | Kết quả hướng đến, lý do ưu tiên, điều kiện, mức chắc chắn và thời điểm xem lại | Trước hết có kiểm soát và dữ liệu đáng tin, sau đó thử cải thiện hàng chờ |
| Kế hoạch phát hành | Phạm vi cụ thể, người, lịch, phụ thuộc và điều kiện đưa vào dùng | Bộ kiểm tra và cấu hình nào có trong bản được chấp nhận |
| Backlog hoặc danh sách công việc | Các hạng mục đủ rõ để làm, thử hoặc làm rõ | Sửa kiểm tra số nguyên, thêm sự kiện bắt đầu, đối chiếu lịch sử |
| Kế hoạch đo lợi ích | Nguồn dữ liệu, tập phiếu, chỉ số, kỳ đo và chủ sở hữu | Đo sai cấp lần đầu và tuổi hàng chờ theo mốc chốt |

Roadmap không thay lịch chi tiết. Một phần ở “tiếp theo” chưa là cam kết ngày nếu phụ thuộc và nguồn lực chưa được xác nhận. Ngược lại, nếu có một hạn chót thật, phải nêu căn cứ và điều kiện, không giấu dưới một nhãn thời gian mơ hồ.

Có thể dùng “hiện tại – tiếp theo – về sau” khi phần xa chưa đủ bằng chứng. Cũng có thể dùng tháng hoặc quý khi quyết định cần mốc thời gian. Chọn cách biểu diễn phù hợp với thẩm quyền và mức thông tin; không dùng nhãn linh hoạt để né một cam kết đã được xác nhận.

Các hạng mục của một mục tiêu có thể trải nhiều đợt. Một hạng mục dữ liệu có thể hỗ trợ nhiều mục tiêu. Cần giữ liên kết, nhưng không đếm cùng một lợi ích thành nhiều lần chỉ vì một công việc nằm dưới nhiều dòng roadmap.

## 4. Giữ đúng các điều kiện nghiệp vụ của ca duyệt

Các dữ kiện phải được thực hiện:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**. Không chấp nhận 0, số âm hoặc phần thập phân; không làm tròn để hợp lệ hóa.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn hoặc tạo cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp hoặc giao vào hàng chờ chưa có nghĩa người có thẩm quyền đã duyệt. Bắt đầu xử lý cũng khác hoàn tất. Quy trình và dữ liệu phải phân biệt các sự kiện này.

Một roadmap có thể thay cách thực hiện để đạt mục tiêu, nhưng không tự thay các quy tắc bắt buộc. “Giảm chờ bằng cách bỏ kiểm tra chứng từ” không phải một thử nghiệm được chấp nhận theo dữ kiện bài. “Chọn cấp rồi trả lại khi thiếu chứng từ” cũng không tương đương kiểm tra đúng thứ tự.

Có thể phát triển hoặc thử kỹ thuật từng phần với dữ liệu giả lập. Nhưng một phần đã xây không được coi là luồng thật sẵn sàng khi kiểm soát còn thiếu. Trên roadmap nên ghi rõ mức kết quả: khám phá, bản thử, luồng đã kiểm tra hay vận hành trong phạm vi được phép.

Các giới hạn đó giúp mục tiêu không bị theo đuổi bằng cách làm sai nghiệp vụ. Không dùng số trung bình đẹp hoặc mức hài lòng tốt để bù duyệt sai thẩm quyền.

## 5. Định nghĩa chỉ số trước khi đặt mục tiêu số

### 5.1. Tỷ lệ sai cấp

**Tỷ lệ sai cấp = số phiếu đủ điều kiện bị giao sai cấp ở lần đầu / số phiếu đủ điều kiện đã được giao lần đầu.**

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ. Mỗi mã phiếu tính một lần. Sửa sang đúng cấp không xóa lỗi lần đầu. Phiếu không hợp lệ hoặc thiếu chứng từ mà vẫn bị giao là lỗi kiểm soát đầu vào, báo riêng và không nằm trong mẫu số trên. Mẫu số bằng 0 thì tỷ lệ chưa xác định, không ghi 0%.

Giữ cấp giao đầu và lịch sử là điều kiện để đo. Nếu chỉ lấy cấp hiện tại sau sửa, chỉ số có thể trông tốt hơn thực tế.

### 5.2. Thời gian chờ

**Chờ của phiếu đã bắt đầu = thời điểm bắt đầu xử lý thực tế − thời điểm giao vào hàng duyệt lần đầu.**

Khi sửa cấp, giữ mốc giao đầu để không làm mất phần chờ do phân công sai. Nếu đo từng chặng, định nghĩa chỉ số khác. Không dùng thời điểm hoàn tất thay bắt đầu.

Phiếu chưa bắt đầu cần báo số lượng và tuổi hàng chờ tại mốc chốt. Phiếu được xác nhận đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu, không phải chưa bắt đầu. Không gán hai trường hợp bằng 0. Phần lập phiếu và bổ sung chứng từ trước khi đủ điều kiện giao hàng chờ cần đo riêng nếu đánh giá toàn trình.

Chờ của hồ sơ không tự là phút lao động được giải phóng. Nếu muốn lượng hóa năng lực, cần thời gian thao tác thực tế và khả năng dùng phần thời gian giảm.

### 5.3. Chỉ số kết quả và chỉ số bảo vệ

Một mục tiêu giảm chờ nên đi kèm chỉ số bảo vệ để phát hiện cách đạt số đẹp nhưng làm xấu việc khác. Có thể theo dõi:

- Tuổi hàng chờ và số phiếu đủ điều kiện chưa bắt đầu.
- Tỷ lệ hoàn tất trên một cohort được chốt.
- Sai cấp, giao đầu vào chưa đủ điều kiện và dữ liệu thiếu.
- Trải nghiệm hoặc công việc bổ sung của các vai trò.

Không tự biến mọi chỉ số bảo vệ thành SLA. Ngưỡng cần có căn cứ và người xác nhận. Trong bài, các ngưỡng số đề xuất chỉ là dữ liệu để thực hành thiết kế roadmap.

## 6. Đường cơ sở giả lập cho việc xây roadmap

Bộ **B0** là một bản tóm tắt giả lập của một ngày, không phải dữ liệu đo thật. Cohort gồm **200 mã phiếu duy nhất gửi trong [08:00, 09:00)**, chốt lúc **10:00** cùng ngày. Dùng phút lịch. Không coi một cửa sổ này đại diện chắc chắn cho mọi ngày hoặc loại phiếu.

| Phân loại và kết quả B0 | Giá trị |
|---|---:|
| Toàn bộ phiếu trong cohort gửi | 200 |
| Số tiền không hợp lệ, chưa đủ điều kiện | 20 |
| Số tiền hợp lệ nhưng thiếu chứng từ | 30 |
| Đủ điều kiện và đã được giao lần đầu | 150 |
| Trong 150: sai cấp lần đầu | 12 |
| Trong 150: đã bắt đầu, có đủ mốc chờ | 120 |
| Tổng chờ của 120 phiếu có đủ mốc | 2.400 phút |
| Trong 150: xác nhận đã bắt đầu nhưng thiếu mốc | 2 |
| Trong 150: chưa bắt đầu tại mốc chốt | 28 |
| Tuổi hàng chờ lớn nhất trong 28 phiếu chưa bắt đầu | 95 phút |
| Hoàn tất tại mốc chốt trên toàn cohort gửi | 100 |
| Trong 50 phiếu chưa đủ điều kiện: vẫn bị giao cấp | 6 |

Giả định dữ liệu đầu vào đủ rõ để giữ các nhóm này riêng; 120 + 2 + 28 = 150. Sáu lỗi giao đầu vào chưa đủ điều kiện không được chuyển vào nhóm 150 để tính sai cấp. Các phiếu đã giao khi chưa đủ điều kiện chưa được coi là đã hoàn tất phê duyệt trong ví dụ.

Các số đo B0:

- Sai cấp: 12/150 = **8%**.
- Chờ trung bình của nhóm đã bắt đầu có đủ mốc: 2.400/120 = **20 phút**.
- Chưa bắt đầu trong nhóm đủ điều kiện đã giao: 28/150, xấp xỉ **18,67%**; tuổi lớn nhất 95 phút.
- Hoàn tất trên cohort gửi: 100/200 = **50%**.
- Thiếu mốc bắt đầu dù đã bắt đầu: 2 trên 122 phiếu được xác nhận đã bắt đầu; cần nêu tử số và mẫu số nếu báo tỷ lệ.
- Sáu trường hợp giao phiếu chưa đủ điều kiện là lỗi kiểm soát riêng.

Đây là các phép tính trên một bản tóm tắt giả lập, không phải bằng chứng rằng một giải pháp hoặc một nhóm người gây ra kết quả. Trước chốt mục tiêu thật, cần xem thêm các kỳ, cơ cấu, nguồn lực, cách ghi sự kiện và chất lượng dữ liệu. Không dùng 8% để ngoại suy tổn thất tiền năm hoặc dùng 20 phút làm thời gian nhân sự chắc chắn có thể tiết kiệm.

## 7. Chuyển danh sách tính năng thành các mục tiêu

Một danh sách đầu vào giả lập có thể là:

> Biểu mẫu mới; bảng quy tắc; danh mục người duyệt; bộ ghi sự kiện; báo cáo hàng chờ; thông báo; bộ lọc theo đơn vị.

Chưa biết thứ tự chỉ từ tên. Có thể nhóm lại theo kết quả:

| Mục tiêu đề xuất | Vấn đề hướng tới | Giả thuyết cách thực hiện | Chứng cứ cần có |
|---|---|---|---|
| M1. Chỉ phiếu đủ điều kiện đi vào phân cấp, và việc giao được đối chiếu đúng | Sáu phiếu đầu vào chưa đủ vẫn bị giao; thiếu mốc và có sai cấp | Kiểm tra theo thứ tự, danh mục được quản lý, lịch sử và sự kiện đúng | Ca đầu vào, luồng tích hợp, dữ liệu giao đầu và bắt đầu |
| M2. Phiếu đủ điều kiện đến đúng trách nhiệm ngay lần đầu | B0 có 12/150 giao sai cấp | Bảng quy tắc, trách nhiệm cập nhật người duyệt, hướng dẫn và kiểm tra biên | Tỷ lệ đúng mẫu số, lịch sử sửa, nguồn danh mục và ca ngưỡng |
| M3. Phiếu chờ lâu được phát hiện và xử lý mà không bỏ sót nhóm khó | Chờ trung bình 20 phút, còn 28 phiếu chưa bắt đầu | Thử cách phân công, hiển thị hàng chờ, phản hồi và hỗ trợ đúng vai trò | Chờ nhóm bắt đầu cùng số/tuổi chưa bắt đầu, hoàn tất và sai cấp |

M1, M2, M3 liên quan và có thể có phần thực hiện song song. Chia thành mục tiêu không có nghĩa được phép phát hành luồng thật sau M1 nhưng bỏ điều kiện phân cấp đúng của M2. Các kiểm soát nghiệp vụ tối thiểu cùng là điều kiện trước sử dụng; M2 còn là kết quả vận hành phải theo dõi sau đó.

Một hạng mục có thể góp nhiều mục tiêu. Danh mục người duyệt hỗ trợ M1–M2; dữ liệu sự kiện hỗ trợ kiểm chứng cả ba. Giữ liên kết để không đếm công sức hoặc lợi ích hai lần.

Tính năng thông báo chỉ là một giả thuyết cho M3 hoặc trải nghiệm người gửi. Nếu quan sát cho thấy người duyệt đã biết phiếu chờ nhưng không có khả năng xử lý, thêm thông báo chưa chắc giải quyết. Khi đó có thể cần thay trách nhiệm, hỗ trợ năng lực hoặc điều chỉnh cách phân công được phép.

## 8. Mục tiêu số cần có điều kiện và chủ sở hữu

Từ B0, bài đặt ra các **mục tiêu số ứng viên giả lập** để luyện thiết kế, chưa phải SLA hoặc cam kết đã được phê duyệt:

| Mục tiêu | Mức ứng viên | Điều kiện đọc kết quả |
|---|---|---|
| M1: kiểm soát đầu vào | Không có trường hợp không hợp lệ hoặc thiếu chứng từ bị chọn cấp trong bộ kiểm tra bắt buộc; quan sát riêng vi phạm trong vận hành | Đạt bộ thử không bảo đảm không có lỗi tương lai; mọi vi phạm thực phải xử lý |
| M1: chất lượng mốc | Không thiếu mốc với phiếu đã bắt đầu trong phạm vi nghiệm thu | Không bịa thời điểm cho phiếu chưa bắt đầu hoặc nguồn thiếu |
| M2: sai cấp vận hành | Từ nền tham khảo 8% hướng tới không quá 2% trong phạm vi pilot đã xác nhận | Cùng định nghĩa, mẫu số và phạm vi; không dùng tỷ lệ mục tiêu để chấp nhận sai quy tắc có chủ đích |
| M3: chờ nhóm bắt đầu | Từ 20 hướng tới không quá 15 phút | Không kết luận chỉ từ nhóm bắt đầu; kèm dữ liệu chờ và thiếu |
| M3: chỉ số bảo vệ | Không tăng tỷ lệ chưa bắt đầu so mức tham khảo 28/150; tuổi lớn nhất không trên 95 phút; hoàn tất không dưới 50% của cohort gửi | Ngưỡng mẫu cần kiểm chứng, không là SLA chung; so điều kiện và quy mô đủ phù hợp |

Các mức trên cần chủ quy trình, người quản lý nguồn lực và chủ dữ liệu xem xét. B0 chỉ một cửa sổ nhỏ, nên một phần đầu roadmap là xác minh liệu các mức đủ thực tế và có ý nghĩa. Không ngầm chọn mẫu sau thay đổi dễ hơn để đạt ngưỡng.

Mục tiêu tỷ lệ sai cấp 2% là mong muốn vận hành trên tập đo. Nó không cho phép hệ thống có một nhánh phân cấp sai trong bộ quy tắc. Quy tắc phải đúng theo dữ kiện; nếu có lỗi thực phải tìm nguyên nhân, sửa và kiểm tra lại.

Tuổi lớn nhất dễ bị ảnh hưởng bởi một trường hợp và độ dài quan sát. Vẫn có ích để không bỏ qua phiếu chờ lâu, nhưng nên xem cả phân bố, số lượng và chi tiết phiếu. Với cohort, phải chốt cùng khoảng nhận, mốc quan sát và cách giải thích trạng thái. Không so một nhóm có thời gian chờ quan sát dài hơn mà không ghi khác biệt.

Mỗi mục tiêu cần một chủ sở hữu có quyền tác động tới kết quả. BA điều phối và truy vết, không tự thay chủ quy trình chịu trách nhiệm vận hành hoặc chủ ngân sách cam kết giá trị tiền.

## 9. Roadmap mẫu theo mục tiêu và điều kiện chuyển tiếp

Bảng dưới là một **roadmap đề xuất giả lập**, chưa được phê duyệt. “Hiện tại”, “tiếp theo”, “về sau” biểu diễn mức tập trung và phụ thuộc, không tự là tháng hay quý đã cam kết. Giả định nhóm có thể xem lại bằng chứng hai tuần một lần và tại các điểm chuyển tiếp; nhịp này cần được tổ chức xác nhận nếu áp dụng thật.

| Phần tập trung | Kết quả hướng tới | Công việc hoặc giả thuyết có thể dùng | Bằng chứng trước chuyển tiếp | Vai trò cần xác nhận |
|---|---|---|---|---|
| Hiện tại: kiểm soát và cơ sở đo | Có luồng đầu-cuối đúng quy tắc và dữ liệu đủ để kiểm tra M1, M2, M3 | Làm rõ BPMN và bảng quyết định; chuẩn hóa danh mục; cấu hình đầu vào, quyền và ngưỡng; giữ lịch sử, sự kiện; kiểm tra dữ liệu nguồn | Ca sai, thiếu chứng từ, ngưỡng và quyền đạt; định nghĩa chỉ số cùng nguồn; đường cơ sở được đối chiếu; Gap bắt buộc được xử lý | Chủ quy trình, chủ dữ liệu, đội thực hiện và người chấp nhận theo phân công |
| Tiếp theo: kiểm chứng trong phạm vi được phép | Chứng minh người vận hành sử dụng đúng, phiếu đến đúng trách nhiệm và kết quả được quan sát đầy đủ | Pilot hạn chế; hướng dẫn vai trò; kiểm tra cập nhật danh mục; thử cách hiển thị hàng chờ hoặc hỗ trợ phân công | Cùng cohort và mốc chốt đã xác nhận; sai cấp, đầu vào, chờ, tuổi hàng chờ, hoàn tất và thiếu dữ liệu được báo; quyết định theo tất cả điều kiện | Chủ quy trình, quản lý nguồn lực, người dùng đại diện và chủ dữ liệu |
| Về sau: cải thiện và mở rộng theo bằng chứng | Giảm chờ bền hơn trong phạm vi mở rộng mà vẫn giữ kiểm soát và không bỏ sót phiếu | Chọn thay đổi trách nhiệm, dữ liệu, giao diện hoặc thông báo sau khi biết điểm nghẽn; xác nhận khả năng hỗ trợ thêm đơn vị | Kết quả pilot được giải thích, hành động tồn đọng rõ, nguồn lực và dữ liệu của phạm vi mới đủ; bộ nghiệm thu mở rộng được chấp nhận | Người có thẩm quyền mở rộng cùng các chủ sở hữu liên quan |

Phần hiện tại có cả kiểm soát đúng cấp tối thiểu. Không trì hoãn ngưỡng duyệt hoặc quyền sang phần tiếp theo chỉ vì chúng được đo bằng M2. Phần pilot kiểm chứng việc vận hành thật và mức kết quả; không dùng người dùng thật để chấp nhận một nhánh quy tắc đã biết sai.

Một số hạng mục có thể được chuẩn bị song song, ví dụ bản mẫu hiển thị hàng chờ khi bên dữ liệu đang xây sự kiện theo định nghĩa đã chốt. Nhưng trước sử dụng, phải ghép và kiểm tra nguồn thật. Một biểu đồ có dữ liệu giả lập không chứng minh dữ liệu vận hành đã đúng.

Cột công việc là các cách hiện tại được đề xuất, không đóng cứng mọi thiết kế xa. Nếu kiểm chứng cho thấy thông báo không giải quyết điểm nghẽn, roadmap có thể thay bằng cách phân công hoặc hỗ trợ khác để vẫn hướng tới M3, theo thẩm quyền và phạm vi được xác nhận.

## 10. Một bản ghi mục tiêu đủ để đội và người quyết định cùng hiểu

Có thể viết một bản ghi cho M3 như sau:

| Trường | Nội dung minh họa |
|---|---|
| Người hưởng lợi | Người duyệt, người theo dõi quy trình và người gửi trong phạm vi đã chốt |
| Vấn đề | Phiếu đủ điều kiện chưa được bắt đầu kịp; chỉ số trung bình có thể che nhóm còn chờ |
| Kết quả muốn đạt | Phát hiện và xử lý phiếu chờ lâu, giảm chờ mà không làm xấu phân cấp hoặc bỏ nhóm khó |
| Nền tham khảo | B0: trung bình 20 phút trên 120 phiếu có mốc; 28/150 chưa bắt đầu, tuổi lớn nhất 95 phút; hoàn tất 100/200 |
| Mục tiêu ứng viên | Trung bình không quá 15, đồng thời giữ các chỉ số bảo vệ; xác nhận thêm sau đối chiếu nền |
| Giả thuyết | Nếu dữ liệu đúng, người chịu trách nhiệm có hàng chờ theo quyền và có cách nhận xử lý rõ, việc can thiệp sẽ hiệu quả hơn |
| Cách thực hiện ứng viên | Bộ lọc, hiển thị tuổi chờ, điều chỉnh cách phân công, hướng dẫn hoặc thông báo phù hợp vai trò |
| Điều chưa biết | Điểm nghẽn là thiếu thông tin, thiếu thẩm quyền, thiếu năng lực hay công việc khác; thiết kế nào được dùng đúng |
| Phụ thuộc | Kiểm soát đầu vào, danh mục, quyền, lịch sử và sự kiện bắt đầu đã được kiểm chứng |
| Bằng chứng tiếp theo | Quan sát công việc, dữ liệu pilot đầy đủ, phản hồi từng vai trò, phép đối chiếu nguồn |
| Điều kiện xem lại | Chỉ số bảo vệ xấu đi, thiếu dữ liệu, áp dụng thấp, phạm vi hoặc nguồn lực đổi |
| Chủ sở hữu | Chủ quy trình cùng người quản lý nguồn lực theo phân công cần xác nhận; BA giữ truy vết |

Bản ghi không tự tạo quyền cho người theo dõi chuyển hoặc duyệt mọi phiếu. Những thao tác thay đổi phải được xác nhận trong phân quyền. Một bảng theo dõi giúp thấy việc, không thay người có thẩm quyền quyết định duyệt.

Mục tiêu dài hạn có thể ít chi tiết hơn phần sắp làm. Nhưng vẫn cần lý do, đối tượng và câu hỏi cần học. Không đưa một danh sách tính năng xa như cam kết chắc chắn khi chưa biết điểm nghẽn hoặc công sức.

## 11. Đồ thị liên kết mục tiêu, hạng mục và bằng chứng

Không cần một sơ đồ lớn để truy vết. Một bảng có thể cho thấy cùng một hạng mục hỗ trợ mục tiêu nào và phải kiểm chứng điều gì:

| Mã hạng mục giả lập | Công việc | Mục tiêu liên quan | Điều kiện hoặc bằng chứng |
|---|---|---|---|
| I01 | Thống nhất quy tắc, trách nhiệm và tiêu chí nghiệm thu | M1, M2 | Số tiền, chứng từ, ngưỡng, quyền và ngoại lệ được xác nhận |
| I02 | Chuẩn hóa danh mục người duyệt, nguồn và người cập nhật | M1, M2 | Danh mục có mã và trạng thái; thử thay đổi theo trách nhiệm được giao |
| I03 | Thực hiện luồng kiểm tra và phân cấp | M1, M2 | Đạt ca đầu vào và biên; không tạo cấp trước bổ sung |
| I04 | Ghi sự kiện, lịch sử và đối chiếu số đo | Cả ba | Giữ lần giao đầu, mốc bắt đầu, chưa bắt đầu, thiếu mốc; phép tính khớp nguồn |
| I05 | Quan sát người dùng và xác minh điểm nghẽn | M3 | Ghi công việc thực, vai trò, dữ liệu và các nguyên nhân giả thuyết |
| I06 | Thử hỗ trợ hàng chờ được chọn từ I05 | M3 | Người dùng thao tác đúng; kiểm tra cả chờ, tuổi chờ, hoàn tất và quyền |
| I07 | Chuẩn bị hướng dẫn, hỗ trợ và kế hoạch dùng thật | Cả ba | Đúng phiên bản, đầu mối rõ, điều kiện vận hành và mở rộng được xác nhận |

Không để I06 chạy trên dữ liệu nguồn chưa đủ nhưng vẫn công bố mục tiêu đạt. Không để I02 được đánh dấu xong một lần rồi bỏ trách nhiệm duy trì khi người duyệt thay đổi. Một số phụ thuộc tiếp tục tồn tại trong vận hành.

Khi một hạng mục không dẫn được tới nhu cầu hoặc điều kiện cần có, hãy hỏi vì sao nó nằm trên roadmap. Có thể đó là công việc kỹ thuật hoặc vận hành quan trọng nhưng chưa diễn đạt rõ. Cần làm rõ quan hệ trước khi loại, không chỉ giữ hay bỏ theo độ hấp dẫn trên màn hình.

Ngược lại, một mục tiêu không có giả thuyết, hành động, người chịu trách nhiệm hoặc nguồn đo chỉ là mong muốn. Roadmap cần đủ cụ thể để đội biết làm gì tiếp và người quyết định biết cần xem bằng chứng gì.

## 12. Ví dụ kết quả pilot giả lập: một chỉ số tốt chưa đủ

Bộ **P1** sau là bản tóm tắt giả lập của một ngày khác, dùng cùng cách định nghĩa cohort: 200 mã phiếu duy nhất gửi trong [08:00, 09:00), chốt 10:00 cùng ngày của kỳ đó, phút lịch. Đây không phải pilot đã thực hiện. Số lượng giống B0 không tự bảo đảm cơ cấu và nguồn lực tương đương.

| Phân loại và kết quả P1 | Giá trị |
|---|---:|
| Toàn bộ cohort gửi | 200 |
| Số tiền không hợp lệ | 20 |
| Số tiền hợp lệ nhưng thiếu chứng từ | 30 |
| Đủ điều kiện đã giao lần đầu | 150 |
| Sai cấp lần đầu trong 150 | 3 |
| Đã bắt đầu, đủ mốc | 120 |
| Tổng chờ của 120 phiếu | 1.680 phút |
| Đã bắt đầu nhưng thiếu mốc | 0 |
| Chưa bắt đầu tại mốc chốt | 30 |
| Tuổi hàng chờ lớn nhất của nhóm chưa bắt đầu | 110 phút |
| Hoàn tất trên cohort gửi | 110 |
| Phiếu chưa đủ điều kiện vẫn bị chọn/giao cấp | 0 |

Đối chiếu:

| Chỉ số | B0 | P1 | Cách đọc |
|---|---:|---:|---|
| Sai cấp lần đầu | 12/150 = 8% | 3/150 = 2% | Đạt mức ứng viên về tỷ lệ trong mẫu P1, nhưng ba lỗi vẫn cần phân tích |
| Chờ trung bình của nhóm có đủ mốc | 20 phút | 1.680/120 = 14 phút | Dưới mức ứng viên 15 trong mẫu |
| Tỷ lệ đủ điều kiện chưa bắt đầu | 28/150 ≈ 18,67% | 30/150 = 20% | Xấu hơn mức tham khảo |
| Tuổi hàng chờ lớn nhất | 95 phút | 110 phút | Xấu hơn mức tham khảo |
| Hoàn tất trên cohort gửi | 50% | 55% | Tăng, nhưng không xóa hai chỉ số chờ đang xấu |
| Thiếu mốc sau khi đã bắt đầu | 2 | 0 | Không thấy thiếu trong mẫu P1 |
| Giao đầu vào chưa đủ điều kiện | 6 | 0 | Không thấy lỗi loại này trong mẫu P1 |

Một báo cáo chỉ chọn 14 phút và 2% có thể nói roadmap thành công. Cách đọc đầy đủ là kết quả pha trộn: có cải thiện quan sát ở một số mặt, nhưng các chỉ số bảo vệ về chưa bắt đầu và tuổi chờ không đạt mức ứng viên.

Chưa nên tự động mở rộng theo nguyên tắc đã đặt. Cần xem những phiếu nào còn chờ, vai trò và độ phức tạp, việc chọn nhóm để bắt đầu, nguồn lực, độ đúng của sự kiện và nguyên nhân ba lỗi phân cấp. Không tự khẳng định đã có hành vi ưu tiên phiếu dễ; đó là một giả thuyết cần kiểm tra.

Cũng chưa thể kết luận mọi thay đổi là do một tính năng. Hai ngày khác nhau có thể khác người, tải công việc hoặc loại phiếu. Cần thêm dữ liệu có phạm vi phù hợp và giữ điều kiện so sánh. Một ngày không thấy lỗi đầu vào không chứng minh lỗi tương lai đã bằng không.

Roadmap sau khi xem P1 có thể giữ mục tiêu M3 nhưng đổi hành động: phân tích nhóm chưa bắt đầu và thử cách hỗ trợ đúng điểm nghẽn, thay vì tiếp tục thêm thông báo theo lịch cũ. Cách đổi cụ thể phải được xác nhận với người có thẩm quyền và các vai trò liên quan.

## 13. Khi nào giữ mục tiêu, đổi cách làm hoặc đổi chính mục tiêu?

Có thể dùng các câu hỏi sau:

1. Mục tiêu còn phản ánh một vấn đề đáng giải quyết không?
2. Dữ liệu đã đủ để biết tình trạng thật chưa?
3. Giả thuyết giải pháp có được người dùng áp dụng và tạo thay đổi mong đợi không?
4. Kết quả tốt có đi cùng tác động bất lợi khác không?
5. Phạm vi, nguồn lực, chính sách hoặc chiến lược có thay đổi không?

| Tình huống | Hành động hợp lý để xem xét |
|---|---|
| Tính năng đã giao nhưng chưa được sử dụng | Tìm nguyên nhân về thao tác, trách nhiệm, dữ liệu hoặc nhu cầu; chưa coi mục tiêu đạt |
| Người dùng dùng đúng nhưng kết quả không đổi | Kiểm tra giả thuyết nguyên nhân và các điều kiện khác; có thể đổi cách thực hiện |
| Chỉ số chính tốt lên nhưng chỉ số bảo vệ xấu | Phân tích tập đối tượng bị ảnh hưởng và thay đổi cần thiết; không chỉ báo thành công |
| Dữ liệu thiếu hoặc đổi nghĩa giữa kỳ | Sửa định nghĩa/nguồn và đánh dấu giới hạn; không dùng số không tương đương |
| Vấn đề hoặc chính sách không còn như trước | Đề nghị xác nhận lại mục tiêu và phạm vi theo thẩm quyền |
| Kiểm soát bắt buộc không đạt | Sửa, thử lại và giữ điều kiện trước dùng; không hạ mục tiêu để hợp thức hóa |

Một mục tiêu số ứng viên có thể cần điều chỉnh khi đường cơ sở thật khác, nhưng phải nêu căn cứ, ảnh hưởng và người chấp thuận. Không đổi mục tiêu sau khi đo chỉ để tuyên bố đạt. Giữ bản trước và lý do thay đổi để người đọc phân biệt học được điều mới với việc đổi đích.

Nếu thiếu nguồn lực thật sự, có thể thu hẹp phạm vi, điều chỉnh thời gian hoặc dừng một cách làm. Không giả định việc gắn mục tiêu thay tính năng tự tạo thêm năng lực thực hiện. Roadmap vẫn cần đối chiếu công sức, kỹ năng, phụ thuộc và các nghĩa vụ đã xác nhận.

## 14. Cách trình bày roadmap cho các bên khác nhau

Một roadmap có thể có nhiều mức nhìn, nhưng phải dẫn về cùng mục tiêu và bằng chứng.

| Người đọc | Thông tin nên nổi bật |
|---|---|
| Người ra quyết định | Vấn đề, kết quả, phạm vi, nguồn lực, bất lợi, điều kiện chuyển tiếp và quyết định cần có |
| Chủ quy trình | Vai trò, quy tắc, công việc thay đổi, số đo, người chịu trách nhiệm và cách xử lý ngoại lệ |
| Đội thực hiện | Hạng mục, phụ thuộc, tiêu chí nghiệm thu, dữ liệu và phần chưa rõ cần làm trước |
| Người dùng | Công việc nào sẽ tốt hơn, phần nào cần thử, cách tham gia và những thay đổi ảnh hưởng tới họ |
| Chủ dữ liệu hoặc người đối chiếu | Định nghĩa chỉ số, nguồn, khóa, mốc, mức thiếu, lịch sử và bằng chứng |

Không để một bản trình bày cho lãnh đạo ghi “giảm chờ đã cam kết”, còn bản đội làm ghi đó chỉ là giả thuyết chưa có đường cơ sở. Có thể rút gọn độ chi tiết nhưng phải giữ trạng thái thông tin nhất quán.

Một cách viết ngắn cho phần hiện tại:

> Tập trung chứng minh kiểm soát đầu vào, đúng cấp và dữ liệu đo trước luồng thật. Sau khi đủ điều kiện, kiểm chứng trong phạm vi hạn chế để xem sai cấp, chờ và nhóm còn chờ cùng thay đổi ra sao. Việc mở rộng phụ thuộc bằng chứng, nguồn lực và quyết định; các màn hình, cấu hình và thông báo là cách làm có thể điều chỉnh.

Không cần hứa một danh sách dài vào một ngày khi điều kiện chưa rõ. Nếu một mốc đã được cam kết hợp lệ, nêu mốc đó, phạm vi và rủi ro riêng. Roadmap theo mục tiêu giúp giải thích vì sao phải cập nhật phạm vi hoặc giả thuyết, không làm biến mất trách nhiệm với cam kết.

## 15. Bài tập thực hành

Hãy làm phần đề trước khi đọc tự đối chiếu ở mục 16. Các dữ liệu B0, P1 và mục tiêu số vẫn là giả lập; không phải số đo của một tổ chức thật.

### Bài tập 1 — Từ đầu ra thành mục tiêu

Danh sách ban đầu là “thêm thông báo, làm dashboard, có bộ lọc theo phòng ban”. Hãy viết lại thành một hoặc hai mục tiêu về công việc của người dùng, nêu chỉ số, phụ thuộc và giả thuyết cách thực hiện. Không mặc định cả ba tính năng đều phải làm.

### Bài tập 2 — Kiểm tra đường cơ sở

Dùng B0, tính sai cấp, chờ trung bình của đúng nhóm, tỷ lệ chưa bắt đầu, tỷ lệ hoàn tất và số lỗi đầu vào. Nêu vì sao 120, 150 và 200 không được thay qua lại làm cùng một mẫu số.

Có thể dùng 20 phút chờ nhân đơn giá lao động để báo tiết kiệm không? Nêu dữ liệu còn cần nếu muốn đánh giá năng lực thao tác.

### Bài tập 3 — Viết thẻ mục tiêu

Lập một bản ghi cho M2 gồm vấn đề, người hưởng, nền tham khảo, mục tiêu ứng viên, nguồn cần có, điều kiện bắt buộc, hạng mục ứng viên, chủ sở hữu cần xác nhận và điều kiện xem lại.

Phân biệt mục tiêu tỷ lệ không quá 2% trong pilot với việc có được phép để một nhánh bảng quy tắc phân cấp sai hay không.

### Bài tập 4 — Lập roadmap ba phần

Dùng M1–M3 và I01–I07, lập bảng “hiện tại – tiếp theo – về sau” gồm kết quả, cách làm ứng viên, bằng chứng và điều kiện chuyển. Nêu các kiểm soát phải cùng đạt trước luồng thật và phần có thể thử song song bằng dữ liệu giả lập.

Không tự đặt ngày, số người hoặc ngân sách như đã có thỏa thuận.

### Bài tập 5 — Đọc kết quả P1

Tính lại các chỉ số P1 và đối chiếu với mức ứng viên ở mục 8. Viết kết luận về việc mở rộng. Nêu ít nhất bốn câu hỏi điều tra trước khi chọn tính năng tiếp theo.

Có được tuyên bố “giảm chờ 30%, nên đã đạt toàn bộ roadmap” chỉ từ 20 xuống 14 không?

### Bài tập 6 — Sửa một kết luận sai

Một người báo cáo: “Đã giao đủ báo cáo và thông báo. Chờ trung bình 14 phút, sai cấp 2%, vậy ba mục tiêu hoàn thành. Hai lỗi thiếu mốc cũ đã hết nên không cần giữ nhóm chưa bắt đầu. Tháng sau tự mở rộng.”

Hãy chỉ ra các lỗi về đầu ra, chỉ số, bảo vệ và thẩm quyền. Viết lại đoạn không quá 150 từ, giữ trạng thái dữ liệu giả lập.

### Bài tập 7 — Thay đổi sau phát hành

Cơ cấu người duyệt thay đổi, danh mục chưa được cập nhật và xuất hiện giao sai cấp. Lập một bản ghi thay đổi roadmap: ảnh hưởng mục tiêu, nguồn cần xác minh, người xử lý theo vai trò, hành động trước dùng tiếp hoặc mở rộng, ca kiểm tra lại và cách giữ phiên bản.

Không chỉ thêm một tính năng thông báo mà không giải thích nguyên nhân.

## 16. Gợi ý tự đối chiếu

### Bài tập 1

Một mục tiêu có thể là “người phụ trách phát hiện và nhận xử lý đúng các phiếu đủ điều kiện đang chờ, trong phạm vi quyền, mà không bỏ nhóm chờ lâu”. Đo chờ của nhóm bắt đầu cùng số/tuổi chưa bắt đầu, hoàn tất, sai cấp và dữ liệu thiếu.

Giả thuyết có thể dùng hiển thị tuổi chờ, bộ lọc hoặc thay cách phân công. Thông báo cần được thử theo vai trò và mức cần thiết. Phụ thuộc gồm nguồn trạng thái, quyền, danh mục và trách nhiệm. Không kết luận mọi tính năng đều có giá trị chỉ từ tên.

### Bài tập 2

Sai cấp B0 = 12/150 = 8%. Chờ trung bình = 2.400/120 = 20 phút. Chưa bắt đầu = 28/150 ≈ 18,67%. Hoàn tất = 100/200 = 50%. Có sáu lỗi giao phiếu chưa đủ điều kiện, báo riêng.

120 là nhóm đã bắt đầu có đủ mốc; 150 là đủ điều kiện đã giao; 200 là cohort gửi. Dùng chung mẫu số làm đổi ý nghĩa. Hai phiếu đã bắt đầu nhưng thiếu mốc không được gán chờ 0 hoặc xếp vào nhóm chưa bắt đầu.

Chờ của phiếu không là toàn bộ lao động đang làm. Muốn tính năng lực cần thời gian thao tác thực tế theo vai trò, khối lượng, mẫu có tính đại diện và cách sử dụng phần giờ được giải phóng. B0 chỉ một cửa sổ giả lập, chưa cho mức tiết kiệm năm.

### Bài tập 3

Bản ghi M2 nên dẫn nền 12/150, mục tiêu 2% chỉ là ứng viên, cần cấp giao đầu, trạng thái đủ điều kiện và lịch sử sửa, cùng quy tắc ngưỡng và trách nhiệm quản trị danh mục. Hạng mục có thể là bảng quy tắc, nguồn danh mục, hướng dẫn và kiểm tra thay đổi.

Chủ quy trình cùng chủ dữ liệu và quản lý vai trò cần được xác nhận. Xem lại khi phạm vi hoặc cơ cấu đổi, nguồn không đủ hoặc nguyên nhân sai khác giả thuyết. Mục tiêu vận hành 2% không cho phép thiết kế một nhánh phân cấp sai hoặc bỏ kiểm soát. Mọi sai thực cần được điều tra; bộ quy tắc vẫn phải đúng dữ kiện.

### Bài tập 4

Phần hiện tại tập trung kiểm soát đầu-cuối và cơ sở đo, gồm đủ số tiền, chứng từ, ngưỡng, quyền và dữ liệu. Tiếp theo là phạm vi vận hành hạn chế sau chấp nhận để đo kết quả thực. Về sau là cải thiện hoặc mở rộng dựa trên phân tích và nguồn lực.

Có thể làm bản mẫu giao diện hoặc phép tính trên dữ liệu mẫu song song khi định nghĩa đầu vào đủ rõ. Trước dùng phải ghép nguồn thật, quyền và luồng, kiểm tra các điểm nối. Không coi làm xong I03 nhưng thiếu I04 là đã chứng minh các chỉ số kết quả; không chuyển kiểm soát ngưỡng sang sau khi đã dùng luồng thật.

### Bài tập 5

P1 có sai cấp 3/150 = 2%; chờ 1.680/120 = 14 phút; chưa bắt đầu 30/150 = 20%; tuổi lớn nhất 110; hoàn tất 110/200 = 55%; thiếu mốc và giao đầu vào chưa đủ đều bằng 0 trong mẫu.

Sai cấp và chờ trung bình đạt mức ứng viên; tỷ lệ chưa bắt đầu và tuổi lớn nhất xấu hơn giới hạn tham khảo, dù hoàn tất tăng. Chưa đủ để tự động mở rộng theo bộ điều kiện đã đặt. Cần xem tập phiếu chưa bắt đầu, độ phức tạp, nguồn lực, việc chọn xử lý, độ đúng của sự kiện và ba lỗi sai cấp.

20 xuống 14 là giảm 30% trên trung bình hai nhóm có đủ mốc trong mô tả. Chưa chứng minh nhân quả hoặc toàn bộ roadmap đạt, đặc biệt khi chỉ số bảo vệ không đạt. Mẫu ngày khác cũng cần kiểm tra khả năng so sánh.

### Bài tập 6

Đoạn gốc nhầm đầu ra với mục tiêu, bỏ chỉ số bảo vệ, coi không thiếu mốc như lý do không cần nhóm chưa bắt đầu và tự tạo quyền mở rộng. Không có dữ liệu nào cho phép gán tất cả kết quả cho báo cáo hoặc thông báo.

Một bản viết lại:

> Trong dữ liệu giả lập P1, sai cấp 2% và chờ trung bình 14 phút đạt các mức ứng viên, nhưng 20% đủ điều kiện chưa bắt đầu và tuổi lớn nhất 110 phút xấu hơn tham khảo. Việc giao tính năng chưa đủ xác nhận ba mục tiêu. Cần phân tích nhóm còn chờ, nguồn lực, sự kiện và lỗi phân cấp, rồi cập nhật giả thuyết cùng phạm vi. Mở rộng cần bằng chứng và người có thẩm quyền xác nhận; chưa tự chuyển tiếp theo lịch.

### Bài tập 7

Bản ghi cần nêu M1/M2 và khả năng ảnh hưởng M3, nguồn danh mục, thời điểm đổi cơ cấu, cấp giao đầu, lịch sử và người có quyền duy trì. Xác định quy tắc mới đã được phê duyệt hay chưa và phần luồng bị ảnh hưởng.

Hành động gồm xử lý danh mục theo thẩm quyền, đối chiếu các phiếu chịu tác động, thử lại ngưỡng/quyền/ngoại lệ và ghi điều kiện trước sử dụng hoặc mở rộng theo phạm vi thật. Giữ phiên bản quy tắc, dữ liệu và quyết định. Thông báo có thể hỗ trợ, nhưng chưa sửa nguyên nhân danh mục bằng chính việc gửi thêm tin.

## 17. Những lỗi khiến roadmap vẫn chỉ là danh sách tính năng

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Mục tiêu là tên tính năng có thêm từ “nâng cao” | Không biết kết quả công việc nào cần thay | Viết đối tượng, vấn đề và trạng thái muốn đạt |
| Không có nền hoặc công thức | Không kiểm tra được mức cải thiện | Chốt nguồn, tập, mốc, đơn vị và giới hạn |
| Chỉ một chỉ số trung bình | Có thể che nhóm bị bỏ lại | Xem chưa bắt đầu, tuổi chờ, hoàn tất và chất lượng |
| Chọn mục tiêu sau khi nhìn kết quả để tuyên bố đạt | Mất dấu học hỏi và thẩm quyền thay đổi | Giữ bản cũ, lý do và người xác nhận |
| Khóa mọi tính năng xa như cam kết | Khó thay cách làm khi bằng chứng mới | Nêu kết quả, giả thuyết và mức chắc chắn theo phần |
| Bỏ công việc dữ liệu và trách nhiệm | Màn hình có nhưng hoạt động không đúng | Đưa phụ thuộc tổ chức, dữ liệu, vận hành lên roadmap |
| Đánh dấu hoàn tất mục tiêu khi tính năng giao xong | Không có bằng chứng kết quả | Giữ trạng thái đầu ra và trạng thái mục tiêu riêng |
| Hạ kiểm soát để đạt tốc độ | Đạt chỉ số bằng hành vi sai | Giữ điều kiện bắt buộc, sửa và thử lại |

## 18. Mẫu hồ sơ roadmap để tiếp tục công việc

Một bản roadmap có thể giữ các trường:

| Trường | Nội dung |
|---|---|
| Mã mục tiêu và vấn đề | Nhu cầu, đối tượng và giá trị hướng tới |
| Chỉ số và nền | Công thức, nguồn, kỳ, tập phiếu, mốc chốt và phần thiếu |
| Mục tiêu ứng viên hoặc đã xác nhận | Mức, thời gian/phạm vi và người có quyền xác nhận |
| Điều kiện bảo vệ | Quy tắc không đánh đổi và chỉ số tránh làm xấu phần khác |
| Giả thuyết và hạng mục | Cách thực hiện có thể thay, liên kết tới đặc tả và nghiệm thu |
| Phụ thuộc và nguồn lực | Dữ liệu, vai trò, kỹ năng, quyền và điều kiện sẵn sàng |
| Phần tập trung | Hiện tại/tiếp theo/về sau hoặc mốc phù hợp với mức thông tin |
| Bằng chứng và trạng thái | Chưa rõ, đang kiểm chứng, kết quả đo, Gap và giới hạn |
| Điều kiện xem lại | Tín hiệu, người xử lý, quyết định cần có và phiên bản |

Roadmap gắn với mục tiêu giúp BA giữ đường nối từ khảo sát vấn đề tới quy trình, quy tắc, dữ liệu, đặc tả và nghiệm thu. Tính năng vẫn có chỗ trong kế hoạch, nhưng sự hoàn thành của nó chỉ là một phần bằng chứng. Điều quyết định là công việc đã thay đổi đúng hướng, kiểm soát vẫn được giữ và tổ chức biết khi nào cần tiếp tục, điều chỉnh hoặc dừng một cách thực hiện.
