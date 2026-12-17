# Điều kiện miễn đánh giá và điểm được thay thế

> **Trọng tâm bài học:** Xác định chính xác nghĩa vụ đánh giá được miễn và kết quả được phép dùng cho từng thành phần của một lần đăng ký học phần. **Nguyên tắc cốt lõi:** Chỉ áp dụng điểm thay thế khi có nguồn hợp lệ, quyết định có thẩm quyền và phiên bản chính sách của đúng cơ sở đào tạo; quyền miễn không tự mở rộng thành đạt học phần, thêm tín chỉ hay miễn học phí.

## Mục tiêu học tập

- Phân biệt miễn một thành phần có điểm thay thế, miễn không điểm, công nhận cả học phần và hoãn thi.
- Xác định phạm vi đích và kiểm chứng nguồn theo cơ sở, khóa, chương trình áp dụng, lần đăng ký và phiên bản chính sách.
- Thiết kế bảng quyết định và tiêu chí nghiệm thu cho phê duyệt, áp dụng, điều chỉnh hoặc thu hồi quyền miễn.
- Tính điểm tổng kết có thành phần thay thế và kiểm tra độc lập điều kiện bắt buộc của thi cuối kỳ.
- Xử lý hồ sơ chờ duyệt, cập nhật đồng thời và phúc khảo nguồn mà vẫn giữ lịch sử, nghĩa vụ thi và tác động học vụ nhất quán.

## 1. Bài toán nghiệp vụ

Trong quản lý đào tạo, “được miễn” không đồng nghĩa với “được điểm tối đa”, “đã đạt học phần” hay “được bỏ qua mọi điều kiện thi”. Một người học có thể được miễn làm lại một bài thực hành nhưng vẫn phải dự thi cuối kỳ. Một người khác được công nhận tín chỉ từ cơ sở đào tạo khác nhưng không có điểm số để đưa vào điểm trung bình. Người được chấp thuận vắng thi vì lý do hợp lệ thường cần một lần thi khác, chứ không tự nhiên có điểm thay thế.

Nếu hệ thống chỉ có một ô `miễn = có/không` và một ô nhập điểm, các trường hợp này dễ bị trộn lẫn. Hậu quả có thể xuất hiện rất muộn: đủ điều kiện đăng ký học phần tiếp theo sai, tính học phí sai, tính điểm trung bình sai hoặc đưa người học vào danh sách tốt nghiệp khi còn thiếu chuẩn đầu ra.

Bài này tập trung vào hai quyết định thuộc miền nghiệp vụ giáo dục:

1. Người học có được miễn thực hiện một đánh giá xác định hay không?
2. Nếu được miễn, kết quả nào được dùng thay thế và được dùng theo cách nào?

Mục tiêu là đặc tả được điều kiện, bằng chứng, phạm vi, cách tính điểm và tác động học vụ của quyết định. Kiến thức BA cơ bản không được trình bày lại ở đây.

> Tất cả mã trường, mã chính sách, ngưỡng điểm và thời hạn trong ví dụ là dữ liệu giả định phục vụ học tập. Không phải quy định chung hay quy chế của một trường có thật. Khi triển khai, phải đối chiếu quy định được cơ sở đào tạo phê duyệt, phiên bản có hiệu lực và chương trình áp dụng cho khóa của người học.

## 2. Phân biệt các đối tượng trước khi xác định quyền miễn

| Đối tượng | Ý nghĩa trong bài toán | Ví dụ |
|---|---|---|
| Học phần | Đơn vị kiến thức và tín chỉ trong chương trình; có chuẩn đầu ra và yêu cầu đánh giá | `HP-CSDL201`, Cơ sở dữ liệu, 3 tín chỉ |
| Chương trình áp dụng cho khóa | Phiên bản chương trình gắn với khóa/ngành của người học, kể cả quyết định chuyển đổi nếu có | `CT-KTPM-K25-v2` của khóa 2025 |
| Kỳ học | Khoảng tổ chức đào tạo chứa nhiều lớp học phần và các mốc học vụ | `HK1-2027-2028` |
| Lớp học phần | Một lần mở dạy học phần trong kỳ, với lịch, giảng viên, sức chứa và phương án đánh giá cụ thể | `LHP-CSDL201-271-A` |
| Lần đăng ký | Quan hệ người học đăng ký vào lớp học phần; các lần học lại phải phân biệt được | `DK-241`, lần đăng ký học lại của sinh viên `SV025` |
| Thành phần đánh giá | Một phần của phương án đánh giá, có trọng số, chuẩn đầu ra và điều kiện đạt | `M2`, thực hành cá nhân, trọng số 20% |
| Lần thi/lần dự đánh giá | Một lần người học tham gia đánh giá, thuộc lần đăng ký tương ứng | `THI-241-01`, thi cuối kỳ lần thứ nhất của `DK-241` |
| Quyết định miễn/thay thế | Phê duyệt có phạm vi và căn cứ rõ ràng; không phải bản thân điểm gốc | `QD-078`, miễn thực hiện lại M2 và dùng kết quả nguồn được duyệt |

Không dùng mã học phần làm khóa duy nhất của quyết định miễn. Người học có thể đăng ký cùng học phần ở nhiều kỳ; miễn ở lần đăng ký trước không tự động chuyển sang lần đăng ký sau. Tương tự, miễn một thành phần M2 không có nghĩa miễn một lần thi cuối kỳ M3.

Một quyết định cần trả lời được: **cơ sở đào tạo nào, người học nào, chương trình nào, lần đăng ký nào, thành phần hoặc lần thi nào, theo chính sách nào?**

## 3. Các nghĩa khác nhau của “miễn”

### 3.1. Miễn thực hiện một thành phần, có điểm thay thế

Người học không làm lại một đánh giá cụ thể vì đã có bằng chứng kết quả tương đương được chấp nhận. Hệ thống vẫn cần một giá trị hợp lệ cho thành phần đó khi tính điểm học phần.

Ví dụ: lần học trước đã đạt bài thực hành cá nhân, lần học lại được dùng lại kết quả đó nếu còn hiệu lực, cùng chuẩn đầu ra và được phê duyệt. Điểm này phải được ghi là **điểm được thay thế theo quyết định**, không giả lập rằng người học vừa dự bài thực hành ở lớp hiện tại.

### 3.2. Miễn thực hiện một thành phần, không tạo điểm số

Một chính sách có thể cho phép trạng thái miễn không điểm, nhưng phải kèm phương án đánh giá thay thế đã được phê duyệt cho nhóm người học đó. Khi ấy cần biết các chuẩn đầu ra được kiểm chứng bằng gì và điểm học phần được xác định ra sao.

Không được tự xóa trọng số của thành phần được miễn rồi chia lại các trọng số còn lại. Việc này thay đổi thiết kế đánh giá, có thể làm điểm của hai người học không còn cùng ý nghĩa. Nếu cơ sở đào tạo không có phương án hợp lệ cho trường hợp miễn không điểm, hệ thống phải chặn hoàn tất kết quả thay vì tự suy ra công thức.

### 3.3. Công nhận toàn bộ học phần hoặc tín chỉ

Đây là quyết định khác với miễn một bài đánh giá. Quy trình công nhận có thể xác lập học phần đã đạt, số tín chỉ được tích lũy, ký hiệu trên bảng điểm và cách tham gia điểm trung bình theo chính sách riêng.

Chẳng hạn, ký hiệu `CN` có thể được một cơ sở dùng để biểu thị công nhận không điểm số. Không được coi `CN` là 10 điểm, cũng không coi là 0 điểm. Có được dùng cho điều kiện tiên quyết, số tín chỉ tích lũy và xét tốt nghiệp hay không phải được quy định riêng.

### 3.4. Vắng có phép, hoãn thi hoặc đổi hình thức đánh giá

Các trường hợp này chưa chắc là miễn đánh giá:

- **Hoãn thi:** nghĩa vụ thi có thể được chuyển sang đợt khác; chưa có điểm để tính hoàn tất học phần.
- **Đổi hình thức đánh giá:** vẫn kiểm chứng chuẩn đầu ra, chỉ thay cách thực hiện theo phương án được duyệt.
- **Hỗ trợ tiếp cận:** điều chỉnh cách tổ chức đánh giá không mặc nhiên tạo quyền miễn hay cộng điểm.
- **Thi lại:** là một lần thi mới; cách chọn điểm từ các lần thi phải theo quy chế của cơ sở.
- **Phúc khảo:** điều chỉnh kết quả của một lần đánh giá đã diễn ra, không phải cấp một quyền miễn mới.

