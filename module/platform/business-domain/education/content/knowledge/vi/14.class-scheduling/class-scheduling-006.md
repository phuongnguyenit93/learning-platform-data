# Phát hiện trùng lịch giảng viên và phòng học

> **Trọng tâm bài học:** phát hiện xung đột trên từng buổi thực tế, từng giảng viên và từng không gian, kể cả khoảng đệm và chuyển cơ sở. **Nguyên tắc cốt lõi:** kết quả xem trước chỉ có giá trị với phạm vi dữ liệu và phiên bản chính sách đã kiểm tra; phải kiểm tra lại và cấp tài nguyên nhất quán tại thời điểm xác nhận.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, buổi học, lần đăng ký và lần thi khi xác định đối tượng chiếm tài nguyên.
- Khai triển lịch lặp thành các ngày cụ thể và tính giao nhau của khoảng nửa mở có đệm phòng.
- Phân loại trùng giảng viên, trùng phòng, thiếu thời gian chuyển tiếp và dữ liệu chưa thể xác minh.
- Thiết kế kết quả kiểm tra có mã quy tắc, bằng chứng, thời điểm và phiên bản chính sách của cơ sở đào tạo.
- Kiểm chứng luồng xác nhận đồng thời, sửa chính đặt chỗ và giữ nguyên lịch cũ khi thay đổi thất bại.

## 1. Mục tiêu và phạm vi nghiệp vụ

Trong quản lý đào tạo, một lịch hợp lệ phải bảo đảm giảng viên có thể thực hiện nhiệm vụ và phòng học có thể được sử dụng đúng thời điểm. Kiểm tra hai lớp học phần có cùng “thứ, tiết” chưa đủ: chúng có thể học vào những tuần khác nhau, tại các cơ sở khác nhau hoặc chia thành nhiều nhóm thực hành.

Bài học tập trung vào các câu hỏi:

- Một thay đổi lịch có chiếm cùng giảng viên hoặc cùng không gian với lịch đang có không?
- Khoảng đệm chuẩn bị, dọn phòng và di chuyển được áp dụng thế nào?
- Một xung đột nằm ở buổi nào, do lịch nào gây ra và ai phải xử lý?
- Khi nhiều cán bộ cùng xếp lịch, làm sao tránh việc cả hai cùng nhận thông báo “còn trống” rồi công bố lịch chồng nhau?
- Cần lưu bằng chứng gì để giải thích quyết định sau này?

Phạm vi gồm buổi học lý thuyết, thực hành, học bù và các lịch giữ tài nguyên liên quan. Nếu phòng hoặc giảng viên còn được dùng cho kỳ thi, họp hay bảo trì, các lịch đó cần cung cấp dữ liệu chiếm dụng để kiểm tra chung. Quy trình tổ chức thi, xét điểm và xét tốt nghiệp không được phân tích lại trong bài này.

> Mọi quy tắc về thời gian, trạng thái giữ chỗ và ngoại lệ dưới đây là mô hình học tập. Khi áp dụng, phải xác nhận cơ sở đào tạo, cơ sở học, phiên bản chính sách và thời gian hiệu lực; không xem ví dụ là quy định chung của mọi trường.

## 2. Xác định đúng đối tượng trước khi tìm trùng

### 2.1. Phân biệt các khái niệm đào tạo

| Khái niệm | Ý nghĩa trong kiểm tra lịch | Ví dụ minh họa |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình; chưa phải một tài nguyên được đặt lịch | EDU201, 3 tín chỉ |
| Lớp học phần | Một đợt tổ chức giảng dạy học phần trong kỳ học | EDU201-N01, kỳ 1 năm học 2026–2027 |
| Kỳ học | Khung tổ chức đào tạo có lịch tuần, ngày nghỉ và các đợt học | HK1-2026 |
| Buổi học cụ thể | Một lần diễn ra có ngày, giờ, giảng viên và địa điểm xác định | N01, ngày 07/09, 08:00–09:30 |
| Lần đăng ký | Quan hệ của một người học với lớp học phần ở một lần đăng ký cụ thể | Sinh viên đăng ký học lại EDU201 ở N02 |
| Lần thi | Một lần dự thi hoặc đánh giá được quản lý riêng | Thi lần 2 của sinh viên tại đợt thi tương ứng |

Đối tượng trực tiếp để kiểm tra chiếm dụng là **buổi học và các đặt chỗ tài nguyên của buổi đó**, không phải mã học phần hay lần đăng ký.

Hai lớp cùng học phần vẫn có thể cần hai phòng và hai giảng viên khác nhau. Ngược lại, hai mã lớp học ghép có thể cùng tham gia một buổi chung, chỉ chiếm một phòng và một giảng viên một lần. Học lại tạo nhu cầu đăng ký và tham gia lớp, không tự động tạo một buổi học mới. Một lần thi riêng chỉ làm phát sinh chiếm dụng khi đã có lịch thi liên kết.

### 2.2. Quan hệ lịch cần thể hiện

Một cách mô tả nghiệp vụ:

- Một lớp học phần có một hoặc nhiều chuỗi buổi học.
- Mỗi chuỗi có quy tắc lặp, nhưng kiểm tra dựa trên các buổi cụ thể đã được khai triển.
- Một buổi có thể phục vụ nhiều lớp học ghép.
- Một buổi có thể có nhiều giảng viên và nhiều phòng, theo toàn buổi hoặc theo các đoạn thời gian.
- Mỗi đặt chỗ phải chỉ ra tài nguyên nào bị chiếm, trong khoảng nào, vì hoạt động nào.

Ví dụ, lớp thực hành tách thành nhóm A học phòng LAB01 và nhóm B học LAB02 cùng lúc là hai phân bổ không gian. Nếu một giảng viên phải trực tiếp hướng dẫn cả hai nhóm đồng thời, hệ thống cần phát hiện vấn đề giảng viên dù hai phòng không trùng nhau. Việc “cùng học phần” không phải lý do tự miễn kiểm tra.

## 3. Xung đột, cảnh báo và dữ liệu chưa đủ

Không nên gom mọi vấn đề vào một nhãn “trùng lịch”.

| Loại kết quả | Dấu hiệu | Cách xử lý nghiệp vụ |
|---|---|---|
| Trùng giảng viên | Cùng người phải có mặt ở hai hoạt động độc lập trong khoảng giao nhau | Chặn xác nhận theo chính sách; thay người hoặc đổi lịch |
| Trùng phòng | Hai hoạt động chiếm cùng không gian hoặc các không gian loại trừ nhau | Chặn cấp phòng; đổi phòng hoặc đổi lịch |
| Không đủ thời gian chuyển tiếp | Các buổi không giao nhau nhưng khoảng cách không đủ cho di chuyển, chuẩn bị hoặc dọn phòng | Áp dụng mức chặn/cảnh báo đã được quy định |
| Không đủ điều kiện phòng | Phòng thiếu sức chứa, thiết bị hoặc không phù hợp loại buổi | Báo lỗi điều kiện sử dụng, không gọi là trùng giờ |
| Chưa thể xác minh | Thiếu phòng, thiếu giảng viên, lịch ngoài hệ thống chưa đồng bộ hoặc thiếu quy tắc tuần | Giữ trạng thái chưa xác minh, không công bố “không trùng” |
| Không phát hiện xung đột | Đã kiểm tra đầy đủ phạm vi cần thiết tại một thời điểm, theo một phiên bản dữ liệu | Cho phép tiếp tục, nhưng vẫn phải kiểm tra lại khi xác nhận |

