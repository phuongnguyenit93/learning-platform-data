# Hàng đợi xác minh hồ sơ nghi trùng và người chịu trách nhiệm kết luận

> **Trọng tâm bài học:** tổ chức hàng đợi nghi trùng để mỗi vụ việc có người xác minh, người kết luận và đầu mối theo dõi đến khi phần việc sau kết luận được xác nhận. **Nguyên tắc cốt lõi:** tín hiệu giống nhau không phải bằng chứng cùng người; kết luận định danh không tự cho phép gộp hồ sơ, hủy lịch, sửa kết quả hay thay đổi nghĩa vụ thanh toán.

## Mục tiêu học tập

- Phân biệt tín hiệu nghi trùng, bằng chứng xác minh, kết luận định danh và thao tác gộp hồ sơ.
- Thiết kế một hàng đợi có người chịu trách nhiệm, hạn xử lý, tuyến chuyển cấp và trạng thái rõ ràng.
- Xử lý trường hợp thiếu dữ kiện, nhiều hồ sơ liên quan, kết luận bị phản đối và nghi gộp nhầm.
- Viết tiêu chí kiểm chứng bằng dữ liệu giả lập, có phân quyền và dấu vết quyết định.

## 1. Bối cảnh và phạm vi nghiệp vụ

Trong vận hành cơ sở y tế, một người bệnh có thể được tạo nhiều hồ sơ vì nhập khác dấu, thay đổi số liên hệ, tiếp nhận ở nhiều kênh hoặc không tìm thấy hồ sơ cũ. Ngược lại, hai người khác nhau có thể trùng tên, ngày sinh hoặc dùng chung số điện thoại gia đình. Vì vậy, phát hiện một cặp hồ sơ giống nhau chỉ tạo ra **nghi vấn cần xác minh**, chưa phải kết luận hai hồ sơ thuộc cùng một người.

Bài học tập trung vào cách tổ chức hàng đợi nghi trùng: đưa việc gì vào hàng đợi, ai tiếp nhận, ai có quyền kết luận, cần bằng chứng gì và chuyển kết luận sang bước xử lý nào. Đây là phân tích nghiệp vụ y tế thuộc BUSINESS_DOMAIN_HEALTHCARE, nối việc quản lý người bệnh với đặt lịch, tiếp nhận, lượt khám, dịch vụ, kết quả, thuốc, viện phí và quyền lợi bảo hiểm. Không hướng dẫn chẩn đoán, điều trị hoặc thay người có chuyên môn đưa ra quyết định lâm sàng.

Các vai trò, ngưỡng và thời hạn dưới đây là **mô hình minh họa**. Cơ sở phải phê duyệt quy trình phù hợp với tổ chức, hệ thống và quy định áp dụng trước khi vận hành thật.

## 2. Đặt đúng ranh giới giữa các đối tượng

Một hàng đợi tốt không bắt đầu bằng câu hỏi “gộp mã nào vào mã nào?”, mà bằng câu hỏi “đang nghi vấn quan hệ nào, tác động đến việc gì?”.

| Đối tượng | Ý nghĩa trong quy trình | Không được suy ra chỉ vì hồ sơ người bệnh nghi trùng |
|---|---|---|
| Hồ sơ người bệnh | Định danh người bệnh trong phạm vi hệ thống, thông tin hành chính và các liên kết | Hai hồ sơ chắc chắn là cùng người |
| Lịch hẹn | Cam kết dự kiến về người, thời gian, cơ sở hoặc dịch vụ | Hai lịch gần nhau là một lịch, được tự hủy một lịch |
| Lượt khám | Một lần tiếp nhận và xử lý nghiệp vụ cụ thể | Hai lượt khám của cùng người là một lượt |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ gắn với lượt hoặc quy trình được phép | Hai chỉ định giống tên là chỉ định trùng cần xóa |
| Kết quả | Kết quả của dịch vụ, có phiên bản và người chịu trách nhiệm | Kết quả được tự chuyển, sửa nội dung hoặc ghi đè |
| Cấp phát thuốc | Giao dịch cấp phát gắn với yêu cầu và chứng từ liên quan | Được tự hợp nhất hoặc hủy giao dịch |
| Chứng từ viện phí và quyền lợi bảo hiểm | Các nghĩa vụ, thanh toán, hoàn tiền và phần chi trả theo bên chịu trách nhiệm | Gộp định danh đồng nghĩa gộp nợ, hoàn tiền hay xác nhận quyền lợi |

Ví dụ: hai hồ sơ được xác nhận cùng một người có thể vẫn chứa hai lượt khám hợp lệ ở hai thời điểm. Một lịch hẹn trùng cần xử lý theo quy trình đặt lịch riêng; một dịch vụ đã thu tiền cần quy trình hủy và hoàn/điều chỉnh tiền riêng. Hàng đợi định danh không được âm thầm làm các việc đó.

Cần tách bốn lớp:

1. **Tín hiệu:** hệ thống hoặc nhân viên thấy các dữ kiện giống nhau.
2. **Xác minh:** người được phân công kiểm tra bằng chứng theo quy trình.
3. **Kết luận định danh:** cùng người, khác người hoặc chưa đủ cơ sở.
4. **Thực thi sau kết luận:** sửa thông tin hành chính, gộp có kiểm soát, giữ nguyên hoặc xử lý sự cố. Mỗi việc có quyền và kiểm soát riêng.

## 3. Đơn vị công việc và dữ liệu của hàng đợi

### 3.1. Một vụ việc không phải một hàng người bệnh

Mỗi **vụ việc nghi trùng** có mã riêng, liên kết đến ít nhất hai mã hồ sơ trong cùng phạm vi quản lý. Không dùng mã người bệnh làm mã vụ việc vì một hồ sơ có thể xuất hiện ở nhiều nghi vấn khác nhau.

Một vụ việc có thể nhận nhiều tín hiệu. Nếu cùng cặp hồ sơ đã có vụ việc mở, tín hiệu mới được bổ sung vào vụ việc đó thay vì tạo một việc độc lập cho mỗi lần chạy phát hiện. Việc bổ sung phải có thời điểm, nguồn và phiên bản dữ liệu, không ghi đè chứng cứ cũ.

Với nhóm A, B, C, cần lưu quan hệ và kết luận theo từng cặp có liên quan. A giống B về số liên hệ, B giống C về tên không đủ để suy ra cả ba là cùng người. Nhóm chỉ là cách tổ chức công việc, không phải bằng chứng về định danh.

### 3.2. Thông tin tối thiểu cần lưu

| Nhóm thông tin | Trường cần có | Mục đích kiểm soát |
|---|---|---|
| Nhận diện vụ việc | Mã vụ việc; mã hồ sơ liên quan; cơ sở/phạm vi hệ thống; mã vụ việc liên quan | Không kết luận nhầm đối tượng hoặc gộp hai vụ việc không cùng phạm vi |
| Nguồn phát hiện | Tiếp nhận, đặt lịch, phát hiện theo lô hoặc phản ánh; thời điểm; phiên bản quy tắc | Biết vì sao nghi vấn xuất hiện |
| Tín hiệu | Trường trùng/khác; điểm tương đồng nếu có; mã ảnh chụp dữ liệu tại thời điểm phát hiện | Điểm tương đồng chỉ phục vụ sàng lọc |
| Ảnh hưởng vận hành | Có lịch sắp tới, lượt đang mở, chỉ định, kết quả, cấp phát, chứng từ tiền hoặc yêu cầu bảo hiểm hay không | Xếp ưu tiên và chọn đơn vị cần phối hợp |
| Phân công | Hàng đợi tiếp nhận; người xử lý hiện tại; người có quyền kết luận; người thay thế; hạn xử lý | Luôn có đầu mối chịu trách nhiệm |
| Xác minh | Kế hoạch kiểm tra; nguồn bằng chứng; người kiểm tra; thời điểm; phạm vi quyền truy cập | Có thể truy nguyên quá trình kiểm tra |
| Kết luận | Mã kết luận; lý do; bằng chứng viện dẫn; người kết luận; thời điểm; phiên bản | Không đóng việc chỉ bằng ghi chú tự do |
| Bàn giao | Mã yêu cầu xử lý tiếp; bên nhận; trạng thái tiếp nhận/thực hiện; liên kết giao dịch và sự cố | Không bỏ rơi phần việc sau khi kết luận |
| Lưu vết | Lịch sử trạng thái, chuyển người, thay ưu tiên, yêu cầu bổ sung, mở lại | Không mất trách nhiệm qua các lần bàn giao |

Không đưa toàn bộ bệnh án hoặc ảnh giấy tờ vào danh sách hàng đợi chỉ vì “có thể cần”. Màn hình danh sách chỉ hiển thị đủ để phân công: mã hồ sơ, tên đã che theo quyền, dấu hiệu nghi vấn, mức ưu tiên và hạn. Bằng chứng chi tiết được mở theo quyền, có ghi nhận truy cập nếu chính sách yêu cầu. Tránh chép số giấy tờ, nội dung kết quả hoặc thông tin nhạy cảm vào tiêu đề vụ việc và thông báo đẩy.

