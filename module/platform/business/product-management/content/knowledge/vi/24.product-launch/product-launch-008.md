# Lập kế hoạch chuyển đổi dữ liệu, hướng dẫn và thông báo thay đổi

> **Trọng tâm bài học:** Lập một kế hoạch chuyển tiếp nối dữ liệu, hướng dẫn tác vụ và thông báo theo từng nhóm chịu ảnh hưởng. **Nguyên tắc cốt lõi:** Chỉ mở một đợt khi có bằng chứng dữ liệu đúng nghĩa, quyền được bảo toàn và người dùng tiếp tục làm được việc; lịch ra mắt hay tỷ lệ gửi thông báo không thay thế các điều kiện này.

## Mục tiêu học tập

- Phân loại tác động của thay đổi theo dữ liệu, quyền, tác vụ và nhóm người dùng để lập ma trận chuẩn bị.
- Thiết kế quy tắc ánh xạ, đối soát và xử lý ngoại lệ cho từng đợt chuyển đổi.
- Viết tiêu chí cho tiếp tục, dừng và phục hồi với bằng chứng cùng vai trò có quyền quyết định.
- Xây dựng hướng dẫn theo tác vụ và thông báo nêu rõ đối tượng, thời gian, ảnh hưởng, hành động và nơi hỗ trợ.
- Tính đúng chỉ số chuyển đổi, tiếp nhận và nhu cầu hỗ trợ; áp dụng chúng để quyết định mở rộng hoặc kết thúc chuyển tiếp.

## Bối cảnh bài học

Một sản phẩm có thể ra mắt đúng ngày nhưng vẫn thất bại trong trải nghiệm của khách hàng: dữ liệu xuất hiện sai chỗ, người dùng không biết hoàn thành công việc quen thuộc, hoặc quản trị viên chỉ biết có thay đổi khi đồng nghiệp bắt đầu gửi yêu cầu hỗ trợ. Vì vậy, kế hoạch ra mắt phải bao gồm cách chuyển trạng thái hiện tại sang trạng thái mới, không chỉ cách giới thiệu tính năng mới.

Trong quản trị sản phẩm, ba luồng công việc cần được lập kế hoạch cùng nhau:

- **Chuyển đổi dữ liệu:** dữ liệu, quan hệ, lịch sử và quyền truy cập được đưa sang mô hình mới như thế nào.
- **Hướng dẫn sử dụng:** mỗi nhóm người dùng cần biết và thực hiện được điều gì để tiếp tục công việc.
- **Thông báo thay đổi:** ai cần nhận thông tin nào, trước thời điểm nào, qua kênh nào và cần làm gì sau khi đọc.

Sau bài học, người học có thể lập danh mục tác động, chọn cách triển khai theo mức rủi ro, viết tiêu chí nghiệm thu dữ liệu, thiết kế hướng dẫn theo tác vụ và xây dựng một lịch thông báo có người chịu trách nhiệm. Kết quả cần là một kế hoạch đủ cụ thể để các nhóm sản phẩm, kỹ thuật, thiết kế, vận hành và hỗ trợ cùng thực thi.

## 1. Xác định trạng thái đích trước khi lập lịch ra mắt

### 1.1. Ra mắt là thay đổi một hệ thống đang được sử dụng

Với người dùng mới, sản phẩm mới có thể chỉ là một giao diện khác. Với người dùng hiện hữu, thay đổi còn chạm đến thói quen, dữ liệu đã tích lũy, quyền hạn và các cam kết với đồng nghiệp.

Ví dụ, đổi tên “Bảng công việc” thành “Dự án” có thể kéo theo:

- Đường dẫn cũ cần tiếp tục mở đúng nội dung hoặc dẫn tới nơi thay thế phù hợp.
- Báo cáo đã lưu cần dùng đúng mã trạng thái mới.
- Người có quyền xem không được vô tình có quyền sửa.
- Tài liệu đào tạo, ảnh chụp màn hình và câu trả lời của đội hỗ trợ phải được cập nhật.
- Quản trị viên cần hiểu thay đổi trước khi hướng dẫn các thành viên khác.

Một thay đổi nhỏ trên giao diện chưa chắc là một thay đổi nhỏ trong vận hành. Ngược lại, thay đổi kỹ thuật lớn nhưng không ảnh hưởng tác vụ hoặc dữ liệu của người dùng có thể không cần chiến dịch thông báo rộng. Phạm vi truyền thông phải dựa trên tác động thực tế.

### 1.2. Viết trạng thái đích bằng điều người dùng làm được

Tránh mô tả trạng thái đích chỉ bằng câu “đã chạy chuyển đổi” hoặc “đã gửi email”. Những câu này mô tả hoạt động của đội dự án, chưa chứng minh khách hàng đã chuyển đổi thành công.

Một trạng thái đích có thể là:

> Sau khi tài khoản được chuyển sang phiên bản mới, thành viên vẫn tìm thấy công việc cũ, thấy đúng người phụ trách và lịch sử, giữ nguyên phạm vi quyền truy cập, đồng thời tự hoàn thành được thao tác cập nhật tiến độ mà không cần đội hỗ trợ làm hộ.

Từ phát biểu này có thể suy ra bốn nhóm tiêu chí:

| Nhóm tiêu chí | Câu hỏi cần trả lời | Bằng chứng dự kiến |
|---|---|---|
| Tính toàn vẹn dữ liệu | Các bản ghi và quan hệ cần bảo toàn đã đúng chưa? | Báo cáo đối soát theo tài khoản và loại dữ liệu |
| Khả năng tiếp tục công việc | Tác vụ quan trọng có chạy được sau chuyển đổi không? | Kịch bản kiểm thử đầu cuối và kết quả quan sát sử dụng |
| Sự sẵn sàng của con người | Người dùng và đội hỗ trợ có biết phải làm gì không? | Thử nghiệm hướng dẫn, buổi diễn tập và bộ trả lời hỗ trợ |
| Khả năng vận hành | Có phát hiện, khoanh vùng và xử lý sự cố được không? | Bảng theo dõi, người trực, điều kiện dừng và phương án phục hồi |

Product Manager chịu trách nhiệm làm rõ ý nghĩa thành công và các đánh đổi. Kỹ thuật chịu trách nhiệm thiết kế, ước lượng và xác nhận tính khả thi kỹ thuật. Việc chuyển đổi không nên trở thành lời hứa của riêng một bên.

## 2. Lập danh mục thay đổi và ma trận tác động

### 2.1. Kiểm kê những gì thực sự thay đổi

Với mỗi thay đổi, ghi ít nhất trạng thái cũ, trạng thái mới, người bị ảnh hưởng, hành động bắt buộc và hậu quả nếu không xử lý. Đừng chỉ kiểm kê màn hình. Hãy xét cả dữ liệu nhập xuất, báo cáo, liên kết, tích hợp, quyền truy cập, tài liệu và quy trình hỗ trợ.

| Hạng mục | Trạng thái cũ → mới | Tác động cần xử lý | Đầu ra của kế hoạch |
|---|---|---|---|
| Dữ liệu | Ba trạng thái công việc → bốn trạng thái | Cần ánh xạ rõ; không tự suy diễn trạng thái mới | Bảng ánh xạ và kiểm tra phân bố |
| Quyền | Vai trò trên bảng → vai trò trên dự án | Có thể tăng hoặc mất quyền ngoài ý muốn | Ma trận quyền và ca kiểm thử truy cập |
| Tác vụ | Nút cập nhật tiến độ đổi vị trí | Người dùng mất thời gian tìm thao tác quen thuộc | Hướng dẫn ngắn ngay tại tác vụ |
| Liên kết | Đường dẫn bảng cũ → đường dẫn dự án mới | Bookmark, thông báo và liên kết chia sẻ có thể hỏng | Quy tắc chuyển hướng có kiểm tra quyền |
| Tích hợp | Mã trạng thái đầu ra thay đổi | Hệ thống bên ngoài có thể đọc sai kết quả | Kế hoạch tương thích và thông báo riêng |
| Vận hành | Công cụ hỗ trợ thay đổi | Nhân viên hỗ trợ có thể hướng dẫn theo giao diện cũ | Kịch bản hỗ trợ và môi trường thực hành |

Những hạng mục không thay đổi cũng nên được xác nhận khi chúng quan trọng. Chẳng hạn, “tệp đính kèm và mã công việc được giữ nguyên” giúp đội kiểm thử biết phải bảo vệ điều gì. Chỉ đưa cam kết đó vào thông báo khách hàng sau khi có bằng chứng phù hợp.

### 2.2. Phân nhóm theo tác động, không chỉ theo gói dịch vụ

Một người dùng trong gói miễn phí nhưng đang quản lý dự án gấp có thể chịu tác động lớn hơn một tài khoản trả phí không còn hoạt động. Các chiều phân nhóm hữu ích gồm:

- Có cần tự thao tác trước khi chuyển đổi hay không.
- Mức độ phụ thuộc vào tính năng, dữ liệu hoặc tích hợp sắp thay đổi.
- Quyền quyết định: chủ tài khoản, quản trị viên, người thao tác hằng ngày, người chỉ xem.
- Độ phức tạp dữ liệu: dữ liệu cũ, tùy biến, nhiều tệp hoặc nhiều quan hệ.
- Khung giờ sử dụng, ngôn ngữ và nhu cầu tiếp cận nội dung.
- Khả năng nhận thông báo: có đăng nhập thường xuyên không, địa chỉ liên hệ có còn phù hợp không.

Những nhóm này có thể giao nhau. Một quản trị viên vừa là người dùng thường xuyên vừa là chủ tích hợp. Khi tính phạm vi tiếp cận, cần khử trùng lặp theo đơn vị đã chọn; không cộng các nhóm chồng lấn rồi gọi đó là tổng người dùng.

