# Làm rõ tính sẵn sàng, độ tin cậy và khả năng khôi phục

Một hệ thống mở được màn hình chưa chắc thực hiện được công việc cần thiết. Một yêu cầu không có phản hồi chưa chắc đã thất bại; tiền có thể đã được hoàn trong khi thông báo chưa tới. Sau khôi phục, ứng dụng chạy lại cũng chưa chứng minh dữ liệu và kết quả nghiệp vụ đã được đối soát đúng.

BA cần làm rõ ba câu hỏi: **khi nào người dùng làm được việc, kết quả có giữ đúng trong điều kiện đã xác định không, và khi gián đoạn thì phục hồi đến trạng thái nào trong bao lâu**. Trong module BUSINESS_ANALYSIS, các câu trả lời liên kết yêu cầu phi chức năng với quy tắc, BPMN, đặc tả, nghiệm thu, đối soát SQL và trách nhiệm giữa các hệ thống.

Sau bài học, bạn có thể:

- Phân biệt tính sẵn sàng, độ tin cậy và khôi phục theo kết quả sử dụng.
- Định nghĩa cửa sổ phục vụ, điều kiện được coi là sử dụng được và cách tính chỉ số.
- Làm rõ mục tiêu thời gian khôi phục, mốc dữ liệu phục hồi và các nghĩa vụ nghiệp vụ phải giữ.
- Mô tả hành vi khi mất phản hồi, nguồn phụ thuộc lỗi hoặc kết quả chưa xác định.
- Thiết kế ca kiểm chứng có thời điểm, dữ liệu, đối soát và điều kiện mở lại luồng.

## 1. Ba thuộc tính liên quan nhưng không đồng nghĩa

| Thuộc tính | Câu hỏi chính | Ví dụ chưa đủ để chứng minh |
|---|---|---|
| **Tính sẵn sàng/khả dụng — Availability** | Khả năng cụ thể có sử dụng được trong thời gian và điều kiện cần thiết không? | Trang đăng nhập tải được nhưng không gửi hoặc tra cứu được phiếu |
| **Độ tin cậy — Reliability** | Giải pháp có thực hiện và giữ kết quả đúng qua các điều kiện đã xác định không? | Phản hồi thành công nhưng xử lý cùng yêu cầu hai lần |
| **Khả năng khôi phục — Recoverability** | Sau gián đoạn, công việc và dữ liệu được đưa về trạng thái chấp nhận được thế nào? | Máy chủ chạy lại nhưng giao dịch thiếu chưa được đối soát |

Một khoảng dịch vụ còn hoạt động một phần có thể đáp ứng tác vụ tra cứu nhưng chưa đáp ứng tác vụ ghi giao dịch. Phải định nghĩa theo khả năng, không chỉ theo tên ứng dụng.

Một cơ chế tự thử lại có thể tăng khả năng hoàn tất nhưng tạo giao dịch lặp nếu thiếu nhận diện. Một bản sao dữ liệu có thể giúp phục hồi nhanh nhưng vẫn cần biết thời điểm, phạm vi và các kết quả xảy ra ở hệ thống ngoài. Các thuộc tính cần được phân tích cùng nhau.

## 2. Xác định mức quan trọng theo công việc bị gián đoạn

Trước khi chọn số phần trăm hoặc số phút, hỏi:

- Vai trò nào cần khả năng nào, trong khoảng thời gian nào?
- Nếu không sử dụng được, công việc bị dừng, chuyển kênh hay làm lại ra sao?
- Có quy trình thay thế đã được xác nhận không; đầu vào và trách nhiệm là gì?
- Những kết quả nào không được sai ngay cả khi dịch vụ bị gián đoạn?
- Có thời điểm cao điểm, phụ thuộc hoặc giai đoạn chốt nào có căn cứ?
- Ai có quyền xác nhận mức mục tiêu và điều kiện tiếp tục vận hành?

Một chức năng báo cáo có thể chấp nhận cập nhật chậm theo điều kiện được thống nhất; thao tác ghi tiền cần bảo đảm định danh và không ghi lặp theo quy tắc. Không lấy mức chấp nhận của một chức năng áp cho toàn hệ thống.

### Đừng tự điền mức mặc định

“Phải sẵn sàng 24/7”, “khôi phục trong năm phút” hoặc “không mất bất kỳ dữ liệu nào” là những cam kết cần phạm vi, căn cứ và khả năng kiểm chứng. Không dùng chúng như câu mẫu bắt buộc cho mọi giải pháp.

