# Kiểm tra yêu cầu phi chức năng và khả năng đo lường

Một yêu cầu như “hệ thống phải nhanh, ổn định và an toàn” thể hiện mong muốn hợp lý nhưng chưa cho nhóm triển khai biết phải xây dựng đến mức nào, chưa cho kiểm thử biết phải đo gì và chưa cho người có thẩm quyền biết khi nào có thể nghiệm thu. BA cần chuyển các mong muốn đó thành những điều kiện chất lượng có phạm vi, phép đo và cách ra quyết định rõ ràng.

Trong chương **Thẩm định yêu cầu**, kiểm tra khả năng đo lường không chỉ là thêm một con số vào câu chữ. Một con số vẫn có thể gây hiểu lầm nếu thiếu mẫu số, tải vận hành, mốc bắt đầu, cửa sổ quan sát hoặc quy tắc xử lý lỗi. Bài học này trình bày cách rà soát yêu cầu phi chức năng, phát hiện điểm chưa thể kiểm chứng và chuẩn bị bằng chứng để xác nhận yêu cầu phù hợp với nhu cầu kinh doanh.

Các tình huống, ngưỡng và bộ số liệu bổ sung trong bài đều là **giả lập phục vụ học tập**. Quy tắc xử lý phiếu tại mục 5 là dữ kiện tình huống được cung cấp; các mục tiêu hiệu năng, tính sẵn sàng và bảo mật minh họa cần được người có trách nhiệm xác nhận trước khi sử dụng cho một dự án thực tế.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt hành vi chức năng, thuộc tính chất lượng, ràng buộc giải pháp và chỉ số kết quả kinh doanh.
- Nhận ra một yêu cầu có vẻ định lượng nhưng vẫn chưa đủ điều kiện nghiệm thu.
- Đặc tả chỉ số, nguồn dữ liệu, điều kiện đo, ngưỡng đạt và trách nhiệm đánh giá.
- Đọc kết quả đo mà không loại bỏ lỗi, nhầm mẫu số hoặc dùng số trung bình để che khuất nhóm người dùng bị ảnh hưởng.
- Ghi nhận quyết định đạt, chưa đạt hoặc chưa đủ bằng chứng cùng giới hạn của kết luận.

BA không cần tự thực hiện mọi phép thử kỹ thuật. BA cần làm rõ vì sao thuộc tính chất lượng cần thiết, ai chịu ảnh hưởng, tiêu chí nào được chấp nhận và bằng chứng nào đủ để đưa ra quyết định. Nhóm kỹ thuật, kiểm thử, vận hành và người sử dụng cùng cung cấp thông tin cho quá trình này.

## 2. Phân biệt bốn loại phát biểu thường bị trộn lẫn

| Loại phát biểu | Câu hỏi chính | Ví dụ trong quy trình duyệt phiếu |
|---|---|---|
| Yêu cầu chức năng | Hệ thống phải làm gì trong điều kiện nào? | Phiếu đủ điều kiện có số tiền từ 20 triệu đồng được chuyển đến cấp giám đốc |
| Yêu cầu phi chức năng | Hành vi hoặc dịch vụ phải đạt chất lượng nào? | Thao tác gửi phiếu vào hàng đợi phải đáp ứng ngưỡng thời gian phản hồi dưới tải đã xác định |
| Ràng buộc giải pháp | Những giới hạn nào phải tuân thủ khi thiết kế? | Phải sử dụng nền tảng định danh đã được tổ chức lựa chọn, nếu đây là một quyết định có hiệu lực |
| Chỉ số kết quả nghiệp vụ | Thay đổi có cải thiện hoạt động kinh doanh không? | Thời gian từ lúc phiếu vào hàng đợi đến lúc người duyệt bắt đầu xử lý giảm trong nhóm được quan sát |

Ranh giới giữa chức năng và chất lượng không phải lúc nào cũng tuyệt đối. Kiểm soát phân quyền vừa có hành vi cụ thể “từ chối một người không có quyền”, vừa bảo vệ thuộc tính bảo mật. Không cần tranh luận quá lâu để gắn nhãn duy nhất; cần bảo đảm trách nhiệm, điều kiện kiểm tra và bằng chứng không bị bỏ sót.

Một chỉ số nghiệp vụ cũng có thể trở thành tiêu chí nghiệm thu ở cấp quy trình, nhưng BA phải ghi rõ đối tượng chịu trách nhiệm và phạm vi ảnh hưởng. Thời gian chờ người duyệt phụ thuộc vào nhân sự, lịch làm việc, phân công và hệ thống. Không nên biến toàn bộ thời gian đó thành cam kết hiệu năng của một API.

Ví dụ: API trả kết quả trong một giây nhưng phiếu nằm trong hàng đợi hai giờ. Hệ thống có thể đáp ứng yêu cầu phản hồi trong điều kiện đã đo, trong khi mục tiêu giảm thời gian chờ vẫn chưa đạt. Hai kết luận này có thể đồng thời đúng.

## 3. Một yêu cầu đo được cần những thành phần nào?

Có thể dùng cấu trúc sau để thẩm định:

> Với **đối tượng/phạm vi**, khi hoạt động trong **điều kiện đã xác định**, thuộc tính **chất lượng** được đánh giá bằng **chỉ số và công thức** trong **cửa sổ đo**, phải đạt **ngưỡng**; bằng chứng lấy từ **nguồn và phương pháp**, do **vai trò có thẩm quyền** xem xét theo **quy tắc kết luận**.

Cấu trúc này không buộc mọi câu yêu cầu phải dài một đoạn. Câu yêu cầu có thể ngắn và dẫn đến một hồ sơ đo đã được quản lý phiên bản. Tuy nhiên, những thông tin cần để tái lập phép đo phải tồn tại và được liên kết rõ ràng.

| Thành phần | Cần làm rõ | Dấu hiệu còn thiếu |
|---|---|---|
| Nhu cầu và người chịu ảnh hưởng | Chất lượng này bảo vệ công việc, quyền lợi hoặc quyết định nào? | “Vì hệ thống nào cũng cần” |
| Phạm vi | Chức năng, kênh truy cập, nhóm người dùng, dữ liệu và khung giờ nào? | “Mọi thao tác” nhưng chỉ đo một màn hình |
| Điều kiện | Tải, dung lượng dữ liệu, trạng thái phụ thuộc, môi trường, thiết bị và mạng | “Trong điều kiện bình thường” chưa được định nghĩa |
| Chỉ số | Đại lượng, đơn vị, công thức, tử số, mẫu số và cách tổng hợp | Chỉ ghi “tỷ lệ lỗi” |
| Mốc thời gian | Bắt đầu/kết thúc lúc nào; đồng hồ nào; có tính chờ và thử lại không? | Một đội tính từ lúc bấm nút, đội khác từ lúc API nhận yêu cầu |
| Ngưỡng | Giá trị, chiều so sánh, khoảng thời gian và điều kiện đạt | “Khoảng hai giây”, không rõ là trung bình hay từng lần |
| Phương pháp | Kịch bản, công cụ hoặc cách quan sát, tập dữ liệu, số mẫu | Chỉ có ảnh chụp một lần chạy |
| Xử lý ngoại lệ | Lỗi, timeout, dữ liệu thiếu, bảo trì, mẫu số bằng không | Loại các lần chậm mà không có quy tắc được chốt trước |
| Bằng chứng và quyết định | Ai cung cấp, ai đánh giá, phiên bản nào, giữ ở đâu? | “QA xác nhận” nhưng không có người duyệt tiêu chí |

Không phải thuộc tính nào cũng cần quy về tỷ lệ phần trăm. Một điều kiện “tất cả thao tác thay đổi người duyệt đều phải có dấu vết kiểm toán với các trường bắt buộc” có thể kiểm chứng bằng danh sách sự kiện và tập ca kiểm tra. Ép một yêu cầu dạng bất biến thành điểm trung bình có thể làm giảm ý nghĩa của nó.

## 4. Từ ngữ cần phân biệt khi rà soát

**Chỉ số** là đại lượng được quan sát, chẳng hạn thời gian phản hồi hoặc tỷ lệ giao dịch trả kết quả thành công. **Mục tiêu** là mức mong muốn của chỉ số trong một phạm vi. **Ngưỡng nghiệm thu** là điều kiện đã được thống nhất để ra quyết định trong một hoạt động nghiệm thu cụ thể.