### 2.3. Ưu tiên theo hậu quả và khả năng phục hồi

Có thể dùng ba câu hỏi để xếp mức chú ý:

1. Nếu chuyển đổi sai, người dùng mất khả năng làm việc, mất dữ liệu hay chỉ cần học lại một thao tác?
2. Có phát hiện sai lệch trước khi người dùng chịu tác động không?
3. Có thể phục hồi trong khoảng gián đoạn chấp nhận được không?

Lộ dữ liệu do sai quyền, mất lịch sử giao dịch hoặc sai số liệu ra quyết định thường cần điều kiện dừng nghiêm ngặt hơn thay đổi nhãn hiển thị. Không dùng một điểm tổng hợp để che khuất một rủi ro không thể chấp nhận. Nếu chưa có cách kiểm chứng quyền truy cập, điểm số tốt ở các hạng mục khác không làm đợt chuyển đổi đủ an toàn.

## 3. Thiết kế kế hoạch chuyển đổi dữ liệu ở cấp sản phẩm

### 3.1. Phân biệt chuyển đổi, nhập dữ liệu và sao lưu

**Chuyển đổi dữ liệu** là đưa dữ liệu từ cấu trúc hoặc cách hiểu hiện tại sang cấu trúc hoặc cách hiểu mới, có quy tắc bảo toàn rõ ràng. **Nhập dữ liệu** thường là đưa thêm dữ liệu vào một hệ thống. **Sao lưu** tạo một bản có thể dùng cho phục hồi theo thiết kế đã xác định. Ba hoạt động có thể hỗ trợ nhau nhưng không thay thế cho nhau.

Có bản sao lưu không đồng nghĩa đã chứng minh phục hồi được. Có số lượng bản ghi khớp không đồng nghĩa ý nghĩa, quan hệ và quyền truy cập đều đúng. Kế hoạch sản phẩm cần yêu cầu bằng chứng cho các tính chất quan trọng, còn cách tạo và vận hành bằng chứng do nhóm kỹ thuật thiết kế.

### 3.2. Chốt nguồn dữ liệu chuẩn và phạm vi

Trước khi thiết kế ánh xạ, cần trả lời:

- Hệ thống nào là nguồn dữ liệu chuẩn trước, trong và sau thời điểm chuyển đổi?
- Bao gồm dữ liệu đang hoạt động, đã lưu trữ, đã xóa mềm, bình luận và tệp đính kèm đến mức nào?
- Các bản ghi không hợp lệ sẽ bị chặn, được sửa hay được đưa vào danh sách ngoại lệ?
- Những trường nào bắt buộc giữ nguyên, trường nào được biến đổi, trường nào sẽ không còn được hỗ trợ?
- Dữ liệu phát sinh trong lúc chuyển đổi được xử lý bằng cách nào?
- Ai có thẩm quyền chấp nhận một ngoại lệ hoặc thay đổi phạm vi?

Cần phân biệt “không thuộc phạm vi” với “chưa xử lý được”. Nếu lịch sử trước một mốc thời gian được loại khỏi phạm vi theo quyết định đã duyệt, phải có cách để người dùng hiểu và truy cập theo cam kết còn hiệu lực. Không đổi tên một lỗi chưa xử lý thành ngoài phạm vi để đạt tỷ lệ hoàn tất.

### 3.3. Lập bảng ánh xạ theo cả cấu trúc lẫn ý nghĩa

Ví dụ giả định cho sản phẩm quản lý công việc:

| Dữ liệu nguồn | Dữ liệu đích | Quy tắc chuyển đổi | Điều cần kiểm tra |
|---|---|---|---|
| Mã công việc | Mã công việc | Giữ nguyên định danh ổn định | Không trùng; liên kết tới đúng bản ghi |
| `Open` | Chưa bắt đầu | Ánh xạ một-một theo quy tắc đã duyệt | Không tự đưa sang trạng thái Đang chờ |
| `Doing` | Đang thực hiện | Giữ ý nghĩa đang xử lý | Phân bố trước và sau khớp theo quy tắc |
| `Done` | Hoàn tất | Giữ trạng thái và thời điểm hoàn tất nếu có | Không làm sai báo cáo hoàn thành |
| Người phụ trách | Người phụ trách | Nối theo định danh người dùng đã xác minh | Không ghép gần đúng chỉ dựa trên tên hiển thị |
| Thời điểm tạo | Thời điểm tạo | Bảo toàn cùng thời điểm thực tế | Hiển thị đúng múi giờ, không đổi ngày ngoài ý muốn |
| Quyền xem trên bảng | Quyền xem trên dự án | Giữ phạm vi tài nguyên tương đương | Không nâng thành quyền quản trị toàn tài khoản |
| Tệp đính kèm | Tệp đính kèm | Bảo toàn liên kết và phạm vi truy cập | Mở được khi có quyền; bị từ chối khi không có quyền |

Với giá trị rỗng, cần ghi rõ ý nghĩa. “Chưa được gán người phụ trách” khác “không tìm thấy người phụ trách vì lỗi ánh xạ”. Gán mặc định tất cả cho quản trị viên có thể làm sai trách nhiệm công việc và phát sinh thông báo không mong muốn.

Với dữ liệu bị mất một phần ý nghĩa khi chuyển sang mô hình mới, phải đưa ra quyết định sản phẩm: giữ trường cũ ở chế độ chỉ đọc, bổ sung hỗ trợ, xin người dùng xác nhận hoặc điều chỉnh kế hoạch. Không âm thầm ép dữ liệu vào một trường gần giống rồi coi là bảo toàn.

### 3.4. Chọn chiến lược dựa trên rủi ro thực tế

| Chiến lược | Phù hợp khi | Đánh đổi chính |
|---|---|---|
| Chuyển toàn bộ tại một thời điểm | Phạm vi đủ nhỏ, có thể chấp nhận gián đoạn và đã diễn tập | Thời gian chuyển ngắn nhưng phạm vi sự cố lớn |
| Chuyển theo nhóm tài khoản | Có thể tách dữ liệu, quyền và trải nghiệm theo nhóm | Giảm phạm vi ảnh hưởng nhưng phải hỗ trợ nhiều trạng thái sản phẩm |
| Vận hành cũ và mới trong giai đoạn chuyển tiếp | Cần thời gian kiểm chứng, người dùng có nhiều phụ thuộc | Tăng độ phức tạp đối soát và xử lý thay đổi phát sinh |
| Người dùng chủ động chuyển trong một khoảng thời gian | Người dùng cần tự chuẩn bị, có thể trì hoãn trong giới hạn | Cần theo dõi người chưa chuyển và có thời hạn kết thúc rõ |

“Vận hành song song” không có nghĩa mặc nhiên cho phép ghi độc lập ở cả hai nơi. Nếu cùng một công việc có thể được sửa trong hai hệ thống, phải có quy tắc nguồn chuẩn, xử lý xung đột và đồng bộ. Nếu chưa có quy tắc đáng tin cậy, có thể cần giới hạn ghi ở một nơi hoặc chọn khoảng chỉ đọc đã thông báo trước.

Với triển khai theo nhóm, đợt thử nghiệm nên đủ đại diện về loại dữ liệu và tác vụ. Chỉ chọn tài khoản sạch, nhỏ và có nhân viên nội bộ hỗ trợ sẽ tạo cảm giác an toàn giả. Tuy nhiên, đưa ngay tài khoản có rủi ro cao nhất vào đợt đầu cũng không phải mặc định hợp lý. Cần chọn một nhóm có thể khoanh vùng tác động nhưng vẫn kiểm chứng được các giả định quan trọng.

### 3.5. Thiết kế đối soát nhiều lớp

Bộ kiểm tra nên bao gồm:

1. **Số lượng:** tổng bản ghi nguồn trong phạm vi, chuyển thành công, ngoại lệ và bị loại theo quyết định đã duyệt.
2. **Định danh và quan hệ:** công việc thuộc đúng dự án, bình luận thuộc đúng công việc, người phụ trách nối đúng tài khoản.
3. **Nội dung và ý nghĩa:** trạng thái, thời điểm, đơn vị, ký tự có dấu, trường rỗng và tệp không bị diễn giải sai.
4. **Quyền:** người được phép truy cập vẫn truy cập được; người không có quyền không truy cập được bằng giao diện, liên kết cũ hay đường dẫn mới.
5. **Tác vụ đầu cuối:** tìm kiếm, sửa, xuất báo cáo, mở liên kết và các tích hợp trong phạm vi hoạt động như đã cam kết.
6. **Sai lệch sau chuyển đổi:** dữ liệu tạo hoặc sửa gần thời điểm cắt chuyển không bị bỏ sót hoặc ghi đè bằng bản cũ.

Có thể dùng kiểm tra tự động trên toàn bộ dữ liệu cho các bất biến đã xác định và kiểm tra thủ công có chủ đích cho trải nghiệm, trường hợp biên. Mẫu kiểm tra thủ công không chứng minh toàn bộ dữ liệu không có lỗi. Với quyền truy cập và tính cô lập giữa tài khoản, cần yêu cầu nhóm kỹ thuật thiết kế kiểm tra phù hợp với mức hậu quả, không chỉ mở vài màn hình rồi đánh dấu đạt.

### 3.6. Chuẩn bị phục hồi trước khi chuyển

Kế hoạch cần phân biệt:

- **Dừng mở rộng:** không chuyển thêm tài khoản nhưng tài khoản đã chuyển vẫn dùng bản mới.
- **Khôi phục tuyến truy cập:** đưa người dùng về trải nghiệm cũ nếu dữ liệu và quyền còn tương thích.
- **Phục hồi dữ liệu:** đưa dữ liệu về một trạng thái đã biết, có thể ảnh hưởng những thay đổi phát sinh sau đó.
- **Sửa tiến về phía trước:** giữ hệ thống mới, xử lý sai lệch và đối soát lại.

