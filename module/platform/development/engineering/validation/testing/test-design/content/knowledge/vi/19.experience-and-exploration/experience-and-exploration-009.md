# Nhận diện thiên lệch khi chỉ thử theo kinh nghiệm quen thuộc

Kinh nghiệm giúp người kiểm thử nhận ra dấu hiệu bất thường, chọn dữ liệu có khả năng làm lộ lỗi và hiểu cách người dùng thực sự làm việc. Tuy nhiên, khi chỉ dựa vào những gì đã quen, người kiểm thử dễ lặp lại các đường đi cũ, kiểm tra điều mình mong đợi và bỏ qua tình huống ít gặp. Một bộ test có thể chạy rất nhiều lần mà vẫn không chạm đến rủi ro mới.

**Thiên lệch nhận thức (cognitive bias)** là xu hướng suy nghĩ hoặc đánh giá theo một lối quen thuộc khiến ta chú ý đến một số thông tin và xem nhẹ thông tin khác. Trong kiểm thử, thiên lệch có thể ảnh hưởng đến cách đọc yêu cầu, chọn dữ liệu, đặt giả thuyết, diễn giải kết quả và quyết định dừng kiểm tra.

Bài học này tập trung vào việc nhận diện thiên lệch khi thiết kế và thực hiện kiểm thử dựa trên kinh nghiệm. Mục tiêu không phải loại bỏ kinh nghiệm, mà là biến kinh nghiệm thành giả thuyết có thể kiểm tra, bổ sung góc nhìn độc lập và dùng bằng chứng để quyết định phạm vi. Người kiểm thử cần biết mình đang dựa vào giả định nào, giả định đó đến từ đâu và điều gì có thể chứng minh nó sai.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao kinh nghiệm hữu ích nhưng có thể tạo điểm mù khi kiểm thử.
- Nhận diện thiên lệch xác nhận, neo, sẵn có, quen thuộc, bình thường hóa, gần đây, lạc quan và thiên lệch tự động hóa.
- Phát hiện dấu hiệu thiên lệch trong việc chọn đường đi, dữ liệu, môi trường và kết quả mong đợi.
- Chuyển giả định từ kinh nghiệm thành câu hỏi hoặc giả thuyết có thể kiểm chứng.
- Mở rộng phạm vi bằng góc nhìn người dùng, tour khám phá, tình huống lỗi và dữ liệu bất thường.
- Kết hợp kiểm thử dựa trên kinh nghiệm với kỹ thuật có hệ thống và đánh giá rủi ro.
- Ghi lại bằng chứng, quyết định phạm vi và giới hạn còn lại.
- Rà soát bộ test để tìm các đường đi quen thuộc được lặp lại và các vùng ít được chú ý.

## 1. Kinh nghiệm trong kiểm thử: lợi ích và điểm mù

Người kiểm thử có kinh nghiệm thường biết:

- Chức năng nào hay lỗi sau một lần phát hành.
- Dữ liệu nào dễ làm lộ lỗi phân tích hoặc chuyển đổi.
- Người dùng thường thao tác theo trình tự nào.
- Thành phần nào có nhiều phụ thuộc hoặc thay đổi thường xuyên.
- Môi trường nào thường không giống môi trường sản xuất.
- Những dấu hiệu bất thường nào cần điều tra thêm.

Những hiểu biết này giúp kiểm thử nhanh và có trọng tâm. Nhưng kinh nghiệm cũng được hình thành từ những gì người kiểm thử từng thấy. Các tình huống chưa từng xuất hiện, người dùng ít gặp, cấu hình mới hoặc lỗi chưa từng được báo cáo có thể không nằm trong suy nghĩ ban đầu.

Ví dụ, một người đã kiểm thử chức năng nộp bài tập nhiều lần có thể luôn:

1. Đăng nhập bằng tài khoản người học quen thuộc.
2. Mở bài tập đang hoạt động.
3. Chọn một tệp PDF nhỏ.
4. Nộp trước hạn.
5. Kiểm tra thông báo thành công.

Đường đi này cần được kiểm tra, nhưng không đại diện cho mọi tình huống. Nó chưa nói gì về tệp rỗng, tệp quá lớn, tên tệp có ký tự đặc biệt, mạng mất giữa lúc tải lên, nộp sát thời hạn theo múi giờ khác, nộp lại sau khi đã chấm điểm hoặc người học mất quyền truy cập.

### 1.1. Kinh nghiệm nên được dùng như giả thuyết

Một nhận định dựa trên kinh nghiệm có thể rất hữu ích, nhưng cần được chuyển thành câu hỏi kiểm chứng:

| Nhận định quen thuộc | Câu hỏi cần kiểm tra |
|---|---|
| Người dùng thường nộp PDF | Hệ thống xử lý DOCX, ảnh, tệp rỗng và định dạng không hỗ trợ ra sao? |
| Mạng trong phòng kiểm thử ổn định | Điều gì xảy ra khi kết nối bị ngắt sau khi máy chủ đã nhận một phần dữ liệu? |
| Hạn nộp thường là cuối ngày | Mốc thời gian được tính theo múi giờ nào và xử lý thế nào tại đúng thời điểm hết hạn? |
| Người học chỉ nộp một lần | Chính sách cho phép nộp lại, thay thế hoặc thu hồi bài như thế nào? |
| Giáo viên luôn có quyền chấm bài | Điều gì xảy ra khi quyền bị thu hồi trong lúc trang chấm điểm đang mở? |

