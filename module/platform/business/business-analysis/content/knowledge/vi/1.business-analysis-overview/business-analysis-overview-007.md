# Các bên tham gia, trách nhiệm và phạm vi công việc của Business Analyst

Một yêu cầu có thể được diễn đạt rất rõ nhưng vẫn chưa sẵn sàng triển khai nếu không biết ai có quyền xác nhận. Ngược lại, một cuộc họp có đủ trưởng nhóm vẫn có thể bỏ sót người trực tiếp thực hiện công việc và phát hiện quá muộn rằng quy trình mới không vận hành được. BA cần hiểu cả hai mặt: ai chịu ảnh hưởng bởi thay đổi và ai chịu trách nhiệm cho từng quyết định.

Trong module **BUSINESS_ANALYSIS**, năng lực này xuất hiện xuyên suốt từ khảo sát nhu cầu, mô hình hóa BPMN, phân tích Fit–Gap, quy tắc DMN đến đặc tả, nghiệm thu, đối soát SQL, lựa chọn nhà cung cấp, phối hợp giữa các hệ thống và đánh giá sau thay đổi. Bài học tập trung cách xác định người cần tham gia và làm rõ phạm vi BA, thay vì chỉ ghi nhớ danh sách chức danh.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Nhận diện các bên liên quan dựa trên công việc, quyền quyết định, dữ liệu và tác động của thay đổi.
- Phân biệt người thực hiện, người quyết định, người cung cấp thông tin và người cần nhận thông báo.
- Giải thích BA chịu trách nhiệm gì và cần phối hợp với ai.
- Viết một mô tả phạm vi có điểm vào, điểm ra và điều kiện xử lý thay đổi.
- Xử lý tình huống các bên có cách hiểu hoặc ưu tiên khác nhau mà không tự thay người có thẩm quyền quyết định.

## 2. Bên liên quan không chỉ là người dự họp

Bên liên quan là cá nhân hoặc nhóm có quan hệ với nhu cầu, giải pháp hoặc thay đổi đang được phân tích. Họ có thể sử dụng, tài trợ, xây dựng, vận hành, kiểm soát, cung cấp dữ liệu hoặc chịu tác động từ kết quả.

Một người ít phát biểu vẫn có thể biết ngoại lệ quan trọng. Một người có ảnh hưởng lớn đến ngân sách chưa chắc biết chi tiết thao tác. BA cần xác định đúng đóng góp của từng bên, thay vì mặc định chức danh cao hơn sẽ thay thế được mọi nguồn thông tin khác.

### 2.1. Tìm bên liên quan theo luồng công việc

Một cách thực hiện là đi theo một đối tượng nghiệp vụ từ đầu đến cuối:

```text
Ai tạo dữ liệu hoặc yêu cầu?
          ↓
Ai kiểm tra điều kiện tiếp nhận?
          ↓
Ai xử lý và ai có quyền quyết định?
          ↓
Ai nhận kết quả và ai xử lý ngoại lệ?
          ↓
Ai đối soát, giám sát hoặc đánh giá hiệu quả?
```

Sau đó xem thêm những người cung cấp nguồn lực, người quản lý thay đổi và những hệ thống tham gia. Với một hệ thống, cần tìm người hoặc nhóm sở hữu hệ thống đó; tên hệ thống tự nó không thay thế một đầu mối chịu trách nhiệm.

### 2.2. Những nhóm thường gặp