“Không phát hiện xung đột” chỉ có nghĩa trong phạm vi dữ liệu đã kiểm tra. Nếu nguồn lịch phòng từ một đơn vị khác bị lỗi đồng bộ, trả kết quả xanh mà không nêu thiếu dữ liệu sẽ tạo cảm giác an toàn giả.

Mức độ chặn hay cảnh báo cần có mã quy tắc, đơn vị sở hữu, phiên bản và thời gian hiệu lực. Cảnh báo mật độ giảng dạy hoặc ưu tiên phòng không nên bị lẫn với xung đột chiếm dụng bắt buộc.

## 4. Chuẩn hóa thời gian thành buổi cụ thể

### 4.1. Không so sánh nhãn tiết một cách trực tiếp

“Tiết 1–3” chỉ có ý nghĩa khi đi cùng bảng giờ học của cơ sở đào tạo, cơ sở học và phiên bản lịch áp dụng. Tiết 4 ở cơ sở A có thể không trùng giờ bắt đầu với tiết 4 ở cơ sở B.

Mỗi buổi kiểm tra nên có tối thiểu:

- Ngày diễn ra, giờ bắt đầu và giờ kết thúc thực tế.
- Múi giờ của địa điểm; không trộn giờ địa phương với thời điểm hết hạn giữ chỗ.
- Kỳ học, đợt học và chuỗi lịch nguồn.
- Giảng viên, địa điểm, phòng hoặc các không gian được sử dụng.
- Ngoại lệ lịch: ngày nghỉ, ngày hủy, buổi học bù và các thay đổi đã được duyệt.

Ví dụ, hai chuỗi đều ghi “thứ Hai, tiết 1–3” nhưng một chuỗi chỉ học ngày 07/09, chuỗi còn lại chỉ học ngày 14/09 thì không trùng. Nếu chỉ so sánh thứ trong tuần, hệ thống sẽ báo nhầm.

### 4.2. Lịch tuần chẵn/lẻ phải có mốc

Cần chốt rõ:

1. Tuần số 1 được tính từ ngày nào?
2. “Tuần lẻ” là tuần trong lịch đào tạo hay số tuần lịch dương?
3. Một đợt học bắt đầu giữa kỳ được đánh số lại hay giữ số tuần toàn kỳ?
4. Ngày nghỉ có làm dịch chuỗi hay chỉ loại bỏ buổi?
5. Buổi học bù thay buổi cũ hay bổ sung bên cạnh buổi cũ?

Sau đó khai triển thành tập ngày thực tế, loại các buổi đã hủy và thêm các buổi bù đã có hiệu lực. Chỉ các ngày thực tế trùng nhau mới cần kiểm tra tiếp về giờ.

Không tự động dời toàn bộ chuỗi sau ngày nghỉ nếu chính sách của cơ sở đào tạo không quy định như vậy. Việc hủy buổi cũ và bổ sung buổi bù cũng phải liên kết, tránh vừa chiếm chỗ ở ngày cũ vừa chiếm ở ngày mới do cập nhật dang dở.

### 4.3. Dùng khoảng thời gian nửa mở

Một quy ước rõ ràng là khoảng **[bắt đầu, kết thúc)**: có thời điểm bắt đầu, không bao gồm thời điểm kết thúc.

Hai khoảng A và B giao nhau khi:

- A.bắt_đầu < B.kết_thúc; và
- B.bắt_đầu < A.kết_thúc.

Buổi 08:00–09:30 và buổi 09:30–11:00 không giao nhau về thời gian giảng dạy. Tuy vậy, phòng có thể chưa được sử dụng ngay vì còn cần dọn phòng; giảng viên có thể chưa tới được cơ sở tiếp theo. Vì thế phải kiểm tra cả khoảng chiếm dụng và điều kiện chuyển tiếp.

Giờ kết thúc phải sau giờ bắt đầu. Buổi qua ngày phải có ngày kết thúc rõ ràng, không biểu diễn 22:00–01:00 cùng ngày rồi suy đoán. Độ chính xác đến phút, cách làm tròn và việc cho phép thời gian ngoài khung phải thống nhất theo chính sách.

## 5. Mô hình chiếm dụng tài nguyên

### 5.1. Giảng viên

Dùng mã định danh người ổn định, không ghép lịch chỉ theo tên hiển thị. Một người có thể được nhiều khoa mời dạy; mã phân công khác nhau không biến họ thành hai tài nguyên độc lập.

Cần xác định:

- Giảng viên nào phải có mặt trong toàn buổi?
- Đồng giảng có yêu cầu cả hai cùng tham dự không?
- Một giảng viên chỉ phụ trách 45 phút đầu hay toàn buổi?
- Buổi trực tuyến là trực tiếp theo giờ hay hoạt động tự học không đồng bộ?
- Lịch công tác, coi thi hoặc khoảng không sẵn sàng nào đã được xác nhận và phải chặn xếp lịch?

Buổi trực tuyến trực tiếp vẫn chiếm thời gian giảng viên. Hoạt động không đồng bộ chỉ tạo chiếm dụng cố định nếu có nhiệm vụ theo giờ được đơn vị xác định; không tự giả định cả hai loại giống nhau.

Đổi giảng viên thay thế phải có phạm vi buổi hoặc đoạn thời gian và trạng thái duyệt rõ ràng. Nếu GV02 chỉ thay GV01 trong buổi ngày 07/09, không được giải phóng toàn bộ lịch học kỳ của GV01.

### 5.2. Phòng học và không gian liên quan

Mã phòng cần duy nhất trong phạm vi cơ sở, tòa nhà và đơn vị quản lý. Nhãn “P201” ở hai cơ sở không chứng minh đó là cùng một phòng. Ngược lại, tên cũ và tên mới của cùng không gian phải quy về một tài nguyên chuẩn.

Phòng còn có thể có quan hệ chiếm dụng:

- Hội trường H có thể được chia thành H1 và H2.
- Dùng toàn bộ H loại trừ việc đồng thời dùng H1 hoặc H2.
- Dùng H1 và H2 cùng lúc chỉ hợp lệ nếu cấu hình vách ngăn, lối vào và chính sách cho phép.
- Hai lớp học ghép cùng một buổi dùng phòng H chỉ tạo một đặt chỗ không gian, nhưng sức chứa tính theo tổng số người dự kiến không bị đếm lặp.

Không chỉ kiểm tra trùng mã phòng. Cần kiểm tra cả tập không gian bị loại trừ do cùng chiếm một diện tích.

Nguồn chiếm dụng có thể gồm học chính khóa, học bù, thi, họp, sự kiện và bảo trì. Một phòng “không có lớp” vẫn có thể không sử dụng được vì đã khóa bảo trì.