Bật lại giao diện cũ không tự phục hồi dữ liệu đã biến đổi. Khôi phục một bản sao cũ cũng có thể làm mất các cập nhật hợp lệ mới hơn. Do đó, phải ghi rõ đến lúc nào có thể quay lại, dữ liệu ghi mới được giữ thế nào, ai quyết định và cách thông báo tác động.

Thống nhất với nhóm vận hành hai giới hạn bằng ngôn ngữ kinh doanh: có thể gián đoạn tối đa bao lâu, và có thể chấp nhận mất bao nhiêu dữ liệu mới phát sinh khi phục hồi. Nếu câu trả lời là “không chấp nhận mất cập nhật”, phương án phục hồi phải chứng minh đáp ứng điều đó. Không để đội hỗ trợ tự hứa “không mất gì” khi phương án kỹ thuật chưa được xác nhận.

## 4. Tích hợp ba luồng vào một kế hoạch chuyển tiếp

### 4.1. Một nguồn kế hoạch, nhiều đầu ra theo đối tượng

Nên duy trì một bản ghi quyết định chung gồm phạm vi, nhóm tài khoản, ngày giờ kèm múi giờ, phiên bản hướng dẫn, điều kiện dừng và người chịu trách nhiệm. Email, thông báo trong sản phẩm, tài liệu và kịch bản hỗ trợ đều lấy thông tin đã duyệt từ bản này.

Một bảng kế hoạch tối thiểu có thể dùng cấu trúc:

| Mốc | Dữ liệu và hệ thống | Hướng dẫn | Thông báo và hỗ trợ | Bằng chứng để qua mốc |
|---|---|---|---|---|
| Chuẩn bị | Chốt phạm vi, ánh xạ và nguồn chuẩn | Liệt kê tác vụ thay đổi | Xác định đối tượng, kênh, chủ thông điệp | Các nhóm xác nhận phạm vi và rủi ro |
| Diễn tập | Chạy trên dữ liệu phù hợp, đối soát, thử phục hồi | Cho người đại diện thử hướng dẫn | Đội hỗ trợ diễn tập tình huống | Lỗi chặn được xử lý; phương án phục hồi khả thi |
| Trước từng đợt | Xác nhận nhóm tài khoản và điều kiện sẵn sàng | Xuất bản bản hướng dẫn đúng phiên bản | Gửi lịch, tác động và hành động cần làm | Có bằng chứng sẵn sàng, không chỉ “đã gửi” |
| Cắt chuyển | Hạn chế ghi nếu cần, chuyển và kiểm tra | Hiện hướng dẫn ngắn theo ngữ cảnh | Báo trạng thái thực tế, trực hỗ trợ | Đạt tiêu chí dữ liệu, quyền và tác vụ |
| Theo dõi | Kiểm tra sai lệch và lỗi sau chuyển | Bổ sung chỗ người dùng vướng | Báo hoàn tất hoặc trì hoãn, theo dõi yêu cầu | Đạt điều kiện mở rộng sang đợt kế tiếp |
| Kết thúc | Ngừng hệ thống cũ theo điều kiện đã chốt | Gỡ nội dung lỗi thời, giữ tài liệu cần thiết | Nhắc thời hạn cuối nếu còn hành động | Không còn phụ thuộc chưa giải quyết |

### 4.2. Gán trách nhiệm cho quyết định, không chỉ cho công việc

Một đầu việc không có chủ quyết định thường bị treo ở thời điểm cần phản ứng nhanh. Với mỗi mốc quan trọng, cần xác định người thực hiện, người xác nhận bằng chứng, người có quyền cho tiếp tục hoặc dừng và người thay thế khi vắng mặt.

Ví dụ phân công:

- Product Manager xác nhận phạm vi người dùng, giá trị cần bảo toàn, tác vụ quan trọng và đánh đổi được chấp nhận.
- Trưởng kỹ thuật xác nhận ánh xạ khả thi, kết quả kiểm tra và giới hạn phục hồi.
- Người phụ trách vận hành xác nhận giám sát, lịch trực và năng lực xử lý sự cố.
- Thiết kế hoặc người viết nội dung xác nhận hướng dẫn hiểu được, đúng giao diện và có thể tiếp cận.
- Chăm sóc khách hàng xác nhận kịch bản hỗ trợ, luồng chuyển cấp và khả năng phục vụ từng nhóm.
- Người phụ trách bảo mật, dữ liệu hoặc tuân thủ tham gia khi phạm vi quyền, dữ liệu nhạy cảm hoặc cam kết với khách hàng yêu cầu.

Không mặc định Product Manager được quyền bỏ qua một lỗi truy cập nghiêm trọng để giữ ngày ra mắt. Các loại rủi ro không được chấp nhận và quyền yêu cầu dừng phải được thỏa thuận trước.

### 4.3. Điều kiện cho tiếp tục và điều kiện dừng

Trước mỗi đợt, viết điều kiện dưới dạng kiểm chứng được. Ví dụ:

- Không còn ngoại lệ chưa giải quyết ở các bản ghi bắt buộc của đợt này.
- Không có sai lệch quyền nghiêm trọng đã biết; các kiểm tra quyền theo kế hoạch đều đạt.
- Tác vụ cốt lõi đạt ngưỡng đã thống nhất trong môi trường và phạm vi kiểm thử được ghi rõ.
- Hướng dẫn phù hợp phiên bản đang mở cho nhóm tài khoản đó.
- Người trực và người quyết định đang có mặt, kênh xử lý sự cố hoạt động.
- Phương án phục hồi đã được diễn tập và vẫn còn áp dụng được ở thời điểm cắt chuyển.

Điều kiện dừng có thể là phát hiện truy cập chéo tài khoản, dữ liệu bắt buộc không đối soát được, lỗi tác vụ cốt lõi vượt ngưỡng hoặc không còn đủ khả năng hỗ trợ. Ngưỡng cụ thể phụ thuộc sản phẩm và cần chốt trước khi xem kết quả. Không nâng ngưỡng ngay trong đợt chỉ vì đã gần hết cửa sổ triển khai.

Sơ đồ dưới đây mô tả quan hệ giữa ba luồng chuẩn bị và ba cửa quyết định. Nhánh chưa đạt quay về xử lý nguyên nhân, không tự chạy tiếp vì đã đến ngày dự kiến.

```mermaid
flowchart TD
    A["Chốt trạng thái đích và phạm vi từng đợt"] --> B["Ánh xạ, đối soát và diễn tập phục hồi"]
    A --> C["Viết và thử hướng dẫn theo tác vụ"]
    A --> D["Duyệt nhóm nhận, lịch và nhánh thông báo"]
    B --> E{"Đủ bằng chứng sẵn sàng?"}
    C --> E
    D --> E
    E -->|Chưa| F["Hoãn đợt, sửa nguyên nhân và cập nhật lịch"]
    F --> A
    E -->|Đủ| G["Thông báo tác động và thực hiện chuyển đợt"]
    G --> H["Đối soát dữ liệu, quyền và tác vụ trước mở ghi"]
    H --> I{"Đạt tiêu chí mở ghi?"}
    I -->|Không| J["Giữ hạn chế, quyết định phục hồi hoặc sửa tiếp"]
    J --> H
    I -->|Có| K["Mở ghi, hướng dẫn và theo dõi sau chuyển"]
    K --> L{"Đủ điều kiện mở rộng hoặc kết thúc?"}
    L -->|Chưa| M["Dừng mở rộng và xử lý sai lệch"]
    M --> K
    L -->|Đủ| N["Phê duyệt đợt kế hoặc đóng chuyển tiếp theo cam kết"]
```

Nếu nhánh phục hồi được chọn, phải xác nhận lại nguồn dữ liệu chuẩn và khả năng bảo toàn cập nhật trước khi quay về bước đối soát. Sơ đồ không cho phép mở ghi khi còn chờ xác nhận phục hồi.

## 5. Thiết kế hướng dẫn giúp người dùng tiếp tục công việc

### 5.1. Bắt đầu từ tác vụ, không từ danh sách tính năng

Người đang muốn cập nhật hạn hoàn thành thường không cần xem toàn bộ chuyến tham quan giao diện. Họ cần biết nơi thao tác mới, điều gì giữ nguyên và cách xử lý khi không tìm thấy công việc cũ.

Một hướng dẫn chuyển đổi hiệu quả có thể đi theo cấu trúc:

1. **Bạn đang làm gì?** Ví dụ: cập nhật tiến độ một công việc đã có.
2. **Trước đây thao tác ở đâu?** Giúp người dùng nhận ra tình huống quen thuộc.
3. **Bây giờ thao tác thế nào?** Chỉ các bước cần thiết, dùng đúng nhãn thực tế.
4. **Kết quả đúng trông như thế nào?** Nêu dấu hiệu xác nhận, không chỉ dừng ở bước bấm nút.
5. **Nếu không làm được thì sao?** Nêu cách tìm trợ giúp, dữ kiện cần cung cấp và giới hạn quyền.

Ví dụ hướng dẫn ngắn trong tình huống giả định:

> Để cập nhật tiến độ, mở Dự án → chọn công việc → chọn Trạng thái. Công việc `Doing` trước đây xuất hiện ở trạng thái Đang thực hiện. Sau khi lưu, kiểm tra nhãn trạng thái trên công việc. Nếu không thấy quyền chỉnh sửa, đừng tạo bản sao thay thế; gửi mã công việc cho quản trị viên hoặc đội hỗ trợ qua kênh đã công bố.

Tên nút và đường dẫn trong ví dụ chỉ có giá trị cho tình huống học tập. Trong dự án thực tế, người viết phải xác minh trên bản đang triển khai cho đúng nhóm tài khoản, tránh hướng dẫn theo một thiết kế chưa được phát hành.

