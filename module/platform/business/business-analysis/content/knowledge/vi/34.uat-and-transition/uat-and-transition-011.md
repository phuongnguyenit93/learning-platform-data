# Lập kế hoạch vận hành song song và chọn nguồn dữ liệu chuẩn khi chuyển đổi

Vận hành song song giúp quan sát hệ thống mới trong khi công việc vẫn tiếp tục, nhưng cũng có thể tạo ra hai lần phân công, hai lần hoàn tiền hoặc hai báo cáo cùng nhận là đúng. Kế hoạch chuyển đổi phải trả lời được: **giao dịch nào do hệ nào xử lý, dữ liệu nào lấy ở đâu, tại thời điểm nào, và làm gì khi hai bên khác nhau**.

Bài học thuộc phạm vi Business Analysis: nối yêu cầu, quy trình To-Be, quy tắc nghiệp vụ, trách nhiệm hệ thống, dữ liệu đối soát và bằng chứng quyết định chuyển đổi. BA giúp làm rõ các lựa chọn và hệ quả; không tự quyết định kiến trúc, thẩm quyền nghiệp vụ hay cho phép sửa dữ liệu thật.

Các hệ “Cũ”, “Mới”, mã phiếu, mốc thời gian và kết quả bổ sung dưới đây đều là **giả lập để học**. Chúng không mô tả hệ thống đang hoạt động hay một kế hoạch đã được phê duyệt. Bài chưa được cung cấp SLA, lịch chuyển đổi, danh mục chứng từ, thời hạn lưu, tỷ lệ sai lệch được phép hoặc thẩm quyền ra quyết định thực tế.

## 1. Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt chạy đối chiếu, chia phạm vi giao dịch thật và cho phép nhiều nơi cùng ghi.
- Xác định nguồn dữ liệu chuẩn theo loại dữ kiện, phạm vi, vòng đời và thời điểm.
- Lập kế hoạch ngăn tác động nghiệp vụ trùng trong giai đoạn cùng tồn tại.
- Chọn khóa, mốc chốt và bằng chứng để đối soát dữ liệu.
- Phân loại sai lệch thành thiếu, trùng, khác nội dung, khác thời điểm hoặc khác quy tắc.
- Tách điều kiện bắt đầu, điều kiện kết thúc chạy song song và quyết định chuyển quyền xử lý.
- Đánh giá việc quay lại khi hệ mới đã phát sinh dữ liệu mới.
- Bảo vệ lịch sử và ý nghĩa chỉ số sau chuyển đổi.

## 2. Chọn đúng hình thức vận hành song song

### 2.1. Hai hệ cùng chạy chưa có nghĩa hai hệ cùng được hành động

Cần mô tả hoạt động cụ thể thay vì chỉ ghi “chạy song song”.

| Hình thức | Công việc thật | Hệ còn lại làm gì? | Điểm phải kiểm soát |
|---|---|---|---|
| Chạy đối chiếu, hay shadow | Một hệ được giao xử lý giao dịch thật | Nhận dữ liệu phù hợp để tính thử, quan sát, so sánh | Không tạo tác động thật ngoài ý định |
| Chia phạm vi, hay theo nhóm giao dịch | Mỗi phạm vi được gán cho một hệ xử lý | Có thể đọc hoặc nhận bản sao theo thiết kế | Không để cùng giao dịch thuộc hai chủ xử lý hoặc không thuộc bên nào |
| Nhập liệu hai nơi có kiểm soát | Con người hoặc tích hợp tạo dữ liệu ở hai nơi theo kế hoạch | Đối chiếu kết quả | Chi phí thao tác, lỗi nhập khác nhau và phân biệt bản sao với giao dịch mới |
| Nhiều nơi cùng ghi chủ động | Hai hệ có thể phát sinh thay đổi được công nhận theo cơ chế đã thiết kế | Hòa giải/đồng bộ theo cơ chế đó | Xung đột, thứ tự, lỗi một phần, nhận diện lặp và trách nhiệm xử lý |

Bài không mặc định một hình thức phù hợp cho mọi dự án. Nếu chỉ cần đánh giá logic mới, chạy đối chiếu có thể đủ mà không cần cho hệ mới tác động thật. Nếu chia giao dịch thật, tiêu chí phân nhóm phải xác định được trước khi thực hiện và kiểm tra được sau đó.

“Cả hai hệ đều ghi cho chắc” chưa phải thiết kế đầy đủ. Một bên ghi thành công, bên kia thất bại thì giao dịch thuộc trạng thái nào? Thử lại có tạo tác động mới không? Ai được sửa khi hai bản khác nhau? Các câu hỏi đó phải có câu trả lời trước khi dùng hình thức nhiều nơi ghi.

### 2.2. Liệt kê tác động thật, không chỉ bảng dữ liệu

Một hệ chạy đối chiếu có thể vô tình:

- Gửi thêm thông báo tới người duyệt.
- Tạo công việc thật trong hàng đợi.
- Gọi nhà cung cấp hoặc hệ thanh toán.
- Ghi dữ liệu mà báo cáo vận hành đang sử dụng.
- Kích hoạt tác vụ nền từ một bản ghi tưởng là dữ liệu thử.
- Đẩy sự kiện ra kênh tích hợp đang có bên tiêu thụ thật.

Vì vậy, “không có người dùng đăng nhập” không chứng minh hệ chỉ chạy thử. Phải xác nhận đường gây tác động được chặn, chuyển sang môi trường phù hợp hoặc kiểm soát theo thiết kế đã chọn. Không tự giả định một cờ cấu hình có thể vô hiệu hóa mọi tác động.

### 2.3. Phân biệt chạy song song với hai phiên bản giao diện

Người dùng có thể nhìn thấy giao diện mới nhưng dữ liệu vẫn được ghi về nguồn cũ. Ngược lại, hai màn hình giống nhau có thể ghi vào hai nguồn khác nhau. Cần lần theo điểm ghi và tác động thực tế, không xác định nguồn chuẩn bằng màu giao diện hoặc tên ứng dụng.

Microsoft mô tả chuyển đổi dần bằng cách định tuyến từng phần chức năng sang hệ mới, đồng thời xem xét phụ thuộc giữa hai hệ. Đây là một ví dụ tham khảo về cùng tồn tại có ranh giới; không phải yêu cầu mọi dự án phải dùng cùng mẫu kiến trúc. [Microsoft Learn — Strangler Fig pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/strangler-fig).

## 3. “Nguồn dữ liệu chuẩn” cần được định nghĩa đủ hẹp

### 3.1. Nguồn được chỉ định là căn cứ cho dữ kiện nào?

Trong bài, **nguồn dữ liệu chuẩn** là nguồn được xác định làm căn cứ ghi nhận hoặc đối chiếu cho một loại dữ kiện, trong một phạm vi và giai đoạn cụ thể. Nó có thể là một hệ nghiệp vụ, hồ sơ có căn cứ, nhật ký sự kiện hoặc bộ dữ liệu được quản lý phù hợp với câu hỏi.

Không nên chỉ ghi “hệ Cũ là chuẩn” hoặc “hệ Mới là chuẩn” mà thiếu:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Loại dữ kiện | Tiền đề nghị, trạng thái chứng từ, cấp được chọn hay cấp đã phân công? |
| Đối tượng | Phiếu, khoản hoàn, vận đơn, sự kiện hay hồ sơ nào? |
| Phạm vi | Nhóm đang chuyển hay nhóm chưa chuyển? |
| Giai đoạn | Trước chuyển, đang song song, sau chuyển hay đã quay lại? |
| Quyền ghi | Ai/hệ nào được tạo, sửa và chuyển trạng thái? |
| Thời điểm | Bản ghi có hiệu lực khi nào; dữ liệu đã được tiếp nhận tới đâu? |
| Định danh | Khóa nối giữa hai bên là gì? |
| Căn cứ và lịch sử | Biết giá trị đến từ đâu và đã thay đổi thế nào? |
| Xử lý bất đồng | Ai xác minh, điều kiện nào cho phép hiệu chỉnh? |

Một nguồn có thể chuẩn cho lịch sử phân công nhưng không phải nguồn của quy tắc chọn cấp. Một báo cáo tổng hợp có thể hữu ích để theo dõi nhưng không thay thế bằng chứng giao dịch gốc.

### 3.2. Nguồn quy tắc khác nguồn quan sát thực tế

Ví dụ:

- Quy tắc nghiệp vụ cho biết một phiếu **phải** được cấp nào duyệt.
- Bằng chứng phân công cho biết phiếu **đã** giao cho cấp nào.
- Kết quả tính thử của hệ mới cho biết hệ mới **sẽ chọn gì** với bộ đầu vào đã nhận.
- Bản sao dữ liệu cho biết nó **đã tiếp nhận gì** tới mốc đối soát.

