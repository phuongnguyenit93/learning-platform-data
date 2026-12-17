# Ràng buộc cứng và ưu tiên khi xếp lịch

> **Trọng tâm bài học:** xác định lịch hợp lệ bằng ràng buộc cứng trước khi so sánh chất lượng bằng các ưu tiên có thể đánh đổi. **Nguyên tắc cốt lõi:** mỗi quyết định phải kiểm chứng được trên đúng cơ sở đào tạo, phiên bản chính sách, chương trình của khóa và lịch thực tế; điểm ưu tiên không được che lấp một vi phạm bắt buộc.

## 1. Phạm vi bài học

Xếp lịch học là bài toán bố trí các buổi học của lớp học phần vào thời gian, địa điểm và nguồn lực phù hợp. Một lịch nhìn gọn vẫn có thể không sử dụng được: phòng không đủ chỗ, giảng viên dạy hai nơi cùng lúc hoặc sinh viên không thể học đủ các thành phần bắt buộc.

Trong phân tích nghiệp vụ giáo dục và đào tạo, cần tách hai câu hỏi:

1. **Lịch có hợp lệ không?** Tất cả ràng buộc cứng phải được thỏa mãn, hoặc có ngoại lệ hợp lệ theo đúng thẩm quyền và chính sách áp dụng.
2. **Trong các lịch hợp lệ, lịch nào tốt hơn?** So sánh bằng các ưu tiên đã được cơ sở đào tạo thống nhất.

Bài học tập trung vào việc mô tả, kiểm tra và giải thích hai nhóm điều kiện này. Không trình bày lại kỹ thuật BA cơ bản hay thuật toán tối ưu tổng quát.

> Toàn bộ cơ sở đào tạo, mã chương trình, ngưỡng và quy tắc trong ví dụ dưới đây là giả định để học tập. Chúng không đại diện cho quy định chung của các trường. Khi áp dụng thực tế, phải gắn từng quy tắc với cơ sở đào tạo, phạm vi và phiên bản chính sách đã được phê duyệt.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt ràng buộc cứng với ưu tiên có thể đánh đổi.
- Xác định đúng đối tượng và phạm vi kiểm tra xung đột.
- Dùng chương trình áp dụng cho từng khóa để xác định nhóm học phần cần bảo vệ lịch.
- Giải thích một lịch bị loại hoặc một phương án được ưu tiên.
- Kiểm soát tác động của việc đổi lịch đến đăng ký học, danh sách chờ và tiến độ đào tạo.

## 2. Đúng đối tượng trước khi đặt ràng buộc

| Đối tượng | Ý nghĩa đối với xếp lịch | Nhầm lẫn cần tránh |
|---|---|---|
| Học phần | Đơn vị học thuật trong danh mục hoặc chương trình; có mã, số tín chỉ, điều kiện và cấu trúc học tập | Học phần không phải một lịch học cụ thể |
| Lớp học phần | Một đợt tổ chức dạy một học phần trong kỳ học; có sĩ số, giảng viên và các buổi học | Hai lớp cùng học phần có thể học khác giờ và khác phòng |
| Kỳ học | Phạm vi tổ chức đào tạo với các mốc đăng ký, tuần học, nghỉ, thi và kết thúc | Không suy lịch học từ mỗi nhãn “học kỳ 1”; phải biết năm học và lịch kỳ cụ thể |
| Buổi học | Một lần gặp cụ thể hoặc mẫu lặp được triển khai thành các lần gặp | Một dòng “thứ Ba, tiết 1–3” chưa đủ nếu không có tuần và ngoại lệ |
| Lần đăng ký | Một lần sinh viên đăng ký vào lớp học phần, có trạng thái và lịch sử xử lý | Đăng ký lại sau khi hủy không xóa lần đăng ký trước |
| Lần thi | Một lần dự thi hoặc đánh giá theo quy định của lớp/học phần | Thi lại không mặc nhiên có nghĩa phải đăng ký học lại cả lớp |
| Chương trình áp dụng cho khóa | Phiên bản chương trình điều chỉnh lộ trình, nhóm bắt buộc, điều kiện và phương án thay thế của một khóa | Không dùng chương trình mới nhất cho mọi sinh viên |

Một lớp học phần có thể gồm buổi lý thuyết và nhóm thực hành. Nếu sinh viên phải chọn một nhóm thực hành đi kèm, kiểm tra lịch trên **tổ hợp được phép đăng ký**, không chỉ trên lịch lý thuyết.

Ví dụ: lớp CS102-LT có hai nhóm thực hành CS102-TH1 và CS102-TH2. Sinh viên chỉ cần học một nhóm. Xung đột của TH1 với học phần khác chưa chứng minh toàn bộ CS102 không thể học, nếu TH2 vẫn còn chỗ và đáp ứng các điều kiện liên kết.

## 3. Hợp đồng chính sách cho một đợt xếp lịch

Xét cơ sở đào tạo giả định **Học viện Minh Họa**:

- Kỳ học: HK1-2026.
- Khóa: K26, ngành Công nghệ thông tin.
- Chương trình áp dụng cho khóa: CT-CNTT-K26-v1.
- Chính sách xếp lịch: XL-MH-2026.1.
- Chính sách đăng ký và điều kiện học vụ: DK-MH-2026.1.
- Lịch kỳ học: CAL-HK1-2026-v1, gồm tuần 1–15 và các ngoại lệ được công bố.
- Khuôn viên A và B có thời gian di chuyển tối thiểu 30 phút theo XL-MH-2026.1.
- Các khoảng giờ được mô tả theo giờ địa phương của cơ sở đào tạo.

Các quy tắc không chỉ có nội dung “cấm trùng lịch”. Một bản mô tả sử dụng được cần biết:

| Thuộc tính | Ví dụ |
|---|---|
| Chủ thể ban hành | Học viện Minh Họa |
| Mã và phiên bản | XL-MH-2026.1 |
| Phạm vi | Lớp học phần chính quy HK1-2026 tại A/B |
| Đối tượng chịu tác động | Giảng viên, phòng, nhóm sinh viên K26, sinh viên đã đăng ký |
| Thời điểm có hiệu lực | Được xác định trong quyết định áp dụng của kỳ học |
| Mức bắt buộc | Cứng hoặc ưu tiên |
| Ngoại lệ được phép | Có hay không; ai được duyệt; cần bằng chứng nào |
| Cách kiểm tra | Dữ liệu đầu vào và điều kiện đạt/không đạt |
| Phiên bản dữ liệu | Chương trình, lịch kỳ và lịch lớp dùng khi kiểm tra |

Không phải mọi quy tắc đều gắn với khóa. Điều kiện học phần thường cần chương trình áp dụng cho sinh viên; khả năng sử dụng phòng lại gắn với khuôn viên và lịch tài nguyên; hạn đổi lịch gắn với kỳ học. BA phải xác định đúng chiều áp dụng thay vì sao chép một phiên bản duy nhất cho mọi loại điều kiện.

Nếu một chính sách mới có hiệu lực giữa kỳ, không tự áp ngược cho lịch và đăng ký đã được chốt. Cần quyết định chuyển tiếp của cơ sở đào tạo, xác định phạm vi phải kiểm tra lại và lưu cả kết quả cũ lẫn kết quả mới.

