# Chuyển mục tiêu kinh doanh thành chỉ số kết quả có thể đo

“Xử lý nhanh hơn” hoặc “nâng cao chất lượng” là hướng thay đổi, nhưng chưa cho biết ai nhận được kết quả tốt hơn, tốt ở điểm nào và dựa vào dữ liệu nào. Nếu chỉ đếm tính năng đã làm, số người đã học hoặc số giao dịch được gửi, nhóm có thể hoàn thành nhiều việc mà vẫn chưa giải quyết được vấn đề kinh doanh.

BA cần chuyển mục tiêu thành **kết quả quan sát được, định nghĩa chỉ số, phạm vi đo và quy tắc diễn giải**. Bộ chỉ số phải giúp ra quyết định: tiếp tục, điều chỉnh, điều tra hoặc chưa kết luận vì thiếu bằng chứng. Một số thuận lợi không được che khuất nhóm còn chờ, lỗi hoặc dữ liệu không đủ.

Bài học thuộc chương **Chỉ số và đo lường** của BUSINESS_ANALYSIS, nối khảo sát nhu cầu, quy trình và quy tắc với đối soát và đánh giá giá trị sau thay đổi. Tất cả mã chỉ số, mục tiêu định lượng, bộ dữ liệu, vai trò và kết quả bổ sung dưới đây đều là **giả lập phục vụ học tập**. Không có tổ chức thật được đo hoặc một lợi ích thực tế được xác nhận trong bài.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Làm rõ một mục tiêu bằng người hưởng lợi, công việc, vấn đề và quyết định cần hỗ trợ.
- Phân biệt hoạt động, đầu ra, kết quả và giá trị, cùng các giả định nối chúng.
- Chọn một bộ chỉ số kết quả và chỉ số bảo vệ thay vì tối ưu một số đơn lẻ.
- Định nghĩa đơn vị, đối tượng đếm, tử số/mẫu số, mốc, cửa sổ và nguồn dữ liệu.
- Đọc đường cơ sở, mục tiêu, thay đổi tương đối và điểm phần trăm đúng nghĩa.
- Giữ dữ liệu thiếu, chưa hoàn tất và giới hạn so sánh trong kết luận.
- Giao trách nhiệm thu thập, kiểm chứng, diễn giải và hành động khi chỉ số không phù hợp.

## 2. Bắt đầu từ quyết định, không từ cột dữ liệu đang có

Một bảng có cột createdAt và updatedAt không có nghĩa chúng đủ để đo mọi loại thời gian. Một công cụ có sẵn biểu đồ lượt đăng nhập không có nghĩa đó là chỉ số kết quả quan trọng nhất.

Trước khi chọn phép đo, làm rõ:

1. Vấn đề hoặc cơ hội nào cần thay đổi, tác động đến ai?
2. Người đó cần làm được việc gì hoặc nhận được kết quả gì tốt hơn?
3. Điều gì không được đánh đổi để có kết quả đó?
4. Sau khi xem số liệu, ai sẽ quyết định điều gì?
5. Bằng chứng nào có thể làm thay đổi nhận định hoặc khiến phải điều tra thêm?

Ví dụ, chủ quy trình cần biết “phiếu đủ điều kiện có được người duyệt bắt đầu sớm hơn mà vẫn đúng cấp và không bỏ quên phiếu chờ lâu không?”. Chỉ số độ trễ API hoặc số email nhắc chưa trả lời được toàn bộ câu hỏi đó.

Nếu mục tiêu chưa có căn cứ hoặc người chịu trách nhiệm, ghi điểm cần xác nhận. BA có thể xây phương án đo để thảo luận, nhưng không tự biến một con số dễ lấy thành mục tiêu đã được người có quyền chấp thuận.

## 3. Tách hoạt động, đầu ra, kết quả và giá trị

| Lớp | Ví dụ trong quy trình phiếu | Điều chưa được chứng minh |
|---|---|---|
| Hoạt động | Xây hàng đợi, sửa quy tắc, hướng dẫn người dùng | Người dùng đã áp dụng hoặc công việc đã tốt hơn |
| Đầu ra | Có chức năng phân công, có báo cáo, đã tổ chức buổi thực hành | Phiếu đúng cấp, chờ giảm hoặc người dùng hiểu dữ liệu |
| Kết quả sử dụng/quy trình | Người duyệt bắt đầu phù hợp hơn; giảm lần sai cấp; ít phiếu bị bỏ chờ | Mọi thay đổi do một tính năng cụ thể hoặc đã tạo tiết kiệm tiền |
| Giá trị | Giảm gián đoạn công việc, tăng khả năng xử lý, bảo vệ quyết định đúng trách nhiệm theo nhu cầu | Tự có dòng tiền tiết kiệm hoặc giá trị ròng dương khi chưa có dữ liệu chi phí/giả định |

Có thể nối thành một giả thuyết:

    Đầu ra phù hợp
      → được dùng trong điều kiện cần thiết
      → thay đổi hành vi/quy trình
      → tạo kết quả có ích
      → tạo giá trị theo mục tiêu và các giới hạn đã xác nhận

Mỗi mũi tên cần căn cứ. Hàng đợi đã có chưa chứng minh người duyệt nhận biết phiếu; nhận biết chưa bảo đảm có năng lực xử lý; bắt đầu sớm hơn chưa chắc tăng số hoàn tất hoặc giảm công sức. Ghi các giả định để biết cần đo thêm ở đâu.

### 3.1. Chỉ số dẫn dắt và chỉ số kết quả

Số người thực hành, tỷ lệ sử dụng chức năng hoặc số phiếu được nhắc có thể giúp theo dõi điều kiện/hành vi trước kết quả. Quan hệ “dẫn dắt” là giả thuyết cần kiểm tra, không phải bằng chứng rằng tăng số email chắc chắn giảm chờ.

Chờ, sai cấp hoặc tác vụ hoàn thành phản ánh kết quả của phạm vi đang xét. Chúng vẫn chịu ảnh hưởng nhiều yếu tố như phân công, tải, nguồn lực và dữ liệu. Đặt tên chỉ số không làm nó tự trở thành quan hệ nhân quả.

### 3.2. Chỉ số bảo vệ điều không được đánh đổi

Nếu chỉ giảm chờ trung bình, nhóm có thể bắt đầu những phiếu dễ và để phiếu khó tiếp tục chờ. Nếu chỉ tăng số phân công, phiếu thiếu chứng từ cũng có thể bị đưa vào hàng đợi. Bộ đo cần bảo vệ điều kiện đầu vào, đúng cấp, nhóm chưa bắt đầu và chất lượng dữ liệu.

Một chỉ số bảo vệ không nhất thiết phải được tính thành điểm cộng/trừ. Có thể là điều kiện bắt buộc phải được đáp ứng và báo riêng. Kết quả tốt ở một số khác không bù một quyết định sai cấp hoặc dữ liệu giả.

## 4. Tình huống xuyên suốt: chờ ít hơn và đi đúng cấp

### 4.1. Dữ kiện nghiệp vụ bắt buộc

Quy trình dùng đồng Việt Nam:

1. Kiểm tra số tiền là **số nguyên dương**; không tự làm tròn số thập phân.
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung **trước khi chọn cấp duyệt**.
3. Chỉ với tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp không phải quyết định đã duyệt. Cấp đúng chưa chứng minh một cá nhân cụ thể có quyền với phiếu. Danh tính, đơn vị và ủy quyền nếu cần phải có chính sách/nguồn xác nhận riêng; bài không tự đặt chúng từ ngưỡng tiền.

Ví dụ 0, số âm hoặc 1,5 đồng không qua kiểm tra tiền. Tiền 19.999.999 đồng hợp lệ nhưng thiếu chứng từ vẫn phải bổ sung trước chọn cấp. Đúng 20.000.000 đồng và đủ chứng từ thuộc giám đốc. Dấu chấm tách hàng nghìn, 1,5 biểu diễn số thập phân; chuỗi nhập/chuẩn hóa cần đặc tả theo kênh thực tế.

### 4.2. Làm rõ mục tiêu

Mục tiêu giả lập **BG-01**:

> Giúp phiếu đủ điều kiện được người có trách nhiệm bắt đầu xem xét kịp thời hơn, vẫn giữ đúng cấp và không che khuất phiếu còn chờ hoặc dữ liệu chưa đủ để đánh giá.