Không dùng một giá trị để thay vai trò của giá trị khác. Nếu cả hai hệ cùng chọn sai, việc chúng khớp nhau không làm hành vi đúng nguồn nghiệp vụ. Nếu hệ mới chọn đúng nhưng chưa phân công thật, không ghi đó là bằng chứng giao đúng cấp.

### 3.3. Được chỉ định làm chuẩn không có nghĩa không thể có lỗi

Nguồn chuẩn vẫn có thể chứa dữ kiện sai, thiếu hoặc ghi nhận chưa đầy đủ. Khi phát hiện:

1. Giữ quan sát và dấu vết nguồn.
2. Đối chiếu căn cứ phù hợp với loại dữ kiện.
3. Ghi vấn đề và tác động.
4. Hiệu chỉnh theo trách nhiệm, quyền và cơ chế thực tế.
5. Phát hành lại dữ liệu hoặc báo cáo liên quan nếu cần theo cơ chế đó.

Không âm thầm lấy giá trị thuận lợi hơn ở hệ kia rồi gọi là chuẩn. Cũng không xóa bằng chứng giao sai vì cấp đúng đã được tính lại.

### 3.4. Chuẩn theo từng miền không phải tùy ý chọn từng ô

Có thể có nhiều nguồn chuẩn cho các miền khác nhau, nhưng cách phân chia phải rõ và nhất quán. Ví dụ, nguồn hồ sơ xác định tiền đề nghị, nguồn công việc xác định phân công thực tế, còn tài liệu quy tắc xác định cấp đúng. Khi ghép, cần kiểm tra cùng phiếu, cùng phiên bản đầu vào và cùng thời điểm.

Một báo cáo lấy số tiền mới ở hệ Mới nhưng cấp giao cũ ở hệ Cũ mà không xét thời điểm có thể dựng ra một tổ hợp chưa từng tồn tại trong vận hành. Nguồn rõ mà cách nối sai vẫn tạo kết luận sai.

## 4. Tình huống chính: chuyển hệ xử lý phiếu phê duyệt

### 4.1. Dữ kiện nghiệp vụ được cung cấp

Tình huống giả lập sử dụng các quy tắc sau:

1. **Trước tiên, số tiền phải là số nguyên dương.**
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ:
   - Dưới **20.000.000 đồng**: trưởng bộ phận duyệt.
   - Từ **20.000.000 đồng**, gồm bằng ngưỡng: giám đốc duyệt.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Không có dữ kiện về danh mục chứng từ, cách xác nhận đầy đủ, ánh xạ cá nhân nhận việc, SLA hoặc thời điểm thay chính sách. Những thông tin đó cần nguồn riêng nếu thuộc phạm vi kế hoạch thực tế.

Không được gọi quy tắc “đúng 20 triệu giao trưởng bộ phận” là quy tắc cũ chỉ để hợp thức hóa khác biệt giữa hai hệ. Nguồn trong tình huống yêu cầu giám đốc từ 20 triệu.

### 4.2. Giả định thiết kế để thực hành

Để minh họa kế hoạch, bài bổ sung **giả định học tập**, chưa phải quyết định thực tế:

- Hệ Cũ đang xử lý giao dịch thật.
- Hệ Mới có thể nhận bản sao đầu vào và tính kết quả đối chiếu.
- Mỗi phiếu có định danh nghiệp vụ dùng để nối hai bên; cách tạo và ánh xạ khóa kỹ thuật phải được xác minh khi triển khai.
- Trong giai đoạn đối chiếu, hệ Mới không được phân công, gửi thông báo hoặc tạo tác động thật.
- Nếu chuyển theo nhóm, sổ phân nhóm phải xác định được hệ chịu trách nhiệm cho từng phiếu.

Các giả định này cần được chứng minh khả thi và thống nhất trước khi biến thành kế hoạch vận hành.

### 4.3. Ma trận trách nhiệm dữ liệu mẫu

| Dữ kiện | Giai đoạn đối chiếu giả định | Khi một nhóm đã chuyển sang Mới | Điểm phải giữ rõ |
|---|---|---|---|
| Đầu vào tiền/chứng từ | Căn cứ từ luồng tiếp nhận thật ở Cũ; bản sao Mới phải nối được về cùng phiên bản | Căn cứ từ luồng tiếp nhận thật được chỉ định cho nhóm đã chuyển | Không lấy bản sao chưa đồng bộ làm thay đổi nghiệp vụ mới |
| Cấp đúng theo quy tắc | Quy tắc nguồn đã nêu | Cùng quy tắc nguồn nếu chưa có thay đổi được xác nhận | Không lấy hệ Cũ hoặc Mới tự làm chuẩn cho quy tắc |
| Cấp phân công thực tế | Bằng chứng phân công thật ở Cũ | Bằng chứng ở hệ xử lý được chỉ định cho phiếu đó | Không trộn cấp dự kiến với cấp giao |
| Kết quả đối chiếu Mới | Kết quả tính thử, không phải giao thật | Tùy phạm vi kiểm tra sau chuyển | Giữ nhãn loại kết quả |
| Lịch sử trước chuyển | Dấu vết phát sinh ở nguồn cũ cùng liên kết sao chép | Lịch sử giữ nguyên nguồn phát sinh dù có được chuyển sang nơi đọc mới | Sao chép không biến lịch sử thành sự kiện mới |
| Báo cáo toàn phạm vi | Ghép theo định danh và trách nhiệm từng phiếu | Ghép phần đã chuyển/chưa chuyển, tránh đếm đôi | Ghi mốc chốt và mức bao phủ |

Ma trận cần được điền theo thiết kế thực tế. Bảng không khẳng định mọi hệ đang dùng đều có sẵn nhật ký đầy đủ hoặc khóa nối đáng tin cậy.

### 4.4. Quyền xử lý theo từng giai đoạn

Một kế hoạch mẫu có thể mô tả như sau:

| Giai đoạn giả định | Hệ xử lý thật | Vai trò của hệ còn lại | Điều kiện phải làm rõ |
|---|---|---|---|
| Chuẩn bị | Cũ | Mới nhận dữ liệu thử hoặc bản sao phù hợp | Khóa nối, cách sao chép, giới hạn dữ liệu và đường tác động |
| Chạy đối chiếu | Cũ | Mới tính thử và cung cấp bằng chứng khác biệt | Cùng đầu vào, phiên bản quy tắc, mốc chốt và chặn tác động thật |
| Chuyển một nhóm | Theo sổ phân nhóm: mỗi phiếu có một chủ xử lý | Bên kia chỉ làm phần được giao | Cách chuyển quyền, công việc đang mở và yêu cầu tới trễ |
| Theo dõi sau chuyển | Mới cho nhóm đã chuyển; Cũ cho phần chưa chuyển nếu có | Đọc/đối chiếu theo kế hoạch | Tránh ghi trái trách nhiệm và đếm đôi |
| Kết thúc cùng tồn tại | Theo phạm vi đã được quyết định | Cũ chỉ giữ chức năng/lịch sử còn cần nếu có | Phụ thuộc, truy xuất lịch sử và điều kiện ngừng thực tế |

Một hệ có thể tiếp tục xử lý phần chưa chuyển trong khi bị chặn ghi đối với phần đã chuyển. Vì vậy, “khóa hệ Cũ” phải nói rõ khóa loại thao tác và phạm vi nào; không mặc định dừng toàn bộ.

### 4.5. Một phiếu đang mở cần đi đâu?

Có ít nhất hai lựa chọn để phân tích, không tự chọn thay tổ chức:

- **Để phiếu đang mở hoàn tất ở Cũ:** cần biết phiếu nào thuộc Cũ, cách người dùng tìm công việc, báo cáo tổng hợp và thời điểm kết thúc phần tồn.
- **Chuyển cả phiếu đang mở sang Mới:** cần chuyển trạng thái, phân công, lịch sử, dữ liệu cần tiếp tục và các tác động đã xảy ra; cần kiểm chứng không giao lại hoặc gửi lại ngoài ý định.

Chọn theo thời gian tạo phiếu cũng cần làm rõ tình huống phát sinh đúng ranh giới, yêu cầu tiếp nhận chậm và phiếu có lịch sử ở cả hai hệ. Đồng hồ máy chủ hoặc thời gian người dùng nhập không tự là căn cứ đủ để phân quyền.

Trong ví dụ chia nhóm, sổ phân nhóm là một cấu phần của kế hoạch: mã phiếu, hệ chịu trách nhiệm, thời điểm hiệu lực và dấu vết thay đổi trách nhiệm. Cơ chế tạo, bảo vệ và dùng sổ phải khả thi; không chỉ thêm một cột trong tài liệu rồi coi đã kiểm soát được ghi.

