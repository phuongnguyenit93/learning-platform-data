# Đề xuất lớp bổ sung ngoài kế hoạch ban đầu

> **Trọng tâm bài học:** Chuyển các tín hiệu thiếu chỗ thành hồ sơ đề xuất lớp bổ sung có bằng chứng, phạm vi và điều kiện triển khai kiểm chứng được. **Nguyên tắc cốt lõi:** Chỉ quyết định theo nhu cầu đã đối chiếu chương trình của từng khóa, chính sách đúng phiên bản và nguồn lực khả thi; phê duyệt lớp không thay thế kiểm tra và cấp chỗ cho từng lần đăng ký.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi khi tổng hợp nhu cầu bổ sung.
- Phân loại nhu cầu xác nhận, đã giải quyết, không khớp lịch và phụ thuộc phúc khảo hoặc công nhận tín chỉ.
- Tính phần thiếu sau phân bổ vào lớp hiện có và sức chứa theo điểm nghẽn nguồn lực.
- Thiết kế hồ sơ phê duyệt có điều kiện, quy tắc phân bổ chỗ và tiêu chí xử lý ngoại lệ.
- Kiểm chứng kết quả triển khai bằng đăng ký hiệu lực, danh sách chờ và đối chiếu nhóm nhu cầu gốc.

## 1. Bài toán nghiệp vụ

Kế hoạch mở lớp được lập trước khi cơ sở đào tạo biết đầy đủ kết quả học tập, số người nhập học thực tế và lựa chọn đăng ký của người học. Khi dữ liệu thay đổi, kế hoạch ban đầu có thể không còn cung cấp đủ cơ hội học tập.

Một lớp bổ sung có thể cần thiết vì:

- Số người đủ điều kiện học cao hơn dự báo.
- Một lớp đã đủ sĩ số nhưng vẫn còn người cần học để theo đúng tiến độ.
- Người học phải học lại, trở lại sau bảo lưu hoặc cần hoàn thành học phần trước khi xét tốt nghiệp.
- Kết quả phúc khảo làm thay đổi điều kiện học học phần tiếp theo.
- Hồ sơ công nhận tín chỉ có kết quả khác với dự kiến.
- Lớp đã công bố bị hủy hoặc thay đổi lịch khiến một nhóm không còn phương án học phù hợp.

Tuy nhiên, **nhiều lượt bấm “có nhu cầu” không đồng nghĩa với cần mở thêm một lớp**. Cần xác định bao nhiêu người thực sự chưa có chỗ học, đủ điều kiện theo chương trình áp dụng và có thể theo học một phương án khả thi.

> Đề xuất lớp bổ sung là yêu cầu thay đổi kế hoạch đào tạo đã có đường cơ sở. Phê duyệt đề xuất không đồng nghĩa với đã công bố lớp, càng không đồng nghĩa với đã cấp chỗ cho từng người học.

Bài này tập trung vào cách phân tích, thẩm định và theo dõi đề xuất bổ sung. Các kỹ thuật BA chung như tổ chức phỏng vấn hoặc viết yêu cầu không được trình bày lại.

## 2. Phân biệt các đối tượng trước khi đếm nhu cầu

| Đối tượng | Ý nghĩa trong đề xuất bổ sung | Sai lầm cần tránh |
|---|---|---|
| Học phần | Đơn vị học thuật trong chương trình, có mã, phiên bản, số tín chỉ và yêu cầu liên quan | Gộp mọi phiên bản chỉ vì tên giống nhau |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ, có mã lớp, lịch, giảng viên, sức chứa và trạng thái | Dùng mã học phần thay cho mã lớp khi hỏi người học đang có chỗ hay chưa |
| Kỳ học | Phạm vi thời gian để mở lớp, đăng ký và tổ chức đào tạo | Cộng nhu cầu kỳ tới vào nhu cầu phải giải quyết ngay kỳ này |
| Lần đăng ký | Một lần người học đăng ký vào lớp, với trạng thái và lịch sử riêng | Đếm cả lần đã hủy, lần bị từ chối và lần đang có hiệu lực thành ba người |
| Lần thi | Một lần dự thi hoặc đánh giá theo quy định áp dụng | Coi người cần thi lại là người chắc chắn phải học lại cả học phần |
| Chương trình áp dụng cho khóa | Căn cứ xác định yêu cầu hoàn thành, điều kiện học và quan hệ tương đương | Áp chương trình mới nhất cho mọi khóa |
| Đề xuất bổ sung | Hồ sơ xin thay đổi kế hoạch, có phạm vi, bằng chứng và phương án | Coi hồ sơ được duyệt là một bản ghi đăng ký tập thể |

Một sinh viên có thể đã hủy đăng ký lớp A, đang chờ lớp B và từng thi học phần này hai lần. Đó vẫn có thể chỉ là **một nhu cầu học trong kỳ đang xét**, không phải bốn nhu cầu.

Ngược lại, nếu học phần yêu cầu cả thành phần lý thuyết và thực hành, nhu cầu chỉ được giải quyết khi người học có một tổ hợp đáp ứng đủ thành phần bắt buộc. Có chỗ lý thuyết nhưng không có chỗ thực hành chưa phải một phương án hoàn chỉnh.

## 3. Đặt phạm vi và căn cứ chính sách

### 3.1. Chốt phạm vi cho mỗi đề xuất

Hồ sơ phải trả lời ít nhất:

1. Cơ sở đào tạo và đơn vị chịu trách nhiệm là ai?
2. Đề xuất cho kỳ học, học phần và phiên bản nào?
3. Phục vụ nhóm khóa hoặc chương trình nào?
4. Lớp cần bắt đầu vào đợt nào để còn đủ thời gian tổ chức đào tạo?
5. Đang thiếu chỗ do tổng sức chứa hay do lịch học, cơ sở học, thành phần thực hành?
6. Đề xuất là thêm lớp, tăng sức chứa lớp hiện có, hay thay đổi phương án tổ chức?
7. Kế hoạch ban đầu được duyệt ở phiên bản nào, phần nào cần thay đổi?

Không gộp tùy tiện nhu cầu ở hai cơ sở cách xa nhau nếu người học không thể di chuyển theo lịch. Không lấy một lớp dự kiến mở vào kỳ sau để ghi nhận rằng nhu cầu kỳ này đã được giải quyết.

### 3.2. Gắn từng quy tắc với đúng phiên bản

Một bộ căn cứ tối thiểu gồm:

- Chương trình áp dụng cho từng khóa và quyết định chuyển đổi nếu có.
- Danh mục học phần, phiên bản học phần và ánh xạ tương đương.
- Quy định đăng ký, điều kiện tiên quyết, học lại, học cải thiện.
- Quy định công nhận tín chỉ và thời điểm kết quả có hiệu lực.
- Quy định phúc khảo và ảnh hưởng của kết quả phúc khảo đến học vụ.
- Quy định về sĩ số, nguồn lực, học phí và thẩm quyền phê duyệt.

Với mỗi căn cứ, lưu mã chính sách, phiên bản, ngày hiệu lực, nhóm áp dụng và điều khoản liên quan. Khi hai văn bản có nội dung khác nhau, cần đơn vị có thẩm quyền xác định cách áp dụng, không để hệ thống tự chọn văn bản mới hơn.

Các ngưỡng trong bài tập bên dưới thuộc một **cơ sở giả định**. Chúng không phải quy định chung cho tất cả trường đại học, cao đẳng hoặc trung tâm đào tạo.

## 4. Thu thập nhu cầu mà không tạo kỳ vọng sai

### 4.1. Phân biệt nguồn tín hiệu

| Nguồn | Cho biết điều gì? | Chưa chứng minh điều gì? |
|---|---|---|
| Khảo sát nguyện vọng | Người học quan tâm đến học phần hoặc khung giờ | Đủ điều kiện, sẽ đăng ký hoặc có thể học mọi lịch |
| Đăng ký bị từ chối do hết chỗ | Có nỗ lực đăng ký vào một lớp cụ thể | Không còn lớp phù hợp khác |
| Danh sách chờ còn hiệu lực | Người học đang chờ một lựa chọn theo cơ chế xác định | Đương nhiên có quyền ưu tiên ở mọi lớp bổ sung |
| Kế hoạch học tập cá nhân | Học phần nằm trong tiến độ mong muốn | Đã hoàn thành tiên quyết hoặc còn thiếu tín chỉ đó |
| Kết quả học tập | Có thể phát sinh học lại hoặc đủ điều kiện học tiếp | Mọi trường hợp không đạt đều phải mở lớp học lại ngay |
| Hồ sơ công nhận tín chỉ, phúc khảo | Có một điều kiện học vụ đang được xem xét | Kết quả cuối cùng sẽ theo hướng làm tăng nhu cầu |