Người hưởng lợi gồm người lập chờ công việc tiếp tục, người duyệt tổ chức hàng đợi và người quản lý/kiểm soát dùng thông tin để điều chỉnh. Người có trách nhiệm nghiệp vụ cần xác nhận “kịp thời” nghĩa gì, hậu quả của chờ dài và các giới hạn bắt buộc.

Trong bài, ngưỡng chỉ được đặt ở một bộ minh họa để thực hành đọc kết quả. Không có dữ liệu nghiên cứu hoặc quyết định thật để khẳng định mức đó phù hợp cho mọi tổ chức.

### 4.3. Những kết quả khác không được suy thay

Mục tiêu giảm chờ bắt đầu không tự là giảm thời gian hoàn tất. Thời gian bổ sung chứng từ trước khi đủ điều kiện là đoạn khác của hành trình. Thời gian phản hồi API lại là chỉ số hệ thống với mốc khác.

Nếu muốn đánh giá toàn hành trình, cần thêm mốc từ lúc người lập yêu cầu đến khi đủ điều kiện, bắt đầu và hoàn tất, cùng các trạng thái/chất lượng dữ liệu. Không đổi tên một số đo sẵn có để thay câu hỏi chưa được đo.

## 5. Thiết kế bộ chỉ số cho BG-01

| Mã | Chỉ số/điều kiện đo | Vai trò trong quyết định |
|---|---|---|
| M1 | Chờ của nhóm đã bắt đầu và có đủ mốc | Mô tả trải nghiệm đã quan sát đầy đủ; chưa đại diện toàn nhóm |
| M2 | Số/tỷ lệ phiếu chưa bắt đầu và tuổi chờ tại mốc chốt | Giữ nhóm còn chờ nhìn thấy được, nhất là đuôi chờ lâu |
| M3 | Tỷ lệ sai cấp ban đầu của phiếu đủ điều kiện đã phân công | Kiểm tra kết quả quy tắc và giữ lỗi dù đã sửa |
| M4 | Số phiếu không đủ điều kiện vẫn bị phân công | Kiểm tra điều kiện đầu vào riêng, không làm loãng M3 |
| M5 | Mức đầy đủ dấu thời gian của nhóm đã bắt đầu | Biết bằng chứng M1 bao phủ đến đâu, phát hiện thiếu dữ liệu |
| M6 — khi mở rộng câu hỏi | Thời gian chuẩn bị/bổ sung và toàn hành trình | Ngăn việc đẩy chờ ra ngoài phạm vi rồi vẫn nhận toàn bộ lợi ích |

M6 chưa có dữ liệu để tính trong bộ mẫu. Nó là nhu cầu đo thêm nếu mục tiêu bao gồm hành trình từ yêu cầu ban đầu. Không ghi M6 đạt hoặc bằng không khi chưa có nguồn.

Có thể bổ sung phân tách theo cấp, đơn vị, kênh, nhóm tiền hoặc thời điểm khi có ý nghĩa. Cần đủ dữ liệu và quyền sử dụng; không tự suy nguyên nhân hay quy trách nhiệm từ một khác biệt nhóm mô tả.

## 6. Viết định nghĩa để hai người tính ra cùng kết quả

Mỗi chỉ số cần một hồ sơ với đối tượng, công thức, nguồn, mốc và ngoại lệ. Một câu “đo tỷ lệ sai” chưa đủ nếu mỗi người chọn mẫu số khác nhau.

### 6.1. M1 — thời gian chờ bắt đầu

    Chờ = thời điểm người duyệt thực sự bắt đầu xem xét
           − thời điểm phân công ban đầu vào hàng đợi

Sự kiện bắt đầu phải đại diện cho hành vi nghiệp vụ đã xác nhận. Mở danh sách/tải nền không tự là người bắt đầu xem xét; mốc hoàn tất không thay mốc bắt đầu.

Giữ phân công ban đầu khi sửa cấp/người nhận. Nếu tính lại từ mốc sửa, phần đã chờ trước đó bị xóa khỏi chỉ số. Có thể lưu mốc sửa riêng để phân tích, không thay định nghĩa gốc.

M1 chỉ có giá trị hoàn chỉnh khi đã bắt đầu và có đủ mốc hợp lệ. Số trung bình của nhóm này phải ghi rõ phạm vi, số phiếu và chất lượng mốc. Không cho phiếu pending hoặc thiếu mốc vào bằng không.

### 6.2. M2 — phiếu chưa bắt đầu

    Tỷ lệ chưa bắt đầu = số phiếu đủ điều kiện đã phân công nhưng chưa bắt đầu tại mốc chốt
                          / số phiếu đủ điều kiện đã phân công trong nhóm đã chốt

    Tuổi chờ hiện tại = thời điểm chốt − mốc phân công ban đầu

Tuổi chờ là khoảng đã chờ đến lúc quan sát, chưa phải thời gian chờ hoàn chỉnh đến bắt đầu. Báo số lượng/tỷ lệ, tuổi lớn nhất hoặc các phân bố phù hợp; chỉ một số cực trị cũng có giới hạn và cần truy về mã phiếu.

Một phiếu đã bắt đầu nhưng mất mốc không thuộc pending. Phân loại sai sẽ làm cả M2 và M5 khác nghĩa. Thời điểm chốt cần cùng múi giờ/quy tắc lịch; phút lịch và phút làm việc không được trộn lẫn.

### 6.3. M3 — sai cấp ban đầu

    M3 = số mã phiếu đủ điều kiện chọn sai cấp ở lần phân công đầu
         / số mã phiếu đủ điều kiện đã được phân công lần đầu

Đếm theo mã phiếu duy nhất trong cùng nhóm/cửa sổ. Phiếu từng sai rồi sửa vẫn nằm trong tử số. Nếu chỉ nhìn cấp hiện tại, đang trả lời một câu hỏi khác và có thể xóa lỗi ban đầu.

Phiếu tiền không hợp lệ hoặc thiếu chứng từ vẫn được phân công thuộc M4, không được thêm vào mẫu số M3. Mẫu số bằng không là chỉ số chưa xác định, không tự là 0%.

### 6.4. M4 — lỗi kiểm soát đầu vào

Trong bộ mẫu, báo số mã phiếu không đủ điều kiện nhưng vẫn được chọn/tạo cấp hoặc phân công. Có thể bổ sung tỷ lệ theo nhóm đầu vào tương ứng khi định nghĩa và dữ liệu đã đủ, nhưng không dùng nó thay M3.

Một phiếu cuối cùng được trả bổ sung vẫn vi phạm nếu đã chọn/tạo cấp trước bước bổ sung. Phép đo cần lịch sử/tác động, không chỉ trạng thái cuối. Phải kiểm tra tiền trước; nếu tiền sai thì không tự làm tròn để đưa vào nhóm hợp lệ.

### 6.5. M5 — độ đầy đủ mốc ở nhóm đã bắt đầu

    M5 = số phiếu đã bắt đầu có đủ mốc hợp lệ để tính chờ
         / số phiếu đã bắt đầu trong nhóm đủ điều kiện đã chốt

Cần nguồn xác định phiếu đã bắt đầu, kể cả khi mốc bị thiếu; nếu nguồn đó cũng không có, chưa chắc phân loại được pending/thiếu dữ liệu. Ghi giới hạn và cách xác minh, không tự suy mọi phiếu thiếu mốc đều chưa bắt đầu.

Dữ liệu có dấu thời gian nhưng sai múi giờ, mốc khác nghĩa hoặc không tin cậy chưa tự là đủ. Nếu có độ chờ âm, điều tra nguồn/mốc, không đổi âm thành không rồi coi đã đạt.

## 7. Chốt nhóm đo, cửa sổ và nguồn dữ liệu

Một chỉ số có thể có công thức đúng nhưng so sánh sai nhóm. Trước khi lấy số, cần xác định:

| Thành phần | Cần ghi | Ví dụ trong bài |
|---|---|---|
| Đối tượng | Một dòng/đơn vị đo là gì? | Mã phiếu duy nhất, không phải dòng lịch sử hoặc số lần gửi |
| Điều kiện thuộc nhóm | Nhóm nào có thể góp vào tử số/mẫu số? | Phiếu đủ điều kiện đã phân công ban đầu trong cửa sổ |
| Cửa sổ chọn nhóm | Mốc nào quyết định phiếu thuộc lượt đo? | Thời điểm gửi hoặc phân công theo định nghĩa đã chốt |
| Thời điểm quan sát | Đã theo dõi đến lúc nào? | 10:00 cùng ngày, phút lịch |
| Nguồn | Ai xác nhận mã, tiền/chứng từ, phân công đầu, cấp và sự kiện bắt đầu? | Sổ nghiệp vụ/lịch sử và nguồn bắt đầu được đối soát |
| Ngoại lệ | Gửi lại, sửa, thiếu mốc, chưa bắt đầu, chuyển đơn vị hoặc dữ liệu sai | Giữ mã đầu, không đếm lại bản gửi, báo từng nhóm |
| Phiên bản | Quy tắc, dữ liệu trích, công thức và báo cáo | Có định danh ổn định để tính lại |

Nếu chọn nhóm theo phiếu hoàn tất trong tháng, một số phiếu bị treo sẽ chưa xuất hiện. Nếu mục tiêu là tình trạng của các phiếu đã vào quy trình trong tháng, cần nhóm theo mốc vào phù hợp và theo dõi đến mốc chốt, kèm phần chưa hoàn tất. Hai cách chọn nhóm có thể cùng hữu ích nhưng trả lời khác câu hỏi.

Cần giữ cả thời điểm nghiệp vụ và thời điểm dữ liệu được thu thập khi chúng khác nhau. Một sự kiện đến muộn có thể cập nhật lượt quan sát sau; không viết lại lịch sử rằng lượt cũ đã có đủ thông tin. Nếu làm một bản hiệu chỉnh dữ liệu cũ, ghi nguồn, lý do và phiên bản để người đọc biết kết quả nào đã đổi.

### 7.1. Nguồn kỳ vọng và đối soát tính đầy đủ

Đếm trong bảng báo cáo chưa đủ để biết phiếu nào bị mất trước khi tới bảng đó. Cần một nguồn xác nhận tập phiếu thuộc phạm vi, rồi nối theo khóa để tìm thiếu, dư, trùng và khác nội dung.

Đối soát có thể kiểm tra hai chiều: phiếu ở nguồn có ở dữ liệu đo không, và dữ liệu đo có mã ngoài nhóm nguồn không. Với lịch sử nhiều dòng, chọn đúng sự kiện phân công ban đầu và giữ các lần sửa; không nối trực tiếp mọi dòng rồi cộng thành số phiếu.

Một dòng có giá trị chưa chắc có đúng nghĩa. Cột updatedAt có thể là lần cập nhật bất kỳ, không đại diện phân công đầu hoặc bắt đầu xem xét. Cần làm rõ định nghĩa trước khi dùng nó trong công thức.

## 8. Phân biệt đường cơ sở, mục tiêu và kết quả quan sát

**Đường cơ sở** là kết quả của một phạm vi và cách đo xác định trước thay đổi hoặc tại một mốc tham chiếu. Nó cần điều kiện, nguồn và chất lượng dữ liệu, không chỉ một con số được nhớ lại.

**Mục tiêu** là mức kết quả mong muốn cùng thời hạn, phạm vi và người chịu trách nhiệm xác nhận. Căn cứ có thể là nhu cầu người dùng, hậu quả của hiện trạng, năng lực hoặc một quyết định kinh doanh. Số hiện tại không tự cho biết mức mong muốn nào phù hợp.

**Kết quả quan sát** là số liệu ở lượt đo cụ thể. Nó có thể tốt hơn đường cơ sở nhưng vẫn chưa đạt mục tiêu; một chỉ số đạt cũng có thể đi cùng chỉ số bảo vệ chưa đạt.

Ví dụ giả lập: chờ trung bình nhóm đo được giảm từ 30 xuống 26 phút, mục tiêu là không quá 24 phút. Chênh lệch mô tả là giảm bốn phút, nhưng mục tiêu vẫn chưa đạt. Nếu một phiếu tiếp tục sai cấp, giảm chờ không tự cho phép chấp nhận toàn mục tiêu nghiệp vụ.

### 8.1. Cách đặt mục tiêu có thể xem xét

Một phát biểu đầy đủ có thể dùng khung:

> Trong [phạm vi, nhóm và thời hạn], [chỉ số có định nghĩa/phiên bản] đạt [ngưỡng và chiều so sánh], đồng thời giữ [điều kiện bảo vệ]. [Người có quyền] xác nhận căn cứ; [đầu mối] theo dõi dữ liệu và hành động.

Các dấu giữ chỗ cần được điền hoặc ghi đang chờ xác nhận trước khi coi là cơ sở đánh giá có hiệu lực. Không chèn một tỷ lệ “thông dụng” rồi gắn nhãn đã thống nhất.

### 8.2. Bảng ngưỡng học tập cho BG-01

Để thực hành, **giả định** người có trách nhiệm nghiệp vụ đã chọn bộ ngưỡng dưới đây cho lượt đánh giá minh họa. Đây là một quyết định được đặt ra trong bài, không phải đề xuất mức vận hành dùng chung:

| Mã điều kiện | Ngưỡng minh họa | Lưu ý diễn giải |
|---|---|---|
| K1 | M1 trung bình nhóm tính được không quá 24 phút | Chỉ đạt chỉ số này chưa chứng minh cả nhóm chờ ít hơn; cần nhìn M2/M5 và khả năng so sánh |
| K2 | M3 bằng 0% trong nhóm quan sát | Một phiếu sai vẫn cần xử lý; không cho phép tỷ lệ nhỏ để đổi lấy tốc độ |
| K3 | M2 không quá 20%; tuổi chờ lớn nhất không quá 110 phút tại cùng mốc chốt | Hai điều kiện phải cùng được xem, không lấy tỷ lệ không đổi để che phiếu lâu hơn |
| K4 | M4 bằng 0 phiếu | Giữ kiểm soát đầu vào, không đưa phiếu thiếu chứng từ vào phân công |
| K5 | M5 bằng 100% trong nhóm đã bắt đầu | Đủ mốc hợp lệ cho phạm vi; không chứng minh mọi nguồn dữ liệu khác đều hoàn hảo |

K2/K4 phản ánh điều kiện bắt buộc trong phạm vi quan sát. Một bộ dữ liệu có không lỗi không chứng minh xác suất lỗi tương lai bằng không. Nghĩa vụ tuân thủ quy tắc vẫn phải được thực hiện; mức bao phủ bằng chứng cần tương xứng quyết định cần đưa ra.

Ngưỡng tuổi chờ 110 phút là giả lập để thấy rõ một kết quả hỗn hợp, không suy từ thời gian chờ trung bình. Nếu mục tiêu cần phân vị hoặc tỷ lệ trong hạn theo lịch làm việc, phải bổ sung định nghĩa riêng thay vì sử dụng ngưỡng này mặc định.

## 9. Bộ dữ liệu MEASURE-01 để tự tính

### 9.1. Hai nhóm quan sát riêng

Dùng hai ngày giả lập khác nhau:

- **B0:** ngày 10/09/2027, trước thay đổi học tập.
- **P1:** ngày 17/09/2027, sau khi đề xuất thay đổi được đưa vào môi trường quan sát giả lập.

Mỗi ngày có đúng **120 mã phiếu duy nhất** được gửi trong khoảng **[08:00, 09:00)**; chốt lúc **10:00** cùng ngày, UTC+7, tính phút lịch. Các bản gửi lại đã được liên kết về mã gốc; số liệu không đếm nhiều lần cùng phiếu.

Mỗi ngày có:

- 100 phiếu tiền nguyên dương, đủ chứng từ, đã được phân công lần đầu trong khoảng [08:00, 09:00). Trong đó 60 phiếu theo quy tắc phải chọn trưởng bộ phận, 40 phiếu phải chọn giám đốc.
- 20 phiếu tiền nguyên dương nhưng thiếu chứng từ, không trở nên đủ điều kiện trong cửa sổ quan sát.
- Không có phiếu khác, không có thay đổi tiền/chứng từ trong phạm vi, không có thiếu mốc phân công ban đầu hoặc thiếu thông tin cấp đầu. Nhóm đã bắt đầu nhưng thiếu mốc ở B0 được xác nhận trạng thái bằng một nguồn riêng.