## 4. Ràng buộc cứng: vi phạm thì phương án không khả thi

Ràng buộc cứng là điều kiện bắt buộc của lịch trong phạm vi chính sách áp dụng. Nó không được bù bằng việc lịch đẹp hơn ở tiêu chí khác.

### 4.1. Ràng buộc tài nguyên

| Mã ví dụ | Điều kiện theo XL-MH-2026.1 | Dữ liệu cần |
|---|---|---|
| H01 | Một phòng không phục vụ hai buổi không tương thích trong cùng thời gian | Phòng, ngày, giờ, thời gian chuẩn bị/thu dọn nếu có |
| H02 | Một giảng viên không đứng lớp đồng thời ở hai buổi | Phân công, vai trò giảng dạy, khoảng thời gian |
| H03 | Phòng phải đáp ứng loại hình, thiết bị bắt buộc và giới hạn sức chứa | Loại phòng, số máy, số chỗ, tình trạng sử dụng |
| H04 | Buổi học không rơi vào thời gian đóng cửa hoặc giảng viên được xác nhận không thể dạy | Lịch nghỉ, bảo trì, công tác và khoảng thời gian được khóa |
| H05 | Đủ thời gian di chuyển giữa hai cơ sở cho người tham gia liên tiếp | Cơ sở trước/sau, thời điểm kết thúc/bắt đầu, quy tắc di chuyển |

Sức chứa phải phù hợp với cách sử dụng thực tế. Phòng có 50 ghế nhưng chỉ có 30 máy tính không phục vụ được 40 sinh viên nếu mỗi người bắt buộc có một máy. Không lấy diện tích hay số ghế để thay cho tài nguyên chuyên dụng.

Trạng thái “giảng viên thích nghỉ thứ Sáu” không giống “giảng viên có quyết định công tác cả thứ Sáu”. Trường hợp đầu có thể là ưu tiên; trường hợp sau là thời gian không khả dụng nếu chính sách quy định như vậy.

### 4.2. Ràng buộc cấu trúc đào tạo

Một lịch phải bảo toàn cấu trúc giảng dạy được phê duyệt:

- Đủ số buổi và thời lượng của từng thành phần.
- Đúng phạm vi tuần được phép tổ chức.
- Đúng quan hệ giữa lý thuyết, thực hành, thực tập hoặc học tại cơ sở bên ngoài.
- Không dùng một buổi bù để đếm hai lần thời lượng đã hoàn thành.
- Đảm bảo giảng viên hoặc người phụ trách đủ điều kiện phân công theo chính sách của cơ sở đào tạo.

Nếu chương trình yêu cầu hoàn thành một phần lý thuyết trước thực hành, phải biết đây là quan hệ theo buổi, theo tuần hay điều kiện hoàn thành toàn bộ học phần. Không tự chuyển nó thành quy tắc “lý thuyết luôn vào buổi sáng”.

### 4.3. Ràng buộc người học và khả năng hoàn thành lộ trình

Cần phân biệt hai mức kiểm tra:

**Trước đăng ký:** bảo vệ khả năng học theo lộ trình. Cơ sở đào tạo xác định những nhóm học phần và tổ hợp lớp nào phải có phương án không xung đột cho từng khóa. Hai học phần cùng kỳ dự kiến không nhất thiết buộc mọi lớp của chúng tránh nhau.

**Sau đăng ký:** bảo vệ lịch của từng sinh viên có lần đăng ký đang hiệu lực. Kiểm tra đủ các buổi của tổ hợp lớp mà sinh viên thực sự theo học, kể cả thực hành và học bù.

Ví dụ, CT-CNTT-K26-v1 quy định CS102 và MA102 là hai học phần bắt buộc học song song. Học viện Minh Họa yêu cầu có ít nhất một tổ hợp lớp tương thích, đủ năng lực tiếp nhận nhu cầu K26 đã được duyệt. Không thể chứng minh đã đáp ứng chỉ bằng việc tìm được một tổ hợp không trùng giờ nhưng chỉ còn một chỗ cho 40 sinh viên.

### 4.4. Không nhầm điều kiện đăng ký với ràng buộc thời gian

Điều kiện tiên quyết không phải là hai môn không được đặt cùng khung giờ. Nó là điều kiện học vụ xác định sinh viên có được học học phần tiếp theo hay không, theo chương trình và phiên bản chính sách áp dụng.

Ví dụ:

- CT-CNTT-K26-v1 yêu cầu hoàn thành CS101 trước khi đăng ký CS102.
- Một sinh viên có kết quả công nhận tín chỉ CS101 đã có hiệu lực có thể thỏa điều kiện theo DK-MH-2026.1.
- Một sinh viên đang chờ phúc khảo CS101 chưa được xem là đã đạt, trừ khi chính sách có cơ chế đăng ký có điều kiện.
- Một lần thi lại CS101 chưa có kết quả không tự động tạo quyền đăng ký CS102.

Khi dự báo nhu cầu lớp và bảo vệ lịch học, phải dùng đúng nhóm sinh viên đủ điều kiện hoặc được phép đăng ký có điều kiện. Không sửa quy tắc tiên quyết chỉ để làm cho nhu cầu lớp khớp với lịch dự kiến.

## 5. Ưu tiên: dùng để chọn giữa các lịch hợp lệ

Ưu tiên là mong muốn có thể chưa đạt hoàn toàn, với mức đánh đổi được chấp nhận và giải thích được.

Các ví dụ sau chỉ là cấu hình minh họa của XL-MH-2026.1:

| Mã | Ưu tiên | Cách đo có thể dùng |
|---|---|---|
| P01 | Giảm khoảng trống giữa các buổi của sinh viên | Tổng phút trống nội ngày trên lịch sinh viên đã xác định |
| P02 | Giảm số lần di chuyển giữa các cơ sở | Số lượt A–B hoặc B–A trong ngày |
| P03 | Tránh học quá muộn | Số buổi kết thúc sau khung giờ ưu tiên |
| P04 | Phù hợp nguyện vọng giờ dạy | Số nguyện vọng được đáp ứng theo mức đã đăng ký |
| P05 | Tránh dồn quá nhiều buổi trong một ngày | Số ngày vượt mức tải ưu tiên |
| P06 | Hạn chế thay đổi lịch sau công bố | Số sinh viên và buổi học bị ảnh hưởng |
| P07 | Sử dụng phòng hiệu quả | Tỷ lệ sử dụng theo loại phòng và khoảng thời gian |

Một tiêu chí có thể là ưu tiên ở trường này nhưng là ràng buộc cứng ở trường khác. Ngay trong một cơ sở, “không học sau 18:00” có thể bắt buộc với một hệ đào tạo và chỉ là mong muốn với hệ khác.

Không tự xem yêu cầu tiếp cận học tập đã được phê duyệt là một sở thích. Nếu phòng hoặc phương án tổ chức phải đáp ứng một nhu cầu hỗ trợ cụ thể, mức bắt buộc do chính sách và quyết định áp dụng xác định.

### 5.1. Thứ tự ưu tiên thay vì cộng tất cả một cách mù quáng

Có thể dùng thứ tự nhiều tầng:

1. Đạt toàn bộ ràng buộc cứng.
2. Trong các phương án đạt, bảo vệ lộ trình của nhóm sinh viên mục tiêu.
3. Tiếp theo giảm tác động thay đổi lịch đã công bố.
4. Sau đó cải thiện khoảng trống, di chuyển và nguyện vọng.

Nếu dùng điểm phạt có trọng số:

```text
Chỉ chấm điểm khi HardViolationCount = 0

Điểm phạt =
    w1 × đơn vị khoảng trống
  + w2 × số lượt đổi cơ sở
  + w3 × số buổi ngoài khung ưu tiên
  + w4 × số nguyện vọng không được đáp ứng

Trong cùng phạm vi so sánh, điểm thấp hơn được ưu tiên.
```

Phải công khai đơn vị và cơ sở tính. Một “đơn vị khoảng trống” có thể là 30 phút, không thể trộn trực tiếp với số người mà không thống nhất cách chuẩn hóa. Cùng một lịch có thể tạo 60 phút trống cho một người hoặc cho 100 người; hai cách tính cho ra ý nghĩa rất khác nhau.

Không gán một điểm phạt cực lớn cho vi phạm cứng rồi vẫn cho hệ thống chọn lịch vi phạm khi tổng điểm các lịch khác lớn hơn. Lịch không hợp lệ phải bị loại hoặc đưa vào luồng xử lý bế tắc.

### 5.2. Kiểm tra phân bổ lợi ích và bất lợi

Tối ưu tổng thời gian trống có thể làm một nhóm nhỏ phải học vào mọi buổi tối. Vì vậy báo cáo không chỉ có điểm tổng:

- Phân bố khoảng trống theo khóa, ngành và nhóm sinh viên.
- Nhóm bị đổi cơ sở hoặc đổi lịch nhiều nhất.
- Các ngoại lệ và lý do duyệt.
- Mức đáp ứng nhu cầu của nhóm học lại và nhóm gần tốt nghiệp.

Bảo vệ sinh viên gần tốt nghiệp chỉ là ưu tiên nếu chính sách có quy định. Không tự vượt qua điều kiện tiên quyết hoặc tăng sức chứa phòng để giúp nhóm này.

## 6. Kiểm tra xung đột theo ngày thực tế

### 6.1. Giao nhau về thời gian

Với khoảng thời gian nửa mở `[bắt đầu, kết thúc)`, hai buổi A và B chồng giờ nếu:

```text
A.start < B.end AND B.start < A.end
```

Khoảng 08:00–09:30 và 09:30–11:00 không chồng giờ về mặt thời gian. Tuy nhiên chúng vẫn có thể không hợp lệ vì cần di chuyển hoặc chuẩn bị thiết bị.

Theo ví dụ XL-MH-2026.1:

- Cùng cơ sở: kiểm tra thời gian chuyển phòng nếu có quy định riêng.
- Khác cơ sở A/B: phải có ít nhất 30 phút từ lúc buổi trước kết thúc đến lúc buổi sau bắt đầu.
- Không mặc định thời gian nghỉ giữa tiết đã bao gồm đủ thời gian di chuyển.

Một ca 08:00–09:30 tại A và ca 09:45–11:15 tại B không chồng giờ nhưng chỉ có 15 phút di chuyển, nên không hợp lệ cho người phải tham gia cả hai.

### 6.2. Giao nhau về tuần và ngoại lệ

Hai mẫu lịch cùng thứ, cùng giờ chưa chắc xung đột:

- Lớp X học thứ Ba 08:00–09:30 trong tuần 1, 3, 5.
- Lớp Y học thứ Ba 08:00–09:30 trong tuần 2, 4, 6.

Nếu không có ngoại lệ, hai lớp không dùng tài nguyên đồng thời. Ngược lại, việc bù một buổi của X vào tuần 4 có thể tạo xung đột mới.

Cách kiểm tra đầy đủ:

1. Lấy lịch kỳ học và lịch lặp của lớp.
2. Triển khai thành từng ngày học thực tế.
3. Áp dụng ngày nghỉ, ngày thay thế, buổi hủy và buổi bù.
4. Xác định thời gian chiếm dụng tài nguyên, gồm phần chuẩn bị nếu bắt buộc.
5. Kiểm tra phòng, giảng viên và các nhóm người học liên quan trên từng ngày.
6. Tổng hợp vi phạm, không chỉ kết luận từ mẫu thứ/tiết.

Nếu chỉ có mã tiết, cần bảng chuyển đổi tiết sang giờ theo cơ sở và phiên bản lịch kỳ. “Tiết 3” ở hai cơ sở không tự chứng minh hai khoảng thời gian giống nhau.

## 7. Phân biệt không thể đáp ứng với chưa tối ưu

Khi xếp lịch không thành công, kết quả phải chỉ ra **tập điều kiện gây bế tắc**, thay vì tự hạ mức bắt buộc.

Ví dụ:

- Lớp cần phòng máy đủ 35 chỗ.
- Cơ sở chỉ có phòng máy 30 chỗ trong tất cả khung giờ được phép.
- Lớp không được chia nhóm theo cấu trúc đã phê duyệt.
- Sĩ số kế hoạch là 35.

Đây là thiếu năng lực tổ chức, không phải điểm ưu tiên chưa tốt. Các phương án nghiệp vụ cần xem xét gồm bổ sung phòng phù hợp, điều chỉnh kế hoạch mở lớp hoặc phê duyệt cấu trúc chia nhóm. Mỗi phương án có chi phí, tác động và thẩm quyền riêng.

Không được:

- Dùng phòng 30 chỗ rồi giữ chỉ tiêu 35.
- Đánh dấu phòng “đủ điều kiện” bằng cách xóa yêu cầu máy tính.
- Bỏ buổi thực hành để giảm nhu cầu.
- Tự coi năm sinh viên cuối cùng là học trực tuyến nếu hình thức này chưa được phép.

Nếu chính sách có cơ chế ngoại lệ, cần ghi rõ điều khoản cho phép, phạm vi, người duyệt, thời hạn và biện pháp thay thế. Những giới hạn không thể miễn trừ phải được giữ nguyên. “Đã có người đồng ý” không đủ để hợp thức hóa mọi vi phạm.

## 8. Sản phẩm mẫu: chọn lịch cho một lớp học phần

### 8.1. Dữ liệu chung

Áp dụng Học viện Minh Họa, CT-CNTT-K26-v1, XL-MH-2026.1 và DK-MH-2026.1.

- Nhóm K26-A gồm 25 sinh viên đủ điều kiện học CS102 và MA102.
- Mỗi học phần chỉ mở một lớp trong phạm vi ca này; cả nhóm phải theo hai lớp đó.
- MA102-01 đã chốt: thứ Ba 08:00–09:30, cơ sở A, tuần 1–15.
- CS102-01 cần một buổi thực hành 90 phút mỗi tuần, tuần 1–15.
- Giảng viên CS102 là GV-An; GV-An đã dạy lớp khác thứ Ba 09:30–11:00.
- LAB-A ở cơ sở A có 30 máy; LAB-B ở cơ sở B có 30 máy.
- Hai phòng đều đáp ứng yêu cầu thiết bị và khả dụng trong các khung ứng viên, trừ các xung đột đã nêu.
- Một máy cho một sinh viên; chỉ tiêu CS102-01 là 25.
- Không có ngày nghỉ hay buổi bù trong ca minh họa.
- Thứ Ba 12:00–13:30 là thời gian dạy được phép, nhưng ngoài khung ưu tiên.