Nếu chưa có mục tiêu, bàn giao câu hỏi, tác động và dữ liệu cần để thống nhất. Một ngưỡng chỉ hữu ích khi đúng người hiểu nó đo gì và đánh đổi gì.

## 3. Làm rõ tính sẵn sàng theo khả năng sử dụng

### 3.1. Định nghĩa cửa sổ và điều kiện sử dụng được

Một thẻ chỉ số cần có:

| Thành phần | Câu hỏi cần xác nhận |
|---|---|
| Khả năng | Đăng nhập, nộp phiếu, giao duyệt, hoàn tiền hay tra cứu? |
| Nhóm/kênh | Ai dùng và qua kênh nào; có khác điều kiện không? |
| Cửa sổ phục vụ | Khoảng nào phải đáp ứng, theo múi giờ nào? |
| Điều kiện sử dụng được | Tác vụ có hoàn tất đúng không; có giới hạn thời gian hoặc lỗi nào được tính? |
| Phạm vi đo | Môi trường, hệ thống phụ thuộc, địa điểm và dữ liệu nào? |
| Thời gian không đáp ứng | Bắt đầu/kết thúc theo sự kiện nào, lấy nguồn nào? |
| Bảo trì có kế hoạch | Có tính trong cửa sổ không; quyết định nào cho phép loại trừ? |
| Tính suy giảm | Một phần hoạt động thì chức năng nào được coi là đáp ứng? |
| Cách tổng hợp | Tính theo thời gian, lần thử hoặc cách khác; không trộn nghĩa |

Một công thức theo thời gian, khi đã có định nghĩa phù hợp:

```text
Tỷ lệ sẵn sàng = Thời gian khả năng đáp ứng trong cửa sổ đo
                / Tổng thời gian cửa sổ đo × 100%
```

Phải nêu điều kiện loại trừ trước khi xem kết quả. Không tự bỏ bảo trì hoặc thời gian phụ thuộc lỗi chỉ để làm tỷ lệ tốt hơn.

### 3.2. Xử lý khoảng trùng và suy giảm

Nếu nhiều sự cố xảy ra cùng lúc, không cộng lặp phút không sử dụng được của cùng khả năng. Nếu một tác vụ vẫn chạy nhưng quá chậm để đạt điều kiện đã chốt, cần biết tiêu chí có tính nó là không đáp ứng không.

Không coi tỷ lệ phản hồi thành công trên mẫu kiểm tra là cùng chỉ số thời gian sẵn sàng nếu cách đo khác. Cả hai có thể hữu ích, nhưng phải đặt tên và phạm vi rõ.

## 4. Làm rõ độ tin cậy bằng tình huống và bất biến

“Ít lỗi” chưa đủ. Chọn các điều kiện ảnh hưởng kết quả và nêu điều cần giữ:

| Tình huống | Câu hỏi về kết quả đúng |
|---|---|
| Người gửi không nhận phản hồi | Làm sao biết đã xử lý hay chưa; gửi lại nhận kết quả nào? |
| Cùng yêu cầu đến nhiều lần | Nhận diện bằng mã nào; có tạo kết quả nghiệp vụ lặp không? |
| Nguồn phụ thuộc chưa phản hồi | Trạng thái là chờ/chưa biết hay thất bại; ai xử lý? |
| Dữ liệu đến sai thứ tự | Thứ tự nhận có làm lùi hoặc tạo lại kết quả không đúng không? |
| Ghi nhận một phần rồi gián đoạn | Nguồn nào xác nhận kết quả cuối; phần còn thiếu được đối soát thế nào? |
| Dữ kiện thay đổi | Quyết định cũ còn áp dụng không; cần kiểm tra lại ở đâu? |

Không phải mọi tình huống đều đã có chính sách xử lý. Cần xác nhận hành vi, trách nhiệm và nguồn; không tự gán một trạng thái “thất bại” cho mọi thiếu phản hồi.

### Bất biến là điều cần giữ qua các nhánh

Ví dụ có thể là tổng hoàn thành công không vượt tiền đã thanh toán, hoặc phiếu chưa đủ hồ sơ không được chọn cấp. Một chỉ số sẵn sàng cao không bù cho vi phạm các quy tắc này.