Hai ngày là hai nhóm độc lập, không phải cùng 120 phiếu được theo dõi hai lần. Việc tổng số và cơ cấu cấp giống nhau giúp mô tả một vài điều kiện, nhưng chưa chứng minh tải đến từng phút, độ khó, nguồn lực và mọi yếu tố khác giống nhau.

### 9.2. Số liệu được cho

| Dữ kiện | B0 | P1 |
|---|---:|---:|
| Phiếu đủ điều kiện đã phân công ban đầu | 100 | 100 |
| Phiếu đủ điều kiện chọn sai cấp ban đầu | 4 | 1 |
| Đã bắt đầu xem xét, đủ mốc để tính chờ | 75 | 80 |
| Tổng chờ của đúng nhóm đủ mốc | 2.250 phút | 1.600 phút |
| Đã bắt đầu nhưng thiếu mốc bắt đầu | 5 | 0 |
| Chưa bắt đầu tại 10:00 | 20 | 20 |
| Tuổi chờ lớn nhất trong nhóm chưa bắt đầu | 110 phút | 115 phút |
| Phiếu thiếu chứng từ vẫn bị chọn/tạo cấp hoặc phân công | 3 | 0 |

Ba nhóm trạng thái của 100 phiếu đủ điều kiện không chồng lặp: B0 là 75 đủ mốc + năm đã bắt đầu thiếu mốc + 20 chưa bắt đầu; P1 là 80 + không thiếu + 20. Mỗi ngày đều có 80 phiếu được xác nhận đã bắt đầu, nhưng số phiếu tính được M1 khác nhau.

Tuổi chờ lớn nhất khả thi với khung giờ đã cho: B0 có một phiếu pending phân công lúc 08:10 nên chờ 110 phút đến 10:00; P1 có một phiếu pending phân công 08:05 nên chờ 115 phút. Không có tuổi chờ vượt thời gian có thể phát sinh từ cửa sổ phân công.

Ba phiếu thiếu chứng từ bị phân công ở B0 là lỗi M4, không nằm trong nhóm 100 đủ điều kiện và không làm mẫu số M3 thành 103 hoặc 120. 17 phiếu thiếu còn lại ở B0 và cả 20 phiếu thiếu ở P1 được trả bổ sung mà chưa chọn cấp/phân công theo dữ kiện.

Tổng chờ là tổng của nhóm đã bắt đầu/đủ mốc, không bao gồm tuổi chờ pending hoặc một giá trị suy diễn cho năm mốc thiếu. Bộ tổng hợp không cung cấp mọi thời lượng cá nhân, nên không tính được chính xác trung vị/p95 hoặc phân tích từng nhóm cấp từ các số này.

## 10. Tính kết quả nhưng giữ đúng phạm vi

### 10.1. M1 — trung bình nhóm có đủ mốc

    B0: 2.250 / 75 = 30 phút
    P1: 1.600 / 80 = 20 phút

Chênh lệch mô tả là **giảm 10 phút**, tương đương **giảm 33,33%** so với 30 phút: (30 − 20)/30 × 100%. P1 đáp ứng ngưỡng K1 không quá 24 phút của nhóm đo được.

Tuy nhiên, B0 thiếu mốc ở năm phiếu đã bắt đầu, P1 không thiếu. Hai số trung bình có nhóm quan sát khác về độ đầy đủ. Chưa biết năm phiếu B0 thiếu mốc chờ dài hay ngắn. Không được suy 30 phút là trung bình đúng của cả 80 phiếu đã bắt đầu ở B0, hoặc 20 phút là chờ của mọi 100 phiếu P1.

Giảm 33,33% là phép tính trên hai giá trị mô tả, **chưa phải ước lượng tác động nhân quả của thay đổi**. Cần kiểm tra chất lượng dữ liệu, khả năng so sánh và các yếu tố khác trước khi dùng nó làm kết luận giá trị.

### 10.2. M2 — nhóm còn chờ

    B0: 20/100 = 20%
    P1: 20/100 = 20%

Tỷ lệ pending không đổi, nhưng tuổi chờ lớn nhất tăng từ **110 lên 115 phút**, tức tăng **năm phút**. Theo K3, P1 đạt phần tỷ lệ nhưng **chưa đạt phần tuổi lớn nhất**. Không được gọi K3 đạt toàn bộ.

Một giá trị lớn nhất giúp nhìn thấy một trường hợp cần điều tra, chưa mô tả đầy đủ phân bố của 20 phiếu. Cần truy mã và xem thêm nhóm nếu muốn đánh giá nhiều phiếu chờ lâu hay chỉ một trường hợp. Bộ tổng hợp chưa đủ để tính p95 pending hoặc kết luận nguyên nhân.

### 10.3. M3 — sai cấp ban đầu

    B0: 4/100 = 4%
    P1: 1/100 = 1%

Chênh lệch là **giảm ba điểm phần trăm**, không phải giảm 3%. Nếu mô tả thay đổi tương đối của tỷ lệ: (4% − 1%)/4% = **75%**. Cả hai cách có thể đúng với tên và mẫu số rõ ràng; chúng không có cùng nghĩa.

P1 vẫn có một phiếu sai nên **chưa đạt K2 bằng 0%**. Việc giảm lỗi không làm phần lỗi còn lại được phép. Cần điều tra và xử lý, giữ lịch sử dù cấp đã được sửa sau đó.

### 10.4. M4/M5 — kiểm soát và độ đầy đủ

M4 giảm từ **ba xuống không phiếu** trong nhóm đầu vào đã cho; P1 đáp ứng K4. Không lấy mức giảm này để khẳng định mọi đầu vào hoặc mọi đường tích hợp tương lai đều được bảo vệ, vì chỉ có phạm vi dữ liệu mẫu.

M5:

    B0: 75/(75 + 5) = 75/80 = 93,75%
    P1: 80/(80 + 0) = 80/80 = 100%

M5 cải thiện **6,25 điểm phần trăm**, P1 đáp ứng K5 trong nhóm đã bắt đầu. Không dùng 75/100 để gọi M5, vì 20 pending chưa có mốc bắt đầu không phải thiếu dữ liệu của sự kiện đã xảy ra.

### 10.5. Kết luận hỗn hợp cần dẫn đến hành động

| Điều kiện | P1 so với ngưỡng minh họa | Hành động có căn cứ |
|---|---|---|
| K1 — trung bình nhóm đo được | Đạt số học: 20 ≤ 24 phút | Giữ phạm vi nhóm và kiểm tra ảnh hưởng năm mốc thiếu ở B0 |
| K2 — sai cấp bằng 0% | Chưa đạt: 1% | Điều tra phiếu sai, nguyên nhân và kiểm chứng khắc phục |
| K3 — pending và tuổi chờ | Tỷ lệ đạt, tuổi lớn nhất chưa đạt | Xem các phiếu chờ lâu và trách nhiệm xử lý; không bỏ nhóm khỏi báo cáo |
| K4 — không phân công đầu vào thiếu điều kiện | Đạt trong tập quan sát | Tiếp tục theo dõi và kiểm chứng phạm vi liên quan |
| K5 — đủ mốc nhóm đã bắt đầu | Đạt trong tập quan sát | Giữ nguồn/mốc, xem phạm vi lịch sử và chất lượng dữ liệu khác khi cần |

Chưa đủ cơ sở xác nhận toàn mục tiêu BG-01 đã đạt hoặc tự động mở rộng thay đổi. Có kết quả thuận lợi và điều kiện chưa đáp ứng; người có trách nhiệm cần thấy cả hai. Bài chưa có dữ kiện về một quyết định triển khai/mở rộng thật.

## 11. So sánh trước–sau không tự chứng minh nguyên nhân

Một thay đổi quan sát có thể đến từ giải pháp đang đánh giá, nhưng cũng có thể liên quan tải, loại phiếu, nhân sự, lịch, cách ghi mốc hoặc lựa chọn nhóm. BA cần mô tả bằng chứng và giả định, không quy toàn bộ mức giảm cho một tính năng khi dữ kiện không cho phép.

### 11.1. Các điều kiện cần đối chiếu