## 4. Người chịu trách nhiệm kết luận

### 4.1. Phân biệt bốn trách nhiệm

**Người phát hiện** tạo tín hiệu và mô tả tình huống. Người này không mặc nhiên có quyền gộp hoặc xác nhận cùng người.

**Người xử lý vụ việc** kiểm tra, thu thập bằng chứng, ghi nhận mâu thuẫn và đưa ra đề xuất. Đây là người đang chịu trách nhiệm đưa vụ việc tiến triển, kể cả khi đang chờ bên khác.

**Người kết luận định danh** là vai trò được cơ sở chỉ định bằng quy trình, chẳng hạn cán bộ quản lý định danh người bệnh hoặc nhân sự quản lý hồ sơ có thẩm quyền. Hệ thống phải biết cụ thể ai đang giữ vai trò này trong ca trực, không chỉ lưu tên phòng ban.

**Người thực thi** nhận yêu cầu đã phê duyệt để xử lý liên kết, gộp hoặc điều chỉnh hành chính theo quyền. Người thực thi không tự thay đổi kết luận để thao tác được thuận tiện hơn.

Một đơn vị nhỏ có thể giao nhiều nhiệm vụ cho cùng người nếu chính sách cho phép. Tuy nhiên, với vụ việc có mâu thuẫn định danh, nghi gộp nhầm, dữ liệu hạn chế truy cập hoặc giao dịch tài chính phức tạp, nên quy định một bước kiểm tra độc lập phù hợp với rủi ro. Không đặt yêu cầu hai người kiểm tra như một nghĩa vụ pháp lý chung cho mọi cơ sở.

### 4.2. Ma trận trách nhiệm minh họa

Ký hiệu: **A** là đầu mối chịu trách nhiệm cuối cùng cho hoạt động; **R** là người thực hiện; **C** là bên được tham vấn. Mỗi hoạt động có một A, nhưng A của xác minh không nhất thiết là A của thực thi gộp.

| Hoạt động | Tiếp nhận/đặt lịch | Điều phối hàng đợi | Nhân viên xác minh | Người có quyền kết luận | Đơn vị thực thi dữ liệu | Viện phí/bảo hiểm, đơn vị liên quan |
|---|---|---|---|---|---|---|
| Ghi nhận tín hiệu đầy đủ | R | A | C | — | — | C khi phát hiện từ giao dịch |
| Phân loại, giao việc, chuyển cấp | C | A/R | C | C | — | C |
| Thu thập bằng chứng đúng quyền | C | C | A/R | C | — | C theo phần việc |
| Kết luận quan hệ định danh | C | C | R đề xuất | A/R | C | C khi có ảnh hưởng |
| Thực hiện gộp theo yêu cầu được duyệt | — | C | C | C | A/R | C |
| Đối chiếu tiền và quyền lợi sau thay đổi | — | C | — | C | C | A/R theo giao dịch được giao |
| Theo dõi việc đã bàn giao đến khi có xác nhận | — | A/R | C | C | R phản hồi | R phản hồi |

Nhân viên viện phí có thể xác minh chứng từ, nhưng không vì có một hóa đơn mang tên giống nhau mà quyết định hai hồ sơ là cùng người. Tương tự, nhân viên công nghệ có thể hỗ trợ đối chiếu mã và khôi phục kỹ thuật, nhưng không tự trở thành chủ thể kết luận định danh.

### 4.3. Bàn giao ca và tránh việc vô chủ

- Vụ việc mới thuộc một hàng đợi có đầu mối điều phối ngay cả khi chưa có cá nhân nhận.
- Khi giao việc, lưu người giao, người nhận, thời điểm và hạn. Trạng thái “đã giao” chưa thay thế xác nhận tiếp nhận nếu quy trình yêu cầu nhận việc.
- Khi đổi ca hoặc nghỉ, chuyển sang người thay thế; không xóa lịch sử người cũ.
- Quá hạn phải có tuyến chuyển cấp cụ thể. Gửi thông báo cho một nhóm chung mà không có người chịu trách nhiệm chưa phải là chuyển cấp hoàn tất.
- Khi đang chờ bằng chứng, người xử lý hiện tại vẫn chịu trách nhiệm theo dõi. Chuyển sang “chờ” không làm mất người sở hữu vụ việc.

## 5. Luồng trạng thái và kết luận

Nên tách **trạng thái công việc** khỏi **kết luận định danh** để báo cáo không nhầm “đã xử lý” với “đã xác nhận trùng”.

```mermaid
flowchart TD
    N["Ghi nhận tín hiệu và kiểm tra vụ việc lặp"] --> D["Điều phối phân công người xử lý và người kết luận"]
    D --> V["Xác minh đúng phạm vi quyền"]
    V -->|Thiếu dữ kiện| B["Chờ bổ sung có người theo dõi và hạn xem lại"]
    B -->|Có bằng chứng mới| V
    V --> K["Trình đề xuất và mâu thuẫn cho người có thẩm quyền"]
    K -->|Trả lại xác minh| V
    K --> C["Lưu kết luận có phiên bản và người ký"]
    C -->|Chưa đủ cơ sở| B
    C -->|Cùng người| H["Chờ bên thực thi nhận yêu cầu đã duyệt"]
    C -->|Khác người hoặc tín hiệu không hợp lệ| Z["Đóng khi đã lưu lý do và hoàn tất phần việc cần thiết"]
    H -->|Đã nhận| T["Theo dõi thực thi và đối chiếu liên kết"]
    T --> R{"Đối chiếu đạt yêu cầu?"}
    R -->|Có| Z
    R -->|Không| I["Ghi sự cố và chuyển đầu mối có thẩm quyền"]
    I --> T
    Z -->|Bằng chứng mới hoặc phản đối| V
```

Sơ đồ mô tả luồng thông thường, không thay thế điều kiện chuyển trạng thái ở bảng dưới. Nhánh mở lại phải giữ kết luận cũ và tạo phiên bản mới; nếu đã thực thi gộp, chuyển quy trình nghi gộp nhầm thay vì lặp lại gộp. Việc đóng hành chính khi chưa đủ cơ sở chỉ được áp dụng theo điều kiện riêng nêu ở mục 5.2.

### 5.1. Trạng thái công việc

| Trạng thái | Điều kiện vào | Điều kiện rời |
|---|---|---|
| Mới ghi nhận | Đủ mã hồ sơ, nguồn và lý do nghi vấn | Điều phối xác nhận nhận vào hàng đợi, kiểm tra việc tương tự |
| Đã phân công | Có người xử lý, người kết luận và hạn | Người xử lý bắt đầu hoặc từ chối có lý do để điều phối lại |
| Đang xác minh | Đã nhận việc, có phạm vi kiểm tra | Có đề xuất hoặc thiếu dữ kiện cần bổ sung |
| Chờ bổ sung | Ghi rõ thiếu gì, ai cung cấp, hẹn xem lại | Bằng chứng đến hoặc đến hạn rà soát |
| Chờ kết luận | Đề xuất, bằng chứng và mâu thuẫn đã được ghi | Người có quyền chấp nhận, bác đề xuất hoặc trả lại xác minh |
| Đã kết luận, chờ bàn giao | Đã ký nhận kết luận định danh | Bên thực thi nhận yêu cầu, hoặc xác nhận không cần thực thi |
| Đang theo dõi thực thi | Có yêu cầu liên kết được bên nhận tiếp nhận | Có bằng chứng thực thi xong hoặc phát sinh sự cố |
| Đã đóng | Kết luận được lưu; việc tiếp theo hoàn tất hoặc được chuyển sang hồ sơ độc lập có người nhận và cơ chế theo dõi | Chỉ mở lại khi có bằng chứng hoặc phản ánh mới, kèm lý do |

Không cần mọi kết luận đều đi qua thao tác gộp. Kết luận “khác người” có thể đóng sau khi lưu lý do và biện pháp tránh cảnh báo lặp sai. Kết luận “cùng người” chưa được đóng chỉ vì gửi một yêu cầu gộp không biết ai đã nhận.

### 5.2. Bộ kết luận định danh

| Kết luận | Ý nghĩa | Xử lý tiếp |
|---|---|---|
| Cùng một người | Bằng chứng đáp ứng quy tắc xác minh đã được phê duyệt, mâu thuẫn trọng yếu đã giải quyết | Đề xuất hồ sơ giữ làm đầu mối; đánh giá ảnh hưởng và bàn giao xử lý có kiểm soát |
| Khác người | Có căn cứ đủ tin cậy cho thấy là hai người | Giữ riêng; lưu lý do; tránh cảnh báo lặp sai theo phạm vi và thời hạn được duyệt |
| Chưa đủ cơ sở | Không đủ bằng chứng hoặc còn mâu thuẫn | Giữ nguyên định danh; xác định việc cần bổ sung, người theo dõi và thời điểm xem lại |
| Tín hiệu không hợp lệ | Tham chiếu sai, lỗi quy tắc hoặc một mã bị đưa vào hai lần | Ghi lý do; chuyển lỗi quy tắc nếu cần, không tính là một ca “khác người” |

