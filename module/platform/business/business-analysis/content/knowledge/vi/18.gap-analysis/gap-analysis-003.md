# Phân biệt khoảng trống năng lực với thay đổi cách triển khai

Trong phân tích chênh lệch, câu “chưa có chức năng tự động” dễ được dùng thay cho câu “chưa làm được điều cần làm”. Hai câu này không luôn tương đương. Một hoạt động có thể đang được thực hiện thủ công và đáp ứng kết quả cần thiết; một hệ thống có nhiều chức năng lại vẫn không bảo đảm kết quả đúng trong phạm vi thực tế.

BA cần mô tả năng lực theo kết quả mà tổ chức phải tạo ra, xác định mức đáp ứng hiện tại và đối chiếu với trạng thái mục tiêu có căn cứ. Công cụ, cấu hình, giao diện và tích hợp là những cách triển khai năng lực. Chúng chỉ trở thành lựa chọn thay đổi sau khi vấn đề và yêu cầu đã được làm rõ.

Bài học dùng tình huống phân luồng phiếu giả lập làm ví dụ chính. Phần Fit-Gap so sánh đúng hai phương án CRM hư cấu trong một tình huống độc lập; dữ liệu bổ sung của phần đó là giả định học tập, không phải tính năng của sản phẩm thực tế.

## 1. Năng lực trả lời “làm được gì”, triển khai trả lời “làm bằng cách nào”

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Năng lực nghiệp vụ | Cần tạo ra kết quả nào một cách có thể duy trì? | Xác định đúng cấp xử lý cho lượt đủ điều kiện |
| Mức đáp ứng mục tiêu | Đạt kết quả trong phạm vi, chất lượng hoặc quy mô nào? | Đúng các điều kiện tiền/chứng từ/ngưỡng đã xác nhận |
| Quy trình | Công việc và quyết định được tổ chức theo thứ tự nào? | Kiểm tra tiền, kiểm tra chứng từ, chọn cấp, phân công |
| Cách triển khai | Ai/công cụ nào thực hiện, dữ liệu trao đổi thế nào? | Người kiểm tra theo hướng dẫn, cấu hình workflow hoặc dịch vụ quyết định |
| Tính năng | Một sản phẩm hỗ trợ hành vi cụ thể nào? | Cho cấu hình điều kiện, xuất lịch sử hoặc gửi thông báo |

Tên “sử dụng CRM-X” hoặc “gọi API phân luồng” mô tả cách triển khai, chưa tự nói kết quả nghiệp vụ cần có. Tên “quản lý yêu cầu khách hàng” lại có thể quá rộng nếu không biết cần tiếp nhận, phân công hay truy vết điều gì.

Một phát biểu năng lực hữu ích thường có đối tượng và kết quả:

> Có khả năng **xác định và giao đúng cấp xử lý** cho **lượt phiếu đã đạt điều kiện**, dựa trên **quy tắc có hiệu lực và dữ liệu tại lúc áp dụng**.

Sau đó mới đặt câu hỏi thực hiện bằng người, công cụ hiện tại, cấu hình hay phát triển mới.

## 2. Không biến việc thiếu công cụ thành thiếu năng lực

Ví dụ một nhóm đang nhận phiếu qua biểu mẫu, kiểm tra tiền/chứng từ và phân công bằng hướng dẫn. Nếu bằng chứng cho thấy họ thực hiện đúng trong phạm vi cần thiết, năng lực phân luồng đã tồn tại. Thay hướng dẫn thủ công bằng một bộ quy tắc tự động là thay đổi cách thực hiện; lợi ích cần được chứng minh bằng chất lượng, thời gian, khả năng phục vụ hoặc chi phí có căn cứ.

Ngược lại, nếu một số phiếu ở mốc 20 triệu bị đưa sai cấp, năng lực hiện tại không đáp ứng ổn định điều kiện đã biết. Khoảng trống có thể nằm ở tính đúng đắn/nhất quán, không phải toàn bộ năng lực phân luồng đều không tồn tại.

Có thể kết luận ở các mức khác nhau:

| Quan sát | Kết luận phù hợp | Kết luận quá mức |
|---|---|---|
| Không có ứng dụng mới nhưng công việc đạt yêu cầu | Cách triển khai hiện tại có thể đang đáp ứng phạm vi đã đánh giá | Tự động hóa không bao giờ cần thiết |
| Có hai lần phân sai trong tập đã xác minh | Có chênh lệch chất lượng trong phạm vi đó | Tổ chức hoàn toàn không có năng lực phân luồng |
| Công cụ có chức năng workflow | Có một thành phần có thể hỗ trợ cách triển khai | Toàn bộ năng lực nghiệp vụ đã sẵn sàng |
| Không có bằng chứng về một nhánh | Chưa đủ dữ liệu đánh giá nhánh đó | Chắc chắn không thực hiện được hoặc chắc chắn đạt |

Việc một năng lực tồn tại không có nghĩa nó đáp ứng mọi quy mô hoặc mục tiêu tương lai. Cần so với mức đích cụ thể. Nhưng nếu chưa có mức đích, không tự coi mọi điều muốn tự động hóa là khoảng trống nghiệp vụ đã được xác nhận.

## 3. Phân loại chênh lệch trước khi đề xuất giải pháp

| Loại nhận định | Dấu hiệu | Cách viết cần có căn cứ |
|---|---|---|
| Chưa có khả năng tạo kết quả cần thiết | Không thực hiện được một kết quả thuộc mục tiêu đã xác nhận | Nêu kết quả, phạm vi và bằng chứng không thực hiện được |
| Có nhưng chưa đủ phạm vi | Chỉ làm được một số loại trường hợp | Nêu nhóm được/không được bao phủ |
| Có nhưng chưa đủ chất lượng | Có sai lệch so với quy tắc hoặc mức đích | Nêu số sai, mẫu số và điều kiện |
| Có nhưng chưa đủ năng lực xử lý | Không phục vụ được lượng việc trong điều kiện mục tiêu | Nêu tải, thời gian sẵn có, thời lượng và giả định |
| Chưa đủ bằng chứng | Thiếu nguồn, log hoặc trường hợp kiểm chứng | Ghi câu hỏi và dữ liệu cần bổ sung |
| Thay đổi cách triển khai | Kết quả tương tự được tạo bằng công cụ/quy trình khác | Nêu lợi ích kỳ vọng và điều kiện tương đương |

“Chưa đủ bằng chứng” là trạng thái đánh giá, chưa phải chứng minh có hay không có năng lực. Có thể cần bổ sung đo lường hoặc thử nghiệm trước khi kết luận.

Tương tự, thời gian chờ dài là quan sát. Muốn gọi là khoảng trống hiệu suất phải có mức mục tiêu hoặc nhu cầu được xác nhận. Nếu chưa có SLA, không tự viết “chờ 70 phút là vi phạm SLA”.

## 4. Dùng đúng chuỗi từ nhu cầu tới lựa chọn triển khai

Một chuỗi phân tích có thể là:

```text
Nhu cầu/kết quả cần đạt
  → Năng lực cần có
  → Mức đáp ứng mục tiêu có căn cứ
  → Bằng chứng hiện trạng
  → Chênh lệch hoặc phần chưa xác minh
  → Các cách triển khai khả thi
  → Yêu cầu thay đổi và tiêu chí kiểm chứng
```

Nếu bắt đầu từ “mua công cụ mới”, chuỗi dễ bị đảo: chọn sẵn sản phẩm, liệt kê tính năng chưa có rồi gọi tất cả là gap. Khi đó khó biết thay đổi nào thực sự cần và có giải pháp đơn giản hơn hay không.

Một phát biểu chênh lệch nên gồm:

> Trong **phạm vi**, hiện trạng tạo ra **kết quả được quan sát**; mục tiêu/căn cứ yêu cầu **kết quả khác**; bằng chứng là **gì**; chênh lệch thuộc **khía cạnh nào** và còn **điều chưa xác minh**.

Ví dụ:

> Trong tám lượt hợp lệ, đủ chứng từ đã xác minh lần phân công đầu tiên, có hai lượt tới cấp không phù hợp với ngưỡng. Quy tắc yêu cầu dưới 20 triệu tới trưởng bộ phận và từ 20 triệu tới giám đốc. Có chênh lệch chất lượng phân luồng trong tập này; nguyên nhân và mức đại diện cần kiểm chứng thêm.

Câu này không tự chọn tự động hóa, đào tạo hoặc thay CRM. Các phương án đó cần được đánh giá theo cơ chế và bằng chứng tiếp theo.