| Nhóm | Thông tin hoặc quyền đóng góp | Rủi ro khi bỏ sót |
|---|---|---|
| Người sử dụng trực tiếp | Thao tác thực tế, điểm gây khó và tình huống ngoại lệ. | Quy trình mới khó dùng hoặc không phản ánh công việc. |
| Người hưởng lợi hoặc chịu ảnh hưởng | Kết quả mong muốn, tác động tích cực và bất lợi. | Chỉ tối ưu cho một bộ phận. |
| Chủ quy trình, chuyên gia nghiệp vụ | Quy tắc, trách nhiệm vận hành và căn cứ nghiệp vụ. | Quy tắc mâu thuẫn hoặc chưa có người xác nhận. |
| Người tài trợ, người có quyền ưu tiên | Mục tiêu, nguồn lực, giới hạn và đánh đổi. | Phạm vi không phù hợp mục tiêu hoặc nguồn lực. |
| Nhóm sản phẩm và dự án | Thứ tự triển khai, phụ thuộc, tiến độ và tổ chức phối hợp. | Quyết định nghiệp vụ không đi vào kế hoạch thực hiện. |
| Nhóm kỹ thuật và kiến trúc | Tính khả thi, cấu trúc hệ thống, tích hợp và vận hành kỹ thuật. | Giải pháp được hứa vượt khả năng hoặc thiếu ranh giới trách nhiệm. |
| Kiểm thử và người nghiệm thu | Bằng chứng kiểm tra và điều kiện chấp nhận. | Hiểu khác nhau về thế nào là hoàn thành. |
| Nhóm vận hành, dữ liệu và kiểm soát | Nhật ký, chỉ số, đối soát và xử lý bất thường. | Không đo được giá trị hoặc không khôi phục được khi lỗi. |
| Đối tác, nhà cung cấp | Năng lực cung cấp, giới hạn dịch vụ và trách nhiệm cam kết. | Giả định khả năng đáp ứng khi chưa có bằng chứng. |

Không phải thay đổi nào cũng cần đủ mọi nhóm trong bảng. BA cần chỉ ra vì sao mỗi bên được đưa vào hoặc chưa cần tham gia, phù hợp phạm vi đang phân tích.

## 3. Phân biệt bốn loại trách nhiệm

Câu “bộ phận tài chính phụ trách” còn quá rộng để phối hợp. Với mỗi công việc hoặc quyết định quan trọng, cần làm rõ ít nhất bốn điều:

| Loại trách nhiệm | Câu hỏi | Ví dụ |
|---|---|---|
| Thực hiện | Ai trực tiếp tạo ra kết quả? | BA soạn bản mô tả quy tắc và các câu hỏi cần xác nhận. |
| Quyết định hoặc xác nhận cuối cùng | Ai có thẩm quyền chấp nhận kết quả trong phạm vi đó? | Chủ quy trình xác nhận quy tắc tiếp nhận phiếu. |
| Tham vấn | Ai phải cung cấp kiến thức hoặc ý kiến trước quyết định? | Người lập phiếu, người duyệt, nhóm kiểm soát và kỹ thuật. |
| Nhận thông tin | Ai cần biết kết quả để thực hiện công việc tiếp theo? | Nhóm kiểm thử, đào tạo và vận hành. |

Bốn loại này có thể được thể hiện trong ma trận trách nhiệm. Điều quan trọng là định nghĩa ý nghĩa và quyền hạn, không phải lựa chọn ký hiệu nào.

### 3.1. Không nhập nhằng giữa soạn, xác nhận và quyết định

BA soạn một bảng quy tắc không có nghĩa BA được tự ban hành quy tắc. Người dùng xác nhận “biên bản phản ánh đúng lời tôi nói” không có nghĩa họ đủ quyền phê duyệt thay đổi chính sách. Nhóm kỹ thuật xác nhận “làm được” cũng chưa xác nhận “đây là điều tổ chức cần làm”.

Một người có thể giữ nhiều vai trò. Khi đó nên ghi rõ họ xác nhận với trách nhiệm nào. Nếu quyết định cần nhiều cấp theo cơ chế tổ chức, cần nêu rõ từng quyết định và điểm chuyển cấp, không giả định một chữ ký duy nhất luôn đủ.

### 3.2. Một đầu mối điều phối chưa thay thế mọi chủ sở hữu

Dự án tích hợp có thể chọn một người điều phối sự cố chung, trong khi từng hệ thống vẫn chịu trách nhiệm sửa lỗi ở phần mình. Tương tự, BA có thể theo dõi câu hỏi mở nhưng người sở hữu quy tắc vẫn chịu trách nhiệm đưa ra câu trả lời nghiệp vụ.