Giả thuyết có thể được xác nhận, bác bỏ hoặc để ở trạng thái chưa rõ. Việc ghi lại trạng thái giúp nhóm tránh biến một kinh nghiệm cá nhân thành quy tắc nghiệp vụ không có nguồn.

### 1.2. Kinh nghiệm không thay thế đặc tả

Người kiểm thử có thể nhớ cách hệ thống từng hoạt động, nhưng yêu cầu có thể đã thay đổi. Khi kỳ vọng không rõ, cần đối chiếu yêu cầu, tiêu chí chấp nhận, hợp đồng API, chính sách và quyết định của chủ sở hữu nghiệp vụ.

Nếu tài liệu và hành vi hiện tại mâu thuẫn, ghi nhận mâu thuẫn và tìm người có thẩm quyền xác nhận. Không dùng câu “trước giờ vẫn vậy” làm oracle cho phiên bản mới.

## 2. Những thiên lệch thường gặp khi kiểm thử

Thiên lệch thường xuất hiện cùng nhau. Một người có thể neo vào cách làm cũ, tìm bằng chứng ủng hộ cách hiểu đó và chỉ chú ý các lỗi đã từng gặp. Bảng dưới đây mô tả các dạng phổ biến và cách chúng ảnh hưởng đến thiết kế test.

| Thiên lệch | Biểu hiện trong kiểm thử | Điểm mù có thể tạo ra |
|---|---|---|
| Xác nhận (confirmation bias) | Chỉ tìm test chứng minh cách hiểu ban đầu là đúng | Bỏ qua dữ liệu hoặc nhánh có thể bác bỏ giả định |
| Neo (anchoring bias) | Bám vào ví dụ, con số hoặc kết quả đầu tiên | Đánh giá thấp điều kiện khác hoặc ngưỡng mới |
| Sẵn có (availability heuristic) | Ưu tiên lỗi dễ nhớ hoặc vừa xảy ra | Bỏ qua rủi ro nghiêm trọng nhưng ít được nhắc đến |
| Quen thuộc (familiarity bias) | Chỉ dùng vai trò, dữ liệu, thiết bị và đường đi quen | Không thử người dùng, cấu hình hoặc hành vi khác |
| Bình thường hóa sai lệch (normalcy bias) | Giả định hệ thống và người dùng sẽ hoạt động như thường lệ | Bỏ qua sự cố, dữ liệu hỏng, gián đoạn và trạng thái bất thường |
| Gần đây (recency bias) | Quá tập trung vào thay đổi hoặc lỗi mới nhất | Bỏ sót chức năng cũ, tích hợp và hồi quy ít được chú ý |
| Lạc quan (optimism bias) | Cho rằng thao tác sẽ thành công và lỗi hiếm khi xảy ra | Thiếu test thất bại, retry, timeout và phục hồi |
| Thiên lệch tự động hóa (automation bias) | Tin kết quả tool hoặc bộ test tự động mà không xem bằng chứng | Chấp nhận kết quả sai, test lỗi hoặc phạm vi coverage chưa đủ |
| Lời nguyền tri thức (curse of knowledge) | Giả định người dùng hiểu thuật ngữ và quy trình như người trong nhóm | Bỏ qua nhầm lẫn, thao tác sai và nhu cầu trợ giúp |
| Thiên lệch hiện trạng (status quo bias) | Giữ nguyên cách kiểm tra vì bộ test cũ đang chạy ổn | Không đánh giá rủi ro mới khi sản phẩm hoặc người dùng thay đổi |

Các tên gọi này là công cụ tự rà soát, không phải nhãn để đánh giá cá nhân. Một sai sót đơn lẻ không chứng minh người kiểm thử có một thiên lệch cố định. Hãy xem xét quyết định và bằng chứng cụ thể.

## 3. Thiên lệch xác nhận: chỉ tìm điều mình muốn thấy

Thiên lệch xác nhận xuất hiện khi người kiểm thử hình thành một cách hiểu rồi chủ yếu tìm bằng chứng ủng hộ cách hiểu đó. Những dữ liệu trái chiều có thể bị xem là ngoại lệ, lỗi môi trường hoặc không đáng quan tâm mà chưa được điều tra.

### 3.1. Ví dụ

Yêu cầu ghi: “Người học có thể nộp bài trước hạn.” Người kiểm thử hiểu rằng mọi bài nộp hợp lệ đều được chấp nhận trước thời hạn. Họ chỉ thử:

- Tài khoản người học đang hoạt động.
- Bài tập đang mở.
- Tệp PDF hợp lệ.
- Nộp sớm hơn hạn vài giờ.

Các test đều PASS. Người kiểm thử kết luận chức năng nộp bài hoạt động tốt. Nhưng họ chưa kiểm tra người học bị khóa, bài tập bị đóng thủ công, tệp không hợp lệ, hạn nộp thay đổi, hoặc yêu cầu được gửi hai lần.

### 3.2. Cách giảm thiên lệch

- Viết ít nhất một giả thuyết có thể bị bác bỏ.
- Với mỗi test thành công, đặt câu hỏi “điều kiện nào khiến thao tác này bị từ chối?”.
- Tìm dữ liệu phản ví dụ thay vì chỉ thay đổi dữ liệu theo hướng thuận lợi.
- Nhờ một người khác đọc yêu cầu và đề xuất cách hiểu khác.
- Dùng bảng quyết định để liệt kê điều kiện và hành động, kể cả tổ hợp từ chối.
- Ghi lại các câu hỏi chưa được trả lời thay vì tự điền kỳ vọng.

