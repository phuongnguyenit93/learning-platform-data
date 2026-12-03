# Đảm bảo người thực thi kiểm soát

Một kiểm soát chỉ tạo ra giá trị khi được thực hiện bởi người có đủ năng lực, được giao đúng thẩm quyền, có hướng dẫn rõ ràng và có điều kiện cần thiết để hoàn thành công việc. Một quy trình phê duyệt truy cập có thể được thiết kế tốt nhưng vẫn thất bại nếu người phê duyệt không hiểu yêu cầu, không kiểm tra nhu cầu nghiệp vụ hoặc phê duyệt theo thói quen. Một hoạt động rà soát nhật ký có thể được quy định hằng ngày nhưng không có tác dụng nếu người thực hiện không biết nhận diện dấu hiệu bất thường hoặc không có quyền chuyển cấp.

**Đảm bảo người thực thi kiểm soát** là tập hợp hoạt động nhằm xác nhận rằng cá nhân hoặc nhóm được giao vận hành một kiểm soát có đủ năng lực, thẩm quyền, sự độc lập phù hợp, nguồn lực và hướng dẫn để thực hiện kiểm soát đúng thiết kế, nhất quán và có thể chứng minh. Hoạt động này còn bao gồm giám sát, đánh giá chất lượng, duy trì năng lực khi thay đổi nhân sự và xử lý sai lệch.

Trong governance an toàn thông tin, bảo đảm người thực thi giúp kết nối thiết kế kiểm soát với vận hành thực tế. Tổ chức cần biết ai thực hiện, ai kiểm tra, ai chịu trách nhiệm khi kiểm soát không được thực hiện, và bằng chứng nào chứng minh hoạt động đã hoàn thành có chất lượng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao năng lực và điều kiện của người thực thi ảnh hưởng trực tiếp đến hiệu lực kiểm soát.
- Xác định yêu cầu về vai trò, năng lực, thẩm quyền, đào tạo và nguồn lực cho từng kiểm soát.
- Phân biệt người thực hiện, người rà soát, người phê duyệt và chủ sở hữu kiểm soát.
- Thiết kế cơ chế phân tách nhiệm vụ và quản lý xung đột lợi ích phù hợp.
- Xác định bằng chứng cần lưu để chứng minh người thực thi đã hoàn thành kiểm soát.
- Thiết lập giám sát, đánh giá chất lượng và xử lý trường hợp thực hiện sai hoặc bỏ sót.
- Duy trì năng lực và tính liên tục khi thay đổi nhân sự, vai trò hoặc công nghệ.

## 1. Vì sao phải bảo đảm người thực thi?

Kiểm soát thường bao gồm con người, quy trình và công nghệ. Dù công cụ tự động có thể hỗ trợ, con người vẫn thường phải cấu hình, xem xét ngoại lệ, xử lý cảnh báo, phê duyệt hoặc quyết định chuyển cấp. Nếu người thực thi không đủ năng lực hoặc không có điều kiện làm việc phù hợp, kiểm soát có thể tồn tại trên tài liệu nhưng không đạt mục tiêu.

### Giảm lỗi do thao tác và phán đoán

Người thực hiện cần hiểu mục đích kiểm soát, bước phải làm, tiêu chí đạt và cách xử lý trường hợp bất thường. Nếu chỉ làm theo danh sách thao tác mà không hiểu mục tiêu, họ có thể đánh dấu hoàn thành dù vấn đề chưa được giải quyết.

### Bảo đảm kiểm soát được thực hiện đúng thời điểm

Một số kiểm soát nhạy cảm với thời gian như thu hồi quyền khi nhân viên nghỉ việc, xử lý cảnh báo nghiêm trọng hoặc rà soát thay đổi khẩn cấp. Người thực hiện cần biết thời hạn, kênh nhận yêu cầu và quyền hành động để không tạo khoảng trống kiểm soát.

### Bảo vệ tính độc lập và khách quan

Người tự tạo giao dịch không nên là người duy nhất phê duyệt giao dịch đó nếu kiểm soát yêu cầu phê duyệt độc lập. Bảo đảm người thực thi giúp phát hiện xung đột lợi ích, quyền quá rộng và trường hợp một cá nhân có thể tự tạo, tự duyệt rồi tự xác nhận công việc.

### Tạo bằng chứng đáng tin cậy

Tổ chức cần chứng minh ai đã thực hiện, vào lúc nào, trên đối tượng nào, dựa trên thông tin gì và kết quả ra sao. Bằng chứng phải gắn với hành động thực tế và có thể truy vết.

### Duy trì kiểm soát khi tổ chức thay đổi

Nghỉ phép, nghỉ việc, điều chuyển, thay đổi nhà cung cấp hoặc thay đổi công nghệ có thể làm mất người biết vận hành kiểm soát. Kế hoạch dự phòng và chuyển giao giúp kiểm soát tiếp tục hoạt động mà không phụ thuộc vào một cá nhân duy nhất.

## 2. Người thực thi và các vai trò liên quan