## 4. BA chịu trách nhiệm cho những việc gì?

Phạm vi cụ thể của một vị trí BA thay đổi theo tổ chức. Trong bài học này, có thể dùng các trách nhiệm sau để trao đổi và thống nhất từ đầu:

1. **Làm rõ nhu cầu và vấn đề.** Phân biệt triệu chứng, nguyên nhân giả định, kết quả mong muốn và yêu cầu về giải pháp.
2. **Tổ chức khai thác thông tin.** Chọn cách tìm hiểu, mời đúng người và xác nhận những thông tin quan trọng.
3. **Phân tích và diễn đạt.** Làm rõ quy trình, dữ liệu, quy tắc, ngoại lệ, phụ thuộc và phương án đáp ứng.
4. **Giữ tính nhất quán.** Liên kết nhu cầu với yêu cầu, mô hình, quyết định, ca nghiệm thu và cách đo.
5. **Hỗ trợ quyết định.** Trình bày lựa chọn, bằng chứng, giới hạn và tác động để người có quyền quyết định.
6. **Hỗ trợ xác minh và nghiệm thu.** Làm rõ điều kiện chấp nhận, giải thích yêu cầu và phân tích chênh lệch.
7. **Theo dõi giá trị.** Phối hợp định nghĩa chỉ số, đối chiếu kết quả và đề xuất cải thiện sau thay đổi.

BA chịu trách nhiệm về chất lượng công việc phân tích của mình: thông tin có nguồn, giả định được ghi rõ, mâu thuẫn được đưa ra xử lý, yêu cầu đủ rõ cho mục đích sử dụng và quyết định có thể truy lại. BA không thể bảo đảm một mục tiêu kinh doanh chỉ bằng việc viết đúng tài liệu; kết quả còn phụ thuộc triển khai, sử dụng, dữ liệu và cách tổ chức công việc.

## 5. Ranh giới với các vai trò thường phối hợp

| Vai trò phối hợp | Trọng tâm cần thống nhất | BA đóng góp thế nào? |
|---|---|---|
| Chủ quy trình hoặc chuyên gia nghiệp vụ | Quy tắc, tính đúng nghiệp vụ và cách vận hành. | Phát hiện chỗ chưa rõ, mô hình hóa và xin xác nhận có căn cứ. |
| Chủ sản phẩm hoặc người có quyền ưu tiên | Mục tiêu sản phẩm và thứ tự thực hiện. | Cung cấp phân tích giá trị, phụ thuộc, rủi ro và tác động. |
| Quản lý dự án hoặc người điều phối | Kế hoạch, nguồn lực và tiến độ thực hiện chung. | Ước lượng phần phân tích, nêu phụ thuộc và báo điểm chưa đủ rõ. |
| Thiết kế trải nghiệm | Cách người dùng tương tác và thực hiện công việc. | Cung cấp ngữ cảnh, dữ liệu, quy tắc và ngoại lệ cần hỗ trợ. |
| Kỹ sư, kiến trúc sư | Cách triển khai kỹ thuật và phân bổ trách nhiệm hệ thống. | Làm rõ hành vi mong đợi, điều kiện nghiệp vụ và đánh đổi. |
| Kiểm thử | Cách kiểm tra và bằng chứng chất lượng. | Cung cấp ví dụ, tiêu chí và giải thích logic cần xác minh. |
| Người có quyền nghiệm thu | Chấp nhận kết quả theo điều kiện và phạm vi đã thống nhất. | Chuẩn bị nội dung và bằng chứng để hỗ trợ quyết định. |
| Nhóm dữ liệu và vận hành | Chất lượng dữ liệu, chỉ số và khả năng vận hành. | Thống nhất ý nghĩa dữ liệu, cách đối soát và cách đọc kết quả. |

Các ranh giới này là điểm khởi đầu để thỏa thuận. Một BA có thể kiêm kiểm thử, chủ sản phẩm hoặc điều phối dự án, nhưng cần ghi nhận trách nhiệm được giao thay vì suy quyền hạn chỉ từ chức danh.