Một cách thực hành là viết hai cột trước khi chạy test:

| Điều tôi đang tin | Bằng chứng có thể làm tôi đổi ý |
|---|---|
| Nộp trước hạn luôn được chấp nhận | Tài khoản bị khóa hoặc bài tập đã đóng vẫn bị từ chối |
| Nộp lại sẽ thay thế bài cũ | Lịch sử có thể lưu nhiều lần nộp hoặc không cho nộp lại |
| Tệp tải lên được lưu nguyên vẹn | Hash, kích thước hoặc nội dung sau tải lên khác dữ liệu gốc |

## 4. Thiên lệch neo: bám vào ví dụ hoặc ngưỡng đầu tiên

Thiên lệch neo xảy ra khi một thông tin ban đầu ảnh hưởng quá mạnh đến các đánh giá tiếp theo. Trong kiểm thử, ví dụ đầu tiên trong yêu cầu, giới hạn cũ hoặc dữ liệu mặc định có thể trở thành mốc mà người kiểm thử không còn xem xét lại.

### 4.1. Ví dụ

Tài liệu cũ nói tệp tải lên tối đa 10 MB. Phiên bản mới nâng giới hạn lên 25 MB, nhưng người kiểm thử vẫn chỉ dùng tệp 2 MB và 8 MB vì bộ dữ liệu cũ đã có sẵn. Họ không thử 24 MB, 25 MB hoặc 26 MB.

Một trường hợp khác là ngưỡng hạn nộp. Nhóm quen kiểm tra “trước hạn” và “sau hạn” nhưng không kiểm tra đúng thời điểm hết hạn hoặc sai khác múi giờ.

### 4.2. Cách giảm thiên lệch

- Kiểm tra nguồn và phiên bản của mọi con số được dùng làm mốc.
- Tính lại giá trị biên theo yêu cầu hiện hành.
- Dùng phân tích giá trị biên: ngay dưới, tại và ngay trên ngưỡng.
- Tạo test từ dữ liệu độc lập với ví dụ trong tài liệu.
- Khi một giới hạn thay đổi, tìm tất cả test, fixture và cấu hình đang dùng giới hạn cũ.

Không giả định một giá trị mặc định hoặc ví dụ minh họa là giới hạn chính thức nếu yêu cầu không xác nhận điều đó.

## 5. Thiên lệch sẵn có: lỗi dễ nhớ chiếm hết sự chú ý

Thiên lệch sẵn có khiến con người đánh giá khả năng hoặc mức độ quan trọng của một sự kiện dựa trên việc nhớ lại nó dễ hay khó. Một lỗi vừa xảy ra trong sản phẩm có thể chiếm phần lớn thời gian lập kế hoạch, trong khi rủi ro ít xuất hiện nhưng hậu quả lớn bị bỏ qua.

### 5.1. Ví dụ

Tuần trước nhóm phát hiện lỗi tên tệp có dấu tiếng Việt bị hiển thị sai. Trong vòng kiểm thử tiếp theo, phần lớn test tập trung vào tên tệp và mã hóa. Trong khi đó, thay đổi mới cũng ảnh hưởng đến phân quyền đọc bài nộp và chính sách lưu trữ, nhưng hai vùng này chỉ được kiểm tra sơ lược.

### 5.2. Cách giảm thiên lệch

- Dùng ma trận rủi ro để đánh giá khả năng xảy ra và mức ảnh hưởng.
- Đối chiếu lỗi lịch sử với phạm vi thay đổi hiện tại.
- Bổ sung rủi ro theo kiến trúc, dữ liệu, bảo mật, tích hợp và vận hành.
- Phân biệt “dễ tái hiện” với “quan trọng cần kiểm tra”.
- Ghi lý do ưu tiên để nhóm khác có thể rà soát.

Lịch sử lỗi là nguồn thông tin có giá trị, nhưng không phải danh sách đầy đủ những gì có thể sai.

## 6. Thiên lệch quen thuộc: chỉ thử theo người dùng và môi trường mình biết

Người kiểm thử thường dùng tài khoản, trình duyệt, thiết bị, dữ liệu và vai trò đã quen. Điều đó giúp thao tác nhanh nhưng có thể tạo ra một mẫu kiểm thử quá hẹp.

### 6.1. Ví dụ trong nền tảng học trực tuyến

Nhóm chỉ dùng tài khoản người học có quyền đầy đủ trên máy tính để bàn. Bộ test có thể bỏ qua:

- Giáo viên, trợ giảng, quản trị viên hoặc khách.
- Người học có tài khoản bị khóa hoặc chưa xác minh.
- Thiết bị di động, trình đọc màn hình hoặc trình duyệt khác.
- Mạng chậm, mất kết nối hoặc chuyển từ Wi-Fi sang mạng di động.
- Lớp học đã lưu trữ, khóa học đã đóng hoặc dữ liệu cũ.
- Người dùng ở múi giờ khác.

### 6.2. Mở rộng góc nhìn

Hãy lập danh sách các chiều có thể làm thay đổi hành vi:

| Chiều | Câu hỏi khám phá |
|---|---|
| Vai trò và quyền | Ai được phép xem, sửa, nộp, chấm hoặc xóa? |
| Trạng thái tài khoản | Tài khoản mới, bị khóa, hết hạn hoặc đã thu hồi quyền thì sao? |
| Thiết bị và khả năng truy cập | Bàn phím, màn hình nhỏ, trình đọc màn hình có hoạt động không? |
| Dữ liệu | Rỗng, rất dài, Unicode, trùng lặp hoặc không nhất quán thì sao? |
| Thời gian | Đúng hạn, hết hạn, múi giờ khác hoặc đổi lịch trong lúc thao tác thì sao? |
| Kết nối | Mất mạng trước, trong hoặc sau khi gửi yêu cầu thì sao? |
| Vòng đời dữ liệu | Bản ghi đã lưu trữ, xóa mềm hoặc đang được xử lý thì sao? |
| Tích hợp | Dịch vụ ngoài chậm, lỗi hoặc trả dữ liệu không đúng hợp đồng thì sao? |

Không cần kiểm thử mọi tổ hợp mọi chiều trong một test. Dùng phân lớp tương đương, bảng quyết định, T-way và đánh giá rủi ro để chọn cấu hình có ý nghĩa.

## 7. Bình thường hóa sai lệch và thiên lệch lạc quan

Hai thiên lệch này thường khiến nhóm đánh giá thấp các tình huống không thuận lợi.

**Bình thường hóa sai lệch** xảy ra khi những bất thường lặp lại dần được xem là bình thường. Ví dụ, hệ thống thường mất vài phút mới đồng bộ điểm nên nhóm chấp nhận độ trễ mà không kiểm tra yêu cầu thời gian hoặc tác động của việc đồng bộ chậm.

**Thiên lệch lạc quan** khiến người kiểm thử mặc định thao tác sẽ thành công, mạng sẽ ổn định, dữ liệu sẽ hợp lệ và người dùng sẽ làm đúng hướng dẫn.

### 7.1. Dấu hiệu cần chú ý

- Test chỉ có dữ liệu hợp lệ.
- Test chỉ chạy khi dịch vụ phụ thuộc sẵn sàng.
- Không có trường hợp timeout hoặc retry.
- Lỗi đã biết được ghi chú nhưng không có chủ sở hữu hoặc kế hoạch xử lý.
- Người dùng phải thử lại nhiều lần mới thành công nhưng nhóm coi đó là bình thường.
- Cleanup hoặc phục hồi sau lỗi không được kiểm tra.

### 7.2. Cách giảm thiên lệch

- Thiết kế test cho lỗi có thể xảy ra tại từng ranh giới.
- Kiểm tra timeout, retry, callback lặp và kết quả chưa rõ.
- Đặt câu hỏi “nếu bước tiếp theo không chạy thì trạng thái hiện tại là gì?”.
- Xác minh thời gian phản hồi và độ trễ theo tiêu chí đã thỏa thuận.
- Ghi nhận sai lệch vận hành và tìm chủ sở hữu quyết định chấp nhận hay khắc phục.

Không nên cố tạo lỗi ngẫu nhiên mà không có mục tiêu. Chọn điểm gây lỗi có kiểm soát, xác định trạng thái trước và sau, rồi kiểm tra khả năng phục hồi.

## 8. Thiên lệch gần đây và thiên lệch hiện trạng

Thiên lệch gần đây khiến nhóm quá tập trung vào thay đổi hoặc sự cố mới nhất. Thiên lệch hiện trạng khiến nhóm giữ cách kiểm thử cũ vì nó đã được dùng lâu và tạo cảm giác ổn định.

Hai xu hướng có thể cùng xuất hiện: nhóm chỉ thêm test cho lỗi mới nhưng không xem xét liệu cấu trúc test cũ có còn phù hợp; hoặc giữ nguyên bộ test cũ và bỏ qua thay đổi trong cách người dùng sử dụng chức năng.

### Cách giảm thiên lệch

- Đối chiếu test với phạm vi thay đổi và các phụ thuộc liên quan.
- Kiểm tra hồi quy cho hành vi cũ có khả năng bị ảnh hưởng.
- Rà soát định kỳ các test không còn phản ánh yêu cầu.
- Đánh dấu test chỉ tồn tại do một giả định hoặc cấu hình đã lỗi thời.
- Dùng dữ liệu sử dụng và phản hồi người dùng để tìm luồng mới, nhưng xác minh nguồn và giới hạn của dữ liệu.

Một bộ test lâu đời có thể rất có giá trị. Điều cần xem xét là căn cứ hiện tại của nó, không phải tuổi đời.

## 9. Thiên lệch tự động hóa và sự tin tưởng vào kết quả công cụ

Tự động hóa giúp chạy lại test nhanh và nhất quán. Nhưng kết quả của công cụ có thể gây hiểu nhầm nếu test không còn đúng, dữ liệu không được thiết lập như dự kiến hoặc báo cáo coverage không phản ánh đúng phạm vi.

Ví dụ:

- Pipeline xanh vì test bị skip theo điều kiện cấu hình.
- Test chỉ kiểm tra HTTP 200 nhưng không kiểm tra dữ liệu đã ghi.
- Mock luôn trả kết quả thành công nên lỗi tích hợp không được phát hiện.
- Báo cáo coverage cao nhưng một số module quan trọng bị loại khỏi phạm vi đo.
- Snapshot được cập nhật để chấp nhận giao diện sai.

