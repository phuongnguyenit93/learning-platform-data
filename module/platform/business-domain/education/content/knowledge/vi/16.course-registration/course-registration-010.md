# Chốt danh sách đăng ký tại thời hạn công bố

> **Trọng tâm bài học:** Xác lập danh sách các lần đăng ký hợp lệ theo đúng phạm vi, thời hạn và phiên bản chính sách đã công bố, kể cả giao dịch ở ranh giới đóng đợt. **Nguyên tắc cốt lõi:** Chỉ công bố khi đối soát được quyết định của từng lần đăng ký, không trao trùng suất và không sửa mất lịch sử bản chốt khi có điều chỉnh sau hạn.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký, lần học lại và lần thi khi xác định phạm vi chốt.
- Xác định căn cứ đúng hạn, mốc đối soát và điều kiện công bố từ chính sách của cơ sở, khóa và chương trình tương ứng.
- Lập hồ sơ chốt truy vết được tập mã lần đăng ký, số ghi danh, danh sách chờ, trường hợp loại trừ và phê duyệt.
- Xử lý tranh suất cuối, mất phản hồi, yêu cầu lặp lại và yêu cầu còn đang xử lý mà không tăng sĩ số sai.
- Kiểm chứng việc điều chỉnh sau chốt do rút học, phúc khảo hoặc công nhận tín chỉ bằng phiên bản và thẩm quyền phù hợp.

## 1. Chốt danh sách là chốt một căn cứ học vụ

Chốt danh sách đăng ký là xác lập tập các **lần đăng ký hợp lệ** của một lớp học phần tại mốc thời gian đã công bố, theo đúng chính sách áp dụng. Tập này là căn cứ để tổ chức giảng dạy, kiểm soát sĩ số, đối soát học phí và thực hiện các bước học vụ tiếp theo.

Chốt không chỉ là tắt nút “Đăng ký”. Nếu giao diện đã khóa nhưng yêu cầu qua ứng dụng di động, tác vụ danh sách chờ hoặc cán bộ vẫn có thể thêm người mà không qua kiểm soát, danh sách chưa thực sự được chốt. Ngược lại, khóa mọi thao tác ngay tại thời hạn mà bỏ mất giao dịch hợp lệ đã ghi nhận trước đó cũng làm sai kết quả.

Một lần chốt cần trả lời được:

- Mốc nào quyết định một giao dịch thuộc đợt đăng ký?
- Danh sách gồm những lần đăng ký nào, ở trạng thái nào?
- Giao dịch đang xử lý được giải quyết ra sao?
- Điều kiện học vụ và chương trình nào được dùng để kiểm tra?
- Ai phê duyệt, ai được xem và phiên bản nào đang có hiệu lực?
- Sau chốt, sửa sai hoặc bổ sung theo cơ chế nào?

Bài học tập trung vào nghiệp vụ giáo dục và đào tạo. Các mã cơ sở, thời điểm và quy định trong ví dụ đều là **giả định học tập**, không phải quy chế chung hay quy định pháp luật.

## 2. Phân biệt đúng đối tượng trước khi chốt

| Đối tượng | Ý nghĩa | Vai trò trong lần chốt |
|---|---|---|
| Học phần | Đơn vị kiến thức của chương trình, ví dụ CT201 “Cơ sở dữ liệu”, 3 tín chỉ | Cung cấp mã, số tín chỉ và quan hệ tiên quyết; không phải một danh sách sinh viên cụ thể |
| Lớp học phần | Một lần tổ chức học phần trong kỳ, ví dụ CT201-01, sĩ số tối đa 30 | Là đơn vị thường được lập danh sách giảng dạy và kiểm soát suất |
| Kỳ học | Khoảng học vụ có lịch, các đợt đăng ký và thời hạn riêng | Xác định phạm vi chốt; chốt một đợt không mặc nhiên chốt toàn kỳ |
| Lần đăng ký | Quan hệ nghiệp vụ của một sinh viên với một lớp học phần, có mã riêng và lịch sử trạng thái | Là đối tượng được xét đưa vào hoặc loại khỏi danh sách |
| Lần học/học lại | Một lần sinh viên thực hiện học phần theo quy định học vụ | Giúp phân biệt học mới, học lại hoặc học cải thiện; không gộp mất lịch sử |
| Lần thi | Một lần dự thi/đánh giá theo tổ chức thi | Không đồng nhất với lần đăng ký; có tên trong lớp chưa chắc đủ điều kiện dự thi |
| Phiên bản danh sách chốt | Tập kết quả được xác lập tại một mốc, có phiên bản và căn cứ | Là bằng chứng cho lần chốt, không phải ảnh chụp màn hình danh sách hiện tại |

Ví dụ, một sinh viên học lại CT201 trong kỳ mới sẽ có lần đăng ký mới vào lớp mới. Không sửa lần đăng ký của kỳ cũ thành kỳ mới để tạo danh sách. Tương tự, phúc khảo một lần thi không tự tạo thêm lần đăng ký học phần.

Nếu chương trình yêu cầu đăng ký đồng thời lớp lý thuyết và nhóm thực hành, phải xác định **nhóm đăng ký liên kết**. Không chốt sinh viên ở lý thuyết nhưng để phần thực hành bắt buộc ở trạng thái lửng mà vẫn công bố “đăng ký hoàn tất”.

## 3. Xác định phạm vi và bộ chính sách áp dụng

### 3.1. Một khóa chốt phải có danh tính rõ ràng

Một khóa nghiệp vụ có thể gồm:

> Cơ sở đào tạo + hệ đào tạo + kỳ học + đợt đăng ký + lớp học phần.

Trong một số cơ sở, đợt đăng ký áp dụng đồng thời nhiều lớp. Khi đó cần một mã đợt chốt chung và kết quả riêng của từng lớp. Phải nói rõ đợt chốt yêu cầu toàn bộ các lớp cùng thành công hay cho phép công bố từng phần.

Không dùng mỗi tên “Học kỳ 1” vì tên có thể lặp giữa các năm hoặc cơ sở. Không lấy thời hạn của khóa này áp cho khóa khác chỉ vì cùng học một học phần.

### 3.2. Hồ sơ chính sách tối thiểu

| Nhóm căn cứ | Nội dung cần xác nhận |
|---|---|
| Nơi áp dụng | Cơ sở, phân hiệu, hệ đào tạo, nhóm sinh viên và đơn vị chịu trách nhiệm |
| Hiệu lực | Mã quy chế/quyết định, phiên bản, ngày hiệu lực, điều khoản chuyển tiếp |
| Chương trình theo khóa | Phiên bản chương trình áp dụng cho từng sinh viên/khóa và quyết định chuyển đổi hợp lệ nếu có |
| Thời gian | Thời hạn đăng ký, hủy, đổi lớp, xác nhận danh sách chờ, thời điểm chốt và công bố |
| Điều kiện đăng ký | Tiên quyết, song hành, trùng lịch, giới hạn tín chỉ, tình trạng học vụ, điều kiện học lại/cải thiện |
| Năng lực lớp | Sĩ số, suất ưu tiên, lớp/nhóm liên kết, thẩm quyền vượt sĩ số |
| Tài chính | Học phí có phải điều kiện giữ đăng ký hay chỉ phát sinh nghĩa vụ sau đăng ký; hạn nộp và cơ chế xử lý |
| Ngoại lệ | Người duyệt, lý do được chấp nhận, phạm vi quyết định và cách ghi nhận sau chốt |

