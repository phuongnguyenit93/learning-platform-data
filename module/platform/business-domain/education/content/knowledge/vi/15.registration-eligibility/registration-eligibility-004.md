# Xác định kết quả đủ điều kiện khi điểm chưa chốt

> **Trọng tâm bài học:** Xác định bằng chứng tiên quyết khi điểm chưa chốt, rồi tách kết luận học vụ khỏi quyền tiếp tục đăng ký và quyền giữ chỗ. **Nguyên tắc cốt lõi:** Chỉ dùng kết quả có hiệu lực theo chương trình của khóa, cơ sở đào tạo và phiên bản chính sách áp dụng; phần chưa xác định phải có căn cứ xử lý, hạn xác minh và cơ chế xét lại rõ ràng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt điểm chưa chốt với kết quả không đạt.
2. Tách kết quả kiểm tra điều kiện khỏi trạng thái của lần đăng ký và việc chiếm chỗ trong lớp học phần.
3. Xác định bằng chứng, phiên bản chương trình và chính sách dùng để ra quyết định.
4. Thiết kế cách xét lại khi điểm được chốt, sửa, phúc khảo hoặc thay thế bằng kết quả công nhận tín chỉ.
5. Viết các tình huống kiểm chứng mà không biến một quy định giả định thành quy định chung cho mọi cơ sở đào tạo.

## 1. Vấn đề nghiệp vụ

Sinh viên đăng ký học phần tiếp theo trong lúc học phần tiên quyết đã kết thúc nhưng điểm chưa chốt là tình huống thường gặp ở điểm giao giữa quản lý đào tạo, tổ chức thi, quản lý điểm và đăng ký học phần. Màn hình có thể đã hiển thị điểm thi, giảng viên có thể đã nhập đủ các cột điểm, nhưng những dữ kiện đó chưa nhất thiết đủ thẩm quyền để kết luận sinh viên đã đạt học phần.

Sai lầm dễ xảy ra là dùng một trong hai mặc định:

- Không thấy điểm đạt chính thức thì coi như trượt và từ chối đăng ký.
- Điểm tạm tính có vẻ đạt thì coi như đã hoàn thành tiên quyết và xác nhận đăng ký chính thức.

Cả hai đều có thể sai. Khi chưa có kết quả có hiệu lực, câu hỏi đúng là: **đã đủ bằng chứng kết luận điều kiện chưa, và chính sách của cơ sở đào tạo cho phép xử lý sự chưa chắc chắn đó như thế nào?**

Bài học tập trung vào việc xác định kết quả kiểm tra điều kiện và hệ quả đăng ký. Không thay thế quy chế học vụ của một trường cụ thể. Các mã trường, chương trình và chính sách trong ví dụ dưới đây đều là giả định để luyện phân tích nghiệp vụ.

## 2. Đặt đúng đối tượng trước khi xét điểm

| Đối tượng | Ý nghĩa trong bài toán | Ví dụ giả định |
| --- | --- | --- |
| Học phần | Đơn vị kiến thức trong danh mục và chương trình; nơi gắn quan hệ tiên quyết | `EDU201` yêu cầu đạt `EDU101` |
| Lớp học phần | Một lần tổ chức giảng dạy học phần, có kỳ học, lịch và sức chứa cụ thể | `EDU201-01`, kỳ `2027-1`, 40 chỗ |
| Kỳ học | Khoảng tổ chức đào tạo và mốc xét đăng ký | Kỳ `2027-1`, với đợt đăng ký và hạn xác minh riêng |
| Lần đăng ký | Yêu cầu hoặc hồ sơ đăng ký cụ thể của một sinh viên vào một lớp học phần | `REG-4108`, đang chờ xác minh tiên quyết |
| Lần học | Lần sinh viên tham gia học một học phần; có thể có lần học đầu và học lại | Lần học thứ hai của `EDU101` |
| Lần thi | Một lần dự thi hoặc đánh giá theo quy định của lần học | Lần thi thứ hai thuộc lần học thứ nhất |
| Kết quả học phần có hiệu lực | Kết quả được xác lập theo quy trình, được phép dùng cho quyết định học vụ | Kết quả đạt đã chốt, hiệu lực từ một thời điểm xác định |

Điểm của một lần thi không đồng nhất với kết quả học phần. Kết quả học phần có thể còn phụ thuộc điểm quá trình, điều kiện dự thi, thành phần bắt buộc, xử lý vi phạm hoặc quyết định công nhận kết quả. Quan hệ giữa các yếu tố này phải lấy từ chính sách đang áp dụng, không tự suy ra từ một con số.

Một sinh viên cũng có thể có nhiều lần học và nhiều lần thi cho cùng học phần. Không được lấy mặc định bản ghi mới nhất, điểm cao nhất hoặc điểm vừa xuất hiện trên giao diện. Cần xác định quy tắc chọn **kết quả được sử dụng để kiểm tra tiên quyết**.

## 3. “Chưa chốt” phải được mô tả thành trạng thái rõ ràng

Trong hệ thống thực tế, cụm từ “chưa có điểm” có thể che giấu nhiều trường hợp khác nhau:

| Tình trạng dữ liệu | Điều có thể kết luận | Điều không được tự kết luận |
| --- | --- | --- |
| Chưa nhập một hoặc nhiều thành phần | Bằng chứng đánh giá chưa đủ | Sinh viên đã trượt |
| Đã nhập đủ nhưng còn là bản nháp | Có dữ liệu để xử lý nội bộ | Đã có kết quả học vụ có hiệu lực |
| Đang chờ duyệt hoặc chốt | Quy trình chưa hoàn tất theo trạng thái hiện tại | Điểm chắc chắn sẽ giữ nguyên |
| Đã chốt tại nguồn nhưng chưa đồng bộ | Nguồn đăng ký có thể đang thiếu dữ liệu cập nhật | Nguồn chưa đồng bộ chứng minh sinh viên không đạt |
| Điểm bị giữ hoặc kết quả chưa được phép sử dụng | Cần biết phạm vi và căn cứ của việc giữ kết quả | Cứ thấy điểm số là được dùng xét tiên quyết |
| Kết quả đã chốt, đang có đơn phúc khảo | Có kết quả hiện hành và có yêu cầu xem xét | Đơn phúc khảo tự động hủy hiệu lực kết quả hiện hành |
| Công nhận tín chỉ đang chờ phê duyệt | Có một hồ sơ xin thay thế bằng chứng hoàn thành | Đã được miễn hoặc đã đạt học phần |

Việc phúc khảo có làm tạm dừng sử dụng kết quả hiện hành hay không là một quy tắc riêng. Có cơ sở đào tạo tiếp tục dùng kết quả đã chốt cho đến khi có quyết định thay thế; một chính sách khác có thể quy định trạng thái treo. Bài phân tích phải ghi đúng cơ sở đào tạo, phiên bản và phạm vi áp dụng của quy tắc đó.

Để tránh nhập nhằng, nên lưu riêng:

- Trạng thái xử lý điểm: nháp, chờ duyệt, đã chốt, bị thay thế hoặc trạng thái tương đương của trường.
- Kết quả học vụ: đạt, không đạt hoặc chưa xác định được từ bằng chứng có hiệu lực.
- Quyền sử dụng kết quả: được dùng xét tiên quyết hay đang bị hạn chế theo quyết định cụ thể.
- Nguồn, phiên bản kết quả và thời điểm có hiệu lực.

