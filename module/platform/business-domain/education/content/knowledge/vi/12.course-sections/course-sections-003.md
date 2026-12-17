# Lớp lý thuyết gắn với nhiều nhóm thực hành

> **Trọng tâm bài học:** Phân tích cách một lần đăng ký học phần liên kết lớp lý thuyết với đúng nhóm thực hành, đồng thời kiểm soát sức chứa và lịch của toàn bộ tổ hợp. **Nguyên tắc cốt lõi:** Chỉ xác nhận hoặc đổi nhóm khi cả gói hợp lệ theo chương trình áp dụng cho khóa và phiên bản chính sách của cơ sở, không để lại đăng ký thiếu thành phần, chỗ bị chiếm dở dang hay phí trùng.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký, phân nhóm và lần thi trong mô hình LT–TH.
- Thiết lập các gói LT–TH hợp lệ và tính chỗ còn sử dụng được theo từng thành phần, thay vì chỉ cộng tổng sức chứa.
- Kiểm chứng tiên quyết, công nhận tín chỉ, lịch học và ngoại lệ bảo lưu theo đúng CT-CNTT-K27-v1 và CS-A/HV-2027.1.
- Xác định kết quả khi hai yêu cầu tranh suất cuối, khi xét danh sách chờ và khi đổi nhóm thất bại.
- Đặc tả đầu ra, lịch sử, nghĩa vụ phí và tiêu chí nghiệm thu cho một lần đăng ký hoặc chuyển nhóm hoàn chỉnh.

## 1. Bài toán tổ chức lớp

Một học phần có thể được tổ chức thành một lớp lý thuyết dùng chung, trong khi người học được chia vào nhiều nhóm thực hành nhỏ. Ví dụ, 60 sinh viên học cùng giảng đường nhưng chia thành ba nhóm phòng máy, mỗi nhóm tối đa 20 người.

Nghiệp vụ cần trả lời đồng thời:

- Sinh viên đã đăng ký học phần nào, trong kỳ học nào?
- Sinh viên thuộc lớp lý thuyết và nhóm thực hành nào?
- Một lần đăng ký cần chiếm bao nhiêu loại chỗ?
- Khi đổi nhóm, dữ liệu điểm danh, điểm quá trình và học phí bị ảnh hưởng thế nào?
- Nếu hai người cùng đăng ký suất cuối, ai được xác nhận?
- Nếu lớp lý thuyết còn chỗ nhưng nhóm phù hợp đã đầy, người học được xử lý ra sao?

Nếu chỉ lưu một mã lớp duy nhất, hệ thống khó kiểm soát nhóm nhỏ. Nếu coi lý thuyết và thực hành là hai học phần độc lập, hệ thống lại có thể tính trùng tín chỉ, thu trùng học phí hoặc để người học đăng ký thiếu thành phần bắt buộc.

Bài này tập trung vào mô hình nghiệp vụ lớp học phần có nhiều thành phần học tập. Các ví dụ dùng dữ liệu và chính sách giả lập, không đại diện cho quy chế của một cơ sở đào tạo có thật.

## 2. Các đối tượng phải phân biệt

| Đối tượng | Ý nghĩa trong bài | Ví dụ |
|---|---|---|
| Học phần | Đơn vị kiến thức có mã, yêu cầu và giá trị tín chỉ theo phiên bản chương trình | CS220, Cơ sở dữ liệu, 3 tín chỉ |
| Kỳ học | Khoảng thời gian tổ chức giảng dạy, đăng ký và đánh giá | HK1-2027-2028 |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ, có phạm vi tuyển người học và đơn vị phụ trách | CS220-L01 |
| Thành phần lý thuyết | Phần học chung của lớp học phần | LT01 thuộc CS220-L01 |
| Nhóm thực hành | Nhóm tổ chức phần thực hành, gắn với lớp học phần và có lịch, giảng viên, sức chứa riêng | TH01, TH02, TH03 thuộc CS220-L01 |
| Lần đăng ký | Một hồ sơ sinh viên đăng ký học phần trong một đợt/kỳ cụ thể, có trạng thái và lịch sử | DK-1042 |
| Phân nhóm | Việc gán lần đăng ký vào thành phần/nhóm được chọn, có hiệu lực theo thời gian | DK-1042 học LT01 và TH02 |
| Lần thi | Một lần sinh viên tham gia đánh giá thi theo điều kiện và quy định áp dụng | THI-220-1042-01 |
| Phiên bản chương trình | Cấu trúc và yêu cầu học tập áp dụng cho khóa/ngành của sinh viên | CT-CNTT-K27-v1 |
| Phiên bản chính sách học vụ | Bộ quy tắc có phạm vi, thời gian hiệu lực và thẩm quyền ban hành | CS-A/HV-2027.1 |

Trong bài này, CS220-L01 là lớp học phần bao gồm một thành phần lý thuyết và ba nhóm thực hành. Một số cơ sở gọi từng nhóm thực hành là “lớp thực hành” và cấp mã lớp riêng. Cần thống nhất từ điển với cơ sở triển khai, nhưng vẫn phải giữ được quan hệ thành phần và quy tắc đăng ký liên kết.

Các ranh giới quan trọng:

1. Học lại CS220 ở kỳ sau tạo lần đăng ký mới. Không sửa lần đăng ký cũ thành kỳ mới.
2. Đổi TH01 sang TH02 trong cùng lớp học phần thường là thay đổi phân nhóm của cùng lần đăng ký, nếu chính sách cho phép.
3. Thi lại không tự động tạo lần đăng ký học lại. Hai nghiệp vụ có điều kiện và hồ sơ khác nhau.
4. Tín chỉ của CS220 được ghi nhận theo kết quả học phần; không cộng riêng 3 tín chỉ lý thuyết và 3 tín chỉ thực hành.
5. Công nhận tín chỉ phải chỉ rõ được công nhận toàn học phần hay chỉ một yêu cầu/thành phần. Không suy diễn từ một nhãn “đã học”.

## 3. Tình huống xuyên suốt và phạm vi chính sách

### 3.1. Cấu hình của cơ sở giả lập

Cơ sở đào tạo A ban hành chính sách **CS-A/HV-2027.1**, áp dụng cho đăng ký CS220 trong **HK1-2027-2028** của ngành CNTT, khóa K27, theo **CT-CNTT-K27-v1**.

Trong tình huống này:

- CS220 có 3 tín chỉ, gồm lý thuyết và thực hành bắt buộc.
- Sinh viên phải đạt học phần CS110 hoặc có quyết định công nhận tương đương hợp lệ trước khi xác nhận đăng ký CS220.
- Mỗi lần đăng ký CS220 phải chọn đúng một lớp lý thuyết và đúng một nhóm thực hành thuộc cùng lớp học phần.
- Đăng ký đồng thời nhiều nhóm thực hành của cùng lần đăng ký không được phép.
- Không được có hai lần đăng ký đang có hiệu lực cho CS220 trong cùng kỳ.
- Không chấp nhận trùng lịch các buổi bắt buộc, kể cả khi trùng chỉ một buổi.
- Học lại yêu cầu đăng ký đủ hai thành phần. Bảo lưu riêng điểm thực hành chỉ được xét khi có quyết định cá biệt hợp lệ theo chính sách này.
- Học phí giả lập của CS220 là 1.500.000 đồng cho một lần đăng ký được tính phí, không phải cho từng thành phần.
- Danh sách chờ theo lựa chọn nhóm của sinh viên; không tự chuyển sinh viên sang nhóm họ chưa chấp thuận.
- Mọi ngoại lệ phải có loại ngoại lệ, người có thẩm quyền, phạm vi và thời gian hiệu lực; không dùng ghi chú tự do để bỏ qua kiểm tra.

Đây là bộ quy tắc học tập được đặt ra cho bài. Khi triển khai thực tế, phải tra cứu chính sách đúng cơ sở, hệ đào tạo, khóa và thời điểm. Không coi ngưỡng đạt, cách học lại, bảo lưu điểm hay cách thu phí ở ví dụ là quy định chung cho mọi trường.

### 3.2. Lớp học phần và các nhóm

