# Chuẩn bị hướng dẫn, đào tạo và hỗ trợ theo từng nhóm người dùng

## 1. Mục tiêu của bài học

Một bộ tài liệu dài và một buổi giới thiệu chung có thể chưa giúp người dùng làm việc sau chuyển đổi. Người gửi phiếu cần biết sửa dữ liệu hoặc bổ sung ở đâu; người duyệt cần hiểu tác vụ nào thuộc quyền; hỗ trợ cần nhận ra kết quả chưa rõ để không hướng dẫn gửi lại gây tác động trùng. Các nhóm cần một phần kiến thức chung nhưng khác nhiệm vụ, cách thực hành và điểm cần trợ giúp.

BA cần nối **nhóm người dùng → nhiệm vụ/quyền → thay đổi cần học → hướng dẫn → thực hành → bằng chứng → nơi hỗ trợ**. Chuẩn bị này đi cùng UAT và chuyển tiếp: tài liệu đúng phải khớp bản đang dùng, còn người nhận hỗ trợ phải biết việc nào đang ở hệ thống nào.

Sau bài này, người học có thể:

- Phân nhóm theo nhiệm vụ, phạm vi quyền và điều kiện sử dụng, có căn cứ thay vì suy từ chức danh hoặc độ tuổi.
- Chọn hướng dẫn tra nhanh, đào tạo thực hành và hỗ trợ phù hợp từng nhóm.
- Viết một hướng dẫn công việc có điều kiện đầu, bước, kết quả, ngoại lệ và giới hạn quyền.
- Thiết kế bài thực hành có kết quả quan sát được; phân biệt tham dự với tự thực hiện đúng.
- Chuẩn bị tiếp nhận, phân loại và bàn giao yêu cầu hỗ trợ có định danh và người nhận.
- Quản lý phiên bản, hồ sơ đang mở và tài liệu sau chuyển đổi; đo phần học được và kết quả vận hành với giới hạn rõ.

Mọi tên nhóm/tài khoản, mã tài liệu, trạng thái, kênh hỗ trợ, lịch và cách phân trách nhiệm bổ sung trong bài là **giả lập hoặc đề xuất**, không phải năng lực hay chính sách sẵn có của tổ chức. Quy tắc/dữ kiện nguồn được nêu tại từng ca. Không gửi lời mời đào tạo, thông báo, yêu cầu hỗ trợ hoặc giao dịch thật trong bài.

## 2. Xác định cần học gì trước khi chọn cách đào tạo

### 2.1. Tìm khoảng trống của công việc

Bắt đầu từ quy trình cũ/mới, kết quả UAT, thao tác quan sát được, câu hỏi hỗ trợ và trao đổi với người đại diện của nhóm. Cần biết việc nào đổi, việc nào ít làm nhưng quan trọng, người dùng có thể tra khi làm hay phải nhận biết ngay, và lỗi nào sản phẩm phải ngăn.

| Phát hiện giả lập | Loại khoảng trống cần xác minh | Hướng xử lý phù hợp |
|---|---|---|
| người gửi không hiểu Trả bổ sung cần làm gì | cách hiểu trạng thái/hướng dẫn hoặc thiết kế phản hồi | làm rõ nội dung, thử nhiệm vụ bổ sung, cung cấp thẻ công việc |
| hệ thống chọn sai cấp ở 20 triệu | thực thi/expected trái nguồn | sửa và kiểm chứng, đào tạo không thay sửa lỗi |
| tải tệp bị coi là đủ dù chưa xác minh | nghĩa/nguồn dữ liệu hoặc thao tác chưa rõ | xác nhận cơ chế FULL và sửa tài liệu/thực thi liên quan |
| người duyệt không có tác vụ do sai mapping quyền | cấu hình/quyền hoặc dữ liệu chuyển | xử lý nguồn quyền/quan hệ, không dạy dùng tài khoản người khác |
| người dùng ít làm cần tìm lại thao tác | nhu cầu tra cứu tại lúc làm | hướng dẫn ngắn có phiên bản và nơi tìm rõ |
| hỗ trợ bảo cứ gửi lại khi timeout | thiếu hợp đồng kết quả/định danh và cách xử lý | chuẩn bị đường tra/đối soát, thực hành kết quả chưa biết |