Một kiểm soát có thể có nhiều vai trò. Tổ chức cần phân biệt trách nhiệm để tránh bỏ sót hoặc chồng chéo.

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Chủ sở hữu kiểm soát | Chịu trách nhiệm về mục tiêu, thiết kế, nguồn lực, hiệu lực và cải tiến kiểm soát |
| Người thực thi (control performer) | Thực hiện các bước kiểm soát theo quy trình, thời hạn và tiêu chí đã quy định |
| Người rà soát (reviewer) | Kiểm tra chất lượng, tính đầy đủ và tính hợp lệ của việc thực hiện |
| Người phê duyệt (approver) | Đưa ra quyết định trong phạm vi thẩm quyền, dựa trên thông tin và bằng chứng |
| Quản lý trực tiếp | Bố trí nhân lực, phân công, theo dõi tải công việc và xử lý vấn đề năng lực |
| Chủ sở hữu rủi ro | Xác định rủi ro mà kiểm soát cần xử lý và đánh giá rủi ro còn lại |
| Bộ phận an toàn thông tin/GRC | Đưa ra yêu cầu chuyên môn, hướng dẫn, giám sát và tổng hợp tình trạng kiểm soát |
| Kiểm toán nội bộ | Đánh giá độc lập thiết kế, vận hành và bằng chứng trong phạm vi kiểm toán |

Một người có thể đảm nhiệm nhiều vai trò ở kiểm soát có mức độ rủi ro thấp nếu quy định cho phép. Tuy nhiên, cần tránh để cùng một người tự thực hiện, tự phê duyệt và tự xác nhận một hoạt động có yêu cầu độc lập. Chủ sở hữu kiểm soát vẫn chịu trách nhiệm cuối cùng về việc kiểm soát có đạt mục tiêu hay không, kể cả khi hoạt động được giao cho nhân viên hoặc nhà cung cấp.

### Người thực thi không đồng nghĩa với chủ sở hữu kiểm soát

Người thực thi làm các bước vận hành cụ thể. Chủ sở hữu kiểm soát chịu trách nhiệm rộng hơn về thiết kế, phân công, nguồn lực, giám sát và xử lý thiếu sót. Một nhân viên có thể thực hiện rà soát quyền hằng tháng, trong khi trưởng bộ phận hoặc chủ sở hữu kiểm soát chịu trách nhiệm bảo đảm phạm vi rà soát đầy đủ và các quyền không phù hợp được xử lý.

## 3. Xác định yêu cầu đối với người thực thi

Yêu cầu phải bắt nguồn từ mục tiêu và rủi ro mà kiểm soát cần xử lý. Không nên chỉ dựa vào chức danh hoặc số năm kinh nghiệm.

### Kiến thức

Người thực thi cần hiểu chính sách, quy trình, hệ thống, dữ liệu và tiêu chí liên quan. Ví dụ, người rà soát quyền truy cập cần hiểu vai trò nghiệp vụ, phân loại tài khoản, quyền đặc biệt và quy trình chấm dứt quyền.

### Kỹ năng

Kỹ năng có thể gồm sử dụng công cụ, phân tích dữ liệu, xác minh danh tính, nhận diện dấu hiệu bất thường, ghi nhận bằng chứng, xử lý ngoại lệ và giao tiếp khi chuyển cấp.

### Kinh nghiệm

Một số kiểm soát yêu cầu kinh nghiệm xử lý tình huống phức tạp, như phân tích sự cố, phê duyệt thay đổi kiến trúc hoặc đánh giá rủi ro nhà cung cấp. Với người mới, có thể cần giám sát trực tiếp hoặc rà soát tăng cường.

### Thẩm quyền

Người thực thi cần có quyền truy cập, quyền phê duyệt hoặc quyền chuyển cấp vừa đủ để hoàn thành nhiệm vụ. Không nên cấp quyền quản trị rộng chỉ vì thuận tiện. Nếu người thực thi chỉ có trách nhiệm phát hiện mà không có quyền báo cáo hoặc yêu cầu xử lý, kiểm soát sẽ thiếu hiệu quả.

### Tính độc lập và liêm chính

Một số hoạt động yêu cầu người thực thi không có lợi ích trực tiếp trong kết quả được kiểm tra. Cần khai báo và xử lý xung đột lợi ích, quan hệ báo cáo hoặc tình huống tự kiểm tra công việc của chính mình.

### Khả năng và thời gian

Người thực thi cần có đủ thời gian, công cụ và sự hỗ trợ để hoàn thành kiểm soát. Phân công quá nhiều nhiệm vụ hoặc đặt thời hạn không thực tế có thể dẫn đến thao tác hình thức, bỏ sót và trì hoãn.

## 4. Ma trận năng lực cho kiểm soát

Ma trận năng lực giúp xác định yêu cầu tối thiểu và đánh giá khoảng trống của người thực thi. Có thể xây dựng theo kiểm soát, vai trò hoặc nhóm công việc.

### Các mức năng lực tham khảo

| Mức | Mô tả |
|---|---|
| 1 — Nhận biết | Hiểu mục đích và thuật ngữ cơ bản; cần hướng dẫn khi thực hiện |
| 2 — Thực hiện có giám sát | Thực hiện được các bước chuẩn theo hướng dẫn; cần người có kinh nghiệm rà soát |
| 3 — Thành thạo | Tự thực hiện công việc thông thường, nhận diện ngoại lệ và lưu bằng chứng phù hợp |
| 4 — Chuyên sâu | Xử lý tình huống phức tạp, hướng dẫn người khác, đánh giá chất lượng và đề xuất cải tiến |

Các mức này là công cụ quản lý nội bộ, không phải chứng chỉ nghề nghiệp. Tổ chức cần mô tả hành vi có thể quan sát để đánh giá nhất quán.

### Ví dụ ma trận năng lực