Quy ước một tiết dài 50 phút; khoảng thời gian được xét theo dạng **[giờ bắt đầu, giờ kết thúc)**. Hai buổi liền kề không giao nhau về thời gian, nhưng vẫn phải kiểm tra yêu cầu di chuyển nếu cơ sở có quy định.

| Thành phần | Lịch tuần 1–15 | Sức chứa được duyệt | Địa điểm | Phụ trách |
|---|---|---:|---|---|
| LT01 | Thứ Hai, 08:00–09:40 | 60 | Giảng đường A1 | Giảng viên LT |
| TH01 | Thứ Ba, 08:00–09:40 | 20 | Phòng máy M1 | Giảng viên TH-A |
| TH02 | Thứ Tư, 08:00–09:40 | 20 | Phòng máy M1 | Giảng viên TH-B |
| TH03 | Thứ Năm, 08:00–09:40 | 20 | Phòng máy M2 | Giảng viên TH-C |

Ba nhóm thực hành là **các lựa chọn thay thế nhau**, không phải ba buổi thực hành mà mọi sinh viên đều phải học.

Nếu chương trình yêu cầu vừa học phòng máy vừa học xưởng, cần mô hình hai loại thành phần bắt buộc, mỗi loại chọn nhóm tương ứng. Không thể dùng quy tắc “chọn một nhóm bất kỳ” của bài này cho cấu trúc đó.

## 4. Quan hệ lớp cha, nhóm con và gói đăng ký

### 4.1. Mô hình khái niệm

```mermaid
flowchart TD
    HP["Học phần CS220"] --> LHP["Lớp học phần CS220-L01, HK1-2027-2028"]
    LHP --> LT["Thành phần lý thuyết LT01"]
    LHP --> TH1["Nhóm thực hành TH01"]
    LHP --> TH2["Nhóm thực hành TH02"]
    LHP --> TH3["Nhóm thực hành TH03"]
    SV["Sinh viên"] --> DK["Lần đăng ký DK-1042"]
    DK --> LHP
    DK --> PLT["Phân vào LT01"]
    DK --> PTH["Phân vào đúng một nhóm TH"]
```

Gói đăng ký là tập thành phần phải được xác nhận cùng nhau. Với cấu hình trên, các gói hợp lệ là:

- CS220-L01 + LT01 + TH01.
- CS220-L01 + LT01 + TH02.
- CS220-L01 + LT01 + TH03.

Không hợp lệ:

- Chỉ LT01 hoặc chỉ TH02.
- LT01 + TH01 + TH02.
- LT01 của CS220-L01 đi cùng nhóm thực hành của CS220-L02, khi chưa có cấu hình liên kết được duyệt.

Liên kết không nên dựa vào việc mã nhóm có tiền tố giống nhau. Cần quan hệ dữ liệu rõ ràng, có thể kiểm tra được nhóm đang thuộc lớp nào và liên kết có hiệu lực trong kỳ nào.

### 4.2. Các đại lượng cần quản lý riêng

- **Sức chứa học vụ:** số người được đơn vị đào tạo cho phép học.
- **Giới hạn tài nguyên:** số người phòng học, thiết bị hoặc cách tổ chức buổi học có thể phục vụ.
- **Chỉ tiêu dành riêng:** số chỗ tạm giữ cho khóa/ngành/đối tượng trong phạm vi sức chứa, không phải chỗ cộng thêm.
- **Số đang chiếm chỗ:** các đăng ký đã xác nhận và các giữ chỗ còn hiệu lực, nếu cơ sở có cơ chế giữ chỗ.
- **Số người chờ:** nhu cầu chưa được xác nhận, không tính thành người đã chiếm chỗ.

Trong luồng đăng ký trực tiếp của tình huống A, không có giữ chỗ trước xác nhận; cơ chế giữ chỗ của lời mời từ danh sách chờ được quy định riêng ở phần 9. Tình huống không có chỉ tiêu dành riêng. Một đăng ký thành công chiếm **một chỗ LT01 và một chỗ của nhóm thực hành đã chọn**.

Với ba nhóm 20 người, tổng giới hạn thực hành là 60, phù hợp với LT01 có 60 chỗ. Tuy nhiên, hai tổng bằng nhau chưa chứng minh mọi sinh viên đều có gói hợp lệ: có người chỉ rảnh TH01, có người không đủ điều kiện học phần hoặc chỉ tiêu bị giới hạn theo đối tượng.

Nếu mở thêm TH04 có 20 chỗ mà LT01 vẫn giới hạn 60 thì lớp vẫn không được nhận 80 sinh viên. Ngược lại, tăng LT01 lên 80 trong khi tổng thực hành vẫn là 60 cũng chưa tạo thêm 20 gói hoàn chỉnh.

## 5. Các bất biến nghiệp vụ

Bất biến là điều kiện phải luôn đúng sau khi một giao dịch nghiệp vụ kết thúc, không chỉ đúng lúc màn hình vừa hiển thị.

| Mã | Bất biến | Hậu quả nếu vi phạm |
|---|---|---|
| LK-01 | Mọi nhóm thực hành được chọn phải thuộc tập liên kết được phép của lớp lý thuyết | Ghép sai kế hoạch giảng dạy, sai danh sách |
| LK-02 | Một lần đăng ký được xác nhận có đủ thành phần theo cấu hình áp dụng: mặc định một LT và một TH; miễn/bảo lưu phải có quyết định hợp lệ | Học thiếu thành phần hoặc chiếm dư chỗ |
| LK-03 | Lượt chiếm chỗ của LT và từng TH không vượt giới hạn tương ứng | Quá tải lớp hoặc phòng máy |
| LK-04 | Không có hai lần đăng ký có hiệu lực của cùng sinh viên cho CS220 trong cùng kỳ | Trùng đăng ký, tín chỉ và phí |
| LK-05 | Toàn bộ lịch LT và TH đã chọn không xung đột với lịch bắt buộc hiện có | Sinh viên không thể tham dự đầy đủ |
| LK-06 | Điều kiện chương trình, tiên quyết và ngoại lệ có hiệu lực được kiểm tra cho đúng sinh viên | Cho học sai lộ trình hoặc từ chối sai |
| LK-07 | Đổi nhóm không làm mất dấu vết điểm danh, điểm và lịch sử phân nhóm | Không giải trình được kết quả |
| LK-08 | Chỉ một kết quả học phần được tổng hợp cho mỗi lần đăng ký theo quy tắc đánh giá áp dụng | Cộng trùng hoặc lấy nhầm điểm |
| LK-09 | Không tính hai lần phí học phần chỉ vì hồ sơ có hai thành phần học tập | Thu trùng học phí |

Trong trạng thái đang soạn, sinh viên có thể mới chọn LT01 mà chưa chọn nhóm. Trạng thái đó phải được biểu diễn là **nháp/chưa xác nhận**, không được đưa vào danh sách học chính thức hoặc phát sinh phí như một đăng ký hoàn chỉnh.

## 6. Luồng mở lớp và đăng ký

### 6.1. Trước khi mở đăng ký

Đơn vị quản lý đào tạo xác định:

1. Học phần, kỳ học và các phiên bản chương trình được phép đăng ký.
2. Cấu trúc thành phần: loại nào bắt buộc, chọn bao nhiêu nhóm trong từng loại.
3. Quan hệ được phép giữa LT01 và TH01–TH03.
4. Lịch cụ thể, kể cả buổi bù, tuần học riêng và ngày nghỉ đã biết.
5. Sức chứa từng thành phần, phòng/thiết bị, giảng viên và chỉ tiêu theo đối tượng nếu có.
6. Quy tắc tiên quyết, học lại, công nhận tín chỉ và ngoại lệ.
7. Quy tắc mở/đóng đăng ký, đổi nhóm, rút học phần, thu/hoàn phí.
8. Cách xử lý khi một nhóm không đủ điều kiện mở hoặc phải hủy.

Chỉ công bố gói mà cả LT và TH đang ở trạng thái cho phép đăng ký. Một nhóm đã có mã nhưng chưa có lịch hoặc chưa được phê duyệt không mặc nhiên là lựa chọn hợp lệ.

### 6.2. Khi sinh viên xác nhận