Không gọi mọi vấn đề là người dùng chưa được đào tạo. Hướng dẫn có thể giúp dùng đúng một luồng hợp lệ; nó không làm luồng sai trở nên chấp nhận được. Các tiêu chuẩn đào tạo của CDC cũng bắt đầu từ xác định nhu cầu, chọn mục tiêu/phương pháp và đánh giá gắn với việc cần học; đây là tham khảo phương pháp, không phải quy định bắt buộc cho module BA. Xem [CDC Quality Training Standards](https://www.cdc.gov/training-development/php/qts/).

### 2.2. Phân nhóm theo nhiệm vụ và điều kiện sử dụng

Một người có thể thuộc nhiều nhóm, ví dụ vừa tạo phiếu của mình vừa xử lý tác vụ thuộc phạm vi được giao. Hãy gắn nội dung theo hành động/quyền đang có; không mặc định học hết mọi vai trò sẽ được cấp tất cả quyền.

Các chiều nên khảo sát:

- Nhiệm vụ thực tế, tần suất và hậu quả khi làm sai.
- Vai trò, quan hệ với hồ sơ/phòng, trạng thái được phép và hiệu lực quyền.
- Kiến thức đã có, phần đổi so với cách cũ và các thuật ngữ dễ hiểu khác nhau.
- Thiết bị/kết nối, nơi làm việc, ca làm và khả năng dành thời gian học.
- Ngôn ngữ, định dạng và nhu cầu tiếp cận nội dung, được xác nhận với người dùng.
- Người mới, người thay thế, người ít dùng và người đang có hồ sơ mở qua mốc chuyển.

Không suy rằng người lớn tuổi yếu công nghệ hoặc quản lý luôn không cần thực hành. Cũng không kết luận không ai cần hỗ trợ chỉ vì nhóm UAT tự nguyện dùng tốt. GOV.UK khuyến nghị nghiên cứu nhu cầu trợ giúp, có thể liên quan kỹ năng, sự tự tin hay khả năng tiếp cận; bài chỉ tham khảo cách nhận diện nhu cầu, không áp quy định dịch vụ công Anh cho tổ chức. Xem [GOV.UK — Assisted digital support](https://www.gov.uk/service-manual/helping-people-to-use-your-service/assisted-digital-support-introduction).

### 2.3. Lập mục tiêu bằng hành động kiểm tra được

“Hiểu hệ thống mới” khó dùng để chọn bài học hoặc đánh giá. Viết như: “với một phiếu bị trả bổ sung, người gửi tìm đúng lý do, bổ sung vào đúng hồ sơ/lần và nhận biết kết quả tiếp theo”; hoặc “khi chưa xác nhận kết quả tạo tác vụ, hỗ trợ tra cùng ý định, không hướng dẫn tạo mới tùy ý”.

Mục tiêu nên nói điều kiện, hành động và kết quả có thể quan sát. Hành động ít gặp nhưng sai sẽ duyệt sai thẩm quyền, hoàn tiền trùng hoặc mất dữ liệu cần có thực hành/điểm kiểm tra phù hợp. Một bài trắc nghiệm nhớ tên nút chưa chứng minh người dùng thực hiện được việc đó.

## 3. Ma trận nhóm–nhiệm vụ–tài liệu–hỗ trợ

### 3.1. Ca phiếu và nguồn quy tắc chung

Quy tắc nguồn:

1. Số tiền trước tiên phải là **số nguyên dương**, đơn vị đồng.
2. Tiền hợp lệ nhưng thiếu chứng từ: **trả bổ sung trước khi chọn cấp duyệt**.
3. Tiền hợp lệ và đủ chứng từ: dưới 20000000 đồng trưởng bộ phận; từ 20000000 đồng giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp; định nghĩa cụ thể cần được xác nhận.

FULL trong ví dụ là đã được xác minh đủ cho đúng bộ chứng từ/bản. Upload thành công hoặc hasAttachment chưa tự là FULL. MISSING là thiếu đã xác nhận; UNKNOWN/lỗi nguồn chưa tự là đủ hoặc thiếu. Hướng chờ xác minh cho UNKNOWN là **đề xuất cần chốt**. Tài liệu chỉ được hướng dẫn theo cơ chế đã có nguồn, không tự tạo bước/người xác minh như tính năng đã sẵn.

Đúng 20000000/FULL thuộc giám đốc. Không làm tròn hoặc dạy sửa số tiền để đi cấp khác. Quy tắc được hệ thống kiểm tra ở nơi chịu trách nhiệm; trí nhớ người dùng không thay kiểm soát thực thi.

### 3.2. Ma trận mẫu

Các nhóm/trách nhiệm dưới là **đề xuất để học**, cần xác nhận với tổ chức. Quyền xem hồ sơ phòng khác, cấm tự duyệt, duyệt thay hoặc ủy quyền chưa được nguồn bài cho; phải được làm rõ trước khi thành nội dung đào tạo.

| Nhóm | Nhiệm vụ và điều phải nhận biết | Hướng dẫn/đào tạo đề xuất | Bài thực hành và bằng chứng | Hỗ trợ cần có |
|---|---|---|---|---|
| Người tạo/gửi phiếu | nhập tiền, nộp, đọc kết quả, bổ sung đúng hồ sơ | thẻ nộp/bổ sung; thực hành đường sai dữ liệu và bị trả | tự sửa tiền sai, tìm lý do/bổ sung, giữ liên kết hồ sơ; ghi mức trợ giúp | nơi hỏi thao tác, lỗi dữ liệu và kết quả chưa rõ |
| Người xác minh được giao | kiểm tra chứng từ cho đúng bộ/bản theo nguồn | hướng dẫn tiêu chí/xác minh; ví dụ đủ/thiếu/chưa biết | phân biệt có tệp với đã đủ, ghi kết quả đúng bản trong quyền | chủ nguồn/tiêu chí khi chưa xác định, hỗ trợ kỹ thuật khi lỗi |
| Trưởng bộ phận | xử lý tác vụ thuộc cấp/phạm vi được giao | thẻ xử lý tác vụ, mốc/chính sách quyết định | đúng dưới ngưỡng/FULL; nhận biết ca 20 triệu không thuộc cấp này | sai người nhận/cấp, quyền và tác vụ chưa xuất hiện |
| Giám đốc | xử lý tác vụ từ ngưỡng theo quyền đã chốt | thẻ theo tác vụ, dữ kiện/bản, quyền và ngoại lệ | ca đúng 20 triệu, tác vụ/bản cũ hoặc không thuộc quyền | chủ nghiệp vụ/đội quyền, không tự dùng quyền cao để sửa mọi thứ |
| Đầu mối hỗ trợ/nhân sự hỗ trợ tại đơn vị | phân loại hỏi cách dùng, lỗi, quyền, chưa rõ kết quả | cây hỏi đáp, mẫu ghi nhận và cách bàn giao | đóng vai ca mất phản hồi/sai quyền, nối đúng hồ sơ/ý định | danh sách người nhận theo loại, giờ phục vụ/người thay thế được xác nhận |
| Vận hành/tích hợp | tra trạng thái/tác động, đối soát trong quyền | runbook kỹ thuật tách khỏi hướng dẫn người dùng | nguồn có tác vụ nhưng UI chưa biết; retry không thêm tác động | chủ hệ thống/nguồn ngoài và cơ chế chuyển cấp xử lý |
| Quản lý theo dõi/người nhận báo cáo | đọc đúng tập đo, phần mở/thiếu log, quyết định trong phạm vi | hướng dẫn đọc báo cáo và giới hạn | phân biệt chờ đã kết thúc/tuổi mở, tỷ lệ quan sát/toàn tập | chủ chỉ số/nguồn dữ liệu, không tự sửa hồ sơ cho tổng khớp |

Đầu mối hỗ trợ được đào tạo không tự có quyền thao tác thay. Người có kinh nghiệm tại đơn vị giúp hỏi đáp trong phần được giao; các vấn đề chính sách hoặc tác động tiền/tác vụ phải tới đúng người nhận. Tránh biến mọi câu hỏi thành việc BA xử lý vô thời hạn.

### 3.3. Nội dung chung và phần riêng phải khớp

Nội dung chung có thể gồm nguồn quy tắc, nghĩa trạng thái, hồ sơ đang dùng hệ thống nào, nơi tìm hướng dẫn đúng bản và cách yêu cầu hỗ trợ. Phần riêng giải quyết hành động của từng nhóm; người gửi không cần xem cấu hình retry hoặc SQL để biết chờ kết quả.

Một nhiệm vụ nhiều nhóm nên có điểm bàn giao nhất quán: người gửi thấy Trả bổ sung, người xác minh thấy cùng bộ/bản, người duyệt thấy tác vụ đúng cấp. Nếu mỗi tài liệu dùng nghĩa khác cho Hoàn tất, buổi học liên nhóm có thể phát hiện mâu thuẫn, nhưng phải sửa nguồn/tài liệu/thực thi liên quan, không chỉ giải thích miệng trong lớp.

Quyền nghiệp vụ, quyền quản trị và quyền hỗ trợ cần được ghi riêng. Được xem log không tự được duyệt; được tạo tài khoản không tự được xác minh FULL; đã tham dự đào tạo không tự thay quyết định cấp quyền.

## 4. Viết hướng dẫn phục vụ một công việc

### 4.1. Mẫu thẻ công việc

Một hướng dẫn ngắn nên trả lời:

```text
Tên nhiệm vụ và nhóm được dùng:
Mã/bản tài liệu, bản/phạm vi áp dụng, chủ nội dung và nơi tra bản hiện hành:
Khi nào dùng, điều kiện đầu và quyền cần có:
Dữ liệu/tài liệu cần chuẩn bị:
Các bước và kết quả kiểm tra sau mỗi bước quan trọng:
Nhánh sai dữ liệu/thiếu/chưa rõ, việc tiếp theo và nơi nhận:
Kết quả hoàn tất của nhiệm vụ, phần chưa phải đã hoàn tất:
Hồ sơ cũ/đang mở áp dụng theo cơ chế nào:
Cách liên hệ hỗ trợ, thông tin đủ để nối hồ sơ và dữ liệu không cần gửi:
```

Tên nút/đường dẫn/ảnh phải khớp sản phẩm/bản đã có, không tự vẽ menu chưa xác nhận rồi yêu cầu người dùng làm. Khi chưa có giao diện thật, dùng nhãn nhiệm vụ như “mở phần hồ sơ bị trả bổ sung” và ghi rõ là bản thiết kế cần đối chiếu, không giả đó là tên nút sản phẩm.

Ảnh chụp hỗ trợ nhận diện chứ không thay nội dung bước/kết quả. Có chữ thay thế/diễn giải đủ nghĩa cho hình, cấu trúc tiêu đề và bảng đọc được, không chỉ dùng màu để báo trạng thái. Video cần nội dung tương đương có thể tra nhanh, như phụ đề/bản văn theo nhu cầu được xác nhận. Kiểm tra với người đại diện dùng thiết bị/công cụ phù hợp; không chỉ xuất PDF rồi coi mọi nhóm đều dùng được.

### 4.2. Thẻ ví dụ: nộp và bổ sung phiếu

**Bản học tập HD-NOP@0.1 — dành cho người gửi trong phạm vi đã được cấp quyền.** Đây là nội dung đề xuất, chưa phải tài liệu được phát hành của sản phẩm.

| Tình huống/bước | Người dùng cần làm/nhận biết | Kết quả đúng cần thấy hoặc xác nhận |
|---|---|---|
| Chuẩn bị | nhập số nguyên dương theo đơn vị đồng, chuẩn bị chứng từ theo yêu cầu đã công bố | dữ liệu đúng, chưa tự khẳng định đủ chỉ vì có tệp |
| Gửi | thực hiện nộp ở hồ sơ/phạm vi của mình theo chức năng đã được xác nhận | đọc kết quả tiếp nhận/trạng thái, giữ mã hồ sơ/lần nộp |
| Tiền sai | sửa theo thông báo/hướng dẫn, chưa chọn cấp | tiền được kiểm tra trước chứng từ/cấp; không dùng nhánh bổ sung để bỏ lỗi tiền |
| Được trả bổ sung | mở đúng hồ sơ, xem lý do, bổ sung theo lần/bản được liên kết | không tạo một hồ sơ không liên quan; giữ lịch sử và kiểm tra lại điều kiện |
| Có tệp nhưng chưa biết đủ | xem trạng thái xác minh/bước tiếp theo theo cơ chế đã chốt | chưa coi FULL hoặc tự chọn cấp vì upload thành công |
| Đủ điều kiện | kiểm tra trạng thái chuyển xử lý/tác vụ theo kết quả hệ thống | dưới 20 triệu trưởng bộ phận; từ 20 triệu giám đốc; chưa có nghĩa đã được duyệt |
| Chưa nhận kết quả gửi | tra cùng hồ sơ/ý định theo chức năng/hợp đồng hoặc liên hệ nơi hỗ trợ | không tự nộp hồ sơ mới chỉ vì timeout; giữ phần chưa biết |

Hướng dẫn không được yêu cầu người gửi chia phiếu/sửa tiền để hạ cấp, tự gán FULL, dùng tài khoản người duyệt hoặc gửi lại với mã mới để “cho nhanh”. Nếu sản phẩm đang làm sai điều kiện, chuyển thành lỗi cần giải quyết; không dạy cách né để báo người dùng đã dùng được.

### 4.3. Thẻ ví dụ: xử lý tác vụ duyệt

**Bản học tập HD-DUYET@0.1.** Điều kiện: có quyền và tác vụ được giao theo chính sách đã xác nhận, trạng thái phù hợp. Chính sách quyết định chấp thuận/từ chối, sửa, ủy quyền hoặc quyết định lại chưa được nguồn bài cho; tài liệu cần dẫn đúng nguồn tương ứng trước sử dụng.

Nội dung cần có: tìm tác vụ trong phạm vi, đọc tiền/chứng từ/bản dữ kiện, nhận biết cấp và chủ thể, thực hiện quyết định trong quyền, kiểm tra kết quả/lịch sử và nhận diện lỗi/bản cũ. Với phiếu 20000000/FULL, trưởng bộ phận không tự thực hiện thay cấp giám đốc. Giám đốc có được duyệt thay phiếu dưới ngưỡng hay không phải có chính sách, không suy “cấp cao hơn làm được tất cả”.

Nếu dữ kiện/trạng thái/quyền đã đổi sau khi mở màn hình, thao tác phải theo cơ chế kiểm tra lại được xác nhận; không hướng dẫn bấm lại cho tới khi thành công hoặc dùng tài khoản khác. Tài liệu người duyệt cần chỉ nơi báo tác vụ sai cấp/ngoài quyền, còn log/đối soát kỹ thuật nằm trong runbook cho người được giao.

### 4.4. Thử tính dùng được của hướng dẫn

Đưa người đại diện một nhiệm vụ và tài liệu, quan sát họ tìm, hiểu và thực hiện ra sao mà không chỉ từng nút. Ghi bản tài liệu/sản phẩm, dữ liệu, thiết bị, trợ giúp, điểm dừng và kết quả ở hệ thống. Nếu người hướng dẫn làm thay, chưa phải bằng chứng người học tự làm được.

Một lỗi có thể do bước mô tả thiếu, thuật ngữ khác UI, quyền sai, dữ liệu hoặc thực thi sản phẩm. Phân loại đúng trước sửa. Nội dung đúng vẫn có thể khó tìm; nội dung dễ đọc vẫn có thể sai nguồn. Không dùng một chỉ số hài lòng để thay hai câu hỏi đó.

## 5. Thiết kế đào tạo bằng nhiệm vụ và phản hồi

### 5.1. Một phần chung, các nhánh thực hành riêng

Chương trình **đề xuất** cho ca phiếu:

| Phần | Nội dung | Cách quan sát |
|---|---|---|
| Trước buổi học | mục tiêu, nhóm/bản áp dụng, tài khoản/dữ liệu mô phỏng và nhu cầu hỗ trợ | người học truy cập được tài liệu/môi trường, đúng quyền thử |
| Định hướng chung | điều thay đổi, nghĩa trạng thái, quy tắc nguồn, hồ sơ cũ/mới và nơi hỏi | người học giải thích đúng tiếp nhận, chờ và đã quyết định |
| Minh họa ngắn | một hành trình và một ngoại lệ liên quan | quan sát quá trình, có thể hỏi; chưa tính là tự thực hiện |
| Thực hành theo vai trò | người gửi bổ sung; xác minh đúng bản; người duyệt nhận đúng tác vụ; hỗ trợ xử lý chưa rõ | kết quả công việc và mức trợ giúp, đúng quyền/tác động |
| Phản hồi/sửa hiểu sai | đối chiếu nguồn và kết quả, giải thích lý do | chạy lại đúng phần sai trên dữ liệu phù hợp, không chỉ đọc đáp án |
| Sau buổi | hướng dẫn tra cứu, nơi hỗ trợ và nhiệm vụ ít gặp | người mới/người thay thế tìm được nội dung, có người nhận câu hỏi |

Thời lượng, hình thức trực tiếp/từ xa, nhóm nhỏ/tự học và lịch theo ca làm cần chọn theo nhu cầu/khả năng thực tế; không tự ấn định một buổi chung đủ cho tất cả. Nếu phải đề xuất lịch, ghi là dự kiến và xác nhận người học/người dạy/người thay thế, môi trường và khả năng phục vụ trong giờ làm.

Một buổi liên nhóm có thể thực hành điểm bàn giao của cùng hồ sơ. Các bước làm bởi đúng chủ thể thử; không để giảng viên dùng admin đi hết rồi kết luận mọi người đã sẵn sàng. Nếu một nhóm thiếu tài khoản đúng quyền, ghi điều kiện chưa đủ và cách bổ sung, không báo đó là kết quả năng lực kém.

### 5.2. Dữ liệu thực hành phải có mục đích

Bộ đề **giả lập** sau dùng VND; FULL/MISSING đều có nghĩa xác minh đã nêu, UNKNOWN chưa có kết quả đủ nghĩa:

| Ca | Tiền/chứng từ hoặc sự cố | Nhiệm vụ cần giao cho người học |
|---|---|---|
| L1 | 0 đồng, đồng thời thiếu chứng từ | nhận biết lỗi cần giải quyết trước và kiểm tra không chọn cấp |
| L2 | 12000000, MISSING | người gửi tìm lý do, bổ sung đúng hồ sơ/lần; người xác minh làm theo cơ chế |
| L3 | 19999999, FULL | nhận diện cấp và tác vụ thuộc phạm vi; theo dõi trạng thái phù hợp |
| L4 | 20000000, FULL | nhận diện đúng biên, tránh thao tác sai cấp; chưa coi tạo tác vụ là duyệt xong |
| L5 | 12000000, tải tệp nhưng UNKNOWN | không tự gán FULL, tìm bước xác minh/nơi nhận theo cơ chế |
| L6 | bên gọi timeout, chưa biết đích đã tạo tác vụ chưa | hỗ trợ tra cùng ý định, giữ chưa biết, không yêu cầu tạo hồ sơ mới tùy ý |

Đề giao nhiệm vụ trước đáp án; người học thực hiện hoặc nêu kế hoạch quan sát trong môi trường cho phép. Phản hồi cụ thể sau thực hành giúp hiểu điều kiện, không chỉ thuộc câu trả lời. Nếu sản phẩm thực thi sai, ghi issue và giới hạn phép đánh giá; không buộc người học “làm đúng” bằng thao tác trái nguồn.

Có thể thêm 1.5 đồng/FULL để thử số nguyên; không ép/làm tròn thành hợp lệ. Những ca khó/ít gặp được chọn theo hậu quả và nhiệm vụ, không tạo bộ câu hỏi chỉ kiểm tra nhớ tên màn hình. Dữ liệu giả lập không dùng mã/tệp thật có tác động thật để luyện nếu chưa có phạm vi/cơ chế tương ứng.

### 5.3. Đánh giá riêng hiểu biết, thao tác và khả năng tìm trợ giúp

Các mức ghi nhận **đề xuất**, không phải ngưỡng chuẩn bắt buộc:

- Tự thực hiện đúng: đạt kết quả/nêu bước trong quyền, tìm tài liệu khi cần và không cần người khác chỉ cách giải từng bước.
- Thực hiện đúng sau trợ giúp: ghi loại/trợ giúp ở điểm nào, phần người học tự làm và phần chưa chứng minh độc lập.
- Chưa thực hiện được hoặc sai quy tắc: ghi kết quả cụ thể, nguyên nhân hiện biết và việc cần học/sửa/kiểm chứng lại.
- Chưa đánh giá được: thiếu quyền/môi trường/nguồn hoặc phụ thuộc; không gán đạt hay kém năng lực theo dữ kiện đó.

Được tra một thẻ công việc có thể là một phần của cách làm việc đúng; không bắt mọi thao tác phải thuộc lòng nếu mục tiêu chỉ cần làm đúng với tài liệu sẵn có. Ngược lại, giảng viên bấm giúp hoặc giải thích đáp án trước có thể làm mất bằng chứng tự tìm/ra quyết định.

CDC khuyến nghị đánh giá bám mục tiêu, phản hồi cho người học và hỗ trợ sau đào tạo. Bài áp dụng để tách tham dự khỏi khả năng làm việc; không tự nhận chương trình đáp ứng toàn bộ chuẩn CDC. Xem [CDC Quality Training Standards](https://www.cdc.gov/training-development/php/qts/).

Không đặt tỷ lệ hoàn thành chung rồi bỏ qua ca duyệt sai cấp hoặc tác động trùng. Khi có lỗi điều kiện bắt buộc, giúp người học hiểu/sửa và thử lại đúng phần; nếu nguồn lỗi nằm ở sản phẩm/quyền/chính sách, chuyển tới chủ thể xử lý tương ứng. Đào tạo đã xong không tự là quyết định cấp quyền hoặc cho dùng thật.

## 6. Chuẩn bị hỗ trợ theo loại vấn đề và quyền xử lý

### 6.1. Người dùng cần biết nơi bắt đầu và điều sẽ xảy ra tiếp

Công bố trong phạm vi được giao một điểm tiếp nhận dễ tìm, giờ phục vụ, cách dùng ngoài giờ nếu có, thông tin cần đưa và ai tiếp tục theo loại. Không ghi “hỗ trợ 24/7” hoặc “phản hồi trong 15 phút” nếu chưa có nguồn/năng lực được xác nhận. Mốc/kênh trong kế hoạch chỉ là đề xuất cho tới khi các bên nhận trách nhiệm.

Không bắt người dùng tự phân biệt chi tiết backend mới được hỏi. Đầu mối tiếp nhận thu đủ dữ kiện rồi phân loại; giữ một mã yêu cầu/liên kết thay vì yêu cầu người dùng kể lại từ đầu qua mỗi nhóm. Một đường hỗ trợ đóng vòng phải trả lại kết quả/bước tiếp, không chỉ chuyển ticket và mất dấu người nhận.

| Loại vấn đề | Ví dụ | Nơi nhận đề xuất, cần xác nhận | Kết quả mong muốn |
|---|---|---|---|
| Cách dùng/khó tìm | không tìm thấy hồ sơ trả bổ sung | hỗ trợ thao tác/đầu mối tại đơn vị | hướng dẫn đúng bản; người dùng hoàn tất hoặc có issue cụ thể |
| Dữ kiện/quy tắc | không rõ bộ chứng từ cần gì | chủ tiêu chí/nghiệp vụ | câu trả lời có nguồn/bản, không đoán FULL |
| Quyền/phạm vi | người có nhiệm vụ không thấy tác vụ | chủ quyền/cấu hình và chủ nghiệp vụ liên quan | xác định đúng quyền/quan hệ, xử lý trong quyền |
| Kết quả chưa biết | gửi xong timeout hoặc UI chưa có kết quả | vận hành/tích hợp được giao | nối cùng ý định, tra kết quả/tác động, giữ phần chưa biết |
| Thực thi sai | 20 triệu/FULL vào trưởng bộ phận | đội sản phẩm/QA/chủ nghiệp vụ | issue có expected/actual, phạm vi và kiểm chứng sau sửa |
| Hồ sơ qua mốc chuyển | hồ sơ cũ đang chờ ở hệ thống nào? | đầu mối chuyển tiếp/vận hành | chỉ đúng nơi xử lý, người nhận, mốc/lịch sử |

Các lớp hỗ trợ có thể gộp hoặc tách theo tổ chức; không cần bắt buộc L1/L2/L3. Quan trọng là quyền và trách nhiệm rõ. Được nhận ticket không tự được chỉnh tiền, gán FULL, cấp quyền hoặc replay tạo tác động.

### 6.2. Mẫu tiếp nhận đủ để nối hồ sơ

```text
Mã yêu cầu hỗ trợ và người nhận hiện tại:
Nhóm/nhiệm vụ người dùng đang làm, kênh và bản đang dùng nếu biết:
Mã hồ sơ/tác vụ/lần nộp/ý định có thể cung cấp qua kênh phù hợp:
Thời điểm, trạng thái trước, điều người dùng đã làm:
Thông báo/kết quả đang thấy và kết quả mong đợi theo nguồn:
Có gửi lại/đổi dữ kiện hoặc thao tác ở hệ thống cũ không?
Bằng chứng cần thiết và phần đã che không cần chia sẻ:
Kết quả tra nguồn/tác động, phần còn chưa biết:
Phân loại, người nhận bước tiếp, mốc theo cơ chế hỗ trợ:
Kết quả trả lại người dùng và điều kiện đóng:
```

Chỉ thu dữ liệu cần để giải quyết qua kênh được phép. Không yêu cầu mật khẩu, token hoặc chứng từ nhạy cảm đầy đủ qua nhóm chat chỉ để chứng minh lỗi; dùng mã/liên kết/bằng chứng đã giới hạn theo quyền. Bài không đặt quy định lưu trữ pháp lý chung; tổ chức cần xác nhận cách lưu/truy cập/giữ bằng chứng phù hợp.

Thông tin thiếu có thể được bổ sung trong quá trình hỗ trợ, không có nghĩa bắt người dùng điền mọi trường kỹ thuật. Đội có quyền tra cứu nối operation/lần gọi/tác vụ từ dữ kiện người dùng cung cấp. Không ghép hai giao dịch theo số tiền giống nhau rồi hướng dẫn như cùng hồ sơ.

### 6.3. Hội thoại mẫu cho kết quả chưa xác định

Tình huống **giả lập**: người dùng nói đã bấm gửi, bị timeout, chưa thấy tác vụ. Bên tiếp nhận có thể dùng kịch bản đề xuất:

> Tôi sẽ kiểm tra kết quả của lần gửi này theo mã hồ sơ và thời điểm bạn cung cấp. Hiện chưa có đủ thông tin để xác nhận tác vụ đã được tạo hay chưa. Bạn hãy giữ hồ sơ/lần gửi hiện tại; tôi sẽ chuyển phần tra cứu tới người được giao và trả lại trạng thái cùng bước tiếp theo theo kênh hỗ trợ.

Lời mẫu phải phù hợp khả năng/nhịp phản hồi thật; không hứa sẽ tra được ngay khi chưa có cơ chế. Hỗ trợ kiểm tra nguồn tác vụ, ý định và trạng thái. Nếu đã có tác vụ, nối kết quả hiện có; nếu chưa chắc, giữ chưa biết. Chỉ retry/gửi mới khi hợp đồng và quyền phù hợp, không hướng dẫn “tạo lại mã khác để tránh lỗi”.

Cần ghi các lần nhận khác với tác động. Nhiều lần gọi có thể cùng ý định/một tác vụ; một response hoặc log bên gửi chưa đủ chứng minh không tạo hai tác vụ. Nếu có lỗi thật, giữ lịch sử và chuyển issue; không sửa trạng thái/tiền cho hai bên khớp mà không có nguồn/quyền.

### 6.4. Khi nào đóng yêu cầu, khi nào tiếp tục theo dõi?

Hỏi cách dùng có thể đóng khi câu trả lời đúng bản/nguồn đã được cung cấp và người dùng có kết quả/bước tiếp phù hợp theo cơ chế. Lỗi sản phẩm cần liên kết issue và người nhận; đóng ticket hỗ trợ không tự là lỗi đã được sửa. Kết quả chưa biết không nên được đổi thành thành công chỉ vì người dùng không trả lời thêm.

Nếu dùng cách làm tạm, ghi giới hạn, ai thực hiện, quyền, mốc và cách kết thúc; kiểm chứng nó giữ kết quả đúng. Nhắc người dùng đừng bấm lại không thay cơ chế chống lặp mọi kênh. Cấp quyền rộng hoặc nhờ người khác đăng nhập hộ không phải mặc định một phương án hỗ trợ.

Khi câu hỏi lặp lại, đối chiếu nguyên nhân trước đưa vào FAQ: tài liệu khó tìm, thuật ngữ/UI sai, quyền cấu hình lỗi hay chính sách còn mơ hồ? Câu trả lời cần có nguồn/chủ nội dung/bản áp dụng; một phản hồi tạm trong ticket không tự trở thành quy tắc cho toàn tổ chức.

## 7. Đồng bộ tài liệu, đào tạo và chuyển tiếp

### 7.1. Gói sẵn sàng theo nhóm

Mẫu kiểm tra **đề xuất**:

| Thành phần | Bằng chứng cần có trước bước phụ thuộc |
|---|---|
| Nội dung | hướng dẫn đúng phạm vi/bản, có nguồn quy tắc/quyền, người nhận cập nhật |
| Tiếp cận | người dùng tìm/đọc/xem được trên điều kiện sử dụng cần thiết |
| Môi trường học | tài khoản đúng vai trò, dữ liệu cô lập, nguồn/phụ thuộc được ghi rõ |
| Thực hành | nhóm/nhiệm vụ quan trọng có kết quả, mức trợ giúp và phần chưa đánh giá |
| Hỗ trợ | điểm tiếp nhận, phân loại/người thay thế và đường bàn giao đã diễn tập |
| Chuyển tiếp | hồ sơ mới/cũ, thời điểm áp dụng, nơi xử lý và quyền ở từng bên rõ |
| Tồn đọng | lỗi/chính sách/nguồn còn hở được ghi, điều kiện trước/sau và người nhận |

Đây là gói phục vụ quyết định trong phạm vi đã giao, không là một cổng phê duyệt mới bắt buộc cho mọi buổi học. Nếu các điều kiện và quyền thực hiện đã được giao/được xác nhận, tiếp tục. Nếu chưa đủ nguồn cho việc có thể tạo tác động hoặc mở phạm vi, hoàn thiện nội dung/bằng chứng cần thiết và giải quyết đúng trách nhiệm.

Một danh sách người dự đủ không thay bằng chứng nhóm trực ca đêm/người thay thế có cách làm và nơi hỏi. Một tệp PDF tồn tại không thay khả năng tìm được đúng bản. Người chưa có tài khoản đúng quyền chưa thể được đánh giá đầy đủ nhiệm vụ trong hệ thống.

### 7.2. Quản lý bản và phạm vi áp dụng

Mỗi hướng dẫn nên có mã/bản, phạm vi sản phẩm/quy trình, chủ nội dung, nguồn và nơi tra bản hiện hành; giữ lịch sử bản dùng trong buổi học/UAT khi cần diễn giải bằng chứng. Bản cũ được đánh dấu phù hợp và xử lý theo cơ chế, không để hai tài liệu cùng tự nhận hiện hành cho cùng phạm vi.

Khi UI, quy tắc, ma trận quyền hoặc cơ chế hỗ trợ đổi, xem tác động tới thẻ công việc, video, dữ liệu học, bài kiểm tra, FAQ và kịch bản hỗ trợ. Không nhất thiết làm lại toàn chương trình nếu thay đổi nhỏ không ảnh hưởng; cập nhật đúng phần và thông tin cho nhóm chịu tác động qua kênh đã được giao. Bài chỉ soạn kế hoạch, không gửi thông báo cho ai.

Ngày chỉnh tài liệu, ngày triển khai và ngày hiệu lực nghiệp vụ có thể khác. Nếu hồ sơ cũ tiếp tục ở hệ thống cũ, hướng dẫn nói rõ cách nhận diện, nơi xử lý và người nhận; không chỉ bảo dùng bản mới nhất. Giữ mốc chờ/cấp đầu, ý định và lịch sử khi bổ sung/chuyển tác vụ; đào tạo không phải quyền tạo lại quyết định hoặc tác động đã kết thúc.

### 7.3. Người mới và hỗ trợ sau giai đoạn đầu

Chuẩn bị cách đưa người mới/người thay thế vào nhiệm vụ: tìm bản hiện hành, thực hành phần quan trọng và giải quyết quyền qua cơ chế được giao. Học liệu tự tra có thể giúp, nhưng người có lỗi ở quy tắc bắt buộc cần phản hồi/thực hành phù hợp; không chỉ gửi lại video.

Khi chuyển từ hỗ trợ tăng cường về thông thường, bàn giao ticket/issue còn mở, chủ tài liệu, lịch cập nhật và người chịu trách nhiệm theo dõi. Đừng để hết lịch dự án đồng nghĩa câu hỏi không còn nơi nhận. Thời gian/kênh phục vụ phải phản ánh năng lực đã nhận, không tự giữ một cam kết của giai đoạn thử cho mọi thời kỳ.

## 8. Đánh giá kết quả và cách đo sau thay đổi

### 8.1. Tách số người học khỏi kết quả làm việc

| Lớp quan sát | Có thể ghi | Chưa tự chứng minh |
|---|---|---|
| Phân phối/tham dự | ai nhận tài liệu, dự buổi nào, bản nào | đã hiểu hoặc tự thực hiện được |
| Thực hành | đúng/sai/chưa đủ, mức trợ giúp và nhiệm vụ | mọi công việc ngoài lớp đều đúng |
| Tìm hỗ trợ | biết nơi hỏi, ticket có người nhận, kết quả bàn giao | tác động nghiệp vụ cuối luôn đúng |
| Vận hành | chờ/sai cấp/tác động lặp theo nguồn và định nghĩa | đào tạo là nguyên nhân duy nhất làm số liệu đổi |

Ví dụ **giả lập**: sáu người thực hành một nhiệm vụ; bốn tự hoàn thành, một hoàn thành sau khi được chỉ cách và một chưa đánh giá được vì không có quyền thử phù hợp. Ghi riêng 4/6 tự hoàn thành trong nhóm đã chọn, 1 có trợ giúp, 1 thiếu điều kiện; không viết 5/5 hoặc 100% tất cả đã sẵn sàng mà bỏ trường hợp cuối. Nếu một người duyệt sai cấp, phải giải quyết đúng nguyên nhân và thử lại, không lấy người khác đúng bù cho người đó.

Nhóm nhỏ/môi trường mô phỏng cho biết điều đã quan sát ở nhiệm vụ/bản này, chưa là ước lượng toàn bộ người dùng hay tác động dài hạn. Nếu nhóm/cách trợ giúp thay đổi giữa hai vòng, ghi khác biệt; người học lại có thể đã nhớ đường, chưa đủ kết luận thống kê hoặc quan hệ nhân quả.

### 8.2. Giữ phép đo chờ và sai cấp đúng nghĩa

Định nghĩa **đề xuất cần xác nhận**:

```text
Chờ tại cấp đã kết thúc = bắt đầu xử lý − vào hàng đợi cấp duyệt
Tuổi mở = mốc báo cáo − vào hàng đợi, khi xác nhận còn chờ
Sai cấp lần đầu = phiếu đủ điều kiện định tuyến sai ngay lần đầu
                 / phiếu đủ điều kiện đã định tuyến lần đầu × 100%
```

Vào hàng đợi ở sau tiền/FULL đạt và tác vụ đã ghi; bắt đầu xử lý khác duyệt xong. Mốc, khóa tác vụ/lần, đơn vị/múi giờ và nguồn phải rõ. Thời gian giảng viên đổi slide không là thời gian chờ vận hành.

Bộ **giả lập độc lập**: W1 vào 08:00/bắt đầu 08:30 có chờ kết thúc 30 phút; W2 vào 08:10, xác nhận vẫn chờ lúc 11:00 có tuổi mở 170 phút, chưa có chờ kết thúc; W3 thiếu mốc và chưa rõ trạng thái là chưa biết, không tự mở/0. Không trộn tuổi mở và chờ kết thúc trong trung bình cùng tên.

Tập **giả lập khác**: 10 phiếu đủ điều kiện, 9 đủ log cấp đầu gồm 8 đúng/1 sai, một chưa biết cấp thực. Sai cấp quan sát 1/9≈11.11%, bao phủ log 9/10=90%, tỷ lệ toàn 10 chưa xác định. Không dùng 1/10 như phiếu thiếu log chắc đúng; 90% không là ngưỡng chấp nhận. Mẫu số 0 không tự 0% lỗi.

Sửa cấp sau không xóa sai đầu; dữ kiện thay đổi hợp lệ cần lịch sử/bản để phân biệt. Phiếu tiền sai/MISSING vẫn tạo tác vụ là vấn đề tiếp nhận riêng, người ngoài phạm vi quyết định là vấn đề quyền riêng; không bỏ vì ngoài mẫu số đủ điều kiện. Một bảng chỉ số đúng không thay kiểm soát nghiệp vụ.

Muốn đánh giá đào tạo/hướng dẫn giúp giảm chờ hoặc sai cấp, cần dữ liệu/cách so sánh phù hợp với cùng định nghĩa, xem lưu lượng, cơ cấu phiếu, sản phẩm/quyền và hỗ trợ cùng điều kiện liên quan. Thay chỉ số phải lưu bản, tính lại lịch sử từ nguồn tin cậy khi có thể hoặc nêu giới hạn; không tự tạo mốc/cấp thiếu.

## 9. Điều chỉnh nội dung cho các ca độc lập của module

### 9.1. Hoàn tiền: hỗ trợ không được dạy tạo tác động trùng

Đơn hàng giả lập 900000 đồng có hai ý định hoàn 300000 và 200000; yêu cầu thứ hai gửi trùng. Khi hai khoản đã được nguồn xác nhận thành công, expected tổng hoàn 500000, còn 400000. Ba lần nhận không tự là ba ý định hoặc ba khoản hoàn.

Hướng dẫn người yêu cầu hoàn cần nói cách xem trạng thái/giữ mã và nơi hỏi khi chưa rõ; hướng dẫn hỗ trợ/vận hành cần nối ý định, nội dung/lần gọi tới giao dịch nguồn, trạng thái và số dư. Vai trò được yêu cầu/duyệt/thực thi hoàn và giới hạn cụ thể chưa được nguồn bài cho, phải có chính sách; không lấy ngưỡng 20 triệu của phiếu áp vào hoàn tiền.

Bài thực hành có thể cho tình huống nguồn đã hoàn nhưng phía gọi mất phản hồi, rồi yêu cầu người hỗ trợ chọn đường tra đúng ý định thay vì tạo mã mới. Cùng số tiền không tự là trùng; cùng mã khác nội dung cần hợp đồng xung đột. Màn hình số dư hoặc phản hồi giống nhau chưa đủ chứng minh chỉ có hai khoản thật. Nếu replay tạo thêm 200000, đó là lỗi cần sửa/kiểm chứng, không dạy người dùng chấp nhận tổng 700000/còn 200000. Không thực hiện hoàn tiền thật trong bài.

### 9.2. Fit-Gap: hai CRM, không dạy khả năng chưa được chứng minh

Ca Fit-Gap so sánh **hai phương án CRM**, giả lập CRM-A/CRM-B. Người phân tích cần biết cùng tiêu chí/nhiệm vụ và cách giữ evidence fit/gap/chưa rõ theo sản phẩm/cấu hình/phiên bản. Người dùng nghiệp vụ có thể tham gia thử hành trình; tài liệu/đào tạo cho một phương án chỉ được mô tả khả năng có nguồn trong phạm vi.

Prototype/mock do nhóm dựng chưa chứng minh CRM thực làm được. Không viết hướng dẫn với chức năng giả định rồi dùng nó làm bằng chứng đáp ứng, cũng không đổi nhu cầu cho khớp bên ưa thích. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn thắng. Một buổi giới thiệu nhà cung cấp chưa tự là đào tạo người dùng đã sẵn sàng hoặc nghiệm thu toàn CRM.

### 9.3. Nhà cung cấp: ba hồ sơ riêng, điều kiện trước điểm

Có **ba hồ sơ độc lập với Fit-Gap**. Bên chưa chứng minh đủ điều kiện phải bị loại trước chấm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện bắt buộc: chỉ NCC-1/NCC-3 vào chấm ở lần xét này.

Tài liệu cho người nhận hồ sơ, người xác minh điều kiện và người chấm cần cùng nghĩa nhưng khác hành động/quyền. Nhận/tải hồ sơ thành công không tự là đủ điều kiện. Giá/điểm không bù điều kiện NCC-2 chưa chứng minh. Chưa có điểm/trọng số thì chưa xếp hai bên còn lại; không mang dữ liệu CRM sang.

Nếu cơ chế cho phép bổ sung/xét lại, hướng dẫn giữ bằng chứng/kết luận/phiên bản từng lần và nêu ai quyết định theo quyền. Không sửa quá khứ thành đủ từ đầu hoặc khẳng định chưa chứng minh một lần là mãi mãi không thể đáp ứng. Đầu mối hỗ trợ không tự cấp quyền bỏ qua điều kiện để người chấm thao tác được.

### 9.4. API giao hàng: mỗi nhóm cần đúng mức thông tin

Đối soát theo mã vận đơn/mã sự kiện. Ví dụ **giả lập bổ sung**: nguồn xác nhận thứ tự nghiệp vụ E1→E2→E3 cho WB001; đích nhận E1,E3,E3,E2. Có bốn receipts, ba cặp khóa duy nhất; E3 trùng, E2 tới muộn; cuối chuỗi E2 đã có. Không suy thứ tự chỉ từ tên mã hoặc thứ tự mạng.

Người dùng bán hàng cần hiểu trạng thái đang thấy, phần chưa rõ và nơi hỏi. Đội đối soát cần lịch sử nhận, sự kiện duy nhất, thứ tự nguồn, trạng thái xử lý/tác động và cơ chế gửi lại. Không đưa toàn bộ payload/log vào hướng dẫn người bán hàng nếu không giúp họ quyết định việc cần làm.

Đã thấy khóa chưa tự là đã xử lý xong. Bản trùng cần nối cùng công việc để tra/tiếp tục, không tạo tác động lặp; cùng khóa khác nội dung cần giải quyết theo hợp đồng. E2 cũ không được làm lùi chỉ vì tới sau E3. Chưa thấy E2 ngay sau E3 chưa đủ gọi thất lạc: cần tập kỳ vọng, mốc/hạn và đối soát hai bên. eventId rỗng ở một bản nhận khác sự kiện không tới.

Đề hiện tại chưa cho nghĩa trạng thái cụ thể hoặc chính sách thông báo, nên không tự gán E3 là Đã giao hay thêm một quy tắc thông báo từ tình huống khác. API 2xx chỉ xác nhận phạm vi lời hứa của thao tác, chưa tự xong nghiệp vụ. Hỗ trợ được tra dashboard không tự được replay tạo tác động; quyền/cơ chế cần được xác nhận. Bài không gửi lại sự kiện thật.

## 10. Bài tập thực hành

Các bài dùng dữ liệu giả lập, chỉ soạn kế hoạch, thẻ công việc, kịch bản và bằng chứng dự kiến. Không gửi lời mời, thông báo, ticket hoặc giao dịch thật. Làm trước khi xem gợi ý phần 11.

### Bài 1. Phân nhóm và mục tiêu

Một đơn vị có người gửi thường xuyên, người duyệt ít dùng, người xác minh theo phần việc được giao, người làm ca khác giờ đào tạo chung và đầu mối hỗ trợ. Chưa khảo sát nhu cầu thiết bị/ngôn ngữ/tiếp cận; có người đề nghị chia lớp theo tuổi và gửi một video chung.

Lập ma trận ít nhất bốn nhóm theo nhiệm vụ/quyền. Với mỗi nhóm, viết một mục tiêu quan sát được, tài liệu/cách thực hành, bằng chứng và nơi hỗ trợ. Nêu dữ kiện còn cần khảo sát, cách bao phủ người thay thế/người khác ca và vì sao chưa chọn một video chung là đủ.

### Bài 2. Viết lại hướng dẫn nộp phiếu

Hướng dẫn nháp **giả lập có lỗi** đang ghi:

> Tải tệp xong là đã đủ chứng từ. Nếu thấy thiếu thì cứ chọn cấp trước. Phiếu tới 20 triệu chọn trưởng bộ phận. Gửi timeout thì tạo hồ sơ mới. Thấy Hoàn tất là đã được duyệt.

Viết lại thành một thẻ công việc có nhóm/bản/phạm vi, điều kiện, bước/kết quả, ngoại lệ và nơi hỏi. Dùng nguồn: tiền là số nguyên dương trước; hợp lệ/MISSING trả bổ sung trước cấp; FULL/hợp lệ dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc. Tách UNKNOWN khỏi thiếu đã xác nhận và thiết kế đề xuất khỏi quy tắc nguồn. Không tự đặt tên nút chưa có trong sản phẩm.

### Bài 3. Thiết kế thực hành và phản hồi

Dùng L1–L6: 0/MISSING; 12000000/MISSING; 19999999/FULL; 20000000/FULL; 12000000/chỉ có tệp/UNKNOWN; timeout chưa rõ tác vụ. Chọn nhiệm vụ cho người gửi, người duyệt và hỗ trợ. Viết tiêu chí quan sát, mức trợ giúp và cách phản hồi/thử lại.

Một buổi có sáu người: bốn tự hoàn thành, một làm được sau khi giảng viên chỉ cách, một không có quyền thử nên chưa đánh giá. Người tổ chức muốn báo 100% sẵn sàng vì mọi người đều dự và người thứ sáu đã xem demo. Hãy viết lại báo cáo và nêu việc cần tiếp theo. Nếu sản phẩm chọn sai cấp dù người học làm đúng đầu vào thì xử lý loại vấn đề nào?

### Bài 4. Hỗ trợ khi chưa biết kết quả

Người gửi timeout, UI chưa thấy kết quả; hệ thống tác vụ có thể đã ghi T1 nhưng hiện chưa có bằng chứng nối về phía gọi. Một nhân viên hỗ trợ muốn nhờ người dùng tạo hồ sơ mới hoặc dùng tài khoản admin để đẩy qua.

Soạn mẫu tiếp nhận ngắn bằng thông tin người dùng có thể cung cấp, kịch bản phản hồi, nơi bàn giao tra cứu đề xuất và điều kiện kết luận/đóng. Nêu việc hỗ trợ không được tự làm theo quyền chưa có. Nếu tra ra T1 hoặc vẫn chưa chắc, cập nhật thế nào? Có cần đòi mật khẩu/token để tra không?

### Bài 5. Phiên bản và phép đo

Tài liệu cũ HD@1 nói hồ sơ cũ xử lý ở nguồn; HD@2 dành cho nhóm đã chuyển ở đích. Ngày sửa file khác ngày hiệu lực nghiệp vụ, một ticket hỗ trợ vẫn đang mở qua mốc chuyển. Hãy đề xuất cách người dùng tìm bản đúng, ai nhận hồ sơ/ticket và cách giữ lịch sử; không mặc định dùng bản mới nhất cho mọi hồ sơ.

Tập độc lập W1 08:00→08:30; W2 vào 08:10, xác nhận chờ lúc 11:00; W3 thiếu mốc và chưa rõ trạng thái. Tập khác có 10 phiếu đủ điều kiện, 9 đủ log gồm 8 đúng/1 sai, một chưa biết cấp thực. Tính các đại lượng/tỷ lệ có căn cứ và giới hạn. Có thể gọi thay đổi đó là hiệu quả đào tạo khi chưa có dữ liệu so sánh phù hợp không?

### Bài 6. Các ca độc lập

**a. Hoàn tiền.** Đơn 900000, hai ý định 300000/200000, thứ hai gửi trùng. Tính expected tổng/còn lại khi đã xác nhận; viết hai điều cần dạy cho người yêu cầu và hai điều cần có trong runbook hỗ trợ. Không áp ngưỡng duyệt phiếu sang hoàn tiền.

**b. Fit-Gap.** Hai CRM-A/CRM-B mới có prototype/mock, chưa đủ dữ liệu đáp ứng/chi phí. Có được viết hướng dẫn khẳng định mọi khả năng đã có, ghi toàn bộ fit hoặc chọn thắng không?

**c. Nhà cung cấp.** Ba hồ sơ độc lập CRM: NCC-1/NCC-3 chứng minh đủ, NCC-2 chưa chứng minh điều kiện bắt buộc. Hướng dẫn “cho tất cả vào chấm rồi lấy điểm bù điều kiện” sai gì? Chưa điểm/trọng số có xếp hạng hai bên còn lại không?

**d. API.** Nguồn xác nhận E1→E2→E3/WB001, nhận E1,E3,E3,E2. Đếm receipts/khóa duy nhất và phân loại. Nêu khác biệt nội dung cần cho người bán hàng với người đối soát; quyền xem có tự là quyền replay không?

## 11. Gợi ý tự đối chiếu

Các gợi ý áp dụng cho dữ liệu giả lập, chưa là actual của một buổi học hoặc quyết định thật. Cách thiết kế khác vẫn phù hợp nếu giữ nguồn, quyền và khả năng kiểm tra kết quả.

### 11.1. Đối chiếu Bài 1

Nhóm nên gắn việc: gửi/bổ sung, xác minh, quyết định tác vụ, hỗ trợ/đối soát và đọc báo cáo. Tần suất, quyền/phạm vi và điều kiện dùng ảnh hưởng nội dung. Người ở ca khác/người thay thế cần cách tham gia hoặc tự học/thực hành và nơi hỏi, không chỉ được đánh dấu vắng.

Ví dụ mục tiêu người gửi: tự tìm lý do trả, bổ sung đúng hồ sơ/lần, nhận biết trạng thái tiếp theo. Người xác minh: phân biệt có tệp với đủ, xác nhận đúng bộ/bản trong quyền. Người duyệt: xử lý tác vụ đúng cấp/phạm vi và nhận ra ngoại lệ. Hỗ trợ: ghi dữ kiện đủ để nối ý định, tra/bàn giao mà không hướng dẫn tác động mới tùy ý.

Cần khảo sát điều kiện học/làm, kỹ năng đã có, thiết bị/kết nối, ngôn ngữ/tiếp cận và nguồn chính sách quyền. Không dùng tuổi/chức danh làm bằng chứng năng lực. Video có thể là một học liệu, chưa thay thẻ tra nhanh, thực hành và hỗ trợ hoặc chứng minh mọi người tiếp cận được. Một người nhiều vai trò nhận các phần cần thiết nhưng quyền phải được cấp theo cơ chế riêng.

### 11.2. Đối chiếu Bài 2

Thẻ có thể như HD-NOP@0.1: kiểm tra tiền nguyên dương theo đồng trước; đọc kết quả; hợp lệ/MISSING trả bổ sung trước cấp; bổ sung vào đúng hồ sơ/lần và đánh giá lại; FULL từ nguồn xác minh đúng bộ/bản. Dưới 20000000 trưởng bộ phận, từ 20000000 giám đốc. Đúng biên không thuộc trưởng bộ phận, không làm tròn hoặc sửa tiền để đi cấp khác.

Upload không tự là FULL. UNKNOWN cần cơ chế xác minh đã được chọn, không tự coi thiếu đã xác nhận. Tạo tác vụ/chờ không là quyết định duyệt hoặc chi tiền. Timeout là chưa xác nhận kết quả; tra cùng hồ sơ/ý định theo chức năng/hợp đồng hoặc nơi hỗ trợ, không tạo mới tùy ý. Nếu chưa có chức năng cụ thể, ghi thiết kế cần xác nhận thay vì bịa tên nút.

Ghi nhóm/bản/phạm vi và chủ nội dung, nơi tra bản hiện hành/hồ sơ cũ, cách liên hệ/thông tin cần có. Tài liệu không cấp quyền tự gán FULL, dùng tài khoản khác hoặc sửa tác vụ. Nếu sản phẩm thực thi trái nguồn, cần issue/sửa/kiểm chứng, không chỉ sửa hướng dẫn để hợp actual.

### 11.3. Đối chiếu Bài 3

L1 cần xử lý tiền sai trước và không có tác vụ, không dùng nhánh bổ sung thay tiền. L2 trả bổ sung trước cấp và người gửi thực hành liên kết đúng hồ sơ/lần. L3 trưởng bộ phận, L4 giám đốc khi đủ điều kiện; thực hành không tự coi chuyển tác vụ là đã duyệt. L5 chưa biết đủ, đi cơ chế xác minh được chốt. L6 hỗ trợ giữ ý định/kết quả chưa biết, tra nguồn và bàn giao đúng nơi.

Tiêu chí gồm kết quả nghiệp vụ/tác động, quyền, khả năng tìm hướng dẫn và trợ giúp. Có thể cho tra tài liệu khi đó là cách làm được thiết kế. Ghi giảng viên chỉ bước/ làm thay khác với người tự làm. Phản hồi nêu điều sai và nguồn, thực hành lại ca tương ứng; một câu trả lời nhớ được chưa chứng minh thao tác thực.

Báo sáu người dự; bốn tự hoàn thành nhiệm vụ đã thử, một hoàn thành sau chỉ dẫn, một chưa đánh giá vì quyền/môi trường. Chưa có căn cứ 100% sẵn sàng. Cần phản hồi/thử lại cho người có trợ giúp và giải quyết điều kiện rồi đánh giá người cuối. Nhóm nhỏ/mô phỏng chưa đại diện mọi người dùng.

Sản phẩm chọn sai cấp trên đầu vào đúng là vấn đề expected/thực thi/cấu hình cần xác minh theo nguồn, không tự là người học yếu. Giữ actual/bản/ca và giới hạn đánh giá, chuyển issue và thử lại sau sửa; không dạy người dùng né để tạo kết quả đúng.

### 11.4. Đối chiếu Bài 4

Tiếp nhận nhóm/nhiệm vụ, mã hồ sơ/lần nếu người dùng có, thời điểm/kênh, thông báo, việc đã làm/gửi lại và điều cần đạt; đội có quyền nối ý định/tác vụ/trace từ đó. Không bắt người dùng biết toàn bộ schema, không yêu cầu mật khẩu/token. Chỉ thu/bàn giao bằng chứng cần thiết qua kênh được phép.

Phản hồi nêu chưa xác nhận kết quả và bước tra/bàn giao, giữ hồ sơ/lần hiện tại. Cần nơi nhận vận hành/tích hợp được giao, trạng thái yêu cầu, mốc theo cơ chế hỗ trợ và cách trả lại kết quả; không hứa giờ phản hồi chưa được nhận trách nhiệm. Không tạo mã mới/đẩy bằng admin vì đích có thể đã có tác động.

Nếu tra ra T1 có bằng chứng đúng ý định, nối kết quả thực và báo trạng thái/việc tiếp theo, chưa gọi đã duyệt nếu mới có tác vụ. Nếu chưa chắc, giữ chưa biết, người nhận và bước tiếp theo; không đóng thành thành công hoặc thất bại giả. Hỗ trợ không tự sửa tiền, gán FULL, cấp quyền, duyệt hoặc replay ngoài quyền. Ticket thao tác có thể liên kết issue còn mở; đóng ticket không tự đóng lỗi/tác động.

### 11.5. Đối chiếu Bài 5

Giữ bản/phạm vi/hiệu lực và nơi tra bản hiện hành, có cách chọn theo hồ sơ/nhóm. HD@1 có thể vẫn đúng cho hồ sơ cũ ở nguồn, HD@2 đúng nhóm đã chuyển; ngày sửa file không tự chọn bản. Xác định hệ thống/người nhận hồ sơ mở và ticket còn lại, quyền ở từng bên, liên kết lịch sử và hướng dẫn tra; không tạo lại hồ sơ chỉ để dùng bản mới.

W1 chờ kết thúc 30 phút; W2 tuổi mở 170 phút tại 11:00, chưa có chờ kết thúc; W3 chưa biết, không tự mở/0. Không gộp tuổi mở vào trung bình chờ kết thúc. Tỷ lệ sai quan sát 1/9≈11.11%, bao phủ 9/10=90%, toàn 10 chưa biết. Không gán log thiếu theo expected; sửa cấp sau giữ cấp đầu và dữ kiện/bản.

Đây là dữ liệu giả lập giúp kiểm tra cách tính, chưa chứng minh hiệu quả đào tạo. Cần cùng định nghĩa/nguồn, dữ liệu và cách so sánh phù hợp, xem các thay đổi sản phẩm/quyền/hỗ trợ/lưu lượng liên quan. Một phép đo sai cấp cũng chưa phản ánh đầy đủ lỗi quyền hoặc phiếu không đủ điều kiện vẫn được định tuyến.

### 11.6. Đối chiếu Bài 6

**a. Hoàn tiền:** expected tổng 500000/còn 400000 khi hai khoản đã được xác nhận; replay thứ hai không thêm khoản thứ ba. Người yêu cầu cần biết trạng thái/mã và nơi hỏi khi chưa rõ; không tạo mới tùy ý. Hỗ trợ cần liên kết ý định/nội dung/lần gọi tới giao dịch nguồn và phân biệt chờ/chưa biết/thành công; quyền thực hiện/retry theo hợp đồng đã chốt. Cùng tiền không tự là trùng, response/màn hình chưa thay tác động nguồn. Ngưỡng phiếu không tự áp sang hoàn tiền.

**b. Fit-Gap:** giữ đúng hai CRM. Prototype/mock chỉ chứng minh phần thử mô phỏng, chưa mọi khả năng sản phẩm/cấu hình thực. Tài liệu cần ghi giới hạn; chưa đủ đáp ứng/chi phí thì chưa ghi toàn bộ fit/chọn thắng. Không dùng tài liệu do nhóm tự viết để chứng minh chức năng đã tồn tại.

**c. Nhà cung cấp:** NCC-2 chưa chứng minh đủ phải loại trước chấm ở lần xét này; chỉ NCC-1/NCC-3 vào chấm, giá/điểm không bù điều kiện. Chưa điểm/trọng số thì chưa xếp hai bên. Ca độc lập CRM. Bổ sung/xét lại nếu được phép phải giữ bằng chứng/kết luận/phiên bản từng lần, không viết lại quá khứ.

**d. API:** bốn receipts, ba cặp khóa duy nhất; E3 trùng, E2 muộn theo nguồn; cuối chuỗi E2 đã có. Người bán hàng cần trạng thái/bước tiếp/nơi hỏi; người đối soát cần khóa, thứ tự nguồn, lịch sử nhận, xử lý/tác động và cơ chế bù. Chưa thấy ngay sau E3 chưa đủ gọi mất, cần tập kỳ vọng/hạn và đối soát. Đã thấy khóa chưa tự xong, không để E2 cũ làm lùi chỉ vì tới sau. Quyền xem không tự là quyền replay; chưa có nguồn trạng thái/thông báo cụ thể thì không tự thêm.

## 12. Những lỗi thường gặp

| Lỗi | Cách sửa kế hoạch/nội dung |
|---|---|
| Một tài liệu/buổi chung cho mọi người | phân theo nhiệm vụ/quyền/điều kiện dùng, giữ phần chung nhất quán |
| Chia theo tuổi/chức danh rồi suy khả năng | dùng quan sát/trao đổi và dữ kiện nhu cầu, không định kiến |
| Dạy né bug hoặc dùng admin để qua bước vướng | sửa nguồn/quyền/thực thi, không lấy đào tạo thay kiểm soát |
| Hướng dẫn đủ nút nhưng thiếu điều kiện/kết quả | dùng thẻ công việc có ngoại lệ, giới hạn và nơi hỏi |
| Ảnh/video là nội dung duy nhất | cung cấp thông tin tương đương có thể tra/tiếp cận theo nhu cầu |
| Tham dự/xem demo bằng tự làm đúng | ghi thực hành, trợ giúp, giới hạn và phần chưa đánh giá |
| Được học là tự được cấp quyền | giữ quyết định quyền/phạm vi riêng với đào tạo |
| Upload thành công thành FULL, tới 20 triệu trưởng bộ phận | quay về tiền → chứng từ → cấp và nguồn biên đúng |
| Timeout được hướng dẫn tạo mã/hồ sơ mới | giữ cùng ý định, tra/đối soát theo hợp đồng, không thêm tác động tùy ý |
| Đầu mối hỗ trợ nhận mọi lỗi nhưng không có người tiếp | phân loại, bàn giao có người nhận/trạng thái và phản hồi đóng vòng |
| Hứa giờ/kênh hỗ trợ chưa có năng lực nhận | ghi đề xuất, xác nhận cơ chế/nhân sự trước công bố thật |
| Xin mật khẩu/token hoặc gửi mọi chứng từ để tra | chỉ thu thông tin cần thiết qua kênh/quyền phù hợp |
| FAQ từ lời trả lời tạm trở thành quy tắc | xác minh nguồn/chủ nội dung/bản và phần áp dụng |
| Bản mới nhất áp tất cả hồ sơ cũ | chọn theo phạm vi/mốc nghiệp vụ, giữ lịch sử và nơi xử lý |
| Tỷ lệ hoàn thành cao bù sai cấp/hoàn trùng | phản hồi/sửa/kiểm chứng đúng ca bắt buộc, không bù bằng điểm |
| Số hỗ trợ giảm tự là đào tạo hiệu quả | kiểm tra nhu cầu còn bị bỏ sót, khả năng tiếp cận và dữ liệu kết quả |
| Thiếu log gán đúng, hồ sơ mở gán 0 | báo tập quan sát/phần mở/chưa biết và độ bao phủ |

Gói hướng dẫn, đào tạo và hỗ trợ có ích phải giúp đúng nhóm làm đúng việc trong quyền, tìm đúng trợ giúp khi gặp ngoại lệ và tiếp tục công việc qua thay đổi. Khi nội dung, thực hành và hỗ trợ cùng nối với nguồn/quyền/phiên bản và kết quả quan sát được, nhóm có thể biết phần nào đã sẵn sàng và phần nào còn cần giải quyết.