| Tình huống | Có kết quả thay thế ngay không? | Hành động nghiệp vụ cần có |
|---|---|---|
| Dùng lại điểm thực hành đã được duyệt | Có, nếu quyết định xác định được nguồn và cách quy đổi | Gắn điểm thay thế vào đúng thành phần của lần đăng ký đích |
| Nộp chứng chỉ nhưng chưa thẩm định | Chưa | Tiếp nhận, xác minh; không tự điền điểm |
| Vắng thi có phép | Không chỉ vì được phép vắng | Xác định nghĩa vụ thi tiếp theo và trạng thái kết quả tạm thời |
| Được đổi từ bài viết sang vấn đáp | Chưa có điểm cho tới khi đánh giá | Quản lý phương án và kết quả đánh giá thực tế |
| Công nhận tín chỉ ngoài trường | Tùy chính sách công nhận | Xử lý quyết định học phần/tín chỉ, không gán tùy tiện vào một bài thi |

## 4. Xác định chính sách có thẩm quyền

### 4.1. Không tồn tại một quy tắc miễn dùng chung cho mọi trường

Tối thiểu cần xác định:

- Cơ sở đào tạo và đơn vị có quyền ban hành/phê duyệt.
- Loại hình, trình độ, ngành và đối tượng người học thuộc phạm vi.
- Khóa và phiên bản chương trình áp dụng; học phần thay thế nếu chương trình đã chuyển đổi.
- Phiên bản quy định đánh giá, quy định học lại, công nhận kết quả và quy định tính điểm liên quan.
- Ngày có hiệu lực, ngày hết hiệu lực và điều khoản chuyển tiếp.
- Mốc nào quyết định phiên bản áp dụng: kỳ học, ngày đăng ký, ngày nộp đơn hay ngày quyết định.
- Quyền tạo ngoại lệ, giới hạn ngoại lệ và cấp phê duyệt ngoại lệ.

Ngày phê duyệt đơn không nhất thiết là ngày dùng để chọn chính sách. Nếu quy định được xác định theo kỳ bắt đầu đăng ký, một đơn được duyệt sau khi có bản chính sách mới vẫn có thể phải áp dụng bản cũ. Đây là nội dung cần xác nhận trong chính sách, không để hệ thống tự chọn “bản mới nhất”.

Khi thiếu quy tắc chọn phiên bản hoặc có hai quy định mâu thuẫn, kết quả phải là **cần xử lý chính sách**, không tự chọn quy tắc có lợi nhất, nghiêm nhất hay mới nhất.

### 4.2. Bộ chính sách giả định dùng xuyên suốt ví dụ

Cơ sở đào tạo giả định **An Minh**, mã `AM`, ban hành `AM-DG-2027.01` với phạm vi sau:

| Nội dung | Quy tắc giả định |
|---|---|
| Phạm vi | Học phần `HP-CSDL201`, chương trình `CT-KTPM-K25-v2`, khóa 2025 tại AM |
| Hiệu lực | Từ 01/08/2027; áp dụng cho các lần đăng ký thuộc `HK1-2027-2028` |
| Thành phần được miễn làm lại | Chỉ `M2`, thực hành cá nhân; không miễn M1 hoặc M3 |
| Trường hợp được xét | Học lại sau khi lần đăng ký trước đã có kết quả cuối cùng không đạt; việc không đạt không do quyết định kỷ luật cấm sử dụng kết quả nguồn |
| Nguồn hợp lệ | Điểm M2 nội bộ AM, cùng học phần, cùng chuẩn đầu ra và cùng rubric `R-M2-v2` |
| Mức điểm nguồn | Từ 5,0/10 trở lên |
| Hiệu lực nguồn | Ngày phê duyệt không sau ngày đánh giá nguồn cộng 12 tháng theo lịch; không tính theo số ngày cố định |
| Tình trạng nguồn | Đã công bố, không bị hủy; không có hồ sơ phúc khảo đang mở hoặc tranh chấp chưa giải quyết |
| Hồ sơ | Nộp trước thời điểm đóng tiếp nhận trên lịch học vụ của lớp; lịch lưu cả giờ và múi giờ `Asia/Ho_Chi_Minh` |
| Điều kiện đích | Lần đăng ký đang có hiệu lực; chưa có điểm M2 hiện tại được công bố |
| Cách thay thế | Dùng nguyên điểm M2 đã được duyệt trên thang 10, giữ trọng số 20%; không tự chọn điểm cao nhất từ nhiều nguồn |
| Quyền quyết định | Đơn vị chuyên môn xác nhận tương đương; cấp phê duyệt học vụ được phân công quyết định; người nộp không tự duyệt |
| Sau phê duyệt | M2 hiện tại không có nghĩa vụ dự đánh giá; M1 và M3 vẫn phải thực hiện theo phương án của lớp |
| Nguồn đổi sau phê duyệt | Chuyển hồ sơ sang cần rà soát; không âm thầm sửa kết quả đích đã công bố |

Phiên bản chương trình đích vẫn phải được xác minh dù nguồn cùng mã học phần. Nếu người học chuyển chương trình, đổi khóa áp dụng hoặc học phần đổi chuẩn đầu ra, không thể dùng mã giống nhau để kết luận tương đương.

## 5. Chuỗi điều kiện để chấp nhận miễn và thay thế

Nên kiểm tra thành các nhóm, giữ được lý do thất bại của từng nhóm thay vì chỉ trả một thông báo “không hợp lệ”.

### 5.1. Điều kiện người học và lần đăng ký đích

- Đúng người học và đúng cơ sở đào tạo.
- Đúng chương trình áp dụng và thuộc đối tượng chính sách cho phép.
- Lần đăng ký đích chưa bị hủy, rút hoặc thay bằng lớp khác.
- Thành phần đích tồn tại trong phương án đánh giá của lớp hiện tại.
- Hồ sơ đang xin miễn M2, không dùng một mã miễn chung để bao trùm M3.
- Không có quyết định thay thế đang hiệu lực khác cho cùng thành phần đích.

Nếu người học chuyển từ lớp A sang lớp B, phải kiểm tra phương án đánh giá của B. Không chỉ chuyển nguyên cờ miễn theo người học. Chính sách có thể cho phép chuyển quyết định, nhưng cần quy định việc xác nhận lại phạm vi đích.

### 5.2. Điều kiện kết quả nguồn

Nguồn phải là một kết quả có thể truy về người học, lần đăng ký nguồn, thành phần, lần đánh giá, phiên bản kết quả và cơ sở ban hành. Tên file “bảng điểm cuối cùng” không đủ thay thế nguồn được xác minh.

Cần kiểm tra:

1. **Nguồn có thật và đúng người không?** Với nguồn ngoài trường, cần quy trình xác thực tài liệu và đơn vị cấp.
2. **Nguồn đã ổn định chưa?** Điểm nháp hoặc đang phúc khảo có thể chưa đủ điều kiện sử dụng.
3. **Có tương đương học thuật không?** So chuẩn đầu ra, phạm vi kiến thức, mức độ đánh giá và rubric; không chỉ so tên môn.
4. **Còn hiệu lực không?** Phải biết mốc bắt đầu, mốc chốt và cách tính biên thời hạn.
5. **Được dùng trong phạm vi nào?** Nguồn đủ để thay M2 không có nghĩa đủ để thay điểm cả học phần.
6. **Có được tái sử dụng không?** Chính sách phải nói có thể dùng cùng kết quả cho nhiều lần học lại hoặc nhiều học phần hay không.

Trong `AM-DG-2027.01`, chỉ chấp nhận nguồn M2 nội bộ theo phạm vi đã nêu. Điểm từ trường khác hoặc chứng chỉ ngoài trường chuyển sang quy trình công nhận tương ứng, không qua cửa miễn M2 này.

### 5.3. Điều kiện bằng chứng và thẩm quyền

Hồ sơ tối thiểu gồm căn cứ nguồn, đề nghị miễn, xác nhận tương đương nếu cần và quyết định phê duyệt. Chỉ thu thập dữ liệu đủ để xác minh quyền lợi; không sao chép hồ sơ sức khỏe hay tài liệu nhạy cảm vào danh sách điểm công khai.