Không suy luận rằng mọi cơ sở đều hủy đăng ký khi sinh viên chưa nộp học phí. Nếu hạn nộp đến sau ngày chốt, khoản chưa thu có thể là nghĩa vụ còn mở chứ không phải đăng ký không hợp lệ.

Chương trình và quy chế có thể có phiên bản mới trong khi đợt đăng ký đang mở. Phải xác nhận quy tắc chuyển tiếp được cơ sở phê duyệt, không tự lấy “phiên bản mới nhất” cho mọi sinh viên tại thời điểm chạy chốt.

## 4. Biến “đúng hạn” thành quy tắc kiểm chứng được

### 4.1. Công bố một mốc không mơ hồ

Một thông báo thời hạn cần đủ:

- Ngày, giờ, múi giờ và độ chính xác sử dụng.
- Quy ước có nhận giao dịch đúng bằng mốc hay không.
- Sự kiện nào là căn cứ tính thời gian.
- Cách xử lý yêu cầu đã tiếp nhận nhưng chưa trả kết quả.
- Thời hạn riêng cho danh sách chờ hoặc gia hạn, nếu có.

Ví dụ chính sách giả định:

> Đợt D1 nhận giao dịch đến trước 17:00:00 ngày 15/08/2027, múi giờ Asia/Ho_Chi_Minh. Giao dịch có thời điểm quyết định được lưu bền vững nhỏ hơn mốc này mới thuộc D1. Giao dịch bằng hoặc sau mốc chuyển sang bị từ chối do hết hạn.

“Trước 17:00” và “đến hết 17:00” không có cùng ý nghĩa. Nhóm phân tích phải làm rõ quy ước, không tự quyết định bằng cách viết điều kiện trong hệ thống.

### 4.2. Không nhầm các loại thời điểm

| Thời điểm | Có thể dùng làm bằng chứng gì? |
|---|---|
| Sinh viên bấm nút trên thiết bị | Chỉ phản ánh thao tác phía người dùng; đồng hồ và mạng không đủ tin cậy để quyết định suất |
| Yêu cầu đến cổng tiếp nhận | Chứng minh hệ thống nhận được, chưa chứng minh đủ điều kiện hay còn suất |
| Quyết định đăng ký được lưu bền vững | Chứng minh quyết định nghiệp vụ đã tồn tại và không mất khi tiến trình dừng |
| Phản hồi đến thiết bị | Chứng minh người dùng nhận kết quả, không quyết định giao dịch có hiệu lực |
| Thời điểm bắt đầu chạy tác vụ chốt | Là thời điểm vận hành, có thể muộn hơn hạn công bố |
| Thời điểm duyệt/công bố danh sách | Là lúc kết quả được phê duyệt hoặc phát hành, không thay đổi hạn nhận đăng ký |

Có hai thiết kế nghiệp vụ thường cần lựa chọn:

1. **Theo quyết định lưu bền vững trước hạn:** chỉ những quyết định hợp lệ đã lưu trước mốc thuộc đợt. Phải thiết kế điểm kiểm tra hạn và ghi quyết định nhất quán để không đánh dấu trước hạn cho một quyết định chỉ được lưu sau hạn.
2. **Theo tiếp nhận bền vững trước hạn:** yêu cầu nhận trước mốc được xếp hàng và vẫn được xử lý sau mốc. Khi đó cần quy định thứ tự, điều kiện xét, cách cạnh tranh suất và thời hạn kết thúc xử lý. Biên nhận không phải xác nhận trúng suất.

Không trộn hai thiết kế trong cùng một đợt. Bài học dùng thiết kế thứ nhất trong tình huống thực hành; cơ sở khác có thể phê duyệt thiết kế thứ hai.

### 4.3. Chặn ranh giới chốt, không chặn mất kết quả đã có

Tại thời hạn, hệ thống phải ngăn phát sinh quyết định đăng ký/hủy/đổi lớp thông thường mới thuộc đợt. Các yêu cầu đang xử lý phải được phân loại theo căn cứ thời gian đã chọn.

Sinh viên nhận lỗi mạng sau khi quyết định đã được lưu trước hạn vẫn có thể đã đăng ký thành công. Tra cứu hoặc gửi lại cùng một yêu cầu phải trả lại quyết định cũ, không tạo lần đăng ký mới và không chiếm thêm suất.

Ngược lại, yêu cầu chỉ tồn tại trên thiết bị hoặc chưa đạt sự kiện được chính sách công nhận thì không tự được tính là đúng hạn.

## 5. Đặt trạng thái của lần đăng ký và của lần chốt riêng biệt

### 5.1. Trạng thái lần đăng ký

Các tên sau chỉ là mô hình minh họa; dự án cần ánh xạ sang thuật ngữ của cơ sở:

| Trạng thái | Đưa vào danh sách chính thức? | Cách xử lý khi chốt |
|---|---|---|
| Nháp | Không | Giữ như nháp hoặc hết hạn theo chính sách |
| Đang xử lý | Chưa thể kết luận | Đối soát với quyết định đã lưu; không tự đổi thành hợp lệ |
| Hợp lệ/đã ghi danh | Có, nếu chưa có sự kiện loại trừ hợp lệ trước hạn | Đưa đúng mã lần đăng ký vào bản chốt |
| Danh sách chờ | Không, trừ khi đã hoàn tất chuyển sang ghi danh đúng quy tắc | Giữ kết quả chờ/hết hiệu lực, không cộng vào sĩ số ghi danh |
| Đã hủy | Không | Giữ dấu vết hủy và điều kiện thời hạn |
| Bị từ chối | Không | Giữ mã lý do, không xóa để “làm sạch” dữ liệu |
| Chờ duyệt ngoại lệ | Chưa | Cần quyết định theo hạn riêng; không coi việc nộp đơn là đã được duyệt |
| Đã rút sau chốt | Có trong lịch sử bản chốt gốc; không còn trong danh sách vận hành sau ngày rút | Phản ánh bằng phiên bản/biến động sau chốt |

Trạng thái thanh toán, quyền dự thi và kết quả học tập là các chiều nghiệp vụ khác. Không dùng một cờ “active” để thay cho tất cả các chiều này.

### 5.2. Trạng thái lần chốt

Một luồng có thể là:

**Đang mở → Đã đóng tiếp nhận → Đang đối soát → Chờ duyệt → Đã công bố.**

Nếu xuất hiện sai lệch, lần chốt chuyển sang **Cần xử lý sai lệch**; sau khi giải quyết mới tiếp tục. “Đã đóng tiếp nhận” không đồng nghĩa “đã có danh sách chính thức”.

Sau công bố, danh sách có thể có phiên bản điều chỉnh. Không chuyển ngược âm thầm về “Đang mở” chỉ để thêm một sinh viên.

Với lần chốt theo đợt có nhiều lớp, kết quả một lớp lỗi phải được thể hiện rõ. Không công bố toàn đợt là hoàn tất khi vẫn còn lớp chưa được đối soát.

### 5.3. Sơ đồ cổng kiểm soát trước công bố

