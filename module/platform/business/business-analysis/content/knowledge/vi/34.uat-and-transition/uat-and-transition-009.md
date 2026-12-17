# Phân biệt ký nghiệm thu nghiệp vụ với quyết định đưa vào vận hành

Một nhóm người dùng hoàn tất UAT và ký xác nhận không có nghĩa hệ thống đã đủ điều kiện nhận dữ liệu, người dùng và giao dịch thật. Bản đã kiểm tra có thể đúng nghiệp vụ trong môi trường UAT, trong khi danh mục người duyệt ở môi trường sử dụng chưa được xác nhận, dữ liệu đang xử lý chưa được đối soát hoặc đội hỗ trợ chưa biết xử lý ngoại lệ.

Ký nghiệm thu nghiệp vụ trả lời một câu hỏi về **mức đáp ứng của giải pháp đối với yêu cầu và công việc trong phạm vi đã kiểm chứng**. Quyết định đưa vào vận hành trả lời một câu hỏi khác: **có được thực hiện thay đổi trên môi trường sử dụng, cho nhóm nào, vào thời điểm nào và với các điều kiện kiểm soát nào**. Hai quyết định liên kết bằng bằng chứng nhưng không tự thay thế nhau.

Bài học thuộc chương **Nghiệm thu và chuyển đổi** của BUSINESS_ANALYSIS. Nội dung kết nối đặc tả, UAT, chuyển đổi dữ liệu, phân định trách nhiệm và đánh giá sau thay đổi. Tất cả mã, người, phiên bản, thời điểm, danh mục và số liệu bổ sung dưới đây đều là **giả lập phục vụ học tập**. Không có biên bản thật được ký, hệ thống thật được triển khai hoặc quyết định sử dụng thực tế được thực hiện trong bài.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Xác định đúng đối tượng, phạm vi và giới hạn của một xác nhận nghiệm thu nghiệp vụ.
- Liệt kê đầu vào cần cho quyết định đưa vào vận hành ngoài kết quả UAT.
- Phân biệt người xác nhận bằng chứng, người có quyền quyết định và người thực hiện chuyển đổi.
- Ghi điều kiện, rủi ro còn lại và bước bị chặn mà không dùng một chữ “đã duyệt” cho mọi hoạt động.
- Đánh giá ảnh hưởng khi bản xây dựng, cấu hình, dữ liệu hoặc phạm vi sử dụng khác với phần đã nghiệm thu.
- Lập hồ sơ quyết định có phương án tiếp tục, hoãn, giới hạn phạm vi hoặc khôi phục theo tình trạng thực tế.

## 2. Đặt hai câu hỏi khác nhau

Tên biểu mẫu có thể thay đổi giữa tổ chức. Một nơi dùng “ký UAT”, nơi khác dùng “xác nhận nghiệm thu nghiệp vụ”. Một cơ chế quản trị có thể gom nhiều xác nhận vào một hồ sơ. Điều cần giữ là **nghĩa của từng xác nhận**, người có quyền và đầu vào cho từng quyết định.

| Mặt so sánh | Nghiệm thu nghiệp vụ | Quyết định đưa vào vận hành |
|---|---|---|
| Câu hỏi chính | Giải pháp có đáp ứng yêu cầu/công việc đã được xác nhận trong phạm vi kiểm chứng không? | Thay đổi cụ thể có được áp dụng cho môi trường sử dụng trong điều kiện hiện tại không? |
| Đối tượng | Yêu cầu, tác vụ, bản xây dựng/cấu hình, dữ liệu và kết quả UAT xác định | Gói chuyển đổi, môi trường, cấu hình, dữ liệu, người dùng, lịch và biện pháp vận hành xác định |
| Căn cứ trực tiếp | Tiêu chí chấp nhận, ca, kết quả, phát hiện, kiểm chứng lại và giới hạn | Kết quả nghiệm thu cùng bằng chứng sẵn sàng kỹ thuật, dữ liệu, quyền, hỗ trợ, chuyển đổi và khôi phục |
| Người quyết định | Người được giao quyền chấp nhận nghiệp vụ trong phạm vi | Người/cơ chế có quyền cho phép thay đổi môi trường sử dụng |
| Thời điểm | Sau khi có đủ cơ sở đánh giá phần nghiệp vụ đang xét | Khi xem xét các điều kiện áp dụng thay đổi tại thời điểm cụ thể |
| Kết quả có thể có | Chấp nhận phần xác định, chưa chấp nhận, chưa đủ bằng chứng, chấp nhận có điều kiện theo cơ chế hợp lệ | Cho phép theo phạm vi/điều kiện, hoãn, chưa cho phép hoặc xem xét lại kế hoạch |
| Giới hạn | Không chứng minh mọi tình huống tương lai, mọi cấu hình hoặc giá trị thực tế sau sử dụng | Không tự làm những lỗi/chưa kiểm chứng trong UAT trở thành đạt, không tự xác nhận lợi ích đã hiện thực hóa |

Trong bài, dùng hai hồ sơ riêng để dễ nhìn. Nếu một tổ chức dùng cùng một biên bản, vẫn cần tách các mục, căn cứ và người xác nhận. Một chữ ký chung chung không nên buộc người đọc đoán “đã đồng ý điều gì”.

Không suy quyền từ chức danh đơn thuần. Người là giám đốc trong quy tắc duyệt phiếu không tự trở thành người phê duyệt mọi bản phần mềm. Người triển khai kỹ thuật có khả năng bấm thực hiện không tự có quyền quyết định rủi ro nghiệp vụ hoặc mở phạm vi sử dụng.

## 3. Chuỗi bằng chứng không phải chuỗi phê duyệt tự động

Có thể hình dung các lớp:

    Yêu cầu/tiêu chí có hiệu lực
        → bằng chứng kiểm chứng và UAT
        → xác nhận nghiệm thu nghiệp vụ có phạm vi
        → đánh giá sẵn sàng chuyển đổi/vận hành
        → quyết định áp dụng thay đổi cụ thể
        → thực hiện, quan sát và xác nhận trạng thái sau chuyển đổi
        → đánh giá kết quả nghiệp vụ/giá trị sau sử dụng

Mũi tên biểu diễn đầu vào và quan hệ theo dõi, không có nghĩa hoàn thành lớp trước thì lớp sau tự được phê duyệt. Một lớp có bằng chứng mới có thể yêu cầu xem xét lại lớp trước. Ví dụ, cấu hình ngưỡng tiền khác với bản UAT làm thay đổi điều đã được kiểm chứng, không chỉ thêm một công việc vận hành.

### 3.1. Không đánh đồng bốn trạng thái

- **Đã kiểm tra:** đã thực hiện một hoạt động và có kết quả; kết quả có thể đạt hoặc chưa đạt.
- **Đã nghiệm thu trong phạm vi:** đúng người có quyền đã chấp nhận đối tượng/phiên bản đã nêu dựa trên hồ sơ tương ứng.
- **Được phép áp dụng thay đổi:** có quyết định về môi trường, thời điểm, phạm vi và điều kiện thực hiện.
- **Đã áp dụng ổn định/đã tạo giá trị:** cần bằng chứng sau khi thực hiện và sau sử dụng; không tự suy từ quyền được triển khai.

Một lịch triển khai, lời mời họp hoặc việc gửi báo cáo không phải quyết định cho phép. Một quyết định cho phép cũng không là bằng chứng các bước thực tế đã được thực hiện đúng.

### 3.2. Phân biệt điều kiện chưa xong với công việc theo dõi sau

Nếu một điều kiện bắt buộc phải hoàn tất trước khi áp dụng thay đổi, chưa xong thì bước liên quan còn bị chặn. Nếu một công việc được phép theo dõi sau, ghi thời hạn, chủ trách nhiệm, tiêu chí và hệ quả khi không hoàn tất. Không chuyển một kiểm soát chưa đạt thành việc “tối ưu sau” chỉ để giữ lịch.

Cơ chế chấp nhận có điều kiện cần được tổ chức cho phép và đúng người xác nhận. Hồ sơ phải nêu hoạt động nào được phép trước/sau điều kiện; không mặc định mọi điều kiện đóng thì hệ thống được vận hành mà không cần quyết định tiếp.

## 4. Tình huống xuyên suốt: đưa quy trình duyệt phiếu vào sử dụng

### 4.1. Dữ kiện nghiệp vụ bắt buộc

Quy trình dùng đồng Việt Nam:

1. Kiểm tra số tiền là **số nguyên dương**; không tự làm tròn số thập phân để đi tiếp.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung **trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ, đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp không phải ghi nhận quyết định đã duyệt. Cấp đúng chưa chứng minh cá nhân đang thao tác có quyền với phiếu. Quyền theo đơn vị, danh tính, ủy quyền và hiệu lực cần nguồn xác nhận riêng nếu thuộc phạm vi triển khai.

### 4.2. Bối cảnh giả lập để phân tích hai quyết định

Giả định phiên bản **APP-PH RC1**, cấu hình quy tắc **RULE-PH 1.0** và hồ sơ **RQ-PH 1.0** đã được dùng trong môi trường UAT riêng. Nghiệp vụ đề xuất áp dụng cho đơn vị **DV-A**; chưa có quyết định mở rộng cho DV-B hoặc toàn tổ chức.

UAT sử dụng danh mục người duyệt và dữ liệu thử có phiên bản. Môi trường sử dụng có danh mục và dữ liệu thật khác về nội dung. Chưa thể xem việc dùng cùng tên bảng hoặc cùng bản xây dựng là bằng chứng hai môi trường có cùng nghĩa vụ được đáp ứng.

Các mã/ngày trong bài được đặt để liên kết hồ sơ. Chúng không là tình trạng của một dự án thật và không tự tạo yêu cầu sửa tệp/tác động ngoài bài.

### 4.3. Phân vai giả lập

| Người | Vai trò/thẩm quyền được giả định cho bài |
|---|---|
| Lan | Chủ quy trình, có quyền chấp nhận nghiệp vụ của phạm vi DV-A được nêu trong hồ sơ UAT |
| Quân | Có quyền quyết định cho phép áp dụng thay đổi cụ thể trong môi trường sử dụng, dựa trên các điều kiện đã thống nhất |
| Minh | Đầu mối kỹ thuật chuẩn bị gói/bản, phân tích khác biệt và thực hiện các bước kỹ thuật khi có quyền thực hiện tương ứng |
| An | Đầu mối dữ liệu chuyển đổi và đối soát, cung cấp nguồn/mốc/kết quả kiểm tra |
| Hòa | Đầu mối vận hành/hỗ trợ, chuẩn bị giám sát, tiếp nhận và kế hoạch xử lý ngoại lệ |
| Hạnh | Người kiểm chứng bằng chứng theo tiêu chí, không tự thay Lan/Quân quyết định ngoài quyền |
| Thảo | BA duy trì phạm vi, truy vết, câu hỏi và hồ sơ quyết định, điều phối các điểm còn mở |

Trong mô hình, Quân không tự được quyền bỏ một quy tắc nghiệp vụ bắt buộc hoặc chính sách ngoài thẩm quyền chỉ vì có quyền chọn lịch áp dụng. Nếu có yêu cầu thay đổi/ngoại lệ, cần đúng người và cơ chế cho nội dung đó. Các vai trò trên không suy từ cấp duyệt phiếu.

## 5. Một hồ sơ nghiệm thu nghiệp vụ cần đủ phạm vi

Giả định **UAT-SUM-01** tổng hợp các bằng chứng sau trên APP-PH RC1/RULE-PH 1.0 ở môi trường UAT:

| Nhóm | Bằng chứng giả lập được cung cấp | Giới hạn |
|---|---|---|
| Quy tắc lõi | 14 ca kết hợp tiền/chứng từ đã đạt; có phản hồi và quan sát tác động đủ cho từng ca | Tập giá trị xác định, không tự là mọi định dạng hoặc mọi dữ liệu |
| Bổ sung và gửi lại | Hai hành trình dưới/tại ngưỡng hoàn tất theo tiêu chí; chưa chọn/tạo cấp trước đủ chứng từ | Danh mục chứng từ thử và cấu hình UAT được xác định |
| Quyền và công việc người duyệt | Các ca bắt buộc của ma trận quyền UAT đã đạt trong phạm vi DV-A đã chốt | Chưa xác nhận danh mục tài khoản/người nhận của môi trường sử dụng |
| Lịch sử/báo cáo | Các ca phân công đầu, sửa, chưa bắt đầu và thiếu mốc đáp ứng định nghĩa | Dữ liệu mẫu và nguồn mốc UAT; chưa là dữ liệu thật sau chuyển đổi |
| Sử dụng | Đại diện các vai trò đã chọn hoàn thành các tác vụ theo tiêu chí đã chốt | Giới hạn nhóm, kênh, thiết bị và điều kiện được ghi trong hồ sơ, không đại diện mọi người tương lai |

Đây là **kết quả giả lập được cho** để phân tích quyết định, không phải các phép thử do bài thực hiện. 14 ca lõi dùng bảy giá trị 0; -10; 1,5; 1; 19.999.999; 20.000.000; 20.000.001 với chứng từ đủ/thiếu. Sáu ca dừng ở tiền, bốn ca trả bổ sung, bốn ca đủ điều kiện chọn hai trưởng bộ phận/hai giám đốc. Các hành trình bổ sung và kiểm tra khác có liên kết riêng, không cộng trùng để nâng tỷ lệ.

Hồ sơ còn nêu danh sách phạm vi chưa được chứng minh bằng UAT: tải và độ sẵn sàng môi trường sử dụng, dữ liệu đang xử lý khi chuyển đổi, danh mục người nhận thật, kế hoạch khôi phục và khả năng trực hỗ trợ tại mốc áp dụng. Những phần này được chuyển đến đánh giá sẵn sàng, không gắn nhãn đã đạt do UAT-SUM-01 có kết quả thuận lợi.

### 5.1. Mẫu xác nhận D-ACC-01

Giả định Lan xác nhận ngày học tập **12/07/2027 lúc 16:00, UTC+7**:

> Chấp nhận nghiệp vụ các tác vụ tiếp nhận, bổ sung, chọn cấp, quyền và báo cáo trong phạm vi RQ-PH 1.0, APP-PH RC1, RULE-PH 1.0 và bằng chứng UAT-SUM-01 của DV-A. Giới hạn dữ liệu, nhóm tham gia, kênh và môi trường được giữ trong hồ sơ. Xác nhận này là đầu vào cho đánh giá sẵn sàng, không tự cho phép áp dụng thay đổi lên môi trường sử dụng hoặc mở rộng phạm vi.

Câu giới hạn giúp tránh một suy luận có thể dẫn đến hành động sai. Nó không làm rỗng ý nghĩa nghiệm thu: Lan vẫn xác nhận phần nghiệp vụ đã có đủ cơ sở trong phạm vi thẩm quyền giả lập.

### 5.2. Những điều không tự suy ra

D-ACC-01 không chứng minh cấu hình thật giống UAT, danh mục người duyệt thật đầy đủ, mọi phiếu cũ đã chuyển đúng hoặc có người tiếp nhận hỗ trợ. Nó cũng chưa chứng minh giảm chờ, giảm chi phí hoặc người dùng đã nhận giá trị sau thay đổi.

Nếu có phát hiện mới cho thấy lỗi nghiệp vụ trong phạm vi đã chấp nhận, đánh giá lại ảnh hưởng và quyết định cũ. Không dùng chữ ký để bác bỏ bằng chứng mới hoặc khẳng định hồ sơ không thể cần cập nhật.

## 6. Đánh giá sẵn sàng cho một thay đổi cụ thể

Câu hỏi không phải “sản phẩm có tốt không?” mà là “gói thay đổi này có được áp dụng cho phạm vi này, vào mốc này, với dữ liệu và điều kiện hiện tại không?”. Cần nhận diện chính xác bản xây dựng, cấu hình, môi trường, người dùng và dữ liệu.

Bảng dưới đây là **ảnh chụp giả lập** để chuẩn bị phiên quyết định ngày 13/07/2027, chưa có quyền thực hiện thay đổi lên môi trường sử dụng:

| Mã điều kiện | Nội dung | Tình trạng theo dữ kiện học tập | Ảnh hưởng |
|---|---|---|---|
| RDY-01 | Cơ sở nghiệm thu nghiệp vụ phù hợp gói đề nghị | Có D-ACC-01 cho RC1/RULE-PH 1.0/DV-A | Đầu vào nghiệp vụ đã có trong phạm vi; cần kiểm tra mọi khác biệt sau đó |
| RDY-02 | Đúng bản và cấu hình có thể nhận diện | Gói đề nghị là RC1, nhưng bản danh mục người duyệt thật chưa có xác nhận hiệu lực/đủ phạm vi | Chưa đủ để phân công đúng cá nhân và xử lý ngoại lệ |
| RDY-03 | Dữ liệu đang xử lý được chuyển đúng nghĩa | Diễn tập có đủ mã phiếu nhưng mất một số mốc/lịch sử | Chặn kết luận dữ liệu đủ/đúng cho công việc và báo cáo |
| RDY-04 | Quyền và danh mục môi trường sử dụng đã được kiểm tra | Ma trận UAT đã có, chưa đối chiếu đủ với tài khoản/danh mục thật | Không lấy tài khoản thử làm bằng chứng quyền thật |
| RDY-05 | Mức chất lượng theo điều kiện sử dụng | Chưa có đủ hồ sơ điều kiện tải và kết quả liên quan được xác nhận | Chưa kết luận chất lượng ở điều kiện dự kiến |
| RDY-06 | Cách dừng, khôi phục hoặc tiếp tục khi có sự cố | Có bản nháp bước kỹ thuật; chưa có bằng chứng diễn tập phù hợp và tiêu chí/đầu mối đã chốt | Chưa đủ cơ sở xử lý khi có tác động mới sau thay đổi |
| RDY-07 | Hỗ trợ/giám sát/tiếp nhận công việc | Hòa có bản dự thảo, ca trực và đầu mối tiếp nhận chưa xác nhận đủ | Có nguy cơ sự cố/phiếu ngoại lệ không có người nhận |
| RDY-08 | Thông tin cho người dùng và phạm vi mở | Tài liệu hướng dẫn đang chuẩn bị; đề xuất chỉ DV-A, chưa có quyền mở DV-B | Phải giữ phạm vi, lịch và điều kiện truyền đạt rõ |

Có điều kiện đạt trong UAT nhưng chưa đạt cho môi trường sử dụng là điều có thể xảy ra vì đối tượng/bằng chứng khác nhau. Nó không tự phủ nhận mọi kết quả UAT, nhưng không được dùng D-ACC-01 để điền các ô còn thiếu thành đạt.

Các điều kiện thực tế phụ thuộc loại thay đổi. Không phải mọi dự án đều cần cùng một bảng, nhưng phần nào có ảnh hưởng phải có căn cứ. Nếu không áp dụng, ghi lý do/phạm vi; không dùng “không áp dụng” để bỏ qua một phụ thuộc chưa hiểu.

### 6.1. Bản giống tên chưa chắc giống nghĩa

Cần biết cấu hình nào điều khiển ngưỡng, danh mục người duyệt, quyền và kết nối. Một bản RC1 đã đạt nhưng dùng danh mục không đúng hiệu lực vẫn có thể không tìm được người nhận hoặc phân công sai cá nhân. Một quy tắc đã đổi từ “từ 20 triệu” thành “trên 20 triệu” làm thay đổi nghiệp vụ dù tên phiên bản ứng dụng không đổi.

Giữ định danh bản/gói và cấu hình đủ ổn định, so sánh thay đổi và đánh giá phần nào cần kiểm chứng lại. Không chỉ kiểm tra tên tệp hoặc câu “cùng bản”. Nhóm kỹ thuật cung cấp cách nhận diện phù hợp; BA liên kết khác biệt với yêu cầu và công việc.

### 6.2. Điểm mở cần đầu ra và người xác nhận

“Đợi vận hành sẵn sàng” chưa chỉ ra phải cung cấp gì. Có thể cần danh mục người trực đã tiếp nhận, kịch bản cảnh báo, quy trình xử lý phiếu không có người nhận và kết quả diễn tập. Mỗi điểm cần chủ xử lý, đầu ra, tiêu chí, người kiểm chứng và người có quyền xác nhận.

Nếu thời hạn hoặc đầu mối chưa được giao, ghi chờ phân công/xác nhận. Không gõ một tên vào bảng rồi xem người đó đã cam kết. Vai trò có trong sơ đồ không đủ chứng minh ca trực hoặc người thay thế đã nhận nhiệm vụ.

## 7. Chuyển đổi dữ liệu: số lượng khớp chưa đủ

### 7.1. Bộ MIG-01 giả lập

Giả định An chuẩn bị một ảnh chụp nguồn để diễn tập, gồm **100 mã phiếu duy nhất** của DV-A, cùng tại một mốc đã chốt. Mọi số tiền đều nguyên dương:

- **40 phiếu thiếu chứng từ**, đang cần bổ sung, chưa có cấp hoặc phân công. Chúng không được biến thành phiếu đã phân công trong lúc chuyển dữ liệu.
- **60 phiếu đủ chứng từ đã được phân công lần đầu**. Theo tiền và trạng thái hiện tại, 32 phiếu thuộc trưởng bộ phận, 28 thuộc giám đốc.
- Trong 60 phiếu có **ba phiếu chọn sai cấp ban đầu rồi đã sửa đúng**. Nguồn giữ đủ cấp ban đầu, thời điểm đầu và lịch sử sửa. Ba phiếu không phải ba mã phiếu bổ sung ngoài 60.
- Trong 60 phiếu có **20 đã bắt đầu xem xét**, **40 chưa bắt đầu** ở mốc nguồn. Nguồn có mốc phân công ban đầu của cả 60 và mốc bắt đầu đáng tin cậy của 20 phiếu đã bắt đầu.

Các nhóm 32/28, ba lỗi cũ và 20/40 là các cách phân tách khác nhau của cùng 60 phiếu, không được cộng thành các tổng phiếu mới. Bộ này độc lập với các ca UAT-SUM-01; không dùng 14 ca quy tắc làm mẫu số cho báo cáo của MIG-01.

### 7.2. Kết quả diễn tập cần được xử lý

Giả định đầu ra thử **MIG-TRIAL 0.1** có đủ 100 mã, mỗi mã đúng một dòng, không có mã lạ; trạng thái hiện tại và cấp hiện tại trông khớp. Tuy nhiên:

- Bốn phiếu đủ điều kiện mất mốc phân công ban đầu, được thay bằng thời điểm nhập dữ liệu thử.
- Ba phiếu từng sai cấp nằm trong nhóm bốn phiếu này; ở đích cũng mất thông tin cấp sai ban đầu, chỉ giữ cấp hiện tại.
- Không có bằng chứng cho phép xem mốc nhập thử là mốc nghiệp vụ ban đầu.

Như vậy tổng số và tập mã khớp nhưng nghĩa dữ liệu không còn đầy đủ. Báo cáo chỉ đọc cấp hiện tại có thể báo 0% sai cấp ban đầu, trái với nguồn. Chờ tính từ thời điểm nhập thử cũng không còn phản ánh khoảng đã chờ.

Việc ba phiếu thuộc nhóm bốn giúp xác định phạm vi, không được báo có bảy phiếu khác nhau bị ảnh hưởng. Cần kiểm tra từng khóa và trường/lịch sử, không chỉ số lượng tổng.

### 7.3. Các phép đo phải giữ qua chuyển đổi

Trong mô hình học tập, định nghĩa đã được làm rõ:

    Thời gian chờ = mốc thực sự bắt đầu xem xét
                     − mốc phân công ban đầu vào hàng đợi

    Tỷ lệ sai cấp ban đầu = số phiếu đủ điều kiện chọn sai cấp lần đầu
                            / số phiếu đủ điều kiện đã phân công lần đầu

Với MIG-01, tỷ lệ nguồn là **3/60 = 5%**. Sửa cấp không xóa lỗi ban đầu. Không thêm 40 phiếu thiếu chứng từ vào mẫu số để làm thành 3%; chúng chưa thuộc nhóm đủ điều kiện đã phân công.

Không có các thời điểm từng phiếu trong đề nên không tính được trung bình chờ. Có thể kiểm tra yêu cầu bảo toàn mốc/lịch sử và phân loại: 20 đã bắt đầu, 40 chưa bắt đầu trong nhóm đủ điều kiện. Nhóm chưa bắt đầu cần số lượng/tuổi chờ tại mốc tương ứng; đã bắt đầu nhưng thiếu mốc phải báo thiếu dữ liệu, không đổi thành chưa bắt đầu hoặc không phút.

Mẫu số không có phần tử ở một nhóm khác là tỷ lệ chưa xác định, không tự là 0%. Thời gian bổ sung trước khi đủ điều kiện vào hàng đợi là đoạn khác nếu cần đo toàn hành trình; không lấy mốc tạo phiếu thiếu chứng từ thay mốc phân công trong định nghĩa này.

### 7.4. Điều kiện để cung cấp bằng chứng dữ liệu đúng

