# Năm học, kỳ học, đợt học và thời gian đào tạo

> **Trọng tâm bài học:** tách năm học, kỳ học, đợt học, cửa sổ nghiệp vụ và các đồng hồ đào tạo để kiểm chứng đúng thời điểm một hành động được phép. **Nguyên tắc cốt lõi:** mọi kết luận phải dựa trên chương trình áp dụng cho khóa, chính sách của đúng cơ sở và phiên bản lịch đã dùng, không chỉ dựa vào nhãn “đang trong kỳ”.

## Mục tiêu học tập

- Phân biệt năm học, kỳ học, đợt học, khóa tuyển sinh và cửa sổ nghiệp vụ trong một lịch cụ thể.
- Thiết lập khoảng thời gian có múi giờ, cận đầu/cận cuối và nguồn thời điểm tiếp nhận để kiểm tra yêu cầu ở ranh giới.
- Tính riêng thời gian lịch, thời gian học chủ động và hạn tối đa khi có quyết định tạm dừng chồng lấn.
- Kiểm chứng tiên quyết, trùng lịch, suất cuối và danh sách chờ theo chương trình của khóa và phiên bản chính sách xác định.
- Thiết kế kết quả kiểm tra có thể truy vết khi lịch, công nhận tín chỉ hoặc điểm phúc khảo thay đổi sau quyết định ban đầu.

## 1. Vì sao phải tách các loại thời gian?

Trong quản lý đào tạo, “đang học kỳ I” chưa đủ để quyết định một sinh viên có được đăng ký, có bị trùng lịch hay đã quá thời gian học hay chưa. Cần biết học kỳ nào, thuộc cơ sở nào, chương trình áp dụng cho khóa nào, đợt học nào và cửa sổ nghiệp vụ nào còn mở.

Bài này thuộc bối cảnh phân tích nghiệp vụ giáo dục và đào tạo của **BUSINESS_DOMAIN_EDUCATION**. Trọng tâm là cách tổ chức thời gian từ nhập học, triển khai chương trình, mở lớp và đăng ký đến thi, chốt điểm, thu học phí và xét tốt nghiệp. Không xem “một kỳ” là chiếc hộp duy nhất chứa tất cả hoạt động.

Các ngày, thời lượng và quy tắc dưới đây là **dữ liệu học tập giả định**, không phải quy định của mọi trường hoặc quy định pháp luật. Khi triển khai, phải thay bằng chính sách được cơ sở đào tạo xác nhận, có phiên bản và phạm vi áp dụng rõ ràng.

## 2. Từ vựng cần dùng đúng

| Khái niệm | Ý nghĩa nghiệp vụ | Không nên đồng nhất với |
|---|---|---|
| Năm học | Một khoảng tổ chức hoạt động học vụ, có mã và ngày bắt đầu, kết thúc do cơ sở xác định | Năm dương lịch hoặc năm học thứ mấy của một sinh viên |
| Kỳ học | Một kỳ quản lý đào tạo, thường dùng để mở lớp, đăng ký, tổng hợp kết quả và xử lý học vụ | Đúng sáu tháng, một đợt học hoặc một lần đóng học phí |
| Đợt học | Một khoảng triển khai giảng dạy được cơ sở gọi và quản lý như một đợt, chẳng hạn đợt ngắn hoặc đợt tăng tốc | Đợt tuyển sinh, đợt đăng ký, đợt thu tiền hoặc đợt thi |
| Lịch học vụ | Tập mốc và khoảng thời gian của năm, kỳ, đợt cùng các cửa sổ nghiệp vụ | Thời khóa biểu từng buổi |
| Thời khóa biểu | Các buổi học cụ thể theo lớp học phần, nhóm thực hành, phòng, giảng viên và thời gian | Toàn bộ lịch học vụ |
| Khóa tuyển sinh | Nhóm người học được cơ sở quản lý theo một đợt/niên khóa tuyển sinh | Kỳ hiện tại, năm học hiện tại hoặc số năm đã học |
| Chương trình áp dụng | Phiên bản chương trình được gán cho hồ sơ đào tạo của người học, thường căn cứ khóa và quyết định áp dụng | Bản chương trình mới nhất đang có |
| Học phần | Đơn vị học thuật trong danh mục/chương trình: mã, tín chỉ, nội dung, điều kiện liên quan | Một lớp cụ thể đang mở |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong bối cảnh kỳ/đợt cụ thể | Học phần trong danh mục |
| Lần đăng ký | Giao dịch ghi nhận một người học đăng ký một lớp học phần, với trạng thái và thời điểm riêng | Bản thân học phần hoặc lần thi |
| Lần thi | Một lần người học được bố trí/dự một kỳ đánh giá theo quy định | Một lần đăng ký học lại |
| Thời gian đào tạo | Các giới hạn, kế hoạch và thời gian thực tế gắn với hồ sơ đào tạo | Chỉ số học kỳ đã đi qua |

**Điểm phân biệt quan trọng:** một sinh viên có thể có hai lần đăng ký cùng học phần ở hai lớp thuộc hai kỳ khác nhau; trong một lần đăng ký có thể có nhiều lần thi nếu chính sách cho phép. Thi lại không mặc nhiên tạo thêm lần đăng ký, còn học lại không được ghi bằng cách sửa đè lần đăng ký cũ.

“Năm thứ hai” cũng cần định nghĩa. Cơ sở có thể xác định theo thời gian từ nhập học, số tín chỉ tích lũy hoặc tiêu chí khác. Không tự suy ra năm thứ hai chỉ vì đã sang năm học thứ hai.

## 3. Cấu trúc lịch: có phân cấp nhưng không phải mọi thứ đều lồng nhau

Một cấu trúc phổ biến là:

```mermaid
flowchart TD
    CS["Cơ sở đào tạo"] --> LH["Lịch học vụ của phạm vi đào tạo"]
    LH --> NH["Năm học"]
    NH --> K1["Kỳ học I"]
    NH --> K2["Kỳ học II"]
    NH --> KB["Kỳ bổ sung nếu có tổ chức"]
    K1 --> DT["Đợt học thường"]
    K1 --> DA["Đợt học ngắn A"]
    K1 --> DB["Đợt học ngắn B"]
    K1 --> DK["Cửa sổ đăng ký liên kết với kỳ"]
```

Sơ đồ có chín đối tượng lịch/phạm vi và một cửa sổ liên kết. Cạnh tới cửa sổ đăng ký thể hiện đối tượng áp dụng, **không** có nghĩa cửa sổ phải nằm trong khoảng kỳ; các cạnh còn lại minh họa mô hình phân cấp phổ biến dưới đây.

Đây là mô hình minh họa, không phải cấu trúc bắt buộc. Một trường có thể có lịch riêng cho cơ sở, hình thức đào tạo hoặc chương trình. Hai chương trình trong cùng trường không nhất thiết nghỉ hè, thi hoặc bắt đầu kỳ cùng ngày.

Cần quyết định rõ:

- Kỳ học có bắt buộc nằm trọn trong năm học được gán không?
- Đợt học có bắt buộc nằm trọn trong một kỳ không?
- Lớp kéo dài qua ranh giới kỳ được phép không; nếu có thì kỳ nào sở hữu đăng ký, kết quả và nghĩa vụ liên quan?
- Kỳ bổ sung là kỳ độc lập, hay chỉ là một đợt thuộc kỳ chính?
- Hai đợt được phép chồng lấn không?
- Lịch nào được ưu tiên nếu người học đăng ký lớp của chương trình hoặc cơ sở khác?