```mermaid
flowchart TD
    A["Đang mở đợt đăng ký"] --> B["Đóng tiếp nhận theo mốc chính sách"]
    B --> C["Đối soát quyết định và yêu cầu ở ranh giới"]
    C --> D{"Còn sai lệch ảnh hưởng danh sách?"}
    D -->|Có| E["Giao người xử lý và lưu bằng chứng"]
    E --> C
    D -->|Không| F["Kiểm tra điều kiện học vụ và suất"]
    F --> G{"Đủ căn cứ hợp lệ cho từng mã?"}
    G -->|Chưa| E
    G -->|Đủ| H["Lập bản chốt có phiên bản"]
    H --> I["Phê duyệt và công bố theo quyền xem"]
    I --> J["Điều chỉnh sau chốt bằng quyết định mới"]
```

Vòng đối soát không cho phép sửa thời gian giao dịch để hợp thức hóa. Nếu chưa giải quyết được sai lệch, phải giữ hồ sơ ở trạng thái chưa đủ điều kiện công bố và thông báo tiến độ phù hợp; không tự kéo dài quyền đăng ký thông thường.

## 6. Quy trình chốt từ thời hạn đến công bố

### Bước 1. Chuẩn bị căn cứ trước thời hạn

Đơn vị đào tạo xác nhận phạm vi, lịch công bố, phiên bản chính sách, sĩ số và người duyệt. Sinh viên được biết trạng thái đăng ký của mình, cách kiểm tra khi mất phản hồi và hạn giải quyết khiếu nại.

Nếu gia hạn, cần quyết định có thẩm quyền, thời điểm hiệu lực và phạm vi gia hạn. Lưu cả hạn cũ và hạn mới cùng lịch sử thông báo; không sửa đè hạn để che mất thay đổi.

### Bước 2. Đóng tiếp nhận theo mốc nghiệp vụ

Áp dụng cùng một quy tắc thời gian cho các kênh: web, ứng dụng, xử lý hàng loạt, thao tác cán bộ và chuyển danh sách chờ.

Việc đóng cần bao phủ cả đăng ký mới, hủy, đổi lớp và các nhóm đăng ký liên kết. Những quyền ngoại lệ sau hạn phải đi luồng riêng, không dùng lại quyền đăng ký thông thường.

### Bước 3. Đối soát các giao dịch ở ranh giới

Thu thập tập giao dịch đủ điều kiện xem xét theo quy tắc thời gian. Làm rõ:

- Yêu cầu có quyết định đã lưu nhưng phản hồi thất bại.
- Yêu cầu lặp lại cùng mã giao dịch.
- Yêu cầu chưa có quyết định cuối cùng.
- Đổi lớp mới thành công một nửa.
- Chuyển từ chờ sang ghi danh chưa hoàn tất.
- Tác vụ chạy lại sau gián đoạn.

Đối với đổi lớp, phải biết thao tác có tính trọn gói hay là hủy rồi đăng ký riêng. Nếu cơ sở cam kết đổi trọn gói, không được làm mất lớp cũ khi lớp mới không nhận được suất.

Nếu còn trường hợp ảnh hưởng tính đúng của danh sách, ghi nhận sai lệch và giao người xử lý. Có thể lập danh sách dự thảo kèm sai lệch; chỉ công bố chính thức khi đáp ứng tiêu chí đã được phê duyệt.

### Bước 4. Kiểm tra điều kiện học vụ và suất

Tại thời điểm kiểm tra do chính sách chỉ định, đối chiếu mỗi lần đăng ký với:

- Sinh viên, khóa, chương trình đang áp dụng và tình trạng học vụ.
- Điều kiện tiên quyết/song hành và các quyết định công nhận tín chỉ đã có hiệu lực.
- Đăng ký trùng học phần, giới hạn tín chỉ và quy định học lại/cải thiện.
- Lịch học bắt buộc, nhóm thực hành và các ràng buộc lịch liên quan.
- Sĩ số, suất phân bổ và quyết định vượt sĩ số nếu có.
- Điều kiện tài chính nếu thực sự là điều kiện hiệu lực của đăng ký.

Không tự tính lại toàn bộ theo dữ liệu “hiện tại” mà bỏ qua thời điểm hiệu lực. Chẳng hạn một kết quả phúc khảo được duyệt sau hạn có thể làm sinh viên đủ tiên quyết từ một ngày xác định, nhưng việc có được bổ sung đăng ký sau chốt còn phụ thuộc chính sách và quyết định riêng.

Nếu lịch lớp thay đổi sau khi sinh viên đã đăng ký hợp lệ, việc phát sinh trùng lịch cần được xử lý như thay đổi do đơn vị tổ chức. Không tự ghi “sinh viên đăng ký sai” rồi loại khỏi lớp.

### Bước 5. Lập bản chốt bất biến

Bản chốt phải liên kết được với:

- Mã lần chốt, phạm vi lớp/kỳ/đợt và số phiên bản.
- Thời hạn có hiệu lực, quy ước thời gian và mốc đối soát.
- Bộ chính sách, chương trình áp dụng và nguồn dữ liệu kiểm chứng.
- Các mã lần đăng ký được đưa vào, kết quả loại trừ và lý do.
- Tổng số ghi danh, số chờ và số sai lệch còn mở, nếu có.
- Người lập, người duyệt, thời điểm duyệt và trạng thái công bố.

“Bất biến” nghĩa là không sửa nội dung bản đã công bố mà không để lại phiên bản. Danh sách vận hành hiện tại có thể tiếp tục thay đổi có kiểm soát sau chốt.

### Bước 6. Phê duyệt và công bố đúng đối tượng

Người có thẩm quyền xác nhận tiêu chí chốt đã đạt. Giảng viên, sinh viên, đơn vị đào tạo và đơn vị tài chính nhận dữ liệu theo mục đích và quyền truy cập của mình.

Công bố không có nghĩa là đăng công khai toàn bộ mã sinh viên, lý do nợ học phí hay tình trạng học vụ. Sinh viên cần xem kết quả cá nhân và kênh phản hồi; giảng viên cần danh sách phục vụ lớp; tài chính nhận căn cứ thu phù hợp.

Nếu gửi thông báo thất bại, không tự hủy bản chốt. Ghi trạng thái gửi và gửi lại; tính hiệu lực của danh sách tuân theo quyết định công bố, không phụ thuộc từng người đã mở thông báo hay chưa.

## 7. Các bất biến phải giữ được

### 7.1. Một suất không được trao hai lần

Nếu lớp còn đúng một suất và hai sinh viên cùng đăng ký, quy tắc giải quyết phải có trước: thứ tự quyết định được ghi nhận, ưu tiên theo nhóm hay một cơ chế khác được cơ sở phê duyệt.

Không dùng thứ tự hiển thị ở trình duyệt để kết luận ai được suất. Không đưa cả hai vào danh sách rồi hy vọng sau chốt sẽ có người hủy.

Tại mọi điểm công bố:

> Số lần đăng ký đang chiếm suất ≤ sức chứa có hiệu lực + số suất vượt được duyệt.

Nếu sức chứa đã bao gồm phần vượt được duyệt thì không cộng thêm lần nữa. Phải thống nhất cách biểu diễn chỉ tiêu để tránh đếm đôi.