### 8.2. Các phương án

| Phương án | CS102-01 | Kết luận |
|---|---|---|
| A | Thứ Ba 08:00–09:30, LAB-A | Loại: trùng MA102-01 của nhóm K26-A |
| B | Thứ Ba 09:45–11:15, LAB-B | Loại: trùng lịch GV-An và chỉ có 15 phút để nhóm chuyển A sang B |
| C | Thứ Ba 12:00–13:30, LAB-A | Đạt ràng buộc cứng; bị phạt ngoài khung ưu tiên |
| D | Thứ Tư 08:00–09:30, LAB-B | Đạt ràng buộc cứng; chưa kết luận tốt hơn C nếu chưa biết cách chấm ưu tiên |

Không xét điểm ưu tiên của A/B để so với C/D. Riêng B phải báo được cả hai vi phạm, tránh sửa lịch giảng viên xong rồi tưởng đã giải quyết hết.

### 8.3. So sánh C và D

Để minh họa điểm phạt, Học viện dùng cấu hình cho ca này:

- Tính khoảng trống giữa các buổi trong cùng ngày của **lịch chung nhóm K26-A**, không nhân với 25 sinh viên.
- Một đơn vị khoảng trống là 30 phút; mỗi đơn vị có trọng số 2.
- Mỗi buổi ngoài khung ưu tiên có trọng số 5.
- Mỗi ngày phải đến học ngoài ngày thứ Ba có trọng số 8.
- Không có buổi khác của nhóm ngoài MA102-01 và CS102-01.
- Nhóm không bị phạt chỉ vì học ở B vào một ngày riêng; P02 chỉ đếm chuyển cơ sở giữa các buổi trong cùng ngày.

Phương án C:

- Khoảng trống từ 09:30 đến 12:00 là 150 phút, bằng 5 đơn vị.
- Có 1 buổi ngoài khung ưu tiên.
- Không thêm ngày đến học.
- Điểm phạt: `5 × 2 + 1 × 5 + 0 × 8 = 15`.

Phương án D:

- Không có khoảng trống nội ngày giữa hai buổi.
- Không có buổi ngoài khung ưu tiên.
- Thêm một ngày đến học ngoài thứ Ba.
- Điểm phạt: `0 × 2 + 0 × 5 + 1 × 8 = 8`.

Theo đúng cấu hình này, chọn D. Nếu cơ sở ưu tiên gom ngày học mạnh hơn và đổi trọng số ngày học thêm thành 20, C có điểm 15 và D có điểm 20; lựa chọn sẽ đổi. Đây là thay đổi mục tiêu nghiệp vụ, không phải lịch D trở thành không hợp lệ.

Khi bổ sung lịch của sinh viên học lại vào ca, phải tính lại cả khả thi lẫn điểm phạt trên phạm vi người học được thống nhất, không sử dụng nguyên kết luận của nhóm K26-A.

### 8.4. Hồ sơ quyết định đầu ra

Từ nhu cầu hai học phần bắt buộc của K26-A, phòng đào tạo lần lượt xác định chương trình và chính sách, kiểm tra các ngày học thực tế, loại A/B, chấm C/D rồi lập hồ sơ đề xuất sau. Mã bản nháp dưới đây do ca mẫu đặt ra để truy vết, chưa phải lịch đang có hiệu lực.

| Thành phần hồ sơ | Giá trị đầu ra |
|---|---|
| Bản được kiểm tra | CS102-01-DRAFT-v1; kỳ HK1-2026; lịch kỳ CAL-HK1-2026-v1 |
| Căn cứ | Học viện Minh Họa; XL-MH-2026.1; DK-MH-2026.1; CT-CNTT-K26-v1 |
| Phạm vi người học | K26-A, 25 người đã đủ điều kiện; không bao gồm sinh viên học lại ngoài nhóm |
| Phương án đề xuất | D: CS102-01, GV-An, LAB-B, thứ Tư 08:00–09:30, tuần 1–15 |
| Đủ năng lực tổ chức | 25 chỉ tiêu trên 30 máy; 15 buổi × 90 phút = 1.350 phút; không có hủy/bù trong dữ liệu ca |
| Bằng chứng hợp lệ | Không giao MA102-01 thứ Ba; GV-An không vướng lịch đã nêu; LAB-B đáp ứng loại phòng, thiết bị và khả dụng; không có lượt chuyển A–B trong cùng ngày |
| Phương án bị loại | A trùng lịch nhóm; B trùng GV-An và thiếu 15 phút di chuyển; không đưa A/B vào bảng xếp hạng |
| So sánh ưu tiên | C = 15; D = 8, trên cùng lịch nhóm, đơn vị 30 phút, trọng số 2/5/8 |
| Kết luận và bước tiếp | Đề xuất D; gửi phê duyệt theo thẩm quyền của XL-MH-2026.1; chỉ tạo bản công bố sau khi đạt các điều kiện bên dưới |

Bộ tiêu chí nghiệm thu đi cùng hồ sơ:

| Mã | Given – When – Then |
|---|---|
| AC01 | **Given** đủ dữ liệu mục 8.1 và lịch kỳ không có ngoại lệ, **When** kiểm tra A/B, **Then** loại A vì xung đột nhóm và báo đủ hai vi phạm của B; không dùng điểm ưu tiên để cứu phương án. |
| AC02 | **Given** C/D đều đạt điều kiện cứng, **When** chấm theo cấu hình 2/5/8, **Then** đề xuất D với điểm 8, lưu cả điểm C = 15 và phạm vi K26-A để giải thích quyết định. |
| AC03 | **Given** hồ sơ D đã được phê duyệt và dữ liệu tài nguyên, lịch kỳ, phạm vi người học không đổi, **When** công bố, **Then** tạo mã phiên bản công bố, giữ liên kết về bản nháp và quyết định duyệt; không ghi đè lịch sử. |
| AC04 | **Given** trước công bố phát sinh một sinh viên học lại hoặc một buổi bù có xung đột, **When** kiểm tra lại phạm vi bị ảnh hưởng, **Then** chặn công bố tự động, trả đối tượng/quy tắc vi phạm và yêu cầu điều chỉnh hoặc xử lý ngoại lệ đúng thẩm quyền. |

Ba lựa chọn thiết kế cần giữ rõ:

1. **Lọc cứng trước, xếp hạng sau:** giúp mọi phương án được đề xuất đều có thể tổ chức, không đánh đổi sức chứa hoặc quyền học để lấy điểm thấp.
2. **Khóa phạm vi tính điểm vào một nhóm và một cấu hình:** tránh nhân 25 người ở C nhưng chỉ tính một nhóm ở D, hoặc đổi trọng số giữa hai phương án.
3. **Tách đề xuất, phê duyệt và công bố:** hồ sơ đủ kiểm chứng vẫn chưa phải lịch có hiệu lực; sự thay đổi đầu vào phải được xét lại thay vì duyệt bằng kết quả cũ.

Nhánh biên: nếu LAB-B bị khóa bảo trì trước khi phê duyệt, D không còn hợp lệ dù điểm cũ là 8. Phải kiểm tra lại C và các đầu vào hiện hành; nếu C vẫn đạt thì đề xuất C với điểm 15, còn nếu không có phương án đạt thì trả bế tắc. Không tự bỏ khóa bảo trì hoặc coi sự cố là một điểm phạt mềm.

