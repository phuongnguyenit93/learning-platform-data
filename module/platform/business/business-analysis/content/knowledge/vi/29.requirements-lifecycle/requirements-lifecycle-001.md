# Thiết lập kho yêu cầu và các trạng thái trong vòng đời

## 1. Kho yêu cầu cần giúp trả lời những câu hỏi nào?

Một nhóm có mô tả yêu cầu trong tài liệu, quyết định trong tin nhắn, câu chuyện ở bảng công việc và kết quả thử trong các tệp riêng. Khi xuất hiện lỗi phân cấp, người dùng nói quy tắc phải là “từ 20 triệu”, trong khi cấu hình vẫn dùng “trên 20 triệu”. Nhóm cần biết bản nào đã được xác nhận, ai có quyền quyết định, phần sản phẩm nào đang dùng bản đó và ca nào đã kiểm tra chính giá trị ngưỡng.

Kho yêu cầu là nơi quản lý có cấu trúc các yêu cầu cùng thuộc tính, phiên bản, quan hệ, quyết định và liên kết bằng chứng. Nó có thể dùng nhiều hiện vật hoặc hệ thống liên kết, nhưng phải có quy ước đủ rõ để tìm được nguồn có thẩm quyền cho từng loại thông tin. Không nhất thiết mọi dữ liệu đều được sao chép vào một tệp duy nhất.

Trạng thái trong vòng đời cho biết một phiên bản yêu cầu đang được xử lý theo cơ chế nào và điều gì cần xảy ra tiếp. Trạng thái hữu ích khi có định nghĩa, điều kiện chuyển, người có quyền và bằng chứng. Một nhãn “xong” không đủ nếu không biết đang nói phân tích xong, đã đồng ý, đã xây, đã kiểm tra hay đã đưa vào dùng.

Sau bài học, người học có thể:

- Thiết kế cấu trúc kho yêu cầu theo phạm vi và quyết định cần hỗ trợ.
- Gán mã, thuộc tính và liên kết để giữ truy vết từ nhu cầu tới kiểm chứng.
- Định nghĩa trạng thái yêu cầu cùng điều kiện chuyển và quyền tương ứng.
- Tách quyết định về nội dung khỏi tiến độ thực hiện, bằng chứng đáp ứng và phát hành.
- Giữ phiên bản đã xác nhận khi tiếp nhận thay đổi hoặc phát hiện lỗi.
- Thiết lập cách cập nhật, kiểm tra và lưu lịch sử để kho tiếp tục dùng được sau triển khai.

**Tình huống học tập:** kho yêu cầu cho quy trình duyệt phiếu chi phí. Tên kho, mã, vai trò bổ sung, trạng thái, phiên bản và dữ liệu mẫu đều là giả định minh họa, không phải cấu hình hoặc kết quả của một dự án thật. Các ca hoàn tiền, hai CRM, ba nhà cung cấp và API giao hàng là tình huống độc lập, không được đưa vào để cộng yêu cầu hay số liệu của kho mẫu này.

## 2. Xác định phạm vi kho và nơi giữ từng loại thông tin

Trước khi tạo cột hoặc quy trình trạng thái, cần làm rõ kho quản lý những gì: một dự án thay đổi, một sản phẩm, một quy trình hay nhiều hệ thống liên quan. Phạm vi quá rộng mà không có cấu trúc sẽ khó tìm; quá hẹp có thể làm quy tắc dùng chung bị sao chép thành nhiều bản mâu thuẫn.

Một bản quy ước ngắn nên trả lời:

| Câu hỏi | Nội dung cần xác nhận |
|---|---|
| Kho phục vụ ai? | Người phân tích, chủ quy trình, đội thực hiện, kiểm tra, vận hành và người ra quyết định |
| Quản lý loại đối tượng nào? | Nhu cầu, quy tắc, yêu cầu, thay đổi và liên kết tới mô hình, công việc, ca thử |
| Nguồn có thẩm quyền ở đâu? | Nội dung đã xác nhận, quyết định, mã công việc và hiện vật thử được giữ tại đâu |
| Ai được làm gì? | Đề xuất, sửa bản nháp, xác nhận, chuyển trạng thái và quản lý quyền |
| Phiên bản và trạng thái áp dụng tới đâu? | Tới từng yêu cầu, từng phiên bản, từng phạm vi sản phẩm hoặc đợt nào |
| Thông tin nào phải có khi nào? | Tối thiểu lúc tiếp nhận, trước xác nhận và trước kết luận đáp ứng |
| Xem lại bằng cách nào? | Nhịp kiểm tra, truy vấn câu hỏi còn mở, chênh lệch và liên kết hỏng |

Có thể dùng một bảng có các trang liên kết, một hệ thống quản lý công việc hoặc một tập tài liệu có mã và lịch sử. Điều quan trọng là khả năng tìm, truy vết, phân quyền, quản lý phiên bản và kiểm tra quyết định; bài không yêu cầu chọn một sản phẩm cụ thể.

Một tệp dữ liệu thử có thể được giữ ở nơi khác và được kho dẫn bằng mã cùng phiên bản. Không cần dán toàn bộ dữ liệu vào mọi yêu cầu. Ngược lại, một đường dẫn tới trang luôn bị ghi đè chưa đủ để biết bằng chứng thuộc bản nào. Cần hiện vật hoặc cách giữ phiên bản có thể tra lại.

Nếu có nhiều nơi, phải thống nhất trường nào được cập nhật ở đâu. Đừng duy trì hai bản trạng thái cùng có thẩm quyền rồi mong người dùng tự đoán bản mới nhất. Một bản báo cáo tổng hợp cần ghi nguồn và thời điểm cập nhật, không tự trở thành bản quyết định thay nguồn đã được xác nhận.

## 3. Tách yêu cầu khỏi những đối tượng liên quan

| Đối tượng | Câu hỏi nó trả lời | Ví dụ trong ca duyệt |
|---|---|---|
| Nhu cầu | Vì sao cần thay đổi? | Giảm việc giao sai cấp và làm rõ phần việc đang chờ |
| Quy tắc nghiệp vụ | Điều kiện quyết định nào phải được giữ? | Dưới/từ 20 triệu thuộc cấp nào sau khi đủ điều kiện |
| Yêu cầu | Kết quả hoặc hành vi nào cần có trong phạm vi xác định? | Phiếu thiếu chứng từ phải được trả lại trước khi chọn cấp |
| Mô hình | Cách mô tả cấu trúc, luồng hoặc logic | BPMN cho đường trả lại, bảng quyết định cho thứ tự kiểm tra |
| Hạng mục thực hiện | Đội phải làm hoặc sửa gì? | Đổi thứ tự cấu hình, thêm sự kiện bắt đầu |
| Ca kiểm tra | Dùng đầu vào và thao tác nào để kiểm chứng? | Phiếu đúng 20 triệu, đủ chứng từ phải chọn giám đốc |
| Bằng chứng | Điều gì đã quan sát trên một phiên bản cụ thể? | Kết quả ca, dữ liệu đầu, nhật ký và môi trường |
| Yêu cầu thay đổi | Nội dung nào được đề nghị sửa, vì sao? | Làm rõ sự kiện bắt đầu hoặc thêm kênh nhập |
| Quyết định | Ai đã chấp thuận điều gì, trong điều kiện nào? | Xác nhận nội dung và phạm vi của một phiên bản yêu cầu |

Các đối tượng có thể được lưu chung một công cụ nhưng không nên bị coi là cùng một thứ. Một task “thêm bảng lịch sử” không tự là yêu cầu “tra lại được cấp giao đầu”. Một ca kiểm tra thành công không tự là phê duyệt đầu tư. Một story đóng không tự làm yêu cầu nghiệp vụ ngừng áp dụng.

Nếu một yêu cầu được nhiều công việc thực hiện, giữ quan hệ một-nhiều. Nếu một ca kiểm tra nhiều yêu cầu, ghi phạm vi nó thực sự bao phủ. Không ép một yêu cầu bằng một story bằng một ca bằng một quyết định chỉ để bảng trông đơn giản.

Quy tắc có thể dùng chung cho nhiều yêu cầu. Nên có một nơi giữ quy tắc được xác nhận và dẫn tới nó. Nếu cần trích nội dung để đọc thuận tiện, ghi nguồn và phiên bản, không tạo thêm một bản tự do có thể đổi khác mà không ai nhận ra.