Phiếu khảo sát nên nói rõ: ghi nhận nhu cầu không phải đăng ký, không giữ chỗ và không bảo đảm sẽ mở lớp.

### 4.2. Các trường dữ liệu cần thiết

**Nhận diện nhu cầu:**

- Mã người học trong phạm vi được phép xử lý.
- Kỳ học mục tiêu.
- Học phần, phiên bản và nhóm tương đương được phê duyệt nếu có.
- Khóa, ngành, chương trình đang áp dụng.
- Loại nhu cầu: học lần đầu, học lại, học cải thiện hoặc trường hợp khác có căn cứ.
- Nguồn, thời điểm ghi nhận và trạng thái còn hiệu lực.

**Kiểm chứng khả năng học:**

- Kết quả tiên quyết và ngày dữ liệu được xác nhận.
- Tình trạng đăng ký hiện tại, kể cả các lớp thay thế.
- Kết quả công nhận tín chỉ, hồ sơ đang chờ hoặc phúc khảo liên quan.
- Các khoảng lịch người học có thể học; lịch đã đăng ký cần đối chiếu.
- Điều kiện học vụ khác theo chính sách áp dụng.
- Mức độ khẩn cấp và bằng chứng, ví dụ học phần bắt buộc còn thiếu trước một đợt xét tốt nghiệp.

**Theo dõi xử lý:**

- Đề xuất đang giải quyết nhu cầu này.
- Phương án được đưa ra, phản hồi và thời hạn phản hồi.
- Kết quả đăng ký cuối cùng hoặc lý do chưa có chỗ.
- Lịch sử thay đổi kết luận đủ điều kiện.

Chỉ thu thập dữ liệu cần thiết. Người học khác không cần nhìn thấy toàn bộ bảng điểm, hoàn cảnh cá nhân hoặc hồ sơ phúc khảo của nhau. Báo cáo phê duyệt có thể dùng số liệu tổng hợp, còn danh sách đối chiếu chi tiết phải được phân quyền.

## 5. Chuyển lượt yêu cầu thành nhu cầu có thể hành động

### 5.1. Dùng trạng thái nghiệp vụ rõ ràng

Một nhu cầu có thể được phân loại như sau:

- **Đã được giải quyết:** đã có đăng ký hợp lệ vào một phương án đáp ứng yêu cầu.
- **Không còn nhu cầu:** người học rút yêu cầu hoặc tín chỉ đã được công nhận chính thức.
- **Chưa đủ điều kiện:** chưa đạt điều kiện theo căn cứ đang áp dụng.
- **Đang chờ xác minh:** thiếu kết quả chính thức, cần làm rõ chương trình hoặc hồ sơ.
- **Đủ điều kiện nhưng không khớp phương án:** đủ điều kiện học thuật nhưng trùng lịch hoặc không phù hợp cơ sở học.
- **Đủ điều kiện, chưa có chỗ, phù hợp phương án:** có thể dùng để thẩm định quy mô lớp đang đề xuất.

Trạng thái có thể thay đổi. Cần lưu kết luận tại thời điểm chốt thay vì sửa đè và làm mất căn cứ của quyết định trước đó.

### 5.2. Loại trùng đúng mức

Khóa đối chiếu thường cần người học, kỳ học và yêu cầu học thuật cần đáp ứng. Chỉ gộp các phiên bản học phần khi đã có ánh xạ tương đương hợp lệ cho chương trình của người học.

Ví dụ:

- Hai yêu cầu gửi qua biểu mẫu và email cho cùng học phần, cùng kỳ: một nhu cầu, hai nguồn chứng cứ.
- Một lần đăng ký đã hủy và một yêu cầu đang chờ: không cộng số lần thao tác.
- Hai học phần tự chọn thay thế nhau trong cùng một nhóm lựa chọn: không mặc định cần chỗ ở cả hai.
- Hai học phần bắt buộc độc lập: không gộp chỉ vì tên gần giống nhau.

Nếu hai khoa cùng lập đề xuất cho một nhóm người học, mỗi nhu cầu phải có quan hệ theo dõi với cả hai hồ sơ để tránh cùng được coi là căn cứ mở hai lớp.

### 5.3. Kiểm tra theo chương trình áp dụng

Với từng người học, cần đi từ câu hỏi “còn cần học gì?” đến “có thể đăng ký phương án nào?”:

1. Xác định đúng chương trình áp dụng cho khóa.
2. Kiểm tra học phần còn thiếu hay đã được hoàn thành hoặc công nhận.
3. Kiểm tra phiên bản và tương đương của học phần dự kiến mở.
4. Kiểm tra điều kiện tiên quyết, học trước, song hành nếu chính sách có phân biệt.
5. Kiểm tra học lại hoặc học cải thiện có được phép trong trường hợp này không.
6. Đối chiếu lịch của toàn bộ thành phần bắt buộc trong các tuần liên quan.
7. Xác nhận chưa có đăng ký hợp lệ khác đã giải quyết cùng yêu cầu.

Không dùng số tín chỉ tích lũy tổng cộng để thay thế kiểm tra tiên quyết cụ thể.

Một điểm số đang phúc khảo không nên bị xem như đã tăng hoặc giảm. Nếu kết quả chưa có hiệu lực, nhu cầu phụ thuộc kết quả đó thuộc nhóm chờ xác minh, trừ khi có chính sách rõ ràng cho phép xử lý có điều kiện.

## 6. Tính phần thiếu sau khi xét phương án hiện có

### 6.1. Không dùng một con số sĩ số trống tổng cộng

Giả sử hai lớp còn tổng cộng 12 chỗ. Chỉ 4 người trong nhóm nhu cầu có thể học các lịch đó. Khi ấy không thể khẳng định 12 nhu cầu đã được giải quyết.

Một chỗ chỉ hữu ích nếu đồng thời:

- Đúng học phần hoặc được chấp nhận tương đương.
- Đúng kỳ và phạm vi tổ chức.
- Phù hợp điều kiện của người học.
- Không gây xung đột lịch theo quy tắc áp dụng.
- Có đủ thành phần bắt buộc.
- Có thể được phân bổ theo chính sách đăng ký.

Cần kiểm tra ở mức cặp **người học – phương án học**, không chỉ so hai tổng số.

### 6.2. Tách số liệu xác nhận và số liệu dự báo

Có thể dùng cách trình bày:

```text
Nhu cầu còn thiếu đã xác nhận
= Người đủ điều kiện, chưa có chỗ, phù hợp phương án
- Người đã được bố trí thành công vào phương án hiện có

Nhu cầu phụ thuộc kết quả
= Người có thể phát sinh nhu cầu sau một sự kiện chưa hoàn tất
```

“Đã được bố trí” cần có bằng chứng đăng ký hoặc cơ chế phân bổ có hiệu lực theo chính sách. Chỉ gửi lời mời vào lớp khác chưa đủ để trừ người đó khỏi nhu cầu chắc chắn.

Số người đang chờ phúc khảo hoặc công nhận tín chỉ không được cộng mặc nhiên vào nhu cầu đã xác nhận. Nên lập các kịch bản:

- Cơ sở: chỉ các nhu cầu đã xác nhận.
- Tăng: một phần hoặc toàn bộ nhóm chờ trở nên đủ điều kiện và còn cần học.
- Giảm: người học được công nhận tín chỉ, đổi kế hoạch hoặc không xác nhận lịch.

Đây là các kịch bản thay thế nhau, không phải ba nhóm để cộng dồn.

### 6.3. So sánh phương án trước khi xin thêm lớp

