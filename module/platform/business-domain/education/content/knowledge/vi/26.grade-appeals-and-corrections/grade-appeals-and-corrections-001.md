# Điều kiện tiếp nhận yêu cầu phúc khảo

> **Trọng tâm bài học:** kiểm chứng một yêu cầu phúc khảo có đủ điều kiện vào quy trình hay không bằng đúng người, lần đăng ký, lần thi và phiên bản kết quả. **Nguyên tắc cốt lõi:** quyết định tiếp nhận phải truy vết được chính sách của cơ sở đào tạo, không tự sửa điểm hoặc cấp quyền đăng ký học phần chỉ vì hồ sơ đã được nhận.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký, lần thi và lần công bố để xác định đúng đối tượng yêu cầu.
- Chọn và lưu căn cứ chương trình theo khóa tách biệt với phiên bản chính sách phúc khảo áp dụng.
- Kiểm chứng quyền nộp, phạm vi kết quả, cửa sổ thời gian, hồ sơ và trùng lặp bằng dữ kiện cụ thể.
- Lập quyết định tiếp nhận, chờ bổ sung, chờ xác minh, chờ ngoại lệ hoặc chuyển tuyến kèm lý do và bằng chứng.
- Thiết kế kiểm thử biên thời gian, gửi đồng thời và ảnh hưởng sang đăng ký học phần mà không tự tạo quyền học vụ.

## 1. Mục tiêu và ranh giới nghiệp vụ

Trong quản lý đào tạo, **tiếp nhận yêu cầu phúc khảo** là bước xác định một hồ sơ có đủ điều kiện để được đưa vào quy trình xem xét lại kết quả đánh giá hay không. Kết quả của bước này là quyết định về hồ sơ, chưa phải quyết định sửa điểm.

Người phân tích nghiệp vụ cần làm rõ:

- Ai có quyền yêu cầu và yêu cầu thay cho ai?
- Yêu cầu nhắm đến kết quả nào, thuộc lần đăng ký và lần thi nào?
- Loại kết quả đó có thuộc phạm vi phúc khảo của cơ sở đào tạo không?
- Thời hạn được tính từ mốc công bố nào, theo phiên bản chính sách nào?
- Khi thiếu thông tin, quá hạn hoặc có hồ sơ trùng, hệ thống phải xử lý ra sao?
- Cần lưu bằng chứng gì để giải thích được việc tiếp nhận hoặc không tiếp nhận?

Bài học thuộc phạm vi phân tích nghiệp vụ giáo dục và đào tạo của **BUSINESS_DOMAIN_EDUCATION**, tập trung vào điểm giao giữa tổ chức thi, quản lý điểm và học vụ. Không trình bày lại các kỹ thuật BA cơ bản và không đi sâu vào tổ chức chấm lại, phê duyệt sửa điểm hay phát hành bảng điểm mới.

> Không có một bộ điều kiện phúc khảo dùng chung cho mọi trường. Các thời hạn, loại bài được phúc khảo, khoản phí, quyền đại diện và ngoại lệ trong bài chỉ là mô hình phân tích. Khi triển khai phải gắn từng quy tắc với cơ sở đào tạo, văn bản có thẩm quyền và phiên bản chính sách cụ thể.

## 2. Phân biệt đúng đối tượng trước khi xét điều kiện

Một yêu cầu ghi “phúc khảo môn Cơ sở dữ liệu” chưa xác định đủ đối tượng nghiệp vụ. Cùng một sinh viên có thể học lại học phần, học tại lớp khác hoặc có nhiều lần thi.

| Khái niệm | Ý nghĩa trong tiếp nhận phúc khảo | Nhầm lẫn cần tránh |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, có mã và phiên bản nội dung | Chỉ dùng mã học phần để tìm bài thi |
| Lớp học phần | Đợt tổ chức giảng dạy học phần cho một nhóm người học | Cho rằng mọi lớp của cùng học phần có cùng đợt công bố điểm |
| Kỳ học | Khoảng thời gian học vụ của lần mở lớp | Dùng kỳ học hiện tại thay cho kỳ có kết quả bị yêu cầu xem lại |
| Lần đăng ký | Việc một sinh viên đăng ký một lớp học phần trong một kỳ, kể cả lần học lại | Gộp điểm của lần học trước với lần học lại |
| Lần thi | Một lần tham gia đánh giá cụ thể, ví dụ thi chính hoặc thi bổ sung theo quy định | Gọi lần học lại là lần thi thứ hai |
| Thành phần đánh giá | Điểm bài thi hoặc hạng mục được yêu cầu xem lại | Gửi yêu cầu chung cho điểm tổng kết khi chính sách chỉ cho phúc khảo bài thi cuối kỳ |
| Lần công bố kết quả | Sự kiện đưa một phiên bản kết quả ra kênh chính thức | Dùng ngày giảng viên nhập điểm nháp để bắt đầu tính hạn |

Một khóa nhận diện có thể gồm:

```text
Cơ sở đào tạo
+ Sinh viên
+ Lần đăng ký
+ Thành phần đánh giá
+ Lần thi, nếu thành phần đó có tổ chức thi
+ Bản ghi kết quả và lần công bố được yêu cầu xem lại
```

Đây là gợi ý nhận diện nghiệp vụ, không bắt buộc là khóa vật lý của cơ sở dữ liệu. Hệ thống vẫn cần kiểm tra quan hệ giữa các mã; mã lần thi tồn tại không có nghĩa lần thi đó thuộc lần đăng ký của người nộp.

### Ví dụ: học lại không làm mất dấu kết quả cũ

Sinh viên SV24018 có:

- Học phần CSDL101, chương trình áp dụng cho khóa K2024 là CT-CNTT-K2024-v2.
- Lần đăng ký DK-01 tại lớp CSDL101-01, kỳ HK2-2025.
- Lần đăng ký học lại DK-02 tại lớp CSDL101-03, kỳ HK1-2026.
- Trong DK-02 có lần thi chính TH-02A và lần thi bổ sung TH-02B, nếu đủ điều kiện theo chính sách thi.

Yêu cầu đối với TH-02A phải gắn với DK-02. Việc sinh viên từng thi tại DK-01 không giúp suy ra “lần thi thứ hai” của DK-02.

Phúc khảo kết quả cũ có còn được tiếp nhận hay không phải được xét theo thời hạn và chính sách tương ứng. Việc có lần học lại mới không tự mở lại thời hạn của lần cũ.

## 3. Bộ căn cứ phải chốt cho từng hồ sơ

### 3.1. Tách chương trình đào tạo khỏi chính sách phúc khảo

Có ít nhất hai nhóm căn cứ khác nhau:

1. **Chương trình áp dụng cho khóa/người học:** xác định học phần, cấu trúc đánh giá liên quan và ngữ cảnh kết quả. Nếu có chuyển ngành, học lại hoặc thay thế học phần, phải xác định quyết định áp dụng phù hợp.
2. **Chính sách phúc khảo áp dụng cho kết quả:** xác định phạm vi được yêu cầu, quyền nộp, thời hạn, hồ sơ, phí nếu có và thẩm quyền ngoại lệ.

Không lấy phiên bản chương trình mới nhất cho tất cả sinh viên. Cũng không suy ra chính sách phúc khảo chỉ từ năm nhập học. Cơ sở đào tạo phải quy định tiêu chí chọn chính sách: chẳng hạn theo đợt thi, ngày công bố kết quả hoặc điều khoản chuyển tiếp.