### 7.2. Chạy lại không tạo kết quả mới ngoài ý muốn

Tác vụ chốt có thể chạy lại vì mất mạng hoặc khởi động lại. Với cùng phạm vi, mốc và tập dữ liệu đã cố định, kết quả phải nhất quán:

- Không nhân đôi sinh viên hoặc lần đăng ký.
- Không phát sinh nghĩa vụ học phí trùng.
- Không gửi thêm quyết định ghi danh khác với quyết định gốc.
- Không tự chuyển thêm người từ danh sách chờ.

Nếu dữ liệu đầu vào được sửa hợp lệ, đó là một phiên bản điều chỉnh có căn cứ, không phải “chạy lại cho đến khi số liệu khớp”.

### 7.3. Số liệu tổng hợp phải truy vết được

Số lượng danh sách chính thức phải bằng số mã lần đăng ký được chọn, không phải số dòng tạm trên màn hình. Một dòng trùng do kết nối bảng dữ liệu không được biến thành hai người chiếm suất.

Cần tách:

- Số lượt yêu cầu.
- Số lần đăng ký hợp lệ.
- Số sinh viên duy nhất.
- Số lượng chờ.
- Số hủy/từ chối.
- Số bản ghi đang đối soát.

Một sinh viên có thể có nhiều lần đăng ký trong kỳ, nên số sinh viên duy nhất không thay thế số lượt đăng ký khi kiểm tra sĩ số từng lớp.

## 8. Danh sách chờ và các mốc thời gian liên quan

Danh sách chờ không phải danh sách chính thức mở rộng. Cần xác định thứ tự chờ, thời hạn nhận suất và sự kiện làm chuyển trạng thái.

Ví dụ một chính sách có thể yêu cầu sinh viên xác nhận trong 30 phút. Nếu lời mời được gửi lúc 16:50 nhưng đợt đóng lúc 17:00, phải có câu trả lời từ trước:

- Thời hạn xác nhận bị cắt ở 17:00?
- Lời mời có hiệu lực đến 17:20 theo một khoảng nhận suất riêng?
- Suất được giữ hay vẫn có thể trao cho người khác?
- Người không phản hồi mất lượt hay chỉ bỏ lời mời hiện tại?

Nếu cho phép xác nhận sau mốc đăng ký chung, danh sách có thể chỉ chốt sau khi hết khoảng này, hoặc công bố dự thảo rồi chốt chính thức sau. Không vừa tuyên bố danh sách chính thức bất biến ở 17:00 vừa tự bổ sung người lúc 17:20 mà không có cơ chế phiên bản.

Trong chính sách không cho chuyển chờ sau hạn, suất trống phát sinh sau chốt không tự động trao cho người đầu hàng. Cơ sở cần quyết định mở đợt bổ sung hoặc duyệt ngoại lệ.

## 9. Sau chốt: điều chỉnh có kiểm soát, không xóa lịch sử

### 9.1. Phân loại nguyên nhân điều chỉnh

| Tình huống | Xử lý nghiệp vụ cần xem xét |
|---|---|
| Giao dịch thành công đúng hạn nhưng bị bỏ sót khi lập danh sách | Sửa sai kết quả chốt dựa trên bằng chứng giao dịch |
| Sinh viên xin học muộn | Xét đăng ký bổ sung theo thẩm quyền; không giả lập thời điểm trước hạn |
| Sinh viên rút sau hạn | Ghi quyết định rút, ngày hiệu lực và hệ quả học phí/kết quả theo chính sách |
| Lớp bị hủy hoặc thay lịch sau chốt | Lập phương án chuyển lớp/xử lý học vụ, thông báo các bên liên quan |
| Phúc khảo làm thay đổi điểm tiên quyết | Kiểm tra ngày hiệu lực và quyền xét bổ sung; không tự ghi danh |
| Công nhận tín chỉ mới được duyệt | Kiểm tra tác động đến yêu cầu học và đăng ký hiện có; không xóa lịch sử lần học |
| Đăng ký học lại/cải thiện không đúng diện | Xác minh chương trình và quy chế áp dụng, quyết định xử lý có căn cứ |

Một thay đổi có thể dẫn đến bản danh sách V2 cùng quyết định điều chỉnh. V1 vẫn giữ được để giải thích vì sao giảng viên đã nhận một danh sách khác trước đó.

### 9.2. Nội dung của một yêu cầu điều chỉnh

Tối thiểu cần mã lần đăng ký, bản chốt bị tác động, nội dung trước/sau, lý do, chứng cứ, người đề nghị, người duyệt và ngày hiệu lực.

Đơn vị đào tạo phải xác định hệ quả đối với:

- Sĩ số và nhóm học liên kết.
- Danh sách giảng dạy/điểm danh.
- Nghĩa vụ học phí, khoản đã thu và điều kiện hoàn nếu có.
- Điều kiện lập danh sách dự thi.
- Tải học và tiến độ của sinh viên.

Danh sách chốt là đầu vào cho tổ chức thi, không tự là danh sách đủ điều kiện thi. Nghỉ học, nghĩa vụ học phí hoặc điều kiện đánh giá quá trình có thể được xét ở bước khác nếu chính sách quy định.

## Sản phẩm mẫu: chốt suất cuối tại hạn đóng

### Dữ kiện

Cơ sở giả định **Học viện An Minh**, hệ đại học chính quy, áp dụng chính sách **AM-DKHP-2027.1** cho đợt D1 của kỳ **HK1-2027**:

- Hạn quyết định đăng ký/hủy thông thường: trước **17:00:00 ngày 15/08/2027**, múi giờ Asia/Ho_Chi_Minh.
- Căn cứ đúng hạn: quyết định nghiệp vụ đã được lưu bền vững; nhận yêu cầu hoặc bấm nút chưa đủ.
- Không chuyển danh sách chờ sang ghi danh sau hạn D1. Bổ sung sau chốt cần quyết định riêng.
- Đăng ký không phụ thuộc việc đã nộp học phí ở ngày chốt; hạn nộp phí là 25/08/2027.
- Lớp **CT201-01** mở học phần CT201, 3 tín chỉ; sức chứa 30, không có phê duyệt vượt.
- Sinh viên trong tình huống thuộc khóa K2025, áp dụng chương trình **CNTT-K2025-v2**. CT101 là tiên quyết; kết quả đạt CT101 hoặc tín chỉ được công nhận tương đương có hiệu lực được chấp nhận.
- Tất cả các sinh viên được nhắc bên dưới đã đạt tiên quyết, không trùng lịch, không vượt tín chỉ và đủ điều kiện học vụ.
- Trước sự kiện cuối, có 29 lần đăng ký hợp lệ; không có giao dịch hủy hay đổi lớp đang xử lý.

Các sự kiện trong cùng tình huống cần đối soát; thao tác tra cứu không tạo thêm lần đăng ký:

| Sự kiện | Dữ kiện |
|---|---|
| R030 của sinh viên SV030 | Quyết định ghi danh và cấp suất cuối đã lưu bền vững lúc 16:59:59.800; phản hồi đến thiết bị thất bại |
| R031 của sinh viên SV031 | Yêu cầu đến hệ thống lúc 17:00:00.050; chưa từng có quyết định hợp lệ trước hạn |
| W001 của sinh viên SV032 | Đứng đầu danh sách chờ trước hạn; chưa được chuyển sang ghi danh |
| Tra cứu lại R030 | SV030 tra cứu lúc 17:02; cùng mã yêu cầu, không phải đăng ký mới |
| Tình trạng phí | 5 trong 30 sinh viên ghi danh chưa nộp phí tại thời điểm chốt |