### Cách giảm thiên lệch

- Xem test nào đã chạy, test nào bị skip và lý do.
- Kiểm tra dữ liệu đầu vào và tiền điều kiện thực tế.
- Rà soát assertion có chứng minh hành vi hay chỉ xác minh mã phản hồi.
- Xác minh phạm vi, bộ lọc và phiên bản công cụ coverage.
- Dùng test tích hợp hoặc kiểm tra độc lập cho các ranh giới quan trọng.
- Điều tra test flaky thay vì chỉ rerun đến khi xanh.

Kết quả tự động là bằng chứng cần diễn giải, không phải quyết định thay cho người kiểm thử.

## 10. Lời nguyền tri thức: quên mất người dùng chưa biết điều mình biết

Người xây dựng hoặc kiểm thử sản phẩm thường hiểu thuật ngữ nội bộ, quy trình và các giới hạn kỹ thuật. Họ có thể cho rằng người dùng cũng biết:

- Trạng thái “Đang xử lý” khác “Đã nộp”.
- Một biểu tượng nhỏ là nút mở rộng.
- Nút lưu chỉ lưu bản nháp, không gửi bài.
- Thay đổi múi giờ không làm đổi thời điểm hết hạn đã lưu.
- Người dùng cần chờ callback trước khi tải lại trang.

Người dùng mới hoặc người dùng ít sử dụng chức năng có thể không hiểu những điều này.

### Cách giảm thiên lệch

- Thử theo mục tiêu người dùng thay vì tên màn hình hoặc cấu trúc menu.
- Dùng tài khoản và dữ liệu gần với bối cảnh sử dụng thật.
- Nhờ người chưa tham gia phát triển thực hiện một tác vụ.
- Quan sát nơi họ dừng, hiểu nhầm hoặc phải thử lại.
- Kiểm tra nội dung trợ giúp, thông báo lỗi và trạng thái chờ.
- Không giả định người dùng sẽ đọc tài liệu trước khi thao tác.

Quan sát người dùng không thay thế test kỹ thuật; nó bổ sung bằng chứng về khả năng hiểu và hoàn thành mục tiêu.

## 11. Một quy trình thực hành để chống điểm mù

Trước khi kiểm thử một chức năng, hãy dùng quy trình sau:

1. **Đọc nguồn yêu cầu.** Ghi phiên bản, phạm vi, tác nhân, điều kiện và kết quả mong đợi.
2. **Viết giả định hiện tại.** Nêu rõ điều đang tin dựa trên kinh nghiệm, dữ liệu cũ hoặc thói quen.
3. **Tìm phản ví dụ.** Với mỗi giả định, tìm tình huống có thể làm nó sai.
4. **Mở rộng góc nhìn.** Xem vai trò, dữ liệu, thời gian, thiết bị, trạng thái, kết nối và tích hợp.
5. **Đánh giá rủi ro.** Ưu tiên theo khả năng xảy ra, tác động và độ khó phát hiện.
6. **Chọn kỹ thuật phù hợp.** Dùng phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái, T-way hoặc cấu trúc mã.
7. **Tạo test có oracle.** Mỗi test cần dữ liệu, bước thực hiện, kết quả và bằng chứng.
8. **Thử theo hướng đối nghịch.** Tìm cách làm thao tác thất bại, lặp, gián đoạn hoặc rơi vào trạng thái bất thường.
9. **Rà soát độc lập.** Nhờ người khác tìm giả định chưa được kiểm tra hoặc cách hiểu thay thế.
10. **Ghi nhận giới hạn.** Nêu vùng chưa kiểm tra, lý do và rủi ro còn lại.

Quy trình này không cần biến mọi buổi kiểm thử thành một biểu mẫu nặng nề. Với thay đổi nhỏ, có thể ghi ngắn các giả định và phản ví dụ chính; với chức năng rủi ro cao, cần lưu đầy đủ căn cứ và bằng chứng.

## 12. Dùng tour khám phá để thoát khỏi đường đi quen thuộc

Exploratory testing là cách học về sản phẩm trong khi thiết kế và thực hiện kiểm thử. Người kiểm thử quan sát phản hồi của hệ thống, điều chỉnh giả thuyết và chọn bước tiếp theo dựa trên bằng chứng vừa thu được.

Tour khám phá (exploratory tour) là một góc nhìn hoặc chủ đề giúp định hướng việc khám phá. Có thể dùng các tour sau:

| Tour | Tập trung vào | Ví dụ câu hỏi |
|---|---|---|
| Tour người dùng | Mục tiêu và vai trò khác nhau | Người học, giáo viên và quản trị viên nhìn thấy gì? |
| Tour dữ liệu | Giá trị và vòng đời dữ liệu | Dữ liệu rỗng, dài, cũ, trùng hoặc bị xóa mềm ra sao? |
| Tour lỗi | Từ chối và phục hồi | Khi dịch vụ lỗi hoặc thao tác thất bại, người dùng thấy gì? |
| Tour thời gian | Thời điểm và trình tự | Đúng hạn, quá hạn, đổi ngày hoặc xử lý chậm có gì khác? |
| Tour giao diện | Điều khiển và khả năng truy cập | Bàn phím, màn hình nhỏ và trình đọc màn hình hoạt động thế nào? |
| Tour tích hợp | Phụ thuộc bên ngoài | API chậm, lỗi, trả dữ liệu thiếu hoặc callback lặp thì sao? |
| Tour trạng thái | Chuyển đổi và thao tác lặp | Có thể nộp lại, hủy, khôi phục hoặc thực hiện cùng thao tác hai lần không? |
| Tour giới hạn | Ngưỡng và sức chứa | Hệ thống phản ứng ra sao ở mức tối thiểu, tối đa và vượt giới hạn? |