“Chưa đủ cơ sở” không phải kết luận “khác người”. Nếu phải đóng hành chính một vụ việc chưa thể xác minh tiếp, cần lưu riêng trạng thái chưa xác định, lý do dừng, điều kiện mở lại và đầu mối theo dõi. Không biến thời hạn xử lý thành áp lực để đoán kết luận.

Khi mở lại, tạo phiên bản kết luận mới và giữ nguyên bản cũ. Thông báo cho các bên đang dựa vào kết luận trước; nếu thao tác gộp đã thực hiện, chuyển sang quy trình xử lý nghi gộp nhầm thay vì chỉ đổi nhãn trên hàng đợi.

## 6. Ưu tiên, hạn xử lý và chuyển cấp

Mức ưu tiên dựa trên **tác động đang diễn ra**, không chỉ dựa trên điểm giống nhau. Điểm rất cao nhưng không có hoạt động sắp tới có thể ít khẩn hơn một nghi vấn vừa xuất hiện tại tiếp nhận.

Ví dụ cơ chế nội bộ, không phải cam kết thời gian chung của ngành:

| Mức | Tình huống minh họa | Cam kết vận hành giả định |
|---|---|---|
| P1 | Đang sử dụng định danh có nghi vấn; phản ánh dữ liệu đã gắn nhầm; nghi gộp nhầm | Điều phối nhận việc trong 15 phút làm việc và chuyển ngay cho đầu mối có thẩm quyền; rà soát tiến độ trong ca |
| P2 | Có lịch hẹn trong ngày làm việc kế tiếp hoặc giao dịch sắp được quyết toán | Nhận việc trong 4 giờ làm việc; đặt hạn kết luận hoặc kế hoạch bổ sung trước mốc nghiệp vụ liên quan |
| P3 | Nghi vấn hồi cứu, chưa có hoạt động đang chờ | Nhận việc trong 1 ngày làm việc; rà soát trong 3 ngày làm việc |

Thời gian nhận việc, thời gian có kết luận và thời gian thực thi là ba chỉ số khác nhau. Không hứa “kết luận trong 15 phút” khi bằng chứng có thể chưa đủ. Quy định phải nói rõ lịch làm việc, ngoài giờ, người thay thế và tuyến trực nhận P1; không áp dụng giờ làm việc thông thường cho vấn đề đang cần xử lý ngoài giờ mà không có phương án tiếp nhận.

Trạng thái chờ cần có hai đồng hồ: thời gian từ lúc phát hiện vẫn tiếp tục ghi nhận; thời gian xử lý theo cam kết chỉ được tạm dừng theo lý do được phê duyệt. Đến hạn bổ sung phải nhắc người xử lý, rồi chuyển cấp nếu chưa có tiến triển. Nhân viên không được tự hạ ưu tiên chỉ để tránh quá hạn.

Nếu cần giới hạn một thao tác đang rủi ro, ghi rõ thao tác nào, ai cho phép, thời hạn và phương án xử lý thay thế. Không mặc định khóa toàn bộ hồ sơ, chặn tiếp nhận hoặc làm gián đoạn hoạt động cần thiết chỉ vì có cảnh báo nghi trùng. Việc tiếp tục sử dụng định danh nào trong lúc chờ phải theo quy trình được cơ sở phê duyệt, do đúng vai trò phụ trách quyết định.

## 7. Bằng chứng và nguyên tắc ra kết luận

### 7.1. Danh sách kiểm tra cho người xác minh

1. Xác nhận đúng mã hồ sơ, đúng hệ thống và đúng phạm vi cơ sở. Mã cục bộ có thể giống nhau ở hai hệ thống nhưng không cùng nghĩa.
2. Đọc tín hiệu và dữ kiện tại thời điểm phát hiện; kiểm tra dữ liệu hiện tại có thay đổi hay không.
3. Đối chiếu các thuộc tính định danh được phép dùng: họ tên, ngày sinh, mã giấy tờ hoặc định danh hợp lệ, thông tin liên hệ và lịch sử thay đổi có nguồn. Không có một trường nào được mặc định luôn đúng trong mọi tình huống.
4. Xác định mâu thuẫn: giấy tờ khác nhau, thông tin do người khác cung cấp, dữ liệu đã từng sửa, mã bảo hiểm có thể nhập nhầm. Không bỏ qua mâu thuẫn chỉ vì có nhiều trường giống.
5. Thu thập bổ sung qua kênh được phép và xác minh đúng người nhận. Không gửi toàn bộ thông tin của hồ sơ còn lại cho người đang được hỏi để “nhờ xác nhận”.
6. Ghi nhận nguồn, người kiểm tra và kết quả đối chiếu; chỉ giữ bản sao hoặc tham chiếu bằng chứng theo chính sách, không thu thập vượt nhu cầu.
7. Lập đề xuất, nêu phần đã chắc và phần còn thiếu. Người có quyền kết luận phải xem mâu thuẫn trọng yếu trước khi ký nhận.

Trùng tên, cùng địa chỉ hoặc số điện thoại chung là tín hiệu yếu khi đứng riêng. Khác số liên hệ cũng không tự chứng minh khác người vì thông tin có thể thay đổi. Bằng chứng giấy tờ được kiểm tra theo quy trình có thể có giá trị cao hơn một thông tin nhập tay chưa xác minh, nhưng vẫn cần xử lý khả năng ghi sai, dùng nhầm hoặc cập nhật không đúng người.

Lịch sử dịch vụ, kết quả hay thuốc không nên trở thành cách “đoán người bệnh” bằng cách đọc rộng hồ sơ chuyên môn. Chỉ đơn vị được phép mới kiểm tra liên kết liên quan khi thực sự cần; nội dung nhạy cảm không được đưa vào ghi chú chung. Nếu còn mâu thuẫn quan trọng, giữ kết luận chưa đủ cơ sở và chuyển cấp.

### 7.2. Nội dung bắt buộc của bản kết luận

- Danh sách mã hồ sơ và quan hệ cụ thể được kết luận; không dùng “gộp cả nhóm” khi chưa xác minh từng quan hệ.
- Kết luận định danh, lý do và bằng chứng được viện dẫn.
- Cách xử lý các mâu thuẫn; phần chưa được xác minh và giới hạn của kết luận.
- Người đề xuất, người kết luận, thời điểm và phiên bản.
- Hồ sơ được đề xuất làm đầu mối nếu cùng người, lý do lựa chọn và các trường cần xử lý riêng. Không chọn chỉ vì mã nhỏ hơn hoặc hồ sơ có nhiều tiền hơn.
- Việc tiếp theo, bên nhận, các điều kiện kiểm tra trước thực thi và hạn phản hồi.

Kết luận cùng người không có nghĩa mọi trường hành chính của một hồ sơ đều đúng. Ví dụ, một hồ sơ có tên đã xác minh nhưng số liên hệ cũ; hồ sơ còn lại có số liên hệ mới đã xác minh. Quy tắc chọn giá trị và lưu nguồn cập nhật là một quyết định riêng, không phải “giữ tất cả dữ liệu của hồ sơ chính”.

## 8. Kiểm soát ảnh hưởng sau kết luận

Hàng đợi xác minh không thực hiện toàn bộ quy trình gộp, nhưng phải bàn giao đủ thông tin để bước đó không làm mất dữ liệu hoặc trách nhiệm.

| Phần chịu ảnh hưởng | Nội dung cần kiểm tra khi bàn giao | Chủ thể xác nhận phần việc |
|---|---|---|
| Lịch hẹn | Còn hiệu lực hay đã hủy; có khả năng hai lịch đặt trùng; người nhận thông báo đúng | Bộ phận đặt lịch |
| Lượt khám | Liên kết người bệnh, trạng thái mở/đóng và mã tham chiếu ban đầu | Đơn vị quản lý lượt khám |
| Chỉ định, kết quả | Đúng quan hệ chỉ định–kết quả, quyền truy cập, trạng thái phát hành và lịch sử phiên bản | Đơn vị quản lý dịch vụ/kết quả theo thẩm quyền |
| Cấp phát thuốc | Đúng giao dịch và chứng từ, không tự hủy hoặc tạo cấp phát mới | Bộ phận phụ trách cấp phát |
| Viện phí | Người nộp, bên chịu tiền, khoản đã thu, công nợ, hoàn/điều chỉnh và chứng từ | Viện phí/kế toán |
| Bảo hiểm hoặc bên bảo lãnh | Định danh người hưởng, hồ sơ yêu cầu, khoản chờ đối chiếu, khoản đã được xác nhận | Đầu mối bảo hiểm/bảo lãnh |
| Tra cứu và tích hợp | Mã cũ còn tra được qua ánh xạ được phép; hệ thống nhận không nhân đôi giao dịch | Đơn vị thực thi dữ liệu/tích hợp |