### Yêu cầu đối chiếu hồ sơ mẫu

1. Lập kết quả chốt và giải thích số lượng.
2. Xác định kết quả trả cho SV030, SV031 và SV032.
3. Có loại 5 sinh viên chưa nộp phí không?
4. Nếu ngày 16/08 một sinh viên được duyệt rút, có tự đưa SV032 vào thay không?
5. Những căn cứ nào cần lưu để giải quyết khiếu nại?

### Hồ sơ chốt đầu-cuối

Để định danh đầy đủ 29 lần đăng ký ban đầu trong sản phẩm giả định này, gán **E0 = {R001, R002, R003, R004, R005, R006, R007, R008, R009, R010, R011, R012, R013, R014, R015, R016, R017, R018, R019, R020, R021, R022, R023, R024, R025, R026, R027, R028, R029}**. Các mã này chỉ định danh tập hợp lệ đã nêu, không tạo thêm người hay suất. Giả định người có thẩm quyền của Học viện An Minh duyệt và công bố lúc **17:10 ngày 15/08/2027** sau khi đối soát không còn sai lệch; đây là mốc bổ sung của ví dụ, không đổi hạn nhận quyết định 17:00. Hồ sơ thực tế phải giữ đủ từng mã và bằng chứng quyết định của E0, không chỉ tên tập hay số tổng.

| Thành phần hồ sơ V1 | Giá trị/kết quả hoàn chỉnh |
|---|---|
| Mã bản chốt | AM-HK1-2027-D1-CT201-01-V1 |
| Phạm vi | Học viện An Minh; đại học chính quy; HK1-2027; D1; lớp CT201-01 của học phần CT201, 3 tín chỉ |
| Chính sách và chương trình | AM-DKHP-2027.1; nhóm K2025; CNTT-K2025-v2; điều kiện CT101 hoặc tín chỉ tương đương có hiệu lực |
| Căn cứ thời gian | Quyết định lưu bền vững trước 17:00:00 ngày 15/08/2027, Asia/Ho_Chi_Minh; bằng mốc là hết hạn |
| Tập ghi danh V1 | E1 = E0 ∪ {R030}; đúng 30 mã khác nhau; R030 có căn cứ 16:59:59.800 |
| Trường hợp không vào V1 | R031: từ chối hết hạn; W001: chưa có quyết định chuyển chờ sang ghi danh |
| Đối soát suất | 30/30; không vượt; không có hủy/đổi đang treo; số sai lệch ảnh hưởng danh sách còn mở bằng 0 |
| Tài chính và tổ chức thi | Giữ 5 nghĩa vụ chưa nộp đến hạn 25/08; không loại khỏi V1; điều kiện dự thi được xét riêng |
| Phê duyệt và công bố | Cán bộ đào tạo lập; người có thẩm quyền duyệt theo phân quyền; công bố V1 lúc 17:10 trong giả định này |
| Bằng chứng gắn hồ sơ | Danh sách từng mã E0, quyết định R030, kết quả R031, trạng thái W001, bộ chính sách và dấu phê duyệt |
| Phân phối | Giảng viên xem danh sách lớp; sinh viên xem kết quả cá nhân; tài chính xem căn cứ thu trong phạm vi quyền |

Luồng kết thúc bằng V1 đã công bố, không phải chỉ một số tổng. Khi SV030 tra cứu lúc 17:02, kết quả ghi danh đã tồn tại được trả lại dù V1 chưa công bố lúc đó. Nếu có quyết định rút hiệu lực ngày 16/08, danh sách vận hành phản ánh 29 người còn học và lịch sử vẫn giữ đủ 30 mã của V1; hồ sơ biến động hoặc V2 ghi căn cứ rút, không tự chuyển W001 vào thay.

**Ba lựa chọn thiết kế và lý do:**

1. Dùng tập mã lần đăng ký E1 thay cho số sinh viên tổng hợp để chứng minh chính xác ai chiếm suất; một lần thi lại không thể vô tình trở thành dòng ghi danh mới.
2. Tách hạn nhận quyết định, lúc tra cứu và lúc công bố để lỗi mạng hoặc thời gian tác vụ không làm thay đổi quyền học đã xác lập.
3. Tách bản chốt V1 khỏi danh sách vận hành và nghĩa vụ phí để điều chỉnh sau hạn không xóa chứng cứ, cũng không tự kích hoạt quyền dự thi hoặc hủy do chưa trả phí.

**Tiêu chí đối chiếu kết quả:** Với quyết định R030 đã lưu đúng hạn và còn đúng một suất, khi chốt D1 thì R030 thuộc E1 và sĩ số bằng 30. Với cùng mã yêu cầu được tra cứu sau hạn, khi trả kết quả thì giữ nguyên quyết định cũ, không thêm lần đăng ký. Với W001 chỉ mới đứng đầu hàng chờ, khi đóng D1 thì W001 không thuộc E1 vì chưa có quyết định chuyển trạng thái hợp lệ.

### Tự đối chiếu yêu cầu và nhánh ngoại lệ

<details>
<summary>Xem giải thích hồ sơ mẫu và trường hợp biên</summary>

- **Danh sách chính thức có 30 lần đăng ký:** 29 ban đầu cộng R030. R030 có quyết định lưu bền vững trước hạn và đã chiếm suất hợp lệ. Lỗi phản hồi không làm mất đăng ký.
- Tra cứu R030 phải trả lại kết quả ghi danh cũ. Không tạo R030 lần hai, không cấp thêm suất và không từ chối kết quả cũ chỉ vì tra cứu sau hạn.
- R031 bị từ chối do hết hạn. Không chỉ giải thích “hết chỗ”, vì trong tình huống này yêu cầu còn không thuộc thời gian được nhận.
- W001 không vào danh sách chính thức. Thứ tự chờ không đồng nghĩa quyền ghi danh khi chưa có quyết định chuyển trạng thái hợp lệ.
- Không loại 5 sinh viên chưa nộp phí: chính sách ví dụ cho nộp đến 25/08 và không dùng thanh toán làm điều kiện ghi danh tại ngày chốt. Theo dõi nghĩa vụ phí ở quy trình phù hợp.
- Việc rút ngày 16/08 tạo biến động sau chốt. Không tự thay bằng SV032 vì D1 không cho chuyển chờ sau hạn. Nếu có quyết định bổ sung, cập nhật bằng phiên bản và căn cứ mới.
- Chứng cứ gồm mã đợt/lớp/kỳ, AM-DKHP-2027.1, chương trình CNTT-K2025-v2, hạn và múi giờ, quyết định R030 cùng thời điểm lưu, kết quả R031, trạng thái W001, tập 30 mã lần đăng ký và phê duyệt bản chốt.