| Kiểm soát | Người thực thi cần biết | Mức tối thiểu gợi ý | Người rà soát |
|---|---|---:|---|
| Rà soát quyền truy cập | Vai trò nghiệp vụ, quyền đặc biệt, quy trình thu hồi | 3 | Quản lý dữ liệu hoặc chủ sở hữu hệ thống |
| Phê duyệt thay đổi | Phân loại thay đổi, tác động, kiểm thử và phương án quay lui | 3 | Người quản lý thay đổi độc lập |
| Rà soát cảnh báo | Nguồn nhật ký, mức độ nghiêm trọng, dấu hiệu tấn công, chuyển cấp | 2–3 | Trưởng nhóm SOC hoặc người được giao |
| Kiểm thử sao lưu | Phạm vi dữ liệu, tính toàn vẹn, quy trình khôi phục | 3 | Chủ sở hữu dịch vụ/BCM |
| Đánh giá nhà cung cấp | Phạm vi dịch vụ, bằng chứng bảo đảm, điều khoản và phụ thuộc | 3 | Quản lý rủi ro nhà cung cấp |

Mức tối thiểu phải được điều chỉnh theo độ phức tạp và hậu quả nếu kiểm soát thất bại. Một kiểm soát có thể yêu cầu nhiều người với năng lực khác nhau, ví dụ người thu thập dữ liệu và người đánh giá chuyên môn.

### Đánh giá khoảng trống năng lực

So sánh năng lực hiện tại với yêu cầu của vai trò. Khoảng trống có thể được xử lý bằng đào tạo, hướng dẫn tại chỗ, kèm cặp, cấp chứng nhận phù hợp, bổ sung nhân sự hoặc thuê chuyên gia. Nếu chưa thể đáp ứng ngay, cần biện pháp giám sát bổ sung và giới hạn phạm vi nhiệm vụ.

## 5. Đào tạo và xác nhận khả năng thực hiện

Đào tạo cần gắn với nhiệm vụ cụ thể. Hoàn thành một khóa học hoặc ký xác nhận đã đọc quy trình chưa đủ chứng minh một người có thể vận hành kiểm soát.

### Đào tạo trước khi nhận nhiệm vụ

Người thực thi cần được giới thiệu mục tiêu kiểm soát, phạm vi, quy trình, công cụ, thời hạn, tiêu chí đạt, yêu cầu bằng chứng và cơ chế chuyển cấp. Với nhiệm vụ có rủi ro cao, cần thực hành trên tình huống mô phỏng trước khi được giao quyền thực hiện độc lập.

### Hướng dẫn tại chỗ

Người có kinh nghiệm có thể hướng dẫn người mới qua các lần thực hiện có giám sát. Cần xác định số lần hoặc tiêu chí quan sát đủ để xác nhận người mới làm đúng, thay vì chỉ dựa vào việc đã tham gia.

### Kiểm tra năng lực

Có thể sử dụng bài kiểm tra kiến thức, thao tác thực hành, mô phỏng tình huống, quan sát công việc và đánh giá mẫu hồ sơ. Kết quả cần chỉ ra người đó làm được việc gì, cần giám sát ở đâu và khi nào cần đánh giá lại.

### Đào tạo cập nhật

Đào tạo cần được cập nhật khi chính sách, công cụ, kiến trúc, mối đe dọa hoặc quy trình thay đổi. Với kiểm soát nhạy cảm, cần nhắc lại định kỳ và diễn tập khi ít có cơ hội thực hiện trong công việc hằng ngày.

### Hồ sơ năng lực

Hồ sơ có thể gồm vai trò, yêu cầu năng lực, khóa học, kết quả kiểm tra, quan sát thực hành, xác nhận của người hướng dẫn, thời điểm được giao nhiệm vụ và các hạn chế cần giám sát.

## 6. Phân quyền và nguyên tắc đặc quyền tối thiểu

Người thực thi cần đủ quyền để làm nhiệm vụ nhưng không nên có quyền rộng hơn nhu cầu.

### Quyền theo nhiệm vụ

Quyền truy cập nên gắn với vai trò, hệ thống, dữ liệu và thời hạn. Ví dụ, người rà soát nhật ký cần quyền đọc dữ liệu liên quan, không nhất thiết cần quyền sửa cấu hình hoặc xóa nhật ký.

### Quyền phê duyệt

Ngưỡng phê duyệt cần được quy định rõ. Người thực thi có thể đề xuất hoặc kiểm tra nhưng chỉ người được ủy quyền mới có thể phê duyệt chấp nhận rủi ro, thay đổi quan trọng hoặc ngoại lệ.

### Quyền khẩn cấp

Quyền truy cập khẩn cấp cần được cấp theo quy trình riêng, có lý do, thời hạn, giám sát và rà soát sau khi sử dụng. Không nên để quyền khẩn cấp trở thành quyền thường trực.

### Rà soát và thu hồi quyền

Quyền của người thực thi cần được rà soát khi thay đổi nhiệm vụ, chuyển bộ phận, nghỉ phép dài hạn hoặc nghỉ việc. Quyền không còn cần thiết phải được thu hồi kịp thời. Người quản lý cần thông báo thay đổi nhân sự cho chủ sở hữu hệ thống và bộ phận quản lý danh tính.

### Xung đột giữa quyền và trách nhiệm