## 4. Bối cảnh chính sách quyết định ý nghĩa của dữ liệu

Một lần kiểm tra điều kiện cần gắn với ít nhất các thông tin sau:

| Nhóm thông tin | Câu hỏi phải trả lời |
| --- | --- |
| Cơ sở đào tạo | Đơn vị nào ban hành và chịu trách nhiệm áp dụng quy định? |
| Chương trình của sinh viên | Sinh viên thuộc khóa, ngành, lộ trình và phiên bản chương trình nào? Có quyết định chuyển chương trình không? |
| Điều kiện tiên quyết | Học phần nào phải đạt? Có ngưỡng điểm, nhóm thay thế, công nhận tương đương hoặc điều kiện đồng thời không? |
| Quy chế kết quả học tập | Kết quả lần học/lần thi nào được sử dụng? Cách xử lý học lại và kết quả bị thay thế là gì? |
| Chính sách đăng ký | Có cho đăng ký có điều kiện khi điểm chưa chốt không? Được tự động hay cần người có thẩm quyền phê duyệt? |
| Mốc thời gian | Xét tại lúc gửi yêu cầu, lúc xác nhận, cuối đợt đăng ký hay hạn xác minh bổ sung? |
| Quy tắc chuyển tiếp | Sinh viên khóa cũ, hồ sơ đang xử lý và đăng ký đã xác nhận chịu phiên bản nào khi chính sách thay đổi? |

Không nhất thiết mọi chính sách đều có cùng số phiên bản hoặc cùng ngày hiệu lực. Cần lưu bộ phiên bản đã được xác định là áp dụng được với nhau trong trường hợp cụ thể. Nếu thiếu căn cứ chọn phiên bản, đó là vấn đề cần làm rõ; không dùng chính sách mới nhất của trường làm mặc định cho mọi khóa.

### Bộ chính sách giả định dùng xuyên suốt

Cơ sở đào tạo giả định **EDU-A** quy định cho ví dụ:

- Sinh viên khóa `K26`, chương trình `CT-CNTT-K26-v1` đăng ký `EDU201` trong kỳ `2027-1` phải đạt `EDU101`.
- Quy chế kết quả `KQ-v2` chỉ chấp nhận kết quả học phần đã chốt, có quyền sử dụng cho xét tiên quyết. Kết quả đạt của một lần học trước vẫn có giá trị khi lần học cải thiện chưa kết thúc; lần học mới chưa chốt không tự xóa kết quả đạt đó.
- Quy tắc tương đương `TD-v1` cho phép dùng quyết định công nhận tín chỉ đã phê duyệt và có hiệu lực nếu quyết định ghi rõ thay thế yêu cầu `EDU101` trong chương trình này.
- Chính sách đăng ký `DK-2027-1-v1` cho phép tiếp nhận đăng ký có điều kiện trong trường hợp **duy nhất**: sinh viên đã hoàn thành việc học `EDU101` ở kỳ trước, kết quả đang chờ chốt, chưa có bằng chứng không đạt có hiệu lực được chọn theo `KQ-v2`, và các điều kiện khác đều đã thỏa mãn.
- Kênh đăng ký của ví dụ được phép tự động xác nhận diện có điều kiện nói trên. Ngoại lệ ngoài phạm vi đó phải qua quyết định riêng của người có thẩm quyền, không phải quyền tự suy diễn của hệ thống.
- Một lần đăng ký có điều kiện được giữ một chỗ chính thức trong sức chứa lớp, nhưng hồ sơ đăng ký chưa được chuyển thành đăng ký chính thức vô điều kiện. Trong bài, “đăng ký có điều kiện” luôn mang nghĩa này.
- Hạn xác minh là `17:00 ngày 20/08/2027`, theo múi giờ của EDU-A. Sau hạn này, nếu chưa có bằng chứng hợp lệ thì phải kết thúc đăng ký có điều kiện với lý do chưa xác minh đúng hạn; không ghi sinh viên trượt học phần tiên quyết.
- Khi giải phóng chỗ, hệ thống xét người đứng đầu danh sách chờ theo thứ tự của `DK-2027-1-v1`, không tự động giao chỗ cho bất kỳ người vừa gửi yêu cầu nào.

Các mốc và cơ chế này chỉ là dữ liệu tình huống. Một trường không cho phép giữ chỗ khi điểm chưa chốt sẽ cho kết quả xử lý khác dù có cùng dữ liệu điểm.

## 5. Tách sự thật học vụ khỏi quyết định xử lý

### 5.1. Trạng thái của từng điều kiện

Với mỗi điều kiện bắt buộc, sử dụng ba trạng thái bằng chứng:

- **Đã thỏa mãn:** có bằng chứng hợp lệ, có hiệu lực và phù hợp với chương trình áp dụng.
- **Không thỏa mãn:** có bằng chứng hợp lệ đủ để kết luận điều kiện không đạt.
- **Chưa xác định:** chưa đủ bằng chứng để khẳng định một trong hai trạng thái trên.

Ví dụ, điểm thi tạm tính 7,0 nhưng kết quả học phần chưa chốt không chứng minh đã thỏa mãn tiên quyết. Ngược lại, nó cũng không chứng minh không thỏa mãn. Trạng thái phù hợp là chưa xác định, trừ khi có bằng chứng khác được chính sách chấp nhận.

Với nhóm điều kiện thay thế “đạt A **hoặc** được công nhận tương đương B”, một nhánh đã thỏa mãn có thể đủ dù nhánh kia đang chờ. Với điều kiện “đạt A **và** đạt B”, một nhánh chưa xác định khiến cả nhóm chưa được chứng minh, nếu chưa có nhánh nào đã đủ căn cứ kết luận không thỏa mãn. Phải biểu diễn đúng cấu trúc điều kiện, không đếm số ô điểm còn trống.

### 5.2. Kết quả xử lý tổng hợp

| Kết quả kiểm tra | Ý nghĩa | Hệ quả trước bước phân bổ chỗ |
| --- | --- | --- |
| Đủ điều kiện | Tất cả điều kiện bắt buộc đã được chứng minh tại thời điểm xét | Có thể tiếp tục xác nhận đăng ký nếu còn chỗ và yêu cầu còn hợp lệ |
| Không đủ điều kiện | Có ít nhất một điều kiện bắt buộc không thỏa mãn, đủ căn cứ và không có ngoại lệ áp dụng | Từ chối hoặc kết thúc yêu cầu theo quy trình; phải nêu căn cứ |
| Chờ xác minh | Thiếu bằng chứng hoặc thiếu căn cứ chính sách để ra quyết định cuối cùng | Không coi là đủ điều kiện; chỉ giữ chỗ nếu chính sách có cơ chế riêng cho trường hợp này |
| Đủ điều kiện có điều kiện | Bằng chứng học vụ vẫn còn phần chưa xác định, nhưng có chính sách/ngoại lệ hợp lệ cho tiếp tục trong phạm vi rõ ràng | Chỉ tiếp tục đúng quyền được cấp, thời hạn, nghĩa vụ và cơ chế giữ chỗ đã quy định |

“Đủ điều kiện có điều kiện” là **quyết định xử lý theo chính sách**, không phải một cách ghi rằng tiên quyết đã đạt. Hồ sơ vẫn phải giữ sự thật: điều kiện tiên quyết chưa được xác minh, căn cứ cho phép tiếp tục là điều khoản nào, và đến lúc nào phải hoàn tất xác minh.