Giả sử thay đổi một dữ kiện: R030 chỉ có biên nhận vào cổng lúc 16:59:59.800 nhưng quyết định chỉ lưu lúc 17:00:00.100. Theo chính sách của tình huống, R030 **không đủ căn cứ đúng hạn**. Không áp kết quả “30 người” từ tình huống gốc sang nhánh mới này. Nếu hệ thống đã ghi nhận muộn trái chính sách, cần mở sai lệch để xử lý chứ không sửa thời gian cho khớp.

</details>

## 11. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây phải được cụ thể hóa bằng phiên bản chính sách của cơ sở trước khi dùng để nghiệm thu:

| Ca kiểm tra | Kết quả mong đợi |
|---|---|
| Quyết định hợp lệ lưu ngay trước hạn | Có trong phạm vi xét chốt theo quy tắc đã công bố |
| Sự kiện đúng bằng mốc đóng | Xử lý đúng quy ước bao gồm/không bao gồm, không phụ thuộc kênh thao tác |
| Phản hồi thất bại sau quyết định hợp lệ | Tra cứu thấy cùng kết quả và cùng mã lần đăng ký |
| Hai người tranh suất cuối | Không vượt sức chứa; truy được căn cứ người nhận suất |
| Hủy đúng hạn và đăng ký chờ cạnh tranh suất | Kết quả nhất quán theo thứ tự và quy tắc chuyển chờ đã duyệt |
| Đổi lớp trọn gói thất bại ở lớp đích | Không làm mất lớp nguồn trái cam kết nghiệp vụ |
| Còn yêu cầu chưa phân định | Hiển thị sai lệch/chưa chốt chính thức theo tiêu chí công bố |
| Chạy lại tác vụ chốt | Không nhân đôi danh sách, nghĩa vụ phí hoặc quyết định ghi danh |
| Sinh viên cùng học phần nhưng khác khóa | Dùng đúng chương trình và quy định áp dụng cho từng người |
| Phúc khảo/công nhận tín chỉ sau hạn | Không tự bổ sung; xét theo ngày hiệu lực và thẩm quyền |
| Gia hạn đã được duyệt | Giữ lịch sử hạn cũ, áp dụng đúng phạm vi và hạn mới |
| Điều chỉnh sau công bố | Có phiên bản, người duyệt, căn cứ và thông báo phù hợp |
| Quyền xem danh sách | Mỗi đối tượng chỉ thấy thông tin cần cho nhiệm vụ |

Không chỉ kiểm tra “file xuất đủ dòng”. Phải kiểm tra dữ liệu có cùng thời điểm chốt hay không, các trạng thái có bị lọc sai không và số lượng có khớp tới từng mã lần đăng ký không.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ khóa nút đăng ký trên web | Nhầm giao diện với quyền nghiệp vụ; kênh di động/cán bộ vẫn thêm người sau hạn | Áp cùng mốc và quyền trên mọi kênh, tách luồng ngoại lệ. Sai: web đóng nhưng tác vụ chờ vẫn ghi danh; đúng: tác vụ chờ cũng kiểm tra hạn riêng được duyệt |
| Lấy giờ bấm nút từ thiết bị sinh viên | Đồng hồ và độ trễ mạng không chứng minh quyết định đã tồn tại; kết quả giữa các kênh mâu thuẫn | Chọn sự kiện thời gian bền vững theo chính sách và lưu múi giờ. Sai: ảnh màn hình lúc 16:59 đủ suất; đúng: đối soát quyết định/biên nhận theo quy tắc đã công bố |
| Coi yêu cầu gửi thành công là đã có suất | Bỏ qua điều kiện học vụ và tranh suất cuối; hai người có thể cùng được hứa suất cuối | Tách biên nhận với quyết định ghi danh; kiểm tra bằng chứng cấp suất duy nhất. Tra cứu lại mã cũ trả quyết định cũ, không tạo lần đăng ký thứ hai |
| Gộp người chờ vào danh sách chính thức | Nhầm thứ tự chờ với quyền học; tăng sĩ số và căn cứ thu sai | Chỉ đưa mã đã chuyển sang ghi danh hợp lệ vào tập chốt; báo số chờ riêng. W001 còn chờ không được cộng vào 30 người |
| Xóa trạng thái đang xử lý khi đến hạn | Muốn làm sạch bảng nhưng mất bằng chứng của yêu cầu sát mốc | Đối soát từng mã thành có quyết định, bị từ chối hoặc sai lệch cần xử lý; giữ lịch sử và người phụ trách, chưa đủ căn cứ thì chưa công bố chính thức |
| Lấy quy chế mới nhất cho mọi khóa | Thiếu ánh xạ cơ sở, khóa, chương trình và điều khoản chuyển tiếp; xét sai học lại, tiên quyết hoặc công nhận tín chỉ | Gắn hồ sơ chốt với phiên bản áp dụng cho từng sinh viên. Sai: đổi toàn bộ sang chương trình v3; đúng: K2025 giữ v2 nếu chưa có quyết định chuyển hợp lệ |
| Đồng nhất ghi danh với đã trả phí hoặc đủ điều kiện thi | Trộn các quyết định có thời hạn khác nhau; loại nhầm người còn hạn trả phí hoặc tự cấp quyền thi | Giữ riêng trạng thái đăng ký, thanh toán và điều kiện thi; chỉ loại vì phí nếu đúng chính sách. Ví dụ An Minh giữ 5 người chưa nộp đến 25/08 |
| Sửa trực tiếp bản đã công bố | Không quản lý phiên bản; giảng viên và sinh viên không giải thích được danh sách cũ | Giữ V1, ghi yêu cầu điều chỉnh có trước/sau, ngày hiệu lực và phê duyệt; phát hành V2 hoặc biến động liên kết thay vì xóa tên khỏi V1 |
| Chạy lại tác vụ rồi tạo thêm phí | Nhầm lần chạy với kết quả nghiệp vụ; cùng lần đăng ký phát sinh nghĩa vụ trùng | Đối soát theo mã lần đăng ký và căn cứ thu; chạy lại cùng đầu vào phải trả cùng tập mã và không thêm nghĩa vụ đã có |
| Chỉ giữ số tổng mà không giữ tập mã | Mất khả năng truy nguồn; hai tập 30 người khác nhau vẫn báo cùng số | Lưu tập mã có thể tái dựng, kết quả loại trừ và chứng cứ từng quyết định. Nghiệm thu cả tập mã lẫn số lượng, không chỉ so số dòng xuất |

## Bài thực hành

Các bài dưới đây là **bốn tình huống độc lập**, không cộng dồn sĩ số hay thời điểm với sản phẩm mẫu. Mọi chính sách đều là giả định học tập.

### Bài 1. Lọc tập chốt theo trạng thái và thời hạn

**Đầu vào:** Lớp GD110-02 của kỳ H1-2028 tại cơ sở Nam, chính sách NAM-DK-v1 cho khóa K2026 và chương trình GD-K2026-v1. Hạn là trước 12:00:00 ngày 10/01/2028, Asia/Ho_Chi_Minh, căn cứ quyết định đã lưu. Lớp có 3 suất, không vượt; tất cả người học đủ tiên quyết, không trùng lịch và không vượt tải. Tập đầu vào chỉ gồm: A1 ghi danh lúc 11:55; A2 đã hủy hợp lệ lúc 11:58; A3 đang chờ chưa chuyển; A4 có quyết định ghi danh đúng 12:00:00. Phí không phải điều kiện ghi danh tại mốc này.