Nên viết tiêu chí kiểm tra đúng kết quả cùng thời gian và phạm vi. Không chỉ đếm lỗi kỹ thuật rồi kết luận nghiệp vụ tin cậy: một phản hồi thành công sai cấp vẫn là sai kết quả.

## 5. Làm rõ mục tiêu khôi phục

### 5.1. Mục tiêu thời gian — RTO

**RTO — Recovery Time Objective** là mục tiêu về thời gian đưa một dịch vụ/khả năng về mức vận hành chấp nhận được sau gián đoạn, theo phạm vi được xác định. Cần chốt mốc bắt đầu, mức phục hồi cần đạt và ai xác nhận.

Nếu mức phục hồi yêu cầu giao dịch đúng và có thể đối soát, mốc “màn hình mở được” chưa chắc là mốc đạt RTO. Nếu chỉ cần một khả năng tra cứu hạn chế ở giai đoạn đầu, phải nêu rõ đó là mức nào, chưa gọi toàn dịch vụ đã phục hồi.

Không dùng thời gian sửa một thành phần làm RTO của cả công việc nếu các phụ thuộc vẫn chưa sẵn sàng.

### 5.2. Mục tiêu điểm dữ liệu — RPO

**RPO — Recovery Point Objective** mô tả mục tiêu về mốc dữ liệu có thể khôi phục, thường thể hiện bằng khoảng thời gian dữ liệu có thể thiếu so với mốc gián đoạn. Cần nêu loại dữ liệu, phạm vi và nguồn có thể phục hồi.

Ví dụ, mục tiêu RPO năm phút cần biết “đến mốc nào có thể khôi phục” chứ không chỉ lịch chạy sao lưu. Một bản sao thành công không tự chứng minh mọi nguồn và giao tiếp đều được phục hồi tới cùng mốc.

Khoảng thời gian dữ liệu cần bù không bằng số bản ghi hoặc số tiền. Hai phút có thể chứa nhiều giao dịch hoặc không có giao dịch. Phải đối soát dữ kiện thực tế.

### 5.3. Không coi RPO là quyền làm sai nghiệp vụ

Một mục tiêu thời gian dữ liệu có thể cho biết khoảng cần khôi phục hoặc đối soát từ nguồn khác. Nó không tự cho phép bỏ một giao dịch tài chính đã thực hiện hoặc ghi tiền lại vì bản phục hồi cục bộ chưa có dòng đó.

Nếu quy tắc yêu cầu không hoàn trùng, phải giữ qua quá trình phục hồi. Cần nguồn xác nhận kết quả bên ngoài, mã yêu cầu/giao dịch và cách xử lý trạng thái chưa rõ. BA đặc tả nhu cầu và bằng chứng; thiết kế phục hồi cụ thể cần người có chuyên môn và thẩm quyền phù hợp.

### 5.4. Phân biệt mục tiêu và kết quả đo

RTO/RPO là mục tiêu được thống nhất. Thời gian khôi phục và mốc dữ liệu thực tế là kết quả cần đo. Không nói “RTO là 24 phút” chỉ vì một lần thử hoàn tất trong 24 phút nếu mục tiêu đã đặt là một giá trị khác.

Một lần diễn tập đạt trong điều kiện thử không tự bảo đảm mọi loại sự cố đều đạt. Ghi tải, dữ liệu, phụ thuộc và điều kiện của phép thử.

## 6. Viết yêu cầu có thể kiểm chứng

Một tình huống phục hồi nên có:

| Nội dung | Cần mô tả |
|---|---|
| Khả năng và mức quan trọng | Phần công việc nào phải được phục hồi, ở mức nào? |
| Tác động/kích hoạt | Gián đoạn hoặc mất phản hồi nào nằm trong phép thử? |
| Trạng thái trước sự cố | Dữ liệu, giao dịch đang có và các nguồn đã xác nhận |
| Phản ứng trong gián đoạn | Cho phép, chặn hoặc báo trạng thái nào theo quy tắc? |
| Mục tiêu thời gian/dữ liệu | RTO/RPO cùng điểm đầu/cuối và phạm vi |
| Nguồn đối soát | Định danh, trạng thái và bằng chứng nào xác nhận kết quả? |
| Điều kiện mở lại | Dịch vụ/dữ liệu nào phải đạt trước khi cho tác vụ liên quan tiếp tục? |
| Trách nhiệm | Ai thực hiện, ai xử lý sai lệch, ai xác nhận mức phục hồi? |
| Cách thử và giới hạn | Kịch bản, bằng chứng, mốc và phần chưa được kiểm tra |