### 5.3. Khoảng đệm

Ví dụ một chính sách phòng quy định dọn phòng 10 phút sau buổi:

- Giảng dạy: [08:00, 09:30).
- Chiếm phòng: [08:00, 09:40).

Nếu còn cần chuẩn bị trước 15 phút, khoảng chiếm phòng là [07:45, 09:40). Các khoảng đệm phải lấy từ chính sách hoặc loại hoạt động tương ứng, không gắn một số cố định cho mọi phòng.

Với giảng viên, thời gian di chuyển thường phụ thuộc cặp địa điểm theo chiều đi và thời điểm. Khi buổi A kết thúc trước buổi B:

**Khoảng trống = B.bắt đầu − A.kết thúc.**

Việc chuyển tiếp hợp lệ khi khoảng trống đạt thời gian chuyển tiếp yêu cầu. Nếu chính sách có nhiều thành phần như kết thúc nhiệm vụ, di chuyển và chuẩn bị, phải chỉ rõ thành phần cộng nối tiếp hay đã bao gồm trong tổng, tránh cộng hai lần.

Bảng di chuyển A → B không nhất thiết giống B → A. Không biết địa điểm hoặc chưa có quy tắc di chuyển phải trả về thiếu dữ liệu hay yêu cầu xác minh theo chính sách, không mặc định bằng 0.

## 6. Trạng thái nào đang chiếm tài nguyên?

Một mô hình minh họa, cần được cơ sở đào tạo phê duyệt trước khi áp dụng:

| Trạng thái | Chiếm tài nguyên? | Ghi chú |
|---|---|---|
| Nháp chưa giữ chỗ | Không chặn lịch đã xác nhận | Có thể hiện xung đột giữa các phương án để người xếp lịch cân nhắc |
| Giữ chỗ tạm còn hiệu lực | Có, nếu chính sách quy định | Phải có thời điểm hết hạn và người sở hữu |
| Đã xác nhận/đã công bố | Có | Thay đổi phải qua luồng điều chỉnh được kiểm soát |
| Đang xin hủy | Vẫn có trong ví dụ này | Chỉ giải phóng khi việc hủy có hiệu lực |
| Đã hủy có hiệu lực | Không | Giữ lịch sử để truy vết |
| Giữ chỗ hết hạn | Không, sau khi kiểm tra hiệu lực tại thời điểm quyết định | Không phụ thuộc vào việc màn hình đã được làm mới hay chưa |

Nháp có thể không chặn xác nhận, nhưng nháp không phải giấy bảo đảm tài nguyên đang rảnh. Kết quả xem trước cần ghi rõ nó dựa vào lịch đang có tại thời điểm nào.

Không chỉ nhìn một cờ trạng thái. Đặt chỗ phải còn trong thời gian hiệu lực, không bị thay thế và không thuộc phiên bản lịch đã bị loại bỏ. Đồng thời, không được loại nhầm các lịch đã công bố chỉ vì một phương án điều chỉnh đang ở trạng thái nháp.

## 7. Dữ liệu tối thiểu và bằng chứng kiểm tra

| Nhóm dữ liệu | Trường nghiệp vụ quan trọng |
|---|---|
| Ngữ cảnh chính sách | Cơ sở đào tạo, cơ sở học, mã chính sách, phiên bản, khoảng hiệu lực |
| Lịch đào tạo | Kỳ học, đợt học, mốc tuần, ngày nghỉ, bảng quy đổi tiết |
| Định danh buổi | Mã buổi, mã chuỗi, lớp hoặc nhóm lớp liên quan, phiên bản |
| Thời gian | Ngày giờ bắt đầu/kết thúc, múi giờ, khoảng đệm áp dụng |
| Giảng viên | Mã người, vai trò, đoạn phải có mặt, lịch không sẵn sàng có hiệu lực |
| Không gian | Mã phòng chuẩn, cơ sở, nhóm không gian loại trừ, điều kiện sử dụng |
| Đặt chỗ | Mã đặt chỗ, nguồn hoạt động, trạng thái, hạn giữ chỗ, phiên bản |
| Truy vết | Người yêu cầu, thời điểm kiểm tra, phạm vi đã kiểm tra, dữ liệu nguồn, kết quả |

Không cần đưa tên sinh viên, điểm hoặc hồ sơ cá nhân vào báo cáo trùng phòng. Người xếp lịch chỉ nên thấy dữ liệu đủ để xử lý vấn đề. Nếu nguồn lịch là hoạt động hạn chế truy cập, thông báo “phòng đã bận” có thể đủ cho người dùng thông thường; cán bộ có quyền mới xem chi tiết nguồn.

## 8. Quy trình phát hiện và xử lý

```mermaid
flowchart TD
    A["Nhận phạm vi tạo hoặc sửa lịch"] --> B["Chọn chính sách và khai triển buổi thực tế"]
    B --> C{"Đủ dữ liệu bắt buộc?"}
    C -->|Không| D["Trả phạm vi chưa xác minh"]
    C -->|Có| E["Lấy chiếm dụng và kiểm tra tài nguyên, đệm, chuyển tiếp"]
    E --> F{"Có ràng buộc chặn?"}
    F -->|Có| G["Trả bằng chứng và phương án sửa"]
    G --> A
    F -->|Không| H["Cho phép gửi yêu cầu xác nhận"]
    H --> I["Kiểm tra lại và cấp tài nguyên nhất quán"]
    I --> J{"Dữ liệu hiện hành vẫn đạt?"}
    J -->|Không| K["Từ chối có lý do, giữ lịch cũ nếu đang sửa"]
    J -->|Có| L["Ghi lịch, bằng chứng và thông báo đúng đối tượng"]
```

Sơ đồ tách rõ xem trước với xác nhận. Nhánh từ chối khi xác nhận có thể xuất hiện dù xem trước đạt, vì một người khác vừa chiếm phòng hoặc dữ liệu nguồn vừa thay đổi.

### Bước 1. Xác định phạm vi thay đổi

Đây là tạo lịch mới, đổi phòng, đổi giảng viên hay đổi cả chuỗi? Áp dụng cho một buổi, một số buổi hay toàn bộ phần còn lại của kỳ?

Khi sửa, nhận diện chính đặt chỗ đang được thay thế để không báo tự trùng. Chỉ loại đúng đối tượng cùng danh tính và phiên bản trong giao dịch sửa; không loại toàn bộ lịch của cùng lớp hoặc cùng học phần.

### Bước 2. Chọn chính sách áp dụng và chuẩn hóa

Xác định bộ quy tắc đúng cơ sở đào tạo, địa điểm và hiệu lực. Quy tắc có thể lấy mốc ngày diễn ra buổi hoặc mốc phê duyệt tùy loại; phải ghi rõ cách chọn, không mặc định dùng bản mới nhất.

Chuyển quy tắc lặp thành buổi cụ thể. Mỗi buổi phải có giờ, tài nguyên và trạng thái hiệu lực đủ để kiểm tra. Nếu thiếu, trả về danh sách mục chưa xác minh.