| Phương án | Khi đáng xem xét | Điều kiện phải xác minh |
|---|---|---|
| Bố trí vào lớp hiện có | Còn chỗ phù hợp | Đăng ký thực tế, lịch và thành phần bắt buộc |
| Điều chỉnh sức chứa | Giới hạn hiện tại có thể thay đổi hợp lệ | Phòng, thiết bị, an toàn, chất lượng, tải giảng viên và phê duyệt |
| Điều chỉnh lịch lớp hiện có | Vấn đề chủ yếu là lịch không phù hợp | Tác động đến toàn bộ người đã đăng ký, không chỉ nhóm đề nghị |
| Mở một lớp bổ sung | Thiếu một nhóm chỗ học khả thi | Đủ nhu cầu và nguồn lực cho cả chu kỳ học |
| Mở thêm đợt trong cùng kỳ | Còn đủ quỹ thời gian | Khối lượng học, đánh giá và mốc chốt kết quả |
| Chuyển sang kỳ sau | Không có phương án khả thi trong kỳ | Tác động tiến độ, phương án hỗ trợ và quyết định có thẩm quyền |

Ghép lớp hoặc chuyển hình thức đào tạo không phải cách xử lý mặc định. Nếu ảnh hưởng chương trình, chất lượng hoặc điều kiện cấp tín chỉ, cần căn cứ và thẩm quyền tương ứng.

## 7. Thẩm định khả thi cho lớp bổ sung

### 7.1. Nguồn lực phải đủ cho toàn bộ hoạt động

Không chỉ hỏi “có phòng trống không?”. Cần kiểm tra:

- Giảng viên đủ chuyên môn, khối lượng được phép và khả năng theo hết lịch.
- Phòng học, phòng thực hành, thiết bị và hỗ trợ vận hành.
- Toàn bộ các buổi học, tuần học, kỳ nghỉ và buổi bù dự kiến.
- Khả năng tổ chức thi hoặc đánh giá, chấm điểm và nhập kết quả.
- Các mốc đăng ký, thu học phí, điều chỉnh lớp và chốt kết quả.
- Hệ thống học liệu, tài khoản hoặc bản quyền phục vụ giảng dạy nếu liên quan.

Sức chứa khả thi chịu ràng buộc bởi điểm nghẽn, không lấy giới hạn lớn nhất trong các nguồn lực. Nếu mọi người đều phải học thực hành và chỉ có một ca thực hành đủ thiết bị cho 30 người, phòng lý thuyết 60 chỗ không làm lớp trở thành lớp 60 người.

### 7.2. Khả thi học thuật và khả thi tài chính là hai kiểm tra khác nhau

Hồ sơ cần phân biệt:

- Sức chứa tối đa cho phép.
- Số người tối thiểu để tổ chức theo chính sách của cơ sở.
- Số người thực tế đã đăng ký.
- Chi phí tăng thêm khi mở lớp.
- Cơ chế cấp ngân sách hoặc thu học phí được phép.

Không suy rằng lớp ít người thì tự động thu thêm học phí của từng người. Cũng không suy rằng lớp dưới ngưỡng kinh tế thì bắt buộc bị từ chối nếu chính sách có cơ chế hỗ trợ người sắp hoàn thành chương trình.

Nếu đề xuất có chi phí phát sinh, phải nêu ai chi trả, căn cứ nào, ai được duyệt và khi nào thông tin được công bố cho người học.

## 8. Hồ sơ đề xuất và trách nhiệm ra quyết định

### 8.1. Cấu trúc hồ sơ nên có

| Nhóm thông tin | Nội dung cần thể hiện |
|---|---|
| Nhận diện | Mã đề xuất, đơn vị, người lập, kỳ học, kế hoạch gốc và phiên bản |
| Vấn đề | Thiếu chỗ ở học phần nào, ảnh hưởng nhóm nào, cần giải quyết trước mốc nào |
| Bằng chứng nhu cầu | Số bản ghi thô, người duy nhất, các nhóm bị loại, nhóm chờ và nhu cầu xác nhận |
| Chương trình và chính sách | Phạm vi khóa, phiên bản chương trình, ánh xạ và điều khoản áp dụng |
| Phương án | Giải pháp đã xem xét, phương án chọn và lý do không chọn phương án còn lại |
| Thiết kế lớp | Học phần, thành phần, lịch, địa điểm, giảng viên, sức chứa và ngày dự kiến |
| Tài chính | Chi phí tăng thêm, nguồn chi, cơ chế học phí nếu có và phê duyệt cần thiết |
| Phân bổ chỗ | Nhóm được đăng ký, ưu tiên, danh sách chờ, cách xử lý suất cuối |
| Điều kiện triển khai | Ngưỡng đăng ký, hạn xác nhận nguồn lực, điều kiện phải thẩm định lại |
| Tác động và dự phòng | Tác động tới lớp cũ, người chưa có chỗ, phương án nếu không mở được |
| Quyết định | Người duyệt, điều kiện, thời hạn hiệu lực và phạm vi được phép thay đổi |

### 8.2. Phân định trách nhiệm theo cơ cấu của cơ sở

Thông thường cần các vai trò sau, nhưng tên đơn vị và thẩm quyền phải lấy từ chính cơ sở:

- **Đơn vị đào tạo chuyên môn:** xác nhận nhu cầu học thuật, phiên bản học phần và khả năng giảng dạy.
- **Đơn vị quản lý đào tạo:** đối chiếu chương trình, lịch, kế hoạch kỳ và quy trình đăng ký.
- **Đơn vị quản lý nguồn lực:** xác nhận phòng, thiết bị, nhân sự hỗ trợ.
- **Đơn vị tài chính:** xác nhận phần tài chính thuộc phạm vi trách nhiệm.
- **Người có thẩm quyền:** quyết định trong hạn mức được giao.
- **Bộ phận vận hành học vụ:** công bố, mở đăng ký và theo dõi kết quả sau phê duyệt.

Người tổng hợp danh sách không mặc nhiên được miễn điều kiện tiên quyết. Người có quyền mở đăng ký không mặc nhiên được quyết định học phí khác chính sách.

Một quyết định tốt không chỉ ghi “đồng ý mở lớp” mà phải nêu rõ đang duyệt phương án nào, sức chứa bao nhiêu, nguồn lực nào đã xác nhận và điều kiện nào chưa hoàn tất.

## 9. Vòng đời đề xuất và kiểm soát thay đổi

Có thể tổ chức các trạng thái:

```mermaid
flowchart TD
    A["Nháp"] --> B["Đã gửi"]
    B --> C["Đang thẩm định"]
    C --> D["Cần bổ sung"]
    D --> C
    C --> E["Không phê duyệt"]
    C --> F["Được phê duyệt hoặc phê duyệt có điều kiện"]
    F --> G{"Đã hoàn tất điều kiện triển khai?"}
    G -->|Chưa| H["Hoàn tất điều kiện hoặc trình thẩm định lại"]
    H -->|Hoàn tất đúng phạm vi đã duyệt| G
    H -->|Thay đổi cần duyệt lại| C
    G -->|Rồi| I["Đủ điều kiện triển khai"]
    I --> J["Đã công bố lớp"]
    J --> K["Đã mở đăng ký và kiểm tra từng người"]
    K --> L{"Đạt ngưỡng tổ chức hoặc có ngoại lệ hợp lệ?"}
    L -->|Có| M["Tổ chức lớp và theo dõi nhu cầu còn lại"]
    L -->|Không| N["Xử lý không tổ chức và quyền lợi người học"]
    M --> O["Đối chiếu kết quả và đóng hồ sơ"]
    N --> O
```

Ngoài luồng chính có thể có rút đề xuất, hết hiệu lực hoặc hủy triển khai. Cần phân biệt việc hủy hồ sơ trước khi công bố với việc hủy một lớp đã có người đăng ký.

### Các điểm kiểm soát

1. **Trước thẩm định:** dữ liệu đủ để biết đang giải quyết nhu cầu nào.
2. **Trước phê duyệt:** chương trình, nguồn lực và chính sách đã được đối chiếu.
3. **Trước công bố:** hoàn tất điều kiện phê duyệt và tạo lớp đúng phạm vi.
4. **Trước cấp chỗ:** kiểm tra lại điều kiện từng người ở thời điểm đăng ký.
5. **Sau thời hạn đăng ký:** đối chiếu số thực đăng ký với điều kiện tổ chức.
6. **Khi đóng hồ sơ:** ghi kết quả thực tế và các nhu cầu chưa giải quyết.

