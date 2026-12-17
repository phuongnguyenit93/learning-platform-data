# Nghiệm thu hợp đồng phát hành thiếu xác nhận điều kiện bắt buộc

> Một hợp đồng đã có số không chứng minh rằng mọi điều kiện trước phát hành đã được xác nhận đúng người, đúng nội dung và đúng thời điểm. Khi phát hiện thiếu xác nhận sau phát hành, phải tách kết luận nghiệm thu hệ thống khỏi việc xác định nghĩa vụ hợp đồng, giữ nguyên bằng chứng lịch sử và xử lý theo thẩm quyền thay vì tự hủy, ký bù lùi ngày hoặc từ chối quyền lợi.

## Mục tiêu học tập

- Xây dựng căn cứ kiểm thử điều kiện bắt buộc theo sản phẩm, kênh, phương án và phiên bản quy tắc áp dụng.
- Phân biệt chưa thực hiện điều kiện với đã thực hiện nhưng chưa tìm thấy, chưa liên kết hoặc chưa kiểm chứng bằng chứng.
- Kiểm tra riêng bên mua, người được bảo hiểm, người thụ hưởng, người nộp hộ và người có quyền duyệt hoặc chuyển phát hành.
- Tái dựng chuỗi quyết định, giải thích, phản hồi, tiền và lệnh phát hành để xác định lỗi ở thời điểm thực tế.
- Thiết kế kết quả nghiệm thu và biên bản bàn giao có đầu vào, kết luận, người nhận và các việc còn mở.
- Kiểm chứng bổ sung, yêu cầu trùng, mất phản hồi và thay đổi đồng thời mà không tạo hợp đồng hay giữ hạn mức lặp.
- Chọn đúng phiên bản có hiệu lực tại ngày sự kiện khi nối sang giải quyết quyền lợi; không dùng bản sửa mới để viết lại quá khứ.

## 1. Phạm vi: nghiệm thu việc phát hành, không tự phán quyết hợp đồng

Bài học tập trung vào phân tích nghiệp vụ bảo hiểm khi hệ thống đã tạo hợp đồng nhưng hồ sơ không chứng minh được một điều kiện bắt buộc trước phát hành. Đối tượng nghiệm thu là hành vi hệ thống, dữ liệu đầu ra và đường xử lý ngoại lệ, không chỉ màn hình có hiện dấu tích hay không.

Cần phân biệt bốn phạm vi kết luận trong biên bản:

| Bối cảnh | Câu hỏi phải trả lời | Không được đánh đồng |
|---|---|---|
| Kiểm thử nghiệm thu bằng dữ liệu giả lập | Bản phần mềm có chặn hoặc xử lý đúng ca thiếu xác nhận không? | Ca chạy được không chứng minh sẵn sàng áp dụng mọi sản phẩm |
| Phát hiện trên hợp đồng đã phát hành trong vận hành | Đã phát sinh kết quả gì, phạm vi ảnh hưởng nào và ai xử lý? | Lỗi kiểm soát nội bộ không tự quyết định hiệu lực pháp lý |
| Nghiệm thu bản sửa | Lỗi đã được ngăn trên bộ ca, phiên bản và phạm vi kiểm thử nào? | Bản sửa đạt không tự giải quyết hết hồ sơ khách hàng cũ |
| Đóng hồ sơ sự cố | Mỗi đầu việc và nghĩa vụ còn mở đã có kết quả hoặc chuyển trách nhiệm hợp lệ chưa? | Bàn giao thành công không đồng nghĩa mọi kết luận chuyên môn đã xong |

Toàn bộ sản phẩm, người, số tiền, thời hạn, mã hồ sơ, quyền phê duyệt và kết quả kiểm thử dưới đây là **giả lập để học tập**. Không có dữ liệu khách hàng thật; không dùng các con số làm tiêu chuẩn nhận bảo hiểm của doanh nghiệp. Phần hướng dẫn kiểm soát là thiết kế minh họa, cần được chủ sản phẩm, nghiệp vụ, pháp chế và vận hành xác nhận trước khi áp dụng.