**Ví dụ đối chiếu trách nhiệm tiền, hoàn toàn giả lập:** dịch vụ DV-GIA-LAP-01 có tổng tiền 900.000 đồng. Chứng từ đang ghi người bệnh chịu 300.000 đồng và đã nộp đủ; 600.000 đồng còn lại là khoản đề nghị bảo hiểm thanh toán, chưa được xác nhận. Khi hai hồ sơ được xác nhận cùng người, trạng thái phải vẫn phân biệt “300.000 đồng đã thu của người bệnh” và “600.000 đồng chờ bảo hiểm đối chiếu”. Không được đổi thành bảo hiểm đã trả, không cộng thành người bệnh còn nợ 900.000 đồng, cũng không thu lại 300.000 đồng.

Nếu dịch vụ này bị hủy, yêu cầu hủy/hoàn/điều chỉnh phải theo quy trình viện phí riêng. Nếu kết quả bị gắn nhầm và cần điều chỉnh, phải theo quy trình điều chỉnh có người phê duyệt, lưu phiên bản và lý do; không xóa kết quả cũ để hàng đợi trông như đã giải quyết.

Các điều kiện bàn giao tối thiểu gồm: bản kết luận được phê duyệt, danh sách liên kết cần kiểm tra, ảnh chụp trạng thái nghiệp vụ hoặc phiên bản tham chiếu, người nhận và tiêu chí xác nhận. Nếu dữ liệu thay đổi trọng yếu sau khi xác minh, yêu cầu phải được rà soát lại trước thực thi. Sau thực thi, đối chiếu số lượng và trạng thái liên kết; có cơ chế dừng và chuyển sự cố khi không khớp.

## 9. Phân quyền, bảo vệ dữ liệu và dấu vết

### 9.1. Quyền theo nhiệm vụ

- **Tiếp nhận/đặt lịch:** tạo nghi vấn, xem phần thông tin hành chính được cấp quyền và tình trạng xử lý cần thiết; không tự xem toàn bộ hồ sơ chuyên môn hoặc gộp hồ sơ.
- **Điều phối:** xem danh sách, ưu tiên và phân công; quyền điều phối không tự bao gồm quyền đọc mọi bằng chứng.
- **Người xác minh:** đọc dữ kiện định danh và bằng chứng trong phạm vi vụ việc; yêu cầu hỗ trợ khi cần dữ liệu ngoài quyền.
- **Người kết luận:** phê duyệt kết luận theo phạm vi được giao; không thể ký thay một cơ sở nằm ngoài quyền chỉ vì hai hồ sơ xuất hiện cùng danh sách.
- **Người thực thi dữ liệu:** thao tác theo yêu cầu đã duyệt; không tự phê duyệt bằng cách dùng tài khoản kỹ thuật.
- **Viện phí/bảo hiểm và đơn vị chuyên môn:** chỉ nhận phần việc và dữ liệu cần cho đối chiếu của mình, không nhận bản sao toàn bộ hồ sơ vì được tham vấn.
- **Kiểm tra tuân thủ:** truy cập nhật ký và chứng cứ theo phân công kiểm tra, có phạm vi và dấu vết.

Cần kiểm tra quyền ở từng hành động và từng vụ việc, không chỉ ẩn nút trên giao diện. Xuất danh sách, tải bằng chứng, xem lịch sử và mở hồ sơ đã gộp cũng là quyền cần quản lý. Quyền truy cập khẩn hoặc ngoại lệ, nếu cơ sở có, phải theo chính sách riêng và được kiểm tra sau đó; không dùng làm lối tắt xử lý hàng đợi.

### 9.2. Dấu vết không được mất

Nhật ký cần cho biết ai đã tạo tín hiệu, xem bằng chứng, thay ưu tiên, nhận/chuyển việc, kết luận, yêu cầu thực thi và đóng/mở lại vụ việc. Mỗi thay đổi ghi giá trị trước/sau cần thiết, lý do và thời điểm. Không cho người dùng sửa lịch sử kết luận cũ như sửa một ghi chú thông thường.

Chính sách phải xác định nơi lưu bằng chứng, quyền tải xuống, thời gian lưu, cách xử lý bản sao tạm và phạm vi cung cấp cho bên khác. Chỉ lưu thông tin cần thiết; thời gian lưu không được tự đặt trong bài học thay cho quy định áp dụng. Môi trường thực hành phải dùng dữ liệu giả lập, không sao chép hồ sơ thật rồi chỉ đổi tên, vì mã, lịch sử và liên kết còn có thể nhận diện người bệnh.

## 10. Sản phẩm mẫu: bộ quy tắc và bàn giao hàng đợi

### 10.1. Đầu vào và yêu cầu của kịch bản

Cơ sở mô phỏng CS-MO-PHONG chỉ dùng dữ liệu huấn luyện. Các chuỗi định danh dưới đây là token giả, không phải số giấy tờ thật. Tại mốc T0, hàng đợi có ba vụ việc độc lập; không cộng dồn tiền hoặc dữ liệu giữa các vụ việc.

| Vụ việc | Hồ sơ A | Hồ sơ B | Tín hiệu và dữ kiện hiện có | Hoạt động liên quan |
|---|---|---|---|---|
| VX-01 | NB-GIA-01: Nguyễn Minh An, sinh 1990-02-10, token GT-GIA-ALPHA đã xác minh | NB-GIA-02: Nguyen Minh An, sinh 1990-02-10, cùng token nhưng nguồn nhập tay chưa xác minh | Tên khác dấu, ngày sinh giống, một token giống nhưng độ tin cậy hai nguồn khác nhau | NB-GIA-02 có lịch hẹn trong ngày làm việc kế tiếp; chưa có xác nhận cùng người |
| VX-02 | NB-GIA-03: Trần Gia Hân, sinh 2001-05-12, token GT-GIA-BETA | NB-GIA-04: Trần Gia Hân, sinh 2004-05-12, token GT-GIA-GAMMA | Cùng số liên hệ LIEN-HE-GIA-DINH; nguồn tiếp nhận ghi dùng số liên hệ gia đình | Hai hồ sơ chưa có giao dịch đang chờ |
| VX-03 | NB-GIA-05: Lê Thanh Bình, sinh 1985-08-20, token GT-GIA-DELTA | NB-GIA-06: Le Thanh Binh, sinh 1985-08-20, chưa có token | Tên/ngày sinh giống; người cung cấp thông tin cho hồ sơ B chưa được xác minh | Hồ sơ A có lượt đang mở; hồ sơ B có DV-GIA-LAP-01 và cơ cấu tiền 900.000/300.000/600.000 đồng ở mục 8; xuất hiện phản ánh nghi gắn nhầm dữ liệu |

Phân công giả lập:

- Điều phối viên **DP-01** quản lý hàng đợi và bàn giao ca.
- Nhân viên **XM-01** có quyền kiểm tra dữ liệu định danh, không có quyền xem nội dung kết quả.
- Cán bộ **KL-01** có quyền kết luận định danh tại CS-MO-PHONG.
- Nhân viên **TH-01** thực thi thay đổi được duyệt.
- Đầu mối **VP-01** đối chiếu viện phí; **BH-01** theo dõi khoản bảo hiểm chưa xác nhận.

Yêu cầu đối với sản phẩm nghiệp vụ mẫu:

1. Xếp ưu tiên cho ba vụ việc và ghi lý do; tách hạn nhận việc khỏi hạn có kết luận.
2. Chỉ định người xử lý, người kết luận và thông tin cần bổ sung. Không kết luận cùng người chỉ từ bảng đề bài.
3. Lập một dòng nhật ký mẫu cho việc bàn giao VX-03 khi XM-01 hết ca; người thay thế là XM-02.
4. Xác định thao tác nào XM-01 không được làm, và các bên cần nhận bàn giao nếu VX-03 được kết luận cùng người.
5. Viết tiêu chí đóng VX-01 nếu sau đó đã đủ bằng chứng cùng người, nhưng yêu cầu thực thi chưa được TH-01 tiếp nhận.

### 10.2. Dữ kiện bổ sung trong quá trình xác minh

Sau bước phân loại ban đầu, các đầu mối ghi nhận thêm dữ kiện sau:

- **VX-01:** qua kênh xác minh được phê duyệt, XM-01 đối chiếu được cả hai nguồn nhập với cùng định danh, xác nhận sai khác do nhập tên không dấu và ghi nguồn bằng chứng. KL-01 xem xét, ký kết luận cùng người. Chưa có xác nhận nhận yêu cầu từ TH-01.
- **VX-02:** nguồn định danh được kiểm tra theo quy trình xác nhận đây là hai người trong cùng gia đình, có hai token khác nhau hợp lệ trong dữ liệu mô phỏng. KL-01 ký kết luận khác người.
- **VX-03:** chưa có bằng chứng giải quyết phản ánh gắn nhầm. VP-01 chỉ xác nhận đã thu 300.000 đồng; BH-01 xác nhận 600.000 đồng vẫn chờ đối chiếu. Đây không phải bằng chứng hai hồ sơ cùng người.

### 10.3. Sản phẩm đầu ra và nhánh xử lý

**VX-01:** xếp P2 theo lịch hẹn sắp tới. Ban đầu cần bổ sung kiểm tra nguồn token nhập tay; chưa đủ để gộp ngay. Sau dữ kiện bổ sung, lưu kết luận cùng người, người ký và nguồn chứng cứ. Trạng thái vẫn là “đã kết luận, chờ bàn giao”, chưa đóng hoàn tất vì TH-01 chưa nhận. DP-01 theo dõi và chuyển cấp khi quá hạn nhận yêu cầu. Bộ phận đặt lịch kiểm tra lịch còn hiệu lực; không tự hủy lịch do hồ sơ được gộp.

**VX-02:** có thể xếp P3 theo giả định không có hoạt động đang chờ. Số liên hệ gia đình không đủ để kết luận trùng. Sau xác minh, kết luận khác người và giữ hai hồ sơ. Nếu cấu hình hạn chế cảnh báo lặp, lưu theo đúng cặp, lý do và điều kiện hết hiệu lực; dữ kiện mới có mâu thuẫn vẫn phải tạo hoặc mở lại vụ việc được xem xét. Không chặn vĩnh viễn mọi cảnh báo của hai hồ sơ.

**VX-03:** xếp P1 vì có lượt đang mở và phản ánh gắn nhầm, không phải vì điểm tương đồng cao. Chuyển KL-01 và các đầu mối liên quan; giữ trạng thái chưa đủ cơ sở. XM-01 không tự đọc kết quả ngoài quyền, không gộp, không xóa dữ liệu và không thay khoản bảo hiểm chờ đối chiếu thành đã thanh toán. Nếu cần xem xét liên kết kết quả, giao cho đơn vị có thẩm quyền theo quy trình sự cố và chỉ chia sẻ phần thông tin cần thiết.

Một dòng nhật ký bàn giao hợp lệ có thể là:

> VX-03, T0 + 40 phút: DP-01 chuyển người xử lý từ XM-01 sang XM-02 do đổi ca; XM-02 xác nhận nhận việc. Kết luận hiện tại: chưa đủ cơ sở. Đang chờ đầu mối có thẩm quyền xác minh phản ánh gắn nhầm; KL-01 tiếp tục chịu trách nhiệm kết luận. Giữ ưu tiên P1, giữ mốc phát hiện T0, hẹn kiểm tra tiến độ tại T0 + 60 phút.

Nếu VX-03 về sau có đủ bằng chứng cùng người, việc đó vẫn không giải quyết phản ánh gắn nhầm một cách tự động. Cần kiểm tra từng liên kết và giao dịch. VP-01 chịu trách nhiệm phần 300.000 đồng đã thu; BH-01 chịu trách nhiệm theo dõi 600.000 đồng chờ đối chiếu, không tự tạo kết quả chấp thuận. Đơn vị chuyên môn xử lý liên kết và điều chỉnh kết quả có lưu vết nếu được xác nhận cần điều chỉnh.

### 10.4. Theo dõi VX-01 từ kết luận đến đóng vụ việc

Các diễn biến tiếp theo dưới đây là **bổ sung giả lập riêng cho VX-01**, không đổi dữ kiện VX-02/VX-03 và không đưa khoản tiền của VX-03 sang VX-01. Phiếu phê duyệt HSG-01 ghi NB-GIA-01 là hồ sơ đầu mối vì nguồn định danh đã được kiểm tra; giữ giá trị tên có dấu đã xác minh và lập ánh xạ NB-GIA-02 về NB-GIA-01. Bộ phận đặt lịch xác nhận chỉ có một lịch hẹn LH-GIA-01 còn hiệu lực, chưa tạo lượt khám; không có dịch vụ hoặc chứng từ tiền cần xử lý trong VX-01. TH-01 có quyền thực thi tại CS-MO-PHONG.

| Mốc | Bằng chứng/đầu ra được lưu | Trạng thái và trách nhiệm sau bước |
|---|---|---|
| T0 | Nguồn phát hiện, cặp NB-GIA-01/NB-GIA-02, P2, DP-01 giao XM-01; KL-01 là người kết luận | Đã phân công; giữ thời điểm phát hiện và hạn nhận theo P2 |
| T1 | XM-01 nhận việc, lưu nguồn đối chiếu hai token và sai khác tên; KL-01 ký kết luận v1, gắn HSG-01 | Đã kết luận, chờ bàn giao; DP-01 theo dõi, chưa ghi “đã gộp” |
| T2 | TH-01 xác nhận nhận HSG-01 và kiểm tra phiên bản hồ sơ chưa đổi; đầu mối đặt lịch nhận phần kiểm tra LH-GIA-01 | Đang theo dõi thực thi; TH-01 chịu trách nhiệm thao tác được duyệt, DP-01 theo dõi phản hồi |
| T3 | TH-01 ghi mã tác vụ, ánh xạ mã cũ/mới, giá trị trước/sau theo phiếu; đầu mối đặt lịch xác nhận LH-GIA-01 vẫn còn hiệu lực, tra được từ mã cũ qua ánh xạ theo quyền | Chờ đối chiếu hoàn tất; không phát sinh lịch, lượt, chỉ định hay thanh toán mới |
| T4 | DP-01 nhận xác nhận đối chiếu liên kết, trạng thái và quyền truy cập; lưu mã phản hồi của TH-01 và đặt lịch | Đã đóng; giữ kết luận v1, phiếu HSG-01, nhật ký và điều kiện mở lại |

**Bộ tiêu chí chấp nhận gắn với sản phẩm mẫu:**

| Mã | Given — Điều kiện | When — Hành động | Then — Kết quả kiểm chứng |
|---|---|---|---|
| AC-01 | VX-01 chưa có kết luận được ký | XM-01 đề nghị gộp | Không thực thi; lưu đề xuất và chuyển KL-01 xem xét |
| AC-02 | KL-01 đã ký v1 nhưng TH-01 chưa nhận | DP-01 xem tình trạng vụ việc | Hiện “đã kết luận, chờ bàn giao”, người theo dõi và hạn; chưa cho đóng hoàn tất |
| AC-03 | HSG-01 được duyệt, TH-01 có quyền, phiên bản còn khớp | TH-01 nhận và thực thi | Lưu mã tác vụ, ánh xạ cùng thay đổi hành chính được duyệt; không xóa lịch sử nguồn |
| AC-04 | Chỉ có LH-GIA-01 còn hiệu lực | Hoàn tất ánh xạ hồ sơ | Lịch vẫn giữ thời gian/trạng thái; không tự tạo lượt khám hay hủy lịch |
| AC-05 | Đủ phản hồi thực thi và đối chiếu từ các bên | DP-01 đóng VX-01 | Lưu người đóng, thời điểm, tham chiếu chứng cứ; tra lại được hành trình T0–T4 |
| AC-06 | Dữ kiện định danh đổi trọng yếu sau v1, trước khi thực thi | TH-01 kiểm tra điều kiện | Dừng yêu cầu theo phiên bản cũ, nêu sai khác và trả rà soát; không ghi đã gộp |

**Ba lựa chọn thiết kế và lý do:** (1) lưu kết luận và thực thi ở hai trường riêng để chữ ký không bị hiểu thành đã gộp; (2) lưu xác nhận nhận việc của từng bên để phát hiện đúng chỗ bàn giao đang tắc; (3) đối chiếu cả ánh xạ lẫn lịch hẹn sau thực thi để đổi định danh không trở thành thao tác hủy hoặc nhân đôi lịch. Mã cũ còn tra cứu qua ánh xạ không có nghĩa mọi vai trò được đọc mọi liên kết.

**Nhánh ngoại lệ:** nếu ở T2 phát hiện thêm LH-GIA-02 trùng khung giờ với LH-GIA-01, chuyển cả hai mã lịch và trạng thái cho đầu mối đặt lịch xử lý theo quyền; không tự hủy một lịch vì NB-GIA-02 trở thành mã cũ. Nếu ở T3 một hệ thống nhận không xác nhận ánh xạ, giữ vụ việc ở theo dõi thực thi, tạo sự cố có người nhận và đối chiếu lại trước khi đóng. Không chạy lại toàn bộ tác vụ đã thành công chỉ để lấy thông báo xanh.

## 11. Tiêu chí nghiệm thu nghiệp vụ