### 4.6. Sơ đồ logic của giai đoạn đối chiếu

```text
Luồng tiếp nhận thật
        |
        v
Hệ Cũ được giao xử lý ----> Tác động nghiệp vụ thật
        |
        | bản sao có định danh, phiên bản và phạm vi
        v
Hệ Mới tính thử ----------> Kết quả đối chiếu
        |                          |
        | không tác động thật      v
        +-------------------- Hồ sơ sai lệch
                                   ^
                                   |
                         Căn cứ quy tắc nghiệp vụ
```

Sơ đồ chỉ thể hiện trách nhiệm logic, không chỉ định công nghệ đồng bộ. Cần kiểm chứng các đường tác động ngoài sơ đồ, kể cả tác vụ nền và bên tiêu thụ sự kiện.

## 5. Lập kế hoạch dữ liệu trước khi chạy song song

### 5.1. Lập danh mục dữ liệu cần để tiếp tục công việc

Không chỉ chuyển các bảng dễ đếm. Cần xác định dữ liệu phục vụ từng công việc:

| Nhóm | Ví dụ câu hỏi |
|---|---|
| Định danh | Phiếu ở hai bên có chắc là cùng đối tượng? Khóa cũ được giữ hoặc ánh xạ thế nào? |
| Đầu vào nghiệp vụ | Tiền, đơn vị, phiên bản đầu vào và trạng thái chứng từ có cùng ý nghĩa? |
| Trạng thái đang xử lý | Phiếu đang chờ, đã trả bổ sung hay đã phân công? Căn cứ trạng thái ở đâu? |
| Lịch sử | Đã giao ai/cấp nào, ai bắt đầu, đã chuyển lại khi nào? |
| Tham chiếu | Mã vai trò, danh mục hoặc quan hệ cần thiết có được ánh xạ đúng? |
| Tích hợp | Yêu cầu/sự kiện nào đã nhận, đã xử lý, đang chờ hoặc chưa xác minh? |
| Báo cáo | Mẫu số, mốc đo và dữ liệu gốc nào phải còn truy được? |

Dữ liệu không cần dùng trong quy trình mới vẫn có thể cần cho việc tra cứu lịch sử theo yêu cầu thực tế. Không tự đặt thời hạn lưu hoặc quyết định xóa vì dữ liệu không hiển thị trên màn hình mới.

### 5.2. Tách nạp ban đầu với thay đổi phát sinh

Nạp một bản dữ liệu tại thời điểm T0 chưa giải quyết các thay đổi xảy ra sau T0. Kế hoạch cần mô tả:

1. Phạm vi và căn cứ của bản nạp đầu.
2. Cách nhận diện thay đổi sau mốc đó.
3. Cách biết thay đổi đã được tiếp nhận và áp dụng tới đâu.
4. Cách xử lý lỗi một phần, yêu cầu thử lại và bản ghi đến muộn.
5. Cách xử lý chồng lấn giữa nạp đầu và phần phát sinh.
6. Điều kiện để chốt một lần đối soát có ý nghĩa.

Đây là các câu hỏi nghiệp vụ/dữ liệu phải làm rõ với đội thực hiện. Bài không mặc định dùng đồng bộ tức thời, nhật ký giao dịch, tệp định kỳ hay công nghệ cụ thể.

### 5.3. Ghi rõ ba loại thời điểm

- **Thời điểm nghiệp vụ xảy ra:** ví dụ lúc phân công thật.
- **Thời điểm hệ tiếp nhận/ghi nhận:** có thể muộn hơn sự kiện.
- **Mốc chốt hoặc tiến độ áp dụng dùng cho đối soát:** xác định phạm vi mà mỗi bên đã bao phủ.

Nếu đối chiếu hai ảnh chụp tại 10:00 nhưng bên Mới mới nhận thay đổi tới một phạm vi trước đó, chênh lệch có thể là độ trễ. Ngược lại, một bản ghi mang thời điểm cũ có thể vừa tới sau mốc chốt.

Không lấy thời điểm lớn nhất nhìn thấy làm bằng chứng mọi thay đổi trước đó đều có đủ. Mốc tiến độ cần ý nghĩa đã được xác nhận: nó bảo đảm tiếp nhận hay áp dụng; cho luồng/phân vùng nào; có khoảng thiếu nào chưa xử lý?

### 5.4. Khóa nối và ánh xạ cần được kiểm chứng

Trước khi so sánh:

- Xác định khóa nghiệp vụ và khóa kỹ thuật cần dùng.
- Kiểm tra duy nhất trong đúng phạm vi.
- Ghi ánh xạ nếu định danh thay đổi.
- Phân biệt một bản sao của giao dịch với một giao dịch nghiệp vụ mới.
- Làm rõ trường hợp cùng khóa nhưng khác nội dung.
- Không dùng một thuộc tính dễ trùng như số tiền, tên hoặc thời điểm gần nhau để tự nối.

Đối với phiếu phê duyệt, bài chỉ giả định có định danh nối được; chưa cung cấp cấu trúc khóa thật. Đối với giao hàng, dữ kiện đã cho riêng là **mã vận đơn + mã sự kiện**. Không chuyển khóa này sang hoàn tiền hoặc CRM.

### 5.5. Điều kiện dữ liệu không nên để tới cuối

Có thể lập bảng chuẩn bị:

| Điều cần xác nhận | Bằng chứng cần tìm | Khi chưa đủ |
|---|---|---|
| Cùng phạm vi đối tượng | Danh sách hoặc quy tắc chọn phạm vi truy được | Chưa gọi hai tổng là so sánh được |
| Cùng phiên bản đầu vào | Liên kết dữ liệu và thời điểm/phiên bản phù hợp | Tách khác đầu vào khỏi khác xử lý |
| Khóa nối đáng tin | Kiểm tra duy nhất, ánh xạ và trường hợp ngoại lệ | Ghi nhóm chưa nối được |
| Biến đổi đúng ý nghĩa | Quy tắc ánh xạ có căn cứ và mẫu kiểm chứng | Làm rõ trước khi sửa hàng loạt |
| Lịch sử còn đủ | Truy được mốc và hành động cần cho công việc/phép đo | Ghi giới hạn, không tự điền mốc |
| Đường tác động được kiểm soát | Cấu hình, quan sát và bằng chứng phù hợp | Không gọi hệ mới là chỉ chạy đối chiếu |

## 6. Đối soát trong giai đoạn song song

### 6.1. Đối soát cần một hợp đồng so sánh

Mỗi đợt đối soát nên nêu:

- Đối tượng và phạm vi.
- Khóa nối.
- Nguồn của từng dữ kiện.
- Mốc chốt và mức bao phủ của hai bên.
- Quy tắc ánh xạ hoặc chuẩn hóa đã được xác nhận.
- Trường cần so sánh và ý nghĩa của kết quả.
- Cách phân loại sai lệch, người tiếp nhận và bằng chứng đóng vấn đề.

Chuẩn hóa cách trình bày khác với đổi ý nghĩa. Có thể cần ánh xạ hai mã vai trò tương đương nếu có căn cứ. Không được biến tiền 20.000.000 thành nhánh dưới ngưỡng để làm khớp; cũng không tự đổi trạng thái “chưa xác minh” thành “đầy đủ”.

### 6.2. So nhiều lớp thay vì chỉ tổng số dòng

| Lớp | Kiểm tra gì? | Không chứng minh được gì nếu đứng một mình? |
|---|---|---|
| Phạm vi/định danh | Đúng đối tượng, thiếu/thừa, một-nhiều | Nội dung và tác động đúng |
| Dữ liệu đầu vào | Giá trị, đơn vị, phiên bản, tình trạng chứng từ | Quy tắc được áp dụng đúng |
| Kết quả xử lý | Chọn cấp, trả bổ sung hoặc không đạt tiền | Phân công/tác động thật đã đúng |
| Tác động nghiệp vụ | Đã giao, đã gửi, đã ghi nhận tác động nào | Lịch sử và báo cáo đã đầy đủ |
| Lịch sử/phép đo | Mốc đầu, lần chuyển, dữ kiện chưa biết | Quyết định chuyển đổi đã được chấp thuận |

Ví dụ giả lập: Cũ có K01 đến K100; Mới có K01 đến K98 và hai mã X01, X02 ngoài phạm vi. Hai bên đều có 100 mã duy nhất nhưng Mới thiếu K99/K100 và có hai mã ngoài phạm vi. Tổng bằng nhau không chứng minh dữ liệu đầy đủ.