## 6. Tình huống: ai tham gia cải tiến phiếu chi?

### 6.1. Dữ kiện và phạm vi phân tích

Doanh nghiệp muốn cải thiện khâu tiếp nhận và chọn cấp duyệt phiếu chi, đồng thời đo thời gian chờ và tỷ lệ sai cấp. Các quy tắc bắt buộc:

- **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
- Số tiền hợp lệ nhưng thiếu chứng từ: **trả lại để bổ sung trước khi chọn cấp duyệt**.
- Số tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng do **trưởng bộ phận** duyệt; từ 20.000.000 đồng do **giám đốc** duyệt.

Những vai trò dưới đây được đề xuất cho tình huống học tập. Tên người và thẩm quyền thực tế phải được xác nhận khi áp dụng vào tổ chức.

### 6.2. Danh sách bên liên quan có mục đích

| Bên liên quan | Cần tham gia để làm rõ điều gì? | Cách tham gia phù hợp |
|---|---|---|
| Người lập phiếu | Cách nhập số tiền, nộp chứng từ và sửa phiếu bị trả lại. | Quan sát thao tác, phỏng vấn, dùng thử. |
| Người kiểm tra chứng từ | Tiêu chí “đủ”, cách ghi nhận và trả lại bổ sung. | Làm rõ quy tắc và kiểm tra ngoại lệ. |
| Trưởng bộ phận | Công việc ở hàng chờ dưới 20 triệu đồng và dữ liệu cần thấy. | Xác nhận luồng và phản hồi khả năng sử dụng. |
| Giám đốc hoặc đại diện được chỉ định | Công việc ở hàng chờ từ 20 triệu đồng và quyền quyết định liên quan. | Xác nhận phần thuộc thẩm quyền. |
| Chủ quy trình phiếu chi | Quy tắc toàn quy trình, cách xử lý bất đồng và chỉ số. | Ra quyết định hoặc trình cấp có thẩm quyền. |
| Nhóm kỹ thuật | Kiểm tra dữ liệu, định tuyến và ghi nhận sự kiện. | Phân tích tính khả thi và triển khai. |
| Kiểm thử và người nghiệm thu | Trường hợp kiểm chứng, kết quả mong đợi và quyền chấp nhận. | Chuẩn bị, thực hiện và đánh giá bằng chứng. |
| Vận hành hoặc nhóm dữ liệu | Cách theo dõi thời gian chờ, sai cấp và dữ liệu thiếu. | Xác nhận nguồn dữ liệu, đối soát và báo cáo. |

BA không thay người kiểm tra chứng từ quyết định một hồ sơ thực tế đã đủ hay chưa, trừ khi được giao thêm trách nhiệm đó. BA cần làm rõ tiêu chí và cơ chế thực hiện để hệ thống hỗ trợ đúng công việc.

### 6.3. Ma trận trách nhiệm minh họa

Ma trận dưới đây ghi theo đầu ra để tránh giao chung chung “tất cả cùng phụ trách”. “Chủ quy trình” trong ví dụ được giả định có thẩm quyền xác nhận nghiệp vụ; nếu thực tế khác, phải cập nhật trước khi sử dụng.