## 4. Mã ổn định và phiên bản trả lời hai câu hỏi khác nhau

**Mã yêu cầu** nhận diện yêu cầu qua các lần quản lý. **Phiên bản** nhận diện nội dung cụ thể đang được đề xuất, xác nhận hoặc kiểm chứng.

Quy ước giả lập:

- Nhu cầu dùng mã NEED-…
- Quy tắc dùng BR-…
- Yêu cầu dùng REQ-…
- Thay đổi dùng CHG-…
- Quyết định dùng DEC-…
- Ca thử dùng TC-…, bằng chứng dùng EV-…

Các tiền tố chỉ minh họa, không phải chuẩn bắt buộc. Mã phải không trùng trong phạm vi đã chọn, không được tái sử dụng cho một nội dung không liên quan. Tránh nhúng quá nhiều ý nghĩa dễ đổi như tên phòng ban hoặc trạng thái hiện tại vào mã.

Ví dụ, REQ-02 phiên bản v1 và v2 có thể là hai nội dung của cùng nhu cầu kiểm tra chứng từ. Nhưng nếu xuất hiện nhu cầu báo cáo tháng mới có mục tiêu và cách chấp nhận riêng, thường nên tạo mã yêu cầu mới cùng liên kết thay vì thay toàn bộ ý nghĩa REQ-02.

Không tăng phiên bản để che một lỗi sản phẩm. Nếu sản phẩm làm sai yêu cầu v1 đã đúng, vẫn giữ v1 và tạo việc sửa liên kết. Nếu nội dung cần được đổi hoặc làm rõ có ý nghĩa, tạo bản đề xuất mới theo quy tắc quản lý; ghi sự khác nhau và tác động.

Một sửa lỗi chính tả có thể dùng mức ghi nhận nhẹ hơn thay đổi nghĩa, tùy quy ước của tổ chức. Tuy nhiên, khi bằng chứng hoặc quyết định phải tra lại bản đã đọc, cần giữ được nội dung đó. Không coi việc đổi “trên 20” thành “từ 20” chỉ là sửa câu chữ nếu nó thay kết quả ở chính giá trị 20 triệu.

## 5. Thuộc tính tối thiểu và thời điểm cần hoàn thiện

Không cần bắt mọi đề xuất mới có đủ mọi trường. Cần quy định phần tối thiểu theo từng bước, để thiếu dữ liệu không bị giấu bằng một giá trị giả.

| Nhóm thuộc tính | Ví dụ trường | Khi nào đặc biệt cần |
|---|---|---|
| Nhận diện | Mã, phiên bản, tiêu đề, loại và phạm vi | Ngay khi ghi nhận |
| Nguồn và mục đích | Người đề xuất theo vai trò, nhu cầu, căn cứ, lý do | Trước phân tích và quyết định |
| Nội dung | Hành vi, điều kiện, dữ liệu, ngoại lệ, phần ngoài phạm vi | Đủ rõ trước xác nhận và thực hiện phần liên quan |
| Trách nhiệm | Người quản lý bản ghi, chủ quy tắc, người có quyền xác nhận | Trước chuyển tới quyết định |
| Vòng đời | Trạng thái, ngày hoặc mốc, lý do, người chuyển | Mỗi lần chuyển |
| Mức cần thiết và ưu tiên | Điều kiện bắt buộc hay có thể đánh đổi, căn cứ, thứ tự hoặc nhóm ưu tiên | Khi chọn phạm vi; không thay bằng trạng thái |
| Quan hệ | Nhu cầu, quy tắc, phụ thuộc, mô hình, công việc, ca thử | Trong phân tích và suốt thực hiện |
| Xác nhận và hiệu lực | Quyết định, phiên bản được xác nhận, phạm vi, thời điểm áp dụng | Khi chấp thuận nội dung và khi đưa vào dùng |
| Kiểm chứng | Phạm vi, bản sản phẩm, ca, bằng chứng, kết quả và giới hạn | Trước kết luận đáp ứng |
| Thay đổi và kết thúc | Bản thay thế, lý do ngừng, điều kiện chuyển tiếp, lịch sử | Khi nội dung hoặc phạm vi áp dụng đổi |

Nếu chưa biết chủ quy tắc, ghi “cần chỉ định” cùng người xử lý và mốc cần có. Không tự lấy tên người đề xuất làm người phê duyệt. Nếu chưa có bằng chứng thử, để trạng thái chưa kiểm chứng thay vì dán một đường dẫn trống hoặc đánh dấu đạt.

Một yêu cầu bắt buộc có thể có nhiều mức sẵn sàng thực hiện, nhưng mức bắt buộc không làm bằng chứng tự xuất hiện. Ngược lại, một tiện ích đã xây xong có thể chưa được ưu tiên phát hành. Các thuộc tính phục vụ những câu hỏi khác nhau.

Thuộc tính hiệu lực rất quan trọng khi quy tắc thay đổi theo thời gian hoặc phạm vi. “Đã xác nhận” không nhất thiết có nghĩa áp dụng ngay cho mọi hồ sơ cũ. Cần quyết định hiệu lực và cách xử lý chuyển tiếp, không để người dùng suy từ ngày sửa bản ghi.

## 6. Mô hình trạng thái mẫu cho từng phiên bản yêu cầu

Bài chọn một mô hình minh họa, không coi đây là bộ trạng thái chung bắt buộc cho mọi tổ chức. Trạng thái sau phản ánh **quản lý nội dung và quyết định của một phiên bản yêu cầu**. Việc xây và kiểm chứng được giữ ở các chiều khác ở mục 8.

| Trạng thái | Ý nghĩa | Điều cần có để sử dụng đúng |
|---|---|---|
| Đề xuất | Đã tiếp nhận một nhu cầu hoặc yêu cầu ứng viên | Mã, nguồn, mô tả ban đầu và người xử lý |
| Đang phân tích | Nội dung, phạm vi, quy tắc và tác động đang được làm rõ | Câu hỏi mở, nguồn, liên kết và việc cần xác nhận |
| Chờ xác nhận | Phiên bản được gửi tới người có quyền quyết định nội dung | Nội dung có phiên bản, tiêu chí, căn cứ, phần chưa rõ và tác động đủ để xem |
| Được xác nhận | Người có quyền đã chấp thuận phiên bản trong phạm vi, điều kiện ghi rõ | Quyết định, người, mốc, phạm vi và hiệu lực nếu đã xác định |
| Tạm hoãn | Chưa tiếp tục xử lý hoặc quyết định phiên bản này vì một lý do được ghi | Trạng thái trước, lý do, người quyết định và điều kiện xem lại |
| Không chấp thuận | Đã có quyết định không nhận đề xuất trong phạm vi đang xét | Lý do, thẩm quyền và liên kết nhu cầu nếu vẫn còn |
| Rút đề xuất | Đề xuất được rút theo cơ chế được phép trước khi áp dụng | Người có quyền rút và tác động; không tự xóa lịch sử |
| Được thay thế | Phiên bản có bản mới thay thế theo quyết định và hiệu lực được xác nhận | Liên kết bản mới, thời điểm, phạm vi và xử lý chuyển tiếp |
| Ngừng áp dụng | Yêu cầu không còn áp dụng trong phạm vi được quyết định mà không chỉ đơn giản có một bản thay thế | Quyết định, lý do, trách nhiệm hệ thống/dữ liệu còn lại và lịch sử |

Một phiên bản được xác nhận có thể chưa được xây, đang xây hoặc đã được chứng minh đáp ứng. Nó không cần đổi khỏi “được xác nhận” chỉ vì một task hoàn thành; trạng thái nội dung vẫn đúng. Nếu chính nội dung không còn được chấp thuận, cần quyết định tương ứng, không dùng tình trạng lỗi sản phẩm để tự sửa trạng thái nội dung.

“Tạm hoãn” trong bảng dùng khi bản đang được xử lý chưa tiếp tục theo quyết định. Nếu yêu cầu đã được xác nhận nhưng công việc triển khai bị hoãn, có thể giữ trạng thái nội dung và ghi phần kế hoạch hoãn ở chiều thực hiện. Không dùng một nhãn để giấu cả hai ý nghĩa.