Nếu cơ sở yêu cầu quan hệ lồng nhau, hệ thống phải kiểm tra điều kiện bao chứa. Nếu cơ sở cho phép ngoại lệ, cần mô hình quan hệ và trách nhiệm quản lý rõ ràng, không chỉ bỏ kiểm tra ngày.

### Các cửa sổ nghiệp vụ không phải kỳ hay đợt học

Đăng ký học phần có thể mở **trước khi năm học bắt đầu**. Phúc khảo có thể hoàn thành sau ngày kết thúc giảng dạy. Hạn học phí có thể chia thành nhiều đợt trong cùng kỳ.

Do đó, nên mô hình riêng các cửa sổ:

- Đăng ký chính thức, điều chỉnh, rút học phần.
- Nộp hồ sơ, duyệt và công bố công nhận tín chỉ.
- Thi, nhập điểm, công bố điểm, nộp đơn phúc khảo.
- Thu học phí, gia hạn và đối soát.
- Nhận hồ sơ, kiểm tra và quyết định tốt nghiệp.

Mỗi cửa sổ liên kết đến kỳ, lớp hoặc đối tượng nghiệp vụ phù hợp; không cần tất cả đều nằm trong khoảng giảng dạy.

## 4. Định nghĩa một khoảng thời gian cho nhất quán

### 4.1. Phân biệt ngày học vụ và thời điểm giao dịch

“Ngày bắt đầu học kỳ” có thể chỉ là một ngày trên lịch. “Hạn cuối đăng ký” cần là thời điểm chính xác có múi giờ.

| Dữ liệu | Cách diễn đạt cần có |
|---|---|
| Ngày tổ chức | Ngày địa phương, ví dụ 2026-09-14 |
| Thời điểm đóng cửa sổ | Ví dụ 2026-09-21T00:00:00+07:00 |
| Lịch lặp hằng tuần | Thứ, giờ địa phương, múi giờ, ngày bắt đầu/kết thúc, ngày nghỉ và buổi bù |
| Thời điểm một quyết định có hiệu lực | Ngày hoặc thời điểm theo quy định cụ thể |
| Thời điểm hệ thống ghi nhận quyết định | Thời điểm lưu giao dịch, không thay thế ngày hiệu lực |

Một hồ sơ nhập học có thể được ghi vào hệ thống ngày 05/09 nhưng quyết định nhập học có hiệu lực ngày 01/09. Không được tùy tiện dùng ngày tạo bản ghi làm ngày bắt đầu tính thời gian đào tạo.

### 4.2. Quy ước đầu bao gồm, cuối không bao gồm

Một lựa chọn kỹ thuật dễ kiểm chứng là dùng khoảng **[bắt đầu, kết thúc)**:

```text
Được đăng ký khi:
opensAt <= thời_điểm_nhận_yêu_cầu < closesAt

Hai khoảng có giao nhau khi:
startA < endB và startB < endA
```

Với hạn đóng là 2026-09-21 lúc 00:00, yêu cầu nhận đúng thời điểm đó đã ngoài cửa sổ. Giao diện nên nói “trước 00:00 ngày 21/09”, tránh chỉ ghi “hạn 21/09” gây hiểu khác nhau.

Không cần lưu một giá trị kiểu “23:59:59.999” để giả lập cuối ngày. Chuyển ngày cuối được phép thành đầu ngày kế tiếp theo múi giờ đã chọn.

Điều kiện giao nhau của khoảng kỳ hoặc đợt **không đủ** kết luận trùng lịch học. Trùng lịch cần so sánh các buổi thực tế, kể cả nhóm thực hành, lịch bù và lịch thi nếu quy định yêu cầu.

## 5. Một kỳ có nhiều mốc và nhiều trạng thái

Một kỳ thường có các mốc khác nhau:

1. Công bố lịch và danh mục lớp.
2. Mở đăng ký.
3. Bắt đầu giảng dạy.
4. Kết thúc điều chỉnh.
5. Hết hạn rút học phần.
6. Kết thúc giảng dạy.
7. Tổ chức đánh giá cuối kỳ.
8. Công bố và chốt kết quả.
9. Tổng hợp học vụ, tài chính và dữ liệu báo cáo.

Đây là danh sách cần phân tích, không phải thứ tự cứng cho mọi chương trình. Chẳng hạn, một đợt ngắn có thể thi xong khi một đợt khác vẫn đang học.

### Trạng thái kỳ không thay thế trạng thái từng quy trình

Có thể dùng vòng đời kỳ như:

```text
DỰ_THẢO → ĐÃ_CÔNG_BỐ → ĐANG_TRIỂN_KHAI → ĐÃ_KẾT_THÚC → ĐÃ_ĐÓNG
```

Nhưng “đang triển khai” không cho biết đăng ký còn mở hay không. Nên theo dõi riêng trạng thái đăng ký, nhập điểm và các tiến trình khác.

- **Đã kết thúc:** khoảng hoạt động chính kết thúc theo lịch, nhưng có thể còn xử lý kết quả.
- **Đã đóng:** dữ liệu thông thường bị khóa theo phạm vi xác định.
- **Điều chỉnh sau đóng:** cần quyền, lý do, quyết định và dấu vết; không âm thầm mở lại toàn bộ kỳ.

Một quyết định phúc khảo sau khi đóng kỳ phải cập nhật kết quả bằng nghiệp vụ điều chỉnh được phép. Không chuyển ngày phúc khảo về trước để vượt khóa, cũng không tạo kỳ mới chỉ để chứa điểm sửa.

## 6. Thời gian đào tạo là nhiều “đồng hồ” khác nhau

### 6.1. Các đại lượng cần tách

| Đại lượng | Câu hỏi nó trả lời |
|---|---|
| Thời lượng thiết kế của chương trình | Theo cấu trúc chuẩn, chương trình dự kiến kéo dài bao lâu? |
| Kế hoạch học tập chuẩn của khóa | Học phần nào dự kiến được bố trí ở kỳ nào? |
| Kế hoạch cá nhân | Với kết quả và điều kiện hiện tại, người học dự kiến hoàn thành lúc nào? |
| Thời gian lịch đã trôi qua | Bao lâu từ mốc bắt đầu được quy định tới ngày đánh giá? |
| Thời gian được tính vào đào tạo | Khoảng nào được tính, khoảng nào được loại trừ theo chính sách? |
| Giới hạn tối đa | Sau mốc nào cần xử lý hết thời gian hoặc xin gia hạn nếu được phép? |
| Thời gian thực tế hoàn thành | Người học đã đạt điều kiện nào và được xác nhận ở thời điểm nào? |

Sinh viên vượt tiến độ có thể hoàn thành sớm hơn kế hoạch chuẩn. Sinh viên học lại có thể hoàn thành muộn hơn. Cả hai trường hợp đều không tự làm thay đổi phiên bản chương trình được áp dụng.

### 6.2. Mốc bắt đầu không được suy đoán

Cơ sở cần xác định mốc tính theo quyết định nào: nhập học có hiệu lực, bắt đầu khóa, tiếp nhận chuyển trường, hay mốc khác.

