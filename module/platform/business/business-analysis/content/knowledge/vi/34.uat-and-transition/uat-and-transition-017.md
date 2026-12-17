# Bàn giao trách nhiệm vận hành và theo dõi các sự cố sau triển khai

Triển khai thành công chưa kết thúc công việc chuyển đổi. Người dùng vẫn cần một nơi tiếp nhận vấn đề; đội vận hành cần biết hệ thống đang chạy phiên bản nào, quy tắc nào phải giữ, phải xem dữ liệu ở đâu và khi nào cần huy động hỗ trợ. Nếu hồ sơ chỉ ghi “đã gửi tài liệu”, trách nhiệm thực tế có thể vẫn bị bỏ trống.

Bài học này giúp BA nối **quy trình nghiệp vụ, trách nhiệm hệ thống, tài liệu vận hành và hồ sơ sự cố**. Mục tiêu là làm rõ ai nhận việc, ai xử lý, ai cập nhật, ai được quyết định các hành động có tác động và căn cứ nào cho phép kết thúc một sự cố hoặc một giai đoạn hỗ trợ.

Các mã, nhóm vai trò, phiên bản, thời điểm và kết quả bổ sung dưới đây đều là **giả lập để học**. Không có SLA, thời hạn phản hồi, lịch trực, thời lượng hỗ trợ tăng cường, thời hạn lưu hay thẩm quyền vận hành thật được cung cấp. Không tự điền các giá trị đó thành chính sách của tổ chức.

## 1. Kết quả học tập

Sau bài này, người học có thể:

- Xác định phạm vi trách nhiệm bàn giao và thời điểm có hiệu lực.
- Lập bộ hồ sơ giúp bên nhận thực sự tiếp nhận công việc.
- Phân biệt trách nhiệm đầu mối với trách nhiệm xử lý chuyên môn.
- Tổ chức tiếp nhận, phân tuyến, xác nhận nhận việc và chuyển cấp sự cố.
- Phân biệt quan sát hiện tại, tác động, giả thuyết nguyên nhân và nguyên nhân có bằng chứng.
- Theo dõi biện pháp giảm tác động, sửa lỗi và việc tiếp theo mà không làm mất lịch sử.
- Kiểm chứng khôi phục/đóng sự cố theo phạm vi và điều kiện thực tế.
- Giữ đúng định nghĩa thời gian chờ và tỷ lệ sai cấp trong theo dõi sau triển khai.

## 2. Bàn giao là chuyển một trách nhiệm có thể thực hiện

### 2.1. Gửi tài liệu, đào tạo và nhận trách nhiệm khác nhau

| Việc đã làm | Chứng minh được gì? | Chưa tự chứng minh |
|---|---|---|
| Gửi đường dẫn tài liệu | Có tài liệu được chuyển tới một nơi | Bên nhận truy cập và dùng được |
| Tổ chức buổi giới thiệu | Có hoạt động truyền đạt | Người nhận biết xử lý tình huống thực tế |
| Cấp quyền theo yêu cầu | Có hành động cấu hình quyền | Quyền đúng phạm vi và đã dùng được |
| Bên nhận thực hành/diễn tập | Có bằng chứng năng lực trong tình huống mẫu | Mọi loại sự cố đều được bao phủ |
| Ghi nhận bàn giao theo điều kiện | Có căn cứ chuyển trách nhiệm đã nêu | Mọi vấn đề đã đóng hoặc đội dự án hết mọi nghĩa vụ |

Một chữ ký cũng cần gắn với phạm vi, điều kiện và giới hạn. Không nên ghi “vận hành nhận toàn bộ” khi một nhóm dữ liệu, tích hợp hoặc trách nhiệm hỗ trợ vẫn chưa có người nhận rõ.

### 2.2. Xác định trách nhiệm trước, trong và sau bàn giao

Có thể chia thành các giai đoạn để thảo luận:

- **Chuẩn bị:** bên sẽ nhận tham gia làm rõ tài liệu, quyền, quan sát và cách xử lý.
- **Hỗ trợ tăng cường sau triển khai:** đội triển khai và vận hành phối hợp theo phân công đã xác định.
- **Tiếp nhận vận hành thường xuyên:** đầu mối và trách nhiệm dài hạn có hiệu lực.
- **Theo dõi phần còn lại:** lỗi, câu hỏi hoặc hành động cải tiến vẫn được giao chủ và theo dõi.

Không có số ngày bắt buộc trong bài. Thời lượng và điều kiện kết thúc cần phù hợp với chu kỳ công việc, rủi ro và trách nhiệm thực tế. Việc hết một mốc thời gian không tự chứng minh mọi năng lực tiếp nhận đã đủ.