Nếu người thực hiện có thể tự thay đổi dữ liệu mà họ phải kiểm tra, hoặc có thể vô hiệu hóa công cụ giám sát, cần thiết kế phân tách quyền, ghi nhật ký và rà soát độc lập. Mọi ngoại lệ phải có căn cứ và kiểm soát bù đắp.

## 7. Phân tách nhiệm vụ và quản lý xung đột lợi ích

Phân tách nhiệm vụ (segregation of duties — SoD) là việc chia các bước nhạy cảm giữa những người hoặc vai trò khác nhau để giảm nguy cơ sai sót, gian lận hoặc che giấu hành vi.

### Các cặp nhiệm vụ thường cần phân tách

- Người yêu cầu quyền và người phê duyệt quyền.
- Người tạo thay đổi và người phê duyệt thay đổi.
- Người triển khai thay đổi và người xác minh kết quả.
- Người vận hành sao lưu và người quản lý độc lập bản sao lưu.
- Người thực hiện kiểm soát và người rà soát chất lượng.
- Người lập hồ sơ thanh toán và người phê duyệt thanh toán.

### Khi tổ chức nhỏ không thể phân tách hoàn toàn

Có thể sử dụng kiểm soát bù đắp như phê duyệt cấp trên, rà soát sau giao dịch, ghi nhật ký không thể sửa đổi, cảnh báo độc lập hoặc kiểm tra mẫu bởi người không tham gia thực hiện. Cần đánh giá xem kiểm soát bù đắp có đủ kịp thời và độc lập hay không.

### Quản lý xung đột lợi ích

Người thực thi cần khai báo khi có lợi ích cá nhân hoặc quan hệ có thể ảnh hưởng đến tính khách quan. Chủ sở hữu kiểm soát hoặc quản lý có trách nhiệm đánh giá, phân công người thay thế hoặc thiết lập rà soát độc lập. Việc khai báo cần được lưu và xử lý theo chính sách nội bộ.

## 8. Quy trình phân công và ủy quyền người thực thi

Một quy trình có thể thực hiện qua tám bước:

1. Xác định mục tiêu, rủi ro và yêu cầu của kiểm soát.
2. Phân rã hoạt động thành các nhiệm vụ và điểm quyết định.
3. Xác định năng lực, thẩm quyền, tính độc lập và nguồn lực cần có.
4. Chọn người thực thi và người rà soát phù hợp.
5. Xác nhận đào tạo, quyền truy cập và điều kiện làm việc.
6. Giao nhiệm vụ, thời hạn, tiêu chí hoàn thành và yêu cầu bằng chứng.
7. Theo dõi các lần thực hiện đầu tiên và rà soát chất lượng.
8. Đánh giá lại khi thay đổi nhân sự, nhiệm vụ hoặc kiểm soát.

### Luồng phân công

Xác định yêu cầu kiểm soát → xác định năng lực và thẩm quyền → chọn người thực thi và người rà soát → đào tạo và cấp quyền phù hợp → giao nhiệm vụ và tiêu chí → thực hiện, lưu bằng chứng → rà soát chất lượng → tiếp tục theo dõi hoặc khắc phục, đào tạo và phân công lại.

## 9. Hướng dẫn thực hiện và tiêu chí hoàn thành

Một hướng dẫn kiểm soát tốt cần đủ cụ thể để người có năng lực phù hợp có thể thực hiện nhất quán.

### Nội dung cần có

- Mục tiêu kiểm soát và rủi ro cần xử lý.
- Vai trò người thực hiện, người rà soát và người phê duyệt.
- Đối tượng và phạm vi áp dụng.
- Tần suất hoặc sự kiện kích hoạt.
- Các bước thực hiện theo trình tự.
- Nguồn dữ liệu và công cụ cần sử dụng.
- Tiêu chí đánh giá và điều kiện đạt.
- Cách xử lý ngoại lệ, sai lệch và trường hợp không đủ dữ liệu.
- Thời hạn hoàn thành và thời điểm chuyển cấp.
- Bằng chứng phải lưu, nơi lưu và thời gian lưu.

### Tránh hướng dẫn mơ hồ

Yêu cầu “kiểm tra quyền truy cập phù hợp” chưa đủ cụ thể. Hướng dẫn cần nêu người thực hiện phải so sánh quyền với vai trò nghiệp vụ, xác minh tài khoản đặc quyền, kiểm tra tài khoản không hoạt động, ghi nhận quyền không phù hợp và gửi yêu cầu thu hồi đến người có thẩm quyền trong thời hạn xác định.

### Tiêu chí hoàn thành

Không nên chỉ dùng trạng thái “Done”. Cần nêu điều kiện để được coi là hoàn thành, chẳng hạn toàn bộ đối tượng trong phạm vi đã được kiểm tra, ngoại lệ được ghi nhận, kết quả được rà soát và bằng chứng đã lưu đúng nơi.

## 10. Bằng chứng chứng minh người thực thi đã làm kiểm soát

Bằng chứng cần cho thấy hành động đã xảy ra và kết quả có thể được xác minh. Bằng chứng tốt không chỉ là một ô đánh dấu hoàn thành.

### Thuộc tính của bằng chứng

- **Có nguồn gốc:** xác định được người tạo, hệ thống tạo và thời điểm.
- **Đầy đủ:** bao phủ đối tượng và bước kiểm soát cần thiết.
- **Chính xác:** phản ánh đúng hoạt động và kết quả.
- **Có thể truy vết:** liên kết với yêu cầu, tài sản, rủi ro hoặc kỳ thực hiện.
- **Được bảo vệ:** hạn chế sửa đổi trái phép và có lịch sử thay đổi.
- **Được lưu đúng nơi:** người có trách nhiệm có thể truy cập khi cần.