Dùng các kiểm thử dưới đây trên dữ liệu giả lập. Mỗi ca cần kiểm tra cả trạng thái, người chịu trách nhiệm, quyền truy cập, lịch sử và tác động giao dịch, không chỉ thông báo thành công trên màn hình.

| Ca kiểm chứng | Điều kiện và hành động | Kết quả mong đợi |
|---|---|---|
| Tạo tín hiệu lặp | VX-01 đang mở, phát hiện lại cùng cặp | Không nhân đôi việc độc lập; bổ sung nguồn và thời điểm vào vụ việc hiện có |
| Cùng số liên hệ | Tạo VX-02 từ số liên hệ gia đình | Chỉ tạo nghi vấn; không tự kết luận cùng người hoặc gộp |
| Có mâu thuẫn | VX-03 chưa giải quyết phản ánh gắn nhầm | Không cho chuyển thành cùng người chỉ vì điểm giống cao; lưu việc cần bổ sung |
| Kết luận sai quyền | XM-01 thử ký kết luận hoặc thực thi gộp | Bị từ chối ở lớp kiểm soát quyền; không đổi trạng thái hay dữ liệu; ghi sự kiện theo chính sách |
| Xem ngoài phạm vi | XM-01 mở nội dung kết quả không được cấp quyền | Không lộ nội dung; có hướng yêu cầu bên được phép hỗ trợ |
| Chờ và quá hạn | Vụ việc chờ bổ sung vượt mốc hẹn | Giữ chủ sở hữu, hiện tuổi vụ việc và chuyển cấp đúng tuyến; không tự kết luận khác người |
| Đổi ca | Chuyển XM-01 sang XM-02 | Lưu người trước/sau và xác nhận nhận; không đặt lại thời điểm phát hiện hoặc xóa bằng chứng |
| Hai người cùng kết luận | Hai phiên xử lý cùng một phiên bản VX-01 | Không ghi đè âm thầm; người thao tác sau phải xem lại phiên bản mới trước khi gửi |
| Quan hệ theo nhóm | A–B đã cùng người, B–C chưa đủ cơ sở | Không tự đưa C vào nhóm gộp được phê duyệt |
| Kết luận nhưng chưa bàn giao | VX-01 đã ký, TH-01 chưa nhận | Không ghi đã gộp hoặc đóng hoàn tất; DP-01 còn nhiệm vụ theo dõi |
| Dữ liệu thay đổi | Có thay đổi trọng yếu sau xác minh, trước thực thi | Phát hiện phiên bản không còn phù hợp; rà soát lại thay vì chạy yêu cầu cũ |
| Tiền và quyền lợi | Xử lý hồ sơ có DV-GIA-LAP-01 | Giữ đúng tổng 900.000 đồng, 300.000 đồng đã thu, 600.000 đồng chờ bảo hiểm; không thu/hoàn/phê duyệt tự động |
| Phát sinh hủy dịch vụ | Sau kết luận có yêu cầu hủy dịch vụ đã thu tiền | Tạo quy trình hủy/hoàn/điều chỉnh riêng; liên kết về vụ việc, không xóa chứng từ |
| Kết luận bị phản đối | Có chứng cứ mới sau khi vụ việc đóng | Mở lại có phiên bản, giữ lịch sử và thông báo bên liên quan; nếu đã gộp thì chuyển xử lý nghi gộp nhầm |

## 12. Theo dõi chất lượng hàng đợi

Các chỉ số cần trả lời “nghi vấn được xử lý đúng và có trách nhiệm chưa?”, không chỉ “đã đóng bao nhiêu việc?”.

- **Tồn đọng theo ưu tiên và tuổi việc:** đếm vụ việc còn mở, tách P1/P2/P3, không dùng tổng tín hiệu để thay tổng vụ việc.
- **Thời gian nhận việc:** từ lúc ghi nhận đến khi người phụ trách nhận. Theo dõi riêng thời gian đi đến kết luận và thời gian hoàn tất thực thi.
- **Tỷ lệ quá hạn:** số vụ việc vượt hạn của từng giai đoạn chia cho số vụ việc đến hạn trong giai đoạn đó; giải thích quy tắc tạm dừng.
- **Tỷ lệ chưa đủ cơ sở:** chỉ ra thiếu dữ liệu hoặc kênh xác minh, không coi nhân viên có tỷ lệ này cao mặc nhiên là làm kém.
- **Tỷ lệ mở lại và kết luận thay đổi:** theo dõi nguyên nhân, phiên bản quy tắc phát hiện và nguồn dữ liệu; không mặc định mọi mở lại là lỗi cá nhân.
- **Chất lượng bàn giao:** số yêu cầu chưa có người nhận, thời gian chờ, liên kết sai hoặc giao dịch chưa đối chiếu sau thực thi.
- **Sự cố quyền và dữ liệu:** truy cập ngoài phạm vi, xuất bằng chứng không đúng quyền, nghi gộp nhầm và thông báo lộ thông tin.

Không tối ưu tỷ lệ “cùng người” như một thành tích. Hàng đợi có nhiều kết luận khác người vẫn có thể đang bảo vệ tốt định danh; ngược lại, đóng nhanh nhưng không đủ bằng chứng hoặc bỏ qua bàn giao là kết quả kém.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Tự gộp vì điểm giống 98% hoặc cùng số liên hệ | Nhầm tín hiệu sàng lọc với bằng chứng; hai người trong gia đình có thể bị trộn dữ liệu | Điểm giống chỉ tạo/xếp nghi vấn; ghi mâu thuẫn, kiểm tra nguồn và chuyển người có quyền kết luận |
| Chỉ lưu “phòng hồ sơ xử lý” mà không có người nhận | Không ai theo dõi khi chờ hoặc đổi ca; quá hạn nhưng không xác định được trách nhiệm | Lưu hàng đợi, cá nhân đang xử lý, người thay thế, người kết luận và xác nhận nhận; quá hạn chuyển DP-01 theo tuyến đã định |
| Đóng ngay khi KL-01 ký “cùng người” | Lẫn kết luận với thực thi; yêu cầu gộp có thể chưa được ai nhận | Sai: “đã gộp”. Đúng: “đã kết luận, chờ bàn giao”; chỉ đóng sau khi đủ chứng cứ hoàn tất hoặc bàn giao độc lập đúng điều kiện |
| Mỗi lần phát hiện tạo một vụ việc mới, kể cả đảo thứ tự hai mã | Thổi phồng tồn đọng, hai người có thể ký hai kết luận khác nhau cho cùng quan hệ | Nhận diện cặp trong cùng phạm vi không phụ thuộc thứ tự; bổ sung nguồn/thời điểm vào vụ việc mở, giữ lịch sử |
| Coi A–B cùng người và B–C nghi trùng là đủ để gộp cả ba | Suy diễn quan hệ chưa được xác minh; hồ sơ C có thể là người khác | Lưu kết luận theo quan hệ đã kiểm tra; không đưa C vào yêu cầu thực thi khi chưa đủ căn cứ và phê duyệt |
| Cho XM-01 đọc kết quả rồi sửa trực tiếp để “xác minh cho nhanh” | Vượt quyền, lộ dữ liệu và mất phiên bản kết quả; định danh không thay thế thẩm quyền kết quả | XM-01 chỉ gửi mã liên kết cần xem xét; đơn vị được phép kiểm tra và điều chỉnh có phê duyệt, lý do, phiên bản cùng dấu vết |
| Sau gộp tự hủy lịch hoặc chuyển khoản bảo hiểm chờ thành đã trả | Nhầm định danh với lịch hẹn/nghĩa vụ tiền; có thể làm mất hẹn, thu trùng hoặc sai quyết toán | Bàn giao riêng từng mã lịch/giao dịch; giữ trạng thái tiền của từng bên và xử lý hủy/hoàn theo quy trình độc lập |

## Bài thực hành

Năm bài dưới đây **độc lập**, chỉ dùng mã và dữ liệu giả lập; không cộng dồn sang VX-01/VX-02/VX-03 hoặc sang bài khác. Áp dụng mô hình P1/P2/P3 và vai trò ở mục 4–6. Mỗi đầu ra phải thể hiện điều gì đã biết, điều gì còn chờ và ai chịu trách nhiệm.

### Bài 1 — Phân loại nghi vấn cơ bản

**Đầu vào:** HX-11 liên quan Q-11 và Q-12 cùng CS-MO-PHONG. Cả hai có tên giả lập “Người Mẫu A”, nhưng ngày sinh lần lượt 1992-03-01 và 1995-03-01; token khai báo TOK-MAU-A và TOK-MAU-B đều chưa được xác minh. Hai hồ sơ dùng chung LIEN-HE-MAU-GIA-DINH, không có hoạt động đang chờ. DP-01 có thể giao XM-01 và KL-01 trong phạm vi cơ sở.