Với người học chuyển đến, chuyển chương trình, nhập học lại hoặc có hai chương trình, cần xác định:

- Hồ sơ đào tạo nào là đối tượng tính?
- Khoảng đã học trước đây có được tính không?
- Quyết định nào điều chỉnh mốc hoặc thời gian còn lại?
- Công nhận tín chỉ chỉ giảm khối lượng phải học hay còn ảnh hưởng giới hạn thời gian?
- Các chương trình tính thời gian độc lập hay dùng một giới hạn chung?

Không dùng tuổi tài khoản, ngày tạo mã sinh viên hoặc số học kỳ có dữ liệu để thay thế các câu trả lời này.

### 6.3. Bảo lưu, tạm dừng và gia hạn

Không mặc định mọi khoảng tạm dừng đều được trừ khỏi giới hạn tối đa. Có thể có nhiều cơ chế tùy loại quyết định và phiên bản chính sách:

- Khoảng tạm dừng vẫn tính vào thời gian lịch tối đa.
- Khoảng được phê duyệt được loại khỏi một đồng hồ nhất định.
- Chỉ một số lý do được loại trừ.
- Gia hạn được quyết định riêng, không phát sinh tự động từ việc tạm dừng.

Nếu tính thời gian được loại trừ, phải hợp nhất các khoảng bị chồng lấn trước khi cộng. Hai quyết định cùng bao phủ một tháng không tạo thành hai tháng miễn tính.

Công thức khái quát, chỉ dùng khi đúng chính sách của cơ sở:

```text
Thời gian tính vào đào tạo
= độ dài khoảng theo dõi
  - độ dài hợp của các khoảng được phép loại trừ trong khoảng đó
```

Độ dài được tính theo ngày, tháng lịch hay đơn vị khác phải được quy định. “Bốn năm” không nên được đổi cứng thành 1.460 ngày nếu cơ sở định nghĩa theo năm lịch.

### 6.4. Đạt tín chỉ không đồng nghĩa đã tốt nghiệp

Cần phân biệt thời điểm:

- Hoàn thành học phần cuối.
- Kết quả cuối cùng được chốt.
- Hoàn tất điều kiện khác của chương trình.
- Được đưa vào danh sách xét.
- Có quyết định công nhận tốt nghiệp.

Chính sách của cơ sở phải xác định mốc nào được dùng khi kiểm tra giới hạn đào tạo. Người học có thể đạt điều kiện vào cuối kỳ nhưng nhận quyết định ở đợt xét tiếp theo. Không tự coi ngày ký quyết định là ngày hoàn thành học tập, hoặc ngược lại.

## 7. Phiên bản lịch, chương trình và chính sách

Ba thứ dễ bị nhầm nhưng cần quản lý riêng:

1. **Chương trình áp dụng:** cấu trúc học phần, số tín chỉ, điều kiện tiên quyết, quy tắc tương đương/thay thế.
2. **Chính sách học vụ áp dụng:** thời gian đào tạo, hạn đăng ký, xử lý học lại, điều kiện xét và cách áp dụng theo khóa.
3. **Phiên bản lịch học vụ:** ngày cụ thể của từng năm, kỳ và đợt; các lần đổi lịch được duyệt.

Một khóa có thể dùng chương trình phiên bản 2026 nhưng lịch kỳ được điều chỉnh vào năm 2027. Việc đổi lịch không mặc nhiên đổi chương trình hoặc chính sách tính giới hạn.

### Phạm vi và thời điểm áp dụng

Một quy tắc cần có ít nhất:

- Cơ sở đào tạo và đơn vị ban hành.
- Mã, phiên bản, quyết định hoặc nguồn xác nhận.
- Phạm vi: chương trình, hình thức, cơ sở, khóa hay nhóm được chỉ định.
- Ngày ban hành, ngày hiệu lực và quy định chuyển tiếp nếu có.
- Cách lựa chọn quy tắc cho hồ sơ đã tồn tại.
- Thẩm quyền và cơ chế xử lý ngoại lệ.

“Có bản mới” không có nghĩa “áp bản mới cho mọi người”. Nếu hai quy tắc cùng khớp mà chưa có thứ tự ưu tiên được xác nhận, hệ thống không nên tự chọn theo bản ghi cập nhật gần nhất.

### Lưu được lý do của một quyết định quá khứ

Ví dụ: ngày 02/09, một lần đăng ký bị từ chối vì chưa có tín chỉ tiên quyết được công nhận. Ngày 04/09, quyết định công nhận có hiệu lực.

Cần lưu cả thời điểm hiệu lực và thời điểm hệ thống biết quyết định đó. Cơ sở phải quy định có cho xét lại yêu cầu cũ không. Không tự sửa lịch sử từ chối thành “đã đủ điều kiện từ đầu” chỉ vì dữ liệu hiện tại đã thay đổi.

Với mỗi kết quả kiểm tra quan trọng, nên truy được hồ sơ đào tạo, chương trình, chính sách, phiên bản lịch, thời điểm đánh giá và căn cứ đã dùng.

## 8. Mô hình thông tin tối thiểu

Đây là mô hình khái niệm, không bắt buộc triển khai thành từng bảng độc lập.

| Đối tượng | Thông tin thời gian và liên kết cần lưu |
|---|---|
| Lịch học vụ | Cơ sở, phạm vi, múi giờ, phiên bản, trạng thái công bố |
| Năm học | Mã nội bộ, nhãn hiển thị, khoảng bắt đầu/kết thúc, lịch sở hữu |
| Kỳ học | Mã kỳ, năm học sở hữu, loại kỳ, khoảng hành chính, trạng thái |
| Đợt học | Mã đợt, kỳ hoặc quan hệ được duyệt, khoảng triển khai, phạm vi |
| Cửa sổ nghiệp vụ | Loại hành động, đối tượng áp dụng, thời điểm mở/đóng, phiên bản và ngoại lệ |
| Khóa và chương trình áp dụng | Khóa, phiên bản chương trình, quyết định gán, thời gian hiệu lực |
| Hồ sơ đào tạo | Người học, chương trình áp dụng, mốc bắt đầu, tình trạng, giới hạn và quyết định liên quan |
| Quyết định thay đổi tiến trình | Loại, lý do, thời điểm hiệu lực, khoảng ảnh hưởng, tác động đến từng đồng hồ |
| Lớp học phần | Học phần, kỳ/đợt, các buổi học và thi, trạng thái mở, sức chứa |
| Lần đăng ký | Hồ sơ đào tạo, lớp, thời điểm yêu cầu/xác nhận, trạng thái, căn cứ kiểm tra |
| Lần thi | Liên kết đối tượng dự thi phù hợp, đợt thi, thời gian, kết quả và trạng thái |
| Công nhận tín chỉ | Học phần/khối lượng được công nhận, chương trình đích, ngày hiệu lực, quyết định |
| Điều chỉnh kết quả | Kết quả trước/sau, quyết định phúc khảo, hiệu lực và thời điểm ghi nhận |

### Ràng buộc cần có