**Giới hạn tuyệt đối** như “không cho phép tài khoản ngoài phạm vi được phê duyệt thực hiện thao tác duyệt” không nên bị làm yếu thành “đúng trong 99% ca”. Với một tập kiểm thử bảo mật, có thể yêu cầu mọi ca đã liệt kê đều đạt; kết quả đó chỉ chứng minh phạm vi ca và điều kiện đã thử, không chứng minh rằng mọi hình thức tấn công đều đã bị loại trừ.

**Cam kết dịch vụ** cần có phạm vi, trách nhiệm và cách xử lý khi vi phạm do các bên có thẩm quyền thống nhất. Một kết quả thử nghiệm nội bộ không tự trở thành cam kết dịch vụ với người sử dụng hoặc khách hàng.

**Tiêu chí nghiệm thu** mô tả điều kiện để chấp nhận. **Ca kiểm thử** mô tả cách tạo điều kiện, thao tác và quan sát kết quả. **Kết quả đo** là bằng chứng của một lần thực hiện. Ba phần này liên kết với nhau nhưng không thay thế nhau.

Ví dụ:

- Tiêu chí: với hồ sơ tải được chốt, p95 thời gian phản hồi không vượt quá hai giây và tỷ lệ thành công ít nhất 99,5%.
- Ca thử: chạy tải đã định, gửi dữ liệu hợp lệ và thu thập mọi lần gọi thuộc cửa sổ đo.
- Kết quả: p95 bằng 2,20 giây, thành công 99%; tiêu chí này chưa đạt trong lần chạy đó.

Không sửa ngưỡng sau khi nhìn thấy kết quả để biến một lần chạy chưa đạt thành đạt. Nếu nhu cầu hoặc điều kiện thay đổi, lập một phiên bản tiêu chí mới và nêu lý do; giữ kết luận của phiên bản cũ cùng bằng chứng tương ứng.

## 5. Tình huống xuyên suốt: chất lượng của quy trình duyệt phiếu

Tình huống nghiệp vụ sử dụng đồng Việt Nam và có thứ tự xử lý bắt buộc:

1. Kiểm tra số tiền là **số nguyên dương**. Không tự làm tròn một số thập phân để biến nó thành dữ liệu hợp lệ.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Chỉ với phiếu có số tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ 20.000.000 đồng do giám đốc duyệt.

| Số tiền | Chứng từ | Kết quả kỳ vọng theo dữ kiện tình huống |
|---:|---|---|
| 0 | Đủ | Không hợp lệ về số tiền; không chuyển sang chọn cấp duyệt |
| -1 | Đủ | Không hợp lệ về số tiền |
| 1,5 | Đủ | Không hợp lệ vì không phải số nguyên |
| 19.999.999 | Thiếu | Trả bổ sung; chưa chọn hoặc tạo cấp duyệt |
| 19.999.999 | Đủ | Chọn cấp trưởng bộ phận |
| 20.000.000 | Đủ | Chọn cấp giám đốc |

Các dấu chấm trong 19.999.999 và 20.000.000 là dấu tách hàng nghìn; 1,5 biểu diễn số thập phân trong bảng. Việc giao diện hỗ trợ định dạng nhập nào cần được đặc tả riêng để không nhầm chuỗi nhập với giá trị tiền đã được chuẩn hóa.

Việc chọn đúng cấp không có nghĩa là một cá nhân bất kỳ thuộc cấp đó đều có quyền duyệt mọi phiếu. Danh tính người duyệt, phạm vi đơn vị, tình trạng ủy quyền và thời điểm hiệu lực cần có quy tắc được người có thẩm quyền xác nhận. Bài học không tự bổ sung quy tắc ủy quyền như thể đã có trong dữ kiện.

Quy trình này tạo ra nhiều nhu cầu chất lượng: người lập phiếu cần phản hồi rõ ràng; người duyệt cần tiếp cận phiếu thuộc trách nhiệm; người vận hành cần phát hiện sự cố; người kiểm soát cần truy lại việc phân công và thay đổi. BA xuất phát từ các công việc đó để làm rõ yêu cầu phi chức năng.

Các tình huống hoàn tiền, so sánh CRM, lựa chọn nhà cung cấp và sự kiện API giao hàng là những ca độc lập trong bối cảnh học tập. Không dùng số liệu của chúng để tính chỉ số hoặc kết luận cho quy trình duyệt phiếu này.

## 6. Chốt định nghĩa trước khi đo

### 6.1. Thời gian phản hồi của hệ thống

Một phép đo API có thể lấy mốc từ lúc máy khách bắt đầu gửi yêu cầu đến lúc nhận xong phản hồi. Một phép đo trải nghiệm giao diện có thể lấy mốc từ thao tác của người dùng đến khi nội dung cần thiết hiển thị và có thể sử dụng. Hai phép đo có phạm vi khác nhau; không thể thay tên chỉ số để coi chúng là tương đương.

Trong bài này, mẫu yêu cầu hiệu năng tại mục 8 đo **từ máy khách thử nghiệm gửi yêu cầu API đến khi nhận đầy đủ phản hồi**, tính cả thời gian truyền trong môi trường thử đã chốt. Phép đo đó không bao gồm thời gian người dùng chuẩn bị dữ liệu hoặc thời gian trình duyệt dựng màn hình. Nếu cần nghiệm thu trải nghiệm màn hình, phải bổ sung phép đo phù hợp.

### 6.2. Thời gian chờ xử lý nghiệp vụ

Với phiếu đủ điều kiện đã vào hàng đợi:

    Thời gian chờ = thời điểm người duyệt thực sự bắt đầu xem xét
                     − thời điểm phân công ban đầu vào hàng đợi

Mốc bắt đầu xem xét phải được định nghĩa bằng một sự kiện nghiệp vụ có thể ghi nhận đáng tin cậy. Chỉ mở trang danh sách hoặc tải nền một bản ghi không tự chứng minh người duyệt đã bắt đầu xử lý. Thời điểm hoàn tất cũng không được thay cho thời điểm bắt đầu xem xét.

Nếu phân công sai rồi sửa lại, giữ mốc phân công ban đầu để tránh “xóa” thời gian chờ đã phát sinh. Nếu một phiếu chưa bắt đầu được xem xét tại thời điểm chốt, nó chưa có thời gian chờ hoàn chỉnh; phải báo số lượng và tuổi chờ hiện tại của nhóm này. Không ghi chúng thành không phút và không loại im lặng khỏi báo cáo.

Nếu đã bắt đầu xem xét nhưng thiếu dấu thời gian, đó là trường hợp thiếu dữ liệu. Không tự chuyển nó thành “chưa bắt đầu” hay lấy một mốc thay thế chưa được thống nhất. Thời gian bổ sung chứng từ trước khi phiếu đủ điều kiện vào hàng đợi được đo riêng nếu cần đánh giá toàn bộ hành trình.

### 6.3. Tỷ lệ sai cấp duyệt

Một định nghĩa phục vụ tình huống:

    Tỷ lệ sai cấp duyệt ban đầu = số phiếu đủ điều kiện được phân công sai cấp lần đầu
                                 / số phiếu đủ điều kiện đã được phân công lần đầu

Đếm theo **mã phiếu duy nhất** trong cùng nhóm và cửa sổ quan sát. Phiếu có số tiền không hợp lệ hoặc thiếu chứng từ mà vẫn được phân công là lỗi kiểm soát đầu vào, cần báo riêng. Không đưa chúng vào mẫu số các phiếu đủ điều kiện để làm loãng tỷ lệ sai cấp.

Việc sửa lại cấp duyệt không làm biến mất lỗi phân công ban đầu. Nếu mẫu số bằng không, chỉ số chưa xác định; không báo 0% như thể không có lỗi trên một nhóm đã được xử lý.

### 6.4. Vì sao phải phân biệt?

Tỷ lệ sai cấp và thời gian chờ giúp kiểm tra chất lượng kết quả nghiệp vụ. Chúng không thay thế các yêu cầu về độ trễ API, khả năng truy cập dịch vụ hoặc phân quyền. Ngược lại, API nhanh và dịch vụ ít gián đoạn không chứng minh quy tắc chọn cấp đã đúng.

Một bảng nghiệm thu nên liên kết những lớp bằng chứng này thay vì gom chúng thành một điểm “chất lượng hệ thống”. Đạt ở một lớp không bù trừ cho vi phạm bắt buộc ở lớp khác.

## 7. Chọn thuộc tính chất lượng theo nhu cầu

Bảng sau là các **hướng rà soát**, không phải danh sách mọi dự án đều phải áp dụng nguyên xi.