```mermaid
flowchart TD
    A["Chọn CS220-L01 và một nhóm TH"] --> B["Xác định chương trình và chính sách áp dụng"]
    B --> C["Kiểm tra điều kiện học tập, học lại, công nhận tín chỉ"]
    C --> D["Kiểm tra liên kết và toàn bộ lịch LT + TH"]
    D --> E["Kiểm tra lại trạng thái, chỗ LT và TH tại lúc xác nhận"]
    E --> F{"Cả gói hợp lệ?"}
    F -->|Có| G["Xác nhận một lần đăng ký và hai phân nhóm cùng nhau"]
    F -->|Không| H["Không xác nhận; nêu lý do và lựa chọn còn hợp lệ"]
    G --> I["Cập nhật danh sách, nghĩa vụ phí và thông báo"]
```

Các bước kiểm tra trên màn hình xem trước giúp sinh viên lựa chọn, nhưng phải được thực hiện lại với dữ liệu có hiệu lực lúc xác nhận. Chỗ còn lúc xem chưa phải cam kết sẽ còn khi bấm đăng ký.

Xác nhận đăng ký và chiếm chỗ phải có kết quả nhất quán. Nếu thao tác thất bại giữa chừng, không được để LT01 đã chiếm chỗ còn TH01 chưa có tên, hoặc ngược lại.

Cập nhật các hệ thống phụ trợ có thể hoàn tất sau giao dịch đăng ký. Khi đó phải có trạng thái chờ đồng bộ, cơ chế đối soát và xử lý lại. Không xác nhận thêm lần đăng ký chỉ vì một thông báo hoặc lệnh tạo phí được gửi lại.

### 6.3. Nội dung kết quả trả cho sinh viên

Thông báo thành công cần hiển thị ít nhất:

- Mã lần đăng ký, học phần, kỳ học.
- Lớp học phần, thành phần lý thuyết, nhóm thực hành.
- Lịch của cả hai thành phần và mốc cho phép đổi/rút theo chính sách.
- Nghĩa vụ học phí hoặc trạng thái đang xử lý phí.
- Trạng thái chính thức: đã xác nhận, đang chờ hay bị từ chối.

“Đăng ký CS220 thành công” nhưng không có thông tin nhóm thực hành là chưa đủ để sinh viên biết phải đến lớp nào.

## 7. Kiểm tra lịch của tổ hợp đã chọn

### 7.1. Phải so lịch LT cộng với TH

Giả sử sinh viên Lan đang học MA210 vào Thứ Tư, 08:50–10:30, tuần 1–15:

| Gói CS220 | Kết quả lịch | Giải thích |
|---|---|---|
| LT01 + TH01 | Không trùng theo dữ kiện | Thứ Hai và Thứ Ba khác lịch MA210 |
| LT01 + TH02 | Bị trùng | TH02 và MA210 giao nhau Thứ Tư, 08:50–09:40 |
| LT01 + TH03 | Không trùng theo dữ kiện | Thứ Hai và Thứ Năm khác lịch MA210 |

Nếu chỉ kiểm tra LT01, hệ thống có thể cho Lan vào TH02 dù Lan không thể tham dự đủ.

“Không trùng theo dữ kiện” chưa bao gồm kiểm tra sức chứa, tiên quyết hoặc các điều kiện khác. Không biến một kiểm tra đạt thành kết luận cả gói chắc chắn hợp lệ.

### 7.2. Không chỉ so thứ và tiết

Hai lịch chỉ xung đột nếu các lần học thực tế có thời gian giao nhau, sau khi xét:

- Ngày diễn ra hoặc tập tuần học có giao nhau hay không.
- Giờ bắt đầu, giờ kết thúc theo lịch của cơ sở.
- Buổi bắt buộc, tự chọn hay hoạt động bất đồng bộ.
- Lịch bù, đổi phòng, đổi ngày và phiên bản lịch đang có hiệu lực.
- Khoảng di chuyển giữa cơ sở, nếu chính sách quy định.

Ví dụ, hai nhóm cùng Thứ Ba 08:00–09:40 nhưng một nhóm học tuần lẻ, nhóm kia học tuần chẵn có thể không trùng ngày. Nếu có thêm một buổi bù cùng ngày thì phải kiểm tra buổi bù đó riêng.

Lịch thi có dữ liệu và quy tắc kiểm tra riêng. Không mặc định “đã chọn nhóm không trùng lịch học” đồng nghĩa “sẽ không trùng lịch thi”.

### 7.3. Thay đổi lịch sau khi đã có người học

Khi TH02 đổi từ Thứ Tư sang Thứ Năm:

1. Lập phiên bản lịch dự kiến và xác định danh sách sinh viên bị ảnh hưởng.
2. Kiểm tra xung đột với lịch đang có hiệu lực của từng người, giảng viên và phòng.
3. Duyệt phương án xử lý: chọn lịch khác, chuyển nhóm có chỗ, tổ chức nhóm thay thế hoặc giải quyết ngoại lệ được phép.
4. Chỉ công bố lịch mới theo quy trình và lưu ngày hiệu lực.
5. Thông báo cả người học, giảng viên và các đơn vị phụ thuộc.

Không coi việc sửa lịch nhóm là cập nhật vô hại chỉ vì mã nhóm không đổi.

## 8. Suất cuối và xác nhận đồng thời

### 8.1. Tình huống tranh chỗ

Trước giao dịch:

| Thành phần | Sức chứa | Đã xác nhận | Còn chỗ |
|---|---:|---:|---:|
| LT01 | 60 | 59 | 1 |
| TH01 | 20 | 19 | 1 |
| TH02 | 20 | 20 | 0 |
| TH03 | 20 | 20 | 0 |

Minh và Huy cùng thấy LT01 + TH01 còn một chỗ và cùng gửi yêu cầu.

Kết quả được chấp nhận:

- Đúng một yêu cầu được xác nhận, làm LT01 thành 60 và TH01 thành 20.
- Yêu cầu còn lại không được xác nhận, nhận lý do hết chỗ hoặc lựa chọn danh sách chờ.
- Không có trạng thái cuối cùng LT01 = 61 hoặc TH01 = 21.
- Không có một người chiếm LT01 còn người kia chiếm TH01.

Điểm quyết định là lúc hệ thống **cam kết xác nhận**, không phải lúc hai màn hình tải dữ liệu.

### 8.2. Yêu cầu nghiệp vụ với giao dịch

Không cần ấn định một công nghệ lưu trữ trong tài liệu nghiệp vụ, nhưng phải nêu các bảo đảm:

1. Kiểm tra chỗ và ghi nhận chiếm chỗ của cả gói không bị tách thành hai kết quả độc lập.
2. Chỉ xác nhận nếu các điều kiện vẫn đúng tại điểm cam kết.
3. Khi một phần thất bại, phần còn lại không được để lại chỗ bị chiếm vô chủ.
4. Cùng một yêu cầu gửi lại do mạng chậm không tạo đăng ký thứ hai.
5. Sau lỗi hoặc mất kết nối, tra cứu được kết quả theo mã yêu cầu/mã lần đăng ký.
6. Số liệu báo cáo được đối soát từ các hồ sơ đang chiếm chỗ, không chỉ tin vào một bộ đếm màn hình.

Nếu cơ sở dùng giữ chỗ tạm, phải quy định thời hạn, điều kiện gia hạn, cách giải phóng và việc giữ chỗ chiếm cả LT lẫn TH. Người trong danh sách chờ không mặc nhiên có giữ chỗ.

## 9. Danh sách chờ theo tổ hợp và thứ tự ưu tiên

### 9.1. Chờ học phần hay chờ nhóm?

Có ít nhất hai nhu cầu khác nhau:

- **Chờ đăng ký mới:** chưa có lần đăng ký chính thức, muốn vào CS220-L01 nếu có một tổ hợp phù hợp.
- **Chờ đổi nhóm:** đã ở LT01 + TH03, chỉ muốn chuyển sang TH01.

Hai hàng chờ có tác động sức chứa khác nhau. Người chờ đổi nhóm đã chiếm một chỗ LT01; chuyển nhóm không được chiếm thêm một chỗ LT01 nữa.

Trong chính sách giả lập CS-A/HV-2027.1:

- Mỗi yêu cầu chờ ghi rõ loại chờ và các nhóm sinh viên chấp thuận.
- Thứ tự xét là thời điểm tiếp nhận trong cùng nhóm ưu tiên học vụ đã được phê duyệt.
- Với chờ đăng ký mới, chỉ mời khi có cả chỗ LT và một TH được chấp thuận.
- Với chờ đổi nhóm, cần chỗ nhóm đích; khi chuyển thành công mới giải phóng chỗ nhóm cũ.
- Một lời mời có thời hạn xác nhận và giữ chỗ tương ứng; hết hạn thì giải phóng, xét người tiếp theo.
- Tại lúc mời và xác nhận đều kiểm tra điều kiện còn hiệu lực. Nếu lịch hoặc kết quả tiên quyết thay đổi, không dùng kết quả kiểm tra cũ.
- Mỗi người chỉ có một lời mời đang giữ chỗ cho cùng nhu cầu đăng ký mới; không giữ nhiều nhóm song song.

Thời hạn cụ thể của lời mời là cấu hình phải được cơ sở ban hành. Bài này không đặt một thời lượng chung cho mọi trường.

### 9.2. Ví dụ tránh tự ý đổi lựa chọn

Lan chỉ chấp thuận TH01; Bình chấp thuận TH01 hoặc TH03. Một chỗ TH03 được giải phóng, LT01 cũng còn một chỗ.

Không thể mời Lan vào TH03 chỉ vì Lan đứng trước. Có thể xét Bình cho TH03 nếu quy tắc xét theo tính tương thích nhóm cho phép; Lan vẫn giữ thứ tự của mình đối với TH01.

Cần lưu lý do bỏ qua Lan ở lần xét này là “không có nhóm phù hợp”, không phải xóa Lan khỏi hàng chờ. Cách xét như vậy phải được công bố để người học hiểu vì sao người đăng ký sau có thể nhận một nhóm khác trước mình.

## 10. Đổi nhóm, rút học phần và hủy nhóm

### 10.1. Đổi nhóm không tạo thêm học phần

Sinh viên đang học LT01 + TH01 muốn chuyển sang LT01 + TH02:

1. Kiểm tra thời hạn đổi nhóm, thẩm quyền, chỗ TH02 và lịch của gói mới.
2. Xác định tác động đến điểm danh, bài thực hành đã làm và điểm quá trình.
3. Nếu hợp lệ, chuyển phân nhóm với ngày hiệu lực; chiếm chỗ TH02 và giải phóng TH01 trong một thao tác nhất quán.
4. Giữ nguyên mã lần đăng ký và chỗ LT01.
5. Đồng bộ danh sách mới cho giảng viên, hệ thống học tập và phòng thi nếu liên quan.
6. Lưu ai đề nghị, ai duyệt, lý do, nhóm cũ, nhóm mới và phiên bản chính sách sử dụng.

Trong ví dụ thu phí, đổi TH01 sang TH02 không phát sinh thêm một khoản học phí CS220. Nếu cơ sở có phí riêng cho vật tư hay hoạt động đặc thù, phải mô hình khoản đó và căn cứ ban hành riêng, không suy từ số lượng bản ghi phân nhóm.

Không rút TH01 trước rồi mới thử đăng ký TH02 bằng hai thao tác rời nhau. Nếu nhóm đích hết chỗ, sinh viên có thể mất cả nhóm cũ lẫn nhóm mới.

### 10.2. Lịch sử điểm danh và điểm

Giả sử sinh viên chuyển nhóm từ tuần 6:

- Điểm danh tuần 1–5 vẫn thuộc các buổi TH01 đã diễn ra.
- Từ tuần 6, danh sách hiệu lực chuyển sang TH02.
- Giảng viên nhóm mới được xem dữ liệu cần thiết để tiếp tục giảng dạy theo phân quyền.
- Bài thực hành đã đánh giá được xử lý theo quy tắc chuyển nhóm, không tự xóa và không tự nhân đôi.
- Nếu hai nhóm dùng đề hoặc tiến độ khác nhau, cần quyết định quy đổi/bổ sung bài, có người chịu trách nhiệm.

Lịch sử thuộc về sự kiện đã xảy ra. Sửa nhóm hiện tại không phải lý do viết lại toàn bộ điểm danh cũ thành nhóm mới.

### 10.3. Rút và hủy

| Nghiệp vụ | Đối tượng thay đổi | Điều phải giữ nhất quán |
|---|---|---|
| Rút học phần theo chính sách | Lần đăng ký cùng mọi phân nhóm bắt buộc | Giải phóng chỗ đúng thời điểm; xử lý phí và kết quả theo trạng thái rút |
| Hủy TH02 trước khai giảng | Nhóm tổ chức giảng dạy | Xử lý toàn bộ người bị ảnh hưởng trước khi kết thúc nhóm |
| Gộp TH02 vào TH03 | Cấu trúc nhóm và phân nhóm | Kiểm tra lại sức chứa, lịch, tài nguyên; lưu nguồn chuyển |
| Chuyển sang lớp học phần khác | Liên kết lớp, có thể cả LT và TH | Kiểm tra cả gói mới; không mặc định giống đổi TH nội bộ |

Không cho sinh viên tự rút riêng phần thực hành rồi giữ lần đăng ký “đã xác nhận” nếu thực hành vẫn là thành phần bắt buộc.

Nếu TH02 bị hủy với 20 người còn TH01 và TH03 đều đã đủ 20, không thể dồn 20 người đó sang hai nhóm còn lại mà không thay đổi điều kiện tổ chức. Phải có phương án được duyệt như mở nhóm thay thế, bổ sung tài nguyên hoặc xử lý đăng ký theo chính sách.

Không xóa nhóm đã có người học và kết quả; chuyển trạng thái, lưu lịch sử và liên kết phương án thay thế.

## 11. Điểm học phần, lần thi và các ngoại lệ học tập

### 11.1. Tổng hợp điểm một lần đăng ký

Giả sử cấu hình đánh giá của CS220 trong tình huống A quy định:

- Điểm thực hành TH chiếm 30%.
- Điểm thi kết thúc học phần CK chiếm 70%.
- Hai điểm cùng thang 10.
- Để đạt, TH phải từ 5,0 và điểm tổng hợp phải từ 5,0.
- Không làm tròn trung gian trong ví dụ; cách làm tròn khi ghi kết quả chính thức phải theo cấu hình đánh giá đã được duyệt.

Với TH = 8,0 và CK = 6,0:

```text
Điểm tổng hợp = 0,30 × 8,0 + 0,70 × 6,0 = 6,6
```

Sinh viên đạt các ngưỡng của tình huống. Kết quả được gắn với một lần đăng ký CS220, không tạo hai kết quả học phần chỉ vì có điểm LT và điểm TH.

Nếu TH = 4,0 và CK = 8,0 thì tổng hợp bằng 6,8 nhưng không đạt điều kiện TH của chính sách giả lập. Phải biểu diễn rõ điều kiện thành phần, không chỉ kiểm tra điểm tổng.

Quy tắc này là một giả định riêng của CS-A/HV-2027.1 và cấu hình đánh giá CS220. Cơ sở khác hoặc phiên bản khác có thể quy định khác.

### 11.2. Thi lại, học lại và bảo lưu

| Trường hợp | Câu hỏi cần làm rõ | Cách tách hồ sơ |
|---|---|---|
| Thi lại | Được dự thi lại theo điều kiện nào? Có dùng điểm TH cũ không? | Ghi lần thi mới và căn cứ sử dụng điểm; không tự tạo lần đăng ký học lại |
| Học lại | Kỳ sau học lại toàn học phần hay được miễn thành phần? | Tạo lần đăng ký mới; xác định lại cấu trúc LT/TH theo chính sách áp dụng |
| Bảo lưu điểm TH | Quyết định có bao phủ đúng học phần, thành phần và thời hạn không? | Gắn quyết định với lần đăng ký mới; không sửa thành viên nhóm cũ thành nhóm mới |
| Công nhận tín chỉ | Công nhận toàn CS220 hay chỉ một yêu cầu? Có hoàn tất tiên quyết không? | Lưu quyết định, phạm vi và ánh xạ chương trình; không giả lập một đăng ký lớp đã học |