| Khía cạnh | Câu hỏi cho MEASURE-01 hoặc dữ liệu thật |
|---|---|
| Cơ cấu công việc | Số lượng/cấp giống nhau, nhưng độ khó, đơn vị và chứng từ có giống không? |
| Nguồn lực | Số người duyệt, ca làm, quyền và lịch có thay đổi không? |
| Mẫu đến | Cùng cửa sổ một giờ nhưng tải có dồn vào các phút khác nhau không? |
| Định nghĩa/mốc | Sự kiện bắt đầu được ghi theo cùng nghĩa, lịch và múi giờ không? |
| Chất lượng dữ liệu | Năm phiếu B0 thiếu mốc khác gì nhóm còn lại? Có nguồn khôi phục đáng tin không? |
| Mức sử dụng | Thay đổi được dùng cho nhóm nào và có công việc bên ngoài chưa ghi nhận không? |
| Thay đổi cùng lúc | Có đổi nhân sự, phân công, danh mục, chính sách hoặc thêm hỗ trợ không? |
| Khoảng quan sát | Hai ngày có đại diện cho chu kỳ công việc cần quyết định không? |

Đề chỉ cung cấp một số điều kiện, chưa trả lời tất cả. Không tự ghi hai ngày là hoàn toàn tương đương hoặc có thiết kế thực nghiệm ngẫu nhiên.

Nếu cần đánh giá tác động đáng tin cậy hơn, lựa chọn cách so sánh phù hợp với khả năng và bối cảnh: theo dõi nhiều cửa sổ, phân tách nhóm có ý nghĩa, giữ định nghĩa/nguồn ổn định hoặc có nhóm đối chiếu phù hợp. Phương pháp cần được người có chuyên môn và chủ quyết định xem xét; bài không tự coi một phương pháp luôn khả thi.

### 11.2. Phân tách nhóm để không che vấn đề

Có thể xem theo cấp duyệt, đơn vị, nhóm tiền hoặc thời điểm nếu chúng liên quan đến quyết định và có đủ dữ liệu. Số chung tốt hơn có thể đi cùng một nhóm chậm hơn. Cũng có thể số chung thay đổi vì tỷ trọng nhóm khác nhau, dù từng nhóm không thay đổi.

MEASURE-01 cho cơ cấu 60/40 ở cả hai ngày nhưng chưa có tổng chờ hoặc số thiếu mốc theo cấp, nên **không tính được trung bình từng cấp**. Không tự chia 2.250 phút theo tỷ lệ 60/40 rồi coi đó là dữ liệu đã đo. Cần dữ liệu theo mã phiếu hoặc tổng hợp đúng nhóm.

Khi phân nhóm nhỏ, nêu số lượng và giới hạn. Một tỷ lệ dựa vào vài phiếu dễ thay đổi mạnh; không bỏ nhóm chỉ vì khó diễn giải, cũng không suy kết luận rộng từ một trường hợp. Quyền sử dụng dữ liệu và mục đích báo cáo vẫn cần được giữ.

### 11.3. Tương quan và đóng góp

Nếu cùng lúc sửa quy tắc phân công, cập nhật danh mục và hướng dẫn người dùng, chưa có dữ kiện tách đóng góp của từng biện pháp. Có thể nói chúng cùng xuất hiện trước kết quả quan sát và cần kiểm tra giả thuyết tương ứng; không tự chia mức giảm 10 phút thành ba phần tùy ý.

Không dùng câu “nhờ email nhắc nên chờ giảm 33,33%” khi chưa có dữ liệu hành vi nhận/đọc/xử lý và cách kiểm tra ảnh hưởng khác. Số email gửi là đầu ra của một phương án, chưa là bằng chứng về kết quả của BG-01.

## 12. Từ chỉ số đến hành động và quyết định

Một bảng chỉ số không có người hành động dễ trở thành báo cáo định kỳ không giải quyết vấn đề. Với mỗi chỉ số, xác định ai cung cấp, ai kiểm tra, ai diễn giải và ai có quyền thay đổi công việc liên quan.

| Vai trò | Trách nhiệm cần xác nhận |
|---|---|
| Chủ mục tiêu/chủ quy trình | Xác nhận nghĩa mục tiêu, hậu quả, ngưỡng và quyết định trong phạm vi được giao |
| Chủ dữ liệu | Xác nhận tập nguồn, khóa, chất lượng và cách sửa/hiệu chỉnh có căn cứ |
| Kỹ thuật/dữ liệu/đầu mối báo cáo | Cung cấp sự kiện, trích xuất, công thức và lịch sử đủ để tính lại |
| Người dùng đại diện | Kiểm tra số đo có phản ánh công việc, nhóm chờ và khả năng diễn giải không |
| BA | Nối mục tiêu–chỉ số–nguồn–giả định, phát hiện mâu thuẫn và điều phối điểm mở |
| Người kiểm chứng | Tính lại, đối chiếu dữ kiện và xác nhận phạm vi bằng chứng được giao |
| Người có quyền quyết định áp dụng/mở rộng | Xem kết quả, điều kiện chưa đạt, rủi ro và các đầu vào ngoài chỉ số trước quyết định |

Một người có thể giữ nhiều vai trò theo cơ chế thực tế; tên nhóm chưa thay một đầu mối đã nhận việc. Nếu chưa có người hoặc mốc, ghi chờ phân công/xác nhận thay vì giả vờ đã có cam kết.

### 12.1. Quy tắc phản ứng cần được chuẩn bị

Có thể gắn mỗi chỉ số với một câu hỏi hành động:

- M3 còn sai: phiếu nào, quy tắc/phiên bản nào, sai ở lần đầu ra sao và ai điều tra/khắc phục?
- M2 có tuổi chờ dài: nhóm nào còn chưa bắt đầu, trách nhiệm hiện tại là ai và có phụ thuộc nào cần tháo gỡ?
- M5 thiếu mốc: nguồn nào thiếu, có khôi phục được bằng bằng chứng không, báo cáo nào bị ảnh hưởng?
- M1 tốt hơn nhưng M2 xấu hơn: có đang ưu tiên nhóm thuận lợi hoặc có khác biệt cấu trúc/nguồn lực không?
- M4 xuất hiện: kiểm tra tiền/chứng từ và thứ tự kiểm soát ở đâu, tác động nào đã xảy ra?

Các câu hỏi mở đường điều tra, chưa xác nhận nguyên nhân. Mức vượt ngưỡng không tự cho mọi người quyền đổi quy tắc hoặc sửa dữ liệu nghiệp vụ. Việc điều chỉnh phân công, quyền, quy trình hoặc sản phẩm cần đúng người và bằng chứng.

### 12.2. Nhịp đo và điều kiện xem xét lại

Nhịp đo cần phù hợp tốc độ quyết định và khả năng có đủ dữ liệu. Một chỉ số hàng tháng không giúp xử lý ngay một phiếu đang cần đầu mối, trong khi báo từng phút một nhóm rất nhỏ có thể tạo biến động khó diễn giải. Có thể cần cả cảnh báo theo tình huống và đánh giá xu hướng theo cửa sổ phù hợp.

Chốt phiên bản định nghĩa, người nhận báo cáo, việc theo dõi và điều kiện xem xét lại. Khi quy trình, nguồn dữ liệu hoặc mục tiêu thay đổi, đánh giá lại chỉ số và khả năng so sánh lịch sử; không giữ tên cũ cho một phép đo đã đổi nghĩa.

## 13. Giữ giá trị kinh doanh và giá trị tài chính ở đúng mức bằng chứng

Giảm chờ có thể hữu ích vì công việc tiếp tục sớm hơn, nhưng chưa tự là tiền tiết kiệm. Người duyệt có thể làm việc khác trong khi phiếu chờ; chờ giảm không bằng số phút lao động chủ động được giảm.

### Ví dụ năng lực độc lập

Đây là **phép tính giả định riêng**, không lấy từ MEASURE-01:

- 12.000 phiếu/năm thuộc phạm vi tác vụ.
- Một cải tiến tiết kiệm **hai phút thao tác chủ động** trên mỗi phiếu được áp dụng đúng.
- Nếu áp dụng đủ 100%: 12.000 × 2/60 = **400 giờ/năm**.
- Nếu chỉ 75% phiếu áp dụng đúng: 12.000 × 75% × 2/60 = **300 giờ/năm**.

