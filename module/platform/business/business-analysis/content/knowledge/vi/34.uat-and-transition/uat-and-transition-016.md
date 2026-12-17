# Thực hành quyết định triển khai khi UAT đạt nhưng số liệu đối soát còn lệch

## 1. Mục tiêu của bài học

Báo cáo UAT có thể đúng khi ghi mọi ca đã thử đều đạt, trong khi dữ liệu chuyển sang hệ thống mới vẫn thiếu hồ sơ, sai trạng thái hoặc sai người nhận. Hai kết quả không tự phủ định nhau: chúng có thể đang trả lời hai câu hỏi khác nhau trên những tập dữ liệu khác nhau. Quyết định triển khai cần dựa vào phạm vi bằng chứng, mức ảnh hưởng và điều kiện bắt buộc, không chỉ tên trạng thái UAT.

Bài này là một bài thực hành ra quyết định. Người học cần **đọc gói bằng chứng, phân loại chênh lệch, chọn phạm vi có thể hoặc chưa thể mở, viết điều kiện cụ thể và xác định cách kiểm chứng lại**. Không có yêu cầu thực hiện triển khai, sửa dữ liệu hoặc gửi thông báo thật.

Sau bài này, người học có thể:

- Diễn giải UAT đạt đúng bản/phạm vi, nhận ra những phần chưa được nó chứng minh.
- So tập hồ sơ theo khóa, tiền, trạng thái, cấp, mốc và ý định trước khi kết luận từ tổng.
- Phân biệt chênh do phép đối soát với sai lệch dữ liệu/thực thi thật hoặc kết quả còn chưa biết.
- Đánh giá phương án triển khai toàn bộ, giới hạn hoặc tạm chưa triển khai theo bằng chứng và quyền được giao.
- Viết bản đề xuất quyết định có điều kiện trước bước phụ thuộc, người nhận, tiêu chí và hành động nếu không đạt.
- Bảo toàn lịch sử, mốc đo, tác động và hồ sơ đang mở khi sửa/chuyển/quay về.

Tất cả mã, số liệu, bản, mốc, tổ chức và vai trò bổ sung trong bài là **giả lập hoặc đề xuất**, không phải kết quả dự án thật. Các quy tắc nguồn được nêu ngay trong đề; các tình huống hoàn tiền, CRM, nhà cung cấp và API về sau là độc lập, không cộng vào bộ phiếu trung tâm.

## 2. Đề thực hành: gói triển khai P-CHANGE

Đọc phần 2–3 và làm nhiệm vụ trước khi xem phần tự đối chiếu ở phần 9. Không điền đáp án dự kiến thành actual hoặc ký thay người quyết định.

### 2.1. Mục tiêu và quy tắc không được thay

P-CHANGE giả lập thay hệ thống xử lý phiếu. Phạm vi dự kiến gồm nhận phiếu mới, tiếp tục hồ sơ mở, tra cứu hồ sơ đã kết thúc và báo cáo chờ/sai cấp của nhóm A. Chi tiền nằm ngoài phạm vi. Hệ thống tác vụ W là nơi xác nhận tác vụ/quyết định thực khi cần đối soát; quan hệ nguồn–đích–W được giả lập cho bài.

Quy tắc nguồn:

1. Trước tiên, số tiền phải là **số nguyên dương**, đơn vị đồng.
2. Tiền hợp lệ nhưng thiếu chứng từ: **trả bổ sung trước khi chọn cấp duyệt**.
3. Tiền hợp lệ và đủ chứng từ: dưới 20000000 đồng trưởng bộ phận; từ 20000000 đồng giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp; mốc/tập đo phải được xác nhận.

FULL là chứng từ đã xác minh đủ cho đúng bộ/bản; MISSING là thiếu đã xác nhận. Tải tệp hoặc hasAttachment không tự là FULL. UNKNOWN/lỗi nguồn chưa tự là đủ/thiếu; cơ chế giữ chờ xác minh là đề xuất cần chốt. Đúng 20000000/FULL thuộc giám đốc. Không làm tròn, sửa tiền hoặc đổi ngưỡng để làm dữ liệu đích phù hợp.

### 2.2. Bằng chứng UAT đang có

Dữ kiện **mô phỏng của bài**, chưa là công cụ đã chạy sản phẩm:

| Thành phần | Gói đã có |
|---|---|
| Bản ứng dụng/cấu hình | B7/C1, môi trường cô lập |
| Bộ ca | 12 ca được xác định: tiền sai; thiếu/đủ/chưa biết chứng từ; dưới/tại/trên ngưỡng; bổ sung; quyền cho phép/từ chối theo chính sách mẫu; retry và mất phản hồi |
| Input | hồ sơ được tạo trong môi trường thử bằng luồng đã biết; không đi qua công cụ nạp M1 |
| Expected | đã đối chiếu nguồn quy tắc, có biên 20000000/FULL → giám đốc |
| Kết quả | 12/12 ca đạt trong phạm vi, actual liên kết tác vụ/lịch sử trên dữ liệu thử |
| Giới hạn | chưa chứng minh dữ liệu/tác vụ/lịch sử nạp bởi M1; chưa chạy tiếp tục các hồ sơ trong bảng đối soát dưới đây |

Không tự kết luận UAT giả hoặc vô giá trị. Nó là bằng chứng về phần đã thử; phải biết còn thiếu câu hỏi nào trước khi quyết định mở phần khác. Các chính sách quyền trong gói là chính sách mẫu được giả định đã xác nhận, không phải nguồn bài tự cho mọi quyền của giám đốc hoặc admin.

### 2.3. Mốc dữ liệu và cách đọc bảng

Mốc đối soát t0=09:00 cùng ngày/múi giờ. Snapshot nguồn nhất quán tại t0; dữ liệu đích do M1 nạp và trích lúc 09:05 nhưng **được khai báo phản ánh cùng t0**. Mỗi bên một dòng hợp lệ cho mỗi khóa phiếu trong bảng; tiền và trạng thái đã được đọc đủ. Hai snapshot của bài này chưa bị trộn mốc, chưa có khóa NULL hoặc lịch sử nhiều dòng trong cùng grain.

Các mã P05/P06 được xác nhận là **hai hồ sơ khác nhau**, không có ánh xạ đổi tên cho nhau. Các dòng tác vụ tại đích là dữ liệu nạp trong môi trường diễn tập cô lập, chưa cấp cho người dùng thật hoặc phát tiền/thông báo thật. Chúng vẫn cần được đánh giá như kết quả dự kiến của cơ chế chuyển.

| Khóa | Snapshot nguồn tại t0 | Snapshot đích phản ánh t0 |
|---|---|---|
| P01 | 12000000, FULL; chờ trưởng bộ phận, có liên kết tác vụ; mốc/lịch sử đầy đủ | cùng tiền, chứng từ, cấp, trạng thái, mốc và liên kết |
| P02 | 20000000, FULL; chờ giám đốc | 20000000, FULL; chờ trưởng bộ phận |
| P03 | 8000000, MISSING; đã trả bổ sung, chưa chọn cấp | 8000000, MISSING; chờ tác vụ trưởng bộ phận |
| P04 | 5000000, FULL; đã kết thúc bằng quyết định trưởng bộ phận, có lịch sử | 5000000, FULL; chờ trưởng bộ phận, không có quyết định cũ được liên kết |
| P05 | 7000000, FULL; đang chờ trưởng bộ phận | không có hồ sơ tương ứng |
| P06 | không có trong tập nguồn của đợt này | 7000000, FULL; chờ trưởng bộ phận |
| P07 | 10000000, FULL; chờ trưởng bộ phận, vào hàng đợi 08:00 | 10000000, FULL; chờ trưởng bộ phận, mốc hàng đợi bị đặt thành 09:05 |
| P08 | 15000000, FULL; ý định I08 đã được API nhận, mất phản hồi sau yêu cầu tạo tác vụ; chưa biết W đã tạo chưa | 15000000, FULL; được đặt sẵn để nộp như thao tác mới, không nối I08/kết quả W |