Cần phân biệt rõ:

- Người xác nhận kết quả nguồn là thật.
- Người xác nhận nguồn đủ tương đương học thuật.
- Người có quyền phê duyệt miễn.
- Người ghi nhận hoặc công bố kết quả.

Một giảng viên thấy điểm nguồn phù hợp không tự nhiên có quyền sửa trạng thái học vụ. Ngược lại, người có quyền nhập điểm không tự nhiên có quyền đánh giá tương đương chuẩn đầu ra.

### 5.4. Kiểm tra lại tại thời điểm quyết định

Kiểm tra lúc nộp đơn chỉ là sơ bộ. Giữa ngày nộp và ngày phê duyệt có thể xảy ra rút lớp, nguồn bị hủy, phúc khảo được mở hoặc kết quả M2 hiện tại được công bố.

Tại thời điểm phê duyệt phải xác minh lại các điều kiện có thể thay đổi. Nếu nguồn vừa hết thời hạn theo mốc phê duyệt mà chính sách sử dụng, đơn nộp trước hạn không đủ để chấp nhận. Nếu chính sách bảo lưu hiệu lực theo ngày nộp đơn thì phải dùng đúng điều khoản đó, không suy diễn từ ví dụ AM.

## 6. Thiết kế ý nghĩa của điểm thay thế

### 6.1. Tách điểm gốc, điểm dùng để tính và ký hiệu học vụ

Một bản ghi điểm thay thế cần giữ riêng:

| Dữ liệu | Ý nghĩa |
|---|---|
| Điểm nguồn và thang nguồn | Kết quả gốc, không sửa để giống thang đích |
| Phiên bản kết quả nguồn | Xác định chính xác kết quả đã được dùng; phục vụ truy vết khi phúc khảo |
| Quy tắc quy đổi | Mã và phiên bản bảng quy đổi, nếu được chính sách cho phép |
| Điểm thay thế ở đích | Giá trị thực sự tham gia công thức tính điểm hiện tại |
| Loại ghi nhận | Dùng lại kết quả, đánh giá tương đương, công nhận không điểm hoặc loại được phê duyệt khác |
| Trạng thái nghĩa vụ | Người học còn phải dự thành phần nào, được miễn thành phần nào |
| Quyết định và chính sách | Căn cứ khiến điểm thay thế có hiệu lực |

Để trống điểm không thể đồng thời mang nghĩa “chưa có kết quả”, “được miễn” và “không áp dụng”. Điểm 0 cũng là một kết quả có ý nghĩa, không phải ký hiệu thay cho ba trạng thái trên.

### 6.2. Quy đổi không chỉ là phép nhân

Nếu cơ sở chấp nhận nguồn thang 100, không mặc nhiên lấy điểm chia 10. Cần một bảng hoặc công thức quy đổi được phê duyệt, có phạm vi, phiên bản, xử lý khoảng biên và quy tắc làm tròn. Với nguồn chỉ có chữ hoặc đạt/không đạt, có thể không tồn tại phép đổi hợp lệ sang thang số.

Ví dụ, một chứng chỉ được công nhận để đáp ứng chuẩn ngoại ngữ đầu ra không nhất thiết thay được điểm học phần Ngoại ngữ, càng không nhất thiết tạo ra điểm thành phần của một lớp đang học. Phải tách ba quyết định: đạt chuẩn đầu ra, công nhận học phần/tín chỉ và thay kết quả đánh giá.

### 6.3. Không tự lấy điểm cao nhất hoặc điểm mới nhất

Khi có nhiều nguồn, cần quy định cách lựa chọn: nguồn do người học đề nghị và được duyệt, nguồn gần nhất đủ điều kiện, nguồn có điểm cao nhất được phép, hay chỉ một loại nguồn cụ thể. Không có quy tắc chung áp dụng cho mọi cơ sở.

Ở AM, quyết định ghi rõ một nguồn được duyệt. Nếu có nguồn khác tốt hơn, phải đề nghị thay đổi quyết định theo quy trình cho phép; chức năng tính điểm không tự đổi nguồn. Điều này giúp tái lập được vì sao bảng điểm tại thời điểm công bố có một giá trị xác định.

## 7. Sản phẩm mẫu: học lại nhưng không làm lại M2

### 7.1. Dữ kiện

Sinh viên `SV025` thuộc khóa 2025, chương trình `CT-KTPM-K25-v2`, học tại AM. Lần đăng ký trước `DK-118` đã kết thúc không đạt vì thi cuối kỳ dưới ngưỡng bắt buộc; không có quyết định kỷ luật làm mất hiệu lực điểm M2.

Kết quả nguồn:

- Học phần: `HP-CSDL201`.
- Thành phần: M2, thực hành cá nhân, rubric `R-M2-v2`.
- Ngày đánh giá nguồn: 15/03/2027.
- Điểm M2 đã công bố: 6,5/10, phiên bản kết quả `KQ-118-M2-v1`.
- Không có hồ sơ phúc khảo đang mở; kết quả chưa bị hủy.

Lần đăng ký đích `DK-241` thuộc lớp `LHP-CSDL201-271-A`, kỳ `HK1-2027-2028`, vẫn có hiệu lực. Lớp áp dụng phương án:

| Thành phần | Nội dung | Trọng số | Điều kiện riêng |
|---|---|---:|---|
| M1 | Báo cáo nhóm | 30% | Phải có kết quả hợp lệ |
| M2 | Thực hành cá nhân | 20% | Có thể miễn làm lại theo `AM-DG-2027.01` |
| M3 | Thi cuối kỳ | 50% | Điểm ít nhất 4,0/10 |

Theo quy tắc tính điểm giả định `AM-TD-2027.01`, học phần đạt khi đủ kết quả hợp lệ, điểm tổng kết ít nhất 5,0/10 và M3 ít nhất 4,0/10. Tính trên các giá trị đầy đủ, chỉ làm tròn điểm tổng kết một lần đến một chữ số thập phân theo quy tắc làm tròn đã công bố; mốc xét tổng kết là giá trị sau làm tròn. Không có quy tắc tự ép điểm tổng xuống 4,9 khi M3 không đạt.

Hạn nộp đơn miễn M2 của lớp là 17:00 ngày 10/09/2027 theo `Asia/Ho_Chi_Minh`; hồ sơ phải được nhận trước mốc này. Sinh viên nộp lúc 09:00 ngày 05/09/2027, được phê duyệt ngày 08/09/2027. Tại thời điểm duyệt, M2 hiện tại chưa có kết quả công bố.

### 7.2. Diễn giải quyết định

Các điều kiện của `AM-DG-2027.01` được đáp ứng:

- Đúng cơ sở, khóa, chương trình, kỳ và học phần.
- Lần đăng ký trước đã không đạt nhưng nguồn M2 còn hợp lệ.
- Điểm nguồn 6,5 đạt ngưỡng 5,0; cùng rubric và chuẩn đầu ra.
- Ngày phê duyệt nằm trong hạn 12 tháng kể từ 15/03/2027.
- Đơn đúng hạn, lần đăng ký đích còn hiệu lực, chưa có kết quả M2 đích được công bố.

Quyết định `QD-078` miễn **thực hiện lại M2 của DK-241** và dùng 6,5/10 từ `KQ-118-M2-v1`. Không sửa điểm của `DK-118`, không biến lần học trước thành đạt, không tạo một lần thi M2 giả ở lớp hiện tại.

Sinh viên vẫn thực hiện M1, vẫn được xếp vào danh sách thi M3 và vẫn phải đáp ứng các điều kiện dự thi khác của lớp nếu có. Quyết định này không cấp thêm 3 tín chỉ và không tự miễn học phí của lần học lại.

### 7.3. Tính điểm và kết luận học vụ

Giả sử kết quả hiện tại là M1 = 8,0 và M3 = 7,2:

```text
M2 dùng để tính = 6,5 từ quyết định QD-078
Điểm tổng kết = 8,0 × 30% + 6,5 × 20% + 7,2 × 50%
              = 2,4 + 1,3 + 3,6
              = 7,3

M3 = 7,2 ≥ 4,0
Điểm tổng kết = 7,3 ≥ 5,0
Kết luận: lần đăng ký DK-241 đạt theo các điều kiện đã cho.
```