## 5. Ví dụ chính: năng lực phân luồng phiếu

### 5.1. Quy tắc đã được cung cấp

Tình huống giả lập có quy tắc:

1. Kiểm tra số tiền trước; số tiền phải là số nguyên dương.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay hoặc tiêu chí duyệt cuối cùng. Năng lực đang phân tích tập trung vào kiểm tra và phân công, chưa phải chấp thuận cuối cùng.

### 5.2. Tách năng lực khỏi thành phần hiện tại

| Năng lực/kết quả | Cách triển khai hiện tại giả lập | Cách triển khai tương lai có thể xem xét |
|---|---|---|
| Kiểm tra điều kiện tiền | Người thực hiện dùng hướng dẫn và dữ liệu nguồn | Hướng dẫn rõ hơn, kiểm tra trên các đường nhập hoặc tự động hóa có kiểm chứng |
| Xác định đủ điều kiện hồ sơ | Người kiểm tra theo danh mục khi đã có căn cứ | Hỗ trợ dữ liệu, cấu hình kiểm tra hoặc cải thiện giao nhận |
| Phân luồng đúng ngưỡng | Người chọn cấp trên danh sách công việc | Bảng quyết định, DMN, cấu hình workflow hoặc dịch vụ phù hợp |
| Giao và theo dõi công việc | Danh sách phân công, nhật ký hoặc cách ghi nhận hiện có | Bổ sung mốc, tích hợp trạng thái, báo cáo trường hợp mở |

Các cột triển khai là ví dụ lựa chọn, chưa phải khuyến nghị chốt. Mỗi phương án phải giữ tiền trước, chứng từ trước chọn cấp và mốc 20 triệu đúng. Không dùng mục tiêu nhanh hơn để chuyển phiếu từ 20 triệu cho trưởng bộ phận khi chưa có thay đổi quy tắc hợp lệ.

### 5.3. Bằng chứng hiện trạng giả lập

Một tập quan sát gồm 12 lượt khác nhau:

- 2 lượt tiền không hợp lệ được dừng trước đi tiếp.
- 2 lượt tiền hợp lệ nhưng thiếu chứng từ được trả trước chọn cấp.
- 8 lượt hợp lệ, đủ chứng từ có phân công đầu tiên; 2 trong số đó sai cấp.
- Trong nhóm tám lượt, 6 lượt đã bắt đầu ở người nhận lần đầu với tổng chờ 150 phút.
- 2 lượt còn chưa bắt đầu tại mốc chốt có tuổi chờ 30 và 70 phút.

Dữ liệu được giả định đầy đủ cho những nhận định này, cùng cơ sở thời gian và liên kết đúng lần phân công. Chưa có dữ liệu để xác định mọi nguyên nhân hoặc chờ tới khi đúng cấp bắt đầu sau chuyển lại.

Tỷ lệ sai cấp lần đầu là 2/8 = 25%, với mẫu số chỉ gồm lượt hợp lệ, đủ chứng từ có phân công đầu tiên. Đây là chênh lệch so với quy tắc cấp trong phạm vi đã quan sát. Nó không có nghĩa mọi phần của năng lực phân luồng đều không tồn tại.

Chờ trung bình đã hoàn tất là 150/6 = 25 phút. Hai tuổi chờ mở 30 và 70 phút phải báo riêng. Chưa có ngưỡng thời gian được cung cấp nên đây là giá trị nền và câu hỏi cải tiến, chưa phải vi phạm SLA đã xác nhận.

Hai lượt tiền sai bị chặn và hai lượt thiếu được trả đúng là bằng chứng về kiểm soát hoạt động đúng trong các ca đó. Không cộng chúng vào tử số sai cấp chỉ vì không đi tới phân công.

## 6. Phân biệt thiếu năng lực và thay đổi triển khai bằng các phép hỏi

### 6.1. Nếu không nêu tên công cụ, vấn đề còn mô tả được không?

“Chưa có dashboard mới” chưa nói kết quả nào đang thiếu. Có thể viết lại thành “chưa xác định được các lượt còn chờ và tuổi chờ trong báo cáo vận hành”, nếu có bằng chứng. Cách viết mới cho phép xem nhiều giải pháp, từ bổ sung dữ liệu tới thay báo cáo hoặc công cụ.

### 6.2. Cách hiện tại có thể tạo kết quả mục tiêu không?