- Mã năm/kỳ phải duy nhất trong phạm vi đã xác định; nhãn “Kỳ I” không phải khóa định danh toàn hệ thống.
- Mọi khoảng có đầu trước cuối; khoảng hiệu lực và quy tắc ngoại lệ được kiểm tra riêng.
- Quan hệ kỳ, đợt, lớp không được mồ côi hoặc trỏ nhầm cơ sở/phạm vi.
- Chỉ áp điều kiện bao chứa nếu mô hình của cơ sở thật sự yêu cầu nó.
- Phiên bản lịch đã công bố không được sửa mà mất lịch sử.
- Việc thay đổi ngày kỳ không tự dịch tất cả hạn đăng ký, hạn tiền và lịch thi, trừ khi có quy tắc được duyệt.
- Một người học không có hai trạng thái đào tạo loại trừ nhau trong cùng khoảng nếu chính sách không cho phép.
- Kiểm tra công nhận tín chỉ phải phân biệt đã nộp hồ sơ, đã duyệt và đã có hiệu lực.
- Không đếm số lần thi bằng số lần đăng ký hoặc ngược lại.

## 9. Sản phẩm mẫu: hồ sơ thời gian học vụ tại cơ sở giả định

### 9.1. Dữ kiện đã được xác định

**Cơ sở Minh An** là tên giả định. Phạm vi ví dụ là chương trình CNTT, hình thức toàn thời gian, khóa K2026. Múi giờ của lịch là Asia/Ho_Chi_Minh.

Chương trình **CT-CNTT-2026-v1** được gán cho khóa này. Chính sách **HV-MA-2026.1** được giả định có các quy tắc:

- Mốc bắt đầu hồ sơ: 01/09/2026.
- Thời lượng thiết kế: 48 tháng lịch; kế hoạch chuẩn kết thúc tại mốc 01/09/2030.
- Giới hạn: 72 tháng lịch, với hạn hoàn thành điều kiện học tập là **trước 00:00 ngày 01/09/2032**.
- Tạm dừng được duyệt được loại khỏi đồng hồ “thời gian học chủ động”, nhưng vẫn tính trong giới hạn 72 tháng lịch.
- Gia hạn chỉ có khi có quyết định riêng; ví dụ hiện chưa có quyết định gia hạn.
- Khi kiểm tra giới hạn, dùng ngày đạt đủ các điều kiện học tập đã được chốt; ngày ký quyết định tốt nghiệp được theo dõi riêng.
- Đăng ký cần có điều kiện tiên quyết đã được xác nhận tại thời điểm xác nhận lần đăng ký; không có cơ chế đăng ký có điều kiện trong ví dụ.
- Người được gọi từ danh sách chờ phải còn đủ điều kiện và còn trong thời gian được phép xác nhận.

Đây là bộ quy tắc giả định để tính thử; không được tái sử dụng như quy định chung.

### 9.2. Lịch học vụ phiên bản LH-2026-v1

| Thành phần | Khoảng hoặc mốc giả định |
|---|---|
| Năm học NH2026-2027 | [01/09/2026, 01/09/2027) |
| Kỳ HK1-2026 | [01/09/2026, 01/02/2027) |
| Đăng ký chính HK1 | [20/08/2026 08:00, 14/09/2026 00:00) |
| Điều chỉnh đăng ký HK1 | [14/09/2026 00:00, 21/09/2026 00:00) |
| Giảng dạy đợt thường | [14/09/2026, 21/12/2026) |
| Giảng dạy đợt ngắn A | [14/09/2026, 26/10/2026) |
| Giảng dạy đợt ngắn B | [26/10/2026, 07/12/2026) |
| Khoảng đánh giá cuối kỳ đợt thường | [21/12/2026, 11/01/2027) |
| Chốt kết quả thông thường | Trước 20/01/2027 00:00 |
| Đóng kỳ | 01/02/2027 00:00 |

Những khoảng chỉ ghi ngày được hiểu là đầu ngày địa phương; các thời điểm trong bảng đều cùng múi giờ đã nêu. Ngày thi cụ thể và các cửa sổ phúc khảo được công bố riêng theo lớp/đợt, không suy ra từ toàn bộ khoảng đánh giá.

Nhận xét:

- Đăng ký bắt đầu trước năm học: hợp lệ trong mô hình này vì cửa sổ được liên kết với kỳ, không bị ép nằm trong khoảng năm.
- Đợt A kết thúc đúng lúc đợt B bắt đầu: hai khoảng không giao nhau theo quy ước đã chọn.
- Đợt thường giao với cả A và B, nhưng chỉ có trùng lịch nếu buổi học/thi cụ thể xung đột.
- Kỳ HK1-2026 có phần diễn ra trong tháng 01/2027. Không được đổi mã kỳ chỉ vì đã sang năm dương lịch.
- Đóng kỳ sau chốt kết quả thông thường tạo khoảng xử lý tổng hợp; đây không phải quyền mặc định để đăng ký muộn.

### 9.3. Tính thời gian của một hồ sơ tạm dừng

Sinh viên An có quyết định tạm dừng trong khoảng **[01/02/2028, 01/08/2028)**, đúng sáu tháng lịch. Không có quyết định khác chồng lấn.

Đánh giá tại 01/09/2030:

| Đại lượng | Kết quả theo chính sách giả định |
|---|---|
| Thời gian lịch từ 01/09/2026 | 48 tháng |
| Thời gian tạm dừng được loại khỏi đồng hồ chủ động | 6 tháng |
| Thời gian học chủ động | 42 tháng |
| Mốc kết thúc kế hoạch chuẩn của khóa | Vẫn là 01/09/2030 |
| Hạn tối đa của hồ sơ | Vẫn trước 01/09/2032 |
| Kế hoạch cá nhân sau trở lại | Phải lập lại từ học phần còn thiếu và lịch lớp có thể học |

Không thể kết luận An chắc chắn tốt nghiệp ngày 01/03/2031 chỉ bằng cách cộng sáu tháng vào kế hoạch chuẩn. Một học phần bắt buộc có thể chỉ mở theo chu kỳ; điều kiện tiên quyết hoặc trùng lịch có thể làm tiến độ khác đi.

Ngược lại, không kết luận An đã quá hạn chỉ vì chưa hoàn thành đúng kế hoạch chuẩn. Mốc chuẩn và hạn tối đa là hai thông tin khác nhau.

### 9.4. Sản phẩm đầu ra và tiêu chí nghiệm thu đầu-cuối

Bộ hồ sơ bàn giao gồm lịch ở mục 9.2, bảng tính của An ở mục 9.3 và bảng quyết định dưới đây. Mỗi dòng lưu mã hồ sơ/yêu cầu, cơ sở Minh An, khóa K2026, **CT-CNTT-2026-v1**, **HV-MA-2026.1**, **LH-2026-v1**, thời điểm tiếp nhận/đánh giá và căn cứ kết luận. Các tình huống đăng ký dưới đây là ca kiểm thử độc lập, không cộng dồn thành lịch học của An.