### 5.2. Chọn định dạng theo độ khó và thời điểm cần biết

| Nhu cầu | Định dạng phù hợp | Điều cần tránh |
|---|---|---|
| Nhận ra một thay đổi nhỏ tại chỗ | Chú thích ngắn, nhãn mới kèm ngữ cảnh cũ khi cần | Hộp thoại dài chặn tác vụ không liên quan |
| Hoàn thành tác vụ nhiều bước | Bài hướng dẫn có ví dụ và dấu hiệu thành công | Chỉ đưa ảnh chụp mà thiếu nội dung bằng chữ |
| Quản trị viên chuẩn bị cho cả nhóm | Danh sách kiểm tra, tài liệu đối chiếu, phiên hướng dẫn | Dùng cùng một thông điệp ngắn như thành viên thông thường |
| Xử lý lỗi hoặc thiếu dữ liệu | Hướng dẫn chẩn đoán an toàn và đường chuyển cấp | Yêu cầu gửi tệp dữ liệu nhạy cảm qua kênh không phù hợp |
| Học quy trình hoàn toàn mới | Môi trường thực hành hoặc video ngắn kèm bản chữ | Ép xem video rồi coi như đã hiểu |

Hướng dẫn phải dùng được khi người dùng không bật âm thanh, dùng thiết bị khác hoặc cần công nghệ hỗ trợ. Cần có văn bản thay cho thông tin chỉ xuất hiện trong hình hoặc video; không dùng màu sắc làm dấu hiệu duy nhất. Bản dịch cần giữ nguyên ý nghĩa hành động, thời hạn và mức ảnh hưởng, không chỉ dịch tên tính năng.

### 5.3. Kiểm tra bằng việc người dùng làm được

Trước khi mở rộng triển khai, cho một nhóm đại diện thực hiện tác vụ mà không có người hướng dẫn đứng cạnh giải thích. Quan sát:

- Họ có tìm đúng tài liệu hoặc hướng dẫn tại chỗ không?
- Họ có hiểu bước nào bắt buộc, bước nào tùy chọn không?
- Họ hoàn thành được tác vụ không, mất bao lâu và sai ở đâu?
- Họ có hiểu thông báo lỗi và tìm được hỗ trợ không?

Số lượt xem tài liệu là tín hiệu tiếp cận, chưa phải bằng chứng làm được. Nếu người dùng vẫn làm sai ở cùng một bước, cân nhắc sửa giao diện hoặc quy trình, không mặc định viết thêm một trang dài hơn.

## 6. Lập kế hoạch thông báo thay đổi

### 6.1. Mỗi thông điệp cần trả lời sáu câu hỏi

1. **Điều gì thay đổi?** Nêu tên quen thuộc và kết quả mới.
2. **Vì sao cần thay đổi?** Dùng lợi ích hoặc vấn đề liên quan đến người nhận.
3. **Ai bị ảnh hưởng?** Nêu đúng tài khoản, vai trò hoặc tác vụ trong phạm vi.
4. **Khi nào xảy ra?** Có ngày giờ, múi giờ và khoảng ảnh hưởng dự kiến khi cần.
5. **Người nhận phải làm gì?** Nêu hành động, thời hạn và điều xảy ra nếu không làm.
6. **Cần giúp đỡ ở đâu?** Có hướng dẫn đúng phiên bản, kênh hỗ trợ và nơi xem trạng thái.

Phân biệt rõ thay đổi bắt buộc với lời mời thử tính năng. Không gọi một lần ngừng hỗ trợ là “nâng cấp tùy chọn” nếu người dùng thực tế không thể tiếp tục dùng cách cũ sau thời hạn.

### 6.2. Gắn thông điệp với nhóm và mốc

| Nhóm | Thông tin quan trọng | Thời điểm điển hình cần cân nhắc | Kênh có thể dùng |
|---|---|---|---|
| Quản trị viên | Phạm vi tài khoản, quyền, chuẩn bị cho nhóm, lịch chuyển | Đủ sớm để rà soát phụ thuộc và điều phối | Thông báo quản trị, email vận hành, phiên hướng dẫn |
| Thành viên đang hoạt động | Tác vụ nào đổi, có gián đoạn không, hướng dẫn ngắn | Trước tác động và khi dùng tác vụ mới | Trong sản phẩm, email phù hợp phạm vi |
| Chủ tích hợp | Dữ liệu hoặc hành vi đầu ra đổi, yêu cầu tương thích, hạn cuối | Theo thời gian cần để họ kiểm thử và triển khai | Kênh kỹ thuật đã xác minh, tài liệu thay đổi |
| Người ít đăng nhập nhưng còn dữ liệu | Quyền truy cập, hạn cần hành động nếu có | Trước hạn đủ để họ phản hồi | Kênh liên hệ vận hành đang có cơ sở sử dụng |
| Đội hỗ trợ và kinh doanh | Điều đã xác nhận, điều chưa hỗ trợ, đường chuyển cấp | Trước khi khách hàng nhận thông báo | Kho kiến thức nội bộ, diễn tập và bàn giao |

Không có khoảng báo trước duy nhất phù hợp mọi thay đổi. Khoảng thời gian cần dựa trên hậu quả, cam kết hiện hành và khối lượng chuẩn bị của người nhận. Người dùng cần sửa tích hợp sẽ cần kế hoạch khác với người chỉ cần nhận ra vị trí nút mới.

### 6.3. Mẫu thông báo trước chuyển đổi

Mẫu dưới đây là bản nháp học tập, không phải thông báo đã được xác nhận hay đã gửi. Phải điền và kiểm tra toàn bộ phần trong ngoặc trước khi sử dụng.

> **Tiêu đề: [Tên tài khoản] chuyển từ Bảng công việc sang Dự án vào [ngày, giờ, múi giờ]**
>
> Chào bạn,
>
> Trong khoảng [bắt đầu] đến [kết thúc dự kiến, kèm múi giờ], chúng tôi dự kiến chuyển [phạm vi cụ thể] sang Dự án. Trong thời gian này, [tác vụ bị hạn chế] sẽ tạm dừng; [tác vụ đã được xác nhận vẫn dùng được] vẫn hoạt động.
>
> Sau khi chuyển, bạn sẽ thực hiện [tác vụ thay đổi chính] theo [liên kết hướng dẫn đã xác minh]. [Dữ liệu hoặc quyền quan trọng đã có bằng chứng bảo toàn] được giữ theo phạm vi nêu trong hướng dẫn.
>
> Trước [thời hạn], [vai trò cần hành động] cần [hành động cụ thể]. Nếu bạn [điều kiện không cần hành động], bạn không cần thực hiện bước chuẩn bị này.
>
> Nếu lịch thay đổi hoặc có sự cố, chúng tôi sẽ cập nhật tại [nơi xem trạng thái]. Cần hỗ trợ, vui lòng dùng [kênh và giờ phục vụ đã xác nhận].

Không ghi “mọi dữ liệu an toàn tuyệt đối”, “không có bất kỳ gián đoạn nào” hay “chỉ mất một phút” nếu chưa có căn cứ. Câu ngắn không nên đánh đổi bằng một cam kết không kiểm chứng được.

### 6.4. Chuẩn bị cả thông báo hoàn tất và trì hoãn

Thông báo hoàn tất cần chỉ rõ phần nào đã xong, ai đã được chuyển, người nhận nên kiểm tra gì và cách báo vấn đề. Nếu còn một nhóm chưa chuyển, phải nêu rõ thay vì công bố “đã hoàn tất cho tất cả”.

Thông báo trì hoãn cần nói trạng thái hiện tại, tác vụ nào vẫn sử dụng được, tác vụ nào bị ảnh hưởng và khi nào có lần cập nhật tiếp theo. Nếu chưa có thời điểm khôi phục đáng tin cậy, công bố thời điểm cập nhật tiếp theo thay vì bịa thời điểm hoàn tất.

Khi có sự cố, ưu tiên hướng dẫn giúp người dùng tránh làm vấn đề nặng hơn, chẳng hạn không tạo dữ liệu trùng trong lúc đang đối soát. Chỉ đưa hướng dẫn đó khi nhóm xử lý xác nhận phù hợp. Không để thông điệp marketing tiếp tục khuyến khích sử dụng một luồng đang bị tạm dừng.

### 6.5. Quản lý việc gửi và tiếp nhận

Mỗi thông điệp cần có chủ nội dung, người duyệt, nhóm nhận, thời điểm kích hoạt và điều kiện hủy hoặc thay thế. Đợt chuyển bị hoãn thì thông báo nhắc theo lịch cũ phải được dừng hoặc sửa, không để tự gửi do quên cập nhật hệ thống.

Cần tách việc chọn kênh vận hành khỏi mục tiêu quảng bá, tôn trọng các lựa chọn liên lạc và yêu cầu áp dụng cho từng kênh. Một thông báo thay đổi không tự tạo quyền thu thập thêm dữ liệu hay chia sẻ dữ liệu sang bên thứ ba. Khi nội dung chạm tới điều khoản, giá hoặc quyền riêng tư, cần đưa đúng chủ trách nhiệm vào quy trình duyệt thay vì coi thông báo là đủ để thay đổi mọi cam kết.

## 7. Sản phẩm mẫu: kế hoạch chuyển từ Bảng công việc sang Dự án

### 7.1. Dữ kiện giả định

NhómViệc là một sản phẩm quản lý công việc giả định. Đội sản phẩm chuẩn bị thay thế Bảng công việc bằng Dự án để thống nhất trải nghiệm phân quyền và theo dõi tiến độ.

Phạm vi học tập được chốt như sau:

- Có **120 không gian làm việc**, với **960 người dùng hoạt động trong 28 ngày gần nhất**. Mỗi người trong số này chỉ được tính ở một không gian trong tình huống để đơn giản hóa số liệu.
- Có **24.000 công việc thuộc phạm vi phải chuyển**. Các nhóm triển khai không chồng lấn.
- Trạng thái `Open`, `Doing`, `Done` được ánh xạ lần lượt sang Chưa bắt đầu, Đang thực hiện, Hoàn tất. Đang chờ là trạng thái mới, không tự gán cho dữ liệu cũ.
- Cần giữ mã công việc, người phụ trách, lịch sử trong phạm vi, tệp đính kèm và phạm vi quyền tương đương.
- Mỗi đợt có một khoảng dự kiến chỉ đọc từ **20:00 đến 20:30, UTC+07:00**. Đây là lựa chọn cho tình huống, chưa phải thời lượng chuẩn cho sản phẩm khác.
- Sau khi một không gian chuyển thành công, bản cũ của không gian đó được giữ chỉ đọc trong 14 ngày. Người dùng chỉ xem được dữ liệu theo quyền vốn có; việc giữ bản cũ không làm tăng quyền truy cập.
- Dữ liệu được giữ và xử lý sau thời gian chuyển tiếp theo chính sách đã duyệt. Hết 14 ngày truy cập bản cũ không đồng nghĩa được tự động xóa mọi bản sao dữ liệu.

Phân đợt dự kiến:

| Đợt | Số không gian | Người dùng hoạt động | Công việc | Mốc dự kiến |
|---|---:|---:|---:|---|
| Thử nghiệm | 10 | 80 | 2.000 | D0 |
| Đợt 1 | 40 | 320 | 8.000 | D+2 |
| Đợt 2 | 70 | 560 | 14.000 | D+5 |
| Tổng | 120 | 960 | 24.000 | Chỉ mở đợt sau khi đợt trước đủ điều kiện |

D0, D+2 và D+5 là mốc tương đối trong bản kế hoạch. Trước khi gửi thông báo thật, cần chuyển thành ngày cụ thể cho từng nhóm. Nếu đợt thử nghiệm bị hoãn, không mặc định hai đợt còn lại vẫn giữ nguyên lịch.

### 7.2. Kết quả diễn tập và quyết định

Trong lần diễn tập toàn phạm vi, hệ thống chuyển thành công 23.640 công việc. Có 360 công việc chưa xác định được dự án đích do thiếu ánh xạ từ bảng cũ. Các bản ghi này được giữ nguyên ở nguồn và ghi vào danh sách ngoại lệ, không bị bỏ qua.

Tỷ lệ chuyển thành công trong lần diễn tập là:

```text
23.640 / 24.000 × 100% = 98,5%

Đối soát phạm vi:
24.000 = 23.640 đã chuyển thành công + 360 ngoại lệ chưa xử lý
```

Tổng số đã được giải trình, nhưng điều đó chưa có nghĩa 360 công việc đã xuất hiện đúng ở sản phẩm mới. Tiêu chí đã chốt là không còn ngoại lệ chưa giải quyết đối với công việc bắt buộc của đợt sẽ mở cho người dùng. Vì vậy, không thể lấy 98,5% làm lý do để tự động bỏ qua số còn lại.

Quyết định hợp lý là xác định ngoại lệ thuộc không gian nào, sửa quy tắc hoặc dữ liệu ánh xạ theo thẩm quyền và diễn tập lại phần ảnh hưởng. Nếu một đợt không chứa ngoại lệ và thực sự độc lập về dữ liệu, quyền và vận hành, đội có thể xem xét cho riêng đợt đó tiếp tục theo tiêu chí đã duyệt. Không được suy ra tính độc lập chỉ vì hai nhóm có tên khác nhau trong bảng kế hoạch.

### 7.3. Một phiếu điều hành cho đợt thử nghiệm

| Mục | Nội dung cần có trong phiếu |
|---|---|
| Đối tượng | Danh sách 10 không gian đã xác minh và người liên hệ có thẩm quyền |
| Phạm vi | 2.000 công việc cùng các quan hệ và tệp đã chốt; số liệu nguồn tại thời điểm đối soát |
| Trước 20:00 | Xác nhận chuẩn bị dữ liệu, phương án phục hồi, thông báo đúng nhóm và người trực |
| Trong cửa sổ chuyển | Hạn chế ghi theo kế hoạch; theo dõi bước chuyển; đối soát dữ liệu, quyền và tác vụ |
| Trước khi mở ghi | Người có thẩm quyền xem bằng chứng; quyết định mở, kéo dài hạn chế hoặc phục hồi |
| Sau khi mở | Theo dõi sử dụng, yêu cầu hỗ trợ, sai lệch và cập nhật phát sinh |
| Nếu quá 20:30 | Cập nhật trạng thái thực tế và mốc cập nhật tiếp theo; không tuyên bố hoàn tất theo lịch cũ |
| Trước đợt 1 | Tổng hợp kết quả thử nghiệm; xác nhận lỗi chặn đã hết và năng lực hỗ trợ còn đủ |

Phiếu điều hành không cần chứa mọi lệnh kỹ thuật. Nó cần liên kết đến quy trình đã được kỹ thuật kiểm chứng, có người phụ trách từng bước và đủ thông tin để quyết định không gây hiểu nhầm. Một dòng “kỹ thuật xử lý nếu lỗi” chưa phải phương án điều hành.

### 7.4. Gắn hướng dẫn và thông báo với cùng một thay đổi

Với người quản trị, nội dung quan trọng là xác nhận nhóm đã được chuyển, kiểm tra đúng quyền và biết cách chuyển cấp khi phát hiện bất thường. Với thành viên, nội dung quan trọng là tìm công việc cũ và cập nhật trạng thái. Với đội hỗ trợ, cần biết phân biệt mất quyền thực sự, chưa tới đợt chuyển và người dùng đang mở tài liệu sai phiên bản.

Cả ba nhóm không nên nhận nguyên một bộ hướng dẫn giống nhau. Tuy vậy, các con số và cam kết cốt lõi phải nhất quán: cửa sổ chỉ đọc, thời điểm mở bản mới, phạm vi bảo toàn và thời gian truy cập bản cũ. Mọi thay đổi đối với các thông tin này phải được cập nhật ở một nguồn kế hoạch rồi lan sang các kênh liên quan.

### 7.5. Đầu ra hoàn chỉnh: bộ quy tắc nghiệm thu và điều hành

Bộ quy tắc dưới đây là sản phẩm bàn giao của PM cho tình huống NhómViệc, dùng cùng bảng ánh xạ và phiếu điều hành ở trên. Đây là thiết kế học tập, không phải tuyên bố rằng các kiểm thử hay lần gửi thông báo đã diễn ra. Mọi tiêu chí đều áp dụng cho đúng không gian trong đợt được xét.

| Mã | Điều kiện có sẵn và sự kiện kiểm tra | Kết quả bắt buộc | Người cung cấp bằng chứng / người quyết định |
|---|---|---|---|
| AC1 | **Given** một đợt có danh sách không gian và tổng công việc nguồn đã chốt; **When** diễn tập kết thúc | **Then** mọi công việc bắt buộc được giải trình theo định danh; chỉ khi không còn ngoại lệ chưa xử lý trong đợt mới đủ điều kiện đi tiếp | Kỹ thuật lập báo cáo theo không gian; PM xác nhận phạm vi và trưởng kỹ thuật xác nhận kết quả |
| AC2 | **Given** dữ liệu có `Open`, `Doing`, `Done`; **When** đối chiếu nguồn và đích | **Then** trạng thái lần lượt là Chưa bắt đầu, Đang thực hiện, Hoàn tất; không bản ghi cũ nào tự thành Đang chờ; người phụ trách, quan hệ, lịch sử và tệp trong phạm vi phải khớp | Kỹ thuật và kiểm thử cung cấp đối soát; trưởng kỹ thuật xác nhận |
| AC3 | **Given** thành viên chỉ có quyền xem và một người ngoài không gian; **When** thử giao diện cùng liên kết cũ và mới | **Then** thành viên không sửa được và người ngoài không đọc được; bất kỳ truy cập trái quyền nào cũng chặn mở ghi và mở rộng | Kiểm thử và bảo mật xác nhận; người trực có quyền yêu cầu dừng ngay |
| AC4 | **Given** sắp đến cửa sổ 20:00–20:30 UTC+07:00; **When** rà soát sẵn sàng trước đợt | **Then** phải có lịch ngày cụ thể được duyệt, thông báo đúng nhóm, hướng dẫn đúng bản, người trực và bằng chứng phục hồi; thiếu một điều kiện thì hoãn, hủy nhắc lịch cũ | Nội dung, hỗ trợ, vận hành cung cấp bằng chứng; PM cùng trưởng kỹ thuật quyết định mở đợt |
| AC5 | **Given** chuyển xong, người dùng vẫn bị hạn chế ghi và tài khoản kiểm thử đúng quyền được phép ghi có kiểm soát để nghiệm thu; **When** xét mở ghi | **Then** kiểm tra dữ liệu, quyền và tác vụ cốt lõi phải đạt; người đại diện dùng tài khoản kiểm thử tìm được công việc, đổi trạng thái và thấy kết quả được lưu bằng hướng dẫn mục 5.1 | Kiểm thử ghi kết quả tác vụ; trưởng kỹ thuật và PM ký quyết định mở ghi |
| AC6 | **Given** đến 20:30 mà AC5 chưa đạt; **When** xử lý quá cửa sổ | **Then** không tự mở ghi; thông báo trạng thái thật và mốc cập nhật tiếp theo, giữ hạn chế nếu còn an toàn hoặc phục hồi theo phương án đã xác nhận; bảo toàn cập nhật hợp lệ là điều kiện bắt buộc | Vận hành chỉ huy xử lý với trưởng kỹ thuật; hỗ trợ phát nội dung đã duyệt |
| AC7 | **Given** đợt đã mở ghi; **When** theo dõi 48 giờ và xét đợt kế tiếp | **Then** xem chỉ số có mẫu số rõ ràng, nguyên nhân hỗ trợ và mọi lỗi chặn; thiếu bằng chứng an toàn thì chưa mở rộng, không suy từ 87,5% rằng cả đợt đã sẵn sàng | Phân tích và hỗ trợ tổng hợp; PM cùng trưởng kỹ thuật quyết định tiếp tục |
| AC8 | **Given** một không gian đã chuyển đủ 14 ngày; **When** xét đóng truy cập bản cũ | **Then** chỉ đóng sau khi nghiệm thu, xử lý phụ thuộc và đáp ứng cam kết thông báo; việc lưu giữ hoặc xóa bản sao phải theo quyết định chính sách riêng | Vận hành xác nhận phụ thuộc; PM và chủ dữ liệu phê duyệt kết thúc |