“Không chấp thuận” khác “rút đề xuất”: một bên là quyết định đánh giá không nhận; một bên là hành động rút theo quyền. “Được thay thế” khác “ngừng áp dụng”: bản mới kế nhiệm khác với việc nhu cầu hoặc phạm vi kết thúc. Các kết quả đều cần giữ lý do và liên kết.

Không cần dùng hết mọi trạng thái nếu phạm vi nhỏ hơn. Nhưng những nhãn được chọn phải có ý nghĩa riêng và hành động tiếp theo rõ, tránh nhiều tên khác nhau cho cùng một trạng thái mơ hồ.

## 7. Quy tắc chuyển trạng thái và sơ đồ minh họa

Một quan hệ chuyển nên nói: từ đâu tới đâu, ai được đề nghị, ai được xác nhận, điều kiện trước và bằng chứng. Công cụ chỉ hỗ trợ lưu và kiểm tra; nó không tự tạo thẩm quyền nghiệp vụ.

| Chuyển trạng thái | Điều kiện và hiện vật mẫu | Ai cần xác nhận theo phân công |
|---|---|---|
| Đề xuất → Đang phân tích | Có người nhận, phạm vi sơ bộ và nhu cầu đủ để bắt đầu | Người quản lý tiếp nhận/phân tích |
| Đang phân tích → Chờ xác nhận | Có phiên bản nội dung, quy tắc, tiêu chí và phần còn mở được nêu rõ | Người chuẩn bị cùng người nhận quyết định |
| Chờ xác nhận → Đang phân tích | Có câu hỏi hoặc yêu cầu sửa; giữ bản đã được xem và lý do | Người xem cùng người xử lý |
| Chờ xác nhận → Được xác nhận | Có quyết định đúng thẩm quyền, phạm vi và điều kiện | Người được quyền chấp thuận |
| Bản ứng viên → Tạm hoãn | Lý do và điều kiện xem lại được ghi, không làm mất câu hỏi | Người được quyền hoãn theo cơ chế tổ chức |
| Tạm hoãn → Đang phân tích hoặc Chờ xác nhận | Kiểm tra phần đã đổi trong thời gian hoãn; ghi đích quay lại và căn cứ | Người quản lý cùng người có quyền phù hợp |
| Chờ xác nhận → Không chấp thuận | Có kết luận và lý do về đúng phiên bản | Người được quyền quyết định |
| Bản được xác nhận → Được thay thế | Bản kế nhiệm được chấp thuận, điều kiện hiệu lực và chuyển tiếp rõ | Chủ nội dung cùng các vai trò áp dụng theo quyền |
| Bản được xác nhận → Ngừng áp dụng | Có quyết định kết thúc áp dụng và xử lý hệ quả | Người có quyền quyết định phạm vi/chính sách |

Sơ đồ chính được giản lược để dễ đọc:

```mermaid
flowchart LR
    A["Đề xuất"] --> B["Đang phân tích"]
    B --> C["Chờ xác nhận"]
    C --> B
    C --> D["Được xác nhận"]
    B --> H["Tạm hoãn"]
    C --> H
    H --> B
    C --> R["Không chấp thuận"]
    D --> S["Được thay thế"]
    D --> T["Ngừng áp dụng"]
```

Sơ đồ không liệt kê mọi đường như rút đề xuất hoặc quay lại chờ xác nhận. Bảng và quy ước cần giữ các đường được phép, người và điều kiện. Không cho phép mọi vai trò kéo qua bất kỳ cột nào chỉ vì giao diện hỗ trợ.

Một quyết định có điều kiện cần đủ rõ: điều kiện nào, trước việc gì, ai xác nhận và khi không đạt thì làm gì. Nếu một câu hỏi bắt buộc còn chưa được quyết định và không thể biết nội dung áp dụng là gì, không ghi “được xác nhận” một cách chung chung để đội tự đoán.

Khi sửa nội dung một bản đã xác nhận, bài dùng bản ứng viên mới; bản được xác nhận cũ vẫn được giữ. Không kéo bản cũ về “đang phân tích” rồi viết đè khiến không còn biết đội đã thực hiện hoặc kiểm tra theo nội dung nào.

## 8. Giữ riêng tiến độ, kết quả kiểm chứng và phát hành

Nếu chỉ có một cột trạng thái từ “mới” tới “xong”, người đọc dễ hiểu sai. Bài đề xuất giữ các chiều sau khi chúng cần thiết cho quyết định:

| Chiều thông tin | Giá trị minh họa | Câu hỏi trả lời |
|---|---|---|
| Nội dung và quyết định | Đang phân tích, chờ xác nhận, được xác nhận, được thay thế… | Phiên bản yêu cầu đã được chấp thuận tới đâu? |
| Thực hiện | Chưa lên kế hoạch, đã chọn phạm vi, đang thực hiện, đã cung cấp để kiểm tra, tạm hoãn công việc | Công việc đáp ứng yêu cầu đang ở đâu? |
| Kiểm chứng | Chưa kiểm tra, đã chứng minh đạt trong phạm vi, đã quan sát không đáp ứng, chưa đủ bằng chứng | Có kết quả gì trên bản sản phẩm và phạm vi nào? |
| Phát hành hoặc sử dụng | Chưa quyết định, được phép cho phạm vi cụ thể, đang dùng, đã ngừng trong phạm vi | Phần sản phẩm được sử dụng ở đâu và theo quyết định nào? |
| Giá trị sau thay đổi | Giả thuyết, dự báo, đang đo, có kết quả trong kỳ đã chốt | Lợi ích có xảy ra và được xác nhận trong phạm vi nào? |

Không phải kho nào cũng cần lưu tất cả ngay từ ngày đầu. Có thể dẫn tới hệ thống công việc và hồ sơ phát hành thay vì nhập lại. Nhưng khi tổng hợp, phải biết nguồn và phạm vi của mỗi chiều, không suy “task đóng” thành mọi chiều đều đạt.

Kết quả kiểm chứng thường thuộc **quan hệ giữa phiên bản yêu cầu và bản sản phẩm trong một môi trường/phạm vi**, không chỉ một ô vĩnh viễn của yêu cầu. REQ-02 v1 có thể đạt trên bản thử P2 nhưng chưa được chứng minh ở kênh hoặc đơn vị mở rộng. Nên giữ các bản ghi bằng chứng riêng; bảng yêu cầu có thể hiển thị một tổng hợp có giới hạn.

Nếu yêu cầu được thực hiện bởi nhiều hệ thống, “đã xây” của một hệ thống chưa đủ kết luận hành vi đầu-cuối đáp ứng. Nếu một phiên bản mới của sản phẩm đổi nguồn dữ liệu, cần xem các bằng chứng nào còn phù hợp và phần nào phải kiểm tra lại.

Một yêu cầu đúng có thể có sản phẩm không đáp ứng. Khi đó giữ nội dung được xác nhận và ghi lỗi/công việc sửa. Không đổi yêu cầu sang “không chấp thuận” chỉ vì code đang sai. Ngược lại, một phiên bản yêu cầu được chấp thuận không làm phép thử đang thất bại thành đạt.

Nếu một đội dùng Definition of Done cho mức hoàn thành sản phẩm, hãy liên kết chuẩn và bằng chứng tương ứng. Nó không thay quyết định về nội dung hoặc phạm vi sử dụng. Kho phải cho phép đọc đúng những mức này thay vì thêm nhiều nhãn “done” không rõ nghĩa.

## 9. Nguồn quy tắc của kho duyệt mẫu

Các dữ kiện nghiệp vụ được giữ đúng:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**. Số 0, số âm hoặc có phần thập phân không hợp lệ; không làm tròn để hợp lệ hóa.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn hoặc tạo cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp hoặc giao vào hàng chờ chưa có nghĩa người có thẩm quyền đã duyệt. Giao, bắt đầu xử lý và hoàn tất là các sự kiện khác nhau. Không để tên trường “duyệt lúc” che cả ba nghĩa.

Kho quy tắc giả lập có thể ghi:

| Mã | Nội dung | Liên kết chính |
|---|---|---|
| BR-01 | Số tiền là số nguyên dương; kiểm tra trước chọn cấp, không làm tròn | REQ-01 |
| BR-02 | Số tiền hợp lệ nhưng thiếu chứng từ phải trả lại trước chọn/tạo cấp | REQ-02 |
| BR-03 | Đủ điều kiện: dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc | REQ-03 |
| BR-04 | Đo chờ, sai cấp theo định nghĩa đã được xác nhận | REQ-04, REQ-05 |