## 9. Từ lịch nháp đến lịch công bố

Lịch thường đi qua các trạng thái sau:

```mermaid
flowchart TD
    A["Lịch nháp và các phiên bản đầu vào"] --> B["Triển khai ngày học, hủy và bù"]
    B --> C{"Đủ dữ liệu và đạt ràng buộc cứng?"}
    C -->|Không| D["Cần điều chỉnh hoặc báo bế tắc"]
    D --> A
    C -->|Có| E["Đã kiểm tra: chấm ưu tiên và lập đề xuất"]
    E --> F{"Được phê duyệt theo chính sách?"}
    F -->|Không| D
    F -->|Có| G["Đã công bố với mã phiên bản"]
    G --> H["Đang áp dụng cho đăng ký và giảng dạy"]
    H --> I["Có yêu cầu thay đổi: tạo bản nháp mới"]
    I --> A
```

Đây là mô hình minh họa; tên trạng thái thực tế do cơ sở đào tạo quy định.

### Trước đăng ký

- Kiểm tra khả năng đáp ứng nhu cầu theo khóa và chương trình áp dụng.
- Kiểm tra tổ hợp lý thuyết/thực hành, không chỉ lớp đơn lẻ.
- Chứng minh khả năng bố trí đủ chỗ cho nhu cầu được cam kết.
- Chưa xem danh sách sinh viên tiềm năng là danh sách đã giữ chỗ.

### Trong thời gian đăng ký

- Lịch được công bố phải có mã phiên bản.
- Khi sinh viên xác nhận đăng ký, kiểm tra lại lịch hiện hành, điều kiện học vụ và chỗ còn.
- Nếu lịch đổi trong khi sinh viên đang thao tác, không xác nhận dựa trên bản lịch cũ mà không kiểm tra lại.
- Việc ghi nhận một suất phải nhất quán với kiểm tra sức chứa; hai yêu cầu tranh suất cuối không được cùng thành công.

### Sau khi đã có sinh viên đăng ký

- Thay đổi lịch phải kiểm tra trên các lần đăng ký đang hiệu lực.
- Báo các sinh viên, giảng viên và tài nguyên bị ảnh hưởng.
- Chỉ công bố bản mới khi có phê duyệt và phương án xử lý người bị xung đột.
- Giữ lịch sử phiên bản, lý do thay đổi và thông báo đã phát hành.

Một lịch mới hợp lệ với tài nguyên vẫn có thể làm mất khả năng theo học của sinh viên đã đăng ký. Trước khi duyệt, cần chỉ rõ có lớp thay thế, còn chỗ hay không, yêu cầu đồng ý của sinh viên và cách xử lý học phí nếu phát sinh theo chính sách liên quan.

## 10. Các tình huống học vụ làm thay đổi đầu vào

### 10.1. Học lại

Sinh viên K25 học lại CS102 có thể theo CT-CNTT-K25-v2, trong khi lớp mở chung có nhiều sinh viên K26. Cần:

- Xác nhận lớp CS102-01 được phép phục vụ học phần trong chương trình K25.
- Kiểm tra kết quả cũ và điều kiện đăng ký theo chính sách áp dụng cho sinh viên.
- Đặt lần đăng ký học lại mới, liên hệ với lịch sử cũ nhưng không ghi đè.
- Kiểm tra toàn bộ lịch hiện có của sinh viên, không chỉ lịch chuẩn K26.

Không mặc định “cùng mã học phần” là luôn thay thế được giữa hai phiên bản chương trình.

### 10.2. Phúc khảo và lần thi

Lịch học của lớp và lịch thi là hai loại lịch khác nhau, có thể dùng chung tài nguyên. Một lần thi lại có thể chỉ cần một ca thi; không tự sinh một lớp học lại kéo dài cả kỳ.

Nếu kết quả phúc khảo thay đổi việc đáp ứng tiên quyết:

1. Xác định quyết định kết quả đã có hiệu lực chưa.
2. Đánh giá lại điều kiện đăng ký theo DK-MH-2026.1 và chương trình áp dụng.
3. Nếu được phép đăng ký muộn, kiểm tra lịch và chỗ hiện hành.
4. Không tự giành chỗ của người đã có đăng ký hiệu lực.
5. Không tự chuyển sinh viên vào lớp chỉ vì điểm vừa được sửa.

Một kết quả chưa được phê duyệt chỉ là thông tin chờ xử lý, không được dùng như tín chỉ đã đạt.

### 10.3. Công nhận tín chỉ

Quyết định công nhận có thể làm giảm nhu cầu học hoặc thỏa điều kiện tiên quyết, tùy phạm vi công nhận đã được duyệt.

Cần phân biệt:

- Công nhận thay cho một học phần cụ thể.
- Công nhận vào một nhóm tự chọn.
- Công nhận số tín chỉ nhưng không thay thế điều kiện tiên quyết đang xét.

Nếu sinh viên đã đăng ký học phần sau đó mới có quyết định công nhận, quy trình hủy đăng ký và xử lý học phí phải được thực hiện theo chính sách. Không xóa lịch sử đăng ký hoặc coi suất đã được trả lại khi việc hủy chưa hoàn tất.

### 10.4. Danh sách chờ và tranh suất cuối

Danh sách chờ biểu thị nhu cầu, không phải mặc định đã chiếm một suất học. Nếu có giữ chỗ tạm thời, phải mô tả rõ thời hạn và cách tính vào số chỗ khả dụng.

Khi một suất được trả lại:

- Chọn ứng viên theo thứ tự ưu tiên đã được công bố.
- Kiểm tra lại điều kiện, trùng lịch, giới hạn tín chỉ và trạng thái học vụ.
- Dùng lịch hiện hành, không dùng lịch lúc ứng viên vào danh sách chờ.
- Giữ chỗ hoặc xác nhận theo cơ chế của cơ sở đào tạo.
- Nếu hết hạn hoặc không đủ điều kiện, xử lý theo quy tắc rồi xét người tiếp theo.

Ví dụ: ứng viên W1 xếp trước nhưng sau khi lịch CS102 đổi thì bị trùng một lớp khác. Không tự động xác nhận W1, cũng không tự động xóa W1 khỏi danh sách chờ nếu chính sách chưa quy định cách xử lý. Cần cho ra trạng thái phù hợp như “chờ xử lý xung đột” hoặc “không đủ điều kiện tại thời điểm xét”, có lý do và lịch sử.

Xếp lịch đẹp không thay thế được kiểm soát đồng thời: khi còn đúng một suất, hai sinh viên cùng đăng ký chỉ được có tối đa một lần đăng ký mới hiệu lực cho suất đó. Yêu cầu còn lại phải nhận kết quả hết chỗ hoặc vào danh sách chờ theo chính sách.

## 11. Kết quả kiểm tra phải giải thích được

Một thông báo “xếp lịch thất bại” không đủ để phòng đào tạo sửa dữ liệu. Kết quả nên gồm:

| Trường | Nội dung |
|---|---|
| Phiên bản lịch | Bản nháp hoặc bản đã công bố được kiểm tra |
| Chính sách áp dụng | Cơ sở đào tạo, mã, phiên bản và phạm vi |
| Kết quả | Đạt, không đạt hoặc chưa thể kết luận do thiếu dữ liệu |
| Quy tắc | Mã ràng buộc hoặc tiêu chí ưu tiên |
| Đối tượng ảnh hưởng | Lớp, buổi, phòng, giảng viên hoặc nhóm sinh viên |
| Bằng chứng | Ngày, giờ, tài nguyên, đăng ký và chương trình liên quan |
| Tác động | Xung đột bao nhiêu buổi, thiếu bao nhiêu chỗ, nhóm nào không học đủ |
| Hướng xử lý | Các phương án hợp lệ có thể xem xét, không tự áp dụng ngoại lệ |

Ví dụ thông báo:

> Bản lịch CS102-01 v3 không đạt H05 của XL-MH-2026.1. Nhóm K26-A kết thúc MA102-01 tại A lúc 09:30 và bắt đầu CS102-01 tại B lúc 09:45 vào các ngày thứ Ba của tuần 1–15. Khoảng chuyển cơ sở 15 phút, thiếu 15 phút so với yêu cầu 30 phút.

Tránh công khai danh sách và kết quả học vụ cá nhân cho mọi người xem lịch. Lịch công bố chỉ cần thông tin phục vụ học tập; báo cáo xử lý chi tiết phải theo quyền truy cập của phòng đào tạo và người liên quan.

Nếu thiếu lịch ngoại lệ, không được kết luận “không trùng lịch” một cách tuyệt đối. Kết quả phải nêu phạm vi đã kiểm tra và phần dữ liệu còn thiếu.

## 12. Tiêu chí kiểm chứng nghiệp vụ

Các tiêu chí sau có thể dùng khi kiểm tra một hệ thống xếp lịch của Học viện Minh Họa:

1. **Trùng tài nguyên thực tế:** hai lớp cùng phòng, cùng ngày và giao nhau về thời gian bị từ chối; khác tuần không bị báo sai.
2. **Khoảng biên:** hai buổi kết thúc/bắt đầu đúng 09:30 không bị báo chồng giờ, nhưng vẫn kiểm tra thời gian chuyển địa điểm.
3. **Thiếu thiết bị:** lớp cần 35 máy bị loại khỏi phòng 30 máy dù phòng có 50 ghế.
4. **Tổ hợp thành phần:** lý thuyết hợp lệ nhưng nhóm thực hành bắt buộc bị trùng phải làm tổ hợp không đạt.
5. **Phiên bản chương trình:** sinh viên K25 và K26 được đánh giá theo chương trình áp dụng tương ứng, không dùng chung điều kiện chỉ vì cùng vào một lớp.
6. **Phúc khảo đang chờ:** chưa có kết quả hiệu lực thì không tự chuyển thành đã đạt tiên quyết.
7. **Công nhận tín chỉ:** chỉ quyết định đủ phạm vi và hiệu lực mới được dùng để thỏa điều kiện tương ứng.
8. **Ưu tiên:** lịch đạt mọi điều kiện cứng được xếp hạng theo đúng đơn vị, trọng số và phạm vi người học đã thống nhất.
9. **Bế tắc:** không có lịch hợp lệ thì trả tập điều kiện mâu thuẫn, không âm thầm bỏ quy tắc.
10. **Tranh suất cuối:** hai yêu cầu đồng thời không tạo hai đăng ký mới hiệu lực cho một suất.
11. **Danh sách chờ:** ứng viên được kiểm tra lại theo lịch mới trước khi chuyển thành đăng ký hiệu lực.
12. **Đổi lịch:** bản lịch mới không thay lịch đang công bố nếu chưa hoàn thành phê duyệt và xử lý tác động theo quy trình.
13. **Hủy và bù:** buổi hủy không tiếp tục chiếm dụng như buổi đang diễn ra; buổi bù được kiểm tra xung đột và tính thời lượng đúng một lần.
14. **Lịch thi:** việc xếp một lần thi không được tự biến thành một lần đăng ký học lại hoặc ngược lại.
15. **Truy vết:** có thể xác định phiên bản lịch, chương trình và chính sách dẫn đến một quyết định tại thời điểm xử lý.

## Bài thực hành

Vẫn sử dụng ca Học viện Minh Họa và các phiên bản chính sách ở trên. Xét các nhánh độc lập, không cộng dồn dữ kiện giữa các nhánh.

### Bài 1. Lịch và di chuyển

- Sinh viên Lan có lần đăng ký MA102-01 đang hiệu lực, học tại A thứ Ba 08:00–09:30.
- Lan muốn đăng ký CS102-02 tại B thứ Ba 10:00–11:30.
- Hai lớp đều học tuần 1–15.
- CS102-02 còn chỗ và Lan đã thỏa điều kiện tiên quyết.
- Không có buổi học, ngày nghỉ hay ngoại lệ khác.

Yêu cầu đầu ra: kết luận riêng về chồng giờ và di chuyển, kèm khoảng thời gian làm bằng chứng.

### Bài 2. Thay đổi lịch và danh sách chờ

- CS102-03 ban đầu học thứ Tư 08:00–09:30 tại A.
- Minh đang ở đầu danh sách chờ, chưa được giữ chỗ.
- Minh đã đăng ký MA102-02 tại A thứ Ba 08:00–09:30.
- CS102-03 được đổi hợp lệ sang thứ Ba 08:30–10:00 tại A.
- Sau đó một suất của CS102-03 được trả lại.
- Không có ngoại lệ cho phép trùng lịch.

Yêu cầu đầu ra: quyết định có được xác nhận Minh hay không, khoảng giao giờ và danh sách dữ liệu cần kiểm tra lại. Không tự đặt quy tắc xóa tên khỏi danh sách chờ.

### Bài 3. Lựa chọn ưu tiên

Hai phương án đều không vi phạm ràng buộc cứng. Dùng điểm phạt của mục 8.3:

- E: 90 phút khoảng trống nội ngày, một buổi ngoài khung ưu tiên, không thêm ngày.
- F: không có khoảng trống nội ngày, không có buổi ngoài khung ưu tiên, thêm một ngày.
- Tính trên lịch chung của cùng một nhóm, không nhân theo sĩ số.

Yêu cầu đầu ra: tính điểm E/F, chọn phương án và giải thích kết quả có cho phép thay đổi điều kiện cứng hay không.

### Bài 4. Thiết kế kiểm chứng cho học lại và tranh suất cuối

Nhánh độc lập tại Học viện Minh Họa, HK1-2026: CS102-04 có 25 chỉ tiêu, 24 lần đăng ký đang hiệu lực, không có giữ chỗ. Lịch công bố v2 là thứ Tư 08:00–09:30 tại A, tuần 1–15; phòng và giảng viên đã được kiểm tra đạt XL-MH-2026.1. Hoa thuộc K25 học lại theo CT-CNTT-K25-v2; Nam thuộc K26 theo CT-CNTT-K26-v1. Cơ sở đã xác nhận CS102-04 phục vụ được cả hai chương trình; cả hai sinh viên đủ tiên quyết bằng kết quả đã có hiệu lực, không vướng giới hạn tín chỉ và không trùng lịch. Hai yêu cầu xác nhận đến đồng thời, cùng dựa trên lịch v2 và số chỗ hiển thị là 1.