**Áp dụng đầu-cuối:** PM chốt danh sách đợt, ánh xạ và trách nhiệm; ba luồng dữ liệu, hướng dẫn và thông báo chuẩn bị song song. Kết quả diễn tập 23.640/24.000 kích hoạt AC1: giữ 360 công việc trong sổ ngoại lệ, chưa cho mở toàn bộ 120 không gian. Sau khi sửa và diễn tập lại đạt, một đợt chỉ có thể qua AC4 để chuyển, qua AC2–AC3–AC5 để mở ghi, rồi qua AC7 để xét mở rộng và AC8 để kết thúc. Đây là đường đi có điều kiện, không khẳng định dữ kiện đầu bài đã đạt các mốc sau.

**Nhánh ngoại lệ:** Nếu 360 công việc đều nằm ngoài đợt thử nghiệm, vẫn chưa đủ căn cứ mở riêng 10 không gian. Phải chứng minh đợt này không phụ thuộc vào dữ liệu, quyền hay dịch vụ bị ảnh hưởng; sau đó kiểm tra đầy đủ 2.000 công việc và các tiêu chí khác. Nếu phát hiện sai quyền dù số lượng khớp 100%, AC3 chặn mở; không dùng quyết định ngoại lệ kinh doanh để hợp thức hóa truy cập trái quyền.

Bốn lựa chọn thiết kế đáng chú ý:

1. **Nghiệm thu theo không gian và định danh, không theo tỷ lệ toàn cục:** giúp khoanh vùng 360 ngoại lệ và ngăn một nhóm tốt che lỗi ở nhóm khác.
2. **Tách quyết định chuyển, mở ghi và mở rộng:** một thao tác chuyển đã chạy xong chưa đủ để khách hàng ghi mới; dữ liệu mới làm thay đổi khả năng phục hồi nên cần cửa kiểm soát riêng.
3. **Nối thông báo với trạng thái thực tế và phiên bản hướng dẫn:** AC4, AC6 ngăn email lịch cũ hoặc hướng dẫn bản mới gây hiểu nhầm cho nhóm chưa chuyển.
4. **Tách ngừng truy cập khỏi xóa dữ liệu:** AC8 tránh biến mốc 14 ngày của trải nghiệm thành một lệnh xóa không có thẩm quyền.

## 8. Đo thành công và quyết định kết thúc chuyển tiếp

### 8.1. Tách chỉ số hoàn thành khỏi chỉ số tiếp nhận

| Chỉ số | Cách định nghĩa hữu ích | Dễ hiểu sai khi |
|---|---|---|
| Tỷ lệ chuyển dữ liệu thành công | Bản ghi đạt toàn bộ kiểm tra bắt buộc / bản ghi trong phạm vi của đợt | Chỉ tính bản ghi đã thử chuyển, loại ngoại lệ khỏi mẫu số |
| Tỷ lệ tài khoản sẵn sàng | Tài khoản đạt các tiêu chí dữ liệu, quyền và tác vụ / tài khoản trong đợt | Một tài khoản có vài bản ghi đúng đã được coi là xong |
| Tỷ lệ hoàn thành tác vụ | Người hoàn thành tác vụ đích / người đã bắt đầu tác vụ đó trong nhóm đủ điều kiện | Dùng tổng người đã nhận email làm mẫu số |
| Nhu cầu hỗ trợ | Số người liên hệ hoặc số phiếu về chuyển đổi trên một cơ sở người dùng rõ ràng | Lẫn số phiếu với số người, hoặc tính trùng nhiều kênh |
| Mức tiếp cận thông báo | Số người nhận được hoặc tương tác với thông điệp theo dữ liệu kênh | Coi gửi thành công là đã đọc và hiểu |
| Sự cố sau chuyển | Số và mức nghiêm trọng theo thời gian theo dõi, kèm phạm vi bị ảnh hưởng | Chỉ báo tổng lỗi mà không xét hậu quả |

Mỗi chỉ số cần có đơn vị, nguồn, khoảng thời gian, bộ lọc và người theo dõi. Với triển khai theo đợt, nên so theo thời gian kể từ lúc từng đợt được mở, tránh so một nhóm đã dùng 7 ngày với nhóm mới dùng 2 giờ rồi kết luận về chất lượng.

### 8.2. Ví dụ tính chỉ số trong đợt thử nghiệm

Giả sử trong 48 giờ đầu sau khi mở cho 80 người dùng hoạt động của đợt thử nghiệm:

- Có 64 người bắt đầu tác vụ cập nhật tiến độ.
- Trong số đó, 56 người hoàn thành theo định nghĩa sự kiện đã chốt.
- Có 12 người liên hệ hỗ trợ về chuyển đổi, tạo tổng cộng 15 phiếu.

Khi đó:

```text
Tỷ lệ hoàn thành trong số người đã bắt đầu = 56 / 64 = 87,5%.
Tỷ lệ hoàn thành trên cơ sở 80 người hoạt động ban đầu = 56 / 80 = 70%.
Tỷ lệ người liên hệ hỗ trợ trên cơ sở ban đầu = 12 / 80 = 15%.
Số phiếu trên 100 người thuộc cơ sở ban đầu = 15 / 80 × 100 = 18,75 phiếu.
```

Hai tỷ lệ 87,5% và 70% trả lời hai câu hỏi khác nhau. Không gọi cả hai bằng cùng một tên. Mười lăm phiếu cũng không có nghĩa 15 người khác nhau gặp vấn đề. Cần xem nguyên nhân, mức nghiêm trọng và khả năng giải quyết trước khi quyết định mở rộng.

Nếu chỉ số tác vụ giảm, chưa thể kết luận ngay hướng dẫn kém. Có thể nguyên nhân là thay đổi quyền, lỗi sự kiện đo lường, tốc độ hệ thống hoặc người dùng chưa phát sinh nhu cầu. Cần đối chiếu với dữ liệu vận hành và quan sát người dùng, không chỉ nhìn một biểu đồ.

### 8.3. Điều kiện kết thúc giai đoạn chuyển tiếp

Giai đoạn chuyển tiếp kết thúc khi đạt điều kiện đã định, không đơn thuần vì lịch đã tới ngày cuối. Tùy phạm vi, điều kiện có thể gồm:

- Các nhóm trong phạm vi đã được chuyển hoặc có phương án ngoại lệ được phê duyệt rõ ràng.
- Dữ liệu, quyền và tác vụ đã được nghiệm thu; sai lệch còn lại có chủ xử lý và không vi phạm điều kiện chặn.
- Tích hợp, liên kết và báo cáo quan trọng không còn phụ thuộc chưa giải quyết vào hệ thống cũ.
- Đội hỗ trợ có thể vận hành thông thường, không phải duy trì trợ giúp đặc biệt vô thời hạn.
- Hướng dẫn hiện hành đã thay cho bản cũ; nội dung cũ được gỡ, chuyển hướng hoặc ghi nhãn phù hợp.
- Việc ngừng truy cập, lưu trữ và xóa dữ liệu cũ tuân theo chính sách và cam kết đã được xác nhận.
- Các tài nguyên vận hành tạm thời có kế hoạch thu hồi, không để quyền nâng tạm hoặc bản dữ liệu trung gian tồn tại không có chủ.