Trong bộ quy tắc A, học lại mặc định học đủ LT và TH. Nếu có quyết định hợp lệ cho phép bảo lưu TH, phải xác định sinh viên có cần chiếm chỗ thực hành không. Không thể vừa miễn tham gia TH vừa âm thầm giữ một chỗ TH như người phải đi học.

Nếu tín chỉ toàn CS220 đã được công nhận hợp lệ, nhu cầu học CS220 có thể thay đổi theo chương trình và quy tắc học cải thiện. Không tự loại sinh viên khỏi lớp hoặc tự tạo đăng ký mới khi chưa xác định đúng mục đích.

### 11.3. Phúc khảo không phải đổi nhóm hay lần thi mới

Phúc khảo điều chỉnh kết quả của bài/lần thi được yêu cầu xem xét theo thẩm quyền. Nó không tạo nhóm thực hành mới và không mặc nhiên tạo lần thi mới.

Nếu kết quả phúc khảo làm thay đổi trạng thái đạt CS220 hoặc CS110, cần:

- Lưu kết quả trước và sau, thời điểm hiệu lực và quyết định.
- Tính lại các kết quả phụ thuộc trong phạm vi chính sách cho phép.
- Xác định ảnh hưởng đến đăng ký đang chờ vì tiên quyết hoặc quyết định học lại.
- Không hồi tố thay đổi danh sách lớp đã diễn ra mà không có căn cứ và quy trình.

Bài này không ấn định thời hạn, quyền phúc khảo hay cách chọn điểm sau thi lại. Các nội dung đó phải gắn với quy chế cơ sở và phiên bản áp dụng.

## 12. Dữ liệu tối thiểu phục vụ quản lý

| Nhóm dữ liệu | Nội dung cần lưu | Mục đích |
|---|---|---|
| Học phần và chương trình | Mã học phần, phiên bản, tín chỉ, chương trình/khóa áp dụng | Xác định đúng yêu cầu học tập |
| Lớp học phần | Mã, kỳ, cơ sở, đơn vị quản lý, trạng thái mở lớp | Quản lý một đợt tổ chức giảng dạy |
| Thành phần/nhóm | Mã ổn định, loại, liên kết cha, sức chứa, lịch, giảng viên | Điều phối LT và từng TH |
| Cấu hình liên kết | Thành phần bắt buộc, số lựa chọn, nhóm tương thích, thời gian hiệu lực | Xây dựng gói hợp lệ |
| Lần đăng ký | Sinh viên, học phần, kỳ, mục đích học, trạng thái, mã yêu cầu | Tránh trùng và theo dõi vòng đời |
| Phân nhóm | Lần đăng ký, thành phần, nhóm, khoảng hiệu lực, nguồn chuyển | Xác định danh sách hiện tại và lịch sử |
| Kiểm tra điều kiện | Kết quả học trước, công nhận tương đương, ngoại lệ, phiên bản quy tắc | Giải trình tại sao được nhận hoặc bị từ chối |
| Danh sách chờ | Loại chờ, nhóm chấp thuận, ưu tiên, thời điểm, trạng thái lời mời | Xét chỗ công bằng và đúng lựa chọn |
| Đánh giá | Buổi/bài, thành phần, lần thi, điểm, phiên bản công thức, điều chỉnh | Tổng hợp đúng kết quả học phần |
| Nghĩa vụ phí | Căn cứ tính phí, lần đăng ký, khoản thu/hoàn, trạng thái xử lý | Tránh thu trùng do nhiều thành phần |
| Lịch sử thay đổi | Người thao tác, thời điểm, lý do, giá trị trước/sau, phê duyệt | Đối soát và giải quyết khiếu nại |

Lưu mã chính sách đơn thuần là chưa đủ nếu nội dung chính sách bị sửa tại chỗ. Cần tham chiếu phiên bản có thể tái hiện được, cùng phạm vi và thời gian hiệu lực. Khi chính sách thay đổi, phải có quy tắc chuyển tiếp để biết hồ sơ đang học giữ quy tắc cũ hay áp dụng quy tắc mới.

Danh sách sinh viên cung cấp cho giảng viên cần theo nhóm và khoảng hiệu lực, chỉ gồm dữ liệu phục vụ giảng dạy. Không chia sẻ toàn bộ hồ sơ học phí, quyết định học vụ hoặc thông tin nhạy cảm nếu vai trò đó không cần.

## 13. Tình huống kiểm chứng nghiệp vụ

Các tình huống dưới đây dùng cấu hình A ở phần 3; từng dòng độc lập nếu không nêu khác.

| Tình huống | Kết quả mong đợi |
|---|---|
| Sinh viên đủ tiên quyết, LT01 và TH01 còn chỗ, lịch không trùng | Xác nhận một lần đăng ký gồm LT01 và TH01 |
| Sinh viên chọn LT01 nhưng không chọn TH | Không xác nhận; có thể lưu nháp |
| TH01 đầy, TH03 còn chỗ, sinh viên chỉ chọn TH01 | Không tự chuyển sang TH03; đề xuất lựa chọn hoặc chờ theo sự chấp thuận |
| LT01 đầy nhưng TH01 còn chỗ | Không xác nhận đăng ký mới vì thiếu chỗ LT |
| LT01 còn chỗ nhưng mọi nhóm phù hợp đều đầy | Không xác nhận; không tạo đăng ký chỉ có LT |
| Lan chọn TH02, trùng MA210 như phần 7 | Từ chối gói do trùng lịch, nêu buổi gây xung đột |
| Sinh viên chưa đạt CS110 và không có quyết định tương đương hợp lệ | Từ chối theo tiên quyết của CT-CNTT-K27-v1 |
| Hai người tranh suất cuối như phần 8 | Một người thành công; số người không vượt giới hạn |
| Yêu cầu thành công được gửi lại với cùng mã yêu cầu | Trả lại kết quả cũ, không tạo thêm đăng ký/phí |
| Đổi TH01 sang TH02 thất bại vì nhóm đích vừa đầy | Giữ nguyên TH01, không tạo phân nhóm nửa vời |
| Đổi nhóm thành công từ tuần 6 | Giữ lịch sử điểm danh tuần 1–5; không tăng chỗ LT và không thu lại phí học phần |
| Sinh viên chỉ xin rút TH vì bận | Không để lần đăng ký chính thức thiếu thành phần bắt buộc |
| Công nhận tương đương CS110 có hiệu lực và đúng chương trình | Dùng quyết định đó để xét tiên quyết; lưu căn cứ |
| Thi lại theo quyết định hợp lệ | Tạo/ghi lần thi theo quy trình, không mặc định đăng ký lại LT và TH |
| Nhóm TH02 bị hủy trong khi các nhóm còn lại đầy | Yêu cầu phương án học vụ được duyệt, không tự dồn người vượt sức chứa |

Khi viết yêu cầu nghiệm thu, cần quan sát cả kết quả hiển thị và hồ sơ sau xử lý: số chỗ, trạng thái lần đăng ký, phân nhóm, phí và lịch sử thay đổi. Thông báo “thất bại” không đủ nếu hệ thống vẫn để lại một chỗ bị chiếm.

## Sản phẩm mẫu: Hồ sơ đăng ký LT–TH và tiêu chí nghiệm thu

### Bối cảnh và diễn biến đầu-cuối

Đây là ca độc lập tại cơ sở A, dùng HK1-2027-2028, CT-CNTT-K27-v1 và CS-A/HV-2027.1 đã mô tả ở phần 3. Lan thuộc K27, đã đạt CS110, chưa có lần đăng ký CS220 hiệu lực trong kỳ và đang học MA210 Thứ Tư 08:50–10:30 tuần 1–15. CS220-L01 có LT01 = 59/60, TH01 = 19/20, TH02 = 20/20, TH03 = 20/20; không có giữ chỗ. Các lịch LT–TH giữ nguyên như phần 3.