| Ca kiểm thử và đầu vào | Kết quả phải bàn giao | Căn cứ hoặc hành động tiếp theo |
|---|---|---|
| Công bố lịch HK1 theo bảng 9.2, đăng ký bắt đầu 20/08 trước năm học | Lịch hợp lệ theo mô hình đã chọn; cửa sổ đăng ký liên kết HK1 | Không áp ràng buộc bao chứa cho cửa sổ; giữ mã kỳ xuyên tháng 01/2027 |
| Yêu cầu điều chỉnh nhận 20/09/2026 23:59:59+07:00; mọi điều kiện khác đều đạt, còn chỗ | Đủ điều kiện về cửa sổ; xác nhận khi các kiểm tra còn lại vẫn đạt | Thời điểm nhận nhỏ hơn cận đóng 21/09 00:00; còn chỗ phải kiểm tra tại xác nhận |
| Cùng đầu vào nhưng nhận đúng 21/09/2026 00:00:00+07:00 | Từ chối với lý do NGOAI_CUA_SO | Đây là nhánh biên: cận cuối không thuộc khoảng, dù kỳ vẫn đang triển khai |
| CS201 yêu cầu CS101 đã đạt; người học mới đang học CS101 ở đợt A, kết quả chưa chốt khi xác nhận CS201 | Từ chối với lý do CHUA_DAT_TIEN_QUYET | Đợt A đứng trước B không thay thế kết quả có hiệu lực; không tự tạo đăng ký có điều kiện |
| An tạm dừng theo 9.3, đánh giá 01/09/2030 | Xuất 48 tháng lịch, 6 tháng loại trừ, 42 tháng chủ động; hạn tối đa vẫn trước 01/09/2032 | Lập lại kế hoạch học phần còn thiếu; không tự cấp gia hạn sáu tháng |
| Hồ sơ khác đã chốt đủ mọi điều kiện 15/08/2032; quyết định tốt nghiệp ký 10/09/2032 | Đạt riêng tiêu chí giới hạn thời gian; lưu riêng ngày quyết định | Không kết luận đã có bằng hoặc đã hoàn tất thủ tục chỉ từ phép kiểm tra thời gian |

Luồng đầu-cuối là: xác định cơ sở/khóa và phiên bản áp dụng → công bố lịch → đánh giá yêu cầu tại cửa sổ → ghi kết quả đăng ký có căn cứ → cập nhật tiến trình theo các quyết định hợp lệ → xuất dữ liệu kiểm tra giới hạn cho đợt xét. Kết quả “đạt thời gian” không thay quyết định xét tốt nghiệp.

**Ba điểm phân tích thiết kế:**

1. Tách cửa sổ khỏi khoảng kỳ cho phép đăng ký trước đầu năm mà vẫn chỉ rõ kỳ sở hữu giao dịch. Nếu ép mọi ngày vào kỳ, dòng đầu bảng sẽ bị từ chối sai.
2. Tách thời gian lịch, chủ động và hạn tối đa giữ đúng tác động của tạm dừng. Một trường “ngày kết thúc mới” duy nhất không giải thích được kết quả 42 tháng nhưng hạn không đổi.
3. Lưu căn cứ và phiên bản tại từng quyết định giúp tái hiện vì sao một yêu cầu bị từ chối khi tiên quyết chưa chốt. Công nhận tín chỉ hoặc phúc khảo về sau được xử lý bằng sự kiện/xét lại có thẩm quyền, không sửa đè kết luận cũ.

## 10. Dùng trục thời gian để kiểm chứng các tình huống học vụ

### 10.1. Điều kiện tiên quyết qua hai đợt ngắn

Giả sử khóa K2026 có học phần CS201 yêu cầu đã đạt CS101. CS101 tổ chức ở đợt A; CS201 tổ chức ở đợt B.

Đợt A kết thúc ngày 26/10 không có nghĩa kết quả CS101 đã chốt ngay ngày đó. Nếu cửa sổ đăng ký CS201 đóng ngày 20/09, sinh viên đang học CS101 chưa đủ điều kiện tại lúc xác nhận theo HV-MA-2026.1.

Muốn cho phép đăng ký tiếp nối, cơ sở phải ban hành quy tắc phù hợp, chẳng hạn cửa sổ riêng sau chốt điểm hoặc cơ chế có điều kiện. Người phân tích không tự “nới” tiên quyết chỉ vì lịch giảng dạy không giao nhau.

### 10.2. Trùng lịch giữa các đợt

Hai lớp thuộc hai đợt khác nhau vẫn có thể cùng học một buổi vì lịch bù hoặc đợt được phép chồng lấn. Hai lớp cùng kỳ cũng có thể hoàn toàn không trùng.

Cần kiểm tra các buổi cụ thể và định nghĩa xung đột của cơ sở:

- Học lý thuyết và thực hành có đều bắt buộc dự không?
- Có yêu cầu khoảng di chuyển giữa hai cơ sở không?
- Thi được kiểm tra ngay lúc đăng ký hay khi xếp lịch thi?
- Một buổi đã hủy còn được tính là xung đột không?

Nếu lịch đổi sau đăng ký, phải đánh giá lại những người bị ảnh hưởng. Lần đăng ký hợp lệ ở thời điểm ban đầu không đảm bảo không phát sinh trùng lịch về sau.

### 10.3. Hai người tranh suất cuối tại hạn đóng

Còn một chỗ, hai người cùng gửi yêu cầu hợp lệ sát giờ đóng. Có hai kiểm tra riêng:

1. Yêu cầu có nằm trong cửa sổ được phép theo thời điểm được hệ thống tiếp nhận không?
2. Khi xác nhận, còn chỗ theo quy tắc phân bổ không?

Không thể chỉ kiểm tra “vẫn trong kỳ” hoặc chỉ dựa vào đồng hồ trình duyệt của người học. Việc cấp chỗ phải nhất quán, tránh cả hai cùng được xác nhận suất cuối.

Cơ sở phải định nghĩa cách xử lý yêu cầu đã nhận trước hạn nhưng hoàn tất sau hạn. Ví dụ này lấy thời điểm tiếp nhận đáng tin cậy làm căn cứ cửa sổ; kết quả xử lý vẫn phải bảo đảm điều kiện và sức chứa. Không tự đổi sang thời điểm người học bấm nút hoặc thời điểm xử lý xong.

### 10.4. Danh sách chờ khi đợt sắp bắt đầu

Có chỗ trống không đồng nghĩa người đầu danh sách chờ luôn được nhận. Khi đến lượt phải kiểm tra lại:

- Cửa sổ xác nhận hoặc ngoại lệ còn hiệu lực không?
- Lịch của người học có thay đổi không?
- Tiên quyết đã được xác nhận chưa?
- Người học còn trạng thái đào tạo được phép đăng ký không?

Theo chính sách ví dụ, một chỗ trống xuất hiện sau hạn đóng điều chỉnh không tự cấp cho danh sách chờ. Phải có cơ chế được duyệt nếu cơ sở muốn tiếp nhận muộn. Danh sách chờ cần có thời điểm hết hiệu lực, không tồn tại vô hạn qua các kỳ.

### 10.5. Học lại và lần thi

An không đạt CS101 trong HK1-2026:

- Nếu được thi lại trong cùng lần đăng ký theo quy định đánh giá, tạo lần thi tương ứng và giữ liên kết lịch sử.
- Nếu phải học lại ở HK2, tạo lần đăng ký mới tới lớp CS101 của HK2.
- Nếu học phần đổi mã hoặc thay thế ở chương trình mới, kiểm tra ánh xạ phù hợp với CT-CNTT-2026-v1; không tự lấy danh mục mới nhất.

Mỗi nhánh có thời gian khác nhau. Không đưa lần thi lại vào kỳ khác chỉ vì ngày thi sau ranh giới kỳ, trừ khi quy tắc quản lý quy định như vậy.

### 10.6. Phúc khảo và công nhận tín chỉ sau mốc kiểm tra