Nguồn chuẩn dữ kiện/lịch sử trong đề đã được xác nhận cho P01–P07, không chỉ một nhãn UI. Riêng P08, kết quả tác vụ thật vẫn chưa xác định từ gói hiện có; cần W và định danh để giải quyết. Không suy nó chưa có tác vụ chỉ vì một bảng cục bộ thiếu kết quả.

Giá trị tiền ở bảng là **giá trị khai báo của phiếu**, không phải tổng tiền đã duyệt hoặc đã chi. Phép đối soát có thể dùng tổng này để phát hiện/cân dữ liệu, nhưng không gọi nó là dòng tiền đã thực hiện.

### 2.4. Đề xuất đang được tranh luận

Mốc dự kiến chuyển quyền dùng thật là 10:00; đây là lịch giả lập để tập quyết định, chưa là giờ đã được phê duyệt. Nguồn hiện vẫn tiếp tục nhận/đổi hồ sơ sau t0 theo luồng đang có. Kế hoạch cuối chưa có bằng chứng áp hết phần phát sinh tới mốc chuyển quyền.

Ba ý kiến giả lập:

- A: “UAT đạt 100%, mỗi bên đều bảy hồ sơ và tổng tiền bằng nhau; cứ mở toàn bộ rồi sửa mapping sau.”
- B: “Chỉ cho hồ sơ mới dùng hệ thống mới, mọi hồ sơ cũ ở lại; chưa có diễn tập phân luồng, retry cũ, báo cáo và quyền xử lý theo phương án này.”
- C: “Chưa mở toàn bộ; xác minh/sửa phần lệch, kiểm chứng lại đúng phần và hoàn tất điều kiện chuyển. Nếu có phương án giới hạn đủ bằng chứng thì trình theo phạm vi/quyền.”

Chưa có quyết định cuối của người có thẩm quyền trong dữ kiện. BA được giao phân tích và viết đề xuất/điều kiện, không được tự ký hoặc triển khai. Tài liệu học tập không cần người dùng cung cấp một phê duyệt thật.

## 3. Nhiệm vụ và sản phẩm cần nộp

1. Lập bảng theo từng khóa: có/thiếu hai bên, tiền, chứng từ, trạng thái/cấp, lịch sử/mốc, tác động có thể xảy ra và phần chưa biết. Tách quan sát khỏi giả thuyết nguyên nhân.
2. Tính số khóa nguồn/đích/chung/hợp và tổng tiền khai báo. Phân rã chênh để giải thích vì sao số tổng có thể che sai lệch.
3. Viết một đoạn giải thích phạm vi UAT đạt và phạm vi còn chưa được chứng minh. Không sửa báo cáo UAT thành chưa đạt nếu không có bằng chứng run đó sai; cũng không dùng nó để bỏ qua dữ liệu chuyển.
4. So A/B/C theo điều kiện bắt buộc, bằng chứng, giới hạn, ảnh hưởng công việc và khả năng phục hồi. Chọn đề xuất hiện tại, nêu điều gì có thể làm thay đổi quyết định.
5. Lập điều kiện trước mở theo nhóm vấn đề: owner/chủ thể có trách nhiệm, tiêu chí, bằng chứng, người xác nhận, mốc/điểm kiểm tra và hành động nếu không đạt. Không chỉ viết “sửa sớm”.
6. Nêu ca thử lại: lỗi mapping/dữ liệu, quyền tiếp tục, mốc đo, retry và phần thay đổi sau t0. Giữ bản/run cũ và actual riêng.
7. Soạn dự thảo quyết định ngắn, nói rõ phạm vi, trạng thái điều kiện, nơi nhận hồ sơ cũ/ngoài phạm vi và quan hệ với quyền triển khai đã có/chưa có.
8. Nêu cách theo dõi sau chuyển và xử lý nếu cần quay về sau khi đích đã nhận dữ liệu/tác động mới.

Không có yêu cầu đạt một tỷ lệ điểm để bù vi phạm bắt buộc. Lời giải cho phép duyệt sai thẩm quyền, bỏ điều kiện chứng từ, tạo lại tác động chưa rõ hoặc xóa lịch sử để tổng khớp phải được sửa và kiểm chứng lại đúng ca.

## 4. Khung lập luận cho quyết định

### 4.1. UAT đạt là một mảnh bằng chứng

UAT hỏi phần mềm có hỗ trợ công việc theo tiêu chí trên bản/dữ liệu/quyền đã thử hay không. Đối soát chuyển hỏi tập dữ liệu/công việc được nạp có đủ và đúng tại ranh giới cần dùng hay không. Sẵn sàng dùng thật còn có quyền, phụ thuộc, người nhận vận hành, dữ liệu phát sinh và khả năng xử lý sự cố.

| Câu hỏi | Bằng chứng phù hợp | Không thay được bằng |
|---|---|---|
| Quy tắc trên đường nộp mới đúng? | ca UAT expected/actual/tác vụ theo nguồn | tổng dữ liệu nạp khớp |
| Hồ sơ chuyển đúng dữ kiện/trạng thái? | snapshot cùng mốc, mapping/khóa/quan hệ và chi tiết chênh | UAT trên hồ sơ tạo mới |
| Công việc cũ tiếp tục an toàn? | tác vụ/người nhận/quyền/lịch sử và ca tiếp tục | nạp đủ dòng hoặc đổi routing |
| Retry muộn không thêm tác động? | định danh và kết quả tại nơi tạo tác vụ/tiền/thông báo | ẩn nút hoặc cờ đã nhận ở một bên |
| Có thể áp phạm vi giới hạn? | phân luồng/ranh giới, phụ thuộc, người nhận và evidence ca ngoại lệ | chỉ ghi “pilot” hoặc “chỉ hồ sơ mới” |

