# Đối soát dữ liệu và hồ sơ đang xử lý khi chuyển hệ thống

## 1. Mục tiêu của bài học

Một lần chuyển hệ thống có thể nạp đủ bản ghi nhưng vẫn làm mất công việc: phiếu đang chờ không có người nhận, quyết định cũ bị xem là chưa duyệt, mốc chờ bị đặt lại hoặc retry từ hệ thống cũ tạo tác vụ mới. Vì vậy, đối soát không chỉ hỏi “đã chuyển bao nhiêu dòng” mà còn hỏi **mỗi hồ sơ đang ở đâu, theo dữ kiện/bản nào, ai có quyền tiếp tục và tác động nào đã xảy ra**.

Bài này hướng dẫn BA chốt phạm vi, khóa, ánh xạ, mốc dữ liệu và quy tắc chuyển tiếp; thiết kế đối soát trước–sau; xử lý phần chưa rõ và bằng chứng bàn giao. Bài không thực hiện chuyển dữ liệu, đổi quyền, dừng hệ thống hoặc phát lại giao dịch thật.

Sau bài này, người học có thể:

- Phân biệt chuyển dữ liệu, chuyển công việc và thay đổi quy tắc nghiệp vụ.
- Xác định tập nguồn, thời điểm cắt, phần thay đổi sau trích và quyền ghi của từng hệ thống.
- Lập ánh xạ khóa/dữ kiện/trạng thái/tác vụ/người nhận/lịch sử có phiên bản.
- Đối soát theo khóa hai chiều rồi tổng hợp số lượng/giá trị/trạng thái, giữ phần chưa biết.
- Chọn phương án cho hồ sơ mới, đang xác minh, đã trả bổ sung, đang chờ, đang xử lý hoặc đã kết thúc.
- Giữ mốc chờ/cấp đầu/định danh chống lặp để chuyển tiếp không tạo tác động mới ngoài ý định.
- Nêu điều kiện bàn giao, đối soát lại và phương án khi chuyển không đạt.

Mọi mã, mốc, tên hệ thống, phân công và cách chuyển bổ sung trong bài là **giả lập hoặc đề xuất**. Chúng không mô tả kiến trúc, chính sách hay kết quả chuyển đổi thật. Các dữ kiện/quy tắc nguồn được nêu ở ca tương ứng; các ca độc lập không cộng chung.

## 2. Ba việc khác nhau cần được quyết định rõ

| Việc | Câu hỏi | Ví dụ giả lập |
|---|---|---|
| Chuyển dữ liệu | dữ kiện/khóa/quan hệ/lịch sử ở đích đủ và đúng nghĩa chưa? | phiếu, bộ chứng từ, quyết định, mã tác vụ được nối |
| Chuyển công việc | ai xử lý hồ sơ mở và hệ thống nào có quyền tạo tác động tiếp? | tác vụ đang chờ được bàn giao đúng người/cấp |
| Thay đổi nghiệp vụ | quy tắc/trách nhiệm/mốc hiệu lực có thay không? | đổi cơ chế xác minh hoặc đơn vị xử lý theo quyết định riêng |

Chuyển sang hệ thống mới không tự có nghĩa mọi hồ sơ dùng quy tắc mới nhất, được tạo lại tác vụ hoặc phải duyệt lại. Nếu thay đổi nghiệp vụ đi kèm, ghi nguồn, quyền quyết định, hiệu lực và nhóm hồ sơ áp dụng. Giữ hai câu hỏi “dữ liệu có chuyển đúng” và “hồ sơ được xử lý đúng sau chuyển” để không bỏ sót.