Nếu đã có một căn cứ từ chối chắc chắn, chẳng hạn sinh viên đang bị đình chỉ đăng ký theo quyết định có hiệu lực, việc điểm tiên quyết còn chờ không xóa căn cứ đó. Kết quả có thể là không đủ điều kiện, kèm cả điều kiện bị chặn và điều kiện chưa xác minh. Tuy nhiên, thiếu căn cứ chọn chính sách hoặc thiếu thẩm quyền kết luận không được ngụy trang thành một lý do từ chối học vụ của sinh viên.

### 5.3. Không đồng nhất với trạng thái đăng ký

Một lần đăng ký có thể đang ở trạng thái nháp, đang kiểm tra, chờ xác minh, chờ chỗ, có điều kiện, chính thức hoặc kết thúc. Tên trạng thái cụ thể tùy hệ thống, nhưng cần bảo đảm:

- Đủ điều kiện không có nghĩa đã có chỗ.
- Có tên trong danh sách chờ không có nghĩa đã đăng ký thành công.
- Được giữ chỗ có điều kiện không có nghĩa tiên quyết đã hoàn tất.
- Hết hạn xác minh không có nghĩa kết quả học tập là không đạt.
- Cập nhật điểm không phải thao tác tạo một lần đăng ký mới.

## 6. Luồng quyết định cho một lần đăng ký

### Bước 1: Xác định đúng hồ sơ xét

Lấy sinh viên, lần đăng ký, lớp học phần đích, kỳ học và thời điểm xét. Xác định chương trình áp dụng cho khóa của sinh viên, kể cả quyết định chuyển chương trình nếu có. Quan hệ tiên quyết phải đến từ chương trình này, không chỉ từ thông tin mô tả chung của học phần.

### Bước 2: Thu thập bằng chứng đúng phạm vi

Tìm các kết quả học phần, lần học/lần thi liên quan và quyết định công nhận tín chỉ. Với mỗi bằng chứng, kiểm tra trạng thái chốt, hiệu lực, quyền sử dụng và quan hệ thay thế. Nếu bản đăng ký chỉ nhận dữ liệu đồng bộ, phải biết nguồn học vụ có thẩm quyền là gì và dữ liệu đang ở phiên bản nào.

Không gửi toàn bộ bảng điểm vào một quyết định nếu chỉ cần các học phần liên quan. Lưu mã tham chiếu, phiên bản và phần thông tin cần để giải thích kết luận.

### Bước 3: Chọn bằng chứng theo quy chế

Áp dụng quy tắc học lại, cải thiện, thi lại, thay thế và tương đương trước khi kết luận. Ví dụ tại EDU-A:

- Có kết quả đạt cũ còn hiệu lực: dùng được dù một lần học cải thiện đang chờ chốt.
- Chỉ có điểm tạm tính của lần học đầu: chưa xác định.
- Có quyết định công nhận tín chỉ đã phê duyệt, đúng phạm vi thay thế: có thể xác minh tiên quyết mà không cần chờ một kết quả nội bộ không còn cần thiết cho điều kiện đó.

Không cộng hai lần học hoặc hai kết quả tương đương thành hai lần hoàn thành cùng một yêu cầu. Việc công nhận tiên quyết và việc tính tín chỉ tích lũy là hai quyết định liên quan nhưng không đồng nhất.

### Bước 4: Kiểm tra cả những điều kiện không phải điểm

Kiểm tra đúng đợt đăng ký, đối tượng được phép học, giới hạn tín chỉ, trùng lịch, nghĩa vụ tài chính hoặc quyết định hạn chế đăng ký nếu chính sách yêu cầu. Mỗi điều kiện phải có căn cứ riêng.

Được linh hoạt với điểm chưa chốt không có nghĩa được bỏ qua trùng lịch, vượt tín chỉ hoặc nợ nghĩa vụ tài chính. Nếu còn một điều kiện khác chưa xác định mà chính sách có điều kiện không bao phủ, không được tự mở rộng quyền cho tiếp tục.

### Bước 5: Áp dụng cơ chế xử lý phần chưa xác định

Chỉ chuyển sang diện có điều kiện khi xác định được đầy đủ:

1. Điều khoản và phiên bản chính sách cho phép.
2. Sinh viên và lần đăng ký thuộc đúng phạm vi áp dụng.
3. Người hoặc kênh có thẩm quyền phê duyệt.
4. Hạn xác minh và bằng chứng cần bổ sung.
5. Quyền giữ chỗ, nghĩa vụ tài chính và hậu quả khi không hoàn thành.
6. Thông tin nào phải thông báo hoặc yêu cầu sinh viên xác nhận trước khi áp dụng.

Nếu chưa có cơ chế hợp lệ, để chờ xác minh hoặc xử lý theo quy định đã xác định; không tạo một trạng thái “tạm duyệt” vô thời hạn.

### Bước 6: Xác nhận trạng thái và chỗ theo cùng quyết định

Ngay trước khi xác nhận, kiểm tra lại những dữ kiện có thể thay đổi: phiên bản điểm, trạng thái lần đăng ký, lịch, hạn xác minh và chỗ trống. Việc cấp chỗ phải bảo đảm không có hai hồ sơ cùng nhận suất cuối. Một kết quả đủ điều kiện lưu từ vài phút trước không thể tự tạo thêm sức chứa.

Nếu lớp đã hết chỗ, xử lý danh sách chờ theo chính sách, kể cả sinh viên được phép đăng ký có điều kiện. Khi chỗ mở ra sau đó, phải xét lại điều kiện và hạn áp dụng trước khi cấp chỗ. Quyền giữ thứ tự chờ không tự động chứng minh tiên quyết.

## 7. Ví dụ tổng hợp tại EDU-A

Giả sử các sinh viên sau thuộc `CT-CNTT-K26-v1`, đang đăng ký `EDU201-01` trong đợt hợp lệ, trước hạn xác minh. Trừ khi dòng tình huống nói khác, các điều kiện ngoài tiên quyết đã thỏa mãn và lớp còn chỗ.

| Trường hợp | Bằng chứng về `EDU101` | Kết quả tiên quyết | Kết quả xử lý theo bộ chính sách giả định |
| --- | --- | --- | --- |
| An | Kết quả đạt đã chốt, có hiệu lực | Đã thỏa mãn | Đủ điều kiện; có thể xác nhận nếu bước cấp chỗ thành công |
| Bình | Điểm tạm 7,0; đã học xong kỳ trước; đang chờ chốt | Chưa xác định | Được đăng ký có điều kiện theo `DK-2027-1-v1`; không ghi tiên quyết đã đạt |
| Chi | Kết quả không đạt đã chốt; chưa có bằng chứng thay thế | Không thỏa mãn | Không đủ điều kiện; không dùng điểm dự kiến của một lần học tương lai để bù |
| Dũng | Có kết quả đạt lần học trước còn hiệu lực; lần học cải thiện chưa chốt | Đã thỏa mãn | Đủ điều kiện theo quy tắc chọn kết quả của `KQ-v2` |
| Hà | Không đạt đã chốt, đang phúc khảo; giả sử kết quả hiện hành vẫn có hiệu lực | Không thỏa mãn | Không đủ điều kiện theo kết quả hiện hành; xét lại nếu có quyết định thay thế |
| Lan | Hồ sơ công nhận tín chỉ mới được tiếp nhận, chưa phê duyệt | Chưa xác định | Chờ xác minh; chính sách có điều kiện của ví dụ không bao phủ hồ sơ này |
| Minh | Công nhận tín chỉ đã phê duyệt, có hiệu lực, ghi rõ thay thế `EDU101` | Đã thỏa mãn | Đủ điều kiện theo `TD-v1`, dù không có điểm số nội bộ của `EDU101` |
| Nam | Tình trạng điểm như Bình nhưng lớp đích trùng lịch và không có ngoại lệ hợp lệ | Chưa xác định | Không đủ điều kiện do trùng lịch; không cấp chỗ có điều kiện chỉ vì điểm đang chờ |