Tour không phải danh sách test cố định. Nó là cách chọn hướng quan sát để tìm tình huống chưa được nghĩ tới. Khi phát hiện quy tắc ổn định hoặc lỗi có thể tái hiện, chuyển phát hiện thành test case có cấu trúc để bảo vệ hồi quy.

## 13. Ví dụ xuyên suốt: kiểm thử chức năng nộp bài tập

Giả sử nền tảng học trực tuyến cho phép người học tải tệp bài tập lên trước hạn. Người học có thể thay thế bài nộp nếu chính sách bài tập cho phép. Giáo viên xem và chấm bài sau khi nộp.

### 13.1. Đường đi quen thuộc

Người kiểm thử thường chọn:

- Người học có tài khoản hoạt động.
- Khóa học đang mở.
- Bài tập chưa hết hạn.
- Tệp PDF hợp lệ, kích thước nhỏ.
- Kết nối ổn định.
- Nộp một lần và nhận thông báo thành công.

Đường đi này xác minh luồng chính. Nó chưa kiểm tra đầy đủ quyền, thời gian, dữ liệu, tính lặp, trạng thái và lỗi tích hợp.

### 13.2. Lập danh sách giả định

| Giả định | Nguồn có thể gây neo | Cách thử phản ví dụ |
|---|---|---|
| Người học luôn nộp một lần | Thói quen khi chạy test | Gửi lại cùng yêu cầu; thay thế bài; tải lại trang sau khi nộp |
| PDF là định dạng duy nhất cần quan tâm | Bộ dữ liệu cũ | Thử định dạng được hỗ trợ khác và định dạng bị cấm |
| Nộp trước hạn luôn thành công | Luồng chính | Thử tài khoản bị khóa, bài tập bị đóng hoặc quyền bị thu hồi |
| Mạng ổn định | Môi trường kiểm thử | Ngắt kết nối trước, trong và sau khi tải lên |
| Hạn nộp tính theo giờ địa phương | Cách hiển thị trên giao diện | Đổi múi giờ, thử đúng mốc và đối chiếu thời gian máy chủ |
| Thông báo thành công nghĩa là dữ liệu đã lưu | Nội dung giao diện | Đọc lại bản ghi và tải tệp sau khi nhận phản hồi |
| Giáo viên có thể xem mọi bài nộp | Vai trò quen thuộc | Thử lớp khác, bài đã lưu trữ và quyền bị thu hồi |

### 13.3. Mở rộng test theo các chiều

| Mã | Tình huống | Kết quả cần xác minh |
|---|---|---|
| SUB-01 | Nộp PDF hợp lệ trước hạn | Bài nộp được lưu; người học nhận trạng thái đã nộp |
| SUB-02 | Tệp rỗng | Bị từ chối với lý do rõ; không tạo bài nộp giả |
| SUB-03 | Tệp vượt giới hạn | Bị từ chối; giới hạn hiển thị và mã lỗi nhất quán |
| SUB-04 | Định dạng không hỗ trợ | Bị từ chối; không lưu tệp không hợp lệ |
| SUB-05 | Tên tệp có Unicode và ký tự đặc biệt | Tên hiển thị đúng; không làm sai đường dẫn hoặc nội dung |
| SUB-06 | Nộp đúng thời điểm hết hạn | Kết quả tuân theo quy tắc mốc thời gian đã xác nhận |
| SUB-07 | Nộp sau hạn | Bị từ chối hoặc đánh dấu nộp muộn theo chính sách |
| SUB-08 | Mất mạng giữa lúc tải | Không tạo bản ghi hoàn tất giả; retry xử lý đúng |
| SUB-09 | Gửi cùng yêu cầu hai lần | Không tạo bản ghi hoặc tệp trùng ngoài chính sách |
| SUB-10 | Người học bị thu hồi quyền trong lúc trang đang mở | Yêu cầu bị chặn theo quyền tại thời điểm xử lý |
| SUB-11 | Giáo viên không thuộc lớp xem bài nộp | Không truy cập được dữ liệu trái quyền |
| SUB-12 | Bài tập bị đóng trong lúc tải lên | Kết quả tuân theo thời điểm kiểm tra trạng thái và hợp đồng |

Các test này là điểm khởi đầu. Kết quả cụ thể của SUB-06, SUB-07 và SUB-12 cần được xác định từ chính sách về thời điểm máy chủ nhận yêu cầu, thời gian hoàn tất tải lên và cách khóa bài tập.

### 13.4. Tạo test để bác bỏ giả định

Ví dụ giả định: “Nếu giao diện báo nộp thành công thì bài đã được lưu.”

Test bác bỏ:

1. Gửi tệp hợp lệ trong môi trường kiểm thử.
2. Làm dịch vụ lưu trữ thất bại sau khi API nhận dữ liệu nhưng trước khi hoàn tất ghi.
3. Quan sát phản hồi API và thông báo giao diện.
4. Đọc lại danh sách bài nộp và kiểm tra khả năng tải tệp.
5. Kiểm tra trạng thái tác vụ và log theo correlation ID.