### Bước 3. Thu thập các chiếm dụng liên quan

Lấy lịch giảng viên qua các khoa, lịch phòng qua các đơn vị và các khóa tài nguyên đang có hiệu lực. Phạm vi tìm phải đủ rộng cho khoảng đệm và chuyển tiếp, không chỉ lấy buổi giao nhau về giờ dạy.

Ví dụ, buổi trước kết thúc lúc 09:30 nhưng giảng viên cần 20 phút để tới cơ sở khác. Lịch mới bắt đầu lúc 09:40 vẫn phải được xét, dù truy vấn chỉ tìm khoảng giao nhau sẽ bỏ sót.

### Bước 4. Kiểm tra từng ràng buộc

Theo từng buổi:

1. Tìm giao nhau trên mỗi giảng viên phải có mặt.
2. Kiểm tra đủ thời gian chuyển tiếp với các buổi liên quan trước và sau.
3. Tìm giao nhau trên khoảng chiếm phòng, kể cả không gian loại trừ.
4. Kiểm tra tài nguyên không sẵn sàng và điều kiện sử dụng.
5. Kiểm tra giữa chính các buổi trong phương án mới, không chỉ với lịch đã lưu.

Nếu nhiều lớp cùng tham dự một buổi chung, hợp nhất theo mã hoạt động trước khi kết luận trùng. Không dùng “cùng mã buổi” như một lối bỏ qua tùy ý; quan hệ học ghép phải được quản lý và kiểm chứng.

### Bước 5. Trả kết quả có thể hành động

Một phát hiện nên có:

- Loại và mã quy tắc vi phạm.
- Buổi mới và đặt chỗ đang xung đột.
- Tài nguyên liên quan, ngày và khoảng thời gian giao nhau hoặc số phút thiếu.
- Phiên bản chính sách và thời điểm kiểm tra.
- Mức độ chặn/cảnh báo/chưa xác minh.
- Cách xử lý có thể thử: đổi giờ, đổi phòng phù hợp, đổi giảng viên đủ điều kiện hoặc điều chỉnh buổi đã có.

Khi hiện 12 buổi bị trùng trong cùng một chuỗi, có thể gộp thành nhóm để dễ đọc nhưng vẫn phải cho xem đủ từng ngày. Không chỉ hiện lỗi đầu tiên khiến cán bộ phải sửa nhiều vòng.

### Bước 6. Xác nhận thay đổi và thông báo tác động

Chỉ cập nhật khi việc kiểm tra tại thời điểm xác nhận vẫn đạt. Sau khi công bố, xác định đối tượng cần nhận thông báo theo phạm vi thay đổi: giảng viên, sinh viên đang có lần đăng ký hiệu lực, đơn vị quản lý phòng và các bộ phận liên quan.

Thông báo nên chỉ rõ ngày nào thay đổi, lịch cũ/lịch mới và thời điểm hiệu lực. Không gửi toàn bộ lịch học kỳ nếu chỉ một buổi đổi phòng.

## 9. Hai cán bộ cùng giành một phòng trống

Kịch bản thường gặp:

1. Cán bộ A kiểm tra P201 và thấy trống.
2. Cán bộ B cũng kiểm tra P201 trước khi A lưu.
3. A xác nhận đặt phòng.
4. B lưu dựa trên kết quả kiểm tra cũ.

Nếu hệ thống chỉ kiểm tra ở bước xem trước, cả hai có thể cùng được cấp phòng.

Bất biến nghiệp vụ cần giữ là: **tại thời điểm xác nhận, không có hai đặt chỗ có hiệu lực xung đột trên cùng tài nguyên loại trừ, trừ trường hợp chúng thực sự là một hoạt động dùng chung đã được mô hình hóa.**

Yêu cầu đối với luồng xác nhận:

- Kiểm tra và chiếm tài nguyên trong một thao tác nhất quán; không có khoảng hở cho giao dịch khác cùng thắng.
- Kiểm soát mọi giảng viên và phòng của thay đổi, kể cả quan hệ phòng cha/con.
- Lưu được dấu phiên bản để từ chối cập nhật dựa trên dữ liệu cũ.
- Gửi lại cùng một yêu cầu do lỗi mạng không tạo thêm buổi hoặc thêm đặt chỗ.
- Nếu thay đổi gồm nhiều buổi, công bố rõ là “tất cả hoặc không” hay cho phép lưu một phần. Không âm thầm lưu vài buổi rồi báo chung “thành công”.
- Phương án đổi lịch không được giải phóng lịch cũ trước khi lịch mới có thể được xác nhận. Nếu thất bại, lịch cũ còn nguyên.

Cách thực hiện kỹ thuật có thể khác nhau. Từ góc độ nghiệp vụ, kết quả phải xác định được: một yêu cầu thành công, yêu cầu còn lại nhận thông tin tài nguyên vừa được giữ và được hướng dẫn kiểm tra lại. Báo “lỗi lưu” không đủ để người dùng hiểu và tiếp tục công việc.

Nguyên tắc tương tự áp dụng cho tranh suất cuối khi đăng ký lớp, nhưng đó là ràng buộc sức chứa của lần đăng ký. Phòng còn trống không đồng nghĩa lớp còn chỗ, và lớp còn chỗ không chứng minh phòng hoặc giảng viên rảnh.

## Sản phẩm mẫu: phát hiện và xử lý yêu cầu đặt lịch đầu-cuối

### 10.1. Ngữ cảnh

Dùng **Cơ sở đào tạo Minh Hòa, giả định**, kỳ HK1-2026. Chương trình CNTT-K2026-v1 áp dụng cho khóa 2026; lớp học phần EDU201-N01 thuộc kế hoạch học kỳ của chương trình này.

Chính sách xếp lịch **MH-XS-2026.1**, hiệu lực cho các buổi từ 01/09/2026 đến 31/12/2026, quy định trong tình huống:

- Tất cả thời gian dưới đây là giờ Việt Nam, UTC+07:00.
- Khoảng dạy là nửa mở; không yêu cầu đệm giảng viên khi chuyển trong cùng cơ sở A.
- Chuyển từ cơ sở A sang B cần ít nhất 20 phút sau khi kết thúc buổi trước. Không suy ngược quy tắc B → A.
- Phòng cần dọn 10 phút sau mỗi buổi; không cần thời gian chuẩn bị trước trong bộ dữ kiện này.
- Lịch đã xác nhận và giữ chỗ chưa hết hạn đều chặn đặt chỗ khác.
- Giữ chỗ hết hạn tại đúng thời điểm hết hạn thì không còn chặn; yêu cầu chưa xác nhận không giữ tài nguyên.
- Lịch đã hủy có hiệu lực không chặn. Không có quan hệ chia phòng, học ghép hoặc lịch ngoài bảng.
- Giảng viên và phòng trong các yêu cầu đều đáp ứng các điều kiện còn lại. Mỗi yêu cầu bên dưới là một phương án độc lập, không cộng dồn các phương án với nhau.

Bảng đặt chỗ hiện có tại thời điểm kiểm tra **06/09/2026, 16:00**:

| Mã | Ngày học | Giờ dạy | Phòng/cơ sở | Giảng viên | Trạng thái |
|---|---|---|---|---|---|
| BK01 | 07/09/2026 | 08:00–09:30 | P201/A | GV17 | Đã xác nhận |
| BK02 | 07/09/2026 | 09:40–11:00 | P201/A | GV28 | Giữ chỗ đến 06/09/2026, 17:00 |
| BK03 | 07/09/2026 | 09:30–11:00 | P202/A | GV31 | Đã hủy có hiệu lực |
| BK04 | 14/09/2026 | 08:00–09:30 | P201/A | GV17 | Đã xác nhận |

P301 thuộc cơ sở B; P202 thuộc cơ sở A. Các mã phòng chỉ định một không gian riêng trong ví dụ.

### 10.2. Diễn giải kết quả mẫu

Yêu cầu đặt P201/A, GV22, ngày 07/09, 09:30–10:30 có hai xung đột phòng:

- Với BK01: phòng còn bị chiếm tới 09:40. Khoảng giao nhau là [09:30, 09:40), dài 10 phút.
- Với BK02: tại lúc kiểm tra, giữ chỗ vẫn còn hiệu lực. Khoảng chiếm phòng của yêu cầu mới là [09:30, 10:40), giao khoảng chiếm phòng BK02 [09:40, 11:10) tại [09:40, 10:40), dài 60 phút.

Không có trùng giảng viên vì GV22 khác các giảng viên hiện có. Đổi giảng viên không giải quyết được hai xung đột phòng này.

Yêu cầu cho GV17 dạy ở P301/B ngày 07/09 từ 09:40 đến 10:40 không giao giờ dạy BK01, nhưng chỉ có 10 phút để chuyển từ A sang B. So với mức 20 phút, thiếu 10 phút. Kết quả phải nêu lỗi chuyển tiếp giảng viên thay vì báo “trùng phòng”.

### 10.3. Hồ sơ quyết định và kết quả xác nhận hoàn chỉnh

Ca sản phẩm mẫu sau là **một diễn tiến độc lập** trên bảng BK01–BK04. Mã đặt chỗ được tạo trong ca này không bổ sung vào đầu vào các bài thực hành bên dưới.

Cán bộ gửi yêu cầu **SM01** cho một buổi của EDU201-N01: ngày 07/09/2026, 09:30–10:30, GV22, P201/A. Tại 06/09/2026, 16:00, bộ phận xếp lịch nhận được phiếu sau:

| Trường của phiếu SM01 | Giá trị hoàn chỉnh |
|---|---|
| Cơ sở đào tạo / kỳ / chương trình | Minh Hòa / HK1-2026 / CNTT-K2026-v1, khóa 2026 |
| Căn cứ | MH-XS-2026.1, hiệu lực với ngày diễn ra buổi; giờ UTC+07:00 |
| Phạm vi kiểm tra | Một buổi; GV22; P201/A; toàn bộ BK01–BK04 và tình trạng dữ liệu đã nêu ở 10.1 |
| Khoảng dạy / chiếm phòng đề nghị | [09:30, 10:30) / [09:30, 10:40), ngày 07/09 |
| Kết luận xem trước | Bị chặn; chưa tạo đặt chỗ hoặc công bố lịch |
| Phát hiện SM01-1 | Quy tắc phòng có đệm: giao BK01 tại P201/A trong [09:30, 09:40), 10 phút |
| Phát hiện SM01-2 | Quy tắc giữ chỗ còn hiệu lực: giao BK02 tại P201/A trong [09:40, 10:40), 60 phút |
| Giảng viên | Không phát hiện xung đột GV22 trong phạm vi đã xác minh |
| Hướng sửa | Chọn P202/A nếu vẫn đáp ứng điều kiện phòng; đổi giảng viên không sửa được hai lỗi phòng |

Cán bộ chọn **SM01-R2**, giữ nguyên ngày, giờ và GV22, đổi sang P202/A. Tại 16:05 cùng ngày kiểm tra, giả định không có thay đổi ngoài bảng: BK03 đã hủy có hiệu lực nên không chặn P202. Luồng xác nhận kiểm tra lại, tạo một đặt chỗ **SM-BK01** gắn với buổi **SM-S01**, trạng thái đã xác nhận, giờ dạy [09:30, 10:30), chiếm P202/A [09:30, 10:40), GV22 [09:30, 10:30), căn cứ MH-XS-2026.1. Hồ sơ lưu người xác nhận theo tài khoản thực tế, thời điểm 06/09/2026 16:05 UTC+07:00, các phiên bản dữ liệu đã dùng và liên kết SM01 → SM01-R2 → SM-BK01. Người nhận thông báo chỉ gồm GV22, người học có lần đăng ký hiệu lực vào buổi này và đơn vị quản lý P202 theo phân quyền.

Các tiêu chí nghiệm thu cho sản phẩm này:

| Mã | Given — dữ kiện | When — thao tác | Then — kết quả phải quan sát được |
|---|---|---|---|
| SM-AC1 | Bảng BK01–BK04 tại 16:00 và yêu cầu SM01 | Xem trước | Có đủ hai lỗi phòng, số phút tương ứng 10 và 60; không tự giữ phòng |
| SM-AC2 | SM01-R2, BK03 đã hủy, không có thay đổi khác tới 16:05 | Xác nhận | Tạo đúng một SM-BK01 và SM-S01; lưu căn cứ cùng kết quả kiểm tra hiện hành |
| SM-AC3 | Một hoạt động độc lập vừa xác nhận P202/A cùng khoảng trước SM01-R2 | Xác nhận SM01-R2 | Chặn theo dữ liệu mới, nêu tài nguyên vừa bận; không tạo lịch chồng hoặc báo thành công một phần |
| SM-AC4 | SM01-R2 đã xác nhận nhưng phản hồi bị mất | Gửi lại cùng mã yêu cầu xác nhận | Trả kết quả đã có, không tạo thêm buổi hoặc đặt chỗ |
| SM-AC5 | Nguồn lịch bắt buộc của phòng chưa xác minh | Xem trước hoặc xác nhận | Không trả kết luận đã xác minh không trùng; chỉ rõ nguồn còn thiếu theo quy trình cơ sở |

Ba lựa chọn thiết kế cần giải thích được:

1. **Lưu khoảng chiếm dụng riêng với giờ dạy:** lỗi với BK01 nằm ở thời gian dọn phòng, nên so giờ dạy đơn thuần sẽ bỏ sót.
2. **Tách phát hiện theo tài nguyên và căn cứ:** cán bộ thấy hai nguyên nhân độc lập; đổi GV22 không làm P201 hết bận, còn đổi phòng phải kiểm chứng lại điều kiện sử dụng.
3. **Tách xem trước với quyền giữ tài nguyên:** SM01 không giữ phòng; SM01-R2 chỉ được cấp khi kiểm tra hiện hành thành công. SM-AC3 là nhánh tranh chấp bắt buộc, SM-AC4 bảo vệ khỏi gửi lặp do mạng.