Nếu Bình thuộc một chương trình khóa khác không chịu `DK-2027-1-v1`, không thể sao chép kết quả “có điều kiện” của dòng trên. Phải xác định chính sách áp dụng cho Bình trước khi xử lý.

## 8. Khi điểm được chốt: xét lại cái gì?

Việc chốt điểm là tín hiệu để tìm những lần đăng ký đang phụ thuộc vào kết quả đó. Nó không phải mệnh lệnh chấp nhận mọi hồ sơ của sinh viên.

```mermaid
flowchart TD
    A[Kết quả học phần được cập nhật] --> B[Tìm lần đăng ký còn phụ thuộc]
    B --> C[Xác nhận phiên bản mới và hiệu lực]
    C --> D[Xét lại điều kiện theo chính sách áp dụng]
    D --> E{Kết luận hiện tại}
    E -->|Đã thỏa mãn| F[Kiểm tra điều kiện khác và quyền giữ chỗ]
    E -->|Không thỏa mãn| G[Xử lý đăng ký theo căn cứ và thẩm quyền]
    E -->|Chưa xác định| H[Giữ trạng thái phù hợp và theo dõi hạn]
    F --> I[Ghi nhận quyết định mới và thông báo]
    G --> I
    H --> I
```

### 8.1. Điểm chính thức xác nhận đạt

Với Bình, nếu điểm chính thức hợp lệ đến trước hạn, hệ thống xét lại và có thể chuyển đăng ký có điều kiện sang chính thức. Tuy nhiên vẫn cần kiểm tra các điều kiện có thể thay đổi, chẳng hạn lớp bị đổi lịch gây trùng, hồ sơ đã được sinh viên hủy hoặc có quyết định hạn chế đăng ký mới.

Nếu Bình chỉ ở danh sách chờ và chưa được cấp chỗ, điểm đạt chỉ giải quyết tiên quyết; Bình tiếp tục chờ theo thứ tự. Không được đổi thành chính thức khi không có chỗ.

### 8.2. Điểm chính thức xác nhận không đạt

Với đăng ký có điều kiện của Bình, hệ thống xử lý kết thúc theo `DK-2027-1-v1`, lưu kết quả không đạt được dùng làm căn cứ và giải phóng chỗ đúng một lần. Các vấn đề thu, hoàn, điều chỉnh học phí hoặc quyền truy cập lớp phải theo chính sách liên quan; không suy ra rằng hủy đăng ký luôn đồng nghĩa hoàn toàn bộ tiền.

Với một đăng ký đã chính thức trước đó, nếu kết quả tiên quyết bị sửa hoặc vô hiệu hóa, cần quy trình xem xét tác động và thẩm quyền xử lý. Không dùng cơ chế hủy tự động dành cho hồ sơ có điều kiện để âm thầm xóa một đăng ký chính thức, đặc biệt khi sinh viên đã bắt đầu học hoặc có kết quả đánh giá.

### 8.3. Đến hạn vẫn chưa chốt

Tại EDU-A, hết hạn mà chưa có bằng chứng hợp lệ thì kết thúc đăng ký có điều kiện với lý do **chưa hoàn thành xác minh đúng hạn**. Hồ sơ điểm của `EDU101` vẫn chưa xác định; không được tạo điểm không đạt.

Cần phân biệt lý do chậm do sinh viên chưa nộp hồ sơ với lỗi chốt điểm hoặc đồng bộ của nhà trường. Nếu có cơ chế gia hạn, phải có quyết định hợp lệ, hạn mới và phạm vi tác động trước khi giữ chỗ quá hạn. Worker xử lý đăng ký không tự sửa ngày hạn để tránh hủy hồ sơ.

### 8.4. Điểm đến muộn hoặc phúc khảo thay đổi kết quả

Nếu chỗ của Bình đã giải phóng đúng quy định, kết quả đạt đến sau hạn không tự khôi phục chỗ cũ. Cần xét điều kiện đăng ký bổ sung hoặc khôi phục theo chính sách, trạng thái lớp và danh sách chờ hiện tại.

Tương tự, Hà được phúc khảo từ không đạt sang đạt chỉ được xét lại từ quyết định có hiệu lực. Một lần đăng ký từng bị từ chối không tự biến thành đăng ký chính thức; phải kiểm tra yêu cầu còn hiệu lực, thời hạn và chỗ. Nếu cần mở lại hồ sơ, lưu quan hệ với quyết định cũ thay vì viết đè lịch sử.

## 9. Tranh suất cuối và tính nhất quán của quyết định

Giả sử `EDU201-01` còn một chỗ. Bình được phép đăng ký có điều kiện; An đã đủ điều kiện hoàn toàn. Chính sách giả định không đặt ưu tiên cho An chỉ vì điểm đã chốt. Chỗ được phân bổ theo cơ chế và thứ tự đã công bố của `DK-2027-1-v1`.

Các bất biến nghiệp vụ cần giữ:

1. Tổng số đăng ký chính thức cộng đăng ký có điều kiện đang giữ chỗ không vượt sức chứa được phép.
2. Một lần đăng ký không đồng thời vừa giữ chỗ vừa được tính là một người chờ chưa có chỗ.
3. Nhận lại cùng một cập nhật điểm không tạo thêm đăng ký, chiếm thêm chỗ hoặc giải phóng cùng chỗ hai lần.
4. Quyết định dựa trên phiên bản điểm cũ không ghi đè một quyết định đã dùng phiên bản mới hơn.
5. Chỗ vừa giải phóng phải được xử lý theo danh sách chờ và thời hạn áp dụng, không để một lượt xét lại điểm bỏ qua thứ tự.

Ví dụ, Bình đã được cấp suất cuối có điều kiện. Khi điểm đạt được chốt, thao tác chuyển sang chính thức chỉ đổi loại hồ sơ giữ chỗ, không trừ thêm một chỗ. Khi điểm không đạt, chỗ được giải phóng một lần và có thể được đề nghị cho người đứng đầu danh sách chờ sau khi kiểm tra lại điều kiện của người đó.

Nếu hai cập nhật “đạt phiên bản 4” và “đã sửa thành không đạt phiên bản 5” tới hệ thống không theo thứ tự, phải căn cứ quan hệ phiên bản có thẩm quyền của nguồn, không chỉ thứ tự nhận thông báo. Cách triển khai có thể khác nhau, nhưng kết quả nghiệp vụ phải dùng đúng kết quả hiện hành và giữ được lịch sử.

## 10. Bản ghi quyết định đủ để giải thích và xét lại

Một quyết định nên lưu các dữ kiện cần thiết sau. Đây là gợi ý nội dung nghiệp vụ, không phải bắt buộc mọi hệ thống dùng một cấu trúc kỹ thuật giống nhau.