| Đầu ra hoặc quyết định | Người thực hiện chính | Người quyết định hoặc xác nhận cuối | Người cần tham vấn |
|---|---|---|---|
| Bản ghi hiện trạng và câu hỏi còn mở | BA | Chủ quy trình xác nhận nội dung nghiệp vụ thuộc phạm vi | Người gửi, kiểm tra chứng từ, người duyệt |
| Quy tắc tiếp nhận và chọn cấp duyệt | BA tổng hợp và diễn đạt | Chủ quy trình hoặc cấp có thẩm quyền ban hành quy tắc | Hai cấp duyệt, kiểm soát, kỹ thuật |
| Phương án triển khai kiểm tra và định tuyến | Nhóm kỹ thuật | Người chịu trách nhiệm kỹ thuật được chỉ định | BA, vận hành, kiểm thử |
| Tiêu chí chấp nhận nghiệp vụ | BA phối hợp người dùng và kiểm thử | Người có quyền nghiệm thu | Chủ quy trình, kỹ thuật |
| Kết quả kiểm thử | Người kiểm thử được giao | Người chịu trách nhiệm chất lượng theo cơ chế dự án | BA, kỹ thuật, đại diện nghiệp vụ |
| Quyết định nghiệm thu | Người có quyền nghiệm thu đánh giá bằng chứng | Người có quyền nghiệm thu | BA, chủ quy trình, kiểm thử |
| Định nghĩa chỉ số và dữ liệu đo | BA phối hợp nhóm dữ liệu | Chủ quy trình xác nhận ý nghĩa và phạm vi đo | Vận hành, kỹ thuật, người duyệt |
| Hành động cải tiến sau triển khai | Đơn vị sở hữu phần việc tương ứng | Người có quyền quyết định trong phạm vi cải tiến | BA và các bên chịu tác động |

Chủ quy trình và người nghiệm thu có thể là cùng một người trong tổ chức nhỏ. Cần kiểm tra sự phân công thật thay vì sao chép nguyên ma trận này.

## 7. Làm rõ phạm vi công việc bằng điểm vào và điểm ra

Phạm vi nên mô tả được đối tượng, ranh giới quy trình, kết quả cần có và điều kiện chưa giải quyết. Câu “BA làm hệ thống phiếu chi” không đủ để ước lượng hoặc kiểm tra công việc.

### 7.1. Mô tả phạm vi minh họa

| Thành phần | Nội dung đề xuất cho tình huống học tập |
|---|---|
| Mục tiêu | Làm rõ và hỗ trợ cải tiến khâu tiếp nhận, chọn cấp duyệt; đo chờ và sai cấp. |
| Điểm bắt đầu | Phiếu được gửi đến khâu tiếp nhận với số tiền và tình trạng chứng từ. |
| Điểm kết thúc của luồng định tuyến | Phiếu bị từ chối vì dữ liệu không hợp lệ, bị trả lại bổ sung hoặc được đưa vào đúng hàng chờ duyệt. |
| Quan sát bổ sung để đo | Ghi nhận lúc vào hàng chờ, lúc bắt đầu xử lý và các lượt chuyển cấp cần đối chiếu. |
| Đầu ra BA | Hiện trạng, bên liên quan, quy tắc, mô hình, yêu cầu, tiêu chí chấp nhận và định nghĩa chỉ số. |
| Nội dung cần khảo sát thêm | Tiêu chí đủ chứng từ, thẩm quyền xác nhận, khả năng ghi nhận thời điểm và cách xử lý gửi lại. |
| Các đề nghị cần đánh giá riêng | Thay chính sách hạn mức, thay cơ chế chi trả, quy trình ngân sách hoặc tích hợp thêm hệ thống. |

Việc cần quan sát sự kiện bắt đầu xử lý để đo chờ không tự động mở rộng phạm vi thành thiết kế toàn bộ quy trình phê duyệt và thanh toán. BA phải nêu rõ sự kiện nào cần dữ liệu và phần hành vi nào thực sự được thay đổi.

### 7.2. Phân biệt phạm vi giải pháp và phạm vi công việc BA

**Phạm vi giải pháp** mô tả những thay đổi sẽ được cung cấp, chẳng hạn chức năng kiểm tra và định tuyến. **Phạm vi công việc BA** mô tả những phân tích và đầu ra BA cần thực hiện để hỗ trợ thay đổi đó.

Một yêu cầu tích hợp mới có thể mở rộng cả hai phạm vi. Một buổi khảo sát bổ sung để giải quyết mâu thuẫn có thể làm tăng công việc BA mà chưa thay đổi giải pháp. Phân biệt hai loại giúp trao đổi tác động chính xác hơn.

### 7.3. Điểm hoàn thành cần quan sát được