Ba cách xử lý sai thường gặp:

- Điền M2 = 10 vì được miễn: làm tăng điểm không có căn cứ.
- Điền M2 = 0 vì không dự đánh giá hiện tại: phủ nhận quyết định miễn đã được duyệt.
- Bỏ M2 rồi chia lại 30% và 50% thành 37,5% và 62,5%: tạo công thức khác với phương án đã phê duyệt.

Một trường hợp khác có M1 = 9,0, M2 thay thế = 8,5, M3 = 3,5 thì tổng có trọng số là 6,15, làm tròn thành 6,2. Học phần vẫn **không đạt** do M3 dưới 4,0. Điểm thay thế không bỏ được điều kiện bắt buộc của thi cuối kỳ. Theo chính sách giả định này, hệ thống giữ điểm tổng 6,2 cùng lý do không đạt, không tự sửa thành 4,9.

### 7.4. Hồ sơ đầu ra và tiêu chí nghiệm thu hoàn chỉnh

Sau tiếp nhận, xác minh và phê duyệt, bộ phận học vụ áp dụng `QD-078`, đối chiếu nghĩa vụ M2/M3 rồi công bố kết quả khi M1 và M3 hoàn tất. Sản phẩm nghiệp vụ tối thiểu của kịch bản này gồm:

| Trường đầu ra | Giá trị của kịch bản |
|---|---|
| Cơ sở / người học | `AM` / `SV025` |
| Khóa / chương trình | 2025 / `CT-KTPM-K25-v2` |
| Học phần / kỳ / lớp | `HP-CSDL201` / `HK1-2027-2028` / `LHP-CSDL201-271-A` |
| Đích được miễn | Chỉ M2 của lần đăng ký `DK-241` |
| Quyết định / hiệu lực | `QD-078`, được phê duyệt và có hiệu lực 08/09/2027 trong kịch bản |
| Căn cứ | `AM-DG-2027.01`, xác nhận cùng chuẩn đầu ra và rubric `R-M2-v2`; quy tắc tính điểm `AM-TD-2027.01` |
| Nguồn được giữ nguyên | M2 của `DK-118`, `KQ-118-M2-v1`, 6,5/10, đánh giá 15/03/2027 |
| Giá trị dùng ở đích | 6,5/10, trọng số 20%, loại dùng lại kết quả; không tạo lần dự M2 giả |
| Nghĩa vụ còn lại | M1 và M3 theo phương án của lớp; không đổi suất lớp hoặc học phí |
| Kết quả cuối cùng | M1 = 8,0; M3 = 7,2; tổng kết = 7,3; `DK-241` đạt theo các điều kiện đã cho |
| Dấu vết | Liên kết nguồn, xác nhận chuyên môn, người duyệt, thời điểm áp dụng, lịch sử công bố và thông báo người học |

Bộ tiêu chí nghiệm thu sau gắn đầu vào với kết quả, không chỉ kiểm tra trạng thái đơn:

| Mã | Given: đã có | When: sự kiện | Then: kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | Các dữ kiện ở 7.1 và quyền phê duyệt hợp lệ | Phê duyệt `QD-078` | Ghi đúng M2/`DK-241`, nguồn `KQ-118-M2-v1`, điểm 6,5 và trọng số 20%; không sửa `DK-118` |
| AC-02 | Quyết định được áp dụng đầy đủ | Đối chiếu nghĩa vụ đánh giá và thông báo | Không bắt dự M2, vẫn bắt thực hiện M1/M3; người học thấy cùng phạm vi miễn với danh sách tổ chức đánh giá |
| AC-03 | Quyết định đã ký nhưng ghi nhận điểm hoặc cập nhật nghĩa vụ chưa hoàn tất | Thử áp dụng lại cùng quyết định | Hiển thị phần chưa áp dụng đủ, hoàn tất phần thiếu mà không sinh điểm thay thế trùng hoặc thông báo đã xong sai thực tế |
| AC-04 | `DK-241` đã công bố tổng kết 7,3 | Nguồn M2 được phúc khảo thành 7,0 | Chuyển cần rà soát, giữ lịch sử 7,3; chỉ tạo kết quả 7,4 sau quyết định điều chỉnh hợp lệ và kiểm tra tác động hạ nguồn |

Ba lựa chọn thiết kế cần giải thích khi bàn giao đặc tả:

1. **Gắn miễn với M2/`DK-241`, không chỉ với sinh viên hoặc học phần:** giới hạn đúng lần học lại, không miễn nhầm M3 hoặc mang quyền miễn sang kỳ sau.
2. **Giữ nguyên nguồn phiên bản v1 và quyết định áp dụng:** tái lập được 7,3 tại thời điểm công bố; v2 sau phúc khảo phải có quan hệ điều chỉnh thay vì ghi đè chứng cứ cũ.
3. **Tách phê duyệt, áp dụng và công bố:** phát hiện được quyết định đã ký nhưng nghĩa vụ/điểm chưa cập nhật; tránh báo người học được miễn trong khi danh sách thi vẫn yêu cầu dự M2.

## 8. Bảng quyết định cho chính sách AM

Bảng dưới chỉ áp dụng cho `AM-DG-2027.01`; mỗi dòng giả định các điều kiện khác đã đạt. Nếu nhiều điều kiện cùng sai, hồ sơ cần lưu đủ các lý do đã xác định.

| Điều kiện kiểm tra | Kết quả | Điểm M2 đích | Nghĩa vụ tiếp theo |
|---|---|---|---|
| Mọi điều kiện đạt và có phê duyệt hợp lệ | Chấp nhận miễn làm lại M2 | Dùng đúng điểm nguồn trong quyết định | Không dự M2; vẫn thực hiện M1 và M3 |
| Điểm nguồn 4,9/10 | Không đủ ngưỡng | Chưa có điểm thay thế | Thực hiện M2 hiện tại theo phương án của lớp |
| Nguồn đang phúc khảo | Chưa đủ căn cứ quyết định | Chưa có điểm thay thế | Chờ giải quyết nguồn; đơn chờ không tự đình chỉ nghĩa vụ M2 |
| Nguồn khác rubric, chưa có xác nhận tương đương phù hợp | Không đủ điều kiện của chính sách này | Chưa có điểm thay thế | Không tự dùng cùng tên học phần để bỏ qua khác biệt |
| Người học chỉ có chứng chỉ ngoài trường | Ngoài phạm vi miễn M2 | Không quy đổi tự động | Xét theo quy trình công nhận riêng nếu được phép |
| Nộp lúc đúng 17:00 ngày đóng nhận | Quá hạn theo điều kiện “trước mốc” của ví dụ | Chưa có điểm thay thế | Chỉ xử lý ngoại lệ nếu có thẩm quyền và căn cứ riêng |
| Nguồn đánh giá 15/03/2027, phê duyệt 15/03/2028 | Đạt điều kiện thời hạn 12 tháng theo ngày | Còn cần đạt mọi điều kiện khác | Không nhầm đạt thời hạn với đã được phê duyệt |
| Cùng nguồn trên, phê duyệt 16/03/2028 | Hết hiệu lực nguồn | Không dùng nguồn này | Áp dụng nghĩa vụ hiện tại hoặc quy trình khác được cho phép |
| Lần đăng ký đích đã rút | Không còn đối tượng áp dụng | Không ghi điểm vào lần đã rút | Hồ sơ kết thúc theo lý do không còn hiệu lực |
| M2 đích đã được công bố điểm | Không đủ điều kiện miễn theo chính sách này | Giữ kết quả hiện có cho tới quyết định hợp lệ khác | Không ghi đè qua chức năng miễn |
| Thi cuối kỳ M3 chưa đạt ngưỡng | Không thay đổi quyền miễn M2 đã hợp lệ | M2 vẫn là điểm thay thế đã duyệt | Kết luận học phần không đạt; xử lý thi lại theo chính sách tương ứng |

Các dòng kiểm tra thời hạn chỉ minh họa cách tính một điều kiện, không khẳng định hồ sơ ở tháng 03/2028 còn thuộc phạm vi kỳ học hoặc được nộp đúng hạn. Phải kiểm tra đồng thời phạm vi kỳ, hạn hồ sơ và mọi điều kiện khác.