Kết quả mong đợi phải theo hợp đồng: hệ thống không báo đã nộp thành công nếu dữ liệu chưa được lưu bền vững. Nếu xử lý bất đồng bộ, trạng thái có thể là Đang xử lý; test phải phân biệt trạng thái này với Đã nộp.

## 14. Từ phát hiện khám phá thành test case có thể tái sử dụng

Một phát hiện trong buổi exploratory testing chỉ trở thành test hồi quy hữu ích khi có thể tái hiện và có oracle rõ.

Ghi lại tối thiểu:

| Trường | Nội dung |
|---|---|
| Mã phát hiện | Định danh duy nhất |
| Bối cảnh | Phiên bản, môi trường, vai trò và cấu hình |
| Giả định ban đầu | Điều người kiểm thử nghĩ sẽ xảy ra |
| Hành động | Các bước và dữ liệu đã dùng |
| Quan sát | Phản hồi, trạng thái, log hoặc tác dụng phụ |
| Kỳ vọng | Quy tắc hoặc nguồn xác định hành vi đúng |
| Sai khác | Điều thực tế khác với kỳ vọng |
| Khả năng tái hiện | Luôn xảy ra, theo điều kiện hay chưa tái hiện được |
| Rủi ro | Tác động và phạm vi ảnh hưởng |
| Test hồi quy | Test case hoặc tự động hóa được tạo từ phát hiện |

Nếu chưa rõ kỳ vọng, ghi nhận là câu hỏi hoặc phát hiện cần xác nhận, không tự tạo một test PASS/FAIL dựa trên phỏng đoán.

### 14.1. Session-based exploratory testing

Có thể tổ chức khám phá theo phiên có thời lượng và mục tiêu:

- **Charter:** mục tiêu, phạm vi và rủi ro cần khám phá.
- **Setup:** dữ liệu, tài khoản, môi trường và công cụ.
- **Session:** thực hiện, quan sát, điều chỉnh giả thuyết.
- **Notes:** ghi hành động, phát hiện, câu hỏi và vùng đã thử.
- **Debrief:** tóm tắt bằng chứng, rủi ro còn lại và test cần chuyển thành hồi quy.

Ví dụ charter:

“Khám phá việc nộp bài tập trên thiết bị di động khi hạn nộp gần kề. Tập trung vào quyền truy cập, trạng thái tải lên, mất kết nối, nộp lặp và cách hiển thị thời gian. Ghi lại các trạng thái mà người học có thể hiểu nhầm là đã nộp thành công.”

Charter giúp buổi khám phá có mục tiêu nhưng vẫn để người kiểm thử điều chỉnh đường đi khi quan sát được điều bất ngờ.

## 15. Dùng kỹ thuật có hệ thống để cân bằng kinh nghiệm

Kinh nghiệm và khám phá nên kết hợp với các kỹ thuật thiết kế test để giảm phụ thuộc vào trí nhớ.

| Kỹ thuật | Cách giúp giảm điểm mù |
|---|---|
| Phân lớp tương đương | Buộc xem xét cả lớp hợp lệ và không hợp lệ |
| Giá trị biên | Đưa sự chú ý tới ngay dưới, tại và ngay trên ngưỡng |
| Bảng quyết định | Liệt kê tổ hợp điều kiện và hành động thay vì chỉ theo luồng quen |
| Chuyển trạng thái | Xem xét trạng thái trung gian, chuyển đổi và thao tác lặp |
| T-way testing | Bao phủ có hệ thống tương tác giữa nhiều tham số |
| Bao phủ cấu trúc | Tìm nhánh và điều kiện trong mã chưa được thực thi |
| Kiểm thử theo rủi ro | Cân bằng lỗi dễ nhớ với hậu quả và khả năng xảy ra |
| Kiểm thử dựa trên đặc tả bằng ví dụ | Làm rõ hành vi qua ví dụ cụ thể và tiêu chí chấp nhận |

Không cần dùng tất cả kỹ thuật cho mọi thay đổi. Chọn kỹ thuật theo cấu trúc chức năng, mức độ rủi ro và loại điểm mù đang cần xử lý.

## 16. Rà soát thiên lệch trong một buổi thiết kế test

Trước khi chốt bộ test, hãy tự hỏi:

**Về cách hiểu**

- Tôi đang dựa vào yêu cầu hiện hành hay nhớ cách hệ thống cũ hoạt động?
- Có thuật ngữ hoặc điều kiện nào đang được hiểu theo kinh nghiệm cá nhân?
- Có cách hiểu khác nào hợp lý nhưng chưa được xem xét?

**Về dữ liệu và đường đi**

- Tôi có chỉ dùng tài khoản, thiết bị và dữ liệu quen thuộc không?
- Có test nào chỉ chạy luồng thành công không?
- Giá trị biên, dữ liệu rỗng, dữ liệu trùng và dữ liệu bất thường đã được cân nhắc chưa?
- Có trạng thái hoặc tổ hợp nào chưa được thử vì khó thiết lập không?

**Về bằng chứng**

- Kết luận PASS có dựa trên oracle và trạng thái thực tế không?
- Test tự động có bị skip, mock quá rộng hoặc assertion quá yếu không?
- Tôi có đang bỏ qua một quan sát trái với giả định ban đầu không?