Các mã là cách tổ chức của bài. Nội dung có nguồn là dữ kiện tình huống; không giả tên người đã phê duyệt. Trong dự án thật, phải xác định chủ quy tắc và bằng chứng xác nhận có thẩm quyền.

Có thể liên kết bảng quyết định DM-01 để diễn đạt số tiền → chứng từ → ngưỡng, và mô hình quy trình BPM-01 thể hiện đường sửa hoặc bổ sung. DM-01, BPM-01 trong bài là **hiện vật đề xuất cần tạo**, không phải tài liệu đã tồn tại hoặc đã được đọc từ một kho khác.

Một bảng quyết định đúng không tự chứng minh cấu hình thực thi đúng. Quan hệ nên là yêu cầu được mô tả bởi mô hình, được thực hiện bởi hạng mục, được kiểm tra bởi ca và có kết quả trong một bằng chứng cụ thể.

## 10. Sổ yêu cầu mẫu và quy tắc nhận nội dung

Giả định nhóm lập một bộ bản ghi mẫu để minh họa. Những trạng thái ở bảng là **dữ liệu mô phỏng của kho**, không phải thông báo có người thật đã xác nhận dự án.

| Mã và phiên bản | Nội dung tóm tắt | Nguồn | Trạng thái nội dung mẫu | Phần phải làm rõ hoặc liên kết |
|---|---|---|---|---|
| REQ-01 v1 | Từ chối số tiền không nguyên dương trước chọn cấp | BR-01 | Được xác nhận trong mô phỏng | Bộ ca TC-01–TC-03, quyền/kênh trong phạm vi |
| REQ-02 v1 | Thiếu chứng từ thì trả lại trước chọn/tạo cấp | BR-02 | Được xác nhận trong mô phỏng | TC-04–TC-05; bằng chứng thứ tự, không chỉ trạng thái cuối |
| REQ-03 v1 | Phiếu đủ điều kiện được chọn đúng cấp ở ngưỡng 20 triệu | BR-03 | Được xác nhận trong mô phỏng | TC-06–TC-08; danh mục và vai trò cần kiểm tra |
| REQ-04 v1 | Giữ và xuất dữ liệu tính chờ, phân biệt chưa bắt đầu với thiếu mốc | BR-04 | Đang phân tích | Xác nhận sự kiện đại diện bắt đầu thực tế, nguồn và người quản lý |
| REQ-05 v1 | Giữ cấp giao đầu và lịch sử sửa để tính sai cấp đúng mẫu số | BR-04 | Chờ xác nhận | Có nội dung/tiêu chí ứng viên, còn cần quyết định theo quyền |
| REQ-06 v1 | Gửi cập nhật trạng thái chủ động theo nhu cầu vai trò | NEED-02, nhu cầu giả lập bổ sung | Đề xuất | Chưa rõ người nhận, nội dung, thời điểm và giá trị so cách tra cứu |
| REQ-07 v1 | Nhập tệp phiếu thay nhập từng phiếu | NEED-03, nhu cầu giả lập bổ sung | Tạm hoãn | Ghi lý do/mốc xem lại; chưa kế thừa bằng chứng của kênh đang xét |

NEED-02 và NEED-03 là nhu cầu bổ sung do bài giả định, không có số liệu nhu cầu đã khảo sát. Cần giữ trạng thái đó. Không tự đưa REQ-06/07 vào cùng một mức bắt buộc với quy tắc đã được cung cấp.

Một bản ghi REQ-02 đầy đủ hơn có thể gồm:

| Trường | Nội dung minh họa |
|---|---|
| Mục đích | Không tạo phân công quá sớm khi phiếu chưa đủ chứng từ |
| Điều kiện | Số tiền đã hợp lệ; chứng từ thiếu theo điều kiện cần được chủ quy trình xác nhận chi tiết |
| Hành vi | Trả lại để bổ sung trước chọn hoặc tạo cấp |
| Ngoại lệ/giới hạn | Số tiền không hợp lệ thuộc kiểm tra trước; chưa đi tới phân cấp |
| Tiêu chí | TC-04/05 không có sự kiện tạo cấp trước trả lại |
| Phụ thuộc | Định nghĩa chứng từ, dữ liệu phiếu và luồng xử lý |
| Chủ nội dung | Vai trò chủ quy trình cần được tổ chức chỉ định, không tự lấy người tạo bản ghi |
| Quyết định | Trong kho mô phỏng có trạng thái được xác nhận; khi dùng thật phải có DEC và người/mốc/phạm vi thực |
| Kiểm chứng | Chưa có kết quả thật từ bài; cần hiện vật gắn bản sản phẩm và ca |

Một trường trạng thái mẫu không tạo bằng chứng chấp thuận thật. Khi người học lập kho thực hành, có thể ghi rõ “mô phỏng” trong dữ liệu hoặc tách môi trường thực hành để tránh hiểu nhầm.

## 11. Truy vết tới ca thử và bằng chứng, không chỉ tới tên tài liệu

Bộ ca cho REQ-01–03:

| Ca | Số tiền, đồng | Chứng từ | Kết quả kỳ vọng | Yêu cầu chính |
|---|---:|---|---|---|
| TC-01 | 0 | Thiếu | Dừng ở số tiền, không chọn cấp | REQ-01 v1 |
| TC-02 | -100.000 | Đủ | Từ chối số tiền, không chọn cấp | REQ-01 v1 |
| TC-03 | 12.000.000,5 | Đủ | Từ chối số không nguyên, không làm tròn, không chọn cấp | REQ-01 v1 |
| TC-04 | 12.000.000 | Thiếu | Trả lại bổ sung trước chọn/tạo cấp | REQ-02 v1 |
| TC-05 | 20.000.000 | Thiếu | Trả lại bổ sung trước chọn/tạo cấp | REQ-02 v1 |
| TC-06 | 19.999.999 | Đủ | Chọn trưởng bộ phận | REQ-03 v1 |
| TC-07 | 20.000.000 | Đủ | Chọn giám đốc | REQ-03 v1 |
| TC-08 | 20.000.001 | Đủ | Chọn giám đốc | REQ-03 v1 |

TC-04 và TC-05 cần dấu vết đủ để biết chưa từng tạo cấp trước trả lại. Nếu chỉ nhìn cấp hiện tại trống, có thể hệ thống đã chọn rồi xóa. Một liên kết tới ảnh màn hình cuối không đủ để kết luận REQ-02 đạt theo tiêu chí này.

Đừng đánh dấu các yêu cầu đáp ứng vì đã có tám ca được viết. Viết ca là chuẩn bị kiểm tra; chạy ca và có kết quả phù hợp mới tạo bằng chứng hành vi trong phạm vi đó. Bộ này cũng chưa tự chứng minh quyền ghi quyết định duyệt, mọi kênh nhập, tải hoặc mọi ngoại lệ của vận hành.

Một bằng chứng giả lập có thể được ghi như sau:

| Mã | Bản sản phẩm và phạm vi | Ca/kết quả | Liên kết yêu cầu | Kết luận và giới hạn |
|---|---|---|---|---|
| EV-01 | P1, môi trường thử, kênh web giả lập | TC-05 tạo giám đốc rồi trả lại và xóa cấp | REQ-02 v1 | Đã quan sát không đáp ứng trong tình huống; giữ dữ liệu, phiên bản và sự kiện |
| EV-02 | P2 sau sửa, cùng môi trường/phạm vi giả lập | TC-04/05 trả lại trước tạo cấp; các nhánh bị ảnh hưởng đã chạy theo bộ ghi nhận | REQ-02 v1 | Đạt trong bộ kiểm tra được ghi; chưa tự bao phủ kênh hoặc phạm vi khác |

EV-01 và EV-02 là **kịch bản kết quả do bài đặt ra**, không phải tool đã chạy kiểm thử thật. EV-02 không ghi đè EV-01; nó cho biết phần sửa trên bản mới được kiểm chứng thế nào. REQ-02 v1 không cần đổi nội dung nếu quy tắc vốn đúng và chỉ sản phẩm P1 làm sai.

