# Nhận diện người thực hiện, đầu vào, đầu ra và khách hàng của quy trình

Khi khảo sát hiện trạng, BA cần biết công việc bắt đầu từ đâu, ai thực sự làm, họ nhận gì, tạo ra gì và ai dùng kết quả. Chỉ liệt kê tên phòng ban hoặc vẽ vài bước xử lý chưa đủ: công việc có thể đi qua người hỗ trợ không được ghi trong quy trình, đầu vào thiếu điều kiện và đầu ra bị trả lại vì bên nhận không sử dụng được.

Bài học thuộc chương **Khảo sát hiện trạng** của module Business Analysis. Bạn sẽ dùng một khung đơn giản để xác định các thành phần trên, liên kết chúng với bằng chứng và chuẩn bị cho mô hình hóa quy trình, phân tích chênh lệch và đo sau thay đổi. Ví dụ chính là tiếp nhận và định tuyến phiếu đề nghị.

## 1. Mục tiêu và kết quả cần có

Sau bài học, bạn có thể:

- Đặt tên quy trình, xác định điểm bắt đầu, điểm kết thúc và đối tượng được theo dõi.
- Phân biệt người thực hiện, người ra quyết định, chủ quy trình, nguồn cung và khách hàng nhận đầu ra.
- Mô tả đầu vào/đầu ra bằng nội dung và điều kiện sử dụng, thay vì tên gọi chung chung.
- Lập SIPOC ở mức tổng quan và bảng giao nhận chi tiết hơn cho các điểm cần khảo sát.
- Tách quy định, lời kể, quan sát và kết luận phân tích.
- Chỉ ra dữ liệu còn thiếu để đo thời gian chờ, sai cấp và chất lượng giao nhận.

Một bộ kết quả khảo sát có thể gồm câu phạm vi, bảng vai trò, bảng đầu vào/đầu ra, SIPOC, danh sách điểm bàn giao và các câu hỏi chưa có đáp án. Không phải mọi ô đều phải được điền bằng suy đoán; một ô “chưa xác nhận” kèm cách kiểm tra tiếp theo có giá trị hơn một tên người không có căn cứ.

## 2. Chốt ranh giới trước khi gán vai trò

### 2.1. Quy trình không đồng nghĩa một phòng ban hoặc một màn hình

Tên quy trình nên nêu công việc và kết quả cần đạt, chẳng hạn **“Tiếp nhận và đưa phiếu đủ điều kiện vào đúng hàng chờ duyệt”**. Tên “Phòng hành chính” là đơn vị tổ chức; “Màn hình phiếu” là thành phần giao diện. Chúng chưa cho biết quy trình bắt đầu và kết thúc ở đâu.

Một quy trình có thể đi qua nhiều bộ phận và công cụ. Ngược lại, một bộ phận có thể tham gia nhiều quy trình. Khảo sát theo ranh giới công việc giúp tránh bỏ quên bước bàn giao nằm giữa hai đơn vị.

### 2.2. Viết câu phạm vi có thể kiểm chứng

Mẫu đề xuất:

```text
Tên quy trình:
Mục đích:
Đối tượng theo dõi và mã nhận diện:
Sự kiện bắt đầu:
Điểm kết thúc và bằng chứng hoàn tất:
Đường kết thúc khác hoặc trả lại:
Đơn vị/kênh/thời kỳ được khảo sát:
Phần ngoài phạm vi:
```

Ví dụ phạm vi cho bài học:

- **Bắt đầu:** một lần gửi phiếu được tiếp nhận để kiểm tra.
- **Kết thúc nhánh đủ điều kiện:** phiếu đã được ghi nhận vào đúng hàng chờ duyệt và có thể được người đúng cấp tiếp nhận xử lý.
- **Kết thúc nhánh trả lại của lần gửi:** người gửi nhận được kết quả cần sửa số tiền hoặc bổ sung chứng từ, chưa vào hàng chờ duyệt.
- **Phần theo dõi bổ sung:** mốc người duyệt bắt đầu xử lý để đo khoảng chờ sau bàn giao.
- **Ngoài phạm vi:** quyết định phê duyệt cuối cùng, thanh toán và xử lý kế toán sau đó.

Đây là lựa chọn phạm vi minh họa, không khẳng định đã được một tổ chức phê duyệt. Nếu chọn kết thúc ở lúc bắt đầu xử lý thay vì lúc vào hàng, cần điều chỉnh đầu ra và phép đo. Không dùng hai điểm kết thúc khác nhau nhưng cùng gọi “hoàn tất” trong một báo cáo.

### 2.3. Theo dõi phiếu và lần gửi riêng

Một phiếu bị trả lại rồi được sửa có thể có nhiều lần gửi. Cần làm rõ bản ghi nào chỉ phiếu, bản ghi nào chỉ một lần gửi, cách nhận diện bản truyền lại do mất phản hồi và lịch sử kết quả.

Bài chưa cung cấp chính sách đầy đủ về mã lần gửi hoặc mở lại phiếu. Khi minh họa nhiều lần gửi, ghi đó là giả định cần xác nhận. Không đếm mỗi lần nhận thông điệp thành một yêu cầu nghiệp vụ mới nếu chưa có quy tắc.

## 3. Phân biệt các vai trò quanh quy trình

### 3.1. Người làm, người quyết định và người chịu trách nhiệm chung