DK-MH-2026.1 trong nhánh này yêu cầu không vượt chỉ tiêu, xử lý từng quyết định giữ suất nhất quán và trả hết chỗ cho yêu cầu không được suất; chỉ đưa vào danh sách chờ khi sinh viên chọn. Không có quy tắc ưu tiên Hoa hay Nam. Yêu cầu bị lặp lại với cùng mã thao tác không tạo thêm một lần đăng ký hiệu lực.

Yêu cầu đầu ra: viết ít nhất bốn tiêu chí Given–When–Then phủ một suất cuối, kết quả hai yêu cầu, học lại đúng chương trình và thao tác gửi lặp. Nêu trạng thái tối đa của lớp sau xử lý, cách giữ lịch sử của Hoa và điều chưa thể kết luận từ dữ kiện; không thiết kế kỹ thuật khóa cơ sở dữ liệu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** hai buổi không chồng giờ. Khoảng 09:30–10:00 bằng đúng 30 phút nên đạt yêu cầu di chuyển của ví dụ. Vẫn cần kiểm tra các điều kiện khác trong quy trình đăng ký, nhưng dữ kiện bài này đã xác nhận còn chỗ và đủ tiên quyết.
2. **Bài 2:** không được tự xác nhận. Sau khi đổi lịch, CS102-03 giao với MA102-02 trong khoảng 08:30–09:30. Phải kiểm tra lịch hiện hành, các lần đăng ký đang hiệu lực, điều kiện học vụ và chỗ/giữ chỗ. Thứ tự danh sách chờ chỉ xác định thứ tự xét, không miễn điều kiện. Xử lý vị trí chờ của Minh theo đúng chính sách, không tự bịa một cách giải quyết.
3. **Bài 3:** E có `3 × 2 + 1 × 5 = 11` điểm; F có `1 × 8 = 8` điểm. Chọn F theo cấu hình hiện tại. Điểm ưu tiên không cho phép bỏ qua bất kỳ điều kiện cứng nào vì chỉ được chấm sau khi phương án đã đạt.
4. **Bài 4:** có thể nghiệm thu bằng bốn tiêu chí sau:
   - **Given** 24/25 suất đang hiệu lực và hai yêu cầu hợp lệ đồng thời, **When** xử lý xác nhận, **Then** tối đa một lần đăng ký mới được hiệu lực và tổng số không vượt 25; màn hình cùng hiển thị một suất không chứng minh có hai suất.
   - **Given** một yêu cầu đã nhận suất cuối, **When** xử lý yêu cầu còn lại, **Then** trả hết chỗ; chỉ thêm tên chờ nếu người đó chọn, vì chờ không phải một đăng ký được giữ suất.
   - **Given** Hoa học lại theo CT-CNTT-K25-v2, **When** kiểm tra yêu cầu của Hoa, **Then** dùng chương trình K25 đã được xác nhận tương thích với CS102-04; nếu Hoa nhận suất thì tạo lần đăng ký mới liên kết lịch sử cũ, không ghi đè kết quả hoặc lần thi cũ. Nếu không nhận suất, giữ kết quả yêu cầu thất bại, không giả lập đăng ký hiệu lực.
   - **Given** yêu cầu đã được xử lý với một mã thao tác, **When** nhận lại đúng yêu cầu đó, **Then** trả kết quả tương ứng đã ghi nhận mà không tạo thêm đăng ký hoặc chiếm thêm suất; tránh một lần bấm lại làm sai tổng chỗ.
   Kết thúc có tối đa 25 đăng ký hiệu lực; với hai yêu cầu hợp lệ đều được xử lý thành công về mặt nghiệp vụ như đề bài, một người nhận suất và một người nhận hết chỗ. Chưa thể chỉ tên người thắng hoặc khẳng định người còn lại đã vào danh sách chờ vì đề không có quy tắc ưu tiên hay sự lựa chọn vào chờ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không nên gán điểm phạt rất lớn cho vi phạm cứng rồi cộng vào tổng điểm?
2. Hai mẫu lịch cùng thứ và cùng giờ có luôn xung đột không? Phải biết thêm dữ liệu gì?
3. Một lớp đủ phòng và giảng viên có chứng minh từng sinh viên đăng ký được không?
4. Vì sao phúc khảo làm đổi tiên quyết không tự tạo quyền chiếm một suất trong lớp đã đầy?
5. Điểm ưu tiên giảm từ 15 xuống 8 có ý nghĩa gì nếu hai phương án dùng khác phạm vi người học?
6. Khi nào đổi trọng số là thay đổi mục tiêu lựa chọn, còn khi nào phải kiểm tra lại tính hợp lệ của lịch?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Điểm lớn vẫn là đại lượng có thể bị đánh đổi nếu tổng điểm các lựa chọn khác lớn hơn. Phải loại phương án vi phạm hoặc chuyển xử lý bế tắc, chỉ chấm điểm mềm cho tập phương án hợp lệ.
2. Không. Cần tuần và ngày học thực tế, lịch kỳ, buổi hủy/bù, tài nguyên hoặc người tham gia chung; tuần lẻ/chẵn có thể không giao nhau nhưng một buổi bù có thể làm phát sinh giao nhau.
3. Không. Còn phải xét chương trình áp dụng, điều kiện học vụ, toàn bộ tổ hợp lý thuyết/thực hành, lịch cá nhân, di chuyển và chỗ hiện hành; năng lực tài nguyên chỉ là một phần điều kiện.
4. Quyết định phúc khảo đã có hiệu lực có thể thay đổi việc đủ tiên quyết theo chính sách, nhưng chỗ và lịch là các điều kiện độc lập. Sinh viên vẫn phải qua kiểm tra đăng ký hiện hành, không làm mất suất của người đã có đăng ký hiệu lực.
5. Chưa thể kết luận tốt hơn. Phải chuẩn hóa cùng tập người học, đơn vị khoảng trống và cách tính, vì điểm của một nhóm không so trực tiếp được với tổng điểm của mọi cá nhân trong nhóm khác.
6. Chỉ đổi trọng số mềm với đầu vào cứng không đổi thì thay thứ hạng, không tự làm lịch hợp lệ thành không hợp lệ. Nếu đổi lịch, phòng, danh sách đăng ký, phiên bản chương trình hoặc điều kiện bắt buộc có hiệu lực thì phải kiểm tra lại tính hợp lệ trên phạm vi bị ảnh hưởng trước khi xếp hạng.