Cần sửa ánh xạ/chuyển đổi, chạy lại trong phạm vi kiểm soát và đối chiếu:

- Tập mã, tính duy nhất, số lượng và các đối tượng liên quan.
- Tiền, chứng từ, trạng thái, cấp hiện tại và quyền/trách nhiệm tiếp tục.
- Phân công đầu, thời điểm, lịch sử sửa và mốc thực bắt đầu.
- Nhóm chưa đủ điều kiện, đã phân công, đã bắt đầu/chưa bắt đầu và trường hợp thiếu dữ liệu.
- Báo cáo/tra cứu nghiệp vụ trước/sau với cùng định nghĩa, mốc và phạm vi thích hợp.

Cần nguồn tin cậy nếu khôi phục dữ liệu. Không bịa mốc, lấy thời điểm hoàn tất hoặc một giá trị trung bình để điền đủ. Nếu nguồn thật thiếu, ghi giới hạn và trình cách xử lý phù hợp; dữ liệu trông đủ trường chưa là dữ liệu đúng.

Một lần diễn tập đạt không tự làm dữ liệu tại thời điểm áp dụng thật bất biến. Cần xác định cách lấy mốc cuối, kiểm soát thay đổi phát sinh trong quá trình và đối soát phần chênh theo thiết kế được xác nhận. Không tự giả định mọi công việc sẽ ngừng thay đổi trong khi chuyển.

## 8. Hỗ trợ, giám sát và khả năng phục hồi là đầu vào quyết định

### 8.1. Có người dùng được và có người tiếp nhận được

Người dùng cần hướng dẫn tác vụ, quyền, thời điểm chuyển đổi và cách liên hệ khi kết quả chưa rõ. Đội hỗ trợ cần biết trạng thái hệ thống, mã phiếu, bước đã hoàn tất, phần chưa biết và hành động được phép. Hai bộ thông tin có thể khác mức chi tiết nhưng phải cùng nghĩa.

Một phiếu không có người nhận không nên biến thành “đã phân công” chỉ để người dùng không thấy lỗi. Một phản hồi chậm không tự chứng minh chưa xử lý để người dùng gửi một ý định mới. Quy tắc ngoại lệ cần được xác nhận và có đầu mối nhận đến kết quả, không chỉ có địa chỉ một hộp thư chung.

### 8.2. Quan sát điều có ý nghĩa với công việc

Cần nhận biết không chỉ tiến trình đang chạy mà cả tác vụ: gửi phiếu, bổ sung, chọn cấp, mở hàng đợi đúng quyền và dữ liệu báo cáo. Dịch vụ trả phản hồi vẫn có thể chọn sai cấp hoặc ghi thiếu mốc.

Nếu đặt ngưỡng cảnh báo hoặc tiêu chí tiếp tục/dừng, phải nêu chỉ số, điều kiện, cửa sổ, nguồn đo và người hành động. Không lấy một con số phổ biến làm ngưỡng đã chốt. Khi chưa có, RDY-05/RDY-07 còn điểm cần làm rõ; không ghi chỉ cần có biểu đồ là đủ.

### 8.3. Khôi phục trước và sau tác động mới không giống nhau

Trước khi có giao dịch/dữ liệu mới, quay lại một cấu hình hoặc gói trước có thể ít phức tạp hơn. Sau khi người dùng đã tạo/sửa phiếu, phân công hoặc quyết định, cần bảo toàn và đối soát các thay đổi đó.

Khôi phục một ảnh dữ liệu cũ có thể làm mất công việc mới hoặc tạo lệch với hệ thống khác. Không tự coi “có bản sao lưu” là đủ cho mọi tình huống khôi phục. Cần phạm vi, điều kiện kích hoạt, người quyết định, các bước, nguồn dữ liệu, tiêu chí kiểm chứng và trách nhiệm sau đó.

Có thể có lựa chọn tiếp tục sửa trong trạng thái hiện tại, dừng một phần, chuyển quy trình tạm được phép hoặc quay lại phần trước. Không phải mọi tác động nghiệp vụ đều đảo ngược được hoặc được phép đảo ngược. Phương án cụ thể cần nhóm kỹ thuật/vận hành và người chịu trách nhiệm nghiệp vụ đánh giá, diễn tập phù hợp rồi trình quyết định.

### 8.4. Điểm dừng phải có người và quyền

Nếu bằng chứng chuyển đổi không khớp, danh mục người nhận thiếu hoặc một tác vụ bắt buộc không thực hiện được, ai có quyền giữ/dừng bước tiếp? Ai cung cấp dữ kiện, ai quyết định khôi phục, ai thực hiện và ai xác nhận trạng thái an toàn?

Cần chốt những câu hỏi đó trước, có cách liên lạc và người thay thế theo cơ chế thực tế. Không đợi khi có sự cố mới hỏi ai được quyết định. Đồng thời không giao cho BA hoặc người vận hành quyền tác động vượt nhiệm vụ đã được phân công.

## 9. Mẫu quyết định chưa cho phép áp dụng thay đổi

Giả định phiên xem xét ngày **13/07/2027 lúc 10:00, UTC+7** sử dụng D-ACC-01 và bảng RDY. Chưa có quyền triển khai được xác nhận trước phiên này; một thời gian áp dụng đang nằm trong kế hoạch chỉ là thời gian đề xuất.

### 9.1. Hồ sơ D-OP-01 — quyết định giả lập

| Trường | Nội dung |
|---|---|
| Đối tượng | Đề nghị áp dụng APP-PH RC1/RULE-PH 1.0 cho DV-A tại môi trường sử dụng đã định danh |
| Đầu vào nghiệp vụ | D-ACC-01/UAT-SUM-01 có hiệu lực cho phạm vi được ghi |
| Bằng chứng còn thiếu/không khớp | RDY-02/03/04/05/06/07/08 như bảng; riêng dữ liệu MIG-TRIAL 0.1 có sai lệch đã xác nhận |
| Kết luận | Phần nghiệm thu nghiệp vụ có cơ sở trong môi trường đã kiểm chứng; gói áp dụng hiện tại chưa đủ điều kiện cho phép |
| Quyết định của Quân | Chưa cho phép áp dụng thay đổi lên môi trường sử dụng theo đề nghị này; tiếp tục chuẩn bị/sửa/diễn tập trong phạm vi kiểm soát được giao |
| Giới hạn | Không mở DV-A hoặc DV-B chỉ từ D-ACC-01; không coi lịch dự kiến là quyền thực hiện |
| Điều kiện xem xét lại | Cung cấp hồ sơ sẵn sàng đã xử lý các điểm liên quan, gói/phiên bản cuối và bằng chứng kiểm chứng; có chủ trách nhiệm và phạm vi rõ |
| Hiệu lực sau đóng công việc | Hoàn tất điều kiện làm đủ đầu vào xem xét lại, chưa tự tạo quyền áp dụng; Quân cần quyết định mới theo hồ sơ cuối |
| Lịch sử | Giữ kết quả UAT, diễn tập dữ liệu và quyết định này; hồ sơ mới dẫn lại phần được thay thế |

No-go, hay chưa cho phép ở một mốc, là quyết định về **đề nghị hiện tại**. Nó không tự hủy kết quả nghiệm thu hoặc khẳng định sản phẩm không có giá trị. Nó chỉ ra phần chưa đủ cơ sở để hành động trong môi trường sử dụng.

### 9.2. Công việc cụ thể để chuẩn bị xem xét lại

| Mã | Đầu ra cần có | Đầu mối giả lập cần tổ chức | Kiểm chứng/xác nhận cần |
|---|---|---|---|
| A1 | Danh mục người nhận đúng hiệu lực và đối chiếu quyền thật cho DV-A | Lan phối hợp người quản lý danh mục/quyền; Minh cung cấp cách áp dụng | Người có trách nhiệm danh mục/quyền xác nhận; Hạnh kiểm chứng các ca/đối chiếu theo phạm vi |
| A2 | Sửa chuyển đổi và đối soát lại dữ liệu MIG-01 cùng cách chốt dữ liệu cuối | An phối hợp Minh | Hạnh kiểm chứng mã/trường/lịch sử/chỉ số; chủ dữ liệu/nghiệp vụ xác nhận nghĩa và giới hạn |
| A3 | Hồ sơ điều kiện tải/chất lượng và kết quả phù hợp phạm vi sử dụng | Minh phối hợp vận hành/chủ sản phẩm | Người kiểm chứng và người chịu trách nhiệm yêu cầu chất lượng xác nhận phần được giao |
| A4 | Kế hoạch dừng/khôi phục/tiếp tục cùng bằng chứng diễn tập phù hợp | Hòa phối hợp Minh/An và chủ quy trình | Xác nhận bước, quyền, dữ liệu sau tác động mới, điều kiện kích hoạt và kiểm chứng |
| A5 | Người trực/đầu mối ngoại lệ đã tiếp nhận, hướng dẫn và kênh liên hệ đúng phạm vi | Hòa phối hợp Lan/Thảo | Kiểm tra người nhận, tác vụ hỗ trợ và thông tin cho người dùng |
| A6 | Hồ sơ đề nghị cuối, phạm vi DV-A, bản/cấu hình và lịch được cập nhật | Thảo tổng hợp từ các chủ trách nhiệm | Quân xem xét và quyết định; không gắn phê duyệt khi mới gửi |