Nếu có và bằng chứng đủ trong phạm vi cần, thay công cụ có thể chủ yếu là thay cách thực hiện. Vẫn có thể có lý do tốt để thay, nhưng phải nêu lợi ích thay vì gọi nhầm là thiếu toàn bộ năng lực.

Nếu không đáp ứng ổn định, xác định khía cạnh: biên ngưỡng sai, thiếu dữ liệu, tải vượt thời gian sẵn có hay trách nhiệm không rõ. Không chọn giải pháp trước khi biết cơ chế.

### 6.3. Mức đích đã được xác nhận chưa?

“Phải hoàn toàn tự động” có thể là một ràng buộc giải pháp được xác nhận trong một bối cảnh, nhưng chưa tự giải thích kết quả nghiệp vụ. Cần biết vì sao có ràng buộc và tiêu chí nào chứng minh cách tự động đáp ứng.

“Phải chờ dưới 20 phút” cũng cần rõ trung bình hay từng lượt, phạm vi nào và nguồn xác nhận. Nếu chỉ là ý tưởng trong thảo luận, ghi giả định/đề xuất, chưa đánh dấu gap hiệu suất đã được chốt.

### 6.4. Có đang so bằng cùng đơn vị không?

So số phiếu độc nhất với số lượt gửi hoặc thời gian của case đã hoàn tất với cả quần thể đang mở có thể tạo gap giả. Năng lực mục tiêu và hiện trạng phải được đối chiếu trong cùng phạm vi hoặc có giải thích điều chỉnh.

## 7. Một năng lực có thể có nhiều cách bù chênh lệch

Với lỗi phân cấp, có thể xem xét các hướng sau tùy nguyên nhân:

| Hướng triển khai | Có thể tác động tới gì? | Bằng chứng cần có trước khi kết luận phù hợp |
|---|---|---|
| Làm rõ hướng dẫn và ca biên | Giảm cách hiểu khác nhau nếu nguyên nhân nằm ở hướng dẫn | Người thực hiện dùng gì, hiểu sai ở đâu, kiểm chứng lại ca |
| Thống nhất bảng quy tắc/DMN | Giảm biểu thức không nhất quán, làm rõ miền áp dụng | Đầu vào, thứ tự gọi, phiên bản, ca biên và khả năng sử dụng |
| Cấu hình workflow hiện có | Chặn hoặc hỗ trợ đi đúng đường | Năng lực công cụ thật sự, mọi đường vào, log và quyền |
| Phát triển/tích hợp mới | Cung cấp hành vi chưa có trong các lựa chọn hiện tại | Hợp đồng dữ liệu, lỗi, chi phí, vận hành và kiểm chứng |
| Cải thiện dữ liệu/đo | Giúp xác minh và theo dõi sai lệch | Định danh, mốc, độ bao phủ và nguồn dữ liệu |

Không giả định tự động hóa sẽ sửa một quy tắc sai được đưa vào cấu hình. Không giả định đào tạo sẽ sửa lỗi do một đường hệ thống bỏ qua điều kiện. Mỗi lựa chọn cần nối với nguyên nhân đã biết hoặc giả thuyết được kiểm chứng.

Thay cách triển khai cũng có thể tạo nhu cầu năng lực mới: quản lý cấu hình, theo dõi tích hợp, xử lý sự cố hoặc duy trì dữ liệu. Những nhu cầu đó cần được nêu trong vận hành tương lai, không chỉ tính lợi ích giảm thao tác.

## 8. Fit-Gap độc lập: so sánh hai phương án CRM

### 8.1. Bối cảnh giả lập

Phần này độc lập với tập 12 lượt phân luồng ở trên. Nhóm học tập so sánh hai phương án hư cấu **CRM-A** và **CRM-B** để hỗ trợ quản lý yêu cầu khách hàng. Tên phương án không đại diện sản phẩm hoặc nhà cung cấp thực tế.

Các năng lực mục tiêu được giả định đã chốt cho riêng bài tập CRM:

- T1: liên kết hồ sơ khách hàng với các yêu cầu và lịch sử tương tác cần dùng.
- T2: xác định nhóm tiếp nhận theo quy tắc dịch vụ và truy được phiên bản quy tắc đã áp dụng.
- T3: theo dõi định danh yêu cầu, thời điểm giao, thời điểm bắt đầu và yêu cầu còn mở để phân tích chờ.