```yaml
decisionId: DEC-4108-01
registrationAttemptId: REG-4108
institutionId: EDU-A
curriculumVersion: CT-CNTT-K26-v1
targetSectionId: EDU201-01
targetTermId: 2027-1
policyReferences:
  academicResult: KQ-v2
  equivalence: TD-v1
  registration: DK-2027-1-v1
prerequisite:
  courseId: EDU101
  evidenceState: UNDETERMINED
  reason: RESULT_AWAITING_FINALIZATION
  evidenceReference: EDU101-LEARNING-ATTEMPT-02
  evidenceVersion: 3
overallDecision: CONDITIONALLY_ELIGIBLE
registrationState: CONDITIONAL
seatAllocation: HELD
verificationDeadline: "2027-08-20T17:00:00+07:00"
reevaluationTriggers:
  - AUTHORITATIVE_RESULT_CHANGED
  - VERIFICATION_DEADLINE_REACHED
```

Ví dụ dùng `+07:00` làm múi giờ giả định của EDU-A. Bản ghi thực tế còn cần thời điểm xét, người hoặc kênh ra quyết định, phiên bản lần đăng ký, kết quả các điều kiện khác và mối liên hệ với quyết định trước. Không chỉ lưu `true/false`, vì cờ đó không giải thích được “chưa đủ dữ liệu” khác “không đạt” ở đâu.

Khi xét lại, tạo bản ghi quyết định tiếp theo và đánh dấu quan hệ thay thế. Bằng chứng mới có thể thay đổi kết luận hiện tại nhưng không được làm mất dấu rằng hồ sơ ban đầu được xử lý hợp lệ theo dữ kiện và chính sách tại thời điểm đó.

## 11. Thông báo để sinh viên hiểu đúng trạng thái

Thông báo phải nói điều sinh viên có thể làm, điều còn thiếu và mốc tiếp theo. Tránh thông báo “Đăng ký thành công” nếu thực chất chỉ mới tiếp nhận yêu cầu.

### Được giữ chỗ có điều kiện

> Bạn được giữ một chỗ tại lớp EDU201-01 theo diện đăng ký có điều kiện. Kết quả EDU101 đang chờ chốt, chưa được xác nhận đạt tiên quyết. Hạn xác minh là 17:00 ngày 20/08/2027 theo giờ EDU-A. Nếu đến hạn vẫn chưa có kết quả hợp lệ, đăng ký có điều kiện sẽ kết thúc theo DK-2027-1-v1.

### Chờ xác minh, chưa giữ chỗ

> Yêu cầu đang chờ quyết định công nhận tín chỉ thay thế EDU101. Bạn chưa được cấp chỗ trong lớp EDU201-01. Hệ thống sẽ xét lại khi có quyết định có hiệu lực; việc cấp chỗ còn phụ thuộc thời hạn đăng ký và tình trạng lớp.

### Không đủ điều kiện theo kết quả hiện hành

> Kết quả EDU101 hiện hành chưa đáp ứng tiên quyết của chương trình CT-CNTT-K26-v1. Đơn phúc khảo đã được ghi nhận nhưng chưa có quyết định thay thế kết quả. Yêu cầu đăng ký chưa được chấp nhận; nếu kết quả thay đổi, hồ sơ sẽ được xét lại theo quy định áp dụng.

Với lỗi nguồn hoặc đồng bộ, thông báo lỗi xác minh và kênh xử lý; không nói sinh viên không đạt. Với hạn xác minh, ghi rõ múi giờ và không để một thông báo cũ tiếp tục hiển thị như quyết định hiện hành.

## Sản phẩm mẫu: hồ sơ REG-4108 từ tiếp nhận đến xác nhận

### Đầu vào và phạm vi

Bình thuộc `K26`, `CT-CNTT-K26-v1` tại EDU-A, yêu cầu vào `EDU201-01`, kỳ `2027-1`. Áp dụng nguyên bộ `KQ-v2`, `TD-v1`, `DK-2027-1-v1` ở mục 4. Tại 09:00 ngày 19/08/2027, lớp có 39/40 chỗ đang giữ; Bình được xét trước An theo thứ tự công bố. Mọi điều kiện ngoài tiên quyết đã thỏa mãn và không thay đổi trong luồng chính. Các thời điểm dưới đây đều theo `+07:00`.

Bằng chứng `EDU101-LEARNING-ATTEMPT-02` phiên bản 3 ghi nhận Bình đã hoàn thành việc học kỳ trước, còn chờ chốt; không có kết quả không đạt có hiệu lực được chọn theo `KQ-v2`. Hồ sơ `REG-4108` vì vậy thuộc đúng diện có điều kiện. Hạn xác minh là 17:00 ngày 20/08/2027. Ví dụ YAML ở mục 10 là ảnh chụp quyết định đầu tiên, không phải kết quả tiên quyết đã đạt.

### Sản phẩm đầu ra: sổ quyết định và tiêu chí nghiệm thu

| Mốc và căn cứ | Quyết định của REG-4108 | Trạng thái học vụ và đăng ký | Chỗ sau xử lý | Lịch sử và thông báo |
| --- | --- | --- | --- | --- |
| 19/08, 09:00: bằng chứng phiên bản 3 chưa chốt; mọi điều kiện khác đạt | `DEC-4108-01`: đủ điều kiện có điều kiện theo `DK-2027-1-v1` | Tiên quyết chưa xác định; đăng ký có điều kiện | Bình giữ 1 chỗ; tổng lớp 40/40 | Lưu nguồn, phiên bản 3, bộ chính sách, thẩm quyền, hạn xác minh; gửi thông báo giữ chỗ có điều kiện ở mục 11 |
| An gửi yêu cầu sau khi Bình đã giữ suất cuối | An đủ điều kiện nhưng chưa được cấp chỗ | An ở đầu danh sách chờ; REG-4108 không đổi | Tổng lớp vẫn 40/40 | Thông báo An đang chờ chỗ, không hứa đã đăng ký thành công |
| 20/08, 16:31: nhận kết quả phiên bản 4 đã chốt đạt, hiệu lực từ 16:00; còn trước hạn | `DEC-4108-02` thay thế kết luận của `DEC-4108-01` sau khi xét lại | Tiên quyết đã thỏa mãn; đăng ký chính thức | Bình tiếp tục giữ cùng 1 chỗ; tổng vẫn 40/40 | Lưu phiên bản 4 và quan hệ với quyết định cũ; thông báo xác nhận chính thức; An tiếp tục chờ |
| Nhận lại đúng thông báo phiên bản 4 | Không phát sinh tác động đăng ký mới | Giữ kết luận hiện hành của `DEC-4108-02` | Không cấp thêm hoặc giải phóng chỗ | Có thể ghi nhận lần nhận lặp để đối soát, không nhân đôi hồ sơ hay thông báo thành công |

Bộ tiêu chí chấp nhận cho luồng này:

1. **Cho trước** Bình đáp ứng đầy đủ phạm vi có điều kiện và còn suất cuối; **khi** xác nhận `REG-4108`; **thì** ghi tiên quyết chưa xác định, đăng ký có điều kiện, giữ đúng một chỗ và gắn hạn xác minh cùng chính sách.
2. **Cho trước** An đến sau khi tổng giữ chỗ đã là 40; **khi** An đủ điều kiện; **thì** ghi chờ chỗ theo thứ tự, không vượt người đang giữ chỗ chỉ vì An có điểm đã chốt.
3. **Cho trước** kết quả phiên bản 4 hợp lệ đến trước hạn và điều kiện khác vẫn đạt; **khi** xét lại; **thì** chuyển Bình sang chính thức, nối lịch sử quyết định và giữ nguyên tổng 40 chỗ.
4. **Cho trước** phiên bản 4 đã được xử lý; **khi** nhận lại cùng thông báo; **thì** không tạo lần đăng ký mới, không tăng sức chứa sử dụng và không quay về phiên bản 3.
5. **Cho trước** chưa có kết quả hợp lệ sau hạn, không có gia hạn; **khi** kết thúc đăng ký có điều kiện; **thì** ghi lý do chưa xác minh đúng hạn, giải phóng một chỗ đúng một lần và xét người đầu danh sách chờ sau khi kiểm tra lại điều kiện.