Nếu đổi lịch, giảng viên, học phần, sức chứa hoặc học phí sau phê duyệt, cần xác định thay đổi nào được phép xử lý vận hành và thay đổi nào phải thẩm định lại. Không dùng hồ sơ cũ đã duyệt để che một phương án thực tế khác.

Kế hoạch gốc và lịch sử các lần điều chỉnh phải được giữ lại. Người xem cần biết lớp này là bổ sung từ đề xuất nào, không chỉ thấy một dòng mới trong danh sách lớp.

## 10. Phân bổ chỗ, danh sách chờ và tranh suất cuối

### 10.1. Chính sách phân bổ phải được chốt trước khi mở đăng ký

Nếu lớp bổ sung có ít chỗ hơn nhu cầu, phải làm rõ:

- Ai được tham gia đợt đăng ký?
- Có ưu tiên người sắp tốt nghiệp, khóa cũ hoặc người đã chờ trước đó không?
- Điều kiện chứng minh ưu tiên là gì?
- Trong cùng mức ưu tiên, dùng tiêu chí nào để phân định?
- Danh sách chờ cũ có được chuyển sang lớp mới không, theo quy tắc nào?
- Khi được mời nhận chỗ, thời hạn và cơ chế phản hồi ra sao?

Danh sách khảo sát không tự trở thành danh sách trúng chỗ. Thứ tự gửi yêu cầu cũng không tự trở thành thứ tự ưu tiên nếu chính sách chưa quy định.

### 10.2. Suất cuối phải có một kết quả phân bổ nhất quán

Khi chỉ còn một chỗ, hai người cùng đáp ứng điều kiện có thể gửi đăng ký gần như đồng thời. Yêu cầu nghiệp vụ là:

- Chỉ có một đăng ký hiệu lực được nhận chỗ đó.
- Người còn lại nhận kết quả rõ ràng: chờ, hết chỗ hoặc lựa chọn khác theo chính sách.
- Gửi lại cùng yêu cầu không tạo thêm lần chiếm chỗ.
- Chỗ đang giữ tạm phải được phân biệt với chỗ đã đăng ký chính thức.
- Nếu cơ chế giữ tạm tồn tại, hết hạn phải giải phóng theo quy định.

Đây là điều kiện nhất quán cần được kiểm chứng, không phải lý do để công nhận vượt sĩ số sau khi hai người đều đã nhận thông báo thành công.

### 10.3. Danh sách chờ phải được đánh giá lại

Một người được mời từ danh sách chờ có thể vừa đăng ký lớp khác hoặc đã được công nhận tín chỉ. Trước khi cấp chỗ cần kiểm tra lại điều kiện và sự phù hợp.

Nếu chính sách cho phép tự động chuyển từ chờ sang đăng ký, cần xác định phạm vi đồng ý của người học, học phí liên quan và cách thông báo. Nếu chính sách yêu cầu xác nhận, chưa phản hồi không được coi là đã đăng ký.

Đề xuất bổ sung chỉ giải quyết được nhu cầu khi quy trình sau phê duyệt thực sự đưa người học vào phương án học hợp lệ.

## 11. Sản phẩm mẫu: hồ sơ BS-017 từ nhu cầu đến kết quả

### 11.1. Dữ kiện

Toàn bộ cơ sở, mã và ngưỡng dưới đây là giả định phục vụ học tập.

**Cơ sở:** Đại học Minh Hải, cơ sở A.  
**Kỳ học:** HK2 năm học 2026–2027.  
**Đề xuất:** BS-017, bổ sung lớp cho học phần Cấu trúc dữ liệu, mã CTDL-v2, 3 tín chỉ, có lý thuyết và thực hành bắt buộc.

Căn cứ được cung cấp:

- Chương trình CNTT-K2025-v2 yêu cầu CTDL-v2 và phải đạt Nhập môn lập trình trước khi đăng ký.
- Chương trình CNTT-K2024-v1 chấp nhận CTDL-v2 theo ánh xạ tương đương MH-TĐ-2027.1. Trong dữ kiện này, điều kiện tiên quyết liên quan đã được xác nhận giống nhau cho hai nhóm.
- Chính sách MH-ĐKHP-2027.1 áp dụng cho cơ sở A trong kỳ này: một đăng ký hiệu lực cho cùng yêu cầu học phần; không cho phép trùng lịch học bắt buộc; người học lại được đăng ký khi đáp ứng điều kiện.
- Chính sách MH-TC-2027.1: một lớp thông thường cần ít nhất 24 đăng ký hiệu lực để tổ chức; trường hợp dưới ngưỡng phải có quyết định ngoại lệ riêng.
- Kết quả phúc khảo chỉ được dùng sau quyết định chính thức. Công nhận tín chỉ chỉ làm thay đổi yêu cầu học khi quyết định có hiệu lực.
- Nhóm đủ điều kiện trong tình huống không còn vướng mắc học vụ khác. Các kết luận lịch đã đối chiếu toàn bộ buổi học bắt buộc theo phương án đề xuất.

Tại ảnh chụp dữ liệu A, có 68 bản ghi từ khảo sát và danh sách chờ, trong đó 10 bản ghi trùng. Sau loại trùng, 58 người được phân vào các nhóm **không giao nhau**:

| Nhóm tại thời điểm A | Số người | Ghi chú |
|---|---:|---|
| Đã có đăng ký hiệu lực đáp ứng yêu cầu | 8 | Không còn thiếu chỗ |
| Đã được công nhận tín chỉ chính thức | 5 | Không còn cần học |
| Chưa đạt tiên quyết, không có hồ sơ đang chờ | 6 | Chưa đủ điều kiện |
| Đủ điều kiện học thuật nhưng trùng lịch phương án mới | 4 | Không thể dùng làm căn cứ cho lịch đang đề xuất |
| Chờ kết quả chính thức | 7 | 3 chờ công nhận tín chỉ, 4 chờ phúc khảo tiên quyết |
| Đủ điều kiện, chưa có chỗ, phù hợp phương án mới | 28 | 20 học lần đầu, 8 học lại |
| **Tổng người duy nhất** | **58** | Không cộng thêm 10 bản ghi trùng |

Sau đó, đơn vị đào tạo tìm được bốn chỗ phù hợp ở các lớp hiện có. Đến ảnh chụp dữ liệu B, **bốn người thuộc nhóm 28 đã đăng ký thành công**, không còn giữ chỗ cho cùng yêu cầu tại nơi khác.

Nguồn lực cho lớp bổ sung:

| Nguồn lực | Giới hạn đã xác nhận |
|---|---:|
| Phòng lý thuyết | 40 người |
| Một ca thực hành duy nhất, mọi người đều phải tham gia | 30 người |
| Năng lực giảng dạy được phê duyệt cho phương án này | 35 người |

Chưa có ca thực hành hoặc đội ngũ thứ hai được xác nhận. Phương án không làm thay đổi mức học phí theo chính sách hiện hành. Đề xuất ban đầu của đơn vị là “mở hai lớp vì có 68 yêu cầu”.

### 11.2. Các quyết định cần chốt

1. Nhu cầu đã xác nhận cho lớp mới tại thời điểm B là bao nhiêu?
2. Sức chứa tối đa của phương án hiện tại là bao nhiêu? Có đủ căn cứ mở hai lớp không?
3. Bảy người đang chờ cần được thể hiện trong hồ sơ thế nào?
4. Nếu cả bảy người đều trở nên đủ điều kiện và còn cần học, một lớp có giải quyết hết không?
5. Những kiểm tra nào phải làm lại trước khi cấp chỗ?
6. Quyết định phê duyệt nên ghi điều kiện gì để không biến dự báo thành cam kết?

### 11.3. Phân tích phương án

**Bước 1: Làm sạch số lượng.**

- 68 bản ghi trừ 10 bản ghi trùng còn 58 người.
- Các nhóm phân loại cộng lại: 8 + 5 + 6 + 4 + 7 + 28 = 58.
- Nhu cầu đã xác nhận tại A là 28 người, không phải 68 hoặc 58.
- Tại B, bốn người đã được bố trí vào lớp hiện có, nên phần thiếu xác nhận còn **24 người**.