Không tự điền mọi hành vi lỗi bằng “thử lại tự động” hoặc “hoàn tác toàn bộ”. Có thể cần thử lại, đối soát hoặc xử lý vận hành tùy sự kiện và nguồn; phải được làm rõ.

### Nguồn phụ thuộc cần trách nhiệm cụ thể

Nếu một đối tác thực hiện giao dịch, tổ chức cần biết điều gì xảy ra khi chưa nhận phản hồi, ai tra cứu và nguồn nào xác nhận tiền đã ra. Trách nhiệm nghiệp vụ không tự mất vì một bước nằm ngoài hệ thống nội bộ.

Nếu có cơ chế vận hành thay thế, cần ghi dữ liệu, quyền hành động, cách ngăn xử lý hai nơi và cách nhập/đối soát lại. Không chỉ viết “dùng thủ công khi lỗi” rồi coi đã có phương án phục hồi.

## 7. Thực hành A: tính sẵn sàng của một khả năng

### Đề bài

Dữ liệu dưới đây giả lập riêng cho bài. Khả năng cần đo là **gửi yêu cầu hoàn và tra cứu kết quả đúng**, trong một cửa sổ phục vụ **600 phút**. Thỏa thuận thử của bài tính cả bảo trì trong cửa sổ; khi nguồn cần thiết không cho hoàn tất tác vụ, khả năng được coi là không đáp ứng dù trang vẫn mở.

Ba khoảng không đáp ứng **không trùng nhau**:

| Khoảng | Số phút | Mô tả |
|---|---:|---|
| A | 12 | Ứng dụng không tiếp nhận yêu cầu |
| B | 8 | Trang mở nhưng nguồn phụ thuộc không cho gửi/tra cứu kết quả đúng |
| C | 10 | Bảo trì có kế hoạch trong cửa sổ, tác vụ không sử dụng được |

Mục tiêu giả lập đã thống nhất của phép thử là **ít nhất 99%** theo định nghĩa này. Không có khoảng không đáp ứng nào khác.

Hãy:

1. Tính tổng không đáp ứng và tỷ lệ sẵn sàng.
2. Giải thích có đạt mục tiêu không.
3. Nêu vì sao không được tự bỏ B hoặc C.
4. Nêu dữ kiện cần bổ sung nếu các khoảng có trùng hoặc chỉ một nhóm người dùng bị ảnh hưởng.
5. Giải thích vì sao kết quả này chưa nói mọi giao dịch đều đúng.

### Tự đối chiếu A

```text
Không đáp ứng = 12 + 8 + 10 = 30 phút
Đáp ứng = 600 − 30 = 570 phút
Tỷ lệ sẵn sàng = 570 / 600 × 100% = 95%
```

Kết quả **không đạt 99%** trong cửa sổ và định nghĩa của bài. Không bỏ B vì điều kiện sử dụng được gắn với tác vụ, không chỉ mở trang. Không bỏ C vì thỏa thuận đã tính bảo trì trong cửa sổ. Nếu muốn định nghĩa khác cho mục đích khác, phải đặt rõ và thống nhất; không sửa sau khi thấy kết quả.

Nếu các khoảng trùng, cần mốc bắt đầu/kết thúc để tính hợp các khoảng không đáp ứng, tránh cộng lặp. Nếu ảnh hưởng khác nhau theo kênh/nhóm, phải xác định phạm vi chỉ số và cách báo phân nhóm; không mặc định coi toàn bộ người dùng mất dịch vụ hoặc không ai bị ảnh hưởng.

Tính sẵn sàng 95% không cho biết có bao nhiêu kết quả sai hoặc ghi tiền trùng. Cần ca chức năng, dữ liệu giao dịch và phép đối soát riêng cho độ tin cậy.

## 8. Thực hành B: khôi phục khi kết quả hoàn đã xảy ra ngoài hệ thống

### Đề bài

Bộ dữ liệu này độc lập với A. Tình huống giả lập có đơn **O900** đã thanh toán **900.000 đồng**, hai khoản hoàn hợp lệ **300.000 đồng** và **200.000 đồng**; yêu cầu thứ hai gửi lại do mất phản hồi.