Giả định dùng đơn giá nội bộ 120.000 đồng/giờ để biểu diễn năng lực tương đương: 400 giờ tương ứng **48 triệu đồng**, 300 giờ tương ứng **36 triệu đồng**. Đây là quy đổi năng lực theo giả định, **chưa là tiền mặt đã tiết kiệm**. Muốn kết luận giảm chi phí thực tế cần bằng chứng cơ chế chi phí thay đổi và cách năng lực được sử dụng.

Chưa có chi phí xây dựng, triển khai, duy trì hoặc dữ kiện dòng tiền nên không tính ROI, hoàn vốn hoặc giá trị ròng. Không cộng thêm thời gian sửa lỗi nếu nó đã nằm trong hai phút thao tác tiết kiệm; tránh đếm cùng một lợi ích hai lần.

Giữ hai câu hỏi riêng: kết quả quy trình đã tốt hơn đến đâu, và kết quả đó chuyển thành giá trị nào với cơ chế/giả định nào. Khi dữ kiện chưa đủ, ghi phần chưa thể kết luận thay vì gắn tiền cho mọi cải thiện.

## 14. Những cách tối ưu chỉ số làm sai mục tiêu

| Cách làm | Số nào có thể đẹp hơn | Mục tiêu bị tổn hại thế nào? |
|---|---|---|
| Chỉ bắt đầu các phiếu dễ | Trung bình nhóm đã bắt đầu | Phiếu khó/chờ lâu bị bỏ lại, M2 không được nhìn thấy |
| Đặt lại mốc khi sửa phân công | Chờ giảm | Xóa thời gian đã chờ và khó giải thích nguyên nhân |
| Chỉ nhìn cấp hiện tại | Sai cấp trông thấp | Lần sai ban đầu biến mất khỏi báo cáo |
| Thêm phiếu thiếu chứng từ vào mẫu số M3 | Tỷ lệ sai cấp giảm | Mẫu số sai nghĩa và che lỗi kiểm soát đầu vào |
| Đổi mốc bắt đầu thành mở danh sách nền | Có vẻ người duyệt bắt đầu sớm | Chưa chứng minh con người thực sự xem xét |
| Cho thiếu dữ liệu/pending bằng không | Trung bình giảm, báo cáo ít ô trống | Tạo dữ liệu giả và che hai tình trạng khác nhau |
| Chỉ đo nhóm đã hoàn tất | Kết quả có thể thuận lợi | Nhóm chưa hoàn tất không góp bằng chứng vào chỉ số đúng phạm vi |
| Đổi cửa sổ/ngưỡng sau khi thấy số | Tỷ lệ đạt tăng | Không còn đánh giá theo cơ sở đã thống nhất |
| Dùng số đăng nhập/tin nhắc làm kết quả cuối | Hoạt động tăng | Chưa chứng minh người dùng làm đúng hoặc phiếu được xử lý tốt hơn |

Không cần mặc định có người cố ý làm sai. Những cách đo này có thể xuất phát từ dữ liệu sẵn có hoặc hiểu nhầm. BA ghi mâu thuẫn, hậu quả và cách sửa định nghĩa/nguồn, rồi kiểm chứng bằng các ca dữ liệu có chủ đích.

### Kiểm chứng chỉ số trước khi dùng để quản lý

Chuẩn bị một nhóm dữ liệu nhỏ có thể tự tính: phiếu đúng biên, sai rồi sửa, chưa bắt đầu, thiếu mốc, đầu vào chưa đủ điều kiện và bản gửi lại. Đối chiếu công thức và báo cáo theo mã, mốc, nhóm. Tập kiểm tra đúng không tự chứng minh mọi dữ liệu vận hành đều đúng; nó là một phần kiểm chứng cần kết hợp nguồn và theo dõi chất lượng.

Nếu một chỉ số được dùng để đánh giá người hoặc nhóm, cần làm rõ phạm vi trách nhiệm, mục đích, quyền truy cập và giới hạn quy kết. Một phiếu chờ lâu không tự chứng minh cá nhân lười hoặc một hệ thống kém; cần xem dữ kiện theo bối cảnh.

## 15. Áp dụng tư duy chỉ số cho các ca độc lập

### 15.1. Hoàn tiền: đúng số tiền và đúng ý định

Dữ kiện: đơn hàng 900.000 đồng, hai lần hoàn 300.000 đồng và 200.000 đồng, yêu cầu thứ hai gửi trùng. Giả định RF-01/RF-02 là hai ý định hợp lệ riêng, bản gửi lại vẫn cùng RF-02/cùng nội dung, cả hai hoàn tất đúng một lần và không có phí/điều chỉnh khác.

Kết quả đúng là **500.000 đồng đã hoàn, 400.000 đồng còn lại**. Nếu cộng bản gửi trùng, số sai thành **700.000/200.000 đồng**. Số sai vẫn dưới giá trị đơn, nên điều kiện không vượt tổng chưa đủ bảo vệ đúng ý định.

Một mục tiêu như “hoàn tiền đúng, đầy đủ, kịp thời” cần chỉ số theo ý định/giao dịch cuối, không đếm mỗi lần truyền là một khoản hoàn. Nhận dạng bản gửi lại, trạng thái chưa biết và nguồn kết quả cuối cần được xác nhận. Timeout không chứng minh chưa hoàn; không tự loại ý định khỏi tập kỳ vọng hoặc đổi mã để gửi mới khi chưa có căn cứ.

Bộ dữ kiện này chưa có mốc/ngưỡng thời gian nên không tính độ trễ hoặc kết luận kịp thời. Nó độc lập với MEASURE-01 và phép tính năng lực ở mục 13; không dùng ngưỡng cấp duyệt của phiếu để đặt chính sách hoàn tiền.

### 15.2. Giao hàng: đầy đủ không bằng tổng bản nhận

Bối cảnh yêu cầu đối soát sự kiện API đến khác thứ tự, gửi trùng hoặc chưa thấy theo **mã vận đơn và mã sự kiện**. Khi hợp đồng xác nhận eventId ổn định/duy nhất trong vận đơn, cần đối chiếu cặp khóa trong namespace đã chốt và nguồn kỳ vọng độc lập.

Một bản trùng có thể che một sự kiện thiếu nếu chỉ so tổng số dòng. Tách tỷ lệ nhận đủ, tỷ lệ áp dụng đúng và độ trễ từ các mốc có nghĩa. Một phản hồi tiếp nhận nhanh chưa chứng minh trạng thái đã đúng; sự kiện chưa thấy tại mốc chưa tự là mất vĩnh viễn.

Quy tắc trạng thái với sự kiện muộn/xung đột cần nguồn xác nhận, không tự lấy thứ tự nhận làm thứ tự nghiệp vụ. Ca này không thêm phiếu hoặc mẫu số vào MEASURE-01.

### 15.3. Fit-Gap và lựa chọn nhà cung cấp

Fit-Gap so sánh hai phương án CRM. Lựa chọn nhà cung cấp dùng ba hồ sơ độc lập, loại bên chưa chứng minh đủ điều kiện trước khi chấm điểm. Điểm đánh giá phương án hoặc hồ sơ không tự là chỉ số kết quả kinh doanh sau triển khai.

Nếu chọn CRM để cải thiện một tác vụ, cần quay lại kết quả người dùng, nhóm dữ liệu, mức sử dụng và các giả định tạo giá trị. Không gộp điểm Fit-Gap với tỷ lệ quy trình hoặc dữ liệu nhà cung cấp thành một thước đo “hiệu quả” không có nghĩa rõ.

## 16. Bài tập thực hành

Phần này chỉ nêu đề bài. Phần tự đối chiếu nằm ở mục 17. MEASURE-01, phép tính năng lực và các ca hoàn tiền/giao hàng là những tập độc lập; không cộng đối tượng hoặc lợi ích giữa chúng khi chưa có căn cứ.

### A. Làm rõ một mục tiêu còn rộng

Người quản lý nói:

> Muốn quy trình nhanh hơn, ít lỗi hơn. Chúng ta đã có hàng đợi và đã hướng dẫn người dùng, vậy đặt KPI số lượt đăng nhập và số email nhắc tăng gấp đôi là được.

