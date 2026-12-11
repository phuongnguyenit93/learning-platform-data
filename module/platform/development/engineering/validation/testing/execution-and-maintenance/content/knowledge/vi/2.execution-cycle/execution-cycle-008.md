# Bàn giao kết quả và những rủi ro còn tồn tại

Kết thúc một đợt kiểm thử không chỉ là ghi nhận số lượng test đạt và thất bại. Nhóm cần bàn giao một bức tranh đủ rõ về phạm vi đã kiểm tra, phiên bản phần mềm, điều kiện thực thi, bằng chứng, defect đã biết và những phần chưa được xác minh. Người nhận phải có thể hiểu kết quả nói lên điều gì, giới hạn của kết quả nằm ở đâu và cần quyết định hoặc hành động nào tiếp theo.

Một báo cáo có tất cả test đạt vẫn có thể chưa đủ cơ sở để phát hành nếu một luồng quan trọng chưa được kiểm tra, môi trường khác biệt đáng kể so với môi trường thật hoặc một rủi ro nghiêm trọng chưa có người chấp nhận. Ngược lại, một đợt kiểm thử có test thất bại chưa chắc phải dừng phát hành nếu thất bại đã được xác định là do môi trường, không ảnh hưởng đến phạm vi quyết định và đã có cách xử lý được phê duyệt. Điều quan trọng là kết quả và rủi ro phải được trình bày trung thực, có bằng chứng và có chủ sở hữu.

Trong hoạt động vận hành kiểm thử, bàn giao là điểm nối giữa thực thi, đánh giá, xử lý defect và quyết định phát hành hoặc chuyển sang giai đoạn tiếp theo. Bàn giao tốt giúp kết quả có thể truy vết, tái lập và sử dụng được sau khi người thực hiện đợt kiểm thử kết thúc công việc.

## Kết quả học tập

Sau bài học, người học có thể:

- Xác định điều kiện cần hoàn tất trước khi bàn giao kết quả kiểm thử.
- Lập báo cáo nêu rõ phạm vi, phiên bản, môi trường, kết quả và bằng chứng.
- Phân biệt defect đã quan sát, giới hạn kiểm thử và rủi ro còn tồn tại.
- Đánh giá và ghi nhận rủi ro theo mức ảnh hưởng, khả năng xảy ra và phạm vi tác động.
- Đề xuất cách xử lý rủi ro, xác định người chịu trách nhiệm và thời điểm xem xét lại.
- Chuẩn bị thông tin để người có thẩm quyền đưa ra quyết định tiếp tục, phát hành hoặc tạm dừng.

## Bàn giao kết quả kiểm thử có ý nghĩa gì?

Bàn giao kết quả kiểm thử là hoạt động chuyển giao thông tin, bằng chứng và trách nhiệm xử lý sau một đợt kiểm thử cho những người cần sử dụng kết quả đó. Người nhận có thể là người phụ trách phát hành, quản lý sản phẩm, nhóm phát triển, vận hành, an toàn thông tin hoặc nhóm hỗ trợ.

Một lần bàn giao có chất lượng cần trả lời được năm câu hỏi:

1. **Đã kiểm tra điều gì?** Phạm vi chức năng, loại kiểm thử, yêu cầu và rủi ro được bao phủ.
2. **Đã kiểm tra trên phiên bản và điều kiện nào?** Revision, build, cấu hình, môi trường, dữ liệu và phụ thuộc.
3. **Kết quả ra sao?** Test đạt, thất bại, bị bỏ qua, bị chặn; defect đã mở và tình trạng xử lý.
4. **Điều gì chưa được xác minh hoặc còn đáng lo ngại?** Phạm vi chưa kiểm tra, giới hạn môi trường, lỗi chưa sửa và những giả định còn tồn tại.
5. **Ai cần làm gì tiếp theo?** Người quyết định, người xử lý, hành động, thời hạn và điều kiện cần đánh giá lại.

Bàn giao không đồng nghĩa với việc chuyển một tệp báo cáo cho người khác. Người nhận cần hiểu được ý nghĩa của kết quả và biết nơi tìm bằng chứng chi tiết. Nếu có vấn đề cần quyết định, báo cáo phải chỉ rõ vấn đề đó thay vì để người nhận tự suy luận từ hàng trăm dòng log.

## Điều kiện cần có trước khi bàn giao

Trước khi tuyên bố một đợt kiểm thử đã hoàn tất, nhóm nên đối chiếu kết quả với kế hoạch và tiêu chí thoát (exit criteria) đã thống nhất. Tiêu chí thoát mô tả điều kiện tối thiểu để kết thúc hoạt động kiểm thử hoặc chuyển sang bước tiếp theo. Chúng cần được xác định trước khi thực thi để tránh thay đổi chuẩn đánh giá chỉ vì kết quả không thuận lợi.

Tùy loại sản phẩm và mức rủi ro, tiêu chí có thể bao gồm:

- Các trường hợp kiểm thử bắt buộc đã được thực thi hoặc có lý do được phê duyệt cho việc không thực thi.
- Những luồng nghiệp vụ quan trọng đạt kết quả mong đợi.
- Các defect được phân loại, có mức độ ảnh hưởng, trạng thái và chủ sở hữu.
- Không còn lỗi chặn phát hành theo chính sách của dự án, hoặc ngoại lệ đã được người có thẩm quyền chấp nhận.
- Các kiểm tra phi chức năng bắt buộc đã có kết quả, chẳng hạn hiệu năng, bảo mật, khả năng phục hồi hoặc khả năng truy cập.
- Bằng chứng, log, báo cáo và thông tin phiên bản đã được lưu ở nơi người liên quan có thể truy cập.
- Các rủi ro chưa xử lý và giới hạn kiểm thử đã được ghi nhận, đánh giá và chuyển cho đúng người chịu trách nhiệm.

Không nên hiểu tiêu chí thoát là yêu cầu mọi test phải đạt trong mọi hoàn cảnh. Một số test có thể bị chặn bởi dịch vụ bên ngoài hoặc không thuộc phạm vi của đợt kiểm thử. Tuy nhiên, việc bỏ qua phải có lý do, ảnh hưởng và người chấp thuận rõ ràng. Một test chưa chạy không được tính là test đạt.

Nhóm cũng cần phân biệt **hoàn tất thực thi** với **đủ điều kiện phát hành**. Hoàn tất thực thi có nghĩa là các hoạt động trong phạm vi đã kết thúc và kết quả được ghi nhận. Đủ điều kiện phát hành là quyết định rộng hơn, cần xem xét chất lượng, rủi ro còn lại, vận hành, bảo mật, yêu cầu kinh doanh và các điều kiện phát hành khác.

## Cấu trúc của báo cáo bàn giao

Một báo cáo bàn giao có thể ngắn hoặc chi tiết tùy phạm vi, nhưng nên có các phần dưới đây. Với đợt kiểm thử lớn, báo cáo tổng quan nên liên kết đến báo cáo test, defect và artifact chi tiết thay vì sao chép toàn bộ dữ liệu.

### Thông tin nhận diện đợt kiểm thử

Ghi các thông tin giúp người đọc xác định chính xác lần chạy:

- Tên tính năng, sản phẩm hoặc bản phát hành.
- Mã đợt kiểm thử, thời gian bắt đầu và kết thúc.
- Revision hoặc commit, số build và phiên bản ứng dụng.
- Môi trường, cấu hình quan trọng và các dịch vụ phụ thuộc.
- Người thực hiện, người lập báo cáo và nhóm nhận bàn giao.
- Phiên bản test suite hoặc mã phiên bản của bộ dữ liệu kiểm thử nếu có.

Thông tin nhận diện rất quan trọng khi kết quả được xem lại sau vài ngày hoặc vài tháng. Cụm từ như “bản mới nhất” hoặc “môi trường test” thường không đủ chính xác để tái lập.

### Phạm vi và phương pháp kiểm thử

Nêu rõ chức năng, yêu cầu, nền tảng, luồng nghiệp vụ và loại kiểm thử đã thực hiện. Ghi cả phần nằm ngoài phạm vi để người nhận không hiểu nhầm rằng toàn bộ sản phẩm đã được kiểm tra.

Ví dụ, báo cáo có thể nêu đã kiểm thử luồng đặt hàng trên trình duyệt máy tính và thiết bị di động với kiểm thử chức năng, tích hợp và hồi quy. Nếu chưa thực hiện kiểm thử tải hoặc kiểm tra trên một nhóm thiết bị cụ thể, cần nêu rõ điều đó.

### Tóm tắt kết quả thực thi

Trình bày số lượng test theo trạng thái và giải thích các trạng thái:

| Trạng thái | Ý nghĩa | Cách diễn giải khi bàn giao |
|---|---|---|
| Passed | Kết quả thực tế khớp với kỳ vọng trong điều kiện chạy | Có bằng chứng cho hành vi đã kiểm tra |
| Failed | Kết quả thực tế không khớp với kỳ vọng | Cần phân tích nguyên nhân và liên kết defect hoặc vấn đề tương ứng |
| Blocked | Không thể thực thi do điều kiện tiên quyết hoặc phụ thuộc không sẵn sàng | Nêu điều kiện chặn và phạm vi chưa được xác minh |
| Skipped | Được chủ động không chạy theo quyết định hoặc quy tắc đã ghi nhận | Nêu lý do, người chấp thuận và tác động |
| Not run | Chưa được thực thi | Không tính vào kết quả đạt; giải thích lý do nếu thuộc phạm vi dự kiến |

Tỷ lệ test đạt chỉ có ý nghĩa khi người đọc biết mẫu số và cách phân loại. Nếu báo cáo có 95 test đạt trên 100 test đã chạy, cần cho biết 5 test còn lại là failed, blocked hay skipped. Không gộp các trạng thái này thành một con số “không đạt” nếu việc phân biệt có ảnh hưởng đến quyết định.