| Nhu cầu trong tình huống | Thuộc tính cần làm rõ | Phép kiểm tra gợi ý | Điều dễ bỏ sót |
|---|---|---|---|
| Người lập biết việc gửi phiếu đã hoàn tất hay chưa | Hiệu năng và phản hồi đáng tin cậy | Độ trễ, tỷ lệ trả kết quả hợp lệ, thông điệp khi timeout | Phản hồi nhanh nhưng sai cấp hoặc chưa lưu bền vững |
| Người duyệt làm việc được trong khung giờ cần thiết | Tính sẵn sàng | Quan sát các thao tác cốt lõi theo thời gian | Trang đăng nhập hoạt động nhưng không mở được phiếu |
| Người ngoài phạm vi không được duyệt | Bảo mật và phân quyền | Thử trực tiếp thao tác ở máy chủ với các vai trò và phạm vi | Chỉ ẩn nút trên giao diện |
| Có thể giải thích một lần đổi người duyệt | Khả năng kiểm toán | Đối chiếu trạng thái với chuỗi sự kiện và trường bắt buộc | Ghi đè giá trị cũ hoặc dùng tài khoản dùng chung |
| Không mất thông tin đã xác nhận khi có sự cố | Độ tin cậy và khả năng phục hồi | Tình huống lỗi được kiểm soát, đối soát trước/sau | Chỉ kiểm tra hệ thống “khởi động lại được” |
| Người dùng nhận biết thiếu chứng từ và cách bổ sung | Khả năng sử dụng | Người dùng đại diện thực hiện tác vụ có tiêu chí quan sát | Hỏi “có hài lòng không” thay cho quan sát hoàn thành |
| Người dùng cần công nghệ hỗ trợ vẫn hoàn thành tác vụ | Khả năng tiếp cận | Kịch bản bàn phím/công nghệ hỗ trợ trong phạm vi đã chọn | Chỉ đánh giá màu sắc bằng cảm giác |
| Vận hành biết đang có lỗi và tìm được phiếu bị ảnh hưởng | Khả năng quan sát | Phát hiện, cảnh báo, liên kết sự kiện với mã phiếu | Cảnh báo không có người nhận hoặc không phân biệt mức độ |
| Quy tắc ngưỡng tiền thay đổi có kiểm soát | Khả năng bảo trì và thay đổi | Thử quy trình thay đổi, phiên bản và hồi quy ở biên | Chỉ tuyên bố “cấu hình được” mà không có người quản lý |

Ngưỡng của từng thuộc tính cần xuất phát từ hậu quả và nhu cầu thực tế. Không mặc định lấy một con số quen thuộc như 99,9%, hai giây hoặc không mất dữ liệu để điền vào mọi hồ sơ. Một mục tiêu quá yếu có thể không giải quyết vấn đề; một mục tiêu quá cao có thể tạo chi phí mà người có thẩm quyền chưa chấp nhận.

## 8. Đặc tả mẫu: hiệu năng phải đi cùng kết quả đúng

### 8.1. Câu ban đầu

> Hệ thống gửi phiếu nhanh và không bị lỗi khi nhiều người dùng.

Chưa thể nghiệm thu vì chưa rõ thao tác nào, “nhiều” là bao nhiêu, phản hồi nào được tính thành công, cửa sổ nào được đo hoặc mức nào là đạt.

### 8.2. Hồ sơ minh họa PERF-01

**Toàn bộ cấu hình, ngưỡng và dữ kiện tải dưới đây là giả định học tập.** Chúng minh họa mức cụ thể cần có, không phải khuyến nghị cấu hình vận hành.

| Trường | Nội dung minh họa |
|---|---|
| Mục đích | Người lập nhận được kết quả đáng tin cậy khi đưa một phiếu đủ điều kiện vào hàng đợi |
| Phạm vi | API gửi phiếu; chứng từ đã tải lên và hợp lệ trước khi đo; không bao gồm tải tệp và dựng màn hình |
| Dữ liệu | 200 mã phiếu khác nhau, số tiền nguyên dương, chứng từ đầy đủ; có cả hai phía và đúng tại ngưỡng 20.000.000 đồng; kết quả cấp duyệt kỳ vọng đã chuẩn bị |
| Dung lượng nền | 50.000 phiếu có sẵn, trong đó 10.000 phiếu ở các hàng đợi; phân bố đơn vị và quyền truy cập nằm trong bộ dữ liệu thử được lưu phiên bản |
| Tải đo | 50 phiên đăng nhập đồng thời; 20 lần gửi phiếu/phút trong 10 phút, tổng 200 lần; tải đọc nền năm lần xem danh sách/giây theo cùng kịch bản đã chốt |
| Chuẩn bị | Làm nóng 10 phút trước cửa sổ đo; giai đoạn này được ghi riêng, không tính vào 200 lần gửi |
| Môi trường | Một môi trường thử được lưu hồ sơ về phiên bản ứng dụng, cấu hình máy chủ/cơ sở dữ liệu, sơ đồ phụ thuộc và điều kiện mạng trước khi chạy; thiếu hồ sơ này thì tiêu chí chưa sẵn sàng để thực thi |
| Đồng hồ | Một máy khách tải ghi thời gian bắt đầu gửi và thời gian nhận đầy đủ phản hồi bằng cùng nguồn đo thời lượng; không lấy hiệu hai đồng hồ chưa đồng bộ |
| Timeout | Mười giây cho mỗi lần gửi; khi hết hạn ghi là timeout với thời lượng quan sát mười giây; không tự thử lại trong phép đo này |
| Thành công | Nhận phản hồi hợp lệ, mã phiếu đúng và cấp duyệt đúng với dữ kiện đã chuẩn bị; xác nhận lưu và đối soát trạng thái theo kịch bản, không chỉ nhìn mã HTTP |
| Ngưỡng | p95 thời gian quan sát của mọi lần gửi thuộc cửa sổ đo không vượt hai giây; đồng thời tỷ lệ thành công ít nhất 99,5% |
| Cách tính p95 | Sắp tăng các thời lượng quan sát; lấy phần tử ở vị trí làm tròn lên của 0,95 × N, vị trí bắt đầu từ một; mọi timeout vẫn nằm trong N |
| Kết luận | Hai ngưỡng phải đồng thời đạt; lỗi sai cấp còn phải được xử lý theo tiêu chí chức năng, không được bỏ qua vì tỷ lệ hiệu năng đạt |
| Bằng chứng | Cấu hình chạy, kịch bản, phiên bản dữ liệu, log từng lần gọi, kết quả đối soát và báo cáo có khả năng tính lại |

Phần môi trường trong mẫu nêu rõ một điều kiện cần hoàn thiện. Chưa có hồ sơ cấu hình thực thì không được gắn nhãn “sẵn sàng kiểm thử” chỉ vì các ô khác đã có số. BA cần quản lý phần thiếu đó như một mục cần quyết định, kèm người chịu trách nhiệm và thời hạn.

Các thời lượng timeout là **thời gian quan sát bị chặn tại mốc timeout**, không phải thời gian hoàn tất thực của máy chủ. Một timeout không tự chứng minh giao dịch chưa được ghi. Kịch bản đối soát phải xác định trạng thái cuối của phiếu; người dùng và hệ thống không nên tự gửi lại mù quáng khi chưa biết kết quả lần trước.

### 8.3. Tại sao không chỉ dùng số trung bình?

Số trung bình có thể hữu ích để mô tả nhưng không cho biết đầy đủ mức chậm mà một phần người dùng gặp phải. Một nhóm nhỏ rất chậm hoặc nhiều lần timeout có thể bị che khuất nếu báo cáo chỉ tính các lần thành công.

p95 cũng không thay thế mọi chỉ số khác. Phân vị này có thể đạt trong khi một số lần vẫn rất chậm; nó không xác nhận kết quả nghiệp vụ đúng. Vì thế, hồ sơ cần chốt đồng thời cách tính, tỷ lệ thành công và điều kiện xử lý lỗi. Nếu nhu cầu có một giới hạn cứng cho mọi lần xử lý, phải đặc tả thêm giới hạn đó và cách xử lý khi vượt, không suy ra từ p95.

Một lần chạy với 200 lần gửi chỉ cho bằng chứng về lần chạy và điều kiện đã ghi. Nó không bảo đảm rằng mọi giờ trong tháng, mọi kiểu mạng hoặc mọi mức dung lượng đều đáp ứng. Kế hoạch kiểm chứng cần tương xứng với phạm vi kết luận mong muốn.

## 9. Đặc tả mẫu: tính sẵn sàng có phạm vi