### Nhánh ngoại lệ: quá hạn rồi mới có điểm đạt

Đây là nhánh **thay thế** cho bước nhận phiên bản 4 trước hạn, không cộng dồn với luồng chính. Giả sử hết hạn vẫn chưa có bằng chứng hợp lệ và không có gia hạn: `REG-4108` kết thúc vì chưa xác minh đúng hạn, tổng giữ chỗ giảm từ 40 xuống 39. Nếu An vẫn đủ điều kiện khi được xét và chấp nhận chỗ theo quy trình, tổng trở lại 40. Điểm đạt của Bình đến sau đó chỉ cập nhật bằng chứng và căn cứ xét tiếp; không tự khôi phục `REG-4108` hoặc lấy chỗ của An. Cần ghi một quyết định mới về khả năng đăng ký bổ sung/khôi phục theo chính sách, yêu cầu còn hiệu lực và chỗ thực tế.

### Vì sao thiết kế như vậy?

1. **Ba kết luận tách riêng:** trạng thái bằng chứng, quyết định cho tiếp tục và quyền giữ chỗ được ghi độc lập. Nhờ đó thông báo giữ chỗ không biến thành bằng chứng đã đạt `EDU101`.
2. **Căn cứ được đóng theo phạm vi:** mỗi quyết định tham chiếu cơ sở, khóa, chương trình và bộ chính sách cụ thể. Có thể giải thích vì sao cùng điểm tạm nhưng sinh viên thuộc khóa khác chưa chắc được xử lý như Bình.
3. **Xét lại nối lịch sử, không viết đè:** phiên bản 4 làm thay đổi kết luận hiện hành nhưng không xóa tính hợp lệ của quyết định có điều kiện trước đó. Đây là căn cứ xử lý khiếu nại và đối soát điểm đến muộn.
4. **Chỗ là quyền có giới hạn:** chuyển loại đăng ký chỉ giữ nguyên chỗ đã cấp, còn hết hạn mới giải phóng. Cách này giữ công bằng với An và ngăn cấp hoặc thu hồi chỗ hai lần khi nhận thông báo lặp.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Điểm trống thì gán “không đạt” | Dùng thiếu dữ liệu làm bằng chứng phủ định; sinh viên bị từ chối sai và lịch sử học vụ bị bẩn | Sai: chờ chốt = trượt. Đúng: ghi chưa xác định, mã lý do thiếu bằng chứng; chỉ kết luận không đạt từ kết quả có hiệu lực |
| Điểm thi tạm 7,0 thì xác nhận đã đạt tiên quyết | Nhầm lần thi với kết quả học phần và bỏ qua thẩm quyền chốt | Chọn kết quả học phần theo `KQ-v2`; nếu thuộc diện cho phép thì ghi đăng ký có điều kiện, không ghi tiên quyết đã đạt |
| Áp dụng chính sách mới nhất cho mọi sinh viên | Bỏ qua khóa, chương trình, cơ sở và chuyển tiếp; quyền học vụ bị thay đổi ngoài phạm vi | Chọn bộ chính sách theo hồ sơ sinh viên và thời điểm hiệu lực; thiếu căn cứ chọn phiên bản thì chuyển xác minh chính sách, không tự kết luận lỗi của sinh viên |
| Lần học cải thiện chưa chốt làm mất kết quả đạt cũ | Chọn bản ghi mới nhất thay cho quy tắc sử dụng kết quả; phát sinh chờ hoặc từ chối không cần thiết | Với EDU-A, giữ bằng chứng đạt cũ còn hiệu lực theo `KQ-v2`; lưu rõ lần học/lần thi và quan hệ thay thế khi thực sự có quyết định mới |
| Phúc khảo hoặc hồ sơ công nhận tín chỉ vừa tiếp nhận được coi là đã đạt | Nhầm yêu cầu đang xử lý với quyết định có hiệu lực; chấp nhận đăng ký không có căn cứ | Với Hà, dùng kết quả hiện hành đến khi bị thay thế; với Lan, chờ quyết định công nhận. Chỉ dùng bằng chứng đã phê duyệt, đúng phạm vi chương trình |
| Chốt đạt là cấp thêm một chỗ; hết hạn là hủy toàn bộ lịch sử | Gộp xét điều kiện với phân bổ chỗ; có thể vượt sức chứa hoặc không giải thích được lý do kết thúc | Chuyển có điều kiện sang chính thức giữ nguyên chỗ; hết hạn giải phóng đúng một lần, lưu lý do chưa xác minh đúng hạn và xét lại người chờ |
| Nhận thông báo cũ hoặc lặp thì áp lại quyết định | Dựa vào thứ tự nhận thay vì phiên bản có thẩm quyền; có thể đảo kết luận mới, chiếm hoặc giải phóng chỗ lặp | Đối chiếu quan hệ phiên bản và quyết định hiện hành; không cho phiên bản 4 ghi đè phiên bản 5, xử lý lặp không tạo tác động học vụ lần hai |

## Bài thực hành

Dùng bộ chính sách giả định EDU-A ở mục 4. Mọi sinh viên dưới đây thuộc `CT-CNTT-K26-v1`, đăng ký `EDU201-01` kỳ `2027-1` trong đợt hợp lệ. Trừ dữ kiện nêu khác, các điều kiện ngoài tiên quyết đều đã thỏa mãn. Bốn bài **độc lập**, không cộng dồn chỗ hoặc quyết định giữa các bài.

### Bài 1. Phân loại bằng chứng trước khi xử lý

**Đầu vào:** Lan chỉ có hồ sơ xin công nhận tín chỉ thay thế `EDU101` mới tiếp nhận; Minh có quyết định đã phê duyệt, có hiệu lực và ghi rõ thay thế `EDU101` trong chương trình đang áp dụng; Chi có kết quả không đạt đã chốt, chưa có bằng chứng thay thế. Chưa cấp chỗ cho ai.

**Đầu ra:** Lập bảng ba dòng, mỗi dòng có trạng thái tiên quyết, kết quả xử lý tổng hợp, bằng chứng được dùng và lý do. Nêu riêng vì sao không được ghi cả ba là “đăng ký thành công”.

### Bài 2. Ca A: suất cuối và chuyển chính thức

**Đầu vào:** Lớp có sức chứa 40 và 39 hồ sơ giữ chỗ. Bình đã hoàn thành `EDU101` kỳ trước, điểm đang chờ chốt, thuộc diện được đăng ký có điều kiện. Bình được cấp chỗ còn lại theo đúng thứ tự của chính sách. An đủ điều kiện nhưng yêu cầu đến sau, được ghi vào đầu danh sách chờ. Trước hạn xác minh, kết quả chính thức của Bình là đạt; các điều kiện khác không đổi.