Ví dụ, sinh viên khóa K2024 có thể học theo CT-CNTT-K2024-v2 nhưng yêu cầu đối với một đợt công bố năm 2026 được xét theo chính sách phúc khảo có hiệu lực cho đợt đó. Hai mã phiên bản cần được lưu riêng.

### 3.2. Hồ sơ căn cứ tối thiểu

| Căn cứ | Nội dung cần xác định |
|---|---|
| Đơn vị quản lý | Cơ sở đào tạo, đơn vị/phân hiệu nếu có khác biệt chính sách |
| Chính sách | Mã văn bản hoặc mã cấu hình đã được phê duyệt, phiên bản, hiệu lực và phạm vi áp dụng |
| Chương trình | Khóa, ngành, chương trình áp dụng cho người học và học phần liên quan |
| Kết quả | Lần đăng ký, thành phần, lần thi, phiên bản kết quả |
| Công bố | Kênh chính thức, mã sự kiện, thời điểm có hiệu lực, cửa sổ tiếp nhận |
| Ngoại lệ | Người có thẩm quyền, phạm vi cho phép, bằng chứng phê duyệt và thời hạn |
| Quyết định tiếp nhận | Thời điểm xét, quy tắc đã sử dụng, kết luận và lý do |

Lưu cả căn cứ tại lúc xét và liên kết đến văn bản nguồn. Nếu chính sách thay đổi sau đó, hồ sơ phải giải thích được vì sao quyết định trước đây được đưa ra.

## 4. Các nhóm điều kiện tiếp nhận

### 4.1. Chủ thể yêu cầu hợp lệ

Cần xác minh người nộp có quyền yêu cầu đối với kết quả được chọn:

- Sinh viên yêu cầu cho chính kết quả của mình.
- Người đại diện chỉ được nộp nếu chính sách cho phép, có bằng chứng đại diện đúng phạm vi và còn hiệu lực.
- Cán bộ hỗ trợ nhập hộ phải ghi rõ người yêu cầu thực tế, căn cứ và kênh tiếp nhận; không biến cán bộ thành chủ sở hữu kết quả.
- Tài khoản không có quyền đối với kết quả không được nhận thông tin chi tiết về kết quả đó.

Quyền truy cập cổng sinh viên và quyền phúc khảo là hai điều kiện khác nhau. Sinh viên bảo lưu hoặc đã thôi học có thể không đăng nhập được nhưng còn quyền nộp qua kênh được trường quy định. Ngược lại, đăng nhập thành công không cho phép yêu cầu thay người khác.

Không tự thêm các điều kiện như “không nợ học phí”, “đang học bình thường” hoặc “điểm dưới mức đạt”. Chỉ áp dụng nếu chính sách có quy định rõ, đúng thẩm quyền và thuộc phạm vi hồ sơ.

### 4.2. Có kết quả chính thức và đúng đích

Cần xác định:

- Có lần đăng ký hợp lệ, kể cả đăng ký học lại, gắn với sinh viên.
- Thành phần đánh giá và lần thi thuộc lần đăng ký đó.
- Kết quả đã được công bố theo kênh chính thức.
- Bản ghi kết quả chưa bị thay thế hoặc thu hồi theo cách khiến hồ sơ nhắm sai đối tượng.
- Chính sách cho phép xem xét loại kết quả và trạng thái đang có.

Điểm nháp, thông tin truyền miệng hoặc ảnh chụp một bảng điểm chưa xác thực không tự tạo ra mốc phúc khảo. Khi sinh viên báo “đã có điểm nhưng cổng chưa hiện”, cần xác minh sự kiện công bố, không mặc nhiên coi ảnh chụp là thông báo chính thức.

Nếu điểm vừa được công bố lại, phải phân biệt:

- Chỉnh lỗi hiển thị nhưng không tạo đợt công bố mới.
- Công bố kết quả điều chỉnh theo quyết định chính thức.
- Thu hồi công bố cũ và mở một cửa sổ tiếp nhận mới.

Chỉ trường hợp có căn cứ tương ứng mới thay đổi thời hạn. Thao tác sửa một ô điểm không tự làm mọi hồ sơ được tính lại hạn.

### 4.3. Loại yêu cầu thuộc phạm vi phúc khảo

Không phải mọi bất đồng về kết quả đều đi cùng một tuyến xử lý.

| Nội dung người học phản ánh | Định tuyến cần xem xét |
|---|---|
| Muốn xem xét lại việc chấm bài thuộc diện được phúc khảo | Quy trình phúc khảo |
| Bảng điểm hiển thị khác biên bản đã được phê duyệt | Quy trình xác minh/sửa sai sót điểm |
| Chưa có điểm dù đã dự thi | Xác minh kết quả còn thiếu, sau đó xét phúc khảo nếu phù hợp |
| Không được dự thi do điều kiện chuyên cần | Quy trình học vụ/khiếu nại quyết định điều kiện dự thi |
| Không đồng ý kết quả công nhận tín chỉ từ trường khác | Quy trình xem xét công nhận tín chỉ |
| Phản ánh tổ chức thi hoặc hành vi trong phòng thi | Tuyến phản ánh/khiếu nại tương ứng |

Tên gọi người học chọn trên biểu mẫu không quyết định bản chất nghiệp vụ. Đơn “phúc khảo” về nhập sai điểm có thể cần chuyển tuyến mà không bắt người học nộp lại toàn bộ.

Nếu chuyển tuyến, phải ghi nhận nơi nhận, thời điểm, trách nhiệm phản hồi và cách xử lý thời hạn. Việc chuyển tuyến có giữ mốc nộp ban đầu hay không cần có quy định, không tự suy diễn.

### 4.4. Nộp trong cửa sổ tiếp nhận

Mô hình thời gian nên xác định được:

```text
Mốc bắt đầu = mốc được quy định trong thông báo/chính sách
Mốc kết thúc = thời hạn được xác định theo chính sách áp dụng
Thời điểm nộp = dấu thời gian của kênh tiếp nhận có thẩm quyền

Hồ sơ trong hạn khi thời điểm nộp nằm trong cửa sổ tiếp nhận
theo đúng quy ước bao gồm hoặc không bao gồm các mốc biên.
```

Các câu hỏi bắt buộc phải chốt:

- Tính ngày lịch hay ngày làm việc? Theo lịch nghỉ nào?
- Bắt đầu từ ngày công bố, ngày kế tiếp hay giờ cụ thể trong thông báo?
- Múi giờ nào được dùng?
- Mốc cuối là hết ngày hay giờ đóng cổng?
- “Lưu nháp”, “gửi yêu cầu” hay “xác nhận đã nhận” mới tạo mốc nộp?
- Nếu nộp trực tiếp hoặc qua email được phép, dấu thời gian nào có giá trị?
- Thông tin thiếu được bổ sung sau hạn có giữ mốc ban đầu không?
- Sự cố kênh nộp được chứng minh và gia hạn bằng cách nào?

Dùng dấu thời gian phía máy chủ hoặc dấu tiếp nhận có thẩm quyền; không dùng giờ trên thiết bị người nộp. Khi cổng xử lý chậm, không để thời điểm cán bộ mở hồ sơ thay thế thời điểm hệ thống đã nhận.