Câu “dịch vụ sẵn sàng 99,8%” thiếu nhiều thông tin. Dịch vụ nào, trong khung giờ nào, thao tác nào phải dùng được, bảo trì có được trừ ra không và đo bằng cách nào?

**Mẫu giả lập AVAIL-01**:

- Phạm vi tháng quan sát có 20 ngày làm việc đã liệt kê, từ 08:00 đến 16:00 mỗi ngày theo múi giờ nghiệp vụ đã chốt; tổng cộng 160 giờ, tương ứng 9.600 ô thời gian một phút.
- Với mỗi ô, phép kiểm tra tổng hợp phải thực hiện được cả mở danh sách phiếu thuộc quyền và gửi một phiếu thử đủ điều kiện vào hàng đợi. Tập tài khoản/dữ liệu thử, timeout và cách dọn dữ liệu thử được chốt trong kịch bản.
- Ô một phút chỉ được xem là sẵn sàng khi cả hai thao tác đều đạt tiêu chí của phép kiểm tra trong ô đó. Cách lấy mẫu một phút là độ phân giải của chỉ số; không gọi nó là thời gian gián đoạn liên tục được đo chính xác đến từng giây.
- Thời gian bảo trì nằm trong khung giờ đã cam kết vẫn tính vào các ô không sẵn sàng. Không tự loại sau khi sự cố xảy ra.
- Ngưỡng của chỉ số quan sát theo ô là ít nhất 99,8% trong cửa sổ tháng đó.
- Nếu thiếu kết quả giám sát, ghi số ô chưa biết và điều tra; không tự xem chúng là sẵn sàng. Quy tắc chấp nhận dữ liệu thiếu phải được chốt trước khi dùng chỉ số làm căn cứ nghiệm thu.

Công thức khi các ô đều có kết quả xác định:

    Tính sẵn sàng quan sát = số ô một phút sẵn sàng / tổng số ô một phút thuộc phạm vi

Trong trường hợp sự cố ảnh hưởng một phần người dùng, cần kiểm tra phép đo có nhìn thấy nhóm đó không. Một phép kiểm tra chỉ dùng tài khoản của một đơn vị không đại diện đương nhiên cho mọi đơn vị. Nếu phạm vi cam kết bao gồm nhiều nhóm, thiết kế điểm đo và quy tắc tổng hợp phải bao phủ phạm vi đó.

Chọn cách gộp sai có thể che khuất vấn đề: trung bình tính sẵn sàng của hai chức năng có thể cao dù chức năng gửi phiếu không dùng được vào giờ cần thiết. Mẫu này yêu cầu cả hai thao tác cốt lõi cùng đạt trong mỗi ô; một dự án khác có thể cần chỉ số riêng cho từng hành trình và từng nhóm người dùng.

## 10. Đặc tả bảo mật và khả năng kiểm toán bằng hành vi quan sát được

### 10.1. Phân quyền phải được kiểm tra ở nơi thực thi

Câu “chỉ người có quyền mới được duyệt” còn thiếu định nghĩa quyền. BA cần cùng người quản lý nghiệp vụ xác nhận ít nhất:

- Hành động nào cần bảo vệ: xem, sửa, phân công, đổi người duyệt, bắt đầu xử lý, quyết định duyệt hoặc từ chối.
- Vai trò, phạm vi đơn vị và điều kiện có hiệu lực nào áp dụng cho từng hành động.
- Trạng thái phiếu nào cho phép hành động; quyền tại thời điểm thao tác được đánh giá như thế nào.
- Điều gì xảy ra khi không đủ quyền: trả kết quả từ chối rõ ràng, không thay đổi trạng thái và có dấu vết cần thiết theo chính sách đã thống nhất.

Một yêu cầu kiểm chứng được có thể dẫn đến ma trận quyền đã được phê duyệt, rồi quy định: với mọi ca âm tính trong bộ kiểm tra của phiên bản đó, yêu cầu trực tiếp đến máy chủ phải bị từ chối và trạng thái phiếu không thay đổi. Việc ẩn nút trên giao diện chỉ là một phần trải nghiệm; không đủ làm bằng chứng kiểm soát quyền.

Bộ ca cần có người khác đơn vị, tài khoản đã bị thu hồi quyền và người từng có quyền ở thời điểm trước nếu các trạng thái đó nằm trong phạm vi đã chốt. Không tự bịa quy tắc rằng người lập luôn được hoặc luôn bị cấm tự duyệt; nếu nghiệp vụ chưa quyết định, ghi đó là một điểm cần làm rõ.

Kết quả “tất cả ca đã thiết kế đều đạt” phải nêu bộ ca, phiên bản, môi trường và phạm vi. Không suy rộng thành “hệ thống an toàn tuyệt đối”. Nếu một ca bắt buộc cho thấy người không có quyền vẫn duyệt được, không lấy việc đạt hiệu năng hoặc tính sẵn sàng để bù trừ.

### 10.2. Nhật ký phải giúp trả lời một câu hỏi nghiệp vụ

Câu “lưu log đầy đủ” chưa định nghĩa đầy đủ cái gì. Với tình huống này, người kiểm soát có thể cần trả lời:

> Phiếu này được phân công ban đầu cho ai, theo cấp nào, dựa trên phiên bản quy tắc nào; ai đã đổi phân công; người duyệt bắt đầu lúc nào và quyết định nào được ghi nhận?

Một hồ sơ kiểm toán minh họa có thể yêu cầu:

| Thành phần | Cần đặc tả |
|---|---|
| Danh mục sự kiện | Phân công ban đầu, sửa phân công, bắt đầu xem xét, quyết định duyệt/từ chối; các thao tác bị từ chối được ghi theo chính sách đã chốt |
| Nhận dạng | Mã phiếu, mã sự kiện, người/tác nhân thực hiện, nguồn phát sinh |
| Nội dung thay đổi | Trường thay đổi, giá trị trước/sau phù hợp và lý do nếu nghiệp vụ bắt buộc |
| Thời gian | Dấu thời gian, múi giờ hoặc cách biểu diễn thống nhất; quy tắc xử lý chậm ghi nhận và đồng bộ đồng hồ |
| Ngữ cảnh quyết định | Phiên bản quy tắc chọn cấp và thông tin liên kết cần thiết để giải thích kết quả |
| Bảo vệ | Quyền đọc, quyền ghi, cách ngăn sửa/xóa không được phép và cách phát hiện vi phạm |
| Vòng đời | Thời hạn lưu, cách tra cứu, lưu trữ hoặc xóa theo chính sách có thẩm quyền; không tự đặt thời hạn pháp lý |

Chỉ số “100% sự kiện có log” cần một nguồn đối chiếu độc lập để biết tổng số sự kiện đáng lẽ phải có. Nếu mẫu số cũng lấy từ chính bảng log, các sự kiện bị mất có thể biến mất khỏi cả tử số lẫn mẫu số và báo cáo vẫn trông như đạt 100%.

Một cách kiểm tra trong tập ca xác định là chuẩn bị trước các sự kiện kỳ vọng, thực thi thao tác, rồi đối chiếu trạng thái thực và dấu vết tương ứng theo mã phiếu. Kiểm tra cả trường bắt buộc và quyền truy cập; chỉ đếm số dòng chưa đủ chứng minh log có thể giải thích sự việc. Nhật ký cũng cần tránh lưu tràn lan mật khẩu, thông tin xác thực hoặc dữ liệu nhạy cảm không cần thiết cho mục đích đã chốt.

## 11. Khả năng sử dụng và tiếp cận vẫn có thể kiểm chứng

“Giao diện thân thiện” thường chứa nhiều nhu cầu khác nhau: nhận ra trạng thái phiếu, hiểu vì sao bị trả lại, tìm được chỗ bổ sung, thao tác được bằng bàn phím hoặc đọc được thông báo qua công nghệ hỗ trợ. BA cần tách tác vụ và người sử dụng trước khi đề xuất phép đo.

**Ví dụ giả lập USAB-01:** kiểm tra tác vụ “nhận biết phiếu thiếu chứng từ và đi đến bước bổ sung”. Nhóm thử gồm tám người đại diện cho vai trò lập phiếu, đáp ứng tiêu chí tuyển chọn đã ghi. Mỗi người nhận cùng hướng dẫn ban đầu và một phiếu mẫu có số tiền hợp lệ nhưng thiếu chứng từ. Người điều phối không gợi ý đường đi trong lượt đo.

Tiêu chí minh họa:

- Ít nhất bảy trong tám người tìm đúng nơi bổ sung trong tối đa ba phút, không cần trợ giúp từ người điều phối.
- Không có người nào được giao diện dẫn đến chọn cấp duyệt trước khi hoàn tất bước bổ sung trong kịch bản này.
- Ghi riêng thời gian, lỗi thao tác và nhu cầu trợ giúp của từng người; lượt được trợ giúp không được tính là tự hoàn thành.

Đây là một tiêu chí của phiên thử nhỏ, không phải ước lượng chắc chắn rằng 87,5% toàn bộ người sử dụng sẽ thành công. Mẫu nhỏ có thể giúp phát hiện vấn đề rõ ràng nhưng có giới hạn khi suy rộng. Vai trò, mức quen thuộc, thiết bị và nhu cầu tiếp cận của người tham gia cần được ghi nhận để đánh giá phạm vi bằng chứng.

Với khả năng tiếp cận, xác định cụ thể hành trình cần hoàn thành và điều kiện kiểm tra. Chẳng hạn, trong một bộ kiểm tra được thống nhất, người dùng có thể đi đến mọi trường bắt buộc bằng bàn phím, biết đang ở trường nào, nhận biết lỗi số tiền và đến đúng bước bổ sung chứng từ. Công nghệ hỗ trợ, trình duyệt và phiên bản sử dụng phải được ghi rõ.

Nếu dự án áp dụng một chuẩn tiếp cận cụ thể, hồ sơ phải nêu đúng chuẩn, phiên bản, mức/phạm vi áp dụng và phương pháp đánh giá đã được xác nhận. Không gọi một vài ca bàn phím là chứng nhận tuân thủ toàn bộ chuẩn. Nếu chưa có chuẩn áp dụng, vẫn có thể ghi các yêu cầu hành vi rõ ràng để phát hiện nhu cầu và kiểm tra khả năng hoàn thành tác vụ.

Một lỗi ở đây có thể vừa là vấn đề sử dụng vừa vi phạm quy tắc chức năng: cho người dùng chọn cấp duyệt khi phiếu thiếu chứng từ là sai trình tự nghiệp vụ, dù người dùng đánh giá màn hình “dễ dùng”.

## 12. Khả năng phục hồi: làm rõ mất gì và khôi phục đến đâu

Câu “khôi phục trong 30 phút, không mất dữ liệu” chưa đủ vì chưa xác định loại sự cố, mốc bắt đầu, trạng thái cần khôi phục hoặc phạm vi dữ liệu được bảo vệ.

Các câu hỏi BA cần làm rõ với nghiệp vụ và vận hành:

1. Thử mất một tiến trình, một máy chủ, một vùng hạ tầng hay một phụ thuộc? Các sự cố này không tương đương.
2. Thời gian được tính từ lúc gây sự cố trong bài thử, lúc phát hiện hay lúc tuyên bố sự cố? Cần ghi riêng độ trễ phát hiện nếu nó nằm ngoài khoảng được đo.
3. “Khôi phục” là truy cập được trang chủ hay đã gửi, mở và duyệt được phiếu trong phạm vi quyền?
4. Có chấp nhận mất các phiếu đã được hệ thống xác nhận thành công không? Ai có thẩm quyền chấp nhận hậu quả đó?
5. Kiểm tra dữ liệu sau phục hồi bằng mã phiếu và trạng thái nào; có phát sinh phiếu trùng hoặc quyết định bị ghi hai lần không?
6. Một quy trình thủ công tạm thời có được chấp nhận không; nếu có, phải đối soát và nhập lại bằng cách nào?

Ví dụ một mục tiêu điểm phục hồi cho phép mất đến năm phút dữ liệu có thể mâu thuẫn với phát biểu “không mất bất kỳ phiếu nào đã xác nhận”. Không giữ cả hai câu trong cùng phạm vi rồi mong nhóm kỹ thuật tự hiểu. BA phải làm rõ nhóm dữ liệu nào, trạng thái xác nhận nào và mức mất mát nào được chấp nhận.

Một lần thử khôi phục cần có bộ dữ liệu trước sự cố, danh sách giao dịch đã được xác nhận, thời điểm phát sinh lỗi và bằng chứng sau khôi phục. Phải kiểm tra tính toàn vẹn và khả năng tiếp tục công việc, không chỉ đếm thời gian khởi động lại. Kết luận của phép thử giới hạn ở loại sự cố, cấu hình và dữ liệu đã kiểm tra.

## 13. Rà soát yêu cầu trước khi chuyển sang kiểm thử

BA có thể tổ chức một phiên rà soát với chủ quy trình, người dùng đại diện, kiểm thử, kỹ thuật, vận hành và các vai trò bảo mật/kiểm soát phù hợp. Không phải mọi vai trò đều quyết định mọi vấn đề: chủ quy trình xác nhận nhu cầu và ảnh hưởng, kỹ thuật đánh giá khả thi, kiểm thử kiểm tra cách tạo bằng chứng, người có thẩm quyền chấp thuận ngưỡng và ngoại lệ trong phạm vi được giao.

### 13.1. Các câu hỏi cần trả lời

| Câu hỏi rà soát | Nếu chưa trả lời được |
|---|---|
| Thuộc tính này phục vụ nhu cầu và nhóm người dùng nào? | Làm rõ căn cứ; chưa kết luận rằng tăng chất lượng luôn tạo đủ giá trị |
| Câu yêu cầu có một kết quả chính hay đang gộp nhiều nghĩa vụ? | Tách tiêu chí để có thể chỉ ra phần nào đạt/chưa đạt |
| Một đội khác có tính lại chỉ số từ cùng dữ liệu và ra cùng kết quả không? | Chốt công thức, đơn vị, cửa sổ và quy tắc ngoại lệ |
| Ngưỡng dựa trên hậu quả, hiện trạng hoặc mục tiêu nào? | Ghi ngưỡng là đề xuất, xác định người quyết định; không trình bày như đã được chấp thuận |
| Có bao phủ tải, dữ liệu và nhóm người dùng thuộc phạm vi kết luận không? | Bổ sung kịch bản hoặc thu hẹp phạm vi kết luận một cách minh bạch |
| Phép thử có thể tạo ra lỗi nhưng báo cáo vẫn trông đẹp không? | Kiểm tra timeout, mẫu thiếu, nhóm chậm và nguồn đối chiếu độc lập |
| Có xung đột với yêu cầu khác hoặc quy tắc nghiệp vụ không? | Ghi xung đột và quyết định; không tự ưu tiên bằng cách bỏ một bên |
| Có người chịu trách nhiệm cung cấp và chấp nhận bằng chứng không? | Hoàn thiện trách nhiệm trước khi nghiệm thu |

### 13.2. Ba trạng thái cần phân biệt

**Đủ rõ để kiểm chứng:** có phạm vi, phương pháp và ngưỡng đã được xác nhận; các điều kiện đo cần thiết đã sẵn sàng hoặc được quản lý bằng một liên kết hoàn chỉnh.

**Cần làm rõ:** chưa biết điều gì sẽ được đo hoặc chưa có quyết định bắt buộc. Ví dụ, “đạt 99,8%” nhưng chưa thống nhất có tính bảo trì trong giờ nghiệp vụ hay không. Không gắn nhãn “khó kiểm thử” rồi chuyển nguyên trạng cho QA.

**Có thể kiểm chứng nhưng cần xem lại tính phù hợp:** câu đã đo được nhưng mục tiêu hoặc đánh đổi chưa thuyết phục. Ví dụ, một ngưỡng rất thấp có thể kiểm tra dễ dàng nhưng không đáp ứng nhu cầu; một ngưỡng cao có thể yêu cầu chi phí vượt phạm vi được duyệt. Sửa câu chữ không tự giải quyết quyết định kinh doanh này.

“Đủ rõ để kiểm chứng” chưa có nghĩa là hệ thống đã đạt. “Đã đạt trong lần thử” cũng chưa có nghĩa giá trị kinh doanh sau thay đổi đã được xác nhận. Hồ sơ cần giữ các kết luận ở đúng cấp độ.

## 14. Liên kết nhu cầu, tiêu chí và bằng chứng

Một bảng truy vết ngắn giúp tránh bỏ quên yêu cầu phi chức năng khi chuyển sang đặc tả và nghiệm thu.