Tương tự, tổng tiền bằng nhau có thể che hai sai lệch bù nhau. Cần đi xuống đối tượng và nội dung phù hợp với rủi ro, không dùng một phép cộng thay cho mọi lớp kiểm chứng.

### 6.3. Mẫu quan sát với quy tắc phê duyệt

**Bảng giả lập**, giả sử dữ kiện đầu đã đối chiếu cùng phiên bản trừ điểm được ghi riêng. Cũ là hệ xử lý thật trong giai đoạn này.

| Phiếu | Đầu vào | Cũ | Mới đối chiếu | Phân tích |
|---|---|---|---|---|
| R01 | 19.999.999 VND, đủ chứng từ | Chọn trưởng bộ phận | Chọn trưởng bộ phận | Hai kết quả phù hợp nguồn trong mẫu |
| R02 | 20.000.000 VND, đủ chứng từ | Chọn trưởng bộ phận | Chọn giám đốc | Khác nhau; theo nguồn, kết quả Cũ sai ranh giới |
| R03 | 25.000.000 VND, thiếu chứng từ | Trả bổ sung trước chọn cấp | Chọn giám đốc | Kết quả Mới bỏ điều kiện tiên quyết |
| R04 | Tiền 0, chứng từ đủ trong mẫu | Không đạt tiền | Không đạt tiền | Cùng bảo vệ kiểm tra đầu trong ca này |
| R05 | 30.000.000 VND, đủ chứng từ | Có kết quả giám đốc | Chưa có bản ghi; tiến độ áp dụng chưa bao phủ phần này | Chưa kết luận mất dữ liệu; cần kiểm tra phần đồng bộ còn thiếu |

Ở R02, việc Cũ được giao xử lý thật không làm kết quả sai trở thành quy tắc đúng. Tuy nhiên, nếu Cũ đã giao trưởng bộ phận thật, đó vẫn là lịch sử phải giữ. Không ghi lại lịch sử thành “đã giao giám đốc” chỉ vì Mới tính đúng.

Ở R03, hai hệ khác nhau không phải lỗi định dạng đơn thuần. Có hành vi trái quy tắc phải được tiếp nhận xử lý. Chưa có bằng chứng trước/sau hoặc phân tích nguyên nhân thì không tự gán lỗi cho quá trình sao chép hay một bản sửa cụ thể.

Ở R05, cần hoàn tất xác minh tiến độ, phạm vi và lỗi tiếp nhận. Nếu sau đó có bằng chứng đợt đồng bộ đã bao phủ nhưng vẫn thiếu, phân loại lại theo quan sát mới. Không dùng nhãn “độ trễ” vô thời hạn để bỏ qua vấn đề.

### 6.4. Phân loại khác biệt và cách xử lý

| Loại | Ví dụ | Việc tiếp theo |
|---|---|---|
| Thiếu/thừa đối tượng | Một phiếu không có ở đích hoặc ngoài phạm vi xuất hiện | Kiểm tra phạm vi, khóa, tiến độ và lỗi nạp |
| Bản ghi trùng | Cùng đối tượng/phiên bản bị tạo nhiều bản ngoài thiết kế | Kiểm tra nhận diện, thử lại và tác động đã phát sinh |
| Khác phiên bản đầu vào | Một bên đã nhận chứng từ bổ sung, bên kia chưa | Đưa về căn cứ so sánh phù hợp, giữ dấu vết phiên bản |
| Khác biểu diễn có ánh xạ | Mã cấp khác nhưng có cùng nghĩa đã xác nhận | Áp dụng ánh xạ có căn cứ và giữ giá trị gốc |
| Khác hành vi | Tiền hợp lệ thiếu chứng từ vẫn được chọn cấp | Ghi phát hiện trái quy tắc và tác động |
| Chưa đủ bằng chứng | Không biết đã giao thực tế hay chỉ dự kiến | Bổ sung nguồn, chưa gọi đạt |
| Cùng sai | Cả hai chọn trưởng bộ phận tại 20 triệu | Ghi vi phạm nguồn dù đối chiếu giữa hệ khớp |

Hồ sơ sai lệch nên có định danh, loại dữ kiện, hai giá trị, phiên bản/mốc chốt, nguồn kỳ vọng, tác động, người tiếp nhận và trạng thái xử lý. Không đóng một sai lệch chỉ vì hai giá trị đã được làm cho bằng nhau; cần biết cách hiệu chỉnh có đúng căn cứ không.

## 7. Kế hoạch chuyển quyền xử lý và nguồn dữ liệu

### 7.1. Tách bốn quyết định

Không gộp tất cả thành một dòng “go-live”:

1. Có đủ điều kiện bắt đầu chạy đối chiếu không?
2. Có đủ bằng chứng để kết thúc mục tiêu đối chiếu không?
3. Có được chuyển quyền xử lý thật cho phạm vi đã xác định không?
4. Khi nào được ngừng chức năng hoặc nguồn cũ còn đang phục vụ phụ thuộc?

Một giai đoạn có kết quả tốt không tự trả lời mọi quyết định sau. Thời lượng chạy lâu cũng không thay thế việc đã bao phủ đúng loại giao dịch và rủi ro.

### 7.2. Tiêu chí phải gắn với bằng chứng và trách nhiệm

Có thể chuẩn bị bảng sau, rồi điền theo quyết định thực tế:

| Nhóm điều kiện | Câu hỏi cụ thể |
|---|---|
| Phạm vi | Nhóm nào chuyển; phiếu nào ở lại; công việc đang mở đi đâu? |
| Nghiệp vụ | Có bằng chứng cho tiền không hợp lệ, thiếu chứng từ và các nhánh dưới/bằng/trên ngưỡng? |
| Dữ liệu | Đã nối đúng định danh, lịch sử, trạng thái và phần phát sinh tới mốc chốt? |
| Tác động | Có kiểm soát phân công, thông báo và tích hợp để tránh thực hiện hai lần? |
| Sai lệch | Vấn đề nào còn mở, tác động gì, cần xử lý hoặc trình quyết định thế nào? |
| Vận hành | Người dùng biết dùng đâu; hỗ trợ biết tra cứu và xử lý ngoại lệ ở đâu? |
| Phụ thuộc | Các bên gọi/nhận dữ liệu đã được chuyển đúng phạm vi? |
| Quay lại/khắc phục | Có phương án cho cả trường hợp đã phát sinh dữ liệu mới? |
| Quyết định | Ai có trách nhiệm đánh giá và ai có thẩm quyền quyết định thực tế? |

Bài không tự điền “chạy đủ 7 ngày”, “khớp 99%” hoặc “không còn lỗi nghiêm trọng” làm tiêu chuẩn chung. Nếu dự án có các tiêu chí đó, cần nguồn, định nghĩa mức lỗi, phạm vi đo và bằng chứng tương ứng.

### 7.3. Kịch bản chuyển quyền mẫu

Đây là **khung công việc để lập kế hoạch**, không phải lệnh vận hành hay lịch chuyển đổi đã được cho phép.

| Bước | Công việc | Phụ thuộc/căn cứ hoàn tất |
|---|---|---|
| 1 | Xác nhận phạm vi và phiên bản kế hoạch, nguồn và quyền ghi | Nhóm chuyển, sổ trách nhiệm và điều kiện quyết định đã rõ |
| 2 | Xác nhận người dùng, hỗ trợ và các bên tích hợp sẵn sàng | Biết đường dùng mới, cách tra cứu và đầu mối ngoại lệ |
| 3 | Kiểm soát tiếp nhận/ghi trong phần đang chuyển theo phương án | Không để yêu cầu mới đi vào hai chủ; cách giữ yêu cầu chờ đã rõ |
| 4 | Chốt phần dữ liệu phát sinh và công việc đang dở | Biết dữ kiện nào đã áp dụng, còn treo hoặc chưa xác minh |
| 5 | Đối soát tại mốc chốt có căn cứ | Danh sách thiếu/trùng/khác và bằng chứng xử lý hoặc quyết định |
| 6 | Thực hiện quyết định chuyển nếu được chấp thuận | Đúng người quyết định và đủ điều kiện theo cơ chế thực tế |
| 7 | Đổi đường tiếp nhận và quyền ghi cho phạm vi đó | Hệ mới nhận đúng phần; hệ cũ không tiếp tục ghi trái trách nhiệm |
| 8 | Kiểm chứng giao dịch và tác động thực tế sau chuyển | Không chỉ đăng nhập được; dữ liệu và điểm nối liên quan hoạt động |
| 9 | Theo dõi, đối soát và xử lý ngoại lệ | Có nguồn quan sát, hồ sơ sai lệch và người tiếp nhận |
| 10 | Kết thúc cùng tồn tại khi đủ điều kiện riêng | Phụ thuộc, lịch sử và phương án hỗ trợ còn lại đã được giải quyết |