Đây là yêu cầu giả lập của bài tập, chưa có ngưỡng SLA hoặc công suất mục tiêu. Không dùng chúng làm chính sách cho quy trình phiếu.

### 8.2. Hiện trạng và bằng chứng hai phương án

Giả định hiện trạng đã liên kết hồ sơ/yêu cầu bằng mã trên công cụ đang dùng và có thể tra lịch sử trong phạm vi mẫu được xác nhận. Việc thay bằng CRM không tự tạo mới toàn bộ năng lực T1.

Với T2, hiện trạng chọn nhóm bằng hướng dẫn nhưng chưa chứng minh được việc lưu phiên bản quy tắc cho từng quyết định. Với T3, hiện trạng có lúc giao nhưng chưa xác minh đầy đủ mốc bắt đầu và trạng thái mở. Đây là những khía cạnh cần đánh giá, không nên gộp thành câu “chưa có CRM”.

Bằng chứng giả lập cho hai phương án:

| Năng lực mục tiêu | CRM-A | CRM-B |
|---|---|---|
| T1: liên kết khách hàng/yêu cầu/lịch sử | Chức năng tiêu chuẩn đã minh họa đúng bộ dữ liệu mẫu | Cấu hình đã minh họa đúng cùng bộ dữ liệu mẫu |
| T2: nhóm nhận và phiên bản quy tắc | Cấu hình chọn nhóm đã chạy đúng ca; chưa chứng minh truy được phiên bản trong bản xuất | Đề xuất phát triển bổ sung; chưa có nguyên mẫu hoặc ca chạy cho phần này |
| T3: dữ liệu giao/bắt đầu/mở | Bản xuất mẫu có lúc giao nhưng thiếu mốc bắt đầu cần cho câu hỏi chờ | Bản xuất mẫu đã có định danh, lúc giao, lúc bắt đầu khi có và trạng thái mở |

### 8.3. Kết luận Fit-Gap có phạm vi

| Năng lực | Nhận định phù hợp cho CRM-A | Nhận định phù hợp cho CRM-B |
|---|---|---|
| T1 | Đáp ứng trong phạm vi minh họa tiêu chuẩn | Đáp ứng trong phạm vi cấu hình đã minh họa |
| T2 | Đáp ứng phần chọn nhóm; còn thiếu bằng chứng phiên bản | Chưa chứng minh đáp ứng; phát triển bổ sung mới là phương án đề xuất |
| T3 | Chưa đáp ứng đầy đủ dữ liệu của bản xuất đã xem; cần xác định cách bù | Có bằng chứng đáp ứng trong mẫu đã kiểm tra, chưa suy ra mọi quy mô/vận hành |

“Cần cấu hình” không tự là gap năng lực. Nếu cấu hình đã được kiểm chứng đáp ứng mục tiêu, đó là cách triển khai. Ngược lại, “có thể phát triển” chưa phải bằng chứng năng lực đã có.

Cần phân biệt ba trạng thái: đã chứng minh đáp ứng trong phạm vi, đã có bằng chứng chưa đáp ứng một phần, và chưa đủ bằng chứng. Không ép tất cả thành một ô Có/Không rồi cho điểm như thể mức chắc chắn giống nhau.

Bảng chưa đủ để chọn phương án cuối cùng vì còn bằng chứng T2, công sức, vận hành, dữ liệu và điều kiện khác chưa được đánh giá. Bước hợp lý tiếp theo là yêu cầu/chuẩn bị ca minh chứng đúng phần chưa rõ, không thay tiêu chí theo tính năng sẵn có của phương án ưa thích.

## 9. Viết yêu cầu thay đổi sau khi đã hiểu gap

Một yêu cầu nên mô tả hành vi và điều kiện, rồi mới liên kết tới lựa chọn triển khai.

| Câu quá gắn giải pháp hoặc quá rộng | Cách viết rõ hơn |
|---|---|
| Phải có tự động duyệt | Xác định đúng cấp cho lượt đủ điều kiện theo tiền và chứng từ; quyết định duyệt cuối cùng cần tiêu chí riêng |
| Cần màn hình mới | Người được phép phải xem được trạng thái và dữ liệu cần để xử lý đúng phạm vi; bố cục là thiết kế tiếp theo |
| Chưa có CRM nên không quản lý được | Nêu phần chưa đáp ứng cụ thể như thiếu liên kết, thiếu lịch sử hoặc chưa đo được chờ, kèm bằng chứng |
| Phải gọi API | Cần trao đổi dữ liệu nào, giữa bên nào, kết quả và lỗi nào; giao thức là quyết định triển khai có căn cứ |
| Thay bảng tính sẽ hết sai | Chứng minh cơ chế sai hiện tại và kiểm chứng phương án mới ngăn lỗi đó |