**Đầu ra:** Lập bảng bốn mã với quyết định đưa vào/loại ra và lý do; nêu tập chốt, số ghi danh và số chờ. A4 là quyết định ghi danh phát sinh trái hạn, nên phải nêu cả cách xử lý sai lệch trước công bố.

### Bài 2. Đối soát tranh suất cuối và yêu cầu lặp

**Đầu vào:** Lớp GD220-01, cơ sở Bắc, kỳ H2-2028, chính sách BAC-DK-v2 cho K2026, chương trình GD-K2026-v2. Lớp có 10 suất, trước sự kiện có 9 mã ghi danh hợp lệ và không có hủy; mọi điều kiện học vụ đã đạt. Hạn quyết định lưu bền vững là trước 16:00 ngày 20/05/2028, Asia/Ho_Chi_Minh. B10 nhận quyết định ghi danh và suất thứ 10 lúc 15:59:59.700 nhưng mất phản hồi; B11 nhận quyết định chờ lúc 15:59:59.800 vì hết suất. B10 tra cứu lại cùng mã lúc 16:02. Không chuyển chờ sau hạn; phí không ảnh hưởng ghi danh.

**Đầu ra:** Lập kết quả cho B10, B11 và lần tra cứu; tính số người chiếm suất và viết hai tiêu chí kiểm chứng rằng tác vụ chốt chạy lại không cấp trùng suất hoặc tạo lần đăng ký mới.

### Bài 3. Chọn chính sách và xử lý căn cứ đến sau hạn

**Đầu vào:** Cơ sở Đông đóng nhận quyết định đăng ký lớp MH300-01 kỳ H1-2028 tại mốc 18:00 ngày 01/08/2028, Asia/Ho_Chi_Minh. Chính sách DONG-DK-v4 yêu cầu quyết định đăng ký lưu trước mốc này và bằng chứng đủ điều kiện có hiệu lực, được ghi nhận trong hồ sơ trước hạn; bổ sung sau hạn chỉ bằng quyết định riêng, không vượt sĩ số. Trước khi xét C1 và C2 còn hai suất; không có trùng lịch hay vượt tải. C1 thuộc K2024, chương trình CT-K2024-v1 chỉ yêu cầu MH100; C1 đạt MH100 và có quyết định đăng ký hợp lệ lưu lúc 17:50. C2 thuộc K2025, CT-K2025-v2 yêu cầu MH100 và MH200; C2 đạt MH100, chưa có MH200 trong hồ sơ trước hạn, mới nộp yêu cầu chờ duyệt ngoại lệ lúc 17:55. Ngày 02/08, C2 được duyệt công nhận MH200 với ngày hiệu lực 01/08; hồ sơ chưa có quyết định bổ sung đăng ký. Phí không phải điều kiện tại mốc chốt.

**Đầu ra:** Xác định C1/C2 có vào V1 không, phân biệt ngày hiệu lực công nhận với thời điểm ghi nhận căn cứ và quyền ghi danh; lập tối thiểu bốn trường cần có trong hồ sơ xét bổ sung C2.

### Bài 4. Thiết kế hồ sơ chốt và điều chỉnh sau công bố

**Đầu vào:** Cơ sở Tây, lớp NN120-03, kỳ H2-2028, K2027, chương trình NN-K2027-v1, chính sách TAY-DK-v3. Lớp có 20 suất, không vượt. V1 đã công bố gồm đúng 20 mã D01 đến D20; mọi mã đều có quyết định hợp lệ trước 17:00 ngày 30/06/2028, Asia/Ho_Chi_Minh, đủ điều kiện học vụ. W01 đứng đầu danh sách chờ, không có quyền chuyển sau hạn. Ngày 01/07, người có thẩm quyền duyệt D20 rút hiệu lực cùng ngày; chính sách cho hoàn 50% khoản phí 2.000.000 đồng đã thu của D20 và không tự chuyển chờ. Không có biến động khác; không xét quyền dự thi trong lần điều chỉnh này.