Nếu sau sửa mới chỉ có lời thông báo “đã hoàn thành”, giữ bằng chứng hiện tại và trạng thái bản mới chờ kiểm chứng, không tạo EV-02 đạt khi chưa có kết quả. Một hạng mục công việc đóng chưa tự là bằng chứng yêu cầu được đáp ứng.

## 12. Quản lý thay đổi mà không làm mất bản đang áp dụng

Xét một thay đổi giả lập cho REQ-04 về dữ liệu đo chờ. Sau quan sát, nhóm muốn làm rõ sự kiện nào thể hiện bắt đầu xử lý thực tế. Đề bài không quy định chi tiết thao tác sản phẩm, nên cần chủ quy trình và chủ dữ liệu xác nhận, không tự chọn “mở màn hình” làm sự kiện chỉ vì dễ lấy.

Một luồng quản lý có thể là:

1. Tạo CHG-01, nêu phần cần làm rõ, nhu cầu, nguồn và ảnh hưởng nếu giữ mơ hồ.
2. Giữ nội dung và trạng thái phiên bản hiện tại; tạo ứng viên REQ-04 v2 nếu nội dung cần thay có ý nghĩa theo quy ước kho.
3. Phân tích nguồn sự kiện, hành vi người dùng, dữ liệu, báo cáo, quyền và phần đang dùng.
4. Đưa v2 tới chờ xác nhận cùng các cách hiểu, tiêu chí và việc còn mở.
5. Người có quyền quyết định nội dung và điều kiện áp dụng; nếu chưa đủ, trả lại phân tích hoặc hoãn theo cơ chế.
6. Liên kết công việc thực hiện và ca kiểm tra với đúng phiên bản được chọn.
7. Khi bản mới đủ điều kiện thay thế theo quyết định, ghi phạm vi và hiệu lực; bản cũ còn được lưu là đã thay thế trong phạm vi tương ứng.

Nếu v2 mới được xác nhận nhưng chưa đưa vào áp dụng, có thể tồn tại một bản mới đã chấp thuận cho tương lai và một bản cũ vẫn đang áp dụng ở hiện tại. Kho phải thể hiện điều kiện hiệu lực, không chỉ lọc “được xác nhận” rồi nhận cả hai như cùng áp dụng cho một hồ sơ.

Nếu các đơn vị áp dụng vào thời điểm khác nhau, quan hệ hiệu lực có thể cần bản ghi theo đơn vị hoặc bản phát hành. Một trạng thái toàn cục đơn lẻ không đủ diễn đạt. Có thể ghi v1 “đã bị thay thế ở phạm vi X, còn áp dụng ở Y” qua quan hệ có phạm vi, hoặc mô hình phiên bản riêng đã được thống nhất. Không tự buộc mọi nơi đổi cùng ngày để dễ quản lý bảng.

Không có dữ kiện cho phép tự đổi ngưỡng 20 triệu trong bài. Nếu một dự án thật có quyết định đổi ngưỡng, phải giữ chính sách, thời điểm và cách xử lý phiếu đang đi; dữ liệu lịch sử cần biết lần giao theo quy tắc nào. Không áp cấu hình mới lên quá khứ rồi xóa lỗi hoặc cấp giao đầu.

Khi chỉ phát hiện sản phẩm sai REQ-02, không cần tạo yêu cầu mới “cho phép tạo cấp rồi xóa” để khớp hành vi hiện có. Giữ quy tắc, ghi lỗi và xử lý theo bằng chứng. Thay đổi yêu cầu phải có lý do nghiệp vụ và thẩm quyền, không chỉ nhằm đóng ca thử thất bại.

## 13. Đường cơ sở yêu cầu và ảnh chụp phạm vi

Một **đường cơ sở yêu cầu** trong bài là tập phiên bản cùng quyết định được chọn làm mốc tham chiếu cho một phạm vi. Nó giúp đội biết đang thực hiện hoặc kiểm tra theo bộ nào. Nó khác đường cơ sở số đo vận hành như trung bình chờ trước thay đổi.

Ví dụ, BASE-01 cho một phạm vi thử có thể ghi REQ-01 v1, REQ-02 v1, REQ-03 v1 và các yêu cầu dữ liệu/quyền đã được xác nhận tương ứng trước khi áp dụng. Không tự đưa REQ-04 còn phân tích vào bộ được chấp thuận rồi coi phần chưa rõ đã biến mất.

Một bản cơ sở nên có:

| Thành phần | Nội dung |
|---|---|
| Mã, phiên bản và phạm vi | Đơn vị, kênh, bản sản phẩm hoặc đợt được xét |
| Tập yêu cầu | Đúng mã và phiên bản, không chỉ danh sách mã luôn trỏ tới bản mới nhất |
| Quy tắc và hiện vật liên quan | Phiên bản mô hình, bảng quyết định và nguồn có thẩm quyền |
| Quyết định | Ai xác nhận tập tham chiếu, khi nào, với điều kiện nào |
| Ngoại lệ/Gap | Phần chưa được chấp thuận hoặc chưa đủ bằng chứng, không che trong nhãn tổng |
| Thay đổi | CHG, bản cơ sở kế nhiệm và phần phạm vi hiệu lực |

Không phải mọi lần tiếp nhận ý tưởng đều cần tạo một bản cơ sở mới. Chọn khi có một quyết định hoặc một phạm vi cần đóng mốc để kiểm tra. Mức nghi thức phải phù hợp, nhưng vẫn phải biết bộ yêu cầu nào đã được dùng cho một bằng chứng hoặc bản phát hành.

Khi nhu cầu thay, có thể cập nhật qua cơ chế thay đổi và tạo bộ tham chiếu mới. Đường cơ sở không có nghĩa cấm thích ứng. Nó giúp biết đã đổi gì và tác động lên công việc, kiểm tra, chi phí, lịch cùng dữ liệu nào.

Một bản xuất hoặc ảnh chụp từ kho không tự là đường cơ sở đã được xác nhận. Nó có thể chỉ là bản báo cáo tại một thời điểm. Cần phân biệt hiện vật tổng hợp với quyết định chọn tập phiên bản làm mốc.

## 14. Phân quyền và nhật ký thay đổi của kho

Quản trị công cụ khác với quyền quyết định nghiệp vụ. Người có thể sửa cấu hình hệ thống không tự được chấp thuận yêu cầu thay chủ quy trình. Người tạo một bản ghi cũng không tự được xác nhận bản đó chỉ vì là chủ sở hữu kỹ thuật của dòng dữ liệu.

Một ma trận trách nhiệm giả lập có thể là:

| Hoạt động | Vai trò thực hiện/điều phối | Quyền hoặc xác nhận cần có |
|---|---|---|
| Tiếp nhận đề xuất | Người được phép gửi; BA hoặc người quản lý kho chuẩn hóa thông tin | Không tự đồng nghĩa đề xuất đã được ưu tiên hoặc chấp thuận |
| Sửa bản đang phân tích | Người được giao phân tích cùng các bên cung cấp thông tin | Ghi nguồn và thay đổi nghĩa; không sửa đè bản đã xác nhận |
| Xác nhận quy tắc/nội dung | Chủ quy trình hoặc người có thẩm quyền tương ứng | Quyết định gắn đúng phiên bản, phạm vi và điều kiện |
| Chọn phạm vi thực hiện | Người chịu trách nhiệm ưu tiên cùng đội và chủ sở hữu liên quan | Xem năng lực, phụ thuộc và các nghĩa vụ đã có |
| Ghi kết quả kiểm tra | Người thực hiện/quan sát theo kế hoạch | Có dữ liệu, phiên bản và hiện vật; không tự đổi kỳ vọng để biến ca sai thành đạt |
| Đổi hiệu lực hoặc ngừng áp dụng | Vai trò được tổ chức cho quyền quyết định phạm vi/chính sách | Phân tích tác động, chuyển tiếp, dữ liệu và trách nhiệm còn lại |
| Quản trị công cụ, quyền và sao lưu | Người quản trị theo phân công | Thực hiện quản trị không thay quyết định nghiệp vụ |

Tên người và sự phân tách cụ thể cần được tổ chức xác nhận. Bài không áp đặt rằng mỗi dòng phải là một cá nhân khác nhau. Nhưng nếu một người giữ nhiều vai trò, cần biết họ đang xác nhận theo quyền nào và có những điều kiện kiểm soát nào áp dụng.