Nếu SM01-R2 là phương án thay thế một lịch đã công bố, xác nhận thất bại phải giữ nguyên lịch cũ. Không giải phóng phòng cũ ngay khi người dùng mở màn hình đổi phòng.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| So “thứ Hai, tiết 1–3” rồi báo mọi tuần đều trùng | Bỏ mất ngày học và ngoại lệ; chặn nhầm hai buổi 07/09 và 14/09 | Khai triển lịch theo mốc tuần, ngày nghỉ, hủy/bù; chỉ so các buổi có ngày giờ thực tế liên quan |
| Dùng phép so có dấu bằng ở hai đầu và báo buổi 09:30 trùng buổi kết thúc 09:30 | Không chốt biên khoảng; báo nhầm tiếp giáp hoặc bỏ sót đệm | Dùng hai bất đẳng thức nghiêm ngặt của [bắt đầu, kết thúc); tính thêm đệm thành khoảng chiếm phòng trước khi so |
| Phòng khác nhau nên cho GV17 chuyển A → B trong 10 phút | Chỉ xét giao giờ, bỏ ràng buộc chuyển tiếp; lịch không thực hiện được | Tra đúng chiều A → B của MH-XS-2026.1; báo thiếu 10 phút so với yêu cầu 20 phút |
| Sửa BK01 nhưng loại toàn bộ P201 khỏi kiểm tra | Loại sai phạm vi tự trùng; có thể cấp đè BK02 | Chỉ loại đúng BK01 và phiên bản đang sửa, vẫn kiểm tra BK02 cùng mọi chiếm dụng liên quan |
| Màn hình còn hiển thị giữ chỗ nên chặn BK02 cả sau 17:00 | Coi nhãn trạng thái lưu đệm là nguồn quyết định; từ chối sai tài nguyên đã giải phóng | Đánh giá hạn giữ chỗ tại thời điểm quyết định; từ đúng 17:00 BK02 không còn chặn trong ví dụ |
| Hai yêu cầu đều lưu vì cùng có ảnh chụp phòng trống | Kiểm tra tách rời cấp tài nguyên; phát sinh hai lịch độc lập chồng nhau | Xác nhận nhất quán, kiểm tra phiên bản hiện hành; chỉ một yêu cầu xung đột thắng, yêu cầu còn lại nhận lý do và kiểm tra lại |
| Nguồn lịch khoa khác chưa đồng bộ nhưng vẫn hiện “không trùng” | Đồng nhất “không có bản ghi” với “đã xác minh”; cán bộ công bố dựa trên dữ liệu thiếu | Trả phạm vi chưa xác minh và nguồn cần bổ sung; không dùng quyền bỏ qua để che xung đột vật lý |

## Bài thực hành

Dùng nguyên bảng BK01–BK04 và chính sách ở mục 10.1, **không dùng SM-BK01**. Mỗi bài là một phương án độc lập, không cộng dồn kết quả. Với mỗi yêu cầu, xác định:

1. Trạng thái: đạt kiểm tra, bị chặn hay chưa đủ dữ liệu.
2. Tài nguyên và đặt chỗ liên quan.
3. Khoảng giao nhau hoặc thời gian chuyển tiếp thiếu.
4. Điều kiện phải kiểm tra lại trước khi xác nhận.

| Bài | Đầu vào và yêu cầu đầu ra |
|---|---|
| 1 — A, cơ bản | Ngày 07/09, 09:30–10:30, P202/A, GV17; kiểm tra lúc 06/09, 16:00. Viết kết luận có căn cứ cho phòng và giảng viên |
| 2 — D, phân biệt ngày | Ngày 14/09, 09:30–10:30, P202/A, GV17; kiểm tra lúc 06/09, 16:00. Liệt kê đặt chỗ liên quan và lý do không xét trùng trực tiếp với 07/09 |
| 3 — B, giữ chỗ còn hiệu lực | Ngày 07/09, 09:40–10:40, P201/A, GV22; kiểm tra lúc 06/09, 16:00. Tính khoảng giao nhau và số phút; giải thích biên kết thúc BK01 |
| 4 — C, hết hạn | Ngày 07/09, 09:40–10:40, P201/A, GV22; kiểm tra lúc 06/09, 17:01; không có thay đổi nào khác. Viết kết quả và điểm cần kiểm tra lại khi xác nhận |
| 5 — F, chuyển cơ sở | Ngày 07/09, 09:40–10:40, P301/B, GV17; kiểm tra lúc 06/09, 16:00. Xác định loại lỗi, số phút thiếu và giờ sớm nhất có thể bắt đầu với cùng các điều kiện còn lại |
| 6 — E, sửa và nghiệm thu | Sửa đúng BK01, giữ ngày/phòng/GV17, đổi giờ thành 08:00–09:20; kiểm tra lúc 06/09, 16:00. Viết kết luận và hai tiêu chí Given–When–Then: không tự trùng; không mất lịch cũ khi xác nhận thất bại |

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **A. Đạt kiểm tra trong phạm vi dữ kiện.** BK01 kết thúc giờ dạy lúc 09:30, cùng cơ sở A nên chuyển tiếp bằng 0 được cho phép. P202 không bị BK03 chặn vì việc hủy đã có hiệu lực. Phòng P201 còn dọn tới 09:40 không ảnh hưởng P202. Vẫn cần xác nhận lại trên dữ liệu hiện hành khi lưu.

2. **D. Đạt kiểm tra trong phạm vi dữ kiện.** Chỉ BK04 cùng ngày có liên quan tới GV17, kết thúc lúc 09:30; chuyển trong cơ sở A không cần đệm giảng viên. Các buổi 07/09 không thể gây trùng trực tiếp với 14/09. P202 trống. Khi lưu vẫn kiểm tra lại chiếm dụng có hiệu lực, trạng thái nguồn và phiên bản chính sách.

3. **B. Bị chặn do phòng với BK02.** Khoảng chiếm phòng mới [09:40, 10:50) giao BK02 [09:40, 11:10) trong 70 phút. BK01 chiếm P201 tới đúng 09:40 nên không giao theo quy ước nửa mở. Giữ chỗ BK02 vẫn có hiệu lực tại 16:00. GV22 không trùng theo bảng; chỉ có thể xác nhận phương án đã giải quyết lỗi phòng và kiểm tra lại nguồn hiện hành.

4. **C. Đạt kiểm tra trong phạm vi dữ kiện mới.** BK02 đã hết hiệu lực giữ chỗ; BK01 kết thúc chiếm phòng tại 09:40. Không được tái sử dụng kết quả B mà bỏ qua việc kiểm tra thời điểm hết hạn. Khi xác nhận vẫn phải chống tranh chấp, kiểm tra dữ liệu mới và cấp tài nguyên nhất quán; kết quả xanh không phải đặt chỗ.

5. **F. Bị chặn do chuyển tiếp giảng viên.** GV17 có 10 phút sau BK01, trong khi A → B cần 20 phút; thiếu 10 phút. Phòng P301 không có xung đột theo dữ liệu đã cho. Giờ bắt đầu sớm nhất theo ràng buộc này là 09:50, nhưng phương án đã đổi giờ vẫn phải được kiểm tra đầy đủ trước khi xác nhận.