Nếu điểm phúc khảo CS101 được chốt sau khi đã từ chối đăng ký CS201, hệ thống giữ lịch sử quyết định cũ. Việc xét lại chỉ xảy ra theo quy trình, cửa sổ và thẩm quyền được phép.

Tương tự, hồ sơ công nhận tín chỉ đang chờ không được xem như tín chỉ đã được công nhận. Khi quyết định có hiệu lực, phải kiểm tra nó áp dụng cho chương trình nào, đáp ứng học phần nào và ảnh hưởng kiểm tra nào.

Công nhận tín chỉ có thể giảm khối lượng học còn lại nhưng không mặc nhiên lùi mốc nhập học hoặc kéo dài hạn tối đa. Tác động đến thời gian cần được chính sách xác định riêng.

## 11. Liên hệ với học phí và xét tốt nghiệp

### Học phí

Kỳ học thường là một chiều tổng hợp học phí, nhưng không đủ để tính mọi nghĩa vụ. Cần thêm lớp, lần đăng ký, thời điểm rút và phiên bản chính sách tài chính.

Ví dụ, rút trước hạn học vụ không tự chứng minh được hoàn tiền; hạn hoàn phí có thể khác. Không chuyển nghĩa vụ sang kỳ khác chỉ vì sinh viên thanh toán vào kỳ sau. Kỳ phát sinh, hạn thanh toán và ngày trả tiền là ba trục riêng.

Nếu đổi đợt học hoặc hủy lớp, cần xác định tác động đến nghĩa vụ và lịch thu bằng quy tắc được duyệt, thay vì tự xóa khoản thu lịch sử.

### Xét tốt nghiệp

Đợt xét tốt nghiệp có thể tách khỏi kỳ giảng dạy. Với mỗi hồ sơ cần biết:

- Phiên bản chương trình và điều kiện tốt nghiệp áp dụng.
- Tín chỉ, điểm và công nhận nào đã có hiệu lực tại mốc xét.
- Hồ sơ có nằm trong giới hạn đào tạo hay được gia hạn hợp lệ không.
- Mốc đạt điều kiện và mốc ra quyết định được ghi nhận ra sao.
- Có kết quả phúc khảo hoặc quyết định đang chờ cần xử lý không.

Trong ví dụ Minh An, hoàn thành đủ điều kiện đã chốt trước hạn 01/09/2032 là tiêu chí thời gian. Nếu cơ sở thực tế chọn tiêu chí khác, phải sửa chính sách và phép kiểm tra, không chỉ đổi câu thông báo.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cho đăng ký khi trạng thái kỳ là ĐANG_TRIỂN_KHAI | Gộp trạng thái kỳ với cửa sổ; nhận cả yêu cầu sau hạn điều chỉnh | Kiểm tra đúng loại cửa sổ và nguồn thời điểm nhận. Sai: 21/09 00:00 vẫn trong kỳ → nhận; đúng: đã bằng cận đóng → từ chối nếu không có ngoại lệ |
| Cho hai lớp khác đợt cùng tồn tại mà không kiểm tra buổi học | Nhầm nhãn đợt với thời khóa biểu; bỏ sót lịch bù hoặc thực hành trùng nhau | So sánh các buổi còn hiệu lực theo quy tắc xung đột, tái kiểm tra người bị ảnh hưởng khi lịch đổi |
| Tự cộng mọi tháng tạm dừng vào hạn tối đa | Dùng một đồng hồ cho cả học chủ động và giới hạn; cấp thời gian học không được duyệt | Gắn quyết định với đồng hồ chịu tác động; hợp các khoảng loại trừ. Với An: trừ sáu tháng ở đồng hồ chủ động, không đổi hạn 01/09/2032 |
| Dùng chương trình mới nhất để kiểm tra tiên quyết của K2026 | Không lưu chương trình áp dụng; người học bị yêu cầu hoặc được miễn học phần sai | Chọn CT-CNTT-2026-v1 theo hồ sơ và quyết định chuyển tiếp; ánh xạ thay thế chỉ khi có căn cứ được duyệt |
| Hai yêu cầu đều thấy “còn một chỗ” nên đều được xác nhận | Kiểm tra cửa sổ và cấp chỗ rời rạc; vượt sức chứa khi tranh suất cuối | Chốt cấp chỗ nhất quán theo thứ tự phân bổ được duyệt; chỉ một xác nhận thắng, yêu cầu còn lại xử lý chờ/từ chối theo chính sách |
| Sửa đè lần đăng ký cũ khi học lại, hoặc lùi ngày chốt để nhận phúc khảo | Nhầm lần đăng ký/lần thi và ngày hiệu lực/ngày ghi nhận; mất lịch sử quyết định | Học lại tạo lần đăng ký mới; thi lại liên kết đúng lần đăng ký. Phúc khảo sau đóng dùng điều chỉnh có quyền, lưu trước/sau và hai mốc thời gian |

## Bài thực hành

Bốn bài độc lập, không cộng dồn sự kiện của bài này sang bài khác. Dùng cơ sở Minh An, khóa K2026, CT-CNTT-2026-v1 và HV-MA-2026.1; các bổ sung chỉ có hiệu lực trong bài ghi rõ chúng. Ngày không có giờ được hiểu là 00:00 tại Asia/Ho_Chi_Minh.

### Bài 1. Chuẩn hóa các lớp thời gian

**Đầu vào:** năm NH2026-2027 là [01/09/2026, 01/09/2027); HK1-2026 là [01/09/2026, 01/02/2027). Đợt A [14/09/2026, 26/10/2026) và đợt B [26/10/2026, 07/12/2026) thuộc HK1. Cửa sổ đăng ký chính HK1 là [20/08/2026 08:00, 14/09/2026 00:00). Một buổi thi ngày 05/01/2027 thuộc lớp CS101-A của HK1. Mô hình cho phép cửa sổ đăng ký nằm ngoài khoảng kỳ.

**Đầu ra:** lập bảng sáu dòng cho năm, kỳ, hai đợt, cửa sổ và buổi thi, chỉ rõ loại đối tượng và đối tượng sở hữu/liên kết; kết luận cửa sổ có hợp lệ và buổi thi có phải đổi sang kỳ mới vì sang năm 2027 không. Không tự tạo mã kỳ theo năm dương lịch.

### Bài 2. Hợp khoảng tạm dừng và kiểm tra giới hạn

**Đầu vào:** hồ sơ Bình bắt đầu 01/09/2026, đánh giá 01/09/2030. Hai quyết định được loại khỏi đồng hồ chủ động là [01/02/2028, 01/08/2028) và [01/04/2028, 01/07/2028). Cả hai vẫn tính vào giới hạn 72 tháng lịch; không có gia hạn. Xét độc lập hai kịch bản hoàn tất mọi điều kiện đã chốt: A tại 31/08/2032 23:59+07:00, B tại 01/09/2032 00:00+07:00.

**Đầu ra:** viết khoảng hợp, tính tháng lịch/tháng loại trừ/tháng chủ động tại ngày đánh giá, nêu hạn tối đa và kết luận đạt/không đạt riêng tiêu chí thời gian cho A và B. Giải thích vì sao không trừ chín tháng và không tự dời hạn.

### Bài 3. Suất cuối và chờ tại ranh giới