</details>

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Mọi mong muốn của giảng viên đều bị coi là cứng | Nhầm nguyện vọng với bất khả dụng có xác nhận; có thể tạo bế tắc giả | Sai: cấm toàn bộ thứ Sáu vì thích nghỉ. Đúng: ghi nguyện vọng là ưu tiên; chỉ khóa thời gian có căn cứ và mức bắt buộc theo chính sách. |
| Yêu cầu tiếp cận đã được duyệt bị xem như sở thích | Bỏ sót điều kiện tổ chức khiến người học không tham gia được | Đối chiếu quyết định hỗ trợ với loại phòng và phương án học; ghi mức bắt buộc đúng thẩm quyền, không hạ xuống điểm mềm để đủ lịch. |
| Chỉ so thứ và tiết | Bỏ tuần, ngày nghỉ, lịch bù; có thể báo trùng giả hoặc bỏ xung đột thật | Triển khai ra ngày thực tế, áp dụng hủy/bù rồi so khoảng giờ nửa mở theo lịch kỳ đúng phiên bản. |
| Có tổ hợp không trùng là kết luận đủ phục vụ khóa | Bỏ sức chứa từng thành phần; tổ hợp chỉ đủ một chỗ không phục vụ được 40 người | Kiểm tra đủ chỗ cho nhu cầu đã duyệt trên tổ hợp lý thuyết/thực hành; thiếu chỗ thì báo khoảng thiếu, không xác nhận đã đạt. |
| Chỉ bảo vệ lịch chuẩn K26 | Áp CT-CNTT-K26-v1 cho người K25 học lại, bỏ lịch cá nhân và điều kiện cũ | Dùng chương trình của từng sinh viên, xác nhận khả năng dùng lớp mở chung và kiểm tra các đăng ký hiệu lực của người học lại. |
| Dùng một trạng thái “đã học” cho mọi đối tượng | Trộn đăng ký, kết quả học phần, lần thi và công nhận; có thể cho qua tiên quyết khi kết quả chưa hiệu lực | Giữ riêng các đối tượng và căn cứ hiệu lực; lần thi lại không tự tạo đăng ký học lại, công nhận chỉ thỏa đúng phạm vi được duyệt. |
| Tổng điểm đẹp che một vi phạm bắt buộc | Điểm mềm bù trừ lỗi phòng hoặc người học, tạo lịch không thể áp dụng | Sai: cộng 1.000 điểm cho trùng phòng. Đúng: loại khỏi tập xếp hạng và trả mã quy tắc cùng bằng chứng. |
| Duyệt đổi lịch mà không xét người đang đăng ký hoặc chờ | Kết quả kiểm tra cũ bị tái sử dụng; người đủ điều kiện trước đó nay có thể trùng | Kiểm tra tác động bản mới trên đăng ký hiệu lực; khi có suất trống, xét lại ứng viên chờ theo lịch hiện hành trước khi xác nhận. |
| “Đủ phòng” đồng nghĩa “đủ điều kiện” | Nhầm số ghế với máy, bỏ phân công hoặc di chuyển | Dùng đồng thời loại phòng, số máy bắt buộc, người phụ trách và khoảng chuyển cơ sở; 50 ghế/30 máy không đạt lớp cần 35 máy. |
| Quy tắc không có cơ sở và phiên bản | Không tái hiện được vì sao lịch được duyệt; dễ áp ngược chính sách mới | Ghi mã/phiên bản chính sách, phạm vi, chương trình và lịch kỳ trong hồ sơ quyết định; thay đổi giữa kỳ cần căn cứ chuyển tiếp thay vì tự áp lại. |

## Checklist nghiệm thu / rà soát

- [ ] Xác định được cơ sở đào tạo, mã kỳ học, chương trình theo khóa và phiên bản chính sách cho mọi nhóm được xét.
- [ ] Phân loại rõ từng điều kiện cứng/ưu tiên, nguồn ban hành và ngoại lệ được phép; không tự miễn trừ.
- [ ] Triển khai lịch lặp thành ngày thực tế, đã xử lý tuần, hủy/bù và thời gian chuẩn bị bắt buộc.
- [ ] Kiểm tra phòng, giảng viên, loại thiết bị và năng lực tiếp nhận; không lấy số ghế thay số máy.
- [ ] Kiểm tra chồng giờ bằng khoảng nửa mở và đủ thời gian di chuyển cho người tham gia liên tiếp.
- [ ] Kiểm chứng tổ hợp lý thuyết/thực hành đủ chỗ cho nhu cầu đã cam kết, không chỉ có một tổ hợp tương thích.
- [ ] Xét đúng lịch cá nhân và chương trình của người học lại; không dùng lịch khóa mới thay cho tất cả.
- [ ] Chỉ xếp hạng các phương án hợp lệ, dùng cùng phạm vi, đơn vị, trọng số và có phép tính tái hiện được.
- [ ] Khi bế tắc, báo tập điều kiện xung đột và hướng xử lý đúng thẩm quyền, không âm thầm hạ ràng buộc cứng.
- [ ] Thử hai yêu cầu tranh suất cuối và yêu cầu lặp; tổng đăng ký hiệu lực không vượt chỉ tiêu, không trùng lần đăng ký.
- [ ] Trước gọi từ danh sách chờ hoặc nhận kết quả phúc khảo/công nhận tín chỉ, kiểm tra lại lịch, điều kiện và chỗ hiện hành.
- [ ] Bản lịch công bố có căn cứ phê duyệt, lịch sử phiên bản, đánh giá tác động và quyền truy cập phù hợp cho dữ liệu cá nhân.

## 15. Kết luận

Một mô hình xếp lịch có thể sử dụng trong nghiệp vụ cần ba lớp rõ ràng:

1. **Đối tượng và phạm vi đúng:** học phần, lớp học phần, kỳ học, buổi học, lần đăng ký, lần thi và chương trình áp dụng cho từng khóa.
2. **Điều kiện hợp lệ có nguồn:** ràng buộc cứng gắn với cơ sở đào tạo, chính sách và phiên bản dữ liệu cụ thể.
3. **Mục tiêu lựa chọn minh bạch:** ưu tiên có cách đo, thứ tự và lý do đánh đổi.

Lịch được công bố chưa kết thúc bài toán. Đăng ký mới, tranh suất cuối, học lại, phúc khảo, công nhận tín chỉ và thay đổi lịch đều có thể làm đầu vào thay đổi. Mỗi quyết định tiếp theo phải kiểm tra lại đúng điều kiện hiện hành, đồng thời giữ đủ lịch sử để giải thích quyết định trước đó.

## Tài liệu tham khảo

1. **UniTime – University Timetabling, tài liệu chính thức**: [unitime.org](https://www.unitime.org/). Tra cứu các mục Course Timetabling, Distribution Preferences và Student Conflicts để đối chiếu ràng buộc phòng, giảng viên, người học và mức ưu tiên khi lập lịch đại học.
2. **Timefold Solver – School timetabling, tài liệu chính thức**: [docs.timefold.ai](https://docs.timefold.ai/). Tra cứu ví dụ School Timetabling và khái niệm hard/soft constraints để đối chiếu nguyên tắc tính khả thi trước chất lượng; không lấy trọng số mẫu làm quy định học vụ của cơ sở đào tạo.
3. **IETF RFC 5545 – Internet Calendaring and Scheduling Core Object Specification (iCalendar)**: [RFC 5545](https://www.rfc-editor.org/rfc/rfc5545). Tra cứu DTSTART, DTEND, RRULE, RDATE và EXDATE để mô tả giờ bắt đầu/kết thúc, lịch lặp và ngoại lệ trước khi kiểm tra ngày học thực tế.

Các nguồn kỹ thuật hỗ trợ mô hình hóa và kiểm chứng lịch, không thay thế chính sách học vụ đã phê duyệt. Bộ mã XL-MH-2026.1, DK-MH-2026.1 và các chương trình trong bài chỉ là dữ liệu học tập giả định, không phải văn bản pháp quy hay chính sách của các nguồn tham khảo.