### Ví dụ bằng chứng

| Kiểm soát | Bằng chứng phù hợp |
|---|---|
| Rà soát quyền | Danh sách tài khoản trong phạm vi, kết quả đối chiếu vai trò, ngoại lệ, yêu cầu thu hồi và xác nhận rà soát |
| Phê duyệt thay đổi | Yêu cầu thay đổi, đánh giá tác động, phê duyệt, kết quả kiểm thử và nhật ký triển khai |
| Rà soát cảnh báo | Danh sách cảnh báo, kết quả phân loại, ghi chú điều tra, quyết định chuyển cấp và mã sự cố |
| Kiểm thử sao lưu | Phạm vi bản sao lưu, nhật ký khôi phục, kết quả kiểm tra toàn vẹn, thời gian phục hồi và người xác nhận |
| Đánh giá nhà cung cấp | Bộ câu hỏi, tài liệu bảo đảm, phát hiện, quyết định xử lý và phê duyệt |

### Chữ ký và xác nhận

Chữ ký điện tử, xác nhận trên hệ thống hoặc phê duyệt trong quy trình có thể là bằng chứng nếu định danh người thực hiện, thời điểm và nội dung được bảo vệ. Một email “đã kiểm tra” không đủ nếu không cho biết đã kiểm tra đối tượng nào, theo tiêu chí nào và phát hiện gì.

### Bảo vệ bằng chứng

Hồ sơ có thể chứa dữ liệu cá nhân, thông tin quyền truy cập hoặc chi tiết cấu hình. Cần áp dụng quyền truy cập phù hợp, thời gian lưu giữ và cơ chế bảo vệ tính toàn vẹn. Không nên lưu bản sao nhạy cảm ở nơi không được phê duyệt.

## 11. Giám sát chất lượng thực thi

Chủ sở hữu kiểm soát cần đánh giá cả việc hoàn thành và chất lượng thực hiện.

### Rà soát toàn bộ hoặc theo mẫu

Với kiểm soát có rủi ro cao, có thể cần rà soát toàn bộ kết quả hoặc sử dụng cơ chế kiểm tra tự động. Với số lượng lớn và rủi ro thấp hơn, có thể kiểm tra mẫu theo phương pháp được xác định. Cần ghi rõ cách chọn mẫu và giới hạn kết luận.

### Quan sát thực tế

Quản lý hoặc người rà soát có thể quan sát người thực thi làm việc để xác nhận họ hiểu quy trình và xử lý đúng tình huống. Quan sát cần tập trung vào tiêu chí và bằng chứng, không chỉ tốc độ thao tác.

### Kiểm tra tính nhất quán

So sánh kết quả giữa các người thực thi hoặc các kỳ khác nhau để phát hiện cách diễn giải không đồng nhất, tỷ lệ ngoại lệ bất thường hoặc xu hướng đánh dấu hoàn thành quá nhanh.

### Phản hồi và cải tiến

Khi phát hiện sai lệch, cần xác định nguyên nhân: thiếu kiến thức, hướng dẫn mơ hồ, công cụ lỗi, tải công việc quá lớn, quyền không phù hợp hay giám sát yếu. Biện pháp cần xử lý đúng nguyên nhân thay vì chỉ yêu cầu người thực thi làm lại.

## 12. Xử lý khi người thực thi không đáp ứng yêu cầu

Khi người thực thi không đủ năng lực, không có quyền hoặc không hoàn thành kiểm soát, tổ chức cần xử lý nhanh để không tạo khoảng trống rủi ro.

### Phát hiện vấn đề

Tín hiệu có thể gồm bỏ lỡ thời hạn, bằng chứng thiếu, tỷ lệ lỗi tăng, kết quả không nhất quán, cảnh báo không được xử lý hoặc phản hồi từ người rà soát.

### Đánh giá ảnh hưởng

Xác định kiểm soát nào bị ảnh hưởng, khoảng thời gian không được thực hiện, tài sản và rủi ro liên quan, các quyết định đã dựa vào kết quả đó và khả năng có sự cố chưa được phát hiện.

### Khắc phục trước mắt

Có thể phân công người đủ năng lực thay thế, thực hiện lại kiểm soát, rà soát hồi tố, thu hồi quyền không phù hợp hoặc áp dụng giám sát bổ sung. Nếu có dấu hiệu sự cố, cần kích hoạt quy trình ứng phó tương ứng.

### Xử lý nguyên nhân

Đào tạo lại, cập nhật hướng dẫn, điều chỉnh tải công việc, cải thiện công cụ, thay đổi phân quyền hoặc phân công lại. Với sai phạm có chủ ý, cần chuyển theo quy trình nhân sự và kỷ luật phù hợp.

### Xác minh và đóng hành động

Người rà soát cần xác nhận biện pháp khắc phục đã có hiệu lực và kiểm soát hoạt động trở lại. Lưu hồ sơ nguyên nhân, ảnh hưởng, hành động, người chịu trách nhiệm và bằng chứng xác minh.

## 13. Duy trì tính liên tục khi thay đổi nhân sự

Kiểm soát không nên phụ thuộc hoàn toàn vào trí nhớ hoặc sự hiện diện của một cá nhân.

### Người thay thế