**Về ưu tiên**

- Tôi có đang dành quá nhiều thời gian cho lỗi dễ nhớ không?
- Rủi ro ít gặp nhưng tác động lớn đã được xem xét chưa?
- Phạm vi chưa kiểm tra và lý do đã được ghi lại chưa?

## 17. Ghi nhận giả định và rủi ro còn lại

Không thể kiểm tra mọi tình huống trong mọi dự án. Điều quan trọng là biết vùng nào chưa được kiểm tra và vì sao.

Một bảng ghi nhận đơn giản:

| Mã | Giả định hoặc vùng chưa kiểm tra | Bằng chứng hiện có | Rủi ro còn lại | Quyết định |
|---|---|---|---|---|
| ASM-01 | Hạn nộp dùng thời gian máy chủ | Đặc tả API chưa nói rõ | Có thể lệch giữa giao diện và máy chủ | Chờ chủ sở hữu xác nhận |
| ASM-02 | Retry cùng mã yêu cầu không tạo bài nộp trùng | Hợp đồng idempotency | Có thể tạo bản ghi trùng khi timeout | Bổ sung test tích hợp |
| ASM-03 | Trình đọc màn hình có thể thao tác nút nộp | Chưa có kiểm thử trợ năng | Người dùng không thể hoàn thành tác vụ | Thêm tour trợ năng |

Không ghi “không có rủi ro” chỉ vì chưa phát hiện lỗi. Ghi điều đã kiểm tra, nguồn bằng chứng và giới hạn của phép thử.

## 18. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ dùng test case đã chạy nhiều lần | Lặp lại đường đi cũ và bỏ qua rủi ro mới | Định kỳ tìm phản ví dụ và tour khám phá mới |
| Dùng kinh nghiệm cá nhân làm quy tắc | Oracle không có căn cứ | Xác nhận với yêu cầu và chủ sở hữu nghiệp vụ |
| Chỉ tìm bằng chứng xác nhận giả định | Bỏ qua dữ liệu trái chiều | Viết test có thể bác bỏ giả định |
| Tập trung vào lỗi vừa xảy ra | Bỏ qua rủi ro ít được nhắc đến | Đánh giá theo tác động và khả năng xảy ra |
| Chỉ dùng tài khoản và thiết bị quen | Thiếu góc nhìn vai trò và môi trường | Mở rộng persona, thiết bị, quyền và dữ liệu |
| Mặc định mạng và dịch vụ luôn sẵn sàng | Không kiểm tra lỗi, timeout và phục hồi | Fault injection tại ranh giới phụ thuộc |
| Tin báo cáo tự động mà không kiểm tra | Có thể chấp nhận test skip hoặc assertion yếu | Xem phạm vi, dữ liệu và bằng chứng thực |
| Xem khám phá là thao tác ngẫu nhiên | Phát hiện khó tái hiện và khó truy vết | Dùng charter, ghi chú và debrief |
| Cố loại bỏ mọi thiên lệch bằng checklist | Checklist trở thành thủ tục hình thức | Dùng câu hỏi để kích thích góc nhìn mới và kiểm chứng bằng chứng |

## 19. Checklist nhận diện thiên lệch trước khi chốt test

- [ ] Các giả định dựa trên kinh nghiệm đã được ghi rõ.
- [ ] Mỗi giả định quan trọng có ít nhất một cách kiểm chứng hoặc phản ví dụ.
- [ ] Kỳ vọng được đối chiếu với yêu cầu và phiên bản hiện hành.
- [ ] Không chỉ tập trung vào lỗi dễ nhớ hoặc thay đổi gần đây.
- [ ] Có góc nhìn của các vai trò và nhóm người dùng liên quan.
- [ ] Dữ liệu hợp lệ, không hợp lệ, rỗng, trùng và biên đã được cân nhắc.
- [ ] Thời gian, múi giờ, kết nối, retry và trạng thái bất thường đã được xem xét.
- [ ] Có test cho lỗi và phục hồi tại các ranh giới quan trọng.
- [ ] Kết quả tự động được kiểm tra về phạm vi, skip và assertion.
- [ ] Có ít nhất một góc nhìn độc lập hoặc tour khám phá bổ sung.
- [ ] Phát hiện khám phá có thể tái hiện được ghi thành test hoặc câu hỏi.
- [ ] Vùng chưa kiểm tra, lý do và rủi ro còn lại được ghi nhận.

## Kết luận

Kinh nghiệm là nguồn gợi ý mạnh nhưng có thể khiến người kiểm thử lặp lại đường đi quen thuộc, bám vào giả định cũ và bỏ qua bằng chứng trái chiều. Thiên lệch xác nhận, neo, sẵn có, quen thuộc, bình thường hóa, lạc quan và tự động hóa đều có thể làm bộ test mất cân bằng. Cách giảm điểm mù là ghi rõ giả định, chủ động tìm phản ví dụ, mở rộng góc nhìn người dùng và dữ liệu, dùng tour khám phá, kết hợp kỹ thuật thiết kế test có hệ thống và rà soát độc lập. Khi mỗi kết luận có oracle, bằng chứng và giới hạn rõ ràng, kinh nghiệm trở thành lợi thế có thể kiểm chứng thay vì nguồn tạo ra điểm mù.