“Xong tài liệu” dễ tạo hiểu nhầm. Có thể dùng điều kiện cụ thể hơn:

- Quy tắc đã có người đủ thẩm quyền xác nhận hoặc có danh sách vấn đề chưa được quyết định.
- Luồng không hợp lệ, thiếu chứng từ và đủ điều kiện được diễn đạt riêng.
- Ca 19.999.999 đồng và đúng 20.000.000 đồng có kết quả mong đợi rõ.
- Tiêu chí chấp nhận cho biết phiếu thiếu chứng từ chưa được chọn cấp duyệt.
- Định nghĩa đo có đơn vị đếm, mốc thời gian, nguồn dữ liệu và giới hạn.

Các điều kiện này cần phù hợp mục đích và mức độ hoàn thiện đang yêu cầu. Bản phân tích ban đầu có thể còn câu hỏi mở; bản sẵn sàng xây dựng cần giải quyết những câu hỏi ảnh hưởng trực tiếp đến triển khai.

## 8. Phối hợp khi có bất đồng hoặc phát sinh phạm vi

Giả sử một người duyệt đề nghị “phiếu 25 triệu đồng cứ chuyển giám đốc trước, chứng từ bổ sung sau” để rút ngắn thời gian. Đề nghị này mâu thuẫn với thứ tự đã giao. BA cần:

1. Ghi nhận mục đích của đề nghị và tình huống cụ thể gây khó.
2. Chỉ rõ quy tắc hiện có: số tiền hợp lệ nhưng thiếu chứng từ phải trả lại trước khi chọn cấp.
3. Phân tích tác động nếu thay đổi: hàng chờ, trách nhiệm kiểm soát, cách đo và ca kiểm thử.
4. Đưa người có quyền quyết định quy tắc vào trao đổi; lưu kết quả và thời điểm hiệu lực nếu có thay đổi được chấp thuận.
5. Cập nhật thông tin liên quan sau quyết định và thông báo cho người chịu tác động.

Trong bài học này, chưa có quyết định thay quy tắc, nên phiếu 25 triệu đồng thiếu chứng từ vẫn bị trả lại bổ sung. Sự im lặng trong một buổi họp không nên được tự diễn giải là đã đồng ý thay chính sách.

Nếu người có quyền quyết định chưa phản hồi, BA có thể tiếp tục những phần độc lập, ghi rõ phần đang bị chặn và thời hạn cần quyết định. Không cần dừng mọi công việc, nhưng cũng không biến giả định quan trọng thành quy tắc chính thức.

## 9. Trách nhiệm giữa các hệ thống cũng cần người sở hữu

Ở tình huống API giao hàng, sự kiện có thể đến sai thứ tự, bị gửi trùng hoặc thất lạc. BA cần phân định không chỉ “hệ thống nào xử lý” mà còn “nhóm nào chịu trách nhiệm xác nhận và vận hành phần đó”.

| Nội dung phải làm rõ | Câu hỏi trách nhiệm |
|---|---|
| Nhận diện dữ liệu | Ai bảo đảm mã vận đơn và mã sự kiện được phát, lưu và truyền đúng? |
| Sự kiện gửi trùng | Bên nào nhận diện bản gửi lại theo mã sự kiện và ngăn tác động trùng? |
| Sự kiện sai thứ tự | Bên nào xác định trạng thái hợp lệ và quy tắc xử lý sự kiện đến muộn? |
| Sự kiện thất lạc | Ai cung cấp nguồn kỳ vọng để đối soát, phát hiện thiếu và thực hiện khôi phục? |
| Theo dõi sự cố | Ai điều phối, ai xử lý từng phần và ai xác nhận dữ liệu sau sửa? |

Mã vận đơn gắn sự kiện với lô hàng; mã sự kiện giúp phân biệt từng sự kiện và nhận diện bản gửi lại của cùng sự kiện. Chỉ đếm thông điệp hoặc chỉ nhìn trạng thái nhận cuối cùng chưa đủ để chứng minh dữ liệu đúng.