Với nhiệm vụ trọng yếu, cần chỉ định người thay thế đã được đào tạo và cấp quyền phù hợp. Không nên chỉ định người thay thế trên danh sách mà chưa xác nhận họ có thể thực hiện.

### Tài liệu hóa tri thức

Hướng dẫn, danh sách liên hệ, tiêu chí quyết định, quy trình xử lý ngoại lệ và cách truy cập bằng chứng cần được lưu tại nơi quản lý. Thông tin phải được cập nhật khi hệ thống hoặc quy trình thay đổi.

### Chuyển giao nhiệm vụ

Khi điều chuyển hoặc nghỉ việc, cần bàn giao trạng thái công việc, các ngoại lệ mở, lịch rà soát, quyền truy cập, bằng chứng và các quyết định đang chờ. Chủ sở hữu kiểm soát cần xác nhận việc chuyển giao.

### Thu hồi và cấp lại quyền

Quyền của người rời nhiệm vụ cần được thu hồi; người thay thế được cấp đúng quyền theo vai trò mới. Cần kiểm tra quyền cũ không còn tồn tại sau chuyển giao.

### Năng lực dự phòng

Với kiểm soát trọng yếu, tổ chức có thể đào tạo chéo nhiều người hoặc duy trì nhà cung cấp dự phòng. Cần kiểm thử khả năng thay thế trong thời gian nghỉ phép, khủng hoảng hoặc sự cố đồng thời.

## 14. Đo lường hiệu quả bảo đảm người thực thi

Chỉ số nên phản ánh năng lực, tính kịp thời, chất lượng và khả năng duy trì kiểm soát.

| Chỉ số | Ý nghĩa | Lưu ý diễn giải |
|---|---|---|
| Tỷ lệ người thực thi đáp ứng yêu cầu năng lực | Mức độ phù hợp giữa năng lực và nhiệm vụ | Cần xác định tiêu chí năng lực thực tế |
| Tỷ lệ hoàn thành đào tạo bắt buộc | Mức độ hoàn tất yêu cầu đào tạo | Hoàn thành khóa học chưa chứng minh năng lực thực hành |
| Tỷ lệ kiểm soát được thực hiện đúng hạn | Tính kịp thời của vận hành | Cần phân tích lý do chậm và mức độ rủi ro |
| Tỷ lệ hồ sơ đạt khi rà soát | Chất lượng thực hiện và bằng chứng | Cần phân biệt lỗi nhỏ với lỗi làm mất hiệu lực |
| Số sai lệch do lỗi thực thi | Tần suất vấn đề trong vận hành | Phân loại nguyên nhân để có hành động phù hợp |
| Thời gian xử lý sai lệch | Tốc độ khôi phục hiệu lực kiểm soát | Xem xét mức độ nghiêm trọng và tồn đọng |
| Tỷ lệ nhiệm vụ trọng yếu có người thay thế đủ năng lực | Khả năng liên tục | Cần kiểm thử người thay thế |
| Số quyền truy cập không còn phù hợp | Hiệu quả quản lý quyền người thực thi | Theo dõi thời gian thu hồi |
| Tỷ lệ hành động cải thiện được xác minh | Hiệu quả xử lý nguyên nhân | Không chỉ tính số hành động đã đóng |

Không nên dùng tỷ lệ đào tạo hoặc tỷ lệ hoàn thành làm chỉ số duy nhất. Tổ chức cần kết hợp quan sát, kiểm tra mẫu, chất lượng bằng chứng và kết quả kiểm soát.

## 15. Ví dụ: bảo đảm người thực thi trong rà soát quyền truy cập

Một doanh nghiệp có hệ thống quản lý khách hàng chứa dữ liệu cá nhân và thông tin giao dịch. Chính sách yêu cầu rà soát quyền truy cập định kỳ để bảo đảm mỗi người chỉ giữ quyền phù hợp với nhiệm vụ.

### Xác định yêu cầu

Người thực thi phải hiểu cấu trúc vai trò, quyền thường và quyền đặc biệt, tình trạng nhân sự, tài khoản dịch vụ và quy trình thu hồi. Người rà soát cần đủ độc lập với người quản lý quyền và có khả năng đánh giá nhu cầu nghiệp vụ.

### Phân công

Chủ sở hữu hệ thống giao quản lý đơn vị xác nhận quyền của nhân viên trong nhóm. Quản trị hệ thống cung cấp danh sách tài khoản và quyền hiện tại. Một người rà soát độc lập kiểm tra các quyền đặc biệt, tài khoản không hoạt động và ngoại lệ.

### Đào tạo và cấp quyền

Người thực thi được hướng dẫn cách đối chiếu vai trò, cách nhận diện quyền vượt mức, cách ghi lý do giữ quyền và cách chuyển cấp khi không xác định được chủ sở hữu. Họ chỉ được truy cập dữ liệu cần thiết để thực hiện rà soát.

### Thực hiện và lưu bằng chứng

Người thực thi đối chiếu danh sách tài khoản với hồ sơ nhân sự và vai trò nghiệp vụ. Các quyền không phù hợp được ghi thành yêu cầu thu hồi. Hồ sơ lưu danh sách trong phạm vi, kết quả, ngoại lệ, xác nhận của quản lý và trạng thái xử lý.

### Rà soát chất lượng

Người rà soát kiểm tra tính đầy đủ của danh sách, mẫu quyền đặc biệt, bằng chứng xác nhận và các yêu cầu thu hồi. Nếu phát hiện một nhóm tài khoản bị bỏ sót, phải đánh giá lại toàn bộ phạm vi liên quan và xác định nguyên nhân.