1. Lan chọn LT01 + TH02. Kết quả xem trước nêu cả TH02 đã đầy và lịch TH02 giao với MA210 vào Thứ Tư 08:50–09:40; chưa tạo đăng ký chính thức, chỗ hoặc phí.
2. Lan chủ động đổi lựa chọn sang LT01 + TH01. Gói này không trùng MA210 và còn chỗ theo dữ kiện.
3. Lan gửi yêu cầu **YC-LAN-CS220-01**. Tại điểm cam kết, các điều kiện vẫn hợp lệ; hệ thống xác nhận một lần đăng ký, gắn hai phân nhóm và chiếm cả hai chỗ cùng nhau.
4. Danh sách học nhận đúng Lan tại LT01 và TH01. Một nghĩa vụ phí học phần được ghi nhận theo lần đăng ký. Nếu thông báo bị gửi lại hoặc Lan gửi lại cùng yêu cầu vì mạng chậm, kết quả nghiệp vụ không nhân đôi.

### Đầu ra hoàn chỉnh cần nghiệm thu

| Hồ sơ/kết quả | Giá trị sau xác nhận |
|---|---|
| Lần đăng ký | DK-1042; sinh viên Lan; CS220; HK1-2027-2028; trạng thái đã xác nhận |
| Căn cứ áp dụng | Cơ sở A; khóa K27; CT-CNTT-K27-v1; CS-A/HV-2027.1; kết quả đạt CS110 dùng xét tiên quyết |
| Phân nhóm đang hiệu lực | DK-1042 → CS220-L01/LT01 và DK-1042 → CS220-L01/TH01; bắt đầu từ tuần 1 |
| Lịch trả cho Lan | LT01 Thứ Hai 08:00–09:40; TH01 Thứ Ba 08:00–09:40; tuần 1–15; thông tin mốc đổi/rút lấy từ chính sách đã cấu hình |
| Số đã xác nhận sau giao dịch | LT01 = 60/60; TH01 = 20/20; TH02 = 20/20; TH03 = 20/20 |
| Nghĩa vụ phí | Một khoản học phí CS220 là 1.500.000 đồng gắn DK-1042; chưa đồng nghĩa đã thanh toán; không thu riêng LT và TH |
| Dấu vết xử lý | YC-LAN-CS220-01 liên kết DK-1042; lưu người thực hiện, thời điểm thực tế, kết quả kiểm tra và phiên bản quy tắc/lịch được sử dụng |
| Kết quả gửi lại cùng yêu cầu | Trả về DK-1042 đã có; không thêm phân nhóm, chiếm chỗ hay khoản học phí |

Mẫu không tự đặt hạn đổi/rút vì tình huống chưa cho giá trị đó. Đơn vị đào tạo phải cung cấp cấu hình đã duyệt trước khi mở đăng ký và hiển thị cho người học; không dùng ngày do người phân tích đoán.

### Bộ tiêu chí Given–When–Then

Mỗi dòng là một ca độc lập; các điều kiện không nêu thay đổi giữ theo bối cảnh trên.

| Mã | Given: điều kiện trước | When: hành động | Then: kết quả và hồ sơ cần đối soát |
|---|---|---|---|
| AC-01 | Lan đủ điều kiện, LT01 = 59 và TH01 = 19 | Xác nhận LT01 + TH01 | Có một DK-1042 với hai phân nhóm; LT01 = 60 và TH01 = 20; có một khoản phí 1.500.000 đồng |
| AC-02 | TH02 đầy và xung đột MA210 | Chọn/xác nhận LT01 + TH02 | Không xác nhận; trả lý do cụ thể; không tạo phí, không chiếm riêng chỗ LT |
| AC-03 | Người khác đã chiếm suất LT01 + TH01 cuối trước điểm cam kết của Lan | Lan xác nhận gói từ màn hình xem trước cũ | Không vượt 60 LT hoặc 20 TH; yêu cầu của Lan không có đăng ký chính thức/chiếm chỗ/phí dở dang; chỉ ghi chờ nếu Lan chấp thuận |
| AC-04 | YC-LAN-CS220-01 đã thành công | Gửi lại cùng yêu cầu với cùng nội dung | Trả DK-1042; số người và tổng phí không tăng |
| AC-05 | CS110 chưa đạt và không có quyết định tương đương hợp lệ | Xác nhận gói còn chỗ, không trùng lịch | Từ chối vì tiên quyết theo chương trình K27; không coi còn chỗ là đủ điều kiện |

Ba quyết định thiết kế cần giữ khi triển khai:

1. **Một lần đăng ký, nhiều phân nhóm:** xác định một kết quả CS220 và một căn cứ tính học phí, nhưng vẫn quản lý được lịch/danh sách riêng của LT và TH.
2. **Xác nhận cả gói tại một điểm cam kết:** tránh Lan chiếm LT mà thiếu TH; sức chứa phải kiểm tra lại ngay lúc ghi nhận, không dựa vào ảnh chụp màn hình xem trước.
3. **Lưu căn cứ có phiên bản và mã yêu cầu:** giải trình vì sao Lan đủ điều kiện tại thời điểm xác nhận, đồng thời trả lại kết quả cũ khi mạng chậm mà không phát sinh hồ sơ trùng.

Nhánh AC-03 là ngoại lệ tranh suất cuối. Lan có thể chọn tham gia hàng chờ với nhóm chấp thuận cụ thể, nhưng hàng chờ không phải DK-1042 đã xác nhận. Nếu một yêu cầu đang xử lý chưa rõ kết quả do mất kết nối, phải tra cứu mã yêu cầu trước khi kết luận thất bại hoặc tạo yêu cầu mới.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gộp mã CS220 với mã TH01 | Không biết cùng học phần được mở ở kỳ và lớp học phần nào; dễ ghép nhầm nhóm | Tách mã học phần, kỳ, CS220-L01 và nhóm; lưu quan hệ lớp cha–nhóm con có hiệu lực |
| Tạo hai đăng ký học phần độc lập cho LT và TH | Người học có thể thiếu một phần hoặc bị cộng trùng tín chỉ/phí | Tạo một lần đăng ký CS220 với các phân nhóm; kiểm tra đủ một LT và một TH trước xác nhận |
| Chỉ so tổng sức chứa LT và TH | Tổng còn chỗ nhưng nhóm tương thích lịch/lựa chọn của sinh viên đã đầy | Tính khả dụng cho từng gói cụ thể, bao gồm chỉ tiêu và giữ chỗ còn hiệu lực nếu có |
| Chỉ kiểm tra lịch LT01 | Bỏ lọt xung đột TH02 với MA210 hoặc buổi bù | So toàn bộ buổi LT + TH theo ngày/tuần và phiên bản lịch; trả chính xác khoảng xung đột |
| Rút TH01 trước rồi mới thử vào TH02 | Nếu TH02 vừa đầy, sinh viên mất nhóm cũ và thiếu thành phần | Chuyển nhóm theo một kết quả nhất quán: chỉ giải phóng TH01 khi nhận TH02 thành công; thất bại giữ nguyên nhóm cũ |
| Coi người đang chờ là người đã đăng ký | Sai danh sách học và báo cáo phí, đếm quá hoặc thiếu chỗ | Tách trạng thái chờ, lời mời có giữ chỗ và đã xác nhận; chỉ đưa người đã xác nhận vào danh sách học chính thức |
| Xóa nhóm đã học hoặc ghi đè lịch sử khi gộp nhóm | Mất căn cứ điểm danh, điểm quá trình và giải quyết khiếu nại | Đóng hiệu lực nhóm/phân nhóm cũ, lưu quyết định chuyển và giữ các sự kiện đã diễn ra tại nhóm gốc |
| Dùng điểm TH cũ như quyền miễn học tự động | Vượt phạm vi quyết định học vụ; chiếm chỗ và tổng hợp điểm sai | Kiểm tra quyết định bảo lưu đúng thành phần, thời hạn, thẩm quyền; xác định riêng nhu cầu tham gia TH và nguồn điểm |
| Áp dụng một chính sách cho mọi khóa | Tiên quyết, cấu trúc học và điều kiện đạt có thể khác nhau | Tra chương trình theo khóa và chính sách theo cơ sở/phạm vi/hiệu lực trước khi xét; dùng quy tắc chuyển tiếp khi có thay đổi |
| Tạo lần đăng ký mới mỗi khi thi lại | Nhầm thi lại với học lại, gây phát sinh danh sách LT/TH và phí sai | Gắn lần thi mới theo quy trình đánh giá; chỉ tạo lần đăng ký mới khi thực sự học lại theo chính sách |
| Chỉ lưu kết quả cuối, không giữ phiên bản quy tắc | Không tái hiện được lý do hai khóa nhận kết quả khác nhau | Lưu tham chiếu phiên bản bất biến, dữ kiện kiểm tra và quyết định ngoại lệ; không sửa nội dung chính sách cũ tại chỗ |