Nhật ký thay đổi nên giữ mã đối tượng/phiên bản, giá trị hoặc nội dung trước-sau cần thiết, người thực hiện, thời điểm, lý do và liên kết quyết định. Không chỉ lưu “đã chỉnh sửa” mà không biết sửa điều gì có nghĩa nghiệp vụ.

Một lịch sử công cụ cho biết ai bấm chuyển cột chưa tự chứng minh người đó có quyền chấp thuận. Cần điều kiện chuyển và nguồn quyết định. Ngược lại, một quyết định hợp lệ nhưng chưa được phản ánh trong kho làm người thực hiện tiếp tục dùng sai bản; cần người chịu trách nhiệm cập nhật và kiểm tra đối chiếu.

Giữ quyền đọc phù hợp với nội dung kho. Khi bằng chứng có dữ liệu người dùng hoặc giao dịch, liên kết phải tôn trọng quyền của nơi lưu nguồn; không sao chép dữ liệu vượt phạm vi chỉ để mọi người mở được một báo cáo. Cần thiết kế cách xem bằng chứng hoặc bản được phép dùng cho vai trò liên quan.

Bản sao lưu, phục hồi và cách xuất dữ liệu nên được xác định theo nhu cầu làm việc. Có thể kiểm tra rằng mã, phiên bản, liên kết và hiện vật quan trọng còn tra lại được sau một lần phục hồi mẫu được phép. Bài không đặt thời hạn lưu pháp lý hoặc chính sách hủy cụ thể chưa được cung cấp.

Lưu trữ lịch sử khác với xóa yêu cầu. Một yêu cầu không còn áp dụng vẫn có thể cần để giải thích hành vi của bản cũ, quyết định quá khứ hoặc dữ liệu phiếu đã xử lý. Khi ẩn khỏi màn hình công việc hằng ngày, vẫn giữ trạng thái, lý do và cách tra theo quyền.

## 15. Kho yêu cầu cho số đo cần giữ đúng nghĩa sự kiện

REQ-04 và REQ-05 phải dẫn tới định nghĩa và dữ liệu, không chỉ một thẻ “có dashboard”. Các định nghĩa trong tình huống:

**Chờ của phiếu đã bắt đầu = thời điểm bắt đầu xử lý thực tế − thời điểm giao vào hàng duyệt lần đầu.**

Nếu đổi cấp, giữ lần giao đầu để không xóa chờ trước sửa. Có thể đo từng chặng nhưng phải đặt tên và công thức riêng. Không dùng hoàn tất thay bắt đầu. Phiếu chưa bắt đầu cần số lượng và tuổi hàng chờ tại mốc chốt; phiếu đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu, không phải chưa bắt đầu. Không gán cả hai bằng 0.

Thời gian lập phiếu hoặc bổ sung chứng từ trước khi đủ điều kiện vào hàng duyệt cần đo riêng nếu xét toàn trình. Chờ của hồ sơ không tự là giờ người làm việc có thể nhân với đơn giá nhân sự.

**Tỷ lệ sai cấp = số phiếu đủ điều kiện giao sai cấp ở lần đầu / số phiếu đủ điều kiện đã giao lần đầu.**

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ; mỗi mã phiếu tính một lần. Sửa đúng sau đó không xóa lỗi đầu tiên. Giao phiếu chưa hợp lệ hoặc thiếu chứng từ là lỗi kiểm soát đầu vào, báo riêng và không nằm trong mẫu số trên. Mẫu số bằng 0 thì tỷ lệ chưa xác định, không báo 0%.

### Nhật ký MEASURE độc lập

Bảng dưới chỉ phục vụ luyện truy vết và phép tính, **không phải kết quả EV-01, EV-02 hoặc một lần triển khai thật**. Sáu mã phiếu duy nhất được gửi trong [08:00, 09:00), chốt quan sát 10:00 cùng ngày, dùng phút lịch. Mọi mốc bảng cùng ngày. Dấu “—” có ý nghĩa theo trạng thái, không phải số 0.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao đầu | Bắt đầu | Trạng thái tại mốc chốt |
|---|---:|---|---|---|---|---|
| M01 | 12.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 | Đã bắt đầu |
| M02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:30 | Sửa giám đốc 09:15 rồi bắt đầu |
| M03 | 25.000.000 | Đủ | Giám đốc | 09:10 | — | Chưa bắt đầu |
| M04 | 18.000.000 | Đủ | Trưởng bộ phận | 09:20 | — | Xác nhận đã bắt đầu nhưng thiếu mốc |
| M05 | 12.000.000 | Thiếu | Giám đốc | 09:25 | — | Chưa bắt đầu; bị giao khi thiếu chứng từ |
| M06 | 0 | Thiếu | — | — | — | Dừng sửa số tiền, chưa chọn cấp |

Đối chiếu:

- M01–M04 là bốn phiếu đủ điều kiện đã giao. M02 sai lần đầu vì đúng 20 triệu cần giám đốc; sai cấp **1/4 = 25%**.
- M01 chờ 10 phút, M02 25 phút tính từ 09:05. Trung bình **hai phiếu đủ điều kiện có đủ mốc** là **17,5 phút**.
- M03 là một phiếu đủ điều kiện chưa bắt đầu, tuổi hàng chờ **50 phút** tại 10:00.
- M04 là một phiếu đủ điều kiện đã bắt đầu nhưng thiếu mốc; không xếp vào chưa bắt đầu và không gán 0.
- M05 là một lỗi giao thiếu chứng từ, báo riêng. M06 chưa hợp lệ về số tiền, chưa giao và không thuộc mẫu số sai cấp.

REQ-04 cần ca xác nhận các nhóm bắt đầu/chưa bắt đầu/thiếu mốc và phép tính chờ; REQ-05 cần cấp đầu, lịch sử và mẫu số. Bảng dữ liệu có thể hỗ trợ cả hai, nhưng không làm hai yêu cầu thành cùng một nội dung hoặc cho phép một yêu cầu đạt bù một yêu cầu chưa đủ.

Nếu công cụ chỉ lưu cấp hiện tại hoặc thời điểm hoàn tất, kho phải thể hiện Gap nguồn và việc xử lý, không tự điền các trường còn thiếu. Nếu bảng báo cáo được tính đúng trên mẫu này, chỉ ghi bằng chứng trong phạm vi mẫu; chưa chứng minh nguồn vận hành ghi sự kiện đúng hay quyền đọc đã đạt.

Có thể dùng SQL để đối chiếu mã, lịch sử và số lượng khi đã có lược đồ và dữ liệu nguồn thật. Bài không cung cấp lược đồ thật nên không tuyên bố đã chạy truy vấn. Mẫu nhỏ cũng không chứng minh giảm chờ, lợi ích tài chính hoặc tác động của một bản sản phẩm.

## 16. Thiết lập kho theo từng bước và kiểm tra nó có dùng được không

Một cách triển khai trong phạm vi được cho phép:

1. Chốt mục đích, phạm vi, người dùng và loại quyết định cần hỗ trợ.
2. Chọn nơi giữ nội dung có thẩm quyền cùng cách liên kết công việc, mô hình, ca thử và hiện vật.
3. Thống nhất mã, phiên bản, từ điển thuộc tính và trường tối thiểu theo từng bước.
4. Định nghĩa trạng thái, quan hệ chuyển, điều kiện, vai trò và bằng chứng; tách các chiều khi cần.
5. Chọn một tập nhỏ đại diện để nhập, gồm đề xuất, yêu cầu được xác nhận, phản hồi lỗi và bản thay thế.
6. Thử đi qua tiếp nhận, phân tích, xác nhận, thực hiện, kiểm chứng, thay đổi và ngừng trong mô phỏng.
7. Kiểm tra người đọc tìm được bản đang áp dụng, quyết định và hiện vật; người sửa không ghi đè bản đã xác nhận.
8. Điều chỉnh quy ước, phân công quản lý và nhịp kiểm tra theo mức thay đổi thực tế.
9. Mở rộng dữ liệu theo kế hoạch, giữ ánh xạ mã cũ nếu chuyển từ nơi khác.

Trước chuyển dữ liệu từ nhiều nguồn, cần kiểm tra bản trùng, mã, phiên bản, trạng thái và quyền. Không gộp hai yêu cầu chỉ vì tiêu đề giống nhau khi phạm vi hoặc quy tắc khác. Nếu hai bản mô tả cùng một nội dung, chọn cách hợp nhất có quyết định, giữ nguồn và liên kết, không xóa phần có lịch sử cần tra.