BA làm rõ hợp đồng thông tin, kết quả mong đợi, ngoại lệ và trách nhiệm. Nhóm kỹ thuật thiết kế cơ chế cụ thể; nhóm vận hành thực hiện giám sát và xử lý theo phân công. Cần thống nhất cả cách phối hợp khi lỗi nằm ở ranh giới hai hệ thống.

## 10. Trách nhiệm đối với chỉ số sau thay đổi

Có người “làm báo cáo” chưa đủ nếu chưa có người xác nhận báo cáo đo đúng điều cần biết. Với phiếu chi, cần tách các trách nhiệm:

| Phần việc | Trách nhiệm cần có |
|---|---|
| Xác nhận ý nghĩa chỉ số | Chủ quy trình hoặc người sở hữu kết quả nghiệp vụ. |
| Đề xuất định nghĩa và làm rõ ngoại lệ | BA phối hợp người dùng, vận hành và dữ liệu. |
| Ghi nhận sự kiện và lưu dữ liệu | Nhóm xây dựng hoặc vận hành hệ thống được phân công. |
| Tính toán và kiểm tra dữ liệu | Nhóm dữ liệu, vận hành hoặc BA nếu được giao. |
| Quyết định hành động sau đánh giá | Người sở hữu quy trình hoặc phần giải pháp cần thay đổi. |

Ví dụ định nghĩa cần thống nhất:

```text
Thời gian chờ duyệt
= Thời điểm bắt đầu xử lý duyệt − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp ở lần định tuyến đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Phải làm rõ tính theo giờ liên tục hay giờ làm việc và báo cáo phiếu còn chờ. Phiếu chưa hợp lệ hoặc thiếu chứng từ bị chuyển vào hàng chờ là vi phạm điều kiện tiếp nhận, cần theo dõi riêng. Nếu không lưu sự kiện bắt đầu xử lý, phải nêu rõ giới hạn và thống nhất chỉ số thay thế có ý nghĩa phù hợp.

BA không tự kết luận thời gian chờ đã giảm chỉ vì chức năng được nghiệm thu. Cần có dữ liệu trước–sau, cùng định nghĩa đo và phân tích những thay đổi bối cảnh ảnh hưởng đến kết quả.

## 11. Bài thực hành: làm rõ người, quyền và phạm vi

### 11.1. Đề bài

Bạn được giao phân tích cải tiến phiếu chi theo quy tắc mục 6. Trong buổi đầu, nhóm ghi nhận:

- Người lập phiếu muốn biết thiếu chứng từ nào và cách gửi lại.
- Người kiểm tra chứng từ nói chưa có danh mục được mọi bộ phận hiểu giống nhau.
- Một trưởng bộ phận đề nghị tự xác nhận mọi quy tắc để nhóm triển khai nhanh.
- Nhóm kỹ thuật có thể lưu thời điểm vào hàng chờ, nhưng chưa ghi nhận lúc người duyệt bắt đầu xử lý.
- Người tài trợ muốn đưa thêm thay đổi chính sách hạn mức vào cùng đợt.

Có bốn phiếu giả lập để thảo luận:

| Phiếu | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| T01 | -500.000 | Đủ |
| T02 | 15.000.000 | Thiếu |
| T03 | 19.999.999 | Đủ |
| T04 | 20.000.000 | Đủ |

Hãy làm trước khi xem phần tự đối chiếu:

1. Lập danh sách tối thiểu sáu vai trò cần tham gia; với mỗi vai trò, ghi một câu hỏi hoặc quyết định cần họ đóng góp.
2. Phân công người thực hiện, người xác nhận cuối và người tham vấn cho quy tắc chứng từ, quy tắc định tuyến và định nghĩa chỉ số.
3. Viết một đoạn phạm vi từ bốn đến sáu câu, chỉ rõ điểm vào, điểm ra và cách xử lý đề nghị đổi chính sách.
4. Xác định kết quả xử lý bốn phiếu. Ghi rõ phiếu nào chưa được chọn cấp duyệt.
5. Nêu hai điểm chưa đủ căn cứ để cam kết triển khai hoặc đo kết quả và cách giải quyết.

### 11.2. Tự đối chiếu

Danh sách cần có người lập phiếu, người kiểm tra chứng từ, hai cấp duyệt, chủ quy trình hoặc người có thẩm quyền về quy tắc, kỹ thuật và nhóm phụ trách kiểm thử, dữ liệu hoặc vận hành. Có thể gộp vai trò do một người kiêm nhiệm, nhưng không được làm mất trách nhiệm cần giải quyết.

Trưởng bộ phận có thể xác nhận cách làm của mình và góp ý quy tắc; chưa có dữ kiện cho thấy người này được quyền xác nhận mọi chính sách. BA cần kiểm tra thẩm quyền trước khi dùng ý kiến đó làm căn cứ triển khai toàn bộ.

Phạm vi tham khảo: “Phân tích khâu tiếp nhận phiếu chi đến khi trả lại hoặc đưa vào đúng hàng chờ duyệt. Nội dung gồm điều kiện số tiền, chứng từ, cấp duyệt, thông tin phản hồi và dữ liệu phục vụ đo lường. BA phối hợp làm rõ quy tắc, mô hình, tiêu chí chấp nhận và nguồn dữ liệu. Việc quan sát thời điểm bắt đầu xử lý phục vụ đo chờ cần được xác nhận với nhóm kỹ thuật và vận hành. Đề nghị đổi chính sách hạn mức được ghi nhận, đánh giá tác động và trình đúng thẩm quyền trước khi cập nhật phạm vi hoặc quy tắc có hiệu lực.”

| Phiếu | Kết quả đúng |
|---|---|
| T01 | Số tiền không hợp lệ; chưa chọn cấp duyệt. |
| T02 | Trả lại bổ sung chứng từ; chưa chọn cấp duyệt. |
| T03 | Chuyển trưởng bộ phận. |
| T04 | Chuyển giám đốc. |

Hai điểm chưa đủ căn cứ nổi bật là tiêu chí đủ chứng từ và dữ liệu bắt đầu xử lý. Với tiêu chí chứng từ, cần người sở hữu quy tắc phối hợp các bộ phận để xác nhận danh mục hoặc nguyên tắc áp dụng. Với dữ liệu đo, cần đánh giá khả năng bổ sung sự kiện; nếu chưa có, thống nhất cách đo thay thế và công bố giới hạn. Không dùng thời điểm quyết định cuối để gọi là thời điểm bắt đầu xử lý.

Đề nghị thay chính sách hạn mức là một nội dung cần phân tích và ra quyết định riêng. Chưa có quyết định mới nên vẫn áp dụng mốc 20 triệu đồng đã giao.

## 12. Dấu hiệu một sự phân công đủ rõ

Một sự phân công hữu ích cho phép người tham gia trả lời ngay: tôi cần làm gì, tạo kết quả nào, phải tham vấn ai, ai quyết định và khi nào cần chuyển vấn đề lên cấp khác.

Trước khi kết thúc một cuộc trao đổi, BA có thể kiểm tra:

- Quyết định và việc cần làm đã được tách rõ chưa?
- Mỗi việc có một đầu mối theo dõi và người xác nhận phù hợp chưa?
- Các giả định có ảnh hưởng đến triển khai đã được gắn người xử lý chưa?
- Người trực tiếp dùng hoặc vận hành giải pháp đã có cách phản hồi chưa?
- Đề nghị ngoài phạm vi đã có cách đánh giá và quyết định chưa?
- Có người chịu trách nhiệm cho dữ liệu và đánh giá sau thay đổi chưa?

Trong hồ sơ năng lực, có thể lưu một sơ đồ bối cảnh, danh sách bên liên quan, ma trận trách nhiệm, mô tả phạm vi và một ví dụ xử lý bất đồng. Giá trị của các sản phẩm này nằm ở việc làm rõ quyết định và giúp công việc tiến triển có căn cứ, không chỉ ở hình thức trình bày.