## Bài thực hành

Năm bài độc lập, theo mức cơ bản → điều kiện học vụ → hàng chờ/biên → thiết kế tổng hợp. Dùng CS-A/HV-2027.1 và CT-CNTT-K27-v1. Trừ dữ kiện bổ sung, mọi điều kiện khác đều hợp lệ; không có lời mời hoặc giữ chỗ ban đầu.

### Bài 1. Chọn gói không trùng lịch

An thuộc K27, đã đạt CS110, chưa đăng ký CS220 trong kỳ. An đang học MA210 Thứ Tư 08:50–10:30 tuần 1–15. LT01 có 57/60 người; TH01 có 19/20; TH02 có 18/20; TH03 có 20/20. Lịch dùng đúng bảng phần 3.

**Đầu ra:** Lập bảng cho ba gói LT01 + TH01/TH02/TH03, nêu đạt/không đạt và lý do. Chọn gói có thể xác nhận, tính số người của cả bốn thành phần và nghĩa vụ phí sau một lần đăng ký thành công.

### Bài 2. Tiên quyết và học lại (ca C)

- Vy thuộc K27, có quyết định công nhận tương đương CS110 hợp lệ cho CT-CNTT-K27-v1.
- Vy học lại CS220 và có điểm TH cũ là 8,0, nhưng chưa có quyết định bảo lưu TH.
- Vy chọn LT01 và yêu cầu không vào nhóm thực hành.

**Đầu ra:** Kết luận riêng kiểm tra tiên quyết và kiểm tra đủ thành phần. Nêu có thể xác nhận chỉ LT01 không; lập danh sách hồ sơ/quy tắc phải kiểm tra nếu Vy xin ngoại lệ bảo lưu.

### Bài 3. Chờ đăng ký mới (ca A)

- LT01 có 60 chỗ, đã xác nhận 59.
- TH01 có 20 chỗ, đã xác nhận 20.
- TH02 có 20 chỗ, đã xác nhận 20.
- TH03 có 20 chỗ, đã xác nhận 19.
- Mai chỉ chấp thuận TH01; Nam chấp thuận TH01 hoặc TH03.
- Mai và Nam cùng nhóm ưu tiên; Mai vào danh sách chờ trước Nam.

**Đầu ra:** Xác định có thể mời ai ngay, giải thích tính tương thích nhóm. Tính số chỗ đã xác nhận sau khi người đó nhận lời mời và xác nhận; nêu trạng thái chờ và dấu vết cần giữ của người còn lại.

### Bài 4. Chờ đổi nhóm (ca B)

- LT01 đã có 60/60 người; TH01, TH02, TH03 đều có 20/20.
- Hà đang ở TH01 và đã đăng ký chờ đổi sang TH03.
- Một sinh viên khác thuộc TH03 rút toàn bộ CS220 hợp lệ, các chỗ được giải phóng ngay.
- Hà không có xung đột lịch với TH03. Xử lý yêu cầu chuyển Hà trước khi xét người chờ đăng ký mới trong ca này; không có yêu cầu chen ngang.

**Đầu ra:** Lập bảng số người LT01 và từng TH tại ba mốc: ban đầu, sau rút, sau chuyển Hà. Giải thích có cần chỗ LT mới không và gói còn trống tiếp theo là gì.

### Bài 5. Đặc tả đổi nhóm an toàn

Linh có DK-LINH-01 đã xác nhận tại LT01 + TH01, học phí CS220 đã được ghi đúng một lần; điểm danh và bài TH tuần 1–5 đã tồn tại. TH02 còn đúng một chỗ khi Linh đề nghị chuyển từ tuần 6, không trùng lịch. Một yêu cầu khác có thể chiếm chỗ TH02 trước khi lệnh chuyển của Linh cam kết. Thời hạn đổi nhóm còn mở, Linh được phép đổi theo CS-A/HV-2027.1; không có phí vật tư riêng.

**Đầu ra:** Viết ít nhất bốn tiêu chí Given–When–Then cho: chuyển thành công, nhóm đích vừa đầy, gửi lại cùng mã yêu cầu sau thành công và bảo toàn dữ liệu tuần 1–5. Với mỗi tiêu chí, nêu tác động đến mã lần đăng ký, chỗ LT/TH và phí; không chọn công nghệ lưu trữ.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** LT01 + TH01 đạt theo dữ kiện; LT01 + TH02 không đạt vì trùng MA210 vào Thứ Tư 08:50–09:40 dù TH02 còn chỗ; LT01 + TH03 không đạt vì TH03 đã đầy. Chọn TH01, kiểm tra lại tại cam kết rồi xác nhận: LT01 = 58, TH01 = 20, TH02 = 18, TH03 = 20; ghi một khoản phí CS220 là 1.500.000 đồng. Một lần đăng ký chiếm một chỗ LT và một chỗ TH, không chiếm tất cả nhóm TH.

**Bài 2.** Vy đáp ứng tiên quyết nhờ quyết định tương đương CS110 hợp lệ, không phải nhờ điểm TH cũ của CS220. Tuy nhiên đăng ký chỉ LT chưa đủ thành phần: quy tắc mặc định học lại yêu cầu cả LT và TH. Nếu xin bảo lưu, phải kiểm tra quyết định đúng học phần/thành phần, phạm vi, thời hạn, thẩm quyền, căn cứ và phiên bản chính sách; sau đó xác định việc tham gia TH, chiếm chỗ và nguồn điểm của lần đăng ký mới. Không tự suy từ điểm 8,0 sang quyền miễn học.

**Bài 3.** Mai không tương thích với chỗ TH03 đang trống; có thể mời Nam vào LT01 + TH03 theo quy tắc xét người phù hợp. Lời mời còn hiệu lực giữ cả chỗ LT và TH tương ứng, chưa tính Nam là đã xác nhận. Nếu Nam nhận và xác nhận, LT01 = 60/60; TH03 = 20/20; TH01, TH02 vẫn = 20/20; giữ chỗ được chuyển thành chỗ xác nhận, không cộng thêm lần nữa. Mai tiếp tục chờ TH01; giữ thứ tự và lý do “không có nhóm phù hợp”, không tự đổi lựa chọn hoặc loại Mai.

**Bài 4.** Bảng đối chiếu:

| Mốc | LT01 | TH01 | TH02 | TH03 |
|---|---:|---:|---:|---:|
| Ban đầu | 60 | 20 | 20 | 20 |
| Sau người khác rút | 59 | 20 | 20 | 19 |
| Sau chuyển Hà TH01 → TH03 | 59 | 19 | 20 | 20 |

Hà đã có chỗ LT nên không cần chiếm thêm chỗ LT khi đổi nhóm. Sau chuyển, một gói LT01 + TH01 còn trống để xét người chờ đăng ký mới tương thích. Không tính chỗ LT này hai lần và không giữ chỗ cho người chờ mới trước khi xác định kết quả chuyển Hà trong thứ tự đã cho.

**Bài 5.** Bộ tiêu chí có thể nghiệm thu như sau:

| Given | When | Then và lý do |
|---|---|---|
| TH02 vẫn còn chỗ, mọi điều kiện hợp lệ | Chuyển từ tuần 6 thành công | Giữ DK-LINH-01 và chỗ LT; TH02 tăng 1, TH01 giảm 1 cùng một kết quả; không phát sinh khoản học phí CS220 mới vì chỉ đổi phân nhóm |
| Người khác đã chiếm chỗ TH02 cuối | Cam kết chuyển nhóm | Từ chối chuyển; Linh vẫn ở TH01, không chiếm TH02; DK, LT và phí không đổi, vì không được để thiếu thành phần |
| Cùng mã yêu cầu đã chuyển thành công | Gửi lại cùng nội dung | Trả kết quả chuyển cũ; không trừ TH01 hay tăng TH02 lần nữa; DK, LT, phí giữ nguyên để tránh nhân đôi tác động |
| Điểm danh/bài TH tuần 1–5 thuộc TH01 đã tồn tại | Chuyển có hiệu lực từ tuần 6 | Giữ các sự kiện cũ tại TH01 và liên kết DK-LINH-01; mở phân nhóm TH02 từ tuần 6; chỉ điều chỉnh/tiếp nhận điểm theo quy tắc được duyệt, không xóa hoặc nhân đôi điểm; không đổi chỗ LT hay phí |

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tổng sức chứa LT bằng tổng sức chứa TH vẫn chưa đủ kết luận mọi sinh viên có gói đăng ký hợp lệ?
2. Một lần đăng ký ở trạng thái nháp mới chọn LT01 có được đưa vào danh sách học chính thức không? Vì sao?
3. Hai nhóm cùng thứ và cùng giờ nhưng học tuần chẵn/lẻ khác nhau có chắc chắn trùng lịch không? Cần kiểm tra thêm gì?
4. Vì sao không nên tự chuyển người đứng đầu hàng chờ TH01 sang TH03 đang trống?
5. Phúc khảo một lần thi có tạo lần đăng ký hoặc phân nhóm TH mới không? Dữ liệu nào cần truy vết khi điểm thay đổi?
6. Công nhận toàn bộ tín chỉ CS220 khác bảo lưu riêng điểm TH của CS220 như thế nào khi xác định nhu cầu học và chiếm chỗ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tổng chỉ phản ánh giới hạn chung; một người còn phải phù hợp nhóm đã chấp thuận, lịch, điều kiện học vụ và chỉ tiêu áp dụng. Chỗ ở nhóm không thể học không tạo thành một gói khả dụng cho người đó.
2. Không. Nháp còn thiếu TH bắt buộc nên chưa phải một đăng ký hoàn chỉnh; trạng thái nháp không được biến thành danh sách học hay phí của người đã xác nhận.
3. Chưa chắc vì phải có ngày học thực tế giao nhau. Cần xét tập tuần, ngày nghỉ, buổi bù, phiên bản lịch và khoảng di chuyển nếu cơ sở quy định; một buổi bù có thể tạo xung đột dù lịch lặp ban đầu không trùng.
4. Vì đó không phải lựa chọn người học đã chấp thuận. Chỉ xét người tương thích theo quy tắc công bố, lưu lý do bỏ qua ở lần xét và giữ thứ tự đối với nhóm họ vẫn chờ.
5. Không mặc nhiên tạo hồ sơ đăng ký, phân nhóm hoặc lần thi mới. Phải lưu điểm trước/sau, bài/lần thi bị phúc khảo, quyết định, thời điểm hiệu lực và chính sách; từ đó xét lại kết quả học phần hoặc tiên quyết trong phạm vi được phép, không viết lại lịch sử lớp tùy tiện.
6. Công nhận toàn học phần có thể hoàn tất yêu cầu tín chỉ của chương trình, còn bảo lưu TH chỉ giải quyết một thành phần của lần học mới. Cả hai phải có quyết định và ánh xạ đúng phạm vi; nhu cầu học cải thiện, tham gia LT/TH và chiếm chỗ phải được xác định theo chính sách, không tự tạo đăng ký giả hoặc miễn toàn học phần.

</details>

## Checklist nghiệm thu

- [ ] Xác định được cơ sở, kỳ, khóa, phiên bản chương trình và chính sách có hiệu lực cho từng hồ sơ đăng ký.
- [ ] Truy được từ nhóm TH đến lớp học phần và LT được phép liên kết; không ghép nhóm dựa vào tiền tố tên.
- [ ] Gói đã xác nhận có đúng số thành phần bắt buộc; mọi miễn/bảo lưu có quyết định hợp lệ và nhu cầu chiếm chỗ rõ ràng.
- [ ] Kiểm tra tiên quyết sử dụng kết quả hoặc công nhận tương đương đúng chương trình; không lấy điểm TH cũ thay cho quyết định.
- [ ] So toàn bộ ngày/buổi LT và TH, kể cả buổi bù và yêu cầu di chuyển; thông báo nêu chính xác xung đột.
- [ ] Thử hai yêu cầu tranh suất cuối: chỉ một yêu cầu thành công, không vượt sức chứa và không để lại nửa gói hay phí dở dang.
- [ ] Gửi lại cùng mã yêu cầu thành công không tạo thêm đăng ký, phân nhóm, lượt chiếm chỗ hoặc khoản học phí.
- [ ] Phân biệt chờ đăng ký mới và chờ đổi nhóm; lời mời chỉ giữ chỗ đúng tổ hợp, có hạn cấu hình và giải phóng khi hết hiệu lực.
- [ ] Đổi nhóm thất bại giữ nguyên nhóm cũ; đổi thành công giữ nguyên lần đăng ký/chỗ LT và bảo toàn điểm danh, điểm theo ngày hiệu lực.
- [ ] Rút/hủy/gộp nhóm có phương án được duyệt và đối soát sức chứa; không xóa hồ sơ đã có kết quả học tập.
- [ ] Thi lại, học lại, công nhận tín chỉ và phúc khảo được gắn đúng hồ sơ/quyết định, không tự phát sinh nhóm hoặc lần đăng ký sai.
- [ ] Danh sách gửi giảng viên đúng nhóm/khoảng hiệu lực và chỉ gồm dữ liệu cần cho giảng dạy; có đối soát phí và trạng thái đồng bộ phụ trợ.

## Kết luận

Lớp lý thuyết gắn nhiều nhóm thực hành cần được quản lý như một cấu trúc giảng dạy có liên kết. Một lần đăng ký hoàn chỉnh phải chọn đủ thành phần, chiếm đúng chỗ và đáp ứng lịch của toàn bộ tổ hợp.

Ba điểm cần giữ xuyên suốt:

1. **Đúng đối tượng:** tách học phần, lớp học phần, nhóm, kỳ học, lần đăng ký và lần thi.
2. **Đúng tính nhất quán:** xác nhận hoặc đổi nhóm phải xử lý đủ gói; không để đăng ký thiếu thành phần hay vượt chỗ khi có yêu cầu đồng thời.
3. **Đúng căn cứ học vụ:** tiên quyết, công nhận tín chỉ, bảo lưu, học lại, phúc khảo, điểm và phí đều phải truy về chương trình áp dụng cho khóa và phiên bản chính sách của cơ sở đào tạo.

## Tài liệu tham khảo

Các nguồn dưới đây là nền tra cứu; không nguồn nào biến CS-A/HV-2027.1 thành quy định thật. Khi triển khai, cần xác minh văn bản còn hiệu lực và quy chế cụ thể do cơ sở ban hành cho đối tượng, khóa và thời điểm áp dụng.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Tra các nội dung tổ chức giảng dạy, đăng ký học tập, đánh giá và công nhận kết quả cùng trách nhiệm quy định chi tiết của cơ sở, làm căn cứ đặt câu hỏi về đăng ký LT–TH và học lại. Tra theo số hiệu tại [cổng Bộ Giáo dục và Đào tạo](https://moet.gov.vn/), không suy ra hạn đổi nhóm hoặc mức phí từ ví dụ.
2. **European Commission, ECTS Users’ Guide (2015)**. Tra cách mô tả đơn vị học tập, tín chỉ, thông tin học phần trong course catalogue và công nhận kết quả; dùng đối chiếu việc một học phần có nhiều hoạt động LT–TH nhưng không tự nhân đôi tín chỉ. Xem [cổng European Education Area](https://education.ec.europa.eu/); ECTS không thay thế quy chế cơ sở Việt Nam.
3. **1EdTech, OneRoster 1.2 specification**. Tra các thực thể course, class, enrollment và liên kết danh sách người học khi thiết kế trao đổi dữ liệu với hệ thống học tập; phải bổ sung quy tắc LT–TH, khoảng hiệu lực và gói đăng ký ở hệ thống học vụ. Xem [trang chính thức 1EdTech](https://www.1edtech.org/); chuẩn chủ yếu phục vụ trao đổi roster trường học, không tự xác nhận tiên quyết hay xử lý giao dịch tranh chỗ của bài.