Các câu hỏi kiểm tra kho:

| Câu hỏi | Dấu hiệu cần xử lý |
|---|---|
| Phiên bản nào đang được phép áp dụng cho phạm vi X? | Có nhiều bản xác nhận nhưng thiếu hiệu lực hoặc quyết định chuyển tiếp |
| Yêu cầu nào đang chờ ai? | Trạng thái chờ không có người hoặc câu hỏi cần quyết định |
| Yêu cầu bắt buộc nào chưa có ca hoặc bằng chứng phù hợp? | Chỉ có đường dẫn chung, ca chưa chạy hoặc bằng chứng khác phiên bản |
| Task đã đóng nhưng kiểm chứng ra sao? | Trạng thái thực hiện xanh, kết quả yêu cầu chưa có hoặc đang thất bại |
| Bản thay thế có quay lại được bản cũ không? | Mất lịch sử, bản cũ bị ghi đè hoặc liên kết không còn mở được |
| Phần tạm hoãn có điều kiện xem lại không? | Trở thành nơi cất việc vô thời hạn không ai quyết định |
| Người có quyền quản trị có đang tự xác nhận nghiệp vụ không? | Quyền công cụ bị nhầm với thẩm quyền nội dung |
| Yêu cầu ngừng có nghĩa vụ hoặc hệ thống vẫn phụ thuộc không? | Trạng thái kết thúc nhưng chưa phân tích phần sử dụng và dữ liệu còn lại |

Không có một ngưỡng “quá hạn” chung cho mọi yêu cầu. Có thể thống nhất mốc hoặc mức ưu tiên theo loại quyết định và mức tác động. Tuổi bản ghi giúp phát hiện cần hỏi, không tự chứng minh người phụ trách làm kém hoặc yêu cầu không còn giá trị.

Số lượng yêu cầu ở trạng thái được xác nhận không tự là giá trị đã tạo. Có thể dùng số bản đang chờ, tỷ lệ có truy vết hoặc liên kết thiếu để quản lý kho, nhưng cần hiểu mẫu số và ý nghĩa. Đừng đẩy trạng thái lên nhanh để làm đẹp báo cáo nếu bằng chứng không thay đổi.

Kho phải hỗ trợ công việc thật: trả lời câu hỏi về phạm vi, quy tắc, thay đổi và kiểm chứng đủ nhanh, đủ tin cậy. Nếu nhiều trường không được dùng, xem lại nhu cầu thông tin và cách tổng hợp; không bắt nhập giá trị giả cho đủ biểu mẫu.

## 17. Bài tập thực hành

Hãy làm phần đề trước khi xem tự đối chiếu ở mục 18. Tất cả tình huống là giả lập. Chỉ thiết kế trong phạm vi bài; không cần chọn công cụ thương mại hoặc truy cập hệ thống thật.

### Bài tập 1 — Thiết kế bản ghi và nguồn có thẩm quyền

Đề xuất thuộc tính của một yêu cầu trong kho duyệt, nêu phần tối thiểu lúc tiếp nhận, trước xác nhận và trước kết luận đáp ứng. Phân biệt mã yêu cầu, phiên bản, hạng mục thực hiện, ca thử và bằng chứng.

Nếu nội dung được giữ trong kho nhưng kết quả thử ở nơi khác, cần thông tin gì trong liên kết để người khác kiểm tra đúng bản? Không tự sao chép dữ liệu vượt quyền chỉ để hoàn thiện bảng.

### Bài tập 2 — Viết từ điển trạng thái

Chọn ít nhất sáu trạng thái của mô hình mục 6. Với mỗi trạng thái, ghi ý nghĩa, người xử lý, điều kiện vào/ra và hiện vật. Phải phân biệt chờ xác nhận với được xác nhận, tạm hoãn với không chấp thuận, được thay thế với ngừng áp dụng.

Nếu yêu cầu đã được xác nhận nhưng công việc thực hiện bị hoãn, có nhất thiết kéo nội dung sang tạm hoãn không? Nêu cách lưu rõ hơn theo các chiều thông tin.

### Bài tập 3 — Xử lý lỗi sản phẩm mà không sửa sai yêu cầu

REQ-02 v1 đúng quy tắc và đang được xác nhận trong kho mô phỏng. EV-01 cho thấy P1 tạo cấp giám đốc cho phiếu 20 triệu thiếu chứng từ rồi trả lại và xóa.

Nêu trạng thái nội dung, kết quả kiểm chứng và công việc cần tạo/liên kết. Có được đổi REQ-02 thành không chấp thuận, hoặc sửa quy tắc thành “được tạo rồi xóa” để đóng phát hiện không? Sau lời thông báo sửa chưa có phép thử, cập nhật gì và giữ gì?

### Bài tập 4 — Bản mới được xác nhận nhưng chưa có hiệu lực

Giả định một bản nội dung v2 được chấp thuận cho tương lai, v1 vẫn áp dụng ở phạm vi hiện tại cho tới khi đủ điều kiện chuyển tiếp. Chưa có ngày hiệu lực cụ thể trong đề.

Thiết kế bản ghi thể hiện hai thông tin đó, các liên kết và điều kiện cần xác nhận. Vì sao chỉ lọc trạng thái được xác nhận chưa đủ để biết bản đang áp dụng? Không tự đặt ngày hoặc tuyên bố mọi đơn vị đã chuyển.

### Bài tập 5 — Truy vết bộ ca

Gắn TC-01–TC-08 với REQ-01–03 và quy tắc tương ứng. Với TC-05, nêu đầu vào, kết quả và hiện vật cần đủ để phân biệt chưa tạo cấp với đã tạo rồi xóa.

Một người đánh dấu cả ba yêu cầu “đã đáp ứng” vì đã viết đủ tám ca. Hãy sửa kết luận, nêu khác biệt giữa có ca, ca đã chạy và có bằng chứng đạt trong phạm vi.

### Bài tập 6 — Số đo và trạng thái bằng chứng

Dùng MEASURE, tính sai cấp, trung bình chờ đúng nhóm, số/tuổi chưa bắt đầu, số thiếu mốc và lỗi đầu vào. Nêu dữ liệu REQ-04/05 cần giữ.

Nếu chỉ có cấp hiện tại, giao gần nhất và hoàn tất, có thể tự thay vào để ghi kiểm chứng đạt không? Nếu mẫu tính đúng nhưng nguồn thật chưa kiểm tra, trạng thái bằng chứng phải ghi thế nào?

### Bài tập 7 — Kiểm tra một bản cơ sở yêu cầu

Một bản xuất chỉ có các mã REQ-01–REQ-07, không có phiên bản, phạm vi, quyết định hoặc điều kiện. Nó được đặt tên “Baseline chính thức”, trong khi REQ-04 còn phân tích và REQ-07 tạm hoãn.

Nêu các thiếu sót, cách phân biệt bản báo cáo với tập tham chiếu được xác nhận và cách lưu phần chưa được nhận. Không tự coi đổi tên tệp là tạo thẩm quyền chấp thuận.

### Bài tập 8 — Kho có quản trị nhưng quyền nghiệp vụ chưa rõ

Người quản trị công cụ có thể chuyển mọi cột và đã kéo một đề xuất vào được xác nhận vì đội cần bắt đầu. Không có người có quyền nghiệp vụ, quyết định hay bằng chứng khác.

Lập bản ghi vấn đề và đề xuất xử lý: trạng thái đang được hiển thị không có nghĩa gì được chứng minh, ai cần tham gia, giữ lịch sử thế nào và có thể tiếp tục phần độc lập nào khi được phép. Không tự hứa người quản trị có quyền chấp thuận chính sách.

## 18. Gợi ý tự đối chiếu

### Bài tập 1

Lúc nhận cần mã, phiên bản, mô tả, nguồn, phạm vi sơ bộ và người xử lý. Trước xác nhận cần nội dung, quy tắc, tiêu chí, tác động, phần còn mở cùng người có quyền quyết định. Trước kết luận đáp ứng cần bản sản phẩm, môi trường, dữ liệu, ca, kết quả và giới hạn.