**Đầu ra:** Lập bảng trước cấp chỗ, sau cấp chỗ và sau chốt đạt, ghi tổng giữ chỗ cùng trạng thái của Bình và An. Trả lời có cần trừ thêm chỗ khi chuyển Bình thành chính thức hay cho An vượt Bình không. Liệt kê căn cứ cần lưu cho lần xét lại.

### Bài 3. Ca B: hết hạn và điểm đến muộn

**Đầu vào:** Bắt đầu lại từ lớp có 39/40 hồ sơ giữ chỗ, Bình nhận suất cuối có điều kiện và An ở đầu danh sách chờ. Đến hạn xác minh vẫn chưa có kết quả hợp lệ, không có quyết định gia hạn. Sau khi chỗ được giải phóng và An được xác nhận vào lớp đúng quy trình, điểm đạt của Bình mới đến.

**Đầu ra:** Viết chuỗi bốn mốc: Bình giữ chỗ, kết thúc do hết hạn, An nhận chỗ, điểm đạt đến muộn. Mỗi mốc ghi trạng thái của Bình, tổng chỗ và căn cứ; soạn thông báo kết thúc cho Bình trong 2–3 câu, không gán kết quả không đạt. Nêu có được tự lấy lại chỗ của An không và hồ sơ nào phải lưu.

### Bài 4. Ca C: học cải thiện và thứ tự sự kiện

**Đầu vào:** Dũng có kết quả đạt `EDU101` của lần học trước còn hiệu lực, đang học cải thiện với kết quả chưa chốt. Hà có kết quả không đạt phiên bản 4 còn hiệu lực và có đơn phúc khảo. Nguồn học vụ ban hành quyết định thay thế của Hà thành đạt ở phiên bản 5; hệ thống đăng ký nhận phiên bản 5 trước, rồi mới nhận lại thông báo phiên bản 4. Chưa giả định ai đã được cấp chỗ; không có dữ kiện sức chứa để kết luận phân bổ.

**Đầu ra:** Kết luận tiên quyết cho Dũng, cho Hà trước và sau quyết định phiên bản 5. Thiết kế bốn tiêu chí chấp nhận cho việc chọn kết quả, nhận sự kiện sai thứ tự, nhận lặp và tách đủ điều kiện khỏi cấp chỗ. Liệt kê trường thông tin cần lưu để tái hiện quyết định, không mặc định cả hai đã đăng ký thành công.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

### Bài 1

| Sinh viên | Tiên quyết | Kết quả xử lý và căn cứ |
| --- | --- | --- |
| Lan | Chưa xác định | Chờ xác minh: hồ sơ mới tiếp nhận chưa là quyết định công nhận; diện có điều kiện của `DK-2027-1-v1` không bao phủ trường hợp này |
| Minh | Đã thỏa mãn | Đủ điều kiện theo quyết định công nhận có hiệu lực, đúng phạm vi của `TD-v1`; có thể chuyển bước cấp chỗ |
| Chi | Không thỏa mãn | Không đủ điều kiện: có kết quả không đạt hiện hành và chưa có bằng chứng thay thế được chấp nhận |

Không ai được mô tả là đã đăng ký thành công từ bảng này: Lan chưa được xác minh, Chi bị chặn, còn Minh mới đủ điều kiện và chưa được cấp chỗ. Kết luận điều kiện không thay thế thao tác xác nhận đăng ký.

### Bài 2

| Mốc | Bình | An | Tổng giữ chỗ |
| --- | --- | --- | --- |
| Trước cấp suất cuối | Chưa giữ chỗ | Chưa vào hàng chờ theo dữ kiện | 39/40 |
| Bình được cấp chỗ; An đến sau | Có điều kiện, giữ 1 chỗ | Đủ điều kiện, chờ chỗ | 40/40 |
| Bình có kết quả đạt trước hạn | Chính thức, tiếp tục giữ cùng chỗ | Tiếp tục chờ | 40/40 |

Không trừ thêm chỗ. Bình đã giữ chỗ; chuyển có điều kiện sang chính thức không phải cấp chỗ lần hai. An không vượt Bình vì chính sách giả định không có ưu tiên vượt người đang giữ chỗ chỉ do khác trạng thái điểm. Lưu `CT-CNTT-K26-v1`, `KQ-v2`, `TD-v1`, `DK-2027-1-v1`, phiên bản bằng chứng trước/sau, nguồn, hiệu lực, thời điểm xét, kết quả kiểm tra điều kiện khác, quyền giữ chỗ và quan hệ giữa các quyết định.

### Bài 3

| Mốc | Trạng thái của Bình | Tổng giữ chỗ | Căn cứ |
| --- | --- | --- | --- |
| Bình nhận suất cuối | Có điều kiện; tiên quyết chưa xác định | 40/40 | Đúng diện cho phép của `DK-2027-1-v1` |
| Hết hạn, không gia hạn | Kết thúc vì chưa xác minh đúng hạn | 39/40 | Chưa có bằng chứng hợp lệ; giải phóng đúng một lần |
| An được xác nhận | Hồ sơ của Bình vẫn kết thúc | 40/40 | An được kiểm tra lại điều kiện và cấp chỗ theo danh sách chờ |
| Bình có điểm đạt đến muộn | Bằng chứng tiên quyết đã đạt; hồ sơ cũ chưa tự khôi phục | 40/40 | Cần xét khả năng đăng ký bổ sung hoặc khôi phục theo chính sách và chỗ thực tế |

Thông báo mẫu: “Đăng ký có điều kiện của bạn tại EDU201-01 đã kết thúc vì chưa có bằng chứng hợp lệ trước hạn 17:00 ngày 20/08/2027 theo giờ EDU-A, theo DK-2027-1-v1. Đây không phải kết luận bạn trượt EDU101; kết quả đạt đến muộn sẽ được dùng khi xét khả năng đăng ký bổ sung hoặc khôi phục theo quy định và tình trạng lớp.”

Sau khi An được cấp chỗ hợp lệ, điểm đạt của Bình không tự thu hồi chỗ của An. Ngoài bộ chương trình/chính sách và phiên bản bằng chứng, phải lưu sự kiện đến hạn, không gia hạn, quyết định kết thúc, giải phóng chỗ, kiểm tra lại An, cấp chỗ tiếp theo và kết quả đến muộn. Không sửa lịch sử thành một lần từ chối do điểm không đạt.

### Bài 4

Theo `KQ-v2`, Dũng vẫn có bằng chứng đạt từ lần học trước nên tiên quyết đã thỏa mãn. Hà trước quyết định thay thế vẫn không thỏa mãn theo phiên bản 4; sau khi phiên bản 5 đạt có hiệu lực thì tiên quyết đã thỏa mãn. Đơn phúc khảo tự nó không thay thế kết quả. Bốn tiêu chí gợi ý:

1. Có kết quả đạt cũ còn hiệu lực và lần cải thiện chưa chốt thì vẫn chọn kết quả đạt cũ theo `KQ-v2`, không làm Dũng thành chưa xác định.
2. Đã dùng quyết định phiên bản 5 có hiệu lực thì nhận lại phiên bản 4 không đảo kết luận về không đạt, vì quan hệ thay thế của nguồn có thẩm quyền quyết định kết quả hiện hành.
3. Nhận lặp phiên bản 5 không tạo thêm lần đăng ký hoặc tác động chỗ, vì đó không phải một sự kiện học vụ mới.
4. Tiên quyết đã thỏa mãn chỉ cho phép xét các bước tiếp theo; chưa có dữ kiện cấp chỗ thì không ghi Dũng hoặc Hà đã đăng ký chính thức, nhất là không mặc định cả hai nhận suất cuối.