Nếu chưa đạt điều kiện mà phải kéo dài chuyển tiếp, ghi rõ lý do, tác động, chủ trách nhiệm và mốc đánh giá tiếp. Không để hai hệ thống cùng tồn tại mãi chỉ vì không ai có quyền ra quyết định kết thúc.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ đếm dữ liệu, không kiểm tra ý nghĩa và quyền | Nhầm số lượng với chất lượng; người dùng có thể thấy sai dữ liệu hoặc thấy quá nhiều | Sai: đủ 2.000 công việc là mở. Đúng: đối soát định danh, trạng thái, quan hệ và quyền; thử cả truy cập bị từ chối |
| Tự sửa dữ liệu không rõ nghĩa bằng giá trị mặc định | Che giấu lỗi ánh xạ và thay đổi ý nghĩa kinh doanh | Sai: thiếu người phụ trách thì gán quản trị viên. Đúng: tách trường rỗng hợp lệ khỏi lỗi nối định danh, đưa lỗi vào sổ ngoại lệ có chủ quyết định |
| Có sao lưu nhưng chưa diễn tập phục hồi | Nhầm có bản sao với phục hồi được; không biết mất bao lâu hoặc mất cập nhật nào | Chạy diễn tập phục hồi theo quy trình đã duyệt, ghi thời gian và dữ liệu mới được bảo toàn; chỉ dùng phương án đạt giới hạn đã chốt |
| Hướng dẫn viết sau khi đã mở bản mới | Đội hỗ trợ và khách hàng cùng dò giao diện vì nội dung không nằm trong điều kiện sẵn sàng | Thử hướng dẫn với người đại diện trước mở; ghi phiên bản, nhóm áp dụng và chủ cập nhật; thiếu hướng dẫn thì chưa qua cửa sẵn sàng |
| Gửi một thông điệp cho mọi người | Phân nhóm theo danh sách gửi thay vì tác động; người cần chuẩn bị thiếu chi tiết, người khác bị làm phiền | Tách quản trị viên, thành viên, chủ tích hợp và nhóm chưa chuyển; mỗi nhóm có hành động và lịch riêng, khử trùng lặp người nhận |
| Chỉ chuẩn bị thông báo thành công, không có nhánh trì hoãn | Lịch trượt nhưng nhắc tự động và thông điệp hoàn tất vẫn chạy | Soạn nhánh hoãn và quá cửa sổ, chỉ định người hủy lịch cũ; thay “đã hoàn tất” bằng trạng thái thật và mốc cập nhật tiếp theo |
| Dùng tỷ lệ mở email làm bằng chứng chuyển đổi thành công | Đo tiếp cận thay cho kết quả nên không biết người dùng có làm được việc không | Tách báo cáo gửi/đọc khỏi tác vụ hoàn thành, quyền và hỗ trợ; ghi riêng 56/64 hoàn thành tác vụ và 12/80 liên hệ hỗ trợ |
| Mở hết các đợt theo lịch bất kể kết quả | Coi lịch là lệnh tự động; lỗi chưa khoanh vùng bị nhân rộng | Sai: 98,5% là đủ mở hết. Đúng: xử lý 360 ngoại lệ, kiểm tra từng đợt và ghi người duyệt cho tiếp tục hoặc dừng |
| Xóa bản cũ ngay khi giao diện mới hoạt động | Đánh đồng ngừng truy cập với hết nghĩa vụ giữ dữ liệu; mất đối soát và khả năng phục hồi | Tách ba quyết định: ngừng truy cập, lưu trữ, xóa; kiểm tra phụ thuộc, thông báo và thẩm quyền trước từng quyết định |

## Bài thực hành

Sáu bài dưới đây làm độc lập, tăng dần từ xác định kết quả đến ra quyết định tổng hợp. Mọi dữ liệu đều là giả định cho học tập, không phải cam kết triển khai thực tế.

1. **Viết trạng thái đích.** Một sản phẩm đổi Bảng công việc thành Dự án; cần giữ mã công việc, lịch sử, người phụ trách và quyền tương đương. Thành viên phải tiếp tục cập nhật tiến độ. Viết tối đa ba câu trạng thái đích và ba bằng chứng nghiệm thu tương ứng cho dữ liệu, quyền, tác vụ. Không chỉ liệt kê hoạt động của đội dự án.
2. **Lập bảng chuẩn bị một đợt.** Đợt thử nghiệm gồm 10 không gian, 80 người hoạt động và 2.000 công việc; cửa sổ chỉ đọc dự kiến 20:00–20:30 UTC+07:00. Ngày thực hiện chưa xác nhận. Lập sáu dòng cho đối soát dữ liệu, ngoại lệ, phục hồi, hướng dẫn quản trị viên, thông báo thành viên và hỗ trợ sau chuyển. Mỗi dòng phải có chủ trách nhiệm theo vai trò, bằng chứng đạt và mốc cần hoàn thành; phân biệt bằng chứng cần có với kết quả đã xác nhận.
3. **Xử lý ngoại lệ và quyết định mở.** Diễn tập toàn bộ 120 không gian có 24.000 công việc: 23.640 chuyển thành công, 360 chưa có dự án đích và còn ở nguồn. Chính sách nghiệm thu không cho phép ngoại lệ chưa xử lý trong công việc bắt buộc của đợt. Chưa biết 360 công việc thuộc không gian nào. Tính tỷ lệ, quyết định có mở toàn bộ không và nêu ba bước cần làm trước khi cân nhắc mở riêng đợt 10 không gian/2.000 công việc.
4. **Soạn thông báo và xử lý trượt lịch.** Một đợt dự kiến chuyển Bảng công việc sang Dự án trong cửa sổ chỉ đọc 20:00–20:30 UTC+07:00; sau chuyển, thành viên mở Dự án → chọn công việc → Trạng thái để cập nhật. Chưa chốt ngày, liên kết hướng dẫn, kênh hỗ trợ và nơi xem trạng thái; chưa có yêu cầu người dùng sao lưu thủ công. Viết nhắc trước chuyển tối đa 150 từ, đánh dấu rõ bản nháp và các trường phải xác nhận. Nêu thêm hai việc phải làm nếu đợt bị hoãn trước 20:00.
5. **Phân tích tín hiệu sau chuyển.** Trong 48 giờ đầu của đợt có cơ sở 80 người hoạt động, 64 người bắt đầu tác vụ, 56 người trong số đó hoàn thành; 12 người liên hệ hỗ trợ tạo 15 phiếu. Tính tỷ lệ hoàn thành trong số người bắt đầu, trên cơ sở 80 người, tỷ lệ người liên hệ và số phiếu/100 người. Giải thích vì sao không lấy tỷ lệ hoàn thành trừ tỷ lệ hỗ trợ; nêu một dữ kiện cần kiểm chứng trước khi mở rộng.
6. **Thiết kế quyết định kết thúc có điều kiện.** Một không gian đã chuyển đủ 14 ngày, bản cũ đang chỉ đọc. Còn một báo cáo tích hợp trỏ tới bản cũ chưa thử trên bản mới; chưa có quyết định cho phép xóa dữ liệu nguồn hoặc bản sao phục hồi. Viết quyết định ngừng truy cập lúc này, hai điều kiện để xét lại, cùng người chịu trách nhiệm. Tách rõ việc ngừng truy cập khỏi việc xóa dữ liệu và nêu cách xử lý thông báo nếu cần kéo dài chuyển tiếp.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

**Bài 1.** Một trạng thái đích phù hợp: “Sau chuyển đổi, thành viên tìm thấy công việc cũ với đúng mã, lịch sử và người phụ trách trong Dự án. Người chỉ xem không được quyền sửa, và người không có quyền không đọc được dữ liệu. Thành viên có quyền sửa tự cập nhật được tiến độ và nhìn thấy trạng thái đã lưu.” Ba bằng chứng lần lượt là báo cáo đối soát định danh/nội dung, kết quả ca kiểm thử cho phép và từ chối truy cập, và kết quả người đại diện hoàn thành tác vụ theo hướng dẫn. Chúng chứng minh kết quả sử dụng, không chỉ việc đã chạy công cụ hoặc gửi email.

**Bài 2.** Một bảng đầu ra có thể dùng như sau; đây là danh sách yêu cầu bằng chứng, không đánh dấu những điều chưa được kiểm tra là đã đạt.

| Đầu việc | Chủ thực hiện | Bằng chứng cần có | Mốc kiểm tra |
|---|---|---|---|
| Đối soát 2.000 công việc | Kỹ thuật và kiểm thử | Danh sách định danh, quan hệ, trạng thái và quyền khớp theo không gian | Diễn tập và trước mở ghi |
| Xử lý ngoại lệ | Kỹ thuật, PM duyệt nghĩa nghiệp vụ | Sổ ngoại lệ có chủ, cách xử lý, kết quả kiểm lại; không còn lỗi chặn trong đợt | Trước cho phép chuyển |
| Phục hồi | Trưởng kỹ thuật và vận hành | Kết quả diễn tập đạt giới hạn gián đoạn và bảo toàn cập nhật đã duyệt | Trước chốt sẵn sàng, xác nhận lại trước chuyển |
| Hướng dẫn quản trị viên | Nội dung/thiết kế và hỗ trợ | Bản đúng phiên bản; quản trị viên đại diện kiểm tra quyền và tìm được luồng chuyển cấp | Trước thông báo khách hàng |
| Thông báo thành viên | PM/nội dung, hỗ trợ vận hành gửi | Nội dung duyệt, ngày xác nhận, danh sách đúng nhóm, kênh hỗ trợ, nhật ký gửi và nhánh hủy | Đủ sớm trước tác động theo nhu cầu chuẩn bị |
| Hỗ trợ sau chuyển | Trưởng hỗ trợ | Lịch trực, kịch bản phân loại lỗi, đường chuyển cấp và tổng hợp nguyên nhân | Sẵn sàng trước mở; theo dõi sau mở |

Bảng có bằng chứng vì “đã họp” hoặc “đã viết” chưa chứng minh phục hồi được hay người dùng làm được việc. Không tự điền một ngày cụ thể khi đề chưa cung cấp.

**Bài 3.** Tỷ lệ là 23.640/24.000 = **98,5%**; đối soát phạm vi là 24.000 = 23.640 + 360. **Chưa mở toàn bộ** vì 360 công việc bắt buộc chưa ở đúng nơi. Trước khi xét riêng đợt thử nghiệm cần: (1) lập danh sách ngoại lệ theo định danh và không gian, sửa ánh xạ theo thẩm quyền; (2) chứng minh 10 không gian không phụ thuộc dữ liệu, quyền hoặc vận hành của phần lỗi, hoặc xử lý hết lỗi liên quan rồi diễn tập lại; (3) nghiệm thu đủ 2.000 công việc cùng quyền, tác vụ, phục hồi, hướng dẫn và hỗ trợ của đợt. Chưa biết vị trí ngoại lệ thì không có bằng chứng đợt thử nghiệm an toàn.

**Bài 4.** Bản nháp nhắc trước chuyển, chưa được phép gửi khi các trường chưa xác nhận:

> **Tiêu đề: Dự kiến chuyển sang Dự án vào [ngày cần xác nhận]**
>
> Chào bạn, nhóm dự kiến chuyển Bảng công việc sang Dự án từ 20:00 đến 20:30 UTC+07:00 ngày [cần xác nhận]. Trong cửa sổ này, công việc chỉ đọc, tạm dừng cập nhật. Sau chuyển, mở Dự án → chọn công việc → Trạng thái để cập nhật; xem [liên kết hướng dẫn cần xác nhận]. Bạn chưa cần thực hiện bước sao lưu thủ công; hãy bố trí thao tác cập nhật ngoài cửa sổ dự kiến. Lịch thay đổi sẽ được báo tại [nơi xem trạng thái cần xác nhận]. Cần trợ giúp, dùng [kênh hỗ trợ cần xác nhận]. Cảm ơn bạn.

Nếu hoãn trước 20:00: (1) dừng hoặc thay lịch gửi nhắc/hoàn tất cũ; (2) gửi nội dung hoãn đúng nhóm, nói trạng thái thật và mốc cập nhật tiếp theo đã xác nhận, chỉ công bố lịch mới khi được duyệt. Không tự biến cửa sổ dự kiến thành cam kết hay tạo yêu cầu sao lưu bắt buộc không có trong kế hoạch.

**Bài 5.** Kết quả lần lượt là **56/64 = 87,5%**, **56/80 = 70%**, **12/80 = 15%**, **15/80 × 100 = 18,75 phiếu/100 người**. Không lấy 87,5% trừ 15% vì khác mẫu số và không phải hai nhóm loại trừ nhau; ngay cả 70% và 15% cùng mẫu số vẫn không thể trừ để ra “thành công không cần hỗ trợ” khi chưa biết giao của hai nhóm. Một người hoàn thành vẫn có thể liên hệ hỗ trợ. Cần kiểm tra nguyên nhân và mức độ lỗi của 8 người chưa hoàn thành, hoặc các phiếu có lỗi quyền/dữ liệu chặn mở rộng không. Không thể chỉ từ bốn con số này suy ra nên mở đợt kế.

**Bài 6.** Chưa ngừng truy cập chỉ vì đủ 14 ngày: còn một phụ thuộc tích hợp chưa được nghiệm thu, nên đóng ngay có thể làm hỏng báo cáo. Hai điều kiện xét lại là (1) chủ tích hợp cùng kiểm thử xác nhận báo cáo trên nguồn mới đúng và không còn trỏ bản cũ; (2) PM cùng chủ dữ liệu xác nhận nghiệm thu và cam kết thông báo/truy cập đã được đáp ứng. Vận hành thực hiện đóng sau phê duyệt; việc kéo dài cần ghi lý do, chủ xử lý và mốc đánh giá tiếp, đồng thời cập nhật thông báo theo phạm vi được duyệt. Không xóa dữ liệu nguồn hay bản sao phục hồi khi chưa có quyết định lưu giữ/xóa riêng. Ngừng phục vụ giao diện và quyền xóa dữ liệu là hai quyết định khác nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có sao lưu chưa chứng minh sẵn sàng phục hồi?
2. Sự khác nhau giữa “mọi bản ghi đều được giải trình” và “mọi bản ghi bắt buộc đã chuyển thành công” là gì?
3. Vì sao vận hành song song không đồng nghĩa cho phép ghi độc lập ở cả hai hệ thống?
4. Nếu chuyển hướng liên kết cũ mở đúng công việc nhưng bỏ qua kiểm tra quyền, kế hoạch có được coi là đạt không? Vì sao?
5. Thông báo đã gửi thành công khác gì với người dùng đã sẵn sàng thực hiện tác vụ mới?
6. Dừng mở rộng khác phục hồi dữ liệu như thế nào, và vì sao cần chọn rõ hành động trước khi thông báo?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Sao lưu chỉ là một đầu vào. Cần diễn tập để chứng minh bản sao dùng được, phục hồi trong giới hạn chấp nhận và bảo toàn cập nhật phát sinh đúng cam kết; nếu chưa thử thì chưa biết có đáp ứng hay không.
2. “Được giải trình” có thể bao gồm ngoại lệ đang nằm ở nguồn hoặc bản ghi loại khỏi phạm vi theo quyết định hợp lệ. “Chuyển thành công” đòi hỏi bản ghi bắt buộc ở đúng đích và đạt mọi kiểm tra; cộng tổng đủ không làm ngoại lệ trở thành thành công.
3. Hai nơi cùng nhận ghi có thể tạo xung đột hoặc ghi đè cập nhật hợp lệ. Cần nguồn chuẩn và quy tắc đồng bộ/xử lý xung đột, hoặc giới hạn chỉ ghi ở một nơi; chỉ đọc bản cũ là một cách giảm rủi ro này.
4. Không đạt: liên kết đúng đích nhưng sai quyền vẫn có thể lộ dữ liệu. Kiểm tra quyền phải áp dụng cho cả tuyến cũ, mới và tài nguyên đích; phát hiện truy cập trái quyền là điều kiện dừng, không phải lỗi hình thức.
5. Gửi thành công là bằng chứng của kênh, chưa cho biết người nhận đã đọc, hiểu, được cấp quyền đúng hoặc hoàn thành tác vụ. Sự sẵn sàng cần thử hướng dẫn, kiểm tra tác vụ và xác nhận các điều kiện hỗ trợ tương ứng.
6. Dừng mở rộng giữ nguyên các tài khoản đã chuyển nhưng không chuyển thêm. Phục hồi dữ liệu thay đổi trạng thái dữ liệu và có thể tác động cập nhật mới; nếu thông báo nhầm, người dùng có thể ghi vào sai nơi hoặc hiểu sai mức ảnh hưởng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi đợt có danh sách không gian, tổng công việc trong phạm vi và nguồn dữ liệu chuẩn tại thời điểm đối soát.
- [ ] Bảng ánh xạ mô tả trạng thái, định danh, quan hệ, trường rỗng và dữ liệu phát sinh trong lúc chuyển.
- [ ] Sổ ngoại lệ giải trình toàn bộ chênh lệch; không còn ngoại lệ chưa giải quyết trong công việc bắt buộc của đợt mở.
- [ ] Kết quả kiểm tra quyền bao gồm cho phép và từ chối truy cập qua giao diện, liên kết cũ, mới và tệp đính kèm.
- [ ] Phương án phục hồi đã diễn tập, ghi rõ giới hạn gián đoạn, bảo toàn cập nhật mới và điểm không còn quay lại an toàn.
- [ ] Hướng dẫn đúng phiên bản đã được người đại diện dùng để tìm công việc và hoàn thành tác vụ mà không cần giải thích thêm.
- [ ] Thông báo đã duyệt nêu đúng đối tượng, ngày giờ/múi giờ, tác động, hành động, nơi hỗ trợ và không còn trường chưa xác nhận khi gửi.
- [ ] Có nhánh hoãn, quá cửa sổ, hoàn tất; mỗi nhánh có người kích hoạt và cơ chế hủy lịch gửi cũ.
- [ ] Người trực, người quyết định và người thay thế đã xác nhận; điều kiện dừng và bằng chứng mở ghi được ghi trước khi thực hiện.
- [ ] Báo cáo sau chuyển phân biệt người với phiếu, tiếp cận với hoàn thành; mỗi chỉ số có mẫu số, khoảng đo và nguồn sự kiện rõ ràng.
- [ ] Mở rộng từng đợt có quyết định dựa trên dữ liệu, quyền, tác vụ và năng lực hỗ trợ; không chỉ dựa vào lịch.
- [ ] Trước đóng bản cũ đã nghiệm thu phụ thuộc, thông báo và cam kết; quyết định ngừng truy cập được tách khỏi lưu giữ/xóa dữ liệu.

## Kết luận

Một kế hoạch chuyển đổi tốt nối ba điều: dữ liệu sang đúng nơi và giữ đúng ý nghĩa, con người tiếp tục làm được việc, thông tin đến đúng đối tượng trước khi họ chịu tác động. Product Manager cần biến các điều đó thành phạm vi, trách nhiệm, bằng chứng và quyết định theo từng mốc. Khi lịch ra mắt xung đột với điều kiện an toàn đã chốt, nhiệm vụ của kế hoạch là giúp đội dừng hoặc điều chỉnh có kiểm soát, không che giấu khoảng trống sau một tỷ lệ hoàn tất đẹp.

## Tài liệu tham khảo

- [AWS Database Migration Service: Data validation](https://docs.aws.amazon.com/dms/latest/userguide/CHAP_Validating.html). Tra cứu đối chiếu dữ liệu nguồn–đích, kết quả và giới hạn của kiểm tra tự động; không thay cho kiểm tra ý nghĩa nghiệp vụ hay quyền của toàn sản phẩm.
- [W3C WAI: Form Instructions](https://www.w3.org/WAI/tutorials/forms/instructions/). Tra cứu cách đặt hướng dẫn chung và hướng dẫn tại điểm thao tác để người dùng biết cách hoàn thành biểu mẫu, hữu ích khi thiết kế hướng dẫn tác vụ sau đổi giao diện.
- [GOV.UK Service Manual: Provide a joined up experience across all channels](https://www.gov.uk/service-manual/service-standard/point-3-join-up-across-channels). Tra cứu việc nối trải nghiệm giữa các kênh và giữ đội hỗ trợ tuyến đầu cập nhật với thay đổi của dịch vụ.
- [GOV.UK Service Manual: Retiring your service](https://www.gov.uk/service-manual/agile-delivery/retiring-your-service). Tra cứu kế hoạch kết thúc dịch vụ, thông báo cho người dùng và định hướng họ tới cách đáp ứng nhu cầu sau chuyển tiếp; không coi hướng dẫn này là chính sách lưu giữ mặc định cho NhómViệc.