| Vai trò | Câu hỏi xác định | Bằng chứng có thể tìm |
|---|---|---|
| Người thực hiện | Ai thực sự làm bước này, bằng cách nào? | Quan sát thao tác, hồ sơ xử lý, nhật ký gắn tài khoản |
| Người ra quyết định | Ai có thẩm quyền chấp nhận, trả lại, chọn cấp hoặc quyết định ngoại lệ? | Quy định, phân quyền, quyết định đã ghi và người xác nhận |
| Chủ quy trình | Ai chịu trách nhiệm chung về phạm vi, kết quả, kiểm soát và cải tiến? | Phân công được xác nhận, cơ chế quản lý và theo dõi hiệu quả |
| Người hỗ trợ/chuyên môn | Ai giải thích quy tắc hoặc giúp xử lý khi bị kẹt? | Ca hỗ trợ, lời kể đối chiếu, tài liệu chuyên môn |
| Người được tham vấn/thông báo | Ai cần góp ý hoặc biết một quyết định? | Quy định giao tiếp và nhu cầu của bên liên quan |

APQC phân biệt trách nhiệm của chủ quy trình đối với kết quả và cải tiến với việc thực hiện công việc hằng ngày; quyền quyết định cũng cần được làm rõ theo phạm vi. Xem [APQC: Process Ownership, Roles, and Decision Rights](https://www.apqc.org/How-Should-Process-Ownership-Roles-and-Decision-Rights-Be-Defined).

Không tự chọn người có chức danh cao nhất làm chủ quy trình. Người bấm nút định tuyến có thể đang thực hiện thao tác, nhưng chưa chắc có quyền thay đổi quy tắc cấp duyệt. Người cung cấp lời kể nhiều nhất cũng chưa chắc có quyền xác nhận toàn bộ quy trình.

### 3.2. Vai trò khác cá nhân và tài khoản

Ở mức mô hình quy trình, ghi vai trò để tránh tài liệu phụ thuộc một người đang tại vị. Trong bằng chứng, vẫn có thể cần mã người/tài khoản và hiệu lực phân công để biết ai đã làm trường hợp cụ thể.

Một người có thể vừa là người gửi ở quy trình này, vừa là người duyệt ở quy trình khác. Một vai trò có thể do nhiều người đảm nhận; cần hỏi ca trực, đơn vị, ủy quyền và thời điểm hiệu lực nếu chúng ảnh hưởng công việc.

Nhật ký có tài khoản không tự chứng minh người nào đã thao tác hoặc người đó có đúng thẩm quyền. Cần biết tài khoản dùng chung hay riêng, thao tác do người hay tác vụ tự động và nguồn phân quyền tại thời điểm đó. Không kết luận lỗi của một cá nhân từ dữ liệu chưa đủ nhận diện.

### 3.3. Công cụ và tự động hóa cũng phải được mô tả đúng

Có thể ghi hệ thống thực hiện tự động một bước, cùng vai trò nghiệp vụ chịu trách nhiệm giám sát hoặc xử lý ngoại lệ. Không ghi một người đang làm thủ công là “hệ thống” chỉ vì thao tác diễn ra trên phần mềm.

Ngược lại, việc gửi thư tự động không có nghĩa toàn bộ bước tiếp nhận đã tự động. Hãy hỏi ai xác định điều kiện, ai xác nhận kết quả và ai làm tiếp nếu hệ thống không đưa ra được kết luận.

## 4. Đầu vào: thứ được đưa vào công việc và điều kiện để dùng được

### 4.1. Không dừng ở tên tài liệu

“Phiếu và chứng từ” mới là danh sách tên. BA cần hỏi nội dung, nguồn, thời điểm có, định danh, chất lượng và điều kiện tiếp nhận:

| Cần làm rõ | Câu hỏi khảo sát |
|---|---|
| Nội dung | Phần nào cần có để bắt đầu? Trường nào cần ở bước sau? |
| Nguồn cung | Ai/công đoạn nào tạo hoặc cung cấp? Ai giải thích khi có sai lệch? |
| Kênh và hình thức | Đến qua biểu mẫu, API, tệp, giấy hoặc trao đổi khác? |
| Thời điểm | Có cùng lúc hay đến nhiều đợt? Có bản đến muộn không? |
| Nhận diện | Làm sao ghép chứng từ với đúng phiếu/lần gửi? |
| Điều kiện chất lượng | Thế nào là hợp lệ, đủ, đọc được và còn hiệu lực trong phạm vi này? |
| Ngoại lệ | Thiếu hoặc mâu thuẫn thì ai làm gì, giữ việc ở đâu và báo cho ai? |

Không suy ra có tệp là đủ chứng từ. Cần biết bộ chứng từ nào được yêu cầu và ai/cơ chế nào xác định tình trạng đủ, thiếu hoặc chưa xác minh.

### 4.2. Phân biệt đối tượng xử lý, nguồn lực và quy tắc

| Nhóm | Ví dụ | Cách ghi trong khảo sát |
|---|---|---|
| Đầu vào được xử lý | Nội dung phiếu và chứng từ của lần gửi | Liệt kê nội dung, nguồn, điều kiện dùng và mã liên kết |
| Nguồn lực/công cụ | Người kiểm tra, phần mềm, thiết bị | Ghi cách thực hiện, khả năng sẵn có và hạn chế |
| Quy tắc/tham chiếu | Điều kiện số tiền, ngưỡng cấp duyệt | Ghi nguồn xác nhận, phiên bản/hiệu lực nếu cần |
| Sự kiện kích hoạt | Tiếp nhận một lần gửi | Ghi dấu hiệu bắt đầu và bằng chứng thời điểm |

Một số mẫu SIPOC có thể đưa quy tắc hoặc nguồn lực vào phần đầu vào theo quy ước riêng. Điều quan trọng là ghi nghĩa để người đọc không nhầm quy tắc với hồ sơ đang được xử lý, hoặc đầu vào với người cung cấp nó.

### 4.3. Nguồn cung không chỉ là nhà cung cấp thương mại

Trong khảo sát quy trình, nguồn cung có thể là cá nhân, bộ phận, công đoạn trước hoặc hệ thống khác cung cấp đầu vào. Người gửi phiếu là nguồn cung nội dung; bộ phận quản lý quy tắc có thể cung cấp tài liệu tham chiếu sau khi được xác định.

Bài chưa nêu đơn vị sở hữu quy tắc hoặc bộ chứng từ. Giữ đó là câu hỏi mở; không tự điền phòng kế toán, nhân sự hoặc công nghệ thông tin chỉ theo thói quen.

## 5. Đầu ra và khách hàng của quy trình

### 5.1. Đầu ra là kết quả, không phải tên thao tác

“Kiểm tra phiếu” là hoạt động. “Kết quả kiểm tra kèm lý do cần sửa” là đầu ra. “Chuyển duyệt” là hoạt động; “phiếu đã ghi nhận vào đúng hàng chờ, có căn cứ và mốc vào hàng” diễn tả đầu ra cụ thể hơn.

Với mỗi đầu ra, hỏi nội dung, người nhận, điều kiện sử dụng, thời điểm cần có và bằng chứng đã giao nhận. Bao gồm nhánh trả lại, lỗi hoặc chưa thể kết luận, không chỉ nhánh thành công.

| Đầu ra dự kiến của phạm vi phiếu | Người nhận trực tiếp | Điều kiện để sử dụng được |
|---|---|---|
| Kết quả cần sửa số tiền | Người gửi | Chỉ rõ phiếu/lần gửi và lỗi cần sửa; chưa tạo hàng chờ duyệt |
| Yêu cầu bổ sung chứng từ | Người gửi | Nêu căn cứ cần bổ sung theo dữ liệu đã xác định; chưa chọn cấp duyệt |
| Phiếu trong hàng chờ trưởng bộ phận | Người đúng cấp trưởng bộ phận | Số tiền hợp lệ, đủ chứng từ, dưới 20 triệu; có nội dung và căn cứ để tiếp tục xử lý |
| Phiếu trong hàng chờ giám đốc | Người đúng cấp giám đốc | Số tiền hợp lệ, đủ chứng từ, từ 20 triệu; có nhận diện và căn cứ tương ứng |
| Dấu vết giao nhận và bắt đầu xử lý | Bên theo dõi/đo quy trình sau khi xác định | Có mốc đúng nghĩa, liên kết đúng phiếu/lượt và phạm vi đo rõ |

Bảng trên nêu đầu ra theo quy tắc và nhu cầu của bài, chưa khẳng định các đầu ra đang có đủ trong hệ thống hiện trạng. Cách thông báo, nơi lưu và người phụ trách đo vẫn cần khảo sát.

### 5.2. “Khách hàng” không chỉ người trả tiền

Trong phân tích quy trình, khách hàng là bên nhận hoặc sử dụng đầu ra để đạt mục tiêu. Có thể có khách hàng nội bộ, bên ngoài, công đoạn sau hoặc người hưởng kết quả cuối cùng. Nên ghi rõ đang nói về nhóm nào.

Ở phạm vi tiếp nhận phiếu:

- Người gửi là nguồn cung nội dung, đồng thời là khách hàng của kết quả trả lại để sửa hoặc bổ sung.
- Người duyệt là khách hàng trực tiếp của phiếu đủ điều kiện được bàn giao vào hàng đúng cấp.
- Người theo dõi hiệu quả quy trình là người dùng đầu ra đo lường nếu phạm vi có cung cấp báo cáo.
- Người chịu tác động cuối cùng của quyết định có thể cần được nhận diện ở phạm vi rộng hơn, nhưng bài chưa có đủ dữ kiện để tự điền.

Một vai trò có thể xuất hiện ở nhiều cột. Điều đó không làm SIPOC sai; quan trọng là quan hệ với đầu vào hoặc đầu ra nào. Không coi mọi bên liên quan là khách hàng của mọi đầu ra.

### 5.3. Tiêu chí tiếp nhận đầu ra phải hỏi từ bên nhận

Người tạo đầu ra có thể nghĩ “đã gửi xong” còn người nhận vẫn phải hỏi lại mã phiếu, số tiền hoặc chứng từ. Khi khảo sát, hỏi bên nhận:

1. Bạn dùng kết quả để làm gì tiếp theo?
2. Cần nội dung và căn cứ nào để bắt đầu mà không phải hỏi lại?
3. Dấu hiệu nào cho thấy hồ sơ chưa dùng được hoặc gửi nhầm nơi?
4. Khi trả lại, bạn báo cho ai và việc tiếp tục được theo dõi thế nào?
5. Khi nào bạn thực sự nhận việc: có trong danh sách, được thông báo hay đã bấm bắt đầu?

Không dùng mức hài lòng thay thế quy tắc thẩm quyền. Một người nhận đồng ý xử lý phiếu 20 triệu ở cấp trưởng bộ phận không làm thay đổi quy tắc từ 20 triệu thuộc giám đốc trong đề bài.

## 6. Dùng SIPOC để có góc nhìn tổng quan

SIPOC là viết tắt của Suppliers, Inputs, Process, Outputs, Customers: nguồn cung, đầu vào, quy trình, đầu ra và khách hàng. ASQ mô tả công cụ này để ghi nhận các thành phần cùng yêu cầu đầu vào/đầu ra của một quy trình. Xem [ASQ: SIPOC Job Aid](https://asq.org/quality-resources/articles/sipoc-job-aid?id=232019f796fc447dad7cdb2cf242f48a).

### 6.1. Lập từ phạm vi và đầu ra

Có thể thực hiện theo trình tự sau, tùy buổi khảo sát:

1. Ghi mục đích, điểm bắt đầu/kết thúc và các nhánh trả lại.
2. Liệt kê đầu ra, khách hàng dùng mỗi đầu ra và điều kiện họ cần.
3. Xác định đầu vào cần để tạo được các đầu ra đó.
4. Tìm nguồn cung và điều kiện chất lượng đầu vào.
5. Ghi các nhóm công việc chính, rồi đối chiếu với người thực hiện và bằng chứng.

Đây là cách tổ chức công việc được bài học đề xuất, không phải yêu cầu phải điền các cột từ trái sang phải. SIPOC giúp bao quát ranh giới; chưa thay thế mô hình quy trình chi tiết, quyền quyết định hoặc phân tích nguyên nhân.

### 6.2. SIPOC khung để kiểm chứng, chưa phải kết luận hiện trạng

Các quy tắc bắt buộc:

- Kiểm tra số tiền là số nguyên dương trước tiên.
- Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước chọn cấp.
- Nếu hợp lệ và đủ chứng từ: dưới 20 triệu đồng chọn trưởng bộ phận, từ 20 triệu đồng chọn giám đốc.
- Đo thời gian chờ và tỷ lệ sai cấp.

Khung SIPOC sau là điểm xuất phát dựa trên các quy tắc đó. Nó cần được đối chiếu với những gì đang thực sự xảy ra:

| Thành phần | Nội dung khung |
|---|---|
| S — Nguồn cung | Người gửi cung cấp nội dung phiếu/chứng từ; bên cung cấp quy tắc và kết quả xác minh cần được nhận diện thêm |
| I — Đầu vào | Phiếu có nhận diện, số tiền, chứng từ/căn cứ đánh giá; quy tắc kiểm tra và chọn cấp được ghi riêng là tham chiếu |
| P — Công việc chính | Tiếp nhận lần gửi; kiểm tra số tiền; khi hợp lệ mới xét chứng từ; nếu đủ mới chọn cấp và ghi nhận vào hàng; trả lại khi không qua điều kiện tương ứng |
| O — Đầu ra | Kết quả cần sửa tiền; yêu cầu bổ sung; hoặc phiếu đã vào đúng hàng chờ với căn cứ và dấu mốc |
| C — Khách hàng | Người gửi nhận kết quả trả lại; người đúng cấp nhận phiếu đủ điều kiện; bên theo dõi dùng dấu vết đo sau khi làm rõ phạm vi |

Người thực hiện không phải một chữ riêng trong SIPOC, nên bổ sung bảng vai trò gắn với các nhóm công việc. Ví dụ “kiểm tra điều kiện — chưa xác nhận vai trò/cách tự động hóa” là kết quả khảo sát hợp lệ ở giai đoạn chưa đủ bằng chứng. Đừng tự điền một phòng ban để bảng trông hoàn chỉnh.

### 6.3. Dùng bảng bàn giao cho điểm có rủi ro

| Điểm bàn giao | Bên giao → bên nhận | Gói đầu ra cần xem | Điều kiện/bằng chứng cần tìm |
|---|---|---|---|
| Gửi phiếu | Người gửi → bên tiếp nhận | Nội dung và chứng từ của đúng lần gửi | Mã liên kết, mốc nhận và xác nhận đã tiếp nhận theo kênh |
| Trả lại | Bên kiểm tra → người gửi | Kết quả cần sửa/bổ sung | Lý do, nơi cần sửa và dấu vết người gửi có thể nhận biết kết quả |
| Vào hàng duyệt | Bên định tuyến → người đúng cấp | Phiếu đủ điều kiện và căn cứ chọn cấp | Cấp thực tế, mốc vào hàng và dữ liệu được bàn giao |
| Bắt đầu xử lý | Hàng chờ → người xử lý | Lượt chờ hiện hành | Người/tài khoản và vai trò tại thời điểm đó; mốc bắt đầu theo định nghĩa |

“Đã gửi thông báo” và “người nhận bắt đầu xử lý” là hai sự kiện khác nhau. Khi một việc không có người làm tiếp, cần xem đứt ở đâu: chưa tạo đầu ra, tạo sai nơi, không thông báo được hay đầu ra chưa đủ điều kiện. Không gọi chung tất cả là “người duyệt chậm”.

## 7. Thu bằng chứng hiện trạng thay vì chỉ hỏi quy trình chuẩn

### 7.1. Kết hợp lời kể, quan sát và hồ sơ

Phỏng vấn giúp biết lý do và cách người thực hiện hiểu việc. Quan sát giúp thấy thao tác, công cụ phụ và cách xử lý vướng mắc. Hồ sơ và nhật ký giúp đối chiếu trường hợp, thời điểm và đầu ra đã ghi.

Quan sát trong bối cảnh làm việc quen thuộc có thể làm lộ các rào cản và cách người dùng vượt qua chúng. Hướng dẫn [GOV.UK: Contextual research and observation](https://www.gov.uk/service-manual/user-research/contextual-research-and-observation) nhấn mạnh việc hiểu hoạt động trong môi trường thường ngày và chuẩn bị câu hỏi quan sát rõ.

Chọn cả các nhánh thông thường, trả lại, gửi lại và sai lệch đã biết trong phạm vi. Chỉ xem một ca thuận lợi hoặc một đơn vị chưa đủ để kết luận toàn bộ tổ chức hoạt động như vậy. Ghi rõ mẫu và thời kỳ quan sát.

### 7.2. Mẫu câu hỏi cho một trường hợp cụ thể

| Chủ đề | Câu hỏi gợi ý |
|---|---|
| Bắt đầu | Cho xem một phiếu gần đây từ lúc bạn nhận việc được không? Dấu hiệu nào làm bạn biết cần xử lý? |
| Thực hiện | Bạn thực hiện bước nào; bước nào hệ thống hoặc người khác làm? |
| Đầu vào | Bạn lấy dữ liệu từ đâu? Nếu thiếu thì làm sao biết và hỏi ai? |
| Quyết định | Dựa vào căn cứ nào để trả lại/chọn cấp? Ai có quyền xác nhận ngoại lệ? |
| Đầu ra | Bạn tạo hoặc cập nhật gì? Người tiếp theo tìm được ở đâu? |
| Khách hàng | Ai dùng kết quả này; họ từng trả lại vì lý do gì? |
| Bàn giao | Khi nào bạn coi đã bàn giao xong và bằng chứng nào cho thấy bên nhận có thể tiếp tục? |
| Ngoài quy trình ghi thành văn | Có bước nhắn tin, nhập lại hoặc giữ sổ riêng nào không? Khi nào dùng? |

Hỏi về một ca có mã cụ thể giúp đối chiếu, nhưng không mặc nhiên biến lời kể về ca đó thành quy tắc cho mọi trường hợp. Cũng cần ghi rõ khi buổi quan sát bị gián đoạn bởi người khảo sát hoặc người tham gia đang diễn lại chứ không làm việc như thường ngày.

### 7.3. Tách bốn lớp trong ghi chép

| Lớp | Ví dụ cách ghi |
|---|---|
| Quy định/tiêu chí | “Phiếu đủ điều kiện từ 20 triệu thuộc giám đốc” — dữ kiện bắt buộc của bài |
| Lời kể | “Người tham gia nói thường chọn cấp theo danh sách có sẵn” — chưa đối chiếu toàn bộ |
| Quan sát/dấu vết | “Ca X có nhật ký lần đầu chọn trưởng bộ phận với số tiền 20 triệu” — dẫn mã bằng chứng |
| Phân tích/giả thuyết | “Có khả năng danh sách gợi ý làm chọn nhầm” — cần kiểm tra nguyên nhân |

Ghi chú nên thể hiện điều nhìn thấy hoặc nghe được, tách với diễn giải. Đây cũng là nguyên tắc trong [GOV.UK: Taking notes and recording user research sessions](https://www.gov.uk/service-manual/user-research/taking-notes-and-recording-user-research-sessions).

Khi ghi âm, ghi hình hoặc sao chép tài liệu, thống nhất với người tham gia cách thu và dùng dữ liệu. Trong bài thực hành, dùng mã giả lập, không cần tên thật hoặc hồ sơ tiền thật để chứng minh cách phân tích.

### 7.4. Xử lý lời kể mâu thuẫn

Nếu người kiểm tra nói luôn trả lại phiếu thiếu chứng từ nhưng nhật ký có trường hợp vẫn vào hàng, giữ cả hai thông tin cùng phạm vi. Kiểm tra thời điểm, phiên bản quy tắc, kênh, ý nghĩa trạng thái và trường hợp cụ thể trước khi kết luận.

Không sửa mô tả hiện trạng cho giống quy trình mong muốn. Cũng không kết luận người tham gia cố tình nói sai; có thể họ mô tả cách thông thường, nhật ký thiếu nghĩa hoặc có đường xử lý khác chưa được khai thác. Kết luận nên nêu rõ bằng chứng nào xác nhận được và câu hỏi nào còn mở.

## 8. Đề thực hành: nhận diện các bên qua dấu vết

Dữ liệu dưới đây **được bổ sung và giả lập cho bài học**, không phải bằng chứng về một doanh nghiệp thật. Dùng các quy tắc bắt buộc ở mục 6 để đối chiếu, nhưng mô tả hiện trạng phải giữ cả những gì đang lệch quy tắc.

### 8.1. Gói bằng chứng giả lập

| Mã | Thông tin được cung cấp | Giới hạn cần giữ |
|---|---|---|
| EV-01 | Quan sát ca A03: một nhân viên tiếp nhận mở phiếu, kiểm tra điều kiện, chọn cấp trong danh sách và ghi nhận chuyển hàng | Xác nhận cách làm của ca quan sát; chưa chứng minh mọi ca đều do cùng người hoặc cùng cách làm |
| EV-02 | Nhật ký bảy ca bên dưới ghi tài khoản TN-01 ở thao tác trả lại/đưa vào hàng | Có dấu vết tài khoản; chưa xác nhận tài khoản riêng hay dùng chung ở mọi ca |
| EV-03 | Mốc bắt đầu xử lý đã được đối chiếu với vai trò trưởng bộ phận/giám đốc tại thời điểm ghi trong phạm vi bài | Cho biết bên bắt đầu và mốc; không phải kết quả phê duyệt cuối cùng |
| EV-04 | Chưa có thông tin xác nhận ai là chủ quy trình, ai quản trị bộ quy tắc và ai xác định chi tiết đủ chứng từ | Giữ thành câu hỏi mở, không tự chọn người theo chức danh |

Các trạng thái chứng từ trong bảng đã được xác định cho mục đích bài tập. Nguồn và phương thức đánh giá chi tiết vẫn là mục cần khảo sát theo EV-04; không suy ra số tệp hoặc tên người đánh giá từ bảng.

### 8.2. Nhật ký bảy ca

Các thời điểm cùng một ngày, cùng múi giờ. `TBP` là trưởng bộ phận, `GD` là giám đốc. “Vào hàng” là mốc hệ thống ghi nhận tạo lượt chờ trong dữ liệu giả lập.

| Ca | Số tiền, đồng | Chứng từ | Kết quả/định tuyến đầu tiên | Sửa cấp nếu có | Bắt đầu xử lý |
|---|---:|---|---|---|---|
| A01 | 0 | Thiếu | Trả sửa số tiền lúc 09:02; không vào hàng | Không | Không có |
| A02 | 19.999.999 | Thiếu | Trả bổ sung lúc 09:08; không vào hàng | Không | Không có |
| A03 | 19.999.999 | Đủ | Vào hàng TBP lúc 09:10 | Không | TBP lúc 09:25 |
| A04 | 20.000.000 | Đủ | Vào hàng TBP lúc 09:12 | Rời hàng cũ và tạo lượt GD lúc 09:20 | GD lúc 09:50 |
| A05 | 30.000.000 | Thiếu | Vào hàng GD lúc 09:15 | Chưa có | Chưa có |
| A06 | 25.000.000 | Đủ | Vào hàng GD lúc 09:18 | Không | GD lúc 09:48 |
| A07 | 1.000.000 | Đủ | Vào hàng TBP lúc 09:21 | Không | TBP lúc 09:31 |

A04 có hai lượt hàng theo dữ liệu bổ sung, vì vậy không được ghi đè mốc 09:12 bằng 09:20 rồi coi lịch sử chỉ có một lượt. Bài cung cấp việc sửa cấp để phân tích dấu vết, không suy ra chính sách chung rằng mọi phiếu được phép chuyển cấp theo cách này.

### 8.3. Nhiệm vụ

1. Viết câu phạm vi và xác định đầu ra của nhánh trả lại, nhánh vào hàng.
2. Lập danh sách vai trò: người thực hiện đã có bằng chứng, người đúng thẩm quyền theo quy tắc, nguồn cung, khách hàng từng đầu ra và chủ quy trình còn cần xác nhận.
3. Lập SIPOC hiện trạng ngắn cho tập ca; chỉ rõ đầu ra nào chưa đáp ứng điều kiện của bên nhận.
4. Viết bảng bàn giao cho A03, A04 và A05. Phân biệt người nhận thực tế với người nhận đúng theo quy tắc; với ca chưa đủ điều kiện, nêu vì sao chưa được có cấp được giao.
5. Nêu ít nhất bốn câu hỏi khảo sát tiếp và bằng chứng muốn thu để trả lời.
6. Đề xuất cách đo thời gian chờ, tỷ lệ sai cấp và dữ liệu còn thiếu. Tính thời gian chờ liên tục cho A03; tính tỷ lệ sai cấp lần đầu trên các phiếu hợp lệ, đủ chứng từ trong tập ca.
7. Giải thích vì sao chưa thể kết luận “giám đốc là chủ quy trình”, “TN-01 là một người cụ thể” hoặc “mọi bước đã tự động”.

Làm bài trước khi xem phần tự đối chiếu ở mục 10. Không chỉ sao lại luồng đúng quy tắc rồi bỏ A04 hoặc A05 ra khỏi mô tả hiện trạng.

## 9. Định nghĩa phép đo để không nhầm chỗ cần khảo sát

### 9.1. Thời gian chờ của một lượt

Một định nghĩa **đề xuất cần xác nhận**:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt
```

Định nghĩa này đo khoảng sau khi vào hàng tới khi bắt đầu xử lý. Nó không phải thời gian người gửi soạn phiếu, thời gian bổ sung chứng từ, thời gian người duyệt đang xử lý hoặc toàn bộ thời gian tới quyết định cuối cùng.

Để đo được, cần:

- Nhận diện phiếu, lần gửi và từng lượt hàng trong phạm vi được đo.
- Hai mốc có cùng nghĩa và thuộc đúng lượt.
- Quy ước thời gian liên tục hoặc lịch làm việc, múi giờ và thời điểm chốt.
- Cách báo lượt còn mở, lượt thiếu mốc và lượt rời hàng vì chuyển cấp hay lý do khác.

Lượt chưa bắt đầu không có thời gian chờ hoàn tất bằng 0. Có thể báo tuổi chờ tại thời điểm chốt theo quy ước đã chọn. Nếu lượt kết thúc vì chuyển cấp mà chưa ai bắt đầu, không đổi mốc rời hàng thành mốc bắt đầu xử lý.

A04 minh họa lý do phải hỏi rõ lượt: hàng TBP tồn tại từ 09:12 đến 09:20 rồi chuyển; hàng GD vào lúc 09:20 và bắt đầu lúc 09:50. Theo công thức trên, lượt GD chờ 30 phút. Khoảng từ lần vào hàng đầu đến lúc GD bắt đầu là 38 phút, nhưng đó là một khoảng bao gồm hai lượt và việc sửa cấp; cần tên/định nghĩa khác nếu muốn báo. Lượt TBP kết thúc bằng chuyển cấp, chưa có mốc bắt đầu, nên được phân loại riêng.

### 9.2. Tỷ lệ sai cấp lần định tuyến đầu

Một định nghĩa **đề xuất cần xác nhận** khác:

```text
Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần giữ nội dung của lần gửi, kết quả đủ điều kiện, cấp thực tế chọn lần đầu, quy tắc có hiệu lực và lịch sử sửa. Cấp hiện tại không thay thế cấp lần đầu.

Phiếu chưa hợp lệ hoặc thiếu chứng từ vẫn bị đưa vào hàng là vi phạm điều kiện tiếp nhận, báo riêng theo định nghĩa này. Không âm thầm thêm chúng vào mẫu số của tập đủ điều kiện. Khi mẫu số bằng 0, chưa có tập phiếu để đánh giá tỷ lệ; không tự ghi 0%.

### 9.3. Chỉ số cho biết chỗ cần tìm hiểu, chưa tự chỉ ra nguyên nhân

Thời gian chờ dài không tự chứng minh người nhận thiếu trách nhiệm. Cần xem đầu ra có đúng nơi, đủ căn cứ, có người được giao, có việc ngoài hệ thống hoặc khoảng chờ phụ thuộc khác không.

Tương tự, một lần chọn sai cấp không tự cho biết do quy tắc, giao diện, phân quyền hay thao tác. Từ dấu vết sang nguyên nhân cần kiểm tra tiếp. Không sửa quy tắc nghiệp vụ để làm số liệu hiện trạng có vẻ đúng.

## 10. Tự đối chiếu bài thực hành

### 10.1. Phạm vi và đầu ra

Có thể dùng phạm vi tiếp nhận một lần gửi tới kết quả trả lại hoặc ghi nhận vào hàng; theo dõi thêm mốc bắt đầu để đo chờ. Đầu ra nhánh trả lại là kết quả cần sửa/bổ sung cho người gửi. Đầu ra nhánh đủ điều kiện phải là phiếu dùng được ở đúng hàng cấp duyệt, không chỉ một thông báo “đã chuyển”.

Trong hiện trạng giả lập, A04 và A05 có bản ghi chuyển hàng nhưng chưa đạt tiêu chí bàn giao đúng: A04 sai cấp lần đầu; A05 chưa đủ điều kiện để chọn cấp. Mô tả hiện trạng phải giữ hai dạng sai lệch đó.

### 10.2. Vai trò và giới hạn bằng chứng

| Vai trò/thành phần | Kết luận được phép trong tập bài | Điều chưa được kết luận |
|---|---|---|
| Người gửi | Cung cấp nội dung phiếu/chứng từ; nhận kết quả trả lại | Chưa biết mọi kênh hoặc công cụ gửi trong tổ chức |
| Nhân viên tiếp nhận | Được quan sát làm ca A03, gồm thao tác chọn cấp | Chưa chứng minh cùng người thực hiện cả bảy ca |
| Tài khoản TN-01 | Có dấu vết thao tác trong nhật ký đã cung cấp | Chưa đồng nhất với một cá nhân duy nhất |
| TBP/GD | Là cấp theo quy tắc; có mốc bắt đầu theo EV-03 | Chưa tự là chủ quy trình hoặc chủ quy tắc |
| Chủ quy trình/bên quản trị quy tắc | Chưa xác nhận theo EV-04 | Không tự gán cho giám đốc, người tiếp nhận hoặc IT |
| Hệ thống | Có ghi nhận mốc và kết quả trong dữ liệu giả lập | Chưa chứng minh mọi quyết định được tự động hóa |

Một người duyệt có thể vừa là khách hàng của đầu ra bàn giao vừa là người thực hiện bước tiếp theo. Hai cách gọi nói về quan hệ khác nhau, không mâu thuẫn.

### 10.3. SIPOC hiện trạng có thể trình bày thế nào?

| Thành phần | Nội dung từ tập bằng chứng |
|---|---|
| S | Người gửi; bên cung cấp quy tắc/căn cứ chứng từ cần xác nhận thêm |
| I | Bảy phiếu với số tiền và tình trạng chứng từ đã nêu, quy tắc dùng đối chiếu |
| P | Có thao tác kiểm tra/chọn cấp được quan sát ở A03; nhật ký có kết quả trả lại, vào hàng và sửa cấp ở các ca; cách làm đầy đủ từng ca cần xác minh |
| O | Hai kết quả trả lại; năm ca từng vào hàng, gồm A04 sai cấp lần đầu và A05 thiếu chứng từ; A04 có lượt sửa sang GD |
| C | Người gửi nhận trả lại; TBP/GD nhận các ca thực tế trong hàng; người theo dõi có nhu cầu dấu vết đo nhưng danh tính/quyền hạn còn cần xác nhận |

Năm ca từng vào hàng là A03–A07, không có nghĩa cả năm đều được bàn giao hợp lệ. Trong đó có bốn ca hợp lệ, đủ chứng từ; A05 là vi phạm điều kiện đầu vào. Sửa A04 sang GD không xóa đầu ra sai cấp trước đó.

SIPOC không đủ biểu diễn mọi chi tiết thứ tự hoặc vòng chuyển cấp; cần bảng bàn giao/nhật ký và mô hình chi tiết liên quan khi khai thác sâu hơn.

### 10.4. Bàn giao A03, A04 và A05

| Ca | Người nhận thực tế | Người nhận đúng theo quy tắc | Đánh giá đầu ra |
|---|---|---|---|
| A03 | TBP | TBP | Đủ điều kiện, dưới 20 triệu, đúng cấp; tiếp tục kiểm tra tính đầy đủ của gói bàn giao theo phạm vi |
| A04 | TBP trước, GD sau sửa | GD ngay lần đầu vì đúng 20 triệu và đủ điều kiện | Sai cấp lần đầu, có lịch sử khắc phục; chưa đủ căn cứ kết luận nguyên nhân |
| A05 | GD | Chưa được chọn cấp; phải trả bổ sung | Vi phạm điều kiện tiếp nhận, không thể gọi là bàn giao hợp lệ chỉ vì 30 triệu thuộc ngưỡng GD khi đủ điều kiện |

Người gửi cũng là người nhận đầu ra ở A01/A02. Nếu chỉ liệt kê TBP và GD trong cột khách hàng, bài làm đã bỏ nhánh trả lại.

### 10.5. Câu hỏi tiếp theo và bằng chứng muốn thu

Có thể chọn các cặp sau:

| Câu hỏi | Bằng chứng muốn thu |
|---|---|
| Ai được giao trách nhiệm chung cho phạm vi quy trình? | Phân công có hiệu lực và xác nhận của bên có thẩm quyền |
| Ai và bằng cách nào xác định bộ chứng từ đủ? | Tiêu chí, hồ sơ đánh giá và một ca đối chiếu cụ thể |
| Ai sử dụng TN-01 trong các ca còn lại? | Quy tắc tài khoản, phân công ca và bằng chứng phù hợp, không suy từ tên tài khoản |
| Vì sao A04 vào TBP lúc 09:12? | Nội dung khi chọn cấp, màn hình/quy tắc áp dụng, lịch sử thao tác và trao đổi với người liên quan |
| Vì sao A05 thiếu chứng từ vẫn được đưa vào hàng? | Căn cứ đánh giá, thời điểm đánh giá, đường xử lý và phiên bản quy tắc lúc đó |
| Người nhận biết có việc mới và xác định đã đủ điều kiện thế nào? | Quan sát danh sách/nhận thông báo và một lần bàn giao từ hai phía |
| Có kênh hoặc đơn vị nào khác cách làm trong mẫu không? | Danh mục kênh, tập ca bổ sung có phạm vi và thời kỳ rõ |

Câu hỏi hướng tới giải thích công việc và dữ liệu, chưa mặc nhiên buộc một người chịu trách nhiệm về sai lệch. Nếu câu trả lời mâu thuẫn, ghi các nguồn và tiếp tục đối chiếu.

### 10.6. Kết quả đo trong tập ca

A03 vào hàng 09:10, bắt đầu 09:25 nên chờ **15 phút** theo thời gian liên tục.

Bốn ca hợp lệ, đủ chứng từ được định tuyến lần đầu là A03, A04, A06 và A07. Trong đó A04 sai cấp lần đầu, nên tỷ lệ đề xuất là:

```text
1 / 4 × 100% = 25%
```

A05 thiếu chứng từ nhưng vào hàng được báo riêng là vi phạm điều kiện tiếp nhận. A01 và A02 được trả lại ở bước tương ứng, không thuộc mẫu số đủ điều kiện đã định tuyến.

Có thể tính A06 chờ 30 phút và A07 chờ 10 phút theo hai mốc đã cho, nhưng khi tổng hợp phải nêu phạm vi lượt. Không trộn lượt chuyển cấp của A04 hoặc lượt chưa bắt đầu của A05 vào trung bình bằng cách tự điền mốc còn thiếu.

### 10.7. Ba kết luận chưa đủ căn cứ

Giám đốc có thẩm quyền duyệt theo ngưỡng không chứng minh là chủ toàn bộ quy trình. TN-01 là mã tài khoản không tự là một người. Một hệ thống có ghi nhật ký không chứng minh các bước là tự động; EV-01 còn cho thấy một ca có thao tác thủ công.

Các kết luận đúng phải giới hạn ở bằng chứng và phạm vi. Không biến phần chưa biết thành sự thật chỉ để có một sơ đồ kín.

## 11. Dùng kết quả khảo sát cho bước phân tích tiếp theo

Từ bộ nhận diện này, BA có thể chuẩn bị:

- Mô hình quy trình/BPMN với vai trò thực hiện, điểm bàn giao và nhánh trả lại cần xác nhận.
- Bảng quyết định giữ đúng thứ tự số tiền, chứng từ rồi cấp duyệt.
- Mô hình thông tin phân biệt phiếu, lần gửi, kết quả kiểm tra và lượt chờ.
- Danh sách chênh lệch nối quy tắc với dấu vết hiện trạng, không nhầm với giải pháp đã được chọn.
- Ca nghiệm thu gắn đầu vào, đầu ra dùng được và bằng chứng của bên nhận.

Những sản phẩm này giải quyết các câu hỏi khác nhau. SIPOC cho phạm vi và các quan hệ tổng quan; mô hình chi tiết và phép đo làm rõ chỗ cần kiểm tra. Khi thay ranh giới, xem lại người thực hiện, khách hàng và đầu ra tương ứng, thay vì chỉ đổi tên quy trình.

Trong hồ sơ năng lực BA, có thể trình bày một trang phạm vi/SIPOC cùng ba ca A03–A05 để cho thấy sự khác biệt giữa “đã chuyển việc” và “bàn giao đầu ra đủ điều kiện”. Ghi rõ toàn bộ tình huống là giả lập, phần nào do đề cung cấp, phần nào là giả định và điều gì cần xác nhận trước khi đưa vào yêu cầu thực tế.