### Defect và vấn đề đang mở

Với mỗi defect đáng chú ý, báo cáo cần cung cấp mã tham chiếu, mô tả ngắn, mức độ nghiêm trọng, trạng thái, phạm vi ảnh hưởng, chủ sở hữu và liên kết đến bằng chứng. Các lỗi đã sửa nhưng chưa xác nhận lại cần được đánh dấu riêng. Các lỗi đã đóng cần nêu phiên bản chứa bản sửa và kết quả xác nhận.

Không nên chỉ báo tổng số defect. Một defect nghiêm trọng trong luồng thanh toán có thể quan trọng hơn nhiều defect nhỏ về hiển thị. Người nhận cần nhìn thấy mức độ và tác động thay vì chỉ nhìn số lượng.

### Bằng chứng và khả năng truy vết

Báo cáo tổng quan nên dẫn đến nơi lưu:

- Kết quả chạy tự động và báo cáo theo từng test.
- Log ứng dụng, log dịch vụ và thông tin chẩn đoán liên quan.
- Ảnh chụp, video hoặc trace khi chúng giúp mô tả hành vi.
- Dữ liệu kiểm thử hoặc hướng dẫn tái tạo trạng thái ban đầu.
- Lịch sử build, commit, cấu hình và pipeline tương ứng.
- Defect, yêu cầu và quyết định chấp nhận rủi ro liên quan.

Bằng chứng phải có đủ ngữ cảnh để diễn giải. Một ảnh chụp lỗi không có tên môi trường, phiên bản hoặc bước thực hiện có thể khó sử dụng. Log và request/response cần được loại bỏ thông tin xác thực, dữ liệu cá nhân và bí mật trước khi chia sẻ.

## Phân biệt defect, giới hạn kiểm thử và rủi ro còn tồn tại

Ba khái niệm này có liên quan nhưng không giống nhau. Phân biệt đúng giúp nhóm tránh mô tả mọi điều chưa chắc chắn thành defect hoặc che giấu một defect bằng cách gọi nó là rủi ro.

| Khái niệm | Bản chất | Ví dụ | Cách ghi nhận |
|---|---|---|---|
| Defect | Hành vi đã quan sát được khác với yêu cầu hoặc kỳ vọng đã thống nhất | Đơn hàng bị tính phí hai lần khi người dùng gửi lại yêu cầu | Tạo defect, lưu bước tái hiện, kết quả thực tế và bằng chứng |
| Giới hạn kiểm thử | Điều kiện khiến nhóm không thể kiểm tra đầy đủ một phạm vi hoặc chỉ kiểm tra trong điều kiện nhất định | Không thể kiểm tra tích hợp với cổng thanh toán thật trong môi trường thử nghiệm | Ghi phạm vi chưa kiểm tra, nguyên nhân và tác động đến độ tin cậy của kết quả |
| Rủi ro còn tồn tại | Một sự kiện hoặc điều kiện chưa chắc chắn có thể gây ảnh hưởng trong tương lai | Hành vi gửi lại yêu cầu có thể gây giao dịch trùng khi tải cao dù chưa tái hiện được trong môi trường hiện tại | Đánh giá khả năng, tác động, biện pháp xử lý và người chấp nhận |

Một defect chưa được sửa có thể đồng thời tạo ra rủi ro cho phát hành. Tuy nhiên, defect vẫn phải được theo dõi như một vấn đề đã quan sát; rủi ro mô tả hậu quả có thể xảy ra nếu vấn đề đó tồn tại hoặc tái diễn.

Giới hạn kiểm thử cũng có thể làm tăng rủi ro. Ví dụ, nếu nhóm chỉ kiểm tra trên một loại trình duyệt, họ không có bằng chứng trực tiếp về các trình duyệt khác. Điều đó không chứng minh các trình duyệt chưa kiểm tra có lỗi, nhưng làm tăng độ không chắc chắn và cần được ghi nhận.

## Nhận diện rủi ro còn tồn tại

Rủi ro còn tồn tại (residual risk) là phần rủi ro vẫn còn sau khi nhóm đã áp dụng các biện pháp kiểm soát hoặc xử lý trong phạm vi hiện tại. Rủi ro có thể tồn tại vì biện pháp giảm thiểu chưa loại bỏ hoàn toàn khả năng xảy ra, vì một phần kiểm thử chưa thể thực hiện hoặc vì tổ chức chủ động chấp nhận đánh đổi.

Các nguồn rủi ro thường gặp sau một đợt kiểm thử gồm:

- **Defect chưa sửa:** lỗi đã xác nhận nhưng được lên kế hoạch sửa ở bản sau hoặc có giải pháp tạm thời.
- **Phạm vi chưa được kiểm tra:** một số luồng, thiết bị, trình duyệt, cấu hình hoặc loại kiểm thử chưa thực hiện.
- **Khác biệt môi trường:** môi trường kiểm thử không phản ánh đầy đủ cấu hình, tải, dữ liệu hoặc dịch vụ của production.
- **Phụ thuộc bên ngoài:** hệ thống thanh toán, dịch vụ định danh, nhà cung cấp dữ liệu hoặc API đối tác chưa được kiểm tra trong điều kiện thực tế.
- **Độ ổn định của test suite:** flaky test, test bị cách ly hoặc test có tỷ lệ bao phủ chưa đủ tin cậy.
- **Giới hạn dữ liệu:** dữ liệu tổng hợp không mô phỏng được mọi đặc điểm, quy mô hoặc phân bố dữ liệu thật.
- **Kiểm thử phi chức năng chưa đầy đủ:** tải cực đại, phục hồi sau sự cố, bảo mật chuyên sâu hoặc khả năng truy cập chưa được xác minh.
- **Thay đổi sau kiểm thử:** mã, cấu hình hoặc dữ liệu đã thay đổi sau lần chạy được báo cáo, khiến bằng chứng cũ không còn đại diện hoàn toàn cho bản hiện tại.

Để tìm rủi ro, nhóm nên đối chiếu kết quả thực tế với yêu cầu, kế hoạch, kiến trúc và các giả định ban đầu. Hãy hỏi: phần nào chưa có bằng chứng? Kết quả nào phụ thuộc vào một điều kiện đặc biệt? Có defect nào ảnh hưởng đến dữ liệu hoặc luồng trọng yếu? Có thay đổi nào được đưa vào sau lần kiểm thử cuối? Câu trả lời cần dựa trên bằng chứng và trao đổi với người hiểu hệ thống.

Không thể chứng minh tuyệt đối rằng sản phẩm không còn rủi ro. Mục tiêu của việc đánh giá là làm rõ những gì đã biết, những gì chưa biết và mức rủi ro mà tổ chức sẵn sàng chấp nhận.

## Đánh giá và ưu tiên rủi ro

Một cách đánh giá phổ biến là xem xét hai chiều: **khả năng xảy ra** và **mức độ tác động**. Nhóm có thể dùng thang định tính như thấp, trung bình, cao hoặc thang điểm đã được tổ chức quy định. Điều quan trọng là định nghĩa các mức nhất quán để các nhóm không gán nhãn tùy cảm tính.

Khi đánh giá khả năng xảy ra, xem xét tần suất quan sát, điều kiện kích hoạt, mức độ phức tạp, lịch sử lỗi và độ tin cậy của biện pháp kiểm soát. Khi đánh giá tác động, xem xét ảnh hưởng đến người dùng, dữ liệu, tiền, bảo mật, tuân thủ, hoạt động vận hành và uy tín.

Ví dụ ma trận định tính:

| Khả năng xảy ra / Tác động | Thấp | Trung bình | Cao |
|---|---|---|---|
| Thấp | Thấp | Thấp hoặc trung bình | Trung bình |
| Trung bình | Thấp hoặc trung bình | Trung bình | Cao |
| Cao | Trung bình | Cao | Cao |

Đây chỉ là ví dụ minh họa. Dự án cần dùng ma trận và ngưỡng chấp nhận do tổ chức thống nhất. Không nên coi phép nhân điểm khả năng với điểm tác động là xác suất chính xác nếu các thang điểm chỉ mang tính thứ bậc.

Ngoài khả năng và tác động, có thể xem xét:

- **Mức độ phát hiện:** nhóm có dễ nhận ra vấn đề trước khi nó gây hậu quả không?
- **Phạm vi ảnh hưởng:** một người dùng, một nhóm khách hàng hay toàn bộ hệ thống?
- **Khả năng phục hồi:** có thể khôi phục dữ liệu hoặc quay về phiên bản ổn định không?
- **Tốc độ lan truyền:** vấn đề có thể ảnh hưởng đến nhiều giao dịch hoặc thành phần trước khi bị phát hiện không?
- **Độ tin cậy của bằng chứng:** kết luận hiện tại dựa trên kiểm tra trực tiếp, mô phỏng hay giả định?

Rủi ro có tác động lớn đến dữ liệu, tiền hoặc bảo mật thường cần được xem xét cẩn trọng ngay cả khi khả năng xảy ra được đánh giá thấp. Việc xếp hạng phải phản ánh chính sách và khẩu vị rủi ro của tổ chức.

## Ghi nhận rủi ro trong risk register

Rủi ro cần được ghi thành mục có thể theo dõi. Một risk register (sổ đăng ký rủi ro) giúp nhóm biết rủi ro nào đang mở, ai chịu trách nhiệm, biện pháp nào đang được áp dụng và khi nào cần đánh giá lại.

Các trường thông tin nên có:

| Trường | Nội dung cần ghi |
|---|---|
| Risk ID | Mã định danh duy nhất để liên kết với báo cáo và quyết định |
| Mô tả rủi ro | Điều kiện hoặc sự kiện có thể xảy ra và hậu quả |
| Nguyên nhân / nguồn | Defect, giới hạn kiểm thử, phụ thuộc hoặc giả định liên quan |
| Khả năng xảy ra | Mức đánh giá và cơ sở của đánh giá |
| Mức độ tác động | Hậu quả đối với người dùng, dữ liệu, vận hành hoặc kinh doanh |
| Mức ưu tiên | Kết quả đánh giá theo ma trận hoặc chính sách của tổ chức |
| Biện pháp hiện tại | Kiểm soát đã có và bằng chứng về hiệu quả |
| Hành động tiếp theo | Giảm thiểu, kiểm tra bổ sung, theo dõi hoặc phương án dự phòng |
| Chủ sở hữu | Người chịu trách nhiệm theo dõi và điều phối xử lý |
| Người chấp nhận | Người có thẩm quyền chấp nhận phần rủi ro còn lại, nếu áp dụng |
| Hạn xem xét | Ngày hoặc sự kiện cần đánh giá lại |
| Trạng thái | Mở, đang xử lý, được chấp nhận, đã giảm thiểu hoặc đã đóng |

Mô tả rủi ro nên thể hiện mối quan hệ giữa nguyên nhân, sự kiện và hậu quả. Ví dụ: “Do môi trường kiểm thử chưa mô phỏng được tải đồng thời ở mức cao, hệ thống có thể xử lý trùng yêu cầu đặt hàng khi lưu lượng tăng, dẫn đến đơn hàng hoặc khoản thu bị lặp.” Cách viết này dễ xác định hành động hơn câu chung chung như “Rủi ro hiệu năng”.

Mỗi rủi ro cần một chủ sở hữu cụ thể. “Nhóm dự án” hoặc “mọi người” không phải là người chịu trách nhiệm có thể liên hệ để cập nhật trạng thái. Người chấp nhận rủi ro cũng cần được xác định theo thẩm quyền, nhất là khi hậu quả vượt quá phạm vi quyết định của nhóm kiểm thử.

## Các cách xử lý rủi ro

Sau khi đánh giá, nhóm chọn cách xử lý phù hợp. Bốn hướng thường dùng là:

1. **Tránh rủi ro:** thay đổi phạm vi, thiết kế hoặc kế hoạch để loại bỏ điều kiện gây rủi ro. Ví dụ, tạm hoãn một luồng tích hợp chưa đáp ứng yêu cầu an toàn.
2. **Giảm thiểu rủi ro:** bổ sung kiểm soát để giảm khả năng xảy ra hoặc giảm tác động. Ví dụ, thêm kiểm tra chống giao dịch trùng, giới hạn tốc độ hoặc giám sát cảnh báo.
3. **Chuyển giao hoặc chia sẻ:** chuyển một phần trách nhiệm hoặc hậu quả theo thỏa thuận với bên có năng lực phù hợp. Việc dùng nhà cung cấp hoặc bảo hiểm không làm tổ chức mất trách nhiệm giám sát rủi ro của mình.
4. **Chấp nhận rủi ro:** có chủ đích tiếp tục với phần rủi ro còn lại khi người có thẩm quyền hiểu và chấp thuận hậu quả có thể xảy ra.

Chấp nhận rủi ro không có nghĩa là bỏ qua vấn đề. Quyết định cần ghi rõ phạm vi chấp nhận, lý do, bằng chứng, biện pháp bù đắp, người phê duyệt, thời hạn và điều kiện khiến quyết định phải được xem xét lại. Không nên để nhóm kiểm thử tự chấp nhận rủi ro kinh doanh hoặc bảo mật vượt quá thẩm quyền.

Một biện pháp giảm thiểu có thể làm giảm khả năng xảy ra nhưng không loại bỏ tác động. Ví dụ, thêm cảnh báo giúp phát hiện giao dịch bất thường sớm hơn, nhưng không tự ngăn giao dịch trùng. Báo cáo cần mô tả đúng tác dụng của biện pháp để người ra quyết định không đánh giá quá cao mức bảo vệ.

## Quyết định tiếp tục, phát hành hoặc tạm dừng

Kết quả kiểm thử cung cấp đầu vào cho quyết định phát hành, nhưng quyết định cuối cùng thường thuộc người hoặc hội đồng có thẩm quyền theo quy trình của tổ chức. Họ cần xem xét cả kết quả đạt, defect mở, rủi ro còn tồn tại, mức độ sẵn sàng vận hành và hậu quả nếu có sự cố.

Một cách trình bày hữu ích là đưa ra trạng thái khuyến nghị có điều kiện:

- **Sẵn sàng theo tiêu chí kiểm thử:** các kiểm tra bắt buộc đã đạt, bằng chứng đầy đủ và không còn vấn đề chặn theo chính sách kiểm thử. Các rủi ro khác vẫn cần được xem xét.
- **Sẵn sàng có điều kiện:** còn vấn đề hoặc giới hạn đã được ghi nhận, có biện pháp kiểm soát, người chấp nhận và kế hoạch theo dõi rõ ràng.
- **Chưa sẵn sàng:** còn lỗi hoặc rủi ro vượt ngưỡng chấp nhận, thiếu bằng chứng quan trọng hoặc chưa đáp ứng tiêu chí thoát.