6. **E. Đạt kiểm tra trong phạm vi dữ kiện.** Loại đúng đặt chỗ BK01 đang được sửa khỏi so sánh tự trùng. Khoảng chiếm phòng mới kết thúc 09:30, trước BK02 bắt đầu 09:40. Không được loại BK02 chỉ vì nó cùng phòng. Việc sửa phải giữ đúng phiên bản BK01 và không làm mất lịch cũ nếu xác nhận thất bại.

   - **Không tự trùng:** Given đang sửa BK01 với đúng phiên bản và bảng đã cho, When kiểm tra 08:00–09:20, Then không trả lỗi với chính BK01, vẫn xét BK02 và các chiếm dụng khác; kết quả đạt vì khoảng mới kết thúc 09:30.
   - **Không mất lịch cũ:** Given BK01 vẫn có hiệu lực và phương án đổi chưa xác nhận, When xác nhận thất bại do phiên bản cũ hoặc nguồn bắt buộc chưa xác minh, Then BK01 cũ còn nguyên, không tạo bản mới hiệu lực và không gửi thông báo đổi lịch thành công. Điều này tránh giải phóng phòng trước khi có lịch thay thế hợp lệ.

</details>

## Câu hỏi tự kiểm tra

1. Hai cán bộ cùng xác nhận một phòng và giờ còn trống cho hai hoạt động độc lập. Có được cả hai cùng thành công không, và bên không được cấp phòng cần nhận gì?
2. Nếu chưa nhận được lịch bảo trì phòng từ đơn vị quản lý, có đủ cơ sở kết luận phòng “đã xác minh không trùng” không?
3. Nếu lịch của lớp dành cho khóa 2026 không trùng phòng hoặc giảng viên, có thể kết luận mọi sinh viên đều đăng ký được không?
4. Vì sao không dùng mã học phần làm khóa tài nguyên để phát hiện trùng, và khi nào hai lớp có thể cùng dùng một phòng?
5. Hai chuỗi cùng thứ và giờ có luôn trùng không? Ngoại lệ học bù có thể làm thay đổi kết luận thế nào?
6. Người có quyền quản trị phê duyệt “bỏ qua” có làm xung đột hiện diện của một giảng viên biến mất không? Cần thay đổi điều gì trong thực tế?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Tối đa một trong hai hoạt động độc lập được nhận cùng phòng và giờ đó. Yêu cầu còn lại phải nhận lý do tài nguyên vừa bận và được kiểm tra phương án khác, vì hai kết quả xem trước không bảo đảm quyền chiếm dụng.
2. **Chưa đủ cơ sở.** Kết quả phải đánh dấu phạm vi phòng chưa xác minh theo quy trình của đơn vị; không có bản ghi bảo trì chưa chứng minh không có bảo trì.
3. **Chưa thể kết luận.** Cần xét chương trình CNTT-K2026-v1, tiên quyết, lịch cá nhân, hạn mức tín chỉ, lần đăng ký, điều kiện học lại và sức chứa theo phiên bản chính sách học vụ của cơ sở. Danh sách chờ không tự tạo lần đăng ký hiệu lực hoặc bảo đảm nhận vào lớp; đây là kiểm tra khác với chiếm dụng phòng/giảng viên.
4. **Học phần không phải buổi chiếm dụng.** Hai lớp cùng học phần có thể tổ chức riêng; chỉ khi có một hoạt động học ghép được mô hình hóa và phê duyệt thì mới đếm một đặt chỗ chung. Vẫn phải kiểm tra tổng sức chứa và yêu cầu hiện diện.
5. **Không luôn trùng.** Phải khai triển tập ngày có hiệu lực. Hai chuỗi ban đầu khác ngày có thể phát sinh xung đột khi một buổi bù được thêm đúng ngày của chuỗi kia; kiểm tra chỉ nhãn thứ/tiết sẽ không thấy thay đổi này.
6. **Không.** Quyền duyệt không tạo khả năng hiện diện ở hai nơi. Phải đổi giờ, phân công người thay thế đủ điều kiện hoặc chuyển thành hoạt động chung có tổ chức thật sự, rồi kiểm tra lại tài nguyên và lưu căn cứ thay đổi.

</details>

## 12. Các tình huống biên cần mô tả trong yêu cầu

| Tình huống | Quyết định cần làm rõ |
|---|---|
| Một buổi đổi phòng giữa giờ | Chia thành các đoạn chiếm phòng; kiểm tra thời gian di chuyển nếu giảng viên/người học phải đổi địa điểm |
| Đồng giảng hai người | Kiểm tra mọi người phải có mặt trong từng đoạn, không chỉ giảng viên chính |
| Giảng viên thay thế một buổi | Chỉ thay phân công trong phạm vi được duyệt; giải phóng và giữ chỗ tương ứng một cách nhất quán |
| Dùng toàn hội trường trong khi phòng con đã bận | Coi là xung đột không gian dù mã phòng khác nhau |
| Phòng vừa đổi tên | Chuẩn hóa định danh để không tạo hai lịch cho một phòng vật lý |
| Hai lớp học ghép | Một hoạt động chung có quan hệ chính thức; đếm tài nguyên một lần, kiểm tra tổng sức chứa riêng |
| Học bù vào ngày nghỉ | Xác minh buổi được phép tổ chức, phòng và giảng viên thực sự sẵn sàng; không miễn trùng tự động |
| Nguồn lịch khoa khác chưa cập nhật | Ghi trạng thái chưa xác minh hoặc chặn theo chính sách, không lấy dữ liệu cũ làm bằng chứng phòng trống |
| Phương án sửa đang chờ duyệt | Lịch cũ tiếp tục có hiệu lực đến khi thay đổi được xác nhận theo quy trình |
| Giữ chỗ vừa hết hạn khi người dùng bấm lưu | Đánh giá hiệu lực tại thời điểm quyết định, không theo màu trạng thái trên màn hình |
| Chuỗi lịch đổi chính sách giữa kỳ | Xác định phiên bản áp dụng cho từng buổi, lưu căn cứ, không sửa ngầm kết quả lịch sử |
| Lịch thi được bổ sung sau lịch học | Kiểm tra chiếm dụng giảng viên và phòng chung; lần thi vẫn là đối tượng nghiệp vụ riêng |

Nếu việc công nhận tín chỉ hoặc phúc khảo làm thay đổi nhu cầu học, dữ liệu đó có thể dẫn đến thay đổi lần đăng ký hoặc nhu cầu mở lớp theo chính sách học vụ. Nó không tự giải phóng phòng hay xóa lịch đã công bố. Mọi điều chỉnh tài nguyên vẫn phải đi qua thay đổi lịch có kiểm soát.

## 13. Tiêu chí chấp nhận gợi ý

Các tiêu chí phải gắn với chính sách đang thử nghiệm. Với MH-XS-2026.1:

1. **Giao nhau về giảng viên:** khi cùng một giảng viên được gán hai buổi độc lập cùng ngày có khoảng giờ dạy giao nhau, hệ thống chặn và chỉ rõ các buổi liên quan.
2. **Đệm phòng:** khi buổi mới bắt đầu trước khi hết 10 phút dọn phòng của buổi trước, hệ thống báo trùng phòng dù giờ giảng dạy không giao nhau.
3. **Biên tiếp giáp:** khi khoảng chiếm phòng trước kết thúc đúng lúc khoảng mới bắt đầu, không báo trùng phòng chỉ vì hai mốc bằng nhau.
4. **Chuyển cơ sở:** khi GV17 chuyển A → B mà khoảng trống nhỏ hơn 20 phút, hệ thống báo số phút thiếu.
5. **Ngày khác nhau:** hai buổi cùng thứ và giờ nhưng khác ngày không bị báo trùng trực tiếp.
6. **Giữ chỗ:** trước hạn hết hiệu lực, giữ chỗ chặn yêu cầu khác; từ thời điểm hết hạn thì không còn chặn theo quy tắc đã chốt.
7. **Sửa chính mình:** sửa BK01 không tạo lỗi tự trùng nhưng vẫn kiểm tra đầy đủ với các đặt chỗ khác.
8. **Đồng thời:** hai yêu cầu xác nhận xung đột không cùng thành công; bên thua nhận được lý do rõ ràng.
9. **Không mất lịch cũ:** nếu đổi phòng hoặc đổi chuỗi thất bại, bản lịch có hiệu lực trước đó không bị mất.
10. **Thiếu dữ liệu:** chưa xác định được giảng viên, phòng hoặc nguồn lịch bắt buộc thì không trả kết quả “đã xác minh không trùng”.
11. **Đủ phạm vi:** kết quả chuỗi bao phủ tất cả ngày thực tế, gồm các buổi bù và ngoại lệ có hiệu lực.
12. **Truy vết:** có thể xác định ai xác nhận lịch, theo dữ liệu và phiên bản chính sách nào.

Với ngoại lệ được phê duyệt, phải ghi điều gì đã thay đổi về sự thật nghiệp vụ. Ví dụ đổi sang học ghép có tổ chức hoặc phân công người thay thế là thay đổi mô hình hoạt động. Quyền quản trị không làm một giảng viên có thể hiện diện ở hai nơi cùng lúc; không dùng nút “bỏ qua” để che một xung đột vật lý chưa được giải quyết.

## Checklist nghiệm thu

- [ ] Mỗi kết quả chỉ rõ cơ sở đào tạo, phiên bản chính sách, căn cứ chọn phiên bản và thời điểm kiểm tra.
- [ ] Mọi chuỗi đã khai triển thành ngày giờ cụ thể, đúng múi giờ, ngày hủy và buổi bù có hiệu lực.
- [ ] Kiểm thử hai khoảng tiếp giáp cho kết quả không giao; kiểm thử riêng phần đệm phòng vẫn phát hiện được xung đột.
- [ ] Mọi giảng viên phải có mặt được kiểm tra bằng định danh ổn định, gồm cả đồng giảng và thay thế từng buổi.
- [ ] Phòng chuẩn hóa tên cũ/mới và quan hệ không gian loại trừ; thử được ca phòng cha bận vì phòng con.
- [ ] Chuyển cơ sở được kiểm tra đủ hai phía trước/sau của buổi mới, đúng chiều di chuyển; thiếu quy tắc không bị coi là 0 phút.
- [ ] Có ca giữ chỗ trước, đúng và sau hạn hết hiệu lực; lịch đang xin hủy không được giải phóng sớm ngoài chính sách.
- [ ] Sửa một đặt chỗ chỉ loại tự trùng đúng danh tính và phiên bản; các buổi khác trong cùng lớp vẫn được kiểm tra.
- [ ] Hai yêu cầu xung đột đồng thời không cùng thành công; gửi lại cùng yêu cầu không tạo thêm buổi hay đặt chỗ.
- [ ] Thay đổi thất bại giữ nguyên lịch cũ; thay đổi chuỗi không âm thầm lưu một phần trái quy tắc đã công bố.
- [ ] Nguồn bắt buộc chưa xác minh tạo kết quả rõ phạm vi thiếu, không xuất kết luận xanh cho toàn bộ lịch.
- [ ] Báo cáo nêu từng buổi, tài nguyên, khoảng giao hoặc số phút thiếu; thông báo và chi tiết lịch nguồn tuân thủ quyền truy cập.

## 14. Tóm tắt

Phát hiện trùng lịch cần đi từ buổi học thực tế tới từng tài nguyên, khoảng chiếm dụng và chính sách có hiệu lực. Các điểm then chốt là:

- Phân biệt học phần, lớp học phần, buổi học, kỳ học, lần đăng ký và lần thi.
- Khai triển lịch lặp thành ngày giờ cụ thể trước khi so sánh.
- Kiểm tra cả giao giờ, khoảng đệm, di chuyển và quan hệ không gian.
- Tính đúng trạng thái giữ chỗ, hủy và phiên bản thay đổi.
- Không biến dữ liệu thiếu thành kết luận “không trùng”.
- Kiểm tra lại và cấp tài nguyên nhất quán khi xác nhận.
- Trả bằng chứng đủ rõ để cán bộ sửa lịch và giải thích quyết định.

Một lịch không trùng giảng viên và phòng là điều kiện cần để tổ chức đào tạo, chưa phải bằng chứng mọi điều kiện học vụ hoặc đăng ký của người học đều đã đạt.

## Tài liệu tham khảo

Các nguồn sau dùng để tra mô hình thời gian và trao đổi lịch khi phân tích tích hợp; không thay thế quy chế học vụ hay chính sách cấp phòng của cơ sở đào tạo. Các giá trị đệm, giữ chỗ và chuyển tiếp MH-XS-2026.1 là giả định của tình huống, không phải quy tắc do RFC quy định.

1. **IETF / RFC Editor — [RFC 5545: Internet Calendaring and Scheduling Core Object Specification (iCalendar)](https://www.rfc-editor.org/rfc/rfc5545).** Tra VEVENT, DTSTART/DTEND, RRULE, EXDATE và RECURRENCE-ID để biểu diễn buổi thực tế, chuỗi lặp và ngoại lệ; đối chiếu VFREEBUSY khi lấy dữ liệu bận/rảnh.
2. **IETF / RFC Editor — [RFC 4791: Calendaring Extensions to WebDAV (CalDAV)](https://www.rfc-editor.org/rfc/rfc4791).** Tra mô hình tài nguyên lịch, truy vấn khoảng thời gian và free-busy-query khi tổng hợp lịch từ nhiều nguồn; kết quả truy vấn không tự cấp quyền đặt phòng.
3. **IETF / RFC Editor — [RFC 7953: Calendar Availability](https://www.rfc-editor.org/rfc/rfc7953).** Tra VAVAILABILITY và cách xác định khoảng sẵn sàng/không sẵn sàng để phân biệt “không thấy lịch lớp” với “tài nguyên có thể sử dụng”.