Nếu một công cụ/giao thức là ràng buộc đã được xác nhận, vẫn cần nêu nó như ràng buộc cùng lý do và nguồn, thay vì dùng tên công cụ thay toàn bộ yêu cầu nghiệp vụ.

Cũng cần giữ truy vết: mỗi yêu cầu thay đổi nối tới gap, mỗi gap nối tới mục tiêu/bằng chứng. Tránh bổ sung hàng loạt tính năng không rõ chúng bù phần thiếu nào.

## 10. Kiểm chứng kết quả theo năng lực, không chỉ theo tính năng

Với phân luồng, ca kiểm chứng cần bao phủ:

- 0, số âm và số dương không nguyên: không đi tới chọn cấp.
- 19.999.999 đồng, đủ chứng từ: trưởng bộ phận.
- 20.000.000 đồng, đủ chứng từ: giám đốc.
- 25.000.000 đồng, thiếu chứng từ: trả bổ sung trước chọn cấp.
- Trạng thái chưa xác minh được: không tự coi là đủ, hành vi cụ thể cần được xác nhận.
- Trường hợp đang mở: giữ đúng trạng thái và dấu thời gian khi đo.

Việc cấu hình thành công một workflow chưa đủ nếu chưa chạy ca biên hoặc chưa biết dữ liệu thật đi qua đường nào. Việc giao diện có trường “cấp duyệt” cũng chưa chứng minh hệ thống chặn được cấp sai.

Với CRM-A/B, dùng cùng bộ ca và thuộc tính mục tiêu để so. Nếu một bên minh họa tiêu chuẩn, bên khác chỉ đưa kế hoạch phát triển, cần ghi chênh lệch mức bằng chứng thay vì coi hai lời mô tả là tương đương.

Đánh giá sau thay đổi cũng cần cùng đơn vị và cơ cấu dữ liệu. Tỷ lệ sai giảm trong tập ít ca biên hơn không tự chứng minh năng lực đã được cải thiện như mục tiêu.

## 11. Bài thực hành

### Đề bài

Dùng dữ liệu phân luồng và Fit-Gap hai CRM trong bài. Phân loại các phát biểu sau thành: gap có bằng chứng, thay đổi triển khai, quan sát cần mức đích, hoặc chưa đủ bằng chứng. Nêu cách viết lại khi cần.

1. “Chưa có CRM mới, vì vậy tổ chức chưa có năng lực quản lý yêu cầu.”
2. “Hai trên tám lượt hợp lệ, đủ chứng từ bị phân sai cấp theo ngưỡng.”
3. “Trung bình chờ là 25 phút, chắc chắn vi phạm SLA 20 phút.”
4. “Thay người chọn cấp bằng cấu hình workflow.”
5. “CRM-A chưa xuất được mốc bắt đầu trong bản mẫu đã kiểm tra.”
6. “CRM-B có thể phát triển T2, nên coi T2 đã đáp ứng.”
7. “Hai lượt còn chờ 30 và 70 phút có thời gian chờ bằng 0 vì chưa bắt đầu.”
8. “T1 đang thực hiện được bằng công cụ hiện tại, CRM-A/B cung cấp các cách triển khai khác đã minh họa.”

Sau đó:

- Viết một phát biểu gap chất lượng cho quy trình phiếu, không chọn sẵn giải pháp.
- Tính tỷ lệ sai cấp và chờ trung bình hoàn tất; báo riêng trường hợp mở.
- Nêu ít nhất hai phương án triển khai cùng bù một gap, kèm bằng chứng cần để lựa chọn.
- Lập kết luận T1–T3 cho đúng hai phương án CRM, giữ riêng đáp ứng một phần và chưa chứng minh.
- Chọn các bước minh chứng tiếp theo cho T2 của từng phương án.
- Nêu một nhu cầu vận hành mới có thể xuất hiện khi đổi từ thủ công sang tự động.