**Quá hạn** và **chưa mở cửa sổ** là hai kết quả khác nhau. Hồ sơ quá hạn cũng cần được phân biệt với hồ sơ có đề nghị ngoại lệ đang chờ người có thẩm quyền quyết định.

### 4.5. Đủ thông tin và chứng từ bắt buộc

Thông tin thường cần có:

- Danh tính người yêu cầu và cách liên hệ.
- Định danh kết quả cần phúc khảo.
- Nội dung đề nghị hoặc phạm vi xem lại theo biểu mẫu.
- Chứng từ đại diện, khoản phí hoặc tài liệu khác nếu chính sách yêu cầu.
- Xác nhận của người nộp đối với nội dung cần cam kết.

Không yêu cầu người học tự cung cấp lại dữ liệu mà hệ thống đã có và xác thực được, trừ khi có lý do nghiệp vụ rõ ràng.

Không bắt sinh viên phải chứng minh “chắc chắn chấm sai” nếu chính sách chỉ yêu cầu một đề nghị xem xét lại. Năng lực tự phân tích đáp án của sinh viên không phải thước đo điều kiện tiếp nhận.

Phân biệt:

- **Thiếu có thể bổ sung:** chuyển trạng thái chờ bổ sung, ghi rõ thiếu gì, hạn bổ sung và cách bảo toàn mốc nộp.
- **Không thuộc phạm vi:** giải thích căn cứ và chuyển tuyến nếu có tuyến phù hợp.
- **Không đủ điều kiện:** thông báo điều kiện không đạt và quyền đề nghị xem lại quyết định tiếp nhận, nếu có.
- **Chưa xác minh được:** chờ xác minh; không gán ngay thành “không hợp lệ”.

### 4.6. Phí và nghĩa vụ tài chính chỉ khi chính sách quy định

Nếu có phí phúc khảo, cần làm rõ thời điểm phát sinh và tác động của nó:

- Phải thanh toán trước khi nộp, trước khi tiếp nhận chính thức hay trước khi chấm lại?
- Chấp nhận phương thức nào và bằng chứng xác nhận nào?
- Có miễn, hoãn hoặc xử lý thanh toán đang đối soát không?
- Nếu đã nộp trong hạn nhưng giao dịch đối soát sau hạn thì xử lý thế nào?
- Có chính sách hoàn phí theo kết quả hay không?

Ảnh chụp giao dịch chưa chắc là thanh toán đã xác nhận. Ngược lại, cổng chưa hiển thị thanh toán cũng chưa đủ căn cứ kết luận người học không thanh toán.

Không lấy khoản nợ học phí chung làm lý do chặn phúc khảo nếu chính sách phúc khảo không quy định điều kiện đó. Bài này chỉ xét điều kiện hồ sơ; nghiệp vụ thu và hoàn phí cần liên kết đến quy trình tài chính riêng.

### 4.7. Không tạo hồ sơ xử lý trùng

Cần xác định “cùng đối tượng phúc khảo” theo sinh viên, lần đăng ký, thành phần, lần thi và kết quả liên quan, không chỉ theo mã học phần.

Các tình huống khác nhau:

1. Người học bấm gửi nhiều lần do cổng chậm: trả lại hồ sơ đã nhận, không tạo nhiều vụ việc.
2. Hai yêu cầu đồng thời qua cổng và quầy: đối soát để hợp nhất hoặc liên kết theo quy định.
3. Yêu cầu cho hai lần thi khác nhau: không tự coi là trùng.
4. Yêu cầu mới sau khi hồ sơ cũ đã kết thúc: xét quyền phúc khảo tiếp hoặc cơ chế xem xét tiếp theo của trường.
5. Kết quả đã thay đổi chính thức: xác minh quyền yêu cầu đối với phiên bản mới, không tự đóng hồ sơ cũ như trùng lặp.

Một mã chống gửi lặp bảo vệ thao tác kỹ thuật; quy tắc phát hiện trùng đối tượng bảo vệ nghiệp vụ. Cần cả hai nếu hệ thống nhận đồng thời nhiều kênh.

### 4.8. Trạng thái đặc biệt và ngoại lệ

Bài thi đang xác minh vi phạm, mất bài, thiếu biên bản hoặc kết quả tạm giữ có thể cần tuyến xử lý riêng. Không suy ra mọi tình huống đều bị từ chối phúc khảo.

Phải làm rõ cho từng chính sách:

- Có tiếp nhận để giữ mốc hay chỉ ghi nhận đề nghị?
- Hồ sơ được chờ xác minh hay chuyển tuyến?
- Ai có quyền quyết định và thời hạn phản hồi?
- Sau khi gỡ tạm giữ, có mở cửa sổ mới không?
- Người học được thông báo phần thông tin nào?

Ngoại lệ cần có bằng chứng và thẩm quyền, chẳng hạn quyết định gia hạn do sự cố đã xác nhận. Cán bộ tiếp nhận không tự đổi đồng hồ hệ thống hoặc sửa ngày nộp để làm hồ sơ “trong hạn”.

## 5. Mô hình quyết định tiếp nhận

### 5.1. Các kết quả đầu ra nên phân biệt

| Kết quả nghiệp vụ | Ý nghĩa | Việc cần ghi nhận |
|---|---|---|
| Đã nhận yêu cầu | Kênh nộp đã ghi nhận hồ sơ, chưa kết luận đủ điều kiện | Mã hồ sơ, thời điểm nhận và nội dung đã nộp |
| Chờ bổ sung | Thiếu điều kiện hồ sơ có thể khắc phục | Danh sách thiếu, hạn bổ sung, quy tắc giữ mốc |
| Chờ xác minh | Cần xác minh công bố, quyền đại diện, thanh toán hoặc trạng thái kết quả | Đơn vị xác minh và việc đang chờ |
| Chờ xét ngoại lệ | Không đạt điều kiện thông thường nhưng có căn cứ xin ngoại lệ | Nội dung đề nghị, người có thẩm quyền |
| Đã tiếp nhận hợp lệ | Đủ điều kiện đưa vào quy trình phúc khảo | Chính sách, căn cứ và người/hệ thống kết luận |
| Không tiếp nhận | Không đủ điều kiện theo quyết định cuối của bước tiếp nhận | Mã lý do và căn cứ cụ thể |
| Chuyển tuyến | Yêu cầu thuộc quy trình khác | Tuyến đích, người nhận và xử lý mốc nộp |
| Liên kết hồ sơ trùng | Đã có hồ sơ cùng đối tượng theo quy tắc | Mã hồ sơ được giữ làm đầu mối |

Tên trạng thái có thể khác theo thiết kế hệ thống. Điều quan trọng là không dùng duy nhất “đã gửi” để thay cho cả việc ghi nhận và việc chấp nhận.

Thông báo “Đã tiếp nhận hợp lệ” không được hứa tăng điểm hoặc đảm bảo kết quả thay đổi. Điểm sau phúc khảo có thể giữ nguyên hoặc thay đổi theo chính sách chấm và phê duyệt, không phải theo mong muốn người nộp.

### 5.2. Trình tự tham khảo