Tám người học lại đã nằm trong nhóm 28. Không cộng thêm tám người lần nữa. Sau khi bố trí bốn chỗ, dữ kiện chưa cho biết bốn người thuộc loại học nào, nên không tự kết luận cơ cấu học lần đầu và học lại của nhóm 24.

**Bước 2: Xác định sức chứa.**

Phương án hiện tại chỉ phục vụ tối đa **30 người**, do ca thực hành là điểm nghẽn:

```text
Sức chứa khả thi = min(40, 30, 35) = 30
```

Có cơ sở đề xuất một lớp với 24 nhu cầu xác nhận và sức chứa tối đa 30. Chưa có căn cứ mở hai lớp: nhu cầu xác nhận chưa yêu cầu hai lớp và nguồn lực lớp thứ hai chưa được chứng minh.

Tuy vậy, 24 người đủ điều kiện chưa phải 24 đăng ký hiệu lực. Điều kiện tối thiểu MH-TC-2027.1 phải được kiểm tra sau đợt đăng ký; nếu không đủ, cần xử lý theo điều kiện phê duyệt hoặc xin ngoại lệ riêng.

**Bước 3: Không cộng chắc bảy hồ sơ đang chờ.**

Bảy người được theo dõi như nhóm phụ thuộc kết quả. Với ba hồ sơ công nhận tín chỉ:

- Nếu được công nhận đủ yêu cầu, nhu cầu học có thể mất đi.
- Nếu không được công nhận, vẫn phải kiểm tra lại đủ điều kiện và lịch trước khi đưa vào nhóm có thể đăng ký.

Bốn hồ sơ phúc khảo cũng chỉ được cập nhật sau kết quả chính thức. Không đặt trước bảy chỗ chỉ vì có hồ sơ đang xử lý.

**Bước 4: Phân tích kịch bản tăng.**

Nếu cả bảy người sau đó đều đủ điều kiện, còn cần học và khớp lịch, phần thiếu có thể tăng từ 24 lên **31 người**. Một lớp 30 chỗ không giải quyết hết; nếu tất cả đều đăng ký thì ít nhất một người chưa có chỗ.

Không tăng sức chứa lên 31 khi ca thực hành chỉ có 30 vị trí. Cần áp dụng quy tắc phân bổ, danh sách chờ và khảo sát thêm phương án khả thi cho phần còn lại.

**Bước 5: Đề xuất quyết định có phạm vi rõ.**

Có thể kiến nghị phê duyệt một lớp BS-017 phục vụ các chương trình đã xác nhận, tối đa 30 người, với lịch và nguồn lực được thẩm định; chỉ triển khai sau khi hoàn tất các điều kiện vận hành. Sau đợt đăng ký, lớp phải có ít nhất 24 đăng ký hiệu lực hoặc có ngoại lệ được duyệt.

Hồ sơ phải nêu bảy trường hợp chưa chắc chắn và cơ chế xử lý nhu cầu vượt 30. Không hứa toàn bộ 68 lượt yêu cầu đều được nhận vào lớp.

### 11.4. Sản phẩm đầu ra: bản đề xuất có điều kiện và tiêu chí chấp nhận

Đây là bản đề xuất mẫu tại thời điểm B, không phải bằng chứng rằng lớp đã được mở. Không tự bổ sung số hiệu quyết định thật hoặc gán thẩm quyền cho một chức danh chưa được cơ sở xác nhận.

| Thành phần hồ sơ BS-017 | Nội dung đầu ra |
|---|---|
| Phạm vi điều chỉnh | Bổ sung một lớp học phần CTDL-v2, 3 tín chỉ, gồm lý thuyết và thực hành bắt buộc; cơ sở A, HK2 năm học 2026–2027. Giữ kế hoạch gốc và liên kết bản điều chỉnh với BS-017. |
| Nhóm áp dụng | CNTT-K2025-v2 và CNTT-K2024-v1 theo MH-TĐ-2027.1; không mở rộng mặc nhiên sang khóa khác. |
| Căn cứ nhu cầu | 68 bản ghi, 58 người duy nhất, 28 người xác nhận tại A; 4 người trong nhóm này đã đăng ký lớp hiện có, còn 24 người tại B. Bảng chi tiết được phân quyền, báo cáo duyệt dùng số tổng hợp. |
| Phương án chọn | Một lớp, tối đa 30 người theo min(40, 30, 35). Không chọn hai lớp vì chưa có nguồn lực thứ hai; bốn chỗ ở lớp cũ chỉ được trừ khi đã đăng ký thành công. |
| Nhóm chưa chắc chắn | Theo dõi riêng 3 hồ sơ công nhận tín chỉ và 4 hồ sơ phúc khảo. Chỉ cập nhật sau kết quả chính thức và kiểm tra lại; kịch bản tăng là 31 người, không phải sức chứa 31. |
| Điều kiện trước công bố | Đơn vị phụ trách xác nhận toàn bộ lịch lý thuyết, thực hành, giảng viên, phòng, đánh giá và thời hạn đăng ký; lưu bản phương án được duyệt. Chưa hoàn tất điều kiện thì chưa chuyển hồ sơ thành lớp được công bố. |
| Điều kiện tổ chức | Theo MH-TC-2027.1, ít nhất 24 đăng ký hiệu lực khi hết hạn hoặc có quyết định ngoại lệ riêng. Học phí giữ theo chính sách hiện hành trong dữ kiện, không tự thu thêm do lớp bổ sung. |
| Phân bổ chỗ | Trước khi mở đăng ký phải chốt và công bố quy tắc ưu tiên, tiêu chí phân định, chuyển danh sách chờ và thời hạn nhận chỗ. Thiếu quy tắc thì chưa đủ điều kiện mở đăng ký, không tự mặc định ai gửi khảo sát trước được ưu tiên. |
| Kiểm soát thay đổi | Thay lịch, sức chứa, học phần hoặc nguồn lực ngoài phạm vi duyệt phải đánh giá tác động và trình lại đúng thẩm quyền; không sửa đè hồ sơ cũ. |
| Dự phòng và kết thúc | Thiếu ngưỡng thì xin ngoại lệ hoặc xử lý không tổ chức theo quyết định có thẩm quyền; bảo toàn lịch sử đăng ký và xử lý tài chính, phương án thay thế. Khi đóng hồ sơ, đối chiếu người đã có chỗ và bàn giao nhu cầu chưa giải quyết. |

**Ba lựa chọn thiết kế cần bảo vệ:**

1. **Giữ ảnh chụp A và B:** quyết định dùng 24 người tại B nhưng kết quả toàn nhóm vẫn phải đối chiếu 28 người tại A. Cách này tránh nhận công hai lần cho bốn chỗ đã giải quyết ở lớp cũ.
2. **Tách phê duyệt với đăng ký:** phê duyệt cho phép triển khai một phương án, không tạo 24 lần đăng ký. Nếu người học đổi lịch hoặc được công nhận tín chỉ trước lúc đăng ký, kết quả cấp chỗ phải theo dữ liệu mới.
3. **Tách giới hạn trên với điều kiện dưới:** 30 là trần nguồn lực, 24 là ngưỡng tổ chức. Thiếu người cần quyết định ngoại lệ; thừa người cần phương án bổ sung hoặc danh sách chờ, không thay đổi trần bằng thao tác hành chính.

Các tiêu chí chấp nhận dưới đây là sản phẩm kiểm chứng nghiệp vụ cho BS-017. Với AC4–AC5, cơ sở phải bổ sung quy tắc phân bổ được duyệt trước khi thử nghiệm thứ tự cụ thể.