## 9. Vòng đời hồ sơ và hiệu lực quyết định

Một vòng đời thực tế có thể mô tả như sau:

```mermaid
flowchart TD
    A["Nháp"] --> B["Đã nộp"]
    B --> C["Đang xác minh"]
    C --> D["Yêu cầu bổ sung"]
    D -->|Nộp đủ bằng chứng| C
    C --> E["Chờ phê duyệt"]
    E -->|Không đạt điều kiện| F["Từ chối có lý do"]
    E -->|Kiểm tra lại và duyệt hợp lệ| G["Đã phê duyệt"]
    G --> H["Áp dụng điểm và nghĩa vụ đánh giá"]
    H -->|Đối chiếu đã hoàn tất| I["Đã áp dụng"]
    H -->|Chưa hoàn tất| J["Đã phê duyệt, chưa áp dụng đủ"]
    J -->|Xử lý lại cùng quyết định| H
    I -->|Nguồn thay đổi hoặc phát hiện sai| K["Cần rà soát"]
    K -->|Xác nhận tiếp tục hợp lệ| L["Giữ nguyên có xác nhận"]
    K -->|Quyết định mới có thẩm quyền| M["Thay thế hoặc thu hồi có lịch sử"]
```

Trạng thái hồ sơ và trạng thái điểm không phải một:

- **Đã nộp** không nghĩa là được miễn; người học vẫn có nghĩa vụ theo lịch nếu chưa được thông báo khác có thẩm quyền.
- **Đã phê duyệt** phải chỉ rõ phạm vi, nguồn và chính sách; không chỉ là trạng thái chung của đơn.
- **Đã áp dụng** nghĩa là quyết định đã được phản ánh đúng ở thành phần đích và danh sách nghĩa vụ liên quan.
- **Cần rà soát** không tự động đồng nghĩa thu hồi. Cần xác định có được tạm dùng kết quả hiện có hay phải chặn bước học vụ nào theo chính sách.
- **Thu hồi** phải có căn cứ, thẩm quyền, thời điểm hiệu lực và phương án xử lý hậu quả; không xóa dấu vết đã từng phê duyệt.

Nếu bước ghi nhận điểm gặp lỗi sau khi quyết định được ký, hồ sơ phải hiển thị “đã phê duyệt, chưa áp dụng đủ” thay vì thông báo người học đã hoàn tất mọi việc. Khi xử lý lại cùng quyết định, không tạo thêm một điểm thay thế hay một lần miễn mới.

### 9.1. Tranh chấp cập nhật cùng lúc

Hai cán bộ cùng duyệt hai hồ sơ cho một M2 không được tạo hai kết quả đang hiệu lực. Tại thời điểm ghi nhận phải bảo đảm chỉ có một quyết định thay thế đang được dùng cho một thành phần của một lần đăng ký đích.

Tương tự, nếu giảng viên công bố điểm M2 trong lúc hồ sơ miễn chờ duyệt, bước phê duyệt phải kiểm tra lại và dừng theo chính sách AM. Không để kết quả phụ thuộc việc màn hình nào được mở trước.

### 9.2. Phúc khảo hoặc hủy kết quả nguồn

Giả sử sau khi `QD-078` được áp dụng, M2 nguồn được phúc khảo từ 6,5 lên 7,0. Không sửa âm thầm bản ghi nguồn `v1` đã được trích trong quyết định. Phải có phiên bản nguồn mới và quan hệ giữa hai kết quả.

Theo chính sách giả định AM:

1. Phát hiện mọi quyết định đang phụ thuộc kết quả nguồn cũ.
2. Chuyển hồ sơ sang cần rà soát; nếu điểm đích chưa công bố, chặn công bố cho đến khi xử lý xong.
3. Nếu điểm đích đã công bố, giữ lịch sử công bố hiện có; không tự sửa điểm hoặc tự thu hồi quyền đăng ký đã cấp. Mở quy trình điều chỉnh có thẩm quyền.
4. Cấp quyết định điều chỉnh nếu được chấp nhận và tính lại theo phiên bản nguồn mới.
5. Kiểm tra lại các tác động hạ nguồn và thông báo kết quả phù hợp cho người học.

Với M1 = 8,0 và M3 = 7,2 ở ví dụ, nếu quyết định điều chỉnh cho dùng M2 = 7,0 thì điểm mới là `2,4 + 1,4 + 3,6 = 7,4`. Bảng điểm phải giải thích được sự thay đổi từ 7,3 sang 7,4 bằng quyết định và thời điểm hiệu lực, không chỉ hiện con số cuối cùng.

Nếu nguồn bị hủy vì sai người học hoặc bằng chứng không hợp lệ, tác động có thể khác hoàn toàn một lần tăng điểm do phúc khảo. Cần xử lý theo lý do và chính sách tương ứng, không dùng cùng một thao tác “đồng bộ lại điểm”.

## 10. Ranh giới với các nghiệp vụ đào tạo khác

### 10.1. Điều kiện tiên quyết và chương trình áp dụng cho khóa

Miễn M2 không đồng nghĩa đã đạt `HP-CSDL201`. Nếu học phần tiếp theo yêu cầu đã đạt `HP-CSDL201`, người học vẫn phải đạt học phần theo kết quả tổng hợp hợp lệ.

Với kết quả công nhận cả học phần, việc thỏa điều kiện tiên quyết cần kiểm tra theo chương trình áp dụng cho khóa và quy tắc chấp nhận loại kết quả công nhận. Không suy từ tên tương tự của học phần nguồn. Nếu chương trình K25-v2 yêu cầu một nhóm chuẩn đầu ra mà chương trình cũ không có, cần quyết định chuyển đổi hoặc bổ sung phù hợp.

### 10.2. Đăng ký lớp, suất cuối và danh sách chờ

Quyết định miễn một thành phần không làm giảm số người đăng ký lớp học phần, không giải phóng một suất và không đẩy người học khỏi danh sách chờ. Lớp vẫn quản lý đăng ký theo sức chứa của lớp.

Trong tình huống tranh suất cuối, một người được miễn M2 không tự có quyền ưu tiên hơn người khác. Chỉ quy tắc đăng ký có thẩm quyền mới quyết định ưu tiên. Người đang ở danh sách chờ cũng không được coi là đã có lần đăng ký đích có hiệu lực để áp dụng miễn theo điều kiện AM.

### 10.3. Lịch học và lịch thi

Miễn M2 không giải quyết mọi xung đột lịch của lớp. Người học vẫn phải kiểm tra lịch M1, M3 và các buổi học bắt buộc theo phương án đào tạo.

Với riêng lịch thi M2, hệ thống cần biết người học có nghĩa vụ tham gia hay không để không xếp chỗ không cần thiết. Nhưng miễn M2 không cho phép bỏ kiểm tra trùng lịch M3. Nếu hồ sơ mới đang chờ duyệt, không loại người học khỏi danh sách thi chỉ vì đã nộp đơn.

### 10.4. Học lại, thi lại và lựa chọn kết quả

- Học lại tạo một lần đăng ký mới; quyền dùng lại điểm phải được xác nhận cho đích mới theo chính sách.
- Thi lại là một lần thi thuộc phạm vi quy chế đã định; cần biết được giữ hay phải đánh giá lại những thành phần nào.
- Cách chọn điểm giữa các lần đăng ký, cách tính vào điểm trung bình và ký hiệu trên bảng điểm là quy tắc riêng.

Không dùng quyết định miễn M2 để xóa lịch sử lần học trước, tự chọn điểm cao nhất của từng thành phần từ nhiều lần học hoặc biến một lần thi lại thành một lần đăng ký học lại.

### 10.5. Học phí và xét tốt nghiệp

Miễn đánh giá không mặc nhiên miễn học phí. Nếu phí phụ thuộc tín chỉ đăng ký, số lần thi hoặc loại công nhận, phải áp dụng chính sách tài chính riêng, không suy ra từ trạng thái điểm.

Khi xét tốt nghiệp, cần phân biệt:

- Điểm tổng kết hợp lệ của học phần.
- Tín chỉ đạt và tín chỉ được công nhận.
- Điều kiện tham gia điểm trung bình.
- Chuẩn đầu ra độc lập với điểm học phần.
- Trạng thái rà soát, điều chỉnh hoặc tranh chấp ảnh hưởng đến quyền dùng kết quả.