```mermaid
flowchart TD
    A["Ghi nhận lần gửi và thời điểm nhận"] --> B{"Đủ quyền với kết quả?"}
    B -->|Không| R["Không tiếp nhận, lưu và thông báo lý do phù hợp"]
    B -->|Có| C["Xác định lần đăng ký, lần thi và kết quả"]
    C --> D["Chọn chính sách và sự kiện công bố"]
    D --> E{"Kết luận kiểm tra điều kiện"}
    E -->|Đủ điều kiện| F["Tiếp nhận hợp lệ"]
    E -->|Thiếu được bổ sung| G["Chờ bổ sung và ghi hạn"]
    E -->|Chưa rõ căn cứ| H["Chờ xác minh"]
    E -->|Có đề nghị ngoại lệ| I["Chờ quyết định ngoại lệ"]
    E -->|Thuộc tuyến khác| J["Chuyển tuyến có đầu mối"]
    E -->|Đã có hồ sơ| K["Liên kết hồ sơ đầu mối"]
    E -->|Không đạt điều kiện| R
    F --> L["Thông báo và lưu căn cứ quyết định"]
    G --> L
    H --> L
    I --> L
    J --> L
    K --> L
    R --> L
```

Đây là trình tự nghiệp vụ, không phải yêu cầu mọi hệ thống phải kiểm tra tuần tự. Ví dụ, hệ thống nên phát hiện gửi lặp sớm để trả lại mã hồ sơ cũ, nhưng không tiết lộ mã hồ sơ cho người không có quyền.

Khi nhiều điều kiện không đạt, nên trả các lý do có thể công bố sau khi xác thực quyền. Tránh việc người học bổ sung nhiều vòng chỉ vì hệ thống báo từng lỗi độc lập.

## 6. Sản phẩm mẫu: tiếp nhận phúc khảo theo chính sách có phiên bản

### 6.1. Dữ kiện mô phỏng

Toàn bộ tên đơn vị, mã và quy tắc dưới đây là **giả định học tập**, không mô tả quy định thật.

**Cơ sở đào tạo:** Trường A, mã CSDT-A.

**Người học:** SV24018, ngành CNTT, khóa K2024, chương trình CT-CNTT-K2024-v2.

**Kết quả cần xem xét:**

| Thuộc tính | Giá trị |
|---|---|
| Học phần | CSDL101 |
| Lớp học phần | CSDL101-03 |
| Kỳ học | HK1-2026 |
| Lần đăng ký | DK-02, lần học lại |
| Lần thi | TH-02A, thi chính |
| Thành phần | Bài thi viết cuối kỳ |
| Phiên bản kết quả | KQ-02A-v1 |
| Điểm đã công bố | 5,0 |
| Sự kiện công bố | CB-101 |
| Thời điểm công bố | 01/10/2026 lúc 09:00, múi giờ Asia/Ho_Chi_Minh |

**Chính sách mô phỏng PK-A-2026-v1:**

1. Áp dụng cho các kết quả thuộc phạm vi đào tạo của Trường A có ngày công bố chính thức từ 01/09/2026 đến hết 31/12/2026. Hồ sơ giữ căn cứ phiên bản này khi xử lý, trừ quyết định chuyển tiếp có thẩm quyền.
2. Cho phép người học yêu cầu xem lại bài thi viết đã công bố, gồm cả bài đạt điểm qua môn. Điểm 5,0 không làm mất quyền yêu cầu.
3. Người học nộp cho chính mình hoặc người đại diện có xác nhận hợp lệ.
4. Cửa sổ tiếp nhận của CB-101 là **[01/10/2026 09:00, 08/10/2026 17:00)**, cùng múi giờ nêu trên. Ký hiệu này bao gồm mốc đầu, không bao gồm mốc cuối.
5. Thời điểm nộp là lúc kênh tiếp nhận được trường cho phép ghi nhận thành công. Lưu nháp không được tính.
6. Phải có người yêu cầu, đúng định danh kết quả và nội dung đề nghị. Không bắt buộc tải bản quét bài thi hoặc chứng minh sẵn lỗi chấm.
7. Không thu phí ở bước tiếp nhận trong tình huống này.
8. Với hồ sơ nộp trong hạn, trường cho bổ sung nội dung đề nghị còn thiếu đến trước 10/10/2026 17:00. Được giữ mốc ban đầu nếu danh tính và đối tượng đã xác định ngay từ lần gửi đầu. Sau mốc bổ sung mà vẫn thiếu thì không tiếp nhận.
9. Mỗi đối tượng chỉ có một hồ sơ phúc khảo thông thường đang xử lý. Gửi lặp được liên kết vào hồ sơ đầu mối. Sau quyết định phúc khảo cuối cùng, không mở lần phúc khảo thông thường thứ hai cho cùng đối tượng; đề nghị tiếp phải theo tuyến riêng được quy định.
10. Quá hạn không tự được chấp nhận. Ngoại lệ phải có quyết định của người có thẩm quyền. Chưa có quyết định thì chỉ ghi nhận trạng thái chờ xét ngoại lệ.
11. Nợ học phí hoặc trạng thái bảo lưu không phải điều kiện chặn theo phiên bản này.
12. Yêu cầu xem lại quyết định công nhận tín chỉ được chuyển sang quy trình công nhận tín chỉ, không xử lý như phúc khảo bài thi.

Các quy tắc này đủ để giải quyết bài tập phía dưới. Chúng không bổ sung quyền ngoại lệ ngoài thẩm quyền đã nêu.

### 6.2. Bảng quyết định cho các ca độc lập

Mỗi hàng là một ca độc lập. Ngoài dữ kiện trong hàng, giả định hồ sơ đầy đủ, quyền nộp hợp lệ và chưa có hồ sơ trước đó.

| Ca | Dữ kiện khác biệt | Kết luận ở bước tiếp nhận |
|---|---|---|
| A | Nộp thành công lúc 08/10/2026 16:59:59 cho KQ-02A-v1 | Tiếp nhận hợp lệ |
| B | Nộp lúc 08/10/2026 17:00:00, không có đề nghị ngoại lệ | Không tiếp nhận vì ngoài cửa sổ |
| C | Biểu mẫu chọn DK-01 nhưng mã lần thi là TH-02A của DK-02 | Chờ làm rõ đối tượng; chưa tiếp nhận hợp lệ |
| D | Đúng đối tượng, trong hạn, không có bản quét bài thi | Tiếp nhận hợp lệ; bản quét không phải điều kiện |
| E | Gửi lúc 07/10/2026 10:00, đúng người và đối tượng nhưng thiếu nội dung đề nghị | Chờ bổ sung, giữ mốc theo quy tắc 8 |
| F | Đã có hồ sơ hợp lệ cho cùng đối tượng, người học gửi lại do cổng chậm | Trả/liên kết hồ sơ đầu mối, không tạo vụ việc xử lý thứ hai |
| G | Nộp trong hạn nhưng yêu cầu thay một bạn học, không có quyền đại diện | Không tiếp nhận theo quyền hiện có; không tiết lộ kết quả của bạn học |
| H | Yêu cầu xem lại số tín chỉ được công nhận từ trường khác | Chuyển tuyến công nhận tín chỉ |
| I | Người học đang bảo lưu, nộp qua kênh được phép, đúng hạn và đủ hồ sơ | Tiếp nhận hợp lệ theo PK-A-2026-v1 |
| J | Nộp quá hạn kèm đề nghị ngoại lệ, chưa có quyết định | Chờ xét ngoại lệ, chưa tính là hồ sơ phúc khảo hợp lệ |