| Mã | Given — Dữ kiện | When — Sự kiện | Then — Kết quả phải quan sát được |
|---|---|---|---|
| AC1 | 28 người xác nhận tại A và 4 người đã đăng ký lớp cũ tại B | Chốt nhu cầu của phương án mới | Báo cáo ghi 24 người xác nhận, giữ chứng cứ 4 người đã giải quyết; không xóa dấu vết nhu cầu gốc. |
| AC2 | BS-017 được duyệt có điều kiện nhưng lịch thực hành chưa được xác nhận | Yêu cầu công bố lớp | Chưa công bố; ghi điều kiện còn thiếu và đơn vị phải hoàn tất, không báo người học đã có chỗ. |
| AC3 | Người học có yêu cầu công nhận tín chỉ đang chờ | Lập danh sách đủ điều kiện cho lớp mới | Không tính chắc người đó; khi có quyết định hiệu lực thì đánh giá lại nhu cầu, chương trình, tiên quyết và lịch. |
| AC4 | Lớp có 29 đăng ký hiệu lực, không có chỗ giữ tạm; hai người đủ điều kiện cùng yêu cầu suất cuối | Phân bổ theo quy tắc đã duyệt | Chỉ một người có đăng ký hiệu lực thứ 30; người kia nhận kết quả hết chỗ hoặc chờ, gửi lại cùng yêu cầu không làm tăng sĩ số. |
| AC5 | Có người hủy hợp lệ và người đứng đầu danh sách chờ vừa được công nhận đủ tín chỉ | Xét cấp chỗ trống | Không cấp tự động cho người không còn nhu cầu; cập nhật lý do và xét người tiếp theo theo chính sách, kiểm tra lại trước khi đăng ký. |
| AC6 | Hết hạn chỉ có 22 đăng ký hiệu lực và chưa có ngoại lệ được duyệt | Quyết định tổ chức lớp | Không kết luận đã đạt ngưỡng 24; trình ngoại lệ hoặc thực hiện phương án không tổ chức, kèm xử lý đăng ký và tài chính. |

**Khép kín luồng chính bằng một diễn biến minh họa:** Giả sử sau B các điều kiện vận hành và quy tắc phân bổ đều được hoàn tất, 24 người xác nhận đều đăng ký hợp lệ, không có thay đổi nguồn lực. Hồ sơ đi qua công bố, đăng ký, kiểm tra ngưỡng 24/24 rồi tổ chức lớp; khi đóng hồ sơ ghi 24 người được bố trí ở lớp bổ sung và 4 ở lớp cũ, tổng 28/28 của nhóm gốc A. Bảy hồ sơ phụ thuộc kết quả chưa được tính vào thành tích này; nếu còn chờ phải có đơn vị tiếp nhận và theo dõi riêng. Đây là nhánh minh họa sau B, không thay dữ kiện đầu vào của các nhánh ngoại lệ.

## 12. Ngoại lệ cần kiểm chứng trước khi đóng đề xuất

| Sự kiện | Rủi ro nếu xử lý vội | Cách xử lý nghiệp vụ |
|---|---|---|
| Phúc khảo làm người học đạt tiên quyết | Danh sách cũ tiếp tục từ chối người đã đủ điều kiện | Ghi nhận quyết định, cập nhật điều kiện và cho tham gia theo cửa sổ đăng ký được phép |
| Công nhận tín chỉ sau khi đã đăng ký | Vừa giữ chỗ vừa không còn cần học, có thể phát sinh điều chỉnh học phí | Áp dụng quy trình rút hoặc điều chỉnh tương ứng, không tự xóa lịch sử đăng ký |
| Người cần thi lại gửi yêu cầu học lại | Phóng đại nhu cầu mở lớp | Xác định cần thêm lần thi hay phải đăng ký học lại theo chính sách |
| Một người có tên trong hai danh sách chờ | Hai đề xuất cùng dùng người đó làm căn cứ chắc chắn | Liên kết nhu cầu, hỏi lựa chọn khi cần, cập nhật ngay khi đã có chỗ hợp lệ |
| Giảng viên không còn đáp ứng lịch | Lớp đã duyệt nhưng không thể thực hiện | Thay phương án trong thẩm quyền hoặc đưa trở lại thẩm định |
| Chỉ có 22 đăng ký khi hết hạn trong tình huống trên | Nhầm 24 nhu cầu khảo sát thành 24 đăng ký thực | Kiểm tra điều kiện tối thiểu, xin ngoại lệ nếu có căn cứ hoặc xử lý không tổ chức |
| Đổi lịch sau khi mở đăng ký | Người đã đăng ký trở thành trùng lịch | Đánh giá tác động, thông báo và cung cấp phương án theo quy định |
| Hủy lớp đã có đăng ký | Người học mất tiến độ, còn công nợ hoặc chưa nhận hoàn trả | Xử lý đăng ký, tài chính, danh sách chờ và phương án học thay thế có dấu vết |

Mọi cập nhật sau mốc đăng ký hoặc thay đổi kết quả đã chốt phải theo cơ chế của cơ sở. Không mở một “đường tắt” cho tất cả người học chỉ vì lớp mới là lớp bổ sung.

## 13. Đo kết quả thực tế

Đóng hồ sơ không nên chỉ ghi “đã tạo lớp”. Cần đối chiếu:

- Bao nhiêu người có nhu cầu xác nhận tại thời điểm chốt?
- Bao nhiêu người được bố trí vào lớp cũ?
- Bao nhiêu người đăng ký hiệu lực vào lớp bổ sung?
- Bao nhiêu người không còn cần học hoặc chuyển kế hoạch?
- Bao nhiêu người vẫn chưa có phương án hợp lệ và vì sao?
- Lớp có thực sự bắt đầu, tiếp tục tổ chức hay bị hủy?
- Sai lệch dự báo đến từ loại trùng, điều kiện học vụ, lịch, nguồn lực hay phản hồi của người học?

Có thể theo dõi tỷ lệ đáp ứng của **nhóm gốc tại một thời điểm cố định**:

```text
Tỷ lệ bố trí được chỗ
= Số người trong nhóm gốc có đăng ký hợp lệ đáp ứng nhu cầu
  / Số người trong nhóm gốc cần được giải quyết
```

Với tình huống, nếu cả 24 người còn thiếu tại B đều đăng ký thành công vào lớp mới, thì 28 người xác nhận tại A được giải quyết bằng hai phương án: 4 người vào lớp cũ và 24 người vào lớp bổ sung. Không ghi cả 28 là kết quả riêng của lớp bổ sung.

Các nhu cầu mới phát sinh sau A cần được báo cáo riêng hoặc giải thích rõ khi thay mẫu số. Người được công nhận tín chỉ nên ghi là “không còn nhu cầu”, không biến thành thành tích cấp chỗ của lớp mới.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng 68 lượt khảo sát làm sĩ số lớp cần mở | Đếm nguồn ghi nhận thay vì người và yêu cầu học; đề xuất vượt nhu cầu thực | Loại trùng rồi phân loại theo chương trình, điều kiện, lịch và chỗ đã có. Với BS-017: 68 lượt → 58 người → 28 nhu cầu tại A → 24 tại B. |
| Cộng 8 người học lại thêm vào nhóm 28 | Nhầm thuộc tính phân loại với nhóm người độc lập; cùng người trở thành hai nhu cầu | Gắn loại học vào cùng bản ghi nhu cầu; chỉ đếm một người cho cùng yêu cầu trong kỳ, giữ lịch sử lần đăng ký và lần thi riêng. |
| Dùng chương trình mới nhất để từ chối người khóa cũ | Bỏ qua chương trình khóa và ánh xạ tương đương; loại nhầm người đủ điều kiện | Tra đúng chương trình CNTT-K2024-v1 và MH-TĐ-2027.1 trước khi kết luận về CTDL-v2; thiếu ánh xạ thì chờ xác minh. |
| Mở lớp 40 người vì phòng lý thuyết có 40 chỗ | Bỏ sót thực hành bắt buộc và tải giảng viên; không thể tổ chức đủ hoạt động cho mọi người | Lập bảng toàn bộ nguồn lực; với một ca thực hành duy nhất, trần là min(40, 30, 35) = 30, chỉ đổi sau khi phương án mới được thẩm định. |
| Coi bảy hồ sơ đang xử lý là bảy người chắc chắn sẽ đăng ký | Dự đoán kết quả phúc khảo/công nhận thay cơ quan có thẩm quyền; vừa sai nhu cầu vừa giữ chỗ không có căn cứ | Theo dõi phụ thuộc kết quả riêng; chỉ cập nhật sau quyết định có hiệu lực rồi kiểm tra tiên quyết, nhu cầu và lịch mới nhất. |
| Báo thành công cho cả hai người tranh suất cuối rồi tăng sĩ số để chữa lỗi | Kiểm tra chỗ và ghi nhận đăng ký không tạo một kết quả nhất quán; vượt trần thực hành | Yêu cầu bất biến tối đa 30 đăng ký hiệu lực, gửi lại không nhân bản; kiểm thử AC4 và trả kết quả chờ/hết chỗ rõ ràng cho người không được nhận. |