Hãy viết:

1. Ba câu hỏi làm rõ người hưởng lợi, kết quả và quyết định cần hỗ trợ.
2. Một phát biểu mục tiêu dựa trên dữ kiện quy trình phiếu, có phần cần người có trách nhiệm xác nhận.
3. Chuỗi hoạt động → đầu ra → kết quả → giá trị và ít nhất hai giả định ở giữa.
4. Bộ chỉ số kết quả/bảo vệ có liên kết, giải thích vai trò của lượt đăng nhập/email nếu vẫn theo dõi.
5. Phần không được tự kết luận khi chưa có dữ liệu sau thay đổi.

Không đặt một mục tiêu đã được phê duyệt bằng cách tự chọn một số phổ biến.

### B. Viết hồ sơ chỉ số có thể tính lại

Chọn M1, M2 hoặc M3. Ghi: mục đích, đối tượng, công thức/đơn vị, nhóm/cửa sổ, nguồn/khóa, mốc, xử lý sửa/gửi lại/pending/thiếu dữ liệu, mẫu số bằng không và trách nhiệm.

Nêu thêm những dữ kiện có thể thiếu khi triển khai thực, như ý nghĩa sự kiện bắt đầu hoặc nguồn lịch sử. Nếu chưa có người nhận/thời hạn, ghi chờ phân công thay vì tự điền một cam kết.

### C. Tính và đọc MEASURE-01

Dùng đúng dữ kiện B0/P1 và K1–K5:

1. Tính M1, chênh lệch phút và tỷ lệ giảm mô tả. B0 thiếu năm mốc ảnh hưởng cách diễn giải thế nào?
2. Tính tỷ lệ pending, thay đổi tuổi chờ lớn nhất và kết luận K3.
3. Tính M3 hai ngày, chênh lệch điểm phần trăm và thay đổi tương đối. Có đạt K2 không?
4. Tính M5 hai ngày. Tại sao không dùng 75/100 cho M5 của B0?
5. Nêu M4 và phần đầu vào không được đưa vào mẫu số M3.
6. Viết một kết luận ngắn có phần tốt hơn, phần chưa đạt, dữ liệu cần thêm và quyết định không được tự suy ra.

### D. Sửa các cách đo làm sai mục tiêu

Đánh giá từng đề xuất:

- D1: chỉ lấy cấp hiện tại, mọi phiếu đã sửa coi như không từng sai.
- D2: đưa cả 20 phiếu thiếu chứng từ vào mẫu số sai cấp vì chúng cũng đã gửi.
- D3: lấy thời điểm cập nhật gần nhất làm mốc đầu chờ để dùng cột sẵn có.
- D4: cho 20 pending và năm thiếu mốc B0 bằng không phút rồi tính trung bình 100 phiếu.
- D5: chia tổng chờ theo tỷ lệ 60/40 để tự tạo trung bình từng cấp.
- D6: gắn giảm 33,33% cho riêng email nhắc, dù cùng lúc đổi quy tắc và nguồn lực, chưa có dữ liệu tách tác động.
- D7: đổi ngưỡng tuổi chờ từ 110 lên 120 sau khi thấy P1 có 115 phút, rồi báo K3 của kế hoạch cũ đã đạt.

Với mỗi đề xuất, chỉ ra điều sai nghĩa hoặc thiếu bằng chứng và bước cần làm thay thế. Không cần bịa một nguyên nhân kỹ thuật cụ thể.

### E. Phân biệt năng lực và tiền tiết kiệm

Dùng phép tính độc lập ở mục 13: 12.000 phiếu/năm, tiết kiệm hai phút thao tác chủ động trên mỗi phiếu áp dụng đúng, mức áp dụng 75%, đơn giá nội bộ 120.000 đồng/giờ.

1. Tính giờ năng lực và giá trị quy đổi.
2. Có thể công bố số đó là tiền mặt đã tiết kiệm hoặc lợi ích ròng không?
3. Nếu hai phút đã gồm thời gian sửa lỗi, có được cộng thêm toàn bộ thời gian sửa lỗi làm lợi ích thứ hai không?
4. Có thể thay hai phút thao tác bằng 10 phút chờ giảm ở MEASURE-01 rồi nhân tiền không? Vì sao?

### F. Hai ca đo độc lập

**Hoàn tiền:** dùng dữ kiện/giả định ở mục 15.1. Tính tổng đúng/giá trị còn lại và sai số khi đếm bản gửi lại. Viết mục tiêu, đối tượng đếm, nguồn kỳ vọng/kết quả cuối và điều chưa đủ để tính độ trễ.

**Giao hàng:** nguồn kỳ vọng có ba sự kiện S1/S2/S3 của một vận đơn; tại 08:35 bên nhận có S1 và hai bản S3 cùng nội dung. S2 đến 08:40. Giả định khóa cặp vận đơn/eventId ổn định, danh mục nguồn đầy đủ và các mốc cùng ngày/múi giờ.

- Lúc 08:35 có bao nhiêu bản nhận, sự kiện duy nhất, bản nhận lại và sự kiện chưa thấy? Bao phủ nhận trên danh mục là bao nhiêu?
- Sau 08:40 thay đổi thế nào? Có sửa lịch sử để nói tại 08:35 đã đủ không?
- Chỉ có dữ liệu nhận có đủ để tính tỷ lệ áp dụng đúng hoặc độ trễ đến kết quả đúng không?

## 17. Gợi ý tự đối chiếu

### A. Kết quả cần vượt ra ngoài đầu ra triển khai

Có thể hỏi: ai đang chờ công việc nào và hậu quả là gì; muốn rút ngắn đoạn nào của hành trình; ai dùng số để quyết định và điều gì không được đánh đổi. Mục tiêu theo BG-01 cần xác nhận nghĩa “kịp thời”, phạm vi, ngưỡng và trách nhiệm.

Chuỗi có thể là xây hàng đợi/hướng dẫn → chức năng và người được tiếp cận → người duyệt nhận biết, bắt đầu đúng công việc → giảm chờ mà vẫn đúng cấp → công việc tiếp tục phù hợp nhu cầu. Giả định gồm người dùng có quyền/thời gian, dữ liệu đúng, chức năng được dùng và việc bắt đầu sớm không chỉ chuyển chờ sang bước khác.

M1/M2/M3/M4/M5 cùng giúp đánh giá kết quả và giới hạn. Lượt đăng nhập/email có thể theo dõi điều kiện hoạt động, chưa thay kết quả. Chưa có dữ liệu thì không nói đã giảm chờ, tạo tiền tiết kiệm hoặc một kênh thông báo đã tạo tác động.

### B. Hồ sơ cần giữ cùng nghĩa khi có ngoại lệ

Với M3: mục đích là nhận biết sai cấp ban đầu; đối tượng là mã phiếu đủ điều kiện đã phân công lần đầu, công thức theo mục 6.3; nguồn cần tiền/chứng từ, cấp đầu, phiên bản quy tắc và lịch sử sửa. Sửa không xóa lỗi, gửi lại không tạo mã phiếu mới trong phép đếm; đầu vào chưa đủ điều kiện báo M4, không tăng mẫu số. Nhóm/cửa sổ được chốt; mẫu số rỗng là chưa xác định.

Với M1/M2, cần mốc phân công đầu và ý nghĩa bắt đầu thực, thời điểm chốt, lịch/phút, nhóm đã bắt đầu/đủ mốc, pending và thiếu dữ liệu. Không dùng cột có sẵn khác nghĩa. Quyền/tác vụ của người bắt đầu và nguồn mốc cần được xác nhận phù hợp phạm vi.

Trách nhiệm gồm chủ mục tiêu xác nhận nghĩa/ngưỡng, chủ dữ liệu cung cấp nguồn, người thực hiện phép tính, người kiểm chứng và đầu mối hành động. Dữ kiện bài không giao một người thật hoặc hạn thật; không tự thêm chúng như đã tiếp nhận.

### C. Kết quả hỗn hợp của MEASURE-01

M1: B0 **30 phút**, P1 **20 phút**; giảm mô tả **10 phút, 33,33%** so với B0. B0 chỉ có 75/80 phiếu đã bắt đầu đủ mốc; chưa biết chờ của năm phiếu thiếu. Vì vậy hai trung bình chưa cho một phép so sánh đầy đủ của mọi phiếu đã bắt đầu hoặc toàn nhóm.