Ca C cần giữ nguyên dấu vết lần gửi ban đầu, nhưng **không tự giữ quyền trong hạn**: quy tắc 8 chỉ bảo toàn mốc khi đối tượng đã xác định từ đầu. Nếu hết hạn mới làm rõ được, phải xét theo chính sách hoặc ngoại lệ, không tự gán lại ngày nộp.

Ở ca E, nếu bổ sung đầy đủ lúc 09/10/2026 15:00 thì có thể chuyển sang tiếp nhận hợp lệ và giữ mốc 07/10. Nếu vẫn thiếu khi hết hạn bổ sung, phải kết thúc theo điều kiện không đạt, kèm lý do.

### 6.3. Những suy luận không được phép

- “Học lại nên mất quyền phúc khảo”: không có trong PK-A-2026-v1.
- “Điểm đã đạt nên không cần tiếp nhận”: trái phạm vi giả định cho bài thi viết đã công bố.
- “Chưa nộp học phí thì giữ hồ sơ”: tự thêm điều kiện tài chính không tồn tại.
- “Chương trình K2024 nên dùng mọi quy định năm 2024”: nhầm chương trình với chính sách tiếp nhận.
- “Gửi nháp trước hạn là được”: khác với mốc nộp được quy định.
- “Chọn đúng tên môn là đủ”: chưa xác định lần đăng ký, lần thi và phiên bản kết quả.
- “Có thông báo cổng chậm là tự động gia hạn”: cần căn cứ sự cố và quyết định có thẩm quyền.

### 6.4. Hồ sơ đầu-cuối và đầu ra hoàn chỉnh

Chọn nhánh E làm một hồ sơ hoàn chỉnh; các hàng còn lại trong bảng 6.2 vẫn là ca độc lập. Giả định kênh cổng sinh viên được Trường A cho phép tiếp nhận và mã hồ sơ sinh ra là **PK-2026-0042**.

| Mốc xử lý | Kiểm chứng và hành động | Đầu ra lưu trong hồ sơ |
|---|---|---|
| 07/10/2026 10:00 | Cổng nhận yêu cầu của SV24018; xác thực chủ thể, DK-02, TH-02A, bài thi viết, KQ-02A-v1 và CB-101 | Lần gửi G-01, thời điểm nhận gốc và bản nội dung đã gửi |
| Cùng lần tiếp nhận | Chọn CSDT-A, CT-CNTT-K2024-v2 và PK-A-2026-v1; đối chiếu quyền, phạm vi, thời hạn, phí và hồ sơ trùng | Trong cửa sổ, không thu phí, không có hồ sơ trước đó; thiếu nội dung đề nghị theo quy tắc 6 |
| Sau kiểm tra | Danh tính và đối tượng đã rõ từ lần gửi đầu nên áp dụng quy tắc 8 | Chờ bổ sung; thông báo bổ sung nội dung đề nghị trước 10/10/2026 17:00, Asia/Ho_Chi_Minh; giữ mốc nhận gốc |
| 09/10/2026 15:00 | Người học bổ sung: “Đề nghị xem lại việc chấm bài thi viết cuối kỳ TH-02A”; kiểm tra lại không còn thiếu | Lần bổ sung BS-01 liên kết G-01; không thay thời điểm nhận gốc |
| 09/10/2026 15:05 | Bộ phận tiếp nhận được phân quyền kết luận theo quy tắc 1–9; không có căn cứ ngoại lệ hoặc chuyển tiếp | Đã tiếp nhận hợp lệ; lý do: đúng đối tượng, nộp trong hạn và bổ sung đúng hạn |
| Hoàn tất bước tiếp nhận | Gửi thông báo qua cổng, chuyển hồ sơ cho đơn vị phụ trách phúc khảo | Lưu người/hệ thống kết luận, thời điểm, căn cứ; điểm chính thức vẫn là 5,0; chưa có quyết định sửa điểm |

**Bản ghi quyết định tiếp nhận cuối cùng:**

| Trường thông tin | Giá trị mẫu |
|---|---|
| Hồ sơ / người học / cơ sở | PK-2026-0042 / SV24018 / CSDT-A |
| Ngữ cảnh đào tạo | K2024 / CT-CNTT-K2024-v2 / CSDL101 / CSDL101-03 / HK1-2026 |
| Đích yêu cầu | DK-02 / TH-02A / bài thi viết cuối kỳ / KQ-02A-v1 / CB-101 |
| Căn cứ | PK-A-2026-v1, quy tắc 1–9; không có quyết định chuyển tiếp |
| Nhận gốc / bổ sung / kết luận | 07/10 10:00 / 09/10 15:00 / 09/10 15:05, năm 2026, Asia/Ho_Chi_Minh |
| Kết luận / lý do | Đã tiếp nhận hợp lệ / đúng đối tượng, trong hạn, bổ sung hợp lệ |
| Dấu vết bắt buộc | G-01, BS-01, lịch sử chờ bổ sung → tiếp nhận hợp lệ, định danh người kết luận và thông báo |
| Tác động học vụ | Không sửa điểm, không giữ suất lớp, không hủy lần học lại |

**Thông báo mẫu:** “Hồ sơ PK-2026-0042 đã được tiếp nhận hợp lệ theo PK-A-2026-v1 sau khi bổ sung ngày 09/10/2026. Kết luận này xác nhận đủ điều kiện vào quy trình phúc khảo, chưa xác nhận điểm thay đổi. Bạn theo dõi hồ sơ trên cổng sinh viên.”

Ba lựa chọn thiết kế cần giải thích được:

1. **Lưu cả nhận gốc và bổ sung:** thời điểm bổ sung nằm sau hạn nộp nhưng vẫn hợp lệ theo quy tắc 8; chỉ lưu một cột “ngày gửi” sẽ làm mất căn cứ giữ mốc.
2. **Ghim hai loại phiên bản riêng:** chương trình giúp kiểm chứng ngữ cảnh học lại; chính sách quyết định điều kiện tiếp nhận. Dùng một mã “phiên bản hiện hành” cho cả hai sẽ làm sai hồ sơ cũ khi cấu hình đổi.
3. **Tách kết luận tiếp nhận khỏi kết quả học vụ:** chuyển hồ sơ sang chấm lại không được thay 5,0 thành điểm kỳ vọng hoặc cấp quyền học phần tiên quyết, vì chưa có kết quả được phê duyệt.

**Nhánh biên:** nếu BS-01 đến đúng 10/10/2026 17:00 thì không đạt quy tắc “trước 17:00”; hồ sơ kết thúc không tiếp nhận do quá hạn bổ sung khi không có ngoại lệ. Nếu người học đề nghị ngoại lệ, chỉ chuyển chờ xét ngoại lệ với căn cứ và thẩm quyền tương ứng, không sửa lại dấu thời gian BS-01.

## 7. Dữ liệu và bằng chứng phục vụ quyết định

Một hồ sơ tiếp nhận cần lưu đủ để truy vết nhưng không thu thập thông tin ngoài mục đích.