Trong bài, `(mã đơn, mã yêu cầu)` nhận diện yêu cầu. Cùng mã/nội dung phải dùng kết quả đã có, không tạo thêm khoản. Nếu cùng mã khác nội dung, cần làm rõ với vận hành trước xử lý; ca mẫu ở đây chỉ có gửi lại cùng nội dung.

Các mốc cùng ngày, cùng múi giờ:

| Thời điểm | Dữ kiện |
|---|---|
| 09:50 | Yêu cầu R01 hoàn 300.000 đồng đã thành công, có trong nguồn giao dịch và dữ liệu cục bộ |
| 09:58 | Mốc dữ liệu cục bộ có thể khôi phục được xác nhận trong phép thử |
| 09:59 | Đối tác xác nhận yêu cầu R02 hoàn 200.000 đồng thành công; phản hồi chưa tới người gửi. Nguồn giao dịch phía đối tác giữ kết quả này |
| 10:00 | Sự cố bắt đầu, chức năng ghi hoàn không sử dụng được |
| 10:24 | Ứng dụng mở lại từ dữ liệu cục bộ đến 09:58; chưa đối soát R02. Nhóm vẫn chưa cho mở luồng ghi hoàn vì điều kiện kết quả chưa được xác nhận |
| 10:25 | Thiết bị gửi lại R02 cùng mã/nội dung 200.000 đồng; yêu cầu được giữ để làm rõ kết quả, chưa tạo khoản mới |
| 10:31 | Đối soát xác nhận và khôi phục tham chiếu giao dịch R02 đã thành công; chức năng đạt điều kiện vận hành đúng đã thống nhất, luồng được mở lại |

Nguồn đã đối soát tại 10:31 xác nhận đúng hai giao dịch thành công, không có khoản hoàn, khoản đang chờ hoặc điều chỉnh nào khác. Phần giá trị đơn chưa hoàn bằng giá trị đơn trừ tổng hoàn thành công; chưa xác định quyền hoàn tiếp theo chính sách thực tế.

Mục tiêu giả lập của phép thử:

- **RTO: không quá 30 phút**, tính từ 10:00 đến khi khả năng ghi/tra cứu đạt mức vận hành đúng, gồm xử lý dữ liệu cần đối soát.
- **RPO cho dữ liệu cục bộ: không quá 5 phút** so với mốc 10:00. Đây là mục tiêu điểm khôi phục; không cho phép bỏ hoặc ghi lặp giao dịch đã thành công ở nguồn ngoài.
- Điều kiện bắt buộc: gửi lại cùng yêu cầu không tạo tiền ra lần thứ hai; kết quả cuối phải tham chiếu giao dịch đã có.

Hãy thực hiện:

1. Tính thời gian khôi phục thực tế theo định nghĩa, đánh giá RTO.
2. Tính khoảng dữ liệu cục bộ cần bù so với 10:00, nêu quan hệ với RPO.
3. Tính tổng hoàn thành công và phần chưa hoàn ở kết quả đối soát; nêu trạng thái tài chính đơn.
4. Giải thích vì sao không thể coi chỉ có R01 là toàn bộ kết quả khi ứng dụng mở lại 10:24.
5. Nêu hành vi đúng với R02 gửi lại và bằng chứng phải có trước khi gọi phục hồi đạt.
6. Viết một đoạn báo cáo tách kết quả sẵn sàng, dữ liệu và độ tin cậy; không gọi một lần thử là bảo đảm mọi sự cố.
7. Nêu điều cần xác nhận thêm nếu kiểm tra các lần gửi gần đồng thời hoặc cùng mã khác nội dung.

### Tự đối chiếu B: thời gian và điểm dữ liệu

```text
Khôi phục đến mức đã định nghĩa = 10:31 − 10:00 = 31 phút
RTO mục tiêu = không quá 30 phút
Kết quả = không đạt RTO trong phép thử

Khoảng dữ liệu cục bộ cần bù = 10:00 − 09:58 = 2 phút
RPO mục tiêu = không quá 5 phút
Kết quả điểm dữ liệu cục bộ = nằm trong giới hạn thời gian đã nêu
```

Mốc 10:24 chỉ là ứng dụng mở lại, chưa đạt điều kiện vận hành đúng vì R02 chưa được đối soát. Không lấy 24 phút làm thời gian khôi phục của khả năng đã định nghĩa. Nếu muốn báo một mốc kỹ thuật khác, phải đặt tên riêng.