M2: cả hai **20/100 = 20%**, không đổi; tuổi lớn nhất **110 → 115 phút**, tăng **năm phút**. K3 chưa đạt phần tuổi, dù phần tỷ lệ đáp ứng.

M3: **4% → 1%**, giảm **ba điểm phần trăm** hoặc **75% tương đối** so với 4%. K2 bằng 0% chưa đạt. Giữ một phiếu sai trong dữ kiện và điều tra, không coi giảm lớn là đủ để miễn phần sai còn lại.

M5: B0 **75/80 = 93,75%**, P1 **80/80 = 100%**. Tăng **6,25 điểm phần trăm**. 75/100 sẽ dùng cả pending làm mẫu số của sự kiện bắt đầu đã xảy ra, khác định nghĩa M5. M4 là ba và không; 20 phiếu thiếu chứng từ mỗi ngày không thuộc mẫu số 100 đủ điều kiện.

Một kết luận phù hợp:

> P1 có trung bình chờ thấp hơn trong nhóm tính được, ít sai cấp hơn, không có lỗi phân công đầu vào thiếu chứng từ trong tập và đủ mốc ở nhóm đã bắt đầu. Vẫn còn một phiếu sai cấp, tuổi pending lớn nhất vượt ngưỡng và B0 thiếu năm mốc làm giới hạn so sánh. Chưa xác nhận toàn BG-01 đã đạt hoặc kết quả do một biện pháp cụ thể; cần điều tra các điều kiện chưa đạt, kiểm tra nguồn/nhóm và bổ sung dữ liệu trước quyết định mở rộng hoặc xác nhận giá trị.

### D. Giữ định nghĩa thay vì sửa số để thuận lợi

**D1:** cấp hiện tại trả lời trạng thái hiện tại, không phải lần đầu. Giữ lịch sử/nguồn đầu và phần sửa riêng.

**D2:** phiếu thiếu chứng từ chưa đủ điều kiện. Báo M4 nếu chúng bị chọn/phân công, không làm loãng M3 bằng mẫu số 120. Cùng gửi không có nghĩa cùng tập đủ điều kiện.

**D3:** cập nhật gần nhất có thể là sửa người nhận, bổ sung hoặc việc khác. Xác định mốc nghiệp vụ đúng và nguồn; nếu thiếu thì báo thiếu, không đổi nghĩa công thức.

**D4:** pending chưa có độ chờ hoàn chỉnh, thiếu mốc là không biết giá trị. Gán bằng không tạo dữ liệu giả. Báo nhóm riêng và số trung bình của nhóm thực sự tính được.

**D5:** cơ cấu số phiếu không xác định cơ cấu tổng chờ. Cần dữ liệu theo cấp/mã và chất lượng mốc, không phân bổ tổng theo tỷ trọng tùy ý.

**D6:** chưa có cách tách ảnh hưởng các biện pháp và yếu tố khác. Ghi thay đổi quan sát/giả thuyết, kiểm tra dữ liệu phù hợp; không tự quy hoặc chia đóng góp.

**D7:** sửa ngưỡng sau quan sát là một đề nghị thay đổi cơ sở, cần căn cứ/thẩm quyền và phiên bản. Giữ kết quả K3 theo ngưỡng cũ; không trình bày như kế hoạch cũ đã đạt. Nếu mục tiêu mới được xác nhận, nêu rõ phạm vi/thời điểm và kết quả theo cơ sở mới.

### E. Quy đổi năng lực cần giả định rõ

12.000 × 75% × 2/60 = **300 giờ/năm**. Theo đơn giá nội bộ, quy đổi **36 triệu đồng/năm**. Chưa là tiền mặt tiết kiệm hoặc lợi ích ròng vì chưa có cơ chế giảm chi phí, chi phí triển khai/vận hành và các dữ kiện cần khác.

Nếu sửa lỗi đã nằm trong hai phút thì không cộng lại như lợi ích thứ hai. Không thay hai phút thao tác bằng 10 phút chờ của MEASURE-01: hai đại lượng khác nghĩa, khác tập dữ liệu và chưa có cơ chế chuyển thành công sức hoặc tiền. Giữ ví dụ tài chính độc lập để không nhận hai lần cùng giá trị.

### F. Đúng đối tượng, đúng tầng kết quả

Hoàn tiền: **500.000 đồng hoàn, 400.000 đồng còn lại**; nếu đếm bản trùng thành ý định thứ ba thì **700.000/200.000 đồng**. Hai ý định hợp lệ RF-01/RF-02 và kết quả cuối là đối tượng cần theo dấu; số lần truyền là lớp khác. Cần tập ý định kỳ vọng và nguồn tài chính/ghi nhận thuộc phạm vi. Chưa có mốc/ngưỡng nên chưa tính độ trễ hoặc khẳng định đúng hạn.

Giao hàng **08:35**: **ba bản nhận**, **hai sự kiện duy nhất**, **một bản nhận lại** S3, **S2 chưa thấy**. Bao phủ nhận **2/3 ≈ 66,67%**. Sau khi S2 đến **08:40**, có bốn bản nhận, ba sự kiện duy nhất, bao phủ nhận **100%** trong lượt mới; giữ kết quả cũ và lịch sử nhận muộn, không nói 08:35 đã đủ.

Dữ liệu nhận chưa chứng minh áp dụng đúng. Cần nội dung/trạng thái/tác động đích và mốc kết quả đúng; nếu muốn tính độ trễ từ nghiệp vụ xảy ra thì cần occurredAt có nghĩa, nguồn đồng hồ và điều kiện. Không tự gọi tỷ lệ nhận là tỷ lệ giao thành công hoặc ghép với số phiếu.

## 18. Mẫu hồ sơ chỉ số kết quả có thể tái sử dụng

| Trường | Nội dung cần ghi |
|---|---|
| Mục tiêu/phiên bản | Vấn đề, người hưởng lợi, kết quả và căn cứ có hiệu lực |
| Quyết định | Ai sẽ dùng số để làm gì, khi nào và trong phạm vi nào? |
| Mã/tên chỉ số | Tên phản ánh đúng đại lượng, tầng kết quả và nhóm |
| Đối tượng/khóa | Phiếu, sự kiện, ý định, người hoặc tác động; namespace và cách nhận dạng |
| Công thức/đơn vị | Tử số, mẫu số, chiều tốt/xấu, tổng hợp, phân vị và làm tròn |
| Nhóm/cửa sổ | Điều kiện thuộc nhóm, mốc chọn, thời điểm chốt và lịch/múi giờ |
| Nguồn/bằng chứng | Tập kỳ vọng, dữ liệu từng mốc, lịch sử, cách lấy đủ và tính lại |
| Ngoại lệ | Sửa, trùng, pending, thiếu mốc, dữ liệu sai và mẫu số bằng không |
| Đường cơ sở | Giá trị, điều kiện, chất lượng dữ liệu và giới hạn so sánh |
| Mục tiêu/bảo vệ | Ngưỡng, thời hạn, lý do, người xác nhận và điều không được đánh đổi |
| Giả định/ảnh hưởng | Điều kiện sử dụng, nguồn lực, cơ cấu và thay đổi đồng thời |
| Trách nhiệm | Người cung cấp, tính, kiểm chứng, diễn giải và có quyền hành động |
| Quy tắc phản ứng | Cần điều tra hoặc quyết định gì khi lệch/nghi ngờ dữ liệu? |
| Kết quả/giới hạn | Mức đạt theo từng điều kiện, nhóm chưa có bằng chứng và điều không suy ra |
| Lịch sử | Phiên bản định nghĩa, hiệu chỉnh nguồn, lượt đo và quyết định thay thế |

Trước khi dùng một chỉ số, người đọc cần biết nó phản ánh kết quả nào, không phản ánh điều gì và có thể tính lại từ nguồn nào. Trước khi kết luận mục tiêu đạt, cần xem cả chỉ số kết quả, điều kiện bảo vệ và phần dữ liệu chưa đủ. Khi các phần đó rõ, BA có thể giúp nhóm chuyển từ một mong muốn rộng sang một quyết định dựa trên bằng chứng có giới hạn cụ thể.