| Nhóm dữ liệu | Ví dụ | Tác dụng |
|---|---|---|
| Định danh | Mã hồ sơ, sinh viên, cơ sở đào tạo | Xác định chủ thể và phạm vi |
| Đối tượng | Lần đăng ký, lần thi, thành phần, kết quả | Không xử lý nhầm bài |
| Ngữ cảnh đào tạo | Khóa, ngành, chương trình áp dụng | Kiểm chứng quan hệ học phần và kết quả |
| Căn cứ chính sách | Mã phiên bản, điều khoản, ngoại lệ | Giải thích quyết định |
| Thời gian | Công bố, nhận yêu cầu, bổ sung, kết luận | Kiểm tra hạn và trách nhiệm xử lý |
| Hồ sơ | Nội dung đã nộp, chứng từ bắt buộc, phiên bản bổ sung | Biết quyết định dựa trên bộ hồ sơ nào |
| Liên kết | Hồ sơ trùng, hồ sơ chuyển tuyến, quyết định liên quan | Không mất dấu khi chuyển quy trình |
| Nhật ký | Ai làm, làm lúc nào, trước/sau thay đổi | Kiểm tra thay đổi có thẩm quyền |

Không ghi đè thời điểm nộp gốc khi người học bổ sung. Cũng không chỉ lưu trạng thái hiện tại mà bỏ toàn bộ lịch sử quyết định.

Quyền xem hồ sơ phải giới hạn theo vai trò. Cán bộ xử lý cần nhìn đúng phần phục vụ tiếp nhận; người học chỉ xem hồ sơ của mình hoặc phạm vi đại diện được phép. Nếu phản hồi lỗi trước khi xác minh quyền, tránh xác nhận sự tồn tại hoặc điểm số của người khác.

## 8. Điều kiện tiếp nhận và các quy trình học vụ liên quan

### 8.1. Tiên quyết và đăng ký học phần tiếp theo

Kết quả phúc khảo có thể ảnh hưởng việc đạt học phần tiên quyết. Tuy nhiên, **tiếp nhận phúc khảo chưa làm thay đổi kết quả chính thức**.

Khi sinh viên đang chờ phúc khảo muốn đăng ký học phần tiếp theo, hệ thống cần áp dụng chương trình của khóa và chính sách đăng ký tương ứng. Nếu trường có cơ chế đăng ký có điều kiện, cần căn cứ riêng, trạng thái riêng và hạn xử lý rõ ràng.

Không tự cho qua tiên quyết, không tự chiếm suất cuối và không tự vượt danh sách chờ chỉ vì đã nộp phúc khảo. Quyết định tiếp nhận không thay thế quy tắc đăng ký, kiểm tra trùng lịch hoặc phân bổ chỗ của lớp học phần.

### 8.2. Học lại và điểm dùng tính kết quả học tập

Sinh viên có thể đang học lại trong khi kết quả lần trước được xem xét. Hồ sơ vẫn phải gắn đúng lần đăng ký và lần thi bị yêu cầu.

Việc sau này lấy điểm cao nhất, điểm gần nhất hay áp dụng cách khác phải theo chính sách học vụ của trường. Không dùng quy tắc chọn điểm tổng hợp để thay đổi đối tượng phúc khảo, và không hủy lần đăng ký học lại chỉ vì hồ sơ đã được tiếp nhận.

### 8.3. Xét tốt nghiệp

Hồ sơ phúc khảo đang xử lý có thể được gắn cờ để đơn vị xét tốt nghiệp biết có kết quả chưa ổn định. Có tạm dừng xét hay không là quyết định theo chính sách xét tốt nghiệp, không phải hậu quả mặc định của trạng thái tiếp nhận.

### 8.4. Công nhận tín chỉ

Điểm được chuyển từ một cơ sở khác có thể không có bài thi thuộc quyền chấm lại của cơ sở hiện tại. Cần xác định người học phản đối kết quả tại nơi thi hay quyết định quy đổi/công nhận tại nơi tiếp nhận.

Hai yêu cầu có chủ thể xử lý, bằng chứng và thời hạn khác nhau. Định tuyến đúng giúp tránh nhận một hồ sơ phúc khảo mà đơn vị không có thẩm quyền giải quyết.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ chọn CSDL101 rồi tự lấy lần thi mới nhất | Gộp học phần với lần đăng ký/lần thi, có thể chấm lại sai bài của lần học lại | Bắt buộc đối chiếu SV24018 → DK-02 → TH-02A → thành phần → KQ-02A-v1; mâu thuẫn DK-01/TH-02A phải chờ xác minh |
| Lấy lúc cán bộ mở hồ sơ để xét hạn hoặc dùng giờ lưu nháp | Nhầm thao tác xử lý với tiếp nhận có thẩm quyền, làm mất hoặc tự tạo quyền trong hạn | Lưu dấu nhận của kênh được phép; 16:59:58 trong cửa sổ vẫn được xét dù cán bộ mở hôm sau; nháp không tính |
| Áp chính sách mới nhất cho mọi hồ sơ của K2024 | Đồng nhất năm khóa với phiên bản phúc khảo, khiến quyết định cũ thay căn cứ | Lưu riêng CT-CNTT-K2024-v2 và PK-A-2026-v1; chỉ chuyển phiên bản khi có quyết định chuyển tiếp |
| Giữ mốc cũ cho mọi hồ sơ thiếu, kể cả chưa biết đối tượng | Hiểu “được bổ sung” thành gia hạn vô điều kiện, vượt quy tắc 8 | Chỉ giữ mốc khi người và đối tượng đã xác định từ lần đầu; thiếu nội dung khác với chọn DK-01 nhưng TH-02A |
| Chặn vì nợ học phí, đang bảo lưu hoặc đã đạt 5,0 | Tự thêm tiêu chí không có trong phiên bản áp dụng, từ chối sai quyền yêu cầu | Tra từng điều kiện trong PK-A-2026-v1; trường hợp mô phỏng không chặn bởi ba lý do này |
| Hai kênh gửi tạo hai vụ việc chấm lại | Chỉ chống bấm lặp trên một màn hình, chưa kiểm tra trùng đối tượng toàn hệ thống | Đối soát đối tượng sau xác thực quyền; giữ một đầu mối theo quy tắc 9, liên kết cả lần nộp và thời điểm thay vì xóa bản thứ hai |
| Nhận phúc khảo rồi cho vượt tiên quyết hoặc ưu tiên suất cuối | Đồng nhất đủ điều kiện hồ sơ với đã thay đổi kết quả, tác động sai chỗ học của người khác | Giữ điểm chính thức đến khi có quyết định; kiểm tra riêng chương trình theo khóa, lịch, chỗ trống và thứ tự chờ |

## Checklist nghiệm thu

Đây là các tiêu chí kiểm chứng nghiệp vụ, chưa phải vòng QA nội dung hay hướng dẫn triển khai kỹ thuật.