**Đầu vào:** lớp CS201-B còn một chỗ. Mai và Nam đều đã đạt CS101 theo CT-CNTT-2026-v1, không trùng buổi học/thi, đang ở trạng thái được đăng ký. Hệ thống nhận hai yêu cầu lúc 20/09/2026 23:59:59+07:00 với số tiếp nhận đáng tin cậy lần lượt 101 và 102. **Bổ sung cho riêng bài này:** phân bổ theo thời điểm nhận rồi số tiếp nhận; yêu cầu nhận trước hạn được xử lý sau hạn, nhưng phải tái kiểm tra tiên quyết, lịch, trạng thái và sức chứa khi xác nhận; hết chỗ thì vào danh sách chờ. Gọi từ chờ chỉ được xác nhận trước 21/09/2026 00:00+07:00, không có ngoại lệ. Xử lý hai yêu cầu lúc 00:00:01 ngày 21/09, các điều kiện cá nhân không đổi. Đến 22/09, Mai rút và tạo một chỗ trống.

**Đầu ra:** lập bảng quyết định cho hai yêu cầu tại lần xử lý đầu và cho Nam tại 22/09; phân biệt kiểm tra thời điểm nhận với cấp chỗ và thời hạn gọi chờ. Nêu bất biến sức chứa và ba căn cứ tối thiểu cần lưu để giải thích kết quả.

### Bài 4. Thiết kế xử lý bằng chứng đến muộn

**Đầu vào:** lịch LH-2026-v1 đóng điều chỉnh lúc 21/09/2026 00:00+07:00 và đóng kỳ lúc 01/02/2027 00:00+07:00. Yêu cầu DK-401 vào CS201 bị từ chối ngày 20/09 vì tín chỉ CS101 chưa được công nhận. Quyết định CN-09 cho đúng CT-CNTT-2026-v1 được ghi nhận 22/09 nhưng ghi ngày hiệu lực 19/09. Ngày 03/02/2027 có quyết định phúc khảo PK-02 sửa điểm của lần thi T-01 thuộc lần đăng ký DK-300 ở HK1. **Bổ sung cho riêng bài này:** được điều chỉnh điểm sau đóng khi có quyết định và cán bộ được phân quyền; không có quyền tự khôi phục đăng ký bị từ chối hoặc đăng ký muộn. Không có quyết định đổi lịch hay gia hạn nào.

**Đầu ra:** lập sổ xử lý ba sự kiện (từ chối, công nhận, phúc khảo), nêu trạng thái/kết quả giữ nguyên và dữ liệu được bổ sung. Viết bốn tiêu chí Given–When–Then kiểm chứng: tái hiện quyết định 20/09, không tự nhận DK-401 ngày 22/09, sửa đúng điểm T-01 có lịch sử sau đóng, và không đổi kỳ/hạn đào tạo khi điều chỉnh điểm.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng phân loại có thể bàn giao như sau:

| Đối tượng | Loại | Sở hữu/liên kết |
|---|---|---|
| NH2026-2027 | Năm học | Lịch của Minh An, phạm vi CNTT K2026 |
| HK1-2026 | Kỳ học | NH2026-2027 |
| A | Đợt học | HK1-2026 |
| B | Đợt học | HK1-2026 |
| Đăng ký chính HK1 | Cửa sổ nghiệp vụ | Liên kết HK1-2026, không phải đợt học |
| Buổi thi 05/01/2027 | Buổi đánh giá cụ thể | Lớp CS101-A và lần thi phù hợp; lớp vẫn thuộc HK1-2026 |

Cửa sổ hợp lệ vì mô hình không yêu cầu bao chứa. Buổi thi nằm trong khoảng HK1 và không đổi kỳ chỉ do đổi năm dương lịch; ngày thi không định danh một kỳ mới.

**Bài 2.** Hợp hai khoảng là [01/02/2028, 01/08/2028), dài sáu tháng lịch vì khoảng thứ hai nằm trọn trong khoảng thứ nhất. Tại 01/09/2030: 48 tháng lịch − 6 tháng loại trừ = 42 tháng chủ động. Hạn vẫn là trước 00:00 ngày 01/09/2032 vì tạm dừng không tác động đồng hồ tối đa và không có gia hạn. A đạt riêng tiêu chí thời gian; B không đạt vì bằng cận cuối bị loại. Không suy ra đã có quyết định tốt nghiệp từ kết luận này.

**Bài 3.** Kết quả kỳ vọng:

| Đối tượng / mốc xử lý | Kết quả | Vì sao |
|---|---|---|
| Mai, yêu cầu 101 tại 00:00:01 | Xác nhận một chỗ | Nhận trước hạn; được xử lý sau hạn theo bổ sung; ưu tiên 101; tái kiểm tra vẫn đạt |
| Nam, yêu cầu 102 tại 00:00:01 | Hết chỗ; ghi kết quả chờ nhưng không còn cửa sổ xác nhận chờ | Nhận hợp lệ không bảo đảm có chỗ; tại lúc vào chờ hạn gọi đã hết, phải đánh dấu hết hiệu lực gọi chờ |
| Nam, 22/09 khi chỗ trống xuất hiện | Không tự chuyển sang xác nhận | Hạn gọi chờ đã hết và không có ngoại lệ; chỗ trống không mở lại cửa sổ |

Bất biến: số xác nhận không vượt sức chứa, nên không có trạng thái hai người cùng nhận suất cuối. Cần lưu thời điểm/số tiếp nhận; phiên bản lịch và quy tắc phân bổ; kết quả tái kiểm tra/cấp chỗ cùng lý do hết hiệu lực chờ. Đây là ba nhóm căn cứ để phân biệt yêu cầu đúng hạn, người thắng chỗ và người không còn quyền được gọi.

**Bài 4.** Sổ xử lý:

| Sự kiện | Giữ nguyên | Bổ sung |
|---|---|---|
| Từ chối DK-401 ngày 20/09 | Kết quả từ chối và bộ căn cứ đã biết lúc đó | Mã yêu cầu, thời điểm đánh giá, chương trình/chính sách/lịch, lý do chưa có tín chỉ được công nhận |
| Ghi nhận CN-09 ngày 22/09, hiệu lực 19/09 | Không sửa DK-401 thành xác nhận; không mở cửa sổ | Lưu riêng hiệu lực/ghi nhận, chương trình đích, học phần được đáp ứng; nếu cần xét lại phải theo thủ tục có thẩm quyền, đề này chưa cấp quyền |
| Xử lý PK-02 ngày 03/02 sau đóng | Kỳ HK1, DK-300, T-01 và kết quả cũ vẫn truy vết được | Phiên bản điểm điều chỉnh, điểm trước/sau theo quyết định, người có quyền, thời điểm hiệu lực theo PK-02 và thời điểm ghi nhận; không bịa ngày hiệu lực khi đề chưa cung cấp |

Bốn tiêu chí kiểm chứng:

1. **Given** dữ liệu hệ thống đã biết ngày 20/09 và các phiên bản áp dụng, **When** tái hiện DK-401, **Then** thấy kết quả từ chối cùng căn cứ thiếu công nhận, không dùng bản ghi chỉ xuất hiện ngày 22/09 để xóa lịch sử.
2. **Given** CN-09 đã được ghi ngày 22/09 nhưng cửa sổ đã đóng và không có quyền đăng ký muộn, **When** cập nhật tín chỉ có hiệu lực, **Then** không tự xác nhận DK-401; ngày hiệu lực sớm hơn không tự cấp quyền hành động muộn.
3. **Given** PK-02 và cán bộ có quyền sau đóng, **When** điều chỉnh điểm T-01, **Then** ghi điểm theo quyết định gắn DK-300, giữ điểm trước/sau, căn cứ và người thực hiện; không tạo lần đăng ký học lại để chứa điểm sửa.
4. **Given** chỉ có điều chỉnh điểm, **When** hoàn tất xử lý PK-02, **Then** T-01 vẫn liên kết HK1 qua hồ sơ đúng và hạn đào tạo không tự đổi; phải có quyết định riêng mới thay đổi giới hạn hoặc lịch.

</details>

## Câu hỏi tự kiểm tra

### Đề bài

Tiếp tục dùng đúng cơ sở, chương trình, chính sách và lịch giả định ở mục 9. Không có ngoại lệ hoặc gia hạn nào khác.

1. Hệ thống tiếp nhận yêu cầu điều chỉnh lúc **21/09/2026 00:00:00+07:00**. Yêu cầu có nằm trong cửa sổ không?
2. Lớp X thuộc đợt A, lớp Y thuộc đợt thường. Có thể kết luận chúng trùng lịch chỉ từ tên đợt không?
3. Sinh viên có kết quả CS101 chưa chốt vào ngày đóng đăng ký CS201. Việc CS101 học trước CS201 có đủ để xác nhận đăng ký không?
4. An tạm dừng đúng khoảng đã cho. Tại 01/09/2030, thời gian học chủ động và hạn tối đa là gì?
5. Ngày 22/09/2026 có người rút, tạo một chỗ trống. Người đầu danh sách chờ có tự động được nhận không?
6. Điểm phúc khảo có hiệu lực sau khi kỳ đã đóng. Có nên sửa đè ngày chốt cũ để hệ thống chấp nhận không?
7. Ngày 15/08/2032, một sinh viên hoàn tất đủ điều kiện học tập đã chốt; quyết định tốt nghiệp ký ngày 10/09/2032. Theo **riêng chính sách giả định này**, tiêu chí thời gian đã đạt chưa?
8. An có thêm một quyết định tạm dừng được loại trừ trong khoảng [01/04/2028, 01/07/2028). Đồng hồ chủ động được trừ tổng cộng sáu hay chín tháng?

<details>
<summary>Đáp án gợi ý cho 8 câu hỏi tự kiểm tra</summary>

1. Không. Thời điểm nhận bằng cận cuối của khoảng, trong khi cận cuối không được bao gồm.
2. Không. Cần lịch buổi thực tế và quy tắc xung đột; hai khoảng đợt giao nhau chỉ chỉ ra phạm vi cần kiểm tra.
3. Không. Chính sách ví dụ yêu cầu tiên quyết đã được xác nhận tại lúc xác nhận đăng ký, không cho đăng ký có điều kiện.
4. 42 tháng học chủ động; hạn tối đa vẫn trước 01/09/2032. Kế hoạch cá nhân cần lập lại, không suy ra bằng phép cộng đơn giản.
5. Không. Cửa sổ điều chỉnh đã đóng; không có ngoại lệ trong đề.
6. Không. Phải dùng nghiệp vụ điều chỉnh sau đóng được cấp quyền, lưu căn cứ và lịch sử.
7. Đạt tiêu chí thời gian vì mốc đủ điều kiện đã chốt trước hạn. Điều này không thay thế quyết định công nhận tốt nghiệp và không đại diện chính sách của cơ sở khác.
8. Sáu tháng. Khoảng thứ hai nằm trong khoảng thứ nhất, nên hợp các khoảng vẫn chỉ là [01/02/2028, 01/08/2028).

</details>

## Checklist nghiệm thu

- [ ] Mỗi thuật ngữ năm, kỳ, đợt, khóa, học phần, lớp, đăng ký và lần thi có nghĩa riêng.
- [ ] Mã định danh không dựa vào nhãn “Kỳ I”, “đợt 1” thiếu ngữ cảnh.
- [ ] Đã xác định lịch sở hữu, múi giờ, cận cuối và nguồn thời điểm tiếp nhận.
- [ ] Đã tách khoảng giảng dạy khỏi đăng ký, thi, phúc khảo, học phí và xét tốt nghiệp.
- [ ] Quan hệ lồng nhau/chồng lấn phản ánh đúng cách tổ chức của cơ sở.
- [ ] Chương trình áp dụng được gắn với hồ sơ/khóa, không tự chuyển sang bản mới.
- [ ] Mỗi quy tắc học vụ có cơ sở, phiên bản, phạm vi, hiệu lực và cách chuyển tiếp.
- [ ] Mốc bắt đầu, thời lượng chuẩn, đồng hồ chủ động, hạn tối đa và kế hoạch cá nhân không bị nhập làm một.
- [ ] Bảo lưu, tạm dừng, chuyển chương trình, công nhận tín chỉ và gia hạn có tác động rõ ràng.
- [ ] Đã kiểm chứng tiên quyết, lịch bù, suất cuối, chờ, học lại và phúc khảo ở các mốc ranh giới.
- [ ] Điều chỉnh lịch hoặc kết quả sau đóng không làm mất lịch sử.
- [ ] Mốc đạt điều kiện được tách khỏi mốc quyết định tốt nghiệp.

**Kết luận:** năm học, kỳ học và đợt học tổ chức hoạt động; các cửa sổ quyết định lúc nào một hành động được phép; thời gian đào tạo giới hạn tiến trình của từng hồ sơ. Phân tích đúng phải nối ba lớp thời gian này bằng chương trình và chính sách của đúng cơ sở, đúng phiên bản, thay vì chỉ kiểm tra người học “đang ở kỳ nào”.

## Tài liệu tham khảo

- **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học** ([cổng chính thức](https://moet.gov.vn/)). Tra phần kế hoạch giảng dạy và học tập, thời gian học tập, nghỉ học tạm thời và điều kiện công nhận tốt nghiệp; khi áp dụng phải đối chiếu tình trạng văn bản và quy chế cụ thể của cơ sở, không dùng các mốc giả định trong bài như yêu cầu pháp lý.
- **European Commission, ECTS Users’ Guide 2015** ([cổng giáo dục chính thức](https://education.ec.europa.eu/)). Tra cách mô tả chương trình, khối lượng học tập, phân bổ tín chỉ và công nhận kết quả để phân biệt khối lượng học với số kỳ hoặc thời gian lịch; không suy ra hạn tối đa ở Việt Nam từ hướng dẫn ECTS.
- **1EdTech, OneRoster 1.2, mô hình AcademicSession** ([trang tổ chức chính thức](https://www.imsglobal.org/)). Tra quan hệ phiên học thuật như năm học, kỳ và các mốc bắt đầu/kết thúc khi trao đổi dữ liệu; dùng để đối chiếu mô hình liên thông, không thay thế lịch và quy tắc của trường.
- **ISO 8601-1, Date and time — Representations for information interchange** ([cổng tiêu chuẩn ISO](https://www.iso.org/)). Tra biểu diễn ngày và thời điểm khi trao đổi dữ liệu lịch; quy ước khoảng đầu gồm/cuối không gồm và việc chọn mốc nhận yêu cầu trong bài vẫn là quyết định mô hình cần cơ sở xác nhận.