## Bài thực hành

Mỗi bài là một tình huống độc lập, không cộng dữ kiện giữa các bài hoặc vào BS-017. Các cơ sở, mã, ngưỡng và chính sách dưới đây đều giả định.

### Bài 1. Làm sạch số lượng trước khi đề xuất

Tại Trường An Phú, cơ sở B, HK1 năm học 2027–2028, học phần TK-1 có 52 bản ghi; 8 bản ghi là bản gửi trùng của cùng người, cùng yêu cầu và kỳ học. Sau loại trùng, các nhóm không giao nhau là: 6 người đã có chỗ phù hợp, 4 người được công nhận đủ tín chỉ, 5 người chưa đạt tiên quyết, 3 người trùng lịch, 2 người đang chờ kết quả và phần còn lại đủ điều kiện, chưa có chỗ, phù hợp lịch. Theo AP-ĐK-2027.1, chỉ đăng ký hiệu lực mới được coi là đã bố trí chỗ. Sau đó 3 người trong nhóm cuối đã đăng ký thành công vào lớp hiện có, 2 người khác mới nhận lời mời nhưng chưa đăng ký.

**Đầu ra:** Lập phép đối chiếu từ bản ghi thô đến người duy nhất, nhu cầu xác nhận ban đầu và nhu cầu còn thiếu cuối cùng. Giải thích có trừ hai lời mời hay không và giữ nhóm chờ ở đâu.

### Bài 2. Đối chiếu chương trình và sự kiện học vụ

Trường Bình Minh, cơ sở A, HK2 năm học 2027–2028 dự kiến mở HP-X-v2. Chương trình BM-K2026-v2 dùng trực tiếp HP-X-v2; BM-K2025-v1 dùng HP-X-v1 và chỉ chấp nhận v2 khi có ánh xạ BM-TĐ-2028.1. Chính sách BM-ĐK-2028.1 yêu cầu đạt HP-P, cấm trùng lịch bắt buộc, cho học lại nếu còn yêu cầu học và đủ tiên quyết. Hồ sơ thi lại được giải quyết bằng lần thi, không bắt buộc tạo lần đăng ký học lại. Phúc khảo và công nhận tín chỉ chỉ tác động khi quyết định có hiệu lực. Cả bốn người đều chưa có chỗ cho HP-X trong kỳ.

| Người học | Dữ kiện tại lúc chốt |
|---|---|
| P1 | K2025; có ánh xạ BM-TĐ-2028.1; đã đạt HP-P; cần học lại HP-X; khớp toàn bộ lịch |
| P2 | K2026; chưa đạt HP-P; đang chờ phúc khảo tiên quyết; khớp lịch |
| P3 | K2026; đạt HP-P; vừa có quyết định công nhận đủ HP-X hiệu lực trước lúc chốt |
| P4 | K2026; đã hoàn tất học nhưng còn một lần thi lại theo chính sách, không có nghĩa vụ học lại |

**Đầu ra:** Phân loại bốn trường hợp để thẩm định nhu cầu lớp; nêu số nhu cầu xác nhận và sự kiện phải chờ cho P2. Nếu P2 sau đó đạt tiên quyết nhưng vừa đăng ký lớp khác trùng lịch, có được cộng ngay không?

### Bài 3. Suất cuối và danh sách chờ

Tại Trung tâm Hải Đăng, cơ sở C, kỳ T3-2027, lớp HD-L1 có trần 20, đang có 19 đăng ký hiệu lực và không có chỗ giữ tạm. Chính sách HD-PB-2027.2: người đủ điều kiện được cấp chỗ theo thứ tự yêu cầu đăng ký được hệ thống tiếp nhận; khi hết chỗ được vào danh sách chờ theo thứ tự đó nếu đồng ý; chưa tự động đăng ký từ danh sách chờ. Khi có chỗ trống, phải kiểm tra lại rồi gửi lời mời, chỉ ghi đăng ký sau xác nhận đúng hạn. Yêu cầu gửi lại cùng mã chỉ được một kết quả. U và V đều đủ điều kiện; yêu cầu U được tiếp nhận trước V, cả hai đồng ý chờ nếu hết chỗ. Sau đó U gửi lại cùng mã yêu cầu; tiếp đến một người cũ hủy hợp lệ, nhưng V đã được công nhận đủ tín chỉ trước khi xét lời mời.

**Đầu ra:** Ghi kết quả của U, V, sĩ số sau mỗi sự kiện và quyết định có mời V nhận chỗ không. Viết hai tiêu chí Given–When–Then để kiểm chứng không vượt trần và không cấp chỗ theo dữ liệu cũ.

### Bài 4. Thiết kế đề xuất có điều kiện

Đại học Nam Sơn, cơ sở A, HK1 năm học 2027–2028 có 33 người đủ điều kiện, chưa có chỗ và khớp phương án NS-09. Tất cả đã được đối chiếu đúng chương trình NS-K2026-v1; chính sách NS-ĐK-2027.1 cấm trùng lịch và chỉ cho một đăng ký hiệu lực đáp ứng cùng yêu cầu học phần. Có 8 chỗ phù hợp ở lớp cũ nhưng mới 5 người trong nhóm 33 đăng ký thành công. Một lớp bổ sung có phòng lý thuyết 36 chỗ, một ca thực hành bắt buộc 32 chỗ, tải giảng viên được duyệt 34 người; chưa có nguồn lực lớp thứ hai. Chính sách NS-TC-2027.1 yêu cầu tối thiểu 20 đăng ký hiệu lực hoặc quyết định ngoại lệ riêng, học phí không thay đổi. Có 7 người khác ngoài nhóm 33 đang chờ phúc khảo và chưa được tính chắc. Lịch và nguồn lực trên đã được thẩm định, quy tắc ưu tiên và danh sách chờ chưa được duyệt.

**Đầu ra:** Viết bản đề xuất ngắn gồm nhu cầu còn thiếu, trần sức chứa, số lớp kiến nghị, căn cứ/chính sách, điều kiện trước mở đăng ký và điều kiện tổ chức. Tính nhánh cả bảy người trở nên đủ điều kiện, còn nhu cầu và khớp lịch. Nêu cách xử lý nếu hết hạn chỉ có 18 đăng ký; phân biệt kết quả đối với nhóm gốc với nhóm phát sinh.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Có 52 − 8 = 44 người duy nhất. Nhu cầu xác nhận ban đầu là 44 − 6 − 4 − 5 − 3 − 2 = **24 người**. Sau ba đăng ký thành công, còn **21 người**; hai người mới nhận lời mời vẫn ở trong 21 vì AP-ĐK-2027.1 chưa coi lời mời là chỗ đã phân bổ. Hai người chờ kết quả được báo cáo riêng để cập nhật sau quyết định, không cộng vào 21 hoặc xóa khỏi theo dõi.

**Bài 2.** P1 là **1 nhu cầu xác nhận**: học lại được phép, đủ tiên quyết, có ánh xạ đúng chương trình và khớp lịch. P2 chờ xác minh phúc khảo, chưa được tính chắc; P3 không còn nhu cầu vì công nhận đã có hiệu lực; P4 cần xử lý lần thi lại, không cần một chỗ học lại theo dữ kiện. Nếu P2 đạt sau phúc khảo, vẫn phải kiểm tra lại lịch: đã có lớp khác trùng lịch thì thuộc nhóm không khớp phương án, chưa được cộng vào nhu cầu xác nhận cho lớp này. Không dùng chương trình K2026 để tự thay điều kiện của K2025.

**Bài 3.** U nhận đăng ký hiệu lực thứ 20; V hết chỗ và vào danh sách chờ, sĩ số vẫn **20**. U gửi lại cùng mã thì nhận kết quả cũ, không tạo đăng ký thứ 21. Một người cũ hủy hợp lệ làm sĩ số còn **19**. V đã được công nhận đủ tín chỉ nên không còn nhu cầu; cập nhật kết quả chờ, không gửi lời mời nhận chỗ và không tạo đăng ký cho V. Sĩ số vẫn 19 cho đến khi có người đủ điều kiện khác xác nhận hợp lệ.