- [ ] **Đúng đối tượng:** kiểm tra hai lần đăng ký cùng học phần có hai ngữ cảnh riêng; không tự chọn lần mới nhất.
- [ ] **Đúng chính sách:** mỗi quyết định chỉ rõ cơ sở đào tạo, phiên bản đã áp dụng và căn cứ chuyển tiếp nếu có; không thay toàn bộ hồ sơ cũ bằng phiên bản mới.
- [ ] **Đúng mốc hạn:** kiểm chứng thời điểm ngay trước mở, đúng mở, ngay trước đóng và đúng đóng theo múi giờ đã chốt.
- [ ] **Giữ dấu nộp:** xác nhận xử lý chậm hoặc đối soát sau không sửa mốc nhận ban đầu.
- [ ] **Bổ sung có điều kiện:** kiểm tra riêng hồ sơ được giữ mốc và hồ sơ chưa xác định được đối tượng; thử đúng biên đóng bổ sung.
- [ ] **Không thêm điều kiện:** đối chiếu quyết định từ chối vì điểm đã đạt, học lại hoặc bảo lưu với điều khoản thực tế; loại điều kiện không có căn cứ.
- [ ] **Không nhân bản:** thử hai lần gửi đồng thời cho cùng đối tượng qua hai kênh; chỉ có một hồ sơ đầu mối theo quy tắc, đủ dấu vết cả hai lần.
- [ ] **Không lẫn công bố:** xác nhận điểm nháp không mở hạn và công bố lại chỉ mở hạn mới khi có căn cứ tương ứng.
- [ ] **Ngoại lệ có quyền:** mọi tiếp nhận muộn truy vết được quyết định; hồ sơ chờ xét không hiển thị là đã chấp nhận.
- [ ] **Thông báo rõ:** kiểm tra thông báo tách đã gửi, chờ bổ sung và tiếp nhận hợp lệ; không hứa tăng điểm.
- [ ] **Đúng quyền xem:** thử dùng mã lần thi hoặc hồ sơ của sinh viên khác; không trả điểm hay mã hồ sơ đầu mối khi thiếu quyền.
- [ ] **Chuyển tuyến có trách nhiệm:** hồ sơ công nhận tín chỉ hoặc sửa lỗi nhập điểm có đầu mối, thời điểm chuyển và căn cứ xử lý mốc nộp.

## Bài thực hành

Dùng Trường A và PK-A-2026-v1 ở mục 6, trừ dữ kiện bổ sung được ghi rõ. Bốn bài độc lập; không cộng dồn hồ sơ giữa các bài.

1. **Cơ bản: chốt đối tượng và căn cứ.** Đầu vào: SV24018 có DK-01/TH-01A/KQ-01A-v1 và DK-02/TH-02A/KQ-02A-v1; người học muốn xem lại bài viết TH-02A nhưng biểu mẫu đang chọn DK-01. Yêu cầu: lập bảng gồm đối tượng đang mâu thuẫn, quan hệ cần xác minh, kết quả tiếp nhận tạm thời, bằng chứng cần giữ và điều kiện để được giữ mốc nộp. Không tự chọn thay lần đăng ký.
2. **Biên thời gian và bổ sung.** Đầu vào là ba hồ sơ độc lập, đúng người/đối tượng: P nộp đầy đủ đúng 01/10/2026 09:00; Q nộp đầy đủ 08/10/2026 17:00; R nộp 07/10/2026 14:00 thiếu nội dung đề nghị, bổ sung đúng 10/10/2026 17:00. Không có đề nghị ngoại lệ; mọi thời điểm là dấu nhận có thẩm quyền. Yêu cầu: lập bảng ba kết luận cuối, mốc được dùng, điều khoản và lý do không dùng mốc khác.
3. **Ngoại lệ gửi đồng thời.** Đầu vào: ngày 07/10/2026 lúc 11:00, cổng và quầy cùng nhận hai yêu cầu đầy đủ cho SV24018/DK-02/TH-02A/KQ-02A-v1, cùng nội dung. Không có hồ sơ trước; chưa có quyết định cuối. Cả hai kênh đều hợp lệ. Yêu cầu: mô tả một kết quả nghiệp vụ thống nhất, danh sách dữ liệu của hai lần gửi phải giữ và ba tiêu chí nghiệm thu bảo đảm không chấm lại hai lần, không mất dấu, không lộ hồ sơ cho người khác. Không giả định thứ tự xử lý giữa hai kênh.
4. **Tổng hợp: tách tiếp nhận khỏi quyền học vụ và chuyển tuyến.** Đầu vào: SV24018 nộp đầy đủ ngày 07/10/2026 13:00 cho KQ-02A-v1 và đồng thời đề nghị giữ suất cuối của lớp CSDL202-01 vì kỳ vọng điểm tăng. Quy tắc bổ sung giả định trong CT-CNTT-K2024-v2 yêu cầu CSDL101 chính thức ít nhất 6,0 cho CSDL202; điểm hiện tại là 5,0. Chính sách đăng ký ĐK-A-2026-v1 không có đăng ký có điều kiện, chặn trùng lịch và chỉ đưa người đủ điều kiện vào danh sách chờ. Lịch CSDL202-01 trùng một lớp đã đăng ký; một người khác đã đủ điều kiện cũng đang tranh chỗ cuối. Một yêu cầu độc lập của SV24018 lại phản đối số tín chỉ được công nhận từ trường khác. Yêu cầu: lập bảng quyết định cho từng tuyến, nêu dữ liệu không được thay đổi, điều kiện phải kiểm tra lại nếu sau này điểm được sửa và bốn tiêu chí nghiệm thu có thể kiểm chứng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Bảng cần nêu DK-01 không khớp TH-02A; kiểm chứng chuỗi SV24018 → DK-02 → TH-02A → bài viết → KQ-02A-v1 → CB-101 từ dữ liệu gốc. Kết luận tạm thời là chờ xác minh/làm rõ đối tượng, chưa tiếp nhận hợp lệ. Giữ cả biểu mẫu gốc, dấu nhận và lịch sử làm rõ. Quy tắc 8 chỉ bảo toàn mốc khi đối tượng đã xác định ngay từ đầu; không thể lấy việc đã gửi một biểu mẫu mâu thuẫn làm quyền trong hạn mặc định.
2. P tiếp nhận hợp lệ vì mốc mở được bao gồm. Q không tiếp nhận vì mốc đóng 08/10 17:00 bị loại khỏi cửa sổ theo quy tắc 4. R từng chờ bổ sung nhưng kết thúc không tiếp nhận khi nội dung đến đúng mốc 10/10 17:00, vì quy tắc 8 yêu cầu trước mốc đó. Cả ba dùng dấu nhận có thẩm quyền; không dùng thời điểm lưu nháp, giờ cán bộ đọc hoặc sửa ngày để đưa hồ sơ vào hạn.
3. Giữ một hồ sơ đầu mối đã tiếp nhận hợp lệ theo quy tắc 9; yêu cầu còn lại liên kết vào đó, không tạo vụ việc chấm lại thứ hai. Giữ định danh từng lần gửi, kênh, thời điểm gốc, nội dung, người thực hiện và liên kết đầu mối; hai dấu nhận bằng nhau không cần bịa thứ tự thời gian. Ba tiêu chí: hai kênh xử lý đồng thời chỉ tạo một vụ việc; tra hồ sơ xem đủ cả hai lần gửi; tài khoản không có quyền không nhận mã đầu mối hay kết quả qua phản hồi chống trùng. Việc chọn mã đầu mối là điều phối hồ sơ, không được làm mất quyền của lần gửi còn lại.
4. Yêu cầu bài thi được tiếp nhận hợp lệ theo PK-A-2026-v1 nếu các điều kiện chung đạt, nhưng điểm vẫn 5,0 và không giữ suất CSDL202-01. Tuyến đăng ký bị chặn bởi tiên quyết 6,0 và trùng lịch; không đưa vào danh sách chờ khi chưa đủ điều kiện theo ĐK-A-2026-v1. Không ưu tiên SV24018 hơn người tranh chỗ chỉ do có hồ sơ phúc khảo. Yêu cầu về số tín chỉ phải chuyển tuyến công nhận tín chỉ, ghi đầu mối và căn cứ xử lý thời hạn, không mở vụ việc chấm lại bài thi. Nếu sau này điểm sửa chính thức thì kiểm tra lại chương trình theo khóa, mức điểm, lịch, số chỗ tại lúc phân bổ và thứ tự chờ; không hồi tố cấp chỗ. Bốn tiêu chí: tiếp nhận không ghi đè 5,0; thiếu tiên quyết/trùng lịch không tạo đăng ký hoặc hàng chờ; hai người tranh suất cuối không cùng được xác nhận vượt sức chứa và không có ưu tiên do phúc khảo; yêu cầu tín chỉ tạo liên kết chuyển tuyến thay vì hồ sơ chấm lại. Các quyết định đăng ký và tiếp nhận phải lưu hai căn cứ chính sách riêng vì chúng điều chỉnh hai quyền khác nhau.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng dữ kiện Trường A và PK-A-2026-v1 ở mục 6. Mỗi câu là một tình huống độc lập.