| Mã minh họa | Nhu cầu | Tiêu chí/bộ quy tắc liên kết | Bằng chứng cần có | Kết luận được phép |
|---|---|---|---|---|
| PERF-01 | Nhận kết quả gửi phiếu kịp thời | Hồ sơ tải, p95, tỷ lệ thành công và đối soát | Log từng lần gửi, cấu hình, kết quả đúng/sai | Đạt hoặc chưa đạt trong điều kiện đã thử |
| AVAIL-01 | Làm việc được trong giờ nghiệp vụ | Các thao tác tổng hợp, cửa sổ và ngưỡng | Kết quả từng ô thời gian, sự cố, dữ liệu thiếu | Chỉ số quan sát trong phạm vi và tháng đã chọn |
| AUTH-01 | Chỉ người đúng quyền thực hiện quyết định | Ma trận quyền có hiệu lực và các ca bắt buộc | Yêu cầu trực tiếp, phản hồi từ chối, trạng thái trước/sau | Các ca và phạm vi đã kiểm chứng |
| AUDIT-01 | Giải thích được phân công và thay đổi | Danh mục sự kiện và trường bắt buộc | Sự kiện kỳ vọng, log và trạng thái độc lập | Mức bao phủ của tập kiểm tra; thiếu gì còn mở |
| USAB-01 | Nhận biết và bổ sung chứng từ | Tác vụ, nhóm tham gia, điều kiện trợ giúp | Quan sát từng người, thời gian và lỗi | Kết quả phiên thử và vấn đề được phát hiện |

Mỗi bằng chứng cần gắn với phiên bản yêu cầu, quy tắc nghiệp vụ và phiên bản sản phẩm. Khi một thay đổi làm khác đường xử lý hoặc cấu hình tải, phải đánh giá lại bằng chứng nào còn phù hợp. Không mặc định kết quả từ phiên bản trước vẫn chứng minh phiên bản mới.

Các điểm chưa quyết định nên được quản lý riêng, chẳng hạn:

| Điểm mở | Người cần tham gia | Đầu ra cần có |
|---|---|---|
| Chưa có hồ sơ môi trường chạy PERF-01 | Kỹ thuật, vận hành, kiểm thử | Cấu hình và phiên bản được lưu, giới hạn so với vận hành thực |
| Chưa xác nhận phạm vi ủy quyền | Chủ quy trình và người quản lý quyền | Quy tắc có hiệu lực và ma trận quyền |
| Chưa chốt thời hạn lưu nhật ký | Chủ dữ liệu và bộ phận có thẩm quyền về chính sách | Chính sách lưu/tra cứu/xóa áp dụng cho phạm vi này |
| Chưa biết lượng người dùng giờ cao điểm | Chủ sản phẩm, vận hành, người dùng đại diện | Dữ liệu hiện trạng hoặc giả định tải có người chịu trách nhiệm xác nhận |

Điểm mở không phải lỗi để che đi bằng một con số tự chọn. Ngưỡng tạm thời có thể hữu ích để thảo luận, nhưng phải được ghi là đề xuất và có điều kiện hoàn thiện trước quyết định phụ thuộc vào nó.

## 15. Các lỗi đọc số liệu thường gặp

### 15.1. Loại lỗi ra khỏi mẫu số

Nếu chỉ tính độ trễ của các lần thành công, cần đặt tên đúng là độ trễ trong nhóm thành công và báo tỷ lệ thành công riêng. Với PERF-01, quy tắc đã chốt là giữ mọi lần gửi trong cửa sổ đo, kể cả timeout. Không được đổi cách tính sau khi thấy kết quả xấu.

Một phản hồi từ chối đúng vì người dùng nhập dữ liệu không hợp lệ có thể là kết quả chức năng đúng trong một kịch bản khác. Tuy nhiên, tập dữ liệu PERF-01 gồm các phiếu đủ điều kiện, nên trả lỗi không thể được gọi là thành công chỉ vì phản hồi đến nhanh.

### 15.2. Đếm nhiều lần cho một đối tượng

Một mã phiếu có thể có nhiều sự kiện. Tỷ lệ sai cấp của tình huống tính theo mã phiếu duy nhất và phân công ban đầu; tỷ lệ thành công API của một phép thử có thể tính theo lần gọi. Hai mẫu số phục vụ hai câu hỏi khác nhau. Cần dùng đúng đối tượng đếm và quy định riêng cách xử lý gửi lại.

### 15.3. Trộn thời gian chờ với thời gian thao tác chủ động

Giảm thời gian chờ hai mươi phút không có nghĩa tiết kiệm hai mươi phút lao động. Người duyệt có thể làm việc khác trong khoảng đó. Nếu đánh giá năng lực hoặc giá trị tài chính, phải đo thời gian thao tác phù hợp và chỉ ra giả định; không lấy độ trễ API hoặc thời gian chờ hàng đợi để tự tính tiền tiết kiệm.

### 15.4. Dùng số tổng che khuất một nhóm

Một nhóm đơn vị có thể bị gián đoạn hoặc chờ lâu dù số chung đạt. Xem xét phân tách theo nhóm có ý nghĩa như đơn vị, cấp duyệt, thời điểm và kênh sử dụng, đồng thời bảo vệ việc sử dụng dữ liệu đúng mục đích. Không tự kết luận có phân biệt đối xử hoặc nguyên nhân cụ thể chỉ từ một khác biệt mô tả.

### 15.5. Làm tròn trước khi so ngưỡng

Lưu số gốc đủ độ chính xác, so ngưỡng theo quy tắc đã chốt rồi mới định dạng hiển thị. 99,6354% không đạt ngưỡng 99,8%. Không dùng làm tròn, đổi số chữ số hoặc thay đổi cửa sổ để biến kết quả thành đạt.

### 15.6. Dùng phép thử ngắn để bảo đảm vận hành dài hạn

Thử tải, quan sát vận hành và nghiên cứu người dùng trả lời những câu hỏi khác nhau. Một lần chạy ngắn cung cấp bằng chứng có giới hạn; dữ liệu vận hành cần cửa sổ và phạm vi phù hợp; nghiên cứu người dùng cần chọn người tham gia và tác vụ thích hợp. Báo cáo phải nói rõ loại bằng chứng thay vì gọi chung là “đã kiểm chứng toàn bộ”.

## 16. Bài tập thực hành

Các phần A, B, C và D sử dụng **các tập dữ liệu giả lập độc lập**. Không cộng số lần gọi, ô thời gian và mã phiếu vào một mẫu số; không coi chúng là trước/sau của cùng một thay đổi. Phần này chỉ nêu đề bài; phần tự đối chiếu nằm ở mục 17.

### A. Rà soát câu yêu cầu

Với mỗi câu dưới đây, xác định thông tin còn thiếu, người cần làm rõ và một cách đặc tả có thể kiểm chứng. Không tự điền ngưỡng như thể đã được người có thẩm quyền phê duyệt.

1. “Hệ thống hỗ trợ 1.000 người dùng và luôn nhanh.”
2. “Tỷ lệ lỗi dưới 1%.”
3. “Nhật ký đầy đủ 100% và lưu thật lâu.”
4. “Mọi người đều dễ bổ sung chứng từ.”
5. “Sau sự cố, khôi phục trong 30 phút và không mất dữ liệu.”
6. “Thời gian chờ duyệt dưới hai giây vì API trả trong hai giây.”

Yêu cầu thêm: chọn hai câu, ghi rõ phần nào có thể soạn ngay và phần nào phải giữ trạng thái cần làm rõ.

### B. Đọc kết quả hiệu năng PERF-EX

Giả định hồ sơ tải, môi trường và dữ liệu đã được chốt đúng như phạm vi của PERF-01; không có thiếu log, không có gửi lại và không có lần gọi bị bỏ khỏi cửa sổ. Có 200 lần gửi của 200 phiếu đủ điều kiện khác nhau. Kết quả:

| Nhóm | Số lần | Thời lượng quan sát | Kết quả |
|---|---:|---|---|
| B1 | 188 | Tất cả không quá 1,98 giây; giá trị lớn nhất nhóm là 1,98 | Đều thành công theo định nghĩa đã chốt |
| B2 | 8 | Lần lượt 2,10; 2,20; 2,40; 2,60; 2,80; 3,10; 3,60; 4,00 giây | Đều thành công |
| B3 | 2 | 5,10 và 5,40 giây | Đều thành công |
| B4 | 2 | Timeout tại 10,00 giây mỗi lần | Không đạt điều kiện thành công của phép đo; trạng thái cuối cần được đối soát riêng |

Ngưỡng: p95 không quá hai giây và tỷ lệ thành công ít nhất 99,5%. Cách tính p95: sắp mọi thời lượng quan sát tăng dần, lấy vị trí làm tròn lên của 0,95 × N; timeout không bị loại.