### Kết quả

Kiểm soát chỉ được coi là hoàn thành khi phạm vi đã được xác nhận, ngoại lệ được ghi nhận, yêu cầu thu hồi được giao và bằng chứng được lưu. Việc gửi email nhắc quản lý hoặc đánh dấu bảng tính là hoàn tất chưa đủ nếu quyền không phù hợp vẫn tồn tại.

## 16. Ví dụ: người thực thi kiểm soát xử lý cảnh báo an toàn thông tin

Một nhóm giám sát an toàn thông tin nhận cảnh báo đăng nhập bất thường từ hệ thống định danh. Người trực ca cần phân loại cảnh báo, xác minh bối cảnh, ghi nhận kết quả và chuyển cấp nếu có dấu hiệu xâm nhập.

Người thực thi cần hiểu mức độ nghiêm trọng, nguồn nhật ký, dấu hiệu truy cập bất thường, quy trình xác minh người dùng và điều kiện kích hoạt ứng phó. Họ cần có quyền xem nhật ký, mở hồ sơ sự cố và liên hệ đúng đầu mối; quyền khóa tài khoản hoặc cô lập thiết bị phải được cấp theo quy trình.

Chất lượng thực hiện được đánh giá qua thời gian tiếp nhận, độ chính xác phân loại, nội dung điều tra, tính đầy đủ của hồ sơ và việc chuyển cấp đúng lúc. Nếu cảnh báo bị bỏ qua do quá tải hoặc quy tắc không rõ, cần điều chỉnh nguồn lực, hướng dẫn và cơ chế phân loại, không chỉ yêu cầu cá nhân làm nhanh hơn.

## 17. Tích hợp bảo đảm người thực thi vào vòng đời kiểm soát

Bảo đảm người thực thi cần được xem xét ở mọi giai đoạn:

| Giai đoạn | Câu hỏi về người thực thi |
|---|---|
| Thiết kế | Ai sẽ vận hành? Có đủ năng lực và nguồn lực không? |
| Phê duyệt | Ai có thẩm quyền và ai cần độc lập? |
| Triển khai | Người thực hiện đã được đào tạo, cấp quyền và có hướng dẫn chưa? |
| Vận hành | Nhiệm vụ có được thực hiện đúng hạn và có bằng chứng không? |
| Giám sát | Ai kiểm tra chất lượng, sai lệch và xu hướng lỗi? |
| Thay đổi | Ai được đào tạo lại khi quy trình hoặc công cụ thay đổi? |
| Chuyển giao | Có người thay thế, bàn giao và thu hồi/cấp lại quyền không? |
| Cải tiến | Khoảng trống năng lực hoặc nguồn lực được xử lý ra sao? |

Khi thiết kế kiểm soát mới, cần ước lượng chi phí nhân lực và năng lực vận hành. Một kiểm soát đòi hỏi rà soát thủ công khối lượng lớn nhưng không có người chịu trách nhiệm có thể không bền vững.

## 18. Hồ sơ cần duy trì

Tổ chức nên duy trì hồ sơ đủ để chứng minh người thực thi được lựa chọn và hỗ trợ phù hợp, đồng thời kiểm soát hoạt động được thực hiện.

Hồ sơ có thể gồm:

- Danh mục kiểm soát và chủ sở hữu.
- Mô tả nhiệm vụ, người thực thi, người rà soát và người phê duyệt.
- Yêu cầu năng lực và ma trận kỹ năng.
- Hồ sơ đào tạo, kiểm tra và xác nhận năng lực.
- Ma trận phân quyền và kết quả rà soát quyền.
- Khai báo xung đột lợi ích và biện pháp xử lý.
- Lịch thực hiện, kết quả và bằng chứng của từng kỳ.
- Hồ sơ kiểm tra chất lượng và các sai lệch.
- Kế hoạch khắc phục, đào tạo lại và xác minh hiệu lực.
- Kế hoạch người thay thế và hồ sơ chuyển giao.

Hồ sơ cần có chủ sở hữu, phiên bản, thời gian lưu giữ và quyền truy cập phù hợp. Dữ liệu về năng lực và hiệu suất của nhân viên cần được bảo vệ theo chính sách nhân sự và quyền riêng tư áp dụng.

## 19. Những sai lầm thường gặp

**Chỉ dựa vào chức danh để xác nhận năng lực.** Chức danh hoặc thâm niên không chứng minh người đó có thể thực hiện đúng kiểm soát cụ thể.

**Coi hoàn thành đào tạo là đủ.** Cần kiểm tra khả năng vận dụng và xử lý tình huống, đặc biệt với kiểm soát trọng yếu.

**Không phân biệt người thực thi và người rà soát.** Khi thiếu phân tách phù hợp, sai sót hoặc hành vi sai trái có thể không được phát hiện.

**Cấp quyền quá rộng để thuận tiện.** Người thực thi cần đúng quyền cho nhiệm vụ, có thời hạn và được rà soát.

**Không tính tải công việc.** Phân công nhiều nhiệm vụ hơn khả năng có thể dẫn đến bỏ sót, chậm trễ và bằng chứng kém chất lượng.

**Chỉ kiểm tra trạng thái hoàn thành.** Một ô đánh dấu hoặc email xác nhận không chứng minh phạm vi và chất lượng kiểm soát.