Một nguồn được dùng cho nhiều quyết định không được làm tín chỉ tích lũy tăng nhiều lần cho cùng nghĩa vụ chương trình. Việc cho phép một kết quả đáp ứng nhiều nhóm yêu cầu phải được quy định trong chương trình và chính sách công nhận, không phải hệ quả tự động của thao tác liên kết nguồn.

## 11. Bộ dữ liệu và kiểm soát nghiệp vụ tối thiểu

### 11.1. Những nhóm thông tin cần lưu

| Nhóm | Thông tin quan trọng |
|---|---|
| Phạm vi đích | Cơ sở, người học, khóa, chương trình áp dụng, kỳ, học phần, lớp học phần, lần đăng ký, thành phần/lần thi nếu có |
| Yêu cầu | Loại miễn, lý do, thời điểm nhận hồ sơ, nguồn được đề nghị, trạng thái bổ sung |
| Bằng chứng nguồn | Đơn vị cấp, định danh kết quả, lần đăng ký và lần đánh giá nguồn, ngày đánh giá, trạng thái, phiên bản kết quả |
| Đối chiếu học thuật | Chuẩn đầu ra, rubric, phiên bản phương án đích, kết luận tương đương và người xác nhận |
| Căn cứ chính sách | Mã/phiên bản chính sách, điều khoản áp dụng, mốc chọn phiên bản và căn cứ ngoại lệ nếu có |
| Quyết định | Phạm vi được miễn, nguồn được duyệt, người quyết định, ngày hiệu lực, tình trạng thu hồi/thay thế |
| Điểm sử dụng | Điểm gốc, thang gốc, quy đổi được duyệt, điểm đích, trọng số, quy tắc làm tròn |
| Lịch sử tác động | Lần công bố, điều chỉnh, phụ thuộc nguồn, tác động đến học vụ và thông báo đã gửi |

Không cần đưa toàn bộ tài liệu chứng minh vào màn hình của mọi giảng viên. Người chấm điểm có thể chỉ cần biết M2 được miễn theo quyết định nào, điểm nào được dùng và còn nghĩa vụ gì. Quyền xem bằng chứng phải phù hợp vai trò.

### 11.2. Các bất biến cần bảo vệ

1. Một thành phần của một lần đăng ký đích chỉ có một kết quả đang được dùng tại một thời điểm.
2. Không có điểm thay thế đang hiệu lực nếu thiếu quyết định có thẩm quyền và nguồn hợp lệ.
3. Điểm nguồn gốc không bị sửa chỉ để phục vụ công thức của lớp đích.
4. Điểm dùng tính phải tái lập được từ nguồn, quy tắc quy đổi và phiên bản chính sách đã lưu.
5. Tổng trọng số và điều kiện bắt buộc theo đúng phương án áp dụng; không tự thay đổi khi có miễn.
6. Quyết định cho M2 không mở rộng ngầm sang M3, toàn bộ học phần hoặc lần đăng ký khác.
7. Thu hồi hoặc điều chỉnh không xóa lịch sử kết quả đã công bố.
8. Công nhận hoặc dùng lại kết quả không tự nhân số tín chỉ đã tích lũy.

### 11.3. Thông báo kết quả cho người học

Thông báo cần nói được **được miễn việc gì, điểm nào được dùng, vẫn phải làm gì**. Ví dụ:

> Hồ sơ QD-078 đã được áp dụng cho M2 của lần đăng ký DK-241. Bạn không phải làm lại bài thực hành M2; điểm dùng để tính là 6,5/10 từ kết quả đã được duyệt. Bạn vẫn cần hoàn thành M1 và dự thi M3 theo lịch của lớp. Quyết định này không thay đổi học phí của lần đăng ký.

Nếu bị từ chối vì điểm nguồn dưới ngưỡng, cần nêu đúng điều kiện và nghĩa vụ hiện tại, không chỉ báo “không đủ điều kiện miễn”. Nếu chưa được duyệt, phải nhắc rõ đơn chờ xử lý không tự thay đổi nghĩa vụ dự đánh giá.

## 12. Kiểm chứng đặc tả bằng các tình huống biên

Các tình huống dưới đây kiểm tra phạm vi và ý nghĩa học vụ, không chỉ kiểm tra ô nhập liệu:

| Tình huống | Điều phải chứng minh |
|---|---|
| Nguồn đạt đúng 5,0 và nguồn 4,9 | Biên điểm được áp dụng đúng, không làm tròn tùy tiện để đủ điều kiện |
| Duyệt đúng ngày tròn 12 tháng và ngày kế tiếp | Mốc hiệu lực dùng ngày phê duyệt, cộng tháng theo lịch đúng quy tắc |
| Hồ sơ nhận trước hạn một giây và đúng thời điểm đóng | Điều kiện “trước mốc” và múi giờ được hiểu thống nhất |
| Mã học phần giống nhưng chương trình/rubric khác | Không chấp nhận chỉ vì trùng mã; phải kiểm tra tương đương theo chính sách |
| Nguồn đang phúc khảo khi duyệt | Không dùng kết quả chưa ổn định theo chính sách AM |
| Nguồn mở phúc khảo sau khi quyết định đã áp dụng | Kích hoạt rà soát phụ thuộc, không sửa âm thầm kết quả đích |
| Có hai hồ sơ cùng đích, duyệt gần đồng thời | Chỉ một quyết định đang hiệu lực, không cộng hoặc ghi đè mất lịch sử |
| Giảng viên công bố M2 trước lúc cán bộ duyệt miễn | Phê duyệt kiểm tra lại điều kiện; không ghi đè kết quả đã công bố |
| Người học rút lớp hoặc chuyển lớp sau khi nộp | Không áp dụng quyết định vào đích cũ không còn phù hợp |
| Người học mới ở danh sách chờ | Chưa thỏa điều kiện có lần đăng ký đích hiệu lực của AM |
| M3 không đạt nhưng điểm tổng trên 5,0 | Kết luận không đạt theo điều kiện bắt buộc, M2 miễn không cứu điều kiện M3 |
| Chỉ có ký hiệu công nhận không điểm | Không tự coi là điểm 0 hoặc 10; chuyển đúng quy trình công nhận |
| Nguồn bị hủy sau khi kết quả đích đã dùng cho tiên quyết | Có quy trình xử lý tác động học vụ; không tự xóa đăng ký tiếp theo |
| Áp dụng lại cùng quyết định sau lỗi xử lý | Không tạo bản ghi thay thế trùng hoặc số tín chỉ mới |

Ngoài kết quả đạt/không đạt của từng ca, cần kiểm tra người học và từng vai trò nghiệp vụ nhìn thấy trạng thái có thống nhất hay không. Một màn hình báo “đã miễn” trong khi danh sách thi vẫn bắt buộc dự M2 là một lỗi nghiệp vụ, dù phép tính điểm cuối kỳ chưa chạy.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng ô miễn chung và tự gán M2 = 10 hoặc 0 | Trộn nghĩa vụ dự đánh giá với giá trị kết quả; làm sai tổng kết và quyền lợi người học | Tách trạng thái miễn, nguồn, điểm dùng tính và quyết định. Với `QD-078`, dùng 6,5 chứ không phải 10 hay 0 |
| Bỏ M2 rồi chia lại trọng số M1/M3 | Coi miễn làm lại là bỏ thành phần trong thiết kế; thay đổi ý nghĩa điểm học phần | Giữ 30%–20%–50% của phương án AM; chỉ đổi công thức khi có phương án thay thế được duyệt |
| Sao chép quyền miễn từ mã học phần sang mọi lần học lại | Thiếu định danh lớp, kỳ và lần đăng ký; miễn nhầm đích hoặc bỏ nhầm lần thi cuối kỳ | Gắn M2/`DK-241`/lớp/kỳ cụ thể; lần đăng ký mới phải kiểm tra và phê duyệt phạm vi mới |
| Chỉ kiểm tra nguồn khi nộp đơn | Bỏ qua nguồn vừa hết hạn, mở phúc khảo hoặc M2 đích đã công bố; quyết định dựa trên dữ liệu cũ | Kiểm tra lại tại lúc duyệt và trước khi áp dụng; nếu trạng thái đổi, dừng và ghi đúng lý do theo `AM-DG-2027.01` |
| Ghi đè v1 bằng điểm nguồn mới sau phúc khảo | Không lưu quan hệ phụ thuộc và hiệu lực; không giải thích được tổng kết đã công bố | Giữ v1 và lịch sử 7,3, chuyển cần rà soát; quyết định điều chỉnh hợp lệ mới cho dùng v2 để tính 7,4 |
| Cho hai hồ sơ cùng đích đều có hiệu lực hoặc áp dụng lại tạo bản ghi thứ hai | Không kiểm soát duy nhất ở lúc ghi nhận; điểm thay thế và lịch sử trở nên mâu thuẫn | Kiểm chứng chỉ một kết quả đang dùng cho M2/`DK-241`; xử lý lại cùng quyết định chỉ hoàn tất phần thiếu, không sinh kết quả trùng |
| Coi công nhận không điểm là miễn M2 và tự cộng tín chỉ/điểm trung bình | Trộn công nhận học phần với thay thế thành phần; có thể nhân tín chỉ hoặc mở sai điều kiện tiên quyết | Chuyển đúng quy trình công nhận, lưu ký hiệu không điểm; xét tín chỉ, điểm trung bình và tiên quyết theo chương trình khóa cùng chính sách công nhận |