- **GWT 1:** Given 19/20 chỗ, U đến trước V theo HD-PB-2027.2; When xử lý hai yêu cầu rồi U gửi lại; Then chỉ U nhận chỗ, V chờ và tổng đăng ký hiệu lực là 20, không sinh thêm bản ghi chiếm chỗ từ yêu cầu lặp.
- **GWT 2:** Given có một chỗ trống và V đứng đầu danh sách nhưng đã được công nhận đủ tín chỉ; When rà soát trước lời mời; Then ghi nhận V không còn nhu cầu, không chuyển thành đăng ký, chỗ còn trống để xét người khác theo chính sách.

**Bài 4.** Nhu cầu còn thiếu xác nhận là **33 − 5 = 28**, không phải 25 vì ba chỗ còn lại mới là khả năng bố trí, chưa có đăng ký thành công. Trần là **min(36, 32, 34) = 32**. Kiến nghị một lớp NS-09 cho NS-K2026-v1, dùng NS-ĐK-2027.1 và NS-TC-2027.1; chưa đủ căn cứ mở hai lớp. Hồ sơ giữ ảnh chụp 33 người, chứng cứ 5 đăng ký lớp cũ, 28 còn thiếu và bảy hồ sơ ngoài nhóm gốc.

Trước mở đăng ký phải duyệt/công bố quy tắc ưu tiên và danh sách chờ, chốt bản lớp được công bố và kiểm tra lại từng người theo chính sách. Khi hết hạn cần ít nhất 20 đăng ký hiệu lực hoặc ngoại lệ hợp lệ. Nhánh tăng có **28 + 7 = 35** nhu cầu, vượt trần 32 ít nhất 3 nếu tất cả cùng đăng ký; cần phân bổ/chờ và tìm phương án khả thi khác, không nới trần hay hứa nhận hết. Nếu chỉ 18 đăng ký thì trình ngoại lệ hoặc xử lý không tổ chức, kèm lịch sử đăng ký, tài chính và phương án thay thế. Khi báo cáo, tách 5 người được bố trí ở lớp cũ, kết quả lớp mới của 28 người gốc và kết quả riêng của nhóm bảy; không ghi tổng sĩ số lớp mới như số người gốc đã được giải quyết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một học phần có thể có nhiều lớp học phần nhưng số lớp không thể dùng thay cho số người còn thiếu chỗ?
2. Vì sao một kết quả phúc khảo đạt tiên quyết chưa đủ để tự động chuyển nhu cầu sang đăng ký thành công?
3. Khi cùng tên học phần xuất hiện ở hai chương trình khóa khác nhau, cần chứng cứ gì trước khi gộp nhu cầu?
4. Một lớp được duyệt có điều kiện và một lớp đã công bố khác nhau ở điểm kiểm soát nào?
5. Vì sao thay lịch sau phê duyệt có thể buộc thẩm định lại ngay cả khi tổng sức chứa không đổi?
6. Vì sao số người được công nhận tín chỉ không nên cộng vào tỷ lệ “được bố trí chỗ” của lớp bổ sung?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Học phần là yêu cầu học thuật; lớp là lần tổ chức trong kỳ với lịch và nguồn lực riêng. Người còn thiếu chỗ phải được đối chiếu với phương án phù hợp và đăng ký hiệu lực; nhiều lớp nhưng đều trùng lịch vẫn có thể không giải quyết được nhu cầu đó.
2. Phúc khảo chỉ thay đổi một điều kiện sau khi kết quả có hiệu lực. Người học vẫn có thể đã được công nhận tín chỉ, có chỗ khác, trùng lịch hoặc lớp đã hết chỗ; phải kiểm tra lại và thực hiện quy trình đăng ký.
3. Cần chương trình áp dụng của từng khóa, mã/phiên bản học phần, ánh xạ tương đương đã duyệt và phạm vi hiệu lực. Tên giống nhau không chứng minh cùng yêu cầu học thuật, nên không đủ căn cứ loại trùng.
4. Duyệt có điều kiện cho phép tiếp tục hoàn tất các ràng buộc; công bố chỉ được thực hiện sau điểm kiểm soát xác nhận đủ điều kiện triển khai. Cả hai trạng thái đều chưa chứng minh từng người đã nhận chỗ.
5. Lịch mới có thể làm người học, giảng viên hoặc phòng không còn phù hợp và làm thay đổi căn cứ nhu cầu đã duyệt. Cần đánh giá tác động, thẩm quyền thay đổi và kiểm tra lại, không chỉ giữ nguyên một con số sức chứa.
6. Công nhận tín chỉ làm yêu cầu học không còn, không tạo một đăng ký vào lớp. Ghi là không còn nhu cầu và giữ mẫu số/nhóm gốc rõ ràng mới phân biệt được hiệu quả cấp chỗ với biến động học vụ.

</details>

## Checklist nghiệm thu

- [ ] Đã xác định kế hoạch gốc, kỳ học, học phần và phiên bản bị tác động.
- [ ] Mỗi khóa có đúng chương trình và căn cứ chính sách áp dụng.
- [ ] Đã phân biệt học phần, lớp học phần, lần đăng ký và lần thi.
- [ ] Đã loại trùng, đăng ký không còn hiệu lực và các nhu cầu đã được giải quyết.
- [ ] Đã tách nhu cầu xác nhận, nhu cầu không khớp lịch và nhu cầu phụ thuộc kết quả.
- [ ] Đã kiểm tra phương án hiện có ở mức người học – phương án.
- [ ] Đã chứng minh nguồn lực cho toàn bộ hoạt động, không chỉ một buổi học.
- [ ] Đã làm rõ sức chứa tối đa, ngưỡng tổ chức và quyền duyệt ngoại lệ.
- [ ] Đã xác định quy tắc ưu tiên, danh sách chờ và cách xử lý suất cuối.
- [ ] Đã phân biệt duyệt đề xuất, công bố lớp và cấp chỗ đăng ký.
- [ ] Đã nêu điều kiện phải thẩm định lại và phương án nếu lớp không tổ chức được.
- [ ] Đã có cách đo người thực sự được giải quyết, người không còn nhu cầu và người vẫn chưa có chỗ.

**Kết luận:** Mở lớp bổ sung là một quyết định thay đổi kế hoạch có kiểm soát. Hồ sơ đáng tin cậy phải nối được nhu cầu của từng người học với chương trình áp dụng, phương án học khả thi, nguồn lực và một kết quả đăng ký được kiểm chứng.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra cứu phần kế hoạch giảng dạy, tổ chức đăng ký học tập và quy định đào tạo của cơ sở để xác định căn cứ mở thêm lớp, không suy ra ngưỡng sĩ số chung từ ví dụ. [Bản văn bản tại Cổng Thông tin điện tử Chính phủ](https://vanban.chinhphu.vn/?docid=203159&pageid=27160).
2. **Bộ Giáo dục và Đào tạo — Thông tư 17/2021/TT-BGDĐT, Quy định về chuẩn chương trình đào tạo; xây dựng, thẩm định và ban hành chương trình đào tạo các trình độ của giáo dục đại học.** Tra cứu căn cứ chương trình và điều kiện bảo đảm thực hiện để kiểm tra lớp bổ sung vẫn tổ chức đủ hoạt động, đội ngũ và nguồn lực của chương trình. [Bản văn bản tại Cổng Thông tin điện tử Chính phủ](https://chinhphu.vn/default.aspx?docid=203478&pageid=27160).
3. **European Commission — ECTS Users’ Guide 2015.** Tra cứu mục 3 về thiết kế, triển khai, theo dõi chương trình và mục 4 về công nhận tín chỉ để phân biệt nhu cầu học còn thiếu với yêu cầu đã được công nhận. Đây là tài liệu tham chiếu phương pháp, không phải quy định bắt buộc chung cho cơ sở Việt Nam. [Trang hướng dẫn chính thức](https://education.ec.europa.eu/document/ects-users-guide-2015).

Khi áp dụng thực tế, phải tra cứu tình trạng hiệu lực, sửa đổi/đính chính và phạm vi áp dụng của văn bản tại thời điểm ra quyết định, rồi gắn với quy định nội bộ của đúng cơ sở và khóa tuyển sinh. Các mã chính sách Minh Hải, An Phú, Bình Minh, Hải Đăng và Nam Sơn trong bài chỉ là dữ kiện học tập, không phải văn bản của các nguồn trên.