Đây là phân công **giả định phục vụ bài**, cần được người nhận xác nhận trong một tình huống thật. Thời hạn cụ thể chưa được cung cấp; ghi chờ thống nhất hạn và ảnh hưởng đến lịch đề xuất, không tự tạo ngày đã cam kết. Người kiểm chứng đạt một đầu ra không tự đóng toàn bộ A1–A6 hoặc thay Quân cho phép áp dụng.

### 9.3. Nếu chỉ có một phần có thể sử dụng

Nhóm có thể đề xuất giới hạn phạm vi, nhưng phải phân tích liệu phần đó thật sự tách được không: có dùng chung dữ liệu, quyền, danh mục, chuyển trạng thái hoặc phụ thuộc nào chưa đủ không? Giới hạn phải thực thi và kiểm chứng được, không chỉ viết “chỉ người dùng ít tiền” rồi để mọi tài khoản gọi được đường còn lỗi.

Một phần không thể tách an toàn vẫn bị ảnh hưởng bởi điều kiện chung. Không dùng khái niệm “thử nhỏ” để tự cho phép vi phạm kiểm soát bắt buộc. Nếu có phương án giới hạn khả thi, hồ sơ mới cần bằng chứng, người chịu trách nhiệm, điều kiện dừng và đúng quyết định cho phạm vi đó.

## 10. Khi bản hoặc phạm vi thay đổi sau ký nghiệm thu

Một chữ ký không tự bao phủ mọi thay đổi sau đó. BA cần liên kết điều chỉnh với phần đã kiểm chứng và quyết định nào cần được xem xét lại.

| Thay đổi giả lập | Câu hỏi ảnh hưởng | Cách quản lý |
|---|---|---|
| Sửa ngưỡng tiền/điều kiện dưới–từ | Có đổi quy tắc đã xác nhận không, những ca nào bị ảnh hưởng? | Không tự đổi dữ kiện; nếu có đề nghị thay đổi thật cần đúng quyền, phiên bản và kiểm chứng |
| Thay danh mục người duyệt hoặc hiệu lực | Cấp/quyền/người nhận có còn phù hợp không? | Xác nhận danh mục, phạm vi và các ca liên quan; không chỉ nhìn số tài khoản |
| Sửa thuật toán/ánh xạ chuyển đổi | Mốc/lịch sử/trạng thái có được giữ đúng không? | Diễn tập/đối soát phần ảnh hưởng, giữ bản trước/sau |
| RC2 thay RC1 sau sửa kỹ thuật | Có chạm hành vi, cấu hình, dữ liệu hoặc chất lượng đã chấp nhận không? | Phân tích thay đổi, chọn kiểm chứng lại/hồi quy tương xứng, xác nhận đối tượng cuối |
| Mở DV-B hoặc thêm kênh/nhóm người dùng | Quyền, dữ liệu, tải, hỗ trợ và tác vụ khác gì? | Phạm vi mới cần bằng chứng/đánh giá, không suy từ DV-A |
| Dời lịch áp dụng | Người trực, dữ liệu tại mốc, phụ thuộc và quyết định có còn phù hợp không? | Đánh giá lại điều kiện có phụ thuộc thời gian và hiệu lực quyết định |

Không bắt mọi sửa nhỏ phải làm lại toàn bộ UAT, nhưng cũng không mặc định “đã ký rồi” nên không cần kiểm tra gì. Người có chuyên môn cung cấp ảnh hưởng và bằng chứng; người có quyền xác nhận đúng phần đối tượng cuối theo cơ chế được giao.

Nếu phát hiện một lỗi nghiệp vụ mới sau nghiệm thu, giữ hồ sơ gốc và mở phát hiện có căn cứ. Xem xét phạm vi chấp nhận bị ảnh hưởng, điều kiện vận hành và quyết định tiếp theo. Không xóa lỗi hoặc sửa ngày xác nhận để giữ lịch sử đẹp.

## 11. Quyết định cho phép cần nói cụ thể điều được phép

Giả sử ở một lượt sau các đầu ra đã có đủ bằng chứng và người có quyền sẵn sàng xem xét, hồ sơ cho phép vẫn cần xác định:

- Gói/bản/cấu hình và môi trường áp dụng cuối cùng.
- Đơn vị, nhóm tài khoản, chức năng, dữ liệu và kênh được mở.
- Mốc/cửa sổ áp dụng cùng điều kiện bắt đầu có hiệu lực.
- Chủ điều phối, người thực hiện và điểm bàn giao giữa các nhóm.
- Cách quan sát/kết thúc từng bước, kiểm tra dữ liệu/quyền/tác vụ sau áp dụng.
- Tiêu chí giữ/dừng, người có quyền quyết định hướng xử lý và phương án dữ liệu khi có tác động mới.
- Hỗ trợ, truyền đạt, theo dõi tăng cường và trách nhiệm còn lại.
- Phần chưa được phép, điểm cần quyết định sau và lịch sử thay thế hồ sơ trước.

Đây là **khung nội dung**, chưa phải thông báo A1–A6 đã hoàn tất hoặc một quyết định mới đã được ký trong tình huống. Chưa có dữ kiện đó thì trạng thái D-OP-01 vẫn là chưa cho phép.

### 11.1. Người thực hiện phải biết điểm chặn

Một người có quyền chạy công cụ không nên chỉ nhận câu “Lan ký rồi, cứ làm”. Gói bàn giao cần liên kết quyết định đúng phạm vi và điều kiện hiện hành. Nếu đầu vào khác với hồ sơ, người điều phối báo khác biệt và chuyển đúng người có quyền trước bước bị ảnh hưởng.

Điều này là nội dung thiết kế trách nhiệm của quy trình, không phải yêu cầu xin lại một quyền đã có cho mọi thao tác thông thường. Khi hồ sơ đã đủ và hoạt động nằm trong quyền được giao, người thực hiện tiếp tục theo kế hoạch. Khi đối tượng/phạm vi hoặc điều kiện thay đổi, cần đúng quyết định về thay đổi đó.

### 11.2. Thông tin cho người dùng cần cùng phạm vi

Thông báo khi nào dùng, công việc nào tạm dừng/tiếp tục, dữ liệu nào cần kiểm tra, ai hỗ trợ và cách nhận biết kết quả chưa rõ. Không thông báo “toàn tổ chức đã có thể dùng” khi quyết định chỉ bao phủ DV-A.

Một tài liệu đào tạo đã có chưa chứng minh người dùng biết cách thao tác hoặc có người hỗ trợ khi bị chặn. Cần cách chuẩn bị tương xứng nhóm sử dụng; ghi giới hạn và đầu mối thay vì lấy một đường dẫn tài liệu làm toàn bộ bằng chứng sẵn sàng con người.

## 12. Xác nhận sau áp dụng và đánh giá giá trị là các bước tiếp

Ngay cả khi có quyết định cho phép, còn phải xác nhận công việc đã được thực hiện và trạng thái sau đó. Theo dõi có thể gồm phiên bản/cấu hình thực, dữ liệu đối soát, quyền, tác vụ cốt lõi, lỗi/ngoại lệ, nhóm chờ và trách nhiệm hỗ trợ.

### 12.1. Ba câu kết luận khác nhau

| Câu kết luận | Bằng chứng cần |
|---|---|
| “Đã áp dụng đúng gói vào phạm vi được phép” | Nhật ký bước thực hiện, định danh bản/cấu hình, phạm vi tài khoản/dữ liệu và kiểm tra sau bước |
| “Đang hoạt động đáp ứng các điều kiện được quan sát” | Chỉ số/tác vụ, cửa sổ, nhóm người dùng, sự cố/ngoại lệ và dữ liệu vận hành đủ tin cậy |
| “Đã đem lại cải thiện nghiệp vụ” | Định nghĩa chỉ số, hiện trạng/đối chiếu phù hợp, mức sử dụng và các yếu tố ảnh hưởng cùng giới hạn quy kết |