Bước nào có thể thực hiện đồng thời, bước nào cần tạm dừng ghi, và dừng bao lâu phải được đội thực hiện xác minh. Không tự suy ra sơ đồ trên bảo đảm không gián đoạn hoặc không mất dữ liệu.

AWS lưu ý việc chuyển đổi có thể cần chốt tiếp nhận, đồng bộ cuối, đổi định tuyến và kiểm chứng; kế hoạch quay lại cần tính tới dữ liệu mới đã phát sinh. Các điểm này cho thấy chuyển giao diện và chuyển trách nhiệm dữ liệu cần được xem cùng nhau. [AWS Prescriptive Guidance — Cutover stage](https://docs.aws.amazon.com/prescriptive-guidance/latest/best-practices-migration-cutover/cutover-stage.html).

### 7.4. Yêu cầu đang đi đường và tác vụ đang dở

Tại ranh giới chuyển quyền có thể có:

- Yêu cầu đã gửi nhưng chưa được xác nhận.
- Giao dịch đã ghi ở nguồn nhưng bản sao chưa nhận.
- Công việc đã phân công nhưng người nhận chưa bắt đầu.
- Một tác vụ đã tạo tác động thật nhưng chưa ghi được kết quả cuối.
- Lần thử lại sau khi người dùng thấy hết thời gian chờ.
- Sự kiện có thời điểm nghiệp vụ cũ nhưng được tiếp nhận sau chuyển.

Kế hoạch phải nói rõ cách truy tìm và nhận diện từng loại. Không coi mọi yêu cầu tới hệ mới sau chuyển là giao dịch nghiệp vụ mới. Cũng không coi mọi bản ghi có thời điểm cũ là đã được xử lý.

Nếu thiết kế cho phép tiếp nhận trong lúc phần xử lý tạm dừng, cần biết yêu cầu nằm ở đâu, ai chịu trách nhiệm, cách tránh mất/trùng và khi nào được tiếp tục. “Sẽ nhập bù sau” cần một cơ chế có thể kiểm chứng, không chỉ một lời hứa.

### 7.5. Quay lại sau khi hệ mới đã ghi dữ liệu

Cần phân biệt:

| Tình huống | Điểm cần xử lý |
|---|---|
| Chưa phát sinh thay đổi mới ở Mới | Vẫn phải xác minh trạng thái, quyền ghi và yêu cầu đang đi đường trước khi chuyển lại |
| Đã có dữ liệu hoặc tác động mới ở Mới | Cũ có thể đã lạc hậu; cần xử lý phần phát sinh và tác động trước khi tiếp tục ở Cũ |
| Cả hai đã ghi ngoài phân công dự kiến | Cần hòa giải xung đột và tác động trùng, không chỉ đổi tuyến |
| Không đủ căn cứ quay lại an toàn | Trình phương án khắc phục tiến hoặc biện pháp khác theo trách nhiệm thực tế |

**Ví dụ giả lập:** sau chuyển, Mới đã nhận phiếu Q31 và đã phân công. Cũ chưa có Q31. Nếu chỉ đổi đường vào Cũ, Q31 có thể biến mất khỏi hàng đợi nhìn thấy dù công việc thật vẫn đang tồn tại. Nếu nhập lại mà không nhận diện tác động cũ, có thể phân công lần nữa.

Phương án cần xác định dữ liệu phát sinh ở đâu, tác động nào đã xảy ra, cách giữ hoặc chuyển tiếp, cách kiểm chứng sau khôi phục và quyền ghi khi tiếp tục. Không xóa dấu vết của Q31 để làm hai nguồn khớp.

BA cần đưa các trường hợp này vào yêu cầu chuyển đổi và kịch bản diễn tập. Đội kỹ thuật xác minh khả năng thực hiện; người có thẩm quyền quyết định theo điều kiện thực tế. Bài không giả định chỉ cần đổi một cờ là quay lại an toàn.

## 8. Giữ đúng ý nghĩa phép đo trong giai đoạn song song

### 8.1. Không tính kết quả shadow như giao dịch thật

Một phiếu có ở hai hệ vẫn có thể chỉ là **một phiếu nghiệp vụ**. Báo cáo cần dựa vào định danh và hệ chịu trách nhiệm, không cộng số dòng Cũ với số dòng Mới.

Đối với phê duyệt, cần giữ riêng:

- Cấp đúng theo quy tắc.
- Kết quả tính thử của hệ Mới.
- Cấp phân công thực tế lần đầu.
- Cấp sau chuyển lại.
- Mốc giao và mốc bắt đầu xử lý.
- Nguồn phát sinh và nơi đang giữ bản sao.

Không tạo hai lần giao chỉ vì lịch sử được nạp vào hệ Mới. Không dùng thời điểm nhập dữ liệu vào Mới thay thời điểm phân công thật ở Cũ.

### 8.2. Định nghĩa tỷ lệ sai cấp trong ví dụ

Để đo có thể đối chiếu được, bài dùng:

- **Mẫu số:** phiếu tiền nguyên dương, đã xác nhận đủ chứng từ, có cấp giao đầu thực tế đã xác minh.
- **Tử số:** phiếu trong mẫu số có cấp giao đầu khác cấp đúng theo quy tắc.
- Một phiếu chỉ được đếm một lần trong phạm vi.
- Giữ sai cấp lần đầu dù sau đó đã chuyển đúng.
- Vi phạm điều kiện tiền/chứng từ báo riêng.
- Không có mẫu số thì ghi chưa có cơ sở tính tỷ lệ, không tự báo 0%.

Định nghĩa này cần được thống nhất nếu dùng trong dự án. Không thay đổi mẫu số giữa trước và sau chuyển rồi gọi chênh lệch là tác động của hệ mới.

### 8.3. Định nghĩa chờ trong ví dụ

**Chờ hoàn tất = mốc người nhận đầu bắt đầu xử lý − mốc phân công lần đầu.**

Nếu xác nhận chưa bắt đầu tại mốc chốt, báo **tuổi chờ đang mở** riêng. Nếu không biết đã bắt đầu hay chưa, báo **chưa xác định**. Không gán thiếu mốc thành 0.

Nếu người nhận đầu sai cấp, mốc họ bắt đầu vẫn là mốc cho phép đo trên. “Tới lúc đúng cấp bắt đầu” là phép đo khác. Muốn sử dụng cần định nghĩa và giữ hai mốc tương ứng; không âm thầm thay thế.

### 8.4. Mẫu đối soát chỉ số sau sao chép

**Dữ liệu giả lập, cùng ngày/cùng quy ước, mốc chốt 10:00.** Các cấp giao đầu trong bảng là hành vi thật đã xác minh trong tình huống mẫu, không phải kết quả shadow. Mỗi phiếu có thể có bản sao ở Mới.

| Phiếu | Tiền VND | Chứng từ | Cấp giao đầu | Giao đầu | Bằng chứng người nhận đầu bắt đầu |
|---|---:|---|---|---|---|
| G01 | 19.999.999 | Đủ | Trưởng bộ phận | 09:00 | 09:05 |
| G02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:10 | 09:13 |
| G03 | 30.000.000 | Đủ | Giám đốc | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| G04 | 5.000.000 | Đủ | Trưởng bộ phận | 09:30 | Chưa xác minh |
| G05 | 25.000.000 | Thiếu | Giám đốc | 09:10 | 09:15 |
| G06 | 0 | Đủ | Trưởng bộ phận | 09:15 | 09:20 |

Kết quả theo định nghĩa:

- Mẫu số G01–G04 = **4**, không thành 8 khi cả hai hệ cùng giữ bản ghi.
- G02 sai cấp lần đầu → **1/4 = 25%**.
- G05 vi phạm điều kiện chứng từ; G06 vi phạm kiểm tra tiền. Báo riêng.
- Chờ hoàn tất G01 **5 phút**, G02 **3 phút**; trung bình **4 phút trên 2 phiếu**.
- G03 tuổi chờ mở **40 phút**.
- G04 chưa xác định, không phải 0 phút.
- Không có căn cứ về SLA hoặc kết quả duyệt cuối.

Nếu Mới tính cấp đúng cho G02, tỷ lệ sai cấp đầu thực tế vẫn giữ lỗi G02. Có thể báo kết quả đối chiếu logic Mới ở nhóm khác, với đơn vị đếm và mẫu số riêng.

### 8.5. So sánh giá trị sau thay đổi cần dữ liệu tương đương

Số liệu sau chuyển có thể khác vì:

- Nhóm giao dịch hoặc mức độ phức tạp thay đổi.
- Mốc chốt và thời gian quan sát khác.
- Thiếu mốc được ghi nhận tốt hơn hoặc kém hơn.
- Định nghĩa chỉ số hoặc nguồn bị đổi.
- Sai lệch lịch sử được che bởi việc tính lại.
- Hệ thống thay đổi hành vi thật.

Vì vậy, không khẳng định chuyển hệ đã giảm chờ chỉ từ hai số trung bình. Cần kiểm tra phạm vi, định nghĩa, độ đầy đủ và các yếu tố liên quan. Đây là đầu vào cho đánh giá giá trị sau thay đổi, không phải kết luận sẵn.

## 9. Áp dụng vào các tình huống độc lập

### 9.1. Hoàn tiền: hai bản sao không phải hai quyền thực hiện

Dữ kiện riêng:

- Đơn hàng **900.000 đồng**.
- Hai yêu cầu hoàn nghiệp vụ riêng **300.000** và **200.000 đồng**.
- Yêu cầu thứ hai được truyền hai lần.

Tổng hoàn duy nhất là **500.000 đồng**, còn **400.000 đồng**. Lần truyền lại không tạo yêu cầu hoàn thứ ba.

Trong giai đoạn song song cần biết:

| Câu hỏi | Ý nghĩa với kế hoạch |
|---|---|
| Hệ nào được phát sinh tác động hoàn thật? | Bản shadow không được gọi hoàn thêm |
| Hai bên nối cùng yêu cầu nghiệp vụ bằng gì? | Tránh đếm bản sao hoặc lần thử lại thành khoản mới |
| Khoản nào đã có tác động thật, khoản nào mới tiếp nhận? | Không chỉ nhìn trạng thái màn hình để chạy lại |
| Nếu đổi hệ khi yêu cầu đang dở thì ai tiếp tục? | Giữ nhận diện và trạng thái đủ để tránh làm lại hoặc bỏ sót |
| Nguồn đối chiếu tác động là gì? | Cần bằng chứng độc lập phù hợp với cơ chế thực tế |

Nếu cả hai hệ đều lưu bản sao hai khoản, không cộng thành 1.000.000 đồng hoàn. Nếu log ghi ba lần truyền, cũng không tự kết luận có ba khoản hoàn thật; phải đối chiếu tác động và nhận diện.

Không dùng tổng các số tiền khác nhau, như SUM(DISTINCT số tiền), làm cơ chế nhận diện yêu cầu. Hai yêu cầu nghiệp vụ mới có thể có cùng số tiền. Dữ kiện chưa cho khóa kỹ thuật hoặc hợp đồng thử lại của hoàn tiền; cần làm rõ thay vì mượn khóa giao hàng.

### 9.2. Giao hàng: giữ khóa và phân biệt vắng dữ liệu với chưa xảy ra

Dữ kiện riêng: sự kiện API có thể **đến sai thứ tự, gửi trùng hoặc thất lạc**; đối soát theo **mã vận đơn + mã sự kiện**.

Khi chuyển nguồn nhận sự kiện:

- Không bỏ một thành phần của khóa ghép.
- Giữ nhận diện của sự kiện khi sao chép hoặc thử lại.
- Theo dõi phần đã tiếp nhận, áp dụng và chưa xác minh.
- Có cách đối soát sự kiện nguồn với đích trong cùng phạm vi.
- Tách lịch sử sự kiện khỏi trạng thái hiện tại được tính từ lịch sử.
- Làm rõ cùng khóa nhưng nội dung khác nhau.

Một hệ có bản nhận mới hơn không tự là nguồn đúng cho trạng thái hiện tại: sự kiện tới sau có thể là sự kiện nghiệp vụ cũ. Cần căn cứ thứ tự và quy tắc trạng thái thực tế. Bài chưa cung cấp dãy số thứ tự, danh sách trạng thái hoặc chính sách phát lại; không tự thêm.

Nếu một sự kiện chỉ thấy ở nguồn cũ, cần kiểm tra phạm vi chuyển, mốc đối soát và cơ chế tiếp nhận. Chưa thấy ở nguồn mới chưa chứng minh sự kiện chưa xảy ra. Nếu không có dấu vết đủ, ghi chưa xác minh thay vì tự bù sự kiện giả.

### 9.3. Hai phương án CRM: so sánh phương án khác chọn nguồn dữ liệu

Bài Fit-Gap có **hai phương án CRM**. Chọn phương án phù hợp không tự xác định mọi dữ liệu trong CRM đó là nguồn chuẩn ngay lập tức.

Nếu một phương án được chọn để chuyển đổi theo giả định học tập, vẫn cần làm rõ dữ liệu khách hàng nào lấy từ nguồn nào, khóa nối, trường xung đột, nhóm chuyển trước, quyền cập nhật và lịch sử. Chưa có bộ dữ liệu hay quy tắc hợp nhất CRM được cung cấp, nên không tự chọn bản “mới nhất” hoặc hợp nhất theo tên.

Kết quả Fit-Gap là căn cứ lựa chọn giải pháp trong phạm vi phân tích. Quyền ghi và nguồn dữ liệu trong chuyển đổi là quyết định tiếp theo cần thiết kế và bằng chứng riêng.

### 9.4. Ba hồ sơ nhà cung cấp: không làm mất điều kiện bắt buộc

Bài lựa chọn nhà cung cấp dùng **ba hồ sơ độc lập với hai phương án CRM**. Bên **chưa chứng minh đủ điều kiện phải bị loại trước chấm điểm** trong phạm vi đang xét.

Nếu chuyển dữ liệu đánh giá giữa hai công cụ, cần giữ:

- Hồ sơ và phiên bản tài liệu làm căn cứ.
- Tình trạng chứng minh điều kiện bắt buộc.
- Kết quả sàng lọc trước điểm.
- Tiêu chí/phiên bản và kết quả chấm nếu hồ sơ được vào bước đó.
- Dấu vết điều chỉnh khi được phép bổ sung theo cơ chế thực tế.

Không ánh xạ “chưa có dữ liệu điều kiện ở hệ mới” thành “đã đạt”. Không lấy điểm cao trong dữ liệu cũ để bù điều kiện chưa chứng minh. Không biến ba hồ sơ nhà cung cấp thành ba CRM hoặc cộng hai tình huống thành một bảng lựa chọn chung.

## 10. Hồ sơ BA cần bàn giao cho kế hoạch song song

### 10.1. Một bộ hồ sơ có thể xem xét và thực hiện được

Tùy quy mô, có thể gộp hoặc tách các phần sau:

| Thành phần | Nội dung tối thiểu có ích |
|---|---|
| Phạm vi và mục tiêu | Vì sao chạy song song, muốn chứng minh gì, đối tượng nào được chọn |
| Sơ đồ công việc | Điểm tiếp nhận, chủ xử lý, tác động thật, dữ liệu đối chiếu |
| Ma trận nguồn/quyền ghi | Loại dữ kiện, nhóm đối tượng, giai đoạn, nguồn và quyền |
| Kế hoạch dữ liệu | Nạp đầu, phần phát sinh, khóa nối, ánh xạ, lịch sử và mốc chốt |
| Hợp đồng đối soát | Phạm vi, trường so, kỳ vọng, phân loại sai lệch và bằng chứng |
| Kịch bản chuyển quyền | Trình tự, phụ thuộc, điểm kiểm tra, người thực hiện và người quyết định |
| Phương án ngoại lệ | Yêu cầu tới trễ, xử lý dở, thử lại, xung đột, quay lại |
| Kế hoạch vận hành | Người dùng làm ở đâu, hỗ trợ tra cứu thế nào, đầu mối nhận vấn đề |
| Hồ sơ quyết định | Căn cứ, vấn đề còn lại, phạm vi chấp thuận và hiệu lực |
| Điều kiện kết thúc | Mục tiêu đã đáp ứng, phụ thuộc còn lại và lịch sử còn truy được |

Người thực hiện kỹ thuật cần xác minh các bước có thể làm được. Người hiểu nghiệp vụ cần xác nhận ý nghĩa dữ liệu, trạng thái và hậu quả. Người được giao trách nhiệm quyết định xem xét bằng chứng theo thẩm quyền thực tế. Một tài liệu BA chưa được thống nhất không tự trao quyền đổi nguồn chuẩn.

### 10.2. Ghi quyết định nguồn dữ liệu theo phiên bản

Mẫu bản ghi:

```text
Quyết định/phạm vi:
Loại dữ kiện và nhóm đối tượng:
Giai đoạn, thời điểm hiệu lực:
Nguồn ghi nhận được chỉ định:
Nguồn đọc/báo cáo, nếu khác:
Quyền tạo/sửa/chuyển trạng thái:
Khóa nối và căn cứ phiên bản:
Phiếu/công việc đang mở được xử lý thế nào:
Yêu cầu tới trễ và thử lại được xử lý thế nào:
Cách phát hiện, tiếp nhận và hòa giải bất đồng:
Bằng chứng và điều kiện còn thiếu:
Người thực hiện, xác nhận và quyết định theo cơ chế thực tế:
Liên kết quyết định thay thế hoặc kết thúc:
```

Khi nguồn thay đổi, lưu phiên bản quyết định và hiệu lực. Không sửa lịch sử để tạo ấn tượng hệ mới luôn là chủ từ đầu.

### 10.3. Sai lầm cần tránh

| Cách làm | Vấn đề | Cách làm phù hợp |
|---|---|---|
| Ghi “hai hệ chạy song song” rồi giao nhóm tự hiểu | Không rõ ai tác động thật | Nêu hình thức, phạm vi và chủ xử lý |
| Chọn hệ mới làm chuẩn vì mới hơn | Thiếu căn cứ dữ kiện | Chỉ định nguồn theo loại dữ liệu, phạm vi và giai đoạn |
| Chọn hệ cũ làm chuẩn cho mọi kết quả | Có thể giữ lỗi nghiệp vụ | Phân biệt lịch sử thật và quy tắc phải đáp ứng |
| Cho hai hệ gửi thông báo/phân công để so sánh | Tạo tác động trùng | Kiểm soát tác động của phần đối chiếu |
| Chỉ so tổng số dòng | Che thiếu/thừa bù nhau | Đối soát định danh, nội dung, tác động và lịch sử phù hợp |
| Coi đồng bộ xong vì đã thấy bản ghi có giờ muộn nhất | Có thể còn khoảng thiếu | Xác minh mức bao phủ của cơ chế tiến độ |
| Dùng giờ sao chép làm giờ nghiệp vụ | Làm sai phép đo | Giữ mốc phát sinh và mốc tiếp nhận riêng |
| Gộp bản sao vào số phiếu thật | Đếm đôi và sai mẫu số | Nối theo định danh và chủ xử lý |
| Chỉ đổi tuyến khi quay lại | Bỏ dữ liệu/tác động mới | Có phương án hòa giải phần phát sinh |
| Tắt nguồn cũ khi chưa rõ phụ thuộc | Mất đường xử lý hoặc tra cứu | Xác minh điều kiện ngừng và trách nhiệm còn lại |

## 11. Bài tập thực hành

Các bài dưới đây là giả lập. Hãy hoàn thành phần trả lời trước khi xem mục 12.

### Bài 1. Chọn nguồn cho từng câu hỏi

Đang chạy đối chiếu theo giả định: Cũ xử lý thật, Mới không được tạo tác động thật. Phiếu V20 có tiền nguyên dương **20.000.000 VND**, chứng từ đã xác nhận đầy đủ. Hai bên đã nhận cùng phiên bản đầu vào.

- Cũ chọn trưởng bộ phận và có bằng chứng đã giao trưởng bộ phận.
- Mới tính thử ra giám đốc.
- Quy tắc nguồn yêu cầu trưởng bộ phận dưới 20 triệu, giám đốc từ 20 triệu, sau kiểm tra tiền và chứng từ.
- Chưa có quyết định chuyển quyền cho Mới.

Hãy lập bảng trả lời bốn câu hỏi:

1. Cấp đúng theo quy tắc là gì, lấy căn cứ ở đâu?
2. Cấp giao đầu thực tế là gì, lấy căn cứ ở đâu?
3. Kết quả Mới chứng minh được gì và chưa chứng minh gì?
4. Có được ghi lại lịch sử thành đã giao giám đốc hoặc cho Mới tự giao tiếp để sửa không?

Viết thêm hai việc cần tiếp nhận xử lý hoặc làm rõ, không tự đặt thẩm quyền xử lý dữ liệu.

### Bài 2. Lập phần còn thiếu trong kế hoạch chuyển quyền

Một nhóm dự kiến chuyển từ Cũ sang Mới. Tài liệu hiện chỉ ghi:

> Đổi đường truy cập sang Mới. Nếu có vấn đề thì đổi lại Cũ.

Các dữ kiện giả lập bổ sung:

- Có phiếu đang chờ xử lý ở Cũ.
- Có thể có yêu cầu đã gửi nhưng chưa nhận xác nhận.
- Cơ chế nối định danh và dữ liệu phát sinh sau nạp đầu chưa được xác nhận.
- Sau một lần chuyển thử, Mới đã nhận phiếu V77 và có bằng chứng phân công thật.
- Cũ chưa có V77.
- Chưa có tiêu chí kết thúc chạy song song hoặc người có thẩm quyền quyết định được ghi nhận.

Hãy:

1. Nêu ít nhất sáu mục cần bổ sung để kế hoạch có thể xem xét.
2. Phân biệt phần cần đội kỹ thuật chứng minh và phần cần nghiệp vụ/quản lý quyết định.
3. Giải thích vì sao chỉ đổi đường về Cũ chưa giải quyết V77.
4. Nêu cách giữ V77 trong hồ sơ vấn đề mà không tự xóa, nhập lại hoặc phân công lại.

### Bài 3. Đối soát số liệu khi có bản sao ở hai hệ

Dùng các định nghĩa ở mục 8. Dữ liệu giả lập cùng ngày/cùng quy ước, mốc chốt **10:00**. Mỗi phiếu đều có một bản ở Cũ và một bản sao ở Mới; các dòng dưới biểu thị phiếu nghiệp vụ duy nhất. Cấp giao đầu đã xác minh.

| Phiếu | Tiền VND | Chứng từ | Cấp giao đầu | Giao đầu | Bằng chứng bắt đầu của người nhận đầu |
|---|---:|---|---|---|---|
| W01 | 10.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:03 |
| W02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:12 |
| W03 | 25.000.000 | Đủ | Giám đốc | 09:10 | Xác nhận chưa bắt đầu tại 10:00 |
| W04 | 8.000.000 | Đủ | Trưởng bộ phận | 09:20 | Chưa xác minh |
| W05 | 18.000.000 | Thiếu | Trưởng bộ phận | 09:30 | 09:35 |

W02 sau đó được chuyển đúng cấp. Mới tính thử đúng cấp giám đốc cho W02.

Hãy xác định mẫu số, tử số, tỷ lệ sai cấp đầu, chờ hoàn tất trung bình, tuổi chờ mở, trường hợp chưa xác định và cách báo W05. Giải thích vì sao không đếm tám phiếu trong mẫu số và vì sao W02 vẫn là sai cấp đầu.

### Bài 4. Kiểm tra ba phạm vi độc lập

**a. Hoàn tiền:** đơn 900.000 đồng có hai yêu cầu riêng 300.000 và 200.000 đồng, yêu cầu thứ hai truyền hai lần. Cả hai hệ cùng giữ bản sao. Hãy nêu kết quả nghiệp vụ cần bảo vệ và ba thông tin cần có trước khi chuyển một yêu cầu đang dở sang hệ khác.

**b. Giao hàng:** cùng phạm vi đối soát, nguồn đã xác nhận có ba khóa: (VD-A, EV-1), (VD-A, EV-2), (VD-B, EV-1). Mới nhận hai bản của (VD-A, EV-1) cùng nội dung và một bản của (VD-B, EV-1); chưa có (VD-A, EV-2). Dữ kiện bài tập xác nhận phần chuyển dữ liệu lẽ ra đã bao phủ cả ba khóa. Hãy nêu khóa duy nhất đã thấy ở Mới, khóa còn thiếu và điều chưa thể kết luận về trạng thái giao hàng.

**c. Nhà cung cấp:** ba hồ sơ L, M, N độc lập với hai phương án CRM. L và M đã chứng minh đủ điều kiện bắt buộc; N chưa chứng minh đủ. Khi chuyển dữ liệu sang công cụ mới, cột điều kiện của N bị để trống nhưng có điểm dự kiến cao. Hãy nêu điều phải giữ trong sàng lọc, dữ liệu cần truy lại và lý do không đưa N vào chấm bằng điểm đó.

## 12. Gợi ý tự đối chiếu

### Bài 1

| Câu hỏi | Kết luận có căn cứ |
|---|---|
| Cấp đúng | Giám đốc, căn cứ quy tắc từ 20.000.000 VND cho phiếu hợp lệ và đủ chứng từ |
| Cấp đã giao đầu | Trưởng bộ phận, căn cứ bằng chứng phân công thật ở Cũ |
| Kết quả Mới | Logic Mới chọn đúng trong ca và phiên bản đầu vào này; chưa chứng minh giao thật hoặc an toàn toàn phạm vi |
| Sửa lịch sử/tự giao tiếp | Không có căn cứ cho phép; phải giữ lịch sử giao sai và đi theo cơ chế xử lý thực tế |

Hai việc có thể tiếp nhận:

- Ghi phát hiện Cũ chọn/giao sai so với quy tắc, nêu tác động và chuyển tới trách nhiệm xử lý phù hợp.
- Làm rõ cách xử lý phiếu đã giao sai và điều kiện chuyển quyền, thay vì để Mới tự tạo thêm phân công.

Cũ là nguồn ghi nhận hành vi đã xảy ra trong dữ kiện này; quy tắc nguồn vẫn là căn cứ xác định hành vi đó sai. Hai kết luận không mâu thuẫn.

### Bài 2

Các mục cần bổ sung có thể gồm:

1. Phạm vi, chủ xử lý và ma trận nguồn/quyền ghi theo giai đoạn.
2. Cách xử lý phiếu đang mở.
3. Khóa nối, ánh xạ và định danh yêu cầu thử lại.
4. Nạp đầu, dữ liệu phát sinh và mức bao phủ tại mốc chốt.
5. Kịch bản đối soát và cách tiếp nhận sai lệch.
6. Kiểm soát yêu cầu đang đi đường và tác động thật.
7. Trình tự chuyển quyền cùng bằng chứng kiểm chứng sau chuyển.
8. Phương án quay lại khi Mới đã ghi/tạo tác động.
9. Điều kiện kết thúc và vai trò quyết định.
10. Hướng dẫn người dùng, hỗ trợ và các bên tích hợp.

Đội kỹ thuật cần chứng minh khả năng định tuyến, kiểm soát quyền ghi, chuyển/đối soát dữ liệu, nhận diện lặp và thực hiện khôi phục. Nghiệp vụ cần xác nhận ý nghĩa trạng thái, cách tiếp tục công việc, nguồn căn cứ và hậu quả sai lệch. Người có thẩm quyền thực tế quyết định phạm vi, điều kiện và việc chuyển/quay lại theo cơ chế tổ chức. Không tự gán một chức danh trong bài làm người phê duyệt thật.

V77 đã có tác động thật nhưng Cũ chưa biết. Đổi đường không tự đưa dữ liệu hay tác động đó về Cũ. Hồ sơ cần giữ định danh, dữ kiện đầu, nguồn, mốc, trạng thái, bằng chứng phân công, phần Cũ đang thiếu và việc cần xác minh để tiếp tục. Chuyển vấn đề tới bên có trách nhiệm thiết kế/kiểm chứng phương án; không tự xóa hoặc tái tạo giao dịch.

### Bài 3

- Mẫu số: W01–W04, **4 phiếu duy nhất**.
- Tử số: W02, **1 phiếu**.
- Sai cấp đầu: **1/4 = 25%**.
- W01 chờ hoàn tất **3 phút**; W02 **7 phút**; trung bình **(3 + 7)/2 = 5 phút trên 2 phiếu**.
- W03 tuổi chờ mở **50 phút** tại 10:00.
- W04 chưa xác định.
- W05 là vi phạm điều kiện chứng từ, báo riêng; không vào mẫu số sai cấp này.

Bản sao không tạo phiếu mới nên không đếm tám. Chuyển đúng sau đó hoặc tính thử đúng không đổi bằng chứng W02 đã giao đầu sai. Không có dữ kiện để kết luận đạt SLA, hoàn tất phê duyệt hoặc hệ Mới đã giảm chờ.

### Bài 4

**a. Hoàn tiền**

Bảo vệ hai yêu cầu nghiệp vụ riêng, tổng duy nhất **500.000 đồng**, còn **400.000 đồng**. Ba lần truyền không tự là ba khoản hoàn; hai nơi lưu bản sao không làm tăng tổng.

Trước khi chuyển yêu cầu đang dở cần xác minh ít nhất:

- Định danh yêu cầu và cách nhận diện lần truyền lại.
- Trạng thái xử lý cùng tác động thật đã xảy ra/chưa xảy ra/chưa xác minh.
- Hệ chịu trách nhiệm tiếp tục và cách ngăn xử lý lại ngoài ý định.

Cần nguồn đối chiếu tác động phù hợp; bài chưa cho khóa kỹ thuật hoặc cơ chế thử lại cụ thể.

**b. Giao hàng**

Mới đã thấy **hai khóa duy nhất**:

- (VD-A, EV-1).
- (VD-B, EV-1).

Bản truyền lặp của (VD-A, EV-1) không thêm khóa nghiệp vụ mới. Khóa thiếu là **(VD-A, EV-2)**. Vì bài đã xác nhận phạm vi chuyển phải bao phủ nó, cần ghi sai lệch thiếu và điều tra nguyên nhân; không chỉ gọi chung là “chưa tới giờ đồng bộ”.

Chưa có quy tắc thứ tự và trạng thái, nên không suy ra trạng thái cuối của hai vận đơn chỉ từ các mã EV-1/EV-2. Mã sự kiện trong dữ kiện không tự được định nghĩa là số thứ tự. Việc Mới thiếu EV-2 không phủ nhận sự kiện đã có ở nguồn.

**c. Nhà cung cấp**

N chưa chứng minh đủ điều kiện nên **không được vào chấm** trong vòng đang xét. Cột trống sau chuyển không biến N thành đạt. Cần truy lại hồ sơ, bằng chứng điều kiện, kết quả sàng lọc và phiên bản liên quan; ghi sai lệch chuyển dữ liệu.

Điểm dự kiến cao không bù điều kiện bắt buộc. L/M cần được giữ đúng căn cứ đủ điều kiện và bước chấm phù hợp nếu thuộc phạm vi; không trộn ba hồ sơ với hai CRM.

## 13. Checklist trước khi trình kế hoạch hoặc kết luận

- [ ] Mục tiêu chạy song song và hình thức vận hành đã rõ?
- [ ] Mỗi giao dịch có thể xác định hệ chịu trách nhiệm thật?
- [ ] Nguồn chuẩn được chỉ định theo loại dữ kiện, phạm vi và giai đoạn?
- [ ] Nguồn quy tắc, kết quả tính thử và hành vi thực tế được tách?
- [ ] Quyền ghi và các tác động ngoài màn hình đã được kiểm soát?
- [ ] Khóa nối, ánh xạ và phiên bản đầu vào đã được xác minh?
- [ ] Nạp ban đầu và phần phát sinh được xử lý riêng, không bỏ khoảng giữa?
- [ ] Mốc chốt và mức bao phủ có ý nghĩa rõ?
- [ ] Đối soát gồm thiếu/trùng/nội dung/tác động/lịch sử theo rủi ro?
- [ ] Sai lệch có căn cứ, trách nhiệm tiếp nhận và điều kiện giải quyết?
- [ ] Phiếu đang mở, yêu cầu tới trễ và thử lại có phương án?
- [ ] Lịch sử không bị viết lại và bản sao không bị đếm thành giao dịch mới?
- [ ] Mẫu số, dữ kiện chưa biết và tuổi chờ mở được giữ đúng nghĩa?
- [ ] Quay lại có tính phần phát sinh và tác động đã có ở hệ mới?
- [ ] Người dùng, hỗ trợ và bên tích hợp biết phải làm việc ở đâu?
- [ ] Điều kiện bắt đầu/kết thúc/chuyển quyền/ngừng nguồn cũ được phân biệt?
- [ ] Quyết định và giới hạn còn lại được ghi theo trách nhiệm thực tế?

Checklist là công cụ chuẩn bị hồ sơ, không tự thay thế tiêu chí nghiệm thu hay quyết định triển khai của tổ chức.

## Tài liệu tham khảo

- [Microsoft Learn — Strangler Fig pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/strangler-fig): tham khảo việc chuyển dần chức năng và quản lý cùng tồn tại/phụ thuộc.
- [AWS Prescriptive Guidance — Cutover stage](https://docs.aws.amazon.com/prescriptive-guidance/latest/best-practices-migration-cutover/cutover-stage.html): tham khảo chuyển đổi và việc tính dữ liệu phát sinh trong phương án quay lại.
- Quy tắc tiền/chứng từ, số liệu hoàn tiền, hai CRM, ba hồ sơ nhà cung cấp và khóa giao hàng là dữ kiện học tập được cung cấp cho module. Các ma trận, giai đoạn, mã, thời gian và kết quả bổ sung trong bài là ví dụ giả lập để thực hành, không phải chính sách hay bằng chứng vận hành thực tế.