Một căn cứ pháp lý hẹp cần tôn trọng: Luật Kinh doanh bảo hiểm quy định nội dung và bằng chứng giao kết tại Điều 17–18; Điều 19 đặt yêu cầu về giải thích và bằng chứng bên mua hiểu rõ loại trừ. Điều 20 quy định nghĩa vụ của doanh nghiệp. Không được suy từ một cờ thiếu xác nhận rằng hợp đồng tự vô hiệu hoặc khách hàng tự mất quyền. Việc áp dụng phải do bộ phận có thẩm quyền đối chiếu hồ sơ. [Nguồn luật chính thức](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

## 2. Năm kết luận phải lưu độc lập

Một lỗi phổ biến là dùng một trường `status` để thể hiện cả chất lượng hồ sơ lẫn hiệu lực bảo hiểm. Cần ít nhất năm trục nghiệp vụ:

| Trục | Ví dụ trạng thái | Bằng chứng tương ứng |
|---|---|---|
| Điều kiện trước phát hành | Chưa được đánh giá, đạt, thiếu, không áp dụng có căn cứ | Phiên bản quy tắc, dữ liệu, người đánh giá và lý do |
| Kết quả phát hành ở nguồn | Chưa có lệnh, đang xử lý, đã tạo, lỗi xác định, chưa rõ kết quả | Mã ý định, mã lệnh, phản hồi và kết quả tra cứu nguồn |
| Hồ sơ sự cố | Mới phát hiện, đang khoanh vùng, chờ chuyên môn, đã xử lý hoặc đã chuyển trách nhiệm | Biên bản, người phụ trách, việc còn mở và biên nhận |
| Nghĩa vụ và phiên bản hợp đồng | Theo kết luận có thẩm quyền cho từng thời kỳ, có thể còn đang xem xét | Hồ sơ giao kết, điều khoản, văn bản và phạm vi kết luận |
| Nghiệm thu phần mềm | Không đạt, đạt có phạm vi xác định, chưa đủ bằng chứng | Bản dựng, bộ ca, kết quả chạy và lỗi còn mở |

Ví dụ: `ISSUE=CREATED`, `CONDITION=NOT_PROVEN`, `INCIDENT=LEGAL_REVIEW`, `UAT=FAIL` hoàn toàn có thể cùng đúng. Chúng không cho phép tự gán `POLICY=VOID`.

Ngay cả chữ “thiếu” cũng cần cụ thể: thiếu hành vi, thiếu tệp, thiếu liên kết, thiếu xác minh chủ thể hay thiếu kết luận nội bộ? Nếu chưa đủ căn cứ, dùng trạng thái chưa chứng minh thay vì kết luận khách hàng chưa làm.

## 3. Xác định điều kiện bắt buộc từ đâu

### 3.1 Lập sổ điều kiện có phiên bản

Không viết ca nghiệm thu chỉ từ câu “phải có xác nhận”. Mỗi dòng điều kiện cần xác định:

| Thành phần | Nội dung phải nêu |
|---|---|
| Mã và nguồn | Quy tắc sản phẩm, kênh, quyết định thẩm định hoặc yêu cầu cụ thể nào |
| Phạm vi | Hồ sơ, người, quyền lợi, tài sản hoặc địa điểm nào |
| Tổ hợp áp dụng | Sản phẩm, kênh phân phối, loại giao dịch và thời kỳ |
| Chủ thể cần thực hiện | Bên mua, người được bảo hiểm hoặc người đại diện theo căn cứ nào |
| Hành vi | Xác nhận nội dung, cung cấp bằng chứng, nộp phí, phê duyệt hay việc khác |
| Bộ nội dung | Phiên bản phương án, quyết định, điều khoản, bảng phí và danh mục tài liệu |
| Căn cứ đạt | Bằng chứng nào đủ, ai có quyền kiểm tra và kết luận |
| Mốc cần đạt | Trước gửi lệnh, trước ghi phát hành hoặc mốc khác đã được xác nhận |
| Thời hạn và thay đổi | Hết hạn khi nào, thay đổi gì làm phải đánh giá lại |
| Ngoại lệ | Có được miễn không; ai có quyền; điều kiện nào không được miễn theo quy trình này |

Phân biệt điều kiện pháp luật, điều kiện giao kết của sản phẩm, điều kiện trong quyết định thẩm định và bước vận hành nội bộ. Cùng là “bắt buộc” trên giao diện nhưng hậu quả và quyền miễn khác nhau. Cấu hình nội bộ không được tự biến thành căn cứ miễn nghĩa vụ theo luật.

### 3.2 Không lấy quy tắc mới để chấm lại quá khứ một cách máy móc

Nếu quy tắc `GATE/v5` thay `v4` từ 01/03, hồ sơ phát hành trước đó phải được tái dựng theo căn cứ áp dụng lúc phát hành, có xét quy định chuyển tiếp. Không đánh dấu hàng loạt hợp đồng cũ sai chỉ vì thiếu trường chỉ mới xuất hiện ở v5.

Chiều ngược lại cũng nguy hiểm: một hồ sơ nộp ở v4 nhưng thay sản phẩm, kênh hoặc phương án sau mốc chuyển tiếp có thể phải theo v5. Tiêu chí chọn phiên bản phải có nguồn, không dùng tùy tiện ngày tạo hồ sơ hay ngày tải tệp.

### 3.3 Một chứng từ có thể phục vụ nhiều kiểm soát nhưng không thay mọi kiểm soát

Một phiếu xác nhận có thể chứa cả lựa chọn phương án và xác nhận đã nhận giải thích. Tuy nhiên, từng nghĩa vụ phải được ánh xạ rõ tới câu chữ, chủ thể và bộ tài liệu. Không suy rằng khách hàng đồng ý số phí là đã xác nhận mọi loại trừ; không suy rằng OTP giao dịch bất kỳ là phản hồi cho bộ điều kiện đang xét.

## 4. Đúng chủ thể trước khi kết luận có xác nhận

Phải lưu vai trò theo từng hợp đồng hoặc hồ sơ, không chỉ theo hồ sơ khách hàng dùng chung.

| Chủ thể | Cần kiểm tra | Không được tự suy |
|---|---|---|
| Bên mua bảo hiểm | Danh tính, tư cách giao kết, quyền phản hồi và nội dung đã được cung cấp | Người đóng tiền thay có quyền chấp thuận phương án |
| Người được bảo hiểm | Đúng người được bảo vệ; hành vi nào cần xác nhận riêng theo căn cứ áp dụng | Phản hồi của bên mua thay mọi hành vi của người được bảo hiểm |
| Người thụ hưởng | Đúng chỉ định và phạm vi quyền lợi liên quan | Có tên trong chỉ định là có quyền sửa hợp đồng hoặc thay bên mua xác nhận |
| Người đại diện | Căn cứ, phạm vi, thời hạn đại diện tại lúc hành động | Quan hệ gia đình hoặc số điện thoại chung là đủ quyền |
| Đại lý hoặc người nộp hồ sơ | Quyền chuyển chứng từ, thông tin đã nhận và nguồn | Nút nộp hồ sơ là lời xác nhận thay khách hàng |
| Người kiểm tra, phê duyệt | Quyền với sản phẩm, giao dịch, điều kiện và thời điểm | Có quyền xem là có quyền miễn hoặc duyệt |

Cần kiểm thử cả trường hợp hai người cùng tên; một số liên hệ dùng cho nhiều quan hệ; người đã đổi giấy tờ; bên mua là tổ chức; đại diện hết hạn giữa kiểm tra và chốt. Không gộp kết quả đối chiếu danh tính với kết luận về tư cách pháp lý.

Khi có tranh luận về quyền đại diện, hệ thống nên ghi vấn đề và chuyển đúng đầu mối. Không tự đưa ra kết luận rằng mọi bằng chứng liên quan người đó đều vô giá trị; phải tách đúng hành vi và phạm vi còn tranh luận.

## 5. Phân loại thiếu xác nhận trước khi sửa lỗi

| Nhóm | Dữ kiện điển hình | Hướng xử lý kiểm soát |
|---|---|---|
| Chưa có phản hồi | Không tìm thấy hành vi xác nhận trong tập nguồn đã kiểm tra | Ghi chưa chứng minh; yêu cầu làm rõ đúng phạm vi |
| Có hành vi, thiếu đồng bộ | Nguồn giao dịch có phản hồi, kho hồ sơ chưa nhận | Đối chiếu nguồn và luồng truyền, không yêu cầu ký lại ngay |
| Sai liên kết | Bằng chứng của APP-A được gắn vào APP-B | Cách ly liên kết sai, bảo toàn nguồn, đối chiếu danh tính và ý định |
| Sai phiên bản | Phản hồi v1 nhưng phát hành v2 có thay đổi cần xác nhận | Đánh giá thiếu căn cứ cho v2, không đổi nhãn tệp thành v2 |
| Sai phạm vi | Chấp thuận quyền lợi A bị dùng cho cả gói A+B | Kiểm tra phần được xác nhận và phần còn thiếu riêng |
| Sai chủ thể hoặc chưa rõ quyền | Tệp do người thụ hưởng gửi, chưa có căn cứ đại diện | Không tính đạt; chuyển làm rõ tư cách |
| Sai thời điểm | Xác nhận thực hiện sau khi đã phát hành | Ghi đúng thời gian; không dùng như thể đã tồn tại trước phát hành |
| Chưa nghiệm thu bằng chứng | Đã nhận ảnh nhưng chưa kiểm tra nội dung/chữ ký/phiên bản | Phân biệt nhận tệp với kết luận đạt |
| Có ngoại lệ chưa hợp lệ | Người không có quyền bấm miễn | Chưa đạt cổng ngoại lệ; không coi là miễn được phê duyệt |
| Tranh chấp | Khách hàng phủ nhận hoặc nguồn có bản sửa | Bảo toàn các phiên bản, đánh dấu đang xem xét, không gán gian dối |

“Không có trong kho hiện tại” chỉ là kết quả tìm kiếm có phạm vi. Biên bản cần ghi đã kiểm tra nguồn nào, tới thời điểm nào và còn nguồn nào chưa truy cập được. Nếu nguồn đang gián đoạn, không được đổi bất định thành kết luận khách hàng không làm.

## 6. Tái dựng dòng thời gian và bộ bằng chứng

### 6.1 Các thời điểm tối thiểu

- Thời điểm bộ phương án được công bố để khách hàng xem.
- Thời điểm giải thích hoặc cung cấp nội dung có yêu cầu xác nhận.
- Thời điểm khách hàng thực hiện phản hồi tại nguồn.
- Thời điểm nguồn tiếp nhận và thời điểm hệ thống xử lý phản hồi.
- Thời điểm bằng chứng được kiểm tra, ai kiểm tra và kết luận nào.
- Thời điểm gửi lệnh và ghi kết quả phát hành ở nguồn.
- Thời điểm người dùng phát hiện lỗi, mở sự cố và giao trách nhiệm.
- Thời điểm phát sinh bằng chứng bổ sung hoặc kết luận xử lý mới.

Không dùng ngày tải tệp làm ngày ký. Không dùng giờ xử lý hàng đợi thay giờ nguồn đã tiếp nhận, nếu quy tắc áp dụng yêu cầu một mốc khác. Nếu thứ tự hai hành động chưa xác định được do độ chính xác đồng hồ, cần giữ bất định và chuyển kiểm tra, không tự xếp thứ tự có lợi cho kết quả muốn đạt.

### 6.2 Bộ bằng chứng cần liên kết

Một bộ tái dựng nên có: yêu cầu tham gia; phương án và bảng phí; quyết định thẩm định; nội dung giải thích; danh mục tài liệu được gửi; phản hồi gốc; dữ liệu xác thực; căn cứ đại diện; kết luận kiểm tra điều kiện; sổ tiền/phân bổ; lệnh phát hành; kết quả nguồn; bản hợp đồng được tạo; dấu vết gửi/giao; hồ sơ sự cố và các kết luận tiếp theo.

Có thể dùng mã phiên bản và dấu kiểm tra nội dung để phân biệt tài liệu, nhưng chúng không thay thế việc chứng minh người nhận, quyền và nội dung hành vi. Tệp không đổi cũng chưa chứng minh đã được khách hàng xem hoặc xác nhận.

### 6.3 Bổ sung đúng cách

Tách hai tình huống:

1. **Tìm lại bằng chứng đã tồn tại:** giữ ngày hành vi gốc, ngày tiếp nhận bổ sung hiện tại và căn cứ kiểm chứng nguồn. Nếu được xác minh, kết luận lịch sử có thể được cập nhật bằng một lần đánh giá mới, không sửa mất đánh giá cũ.
2. **Hành vi mới được thực hiện:** ghi ngày thực hiện thật. Hành vi này có thể phục vụ phương án xử lý tiếp theo, nhưng không chứng minh điều kiện đã đạt trước phát hành.

Không hướng dẫn người dùng sửa ngày, ký lại vào biểu mẫu cũ rồi đặt ngày quá khứ, hoặc đổi mã phương án trên bằng chứng mà khách hàng đã ký.

## 7. Thiết kế bộ ca nghiệm thu quanh điểm chốt

### 7.1 Ca âm quan trọng hơn một đường đi thuận

Một đường đi đủ hồ sơ chỉ chứng minh hệ thống có thể phát hành. Bộ ca phải chứng minh cổng chặn làm việc khi thiếu từng loại căn cứ.

| Nhóm ca | Biến thể cần kiểm tra | Kết quả quan sát |
|---|---|---|
| Thiếu thực chất | Không có phản hồi cho phương án hiện tại | Không ghi phát hành mới từ cổng này; lý do rõ phạm vi |
| Nhận nhưng chưa duyệt | Đã tải tệp, chưa kết luận kiểm tra | Không nâng thành đạt chỉ từ sự có mặt của tệp |
| Sai người | Bằng chứng đúng nội dung nhưng không đúng tư cách | Không tính đạt điều kiện của chủ thể khác |
| Sai phiên bản | v2 thay điều kiện nhưng dùng phản hồi v1 | Không kế thừa trái quy tắc |
| Đến muộn | Xác nhận sau phát hành hoặc sau hạn áp dụng | Giữ mốc thật, chuyển nhánh xử lý phù hợp |
| Ngoại lệ | Có/không có quyền miễn, đúng/sai phạm vi | Chỉ chấp nhận ngoại lệ được phép và có căn cứ |
| Trùng | Gửi lại cùng phản hồi, cùng ý định phát hành | Một kết quả nghiệp vụ, nhiều lần tiếp nhận có thể cùng tồn tại |
| Đồng thời | Nền đổi sau kiểm tra trước khi nguồn ghi | Không sử dụng kết quả kiểm tra nền cũ để phát hành nền mới |
| Mất phản hồi | Nguồn đã tạo nhưng đầu gọi chưa biết | Đối soát cùng ý định; không tự tạo hợp đồng thứ hai |
| Sau phát hành | Lỗi được phát hiện sau khi khách đã có tài liệu | Có đường sự cố, không âm thầm xóa/sửa hợp đồng |

### 7.2 Không chỉ kiểm tra thông báo lỗi

Với một ca bị chặn, phải xem nguồn đã cấp số, ghi hợp đồng, trừ tiền, tạo khoản phải thu, gửi tài liệu hay ghi năng lực chưa. Thông báo “không đủ điều kiện” nhưng bên dưới vẫn tạo hợp đồng là ca không đạt.

Ngược lại, khi mất phản hồi, không được khẳng định không phát hành chỉ vì màn hình báo lỗi. Phải phân biệt lỗi đã xác nhận trước ghi với kết quả chưa rõ. Tiêu chí nghiệp vụ không bắt buộc một công nghệ khóa cụ thể, nhưng phải chứng minh cùng ý định không gây nhiều kết quả trái phép.

### 7.3 Dữ liệu mẫu phải đủ để lặp lại

Mỗi ca cần nêu mã dữ liệu, bộ phiên bản, vai trò, thời gian giả lập, trạng thái nguồn, quyền thao tác, bước hành động, kết quả mong đợi và bằng chứng thực tế. Ca thử sửa phiên bản hoặc thử hết hạn phải độc lập với ca trước, không dựa vào thứ tự chạy ngẫu nhiên.

## 8. Luồng xử lý khi đã có kết quả phát hành

```mermaid
flowchart TD
    A["Phát hiện thiếu căn cứ xác nhận"] --> B["Khóa ảnh chụp và ghi sự cố"]
    B --> C["Đối soát kết quả phát hành tại nguồn"]
    C --> D{"Đã biết kết quả cuối?"}
    D -->|"Chưa"| E["Tra cứu cùng ý định và đối soát"]
    E --> C
    D -->|"Có"| F["Phân loại thiếu hành vi hay bằng chứng"]
    F --> G["Xác định đúng chủ thể phiên bản và thời gian"]
    G --> H["Chuyển đánh giá nghiệp vụ và pháp lý"]
    H --> I["Tách lỗi nghiệm thu khỏi nghĩa vụ hợp đồng"]
    I --> J["Thực hiện xử lý theo phạm vi được duyệt"]
    J --> K["Kiểm thử lại cổng chặn và các nhánh ngoại lệ"]
    K --> L["Bàn giao việc còn mở kèm biên nhận"]
    L --> M["Đóng từng đầu việc theo bằng chứng"]
```

Đây là luồng kiểm soát minh họa, không phải sơ đồ tự động chấm dứt bảo hiểm. Việc khóa ảnh chụp là giữ bộ căn cứ phục vụ điều tra, không phải cấm khách hàng tiếp cận hợp đồng hay mặc định dừng mọi giao dịch hợp pháp.

Trước khi tiếp tục hành động có thể làm tăng hậu quả, phải xác định điều gì được tạm dừng trong phạm vi vận hành: tạo lại tài liệu, gửi một thông báo sai, chạy tiếp tác vụ chưa hoàn tất hoặc tái sử dụng kết quả kiểm tra lỗi. Mỗi giới hạn cần có người quyết định, phạm vi và điều kiện dỡ bỏ. Không biến biện pháp nội bộ thành một kết luận đình chỉ bảo vệ của khách hàng.

## 9. Ví dụ hoàn chỉnh: đã phát hành v2 nhưng chỉ có phản hồi cho v1

### 9.1 Dữ kiện độc lập của ca APP-1110

Ca sau chạy trong môi trường nghiệm thu với dữ liệu giả lập. Những kết quả nguồn được nêu là dữ kiện của lần chạy; không phải hợp đồng thật hoặc kết luận pháp lý ngoài đời.

| Vai trò hoặc tài liệu | Dữ kiện |
|---|---|
| Bên mua | Lan, mã P-L, có quyền phản hồi phương án trong ca |
| Người được bảo hiểm | Minh, mã P-M, không phải người nộp phí thay |
| Người thụ hưởng | Vy, mã P-V, được chỉ định cho quyền lợi tử vong B1; không có quyền thay Lan chấp thuận |
| Người nộp hộ | An, mã P-A, chỉ được nộp tiền theo dữ kiện ca |
| Hồ sơ | APP-1110, sản phẩm giả lập HX, kênh tư vấn điện tử K1 |
| Phương án v1 | B1 số tiền 1 tỷ; B2 hạn mức năm 200 triệu; tổng phí năm 12 triệu |
| Phương án v2 | B1 giữ 1 tỷ; B2 còn 120 triệu/năm và thêm loại trừ riêng X2 cho rủi ro minh họa R; tổng phí năm 13 triệu |
| Cơ sở phí v2 | B1 8 triệu; B2 cơ bản 4 triệu và tăng 25% trên 4 triệu, tức thêm 1 triệu; tổng 8 + 4 + 1 = 13 triệu |
| Quy tắc áp dụng | GATE-HX/K1/v4: v2 thay phạm vi B2 nên cần phản hồi rõ của Lan gắn đúng gói v2; không kế thừa phản hồi v1 |
| Điều kiện giải thích | EXP-X2 phải có bằng chứng Lan đã được giải thích và hiểu nội dung X2 theo bộ yêu cầu của ca; không dùng riêng phản hồi số phí để thay |
| Bản dựng ban đầu | BUILD-42, lỗi đang được kiểm tra là chỉ tìm thấy một phản hồi bất kỳ cùng APP |
| Phạm vi quyền | OPS-10 được kiểm tra và chuyển; UW-10 duyệt điều kiện rủi ro; QA-10 kết luận nghiệm thu; LEGAL-10/CLM-10 xử lý phần pháp lý/quyền lợi theo chức năng giả lập |

Không có kết luận y khoa về rủi ro R. X2 chỉ là nội dung đã được người có thẩm quyền đưa vào phương án giả lập để kiểm tra luồng xác nhận; người học không tự chọn bệnh hoặc tự suy ra phạm vi loại trừ.

### 9.2 Sổ điều kiện trước lần phát hành lỗi

| Mã | Điều kiện cần kiểm tra cho v2 | Dữ kiện nguồn lúc 09:07 ngày 10/02/2027 | Kết luận đúng |
|---|---|---|---|
| C01 | Danh tính/tư cách P-L và P-M phù hợp bộ hồ sơ | ID-CHECK/4 đã được kiểm tra đúng phạm vi | Đạt theo dữ kiện |
| C02 | D2 còn được dùng cho PLAN/v2 | DEC-D2/2 và AUTH/3 hợp lệ tại mốc này | Đạt theo dữ kiện |
| C03 | Lan phản hồi rõ cho PACK/v2 | Chỉ có ACC-L/v1 liên kết PACK/v1; VIEW-L/v2 chỉ ghi mở tài liệu | Chưa chứng minh đạt |
| C04 | Bằng chứng giải thích X2 đúng bộ v2 | EXP-X2/v2 có tác vụ đã tạo, chưa có bằng chứng hoàn tất cho Lan | Chưa chứng minh đạt |
| C05 | Đủ tiền hợp lệ cho phương án v2 | PAY-A/1 được công nhận 13 triệu, ALLOC/2 gắn APP-1110/v2 | Đạt về phí; không thay C03/C04 |
| C06 | Gói tài liệu phù hợp phương án và quyết định | MAN/2, DOC/2 khớp v2 theo kết quả CHECK-DOC/2 | Đạt về nội dung tài liệu; không thay việc xác nhận |

BUILD-42 đã coi C03 đạt vì thấy ACC-L/v1 và coi C04 đạt vì có tác vụ EXP-X2/v2. Hai suy luận này trái quy tắc của ca. Đây là lỗi nghiệp vụ có thể kiểm chứng mà không cần tự đưa ra phán quyết về hiệu lực hợp đồng.

### 9.3 Dòng thời gian được đối soát

| Mốc | Sự kiện và bằng chứng | Cách đọc đúng |
|---|---|---|
| 09/02, 15:00 | Lan phản hồi đồng ý PACK/v1, nguồn lưu ACC-L/v1 | Chỉ chứng minh phản hồi v1 |
| 10/02, 08:30 | UW-10 công bố D2 và PLAN/v2; MAN/2 khóa bộ tài liệu | Có phương án mới, chưa có phản hồi mới |
| 08:55 | VIEW-L/v2 ghi Lan mở tài liệu | Không phải phản hồi hoặc bằng chứng hoàn tất giải thích |
| 09:00 | PAY-A/1 được công nhận, phân bổ 13 triệu cho v2 | An nộp hộ; không có quyền phản hồi thay Lan |
| 09:07 | BUILD-42 chạy cổng và gán mọi điều kiện đạt | Kết quả kiểm tra sai C03/C04 |
| 09:08 | Nguồn ghi ISSUE-1110/1, tạo POL-1110 theo PACK/v2; tra cứu SRC-09:12 xác nhận | Đã tạo tại nguồn, không còn là dự thảo chưa ghi |
| 09:30 | QA-10 phát hiện sai liên kết, mở INC-1110/1 và giữ bộ căn cứ SNAP-FAIL/1 | Ca nghiệm thu ban đầu không đạt |
| 09:40 | Nguồn giao tài liệu mới chỉ có SENT/1, chưa có bằng chứng khách nhận | Trạng thái giao còn mở, không bịa biên nhận |
| 10:05 | Phát sinh phản hồi mới ACC-L/v2-LATE; nội dung và thời điểm được ghi thật | Không chứng minh C03 đã đạt ở 09:08 |
| 10:20 | LEGAL-10 nhận hồ sơ xử lý lịch sử qua RCPT-LEGAL/1 | Đã nhận trách nhiệm, chưa có kết luận về nghĩa vụ |
| 11:00 | Nhóm phát triển cung cấp BUILD-43, chạy lại bộ dữ liệu cách ly T2 | Nghiệm thu bản sửa tách khỏi ca lỗi T1 |
| 11:20 | QA-10 ghi RESULT-FIX/1 cho phạm vi ca đã chạy; OPS-11 nhận theo RCPT-OPS/1 | Có kết quả kiểm thử/bàn giao; việc lịch sử vẫn còn mở |

Trong dữ liệu T1 còn có `CLM-1110/01`, tiếp nhận lúc 10:10, khai sự kiện xảy ra lúc 09:20. Ca này **chưa có kết luận chi trả**. CLM-10 phải nhận thông tin sự cố và các phiên bản, không được từ chối chỉ vì cờ C03/C04 hoặc dùng ACC-L/v2-LATE như bằng chứng có từ 09:08.

### 9.4 Ba quyết định thiết kế và lý do

1. **Không kế thừa theo riêng mã APP.** C03 liên kết chủ thể, ý định phản hồi và bộ nội dung; C04 liên kết nội dung giải thích, chủ thể và bằng chứng. Như vậy, cùng APP nhưng khác MAN/PLAN không tự được coi là cùng xác nhận.
2. **Tách phát hiện lỗi khỏi xử lý nghĩa vụ.** QA có thể kết luận BUILD-42 không đạt từ dữ kiện kỹ thuật/nghiệp vụ. Chỉ bộ phận được giao mới kết luận phương án khắc phục hợp đồng và quyền lợi. Biện pháp chặn tác vụ lỗi không tự hủy POL-1110.
3. **Bản sửa phải kiểm tra lại ở lúc nguồn ghi.** Một kết quả đạt từ lúc 08:00 không đủ cho lúc 08:10 nếu gói, quyền hoặc bằng chứng đã đổi. Trường hợp chưa rõ nguồn đã ghi cần đối soát cùng ý định, không gửi một lệnh mới có thể tạo thêm hợp đồng.

### 9.5 Kết quả nghiệm thu và bản bàn giao đã điền

BUILD-43 được thử trên bộ T2 cách ly, tái tạo các điều kiện v1/v2 nhưng không tạo bảo vệ thật và không dùng lại ý định ISSUE-1110/1. Các kết quả dưới đây là **dữ kiện giả lập đã quan sát trong ca**, không phải việc người học được phép tự giả định trong hồ sơ thật.

| Mã kiểm thử bản sửa | Đầu vào độc lập | Kết quả quan sát |
|---|---|---|
| T2-01 | Chỉ ACC/v1 và VIEW/v2 | Bị chặn; nguồn không tạo hợp đồng, không phát sinh phân bổ tiền mới |
| T2-02 | ACC/v2 đúng nhưng thiếu EXP-X2 hoàn tất | Bị chặn C04; giữ nguyên bằng chứng đã có |
| T2-03 | An phản hồi thay Lan, không có quyền đại diện | Bị chặn C03, không dùng việc đã đóng tiền làm căn cứ |
| T2-04 | Đúng bộ bằng chứng và quyền còn hợp lệ, đủ điều kiện còn lại | Nguồn ghi một kết quả cho ý định T2-I04; nội dung khớp bộ đã xác nhận |
| T2-05 | T2-I04 bị gửi lại vì mất phản hồi | Tra cứu/trả đúng kết quả đã có; không tạo hợp đồng thứ hai |
| T2-06 | PACK đổi sang v3 sau kiểm tra trước ghi | Không ghi từ kết quả kiểm tra v2; chuyển đánh giá lại |
| T2-07 | Quyền chuyển bị thu hồi trước ghi | Chặn hành động tương ứng; không tự hủy quyết định thẩm định đã tồn tại |
| T2-08 | Chỉ có ACC/v2-LATE cho ca lịch sử T1 | Không sửa mốc hay đổi kết quả kiểm tra 09:08 thành đạt |

| Thành phần HANDOFF-1110/01 | Kết quả cụ thể được ghi |
|---|---|
| Người lập và người nhận | QA-10 lập; OPS-11 nhận vận hành; LEGAL-10 nhận phần lịch sử theo RCPT-LEGAL/1 |
| Phạm vi dữ liệu | T1 APP-1110/POL-1110; T2 là bộ thử cách ly, tám ca nêu trên |
| Bộ căn cứ T1 | SNAP-FAIL/1 gồm PLAN/v1–v2, DEC-D2/2, MAN/2, ACC-L/v1, VIEW-L/v2, EXP-X2/v2 chưa hoàn tất, PAY-A/1, ALLOC/2, ISSUE-1110/1, SRC-09:12 và SENT/1 |
| Bằng chứng đến sau | ACC-L/v2-LATE lúc 10:05, lưu riêng; không đưa vào ảnh chụp trước phát hành |
| Kết luận bản ban đầu | BUILD-42 không đạt: dùng phản hồi sai phiên bản và nhầm tạo tác vụ với hoàn tất giải thích |
| Kết luận bản sửa | BUILD-43 đạt tám ca T2 đã nêu theo RESULT-FIX/1; không suy rộng sang sản phẩm/kênh chưa thử |
| Điểm kiểm tra khi chốt | QA-SNAP/3 liên kết BUILD-43, GATE-HX/K1/v4, phiên bản dữ liệu và kết quả nguồn của từng ca T2-01–T2-08 cùng RESULT-FIX/1; giữ SNAP-FAIL/1 và ACC-L/v2-LATE riêng cho lịch sử T1. Tại lúc ghi, các bản kết quả này chưa bị sửa hoặc thay thế; QA-10 còn quyền nghiệm thu đúng phạm vi và OPS-11 còn quyền tiếp nhận. Không chỉ đối chiếu tên BUILD hay số lượng tám ca |
| Kết quả lưu và tiếp nhận | Bản ghi HANDOFF-1110/01 lưu thành công; OPS-11 xác nhận bằng RCPT-OPS/1 lúc 11:20 cho đúng nội dung |
| Việc còn mở | LEGAL-10 đánh giá nghĩa vụ từ ca T1; CLM-10 xử lý CLM-1110/01; vận hành đối chiếu SENT/1 và việc khách nhận; chưa có kết quả cuối cho ba việc này |
| Giới hạn kết luận | Không xác nhận POL-1110 vô hiệu, không xác nhận quyền lợi được/không được trả, không coi ACC mới chữa được điều kiện lịch sử |
| Phạm vi đóng | Đóng đầu việc kiểm thử tám ca của bản sửa; không đóng toàn bộ INC-1110 chỉ từ kết quả này |

Nếu trước lúc ghi HANDOFF-1110/01 có thay đổi BUILD, bộ kết quả, quyền hoặc kết luận của LEGAL-10, phải đánh giá tác động và ghi đúng lần bàn giao mới; không âm thầm thay nội dung dưới một mã đã có biên nhận. Nếu gửi mất phản hồi, đối soát bản ghi/biên nhận trước khi thử lại, không tự tạo bằng chứng người nhận đã tiếp nhận.

### 9.6 Các nhánh ngoại lệ phải giữ nghĩa

- **Tìm lại ACC/v2 có từ 09:02:** cần kiểm chứng nguồn, nội dung, người phản hồi và mốc thực hiện. Nếu đạt, tạo đánh giá mới về lịch sử C03; C04 vẫn kiểm tra riêng. Không đổi ngày nhận bổ sung thành ngày hành vi.
- **Chỉ tìm được một ảnh không rõ phiên bản:** giữ trạng thái chưa chứng minh, không gán v2 từ tên tệp hoặc tổng phí 13 triệu.
- **Lan không đồng ý v2 sau phát hành:** ghi phản hồi thật và chuyển phương án xử lý, không gọi là hành vi rút yêu cầu trước phát hành.
- **Nguồn báo đang xử lý chứ chưa xác nhận tạo:** đánh dấu chưa rõ kết quả, đối soát ISSUE-1110/1; không phát hành lại dưới mã mới.
- **X2 không còn trong bản hợp đồng đã tạo:** lỗi nội dung khác với thiếu xác nhận; mở đúng phạm vi và không tự ghép điều khoản vào tài liệu lịch sử.
- **Một quyền lợi khác của POL-1110 đã đủ căn cứ:** đánh giá phạm vi ảnh hưởng riêng; không mặc định mọi quyền lợi và mọi người đều cùng kết luận.
- **Một khoản tiền đã được dùng cho hồ sơ khác:** phí không còn đủ theo ảnh chụp mới; không giữ cờ đạt C05 từ lúc trước để chuyển tiếp.
- **Kết luận pháp lý được sửa sau khi đã giao:** ghi phiên bản, phạm vi và người nhận phải cập nhật; không để các nhóm tiếp tục sử dụng kết luận cũ mà không biết có bản mới.
- **Biến thể độc lập: nguồn sửa kết quả một ca T2 trước bàn giao:** nếu bằng chứng mới xác nhận có phân bổ tiền trùng dù chỉ có một hợp đồng, không giữ kết luận toàn bộ bộ ca đạt chỉ vì BUILD-43 không đổi. Giữ kết quả cũ và bản sửa, xác định ca/tiêu chí bị ảnh hưởng, mở lỗi và kiểm thử lại phù hợp; các ca khác không tự biến thành đã chạy lại hoặc đều thất bại.

## 10. Tiêu chí nghiệm thu mẫu có thể quan sát

Các tiêu chí sau thuộc thiết kế giả lập của bài. Khi đưa vào dự án thật, thay bằng sản phẩm, chủ thể, mốc và căn cứ đã được phê duyệt.

| Mã | Given — dữ kiện | When — hành động | Then — kết quả kiểm chứng |
|---|---|---|---|
| AC01 | PACK/v2 cần phản hồi mới; chỉ có ACC/v1 | Chốt phát hành v2 | Chặn C03, chỉ rõ bộ còn thiếu; nguồn không tạo kết quả mới |
| AC02 | Có VIEW/v2 nhưng chưa có phản hồi | Đánh giá xác nhận | Không dùng hành vi mở tài liệu thay việc chấp thuận |
| AC03 | Có tệp đúng phiên bản nhưng chưa kiểm tra | Chạy cổng phát hành | Giữ trạng thái đã nhận/chờ đánh giá; không tự đổi thành đạt |
| AC04 | Người nộp hộ không có quyền phản hồi | Người đó nộp đủ phí và bấm đồng ý | Không coi là phản hồi của bên mua; lưu riêng tiền và hành vi |
| AC05 | Quyền miễn không bao gồm C04 | Người vận hành chọn bỏ qua C04 | Không chuyển điều kiện thành được miễn; ghi lý do và người thao tác |
| AC06 | Cổng đạt lúc kiểm tra nhưng nền chuyển v3 trước ghi | Nguồn định ghi từ kết quả v2 | Không dùng kết quả cũ cho v3; yêu cầu đánh giá lại phần ảnh hưởng |
| AC07 | Nguồn đã ghi cùng ý định, phản hồi mạng bị mất | Người dùng thử lại | Trả/đối soát kết quả cũ, không tạo hợp đồng và phân bổ tiền lặp |
| AC08 | Hợp đồng đã tạo từ ca lỗi | Phát hiện thiếu C03/C04 | Mở sự cố, giữ bằng chứng và kết quả nguồn; không tự hủy hoặc sửa lịch sử |
| AC09 | ACC mới thực hiện sau phát hành | Tải bổ sung | Lưu ngày hành vi thật; không đánh dấu điều kiện lịch sử đã đạt từ trước |
| AC10 | Có bằng chứng cũ được tìm lại từ nguồn đáng tin nhưng chưa kiểm tra | Nạp vào sự cố | Liên kết bổ sung và đánh giá mới; không tự xóa kết luận/ảnh chụp cũ |
| AC11 | Quyền chuyển bị thu hồi sau kiểm tra | Chốt hành động chuyển | Chặn hành động trái quyền hiện tại, giữ lịch sử quyết định và chuyển xử lý |
| AC12 | Bản sửa đạt tám ca T2 nhưng pháp lý T1 còn mở | Ghi nghiệm thu | Được ghi đạt phạm vi T2; INC-1110 và CLM-1110 không bị đóng thay |
| AC13 | Đã lưu HANDOFF, chưa rõ người nhận có nhận chưa | Mất phản hồi khi gửi | Đối soát cùng mã/nội dung; không bịa ACK hoặc tạo nhiệm vụ trùng |
| AC14 | Ngày sự kiện thuộc thời kỳ đang được xem xét | Nối sang quyền lợi | Gửi đúng bộ phiên bản và trạng thái còn tranh luận cho CLM; không tự từ chối bằng cờ lỗi nội bộ |
| AC15 | BUILD không đổi nhưng nguồn sửa kết quả ca thử lại, xác nhận có phân bổ tiền trùng | Chốt nghiệm thu bộ ca | Không dùng kết quả nguồn cũ để kết luận toàn bộ đạt; giữ bản sửa, chỉ rõ ca/ảnh hưởng cần xử lý và kiểm thử lại, không tự sửa nghĩa vụ T1 |

Một tiêu chí đủ tốt phải xác định được bằng chứng nguồn, không chỉ kỳ vọng một hộp thoại. Với ca chặn cần chứng minh không có ghi mới ngoài ý muốn. Với ca cho qua cần chứng minh đúng một kết quả, đúng nội dung, đúng chủ thể và bộ căn cứ còn phù hợp tại lúc ghi.

## 11. Nối sang yêu cầu quyền lợi và hạn mức dùng chung

### 11.1 Chọn phiên bản theo sự kiện, không theo ngày sửa hồ sơ

Khi có yêu cầu quyền lợi, cần tách ngày sự kiện, ngày khách nộp, ngày bổ sung và ngày có kết luận xử lý sự cố. Một bản sửa hoặc phản hồi mới không tự làm thay đổi bảo vệ tại ngày sự kiện trước đó.

Bộ phận quyền lợi cần nhận: mã hợp đồng/phần tham gia; người hoặc tài sản; quyền lợi; các phiên bản có thể liên quan; căn cứ về hiệu lực theo thời kỳ; vấn đề còn tranh luận; kết luận đã được duyệt và phạm vi của nó. Nếu chưa có kết luận, phải thể hiện đang cần quyết định, không tự chọn phiên bản có hạn mức thấp hơn hoặc cao hơn để có đáp án nhanh.

Kết luận thiếu xác nhận là một đầu vào cần xử lý, không phải một lý do từ chối quyền lợi được tự động tạo. Bài học không đặt ra thời hạn giải quyết mới hoặc cho phép trì hoãn nghĩa vụ do quy trình nội bộ.

### 11.2 Phân biệt hồ sơ mới, bổ sung và yêu cầu trùng

| Tình huống | Cách nối nghiệp vụ |
|---|---|
| Bổ sung hóa đơn cho cùng sự kiện và cùng quyền lợi | Nối vào hồ sơ hiện hữu, tính lại theo tổng hợp lệ; không tạo giữ hạn mức lần hai cho phần đã giữ |
| Gửi lại toàn bộ hồ sơ do mất phản hồi | Tra cứu cùng ý định và xác nhận kết quả, không coi là một sự kiện mới |
| Hai hồ sơ cho hai sự kiện độc lập cùng dùng hạn mức năm | Cùng tham chiếu sổ hạn mức và cập nhật theo thứ tự kết quả ghi được xác nhận |
| Sửa chứng từ thay bản cũ | Giữ quan hệ thay thế, loại phần bị thay khỏi phép tính hiện hành; không cộng cả hai |
| Khiếu nại quyết định quyền lợi | Lưu mạch xem xét lại riêng; không mặc định đó là một khoản chi hoặc một yêu cầu mới |

### 11.3 Ví dụ số độc lập sau khi đã có kết luận phạm vi

Giả sử bộ phận có thẩm quyền **đã kết luận trong ca độc lập H** rằng sự kiện thuộc phiên bản H/v1, hạn mức năm 120 triệu, khoản khấu trừ 5 triệu cho mỗi sự kiện. Không có loại trừ áp dụng cho các yêu cầu trong ví dụ; mọi chi phí nêu đều đã được chuyên môn chấp nhận trước khi xét hạn mức. Đây là dữ kiện bài tập, không suy ra từ ca APP-1110.

Sổ L7 có đã trả 70 triệu, đang giữ hợp lệ cho B là 20 triệu. Khả dụng để tạo giữ mới là `120 − 70 − 20 = 30` triệu. A có chi phí hợp lệ 40 triệu, sau khấu trừ còn 35 triệu, nên chỉ được giữ thêm 30 triệu nếu A là ý định duy nhất được ghi trước trên L7. Phần 5 triệu còn lại của A chưa được phân bổ vì giới hạn khả dụng; không gọi là đã thanh toán.

Nếu C đề nghị giữ 15 triệu sau khi A đã giữ 30 triệu, khả dụng hiện tại là 0; không được tiếp tục giữ 15 theo ảnh chụp L7 cũ. Nếu B chuyển từ giữ 20 sang đã trả 20, đã trả trở thành 90, giữ còn 30 của A; khả dụng vẫn 0, không được cộng trả lại 20 vào khả dụng. Khi A gửi lại bản sao chứng từ, không tạo một giữ 30 thứ hai.

Công thức minh họa này chỉ dùng khi định nghĩa sản phẩm xác nhận cách trừ số đã trả và giữ như trên. Hạn mức theo người, quyền lợi, năm, sự kiện hoặc nhóm khác nhau không được gộp tùy ý; khấu trừ cũng không mặc nhiên áp dụng cho mọi hồ sơ bổ sung.

## 12. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa |
|---|---|---|
| Chỉ kiểm tra có số hợp đồng | Bỏ qua điều kiện chưa được xác nhận | Đối chiếu riêng cổng điều kiện và kết quả nguồn |
| Có một phản hồi cùng APP là đủ | Dùng v1 cho phương án v2 | Gắn phản hồi đúng chủ thể, phạm vi và bộ nội dung |
| Có tệp là đã đạt | Tài liệu chưa kiểm tra lọt cổng | Lưu riêng tiếp nhận, kiểm chứng và kết luận |
| Mở tài liệu nghĩa là đồng ý | Tạo xác nhận không có thật | Tách hành vi xem và phản hồi rõ ràng |
| Tiền đủ thay mọi xác nhận | Người nộp hộ bị coi là người chấp thuận | Kiểm tra riêng nghĩa vụ phí và quyền phản hồi |
| Tạo tác vụ giải thích nghĩa là giải thích xong | Thiếu bằng chứng thực hiện vẫn phát hành | Định nghĩa đầu ra và người kết luận hoàn tất |
| Ký bù lùi ngày | Làm sai chuỗi bằng chứng lịch sử | Giữ ngày thật, phân loại tìm lại bằng chứng hoặc hành vi mới |
| Gán thiếu tệp là khách hàng chưa làm | Kết luận sai khi nguồn chưa đồng bộ | Ghi phạm vi đã tìm, nguồn còn thiếu và kết quả chưa rõ |
| Tự hủy hợp đồng vì UAT không đạt | Xâm phạm phạm vi quyết định chuyên môn | Chuyển xử lý nghĩa vụ, không dùng cờ kiểm thử làm kết luận pháp lý |
| Nghiệm thu bản sửa là đóng hết sự cố | Bỏ quên khách hàng hoặc yêu cầu quyền lợi cũ | Theo dõi từng việc, phạm vi và biên nhận riêng |
| Thử lại bằng ý định phát hành mới | Sinh hợp đồng, khoản thu hoặc năng lực lặp | Đối soát cùng ý định và kết quả nguồn |
| Không kiểm tra thay đổi ở lúc ghi | Quyền hoặc bộ nguồn lỗi thời vẫn được dùng | Có cổng kiểm tra nền và quyền tại hành động tương ứng |
| Sửa hoặc xóa ảnh chụp đã bàn giao | Người nhận dùng bằng chứng không còn đúng | Lập bản mới, ghi thay thế và thông báo theo trách nhiệm |
| Dùng phản hồi mới để tính quyền lợi cũ | Áp sai phiên bản, loại trừ hoặc hạn mức | Xác định phạm vi có hiệu lực tại ngày sự kiện theo căn cứ được duyệt |
| Hồ sơ bổ sung giữ thêm cả số cũ | Khóa hoặc trả vượt hạn mức | Nối đúng sự kiện, bản thay thế và sổ phân bổ |

## 13. Bài thực hành

Mỗi bài dưới đây có đủ dữ kiện riêng. Các mã, quy tắc, thời gian và kết luận đầu vào đều giả lập. Không lấy kết quả pháp lý của bài này để giải bài khác.

### Bài 1 — Có phản hồi nhưng sai phiên bản

**Đầu vào:** APP-A, bên mua L, người được bảo hiểm M, người thụ hưởng V. Quy tắc G1/v2 yêu cầu L phản hồi rõ cho bộ phương án hiện tại trước khi nguồn ghi phát hành. PACK-A/v1 và v2 khác nhau về giới hạn B2. Chỉ có ACC-L/v1 và VIEW-L/v2. V nộp phí 9 triệu, được công nhận đủ cho v2; V không có quyền đại diện L. Nguồn chưa có hợp đồng hoặc lệnh đang chạy.

**Đầu ra:** kết luận từng phần xác nhận/phí; nêu điều kiện đang thiếu và viết một GWT. Không tự kết luận khách hàng chưa từng có hành vi khác ngoài tập bằng chứng nêu.

<details>
<summary>Gợi ý đối chiếu bài 1</summary>

Phí đạt theo dữ kiện, nhưng phản hồi cho v2 chưa được chứng minh. ACC-L/v1 không được kế thừa do thay giới hạn; VIEW-L/v2 không phải đồng ý; V nộp tiền không có quyền thay L. Chặn ghi phát hành ở cổng G1/v2, giữ bằng chứng đã có và yêu cầu làm rõ/xác nhận đúng bộ hiện tại theo quy trình.

GWT: Given G1/v2 áp dụng, chỉ có ACC-L/v1 và VIEW-L/v2 trong bộ nguồn đã kiểm tra; When chốt phát hành PACK-A/v2; Then không ghi hợp đồng mới, thông báo chưa chứng minh phản hồi của L cho v2, giữ trạng thái đủ phí độc lập. Không được nói không tồn tại phản hồi nào ở mọi nguồn nếu chưa kiểm tra.

</details>

### Bài 2 — Tìm lại bằng chứng khác ký mới

**Đầu vào:** POL-B được nguồn xác nhận tạo lúc 09:10 ngày 04/04. Quy tắc B/v3 yêu cầu bằng chứng đúng bộ trước ghi. Trước 09:10 kho hồ sơ không có bằng chứng cần thiết. Lúc 11:00 nhận hai tài liệu: E1 là bản xuất có dấu thời gian nguồn cho hành vi lúc 09:00, đã xác minh đúng chủ thể và PACK-B/v2; E2 là hành vi mới lúc 10:30, cùng chủ thể và cùng bộ. E1 còn thiếu kết luận của người có quyền đánh giá điều kiện; không có kết luận pháp lý về POL-B.

**Đầu ra:** bảng ba mốc thời gian cho E1/E2; cách cập nhật hồ sơ; điều gì có thể và chưa thể kết luận. Không sửa dữ kiện để cả hai trở thành bằng chứng trước 09:10.

<details>
<summary>Gợi ý đối chiếu bài 2</summary>

| Tài liệu | Hành vi tại nguồn | Nhận bổ sung | Kết luận kiểm tra |
|---|---|---|---|
| E1 | 09:00, trước phát hành | 11:00 | Đúng chủ thể/bộ đã được xác minh; còn chờ người có quyền kết luận điều kiện |
| E2 | 10:30, sau phát hành | 11:00 | Hành vi mới sau ghi; không chứng minh hoàn tất trước 09:10 |

Giữ kết quả ban đầu là không tìm thấy trong kho tại mốc kiểm tra. Tạo lần đánh giá bổ sung liên kết E1, phạm vi nguồn và người kết luận; chỉ khi được đánh giá đủ mới cập nhật kết luận lịch sử điều kiện bằng bản ghi mới. E2 lưu đúng ngày thật và chỉ dùng cho phương án xử lý được phép. Không tự coi POL-B vô hiệu, không tự coi E1 đã được nghiệm thu nội bộ chỉ vì nguồn đã xác minh, không dùng E2 để lùi ngày.

</details>

### Bài 3 — Đã tạo tại nguồn nhưng mất phản hồi

**Đầu vào:** APP-C, ý định IC-7, gói PACK-C/v4. Nguồn tra cứu đã xác nhận POL-C7 được tạo cho IC-7; nội dung đúng PACK-C/v4. Máy gọi trước đó bị hết thời gian chờ. Kiểm tra sau phát hành cho thấy điều kiện CC cần bên mua Q xác nhận PACK-C/v4, nhưng chỉ có phản hồi v3. Quy tắc CC không cho kế thừa. Chưa có phương án xử lý hợp đồng được duyệt; nhân viên đề nghị gửi IC-8 để “làm lại cho sạch”.

**Đầu ra:** hành động tiếp theo, điều không được làm và ít nhất ba trường cần có trong bàn giao. Tách vấn đề phát hành trùng khỏi thiếu xác nhận.

<details>
<summary>Gợi ý đối chiếu bài 3</summary>

IC-7 đã có kết quả, nên không gửi IC-8 để che hoặc thay thế lịch sử. Nối kết quả nguồn POL-C7 vào luồng đang chờ, giữ dấu vết hết thời gian chờ, mở sự cố thiếu căn cứ CC. Ca cổng ban đầu không đạt; xử lý nghĩa vụ còn cần đầu mối được giao. Không tự xóa hợp đồng, gắn phản hồi v3 thành v4 hoặc tạo hợp đồng thứ hai.

Bàn giao tối thiểu: APP/ý định/hợp đồng; PACK-C/v4 và bằng chứng phản hồi v3; quy tắc CC không kế thừa; kết quả tra cứu nguồn; mốc ghi và mốc phát hiện; phạm vi quyền lợi/chủ thể; người nhận và việc còn mở. Chưa có dữ kiện để nói đã gửi khách hoặc khách đã nhận, nên không ghi thêm các trạng thái này.

</details>

### Bài 4 — Bản bổ sung, hồ sơ trùng và một hạn mức

**Đầu vào:** Trong ca D, kết luận chuyên môn đã xác nhận phiên bản D/v1 áp dụng và chi phí đều thuộc phạm vi. Hạn mức năm 120 triệu, khấu trừ 5 triệu/sự kiện. Sổ L7 đã trả 70, giữ cho B 20. Yêu cầu A thuộc sự kiện độc lập, chi phí hợp lệ 40; không có giữ trước của A. A được ghi giữ trước C. Sau đó C có số tiền sau khấu trừ là 15. A gửi lại đúng bộ chứng từ cũ vì mất phản hồi. Cuối cùng B chuyển giữ 20 thành đã trả 20; không có khoản giữ nào khác.

**Đầu ra:** tính sau khấu trừ A, khả dụng đầu, giữ mới A, trạng thái C, số giữ do gửi lại và khả dụng sau khi B được trả. Phân biệt giữ với trả.

<details>
<summary>Gợi ý đối chiếu bài 4</summary>

A sau khấu trừ: 40 − 5 = 35. Khả dụng đầu: 120 − 70 − 20 = 30. A giữ thêm 30, còn 5 chưa phân bổ vì hạn mức khả dụng; chưa có dữ kiện A đã được thanh toán. Khi C tới sau lần ghi của A, khả dụng là 0 nên không giữ thêm 15. Gửi lại chứng từ A không tạo thêm giữ mới.

B được trả: đã trả tăng từ 70 lên 90; giữ của B giảm từ 20 xuống 0; giữ của A vẫn 30. Tổng sử dụng là 90 + 30 = 120, khả dụng 0. Không “giải phóng” 20 thêm lần nữa. Đây là lời giải theo cấu hình sổ đã cho, không phải công thức phổ quát cho mọi sản phẩm.

</details>

### Bài 5 — Thiết kế nghiệm thu và bàn giao có việc còn mở

**Đầu vào cơ sở:** APP-E/POL-E, bên mua U, người được bảo hiểm I, người thụ hưởng W cho quyền lợi tử vong. Quy tắc G-E/v2 cần U phản hồi PACK-E/v2 trước phát hành; thay giới hạn từ PACK-E/v1 nên không kế thừa. IC-E1 đã tạo POL-E từ v2, nhưng chỉ có ACC-U/v1. Sự cố IE-1 mở; chưa có kết luận pháp lý hoặc quyền lợi. Bản sửa BUILD-E2 chạy trên bộ dữ liệu thử độc lập E-T, không tạo hợp đồng thật. Ba kết quả đã xác nhận: ca chỉ ACC/v1 bị chặn không ghi; ca đủ bằng chứng/quyền ghi đúng một kết quả; ca thử lại cùng ý định không tạo trùng. QA-E có quyền nghiệm thu ba ca. OPS-E có quyền nhận bàn giao; chưa có biên nhận OPS-E trong dữ kiện.

**Bốn biến thể độc lập, không cộng dồn:**

- A: trước khi ghi kết quả nghiệm thu, BUILD-E2 đổi thành E3; chưa chạy lại bộ ca.
- B: bản ghi bàn giao cho E2 đã lưu, phản hồi gửi tới OPS-E bị mất; chưa biết OPS-E đã nhận chưa.
- C: nguồn tìm được ACC-U/v2 thực hiện trước phát hành, nhưng chưa được người có quyền kiểm tra; chưa có kết luận rằng nội dung, chủ thể và mốc đều phù hợp.
- D: trước chốt nghiệm thu, SOURCE-ET/2 thay kết quả nguồn của riêng ca thử lại: một hợp đồng nhưng hai phân bổ tiền cho cùng nghĩa vụ, trái tiêu chí không tạo trùng. BUILD-E2 và hai kết quả ca khác không đổi. Đây là bản sửa kết quả đã được nguồn xác nhận, không phải một nghi ngờ chưa kiểm chứng.

**Đầu ra:** một bảng cơ sở và bốn biến thể; một bản bàn giao điền từ dữ kiện, không bịa kết luận hoặc ACK; ít nhất năm GWT về phạm vi nghiệm thu, nền đổi, mất phản hồi, bằng chứng tìm lại và kết quả ca thử bị sửa dù BUILD không đổi.

<details>
<summary>Gợi ý đối chiếu bài 5</summary>

| Nhánh | Kết luận có căn cứ | Việc tiếp theo |
|---|---|---|
| Cơ sở | Bản gốc có lỗi theo G-E/v2; BUILD-E2 đạt đúng ba ca đã nêu | Ghi phạm vi nghiệm thu và chuyển OPS-E; IE-1 vẫn còn việc pháp lý/quyền lợi |
| A | Ba ca của E2 không tự chứng minh E3 đạt | Ghi thay đổi, đánh giá ảnh hưởng và kiểm thử phù hợp trước kết luận E3 |
| B | Có bản ghi bàn giao, chưa chứng minh tiếp nhận | Đối soát cùng mã/nội dung; thử lại theo quy trình chống trùng, không bịa ACK |
| C | Có ứng viên bằng chứng lịch sử mới tìm thấy, chưa được kiểm tra | Tiếp nhận bổ sung, đánh giá nội dung/chủ thể/mốc; chưa đổi điều kiện thành đạt |
| D | Không đủ căn cứ kết luận ba ca đều đạt: ca thử lại không đạt tiêu chí phân bổ duy nhất theo SOURCE-ET/2 | Giữ bản kết quả cũ/mới và hai ca không đổi; mở lỗi đúng ảnh hưởng, xử lý phân bổ trong bộ thử và kiểm thử lại ca cùng phạm vi liên quan, không tự coi IE-1 đã xử lý xong |

Ở nhánh cơ sở, bản bàn giao có thể ghi: IE-1; APP-E/POL-E; PACK-E/v1–v2, ACC-U/v1; IC-E1 đã tạo POL-E; G-E/v2 không cho kế thừa; BUILD-E2 đạt ba ca E-T theo dữ kiện; QA-E có quyền nghiệm thu; người nhận OPS-E; trạng thái chuyển/tiếp nhận chưa chứng minh. Việc còn mở gồm đánh giá nghĩa vụ và xử lý quyền lợi nếu có yêu cầu. Không tự ghi có một yêu cầu quyền lợi cụ thể vì đầu vào chưa nêu.

Năm GWT mẫu:

1. Given E2 có ba ca đã xác nhận đạt và IE-1 chưa có kết luận chuyên môn; When ghi nghiệm thu E2; Then chỉ kết luận ba ca E-T đạt, không đóng IE-1 hoặc ghi POL-E vô hiệu.
2. Given E3 thay E2 trước ghi và chưa có kết quả E3; When chốt kết quả; Then không gán kết quả E2 cho E3, lưu quan hệ thay đổi và yêu cầu đánh giá lại.
3. Given bản ghi bàn giao đã có nhưng phản hồi gửi mất; When xử lý tiếp; Then đối soát cùng mã/nội dung, không đánh dấu OPS-E đã nhận hoặc tạo bản bàn giao trùng tùy tiện.
4. Given tìm được ACC-U/v2 nhưng chưa kiểm tra; When nhập vào IE-1; Then lưu nguồn và ngày nhận bổ sung, chuyển đánh giá, chưa đổi điều kiện lịch sử thành đạt chỉ vì tệp tồn tại.
5. Given SOURCE-ET/2 xác nhận ca thử lại có hai phân bổ cho cùng nghĩa vụ trong khi E2 không đổi; When chốt nghiệm thu; Then không ghi ba ca đều đạt từ bản kết quả cũ, liên kết bản sửa và lỗi phân bổ trùng, nêu phạm vi kiểm thử lại; không tự tạo kết quả chạy lại hoặc thay kết luận hợp đồng POL-E.

</details>

## 14. Câu hỏi tự kiểm tra

1. Tại sao có số hợp đồng nhưng ca phát hành vẫn có thể không đạt nghiệm thu?
2. Thiếu bằng chứng trong một kho có đủ để kết luận khách hàng chưa xác nhận không?
3. Bên mua, người được bảo hiểm và người thụ hưởng có thể dùng chung một cờ xác nhận không?
4. Khi nào một phản hồi v1 có thể được dùng cho v2?
5. Khác biệt giữa tìm lại bằng chứng cũ và thực hiện một xác nhận mới là gì?
6. Bản sửa đạt kiểm thử có tự đóng hồ sơ sự cố của hợp đồng cũ không?
7. Vì sao khi mất phản hồi phát hành phải tra cứu cùng ý định trước khi gửi lại?
8. Khi một khoản giữ hạn mức chuyển sang đã trả, vì sao không mặc nhiên làm tăng khả dụng?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Nguồn có thể đã tạo hợp đồng dù cổng dùng sai chủ thể, phiên bản hoặc điều kiện. Kết quả phát hành, nghiệm thu và nghĩa vụ hợp đồng là các trục độc lập.
2. Không. Phải nêu phạm vi nguồn/thời gian đã kiểm tra và nguồn còn chưa biết; thiếu trong kho có thể do đồng bộ, liên kết hoặc truy cập.
3. Không. Vai trò và quyền gắn với hành vi/phạm vi cụ thể; người thụ hưởng không tự có quyền thay bên mua, người nộp hộ cũng vậy.
4. Chỉ theo quy tắc kế thừa được xác nhận, sau khi đối chiếu phần thay đổi, chủ thể, phạm vi và điều kiện áp dụng; không dùng riêng cùng APP hoặc cùng số phí làm căn cứ. Nếu quy tắc yêu cầu phản hồi mới thì phải tôn trọng.
5. Bằng chứng cũ có thể chứng minh hành vi đã có trước nếu được kiểm chứng; hành vi mới chỉ tồn tại ở thời điểm mới. Cả hai cần giữ ngày nguồn, ngày nhận và ngày đánh giá riêng.
6. Không. Kết quả kiểm thử có phạm vi bản dựng/bộ ca; nghĩa vụ, thông báo, tiền và quyền lợi của hợp đồng cũ phải được xử lý hoặc bàn giao riêng theo bằng chứng.
7. Nguồn có thể đã ghi dù máy gọi chưa nhận kết quả. Gửi một ý định mới có thể sinh hợp đồng, khoản thu hoặc phân bổ lặp, còn việc thiếu xác nhận vẫn chưa được giải quyết.
8. Vì cùng nghĩa vụ đã chuyển trạng thái: giữ giảm nhưng đã trả tăng tương ứng. Phải tính lại theo đúng sổ và quy tắc, không hoàn trả khả dụng hai lần.

</details>

## 15. Checklist nghiệm thu đặc tả và kết quả xử lý

- [ ] Xác định rõ đây là nghiệm thu phần mềm, xử lý sự cố hay cả hai với phạm vi tách biệt.
- [ ] Có sản phẩm, kênh, giao dịch và phiên bản quy tắc thực sự áp dụng.
- [ ] Mỗi điều kiện có mã, nguồn, chủ thể, phạm vi, mốc và căn cứ đạt.
- [ ] Phân biệt yêu cầu theo luật, sản phẩm, quyết định thẩm định và kiểm soát nội bộ.
- [ ] Bên mua, người được bảo hiểm, người thụ hưởng, nộp hộ và đại diện được kiểm tra riêng.
- [ ] Bằng chứng phản hồi nối đúng bộ nội dung, không chỉ cùng mã hồ sơ hoặc số phí.
- [ ] Tách việc nhận tệp, kiểm chứng và kết luận điều kiện đạt.
- [ ] Tách tạo tác vụ giải thích khỏi bằng chứng hoàn tất theo căn cứ yêu cầu.
- [ ] Tái dựng được hành vi tại nguồn, tiếp nhận, xử lý, ghi phát hành và phát hiện lỗi.
- [ ] Đã đối soát trạng thái cuối của lệnh phát hành tại nguồn.
- [ ] Không sửa ngày, đổi nội dung bằng chứng hoặc xóa ảnh chụp lịch sử.
- [ ] Có ca âm cho thiếu, sai người, sai phiên bản, quá hạn và ngoại lệ sai quyền.
- [ ] Có ca nền đổi và quyền đổi giữa kiểm tra với hành động ghi.
- [ ] Có ca thử lại/mất phản hồi chứng minh không sinh hợp đồng hoặc phân bổ lặp.
- [ ] Kết quả chặn được xác minh cả ở nguồn và các ảnh hưởng tiền/tài liệu liên quan.
- [ ] Nghiệm thu bản sửa ghi đúng bản dựng, bộ dữ liệu và phạm vi ca đã chạy.
- [ ] Hồ sơ hợp đồng, sự cố và yêu cầu quyền lợi không bị đóng thay bằng một cờ UAT.
- [ ] Việc còn mở có người phụ trách, đầu vào và bằng chứng tiếp nhận, không bịa ACK.
- [ ] Quyền lợi sử dụng căn cứ hiệu lực tại ngày sự kiện, không lấy bản mới ghi đè quá khứ.
- [ ] Bổ sung, gửi trùng và nhiều hồ sơ dùng một hạn mức được kiểm tra theo cấu hình sản phẩm.

## 16. Tài liệu tham khảo và cách sử dụng

Các nguồn dưới đây được mở kiểm chứng ngày 17/12/2026. Chúng cung cấp căn cứ đọc trong phạm vi nêu, không xác nhận các mã, thời hạn, ngưỡng, bộ ca hoặc kết quả giả lập của bài.

1. [Luật Kinh doanh bảo hiểm, Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf), đối chiếu Điều 17–20 và Điều 24. Dùng để đặt đúng ranh giới nội dung giao kết, bằng chứng, nghĩa vụ giải thích và thẩm quyền đánh giá; không dùng cờ thiếu dữ liệu để tự suy hậu quả hợp đồng.
2. [AIA Việt Nam — Mô tả quy trình cung cấp sản phẩm, dịch vụ qua môi trường mạng](https://www.aia.com.vn/vi/ve-chung-toi/truyen-thong/thong-bao/quy-trinh-cung-cap-san-pham-dich-vu-qua-moi-truong-mang.html), mục 2–4. Nguồn minh họa riêng quy trình lập hồ sơ có xác nhận, thẩm định và phát hành. Không suy đây là ma trận điều kiện hoặc thứ tự thu phí chung cho mọi sản phẩm.
3. [Prudential Việt Nam — Hướng dẫn sử dụng website PRUOnline, cập nhật 15/07/2025](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/pruonline/huong-dan-su-dung-website-pruonline.pdf), mục 10.5.3, trang in 84–86. Quy trình minh họa việc xem thư, phản hồi đồng ý/không đồng ý và lưu thông tin theo kênh. Không coi thao tác trên giao diện này là bằng chứng đủ cho mọi điều kiện của hệ thống khác.