## Bài thực hành

Dùng đúng `AM-DG-2027.01`, `AM-TD-2027.01` và phương án M1 30%, M2 20%, M3 50% đã mô tả. Sáu ca dưới độc lập, không cộng dồn dữ kiện. Nếu đề không nêu khác, các điều kiện về cơ sở, khóa, chương trình, hạn hồ sơ, nguồn, thẩm quyền và lần đăng ký đều đạt. Mỗi bài yêu cầu một sản phẩm nhỏ có thể tự đối chiếu.

1. **Tính kết quả cơ bản.** Sinh viên B được duyệt và áp dụng miễn M2, dùng nguồn 6,5/10; M1 = 8,0, M3 = 7,2. Lập một dòng kết quả gồm điểm từng thành phần, tổng kết, trạng thái học phần và lý do; nêu miễn M2 có làm thay đổi trọng số không.
2. **Nghĩa vụ khi chờ duyệt.** Sinh viên A học lại, nguồn M2 = 7,0/10, cùng rubric, đã công bố và còn hạn. Hồ sơ đang chờ phê duyệt khi ngày thực hiện M2 hiện tại đã đến. Viết thông báo tối đa ba câu trả lời có được bỏ M2 ngay không và còn nghĩa vụ gì; chỉ rõ ai cần xử lý nếu có vướng mắc lịch.
3. **Nguồn không tương đương.** Sinh viên C có nguồn M2 = 9,0/10 nhưng rubric khác; chưa có căn cứ đáp ứng yêu cầu tương đương của AM. Lập một dòng bảng quyết định gồm điều kiện không đạt, kết luận xét miễn và bước tiếp theo. Nêu có được chọn chính sách khác hoặc quy đổi tùy ý chỉ vì điểm cao không.
4. **Điểm tổng cao nhưng điều kiện riêng không đạt.** Sinh viên D đã được thay thế M2 hợp lệ = 8,5; M1 = 9,0, M3 = 3,5. Ghi phép tính trước và sau làm tròn, trạng thái học phần, lý do; viết một tiêu chí Given–When–Then ngăn hệ thống kết luận đạt chỉ theo tổng điểm.
5. **Thiết kế ranh giới công nhận.** Sinh viên E được một quyết định riêng công nhận toàn bộ học phần với ký hiệu không điểm số. Nhân viên đề nghị gán M2 = 10, bỏ M3 rồi đưa vào điểm trung bình. Viết phương án sửa gồm: tuyến nghiệp vụ đúng, các thuộc tính cần xác nhận từ quyết định/chương trình, và ba việc không được tự động suy ra từ ký hiệu không điểm.
6. **Thiết kế điều chỉnh sau công bố.** Một hồ sơ độc lập đã áp dụng `QD-078`: M1 = 8,0; M2 nguồn v1 = 6,5; M3 = 7,2; tổng kết 7,3 đã công bố. Sau đó phúc khảo nguồn tạo v2 = 7,0. Thiết kế luồng 4–6 bước, tính kết quả nếu được duyệt điều chỉnh và nêu dữ liệu phải giữ để giải thích thay đổi. Viết thêm một tiêu chí nghiệm thu bảo vệ đăng ký học phần tiếp theo vốn đã dựa vào kết quả cũ.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. M1 = 8,0; M2 = 6,5 theo quyết định; M3 = 7,2. Tổng `8,0 × 0,3 + 6,5 × 0,2 + 7,2 × 0,5 = 7,3`; kết luận đạt vì đủ kết quả, tổng ≥ 5,0 và M3 ≥ 4,0. Giữ trọng số 30%–20%–50%, vì AM chỉ miễn thực hiện lại M2 chứ không bỏ M2 khỏi phương án.
2. Thông báo mẫu: “Hồ sơ miễn M2 của bạn đang chờ phê duyệt nên chưa tạo quyền bỏ M2; bạn vẫn thực hiện nghĩa vụ theo lịch hiện hành. Nếu có vướng mắc lịch, hãy liên hệ bộ phận học vụ/cấp có thẩm quyền để được xử lý trước buổi đánh giá.” Nguồn đạt điều kiện không thay thế quyết định, nên không tự loại A khỏi danh sách đánh giá.
3. Điều kiện không đạt: chưa đáp ứng cùng rubric/chuẩn đầu ra được yêu cầu; kết luận chưa đủ điều kiện miễn M2 theo AM, không tạo điểm thay thế. Bước tiếp theo là xác minh học thuật và thông báo nghĩa vụ M2; nếu thực sự ngoài phạm vi AM thì chỉ chuyển quy trình khác khi có căn cứ cho phép. Điểm 9,0 không chứng minh tương đương, không cho phép tự đổi chính sách hay tự quy đổi.
4. Tổng trước làm tròn `9,0 × 0,3 + 8,5 × 0,2 + 3,5 × 0,5 = 6,15`; sau làm tròn là 6,2. Học phần không đạt vì M3 < 4,0, không tự ép tổng xuống 4,9. **Given** đủ kết quả hợp lệ và M3 = 3,5; **When** tổng kết ra 6,2 theo AM; **Then** ghi không đạt kèm lý do ngưỡng M3, giữ M2 thay thế và điểm tổng đúng phép tính.
5. Tuyến đúng là công nhận toàn bộ học phần, không phải miễn riêng M2. Cần xác nhận cơ sở, người học, quyết định, chương trình/khóa đích, học phần được công nhận, số tín chỉ, ký hiệu, hiệu lực và quy tắc dùng cho điểm trung bình/tiên quyết/tốt nghiệp. Không tự: (a) đổi ký hiệu không điểm thành 10 hoặc 0; (b) cộng tín chỉ lặp lại cho cùng nghĩa vụ chương trình; (c) cho kết quả tham gia điểm trung bình hoặc thỏa tiên quyết khi chưa có quy tắc cho phép. Không suy nghĩa vụ thi từ ô M2; phải đối chiếu phạm vi công nhận trong quyết định hợp lệ.
6. Luồng gợi ý: (1) ghi nhận nguồn v2 và quan hệ với v1; (2) tìm các quyết định phụ thuộc, chuyển cần rà soát; (3) giữ lịch sử công bố 7,3 và kiểm tra tác động học vụ; (4) cấp quyết định điều chỉnh có thẩm quyền nếu chấp nhận v2; (5) tính và công bố phiên bản mới, đối chiếu tác động hạ nguồn; (6) thông báo phạm vi điều chỉnh. Kết quả mới `2,4 + 1,4 + 3,6 = 7,4`; giữ v1/v2, quyết định cũ/mới, phiên bản chính sách, người duyệt và thời điểm hiệu lực. **Given** đăng ký tiếp theo đã được chấp thuận bằng kết quả 7,3; **When** nguồn mở phúc khảo; **Then** không tự xóa đăng ký đó, ghi nhận tác động cần xử lý theo chính sách và thẩm quyền. Một biến động nguồn không phải lệnh tự thu hồi mọi quyền lợi hạ nguồn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao quyết định miễn không thể chỉ lưu mã học phần và người học, dù cơ sở chỉ có một lớp học phần trong kỳ này?
2. Điểm 0, điểm chưa có và ký hiệu công nhận không điểm khác nhau ở ý nghĩa nào khi tính kết quả?
3. Tại sao điều kiện đã nộp hồ sơ đúng hạn chưa đủ để khẳng định nguồn còn hiệu lực vào ngày phê duyệt theo chính sách AM?
4. Đã phê duyệt nhưng chưa áp dụng đủ khác đã áp dụng như thế nào đối với người học và bộ phận tổ chức thi?
5. Nếu hai hồ sơ hợp lệ cùng xin miễn M2 cho một lần đăng ký, có thể giữ đồng thời hai điểm thay thế đang dùng rồi chọn sau khi công bố không?
6. Người ở danh sách chờ được miễn M2 của một học phần có tự được ưu tiên suất cuối, bỏ kiểm tra trùng lịch M3 hoặc thỏa tiên quyết của học phần kế tiếp không?
7. Ai quyết định một kết quả công nhận được tham gia điểm trung bình và được dùng xét tốt nghiệp: bảng quy đổi điểm hay chính sách/chương trình có thẩm quyền?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Mã học phần không xác định lần đăng ký, thành phần hay lần thi được miễn. Các lần học lại, chuyển lớp hoặc kỳ sau có thể dùng phương án khác; lưu đúng đích ngăn quyền miễn lan sang M3 hoặc lần đăng ký mới.
2. Điểm 0 là kết quả số có ý nghĩa; chưa có điểm nghĩa là chưa đủ dữ liệu kết luận; ký hiệu công nhận không điểm là loại kết quả học vụ theo chính sách. Không thay cả ba bằng cùng một giá trị, vì sẽ làm sai trạng thái hoàn tất và phép tính điểm trung bình.
3. AM dùng ngày phê duyệt để kiểm tra tuổi nguồn, còn hạn nộp là điều kiện riêng. Một nguồn còn hạn khi nộp có thể hết 12 tháng khi duyệt; cần kiểm tra lại cả thời hạn và trạng thái nguồn, không suy quyền miễn từ biên nhận đơn.
4. Đã phê duyệt xác nhận quyền theo quyết định nhưng có thể chưa ghi đủ điểm hoặc cập nhật nghĩa vụ. Chỉ báo đã áp dụng khi các phần liên quan được đối chiếu hoàn tất; trạng thái trung gian phải nêu rõ phần còn thiếu để học vụ xử lý, không báo sai rằng mọi việc đã xong.
5. Không. Một thành phần của một lần đăng ký chỉ có một kết quả đang dùng tại một thời điểm. Cần giải quyết lựa chọn nguồn/quyết định theo chính sách trước khi áp dụng, giữ lịch sử hồ sơ còn lại thay vì công bố trên hai kết quả mâu thuẫn.
6. Không. AM đòi lần đăng ký đích có hiệu lực; người chờ chưa có quyền áp dụng miễn theo điều kiện này. Miễn M2 không cấp suất, không bỏ nghĩa vụ M3 hoặc làm học phần đạt; ưu tiên, trùng lịch và tiên quyết vẫn phải xét riêng theo chương trình khóa và quy định liên quan.
7. Chính sách công nhận, quy chế tính điểm và chương trình áp dụng cho khóa quyết định phạm vi sử dụng kết quả. Bảng quy đổi chỉ chuyển giá trị khi được phép, không tự tạo quyền cộng tín chỉ, tham gia điểm trung bình hay đủ điều kiện tốt nghiệp.