1. SV24018 nộp đầy đủ lúc 08/10/2026 16:59:58. Hệ thống ghi nhận thành công ngay, nhưng cán bộ mở hồ sơ lúc 09/10/2026 08:00. Dùng thời điểm nào để xét hạn?
2. Người học lưu nháp lúc 16:55 ngày 08/10, bấm gửi và hệ thống ghi nhận lúc 17:00:01. Chưa có quyết định ngoại lệ. Hồ sơ có trong hạn không?
3. Một hồ sơ gửi ngày 07/10, đã xác định đúng người và KQ-02A-v1, thiếu nội dung đề nghị. Nội dung được bổ sung lúc 10/10/2026 16:30. Cần kết luận thế nào?
4. Cùng hồ sơ như câu 3 nhưng bổ sung lúc 10/10/2026 17:00. Có còn đáp ứng hạn bổ sung không?
5. Sinh viên gửi yêu cầu cho điểm cuối kỳ của DK-02 nhưng nhân viên chọn nhầm DK-01 khi tiếp nhận. Có được sửa trực tiếp để xóa dấu nhầm không?
6. SV24018 có điểm 5,0 và đang học lại CSDL101. Hai dữ kiện này có đủ để từ chối yêu cầu không? Tại sao?
7. Người học nộp hai lần cho KQ-02A-v1 qua hai kênh được phép. Cần giữ hai vụ việc độc lập hay một đầu mối?
8. Sau khi hồ sơ được tiếp nhận, sinh viên muốn đăng ký lớp có CSDL101 là tiên quyết và lớp chỉ còn một chỗ. Trạng thái hồ sơ có cho phép bỏ qua điều kiện và giữ suất không?

<details>
<summary>Đáp án gợi ý cho 8 câu hỏi tự kiểm tra</summary>

1. Dùng 08/10/2026 16:59:58 là mốc nhận có thẩm quyền, không dùng giờ cán bộ mở hồ sơ. Nếu các điều kiện khác đạt thì tiếp nhận hợp lệ.
2. Ngoài cửa sổ. Nháp không tạo mốc nộp; khi chưa có ngoại lệ không được đánh dấu tiếp nhận hợp lệ.
3. Đủ điều kiện bổ sung trước mốc đóng. Giữ mốc nộp 07/10 và chuyển sang tiếp nhận hợp lệ nếu không có vướng mắc khác.
4. Không đáp ứng quy tắc “trước 17:00”. Kết thúc không tiếp nhận vì hết hạn bổ sung, trừ khi có ngoại lệ đúng thẩm quyền.
5. Phải kiểm chứng dữ liệu đã nộp gốc, điều chỉnh theo quyền và lưu lịch sử thay đổi. Không xóa dấu vết. Nếu đối tượng đã rõ ngay từ đầu thì không đánh đồng lỗi nhập của cán bộ với trường hợp người học chưa xác định được đối tượng.
6. Không. Chính sách mô phỏng cho phép phúc khảo bài thi đã công bố kể cả đạt; học lại không phải điều kiện loại trừ.
7. Một hồ sơ đầu mối theo quy tắc chống trùng, liên kết các lần nộp và giữ đầy đủ thời điểm, kênh, nội dung.
8. Không. Phải kiểm tra chương trình theo khóa, điều kiện đăng ký, trùng lịch, chỗ trống và danh sách chờ theo chính sách riêng. Tiếp nhận phúc khảo chưa thay điểm chính thức.

</details>

## Tóm tắt

Điều kiện tiếp nhận phúc khảo phải gắn với **đúng người, đúng kết quả, đúng thời hạn, đúng hồ sơ và đúng chính sách của cơ sở đào tạo**.

Ba nguyên tắc cần giữ:

- Tách lần đăng ký, lần thi, thành phần đánh giá và phiên bản công bố để không xét nhầm.
- Tách ghi nhận đã nộp khỏi tiếp nhận hợp lệ, rồi tách tiếp nhận hợp lệ khỏi quyết định thay đổi điểm.
- Lưu căn cứ, lý do và thẩm quyền cho cả hồ sơ được nhận, bị từ chối, chuyển tuyến hoặc được xét ngoại lệ.

Một mô hình tiếp nhận tốt bảo vệ quyền yêu cầu của người học mà không tự tạo thêm quyền học vụ, không sửa điểm sớm và không áp dụng nhầm quy định của khóa hay cơ sở đào tạo khác.

## Tài liệu tham khảo

Các nguồn quốc tế dưới đây dùng để đối chiếu nguyên tắc thiết kế quy trình. “Academic appeal” có phạm vi rộng hơn phúc khảo chấm bài; không chuyển nguyên thời hạn, quyền hoặc thẩm quyền từ nguồn tham khảo thành quy định của Trường A. PK-A-2026-v1 vẫn là chính sách mô phỏng, không phải trích từ các tài liệu này.

1. [QAA, UK Quality Code for Higher Education 2024, Advice and Guidance, Principle 12: Operating concerns, complaints and appeals processes](https://www.qaa.ac.uk/the-quality-code/2024/advice-and-guidance-2024/quality-code-advice-and-guidance-principle-12).
   Tra cứu nguyên tắc tiếp cận quy trình, thông tin rõ ràng và xử lý công bằng khi công bố điều kiện nhận yêu cầu.
2. [Office of the Independent Adjudicator for Higher Education, Good Practice Framework: Handling complaints and academic appeals, “The process”](https://www.oiahe.org.uk/resources-and-publications/good-practice-framework/handling-complaints-and-academic-appeals/the-process/).
   Tra cứu việc xác định, truyền đạt thời hạn và cân nhắc lý do ngoại lệ khi tiếp nhận yêu cầu; không dùng thay chính sách phúc khảo tại Việt Nam.
3. [E4 Group, Standards and Guidelines for Quality Assurance in the European Higher Education Area, ESG 2015, mục 1.3](https://www.eqar.eu/assets/uploads/2018/04/ESG_2015-1.pdf).
   Tra cứu yêu cầu có thủ tục chính thức để người học đề nghị xem xét lại trong bảo đảm chất lượng đánh giá; dùng bản 2015 được nêu rõ, không ngầm lấy phiên bản mới nhất.