Hãy trả lời:

1. Vị trí phân vị và giá trị p95 là bao nhiêu?
2. Tỷ lệ thành công là bao nhiêu? Bao nhiêu phần trăm mọi lần gửi có thời lượng không quá hai giây?
3. Lần chạy có đạt đồng thời hai ngưỡng không?
4. Vì sao không được kết luận hai timeout tương đương hai phiếu chắc chắn chưa được ghi?
5. Nếu chỉ giữ nhóm B1 để báo cáo “100% phản hồi dưới hai giây”, sai ở đâu?

### C. Tính sẵn sàng AVAIL-EX

Áp dụng định nghĩa theo ô một phút của AVAIL-01. Tháng giả lập có 20 ngày, tám giờ/ngày, tổng 9.600 ô. Tất cả ô đều có dữ liệu quan sát hợp lệ.

- Có 20 ô không sẵn sàng do bảo trì trong khung giờ đã chốt.
- Có 15 ô không sẵn sàng do sự cố không dự kiến.
- Hai nhóm không trùng nhau; các ô còn lại đều sẵn sàng.
- Bảo trì trong khung giờ vẫn tính là không sẵn sàng.
- Ngưỡng ít nhất 99,8%.

Hãy tính số ô sẵn sàng, tỷ lệ quan sát và kết luận. Nếu một báo cáo loại 20 ô bảo trì khỏi cả tử số và mẫu số để trình bày một kết quả khác, báo cáo đó có đáp ứng định nghĩa đã chốt không? Nếu tháng sau có các ô thiếu kết quả giám sát, có thể tự coi chúng là sẵn sàng để dùng cùng công thức không?

### D. Phân biệt chỉ số nghiệp vụ QUEUE-EX

Tập dữ liệu này độc lập với PERF-EX và AVAIL-EX. Mọi thời điểm cùng một ngày, cùng múi giờ; chốt quan sát lúc **09:00**. Tính chờ theo phút lịch. Mỗi dòng là một mã phiếu duy nhất; không có bản ghi trùng. “Đã bắt đầu, thiếu mốc” là một trạng thái đã được xác nhận bằng nguồn riêng, nhưng không có dấu thời gian đủ để tính chờ.

| Mã | Số tiền, đồng | Chứng từ | Phân công ban đầu | Bắt đầu xem xét hoặc trạng thái lúc 09:00 |
|---|---:|---|---|---|
| Q1 | 19.999.999 | Đủ | Trưởng bộ phận lúc 08:00 | 08:12 |
| Q2 | 20.000.000 | Đủ | Trưởng bộ phận lúc 08:05; sửa sang giám đốc lúc 08:10 | 08:25 |
| Q3 | 25.000.000 | Thiếu | Giám đốc lúc 08:10 | Chưa bắt đầu; chứng từ vẫn thiếu |
| Q4 | 30.000.000 | Đủ | Giám đốc lúc 08:15 | Chưa bắt đầu |
| Q5 | 12.000.000 | Đủ | Trưởng bộ phận lúc 08:20 | Đã bắt đầu, thiếu mốc thời gian |
| Q6 | 0 | Đủ | Trưởng bộ phận lúc 08:25 | Chưa bắt đầu |
| Q7 | 9.000.000 | Đủ | Trưởng bộ phận lúc 08:30 | 08:40 |

Các phiếu không thay đổi số tiền hoặc trạng thái chứng từ trong cửa sổ quan sát, trừ việc sửa cấp của Q2 đã nêu. Không có quy tắc ủy quyền bổ sung trong bài tập. Tỷ lệ sai cấp chỉ xét cấp được chọn theo số tiền và điều kiện đầu vào, không đánh giá quyền của một cá nhân cụ thể.

Hãy thực hiện:

1. Xác định nhóm đủ điều kiện đã phân công và tỷ lệ sai cấp ban đầu.
2. Chỉ ra các lỗi kiểm soát đầu vào cần báo riêng.
3. Tính thời gian chờ của nhóm đủ điều kiện đã bắt đầu và có mốc đầy đủ; tính số trung bình của đúng nhóm này.
4. Báo số phiếu đủ điều kiện chưa bắt đầu và tuổi chờ tại thời điểm chốt; báo riêng trường hợp thiếu mốc.
5. Giải thích vì sao không được nói “thời gian chờ chung là số trung bình vừa tính” hoặc lấy kết quả này kết luận PERF-01 đạt.
6. Nêu bằng chứng cần giữ để việc sửa cấp của Q2 không làm mất lỗi và thời gian chờ ban đầu.

## 17. Gợi ý tự đối chiếu

### A. Thông tin cần làm rõ

**Câu 1 — 1.000 người dùng:** chưa rõ là 1.000 tài khoản đăng ký hay 1.000 người hoạt động đồng thời; hành trình nào, tỷ lệ thao tác, dữ liệu, môi trường và mức phản hồi nào. BA có thể lập khung phạm vi và các biến cần đo ngay. Tải và ngưỡng cần chủ nghiệp vụ, kỹ thuật, vận hành cùng làm rõ và người có thẩm quyền xác nhận. Không tự coi “1.000 tài khoản” là “1.000 người cùng gửi phiếu”.

**Câu 2 — tỷ lệ lỗi:** cần định nghĩa lỗi, đối tượng đếm, mẫu số, cửa sổ, cách xử lý timeout, dữ liệu không hợp lệ và gửi lại. Với tập kiểm tra toàn phiếu đủ điều kiện, thành công phải gắn với kết quả nghiệp vụ đã chốt. Tỷ lệ dưới 1% là so sánh nghiêm ngặt khác với không quá 1%; cần giữ hoặc làm rõ chủ ý của người ra yêu cầu.

**Câu 3 — nhật ký:** cần danh mục sự kiện, trường bắt buộc, nguồn kỳ vọng độc lập, cách phát hiện thiếu/sửa log, quyền truy cập và thời hạn lưu có căn cứ chính sách. Có thể soạn bảng câu hỏi và danh mục sự kiện đề xuất ngay; thời hạn lưu và các quyền truy cập cần đúng người có thẩm quyền quyết định. Không tự chọn “vĩnh viễn”.

**Câu 4 — dễ bổ sung:** xác định người dùng, tác vụ, điều kiện bắt đầu, thiết bị/công nghệ hỗ trợ, cách tính trợ giúp, lỗi quan trọng và tiêu chí hoàn thành. Quan sát hành vi trong kịch bản giúp kiểm chứng rõ hơn một câu hỏi hài lòng chung. Cỡ mẫu và phạm vi người tham gia giới hạn kết luận.

**Câu 5 — phục hồi:** cần loại sự cố, mốc tính 30 phút, chức năng phải hoạt động lại, phạm vi dữ liệu “không mất”, giao dịch đã xác nhận và đối soát trạng thái. Có thể lập danh mục đối tượng và kịch bản đề xuất; mức mất mát và mục tiêu phục hồi cần được xác nhận trước nghiệm thu.

**Câu 6 — thời gian chờ:** đã đánh đồng hai chỉ số. Tách thời gian phản hồi API khỏi thời gian từ phân công ban đầu đến bắt đầu xem xét. Ngưỡng hai giây của API không tự trở thành ngưỡng nghiệp vụ; cần căn cứ và trách nhiệm riêng cho mục tiêu chờ.

Một câu sửa có thể dùng dấu giữ chỗ rõ ràng khi đang phân tích, chẳng hạn “p95 thời gian phản hồi của thao tác X không vượt T, theo hồ sơ tải L”. Nhưng khi T hoặc L chưa có giá trị/phiên bản được xác nhận, hồ sơ vẫn ở trạng thái cần làm rõ, chưa sẵn sàng nghiệm thu.

### B. Kết quả PERF-EX

N = 200; vị trí p95 là làm tròn lên của 0,95 × 200 = **190**.

- Các vị trí 1–188 thuộc nhóm B1.
- Vị trí 189 là 2,10 giây.
- Vị trí 190 là **2,20 giây**.

Vậy p95 = 2,20 giây, lớn hơn hai giây: **chưa đạt** ngưỡng phân vị.

Số lần thành công là 188 + 8 + 2 = 198. Tỷ lệ thành công = 198/200 = **99%**, nhỏ hơn 99,5%: **chưa đạt** ngưỡng thành công. Với 200 lần gọi, điều kiện ít nhất 99,5% yêu cầu tối thiểu 199 lần thành công; tập này chỉ có 198.