Lưu cơ sở EDU-A, khóa, `CT-CNTT-K26-v1`, bộ chính sách áp dụng; tham chiếu lần học/lần thi hoặc quyết định phúc khảo, nguồn, phiên bản 4/5, quan hệ thay thế và thời điểm hiệu lực; thời điểm xét, lần đăng ký và phiên bản hồ sơ; lý do lựa chọn bằng chứng, trạng thái chỗ và liên kết quyết định cũ/mới. Như vậy có thể phân biệt thứ tự nhận thông báo với thứ tự hiệu lực và tái hiện căn cứ tại từng thời điểm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một điểm thi đã nhập đủ chưa chắc là bằng chứng đạt học phần được dùng xét tiên quyết?
2. Nhóm “đạt A hoặc có công nhận tương đương B” có A đã đạt, B chưa xác định khác gì nhóm “đạt A và đạt B” với cùng trạng thái bằng chứng?
3. Hai sinh viên có cùng điểm tạm nhưng thuộc hai khóa khác nhau có thể nhận kết quả xử lý khác nhau không? Cần kiểm tra căn cứ nào trước?
4. Nguồn học vụ đã chốt điểm nhưng hệ thống đăng ký chưa đồng bộ thì nên mô tả vấn đề ra sao, thay vì quy lỗi học vụ cho sinh viên?
5. Khi đang xét chuyển có điều kiện sang chính thức mà lớp vừa đổi lịch, vì sao phải kiểm tra lại trùng lịch dù điểm đã đạt?
6. Vì sao kết quả tiên quyết bị sửa của một đăng ký đã chính thức không nên bị xử lý bằng cơ chế hết hạn của đăng ký có điều kiện?

## Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Điểm lần thi chỉ là một thành phần bằng chứng. Kết quả học phần còn phụ thuộc thành phần đánh giá, điều kiện, thẩm quyền chốt và quyền sử dụng; phải chọn kết quả có hiệu lực theo quy chế áp dụng.
2. Với nhóm “hoặc”, A đã thỏa mãn đủ chứng minh nhóm nếu đúng quy tắc thay thế. Với nhóm “và”, B chưa xác định khiến nhóm chưa được chứng minh hoàn toàn; không được bỏ qua B hoặc gán B không đạt chỉ vì thiếu dữ liệu.
3. Có thể khác, vì mỗi khóa có thể chịu chương trình, chính sách đăng ký và quy tắc chuyển tiếp khác nhau. Trước hết xác định cơ sở, chương trình áp dụng, thời điểm hiệu lực và bộ phiên bản chính sách, không sao chép kết quả từ người cùng điểm.
4. Ghi vấn đề xác minh/cập nhật dữ liệu, kiểm tra nguồn có thẩm quyền và phiên bản cần đồng bộ; thông báo kênh xử lý. Thiếu dữ liệu ở bản đăng ký không chứng minh không đạt, cũng không cho phép tự lấy điểm tạm làm chính thức.
5. Điểm đạt chỉ giải quyết điều kiện tiên quyết. Trùng lịch là điều kiện độc lập có thể thay đổi; phải dùng lịch hiện hành và ngoại lệ hợp lệ nếu có, không tiếp tục chỉ dựa trên lần kiểm tra cũ.
6. Đăng ký chính thức đã tạo quyền và có thể có hoạt động học/đánh giá phát sinh, còn cơ chế hết hạn chỉ được thiết kế cho phạm vi có điều kiện. Cần xem xét tác động, căn cứ và thẩm quyền riêng, lưu lịch sử thay vì âm thầm xóa hồ sơ chính thức.

</details>

## Checklist nghiệm thu

- [ ] Có phân biệt học phần, lớp học phần, kỳ học, lần đăng ký, lần học và lần thi.
- [ ] Có xác định chương trình áp dụng cho khóa của sinh viên, không dùng quan hệ tiên quyết chung một cách mơ hồ.
- [ ] Có cơ sở đào tạo, phiên bản chính sách, hiệu lực và quy tắc chuyển tiếp rõ ràng.
- [ ] Có trạng thái “chưa xác định” khác với “không thỏa mãn”.
- [ ] Có quy tắc chọn kết quả khi học lại, cải thiện, thi lại và công nhận tín chỉ.
- [ ] Có nêu rõ phúc khảo ảnh hưởng thế nào đến hiệu lực kết quả hiện hành.
- [ ] Có phân biệt kết quả kiểm tra điều kiện với việc cấp chỗ và trạng thái đăng ký.
- [ ] Có căn cứ, thẩm quyền, hạn xác minh và hậu quả cho đăng ký có điều kiện.
- [ ] Có xử lý hết hạn, điểm đến muộn, điểm bị sửa và dữ liệu chưa đồng bộ mà không tạo kết quả học tập giả.
- [ ] Có kiểm chứng trùng lịch, suất cuối và danh sách chờ; không cấp hoặc giải phóng chỗ hai lần.
- [ ] Có lịch sử bằng chứng và quyết định để giải thích, khiếu nại và xét lại.

## Kết luận

Điểm chưa chốt là sự thiếu chắc chắn về bằng chứng, không tự động là kết quả không đạt. Một quyết định đúng phải trả lời riêng ba câu hỏi: **điều kiện đã được chứng minh chưa, chính sách cho phép xử lý thế nào, và lần đăng ký có thực sự được cấp chỗ hay chưa**. Khi ba lớp này được tách rõ và gắn với chương trình của từng khóa cùng phiên bản chính sách cụ thể, việc chốt điểm, học lại, phúc khảo hoặc công nhận tín chỉ có thể dẫn đến xét lại nhất quán mà không phá vỡ lịch sử học vụ và công bằng phân bổ chỗ.

## Tài liệu tham khảo

Các nguồn dưới đây là căn cứ tra cứu khung đào tạo và cách mô tả bằng chứng, không phải nguồn ban hành bộ chính sách giả định EDU-A. Khi áp dụng thực tế phải kiểm tra hiệu lực văn bản, quy chế của cơ sở và quy định cho đúng khóa; không suy ra quyền giữ chỗ có điều kiện chỉ từ một chuẩn dữ liệu.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Tra cứu khung tổ chức đào tạo, đánh giá kết quả học tập, học lại và công nhận kết quả để đối chiếu với quy chế cụ thể của trường; kiểm tra văn bản sửa đổi/thay thế và hiệu lực tại [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
2. **European Commission, ECTS Users’ Guide (2015)**. Tra cứu quan hệ giữa kết quả học tập, trao tín chỉ và công nhận tín chỉ; hỗ trợ phân biệt điểm tạm với bằng chứng hoàn thành đã được cơ sở có thẩm quyền xác nhận. Tìm đúng tên tài liệu tại [cổng giáo dục của Ủy ban châu Âu](https://education.ec.europa.eu/).
3. **1EdTech, Comprehensive Learner Record (CLR) Standard**. Tra cứu cách mô tả thành tựu học tập, đơn vị xác nhận và bằng chứng liên quan, làm cơ sở thiết kế tham chiếu bằng chứng khi xét lại điều kiện; chuẩn không quyết định chính sách tiên quyết của từng trường. Tra cứu chuẩn tại [1EdTech](https://www.1edtech.org/).