**Đầu ra:** lập một dòng hàng đợi gồm ưu tiên, trạng thái công việc, kết luận tạm ghi nhận, người xử lý/người kết luận và hai dữ kiện cần xác minh. Nêu một hành động bị cấm tại thời điểm này.

### Bài 2 — Tín hiệu lặp và quan hệ ba hồ sơ

**Đầu vào:** HX-12 đang mở từ T0 cho Q-21/Q-22 tại CS-MO-PHONG, P3, XM-01 đã nhận việc, KL-01 là người kết luận. T0 + 30 phút nhận tín hiệu nguồn NG-02 cho Q-22/Q-21. T0 + 40 phút biết Q-22 có lịch hẹn trong ngày làm việc kế tiếp. T0 + 45 phút có tín hiệu mới Q-22/Q-23 do trùng tên; chưa có kết luận hay bằng chứng mới về Q-23.

**Đầu ra:** viết ba dòng xử lý tương ứng ba sự kiện: tạo mới hay cập nhật, ưu tiên, thông tin phải giữ lại. Nêu phạm vi quan hệ được phép kết luận/thực thi, không tự suy ra cả nhóm cùng người.

### Bài 3 — Bàn giao P1 khi chưa đủ cơ sở

**Đầu vào:** HX-13 được phát hiện T0 vì có lượt đang mở và phản ánh gắn nhầm; chưa giải quyết được mâu thuẫn. XM-01 nhận việc tại T0 + 10 phút. Đến T0 + 40 phút, XM-01 hết ca; DP-01 gửi yêu cầu chuyển cho XM-02 nhưng XM-02 chỉ xác nhận nhận tại T0 + 50 phút. Hạn rà soát tiến độ được đặt tại T0 + 60 phút. KL-01 vẫn trực và có quyền kết luận.

**Đầu ra:** viết hai dòng nhật ký tại phút 40 và 50, nêu người theo dõi trong khoảng chờ, cách xử lý ở phút 60 nếu chưa có bằng chứng và vì sao không thể kết luận “khác người” để hết quá hạn. Không giả định đã có bằng chứng cùng người.

### Bài 4 — Bàn giao tiền và kết quả, không tự sửa

**Đầu vào:** HX-14 đã được KL-01 kết luận cùng người đúng quy trình. Dịch vụ DV-MAU-14 tổng 600.000 đồng, người bệnh chịu và đã nộp 200.000 đồng; 400.000 đồng đề nghị bảo hiểm vẫn chờ đối chiếu. Có yêu cầu hủy dịch vụ nhưng chưa được duyệt, và phản ánh kết quả KQ-MAU-14 v1 đã phát hành có thể gắn nhầm; phản ánh chưa được xác minh. XM-01 không có quyền xem nội dung kết quả. VP-01, BH-01 và đơn vị quản lý kết quả có thể nhận yêu cầu theo thẩm quyền.

**Đầu ra:** lập bảng bốn phần việc: định danh, hủy/hoàn tiền, bảo hiểm, kiểm tra liên kết kết quả. Mỗi phần ghi người nhận, trạng thái cần giữ và điều kiện chuyển tiếp. Ghi rõ số tiền đang ở trạng thái nào; không tự tính thành khoản phải hoàn hoặc đã được bảo hiểm trả.

### Bài 5 — Thiết kế tiêu chí chấp nhận tổng hợp

**Đầu vào:** HX-15 có kết luận cùng người v4 cho Q-51/Q-52, được KL-01 ký; TH-01 chưa nhận yêu cầu. Có hai lịch LH-MAU-A/LH-MAU-B cho cùng đơn vị và khung D+1, 09:00–09:30. Cơ sở chưa xác nhận lịch nào cần giữ. Nhân viên đặt lịch DL-01 có quyền xử lý lịch, không có quyền gộp định danh. Một phiên khác vẫn mở HX-15 v3; ngay trước thực thi xuất hiện thay đổi trọng yếu ở dữ kiện định danh. Đây là tình huống mô phỏng, không yêu cầu chọn lịch hay quyết định cùng người lại.

**Đầu ra:** viết ít nhất năm tiêu chí Given–When–Then phủ: chưa có bên nhận; đặt trùng lịch; thao tác sai quyền; ghi đè từ phiên bản cũ; dữ kiện đổi trước thực thi. Mỗi tiêu chí phải nêu trạng thái/dữ liệu không được thay tự động và dấu vết hoặc đầu mối tiếp theo.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1:** HX-11 có thể đặt P3; sau khi giao thì “đã phân công”, chỉ sang “đang xác minh” khi XM-01 bắt đầu theo quy trình. Kết luận ghi “chưa đủ cơ sở”; XM-01 xử lý, KL-01 kết luận, DP-01 theo dõi nhận việc. Cần xác minh nguồn token và ngày sinh của từng hồ sơ qua kênh được phép. Không được gộp hoặc chặn cảnh báo vĩnh viễn: khác dữ kiện chưa xác minh không đủ kết luận khác người, còn số liên hệ gia đình không chứng minh cùng người.

**Bài 2:** (1) Phút 30: cập nhật HX-12 với NG-02 và thời điểm, không tạo thêm vụ việc chỉ vì thứ tự mã đảo; giữ T0, người nhận và chứng cứ cũ. (2) Phút 40: DP-01 nâng lên P2, lưu lý do lịch sắp tới, đặt hạn phù hợp trước mốc hẹn; không xóa thời gian đã chờ hay biến hạn nhận P2 thành cam kết đã có kết luận. (3) Phút 45: tạo quan hệ nghi vấn riêng Q-22/Q-23 hoặc thêm quan hệ vào nhóm quản lý có kết luận riêng; đánh giá tác động riêng cho quan hệ mới. Chưa có bằng chứng để gộp bất kỳ cặp nào; quan hệ thứ ba không được kế thừa kết luận của cặp khác.

**Bài 3:** Phút 40: ghi DP-01 yêu cầu chuyển XM-01 → XM-02 do đổi ca, “chờ xác nhận nhận”; giữ P1, T0, KL-01, phần bằng chứng đang thiếu và mốc 60. DP-01 chịu trách nhiệm điều phối trong khoảng trống, bố trí người trực có quyền nếu XM-01 không còn khả năng theo dõi; không chỉ để tên người đã hết ca rồi bỏ việc. Phút 50: ghi XM-02 xác nhận nhận, chuyển người xử lý hiện tại, giữ lịch sử hai mốc. Phút 60: XM-02 báo tiến độ và việc còn thiếu; DP-01 chuyển cấp theo tuyến P1 đã duyệt nếu chưa tiến triển. Giữ “chưa đủ cơ sở” vì hạn xử lý không tạo ra bằng chứng định danh; không tự hạ ưu tiên, khóa toàn bộ hồ sơ hoặc kết luận khác người.

**Bài 4:**

| Phần việc | Người nhận và trạng thái cần giữ | Điều kiện chuyển tiếp/lý do |
|---|---|---|
| Định danh | TH-01 nhận phiếu đã duyệt; còn theo dõi thực thi, không coi chữ ký là đã gộp | Kiểm tra quyền, phiên bản và liên kết trước thao tác; kết luận định danh không giải quyết phản ánh kết quả |
| Hủy/hoàn tiền | VP-01 nhận yêu cầu hủy và chứng từ; 200.000 đồng vẫn là đã thu của người bệnh, hủy còn chờ duyệt | Chỉ xử lý hoàn/điều chỉnh khi có quyết định và đối chiếu theo quy trình; chưa đủ dữ kiện để ghi số phải hoàn hoặc xóa chứng từ |
| Bảo hiểm | BH-01 nhận mã dịch vụ/yêu cầu liên quan; 400.000 đồng vẫn chờ đối chiếu | Có phản hồi đúng thẩm quyền mới đổi trạng thái, không đổi thành đã trả hay tự chuyển thành nợ người bệnh |
| Kiểm tra liên kết kết quả | Đơn vị quản lý kết quả nhận mã KQ-MAU-14 và phản ánh; v1 cùng lịch sử được giữ, XM-01 không xem nội dung | Xác minh phản ánh trước; nếu cần điều chỉnh thì người có thẩm quyền phê duyệt, ghi lý do, phiên bản và bên cần nhận thông tin |

Bốn hàng tách trách nhiệm để vụ việc định danh không trở thành lối tắt làm thay thủ tục tài chính hoặc sửa kết quả. Mọi yêu cầu cần mã tham chiếu, người nhận và trạng thái phản hồi; không gửi toàn bộ hồ sơ cho tất cả các bên.

**Bài 5:** Có thể dùng năm tiêu chí sau; tên trạng thái có thể khác nếu vẫn giữ đúng ranh giới:

1. **Given** v4 đã ký, TH-01 chưa nhận; **When** điều phối xem/định đóng; **Then** vẫn “đã kết luận, chờ bàn giao”, không ghi đã gộp; lưu người theo dõi và nhắc bên nhận theo hạn.
2. **Given** hai lịch cùng khung giờ, chưa quyết định giữ; **When** bàn giao sau kết luận; **Then** không hủy hoặc tạo lịch tự động, gửi DL-01 cả hai mã và trạng thái, lưu yêu cầu/nhận phản hồi riêng.
3. **Given** DL-01 chỉ có quyền lịch hẹn; **When** thử gộp định danh; **Then** từ chối, không đổi hồ sơ hoặc trạng thái gộp, lưu sự kiện theo chính sách và hướng về TH-01 theo phiếu được duyệt.
4. **Given** một phiên đang ở v3 còn bản lưu là v4; **When** gửi kết luận hoặc cập nhật; **Then** không ghi đè v4, yêu cầu tải lại/xem sai khác trước gửi lại, lưu xung đột và giữ người ký v4.
5. **Given** dữ kiện định danh đổi trọng yếu trước thực thi; **When** TH-01 kiểm tra điều kiện; **Then** dừng yêu cầu cũ, lưu sai khác và trả XM-01/KL-01 rà soát; chưa thay ánh xạ, lịch hay kết luận v4 bằng suy đoán.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không nên dùng mã người bệnh làm mã vụ việc nghi trùng?
2. “Chưa đủ cơ sở” khác “khác người” ở bằng chứng và việc tiếp theo như thế nào?
3. Hai hồ sơ cùng một người có bắt buộc hai lượt khám của họ phải hợp thành một lượt không? Vì sao?
4. Ai chịu trách nhiệm khi đã yêu cầu bổ sung nhưng bên cung cấp chưa phản hồi? Trạng thái chờ ảnh hưởng gì đến các đồng hồ?
5. Vì sao quyền xem danh sách hàng đợi không tự bao gồm quyền tải bằng chứng hoặc xem kết quả?
6. Nếu một vụ việc đã đóng nhận được chứng cứ phản đối, cần giữ lại gì và đổi điều gì trước khi xem xét lại?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một người bệnh/hồ sơ có thể liên quan nhiều cặp nghi vấn và một vụ việc có ít nhất hai hồ sơ. Mã vụ việc riêng giúp lưu quan hệ, nguồn phát hiện, trạng thái và trách nhiệm mà không đánh đồng với định danh của một người.
2. “Chưa đủ cơ sở” là thiếu bằng chứng hoặc còn mâu thuẫn, nên giữ định danh và có kế hoạch bổ sung/xem lại. “Khác người” phải có căn cứ xác minh đủ tin cậy, cho phép giữ riêng và xử lý cảnh báo lặp theo phạm vi được duyệt; hết hạn không làm hai kết luận này tương đương.
3. Không. Hồ sơ người bệnh là đối tượng định danh, còn lượt khám là một lần tiếp nhận nghiệp vụ có thời điểm và trạng thái riêng. Hai lượt hợp lệ vẫn phải giữ riêng cùng các chỉ định/kết quả/chứng từ đúng liên kết.
4. Người xử lý hiện tại vẫn theo dõi, điều phối chịu trách nhiệm chuyển cấp và bố trí thay thế theo quy trình. Tuổi việc từ phát hiện vẫn được ghi nhận; đồng hồ cam kết chỉ tạm dừng theo lý do được phê duyệt, có hạn xem lại, không phải cứ chuyển “chờ” là ngừng mọi đồng hồ.
5. Danh sách chỉ cần dữ kiện tối thiểu để phân công, còn bằng chứng và kết quả có nội dung nhạy cảm cùng mục đích sử dụng khác. Phải kiểm tra quyền theo vụ việc và hành động; nếu ngoài quyền thì nhờ bên được phép xác nhận phần cần thiết, không mở rộng đọc toàn bộ hồ sơ.
6. Giữ kết luận cũ, chứng cứ, người ký, các tác vụ đã làm và trạng thái giao dịch để truy nguyên. Mở lại có lý do và phiên bản, phân công người xử lý/người kết luận, thông báo bên đang dựa vào kết luận cũ; nếu đã gộp thì chuyển xử lý nghi gộp nhầm thay vì xóa lịch sử hoặc gộp lại.

</details>

## Checklist nghiệm thu

- [ ] Mỗi vụ việc có mã riêng, đúng phạm vi cơ sở và các quan hệ hồ sơ được nêu rõ; tín hiệu lặp không tạo việc độc lập trùng nhau.
- [ ] Tách được tín hiệu, bằng chứng, kết luận và trạng thái thực thi; không có đường tự gộp chỉ bằng điểm giống.
- [ ] Có người xử lý, người kết luận đúng thẩm quyền, điều phối, người thay thế và xác nhận nhận việc khi giao/đổi ca.
- [ ] P1/P2/P3 dựa trên tác động hiện tại; tách hạn nhận, hạn kết luận và hạn thực thi, có kiểm thử chờ/quá hạn và tuyến ngoài giờ.
- [ ] Mâu thuẫn quan trọng chưa giải quyết dẫn tới “chưa đủ cơ sở”, có người theo dõi và hạn xem lại, không tự chuyển “khác người”.
- [ ] Kiểm thử vai trò ngoài quyền bị từ chối khi ký kết luận, gộp, xem kết quả hoặc tải bằng chứng; dữ liệu không lộ qua danh sách/thông báo.
- [ ] Kiểm thử cả đổi phiên bản trước thực thi và hai người cập nhật đồng thời; không ghi đè âm thầm, có yêu cầu rà soát lại.
- [ ] Hai lịch có khả năng đặt trùng được giao cho đầu mối lịch hẹn, không tự hủy; lượt khám, chỉ định và kết quả giữ đúng loại đối tượng/liên kết.
- [ ] Hủy dịch vụ đã thu tiền đi qua yêu cầu độc lập; đối chiếu riêng phần người bệnh đã trả, khoản chờ bảo hiểm và chứng từ hoàn/điều chỉnh nếu phát sinh.
- [ ] Phản ánh gắn nhầm kết quả được giao đúng đơn vị; mọi điều chỉnh được duyệt có lý do, người làm, phiên bản và lịch sử, không xóa bản cũ.
- [ ] Không đóng hoàn tất khi bên thực thi chưa nhận; có xác nhận đối chiếu sau thao tác hoặc bàn giao độc lập đủ người nhận/cơ chế theo dõi.
- [ ] Mở lại/điều chỉnh kết luận giữ lịch sử và thông báo các bên phụ thuộc; dữ liệu kiểm thử hoàn toàn giả lập, không lấy hồ sơ thật rồi chỉ đổi tên.

## Ghi nhớ

**Điểm chốt:** thuật toán tạo nghi vấn; người có thẩm quyền kết luận; người thực thi chỉ thao tác theo yêu cầu được duyệt. Một vụ việc chỉ được quản lý trọn vẹn khi có bằng chứng, trách nhiệm cụ thể, quyền truy cập phù hợp và dấu vết nối từ phát hiện đến các phần việc sau kết luận.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu nguyên tắc an toàn định danh, liên kết và lưu vết. Chúng không quy định thay cơ sở ở Việt Nam ai được ký kết luận, thời hạn P1/P2/P3 hay quyền lợi bảo hiểm. Các vai trò, tiêu chí và ca kiểm thử trong bài là mô hình nghiệp vụ minh họa; không phải tuyên bố hệ thống đã tuân thủ một chuẩn kỹ thuật.

1. [ASTP/ONC — 2025 SAFER Guide: Patient Identification](https://healthit.gov/resources/2025-safer-guide-patient-identification/)
   - Tra cứu hướng dẫn tự đánh giá an toàn định danh người bệnh, phòng ngừa và phát hiện hồ sơ trùng/lẫn người; dùng để rà soát rủi ro tại tiếp nhận và quản lý hồ sơ.
2. [IHE — Patient Master Identity Registry (PMIR), Volume 1, phiên bản 1.6.0](https://profiles.ihe.net/ITI/PMIR/volume-1.html)
   - Tra cứu mục 1:49.1.1 về các chủ thể theo chính sách miền định danh, mục 1:49.4.2.4 về gộp và truyền thay đổi tới hệ thống nhận, cùng giới hạn phạm vi xử lý tham chiếu dữ liệu khác.
3. [HL7 FHIR R5 — CodeSystem LinkType](https://hl7.org/fhir/R5/codesystem-link-type.html)
   - Tra cứu ý nghĩa `replaced-by`, `replaces`, `refer`, `seealso` để phân biệt các loại liên kết; mã liên kết không phải thuật toán phát hiện nghi trùng hoặc phê duyệt gộp.
4. [HL7 FHIR R5 — AuditEvent](https://hl7.org/fhir/R5/auditevent.html)
   - Tra cứu phạm vi nhật ký vận hành, an ninh/quyền riêng tư và các thông tin ai, việc gì, ở đâu, khi nào, vì sao; tham chiếu cho yêu cầu lưu vết và hạn chế sửa/xóa nhật ký.