</details>

## Checklist nghiệm thu

- [ ] Xác định cơ sở, người học, khóa, chương trình áp dụng, kỳ, lớp, lần đăng ký và thành phần/lần thi đích; không chỉ lưu mã học phần.
- [ ] Ghi mã/phiên bản chính sách, phạm vi và mốc chọn phiên bản; không tự chọn bản mới nhất hoặc mở rộng ví dụ AM cho cơ sở khác.
- [ ] Tách được miễn có điểm, miễn không điểm, công nhận cả học phần, hoãn thi và thi lại thành các kết quả xử lý khác nhau.
- [ ] Kiểm tra nguồn đúng người, đúng rubric/chuẩn đầu ra, trạng thái công bố, thời hạn và phiên bản cả khi nộp lẫn khi phê duyệt.
- [ ] Thử biên nguồn 4,9/5,0, đúng ngày tròn 12 tháng/ngày kế tiếp và thời điểm trước/đúng hạn nhận hồ sơ.
- [ ] Ghi nguồn gốc, điểm dùng tính, trọng số và quyết định; tái lập được tổng 7,3 và ca tổng 6,2 nhưng không đạt vì M3.
- [ ] Kiểm chứng hồ sơ chờ không tự loại người học khỏi nghĩa vụ; phê duyệt nhưng áp dụng thiếu có trạng thái và cách xử lý lại rõ ràng.
- [ ] Hai hồ sơ cùng đích hoặc xử lý lại một quyết định không tạo hai điểm thay thế đang hiệu lực, không ghi đè kết quả M2 đã công bố qua cửa miễn.
- [ ] Phúc khảo/hủy nguồn kích hoạt rà soát phụ thuộc, giữ lịch sử và yêu cầu quyết định điều chỉnh; không tự sửa kết quả đã công bố hoặc xóa đăng ký hạ nguồn.
- [ ] Kiểm tra riêng tiên quyết theo chương trình khóa, danh sách chờ/suất cuối, lịch M1/M3, học phí và tín chỉ; không suy các quyền này từ miễn M2.
- [ ] Đối chiếu thông báo người học với bảng điểm và danh sách tổ chức đánh giá; quyền xem bằng chứng được giới hạn theo vai trò.

## Tổng kết

Đặc tả đúng miễn đánh giá phải nối được bốn lớp: **phạm vi nghĩa vụ được miễn → căn cứ và nguồn kết quả → điểm hoặc ký hiệu được dùng → tác động học vụ**.

Trước khi coi một hồ sơ đã hoàn tất, cần trả lời rõ: miễn ở lần đăng ký và thành phần nào, theo chính sách của cơ sở nào và phiên bản nào, dùng kết quả nguồn nào, tính điểm ra sao, người học còn nghĩa vụ gì, và xử lý thế nào khi nguồn thay đổi. Khi những câu hỏi này chưa có đáp án, một dấu tích “miễn” chưa đủ để tạo kết quả đào tạo hợp lệ.

## Tài liệu tham khảo

1. **European Commission — ECTS Users' Guide 2015**, các phần về công nhận tín chỉ và công nhận kết quả học tập trước đó. Dùng để tra việc đối chiếu chuẩn đầu ra, phạm vi công nhận và hồ sơ kết quả; không lấy ECTS làm công thức tự đổi sang điểm M2 của AM. [Bản hướng dẫn chính thức](https://education.ec.europa.eu/sites/default/files/document-library-docs/ects-users-guide_en.pdf).
2. **QAA — UK Quality Code, Advice and Guidance: Assessment**, mục Recognition of prior learning và các nguyên tắc chất lượng đánh giá. Dùng để tra cách đặt yêu cầu nhất quán, công bằng, minh bạch cho quyết định dùng kết quả đã có; tài liệu không thay thế quy chế của cơ sở đào tạo Việt Nam. [Tài liệu QAA](https://www.qaa.ac.uk/docs/qaa/quality-code/advice-and-guidance-assessment.pdf).
3. **1EdTech — Comprehensive Learner Record Standard 2.0**. Dùng để tra cách biểu diễn thành tích người học, kết quả, đơn vị cấp và bằng chứng khi thiết kế liên kết nguồn được công nhận; chuẩn trao đổi dữ liệu không cấp thẩm quyền miễn hay tự quy đổi điểm. [Đặc tả CLR 2.0](https://www.imsglobal.org/spec/clr/v2p0/).

Các nguồn trên là tài liệu tham chiếu học thuật và chuẩn dữ liệu, không phải căn cứ ban hành chính sách `AM-DG-2027.01` hoặc `AM-TD-2027.01` giả định. Khi áp dụng thực tế, phải lập danh mục văn bản và quy chế học vụ đã được đúng cơ sở phê duyệt, phiên bản còn áp dụng cho khóa/kỳ tương ứng và điều khoản chuyển tiếp liên quan.