Không có dữ liệu trong bài để khẳng định APP-PH đã giảm chờ, giảm tỷ lệ sai cấp ở vận hành thật hoặc có lợi ích tài chính. Kết quả nghiệm thu mô tả đáp ứng theo các ca/điều kiện, không tự là đánh giá tác động sau sử dụng.

### 12.2. Dữ liệu sau chuyển đổi cần giữ phần chưa biết

Nếu một số phiếu không có mốc bắt đầu, báo thiếu dữ liệu đúng nghĩa. Nếu phiếu chưa bắt đầu, báo số lượng/tuổi chờ. Đừng lấy số trung bình của nhóm đã hoàn tất để gọi tình hình chung đã tốt; các nhóm đang chờ lâu có thể chưa góp vào số đó.

Nếu phát sinh khác biệt giữa các hệ thống, dùng mã phiếu/sự kiện/ý định theo hợp đồng và thời điểm chốt để đối soát. Một phép đếm tổng hoặc trạng thái hiện tại không tự chứng minh lịch sử đầy đủ. Trách nhiệm sau đưa vào sử dụng phải tồn tại đến khi kết quả được xác nhận hoặc có quyết định xử lý đúng phạm vi.

### 12.3. Kết thúc theo dõi tăng cường cần tiêu chí

Không tự kết thúc chỉ vì qua một số ngày hoặc không có ai báo lỗi. Cần thống nhất cửa sổ, mức quan sát, sự cố còn mở, người tiếp nhận thường xuyên và điều kiện kết thúc phù hợp bối cảnh. Khi thiếu dữ liệu, ghi giới hạn thay vì khẳng định không có vấn đề.

Nếu chuyển từ nhóm dự án sang hỗ trợ thường xuyên, bàn giao khóa/nguồn dữ liệu, trạng thái công việc, lỗi/ngoại lệ, quyền và đầu mối. Việc gửi một biên bản chưa chứng minh bên nhận đã tiếp nhận đủ trách nhiệm.

## 13. Tránh những cách hiểu làm vượt phạm vi xác nhận

| Cách hiểu | Vì sao không đủ | Cách ghi đúng hơn |
|---|---|---|
| “Nghiệp vụ đã ký, kỹ thuật cứ đưa lên” | Thiếu đối tượng/quyền và điều kiện môi trường sử dụng | Dẫn xác nhận nghiệp vụ, kiểm tra điều kiện và quyết định áp dụng riêng |
| “Chưa cho vận hành tức là UAT vô giá trị” | Hai quyết định dùng những tập đầu vào khác nhau | Giữ phần UAT có cơ sở, chỉ ra đầu vào chưa đủ cho đề nghị hiện tại |
| “Đủ số dòng sau chuyển đổi là đạt” | Mã/lịch sử/mốc/quyền có thể sai dù số lượng khớp | Đối soát danh tính và ngữ nghĩa cần cho tác vụ/báo cáo |
| “Triển khai cùng mã phiên bản nên không cần nhìn cấu hình” | Quy tắc/danh mục/quyền có thể khác | Nhận diện cả gói, cấu hình, dữ liệu và ảnh hưởng |
| “Chỉ thử ít người nên không cần xử lý kiểm soát bắt buộc” | Ít người không tự loại hậu quả hoặc nghĩa vụ | Chứng minh phạm vi hạn chế thực thi được và vẫn giữ các điều kiện bắt buộc |
| “Có sao lưu là có thể quay lại mọi lúc” | Dữ liệu/tác động sau mốc có thể bị mất hoặc lệch với hệ thống khác | Có kế hoạch/điều kiện và kiểm chứng khôi phục theo tình trạng cụ thể |
| “Đóng hết việc là tự được chạy” | Trong D-OP-01, đóng việc chỉ đủ đầu vào xem xét lại | Lấy quyết định mới đúng gói/phạm vi/thời điểm theo cơ chế đã chốt |
| “Không ai phản đối báo cáo tức là đã chấp thuận” | Chưa có xác nhận đúng người/phạm vi | Ghi trạng thái chờ, quyết định và kênh xác nhận cần có |

### Các ca độc lập cần giữ ranh giới tương tự

Với hoàn tiền, dữ kiện đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Giả định đó là hai ý định hợp lệ riêng, bản trùng vẫn cùng ý định thứ hai, hai khoản thực sự hoàn tất đúng một lần và không có điều chỉnh khác. Tổng đúng là 500.000 đồng, còn lại 400.000 đồng; đếm bản trùng như khoản mới tạo số sai 700.000/200.000 đồng.

Một xác nhận nghiệp vụ trên tập hoàn thử chưa chứng minh dữ liệu ý định/giao dịch cũ, trạng thái chưa biết và năng lực đối soát của môi trường sử dụng đã sẵn sàng. Timeout không chứng minh chưa hoàn; khôi phục một ảnh dữ liệu cũ không tự đảo ngược tác động tài chính. Cần khóa ý định, kết quả cuối, trách nhiệm và kế hoạch phù hợp, không dùng cấp duyệt 20.000.000 đồng của phiếu để tự đặt chính sách hoàn tiền.

Với giao hàng, cần đối soát sự kiện API đến khác thứ tự, trùng hoặc chưa thấy bằng mã vận đơn và mã sự kiện theo hợp đồng. Khi chuyển đổi, danh tính, lịch sử và thứ tự nghiệp vụ phải đủ cho trạng thái và đối soát; tổng số bản nhận không tự chứng minh dữ liệu đầy đủ nếu bản trùng che sự kiện thiếu. Chưa thấy ở một mốc không tự là mất vĩnh viễn; cần nguồn kỳ vọng và trách nhiệm xử lý.

Fit-Gap hai phương án CRM và lựa chọn ba hồ sơ nhà cung cấp là các ca độc lập. Hồ sơ lựa chọn phải loại bên chưa chứng minh đủ điều kiện trước chấm điểm; điểm lựa chọn hoặc Fit-Gap không tự thay kết quả UAT của bản cấu hình/triển khai thật. Các ca trên không bổ sung mã phiếu, mẫu số hoặc ngưỡng cho MIG-01.

## 14. Bài tập thực hành

Phần này chỉ nêu đề bài. Phần tự đối chiếu ở mục 15. Dùng đúng phạm vi và giả định đã được nêu; không tự thêm một chữ ký, kết quả diễn tập hoặc quyết định chưa có.

### A. Phân biệt đối tượng được xác nhận

Đánh giá các phát biểu:

1. Lan đã ký D-ACC-01 nên Minh được áp dụng RC1 lên môi trường sử dụng ngay.
2. D-OP-01 chưa cho phép nên phải đổi toàn bộ kết quả UAT từ đạt thành chưa đạt.
3. A1–A6 đóng xong thì không cần Quân xem xét lại.
4. Gói vẫn RC1 nên mọi thay đổi danh mục/quyền sau ký không ảnh hưởng phạm vi nghiệm thu.
5. Có quyền áp dụng RC1 cho DV-A nên được mở DV-B nếu ít người dùng.
6. Sau khi áp dụng xong, có thể công bố đã giảm chờ dù chưa có dữ liệu so sánh.

Với mỗi phát biểu, chỉ ra bằng chứng/quyền bị suy rộng và viết lại câu đúng phạm vi. Nêu điều gì đã được quyết định thật sự trong mô hình học tập và điều gì vẫn chờ.

### B. Đối soát MIG-01 trước quyết định vận hành

Dùng bộ 100 phiếu: 40 thiếu chứng từ chưa phân công, 60 đủ điều kiện đã phân công, 32/28 cấp hiện tại theo tiền, ba phiếu từng sai cấp đã sửa, 20 đã bắt đầu và 40 chưa bắt đầu trong nhóm 60.

Đầu ra MIG-TRIAL 0.1 có đủ 100 mã nhưng mất mốc đầu ở bốn phiếu; ba phiếu từng sai cấp thuộc nhóm bốn và chỉ còn cấp hiện tại.

Hãy:

1. Giải thích vì sao số dòng/mã khớp chưa đủ xác nhận đúng dữ liệu.
2. Tính tỷ lệ sai cấp ban đầu nguồn và cách xử lý 40 phiếu thiếu chứng từ trong mẫu số.
3. Có thể nói bảy phiếu khác nhau bị ảnh hưởng không? Có thể tính trung bình chờ từ dữ kiện đề không?
4. Liệt kê các chiều đối soát và bằng chứng cần khi sửa ánh xạ/chuyển đổi.
5. Nêu tác động đến D-ACC-01 và D-OP-01: phải phủ nhận mọi kết quả UAT hay phải xác định phần quyết định nào chưa đủ cơ sở?
6. Viết một công việc có đầu ra, chủ trách nhiệm, người kiểm chứng, điều kiện đóng và phần thời hạn chưa được cung cấp. Không tự bịa ngày đã cam kết.

### C. Viết hai hồ sơ có kết luận khác nhau

Từ UAT-SUM-01 và bảng RDY:

- Viết một đoạn xác nhận nghiệp vụ theo thẩm quyền Lan, có đúng đối tượng/phiên bản/phạm vi và giới hạn.
- Viết một đoạn quyết định chưa cho phép áp dụng theo thẩm quyền Quân, chỉ ra đầu vào thiếu/sai và điều kiện xem xét lại.
- Viết câu cho người thực hiện biết hoạt động chuẩn bị nào được tiếp tục trong mô hình và bước nào chưa được phép.
- Nêu vì sao một đoạn biên bản “các bên cơ bản thống nhất hệ thống đạt” không thay hai phần này.

Những đoạn viết là mẫu học tập, không tạo một xác nhận mới thực tế của các cá nhân.

### D. Thay đổi sau nghiệm thu

Xét các nhánh độc lập sau, không tự cập nhật dữ kiện gốc:

1. Minh đề xuất RC2 sửa cách ghi lịch sử phân công; chưa có phân tích ảnh hưởng/kiểm chứng lại.
2. Danh mục người duyệt thật có một số người hết hiệu lực nhưng tên cấp vẫn đúng.
3. Kế hoạch dời lịch áp dụng khiến đội trực ban đầu không còn sẵn sàng, dữ liệu tại mốc cuối cũng thay đổi.
4. Đề nghị mở DV-B trong cùng lượt vì dùng chung ứng dụng, nhưng quyền/dữ liệu/tải của DV-B chưa được đánh giá.

Với mỗi nhánh, ghi điều cần xác nhận lại, người cung cấp bằng chứng, quyết định bị ảnh hưởng và điều không được tự suy ra. Có cần mặc định làm lại mọi ca UAT cho mọi nhánh không? Có thể mặc định không cần kiểm tra gì vì D-ACC-01 đã có không?

### E. Phương án khôi phục khi có dữ liệu mới

Giả định ở một lượt áp dụng khác đã có quyết định hợp lệ và người dùng tạo/sửa phiếu mới sau mốc sao lưu. Khi có vấn đề, một người đề nghị khôi phục toàn bộ dữ liệu cũ ngay, không kiểm tra các thay đổi mới hoặc hệ thống khác.

Hãy xác định dữ kiện còn thiếu, rủi ro, người có quyền cần được xác định theo cơ chế thực tế và các bước phân tích/đối soát trước hành động. Phân biệt quay lại gói/cấu hình với quay lại dữ liệu; không tự đặt rằng mọi tác động nghiệp vụ đã có thể bị xóa hoặc đảo ngược.

### F. Đọc cập nhật sau phiên chưa cho phép

Giả định một thông báo mới chỉ ghi:

> Đã bổ sung đủ tài liệu A1–A6 và người xử lý đều báo hoàn thành. Chưa có kết quả kiểm chứng hoặc quyết định mới của Quân trong dữ kiện cung cấp.

Hãy viết phản hồi về trạng thái được phép ghi, các đầu vào cần xác nhận, trách nhiệm của BA/người kiểm chứng/người quyết định. Có thể gửi thông tin “hệ thống đã được phép dùng” cho người dùng không? Nếu những công việc có đủ bằng chứng và đúng người xác nhận sau đó, bước gì vẫn cần theo D-OP-01?

## 15. Gợi ý tự đối chiếu

### A. Quyền, phạm vi và bằng chứng không tự mở rộng

**1:** D-ACC-01 chỉ xác nhận phần nghiệp vụ trên đối tượng đã nêu. Theo D-OP-01 hiện tại chưa cho phép áp dụng. Minh tiếp tục chuẩn bị trong phạm vi được giao, không suy quyền tác động môi trường sử dụng từ chữ ký Lan.

**2:** giữ các kết quả UAT có bằng chứng và phạm vi. Quyết định chưa cho phép dựa vào các đầu vào môi trường/dữ liệu/vận hành chưa đủ hoặc không khớp. Nếu có bằng chứng mới ảnh hưởng UAT thì đánh giá đúng phần, không sửa mọi kết quả thành chưa đạt một cách cơ học.

**3:** D-OP-01 quy định hoàn tất điều kiện để xem xét lại; vẫn cần quyết định mới về hồ sơ cuối. Đóng công việc không tự là quyền áp dụng.

**4:** cùng bản ứng dụng không chứng minh cấu hình/danh mục/quyền giống. Xác nhận thay đổi và ảnh hưởng; giữ đúng phiên bản và phạm vi bằng chứng.

**5:** quyền cho DV-A chưa bao phủ DV-B. Ít người không tự làm quyền/dữ liệu/tải và trách nhiệm không còn quan trọng. Cần phạm vi mới và đánh giá/quyết định thích hợp.

**6:** đã áp dụng không chứng minh đã giảm chờ. Cần định nghĩa/mốc dữ liệu, mức sử dụng, so sánh và các yếu tố ảnh hưởng trước khi kết luận giá trị, với giới hạn rõ.

Trong mô hình, Lan đã xác nhận D-ACC-01 và Quân đã xác nhận D-OP-01 chưa cho phép đề nghị hiện tại. Chưa có quyết định cho phép sau đó; phần đó vẫn chưa được tạo ra bởi bài tập.

### B. Cùng tổng số có thể mất nghĩa dữ liệu

MIG-TRIAL 0.1 giữ mã/trạng thái hiện tại nhưng mất mốc đầu ở bốn phiếu và cấp sai ban đầu ở ba phiếu thuộc nhóm đó. Báo cáo dựa cấp hiện tại có thể báo 0% thay vì **3/60 = 5%**. Mốc nhập thử không thay phân công ban đầu, nên làm sai thời gian chờ.

40 phiếu thiếu chứng từ chưa phân công không thuộc mẫu số đủ điều kiện đã phân công. Đưa chúng vào làm 3/100 = 3% là đổi định nghĩa; cũng không chọn/tạo cấp cho chúng trong quá trình chuyển đổi chỉ vì đã biết tiền.

Ba phiếu là tập con của bốn, không có bảy phiếu khác nhau bị ảnh hưởng. Chưa có thời điểm từng phiếu nên **không tính được trung bình chờ** từ đề. Có đủ căn cứ kết luận việc thay mốc làm mất khả năng giữ phép đo gốc, không đủ để tạo một số trung bình thực tế.

Cần đối soát khóa/tính duy nhất, tiền/chứng từ/trạng thái, cấp hiện tại, lịch sử/cấp/mốc ban đầu, bắt đầu/chưa bắt đầu, quyền/trách nhiệm tiếp tục và đầu ra báo cáo. Ghi snapshot/nguồn/mốc cùng phiên bản chuyển đổi; giữ dữ liệu thử cũ và kết quả sau sửa.

Không phải phủ nhận mọi UAT. D-ACC-01 vẫn nói về RC1 và điều kiện UAT đã ghi, còn hồ sơ đề nghị áp dụng với dữ liệu chuyển đổi hiện tại chưa đủ. Bằng chứng chuyển đổi mới là đầu vào cần sửa/kiểm chứng; nếu nó làm lộ lỗi trong phần đã nghiệm thu, đánh giá lại thêm đúng phần bị ảnh hưởng.

Một công việc mẫu:

> An phối hợp Minh sửa ánh xạ chuyển đổi để giữ mốc/cấp ban đầu và lịch sử theo khóa phiếu, chạy lại diễn tập trên nguồn được chốt, cung cấp đối soát mã/trường/nhóm/chỉ số. Hạnh kiểm chứng theo tiêu chí, chủ dữ liệu/nghiệp vụ xác nhận nghĩa/giới hạn. Hạn cụ thể còn chờ thống nhất; phần áp dụng dữ liệu vẫn chưa được phép theo D-OP-01. Đóng việc cần đúng đầu ra, bằng chứng và xác nhận; sau đó trình hồ sơ xem xét lại, không tự mở hệ thống.