**Đầu ra:** Lập hồ sơ biến động từ V1 sang V2 gồm tập mã, sĩ số, căn cứ rút, ngày hiệu lực, quyền xem và xử lý học phí; tính số hoàn. Viết ba tiêu chí nghiệm thu bảo đảm giữ V1, không tự nhận W01 và không ghi hoàn trùng khi xử lý lại cùng quyết định.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** A1 vào danh sách vì quyết định ghi danh hợp lệ đã lưu trước hạn; A2 loại vì đã hủy trước hạn; A3 chỉ thuộc tập chờ; A4 không đủ điều kiện thời gian vì bằng mốc không phải trước mốc. Tập chốt đề xuất là {A1}, ghi danh 1, chờ 1. Phải mở sai lệch A4, lưu quyết định phát sinh sai và kết quả xử lý có thẩm quyền; không công bố chính thức khi sai lệch ảnh hưởng danh sách chưa được giải quyết, cũng không sửa thời gian A4 cho thành đúng hạn.
2. **Bài 2:** B10 ghi danh và tra cứu trả lại chính kết quả đó; B11 ở chờ vì không nhận suất. Tổng chiếm suất bằng 9 + 1 = 10, không phải 11 hay 12. Tiêu chí thứ nhất: với cùng tập quyết định và mốc, chạy lại vẫn chọn đúng cùng 10 mã và giữ B11 ở chờ. Tiêu chí thứ hai: tra cứu B10 sau hạn không sinh mã đăng ký hay quyết định cấp suất mới; đối soát chỉ thấy một suất cho B10. Đây là kiểm chứng kết quả nghiệp vụ, không phải lấy số lần gửi thông báo làm số ghi danh.
3. **Bài 3:** C1 vào V1 theo CT-K2024-v1 vì đủ MH100 và có quyết định trước hạn; không áp yêu cầu MH200 của K2025 cho C1. C2 không vào V1 vì trước hạn chưa đủ hồ sơ theo DONG-DK-v4 và chưa có quyết định ghi danh; nộp đơn không phải được duyệt. Ngày hiệu lực công nhận 01/08 không biến quyết định được ghi nhận ngày 02/08 thành căn cứ đã có trước hạn, cũng không tự cấp suất. Hồ sơ bổ sung cần mã C2/lớp/kỳ, phiên bản chương trình và chính sách, quyết định công nhận kèm ngày hiệu lực và thời điểm ghi nhận, bản V1 bị tác động, lý do bổ sung, kiểm tra suất/lịch/tải học và người duyệt. Chỉ đưa vào danh sách vận hành khi có quyết định bổ sung hợp lệ và phát hành biến động/V2 có liên kết.
4. **Bài 4:** Giữ nguyên V1={D01 đến D20}; V2 hiệu lực 01/07 gồm {D01 đến D19}, sĩ số 19/20. Hồ sơ ghi mã quyết định rút D20, trước/sau, lý do, người duyệt, ngày hiệu lực, V1 nguồn và V2 đích. Khoản hoàn bằng 2.000.000 × 50% = 1.000.000 đồng; ghi nghĩa vụ hoàn liên kết khoản đã thu, không coi đề xuất hoàn là tiền đã trả. Giảng viên xem danh sách V2 phục vụ lớp, D20 xem kết quả rút/hoàn của mình, tài chính xem căn cứ hoàn; không phát tán tình trạng tài chính cho cả lớp. Ba tiêu chí: truy lại V1 vẫn đủ 20 mã; V2 có 19 mã và không có W01; xử lý lại cùng quyết định rút chỉ có một nghĩa vụ hoàn 1.000.000 đồng. Những điều này giữ lịch sử, quyền nhận suất và số tiền nhất quán.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mốc khóa nhận đăng ký và mốc công bố danh sách có thể khác nhau mà không phải gia hạn?
2. Một lần đăng ký trong lớp có tự tương ứng với một lần thi và một quyền dự thi hay không? Vì sao?
3. Nếu hai bản chốt đều ghi 30 người, điều đó đã chứng minh danh sách giống nhau chưa?
4. Chính sách lấy thời điểm tiếp nhận bền vững trước hạn khác chính sách lấy quyết định lưu trước hạn ở quyền xử lý sau hạn như thế nào?
5. Tại sao cùng một kết quả phúc khảo hoặc công nhận tín chỉ lại không luôn dẫn đến cùng quyết định đăng ký cho hai khóa?
6. Nếu công bố hợp lệ nhưng một sinh viên chưa nhận thông báo, có nên tự hủy lần đăng ký của người đó không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đóng nhận quyết định mới bảo vệ ranh giới quyền đăng ký; đối soát, lập hồ sơ và phê duyệt có thể diễn ra sau đó. Nếu không nhận thêm quyết định thông thường ngoài quy tắc đã công bố thì công bố muộn hơn không tự là gia hạn.
2. Không. Lần đăng ký ghi nhận quan hệ học với lớp, còn lần thi và điều kiện dự thi có tổ chức, căn cứ và thời hạn riêng; học lại hay thi lại không được gộp mất lịch sử.
3. Chưa. Hai tập khác nhau vẫn có thể cùng 30 phần tử; phải so từng mã lần đăng ký, trạng thái và căn cứ của cùng một phạm vi/mốc.
4. Theo tiếp nhận bền vững, yêu cầu đủ căn cứ trước hạn có thể tiếp tục được xét sau hạn theo thứ tự và giới hạn đã duyệt, nhưng chưa được hứa suất. Theo quyết định lưu trước hạn, biên nhận đúng hạn nhưng quyết định muộn không đủ căn cứ thuộc đợt; không được trộn hai cách để ưu tiên một người.
5. Mỗi khóa có chương trình, quan hệ tiên quyết, quy tắc học lại và chính sách hiệu lực riêng. Phải xét nội dung được công nhận, ngày hiệu lực, thời điểm có căn cứ và quyền bổ sung; kết quả học tập thay đổi không tự tạo quyết định ghi danh.
6. Không tự hủy. Ghi và xử lý lỗi gửi thông báo; hiệu lực theo quyết định công bố và chính sách. Chỉ áp dụng điều kiện xác nhận riêng nếu điều kiện đó đã được quy định và xử lý đúng thẩm quyền, không suy từ việc chưa mở tin.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Xác định đủ cơ sở, hệ đào tạo, kỳ, đợt, lớp học phần và mã phiên bản bản chốt; không dùng tên học phần thay mã lớp.
- [ ] Đối chiếu chương trình theo khóa, phiên bản chính sách và điều khoản chuyển tiếp cho từng nhóm sinh viên.
- [ ] Ghi rõ mốc, múi giờ, quy ước bằng mốc và sự kiện tính đúng hạn; các kênh áp cùng quy tắc.
- [ ] Đối soát yêu cầu mất phản hồi, gửi lặp và đang xử lý; mọi sai lệch ảnh hưởng danh sách đã có kết luận trước công bố chính thức.
- [ ] Kiểm tra tiên quyết/song hành, lịch, tải tín chỉ, học lại và tín chỉ được công nhận theo thời điểm chính sách quy định.
- [ ] Khớp tập mã lần đăng ký với số ghi danh; tách chờ, hủy, từ chối và không nhầm lần thi với lần đăng ký.
- [ ] Chứng minh tranh suất cuối không cấp hai lần và sĩ số không vượt chỉ tiêu có hiệu lực; phần vượt được duyệt không bị cộng đôi.
- [ ] Kiểm tra nhóm lý thuyết/thực hành và đổi lớp trọn gói không để kết quả thành công một nửa trái cam kết.
- [ ] Chạy đối chiếu cùng đầu vào cho cùng tập kết quả; không thêm lần đăng ký, nghĩa vụ phí hoặc chuyển chờ khi xử lý lại.
- [ ] Lưu phê duyệt và quyền xem phù hợp; kết quả công bố không lộ dữ liệu học vụ/tài chính của người khác.
- [ ] Giữ V1 và hồ sơ trước/sau cho biến động sau chốt; phúc khảo, rút học hay công nhận tín chỉ không tự sửa mất lịch sử.
- [ ] Tách điều kiện nộp phí và dự thi khỏi ghi danh; chỉ áp hệ quả khi có căn cứ chính sách, thời hạn và thẩm quyền tương ứng.

## 13. Kết luận

Chốt danh sách đăng ký là xác lập một kết quả học vụ có thời điểm, phạm vi, chính sách và người chịu trách nhiệm rõ ràng. Kết quả đúng phải giữ được giao dịch hợp lệ ở ranh giới, không trao trùng suất, không biến danh sách chờ thành ghi danh và không áp nhầm chương trình giữa các khóa.

Sau chốt, dữ liệu vẫn có thể thay đổi theo quyết định hợp lệ. Điều cần giữ là **bản chốt gốc, lịch sử điều chỉnh và căn cứ của từng lần đăng ký**, để giảng dạy, tài chính, tổ chức thi và sinh viên cùng sử dụng một sự thật nghiệp vụ có thể kiểm chứng.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra cứu nội dung về tổ chức đào tạo theo tín chỉ, đăng ký học tập, đánh giá và công nhận kết quả học tập; đối chiếu văn bản sửa đổi và quy chế cụ thể của cơ sở trước khi áp dụng. Cổng chính thức: https://moet.gov.vn/.
2. **European Commission — ECTS Users' Guide 2015.** Tra cứu phần tổ chức chương trình, course catalogue, ghi nhận và công nhận tín chỉ để xác định thông tin học phần/chương trình làm căn cứ đăng ký; không dùng hướng dẫn này để suy ra hạn đóng hay thứ tự ưu tiên riêng của cơ sở Việt Nam. Cổng giáo dục chính thức: https://education.ec.europa.eu/.
3. **1EdTech Consortium — Edu-API Specification.** Tra cứu mô hình thông tin giáo dục, tổ chức, kỳ học, lớp tổ chức và enrollment khi đối chiếu danh sách giữa hệ thống quản lý đào tạo và hệ thống phục vụ giảng dạy; đặc tả trao đổi dữ liệu không thay thế quyết định học vụ hay quy tắc tranh suất. Cổng đặc tả chính thức: https://www.1edtech.org/.

Các nguồn cung cấp khung đối chiếu, không ấn định hạn 17:00, sức chứa 30 hay quy tắc tài chính của ví dụ An Minh. Bộ chính sách có thẩm quyền theo cơ sở, khóa và chương trình mới quyết định các tham số đó.