### Gợi ý tự đối chiếu

**Phân loại.** Câu 1 nhầm tên công cụ với năng lực; cần chỉ ra kết quả cụ thể chưa đáp ứng. Câu 2 là gap chất lượng trong phạm vi có bằng chứng. Câu 3 tự tạo SLA chưa được cung cấp; 25 phút là quan sát nền, cần xác nhận mức đích. Câu 4 là thay đổi cách triển khai, chỉ biết cần đến đâu khi nối với mục tiêu/gap. Câu 5 có bằng chứng chưa đáp ứng đầy đủ dữ liệu trong mẫu T3 đã xem, không phải kết luận toàn bộ sản phẩm không thể hỗ trợ. Câu 6 biến đề xuất phát triển thành năng lực đã chứng minh. Câu 7 xử lý sai case mở. Câu 8 phân biệt đúng năng lực và cách thực hiện trong phạm vi đã nêu.

**Gap và chỉ số.** Có thể viết theo mẫu phần 4: hai trên tám lượt đủ điều kiện phân sai theo quy tắc, thể hiện chênh lệch chất lượng; chưa biết toàn bộ nguyên nhân hoặc mức đại diện. Tỷ lệ 2/8 = 25%. Chờ trung bình của sáu lượt đã bắt đầu là 150/6 = 25 phút. Tuổi chờ mở 30 và 70 phút báo riêng, không đưa 0 hoặc các tuổi chờ đó vào trung bình hoàn tất. Chưa có dữ liệu để đo mọi lần tới đúng cấp sau chuyển lại.

**Phương án.** Có thể so hướng dẫn/ca biên, bảng quyết định, cấu hình hoặc phát triển phù hợp. Muốn chọn phải kiểm chứng nguyên nhân, mọi đường vào, quyền, dữ liệu và chi phí vận hành. Tự động hóa không sửa được một ngưỡng sai nếu cấu hình vẫn sai; đào tạo không tự sửa được đường hệ thống bỏ điều kiện.

**Hai CRM.** T1 có bằng chứng đáp ứng mẫu ở cả hai, bằng tiêu chuẩn hoặc cấu hình. T2 của A mới chứng minh chọn nhóm, còn phiên bản; T2 của B chưa có nguyên mẫu. T3 của A thiếu mốc trong bản xuất đã xem; T3 của B đã chứng minh đủ trong mẫu. Không suy từ mẫu sang mọi quy mô hoặc vận hành đầy đủ.

**Minh chứng tiếp theo.** Với A, chạy ca quyết định rồi truy ra phiên bản đúng trong dữ liệu được dùng để đối soát. Với B, cần nguyên mẫu/phần triển khai T2 và cùng bộ ca, không chỉ lời hứa. Cả hai cần kiểm tra dữ liệu, phạm vi và vận hành theo cùng mục tiêu trước kết luận cuối.

**Năng lực mới.** Có thể cần quản lý cấu hình, theo dõi tích hợp, xử lý dữ liệu chưa xác minh hoặc quản lý phiên bản quy tắc. Cần mô tả trách nhiệm và quyền thực tế, không tự coi người hỗ trợ kỹ thuật có quyền duyệt nghiệp vụ.

## 12. Hồ sơ gap nên giữ gì?

Một hồ sơ có thể truy vết nên có:

- Năng lực và kết quả mục tiêu theo ngôn ngữ nghiệp vụ.
- Mức đáp ứng và nguồn xác nhận, kể cả phần chưa có mức đích.
- Bằng chứng hiện trạng với phạm vi, thời điểm, đơn vị và giới hạn.
- Phát biểu gap theo khía cạnh cụ thể hoặc trạng thái chưa xác minh.
- Các lựa chọn triển khai, giả định, phụ thuộc và nhu cầu vận hành mới.
- Yêu cầu thay đổi và ca kiểm chứng nối với gap.
- Kết luận đánh giá có mức bằng chứng, không chỉ một ô Có/Không.

Phân biệt đúng năng lực và cách triển khai giúp BA tránh gọi mọi tính năng mới là nhu cầu bắt buộc, đồng thời không bỏ qua các chênh lệch chất lượng hoặc năng lực xử lý thật sự. Khi kết quả cần đạt, hiện trạng và bằng chứng được mô tả rõ, việc chọn giải pháp mới có căn cứ để so sánh.