**Phụ thuộc vào một cá nhân.** Khi người đó vắng mặt hoặc rời tổ chức, kiểm soát có thể ngừng hoạt động.

**Không đánh giá lại sau thay đổi.** Công cụ, chính sách hoặc quy trình thay đổi có thể làm năng lực hiện tại không còn phù hợp.

**Chỉ xử lý lỗi cá nhân mà bỏ qua nguyên nhân hệ thống.** Hướng dẫn khó hiểu, công cụ không phù hợp hoặc thiếu nguồn lực có thể là nguyên nhân chính.

**Không bảo vệ bằng chứng và hồ sơ nhân sự.** Hồ sơ thiếu kiểm soát truy cập có thể làm lộ thông tin nhạy cảm hoặc bị sửa đổi.

## 20. Checklist đánh giá mức độ sẵn sàng của người thực thi

Trước khi giao một kiểm soát, chủ sở hữu có thể kiểm tra:

1. Mục tiêu, phạm vi và tiêu chí hoàn thành của kiểm soát đã rõ chưa?
2. Vai trò người thực thi, người rà soát và người phê duyệt đã được phân định chưa?
3. Người thực thi có kiến thức, kỹ năng và kinh nghiệm phù hợp không?
4. Năng lực đã được xác nhận bằng kiểm tra hoặc thực hành chưa?
5. Người thực thi có đủ thời gian, công cụ và nguồn lực không?
6. Quyền truy cập và thẩm quyền có đúng phạm vi, đúng thời hạn không?
7. Có xung đột lợi ích hoặc nhiệm vụ cần phân tách không?
8. Hướng dẫn có nêu rõ bước làm, tiêu chí, ngoại lệ và chuyển cấp không?
9. Bằng chứng cần lưu và nơi lưu đã được quy định chưa?
10. Có người rà soát độc lập phù hợp không?
11. Có người thay thế và kế hoạch chuyển giao không?
12. Có cơ chế theo dõi sai lệch, đào tạo lại và đánh giá lại không?

Nếu câu trả lời cho một yêu cầu trọng yếu là chưa, cần xử lý khoảng trống hoặc giới hạn nhiệm vụ trước khi giao người đó thực hiện độc lập.

## Tự kiểm tra

**Tình huống:** Một công ty giao cho nhân viên vận hành hệ thống tự rà soát và phê duyệt các thay đổi cấu hình do chính họ thực hiện. Nhân viên đã tham gia khóa đào tạo quy trình thay đổi nhưng chưa được kiểm tra thực hành. Do thiếu nhân lực, họ đồng thời có quyền quản trị toàn bộ môi trường sản xuất và lưu bằng chứng bằng ảnh chụp màn hình trong thư mục cá nhân. Khi kiểm toán, một số thay đổi không có phê duyệt trước, ảnh chụp thiếu thời điểm và không thể xác định ai đã xác nhận kết quả.

Hãy xác định:

- Những thiếu sót nào liên quan đến năng lực và xác nhận năng lực?
- Rủi ro nào phát sinh từ việc một người thực hiện, phê duyệt và tự rà soát?
- Quyền truy cập và nguồn lực cần điều chỉnh ra sao?
- Bằng chứng nào cần được lưu để truy vết thay đổi?
- Cần xử lý các thay đổi đã thực hiện thiếu phê duyệt như thế nào?
- Cơ chế nào giúp kiểm soát duy trì khi thiếu nhân sự?

**Gợi ý trả lời:** Khóa đào tạo chưa chứng minh khả năng thực hành; cần kiểm tra thao tác và hiểu tiêu chí phê duyệt. Việc một người tạo, phê duyệt và tự rà soát làm mất tính độc lập và tăng khả năng sai sót hoặc che giấu thay đổi. Cần tách người triển khai khỏi người phê duyệt/rà soát; nếu nhân lực hạn chế, áp dụng phê duyệt cấp trên, ghi nhật ký độc lập và kiểm tra sau thay đổi. Quyền quản trị cần giới hạn theo nhiệm vụ và thời hạn; quyền đặc biệt phải được giám sát. Bằng chứng cần gồm yêu cầu thay đổi, lý do, đánh giá tác động, phê duyệt trước, kết quả kiểm thử, nhật ký triển khai, người thực hiện và xác nhận sau thay đổi. Các thay đổi thiếu phê duyệt cần được rà soát hồi tố, đánh giá tác động, xử lý sai lệch và xác định có sự cố hay không. Tổ chức cần đào tạo người thay thế, tài liệu hóa quy trình và phân công dự phòng để duy trì kiểm soát.

## Kết luận

Đảm bảo người thực thi là điều kiện quan trọng để kiểm soát được vận hành đúng thiết kế và tạo ra bằng chứng đáng tin cậy. Tổ chức cần xác định rõ vai trò, năng lực, thẩm quyền, tính độc lập, nguồn lực và tiêu chí hoàn thành; xác nhận năng lực bằng thực hành; quản lý quyền và xung đột lợi ích; giám sát chất lượng; đồng thời duy trì người thay thế và hồ sơ chuyển giao. Khi phát hiện sai lệch, cần đánh giá ảnh hưởng và xử lý cả nguyên nhân cá nhân lẫn nguyên nhân hệ thống. Một kiểm soát chỉ thực sự được bảo đảm khi người thực hiện có thể làm đúng, đúng lúc, trong phạm vi được giao và chứng minh được kết quả.