Các nhãn này là cách diễn đạt khuyến nghị trong báo cáo, không thay thế trạng thái phát hành chính thức. Nếu dự án có quy trình go/no-go riêng, phải dùng đúng tiêu chí và thuật ngữ của dự án.

Trước khi quyết định, người nhận nên xem xét:

- Có defect nào ảnh hưởng đến chức năng trọng yếu, dữ liệu hoặc an toàn không?
- Các test bị blocked, skipped hoặc not run có liên quan đến rủi ro lớn không?
- Môi trường kiểm thử có đủ tương đồng với môi trường dự kiến triển khai không?
- Các rủi ro còn lại đã có chủ sở hữu, biện pháp và người chấp nhận đúng thẩm quyền chưa?
- Có phương án rollback, khôi phục dữ liệu, giám sát và hỗ trợ sau phát hành không?
- Có thay đổi nào xảy ra sau lần chạy cuối khiến kết quả không còn đại diện cho bản sắp phát hành không?

Nếu có thay đổi mã hoặc cấu hình sau khi kiểm thử hoàn tất, nhóm cần đánh giá phạm vi ảnh hưởng và chạy lại các kiểm tra phù hợp. Không nên dùng kết quả của build cũ để khẳng định build mới đã được xác minh.

## Quy trình bàn giao từ lúc kết thúc thực thi

Một quy trình thực tế có thể tổ chức theo các bước sau:

1. **Chốt phạm vi lần chạy:** xác định build, revision, môi trường, cấu hình và test suite thực tế đã dùng.
2. **Đối chiếu tiêu chí thoát:** ghi rõ tiêu chí đạt, chưa đạt, ngoại lệ và lý do.
3. **Tổng hợp kết quả:** thống kê test theo trạng thái, liên kết báo cáo chi tiết và xác định các khu vực chưa kiểm tra.
4. **Rà soát defect:** kiểm tra trạng thái, mức độ ảnh hưởng, chủ sở hữu và bằng chứng của từng vấn đề quan trọng.
5. **Đánh giá rủi ro còn lại:** ghi nguồn rủi ro, khả năng, tác động, biện pháp, chủ sở hữu và hạn xem xét.
6. **Chuẩn bị khuyến nghị:** nêu điều kiện tiếp tục, điều kiện cần hoàn thành và các quyết định còn chờ.
7. **Bàn giao và xác nhận tiếp nhận:** gửi báo cáo, giải thích các điểm quan trọng, xác nhận người nhận hiểu trách nhiệm và nơi lưu bằng chứng.
8. **Theo dõi sau bàn giao:** cập nhật quyết định, defect và risk register khi có thay đổi hoặc thông tin mới.

~~~mermaid
flowchart TD
    A["Kết thúc thực thi"] --> B["Chốt build, môi trường và phạm vi"]
    B --> C["Đối chiếu tiêu chí thoát"]
    C --> D["Tổng hợp kết quả và bằng chứng"]
    D --> E["Rà soát defect và phạm vi chưa kiểm tra"]
    E --> F["Đánh giá rủi ro còn tồn tại"]
    F --> G["Lập khuyến nghị và xác định người quyết định"]
    G --> H{"Đã có quyết định?"}
    H -->|Cần bổ sung| I["Bổ sung kiểm thử hoặc thông tin"]
    I --> C
    H -->|Có| J["Bàn giao và ghi nhận chấp thuận"]
    J --> K["Theo dõi hành động và điều kiện xem xét lại"]
~~~

Bàn giao nên có bước xác nhận tiếp nhận. Nếu người nhận chưa hiểu rủi ro hoặc chưa có người nhận trách nhiệm, việc gửi báo cáo chưa hoàn tất mục tiêu bàn giao. Với vấn đề nghiêm trọng, nên trao đổi trực tiếp và lưu lại quyết định sau cuộc họp.

## Ví dụ: bàn giao kiểm thử cho chức năng thanh toán

Giả sử nhóm chuẩn bị phát hành một phiên bản có thay đổi luồng thanh toán. Đợt kiểm thử bao gồm kiểm thử chức năng, tích hợp với môi trường giả lập của nhà cung cấp, hồi quy đơn hàng và kiểm tra xử lý yêu cầu gửi lại. Các kiểm thử trong phạm vi đã chạy đều đạt, ngoại trừ một số tình huống tải cao chưa thực hiện được vì môi trường thử nghiệm không có đủ năng lực mô phỏng.

Nếu báo cáo chỉ ghi “Tất cả test đạt” thì người nhận có thể hiểu nhầm rằng luồng thanh toán đã được kiểm tra trong mọi điều kiện. Báo cáo bàn giao cần nói rõ:

- Build và revision nào đã được kiểm tra.
- Các luồng thanh toán, hoàn tiền và cập nhật trạng thái nào đã được chạy.
- Kiểm thử chỉ dùng môi trường giả lập của nhà cung cấp.
- Tình huống tải cao chưa được thực hiện và lý do.
- Có hay không defect đã xác nhận liên quan đến thanh toán.
- Biện pháp hiện có như mã giao dịch idempotency, cảnh báo giao dịch trùng và khả năng đối soát.
- Người phụ trách đánh giá tải, người vận hành theo dõi giao dịch và người có thẩm quyền chấp nhận rủi ro.

Ví dụ một mục trong risk register:

| Trường | Nội dung minh họa |
|---|---|
| Risk ID | RISK-PAY-07 |
| Mô tả | Do chưa kiểm thử được tải đồng thời cao với nhà cung cấp thật, có khả năng phát sinh chậm phản hồi hoặc gửi lại yêu cầu trong giờ cao điểm, gây trạng thái thanh toán không đồng nhất |
| Khả năng | Trung bình; dựa trên giới hạn môi trường và đặc điểm timeout của tích hợp |
| Tác động | Cao; có thể khiến người dùng thấy trạng thái đơn hàng không chính xác hoặc cần đối soát |
| Biện pháp hiện tại | Dùng mã idempotency, ghi log mã giao dịch, cảnh báo trạng thái chờ kéo dài và quy trình đối soát |
| Hành động tiếp theo | Thực hiện kiểm thử tải trong môi trường được nhà cung cấp hỗ trợ; rà soát dashboard và quy trình xử lý giao dịch chờ |
| Chủ sở hữu | Người phụ trách tích hợp thanh toán |
| Hạn xem xét | Trước đợt tăng lưu lượng tiếp theo hoặc theo mốc được nhóm phát hành thống nhất |
| Trạng thái | Đang xử lý |

Từ thông tin này, người có thẩm quyền có thể quyết định phát hành có điều kiện nếu chính sách cho phép, giới hạn lưu lượng ban đầu, tăng giám sát và yêu cầu hoàn tất kiểm thử bổ sung trước một mốc cụ thể. Nếu tác động vượt ngưỡng chấp nhận hoặc biện pháp hiện tại chưa đủ, quyết định phù hợp có thể là tạm dừng phát hành. Nhóm kiểm thử cung cấp bằng chứng và khuyến nghị; người có thẩm quyền chịu trách nhiệm cho quyết định chấp nhận rủi ro.

## Mẫu báo cáo bàn giao có thể sử dụng

Mẫu dưới đây có thể được điều chỉnh theo quy trình của dự án. Những trường không áp dụng nên ghi “Không áp dụng” kèm lý do, thay vì để trống khiến người đọc không biết thông tin bị bỏ sót hay không tồn tại.

~~~text
BÁO CÁO BÀN GIAO KẾT QUẢ KIỂM THỬ

1. Nhận diện
   Sản phẩm / tính năng:
   Mã đợt kiểm thử:
   Build / commit / revision:
   Môi trường và cấu hình:
   Thời gian thực thi:
   Người lập báo cáo:
   Người nhận:

2. Phạm vi
   Yêu cầu / chức năng đã kiểm tra:
   Loại kiểm thử:
   Nền tảng / thiết bị:
   Ngoài phạm vi:

3. Tiêu chí thoát
   Tiêu chí:
   Kết quả đối chiếu:
   Ngoại lệ được phê duyệt:

4. Kết quả
   Tổng số test:
   Passed:
   Failed:
   Blocked:
   Skipped:
   Not run:
   Nhận xét chính:

5. Defect đang mở
   Mã / mô tả / mức độ / trạng thái / chủ sở hữu / liên kết:

6. Giới hạn và rủi ro còn tồn tại
   Risk ID:
   Mô tả và nguồn:
   Khả năng / tác động:
   Biện pháp hiện tại:
   Hành động tiếp theo:
   Chủ sở hữu:
   Người chấp nhận (nếu có):
   Hạn xem xét:

7. Bằng chứng
   Báo cáo test:
   Log / artifact:
   Pipeline / build:
   Defect / yêu cầu liên quan:

8. Khuyến nghị và quyết định
   Khuyến nghị kiểm thử:
   Điều kiện cần hoàn tất:
   Quyết định:
   Người quyết định:
   Thời điểm:
   Điều kiện xem xét lại:

9. Xác nhận bàn giao
   Người bàn giao:
   Người tiếp nhận:
   Thời điểm tiếp nhận:
   Hành động tiếp theo và người phụ trách:
~~~

Mẫu này là cấu trúc tham khảo. Nhóm nên dùng một nguồn lưu trữ thống nhất cho báo cáo, defect và risk register, đồng thời liên kết bằng mã định danh để tránh mỗi tài liệu chứa một phiên bản thông tin khác nhau.

## Theo dõi rủi ro sau khi bàn giao

Rủi ro không kết thúc tại thời điểm báo cáo được gửi. Điều kiện vận hành có thể thay đổi, dữ liệu thực tế có thể khác dữ liệu thử nghiệm và một biện pháp kiểm soát có thể mất hiệu quả theo thời gian. Vì vậy, mỗi rủi ro còn mở cần có sự kiện hoặc thời điểm kích hoạt việc xem xét lại.