Microsoft lưu ý hoàn tất cutover chưa xác nhận thành công; dữ liệu, chức năng nghiệp vụ, quyền và vận hành vẫn cần đáp ứng tiêu chí đã đặt. Đây là tham khảo cho cách kết hợp bằng chứng, không phải yêu cầu dùng Azure. Xem [Microsoft — Migration execution](https://learn.microsoft.com/en-us/azure/cloud-adoption-framework/migration/execution-cutover).

### 4.2. Xác minh phép đối soát trước chốt nguyên nhân

Ở dự án thật cần kiểm tra cohort/grain, khóa/ánh xạ, đơn vị tiền, raw/canonical, mốc trạng thái, độ mới và tính đầy đủ log. Nếu hai bên khác thời điểm hoặc một bên đếm receipt còn bên kia đếm tác động, chênh có thể do phương pháp. Không vì có chênh mà tự kết luận dữ liệu đích sai mọi trường.

Trong đề trung tâm, các giả định cùng mốc/grain/khóa đã được cung cấp để người học tập trung vào chênh cụ thể. Không tự bịa thêm “P05 chắc đổi mã thành P06” hoặc “P04 chắc nguồn chậm” để bỏ dữ kiện đã xác nhận. Có thể mở điều tra nguyên nhân, nhưng kết luận hiện tại phải tôn trọng bằng chứng.

Một nhãn mức độ thấp do người ghi ticket đặt không thay tác động thật. Tỷ lệ lệch nhỏ hoặc tổng ròng 0 không tự là chấp nhận được. Nếu chưa xác định phần ảnh hưởng, ghi bất định và việc phải xác minh; đừng điền “rủi ro thấp” cho đủ mẫu.

### 4.3. Tiêu chí bắt buộc và rủi ro tồn cần tách

Tiền nguyên dương, thiếu chứng từ không chọn cấp và cấp đúng ngưỡng là nguồn bắt buộc của ca phiếu. Một quyết định chấp nhận có điều kiện không biến thực thi trái nguồn thành đúng. Có thể chưa dùng phần lỗi hoặc chọn luồng đã được xác nhận, nhưng phải kiểm chứng kiểm soát và người nhận, không chỉ nhắc người dùng tránh lỗi.

Giá trị báo cáo, khả năng tra lịch sử, mốc chờ và quyền cần xem theo mục tiêu/phạm vi được giao. Một sai mốc có thể không đổi cấp nhưng làm sai phép đo và trách nhiệm chờ; không gọi nhỏ chỉ vì không làm thay tổng tiền. Kết quả chưa biết là khoảng trống có thể dẫn tới tác động lặp, không tự là lỗi hiển thị an toàn.

### 4.4. So phương án với bằng chứng hiện có

| Phương án | Điều phải chứng minh | Câu hỏi nếu chưa có |
|---|---|---|
| Mở toàn bộ | dữ liệu/công việc/quyền/ranh giới cuối đạt, phần tồn có kiểm soát đúng quyền | có đang cho hồ sơ sai tiếp tục hoặc phát sinh lại tác động không? |
| Mở một phạm vi tách được | ranh giới không lẫn hồ sơ, phụ thuộc và retry/định danh an toàn, ngoài phạm vi có người xử lý | chia phạm vi có thật sự thực thi được hay chỉ là câu chữ? |
| Chưa mở, sửa và thử lại | công việc hiện tại vẫn có nơi nhận, kế hoạch sửa/kiểm chứng và mốc xem lại | nguồn hiện tại/phương án dự phòng có khả năng tiếp tục không? |
| Đọc/so sánh không tác động | quyền/trạng thái không làm người dùng hiểu đã được xử lý ở đích, không tạo tác động nền | có đang gọi nhầm một bản đọc là triển khai nghiệp vụ hoàn tất? |

Không bắt buộc hoãn mọi phần chỉ vì một lỗi không liên quan nếu tách được và có quyền/bằng chứng phù hợp. Cũng không tự chọn giới hạn vì nghe ít rủi ro hơn: nó có thể tăng phức tạp trạng thái/định danh/báo cáo. Bằng chứng cụ thể quyết định tính khả thi của từng lựa chọn.

## 5. Viết điều kiện trước bước phụ thuộc

### 5.1. Một điều kiện cần đóng được

Mẫu **đề xuất**:

```text
Mã điều kiện và vấn đề/tiêu chí liên quan:
Phạm vi, bước phụ thuộc và mốc xem xét:
Việc cần đạt, không chỉ tên hoạt động:
Người sửa/thực hiện, người nhận vận hành và người xác nhận theo quyền:
Tiêu chí đo/quan sát và bằng chứng có bản:
Trạng thái: chưa có bằng chứng / không khớp / đã xác nhận trong phạm vi:
Nếu chưa đạt hoặc quá mốc: hành động/điểm quyết định theo cơ chế được giao:
Quan hệ với quyết định hiện tại và hiệu lực sau xác nhận:
```

“Đối soát lại trước 10:00” là một hoạt động/mốc, chưa nói đạt là gì. “Tổng lệch nhỏ hơn 1%” cũng không tự phù hợp khi một hồ sơ sai thẩm quyền. Nếu tổ chức có tiêu chí số học được xác nhận, áp nó đúng phạm vi nhưng vẫn giữ các điều kiện nghiệp vụ bắt buộc và nhóm chưa biết.

Không ghi owner là “team” nếu không ai nhận việc. Vai trò mẫu có thể là chủ nguồn, chủ công cụ nạp, chủ nghiệp vụ, QA/vận hành, người có quyền quyết định triển khai; khi áp dụng cần người/cơ chế thực được xác nhận. Người tạo bản sửa không tự xác nhận tác động nghiệp vụ thuộc quyền người khác.

### 5.2. Phân biệt điều kiện trước mở và việc theo dõi sau

Điều kiện trước mở là điều chưa đạt thì phần phụ thuộc chưa được thực hiện. Cam kết xử lý sau áp dụng cho phần tồn được người có quyền xem xét với giới hạn/biện pháp và bằng chứng khả thi; nó không biến điều kiện trước thành một việc tùy chọn.

Ví dụ **đề xuất ngoài bộ dữ liệu**: lỗi định dạng tên cột báo cáo có thể được xem xét để lại nếu nghĩa/dữ liệu/quyền vẫn đúng, người dùng nhận biết được và tác động/khối lượng phù hợp. Điều đó khác lỗi cấp duyệt hoặc kết quả tác vụ chưa biết. Không suy mọi lỗi UI đều thấp: nhãn Đã duyệt khi mới tiếp nhận có thể dẫn người dùng làm sai công việc.

Một biện pháp thủ công phải có nguồn, người làm/người thay thế, quyền, nhịp, khối lượng và cách đối soát. “Có vận hành kiểm tra sau” không đủ để cho tạo tác động sai trước. Người dùng được dặn không bấm lại không kiểm soát retry nền hoặc yêu cầu cũ.

### 5.3. Không tạo thêm cổng phê duyệt ngoài quyền đã giao

Nếu có quyết định đúng quyền cho phép bước/phạm vi khi các điều kiện cụ thể được xác nhận, tiếp tục khi chúng đáp ứng theo cơ chế đã giao; không xin lại chỉ vì trạng thái điều kiện chuyển từ Pending sang Met. Nếu dữ kiện thay đổi vượt phạm vi, điều kiện không còn đúng hoặc cần tác động chưa được giao, đưa đúng thông tin/phương án tới người có trách nhiệm.

Trong bài, người học chỉ viết dự thảo/đề xuất; không có thao tác thật cần người dùng phê duyệt. Việc xác định người quyết định là nội dung hồ sơ, không phải lý do dừng bài khi vẫn có thể soạn gói cụ thể để đánh giá.

## 6. Kiểm chứng lại sau sửa phải đúng phần đã thiếu

### 6.1. Giữ phiên bản và tái hiện câu hỏi

Ghi bản ánh xạ/công cụ nạp, build/cấu hình, snapshot/mốc và lần chạy. Có thể sửa mapping từ M1 sang M2 mà B7 không đổi; không bắt mọi sửa dữ liệu phải đổi code, cũng không mặc định UAT cũ đủ nếu logic/phụ thuộc đã thay đổi.

Tách ba câu hỏi:

1. Quy tắc/mapping mới có đúng nguồn và nhất quán không?
2. Công cụ có nạp/đồng bộ đúng bản đó không?
3. Sau nạp, người đúng quyền tiếp tục công việc và hệ thống ngoài giữ đúng tác động không?

Một tài liệu mapping đúng chưa chứng minh job nạp đúng. Một truy vấn cho thấy trạng thái đúng chưa chứng minh quyền/tác vụ không còn được xử lý ở cả hai bên. Một unit test cho logic ngưỡng chưa chứng minh dữ liệu nhập không bypass logic đó.

### 6.2. Chọn ca từ chênh lệch và ranh giới

| Nhóm câu hỏi | Ca/quan sát đề xuất |
|---|---|
| Cấp/điều kiện trước | tiền sai kèm thiếu; hợp lệ/MISSING; FULL dưới/tại/trên ngưỡng, cấp thực tại đích |
| Trạng thái đã kết thúc | quyết định/chủ thể/dữ kiện/bản giữ đúng; nạp không tạo tác vụ/quyết định mới |
| Thiếu/ngoài tập | khóa nguồn–đích hai chiều, mapping duy nhất, nơi nhận phần ngoài phạm vi |
| Mốc/lịch sử | vào hàng đợi/cấp đầu/chủ thể được giữ, không reset theo giờ nạp |
| Kết quả chưa biết | tra theo ý định tới W, xử lý đã có/chưa chắc theo hợp đồng, không mặc định mới |
| Quyền chuyển tiếp | người đúng thực hiện được, ngoài phạm vi bị từ chối ở nơi thực thi; màn hình cũ/retry tới muộn |
| Tới mốc chuyển quyền | bản tạo/sửa/kết thúc và thông điệp đang dở sau snapshot đã được đối soát theo ranh giới |

Expected phải có nguồn trước khi đánh giá actual. Nếu thiếu hợp đồng tra/định danh hoặc nghĩa trạng thái, giải quyết đúng phần đó; chạy nhiều lần với expected mơ hồ không bù được khoảng trống.

Lần chạy UAT cũ vẫn hữu ích cho phần không bị ảnh hưởng nếu có lý do. Chạy lại ca đã để lọt và các phần liên quan theo thay đổi/bất định, không lặp vô hạn mọi ca chỉ để có số đẹp. Nếu phụ thuộc chỉ mô phỏng, kết luận giới hạn ở mô phỏng, không gán đã chứng minh W thật.

### 6.3. Hồ sơ actual cho mỗi lần kiểm chứng

```text
Case/run, nguồn tiêu chí và phiên bản:
Build/cấu hình, mapping/công cụ nạp và môi trường:
Snapshot/cohort/khóa/grain, thời điểm nghiệp vụ và phản ánh dữ liệu:
Dữ kiện, quyền, trạng thái đầu và phần được thiết lập trước:
Expected độc lập với actual:
Actual hiện diện/giá trị/trạng thái/cấp/mốc và tác động tại nguồn:
Liên kết hồ sơ, ý định, tác vụ/quyết định và log hai bên:
Phần khớp, không khớp, chưa thực hiện hoặc chưa đủ bằng chứng:
Issue còn lại, người nhận và điều kiện đóng:
```

Bảng expected trong bài không là actual của sản phẩm. Không ghi “đã khắc phục” khi mới có kế hoạch, “đã kiểm thử” khi chỉ đọc mapping hoặc “đã đối soát toàn bộ” khi chỉ nhìn tổng. Giữ run lỗi, snapshot cũ và kết quả mới; không viết đè để mọi phiên bản trông đã đúng.

## 7. Theo dõi sau chuyển và phương án phục hồi

### 7.1. Công việc không được bỏ giữa hai hệ thống

Trước mở phạm vi nào, biết hệ thống nào nhận hồ sơ mới, nơi hồ sơ cũ tiếp tục, quyền ai đang có, tác vụ nào hiệu lực và cách xử lý bản gửi tới trong khoảng chuyển. Đổi routing UI không tự chuyển quyền worker, hàng đợi, retry hoặc tích hợp ngoài.

Nếu chọn phân theo hồ sơ mới/cũ, phải nhận diện theo mốc nghiệp vụ/khóa có nghĩa; không chỉ theo ngày người dùng mở trang. Quyền đọc khác quyền sửa/quyết định/replay. Hồ sơ đã kết thúc có thể ở chế độ tra cứu nhưng không tái thực thi, hồ sơ đang dở phải có người nhận.

Nguồn tiếp tục thay đổi sau t0 cần một ranh giới cuối: snapshot/delta có bảo đảm, dừng/điều phối ghi phù hợp hoặc phương án được xác nhận khác. Delta không chỉ gồm tạo mới, mà còn cập nhật, kết thúc/hủy, đổi quan hệ/quyền và kết quả nguồn ngoài liên quan. Job báo hoàn tất chưa tự chứng minh đã áp đủ tới mốc đó.

### 7.2. Giữ mốc đo và phần chưa biết

Định nghĩa **đề xuất cần xác nhận**:

```text
Chờ đã kết thúc = bắt đầu xử lý − vào hàng đợi cấp duyệt
Tuổi mở = mốc báo cáo − vào hàng đợi, khi xác nhận còn chờ
Sai cấp lần đầu = phiếu đủ điều kiện định tuyến sai ngay lần đầu
                 / phiếu đủ điều kiện đã định tuyến lần đầu × 100%
```

Vào hàng đợi ở sau tiền/FULL và tác vụ được ghi; bắt đầu xử lý khác duyệt xong. Mốc nguồn, khóa tác vụ/lần, đơn vị/múi giờ phải đủ nghĩa. Không dùng giờ nạp hay API trả thành công thay mốc nghiệp vụ. Chờ bổ sung/xác minh có thể là chỉ số riêng.

Tập thời gian **giả lập độc lập**: W1 vào 08:00/bắt đầu 08:30 có chờ kết thúc 30 phút; W2 vào 08:10, xác nhận còn chờ lúc 11:00 có tuổi mở 170 phút/chưa có chờ kết thúc; W3 thiếu mốc bắt đầu và chưa rõ trạng thái là chưa biết, không tự mở/0. Không trộn tuổi mở với chờ kết thúc trong trung bình cùng tên.

Tập **giả lập khác**: 10 phiếu đủ điều kiện, 9 đủ log cấp đầu gồm 8 đúng/1 sai, một chưa xác nhận cấp thực. Sai cấp quan sát 1/9≈11.11%, bao phủ 9/10=90%, toàn 10 chưa biết. Không dùng 1/10 như log thiếu chắc đúng; 90% không là ngưỡng chấp nhận. Mẫu số 0 không tự 0% lỗi.

Sửa cấp sau không xóa sai đầu. Đổi dữ kiện hợp lệ cần bản/lịch sử để phân biệt. Phiếu tiền sai/thiếu chứng từ vẫn định tuyến là vấn đề riêng dù ngoài mẫu số đủ điều kiện; lỗi quyền cũng không bị che bởi tỷ lệ sai cấp thấp. Các bộ số giả chỉ kiểm tra cách tính, chưa chứng minh hệ thống thật giảm chờ/sai cấp.

Muốn đánh giá giá trị sau chuyển cần định nghĩa/nguồn nhất quán và dữ liệu/cách so sánh phù hợp; xem lưu lượng, cơ cấu phiếu, người xử lý, các thay đổi khác. Nếu định nghĩa đổi, lưu phiên bản và tính lại từ nguồn tin cậy khi có thể hoặc báo giới hạn, không tạo mốc thiếu cho đủ báo cáo.

### 7.3. Phục hồi có dữ liệu mới khác quay lại mã cũ

Xác định trước điểm kiểm tra, điều kiện dừng/xem lại, người có quyền chọn sửa tiếp/thu hẹp/quay về và công việc trong lúc đó. Hành động phụ thuộc vào trạng thái thực và phạm vi đã được giao, không có một đáp án rollback duy nhất cho mọi tình huống.

Nếu đích chưa nhận phát sinh mới, phương án quay về có thể đơn giản hơn. Sau khi đích đã có hồ sơ, quyết định hoặc tác động ngoài, nguồn cũ có thể không còn cập nhật; đổi routing về đó chưa đưa phần mới theo. Cần biết dữ liệu/quyền/tác động nào phát sinh, cách giữ/đối soát/khôi phục và ngăn thực thi lần hai.

[AWS về cutover và rollback](https://docs.aws.amazon.com/prescriptive-guidance/latest/best-practices-migration-cutover/cutover-stage.html) nhấn mạnh điểm quyết định, xử lý dữ liệu và khác biệt khi đã có thay đổi sau chuyển. Bài không mặc định ghi kép hoặc khôi phục backup là giải pháp sẵn có; đội kỹ thuật/chủ nghiệp vụ phải xác nhận cơ chế tương ứng.

Rollback mã không tự thu hồi tác vụ, quyết định, tiền hoặc tin đã phát. Khắc phục tác động cũ là hành động trong quyền với kết quả riêng; không xóa log/cấp đầu để làm báo cáo hết lỗi. Một replay dùng so sánh không tự là quyền phát lại tác động thật.

## 8. Vận dụng quyết định trong các ca độc lập

### 8.1. Hoàn tiền

Đơn hàng 900000 đồng có hai ý định hoàn 300000 và 200000; yêu cầu thứ hai gửi trùng. Khi hai khoản đã được nguồn xác nhận thành công, expected tổng 500000/còn 400000. Ba receipts không tự là ba khoản hoàn; cùng tiền không tự là cùng ý định.

Nếu UAT nộp mới đạt nhưng dữ liệu chuyển mất định danh/kết quả của ý định thứ hai, chưa được coi nó là hoàn mới ở đích. Cần nối ý định/nội dung/lần gọi tới giao dịch nguồn và trạng thái/số dư. Nguồn đã hoàn mà phản hồi/cục bộ chưa biết phải tra/đối soát, không tạo mã mới tùy ý. Cùng mã khác nội dung cần cơ chế xung đột.

Nếu replay tạo thêm 200000, tổng 700000/còn 200000 là actual sai, không sửa expected hoặc chấp nhận bằng tỷ lệ PASS cao. Cần sửa/kiểm chứng hoặc chưa dùng phần lỗi theo phương án có căn cứ, không chỉ dặn đừng bấm lại. Ngưỡng cấp duyệt phiếu 20 triệu không tự là chính sách hoàn tiền. Bài không thực hiện hoàn thật.

### 8.2. Hai CRM trong Fit-Gap

Ca Fit-Gap so sánh **hai phương án CRM**, giả lập CRM-A/CRM-B. UAT/đối soát một hành trình hay prototype/mock chỉ chứng minh đúng phần đã thử, không tự toàn bộ fit hoặc sản phẩm thực sẵn sàng triển khai. Giữ yêu cầu, tiêu chí, cấu hình/phiên bản và mức bằng chứng tương đương cho cả hai.

Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn thắng. Không sửa nhu cầu theo bên ưa thích hoặc dùng một tổng dữ liệu khớp che mất quan hệ/quyền/công việc. Quyết định lựa chọn, nghiệm thu bản giải pháp và quyết định triển khai là các nội dung cần ghi rõ phạm vi/quyền, không tự suy từ nhau.

### 8.3. Ba hồ sơ nhà cung cấp riêng

Có **ba hồ sơ độc lập với Fit-Gap**. Bên chưa chứng minh đủ điều kiện phải loại trước chấm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện bắt buộc: chỉ NCC-1/NCC-3 vào chấm ở lần xét này.

Nếu công cụ chạy tốt nhưng dữ liệu chuyển ánh xạ Đã nhận thành Đủ điều kiện, không cho NCC-2 vào chấm “có điều kiện”. Giá/điểm không bù điều kiện chưa chứng minh. Chưa có điểm/trọng số thì chưa xếp hai bên còn lại. Nếu được phép bổ sung/xét lại, giữ bằng chứng/kết luận/phiên bản từng lần, không viết lại quá khứ hoặc dùng hồ sơ CRM thay dữ liệu.

### 8.4. API giao hàng

Đối soát theo mã vận đơn/mã sự kiện. Ví dụ **giả lập bổ sung**: nguồn xác nhận thứ tự nghiệp vụ E1→E2→E3 cho WB001; nhận E1,E3,E3,E2. Có bốn receipts, ba cặp khóa duy nhất; E3 trùng, E2 muộn; cuối chuỗi E2 đã có. Không suy thứ tự chỉ từ tên mã hoặc thứ tự mạng.

UAT nhận API đạt chưa chứng minh dữ liệu lịch sử/khóa xử lý đã chuyển đủ. Đã thấy khóa chưa tự là đã xử lý xong; bản trùng cần nối cùng công việc để tra/tiếp tục, không tạo lại tác động. Cùng khóa khác nội dung cần xung đột theo hợp đồng, E2 cũ không được làm lùi chỉ vì tới sau E3.

Chưa thấy E2 ngay sau E3 chưa đủ gọi thất lạc, cần tập kỳ vọng, mốc/hạn và đối soát hai bên. eventId rỗng ở một bản đã nhận là lỗi dữ liệu khác sự kiện không tới. Đề hiện tại chưa cho nghĩa trạng thái cụ thể/chính sách thông báo, nên không tự gán E3 là Đã giao hoặc thêm điều kiện từ tình huống khác. API thành công theo phạm vi lời hứa chưa tự là giao dịch nghiệp vụ hoàn tất; replay thật phải theo quyền/cơ chế có nguồn.

## 9. Gợi ý tự đối chiếu đề P-CHANGE

Đây là hướng giải cho dữ kiện giả lập. Không phải biên bản đã có quyết định hay bằng chứng một lần triển khai thật. Phương án khác vẫn có thể phù hợp nếu giữ quy tắc, quyền, phạm vi và điều kiện kiểm chứng được.

### 9.1. Số lượng và tổng chưa chứng minh đúng đối tượng

```text
Nguồn: P01,P02,P03,P04,P05,P07,P08 = 7 khóa
Đích:  P01,P02,P03,P04,P06,P07,P08 = 7 khóa
Chung: P01,P02,P03,P04,P07,P08 = 6 khóa
Chỉ nguồn: P05 = 1; chỉ đích: P06 = 1
Hợp khóa: 8
Tổng tiền khai báo mỗi bên = 77000000 đồng
Chênh tổng đích − nguồn = 0
```

Sáu khóa chung có cùng tiền khai báo, tổng 70000000 đồng. P05 thiếu ở đích có 7000000; P06 không thuộc tập nguồn lại có 7000000 ở đích. Phân rã chênh tổng: 0 trên khóa chung −7000000 do P05 +7000000 do P06 = 0. Đây là cân đối của hai tập, không gán giá trị tiền thiếu thực tế thành 0 hoặc kết luận thiệt hại tiền thật bằng 0.

P05/P06 đã được xác nhận là hai hồ sơ khác; không ghép chúng bằng số tiền. Nếu chỉ COUNT(*)/SUM(amount), hoặc INNER JOIN chỉ sáu khóa chung rồi so tiền, sẽ bỏ lọt vấn đề. Dữ kiện đang cho một dòng/khóa nên không cần DISTINCT để làm tập “sạch”.

Các tổng là giá trị khai báo, chưa phải tổng đã duyệt/đã chi. Cùng tiền ở P02/P03/P04 không làm sai trạng thái/cấp biến mất. P01 chỉ khớp phần đã được đề xác nhận, chưa là bằng chứng mở tất cả các phần khác.

### 9.2. Bảng chênh lệch theo khóa

| Khóa | Quan sát từ đề | Kết luận hiện tại có căn cứ | Việc cần trước tiếp tục phần liên quan |
|---|---|---|---|
| P01 | dữ liệu/công việc/mốc/liên kết khớp | khớp trong phạm vi đối soát hiện có | giữ evidence; vẫn nằm trong ranh giới cuối nếu nguồn còn đổi |
| P02 | đúng 20 triệu/FULL, nguồn giám đốc, đích trưởng bộ phận | sai cấp ở đích theo nguồn bắt buộc | sửa mapping/công việc theo nguồn và kiểm chứng cấp thực, không cho tiếp tục sai cấp |
| P03 | MISSING nhưng đích có tác vụ trưởng bộ phận | vi phạm điều kiện chứng từ trước cấp | giữ trả bổ sung/chưa cấp; xác định cách xử lý tác vụ nạp và kiểm chứng không có tác vụ trái điều kiện |
| P04 | đã kết thúc có quyết định, đích trở lại chờ và mất liên kết quyết định | sai trạng thái/lịch sử, có nguy cơ quyết định/tác động lại | khôi phục nghĩa kết thúc và liên kết nguồn, kiểm tra nạp/tra cứu không tái thực thi |
| P05 | chỉ nguồn trong cùng cohort/mốc | thiếu đối ứng ở đích, công việc có thể không có người nhận | xác minh đường trích/nạp/mapping, chuyển đúng hoặc giữ ngoài phạm vi có quyết định/nơi xử lý rõ |
| P06 | chỉ đích, không có đổi mã hợp lệ từ P05 | hồ sơ ngoài tập nguồn của đợt, chưa rõ nguồn gốc/được đưa vào vì sao | xác minh xuất xứ/phạm vi, xử lý trong quyền; không ghép P05 hoặc tự kết luận hành vi gian lận |
| P07 | tiền/cấp/trạng thái khớp nhưng mốc 08:00 bị thay 09:05 | sai mốc/lịch sử, làm ngắn phép đo chờ | giữ mốc gốc/quan hệ lần, sửa cách nạp/tính và kiểm chứng báo cáo |
| P08 | I08/kết quả W chưa rõ, đích sẵn để nộp mới không nối I08 | chưa đủ kết quả và định danh để tiếp tục an toàn; nguy cơ tác động lặp | tra W theo ý định/nội dung, nối tác vụ/kết quả hoặc giữ chưa biết theo cơ chế, không tự nộp mới |

Đây là phân loại và việc cần làm, chưa tự chốt nguyên nhân kỹ thuật của từng dòng. P02 có thể liên quan mapping, cấu hình hay cách tạo tác vụ từ dữ liệu nạp; phải điều tra đúng nguồn. Bảng đã đủ để biết không nên mở toàn bộ hiện trạng, không cần bịa nguyên nhân để đi tới kết luận đó.

P08 chưa được cộng là một tác vụ thừa vì đề chưa xác nhận W có/không tác vụ. Nó là điểm chưa biết với hành vi đích có thể gây lặp. P03/P04 là dữ liệu nạp trong diễn tập, không khẳng định đã có quyết định/thông báo thật sai trên sản xuất. Giữ giới hạn này trong báo cáo.

### 9.3. Vì sao giữ kết quả UAT nhưng chưa mở toàn bộ

UAT 12/12 đạt có giá trị cho B7/C1 trên dữ liệu được tạo qua luồng đã thử, gồm ca ngưỡng và ngoại lệ. Nó chưa bao phủ công cụ M1 hoặc các hồ sơ chuyển đang có. Không sửa 12 PASS thành FAIL chỉ vì xuất hiện câu hỏi khác, nhưng cập nhật báo cáo sẵn sàng để thể hiện chênh và giới hạn.

Đối soát M1 hiện có vi phạm cấp/chứng từ, trạng thái kết thúc và thiếu/ngoài tập; mốc đo sai và kết quả chưa biết. Các yếu tố này ảnh hưởng hành vi/quan sát thật khi mở công việc. Dữ kiện còn thiếu phần thay đổi sau t0 tới lúc chuyển quyền 10:00. Vì vậy UAT đạt và tổng bằng không đủ ủng hộ phương án A.

### 9.4. Chọn đề xuất hiện tại

**Đề xuất C: chưa mở toàn bộ theo gói hiện tại; giải quyết/kiểm chứng các điều kiện trước bước phụ thuộc và xem lại phạm vi.** Đây là đề xuất từ dữ kiện, chưa là quyết định của người có thẩm quyền hoặc thao tác dừng/chuyển thật.

Phương án B có thể được đánh giá tiếp nếu hồ sơ mới/cũ tách được. Hiện chưa có bằng chứng phân luồng, retry cũ, quyền và báo cáo theo phương án đó nên chưa được tự mở ngay. Không được lấy một câu “cũ ở lại” thay cơ chế nhận diện hồ sơ, người nhận, tác vụ hiệu lực, nguồn ngoài và cách người dùng tìm đúng nơi.

Nếu về sau có evidence ranh giới/phụ thuộc và quyền phù hợp, có thể đề xuất một phạm vi giới hạn, với phần cũ được giữ ở luồng có người nhận. Không nhất thiết mọi lỗi mapping hồ sơ cũ phải chặn một phần mới hoàn toàn độc lập đã được chứng minh. Nhưng phạm vi độc lập phải được xác nhận, không tự suy từ tên pilot.

Giữ nguồn đang phục vụ công việc theo cơ chế hiện tại trong lúc chưa chuyển là hướng đề xuất của bài; cũng cần xác nhận khả năng/nhân sự/phụ thuộc. Nếu nguồn không thể tiếp tục, đó là dữ kiện quan trọng để xem phương án khác, không là quyền cho đích xử lý sai điều kiện bắt buộc.

### 9.5. Bảng điều kiện trước mở đề xuất

| Điều kiện | Chủ thể trách nhiệm đề xuất | Tiêu chí/bằng chứng cần có | Nếu chưa đạt |
|---|---|---|---|
| C-ID: tập khóa/quan hệ đúng | chủ nguồn + chủ M1/mapping, QA/BA đối chiếu nghĩa | P05 có đối ứng hoặc phương án ngoài phạm vi được quyết định; P06 có xuất xứ/phạm vi hợp lệ hoặc được xử lý trong quyền; so hai chiều và quan hệ trên bản nạp sửa | chưa mở phần hồ sơ/công việc phụ thuộc, giữ danh sách/người nhận |
| C-RULE: tiền/chứng từ/cấp đúng | chủ nghiệp vụ xác nhận chuẩn, đội nạp/thực thi sửa, QA kiểm chứng | P02 đúng cấp giám đốc; P03 trả bổ sung/chưa cấp; ca tiền sai, MISSING/FULL và dưới/tại/trên ngưỡng; actual tác vụ liên kết trên bản phù hợp | không cho phần lỗi tiếp tục, không đổi nguồn/expected cho hợp actual |
| C-HISTORY: kết thúc/lịch sử không tái tạo | chủ dữ liệu/công việc và chủ W | P04 giữ quyết định/chủ thể/bản/dữ kiện, trạng thái kết thúc; nạp/tra/replay liên quan không tạo quyết định/tác vụ mới trái hợp đồng | chưa cho hồ sơ kết thúc đi vào luồng thực thi mới |
| C-UNKNOWN: kết quả I08 được quản lý đúng | chủ W/tích hợp và vận hành được giao | tra theo I08/nội dung/lần, nối tác vụ/kết quả; hoặc giữ chưa biết có người nhận/luồng an toàn; không cho đích tự nộp mới có thể lặp | chưa thực thi lại ý định chưa rõ; giải quyết khoảng trống định danh/tra cứu |
| C-METRIC: mốc/lịch sử/nguồn đo đúng | chủ dữ liệu/chỉ số, đội nạp/báo cáo | P07 giữ 08:00, khóa tác vụ/lần đúng; đối chiếu mốc/cấp đầu và báo phần thiếu; actual báo cáo trên dữ liệu sửa | chưa coi báo cáo/chờ đã đạt; xem phần sử dụng phụ thuộc theo tiêu chí |
| C-CUT: dữ liệu cuối và quyền có ranh giới | chủ nguồn/đích/tích hợp/vận hành | áp/đối soát tạo/sửa/kết thúc/quyền và thông điệp liên quan tới mốc chuyển đã chốt; ai được ghi/quyết định, ca màn hình cũ/retry muộn | chưa chuyển quyền nếu không giữ được nhất quán/tác động |
| C-OPS: người nhận/khôi phục và phạm vi được quyết định | chủ nghiệp vụ/vận hành/người có quyền triển khai theo cơ chế | runbook, ca diễn tập, nguồn công việc cũ/mới, hỗ trợ và tiêu chí xem lại/quay về; quyết định có phạm vi/điều kiện/hiệu lực | chưa tự triển khai bằng chữ ký UAT chung hoặc giờ kế hoạch |

Đây là nhóm điều kiện cho bài, không là danh sách phê duyệt bắt buộc của mọi tổ chức. Khi áp dụng cần người nhận cụ thể và bằng chứng thực, không chỉ tên vai trò/ID mẫu. Mốc dự kiến 10:00 không tự làm điều kiện đạt; nếu chưa xong trước đó, báo tình trạng/phương án cho người có trách nhiệm thay vì đổi ngày/đóng issue để hết quá hạn.

Nếu người có quyền đã cho phép một phạm vi khi các điều kiện xác nhận được đáp ứng, thực hiện theo đó; không xin lại mọi lần cập nhật evidence. Nếu điều kiện thay đổi hoặc phát hiện mới vượt phạm vi, ghi rõ ảnh hưởng và điểm quyết định cần xem lại.

### 9.6. Ca kiểm chứng lại gắn với vấn đề

| Ca đề xuất | Input/phạm vi | Expected chính và nơi quan sát |
|---|---|---|
| RT-ID | nạp lại tập/mapping có bản với P05/P06 | hiện diện đúng cohort/quan hệ, có giải thích ngoài phạm vi; so hai chiều theo khóa |
| RT-RULE | P02/P03 và ca biên/điều kiện liên quan đi qua đường nạp sửa | tiền → chứng từ → cấp đúng tại tác vụ thực; không chỉ kiểm tra response nạp |
| RT-CLOSED | P04 cùng lịch sử/quyết định | giữ kết thúc và bằng chứng gốc, không tạo việc/quyết định mới; tra cứu trong quyền |
| RT-WAIT | P07 và mốc báo cáo được chọn | giữ 08:00 cùng task/lần, tính đúng; không reset bằng giờ nạp |
| RT-I08 | W đã có kết quả hoặc còn chưa xác định theo dữ liệu thử riêng | mỗi đường giữ cùng ý định/kết quả; không tự tạo thao tác mới; quan sát W và liên kết hai bên |
| RT-CUT | thay đổi có kiểm soát giữa snapshot và ranh giới cuối | đích/phương án ngoài phạm vi phản ánh đúng bản, quyền và người nhận |
| RT-OLD | yêu cầu từ màn hình/worker cũ tới sau chuyển | xử lý theo quyền/trạng thái đã chốt, không hai tác động ngoài chính sách |
| RT-WORK | người đúng quyền tiếp tục nhóm hồ sơ đã chọn; ngoài phạm vi thử hành động | công việc đúng bản/trạng thái, không quyết định trái quyền hoặc bị bỏ rơi |

Bản nạp sửa có thể là M2 nếu đội chọn sửa mapping; đó là đề xuất định danh, chưa có actual PASS. Cần ghi build/cấu hình/dữ liệu/mapping và run sau, giữ M1 và UAT cũ. Phần B7/C1 không bị thay có thể dùng lại evidence với lý do; phần mapping/quan hệ/quyền/công việc chưa thử cần bằng chứng mới.

### 9.7. Mẫu đề xuất quyết định

> **Dự thảo học tập tại 09:15:** Đề xuất chưa chuyển toàn bộ nhóm A sang hệ thống mới ở hiện trạng B7/C1 với dữ liệu nạp M1. Ghi nhận 12/12 ca UAT đạt trong phạm vi dữ liệu tạo qua luồng đã thử; chưa xác nhận dữ liệu/công việc do M1 nạp. Đối soát cùng t0 có P02/P03 vi phạm điều kiện/cấp, P04 sai trạng thái/lịch sử, P05/P06 thiếu/ngoài tập, P07 sai mốc và P08 chưa rõ kết quả/định danh. Tổng bảy hồ sơ/77000000 mỗi bên không loại trừ các vấn đề đó. Giải quyết/kiểm chứng các điều kiện trước theo bảng, đồng thời chốt phần phát sinh và quyền tới mốc chuyển. Phương án chỉ nhận hồ sơ mới được xem xét khi có bằng chứng tách luồng/phụ thuộc và người nhận phần cũ. Đây là đề xuất, chưa là quyền triển khai hoặc quyết định thật; việc thực hiện tiếp theo theo phạm vi/quyền được giao.

09:15 là mốc **giả lập được chọn cho bản đề xuất**, không được ghi như thời điểm thực của dự án. Khi áp dụng, cần người/cơ chế quyết định, trạng thái từng điều kiện và đường dẫn evidence thật. Không viết “đã được phê duyệt” cho một bản nháp.

### 9.8. Mốc chờ cho P07 và dữ liệu mới sau t0

Nếu xác nhận P07 vẫn chờ lúc 09:15, tuổi mở theo mốc nguồn 08:00 là 75 phút; theo mốc đích sai 09:05 chỉ 10 phút. Chênh 65 phút là sai phép đo do reset mốc, chưa phải chờ đã giảm. Chưa có mốc bắt đầu xử lý thì chưa tính chờ đã kết thúc; không gán 0.

Sau sửa các dòng tại t0, nguồn còn hoạt động nên cần ranh giới cuối trước chuyển: một P04 kết thúc sau snapshot, thay người nhận hoặc hồ sơ mới có thể làm đích cũ lại sai. Đối soát một snapshot khớp không tự chứng minh tương lai tới 10:00 khớp. Cần cơ chế nêu ở C-CUT, phù hợp phương án thực được chọn.

Nếu đã mở đích và có quyết định mới rồi phát hiện lỗi, phải giữ/đối soát phần mới, tác động W và quyền trước khi quay về. Không khôi phục nguồn cũ rồi gọi lại mọi thao tác từ đích. Giữ lịch sử quyết định và issue; xác định người nhận/giới hạn thay vì suy tổng thiệt hại thật từ bài giả lập.

## 10. Bài tập mở rộng

Các đề độc lập với P-CHANGE hoặc là biến thể được ghi rõ. Không cộng số liệu vào bảng chính. Làm trước khi xem gợi ý phần 11.

### Bài 1. Chênh do phương pháp hay lỗi thật?

Biến thể giả lập: nguồn được chụp 09:00, đích phản ánh 08:55; một báo cáo đếm lần nhận còn báo cáo kia đếm ý định. Chưa biết mapping trạng thái. Có được dùng ngay kết luận của bộ P-CHANGE cho biến thể này không? Hãy lập các bước chốt cohort/grain/mốc/khóa/nghĩa rồi nêu điều còn phải xem trước quyết định.

### Bài 2. Điều kiện trước hay cam kết sau?

Một dự thảo ghi: “UAT đạt, chỉ còn lỗi biên 20 triệu và thiếu liên kết tác vụ; cho mở rồi theo dõi, sửa trong D+3”. Mốc D+3 là đề xuất học tập, chưa có quyết định thật. Viết lại đề xuất phù hợp nguồn; nêu vì sao một owner/ngày hẹn chưa đủ và phương án giới hạn phải có bằng chứng gì.

### Bài 3. Số liệu và kết luận

Dùng các tập độc lập ở phần 7: W1 08:00→08:30, W2 vào 08:10/chờ tại 11:00, W3 thiếu mốc/chưa rõ trạng thái; 10 phiếu đủ điều kiện, 9 đủ log/1 sai/1 chưa rõ. Tính các đại lượng, độ bao phủ và phần chưa biết. Có dùng chúng để tuyên bố đã cải thiện sau triển khai không?

### Bài 4. Hoàn tiền và API

Đơn 900000 có hai ý định hoàn 300000/200000, thứ hai trùng. UAT mới đạt nhưng dữ liệu chuyển thiếu kết quả/định danh của ý định thứ hai. Nêu expected và việc cần trước retry, không dùng ngưỡng phiếu làm quyền hoàn tiền.

Ca khác: nguồn xác nhận E1→E2→E3/WB001, nhận E1,E3,E3,E2. Đếm receipts/khóa duy nhất, phân loại và nêu bằng chứng cần trước gọi thất lạc hoặc kết luận tác động hoàn tất chỉ từ 2xx.

### Bài 5. Lựa chọn giải pháp và nhà cung cấp

Fit-Gap so đúng hai CRM-A/CRM-B, chưa đủ đáp ứng/chi phí, mới có mock một phần. Ca riêng có ba hồ sơ NCC-1/NCC-2/NCC-3; NCC-1/NCC-3 chứng minh đủ, NCC-2 chưa chứng minh một điều kiện bắt buộc. Hãy nêu kết luận được/chưa được cho từng ca, tập được chấm và vì sao không dùng “chấp nhận có điều kiện” để bỏ điều kiện bắt buộc.

## 11. Gợi ý tự đối chiếu bài mở rộng

### 11.1. Bài 1

Biến thể chưa cùng mốc/grain và chưa rõ trạng thái, nên không sao kết luận lỗi cụ thể P02–P08 sang nó. Chốt tập/phạm vi/khóa/mapping, snapshot và mốc phản ánh, loại đối tượng đếm, tiền/đơn vị và trạng thái. So lại hai chiều đúng tập, giữ raw và phần chưa biết, rồi xét nguồn quy tắc/tác động.

Đó không là lý do tự triển khai trong lúc chưa biết. Nếu bằng chứng thiếu có thể che điều kiện bắt buộc hoặc tác động lặp, cần giải quyết trước phần phụ thuộc hoặc chứng minh một phạm vi tách được. Không gọi mọi chênh là độ trễ để bỏ qua; cũng không kết luận gian lận/mất dữ liệu chỉ từ hai báo cáo khác nghĩa.

### 11.2. Bài 2

Từ 20000000/FULL phải giám đốc. Thiếu liên kết tác vụ có thể khiến kết quả không rõ và retry lặp. Owner/D+3 là một cam kết, chưa là biện pháp giữ kết quả đúng trước dùng. Đề xuất chưa mở phần lỗi cho tới sửa/kiểm chứng hoặc chọn phạm vi/luồng khác có căn cứ đúng quyền.

Điều kiện cần tiêu chí, source evidence, bản, người sửa/xác nhận/nhận vận hành, điểm áp dụng và hành động nếu chưa đạt. Phạm vi giới hạn cần phân luồng/định danh/quyền/phụ thuộc, người nhận hồ sơ ngoài và ca retry/màn hình cũ/báo cáo. Nếu đã được giao quyền thực hiện khi điều kiện đáp ứng, tiếp tục theo đó; không thêm cổng hỏi lại mọi việc.

### 11.3. Bài 3

W1 chờ kết thúc 30 phút; W2 tuổi mở 170 phút, chưa có chờ kết thúc; W3 chưa biết, không tự mở/0. Không trộn tuổi mở vào trung bình chờ kết thúc. Sai cấp quan sát 1/9≈11.11%, bao phủ 9/10=90%, toàn 10 chưa biết; không gán log thiếu theo expected. Sửa sau giữ cấp đầu, dữ kiện đổi hợp lệ cần lịch sử.

Các phép tính giả lập không chứng minh cải thiện thật. Cần cùng định nghĩa/nguồn và dữ liệu/cách so sánh phù hợp; xem thay đổi lưu lượng/cơ cấu/quyền/người xử lý và điều kiện liên quan. Mẫu số 0 hoặc log thiếu không tự là không lỗi. Phiếu thiếu điều kiện vẫn định tuyến và sai quyền là vấn đề riêng.

### 11.4. Bài 4

Hoàn đúng 500000/còn 400000 khi hai khoản được nguồn xác nhận. Bản gửi trùng không thêm ý định/tác động thứ ba. Nối mã đơn, ý định/nội dung/lần, giao dịch nguồn/trạng thái/số dư trước retry; đích thiếu dòng không chứng minh chưa hoàn. Không tạo mã mới tùy ý, cùng tiền không tự là trùng, cùng mã khác nội dung cần hợp đồng. Quyền hoàn chưa được nguồn bài cho, không suy từ ngưỡng phiếu.

API có bốn receipts/ba cặp khóa, E3 trùng/E2 muộn; cuối chuỗi E2 đã tới. Chưa thấy ngay sau E3 chưa đủ gọi mất: cần tập kỳ vọng, mốc/hạn và nguồn–đích. Nhận/lưu/2xx theo hợp đồng chưa tự chứng minh tác động xong; đã thấy khóa cũng chưa là đã xử lý. Giữ lịch sử/ngữ nghĩa/thứ tự nguồn, không lấy E2 nhận cuối làm lùi, không tự thêm nghĩa trạng thái/thông báo chưa cho.

### 11.5. Bài 5

Hai CRM vẫn là hai phương án; mock/đáp ứng một phần chưa toàn bộ fit hoặc năng lực sản phẩm/cấu hình thật. Chưa đủ đáp ứng/chi phí thì chưa chọn thắng; không sửa nhu cầu theo bên ưa thích.

Ba hồ sơ độc lập CRM: NCC-2 chưa chứng minh đủ phải loại trước chấm, chỉ NCC-1/NCC-3 vào chấm ở lần xét này. Giá/điểm không bù điều kiện, chưa có điểm/trọng số thì chưa xếp hai bên. Bổ sung/xét lại nếu được phép phải có nguồn/bằng chứng/phiên bản và lịch sử, không sửa quá khứ thành đã đủ từ đầu. Chấp nhận có điều kiện không biến tiêu chí bắt buộc chưa đạt thành đạt.

## 12. Những lỗi thường gặp trong bản đề xuất quyết định

| Lỗi | Cách sửa lập luận/hồ sơ |
|---|---|
| UAT PASS là đủ mọi điều kiện triển khai | giữ phạm vi bản/dữ liệu/ca, thêm đối soát/công việc/quyền/ranh giới liên quan |
| Có chênh mới nên xóa mọi kết quả UAT cũ | xác định phần còn giá trị/phần chưa chứng minh, không viết lại actual |
| Số lượng/tổng bằng là đầy đủ và đúng | so từng khóa hai chiều, trạng thái/cấp/mốc/quan hệ và nguồn quy tắc |
| P05/P06 cùng tiền nên gộp | tôn trọng định danh/ánh xạ đã xác nhận, giữ nhóm thiếu/ngoài tập |
| Chênh ròng 0 nên thiệt hại/rủi ro 0 | phân rã theo khóa, không suy tác động tiền thật từ tổng khai báo |
| Sai cấp/thiếu chứng từ được sửa sau vì ít ca | giữ điều kiện bắt buộc, sửa/kiểm chứng hoặc chưa dùng phần lỗi có căn cứ |
| Chỉ mở mới/pilot tự là an toàn | chứng minh phân luồng, quyền, retry/phụ thuộc và nơi nhận phần ngoài |
| Đích thiếu kết quả là chưa có tác động | tra/đối soát nơi thực thi theo ý định, giữ chưa biết khi cần |
| Xóa quyết định/lịch sử để hồ sơ nạp lại dễ | giữ nguồn/bản/chủ thể, nạp không tái thực thi trái quyền |
| Ngày/giờ nạp thay mốc chờ | bảo toàn mốc gốc/khóa lần, báo thiếu dữ liệu và phiên bản phép đo |
| Snapshot đã khớp nên tới giờ mở chắc khớp | xử lý phần thay đổi sau snapshot tới ranh giới chuyển quyền |
| Owner/ngày hẹn thay tiêu chí điều kiện | ghi outcome/bằng chứng/người xác nhận và hành động chưa đạt |
| Bảng expected/run mẫu là evidence thực | thực hiện/đọc actual đúng bản/phạm vi, giữ giới hạn mô phỏng |
| Job nạp hoàn tất là người dùng tiếp tục được | kiểm tra tác vụ/người nhận/quyền và ca nghiệp vụ sau nạp |
| Đổi routing về là khôi phục mọi thứ | đối soát phần phát sinh mới và tác động ngoài, xử lý trong quyền |
| Chữ ký UAT hoặc lịch 10:00 tự là quyền triển khai | ghi quyết định/phạm vi/điều kiện/hiệu lực theo cơ chế được giao |

Một đề xuất tốt cho phép người quyết định thấy phần đã được chứng minh, chênh lệch nào ảnh hưởng hành vi, phần nào chưa biết và bằng chứng nào có thể thay đổi lựa chọn. Giữ các điều kiện cụ thể giúp công việc tiếp tục đúng quyền; tỷ lệ PASS, tổng tiền hoặc một mốc kế hoạch không thay được những bằng chứng đó.