### C. Hai đoạn quyết định không mâu thuẫn

Đoạn nghiệp vụ có thể theo D-ACC-01: Lan chấp nhận tác vụ/yêu cầu/bản/cấu hình UAT của DV-A theo UAT-SUM-01, giữ giới hạn nhóm, dữ liệu, kênh và môi trường. Nó không bao phủ các điều kiện môi trường sử dụng chưa được kiểm chứng.

Đoạn vận hành có thể theo D-OP-01: Quân chưa cho phép áp dụng đề nghị hiện tại vì danh mục/quyền thật chưa đủ, dữ liệu diễn tập mất nghĩa và các điều kiện chất lượng/khôi phục/hỗ trợ chưa đủ bằng chứng. Các đầu ra A1–A6 được chuẩn bị để xem xét lại; chưa có quyền mở DV-A/DV-B.

Trong mô hình được phép tiếp tục phân tích, sửa và diễn tập có kiểm soát theo phân công. Chưa được suy quyền áp dụng lên môi trường sử dụng. “Cơ bản thống nhất hệ thống đạt” không chỉ ra hai đối tượng, phạm vi, căn cứ, người có quyền hoặc điểm chặn, nên không thay các nội dung đó.

### D. Xem xét lại theo ảnh hưởng

**RC2:** Minh cần mô tả thay đổi/ảnh hưởng; Hạnh và các vai trò liên quan xác định ca lịch sử, báo cáo, quy tắc dùng chung hoặc phần khác cần kiểm chứng lại. Lan xác nhận phần nghiệp vụ bị ảnh hưởng theo quyền, Quân xem đúng gói cuối trong hồ sơ áp dụng. Chưa kiểm chứng thì không coi RC2 tự có cùng bằng chứng RC1.

**Danh mục hết hiệu lực:** cần nguồn/người quản lý danh mục/quyền xác nhận, kiểm tra người nhận thật và ngoại lệ. Đúng tên cấp chưa có nghĩa đúng cá nhân. RDY-02/RDY-04 và quyết định vận hành bị ảnh hưởng, có thể cần ca nghiệp vụ tương ứng.

**Dời lịch:** Hòa xác nhận lại người trực/tiếp nhận/phụ thuộc, An xác nhận mốc và dữ liệu cuối, các đầu mối kiểm tra điều kiện theo thời gian. Quân xem lại hiệu lực/phạm vi/lịch theo cơ chế. Không lấy lịch cũ để tự suy mọi điều kiện vẫn đúng.

**DV-B:** làm rõ quyền, dữ liệu, tác vụ, tải, hỗ trợ và ranh giới dùng chung, chọn bằng chứng và đúng quyết định cho phạm vi mới. Không gộp DV-B vào chữ ký DV-A vì cùng ứng dụng.

Không mặc định làm lại mọi ca; chọn mức kiểm chứng phù hợp ảnh hưởng và rủi ro, ghi giới hạn. Cũng không mặc định không cần gì: cơ sở cũ chỉ có giá trị cho đối tượng/điều kiện mà nó chứng minh.

### E. Khôi phục phải bảo toàn công việc đã phát sinh

Chưa biết các phiếu mới/sửa, mốc, người xử lý, tác động sang hệ thống khác hoặc phần dữ liệu có thể bị mất/lặp. Cần chốt dữ kiện theo khóa, snapshot/lịch sử, trạng thái từng bước, phụ thuộc và hậu quả của từng phương án.

Quay lại gói/cấu hình và quay lại dữ liệu có tác động khác nhau; một cấu hình cũ có thể không hiểu dữ liệu đã được bản mới ghi. Khôi phục toàn bộ dữ liệu cũ có thể làm mất công việc mới hoặc lệch với đối tác. Có sao lưu chưa đủ để bỏ phân tích này.

Cần chủ kỹ thuật/vận hành/dữ liệu cung cấp khả năng và phương án, chủ quy trình đánh giá nghĩa/hậu quả, người có quyền theo kế hoạch/quy trình thực tế quyết định hướng xử lý. BA tổng hợp truy vết, điểm chưa biết và quyết định; không tự trao quyền đảo ngược giao dịch.

Có thể chuẩn bị bằng chứng, hạn chế thêm tác động theo quyền đã có và trình lựa chọn. Hành động thực tế phải theo quyền và điều kiện rõ. Giữ các thay đổi đã phát sinh và kế hoạch đối soát sau hành động; không tự xóa lịch sử để làm số tổng khớp.

### F. Hoàn thành theo lời báo chưa bằng xác nhận bằng chứng

Thông báo mới chỉ cho biết đã cung cấp tài liệu và người xử lý báo xong. Cần kiểm chứng đầu ra đúng tiêu chí, phiên bản, mốc, phạm vi và xác nhận bởi đúng vai trò. BA cập nhật trạng thái đang chờ kiểm chứng/xác nhận tương ứng, không tự gắn cho phép vận hành.

Chưa có quyết định mới thì không thông báo hệ thống đã được phép dùng. Kể cả sau khi mọi đầu ra có bằng chứng và được đóng đúng cách, D-OP-01 vẫn yêu cầu **trình xem xét lại và quyết định mới** của người có quyền về gói/phạm vi/thời điểm cuối. Không biến điều kiện đầu vào thành sự chấp thuận tự động.

## 16. Hai mẫu hồ sơ để dùng trong phối hợp

### 16.1. Mẫu xác nhận nghiệm thu nghiệp vụ

| Trường | Nội dung cần ghi |
|---|---|
| Mã/phiên bản | Yêu cầu, tiêu chí, bản xây dựng, cấu hình và hồ sơ UAT |
| Công việc/phạm vi | Tác vụ, nhóm người dùng, đơn vị, dữ liệu, kênh và điều kiện |
| Bằng chứng | Ca, kết quả, phát hiện, bản sửa/kiểm chứng lại và nơi truy vết |
| Kết luận | Phần đáp ứng/chưa đáp ứng/chưa đủ bằng chứng đúng phạm vi |
| Giới hạn/điều kiện | Kịch bản chưa làm, dữ liệu giả lập, điều kiện bắt buộc, đầu ra còn thiếu |
| Xác nhận | Người có quyền, phạm vi được giao, kênh, ngày giờ/múi giờ |
| Liên kết bước tiếp | Hồ sơ sẵn sàng/áp dụng cần sử dụng kết quả này và phần không tự suy ra |

### 16.2. Mẫu quyết định áp dụng thay đổi vào môi trường sử dụng

| Trường | Nội dung cần ghi |
|---|---|
| Mã và đối tượng cuối | Gói/bản/cấu hình/môi trường, nhận diện ổn định |
| Phạm vi/thời điểm | Đơn vị, tài khoản/chức năng/dữ liệu/kênh, mốc/cửa sổ và hiệu lực |
| Đầu vào nghiệp vụ | Xác nhận nghiệm thu có phạm vi và khác biệt cần đánh giá |
| Điều kiện sẵn sàng | Kỹ thuật, dữ liệu, quyền/danh mục, chất lượng, hỗ trợ và truyền đạt |
| Kế hoạch thực hiện | Bước, chủ điều phối/người thực hiện, phụ thuộc và tín hiệu hoàn tất |
| Điểm giữ/dừng và phục hồi | Điều kiện, người có quyền, dữ liệu/tác động mới và kiểm chứng sau đó |
| Rủi ro/điểm mở | Hậu quả, phạm vi, biện pháp, người xử lý và điều kiện không được tự bỏ |
| Quyết định | Cho phép theo phạm vi, hoãn/chưa cho phép hoặc cần bổ sung; lý do |
| Xác nhận | Người/cơ chế có quyền, đối tượng, kênh và thời điểm |
| Theo dõi sau áp dụng | Dữ liệu/tác vụ/chỉ số, ngoại lệ, người nhận và điều kiện kết thúc |
| Lịch sử | Hồ sơ cũ bị thay thế, điều kiện xem xét lại và phiên bản bằng chứng |

Người đọc cần xác định được phần nào đã chấp nhận về nghiệp vụ, phần nào đã được phép thực hiện trên môi trường sử dụng và phần nào mới là kết quả quan sát sau đó. Giữ rõ những lớp này giúp mỗi xác nhận có ý nghĩa cụ thể, công việc tiếp theo có người chịu trách nhiệm và quyết định dựa vào đúng bằng chứng cho đúng phạm vi.