Số lần không quá hai giây là 188; tỷ lệ trên mọi lần gửi = 188/200 = **94%**. Không có dữ liệu để tính chính xác số trung bình của toàn bộ 200 lần vì thời lượng từng phần tử B1 không được cung cấp; bài tập cũng không cần số trung bình để đánh giá hai tiêu chí đã nêu.

Kết luận: lần chạy **không đạt đồng thời hai ngưỡng**. Hai timeout có thể là giao dịch chưa ghi, đã ghi nhưng phản hồi thất lạc/chậm hoặc một trạng thái khác cần đối soát. Kết quả timeout chỉ cho biết máy khách không nhận đủ phản hồi đúng hạn; không tự xác nhận trạng thái cuối của phiếu.

Giữ riêng B1 rồi báo 100% là thay mẫu số sau quan sát và bỏ các trường hợp bất lợi. Nó không trả lời câu hỏi về toàn bộ cửa sổ đo của PERF-01. Báo cáo cần giữ đủ 200 lần, nêu trạng thái và điều tra nguyên nhân. Dữ liệu tổng hợp này chưa chứng minh nguyên nhân do cơ sở dữ liệu, mạng hay mã ứng dụng cụ thể.

### C. Kết quả AVAIL-EX

Số ô không sẵn sàng = 20 + 15 = **35**. Số ô sẵn sàng = 9.600 − 35 = **9.565**.

    Tính sẵn sàng quan sát = 9.565 / 9.600 × 100%
                          ≈ 99,6354%

Kết quả **chưa đạt 99,8%**. Theo tỷ lệ này, tổng số ô không sẵn sàng cho phép về mặt số học là 9.600 × 0,2% = 19,2 ô; do số ô là số nguyên, không quá 19 ô không sẵn sàng mới đáp ứng ngưỡng. Không diễn giải 19,2 ô thành một phép đo gián đoạn liên tục chính xác đến giây.

Báo cáo loại bảo trì đã đổi định nghĩa và mẫu số. Nếu một bên cần thêm chỉ số “không tính bảo trì” để tham khảo, phải đặt tên và phạm vi riêng, đồng thời vẫn giữ kết quả theo AVAIL-01; chỉ số bổ sung không thay kết luận nghiệm thu đã chốt.

Các ô thiếu giám sát không được tự gán là sẵn sàng. Cần báo số ô chưa biết, xử lý chất lượng dữ liệu và áp dụng quy tắc đã được xác nhận. Khi bằng chứng chưa đủ để kết luận theo tiêu chí, ghi “chưa đủ bằng chứng”, không tự tuyên bố đạt.

### D. Kết quả QUEUE-EX

Nhóm đủ điều kiện đã phân công gồm **Q1, Q2, Q4, Q5 và Q7**, tổng năm phiếu. Q2 có số tiền đúng 20.000.000 đồng nên phải chọn cấp giám đốc ngay từ lần phân công đầu; việc chọn trưởng bộ phận ban đầu là sai.

Tỷ lệ sai cấp ban đầu = 1/5 = **20%**. Sửa cấp lúc 08:10 không xóa Q2 khỏi tử số.

**Lỗi đầu vào báo riêng:** Q3 thiếu chứng từ nhưng vẫn được chọn cấp; Q6 có số tiền bằng không nhưng vẫn được phân công. Q3 lẽ ra phải trả bổ sung trước chọn cấp; Q6 lẽ ra không vượt qua kiểm tra số tiền. Hai phiếu này không thuộc mẫu số năm phiếu đủ điều kiện và không được phân loại như hai lần chọn cấp hợp lệ chỉ vì cấp ghi trên dòng trông có vẻ phù hợp hoặc không phù hợp.

Thời gian chờ có thể tính đầy đủ trong nhóm đủ điều kiện đã bắt đầu:

| Mã | Tính từ phân công ban đầu | Thời gian chờ |
|---|---|---:|
| Q1 | 08:12 − 08:00 | 12 phút |
| Q2 | 08:25 − 08:05 | 20 phút |
| Q7 | 08:40 − 08:30 | 10 phút |

Tổng 42 phút; trung bình của **ba phiếu đủ điều kiện, đã bắt đầu và có đủ mốc** = 42/3 = **14 phút**. Nếu tính Q2 từ lúc sửa cấp 08:10 thì chỉ còn 15 phút, làm mất năm phút đã chờ; cách đó trái với định nghĩa trong bài.

Trong nhóm đủ điều kiện:

- Q4 chưa bắt đầu: một phiếu, tuổi chờ lúc 09:00 là **45 phút**.
- Q5 đã bắt đầu nhưng thiếu dấu thời gian: một trường hợp thiếu dữ liệu, chưa tính được thời gian chờ.
- Q1, Q2 và Q7 đã bắt đầu, có đủ mốc: ba phiếu.

Ba trạng thái này bao phủ đủ năm phiếu của nhóm. Không gán Q4 hoặc Q5 bằng không phút. Không gọi 14 phút là thời gian chờ của mọi phiếu, vì số đó chỉ mô tả nhóm con có thể tính đầy đủ. Chưa có mục tiêu chờ nghiệp vụ được chốt trong bài tập nên cũng chưa đủ căn cứ nói quy trình đã đạt một ngưỡng chờ.

Dữ liệu QUEUE-EX không chứa các mốc đo API, tải hoặc điều kiện của PERF-01; không thể dùng để kết luận yêu cầu hiệu năng đó đạt. Bằng chứng cho Q2 cần giữ phân công ban đầu, cấp trước/sau, thời điểm sửa, tác nhân sửa, lý do theo quy định, mốc bắt đầu xem xét và phiên bản quy tắc. Không chỉ lưu trạng thái hiện tại “giám đốc” rồi mất lịch sử.

## 18. Mẫu hồ sơ thẩm định có thể tái sử dụng

Mẫu dưới đây dùng cho một yêu cầu hoặc một nhóm tiêu chí liên quan chặt chẽ. Tránh gộp nhiều thuộc tính độc lập vào cùng một trạng thái đạt/chưa đạt không thể giải thích.

| Trường | Nội dung cần ghi |
|---|---|
| Mã và phiên bản | Định danh ổn định, ngày hiệu lực, người đề xuất |
| Nhu cầu liên kết | Tác vụ, vấn đề, mục tiêu và nhóm người chịu ảnh hưởng |
| Câu yêu cầu | Hành vi/thuộc tính và phạm vi chính |
| Căn cứ ngưỡng | Dữ liệu hiện trạng, hậu quả, giả định và người có thẩm quyền xác nhận |
| Chỉ số | Đơn vị, công thức, đối tượng đếm, tử số, mẫu số, cách tổng hợp |
| Mốc và cửa sổ | Bắt đầu/kết thúc, múi giờ, thời lượng quan sát, khung giờ áp dụng |
| Điều kiện đo | Tải, dữ liệu, môi trường, thiết bị, mạng và trạng thái phụ thuộc |
| Ngoại lệ | Timeout, gửi lại, dữ liệu thiếu, bảo trì, mẫu số không có phần tử |
| Ngưỡng đạt | Chiều so sánh và các điều kiện phải đồng thời thỏa mãn |
| Phương pháp | Kịch bản, bộ ca, tập dữ liệu, cách lấy mẫu và kiểm tra chất lượng dữ liệu |
| Bằng chứng | Log chi tiết, kết quả đối soát, cấu hình, phiên bản và nơi quản lý |
| Trách nhiệm | Người cung cấp dữ liệu, người đánh giá, người quyết định trong từng phạm vi |
| Xung đột/điểm mở | Nội dung chưa quyết định, ảnh hưởng, người xử lý và điều kiện hoàn tất |
| Kết luận | Đủ rõ để kiểm chứng/cần làm rõ; sau thực hiện ghi đạt/chưa đạt/chưa đủ bằng chứng |
| Giới hạn và thay đổi | Phạm vi không được suy rộng; thay đổi nào cần đánh giá lại bằng chứng |

Khi hoàn thiện hồ sơ, người đọc cần trả lời được ba câu hỏi liền mạch: **chất lượng này phục vụ công việc nào, sẽ được kiểm chứng bằng điều kiện và phép đo nào, và kết quả cho phép kết luận đến đâu**. Đây là cơ sở để BA phối hợp thẩm định yêu cầu, đặc tả, nghiệm thu và theo dõi sau thay đổi mà không đánh đồng chất lượng câu chữ, chất lượng hệ thống và giá trị kinh doanh.