Theo [Microsoft về migration validation](https://learn.microsoft.com/en-us/azure/cloud-adoption-framework/migrate/release/), hoàn tất cutover chưa đủ xác nhận thành công; còn cần kiểm chứng tính toàn vẹn dữ liệu, hoạt động nghiệp vụ, quyền và vận hành. Bài dùng nguyên tắc đó cho chuyển tiếp hồ sơ, không yêu cầu một nền tảng cloud cụ thể.

### 2.1. Không phải mọi hồ sơ phải chuyển cùng cách

Các phương án **đề xuất để xem xét**:

- Hồ sơ mới từ một mốc nghiệp vụ do hệ thống mới nhận; hồ sơ cũ tiếp tục hoàn tất ở hệ thống cũ, có nơi tra cứu/liên kết và người nhận rõ.
- Chuyển các hồ sơ mở đủ điều kiện sang hệ thống mới, giữ dữ kiện/lịch sử/mốc và bàn giao quyền xử lý có kiểm soát.
- Chuyển theo nhóm/đợt có ranh giới rõ; phần chưa chuyển vẫn có luồng chịu trách nhiệm.
- Giữ hồ sơ đã kết thúc ở nguồn đọc/tra lịch sử hoặc chuyển bản tra cứu, không tái thực thi.

Chọn theo nhu cầu, khả năng hệ thống và bằng chứng diễn tập. Một cách không mặc nhiên tốt cho mọi tổ chức. Nếu quyết định “hồ sơ cũ ở lại”, vẫn phải xác định hỗ trợ, phụ thuộc, mốc theo dõi và điều kiện kết thúc hệ thống cũ; không được bỏ rơi chúng.

### 2.2. Trách nhiệm BA và các bên

BA nối nguồn nghiệp vụ, nghĩa dữ liệu, trạng thái và việc đang mở; chủ nghiệp vụ xác nhận quy tắc/chuyển tiếp; chủ nguồn/đích xác nhận trích/nạp/đồng bộ và khả năng khôi phục; vận hành nhận theo dõi/hỗ trợ; QA/người dùng kiểm chứng hành trình và bằng chứng. Đây là cách phân vai đề xuất, cần khớp cơ chế tổ chức.

Người duyệt phiếu không tự có quyền quyết định mọi lần chuyển dữ liệu; người chạy nạp cũng không tự xác nhận dữ liệu đúng nghiệp vụ. Phạm vi đã được giao và điều kiện đã được xác nhận thì tiếp tục theo cơ chế đó; không tạo cổng xin lại cho mọi bước. Phần thay đổi quy tắc/phạm vi hoặc tác động vượt quyền cần quyết định đúng trách nhiệm.

## 3. Chốt tập nguồn và thời điểm cắt

### 3.1. Thẻ phạm vi chuyển và đối soát

Mẫu **đề xuất**:

| Mục | Nội dung cần ghi |
|---|---|
| Mã/phiên bản đợt | định danh nguồn, quy tắc chuyển và lần chạy |
| Phạm vi đối tượng | loại hồ sơ, đơn vị/kênh, trạng thái, khoảng nghiệp vụ |
| Ngoài phạm vi | hệ thống/người tiếp tục xử lý và nơi tra cứu |
| Mức chi tiết | một dòng là hồ sơ, lần nộp, tác vụ, quyết định, tệp hay lần nhận? |
| Khóa/ánh xạ | khóa nguồn–đích, phạm vi duy nhất, quan hệ cha–con và phiên bản |
| Mốc dữ liệu | thời điểm trạng thái nguồn được chụp, thời điểm trích/nạp và bản phản ánh tới đâu |
| Phần phát sinh sau trích | tạo/sửa/kết thúc/hủy/đổi người hoặc tác động ngoài hệ thống |
| Quyền ghi | bên nào được nhận mới, sửa, quyết định, retry và phát thông báo ở từng giai đoạn |
| Điều kiện đạt | số lượng/giá trị/trạng thái/quan hệ/công việc/quyền và phần chưa biết |
| Bằng chứng/owner | snapshot/lần chạy/log, người nhận đối soát và xử lý chênh |

Không dùng “toàn bộ dữ liệu” khi thực tế chỉ chuyển hồ sơ mở của một đơn vị. Một bộ lọc `status <> CLOSED` có thể loại hồ sơ không có trạng thái hoặc trạng thái cũ chưa ánh xạ; phải định nghĩa ý nghĩa và báo phần loại. Đừng âm thầm xóa dữ liệu lỗi để tổng nạp trông khớp.

### 3.2. Trích một lần không giữ dữ liệu đứng yên

Giả lập chụp nguồn ở t0, chuyển quyền xử lý ở t1. Giữa t0/t1 có thể có hồ sơ mới, bổ sung chứng từ, thay đổi tiền, kết thúc tác vụ, thu hồi quyền hoặc giao dịch ngoài đã hoàn tất. Đích chỉ chứa snapshot t0 chưa đủ để gọi là trạng thái nguồn ở t1.

Có thể chọn dừng ghi có kiểm soát trong khoảng phù hợp, hoặc snapshot nền kèm cơ chế ghi nhận/áp dụng phần thay đổi, hoặc một phương án khác có bảo đảm được xác nhận. Những lựa chọn này có đánh đổi về gián đoạn/phức tạp. Không giả định mọi hệ thống phải dừng toàn bộ hoặc luôn có cơ chế đồng bộ trực tuyến.

[AWS về giai đoạn cutover](https://docs.aws.amazon.com/prescriptive-guidance/latest/best-practices-migration-cutover/cutover-stage.html) đề cập việc đồng bộ cuối, chuyển luồng và kiểm chứng, đồng thời lưu ý dữ liệu mới sau chuyển làm rollback phức tạp hơn. Trong bài, các bước kỹ thuật cụ thể do chủ hệ thống xác nhận; BA cần chốt nghĩa mốc/phạm vi/kết quả và công việc người dùng.

Nếu có dừng tiếp nhận/ghi, phải biết bản gửi tới trong khoảng đó được từ chối, giữ hàng đợi hay xử lý ở đâu, ai chịu trách nhiệm và khi nào tiếp tục. API đã xác nhận nhận phải đúng mức cam kết; không bỏ bản đã nhận chỉ vì hệ thống đang chuyển.

### 3.3. Phần thay đổi phải bao phủ đủ loại

“Delta” không chỉ là bản ghi tạo mới. Cần xem cập nhật tiền/chứng từ/trạng thái, kết thúc/hủy/chuyển tác vụ, thay quan hệ/quyền và kết quả từ nguồn ngoài. Nếu có xóa theo chính sách, cần biết cách biểu diễn/cập nhật ở đích mà vẫn giữ lịch sử cần thiết.

Một trường updatedAt tự nó chưa chứng minh không bỏ sót hoặc áp sai thứ tự. Cần cơ chế có nguồn cho ranh giới/phiên bản/thứ tự, các bản trùng hoặc đến muộn và cách chứng minh đã áp tới mốc nào. Thời gian mạng/nhận có thể khác thời gian nghiệp vụ; không tự lấy bản nhận cuối để ghi đè trạng thái mới hơn.

Có thể báo số bản đã trích/nạp và trạng thái đồng bộ, nhưng phải nối tới tập hồ sơ/bản và kết quả thực. “Job completed” chưa chứng minh mọi dòng nạp đúng hoặc tác vụ không còn bị hai bên xử lý.

## 4. Ánh xạ dữ liệu gắn với công việc

### 4.1. Khóa và quan hệ phải giữ được ý nghĩa

| Đối tượng/khóa giả lập | Cần giữ/nối | Sai lầm cần tránh |
|---|---|---|
| Hồ sơ | mã nguồn, mã đích, loại/đơn vị và phiên bản | ghép hai người/hồ sơ theo tên hoặc tiền giống nhau |
| Lần nộp/bổ sung | dữ kiện/bộ chứng từ và quan hệ với hồ sơ | ghi đè mọi lần thành dữ kiện cuối, mất nguồn quyết định cũ |
| Tác vụ | mã cũ/mới nếu đổi, trạng thái, cấp, người nhận, mốc | tạo bản mới không liên kết và để tác vụ cũ còn hiệu lực |
| Quyết định | chủ thể/quyền, dữ kiện/bản, kết quả và thời điểm | quyết định cũ trông như do người nạp mới tạo |
| Ý định thao tác | cùng ý định/nội dung và kết quả đã ghi | mỗi retry sau chuyển thành ý định mới |
| Tệp/chứng từ | tệp/phiên bản, quan hệ, đọc được trong quyền, kết quả xác minh | đường dẫn được sao chép nhưng tệp không truy cập được; có tệp tự là đủ |
| Lịch sử/log | sự kiện, thứ tự nguồn, chủ thể và các lần nhận liên quan | chỉ chuyển trạng thái hiện tại, mất cấp đầu/mốc gốc |

Nếu đích đổi mã, cần bảng ánh xạ có nguồn/bản, kiểm tra duy nhất và quan hệ đúng. Không gán mọi khóa thiếu về một hằng hoặc tạo mã mới rồi mất đường tìm nguồn. Giữ raw/khóa cũ để điều tra trong phạm vi cần thiết; không chuyển token/quyền bí mật như dữ liệu nghiệp vụ một cách mặc định.

Chủ thể cũ không còn tài khoản ở đích vẫn cần được biểu diễn đúng trong lịch sử. Cách ghi người nhận mới phải có quyết định/quan hệ rõ, không gán mọi việc cho admin nhập liệu. Được xem lịch sử không tự được sửa hoặc duyệt lại.

### 4.2. Trạng thái cùng tên chưa chắc cùng nghĩa

Mỗi ánh xạ cần raw nguồn, nghĩa nghiệp vụ, canonical/đích, điều kiện trước/sau, lịch sử và điều gì được phép tiếp tục. Ví dụ nguồn có chữ DONE có thể nghĩa đã nhận, đã định tuyến hoặc đã chấp thuận; không ánh xạ tất cả thành Đã duyệt chỉ theo tên.

Tách nếu cần: hồ sơ, chứng từ, tác vụ, quyết định và kết quả ngoài. Một hồ sơ đang chờ tác vụ không tự có nghĩa tiền/chứng từ thiếu; ngược lại, một tác vụ tồn tại từ lỗi cũ không chứng minh phiếu đã đủ điều kiện.

Giá trị không ánh xạ/NULL phải ở nhóm cần xác minh hoặc cơ chế xử lý đã được chốt, không tự gán trạng thái thuận lợi nhất. Đừng lấy MAX(status) hoặc dòng có receivedAt lớn nhất làm trạng thái đúng nếu chưa có thứ tự/phiên bản nghiệp vụ.

### 4.3. Di chuyển không được kích hoạt lại nghiệp vụ ngoài ý định

Nạp hồ sơ lịch sử bằng API Nộp mới có thể tạo tác vụ, gửi tin hoặc gọi nguồn tiền. Phải biết chế độ nạp nào ghi dữ liệu/lịch sử, chế độ nào tạo công việc tiếp tục và tác động nào được cho phép. Tên kỹ thuật cụ thể cần được chủ hệ thống xác nhận.

Một dòng quyết định đã kết thúc cần giữ để tra cứu, không tự chạy lại hành động Duyệt. Một giao dịch tiền đã có cần liên kết kết quả nguồn, không gọi lại vì đích chưa có mã. Một ý định thông báo đã phát phải được nhận ra sau chuyển nếu có cơ chế retry liên quan. Không tự tắt mọi ràng buộc để nạp được rồi để dữ liệu không hợp lệ vào luồng hoạt động.

Tài liệu hoặc ảnh tệp đúng chưa đủ; phải kiểm tra quan hệ, quyền truy cập và khả năng tiếp tục việc phù hợp. Với chữ ký/xác nhận nếu có, cách giữ nội dung/phiên bản/nguồn phải theo yêu cầu được xác nhận; bài không tự đặt một quy định pháp lý hoặc cơ chế chữ ký chung cho mọi hệ thống.

## 5. Ca trung tâm: phiếu đang xử lý tại thời điểm chuyển

### 5.1. Giữ quy tắc nguồn

Quy tắc của bài:

1. Trước tiên, số tiền phải là số nguyên dương, đơn vị đồng.
2. Tiền hợp lệ nhưng thiếu chứng từ thì trả bổ sung **trước khi chọn cấp**.
3. Tiền hợp lệ và đủ chứng từ: dưới 20000000 đồng trưởng bộ phận; từ 20000000 đồng giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp, với mốc/tập đo được làm rõ.

FULL là đã xác minh đủ chứng từ cho đúng bộ/bản. MISSING là thiếu đã xác nhận. UNKNOWN hoặc nguồn chưa xác định không tự là đủ/thiếu đã xác nhận. Hướng giữ chờ xác minh là **đề xuất cần chốt**, không phải cấp duyệt bổ sung từ nguồn.

Đúng 20000000/FULL thuộc giám đốc. Không làm tròn hoặc đổi ngưỡng để hợp dữ liệu cũ. Hai hệ thống cùng lưu sai cấp vẫn sai nghiệp vụ. Việc bảo toàn lịch sử nguồn và việc cho phép tiếp tục xử lý phải được đối soát riêng: giữ bằng chứng lỗi cũ không có nghĩa cho phép lỗi tiếp tục ở đích.

### 5.2. Bộ hồ sơ giả lập tại mốc t0

Các dữ kiện dưới đây là **giả lập độc lập** với ca hoàn tiền/CRM/nhà cung cấp/API. Thời gian cùng ngày/múi giờ, trước mốc chuyển quyền t1 chưa được ấn định cụ thể.

| Hồ sơ | Tiền/chứng từ | Trạng thái/công việc ở nguồn t0 |
|---|---|---|
| H0 | 0, MISSING | nguồn cũ ghi trả bổ sung; không có tác vụ duyệt đã xác nhận |
| H1 | 12000000, MISSING | đã trả bổ sung; người gửi chuẩn bị nộp lại, chưa tác vụ cấp |
| H2 | 19999999, FULL | chờ trưởng bộ phận, tác vụ T2, vào hàng đợi 08:00 |
| H3 | 20000000, FULL | giám đốc đang xử lý T3; vào 08:30, bắt đầu 09:00 |
| H4 | 25000000, FULL | nguồn tạo sai tác vụ trưởng bộ phận T4 lúc 08:40 |
| H5 | 15000000, FULL | gửi yêu cầu tạo tác vụ rồi mất phản hồi; chưa xác nhận kết quả ở nơi tạo tác vụ |
| H6 | 21000000, FULL | đã kết thúc bằng quyết định giám đốc có lịch sử và chủ thể |
| H7 | 12000000, UNKNOWN | đã tải tệp, chưa có kết quả xác minh đầy đủ; chưa tác vụ cấp |

Số lượng hồ sơ là tám, nhưng các bảng tác vụ, quyết định, lần nộp/tệp có grain khác; không đòi mọi bảng đều có tám dòng. Tiền ở bảng là giá trị phiếu, không tự là tiền đã chi hoặc đã duyệt. Không cộng các trạng thái này thành tổng thanh toán.

### 5.3. Phương án chuyển tiếp đề xuất theo nhóm

Bảng sau chưa cho phép thực thi thật. Chọn chuyển hay để hoàn tất ở nguồn phải có quyết định/ranh giới được xác nhận; hai cách khác nhau có thể phù hợp nếu giữ kết quả và trách nhiệm.

| Hồ sơ/nhóm | Dữ liệu/lịch sử phải giữ | Điều cần làm rõ trước tiếp tục |
|---|---|---|
| H0 tiền sai | raw tiền 0, trạng thái/thao tác cũ và bằng chứng | giữ vấn đề tiền không hợp lệ; chưa đưa vào tác vụ duyệt hoặc coi trả bổ sung cũ là đã qua kiểm tra tiền |
| H1 trả bổ sung | hồ sơ, lý do/bộ/bản, người gửi, lần cũ và mới | hệ thống/người nhận lần bổ sung; kiểm tra lại tiền → chứng từ → cấp, không tạo hồ sơ không liên quan |
| H2 đủ điều kiện đang chờ | T2 hoặc mapping tác vụ kế tiếp, cấp thực/đầu, 08:00, người/phạm vi | ai tiếp tục; tác vụ nào có hiệu lực; không hai bên cùng xử lý, không đặt lại mốc 08:00 thành ngày chuyển |
| H3 đang xử lý | T3, dữ kiện/bản, người/cấp và các mốc 08:30/09:00 | hoàn tất ở nguồn hay bàn giao có trạng thái rõ; xử lý màn hình/yêu cầu cũ, quyền và kết quả đang dở |
| H4 sai cấp | T4/cấp đầu sai, dữ kiện/bản và lịch sử | xác minh phần ảnh hưởng, sửa/khắc phục trong quyền theo nguồn giám đốc; không tiếp tục sai cấp, không xóa lịch sử hoặc tự duyệt lại |
| H5 kết quả chưa biết | ý định/nội dung/lần gọi và hiểu biết từng bên | tra/đối soát nơi tạo tác vụ; chưa mặc định chưa có rồi tạo mới ở đích |
| H6 đã kết thúc | quyết định/chủ thể/quyền/dữ kiện/bản và liên kết | tra theo quyền/nguồn lịch sử; không nạp như hồ sơ mới hoặc phát lại tác động |
| H7 chứng từ chưa rõ | tệp/bản và trạng thái chưa xác định | cơ chế xác minh được chọn; không tự ánh xạ hasAttachment thành FULL |

H0 cho thấy chuyển đổi có thể phát hiện dữ liệu/trạng thái nguồn không tuân thủ thứ tự hiện được cho. Giữ lịch sử đó và xử lý điều kiện hiện tại theo cơ chế, không giả lịch sử từng đúng hoặc tự đổi tiền để nạp. Với H4, một dòng dữ liệu có thể chuyển nguyên vẹn nhưng vẫn chưa đủ điều kiện kích hoạt công việc ở đích.

Nếu quyết định H3 hoàn tất ở nguồn còn H2 chuyển sang đích, báo rõ H3 ngoài tập công việc được bàn giao, không làm nó biến mất khỏi inventory trách nhiệm. Đích có thể có bản tra cứu H3 nhưng không có quyền thực thi; người dùng cần biết nơi xử lý đúng.

### 5.4. Dữ kiện thay đổi giữa t0 và t1

Biến thể giả lập: H1 nộp bổ sung sau t0, H2 được nguồn bắt đầu xử lý, H3 có quyết định trước t1. Đích t0 không còn phản ánh trạng thái cuối cần bàn giao. Phải áp/đối soát phần thay đổi tới mốc đã chốt, hoặc xử lý theo phương án giữ công việc ở nguồn; không đơn giản tạo lại mọi tác vụ từ snapshot.

Nếu tiền/bộ chứng từ của hồ sơ đổi hợp lệ, xác minh bản dữ kiện và điều kiện cấp tương ứng. Cấp đúng trên dữ kiện cũ khác cấp sai trên cùng dữ kiện. Nếu bản đang mở ở nguồn gửi quyết định sau khi quyền xử lý đã chuyển, cơ chế phải xác định chặn/chuyển/tra kết quả theo quyền và phiên bản; không cho hai quyết định hiệu lực trái chính sách.

Thông điệp cũ có thể đã vào hàng đợi trước t1 nhưng xử lý sau. Chỉ đổi đường dẫn UI/DNS không tự kiểm soát được worker/retry/thông báo còn chờ. Cần danh mục phụ thuộc và ranh giới quyền thực thi tại nơi tạo tác động.

## 6. Đối soát theo khóa, quan hệ và công việc

### 6.1. Thực hiện theo lớp có bằng chứng

```text
Chốt tập nguồn/mốc và quy tắc chuyển có phiên bản
→ kiểm tra chất lượng raw, grain và khóa
→ xác nhận ánh xạ/quan hệ và phần không chuyển có nơi nhận
→ so hiện diện hai chiều theo khóa
→ so dữ kiện, trạng thái, lịch sử và tệp
→ so tác vụ, người nhận/quyền, mốc và kết quả ngoài
→ phân loại chênh, sửa/đối soát lại trong quyền
→ kiểm chứng tiếp tục công việc và bàn giao
```

Dòng raw phải giải thích được thuộc tập chuyển, ngoài phạm vi, lỗi/chưa liên kết hay đã chuyển. Không âm thầm loại các dòng không nạp được rồi so tổng trên phần còn lại. Nếu đích thay mã, dùng mapping đã xác nhận; không INNER JOIN chỉ giữ phần có đối ứng rồi báo đầy đủ.

Kiểm tra một dòng/khóa ở grain so sánh. Nguồn có hai dòng và đích ba dòng cùng khóa có thể tạo sáu cặp khi join; đó không phải sáu hồ sơ. Tách lịch sử/lần nhận/tác động hoặc tổng hợp theo quy tắc có nguồn trước ghép, giữ chi tiết. Không dùng DISTINCT hoặc SUM(DISTINCT amount) để chữa mù vì hai giao dịch khác có thể cùng tiền.

### 6.2. Các chiều phải giữ riêng

| Chiều | Câu hỏi |
|---|---|
| Hiện diện | có cả hai, chỉ nguồn, chỉ đích, chưa nối được? |
| Khóa/quan hệ | mapping duy nhất, đúng cha–con, đúng lần nộp/tác vụ không? |
| Giá trị | tiền/đơn vị/bộ chứng từ/bản có đúng nguồn và hợp lệ không? |
| Trạng thái | cùng nghĩa ở cùng mốc hay đang so snapshot khác thời điểm? |
| Lịch sử | cấp đầu, mốc gốc, chủ thể/quyết định và các lần nhận còn đủ không? |
| Tệp | số/phiên bản/nội dung/quan hệ và truy cập trong quyền có kiểm chứng không? |
| Công việc | ai nhận, việc nào còn mở, quyền ở bên nào và tác động nào đã có? |
| Nghiệp vụ | dữ liệu khớp nhưng có vi phạm tiền/chứng từ/cấp hoặc tác động lặp không? |

Một hồ sơ có thể vừa lệch trạng thái vừa thiếu tệp hoặc sai người nhận. Nếu chọn nhãn chính để phân công, vẫn giữ các cờ riêng; số issue không tự là số hồ sơ. NULL tiền/trạng thái không được gán 0/thành công để làm hai bên khớp; hai NULL trạng thái cũng chưa có nghĩa nghiệp vụ đầy đủ.

### 6.3. Cùng số lượng và tổng vẫn có thể sai

Bộ **giả lập độc lập** sau dùng cùng tiền tệ/grain/mốc; giá trị là tiền khai báo của hồ sơ, chưa tự là tiền đã chi:

| Khóa | Nguồn | Đích |
|---|---|---|
| S1 | 100000 / chờ | 100000 / chờ |
| S2 | 200000 / đã kết thúc | 250000 / chờ |
| S3 | 300000 / chờ | không có |
| S4 | không có | 250000 / chờ |
| Tổng | 3 khóa / 600000 | 3 khóa / 600000 |

S1 khớp phần dữ liệu đang so. S2 lệch tiền +50000 theo chiều đích−nguồn và lệch trạng thái. S3 chỉ nguồn, S4 chỉ đích. Chênh tổng = +50000 −300000 +250000 = 0; số lượng cũng bằng nhưng không phải cùng ba hồ sơ/giá trị/trạng thái.

Cần báo khóa chung 2, chỉ nguồn 1, chỉ đích 1, hợp 4; trên tập sạch này các đẳng thức số lượng phải cân. Tổng bằng không xóa chênh. Trạng thái còn cần nguồn/mốc/lịch sử để biết nguyên nhân, không tự kết luận đích lỗi chỉ từ bảng so.

Không cộng PENDING với đã hoàn tất rồi gọi tổng đã thực hiện. Báo số giá trị thiếu/không hợp lệ và tổng phần biết, không để aggregate bỏ NULL làm người đọc nghĩ dữ liệu đủ. Một checksum/count có thể hỗ trợ kiểm tra, chưa thay so nghĩa/quan hệ/tác vụ; file cùng chữ ký/hash theo cơ chế đã chọn cũng chưa chứng minh quyền/người nhận công việc đúng.

### 6.4. Chứng minh hồ sơ mở có thể tiếp tục

Với nhóm đủ điều kiện, chọn ca đại diện cần thiết để người đúng quyền xem dữ kiện/tệp, nhận tác vụ và tiếp tục từ đúng trạng thái trên bản/môi trường đã chọn. Cùng lúc kiểm tra người không thuộc phạm vi không thực hiện được; có nút hoặc không có nút chưa thay quyền tại nơi thực thi.

Ca H2 cần giữ mốc/cấp/quan hệ và một tác vụ hiệu lực theo cách được quyết định. H3 cần chứng minh lựa chọn hoàn tất ở nguồn hoặc bàn giao không gây mất/hai quyết định. H1 cần thử gửi bổ sung liên kết đúng hồ sơ/bản. H6 cần tra lịch sử mà không tạo tác động mới. H5 cần giải quyết kết quả chưa biết trước khi làm việc có thể lặp.

Nếu thử trên dữ liệu cô lập được dựng sẵn, ghi điều kiện đầu và giới hạn. Một ca dựng trạng thái trực tiếp ở đích chưa chứng minh cơ chế chuyển đã nạp đúng; phải có evidence lần chuyển và evidence tiếp tục công việc. Không tự coi UAT trước chuyển là đủ cho quyền/liên kết sau chuyển.

## 7. Bàn giao quyền xử lý và các bước chuyển có điểm kiểm tra

### 7.1. Một nguồn dữ liệu có thể nhiều bản sao, nhưng quyền tác động phải rõ

Có thể giữ nguồn cũ đọc để tra và đích xử lý cho nhóm đã chuyển, hoặc tách quyền theo từng hồ sơ/nhóm còn ở lại. Phải có quy tắc nhất quán ai được tạo/sửa/quyết định/retry ở từng giai đoạn. “Cả hai cùng mở để tiện” chưa giải quyết xung đột.

Nếu dùng ghi kép/đồng bộ hai chiều, cần khả năng và quy tắc xung đột được xác nhận; không coi việc ghi hai nơi tự an toàn. Nếu hai hệ thống cùng gọi nguồn tiền/thông báo từ dữ liệu sao chép, cùng một ý định có thể tạo tác động hai lần. Kiểm soát phải tới nơi tác động, không chỉ cờ chuyển trong giao diện.

Mã ý định/tác vụ/lịch sử chống lặp và phạm vi hiệu lực cần được giữ/ánh xạ. Mỗi retry sau chuyển không được tự thành ý định mới. Nếu người dùng mở trang cũ trước chuyển rồi gửi sau, nơi thực thi cần kiểm tra quyền/trạng thái có hiệu lực theo cơ chế đã chốt, không tin chỉ việc trang từng được mở.

### 7.2. Runbook đề xuất

| Bước | Việc cần có | Điểm kiểm tra trước tiếp tục |
|---|---|---|
| Chuẩn bị/diễn tập | nguồn/ánh xạ, inventory hồ sơ mở, quyền, kịch bản lỗi và bằng chứng | thời lượng/khả năng và ca quan trọng có kết quả theo tiêu chí |
| Chụp nền | snapshot/tập nguồn tại mốc rõ và lưu khả năng truy vết | grain/khóa/phạm vi/phiên bản đủ, không bỏ nhóm lỗi |
| Nạp nền | nạp dữ liệu/lịch sử theo chế độ đã xác nhận | lỗi nạp/quan hệ/tệp và số lượng có giải thích |
| Chốt phần thay đổi | dừng/điều phối ghi hoặc đồng bộ tới ranh giới theo phương án | bản tạo/sửa/kết thúc và thông điệp đang dở đã được xử lý/ghi trách nhiệm |
| Đối soát cuối | hai chiều dữ liệu và công việc tại mốc chuyển | chênh bắt buộc đã giải quyết, phần ngoài/chưa rõ có cơ chế phù hợp |
| Chuyển quyền xử lý | routing, tài khoản/quyền, worker/tích hợp và người nhận | không hai bên cùng tác động ngoài quy tắc, người đúng tiếp tục được |
| Quan sát sau chuyển | việc mới, việc cũ còn mở, retry muộn và nguồn ngoài | đối soát mới, issue và điều kiện tiếp/thu hẹp/xử lý đã giao |

Đây là mẫu nghiệp vụ/kiểm chứng, không phải lệnh triển khai. Chủ hệ thống xác nhận thứ tự kỹ thuật và những bước có thể song song. [AWS về chuẩn bị cutover](https://docs.aws.amazon.com/prescriptive-guidance/latest/best-practices-migration-cutover/pre-cutover-stage.html) nhấn mạnh runbook có việc, thứ tự, người nhận và diễn tập/phương án dự phòng; bài dùng các yếu tố đó ở mức thích hợp cho chuyển hồ sơ.

Không tự đặt số giờ downtime, hạn đối soát hoặc số lần retry thành SLA của đề. Nếu thêm mốc trong kế hoạch, ghi là đề xuất và xác nhận theo khả năng/tác động. Điều kiện đã đạt theo quyền giao thì tiếp tục; không tạo một cuộc phê duyệt mới cho mọi dòng runbook.

### 7.3. Khi chưa đạt hoặc cần quay về

Trước chuyển, xác định tiêu chí dừng/chưa chuyển nhóm, điểm quyết định và người có quyền chọn sửa tiếp/thu hẹp/quay về. Đối tượng chưa chuyển vẫn phải có nơi xử lý. Một hồ sơ kết quả chưa biết không tự được bỏ hoặc tạo lại để đủ số.

Nếu đích chưa có dữ liệu/tác động mới, cách quay về có thể khác khi đích đã nhận nộp mới, quyết định hoặc nguồn ngoài đã tạo tiền/thông báo. Sau phát sinh mới, bản nguồn cũ có thể không còn cập nhật. Đổi routing về nguồn cũ không tự mang theo dữ liệu/quyền/tác động đó.

Kế hoạch phải biết việc nào đã có kết quả ở đâu, cách giữ/đối soát/khôi phục trong quyền và ngăn thực thi lặp. Rollback mã không thu hồi tác vụ, quyết định, tiền hoặc tin đã phát. Không ghi đè nguồn cũ bằng một snapshot đích không được kiểm chứng, cũng không xóa lịch sử để làm báo cáo khớp.

## 8. Giữ mốc đo và bằng chứng trước–sau

### 8.1. Chờ không được bắt đầu lại chỉ vì đổi hệ thống

Định nghĩa **đề xuất**: chờ tại cấp đã kết thúc = bắt đầu xử lý − vào hàng đợi cấp duyệt; tuổi mở = mốc báo cáo − vào hàng đợi khi xác nhận còn chờ. Vào hàng đợi ở sau tiền/chứng từ đạt và tác vụ đã ghi; bắt đầu xử lý khác phê duyệt xong. Nguồn/khóa tác vụ/lần, đơn vị/múi giờ cần được xác nhận.

Biến thể thời gian **giả lập** cho H2: giữ mốc vào 08:00; chọn t1=10:00 trong phép thử; bắt đầu xử lý ở đích 10:30. Chờ đã kết thúc là 150 phút, không phải 30 phút từ t1. Thời gian xử lý sau chuyển có thể báo riêng nếu cần, nhưng không thay mốc chờ gốc.

Nếu H2 xác nhận còn chờ lúc 10:15 thì tuổi mở tại mốc đó là 135 phút, chưa có chờ đã kết thúc lúc 10:15. Sau bắt đầu 10:30, dữ liệu mới hỗ trợ chờ kết thúc 150 phút; không viết ngược actual sau cùng vào snapshot cũ. H3 đã có bắt đầu 09:00 từ vào 08:30 thì chờ đã kết thúc 30 phút; không làm nó trở lại chờ mới chỉ vì chuyển dữ liệu.

Nếu dữ liệu lịch sử không đủ, giữ “chưa biết” và nguồn cần đối soát, không tự đặt ngày chuyển làm mốc thiếu. Trạng thái thiếu cùng mốc bắt đầu thiếu cũng chưa đủ gọi còn mở. Mốc âm/mâu thuẫn cần xác minh, không lấy trị tuyệt đối để báo.

### 8.2. Cấp đầu, bản dữ kiện và độ bao phủ

Đề xuất đo sai cấp lần đầu trên phiếu tiền hợp lệ/FULL đã định tuyến lần đầu. Cấp thực được so với nguồn đúng theo cùng dữ kiện/bản. H4 phải giữ cấp đầu sai và hành động khắc phục nếu có; sửa ở đích không làm lịch sử nguồn thành đúng.

Đổi dữ kiện hợp lệ dẫn tới đổi cấp đúng cần được phân biệt với sửa sai trên cùng dữ kiện. Phiếu tiền sai hoặc thiếu chứng từ vẫn tạo cấp là vi phạm điều kiện tiếp nhận riêng, không để ngoài mẫu số rồi quên. Quyền người quyết định sai cũng là vấn đề riêng dù cấp được định tuyến đúng.

Tập **giả lập độc lập**: tám phiếu đủ điều kiện, bảy đủ log cấp đầu gồm sáu đúng/một sai, một chưa xác nhận cấp thực. Sai cấp quan sát 1/7 ≈ 14.29%; bao phủ 7/8 = 87.5%; tỷ lệ toàn tám chưa biết. Không gán ca thiếu log theo expected; các số này không phải ngưỡng chấp nhận. Mẫu số 0 không tự là 0% lỗi.

Nếu nguồn/đích dùng định nghĩa/mốc khác, lưu phiên bản chỉ số và tính lại từ nguồn tin cậy khi có thể; nếu không, báo giới hạn. Không gọi chênh lệch do đặt lại mốc/đổi mẫu số là cải thiện. Các phép tính giả lập không chứng minh hệ thống thật giảm chờ/sai cấp; cần dữ liệu và cách so sánh phù hợp sau chuyển.

### 8.3. Hồ sơ bằng chứng một lần chuyển

Mẫu **đề xuất**:

```text
Mã đợt/lần chạy, bản quy tắc chuyển, ứng dụng/cấu hình:
Phạm vi và ngoài phạm vi, nguồn/đích, grain/khóa:
Snapshot/mốc nguồn; thời điểm trích/nạp và watermark/ranh giới có nghĩa:
Mapping dữ liệu, trạng thái, quyền, tác vụ và lịch sử có phiên bản:
Số raw/trong phạm vi/không chuyển/lỗi/chưa liên kết:
Kết quả theo khóa: hiện diện, giá trị, trạng thái, quan hệ, tệp:
Kết quả công việc: người nhận, quyền thực thi, mốc và tác động:
Phần thay đổi sau snapshot và bằng chứng áp tới ranh giới:
Ca tiếp tục hồ sơ/ca từ chối/quay về liên quan, expected và actual:
Chênh lệch, tác động đã biết, giới hạn, người nhận và điều kiện đóng:
Quyết định bàn giao/phạm vi/hiệu lực theo quyền đã xác nhận:
```

Lưu kết quả trước sửa, bản sửa và lần đối soát sau. Các ID mẫu không thay bằng chứng thật; không điền actual theo đáp án hoặc ghi PASS chỉ vì job nạp hoàn tất. Link/phụ lục cần gắn bản/lần chạy, không thay mọi thứ bằng “latest”.

Đối soát lại có thể cho thấy hồ sơ mới khớp sau dữ liệu đến muộn, nhưng lần cũ vẫn phản ánh điều đã biết ở mốc đó. Giữ lịch sử để giải thích khoảng thời gian công việc ở đâu và ai nhận. Khi một issue chỉ giải quyết phần mapping, chưa tự kết luận tác động cũ hoặc quyền đã được khắc phục.

## 9. Các ca độc lập khi chuyển hệ thống

### 9.1. Hoàn tiền: chuyển kết quả và định danh, không hoàn lại

Đơn hàng 900000 đồng có hai ý định hoàn 300000 và 200000; yêu cầu thứ hai gửi trùng. Khi hai khoản đã được nguồn xác nhận thành công, expected tổng 500000, còn 400000. Ba receipts có thể chỉ hai ý định/tác động tiền.

Khi chuyển, cần giữ/nối mã đơn, ý định/nội dung, các lần nhận, giao dịch nguồn, trạng thái/kết quả và số dư theo nguồn. Nếu bản retry cũ tới đích mới, nó vẫn thuộc ý định thứ hai theo hợp đồng, không tự là khoản hoàn thứ ba vì mã giao dịch cục bộ thay đổi.

Nếu nguồn tiền đã hoàn mà kết quả ở hệ thống cũ chưa xác nhận, đó là trường hợp phải tra/đối soát, không dùng việc đích chưa có dòng để gọi hoàn mới. Cùng tiền không tự là trùng; cùng mã khác nội dung cần hành vi xung đột. Chỉ lưu một cờ “đã nhận” chưa chứng minh tác động đã hoàn tất hoặc đủ chống lặp tới nơi tiền được ghi.

Màn hình còn 400000 chưa thay bằng chứng hai khoản tiền thật. Nếu actual có thêm 200000 do chuyển/replay, giữ tác động sai, không DISTINCT bỏ hoặc sửa expected. Bài không hoàn tiền thật; khắc phục nếu có cần quyền/trạng thái thật và kết quả riêng.

### 9.2. Fit-Gap với hai CRM

So sánh **hai phương án CRM**, giả lập CRM-A/CRM-B. Nếu khả năng chuyển dữ liệu/công việc là tiêu chí nhu cầu đã xác nhận, dùng cùng tập dữ liệu/grain/khóa/trạng thái, phạm vi quyền và bằng chứng để so mỗi phương án/cấu hình/phiên bản.

Một công cụ nhập đủ số dòng chưa chứng minh đủ quan hệ, lịch sử, quyền và tiếp tục công việc. Prototype/mock do nhóm dựng chưa chứng minh CRM thực có khả năng đó. Ghi phần fit/gap/chưa rõ, không sửa nhu cầu theo bên ưa thích. Chưa đủ dữ liệu đáp ứng/chi phí thì chưa chọn thắng, và thử chuyển một phần chưa là nghiệm thu toàn CRM.

### 9.3. Ba hồ sơ nhà cung cấp độc lập

Có **ba hồ sơ riêng, độc lập với Fit-Gap**. Bên chưa chứng minh đủ điều kiện phải loại trước chấm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện bắt buộc: chỉ NCC-1/NCC-3 vào chấm ở lần xét này.

Nếu chuyển dữ liệu đánh giá, giữ hồ sơ/bằng chứng/tiêu chí/phiên bản/kết luận và quyền. Không ánh xạ “đã nhận hồ sơ” thành “đủ điều kiện” rồi cho NCC-2 vào chấm ở đích. Giá/điểm không bù điều kiện chưa chứng minh. Chưa có điểm/trọng số thì chưa xếp hai bên. Nếu được phép bổ sung/xét lại, giữ từng lần, không sửa quá khứ thành đủ từ đầu hoặc lấy dữ liệu CRM điền thay.

### 9.4. API giao hàng: giữ lịch sử nhận và xử lý

Đối soát sự kiện sai thứ tự, trùng hoặc thất lạc theo mã vận đơn/mã sự kiện. Ví dụ **giả lập bổ sung**: nguồn xác nhận thứ tự nghiệp vụ E1→E2→E3 cho WB001; đích nhận E1,E3,E3,E2. Có bốn receipts và ba cặp khóa duy nhất; E3 trùng, E2 muộn; cuối chuỗi E2 đã có.

Khi chuyển, cần tập sự kiện duy nhất/nội dung, các lần nhận, thứ tự nguồn, phần khuyết/chưa xử lý và kết quả/tác động. Không chỉ chuyển trạng thái cuối rồi quên khóa đã xử lý, vì retry sau chuyển có thể làm lại tác động. Cũng không coi đã thấy khóa là đã hoàn tất khi sự kiện mới chỉ được lưu trước lỗi.

Không để E2 cũ làm lùi vì tới sau E3; cùng khóa khác nội dung cần xung đột theo hợp đồng. Mã event rỗng ở bản nhận khác sự kiện chưa tới. Chưa thấy E2 ngay sau E3 chưa đủ gọi thất lạc: cần tập kỳ vọng, mốc/hạn và đối soát nguồn–đích. Đề hiện tại chưa cho nghĩa trạng thái cụ thể hay chính sách thông báo, nên không tự gán E3 là Đã giao hoặc thêm tiêu chí thông báo từ tình huống khác.

Chuyển routing không tự xử lý các thông điệp còn ở hàng đợi cũ; cần quyền/định danh và nơi nhận rõ để không mất/lặp. API đã nhận theo hợp đồng chưa tự là giao dịch nghiệp vụ hoàn tất. Không replay hoặc gửi thông báo thật trong bài.

## 10. Bài tập thực hành

Các bài dùng dữ liệu giả lập, chỉ lập kế hoạch/bảng/ca. Không trích/nạp dữ liệu thật, đổi quyền, dừng hệ thống hoặc thực thi lại giao dịch. Làm trước khi xem gợi ý tự đối chiếu.

### Bài 1. Thẻ phạm vi và phần thay đổi

Giả lập snapshot nguồn tại t0, chuyển quyền tại t1; giữa hai mốc H1 bổ sung, H2 bắt đầu xử lý, H3 có quyết định và một hồ sơ mới được nhận. Đội chuyển chỉ lấy các bản ghi tạo sau t0 rồi gọi là delta đầy đủ.

Viết thẻ phạm vi/khóa/grain/mốc và quyền ghi. Nêu phần thay đổi bị bỏ sót, cách chứng minh nguồn/đích cùng ranh giới và những câu hỏi cần chốt nếu chọn dừng ghi hoặc đồng bộ. API/bản nhận trong khoảng chuyển phải được xử lý ở đâu? Không tự đưa ra một downtime/SLA của tổ chức.

### Bài 2. Tám hồ sơ mở/đã kết thúc

Dùng H0–H7 phần 5. Lập bảng: dữ liệu/lịch sử cần giữ, công việc đang mở, hệ thống/người tiếp tục theo phương án đề xuất, tác vụ/quyền có hiệu lực, chênh phải giải quyết trước tiếp tục và bằng chứng cần có.

Chỉ rõ xử lý H0 tiền sai; H1 thiếu chứng từ; H2 đang chờ; H3 đang xử lý; H4 sai cấp; H5 chưa rõ kết quả; H6 đã kết thúc; H7 chưa biết đủ chứng từ. Phương án giữ một nhóm ở nguồn có được không, và nhóm đó có được biến mất khỏi inventory trách nhiệm không?

### Bài 3. Tổng bằng có đủ không?

Dùng bộ S1–S4: nguồn S1/100000/chờ, S2/200000/đã kết thúc, S3/300000/chờ; đích S1/100000/chờ, S2/250000/chờ, S4/250000/chờ. Cùng grain/tiền tệ/mốc theo giả định đề.

Tính số khóa từng bên/chung/hợp/chỉ một phía, tổng và chênh; lập cờ chênh từng khóa. Có thể đóng đối soát vì đều ba dòng/600000 không? Nếu nguồn có hai dòng/khóa còn đích ba dòng/khóa, join trực tiếp có bao nhiêu cặp và cần biết gì trước khi gom/chọn?

### Bài 4. Bàn giao tác vụ và quyền cũ

Giả lập H2 chuyển sang đích nhưng T2 ở nguồn vẫn nhận quyết định; người dùng đã mở màn hình cũ trước t1 và gửi sau t1. Một worker cũ còn giữ yêu cầu tạo tác vụ từ trước mốc chuyển.

Nêu điều kiện quyền/trạng thái/phiên bản cần chốt tại nơi thực thi, cách tránh hai tác vụ/quyết định hiệu lực và bằng chứng kiểm tra. Có đủ nếu chỉ đổi routing màn hình không? Nếu có phát sinh mới ở đích rồi cần quay về, việc đổi routing về nguồn cũ còn thiếu gì?

### Bài 5. Mốc chờ, cấp đầu và thiếu log

Với biến thể H2 vào hàng đợi 08:00, t1=10:00, bắt đầu ở đích 10:30; tại 10:15 xác nhận còn chờ. H3 vào 08:30, bắt đầu 09:00 trước chuyển. Tập riêng có tám phiếu đủ điều kiện, bảy đủ log cấp đầu gồm sáu đúng/một sai, một chưa biết.

Tính chờ/tuổi mở theo mốc; có được đặt lại từ t1 không? Tính tỷ lệ sai quan sát/bao phủ và giới hạn toàn tám. Nếu sửa cấp sau chuyển, có xóa cấp đầu sai không? Nêu vì sao dữ liệu thiếu không được điền theo expected hoặc ngày chuyển.

### Bài 6. Các ca độc lập

**a. Hoàn tiền.** Đơn 900000, hai ý định 300000/200000, thứ hai trùng. Đích chưa có kết quả nhưng nguồn tiền có thể đã hoàn. Tính expected khi đã xác nhận hai khoản và nêu dữ liệu/định danh phải chuyển trước retry.

**b. Fit-Gap.** Hai CRM-A/CRM-B; một bên mới nhập đủ số dòng trên mock, chưa có bằng chứng quan hệ/công việc/quyền và chi phí đầy đủ. Có thể ghi toàn bộ fit hoặc chọn thắng không?

**c. Nhà cung cấp.** Ba hồ sơ độc lập CRM: NCC-1/NCC-3 chứng minh đủ, NCC-2 chưa chứng minh điều kiện bắt buộc; nguồn lưu “đã nhận” cho cả ba. Đích ánh xạ cả ba “đủ điều kiện”. Chỉ ra lỗi và tập được chấm; chưa điểm/trọng số có xếp hạng được không?

**d. API.** Nguồn xác nhận E1→E2→E3/WB001, nhận E1,E3,E3,E2; đích mới chỉ nạp trạng thái cuối, không có lịch sử/khóa xử lý. Đếm receipts/khóa duy nhất, nêu phần thiếu của phương án chuyển và bằng chứng trước khi gọi thất lạc. Không suy trạng thái mới nhất chỉ từ giờ nhận.

## 11. Gợi ý tự đối chiếu

Các gợi ý áp dụng cho dữ liệu giả lập; chưa là actual hay quyết định chuyển hệ thống thật. Phương án khác vẫn phù hợp nếu giữ nguồn/quyền, kết quả và đường truy vết.

### 11.1. Đối chiếu Bài 1

Thẻ cần phạm vi hồ sơ/đơn vị/kênh/trạng thái, grain của hồ sơ–tác vụ–lần nộp–quyết định, khóa/mapping, snapshot t0 và ranh giới t1, mốc phản ánh thực của đích và quyền xử lý ở từng bên. Hồ sơ ngoài phạm vi có người/hệ thống nhận, không chỉ một điều kiện lọc.

Chỉ lấy tạo mới sau t0 bỏ cập nhật H1, mốc/trạng thái H2 và quyết định H3; có thể bỏ thay quan hệ/quyền, kết thúc/hủy/xóa theo chính sách hoặc kết quả nguồn ngoài. Cần cơ chế ghi nhận/áp dụng đủ loại theo bản/thứ tự và bằng chứng tới ranh giới, hoặc phương án dừng/điều phối ghi có kiểm soát. Không tự tin updatedAt hoặc job hoàn tất là đủ.

Nếu dừng ghi, xác định lúc nào/hệ thống nào, bản tới bị từ chối hay giữ bền/ở đâu và người tiếp tục. Nếu đồng bộ, chốt snapshot nhất quán, thay đổi tới mốc, bản trùng/muộn/xung đột và kiểm tra chưa bỏ sót. API đã nhận phải đúng cam kết; không làm mất bản được nhận trong khoảng chuyển. Số giờ dừng/hạn theo dõi là đề xuất cần xác nhận, không do dữ kiện đề tự sinh.

### 11.2. Đối chiếu Bài 2

H0 giữ raw/hành vi cũ và vấn đề tiền 0; chưa được coi qua kiểm tra tiền hoặc đưa vào cấp. H1 giữ lý do/bộ/bản/quan hệ bổ sung, có nơi nhận lần mới và đánh giá lại tiền→chứng từ→cấp. H2 giữ T2/mapping, cấp/người/mốc 08:00 và chỉ quyền thực thi hợp lệ theo phương án. H3 cần quyết định hoàn tất ở nguồn hay bàn giao trạng thái dở, giữ 08:30/09:00, quyền và kết quả.

H4 giữ T4/cấp đầu sai cùng dữ kiện; nguồn đúng 25000000/FULL là giám đốc. Cần xác minh/khắc phục trong quyền, không tiếp tục sai cấp hoặc xóa lịch sử. H5 chưa rõ kết quả phải tra nơi tạo tác vụ theo ý định/nội dung, không tự tạo mới chỉ vì đích chưa có dòng. H6 chuyển/giữ tra cứu quyết định theo quyền và nguồn lịch sử, không tái thực thi. H7 có tệp chưa là FULL; giữ UNKNOWN và cơ chế xác minh được chốt.

Có thể để một nhóm hoàn tất ở nguồn nếu đó là phương án có căn cứ, còn hỗ trợ/quyền/phụ thuộc/điểm kết thúc rõ. Nhóm đó vẫn nằm trong inventory trách nhiệm và báo cáo liên quan, dù không nằm trong tập công việc được bàn giao sang đích. Không gọi dữ liệu tra cứu ở đích là quyền xử lý.

Bằng chứng cần mapping hồ sơ/lần nộp/tác vụ/quyết định, nguồn tiền/chứng từ/cấp, mốc/lịch sử, quyền chủ thể và ca tiếp tục công việc trên bản phù hợp. Tạo trạng thái trực tiếp ở đích chưa tự chứng minh cơ chế chuyển đúng.

### 11.3. Đối chiếu Bài 3

Nguồn ba khóa/600000, đích ba khóa/600000, chung S1/S2 là hai, chỉ nguồn S3 một, chỉ đích S4 một, hợp bốn. S1 khớp phần đang so; S2 lệch +50000 và khác trạng thái; S3/S4 không có đối ứng. Chênh ròng +50000−300000+250000=0 không xóa các issue. Chưa đủ đóng vì tổng/count bằng.

Hai dòng nguồn và ba dòng đích cùng khóa có thể tạo sáu cặp nếu mọi cặp khớp điều kiện join. Đó là cặp ghép, không là sáu giao dịch mới. Cần grain/lịch sử/phiên bản, mốc nghiệp vụ/nhận, mã tác động và ý định trước khi chọn bản hoặc tổng hợp.

Nếu là tác động thật, giữ chúng để thấy count/sum theo ý định; không DISTINCT bỏ. Nếu là lịch sử, chọn trạng thái tại mốc theo nguồn/phiên bản và giữ lịch sử. Nếu là receipts, tách đếm nhận và sự kiện/ý định. SUM(DISTINCT amount) có thể bỏ hai giao dịch khác cùng tiền; NULL không được bù thành đúng/0 để làm tổng khớp.

### 11.4. Đối chiếu Bài 4

Cần biết tác vụ nào có hiệu lực, hồ sơ/dữ kiện/bản nào, hệ thống/chủ thể nào được quyết định từ t1 và yêu cầu cũ được xử lý ra sao. Nơi tạo tác động kiểm tra điều kiện có hiệu lực, không chỉ dựa vào trang đã mở trước. Worker/hàng đợi/retry cũ cũng cần cùng ranh giới trách nhiệm hoặc kết quả tra/điều phối phù hợp.

Chỉ đổi routing màn hình chưa chặn lời gọi cũ/worker hoặc giải quyết tác vụ đang dở. Phương án có thể là kết thúc quyền tác vụ cũ có kiểm soát và ánh xạ tiếp tục ở đích, hoặc giữ nhóm đó ở nguồn; phải được xác nhận và có bằng chứng không mất/hai quyết định hiệu lực trái chính sách. Không tự coi “hủy cũ rồi tạo mới” luôn an toàn, vì có thể đã có quyết định/tác động giữa hai bước.

Ca cần lịch sử trước/sau, mã ý định/task/mapping, chủ thể/quyền và kết quả ở nguồn thực. Nếu đích đã có phát sinh mới rồi quay về, cần đối soát/giữ/khôi phục phần mới và tác động ngoài, không dùng nguồn cũ lỗi thời. Đổi routing hoặc rollback mã không thu hồi tiền/tin/quyết định đã tạo. Hành động thực tế phải trong quyền/cơ chế được chọn.

### 11.5. Đối chiếu Bài 5

H2 chờ đã kết thúc 10:30−08:00=150 phút, không phải 30 từ t1. Tại 10:15 còn chờ thì tuổi mở 135 phút, chưa có chờ đã kết thúc ở mốc đó. H3 chờ đã kết thúc 09:00−08:30=30 phút và không bắt đầu lại khi chuyển. Không trộn tuổi mở với chờ kết thúc trong cùng trung bình.

Sai cấp quan sát 1/7×100%≈14.29%, bao phủ 7/8=87.5%, toàn tám chưa biết. Không điền ca thiếu log theo expected hoặc ngày chuyển. Sửa cấp sau giữ sai đầu; dữ kiện đổi hợp lệ cần bản/lịch sử để phân biệt. Nếu nguồn mốc/định nghĩa khác, ghi phiên bản và giới hạn so sánh, tính lại từ nguồn tin cậy nếu có thể.

Những phép tính này kiểm tra cách bảo toàn/diễn giải dữ liệu giả lập, chưa chứng minh cải thiện thật. Tiền sai/thiếu chứng từ vẫn có tác vụ và người sai quyền thực hiện là các vấn đề riêng, không được bỏ vì mẫu số chỉ gồm phiếu đủ điều kiện.

### 11.6. Đối chiếu Bài 6

**a. Hoàn tiền:** expected sau hai khoản thành công là tổng 500000/còn 400000; bản gửi trùng không tạo khoản thứ ba. Cần chuyển/nối mã đơn, ý định/nội dung, receipts, giao dịch nguồn/trạng thái và kết quả. Nếu chưa rõ, tra/đối soát nguồn trước tạo tác động; đích thiếu dòng không chứng minh chưa hoàn. Cùng tiền không tự là cùng ý định, cùng mã khác nội dung cần hợp đồng. Không hoàn thật trong bài.

**b. Fit-Gap:** hai CRM vẫn là hai phương án. Nhập đủ số dòng trên mock chưa chứng minh quan hệ/lịch sử/quyền/công việc hoặc năng lực sản phẩm/cấu hình thật. Cần cùng tiêu chí/dữ liệu/bản/mức bằng chứng cho cả hai và chi phí/đáp ứng phù hợp. Chưa đủ để toàn bộ fit hoặc chọn thắng; không sửa nhu cầu theo bên ưa thích.

**c. Nhà cung cấp:** đã nhận khác đủ điều kiện. Ánh xạ NCC-2 sang đủ là sai nghĩa và làm vi phạm loại trước chấm. Chỉ NCC-1/NCC-3 được chấm ở lần xét này, giá/điểm không bù điều kiện. Chưa điểm/trọng số thì chưa xếp hai bên. Hồ sơ độc lập CRM; bổ sung/xét lại nếu được phép giữ nguồn/bằng chứng/kết luận/phiên bản từng lần.

**d. API:** bốn receipts/ba cặp khóa duy nhất; E3 trùng, E2 muộn theo nguồn; cuối chuỗi E2 đã có. Chỉ chuyển trạng thái cuối thiếu lịch sử/định danh/trạng thái xử lý nên có nguy cơ mất việc chưa xong hoặc replay tạo lại tác động. Cần giữ phần khuyết/chưa xử lý, bản trùng/xung đột và kết quả/tác động theo hợp đồng. Chưa thấy ngay sau E3 chưa đủ gọi mất, cần tập kỳ vọng/thời hạn/mốc và đối soát hai bên. Không suy ngữ nghĩa trạng thái từ giờ nhận/mã; đề hiện tại chưa cho chính sách thông báo cụ thể.

## 12. Những lỗi thường gặp khi chuyển dữ liệu và hồ sơ mở

| Lỗi | Cách sửa kế hoạch/đối soát |
|---|---|
| Nạp đủ dòng là chuyển thành công | kiểm tra quan hệ, nghĩa trạng thái, quyền và tiếp tục công việc |
| Một snapshot được gọi trạng thái cuối dù nguồn còn thay đổi | chốt mốc/delta hoặc dừng ghi có kiểm soát, đối soát ranh giới |
| Delta chỉ gồm tạo mới | bao phủ cập nhật/kết thúc/hủy/quan hệ/quyền và kết quả ngoài liên quan |
| Cùng số lượng/tổng là khớp | so từng khóa hai chiều, giữ chênh giá trị/trạng thái và nhóm chỉ một bên |
| Join nhiều–nhiều rồi SUM/DISTINCT | xác nhận grain, giữ raw và chọn/gom theo quy tắc có nguồn |
| Mã thiếu gán chung, ghép theo tên/tiền | giữ nhóm chưa liên kết, mapping có nguồn và kiểm tra duy nhất |
| DONE hoặc có tệp được ánh xạ thành đã duyệt/FULL | xác nhận nghĩa nguồn và bản/dữ kiện, giữ phần chưa biết |
| Hồ sơ cũ nạp qua API Nộp mới | kiểm soát chế độ nạp/lịch sử và tác động được phép |
| Tác vụ cũ/mới cùng còn quyền xử lý | chốt quyền theo hồ sơ/giai đoạn, kiểm tra ở nơi thực thi |
| Đổi routing nhưng bỏ worker/retry/hàng đợi cũ | lập inventory phụ thuộc và quyền/tác động sau mốc chuyển |
| Quyết định cũ trông như do người nạp tạo | giữ chủ thể/quyền/dữ kiện/bản và nguồn lịch sử |
| Sai cấp cũ được sao vào luồng hoạt động hoặc bị xóa | giữ raw/lịch sử, giải quyết điều kiện hiện tại theo nguồn và quyền |
| Kết quả chưa biết coi như chưa có | tra/đối soát theo ý định tới nơi tác động, không tự tạo mới |
| Đặt lại mốc chờ/cấp đầu thành ngày chuyển | giữ mốc/lịch sử gốc và phiên bản phép đo, báo thiếu dữ liệu |
| Giữ hệ thống cũ không có người nhận hồ sơ cũ | inventory trách nhiệm, hỗ trợ/phụ thuộc và điều kiện kết thúc rõ |
| Quay về nguồn cũ bỏ dữ liệu phát sinh ở đích | đối soát/khôi phục phần mới và tác động ngoài theo kế hoạch có quyền |
| Tệp/đường dẫn có nhưng người đúng không đọc được | kiểm tra phiên bản/quan hệ/nội dung và quyền truy cập |
| Job hoàn tất hoặc bảng expected thành actual | lưu run/mốc/bằng chứng nguồn và kết quả tiếp tục công việc thật |

Bàn giao nên cho phép lần từ một hồ sơ nguồn tới dữ kiện, tác vụ, người nhận, lịch sử và kết quả ở đích hoặc nơi còn tiếp tục xử lý. Phần chưa chuyển/chưa biết phải có nơi nhận và giới hạn rõ. Nhờ vậy nhóm đánh giá được tính liên tục của công việc, thay vì chỉ nhìn tổng số dòng đã nạp.