Khoảng hai phút không tự chứng minh dữ liệu nghiệp vụ đã đầy đủ. Nó chứa R02 đã thành công ở đối tác và cần bù/đối soát. Đạt giới hạn điểm dữ liệu cục bộ chưa đủ để gọi toàn bộ phục hồi hoàn tất hoặc cho phép ghi tiền lại.

### Tự đối chiếu B: kết quả tài chính và gửi lại

```text
Tổng hoàn thành công = 300.000 + 200.000 = 500.000 đồng
Phần giá trị đơn chưa hoàn = 900.000 − 500.000 = 400.000 đồng
Trạng thái tài chính = hoàn một phần
```

Khi phục hồi cục bộ chỉ thấy R01, số tiền trong bản đó là một góc nhìn chưa cập nhật đủ, không phải bằng chứng R02 chưa xảy ra. Nguồn đối tác giữ kết quả, cần nối đúng mã yêu cầu/giao dịch và đối soát trước khi kết luận.

R02 gửi lại phải nhận kết quả và cùng mã giao dịch đã ghi sau khi xác nhận nguồn; không tạo khoản hoàn 200.000 đồng mới. Trong kịch bản, giữ yêu cầu để làm rõ khi kết quả chưa xác định là hành vi đã được đề bài nêu; không được giả vờ đã trả kết quả cuối ngay lúc 10:25.

Bằng chứng cần kiểm tra gồm kết quả nguồn của R02, mã giao dịch, chỉ một lần ghi tiền ra cho yêu cầu, dữ liệu cục bộ sau đối soát và tổng đúng. Chỉ thấy ứng dụng mở hoặc thông báo “thành công” chưa đủ.

### Tự đối chiếu B: báo cáo và phần cần thử thêm

Một đoạn báo cáo phù hợp:

> Trong phép thử, ứng dụng mở lại sau 24 phút nhưng khả năng ghi/tra cứu chỉ đạt mức vận hành đúng sau 31 phút, vượt RTO 30 phút. Mốc dữ liệu cục bộ đến 09:58 tạo khoảng cần bù hai phút, nằm trong RPO năm phút của dữ liệu cục bộ. R02 đã thành công ở đối tác được đối soát và dùng lại kết quả khi gửi lại, không tạo tiền ra mới; tổng hoàn cuối là 500.000 đồng. Kết quả chỉ áp dụng điều kiện và dữ liệu của phép thử, chưa bao phủ mọi kiểu sự cố hoặc xử lý đồng thời.

Với lần gửi gần nhau, cần làm rõ cách bảo đảm nhận diện và chỉ một lần tiền ra ngay khi hai yêu cầu cùng chưa thấy kết quả. Với cùng mã khác nội dung, phải xác định dữ kiện so sánh, trạng thái xung đột, trách nhiệm kiểm tra và hành vi trong khi chờ. Không tự chọn một bản theo thời điểm nhận hoặc sửa giao dịch cũ.

Các yêu cầu này có thể dẫn tới đặc tả và kiểm chứng bổ sung. Cơ chế kỹ thuật cụ thể phải được thiết kế, rà soát và thử trong phạm vi đã thống nhất.

## 9. Áp dụng với phiếu chi và sự kiện giao hàng

Những tình huống dưới đây độc lập với các phép tính A/B, dùng để nhận ra điều kiện nghiệp vụ phải giữ khi gián đoạn.

### 9.1. Phiếu đề nghị chi

Quy tắc bài tập yêu cầu kiểm tra số tiền là số nguyên dương trước; nếu hợp lệ nhưng thiếu chứng từ thì trả lại bổ sung trước chọn cấp; chỉ phiếu hợp lệ, đủ chứng từ mới giao trưởng bộ phận dưới 20 triệu đồng hoặc giám đốc từ 20 triệu đồng.

Nếu nguồn chứng từ hoặc người nhận chưa có kết quả, không tự coi đủ hồ sơ hay gửi giám đốc mặc định để làm dịch vụ có vẻ sẵn sàng. Cần xác nhận trạng thái chưa biết, trách nhiệm và hành vi trong gián đoạn. Đúng 20 triệu đủ hồ sơ vẫn thuộc giám đốc; 25 triệu thiếu hồ sơ vẫn chưa chọn cấp.