AWS mô tả việc chuẩn bị quy trình bàn giao sau giai đoạn hỗ trợ tăng cường và thông tin rõ đầu mối vận hành tiếp theo. Đây là ví dụ tham khảo về chuyển trách nhiệm có quy trình; các số ngày trong hướng dẫn thuộc bối cảnh của hướng dẫn, không phải thời lượng áp dụng sẵn ở đây. [AWS Prescriptive Guidance — Preparing the organization for a large migration](https://docs.aws.amazon.com/prescriptive-guidance/latest/large-migration-intro-governance/preparing-organization.html).

### 2.3. Không để công việc rơi vào khoảng giữa hai nhóm

Cần trả lời:

- Trước thời điểm có hiệu lực, ai là đầu mối?
- Sau thời điểm đó, ai tiếp nhận vấn đề mới?
- Sự cố đã mở trước bàn giao do ai theo tới kết quả?
- Bên nhận có xác nhận tiếp nhận từng việc còn mở không?
- Nếu chưa đủ điều kiện bàn giao, ai tiếp tục giữ trách nhiệm theo cơ chế thực tế?
- Khi đội dự án rút hỗ trợ, còn đầu mối nào cho lỗi hoặc thay đổi thuộc phần họ thực hiện?

Không chuyển một phiếu đang xử lý chỉ bằng cách đổi tên nhóm mà không có xác nhận nhận việc và tóm tắt trạng thái. Cũng không xóa nhóm cũ khỏi hồ sơ nếu cần họ cung cấp bằng chứng hoặc xử lý phần chuyên môn.

## 3. Làm rõ vai trò theo công việc

### 3.1. Đầu mối tiếp nhận không phải người phải tự sửa mọi lỗi

Một sự cố có thể cần:

| Vai trò công việc | Trách nhiệm cần rõ |
|---|---|
| Tiếp nhận | Ghi nhận, thu thông tin ban đầu, liên kết báo cáo trùng và chuyển đúng luồng |
| Điều phối | Theo dõi toàn cảnh, giữ chủ xử lý, huy động phối hợp và điều phối việc tiếp theo |
| Xử lý chuyên môn | Kiểm tra ứng dụng, dữ liệu, tích hợp hoặc hạ tầng trong phần được giao |
| Xác nhận nghiệp vụ | Làm rõ kỳ vọng, tác động và điều kiện công việc đã tiếp tục đúng |
| Cập nhật thông tin | Cung cấp trạng thái có căn cứ cho người bị ảnh hưởng và bên liên quan |
| Quyết định hành động | Cho phép hành động theo quyền thực tế, nhất là đổi nguồn, sửa dữ liệu hoặc chuyển/quay lại |
| Theo dõi cải tiến | Giữ đầu việc phòng ngừa, cập nhật tài liệu và kiểm chứng sau xử lý |

Một người có thể làm nhiều việc nếu phù hợp. Các tên ở bảng là công việc cần có, không phải bộ chức danh bắt buộc.

Google SRE nhấn mạnh việc tổ chức rõ phần điều phối, xử lý và truyền thông trong ứng phó sự cố, đồng thời học từ sự cố sau khi đã xử lý. Có thể tham khảo cách tách các nhu cầu này mà không sao chép nguyên mô hình nhân sự của Google. [Google SRE — Incident Management Guide](https://sre.google/resources/practices-and-processes/incident-management-guide/).

### 3.2. Một ma trận bàn giao cần có phạm vi và điểm chuyển

Ví dụ cấu trúc để điền theo tổ chức:

| Công việc | Bên giữ trách nhiệm hiện tại | Bên nhận | Khi nào chuyển? | Bằng chứng tiếp nhận |
|---|---|---|---|---|
| Nhận vấn đề người dùng | Xác định theo giai đoạn | Đầu mối vận hành được chỉ định | Mốc hiệu lực được xác nhận | Kênh dùng được, hướng dẫn và xác nhận nhận |
| Theo dõi cảnh báo | Nhóm đang quan sát | Nhóm vận hành phù hợp | Khi quyền, nguồn và quy trình đáp ứng | Thử nhận/tra cứu/xử lý cảnh báo mẫu |
| Kiểm tra quy tắc | Bên biết căn cứ | Người/nhóm hỗ trợ nghiệp vụ đã chỉ định | Theo phạm vi bàn giao | Truy được nguồn và biết cách làm rõ |
| Xử lý lỗi phần mềm | Theo cơ chế dự án/hỗ trợ | Nhóm thực hiện hoặc hỗ trợ ứng dụng | Theo trách nhiệm đã thống nhất | Đầu mối, phạm vi và luồng tiếp nhận |
| Hiệu chỉnh dữ liệu thật | Người có quyền theo cơ chế thực tế | Không tự chuyển bằng bài này | Chỉ khi quyền và căn cứ được xác nhận | Quy trình, kiểm soát và bằng chứng phù hợp |
| Theo dõi sự cố còn mở | Chủ hiện tại | Chủ mới nếu chuyển | Khi có tiếp nhận rõ | Tóm tắt, bằng chứng và việc tiếp theo |

Không điền cùng một tên vào mọi ô chỉ để bảng đủ. Nếu chưa xác định được bên nhận, đó là điểm còn thiếu của hồ sơ.

### 3.3. BA đóng góp gì?

BA thường có ích ở các việc:

- Giải thích quy trình To-Be, quy tắc và tiêu chí mong đợi.
- Nối triệu chứng với bước công việc, đối tượng và tác động.
- Giúp phân biệt lỗi thực hiện, dữ liệu thiếu, câu hỏi yêu cầu và đề xuất thay đổi.
- Giữ tính nhất quán của định nghĩa chỉ số.
- Làm rõ trách nhiệm giữa các hệ thống và điểm cần bàn giao.
- Giúp người dùng diễn đạt quan sát thành hồ sơ có thể xử lý.
- Theo dõi việc sửa có giải quyết đúng vấn đề nghiệp vụ không.

BA không tự có quyền sửa giao dịch, chạy tác vụ khôi phục hoặc cho phép đổi nguồn dữ liệu thật chỉ vì hiểu yêu cầu.

## 4. Bộ hồ sơ bàn giao có ích

### 4.1. Bàn giao theo câu hỏi người nhận cần trả lời

| Câu hỏi vận hành | Nội dung cần có |
|---|---|
| Đang hỗ trợ cái gì? | Phạm vi, nhóm người dùng/đối tượng, phần đã chuyển và phần còn ở hệ khác |
| Đang chạy bộ nào? | Phiên bản ứng dụng, cấu hình và thông tin nhận diện phù hợp |
| Công việc đúng diễn ra thế nào? | Quy trình, quy tắc, điều kiện đầu và ngoại lệ có nguồn |
| Dữ liệu lấy ở đâu? | Nguồn cho từng loại dữ kiện, quyền ghi, khóa nối và lịch sử |
| Dấu hiệu bất thường xem ở đâu? | Nguồn quan sát, báo cáo, cảnh báo và giới hạn mức bao phủ |
| Có vấn đề thì làm gì? | Cách tiếp nhận, phân tuyến, giảm tác động và chuyển cấp theo quyền |
| Ai hỗ trợ phần nào? | Đầu mối, phạm vi trách nhiệm và phương án khi chưa có phản hồi |
| Còn việc gì? | Phát hiện mở, biện pháp tạm, rủi ro, chủ theo dõi và điều kiện xử lý |
| Biết đã phục hồi thế nào? | Kết quả kiểm chứng và điều kiện đóng theo cơ chế thực tế |

Không cần sao chép tất cả nội dung vào một tệp khổng lồ. Có thể dùng liên kết tới nguồn được quản lý, miễn bên nhận truy cập được và biết phần nào là phiên bản áp dụng.

### 4.2. Hướng dẫn vận hành cần ghi điều kiện và giới hạn

Một hướng dẫn xử lý có ích nên nêu:

1. Tình huống nào áp dụng, dấu hiệu nhận biết.
2. Dữ kiện cần kiểm tra trước hành động.
3. Nguồn quan sát và cách đối chiếu.
4. Người được thực hiện và quyền cần có theo cơ chế thực tế.
5. Các bước và kết quả mong đợi.
6. Tác động, trường hợp không được áp dụng hoặc cần chuyển cấp.
7. Bằng chứng cần giữ.
8. Cách biết bước đã xong hoặc phải dừng.
9. Người tiếp nhận khi không thể tiếp tục.

“Chạy lại tác vụ” chưa đủ nếu không biết nó có thể tạo phân công hoặc hoàn tiền lần nữa. “Cập nhật cho đúng” chưa đủ nếu chưa xác định giá trị nào đúng và ai được sửa.

Bài không chứa lệnh vận hành hệ thống thật. Khi bàn giao, không đưa mật khẩu hoặc bí mật vào tài liệu; quyền truy cập và chia sẻ dữ liệu theo cơ chế đã có.

### 4.3. Quyền truy cập phải dùng được đúng phạm vi

Cần kiểm chứng người nhận có thể:

- Mở tài liệu và xác định phiên bản áp dụng.
- Xem nguồn quan sát cần cho phần việc.
- Tiếp nhận và cập nhật hồ sơ được giao.
- Gọi đúng đầu mối hỗ trợ.
- Thực hiện công việc thuộc quyền, hoặc biết cách trình yêu cầu khi không có quyền.

Không cấp quyền sửa rộng hơn chỉ để hoàn tất buổi bàn giao. Không lấy tài khoản của người bàn giao làm bằng chứng người nhận đã có quyền.

### 4.4. Kiểm chứng tiếp nhận bằng tình huống mẫu

Có thể dùng dữ liệu giả lập hoặc dữ liệu được phép theo cơ chế thực tế:

- Người nhận đọc một phiếu có số tiền bằng ngưỡng và xác định cấp đúng.
- Tìm nguồn của cấp phân công thật, phân biệt với kết quả dự kiến.
- Tạo hồ sơ từ một quan sát, gắn phạm vi/bản dựng/bằng chứng.
- Chuyển cho đúng nhóm và xác nhận nhóm đã nhận.
- Nhận biết trường hợp cần thêm bằng chứng thay vì tự chạy lại.
- Viết cập nhật trạng thái mà không khẳng định nguyên nhân chưa được chứng minh.

Diễn tập là bằng chứng năng lực ở tình huống đã chọn. Không biến một lần làm mẫu thành chứng nhận mọi kỹ năng hoặc mọi sự cố đã được bao phủ.

## 5. Tiếp nhận và phân loại vấn đề sau triển khai

### 5.1. Đừng gọi mọi yêu cầu là cùng một loại

Bài dùng các cách phân biệt thực hành sau; nhãn trong công cụ tùy tổ chức:

| Loại vấn đề | Ví dụ | Việc cần làm rõ |
|---|---|---|
| Sự cố đang ảnh hưởng vận hành | Phiếu hợp lệ không tới được người xử lý | Tác động hiện tại, phạm vi, cách khôi phục và điều phối |
| Phát hiện sai so với yêu cầu | Đúng 20 triệu chọn trưởng bộ phận | Căn cứ, dữ kiện, bản và kết quả thực tế |
| Câu hỏi/hỗ trợ sử dụng | Người dùng chưa biết xem phiếu đã trả ở đâu | Hướng dẫn đúng phạm vi, xem có thiếu thiết kế/tài liệu không |
| Thiếu quyền hoặc cấu hình | Nhóm nhận không xem được hàng đợi cần hỗ trợ | Kỳ vọng quyền và người có trách nhiệm xử lý |
| Vấn đề dữ liệu chưa rõ | Không biết sự kiện chưa tới hay chưa xảy ra | Nguồn đối chiếu và mức bao phủ |
| Đề xuất thay đổi | Muốn thêm nhánh phê duyệt chưa có nguồn | Phân tích yêu cầu/tác động theo cơ chế thay đổi |
| Điều tra nguyên nhân sâu | Nhiều lần tái diễn cùng triệu chứng | Giữ liên kết sự cố và việc phòng ngừa |

Một sự cố có thể liên kết với một lỗi, nhưng đóng sự cố và đóng lỗi là hai quyết định khác phạm vi. Có thể khôi phục dịch vụ bằng biện pháp tạm trong khi sửa lỗi lâu dài còn mở. Cũng có thể sửa một lỗi nhưng vẫn còn giao dịch chịu ảnh hưởng cần xử lý.

### 5.2. Hồ sơ tối thiểu để bắt đầu xử lý

Không nên chờ đủ nguyên nhân gốc mới ghi nhận. Có thể bắt đầu từ quan sát:

| Mục | Nội dung có ích |
|---|---|
| Định danh | Mã hồ sơ; đối tượng hoặc mã liên quan được phép sử dụng |
| Phát hiện | Ai/nguồn nào thấy; lúc nào ghi nhận |
| Phạm vi | Chức năng, nhóm đối tượng, đường sử dụng, môi trường/bộ phiên bản |
| Dữ kiện đầu | Những gì cần để hiểu tình huống và tái tạo phù hợp |
| Mong đợi | Quy tắc/yêu cầu làm căn cứ, hoặc câu hỏi nếu chưa rõ |
| Quan sát | Kết quả thực tế và nguồn bằng chứng |
| Tác động | Công việc nào không tiếp tục được hoặc đang sai; biết tới đâu |
| Tình trạng | Đang ảnh hưởng, đã giảm tác động, đang xác minh hay trạng thái phù hợp |
| Chủ xử lý | Người/nhóm đang giữ việc và đã xác nhận nhận |
| Việc tiếp | Hành động, người thực hiện, phụ thuộc và cách cập nhật theo cơ chế thực tế |
| Liên kết | Triển khai/thay đổi, hồ sơ trùng, lỗi hoặc đầu việc tiếp theo |

Nếu chưa biết phạm vi đầy đủ, ghi “đã xác minh ảnh hưởng các đối tượng này; phần còn lại đang xác minh”. Không tự ghi “chỉ một phiếu” từ một báo cáo đơn lẻ.

### 5.3. Mức tác động và thứ tự xử lý cần có căn cứ

Có thể xem:

- Công việc nào bị dừng hoặc làm sai.
- Có tác động không thể tự thu hồi hoặc nguy cơ lặp lại không.
- Số đối tượng/người dùng đã xác minh, phần chưa biết.
- Tác động tài chính, dữ liệu, trách nhiệm xử lý hoặc kỳ chốt nếu có nguồn.
- Có cách tiếp tục công việc được phép và đã kiểm chứng không.
- Có phụ thuộc làm vấn đề lan sang nơi khác không.

Nhãn mức độ và mục tiêu thời gian phải theo cơ chế thực tế. Bài không tự đặt P1/P2, số phút phản hồi hoặc SLA. Số báo cáo nhiều không tự đồng nghĩa nhiều sự cố; một báo cáo vẫn có thể chỉ ra tác động lớn.

### 5.4. “Sau triển khai” là mối liên hệ thời gian, chưa phải nguyên nhân

Cần ghi bản và mốc chuyển đổi để điều tra, nhưng không khẳng định mọi vấn đề sau đó do bản mới:

- Có thể dữ liệu đã sai từ trước.
- Có thể cấu hình mới tạo hành vi khác.
- Có thể sự kiện cũ tới muộn.
- Có thể hành vi đúng nhưng hướng dẫn chưa rõ.
- Có thể bản mới tạo lỗi thật.

Giữ riêng **quan sát**, **giả thuyết** và **kết luận nguyên nhân**. Nếu chưa có bằng chứng trước/sau hoặc đường tác động, ghi chưa xác minh nguyên nhân.

## 6. Theo dõi một sự cố từ tiếp nhận tới kết quả

### 6.1. Luồng logic mẫu

```text
Phát hiện / báo cáo
        |
        v
Ghi hồ sơ + đánh giá tác động ban đầu
        |
        v
Phân tuyến + xác nhận nhận việc
        |
        v
Điều phối / giảm tác động theo quyền
        |
        v
Kiểm chứng công việc và dữ liệu liên quan
        |
        v
Khôi phục được xác nhận theo phạm vi
        |
        +----> Sửa lỗi / điều tra / việc phòng ngừa còn lại
        |
        v
Đóng theo điều kiện thực tế + bàn giao phần tiếp tục
```

Đây là logic công việc, không bắt buộc công cụ dùng đúng từng trạng thái. Có thể cập nhật phạm vi và quay lại kiểm tra khi có dữ kiện mới.

### 6.2. Giao việc phải đi kèm xác nhận nhận

“Đã gửi sang nhóm B” chưa chứng minh B đang xử lý. Cần biết:

- Nhóm nhận đã tiếp nhận chưa.
- Họ hiểu phạm vi và việc cần làm chưa.
- Có đủ bằng chứng/quyền để tiếp tục không.
- Ai giữ điều phối trong lúc chờ.
- Nếu không nhận hoặc không đúng phần, vấn đề chuyển tới đâu theo cơ chế thực tế.

Không đổi chủ qua lại chỉ để đẩy khỏi danh sách của nhóm. Khi chuyển, tóm tắt điều đã biết, đã làm, kết quả, việc chưa xác minh và người đang chờ cập nhật.

### 6.3. Giảm tác động không được tạo thêm tác động không kiểm soát

Ví dụ biện pháp có thể được xem xét theo tình huống thực tế: chuyển công việc đúng nơi, dừng một đường gây tác động trùng, khôi phục cấu hình hoặc dùng quy trình tạm. Bài không tự cho phép các hành động đó.

Trước hành động cần biết:

- Điều kiện áp dụng và quyền quyết định.
- Đối tượng nào bị ảnh hưởng.
- Dữ kiện và tác động đã có.
- Cách nhận diện việc mới/lặp.
- Cách biết hành động đạt mục tiêu.
- Trường hợp phải dừng hoặc huy động thêm hỗ trợ.

Không chạy lại một yêu cầu chưa rõ đã có tác động hay chưa chỉ vì phản hồi ban đầu bị mất. Không xóa lịch sử giao sai để làm báo cáo sạch. Không đổi quy tắc nghiệp vụ để phù hợp với phần mềm.

### 6.4. Chuyển cấp là huy động đúng trách nhiệm

Chuyển cấp có thể cần khi:

| Tình huống | Nhu cầu |
|---|---|
| Vượt quyền xử lý của người đang giữ việc | Quyết định hoặc quyền phù hợp |
| Liên quan nhiều hệ/nhóm | Điều phối và nguồn lực liên ngành |
| Tác động đang mở rộng hoặc chưa kiểm soát | Đánh giá lại phạm vi và biện pháp |
| Bằng chứng cho thấy cần sửa dữ liệu/quay lại | Cơ chế quyết định và phương án có căn cứ |
| Không có xác nhận nhận việc | Giải quyết khoảng trống trách nhiệm |
| Quy tắc hoặc kỳ vọng mâu thuẫn/chưa rõ | Người xác nhận nghiệp vụ phù hợp |

Thời điểm và đường chuyển cấp theo cơ chế thực tế. Chuyển cấp không có nghĩa người gửi thôi giữ mọi trách nhiệm ngay tức thì; cần xác nhận ai đang điều phối và cập nhật.

### 6.5. Cập nhật theo điều đã biết

Một cập nhật có ích gồm:

```text
Đối tượng/phạm vi đã xác minh:
Tác động hiện tại:
Việc đã làm và kết quả quan sát:
Điều chưa biết hoặc đang kiểm chứng:
Chủ xử lý/phối hợp hiện tại:
Việc tiếp theo và căn cứ cho lần cập nhật:
Hướng dẫn tiếp tục công việc nếu đã được phép:
```

Không hứa giờ khôi phục khi chưa có căn cứ. Có thể nêu kế hoạch cập nhật theo cơ chế đã thống nhất mà không gọi đó là thời gian chắc chắn sửa xong.

Một người dùng có thể báo “phiếu biến mất”; báo cáo vận hành nên chuyển thành thông tin kiểm chứng được, chẳng hạn “chưa thấy phiếu X trong hàng đợi Y tại thời điểm quan sát; đang kiểm tra định danh, quyền và hệ chịu trách nhiệm”. Không tự kết luận đã xóa dữ liệu.

### 6.6. Dòng thời gian phải giữ đúng nghĩa

Có thể có các mốc khác nhau:

- Sự cố bắt đầu ảnh hưởng, nếu xác minh được.
- Phát hiện/báo cáo.
- Ghi nhận hồ sơ.
- Xác nhận nhận xử lý.
- Thực hiện biện pháp giảm tác động.
- Kiểm chứng khôi phục.
- Đóng hồ sơ theo điều kiện thực tế.

**Ví dụ giả lập, cùng ngày/cùng quy ước:**

| Mốc | Thời gian |
|---|---|
| Bắt đầu ảnh hưởng đã xác minh | 08:58 |
| Phát hiện | 09:02 |
| Xác nhận nhận xử lý | 09:07 |
| Biện pháp giảm tác động có kết quả quan sát | 09:17 |
| Khôi phục được kiểm chứng | 09:24 |

Theo các mốc này:

- Phát hiện tới xác nhận nhận: **5 phút**.
- Phát hiện tới giảm tác động: **15 phút**.
- Phát hiện tới khôi phục được kiểm chứng: **22 phút**.
- Bắt đầu ảnh hưởng tới khôi phục được kiểm chứng: **26 phút**.

Không thay các khoảng cho nhau hoặc gọi tất cả là “thời gian xử lý”. Nếu chưa biết mốc bắt đầu ảnh hưởng, không tự dùng mốc phát hiện làm mốc bắt đầu thực tế. Bài chưa có SLA nên không kết luận đạt hay vi phạm SLA.

## 7. Ví dụ chính: hỗ trợ luồng phê duyệt sau triển khai

### 7.1. Quy tắc cần được bàn giao nguyên nghĩa

Dữ kiện học tập:

1. **Tiền phải là số nguyên dương, kiểm tra trước tiên.**
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, **trả bổ sung trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ:
   - Dưới **20.000.000 đồng**: trưởng bộ phận.
   - Từ **20.000.000 đồng**, gồm đúng ngưỡng: giám đốc.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Không có danh mục chứng từ, nguồn xác nhận đầy đủ, ánh xạ cá nhân nhận việc, SLA hoặc quyền thay quy tắc trong dữ kiện. Người nhận cần biết chỗ nào phải làm rõ, không tự lấp khoảng trống bằng suy đoán.

### 7.2. Thẻ vận hành mẫu

| Mục | Nội dung để điền/xác minh |
|---|---|
| Quy trình | Kiểm tra tiền → kiểm tra chứng từ → chọn cấp khi đủ điều kiện |
| Điểm quan sát | Dữ kiện đầu, kết quả chọn cấp, bằng chứng phân công thật và lịch sử |
| Nguồn kỳ vọng | Quy tắc được cung cấp, không lấy kết quả hệ làm kỳ vọng |
| Đối tượng | Định danh phiếu nối được qua các bước; khóa thật cần xác minh |
| Dấu hiệu cần tiếp nhận | Bằng ngưỡng sai cấp, thiếu chứng từ vẫn chọn cấp, tiền không hợp lệ vẫn đi tiếp |
| Câu hỏi dữ liệu | Cùng phiếu/phiên bản không; kết quả dự kiến hay giao thật; bản sao hay sự kiện mới? |
| Giới hạn thao tác | Không tự đổi tiền/chứng từ, cấp giao đầu hoặc lịch sử để hợp thức hóa |
| Phối hợp | Người xác nhận nghiệp vụ, bên ứng dụng/dữ liệu/tích hợp theo phân công thực tế |
| Đóng vấn đề | Có bằng chứng công việc phù hợp, phần chịu ảnh hưởng được xử lý/tiếp nhận theo điều kiện thực tế |

Thẻ không thay tài liệu kỹ thuật, nhưng giúp người tiếp nhận không kết luận chỉ từ một ảnh màn hình.

### 7.3. Hồ sơ sự cố giả lập

Người dùng báo phiếu **AP-20** đủ chứng từ trong mẫu, tiền nguyên dương **20.000.000 VND**, được giao trưởng bộ phận. Trong ví dụ có bằng chứng xác minh đó là **cấp giao đầu thực tế**, không chỉ nhãn chọn thử.

Hồ sơ có thể ghi:

| Mục | Nội dung giả lập |
|---|---|
| Quan sát | AP-20 giao đầu trưởng bộ phận |
| Mong đợi | Giám đốc, căn cứ từ 20 triệu khi hợp lệ/đủ chứng từ |
| Tác động đã biết | Phiếu đang ở cấp không phù hợp nguồn |
| Chưa biết | Phạm vi phiếu khác, nguyên nhân và cấu hình/đường gọi liên quan |
| Liên hệ triển khai | Ghi bộ phiên bản và mốc thật nếu có; chưa tự kết luận do triển khai |
| Việc tiếp | Xác minh phạm vi, nguồn và tác động; điều phối xử lý theo quyền |

Không sửa hồ sơ thành “AP-20 đã giao giám đốc” khi sau đó chuyển lại đúng. Lịch sử sai cấp đầu còn có ý nghĩa đối soát và đo lường.

### 7.4. Khi đã chuyển lại đúng cấp

Giả sử có bằng chứng trong ví dụ rằng AP-20 đã được chuyển đúng theo cơ chế được phép và công việc tiếp tục. Cần tách:

- Tác động hiện tại của AP-20 đã giảm/được khôi phục trong phạm vi nào.
- Quy tắc chọn cấp của hệ đã được sửa hay chưa.
- Những phiếu khác có chịu ảnh hưởng không.
- Lỗi phần mềm hoặc cấu hình đã có bằng chứng xác nhận sửa không.
- Dữ liệu lịch sử/báo cáo có giữ đúng không.

Một phiếu xử lý lại đúng chưa chứng minh lỗi không tái diễn. Ngược lại, sửa logic cho giao dịch mới chưa tự xử lý mọi phiếu đã giao sai.

### 7.5. Một phát hiện khác: thiếu chứng từ vẫn được chọn cấp

Tiền hợp lệ nhưng thiếu chứng từ mà vẫn chọn giám đốc là hành vi trái thứ tự nguồn, dù số tiền từ 20 triệu. Không giải quyết bằng cách đổi nhánh ngưỡng.

Nếu chưa biết nó do triển khai mới tạo ra hay đã có từ trước, ghi phát hiện hiện tại và điều tra liên quan. Không buộc nó thành cùng lỗi AP-20 chỉ vì cùng luồng; cũng không tách mất mối liên hệ nếu có cùng thành phần gây tác động.

## 8. Kiểm chứng khôi phục và theo dõi phần chưa xong

### 8.1. “Đã xử lý” cần nói xử lý phần nào

| Kết quả | Ý nghĩa | Phần có thể còn lại |
|---|---|---|
| Có biện pháp tạm | Giảm tác động trong điều kiện cụ thể | Lỗi gốc, chi phí thao tác, rủi ro tái diễn |
| Giao dịch bị ảnh hưởng đã tiếp tục đúng | Khôi phục cho tập đã xác minh | Những đối tượng chưa tìm hết hoặc nguyên nhân hệ thống |
| Bản sửa đã được triển khai | Có thay đổi kỹ thuật | Xác nhận sửa, hồi quy và dữ liệu cũ |
| Ca xác nhận đạt | Hành vi lỗi không tái hiện trong ca phù hợp | Nhánh/điểm nối khác và phần dữ liệu chịu ảnh hưởng |
| Theo dõi sau sửa chưa thấy tái diễn trong phạm vi | Có thêm bằng chứng quan sát | Không phải cam kết không bao giờ tái diễn |
| Sự cố được đóng theo điều kiện thực tế | Hồ sơ đã đáp ứng điều kiện đóng trong phạm vi | Đầu việc phòng ngừa hoặc thay đổi còn mở nếu đã giao rõ |

Không dùng một kết quả thay mọi kết quả còn lại. Việc đóng cần phù hợp cơ chế quản lý thực tế, không phải một quy tắc chung tự đặt trong bài.

### 8.2. Câu hỏi trước khi đề nghị đóng

- Công việc người dùng đã được kiểm chứng tiếp tục đúng trong phạm vi nào?
- Nguồn và tác động liên quan đã được đối chiếu chưa?
- Những đối tượng đã chịu ảnh hưởng được xử lý tới đâu?
- Có phần chưa biết hoặc chưa thể kiểm tra không?
- Biện pháp tạm còn áp dụng không; ai giữ và điều kiện dừng là gì?
- Lỗi, điều tra nguyên nhân hoặc việc phòng ngừa còn lại có chủ nhận rõ không?
- Người cần biết đã nhận thông tin theo cơ chế thực tế chưa?
- Nếu tái diễn hoặc có bằng chứng mới, hồ sơ được mở lại/liên kết thế nào?

Bài không đặt số giờ “không lỗi” làm điều kiện mặc định. Nếu nhóm có thời gian quan sát hoặc tiêu chí đóng, phải có định nghĩa, phạm vi và nguồn.

### 8.3. Chuyển việc còn tồn mà không làm mất dấu

Ví dụ bảng bàn giao:

| Đầu việc | Tình trạng | Chủ nhận/tiếp nhận | Bằng chứng/việc tiếp | Liên kết |
|---|---|---|---|---|
| Điều tra phạm vi sai cấp | Chưa bao phủ hết tập cần kiểm tra | Điền theo xác nhận thực tế | Mở rộng đối soát theo căn cứ | Sự cố và lỗi liên quan |
| Biện pháp tạm | Đang dùng trong phạm vi được phép | Người giữ biện pháp | Điều kiện kiểm tra, chấm dứt/thay thế | Quyết định áp dụng |
| Sửa logic | Đang thực hiện/chưa kiểm chứng | Nhóm được giao | Nhận diện bản và kiểm tra phù hợp | Lỗi/thay đổi |
| Cập nhật hướng dẫn | Chưa phản ánh bài học mới | Người nhận tài liệu | Nội dung, phiên bản và người xác nhận | Hồ sơ bàn giao |
| Kiểm tra báo cáo | Cần xác minh lịch sử/mẫu số | Người giữ phép đo | Đối chiếu dữ liệu và định nghĩa | Bằng chứng chỉ số |

Không xóa việc chưa xong khi kết thúc hỗ trợ tăng cường. Có thể chuyển sang luồng quản lý phù hợp nếu điều kiện thực tế cho phép, nhưng phải giữ người nhận, trạng thái và liên kết.

### 8.4. Phân tích sau sự cố cần tạo việc có thể kiểm chứng

Một bản ghi học tập có thể nêu:

- Diễn biến và tác động đã xác minh.
- Điều gì giúp phát hiện hoặc khôi phục.
- Bằng chứng nguyên nhân và phần còn là giả thuyết.
- Khoảng trống về quan sát, hướng dẫn, quyền, điều phối hoặc thiết kế.
- Hành động cải tiến, người nhận và cách biết đã hoàn tất.

Tránh chỉ viết “cẩn thận hơn” hoặc quy lỗi cá nhân từ một hành động đơn lẻ. Nếu hướng dẫn không nói cách nhận diện yêu cầu đã có tác động, cần cải thiện khả năng đó thay vì chỉ nhắc người vận hành không chạy nhầm.

Việc học sau sự cố không thay công việc giảm tác động đang cần. Ngược lại, giảm tác động xong cũng chưa làm các hành động phòng ngừa tự hoàn tất.

## 9. Theo dõi sau triển khai theo công việc, dữ liệu và chỉ số

### 9.1. Quan sát khả năng người dùng hoàn thành việc

Một trang đăng nhập hoạt động chưa chứng minh phiếu tới đúng cấp. Một API trả thành công chưa tự chứng minh tác động nghiệp vụ hoặc báo cáo đã đúng.

Có thể xem các lớp phù hợp với phạm vi:

| Lớp quan sát | Câu hỏi |
|---|---|
| Tiếp cận | Đúng người có thể vào công việc cần làm không? |
| Thực hiện | Người dùng có gửi, xử lý hoặc tiếp tục công việc đúng không? |
| Quy tắc | Các điều kiện/nhánh nghiệp vụ có được giữ? |
| Điểm nối | Dữ liệu và tác động giữa các hệ có tới đúng nơi không? |
| Lịch sử | Truy được hành động, nguồn và thứ tự phù hợp không? |
| Tập đang dở | Công việc chưa hoàn tất nằm ở đâu, ai giữ? |
| Chỉ số | Mẫu số, mốc đo, nguồn và dữ kiện chưa biết có còn đúng nghĩa không? |

Chọn nguồn quan sát và mức bao phủ theo rủi ro. Không khẳng định không có sự cố chỉ vì kênh người dùng chưa báo; có thể thiếu quan sát hoặc người dùng chưa đi qua nhánh liên quan.

AWS đề nghị thống nhất thông tin cần theo dõi sau chuyển đổi với các bên liên quan và chọn thời gian hỗ trợ phù hợp với công việc. Bài dùng điểm này để nhấn mạnh quan sát cần gắn với phạm vi vận hành, thay vì một số ngày hoặc một bảng đo áp dụng chung. [AWS Prescriptive Guidance — Post-cutover stage](https://docs.aws.amazon.com/prescriptive-guidance/latest/best-practices-migration-cutover/post-cutover-stage.html).

### 9.2. Tỷ lệ sai cấp và thời gian chờ trong tình huống mẫu

Để bàn giao phép đo rõ ràng, bài dùng định nghĩa:

**Tỷ lệ sai cấp lần đầu**

- Mẫu số: phiếu tiền nguyên dương, đã xác nhận đủ chứng từ, có cấp giao đầu thực tế đã xác minh.
- Tử số: phiếu trong mẫu số có cấp giao đầu khác cấp đúng theo quy tắc.
- Giữ lỗi đầu sau khi chuyển đúng.
- Tiền không hợp lệ hoặc thiếu chứng từ nhưng đã được chọn/giao cấp báo riêng.
- Mẫu số 0 không phải tỷ lệ 0%.

**Thời gian chờ**

- Chờ hoàn tất = người nhận đầu bắt đầu xử lý − phân công lần đầu.
- Đã xác nhận chưa bắt đầu tại mốc chốt: báo tuổi chờ mở riêng.
- Chưa xác minh được bắt đầu hay chưa: báo chưa xác định, không gán 0.
- Mốc đúng cấp bắt đầu sau chuyển lại cần phép đo riêng nếu sử dụng.

Định nghĩa cần được thống nhất khi dùng thực tế. Không lấy nó làm SLA hoặc mục tiêu chưa được cung cấp.

### 9.3. Bộ dữ liệu bàn giao phép đo

**Giả lập, cùng ngày/cùng quy ước, mốc chốt 10:00.** Các cấp giao đầu trong bảng đều đã xác minh trong tình huống mẫu.

| Phiếu | Tiền VND | Chứng từ | Cấp giao đầu | Giao đầu | Người nhận đầu bắt đầu |
|---|---:|---|---|---|---|
| O01 | 19.999.999 | Đủ | Trưởng bộ phận | 09:00 | 09:09 |
| O02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:10 | 09:13 |
| O03 | 30.000.000 | Đủ | Giám đốc | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| O04 | 5.000.000 | Đủ | Trưởng bộ phận | 09:30 | Chưa xác minh |
| O05 | 25.000.000 | Thiếu | Giám đốc | 09:10 | 09:15 |
| O06 | 0 | Đủ | Trưởng bộ phận | 09:15 | 09:20 |

Kết quả:

- O01–O04: mẫu số **4**.
- O02 sai cấp đầu: **1/4 = 25%**.
- O05/O06 báo riêng vi phạm điều kiện.
- Chờ hoàn tất O01 **9 phút**, O02 **3 phút**; trung bình **6 phút trên 2 phiếu**.
- O03 tuổi chờ mở **40 phút**.
- O04 chưa xác định.

Nếu O02 chuyển đúng sau đó, vẫn giữ sai cấp đầu. Nếu các phiếu có bản sao ở hai hệ, không đếm thành hai phiếu. Nếu thiếu mốc O04, người nhận cần biết cách xác minh hoặc giữ trạng thái chưa biết, không “sửa số” để đủ báo cáo.

### 9.4. Ví dụ chuyển lại và ba khoảng thời gian

Giả sử riêng cho O02: giao đầu **09:10**, người nhận đầu sai cấp bắt đầu **09:13**, giao lại **09:18**, người đúng cấp bắt đầu **09:26**.

- Chờ người nhận đầu: **3 phút**.
- Từ giao đầu tới đúng cấp bắt đầu: **16 phút**.
- Từ giao lại tới đúng cấp bắt đầu: **8 phút**.

Không thay 3 bằng 16 hoặc 8 mà vẫn giữ nguyên tên chỉ số. Nếu muốn theo dõi tổn thất do chuyển lại, có thể đề xuất phép đo riêng với nguồn và định nghĩa rõ.

Không có SLA hoặc kết quả duyệt cuối trong dữ kiện. Không kết luận mọi phiếu đã hoàn tất, đạt SLA hoặc hệ mới đã giảm chờ chỉ từ bảng này.

### 9.5. Chỉ số sự cố cũng cần định nghĩa

Số hồ sơ không nhất thiết là số sự cố duy nhất. Nhiều người có thể báo cùng một vấn đề; một hồ sơ ban đầu cũng có thể phát hiện nhiều vấn đề khác nhau.

Nếu báo cáo:

- Số sự cố mở: cần phạm vi và quy tắc liên kết/đếm.
- Thời gian nhận xử lý: cần mốc đầu/cuối và cách xử lý thiếu mốc.
- Thời gian khôi phục: cần định nghĩa khôi phục và nguồn xác nhận.
- Tái diễn: cần căn cứ nhận diện, không chỉ nhãn giống nhau.
- Việc phòng ngừa quá hạn: cần hạn đã có nguồn, không tự đặt.

Tránh gộp “đóng nhanh” với “giải quyết tốt” khi hồ sơ được đóng bằng cách chuyển sang nơi khác mà chưa có tiếp nhận.

## 10. Tình huống độc lập để bàn giao đúng trách nhiệm

### 10.1. Hoàn tiền: người hỗ trợ phải biết khi nào chưa được thử lại

Dữ kiện riêng:

- Đơn **900.000 đồng**.
- Hai yêu cầu hoàn riêng **300.000** và **200.000 đồng**.
- Yêu cầu thứ hai được truyền hai lần.

Tổng hoàn nghiệp vụ duy nhất **500.000 đồng**, còn **400.000 đồng**. Truyền lặp không tạo yêu cầu hoàn thứ ba.

Hồ sơ bàn giao cần giúp người nhận phân biệt:

| Dữ kiện | Ý nghĩa |
|---|---|
| Lần truyền | Có thể nhiều lần cho một ý định nghiệp vụ |
| Yêu cầu hoàn riêng | Không được gộp chỉ vì cùng số tiền |
| Tác động hoàn thật | Cần nguồn kiểm chứng phù hợp |
| Trạng thái chưa xác minh | Chưa cho phép tự coi thất bại hoặc thành công |
| Hệ/chủ tiếp tục | Phải biết ai được xử lý phần đang dở |

Nếu người dùng báo mất phản hồi, không tự gửi một yêu cầu mới để “thử cho chắc”. Cần nhận diện ý định, trạng thái/tác động và quyền xử lý theo cơ chế thực tế.

Ba dòng log truyền không tự là ba khoản hoàn; màn hình hiển thị 500.000 cũng chưa tự chứng minh bên ngoài không có tác động trùng. Không dùng SUM(DISTINCT số tiền) làm cơ chế nhận diện; dữ kiện chưa cho khóa kỹ thuật hoặc hợp đồng thử lại của hoàn tiền.

### 10.2. Giao hàng: hồ sơ phải giữ đủ khóa

Dữ kiện riêng: sự kiện API có thể **sai thứ tự, gửi trùng hoặc thất lạc**, đối soát theo **mã vận đơn + mã sự kiện**.

Người vận hành cần biết:

- Khóa ghép và nguồn đối soát.
- Mức tiếp nhận/áp dụng đã bao phủ tới đâu.
- Sự kiện nào đã thấy, chưa thấy hoặc cùng khóa khác nội dung.
- Cách xử lý theo quy tắc trạng thái/thứ tự được xác nhận.
- Ai nhận việc nếu cần phối hợp bên gửi/nhận hoặc xác minh dữ liệu.

Không gộp hai vận đơn chỉ vì cùng mã sự kiện. Không tự chọn bản nhận sau làm trạng thái đúng: sự kiện tới muộn có thể là sự kiện nghiệp vụ cũ. Không kết luận sự kiện chưa xảy ra chỉ vì chưa thấy ở đích.

Bài chưa cung cấp dãy trạng thái, số thứ tự hoặc cơ chế phát lại; hướng dẫn bàn giao cần nêu phần thiếu thay vì tự thêm quy tắc.

### 10.3. Hai phương án CRM: bàn giao phạm vi đã chọn, giữ câu hỏi chưa giải quyết

Fit-Gap có **hai phương án CRM**. Dữ kiện không cho biết phương án nào thắng hoặc có thực sự triển khai hay chưa. Không tự viết lịch sử một CRM đã được chọn.

Nếu một phương án được triển khai theo giả định học tập, hồ sơ hỗ trợ cần nêu công việc đích, quyền, dữ liệu, tích hợp, giới hạn và điểm chưa đáp ứng. Kết quả Fit-Gap không thay tài liệu vận hành; một Gap đã biết cũng không được biến mất khỏi hồ sơ chỉ vì dự án chuyển sang hỗ trợ.

### 10.4. Ba hồ sơ nhà cung cấp: giữ căn cứ sàng lọc

Bài nhà cung cấp có **ba hồ sơ độc lập với hai CRM**; bên **chưa chứng minh đủ điều kiện phải bị loại trước chấm điểm**.

Nếu vận hành một công cụ hỗ trợ đánh giá, người nhận cần biết nguồn bằng chứng, phiên bản điều kiện/tiêu chí, kết quả sàng lọc và quyền thay đổi. Ô trống không tự là đã đạt; điểm cao không bù điều kiện chưa chứng minh.

Một báo cáo “không chấm được hồ sơ” có thể là hành vi đúng nếu hồ sơ chưa đủ điều kiện. Cần đối chiếu nguồn trước khi gọi lỗi hoặc mở quyền để cho chấm. Nếu có cơ chế bổ sung, cần xác minh hoàn tất trước chấm theo phạm vi thực tế.

Không trộn ba hồ sơ với hai CRM, và không dùng khóa sự kiện giao hàng để định danh các hồ sơ này.

## 11. Bài tập thực hành

Các tình huống sau là giả lập độc lập. Hãy làm trước khi xem mục 12.

### Bài 1. Kiểm tra bàn giao có đủ để nhận trách nhiệm chưa?

Một nhóm dự kiến bàn giao luồng phê duyệt cho vận hành. Bộ hồ sơ hiện có:

- Tài liệu quy trình nói tiền hợp lệ thiếu chứng từ phải trả bổ sung trước chọn cấp.
- Có bản ứng dụng và cấu hình được ghi trong phiếu triển khai.
- Có một video hướng dẫn xử lý màn hình.
- Chưa có xác nhận bên vận hành truy cập báo cáo phân công.
- Chưa có danh sách phiếu đang mở và người giữ từng phiếu.
- Chưa rõ khi người dùng báo yêu cầu đã gửi nhưng chưa có phản hồi thì tra nguồn nào.
- Một lỗi cấp giao đầu tại đúng 20.000.000 VND đã được chuyển đúng sau đó, nhưng hồ sơ chỉ ghi trạng thái cuối là “đã xử lý”.

Hãy:

1. Nêu ít nhất sáu khoảng trống cần xử lý trước khi gọi là bàn giao trách nhiệm hoàn tất.
2. Phân biệt khoảng trống về tài liệu/quyền, dữ liệu/công việc và lịch sử bằng chứng.
3. Viết hai câu hỏi để kiểm chứng bên nhận đã có thể tiếp nhận thực tế.
4. Có được xóa lỗi cấp giao đầu vì hiện tại đã đúng không?

### Bài 2. Phân tuyến sự cố và cập nhật có căn cứ

Người dùng báo: “Phiếu AP-20 mất khỏi danh sách”. Dữ kiện ban đầu:

- Tiền nguyên dương 20.000.000 VND, chứng từ đầy đủ trong mẫu.
- Hệ ghi nhận kết quả chọn giám đốc.
- Chưa xác minh được cấp phân công thật.
- Người dùng thuộc nhóm đã chuyển sang hệ mới trong tuần này.
- Một người khác đã báo cùng triệu chứng nhưng chưa có mã phiếu.
- Đội dữ liệu nói bản sao lịch sử tới hệ mới có thể chậm; chưa xác minh mức bao phủ.
- Chưa có bằng chứng phiếu bị xóa.

Hãy:

1. Viết một hồ sơ ban đầu gồm quan sát, tác động đã biết, điều chưa biết và bước tiếp theo.
2. Xác định đầu mối cần phối hợp; không tự gán chức danh cụ thể ngoài công việc cần có.
3. Viết một cập nhật ngắn cho người dùng mà không khẳng định phiếu đã bị xóa.
4. Nêu điều kiện để chuyển cấp nếu không xác định được hệ đang giữ trách nhiệm.
5. Có được cho người dùng gửi lại phiếu ngay không? Hãy nêu dữ kiện cần biết trước.

### Bài 3. Dòng thời gian và trạng thái sự cố

Dữ liệu giả lập:

| Mốc | Thời gian |
|---|---|
| Bắt đầu ảnh hưởng đã xác minh | 08:58 |
| Người dùng báo | 09:02 |
| Hồ sơ được ghi | 09:04 |
| Nhóm xử lý xác nhận nhận | 09:07 |
| Biện pháp tạm có kết quả quan sát | 09:17 |
| Công việc AP-20 được kiểm chứng tiếp tục | 09:24 |
| Nguyên nhân sâu còn điều tra | Chưa có |

Hãy:

1. Tính thời gian từ báo tới nhận xử lý, báo tới giảm tác động, báo tới khôi phục công việc và bắt đầu ảnh hưởng tới khôi phục công việc.
2. Nêu mốc nào không được gọi là thời gian khôi phục trong bảng này.
3. Viết trạng thái cập nhật nếu công việc đã tiếp tục nhưng điều tra nguyên nhân chưa xong.
4. Có thể đóng mọi lỗi liên quan chỉ vì AP-20 tiếp tục được không?

### Bài 4. Bảo vệ phép đo và lịch sử

Dùng bảng O01–O06 và định nghĩa mục 9. Một báo cáo bàn giao đề xuất:

- Đếm bản ghi ở Cũ và bản sao ở Mới thành 12 phiếu.
- Ghi tỷ lệ sai cấp 0% vì O02 đã chuyển đúng.
- Tính trung bình chờ gồm cả O03 tuổi chờ mở.
- Gán O04 chờ 0 phút.
- Ghi giờ sao chép vào Mới làm giờ phân công.

Hãy sửa báo cáo:

1. Mẫu số, tử số, tỷ lệ sai cấp đầu.
2. Chờ hoàn tất trung bình, tuổi chờ mở và chưa xác định.
3. Nêu tác hại của từng thay đổi đề xuất.
4. Nêu một câu giới hạn kết luận sau khi bàn giao phép đo.

### Bài 5. Bốn tình huống độc lập

**a. Hoàn tiền.** Đơn 900.000 đồng có hai yêu cầu riêng 300.000 và 200.000 đồng; yêu cầu thứ hai truyền hai lần. Một người trực đề nghị “thấy mất phản hồi thì gửi lại cả yêu cầu thứ hai”. Hãy nêu thông tin cần xác minh trước hành động và kết quả nghiệp vụ cần giữ.

**b. Giao hàng.** API nhận sự kiện sai thứ tự, trùng hoặc thất lạc; khóa là mã vận đơn + mã sự kiện. Nhóm hỗ trợ muốn “lấy sự kiện đến sau cùng làm trạng thái cuối” mà chưa có tài liệu quy tắc trạng thái. Hãy nêu vì sao chưa thể ghi hướng dẫn như vậy và ba dữ kiện cần làm rõ.

**c. CRM.** Fit-Gap cho hai phương án CRM đã có bảng so sánh, nhưng chưa có quyết định chọn phương án. Người dùng hỏi hỗ trợ CRM nào sau triển khai. Hãy nêu cách trả lời có căn cứ.

**d. Nhà cung cấp.** Hồ sơ C chưa chứng minh điều kiện bắt buộc nhưng có điểm dự kiến cao. Người vận hành muốn mở quyền để chấm cho đủ báo cáo. Hãy nêu cách xử lý và bằng chứng cần giữ.

## 12. Gợi ý tự đối chiếu

### Bài 1

Khoảng trống có thể gồm:

- Chưa xác nhận bên vận hành truy cập và sử dụng được báo cáo phân công.
- Chưa có danh sách phiếu đang mở, trạng thái, người giữ và cách tiếp tục.
- Chưa có nguồn tra yêu cầu đã gửi/chưa phản hồi, định danh và cách tránh gửi trùng.
- Video màn hình chưa thay hướng dẫn quy tắc, điều kiện, ngoại lệ và giới hạn thao tác.
- Chưa có đầu mối tiếp nhận, phân tuyến và chuyển cấp cho từng nhóm vấn đề.
- Chưa có cách xác minh hoặc truy cập dữ liệu lịch sử cần cho đo lường.
- Trạng thái cuối của lỗi cấp giao đầu đã che lịch sử sai; cần giữ quan sát và việc chuyển đúng.
- Chưa có bằng chứng bàn giao cấu hình, quyền, phiên bản và các điểm tích hợp liên quan.
- Chưa có việc còn mở, chủ nhận và điều kiện đóng/đánh giá lại.

Câu hỏi kiểm chứng có thể là:

- “Khi nhận phiếu AP-20 có đúng ngưỡng, anh/chị tìm được nguồn quy tắc, cấp giao đầu và bước cần làm tiếp ở đâu?”
- “Nếu người dùng báo đã gửi nhưng chưa có phản hồi, anh/chị tra định danh và trạng thái nào trước khi quyết định có thử lại?”

Không xóa lỗi cấp giao đầu. Việc chuyển đúng là một sự kiện sau đó; lịch sử sai vẫn cần cho đối soát, phép đo và đánh giá tác động. Có thể đóng một phần công việc theo điều kiện thực tế nhưng phải liên kết phần còn lại.

### Bài 2

Một hồ sơ ban đầu có thể viết:

- **Quan sát:** AP-20 được người dùng báo không thấy trong danh sách; hệ tính ra cấp giám đốc; chưa có bằng chứng cấp phân công thật hoặc bị xóa.
- **Tác động đã biết:** Người dùng chưa tiếp tục được công việc trong danh sách đang xem; phạm vi các phiếu khác chưa xác minh.
- **Điều chưa biết:** Hệ đang giữ trách nhiệm, trạng thái/lịch sử tại hai bên, mức bao phủ bản sao, có phân công thật hay không, báo cáo trùng thuộc cùng sự cố hay không.
- **Bước tiếp:** Nối AP-20 và báo cáo tương tự bằng định danh được phép; kiểm tra nguồn phân công/lịch sử, mốc đồng bộ và quyền; điều phối nhóm ứng dụng/dữ liệu/nghiệp vụ theo phạm vi.

Đầu mối công việc cần có gồm tiếp nhận/điều phối, xử lý ứng dụng, xác minh dữ liệu và xác nhận nghiệp vụ. Bên nhận cụ thể do cơ chế thực tế chỉ định; không tự gán chỉ vì một nhóm xuất hiện trong câu chuyện.

Cập nhật người dùng có thể là:

> Chúng tôi đã ghi nhận AP-20 không xuất hiện trong danh sách của anh/chị và đang kiểm tra trạng thái, nguồn phân công cùng mức đồng bộ của phiếu. Hiện chưa có bằng chứng kết luận phiếu bị xóa. Vui lòng giữ lại mã phiếu và chưa gửi lại cho tới khi xác minh trạng thái để tránh tạo yêu cầu trùng; chúng tôi sẽ cập nhật theo kênh hỗ trợ đã được chỉ định.

Nếu người dùng không thể tiếp tục công việc, cần xem cơ chế xử lý tạm đã được phép chưa; không tự hứa một thời điểm xử lý.

Có thể chuyển cấp khi không xác định được hệ/chủ trách nhiệm sau khi đã kiểm tra các nguồn phù hợp, khi tác động đang mở rộng, hoặc khi cần quyền/quyết định vượt người đang giữ việc. Chuyển cấp phải kèm tóm tắt và người điều phối hiện tại, không chỉ đổi nhóm.

Không cho gửi lại ngay khi chưa biết AP-20 đã được phân công, đã tạo tác động hoặc đang chờ đồng bộ. Cần định danh, trạng thái và quy tắc nhận diện yêu cầu lặp; nếu đã có tác động, gửi lại có thể tạo công việc thứ hai.

### Bài 3

- Báo 09:02 → nhận xử lý 09:07: **5 phút**.
- Báo 09:02 → biện pháp tạm có kết quả 09:17: **15 phút**.
- Báo 09:02 → công việc tiếp tục được kiểm chứng 09:24: **22 phút**.
- Bắt đầu ảnh hưởng 08:58 → công việc tiếp tục được kiểm chứng 09:24: **26 phút**.

Mốc 09:17 là kết quả giảm tác động, chưa nhất thiết là khôi phục công việc. Mốc 09:07 là xác nhận nhận xử lý, không phải khôi phục. Mốc 09:04 là ghi hồ sơ, không phải lúc sự cố bắt đầu.

Trạng thái có thể viết:

> AP-20 đã được kiểm chứng tiếp tục trong phạm vi dữ kiện hiện có sau biện pháp xử lý. Nguyên nhân sâu và khả năng ảnh hưởng tới các phiếu khác vẫn đang điều tra; sự cố vận hành có thể được chuyển sang trạng thái theo dõi/đóng theo cơ chế nhóm, còn đầu việc điều tra và phòng ngừa giữ liên kết và chủ nhận.

Tên trạng thái tùy công cụ. Không đóng mọi lỗi liên quan chỉ vì một phiếu tiếp tục; cần xem phạm vi, ca khác, nguyên nhân và việc còn mở.

### Bài 4

Kết quả đúng:

- Mẫu số: O01–O04, **4 phiếu nghiệp vụ duy nhất**.
- Tử số: O02, **1 phiếu**.
- Tỷ lệ sai cấp đầu: **1/4 = 25%**.
- Chờ hoàn tất: O01 **9 phút**, O02 **3 phút**; trung bình **6 phút trên 2 phiếu**.
- O03 tuổi chờ mở **40 phút** tại 10:00.
- O04 chưa xác định.
- O05/O06 báo riêng vi phạm điều kiện.

Tác hại của đề xuất:

- Đếm bản Cũ và Mới làm tăng mẫu số giả, đếm một phiếu hai lần.
- Loại O02 hoặc ghi tỷ lệ 0% xóa sai cấp đầu và làm mất lịch sử.
- Gộp O03 vào trung bình trộn dữ kiện đang mở với thời gian đã hoàn tất.
- Gán O04 bằng 0 biến thiếu bằng chứng thành thời gian biết.
- Dùng giờ sao chép thay giờ phân công làm sai mốc nghiệp vụ và phép đo chờ.

Câu giới hạn có thể là:

> Phép đo trên chỉ mô tả bốn phiếu nghiệp vụ trong mẫu, với cấp giao đầu và mốc bắt đầu đã xác minh theo từng trạng thái; không đủ để kết luận SLA, kết quả duyệt cuối hoặc tác động toàn bộ sau bàn giao.

### Bài 5

**a. Hoàn tiền**

Trước khi gửi lại, cần xác minh định danh yêu cầu thứ hai, lần truyền và tác động hoàn thật đã có/chưa có/chưa xác minh; hệ nào giữ quyền tiếp tục; nguồn đối chiếu và cách ngăn trùng. Kết quả cần giữ là hai khoản riêng, tổng duy nhất **500.000 đồng**, còn **400.000 đồng**. Mất phản hồi không tự là thất bại. Không dùng số tiền riêng để nhận diện lặp.

**b. Giao hàng**

Không thể lấy sự kiện tới sau cùng làm trạng thái cuối khi chưa có quy tắc thứ tự/trạng thái; sự kiện muộn có thể là sự kiện nghiệp vụ cũ, và sự kiện trùng không nhất thiết là mới. Cần làm rõ:

1. Mã sự kiện có thứ tự hoặc phiên bản nào không?
2. Quy tắc áp dụng trạng thái khi sự kiện tới muộn, thiếu hoặc cùng khóa khác nội dung là gì?
3. Nguồn nào và mốc nào xác nhận sự kiện đã nhận/áp dụng; xử lý phát lại/lỗi một phần ra sao?

Khóa đối soát vẫn là mã vận đơn + mã sự kiện; không bỏ mã vận đơn.

**c. CRM**

Có thể trả lời:

> Bảng Fit-Gap chỉ cho biết so sánh hai phương án trong phạm vi đánh giá; chưa có quyết định chọn phương án nên chưa thể xác định hồ sơ hỗ trợ cho một CRM đích. Vui lòng dùng quyết định/phiên bản được phê duyệt và đầu mối hiện tại để xác định phạm vi; trong lúc chờ, ghi câu hỏi chứ không tự suy ra phương án từ điểm số.

Không biến phương án “phù hợp hơn” thành đã triển khai.

**d. Nhà cung cấp**

C chưa chứng minh đủ điều kiện nên không được đưa vào chấm trong phạm vi này. Không mở quyền chỉ để đủ báo cáo. Cần giữ hồ sơ, căn cứ điều kiện, phiên bản tiêu chí, trạng thái chưa chứng minh và lý do bị loại trước điểm. Nếu có cơ chế bổ sung, phải xác minh hoàn tất trước khi chấm theo quyết định phù hợp. Điểm dự kiến cao không bù điều kiện bắt buộc.

## 13. Checklist bàn giao và theo dõi

- [ ] Phạm vi bàn giao, hệ/phiên bản và thời điểm hiệu lực đã rõ?
- [ ] Bên nhận có tài liệu, quyền, nguồn quan sát và đầu mối cần thiết?
- [ ] Công việc đang mở, yêu cầu tới trễ và dữ liệu chưa xác minh có danh sách?
- [ ] Quy tắc, nguồn chuẩn, hành vi thật và kết quả tính thử được tách?
- [ ] Ai tiếp nhận, ai điều phối, ai xử lý chuyên môn và ai xác nhận nghiệp vụ?
- [ ] Hồ sơ sự cố giữ định danh, tác động, bằng chứng, trạng thái và chủ xử lý?
- [ ] Phát hiện sau triển khai được tách khỏi kết luận nguyên nhân?
- [ ] Biện pháp tạm có điều kiện, quyền và cách kiểm chứng?
- [ ] Chuyển cấp có lý do, phạm vi và người điều phối rõ?
- [ ] Mốc nhận, giảm tác động, khôi phục và đóng có ý nghĩa riêng?
- [ ] Việc khôi phục không làm mất lịch sử hoặc tạo tác động trùng?
- [ ] Điều kiện đóng và phần phòng ngừa còn lại được ghi?
- [ ] Chỉ số giữ đúng mẫu số, mốc đo, dữ kiện chưa biết và đơn vị đếm?
- [ ] O05/O06 hoặc các vi phạm điều kiện được báo riêng?
- [ ] Người dùng biết tiếp tục công việc ở đâu khi có sự cố?
- [ ] Bên nhận xác nhận đã nhận trách nhiệm theo phạm vi?
- [ ] Có cách mở lại/liên kết khi có bằng chứng mới?
- [ ] Tài liệu, quyết định và cập nhật được lưu ở nơi người có trách nhiệm truy cập?

Checklist hỗ trợ chuẩn bị và rà soát; nó không tự tạo SLA, quy trình khẩn cấp hay quyền sửa dữ liệu.

## Tài liệu tham khảo

- [AWS Prescriptive Guidance — Preparing the organization for a large migration](https://docs.aws.amazon.com/prescriptive-guidance/latest/large-migration-intro-governance/preparing-organization.html): tham khảo mô hình hỗ trợ tăng cường, bàn giao vận hành và chuẩn bị runbook.
- [AWS Prescriptive Guidance — Post-cutover stage](https://docs.aws.amazon.com/prescriptive-guidance/latest/best-practices-migration-cutover/post-cutover-stage.html): tham khảo lựa chọn thông tin giám sát, truyền đạt kết quả và giai đoạn hỗ trợ sau chuyển.
- [Google SRE — Incident Management Guide](https://sre.google/resources/practices-and-processes/incident-management-guide/): tham khảo cách tách điều phối, xử lý, truyền thông và học sau sự cố.
- Quy tắc tiền/chứng từ, dữ kiện hoàn tiền, hai CRM, ba hồ sơ nhà cung cấp và khóa giao hàng là dữ kiện học tập được cung cấp cho module. Các mã phiếu, mốc thời gian, trạng thái và kết quả bổ sung trong bài là giả lập; không phải hồ sơ vận hành hoặc chính sách thực tế.