Mã ổn định nhận diện yêu cầu; phiên bản nhận diện nội dung. Hạng mục là phần làm, ca là cách kiểm tra, bằng chứng là kết quả quan sát. Liên kết tới nơi khác nên giữ mã, phiên bản, phạm vi, mốc và cách tra hiện vật, không chỉ một trang luôn bị ghi đè. Quyền đọc bằng chứng phải được tôn trọng, có cách cung cấp hiện vật phù hợp cho vai trò chứ không tự mở toàn bộ dữ liệu.

### Bài tập 2

Một từ điển tốt nói rõ chờ xác nhận là phiên bản đã chuẩn bị để người có quyền xem; được xác nhận cần quyết định và phạm vi. Tạm hoãn cần lý do/điều kiện quay lại, còn không chấp thuận là kết luận không nhận. Được thay thế cần bản kế nhiệm và hiệu lực; ngừng áp dụng cần quyết định kết thúc cùng tác động còn lại.

Nếu nội dung vẫn được chấp thuận nhưng triển khai bị hoãn, có thể giữ nội dung được xác nhận và ghi trạng thái thực hiện tạm hoãn cùng lý do, người quyết định và điều kiện xem lại. Không dùng một cột để làm như chính quy tắc không còn được nhận. Các trạng thái và quyền phải được thống nhất theo mô hình chọn, không bấm chuyển tùy cách hiểu của mỗi người.

### Bài tập 3

REQ-02 v1 vẫn là nội dung được xác nhận trong tình huống; quan hệ kiểm chứng với P1 có kết quả không đáp ứng. Tạo/liên kết lỗi và công việc sửa, yêu cầu, ca, bằng chứng, tác động tới phần dùng và người cần quyết định hành động theo quyền.

Không đổi nội dung đúng thành không chấp thuận chỉ vì sản phẩm sai. Không sửa quy tắc để hợp thức hóa tạo cấp trước trả lại. Khi mới báo sửa, ghi bản mới đã cung cấp/chờ kiểm chứng nếu có đủ căn cứ cho trạng thái đó; giữ EV-01 và lịch sử. Chỉ thêm bằng chứng đạt sau chạy lại đúng phạm vi và các ca bị ảnh hưởng, không ghi đè kết quả thất bại.

### Bài tập 4

Kho cần đúng mã/phiên bản, quyết định chấp thuận v2, phạm vi dự kiến, trạng thái áp dụng hiện tại v1, điều kiện chuyển và người xác nhận hiệu lực. Có thể dùng quan hệ phiên bản với phạm vi/bản sản phẩm để diễn đạt, không cần ép mọi thông tin vào một ô.

“Được xác nhận” trả lời nội dung đã được chấp thuận, chưa tự cho biết áp dụng ở đâu và khi nào. Khi đủ điều kiện thay thế, lưu phạm vi và mốc thực, nối bản cũ/mới. Không tự gán ngày hiệu lực hoặc kéo mọi đơn vị sang mới khi chưa có quyết định/bằng chứng.

### Bài tập 5

TC-01–03 kiểm tra REQ-01/BR-01; TC-04–05 kiểm tra REQ-02/BR-02; TC-06–08 kiểm tra REQ-03/BR-03. TC-05 có số tiền 20 triệu nguyên dương, thiếu chứng từ; phải trả lại trước chọn/tạo cấp. Cần đầu vào, mã phiếu/lần gửi, phiên bản, trạng thái và dấu vết phù hợp để đọc trình tự, không chỉ ảnh cuối trống cấp.

Viết đủ ca là có kế hoạch kiểm tra. Ca đã chạy có thể đạt, không đạt hoặc thiếu bằng chứng. Chỉ kết quả phù hợp có hiện vật, môi trường và giới hạn mới chứng minh yêu cầu trong phạm vi được kiểm tra. Chưa tự chứng minh mọi kênh, quyền duyệt, tải hoặc dữ liệu ngoài bộ này.

### Bài tập 6

M01–M04 là bốn phiếu đủ điều kiện đã giao. M02 sai lần đầu nên **1/4 = 25%**. Chờ M01 10 phút, M02 25 phút từ 09:05; trung bình hai phiếu tính được **17,5 phút**. M03 chưa bắt đầu, tuổi **50 phút**. M04 đã bắt đầu nhưng thiếu mốc. M05 là một lỗi giao phiếu thiếu chứng từ báo riêng; M06 chưa hợp lệ và chưa giao.

Cần mã phiếu, trạng thái đủ điều kiện, cấp giao đầu, lịch sử, giao đầu, bắt đầu thực tế và trạng thái chưa bắt đầu/thiếu dữ liệu. Cấp hiện tại và giao gần nhất có thể che lỗi hoặc đặt lại chờ; hoàn tất không thay bắt đầu. Không tự thay để đánh dấu đạt.

Nếu phép tính đúng trên mẫu, ghi đạt trong phạm vi mẫu về kết quả đối chiếu đó. Nguồn thật chưa được kiểm tra thì giữ phần chưa chứng minh, cần dữ liệu và phép kiểm tra liên quan. Mẫu không xác nhận hiệu quả đầu tư hay giờ nhân sự giải phóng.

### Bài tập 7

Tên tệp không chứng minh có một quyết định. Thiếu phiên bản nên không biết nội dung tham chiếu; thiếu phạm vi và người/điều kiện xác nhận nên không biết bộ nào được phép dùng. Trạng thái từng bản cũng chưa đồng nhất với việc được nhận vào một tập đã chốt.

Có thể coi bản đó là báo cáo hiện tại có giới hạn. Để có tập tham chiếu được xác nhận, cần chọn đúng phiên bản và hiện vật liên quan, người có quyền, phạm vi, điều kiện cùng phần chưa được chấp thuận. REQ-04/07 phải giữ rõ phần còn phân tích hoặc hoãn; không biến chúng thành xác nhận chỉ bằng cách đưa vào danh sách. Các phần cần có trước dùng thật vẫn phải được xử lý theo yêu cầu, không bỏ vì chưa nằm trong tập.

### Bài tập 8

Nhật ký cho thấy một thao tác quản trị, chưa có bằng chứng chấp thuận nghiệp vụ hợp lệ. Cần ghi mã/phiên bản, ai chuyển, lý do, quyền và quyết định còn thiếu; giữ lịch sử thay vì xóa thao tác. Đưa tới người quản lý kho và người có thẩm quyền nội dung để xác minh, sửa trạng thái hiển thị hoặc hoàn thành quyết định theo cơ chế được phép, với dấu vết rõ.

Không tự nhận nội dung đã được xác nhận chỉ vì công cụ cho phép chuyển. Đội có thể tiếp tục việc độc lập hoặc bản thử giới hạn nếu được cho phép và có điều kiện đầu vào đủ, nhưng không dùng nhãn sai để phát hành hoặc cam kết phần cần quyết định. Chủ quyền công cụ không tự là chủ chính sách.

## 19. Mẫu hồ sơ gọn để tiếp tục quản lý vòng đời

Có thể bắt đầu với ba phần liên kết, rồi mở rộng khi có nhu cầu:

| Phần | Nội dung tối thiểu |
|---|---|
| Danh mục và nội dung | Mã, phiên bản, loại, tiêu đề, phạm vi, nội dung, nguồn, chủ sở hữu, trạng thái, tiêu chí và liên kết |
| Quyết định và lịch sử | Bản trước/sau, lý do, người, mốc, thẩm quyền, điều kiện, hiệu lực, thay thế hoặc ngừng |
| Thực hiện và bằng chứng | Hạng mục, bản sản phẩm, phạm vi, môi trường, ca, quan sát, kết luận, giới hạn và phần cần xử lý |

Không nhất thiết ba phần là ba tệp. Có thể là bảng quan hệ, các trang của một công cụ hoặc các hiện vật có mã. Điều quan trọng là không dùng sao chép tự do thay cho phiên bản và truy vết.

Kho yêu cầu có ích khi nó giúp tìm đúng nội dung đang áp dụng, hiểu vì sao một quyết định được đưa ra và thấy phần nào chưa được chứng minh. Khi trạng thái gắn với điều kiện, thẩm quyền và bằng chứng, BA có thể hỗ trợ thay đổi thích ứng mà vẫn giữ sự nhất quán giữa nhu cầu, quy trình, quy tắc, công việc và kết quả nghiệm thu.