Để đo chờ, phải giữ nguồn giao và bắt đầu đúng nghĩa. Một bản phục hồi thiếu lịch sử không cho phép tự dùng thời điểm cập nhật làm mốc. Tỷ lệ sai cấp cũng cần cấp chuẩn và giao đầu; không tính lại lịch sử như thể quy tắc/nguồn mới luôn áp dụng ở mọi thời điểm.

### 9.2. API giao hàng

Sự kiện có thể đến sai thứ tự, gửi trùng hoặc chưa tới. Cần đối soát theo **mã vận đơn và mã sự kiện**, phân biệt thời điểm nghiệp vụ với thời điểm nhận.

Sau khôi phục, nhận lại sự kiện không tự tạo một sự kiện nghiệp vụ mới hoặc thông báo khách thêm lần nữa. Sự kiện cũ đến muộn không tự làm lùi trạng thái. Các hành vi phải được xác nhận theo vòng đời và giao tiếp, không chỉ dựa vào thứ tự dòng.

Thiếu sự kiện ở đích tại thời điểm chốt chưa chứng minh đã thất lạc vĩnh viễn. Cần phạm vi, độ trễ, nguồn gửi/nhận và cơ chế thử lại. Không kết luận đã khôi phục dữ liệu đầy đủ chỉ vì số dòng hai phía bằng nhau; một bản tin trùng có thể che một khóa bị thiếu.

## 10. Truy vết và kiểm chứng yêu cầu phục hồi

Một ma trận gọn có thể gồm:

| Nhu cầu/ràng buộc | Hành vi hoặc điều kiện | Ca kiểm chứng | Bằng chứng |
|---|---|---|---|
| Làm được tác vụ trong cửa sổ | Định nghĩa khả năng và khoảng không đáp ứng | A | Mốc, phạm vi, tính hợp khoảng và tỷ lệ đúng |
| Phục hồi trong mục tiêu | Điều kiện đủ để gọi vận hành đúng | B, 10:00–10:31 | Mốc đạt, phụ thuộc và xác nhận kết quả |
| Giữ kết quả bên ngoài | Đối soát giao dịch chưa có ở bản cục bộ | R02 sau 09:58 | Mã, trạng thái nguồn, dữ liệu sau khôi phục |
| Không hoàn trùng | Gửi lại dùng cùng kết quả/giao dịch | R02 lúc 10:25 | Chỉ một lần tiền ra và tổng 500.000 |
| Nhận diện phần chưa biết | Trạng thái và trách nhiệm khi thiếu kết quả | Giai đoạn chờ đối soát | Hành vi có căn cứ, đầu mối và kết quả cuối |

Không coi một bản kế hoạch sao lưu hoặc một thao tác khởi động lại thành bằng chứng mọi yêu cầu đã đạt. Cần thử mức dịch vụ và dữ liệu có ý nghĩa với nghiệp vụ.

Nếu phát hiện ca hoàn trùng, duyệt sai hoặc thông báo nghiệp vụ lặp, phải sửa và chạy lại chính ca để lọt lỗi cùng các phần chịu ảnh hưởng. Một tổng điểm chất lượng cao không bù cho kết quả bắt buộc bị vi phạm.

## 11. Kiểm tra trước khi chốt yêu cầu

- Khả năng, nhóm sử dụng và cửa sổ phục vụ có rõ không?
- “Sử dụng được” có nghĩa hoàn tất đúng tác vụ hay chỉ mở trang?
- Bảo trì, phụ thuộc, suy giảm và khoảng trùng được tính thế nào?
- Độ tin cậy có tình huống cùng bất biến cụ thể, tránh chỉ “ít lỗi” không?
- RTO có mốc bắt đầu, mức khôi phục và bằng chứng đạt rõ không?
- RPO có phạm vi dữ liệu và nguồn phục hồi, tránh chỉ dựa lịch sao lưu không?
- Các giao dịch đã xảy ra ở ngoài có cách xác nhận trước khi thử lại không?
- Điều kiện mở lại, quyền hành động và trách nhiệm xử lý sai lệch có được xác nhận không?
- Kết quả diễn tập có báo đúng điều kiện, giới hạn và phần chưa kiểm tra không?

Yêu cầu sẵn sàng, tin cậy và khôi phục dùng được phải gắn với công việc cùng dữ liệu đúng. Khi định nghĩa rõ mốc, trạng thái và bằng chứng, BA giúp nhóm phân biệt “đã chạy lại” với “đã phục hồi đủ để tiếp tục đúng nghiệp vụ”.