Các thời điểm nên đánh giá lại gồm:

- Trước khi triển khai lên môi trường có mức ảnh hưởng cao hơn.
- Khi có thay đổi mã, cấu hình, kiến trúc hoặc nhà cung cấp.
- Khi lưu lượng hoặc quy mô dữ liệu vượt giả định ban đầu.
- Khi phát hiện defect mới hoặc sự cố liên quan.
- Khi biện pháp giảm thiểu không còn hoạt động hoặc có cảnh báo bất thường.
- Khi đến hạn xử lý hoặc hạn chấp nhận rủi ro.

Sau phát hành, dữ liệu giám sát, phản hồi người dùng, sự cố và kết quả đối soát có thể cung cấp bằng chứng mới. Nhóm cần cập nhật risk register và liên kết với defect hoặc incident tương ứng. Nếu rủi ro đã được xử lý, ghi lại bằng chứng xác nhận trước khi đóng; nếu mức rủi ro tăng, chuyển cấp theo quy trình quản trị.

Việc chấp nhận rủi ro nên có giới hạn thời gian hoặc điều kiện kết thúc khi phù hợp. Một quyết định tạm chấp nhận để phát hành có kiểm soát không nên tự động trở thành chấp nhận vĩnh viễn.

## Những sai sót thường gặp khi bàn giao

- **Chỉ gửi tỷ lệ test đạt:** người nhận không biết phạm vi, mẫu số, test bị bỏ qua và các luồng chưa được kiểm tra.
- **Không ghi build và môi trường:** kết quả không thể đối chiếu với phiên bản đang được xem xét phát hành.
- **Gộp defect với rủi ro:** vấn đề đã quan sát bị mô tả mơ hồ, hoặc khả năng chưa được xác minh bị báo như lỗi chắc chắn.
- **Ẩn test bị chặn hoặc bỏ qua:** tạo cảm giác phạm vi kiểm thử đầy đủ hơn thực tế.
- **Liệt kê rủi ro nhưng không có chủ sở hữu:** không ai chịu trách nhiệm cập nhật và theo dõi hành động.
- **Chấp nhận rủi ro không đúng thẩm quyền:** người thực hiện kiểm thử vô tình đưa ra quyết định kinh doanh hoặc vận hành vượt quyền hạn.
- **Không lưu bằng chứng:** người nhận không thể xác minh kết luận hoặc điều tra khi có vấn đề.
- **Không cập nhật sau thay đổi:** báo cáo cũ được dùng để đánh giá một build hoặc cấu hình khác.
- **Đóng rủi ro chỉ vì đã phát hành:** phát hành thành công không chứng minh rủi ro đã được loại bỏ.

Để tránh các sai sót này, hãy kiểm tra tính đầy đủ của báo cáo, yêu cầu người nhận xác nhận các vấn đề quan trọng và duy trì risk register cùng defect đến khi có bằng chứng đóng hoặc quyết định mới.

## Checklist trước khi kết thúc bàn giao

- [ ] Build, revision, môi trường và cấu hình được nhận diện chính xác.
- [ ] Phạm vi đã kiểm tra và ngoài phạm vi được nêu rõ.
- [ ] Tiêu chí thoát được đối chiếu và ngoại lệ có người chấp thuận.
- [ ] Số liệu test phân biệt Passed, Failed, Blocked, Skipped và Not run.
- [ ] Defect quan trọng có trạng thái, mức độ, chủ sở hữu và bằng chứng.
- [ ] Giới hạn kiểm thử và rủi ro còn tồn tại được phân biệt rõ.
- [ ] Mỗi rủi ro có mô tả, đánh giá, biện pháp, chủ sở hữu và hạn xem xét.
- [ ] Rủi ro cần chấp nhận đã được chuyển đến đúng người có thẩm quyền.
- [ ] Báo cáo liên kết đến log, artifact, pipeline và tài liệu liên quan.
- [ ] Khuyến nghị và điều kiện tiếp tục hoặc tạm dừng được trình bày rõ.
- [ ] Người nhận đã xác nhận tiếp nhận và hiểu hành động tiếp theo.
- [ ] Có kế hoạch cập nhật rủi ro khi phát sinh thay đổi hoặc bằng chứng mới.

## Kết luận

Bàn giao kết quả kiểm thử là quá trình chuyển giao bằng chứng, giới hạn và trách nhiệm ra quyết định. Báo cáo cần chỉ rõ phạm vi, build, môi trường, trạng thái test, defect và nơi lưu artifact. Những điều chưa được xác minh phải được ghi nhận như giới hạn kiểm thử; các hậu quả có thể xảy ra cần được đánh giá và theo dõi như rủi ro còn tồn tại. Khi mỗi rủi ro có chủ sở hữu, biện pháp, người chấp nhận đúng thẩm quyền và thời điểm xem xét lại, tổ chức có thể đưa ra quyết định phát hành minh bạch và tiếp tục quản lý rủi ro sau khi bàn giao.
